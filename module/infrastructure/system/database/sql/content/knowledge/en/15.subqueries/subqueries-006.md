# Derived Tables in FROM and Output Column Names

In **Database SQL**, a `SELECT` statement does not have to read directly from physical tables alone. You can place **a subquery inside the `FROM` clause**, then treat its result set as a logical temporary table in the outer query. That result is commonly called a **derived table**, **subquery table**, or in some documentation an *inline view*.

Derived tables are especially useful when working in two stages: first filtering, computing, or aggregating data; then joining, filtering, or sorting a cleanly named result. The two most important parts of this technique are **aliasing the derived table** and **naming output columns so the outer query can reference them reliably**.

After this lesson, you will be able to:

- Write a subquery inside `FROM` and access its columns via an alias.
- Distinguish a **table alias** from a **column alias** and understand each name's visibility scope.
- Assign stable names to expressions, aggregates, `CASE`, and window functions.
- Use derived tables to pre-aggregate before a JOIN, filter on computed results, pick latest rows, and reuse intermediate outputs.
- Recognize constraints involving `ORDER BY`, `LIMIT`, `NULL`, correlated queries, `LATERAL`, and syntax differences across DBMSs.

## 1. What Is a Derived Table?

Look at this query:

```sql
SELECT
    order_id,
    quantity * unit_price AS line_amount
FROM order_items;
```

This query returns a row set with two columns named `order_id` and `line_amount`. If you place that entire `SELECT` inside the `FROM` clause of another SQL query, it becomes a **data source** for the outer query:

```sql
SELECT
    d.order_id,
    d.line_amount
FROM (
    SELECT
        order_id,
        quantity * unit_price AS line_amount
    FROM order_items
) AS d;
```

Reading from the inside out:

1. **Subquery:** selects `order_id` and computes `line_amount` as `quantity * unit_price`.
2. **Parentheses `(...)`:** delimit the scope of the subquery used as a `FROM` source.
3. **`AS d`:** assigns the derived table alias `d`.
4. **Outer query:** references `d.order_id` and `d.line_amount` as columns of a data source named `d`.

Diagram:

```text
Base table order_items
    order_id | quantity | unit_price
                |
                | SELECT order_id,
                |        quantity * unit_price AS line_amount
                v
Derived table d
    order_id | line_amount
                |
                | SELECT d.order_id, d.line_amount
                v
Final result
    order_id | line_amount
```

**Core point:** a derived table is the logical result of a query, **not a physical table created with `CREATE TABLE`**. This SQL statement creates no persistent table `d`, creates no new index for `d`, and modifies none of the underlying data.

A DBMS can execute a derived table in several ways (merging it into the outer query, partially materializing it, or choosing another plan). Writing a subquery in `FROM` **does not guarantee** that the database materializes the entire inner result into a physical temporary table first.

## 2. Basic Syntax and Two Kinds of Aliases

Common pattern:

```sql
SELECT
    table_alias.output_column
FROM (
    SELECT
        expression AS output_column
    FROM source_table
) AS table_alias;
```

There are **two distinct naming positions**:

| Position | Example | Role |
| --- | --- | --- |
| After an expression in the inner `SELECT` | `quantity * unit_price AS line_amount` | Name of the derived table's **output column** |
| After the subquery's closing parenthesis | `) AS d` | Name of the **data source / table alias** for the outer query to reference |
| In the outer `SELECT` | `d.line_amount AS amount_to_show` | **Final output column name**, which can differ from the inner name |

Example:

```sql
SELECT
    calc.line_amount AS amount_to_show
FROM (
    SELECT quantity * unit_price AS line_amount
    FROM order_items
) AS calc;
```

Here:

- `calc` is the **derived table** alias.
- `line_amount` is the **column name produced by the subquery**.
- `amount_to_show` is the column name **exposed to the caller of the outer query**.

Changing `amount_to_show` in the outer `SELECT` does not rename `line_amount` inside. Likewise, changing table alias `calc` to `d` does not change column name `line_amount`.

### Can You Omit AS?

Many DBMSs accept:

```sql
SELECT d.line_amount
FROM (
    SELECT quantity * unit_price AS line_amount
    FROM order_items
) d;
```

In PostgreSQL and several other dialects, `AS` before a table alias is optional. However, DBMS differences exist: traditional versions of **Oracle Database** do not allow `AS` before a table alias in `FROM`, so `) d` is often more convenient when writing inline views for Oracle.

Do not confuse that with `AS` used for column aliases in `SELECT`—that is a different position. When writing SQL for a specific engine, follow that engine's parser rules.

## 3. Why Does a Subquery in FROM Need a Table Name?

A `SELECT` inside `FROM` creates a data source. When the query involves other tables too, the DBMS needs a way to distinguish sources and qualify columns:

```sql
SELECT
    o.order_id,
    o.customer_id,
    totals.order_total
FROM orders AS o
JOIN (
    SELECT
        order_id,
        SUM(quantity * unit_price) AS order_total
    FROM order_items
    GROUP BY order_id
) AS totals
    ON totals.order_id = o.order_id;
```

In this statement:

- `o` represents the `orders` table.
- `totals` represents the aggregated result from `order_items`.
- `totals.order_id` is the JOIN key **output by the subquery**, not a direct reference to `order_items` in the outer scope.
- `totals.order_total` is the column created by `SUM(...) AS order_total`.

**Always give a derived table a meaningful alias**, even if certain DBMSs or versions allow omitting it.

Parser requirements across engines:

- **MySQL/MariaDB:** a derived table in `FROM` requires an alias.
- **SQL Server:** a derived table in `FROM` requires a correlation name (alias).
- **PostgreSQL:** versions prior to 16 require an alias; PostgreSQL 16+ allows omitting the alias on `FROM` subqueries in supported cases.
- **SQLite/Oracle:** some contexts allow an unaliased subquery source, but giving an alias improves readability, joining, and portability.

Exact syntax rules depend on engine version; **do not abandon clear naming just because one DBMS lets you omit an alias**.

## 4. Output Column Names Decide What the Outer Query Sees

A derived table **exposes only the columns selected by the inner `SELECT`**. Columns from underlying tables do not automatically leak into the outer scope.

Example:

```sql
SELECT
    d.order_id,
    d.line_amount
FROM (
    SELECT
        order_id,
        quantity * unit_price AS line_amount
    FROM order_items
) AS d;
```

The outer query can access `d.order_id` and `d.line_amount`. It **cannot access `d.quantity`** because `quantity` is not in the derived table's `SELECT` list:

```sql
-- INVALID if the derived table does not SELECT quantity:
SELECT d.quantity
FROM (
    SELECT
        order_id,
        quantity * unit_price AS line_amount
    FROM order_items
) AS d;
```

To expose `quantity` to the outer query, include it in the inner query:

```sql
SELECT d.order_id, d.quantity, d.line_amount
FROM (
    SELECT
        order_id,
        quantity,
        quantity * unit_price AS line_amount
    FROM order_items
) AS d;
```

### Columns Renamed Inside Lose Their Old Name Outside

```sql
SELECT d.order_total
FROM (
    SELECT
        SUM(quantity * unit_price) AS order_total
    FROM order_items
) AS d;
```

The exposed name is `order_total`. You cannot reference `d.SUM` or `d.quantity * d.unit_price` just because the inner expression used those columns. The outer query works strictly with the **selected expression outputs**; it cannot "reach through" the derived table to grab unexposed source columns.

### Name Non-Column Expressions Explicitly

When you `SELECT` a calculation without an alias:

```sql
SELECT quantity * unit_price
FROM order_items;
```

the DBMS must invent or display some default column name; auto-generated names are awkward, vary across DBMSs, and can be invalid or unreliable to reference through a derived table. Inside a derived table, always name expressions explicitly:

```sql
SELECT d.line_amount
FROM (
    SELECT quantity * unit_price AS line_amount
    FROM order_items
) AS d;
```

This rule is especially critical for `COUNT(*)`, `SUM(...)`, `CASE`, `COALESCE(...)`, `ROW_NUMBER()`, and string or date/time expressions.

## 5. Table Aliases and Name Scope

Nested SQL queries have **multiple name scopes**. An alias declared inside the subquery identifies a source **within the subquery**; the derived table's alias declared after the closing parenthesis is used **in the outer scope**.

Example:

```sql
SELECT
    t.order_id,
    t.order_total
FROM (
    SELECT
        i.order_id,
        SUM(i.quantity * i.unit_price) AS order_total
    FROM order_items AS i
    GROUP BY i.order_id
) AS t;
```

Scopes:

| Name | Where can it be used? | Meaning |
| --- | --- | --- |
| `i` | In the inner `SELECT`, inner `GROUP BY`, and inner conditions | Alias of the base table `order_items` |
| `t` | In the outer `SELECT`, outer `WHERE`, outer `JOIN`, etc. | Alias of the subquery result |
| `t.order_total` | In the outer query | Column exposed by the subquery |
| `i.unit_price` | Cannot be referenced directly in the outer query as written | `i` lives only in the inner scope |

The following is **invalid** because `i` is only defined inside the subquery:

```sql
-- INVALID: alias i does not exist in the outer SELECT scope.
SELECT i.unit_price
FROM (
    SELECT i.order_id, SUM(i.quantity * i.unit_price) AS order_total
    FROM order_items AS i
    GROUP BY i.order_id
) AS t;
```

You must choose one of two options: **expose the needed column from the subquery** if it makes sense at the grouped grain, or **JOIN back to the base table in the outer query** if detail rows are needed. You cannot both group by order and grab an arbitrary `unit_price` when an order has multiple items without defining how to choose it.

### A SELECT Alias Cannot Always Be Used in the Same-Level WHERE

Many DBMSs reject:

```sql
-- Non-portable and usually errors: alias line_amount is not in scope
-- for the same-level WHERE clause.
SELECT quantity * unit_price AS line_amount
FROM order_items
WHERE line_amount > 100;
```

You can wrap it in a derived table so the alias becomes a column **exposed logically before the outer `WHERE` is evaluated**:

```sql
SELECT d.order_id, d.line_amount
FROM (
    SELECT
        order_id,
        quantity * unit_price AS line_amount
    FROM order_items
) AS d
WHERE d.line_amount > 100;
```

This is a classic reason derived tables improve readability: **compute inside, filter by the named result outside**.

## 6. Duplicate Column Names and "Ambiguous Column" Errors

A derived table may be joined with another table that shares column names. Writing an unqualified `SELECT order_id` causes the DBMS to report an **ambiguous column** error:

```sql
-- Ambiguous: both o and t have order_id.
SELECT order_id, order_total
FROM orders AS o
JOIN (
    SELECT order_id, SUM(quantity * unit_price) AS order_total
    FROM order_items
    GROUP BY order_id
) AS t ON o.order_id = t.order_id;
```

Qualify explicitly:

```sql
SELECT
    o.order_id,
    t.order_total
FROM orders AS o
JOIN (
    SELECT order_id, SUM(quantity * unit_price) AS order_total
    FROM order_items
    GROUP BY order_id
) AS t ON o.order_id = t.order_id;
```

### Duplicate Names Within the Derived Table's Own Column List

Suppose a subquery emits two columns with the same name:

```sql
SELECT
    c.customer_id AS id,
    o.order_id AS id
FROM customers AS c
JOIN orders AS o ON o.customer_id = c.customer_id;
```

When run standalone, some clients display two columns both labeled `id`. But wrapping it as a **derived table** and referencing `d.id` is ambiguous; many DBMSs reject a subquery source with duplicate output column names, or behave inconsistently across dialects.

Give them **distinct, descriptive names**:

```sql
SELECT
    d.customer_id,
    d.order_id
FROM (
    SELECT
        c.customer_id AS customer_id,
        o.order_id AS order_id
    FROM customers AS c
    JOIN orders AS o ON o.customer_id = c.customer_id
) AS d;
```

In production code, avoid building a long-lived derived-table "interface" using `SELECT *` if future schema changes on base tables could introduce colliding column names.

## 7. Two Ways to Name Output Columns

### Approach 1 — Put AS Inside the Inner SELECT

This is the most readable and portable style:

```sql
SELECT d.order_id, d.order_total
FROM (
    SELECT
        order_id,
        SUM(quantity * unit_price) AS order_total
    FROM order_items
    GROUP BY order_id
) AS d;
```

The name `order_total` sits right beside the expression producing it; any reader immediately sees where the column comes from.

### Approach 2 — Column Alias List After the Table Alias

Some DBMSs support **positional** column naming right after the derived table alias. **PostgreSQL** example:

```sql
SELECT
    d.item_id,
    d.line_total
FROM (
    SELECT
        item_id,
        quantity * unit_price
    FROM order_items
) AS d(item_id, line_total);
```

Here:

- The first column of the inner `SELECT` is exposed as `item_id`.
- The second column is exposed as `line_total`.
- The outer query uses `d.item_id` and `d.line_total`.

**Order in the alias list matters**. Writing `AS d(line_total, item_id)` binds names **positionally**, not by expression content or type; `d.line_total` would refer to the first column and `d.item_id` to the second—silently swapping business meanings.

SQL Server also supports derived-table column alias lists in valid syntax. MySQL 8.0.14+ supports column name lists for derived tables using its syntax. However, **do not assume this syntax works in SQLite, Oracle, or every MariaDB version**. For portable SQL across engines, placing `AS` **directly in the inner `SELECT`** is far easier to maintain.

### What If You Name Columns Both Inside and Outside?

In PostgreSQL:

```sql
SELECT d.new_name
FROM (
    SELECT quantity * unit_price AS old_name
    FROM order_items
) AS d(new_name);
```

The name exposed at the derived-table level is `new_name`; `old_name` from the inner `SELECT` is overridden by the column alias list at the derived-table boundary. Across deeply nested layers, renaming columns repeatedly makes SQL hard to follow. Stick to one consistent naming convention and avoid needless renaming.

## 8. PostgreSQL Practice: Full Data Setup

This hands-on section uses **PostgreSQL** in a dedicated learning database. Tables use the `sql194_` prefix to avoid colliding with real business tables. Run create/drop commands only when those names are unused in your database.

### 8.1. Creating Three Tables

```sql
CREATE TABLE sql194_customers (
    customer_id   INTEGER PRIMARY KEY,
    customer_name VARCHAR(100) NOT NULL
);

CREATE TABLE sql194_orders (
    order_id    INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL
        REFERENCES sql194_customers(customer_id),
    status      VARCHAR(20) NOT NULL,
    ordered_at  TIMESTAMP NOT NULL
);

CREATE TABLE sql194_order_items (
    item_id    INTEGER PRIMARY KEY,
    order_id   INTEGER NOT NULL
        REFERENCES sql194_orders(order_id),
    quantity   INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(10, 2) NOT NULL CHECK (unit_price >= 0)
);
```

Relationships:

```text
sql194_customers                  sql194_orders
customer_id (PK)  1 ──────── N   customer_id (FK)
                                  order_id (PK)
                                      |
                                      | 1
                                      |
                                      | N
                                  sql194_order_items
                                  item_id (PK)
                                  order_id (FK)
                                  quantity, unit_price
```

### 8.2. Inserting Sample Data

```sql
INSERT INTO sql194_customers (customer_id, customer_name)
VALUES
    (1, 'An'),
    (2, 'Bình'),
    (3, 'Chi'),
    (4, 'Dũng');

INSERT INTO sql194_orders
    (order_id, customer_id, status, ordered_at)
VALUES
    (101, 1, 'PAID',      TIMESTAMP '2026-03-01 09:00:00'),
    (102, 1, 'PENDING',   TIMESTAMP '2026-03-02 10:00:00'),
    (103, 2, 'PAID',      TIMESTAMP '2026-03-03 11:00:00'),
    (104, 3, 'PAID',      TIMESTAMP '2026-03-04 12:00:00'),
    (105, 3, 'CANCELLED', TIMESTAMP '2026-03-05 13:00:00');

INSERT INTO sql194_order_items
    (item_id, order_id, quantity, unit_price)
VALUES
    (1001, 101, 2, 100.00),
    (1002, 101, 1,  50.00),
    (1003, 102, 1,  80.00),
    (1004, 103, 3,  40.00),
    (1005, 104, 2,  70.00),
    (1006, 105, 1,  30.00);
```

Basic data sanity check:

```sql
SELECT COUNT(*) AS customer_rows FROM sql194_customers;
SELECT COUNT(*) AS order_rows FROM sql194_orders;
SELECT COUNT(*) AS item_rows FROM sql194_order_items;
```

The counts are **4 customers, 5 orders, and 6 order items**. Customer `Dũng` has no orders yet, helping illustrate when to use `LEFT JOIN` in the outer query.

## 9. Aggregating in FROM Before Joining with Another Table

Problem: compute the **total amount per order** using `SUM(quantity * unit_price)`, then join with the orders table to retrieve status and customer ID.

### 9.1. Step 1 — Compute Totals in the Subquery

```sql
SELECT
    i.order_id,
    SUM(i.quantity * i.unit_price) AS order_total
FROM sql194_order_items AS i
GROUP BY i.order_id
ORDER BY i.order_id;
```

Intermediate result:

| order_id | order_total |
| ---: | ---: |
| 101 | 250.00 |
| 102 | 80.00 |
| 103 | 120.00 |
| 104 | 140.00 |
| 105 | 30.00 |

This produces **one row per `order_id`**. The name `order_total` is created via an alias in the inner `SELECT`.

### 9.2. Step 2 — Use the Grouped Result as a Derived Table

```sql
SELECT
    o.order_id,
    o.customer_id,
    o.status,
    totals.order_total
FROM sql194_orders AS o
JOIN (
    SELECT
        i.order_id,
        SUM(i.quantity * i.unit_price) AS order_total
    FROM sql194_order_items AS i
    GROUP BY i.order_id
) AS totals
  ON totals.order_id = o.order_id
ORDER BY o.order_id;
```

The `totals` alias exposes two columns: `order_id` and `order_total`. The outer query does not need to recalculate `quantity * unit_price` or add detail columns to its own `GROUP BY`.

### Why Can Pre-Aggregating Before a JOIN Help?

If you join orders straight to items, an order with multiple items repeats multiple times. Aggregating by `order_id` first gives each order **one total row**, making it straightforward to join customers, statuses, or other tables. Still, pre-aggregation is **not automatically right for every task**: if a filter must apply to individual items before summing, that filter belongs inside the subquery.

**Watch out for orders without items:** a `GROUP BY order_id` subquery only emits groups for orders with at least one item; to keep orders with zero items, use `LEFT JOIN` from `sql194_orders` to `totals` and decide how `NULL` in `order_total` should be handled by business rules.

## 10. Derived Tables for Customer-Level Aggregation

Requirement: calculate the **number of PAID orders** and **total PAID spend** per customer while still displaying customers with no orders.

We can build a derived table from orders and order totals, then `LEFT JOIN` to customers.

```sql
SELECT
    c.customer_id,
    c.customer_name,
    COALESCE(p.paid_order_count, 0) AS paid_order_count,
    COALESCE(p.paid_amount, 0) AS paid_amount
FROM sql194_customers AS c
LEFT JOIN (
    SELECT
        o.customer_id,
        COUNT(*) AS paid_order_count,
        SUM(t.order_total) AS paid_amount
    FROM sql194_orders AS o
    JOIN (
        SELECT
            i.order_id,
            SUM(i.quantity * i.unit_price) AS order_total
        FROM sql194_order_items AS i
        GROUP BY i.order_id
    ) AS t
      ON t.order_id = o.order_id
    WHERE o.status = 'PAID'
    GROUP BY o.customer_id
) AS p
  ON p.customer_id = c.customer_id
ORDER BY c.customer_id;
```

Result from the dataset:

| customer_id | customer_name | paid_order_count | paid_amount |
| ---: | --- | ---: | ---: |
| 1 | An | 1 | 250.00 |
| 2 | Bình | 1 | 120.00 |
| 3 | Chi | 1 | 140.00 |
| 4 | Dũng | 0 | 0.00 |

Layer-by-layer breakdown:

1. `t`: from line items, computes a single `order_total` per `order_id`.
2. `p`: keeps only `PAID` orders, joins `t`, then groups by `customer_id` to produce `paid_order_count` and `paid_amount`.
3. Outer query: `LEFT JOIN`s `p` to all `sql194_customers` so customers without a matching row in `p` are preserved.
4. Outer `COALESCE`: turns `NULL` from missing `p` groups into `0` **per reporting convention**.

In this sample, every PAID order has items. In a real system where a PAID order might have zero items, the inner `JOIN t` would drop that order from `paid_order_count`. If business rules require **counting all PAID orders including empty ones**, use a `LEFT JOIN` from orders to item totals and define how missing totals aggregate instead of reusing this query blindly.

### Output Column Names Across Two Layers

| Layer | Table alias | Exposed columns |
| --- | --- | --- |
| Innermost | `t` | `order_id`, `order_total` |
| Middle | `p` | `customer_id`, `paid_order_count`, `paid_amount` |
| Outermost | `c` and `p` | `c.customer_name`, `p.paid_amount`, etc. |
| Final result | — | `customer_id`, `customer_name`, `paid_order_count`, `paid_amount` |

Misnaming across layers—such as referencing `p.order_total` in the outer query—fails because `p` **does not expose** that column; it only exposes the aggregated `paid_amount` and the columns listed in `p`'s `SELECT`.

## 11. Computing First, Then Filtering by Column Name Outside

A frequent benefit is **filtering on a computed expression** without repeating the formula in the same-level `WHERE`.

For example, find line items with a line amount of 100 or more:

```sql
SELECT
    d.item_id,
    d.order_id,
    d.line_amount
FROM (
    SELECT
        item_id,
        order_id,
        quantity * unit_price AS line_amount
    FROM sql194_order_items
) AS d
WHERE d.line_amount >= 100
ORDER BY d.item_id;
```

Result from the sample table:

| item_id | order_id | line_amount |
| ---: | ---: | ---: |
| 1001 | 101 | 200.00 |
| 1004 | 103 | 120.00 |
| 1005 | 104 | 140.00 |

The outer `WHERE d.line_amount >= 100` works because `line_amount` is already an **output column of derived table `d`**.

### Filtering Inside vs. Outside Can Mean Different Things

Compare two problems:

**A. Sum only items whose individual line amount is at least 100:**

```sql
SELECT
    order_id,
    SUM(line_amount) AS total_of_large_lines
FROM (
    SELECT
        order_id,
        quantity * unit_price AS line_amount
    FROM sql194_order_items
) AS d
WHERE line_amount >= 100
GROUP BY order_id;
```

**B. Sum all items, then keep orders whose order total is at least 100:**

```sql
SELECT
    d.order_id,
    d.order_total
FROM (
    SELECT
        order_id,
        SUM(quantity * unit_price) AS order_total
    FROM sql194_order_items
    GROUP BY order_id
) AS d
WHERE d.order_total >= 100;
```

These two queries **mean different things**. In A, lower-priced items are excluded before summing; in B, order totals sum every item first, and then orders are filtered. For order 101, A sums only line 200 (dropping 50), whereas B totals 250.

Whenever designing a derived table, ask: **does this filter apply to detail rows or to aggregated results?**

## 12. Derived Tables with GROUP BY, HAVING, and DISTINCT

A subquery in `FROM` can use any valid SQL clauses such as `WHERE`, `GROUP BY`, `HAVING`, and `DISTINCT`.

### Filtering Groups with HAVING Before Passing to the Outer Query

```sql
SELECT
    d.order_id,
    d.item_count,
    d.order_total
FROM (
    SELECT
        order_id,
        COUNT(*) AS item_count,
        SUM(quantity * unit_price) AS order_total
    FROM sql194_order_items
    GROUP BY order_id
    HAVING COUNT(*) >= 2
) AS d
ORDER BY d.order_id;
```

Result: only **order 101** has two line items. In the outer query, `item_count` and `order_total` are ordinary columns of `d`; they are no longer `COUNT`/`SUM` aggregates to recompute at the outer level.

### DISTINCT Creates a Deduplicated Value Set

```sql
SELECT
    d.customer_id
FROM (
    SELECT DISTINCT customer_id
    FROM sql194_orders
) AS d
ORDER BY d.customer_id;
```

Qualifying customer IDs: **1, 2, 3**. Customers 1 and 3 have multiple orders, yet each appears once because `DISTINCT` ran inside the subquery.

**Do not reflexively use DISTINCT to patch a broken JOIN.** If a JOIN multiplies rows due to missing join predicates, `DISTINCT` inside a derived table only hides the symptom rather than fixing the relationship. Understand the join keys and desired row grain first.

### Difference Between Outer WHERE and Inner HAVING

`HAVING` selects **groups** after aggregation inside the subquery. An outer `WHERE` filters **already-produced rows of the derived table**. For a single aggregate and matching condition, both can produce identical results; when the subquery exposes multiple columns/groups or the outer query adds joins, choosing the right placement clarifies intent and avoids filtering at the wrong stage.

## 13. Picking the Latest Record per Group with ROW_NUMBER

A powerful use case for derived tables: **computing a window function in the subquery**, then filtering on the rank in the outer query.

Requirement: get the **latest order for each customer with orders**, based on `ordered_at`; break timestamp ties using `order_id`.

```sql
-- PostgreSQL; ROW_NUMBER is also available in many modern DBMSs.
SELECT
    ranked.customer_id,
    ranked.order_id,
    ranked.status,
    ranked.ordered_at
FROM (
    SELECT
        o.customer_id,
        o.order_id,
        o.status,
        o.ordered_at,
        ROW_NUMBER() OVER (
            PARTITION BY o.customer_id
            ORDER BY o.ordered_at DESC, o.order_id DESC
        ) AS row_num
    FROM sql194_orders AS o
) AS ranked
WHERE ranked.row_num = 1
ORDER BY ranked.customer_id;
```

Result on the sample data:

| customer_id | order_id | status |
| ---: | ---: | --- |
| 1 | 102 | PENDING |
| 2 | 103 | PAID |
| 3 | 105 | CANCELLED |

Customer 4 has no orders and thus **produces no row** inside `ranked`; to still include customer 4, `LEFT JOIN` `sql194_customers` to `ranked`.

**Why is a derived table needed here?** In many DBMSs, you cannot place `ROW_NUMBER()` directly inside the `WHERE` clause of the same query level that computes the window function. The subquery computes `row_num`, and the outer query treats it as an **output column** and filters `row_num = 1`.

### Pick a Deterministic Ordering

If two orders share the exact same `ordered_at`, `ORDER BY ordered_at DESC` alone can pick arbitrarily among tied rows. Adding `order_id DESC` when `order_id` is unique ensures deterministic selection across runs on the same dataset.

Do not equate "latest" with "largest ID" unless your business design strictly guarantees that ID order reflects chronological time.

## 14. ORDER BY Inside a Derived Table and Final Result Order

A common misconception: if a subquery has `ORDER BY`, the outer query automatically preserves that order.

**Do not rely on this.** SQL only guarantees final output ordering when an appropriate `ORDER BY` sits on the **outermost query level**. The optimizer may merge or reorder derived-table execution; any incidental order from the subquery is not an ordering contract for the outer query.

Example:

```sql
-- Do not expect the outer SELECT to preserve the subquery's order.
SELECT d.order_id, d.ordered_at
FROM (
    SELECT order_id, ordered_at
    FROM sql194_orders
    ORDER BY ordered_at DESC
) AS d;
```

To sort the final result, write it explicitly:

```sql
SELECT d.order_id, d.ordered_at
FROM (
    SELECT order_id, ordered_at
    FROM sql194_orders
) AS d
ORDER BY d.ordered_at DESC, d.order_id DESC;
```

### When Inner ORDER BY Actually Matters: LIMIT/FETCH

A subquery can combine `ORDER BY` with `LIMIT`/`FETCH` to **select a subset first**. There, sorting is part of the row-selection rule, while final presentation order still needs its own outer `ORDER BY`.

PostgreSQL example: pick the **3 latest orders**, then join customer names:

```sql
SELECT
    latest.order_id,
    latest.ordered_at,
    c.customer_name
FROM (
    SELECT
        order_id,
        customer_id,
        ordered_at
    FROM sql194_orders
    ORDER BY ordered_at DESC, order_id DESC
    LIMIT 3
) AS latest
JOIN sql194_customers AS c
  ON c.customer_id = latest.customer_id
ORDER BY latest.ordered_at DESC, latest.order_id DESC;
```

The subquery decides **which three orders** are chosen. The outer `ORDER BY` guarantees **the display order** of those three orders after the JOIN.

**Dialect differences:** MySQL/MariaDB, PostgreSQL, and SQLite support familiar `LIMIT` syntax; SQL Server typically uses `TOP` or `OFFSET ... FETCH` with `ORDER BY`; Oracle uses `FETCH FIRST ... ROWS ONLY` in supported versions. Some DBMSs restrict `ORDER BY` inside derived tables unless paired with a valid limiting clause; never copy PostgreSQL queries straight into SQL Server without checking.

## 15. How Do Derived Tables, CTEs, and VIEWs Differ?

The exact same per-order item aggregation can be written as a **derived table** or a **CTE (Common Table Expression)**.

### Derived Table in FROM

```sql
SELECT o.order_id, totals.order_total
FROM sql194_orders AS o
JOIN (
    SELECT
        order_id,
        SUM(quantity * unit_price) AS order_total
    FROM sql194_order_items
    GROUP BY order_id
) AS totals
  ON totals.order_id = o.order_id;
```

### CTE with WITH

```sql
WITH totals AS (
    SELECT
        order_id,
        SUM(quantity * unit_price) AS order_total
    FROM sql194_order_items
    GROUP BY order_id
)
SELECT o.order_id, totals.order_total
FROM sql194_orders AS o
JOIN totals
  ON totals.order_id = o.order_id;
```

### Stored VIEW in the Schema

```sql
-- PostgreSQL; shown only for when a reusable interface is needed:
CREATE VIEW sql194_order_totals_view AS
SELECT
    order_id,
    SUM(quantity * unit_price) AS order_total
FROM sql194_order_items
GROUP BY order_id;
```

A view is a named **database object** in the schema that persists until altered or dropped, whereas a derived table exists only for the **enclosing query**.

| Characteristic | Derived table | CTE | Regular VIEW |
| --- | --- | --- | --- |
| Where defined | Inside `FROM (SELECT ...)` | `WITH name AS (...)` | `CREATE VIEW name AS ...` |
| Name scope | Enclosing query/`FROM` block | The SQL statement containing the CTE, per engine scoping rules | Schema object, queryable later |
| Reusing the name multiple times in one query | Usually requires repeating or restructuring | Can reference the CTE name multiple times where supported | Yes |
| Persists after the query | No | No | Yes |
| Materializes data physically by default | Not guaranteed | Not guaranteed | Regular views do not; materialized views are distinct |
| Best suited for | Small transformations tied to one JOIN | Multi-step queries, repeated references | Query logic shared across apps/reports |

**Never assume CTEs are always faster than derived tables** or vice versa. Optimizers may inline, materialize, or rewrite either construct depending on DBMS, version, query structure, and settings. For complex queries, write whichever form **communicates intent most clearly**, then inspect the execution plan on real data.

## 16. Regular Derived Tables vs. Correlated Queries: LATERAL/APPLY

A regular derived table in `FROM` is normally written as a self-contained source that **does not directly depend on an alias from another table at the same `FROM` level**.

Conceptual example:

```sql
-- Non-portable and errors in many DBMSs without LATERAL:
SELECT c.customer_id, recent.order_id
FROM sql194_customers AS c
JOIN (
    SELECT order_id
    FROM sql194_orders AS o
    WHERE o.customer_id = c.customer_id
    ORDER BY ordered_at DESC, order_id DESC
    LIMIT 1
) AS recent
  ON TRUE;
```

Here the subquery attempts to reference `c.customer_id` from a table **listed earlier in the same `FROM` clause**. In PostgreSQL, this requires **`LATERAL`** (or an alternative formulation), not a plain derived table.

### PostgreSQL: LEFT JOIN LATERAL

```sql
SELECT
    c.customer_id,
    c.customer_name,
    recent.order_id,
    recent.ordered_at
FROM sql194_customers AS c
LEFT JOIN LATERAL (
    SELECT
        o.order_id,
        o.ordered_at
    FROM sql194_orders AS o
    WHERE o.customer_id = c.customer_id
    ORDER BY o.ordered_at DESC, o.order_id DESC
    LIMIT 1
) AS recent
  ON TRUE
ORDER BY c.customer_id;
```

Explanation:

- `LATERAL` allows the subquery to reference `c.customer_id` from the outer row.
- The subquery finds the **single latest order** for the current customer.
- `LEFT JOIN LATERAL ... ON TRUE` retains customers without orders; `recent` columns become `NULL` for them.
- Results for customers 1, 2, 3 are orders 102, 103, 105 respectively; customer 4 has `order_id = NULL`.

### Differences Across DBMSs

| DBMS | Common mechanism for a subquery source referencing outer rows |
| --- | --- |
| PostgreSQL | `LATERAL` in `FROM`; works with `CROSS JOIN` or `LEFT JOIN` |
| MySQL 8.0.14+ | Supports lateral derived tables in specified contexts |
| MariaDB | `LATERAL`/syntax support differs from MySQL by version; check your engine docs |
| SQL Server | `CROSS APPLY` and `OUTER APPLY`; `TOP (1) ... ORDER BY` commonly picks latest rows |
| Oracle Database | Supports `LATERAL`/`CROSS APPLY`/`OUTER APPLY` in supported versions |
| SQLite | Does not natively support PostgreSQL-style `LATERAL` syntax; typically uses window functions or correlated scalar subqueries |

**You do not need LATERAL for every derived table.** When the subquery aggregates **all orders** into a standalone `totals` table, `JOIN (SELECT ... GROUP BY ...) AS totals` as shown earlier is completely appropriate.

### Non-LATERAL Alternative

The `ROW_NUMBER()` technique in Section 13 produces a standalone derived table `ranked` and filters `row_num = 1`. It also solves "latest order per customer" cleanly when your DBMS lacks lateral derived tables or when window execution suits the optimizer better.

## 17. NULLs, Missing Columns, and LEFT JOIN with Derived Tables

There are two ways a column from a derived table becomes `NULL` in the outer query:

1. **The inner expression itself returns `NULL`**, such as `SUM(...)` when a group has no valid values under aggregate rules.
2. **A `LEFT JOIN` finds no matching partner**, filling all right-hand derived-table columns with `NULL`.

Example:

```sql
SELECT
    c.customer_id,
    c.customer_name,
    totals.order_total
FROM sql194_customers AS c
LEFT JOIN (
    SELECT
        o.customer_id,
        SUM(i.quantity * i.unit_price) AS order_total
    FROM sql194_orders AS o
    JOIN sql194_order_items AS i
      ON i.order_id = o.order_id
    GROUP BY o.customer_id
) AS totals
  ON totals.customer_id = c.customer_id
ORDER BY c.customer_id;
```

Customer 4 has no orders, so **no matching row exists in `totals`**, and `totals.order_total` appears as `NULL` in the outer output.

If reporting conventions specify `0` for customers without orders:

```sql
SELECT
    c.customer_id,
    COALESCE(totals.order_total, 0) AS order_total_to_show
FROM sql194_customers AS c
LEFT JOIN (
    SELECT
        o.customer_id,
        SUM(i.quantity * i.unit_price) AS order_total
    FROM sql194_orders AS o
    JOIN sql194_order_items AS i
      ON i.order_id = o.order_id
    GROUP BY o.customer_id
) AS totals
  ON totals.customer_id = c.customer_id
ORDER BY c.customer_id;
```

**`COALESCE` is a business choice**, not a mandatory rule after every `LEFT JOIN`. When revenue is unknown due to missing unit prices or quantities, replacing `NULL` with `0` can disguise missing data.

### Counting After LEFT JOIN: COUNT(*) vs. COUNT(column)

To count customers with or without a matching summary group, do not treat `COUNT(*)` as the number of right-side groups without accounting for `LEFT JOIN` padded rows.

Example:

```sql
SELECT
    COUNT(*) AS all_customer_rows,
    COUNT(t.customer_id) AS customers_with_orders
FROM sql194_customers AS c
LEFT JOIN (
    SELECT customer_id
    FROM sql194_orders
    GROUP BY customer_id
) AS t
  ON t.customer_id = c.customer_id;
```

`all_customer_rows = 4`, `customers_with_orders = 3`. `COUNT(t.customer_id)` excludes customer 4 because `t.customer_id` is `NULL` in the unmatched `LEFT JOIN` row.

## 18. Performance and How Optimizers Handle Derived Tables

Writing a derived table **is not equivalent** to "create and save a temporary table first, then run the outer `SELECT`." Depending on the DBMS and query, the optimizer may:

- **Flatten/merge:** fold the subquery into the outer query for joint optimization.
- **Push down predicates:** push an outer `WHERE` condition inside when semantics stay identical.
- **Materialize:** compute and buffer intermediate results in memory or on disk if beneficial or required.
- Choose different JOIN/index plans based on estimated row counts, join order, filters, and statistics.

Example:

```sql
SELECT d.order_id, d.order_total
FROM (
    SELECT
        order_id,
        SUM(quantity * unit_price) AS order_total
    FROM sql194_order_items
    GROUP BY order_id
) AS d
WHERE d.order_total >= 100;
```

Here `d.order_total` is a **post-aggregation** result. You cannot arbitrarily push `order_total >= 100` down as `WHERE quantity * unit_price >= 100` before `GROUP BY`, because that **changes the meaning**; a sound optimizer preserves aggregation semantics regardless of execution strategy.

### Index Base Tables, Never Alias d

Derived table `d` does not exist as a physical table in the schema, so:

```sql
-- WRONG idea: d is only a query alias, not a physical table.
-- CREATE INDEX ix_d_order_total ON d(order_total);
```

is not how indexing works for derived tables.

Instead, look at the base tables and how queries access them:

```sql
-- PostgreSQL: example index on the column used for grouping/joining.
CREATE INDEX ix_sql194_items_order_id
ON sql194_order_items(order_id);
```

This index can help when joining or grouping by `order_id` on large tables; on a 6-row sample table, the planner will likely pick a sequential scan. Whether to create an index depends on workload and existing indexes—for instance, a foreign key on `order_id` in PostgreSQL does not automatically create an index on the child column.

### Inspect with EXPLAIN Instead of Guessing

```sql
-- PostgreSQL:
EXPLAIN
SELECT
    o.order_id,
    d.order_total
FROM sql194_orders AS o
JOIN (
    SELECT
        order_id,
        SUM(quantity * unit_price) AS order_total
    FROM sql194_order_items
    GROUP BY order_id
) AS d ON d.order_id = o.order_id;
```

The plan may reveal hash aggregates, sort aggregates, hash joins, nested loops, subquery scans, or other variants. **Never assume a "Subquery Scan" node is guaranteed just because the SQL contains a derived table.**

When timing is needed, PostgreSQL offers `EXPLAIN (ANALYZE, BUFFERS)`; because `ANALYZE` **actually runs the query**, run only approved test queries in an appropriate environment.

### Deeply Nested Derived Tables Are Not Necessarily Better

Nesting `SELECT` five or six levels deep just to rename one column at a time makes SQL hard to read. If an expression is simple, compute it directly in the outer query. When there are multiple logical stages, CTEs often make naming and reuse cleaner.

**The goal of a derived table is to clarify a stage of data transformation**, not to pile up as many layers as possible.

## 19. Common Errors with Table Aliases and Output Column Names

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| Derived table missing alias error | Dialect requires a source alias after `(SELECT ...)` | Add `AS d` or `d` per DBMS |
| Column `line_amount` does not exist | Subquery omitted `AS line_amount` | Alias the column inside the inner `SELECT` |
| Trying to read `d.quantity` when derived table only exposes `order_total` | Source column was not selected inside | Expose it if meaningful at that grain, or JOIN detail data at the right level |
| `ambiguous column name` error | Two sources share a column name and SQL omitted a prefix | Qualify with `o.order_id`, `d.order_id` |
| Derived table has two columns named `id` | Inner `SELECT` reused an alias or used `SELECT *` across tables | Give distinct, descriptive aliases |
| Positional column alias list returns wrong values | Alias list after table name binds **by position** | Match exact column order or use `AS` inside inner `SELECT` |
| Oracle errors on `) AS d` | Oracle inline-view alias syntax differences | Use `) d` where appropriate |
| SQL Server errors on `ORDER BY` inside derived table | Dialect restricts `ORDER BY` in `FROM` subqueries without valid `TOP`/`FETCH` | Move `ORDER BY` outside, or use `TOP`/`OFFSET FETCH` properly |
| Outer `WHERE` referencing same-level `SELECT` alias fails | Alias is not in scope for same-level `WHERE` | Compute inside a derived table, filter outside |
| Outer `GROUP BY` yields unexpected extra rows | Joining a detail table multiplied rows | Define one row per order/customer; aggregate at the right stage |
| Filtering `line_amount >= 100` corrupts order totals | Filtered line items before `SUM` instead of filtering totals after `SUM` | Distinguish detail-level vs. group-level predicates |
| `LEFT JOIN` silently behaves like `INNER JOIN` | `WHERE d.some_col = ...` drops unmatched rows with `NULL` | Put filter in `ON`/subquery or allow `NULL` intentionally |
| "Latest" row shifts when timestamps tie | `ROW_NUMBER` lacks a tie-breaker | Add a unique key to the window `ORDER BY` |
| Assuming inner `ORDER BY` persists outside | Outer query lacks its own `ORDER BY` | Put `ORDER BY` on the final query level |
| Derived table tries to reference sibling `FROM` alias | Missing `LATERAL` or equivalent mechanism | Use `LATERAL`/APPLY or window/CTE |
| Assuming subqueries always materialize | Optimizer may merge, push down, or inline | Inspect the execution plan instead of guessing from syntax |

## 20. Syntax Differences Across SQL Engines

The general form `FROM (SELECT ...) alias` is widely supported, with several important dialect details:

| DBMS | Derived table alias | Column naming | Notes |
| --- | --- | --- | --- |
| **PostgreSQL** | `AS d` standard; PostgreSQL 16+ relaxes alias requirement in some cases | `SELECT expr AS x`; supports `AS d(x, y)` | Supports `LATERAL`, `LIMIT`, window functions |
| **MySQL** | Alias required for derived tables | Alias in `SELECT`; column list after alias in supported versions | `LIMIT`, optimizer may merge or materialize derived tables |
| **MariaDB** | Alias for derived tables per version syntax | Prefer alias in `SELECT` | `LATERAL`/alias-list features differ from MySQL; check version docs |
| **SQL Server** | Correlation name required; `AS d` allowed | Alias in `SELECT` and positional alias list | `TOP`/`OFFSET FETCH`, `CROSS/OUTER APPLY`, restricts `ORDER BY` in `FROM` subqueries |
| **SQLite** | Alias commonly supported, optional in some cases | Prefer `SELECT expr AS x` | Do not assume PostgreSQL-style column alias list after table name |
| **Oracle Database** | Usually `) d` for inline views; `AS` before table alias varies by version | Prefer aliasing inside inner `SELECT` | `FETCH FIRST` in supported versions, `LATERAL`/APPLY where supported |

### PostgreSQL

```sql
SELECT d.order_total
FROM (
    SELECT SUM(quantity * unit_price) AS order_total
    FROM sql194_order_items
) AS d;
```

### MySQL / MariaDB

```sql
-- MySQL / MariaDB: derived tables require an alias.
SELECT d.order_total
FROM (
    SELECT SUM(quantity * unit_price) AS order_total
    FROM order_items
) AS d;
```

### SQL Server

```sql
-- SQL Server:
SELECT d.order_total
FROM (
    SELECT SUM(quantity * unit_price) AS order_total
    FROM dbo.order_items
) AS d;
```

If you need top N rows by timestamp inside a derived table, SQL Server typically pairs `TOP (N)` with `ORDER BY` inside the subquery, or uses `OFFSET ... FETCH` where permitted.

### SQLite

```sql
-- SQLite:
SELECT d.order_total
FROM (
    SELECT SUM(quantity * unit_price) AS order_total
    FROM order_items
) AS d;
```

This simple aggregation works when `order_items` has matching columns and numeric values; SQLite uses flexible dynamic typing, so watch numeric columns if values were stored as text.

### Oracle Database

```sql
-- Oracle Database: table aliases typically omit AS.
SELECT d.order_total
FROM (
    SELECT SUM(quantity * unit_price) AS order_total
    FROM order_items
) d;
```

Oracle documentation commonly refers to a subquery in `FROM` as an **inline view**. The concept is identical: supplying a derived result set as a data source for the outer query.

**Practical rule of thumb:** even when syntax varies, **column aliases inside the inner `SELECT`** and the **table alias right after the parentheses** remain two separate concepts; never confuse which names are exposed at each level.

## 21. Writing Safe, Maintainable Derived Tables

### Use Stable Names, Not SELECT *

In reports and APIs, expose an **explicit column list**:

```sql
SELECT
    d.customer_id,
    d.paid_order_count,
    d.paid_amount
FROM (
    SELECT
        customer_id,
        COUNT(*) AS paid_order_count,
        SUM(total_amount) AS paid_amount
    FROM orders
    WHERE status = 'PAID'
    GROUP BY customer_id
) AS d;
```

If new columns are added to base tables later, the columns exposed by `d` stay fixed. Using `SELECT *` across multiple joined tables in a derived table can introduce duplicate column names or alter the column count and order expected by callers.

### Never Concatenate User Input Directly into SQL

Filter values such as status, date bounds, and customer IDs should be **bound via prepared statements**. JDBC example:

```java
String sql = """
    SELECT d.customer_id, d.paid_order_count
    FROM (
        SELECT customer_id, COUNT(*) AS paid_order_count
        FROM orders
        WHERE status = ?
        GROUP BY customer_id
    ) AS d
    WHERE d.paid_order_count >= ?
    """;

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, "PAID");
    statement.setInt(2, 2);

    try (ResultSet rs = statement.executeQuery()) {
        while (rs.next()) {
            System.out.println(
                rs.getLong("customer_id") + ": "
                + rs.getLong("paid_order_count")
            );
        }
    }
}
```

This Java snippet assumes an open `connection` and imports for `PreparedStatement` and `ResultSet` from `java.sql`. Prepared statements **separate data values from SQL text**; they are not placeholders for table names or column names.

If an application lets users pick sort columns or output columns dynamically, validate against an **allowlist** of approved identifiers and quote them per dialect. Never interpolate user-supplied alias names, table names, or `ORDER BY` fragments straight into SQL.

### Choose Names That Describe Row Grain

An alias like `totals` or `per_order` is far clearer than `t1` in multi-layered queries. When aggregating, column names should communicate:

- **Grain/unit**: `order_total`, `paid_order_count`, `customer_revenue`.
- **Scope**: `latest_order_at`, `monthly_revenue`.
- **Filter rule**: `paid_amount` instead of generic `amount` when counting only PAID orders.

A well-crafted derived table reads like a standalone data source: **what entity each row represents**, **what its key is**, and **what each named column means**.

## 22. Practice Exercises

All exercises use `sql194_customers`, `sql194_orders`, and `sql194_order_items` from Section 8 unless stated otherwise. If you dropped the tables, recreate them before running queries.

### Exercise 1 — Identifying a Derived Table and Its Exposed Columns

Given:

```sql
SELECT d.order_id, d.value
FROM (
    SELECT order_id, quantity * unit_price AS value
    FROM sql194_order_items
) AS d;
```

Identify: what is the subquery, what is the table alias, and what is the column alias? Can you change `d.value` to `d.quantity` without modifying the inner `SELECT`? Why?

### Exercise 2 — Naming a Computed Column

Write a derived table returning `item_id`, `order_id`, and `line_total`, where `line_total = quantity * unit_price`. In the outer query, filter `line_total > 100` and sort by `item_id` ascending.

### Exercise 3 — Total Amount per Order

From `sql194_order_items`, build a derived table containing `order_id` and `order_total`. Join it with `sql194_orders` to display `status`. Explain why `SUM(quantity * unit_price)` must be given an alias.

### Exercise 4 — Distinguishing Item Filtering vs. Order-Total Filtering

Order 101 has two line amounts: `200` and `50`. How do the results differ if you:

1. Keep only line items with `line_amount >= 100` and then `SUM`?
2. `SUM` all line items per order first, then keep orders with `order_total >= 100`?

Write both queries and state order 101's total in each case.

### Exercise 5 — Keeping Customers Without Orders

Write a query showing all four customers alongside their order counts. Use a derived table aggregating `COUNT(*)` by `customer_id` from `sql194_orders`, then `LEFT JOIN` in the outer query. Customer 4 should show `0`.

### Exercise 6 — Getting the Latest Order per Customer

Use `ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY ordered_at DESC, order_id DESC)` inside a derived table to retrieve the single latest order for each customer who has orders. Which `order_id`s appear?

### Exercise 7 — Alias Scope

Why is this query invalid?

```sql
SELECT i.quantity
FROM (
    SELECT i.order_id, SUM(i.quantity) AS total_quantity
    FROM sql194_order_items AS i
    GROUP BY i.order_id
) AS d;
```

Write a corrected version if only `order_id` and `total_quantity` are needed.

### Exercise 8 — Positional Column Names

In PostgreSQL, examine:

```sql
SELECT d.first_name, d.second_name
FROM (
    SELECT item_id, order_id
    FROM sql194_order_items
) AS d(first_name, second_name);
```

Which underlying column feeds `d.first_name` and which feeds `d.second_name`? What happens to the meaning if you swap the two aliases in `AS d(...)`?

### Exercise 9 — ORDER BY and LIMIT

Write a PostgreSQL query retrieving the three latest orders by `ordered_at DESC, order_id DESC` inside a derived table, join with customer names, and display them **in strict newest-first order**. Why must you pay attention to `ORDER BY` at both levels when using `LIMIT` inside?

### Exercise 10 — Derived Table or LATERAL?

A derived table in `FROM` tries to reference `c.customer_id` from the immediately preceding `sql194_customers AS c` to fetch the latest order for the current customer. In PostgreSQL, what syntax permits that reference? Name one alternative solution that does not use `LATERAL`.

### Exercise 11 — Cross-Engine SQL Comparison

You have PostgreSQL SQL:

```sql
SELECT d.total
FROM (
    SELECT SUM(quantity * unit_price) AS total
    FROM order_items
) AS d;
```

List the points to watch when porting to Oracle Database and SQL Server: derived table aliases, how to write `ORDER BY` if selecting top N rows inside the subquery, and syntactic differences across engines.

### Answer Hints

**Exercise 1:** `(SELECT order_id, quantity * unit_price AS value FROM sql194_order_items)` is the subquery; `d` is the table alias; `value` is the computed column's alias. `quantity` is not exposed, so `d.quantity` cannot be referenced.

**Exercise 2:**

```sql
SELECT d.item_id, d.order_id, d.line_total
FROM (
    SELECT
        item_id,
        order_id,
        quantity * unit_price AS line_total
    FROM sql194_order_items
) AS d
WHERE d.line_total > 100
ORDER BY d.item_id;
```

Result: `item_id = 1001, 1004, 1005`.

**Exercise 3:**

```sql
SELECT o.order_id, o.status, d.order_total
FROM sql194_orders AS o
JOIN (
    SELECT
        order_id,
        SUM(quantity * unit_price) AS order_total
    FROM sql194_order_items
    GROUP BY order_id
) AS d
  ON d.order_id = o.order_id
ORDER BY o.order_id;
```

The alias `order_total` lets the outer query reference `d.order_total` instead of an engine-generated or invalid expression name.

**Exercise 4:** Filtering items before `SUM` yields **200.00** for order 101; summing first yields **250.00**. The two queries:

```sql
-- Sum line items with line_amount >= 100.
SELECT order_id, SUM(line_amount) AS sum_large_lines
FROM (
    SELECT order_id, quantity * unit_price AS line_amount
    FROM sql194_order_items
) AS d
WHERE line_amount >= 100
GROUP BY order_id;

-- Sum all line items, then filter orders with total >= 100.
SELECT order_id, order_total
FROM (
    SELECT
        order_id,
        SUM(quantity * unit_price) AS order_total
    FROM sql194_order_items
    GROUP BY order_id
) AS d
WHERE order_total >= 100;
```

**Exercise 5:**

```sql
SELECT
    c.customer_id,
    c.customer_name,
    COALESCE(d.order_count, 0) AS order_count
FROM sql194_customers AS c
LEFT JOIN (
    SELECT customer_id, COUNT(*) AS order_count
    FROM sql194_orders
    GROUP BY customer_id
) AS d ON d.customer_id = c.customer_id
ORDER BY c.customer_id;
```

Order counts are **2, 1, 2, 0**.

**Exercise 6:**

```sql
SELECT d.customer_id, d.order_id, d.ordered_at
FROM (
    SELECT
        customer_id,
        order_id,
        ordered_at,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY ordered_at DESC, order_id DESC
        ) AS rn
    FROM sql194_orders
) AS d
WHERE d.rn = 1
ORDER BY d.customer_id;
```

The `order_id`s are **102, 103, 105**.

**Exercise 7:** Alias `i` exists only inside the subquery; the outer query knows only `d`. Correct version:

```sql
SELECT d.order_id, d.total_quantity
FROM (
    SELECT i.order_id, SUM(i.quantity) AS total_quantity
    FROM sql194_order_items AS i
    GROUP BY i.order_id
) AS d;
```

**Exercise 8:** `d.first_name` receives `item_id`, and `d.second_name` receives `order_id`. Swapping the aliases binds the two names to the opposite columns; the SQL still runs, yet the column names now misrepresent their contents.

**Exercise 9:**

```sql
SELECT d.order_id, d.ordered_at, c.customer_name
FROM (
    SELECT order_id, customer_id, ordered_at
    FROM sql194_orders
    ORDER BY ordered_at DESC, order_id DESC
    LIMIT 3
) AS d
JOIN sql194_customers AS c ON c.customer_id = d.customer_id
ORDER BY d.ordered_at DESC, d.order_id DESC;
```

The inner `ORDER BY` picks the right three newest orders before `LIMIT`; the outer `ORDER BY` guarantees final display order.

**Exercise 10:** In PostgreSQL, you can use `LEFT JOIN LATERAL (SELECT ... WHERE o.customer_id = c.customer_id ORDER BY ... LIMIT 1) AS latest ON TRUE`. A non-LATERAL alternative is a derived table using `ROW_NUMBER()` partitioned by `customer_id`, then filtering `rn = 1`.

**Exercise 11:** SQL Server accepts `AS d` for a derived table alias; traditional Oracle syntax uses `) d` rather than `) AS d`. SQL Server typically uses `TOP` or `OFFSET ... FETCH` to select top N ordered rows; modern Oracle uses `FETCH FIRST ... ROWS ONLY`; PostgreSQL uses `LIMIT`. Always verify exact version support.

## 23. Cleaning Up Practice Data

After finishing the exercises, drop these tables only if you are sure **you created them** in a practice database:

```sql
DROP TABLE sql194_order_items;
DROP TABLE sql194_orders;
DROP TABLE sql194_customers;
```

Drop child table `sql194_order_items` before `sql194_orders`, and finally `sql194_customers`, because of the foreign keys between them. Never run `DROP` statements against production tables or shared environments.

## 24. Conclusion

**A derived table in `FROM` is a logical data source produced by a subquery's result.** The outer query interacts strictly with the **columns exposed by the inner query**, accessed through the **table alias** placed after the parentheses. Output column names should be declared explicitly with `AS`, especially for calculations, aggregates, `CASE`, and window functions.

Used well, derived tables cleanly separate **detail filtering → calculation/aggregation → joining → outer filtering → final sorting**. To keep your SQL accurate and maintainable, always verify **name scope**, **row grain**, **filter placement**, **`NULL` behavior under JOINs**, and the **syntax and optimizer behavior of your target DBMS**.
