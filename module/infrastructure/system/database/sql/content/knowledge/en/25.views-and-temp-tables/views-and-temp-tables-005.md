# WITH CHECK OPTION and Restricting Data Written Through a VIEW

A **view** in SQL names a query so users read data through an intentional lens. For example, instead of letting customer support inspect all orders, a system can create a view showing only **draft orders** for one organization.

```sql
CREATE VIEW v_draft_orders AS
SELECT order_id, tenant_id, customer_id, status, total_amount
FROM orders
WHERE tenant_id = 10
  AND status = 'DRAFT';
```

A question arises when a view **allows writes**: if a user runs `UPDATE` to change a `DRAFT` row to `PAID`, or `INSERT`s an order with `tenant_id = 20` through that view, what happens?

In DBMSs supporting **updatable views**, writing through a view modifies the **base table**. Without an extra constraint, a row inserted or updated through the view can **vanish from that very view** because it no longer satisfies its `WHERE` condition.

The **`WITH CHECK OPTION`** clause solves this by validating the row after writing: an `INSERT` or `UPDATE` through the view is accepted only if the resulting row **continues to satisfy the view's display condition within the requested check scope**. For nested views, some DBMSs such as PostgreSQL and MySQL distinguish **`LOCAL`** and **`CASCADED`**.

This lesson belongs to the **Views and Intermediate Tables** chapter of the Database SQL module. It focuses on:

- How an updatable view differs from a read-only view.
- Why `WHERE` during reads is not enough to restrict **writes**.
- How to use `WITH CHECK OPTION` to block writes that leave the view's row set.
- Distinguishing `WITH LOCAL CHECK OPTION` and `WITH CASCADED CHECK OPTION` across multi-layer views.
- Effects on `INSERT`, `UPDATE`, `DELETE`, `NULL`, and base-table constraints.
- Differences across PostgreSQL, MySQL/MariaDB, SQL Server, Oracle, and SQLite.
- Why `CHECK OPTION` **does not replace** authorization, Row-Level Security (RLS), foreign keys, or business rules.

> The primary hands-on section uses **PostgreSQL**, with temporary tables and views inside a single connection session. Data-modifying statements are presented as **isolated experiments**. To compare results, use transactions with `ROLLBACK` or recreate the sample data. Sections covering other DBMSs note their dialects explicitly.

## 1. A View Is a Logical Query Result, Not Automatically a Stored Table

Consider:

```sql
CREATE VIEW v_active_customers AS
SELECT customer_id, customer_name
FROM customers
WHERE customer_status = 'ACTIVE';
```

Once created, users can read:

```sql
SELECT customer_id, customer_name
FROM v_active_customers
ORDER BY customer_id;
```

An ordinary view normally **does not store a separate copy** of the selected rows. It describes the query used to retrieve data from source tables. Changes in base tables change the rows visible through the view the next time a query is evaluated.

This differs from a **temporary table** or **materialized view**:

| Object | Where does visible data come from? | Writing through the object? |
|---|---|---|
| Ordinary view | Querying the view definition over base tables/views | Possible if the view and DBMS permit; not automatic |
| Temporary table | Real data stored in a temp table scoped to session/transaction | Usually writable like a regular table |
| Materialized view | Stored query results refreshed via a dedicated mechanism | Depends on DBMS; `CHECK OPTION` does not apply like ordinary updatable views |
| Base table | Rows stored in the table | Governed by table permissions and constraints |

**`WITH CHECK OPTION` governs conditional writes through a view**, not materializing results or filtering direct writes to base tables.

## 2. When Does a View Allow INSERT, UPDATE, or DELETE?

A simple view can be classified by the DBMS as **automatically updatable**: writes on the view map to the underlying table without manual trigger code.

Conceptual example:

```sql
CREATE VIEW v_orders_simple AS
SELECT order_id, tenant_id, customer_id, status
FROM orders
WHERE tenant_id = 10;
```

Because the view selects columns directly from **one table** and filters with `WHERE`, many DBMSs allow certain `INSERT`, `UPDATE`, and `DELETE` operations through the view when permissions, schema, and engine rules allow.

Conversely, views with aggregations or complex operations typically cannot auto-update:

```sql
CREATE VIEW v_order_totals AS
SELECT tenant_id, COUNT(*) AS number_of_orders
FROM orders
GROUP BY tenant_id;
```

There is no obvious rule to translate:

```sql
UPDATE v_order_totals
SET number_of_orders = 100
WHERE tenant_id = 10;
```

into concrete edits on the `orders` table. Hence, views with `GROUP BY`, aggregates, `DISTINCT`, set operations, or complex joins generally do not support automatic DML.

**`CHECK OPTION` does not turn a read-only view into an updatable view.** To write through a view, **both** must hold: the view is updatable under DBMS rules, and the write passes all applicable checks/constraints.

### 2.1. Common updatable view conditions in PostgreSQL

For **automatically updatable views in PostgreSQL**, key conditions include:

- The view's `FROM` list contains **exactly one** source relation that is a table or another updatable view.
- No constructs that break simple one-to-one row mapping—such as `DISTINCT`, `GROUP BY`, `HAVING`, `LIMIT`, `OFFSET`, or set operations—at the top query level.
- No aggregate functions, window functions, or set-returning functions in the select list that disqualify updatability under engine rules.
- Updated columns map directly to writable columns of the source table; computed expressions in `SELECT` are not automatically writable.

This describes how to recognize simple views, **not a complete specification** across all versions. When a view uses `INSTEAD OF` triggers/rules, write capability and `CHECK OPTION` scope follow distinct rules that must be checked.

## 3. PostgreSQL Sample Dataset

Create an orders table with explicit IDs, status checks, and basic constraints.

```sql
-- PostgreSQL. TEMP is used for experimenting within the open session.
CREATE TEMP TABLE demo_view_orders (
    order_id INTEGER PRIMARY KEY,
    tenant_id INTEGER NOT NULL,
    customer_id INTEGER NOT NULL,
    status TEXT NOT NULL
        CHECK (status IN ('DRAFT', 'PAID', 'CANCELLED')),
    total_amount NUMERIC(12,2) NOT NULL
        CHECK (total_amount >= 0),
    created_on DATE NOT NULL,
    internal_note TEXT NOT NULL DEFAULT 'none'
);

INSERT INTO demo_view_orders
    (order_id, tenant_id, customer_id, status,
     total_amount, created_on, internal_note)
VALUES
    (101, 10, 1001, 'DRAFT',     100.00, DATE '2026-11-01', 'call back'),
    (102, 10, 1002, 'PAID',      250.00, DATE '2026-11-02', 'paid'),
    (103, 20, 2001, 'DRAFT',     300.00, DATE '2026-11-03', 'other tenant'),
    (104, 10, 1003, 'CANCELLED',  90.00, DATE '2026-11-04', 'cancelled'),
    (105, 10, 1004, 'DRAFT',     450.00, DATE '2026-11-05', 'follow up'),
    (106, 20, 2002, 'PAID',      180.00, DATE '2026-11-06', 'other tenant');
```

| order_id | tenant_id | customer_id | status | total_amount |
|---:|---:|---:|---|---:|
| 101 | 10 | 1001 | DRAFT | 100.00 |
| 102 | 10 | 1002 | PAID | 250.00 |
| 103 | 20 | 2001 | DRAFT | 300.00 |
| 104 | 10 | 1003 | CANCELLED | 90.00 |
| 105 | 10 | 1004 | DRAFT | 450.00 |
| 106 | 20 | 2002 | PAID | 180.00 |

We want a view containing only **tenant 10 `DRAFT` orders**. Based on initial data, this view shows only **101** and **105**.

Examples supply explicit `order_id` keys with no auto-generation so row sets are easy to observe.

## 4. Without CHECK OPTION: After Writing, Rows Can Vanish

Create a view **without checking enabled**:

```sql
CREATE TEMP VIEW v_t10_drafts_unchecked AS
SELECT
    order_id, tenant_id, customer_id,
    status, total_amount, created_on
FROM demo_view_orders
WHERE tenant_id = 10
  AND status = 'DRAFT';
```

Read the view:

```sql
SELECT order_id, tenant_id, status
FROM v_t10_drafts_unchecked
ORDER BY order_id;
-- 101 | 10 | DRAFT
-- 105 | 10 | DRAFT
```

### 4.1. An UPDATE makes a row leave the view

Test inside a PostgreSQL transaction:

```sql
BEGIN;

UPDATE v_t10_drafts_unchecked
SET status = 'PAID'
WHERE order_id = 101
RETURNING order_id, tenant_id, status;
-- 101 | 10 | PAID

SELECT order_id, tenant_id, status
FROM v_t10_drafts_unchecked
ORDER BY order_id;
-- Only 105 remains in the view.

SELECT order_id, tenant_id, status
FROM demo_view_orders
WHERE order_id = 101;
-- 101 | 10 | PAID: the row still exists in the base table.

ROLLBACK;
-- Order 101 returns to DRAFT.
```

Why did this happen?

1. When searching for rows, order 101 **was visible** in the view, so it could be selected for `UPDATE`.
2. The `UPDATE` changed `status` in the base table from `DRAFT` to `PAID`.
3. After updating, the row **no longer satisfies** `status = 'DRAFT'`.
4. The view stops returning row 101, even though the row remains in the base table.

This behavior is valid when the view has no `CHECK OPTION`. **The view's `WHERE` clause restricts which rows are visible for operations**, not which values remain in the view **after writing**.

### 4.2. An INSERT can create a row that does not appear in the view

```sql
BEGIN;

INSERT INTO v_t10_drafts_unchecked
    (order_id, tenant_id, customer_id, status,
     total_amount, created_on)
VALUES
    (201, 20, 2003, 'DRAFT', 500.00, DATE '2026-11-07');

SELECT order_id
FROM v_t10_drafts_unchecked
WHERE order_id = 201;
-- No rows.

SELECT order_id, tenant_id, status
FROM demo_view_orders
WHERE order_id = 201;
-- 201 | 20 | DRAFT

ROLLBACK;
```

Row 201 was inserted into the **base table**, yet its tenant is 20, so it does not match the tenant 10 view.

### 4.3. Is this a PostgreSQL bug?

No. When a user is allowed to write through an updatable view **without `CHECK OPTION`**, having the new row fall outside the view's set is permitted by the DBMS.

The danger is application confusion: "I created an order on tenant 10's DRAFT screen, `INSERT` reported success, yet refreshing the screen shows nothing." `CHECK OPTION` turns operations inconsistent with the view's set into **explicit errors** rather than silent "disappearances."

## 5. WITH CHECK OPTION: Keeping Written Rows Inside the Visible Set

Define the view with `CHECK OPTION`:

```sql
CREATE TEMP VIEW v_t10_drafts_checked AS
SELECT
    order_id, tenant_id, customer_id,
    status, total_amount, created_on
FROM demo_view_orders
WHERE tenant_id = 10
  AND status = 'DRAFT'
WITH CHECK OPTION;
```

In PostgreSQL, `WITH CHECK OPTION` without a mode defaults to **`CASCADED`**. With only a single view layer as above, `LOCAL` and `CASCADED` behave identically.

### 5.1. Valid INSERT

```sql
BEGIN;

INSERT INTO v_t10_drafts_checked
    (order_id, tenant_id, customer_id,
     status, total_amount, created_on)
VALUES
    (202, 10, 2004, 'DRAFT', 600.00, DATE '2026-11-08')
RETURNING order_id, tenant_id, status;
-- 202 | 10 | DRAFT

SELECT order_id
FROM v_t10_drafts_checked
WHERE order_id = 202;
-- Row 202 is present.

ROLLBACK;
```

Row 202 satisfies both:

```sql
tenant_id = 10
AND status = 'DRAFT'
```

so `CHECK OPTION` permits the write provided other table constraints pass.

### 5.2. INSERT violating the view condition

```sql
-- Test SEPARATELY: PostgreSQL raises a view CHECK OPTION error.
INSERT INTO v_t10_drafts_checked
    (order_id, tenant_id, customer_id,
     status, total_amount, created_on)
VALUES
    (203, 20, 2005, 'DRAFT', 700.00, DATE '2026-11-09');
```

A row with `tenant_id = 20` is outside the tenant 10 view and is rejected, even though `tenant_id = 20` violates neither `NOT NULL` nor base-table `CHECK` constraints.

Similarly:

```sql
-- Test SEPARATELY: status is PAID, outside the DRAFT view.
INSERT INTO v_t10_drafts_checked
    (order_id, tenant_id, customer_id,
     status, total_amount, created_on)
VALUES
    (204, 10, 2006, 'PAID', 800.00, DATE '2026-11-10');
```

The second case has a valid status for the base table, yet is **invalid when written through the `DRAFT` view**.

### 5.3. UPDATE moving a row out of the view is blocked

```sql
-- Test SEPARATELY: order 101 is currently DRAFT.
UPDATE v_t10_drafts_checked
SET status = 'PAID'
WHERE order_id = 101;
```

PostgreSQL rejects this because after `UPDATE`, the row no longer satisfies `status = 'DRAFT'`.

Key points:

- `WHERE order_id = 101` selects the **old row** targeted for updating.
- `WITH CHECK OPTION` validates whether the **new row** after updating still satisfies the view predicate.
- Because the new status is `PAID`, `CHECK OPTION` blocks it.
- Order 101 in the base table remains `DRAFT` after the failed `UPDATE`, assuming no other independent change occurred.

### 5.4. Updating a column that does not affect the view condition

```sql
BEGIN;

UPDATE v_t10_drafts_checked
SET total_amount = 125.00
WHERE order_id = 101
RETURNING order_id, status, total_amount;
-- 101 | DRAFT | 125.00

ROLLBACK;
```

Updating `total_amount` does not remove the row from tenant 10's `DRAFT` set, so `CHECK OPTION` allows it. However, changing it to `total_amount = -10` is still blocked by `CHECK (total_amount >= 0)` on the **base table**. Both checks coexist and serve different purposes.

## 6. CHECK OPTION Evaluates the Row **After** INSERT/UPDATE

Think of the logic in two steps:

```text
INSERT/UPDATE through view
          |
          v
DBMS determines the row to write to base table
          |
          v
Check applicable view condition (CHECK OPTION)
          |
       +--+--+
       |     |
      TRUE   FALSE or UNKNOWN
       |     |
       v     v
  May      Reject
  proceed  operation
  to write on that row
       |
       v
Must also pass CHECK/NOT NULL/UNIQUE/FK/privileges/triggers...
```

This diagram illustrates **logical semantics**, not a guarantee of the exact physical execution order of checks/triggers across every DBMS.

If the view predicate is:

```sql
WHERE tenant_id = 10
  AND status = 'DRAFT'
```

the post-write row must **actually satisfy** those conditions; merely being visible before the write is not enough.

### 6.1. View conditions do not auto-populate values on INSERT

Suppose someone tries to insert a draft **without passing `tenant_id` and `status`**:

```sql
-- Invalid against the sample schema due to missing NOT NULL columns
-- and no DEFAULT supplying tenant_id/status.
INSERT INTO v_t10_drafts_checked
    (order_id, customer_id, total_amount, created_on)
VALUES
    (205, 2007, 900.00, DATE '2026-11-11');
```

A view with `WHERE tenant_id = 10 AND status = 'DRAFT'` **does not mean** the DBMS automatically fills in `tenant_id = 10` and `status = 'DRAFT'` during `INSERT`. Omitted columns still follow **base-table `DEFAULT`/`NULL`/constraint** rules.

To default values, configure column `DEFAULT`s, supply values explicitly in `INSERT`, or use an appropriate mechanism. `CHECK OPTION` **validates** data; it does not **fill in or rewrite** data.

### 6.2. Not every displayed column is editable

Example view:

```sql
CREATE TEMP VIEW v_t10_amounts AS
SELECT
    order_id,
    total_amount,
    total_amount * 0.10 AS calculated_fee
FROM demo_view_orders
WHERE tenant_id = 10;
```

`calculated_fee` is a computed expression and does not map to a writable table column. In PostgreSQL, direct columns like `total_amount` can be updated per view rules, whereas `calculated_fee` does not become writable merely by appearing in the view.

`WITH CHECK OPTION` also does not turn an expression like `calculated_fee` into a valid write target.

## 7. Multi-Row Writes: What If Just One Row Violates?

In PostgreSQL, a normal `INSERT` is **one atomic statement**. If one input row violates `CHECK OPTION` and fails the statement, other rows in **the same statement** are not committed separately.

```sql
-- PostgreSQL: test separately outside a long transaction.
INSERT INTO v_t10_drafts_checked
    (order_id, tenant_id, customer_id, status,
     total_amount, created_on)
VALUES
    (211, 10, 2011, 'DRAFT', 100.00, DATE '2026-11-11'),
    (212, 10, 2012, 'PAID',  200.00, DATE '2026-11-12');
```

- 211 matches the view.
- 212 has `status = 'PAID'`, violating the view predicate.
- **The entire `INSERT` fails**; never assume 211 was inserted on its own.

This is not a "skip bad rows" import policy. To split valid vs. invalid rows from an input batch, use a **staging table** and validation pipeline before writing to views or target tables.

### 7.1. PostgreSQL transaction errors and SAVEPOINT

In PostgreSQL, if a statement errors inside `BEGIN`, the transaction enters an **aborted** state. You cannot run normal `SELECT`/`UPDATE` statements until you issue `ROLLBACK` or roll back to a prior savepoint.

Test harness with a savepoint:

```sql
BEGIN;

SAVEPOINT before_bad_insert;

-- Run the CHECK OPTION-violating INSERT here;
-- PostgreSQL will return an error.

ROLLBACK TO SAVEPOINT before_bad_insert;

-- Continue valid statements in the transaction afterward.
ROLLBACK;
```

Remember this is a **SQL client workflow**; if your tool is configured to halt scripts on the first error, subsequent commands will not run automatically. To test errors cleanly, run each failing example **individually** on temp tables.

## 8. LOCAL and CASCADED: Issues That Surface in Nested Views

A view can select from **another view**.

Example:

```text
demo_view_orders (base table)
        |
        v
v_tenant10        -- WHERE tenant_id = 10
        |
        v
v_tenant10_drafts -- WHERE status = 'DRAFT'
```

We want to know: if `CHECK OPTION` is placed **on the upper view**, does it check:

- Only the **current view's** own condition?
- Or also conditions of **underlying views**?

Two modes exist in PostgreSQL/MySQL:

- **`LOCAL CHECK OPTION`:** checks the current view's condition; any `CHECK OPTION` explicitly declared on underlying views **remains enforced**, whereas an underlying view without a check option is not checked solely due to `LOCAL` at the upper layer.
- **`CASCADED CHECK OPTION`:** checks the current view's condition and cascades down through underlying updatable view layers per engine rules.

When no mode is specified in PostgreSQL, **`CASCADED` is the default**.

Syntax:

```sql
CREATE VIEW v_name AS
SELECT ...
FROM ...
WHERE ...
WITH LOCAL CHECK OPTION;
```

or:

```sql
CREATE VIEW v_name AS
SELECT ...
FROM ...
WHERE ...
WITH CASCADED CHECK OPTION;
```

**Do not treat `LOCAL` and `CASCADED` as synonyms.** They control how deeply view predicates are enforced when writing through nested views.

## 9. PostgreSQL Hands-On: LOCAL Checks the Current Layer

Create a base view filtering tenant 10 **without `CHECK OPTION`**:

```sql
CREATE TEMP VIEW v_tenant10 AS
SELECT
    order_id, tenant_id, customer_id,
    status, total_amount, created_on
FROM demo_view_orders
WHERE tenant_id = 10;
```

Create an upper view on top of it filtering `DRAFT` with **`LOCAL CHECK OPTION`**:

```sql
CREATE TEMP VIEW v_t10_drafts_local AS
SELECT
    order_id, tenant_id, customer_id,
    status, total_amount, created_on
FROM v_tenant10
WHERE status = 'DRAFT'
WITH LOCAL CHECK OPTION;
```

Initial result set:

```sql
SELECT order_id, tenant_id, status
FROM v_t10_drafts_local
ORDER BY order_id;
-- 101 | 10 | DRAFT
-- 105 | 10 | DRAFT
```

### 9.1. Changing tenant via LOCAL may be permitted

```sql
BEGIN;

UPDATE v_t10_drafts_local
SET tenant_id = 20
WHERE order_id = 105
RETURNING order_id, tenant_id, status;
-- 105 | 20 | DRAFT

SELECT order_id, tenant_id, status
FROM v_t10_drafts_local
ORDER BY order_id;
-- Only 101 remains.

SELECT order_id, tenant_id, status
FROM demo_view_orders
WHERE order_id = 105;
-- 105 | 20 | DRAFT

ROLLBACK;
```

Why did this update succeed?

- The **current** view `v_t10_drafts_local` has direct predicate `status = 'DRAFT'`.
- The `UPDATE` only changed `tenant_id` to 20 while keeping `status = 'DRAFT'`.
- Therefore, the **current view's `LOCAL` condition still holds**.
- The underlying view `v_tenant10` has predicate `tenant_id = 10`, **without its own `CHECK OPTION`**.
- The upper view's `LOCAL` mode **does not automatically enforce** predicates of underlying views that lack their own check option.

After updating, the row disappears from the tenant 10 base view and thus also disappears from the child view. This is the exact difference between `LOCAL` and `CASCADED`.

### 9.2. LOCAL still blocks changing status

```sql
-- Test SEPARATELY: violates the LOCAL view's direct predicate.
UPDATE v_t10_drafts_local
SET status = 'PAID'
WHERE order_id = 105;
```

Because the direct condition `status = 'DRAFT'` fails, `LOCAL CHECK OPTION` rejects the update.

**Section takeaway:** `LOCAL` stops rows from leaving **via the direct predicate of the view being written to**, but **does not guarantee the entire underlying view stack still displays the row**.

## 10. PostgreSQL Hands-On: CASCADED Also Checks Underlying Views

Create another view on the same base view, this time with **`CASCADED CHECK OPTION`**:

```sql
CREATE TEMP VIEW v_t10_drafts_cascaded AS
SELECT
    order_id, tenant_id, customer_id,
    status, total_amount, created_on
FROM v_tenant10
WHERE status = 'DRAFT'
WITH CASCADED CHECK OPTION;
```

Test two scenarios.

### 10.1. Changing status violates the current view's condition

```sql
-- Test SEPARATELY: rejected.
UPDATE v_t10_drafts_cascaded
SET status = 'PAID'
WHERE order_id = 101;
```

Reason: `status = 'DRAFT'` on the upper view is no longer true.

### 10.2. Changing tenant violates the underlying view's condition

```sql
-- Test SEPARATELY: rejected by CASCADED CHECK OPTION.
UPDATE v_t10_drafts_cascaded
SET tenant_id = 20
WHERE order_id = 105;
```

Because `v_tenant10` restricts to `tenant_id = 10`, `CASCADED` requires the updated row to pass that condition too, even though the underlying view has no `CHECK OPTION` of its own.

### 10.3. Comparison table on the same dataset

Assuming row 105 currently has `tenant_id = 10`, `status = 'DRAFT'`:

| Operation through upper view | `WITH LOCAL CHECK OPTION` | `WITH CASCADED CHECK OPTION` |
|---|---|---|
| `SET total_amount = 500` | Allowed, if other constraints pass | Allowed |
| `SET status = 'PAID'` | Rejected | Rejected |
| `SET tenant_id = 20` | Allowed if base view has no `CHECK OPTION` | Rejected |
| `INSERT` with tenant 10 and `DRAFT` | Allowed | Allowed |
| `INSERT` with tenant 20 and `DRAFT` | Allowed through `LOCAL` layer per current view's predicate | Rejected |
| `INSERT` with tenant 10 and `PAID` | Rejected | Rejected |

These outcomes apply to **stacks of PostgreSQL automatically updatable views** as defined above, without custom triggers/rules. For trigger/rule-managed views or other dialects, check engine-specific behavior.

## 11. If an Underlying View Already Has CHECK OPTION, LOCAL Cannot Bypass It

A common misconception:

> `LOCAL` only checks the current layer, so can an upper `LOCAL` view bypass an underlying view's `CHECK OPTION`?

**No.** If an underlying view already declares its own `CHECK OPTION`, writes through upper layers must still satisfy the underlying view's check per engine rules.

Create a protected base view:

```sql
CREATE TEMP VIEW v_tenant10_checked AS
SELECT
    order_id, tenant_id, customer_id,
    status, total_amount, created_on
FROM demo_view_orders
WHERE tenant_id = 10
WITH CHECK OPTION;
```

Create an upper view with `LOCAL`:

```sql
CREATE TEMP VIEW v_t10_drafts_local_on_checked AS
SELECT
    order_id, tenant_id, customer_id,
    status, total_amount, created_on
FROM v_tenant10_checked
WHERE status = 'DRAFT'
WITH LOCAL CHECK OPTION;
```

Test:

```sql
-- Test SEPARATELY: rejected by the underlying view's CHECK OPTION.
UPDATE v_t10_drafts_local_on_checked
SET tenant_id = 20
WHERE order_id = 105;
```

`status` remains `DRAFT`, so the upper view's `LOCAL` condition holds. Yet the underlying view already has `CHECK OPTION` on `tenant_id = 10`, so changing the tenant is still blocked.

| Layer | Predicate | CHECK OPTION | Effect when writing through upper view |
|---|---|---|---|
| Base view | `tenant_id = 10` | Yes | Must be satisfied |
| Upper view | `status = 'DRAFT'` | `LOCAL` | Must be satisfied |
| New row tenant 20, `DRAFT` | Passes upper, fails base | — | Rejected |

Thus, the accurate statement is: **`LOCAL` does not automatically extend checks to unprotected underlying predicates, nor does it disable existing `CHECK OPTION`s on underlying views**.

## 12. Deeper View Stacks and Default Mode

Suppose:

```text
base_orders
    |
    v
v_tenant10          WHERE tenant_id = 10
    |
    v
v_tenant10_drafts   WHERE status = 'DRAFT'
    |
    v
v_large_drafts      WHERE total_amount >= 1000
```

If `v_large_drafts` uses `LOCAL CHECK OPTION`, on its own it only checks `total_amount >= 1000`; lower conditions are checked only if those lower layers have their own `CHECK OPTION`s.

If it uses `CASCADED CHECK OPTION` across an **automatically updatable** stack unobstructed by special mechanisms, the resulting row must satisfy all of:

```sql
tenant_id = 10
AND status = 'DRAFT'
AND total_amount >= 1000
```

### 12.1. Three-layer example

```sql
CREATE TEMP VIEW v_large_t10_drafts AS
SELECT
    order_id, tenant_id, customer_id,
    status, total_amount, created_on
FROM v_t10_drafts_local
WHERE total_amount >= 1000
WITH CASCADED CHECK OPTION;
```

Suppose we insert a new row through `v_large_t10_drafts`:

```sql
-- Test separately; valid if other constraints hold.
INSERT INTO v_large_t10_drafts
    (order_id, tenant_id, customer_id,
     status, total_amount, created_on)
VALUES
    (301, 10, 3001, 'DRAFT', 1200, DATE '2026-11-20');
```

A row with `total_amount = 500` fails the upper view and is rejected. A row with `tenant_id = 20` fails the base view and is rejected under `CASCADED` scope.

### 12.2. LOCAL does not mean "check only SELECTed columns"

`CHECK OPTION` evaluates **the view definition's predicate**, even if the predicate references a column omitted from that view's `SELECT` list, provided the engine can evaluate it. "`LOCAL`" refers to **the view definition layer**, not "only displayed columns."

### 12.3. Limits with INSTEAD OF triggers/rules

In PostgreSQL, `WITH CHECK OPTION` is explicitly supported for **automatically updatable views**. Views updated via **`INSTEAD OF` triggers or rewrite rules** alter how checks apply: `LOCAL` may be checked on auto-updatable parts, while `CASCADED` does not necessarily propagate across trigger-updatable layers, and `INSTEAD` rules can cause certain view checks to be bypassed under PostgreSQL rules.

Never interpret `CASCADED` as "checks the entire base stack regardless of triggers/rules." When a view relies on triggers/rules, enforce validations inside that write mechanism or table constraints and test on your exact PostgreSQL version.

## 13. NULL and Three-Valued Logic in CHECK OPTION

SQL does not only have `TRUE` and `FALSE`; a predicate involving `NULL` can evaluate to **`UNKNOWN`**.

Example:

```sql
WHERE approved = TRUE
```

If `approved` is `NULL`, `approved = TRUE` evaluates to `UNKNOWN`, not `TRUE`.

Under `CHECK OPTION`, **written rows must genuinely satisfy the view predicate**; neither `FALSE` nor `UNKNOWN` is accepted.

### 13.1. Sample table with a nullable column

```sql
CREATE TEMP TABLE demo_reviews (
    review_id INTEGER PRIMARY KEY,
    approved BOOLEAN
);

CREATE TEMP VIEW v_approved_reviews AS
SELECT review_id, approved
FROM demo_reviews
WHERE approved = TRUE
WITH CHECK OPTION;
```

Valid insert:

```sql
INSERT INTO v_approved_reviews (review_id, approved)
VALUES (1, TRUE);
```

Two blocked operations:

```sql
-- Test SEPARATELY: approved = FALSE does not match view.
INSERT INTO v_approved_reviews (review_id, approved)
VALUES (2, FALSE);
```

```sql
-- Test SEPARATELY: approved = NULL makes predicate UNKNOWN.
INSERT INTO v_approved_reviews (review_id, approved)
VALUES (3, NULL);
```

Even though the base table allows `approved` to be `NULL`, `v_approved_reviews` accepts only rows where `approved = TRUE` evaluates to true.

### 13.2. Treating NULL as "not yet reviewed"

In domain logic, `NULL` often means "pending review." For an approved-only view, `CHECK OPTION` should continue blocking `NULL`.

For a view showing **unapproved or undecided** records, define:

```sql
CREATE TEMP VIEW v_not_approved_reviews AS
SELECT review_id, approved
FROM demo_reviews
WHERE approved = FALSE OR approved IS NULL
WITH CHECK OPTION;
```

Then inserting `approved = FALSE` or `NULL` satisfies the predicate, whereas `TRUE` does not.

**Never blindly wrap with `COALESCE(approved, FALSE)` everywhere** if you must distinguish "explicitly rejected" from "no decision yet." `NULL` handling must match domain semantics.

### 13.3. How CHECK OPTION differs from a CHECK constraint

A base table might have:

```sql
CHECK (total_amount >= 0)
```

In PostgreSQL, an ordinary table `CHECK` constraint treats **both `TRUE` and `UNKNOWN`** as passing; forbidding `NULL` requires `NOT NULL`. Conversely, for a row to appear in a view with `WHERE total_amount >= 0`, the expression must evaluate to **`TRUE`**; `UNKNOWN` is excluded from the view and rejected by `CHECK OPTION` when writing through the view.

This is a subtle distinction:

| Condition | `TRUE` | `FALSE` | `UNKNOWN` (from `NULL`) |
|---|---|---|---|
| View's `WHERE`: is row displayed? | Yes | No | No |
| `WITH CHECK OPTION` on that predicate: is write via view valid? | Yes, if other constraints pass | No | No |
| Ordinary PostgreSQL table `CHECK (predicate)` | Accepted | Rejected | Accepted; add `NOT NULL` to forbid `NULL` |

Do not view `CHECK OPTION` as a mere clone of a `CHECK` constraint: **their operation scopes and `UNKNOWN` handling differ**.

## 14. INSERT, UPDATE, and DELETE Through a View with CHECK OPTION

### 14.1. INSERT

If an `INSERT` through a view produces a row violating any predicate in `CHECK OPTION` scope, the statement is rejected. Omitting columns in `INSERT` does not make the DBMS inject `WHERE` conditions as default values.

### 14.2. UPDATE

A row already visible in the view can be updated, provided the **post-update** row still satisfies checked predicates. Therefore:

```sql
-- Valid if row 101 remains a tenant-10 DRAFT:
UPDATE v_t10_drafts_checked
SET total_amount = 200
WHERE order_id = 101;
```

```sql
-- Blocked because row 101 would leave the DRAFT set:
UPDATE v_t10_drafts_checked
SET status = 'PAID'
WHERE order_id = 101;
```

`CHECK OPTION` does not "auto-coerce `PAID` back to `DRAFT`"; it blocks the violating write.

### 14.3. DELETE

`DELETE` **does not produce a new row state that must appear in the view**, because the row is removed. Thus `CHECK OPTION` does not force deleted rows to "remain visible" after `DELETE`.

```sql
BEGIN;

DELETE FROM v_t10_drafts_checked
WHERE order_id = 101
RETURNING order_id;
-- Deletes row 101 if privileges, FKs, and triggers allow.

ROLLBACK;
```

Behavior:

- Only rows currently in the view (e.g., 101, 105) can be targeted by `DELETE` through a simple view.
- `CHECK OPTION` does not forbid deleting a visible `DRAFT` row.
- `DELETE` remains subject to privileges, FKs, triggers, Row-Level Security, and DBMS updatable-view rules.

**If the requirement is "do not allow deleting drafts," `CHECK OPTION` cannot enforce it.** Use privileges, triggers/rules, RLS, or API policies.

### 14.4. Hidden rows cannot be "pulled in" via UPDATE

Suppose order 102 is `PAID`. Running:

```sql
UPDATE v_t10_drafts_checked
SET status = 'DRAFT'
WHERE order_id = 102;
```

typically affects **0 rows**, because order 102 is not in the `DRAFT` view's initial row set. `CHECK OPTION` checks writes performed on rows seen by the view; it does not let an `UPDATE` reach hidden rows just because the new value would qualify for the view.

Transitioning a `PAID` order back to `DRAFT` requires an authorized write path that can see it, alongside applicable business validations.

## 15. Limits of CHECK OPTION: It Is Not an Authorization System

A major risk is treating a filtered view as **the sole security boundary**.

Example:

```sql
CREATE VIEW v_tenant10_orders AS
SELECT *
FROM orders
WHERE tenant_id = 10
WITH CHECK OPTION;
```

If a user still holds privileges to run:

```sql
UPDATE orders
SET tenant_id = 20
WHERE order_id = 101;
```

directly on `orders`, they **bypass the view write path**. `CHECK OPTION` constrains only operations **executed through the view under the corresponding view mechanism**, not every statement touching the base table across all roles.

### 15.1. CHECK OPTION does not restrict SELECT

`CHECK OPTION` constrains **post-write values**. Which rows can be read is governed by the **view's `SELECT` definition**, privileges, RLS, and view security settings.

In other words:

- The view's `WHERE tenant_id = 10` filters rows returned by the view.
- `WITH CHECK OPTION` adds post-write validation on writes through the view.
- `GRANT`/`REVOKE`, base-table privileges, RLS policies, and security modes control who can use which read/write paths.

A view with `CHECK OPTION` does not prevent SQL injection, enforce API caller identity, validate tenant claims, or secure base tables.

### 15.2. PostgreSQL view security definer/invoker and RLS

Under standard behavior, PostgreSQL views distinguish **view owner** vs. **caller** privileges when accessing base tables. PostgreSQL 15+ provides `security_invoker` on views where appropriate; RLS and base-table privileges also interact with specific rules.

`CHECK OPTION` **does not govern those policies**. When using views in multi-tenant systems:

1. Grant exact `SELECT`/`INSERT`/`UPDATE`/`DELETE` privileges allowed through the view.
2. Restrict direct write paths to base tables if needed.
3. Derive tenant identity from server-verified authentication context, never trusting arbitrary client-supplied tenant IDs.
4. Consider **RLS** on base tables for row-level protection across all access paths.
5. Audit `SECURITY DEFINER`/`INVOKER`, view ownership, `search_path`, and called functions/triggers.

**`CHECK OPTION` enforces view-set consistency; it never replaces defense-in-depth security.**

### 15.3. Tenant-filtered views do not sanitize client-supplied IDs

With a tenant 10 view:

```sql
WHERE tenant_id = 10
WITH CHECK OPTION
```

an `INSERT` with `tenant_id = 20` is blocked, but only **when the `INSERT` goes through the view**. In real multi-tenant systems, design APIs and roles so callers cannot arbitrarily pass tenant IDs or write via unconstrained paths.

Moreover, hard-coding `WHERE tenant_id = 10` suits only demos or fixed partitioning. A SaaS with thousands of tenants typically uses RLS with controlled session/role settings rather than manually creating thousands of views.

## 16. CHECK OPTION and Base-Table Constraints

`CHECK OPTION` addresses **only one constraint**: rows inserted/updated through the view must fall inside the result set the view represents.

All other constraints remain active:

| Mechanism | Primary protection | Can CHECK OPTION replace it? |
|---|---|---|
| `PRIMARY KEY` | Unique, non-`NULL` identifier | No |
| `UNIQUE` | Uniqueness across constrained columns/expressions | No |
| `NOT NULL` | Required non-null values | No |
| Table `CHECK` | Column/row domain rules | No |
| `FOREIGN KEY` | Referential integrity | No |
| `WITH CHECK OPTION` | Post-`INSERT`/`UPDATE` row satisfies view filter | Its specific scope |
| `GRANT`/`REVOKE` | Operation authorization | No |
| RLS | Row-level read/write policies | No |
| Triggers | Custom logic, auditing, business rules | No |
| Transactions/locks | Atomicity, isolation, concurrency | No |

### 16.1. A row passing the view can still fail CHECK

```sql
-- Both status and tenant satisfy the view's CHECK OPTION,
-- yet the negative amount violates the base table's CHECK constraint.
INSERT INTO v_t10_drafts_checked
    (order_id, tenant_id, customer_id,
     status, total_amount, created_on)
VALUES
    (220, 10, 2220, 'DRAFT', -50, DATE '2026-11-20');
```

PostgreSQL rejects it because `total_amount >= 0` is enforced on the base table.

### 16.2. A row passing the view can still collide on PK

```sql
-- order_id = 101 already exists in the base table.
INSERT INTO v_t10_drafts_checked
    (order_id, tenant_id, customer_id,
     status, total_amount, created_on)
VALUES
    (101, 10, 2221, 'DRAFT', 100, DATE '2026-11-20');
```

The view predicate passes, yet `PRIMARY KEY(order_id)` is violated. `CHECK OPTION` does not generate new keys or ignore unique violations.

### 16.3. A view missing required columns cannot insert by itself

If a base table requires `tenant_id NOT NULL` while the view omits `tenant_id` and has no default/trigger supplying it, `INSERT` through the view fails. `CHECK OPTION` does not supply `tenant_id = 10` just because the view filters on it.

Example:

```sql
CREATE TEMP VIEW v_tenant10_slim AS
SELECT order_id, customer_id, total_amount, created_on
FROM demo_view_orders
WHERE tenant_id = 10
WITH CHECK OPTION;
```

`v_tenant10_slim` can be read and can update exposed writable columns, yet inserting a new row without supplying required `tenant_id`/`status` still hits base-table defaults and `NOT NULL` checks. Against our sample schema, those omitted columns make `INSERT` invalid.

## 17. Views with JOIN, GROUP BY, or Expressions: CHECK OPTION Does Not Fix Writability

A view grouped by tenant:

```sql
CREATE TEMP VIEW v_tenant_revenue AS
SELECT tenant_id, SUM(total_amount) AS total_revenue
FROM demo_view_orders
WHERE status = 'PAID'
GROUP BY tenant_id;
```

You cannot run:

```sql
INSERT INTO v_tenant_revenue (tenant_id, total_revenue)
VALUES (10, 5000);
```

expecting PostgreSQL to know how many orders to create, for which customers, or with which statuses. Aggregate views are not automatically updatable. Adding `CHECK OPTION` does not invent data-distribution rules.

### 17.1. JOINs can make write targets ambiguous

```sql
CREATE TEMP VIEW v_order_details AS
SELECT o.order_id, o.customer_id, o.total_amount
FROM demo_view_orders AS o
JOIN some_customers AS c
  ON c.customer_id = o.customer_id;
```

This example assumes `some_customers` exists to illustrate `JOIN` structure; **do not run it on the sample dataset without creating that table**.

With multiple tables, a single `UPDATE` can be ambiguous regarding which table's row changes or how uniqueness/join multiplicity behaves. Each DBMS defines its own `JOIN`-view updatability rules. PostgreSQL does not auto-update `JOIN` views the way it updates single-table views.

When DML is needed through complex views, you can use `INSTEAD OF` triggers where supported by the DBMS. In that case, verify **`CHECK OPTION` semantics** and enforce validation inside the write layer—do not assume `CHECK OPTION` works identically to simple views.

### 17.2. Computed columns remain read-only

```sql
CREATE TEMP VIEW v_order_with_tax AS
SELECT
    order_id,
    total_amount,
    total_amount * 1.08 AS display_amount
FROM demo_view_orders;
```

`display_amount` is an expression with no identically named base column for direct updates. You can update `total_amount` through an eligible auto-updatable view, but you cannot edit `display_amount` expecting PostgreSQL to invert the math and update `total_amount`.

`CHECK OPTION` does not make computed columns writable either.

## 18. PostgreSQL: Testing DELETE and UPDATE Inside a Transaction

A controlled test workflow:

```sql
BEGIN;

-- Test an UPDATE that stays inside the view.
UPDATE v_t10_drafts_checked
SET total_amount = total_amount + 25
WHERE order_id = 101
RETURNING order_id, total_amount;

-- Test DELETE on a visible row.
DELETE FROM v_t10_drafts_checked
WHERE order_id = 105
RETURNING order_id;

-- Inspect the base table within the same transaction.
SELECT order_id, tenant_id, status, total_amount
FROM demo_view_orders
WHERE order_id IN (101, 105)
ORDER BY order_id;

-- Restore practice data.
ROLLBACK;
```

Semantic outcomes:

- Updating 101 succeeds as long as the new total is non-negative and the row stays a tenant-10 `DRAFT`.
- Deleting 105 deletes row 105 through the view, subject to privileges and FKs/triggers.
- After `ROLLBACK`, the base table reverts to its pre-transaction state.

**Key distinction:** transaction `ROLLBACK` undoes uncommitted DML in PostgreSQL; it is not how `CHECK OPTION` "reverts" invalid rows. `CHECK OPTION` **rejects invalid operations immediately at write time**, whereas transactions control committing or rolling back valid/failed units of work.

## 19. MySQL: WITH LOCAL/CASCADED CHECK OPTION

MySQL supports:

```sql
-- MySQL: assuming orders table has matching columns.
CREATE VIEW v_tenant10_orders AS
SELECT order_id, tenant_id, customer_id, status, total_amount
FROM orders
WHERE tenant_id = 10
WITH CASCADED CHECK OPTION;
```

and:

```sql
CREATE VIEW v_tenant10_drafts AS
SELECT order_id, tenant_id, customer_id, status, total_amount
FROM v_tenant10_orders
WHERE status = 'DRAFT'
WITH LOCAL CHECK OPTION;
```

The `LOCAL`/`CASCADED` ideas match what we learned:

- `LOCAL` focuses on the current view's predicate while **respecting existing check options** on underlying views.
- `CASCADED` checks the current view and related underlying views under MySQL's rules.
- MySQL's default when `WITH CHECK OPTION` omits a mode is `CASCADED`.

### 19.1. Not every MySQL view is updatable

MySQL has its own **updatability** rules; views processed with `ALGORITHM = TEMPTABLE` are not updatable like views that can merge and map directly to base tables.

Example:

```sql
-- MySQL: TEMPTABLE views normally disallow DML through the view.
CREATE ALGORITHM = TEMPTABLE VIEW v_paid_totals AS
SELECT tenant_id, SUM(total_amount) AS total_amount
FROM orders
WHERE status = 'PAID'
GROUP BY tenant_id;
```

The reason this view is non-updatable is not `CHECK OPTION`: grouping and `TEMPTABLE` materialization eliminate direct row mapping. Never expect adding `WITH CHECK OPTION` to make it insertable/updatable.

### 19.2. SQL SECURITY and CHECK OPTION serve different goals

MySQL lets you configure `SQL SECURITY DEFINER`/`INVOKER` on a view. That controls the privilege-checking context, whereas `CHECK OPTION` checks whether **the post-write row satisfies the view's filter**.

Never equate `SQL SECURITY DEFINER` with `WITH CHECK OPTION`, and never use `CHECK OPTION` as a substitute for database privileges.

### 19.3. MySQL and MariaDB differ by version

MariaDB shares similar view syntax and `WITH [CASCADED | LOCAL] CHECK OPTION` across many versions, yet MySQL and MariaDB are distinct products. Always verify your exact version's rules on view updatability, view algorithms, privileges, triggers, and error reporting.

## 20. SQL Server: WITH CHECK OPTION Without PostgreSQL-Style LOCAL/CASCADED

SQL Server (T-SQL) also supports `WITH CHECK OPTION` in `CREATE VIEW`:

```sql
-- SQL Server Database Engine. Assumes dbo.orders exists.
CREATE VIEW dbo.v_draft_orders
AS
SELECT
    order_id, tenant_id, customer_id, status, total_amount
FROM dbo.orders
WHERE tenant_id = 10
  AND status = 'DRAFT'
WITH CHECK OPTION;
```

If the view is updatable, SQL Server uses `CHECK OPTION` to prevent edits through the view that make rows violate the view's visibility criteria per view rules. For example, updating a `DRAFT` order's `status` to `PAID` through a view with `CHECK OPTION` is rejected.

### 20.1. Do not copy LOCAL/CASCADED into T-SQL

Do not assume:

```sql
-- Not standard T-SQL syntax like PostgreSQL/MySQL:
WITH LOCAL CHECK OPTION
```

is a standard SQL Server option. SQL Server has `WITH CHECK OPTION`, without PostgreSQL/MySQL's `LOCAL`/`CASCADED` keywords in view definitions.

### 20.2. SQL Server also restricts updatable views

SQL Server allows updating certain joined views if column and single-target-table rules are met, or using `INSTEAD OF` triggers for custom logic. Views with aggregates, `DISTINCT`, `GROUP BY`, or non-updatable expressions do not become writable just by adding `CHECK OPTION`.

### 20.3. CREATE VIEW is a standalone batch statement

In SQL Server, `CREATE VIEW` must typically be **the first statement in a batch**. In SQL Server Management Studio, authors place `GO` before/after view creation when other DDL statements share the script.

`GO` is a SQL Server tool batch separator, **not SQL syntax sent verbatim through every JDBC API**. The example above is a standalone `CREATE VIEW`; when executing over JDBC, do not inject `GO` into SQL strings if the driver does not support tool batch commands.

## 21. Oracle Database: WITH CHECK OPTION with Custom Constraint Naming

Oracle Database allows views with `WITH CHECK OPTION`. Example:

```sql
-- Oracle Database: assumes ORDERS has matching columns.
CREATE VIEW v_draft_orders AS
SELECT
    order_id, tenant_id, customer_id, status, total_amount
FROM orders
WHERE tenant_id = 10
  AND status = 'DRAFT'
WITH CHECK OPTION;
```

Oracle also allows naming the **`CHECK OPTION` constraint** using:

```sql
CREATE VIEW v_draft_orders_named AS
SELECT
    order_id, tenant_id, customer_id, status, total_amount
FROM orders
WHERE tenant_id = 10
  AND status = 'DRAFT'
WITH CHECK OPTION CONSTRAINT ck_v_draft_orders;
```

The constraint name helps identify the view check in Oracle's schema metadata and error messages. It is **not** the same syntax as PostgreSQL's `ON CONFLICT ON CONSTRAINT` or table-level `CHECK`.

### 21.1. READ ONLY vs. CHECK OPTION

Oracle also supports:

```sql
-- Oracle
CREATE VIEW v_read_only_orders AS
SELECT order_id, tenant_id, status
FROM orders
WHERE tenant_id = 10
WITH READ ONLY;
```

- `WITH CHECK OPTION`: allows valid DML through an updatable view, blocking rows that leave the view's set.
- `WITH READ ONLY`: **forbids DML through the view** by design.

These represent two distinct policies: "writable within the set" vs. "read-only."

### 21.2. Do not copy PostgreSQL's LOCAL/CASCADED verbatim

Oracle has its own rules for nested views, updatable join views, triggers, and check options, but `WITH LOCAL CHECK OPTION`/`WITH CASCADED CHECK OPTION` are not standard Oracle `CREATE VIEW` clauses like in PostgreSQL/MySQL.

For `JOIN` views, Oracle enforces rules on **key-preserved tables** and updatable columns. When using `INSTEAD OF` triggers, consult Oracle's documentation on view check options and enforce constraints on the write path.

## 22. SQLite: Ordinary Views Are Read-Only, No Native WITH CHECK OPTION

SQLite supports `CREATE VIEW`, yet **ordinary views are read-only** for `INSERT`, `UPDATE`, and `DELETE`. SQLite does not support `WITH CHECK OPTION` like PostgreSQL/MySQL/SQL Server/Oracle.

```sql
-- SQLite: read-only view.
CREATE VIEW v_draft_orders AS
SELECT order_id, tenant_id, customer_id, status, total_amount
FROM orders
WHERE tenant_id = 10
  AND status = 'DRAFT';
```

To perform DML through a view, SQLite provides **`INSTEAD OF` triggers** to define actual operations on base tables. In that setup, the trigger itself must enforce data restriction rules.

### 22.1. Illustrating INSERT through a view with trigger validation

Assume SQLite has table:

```sql
-- SQLite: run in a test database.
CREATE TABLE orders (
    order_id INTEGER PRIMARY KEY,
    tenant_id INTEGER NOT NULL,
    customer_id INTEGER NOT NULL,
    status TEXT NOT NULL,
    total_amount NUMERIC NOT NULL
);
```

Create the view:

```sql
CREATE VIEW v_draft_t10 AS
SELECT order_id, tenant_id, customer_id, status, total_amount
FROM orders
WHERE tenant_id = 10
  AND status = 'DRAFT';
```

Create a trigger that validates before inserting into the base table:

```sql
-- SQLite
CREATE TRIGGER tr_v_draft_t10_insert
INSTEAD OF INSERT ON v_draft_t10
BEGIN
    SELECT CASE
        WHEN NEW.tenant_id IS NULL
          OR NEW.tenant_id <> 10
          OR NEW.status IS NULL
          OR NEW.status <> 'DRAFT'
        THEN RAISE(ABORT, 'Row is outside v_draft_t10')
    END;

    INSERT INTO orders (
        order_id, tenant_id, customer_id,
        status, total_amount
    )
    VALUES (
        NEW.order_id, NEW.tenant_id, NEW.customer_id,
        NEW.status, NEW.total_amount
    );
END;
```

Then:

```sql
-- Permitted.
INSERT INTO v_draft_t10
    (order_id, tenant_id, customer_id, status, total_amount)
VALUES
    (1, 10, 100, 'DRAFT', 100);

-- Rejected by trigger.
INSERT INTO v_draft_t10
    (order_id, tenant_id, customer_id, status, total_amount)
VALUES
    (2, 20, 200, 'DRAFT', 200);
```

This is a **programmatic partial equivalent** for data validation, not native `WITH CHECK OPTION` support in SQLite. The example only defines **`INSTEAD OF INSERT`**; supporting `UPDATE`/`DELETE` through the view requires separate triggers, specifying editable columns, handling errors, and enforcing FKs/permissions in the application.

**Note:** SQLite `CHECK`, `NOT NULL`, FK enforcement, and base-table triggers still need proper configuration. A simple view trigger does not replace proper schemas or application-level tenant controls.

## 23. Quick Syntax Comparison Across DBMSs

| DBMS | Native `WITH CHECK OPTION` in views? | `LOCAL` / `CASCADED` | Notes |
|---|---|---|---|
| **PostgreSQL** | Yes, on eligible automatically updatable views | Yes; defaults to `CASCADED` | Nested views, triggers/rules have exceptions |
| **MySQL** | Yes, on updatable views | Yes; defaults to `CASCADED` | Separate updatability and `ALGORITHM` rules |
| **MariaDB** | Yes, in versions supporting updatable views | Yes with matching syntax | Verify exact version |
| **SQL Server** | Yes | Not PG/MySQL's keyword pair | Uses `WITH CHECK OPTION` |
| **Oracle** | Yes | Not PG/MySQL's keyword pair | Has `WITH CHECK OPTION CONSTRAINT name` and `WITH READ ONLY` |
| **SQLite** | No native `CHECK OPTION` | Not applicable | Views are read-only unless backed by `INSTEAD OF` triggers |

Sharing the `WITH CHECK OPTION` keyword does not mean **`INSERT`/`UPDATE` through `JOIN` views**, trigger interactions, privileges, or edge cases behave identically across engines.

## 24. CHECK OPTION Cannot Control Every Way Data Changes

Consider the checked view:

```sql
CREATE TEMP VIEW v_t10_drafts_checked2 AS
SELECT order_id, tenant_id, customer_id, status, total_amount, created_on
FROM demo_view_orders
WHERE tenant_id = 10 AND status = 'DRAFT'
WITH CHECK OPTION;
```

An application might execute:

```sql
-- Direct write to base table, bypassing the view:
UPDATE demo_view_orders
SET status = 'PAID'
WHERE order_id = 101;
```

If the caller has `UPDATE` privileges on the base table and no other business constraint stops it, this succeeds. Subsequent reads from the view change, even though the view has `CHECK OPTION`. There is no contradiction: `CHECK OPTION` guards **writes routed through the view**, not every SQL statement touching the base table.

Architectural implications:

- If users should only modify drafts via the view, **do not grant** unconstrained `UPDATE` access on the base table.
- If transitioning to `PAID` is valid through a dedicated service, that service can use a separate write path with its own privileges and validations.
- If certain states/values must never exist anywhere in the base table, define **`CHECK` constraints/triggers/RLS** at the table layer rather than relying solely on views.
- When migrations, batch jobs, or triggers write data, verify whether those paths go through the view or bypass it.

## 25. CHECK OPTION and ON CONFLICT / Upsert

In PostgreSQL, `INSERT ... ON CONFLICT` handles unique-key collisions by skipping or updating. When combined with a view using `CHECK OPTION`, separate two goals:

1. **Unique conflict:** two rows share the same key, requiring `DO NOTHING` or `DO UPDATE` per conflict target.
2. **View check:** does a row written through the view stay within the view's permitted set?

These **do not replace each other**. `CHECK OPTION` is not `ON CONFLICT`, and upserting on a duplicate key does not guarantee the post-write row satisfies the view predicate.

Specifically, whether and how `ON CONFLICT` works when **the `INSERT` target is a view** depends on PostgreSQL version, auto-updatability, and triggers; never assume every updatable view supports all `ON CONFLICT DO UPDATE` variants identically to a base table.

A practical design is typically:

- Run **upserts directly on target tables with proper unique constraints** to protect uniqueness.
- Enforce **`CHECK`/`NOT NULL`/`FK`, RLS, and transactions** at the table layer for data integrity and authorization.
- When offering a view-based write API, use **`WITH CHECK OPTION`** to bound writes through the view and test how these mechanisms interact.

Never use `ON CONFLICT DO NOTHING` to silently drop rows violating a view predicate; a row outside the view is a **data-scope violation**, not a duplicate key.

## 26. Common Mistakes

| Mistake | Consequence | Correct understanding |
|---|---|---|
| "The view's `WHERE` blocks invalid `INSERT`s" | Rows invisible through the view can still be inserted | Use `WITH CHECK OPTION` when the view is updatable and post-write checks are needed |
| "`CHECK OPTION` lets you update any record into the view" | `UPDATE` affects 0 rows because the record is hidden initially | Only rows currently visible in the view are targeted by standard view `UPDATE`s |
| "`CHECK OPTION` auto-fills `tenant_id`/`status` from `WHERE`" | `INSERT` fails due to missing required columns | Use `DEFAULT`s, explicit input columns, or proper write handlers |
| "`CHECK OPTION` guarantees uniqueness on the table" | Duplicates, negative amounts, or bad FKs can still happen | Keep `PK`/`UNIQUE`/`CHECK`/`FK` on base tables |
| "`CHECK OPTION` blocks `DELETE`" | `DELETE` on visible rows is still permitted | Use privileges/RLS/triggers to restrict `DELETE` |
| "`LOCAL` always checks every view layer" | Edits can escape unprotected underlying predicates | Use `CASCADED` to enforce across eligible auto-updatable layers |
| "`LOCAL` lets you bypass underlying `CHECK OPTION`s" | Violating a protected base view still fails | Existing `CHECK OPTION`s on underlying views remain active |
| "`CASCADED` definitely crosses all `INSTEAD OF` triggers/rules" | Trigger-handled views have distinct semantics | Enforce checks on the write path itself and consult engine docs |
| "`CHECK OPTION` accepts `UNKNOWN` from `NULL`" | Row is rejected because `WHERE` is not `TRUE` | Must evaluate to `TRUE`; handle `NULL` explicitly |
| "`CHECK` constraints and `CHECK OPTION` treat `NULL` identically" | Misjudging missing-value behavior | PostgreSQL `CHECK` accepts `UNKNOWN`; view `CHECK OPTION` does not |
| "`CHECK OPTION` makes `GROUP BY` views updatable" | `INSERT`/`UPDATE` still cannot map to base rows | Updatability is an independent requirement |
| "Having `CHECK OPTION` means no privilege checks are needed" | Direct writes to base tables bypass the view | Design privileges/RLS/APIs properly |
| "A `VIEW` is a materialized view" | Misunderstanding where data is stored | Ordinary views define queries; materialized views are distinct objects |
| "SQLite supports `WITH CHECK OPTION`" | Syntax error | SQLite simulates it with `INSTEAD OF` triggers when needed |
| "SQL Server/Oracle share `WITH LOCAL CHECK OPTION`" | Dialect error | Use syntax supported by each engine |
| "One bad row in a multi-row `INSERT` gets skipped" | The entire PostgreSQL statement fails | Use staging, validation, and transactions |
| "Tenant ID alone is a global primary key" | Risk of cross-tenant updates across paths | Use composite keys, authorization, and proper tenant filters |
| "Running through a view is always faster or slower" | No basis without an execution plan | Measure on your actual DBMS, indexes, and workload |

## 27. Practice Exercises with Answers

### Exercise 1. Spotting a disappearing row

A view is defined as:

```sql
CREATE VIEW v_drafts AS
SELECT order_id, status
FROM orders
WHERE status = 'DRAFT';
```

You run:

```sql
UPDATE v_drafts
SET status = 'PAID'
WHERE order_id = 1;
```

**Question:** if the view is updatable and lacks `CHECK OPTION`, what happens?

**Answer:** the base-table update succeeds, and row 1 **no longer appears** in `v_drafts` because it is no longer `DRAFT`. A view's `WHERE` clause does not automatically prevent post-write rows from leaving the view.

### Exercise 2. Adding CHECK OPTION

**Requirement:** create a view allowing writes only on tenant 10 `DRAFT` orders and validating rows after writing.

**PostgreSQL Answer:**

```sql
CREATE VIEW v_t10_drafts AS
SELECT order_id, tenant_id, customer_id, status, total_amount
FROM orders
WHERE tenant_id = 10
  AND status = 'DRAFT'
WITH CHECK OPTION;
```

The view must be an eligible updatable view and the caller must hold appropriate privileges. In PostgreSQL, `CASCADED` is the default when omitted.

### Exercise 3. Predicting a wrong-tenant INSERT

```sql
INSERT INTO v_t10_drafts
    (order_id, tenant_id, customer_id, status, total_amount)
VALUES (500, 20, 2500, 'DRAFT', 300);
```

**Answer:** rejected by `CHECK OPTION` because `tenant_id = 20` fails `tenant_id = 10`. Even though price and status are valid for the base table, they are invalid when written through this view.

### Exercise 4. Predicting a valid UPDATE

```sql
UPDATE v_t10_drafts
SET total_amount = 350
WHERE order_id = 101;
```

**Answer:** if row 101 is a tenant-10 `DRAFT` and 350 satisfies table constraints, the update through the view is accepted because it does not violate the view condition.

### Exercise 5. LOCAL on nested views

Suppose:

```sql
CREATE VIEW v_tenant10 AS
SELECT * FROM orders WHERE tenant_id = 10;

CREATE VIEW v_local_drafts AS
SELECT * FROM v_tenant10 WHERE status = 'DRAFT'
WITH LOCAL CHECK OPTION;
```

**Question:** what happens in PostgreSQL when changing `tenant_id` from 10 to 20 while keeping `status = 'DRAFT'` through `v_local_drafts`?

**Answer:** it may be permitted because the upper layer's `LOCAL` only checks its direct predicate `status = 'DRAFT'`; the base view has no `CHECK OPTION` to block `tenant_id = 20`. Afterward, the row disappears from both views because it no longer belongs to tenant 10.

### Exercise 6. CASCADED blocks the base-layer condition

Replace the upper view with:

```sql
CREATE VIEW v_cascaded_drafts AS
SELECT * FROM v_tenant10 WHERE status = 'DRAFT'
WITH CASCADED CHECK OPTION;
```

**Answer:** updating `tenant_id = 20` is rejected, because `CASCADED` also checks the underlying view's `tenant_id = 10` predicate.

### Exercise 7. LOCAL on an already-protected base view

`v_tenant10` has `WITH CHECK OPTION`; `v_local_drafts` has `WITH LOCAL CHECK OPTION`.

**Question:** can you change tenant from 10 to 20 through the upper view?

**Answer:** no. The base view's `CHECK OPTION` remains active; `LOCAL` on the upper view does not disable `CHECK OPTION`s declared below it.

### Exercise 8. NULL in a view predicate

```sql
CREATE VIEW v_approved AS
SELECT review_id, approved
FROM reviews
WHERE approved = TRUE
WITH CHECK OPTION;
```

**Question:** is inserting `approved = NULL` valid through the view, even if the base table allows `NULL`?

**Answer:** no. `approved = TRUE` evaluates to `UNKNOWN` when `approved` is `NULL`; the row fails the view predicate and is rejected by `CHECK OPTION`.

### Exercise 9. Is DELETE blocked by CHECK OPTION?

**Question:** what happens when deleting an order visible in `v_t10_drafts_checked`?

**Answer:** `CHECK OPTION` is not a policy forbidding `DELETE`. `DELETE` succeeds if the view is updatable, the role has privileges, and constraints/triggers allow. There is no "post-`DELETE` row" required to satisfy the predicate.

### Exercise 10. Views with GROUP BY

**Question:** does adding `WITH CHECK OPTION` to `SELECT tenant_id, COUNT(*) FROM orders GROUP BY tenant_id` allow `INSERT`ing into the view?

**Answer:** no. Such aggregate views lack automatic DML mapping to base rows, so `CHECK OPTION` cannot make them updatable.

### Exercise 11. Direct write path to the base table

**Question:** can an account with direct `UPDATE` privilege on `orders` change `status` to `PAID` despite a `DRAFT` view with `CHECK OPTION`?

**Answer:** yes, unless blocked by other constraints, privileges, RLS, or triggers. `CHECK OPTION` guards writes through the view, not direct writes to the base table.

### Exercise 12. MySQL and LOCAL/CASCADED

**Question:** does MySQL support `LOCAL`/`CASCADED`, and what is the default when `WITH CHECK OPTION` omits the mode?

**Answer:** MySQL supports **`LOCAL`** and **`CASCADED`**; the default is **`CASCADED`** on eligible views. MySQL's updatable-view rules still apply.

### Exercise 13. SQL Server

**Requirement:** show `CHECK OPTION` syntax for SQL Server.

**Answer:**

```sql
CREATE VIEW dbo.v_active_orders
AS
SELECT order_id, status
FROM dbo.orders
WHERE status = 'DRAFT'
WITH CHECK OPTION;
```

Do not use `WITH LOCAL/CASCADED CHECK OPTION` like PostgreSQL/MySQL in T-SQL.

### Exercise 14. Oracle READ ONLY vs. CHECK OPTION

**Question:** do `WITH READ ONLY` and `WITH CHECK OPTION` mean the same thing?

**Answer:** no. `READ ONLY` intentionally **forbids DML through the view**; `CHECK OPTION` permits writes through an updatable view when post-write rows satisfy checked predicates.

### Exercise 15. SQLite

**Question:** why can't you copy a PostgreSQL `CREATE VIEW ... WITH CHECK OPTION` statement directly into SQLite?

**Answer:** SQLite has no native `CHECK OPTION` on views. SQLite views are read-only; handling DML through views requires `INSTEAD OF` triggers that explicitly validate data on the write path.

### Exercise 16. Multi-row INSERT with one bad row

**Scenario:** a PostgreSQL `INSERT` through a view with `CHECK OPTION` supplies two rows: row 1 matches tenant/status, row 2 has the wrong status.

**Answer:** the entire normal `INSERT` statement fails under PostgreSQL's statement atomicity; never assume row 1 committed independently. To separate valid/invalid rows from an import file, stage and validate first.

### Exercise 17. Hidden required column

**Scenario:** a view selects only `order_id` and `total_amount` from a table with `tenant_id NOT NULL` and no default. The view has `WHERE tenant_id = 10 WITH CHECK OPTION`.

**Question:** does an `INSERT` supplying only ID and amount auto-fill tenant 10?

**Answer:** no. A view predicate is not a default value. An `INSERT` missing required base-table columns fails unless another valid mechanism supplies them.

### Exercise 18. Secure multi-tenant design

**Scenario:** each tenant has a view filtering by `tenant_id`, yet the application account still has direct `UPDATE` access to the base table.

**Answer:** `CHECK OPTION` on views is insufficient. Restrict direct privileges, enforce server-side tenant context, consider RLS, and scope keys properly. A filtered view is only **one layer of data protection**.

## 28. End-of-Lesson Quick Reference

| Question | Short answer |
|---|---|
| Is `WHERE` in a view enough to block out-of-scope writes? | **No**, if the view is updatable without `CHECK OPTION` |
| When does `CHECK OPTION` validate? | On `INSERT`/`UPDATE` through the view, checking the post-write row against applicable predicates |
| Are rows failing the view condition accepted? | **No**; the predicate must evaluate to `TRUE` |
| Are `NULL`s making the predicate `UNKNOWN` accepted? | **No** |
| Does `CHECK OPTION` generate `DEFAULT`s for hidden columns? | **No** |
| Does `CHECK OPTION` forbid `DELETE`? | **No**; `DELETE` follows privilege/FK/trigger rules |
| How do `LOCAL` and `CASCADED` differ? | Scope of view predicates enforced across layers |
| If a base view has `CHECK OPTION`, can an upper `LOCAL` view bypass it? | **No** |
| Does `CASCADED` always cross `INSTEAD OF` triggers/rules? | **Never assume so** |
| Does a `GROUP BY` view become updatable with `CHECK OPTION`? | **No** |
| Does `CHECK OPTION` replace `UNIQUE`/`FK`/`CHECK`/`NOT NULL`? | **No** |
| Does `CHECK OPTION` replace privileges/RLS? | **No** |
| Do PostgreSQL/MySQL support `LOCAL`/`CASCADED`? | **Yes**, within their respective feature rules |
| Do SQL Server/Oracle use the same `LOCAL`/`CASCADED` syntax? | **No** |
| Does SQLite have native `CHECK OPTION`? | **No**; usually requires `INSTEAD OF` triggers |

## 29. Principles for Applying This in System Design

When writes through a view are needed, a helpful thought process is:

1. **Define the view's set semantics:** e.g., "tenant 10 `DRAFT` orders" or "approved records."
2. **Confirm the view is genuinely updatable** under your DBMS and SQL structure. Views with `GROUP BY`/`JOIN`/complex expressions do not become updatable just by adding `CHECK OPTION`.
3. **Decide which edits users may make:** changing amounts? changing statuses? reassigning tenants? deleting rows?
4. **Enable `CHECK OPTION` when post-write rows must remain in the view.** For nested views, choose `LOCAL` or `CASCADED` matching the protection scope.
5. **Keep base-table constraints intact:** `PK`/`UNIQUE`, `NOT NULL`, `CHECK`, `FK`, and defaults operate independently of `CHECK OPTION`.
6. **Test both `INSERT` and `UPDATE`:** valid rows, wrong tenant, wrong status, `NULL`, duplicate keys, missing required columns, and `DELETE`.
7. **Inspect the actual write path:** if a view uses `INSTEAD OF` triggers/rules, know where checks execute; do not infer solely from syntax.
8. **Enforce privileges:** a `CHECK OPTION` view is insufficient if roles have unrestricted `UPDATE` access on base tables; evaluate RLS and tenant authorization.
9. **Reconcile after writes:** check affected row counts and inspect both base tables and views; use transactions/rollbacks when testing.
10. **Respect SQL dialects:** PostgreSQL/MySQL/MariaDB support `LOCAL`/`CASCADED`; SQL Server/Oracle use different syntax; SQLite typically needs replacement triggers.

**Conclusion:** `WITH CHECK OPTION` is a vital safeguard when **writing through conditional views**: it prevents an `INSERT`/`UPDATE` from producing a row that violates the criteria the view represents. In nested views, `LOCAL` and `CASCADED` control **validation depth**, without disabling checks already placed on lower layers. `CHECK OPTION` does not supply default values, make complex views auto-updatable, forbid `DELETE`, or replace base-table constraints and privileges. Using it effectively requires combining **view semantics, schema constraints, transactions, access controls, and exact DBMS behavior**.
