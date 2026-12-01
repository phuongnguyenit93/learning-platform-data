# EXISTS and NOT EXISTS for Existence Checks

In relational databases, many questions do not need to know **how many** related records exist or their **exact values**. You only need to know whether **at least one record satisfies a condition**:

- Has this customer **ever placed an order**?
- Does this customer have **any paid order**?
- Which products have **never appeared** in an order?
- Which customers have orders, yet **have no paid orders**?
- Does an order have **at least two product line items**?

In SQL, the two operators built directly for this need are **`EXISTS`** and **`NOT EXISTS`**. They typically appear with a **subquery**, especially a *correlated subquery* that uses a row value from the outer query. Instead of pulling data out of the subquery to compare values, `EXISTS` checks **whether the subquery returns at least one row**.

This lesson explains their semantics, syntax, business usage, differences from `JOIN`, `IN`, and `NOT IN`, the impact of `NULL`, common pitfalls, and how to reason about performance. The hands-on examples use PostgreSQL with standard SQL syntax common across other relational DBMSs.

## 1. What Do EXISTS and NOT EXISTS Test?

**`EXISTS (subquery)`** evaluates to:

- **`TRUE`** if `subquery` returns **at least one row**.
- **`FALSE`** if `subquery` **returns zero rows**.

**`NOT EXISTS (subquery)`** is the negation:

- **`TRUE`** if `subquery` **returns zero rows**.
- **`FALSE`** if `subquery` returns **at least one row**.

| Number of rows returned by the subquery | `EXISTS (subquery)` | `NOT EXISTS (subquery)` |
|---:|---|---|
| 0 | `FALSE` | `TRUE` |
| 1 | `TRUE` | `FALSE` |
| 2 | `TRUE` | `FALSE` |
| 100 | `TRUE` | `FALSE` |

**Key point:** the values inside a returned subquery row **do not decide the `EXISTS` result**. A row containing `NULL` is still an existing row.

PostgreSQL examples:

```sql
SELECT EXISTS (
    SELECT NULL
) AS has_a_row;
-- TRUE

SELECT EXISTS (
    SELECT 1 WHERE 1 = 0
) AS has_a_matching_row;
-- FALSE

SELECT NOT EXISTS (
    SELECT 1 WHERE 1 = 0
) AS no_matching_row;
-- TRUE
```

In the first query, the subquery returns **one row with value `NULL`**, so `EXISTS` is `TRUE`. In the next two, `1 = 0` causes the subquery to **return zero rows**.

Unlike ordinary value comparisons such as `NULL = 5` (which yields `UNKNOWN`), the result of `EXISTS` and `NOT EXISTS` itself is always **`TRUE` or `FALSE`**, because they test whether any rows exist.

## 2. Basic Syntax and Where to Use It

Two common patterns in `WHERE`:

```sql
SELECT columns_to_display
FROM outer_table AS a
WHERE EXISTS (
    SELECT 1
    FROM related_table AS b
    WHERE b.foreign_key = a.primary_key
);
```

```sql
SELECT columns_to_display
FROM outer_table AS a
WHERE NOT EXISTS (
    SELECT 1
    FROM related_table AS b
    WHERE b.foreign_key = a.primary_key
);
```

Here:

1. The **outer** query selects rows to display, such as customers.
2. The **subquery** searches for rows related to the **current row** in the outer query.
3. The expression `b.foreign_key = a.primary_key` is the **correlation predicate**: it references values from both query levels.
4. `EXISTS` keeps the outer row when at least one matching child row is found.
5. `NOT EXISTS` keeps the outer row when no matching child row is found.

`EXISTS` can also appear in `CASE WHEN`, `UPDATE` or `DELETE` predicates, and other expressions depending on the DBMS. To understand the core mechanics clearly, however, we start with `SELECT ... WHERE`.

### Why Do People Commonly Write SELECT 1?

In subqueries used with `EXISTS`, a widespread convention is:

```sql
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
)
```

The number `1` is not compared against any column; it is **merely a selected expression**. `EXISTS` tests **row presence**, not column values in the `SELECT` list, to determine true or false.

In simple subqueries, `SELECT 1` and `SELECT *` generally produce the **same `EXISTS` result**:

```sql
WHERE EXISTS (
    SELECT *
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
)
```

`SELECT 1` communicates intent more clearly: "I only care whether a row exists." Do not assume `SELECT 1` is required to make the query faster in every DBMS; optimizers typically treat both equivalently. Note also that special subquery forms like set operations may impose their own rules on the `SELECT` list; this lesson uses standard subqueries.

## 3. Creating Consistent Sample Data

We use four tables: **customers**, **orders**, **products**, and **order line items**. Run these statements in a **dedicated practice database**, never against production data.

### 3.1. Table Definitions

```sql
CREATE TABLE customers (
    customer_id INTEGER PRIMARY KEY,
    customer_name VARCHAR(80) NOT NULL,
    city VARCHAR(40)
);

CREATE TABLE orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers(customer_id),
    ordered_on DATE NOT NULL,
    status VARCHAR(20) NOT NULL
        CHECK (status IN ('NEW', 'PAID', 'CANCELLED'))
);

CREATE TABLE products (
    product_id INTEGER PRIMARY KEY,
    product_name VARCHAR(80) NOT NULL
);

CREATE TABLE order_items (
    order_id INTEGER NOT NULL REFERENCES orders(order_id),
    product_id INTEGER NOT NULL REFERENCES products(product_id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    PRIMARY KEY (order_id, product_id)
);
```

Relationships:

```text
customers (1) ───── (N) orders
                           |
                           | (1)
                           |
                           | (N)
                        order_items
                           |
                           | (N)
                           |
                           | (1)
                        products
```

One customer can have many orders; one order can contain many line items; one product can appear in many orders. This lesson assumes each product appears at most once per order, enforced by the composite primary key `(order_id, product_id)`.

### 3.2. Loading Fixed Data

```sql
INSERT INTO customers (customer_id, customer_name, city)
VALUES
    (1, 'An',   'Ha Noi'),
    (2, 'Binh', 'TP HCM'),
    (3, 'Chi',  'Ha Noi'),
    (4, 'Dung', 'Da Nang'),
    (5, 'Em',   'Ha Noi');

INSERT INTO orders (order_id, customer_id, ordered_on, status)
VALUES
    (101, 1, DATE '2025-03-01', 'PAID'),
    (102, 1, DATE '2025-03-02', 'NEW'),
    (103, 2, DATE '2025-03-03', 'PAID'),
    (104, 3, DATE '2025-03-04', 'CANCELLED'),
    (105, 3, DATE '2025-03-05', 'NEW'),
    (106, 5, DATE '2025-03-06', 'PAID');

INSERT INTO products (product_id, product_name)
VALUES
    (10, 'Sach SQL'),
    (20, 'But'),
    (30, 'Chuot'),
    (40, 'So tay');

INSERT INTO order_items (order_id, product_id, quantity)
VALUES
    (101, 10, 1),
    (101, 20, 2),
    (102, 30, 1),
    (103, 10, 2),
    (104, 20, 1),
    (105, 30, 1),
    (106, 10, 1),
    (106, 30, 1);
```

### 3.3. Inspecting the Dataset

**Customers:**

| customer_id | customer_name | city |
|---:|---|---|
| 1 | An | Ha Noi |
| 2 | Binh | TP HCM |
| 3 | Chi | Ha Noi |
| 4 | Dung | Da Nang |
| 5 | Em | Ha Noi |

**Orders:**

| order_id | customer_id | status | ordered_on |
|---:|---:|---|---|
| 101 | 1 | PAID | 2025-03-01 |
| 102 | 1 | NEW | 2025-03-02 |
| 103 | 2 | PAID | 2025-03-03 |
| 104 | 3 | CANCELLED | 2025-03-04 |
| 105 | 3 | NEW | 2025-03-05 |
| 106 | 5 | PAID | 2025-03-06 |

**Products:**

| product_id | product_name | Appears in an order? |
|---:|---|---|
| 10 | Sach SQL | Yes |
| 20 | But | Yes |
| 30 | Chuot | Yes |
| 40 | So tay | No |

There are **5 customers, 6 orders, 4 products, and 8 order items**. Customer Dung **has no orders yet**. Customer Chi has `NEW` and `CANCELLED` orders, but **no `PAID` order**. Product So tay has not appeared in `order_items`. These edge cases let us verify the exact semantics of `EXISTS` and `NOT EXISTS`.

## 4. EXISTS: Finding Rows with at Least One Related Record

### 4.1. Customers Who Have Placed at Least One Order

```sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
)
ORDER BY c.customer_id;
```

Result:

| customer_id | customer_name |
|---:|---|
| 1 | An |
| 2 | Binh |
| 3 | Chi |
| 5 | Em |

How to read this:

1. Examine the outer row for **An** (`customer_id = 1`).
2. The subquery filters `o.customer_id = 1` and finds orders 101 and 102.
3. Because at least one row exists, `EXISTS` is `TRUE`; An is kept.
4. For **Dung** (`customer_id = 4`), no order has `customer_id = 4`.
5. `EXISTS` is `FALSE`; Dung is excluded.

This is the **logical** explanation. The DBMS optimizer does not necessarily execute the subquery once per customer; it may transform it into a *semi-join* or an equivalent plan. What matters is the **semantics of the result**.

### 4.2. Multiple Orders Still Yield One Row per Customer

An has two orders, and Chi also has two orders. Yet the `EXISTS` query above returns **each customer once**, because the outer query scans **one row per customer in `customers`**, and `EXISTS` merely decides whether to keep or drop that row.

Compare with `INNER JOIN`:

```sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
JOIN orders AS o
    ON o.customer_id = c.customer_id
ORDER BY c.customer_id, o.order_id;
```

The result has **6 rows**:

```text
1 An
1 An
2 Binh
3 Chi
3 Chi
5 Em
```

`JOIN` produces **one row per matching pair**, so a customer with two orders appears twice. `EXISTS` does not add order rows to the outer result; it only filters customer rows.

When you only need an existence check, `EXISTS` usually expresses intent better than `JOIN` + `DISTINCT`. When you need to **display each order** alongside the customer, `JOIN` is the right choice.

### 4.3. Adding Conditions Inside the Subquery

Requirement: **customers with at least one paid order**:

```sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'PAID'
)
ORDER BY c.customer_id;
```

Result: **An (1), Binh (2), Em (5)**.

Notice that both the **customer correlation predicate** and the **status filter** sit inside the subquery. `EXISTS` returns `TRUE` when there is **at least one order belonging to that customer** with `status = 'PAID'`. `NEW` or `CANCELLED` orders do not satisfy this condition.

Add a date range if needed:

```sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'PAID'
      AND o.ordered_on >= DATE '2025-03-01'
      AND o.ordered_on < DATE '2025-04-01'
)
ORDER BY c.customer_id;
```

On the sample data, the result remains **An, Binh, Em**. Using a half-open interval (inclusive start date, exclusive first day of next month) keeps the range exact if the column later includes hours, minutes, and seconds.

## 5. NOT EXISTS: Finding Rows Without a Qualifying Partner

`NOT EXISTS` tests that the **subquery returns zero rows**. It is the natural tool for requirements phrased as "never," "has no," or "does not exist."

### 5.1. Customers Who Have Never Placed an Order

```sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
)
ORDER BY c.customer_id;
```

Only **Dung (4)** is returned. The subquery finds no order rows for Dung, so `NOT EXISTS` evaluates to `TRUE`.

For An, finding even a single order is enough to make `EXISTS` true and `NOT EXISTS` false. The query does not need to count all of An's orders to determine that An **does not belong to the no-orders group**.

### 5.2. Customers Without Any PAID Order

```sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'PAID'
)
ORDER BY c.customer_id;
```

Result: **Chi (3) and Dung (4)**.

- **Chi** has placed orders, but neither order has status `PAID`.
- **Dung** has no orders at all, so naturally has no `PAID` order.

This requires careful reasoning: **"has no PAID order" does not mean "has orders, all unpaid."** A customer with zero orders still satisfies the negated existence condition.

### 5.3. Combining EXISTS and NOT EXISTS for a Compound Condition

Requirement: **customers who have at least one order, yet no PAID order**.

```sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o_any
    WHERE o_any.customer_id = c.customer_id
)
AND NOT EXISTS (
    SELECT 1
    FROM orders AS o_paid
    WHERE o_paid.customer_id = c.customer_id
      AND o_paid.status = 'PAID'
)
ORDER BY c.customer_id;
```

Only **Chi (3)** is returned:

| Customer | Has any order? | Has a PAID order? | Selected? |
|---|---|---|---|
| An | Yes | Yes | No |
| Binh | Yes | Yes | No |
| Chi | Yes | No | **Yes** |
| Dung | No | No | No |
| Em | Yes | Yes | No |

The first `EXISTS` filters out Dung for having no orders. The second `NOT EXISTS` filters out An, Binh, and Em for having a paid order. Combining the two conditions expresses the business rule directly.

### 5.4. Negating "Has a PAID Order" Differs from "Has a Non-PAID Order"

Compare:

```sql
-- A: Has at least one NON-PAID order.
SELECT c.customer_id
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status <> 'PAID'
)
ORDER BY c.customer_id;
-- 1, 3
```

```sql
-- B: Has NO PAID orders at all.
SELECT c.customer_id
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'PAID'
)
ORDER BY c.customer_id;
-- 3, 4
```

Customer **An** has both a `NEW` order and a `PAID` order, so An satisfies query A but **not** query B. Customer **Dung** has no orders at all, so Dung fails query A yet **satisfies** query B.

Therefore:

```text
EXISTS (order with status <> PAID)

is NOT equivalent to

NOT EXISTS (order with status = PAID)
```

This is the difference between **"there exists at least one non-matching element"** and **"no matching element exists."** When translating a negative business requirement into SQL, pinpoint exactly which predicate belongs **inside `NOT EXISTS`**.

## 6. EXISTS Across Multi-Table Relationships

The subquery can include `JOIN` and whatever filters are required; `EXISTS` still simply checks whether any row satisfies all conditions.

### 6.1. Customers Who Have Ordered Product Sach SQL

Product `product_id = 10` is **Sach SQL**. To find customers who have placed an order containing this product:

```sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    JOIN order_items AS oi
        ON oi.order_id = o.order_id
    WHERE o.customer_id = c.customer_id
      AND oi.product_id = 10
)
ORDER BY c.customer_id;
```

Result: **An (1), Binh (2), Em (5)**.

Reasoning flow: for each customer, the subquery looks for an **order–order_item pair** belonging to that customer with `product_id = 10`. If at least one pair exists, the customer is selected. The outer row is not multiplied if a customer bought the product across multiple orders.

To restrict to **purchased in a PAID order**, add:

```sql
AND o.status = 'PAID'
```

inside the subquery's `WHERE`. On the current data, the same three customers still qualify because all of their orders containing Sach SQL are `PAID`.

### 6.2. Orders Containing Product Chuot

```sql
SELECT o.order_id, o.customer_id, o.status
FROM orders AS o
WHERE EXISTS (
    SELECT 1
    FROM order_items AS oi
    WHERE oi.order_id = o.order_id
      AND oi.product_id = 30
)
ORDER BY o.order_id;
```

Result: **102, 105, 106**. Each order containing Chuot is returned once, regardless of `quantity` on the order line.

If you want **PAID orders containing Chuot**, add `o.status = 'PAID'` in the outer query or in an appropriate predicate; on the sample data, only order **106** remains.

### 6.3. Products That Have Never Appeared in an Order

This is a **no child record exists** problem, solved with `NOT EXISTS`:

```sql
SELECT p.product_id, p.product_name
FROM products AS p
WHERE NOT EXISTS (
    SELECT 1
    FROM order_items AS oi
    WHERE oi.product_id = p.product_id
)
ORDER BY p.product_id;
```

Result: only **40 — So tay**. Product 40 exists in the product catalog, yet no row in `order_items` references it.

If the requirement is **"products that have never appeared in a paid order,"** the condition must also check order status:

```sql
SELECT p.product_id, p.product_name
FROM products AS p
WHERE NOT EXISTS (
    SELECT 1
    FROM order_items AS oi
    JOIN orders AS o ON o.order_id = oi.order_id
    WHERE oi.product_id = p.product_id
      AND o.status = 'PAID'
)
ORDER BY p.product_id;
-- 40
```

In the current dataset, products 10, 20, and 30 all appear in at least one `PAID` order, so the result is still So tay. On other data, a product appearing only in `NEW` or `CANCELLED` orders would appear in the second query's result, but not in "never appeared in any order."

## 7. Distinguishing EXISTS, IN, and JOIN

All three forms can operate on the same relationship, yet **they do not always return the same row count or express the same semantics**.

### 7.1. EXISTS vs. IN for "Has Placed an Order"

`EXISTS`:

```sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
)
ORDER BY c.customer_id;
```

`IN`:

```sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE c.customer_id IN (
    SELECT o.customer_id
    FROM orders AS o
)
ORDER BY c.customer_id;
```

On this dataset, both return **An, Binh, Chi, Em**. Both answer a question of the form **"does the customer have a key inside the set of customer IDs that have placed orders?"**

Differences in expression:

- `EXISTS` checks **whether a row set satisfies a correlation predicate**, letting you express multi-column conditions, multi-table joins, and inner filters directly.
- `IN` checks **whether a value belongs to a returned set of values**; with a single key like `customer_id`, the syntax is concise.
- `JOIN` **forms row pairs** and can duplicate customers when multiple orders exist.

There is no absolute rule that "`EXISTS` is always faster than `IN`" or vice versa. Optimizers in many DBMSs transform valid forms into similar plans. Pick the form that states the question most clearly, then verify performance on real data when needed.

### 7.2. When Using JOIN, Watch Out for Duplicate Rows

```sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
JOIN orders AS o
    ON o.customer_id = c.customer_id
ORDER BY c.customer_id, o.order_id;
```

This produces **6 rows**, because An and Chi each have two orders. If the application only needs **one row per customer**, you could write `SELECT DISTINCT c.customer_id, c.customer_name`, yet `EXISTS` already expresses the goal without generating order–customer pairs first.

When the requirement changes to **"list each order alongside its customer's name,"** `JOIN` becomes the natural choice because you need columns from **both sides** in every output row.

### 7.3. Conceptual Semi-Join and Anti-Join

In relational algebra and query processing:

- **Semi-join:** retains rows from one side that **have at least one matching partner**, without emitting paired rows as in a regular join. `EXISTS` typically corresponds to this semantics.
- **Anti-join:** retains rows from one side that **have no matching partner**. `NOT EXISTS` typically corresponds to this semantics.

A DBMS may choose physical plan operators named *semi join*, *anti join*, *hash*, or *nested loop*. However, those are **execution plan details**, not a guarantee that the subquery executes row-by-row in lockstep with the mental model.

## 8. Why NOT EXISTS Is Usually Safer Than NOT IN When NULL Is Present

Suppose a temporary set holds **customer IDs to exclude**, including a `NULL` value:

```sql
-- A standalone example value set without creating a new table:
SELECT candidate.customer_id
FROM (VALUES
    (1),
    (CAST(NULL AS INTEGER))
) AS candidate(customer_id);
```

This set contains `1` and `NULL`.

### 8.1. The NOT IN Case

```sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE c.customer_id NOT IN (
    SELECT blocked.customer_id
    FROM (VALUES
        (1),
        (CAST(NULL AS INTEGER))
    ) AS blocked(customer_id)
)
ORDER BY c.customer_id;
```

This query **returns zero rows** in PostgreSQL. Why?

- For customer 1, `1 NOT IN (1, NULL)` is `FALSE` because element 1 matches.
- For customer 2, the comparison logically means `2 <> 1 AND 2 <> NULL`: the first part is `TRUE`, the second is `UNKNOWN`, so the whole expression is `UNKNOWN`.
- `WHERE` keeps only rows where the predicate is `TRUE`, so customers other than 1 are dropped as well.

Key point: when the value set for `NOT IN` contains `NULL`, the negated result can become **`UNKNOWN`** instead of `TRUE`, silently dropping rows the author expected to keep.

### 8.2. The NOT EXISTS Case

```sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM (VALUES
        (1),
        (CAST(NULL AS INTEGER))
    ) AS blocked(customer_id)
    WHERE blocked.customer_id = c.customer_id
)
ORDER BY c.customer_id;
```

Result: **Binh (2), Chi (3), Dung (4), Em (5)**.

Here a row with `blocked.customer_id = NULL` **does not match** any known `c.customer_id` via `=`. `NOT EXISTS` simply asks: **is there any blocked row that actually satisfies the correlation condition?** For customers 2 through 5, the answer is no, so they are kept.

**Note on meaning:** if either the outer or inner key can be `NULL`, define what "match" means in the business domain. `NOT EXISTS` does not treat two `NULL`s as equal by default; if "both missing" should count as a match, use a null-safe comparison supported by your DBMS, such as `IS NOT DISTINCT FROM` in PostgreSQL.

### 8.3. Can You Use NOT IN When NULL Is Controlled?

Yes. If the subquery column is strictly **`NOT NULL`**, and `NULL` handling on the outer value is clearly defined, `NOT IN` can express the intent validly. Another option is explicitly filtering `NULL` out of the subquery:

```sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE c.customer_id NOT IN (
    SELECT blocked.customer_id
    FROM (VALUES
        (1),
        (CAST(NULL AS INTEGER))
    ) AS blocked(customer_id)
    WHERE blocked.customer_id IS NOT NULL
)
ORDER BY c.customer_id;
-- 2, 3, 4, 5
```

With the outer ID being a `NOT NULL` primary key, the result matches "exclude customer 1." Even so, for **"no related row exists under composite conditions,"** `NOT EXISTS` is generally easier to extend and avoids `NULL` pitfalls.

## 9. EXISTS with GROUP BY and HAVING for Threshold Checks

When asking only "is there at least one order?", you do not need `COUNT(*)`. Occasionally, however, a business rule asks whether **a group meets a threshold**, such as "customers with at least two orders."

### 9.1. Customers with at Least Two Orders

```sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
    GROUP BY o.customer_id
    HAVING COUNT(*) >= 2
)
ORDER BY c.customer_id;
```

Result: **An (1) and Chi (3)**. Inside the subquery:

1. `WHERE` keeps orders belonging to the current customer.
2. `GROUP BY o.customer_id` forms that customer's group if at least one order exists.
3. `HAVING COUNT(*) >= 2` retains the group only if there are at least two orders.
4. `EXISTS` evaluates to `TRUE` when the subquery returns that qualifying group.

To require **at least two PAID orders**, add `AND o.status = 'PAID'` to the subquery's `WHERE`; in this dataset **no customer** has two `PAID` orders, so the result is empty.

### 9.2. Pitfall: EXISTS (SELECT COUNT(*)) Does Not Mean COUNT(*) > 0

Look at this query:

```sql
-- Wrong intent if you want customers who have orders:
SELECT c.customer_id
FROM customers AS c
WHERE EXISTS (
    SELECT COUNT(*)
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
)
ORDER BY c.customer_id;
```

This query returns **all 5 customers, including Dung**! In a subquery without `GROUP BY`, `COUNT(*)` aggregates **the entire row set** into **one result row**, even when zero input rows match; in that case, the result row holds the value `0`. `EXISTS` still sees **one row**, so it returns `TRUE`.

Therefore:

```text
EXISTS (SELECT COUNT(*) FROM ...)

does NOT mean

COUNT(*) > 0
```

To check **whether an order exists**, write `EXISTS (SELECT 1 FROM ... WHERE ...)`. To check **a count threshold**, use `GROUP BY ... HAVING COUNT(*) >= n` as shown above, or compare a separate scalar `COUNT` intentionally.

## 10. NOT EXISTS and Universal ("All") Conditions (Double Negation)

Beyond checking "no matching record," `NOT EXISTS` also expresses a harder question: **has a customer purchased every product in a required set?**

Logical phrasing:

> A customer has purchased **every required product** if **there does not exist** a required product that the customer **has never purchased**.

Suppose the required set consists of products **10 (Sach SQL)** and **20 (But)**. Use **two nested `NOT EXISTS` clauses**:

```sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM products AS p
    WHERE p.product_id IN (10, 20)
      AND NOT EXISTS (
          SELECT 1
          FROM orders AS o
          JOIN order_items AS oi
              ON oi.order_id = o.order_id
          WHERE o.customer_id = c.customer_id
            AND oi.product_id = p.product_id
      )
)
ORDER BY c.customer_id;
```

Only **An (1)** is returned:

- An has orders containing both product 10 and product 20. There is no required product that An failed to order.
- Binh and Em have product 10, but never ordered product 20.
- Chi has product 20, but not product 10.
- Dung has no orders.

Reading from the inside out:

1. For a customer `c` and a required product `p`, the inner `NOT EXISTS` asks: "has this customer **not** placed an order containing this product?"
2. The outer `NOT EXISTS` asks: "**is there no** required product missing, correct?"
3. Only customers who **are missing zero required products** are selected.

This pattern is commonly called **relational division** or expressing **"for all"** via negated existence. It works well for questions like: employees holding all mandatory certifications, students completing all required courses, or accounts granted all required permissions.

**Empty required-set edge case:** if the required product set is empty, the outer subquery returns zero rows, so `NOT EXISTS` evaluates to `TRUE` for **every customer** (logically vacuous truth: "no required item is missing"). If the business requires an empty result when no required products exist, add an explicit condition requiring the **required set to be non-empty**.

## 11. EXISTS in CASE and Data-Modification Statements

### 11.1. Showing an Existence Flag While Keeping Every Customer

Sometimes you do not want to filter customers out; instead, you want a column showing whether each customer **has a PAID order**.

```sql
SELECT
    c.customer_id,
    c.customer_name,
    CASE
        WHEN EXISTS (
            SELECT 1
            FROM orders AS o
            WHERE o.customer_id = c.customer_id
              AND o.status = 'PAID'
        ) THEN 'YES'
        ELSE 'NO'
    END AS has_paid_order
FROM customers AS c
ORDER BY c.customer_id;
```

| customer_id | customer_name | has_paid_order |
|---:|---|---|
| 1 | An | YES |
| 2 | Binh | YES |
| 3 | Chi | NO |
| 4 | Dung | NO |
| 5 | Em | YES |

**Difference from `WHERE EXISTS`:** all customers remain in the output; only the `has_paid_order` column changes. The `CASE WHEN EXISTS ... THEN ... ELSE ... END` pattern easily adapts to return `1/0` or localized text labels as needed.

### 11.2. UPDATE/DELETE with an Existence Condition

In many DBMSs, `EXISTS` can appear in the `WHERE` clause of an `UPDATE` or `DELETE`. For instance, a business rule might mark a customer as "has placed an order" if a related order exists.

Because `customers` in this lesson **does not have a flag column**, the snippet below illustrates a **hypothetical** model and is not run directly against the sample table:

```sql
-- Illustrative example assuming customers has a has_order column.
UPDATE customers AS c
SET has_order = TRUE
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
);
```

With `DELETE`, be especially careful: `NOT EXISTS` can target customers with no orders, yet deleting customer records may violate retention policies or discard related audit context. In production systems, always **verify the target row set with a `SELECT` first**, and respect transactions, permissions, backups, and business rules. Never run bulk deletes just to test an idea.

## 12. Correlation Bug: Forgetting to Link the Subquery to the Outer Row

An especially dangerous mistake is writing `EXISTS` while **forgetting the predicate referencing the outer row**.

### 12.1. Uncorrelated Subquery

```sql
-- Wrong intent if you want customers who have a PAID order:
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.status = 'PAID'
)
ORDER BY c.customer_id;
```

The subquery **never mentions `c.customer_id`**. It asks a global question across the entire database: "does any `PAID` order exist anywhere?" Because the sample data contains at least one `PAID` order, the predicate evaluates to `TRUE` for **every customer**, including Chi and Dung.

The unintended result is **all 5 customers**.

### 12.2. Correlated Subquery

Correct version:

```sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'PAID'
)
ORDER BY c.customer_id;
-- An, Binh, Em
```

The condition `o.customer_id = c.customer_id` binds the subquery to the current customer, accurately answering "does **this customer** have a PAID order?"

**Avoid unqualified column names** when both query levels share column names. For example, `WHERE customer_id = customer_id` can resolve both identifiers to the inner scope—comparing a column to itself, which is nearly always true for non-`NULL` values. Always qualify columns with explicit aliases (`o.customer_id = c.customer_id`) to prevent scope confusion.

### 12.3. Uncorrelated NOT EXISTS Is Even More Misleading

```sql
-- Does NOT find customers without a PAID order:
SELECT c.customer_id
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.status = 'PAID'
);
```

Because a `PAID` order exists in the database, `NOT EXISTS` evaluates to `FALSE` for **every customer** → empty result. Conversely, if no `PAID` order existed anywhere in the database, the predicate would be `TRUE` for **all customers**. Both all-or-nothing outcomes are completely wrong for "customers who have no paid order."

## 13. How Does EXISTS Differ from COUNT(*) > 0?

For the requirement **at least one row exists**, both forms can return the same rows when written properly:

```sql
-- Form 1: existence check.
SELECT c.customer_id
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
);
```

```sql
-- Form 2: count then compare.
SELECT c.customer_id
FROM customers AS c
WHERE (
    SELECT COUNT(*)
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
) > 0;
```

On the sample data, both select **1, 2, 3, 5**. Yet they **express different intentions**:

- `EXISTS`: cares only whether **at least one row** satisfies the condition.
- `COUNT(*) > 0`: expresses **computing a total count and comparing against 0**.

In many cases, the DBMS can short-circuit `EXISTS` as soon as it confirms one matching row, whereas counting asks for aggregation. Still, do not claim `EXISTS` is **always** faster: optimizers can rewrite both forms, and speed depends on indexes, data distribution, table size, and predicates.

When you only need a **yes/no** answer, prefer `EXISTS` for clarity. When you need the **actual count** (e.g., displaying "customer has 3 orders"), `COUNT(*)` is the right tool.

### 13.1. Is LIMIT 1 Necessary Inside EXISTS?

Some developers write:

```sql
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
    LIMIT 1
)
```

In PostgreSQL, this is usually **unnecessary** because `EXISTS` already checks only for row existence, and the optimizer knows that semantics. Do not assume adding `LIMIT 1` makes the query faster; it may even make the SQL less portable across dialects.

An `ORDER BY` inside an `EXISTS`-only subquery also **has no effect on the true/false outcome** because row order does not change whether any row exists. Add those clauses only when they are genuinely part of a more complex subquery structure.

## 14. Comparing NOT EXISTS and LEFT JOIN ... IS NULL

To find customers **with no orders**, you can use `LEFT JOIN` and check that the child key is `NULL`:

```sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
WHERE o.order_id IS NULL
ORDER BY c.customer_id;
-- Dung
```

This expresses an **anti-join** equivalent in intent to:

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

When using `LEFT JOIN ... IS NULL`, verify that the **right-side column is guaranteed non-`NULL` on real records**—such as primary key `o.order_id`. If you checked a nullable column like `o.note IS NULL`, a customer who actually has orders with `note = NULL` would be misclassified as having no orders.

### 14.1. Filter Conditions Must Stay in ON

Requirement: **customers with no PAID order**. `LEFT JOIN` form:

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

`o.status = 'PAID'` sits inside **`ON`** so that only `PAID` orders count as matching partners. When a customer has no `PAID` order, `LEFT JOIN` emits a row with `o.order_id = NULL`, and `WHERE` keeps it.

If you move that filter into `WHERE`:

```sql
-- Wrong intent:
SELECT c.customer_id, c.customer_name
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
WHERE o.status = 'PAID'
  AND o.order_id IS NULL;
```

then the two `WHERE` predicates contradict each other for matched rows, and for unmatched rows `o.status = 'PAID'` yields `UNKNOWN`; the result cannot represent customers lacking a `PAID` order.

`NOT EXISTS` is often cleaner here because it encapsulates the entire exclusion condition inside the subquery:

```sql
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'PAID'
)
```

### 14.2. Which Approach Should You Pick?

| Need | Usually clearest approach |
|---|---|
| Only check **whether a relationship exists** | `EXISTS` |
| Only check **that no relationship exists** | `NOT EXISTS` |
| Display columns from **both parent and child tables** | `JOIN` or `LEFT JOIN` |
| Keep **all customers** with order counts (including 0) | `LEFT JOIN` + `GROUP BY` + `COUNT(o.order_id)` |
| Find customers lacking orders meeting multiple conditions | `NOT EXISTS`, or `LEFT JOIN` with all partner conditions inside `ON` |

Choose the style based on **query semantics and readability**, not character count. For existence checks, `EXISTS`/`NOT EXISTS` state the intent directly.

## 15. NULL Issues in Conditions Inside EXISTS

`EXISTS` looks at **whether rows are returned**, while **`WHERE` inside the subquery** still follows SQL's three-valued logic.

Suppose a record has `o.customer_id = NULL`:

```sql
WHERE o.customer_id = c.customer_id
```

When `c.customer_id` is a known number, comparing against `NULL` yields **`UNKNOWN`**, so a row with `o.customer_id = NULL` **does not pass the subquery filter**. That row will never make `EXISTS` evaluate to `TRUE` for any customer.

If the domain wants two missing values to count as matching, that is an **extra business rule**, not standard `=` behavior. Some DBMSs provide null-safe equality, such as:

```sql
-- PostgreSQL: use only if business rules treat two NULLs as matching.
WHERE inner_value IS NOT DISTINCT FROM outer_value
```

In our sample schema, `customer_id` primary keys are always non-`NULL`, so that technique is unnecessary.

Similarly, if `orders.status` allowed `NULL`, `o.status <> 'PAID'` would **not match** orders with `status` = `NULL` (yielding `UNKNOWN`). When writing "has a non-PAID order," clarify whether missing statuses belong in that group. In the practice schema, `status` is `NOT NULL` so status checks are unambiguous.

## 16. Performance and Indexes for EXISTS/NOT EXISTS

On small tables, any valid phrasing runs quickly. With millions of customers and orders, pay attention to the **correlation predicate** and **indexes**.

### 16.1. Indexes on Columns Used to Locate Related Rows

If queries frequently ask "does this customer have a PAID order?", a suitable index on `orders` can help the DBMS look up by customer ID and status rapidly:

```sql
CREATE INDEX idx_orders_customer_status
ON orders (customer_id, status);
```

For checking whether a product appears in any order item:

```sql
CREATE INDEX idx_order_items_product
ON order_items (product_id);
```

In our sample schema, `order_items` has primary key `(order_id, product_id)`. The primary-key index typically leads with `order_id`, so queries filtering by **`product_id` alone** can benefit from a secondary index. Do not create indexes just because a learning table has a few rows; in real systems, weigh read gains against write overhead and storage cost.

### 16.2. The DBMS Can Optimize into a Semi-Join or Anti-Join

A correlated query **does not mean the DBMS literally runs the subquery once per row**. PostgreSQL and other modern optimizers can choose plans such as `Nested Loop`, `Hash Semi Join`, `Hash Anti Join`, or equivalents depending on predicates and statistics.

In PostgreSQL, inspect the plan with:

```sql
EXPLAIN
SELECT c.customer_id
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'PAID'
);
```

To measure actual execution time, use `EXPLAIN ANALYZE`, remembering that it **actually executes the statement** and must be used cautiously with data-modifying queries. Whether a plan is fast or slow depends on representative data, table sizes, indexes, match selectivity, and the runtime environment.

### 16.3. Avoid Misguided Micro-Optimizations

Habits to avoid:

- Adding `COUNT(*)` just to check existence, obscuring query intent.
- Adding `DISTINCT` inside an `EXISTS`-only subquery with no semantic reason.
- Adding `ORDER BY` to "grab the first row" when `EXISTS` ignores row order.
- Assuming `NOT EXISTS` is universally faster than `LEFT JOIN ... IS NULL` or `NOT IN` across every engine and dataset.
- Wrapping correlation columns in unnecessary expressions that block index usage or force per-row computation.

Prioritize **business correctness, clear predicates, appropriate indexes, and measurement** before drawing performance conclusions.

## 17. Common Mistakes

### Mistake 1 — Forgetting the Correlation Condition

`WHERE EXISTS (SELECT 1 FROM orders WHERE status = 'PAID')` checks whether **any customer at all** has a PAID order, not the current customer. Add `o.customer_id = c.customer_id`.

### Mistake 2 — Thinking SELECT 1 Means "Count One"

`SELECT 1` does not count rows. It just emits a constant value in each subquery row; `EXISTS` checks whether **any row** is returned.

### Mistake 3 — Using EXISTS (SELECT COUNT(*)) to Check for Rows

An ungrouped `COUNT(*)` aggregate subquery still returns **one row containing 0** when the input is empty, making `EXISTS` evaluate to `TRUE`. Use `SELECT 1 FROM ... WHERE ...` or compare `COUNT(*) > 0` explicitly.

### Mistake 4 — Equating NOT EXISTS (PAID) with EXISTS (Non-PAID)

A customer with both `PAID` and `NEW` orders is a counterexample; a customer with zero orders also separates the two conditions. Be exact about **which existence predicate** you are negating.

### Mistake 5 — Using NOT IN When the Subquery Can Return NULL

`NOT IN` can yield `UNKNOWN` when the subquery set contains `NULL`. `NOT EXISTS` tests matching rows directly and is usually safer for "no related record" queries.

### Mistake 6 — Using JOIN Just to Check Whether at Least One Match Exists

`JOIN` can multiply rows for a customer with multiple orders; `EXISTS` keeps one row per customer at the outer table's grain. Do not tack `DISTINCT` onto a query with the wrong grain without understanding why.

### Mistake 7 — Assuming NOT EXISTS (PAID Order) Excludes Customers with Zero Orders

A customer with no orders still satisfies "has no PAID order." If you specifically want customers **who have orders, none of them PAID**, add a separate `EXISTS` requiring at least one order.

### Mistake 8 — Confusing a NULL Row with an Empty Subquery

`SELECT NULL` returns one row, so `EXISTS` is `TRUE`. `SELECT 1 WHERE 1 = 0` returns zero rows, so `EXISTS` is `FALSE`. Column values inside the row do not determine existence.

### Mistake 9 — Trying to Return Child Columns from EXISTS

`EXISTS` only produces a boolean predicate. If you need `order_id`, `ordered_on`, or matching product rows in the output, use `JOIN`, a value-returning subquery, or another structure. `SELECT 1` inside `EXISTS` produces no outer output columns.

### Mistake 10 — Assuming EXISTS Is Always Faster Than Every Alternative

Optimizers can execute `EXISTS`, `IN`, `JOIN`, and their variants using many different plans. Base tuning decisions on table size, indexes, selectivity, and real measurements.

## 18. Practice Exercises

Use the exact dataset from Section 3. Before running the SQL, write down the list of IDs you expect and why.

### Exercise 1 — Customers with at Least One Order

Write a query using `EXISTS` to find customers who have placed an order.

```sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
)
ORDER BY c.customer_id;
```

**Answer:** **1 An, 2 Binh, 3 Chi, 5 Em**. Customer 4 Dung has no orders.

### Exercise 2 — Customers with No Orders

Write a query using only `NOT EXISTS`, without `LEFT JOIN`:

```sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
)
ORDER BY c.customer_id;
```

**Answer:** **4 Dung**. Explain why even though An has two orders, finding just one is enough to exclude An.

### Exercise 3 — Has Orders, None Paid

Requirement: customers who have **at least one order**, yet **no `PAID` order**. Use one `EXISTS` and one `NOT EXISTS`:

```sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
)
AND NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'PAID'
)
ORDER BY c.customer_id;
```

**Answer:** **3 Chi**. Dung has never paid either, but fails the condition of having at least one order.

### Exercise 4 — Orders Containing Product Chuot

Requirement: retrieve orders containing `product_id = 30` **without using `JOIN` in the outer query**:

```sql
SELECT o.order_id, o.status
FROM orders AS o
WHERE EXISTS (
    SELECT 1
    FROM order_items AS oi
    WHERE oi.order_id = o.order_id
      AND oi.product_id = 30
)
ORDER BY o.order_id;
```

**Answer:** orders **102, 105, 106**. Adding `o.status = 'PAID'` to the outer query leaves only **106**.

### Exercise 5 — Unordered Products

Write `NOT EXISTS` to find products that appear in no order line items:

```sql
SELECT p.product_id, p.product_name
FROM products AS p
WHERE NOT EXISTS (
    SELECT 1
    FROM order_items AS oi
    WHERE oi.product_id = p.product_id
)
ORDER BY p.product_id;
```

**Answer:** **40 So tay**.

### Exercise 6 — Comparing NOT IN Containing NULL

Suppose the exclusion set contains customer ID 1 and `NULL`. Predict the difference between:

```sql
-- A
SELECT c.customer_id
FROM customers AS c
WHERE c.customer_id NOT IN (
    SELECT x.customer_id
    FROM (VALUES (1), (CAST(NULL AS INTEGER))) AS x(customer_id)
);

-- B
SELECT c.customer_id
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM (VALUES (1), (CAST(NULL AS INTEGER))) AS x(customer_id)
    WHERE x.customer_id = c.customer_id
)
ORDER BY c.customer_id;
```

**Answer:** A **returns zero rows**; B returns **2, 3, 4, 5**. Explain using `UNKNOWN` in `NOT IN` and how `NOT EXISTS` only cares about rows that actually satisfy the predicate.

### Exercise 7 — Customers with Two or More Orders

Combine `EXISTS`, `GROUP BY`, and `HAVING COUNT(*) >= 2`:

```sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
    GROUP BY o.customer_id
    HAVING COUNT(*) >= 2
)
ORDER BY c.customer_id;
```

**Answer:** **An and Chi**. Try changing it to `HAVING COUNT(*) >= 3`; the result set becomes empty.

### Exercise 8 — Spotting a Missing Correlation Predicate

Someone writes:

```sql
SELECT c.customer_id
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.status = 'PAID'
);
```

They wanted customers without a `PAID` order. Explain why the query returns empty on the sample data, then fix it by adding `o.customer_id = c.customer_id`.

**Answer after fixing:** **Chi and Dung**.

### Exercise 9 — Every Product in a Required Set

Write a query using **`NOT EXISTS` nested inside `NOT EXISTS`** to find customers who have ordered **both products 10 and 20**. You can follow the pattern in Section 10.

**Answer:** only **An**. Explain it in words as "there does not exist a required product that An has never ordered."

### Exercise 10 — Showing a Flag Instead of Filtering Rows

Requirement: display **all five customers**, adding a `has_paid_order` column equal to `'YES'` if a `PAID` order exists, otherwise `'NO'`. Use `CASE WHEN EXISTS (...)`.

**Answer:** An YES; Binh YES; Chi NO; Dung NO; Em YES. Unlike `WHERE EXISTS`, this query **does not drop any customers**—it only computes an extra attribute.

## 19. Deciding Whether to Use EXISTS or NOT EXISTS

| Business question | Appropriate expression | Things to watch |
|---|---|---|
| Has the customer **ever placed an order**? | `EXISTS (customer's orders)` | Still one row per customer when outer table is `customers` |
| Has the customer **never placed an order**? | `NOT EXISTS (customer's orders)` | Customers without matches are retained |
| Does the customer **have a PAID order**? | `EXISTS (customer's orders AND status = 'PAID')` | Status condition belongs inside the subquery |
| Does the customer **have no PAID order**? | `NOT EXISTS (customer's orders AND status = 'PAID')` | Includes customers with zero orders |
| Does the customer **have orders, none PAID**? | `EXISTS (any order) AND NOT EXISTS (PAID order)` | Two separate existence conditions |
| Has the product **never appeared in any order**? | `NOT EXISTS (order items referencing product)` | Match on the proper key relationship |
| Does the order **contain at least one product X**? | `EXISTS (order items for product X)` | Does not multiply order rows |
| Does the customer have **at least two orders**? | `EXISTS (customer's order group HAVING COUNT(*) >= 2)` | Threshold checks should aggregate explicitly |
| Did the customer buy **every required product**? | `NOT EXISTS (required product where NOT EXISTS (order containing it))` | Double negation; handle empty required sets |
| Show a PAID-order flag on **every customer**? | `CASE WHEN EXISTS (...) THEN ... ELSE ... END` | Does not filter out customers |

## Conclusion

**`EXISTS`** and **`NOT EXISTS`** are two essential SQL tools for answering **"is there a related row that satisfies the condition?"**:

- `EXISTS (subquery)` is `TRUE` when the subquery returns **at least one row**.
- `NOT EXISTS (subquery)` is `TRUE` when the subquery returns **zero rows**.
- In a **correlated subquery**, a predicate like `o.customer_id = c.customer_id` ensures existence is evaluated for the **specific customer or entity under consideration**.
- `EXISTS` differs from `JOIN` because it **filters outer rows** rather than emitting a new result row per related record.
- `NOT EXISTS` is usually more intuitive and less prone to `NULL` traps than `NOT IN` when testing for missing relationships.
- Write `EXISTS (SELECT 1 FROM ...)` when you only care whether rows exist; never replace it accidentally with `EXISTS (SELECT COUNT(*))`, because an aggregate subquery can always return one row.
- When combining multiple `EXISTS`, `NOT EXISTS`, `GROUP BY`, and `HAVING` clauses, distinguish carefully between **"at least one,"** **"none at all,"** and **"all."**

The best habit is to read the query out loud as a natural sentence: **"For each row in the outer query, does there exist (or not exist) any row in the subquery satisfying all linking conditions?"** If you can state that sentence clearly, you can usually write an existence check that is business-accurate, readable, and maintainable.
