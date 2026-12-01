# Preparing the Customers, Products, Orders, and Order Items Dataset

In the **Practice Environment** section of the **Database SQL** module, we will build a small sales database to practice SQL commands on related data. The dataset consists of four tables: **customers**, **products**, **orders**, and **order items**. Once prepared, you can use this same dataset to practice filtering, sorting, joining tables, summarizing revenue, and checking data integrity.

This guide uses **PostgreSQL 15 or later** as the sample database management system. The concepts of primary keys, foreign keys, and table relationships also apply to MySQL, SQL Server, or SQLite, though database creation syntax and some utility commands will differ. All table/column names in this lesson are in English, while the sample data uses Vietnamese values.

## 1. Expected Outcomes

After this practice lesson, you will be able to:

1. Explain the role of the four tables and the **one-to-many** relationships between them.
2. Create tables with data types, primary keys, foreign keys, and basic constraints.
3. Load a mock dataset diverse enough for practicing SQL.
4. Verify row counts, relationships between tables, and several edge cases.
5. Run your first queries using **JOIN**, **LEFT JOIN**, **GROUP BY**, and **SUM**.

This is **mock data for learning**, not real customer information. Product prices are represented as integers in **VND**; for example, 250000 means 250,000 VND.

## 2. Designing the Data Model

A customer can place multiple orders. Each order has multiple line items; each line item points to one product and records the quantity along with the unit price at the time of ordering. A product can appear in many different orders.

~~~mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : "places"
    ORDERS ||--o{ ORDER_ITEMS : "contains"
    PRODUCTS ||--o{ ORDER_ITEMS : "ordered_in"

    CUSTOMERS {
        int customer_id PK
        varchar full_name
        varchar email
        varchar city
    }
    PRODUCTS {
        int product_id PK
        varchar sku
        varchar product_name
        numeric unit_price
        int stock_quantity
    }
    ORDERS {
        int order_id PK
        int customer_id FK
        timestamp order_date
        varchar status
    }
    ORDER_ITEMS {
        int order_id PK,FK
        int product_id PK,FK
        int quantity
        numeric unit_price
    }
~~~

| Table | Purpose | Primary key | Relationships |
| --- | --- | --- | --- |
| **customers** | Stores buyer information | customer_id | Referenced by orders.customer_id |
| **products** | Product catalog and current prices | product_id | Referenced by order_items.product_id |
| **orders** | General information about a placed order | order_id | customer_id references customers |
| **order_items** | Products and quantities in each order | (order_id, product_id) | order_id references orders; product_id references products |

**Why do we need the order_items table?** One order contains many products, and one product can belong to many orders. That is a **many-to-many** relationship between orders and products; the order_items table turns that relationship into two one-to-many relationships. The composite primary key **(order_id, product_id)** specifies that each product appears in at most one row per order; to buy more of the same product, increase quantity.

The two columns named **unit_price** carry different meanings:

- **products.unit_price**: the current listed price, which may change later.
- **order_items.unit_price**: the price at the time the customer placed the order, which must be preserved to calculate historical order totals accurately.

The amount for a line item is calculated as **quantity × order_items.unit_price**. The order total is the sum of its line item amounts. We do not store an extra total column in orders to avoid storing the same figure in two places that could drift out of sync.

## 3. Preparing the PostgreSQL Environment

You need a running PostgreSQL instance and an SQL execution tool, such as **psql** (command line) or **pgAdmin** (graphical interface). Your practice account must have permission to create a database; otherwise, use a pre-provisioned practice database where you have permission to create schemas.

First, connect to the default administrative database (usually named **postgres**) and create a **dedicated database for practice**:

~~~sql
CREATE DATABASE sql_practice_shop;
~~~

Run the database creation command **separately**, not inside a BEGIN/COMMIT block. Then open a connection to **sql_practice_shop**. If using psql, for example:

~~~bash
psql -U postgres -d postgres -c "CREATE DATABASE sql_practice_shop;"
psql -U postgres -d sql_practice_shop
~~~

If using pgAdmin, create the database via the UI or Query Tool, then open a Query Tool for **sql_practice_shop**. The subsequent SQL sections run inside this connection.

> **Note:** The setup script below drops any existing **shop_lab** schema so every practice run starts with the exact same state. Only run it in a dedicated practice database. If the shop_lab schema contains data you need to keep, back it up or use a new database before running.

## 4. Creating the Four Tables and Loading Sample Data

You can save the entire SQL block below as a file named **shop_lab.sql** (UTF-8 encoding) and run it once; or paste the whole block into the Query Tool of your practice database. Fixed data ensures that example queries produce the same results when rerun.

### 4.1. Creating the Schema, Tables, and Constraints

~~~sql
BEGIN;

-- Practice database only: reset the entire schema for this lesson.
DROP SCHEMA IF EXISTS shop_lab CASCADE;
CREATE SCHEMA shop_lab;

-- 1. Customers
CREATE TABLE shop_lab.customers (
    customer_id INTEGER PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL,
    email VARCHAR(180) NOT NULL UNIQUE,
    phone VARCHAR(20),
    city VARCHAR(80) NOT NULL,
    created_at DATE NOT NULL DEFAULT CURRENT_DATE,
    CONSTRAINT chk_customer_name
        CHECK (LENGTH(TRIM(full_name)) > 0)
);

-- 2. Products
CREATE TABLE shop_lab.products (
    product_id INTEGER PRIMARY KEY,
    sku VARCHAR(20) NOT NULL UNIQUE,
    product_name VARCHAR(150) NOT NULL,
    category VARCHAR(80) NOT NULL,
    unit_price NUMERIC(12, 2) NOT NULL
        CHECK (unit_price > 0),
    stock_quantity INTEGER NOT NULL
        CHECK (stock_quantity >= 0),
    is_active BOOLEAN NOT NULL DEFAULT TRUE
);

-- 3. Orders
CREATE TABLE shop_lab.orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL,
    order_date TIMESTAMP NOT NULL,
    status VARCHAR(20) NOT NULL
        CHECK (status IN (
            'pending', 'paid', 'shipped', 'completed', 'cancelled'
        )),
    shipping_city VARCHAR(80) NOT NULL,
    CONSTRAINT fk_orders_customer
        FOREIGN KEY (customer_id)
        REFERENCES shop_lab.customers (customer_id)
        ON DELETE RESTRICT
);

-- 4. Order items
CREATE TABLE shop_lab.order_items (
    order_id INTEGER NOT NULL,
    product_id INTEGER NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(12, 2) NOT NULL
        CHECK (unit_price > 0),
    PRIMARY KEY (order_id, product_id),
    CONSTRAINT fk_order_items_order
        FOREIGN KEY (order_id)
        REFERENCES shop_lab.orders (order_id)
        ON DELETE RESTRICT,
    CONSTRAINT fk_order_items_product
        FOREIGN KEY (product_id)
        REFERENCES shop_lab.products (product_id)
        ON DELETE RESTRICT
);

-- Two indexes supporting common JOIN/filter access patterns.
CREATE INDEX idx_orders_customer_date
    ON shop_lab.orders (customer_id, order_date);
CREATE INDEX idx_order_items_product
    ON shop_lab.order_items (product_id);
~~~

**Explanation of key design choices:**

- **PRIMARY KEY** gives each customer, product, order, or line item a unique identifier.
- **FOREIGN KEY** prevents adding an order for a nonexistent customer or adding a line item referencing a nonexistent product/order.
- **NOT NULL**, **UNIQUE**, and **CHECK** prevent missing required fields, duplicate emails/SKUs, negative quantities, or statuses outside the allowed list.
- **NUMERIC(12,2)** is more suitable than floating-point types for storing currency. The VND prices in this dataset are all integers, though the column type still permits two decimal places.
- **ON DELETE RESTRICT** prevents deleting a parent record that is still referenced by child records, helping avoid accidental loss of order history.
- PostgreSQL automatically creates indexes for primary keys and UNIQUE constraints; the two additional indexes help look up orders by customer and line items by product. On a small dataset, the speed difference is not yet noticeable.

### 4.2. Loading the customers Table

The emails use the **example.test** domain for illustrative data; some phone numbers are left **NULL** to provide practice cases with missing values.

~~~sql
INSERT INTO shop_lab.customers
    (customer_id, full_name, email, phone, city, created_at)
VALUES
    (1, 'Nguyễn Minh Anh', 'minh.anh@example.test', '0900000001', 'Hà Nội', '2026-01-10'),
    (2, 'Trần Quốc Bảo', 'quoc.bao@example.test', '0900000002', 'TP. Hồ Chí Minh', '2026-01-12'),
    (3, 'Lê Thu Hà', 'thu.ha@example.test', NULL, 'Đà Nẵng', '2026-01-15'),
    (4, 'Phạm Gia Huy', 'gia.huy@example.test', '0900000004', 'Cần Thơ', '2026-01-18'),
    (5, 'Võ Ngọc Lan', 'ngoc.lan@example.test', '0900000005', 'TP. Hồ Chí Minh', '2026-01-20'),
    (6, 'Đặng Đức Long', 'duc.long@example.test', NULL, 'Hải Phòng', '2026-01-22'),
    (7, 'Bùi Thanh Mai', 'thanh.mai@example.test', '0900000007', 'Huế', '2026-01-24'),
    (8, 'Phan Nhật Nam', 'nhat.nam@example.test', '0900000008', 'Hà Nội', '2026-01-27'),
    (9, 'Hồ Bảo Ngọc', 'bao.ngoc@example.test', NULL, 'Nha Trang', '2026-01-29'),
    (10, 'Đỗ Thảo Vy', 'thao.vy@example.test', '0900000010', 'Đà Lạt', '2026-02-01'),
    (11, 'Nguyễn Khánh Linh', 'khanh.linh@example.test', '0900000011', 'TP. Hồ Chí Minh', '2026-02-02'),
    (12, 'Lý Hoàng Phúc', 'hoang.phuc@example.test', NULL, 'Vũng Tàu', '2026-02-04');
~~~

Customer **12** is intentionally left **without any orders**. That way, when practicing **LEFT JOIN**, you will see the difference between retrieving all customers and retrieving only customers who have placed orders.

### 4.3. Loading the products Table

~~~sql
INSERT INTO shop_lab.products
    (product_id, sku, product_name, category, unit_price, stock_quantity, is_active)
VALUES
    (101, 'P001', 'Laptop văn phòng', 'Điện tử', 18990000, 15, TRUE),
    (102, 'P002', 'Chuột không dây', 'Phụ kiện', 250000, 100, TRUE),
    (103, 'P003', 'Bàn phím cơ', 'Phụ kiện', 890000, 40, TRUE),
    (104, 'P004', 'Tai nghe Bluetooth', 'Âm thanh', 1250000, 35, TRUE),
    (105, 'P005', 'Màn hình 24 inch', 'Điện tử', 3250000, 20, TRUE),
    (106, 'P006', 'Webcam Full HD', 'Phụ kiện', 750000, 30, TRUE),
    (107, 'P007', 'Đế tản nhiệt', 'Phụ kiện', 420000, 50, TRUE),
    (108, 'P008', 'Ổ SSD 1 TB', 'Lưu trữ', 1590000, 25, TRUE),
    (109, 'P009', 'USB 64 GB', 'Lưu trữ', 180000, 150, TRUE),
    (110, 'P010', 'Giá đỡ laptop', 'Phụ kiện', 310000, 60, TRUE),
    (111, 'P011', 'Micro USB', 'Âm thanh', 990000, 28, TRUE),
    (112, 'P012', 'Balo laptop', 'Phụ kiện', 650000, 45, TRUE),
    (113, 'P013', 'Bút cảm ứng', 'Phụ kiện', 890000, 0, FALSE);
~~~

Product **113** does not appear in any order line item and is discontinued. This is a useful case for practicing how to find products that have never been ordered. The **stock_quantity** column represents simulated inventory at the time of data creation; the data-loading script does not automatically deduct stock when orders are inserted.

### 4.4. Loading the orders Table

Load **orders after customers** because each order must reference an existing customer.

~~~sql
INSERT INTO shop_lab.orders
    (order_id, customer_id, order_date, status, shipping_city)
VALUES
    (1001, 1, '2026-02-02 09:15:00', 'paid', 'Hà Nội'),
    (1002, 2, '2026-02-04 10:30:00', 'completed', 'TP. Hồ Chí Minh'),
    (1003, 3, '2026-02-07 14:20:00', 'shipped', 'Đà Nẵng'),
    (1004, 4, '2026-02-08 16:45:00', 'pending', 'Cần Thơ'),
    (1005, 1, '2026-02-12 08:40:00', 'completed', 'Hà Nội'),
    (1006, 5, '2026-02-14 11:05:00', 'cancelled', 'TP. Hồ Chí Minh'),
    (1007, 6, '2026-02-18 13:10:00', 'paid', 'Hải Phòng'),
    (1008, 7, '2026-02-19 15:25:00', 'completed', 'Huế'),
    (1009, 8, '2026-02-21 09:50:00', 'shipped', 'Hà Nội'),
    (1010, 9, '2026-02-25 17:00:00', 'completed', 'Nha Trang'),
    (1011, 10, '2026-03-01 10:00:00', 'paid', 'Đà Lạt'),
    (1012, 2, '2026-03-03 12:35:00', 'completed', 'TP. Hồ Chí Minh'),
    (1013, 11, '2026-03-05 18:10:00', 'pending', 'TP. Hồ Chí Minh'),
    (1014, 5, '2026-03-09 08:25:00', 'shipped', 'TP. Hồ Chí Minh'),
    (1015, 3, '2026-03-12 11:55:00', 'completed', 'Đà Nẵng'),
    (1016, 6, '2026-03-15 14:05:00', 'paid', 'Hải Phòng');
~~~

Statuses in the dataset have illustrative meanings:

| status value | Interpretation |
| --- | --- |
| pending | Awaiting processing or payment |
| paid | Paid |
| shipped | Shipped / in transit |
| completed | Completed |
| cancelled | Cancelled |

A single customer can have multiple orders (for example, customers **1**, **2**, **3**, **5**, **6**). A cancelled order can still have order_items rows to retain what was ordered before cancellation. When calculating revenue in exercises, explicitly filter which statuses to include; do not sum all orders by default.

### 4.5. Loading the order_items Table and Committing the Transaction

Load line items **after orders and products**, because both foreign keys must be valid.

~~~sql
INSERT INTO shop_lab.order_items
    (order_id, product_id, quantity, unit_price)
VALUES
    (1001, 101, 1, 18990000),
    (1001, 102, 2, 250000),
    (1001, 110, 1, 310000),

    (1002, 103, 1, 890000),
    (1002, 104, 1, 1250000),

    (1003, 105, 1, 3250000),
    (1003, 106, 1, 750000),
    (1003, 109, 2, 180000),

    (1004, 112, 1, 650000),
    (1004, 102, 1, 250000),

    (1005, 108, 1, 1590000),
    (1005, 109, 3, 180000),
    (1005, 107, 1, 420000),

    (1006, 101, 1, 18990000),
    (1006, 112, 1, 650000),

    (1007, 105, 2, 3250000),
    (1007, 103, 2, 890000),

    (1008, 104, 1, 1250000),
    (1008, 111, 1, 990000),
    (1008, 102, 1, 250000),

    (1009, 108, 2, 1590000),
    (1009, 110, 2, 310000),

    (1010, 101, 1, 18990000),
    (1010, 106, 1, 750000),

    (1011, 109, 5, 180000),
    (1011, 112, 1, 650000),

    (1012, 105, 1, 3250000),
    (1012, 103, 1, 890000),
    (1012, 111, 1, 990000),

    (1013, 102, 2, 250000),
    (1013, 107, 1, 420000),

    (1014, 104, 2, 1250000),
    (1014, 108, 1, 1590000),

    (1015, 109, 10, 180000),
    (1015, 106, 2, 750000),

    (1016, 112, 1, 650000),
    (1016, 110, 1, 310000),
    (1016, 102, 1, 250000);

COMMIT;
~~~

**BEGIN** and **COMMIT** wrap the entire schema, table, and data creation: PostgreSQL commits the whole block once everything succeeds. If any statement in the transaction fails, the transaction is marked aborted; run **ROLLBACK**, fix the error, and rerun the entire script. Resetting the schema avoids duplicate rows across repeated practice runs.

In order **1001**, product **101** has quantity 1, product **102** has quantity 2, and product **110** has quantity 1. Storing line items this way lets you inspect both order composition and total order value.

## 5. Verifying the Prepared Data

### 5.1. Counting Rows in Each Table

Run the following query after seeing the success message:

~~~sql
SELECT 'customers' AS table_name, COUNT(*) AS record_count
FROM shop_lab.customers
UNION ALL
SELECT 'products', COUNT(*) FROM shop_lab.products
UNION ALL
SELECT 'orders', COUNT(*) FROM shop_lab.orders
UNION ALL
SELECT 'order_items', COUNT(*) FROM shop_lab.order_items;
~~~

For the given dataset, the expected result is:

| table_name | record_count |
| --- | ---: |
| customers | 12 |
| products | 13 |
| orders | 16 |
| order_items | 38 |

### 5.2. Viewing Line Items with Product Names

~~~sql
SELECT
    oi.order_id,
    p.product_name,
    oi.quantity,
    oi.unit_price AS price_at_order,
    oi.quantity * oi.unit_price AS line_total
FROM shop_lab.order_items AS oi
JOIN shop_lab.products AS p
    ON p.product_id = oi.product_id
WHERE oi.order_id = 1001
ORDER BY p.product_id;
~~~

The query should return **3 rows**. The sum of the three lines for order 1001 is **19,800,000 VND** (18,990,000 + 2 × 250,000 + 310,000).

### 5.3. Checking for Orders Without Items and Orphan Line Items

Foreign keys guarantee that an order_items row cannot reference a nonexistent order or product. However, foreign keys alone **do not automatically guarantee** that every order has at least one line item, so you can check separately:

~~~sql
SELECT COUNT(*) AS orders_without_items
FROM shop_lab.orders AS o
LEFT JOIN shop_lab.order_items AS oi
    ON oi.order_id = o.order_id
WHERE oi.order_id IS NULL;
~~~

The expected result is **0**. You can also verify line item references:

~~~sql
SELECT COUNT(*) AS orphan_items
FROM shop_lab.order_items AS oi
LEFT JOIN shop_lab.orders AS o
    ON o.order_id = oi.order_id
LEFT JOIN shop_lab.products AS p
    ON p.product_id = oi.product_id
WHERE o.order_id IS NULL OR p.product_id IS NULL;
~~~

The expected result is also **0**.

## 6. Using the Dataset for Initial Queries

### 6.1. Listing Orders with Customer Names

~~~sql
SELECT
    o.order_id,
    c.full_name,
    o.order_date,
    o.status,
    o.shipping_city
FROM shop_lab.orders AS o
JOIN shop_lab.customers AS c
    ON c.customer_id = o.customer_id
ORDER BY o.order_date, o.order_id;
~~~

**JOIN** connects orders with customers via customer_id. Each row still represents **one order**; if you also join order_items, a single order will appear across multiple rows corresponding to its products.

### 6.2. Calculating the Total Amount per Order

~~~sql
SELECT
    o.order_id,
    c.full_name,
    o.status,
    SUM(oi.quantity * oi.unit_price) AS order_total_vnd
FROM shop_lab.orders AS o
JOIN shop_lab.customers AS c
    ON c.customer_id = o.customer_id
JOIN shop_lab.order_items AS oi
    ON oi.order_id = o.order_id
GROUP BY o.order_id, c.full_name, o.status
ORDER BY o.order_id;
~~~

**GROUP BY** groups line items by order. **SUM** adds up each line item's value. This query shows the value of **all orders**, including pending and cancelled ones; that is the **created order value**, not necessarily recognized revenue.

### 6.3. Calculating the Value of Paid, Shipped, or Completed Orders

Within this practice exercise, we adopt the convention that paid, shipped, and completed statuses represent valid orders for analyzing sales value:

~~~sql
SELECT
    DATE_TRUNC('month', o.order_date)::DATE AS order_month,
    SUM(oi.quantity * oi.unit_price) AS sales_value_vnd
FROM shop_lab.orders AS o
JOIN shop_lab.order_items AS oi
    ON oi.order_id = o.order_id
WHERE o.status IN ('paid', 'shipped', 'completed')
GROUP BY DATE_TRUNC('month', o.order_date)::DATE
ORDER BY order_month;
~~~

This is an **analytical convention for the sample dataset**, not a general accounting rule. Real systems must clearly define revenue recognition timing, refunds, taxes, and shipping fees.

### 6.4. Finding Customers Who Have Never Placed an Order

~~~sql
SELECT c.customer_id, c.full_name
FROM shop_lab.customers AS c
LEFT JOIN shop_lab.orders AS o
    ON o.customer_id = c.customer_id
WHERE o.order_id IS NULL
ORDER BY c.customer_id;
~~~

The expected result is customer **12 – Lý Hoàng Phúc**. **LEFT JOIN** keeps all rows from customers, even when no matching order is found.

### 6.5. Finding Products That Have Not Appeared in Any Order

~~~sql
SELECT p.product_id, p.product_name, p.is_active
FROM shop_lab.products AS p
LEFT JOIN shop_lab.order_items AS oi
    ON oi.product_id = p.product_id
WHERE oi.product_id IS NULL
ORDER BY p.product_id;
~~~

The expected result is product **113 – Bút cảm ứng**. This example demonstrates why you should not use a regular JOIN when a question requires keeping records that **have no related rows**.

### 6.6. Summarizing Ordered Quantities by Product

~~~sql
SELECT
    p.product_id,
    p.product_name,
    SUM(oi.quantity) AS units_ordered
FROM shop_lab.products AS p
JOIN shop_lab.order_items AS oi
    ON oi.product_id = p.product_id
JOIN shop_lab.orders AS o
    ON o.order_id = oi.order_id
WHERE o.status IN ('paid', 'shipped', 'completed')
GROUP BY p.product_id, p.product_name
ORDER BY units_ordered DESC, p.product_id
LIMIT 5;
~~~

The status filter excludes products in pending or cancelled orders. **LIMIT 5** picks the top five products by total ordered units across valid orders.

## 7. Rules to Understand When Using This Dataset

| Scenario | Correct interpretation |
| --- | --- |
| Customer has no orders | Still exists in customers; use LEFT JOIN to find them |
| Product has not been purchased | Still exists in products; does not appear in order_items |
| One order contains multiple products | The order has multiple order_items rows |
| One product is purchased multiple times | Appears across multiple different orders |
| Listed price changes | Past orders retain the purchased price in order_items.unit_price |
| Cancelled order | May still have line items for history; filter status when computing metrics |
| Missing phone number | NULL means no data recorded, distinct from an empty string |
| Current inventory | Not directly derived from summing order_items in this dataset |

**Data loading order** must respect foreign key dependencies: **customers and products → orders → order_items**. When deleting manually, you usually must handle child tables before parent tables due to the ON DELETE RESTRICT constraint.

**This model is simplified for foundational SQL.** A real store may also need shipping addresses, status transition history, payments, promotions, taxes, shipping fees, inventory movements, and return records. Those parts are unnecessary to begin practicing relational queries.

## 8. Common Errors When Preparing the Data

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Database does not exist | CREATE DATABASE has not been run or connected to the wrong server | Create the practice database and connect to the right database |
| relation does not exist | Script has not been run or missing schema prefix | Check tables inside shop_lab; use qualified names such as shop_lab.orders |
| duplicate key value violates unique constraint | Reloaded data into tables that were not reset | Rerun the entire script from the beginning in the practice database |
| violates foreign key constraint | order_id, customer_id, or product_id references a nonexistent record | Verify IDs and data loading order |
| violates check constraint | Invalid quantity/price or status outside the allowed list | Check against CHECK conditions defined at table creation |
| current transaction is aborted | A statement inside BEGIN/COMMIT failed | Run ROLLBACK, fix the failing statement, and rerun |
| Vietnamese characters display incorrectly | SQL file or connection uses an incompatible encoding | Save as UTF-8 and use a UTF-8-capable connection/database |

To inspect a table's structure in PostgreSQL, you can query metadata with SQL:

~~~sql
SELECT column_name, data_type, is_nullable
FROM information_schema.columns
WHERE table_schema = 'shop_lab'
  AND table_name = 'order_items'
ORDER BY ordinal_position;
~~~

In psql, the **\d shop_lab.order_items** command also displays columns, primary keys, and foreign keys. This is a **psql**-specific command, not a standard SQL statement used across all applications.

## 9. Follow-up Exercises

Once the four tables are ready, try answering the questions below using SQL. You can use the queries in section 6 as starting points:

1. How many customers are in **TP. Hồ Chí Minh**?
2. Which products have a **listed price over 1,000,000 VND** and are still active?
3. How many orders has each customer placed, **including customers who have never ordered**?
4. Which orders contain **at least three distinct products**?
5. What is the total value of each order with status **completed**?
6. Among **paid**, **shipped**, and **completed** orders, which product has the highest total quantity sold?
7. Find products that have **never appeared in order_items** and customers who have **never placed an order**.
8. Compare total order values between **02/2026 and 03/2026**, making sure to state which order statuses are included.

After this step, you have a database with **4 linked tables**, containing both records with transactions and records without transactions, multiple order statuses, and multiple price tiers to use throughout the upcoming SQL practice lessons.
