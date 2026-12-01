# LEFT JOIN, RIGHT JOIN, and Preserving Unmatched Rows

When working with relational databases, we often need to combine data from multiple tables. For example, a sales application has a **customers** table and an **orders** table. If you only want to see orders that have a corresponding customer, `INNER JOIN` is usually enough. But if the question is **"List all customers, including those who have not placed any orders"** or **"Show all orders, including orders not yet linked to a customer"**, a join that only takes matching rows will omit critical information.

That is why SQL provides **`LEFT JOIN`** and **`RIGHT JOIN`** — two forms of **outer join** that preserve rows from one side even when no partner is found on the other side. Columns from the side lacking a partner are filled with `NULL` in the result. These are very common tools in reporting, data reconciliation, finding records with missing relationships, and building lists that must display zero-count items.

This lesson explains the meaning of each join type, how to identify **unmatched** rows, the difference between placing conditions in `ON` vs. `WHERE`, the impact of `NULL`, and how to use outer joins for accurate aggregation. Examples use PostgreSQL; the basic syntax of `LEFT JOIN` and `RIGHT JOIN` is widely supported across relational database systems.

## 1. Why Do We Need to Preserve Unmatched Rows?

Suppose a system has four customers: **An, Binh, Chi, Dung**. Only the first three have orders; Dung has not placed any orders. At the same time, the system has an order awaiting customer identification, so its `customer_id` column is `NULL`.

There are at least three distinct requirements:

1. **List of orders that have customers**: return only matching customer–order pairs.
2. **Complete list of customers**: include **Dung**, even with no orders.
3. **Complete list of orders**: include orders not yet assigned to a customer.

Each question chooses a set of rows that must be **preserved**. You cannot swap join types arbitrarily without changing the result.

| Join | Which rows are kept? | How are unmatched rows represented? |
|---|---|---|
| `INNER JOIN` | Only row pairs satisfying the `ON` condition | Unmatched rows are excluded |
| `LEFT JOIN` | **All rows from the left side** and matching rows from the right side | If unmatched, right-side columns are `NULL` |
| `RIGHT JOIN` | **All rows from the right side** and matching rows from the left side | If unmatched, left-side columns are `NULL` |
| `FULL OUTER JOIN` | Matched rows and unmatched rows on **both sides** | The side missing a partner is `NULL` |

**"Left" and "right" refer to a table's position in the SQL statement**, not table names, parent/child semantics, primary/foreign keys, or UI layout. If you swap the order of two tables, which side is preserved can also change.

## 2. Creating a Sample Dataset with Both Matched and Unmatched Cases

Run the following commands in a **dedicated practice database**. Do not run them on tables containing production data.

```sql
CREATE TABLE customers (
    customer_id INTEGER PRIMARY KEY,
    customer_name VARCHAR(80) NOT NULL,
    city VARCHAR(40)
);

CREATE TABLE orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER REFERENCES customers(customer_id),
    status VARCHAR(20) NOT NULL
        CHECK (status IN ('NEW', 'PAID', 'CANCELLED')),
    order_amount NUMERIC(12, 2) NOT NULL CHECK (order_amount >= 0)
);

INSERT INTO customers (customer_id, customer_name, city)
VALUES
    (1, 'An',   'Ha Noi'),
    (2, 'Binh', 'TP HCM'),
    (3, 'Chi',  'Da Nang'),
    (4, 'Dung', 'Ha Noi');

INSERT INTO orders (order_id, customer_id, status, order_amount)
VALUES
    (101, 1,    'PAID',      120000.00),
    (102, 1,    'NEW',        50000.00),
    (103, 2,    'PAID',      200000.00),
    (104, NULL, 'NEW',        80000.00),
    (105, 3,    'CANCELLED',  90000.00);
```

Design notes:

- `customers.customer_id` is a **primary key** and cannot be `NULL`.
- `orders.order_id` is a **primary key** and cannot be `NULL`.
- `orders.customer_id` is a **nullable foreign key**: if it has a value, it must reference an existing customer; if `NULL`, the order is allowed to be unassigned to a customer in this practice model.
- Because of the foreign key, we cannot arbitrarily insert an order with `customer_id = 999` when customer 999 does not exist. Order 104 uses `NULL` to illustrate an unassigned order while still obeying the constraint.

**The `customers` table:**

| customer_id | customer_name | city |
|---:|---|---|
| 1 | An | Ha Noi |
| 2 | Binh | TP HCM |
| 3 | Chi | Da Nang |
| 4 | Dung | Ha Noi |

**The `orders` table:**

| order_id | customer_id | status | order_amount |
|---:|---:|---|---:|
| 101 | 1 | PAID | 120000.00 |
| 102 | 1 | NEW | 50000.00 |
| 103 | 2 | PAID | 200000.00 |
| 104 | `NULL` | NEW | 80000.00 |
| 105 | 3 | CANCELLED | 90000.00 |

We will use this same dataset throughout. There are **4 customers** and **5 orders**:

- An has two orders: 101, 102.
- Binh has one order: 103.
- Chi has one order: 105.
- Dung **has no orders**.
- Order 104 **has no identified customer ID**.

The key point is that **unmatched rows can occur on both sides**: a customer with no orders and an order with no customer. Because of this, `LEFT JOIN` and `RIGHT JOIN` will clearly demonstrate their differences.

## 3. Baseline Comparison: INNER JOIN Takes Only Matching Pairs

Before using outer joins, look at the inner join:

```sql
SELECT
    c.customer_id,
    c.customer_name,
    o.order_id,
    o.status
FROM customers AS c
INNER JOIN orders AS o
    ON o.customer_id = c.customer_id
ORDER BY c.customer_id, o.order_id;
```

Result:

| customer_id | customer_name | order_id | status |
|---:|---|---:|---|
| 1 | An | 101 | PAID |
| 1 | An | 102 | NEW |
| 2 | Binh | 103 | PAID |
| 3 | Chi | 105 | CANCELLED |

Only **4 rows match successfully**:

- Customer **Dung** does not appear because no order references ID 4.
- Order **104** does not appear because it has no `customer_id` to match the customers table.
- Customer **An** appears twice because An has two valid orders.

Do not equate "post-JOIN row count" with "number of customers". A `JOIN` can produce multiple rows for one customer when the relationship is **one-to-many**.

## 4. LEFT JOIN: Preserving All Rows on the Left Side

### 4.1. Syntax and Meaning

```sql
SELECT ...
FROM left_table AS l
LEFT JOIN right_table AS r
    ON join_condition;
```

`LEFT JOIN` (which can also be written `LEFT OUTER JOIN`) preserves all rows from **`left_table`**:

- If a left row matches **one** right row, the result has one pair.
- If it matches **multiple** right rows, the result has **multiple** rows corresponding to that same left row.
- If it matches **no** right row at all, the result still has **one row**, where columns from the right side are `NULL`.

Conceptual diagram:

```text
customers (left)              orders (right)
1 An   ─────────────────────── 101
    └───────────────────────── 102
2 Binh ─────────────────────── 103
3 Chi  ─────────────────────── 105
4 Dung ──────────────── no matching orders
                             104 (no customer_id)

LEFT JOIN keeps customers 1, 2, 3, 4.
Dung → kept with orders columns = NULL.
Order 104 → not kept because it is on the right side and does not match.
```

### 4.2. Example: Displaying Every Customer and Their Orders

```sql
SELECT
    c.customer_id,
    c.customer_name,
    o.order_id,
    o.status
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
ORDER BY c.customer_id, o.order_id;
```

| customer_id | customer_name | order_id | status |
|---:|---|---:|---|
| 1 | An | 101 | PAID |
| 1 | An | 102 | NEW |
| 2 | Binh | 103 | PAID |
| 3 | Chi | 105 | CANCELLED |
| 4 | Dung | `NULL` | `NULL` |

Compared to `INNER JOIN`, the result adds **one row for Dung**, even though this customer has no orders. In that row, `order_id` and `status` are filled with `NULL` because there is no corresponding row from `orders`.

**Two things to remember:**

1. `LEFT JOIN` **does not mean the result always has the exact same row count as the left table**. An has two orders and therefore appears in two rows. The join only guarantees **not dropping left rows for lacking a partner**, not preventing row multiplication from multiple partners.
2. `LEFT JOIN` **does not preserve all rows on the right side**. Order 104 has no customer, so it does not appear in the query above. If you need to keep all orders, you must choose a different side to preserve.

### 4.3. LEFT JOIN and Table Order

In the expression:

```sql
FROM customers AS c
LEFT JOIN orders AS o ON o.customer_id = c.customer_id
```

`customers` is the left side and is preserved in full. But when reversed to:

```sql
FROM orders AS o
LEFT JOIN customers AS c ON c.customer_id = o.customer_id
```

then **`orders` is now the left side**, so all orders are preserved, including order 104 without a customer. Both SQL queries use the `LEFT JOIN` keyword, yet **they are not equivalent in the set of preserved rows**.

## 5. RIGHT JOIN: Preserving All Rows on the Right Side

### 5.1. Syntax and Meaning

```sql
SELECT ...
FROM left_table AS l
RIGHT JOIN right_table AS r
    ON join_condition;
```

`RIGHT JOIN` (which can also be written `RIGHT OUTER JOIN`) preserves all rows from **`right_table`**. When a right row has no partner, the left-side columns are padded with `NULL`.

Example: "Display **all orders**, with customer info if available":

```sql
SELECT
    o.order_id,
    o.customer_id AS order_customer_id,
    c.customer_name,
    o.status
FROM customers AS c
RIGHT JOIN orders AS o
    ON c.customer_id = o.customer_id
ORDER BY o.order_id;
```

Result:

| order_id | order_customer_id | customer_name | status |
|---:|---:|---|---|
| 101 | 1 | An | PAID |
| 102 | 1 | An | NEW |
| 103 | 2 | Binh | PAID |
| 104 | `NULL` | `NULL` | NEW |
| 105 | 3 | Chi | CANCELLED |

Order **104** still appears because `orders` is **on the right side** and is preserved. In this order's result row, `c.customer_name` is `NULL` because there is no matching customer. Customer **Dung** does not appear because Dung is on the left side and no order references Dung.

Brief comparison:

| SQL query | Preserved side | Notable result |
|---|---|---|
| `customers LEFT JOIN orders` | All customers | Includes Dung; excludes order 104 |
| `customers RIGHT JOIN orders` | All orders | Includes order 104; excludes Dung |
| `orders LEFT JOIN customers` | All orders | Includes order 104; excludes Dung |

### 5.2. Rewriting RIGHT JOIN as LEFT JOIN

For a two-table join, you can **swap both sides** to write a `LEFT JOIN` form that is easier to follow:

```sql
-- Option A: RIGHT JOIN, preserving all orders (right table).
SELECT o.order_id, c.customer_name
FROM customers AS c
RIGHT JOIN orders AS o
    ON c.customer_id = o.customer_id
ORDER BY o.order_id;

-- Option B: Equivalent LEFT JOIN, preserving all orders (left table).
SELECT o.order_id, c.customer_name
FROM orders AS o
LEFT JOIN customers AS c
    ON c.customer_id = o.customer_id
ORDER BY o.order_id;
```

Both return orders 101, 102, 103, 104, 105; order 104's customer is `NULL`. For **a single two-table join** and corresponding join condition, they express the same result relation after aligning the selected column order.

In queries with **multiple joins and complex conditions**, do not swap table order mechanically because join positions, join grouping, and filter clauses can affect semantics. When rewriting, preserve the exact `ON` conditions and filter scope.

Because `LEFT JOIN` reads naturally from left to right for many readers, you can prefer placing the **table that must keep all its rows** right after `FROM` and then using `LEFT JOIN` to attach supplemental info. Still, `RIGHT JOIN` remains useful syntax when the table to preserve is already on the right in a query layout.

## 6. Three States of a Join Pair: Matched, Unmatched, and NULL

Typical join condition:

```sql
ON c.customer_id = o.customer_id
```

For known values, when two IDs are equal the condition is `TRUE`. But with `NULL`, SQL uses **three-valued logic**: `TRUE`, `FALSE`, and `UNKNOWN`.

| Expression | Logical result |
|---|---|
| `1 = 1` | `TRUE` |
| `1 = 2` | `FALSE` |
| `1 = NULL` | `UNKNOWN` |
| `NULL = NULL` | `UNKNOWN` |
| `NULL IS NULL` | `TRUE` |

In a standard `JOIN ... ON`, **only row pairs where the condition is `TRUE` are considered a match**. `FALSE` or `UNKNOWN` does not produce a match. Therefore, order 104 with `customer_id = NULL` does not match any customer under `=`.

### 6.1. NULL from Source Data vs. NULL Added by Outer Join

In these examples, there are two distinct phenomena:

- **`orders.customer_id` of order 104 is inherently `NULL` in the source table**. This is data meaning "no customer identified yet".
- **`orders.order_id` in Dung's result row from `customers LEFT JOIN orders` is `NULL` added by the outer join**. This signals that no matching order record exists.

Distinguishing the origin of `NULL` is crucial when interpreting reports. A missing value in a cell **does not always mean no record exists on the joined side**: the record may exist, while that specific column itself is nullable.

### 6.2. Checking Unmatched Rows Using a Non-Nullable Column

To find customers with no orders, use:

```sql
SELECT
    c.customer_id,
    c.customer_name
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
WHERE o.order_id IS NULL
ORDER BY c.customer_id;
```

Result: **customer 4 — Dung**.

`orders.order_id` is a **`NOT NULL` primary key**, so a real order cannot have `o.order_id = NULL`. In the `LEFT JOIN` result, it is `NULL` only when **no matching order exists**.

For joining from orders to customers, to find orders with no matching customer:

```sql
SELECT o.order_id, o.customer_id, o.status
FROM customers AS c
RIGHT JOIN orders AS o
    ON c.customer_id = o.customer_id
WHERE c.customer_id IS NULL
ORDER BY o.order_id;
-- order_id: 104
```

Here `c.customer_id` is the **non-`NULL` primary key of the customers table**, so being `NULL` in the join result indicates **no matching customer exists**.

Do not replace that check with a column from the other side **that can already be `NULL` even when a row exists**, if the goal is to identify completely unmatched rows.

## 7. Filters in ON vs. WHERE: Why They Differ in Outer Joins

This is a very common source of bugs in queries with `LEFT JOIN` and `RIGHT JOIN`. Joining and filtering operate at **two logical stages**:

- **`ON`:** determines **which row pairs qualify to match**; the outer join still preserves the kept side when no pair matches.
- **`WHERE`:** filters **rows in the post-join result**; a row is kept only when the `WHERE` condition is `TRUE`. Both `FALSE` and `UNKNOWN` are dropped.

### 7.1. Problem: All Customers, Plus Paid Orders If Any

Place the status condition in `ON`:

```sql
SELECT
    c.customer_id,
    c.customer_name,
    o.order_id,
    o.status
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
   AND o.status = 'PAID'
ORDER BY c.customer_id, o.order_id;
```

| customer_id | customer_name | order_id | status |
|---:|---|---:|---|
| 1 | An | 101 | PAID |
| 2 | Binh | 103 | PAID |
| 3 | Chi | `NULL` | `NULL` |
| 4 | Dung | `NULL` | `NULL` |

Here **all four customers are preserved**:

- An has `PAID` order 101; `NEW` order 102 does not qualify for matching.
- Binh has `PAID` order 103.
- Chi has order 105, whose status is `CANCELLED`, so **no `PAID` order satisfies the `ON` condition**; the order columns in the result are `NULL`.
- Dung has no orders at all, so the order columns are also `NULL`.

**Chi still appears** despite having a non-`PAID` order, because customers are the preserved left side. This SQL query satisfies **"all customers, plus paid orders if any"**.

### 7.2. Moving the Status Condition to WHERE

Consider the nearly identical query:

```sql
SELECT
    c.customer_id,
    c.customer_name,
    o.order_id,
    o.status
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
WHERE o.status = 'PAID'
ORDER BY c.customer_id, o.order_id;
```

The result shrinks to only:

| customer_id | customer_name | order_id | status |
|---:|---|---:|---|
| 1 | An | 101 | PAID |
| 2 | Binh | 103 | PAID |

Why did Chi and Dung disappear?

1. The initial `LEFT JOIN` matches **all orders** of each customer and creates a `NULL` row for Dung.
2. `WHERE o.status = 'PAID'` keeps only rows whose status is `PAID`.
3. For Chi's row, `'CANCELLED' = 'PAID'` is `FALSE`.
4. For Dung's padded row, `NULL = 'PAID'` is `UNKNOWN`.
5. `WHERE` drops both `FALSE` and `UNKNOWN`.

With this `WHERE` condition, the "keep all customers" benefit of `LEFT JOIN` has been negated for customers without `PAID` orders. The query behaves essentially like an `INNER JOIN` with a status filter for this requirement.

### 7.3. Does Adding OR IS NULL in WHERE Substitute for Filtering in ON?

Beginners sometimes try:

```sql
SELECT
    c.customer_id,
    c.customer_name,
    o.order_id,
    o.status
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
WHERE o.status = 'PAID'
   OR o.order_id IS NULL
ORDER BY c.customer_id, o.order_id;
```

Result: **An with 101; Binh with 103; Dung with `NULL`**. **Chi is still missing**.

Chi **already had a matched row** with order 105. Thus `LEFT JOIN` did not generate an extra "no order" row for Chi. Then `WHERE` drops the `CANCELLED` row. The `OR o.order_id IS NULL` condition cannot resurrect a dropped row.

This demonstrates that:

```sql
LEFT JOIN ... ON key_equal AND condition_on_right
```

**is not equivalent in general** to:

```sql
LEFT JOIN ... ON key_equal
WHERE condition_on_right OR right_key IS NULL
```

When you want to preserve **all left rows**, keep the right-side partner selection criteria in `ON`, or aggregate/filter the right side first before performing the outer join.

### 7.4. Filters on the Preserved Side

Suppose you only want customers in `Ha Noi`, while still keeping those customers even if they have no orders:

```sql
SELECT
    c.customer_id,
    c.customer_name,
    o.order_id
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
WHERE c.city = 'Ha Noi'
ORDER BY c.customer_id, o.order_id;
```

The result includes **An** with orders 101, 102 and **Dung** with no orders. The condition `WHERE c.city = 'Ha Noi'` selects **which customers we want to keep**; it does not depend on whether right-side records exist.

If you put that same condition in `ON` without a `WHERE` clause, customers **not in Ha Noi** are still kept with `NULL` order columns, because customers are the left side of the `LEFT JOIN`. That answers a different question: "show all customers, only join orders for customers in Ha Noi".

## 8. RIGHT JOIN Also Distinguishes ON from WHERE

The rule is completely symmetric: `RIGHT JOIN` preserves the **right side**, so a `WHERE` condition on a column of the **unpreserved left side** can drop unmatched right rows.

Requirement: **"All orders, with customer name in Ha Noi if applicable."** You can write:

```sql
SELECT
    o.order_id,
    o.status,
    c.customer_name
FROM customers AS c
RIGHT JOIN orders AS o
    ON c.customer_id = o.customer_id
   AND c.city = 'Ha Noi'
ORDER BY o.order_id;
```

Result:

| order_id | status | customer_name |
|---:|---|---|
| 101 | PAID | An |
| 102 | NEW | An |
| 103 | PAID | `NULL` |
| 104 | NEW | `NULL` |
| 105 | CANCELLED | `NULL` |

All orders are preserved:

- Orders 101 and 102 belong to An in Ha Noi, so the customer name appears.
- Order 103 belongs to Binh in TP HCM and order 105 belongs to Chi in Da Nang; they **do not satisfy the city condition in `ON`**, so customer columns are padded with `NULL`.
- Order 104 has no identified customer, so it has no partner.

If you move `c.city = 'Ha Noi'` to `WHERE`, only orders **101 and 102** remain. The other orders are excluded because the city is not Ha Noi or the customer-side value is `NULL`. Hence, **the right table being preserved at the join stage does not mean the final result always retains all those rows after `WHERE`**.

## 9. Finding Records with Missing Relationships: Anti-Join

A common need is finding rows on one side that **have no matching rows on the other side**. This pattern is often called an **anti-join**; it can be expressed using an outer join combined with `IS NULL` or using `NOT EXISTS`.

### 9.1. Finding Customers Who Have Not Placed an Order

```sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
WHERE o.order_id IS NULL
ORDER BY c.customer_id;
-- Dung (customer_id = 4)
```

We check `o.order_id IS NULL` because `order_id` is the `NOT NULL` primary key of the **right-side partner table**. This is a reliable signal that no order row **exists in the join result**.

Another approach, often clearer at expressing "does not exist" intent:

```sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
)
ORDER BY c.customer_id;
-- Dung
```

`NOT EXISTS` simply checks whether a corresponding row exists, without creating multiplied rows when a customer has many orders. It is especially useful in relationship-check queries and with data containing nullable foreign keys.

### 9.2. Finding Customers Without a PAID Order

Customer **Chi** has an order, but no `PAID` order; **Dung** has no orders at all. To retrieve **both**, the condition defining qualifying orders must go in `ON`:

```sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
   AND o.status = 'PAID'
WHERE o.order_id IS NULL
ORDER BY c.customer_id;
-- Chi, Dung
```

Note the difference between:

- **No orders at all** → only **Dung**.
- **No paid orders** → **Chi and Dung**.

These are two different business meanings. `LEFT JOIN` expresses both by changing the **join condition**.

### 9.3. Finding Orders Without a Matching Customer

To find orders missing a customer, use `RIGHT JOIN` or rewrite as `LEFT JOIN`:

```sql
-- RIGHT JOIN: preserve all orders on the right side.
SELECT o.order_id, o.customer_id
FROM customers AS c
RIGHT JOIN orders AS o
    ON c.customer_id = o.customer_id
WHERE c.customer_id IS NULL
ORDER BY o.order_id;
-- 104

-- Equivalent formulation using LEFT JOIN:
SELECT o.order_id, o.customer_id
FROM orders AS o
LEFT JOIN customers AS c
    ON c.customer_id = o.customer_id
WHERE c.customer_id IS NULL
ORDER BY o.order_id;
-- 104
```

In this dataset, order 104 has `orders.customer_id = NULL`. In an ingestion system without an enforced foreign key, a **non-existent** customer ID can also cause an "unmatched" row. When a valid foreign key exists as in our example, a **non-`NULL` non-existent** customer ID is normally rejected by the DBMS at write time.

### 9.4. Beware of NOT IN When the Subquery Contains NULL

A query that looks like an anti-join:

```sql
SELECT customer_id, customer_name
FROM customers
WHERE customer_id NOT IN (
    SELECT customer_id
    FROM orders
);
```

However, the subquery contains a `customer_id = NULL` from order 104. The `NOT IN` expression can evaluate to `UNKNOWN` for customers who do not match any known ID, causing customer **Dung not to be selected**.

For "no related record exists" requirements, `NOT EXISTS` makes intent clear and avoids this `NULL` trap. If using `NOT IN`, you must thoroughly account for `NULL` values on both sides and the subquery's filter conditions.

## 10. Aggregating Across LEFT JOIN: COUNT(*), COUNT(column), and SUM

When keeping all customers and counting their orders, `LEFT JOIN` fits well. However, choose aggregate functions based on **what each result row represents**.

### 10.1. COUNT(*) Can Count Customers Without Orders as 1

```sql
SELECT
    c.customer_id,
    c.customer_name,
    COUNT(*) AS joined_rows,
    COUNT(o.order_id) AS order_count
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
GROUP BY c.customer_id, c.customer_name
ORDER BY c.customer_id;
```

| customer_id | customer_name | joined_rows | order_count |
|---:|---|---:|---:|
| 1 | An | 2 | 2 |
| 2 | Binh | 1 | 1 |
| 3 | Chi | 1 | 1 |
| 4 | Dung | 1 | 0 |

`COUNT(*)` counts all rows **after the outer join**. Dung still has one padded row with `NULL` order columns, so `COUNT(*) = 1`.

`COUNT(o.order_id)` counts only **non-`NULL`** `o.order_id` values, so it returns **0** for Dung. Because `orders.order_id` is a `NOT NULL` primary key, it accurately reflects the number of joined orders in this example.

When you want **one row per customer with an accurate order count, including 0**, the query can be written concisely:

```sql
SELECT
    c.customer_id,
    c.customer_name,
    COUNT(o.order_id) AS order_count
FROM customers AS c
LEFT JOIN orders AS o ON o.customer_id = c.customer_id
GROUP BY c.customer_id, c.customer_name
ORDER BY c.customer_id;
```

### 10.2. SUM Over Outer Join and COALESCE

To get the total order value for each customer:

```sql
SELECT
    c.customer_id,
    c.customer_name,
    COALESCE(SUM(o.order_amount), 0) AS total_order_amount
FROM customers AS c
LEFT JOIN orders AS o ON o.customer_id = c.customer_id
GROUP BY c.customer_id, c.customer_name
ORDER BY c.customer_id;
```

| customer_id | customer_name | total_order_amount |
|---:|---|---:|
| 1 | An | 170000.00 |
| 2 | Binh | 200000.00 |
| 3 | Chi | 90000.00 |
| 4 | Dung | 0 |

Explanation:

- An: 120,000 + 50,000 = **170,000**.
- Binh: **200,000**.
- Chi: **90,000**.
- Dung: no matching orders, so `SUM(o.order_amount)` returns `NULL`; `COALESCE(..., 0)` displays 0.

The total in this customer report is **460,000**, not the 540,000 total of the entire `orders` table, because order 104 is not linked to any customer and thus **does not appear in `customers LEFT JOIN orders`**. If the business needs to reconcile **every order**, unassigned orders must be accounted for rather than relying solely on the customer list.

Note: the query above sums **all statuses**, including `NEW` and `CANCELLED`. If the requirement is the total amount of **`PAID`** orders, the status condition must be applied at the right scope:

```sql
SELECT
    c.customer_id,
    c.customer_name,
    COALESCE(SUM(o.order_amount), 0) AS paid_amount
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
   AND o.status = 'PAID'
GROUP BY c.customer_id, c.customer_name
ORDER BY c.customer_id;
```

Result: **An 120,000; Binh 200,000; Chi 0; Dung 0**. The condition `o.status = 'PAID'` sits in `ON` so all customers are still kept.

### 10.3. JOIN Can Multiply Rows

In the sample dataset, An has two orders, so `LEFT JOIN` produces two rows for An. If you later join an `order_items` table that has multiple products per order, the result can expand to **one row per product line**, no longer one row per order.

At that point:

- `COUNT(o.order_id)` can **double-count** each order by its number of product lines.
- `SUM(o.order_amount)` can **repeatedly sum** the entire order amount by the number of lines.
- `COUNT(DISTINCT o.order_id)` can handle the need to **count unique orders**.
- To sum order amounts accurately, you should generally **aggregate one-to-many branches to the right level of detail** before joining, or sum only over a set with one row per order.

**Do not use `SUM(DISTINCT order_amount)` to patch over every monetary inflation bug.** Two different orders can have the same total amount; `SUM(DISTINCT ...)` will drop a repeated amount even though those are two valid orders.

## 11. FULL OUTER JOIN: Reconciling Unmatched Rows on Both Sides

Although the focus is `LEFT JOIN` and `RIGHT JOIN`, `FULL OUTER JOIN` helps complete the picture:

```sql
SELECT
    c.customer_id,
    c.customer_name,
    o.order_id,
    o.status
FROM customers AS c
FULL OUTER JOIN orders AS o
    ON c.customer_id = o.customer_id
ORDER BY c.customer_id NULLS LAST, o.order_id;
```

Result in PostgreSQL:

| customer_id | customer_name | order_id | status |
|---:|---|---:|---|
| 1 | An | 101 | PAID |
| 1 | An | 102 | NEW |
| 2 | Binh | 103 | PAID |
| 3 | Chi | 105 | CANCELLED |
| 4 | Dung | `NULL` | `NULL` |
| `NULL` | `NULL` | 104 | NEW |

There are **6 rows**:

- **4** matched customer–order pairs.
- **1** customer without orders (Dung).
- **1** order without a customer (104).

`FULL OUTER JOIN` keeps both **unmatched left rows** and **unmatched right rows**. It is useful when reconciling two datasets — such as voucher lists in system A and system B — to see items only in A, only in B, or in both.

A standalone `LEFT JOIN` preserves only the **left side**; a standalone `RIGHT JOIN` preserves only the **right side**. `FULL OUTER JOIN` preserves **both**.

Not every DBMS supports `FULL OUTER JOIN` directly. PostgreSQL and SQL Server support it; MySQL typically requires emulation using joins and `UNION ALL` with conditions excluding already-matched rows. When emulating, handle **valid duplicate rows** and unmatched conditions carefully; do not assume a plain `UNION` is equivalent across all data scenarios.

## 12. Do LEFT JOIN and RIGHT JOIN "Preserve" Data Order?

No. The word **"preserve" (or "keep")** in outer joins means **not dropping rows of the preserved side for lacking a partner**, not preserving **physical order** in the table.

For example:

```sql
SELECT c.customer_name, o.order_id
FROM customers AS c
LEFT JOIN orders AS o ON o.customer_id = c.customer_id;
```

Without `ORDER BY`, SQL **does not guarantee the order in which rows are returned**, even if small test datasets appear close to insertion order.

If you need sorting by customer and order:

```sql
SELECT c.customer_id, c.customer_name, o.order_id
FROM customers AS c
LEFT JOIN orders AS o ON o.customer_id = c.customer_id
ORDER BY c.customer_id, o.order_id;
```

If you want newer orders first while still keeping customers without orders, use explicit sort criteria and check how your DBMS handles `NULL`. PostgreSQL supports `NULLS FIRST`/`NULLS LAST`. `ORDER BY` only sorts the result; **it does not change which side the join preserves**.

## 13. When to Use LEFT JOIN, RIGHT JOIN, INNER JOIN, or NOT EXISTS?

Before writing a query, decide **which entity must appear even when no related data exists**.

| Business requirement | Appropriate pattern | Reason |
|---|---|---|
| Only linked customer–order pairs | `INNER JOIN` | No need for rows missing a partner |
| **All customers**, showing orders if any | `customers LEFT JOIN orders` | Keeps every customer, including Dung |
| **All orders**, showing customer if any | `customers RIGHT JOIN orders` or `orders LEFT JOIN customers` | Keeps every order, including 104 |
| Customers **with no orders** | `LEFT JOIN ... WHERE o.order_id IS NULL` or `NOT EXISTS` | Checks non-existence of relationship |
| Customers **with no PAID orders** | `LEFT JOIN` filtering `PAID` in `ON` then `WHERE o.order_id IS NULL` | Distinguishes no PAID order from no orders at all |
| Every customer and order count, including 0 | `LEFT JOIN` + `COUNT(o.order_id)` + `GROUP BY` | Avoids `COUNT(*) = 1` for customers with no orders |
| Every customer and total PAID amount, including 0 | `LEFT JOIN` with `status = 'PAID'` in `ON`, then `COALESCE(SUM(...), 0)` | Preserves customers without PAID orders |
| Reconcile items unique to each side | `FULL OUTER JOIN` if DBMS supports it | Preserves unmatched rows on both sides |

A helpful habit is stating the requirement as a sentence:

> "Which table's rows must I **keep in full**? If there is no partner, do I want to display a row with `NULL`, or drop that row?"

Once you answer that, you can determine the table order and `JOIN` type before tuning filter conditions.

## 14. Portability Notes Across Database Management Systems

Basic outer join syntax is widely supported:

```sql
-- Clear standard form:
SELECT ...
FROM a
LEFT OUTER JOIN b ON a.id = b.a_id;

SELECT ...
FROM a
RIGHT OUTER JOIN b ON a.id = b.a_id;
```

**`OUTER` is an optional keyword** in systems supporting this syntax: `LEFT JOIN` and `LEFT OUTER JOIN` express the exact same join type; likewise for `RIGHT JOIN`.

| DBMS | LEFT JOIN | RIGHT JOIN | FULL OUTER JOIN | Notes |
|---|---|---|---|---|
| PostgreSQL | Yes | Yes | Yes | Supports `NULLS FIRST/LAST` when sorting |
| MySQL | Yes | Yes | No common direct `FULL OUTER JOIN` syntax | Can rewrite `RIGHT JOIN` as `LEFT JOIN` |
| SQL Server | Yes | Yes | Yes | Pagination and result-handling syntax differs from PostgreSQL |
| Oracle Database | Yes | Yes | Yes | Watch out for differences with empty strings and `NULL` |
| Modern SQLite | Yes | Yes since version 3.39.0 | Yes since version 3.39.0 | Older SQLite versions do not support the latter two |

If you must support **multiple DBMSs or older versions**, writing queries with `LEFT JOIN` and placing the table to preserve on the left reduces reliance on `RIGHT JOIN`. However, that does not mean you can swap `RIGHT JOIN` for `LEFT JOIN` without **properly reversing both sides**.

Syntactically, you may encounter:

```sql
FROM customers c
LEFT JOIN orders o
    ON c.customer_id = o.customer_id
```

or:

```sql
FROM customers c
LEFT JOIN orders o
    USING (customer_id)
```

`USING (customer_id)` is convenient when both sides share **the exact same key column name** and the DBMS supports it, though it has its own rules for which key columns appear in the output, especially under `SELECT *`. For learners, `ON c.customer_id = o.customer_id` usually makes the join condition more transparent. Avoid `NATURAL JOIN` unless you intentionally want automatic joining on every identically named column: adding a column with a matching name to the schema can alter join relationships unintentionally.

## 15. Common Mistakes

### Mistake 1 — Thinking LEFT JOIN Always Produces One Row per Left Row

If a customer has three orders, one customer row can expand into **three result rows**. `LEFT JOIN` preserves all customers, but does not automatically eliminate valid partners.

### Mistake 2 — Changing LEFT to RIGHT Without Noticing Table Position

`customers LEFT JOIN orders` keeps customers. `customers RIGHT JOIN orders` keeps orders. Changing the keyword does not merely flip display order; **the preserved row set changes**.

### Mistake 3 — Putting Right-Side Filters in WHERE and Losing Left Rows

`WHERE o.status = 'PAID'` eliminates rows with `o.status = NULL` created by the outer join, causing customers without PAID orders to disappear. If the requirement is to keep all customers, place order selection criteria in `ON`.

### Mistake 4 — Adding OR o.order_id IS NULL and Assuming All Customers Are Restored

Customer Chi has a `CANCELLED` order, so the base join already matched; no extra `NULL` order row was generated for Chi. `WHERE o.status = 'PAID' OR o.order_id IS NULL` still drops Chi. Filtering in `ON` preserves the intended "all customers, PAID orders if any" semantics.

### Mistake 5 — Checking a Nullable Column to Conclude No Partner Exists

A column like `o.note` or `o.rating` can be `NULL` in a **real order**. `WHERE o.note IS NULL` is not synonymous with "customer has no orders". Check a right-side column that is **guaranteed non-`NULL` when a record exists**, usually the primary key `o.order_id`.

### Mistake 6 — Using COUNT(*) to Count Orders on a LEFT JOIN

Customer Dung without orders is still represented by **one outer-join row**, so `COUNT(*) = 1`. To count orders, use `COUNT(o.order_id)` on the non-`NULL` order key.

### Mistake 7 — Ignoring NULL When Using = or NOT IN

`NULL = NULL` does not yield `TRUE` in ordinary join conditions. `NOT IN` with a subquery containing `NULL` can also drop rows you want to find. For non-existence problems, `NOT EXISTS` is usually easier to reason about.

### Mistake 8 — Using DISTINCT to Mask JOIN Row Multiplication

`SELECT DISTINCT` removes duplicate rows across **selected columns**, but does not necessarily fix monetary sums or quantity aggregations. Two valid orders can share the same amount; aggregating at the right grain before joining is usually safer.

### Mistake 9 — Interpreting "Keep All Rows" as Preserving Original Order

Outer joins do not guarantee result order. When stable ordering is required, use `ORDER BY` with unambiguous tie-breaking keys.

### Mistake 10 — Using COALESCE to Mask Missing Data

`COALESCE(SUM(amount), 0)` is useful for showing 0 for a customer without orders, yet **`NULL` and 0 do not always mean the same thing**. In real systems, decide what represents unknown, not applicable, or an actual zero before substituting.

## 16. Practice Exercises

Use the `customers` and `orders` tables from Section 2. Try predicting results **before running the SQL**.

### Exercise 1 — Distinguishing LEFT and RIGHT

Consider:

```sql
-- A
SELECT c.customer_id, o.order_id
FROM customers c
LEFT JOIN orders o ON o.customer_id = c.customer_id
ORDER BY c.customer_id, o.order_id;

-- B
SELECT c.customer_id, o.order_id
FROM customers c
RIGHT JOIN orders o ON o.customer_id = c.customer_id
ORDER BY o.order_id;
```

**Answer:** A has **5 rows**, containing customer Dung with `order_id = NULL` and excluding order 104. B also has **5 rows**, but contains order 104 with `c.customer_id = NULL` and excludes Dung. Having equal row counts in this example **does not mean the contents of the two results are equal**.

### Exercise 2 — Finding Customers Without Orders

Write a `LEFT JOIN` combined with `IS NULL` to find customers who have no orders at all:

```sql
SELECT c.customer_id, c.customer_name
FROM customers c
LEFT JOIN orders o ON o.customer_id = c.customer_id
WHERE o.order_id IS NULL;
```

**Answer:** **Dung**. Rewrite it using `NOT EXISTS` and explain why a subquery containing `NULL` does not cause a trap like `NOT IN`.

### Exercise 3 — Counting Orders, Including 0

Require one row per customer with `order_count`:

```sql
SELECT
    c.customer_id,
    c.customer_name,
    COUNT(o.order_id) AS order_count
FROM customers c
LEFT JOIN orders o ON o.customer_id = c.customer_id
GROUP BY c.customer_id, c.customer_name
ORDER BY c.customer_id;
```

**Answer:** An **2**, Binh **1**, Chi **1**, Dung **0**. If you change `COUNT(o.order_id)` to `COUNT(*)`, how does Dung's result change and why?

### Exercise 4 — All Customers and Count of PAID Orders

Require one row per customer, even with no `PAID` orders. SQL query:

```sql
SELECT
    c.customer_id,
    c.customer_name,
    COUNT(o.order_id) AS paid_orders
FROM customers c
LEFT JOIN orders o
    ON o.customer_id = c.customer_id
   AND o.status = 'PAID'
GROUP BY c.customer_id, c.customer_name
ORDER BY c.customer_id;
```

**Answer:** An **1**, Binh **1**, Chi **0**, Dung **0**. Why does putting `o.status = 'PAID'` in `WHERE` make the last two customers disappear?

### Exercise 5 — Customers Without PAID Orders vs. Customers Without Any Orders

Write two queries to find:

1. Customers with no orders at all.
2. Customers with no `PAID` orders.

**Answer:** Query 1 returns **Dung**; query 2 returns **Chi and Dung**. For query 2, put the status condition in `ON` along with `WHERE o.order_id IS NULL`, or use `NOT EXISTS` with `o.status = 'PAID'`.

### Exercise 6 — All Orders and Customer Info If Available

Write one `RIGHT JOIN` query and one `LEFT JOIN` query with reversed tables to keep **all orders**:

```sql
-- RIGHT JOIN
SELECT o.order_id, c.customer_name
FROM customers c
RIGHT JOIN orders o ON c.customer_id = o.customer_id
ORDER BY o.order_id;

-- Equivalent LEFT JOIN
SELECT o.order_id, c.customer_name
FROM orders o
LEFT JOIN customers c ON c.customer_id = o.customer_id
ORDER BY o.order_id;
```

**Answer:** Both return orders **101–105**; order **104** specifically has `NULL` for customer name.

### Exercise 7 — Interpreting Total Amount Results

Suppose a report from `customers LEFT JOIN orders` shows a total amount of 460,000, while:

```sql
SELECT SUM(order_amount) AS all_order_amount
FROM orders;
```

returns **540,000**. Find the **80,000** difference and explain: order **104** belongs to no customer, so it is omitted from a query starting from customers that only preserves customers; yet it is still in the orders table when summing everything.

### Exercise 8 — Reconciling Both Sides with FULL OUTER JOIN

```sql
SELECT
    c.customer_id,
    c.customer_name,
    o.order_id
FROM customers c
FULL OUTER JOIN orders o
    ON o.customer_id = c.customer_id
ORDER BY c.customer_id NULLS LAST, o.order_id;
```

**Answer:** **6 rows**: four matched rows, one row for Dung without orders, and one row for order 104 without a customer. When learning on a DBMS without direct `FULL OUTER JOIN` support, look up the appropriate emulation pattern for that system rather than copying PostgreSQL syntax verbatim.

## Conclusion

`LEFT JOIN` and `RIGHT JOIN` extend table-joining capabilities when **one side has unmatched rows**:

- **`LEFT JOIN`** keeps every row from the **left table** and pads right-table columns with `NULL` if no partner exists.
- **`RIGHT JOIN`** keeps every row from the **right table** and pads left-table columns with `NULL` if no partner exists.
- A two-table `RIGHT JOIN` can generally be rewritten as a `LEFT JOIN` by **properly swapping the two tables**.
- The **`ON`** clause decides which row pairs match; the **`WHERE`** clause filters the post-join result and can drop rows that the outer join just preserved.
- To find unmatched rows, check a non-`NULL` key column on the partner side with `IS NULL`, or consider `NOT EXISTS`.
- When aggregating, `COUNT(*)` counts post-join result rows, whereas `COUNT(right_primary_key)` counts right-side records that actually exist. Watch out for **row multiplication** under one-to-many relationships.

The most important skill is identifying directly from the business requirement: **"Which table must be kept in full, even when no corresponding data exists?"** Once you know the answer, you can choose the outer join direction, place filter conditions in the right clause, and interpret `NULL` results accurately.
