# Distinguishing ON Conditions from WHERE Conditions in OUTER JOINs

When learning SQL, a `LEFT JOIN` query can look right at a glance yet **drop rows you wanted to keep**, simply because a filter condition was placed in `WHERE` instead of `ON`. For example, you want to summarize **all customers**, including those who do not have any confirmed orders yet. If you write the order status condition in `WHERE`, some customers can disappear completely from the report.

This lesson focuses on the difference between **join conditions (`ON`)** and **post-join filter conditions (`WHERE`)** in **`LEFT OUTER JOIN`, `RIGHT OUTER JOIN`, and `FULL OUTER JOIN`**. The goal is to understand *why the result changes*, know how to place conditions according to business requirements, and avoid common mistakes when aggregating, finding unlinked records, or joining multiple tables.

Main examples use **PostgreSQL** and a self-contained dataset. The logical principles apply broadly across SQL, though `FULL OUTER JOIN` syntax, functions, and optimization strategies can vary across DBMSs.

## 1. Reviewing JOIN Before Comparing ON and WHERE

A `JOIN` combines rows from two data sources based on a linking condition. For instance, a customers table and an orders table relate via `customer_id`:

```sql
SELECT
    c.customer_id,
    c.customer_name,
    o.order_id
FROM customers AS c
JOIN orders AS o
    ON o.customer_id = c.customer_id;
```

In this query:

- `c` is the alias for the customers table.
- `o` is the alias for the orders table.
- `ON o.customer_id = c.customer_id` determines **whether two rows match and pair together**.
- `JOIN` without an explicit type modifier is normally interpreted as `INNER JOIN`.

If a customer has multiple orders, that customer appears **once per matching order**. If a customer has no orders, `INNER JOIN` does not keep that customer.

### 1.1. Three Types of OUTER JOIN

| JOIN type | Side preserved even when no matching row is found | How unmatched rows are represented |
|---|---|---|
| `LEFT [OUTER] JOIN` | **Left** table | Right-side columns are padded with `NULL` |
| `RIGHT [OUTER] JOIN` | **Right** table | Left-side columns are padded with `NULL` |
| `FULL [OUTER] JOIN` | **Both** sides | Columns on the unmatched side are padded with `NULL` |

The `OUTER` keyword can be omitted in the syntax above: `LEFT JOIN` and `LEFT OUTER JOIN` have the exact same meaning.

**A "preserved" side does not guarantee every row survives into the final result**. It means the OUTER JOIN step emits rows for that side **before `WHERE` conditions of the same query are applied**. An unsuitable `WHERE` clause can drop rows that were just preserved.

### 1.2. One JOIN Can Produce Multiple Rows per Entity

If customer A has three orders, `LEFT JOIN` still produces **three rows for A**. Preserving unmatched rows does not guarantee **only one row per customer**. If you need one row per customer, you also need `GROUP BY`, pre-aggregation, or another suitable technique.

## 2. Core Difference: ON Defines Matching; WHERE Filters the Result

Consider this pattern:

```sql
SELECT ...
FROM left_table AS l
LEFT JOIN right_table AS r
    ON l.id = r.left_id
   AND r.status = 'ACTIVE'
WHERE l.is_enabled = TRUE;
```

Logical **execution interpretation**:

1. Find pairs of rows `l` and `r` satisfying the `ON` condition.
2. For each left row with no matching pair, `LEFT JOIN` emits one row **preserving `l`**, padding `r`'s columns with `NULL`.
3. `WHERE` filters **all generated rows**; only rows satisfying the `WHERE` condition are kept.

Diagram:

```text
       Left table (L)                Right table (R)
            |                              |
            +----------- JOIN -------------+
                         |
                   ON condition
                         |
           Matched pairs + unmatched L rows
                         |
                Pad R columns with NULL
                         |
                  WHERE condition
                         |
                      Result
```

This is a **logical processing order model**, not a claim that the physical DBMS always executes each step strictly in this sequence. The optimizer can rearrange physical execution plans as long as result semantics are preserved.

| Question | `ON` | `WHERE` |
|---|---|---|
| Role in OUTER JOIN | Specifies which row pairs count as **matched** | Specifies which **post-JOIN rows** are returned |
| Does `LEFT JOIN` keep the left side when the right fails the condition? | Yes, per LEFT JOIN rules | Possibly **not**, if `WHERE` rejects `NULL` rows |
| Can contain conditions on the left table? | Yes | Yes |
| Can contain conditions on the right table? | Yes | Yes |
| Are the two positions always interchangeable? | **No** | **No** |

With `INNER JOIN`, moving an ordinary condition from `ON` to `WHERE` usually produces an equivalent result set in many cases. With **`OUTER JOIN`**, placement **changes the meaning** because of the unmatched-row preservation step.

## 3. Preparing the PostgreSQL Practice Dataset

Create two tables and insert illustrative data. These statements are for a **practice database**; run table creation and data insertion once to avoid duplicate name or key errors on re-runs.

### 3.1. Customers Table

```sql
CREATE TABLE lesson182_customers (
    customer_id INTEGER PRIMARY KEY,
    customer_name VARCHAR(100) NOT NULL,
    city VARCHAR(80),
    is_active BOOLEAN NOT NULL
);

INSERT INTO lesson182_customers (
    customer_id,
    customer_name,
    city,
    is_active
)
VALUES
    (1, 'An',   'Hà Nội',       TRUE),
    (2, 'Bình', 'Đà Nẵng',      TRUE),
    (3, 'Chi',  'Huế',          FALSE),
    (4, 'Dũng', 'TP. HCM',      TRUE),
    (5, 'Hà',   'Hà Nội',       TRUE),
    (6, 'Lan',  'Cần Thơ',      FALSE);
```

### 3.2. Orders Table

```sql
CREATE TABLE lesson182_orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL
        REFERENCES lesson182_customers(customer_id),
    order_status VARCHAR(20) NOT NULL,
    order_amount NUMERIC(12, 2) NOT NULL,
    order_date DATE NOT NULL
);

INSERT INTO lesson182_orders (
    order_id,
    customer_id,
    order_status,
    order_amount,
    order_date
)
VALUES
    (101, 1, 'CONFIRMED', 120000.00, DATE '2026-11-14'),
    (102, 1, 'CANCELLED',  70000.00, DATE '2026-11-15'),
    (103, 2, 'PENDING',    80000.00, DATE '2026-11-14'),
    (104, 3, 'CONFIRMED', 200000.00, DATE '2026-11-13'),
    (105, 3, 'PENDING',    40000.00, DATE '2026-11-14'),
    (106, 5, 'CONFIRMED', 150000.00, DATE '2026-11-16'),
    (107, 5, 'CONFIRMED', 110000.00, DATE '2026-11-14');
```

The sample tables have **6 customers** and **7 orders**:

| Customer | Customer ID | Orders | Has a `CONFIRMED` order? |
|---|---:|---|---|
| An | 1 | 101 `CONFIRMED`, 102 `CANCELLED` | Yes |
| Bình | 2 | 103 `PENDING` | **No**, even though they have an order |
| Chi | 3 | 104 `CONFIRMED`, 105 `PENDING` | Yes |
| Dũng | 4 | No orders | No |
| Hà | 5 | 106 `CONFIRMED`, 107 `CONFIRMED` | Yes, two orders |
| Lan | 6 | No orders | No |

The critical contrast lies between **Bình** and **Dũng**:

- Bình has an order, yet **has no `CONFIRMED` order**.
- Dũng **has no orders at all**.

These two cases demonstrate why a condition in `ON` differs from one in `WHERE` and why adding `OR order_id IS NULL` does not always fix it.

## 4. LEFT JOIN Without Status Filtering

First, join customers with all orders:

```sql
SELECT
    c.customer_id,
    c.customer_name,
    o.order_id,
    o.order_status
FROM lesson182_customers AS c
LEFT JOIN lesson182_orders AS o
    ON o.customer_id = c.customer_id
ORDER BY c.customer_id, o.order_id;
```

The result has 9 rows:

| customer_id | customer_name | order_id | order_status |
|---:|---|---:|---|
| 1 | An | 101 | CONFIRMED |
| 1 | An | 102 | CANCELLED |
| 2 | Bình | 103 | PENDING |
| 3 | Chi | 104 | CONFIRMED |
| 3 | Chi | 105 | PENDING |
| 4 | Dũng | `NULL` | `NULL` |
| 5 | Hà | 106 | CONFIRMED |
| 5 | Hà | 107 | CONFIRMED |
| 6 | Lan | `NULL` | `NULL` |

Why **9 rows** instead of 6 customers?

- An has 2 orders → 2 rows.
- Bình has 1 order → 1 row.
- Chi has 2 orders → 2 rows.
- Dũng has no orders → 1 preserved row.
- Hà has 2 orders → 2 rows.
- Lan has no orders → 1 preserved row.

Total `2 + 1 + 2 + 1 + 2 + 1 = 9`.

The `NULL`s for Dũng and Lan in the order columns are padded by `LEFT JOIN`; **they do not mean `lesson182_orders` actually contains order rows with `order_id NULL`**.

## 5. Right-Side Condition in ON: Preserving Every Customer

**Requirement:** "List **all customers**, along with their `CONFIRMED` orders if any; customers without `CONFIRMED` orders must still appear."

Put the status condition in **`ON`**:

```sql
SELECT
    c.customer_id,
    c.customer_name,
    o.order_id,
    o.order_status
FROM lesson182_customers AS c
LEFT JOIN lesson182_orders AS o
    ON o.customer_id = c.customer_id
   AND o.order_status = 'CONFIRMED'
ORDER BY c.customer_id, o.order_id;
```

Result:

| customer_id | customer_name | order_id | order_status |
|---:|---|---:|---|
| 1 | An | 101 | CONFIRMED |
| 2 | Bình | `NULL` | `NULL` |
| 3 | Chi | 104 | CONFIRMED |
| 4 | Dũng | `NULL` | `NULL` |
| 5 | Hà | 106 | CONFIRMED |
| 5 | Hà | 107 | CONFIRMED |
| 6 | Lan | `NULL` | `NULL` |

There are **7 rows**. Every customer appears at least once; Hà appears twice because Hà has two matching orders.

Why does Bình still have a row even though `orders` contains Bình's order 103? Because **order 103 does not satisfy the entire `ON` condition**:

```sql
o.customer_id = c.customer_id
AND o.order_status = 'CONFIRMED'
```

There is **no `CONFIRMED` order for Bình**, so under `LEFT JOIN`, Bình becomes a row **with no matching right-side result**. That does not mean Bình has no orders in general.

Similarly, An's `CANCELLED` order and Chi's `PENDING` order are not paired in this output because the `ON` condition selects **which orders qualify to match**, rather than filtering customers.

### 5.1. Right Way to Read It: Filtering the Join Relationship

Read `ON ... AND o.order_status = 'CONFIRMED'` as:

> "For each customer, find orders with the same `customer_id` **and** status `CONFIRMED`. If no such order exists, keep the customer anyway."

Do not read it as "remove from the result every customer who has no `CONFIRMED` order", because that is not how `LEFT JOIN` treats the preserved side.

## 6. Same Condition Placed in WHERE: Customers Can Disappear

Keep the key join, then filter status **after the JOIN**:

```sql
SELECT
    c.customer_id,
    c.customer_name,
    o.order_id,
    o.order_status
FROM lesson182_customers AS c
LEFT JOIN lesson182_orders AS o
    ON o.customer_id = c.customer_id
WHERE o.order_status = 'CONFIRMED'
ORDER BY c.customer_id, o.order_id;
```

Result:

| customer_id | customer_name | order_id | order_status |
|---:|---|---:|---|
| 1 | An | 101 | CONFIRMED |
| 3 | Chi | 104 | CONFIRMED |
| 5 | Hà | 106 | CONFIRMED |
| 5 | Hà | 107 | CONFIRMED |

Only **4 rows** remain, representing **3 customers**.

Group-by-group explanation:

- An's `CANCELLED` order is dropped by `WHERE`; An still has the `CONFIRMED` row.
- Bình's `PENDING` row is dropped; **Bình disappears completely**.
- Chi still has `CONFIRMED` order 104, so Chi still appears.
- Dũng has no orders; `o.order_status` in the preserved row is `NULL`. `NULL = 'CONFIRMED'` evaluates to **UNKNOWN**, so the row is dropped.
- Hà has two `CONFIRMED` rows and keeps both.
- Lan is also dropped because `o.order_status` is `NULL`.

**`LEFT JOIN` still ran properly**, yet `WHERE` removed rows failing the status check from the **final result**. With a condition accepting only non-`NULL` values on the right side, the output row set becomes equivalent to an `INNER JOIN`.

### 6.1. Two Queries Answer Two Different Questions

| Business requirement | Appropriate condition |
|---|---|
| "All customers and their `CONFIRMED` orders, if any" | `LEFT JOIN ... ON ... AND o.order_status = 'CONFIRMED'` |
| "Only customer–order pairs in status `CONFIRMED`" | `LEFT JOIN ... ON ... WHERE o.order_status = 'CONFIRMED'`, or an appropriate `INNER JOIN` |
| "Only customers with at least one `CONFIRMED` order" | `WHERE EXISTS (...)` usually states intent clearly and avoids repeating customers |

The difference between `ON` and `WHERE` is not "which is better" but **which entities you are asking to keep vs. drop**.

## 7. Why Can LEFT JOIN Effectively Turn into INNER JOIN?

A condition is called **null-rejecting** with respect to the right side if it **rejects** rows where all right-side columns are `NULL`.

Example:

```sql
WHERE o.order_status = 'CONFIRMED'
```

For a row where `LEFT JOIN` padded `o` with `NULL`, that condition evaluates to `UNKNOWN`, not `TRUE`. Therefore, left-side customer rows that matched no order **are dropped at `WHERE`**.

Another example:

```sql
WHERE o.order_amount > 100000
```

Without a matching order, `o.order_amount` is `NULL` and the predicate is `UNKNOWN`. The statement keeps only customers who have at least one order line exceeding the threshold.

**Key distinction:** not every `WHERE` after a `LEFT JOIN` automatically turns the query into an `INNER JOIN`. For example:

```sql
WHERE o.order_id IS NULL
```

explicitly **selects** rows with no match on the right side. Or:

```sql
WHERE c.is_active = TRUE
```

filters only an attribute of the **left table**, still preserving active customers with no orders.

The concept of null-rejection explains **when** a `WHERE` condition eliminates unmatched rows.

## 8. NULL and Three-Valued Logic Determine Filtering Results

SQL does not use two-valued TRUE/FALSE logic in all comparison expressions. When data contains `NULL`, the result can be **UNKNOWN**.

| Expression with `o.order_status = NULL` | Logical result |
|---|---|
| `o.order_status = 'CONFIRMED'` | UNKNOWN |
| `o.order_status <> 'CONFIRMED'` | UNKNOWN |
| `o.order_status IS NULL` | TRUE |
| `o.order_status IS NOT NULL` | FALSE |

The `WHERE` clause **keeps only rows where the condition evaluates to TRUE**. Both FALSE and UNKNOWN are discarded.

### 8.1. Pitfall: Using <> to Find "Unconfirmed" and Expecting Customers Without Orders

```sql
SELECT
    c.customer_id,
    c.customer_name,
    o.order_id,
    o.order_status
FROM lesson182_customers AS c
LEFT JOIN lesson182_orders AS o
    ON o.customer_id = c.customer_id
WHERE o.order_status <> 'CONFIRMED'
ORDER BY c.customer_id, o.order_id;
```

This query returns `CANCELLED` and `PENDING` rows; it **omits Dũng and Lan** (who have no orders) because `NULL <> 'CONFIRMED'` is not TRUE.

If you truly want to include customers with no orders, redefine the requirement and write explicit `NULL` handling. Yet adding `OR o.order_id IS NULL` is not always correct for questions about **having no orders of a given status**; the next section explains why.

## 9. The OR ... IS NULL Trap: Cannot Substitute for ON Conditions

Seeing `WHERE o.order_status = 'CONFIRMED'` drop customers without orders, many people try:

```sql
SELECT
    c.customer_id,
    c.customer_name,
    o.order_id,
    o.order_status
FROM lesson182_customers AS c
LEFT JOIN lesson182_orders AS o
    ON o.customer_id = c.customer_id
WHERE o.order_status = 'CONFIRMED'
   OR o.order_id IS NULL
ORDER BY c.customer_id, o.order_id;
```

Result:

| Customer | Order |
|---|---|
| An | 101 `CONFIRMED` |
| Chi | 104 `CONFIRMED` |
| Dũng | `NULL` |
| Hà | 106 and 107 `CONFIRMED` |
| Lan | `NULL` |

**Bình is still missing**, even though the report wanted all customers.

Why? Bình has a **`PENDING` order**, so the key-based `LEFT JOIN` **already found a matching row**. Because an order row matched, the DBMS **did not generate a fallback `o.order_id NULL` row** for Bình. In `WHERE`:

- `o.order_status = 'CONFIRMED'` is FALSE.
- `o.order_id IS NULL` is FALSE.
- FALSE `OR` FALSE is FALSE.

Bình is dropped.

To get "all customers and only `CONFIRMED` orders, if any", construct the right matching relationship directly in `ON`:

```sql
LEFT JOIN lesson182_orders AS o
    ON o.customer_id = c.customer_id
   AND o.order_status = 'CONFIRMED'
```

This is a critical distinction between:

- **Has no orders at all**: Dũng, Lan.
- **Has orders, but none matching the filter**: Bình.

A post-join `WHERE ... OR o.order_id IS NULL` **cannot recreate** a `NULL` row for a customer who has orders that all fail the filter.

## 10. Conditions on the Left Table: ON vs. WHERE Also Differ

So far, the condition has been on the right table `orders`. When the condition belongs to the **left table** `customers`, putting it in `ON` vs. `WHERE` is not arbitrarily interchangeable either.

### 10.1. Filtering Active Customers in WHERE

**Requirement:** "Only active customers; for each person, display their orders if any."

```sql
SELECT
    c.customer_id,
    c.customer_name,
    c.is_active,
    o.order_id
FROM lesson182_customers AS c
LEFT JOIN lesson182_orders AS o
    ON o.customer_id = c.customer_id
WHERE c.is_active = TRUE
ORDER BY c.customer_id, o.order_id;
```

The result contains only **An, Bình, Dũng, Hà**. Chi and Lan are dropped because they are inactive. Dũng still gets a row with `o.order_id NULL`, because `WHERE` filters only on a **column of the preserved side**.

### 10.2. Putting That Same Left-Side Condition in ON

```sql
SELECT
    c.customer_id,
    c.customer_name,
    c.is_active,
    o.order_id
FROM lesson182_customers AS c
LEFT JOIN lesson182_orders AS o
    ON o.customer_id = c.customer_id
   AND c.is_active = TRUE
ORDER BY c.customer_id, o.order_id;
```

Now **all customers still appear**, including Chi and Lan.

Explanation: for Chi, `c.is_active = TRUE` is FALSE, so **no orders count as matching**, even though Chi actually has orders 104 and 105. Because `LEFT JOIN` preserves the left table, the query still returns Chi with `o.order_id NULL`.

Here is the general rule:

- A left-side condition in `ON` controls **which customers are allowed to join to orders**.
- A left-side condition in `WHERE` controls **which customers are allowed to remain in the result**.

If the goal is to return only active customers, use `WHERE c.is_active = TRUE`. If the goal is to keep all customers yet **attach orders only for active customers**, placing it in `ON` can be right.

### 10.3. Combining Both Types of Conditions

**Requirement:** "Active customers, including those without confirmed orders; attach only `CONFIRMED` orders."

```sql
SELECT
    c.customer_id,
    c.customer_name,
    o.order_id,
    o.order_status
FROM lesson182_customers AS c
LEFT JOIN lesson182_orders AS o
    ON o.customer_id = c.customer_id
   AND o.order_status = 'CONFIRMED'
WHERE c.is_active = TRUE
ORDER BY c.customer_id, o.order_id;
```

Now:

- `ON` filters **which orders are joined**.
- `WHERE` filters **which customers are kept in the report**.

The result contains An (order 101), Bình (`NULL`), Dũng (`NULL`), and Hà (orders 106, 107).

## 11. Filtering by Date Alongside Status: Still Follow Preservation Intent

Suppose a report needs **all customers** and their `CONFIRMED` orders placed on **2026-11-14**.

```sql
SELECT
    c.customer_id,
    c.customer_name,
    o.order_id,
    o.order_status,
    o.order_date
FROM lesson182_customers AS c
LEFT JOIN lesson182_orders AS o
    ON o.customer_id = c.customer_id
   AND o.order_status = 'CONFIRMED'
   AND o.order_date = DATE '2026-11-14'
ORDER BY c.customer_id, o.order_id;
```

Result: An has order 101, Hà has order 107, while **Bình, Chi, Dũng, Lan** all appear with `NULL` order columns.

Notably, Chi has a `CONFIRMED` order on **Nov 13**, yet no `CONFIRMED` order on **Nov 14**. Thus in this query, Chi is preserved with `NULL` on the order side. That does not mean Chi has no orders in the database.

If you move the date and status conditions to `WHERE`:

```sql
SELECT
    c.customer_id,
    c.customer_name,
    o.order_id
FROM lesson182_customers AS c
LEFT JOIN lesson182_orders AS o
    ON o.customer_id = c.customer_id
WHERE o.order_status = 'CONFIRMED'
  AND o.order_date = DATE '2026-11-14'
ORDER BY c.customer_id, o.order_id;
```

only **An 101** and **Hà 107** remain. Customers without an order matching both status and date are dropped.

For columns storing both date and time like `TIMESTAMP` or `TIMESTAMPTZ`, filter using half-open intervals `>= start AND < end` and verify the business time zone. Condition placement **still obeys the ON/WHERE rules**:

```sql
-- Hypothetical example assuming orders has a created_at TIMESTAMPTZ column.
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
   AND o.created_at >= TIMESTAMPTZ '2026-11-14 00:00:00+07'
   AND o.created_at <  TIMESTAMPTZ '2026-11-15 00:00:00+07'
```

The snippet above is a **design illustration**, not runnable directly on the lesson's `lesson182_orders` table because the sample table only has `order_date DATE`.

## 12. OUTER JOIN and GROUP BY: Counting Zero-Order Groups Accurately

A common report goal is **one row per customer**, showing confirmed order counts, including 0.

### 12.1. Placing the Condition in ON

```sql
SELECT
    c.customer_id,
    c.customer_name,
    COUNT(o.order_id) AS confirmed_order_count,
    COALESCE(SUM(o.order_amount), 0) AS confirmed_amount
FROM lesson182_customers AS c
LEFT JOIN lesson182_orders AS o
    ON o.customer_id = c.customer_id
   AND o.order_status = 'CONFIRMED'
GROUP BY c.customer_id, c.customer_name
ORDER BY c.customer_id;
```

Result:

| Customer | confirmed_order_count | confirmed_amount |
|---|---:|---:|
| An | 1 | 120,000 |
| Bình | 0 | 0 |
| Chi | 1 | 200,000 |
| Dũng | 0 | 0 |
| Hà | 2 | 260,000 |
| Lan | 0 | 0 |

This form works well when listing all customers with counts and totals for **qualifying orders**.

- `COUNT(o.order_id)` does not count rows without matching orders because `o.order_id IS NULL`.
- `SUM(o.order_amount)` ignores `NULL`. For customers with no matching orders, the group's `SUM` can be `NULL`, so `COALESCE(..., 0)` is used to **display 0 per reporting convention**.
- A customer with multiple `CONFIRMED` orders produces multiple intermediate rows; `GROUP BY` collapses them into one customer row.

### 12.2. Why Is COUNT(*) Not the Order Count?

```sql
SELECT
    c.customer_id,
    COUNT(*) AS joined_row_count,
    COUNT(o.order_id) AS confirmed_order_count
FROM lesson182_customers AS c
LEFT JOIN lesson182_orders AS o
    ON o.customer_id = c.customer_id
   AND o.order_status = 'CONFIRMED'
GROUP BY c.customer_id
ORDER BY c.customer_id;
```

For Bình, Dũng, and Lan:

- `COUNT(*) = 1` because `LEFT JOIN` preserves one row for the unmatched customer.
- `COUNT(o.order_id) = 0` because the right-side order ID is `NULL`.

So if you want to count **non-NULL** child entities, pass that entity's key such as `COUNT(o.order_id)` (provided another JOIN has not multiplied rows). `COUNT(*)` always counts **input rows in the group**, never automatically inferring "order count".

### 12.3. Using Conditional Aggregation Instead of an ON Condition

You can `LEFT JOIN` **all orders** and compute the `CONFIRMED` count separately:

```sql
SELECT
    c.customer_id,
    c.customer_name,
    COUNT(o.order_id) FILTER (
        WHERE o.order_status = 'CONFIRMED'
    ) AS confirmed_order_count,
    COALESCE(
        SUM(o.order_amount) FILTER (
            WHERE o.order_status = 'CONFIRMED'
        ),
        0
    ) AS confirmed_amount
FROM lesson182_customers AS c
LEFT JOIN lesson182_orders AS o
    ON o.customer_id = c.customer_id
GROUP BY c.customer_id, c.customer_name
ORDER BY c.customer_id;
```

This uses PostgreSQL's `FILTER` clause on aggregate functions. **`FILTER` here filters only values fed into each aggregate**, without removing customers from the `GROUP BY` set. Hence groups with count 0 are preserved.

A more portable approach across DBMSs uses `CASE`:

```sql
SELECT
    c.customer_id,
    c.customer_name,
    SUM(
        CASE
            WHEN o.order_status = 'CONFIRMED' THEN 1
            ELSE 0
        END
    ) AS confirmed_order_count
FROM lesson182_customers AS c
LEFT JOIN lesson182_orders AS o
    ON o.customer_id = c.customer_id
GROUP BY c.customer_id, c.customer_name
ORDER BY c.customer_id;
```

On the current dataset joining only customers–orders, this gives exact counts. However, if you later join an `order_items` table, each order could multiply by its number of product lines: `SUM(CASE ... THEN 1 ELSE 0 END)` would **double-count orders**. In that case, re-evaluate grain, use `COUNT(DISTINCT o.order_id)` for unique order counts, or pre-aggregate child tables before joining.

### 12.4. Why Not Filter with WHERE Before Counting?

```sql
SELECT
    c.customer_id,
    c.customer_name,
    COUNT(o.order_id) AS confirmed_order_count
FROM lesson182_customers AS c
LEFT JOIN lesson182_orders AS o
    ON o.customer_id = c.customer_id
WHERE o.order_status = 'CONFIRMED'
GROUP BY c.customer_id, c.customer_name;
```

Bình, Dũng, and Lan **have no group in the result at all**, rather than having a group with count 0. `COALESCE(COUNT(...), 0)` cannot "resurrect" groups already eliminated by `WHERE`.

## 13. Finding Customers Without Orders: Anti-Join

A frequent use of `LEFT JOIN` is finding left-side rows that **have no corresponding right-side record**.

### 13.1. Customers Who Have Never Placed an Order

```sql
SELECT
    c.customer_id,
    c.customer_name
FROM lesson182_customers AS c
LEFT JOIN lesson182_orders AS o
    ON o.customer_id = c.customer_id
WHERE o.order_id IS NULL
ORDER BY c.customer_id;
```

Result: **Dũng** and **Lan**.

Explanation:

1. `LEFT JOIN` attempts to match orders by `customer_id`.
2. Customers with no orders at all get a row with `o.order_id NULL`.
3. `WHERE o.order_id IS NULL` selects those rows.

This is commonly called the **anti-join pattern** with `LEFT JOIN ... IS NULL`.

Use `o.order_id` (**NOT NULL** primary key) as the check column. If you check a right-side column that is legitimately nullable, a genuinely matched row whose field happens to be `NULL` could be misidentified as "no record".

### 13.2. Customers Without a CONFIRMED Order

This is a **different** question from "never placed an order". Bình must be included because Bình only has a `PENDING` order.

```sql
SELECT
    c.customer_id,
    c.customer_name
FROM lesson182_customers AS c
LEFT JOIN lesson182_orders AS o
    ON o.customer_id = c.customer_id
   AND o.order_status = 'CONFIRMED'
WHERE o.order_id IS NULL
ORDER BY c.customer_id;
```

Result: **Bình, Dũng, Lan**.

If you put `o.order_status = 'CONFIRMED'` in `WHERE` alongside `o.order_id IS NULL`, the logic will not express the requirement:

```sql
-- Does not return groups without CONFIRMED orders.
WHERE o.order_status = 'CONFIRMED'
  AND o.order_id IS NULL
```

A row with `o.order_id IS NULL` created by `LEFT JOIN` cannot simultaneously have `o.order_status = 'CONFIRMED'` evaluate to TRUE.

### 13.3. NOT EXISTS Often Expresses Anti-Joins Clearly

The same question "customers without a `CONFIRMED` order" can be written as:

```sql
SELECT
    c.customer_id,
    c.customer_name
FROM lesson182_customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM lesson182_orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.order_status = 'CONFIRMED'
)
ORDER BY c.customer_id;
```

The result is still **Bình, Dũng, Lan**.

`NOT EXISTS` asks directly: "**no record exists satisfying this link and status**". It avoids generating and testing a `NULL` row from `LEFT JOIN` in the outer query, and fits cleanly when only customer columns are needed without order columns.

## 14. When You Only Want Customers Who Have Orders: EXISTS and INNER JOIN

**Requirement:** "List each customer who has at least one `CONFIRMED` order, exactly once."

You can use `EXISTS`:

```sql
SELECT
    c.customer_id,
    c.customer_name
FROM lesson182_customers AS c
WHERE EXISTS (
    SELECT 1
    FROM lesson182_orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.order_status = 'CONFIRMED'
)
ORDER BY c.customer_id;
```

Result: **An, Chi, Hà** — one row each.

If you use `INNER JOIN`:

```sql
SELECT
    c.customer_id,
    c.customer_name
FROM lesson182_customers AS c
INNER JOIN lesson182_orders AS o
    ON o.customer_id = c.customer_id
   AND o.order_status = 'CONFIRMED'
ORDER BY c.customer_id;
```

then **Hà appears twice** because Hà has two `CONFIRMED` orders. To deduplicate, you could use `SELECT DISTINCT c.customer_id, c.customer_name`; however, when the goal is solely checking **whether a qualifying order exists**, `EXISTS` usually states intent more clearly.

### Quick Decision Table

| You want | Usually appropriate construct |
|---|---|
| All customers, with qualifying orders if any | `LEFT JOIN ... ON ... AND o.filter` |
| Only qualifying customer–order pairs | `INNER JOIN ... ON ... AND o.filter` |
| Each customer with at least one qualifying order | `WHERE EXISTS (...)` |
| Customers without any qualifying order | `WHERE NOT EXISTS (...)` or `LEFT JOIN ... ON ... AND o.filter WHERE o.order_id IS NULL` |

## 15. RIGHT OUTER JOIN: The Right Side Is the Preserved Side

`RIGHT JOIN` preserves the **table on the right**. You can understand it by swapping the two tables and using `LEFT JOIN`, though when reading existing queries you must identify which side is preserved.

Suppose the requirement is: "Show **all orders**, attaching customer info **only when the customer is active**."

```sql
SELECT
    o.order_id,
    o.customer_id AS order_customer_id,
    c.customer_name,
    c.is_active
FROM lesson182_customers AS c
RIGHT JOIN lesson182_orders AS o
    ON o.customer_id = c.customer_id
   AND c.is_active = TRUE
ORDER BY o.order_id;
```

The result has **all 7 orders**. **Chi**'s orders 104 and 105 have `NULL` for `c.customer_name` and `c.is_active` in the join output, because Chi fails `c.is_active = TRUE` in `ON`. Yet `o.order_id` still appears because **orders is the table preserved by RIGHT JOIN**.

If you move the condition to `WHERE`:

```sql
SELECT
    o.order_id,
    o.customer_id AS order_customer_id,
    c.customer_name
FROM lesson182_customers AS c
RIGHT JOIN lesson182_orders AS o
    ON o.customer_id = c.customer_id
WHERE c.is_active = TRUE
ORDER BY o.order_id;
```

Orders 104 and 105 **are dropped**, because customer Chi is inactive. In the sample data, only 5 orders belonging to active customers remain.

With `RIGHT JOIN`:

- Conditions in `ON` affect **which left-side rows match**, while still keeping right-side orders.
- Null-rejecting conditions on the left table in `WHERE` can drop preserved right-side rows.

### 15.1. Rewriting with LEFT JOIN for Readability

The `RIGHT JOIN` query above can be rewritten in a form often easier to follow:

```sql
SELECT
    o.order_id,
    o.customer_id AS order_customer_id,
    c.customer_name,
    c.is_active
FROM lesson182_orders AS o
LEFT JOIN lesson182_customers AS c
    ON c.customer_id = o.customer_id
   AND c.is_active = TRUE
ORDER BY o.order_id;
```

Here **orders** sits on the left, making "preserve all orders" immediately intuitive. `RIGHT JOIN` syntax is not wrong, yet you should choose the join direction that highlights the entity the report must preserve.

## 16. FULL OUTER JOIN: ON Conditions Do Not Eliminate Either Side

`FULL OUTER JOIN` keeps **unmatched rows from both sides**. Consequently, the difference between `ON` and `WHERE` has a surprising case: **an `ON` condition prevents a pair from matching, yet each side can still appear separately as an unmatched row**.

Using a small dataset independent of the customers/orders tables:

```sql
WITH a (id, a_label) AS (
    VALUES
        (1, 'A1'),
        (2, 'A2'),
        (3, 'A3')
),
b (id, b_status) AS (
    VALUES
        (2, 'READY'),
        (3, 'PENDING'),
        (4, 'READY')
)
SELECT
    a.id AS a_id,
    a.a_label,
    b.id AS b_id,
    b.b_status
FROM a
FULL OUTER JOIN b
    ON a.id = b.id
ORDER BY COALESCE(a.id, b.id), a.id NULLS LAST;
```

When joining only on `id`, the result is:

| a_id | a_label | b_id | b_status |
|---:|---|---:|---|
| 1 | A1 | `NULL` | `NULL` |
| 2 | A2 | 2 | READY |
| 3 | A3 | 3 | PENDING |
| `NULL` | `NULL` | 4 | READY |

Rows sharing `id` 2 and 3 are paired; `A1` and `B4` appear on their own.

### 16.1. Adding a Right-Side Condition to ON

```sql
WITH a (id, a_label) AS (
    VALUES (1, 'A1'), (2, 'A2'), (3, 'A3')
),
b (id, b_status) AS (
    VALUES (2, 'READY'), (3, 'PENDING'), (4, 'READY')
)
SELECT
    a.id AS a_id,
    a.a_label,
    b.id AS b_id,
    b.b_status
FROM a
FULL OUTER JOIN b
    ON a.id = b.id
   AND b.b_status = 'READY'
ORDER BY COALESCE(a.id, b.id), a.id NULLS LAST;
```

Result:

| a_id | a_label | b_id | b_status |
|---:|---|---:|---|
| 1 | A1 | `NULL` | `NULL` |
| 2 | A2 | 2 | READY |
| 3 | A3 | `NULL` | `NULL` |
| `NULL` | `NULL` | 3 | PENDING |
| `NULL` | `NULL` | 4 | READY |

Key detail: **`A3` and `B3` no longer match each other** because `B3` has status `PENDING`, failing the `ON` condition. Yet `FULL OUTER JOIN` still preserves **both rows**, one on each side, producing **two separate rows carrying id 3 in different columns**.

`ON b.b_status = 'READY'` **does not mean removing `B3` from the FULL JOIN result**. It only states that `B3` does not qualify to **match `A3`**, while `FULL JOIN` still preserves `B3`.

### 16.2. Placing the Status Condition in WHERE

```sql
WITH a (id, a_label) AS (
    VALUES (1, 'A1'), (2, 'A2'), (3, 'A3')
),
b (id, b_status) AS (
    VALUES (2, 'READY'), (3, 'PENDING'), (4, 'READY')
)
SELECT
    a.id AS a_id,
    a.a_label,
    b.id AS b_id,
    b.b_status
FROM a
FULL OUTER JOIN b
    ON a.id = b.id
WHERE b.b_status = 'READY'
ORDER BY COALESCE(a.id, b.id);
```

Only these rows remain:

| a_id | a_label | b_id | b_status |
|---:|---|---:|---|
| 2 | A2 | 2 | READY |
| `NULL` | `NULL` | 4 | READY |

`WHERE` **filtered the entire result set**. Row `A1` lacks `b.b_status`, and row `A3–B3` has `PENDING`, so both are eliminated.

### 16.3. To FULL JOIN Against a Filtered Set B

Sometimes the requirement is: "Keep all rows of A, while considering only B rows in status `READY`; `PENDING` rows of B should not enter the report at all."

In that case, filter B **before it enters the JOIN**, for example via a subquery:

```sql
WITH a (id, a_label) AS (
    VALUES (1, 'A1'), (2, 'A2'), (3, 'A3')
),
b (id, b_status) AS (
    VALUES (2, 'READY'), (3, 'PENDING'), (4, 'READY')
)
SELECT
    a.id AS a_id,
    a.a_label,
    b_ready.id AS b_id,
    b_ready.b_status
FROM a
FULL OUTER JOIN (
    SELECT id, b_status
    FROM b
    WHERE b_status = 'READY'
) AS b_ready
    ON a.id = b_ready.id
ORDER BY COALESCE(a.id, b_ready.id), a.id NULLS LAST;
```

Here `B3` (`PENDING`) **is not in the filtered B source**, so it no longer appears on its own. The result has `A1`, `A2–B2`, `A3`, `B4` — four rows.

**Do not use a FULL JOIN's `ON` condition as a way to completely exclude non-qualifying rows from one side**, because FULL JOIN still preserves unmatched rows on that very side.

## 17. Pre-Filtering a JOIN Source with a CTE or Subquery

When conditions grow complex, pre-filtering the right-side dataset can make intent easier to read:

```sql
WITH confirmed_orders AS (
    SELECT
        order_id,
        customer_id,
        order_amount,
        order_date
    FROM lesson182_orders
    WHERE order_status = 'CONFIRMED'
)
SELECT
    c.customer_id,
    c.customer_name,
    o.order_id,
    o.order_amount
FROM lesson182_customers AS c
LEFT JOIN confirmed_orders AS o
    ON o.customer_id = c.customer_id
ORDER BY c.customer_id, o.order_id;
```

This query yields the exact same desired row set as writing:

```sql
LEFT JOIN lesson182_orders AS o
    ON o.customer_id = c.customer_id
   AND o.order_status = 'CONFIRMED'
```

The advantage of the CTE approach is clearly expressing "**the orders table filtered down to only CONFIRMED orders**" before joining, while making complex preprocessing reusable.

However, **CTEs are not automatically faster**. Depending on the DBMS and version, a CTE may be optimized, inlined, or materialized. Prioritize correctness and readability first, then inspect execution plans when tuning.

### 17.1. When Only One Child Row Is Needed, ON Does Not Limit Row Count

If a customer has two `CONFIRMED` orders, the condition in `ON` still matches **both orders**. It does not automatically pick "the latest order".

For example, requirement: "One row per customer, with confirmed order totals." Aggregate the orders side first:

```sql
WITH confirmed_summary AS (
    SELECT
        customer_id,
        COUNT(*) AS confirmed_count,
        SUM(order_amount) AS confirmed_amount
    FROM lesson182_orders
    WHERE order_status = 'CONFIRMED'
    GROUP BY customer_id
)
SELECT
    c.customer_id,
    c.customer_name,
    COALESCE(s.confirmed_count, 0) AS confirmed_count,
    COALESCE(s.confirmed_amount, 0) AS confirmed_amount
FROM lesson182_customers AS c
LEFT JOIN confirmed_summary AS s
    ON s.customer_id = c.customer_id
ORDER BY c.customer_id;
```

`confirmed_summary` has **at most one row per customer**. Thus, when `LEFT JOIN`ed to `customers`, the result keeps exactly one row per customer.

If you need "the latest order", use `ROW_NUMBER()` or a DBMS-specific top-1-per-group technique, while defining how **timestamp ties** are broken; merely tweaking `ON` cannot pick a single row on its own.

## 18. Three-Table JOINs: Subsequent Steps Can Drop Previously Preserved Rows

In queries with multiple JOINs, condition placement and subsequent JOIN types matter even more.

Suppose you have:

- `customers`: all customers.
- `orders`: orders, optional.
- `order_items`: order items, optional.

To preserve all customers, one option is:

```sql
-- Design example; order_items table has not been created in the sample data.
SELECT
    c.customer_id,
    o.order_id,
    i.item_id
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
LEFT JOIN order_items AS i
    ON i.order_id = o.order_id;
```

Two consecutive `LEFT JOIN`s continue preserving customers without orders and orders without items.

But if you change the last join to `INNER JOIN`:

```sql
SELECT
    c.customer_id,
    o.order_id,
    i.item_id
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
INNER JOIN order_items AS i
    ON i.order_id = o.order_id;
```

then customers without orders have no `o.order_id` to join with items, so they **can vanish** from the result. Even existing orders without items yet get dropped.

**A `LEFT JOIN` at the start of a chain does not guarantee left rows survive to the end of the query.** Check the impact of every subsequent JOIN and `WHERE` clause.

### 18.1. Parenthesizing a Group of Right-Side Tables

If the business rule is "keep all customers, attaching **only orders that already have items** if any", you can join `orders` and `order_items` first and then `LEFT JOIN` that group to customers:

```sql
-- Design example; requires customers, orders, and order_items tables.
SELECT
    c.customer_id,
    o.order_id,
    i.item_id
FROM customers AS c
LEFT JOIN (
    orders AS o
    INNER JOIN order_items AS i
        ON i.order_id = o.order_id
)
    ON o.customer_id = c.customer_id;
```

This places the `INNER JOIN` **inside the right-side source group**, then uses `LEFT JOIN` to preserve customers. Depending on the DBMS and requirements, expressing it with a CTE can be easier to read.

The snippets in this section **illustrate structural semantics** and do not run directly on `lesson182_customers` and `lesson182_orders` because no line-items table exists yet.

## 19. ON, WHERE, and NULL Comparisons in Join Keys

If the linking key can be `NULL`, ordinary comparison:

```sql
ON l.optional_key = r.optional_key
```

does **not** treat `NULL = NULL` as a match. Two `NULL` values in SQL may represent two different unknown pieces of information.

PostgreSQL has a `NULL`-aware comparison operator:

```sql
ON l.optional_key IS NOT DISTINCT FROM r.optional_key
```

This treats two `NULL`s as "not distinct" in the comparison. Yet **it is not automatically right for every relationship join**. Two rows both missing a customer ID do not mean they belong to the same customer; using a null-safe join without checking business rules can create false matches.

### 19.1. Do Not Arbitrarily Use COALESCE to Join Keys

```sql
-- Can falsely match NULL rows with each other or with real key 0.
ON COALESCE(l.customer_id, 0) = COALESCE(r.customer_id, 0)
```

If `0` is a valid key, a `NULL` row can falsely join with key `0`. If both sides are `NULL`, they can also match despite not being the same entity.

When a foreign key represents a real relationship, compare keys per the designed data model and use `LEFT JOIN` to represent missing links. Never replace missing keys with dummy values just to force more matches.

## 20. When Is Moving an ON Condition to WHERE Safe?

With `INNER JOIN`, these two forms usually mean the same thing when pure SQL conditions introduce no special side effects:

```sql
SELECT ...
FROM a
INNER JOIN b
    ON a.id = b.a_id
   AND b.status = 'ACTIVE';
```

```sql
SELECT ...
FROM a
INNER JOIN b
    ON a.id = b.a_id
WHERE b.status = 'ACTIVE';
```

Both return only pairs matching both the key link and status. Because there is no unmatched-row preservation step, moving the condition normally leaves the row set unchanged.

With `LEFT JOIN`, however:

```sql
SELECT ...
FROM a
LEFT JOIN b
    ON a.id = b.a_id
   AND b.status = 'ACTIVE';
```

differs from:

```sql
SELECT ...
FROM a
LEFT JOIN b
    ON a.id = b.a_id
WHERE b.status = 'ACTIVE';
```

In the first form, every row of `a` is preserved. In the second form, rows of `a` without an active `b` disappear.

There are transformations the optimizer **can still perform validly** after analyzing semantics and data constraints, yet query authors should never swap conditions between `ON` and `WHERE` in an OUTER JOIN without proving equivalence for the business requirement.

## 21. Performance and Indexes: Prioritize Correct Semantics First

A common myth: "A condition in `WHERE` is always faster than in `ON`" or vice versa. There is no such universal rule.

DBMS optimizers can:

- Push filters down to table scans when the transformation preserves results.
- Choose `Hash Join`, `Merge Join`, or `Nested Loop` depending on the engine and statistics.
- Use indexes on join keys such as `orders.customer_id`.
- Use composite indexes on `(customer_id, order_status)` or `(order_status, customer_id)` depending on query needs.
- Simplify a `LEFT JOIN` into an `INNER JOIN` plan when `WHERE` guarantees eliminating all unmatched rows.

In PostgreSQL, you can create an illustrative index:

```sql
CREATE INDEX lesson182_orders_customer_status_idx
    ON lesson182_orders (customer_id, order_status);
```

And inspect the plan:

```sql
EXPLAIN
SELECT
    c.customer_id,
    o.order_id
FROM lesson182_customers AS c
LEFT JOIN lesson182_orders AS o
    ON o.customer_id = c.customer_id
   AND o.order_status = 'CONFIRMED';
```

On a tiny sample table of a few rows, the DBMS may choose a table scan over an index; that is normal. **Do not move conditions between `ON` and `WHERE` just to chase speed if moving them changes the result set.** Keep the report semantics right first, then measure on realistic data and inspect execution plans.

### 21.1. Are Conditions Applied Before or After GROUP BY?

`WHERE` filters rows **before groups are formed**. `HAVING` filters **groups after aggregation**. The requirement "list all customers and their confirmed order counts" normally does not want `HAVING` because zero-count groups must be kept.

```sql
SELECT
    c.customer_id,
    COUNT(o.order_id) AS confirmed_order_count
FROM lesson182_customers AS c
LEFT JOIN lesson182_orders AS o
    ON o.customer_id = c.customer_id
   AND o.order_status = 'CONFIRMED'
GROUP BY c.customer_id
HAVING COUNT(o.order_id) > 0;
```

This means "**keep only groups with at least one confirmed order**", so zero-count groups are dropped. It is right when the report wants only customers with orders; wrong when all customers must be preserved.

## 22. Common Mistakes When Using OUTER JOIN

### Mistake 1: Filtering Right-Table Columns in WHERE and Losing Unmatched Customers

```sql
-- Drops customers who only have other-status orders or no orders.
LEFT JOIN lesson182_orders AS o
    ON o.customer_id = c.customer_id
WHERE o.order_status = 'CONFIRMED'
```

If the goal is "all customers, confirmed orders if any":

```sql
LEFT JOIN lesson182_orders AS o
    ON o.customer_id = c.customer_id
   AND o.order_status = 'CONFIRMED'
```

### Mistake 2: Adding OR order_id IS NULL and Assuming All Customers Are Preserved

`WHERE o.order_status = 'CONFIRMED' OR o.order_id IS NULL` still **drops Bình**, because Bình has a `PENDING` order and the key-based `LEFT JOIN` does not emit a `NULL` order row for Bình.

### Mistake 3: Filtering the Left Table in ON While Thinking Left Rows Are Dropped

```sql
LEFT JOIN lesson182_orders AS o
    ON o.customer_id = c.customer_id
   AND c.is_active = TRUE
```

Inactive customers still appear because `LEFT JOIN` preserves the left table, though their orders are not matched. To return **only active customers**, use `WHERE c.is_active = TRUE`.

### Mistake 4: Counting COUNT(*) as the Number of Child Records

A customer without orders still produces one row after `LEFT JOIN`, so `COUNT(*)` equals 1 instead of 0. Use `COUNT(o.order_id)` when counting orders and rows have not been multiplied by another JOIN.

### Mistake 5: Thinking FULL JOIN + ON Filter Drops Non-Qualifying Right Rows

In `FULL OUTER JOIN`, a right-side row failing the `ON` condition is still kept **as an unmatched row**. To remove those rows from the source entirely, filter the right source **before the FULL JOIN** or apply explicit result filtering.

### Mistake 6: Using WHERE o.status <> 'CONFIRMED' to Include Customers Without Orders

With `NULL`, `<>` evaluates to `UNKNOWN`, so unmatched rows are dropped. To find customers **without CONFIRMED orders**, use `NOT EXISTS` or `LEFT JOIN ... ON status='CONFIRMED' WHERE o.order_id IS NULL`.

### Mistake 7: Changing RIGHT JOIN to LEFT JOIN Without Swapping Table Order

`LEFT` and `RIGHT` determine **which side is preserved**. You cannot simply replace the word `RIGHT` with `LEFT` and assume equivalence. To reverse direction equivalently, swap the source positions along with the appropriate linking condition.

### Mistake 8: Chaining INNER JOIN After LEFT JOIN and Losing Data

A subsequent `INNER JOIN` can require non-null links, thereby eliminating `NULL` rows preserved by an earlier join. Inspect the entire JOIN chain, not just the first `LEFT JOIN`.

### Mistake 9: Using a Nullable Right-Table Column to Detect "Unmatched"

`WHERE o.optional_note IS NULL` can match **real orders whose note field is simply blank**. Check the right-side primary key `o.order_id IS NULL` when looking for **no matching row**.

### Mistake 10: Omitting Parentheses When Combining AND and OR

`AND` has higher precedence than `OR`:

```sql
-- Easy to misread:
WHERE c.is_active = TRUE
   OR c.city = 'Hà Nội'
  AND o.order_status = 'CONFIRMED'
```

It is parsed as `c.is_active = TRUE OR (c.city = 'Hà Nội' AND o.order_status = 'CONFIRMED')`, not `(c.is_active = TRUE OR c.city = 'Hà Nội') AND o.order_status = 'CONFIRMED'`.

Use parentheses to express customer filters accurately, then decide whether order conditions belong in `ON` or `WHERE` based on preservation requirements.

## 23. Practice Exercises with Solutions

Exercises 1 through 9 use `lesson182_customers` and `lesson182_orders`. Exercise 10 uses standalone CTEs `a`/`b`.

### Exercise 1. Predict LEFT JOIN Row Count

```sql
SELECT COUNT(*) AS joined_rows
FROM lesson182_customers AS c
LEFT JOIN lesson182_orders AS o
    ON o.customer_id = c.customer_id;
```

**Answer:** **9 rows**. Seven orders match customers, plus two customers without orders (Dũng, Lan) each get one preserved `NULL` row.

### Exercise 2. How Many Customers Differ Between ON and WHERE?

Query A:

```sql
SELECT COUNT(DISTINCT c.customer_id) AS customer_count
FROM lesson182_customers AS c
LEFT JOIN lesson182_orders AS o
    ON o.customer_id = c.customer_id
   AND o.order_status = 'CONFIRMED';
```

Query B:

```sql
SELECT COUNT(DISTINCT c.customer_id) AS customer_count
FROM lesson182_customers AS c
LEFT JOIN lesson182_orders AS o
    ON o.customer_id = c.customer_id
WHERE o.order_status = 'CONFIRMED';
```

**Answer:** A = **6**, B = **3**. A keeps all customers and restricts only qualifying orders; B keeps only customers with a `CONFIRMED` order (An, Chi, Hà).

### Exercise 3. List All Customers and Their CONFIRMED Order Count

**Requirement:** One row per customer, including groups with 0 orders.

```sql
SELECT
    c.customer_id,
    c.customer_name,
    COUNT(o.order_id) AS confirmed_count
FROM lesson182_customers AS c
LEFT JOIN lesson182_orders AS o
    ON o.customer_id = c.customer_id
   AND o.order_status = 'CONFIRMED'
GROUP BY c.customer_id, c.customer_name
ORDER BY c.customer_id;
```

**Answer:** in customer ID order: **1, 0, 1, 0, 2, 0**.

### Exercise 4. Customers Without Any Orders

```sql
SELECT c.customer_id, c.customer_name
FROM lesson182_customers AS c
LEFT JOIN lesson182_orders AS o
    ON o.customer_id = c.customer_id
WHERE o.order_id IS NULL
ORDER BY c.customer_id;
```

**Answer:** **Dũng** and **Lan**.

### Exercise 5. Customers Without Any CONFIRMED Orders

```sql
SELECT c.customer_id, c.customer_name
FROM lesson182_customers AS c
LEFT JOIN lesson182_orders AS o
    ON o.customer_id = c.customer_id
   AND o.order_status = 'CONFIRMED'
WHERE o.order_id IS NULL
ORDER BY c.customer_id;
```

**Answer:** **Bình, Dũng, Lan**. Bình has a `PENDING` order yet no `CONFIRMED` order, so Bình must appear in the result.

### Exercise 6. Only Active Customers, Plus CONFIRMED Orders If Any

```sql
SELECT
    c.customer_id,
    c.customer_name,
    o.order_id
FROM lesson182_customers AS c
LEFT JOIN lesson182_orders AS o
    ON o.customer_id = c.customer_id
   AND o.order_status = 'CONFIRMED'
WHERE c.is_active = TRUE
ORDER BY c.customer_id, o.order_id;
```

**Answer:** An–101, Bình–`NULL`, Dũng–`NULL`, Hà–106 and Hà–107. Chi and Lan are inactive and dropped by `WHERE`.

### Exercise 7. Filter CONFIRMED Orders on Nov 14 While Keeping All Customers

```sql
SELECT
    c.customer_id,
    c.customer_name,
    o.order_id
FROM lesson182_customers AS c
LEFT JOIN lesson182_orders AS o
    ON o.customer_id = c.customer_id
   AND o.order_status = 'CONFIRMED'
   AND o.order_date = DATE '2026-11-14'
ORDER BY c.customer_id, o.order_id;
```

**Answer:** An has order 101, Hà has order 107; Bình, Chi, Dũng, Lan still have rows with `o.order_id NULL`. There are exactly **6 rows**, because each customer has at most one qualifying order on that date in the sample data.

### Exercise 8. Why Doesn't WHERE + OR IS NULL Fix It?

```sql
SELECT
    c.customer_id,
    c.customer_name
FROM lesson182_customers AS c
LEFT JOIN lesson182_orders AS o
    ON o.customer_id = c.customer_id
WHERE o.order_status = 'CONFIRMED'
   OR o.order_id IS NULL;
```

**Answer:** Bình **does not appear**. Bình has order 103, so `LEFT JOIN` does not create a row with `o.order_id NULL`; yet order 103 is not `CONFIRMED`. To keep all customers, move `o.order_status = 'CONFIRMED'` into `ON`.

### Exercise 9. Rewrite RIGHT JOIN Using LEFT JOIN

Original query:

```sql
SELECT
    o.order_id,
    c.customer_name
FROM lesson182_customers AS c
RIGHT JOIN lesson182_orders AS o
    ON c.customer_id = o.customer_id
   AND c.is_active = TRUE
ORDER BY o.order_id;
```

**An equivalent solution:**

```sql
SELECT
    o.order_id,
    c.customer_name
FROM lesson182_orders AS o
LEFT JOIN lesson182_customers AS c
    ON c.customer_id = o.customer_id
   AND c.is_active = TRUE
ORDER BY o.order_id;
```

**Explanation:** Place `orders` on the left of `LEFT JOIN` to preserve all orders; Chi's orders still appear without Chi's name because `is_active = FALSE`.

### Exercise 10. Can FULL OUTER JOIN Produce Two Rows with the Same Key?

Suppose A has `(id=3, 'A3')` and B has `(id=3, status='PENDING')`. Run:

```sql
WITH a (id, label) AS (
    VALUES (3, 'A3')
),
b (id, status) AS (
    VALUES (3, 'PENDING')
)
SELECT
    a.id AS a_id,
    a.label,
    b.id AS b_id,
    b.status
FROM a
FULL JOIN b
    ON a.id = b.id
   AND b.status = 'READY';
```

**Answer:** There are **2 unmatched rows**: one row containing A3 with `NULL` in B's columns, and one row containing B3 `PENDING` with `NULL` in A's columns. Both rows share **id value 3** without joining together because the `ON` condition rejected the match; `FULL JOIN` preserves each side separately.

### Exercise 11. Compare Two Ways to Preserve All Customers

Determine whether the following two queries produce the exact same result for **CONFIRMED order counts per customer**.

**Query A:**

```sql
SELECT
    c.customer_id,
    COUNT(o.order_id) AS confirmed_count
FROM lesson182_customers AS c
LEFT JOIN lesson182_orders AS o
    ON o.customer_id = c.customer_id
   AND o.order_status = 'CONFIRMED'
GROUP BY c.customer_id
ORDER BY c.customer_id;
```

**Query B:**

```sql
SELECT
    c.customer_id,
    COUNT(o.order_id) FILTER (
        WHERE o.order_status = 'CONFIRMED'
    ) AS confirmed_count
FROM lesson182_customers AS c
LEFT JOIN lesson182_orders AS o
    ON o.customer_id = c.customer_id
GROUP BY c.customer_id
ORDER BY c.customer_id;
```

**Answer:** **Yes**, on the current data and order-counting requirement, both queries return `CONFIRMED` order counts of **1, 0, 1, 0, 2, 0**. Query A matches only qualifying orders; Query B matches all orders and then filters the input specifically to `COUNT`. Note that `FILTER` is PostgreSQL syntax and is not supported by every DBMS.

### Exercise 12. Choose Condition Placement by Requirement

Given three requirements:

1. Return only customers in `Hà Nội`, with all their orders if any.
2. Keep **all customers**, matching only `PENDING` orders if any.
3. Return only customers who have at least one `PENDING` order, once per customer.

**Suggested solutions:**

1. `WHERE c.city = 'Hà Nội'` after `LEFT JOIN` because we need to **filter customers**.
2. `LEFT JOIN orders AS o ON o.customer_id = c.customer_id AND o.order_status = 'PENDING'` because we need to **keep all customers**.
3. `WHERE EXISTS (SELECT 1 FROM orders AS o WHERE o.customer_id = c.customer_id AND o.order_status = 'PENDING')` because we only need to check **existence** of a matching-status order and avoid duplicating customers.

In the practice dataset, `Hà Nội` has **An** and **Hà**; customers with `PENDING` orders are **Bình** and **Chi**.

## 24. Quick Reference Table

| Goal | Condition placement or query pattern |
|---|---|
| Keep all left rows; match only qualifying right rows | `LEFT JOIN r ON key_match AND r.filter` |
| Filter **final** rows by a right-side attribute | `WHERE r.filter`, understanding unmatched rows may be dropped |
| Keep only a subset of left rows | `WHERE l.filter` |
| Keep all left rows, yet restrict **matching eligibility** by a left attribute | `ON key_match AND l.filter` |
| Find left rows with no right rows at all | `LEFT JOIN ... ON key_match WHERE r.not_null_id IS NULL` or `NOT EXISTS` |
| Find left rows with no right rows **meeting a condition** | `LEFT JOIN ... ON key_match AND r.filter WHERE r.not_null_id IS NULL` or `NOT EXISTS` |
| Count child records after LEFT JOIN | `COUNT(r.primary_key)` when not multiplied by another JOIN |
| Keep all groups and count qualifying child records | Filter in `ON` then `GROUP BY`, or use aggregate `FILTER`/`CASE` |
| Preserve all right rows | `RIGHT JOIN` or swap source order and use `LEFT JOIN` |
| FULL JOIN while excluding rows from one source upfront | Pre-filter source in a CTE/subquery **before** `FULL JOIN` |
| INNER JOIN with an extra filter | Condition in `ON` or `WHERE` is usually equivalent in row set; not so for OUTER JOIN |

**Final principle:** In an OUTER JOIN, the `ON` condition answers **"do these two rows match each other?"**, while `WHERE` answers **"is this post-join result row kept?"**. When you want to **preserve all entities on the kept side** while pulling only qualifying related records, put the related record's criteria in `ON` or pre-filter the related source before joining. When you want to **exclude entities themselves that fail a condition**, put the corresponding filter in `WHERE` or use `EXISTS`/`NOT EXISTS` to state intent clearly.
