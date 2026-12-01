# Joining Multiple Tables and Identifying the Join Path

An order can relate to **customers**, **handling employees**, **departments**, **line items**, **products**, **product categories**, and **payments**. Information resides across multiple tables to reduce duplication and protect data relationships. To build a complete report, we must traverse those relationships using `JOIN`.

The challenge is not only remembering `INNER JOIN` or `LEFT JOIN` syntax. More importantly, it is **identifying the right join path**: which table is the starting point, which key columns connect two tables, which intermediate junction tables must be traversed, and how each join can **increase or decrease the row count**.

For example, from an order to a product category there is no direct relationship:

~~~text
orders --> order_items --> products --> categories
~~~

If you skip `order_items` or join on two columns that happen to share numeric values, the query can return wrong data without raising an error. If you also join the `payments` table when each order has multiple line items and multiple payments, the result can suffer **row multiplication**, making `COUNT` and `SUM` wrong.

This lesson belongs to **Database SQL → Table Joins**, focusing on mapping relationship diagrams, determining paths across multiple tables, preserving the right result scope, and controlling generated row counts. Practical examples use **PostgreSQL**; join-path design principles apply broadly across relational database systems.

## 1. Concepts: Keys, Relationships, and Join Paths

Picture each table as a **node** in a diagram, and each key-defined relationship as an **edge**:

~~~text
departments
    ^ 1
    | N
employees
    ^ 1
    | N (orders.employee_id can be NULL)
    |
customers 1 <-- N orders 1 --> N order_items N --> 1 products N --> 1 categories
                    |
                    1
                    |
                    N
                 payments
~~~

Arrows indicate the direction of **foreign key references** when reading from child table to parent table; `1` and `N` denote how many rows can relate on each side. The diagram depicts logical relationships, not a mandatory order in which SQL must be written.

| Concept | Meaning | Example in this lesson |
| --- | --- | --- |
| **Primary key** | Uniquely identifies a row | `customers.customer_id` |
| **Foreign key** | Child table value referencing a key in another table | `orders.customer_id` references `customers.customer_id` |
| **1–N relationship** | One parent row can relate to many child rows | One customer has many orders |
| **Junction/bridge table** | Stores linked pairs in an N–N relationship | `order_items` connects `orders` and `products` |
| **Join path** | Sequence of relationships traversed to gather needed data | `orders → order_items → products → categories` |
| **Grain** | What one result row represents | One order, one line item, or one payment |

**Identical column names do not prove two columns are related.** A valid join relies on the business model and declared keys, not merely on both tables having an `id` column.

## 2. Preparing an Eight-Table Practice Dataset

The examples below are designed to run in a **dedicated practice PostgreSQL database**. Run the setup script **once**, when tables named `lab_j180_*` do not yet exist. If you lack table-creation privileges, use an authorized sandbox database; do not run table-creation scripts on a production system.

### 2.1. Creating Parent and Catalog Tables

~~~sql
CREATE TABLE lab_j180_customers (
    customer_id INTEGER PRIMARY KEY,
    customer_name VARCHAR(80) NOT NULL
);

CREATE TABLE lab_j180_departments (
    department_id INTEGER PRIMARY KEY,
    department_name VARCHAR(80) NOT NULL
);

CREATE TABLE lab_j180_employees (
    employee_id INTEGER PRIMARY KEY,
    employee_name VARCHAR(80) NOT NULL,
    department_id INTEGER NOT NULL
        REFERENCES lab_j180_departments(department_id)
);

CREATE TABLE lab_j180_categories (
    category_id INTEGER PRIMARY KEY,
    category_name VARCHAR(80) NOT NULL
);

CREATE TABLE lab_j180_products (
    product_id INTEGER PRIMARY KEY,
    product_name VARCHAR(80) NOT NULL,
    category_id INTEGER NOT NULL
        REFERENCES lab_j180_categories(category_id)
);
~~~

### 2.2. Creating Orders, Line Items, and Payments

~~~sql
CREATE TABLE lab_j180_orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL
        REFERENCES lab_j180_customers(customer_id),
    employee_id INTEGER
        REFERENCES lab_j180_employees(employee_id),
    order_status VARCHAR(12) NOT NULL
        CHECK (order_status IN ('NEW', 'PAID')),
    ordered_on DATE NOT NULL
);

CREATE TABLE lab_j180_order_items (
    order_id INTEGER NOT NULL
        REFERENCES lab_j180_orders(order_id),
    product_id INTEGER NOT NULL
        REFERENCES lab_j180_products(product_id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0),
    PRIMARY KEY (order_id, product_id)
);

CREATE TABLE lab_j180_payments (
    payment_id INTEGER PRIMARY KEY,
    order_id INTEGER NOT NULL
        REFERENCES lab_j180_orders(order_id),
    amount NUMERIC(12, 2) NOT NULL CHECK (amount >= 0),
    payment_status VARCHAR(12) NOT NULL
        CHECK (payment_status IN ('SETTLED', 'PENDING'))
);
~~~

In `lab_j180_orders`, `employee_id` **is nullable**: an order may not be assigned to an employee yet. All other relationships in the sample data are enforced by foreign keys.

`lab_j180_order_items` has a **composite primary key** `(order_id, product_id)`. With this simple design, the same product appears at most once per order. Real commerce systems may use a separate `order_item_id` if multiple lines for the same product need different configurations, prices, or discounts.

### 2.3. Inserting Data

~~~sql
INSERT INTO lab_j180_customers (customer_id, customer_name)
VALUES
    (1, 'An'),
    (2, 'Binh'),
    (3, 'Chi'),
    (4, 'Dung');

INSERT INTO lab_j180_departments
    (department_id, department_name)
VALUES
    (10, 'Retail'),
    (20, 'Online'),
    (30, 'Logistics');

INSERT INTO lab_j180_employees
    (employee_id, employee_name, department_id)
VALUES
    (101, 'Mai', 10),
    (102, 'Nam', 20),
    (103, 'Linh', 20),
    (104, 'Phuong', 30);

INSERT INTO lab_j180_categories
    (category_id, category_name)
VALUES
    (1, 'Van phong pham'),
    (2, 'Phu kien'),
    (3, 'Dien tu');

INSERT INTO lab_j180_products
    (product_id, product_name, category_id)
VALUES
    (501, 'So tay', 1),
    (502, 'But', 1),
    (503, 'Ba lo', 2),
    (504, 'Chuot', 3);

INSERT INTO lab_j180_orders
    (order_id, customer_id, employee_id, order_status, ordered_on)
VALUES
    (1001, 1, 101,  'PAID', DATE '2026-10-01'),
    (1002, 1, 102,  'NEW',  DATE '2026-10-02'),
    (1003, 2, 102,  'PAID', DATE '2026-10-03'),
    (1004, 3, 103,  'PAID', DATE '2026-10-04'),
    (1005, 3, NULL, 'NEW',  DATE '2026-10-05');

INSERT INTO lab_j180_order_items
    (order_id, product_id, quantity, unit_price)
VALUES
    (1001, 501, 2, 100.00),
    (1001, 502, 3,  20.00),
    (1002, 503, 1, 300.00),
    (1003, 502, 5,  20.00),
    (1003, 503, 1, 300.00),
    (1004, 501, 1, 100.00);

INSERT INTO lab_j180_payments
    (payment_id, order_id, amount, payment_status)
VALUES
    (9001, 1001, 260.00, 'SETTLED'),
    (9002, 1003, 200.00, 'SETTLED'),
    (9003, 1003, 200.00, 'SETTLED'),
    (9004, 1004, 100.00, 'SETTLED');
~~~

Key facts in this dataset:

- There are **4 customers**, yet Dung (ID 4) **has no orders yet**.
- There are **5 orders**. Order 1005 has no assigned employee and no line items yet.
- There are **6 line items**; orders 1001 and 1003 each have two line items.
- There are **4 payments**; order 1003 specifically was paid in **two installments**.
- Product Chuot (ID 504) has no sales line items yet.
- Employee Phuong (ID 104) has not been assigned any orders.

Inspecting the orders set as a baseline:

~~~sql
SELECT order_id, customer_id, employee_id, order_status
FROM lab_j180_orders
ORDER BY order_id;
~~~

| order_id | customer_id | employee_id | order_status |
| ---: | ---: | ---: | --- |
| 1001 | 1 | 101 | PAID |
| 1002 | 1 | 102 | NEW |
| 1003 | 2 | 102 | PAID |
| 1004 | 3 | 103 | PAID |
| 1005 | 3 | `NULL` | NEW |

## 3. Process for Identifying the Join Path Before Writing JOIN

Suppose the requirement is: "For each order, display customer name, handling employee, and employee's department."

Do not write `JOIN` immediately. First:

1. **Choose the base table and result grain.** "For each order" → base table is `orders`, target is **one row per order**.
2. **List the required output fields.** `order_id` in `orders`; `customer_name` in `customers`; `employee_name` in `employees`; `department_name` in `departments`.
3. **Trace the path using known keys.** `orders.customer_id → customers.customer_id`; `orders.employee_id → employees.employee_id`; `employees.department_id → departments.department_id`.
4. **Identify mandatory vs. optional relationships.** Every order has a customer; however, order 1005 has no employee yet, so keeping that order requires `LEFT JOIN` to employees and departments.
5. **Check row-count impact at each join.** Targets `customers`, `employees`, and `departments` join via unique primary keys, so under `LEFT JOIN` or valid mandatory links they will not duplicate an order.
6. **Select explicit columns and assign aliases.** Write `o.customer_id = c.customer_id` clearly, never relying on unqualified column names like `id`.

In this example, the join path branches out in two directions from `orders`:

~~~text
                   orders o
                  /        \
       customer_id          employee_id
             |                   |
             v                   v
       customers c           employees e
                                 |
                             department_id
                                 |
                                 v
                            departments d
~~~

It does not have to follow **a single linear chain**. A multi-table query is often **a small join graph** branching from the base table.

## 4. Joining Four Tables to Retrieve Each Order's Data

~~~sql
SELECT
    o.order_id,
    c.customer_name,
    e.employee_name,
    d.department_name,
    o.order_status
FROM lab_j180_orders AS o
JOIN lab_j180_customers AS c
    ON c.customer_id = o.customer_id
LEFT JOIN lab_j180_employees AS e
    ON e.employee_id = o.employee_id
LEFT JOIN lab_j180_departments AS d
    ON d.department_id = e.department_id
ORDER BY o.order_id;
~~~

Result:

| order_id | customer_name | employee_name | department_name | order_status |
| ---: | --- | --- | --- | --- |
| 1001 | An | Mai | Retail | PAID |
| 1002 | An | Nam | Online | NEW |
| 1003 | Binh | Nam | Online | PAID |
| 1004 | Chi | Linh | Online | PAID |
| 1005 | Chi | `NULL` | `NULL` | NEW |

Explanation of each join:

- `orders o JOIN customers c`: every order in the sample data has a `customer_id` referencing an existing customer, so `INNER JOIN` fits when looking at valid orders.
- `LEFT JOIN employees e`: preserves order 1005 even though `employee_id IS NULL`.
- `LEFT JOIN departments d`: looks up the department via the assigned **employee**, rather than joining `orders` directly to `departments`, since orders has no `department_id`.
- `ORDER BY o.order_id`: specifies display order explicitly, avoiding assumptions about natural order.

Aliases `o`, `c`, `e`, and `d` exist only within the query's scope. They distinguish columns with matching names, such as `customer_id` or `department_id`.

### Why Must Joining Departments Also Use LEFT JOIN?

The following query **has a different meaning**:

~~~sql
SELECT o.order_id, e.employee_name, d.department_name
FROM lab_j180_orders AS o
LEFT JOIN lab_j180_employees AS e
    ON e.employee_id = o.employee_id
JOIN lab_j180_departments AS d
    ON d.department_id = e.department_id
ORDER BY o.order_id;
~~~

For order 1005, the first join preserves the order row with `e.department_id` equal to `NULL`. The subsequent `INNER JOIN departments` requires finding a matching department; no department matches `NULL`, so **order 1005 disappears**.

If the requirement is "orders that already have an employee and department", that result may be right. If the requirement is "all orders including unassigned ones", you must preserve the optional branch using `LEFT JOIN` (or an equivalent formulation).

## 5. How Can Each JOIN Change the Row Count?

One of the most important steps when joining multiple tables is checking **relationship cardinality**.

| Join edge | Cardinality in model | Impact when starting from the left |
| --- | --- | --- |
| `orders → customers` | N–1 | Each order finds at most one customer; no row multiplication |
| `orders → employees` | N–1, employee optional | `LEFT JOIN` keeps the order, padding employee columns with `NULL` if unmatched |
| `employees → departments` | N–1 | Each employee belongs to one department in the sample |
| `orders → order_items` | 1–N | One order can appear **multiple times** in the result |
| `order_items → products` | N–1 | Each line item points to one product |
| `products → categories` | N–1 | Each product belongs to one category |
| `orders → payments` | 1–N | One order can appear **multiple times** across payment records |

### 5.1. Joining Orders with Line Items

~~~sql
SELECT
    o.order_id,
    oi.product_id,
    oi.quantity,
    oi.unit_price
FROM lab_j180_orders AS o
JOIN lab_j180_order_items AS oi
    ON oi.order_id = o.order_id
ORDER BY o.order_id, oi.product_id;
~~~

| order_id | product_id | quantity | unit_price |
| ---: | ---: | ---: | ---: |
| 1001 | 501 | 2 | 100.00 |
| 1001 | 502 | 3 | 20.00 |
| 1002 | 503 | 1 | 300.00 |
| 1003 | 502 | 5 | 20.00 |
| 1003 | 503 | 1 | 300.00 |
| 1004 | 501 | 1 | 100.00 |

From the original **5 orders**, `INNER JOIN` with `order_items` returns **6 rows**, not 5. Orders 1001 and 1003 each appear twice because each has two products. Order 1005 has no line items, so it **does not appear** in `INNER JOIN`.

This is **not necessarily a bug**: if the report requires "each row represents a product in an order", six rows is the exact right answer. But if the report requires "each row represents an order", the result grain has changed and requires care when counting or summing.

### 5.2. Keeping Orders Without Line Items Using LEFT JOIN

~~~sql
SELECT
    o.order_id,
    oi.product_id,
    oi.quantity
FROM lab_j180_orders AS o
LEFT JOIN lab_j180_order_items AS oi
    ON oi.order_id = o.order_id
ORDER BY o.order_id, oi.product_id;
~~~

The result has **7 rows**: six rows with products and **one row for order 1005** with `oi.product_id IS NULL` and `oi.quantity IS NULL`.

Do not treat a `LEFT JOIN` row with `NULL` right-side columns as a real product. When counting products or line items, choose the right counting expression.

## 6. Traversing a Junction Table to Reach Products and Categories

Requirement: "List products in each order, along with the product's category."

Join path:

~~~text
orders o
   | o.order_id = oi.order_id
   v
order_items oi
   | oi.product_id = p.product_id
   v
products p
   | p.category_id = cat.category_id
   v
categories cat
~~~

Query:

~~~sql
SELECT
    o.order_id,
    p.product_name,
    cat.category_name,
    oi.quantity,
    oi.unit_price,
    oi.quantity * oi.unit_price AS line_total
FROM lab_j180_orders AS o
JOIN lab_j180_order_items AS oi
    ON oi.order_id = o.order_id
JOIN lab_j180_products AS p
    ON p.product_id = oi.product_id
JOIN lab_j180_categories AS cat
    ON cat.category_id = p.category_id
ORDER BY o.order_id, p.product_id;
~~~

Result:

| order_id | product_name | category_name | quantity | line_total |
| ---: | --- | --- | ---: | ---: |
| 1001 | So tay | Van phong pham | 2 | 200.00 |
| 1001 | But | Van phong pham | 3 | 60.00 |
| 1002 | Ba lo | Phu kien | 1 | 300.00 |
| 1003 | But | Van phong pham | 5 | 100.00 |
| 1003 | Ba lo | Phu kien | 1 | 300.00 |
| 1004 | So tay | Van phong pham | 1 | 100.00 |

Here `oi.quantity * oi.unit_price` uses the **unit price stored on the line item**, rather than pulling a current price from `products`. This is common practice for transactional data: price at purchase time should be preserved separately if catalog prices change later.

### 6.1. Why Not Join Orders Directly to Products on Matching IDs?

Both `orders.order_id` and `products.product_id` are integers, yet **they do not represent the same kind of entity**. A query like:

~~~sql
-- WRONG relationship: these IDs are not corresponding linking keys.
SELECT o.order_id, p.product_name
FROM lab_j180_orders AS o
JOIN lab_j180_products AS p
    ON o.order_id = p.product_id;
~~~

might return empty results on sample data, or accidentally match rows if numeric IDs happen to collide. It **does not answer** "which product is in which order". The valid path must go through `order_items` because that junction table holds **both `order_id` and `product_id`**.

## 7. Many-to-Many Relationships and Junction Tables

One order can contain multiple products; the same product can appear in multiple orders. Therefore, at the business-model level, `orders` and `products` have an **N–N** (*many-to-many*) relationship.

~~~text
orders 1 ---- N order_items N ---- 1 products
~~~

`order_items` is both a **junction table** and a holder of relationship attributes (`quantity`, `unit_price`). Its two foreign keys specify which order and which product each line item connects.

### 7.1. Finding Which Products Each Customer Has Bought

The join path traverses both orders and order items:

~~~sql
SELECT DISTINCT
    c.customer_id,
    c.customer_name,
    p.product_name
FROM lab_j180_customers AS c
JOIN lab_j180_orders AS o
    ON o.customer_id = c.customer_id
JOIN lab_j180_order_items AS oi
    ON oi.order_id = o.order_id
JOIN lab_j180_products AS p
    ON p.product_id = oi.product_id
ORDER BY c.customer_id, p.product_name;
~~~

The result yields these customer–product pairs:

| customer_id | customer_name | product_name |
| ---: | --- | --- |
| 1 | An | Ba lo |
| 1 | An | But |
| 1 | An | So tay |
| 2 | Binh | Ba lo |
| 2 | Binh | But |
| 3 | Chi | So tay |

`DISTINCT` means **each tuple of values in the SELECT list appears only once**. It fits when the question is "which product types has the customer ever bought?", regardless of how many times they bought them. If you need **purchase frequency** or **total quantity bought**, deduplicating with `DISTINCT` loses information and must be replaced by appropriate aggregation.

### 7.2. Finding Products with No Orders

The requirement starts from **all products**, including unsold ones. Thus, the base table should be `products` with a `LEFT JOIN` to `order_items`:

~~~sql
SELECT
    p.product_id,
    p.product_name
FROM lab_j180_products AS p
LEFT JOIN lab_j180_order_items AS oi
    ON oi.product_id = p.product_id
WHERE oi.order_id IS NULL
ORDER BY p.product_id;
~~~

The result is **Chuot (ID 504)**. `oi.order_id` is part of the composite primary key, so it can never be `NULL` on a real line item; when `LEFT JOIN` fails to match, it becomes `NULL` on the right side. Using a non-nullable key column to signal missing rows avoids confusion with other attributes that might legitimately allow `NULL`.

Another way to express this is `NOT EXISTS`:

~~~sql
SELECT p.product_id, p.product_name
FROM lab_j180_products AS p
WHERE NOT EXISTS (
    SELECT 1
    FROM lab_j180_order_items AS oi
    WHERE oi.product_id = p.product_id
)
ORDER BY p.product_id;
~~~

Both queries have the same meaning on the sample dataset. `NOT EXISTS` often expresses "no related record exists" naturally.

## 8. Choosing the Starting Point: Order Reports Differ from Customer Reports

If you start from `orders`, the list **cannot fabricate customers who have no orders**. To summarize every customer, including Dung who has bought nothing yet, start from `customers`:

~~~sql
SELECT
    c.customer_id,
    c.customer_name,
    COUNT(o.order_id) AS order_count
FROM lab_j180_customers AS c
LEFT JOIN lab_j180_orders AS o
    ON o.customer_id = c.customer_id
GROUP BY c.customer_id, c.customer_name
ORDER BY c.customer_id;
~~~

| customer_id | customer_name | order_count |
| ---: | --- | ---: |
| 1 | An | 2 |
| 2 | Binh | 1 |
| 3 | Chi | 2 |
| 4 | Dung | 0 |

Why use `COUNT(o.order_id)` instead of `COUNT(*)`? Under `LEFT JOIN`, Dung still gets **one joined result row** containing `o.order_id IS NULL`. `COUNT(*)` would count that row as 1, whereas `COUNT(o.order_id)` skips `NULL` and returns the right count of **0 orders**.

### 8.1. If You Also Join order_items, Row Counts Change Again

~~~sql
SELECT
    c.customer_id,
    c.customer_name,
    COUNT(o.order_id) AS counted_join_rows,
    COUNT(DISTINCT o.order_id) AS actual_order_count
FROM lab_j180_customers AS c
LEFT JOIN lab_j180_orders AS o
    ON o.customer_id = c.customer_id
LEFT JOIN lab_j180_order_items AS oi
    ON oi.order_id = o.order_id
GROUP BY c.customer_id, c.customer_name
ORDER BY c.customer_id;
~~~

| customer_id | counted_join_rows | actual_order_count |
| ---: | ---: | ---: |
| 1 | 3 | 2 |
| 2 | 2 | 1 |
| 3 | 2 | 2 |
| 4 | 0 | 0 |

Explanation:

- An has order 1001 with **two line items** and order 1002 with **one line item**, so `COUNT(o.order_id) = 3` even though An actually has **2 orders**.
- Binh has order 1003 with **two line items**, so `COUNT(o.order_id) = 2` despite actually having **1 order**.
- Chi has order 1004 with one line item and order 1005 with no line items: `LEFT JOIN` still preserves order 1005 once, so both counts return 2.
- Dung has no orders; `o.order_id` is `NULL`, so both counts return 0.

`COUNT(DISTINCT o.order_id)` can fix **order counting** in this style of query, yet it does not automatically fix every other calculation; in particular, **`SUM` over multiplied rows** can still be wrong. Do not treat `DISTINCT` as a universal cure for a poorly designed join path.

## 9. Row-Multiplication Trap When Joining Two Independent 1–N Relationships

This is a critical issue when joining **multiple tables**. One order has multiple line items and can also have multiple payments:

~~~text
         order_items (many lines)
                ^
                |
                1
              orders
                1
                |
                v
          payments (many payments)
~~~

Suppose you join both detail tables directly to orders:

~~~sql
SELECT
    o.order_id,
    oi.product_id,
    p.payment_id,
    oi.quantity * oi.unit_price AS item_value,
    p.amount AS payment_value
FROM lab_j180_orders AS o
JOIN lab_j180_order_items AS oi
    ON oi.order_id = o.order_id
JOIN lab_j180_payments AS p
    ON p.order_id = o.order_id
ORDER BY o.order_id, oi.product_id, p.payment_id;
~~~

Partial output:

| order_id | product_id | payment_id | item_value | payment_value |
| ---: | ---: | ---: | ---: | ---: |
| 1001 | 501 | 9001 | 200.00 | 260.00 |
| 1001 | 502 | 9001 | 60.00 | 260.00 |
| 1003 | 502 | 9002 | 100.00 | 200.00 |
| 1003 | 502 | 9003 | 100.00 | 200.00 |
| 1003 | 503 | 9002 | 300.00 | 200.00 |
| 1003 | 503 | 9003 | 300.00 | 200.00 |
| 1004 | 501 | 9004 | 100.00 | 100.00 |

Order 1003 has **2 line items × 2 payments = 4 rows after JOIN**. Order 1001 has **2 line items × 1 payment = 2 rows**, causing the 260 payment to appear twice.

This is not a syntax error. Both `ON` conditions join on the right foreign key; the issue is that **the result grain changes** when two independent 1–N branches expand simultaneously.

### 9.1. Consequences of Summing Directly

The following query easily produces a wrong report:

~~~sql
-- MAY DOUBLE-COUNT DUE TO ROW MULTIPLICATION BETWEEN ITEMS AND PAYMENTS.
SELECT
    o.order_id,
    SUM(oi.quantity * oi.unit_price) AS item_total_wrong,
    SUM(p.amount) AS paid_total_wrong
FROM lab_j180_orders AS o
JOIN lab_j180_order_items AS oi
    ON oi.order_id = o.order_id
JOIN lab_j180_payments AS p
    ON p.order_id = o.order_id
GROUP BY o.order_id
ORDER BY o.order_id;
~~~

| order_id | item_total_wrong | paid_total_wrong |
| ---: | ---: | ---: |
| 1001 | 260.00 | 520.00 |
| 1003 | 800.00 | 800.00 |
| 1004 | 100.00 | 100.00 |

The true values should be:

- Order 1001: **item total 260**, **payment total 260**.
- Order 1003: **item total 400**, **payment total 400**.
- Order 1004: **item total 100**, **payment total 100**.

For order 1001, the payment was doubled because there are two line items; for order 1003, **both totals** were doubled.

Note: `SUM(DISTINCT amount)` is **not** a proper fix here. Order 1003 has **two distinct payments of equal amount 200**; `SUM(DISTINCT p.amount)` would add 200 only once, losing a valid payment. You must fix the **join path or granularity**, not remove equal values by guesswork.

## 10. The Safe Pattern: Aggregate Each Branch Separately, Then Join

If a report requires **one row per order** with line-item total and payment total, first produce **one aggregated row per `order_id`** in each child table.

~~~sql
WITH item_totals AS (
    SELECT
        order_id,
        SUM(quantity * unit_price) AS item_total,
        COUNT(*) AS item_line_count
    FROM lab_j180_order_items
    GROUP BY order_id
),
payment_totals AS (
    SELECT
        order_id,
        SUM(amount) AS settled_total,
        COUNT(*) AS settled_payment_count
    FROM lab_j180_payments
    WHERE payment_status = 'SETTLED'
    GROUP BY order_id
)
SELECT
    o.order_id,
    c.customer_name,
    COALESCE(it.item_total, 0) AS item_total,
    COALESCE(pt.settled_total, 0) AS settled_total,
    COALESCE(it.item_line_count, 0) AS item_line_count,
    COALESCE(pt.settled_payment_count, 0) AS settled_payment_count
FROM lab_j180_orders AS o
JOIN lab_j180_customers AS c
    ON c.customer_id = o.customer_id
LEFT JOIN item_totals AS it
    ON it.order_id = o.order_id
LEFT JOIN payment_totals AS pt
    ON pt.order_id = o.order_id
ORDER BY o.order_id;
~~~

Result:

| order_id | customer_name | item_total | settled_total | item_line_count | settled_payment_count |
| ---: | --- | ---: | ---: | ---: | ---: |
| 1001 | An | 260.00 | 260.00 | 2 | 1 |
| 1002 | An | 300.00 | 0 | 1 | 0 |
| 1003 | Binh | 400.00 | 400.00 | 2 | 2 |
| 1004 | Chi | 100.00 | 100.00 | 1 | 1 |
| 1005 | Chi | 0 | 0 | 0 | 0 |

In this query:

1. `item_totals` has **at most one row per `order_id`**.
2. `payment_totals` also has **at most one row per `order_id`**, after keeping only `SETTLED` payments.
3. Joining both aggregated tables onto `orders` no longer multiplies line items with payments.
4. `LEFT JOIN` keeps orders without line items or payments yet.
5. `COALESCE(..., 0)` is a **display/calculation convention**: when no detail rows exist, the report treats the total as 0. If the business distinguishes "no data yet" from "actual zero amount", preserve `NULL` or add a status column.

Granularity diagram:

~~~text
order_items (6 rows)     --> GROUP BY order_id --> item_totals (4 orders)
                                                            |
                                                            v
orders (5 orders) -----------------------------------> 1 row / order
                                                            ^
                                                            |
payments (4 payments) -----> GROUP BY order_id --> payment_totals (3 orders)
~~~

This pattern applies to scenarios with two or more independent detail branches: orders–items–payments; students–grades–attendance; projects–tasks–time logs; customers–transactions–contacts.

### 10.1. Why Can't You Join Everything Directly and Expect GROUP BY to Fix It?

`GROUP BY o.order_id` after joining two 1–N tables merely groups **the already-multiplied rows** into one bucket. `SUM` still sees the repeated values. `GROUP BY` **does not automatically deduplicate** individual detail records semantically.

Ask: "How many rows **per root key** does each branch currently have?" If both branches have multiple rows, aggregate them separately or design the join at the exact data unit you intend to count before running final calculations.

## 11. INNER JOIN, LEFT JOIN, and Filter Placement

### 11.1. INNER JOIN Keeps Only Rows with a Matching Partner

Requirement: "customers who have orders", which can be written as:

~~~sql
SELECT DISTINCT
    c.customer_id,
    c.customer_name
FROM lab_j180_customers AS c
JOIN lab_j180_orders AS o
    ON o.customer_id = c.customer_id
ORDER BY c.customer_id;
~~~

The result is **An, Binh, Chi**. Dung has no orders and is excluded.

When the question is "customers **who have at least one** order", `EXISTS` is also a direct way to express it without generating one row per order:

~~~sql
SELECT c.customer_id, c.customer_name
FROM lab_j180_customers AS c
WHERE EXISTS (
    SELECT 1
    FROM lab_j180_orders AS o
    WHERE o.customer_id = c.customer_id
)
ORDER BY c.customer_id;
~~~

Both approaches return the same three customers on the sample dataset.

### 11.2. LEFT JOIN Preserves the Base Table Despite Missing Partners

Requirement: "all customers and their order IDs if any":

~~~sql
SELECT
    c.customer_id,
    c.customer_name,
    o.order_id
FROM lab_j180_customers AS c
LEFT JOIN lab_j180_orders AS o
    ON o.customer_id = c.customer_id
ORDER BY c.customer_id, o.order_id;
~~~

Dung appears **once with `o.order_id IS NULL`**. An and Chi appear twice because each has two orders; Binh appears once. Thus the query returns **6 rows** for **4 customers**.

`LEFT JOIN` does not mean the result always has exactly one row per left row; if the right side has multiple partners, the left row still repeats once per partner.

### 11.3. Placing Conditions in ON vs. WHERE Can Change the Result

Requirement: "every customer, counting each person's **`PAID` orders**":

~~~sql
SELECT
    c.customer_id,
    c.customer_name,
    COUNT(o.order_id) AS paid_order_count
FROM lab_j180_customers AS c
LEFT JOIN lab_j180_orders AS o
    ON o.customer_id = c.customer_id
   AND o.order_status = 'PAID'
GROUP BY c.customer_id, c.customer_name
ORDER BY c.customer_id;
~~~

Result:

| customer_id | customer_name | paid_order_count |
| ---: | --- | ---: |
| 1 | An | 1 |
| 2 | Binh | 1 |
| 3 | Chi | 1 |
| 4 | Dung | 0 |

If you move `o.order_status = 'PAID'` down into `WHERE`:

~~~sql
SELECT
    c.customer_id,
    c.customer_name,
    COUNT(o.order_id) AS paid_order_count
FROM lab_j180_customers AS c
LEFT JOIN lab_j180_orders AS o
    ON o.customer_id = c.customer_id
WHERE o.order_status = 'PAID'
GROUP BY c.customer_id, c.customer_name
ORDER BY c.customer_id;
~~~

Dung **disappears**, because unmatched rows have `o.order_status IS NULL`, making the `WHERE` condition not TRUE. When the requirement is to keep all customers, the `PAID` order filter should sit in `ON` or inside an appropriate conditional aggregation.

## 12. One Target Table May Have Multiple Join Paths

In a large model, there can be **multiple key-valid paths** that carry different **business meanings**. For instance, suppose a hypothetical `tickets` table has two foreign keys to `employees`:

~~~text
tickets.created_by_employee_id --> employees.employee_id
tickets.assigned_to_employee_id --> employees.employee_id
~~~

To retrieve both the **creator** and the **assignee** of a ticket, reference the employees table under **two different roles**:

~~~sql
-- Structural example; will not run without tickets/employees tables.
SELECT
    t.ticket_id,
    creator.employee_name AS creator_name,
    assignee.employee_name AS assignee_name
FROM tickets AS t
JOIN employees AS creator
    ON creator.employee_id = t.created_by_employee_id
LEFT JOIN employees AS assignee
    ON assignee.employee_id = t.assigned_to_employee_id;
~~~

The snippet above illustrates the model only and is **not part of the `lab_j180_*` dataset**. It shows that the same target table can be joined twice via two **different foreign keys**, and "creator" must not be swapped with "assignee".

Similarly, an e-commerce system may have `billing_address_id` and `shipping_address_id`, both referencing one addresses table. An auto-suggested join tool cannot tell whether you want the **billing address** or **shipping address** unless the requirement specifies it.

A good habit is writing down the **relationship role** in the requirement before writing `JOIN`. A "key-valid" join path can still be **wrong for the business question**.

## 13. When Foreign Keys Are Undeclared or Data Is Inconsistent

Foreign keys are strong evidence of relationships, yet not every database declares them completely. Legacy databases or analytics warehouses may have reference columns **by convention only**.

Before deciding on a join yourself, verify:

1. **Business identity:** which columns represent the same entity? Do `customer_id` columns in two tables share the same ID space or are they separate local IDs?
2. **Uniqueness:** does the target column have `PRIMARY KEY`/`UNIQUE`, or is it genuinely unique under verified rules?
3. **Optionality / missing links:** can the source key be `NULL` or point to a deleted row?
4. **Key scope:** is the column unique only **within a company/tenant**, or globally across the database? If the composite key is `(tenant_id, customer_id)`, joining on `customer_id` alone mismatches across tenants.
5. **Temporal semantics:** does the data represent historical state on the transaction date or current state? Joining to a current price table can corrupt historical reports.

### 13.1. Example of an Irreducible Composite Key

Suppose each tenant numbers its customers' `customer_id` starting from 1:

~~~sql
-- Illustrative example on two hypothetical tables.
SELECT
    o.tenant_id,
    o.order_id,
    c.customer_name
FROM tenant_orders AS o
JOIN tenant_customers AS c
    ON c.tenant_id = o.tenant_id
   AND c.customer_id = o.customer_id;
~~~

If you drop `c.tenant_id = o.tenant_id`, an order from tenant A can join to a customer sharing the same ID in tenant B. Multiple returned rows do not always mean "customer has many orders"; sometimes it signals **the join path omitted part of the key**.

### 13.2. Inspecting Foreign Key Metadata in PostgreSQL

You can inspect declared relationships with a metadata query (the example below covers **single-column foreign keys** in our practice dataset):

~~~sql
SELECT
    tc.table_name AS child_table,
    kcu.column_name AS child_column,
    ccu.table_name AS parent_table,
    ccu.column_name AS parent_column
FROM information_schema.table_constraints AS tc
JOIN information_schema.key_column_usage AS kcu
    ON kcu.constraint_catalog = tc.constraint_catalog
   AND kcu.constraint_schema = tc.constraint_schema
   AND kcu.constraint_name = tc.constraint_name
JOIN information_schema.constraint_column_usage AS ccu
    ON ccu.constraint_catalog = tc.constraint_catalog
   AND ccu.constraint_schema = tc.constraint_schema
   AND ccu.constraint_name = tc.constraint_name
WHERE tc.constraint_type = 'FOREIGN KEY'
  AND tc.table_schema = current_schema()
  AND tc.table_name IN (
      'lab_j180_orders',
      'lab_j180_employees',
      'lab_j180_products',
      'lab_j180_order_items',
      'lab_j180_payments'
  )
ORDER BY tc.table_name, kcu.column_name;
~~~

For tables in the current schema created per Section 2, the output reveals which table/column pairs are linked by foreign keys. `information_schema` also depends on account permissions. **For composite multi-column foreign keys**, column order must be aligned pair-by-pair (or inspected via DBMS system catalogs); the illustrative query above is not a general composite-FK mapper.

If practice tables were created in a schema other than `current_schema()`, replace the schema filter with the actual schema name. The `\d table_name` command in `psql` also displays constraints, though it is a **`psql` meta-command**, not SQL runnable across all database clients.

## 14. Diagnosing a Join Path Step by Step

When a multi-table `JOIN` returns too many or too few rows, an effective method is to **keep the business question intact and verify each hop**.

### Step 1 — Verify Base Table Row Count and Key

~~~sql
SELECT COUNT(*) AS order_count
FROM lab_j180_orders;
~~~

Result is **5**.

### Step 2 — Join One N–1 Table and Check Row Count

~~~sql
SELECT COUNT(*) AS joined_rows
FROM lab_j180_orders AS o
JOIN lab_j180_customers AS c
    ON c.customer_id = o.customer_id;
~~~

Result stays **5** because each order has exactly one existing customer.

### Step 3 — Expand a 1–N Branch and Inspect Granularity

~~~sql
SELECT
    COUNT(*) AS joined_rows,
    COUNT(DISTINCT o.order_id) AS distinct_orders
FROM lab_j180_orders AS o
LEFT JOIN lab_j180_order_items AS oi
    ON oi.order_id = o.order_id;
~~~

Result is **7 joined rows**, yet only **5 distinct orders**.

### Step 4 — Find Repeated Keys in the Result Set

~~~sql
SELECT
    o.order_id,
    COUNT(*) AS joined_row_count
FROM lab_j180_orders AS o
LEFT JOIN lab_j180_order_items AS oi
    ON oi.order_id = o.order_id
GROUP BY o.order_id
ORDER BY o.order_id;
~~~

| order_id | joined_row_count |
| ---: | ---: |
| 1001 | 2 |
| 1002 | 1 |
| 1003 | 2 |
| 1004 | 1 |
| 1005 | 1 |

`COUNT(*) = 1` for order 1005 **does not mean that order has one product**: it is the padded row kept by `LEFT JOIN`. To count real line items, use `COUNT(oi.product_id)`.

### Step 5 — Inspect Every Join Key Pair

In `ON`, check:

- Do the columns belong to the **exact two table roles**?
- Are all columns of a **composite key** included?
- Are you joining on a true **technical/business ID** rather than names, dates, or descriptions that happen to match?
- Is a `WHERE` filter dropping `NULL` rows preserved by `LEFT JOIN`?
- Did you accidentally join two 1–N branches onto the same root table and sum amounts on the multiplied rows?

Do not rush to patch extra rows with `SELECT DISTINCT *`. First determine whether multiple rows reflect the **intended grain** or a **broken relationship**.

## 15. Performance: Optimizing JOINs After Semantics Are Correct

Once the join path is semantically right, the next step is checking performance. Several principles:

- Joining on a **primary key or unique key** on the target side guarantees at most one row per key and usually benefits from a lookup index.
- **Foreign key columns on the child table** are not always indexed automatically. PostgreSQL auto-creates indexes for `PRIMARY KEY`/`UNIQUE`, yet **does not automatically index every foreign key**.
- When filtering by status or date, suitable indexes can reduce rows read. However, base index choices on data volume and distribution rather than creating every index on instinct.
- The SQL optimizer can change the **physical execution order** of `INNER JOIN`s. The order written in `FROM` describes logical relationships, not necessarily the actual table scan order.
- For `OUTER JOIN`s, reordering tables or moving conditions can alter semantics; never blindly convert one to `INNER JOIN` just because it might run faster.

In PostgreSQL, you can inspect the plan:

~~~sql
EXPLAIN
SELECT
    o.order_id,
    c.customer_name,
    e.employee_name
FROM lab_j180_orders AS o
JOIN lab_j180_customers AS c
    ON c.customer_id = o.customer_id
LEFT JOIN lab_j180_employees AS e
    ON e.employee_id = o.employee_id;
~~~

`EXPLAIN` shows expected access and join methods such as nested loop, hash join, or merge join depending on the plan. On a tiny dataset of a few rows, table scans are usually fast enough; do not infer production index design from tiny-table experiments.

The following DDL **can** help queries filtering or joining on child-side foreign keys, though running it modifies database objects:

~~~sql
CREATE INDEX lab_j180_orders_customer_idx
ON lab_j180_orders (customer_id);

CREATE INDEX lab_j180_order_items_product_idx
ON lab_j180_order_items (product_id);

CREATE INDEX lab_j180_payments_order_idx
ON lab_j180_payments (order_id);
~~~

`order_items`'s composite primary key `(order_id, product_id)` already has an index ordered by those keys. An additional index leading with `product_id` can help when frequently querying line items by product. Every index adds storage and write overhead; weigh it against real workloads.

## 16. JOIN Syntax Across SQL Database Systems

Mainstream relational DBMSs all support `INNER JOIN` and `LEFT JOIN`, with several differences:

| Topic | PostgreSQL | Other systems |
| --- | --- | --- |
| Joining multiple tables | `JOIN ... ON ... JOIN ... ON ...` | Similar in MySQL, SQL Server, SQLite, Oracle |
| `INNER JOIN` | Keeps only matching pairs | Standard; `INNER` is usually optional |
| `LEFT JOIN` | Keeps all rows on the left side | Standard |
| `RIGHT JOIN` / `FULL OUTER JOIN` | Supported | MySQL lacks direct `FULL OUTER JOIN`; support elsewhere varies by system/version |
| `CROSS JOIN` | Cartesian product | Available in many systems; use intentionally |
| `USING (column_name)` | Valid when column names match on both sides | Available in PostgreSQL/MySQL/SQLite and some others; not supported identically in SQL Server |
| `NATURAL JOIN` | Auto-joins on all shared column names | Available in some systems, yet easily changes meaning when schema adds columns |
| `LIMIT`, `TOP`, `FETCH` | PostgreSQL typically uses `LIMIT`/`FETCH` | Choose pagination syntax per system |

Example of `USING` in PostgreSQL when two tables share `customer_id`:

~~~sql
SELECT o.order_id, c.customer_name
FROM lab_j180_orders AS o
JOIN lab_j180_customers AS c
    USING (customer_id)
ORDER BY o.order_id;
~~~

`USING (customer_id)` means joining where `o.customer_id = c.customer_id`. It shortens queries when both sides have identical column names and an unambiguous link, yet **`ON` is usually easier to read** in complex queries, especially when column names differ or keys are composite.

### Beware of Conditionless JOINs

~~~sql
-- Cartesian product: every customer paired with every product.
SELECT c.customer_name, p.product_name
FROM lab_j180_customers AS c
CROSS JOIN lab_j180_products AS p;
~~~

The dataset has 4 customers and 4 products, so this returns **16 combinations**. `CROSS JOIN` is useful for generating hypothetical combinations, yet it **does not** mean which customer bought which product. To answer purchasing questions, traverse `orders` and `order_items` as in Section 7.

A `JOIN` missing a relationship condition, using an always-TRUE condition, or joining on a non-unique column can cause row counts to explode. On large tables, that is both a reporting bug and a performance hazard.

## 17. Common Mistakes When Identifying Join Paths

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Orders and products joined directly via `order_id = product_id` | Two unrelated entity IDs | Go through `order_items` |
| One order appears multiple times in output | Joined to a 1–N detail table | Verify grain; aggregate or redesign report if one row/order is needed |
| `SUM` of line items and payments doubles | Joined two 1–N branches simultaneously | Aggregate each branch by `order_id` first, then join |
| `COUNT(o.order_id)` exceeds actual orders after joining line items | Each order repeated per line item | Use `COUNT(DISTINCT o.order_id)` for order counts, or pre-aggregate |
| `COUNT(*)` returns 1 for a customer with no orders in `LEFT JOIN` | Left row preserved with NULL right columns | Count a non-null right key, e.g., `COUNT(o.order_id)` |
| Customers without orders vanish | Started from `orders` or used `INNER JOIN` | Start from `customers` and use `LEFT JOIN` when all customers must remain |
| Unassigned orders vanish when joining departments | Used `INNER JOIN departments` after `LEFT JOIN employees` | Keep optional branch with `LEFT JOIN` to departments |
| `LEFT JOIN` behaves like `INNER JOIN` | Right-table filter placed in `WHERE` | Review `ON` condition and row-preservation goal |
| Rows across two tenants mismatch | Join omitted `tenant_id` from composite key | Join on the full composite key |
| Creator and assignee mixed up | Two foreign keys point to the same table | Use two aliases and join each role via its proper FK |
| `SELECT DISTINCT` hides data needed for counts | Deduplicated at display layer, masking multiplicity | Establish grain and aggregate on proper keys |
| Output row order changes unpredictably | SQL guarantees no order without `ORDER BY` | Add an explicit `ORDER BY` |

## 18. Practice Exercises and Solutions

All exercises use the `lab_j180_*` tables from Section 2 unchanged. Before writing `JOIN`, state **what each output row represents** and sketch the **path across tables**.

### Exercise 1 — Three Tables Along One Join Path

**Requirement:** Retrieve order ID, customer name, and employee name for orders **that have an assigned employee**. One row per order, IDs ascending.

**Solution:**

~~~sql
SELECT
    o.order_id,
    c.customer_name,
    e.employee_name
FROM lab_j180_orders AS o
JOIN lab_j180_customers AS c
    ON c.customer_id = o.customer_id
JOIN lab_j180_employees AS e
    ON e.employee_id = o.employee_id
ORDER BY o.order_id;
~~~

Path `customers ← orders → employees`. Result contains orders **1001, 1002, 1003, 1004**; order 1005 has no employee yet and is excluded.

### Exercise 2 — Preserving Unassigned Orders

**Requirement:** List **all orders**, with employee name and department if available.

**Solution:**

~~~sql
SELECT
    o.order_id,
    e.employee_name,
    d.department_name
FROM lab_j180_orders AS o
LEFT JOIN lab_j180_employees AS e
    ON e.employee_id = o.employee_id
LEFT JOIN lab_j180_departments AS d
    ON d.department_id = e.department_id
ORDER BY o.order_id;
~~~

Order **1005** still appears with two `NULL` values. Changing the second join to `INNER JOIN` would drop it.

### Exercise 3 — Join Path to Product Categories

**Requirement:** Display order ID, product name, and category name. Each result row represents one order line item.

**Solution:**

~~~sql
SELECT
    oi.order_id,
    p.product_name,
    cat.category_name
FROM lab_j180_order_items AS oi
JOIN lab_j180_products AS p
    ON p.product_id = oi.product_id
JOIN lab_j180_categories AS cat
    ON cat.category_id = p.category_id
ORDER BY oi.order_id, p.product_id;
~~~

The result has **6 rows**, matching the line items. The path `order_items → products → categories` is sufficient because the question needs no columns from `orders`; do not join extra tables just because you can.

### Exercise 4 — Count Orders for Every Customer, Including Non-Buyers

**Solution:**

~~~sql
SELECT
    c.customer_id,
    c.customer_name,
    COUNT(o.order_id) AS order_count
FROM lab_j180_customers AS c
LEFT JOIN lab_j180_orders AS o
    ON o.customer_id = c.customer_id
GROUP BY c.customer_id, c.customer_name
ORDER BY c.customer_id;
~~~

Result: **An 2, Binh 1, Chi 2, Dung 0**. Start from `customers` so customers without orders are not lost.

### Exercise 5 — Why Did the Count Increase After JOIN?

Given:

~~~sql
SELECT
    c.customer_id,
    COUNT(o.order_id) AS order_count
FROM lab_j180_customers AS c
JOIN lab_j180_orders AS o
    ON o.customer_id = c.customer_id
JOIN lab_j180_order_items AS oi
    ON oi.order_id = o.order_id
GROUP BY c.customer_id
ORDER BY c.customer_id;
~~~

**Question:** An actually has 2 orders, so why did `order_count` become 3? How do you fix it if counting orders?

**Solution:** An's order 1001 has 2 line items and order 1002 has 1 line item; each `JOIN` result row contributes once to `COUNT(o.order_id)`. In this join, you can use `COUNT(DISTINCT o.order_id)` to count distinct orders. If non-purchasing customers must also be kept, switch the base table to `customers` with appropriate `LEFT JOIN`s.

### Exercise 6 — Compute Order Value Without Multiplying Payments

**Requirement:** One row per order, total line-item value and total settled payments. Orders with no items/payments are still kept.

**Solution:**

~~~sql
WITH items AS (
    SELECT
        order_id,
        SUM(quantity * unit_price) AS item_total
    FROM lab_j180_order_items
    GROUP BY order_id
),
paid AS (
    SELECT
        order_id,
        SUM(amount) AS paid_total
    FROM lab_j180_payments
    WHERE payment_status = 'SETTLED'
    GROUP BY order_id
)
SELECT
    o.order_id,
    COALESCE(i.item_total, 0) AS item_total,
    COALESCE(p.paid_total, 0) AS paid_total
FROM lab_j180_orders AS o
LEFT JOIN items AS i
    ON i.order_id = o.order_id
LEFT JOIN paid AS p
    ON p.order_id = o.order_id
ORDER BY o.order_id;
~~~

Both `items` and `paid` have **one row per order** after aggregation, so details do not cross-multiply. The pairs `(item_total, paid_total)` for orders 1001–1005 are **(260,260), (300,0), (400,400), (100,100), (0,0)**.

### Exercise 7 — Find Products That Have Never Appeared in an Order

**Solution:**

~~~sql
SELECT p.product_id, p.product_name
FROM lab_j180_products AS p
WHERE NOT EXISTS (
    SELECT 1
    FROM lab_j180_order_items AS oi
    WHERE oi.product_id = p.product_id
)
ORDER BY p.product_id;
~~~

Result: **504 – Chuot**. Using `INNER JOIN` from `products` to `order_items` gives unsold products no match, so they cannot appear in the result set.

### Exercise 8 — Aggregate by Handling Employee's Department

**Requirement:** Count orders assigned to each department, considering only orders with an employee. Do not count product line items.

**Solution:**

~~~sql
SELECT
    d.department_id,
    d.department_name,
    COUNT(o.order_id) AS assigned_orders
FROM lab_j180_departments AS d
LEFT JOIN lab_j180_employees AS e
    ON e.department_id = d.department_id
LEFT JOIN lab_j180_orders AS o
    ON o.employee_id = e.employee_id
GROUP BY d.department_id, d.department_name
ORDER BY d.department_id;
~~~

Result: **Retail 1, Online 3, Logistics 0**. Each order links to at most one employee and each employee belongs to one department, so `COUNT(o.order_id)` counts assigned orders without line-item multiplication.

### Exercise 9 — Join Path and LEFT JOIN Conditions

**Requirement:** Summarize **all customers** and their count of `PAID` orders, including customers with only NEW orders or no orders.

**Solution:**

~~~sql
SELECT
    c.customer_id,
    c.customer_name,
    COUNT(o.order_id) AS paid_count
FROM lab_j180_customers AS c
LEFT JOIN lab_j180_orders AS o
    ON o.customer_id = c.customer_id
   AND o.order_status = 'PAID'
GROUP BY c.customer_id, c.customer_name
ORDER BY c.customer_id;
~~~

Result: **An 1, Binh 1, Chi 1, Dung 0**. Placing the status filter in `ON` preserves customer rows even when no PAID order matches.

### Exercise 10 — Spot an Invalid Join Path

Someone writes:

~~~sql
SELECT o.order_id, cat.category_name
FROM lab_j180_orders AS o
JOIN lab_j180_categories AS cat
    ON o.order_id = cat.category_id;
~~~

**Question:** What is the problem, and how should it be fixed to get the category of each line item?

**Solution:** `order_id` and `category_id` are not linked keys; even if their numbers happen to match, that does not prove an order belongs to that category. Follow the valid path **orders → order_items → products → categories**:

~~~sql
SELECT
    o.order_id,
    cat.category_name
FROM lab_j180_orders AS o
JOIN lab_j180_order_items AS oi
    ON oi.order_id = o.order_id
JOIN lab_j180_products AS p
    ON p.product_id = oi.product_id
JOIN lab_j180_categories AS cat
    ON cat.category_id = p.category_id
ORDER BY o.order_id, cat.category_name;
~~~

Order 1001 has two line items both in `Van phong pham`, so the category name appears **twice**. If the requirement is "**distinct** categories per order", use `SELECT DISTINCT o.order_id, cat.category_name`; if you want **line-item count per category**, use `GROUP BY` and aggregate intentionally.

## 19. Key Takeaways When Joining Multiple Tables

- **Establish grain first:** does one row represent an order, a customer, a product in an order, or a payment?
- **Trace join paths through real keys:** you may need to traverse multiple junction/intermediate tables; never join two IDs just because both are integers.
- **Read cardinality (1–1, N–1, 1–N, N–N):** a valid `JOIN` can still increase row counts.
- **Choose `INNER JOIN` vs. `LEFT JOIN` based on row-preservation rules:** for optional data, think through subsequent join steps and `ON`/`WHERE` placement.
- **Be especially careful when joining two independent 1–N branches:** multiplied rows break `SUM`/`COUNT`. Aggregate each branch to the same grain before joining when one row per entity is required.
- **Check composite keys, relationship roles, and missing data:** a join path can be syntactically valid yet mix tenants, roles, historical prices, or business semantics.
- **Verify row counts step by step and add `ORDER BY` when stable ordering is needed.** Never use `DISTINCT` to paper over an unexamined join bug.

Before running a multi-table query, ask three questions: **"What do I want one row to represent? Which keys am I traversing to reach the required data? How many rows per root key can each branch generate?"** Answering these clearly leads to valid join paths, prevents row multiplication, and yields trustworthy reports.
