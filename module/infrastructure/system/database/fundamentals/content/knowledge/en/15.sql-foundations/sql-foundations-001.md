# SQL Is a Declarative Language and How to Express Desired Results

Imagine a store manager asking: **“Give me a list of confirmed orders, along with the customer name and total amount, sorted from the highest value order to the lowest.”**

If you programmed this yourself from arrays of data, you might have to iterate through each order one by one, look up the customer, find the line items belonging to that order, sum the amounts, check the status, and then sort. With **SQL (Structured Query Language)**, however, you can **describe the desired result set** using filter conditions, joins, aggregations, and ordering:

```sql
SELECT
    o.order_id,
    c.customer_name,
    SUM(oi.quantity * oi.unit_price_vnd) AS total_vnd
FROM orders AS o
JOIN customers AS c
    ON c.customer_id = o.customer_id
JOIN order_items AS oi
    ON oi.order_id = o.order_id
WHERE o.status = 'confirmed'
GROUP BY o.order_id, c.customer_name
ORDER BY total_vnd DESC, o.order_id ASC;
```

In this statement, you **do not specify** which file the DBMS must open first, in what memory order to scan rows, which loop to use, or which join algorithm to choose. You state **which columns are needed, from which relations, which rows are considered, how to group them, and how the result should be ordered**. The DBMS is responsible for planning and executing the query to produce a result that satisfies the query semantics.

That is the **declarative** spirit of SQL.

This lesson belongs to the **SQL Foundations** chapter of **DATABASE_FUNDAMENTALS**. Its goal is to build a mindset that goes from **business requirement → desired result → SQL query**, while connecting to the relational model, data types, keys, constraints, normalization, transactions, concurrency, and indexes. The examples use **PostgreSQL** and a unified dataset; most foundational concepts apply across other DBMSs, though syntax, data types, and advanced features may differ.

## 1. What Does “Declarative Language” Mean?

An **imperative/procedural** program typically describes **the processing steps that must be executed**: fetch data, loop over each element, check conditions, update variables, collect results, and sort.

A **declarative** query primarily describes **the properties of the result to be obtained**: which objects are selected, which conditions hold true, how values are combined, and how they must be aggregated.

### 1.1. One Requirement, Two Ways of Thinking

Requirement: “Find the IDs and names of customers whose names start with the letter A.”

Procedural thinking in pseudocode:

```text
result := empty list

FOR EACH customer IN customers:
    IF customer.name starts with "A":
        append (customer.id, customer.name) to result

RETURN result
```

SQL expression:

```sql
SELECT customer_id, customer_name
FROM customers
WHERE customer_name LIKE 'A%';
```

The SQL statement says *the result must consist of rows whose name matches the pattern*, rather than requiring a specific loop. The DBMS may use a table scan or an appropriate index access path depending on data, configuration, collation, and the optimizer.

**It is not that SQL has no execution rules.** The DBMS still has to read data, evaluate expressions, join, filter, and return results. The difference lies in **the writer's level of description**: they do not need to control every physical processing step to ask questions of the data.

### 1.2. Declarative Does Not Mean “Read-Only”

SQL is not just `SELECT`. The statements:

- `INSERT` expresses which rows need to be added.
- `UPDATE` expresses which rows and values need to be changed.
- `DELETE` expresses which rows need to be removed.
- `CREATE TABLE` expresses a table's structure and constraints.
- `GRANT` / `REVOKE`, when supported by the DBMS under the corresponding syntax, express access privileges.

They still generally carry a declarative nature: requesting **what must hold true or change in the database**, rather than implementing the entire write, locking, and storage algorithm yourself.

However, **SQL also has statement ordering and side effects** when modifying data. Furthermore, DBMSs provide stored procedures, loops, triggers, and procedural extensions (for example, PL/pgSQL in PostgreSQL). Therefore, the accurate statement is: **SQL querying has a declarative core**, not that every program containing SQL is purely declarative.

## 2. SQL Works with Relations and Tables, Not Just Individual Objects

In the relational model, data is organized as **relations** with attributes; in an SQL DBMS, learners usually see them in the form of **tables**, columns, and rows.

A `customers` table might have these columns:

```text
customer_id | customer_name | city
------------+---------------+------------
1           | An            | Hà Nội
2           | Bình          | Đà Nẵng
3           | Chi           | Cần Thơ
```

A `SELECT` statement represents **a result in row-and-column form**, often called a **result set**:

```sql
SELECT customer_id, customer_name
FROM customers;
```

Semantically, SQL selects a set of attributes from the rows present in the table. You do not ask to “fetch the customer at the first position in memory”; **rows in a relational table do not have a fixed sequential position the way an indexed array does**.

### 2.1. Terms to Distinguish

| Term | Practical Meaning |
| --- | --- |
| **Database** | Collection of data, schemas, and objects managed by a DBMS |
| **DBMS/RDBMS** | Management system that organizes storage, querying, transactions, privileges, and indexes |
| **Schema** | Description of objects, types, constraints, and logical organization |
| **Table** | Object storing data rows according to declared columns |
| **Column** | Attribute with its corresponding type and constraints |
| **Row** | A record in a table |
| **Query** | Request to retrieve or process data expressed in SQL |
| **Result set** | The rows and columns returned by a query; not necessarily saved as a new table |
| **View** | A named query definition allowing data to be read through a logical interface |
| **Index** | Structure that speeds up certain access paths; not information that must appear in every `SELECT` |

One advantage of SQL is **separating how you ask for data from the specific physical layout**. When the DBMS changes an execution plan from a table scan to an index, a semantically valid SQL statement still aims to return the same result, within the same data state/snapshot and with non-deterministic ordering rules respected.

## 3. Building a Consistent Practice Dataset

We use four tables: `customers`, `products`, `orders`, and `order_items`. These are examples for **PostgreSQL** in a practice schema that does not already have tables with the same names.

### 3.1. Schema and Relationships

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : "places"
    ORDERS ||--o{ ORDER_ITEMS : "contains"
    PRODUCTS ||--o{ ORDER_ITEMS : "is purchased in"
    CUSTOMERS {
        bigint customer_id PK
        text customer_name
        text city
    }
    PRODUCTS {
        bigint product_id PK
        text product_name
        text category
        numeric list_price_vnd
    }
    ORDERS {
        bigint order_id PK
        bigint customer_id FK
        date ordered_on
        text status
    }
    ORDER_ITEMS {
        bigint order_id PK, FK
        integer line_no PK
        bigint product_id FK
        integer quantity
        numeric unit_price_vnd
    }
```

The diagram describes:

- A customer can have many orders; each order belongs to one customer.
- An order can have many line items; one line item belongs to one order.
- A product can appear in many line items across many orders.
- The unit price at purchase time is in `order_items`, and is not required to equal the product's current list price.

### 3.2. Creating the Tables

```sql
CREATE TABLE customers (
    customer_id   BIGINT PRIMARY KEY,
    customer_name TEXT NOT NULL
                  CHECK (btrim(customer_name) <> ''),
    city          TEXT NOT NULL
);

CREATE TABLE products (
    product_id      BIGINT PRIMARY KEY,
    product_name    TEXT NOT NULL,
    category        TEXT NOT NULL
                    CHECK (category IN ('book', 'stationery', 'electronics')),
    list_price_vnd  NUMERIC(14, 2) NOT NULL
                    CHECK (list_price_vnd >= 0)
);

CREATE TABLE orders (
    order_id    BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers(customer_id),
    ordered_on  DATE NOT NULL,
    status      TEXT NOT NULL
                CHECK (status IN ('draft', 'confirmed', 'cancelled'))
);

CREATE TABLE order_items (
    order_id       BIGINT NOT NULL REFERENCES orders(order_id),
    line_no        INTEGER NOT NULL CHECK (line_no > 0),
    product_id     BIGINT NOT NULL REFERENCES products(product_id),
    quantity       INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_vnd NUMERIC(14, 2) NOT NULL
                   CHECK (unit_price_vnd >= 0),
    PRIMARY KEY (order_id, line_no)
);
```

**Why not combine everything into one table?** The customer's name is an attribute of the customer; product details belong to the product; order status belongs to the order; quantity and unit price at purchase time belong to each line item. Splitting into tables with keys/foreign keys reduces data repetition and supports integrity constraints.

**Numeric type note:** `NUMERIC` is suitable for decimal monetary amounts in the example because it avoids many rounding issues of binary floating-point types. Real monetary calculation rules still need to define taxes, discounts, currency, and rounding methods.

### 3.3. Inserting Sample Data

```sql
INSERT INTO customers (customer_id, customer_name, city) VALUES
    (1, 'An',   'Hà Nội'),
    (2, 'Bình', 'Đà Nẵng'),
    (3, 'Chi',  'Cần Thơ');

INSERT INTO products (
    product_id, product_name, category, list_price_vnd
) VALUES
    (101, 'Sách SQL cơ bản', 'book',        120000),
    (102, 'Sổ ghi chép',    'stationery',   30000),
    (103, 'USB 32GB',       'electronics',  80000),
    (104, 'Bộ chuyển đổi',  'electronics', 150000);

INSERT INTO orders (order_id, customer_id, ordered_on, status) VALUES
    (1001, 1, DATE '2026-01-10', 'confirmed'),
    (1002, 1, DATE '2026-01-12', 'draft'),
    (1003, 2, DATE '2026-01-11', 'confirmed'),
    (1004, 2, DATE '2026-01-13', 'cancelled'),
    (1005, 1, DATE '2026-01-14', 'draft');

INSERT INTO order_items (
    order_id, line_no, product_id, quantity, unit_price_vnd
) VALUES
    (1001, 1, 101, 2, 120000),
    (1001, 2, 102, 1,  30000),
    (1002, 1, 103, 1,  80000),
    (1003, 1, 101, 1, 120000),
    (1003, 2, 103, 2,  80000),
    (1004, 1, 104, 1, 150000);
```

The data intentionally includes several important cases:

- **An** has three orders, including one `draft` order (1005) **with no line items yet**.
- **Bình** has one `confirmed` order and one `cancelled` order.
- **Chi** has no orders yet.
- Product 101 appears in two orders; product 104 only appears in a cancelled order.

### 3.4. A Hand-Calculated Reference Table

| Order | Customer | Status | Line Items | Line Total (VND) |
| --- | --- | --- | --- | ---: |
| 1001 | An | confirmed | 2 × 120,000; 1 × 30,000 | 270,000 |
| 1002 | An | draft | 1 × 80,000 | 80,000 |
| 1003 | Bình | confirmed | 1 × 120,000; 2 × 80,000 | 280,000 |
| 1004 | Bình | cancelled | 1 × 150,000 | 150,000 |
| 1005 | An | draft | No line items yet | 0 under the convention that an empty sum equals 0 |

There are only **two confirmed orders**: 1001 and 1003. The total line-item amount of these two orders is **550,000 VND**. These figures will be used to verify the query results below.

## 4. How to Turn a Business Question into SQL

Instead of memorizing commands and guessing how to assemble them, start with a clear question.

Example: **“List the IDs and names of customers in Hà Nội in ascending order of ID.”**

Let's break it down:

| Sub-question | Answer | SQL Component |
| --- | --- | --- |
| Where do rows come from? | The customers table | `FROM customers` |
| Which columns are needed? | ID and name | `SELECT customer_id, customer_name` |
| Whom to keep? | City is Hà Nội | `WHERE city = 'Hà Nội'` |
| What order is needed? | Ascending ID | `ORDER BY customer_id ASC` |

Query:

```sql
SELECT customer_id, customer_name
FROM customers
WHERE city = 'Hà Nội'
ORDER BY customer_id ASC;
```

Result:

| customer_id | customer_name |
| ---: | --- |
| 1 | An |

This expression states the exact **desired result**, without defining the table-scan method.

### 4.1. Four Questions to Have Before Writing `SELECT`

1. **What is the unit of one result row?** One customer, one order, one order line, or one customer per month?
2. **Which data sources must participate?** One table or multiple tables joined together?
3. **What are the selection/grouping conditions?** Only confirmed orders, only January, only groups with revenue above a threshold?
4. **What must the result contain and in what order?** Regular columns, counts/sums, sorting, row limits?

If you fail to answer the first question, it is very easy to **multiply row counts** during a JOIN or use `GROUP BY` at the wrong level. For instance, “one row per order” is completely different from “one row per product line”, even though both use the `orders` table.

## 5. `SELECT`: Choosing Expressions to Return

Simple structure:

```sql
SELECT <expression_list>
FROM <data_source>;
```

In real SQL, `<...>` above is merely illustrative notation, **not syntax to type literally**. A runnable example:

```sql
SELECT
    product_id,
    product_name,
    list_price_vnd
FROM products
ORDER BY product_id;
```

The result consists of the four sample products.

### 5.1. `SELECT` Can Compute Expressions, Not Just Fetch Columns

```sql
SELECT
    product_name,
    list_price_vnd,
    list_price_vnd * 2 AS price_for_two_vnd
FROM products
ORDER BY product_id;
```

Here, `price_for_two_vnd` is the **result column name** for an expression. It **does not automatically create a stored column** in the `products` table.

You can assign names using `AS`:

```sql
SELECT
    customer_name AS name,
    city AS residence_city
FROM customers
ORDER BY customer_id;
```

Aliases help interfaces use meaningful names. Aliases do not change the actual column names in the schema.

### 5.2. Avoid Long-Term Reliance on `SELECT *`

```sql
SELECT *
FROM products;
```

This statement fetches all columns within the `FROM` scope. It is convenient for exploring data, but in APIs or stable reports you should generally **explicitly list the needed columns**. If a sensitive or large column is added to the table, `SELECT *` can accidentally transmit more data, increase I/O, and break the result contract.

### 5.3. SQL Operates on Rows, Not Individual Elements in an Application Loop

```sql
SELECT product_id, list_price_vnd * 1.10 AS adjusted_price
FROM products;
```

The expression is applied across the rows processed by the query, without the writer needing to write an external loop to calculate each product's price. This is the benefit of expressing operations **by set/table**.

## 6. `WHERE`: Expressing Row-Selection Conditions

`WHERE` filters rows that satisfy a condition.

```sql
SELECT order_id, customer_id, status
FROM orders
WHERE status = 'confirmed'
ORDER BY order_id;
```

The result includes orders 1001 and 1003.

### 6.1. Common Comparison Operations

| Condition | Meaning |
| --- | --- |
| `price >= 100000` | Price is at least 100,000 |
| `status = 'confirmed'` | Status equals the given string |
| `status <> 'cancelled'` | Status differs from `cancelled`, noting `NULL` behavior |
| `category IN ('book', 'stationery')` | Belongs to one of the two categories |
| `ordered_on BETWEEN DATE '2026-01-10' AND DATE '2026-01-12'` | Date falls in the range **inclusive of both endpoints** |
| `product_name LIKE 'Sách%'` | Name starts with “Sách”, per the DBMS matching rules |
| `city IS NULL` | City is missing an SQL value |
| `quantity > 1 AND unit_price_vnd >= 80000` | Both conditions are true |

Product filtering example:

```sql
SELECT product_id, product_name, list_price_vnd
FROM products
WHERE category = 'electronics'
  AND list_price_vnd >= 80000
ORDER BY product_id;
```

The result is USB 32GB (80,000) and Bộ chuyển đổi (150,000).

### 6.2. Parentheses Express Exact Logical Intent

`AND` generally has higher precedence than `OR`, so use parentheses when there are multiple branches:

```sql
SELECT product_name, category, list_price_vnd
FROM products
WHERE (category = 'book' OR category = 'stationery')
  AND list_price_vnd >= 30000
ORDER BY product_id;
```

Do not omit parentheses and hope the reader or DBMS interprets it the way you intended. An expression with wrong precedence can return a **different dataset** even though the syntax is valid.

### 6.3. Distinguishing Time-Range Filtering from Strings

The `ordered_on` column has type `DATE`, so use date literals:

```sql
SELECT order_id, ordered_on
FROM orders
WHERE ordered_on >= DATE '2026-01-10'
  AND ordered_on <  DATE '2026-02-01'
ORDER BY ordered_on, order_id;
```

The **inclusive start, exclusive end** pattern is generally convenient when querying time ranges. With `TIMESTAMP`/`TIMESTAMPTZ` columns, you must also determine the time zone and exact instant, not merely compare formatted display strings.

## 7. `ORDER BY`: Describing the Desired Order

The declarative nature of SQL has an important consequence: **without `ORDER BY`, the result has no guaranteed order**, even if today you happen to see rows in primary-key order.

```sql
SELECT order_id, ordered_on
FROM orders
ORDER BY ordered_on DESC, order_id DESC;
```

Here we request:

1. Most recent order date first (`DESC`).
2. If on the same date, the order with the larger `order_id` comes first.

Because the sample data has distinct dates, the result will be 1005, 1004, 1002, 1003, 1001 in order.

### 7.1. Why Is a Tie-Breaker Rule Needed?

If you sort by order total descending and two orders have the same total amount, the order between them is **unspecified** if you only write `ORDER BY total_vnd DESC`.

For more stable pagination, add a unique identifier key:

```sql
ORDER BY total_vnd DESC, order_id ASC
```

Even with `ORDER BY`, data changing between pages can still cause skipped or duplicated rows with `OFFSET`; screens requiring durable pagination should consider *keyset pagination* and an appropriate snapshot.

### 7.2. `LIMIT` Should Only Be Used After Defining an Order

PostgreSQL:

```sql
SELECT order_id, ordered_on
FROM orders
ORDER BY ordered_on DESC, order_id DESC
LIMIT 2;
```

The result is **the two newest orders according to the sort definition**: 1005 and 1004. Writing `LIMIT 2` without `ORDER BY` only describes “take at most two rows”; it does **not** promise they are the first two by time or by ID.

Row-limiting syntax differs across DBMSs: some use `TOP`, `FETCH FIRST`, or other variants. `LIMIT` here is PostgreSQL syntax.

## 8. `JOIN`: Expressing Relationships Between Tables

A business question may require columns belonging to multiple tables. For example, `orders` stores `customer_id`, while the customer's name is in `customers`. `JOIN` expresses how related rows are matched:

```sql
SELECT
    o.order_id,
    c.customer_name,
    o.ordered_on,
    o.status
FROM orders AS o
JOIN customers AS c
    ON c.customer_id = o.customer_id
ORDER BY o.order_id;
```

Result:

| order_id | customer_name | ordered_on | status |
| ---: | --- | --- | --- |
| 1001 | An | 2026-01-10 | confirmed |
| 1002 | An | 2026-01-12 | draft |
| 1003 | Bình | 2026-01-11 | confirmed |
| 1004 | Bình | 2026-01-13 | cancelled |
| 1005 | An | 2026-01-14 | draft |

`JOIN ... ON ...` says “match rows with corresponding keys”, not “for each order run a linear loop over all customers”. The DBMS decides the algorithm and access path.

### 8.1. `INNER JOIN` and `LEFT JOIN` Differ in Results

Question A: **“List customers who have orders, along with their orders.”**

```sql
SELECT c.customer_name, o.order_id
FROM customers AS c
JOIN orders AS o
    ON o.customer_id = c.customer_id
ORDER BY c.customer_id, o.order_id;
```

Chi does not appear, because Chi has no orders yet.

Question B: **“List every customer, including customers with no orders yet.”**

```sql
SELECT c.customer_name, o.order_id
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
ORDER BY c.customer_id, o.order_id;
```

Chi appears with `order_id = NULL` in the **join result**, even though the `orders` table has no order with `order_id = NULL`. The `NULL` values on the right side are how `LEFT JOIN` represents **no matching row**.

### 8.2. One-to-Many Increases the Number of Result Rows

With `customers JOIN orders`, An appears in **three rows** because An has three orders. This does not mean the `customers` table contains three An records. The row count **after JOIN** reflects the number of matching pairs.

If joined further to `order_items`, order 1001 appears in **two rows** because it has two product lines. This is why when a user asks for “one row per order”, you need to consider **aggregation** instead of just JOIN.

### 8.3. Conditions on the Right Table in a `LEFT JOIN`

Requirement: “every customer, along with confirmed orders if any”:

```sql
SELECT
    c.customer_id,
    c.customer_name,
    o.order_id
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
   AND o.status = 'confirmed'
ORDER BY c.customer_id, o.order_id;
```

The result has An–1001, Bình–1003, and Chi–`NULL`.

If you move the condition `o.status = 'confirmed'` from `ON` down to `WHERE`, Chi will **disappear**: rows without a matching order have `o.status = NULL`, that comparison yields `UNKNOWN`, and `WHERE` filters them out. Both SQL queries are valid, but they **express two different result sets**.

### 8.4. Why Does `ON` Need the Right Condition?

A serious mistake is forgetting the join condition:

```sql
-- Only use when you truly need every customer × order pair.
SELECT c.customer_id, o.order_id
FROM customers AS c
CROSS JOIN orders AS o;
```

With 3 customers and 5 orders, `CROSS JOIN` returns **15 pairs**. An incorrectly written JOIN query can generate too many rows or multiply monetary totals; an abnormal result row count is a signal to check join conditions and keys.

## 9. `GROUP BY` and Aggregate Functions: Asking About Groups Instead of Individual Rows

The question **“How many orders does each customer have?”** requires **one result row per customer**, not one row per order.

Common aggregate functions:

| Function | Basic Meaning |
| --- | --- |
| `COUNT(*)` | Counts rows in the current scope |
| `COUNT(column)` | Counts **non-`NULL`** values of the column |
| `COUNT(DISTINCT column)` | Counts distinct **non-`NULL`** values |
| `SUM(expression)` | Sum of non-`NULL` numeric values |
| `AVG(expression)` | Average of non-`NULL` numeric values |
| `MIN(expression)` | Minimum value in the group |
| `MAX(expression)` | Maximum value in the group |

### 9.1. Counting Orders per Customer

```sql
SELECT
    c.customer_id,
    c.customer_name,
    COUNT(o.order_id) AS order_count
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
GROUP BY c.customer_id, c.customer_name
ORDER BY c.customer_id;
```

Result:

| customer_name | order_count |
| --- | ---: |
| An | 3 |
| Bình | 2 |
| Chi | 0 |

**Why `COUNT(o.order_id)` instead of `COUNT(*)`?** After `LEFT JOIN`, Chi still has an unmatched padded result row in which `o.order_id IS NULL`. `COUNT(*)` counts that unmatched row as 1; `COUNT(o.order_id)` only counts actual matched orders.

### 9.2. Total Amount per Order

Unit price at purchase time belongs to `order_items`. We compute:

```sql
SELECT
    oi.order_id,
    SUM(oi.quantity * oi.unit_price_vnd) AS total_vnd
FROM order_items AS oi
GROUP BY oi.order_id
ORDER BY oi.order_id;
```

The result includes orders 1001 = 270,000, 1002 = 80,000, 1003 = 280,000, and 1004 = 150,000. **Order 1005 has no line items so it does not appear** in a query starting from `order_items`.

If you need **every order, including orders with no line items**, start from `orders` and `LEFT JOIN`:

```sql
SELECT
    o.order_id,
    COALESCE(SUM(oi.quantity * oi.unit_price_vnd), 0)
        AS total_vnd
FROM orders AS o
LEFT JOIN order_items AS oi
    ON oi.order_id = o.order_id
GROUP BY o.order_id
ORDER BY o.order_id;
```

The result adds order 1005 with a total of 0. `SUM` over a group with no matching numeric values normally returns SQL `NULL`; `COALESCE(..., 0)` applies the **business convention of this example that an empty order has a total of 0**.

### 9.3. `GROUP BY` Changes the Unit of a Result Row

Compare:

```sql
-- One row per order line.
SELECT order_id, line_no, quantity
FROM order_items
ORDER BY order_id, line_no;

-- One row per order that has at least one line.
SELECT order_id, SUM(quantity) AS total_units
FROM order_items
GROUP BY order_id
ORDER BY order_id;
```

A correct answer must match the **level of detail (*grain*)** of the request. If a user asks “how many products does each order have?”, you must clarify whether that means **how many lines/item types** (`COUNT(*)`) or **how many total units** (`SUM(quantity)`).

### 9.4. Columns in `SELECT` Must Make Sense per Group

In a query with `GROUP BY`, non-aggregated columns in `SELECT` must be grouped or validly determined according to the semantics and rules of the DBMS; aggregate expressions like `SUM` and `COUNT` are computed per group.

This example does not clearly express one result per customer:

```sql
-- Wrong for the goal and normally rejected by PostgreSQL:
-- SELECT customer_id, order_id, COUNT(*)
-- FROM orders
-- GROUP BY customer_id;
```

Within one customer group there are **multiple `order_id` values**, so there is no single `order_id` to pick meaningfully. If you want one row per customer, remove `order_id` from `SELECT`, or replace the requirement with an appropriate aggregate.

## 10. `HAVING`: Filtering Groups After Aggregation

`WHERE` expresses conditions on **the rows entering grouping**; `HAVING` expresses conditions **on the resulting groups**.

Requirement: **“Which customers have at least two orders?”**

```sql
SELECT
    o.customer_id,
    COUNT(*) AS order_count
FROM orders AS o
GROUP BY o.customer_id
HAVING COUNT(*) >= 2
ORDER BY o.customer_id;
```

Result: An (`customer_id = 1`) has 3 orders, Bình (`customer_id = 2`) has 2 orders. Chi has no orders and therefore forms no group when starting from `orders`.

Another requirement: **“Which customers have at least one confirmed order?”** We can use `WHERE` to filter status and then `GROUP BY`:

```sql
SELECT
    o.customer_id,
    COUNT(*) AS confirmed_count
FROM orders AS o
WHERE o.status = 'confirmed'
GROUP BY o.customer_id
HAVING COUNT(*) >= 1
ORDER BY o.customer_id;
```

Result: An = 1, Bình = 1. The `WHERE` condition eliminated `draft` and `cancelled` orders **before grouping according to query semantics**.

### 10.1. Comparing `WHERE` and `HAVING`

| Question | Usually Appropriate Clause |
| --- | --- |
| Only consider orders with status `confirmed` | `WHERE status = 'confirmed'` |
| Only consider line items with `quantity > 1` | `WHERE quantity > 1` |
| Only keep customer groups with at least 2 orders | `HAVING COUNT(*) >= 2` |
| Only keep order groups with total amount over 200,000 | `HAVING SUM(...) > 200000` |

A common mistake is writing `WHERE COUNT(*) >= 2`. A group-count condition does not belong to the row-filtering phase; use `HAVING` or an appropriate subquery.

## 11. Going from a Complete Requirement to an SQL Statement

Opening requirement: **“List of confirmed orders with customer and total amount, from largest order to smallest.”**

Let's break it into components:

- **Each result row** corresponds to **one confirmed order**.
- Source of customer name is `customers`.
- Source of status and order ID is `orders`.
- Source of purchase quantity and unit price is `order_items`.
- Total amount is `SUM(quantity * unit_price_vnd)` per order.
- Ordering is total descending, then order ID ascending to break ties.

Query:

```sql
SELECT
    o.order_id,
    c.customer_name,
    SUM(oi.quantity * oi.unit_price_vnd) AS total_vnd
FROM orders AS o
JOIN customers AS c
    ON c.customer_id = o.customer_id
JOIN order_items AS oi
    ON oi.order_id = o.order_id
WHERE o.status = 'confirmed'
GROUP BY o.order_id, c.customer_name
ORDER BY total_vnd DESC, o.order_id ASC;
```

Result from the sample data:

| order_id | customer_name | total_vnd |
| ---: | --- | ---: |
| 1003 | Bình | 280,000 |
| 1001 | An | 270,000 |

**Note on example limitation:** because `JOIN order_items` is used, a confirmed order **with no line items** will not appear. The sample dataset does not have such a case. If the business allows empty `confirmed` orders yet still requires displaying them, use `LEFT JOIN order_items` and `COALESCE(SUM(...),0)`, or forbid empty orders via confirmation rules.

### 11.1. Same Requirement, Another SQL Expression

You can compute totals first and then JOIN:

```sql
WITH order_totals AS (
    SELECT
        order_id,
        SUM(quantity * unit_price_vnd) AS total_vnd
    FROM order_items
    GROUP BY order_id
)
SELECT
    o.order_id,
    c.customer_name,
    t.total_vnd
FROM orders AS o
JOIN customers AS c
    ON c.customer_id = o.customer_id
JOIN order_totals AS t
    ON t.order_id = o.order_id
WHERE o.status = 'confirmed'
ORDER BY t.total_vnd DESC, o.order_id ASC;
```

On the sample data, this query returns **the same two rows**. `WITH ... AS` names a **Common Table Expression (CTE)**, helping split a large requirement into understandable logical parts. A CTE **is not necessarily a materialized physical table**; how the DBMS optimizes or materializes it depends on the version, syntax, and execution plan.

We can describe the same meaning with many different SQL statements; **the chosen query should be correct first, clear and maintainable, and then benchmarked for performance**.

## 12. SQL Writing Order and Logical Processing Order

Looking at a query:

```sql
SELECT ...
FROM ...
JOIN ... ON ...
WHERE ...
GROUP BY ...
HAVING ...
ORDER BY ...
LIMIT ...;
```

Beginners may think the DBMS executes literally **from the first line down to the last line**. That is an inaccurate understanding of **query semantics**.

A useful learning model for **logical processing order** is:

1. **`FROM` and `JOIN ... ON`**: determine source rows and join conditions.
2. **`WHERE`**: filter rows according to conditions.
3. **`GROUP BY`**: group the remaining rows.
4. **`HAVING`**: filter groups.
5. **`SELECT`**: produce output expressions/columns.
6. **`DISTINCT`**, if present: remove duplicate result rows.
7. **`ORDER BY`**: sort the result as requested.
8. **`LIMIT` / `OFFSET`**: select a subset of rows according to the corresponding syntax.

```mermaid
flowchart TD
    A["FROM + JOIN / ON<br/>Sources and relationships"] --> B["WHERE<br/>Keep matching rows"]
    B --> C["GROUP BY<br/>Form groups"]
    C --> D["HAVING<br/>Keep matching groups"]
    D --> E["SELECT<br/>Produce output columns/expressions"]
    E --> F["DISTINCT (if present)<br/>Remove duplicate rows"]
    F --> G["ORDER BY<br/>Determine order"]
    G --> H["LIMIT / OFFSET<br/>Take slice of result"]
```

**Important:** this is a **semantic model for reasoning about basic SQL statements**, **not** a command forcing the DBMS to physically run in that exact order. The optimizer may push down filters, choose indexes, reorder JOINs, or use different aggregation algorithms as long as semantics are preserved under applicable conditions. Features such as window functions, set operations, subqueries, `LATERAL`, and volatile expressions have additional details beyond this introductory diagram.

### 12.1. Why Can't a `SELECT` Alias Always Be Used in `WHERE`?

```sql
-- Invalid in PostgreSQL:
-- SELECT quantity * unit_price_vnd AS line_total
-- FROM order_items
-- WHERE line_total >= 200000;
```

`WHERE` cannot be expressed in terms of an alias just created in the same `SELECT` list of this query. Use the original expression instead:

```sql
SELECT
    order_id,
    line_no,
    quantity * unit_price_vnd AS line_total
FROM order_items
WHERE quantity * unit_price_vnd >= 200000
ORDER BY order_id, line_no;
```

The result includes line (1001,1) with 240,000. If you want to reuse an alias in conditions and long formulas, you can use a **subquery** or **CTE**.

### 12.2. `ORDER BY` Can Use Output Column Names

```sql
SELECT
    order_id,
    quantity * unit_price_vnd AS line_total
FROM order_items
ORDER BY line_total DESC, order_id;
```

In PostgreSQL, `ORDER BY` can reference the alias `line_total` under SQL rules. This is why you must distinguish **name-scoping rules** from the “logical order” diagram above; the DBMS does not necessarily execute operations strictly as one sequential pipeline.

## 13. SQL Handles Duplicate Records Under Multiset (*Bag*) Semantics

The mathematical relational model speaks of **sets**, where a tuple never appears twice. However, `SELECT` statements in SQL generally return results under **multiset/bag semantics**: two rows that are **identical across the selected columns** can still appear multiple times unless deduplication is requested.

Example:

```sql
SELECT customer_id
FROM orders
ORDER BY customer_id;
```

Result: `1, 1, 1, 2, 2` because An has three orders and Bình has two orders.

If you only need a **distinct list of customer IDs with orders**:

```sql
SELECT DISTINCT customer_id
FROM orders
ORDER BY customer_id;
```

Result: `1, 2`.

### 13.1. `DISTINCT` Does Not Modify the Source Table Data

`DISTINCT` only changes how the **query result** is produced; it does not delete any orders or columns in the `orders` table.

If you need to guarantee that **two business records cannot duplicate a key**, you must use `PRIMARY KEY`/`UNIQUE` or corresponding DBMS constraints. Do not use `DISTINCT` to hide a broken JOIN that multiplies rows.

### 13.2. Counting Rows vs. Counting Distinct Values

```sql
SELECT
    COUNT(*) AS order_rows,
    COUNT(DISTINCT customer_id) AS customers_with_orders
FROM orders;
```

Result: `order_rows = 5`, `customers_with_orders = 2`. The questions “how many orders are there?” and “how many customers have placed orders?” are two counts of **different units**, even though they use the same table.

## 14. SQL `NULL` and Three-Valued Logic

An important foundation when expressing conditions is **SQL `NULL`**. It represents an absent/unspecified value, not identical to the number 0 or an empty string.

In SQL conditional logic, in addition to `TRUE` and `FALSE`, there is `UNKNOWN`. For instance, standard comparisons with `NULL` normally return `UNKNOWN`:

```sql
SELECT
    NULL = NULL    AS equal_nulls,
    5 <> NULL      AS different_from_null,
    NULL IS NULL   AS test_is_null;
```

The first two expressions produce SQL `NULL` (representing `UNKNOWN` in conditional contexts), while `NULL IS NULL` yields `TRUE`.

### 14.1. `WHERE` Only Keeps `TRUE` Conditions

```sql
-- Does not find rows with NULL:
-- SELECT ... WHERE some_column = NULL;

-- Correct:
SELECT customer_id, customer_name
FROM customers
WHERE city IS NOT NULL
ORDER BY customer_id;
```

In the sample data, `city` is `NOT NULL`, so all three customers are returned. If a column allows `NULL`, use `IS NULL` or `IS NOT NULL` according to business semantics.

### 14.2. `NULL` in Aggregations

Some aggregate functions like `SUM(column)` ignore SQL `NULL` input values; if there are no valid numeric values, `SUM` may return `NULL`. `COUNT(column)` does not count rows where the column value is `NULL`, whereas `COUNT(*)` counts every row in the input group/result.

In a `LEFT JOIN`, an unmatched right side is represented with `NULL`, so the right counting formula is usually `COUNT(right_table.primary_key)`.

### 14.3. `NOT IN` Can Produce Surprising Results

```sql
WITH excluded_ids(id) AS (
    VALUES (2), (NULL::BIGINT)
)
SELECT c.customer_id
FROM customers AS c
WHERE c.customer_id NOT IN (
    SELECT id FROM excluded_ids
)
ORDER BY c.customer_id;
```

This query may **return no rows at all** because the `NULL` in the subset makes the “not in” comparison evaluate to `UNKNOWN` for IDs not equal to 2. If you want to exclude customers matching a non-null row, you can usually use `NOT EXISTS`:

```sql
WITH excluded_ids(id) AS (
    VALUES (2), (NULL::BIGINT)
)
SELECT c.customer_id
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM excluded_ids AS x
    WHERE x.id = c.customer_id
)
ORDER BY c.customer_id;
```

Result: 1 and 3. This is why **writing syntactically valid SQL** is not enough; you must understand the `NULL` semantics of expressions.

## 15. Subqueries and CTEs: Breaking Down Big Questions

Sometimes the best way to express a desired result is to split it into named logical steps, even though the DBMS may re-optimize them during execution.

### 15.1. Subqueries for Filtering by Another Result Set

Requirement: **“List customers who have ever had at least one confirmed order.”**

You can use `EXISTS`:

```sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'confirmed'
)
ORDER BY c.customer_id;
```

Result: An and Bình. `EXISTS` expresses **the existence of at least one matching row**, without duplicating the customer per order.

The opposite requirement, “customers who have never had a confirmed order”:

```sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'confirmed'
)
ORDER BY c.customer_id;
```

Result: Chi.

### 15.2. CTEs Allow Naming a Logical Intermediate Result

Requirement: **“Compute totals for confirmed orders, then sum by customer.”**

```sql
WITH confirmed_order_totals AS (
    SELECT
        o.customer_id,
        o.order_id,
        SUM(oi.quantity * oi.unit_price_vnd) AS total_vnd
    FROM orders AS o
    JOIN order_items AS oi ON oi.order_id = o.order_id
    WHERE o.status = 'confirmed'
    GROUP BY o.customer_id, o.order_id
)
SELECT
    c.customer_name,
    COALESCE(SUM(t.total_vnd), 0) AS confirmed_revenue_vnd
FROM customers AS c
LEFT JOIN confirmed_order_totals AS t
    ON t.customer_id = c.customer_id
GROUP BY c.customer_id, c.customer_name
ORDER BY c.customer_id;
```

Result:

| customer_name | confirmed_revenue_vnd |
| --- | ---: |
| An | 270,000 |
| Bình | 280,000 |
| Chi | 0 |

The CTE `confirmed_order_totals` represents **one row per confirmed order** that has line items. The outer query **aggregates further by customer** and still keeps Chi via `LEFT JOIN`.

Reading CTE names as business concepts helps maintainers understand the question. However, do not treat a CTE as a mandatory “intermediate table on disk”; the optimizer may change how it executes.

### 15.3. Why Must Revenue Formulas Be Agreed Upon?

The query above deliberately includes only `status='confirmed'`. If another team includes `draft` or `cancelled`, two report tables will disagree even though each query is syntactically valid.

When declaring metrics such as revenue, number of purchasing customers, or completed orders, you must define:

- Which statuses are counted?
- Is the timestamp used the order time, confirmation time, or payment time?
- How are unit prices/taxes/discounts and refunds handled?
- How will missing lines or `NULL` data be interpreted?
- Does one result row represent an order, a customer, or a customer–day?

SQL expresses **exactly the requirement you write**; it does not automatically know unstated business rules.

## 16. Set Operations: Declaratively Combining Results

SQL can combine result sets with compatible column counts and types using operations such as `UNION`, `UNION ALL`, `INTERSECT`, and `EXCEPT` (support/syntax depends on the DBMS).

Example: **“List of customer IDs with confirmed orders or customer IDs in Hà Nội”**:

```sql
SELECT customer_id
FROM orders
WHERE status = 'confirmed'

UNION

SELECT customer_id
FROM customers
WHERE city = 'Hà Nội'

ORDER BY customer_id;
```

Result: `1, 2`. `UNION` eliminates duplicate rows per result-set semantics. If `UNION ALL` is used, rows from both sides are preserved even when duplicated.

| Operator | Purpose |
| --- | --- |
| `UNION` | Combine results and eliminate duplicate rows |
| `UNION ALL` | Combine results, keeping duplicate rows |
| `INTERSECT` | Rows appearing in both results |
| `EXCEPT` | Rows present in the first result but not the second |

Importantly, **both sides must have compatible result structures**, and a trailing `ORDER BY` normally applies to **the final combined result**; do not rely on the physical order of individual branches.

## 17. SQL Does Not Pre-Specify the Physical Plan: The Optimizer's Job

Revisit the query:

```sql
SELECT o.order_id, c.customer_name
FROM orders AS o
JOIN customers AS c
    ON c.customer_id = o.customer_id
WHERE o.status = 'confirmed';
```

The DBMS may consider:

- Reading the `orders` table and filtering status.
- Using an index if appropriate.
- Joining with `customers` via **nested loop**, **hash join**, or **merge join** if the system supports it and the plan fits.
- Using data-distribution statistics to estimate how many rows pass each step.
- Reordering JOINs in semantics-preserving transformations.

**SQL describes *what*, while the optimizer decides most of *how*.** This is a foundational property of declarative querying.

### 17.1. `EXPLAIN` Shows the Estimated Plan

PostgreSQL:

```sql
EXPLAIN
SELECT o.order_id, c.customer_name
FROM orders AS o
JOIN customers AS c
    ON c.customer_id = o.customer_id
WHERE o.status = 'confirmed';
```

`EXPLAIN` lets you inspect a plan chosen by the DBMS. It **does not run the main query to gather actual timings** unless you use an execution mode like `EXPLAIN ANALYZE`.

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT o.order_id, c.customer_name
FROM orders AS o
JOIN customers AS c
    ON c.customer_id = o.customer_id
WHERE o.status = 'confirmed';
```

With `ANALYZE`, PostgreSQL actually executes the query to measure it. The example is a `SELECT`, but **be careful with `EXPLAIN ANALYZE` on data-modifying statements**, because it can execute `INSERT`/`UPDATE`/`DELETE`. When inspecting write statements, use a test environment or appropriate transaction/rollback.

### 17.2. Indexes Help Some Queries Without Changing Meaning

Example:

```sql
CREATE INDEX idx_orders_status_customer
ON orders (status, customer_id);
```

An index can help if most of the table is not `confirmed` or if the filter/join conditions match. With **5 sample rows**, however, the DBMS may choose a sequential scan because it is faster. There is no rule saying “creating an index guarantees a fast query” or “a declarative query is always optimally tuned”.

An index **does not replace** `PRIMARY KEY`/`FOREIGN KEY`/`CHECK` for data semantics. Conversely, valid SQL syntax does not guarantee fast execution on millions of rows. **Correct meaning first, measure the plan second**.

### 17.3. Why Can Two Semantically Identical SQL Queries Differ in Performance?

Certain constructs make it easier or harder for the optimizer to estimate or transform:

- Filtering on an indexed column vs. on a type-cast expression.
- Number of data reads and selectivity of conditions.
- Multi-table `JOIN`s or correlated subqueries.
- `GROUP BY`/`DISTINCT` over large intermediate sets.
- CTEs, window functions, and volatile expressions.
- Requested ordering/pagination via `ORDER BY`/`LIMIT`.

There is no reason to guess that “the shortest query is the fastest”. The goal of an introductory lesson is to **distinguish declarative semantics from execution plans**, and then gradually learn how to measure and optimize.

## 18. SQL Also Expresses Data to Modify: `INSERT`, `UPDATE`, `DELETE`

Part of SQL foundations is understanding that modifying data still targets **a desired set of rows or state**.

### 18.1. Adding Rows with `INSERT`

```sql
BEGIN;

INSERT INTO customers (customer_id, customer_name, city)
VALUES (4, 'Dũng', 'Huế');

SELECT customer_id, customer_name
FROM customers
WHERE customer_id = 4;

ROLLBACK;
```

Inside the transaction, the query sees Dũng. After `ROLLBACK`, the newly inserted row no longer exists in the reverted data state.

### 18.2. Modifying Rows Conditionally with `UPDATE`

```sql
BEGIN;

UPDATE customers
SET city = 'Hải Phòng'
WHERE customer_id = 1;

SELECT customer_id, city
FROM customers
WHERE customer_id = 1;

ROLLBACK;
```

Here `UPDATE` states: “customer rows with ID 1 must have `city` equal to the new value.” There is no need to tell the DBMS how to locate the record on disk pages.

**Be careful:** without `WHERE`, `UPDATE customers SET city=...` applies to **every row** of the table (unless another mechanism prevents it). Being declarative does not make SQL automatically guess that you “only wanted to update one person”.

### 18.3. Deleting Conditionally with `DELETE`

```sql
BEGIN;

DELETE FROM orders
WHERE order_id = 1005;

SELECT order_id FROM orders WHERE order_id = 1005;

ROLLBACK;
```

Order 1005 has no line items so it can be deleted in this example; an order with referencing line items may be blocked by `FOREIGN KEY` and its delete policy. `ROLLBACK` preserves the sample data.

**Do not use `DELETE FROM orders;` if you only want to delete one order**: without a condition, the statement targets every row in the table and may also be blocked by FKs depending on the schema.

### 18.4. DDL: Describing Data Structure and Constraints

`CREATE TABLE` in section 3 is an example of **Data Definition Language (DDL)**. Keys and constraints help the DBMS protect the correctness of write operations:

- `PRIMARY KEY`: unique identifier, non-`NULL`.
- `FOREIGN KEY`: references a valid row in the target table per constraint semantics.
- `NOT NULL`: rejects SQL `NULL` in required columns.
- `CHECK`: restricts the value domain according to a declared condition.
- `UNIQUE`: prevents duplicates per DBMS rules, noting `NULL` handling differences across systems.

**SQL is not just a language for “pulling data out”**; it also lets you declare **what structure and relationships valid data is allowed to have**.

## 19. Transactions: Multiple Declarative Statements Forming One Atomic Change

Some requirements cannot be accurately described by a single operation. For example, “confirm an order after verifying sufficient data” or “transfer money from account A to B” may require multiple read, check, and write steps.

A **transaction** groups operations under a commit boundary. `COMMIT` persists valid changes in the transaction; `ROLLBACK` undoes uncommitted changes under DBMS guarantees.

A safe example illustrating updating an order status:

```sql
BEGIN;

UPDATE orders
SET status = 'confirmed'
WHERE order_id = 1002
  AND status = 'draft';

SELECT order_id, status
FROM orders
WHERE order_id = 1002;

ROLLBACK;
```

Inside the transaction, order 1002 may display `confirmed`. After rollback, the status returns to `draft` per the sample data.

### 19.1. Declarative Language Does Not Replace Multi-Step Business Rules

The statement above **does not yet check** inventory, payment, credit limits, user permissions, or confirmation event creation. In real systems, a transaction must encompass the right operations that need atomicity and use appropriate concurrency controls.

The commonly cited ACID properties:

| Property | General Meaning |
| --- | --- |
| **Atomicity** | Changes in a transaction are committed/rolled back at an atomic boundary |
| **Consistency** | Valid transactions must preserve invariants declared and enforced by the system |
| **Isolation** | Governs how concurrent transactions affect one another |
| **Durability** | Committed changes are protected according to the DBMS's durability guarantees |

**Do not assume `BEGIN ... COMMIT` automatically protects every inventory or balance rule.** You may need conditional updates, row locks, appropriate isolation, and retries. SQL lets you declare update conditions, but the designer remains responsible for defining **which conditions reflect the business logic**.

### 19.2. Conditional Updates to Prevent Negative Data

Suppose an `inventory` table in a real system has `stock_qty`. An SQL statement can express the invariant directly in the condition:

```sql
-- Illustration on a hypothetical inventory table;
-- this table is not in the sample dataset in section 3.
UPDATE inventory
SET stock_qty = stock_qty - 1
WHERE product_id = 101
  AND stock_qty >= 1
RETURNING product_id, stock_qty;
```

This is a **standalone example, not runnable on the four tables in this lesson**. The idea is conditional modification: only decrement stock if sufficient quantity remains. The application must check **the number of updated rows**; if no row is returned, it must not assume the purchase succeeded. Real workflows also need transactions coordinated with orders and payments.

## 20. Parameterized Queries: Declaring Results Without Concatenating Input Strings

SQL queries often have conditions that vary per request, such as selecting orders for a customer whose `customer_id` is sent by a user.

Never build SQL statements by directly concatenating untrusted strings:

```text
DO NOT DO THIS:
sql := "SELECT ... FROM orders WHERE customer_id = " + user_input
```

Input data can be interpreted as **part of SQL syntax**, creating a SQL injection vulnerability.

With PostgreSQL and binding-capable drivers, the SQL form can be:

```sql
SELECT order_id, ordered_on, status
FROM orders
WHERE customer_id = $1
ORDER BY ordered_on DESC, order_id DESC;
```

`$1` is a **parameter bound by the driver/DBMS**, not SQL text substituted via string concatenation. If you need an example runnable directly in PostgreSQL, you can use `PREPARE` / `EXECUTE`:

```sql
PREPARE orders_for_customer(BIGINT) AS
SELECT order_id, ordered_on, status
FROM orders
WHERE customer_id = $1
ORDER BY ordered_on DESC, order_id DESC;

EXECUTE orders_for_customer(1);

DEALLOCATE orders_for_customer;
```

The result for customer 1 includes orders 1005, 1002, and 1001 in descending date order.

**Parameterized queries** separate **defined query syntax** from **input values**. They do not replace authorization checks and business rules, but are a vital component of using SQL safely.

## 21. From Standard SQL to Each DBMS's Dialect

SQL has an international standard and broad common parts such as `SELECT`, `FROM`, `WHERE`, `JOIN`, `GROUP BY`, and many constraints. However, each DBMS has its own **dialect** and feature set.

| Topic | Common Differences |
| --- | --- |
| Data types | `BOOLEAN`, `NUMERIC`, `TIMESTAMP`, JSON, date/time types and variants |
| Row limiting | `LIMIT`, `TOP`, `FETCH FIRST` |
| Auto-generated keys | Identity, sequence, auto-increment |
| INSERT conflicts | `ON CONFLICT`, `ON DUPLICATE KEY UPDATE`, `MERGE` depending on DBMS |
| Strings and collation | Case sensitivity, Unicode, whitespace, `LIKE` |
| `NULL` | Sort ordering, `UNIQUE` handling, and empty strings |
| CTE/window/JSON | Support level, syntax, and optimization capabilities |
| Transactions and locks | Isolation, locking syntax, DDL support inside transactions |
| Query plans | `EXPLAIN`/query-plan tools and different algorithms |

Do not learn SQL by memorizing PostgreSQL syntax and claiming **every SQL snippet runs identically** in MySQL, SQL Server, Oracle, and SQLite. Separate **thinking about the desired result** from **the syntax of a specific system**.

## 22. Common Conceptual Mistakes When Learning Declarative SQL

| Misconception | Why It Is Wrong | Right Way to Think |
| --- | --- | --- |
| “SQL must execute from `SELECT` down to `FROM` in the order I write.” | Syntactic structure is not the physical plan | Understand the logical processing model and the optimizer's role |
| “Without `ORDER BY` I still see ascending IDs, so it's always ordered.” | Results do not guarantee order unless requested | Write explicit `ORDER BY` with tie-breakers |
| “`JOIN` always produces one row per order.” | 1:N relationships can multiply rows | Identify the **grain** of the result |
| “`LEFT JOIN` plus right-side `WHERE` always keeps all left rows.” | `WHERE` can eliminate unmatched padded rows | Distinguish conditions in `ON` vs. `WHERE` |
| “`COUNT(*)` after `LEFT JOIN` counts child rows accurately.” | Unmatched parents still produce one padded row | Use `COUNT(child.pk)` when counting child rows |
| “`SELECT DISTINCT` fixes duplicate data bugs.” | Only deduplicates query output; doesn't protect the table | Use proper keys and constraints |
| “`NULL = NULL` evaluates to `TRUE`.” | SQL uses three-valued logic | Use `IS NULL` and null-safe comparisons when appropriate |
| “`WHERE` uses `COUNT(*)` to filter groups.” | Group conditions belong in `HAVING` or an outer query | Filter rows with `WHERE`, filter groups with `HAVING` |
| “A `SELECT` alias can always be used in `WHERE`.” | Query name-resolution/logical scope differs | Repeat the expression or use a CTE/subquery |
| “Getting revenue just means `SUM` across all orders.” | Need valid statuses, currency, and timestamps | Define business rules before writing SQL |
| “Without an index, SQL cannot run.” | DBMS can scan the table | Indexes are optimization paths, not query syntax |
| “Shorter SQL is definitely faster.” | Performance depends on plan, statistics, I/O, data | Use `EXPLAIN` and measure |
| “`SELECT *` is always convenient and harmless.” | Can load unnecessary or sensitive data | Explicitly list columns to return |
| “`COMMIT` automatically protects all business invariants.” | Transactions don't infer undeclared rules | Design constraints, isolation, and write conditions |
| “Concatenating user strings into SQL is easiest.” | Risk of SQL injection | Use prepared statements and parameter binding |
| “Different DBMS names, but SQL is completely uniform.” | Dialects and semantic differences exist | Check product versions and documentation |

## 23. Practice: Writing SQL from Questions, Not Command Templates

Use the four tables and sample data from section 3. When doing exercises, **explicitly determine what one result row represents** before writing the query. Data-modifying exercises should use `BEGIN` and `ROLLBACK` to preserve the sample state.

### Exercise 1 — Column Selection and Filtering

**Requirement:** list the ID and name of all `electronics` products with a list price of 80,000 VND or higher, sorted by ascending ID.

**Answer:**

```sql
SELECT product_id, product_name
FROM products
WHERE category = 'electronics'
  AND list_price_vnd >= 80000
ORDER BY product_id;
```

Result: USB 32GB and Bộ chuyển đổi.

### Exercise 2 — Finding Confirmed Orders

**Requirement:** list `order_id`, `ordered_on` of `confirmed` orders, newest first.

**Answer:**

```sql
SELECT order_id, ordered_on
FROM orders
WHERE status = 'confirmed'
ORDER BY ordered_on DESC, order_id DESC;
```

Result: order 1003 (2026-01-11) before order 1001 (2026-01-10).

### Exercise 3 — Joining Customers with Orders

**Requirement:** retrieve customer name and order ID of all existing orders, sorted by customer ID then order ID.

**Answer:**

```sql
SELECT c.customer_name, o.order_id
FROM customers AS c
JOIN orders AS o
    ON o.customer_id = c.customer_id
ORDER BY c.customer_id, o.order_id;
```

Chi does not appear because Chi has no orders. If the requirement adds “including customers without orders”, change `JOIN` to `LEFT JOIN`.

### Exercise 4 — Counting Including Customers Without Orders

**Requirement:** one row per customer, along with order count.

**Answer:**

```sql
SELECT c.customer_id, c.customer_name,
       COUNT(o.order_id) AS order_count
FROM customers AS c
LEFT JOIN orders AS o ON o.customer_id = c.customer_id
GROUP BY c.customer_id, c.customer_name
ORDER BY c.customer_id;
```

Result: An 3, Bình 2, Chi 0. Explain why `COUNT(*)` is not used after `LEFT JOIN` if the goal is counting child rows.

### Exercise 5 — Total Amount per Order, Including Empty Orders

**Requirement:** display all five orders, one row per order, with line-item total; orders with no lines display 0.

**Answer:**

```sql
SELECT o.order_id,
       COALESCE(SUM(oi.quantity * oi.unit_price_vnd), 0)
           AS total_vnd
FROM orders AS o
LEFT JOIN order_items AS oi ON oi.order_id = o.order_id
GROUP BY o.order_id
ORDER BY o.order_id;
```

Result by ID: 270,000; 80,000; 280,000; 150,000; 0.

### Exercise 6 — Revenue of Confirmed Orders

**Requirement:** a single number representing the total line-item value of `confirmed` orders, excluding `draft` or `cancelled`.

**Answer:**

```sql
SELECT COALESCE(
    SUM(oi.quantity * oi.unit_price_vnd), 0
) AS confirmed_total_vnd
FROM orders AS o
JOIN order_items AS oi ON oi.order_id = o.order_id
WHERE o.status = 'confirmed';
```

Result: **550,000 VND**. This is the total under the definition *value of confirmed orders in the sample data*, not automatically synonymous with recognized accounting revenue.

### Exercise 7 — Filtering Groups with `HAVING`

**Requirement:** find customers who have at least two orders, returning customer ID and order count.

**Answer:**

```sql
SELECT customer_id, COUNT(*) AS number_of_orders
FROM orders
GROUP BY customer_id
HAVING COUNT(*) >= 2
ORDER BY customer_id;
```

Result: ID 1 has 3 orders; ID 2 has 2 orders.

### Exercise 8 — Customers Without Confirmed Orders

**Requirement:** names of customers who have **never** had a `confirmed` order.

**Answer:**

```sql
SELECT c.customer_name
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'confirmed'
)
ORDER BY c.customer_id;
```

Result: Chi.

### Exercise 9 — Limiting Two Rows Properly

**Requirement:** get the two newest orders, with a clear and stable order when dates tie.

**Answer:**

```sql
SELECT order_id, ordered_on
FROM orders
ORDER BY ordered_on DESC, order_id DESC
LIMIT 2;
```

Result: 1005 and 1004. Explain why `LIMIT 2` without `ORDER BY` cannot prove “newest”.

### Exercise 10 — Distinguishing Counting Units

**Requirement:** how many product lines and how many total units were purchased in order 1001?

**Answer:**

```sql
SELECT
    order_id,
    COUNT(*) AS line_count,
    SUM(quantity) AS unit_count
FROM order_items
WHERE order_id = 1001
GROUP BY order_id;
```

Result: `line_count = 2` and `unit_count = 3`. The question “how many products” requires clarifying “lines/types” vs. “number of units”.

### Exercise 11 — Why Did `LEFT JOIN` Lose Rows?

Compare:

```sql
-- A: filter after JOIN.
SELECT c.customer_name, o.order_id
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
WHERE o.status = 'confirmed'
ORDER BY c.customer_id;

-- B: filter in the JOIN condition.
SELECT c.customer_name, o.order_id
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
   AND o.status = 'confirmed'
ORDER BY c.customer_id;
```

**Answer:** A returns only An–1001 and Bình–1003; B also returns Chi–`NULL`. `WHERE` in A eliminates Chi because `o.status = 'confirmed'` evaluates to `UNKNOWN`.

### Exercise 12 — Writing Two Semantically Equivalent SQL Queries

**Requirement:** get `confirmed` order IDs and total amount per order, sorted descending.

Write one version using `JOIN + GROUP BY` directly, and one using a `CTE` to compute order totals first. Compare the results and answer: **Does a CTE force PostgreSQL to write a temporary table to disk?**

**Hint:** use the two styles in section 11, omitting the customer name if not needed. A CTE is a logical construct; the DBMS may optimize or materialize it depending on the case, so you should not assume it is always a physical table.

### Exercise 13 — Updating with a Transaction

**Requirement:** change Chi's city to Huế inside a transaction, read it back, then roll back.

**Answer:**

```sql
BEGIN;

UPDATE customers
SET city = 'Huế'
WHERE customer_id = 3;

SELECT customer_id, city
FROM customers
WHERE customer_id = 3;

ROLLBACK;
```

Inside the transaction, Huế is visible; after `ROLLBACK`, the data returns to Cần Thơ. Explain why an `UPDATE` statement without `WHERE` carries a different meaning.

### Exercise 14 — Declarative SQL and Execution Plans

**Requirement:** run `EXPLAIN` on the query for confirmed orders, noting whether the DBMS chooses a table scan or an index. Then explain why SQL **does not need to specify** the join/scan algorithm and why with five orders, a sequential scan may be chosen.

**Hint:** the `WHERE status='confirmed'` clause does not change in meaning when the DBMS changes the access path; `EXPLAIN` shows the plan, while a correct result depends on query rules and data.

### Exercise 15 — Designing a Query from Natural Language Yourself

**Prompt:** “One row per customer, along with total value of **confirmed** orders. Those without confirmed orders must still appear with a total of 0. Sort by total descending, breaking ties by customer ID ascending.”

**Suggested solution:**

```sql
WITH totals_by_customer AS (
    SELECT
        o.customer_id,
        SUM(oi.quantity * oi.unit_price_vnd) AS confirmed_total_vnd
    FROM orders AS o
    JOIN order_items AS oi
        ON oi.order_id = o.order_id
    WHERE o.status = 'confirmed'
    GROUP BY o.customer_id
)
SELECT
    c.customer_id,
    c.customer_name,
    COALESCE(t.confirmed_total_vnd, 0) AS total_vnd
FROM customers AS c
LEFT JOIN totals_by_customer AS t
    ON t.customer_id = c.customer_id
ORDER BY total_vnd DESC, c.customer_id ASC;
```

Result:

| customer_id | customer_name | total_vnd |
| ---: | --- | ---: |
| 2 | Bình | 280,000 |
| 1 | An | 270,000 |
| 3 | Chi | 0 |

This solution names the intermediate result at **one customer** grain, then `LEFT JOIN`s to retain all customers. This exemplifies thinking **“what is each result row?” before writing SQL**.

## 24. Checklist When Turning a Question into an SQL Query

Before running a query used for an API or report, verify:

- [ ] Can the **desired result** be stated in one clear sentence?
- [ ] Have you identified **which entity/group each result row represents**?
- [ ] Have you chosen the right **source tables** and columns to return?
- [ ] Do the filter conditions accurately reflect status, date ranges, and business scope?
- [ ] Are `JOIN ... ON` conditions on the right keys; is there a risk of multiplying rows?
- [ ] Do you need to preserve **unmatched** rows via `LEFT JOIN`?
- [ ] Does `COUNT(*)` or `COUNT(column)` match the counting semantics?
- [ ] Are `WHERE` and `HAVING` used at the proper row/group scopes?
- [ ] Have `NULL`, empty results, and default values been handled under explicit rules?
- [ ] Do you actually need deduplication, or should the source relationship/constraint be fixed?
- [ ] If ordering or pagination is needed, is there an `ORDER BY` with a tie-breaker?
- [ ] Are needed columns listed explicitly instead of unnecessary `SELECT *`?
- [ ] Are SQL parameters used instead of concatenating untrusted input strings?
- [ ] For write statements, is `WHERE` scoped, row count checked, and an appropriate transaction chosen?
- [ ] Have results been tested on cases with **0, 1, and many** related rows?
- [ ] Once semantically right, have you measured the plan/latency on sufficiently large data before optimizing?
- [ ] Is the syntax used valid for the deployed **DBMS and version**?

## 25. Summary

**SQL is a language with a declarative core:** the writer specifies **the desired result set or change** via source tables, conditions, joins, grouping, aggregation, and ordering; the DBMS chooses most of the physical execution steps to fulfill that request.

Key takeaways:

1. **Start from the business question.** Write down clearly whether a result row represents a customer, order, order line, or aggregated group.
2. **Express the right operations.** `SELECT` picks columns/expressions; `FROM` names sources; `WHERE` filters rows; `JOIN` expresses relationships; `GROUP BY`/`HAVING` aggregate and filter groups; `ORDER BY` determines order.
3. **Understand semantics, not just syntax.** SQL generally keeps duplicate rows without `DISTINCT`; `NULL` uses three-valued logic; `LEFT JOIN` and `COUNT` require attention to unmatched padded rows.
4. **Separate logical queries from physical plans.** Indexes, statistics, and the optimizer affect performance without altering the user-requested result conditions.
5. **Write SQL responsibly.** Keys and constraints protect data, transactions protect multi-step changes, parameters protect syntax from untrusted input, and `EXPLAIN` supports measuring before optimizing.

The core question when learning SQL is not **“which loop will I iterate data with?”**, but **“how can I accurately describe which rows and values must be returned, or which changes must be achieved, so the DBMS can execute them correctly and optimize them?”**. Mastering that mindset gives you the foundation to advance to complex JOINs, subqueries, views, transactions, indexing, and large-scale data operations.
