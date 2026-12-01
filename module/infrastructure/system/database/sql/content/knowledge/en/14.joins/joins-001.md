# One-to-One, One-to-Many, Many-to-Many Relationships, and Result Cardinality

## 1. Why Understanding Relationships Is Not Enough to Predict JOIN Row Counts

In relational databases, tables are typically connected through a **primary key (PK)** and a **foreign key (FK)**. To write accurate queries, an SQL author needs to distinguish between two concepts:

- **Relationship cardinality:** According to the data model, **how many** records in table B can a single record in table A link to? Common forms are **one-to-one (1:1)**, **one-to-many (1:N)**, and **many-to-many (N:N)**.
- **Result cardinality:** **How many rows** does a specific query return after `JOIN`, `ON` conditions, `WHERE` filters, aggregations, and other operations?

These two concepts are related, but they are **not identical**. A 1:N relationship does not mean every customer has exactly N orders, and joining a parent table with a child table does not necessarily return one row per parent record. If a customer has three orders, an `INNER JOIN` can produce **three rows** carrying the same customer ID.

Some common questions include:

1. Why does the `customers` table have four people, yet after `JOIN orders` only three people remain and there are four rows?
2. Why does using `LEFT JOIN` still return more rows than the left table?
3. Why does `COUNT(*)` return 1 for a customer who has no orders?
4. Why does the total amount double when joining the order-item details table?
5. When is `DISTINCT` business-appropriate, and when does it merely mask a join bug?

This lesson builds a small dataset to answer these questions one by one.

## 2. From Business Relationships to Tables and Constraints

Consider a sales system consisting of five tables:

| Table | Meaning | Primary key |
| --- | --- | --- |
| `customers` | Customers | `customer_id` |
| `customer_profiles` | Extended profiles; each customer has at most one profile | `customer_id` |
| `orders` | Orders; each order belongs to one customer | `order_id` |
| `products` | Products | `product_id` |
| `order_items` | Products appearing in each order | `(order_id, product_id)` |

Conceptual relationship diagram:

~~~text
customers                            customer_profiles
  customer_id (PK)     1 ------ 0..1 customer_id (PK, FK)
  customer_name                      city
         |
         | 1
         |
         | 0..N
         v
      orders
       order_id (PK)
       customer_id (FK)
       status, total_amount
         |
         | 1
         |
         | 0..N
         v
      order_items                        products
       order_id (PK, FK)       0..N -- 1 product_id (PK)
       product_id (PK, FK)                product_name
       quantity                          unit_price
~~~

Reading the diagram:

- One **customer** has **0 or 1 profile**; one profile belongs to exactly one customer.
- One **customer** has **0, 1, or many orders**; each order must belong to exactly one customer.
- One **order** can have multiple product line items; each line item belongs to exactly one order.
- One **product** can appear in multiple orders; each line item references only one product.
- Therefore, **orders ↔ products is an N:N relationship**, represented through the `order_items` table.

The `0..N` notation represents *what is possible under the current constraints*, not an assertion that the real business application actually allows completing an empty order. A rule like "every paid order must have at least one line item" usually requires transaction logic or additional design.

### Creating the Practice Tables

The examples use standard SQL syntax that runs almost directly on PostgreSQL and can be slightly adjusted for MySQL, SQL Server, or SQLite.

~~~sql
CREATE TABLE customers (
    customer_id   INTEGER PRIMARY KEY,
    customer_name VARCHAR(80) NOT NULL
);

CREATE TABLE customer_profiles (
    customer_id INTEGER PRIMARY KEY,
    city        VARCHAR(80) NOT NULL,
    CONSTRAINT fk_profile_customer
        FOREIGN KEY (customer_id)
        REFERENCES customers (customer_id)
);

CREATE TABLE orders (
    order_id     INTEGER PRIMARY KEY,
    customer_id  INTEGER NOT NULL,
    status       VARCHAR(20) NOT NULL,
    total_amount DECIMAL(12, 2) NOT NULL,
    CONSTRAINT fk_order_customer
        FOREIGN KEY (customer_id)
        REFERENCES customers (customer_id),
    CONSTRAINT chk_total_amount
        CHECK (total_amount >= 0)
);

CREATE TABLE products (
    product_id   INTEGER PRIMARY KEY,
    product_name VARCHAR(80) NOT NULL,
    unit_price   DECIMAL(12, 2) NOT NULL
);

CREATE TABLE order_items (
    order_id   INTEGER NOT NULL,
    product_id INTEGER NOT NULL,
    quantity   INTEGER NOT NULL,
    PRIMARY KEY (order_id, product_id),
    CONSTRAINT fk_item_order
        FOREIGN KEY (order_id)
        REFERENCES orders (order_id),
    CONSTRAINT fk_item_product
        FOREIGN KEY (product_id)
        REFERENCES products (product_id),
    CONSTRAINT chk_quantity
        CHECK (quantity > 0)
);
~~~

In the `customer_profiles` table, `customer_id` is both the **primary key** and a **foreign key**. Because a primary key cannot have duplicates, one customer has at most one profile. This is the **shared primary key** pattern for a 1:1 relationship.

In the `orders` table, `customer_id` is `NOT NULL` and is a foreign key, **but has no `UNIQUE` constraint**, so multiple orders can reference the same customer. This is a 1:N relationship.

In the `order_items` table, the pair `(order_id, product_id)` is a composite primary key: a product cannot appear as **two separate rows** in the same order, yet it can still appear in many different orders. This junction table also stores `quantity`, known as an **attribute of the relationship**.

### Inserting Sample Data

~~~sql
INSERT INTO customers (customer_id, customer_name)
VALUES
    (1, 'An'),
    (2, 'Binh'),
    (3, 'Chi'),
    (4, 'Dung');

INSERT INTO customer_profiles (customer_id, city)
VALUES
    (1, 'Ha Noi'),
    (3, 'Da Nang'),
    (4, 'Hue');

INSERT INTO orders (order_id, customer_id, status, total_amount)
VALUES
    (101, 1, 'PAID',    130000.00),
    (102, 1, 'PAID',    800000.00),
    (103, 2, 'PENDING',  50000.00),
    (104, 4, 'PAID',   1000000.00);

INSERT INTO products (product_id, product_name, unit_price)
VALUES
    (10, 'So tay',   50000.00),
    (20, 'But bi',   10000.00),
    (30, 'Ban phim', 750000.00),
    (40, 'Chuot',    250000.00),
    (50, 'May in',  1500000.00);

INSERT INTO order_items (order_id, product_id, quantity)
VALUES
    (101, 10, 2),
    (101, 20, 3),
    (102, 10, 1),
    (102, 30, 1),
    (103, 20, 5),
    (104, 30, 1),
    (104, 40, 1);
~~~

Row counts to keep in mind:

| Table | Row count | Notable details |
| --- | ---: | --- |
| `customers` | 4 | An, Binh, Chi, Dung |
| `customer_profiles` | 3 | Binh does not have a profile yet |
| `orders` | 4 | An has 2 orders; Chi has no orders |
| `products` | 5 | May in has never appeared in any order |
| `order_items` | 7 | Orders 101, 102, 104 have 2 lines; order 103 has 1 line |

In this example, `orders.total_amount` is the recorded total amount for the order. The values were chosen to be consistent with the sample prices and quantities, though in a real system a product's current price may differ from its price at the time the order was placed. For historical analysis, the unit price at the time of transaction should be stored on the order line if required by the business.

## 3. One-to-One Relationship (1:1): At Most One Matching Row on Each Side

### 3.1. Representing It with a Unique Foreign Key

The `customers → customer_profiles` relationship is:

~~~text
Customer 1 (An)   ───── Profile 1 (Ha Noi)
Customer 2 (Binh) ───── [no profile yet]
Customer 3 (Chi)  ───── Profile 3 (Da Nang)
Customer 4 (Dung) ───── Profile 4 (Hue)
~~~

Having `customer_profiles.customer_id` as a `PRIMARY KEY` guarantees that **one customer cannot have two profiles**. The foreign key guarantees that a profile cannot point to a non-existent customer. However, the schema **does not force every customer to have a profile**: Binh is completely valid without a `customer_profiles` record.

It is important to distinguish:

- **1:0..1:** each customer has 0 or 1 profile, as in this example.
- **Mandatory 1:1 on both sides:** each customer must also have a profile and vice versa. A unique foreign key in one table **does not by itself enforce** that the customer side must have a corresponding record. Enforcing both sides requires appropriate design and write workflows, or a different data model.

### 3.2. INNER JOIN: Only Pairs Present in Both Tables

~~~sql
SELECT
    c.customer_id,
    c.customer_name,
    p.city
FROM customers AS c
INNER JOIN customer_profiles AS p
    ON p.customer_id = c.customer_id
ORDER BY c.customer_id;
~~~

| customer_id | customer_name | city |
| ---: | --- | --- |
| 1 | An | Ha Noi |
| 3 | Chi | Da Nang |
| 4 | Dung | Hue |

**Result cardinality: 3 rows.** Binh has no profile, so there is no matching pair and Binh is excluded from the `INNER JOIN`.

With a properly constrained 1:1 relationship, each row on the customer side produces **at most one matching pair**. Thus, this join cannot increase the row count beyond the four customer rows simply by pairing with profiles. However, it can **reduce** the row count because of customers without profiles.

### 3.3. LEFT JOIN: Keeping Customers Without a Profile

~~~sql
SELECT
    c.customer_id,
    c.customer_name,
    p.city
FROM customers AS c
LEFT JOIN customer_profiles AS p
    ON p.customer_id = c.customer_id
ORDER BY c.customer_id;
~~~

| customer_id | customer_name | city |
| ---: | --- | --- |
| 1 | An | Ha Noi |
| 2 | Binh | NULL |
| 3 | Chi | Da Nang |
| 4 | Dung | Hue |

**Result cardinality: 4 rows.** `LEFT JOIN` preserves every customer; in Binh's row, the columns from the profile side have `NULL` values because there is no matching record.

A query to find customers **without a profile**:

~~~sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
LEFT JOIN customer_profiles AS p
    ON p.customer_id = c.customer_id
WHERE p.customer_id IS NULL
ORDER BY c.customer_id;
-- 2, Binh
~~~

`p.customer_id` is a non-`NULL` primary key in real profile records, so the `IS NULL` condition here identifies unmatched rows on the right side. An equivalent pattern in intent is typically `NOT EXISTS`.

## 4. One-to-Many Relationship (1:N): Parent Rows Can Repeat in the Result

### 4.1. One Customer Has Many Orders

~~~text
An   (customer_id = 1) ──► 101
                         └─► 102
Binh (customer_id = 2) ──► 103
Chi  (customer_id = 3) ──► [no orders]
Dung (customer_id = 4) ──► 104
~~~

Each order has only one `customer_id`, but a customer ID can appear in multiple rows of the `orders` table. Placing a `FOREIGN KEY` ensures valid referenced values; it **does not limit the number of orders per customer**.

### 4.2. INNER JOIN: One Row per Customer–Order Pair

~~~sql
SELECT
    c.customer_id,
    c.customer_name,
    o.order_id,
    o.status
FROM customers AS c
JOIN orders AS o
    ON o.customer_id = c.customer_id
ORDER BY c.customer_id, o.order_id;
~~~

| customer_id | customer_name | order_id | status |
| ---: | --- | ---: | --- |
| 1 | An | 101 | PAID |
| 1 | An | 102 | PAID |
| 2 | Binh | 103 | PENDING |
| 4 | Dung | 104 | PAID |

**Result cardinality: 4 rows**, even though there are only **3 distinct customers** in the result.

- An appears twice because An has two orders.
- Binh and Dung each appear once.
- Chi does not appear because Chi has no orders.

This is **not erroneously duplicated data**: each row has a different `order_id` and represents a real customer–order relationship.

### 4.3. LEFT JOIN Does Not Mean "Exactly One Row per Customer"

~~~sql
SELECT
    c.customer_id,
    c.customer_name,
    o.order_id
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
ORDER BY c.customer_id, o.order_id;
~~~

| customer_id | customer_name | order_id |
| ---: | --- | ---: |
| 1 | An | 101 |
| 1 | An | 102 |
| 2 | Binh | 103 |
| 3 | Chi | NULL |
| 4 | Dung | 104 |

**Result cardinality: 5 rows**, which is greater than the 4 customers.

`LEFT JOIN` guarantees that each row on the left is preserved in **at least one output row** before subsequent filters are applied. If a customer has two orders, that customer still produces two output rows; if the customer has no orders, it produces one extra row with `NULL` in the order columns.

### 4.4. Counting Orders per Customer Correctly

A different goal is **exactly one result row per customer**, along with the order count. In that case, you must **group**:

~~~sql
SELECT
    c.customer_id,
    c.customer_name,
    COUNT(o.order_id) AS order_count
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
GROUP BY c.customer_id, c.customer_name
ORDER BY c.customer_id;
~~~

| customer_id | customer_name | order_count |
| ---: | --- | ---: |
| 1 | An | 2 |
| 2 | Binh | 1 |
| 3 | Chi | 0 |
| 4 | Dung | 1 |

**Why `COUNT(o.order_id)` instead of `COUNT(*)`?**

For Chi, `LEFT JOIN` produces **one row with `o.order_id = NULL`**:

- `COUNT(*)` counts result rows, so it returns **1**.
- `COUNT(o.order_id)` only counts **non-`NULL`** `order_id` values, so it returns **0**.

When counting records on the right side in a `LEFT JOIN`, count **a non-`NULL` column of the actual right-side record**, usually the primary key.

## 5. Many-to-Many Relationship (N:N): A Junction Table Is Required

One order can contain multiple products; one product can appear in multiple orders. If you only put a single `product_id` into `orders`, each order would be restricted to at most one product. If you put a list of product IDs as a string like `'10,20,30'` in one cell, querying, constraining, and updating become difficult.

Standard relational design uses a **junction table** `order_items`:

~~~text
orders          order_items               products
  101 ──────► (101, 10, 2) ───────────► 10: So tay
       └────► (101, 20, 3) ───────────► 20: But bi

  102 ──────► (102, 10, 1) ───────────► 10: So tay
       └────► (102, 30, 1) ───────────► 30: Ban phim

  103 ──────► (103, 20, 5) ───────────► 20: But bi

  104 ──────► (104, 30, 1) ───────────► 30: Ban phim
       └────► (104, 40, 1) ───────────► 40: Chuot

  No order    ────────────────────────► 50: May in
~~~

Two 1:N relationships with the junction table form an N:N relationship:

~~~text
orders 1 ─── 0..N order_items N..0 ─── 1 products
                 ↑
      each row: one order + one product
~~~

The composite primary key `(order_id, product_id)` prevents two lines for the same product in the same order. It **does not** prevent a product from appearing in multiple orders, because `order_id` differs.

### 5.1. Joining Three Tables Produces One Row per Order Line

~~~sql
SELECT
    o.order_id,
    p.product_id,
    p.product_name,
    oi.quantity
FROM orders AS o
JOIN order_items AS oi
    ON oi.order_id = o.order_id
JOIN products AS p
    ON p.product_id = oi.product_id
ORDER BY o.order_id, p.product_id;
~~~

| order_id | product_id | product_name | quantity |
| ---: | ---: | --- | ---: |
| 101 | 10 | So tay | 2 |
| 101 | 20 | But bi | 3 |
| 102 | 10 | So tay | 1 |
| 102 | 30 | Ban phim | 1 |
| 103 | 20 | But bi | 5 |
| 104 | 30 | Ban phim | 1 |
| 104 | 40 | Chuot | 1 |

**Result cardinality: 7 rows** — equal to the number of rows in `order_items`, because each line has a corresponding order and product under valid foreign keys.

It is neither `4 orders + 5 products = 9 rows`, nor `4 × 5 = 20 rows`. The number of joined rows depends on **how many pairs actually satisfy the join conditions**.

### 5.2. Customers Buying Products: A Customer Can Buy the Same Type Twice

Joining `customers` as well:

~~~sql
SELECT
    c.customer_id,
    c.customer_name,
    o.order_id,
    p.product_id,
    p.product_name
FROM customers AS c
JOIN orders AS o
    ON o.customer_id = c.customer_id
JOIN order_items AS oi
    ON oi.order_id = o.order_id
JOIN products AS p
    ON p.product_id = oi.product_id
ORDER BY c.customer_id, o.order_id, p.product_id;
~~~

The query returns **7 rows**, one row per **order line**. An bought `So tay` in both order 101 and order 102, so the pair `(An, So tay)` appears twice. This is correct if the question is **"each time a customer ordered a product, in which order was it?"**

If the question changes to **"which distinct product types has each customer ever bought?"**, you need to deduplicate **customer–product pairs**:

~~~sql
SELECT DISTINCT
    c.customer_id,
    c.customer_name,
    p.product_id,
    p.product_name
FROM customers AS c
JOIN orders AS o
    ON o.customer_id = c.customer_id
JOIN order_items AS oi
    ON oi.order_id = o.order_id
JOIN products AS p
    ON p.product_id = oi.product_id
ORDER BY c.customer_id, p.product_id;
~~~

The result has **6 distinct customer–product pairs**:

| customer_id | customer_name | product_id | product_name |
| ---: | --- | ---: | --- |
| 1 | An | 10 | So tay |
| 1 | An | 20 | But bi |
| 1 | An | 30 | Ban phim |
| 2 | Binh | 20 | But bi |
| 4 | Dung | 30 | Ban phim |
| 4 | Dung | 40 | Chuot |

Here, `DISTINCT` is **business-appropriate** because the question only cares about the set of product types each customer has purchased, not how many orders each product appeared in.

### 5.3. If Purchase Quantity Is Needed, Do Not Just Use DISTINCT

For An, `So tay` was purchased for a total of **3 units**: 2 in order 101 and 1 in order 102. A query using only `DISTINCT` would lose the per-order quantity information.

To aggregate quantities by product type and customer:

~~~sql
SELECT
    c.customer_id,
    c.customer_name,
    p.product_id,
    p.product_name,
    SUM(oi.quantity) AS total_units
FROM customers AS c
JOIN orders AS o
    ON o.customer_id = c.customer_id
JOIN order_items AS oi
    ON oi.order_id = o.order_id
JOIN products AS p
    ON p.product_id = oi.product_id
GROUP BY
    c.customer_id,
    c.customer_name,
    p.product_id,
    p.product_name
ORDER BY c.customer_id, p.product_id;
~~~

The result still has **6 rows**, but the `total_units` column shows the purchased quantity:

| Customer | Product | total_units |
| --- | --- | ---: |
| An | So tay | 3 |
| An | But bi | 3 |
| An | Ban phim | 1 |
| Binh | But bi | 5 |
| Dung | Ban phim | 1 |
| Dung | Chuot | 1 |

Every query should begin by determining **"what does one result row represent?"**: a customer, an order, an order line, a customer–product pair, or an aggregated group?

## 6. Result Cardinality of JOIN: Exact Counting Rules

### 6.1. INNER JOIN Counts Matching Row Pairs, Not the Sum of Two Tables

Consider:

~~~sql
SELECT ...
FROM A
INNER JOIN B ON <condition>;
~~~

Each row pair `(a, b)` that satisfies the `ON` condition produces one result row. If a row in A matches **3 rows in B**, it produces **3 rows**. If it matches none, it produces **0 rows**.

For a fixed table A, let `m(a)` be the number of rows in B matching row `a`; then:

~~~text
Row count of A INNER JOIN B = sum of m(a), across all rows a in A.
~~~

Example `customers INNER JOIN orders`:

| Customer | Matching orders `m(a)` | Rows contributed |
| --- | ---: | ---: |
| An | 2 | 2 |
| Binh | 1 | 1 |
| Chi | 0 | 0 |
| Dung | 1 | 1 |
| **Total** | **4** | **4** |

If the `ON` condition is an equality on a foreign key pointing to a unique primary key, **each child row matches at most one parent row**. When the FK is enforced, non-`NULL`, and no filter drops parents, joining from child to parent typically preserves **the exact number of child rows**. Joining from parent to child, however, can multiply rows.

### 6.2. LEFT JOIN Counts at Least One Row per Left Row

In `A LEFT JOIN B`, a row in A matching `m(a)` rows in B contributes:

- `m(a)` rows if `m(a) > 0`;
- **1 row with `NULL` on the right side** if `m(a) = 0`.

This can be expressed as:

~~~text
Row count of A LEFT JOIN B = sum of max(1, m(a)), across all a in A.
~~~

Applying this to `customers LEFT JOIN orders`:

| Customer | `m(a)` | Rows contributed |
| --- | ---: | ---: |
| An | 2 | 2 |
| Binh | 1 | 1 |
| Chi | 0 | 1 |
| Dung | 1 | 1 |
| **Total** | **4** | **5** |

**Important:** this is the row count **before `WHERE` filter conditions placed outside the JOIN**. A subsequent `WHERE` clause can still eliminate rows preserved by `LEFT JOIN`.

### 6.3. With Multiple JOINs, Row Counts Can Grow at Each Step

When chaining joins:

~~~sql
SELECT
    c.customer_id,
    o.order_id,
    oi.product_id
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
LEFT JOIN order_items AS oi
    ON oi.order_id = o.order_id
ORDER BY c.customer_id, o.order_id, oi.product_id;
~~~

The output has **8 rows**:

- An: order 101 has 2 lines, order 102 has 2 lines → **4 rows**.
- Binh: order 103 has 1 line → **1 row**.
- Chi: no orders → **1 `NULL` row**.
- Dung: order 104 has 2 lines → **2 rows**.

Total `4 + 1 + 1 + 2 = 8`. This is a clear example that **two `LEFT JOIN`s can make the result cardinality larger than both the base table and the orders table**.

In SQL with multiple independent 1:N relationships, each JOIN can further multiply combinations. Avoid predicting row counts solely from the number of tables involved.

### 6.4. CROSS JOIN: Cartesian Product

~~~sql
SELECT c.customer_id, o.order_id
FROM customers AS c
CROSS JOIN orders AS o
ORDER BY c.customer_id, o.order_id;
~~~

`customers` has 4 rows and `orders` has 4 rows; `CROSS JOIN` produces **4 × 4 = 16 rows**. Every customer is paired with every order, **without checking** `o.customer_id = c.customer_id`.

`CROSS JOIN` is valid when you intentionally want all combinations (for example, all dates × all branches), but it is a common cause of queries returning far too many rows when an author forgets a join condition or accidentally writes an unconstrained join.

## 7. Placement of Conditions in ON vs. WHERE Strongly Affects Results

For a simple `INNER JOIN`, moving an appropriate filter condition between `ON` and `WHERE` usually keeps the same logical result. For **`LEFT JOIN`**, these two placements have different meanings.

### 7.1. Filtering in ON: Still Keeps Every Customer

To display all customers along with their **paid** orders if any exist:

~~~sql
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
~~~

| Customer | order_id | status |
| --- | ---: | --- |
| An | 101 | PAID |
| An | 102 | PAID |
| Binh | NULL | NULL |
| Chi | NULL | NULL |
| Dung | 104 | PAID |

**5 rows.** Binh has order 103 but no `PAID` order, so in this join Binh is treated as **having no right-side row matching the `ON` condition**, and is still preserved.

### 7.2. Filtering in WHERE: Drops Customers Without PAID Orders

~~~sql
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
~~~

The query returns only **3 rows**: `(An, 101)`, `(An, 102)`, `(Dung, 104)`.

Because `o.status` is `NULL` in rows without orders, `o.status = 'PAID'` evaluates to `UNKNOWN`, and `WHERE` eliminates them. On this dataset, the result is equivalent to an `INNER JOIN` of `PAID` orders.

If the goal is to **count the number of PAID orders for every customer**, place the condition in `ON` and use `COUNT(o.order_id)`:

~~~sql
SELECT
    c.customer_id,
    c.customer_name,
    COUNT(o.order_id) AS paid_order_count
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
   AND o.status = 'PAID'
GROUP BY c.customer_id, c.customer_name
ORDER BY c.customer_id;
~~~

Result: An **2**, Binh **0**, Chi **0**, Dung **1**.

Do not arbitrarily substitute `WHERE o.status = 'PAID' OR o.order_id IS NULL` to "keep customers without orders": a customer who **only has PENDING orders** like Binh will not have a row with `o.order_id IS NULL` in the unfiltered join, so Binh would still be dropped. To keep every customer, the condition selecting qualifying orders should live in `ON` or in a pre-filtered source.

## 8. Major Pitfall: Sums and Counts Multiplied After a JOIN

### 8.1. Counting Orders in a Join That Includes Order Lines

Consider this SQL query:

~~~sql
SELECT
    c.customer_id,
    COUNT(o.order_id) AS order_count
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
LEFT JOIN order_items AS oi
    ON oi.order_id = o.order_id
GROUP BY c.customer_id
ORDER BY c.customer_id;
~~~

The resulting `order_count` is **inflated** for customers whose orders have multiple lines:

| customer_id | COUNT(o.order_id) | Actual orders |
| ---: | ---: | ---: |
| 1 | 4 | 2 |
| 2 | 1 | 1 |
| 3 | 0 | 0 |
| 4 | 2 | 1 |

Because `o.order_id` repeats **for each row of `order_items`**, `COUNT(o.order_id)` is counting **joined rows**, no longer distinct orders.

When you still need to join the details table, you can count as follows:

~~~sql
SELECT
    c.customer_id,
    c.customer_name,
    COUNT(DISTINCT o.order_id) AS order_count,
    COUNT(oi.product_id) AS item_line_count
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
LEFT JOIN order_items AS oi
    ON oi.order_id = o.order_id
GROUP BY c.customer_id, c.customer_name
ORDER BY c.customer_id;
~~~

| Customer | order_count | item_line_count |
| --- | ---: | ---: |
| An | 2 | 4 |
| Binh | 1 | 1 |
| Chi | 0 | 0 |
| Dung | 1 | 2 |

`COUNT(DISTINCT o.order_id)` counts **distinct orders**, whereas `COUNT(oi.product_id)` counts **order lines**. The two numbers answer two different questions.

`COUNT(DISTINCT ...)` is appropriate when you need the number of unique keys and may incur extra deduplication cost. It is not a universal fix for every aggregation.

### 8.2. SUM of a Parent Table Column Being Added Repeatedly

Actual total order amount:

~~~sql
SELECT SUM(total_amount) AS correct_total
FROM orders;
-- 1,980,000
~~~

Details:

| order_id | total_amount | Detail line count |
| ---: | ---: | ---: |
| 101 | 130000.00 | 2 |
| 102 | 800000.00 | 2 |
| 103 | 50000.00 | 1 |
| 104 | 1000000.00 | 2 |

If you join with `order_items` and then sum the column on the `orders` table:

~~~sql
-- WRONG if you want the total amount of each order counted exactly once.
SELECT SUM(o.total_amount) AS inflated_total
FROM orders AS o
JOIN order_items AS oi
    ON oi.order_id = o.order_id;
-- 3,910,000
~~~

Because `order_id = 101` appears in two detail lines, `130000` is added **twice**. The same happens to orders 102 and 104:

~~~text
130,000 × 2 + 800,000 × 2 + 50,000 × 1 + 1,000,000 × 2
= 3,910,000
~~~

This is **fanout**: a value on the "one" side is repeated when joined to the "many" side.

Do not "fix" it with:

~~~sql
-- NOT correct in general.
SELECT SUM(DISTINCT o.total_amount)
FROM orders AS o
JOIN order_items AS oi
    ON oi.order_id = o.order_id;
~~~

`SUM(DISTINCT o.total_amount)` deduplicates by **amount value**, not by **order ID**. If two different orders happen to have the same amount `130000`, that sum only adds `130000` once, dropping the value of a real order.

### 8.3. The Fix: Aggregate at the Right Grain

If you only need the total order amount, **do not join the order-lines table**:

~~~sql
SELECT SUM(total_amount) AS total_order_amount
FROM orders;
~~~

If you need one row per customer, aggregate first at the **customer–order** level:

~~~sql
SELECT
    c.customer_id,
    c.customer_name,
    COALESCE(SUM(o.total_amount), 0) AS total_order_amount
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
GROUP BY c.customer_id, c.customer_name
ORDER BY c.customer_id;
~~~

| Customer | total_order_amount |
| --- | ---: |
| An | 930000.00 |
| Binh | 50000.00 |
| Chi | 0.00 |
| Dung | 1000000.00 |

If a report requires **both the total order amount and the number of product lines**, compute the two metrics in separate aggregated sources and then join back to customers:

~~~sql
WITH order_totals AS (
    SELECT
        customer_id,
        COUNT(*) AS order_count,
        SUM(total_amount) AS total_amount
    FROM orders
    GROUP BY customer_id
),
item_totals AS (
    SELECT
        o.customer_id,
        COUNT(*) AS item_line_count,
        SUM(oi.quantity) AS total_units
    FROM orders AS o
    JOIN order_items AS oi
        ON oi.order_id = o.order_id
    GROUP BY o.customer_id
)
SELECT
    c.customer_id,
    c.customer_name,
    COALESCE(ot.order_count, 0) AS order_count,
    COALESCE(ot.total_amount, 0) AS total_order_amount,
    COALESCE(it.item_line_count, 0) AS item_line_count,
    COALESCE(it.total_units, 0) AS total_units
FROM customers AS c
LEFT JOIN order_totals AS ot
    ON ot.customer_id = c.customer_id
LEFT JOIN item_totals AS it
    ON it.customer_id = c.customer_id
ORDER BY c.customer_id;
~~~

Each CTE returns **at most one row per customer** thanks to `GROUP BY customer_id`. When joining these two aggregated sets back to `customers`, an order no longer multiplies its total amount by its product lines.

Expected result:

| Customer | order_count | total_order_amount | item_line_count | total_units |
| --- | ---: | ---: | ---: | ---: |
| An | 2 | 930000.00 | 4 | 7 |
| Binh | 1 | 50000.00 | 1 | 5 |
| Chi | 0 | 0.00 | 0 | 0 |
| Dung | 1 | 1000000.00 | 2 | 2 |

**Grain principle:** before joining to compute sums, know **what one row of each source represents**. If one side is orders and the other is order lines, do not sum the order's monetary value after expanding it into multiple lines.

## 9. Two Independent One-to-Many Relationships Can Cross-Multiply

It is not only junction tables that increase row counts. If you join from a parent table to **two independent child sets**, the child combinations can multiply each other.

For example, intentionally self-joining `orders` twice to view every pair of An's orders:

~~~sql
SELECT
    c.customer_id,
    o1.order_id AS first_order,
    o2.order_id AS second_order
FROM customers AS c
JOIN orders AS o1
    ON o1.customer_id = c.customer_id
JOIN orders AS o2
    ON o2.customer_id = c.customer_id
WHERE c.customer_id = 1
ORDER BY o1.order_id, o2.order_id;
~~~

An has two orders: 101 and 102. The result has **2 × 2 = 4 rows**:

| customer_id | first_order | second_order |
| ---: | ---: | ---: |
| 1 | 101 | 101 |
| 1 | 101 | 102 |
| 1 | 102 | 101 |
| 1 | 102 | 102 |

If the goal is to form **pairs of two distinct orders, unordered**, add a constraint:

~~~sql
WHERE c.customer_id = 1
  AND o1.order_id < o2.order_id
~~~

Then only the pair `(101, 102)` remains.

In real-world reporting, a similar bug occurs when simultaneously joining **orders**, **addresses**, **payments**, **tickets**, or other child tables that share the same customer without handling the grain properly. If a customer has 3 orders and 2 addresses, independent joins can produce **6 combinations**, unintentionally multiplying `SUM`/`COUNT` metrics.

## 10. Ways to Get "One Row per Entity" Without Exploding Row Counts

### 10.1. EXISTS: Asking "Is There at Least One Related Record?"

If you only need **the list of customers with a `PAID` order**, without individual order details:

~~~sql
SELECT
    c.customer_id,
    c.customer_name
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'PAID'
)
ORDER BY c.customer_id;
~~~

The result has **2 rows**: An and Dung. `EXISTS` checks **whether or not** a matching row exists; it does not produce two rows for An because An has two paid orders.

Writing `INNER JOIN orders` followed by `DISTINCT` can yield the same result on a small problem, but `EXISTS` usually expresses "at least one" more clearly and can be optimized by the DBMS as a *semi-join*.

### 10.2. NOT EXISTS: Finding Entities Without Related Records

~~~sql
SELECT
    c.customer_id,
    c.customer_name
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
)
ORDER BY c.customer_id;
-- 3, Chi
~~~

This pattern is suitable when the question is **no child record exists**, and no columns from the child record are needed. It also avoids certain `NOT IN` pitfalls when data contains `NULL`.

### 10.3. GROUP BY: One Row per Group

~~~sql
SELECT
    customer_id,
    COUNT(*) AS number_of_orders,
    SUM(total_amount) AS amount
FROM orders
GROUP BY customer_id
ORDER BY customer_id;
~~~

This query returns **3 rows**, one row for each customer **who has orders**. To keep customers with no orders, join this aggregated result to `customers` using `LEFT JOIN`.

### 10.4. ROW_NUMBER: Selecting One Child Record by Rule

If the requirement is "get the **order with the largest ID** for each customer", use a window function:

~~~sql
WITH ranked_orders AS (
    SELECT
        o.*,
        ROW_NUMBER() OVER (
            PARTITION BY o.customer_id
            ORDER BY o.order_id DESC
        ) AS rn
    FROM orders AS o
)
SELECT
    c.customer_id,
    c.customer_name,
    r.order_id,
    r.status
FROM customers AS c
LEFT JOIN ranked_orders AS r
    ON r.customer_id = c.customer_id
   AND r.rn = 1
ORDER BY c.customer_id;
~~~

The result has **4 rows**: An–102, Binh–103, Chi–`NULL`, Dung–104.

`ROW_NUMBER()` picks one record within each group according to the specified order. **The order with the largest ID is not necessarily the most recent order chronologically** in every system. If "most recent" is required, use the appropriate timestamp column and a unique tie-breaker, such as `ORDER BY ordered_at DESC, order_id DESC` when the schema includes `ordered_at`.

## 11. Data Constraints Determine the True Multiplicity of a Relationship

### 11.1. Primary Keys and UNIQUE Limit the Number of Matching Pairs

A primary key guarantees each key value identifies **at most one row** in the table. Therefore, when `orders.customer_id` points to `customers.customer_id`, each order matches at most one customer.

Adding `UNIQUE` to a `FOREIGN KEY` column can restrict the child side from 1:N to 1:0..1:

~~~sql
-- Example of a profile design with a separate primary key column:
CREATE TABLE customer_settings (
    settings_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL UNIQUE,
    language_code VARCHAR(10) NOT NULL,
    FOREIGN KEY (customer_id)
        REFERENCES customers (customer_id)
);
~~~

Here, each customer has at most one `customer_settings` record because `customer_id` is `UNIQUE`. If `UNIQUE` is omitted, multiple settings rows can point to the same customer, turning it into 1:N.

In practice, rules for handling `NULL` in `UNIQUE` columns differ across DBMSs. Using `NOT NULL`, for instance, avoids ambiguity about relationship participation.

### 11.2. Foreign Keys Do Not Automatically Create Child Data

A `FOREIGN KEY` ensures **valid referenced data** when the constraint is actually enforced by the DBMS. It **does not automatically generate** an order for every customer. Thus, Chi existing without any orders is normal.

A 1:N constraint does not state that every parent row must have at least one child. If the business requires it, write workflows or additional constraint mechanisms are needed; a simple FK only checks the reference direction from child to parent.

### 11.3. Wrong Join Keys or Missing Constraints Produce Unexpected Results

If a JOIN uses a **non-unique** column on the expected "one" side, the row count can grow unexpectedly. For instance, joining on customer name instead of a unique ID can mistakenly combine people who share the same name.

Design and use keys that are **stable and backed by constraints**, rather than relying solely on current sample data. Join conditions usually come from FK–PK pairs or candidate keys with `UNIQUE`.

You should also avoid writing:

~~~sql
-- Fails to state the relationship between orders and customers:
SELECT c.customer_name, o.order_id
FROM customers AS c
CROSS JOIN orders AS o;
~~~

just because the result contains both kinds of information. Columns appearing side by side in a row **do not mean the business relationship between them is valid**.

## 12. Estimated Cardinality and Query Performance

The DBMS must estimate row counts at each JOIN step to choose the join order, algorithm, and memory allocation. Execution plans typically include **estimated rows** and, in tools that support runtime profiling, **actual rows**.

In PostgreSQL, you can inspect an example with:

~~~sql
EXPLAIN
SELECT
    c.customer_id,
    o.order_id,
    oi.product_id
FROM customers AS c
JOIN orders AS o
    ON o.customer_id = c.customer_id
JOIN order_items AS oi
    ON oi.order_id = o.order_id;
~~~

Or measure it with:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    c.customer_id,
    o.order_id,
    oi.product_id
FROM customers AS c
JOIN orders AS o
    ON o.customer_id = c.customer_id
JOIN order_items AS oi
    ON oi.order_id = o.order_id;
~~~

`ANALYZE` actually executes the query. With `SELECT` this is read-only; with `INSERT`, `UPDATE`, or `DELETE` statements, be careful about side effects when analyzing execution.

If the optimizer misestimates multiplicity due to skewed data, correlated columns, or stale statistics, the JOIN plan may be inefficient. Regardless of optimization, the correct result still obeys the semantics of the JOIN conditions and filters.

Indexes are often helpful on join keys:

~~~sql
CREATE INDEX idx_orders_customer_id
    ON orders (customer_id);

CREATE INDEX idx_items_product_id
    ON order_items (product_id);
~~~

`order_items` already has the composite primary key `(order_id, product_id)`; many DBMSs create a corresponding index for the primary key, which can assist lookups by `order_id`. However, queries traversing from **product_id** to `order_items` rows may benefit from an index leading with `product_id`.

**Not every DBMS automatically creates an index on a child table's FK column.** PostgreSQL does not create a separate index on `orders.customer_id` by default just because an FK exists; other engines have their own behaviors. Adding indexes should weigh data volume, selectivity, write overhead, and execution plans rather than being applied blindly everywhere.

## 13. Portability and Common Misconceptions

### 13.1. Basic JOIN Types

`INNER JOIN`, `LEFT JOIN`, `CROSS JOIN`, and `JOIN ... ON` syntax are widely supported across mainstream SQL systems. However, `RIGHT JOIN` and `FULL OUTER JOIN` are not uniformly supported across every DBMS or version.

The concept of multiplicity is dialect-independent: when a row matches N rows, `INNER JOIN` produces N pairs; when there is no match and `LEFT JOIN` is used, the left row is preserved according to the `NULL`-extended right-side rule.

### 13.2. NULL in Join Conditions

~~~sql
ON a.some_code = b.some_code
~~~

If one or both codes are `NULL`, the `=` comparison evaluates to `UNKNOWN`, **producing no matching pair**. If the business wants two `NULL` codes to be treated as a match, you may need a null-safe comparison such as `IS NOT DISTINCT FROM` or the equivalent expression in your DBMS.

Be careful, though: treating all rows with an unknown code as the same group can create **many spurious combinations**. FK/PK keys are usually designed to avoid this ambiguity using `NOT NULL` when a record must link to a parent.

### 13.3. LEFT JOIN Followed by WHERE May No Longer Preserve the Left Side

`LEFT JOIN` only preserves left-side rows during the **join step**. A subsequent `WHERE` condition inspecting a right-side column can drop those `NULL` rows. Therefore, "having a `LEFT JOIN`" does not prove the final result includes every customer.

### 13.4. Not Every Repeated Row Is a "Duplicate to Delete"

By default, SQL allows result rows to repeat on the selected columns, and a query can produce repeated values because of multiple distinct related records. For example:

~~~sql
SELECT c.customer_name
FROM customers AS c
JOIN orders AS o
    ON o.customer_id = c.customer_id
ORDER BY c.customer_name;
~~~

The name An appears **twice** because An has two orders. If the question is "one name per order", this is right. If the question is "names of customers who have orders", then `DISTINCT`, `EXISTS`, or aggregation may fit. Yet if you select only the name, **two different customers can also share the same name**; to deduplicate by **customer**, keep `customer_id` in the logic rather than looking only at display text.

### 13.5. Always Identify the Grain Before Fetching Data

Mental reference table:

| Business question | One result row represents | Appropriate query pattern |
| --- | --- | --- |
| Where is each customer's profile located? | Customer | `customers LEFT JOIN customer_profiles` |
| List each order and the person who placed it | Order | `orders JOIN customers` |
| List each line item in an order | Order line | `order_items JOIN orders JOIN products` |
| How many orders does each customer have? | Customer | `GROUP BY customer_id` or preaggregate |
| Which products has each customer ever bought? | Customer–product pair | `SELECT DISTINCT customer_id, product_id` |
| How many units of each product did each customer buy? | Customer–product pair | `SUM(quantity) GROUP BY ...` |
| Does the customer have a PAID order? | Customer | `EXISTS` |
| Which order with the largest ID does each customer have? | Customer | `ROW_NUMBER()` + filter to one row |

Before writing a JOIN, determine the **key that distinguishes one output row**. When tables are at different grains, aggregate or select a single record before joining to avoid multiplying metrics.

## 14. Practice Exercises

Use the full sample dataset from Section 2. If you modified the data while practicing, reinitialize it to compare results.

### Exercise 1 — Identify Relationships

Given the constraints:

~~~sql
customer_profiles.customer_id PRIMARY KEY
customer_profiles.customer_id REFERENCES customers(customer_id)

orders.customer_id NOT NULL
orders.customer_id REFERENCES customers(customer_id)

order_items PRIMARY KEY(order_id, product_id)
order_items.order_id REFERENCES orders(order_id)
order_items.product_id REFERENCES products(product_id)
~~~

Determine the relationship between:

1. `customers` and `customer_profiles`.
2. `customers` and `orders`.
3. `orders` and `products`.

**Answer hint:** (1) 1:0..1, because the referencing key in profiles is unique and a customer may lack a profile; (2) 1:0..N, because multiple orders can belong to the same customer; (3) N:N via `order_items`, implemented as two 1:N relationships.

### Exercise 2 — Predict Result Cardinality

Given the following joins (with no `WHERE` clause):

~~~sql
-- A
FROM customers c JOIN customer_profiles p
    ON p.customer_id = c.customer_id

-- B
FROM customers c LEFT JOIN customer_profiles p
    ON p.customer_id = c.customer_id

-- C
FROM customers c JOIN orders o
    ON o.customer_id = c.customer_id

-- D
FROM customers c LEFT JOIN orders o
    ON o.customer_id = c.customer_id

-- E
FROM orders o JOIN order_items oi
    ON oi.order_id = o.order_id

-- F
FROM products p LEFT JOIN order_items oi
    ON oi.product_id = p.product_id
~~~

**Answer:** A = **3**, B = **4**, C = **4**, D = **5**, E = **7**, F = **8**. For F, seven order lines match among the five products in the product–order-line relationship, and `May in` has not been purchased, so one row with `NULL` order-line columns is added.

### Exercise 3 — Count Orders and Order Lines Accurately

Write a query that returns one row per customer, with name, `order_count`, and `item_line_count`.

**Answer:**

~~~sql
SELECT
    c.customer_id,
    c.customer_name,
    COUNT(DISTINCT o.order_id) AS order_count,
    COUNT(oi.product_id) AS item_line_count
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
LEFT JOIN order_items AS oi
    ON oi.order_id = o.order_id
GROUP BY c.customer_id, c.customer_name
ORDER BY c.customer_id;
~~~

The results for An/Binh/Chi/Dung are `(2, 4)`, `(1, 1)`, `(0, 0)`, and `(1, 2)`, respectively.

### Exercise 4 — Fix an Inflated Sum

Analyze why:

~~~sql
SELECT SUM(o.total_amount)
FROM orders AS o
JOIN order_items AS oi
    ON oi.order_id = o.order_id;
~~~

returns **3,910,000** instead of **1,980,000**.

**Answer:** `total_amount` is a **once-per-order** value, whereas after the JOIN each order repeats according to the number of lines in `order_items`. To compute the total order amount, use `SUM(total_amount) FROM orders` directly, or preaggregate at the order/customer level before joining with other detail tables.

### Exercise 5 — Customers with at Least One Paid Order

Write a query that returns **only one row per customer** who has at least one `PAID` order, without using `DISTINCT` to hide repeated rows.

**Answer:**

~~~sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'PAID'
)
ORDER BY c.customer_id;
~~~

The result is An and Dung.

### Exercise 6 — Understand How ON Differs from WHERE in LEFT JOIN

Compare these two queries:

~~~sql
-- A
SELECT c.customer_id, o.order_id
FROM customers c
LEFT JOIN orders o
    ON o.customer_id = c.customer_id
   AND o.status = 'PAID';

-- B
SELECT c.customer_id, o.order_id
FROM customers c
LEFT JOIN orders o
    ON o.customer_id = c.customer_id
WHERE o.status = 'PAID';
~~~

**Answer:** A returns **5 rows**, keeping both Binh and Chi as having no PAID orders. B returns **3 rows**, excluding Binh and Chi because `WHERE` only keeps rows where `o.status = 'PAID'` is TRUE.

### Exercise 7 — Which Products Has Each Customer Ever Bought?

Write a query returning one row for each `(customer_id, product_id)` pair, without including individual order information. How many rows are returned?

**Hint:**

~~~sql
SELECT DISTINCT
    c.customer_id,
    p.product_id,
    p.product_name
FROM customers c
JOIN orders o ON o.customer_id = c.customer_id
JOIN order_items oi ON oi.order_id = o.order_id
JOIN products p ON p.product_id = oi.product_id
ORDER BY c.customer_id, p.product_id;
~~~

**Answer:** **6 rows**. An bought `So tay` in two orders, but the customer–product pair produces only one row.

### Exercise 8 — Find Products That Have Not Appeared in Any Order

Use `NOT EXISTS` or `LEFT JOIN ... IS NULL` to find products with no `order_items` rows.

**Suggested answer:**

~~~sql
SELECT p.product_id, p.product_name
FROM products AS p
WHERE NOT EXISTS (
    SELECT 1
    FROM order_items AS oi
    WHERE oi.product_id = p.product_id
)
ORDER BY p.product_id;
~~~

Result: `(50, 'May in')`.

### Exercise 9 — Self-Joining a 1:N Table

Why does the following join return four rows for customer An?

~~~sql
SELECT o1.order_id, o2.order_id
FROM orders o1
JOIN orders o2 ON o2.customer_id = o1.customer_id
WHERE o1.customer_id = 1;
~~~

**Answer:** An has two orders under alias `o1` and two orders under alias `o2`, yielding **2 × 2 = 4 pairs**. If you only want one pair of two different orders, add `o1.order_id < o2.order_id`; then only one pair `(101, 102)` remains.

## 15. Conclusion

**One-to-one, one-to-many, and many-to-many** describe **how many records can link** between tables. They are implemented using primary keys, foreign keys, `UNIQUE` constraints, and junction tables. When writing a `JOIN`, **every pair of rows satisfying the join condition can produce a result row**; therefore, the post-JOIN row count depends on the actual data, multiplicity, JOIN type, and filters.

Keep four principles in mind:

1. **`INNER JOIN` keeps only matching pairs; `LEFT JOIN` keeps unmatched left rows but can still multiply rows.**
2. **`COUNT(*)`, `COUNT(column)`, and `COUNT(DISTINCT key)` count different things.**
3. **Compute sums at the right data grain**; do not sum parent table values after they have been multiplied by detail lines.
4. **Choose constructs based on the business question:** `EXISTS` for existence checks, `GROUP BY` for one row per group, `ROW_NUMBER()` for selecting a single child record, and `DISTINCT` when you genuinely want unique value pairs.

The question to ask before every join is: **"What entity should one result row represent, and how many rows in the other table will a single row in each table match?"** Answering these two questions helps predict result cardinality accurately, avoid flawed statistics, and design scalable queries.
