# Column Naming, Definition Changes, and View Dependencies

## 1. Why Are View Column Names Part of System Design?

Suppose an application is reading a paid-orders report:

```sql
SELECT
    order_id,
    customer_name,
    paid_amount
FROM v_paid_orders;
```

One day, the data team wants to rename `paid_amount` to `amount_paid`, add a payment-month column, or change how total revenue is computed. If you only think of a view as "a saved `SELECT` statement", the edit looks tiny. Yet other components may depend on **column names, column order, data types, and value semantics**:

- A report page queries `paid_amount`.
- Another aggregate view uses `SUM(paid_amount)`.
- An API maps SQL columns to properties in Java.
- A stored procedure relies on the view's structure.
- A role has been granted `SELECT` on the view.
- A BI tool caches the column metadata.

Therefore, modifying a view can become a **data contract change**, not merely editing a SQL query.

This lesson focuses on three interconnected topics:

1. **Naming view columns:** using aliases or explicit column lists, avoiding auto-generated names and uncontrolled `SELECT *`.
2. **Changing view definitions:** knowing when to use `CREATE OR REPLACE VIEW`, `ALTER VIEW`, or a new versioned view, and knowing which changes fail.
3. **Managing dependencies:** identifying which tables/views a view references, who consumes the view, and how to avoid breaking other views when altering schemas or dropping objects.

The main runnable examples use **PostgreSQL**. Later sections compare **SQL Server, MySQL, SQLite, and Oracle**, because even with the same goal of updating a view, syntax and dependency protection vary across engines.

---

## 2. What Is a View and What Does It Store?

An **ordinary view** is a named database object defined by a `SELECT` query:

```sql
CREATE VIEW view_name AS
SELECT ...
FROM ...
WHERE ...;
```

When querying a view:

```sql
SELECT * FROM view_name;
```

the database uses the view definition to produce results according to the DBMS's execution semantics.

### 2.1. A view is not a fixed copy of data

For an **ordinary view**, result contents reflect data in the underlying tables within the query/transaction context. A view does not independently store a separate snapshot of every row.

Conceptual diagram:

```text
Customers table ─┐
                 ├─► paid orders view ─► revenue by customer view ─► reports
Orders table ────┘
```

- Base tables store data.
- Views define how data is presented, filtered, and combined.
- An upper view can reference **a lower view**, creating a dependency chain.

### 2.2. How does it differ from a temp table or materialized view?

| Object | Stores its own result rows? | Definition | When source changes |
| --- | --- | --- | --- |
| Ordinary view | No, not under standard materialization | `CREATE VIEW ... AS SELECT` | Querying the view uses source data per execution semantics |
| Temporary table | Yes, scoped to session or transaction per DBMS | `CREATE TEMP TABLE ...` | Does not auto-sync without an update command on the temp table |
| Materialized view | Yes, stores materialized results | DBMS-specific syntax | Requires a corresponding refresh/maintenance mechanism |
| ETL intermediate table | Yes | Regular table written by a pipeline | Depends on the load or refresh job |

This lesson focuses on **ordinary views**. Do not apply all conclusions about `CREATE OR REPLACE VIEW` to **materialized views** without checking DBMS-specific behavior.

## 3. Four Elements That Form a View's Column Contract

A view column is more than just a name.

| Element | Example | Why it matters |
| --- | --- | --- |
| **Name** | `paid_amount` | Queries and applications reference columns by name |
| **Order** | Fourth column | `SELECT *`, positional mapping, and `INSERT ... SELECT` may depend on it |
| **Type** | `NUMERIC(12,2)` | Drivers, formulas, and dependent views require compatible types |
| **Semantics** | Only `PAID` order amounts | Changing filter conditions without renaming can silently corrupt reports |

Other attributes such as nullability, precision, read permissions, collation, and view updatability can also impact consumers.

For example, changing a formula from **total of paid orders** to **total of all orders** while keeping the name `total_paid` is dangerous, even though `CREATE OR REPLACE VIEW` may succeed cleanly.

**Principle:** Syntactic compatibility does not equal business compatibility.

---

## 4. PostgreSQL Hands-On Dataset

Create the tables in a **learning database**; do not run illustrative DDL on production tables.

### 4.1. Customers table

```sql
CREATE TABLE demo_view_customers (
    customer_id INTEGER PRIMARY KEY,
    customer_name TEXT NOT NULL
);

INSERT INTO demo_view_customers (
    customer_id, customer_name
)
VALUES
    (1, 'An'),
    (2, 'Bình'),
    (3, 'Chi'),
    (4, 'Dung');
```

### 4.2. Orders table

```sql
CREATE TABLE demo_view_orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL
        REFERENCES demo_view_customers(customer_id),
    ordered_at DATE NOT NULL,
    amount NUMERIC(12,2) NOT NULL,
    order_status TEXT NOT NULL
        CHECK (order_status IN ('NEW', 'PAID', 'CANCELLED'))
);

INSERT INTO demo_view_orders (
    order_id, customer_id, ordered_at,
    amount, order_status
)
VALUES
    (101, 1, DATE '2026-10-01', 200, 'PAID'),
    (102, 1, DATE '2026-10-02',  50, 'NEW'),
    (103, 2, DATE '2026-10-03', 300, 'PAID'),
    (104, 3, DATE '2026-10-04',  90, 'CANCELLED'),
    (105, 3, DATE '2026-10-05', 100, 'PAID'),
    (106, 2, DATE '2026-10-06',  50, 'PAID');
```

Base data:

| order_id | customer_id | amount | order_status |
| ---: | ---: | ---: | --- |
| 101 | 1 | 200 | PAID |
| 102 | 1 | 50 | NEW |
| 103 | 2 | 300 | PAID |
| 104 | 3 | 90 | CANCELLED |
| 105 | 3 | 100 | PAID |
| 106 | 2 | 50 | PAID |

Customer Dung has no orders yet. Examples filtering `order_status = 'PAID'` return **four orders**: 101, 103, 105, 106.

### 4.3. Naming conventions to avoid collisions

In this lesson, learning tables use the prefix `demo_view_` and views use `demo_v_`. Real applications should use an appropriate schema (such as `reporting`) and expressive names rather than relying solely on prefixes.

These commands use objects in PostgreSQL's **current schema**. In multi-schema databases, qualify names such as `reporting.v_paid_orders` during deployment.

## 5. Creating the First View with an Explicit Column Name List

```sql
CREATE VIEW demo_v_paid_orders (
    order_id,
    customer_id,
    customer_name,
    paid_amount
) AS
SELECT
    o.order_id,
    o.customer_id,
    c.customer_name,
    o.amount
FROM demo_view_orders AS o
JOIN demo_view_customers AS c
    ON c.customer_id = o.customer_id
WHERE o.order_status = 'PAID';
```

The clause:

```sql
demo_v_paid_orders (
    order_id,
    customer_id,
    customer_name,
    paid_amount
)
```

defines **the output column names of the view**, matching the order of expressions in the `SELECT` list.

Query:

```sql
SELECT
    order_id,
    customer_name,
    paid_amount
FROM demo_v_paid_orders
ORDER BY order_id;
```

Result:

| order_id | customer_name | paid_amount |
| ---: | --- | ---: |
| 101 | An | 200 |
| 103 | Bình | 300 |
| 105 | Chi | 100 |
| 106 | Bình | 50 |

### 5.1. Base names do not have to be view column names

The source table has column `amount`. The view exposes the output column as `paid_amount`.

This query is valid:

```sql
SELECT paid_amount
FROM demo_v_paid_orders;
```

Whereas:

```sql
-- Error: view has no column named amount.
SELECT amount
FROM demo_v_paid_orders;
```

is invalid against the current view definition, even though the underlying table has `amount`.

**The column names published by the view form the view's interface** for external queries.

### 5.2. The column name list must match the output column count

If `SELECT` returns four expressions while the view declaration lists only three names, or more than four names, PostgreSQL rejects the invalid definition.

In systems supporting column name lists, ensure:

- Every output expression has an appropriate name.
- Output names are unique within the same view per DBMS rules.
- The order of names and expressions aligns with business meaning.

## 6. Second Approach: Setting Aliases Directly in SELECT

Instead of listing columns after the view name, you can name them with `AS`:

```sql
CREATE VIEW demo_v_paid_orders_by_alias AS
SELECT
    o.order_id AS order_id,
    o.customer_id AS customer_id,
    c.customer_name AS customer_name,
    o.amount AS paid_amount
FROM demo_view_orders AS o
JOIN demo_view_customers AS c
    ON c.customer_id = o.customer_id
WHERE o.order_status = 'PAID';
```

The resulting columns of `demo_v_paid_orders_by_alias` are also:

```text
order_id
customer_id
customer_name
paid_amount
```

### 6.1. Both approaches can be combined

Example:

```sql
CREATE VIEW demo_v_column_names (
    order_key,
    buyer_key,
    display_name,
    money
) AS
SELECT
    o.order_id AS source_order_id,
    o.customer_id AS source_customer_id,
    c.customer_name,
    o.amount
FROM demo_view_orders AS o
JOIN demo_view_customers AS c
    ON c.customer_id = o.customer_id
WHERE o.order_status = 'PAID';
```

In PostgreSQL, the column name list on `CREATE VIEW` determines the output names:

```text
order_key, buyer_key, display_name, money
```

Not `source_order_id` or `source_customer_id`.

### 6.2. Which approach should you choose?

- **Aliases in `SELECT`:** convenient when showing which source column is renamed and when definitions are long.
- **Column list on `CREATE VIEW`:** convenient for seeing the output contract at a glance; common in DDL and migrations.
- **Combining both:** supported, but avoid two conflicting sets of names that confuse readers.

In production code, prefer **clear, stable names**. Do not invent two conflicting names where only the view author remembers which one wins.

## 7. Computed Expressions Need Stable Names

Consider:

```sql
SELECT
    customer_id,
    COUNT(*),
    SUM(amount)
FROM demo_view_orders
GROUP BY customer_id;
```

In an interactive `SELECT`, `COUNT(*)` might be displayed by a client with a default header. For a long-lived view, however, auto-generated or expression-derived names are an unreliable contract across DBMSs.

Name them explicitly:

```sql
CREATE VIEW demo_v_order_totals AS
SELECT
    customer_id,
    COUNT(*) AS order_count,
    SUM(amount) AS total_amount
FROM demo_view_orders
GROUP BY customer_id;
```

`order_count` and `total_amount` are far clearer than engine-generated function names.

### 7.1. When is CAST needed?

In PostgreSQL:

- `COUNT(*)` returns `BIGINT`.
- `SUM(NUMERIC)` returns `NUMERIC`.
- A `CASE` expression infers its type from its branches.
- A literal such as `NULL` has no clear domain type without proper context.

If a view serves as an interface for multiple applications, specify types intentionally when needed:

```sql
CREATE VIEW demo_v_order_counts AS
SELECT
    customer_id,
    COUNT(*)::BIGINT AS order_count
FROM demo_view_orders
GROUP BY customer_id;
```

Do not cast `COUNT(*)` down to `INTEGER` just to "look compact" if row counts could exceed integer limits.

### 7.2. Changing types after deployment can break dependencies

A view publishing `total_amount NUMERIC` that gets changed to `TEXT` can break:

- `SUM(total_amount)` in an upper view.
- JDBC mapping to `BigDecimal`.
- Numeric comparisons.
- Charts/BI tools expecting numeric data.

Treat output types as part of the **schema contract**, not an accidental byproduct of an expression.

---

## 8. Creating a Second View That Depends on the First View

Let's create a view summarizing paid revenue by customer:

```sql
CREATE VIEW demo_v_customer_sales (
    customer_id,
    customer_name,
    paid_order_count,
    total_paid
) AS
SELECT
    customer_id,
    customer_name,
    COUNT(*),
    SUM(paid_amount)
FROM demo_v_paid_orders
GROUP BY
    customer_id,
    customer_name;
```

Query:

```sql
SELECT *
FROM demo_v_customer_sales
ORDER BY customer_id;
```

Result:

| customer_id | customer_name | paid_order_count | total_paid |
| ---: | --- | ---: | ---: |
| 1 | An | 1 | 200 |
| 2 | Bình | 2 | 350 |
| 3 | Chi | 1 | 100 |

Customer Dung does not appear because she has no `PAID` orders.

### 8.1. Dependency diagram

```mermaid
flowchart TD
    C["demo_view_customers (table)"] --> P["demo_v_paid_orders (view)"]
    O["demo_view_orders (table)"] --> P
    P --> S["demo_v_customer_sales (view)"]
    S --> R["Reports / API / BI"]
```

There are **two important kinds of dependencies**:

1. **Database-managed dependencies:** `demo_v_customer_sales` uses `demo_v_paid_orders`, and `demo_v_paid_orders` uses two base tables.
2. **External dependencies outside the database:** Java code, reports, BI apps, ETL pipelines, documentation, and ad-hoc queries.

The database generally tracks the first kind better than the second. A `DROP VIEW` blocked by the database due to dependent views **does not mean** the database knows about every external application reading it.

### 8.2. Upper views depend on column names and types

The definition of `demo_v_customer_sales` uses:

```sql
SUM(paid_amount)
```

If `paid_amount` disappears from the lower view's interface, rewriting or redeploying the upper definition can fail.

A DBMS may store internal references by object/column ID rather than raw SQL text; thus a rename operation might be updated by the database in metadata **without automatically updating application source code**. These two types of dependencies must be handled separately.

## 9. Naming View Columns for Maintainability

View column names should generally satisfy:

- **Semantically accurate:** `paid_amount` differs from `gross_amount` or `net_amount`.
- **Stable:** does not change merely because the `SELECT` was rewritten.
- **Unambiguous:** use `customer_id` rather than `id` if the view combines multiple tables.
- **Consistent:** the same concept uses the same name across related views.
- **Include units/granularity when needed:** `total_paid_vnd`, `month_start`, `paid_order_count`.
- **Avoid SQL keywords and quoted identifiers:** avoid issues with `order`, `group`, or spaces.
- **Never hide semantic changes:** if switched from `PAID` totals to all-status totals, keeping `total_paid` is misleading.

### 9.1. Using double quotes in PostgreSQL

Example:

```sql
CREATE VIEW demo_v_case_sensitive AS
SELECT
    customer_id AS "CustomerID",
    customer_name AS "Customer Name"
FROM demo_view_customers;
```

When querying, you must write:

```sql
SELECT "CustomerID", "Customer Name"
FROM demo_v_case_sensitive;
```

Unquoted identifiers in PostgreSQL are folded to lowercase. An unquoted `CustomerID` is treated differently from `"CustomerID"`.

Names like `customer_id` or `customer_name` are much easier to work with across Java, BI tools, and multi-DBMS SQL.

### 9.2. Aliases do not rename columns on base tables

```sql
SELECT o.amount AS paid_amount
FROM demo_view_orders AS o;
```

does not rename the `amount` column on `demo_view_orders`. It only defines the **output name of the expression** at that `SELECT` or view level.

---

## 10. Why Avoid SELECT * in Long-Lived View Definitions?

Writing:

```sql
CREATE VIEW demo_v_all_orders AS
SELECT *
FROM demo_view_orders;
```

is quick for prototyping. In a long-lived view, however, it introduces problems:

1. **Does not make the column contract explicit** in source code.
2. Base-table schema changes affect metadata differently depending on the DBMS.
3. Column order can become an invisible dependency.
4. Easily pulls in unnecessary or sensitive columns.
5. Changes can disrupt how drivers/BI tools map columns.
6. Makes controlling column types and names under a versioning policy harder.

### 10.1. PostgreSQL: * is resolved at view creation time

Test inside a transaction:

```sql
BEGIN;

CREATE VIEW demo_v_star_test AS
SELECT *
FROM demo_view_orders;

ALTER TABLE demo_view_orders
ADD COLUMN internal_note TEXT;

SELECT column_name, ordinal_position
FROM information_schema.columns
WHERE table_name = 'demo_v_star_test'
ORDER BY ordinal_position;

ROLLBACK;
```

In PostgreSQL, a view's output columns are fixed when the view is created. Adding `internal_note` to the base table **does not automatically add that column to the existing view**.

Do not generalize this rule verbatim to every DBMS. SQL Server, for example, has the well-known issue where **non-schema-bound view metadata needs refreshing** after base-table changes.

### 10.2. Write an explicit column list

Better:

```sql
CREATE VIEW demo_v_orders_public AS
SELECT
    order_id,
    customer_id,
    ordered_at,
    amount,
    order_status
FROM demo_view_orders;
```

When the base table gains an internal column, the view interface intentionally continues exposing only public columns.

### 10.3. Consumer SELECT * vs. definition SELECT *

```sql
SELECT * FROM demo_v_paid_orders;
```

at query time reads all columns **currently published by the view**. It does not pose the exact same risk as `CREATE VIEW ... AS SELECT *`, yet applications depending on column count or position can still break if the view expands.

In long-lived APIs/applications, prefer selecting **only the needed columns** instead of relying on `SELECT *`.

## 11. Understanding CREATE OR REPLACE VIEW in PostgreSQL

When updating the `SELECT` of an existing view, PostgreSQL provides:

```sql
CREATE OR REPLACE VIEW view_name AS
SELECT ...;
```

If the view does not exist, it creates a new one. If it already exists, PostgreSQL attempts to replace the **view's `SELECT` rule** within the limits of preserving the published column interface.

Critical rule in PostgreSQL:

> Existing columns of the new view must keep the **same names, same order, and same data types**; **new columns may be appended at the end**.

Thus, `CREATE OR REPLACE VIEW` is not a mechanism for arbitrary structural column changes.

### 11.1. Allowed change: updating predicates or expressions while preserving columns

For example, adding a business filter while keeping the original four columns:

```sql
CREATE OR REPLACE VIEW demo_v_paid_orders (
    order_id,
    customer_id,
    customer_name,
    paid_amount
) AS
SELECT
    o.order_id,
    o.customer_id,
    c.customer_name,
    o.amount
FROM demo_view_orders AS o
JOIN demo_view_customers AS c
    ON c.customer_id = o.customer_id
WHERE o.order_status = 'PAID'
  AND o.amount > 0;
```

This keeps output column names, order, and types intact. The sample dataset still returns four paid orders.

However, **changing filter conditions can still change the meaning or row count** of the view. Notify and verify with consumers rather than assuming SQL acceptance means safety.

### 11.2. Preserves the object better than DROP and CREATE

In PostgreSQL, `CREATE OR REPLACE VIEW` on an existing view preserves the view's object identity, ownership, and existing grants better than dropping and recreating it.

If you `DROP VIEW` then `CREATE VIEW`:

- Dependent views may block the drop or be deleted by `CASCADE`.
- Object identity changes.
- Grants, ownership, and metadata must be reviewed/reapplied.
- Running applications may encounter a window where the object does not exist if deployed without a transaction.

Therefore, prefer `CREATE OR REPLACE VIEW` whenever changes are **compatible under PostgreSQL rules**.

---

## 12. Appending a New Column to the End of a View in PostgreSQL

Starting from `demo_v_paid_orders` with four columns:

```text
order_id
customer_id
customer_name
paid_amount
```

Suppose we want to add the purchase year `paid_year`. Write:

```sql
CREATE OR REPLACE VIEW demo_v_paid_orders AS
SELECT
    o.order_id,
    o.customer_id,
    c.customer_name,
    o.amount AS paid_amount,
    EXTRACT(YEAR FROM o.ordered_at)::INTEGER AS paid_year
FROM demo_view_orders AS o
JOIN demo_view_customers AS c
    ON c.customer_id = o.customer_id
WHERE o.order_status = 'PAID';
```

The new column is appended **after the original four columns**.

Query:

```sql
SELECT
    order_id,
    paid_amount,
    paid_year
FROM demo_v_paid_orders
ORDER BY order_id;
```

Result:

| order_id | paid_amount | paid_year |
| ---: | ---: | ---: |
| 101 | 200 | 2026 |
| 103 | 300 | 2026 |
| 105 | 100 | 2026 |
| 106 | 50 | 2026 |

### 12.1. Dependent views keep working

`demo_v_customer_sales` uses only the original columns: `customer_id`, `customer_name`, `paid_amount`. Appending `paid_year` at the end does not force its definition to change.

```sql
SELECT *
FROM demo_v_customer_sales
ORDER BY customer_id;
```

still returns An 200, Bình 350, Chi 100.

### 12.2. Why is inserting a column in the middle dangerous?

Suppose you try to define the columns in this order:

```text
order_id
customer_id
paid_year        ← inserted at the third position
customer_name
paid_amount
```

In PostgreSQL, `CREATE OR REPLACE VIEW` rejects arbitrarily changing the order/names/types of existing columns like this.

Even in a DBMS that permits reshaping a view freely, code using `SELECT *` or positional column reads can break.

### 12.3. Is adding a column completely non-breaking?

**Not necessarily.** Even though it is an *additive* SQL schema change, a client might:

- Expect exactly four columns.
- Map results by column index.
- Deserialize `SELECT *` into a fixed structure.
- Assert exact column-by-column response schemas.

Therefore, even database-permitted changes warrant application-side compatibility checks.

## 13. Renaming a View Column in PostgreSQL

Suppose we want to rename `paid_amount` to `amount_paid`.

A common mistake is trying to change the alias inside `CREATE OR REPLACE VIEW`:

```sql
-- Not the way PostgreSQL renames
-- an existing column of a view.
CREATE OR REPLACE VIEW demo_v_paid_orders AS
SELECT
    o.order_id,
    o.customer_id,
    c.customer_name,
    o.amount AS amount_paid,
    EXTRACT(YEAR FROM o.ordered_at)::INTEGER AS paid_year
FROM demo_view_orders AS o
JOIN demo_view_customers AS c
    ON c.customer_id = o.customer_id
WHERE o.order_status = 'PAID';
```

Because the fourth column was previously named `paid_amount`, PostgreSQL rejects renaming an existing column inside `CREATE OR REPLACE VIEW`.

### 13.1. Use ALTER VIEW ... RENAME COLUMN

PostgreSQL supports:

```sql
ALTER VIEW demo_v_paid_orders
RENAME COLUMN paid_amount TO amount_paid;
```

This **renames the column published by the view**, not the `amount` column on the base table.

### 13.2. Testing a rename without keeping the change

To test in a learning environment:

```sql
BEGIN;

ALTER VIEW demo_v_paid_orders
RENAME COLUMN paid_amount TO amount_paid;

SELECT order_id, amount_paid
FROM demo_v_paid_orders
ORDER BY order_id;

ROLLBACK;
```

After `ROLLBACK`, the name `paid_amount` remains as before.

### 13.3. What happens to dependent views?

PostgreSQL maintains an object dependency system and internal column references. Views already resolved by the database against that column **can continue working after a supported rename**, and their deparsed definitions will reflect the new name.

However:

- SQL queries **outside the database** still writing `SELECT paid_amount FROM demo_v_paid_orders` will fail after the rename.
- Scripts that recreate dependent views may still contain the old name and require updating.
- ORMs, APIs, BI tools, or query caches may rely on the old name.
- Applications storing column names in JSON or config files are not updated by the database.

**Thus, the database allowing `RENAME` does not mean the migration is safe for all consumers.**

## 14. Changing a View Column's Type or Order

Suppose `paid_amount` currently has type `NUMERIC(12,2)`. Changing it to `TEXT` to format with thousand separators:

```sql
-- Illustrates a change NOT compatible
-- with CREATE OR REPLACE VIEW in PostgreSQL.
CREATE OR REPLACE VIEW demo_v_paid_orders AS
SELECT
    o.order_id,
    o.customer_id,
    c.customer_name,
    o.amount::TEXT AS paid_amount,
    EXTRACT(YEAR FROM o.ordered_at)::INTEGER AS paid_year
FROM demo_view_orders AS o
JOIN demo_view_customers AS c
    ON c.customer_id = o.customer_id
WHERE o.order_status = 'PAID';
```

In PostgreSQL, changing the type of an existing column via `CREATE OR REPLACE VIEW` is rejected as an interface-breaking change.

### 14.1. Why is changing NUMERIC to TEXT a major breaking change?

The aggregate view above uses:

```sql
SUM(paid_amount)
```

`SUM(TEXT)` does not have the same semantics as `SUM(NUMERIC)` and will fail. APIs reading `BigDecimal` may also fail on the new type.

If you only need **display formatting**, keep `NUMERIC` in the data layer and format in the application or provide an **additional display column**.

### 14.2. Changing a base-table column type can also be blocked

PostgreSQL tracks dependencies between views and table columns. A statement like:

```sql
ALTER TABLE demo_view_orders
ALTER COLUMN amount TYPE TEXT;
```

can be rejected because `amount` is referenced by views.

Do not use `CASCADE` or drop views just to bypass dependency checks without a migration plan.

### 14.3. A safer path for incompatible changes

Create a **new versioned view** with the new types/semantics, migrate clients to the new version, and drop the old view only after confirming no dependencies remain.

---

## 15. Creating v1/v2 Views to Preserve Compatibility

A common migration strategy:

- Keep `v_paid_orders_v1` stable.
- Create `v_paid_orders_v2` with the new columns or semantics.
- Grant permissions and migrate client groups gradually.
- Retire v1 only after all dependencies have been resolved.

Example on our dataset:

```sql
CREATE VIEW demo_v_paid_orders_v2 AS
SELECT
    o.order_id,
    o.customer_id,
    c.customer_name,
    o.amount AS amount_paid,
    DATE_TRUNC(
        'month', o.ordered_at::TIMESTAMP
    )::DATE AS paid_month
FROM demo_view_orders AS o
JOIN demo_view_customers AS c
    ON c.customer_id = o.customer_id
WHERE o.order_status = 'PAID';
```

The new view exposes:

```text
order_id
customer_id
customer_name
amount_paid
paid_month
```

While the existing `demo_v_paid_orders` continues exposing `paid_amount` and `paid_year`.

### 15.1. Why does creating v2 reduce risk?

An older client:

```sql
SELECT paid_amount
FROM demo_v_paid_orders;
```

continues working.

A newer client:

```sql
SELECT amount_paid, paid_month
FROM demo_v_paid_orders_v2;
```

uses the new contract.

Editing the old view in place can force every client to switch at the exact same deployment moment. Using v2 enables a **phased migration**.

### 15.2. Migration is more than just CREATE VIEW

You must carry out:

1. Create the v2 view with clear column names and types.
2. Verify results and access permissions.
3. Update dependent views, APIs, BI dashboards, procedures, and jobs using v1.
4. Monitor queries still hitting v1.
5. Confirm no active dependencies remain.
6. Plan the drop of v1 and a rollback strategy.

**Never assume running `CREATE VIEW v2` completes the migration.**

### 15.3. Temporary compatibility aliases

If only renaming a column, a bridge view can sometimes expose both old and new names:

```sql
CREATE VIEW demo_v_paid_orders_bridge AS
SELECT
    order_id,
    customer_id,
    customer_name,
    paid_amount,
    paid_amount AS amount_paid
FROM demo_v_paid_orders;
```

This lets clients transition gradually, though it widens the column list and can prolong technical debt if no sunset deadline is set for the old name.

---

## 16. DROP VIEW and PostgreSQL's Dependency System

Suppose we want to drop `demo_v_paid_orders` while `demo_v_customer_sales` still references it.

In PostgreSQL:

```sql
DROP VIEW demo_v_paid_orders;
```

is rejected because dependent views exist. The default behavior corresponds to **`RESTRICT`**.

### 16.1. RESTRICT: prevents dropping when dependencies exist

```sql
DROP VIEW demo_v_paid_orders RESTRICT;
```

Meaning: drop the view only if there are no dependencies forbidding the drop.

This acts as a **database safeguard** against accidentally deleting a view chain.

### 16.2. CASCADE: can drop dependent views

```sql
-- WARNING: Do not run on real objects
-- without auditing and approving dependency deletion.
DROP VIEW demo_v_paid_orders CASCADE;
```

`CASCADE` can cascade the deletion to `demo_v_customer_sales` and any further objects depending on that chain.

**`CASCADE` is not merely an "ignore errors" flag.** It expands the set of objects being dropped.

### 16.3. IF EXISTS does not resolve dependencies

```sql
DROP VIEW IF EXISTS demo_v_paid_orders;
```

`IF EXISTS` prevents an error when **the view does not exist**. It does **not** bypass dependencies of a view that **does exist**.

### 16.4. Do not "drop and recreate" when a compatible option exists

If you are only changing the `SELECT` logic while keeping the column interface unchanged, prefer `CREATE OR REPLACE VIEW`.

For incompatible interface changes, consider v2 and a phased migration. Use `DROP`/`CREATE` only when you have mapped all affected objects and privileges to restore.

## 17. Direct and Indirect Dependencies

Consider this chain:

```text
demo_view_orders
       |
       v
demo_v_paid_orders
       |
       v
demo_v_customer_sales
       |
       v
report_monthly_sales (hypothetical)
```

- `demo_v_paid_orders` depends **directly** on `demo_view_orders`.
- `demo_v_customer_sales` depends **directly** on `demo_v_paid_orders`.
- `demo_v_customer_sales` depends **indirectly** on `demo_view_orders`.
- External reports may depend on `demo_v_customer_sales` columns without the database knowing all report code.

### 17.1. Changes can propagate across multiple layers

If the `amount` column on the orders table changes type:

1. `demo_v_paid_orders` may block the change or require recreation.
2. `demo_v_customer_sales` depends on `paid_amount` from the first view.
3. Reports computing `total_paid` may need updates.
4. Java/BI drivers may receive a different type.

A migration should therefore inspect the **dependency graph**, not just the single view being modified.

### 17.2. Not every dependency appears in the system catalog

An application can build dynamic SQL:

```java
String sql =
    "SELECT paid_amount FROM demo_v_paid_orders WHERE order_id = ?";
```

The database cannot enumerate SQL strings embedded in application code, config files, reports, or external caches.

Combine:

- Catalog metadata.
- Source code search.
- Report/BI inventories.
- Appropriate query logging/telemetry.
- Change announcements and migration plans.

---

## 18. Inspecting View Definitions in PostgreSQL

Use `pg_get_viewdef` to retrieve the `SELECT` stored by PostgreSQL for a view:

```sql
SELECT pg_get_viewdef(
    'demo_v_paid_orders'::regclass,
    TRUE
) AS view_sql;
```

In PostgreSQL, `regclass` resolves an object name to its object ID using the current `search_path`.

### 18.1. Inspecting column info in information_schema

```sql
SELECT
    table_schema,
    table_name,
    ordinal_position,
    column_name,
    data_type,
    is_nullable
FROM information_schema.columns
WHERE table_name = 'demo_v_paid_orders'
ORDER BY
    table_schema,
    ordinal_position;
```

This query returns the columns exposed by the catalog, including names, positions, and types.

### 18.2. Listing existing views

```sql
SELECT
    table_schema,
    table_name,
    view_definition
FROM information_schema.views
WHERE table_name LIKE 'demo_v_%'
ORDER BY table_schema, table_name;
```

Keep in mind that views in `information_schema` may reflect **the querying user's privileges**; not every role sees every object or definition.

### 18.3. Do not expect SHOW CREATE VIEW in PostgreSQL

PostgreSQL does not use MySQL-style `SHOW CREATE VIEW name`. Use `pg_get_viewdef`, system catalogs, or `psql` meta-commands like `\d+`/`\sv` as appropriate.

---

## 19. Tracing View Dependencies in PostgreSQL

PostgreSQL stores view definitions and dependency relationships in catalogs such as `pg_class`, `pg_rewrite`, and `pg_depend`.

An example query showing relations **directly referenced by views**:

```sql
SELECT DISTINCT
    dependent_ns.nspname AS view_schema,
    dependent_view.relname AS view_name,
    referenced_ns.nspname AS referenced_schema,
    referenced_relation.relname AS referenced_object
FROM pg_rewrite AS rewrite_rule
JOIN pg_class AS dependent_view
    ON dependent_view.oid = rewrite_rule.ev_class
JOIN pg_namespace AS dependent_ns
    ON dependent_ns.oid = dependent_view.relnamespace
JOIN pg_depend AS dependency
    ON dependency.objid = rewrite_rule.oid
JOIN pg_class AS referenced_relation
    ON referenced_relation.oid = dependency.refobjid
JOIN pg_namespace AS referenced_ns
    ON referenced_ns.oid = referenced_relation.relnamespace
WHERE dependent_view.relkind = 'v'
  AND dependency.deptype = 'n'
  AND referenced_relation.oid <> dependent_view.oid
  AND dependent_view.relname LIKE 'demo_v_%'
ORDER BY
    view_schema,
    view_name,
    referenced_schema,
    referenced_object;
```

Expected relationships include:

```text
demo_v_paid_orders     -> demo_view_orders
demo_v_paid_orders     -> demo_view_customers
demo_v_customer_sales  -> demo_v_paid_orders
demo_v_paid_orders_v2  -> demo_view_orders
demo_v_paid_orders_v2  -> demo_view_customers
```

### 19.1. This is a catalog example, not an exhaustive dependency graph

- The query filters ordinary views via `relkind = 'v'`, excluding other object types.
- A view can also reference functions, types, or other objects.
- Column-level dependency analysis requires inspecting `refobjsubid`.
- Some dependencies are internal/automatic with `deptype` values other than `'n'`.
- It does not list SQL clients outside the database.

For thorough production migration analysis, use dependency-analysis tools tested against **your exact PostgreSQL version**, rather than treating one sample catalog query as a complete inventory.

### 19.2. information_schema.view_column_usage

PostgreSQL provides metadata on columns used by views:

```sql
SELECT
    view_schema,
    view_name,
    table_schema,
    table_name,
    column_name
FROM information_schema.view_column_usage
WHERE view_name = 'demo_v_paid_orders'
ORDER BY table_schema, table_name, column_name;
```

Visible rows may be constrained by privileges and how standard `information_schema` represents objects. For view-on-view or complex dependency chains, DBMS-specific catalogs may be necessary.

## 20. Renaming a Base Table Column: What Happens to the View?

Suppose the source table has:

```text
demo_view_orders.amount
```

and the view publishes:

```text
demo_v_paid_orders.paid_amount
```

If you rename the **base table column**:

```sql
BEGIN;

ALTER TABLE demo_view_orders
RENAME COLUMN amount TO gross_amount;

SELECT
    order_id,
    paid_amount
FROM demo_v_paid_orders
ORDER BY order_id;

SELECT pg_get_viewdef(
    'demo_v_paid_orders'::regclass,
    TRUE
);

ROLLBACK;
```

In PostgreSQL, dependencies tracked by internal object/column metadata continue working with the new source column name. The view still publishes `paid_amount` because that is **the view's column name**, which does not change with the base table's column name.

### 20.1. Why must you still audit the migration?

- SQL outside the view may still reference `demo_view_orders.amount` by its old name.
- Functions building dynamic SQL may use the old name string.
- Applications may query the base table directly.
- Future migrations or scripts may contain DDL/`SELECT` using the old name.

Just because PostgreSQL supports `ALTER TABLE ... RENAME COLUMN` does not mean all code in the system is updated.

### 20.2. Renaming and changing types are two different levels of change

Renames can often be handled internally by the database via dependency metadata.

Changing a **type** or dropping a column referenced by a view will be blocked, because the definition or column contract would become invalid. Do not infer from renames that every `ALTER TABLE` is safe.

---

## 21. Changing the Formula While Keeping Column Types

Suppose we want to exclude orders with `amount = 0` while preserving the original four columns plus the added year column.

```sql
CREATE OR REPLACE VIEW demo_v_paid_orders AS
SELECT
    o.order_id,
    o.customer_id,
    c.customer_name,
    o.amount AS paid_amount,
    EXTRACT(YEAR FROM o.ordered_at)::INTEGER AS paid_year
FROM demo_view_orders AS o
JOIN demo_view_customers AS c
    ON c.customer_id = o.customer_id
WHERE o.order_status = 'PAID'
  AND o.amount > 0;
```

In terms of the **structural contract**, columns retain their names, order, and types.

In terms of the **data contract**, however, the view changed its filter condition: `PAID` orders with amount 0 are now excluded.

### 21.1. Distinguish three types of changes

| Change type | Example | Impact |
| --- | --- | --- |
| **Non-interface change** | Equivalent `JOIN` rewrite | Usually no client SQL changes needed; still verify results |
| **Semantic change keeping interface** | Adding `amount > 0` filter | Risk of wrong numbers, even though DBMS accepts it |
| **Interface change** | Renaming/retyping/dropping columns | Risk of query and mapping failures |

### 21.2. A view is not a place to hide business changes

A name like `v_paid_orders` implicitly promises "PAID orders". If you change the definition to include `NEW` orders without renaming or announcing it, reports using the view may silently become wrong even though no application throws an error.

Every significant view change should include:

- Before/after formula description.
- Affected metrics.
- Dependent consumers.
- Rollout and rollback plan.
- Output verification on sample and representative real data.

---

## 22. When You Need to Remove a Published Column

PostgreSQL does not allow `CREATE OR REPLACE VIEW` to arbitrarily **remove a column from the middle of an existing list**.

For example, if a view currently exposes:

```text
order_id
customer_id
customer_name
paid_amount
paid_year
```

you cannot simply replace it with a definition containing only:

```text
order_id
customer_id
paid_amount
```

and expect PostgreSQL to leave dependencies intact.

### 22.1. Option A: keep the old column for a deprecation period

If a column is no longer recommended, you can:

- Keep the column to preserve the interface.
- Mark it deprecated in documentation.
- Prevent new clients from depending on it.
- Set a deprecation deadline and monitor queries.

Do not replace the column's values with dummy values or `NULL` without evaluating business impact.

### 22.2. Option B: create v2 without that column

```sql
CREATE VIEW demo_v_paid_minimal_v2 AS
SELECT
    order_id,
    customer_id,
    paid_amount
FROM demo_v_paid_orders;
```

New clients use v2; existing clients continue using the current view.

### 22.3. Option C: controlled replacement migration

If you must keep the old view name with an incompatible structure, plan across the entire dependency graph and object privileges, typically replacing or rebuilding dependent views in dependency order within a controlled transaction/release.

**Never use `DROP ... CASCADE` automatically** just to make a `CREATE VIEW` statement pass.

## 23. Deployment Order Along the Dependency Graph

Suppose we have these layers:

```text
tables
  └── v_paid_orders
        └── v_customer_sales
              └── v_sales_dashboard
```

When **creating everything from scratch**:

1. Create tables.
2. Create `v_paid_orders`.
3. Create `v_customer_sales`.
4. Create `v_sales_dashboard`.

When making **incompatible structural changes**, deployment must consider dependencies in reverse order when tearing down, and in dependency order when rebuilding—though that does not mean you always need to drop objects.

### 23.1. Preferred pattern: expand → migrate → contract

```text
EXPAND
  create new views/columns without breaking old ones
       │
       ▼
MIGRATE
  switch dependent views, APIs, BI, jobs
       │
       ▼
CONTRACT
  remove/change old components after auditing
```

This avoids forcing all clients to change at a single moment.

### 23.2. Compatible updates

If you only append a column at the **end** of a PostgreSQL view and keep all existing columns unchanged, `CREATE OR REPLACE VIEW` may suffice at the database DDL level. Still check whether any client uses `SELECT *` or positional mapping.

### 23.3. When complex logic requires replacing an entire chain

Prepare:

- DDL list for all views to modify.
- Dependency order.
- Privileges/owners to preserve.
- Before-and-after reconciliation results.
- Rollback plan.
- Locking strategy or deployment window to avoid conflicts.
- Tests for critical application queries.

---

## 24. Transactions and Rollback for View Changes

PostgreSQL supports many view DDL operations inside transactions.

Example testing a rename:

```sql
BEGIN;

ALTER VIEW demo_v_paid_orders
RENAME COLUMN paid_amount TO amount_paid;

SELECT order_id, amount_paid
FROM demo_v_paid_orders
ORDER BY order_id;

ROLLBACK;
```

After rollback, the view reverts to the old column name as the transaction is undone.

### 24.1. Why is transactional DDL rollback useful?

- Test the impact of DDL on dependent views in advance.
- Verify output without persisting changes.
- Deploy a group of DDL statements atomically where the DBMS supports it.
- Avoid leaving the schema half-modified when an error occurs.

### 24.2. Not every DBMS rolls back DDL like PostgreSQL

Oracle and MySQL have DDL commit/implicit-commit rules that differ from PostgreSQL; SQL Server and SQLite also have specific transaction behaviors.

Do not copy a PostgreSQL migration script wrapped in `BEGIN`/`ROLLBACK` to another engine and assume every `CREATE`/`ALTER VIEW` will roll back cleanly.

### 24.3. Transactions do not replace API contracts

Even when all DDL commits atomically, an already-deployed application referencing the old column name **will still fail after commit**. Transactions protect database operation consistency; they do not automatically update external software.

## 25. Views and Access Permissions: Why DROP/CREATE Adds Risk

A view may serve as an authorized interface for a reporting group.

PostgreSQL example, assuming role `report_reader` already exists:

```sql
GRANT SELECT ON demo_v_paid_orders TO report_reader;
```

This statement is **illustrative**; do not run it if the role does not exist.

### 25.1. CREATE OR REPLACE and DROP/CREATE are not equivalent for privileges

In PostgreSQL:

- `CREATE OR REPLACE VIEW` replaces a compatible definition while generally preserving object identity and grants.
- `DROP VIEW` deletes the object; recreating it requires restoring ownership, grants, and related metadata.
- A newly versioned view must **be granted its own permissions** appropriately.

### 25.2. View privileges do not automatically mean privileges on all base tables

Depending on the DBMS and view security mode, view access may run under owner/definer/invoker privileges and RLS policies.

Modern PostgreSQL provides options like `security_invoker` on views depending on version, with specific semantics, so not every view behaves identically by default.

**Do not treat a view as an absolute security boundary** just because base table names are hidden. Audit permissions, RLS, called functions, security settings, and predicate-filtering edge cases.

### 25.3. Adding sensitive columns widens exposed data

If a reporting view already has `SELECT` granted to many users, adding `customer_email` or `internal_note` expands the surface of exposed data.

Even an *additive* schema change requires reviewing **permissions and security**, not just compatibility.

---

## 26. Can an Ordinary View Be Updated?

Some simple views support direct `INSERT`, `UPDATE`, or `DELETE` under DBMS rules, especially when mapping cleanly to a single source table.

However, an aggregate view:

```sql
CREATE VIEW demo_v_customer_sales AS
SELECT
    customer_id,
    customer_name,
    COUNT(*) AS paid_order_count,
    SUM(paid_amount) AS total_paid
FROM demo_v_paid_orders
GROUP BY customer_id, customer_name;
```

is not arbitrarily updatable like a table. Because one aggregate row represents multiple orders, the database cannot know how `UPDATE total_paid = 500` should be distributed across underlying orders.

### 26.1. Editing a definition can change a view's DML capability

If a simple view was previously auto-updatable and its definition later adds:

- `GROUP BY`.
- `DISTINCT`.
- Multi-table `JOIN`s.
- Aggregates.
- Other restricted constructs per DBMS rules.

then it may cease to be automatically updatable.

This is another form of **behavioral dependency**: an application might have been writing through the view, not just reading.

### 26.2. Instead-of triggers per DBMS

Some systems support `INSTEAD OF` triggers or similar mechanisms to define DML behavior on complex views.

Never assume a view with `JOIN`/aggregates will permit `UPDATE` just because `CREATE OR REPLACE VIEW` succeeded. Verify view updatability after any relevant change.

## 27. Materialized Views and Intermediate Tables Change Differently

Suppose instead of an ordinary view, we want pre-stored results to lower query cost:

```sql
CREATE MATERIALIZED VIEW demo_mv_customer_sales AS
SELECT
    customer_id,
    COUNT(*) AS paid_order_count,
    SUM(paid_amount) AS total_paid
FROM demo_v_paid_orders
GROUP BY customer_id;
```

In PostgreSQL, a materialized view is an object **distinct from an ordinary view**.

### 27.1. Changing base data does not immediately update a materialized view

If a new `PAID` order is inserted into the base table afterward:

```sql
INSERT INTO demo_view_orders (
    order_id, customer_id, ordered_at,
    amount, order_status
)
VALUES (107, 1, DATE '2026-10-07', 20, 'PAID');
```

querying `demo_v_paid_orders` will see the new order under ordinary view semantics.

However, `demo_mv_customer_sales` does not automatically pick up the new data until refreshed via the DBMS mechanism, e.g.:

```sql
REFRESH MATERIALIZED VIEW demo_mv_customer_sales;
```

If practicing, wrap the `INSERT` in a transaction or clean up sample data so earlier table outputs are not unintentionally altered.

### 27.2. Do not use CREATE OR REPLACE VIEW to edit a materialized view

These are two distinct object types. PostgreSQL has no `CREATE OR REPLACE MATERIALIZED VIEW` equivalent to replacing an ordinary view's `SELECT`.

Changing a materialized view's schema or `SELECT` may require creating a new object, refreshing, building indexes, granting permissions, and switching consumers.

### 27.3. ETL intermediate tables do not auto-update when a view changes

```sql
CREATE TEMP TABLE demo_temp_sales AS
SELECT *
FROM demo_v_customer_sales;
```

The temp table stores **results captured at creation/load time**. Changing `demo_v_customer_sales`'s definition does not automatically alter rows already sitting in `demo_temp_sales`.

When managing dependencies, distinguish:

- **Schema/query dependencies** of a view.
- **Load-pipeline dependencies** of an intermediate table.
- **Refresh dependencies** of a materialized view.

---

## 28. SQL Server: CREATE OR ALTER VIEW and Metadata

SQL Server supports `CREATE OR ALTER VIEW` in supported versions (from SQL Server 2016 SP1 onward).

T-SQL example, assuming `dbo.orders` exists with columns `order_id`, `amount`, `status`:

```sql
CREATE OR ALTER VIEW dbo.v_paid_orders AS
SELECT
    o.order_id,
    o.amount AS paid_amount
FROM dbo.orders AS o
WHERE o.status = 'PAID';
```

### 28.1. SQL Server uses batches for CREATE VIEW

In many T-SQL environments, `CREATE VIEW`/`CREATE OR ALTER VIEW` must be the first statement in a batch. SQL Server Management Studio commonly uses:

```sql
GO
CREATE OR ALTER VIEW dbo.v_paid_orders AS
SELECT
    o.order_id,
    o.amount AS paid_amount
FROM dbo.orders AS o
WHERE o.status = 'PAID';
GO
```

**`GO` is not a T-SQL database engine command**; it is a batch separator interpreted by certain clients/tools. Do not send `GO` verbatim over JDBC expecting the driver to understand it.

### 28.2. SQL Server supports column name lists in CREATE VIEW

You can write:

```sql
CREATE OR ALTER VIEW dbo.v_paid_orders (
    order_id,
    paid_amount
) AS
SELECT
    o.order_id,
    o.amount
FROM dbo.orders AS o
WHERE o.status = 'PAID';
```

Output names are assigned from the explicit list.

### 28.3. SQL Server has different change limits from PostgreSQL

Do not assume SQL Server rejects or permits column type, name, or order changes **identically to PostgreSQL**. `ALTER VIEW`/`CREATE OR ALTER VIEW` has its own semantics and can affect metadata, permissions, execution plans, and **indexes on indexed views**.

In particular, `ALTER VIEW` on an **indexed view** can cause the view's indexes to be dropped under SQL Server rules—another reason deployment planning differs from ordinary views.

## 29. SQL Server: SCHEMABINDING to Protect Dependencies

SQL Server supports `WITH SCHEMABINDING` to bind a view's schema to its underlying objects.

Example, assuming `dbo.orders` has a matching structure:

```sql
CREATE VIEW dbo.v_paid_orders_guarded
WITH SCHEMABINDING
AS
SELECT
    o.order_id,
    o.amount AS paid_amount
FROM dbo.orders AS o
WHERE o.status = 'PAID';
```

With `SCHEMABINDING`, SQL Server can **block underlying schema changes** that would invalidate the view definition.

### 29.1. Conditions to remember

In applicable cases:

- Underlying object names typically require two-part `schema.object` qualification.
- `SELECT *` cannot be used in a schema-bound view definition.
- Altering or dropping columns used by the view can be blocked.
- Indexed views enforce stricter rules on definitions, session settings, and indexes.

`SCHEMABINDING` is not a command that "makes a view fast." Its primary purpose is **enforcing schema dependency contracts** where supported.

### 29.2. Modifying schema-bound views requires planning

If an underlying column must change, you may need to alter or remove the view's binding in a controlled migration. Never drop schemabinding and alter the table without checking which other views or clients depend on it.

---

## 30. SQL Server: sp_refreshview and Dependency Metadata

For **non-schema-bound views**, SQL Server may retain stale metadata needing refresh after underlying table structures change.

A related utility:

```sql
EXEC sys.sp_refreshview N'dbo.v_paid_orders';
```

`sp_refreshview` updates the view's metadata according to its current definition in applicable scenarios.

### 30.1. Refreshing metadata is not changing view logic

`sp_refreshview` **does not rewrite a broken `SELECT` definition**. Nor is it a universal safe way to handle column renames or type changes with dependencies.

Use it when you know the underlying schema changed and non-schema-bound view metadata needs refreshing, per SQL Server documentation.

### 30.2. Viewing definitions

```sql
SELECT
    OBJECT_SCHEMA_NAME(object_id) AS schema_name,
    name,
    definition
FROM sys.sql_modules
JOIN sys.views
    ON sys.sql_modules.object_id = sys.views.object_id
WHERE name = N'v_paid_orders';
```

Permissions to view definitions may restrict what the querying user sees.

### 30.3. Viewing SQL Server dependencies

```sql
SELECT
    OBJECT_SCHEMA_NAME(referencing_id) AS referencing_schema,
    OBJECT_NAME(referencing_id) AS referencing_object,
    referenced_schema_name,
    referenced_entity_name
FROM sys.sql_expression_dependencies
WHERE referencing_id = OBJECT_ID(N'dbo.v_paid_orders');
```

This shows **dependencies recorded inside the database**. Dynamic SQL, external objects, and certain unresolvable references may not be fully represented.

You can also use `sys.dm_sql_referencing_entities` or `sys.dm_sql_referenced_entities` where permissions and module types permit.

## 31. MySQL: CREATE OR REPLACE VIEW and ALTER VIEW

MySQL supports:

```sql
CREATE OR REPLACE VIEW v_paid_orders AS
SELECT
    order_id,
    amount AS paid_amount
FROM orders
WHERE status = 'PAID';
```

as well as `ALTER VIEW ... AS SELECT` forms under MySQL syntax.

An explicit column list can be supplied:

```sql
CREATE OR REPLACE VIEW v_paid_orders (
    order_id,
    paid_amount
) AS
SELECT
    order_id,
    amount
FROM orders
WHERE status = 'PAID';
```

### 31.1. Do not directly apply PostgreSQL's restrictions

MySQL has its own view replacement rules. Do not assume MySQL's `CREATE OR REPLACE VIEW` restricts new columns only to the end like PostgreSQL.

Still, a change accepted by MySQL can break:

- Dependent view queries.
- Stored procedures.
- ORMs/BI tools.
- Applications reading column names or positions.

### 31.2. Viewing definitions and metadata

```sql
SHOW CREATE VIEW v_paid_orders;
```

Or query `INFORMATION_SCHEMA.VIEWS` and `INFORMATION_SCHEMA.COLUMNS`, subject to privileges.

### 31.3. SQL SECURITY and permissions

MySQL offers options like `SQL SECURITY DEFINER` or `SQL SECURITY INVOKER` for views.

When running `CREATE OR REPLACE` or moving a view across schemas/owners, verify:

- The definer identity.
- Base-table access permissions.
- Client privileges.
- How the environment manages deployment accounts.

A migration that "runs the right query" with the wrong definer/privileges can still render the view unusable.

---

## 32. SQLite: CREATE VIEW Without General ALTER VIEW

SQLite supports `CREATE VIEW`:

```sql
CREATE VIEW v_paid_orders AS
SELECT
    order_id,
    amount AS paid_amount
FROM orders
WHERE status = 'PAID';
```

In sufficiently recent SQLite versions, a column name list can be specified:

```sql
CREATE VIEW v_paid_orders (
    order_id,
    paid_amount
) AS
SELECT order_id, amount
FROM orders
WHERE status = 'PAID';
```

### 32.1. No CREATE OR REPLACE VIEW like PostgreSQL

SQLite has no general `CREATE OR REPLACE VIEW` like PostgreSQL/MySQL and no `ALTER VIEW ... AS SELECT`.

To change a definition, you typically need to:

1. Identify dependent objects.
2. Save the old definition for rollback/migration.
3. `DROP VIEW` on the old view.
4. `CREATE VIEW` with the new definition.
5. Re-verify dependent views and application queries.

In SQLite, this DDL can be placed inside a transaction where supported:

```sql
BEGIN TRANSACTION;

DROP VIEW IF EXISTS v_paid_orders;

CREATE VIEW v_paid_orders AS
SELECT
    order_id,
    amount AS paid_amount
FROM orders
WHERE status = 'PAID';

COMMIT;
```

**This example recreates the same interface**, assuming `orders` exists. If you alter column structure while another view references old names, those views may fail; SQLite does not provide a dependency-graph guard like PostgreSQL's `DROP ... RESTRICT/CASCADE` in all scenarios.

### 32.2. Viewing a view's SQL

```sql
SELECT
    name,
    sql
FROM sqlite_schema
WHERE type = 'view'
  AND name = 'v_paid_orders';
```

Inspect columns:

```sql
PRAGMA table_info('v_paid_orders');
```

### 32.3. Avoid relying on auto-generated column names

SQLite strongly encourages explicit aliases or column name lists rather than relying on auto-generated expression names—a principle that aligns directly with the view-maintenance goals of this lesson.

---

## 33. Oracle: CREATE OR REPLACE VIEW and Dependencies

Oracle Database provides:

```sql
CREATE OR REPLACE VIEW v_paid_orders (
    order_id,
    paid_amount
) AS
SELECT
    order_id,
    amount
FROM orders
WHERE status = 'PAID';
```

Changing a view definition may cause dependent objects to require **validity checks or recompilation** under Oracle's dependency model.

### 33.1. Viewing Oracle dependencies

You can query metadata views such as:

```sql
SELECT
    name,
    type,
    referenced_owner,
    referenced_name,
    referenced_type
FROM user_dependencies
WHERE name = 'V_PAID_ORDERS';
```

For objects visible in other schemas, use `ALL_DEPENDENCIES` according to privileges.

Unquoted object names in Oracle are typically stored/displayed in uppercase in the data dictionary, which is why the example filters `'V_PAID_ORDERS'`.

### 33.2. Viewing definitions

You can query `USER_VIEWS` or run:

```sql
SELECT DBMS_METADATA.GET_DDL(
    'VIEW', 'V_PAID_ORDERS'
) AS ddl
FROM dual;
```

Privileges and schema/object names must match.

### 33.3. Invalid objects

After certain schema changes, views or dependent modules may enter an **INVALID** state. Oracle supports compilation/revalidation, though recompiling will not automatically fix a reference to a dropped column or incompatible change.

### 33.4. DDL and transactions

Oracle typically performs an **implicit commit** around many DDL statements. Do not assume you can wrap `CREATE OR REPLACE VIEW` in `BEGIN`/`ROLLBACK` like PostgreSQL to undo everything cleanly.

---

## 34. Quick Comparison Across DBMSs

| Need | PostgreSQL | SQL Server | MySQL | SQLite | Oracle |
| --- | --- | --- | --- | --- | --- |
| Create view | `CREATE VIEW` | `CREATE VIEW` | `CREATE VIEW` | `CREATE VIEW` | `CREATE VIEW` |
| Replace definition when view exists | `CREATE OR REPLACE VIEW` with existing-column limits | `CREATE OR ALTER VIEW`/`ALTER VIEW` | `CREATE OR REPLACE VIEW`/`ALTER VIEW` | Usually `DROP` + `CREATE` | `CREATE OR REPLACE VIEW` |
| Explicit column name list | Yes | Yes | Yes | Yes in supported versions | Yes |
| Rename view column | `ALTER VIEW ... RENAME COLUMN` | Usually update definition/metadata with appropriate tools | Update view definition | Recreate view | Update view definition as supported |
| Prevent base-table changes from breaking view | Dependency tracking | `SCHEMABINDING` | Constraints/validity vary by feature | Less dependency-graph protection | Dependency/invalid/recompile |
| View definition | `pg_get_viewdef` | `sys.sql_modules` | `SHOW CREATE VIEW` | `sqlite_schema` | `USER_VIEWS`/`DBMS_METADATA` |
| View dependencies | `pg_depend`/catalog | `sys.sql_expression_dependencies` | `INFORMATION_SCHEMA` and appropriate tools | Parse SQL in `sqlite_schema` | `USER_DEPENDENCIES`/`ALL_DEPENDENCIES` |
| DDL rollback like PostgreSQL | Yes for many view DDLs | Follows T-SQL rules | Do not assume equivalent | Transactional DDL where supported | Many DDLs trigger implicit commit |

**Do not treat this table as a license to copy syntax mechanically.** Before deploying, always check the DBMS documentation **and exact running version** for syntax, limits, and permissions.

## 35. Dependencies in Java Applications and APIs

A Java layer reading a view via JDBC:

```java
String sql = """
    SELECT order_id, customer_name, paid_amount
    FROM demo_v_paid_orders
    WHERE order_id = ?
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setInt(1, 101);

    try (ResultSet rs = ps.executeQuery()) {
        if (rs.next()) {
            long orderId = rs.getLong("order_id");
            String customerName =
                rs.getString("customer_name");
            BigDecimal amount =
                rs.getBigDecimal("paid_amount");

            System.out.println(
                orderId + " / " + customerName + " / " + amount
            );
        }
    }
}
```

If the database renames `paid_amount` to `amount_paid`:

- `SELECT paid_amount` becomes invalid.
- `rs.getBigDecimal("paid_amount")` fails unless the SQL query aliases it back to the old name.
- Mappers/DTOs may break when column names change.
- Reports not directly tracked by the database can still fail.

### 35.1. Client-side query aliases as a transitional step

If the new database view uses `amount_paid` while Java mappers have not been updated yet, the application can temporarily query:

```sql
SELECT
    order_id,
    customer_name,
    amount_paid AS paid_amount
FROM demo_v_paid_orders_v2
WHERE order_id = ?;
```

This restores the name `paid_amount` in **the client SQL query's result set**. It is a transitional technique—track its retirement deadline and never misuse it to mask semantic changes.

### 35.2. Positional mapping is even more fragile

Code like:

```java
BigDecimal amount = rs.getBigDecimal(4);
```

relies on **the fourth column position**. When column order changes or a column is inserted ahead of that position (in DBMSs that allow it), the application can silently read the wrong column without throwing an obvious error.

Selecting explicit columns and mapping by stable column names is much safer.

### 35.3. JSON APIs are contracts too

If the Java layer returns:

```json
{
  "orderId": 101,
  "paidAmount": 200.00
}
```

then renaming a database column does not have to force a JSON key change if the mapping layer actively preserves the API contract. Do not let SQL schema names automatically dictate public API changes without versioning.

---

## 36. Auditing Dependencies Before a Major Migration

Collect both **in-database dependencies** and **external consumers**.

### 36.1. Inside the database

- Which views reference the view being changed?
- Which functions/stored procedures use the view or its columns?
- Are there materialized views needing refresh/rebuild?
- Are intermediate tables populated from the view?
- Are there indexed views or schema-bound views (depending on DBMS)?
- Is the view used in triggers, policies, or access controls?
- Are any objects currently `INVALID`?

### 36.2. Outside the database

- Java/JDBC/ORM repositories.
- SQL embedded in code or configuration files.
- BI dashboards and semantic models.
- ETL/ELT jobs.
- Frequently run ad-hoc queries.
- File/CSV export reports.
- Downstream systems inspecting schemas via introspection.
- APIs/exports expecting specific column names, order, and types.

### 36.3. When the audit is incomplete

Do not rush to change the structure of a long-lived view. Instead:

1. Keep the old view.
2. Create a v2 view.
3. Collect valid query telemetry.
4. Announce a deprecation timeline.
5. Migrate clients in batches.
6. Drop the old view once you have sufficient evidence.

## 37. Common Mistakes

| Mistake | Why it is dangerous | How to handle it |
| --- | --- | --- |
| Using `CREATE VIEW ... AS SELECT *` in long-lived views | Implicit column contract; vulnerable to metadata shifts | List published columns explicitly |
| Relying on auto-generated names for `COUNT(*)`/expressions | Unstable and awkward to consume | Use clear aliases |
| Changing an alias in PostgreSQL `CREATE OR REPLACE VIEW` to rename an old column | Violates existing column name/order rules | Use `ALTER VIEW ... RENAME COLUMN` or v2 |
| Inserting a new column in the middle of a PostgreSQL view | Breaks the published column layout | Append at the end or create v2 |
| Changing `NUMERIC` to `TEXT` in an existing view | Dependent views and mappers can break | Preserve data types; add a column or create v2 |
| Changing logic while keeping the old metric name | SQL runs, but numbers carry the wrong meaning | Review data contract and versioning |
| Using `DROP VIEW ... CASCADE` to bypass dependency errors | Can drop many other views | Audit the graph; prefer compatible migrations |
| Thinking `IF EXISTS` ignores all `DROP` errors | Does not resolve active dependencies | Understand `RESTRICT`/`CASCADE` |
| Assuming the database finds every client | External code/BI tools are not fully tracked in catalogs | Maintain an external inventory |
| Running `ALTER TABLE` to change type/drop column without checking views | Can be blocked or invalidate views | Check dependencies first |
| Renaming a base column and assuming APIs auto-update | Internal rename does not rewrite Java SQL strings | Perform separate client migrations |
| Using `sp_refreshview` to "fix" a wrong `SELECT` | Only refreshes metadata where applicable; does not fix logic | Replace the definition properly |
| Ignoring SQL Server `SCHEMABINDING`/indexed views | DDL may be blocked or drop indexes | Check before running `ALTER` |
| Copying `CREATE OR REPLACE VIEW` into SQLite | Syntax error | `DROP`/`CREATE` with transactions and dependency planning |
| Creating a v2 view and forgetting `GRANT` | Clients lack access | Grant role permissions and test |
| Adding sensitive columns to a reporting view | Risks data exposure | Review security/data exposure |
| Confusing ordinary views with materialized views | Misunderstanding refresh/staleness | Manage each object type distinctly |
| Assuming transactional DDL fixes all clients | Atomic commit does not update external code | Use expand–migrate–contract |
| Using `SELECT *` with positional JDBC mapping | Easily reads the wrong column on schema change | Select explicit columns, map by name |
| Not keeping old definitions for rollback | Hard to recover after a failed deployment | Version DDL and migration scripts |

---

## 38. Practice Exercises with Solutions

These exercises use the PostgreSQL dataset from Section 4. For `ALTER` or `DROP` exercises, test inside a transaction and roll back if just practicing. After Section 12, `demo_v_paid_orders` is assumed to have the added `paid_year` column.

### Exercise 1. Create a view selecting only PAID orders

**Requirement:** Name columns `order_id`, `customer_id`, `paid_amount`.

```sql
CREATE VIEW demo_v_paid_simple (
    order_id,
    customer_id,
    paid_amount
) AS
SELECT
    order_id,
    customer_id,
    amount
FROM demo_view_orders
WHERE order_status = 'PAID';
```

**Answer:** four rows (101, 103, 105, 106). The view exposes `paid_amount`, not `amount`.

### Exercise 2. Alias an expression

**Requirement:** Total amount per customer; column name must be `total_paid`.

```sql
CREATE VIEW demo_v_totals_practice AS
SELECT
    customer_id,
    SUM(amount) AS total_paid
FROM demo_view_orders
WHERE order_status = 'PAID'
GROUP BY customer_id;
```

**Answer:** customer 1 has 200, customer 2 has 350, customer 3 has 100.

### Exercise 3. Why can't you select `amount` from the paid-orders view?

```sql
SELECT amount
FROM demo_v_paid_orders;
```

**Answer:** there is no `amount` column on the view's interface. The column is named `paid_amount`. You must query `SELECT paid_amount ...` or update the view contract intentionally.

### Exercise 4. Count columns of the view

```sql
SELECT
    COUNT(*) AS column_count
FROM information_schema.columns
WHERE table_name = 'demo_v_paid_orders';
```

**Answer:** after Section 12, the view has **5 columns**. Before adding `paid_year`, it has 4 columns. In multi-schema environments, also filter by `table_schema`.

### Exercise 5. Append a year column at the end

```sql
CREATE OR REPLACE VIEW demo_v_paid_orders AS
SELECT
    o.order_id,
    o.customer_id,
    c.customer_name,
    o.amount AS paid_amount,
    EXTRACT(YEAR FROM o.ordered_at)::INTEGER AS paid_year
FROM demo_view_orders AS o
JOIN demo_view_customers AS c
    ON c.customer_id = o.customer_id
WHERE o.order_status = 'PAID';
```

**Answer:** `paid_year` is the fifth column; existing columns retain their names, types, and order.

### Exercise 6. Rename the `paid_amount` column

```sql
BEGIN;

ALTER VIEW demo_v_paid_orders
RENAME COLUMN paid_amount TO amount_paid;

SELECT order_id, amount_paid
FROM demo_v_paid_orders
ORDER BY order_id;

ROLLBACK;
```

**Answer:** inside the transaction, the view exposes `amount_paid`. After rollback, the view still exposes `paid_amount`.

### Exercise 7. Why is CREATE OR REPLACE unsuitable for renaming an existing column?

**Answer:** PostgreSQL requires existing columns after replacement to keep the same names, order, and types. Use `ALTER VIEW ... RENAME COLUMN` for renaming, while still updating external clients.

### Exercise 8. Query total revenue from the dependent view

```sql
SELECT
    customer_id,
    customer_name,
    paid_order_count,
    total_paid
FROM demo_v_customer_sales
ORDER BY customer_id;
```

**Answer:** An `(1, 200)`, Bình `(2, 350)`, Chi `(1, 100)`. Dung does not appear because she has no `PAID` orders.

### Exercise 9. What happens when dropping a view that still has dependencies?

```sql
DROP VIEW demo_v_paid_orders RESTRICT;
```

**Answer:** PostgreSQL rejects it if `demo_v_customer_sales` or other objects still depend on it. Do not fix it with `CASCADE` unless the full deletion scope is approved.

### Exercise 10. Why avoid SELECT * inside a view definition?

**Answer:** it obscures the published schema, depends on DBMS metadata behavior, and creates risks when base tables add or alter columns. Listing column names and aliases explicitly is much safer.

### Exercise 11. Create v2 instead of renaming directly

```sql
CREATE VIEW demo_v_paid_amount_v2 AS
SELECT
    order_id,
    customer_id,
    customer_name,
    paid_amount AS amount_paid
FROM demo_v_paid_orders;
```

**Answer:** the new view exposes `amount_paid`, while the old view still exposes `paid_amount`. Clients can migrate gradually.

### Exercise 12. Inspect the stored SELECT of a view

```sql
SELECT pg_get_viewdef(
    'demo_v_paid_orders'::regclass,
    TRUE
);
```

**Answer:** PostgreSQL returns the view's `SELECT` definition, potentially reformatted with aliases, schemas, and formatting differing from the original statement.

### Exercise 13. Does renaming a base column automatically rename the view column?

**Question:** rename `demo_view_orders.amount` to `gross_amount`. Does the view's published column `paid_amount` automatically rename to `gross_amount`?

**Answer:** no. A view's output column is its own contract. PostgreSQL maintains internal references to the renamed source column, though clients querying the base column directly still need updating.

### Exercise 14. Does an ordinary view keep stale data after an UPDATE?

**Question:** `UPDATE` order 101 from 200 to 250 and read `demo_v_paid_orders` in the same transaction. Does an ordinary view hold onto the old 200 value?

**Answer:** an ordinary view has no separate materialized snapshot mechanism. Queries on the view see the updated value per transaction/isolation semantics. With an unrefreshed materialized view, the outcome differs.

### Exercise 15. What does SQL Server need when base-table metadata changes?

**Answer:** for non-schema-bound views, `sys.sp_refreshview` may be needed after metadata changes affecting the view, per SQL Server guidance. It does not replace fixing SQL definitions or verifying business logic.

### Exercise 16. How does SQLite update a view?

**Answer:** SQLite lacks general `CREATE OR REPLACE VIEW` or `ALTER VIEW ... AS SELECT` like PostgreSQL. Typically you `DROP`/`CREATE` inside an appropriate transaction and audit dependent views.

### Exercise 17. The permission pitfall of DROP/CREATE

**Question:** a role only has `SELECT` permission on an existing view. If you drop the view and recreate it with the same name, is the role guaranteed to still have read access?

**Answer:** never assume so. Check grants, ownership, and DBMS behavior; prefer tools that preserve the object on compatible edits when possible, or explicitly re-grant permissions on the recreated view.

### Exercise 18. Detecting dependencies in both directions

**Question:** before dropping `demo_v_paid_orders`, what do you need to know?

**Answer:** both **sources the view reads** (`orders`/`customers` tables), **upstream views depending on it** (`demo_v_customer_sales`), and external clients. System catalogs only capture part of the full system graph.

### Exercise 19. Is changing SUM output to a display string safe?

**Question:** replace `paid_amount NUMERIC` with `paid_amount TEXT` in the old view without creating v2.

**Answer:** PostgreSQL's `CREATE OR REPLACE VIEW` rejects changing an existing column's type. Additionally, `SUM(paid_amount)` views and `BigDecimal` mappers can break. Format in the application or create a new contract.

### Exercise 20. Choosing a migration strategy

**Situation:** API A uses `paid_amount`, Report B uses `demo_v_customer_sales`, and App C wants `amount_paid` plus `paid_month`.

**Answer:** create v2 with `amount_paid` and `paid_month`, keep v1 for A/B, grant permissions and verify v2 outputs, migrate clients gradually, then retire v1 once no dependencies remain. This is **expand–migrate–contract**, rather than deleting the old view immediately.

---

## 39. Safe Workflow for Changing a View in a Real Project

A view migration should proceed in this order:

1. **Define the goal:** renaming, adding a column, changing a type, updating a filter, or changing sources?
2. **Document the current contract:** names, order, types, nullability, column meanings, and access privileges.
3. **Classify the change:** structurally compatible, semantic-only, or schema-breaking?
4. **Audit in-DB dependencies:** view-on-view, functions, procedures, schema binding, materialized views.
5. **Audit clients:** Java, APIs, BI, ETL, reports, dynamic SQL.
6. **Choose the DDL strategy:** `CREATE OR REPLACE`/`ALTER` if suitable; v2 if incompatible.
7. **Avoid `SELECT *` in definitions:** declare columns explicitly.
8. **Review permissions/security:** owner, grants, security mode, RLS, sensitive columns.
9. **Test changes in staging:** query the view directly and all dependent views.
10. **Prepare ordered migrations:** expand steps, client cutover, contract/cleanup.
11. **Prepare rollback:** previous DDL, permissions, timing, v1 retention plan.
12. **Deploy according to DBMS traits:** watch transactional DDL, batches, metadata refresh, and invalid objects.
13. **Monitor post-deployment:** query errors, unusual row counts, metadata mapping issues, and unmigrated callers.
14. **Drop the old view only with solid evidence:** never use `CASCADE` as a shortcut.

### 39.1. Reconciling before and after outputs

If a change only optimizes a query **without changing semantics**, compare:

- Row counts.
- Row identifying keys.
- Key value columns.
- Types/precision.
- `NULL` cases.
- Outputs of dependent aggregate views.

If a change **intentionally alters semantics**, differing outputs can be expected; tests should then validate the new business rules rather than forcing equality.

### 39.2. Don't forget customers/groups with no data

The sample dataset includes customer Dung who has no orders. `demo_v_customer_sales` omits Dung because it is built from the `PAID` orders view.

If a new version wants to **include customers with no purchases at total 0**, that is not just a column rename—it changes **row counts and data scope**. Consider a new view name/version and notify consumers.

## 40. Quick Reference Table

| Question | Short answer |
| --- | --- |
| Must view columns match base-table column names? | **No**; use aliases or a column name list |
| Why name `SUM`/`COUNT` expressions? | To establish a clear, stable output contract |
| Should `CREATE VIEW ... AS SELECT *` be used long-term? | Usually **no**; list columns explicitly |
| Can PostgreSQL `CREATE OR REPLACE VIEW` rename an existing column? | **Not by changing an alias**; use `ALTER VIEW ... RENAME COLUMN` |
| Can PostgreSQL append new columns? | Yes, **at the end**, keeping existing column names/order/types |
| Can PostgreSQL change an existing column's type with OR REPLACE? | No |
| Can dependent views block `DROP`? | Yes, with `RESTRICT` in PostgreSQL |
| Is `CASCADE` safe for bypassing dependency errors? | No; it can drop other objects |
| Does the database automatically know all Java/BI callers? | Not completely |
| How to make big schema changes with minimal client breakage? | Create v2, migrate gradually, then retire v1 |
| Inspect a PostgreSQL definition? | `pg_get_viewdef` |
| Inspect PostgreSQL dependencies? | `pg_depend`/`pg_rewrite`/catalog, combined with an inventory |
| Refresh SQL Server view metadata? | `sp_refreshview` for applicable cases |
| Block base-table changes in SQL Server? | `WITH SCHEMABINDING` |
| How does SQLite update a view definition? | Usually `DROP`/`CREATE` with dependency planning |
| Does a materialized view auto-update its results? | Depends on refresh/maintenance; unlike an ordinary view |
| Is adding a column always non-breaking for APIs? | No; watch out for `SELECT *`, positional mapping, grants, and types |

**Conclusion:** When building views, treat **column names, order, types, and semantics** as a contract. PostgreSQL allows updating compatible definitions with `CREATE OR REPLACE VIEW`, supports column renames via `ALTER VIEW`, and tracks inter-object dependencies; other DBMSs have distinct syntax and protection levels. Before altering a widely used view, audit **dependent views, base tables, access privileges, and external applications**. When incompatible changes are required, an **create new view, migrate clients, then retire old view** strategy is far more reliable than dropping and rebuilding everything at once. Changing a view's `SELECT` takes seconds, but changing a **data contract** must be managed as a planned migration.
