# INNER JOIN and Key-Based Join Conditions in SQL

In a relational database, business information is typically split across multiple tables: a customers table stores customer information, an orders table stores purchase records, and an order-details table stores the products within each order. If a report needs to display **order ID, customer name, and order status**, we must **connect the tables using the relationships between their keys**.

`INNER JOIN` is one of the foundational join operations in SQL. It keeps only **row pairs or combinations that satisfy the join condition**. Using `INNER JOIN` properly requires more than memorizing syntax: a query author must understand primary keys, foreign keys, one-to-many relationships, result granularity, and cases where data does not match or contains `NULL`.

This lesson focuses on **`INNER JOIN` and key-based join conditions**. The main examples run on **PostgreSQL**, while also pointing out commonalities and notable differences in MySQL, SQL Server, and Oracle Database.

## 1. Why Do We Need JOIN?

Suppose a system stores:

**Customers table**

| id | ten_khach_hang |
| ---: | --- |
| 1 | An |
| 2 | Bình |
| 3 | Chi |

**Orders table**

| id | khach_hang_id | tong_tien |
| ---: | ---: | ---: |
| 101 | 1 | 200000 |
| 102 | 1 | 300000 |
| 103 | 2 | 150000 |

In the orders table, `khach_hang_id` stores a **reference key** to the customer, rather than copying the full name and contact details into every order. Splitting tables like this reduces redundancy, protects consistency, and clearly represents relationships between entities.

To view each order's customer name, we can join them:

~~~sql
SELECT
    dh.id AS ma_don_hang,
    kh.ten_khach_hang,
    dh.tong_tien
FROM don_hang AS dh
INNER JOIN khach_hang AS kh
    ON dh.khach_hang_id = kh.id;
~~~

The most important meaning of the condition:

~~~sql
ON dh.khach_hang_id = kh.id
~~~

is that **each customer's order joins only with the exact customer row that its reference key points to**. If you omit or miswrite this condition, the result can multiply rows, pair the wrong customer name, and distort metrics.

## 2. Reviewing Primary Keys and Foreign Keys

Before learning JOINs, distinguish two types of keys:

- **Primary key** (`PRIMARY KEY`): a set of one or more columns that uniquely identifies a row in a table; columns belonging to the primary key cannot be `NULL`.
- **Foreign key** (`FOREIGN KEY`): a set of columns in a child table referencing an appropriate key in a parent table, helping the DBMS protect referential relationships when the constraint is declared and enforced.

Design example:

~~~sql
CREATE TABLE khach_hang (
    id BIGINT PRIMARY KEY,
    ho_ten TEXT NOT NULL
);

CREATE TABLE don_hang (
    id BIGINT PRIMARY KEY,
    khach_hang_id BIGINT NOT NULL,
    tong_tien NUMERIC(12, 2) NOT NULL,
    CONSTRAINT fk_don_hang_khach
        FOREIGN KEY (khach_hang_id) REFERENCES khach_hang(id)
);
~~~

Here:

| Table | Column | Role |
| --- | --- | --- |
| `khach_hang` | `id` | Primary key of customer |
| `don_hang` | `id` | Primary key of order |
| `don_hang` | `khach_hang_id` | Foreign key referencing `khach_hang.id` |

The **one customer – many orders** relationship is depicted as:

~~~mermaid
flowchart LR
    K["khach_hang\nPK: id"] -->|"1 customer can have 0..n orders"| D["don_hang\nPK: id\nFK: khach_hang_id"]
~~~

**Note:** A foreign key column is **not inherently unique** in the child table. Multiple orders can share `khach_hang_id = 1`. That is precisely why a JOIN result can contain multiple rows for the same customer.

A `FOREIGN KEY` constraint and a `JOIN` clause are related concepts with **different responsibilities**: the constraint protects the relationship during data writes; `JOIN` reads data using conditions supplied by the query. A query can still join tables even without a declared foreign key, though in that case the DBMS does not automatically guarantee referential integrity.

## 3. INNER JOIN Syntax

Basic structure:

~~~sql
SELECT column_list
FROM left_table AS a
INNER JOIN right_table AS b
    ON join_condition
WHERE filter_condition
ORDER BY sort_column;
~~~

`INNER JOIN` takes rows from the left table, finds rows in the right table that satisfy the `ON` condition, and produces one result row for **each matching pair of rows**. If one left row matches three right rows, it normally produces three rows; if it matches none, it **does not appear**.

In mainstream database systems, writing `JOIN` without `INNER` usually means the same thing as `INNER JOIN`:

~~~sql
FROM don_hang AS dh
JOIN khach_hang AS kh
    ON dh.khach_hang_id = kh.id
~~~

Even so, while learning the syntax, writing `INNER JOIN` in full helps emphasize **keeping only matching rows**.

### 3.1. Roles of FROM, JOIN, ON, and WHERE

| Clause | Function | Example |
| --- | --- | --- |
| `FROM` | Specifies the initial table/data source | `FROM don_hang AS dh` |
| `INNER JOIN` | Declares the data source to connect | `INNER JOIN khach_hang AS kh` |
| `ON` | Describes the **row-matching condition** | `ON dh.khach_hang_id = kh.id` |
| `WHERE` | Filters results according to business criteria | `WHERE dh.trang_thai = 'MOI'` |
| `SELECT` | Chooses columns/expressions to output | `SELECT dh.id, kh.ho_ten` |

For a pure `INNER JOIN` with ordinary deterministic conditions, placing a filter in `ON` or `WHERE` often yields the same row set. However, the clearest style is to **put the key relationship in `ON`** and business filter conditions in `WHERE`. When switching to `LEFT JOIN`, `ON` vs. `WHERE` placement can significantly change the result.

### 3.2. Using Aliases to Avoid Ambiguity

Many tables share column names like `id`, `ten`, or `ngay_tao`. When joining, specify which table each column belongs to:

~~~sql
SELECT
    dh.id AS don_hang_id,
    kh.id AS khach_hang_id,
    kh.ten_khach_hang
FROM don_hang AS dh
INNER JOIN khach_hang AS kh
    ON dh.khach_hang_id = kh.id;
~~~

`dh` and `kh` are **table aliases** scoped to the query. They keep the SQL concise while making each column's source obvious. `AS don_hang_id` and `AS khach_hang_id` are **result column aliases**, which do not rename physical table columns.

If you write `SELECT id` when both tables have an `id` column, the DBMS usually raises an **ambiguous column reference** error. Qualify columns with table aliases in JOIN queries, especially key columns.

## 4. PostgreSQL Practice Dataset

To keep all examples consistent, we create three temporary tables: customers, orders, and order details. The system serves two different organizations to illustrate key-based joining in a multi-tenant (multi-organization) environment.

~~~sql
CREATE TEMP TABLE khach_hang_join (
    id INTEGER PRIMARY KEY,
    to_chuc_id INTEGER NOT NULL,
    ten_khach_hang TEXT NOT NULL,
    thanh_pho TEXT,
    CONSTRAINT uq_khach_theo_to_chuc UNIQUE (to_chuc_id, id)
);

INSERT INTO khach_hang_join (id, to_chuc_id, ten_khach_hang, thanh_pho)
VALUES
    (1, 10, 'An',   'Hà Nội'),
    (2, 10, 'Bình', 'Đà Nẵng'),
    (3, 10, 'Chi',  'Hà Nội'),
    (4, 20, 'Dung', 'TP.HCM'),
    (5, 20, 'Em',   'TP.HCM'),
    (6, 10, 'Lan',  NULL);

CREATE TEMP TABLE don_hang_join (
    id INTEGER PRIMARY KEY,
    to_chuc_id INTEGER NOT NULL,
    khach_hang_id INTEGER NOT NULL,
    trang_thai TEXT NOT NULL,
    tong_tien NUMERIC(12, 2) NOT NULL CHECK (tong_tien >= 0),
    CONSTRAINT fk_don_khach_cung_to_chuc
        FOREIGN KEY (to_chuc_id, khach_hang_id)
        REFERENCES khach_hang_join(to_chuc_id, id)
);

INSERT INTO don_hang_join
    (id, to_chuc_id, khach_hang_id, trang_thai, tong_tien)
VALUES
    (101, 10, 1, 'MOI',           200000),
    (102, 10, 1, 'DA_THANH_TOAN', 300000),
    (103, 10, 2, 'DA_THANH_TOAN', 150000),
    (104, 20, 4, 'MOI',           400000),
    (105, 20, 4, 'DA_HUY',        500000),
    (106, 10, 3, 'MOI',           120000);

CREATE TEMP TABLE chi_tiet_don_hang_join (
    id INTEGER PRIMARY KEY,
    don_hang_id INTEGER NOT NULL REFERENCES don_hang_join(id),
    ma_san_pham TEXT NOT NULL,
    so_luong INTEGER NOT NULL CHECK (so_luong > 0)
);

INSERT INTO chi_tiet_don_hang_join
    (id, don_hang_id, ma_san_pham, so_luong)
VALUES
    (1001, 101, 'SP_A', 1),
    (1002, 101, 'SP_B', 2),
    (1003, 102, 'SP_A', 3),
    (1004, 103, 'SP_C', 1),
    (1005, 104, 'SP_A', 1),
    (1006, 105, 'SP_A', 1),
    (1007, 105, 'SP_B', 4);
~~~

The tables have different row counts and levels of detail (*grain*):

| Table | Row count | One row represents | Primary key |
| --- | ---: | --- | --- |
| `khach_hang_join` | 6 | One customer | `id` |
| `don_hang_join` | 6 | One order | `id` |
| `chi_tiet_don_hang_join` | 7 | One product line in an order | `id` |

Customer An has two orders (101, 102); customer Dung has two orders (104, 105); customers Em and Lan have no orders yet; orders 101 and 105 have two detail lines; order 106 has no detail lines yet in the practice dataset. These cases demonstrate how **INNER JOIN can drop unmatched rows and repeat multi-matched rows**.

## 5. INNER JOIN Using Foreign Keys and Primary Keys

Query retrieving each order along with its customer's name:

~~~sql
SELECT
    dh.id AS don_hang_id,
    dh.to_chuc_id,
    kh.ten_khach_hang,
    dh.trang_thai,
    dh.tong_tien
FROM don_hang_join AS dh
INNER JOIN khach_hang_join AS kh
    ON dh.khach_hang_id = kh.id
ORDER BY dh.id;
~~~

Result:

| don_hang_id | to_chuc_id | ten_khach_hang | trang_thai | tong_tien |
| ---: | ---: | --- | --- | ---: |
| 101 | 10 | An | MOI | 200000 |
| 102 | 10 | An | DA_THANH_TOAN | 300000 |
| 103 | 10 | Bình | DA_THANH_TOAN | 150000 |
| 104 | 20 | Dung | MOI | 400000 |
| 105 | 20 | Dung | DA_HUY | 500000 |
| 106 | 10 | Chi | MOI | 120000 |

In **this dataset**, `kh.id` is a global primary key, so joining via `dh.khach_hang_id = kh.id` uniquely identifies the right customer for each order. The orders table has six rows and each order has an existing customer, so the result has **six rows**.

**Why does An's name appear twice?** Because the query's current grain is **one row per order**, not per customer. An has two orders, so An's name repeats twice — that is valid data, not a duplicate bug.

### 5.1. Joining Full Keys to Express Organization Scope

Because the schema also has the composite foreign key `(to_chuc_id, khach_hang_id)`, both components can be written explicitly:

~~~sql
SELECT
    dh.id AS don_hang_id,
    dh.to_chuc_id,
    kh.ten_khach_hang
FROM don_hang_join AS dh
INNER JOIN khach_hang_join AS kh
    ON dh.to_chuc_id = kh.to_chuc_id
   AND dh.khach_hang_id = kh.id
ORDER BY dh.id;
~~~

On this table, the result is the same as joining only on `id`, because `kh.id` is already globally unique across the table and the composite foreign key constraint ensures each order points to a customer in the same organization. Writing the full key pair **makes the per-organization invariant explicit**; more importantly, in models where customer codes are only unique *within each organization*, joining all key components is **mandatory to avoid mismatched joins**.

### 5.2. Table Order in INNER JOIN

~~~sql
FROM don_hang_join AS dh
INNER JOIN khach_hang_join AS kh
    ON dh.khach_hang_id = kh.id
~~~

and:

~~~sql
FROM khach_hang_join AS kh
INNER JOIN don_hang_join AS dh
    ON kh.id = dh.khach_hang_id
~~~

both match the same row pairs under the same equality condition in this example. As a set of row pairs, INNER JOIN is commutative under standard relational semantics; however, **column order in `SELECT *`**, display row order when `ORDER BY` is omitted, and execution plans may differ. When stable order is required, always use `ORDER BY`; when a stable column interface is required, list columns explicitly.

## 6. INNER JOIN Keeps Matching Rows and Drops Unmatched Rows

Looking from the customers table side:

~~~sql
SELECT
    kh.id AS khach_hang_id,
    kh.ten_khach_hang,
    dh.id AS don_hang_id
FROM khach_hang_join AS kh
INNER JOIN don_hang_join AS dh
    ON dh.khach_hang_id = kh.id
ORDER BY kh.id, dh.id;
~~~

The result has six order rows, representing only the **four** customers who have orders: An, Bình, Chi, and Dung. Customers Em and Lan do not appear, because **no order row matches their key**.

This is the fundamental property:

> `INNER JOIN` keeps **row combinations where the `ON` condition evaluates to `TRUE`**, and does not keep left or right rows that have no match.

If the requirement is "a list of customers who have purchased at least once", INNER JOIN can be combined with `DISTINCT`, or `EXISTS` can be used:

~~~sql
SELECT DISTINCT
    kh.id,
    kh.ten_khach_hang
FROM khach_hang_join AS kh
INNER JOIN don_hang_join AS dh
    ON dh.khach_hang_id = kh.id
ORDER BY kh.id;
~~~

The result consists of An, Bình, Chi, Dung — one row per customer.

Or:

~~~sql
SELECT kh.id, kh.ten_khach_hang
FROM khach_hang_join AS kh
WHERE EXISTS (
    SELECT 1
    FROM don_hang_join AS dh
    WHERE dh.khach_hang_id = kh.id
)
ORDER BY kh.id;
~~~

`EXISTS` directly checks "is there at least one order?" without generating multiple rows and then deduplicating them. When no order columns are needed, this approach usually communicates intent more clearly. One should not claim it is always faster; performance depends on indexes, data, and the optimizer.

### 6.1. What If Customers Without Orders Must Be Kept?

If the requirement changes to "**all customers**, including those with no orders", `INNER JOIN` is not enough. Consider `LEFT JOIN`:

~~~sql
SELECT
    kh.id,
    kh.ten_khach_hang,
    dh.id AS don_hang_id
FROM khach_hang_join AS kh
LEFT JOIN don_hang_join AS dh
    ON dh.khach_hang_id = kh.id
ORDER BY kh.id, dh.id;
~~~

Customers Em and Lan are preserved with `don_hang_id = NULL` in the extended rows. That is **a different requirement** from INNER JOIN; do not treat INNER JOIN omitting non-purchasing customers as a bug when the query is intended to find customers with orders.

### 6.2. Child Rows Without Parents and the Role of FOREIGN KEY

In the dataset above, `don_hang_join.khach_hang_id` is `NOT NULL` and protected by a foreign key to the customers table. Therefore, under normal conditions you cannot insert an order whose customer does not exist within the referenced scope. For example:

~~~sql
-- Expected to be rejected because there is no customer id 999 in organization 10:
-- INSERT INTO don_hang_join
--     (id, to_chuc_id, khach_hang_id, trang_thai, tong_tien)
-- VALUES (199, 10, 999, 'MOI', 100000);
~~~

If a database **lacks or temporarily does not enforce** foreign keys, *orphan* rows can exist; when INNER JOINing orders with customers, order rows without a matching customer will not appear. This can cause reports to undercount relative to the source table.

If a foreign key column allows `NULL`, the expression `dh.khach_hang_id = kh.id` evaluates to `UNKNOWN` for rows with a `NULL` foreign key, so those rows have **no matching pair** under standard equality.

## 7. One-to-One, One-to-Many, and Many-to-Many Determine JOIN Row Counts

A JOIN does not "preserve the left table's row count" as a general rule. Row count depends on **how many row pairs satisfy the condition**.

### 7.1. Joining from Orders to Customers: Many-to-One

Each order has one `khach_hang_id`, and `kh.id` is unique:

~~~sql
SELECT dh.id, kh.ten_khach_hang
FROM don_hang_join AS dh
INNER JOIN khach_hang_join AS kh
    ON dh.khach_hang_id = kh.id;
~~~

Each order has **at most one** matching customer. Because the current data has complete valid foreign keys, six orders produce six rows.

### 7.2. Joining from Customers to Orders: One-to-Many

~~~sql
SELECT kh.id, kh.ten_khach_hang, dh.id AS don_hang_id
FROM khach_hang_join AS kh
INNER JOIN don_hang_join AS dh
    ON kh.id = dh.khach_hang_id;
~~~

Customers An and Dung each produce **two rows** because they have two orders. Customers without orders produce **zero rows**. The result grain is order with customer info, even though `FROM` starts with the customers table.

### 7.3. Joining One Order to Many Detail Lines

~~~sql
SELECT
    dh.id AS don_hang_id,
    ct.id AS chi_tiet_id,
    ct.ma_san_pham,
    ct.so_luong
FROM don_hang_join AS dh
INNER JOIN chi_tiet_don_hang_join AS ct
    ON ct.don_hang_id = dh.id
ORDER BY dh.id, ct.id;
~~~

Result:

| don_hang_id | chi_tiet_id | ma_san_pham | so_luong |
| ---: | ---: | --- | ---: |
| 101 | 1001 | SP_A | 1 |
| 101 | 1002 | SP_B | 2 |
| 102 | 1003 | SP_A | 3 |
| 103 | 1004 | SP_C | 1 |
| 104 | 1005 | SP_A | 1 |
| 105 | 1006 | SP_A | 1 |
| 105 | 1007 | SP_B | 4 |

There are **seven rows**, because the total number of detail lines is seven. Orders 101 and 105 appear twice, while order 106 **does not appear** because it has no detail lines yet.

This is a crucial point to remember before combining data for reporting: if a query needs **one row per order**, joining to the details table without aggregating first turns the result into **one row per detail line**.

### 7.4. Many-to-Many via a Junction Table

One product can appear in multiple orders; one order can contain multiple products. That relationship is usually designed using a **junction table** `chi_tiet_don_hang`:

~~~mermaid
flowchart LR
    D["don_hang\nPK: id"] -->|"1..n detail lines"| CT["chi_tiet_don_hang\nFK: don_hang_id\nFK: ma_san_pham"]
    P["san_pham\nPK: ma_san_pham"] -->|"1..n detail lines"| CT
~~~

In the practice dataset, `ma_san_pham` is a string value and does **not yet** declare a foreign key to a `san_pham` table. The diagram illustrates the common relational model when an application has a products table and corresponding constraints; it does not imply that the example already created a products table. If you need to query product names, a catalog table and join condition `ct.ma_san_pham = sp.ma_san_pham` with matching keys and data types must exist.

## 8. Joining Three Tables and Identifying the Result Grain

Combining customers, orders, and details:

~~~sql
SELECT
    kh.ten_khach_hang,
    dh.id AS don_hang_id,
    ct.ma_san_pham,
    ct.so_luong
FROM khach_hang_join AS kh
INNER JOIN don_hang_join AS dh
    ON dh.to_chuc_id = kh.to_chuc_id
   AND dh.khach_hang_id = kh.id
INNER JOIN chi_tiet_don_hang_join AS ct
    ON ct.don_hang_id = dh.id
ORDER BY dh.id, ct.id;
~~~

One result row now corresponds to **one order detail line with order and customer information**. There are seven rows — not six customers or six orders. Customer Chi, despite having order 106, **does not appear** because order 106 has no details yet; Em and Lan do not appear either because they have no orders.

This can be illustrated with a step-by-step diagram:

~~~mermaid
flowchart TD
    A["6 customers"] --> B["JOIN orders via FK = PK"]
    B --> C["6 matching rows: 6 orders from 4 customers"]
    C --> D["JOIN details via don_hang_id = id"]
    D --> E["7 matching rows: 7 detail lines from 5 orders"]
    E --> F["Grain: 1 row / order detail line"]
~~~

**Do not use `SELECT DISTINCT kh.ten_khach_hang, dh.id, ct.ma_san_pham` as a generic way to fix row counts.** If an order has two lines with the same product code but different details, `DISTINCT` can drop lines needed for calculations. Conversely, if you select the detail primary key `ct.id` as well, the rows are already distinct, so `DISTINCT` reduces nothing.

### 8.1. To Get One Row per Order, Use GROUP BY

Example computing total item quantity for orders **that have details**:

~~~sql
SELECT
    dh.id AS don_hang_id,
    kh.ten_khach_hang,
    SUM(ct.so_luong) AS tong_so_luong
FROM don_hang_join AS dh
INNER JOIN khach_hang_join AS kh
    ON kh.to_chuc_id = dh.to_chuc_id
   AND kh.id = dh.khach_hang_id
INNER JOIN chi_tiet_don_hang_join AS ct
    ON ct.don_hang_id = dh.id
GROUP BY dh.id, kh.ten_khach_hang
ORDER BY dh.id;
~~~

The result contains five orders (101–105). For order 101, total quantity is `3`; for order 105, it is `5`. Order 106 has no details, so INNER JOIN excludes it from grouping.

If you need **all six orders**, including orders without details yet, consider a `LEFT JOIN` from orders to details and `COALESCE(SUM(ct.so_luong), 0)` when the business treats an order without details as having a total quantity of 0. That is a change in result scope, not merely swapping `INNER` for `LEFT` without considering `NULL`.

### 8.2. To Get One Row per Customer, Aggregate at the Customer Grain

~~~sql
SELECT
    kh.id AS khach_hang_id,
    kh.ten_khach_hang,
    COUNT(dh.id) AS so_don,
    SUM(dh.tong_tien) AS tong_gia_tri_don
FROM khach_hang_join AS kh
INNER JOIN don_hang_join AS dh
    ON dh.khach_hang_id = kh.id
GROUP BY kh.id, kh.ten_khach_hang
ORDER BY kh.id;
~~~

Result:

| khach_hang_id | ten_khach_hang | so_don | tong_gia_tri_don |
| ---: | --- | ---: | ---: |
| 1 | An | 2 | 500000 |
| 2 | Bình | 1 | 150000 |
| 3 | Chi | 1 | 120000 |
| 4 | Dung | 2 | 900000 |

Em and Lan have no orders, so they do not appear. The monetary figure here is the **total order value** stored in `tong_tien`, not automatically recognized revenue; status/refund conditions must be added if the business requires them.

## 9. Join Conditions Must Rely on Keys, Not Superficial Similarity

A dangerous mistake is joining two tables on columns that look related but **do not properly identify rows**.

### 9.1. Joining by Name Instead of ID

Do not write:

~~~sql
-- Bad design example if both tables store customer names:
-- ON dh.ten_khach_hang = kh.ten_khach_hang
~~~

Customer names can collide, change, vary in whitespace, Vietnamese diacritics, spelling, or be `NULL`. Joining by name can create false pairs or miss the right customer. Once you have the `don_hang.khach_hang_id -> khach_hang.id` relationship, use **a stable key protected by the DBMS**.

### 9.2. Mistakenly Joining Two Primary Keys

This error looks plausible but is semantically wrong:

~~~sql
-- Wrong relationship:
-- FROM don_hang_join AS dh
-- JOIN khach_hang_join AS kh
--   ON dh.id = kh.id
~~~

`dh.id` is the **order** ID, while `kh.id` is the **customer** ID. Two columns sharing the name `id` do not mean they are related. The right condition is:

~~~sql
ON dh.khach_hang_id = kh.id
~~~

Read the **foreign keys in the schema** to determine which columns to join on, instead of joining columns with matching data types or identical names.

### 9.3. Composite Keys: All Components Must Be Used

Suppose another system assigns customer codes **per organization**, so the same code `KH001` can exist in both organization 10 and organization 20. Create a standalone illustration:

~~~sql
CREATE TEMP TABLE khach_theo_to_chuc (
    to_chuc_id INTEGER NOT NULL,
    ma_khach TEXT NOT NULL,
    ten TEXT NOT NULL,
    PRIMARY KEY (to_chuc_id, ma_khach)
);

INSERT INTO khach_theo_to_chuc
    (to_chuc_id, ma_khach, ten)
VALUES
    (10, 'KH001', 'An'),
    (20, 'KH001', 'Dung'),
    (10, 'KH002', 'Bình');

CREATE TEMP TABLE don_theo_to_chuc (
    id INTEGER PRIMARY KEY,
    to_chuc_id INTEGER NOT NULL,
    ma_khach TEXT NOT NULL,
    CONSTRAINT fk_don_khach_ma_ghep
        FOREIGN KEY (to_chuc_id, ma_khach)
        REFERENCES khach_theo_to_chuc(to_chuc_id, ma_khach)
);

INSERT INTO don_theo_to_chuc (id, to_chuc_id, ma_khach)
VALUES (201, 10, 'KH001'), (202, 20, 'KH001'), (203, 10, 'KH002');
~~~

If you JOIN **only on `ma_khach`**:

~~~sql
SELECT d.id AS don_id, d.to_chuc_id, k.to_chuc_id AS to_chuc_khach, k.ten
FROM don_theo_to_chuc AS d
INNER JOIN khach_theo_to_chuc AS k
    ON d.ma_khach = k.ma_khach
ORDER BY d.id, k.to_chuc_id;
~~~

Order 201 belongs to organization 10 and carries code `KH001`, yet it will match **both An in organization 10 and Dung in organization 20**. Order 202 also matches both. The result has **five rows** instead of three: a case of **row multiplication and cross-organization mismatching**.

The right condition:

~~~sql
SELECT
    d.id AS don_id,
    d.to_chuc_id,
    k.ten AS ten_khach
FROM don_theo_to_chuc AS d
INNER JOIN khach_theo_to_chuc AS k
    ON d.to_chuc_id = k.to_chuc_id
   AND d.ma_khach = k.ma_khach
ORDER BY d.id;
~~~

Returns exactly three rows:

| don_id | to_chuc_id | ten_khach |
| ---: | ---: | --- |
| 201 | 10 | An |
| 202 | 20 | Dung |
| 203 | 10 | Bình |

**Rule:** if the referencing key is a **composite `(A, B)`**, the join condition must match **both `A` and `B`** according to the relationship. Omitting a component can yield syntactically valid output that is corrupt data and dangerous in multi-customer/multi-tenant systems.

### 9.4. Matching Numeric IDs Alone Do Not Establish a Relationship

One line-item table has `don_hang_id = 101`, while another table has `khach_hang_id = 101`: two equal numbers do not establish an automatic relationship. You must verify each column's **meaning and scope**, especially in systems where multiple tables auto-generate IDs starting from 1.

## 10. Using ON, USING, and Legacy WHERE Join Syntax

### 10.1. Preferred Explicit Style: INNER JOIN ... ON

~~~sql
SELECT dh.id, kh.ten_khach_hang
FROM don_hang_join AS dh
INNER JOIN khach_hang_join AS kh
    ON dh.khach_hang_id = kh.id;
~~~

Its advantage is that **the relationship sits right next to the joined table**, making the query easier to read and maintain as more tables are added.

### 10.2. USING When Both Sides Share the Same Column Name and Meaning

`USING (column_name)` is a shorthand supported by some DBMSs when **the join column has the same name in both tables**. Example with two standalone tables:

~~~sql
CREATE TEMP TABLE phong_ban_join (
    phong_ban_id INTEGER PRIMARY KEY,
    ten_phong TEXT NOT NULL
);

CREATE TEMP TABLE nhan_vien_join (
    id INTEGER PRIMARY KEY,
    phong_ban_id INTEGER,
    ten_nhan_vien TEXT NOT NULL
);

INSERT INTO phong_ban_join VALUES
    (10, 'Kỹ thuật'),
    (20, 'Kinh doanh');

INSERT INTO nhan_vien_join VALUES
    (1, 10, 'An'),
    (2, 10, 'Bình'),
    (3, 20, 'Chi');

SELECT phong_ban_id, nv.ten_nhan_vien, pb.ten_phong
FROM nhan_vien_join AS nv
INNER JOIN phong_ban_join AS pb
    USING (phong_ban_id)
ORDER BY nv.id;
~~~

In PostgreSQL, `USING (phong_ban_id)` is equivalent in matching semantics to:

~~~sql
ON nv.phong_ban_id = pb.phong_ban_id
~~~

when both sides share the same column name. With `SELECT *`, `USING` also affects **output column presentation**: the column in `USING` normally appears only once, unlike `ON`, which leaves both source columns. `USING` is not directly applicable to `dh.khach_hang_id = kh.id` because the column names differ.

Not all DBMSs support `USING` with the same syntax: PostgreSQL, MySQL, and Oracle support corresponding forms; SQL Server typically uses `ON` instead of `USING`.

### 10.3. Legacy JOIN Conditions Written in WHERE

Some legacy SQL code:

~~~sql
SELECT dh.id, kh.ten_khach_hang
FROM don_hang_join AS dh, khach_hang_join AS kh
WHERE dh.khach_hang_id = kh.id;
~~~

In terms of the set of row pairs, this can produce the same result as the key-based INNER JOIN above. However, commas between tables make it easy for readers to miss a join condition—especially with many tables—and an omission produces a **Cartesian product**. Explicit `INNER JOIN ... ON` syntax should generally be preferred in new code.

## 11. CROSS JOIN and the Damage of Missing Join Conditions

When no relationship constrains row pairs, each left row can pair with **every** right row:

~~~sql
SELECT
    dh.id AS don_id,
    kh.id AS khach_id
FROM don_hang_join AS dh
CROSS JOIN khach_hang_join AS kh;
~~~

With six orders and six customers, `CROSS JOIN` produces **36 pairs**. This is valid when all combinations are genuinely desired (such as generating a table of all product–color pairs), but wrong when trying to display each order's customer name.

### 11.1. INNER JOIN with an Always-True Condition

~~~sql
SELECT COUNT(*) AS so_cap
FROM don_hang_join AS dh
INNER JOIN khach_hang_join AS kh
    ON TRUE;
~~~

The result is `36` on the sample dataset, the same as `CROSS JOIN`. Having the words `INNER JOIN` in an SQL statement **does not guarantee** the join condition is right; **the content of `ON`** determines which rows match.

### 11.2. Risk of Explosive Row Growth

If table A has 100,000 rows and table B has 50,000 rows, the theoretical Cartesian product has **5 billion pairs** before filters or limits. The optimizer may apply suitable filters earlier, yet a join missing a key condition still risks massive resource consumption or incorrect metrics.

When a JOIN query suddenly returns more rows than expected, inspect **the `ON` condition** rather than rushing to add `DISTINCT` to hide the symptom.

## 12. NULL in Key-Based Join Conditions

The common condition:

~~~sql
ON a.ma_tham_chieu = b.ma
~~~

uses the `=` operator. In SQL's three-valued logic, if either side is `NULL`, the comparison evaluates to **`UNKNOWN`**, not `TRUE`. Because INNER JOIN keeps only pairs whose `ON` condition evaluates to `TRUE`, such rows do not match.

Standalone example:

~~~sql
CREATE TEMP TABLE nhom_ma_join (
    id INTEGER PRIMARY KEY,
    ma TEXT
);

CREATE TEMP TABLE nhan_ma_join (
    id INTEGER PRIMARY KEY,
    ma TEXT
);

INSERT INTO nhom_ma_join VALUES (1, 'A'), (2, NULL);
INSERT INTO nhan_ma_join VALUES (10, 'A'), (11, NULL);

SELECT a.id AS id_nhom, b.id AS id_nhan
FROM nhom_ma_join AS a
INNER JOIN nhan_ma_join AS b
    ON a.ma = b.ma
ORDER BY a.id, b.id;
~~~

The result contains only pair `(1, 10)` because `'A' = 'A'`. Two `NULL` values **do not match each other under `=`**.

### 12.1. NULL-Safe Equality Is Not Always Right for Business Keys

In PostgreSQL, you can write:

~~~sql
ON a.ma IS NOT DISTINCT FROM b.ma
~~~

This expression treats two `NULL`s as **not distinct** for comparison purposes, so the example above would also include pair `(2, 11)`. However:

**Two unknown values do not mean two entities share the same code.** For PK/FK relationships, matching all `NULL` records with each other is usually **wrong for the business** and can cause massive row multiplication. Do not mechanically replace `=` joins with null-safe equality; use it only when the business rule truly defines two missing markers as a valid join key.

Different DBMSs have different syntax for null-safe `NULL` comparisons. More important than syntax is defining **what constitutes a key match** in the schema.

### 12.2. Avoid COALESCE to a Sentinel Code When Joining

~~~sql
-- Dangerous if '-1' could be a real code value:
-- ON COALESCE(a.ma, '-1') = COALESCE(b.ma, '-1')
~~~

This can make two `NULL`s match each other and also make `NULL` match **the real value `'-1'`**. It can corrupt relationships, generate spurious rows, and hurt index usability. If missing keys must be handled, address them in the data model and explicit business conditions.

## 13. Combining INNER JOIN with WHERE

The `ON` clause expresses the **join relationship**, while `WHERE` typically filters according to query criteria:

~~~sql
SELECT
    dh.id AS don_id,
    kh.ten_khach_hang,
    dh.tong_tien
FROM don_hang_join AS dh
INNER JOIN khach_hang_join AS kh
    ON dh.khach_hang_id = kh.id
WHERE dh.to_chuc_id = 10
  AND dh.trang_thai = 'DA_THANH_TOAN'
ORDER BY dh.id;
~~~

The result includes An's order 102 and Bình's order 103. The condition ensuring the customer belongs to the same organization can still be stated in `ON` when needed, especially with composite keys and tenancy scoping:

~~~sql
FROM don_hang_join AS dh
INNER JOIN khach_hang_join AS kh
    ON kh.to_chuc_id = dh.to_chuc_id
   AND kh.id = dh.khach_hang_id
WHERE dh.to_chuc_id = 10
  AND dh.trang_thai = 'DA_THANH_TOAN'
~~~

### 13.1. AND/OR Must Be Parenthesized Properly

Suppose the requirement is "organization 10, orders in status NEW (`MOI`) or PAID (`DA_THANH_TOAN`)". Write:

~~~sql
WHERE dh.to_chuc_id = 10
  AND (
      dh.trang_thai = 'MOI'
      OR dh.trang_thai = 'DA_THANH_TOAN'
  )
~~~

Or:

~~~sql
WHERE dh.to_chuc_id = 10
  AND dh.trang_thai IN ('MOI', 'DA_THANH_TOAN')
~~~

If parentheses are missing:

~~~sql
-- Bug-prone: OR can pull orders outside organization 10 into the result.
WHERE dh.to_chuc_id = 10
  AND dh.trang_thai = 'MOI'
   OR dh.trang_thai = 'DA_THANH_TOAN'
~~~

`AND` has higher precedence than `OR`, allowing PAID orders from other organizations to be selected as well. Even with a correct JOIN condition, **a flawed filter condition still yields wrong results**. In multi-organization systems, this is also an authorization and data-isolation issue.

### 13.2. INNER JOIN vs. LEFT JOIN Differences Between ON and WHERE

With `INNER JOIN`, placing `dh.trang_thai = 'MOI'` in `ON` or in `WHERE` generally yields the same matching row pairs for ordinary conditions without specialized handling.

With `LEFT JOIN`, however, a condition on the right table in `ON` decides **which right rows match**, whereas a condition in `WHERE` can eliminate left rows that had no match. Therefore, do not casually move conditions between `ON` and `WHERE` when changing join types. This section focuses on INNER JOIN; keep this distinction in mind to avoid forming habits that cause bugs when working with other join types.

## 14. Checking Row Counts and Detecting Broken JOINs

Several queries help verify **granularity and key relationships**.

### 14.1. Counting Rows Before and After JOIN

~~~sql
SELECT COUNT(*) AS so_khach
FROM khach_hang_join;
-- 6

SELECT COUNT(*) AS so_don
FROM don_hang_join;
-- 6

SELECT COUNT(*) AS so_dong_sau_join
FROM don_hang_join AS dh
INNER JOIN khach_hang_join AS kh
    ON dh.khach_hang_id = kh.id;
-- 6
~~~

The third query returns six because in the sample data **every order has exactly one matching customer**. Do not conclude "INNER JOIN always returns the same row count as the left table"; that is only a consequence of **unique customer keys and valid order foreign keys** in this case.

### 14.2. Counting Total Rows vs. Distinct Keys

~~~sql
SELECT
    COUNT(*) AS so_dong,
    COUNT(DISTINCT kh.id) AS so_khach,
    COUNT(DISTINCT dh.id) AS so_don
FROM khach_hang_join AS kh
INNER JOIN don_hang_join AS dh
    ON dh.khach_hang_id = kh.id;
~~~

Result:

| so_dong | so_khach | so_don |
| ---: | ---: | ---: |
| 6 | 4 | 6 |

Row count equals the number of orders; customer count is smaller because one customer has multiple orders. This is useful evidence for understanding grain, not universal proof that every record joined properly: in real data, missing rows and duplicated rows can coincidentally make total counts match expectations.

### 14.3. Finding Orders Dropped by INNER JOIN

If there is no foreign key or data inconsistency is suspected, you can use `LEFT JOIN` to detect **orders without a matching customer**:

~~~sql
SELECT
    dh.id AS don_hang_id,
    dh.khach_hang_id
FROM don_hang_join AS dh
LEFT JOIN khach_hang_join AS kh
    ON dh.to_chuc_id = kh.to_chuc_id
   AND dh.khach_hang_id = kh.id
WHERE kh.id IS NULL;
~~~

With the current dataset the result is empty, because the composite foreign key is valid. On unconstrained data, this query detects orders that fail to match a customer under the chosen condition. Note that `kh.id` is a non-`NULL` primary key, so checking `IS NULL` on that column is a reliable indicator of no match in `LEFT JOIN`.

### 14.4. Finding Non-Unique Join Keys on the Expected "One" Side

Suppose you use a customer catalog table without a uniqueness constraint:

~~~sql
SELECT
    to_chuc_id,
    ma_khach,
    COUNT(*) AS so_hang
FROM khach_theo_to_chuc
GROUP BY to_chuc_id, ma_khach
HAVING COUNT(*) > 1;
~~~

On data obeying our schema, the query is empty because `PRIMARY KEY (to_chuc_id, ma_khach)` prevents duplicates. But on unkeyed imports or staging tables, this count finds **key tuples appearing more than once** before using them as the "one" side of a JOIN.

**Do not use `SELECT DISTINCT` to hide bad pairs caused by missing components in a JOIN condition**: it can make row counts look plausible while still linking the wrong entities and computing wrong sums.

## 15. JOIN Can Distort SUM and COUNT If Grain Is Ignored

A classic bug is summing a column belonging to the **orders table** after joining to the **details table**, without accounting for each order having multiple detail lines.

~~~sql
SELECT
    SUM(dh.tong_tien) AS tong_co_the_bi_nhan
FROM don_hang_join AS dh
INNER JOIN chi_tiet_don_hang_join AS ct
    ON ct.don_hang_id = dh.id;
~~~

In our dataset:

- Order 101 has two detail lines, so `tong_tien = 200000` is added **twice**.
- Order 105 has two detail lines, so `tong_tien = 500000` is added **twice**.
- Order 106 has no details, so it is not added.

The expression above evaluates to **2,250,000**, not the sum of the six orders. The sum of `tong_tien` across the entire orders table is **1,670,000**; the sum of the **five orders that have details** is **1,550,000**. The difference is not a bug in `SUM`, but a result of **JOIN changing the granularity of the row set**.

### 15.1. Summing at the Right Grain

If the requirement is **total value of all orders**, do not join details:

~~~sql
SELECT SUM(tong_tien) AS tong_gia_tri
FROM don_hang_join;
-- 1670000
~~~

If the requirement is **total value of orders that have at least one detail line**, you can use `EXISTS`:

~~~sql
SELECT SUM(dh.tong_tien) AS tong_gia_tri_don_co_chi_tiet
FROM don_hang_join AS dh
WHERE EXISTS (
    SELECT 1
    FROM chi_tiet_don_hang_join AS ct
    WHERE ct.don_hang_id = dh.id
);
-- 1550000
~~~

Or obtain the distinct order IDs that have details first and then aggregate by order. What matters is counting **each order only once** when the monetary amount belongs to the order grain.

### 15.2. Do Not Assume SUM(DISTINCT tong_tien) Fixes It

~~~sql
-- Should not be used as an order total formula:
-- SUM(DISTINCT dh.tong_tien)
~~~

`SUM(DISTINCT tong_tien)` removes **equal monetary values**, not duplicate **order IDs**. If two distinct orders both happen to total 200,000, one of them gets dropped from the sum even though they are **two valid orders**. You must aggregate or select rows by **order key**, not by monetary value.

### 15.3. Joining Multiple 1–n Child Tables to One Parent Table

Suppose in addition to order details, an order can have multiple payment attempts or multiple shipment events. Joining two 1–n child tables to orders at the same time can produce the **product of row counts** across the child rows: an order with 3 detail lines and 2 payments can produce **6 rows**.

When two independent metrics are needed, you should generally **aggregate each child table to one row per order before joining**:

~~~sql
-- General pattern; bang_thanh_toan is an illustrative table name.
WITH so_luong_theo_don AS (
    SELECT don_hang_id, SUM(so_luong) AS tong_so_luong
    FROM chi_tiet_don_hang_join
    GROUP BY don_hang_id
),
tien_thanh_toan_theo_don AS (
    SELECT don_hang_id, SUM(so_tien) AS tong_da_thanh_toan
    FROM bang_thanh_toan
    GROUP BY don_hang_id
)
SELECT
    dh.id,
    ct.tong_so_luong,
    tt.tong_da_thanh_toan
FROM don_hang_join AS dh
INNER JOIN so_luong_theo_don AS ct
    ON ct.don_hang_id = dh.id
INNER JOIN tien_thanh_toan_theo_don AS tt
    ON tt.don_hang_id = dh.id;
~~~

This general query requires `bang_thanh_toan(don_hang_id, so_tien)` to exist in order to run. It illustrates a principle: **each CTE brings its data to the order grain**, so joining the aggregated results does not multiply payments by detail line counts. With `INNER JOIN`, only orders that have both details and payments are kept; if you want to keep orders missing either type of data, you need `LEFT JOIN` and appropriate `NULL` handling.

## 16. SELF JOIN: Joining a Table to Itself by Key

An employees table can store `quan_ly_id` referencing `id` of another employee in **that same table**:

~~~sql
CREATE TEMP TABLE nhan_vien_tu_ghep (
    id INTEGER PRIMARY KEY,
    ten TEXT NOT NULL,
    quan_ly_id INTEGER REFERENCES nhan_vien_tu_ghep(id)
);

INSERT INTO nhan_vien_tu_ghep (id, ten, quan_ly_id)
VALUES
    (1, 'An', NULL),
    (2, 'Bình', 1),
    (3, 'Chi', 1),
    (4, 'Dung', 2);
~~~

To find employees who have a manager and their manager's name:

~~~sql
SELECT
    nv.id,
    nv.ten AS ten_nhan_vien,
    ql.ten AS ten_quan_ly
FROM nhan_vien_tu_ghep AS nv
INNER JOIN nhan_vien_tu_ghep AS ql
    ON nv.quan_ly_id = ql.id
ORDER BY nv.id;
~~~

The result includes Bình → An, Chi → An, and Dung → Bình. An has no manager (`quan_ly_id = NULL`), so An does not appear in INNER JOIN.

**A Self JOIN is still a key-based join**, except you must assign **two distinct aliases** (`nv` and `ql`) to distinguish the roles of the two table references. If the requirement is to display top-level employees without a manager as well, use `LEFT JOIN` instead of `INNER JOIN`.

## 17. INNER JOIN and Other Types of JOIN

To choose appropriately, know that INNER JOIN belongs to a family of join operations:

| JOIN type | Core meaning | Common use case |
| --- | --- | --- |
| **INNER JOIN** | Keep only row pairs whose join condition is true | Orders with existing customer names |
| **LEFT JOIN** | Keep all left-table rows, even with no matching right row | List of all customers, including those who have not purchased |
| **RIGHT JOIN** | Keep all right-table rows, even with no matching left row | Can be rewritten as LEFT JOIN by swapping table order |
| **FULL OUTER JOIN** | Keep unmatched rows on both sides | Reconciling two sources; support varies by DBMS |
| **CROSS JOIN** | Generate all combinations of two tables | Generating combinations or intentional Cartesian operations |

In this lesson, the goal is to understand **INNER JOIN**: each result row exists because of **a key-matched pair of rows**. When a problem requires keeping unmatched records, finding missing relationships, or computing at a different grain, you must switch to another JOIN type or use `NOT EXISTS` to find missing items.

### 17.1. INNER JOIN Is Not the Intersection of Two Whole Tables

`INNER JOIN` is sometimes explained as the "intersection between two tables". That phrasing is helpful as an initial mental picture, yet easily misleading: two tables can have **different column sets**, and INNER JOIN builds **matched row pairs according to a condition**, rather than returning identical rows present in both tables like the set operator `INTERSECT`.

A customer with two orders appears in **two row pairs**, even though that customer record appears only once in the customers table. This is why you should always visualize **the join relationship and matching pair counts**, rather than only drawing two overlapping circles.

## 18. INNER JOIN Performance: Keys, Indexes, and Execution Plans

A properly written `INNER JOIN` can process very large tables. Performance depends on table size, key distribution, filter predicates, indexes, and the algorithm chosen by the optimizer.

### 18.1. Indexes Support Key Lookups

- The primary key `khach_hang.id` is normally backed by a unique index.
- For joins like `don_hang.khach_hang_id = khach_hang.id`, an **index on the foreign key in the orders table** can help when looking up a customer's orders, filtering from the customers side, or performing referential constraint checks.
- In PostgreSQL, declaring a `FOREIGN KEY` **does not automatically create an index on the child table's foreign key column**. You can consider creating:

~~~sql
CREATE INDEX idx_don_hang_join_khach
ON don_hang_join (khach_hang_id);
~~~

With a composite key model and queries always scoped by organization:

~~~sql
CREATE INDEX idx_don_hang_join_theo_to_chuc_khach
ON don_hang_join (to_chuc_id, khach_hang_id);
~~~

These two indexes are **design examples**, not advice to create both on every table. Indexes carry storage and write-update costs; choosing column order and index count should be based on common queries, filter predicates, and actual plans. On small temporary tables with only a few rows like in this lesson, PostgreSQL may choose a sequential table scan instead of an index, which is completely normal.

### 18.2. The Physical JOIN Algorithm May Differ from the Written SQL

DBMSs typically have physical strategies such as:

- **Nested loop join:** takes rows from one side and looks up matches on the other; often suitable when the outer input is small and an index exists.
- **Hash join:** builds a hash structure by key from one source and probes rows from the other; often useful for equality key joins on large sets.
- **Merge join:** merges two inputs already ordered suitably by key; can be efficient when inputs are pre-sorted on the join key.

All three can execute **the exact same INNER JOIN semantics**. SQL authors should not choose join syntax based on guessing that a specific physical operator is forced.

### 18.3. EXPLAIN in PostgreSQL

~~~sql
EXPLAIN
SELECT
    dh.id,
    kh.ten_khach_hang
FROM don_hang_join AS dh
INNER JOIN khach_hang_join AS kh
    ON dh.khach_hang_id = kh.id
WHERE dh.to_chuc_id = 10;
~~~

`EXPLAIN` shows the estimated plan, such as how both tables are read, row estimates, and the JOIN algorithm. `EXPLAIN ANALYZE` actually executes the query to collect actual row counts and timings, so use it only in appropriate environments and statements.

When optimizing:

1. Verify **the right key join condition** first;
2. Verify **the desired grain**, input row counts, and post-JOIN row count;
3. Check whether filter predicates logically reduce rows substantially before the JOIN;
4. Inspect the execution plan, statistics, and appropriate indexes;
5. Measure on realistic workloads, instead of assuming adding `DISTINCT` or adding indexes is always faster.

### 18.4. Functions or Casts in JOIN Conditions

~~~sql
-- Example of a relationship depending on normalized text data:
-- ON lower(a.ma_khach) = lower(b.ma_khach)
~~~

If the schema truly has identifying keys, join on **normalized, constraint-protected keys** rather than applying functions to every row for comparison. Functions or casts on join columns can increase CPU cost and make standard indexes less effective, alongside risks of unintended matches due to case rules and collations. If you must join data from two systems with different codes, use a **controlled data mapping/normalization step**, rather than treating `lower` or `replace` as a universally valid identity-matching formula.

## 19. Differences Across Database Management Systems

`INNER JOIN ... ON` is standard SQL syntax and works in PostgreSQL, MySQL, SQL Server, and Oracle Database. Points to watch usually involve **key types, collation, shorthand syntax, `NULL` handling, and execution plans**.

| Topic | PostgreSQL | MySQL | SQL Server | Oracle Database |
| --- | --- | --- | --- | --- |
| `INNER JOIN ... ON` | Supported | Supported | Supported | Supported |
| `JOIN` instead of `INNER JOIN` | Typically equivalent | Typically equivalent | Typically equivalent | Typically equivalent |
| `USING (column)` | Supported | Supported | Not standard T-SQL JOIN syntax | Supported |
| `NULL = NULL` in JOIN | `UNKNOWN`, no match | `UNKNOWN`, no match | `UNKNOWN`, no match with standard `=` logic | `UNKNOWN`, no match |
| Auto-generated key types | `IDENTITY`, sequence, UUID | `AUTO_INCREMENT`, other options | `IDENTITY`, `UNIQUEIDENTIFIER` | `IDENTITY`, sequence, `RAW` |
| Foreign key indexes | Does not auto-create index on child table from `FOREIGN KEY` alone | InnoDB requires supporting index and may create one appropriately | Does not create an index by default from FK declaration alone | Does not auto-create FK index in an equivalent way |
| Viewing execution plans | `EXPLAIN`, `EXPLAIN ANALYZE` | `EXPLAIN` and version-specific tools | Actual/Estimated Execution Plan, `SET SHOWPLAN...` | `EXPLAIN PLAN`, `DBMS_XPLAN` |

### 19.1. Collation Can Change Results When Joining on Strings

A system using a string `ma_khach` may treat `'kh001'` and `'KH001'` as equal under a case-insensitive collation, whereas under another collation they are treated as two distinct strings. Therefore:

~~~sql
ON d.ma_khach = k.ma_khach
~~~

can yield different results if two environments use different string comparison rules. For stable join keys, clearly define **data types, collations, and code normalization policies**.

### 19.2. Limitations of Legacy JOIN Syntax

Oracle has legacy outer join syntax such as `(+)`; some historical SQL code uses commas in `FROM` with join predicates in `WHERE`. In new code, ANSI SQL `INNER JOIN ... ON` syntax is easier to read, easier to maintain, and avoids pitfalls specific to legacy forms.

### 19.3. Do Not Infer Performance from DBMS Name

An `INNER JOIN` specifies **matched-pair semantics**; the DBMS chooses how to execute it. PostgreSQL, MySQL, SQL Server, and Oracle have different statistics, indexing, and execution algorithms. There is no universally true claim across all systems that INNER JOIN is always faster than a subquery or that reordering tables in SQL always yields a better execution plan.

## 20. Common Mistakes with INNER JOIN

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Joining `dh.id = kh.id` instead of `dh.khach_hang_id = kh.id` | Same column name but different meaning; missing or wrong pairs | Verify PK/FK relationships in the schema |
| Dropping a component of composite key `(to_chuc_id, ma_khach)` | Cross-organization customer mismatch and row multiplication | Include **all key components** in `ON` |
| Joining by customer name | Duplicate names, name changes, inconsistent normalization | Use stable identifying keys |
| Missing `ON` condition or misusing `ON TRUE` | Cartesian product or excessive rows | Use INNER JOIN with real key conditions |
| Assuming each customer appears once after joining orders | 1–n relationship produces multiple rows per customer | Identify grain; use `EXISTS`/`GROUP BY` when needed |
| Assuming every customer appears after INNER JOIN | Customers without orders are dropped | Use `LEFT JOIN` when unmatched rows must be kept |
| Joining orders to details then running `SUM(dh.tong_tien)` | Order total repeats per detail line | Aggregate at order grain or use `EXISTS` |
| Using `SUM(DISTINCT tong_tien)` to "fix" it | Two valid orders with the same amount get collapsed | Deduplicate by order ID, not monetary amount |
| Using `SELECT DISTINCT *` to mask row multiplication | Can drop valid details or fail to solve root cause | Fix the JOIN condition and grain |
| Forgetting `NULL` in keys joined with `=` | Rows missing keys do not match | Define nullable-key policy |
| Placing `OR` in `WHERE` without parentheses | Wrong scope filter; risk of exposing another organization's data | Group alternative branches with parentheses or `IN` |
| Ignoring indexes and execution plans | JOIN on large tables can consume excessive resources | Measure with EXPLAIN/stats and appropriate indexes |

## 21. Practice Exercises with Solutions

The following exercises use the `khach_hang_join`, `don_hang_join`, and `chi_tiet_don_hang_join` tables created in Section 4 within the same PostgreSQL session, unless stated otherwise. Answer **"what does one result row represent?"** first before predicting row counts.

### Exercise 1: Two-Table INNER JOIN

~~~sql
SELECT
    dh.id,
    kh.ten_khach_hang
FROM don_hang_join AS dh
INNER JOIN khach_hang_join AS kh
    ON dh.khach_hang_id = kh.id
ORDER BY dh.id;
~~~

**Question:** How many rows are returned? How many times does An appear?

**Solution:** There are **6 rows**, one row per order because each order has exactly one matching customer. An appears **2 times** for owning orders 101 and 102. It is not because the customer record is duplicated in the base table.

### Exercise 2: Customers Without Orders

**Question:** Does an INNER JOIN from `khach_hang_join` to `don_hang_join` display Em and Lan? If all customers must be displayed, what is needed?

**Solution:** Em and Lan **do not appear** because they have no matching orders. To display all customers along with their orders if any, use `LEFT JOIN` from the customers table to the orders table:

~~~sql
SELECT kh.id, kh.ten_khach_hang, dh.id AS don_hang_id
FROM khach_hang_join AS kh
LEFT JOIN don_hang_join AS dh
    ON dh.khach_hang_id = kh.id
ORDER BY kh.id, dh.id;
~~~

### Exercise 3: Find Customers Who Have Ever Purchased

**Requirement:** Each customer who has at least one order appears in **one row**.

**One solution:**

~~~sql
SELECT kh.id, kh.ten_khach_hang
FROM khach_hang_join AS kh
WHERE EXISTS (
    SELECT 1
    FROM don_hang_join AS dh
    WHERE dh.khach_hang_id = kh.id
)
ORDER BY kh.id;
~~~

The result contains **4 customers**: An, Bình, Chi, Dung. You could use INNER JOIN followed by `DISTINCT` on customer ID/name, but `EXISTS` directly expresses the requirement of having at least one related record.

### Exercise 4: Three-Table INNER JOIN

~~~sql
SELECT
    kh.ten_khach_hang,
    dh.id AS don_hang_id,
    ct.id AS chi_tiet_id
FROM khach_hang_join AS kh
INNER JOIN don_hang_join AS dh
    ON dh.khach_hang_id = kh.id
INNER JOIN chi_tiet_don_hang_join AS ct
    ON ct.don_hang_id = dh.id;
~~~

**Question:** How many rows are returned and why is order 106 missing?

**Solution:** There are **7 rows**, corresponding to the seven existing detail lines. Order 106 has no detail lines yet, so it does not match the final INNER JOIN. The result grain is one row per order detail line with customer and order info.

### Exercise 5: Composite Key in a Multi-Organization System

Customers are identified by the pair `(to_chuc_id, ma_khach)`. Both organizations 10 and 20 have `ma_khach = 'KH001'`. What is wrong with a JOIN using only `ON d.ma_khach = k.ma_khach`?

**Solution:** An order belonging to organization 10 can join with a customer sharing the same code in organization 20, causing **row multiplication and misassigned customers**. The right condition:

~~~sql
ON d.to_chuc_id = k.to_chuc_id
AND d.ma_khach = k.ma_khach
~~~

A `FOREIGN KEY (to_chuc_id, ma_khach)` referencing `PRIMARY KEY (to_chuc_id, ma_khach)` helps the database enforce this exact relationship on writes.

### Exercise 6: Inflated SUM After JOIN

~~~sql
SELECT SUM(dh.tong_tien)
FROM don_hang_join AS dh
INNER JOIN chi_tiet_don_hang_join AS ct
    ON ct.don_hang_id = dh.id;
~~~

**Question:** Why is the sum not equal to `SUM(tong_tien)` directly on the orders table?

**Solution:** Orders 101 and 105 each have two detail lines, so their amounts are added twice; order 106 has no details and is excluded. The JOIN sum is **2,250,000**, whereas the sum of all orders is **1,670,000**. If you want the sum of **orders that have details, counting each order once**, use `EXISTS` or select distinct order keys before aggregating.

### Exercise 7: Filtering Orders for Organization 10

**Requirement:** Display order ID, customer name, and status for orders in organization 10, keeping only `'MOI'` or `'DA_THANH_TOAN'` orders, joined with proper organization scoping.

**One solution:**

~~~sql
SELECT
    dh.id AS don_hang_id,
    kh.ten_khach_hang,
    dh.trang_thai
FROM don_hang_join AS dh
INNER JOIN khach_hang_join AS kh
    ON kh.to_chuc_id = dh.to_chuc_id
   AND kh.id = dh.khach_hang_id
WHERE dh.to_chuc_id = 10
  AND dh.trang_thai IN ('MOI', 'DA_THANH_TOAN')
ORDER BY dh.id;
~~~

The result includes orders `101`, `102`, `103`, `106`; orders from organization 20 do not appear.

### Exercise 8: NULL in Join Conditions

Given:

~~~sql
SELECT a.id, b.id
FROM nhom_ma_join AS a
INNER JOIN nhan_ma_join AS b
    ON a.ma = b.ma;
~~~

**Question:** Do two rows with `ma = NULL` match each other?

**Solution:** **No**, the comparison `NULL = NULL` evaluates to `UNKNOWN`, not `TRUE`. On the data from Section 12, only the `'A'` pair matches. If the business needs null-safe comparison, PostgreSQL provides `IS NOT DISTINCT FROM`, though it is not used by default for PK/FK relationships because two missing values do not prove two entities are related.

### Exercise 9: Mistakenly Joining on ID

A developer writes:

~~~sql
ON dh.id = kh.id
~~~

because both tables have a column named `id`. Why is this wrong?

**Solution:** `dh.id` is the **order** ID, while `kh.id` is the **customer** ID. The actual relationship is `dh.khach_hang_id` referencing `kh.id`, so it must be written as `ON dh.khach_hang_id = kh.id`. Identical column names or coincidental numeric matches do not establish a relationship.

### Exercise 10: Total Product Quantity per Order

**Requirement:** Each order **that has detail lines** appears once with its total product quantity. Use INNER JOIN and GROUP BY.

**One solution:**

~~~sql
SELECT
    dh.id AS don_hang_id,
    SUM(ct.so_luong) AS tong_so_luong
FROM don_hang_join AS dh
INNER JOIN chi_tiet_don_hang_join AS ct
    ON ct.don_hang_id = dh.id
GROUP BY dh.id
ORDER BY dh.id;
~~~

The result has **5 rows**, one for each order 101–105; order 101 has total quantity `3`, and order 105 has `5`. To keep order 106 as well, the requirement must switch to `LEFT JOIN` and specify how quantity should be displayed when there are no details yet.

### Exercise 11: Detecting Orders Without Valid Customers

In a legacy data import system **without foreign key constraints**, we need to find orders that fail to match any customer. Does `INNER JOIN` directly show those orphan rows?

**Solution:** No, INNER JOIN **excludes** unmatched rows. Use `LEFT JOIN` and check the customer key `IS NULL`, or use `NOT EXISTS`:

~~~sql
SELECT dh.id, dh.khach_hang_id
FROM don_hang_join AS dh
WHERE NOT EXISTS (
    SELECT 1
    FROM khach_hang_join AS kh
    WHERE kh.to_chuc_id = dh.to_chuc_id
      AND kh.id = dh.khach_hang_id
);
~~~

On our practice dataset with foreign key constraints, the query returns no rows. On source tables lacking integrity checks, it detects orders with invalid reference keys.

## 22. Key Takeaways When Designing and Reading INNER JOIN

Read the condition:

~~~sql
FROM don_hang_join AS dh
INNER JOIN khach_hang_join AS kh
    ON dh.to_chuc_id = kh.to_chuc_id
   AND dh.khach_hang_id = kh.id
~~~

in semantic order:

1. **`dh` is the orders table**, each row representing one order.
2. **`kh` is the customers table**, each row representing one customer.
3. The order's key pair `(to_chuc_id, khach_hang_id)` identifies the right customer within the same organization.
4. **`INNER JOIN` keeps only matching pairs**; orders without a matching customer or customers without orders will not appear under this join.
5. **Result grain** depends on relationship direction: a customer with multiple orders causes the customer name to repeat per order. Joining further details can continue increasing row counts.
6. Aggregations `COUNT`, `SUM`, and `AVG` must be placed at the **right level of detail**, rather than summing parent table data after rows have been multiplied by joining a child table.

**Conclusion:** `INNER JOIN` is not just syntax for connecting two table names; it is an operation that combines **rows satisfying a key relationship**. Writing accurate `ON` conditions—with complete primary/foreign keys, especially composite keys scoped by organization—prevents mismatching entities. Understanding matching pair counts and result granularity prevents row multiplication, dropped rows, and distorted sums. When you need to keep unmatched rows, find missing relationships, or compute at a different grain, proactively choose `LEFT JOIN`, `EXISTS`, `NOT EXISTS`, or `GROUP BY` instead of adding `DISTINCT` to mask the root cause.
