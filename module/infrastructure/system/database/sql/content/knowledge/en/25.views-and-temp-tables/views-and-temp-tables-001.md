# CREATE VIEW and the Role of Query Encapsulation

In a sales system, the order detail page needs the total amount across line items; the dashboard needs daily revenue; operations needs to see incomplete orders; and an API wants to return one row per order. If all of these places rewrite the `JOIN`, `GROUP BY`, and `SUM`, the same concept of "order total" can easily be calculated inconsistently.

A **VIEW** lets you give a name to a query stored in the database. After using **CREATE VIEW**, applications can `SELECT` from the view just like from a relation, instead of repeating a long SQL statement. Views commonly help **encapsulate queries, reuse logic, define data interfaces, and control access scope**.

Conceptual example:

~~~sql
CREATE VIEW v_order_totals AS
SELECT
    order_id,
    SUM(quantity * unit_price) AS order_total
FROM order_items
GROUP BY order_id;

SELECT order_id, order_total
FROM v_order_totals;
~~~

In this example, `v_order_totals` is the name of a query definition. **A view typically does not store result rows as an independent physical copy of the data**: when read, it reflects the source data according to the transaction snapshot and the DBMS execution plan.

The lesson **"CREATE VIEW and the Role of Query Encapsulation"**, in the **Views and Intermediate Tables** chapter of the **Database SQL** module, uses **PostgreSQL 15 or higher** for the self-contained hands-on section. The final sections compare **MySQL, SQL Server, SQLite, and Oracle Database**, and distinguish an ordinary view from a **CTE, TEMP TABLE, and materialized view**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain that a VIEW stores a **SELECT definition** rather than storing a result table by default.
2. Create a view using **CREATE VIEW** or **CREATE TEMP VIEW** in PostgreSQL.
3. Run `SELECT`, `JOIN`, `WHERE`, `GROUP BY`, and `ORDER BY` against a view.
4. Encapsulate a total amount formula at the exact **grain: one row per `order_id`**.
5. Create a view on top of another view and understand dependencies between objects.
6. Describe the behavior when source table data changes, including the effects of transactions and snapshots.
7. Use **CREATE OR REPLACE VIEW** within the allowed schema change constraints.
8. Distinguish **automatically updatable views**, read-only aggregate views, and **WITH CHECK OPTION**.
9. Understand permission principles with views, **security_invoker**, RLS, and security boundaries.
10. Avoid confusing a VIEW with a cache; know when to consider a materialized view or a temporary table.
11. Evaluate the pros and cons of VIEWs versus CTEs and choose syntax per SQL dialect.

## 2. What is a VIEW?

Syntax pattern:

~~~sql
CREATE VIEW view_name AS
SELECT column_a, column_b, ...
FROM source_table
WHERE ...;
~~~

Once defined successfully:

~~~sql
SELECT column_a, column_b
FROM view_name;
~~~

In PostgreSQL, a view is a **schema object** with a name, columns, and a query definition. The optimizer can expand or transform the view query when building an execution plan. You should not picture a view as always running first into a temporary table before the outer `SELECT` executes: that is only a logical interpretation, not a mandatory execution model.

~~~text
        API / dashboard / reports
                    |
                    v
        SELECT FROM reporting_view
                    |
                    v
         +--------------------+
         | CREATE VIEW ... AS |
         | SELECT + JOIN +    |
         | GROUP BY + CASE    |
         +--------------------+
                    |
          evaluated from source data
                    |
        +-----------+------------+
        |           |            |
        v           v            v
      orders     customers    order_items
~~~

A view definition can contain joins, filters, aggregations, `CASE` expressions, window functions, or CTEs within the syntax supported by the RDBMS.

### 2.1. How an ordinary VIEW differs from a physical table

| Question | Ordinary VIEW | Regular table |
| --- | --- | --- |
| Has a name in the database? | Yes | Yes |
| Has column definitions? | Yes | Yes |
| Independently stores SELECT result rows? | No | Yes |
| When source data changes, can the next read see the new result? | Yes, per snapshot | Another table does not auto-update unless written to |
| Can an index be attached directly like a PostgreSQL physical table? | No | Yes |
| Can it be SELECTed/JOINed with other objects? | Yes | Yes |
| Can it support INSERT/UPDATE/DELETE? | Some simple views can, depending on the system | Subject to table permissions and constraints |

**An ordinary view is a stored query interface, not a cached copy of results.** If you need to store results, use another mechanism such as a materialized view or a summary table.

## 3. Why use a VIEW to encapsulate logic?

Suppose the order total formula is:

\[
\text{order\_total} = \sum_{\text{order lines}}
\left(\text{quantity} \times \text{unit\_price\_at\_order}\right).
\]

Three different APIs might rewrite the formula and gradually diverge:

- API A uses **the price on the order line**, which is accurate at the time the order was placed.
- API B uses **the current price from the product catalog**, causing historical revenue to change whenever the price list is updated.
- API C JOINs orders with both order lines and payments, causing a line item to be multiplied multiple times before `SUM`.

A well-designed view puts the formula and **grain** into one named place:

~~~text
lab_v_order_overview
  - Each order_id appears once.
  - Order total = SUM(quantity × unit_price_vnd from order lines).
  - Orders without line items still appear if policy wants to keep them.
  - Order status is preserved for reports beyond PAID only.
~~~

Benefits:

1. **Reusability:** multiple consumers use a single formula.
2. **Readability:** the outer `SELECT` focuses on the business question, not long `JOIN`s.
3. **Maintainability:** calculation logic changes are more centralized.
4. **Data contract:** column names, types, and meanings can be standardized.
5. **Access control:** `SELECT` can be granted on the view instead of granting broad permissions on all source tables, with security conditions evaluated separately.

However, if a view is defined **incorrectly**, every consumer will use the wrong logic together. Encapsulation **does not replace** designing keys, grain, and business rules.

## 4. Preparing the Hands-On Data

We will use four PostgreSQL temporary tables: customers, products, orders, and order items. The dataset has **4 customers**, **4 products**, **6 orders**, and **10 order lines**. The orders belong to two tenants and have statuses `PAID`, `DRAFT`, and `CANCELLED`.

### 4.1. Creating the source tables

~~~sql
CREATE TEMP TABLE lab_view_customers (
    customer_id   INTEGER PRIMARY KEY,
    tenant_id     INTEGER NOT NULL,
    customer_name TEXT NOT NULL,
    email         TEXT
);

CREATE TEMP TABLE lab_view_products (
    product_id     INTEGER PRIMARY KEY,
    product_name   TEXT NOT NULL,
    list_price_vnd NUMERIC(12,2) NOT NULL
        CHECK (list_price_vnd >= 0)
);

CREATE TEMP TABLE lab_view_orders (
    order_id    INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL
        REFERENCES lab_view_customers(customer_id),
    order_at    TIMESTAMPTZ NOT NULL,
    status      TEXT NOT NULL
        CHECK (status IN ('DRAFT', 'PAID', 'CANCELLED'))
);

CREATE TEMP TABLE lab_view_order_items (
    order_id       INTEGER NOT NULL
        REFERENCES lab_view_orders(order_id),
    line_no        INTEGER NOT NULL CHECK (line_no > 0),
    product_id     INTEGER NOT NULL
        REFERENCES lab_view_products(product_id),
    quantity       INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_vnd NUMERIC(12,2) NOT NULL
        CHECK (unit_price_vnd >= 0),
    PRIMARY KEY (order_id, line_no)
);
~~~

Distinguish **list_price_vnd**, which is the current reference price, from **unit_price_vnd on the order line**, which is the price recorded at transaction time. For order value reporting, the following sections intentionally use the price column on the order line.

### 4.2. Inserting data

~~~sql
INSERT INTO lab_view_customers
    (customer_id, tenant_id, customer_name, email)
VALUES
    (1, 10, 'An',   'an@example.test'),
    (2, 10, 'Binh', 'binh@example.test'),
    (3, 20, 'Chi',  'chi@example.test'),
    (4, 20, 'Dung', 'dung@example.test');

INSERT INTO lab_view_products
    (product_id, product_name, list_price_vnd)
VALUES
    (101, 'So tay', 40000),
    (102, 'But bi', 10000),
    (103, 'Chuot', 250000),
    (104, 'USB', 90000);

INSERT INTO lab_view_orders
    (order_id, customer_id, order_at, status)
VALUES
    (1001, 1, '2026-10-01 09:00:00+00', 'PAID'),
    (1002, 1, '2026-10-02 10:00:00+00', 'PAID'),
    (1003, 2, '2026-10-02 11:00:00+00', 'DRAFT'),
    (1004, 3, '2026-10-03 08:00:00+00', 'PAID'),
    (1005, 4, '2026-10-04 12:00:00+00', 'CANCELLED'),
    (1006, 2, '2026-10-05 14:00:00+00', 'PAID');

INSERT INTO lab_view_order_items
    (order_id, line_no, product_id, quantity, unit_price_vnd)
VALUES
    (1001, 1, 101, 2, 40000),
    (1001, 2, 102, 3, 10000),
    (1002, 1, 103, 1, 250000),
    (1002, 2, 104, 1, 90000),
    (1004, 1, 104, 2, 90000),
    (1004, 2, 102, 2, 10000),
    (1005, 1, 101, 1, 40000),
    (1006, 1, 101, 1, 40000),
    (1006, 2, 102, 1, 10000),
    (1006, 3, 104, 1, 90000);
~~~

Order **1003** has no line items so we can test `LEFT JOIN`; order **1005** was cancelled; order **1001** has two lines totaling 110,000 VND. The data uses `+00` to specify timestamps in UTC.

Verify row counts:

~~~sql
SELECT
    (SELECT COUNT(*) FROM lab_view_customers) AS customers,
    (SELECT COUNT(*) FROM lab_view_products) AS products,
    (SELECT COUNT(*) FROM lab_view_orders) AS orders,
    (SELECT COUNT(*) FROM lab_view_order_items) AS order_lines;
~~~

| customers | products | orders | order_lines |
| ---: | ---: | ---: | ---: |
| 4 | 4 | 6 | 10 |

> TEMP tables only exist within the current PostgreSQL session. Re-running `CREATE TEMP TABLE` in the same session when the table already exists will raise an error; open a new session or clean up only this lesson's tables before re-running.

## 5. From a Long SELECT to CREATE VIEW

Goal: create a view named **lab_v_order_overview** with exactly **one row per `order_id`**, containing tenant, customer, timestamp, status, line count, total quantity, and total amount.

### 5.1. Pre-aggregating line items at the order grain

~~~sql
SELECT
    order_id,
    COUNT(*) AS line_count,
    SUM(quantity) AS unit_count,
    SUM(quantity * unit_price_vnd) AS order_total_vnd
FROM lab_view_order_items
GROUP BY order_id
ORDER BY order_id;
~~~

This result has one row per `order_id` **only for orders that have line items**. Order 1003 has no items yet, so it does not appear in this step.

### 5.2. Encapsulating the full query into a view

~~~sql
CREATE TEMP VIEW lab_v_order_overview AS
SELECT
    o.order_id,
    c.tenant_id,
    o.customer_id,
    c.customer_name,
    o.order_at,
    o.status,
    COALESCE(i.line_count, 0::BIGINT) AS line_count,
    COALESCE(i.unit_count, 0::BIGINT) AS unit_count,
    COALESCE(i.order_total_vnd, 0::NUMERIC) AS order_total_vnd
FROM lab_view_orders AS o
JOIN lab_view_customers AS c
    ON c.customer_id = o.customer_id
LEFT JOIN (
    SELECT
        order_id,
        COUNT(*) AS line_count,
        SUM(quantity) AS unit_count,
        SUM(quantity * unit_price_vnd) AS order_total_vnd
    FROM lab_view_order_items
    GROUP BY order_id
) AS i
    ON i.order_id = o.order_id;
~~~

Part by part:

1. **orders** is the base table: each order is represented exactly once.
2. **JOIN customers** adds customer name and tenant; the sample data has a valid `NOT NULL` FK `customer_id`.
3. Set **i** is already grouped by `order_id`, so it does not multiply rows when joined to `orders`.
4. **LEFT JOIN** preserves order 1003, which has no line items yet.
5. **COALESCE** expresses the lesson's convention: orders without items have counts and total amount equal to 0.

**CREATE TEMP VIEW** creates a session-scoped view. Because the view references TEMP tables, it is not a permanent view shared across multiple connections. For a view serving a real application, both source tables and the view belong in appropriate permanent schemas.

### 5.3. Reading the view

~~~sql
SELECT
    order_id,
    customer_name,
    status,
    line_count,
    unit_count,
    order_total_vnd
FROM lab_v_order_overview
ORDER BY order_id;
~~~

| order_id | customer_name | status | line_count | unit_count | order_total_vnd |
| ---: | --- | --- | ---: | ---: | ---: |
| 1001 | An | PAID | 2 | 5 | 110000 |
| 1002 | An | PAID | 2 | 2 | 340000 |
| 1003 | Binh | DRAFT | 0 | 0 | 0 |
| 1004 | Chi | PAID | 2 | 4 | 200000 |
| 1005 | Dung | CANCELLED | 1 | 1 | 40000 |
| 1006 | Binh | PAID | 3 | 3 | 140000 |

We get **6 result rows**, matching the number of orders. Order 1005 still has a line-item total of 40,000, but it **is not paid revenue**, because its status is `CANCELLED`.

### 5.4. Distinguishing line_count and unit_count

Order 1001 has:

~~~text
line 1: 2 So tay
line 2: 3 But bi
~~~

Therefore **line_count = 2**, while **unit_count = 5**. View column names must be clear enough that downstream reports do not mistake the number of lines for the product quantity.

## 6. Querying a VIEW Like a Read-Only Table

Once the view exists, an API only needs:

~~~sql
SELECT order_id, customer_name, order_total_vnd
FROM lab_v_order_overview
WHERE status = 'PAID'
ORDER BY order_id;
~~~

To calculate paid revenue:

~~~sql
SELECT
    COUNT(*) AS paid_order_count,
    SUM(order_total_vnd) AS paid_revenue_vnd
FROM lab_v_order_overview
WHERE status = 'PAID';
~~~

The result is **4 orders and 790,000 VND**:

~~~text
1001: 110.000
1002: 340.000
1004: 200.000
1006: 140.000
----------------
Total: 790.000 VND
~~~

By tenant:

~~~sql
SELECT
    tenant_id,
    COUNT(*) AS paid_orders,
    SUM(order_total_vnd) AS paid_revenue_vnd
FROM lab_v_order_overview
WHERE status = 'PAID'
GROUP BY tenant_id
ORDER BY tenant_id;
~~~

| tenant_id | paid_orders | paid_revenue_vnd |
| ---: | ---: | ---: |
| 10 | 3 | 590000 |
| 20 | 1 | 200000 |

**Do not assume `lab_v_order_overview` automatically isolates data by tenant.** It is simply a view with a `tenant_id` column; any user allowed to `SELECT` all rows from the view can see both tenants, unless another security mechanism restricts access.

## 7. A VIEW Can Be Built on Another VIEW

Suppose we want to encapsulate `PAID` revenue by **tenant and UTC date**. Instead of rewriting `SUM` over `order_items`, we build on the view we just created:

~~~sql
CREATE TEMP VIEW lab_v_paid_sales_by_day AS
SELECT
    tenant_id,
    (order_at AT TIME ZONE 'UTC')::DATE AS sale_date_utc,
    COUNT(*) AS paid_order_count,
    SUM(order_total_vnd) AS gross_sales_vnd
FROM lab_v_order_overview
WHERE status = 'PAID'
GROUP BY
    tenant_id,
    (order_at AT TIME ZONE 'UTC')::DATE;
~~~

Read it:

~~~sql
SELECT tenant_id, sale_date_utc, paid_order_count, gross_sales_vnd
FROM lab_v_paid_sales_by_day
ORDER BY tenant_id, sale_date_utc;
~~~

| tenant_id | sale_date_utc | paid_order_count | gross_sales_vnd |
| ---: | --- | ---: | ---: |
| 10 | 2026-10-01 | 1 | 110000 |
| 10 | 2026-10-02 | 1 | 340000 |
| 10 | 2026-10-05 | 1 | 140000 |
| 20 | 2026-10-03 | 1 | 200000 |

The two views have distinct responsibilities:

- **lab_v_order_overview:** one row per order, including the line-item total.
- **lab_v_paid_sales_by_day:** one row per `(tenant_id, sale_date_utc)` pair, counting `PAID` orders only.

### 7.1. Why name it sale_date_utc?

**TIMESTAMPTZ** represents an instant in time; converting it to `DATE` depends on the chosen time zone. The expression:

~~~sql
(order_at AT TIME ZONE 'UTC')::DATE
~~~

explicitly defines the reporting date in UTC. If a report needs the date in Vietnam time, a different rule must be used:

~~~sql
(order_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::DATE
~~~

The two approaches can assign orders near midnight to different dates. Because the view encapsulates that rule, **the column name must communicate the chosen time zone**.

### 7.2. Dependencies between views

~~~text
lab_view_customers ──┐
lab_view_orders ─────┼──► lab_v_order_overview
lab_view_order_items ┘             |
                                  v
                      lab_v_paid_sales_by_day
                                  |
                                  v
                              Dashboard
~~~

The benefit is reuse, but changing the definition or column names of a lower view can affect higher views. Creating too many view layers can make tracing logic and understanding execution plans complex.

## 8. When Base Tables Change, Does an Ordinary View Change Too?

**It can see the new data on the next `SELECT`** according to transaction snapshot semantics. An ordinary view does not have a separate `REFRESH` operation.

Experiment:

~~~sql
BEGIN;

INSERT INTO lab_view_order_items
    (order_id, line_no, product_id, quantity, unit_price_vnd)
VALUES
    (1001, 3, 104, 1, 90000);

SELECT order_id, line_count, unit_count, order_total_vnd
FROM lab_v_order_overview
WHERE order_id = 1001;

ROLLBACK;
~~~

Inside the transaction, order 1001's total is **200,000**, `line_count = 3`, `unit_count = 6`. After `ROLLBACK`:

~~~sql
SELECT order_id, order_total_vnd
FROM lab_v_order_overview
WHERE order_id = 1001;
~~~

The result returns to **110,000**. We did not call `CREATE VIEW` again; the definition stayed unchanged, and only the source data visible to `SELECT` changed.

### 8.1. A view does not automatically create a fixed snapshot for an entire report

In PostgreSQL, `READ COMMITTED` normally uses a per-statement snapshot; other isolation levels have their own rules. Two `SELECT`s at different times can see different data if another transaction committed changes in between.

When multiple reporting queries must see the same snapshot, you must consider **transaction boundaries and isolation levels**, rather than assuming sharing a `VIEW` is enough.

## 9. An Ordinary VIEW Is Not a Cache

A common misconception:

~~~text
CREATE VIEW v_big_report AS SELECT ... JOIN ... GROUP BY ...;
~~~

will pre-store all result rows so subsequent reads are guaranteed to be fast. For an ordinary view, this is **false**.

The DBMS can expand the view definition, choose join/aggregation strategies, push filter predicates down to base tables when safe, and use table indexes. However, it may also have to recompute the `JOIN` or `GROUP BY` on every new `SELECT`.

**Reusing logic** is not the same as **reusing computed results**.

| Object | Stores query definition | Stores results as physical rows | Does new data reflect automatically? |
| --- | --- | --- | --- |
| Ordinary VIEW | Yes | No | Follows base tables and snapshot |
| MATERIALIZED VIEW | Yes | Yes | No, requires refresh mechanism |
| TEMP TABLE created from SELECT | Does not store query as a view | Yes | Not automatically |
| CTE in WITH | Only defined within a single SQL statement | Depends on execution plan | Not a persistent object |

A DBMS may cache query plans or data pages via its own internal mechanisms, but that is **not** a guarantee that `CREATE VIEW` caches `SELECT` results.

## 10. Designing a Data Contract for a VIEW

When multiple APIs or reports depend on a view, document it as a **data contract**.

Example for `lab_v_order_overview`:

| Attribute | Contract |
| --- | --- |
| Grain | Exactly one row per `order_id` |
| Logical key | `order_id` |
| Sources | `orders`, `customers`, `order_items` |
| Total amount | `SUM(quantity * unit_price_vnd)` of order items |
| Orders without items | `line_count`, `unit_count`, `order_total_vnd` equal 0 |
| Status | Preserves `DRAFT`/`PAID`/`CANCELLED` from `orders` |
| `tenant_id` | Taken from the order's customer |
| `order_at` | `TIMESTAMPTZ`; view does not assign a local date |
| Role | Read interface for order overview |

For `lab_v_paid_sales_by_day`, the grain is **(tenant_id, sale_date_utc)**, and only orders with `status = 'PAID'` are counted.

### 10.1. Name units of measure clearly

The name **order_total_vnd** specifies the currency unit VND. The name **unit_count** distinguishes item quantities from **line_count**. The name **sale_date_utc** states that the date is in UTC. Avoid overly generic names like **total** or **date** when multiple interpretations exist.

### 10.2. Be careful with SELECT *

When creating a view as a stable interface:

~~~sql
CREATE TEMP VIEW lab_v_customer_public AS
SELECT
    customer_id,
    tenant_id,
    customer_name
FROM lab_view_customers;
~~~

We intentionally **omit `email`** from the public view. Listing columns explicitly makes security reviews and compatibility checks much easier.

In PostgreSQL, `SELECT *` inside `CREATE VIEW` is expanded at creation time, so adding a column to the base table **does not automatically appear** in the existing view. Still, `SELECT *` obscures the column contract and can introduce unintended columns when creating or replacing a view.

## 11. CREATE OR REPLACE VIEW

PostgreSQL supports modifying a view's definition while keeping its name:

~~~sql
CREATE OR REPLACE VIEW view_name AS
SELECT ...;
~~~

With the temporary view we created:

~~~sql
CREATE OR REPLACE TEMP VIEW lab_v_customer_public AS
SELECT
    customer_id,
    tenant_id,
    customer_name,
    UPPER(customer_name) AS customer_name_upper
FROM lab_view_customers;
~~~

Here the first three existing columns keep their **names, order, and types**, and the new column is **appended at the end**.

### 11.1. PostgreSQL column change restrictions

In PostgreSQL, `CREATE OR REPLACE VIEW` does not let you arbitrarily rename, change types, reorder, or drop already-published columns. The existing column list must remain intact, though you may **append columns at the end**. To rename a column, you can use **ALTER VIEW ... RENAME COLUMN**; changing a column's type or removing a column requires a migration that handles dependencies.

Do not treat `CREATE OR REPLACE` as a way to bypass schema-contract-breaking changes.

### 11.2. Changing logic while keeping types also carries risk

If `order_total_vnd` previously calculated the **pre-discount** amount, and later the view is changed to **post-discount** without changing the column name, APIs will still run without error, yet the numeric meaning has changed.

When modifying logic of a shared view, you must manage:

- Old and new formulas.
- Dependent reports, APIs, and views.
- Versioning rules and effective dates.
- Output verification in the appropriate deployment testing step.

## 12. Schema Dependencies and DROP VIEW

A view can depend on base tables and other views:

~~~text
lab_v_order_overview
       |
       v
lab_v_paid_sales_by_day
~~~

If you execute:

~~~sql
DROP VIEW lab_v_order_overview;
~~~

PostgreSQL will **reject** it because `lab_v_paid_sales_by_day` still depends on this view. There is a **DROP VIEW ... CASCADE** syntax, but it can drop dependent objects as well:

~~~sql
-- Warning: do not run carelessly.
-- DROP VIEW lab_v_order_overview CASCADE;
~~~

**Do not use CASCADE just to make a migration statement succeed.** Inspect all dependent objects and plan a transition path.

### 12.1. Versioning views for major contract changes

One deployment pattern:

~~~text
reporting.v_order_overview_v1
reporting.v_order_overview_v2
~~~

New consumers migrate to v2; existing consumers get a transition window; only then is v1 dropped. Naming versions is not mandatory in every project, but it is useful for schema-breaking or semantic-breaking changes.

### 12.2. A view is deployed code

`CREATE VIEW` definitions should live in **migrations or a repository**, rather than existing only as ad-hoc commands typed in production. Beyond the SQL itself, document the grain, owner, access permissions, data sensitivity level, and change rules.

## 13. Inspecting VIEW Definitions in PostgreSQL

Query the catalog:

~~~sql
SELECT
    schemaname,
    viewname,
    definition
FROM pg_views
WHERE viewname IN (
    'lab_v_order_overview',
    'lab_v_paid_sales_by_day'
)
ORDER BY schemaname, viewname;
~~~

Or:

~~~sql
SELECT
    pg_get_viewdef('lab_v_order_overview'::REGCLASS, TRUE)
        AS view_definition;
~~~

The returned SQL may be normalized by PostgreSQL differently from the original creation statement (parentheses, aliases, formatting). The catalog shows the actual live definition; migration files manage change history.

Inspect columns:

~~~sql
SELECT
    column_name,
    data_type,
    ordinal_position
FROM information_schema.columns
WHERE table_name = 'lab_v_order_overview'
ORDER BY ordinal_position;
~~~

For TEMP objects, the actual schema may be named **pg_temp_N**; in environments with multiple schemas or views sharing the same name, filter by the exact schema as well to avoid inspecting the wrong object.

## 14. JOIN Between a VIEW and Another Table

A view can participate in a `JOIN` like any relation:

~~~sql
SELECT
    c.customer_id,
    c.customer_name,
    COUNT(v.order_id) AS paid_order_count,
    COALESCE(SUM(v.order_total_vnd), 0::NUMERIC) AS paid_amount_vnd
FROM lab_view_customers AS c
LEFT JOIN lab_v_order_overview AS v
    ON v.customer_id = c.customer_id
   AND v.status = 'PAID'
GROUP BY c.customer_id, c.customer_name
ORDER BY c.customer_id;
~~~

| customer_id | customer_name | paid_order_count | paid_amount_vnd |
| ---: | --- | ---: | ---: |
| 1 | An | 2 | 450000 |
| 2 | Binh | 1 | 140000 |
| 3 | Chi | 1 | 200000 |
| 4 | Dung | 0 | 0 |

Customer **Dung** only has a `CANCELLED` order, yet still appears with 0 `PAID` orders because `v.status = 'PAID'` is inside the **`ON` clause of the `LEFT JOIN`**.

If you instead put:

~~~sql
WHERE v.status = 'PAID'
~~~

in the outer `SELECT`, non-matching rows will be filtered out according to SQL semantics. **A VIEW does not change `JOIN`, `WHERE`, and `NULL` rules**; view consumers still need to understand fundamental SQL.

## 15. The Fanout Trap: Joining Multiple One-to-Many Relations

Suppose an order has two line items and two payment records:

~~~text
orders(1001)
  ├── order_items: 2 rows
  └── payments:    2 rows
~~~

If you join `orders` with `order_items` and then join `payments` on `order_id`, the intermediate result set can have **2 × 2 = 4 rows**:

~~~text
item 1 + payment 1
item 1 + payment 2
item 2 + payment 1
item 2 + payment 2
~~~

When you compute `SUM(quantity * unit_price_vnd)` over that joined result, each line item is summed twice, producing an inflated total.

**Solution:** aggregate each branch down to one row per `order_id` first:

~~~text
order_items ── GROUP BY order_id ──► item_totals
payments    ── GROUP BY order_id ──► payment_totals

orders LEFT JOIN item_totals
       LEFT JOIN payment_totals
       → still one row per order_id
~~~

`lab_v_order_overview` already aggregates order lines before joining. If payment details are added later, you must check the **grain of each source** instead of joining directly without care.

**A clean-looking view name does not guarantee the internal joins are correct.** Grain and row-multiplication risk are critical properties that must be designed and documented.

## 16. VIEWs and Access Permissions

A reporting role might only need `order_id`, date, and total amount, without needing emails, addresses, or other sensitive fields from the base tables.

In a hypothetical production schema:

~~~text
core.customers
core.orders
core.order_items
reporting.v_paid_orders
~~~

You can grant read permission on the prepared view:

~~~sql
-- Example for existing schemas/roles; do not run against this lesson's TEMP tables.
GRANT USAGE ON SCHEMA reporting TO report_reader;
GRANT SELECT ON reporting.v_paid_orders TO report_reader;
~~~

This supports the **principle of least privilege**, but you must understand how the RDBMS checks permissions on underlying tables.

### 16.1. A view is not automatically a complete security boundary

Before relying on a view to restrict data, verify:

1. Who is allowed to `SELECT` from the view?
2. Who can read the base tables directly?
3. Are base-table permissions checked as the **view owner** or the **caller**?
4. Is row/tenant-level RLS enabled?
5. Does the view accidentally expose sensitive columns?
6. Are there other access paths from applications or broad schema privileges?

A view with `WHERE tenant_id = 10` only restricts to tenant 10 statically. It does not automatically determine each caller's tenant and certainly does not replace a properly designed authorization policy.

## 17. PostgreSQL security_invoker and RLS

PostgreSQL 15+ supports the option:

~~~sql
-- Example using hypothetical permanent core/reporting schemas.
CREATE VIEW reporting.v_orders_invoker
WITH (security_invoker = true) AS
SELECT
    order_id,
    customer_id,
    order_at,
    status
FROM core.orders;
~~~

When **security_invoker = true**, access to underlying tables is checked against the user querying the view. Under the default behavior when omitted, permissions on underlying relations are checked against the **view owner**.

This distinction matters for RLS:

- Which RLS policy applies depends on the effective role used to read the underlying table.
- A view owner might have privileges or fall under an RLS exemption/bypass rule in PostgreSQL.
- `security_invoker` requires the caller to hold appropriate permissions on the underlying tables; it does not automatically grant access to a caller who lacks base-table privileges.
- Even if a view exposes only a subset of columns, a caller with broad read permissions on the base table can still read them through another path.

**Never test `SELECT` only under an administrator account and conclude a view is safe for every role.** Test with actual application roles and RLS policies.

### 17.1. security_barrier

PostgreSQL also provides:

~~~sql
-- Conceptual example; reporting.order_fact has not been created in this lesson.
CREATE VIEW reporting.v_visible_orders
WITH (security_barrier = true) AS
SELECT order_id, tenant_id, order_total_vnd
FROM reporting.order_fact
WHERE is_visible IS TRUE;
~~~

**security_barrier** controls how certain predicate pushdowns that could leak information are restricted when a view acts as a security filtering layer. This option **does not replace `GRANT`/RLS** and can affect plan optimization. Do not enable or disable it just because of its name without understanding the security policy and query cost.

## 18. Can a VIEW Be UPDATED?

Write capability through a view **varies by view definition and DBMS**.

### 18.1. Aggregate views cannot infer which row to modify

`lab_v_order_overview` joins multiple tables and uses `GROUP BY`. If someone tries:

~~~sql
-- Do not use as a valid UPDATE example:
UPDATE lab_v_order_overview
SET order_total_vnd = 500000
WHERE order_id = 1001;
~~~

PostgreSQL cannot deduce which line item's `quantity` or `unit_price` should change to reach a total of 500000. Such views are primarily **read interfaces**.

### 18.2. Simple PostgreSQL views can be updatable

~~~sql
CREATE TEMP VIEW lab_v_customer_names AS
SELECT
    customer_id,
    tenant_id,
    customer_name
FROM lab_view_customers;
~~~

This view selects columns directly from **a single table**, with no `JOIN` or aggregation. Try:

~~~sql
BEGIN;

UPDATE lab_v_customer_names
SET customer_name = 'An Nguyen'
WHERE customer_id = 1;

SELECT customer_id, customer_name
FROM lab_view_customers
WHERE customer_id = 1;

ROLLBACK;
~~~

Inside the transaction, the base table gets the new name; after `ROLLBACK`, it reverts to the old name. PostgreSQL defines specific rules for **automatically updatable views**: a simple `SELECT` from one relation without constructs like `GROUP BY`, `DISTINCT`, aggregates, or set operations in restricted positions.

**Not every view is read-only.** If the goal is reporting, grant only `SELECT` rather than accidentally granting write privileges.

### 18.3. Base table constraints remain enforced

Permitted `INSERT`/`UPDATE` operations through a view must still satisfy `PRIMARY KEY`, `CHECK`, `FK`, and `NOT NULL` constraints on the underlying table. A view does not open a shortcut to write invalid data.

## 19. WITH CHECK OPTION

Suppose we want a view that shows only tenant 10 customers and forbids `UPDATE`/`INSERT` through the view if the resulting row **no longer satisfies the condition**.

~~~sql
CREATE TEMP VIEW lab_v_tenant10_customers AS
SELECT
    customer_id,
    tenant_id,
    customer_name
FROM lab_view_customers
WHERE tenant_id = 10
WITH LOCAL CHECK OPTION;
~~~

Test a valid `INSERT`:

~~~sql
BEGIN;

INSERT INTO lab_v_tenant10_customers
    (customer_id, tenant_id, customer_name)
VALUES (9, 10, 'Test customer');

SELECT customer_id, tenant_id, customer_name
FROM lab_view_customers
WHERE customer_id = 9;

ROLLBACK;
~~~

A tenant 10 row satisfies the view condition. However:

~~~sql
-- Intentionally triggers an error; do not run inside a real write script.
INSERT INTO lab_v_tenant10_customers
    (customer_id, tenant_id, customer_name)
VALUES (10, 20, 'Wrong tenant customer');
~~~

will be rejected by `CHECK OPTION` because `tenant_id = 20` is not within the view's row set.

**LOCAL** and **CASCADED CHECK OPTION** differ in validation scope when views are stacked on top of each other, according to PostgreSQL rules and limits such as `INSTEAD OF` triggers/rules. `CHECK OPTION` does not replace **RLS**, because a user with direct write privileges on the base table can bypass this view.

If you run an intentionally failing statement inside an explicit PostgreSQL transaction, you must issue `ROLLBACK` or a valid `ROLLBACK TO SAVEPOINT` before continuing.

## 20. Should a VIEW Be Used for Reading or Writing?

An easy-to-control boundary:

~~~text
Reporting views   → SELECT and well-defined aggregations
Business services → INSERT/UPDATE/DELETE in explicit transactions
Base tables       → PRIMARY KEY/FK/CHECK/UNIQUE protect the data
~~~

Modifying a paid order may require checking status, recalculating inventory, applying discounts, writing audit logs, and emitting events. A direct `UPDATE` on a computed view column cannot adequately express those requirements.

Some RDBMSs support **INSTEAD OF triggers** or other mechanisms to define writes through complex views. That is an advanced design pattern, not the default behavior of `CREATE VIEW`.

## 21. Performance: WHERE Clauses and Base Table Indexes

A query like:

~~~sql
SELECT order_id, order_total_vnd
FROM lab_v_order_overview
WHERE order_id = 1001;
~~~

does not necessarily compute every order before filtering. PostgreSQL can expand the view definition and **push the filter condition down to base tables** when semantically safe.

However, elements such as `GROUP BY`, `DISTINCT`, `LIMIT`, window functions, or `security_barrier` can restrict optimization scope. Deeply stacked views can also make inspecting execution plans harder.

### 21.1. EXPLAIN

~~~sql
EXPLAIN
SELECT order_id, order_total_vnd
FROM lab_v_order_overview
WHERE tenant_id = 10
  AND status = 'PAID';
~~~

The plan shows scans, `JOIN`s, aggregates, and base-table access paths; there is not necessarily a step that "reads physical rows of an ordinary view."

To measure actual runtime metrics:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT COUNT(*)
FROM lab_v_order_overview
WHERE status = 'PAID';
~~~

`EXPLAIN ANALYZE` **executes** the query. If used with `INSERT`/`UPDATE`/`DELETE` it will modify data, so run it in a controlled environment with appropriate transaction handling.

### 21.2. Where should indexes be placed?

With ordinary views, create indexes on the base tables:

~~~sql
CREATE INDEX idx_lab_view_orders_status_time
ON lab_view_orders(status, order_at);
~~~

`PRIMARY KEY(order_id, line_no)` on `lab_view_order_items` already creates an index ordered with `order_id` as the leading key. Before adding a separate index on `order_id`, check whether existing indexes already suffice to avoid duplication and extra write overhead.

On a dataset of only a few rows, PostgreSQL may choose `Seq Scan` because it is cheaper than `Index Scan`; creating an index does not guarantee it will be used.

## 22. MATERIALIZED VIEW: When Results Must Be Stored

A **materialized view** is an object that physically stores query results. In PostgreSQL, it is better suited when reports repeatedly read the result of a very large `GROUP BY` and update latency is acceptable.

Design example on a **hypothetical** permanent schema:

~~~sql
-- Architectural example; requires reporting.v_paid_sales_by_day to exist.
CREATE MATERIALIZED VIEW reporting.mv_daily_revenue AS
SELECT
    tenant_id,
    sale_date_utc,
    SUM(gross_sales_vnd) AS total_revenue_vnd
FROM reporting.v_paid_sales_by_day
GROUP BY tenant_id, sale_date_utc
WITH NO DATA;
~~~

**WITH NO DATA** creates the materialized view without populating it yet. PostgreSQL requires a refresh so the materialized view has data before normal querying:

~~~sql
REFRESH MATERIALIZED VIEW reporting.mv_daily_revenue;
~~~

**Do not run these statements against the TEMP tables from Section 4** because the `reporting` schema and corresponding permanent view have not been created. The purpose is to illustrate how this differs from `CREATE VIEW`.

| Criterion | Ordinary VIEW | MATERIALIZED VIEW |
| --- | --- | --- |
| Stores query | Yes | Yes |
| Stores physical results | No | Yes |
| Automatically reflects new source data on next SELECT | Yes, per snapshot | No; depends on refresh |
| Can indexes be created on results | Not via ordinary view mechanism | Yes |
| Cost per SELECT | May have to recompute | Potentially lower since pre-stored |
| Risk | Slow reads when logic is heavy | Reading stale data between refreshes |

PostgreSQL supports **REFRESH MATERIALIZED VIEW CONCURRENTLY** under specific conditions, notably requiring a suitable unique index and an already-populated state. It is not a switch you can use on every materialized view without checking prerequisites.

## 23. VIEW vs. CTE

A CTE names a step within **a single SQL statement**:

~~~sql
WITH item_totals AS (
    SELECT
        order_id,
        SUM(quantity * unit_price_vnd) AS amount_vnd
    FROM lab_view_order_items
    GROUP BY order_id
)
SELECT
    o.order_id,
    COALESCE(t.amount_vnd, 0::NUMERIC) AS amount_vnd
FROM lab_view_orders AS o
LEFT JOIN item_totals AS t
    ON t.order_id = o.order_id
ORDER BY o.order_id;
~~~

CTEs help break a complex query into named steps, but that definition usually exists only for the scope of the SQL statement being written.

A VIEW is useful when multiple SQL statements, APIs, or reports need to share the same formula and access permissions. A CTE is useful when organizing a specific query without adding a schema object.

**A CTE is not materialized as a temporary table by default across all versions/DBMSs.** The optimizer handles it according to the plan and RDBMS semantics.

### 23.1. Combining a CTE with a VIEW

A `CREATE VIEW` statement can contain a CTE:

~~~sql
CREATE TEMP VIEW lab_v_order_totals_via_cte AS
WITH item_totals AS (
    SELECT
        order_id,
        SUM(quantity * unit_price_vnd) AS total_vnd
    FROM lab_view_order_items
    GROUP BY order_id
)
SELECT
    o.order_id,
    COALESCE(i.total_vnd, 0::NUMERIC) AS total_vnd
FROM lab_view_orders AS o
LEFT JOIN item_totals AS i
    ON i.order_id = o.order_id;
~~~

Here, the CTE structures the logic **inside the view definition**, while the view lets multiple `SELECT` queries reuse the resulting query.

## 24. VIEW vs. TEMP TABLE and Intermediate Tables

Creating a snapshot table from a `SELECT`:

~~~sql
CREATE TEMP TABLE lab_paid_snapshot AS
SELECT order_id, order_total_vnd
FROM lab_v_order_overview
WHERE status = 'PAID';
~~~

**lab_paid_snapshot** holds the four rows captured at creation time. If order data changes afterward:

- `SELECT` from **lab_v_order_overview** can reflect the changes.
- **lab_paid_snapshot** keeps the old values until updated/reloaded with DML.

| Need | Suitable object |
| --- | --- |
| Reuse a SELECT across multiple screens | Ordinary view |
| Split a long query into named steps | CTE |
| Store intermediate results during a processing session | TEMP TABLE |
| Cache large aggregate reports between reads | MATERIALIZED VIEW or summary table |
| Need the latest base data per read snapshot | Ordinary view |

### 24.1. A TEMP VIEW is not a TEMP TABLE

**TEMP** describes the **object lifetime within a session**, not that the view stores results. A `TEMP VIEW` is still a `SELECT` definition, whereas a `TEMP TABLE` holds data rows.

In PostgreSQL, a view referencing a `TEMP` table must belong to the session's temporary scope; `CREATE TEMP VIEW` is used explicitly in this lesson to keep objects consistent.

Never design a permanent view used across multiple connections that depends on a `TEMP TABLE` which disappears when a connection closes.

## 25. A VIEW Does Not Accept Parameters Like a Function

We can create a simple view:

~~~sql
CREATE TEMP VIEW lab_v_paid_orders AS
SELECT
    order_id,
    tenant_id,
    customer_id,
    order_total_vnd
FROM lab_v_order_overview
WHERE status = 'PAID';
~~~

To retrieve orders for tenant 10:

~~~sql
SELECT *
FROM lab_v_paid_orders
WHERE tenant_id = 10
ORDER BY order_id;
~~~

You cannot invoke an ordinary view using syntax like **lab_v_paid_orders(10)** as a parameterized function.

In PostgreSQL you can use a prepared statement:

~~~sql
PREPARE lab_paid_by_tenant (INTEGER) AS
SELECT order_id, customer_id, order_total_vnd
FROM lab_v_paid_orders
WHERE tenant_id = $1
ORDER BY order_id;

EXECUTE lab_paid_by_tenant(10);
DEALLOCATE lab_paid_by_tenant;
~~~

In JDBC, applications typically use **PreparedStatement** and bind values to `?` placeholders. Never concatenate user input directly into a SQL string to build a `WHERE` clause, as that invites SQL injection.

If you need a database object that truly accepts parameters, consider a **table-valued function** according to your system's semantics rather than an ordinary view.

## 26. ORDER BY and LIMIT When Reading a VIEW

Do not rely on implicit ordering:

~~~sql
SELECT order_id, order_total_vnd
FROM lab_v_order_overview
ORDER BY order_total_vnd DESC, order_id;
~~~

**`ORDER BY` on the final `SELECT`** is the only ordering guarantee you should rely on. Even when a dialect allows `ORDER BY` inside a view definition, it does not replace specifying order at the consumer, especially when the view is further joined, aggregated, or filtered.

### 26.1. Global top 10 differs from per-tenant top 10

Two problems:

1. Take the **top 10 orders across the entire system**, then display only tenant 10's orders.
2. Filter for **tenant 10 orders first**, then take the **top 10 orders for tenant 10**.

can produce very different results. A view with `ORDER BY`/`LIMIT` inside sometimes fixes the **order in which selection is applied**, rather than merely formatting the output.

For general-purpose overview views like `lab_v_order_overview`, let the consumer decide `ORDER BY`/`LIMIT` based on its specific requirements.

## 27. Schema Evolution: Adding, Renaming, or Dropping Columns

### 27.1. Adding a column to a base table

If you add **phone_number** to `lab_view_customers`, the view `lab_v_customer_public`—which lists columns explicitly—will not automatically expose phone numbers on its interface. That is an advantage for maintaining a stable data contract.

### 27.2. Renaming a column or changing its type

Renaming, dropping, or changing the type of a base column may be blocked by dependencies or require updating dependent views accordingly. Exact behavior depends on the DDL and RDBMS. Do not assume an `ALTER TABLE` statement will automatically update all views and applications as intended.

### 27.3. Renaming a VIEW

~~~sql
-- Illustrative migration operation; may break examples using the old name.
ALTER VIEW lab_v_paid_orders
RENAME TO lab_v_paid_orders_for_reports;
~~~

After renaming, SQL queries referencing the old name must be updated. Do not execute this command if you still plan to run subsequent exercises using `lab_v_paid_orders`, unless your goal is practicing migrations.

### 27.4. DDL and transactions

PostgreSQL supports transactional DDL in many cases:

~~~sql
BEGIN;

CREATE TEMP VIEW lab_v_trial AS
SELECT order_id, status
FROM lab_view_orders;

SELECT COUNT(*) FROM lab_v_trial;
ROLLBACK;
~~~

`lab_v_trial` is created inside the transaction and disappears after `ROLLBACK` if it did not exist beforehand. However, **MySQL and Oracle have DDL statements that cause an implicit COMMIT**, so do not port PostgreSQL's transactional DDL assumption to every DBMS.

## 28. Differences Across SQL Dialects

| Topic | PostgreSQL | MySQL 8.0 | SQL Server | SQLite | Oracle Database |
| --- | --- | --- | --- | --- | --- |
| Ordinary view | CREATE VIEW | CREATE VIEW | CREATE VIEW | CREATE VIEW | CREATE VIEW |
| Modifying definition | CREATE OR REPLACE VIEW, existing column limits | CREATE OR REPLACE VIEW | ALTER VIEW / CREATE OR ALTER VIEW on supported versions | Usually DROP then CREATE | CREATE OR REPLACE VIEW |
| TEMP VIEW like PostgreSQL? | Yes | Does not use exact syntax | Different syntax | CREATE TEMP VIEW | Different temporary object mechanism |
| Simple view auto-updatable? | Conditionally | Conditionally | Conditionally | Read-only by default; can use INSTEAD OF trigger | Conditionally |
| Materialized/indexed view | CREATE MATERIALIZED VIEW | No common native materialized view equivalent | Indexed view under strict requirements | No native materialized view | Has materialized view |
| CHECK OPTION | Yes | Yes | Yes | No equivalent native feature | Yes |

### 28.1. PostgreSQL

~~~sql
-- Basic syntax:
CREATE VIEW v_example AS
SELECT col_a, col_b
FROM some_table;
~~~

PostgreSQL additionally supports **CREATE TEMP VIEW**, **CREATE OR REPLACE VIEW**, **security_invoker** (since version 15), **security_barrier**, and **WITH CHECK OPTION** within supported scope.

### 28.2. MySQL 8.0

~~~sql
-- MySQL, assuming customers table exists.
CREATE OR REPLACE VIEW v_customer_names AS
SELECT customer_id, customer_name
FROM customers;
~~~

MySQL has concepts such as **ALGORITHM = MERGE/TEMPTABLE/UNDEFINED**, **SQL SECURITY DEFINER/INVOKER**, `CHECK OPTION`, and updatability rules. **ALGORITHM = TEMPTABLE** does not create a persistent materialized view; it is a view processing strategy in MySQL, not an auto-refreshing snapshot cache.

Do not confuse **MERGE** in MySQL's `CREATE VIEW` `ALGORITHM` with the **MERGE INTO** statement in some systems.

### 28.3. SQL Server

~~~sql
-- SQL Server, assuming dbo.orders table exists.
CREATE OR ALTER VIEW dbo.v_paid_orders
AS
SELECT order_id, customer_id, ordered_at
FROM dbo.orders
WHERE status = 'PAID';
~~~

SQL Server has specific batch requirements for `CREATE`/`ALTER VIEW`, along with **SCHEMABINDING** and **indexed views** under strict constraints on definitions, expression determinism, and `SET` options.

**An indexed view is not a syntax equivalent of PostgreSQL's `CREATE MATERIALIZED VIEW`.** Use it only when you understand the index maintenance cost when source data changes.

### 28.4. SQLite

~~~sql
-- SQLite, assuming orders table exists.
CREATE VIEW v_paid_orders AS
SELECT order_id, customer_id, ordered_at
FROM orders
WHERE status = 'PAID';
~~~

SQLite does not use the **CREATE OR REPLACE VIEW** syntax common in PostgreSQL/MySQL/Oracle. When updating a definition, you typically use **DROP VIEW and CREATE VIEW** inside a controlled migration.

SQLite views are **read-only** by default, though an **INSTEAD OF trigger** can be used to define write behavior through a view when needed.

### 28.5. Oracle Database

~~~sql
-- Oracle, assuming orders table exists.
CREATE OR REPLACE VIEW v_paid_orders AS
SELECT order_id, customer_id, ordered_at
FROM orders
WHERE status = 'PAID';
~~~

Oracle supports materialized views, updatability rules, and `CHECK OPTION` under Oracle's rules. Creating a view over base tables may require **direct object privileges** rather than privileges granted through a role, so `GRANT` policies must be accounted for during deployment.

**When migrating between DBMSs, do not just swap the `CREATE VIEW` keywords.** Compare updatability, permissions, `NULL` rules, DDL/transaction behavior, and optimizer mechanics of the target system.

## 29. Workflow for Designing a Production VIEW

Suppose finance requests: "A list of `PAID` orders per tenant, one row per order, with date and total amount."

A useful sequence:

1. **Define the grain:** one row per `order_id`.
2. **Identify canonical sources:** `orders`, `customers`, `order_items`—do not pull current catalog prices if revenue needs prices at time of sale.
3. **Write the exact formula:** `SUM(quantity * unit_price_vnd)`, handling orders without line items.
4. **Separate layers:** a general order-overview view and a `PAID`-only view when real reuse exists.
5. **Define the contract:** column names, types, currency unit, time zone rule, `PAID` filter, and `NULL` handling.
6. **Set permissions:** which roles see which tenants, which PII can be exposed, and whether RLS or service layer enforces it.
7. **Manage migrations:** track owner, `GRANT`s, dependencies, and view versions.
8. **Observe performance:** run `EXPLAIN` with realistic predicates, check base-table indexes, and check sort/aggregation costs.
9. **Materialize only when needed:** only when latency requirements and data staleness tolerance justify it.

A good view does not have to be long or deeply nested. The goal is to **encapsulate a clear concept**, not to cram every `SELECT` into a view.

## 30. Common Mistakes and How to Fix Them

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Thinking `CREATE VIEW` copies data | Wrong expectations about caching and `REFRESH` | Distinguish ordinary views from materialized views |
| Thinking a view is always faster than the original `SELECT` | `GROUP BY`/`JOIN` can still be expensive | Use `EXPLAIN` |
| Order-summary view joining multiple 1-n child tables at once | Fanout inflates totals | Pre-aggregate per `order_id` |
| Not documenting grain | Consumers `SUM`/`COUNT` at the wrong level | Document what one row represents |
| Taking current price from `products` for past orders | Historical reports shift when price lists change | Use price on the order line |
| Calling every order total "revenue" | Includes `DRAFT`/`CANCELLED` | Separate `order_total` from `PAID` revenue |
| `INNER JOIN` on line items drops empty orders | `DRAFT` orders disappear | Use `LEFT JOIN` per policy |
| Forgetting `COALESCE` | Empty orders get `NULL` total | Use `COALESCE` when business logic expects 0 |
| Using `SELECT *` in public views | Unclear contract, possible column leaks | List columns explicitly |
| Multi-layer views with unclear responsibilities | Hard to debug and tune performance | Keep layers meaningful and shallow |
| Changing column types via PostgreSQL `CREATE OR REPLACE VIEW` | Schema compatibility error | Run a proper migration |
| Carelessly running `DROP VIEW CASCADE` | Deletes dependent views | Audit dependencies first |
| Assuming `WHERE tenant_id` in a view suffices for security | Data can leak through other privileges | Use `GRANT`/RLS and role controls |
| Enabling `security_invoker` without base-table privileges | `SELECT` fails | Design appropriate caller permissions |
| Using `CHECK OPTION` instead of RLS | Does not block direct writes to base tables | Understand `CHECK OPTION` scope |
| `UPDATE` on an aggregate view | Cannot map to target rows to update | Perform DML on base tables via business logic |
| Confusing `TEMP VIEW` with `TEMP TABLE` | Assuming a snapshot is stored | `TEMP VIEW` is still a query definition |
| Using an unrefreshed materialized view for real-time reports | Stale data | Set a refresh schedule or use an ordinary view |
| Indexing an ordinary view like a table | No physical row storage exists | Index base tables |
| Creating a view over a `TEMP` table expecting other sessions to use it | `TEMP` is session-scoped | Use permanent tables and views |
| Omitting `ORDER BY` in the outer `SELECT` | Output order is not guaranteed | Put `ORDER BY` at the point of consumption |
| Porting `CREATE OR REPLACE` directly to SQLite | Syntax error | Use `DROP`/`CREATE` in a migration |
| Putting `LIMIT` in a view and filtering tenant outside | Global top N is not per-tenant top N | Determine filter and selection order |

## 31. Practice Exercises

These exercises use the **lab_view_*** tables and the views already created. When modifying data, wrap changes in **BEGIN ... ROLLBACK** to preserve the initial dataset.

1. Create the four source tables, insert the data, and verify totals: 4 customers, 4 products, 6 orders, 10 lines.
2. Write a `SELECT` for total amount per `order_id` from `lab_view_order_items`. Why does order 1003 not appear?
3. Use `LEFT JOIN` from `orders` to the grouped `items` set to preserve order 1003.
4. Create `lab_v_order_overview` following the example and verify **one row per `order_id`**.
5. Compute `line_count`, `unit_count`, and `order_total_vnd` for order 1001. Why does `line_count` differ from `unit_count`?
6. Query all `PAID` orders through the view and verify the total **790,000 VND**.
7. `GROUP BY tenant_id` on the view to see tenant 10 revenue of 590,000 and tenant 20 revenue of 200,000.
8. Create a `PAID` daily revenue view in UTC, built on the order overview view.
9. Change the reporting date to `Asia/Ho_Chi_Minh`. Why must the chosen time zone be explicit?
10. Inside `BEGIN`, insert line 3 for order 1001 with price 90,000; query the view to see 200,000, then `ROLLBACK`.
11. Why was `CREATE OR REPLACE VIEW` not needed after the `INSERT`/`ROLLBACK` in Exercise 10?
12. Count `PAID` orders per customer using `LEFT JOIN` from `customers` to the order overview view, keeping customers with no `PAID` orders.
13. Move `status = 'PAID'` from `ON` to `WHERE` in Exercise 12 and explain why customer Dung disappears.
14. Suppose an order has two line items and two payments. If you join all three tables directly, how many intermediate rows are produced?
15. Design how to pre-aggregate `payments` separately by `order_id` before joining with `item_totals`.
16. Create `lab_v_customer_public` with only `customer_id`, `tenant_id`, `customer_name`; explain why `SELECT *` is avoided.
17. Replace that view using `CREATE OR REPLACE TEMP VIEW` and append `customer_name_upper` at the end.
18. Explain PostgreSQL's `CREATE OR REPLACE VIEW` restriction on keeping existing column names, order, and types.
19. Use `pg_get_viewdef` to inspect the definition of `lab_v_order_overview`.
20. Run `EXPLAIN` on a `SELECT` from the view filtering `order_id = 1001`; which base tables can appear?
21. Create an index on `orders(status, order_at)`. Why might the optimizer skip using the index on small data?
22. Create `TEMP TABLE lab_paid_snapshot AS SELECT` from the `PAID` view; temporarily modify base data and compare the snapshot against the view.
23. Create `lab_v_customer_names`, then `UPDATE` a customer name through the view inside `BEGIN`; check the base table and `ROLLBACK`.
24. Create `lab_v_tenant10_customers WITH CHECK OPTION`; predict `INSERT` behavior for tenant 10 and tenant 20.
25. Why does `CHECK OPTION` not block a user who has direct write privileges on the base table?
26. Compare `security_invoker = true` with PostgreSQL's default view behavior when checking base-table permissions.
27. How should a multi-tenant system combine views with permissions/RLS to prevent row leakage?
28. If the `order_total_vnd` formula changes, which dependent views and reports must be evaluated?
29. Create a prepared statement filtering `lab_v_paid_orders` by `tenant_id` and execute it with two values.
30. Compare an ordinary view, CTE, temp table, and materialized view in terms of lifetime and data storage.
31. Why does `CREATE MATERIALIZED VIEW` not automatically guarantee the freshest data?
32. Describe the impact of `DROP VIEW ... CASCADE` when another view depends on it.
33. Compare how view definitions are updated in PostgreSQL versus SQLite.
34. Distinguish an indexed view in SQL Server from an ordinary view and a PostgreSQL materialized view.

### Self-Check Questions

**Question 1.** Does `CREATE VIEW` immediately create a new table storing all results?

**Answer:** **No** for an ordinary view. It stores the `SELECT` definition; a materialized view is a separate object that stores physical result data.

**Question 2.** When inserting a new order line item and running `COMMIT`, can a `SELECT` from the order overview view see the new total?

**Answer:** **Yes**, according to the `SELECT`'s snapshot. No `REFRESH` is needed for an ordinary view.

**Question 3.** What should a one-row-per-order view do when it needs to join both `items` and `payments`, which are both 1-n?

**Answer:** Aggregate each branch to one row per `order_id` before joining to avoid fanout.

**Question 4.** Does `CREATE VIEW` automatically speed up every `SELECT` by caching results?

**Answer:** **No.** The engine may still have to `JOIN`, `SUM`, and `GROUP BY`; use `EXPLAIN` and base-table indexes.

**Question 5.** Is the total of a `CANCELLED` order treated as paid revenue by default?

**Answer:** **No.** The lesson defines `PAID` revenue strictly from orders with `status = 'PAID'`.

**Question 6.** Does PostgreSQL `CREATE OR REPLACE VIEW` let you freely drop or change the type of existing columns?

**Answer:** **No.** Existing columns must preserve their names, order, and types; new columns can be appended at the end. Other changes require an appropriate migration.

**Question 7.** Does a view containing `tenant_id` automatically ensure each user only sees their own tenant?

**Answer:** **No.** You need access permissions, roles, RLS, or a trustworthy tenant-filtering layer.

**Question 8.** Is every view automatically updatable with `UPDATE`?

**Answer:** **No.** PostgreSQL can update some simple views; joined/aggregated views are usually not automatically updatable.

**Question 9.** Does `WITH CHECK OPTION` replace base-table constraints or RLS?

**Answer:** **No.** It checks DML performed through the view within its applicable scope; base-table permissions and RLS are separate layers.

**Question 10.** Is a `TEMP VIEW` a `TEMP TABLE` holding a snapshot?

**Answer:** **No.** A `TEMP VIEW` is still a `SELECT` definition; only the object's lifetime is temporary to the session.

**Question 11.** Does an ordinary view accept parameters like a function?

**Answer:** **No.** Filter in the `SELECT` reading the view or use a `PreparedStatement`; if you need a parameterized object, consider a table-valued function.

**Question 12.** Does a `SELECT` from a view without an outer `ORDER BY` guarantee a stable sort order?

**Answer:** **No.** Place `ORDER BY` on the final query whenever order matters.

## 32. Key Takeaways

**`CREATE VIEW` encapsulates a query into a named object** so multiple `SELECT` statements, APIs, and reports share the same logic. When designing a view, define its **grain, logical key, formula, column meanings, units, `NULL` handling, and filter conditions**.

**An ordinary view does not automatically cache results.** When base tables change, the view reflects source data according to the read snapshot; if you need to store precomputed results, evaluate a materialized view or summary table. Do not overlook `EXPLAIN`, base-table indexes, and the fanout trap when joining multiple 1-n branches.

**A view does not automatically guarantee security or updatability.** Check `GRANT` privileges, owner, RLS/`security_invoker`, updatability rules, and `WITH CHECK OPTION` for your SQL dialect. For aggregate views, writes should typically go through business logic on base tables.

Quick distinction:

~~~text
CTE               → named query step within a single SQL statement
Ordinary VIEW     → named reusable SELECT, reading from source data
TEMP TABLE        → stores an intermediate snapshot within a session
MATERIALIZED VIEW → stores query results for reading, requiring refresh
~~~

Finally, **manage `CREATE VIEW` like a formal data interface**: use migrations, inspect dependencies, avoid breaking column contracts arbitrarily, and assess impact when changing formulas shared by multiple consumers.
