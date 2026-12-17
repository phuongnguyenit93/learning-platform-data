# JOINs and How Matching Row Multiplicity Affects Results

A customer has three orders; each order has multiple product line items. When writing a `JOIN`, **how many times** will a customer row appear in the result? If you also join an order-tags table, why can total revenue unexpectedly double even though no new transactions occurred?

To answer this, you must understand **join multiplicity** (or *join cardinality*): for each row on one side, how many rows (**0, 1, or many**) on the other side satisfy the join condition. `JOIN` does not automatically pick “one representative row”; it produces results for every matching pair the SQL statement asks for. Consequently, designing proper keys and join conditions is just as important as remembering syntax.

This lesson belongs to the **SQL Foundations** chapter of the **DATABASE_FUNDAMENTALS** module, connecting knowledge of tables, identifiers, primary/foreign keys, integrity constraints, normalization, transactions, indexes, and reading query plans. Practice examples use **PostgreSQL** and illustrative data; the principles of match multiplicity apply broadly across relational SQL.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Interpret how `INNER JOIN`, `LEFT JOIN`, `RIGHT JOIN`, and `FULL OUTER JOIN` handle matched and unmatched rows.
2. Predict result row counts for **1:1**, **1:N**, and **N:M** relationships, including when a key has multiple records on both sides.
3. Distinguish **post-JOIN row count**, **distinct entity count**, and **actual business event count**.
4. Identify bugs caused by missing join conditions, joining on non-unique attributes, or omitting parts of a composite key.
5. Explain why joining two 1:N child tables simultaneously causes **fan-out**, multiplying monetary amounts or aggregate metrics.
6. Use `COUNT(*)`, `COUNT(column)`, `COUNT(DISTINCT ...)`, `EXISTS`, `NOT EXISTS`, and pre-JOIN aggregation when appropriate.
7. Handle the difference between placing conditions in `ON` vs. `WHERE` in **outer joins**, and use `EXPLAIN` to inspect row estimates.

## 2. What Does JOIN Do to Records?

A **JOIN** combines rows from two sources according to a condition. In this syntax:

```sql
SELECT ...
FROM customers AS c
JOIN orders AS o
  ON o.customer_id = c.customer_id;
```

The DBMS finds pairs of rows with matching customer IDs. If a customer has **three orders**, that customer row appears **three times** in the result, each time paired with a different order. This **is not duplicate customer data stored in the table**; it is the outcome of a one-to-many relationship.

### 2.1. Three Different Questions

| Question | What to Count | Example |
|---|---|---|
| How many customers exist? | Distinct customer keys in `customers` | 4 |
| How many orders exist? | Distinct order keys in `orders` | 5 |
| How many rows does joining customers with orders yield? | All customer–order pairs matching the condition | 5 with `INNER JOIN`, 6 with `LEFT JOIN` in this lesson's dataset |

You cannot deduce customer count from `COUNT(*)` of a JOIN query without accounting for join multiplicity. Nor can you treat every joined row as a new transaction: JOIN simply **presents combinations of existing records**.

### 2.2. Distinguishing Table Cardinality from Relationship Cardinality

In databases:

- **Table/result cardinality** usually means **row count**.
- **ER relationship cardinality** usually describes 1:1, 1:N, or N:M.
- **JOIN multiplicity** describes how many pairs/rows actually match when evaluating the join condition.

A 1:N design allows a customer to have multiple orders, yet **does not require every customer to have at least one order**. Actual counts are determined by the data at query time and active filters.

## 3. Dataset Used Throughout

Consider a small sales system with four tables: `customers`, `orders`, `order_items`, and `order_tags`.

**Customers**

| customer_id | full_name |
|---:|---|
| 1 | An |
| 2 | Bình |
| 3 | Chi |
| 4 | Dũng |

**Orders**

| order_id | customer_id | total_amount |
|---:|---:|---:|
| 101 | 1 | 200 |
| 102 | 1 | 100 |
| 103 | 2 | 180 |
| 104 | 3 | 60 |
| 105 | 1 | 50 |

**OrderItems** (unit prices and totals in illustrative units)

| item_id | order_id | sku | quantity | unit_price | Line Total |
|---:|---:|---|---:|---:|---:|
| 1 | 101 | P1 | 2 | 50 | 100 |
| 2 | 101 | P2 | 1 | 100 | 100 |
| 3 | 102 | P2 | 1 | 100 | 100 |
| 4 | 103 | P1 | 3 | 50 | 150 |
| 5 | 103 | P3 | 1 | 30 | 30 |
| 6 | 104 | P3 | 2 | 30 | 60 |
| 7 | 105 | P1 | 1 | 50 | 50 |

**OrderTags**

| order_id | tag_code |
|---:|---|
| 101 | GIFT |
| 101 | PRIORITY |
| 102 | GIFT |
| 103 | REFERRAL |
| 103 | REPEAT |

Assumptions:

- `customers.customer_id` and `orders.order_id` are primary keys.
- `orders.customer_id` is a mandatory FK to `customers`.
- `order_items.item_id` is PK; `order_items.order_id` is FK.
- `order_tags(order_id, tag_code)` is a composite PK; each order can have multiple tags, or none at all.
- `orders.total_amount` equals the sum of `quantity × unit_price` across its line items in **this illustrative dataset**.
- Customer Dũng has no orders yet, and orders 104 and 105 have no tags yet.

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : "places"
    ORDERS ||--o{ ORDER_ITEMS : "contains"
    ORDERS ||--o{ ORDER_TAGS : "tagged with"
    CUSTOMERS {
        bigint customer_id PK
        text full_name
    }
    ORDERS {
        bigint order_id PK
        bigint customer_id FK
        numeric total_amount
    }
    ORDER_ITEMS {
        bigint item_id PK
        bigint order_id FK
        integer quantity
    }
    ORDER_TAGS {
        bigint order_id PK,FK
        text tag_code PK
    }
```

Total orders is **5**, total line items is **7**, true total amount is **590**, and there is **1 customer with no orders**. We will use these figures to detect incorrectly multiplied JOIN outputs.

## 4. Creating the Tables in PostgreSQL

Run this script only in a **learning database** where you have permission to create schemas. Assume schema `training_join_counts` does not yet exist.

### 4.1. DDL and Constraints

```sql
CREATE SCHEMA training_join_counts;

CREATE TABLE training_join_counts.customers (
    customer_id BIGINT PRIMARY KEY,
    full_name TEXT NOT NULL
);

CREATE TABLE training_join_counts.orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL
        REFERENCES training_join_counts.customers(customer_id),
    total_amount NUMERIC(12,2) NOT NULL
        CHECK (total_amount >= 0)
);

CREATE TABLE training_join_counts.order_items (
    item_id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL
        REFERENCES training_join_counts.orders(order_id),
    sku TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(12,2) NOT NULL CHECK (unit_price >= 0)
);

CREATE TABLE training_join_counts.order_tags (
    order_id BIGINT NOT NULL
        REFERENCES training_join_counts.orders(order_id),
    tag_code TEXT NOT NULL,
    PRIMARY KEY (order_id, tag_code)
);
```

**PKs** ensure unique row identification; **FKs** enforce referential existence. These two constraints help bound possible matching row counts, yet **do not write the JOIN condition** for a query and **do not force the DBMS to return only one row per customer**.

### 4.2. Loading Sample Data

```sql
INSERT INTO training_join_counts.customers
    (customer_id, full_name)
VALUES
    (1, 'An'),
    (2, 'Bình'),
    (3, 'Chi'),
    (4, 'Dũng');

INSERT INTO training_join_counts.orders
    (order_id, customer_id, total_amount)
VALUES
    (101, 1, 200),
    (102, 1, 100),
    (103, 2, 180),
    (104, 3, 60),
    (105, 1, 50);

INSERT INTO training_join_counts.order_items
    (item_id, order_id, sku, quantity, unit_price)
VALUES
    (1, 101, 'P1', 2, 50),
    (2, 101, 'P2', 1, 100),
    (3, 102, 'P2', 1, 100),
    (4, 103, 'P1', 3, 50),
    (5, 103, 'P3', 1, 30),
    (6, 104, 'P3', 2, 30),
    (7, 105, 'P1', 1, 50);

INSERT INTO training_join_counts.order_tags
    (order_id, tag_code)
VALUES
    (101, 'GIFT'),
    (101, 'PRIORITY'),
    (102, 'GIFT'),
    (103, 'REFERRAL'),
    (103, 'REPEAT');
```

Subsequent examples assume data is not altered between queries.

## 5. INNER JOIN: Each Matching Pair Produces One Row

### 5.1. Customer – Order Relationship (1:N)

```sql
SELECT
    c.customer_id,
    c.full_name,
    o.order_id
FROM training_join_counts.customers AS c
INNER JOIN training_join_counts.orders AS o
    ON o.customer_id = c.customer_id
ORDER BY c.customer_id, o.order_id;
```

Result:

| customer_id | full_name | order_id |
|---:|---|---:|
| 1 | An | 101 |
| 1 | An | 102 |
| 1 | An | 105 |
| 2 | Bình | 103 |
| 3 | Chi | 104 |

There are **5 rows**, because 5 orders have matching customers. An appears **3 times** because An placed 3 orders, not because `customers` stored duplicates of An. Dũng does not appear because Dũng has no matching orders.

**Practical rule:** if a JOIN condition from a child table points to a **PK/UNIQUE key of the parent table**, each child row has **at most one** matching parent row. With an enforced `NOT NULL` FK and no extra filters, each child row here matches **exactly one** parent row. Hence, INNER JOIN between `orders` and `customers` yields exactly **5 rows**.

### 5.2. One Parent Row Has Multiple Child Rows

In the opposite direction, each customer has a different number of orders:

| customer_id | Matching Orders |
|---:|---:|
| 1 | 3 |
| 2 | 1 |
| 3 | 1 |
| 4 | 0 |

With INNER JOIN, the rows contributed by customer `i` equal **the number of orders matching that customer**. The total is `3 + 1 + 1 + 0 = 5`.

### 5.3. INNER JOIN Can Return Fewer, Equal, or More Rows Than Inputs

There is no rule that “JOINing two tables returns rows equal to the larger table” in all cases:

- If every left-side row matches **zero rows**, the result can be 0.
- If every left-side row matches **exactly one row**, the result equals the left-side row count (within the scoped subset).
- If one left-side row matches **multiple rows**, the result can be **larger** than the left-side row count.
- If both sides have **non-unique** join keys, a value group can produce multiple pairs by multiplication.

Therefore, row counts must be deduced from **the JOIN condition, uniqueness, and data distribution**, never solely from the JOIN keyword.

## 6. Formula for Matching Row Counts

For an equijoin on key `k` with no other filter conditions, let:

- `f_R(k)` be the number of rows in R with join key `k`.
- `f_S(k)` be the number of rows in S with join key `k`.

Considering values `k` that compare equal under the join condition, the pair count of `INNER JOIN` is:

```text
|R ⋈_(R.k = S.k) S|
  = Σ_k [f_R(k) × f_S(k)]
```

In SQL, `NULL = NULL` does not return `TRUE`, so rows with `NULL` keys do not contribute to ordinary equijoins; other predicates like `IS NOT DISTINCT FROM` have their own semantics.

### 6.1. Why Multiplication Happens

If side R has **2 rows** with `k = X` and side S has **3 rows** with `k = X`, each R row matches all 3 S rows:

```text
2 rows of R × 3 rows of S
= 6 JOIN pairs for key X
```

| R.row_id | S.row_id | Shared Key |
|---|---|---|
| R1 | S1 | X |
| R1 | S2 | X |
| R1 | S3 | X |
| R2 | S1 | X |
| R2 | S2 | X |
| R2 | S3 | X |

That is **multiplication of matches**. If table R has multiple key groups, sum the pairs across every group for the total row count.

### 6.2. Cases by Uniqueness

| Join Condition Property | Matching Rows for One Key Value | Example |
|---|---|---|
| **1:1**: both sides unique | At most `1 × 1 = 1` | Account – extended profile with unique FK |
| **1:N**: one side unique, other repeats | `1 × N = N` | Customer – orders |
| **N:M**: both sides can repeat | `N × M` | Two event sets joined by a shared tag/group |
| No matching rows | `N × 0 = 0` in INNER JOIN | Customer Dũng – Orders |

An **N:M** relationship between two entities in an ER model should normally use a junction table; however, in terms of **SQL pair counts**, any equijoin on columns that are non-unique on both sides can exhibit `N × M` multiplication, even when the business goal is not an N:M relationship.

## 7. OUTER JOIN: Preserving Unmatched Rows

### 7.1. LEFT JOIN and Padded NULL Rows

`LEFT JOIN` preserves **every left-side row**. For rows with matches, it returns **all matching pairs** just like INNER JOIN; if a left row **matches zero** right rows, the query still outputs one result row with `NULL` in the right-side columns.

```sql
SELECT
    c.customer_id,
    c.full_name,
    o.order_id
FROM training_join_counts.customers AS c
LEFT JOIN training_join_counts.orders AS o
    ON o.customer_id = c.customer_id
ORDER BY c.customer_id, o.order_id;
```

Result:

| customer_id | full_name | order_id |
|---:|---|---:|
| 1 | An | 101 |
| 1 | An | 102 |
| 1 | An | 105 |
| 2 | Bình | 103 |
| 3 | Chi | 104 |
| 4 | Dũng | *NULL* |

There are **6 rows**: 5 matched orders + **1 unmatched row** for Dũng. This NULL row is an **outcome of the outer join**, not an actual order with `order_id = NULL` stored in `orders`.

For an unfiltered LEFT JOIN, each left row contributes:

```text
max(1, number of right rows matching that left row)
```

Applied to the four customers: `max(1,3) + max(1,1) + max(1,1) + max(1,0) = 6`.

### 7.2. RIGHT JOIN and FULL OUTER JOIN

- **RIGHT JOIN** preserves every row of the **right table**, padding left-side columns with `NULL` when unmatched. It can be understood by swapping the sides of a LEFT JOIN, adjusting conditions and kept columns accordingly.
- **FULL OUTER JOIN** keeps all matched pairs and adds unmatched rows from **both sides**.

In the current dataset, the `NOT NULL` FK `orders.customer_id → customers` guarantees every order has a customer, so a FULL JOIN along the exact FK produces no “orphan” orders on the right side. FULL JOIN still adds Dũng with no orders. When data lacks FKs, has additional filters, or comes from intermediate result sets, unmatched rows can appear on either side.

### 7.3. ON Differs from WHERE in LEFT JOIN

These two statements are **not equivalent**.

**A — filter condition placed in ON:**

```sql
SELECT c.full_name, o.order_id, o.total_amount
FROM training_join_counts.customers AS c
LEFT JOIN training_join_counts.orders AS o
  ON o.customer_id = c.customer_id
 AND o.total_amount >= 100
ORDER BY c.customer_id, o.order_id;
```

Result:

| full_name | order_id | total_amount |
|---|---:|---:|
| An | 101 | 200 |
| An | 102 | 100 |
| Bình | 103 | 180 |
| Chi | *NULL* | *NULL* |
| Dũng | *NULL* | *NULL* |

There are **5 rows**. Both Chi and Dũng remain present because **no orders met the threshold** to match; LEFT JOIN preserved the left rows.

**B — filter condition placed in WHERE:**

```sql
SELECT c.full_name, o.order_id, o.total_amount
FROM training_join_counts.customers AS c
LEFT JOIN training_join_counts.orders AS o
  ON o.customer_id = c.customer_id
WHERE o.total_amount >= 100
ORDER BY c.customer_id, o.order_id;
```

Only **3 rows** remain: An–101, An–102, and Bình–103. Padded `NULL` rows fail `WHERE o.total_amount >= 100` because the comparison yields `UNKNOWN`; Chi and Dũng are dropped.

**Meaning:** In an outer join, predicates in `ON` determine **which pairs match**, while `WHERE` filters **the post-join result**. In a simple INNER JOIN, equivalent filters can often sit in either spot; in an OUTER JOIN, never move predicates without proving output equivalence.

## 8. Counting Accurately After JOIN

### 8.1. COUNT(*) Is Not Order Count After LEFT JOIN

```sql
SELECT
    c.customer_id,
    c.full_name,
    COUNT(*) AS joined_rows,
    COUNT(o.order_id) AS real_orders
FROM training_join_counts.customers AS c
LEFT JOIN training_join_counts.orders AS o
  ON o.customer_id = c.customer_id
GROUP BY c.customer_id, c.full_name
ORDER BY c.customer_id;
```

Result:

| customer_id | full_name | joined_rows | real_orders |
|---:|---|---:|---:|
| 1 | An | 3 | 3 |
| 2 | Bình | 1 | 1 |
| 3 | Chi | 1 | 1 |
| 4 | Dũng | **1** | **0** |

`COUNT(*)` counts **every row in the grouped result**, including NULL-padded rows from LEFT JOIN. `COUNT(o.order_id)` counts only non-`NULL` order keys; because the order key is non-nullable, this gives the true count of matched orders.

### 8.2. COUNT(DISTINCT ...) and Counting Identifiers

When joining further to line items, the same `order_id` can appear multiple times. For instance, order 101 has 2 line items, so to get **unique order counts** per customer, use:

```sql
SELECT
    c.customer_id,
    COUNT(DISTINCT o.order_id) AS distinct_order_count
FROM training_join_counts.customers AS c
LEFT JOIN training_join_counts.orders AS o
  ON o.customer_id = c.customer_id
LEFT JOIN training_join_counts.order_items AS i
  ON i.order_id = o.order_id
GROUP BY c.customer_id
ORDER BY c.customer_id;
```

Order counts remain **3, 1, 1, 0**. `COUNT(DISTINCT o.order_id)` fits because the question counts **distinct order identifiers**, not joined result rows.

**Yet `DISTINCT` does not fix everything.** If a JOIN has a wrong condition or totals are multiplied due to JOIN, slapping on `COUNT(DISTINCT ...)` may hide a symptom without fixing the root cause. Furthermore, `SUM(DISTINCT total_amount)` is **not** a valid way to compute total revenue: two distinct orders can share the exact same monetary total, and DISTINCT would add that value only once.

## 9. Multi-Level Joins and Total-Multiplication Bugs

### 9.1. Orders JOIN OrderItems: 5 Orders Become 7 Rows

```sql
SELECT
    o.order_id,
    o.total_amount,
    i.item_id,
    i.quantity * i.unit_price AS line_amount
FROM training_join_counts.orders AS o
JOIN training_join_counts.order_items AS i
  ON i.order_id = o.order_id
ORDER BY o.order_id, i.item_id;
```

Row counts per order:

| order_id | Line Item Rows | Order `total_amount` |
|---:|---:|---:|
| 101 | 2 | 200 |
| 102 | 1 | 100 |
| 103 | 2 | 180 |
| 104 | 1 | 60 |
| 105 | 1 | 50 |

Total is **7 rows**. Each `o.total_amount` repeats according to its order's **number of line items**.

If you compute:

```sql
SELECT SUM(o.total_amount) AS wrong_total
FROM training_join_counts.orders AS o
JOIN training_join_counts.order_items AS i
  ON i.order_id = o.order_id;
```

The result is:

```text
200 × 2 + 100 × 1 + 180 × 2 + 60 × 1 + 50 × 1
= 970
```

That is **wrong** if the goal is the sum of order values. The true total from `orders` is:

```sql
SELECT SUM(total_amount) AS correct_total
FROM training_join_counts.orders;
-- 590
```

If the goal is revenue computed from **product lines**, you can sum line-item amounts—each line appears once when properly joining orders with lines:

```sql
SELECT SUM(i.quantity * i.unit_price) AS line_based_total
FROM training_join_counts.orders AS o
JOIN training_join_counts.order_items AS i
  ON i.order_id = o.order_id;
-- 590
```

**Distinguish units of measure:** `o.total_amount` is **one number per order**; `i.quantity × i.unit_price` is **one number per line item**. When a JOIN shifts granularity (*grain*) from “order” to “order line”, aggregate at **the exact grain of the quantity**, never summing an order-level metric per line item.

### 9.2. Grain: What Does One Row Represent?

| Table / Result | Grain |
|---|---|
| `customers` | One customer |
| `orders` | One order |
| `order_items` | One line item within an order |
| `order_tags` | One tag attached to an order |
| `orders JOIN order_items` | One line item with its order details |
| `orders JOIN order_items JOIN order_tags` | One **pair** of line-item–tag within the same order, not a single line item |

When a business question says “per order”, check whether your query is actually at “one line item” or “one line-item–tag pair” grain.

## 10. Fan-Out When Joining Two 1:N Child Tables

Suppose an order has **2 line items** and **2 tags**. Joining both child tables directly on `order_id` matches every line item with every tag of that order:

```text
Order 101:
    2 line items × 2 tags = 4 JOIN rows

Order 103:
    2 line items × 2 tags = 4 JOIN rows
```

This is **multi-branch fan-out**: two 1:N relationships from the same parent table produce `N × M` multiplication within each parent group.

### 10.1. Query Prone to Errors

```sql
SELECT
    o.order_id,
    i.item_id,
    t.tag_code,
    i.quantity * i.unit_price AS line_amount
FROM training_join_counts.orders AS o
LEFT JOIN training_join_counts.order_items AS i
  ON i.order_id = o.order_id
LEFT JOIN training_join_counts.order_tags AS t
  ON t.order_id = o.order_id
ORDER BY o.order_id, i.item_id, t.tag_code;
```

Expected row counts:

| order_id | Line Items | Tags | Rows After Two LEFT JOINs |
|---:|---:|---:|---:|
| 101 | 2 | 2 | 4 |
| 102 | 1 | 1 | 1 |
| 103 | 2 | 2 | 4 |
| 104 | 1 | 0 | 1 (tag NULL) |
| 105 | 1 | 0 | 1 (tag NULL) |
| **Total** | **7** | **5** | **11** |

Because `LEFT JOIN` keeps at least one representative row for each unmatched side, the unfiltered row count per order is `max(1, line item count) × max(1, tag count)`.

### 10.2. Aggregation Error Caused by Fan-Out

```sql
SELECT SUM(i.quantity * i.unit_price) AS wrong_total
FROM training_join_counts.orders AS o
LEFT JOIN training_join_counts.order_items AS i
  ON i.order_id = o.order_id
LEFT JOIN training_join_counts.order_tags AS t
  ON t.order_id = o.order_id;
-- 970, not 590
```

Order 101's value (**200**) is counted **twice** because it has two tags; similarly, order 103 (**180**) is doubled. Result 970 **does not mean revenue grew**. It merely reflects line-item amounts multiplied by tag counts.

### 10.3. Fix 1: Aggregate Each Child Table Separately Before Joining

Want a report with **one row per order**, showing total line-item amount and tag count:

```sql
WITH item_totals AS (
    SELECT
        order_id,
        SUM(quantity * unit_price) AS items_amount,
        COUNT(*) AS item_count
    FROM training_join_counts.order_items
    GROUP BY order_id
),
tag_counts AS (
    SELECT
        order_id,
        COUNT(*) AS tag_count
    FROM training_join_counts.order_tags
    GROUP BY order_id
)
SELECT
    o.order_id,
    o.total_amount,
    COALESCE(i.items_amount, 0) AS items_amount,
    COALESCE(i.item_count, 0) AS item_count,
    COALESCE(t.tag_count, 0) AS tag_count
FROM training_join_counts.orders AS o
LEFT JOIN item_totals AS i ON i.order_id = o.order_id
LEFT JOIN tag_counts AS t ON t.order_id = o.order_id
ORDER BY o.order_id;
```

Each CTE returns **at most one row per `order_id`** thanks to `GROUP BY order_id`. When LEFT JOINing back to `orders`, line items and tags no longer multiply together. Total `items_amount` across the five orders is **590**.

**Note:** `COALESCE(..., 0)` makes sense when business rules treat “no lines/tags” as 0. If “unknown” differs from “0”, keep `NULL` or model explicit states.

### 10.4. Fix 2: Only Check Existence Using EXISTS

If the goal is “which orders have the GIFT tag?”, you do not need to JOIN and emit all order–tag pairs:

```sql
SELECT o.order_id, o.total_amount
FROM training_join_counts.orders AS o
WHERE EXISTS (
    SELECT 1
    FROM training_join_counts.order_tags AS t
    WHERE t.order_id = o.order_id
      AND t.tag_code = 'GIFT'
)
ORDER BY o.order_id;
```

Returns orders **101** and **102**, each **once**. `EXISTS` tests **whether at least one matching row exists** without multiplying each left row by child count.

## 11. JOIN vs. Checking “Has” and “Does Not Have” a Relationship

### 11.1. Finding Customers Who Have Orders

If you only need **a list of customers with at least one order**, use `EXISTS`:

```sql
SELECT c.customer_id, c.full_name
FROM training_join_counts.customers AS c
WHERE EXISTS (
    SELECT 1
    FROM training_join_counts.orders AS o
    WHERE o.customer_id = c.customer_id
);
```

Result: An, Bình, Chi, each in exactly one row. With `INNER JOIN` selecting only names, An would appear three times unless `DISTINCT` or grouping is added. `EXISTS` expresses “at least one” cleanly, and the DBMS can optimize it as a **semijoin**.

### 11.2. Finding Customers Without Orders

```sql
SELECT c.customer_id, c.full_name
FROM training_join_counts.customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM training_join_counts.orders AS o
    WHERE o.customer_id = c.customer_id
);
```

Result: **Dũng**.

You can also use:

```sql
SELECT c.customer_id, c.full_name
FROM training_join_counts.customers AS c
LEFT JOIN training_join_counts.orders AS o
  ON o.customer_id = c.customer_id
WHERE o.order_id IS NULL;
```

In this example, the two queries are equivalent because `orders.order_id` is a non-`NULL` PK. With complex conditions or nullable right-side columns, define “unmatched” clearly and avoid arbitrarily relying on a nullable column as the signal.

**Avoid the `NOT IN` trap:** if the right-hand set contains `NULL`, SQL's three-valued logic can cause `NOT IN (subquery)` to return unexpected empty results. `NOT EXISTS` with an explicit correlated condition is usually easier to reason about.

## 12. Missing-Key Joins and Joining on Non-Unique Columns

### 12.1. Missing a JOIN Condition Becomes a Cartesian Product

```sql
-- WRONG if you want orders of the matching customer:
SELECT c.full_name, o.order_id
FROM training_join_counts.customers AS c
CROSS JOIN training_join_counts.orders AS o;
```

On the sample data, this creates **4 × 5 = 20 rows**: every customer paired with every order. There is a row “Dũng–101” even though Dũng placed no orders. That is a **combination**, not a confirmed business event.

Proper join:

```sql
SELECT c.full_name, o.order_id
FROM training_join_counts.customers AS c
JOIN training_join_counts.orders AS o
  ON o.customer_id = c.customer_id;
-- 5 rows
```

Writing `INNER JOIN ... ON TRUE` or `FROM customers c, orders o` without a matching condition can likewise create a CROSS JOIN effect. Never let the keyword `JOIN` lull you into assuming a proper condition is present.

### 12.2. Joining by Name Does Not Guarantee Uniqueness

Two different customers can both be named “An”; two products can both be named “Bàn phím”. Joining tables on display names instead of stable identifying keys can match one row to many unintended rows.

Prefer `customer_id`, `order_id`, or unique keys declared for the proper scope. If business logic intentionally joins on a non-unique attribute, you must **predict the multiplicity** of that condition.

### 12.3. Missing Part of a Composite Key (Multi-Tenant)

A multi-organization system identifies orders by **`(tenant_id, order_id)`**. Two tenants can both have `order_id=10`.

```sql
-- Illustrates missing tenant condition (WRONG):
SELECT o.tenant_id, o.order_id, i.sku
FROM orders AS o
JOIN order_items AS i
  ON i.order_id = o.order_id;
```

Joining only on `order_id` can cross-match another tenant's line items. Use **the full composite key**:

```sql
SELECT o.tenant_id, o.order_id, i.sku
FROM orders AS o
JOIN order_items AS i
  ON i.tenant_id = o.tenant_id
 AND i.order_id = o.order_id;
```

These two snippets illustrate **JOIN structure** on `orders` and `order_items` tables having a tenant column, and **do not run directly** on the `training_join_counts` schema above because that sample schema lacks `tenant_id`.

### 12.4. NATURAL JOIN and USING

`NATURAL JOIN` automatically matches on **all same-named columns**. If someone later adds a column sharing a name but having a different meaning, the query silently changes results. `JOIN ... USING (customer_id)` explicitly lists shared column names, though care is needed with multiple keys. In critical business SQL, `JOIN ... ON ...` is generally the clearest and safest form.

## 13. How Do Keys and Constraints Affect Match Counts?

| Constraint | What It Guarantees | What It Does **Not** Guarantee |
|---|---|---|
| `PRIMARY KEY` on `customers.customer_id` | At most one parent row per customer ID | That every customer has orders |
| `FOREIGN KEY` `orders.customer_id → customers.customer_id` | Every non-NULL customer ID on an order points to a valid customer | That each customer has only one order |
| `UNIQUE(orders.customer_id)` if business allows | Each customer ID appears at most once in orders; turns 1:N into at most 1:1 | That every customer definitely has an order |
| `NOT NULL(orders.customer_id)` | Every order must have a customer ID | That the customer ID exists without an FK |
| Composite PK `(order_id, tag_code)` | One tag cannot repeat within the same order | That an order has at most one tag |

An FK pointing to a PK or appropriate unique key prevents **a child row matching multiple parent rows due to duplicate parent keys**. However, **JOINing on non-PK columns** can still multiply pairs, and an FK does not force queries to use the keys you intended.

In a parent–child 1:1 design, the child table typically has `parent_id` as both FK and `PRIMARY KEY`, or an FK paired with an appropriate `UNIQUE`. Then each parent has **at most one** child row of that type, yet may have **zero**; consider INNER vs. LEFT JOIN accordingly.

## 14. Statistics, Cost, and Execution Plans

### 14.1. Logical Row Count Differs from Physical Execution

A conditional JOIN can be mathematically described as **forming a product of tuples then filtering**, yet the DBMS does not have to materialize the full Cartesian product first. PostgreSQL can choose:

- **Nested Loop:** scans one side and looks up matching rows on the other, optionally using an index.
- **Hash Join:** builds a hash table on one side and probes it from the other by join key.
- **Merge Join:** uses inputs sorted by join key to find matching groups.

All algorithms must return **the matching rows per SQL semantics**, while differing in CPU, memory, disk, and index usage. If the logical result truly contains millions of pairs, physical optimization still has to produce that result volume.

### 14.2. Statistics and Skewed Data

Join keys are not always uniformly distributed. For instance, most customers have one order, while one enterprise customer has **100,000 orders**; joining on that customer produces huge row counts.

DBMSs use statistics on row counts, distinct values, most-common value frequencies, and more to **estimate matching row counts**. Data skew, correlated predicates, or stale statistics can cause estimates to diverge from reality, leading to poor plan choices.

### 14.3. Using EXPLAIN

```sql
EXPLAIN
SELECT c.full_name, o.order_id, i.sku
FROM training_join_counts.customers AS c
JOIN training_join_counts.orders AS o
  ON o.customer_id = c.customer_id
JOIN training_join_counts.order_items AS i
  ON i.order_id = o.order_id;
```

In the plan, inspect the JOIN nodes, estimated `rows`, join algorithms, filter steps, and scans. Never conclude a query is “correct” simply because `EXPLAIN` shows a good plan: a fast plan can optimize **a business-wise wrong SQL query**.

`EXPLAIN (ANALYZE, BUFFERS)` measures actual runtime row counts, but **executes the query**. Run it only in suitable environments and on safe data; for data-modifying statements, exercise special caution because `ANALYZE` actually performs the write.

### 14.4. Indexes on Join Keys

In PostgreSQL, PK and `UNIQUE` constraints normally create supporting indexes to enforce uniqueness. An FK on **the referencing column** does not automatically create an index, so on large tables consider:

```sql
CREATE INDEX idx_orders_customer_id
ON training_join_counts.orders(customer_id);

CREATE INDEX idx_order_items_order_id
ON training_join_counts.order_items(order_id);

-- order_tags already has PK (order_id, tag_code);
-- the PK index can support queries by order_id.
```

Indexes carry storage and write-maintenance costs. Base index decisions on filters, table sizes, and query plans; **an index cannot fix a buggy JOIN condition**, nor does it stop valid query logic from multiplying rows.

### 14.5. LIMIT and DISTINCT Do Not Replace Proper Design

`LIMIT 10` caps returned rows, yet does not guarantee underlying joins/aggregations only process 10 pairs, especially alongside `GROUP BY`, `ORDER BY`, `COUNT(*)`, or `SUM`. `DISTINCT` removes duplicates across **selected columns**, yet can simultaneously mask bugs and collapse distinct events that happen to share display values.

Fixing **JOIN conditions, data grain, and aggregation methods** is the real root-cause solution.

## 15. Checklist for Reviewing a JOIN Before Using It in Reports

Before using a multi-table query for important numbers:

1. **Determine the result grain:** does one row represent a customer, order, line item, or line-item–tag pair?
2. **Note PKs/FKs and uniqueness** on each side; verify composite keys and tenant/period scope.
3. **Predict matching row counts:** can one left row match 0, 1, or N right rows? Are two child branches multiplying each other?
4. **Pick the JOIN type** according to whether unmatched rows should be kept or dropped.
5. **Place filters in the right clause**, especially for LEFT JOIN: `ON` controls matching; `WHERE` filters the final output.
6. **Aggregate at the right grain**: if summing order amounts, sum from `orders` or normalize line items before combining with other child tables.
7. **Use EXISTS/NOT EXISTS when only checking presence**, avoiding unneeded pairs.
8. **Reconcile row counts:** use `COUNT(*)`, `COUNT(non_NULL_key)`, `COUNT(DISTINCT key)`, and inspect keys with high match counts.
9. **Check edge-case keys**: customers with multiple orders, orders with many lines or tags, keys overlapping across tenants.
10. **Evaluate performance with EXPLAIN** and representative data; remember that business-accurate results matter more than a fast plan for wrong SQL.

### 15.1. Query Measuring Fan-Out per Key

```sql
SELECT
    o.order_id,
    COUNT(*) AS item_rows
FROM training_join_counts.orders AS o
JOIN training_join_counts.order_items AS i
  ON i.order_id = o.order_id
GROUP BY o.order_id
ORDER BY item_rows DESC, o.order_id;
```

The result shows orders 101 and 103 have **2 line items**, while the rest have **1**. To include orders with zero line items, use LEFT JOIN and `COUNT(i.item_id)`.

### 15.2. Comparing Row Counts Before and After JOIN

```sql
SELECT
    (SELECT COUNT(*) FROM training_join_counts.orders)
        AS order_rows,
    (SELECT COUNT(*) FROM training_join_counts.order_items)
        AS item_rows,
    (SELECT COUNT(*)
     FROM training_join_counts.orders AS o
     JOIN training_join_counts.order_items AS i
       ON i.order_id = o.order_id)
        AS joined_rows;
```

On the sample data: `order_rows = 5`, `item_rows = 7`, `joined_rows = 7`. This check is **explainable** because every item points to exactly one order via FK and all sample orders have items. Under other filters or datasets, do not assume every JOIN will equal the child table's row count.

## 16. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| “JOIN automatically picks the one best matching row.” | JOIN returns **every pair** satisfying the condition; multiple matches yield multiple rows. |
| “A customer appearing three times after JOIN means duplicate customer rows.” | One customer can have three orders; the result grain is **customer–order**. |
| “INNER JOIN never increases row count.” | It can increase when join keys are non-unique on the joined side. |
| “LEFT JOIN emits at most one row per left row.” | A left row can match many right rows; only unmatched left rows get one NULL-padded row. |
| “`COUNT(*)` after LEFT JOIN gives the child record count.” | NULL-padded rows are also counted; use `COUNT(child_key)` when appropriate. |
| “`SUM(DISTINCT total_amount)` fixes multiplied order totals.” | Two distinct orders can share the same amount; DISTINCT by **amount** drops valid orders. |
| “Having an FK means fan-out is impossible.” | An FK allows many child rows per parent; it enforces existence, not 1:1. |
| “Joining two 1:N child tables just adds their row counts.” | Multiple branches off the same parent produce an **`N × M` product** per group. |
| “Conditions in ON and WHERE are always equivalent.” | For outer joins, placement can drop unmatched rows. |
| “A JOIN missing its condition is just a speed issue.” | It pairs unrelated entities, inflates reports, and fabricates false associations. |
| “DISTINCT and LIMIT always fix wrong row counts.” | They do not substitute for proper JOIN conditions and right grain. |
| “Adding an index guarantees a JOIN returns fewer rows.” | Indexes reduce lookup cost; they **never change SQL matching pair counts**. |

## 17. Practice Exercises

Use the four-table dataset from section 3 (or run the setup script in section 4).

### Exercise 1. Predicting INNER and LEFT JOIN Row Counts

Without running SQL, compute:

1. How many rows does `customers INNER JOIN orders` on `customer_id` produce?
2. How many rows does `customers LEFT JOIN orders` on `customer_id` produce?
3. Which customer appears most often and why?
4. How do `COUNT(*)` and `COUNT(o.order_id)` differ for Dũng?

### Exercise 2. Identifying a Total-Summing Bug

Suppose you run `orders JOIN order_items` and then `SUM(orders.total_amount)`. Why is the result **970** instead of **590**? Give **two right ways** to compute it from the two different data sources.

### Exercise 3. Two-Branch Fan-Out

For order 101 having **2 items** and **2 tags**, how many rows does joining both child tables create? Is order 103 similar? What is the total row count of `orders LEFT JOIN order_items LEFT JOIN order_tags`? Propose a query returning each order only once while keeping both **item count** and **tag count**.

### Exercise 4. ON or WHERE?

Given two SQL queries:

```sql
-- A
SELECT c.full_name, o.order_id
FROM training_join_counts.customers AS c
LEFT JOIN training_join_counts.orders AS o
  ON o.customer_id = c.customer_id
 AND o.total_amount >= 100;

-- B
SELECT c.full_name, o.order_id
FROM training_join_counts.customers AS c
LEFT JOIN training_join_counts.orders AS o
  ON o.customer_id = c.customer_id
WHERE o.total_amount >= 100;
```

Why does query A still display Chi and Dũng, while query B does not? How many rows does each return?

### Exercise 5. Only Needing to Know Existence

Write an SQL statement returning **each customer with at least one order exactly once**, without needing order columns and without relying on `SELECT DISTINCT` after INNER JOIN. Explain why it does not multiply by order count.

### Exercise 6. Missing Part of a Composite Key

A multi-tenant system has two orders `(tenant_id=1, order_id=10)` and `(tenant_id=2, order_id=10)`. If each order has two line items and a JOIN matches only on `order_id`, how many line items can one order row match? Write the correct JOIN condition.

<details>
<summary>Suggested Answers</summary>

**Exercise 1.** INNER JOIN returns **5 rows** (An 3, Bình 1, Chi 1, Dũng 0). LEFT JOIN returns **6 rows** by adding Dũng with `o.order_id NULL`. An appears most often due to three orders. For Dũng, `COUNT(*)=1` on the LEFT JOIN group, whereas `COUNT(o.order_id)=0`.

**Exercise 2.** Order 101 has two items so 200 is added twice; order 103 has two items so 180 is added twice. Wrong sum `200×2 + 100 + 180×2 + 60 + 50 = 970`. Right ways: (i) `SELECT SUM(total_amount) FROM training_join_counts.orders`; (ii) `SELECT SUM(quantity * unit_price) FROM training_join_counts.order_items`. Both equal **590** here. In real data, discounts, taxes, and fees can make these two definitions differ; confirm business rules.

**Exercise 3.** Order 101 creates `2 × 2 = 4` rows; order 103 also 4. Order 102 has 1 item and 1 tag giving 1; orders 104/105 have 1 item and no tags so each gets one row with NULL tag. Total is `4+1+4+1+1=11`. To return one row per order, aggregate `order_items` and `order_tags` **separately by `order_id`**, then LEFT JOIN both aggregated results back to `orders`.

**Exercise 4.** A has **5 rows**: An 2, Bình 1, Chi 1 (NULL), Dũng 1 (NULL). The condition in `ON` restricts qualifying orders while retaining all customers. B has only **3 rows**: An 2, Bình 1; `WHERE o.total_amount >= 100` removes Chi's and Dũng's NULL-padded rows after JOIN.

**Exercise 5.** Use `EXISTS`:

```sql
SELECT c.customer_id, c.full_name
FROM training_join_counts.customers AS c
WHERE EXISTS (
    SELECT 1
    FROM training_join_counts.orders AS o
    WHERE o.customer_id = c.customer_id
);
```

`EXISTS` only tests whether at least one order exists; it does not emit an extra customer row per matching order. Result: An, Bình, Chi.

**Exercise 6.** With `order_id=10` in both tenants, each order row can match **4 line items** (2 from tenant 1 and 2 from tenant 2) if joined only on `order_id`. Correct code joins on **both columns**:

```sql
ON i.tenant_id = o.tenant_id
AND i.order_id = o.order_id
```

This is a condition fragment inside an SQL query using a schema with `tenant_id`, not a standalone command.

</details>

## 18. Summary

- One left-side row can match **0, 1, or many** right-side rows. With `INNER JOIN`, each matching pair yields **one result row**.
- For an equijoin on key `k`, each key group generates `f_R(k) × f_S(k)` pairs; many-to-many matches can rapidly inflate row counts.
- `LEFT JOIN` keeps unmatched left rows via a row with NULLs on the right; thus `COUNT(*)` and `COUNT(right_key)` can differ.
- **Fan-out** occurs when a JOIN alters grain or multiplies two 1:N child branches; summing metrics at the wrong grain **multiplies totals erroneously**.
- When only testing whether related records exist, `EXISTS`/`NOT EXISTS` is usually better than generating all pairs. When pulling metrics from multiple child tables, consider **aggregating each source before joining**.
- Placing conditions in `ON` vs. `WHERE` produces different outputs in OUTER JOINs; composite keys must be joined **in full** to avoid cross-matching.
- PK/FK/UNIQUE constraints, indexes, `EXPLAIN`, and statistics assist correctness and performance, without substituting for defining **what each result row represents**.

Before every JOIN query, answer: **“For one row on this side, how many rows on the other side can match?”**. Answering that accurately lets you predict row counts, prevent double counting, protect financial reports, and write SQL that scales predictably as data grows.
