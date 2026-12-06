# Relational Model: Tables, Rows, and Columns

## 1. Why Do We Need the Relational Model?

Suppose a Java e-commerce application must store customers, products, orders, and the items within each order. If everything is stuffed into one string or one large record, the same customer email may be duplicated hundreds of times; changing an email easily leads to inconsistent data, and calculating total revenue per customer becomes difficult.

The **relational model** organizes data into *relations*. In common SQL implementations, a relation is represented by a **table**, each object or event is represented by a **row**, and each attribute is represented by a **column**. Tables link to one another using key values, enabling structured data storage and combined queries across them.

This lesson belongs to the **Storage Models** chapter of **DATA_PERSISTENCE_FUNDAMENTALS**. The focus is on how to represent durable data, design sound schemas, and recognize key constraints before writing a Java persistence layer.

After this lesson, learners will be able to:

- Distinguish tables, rows, columns, schemas, and the current data instance of a table.
- Identify primary keys, foreign keys, and one-to-many and many-to-many relationships.
- Create a small SQL schema with appropriate data types and integrity constraints.
- Read multi-table join queries and understand when results multiply rows or produce NULL values.
- Spot common data-modeling mistakes and map SQL results back to Java objects.

## 2. Tables, Rows, Columns, and Schemas

Example **customer** table:

| customer_id | full_name | email |
| ---: | --- | --- |
| 1 | Nguyễn An | an@example.com |
| 2 | Trần Bình | binh@example.com |

Core concepts:

| Concept | Meaning | Example |
| --- | --- | --- |
| **Table** | Collection of identically structured records in a SQL schema | **customer** |
| **Column** | Attribute with a defined name and data type | **email** with type VARCHAR(255) |
| **Row** | A record consisting of values corresponding to the columns | Customer with **customer_id = 1** |
| **Schema** | Structural definition: tables, columns, types, keys, constraints, and relationships | Definition **customer(customer_id, full_name, email)** |
| **Data instance** | Set of rows existing at a given point in time | The two customers in the example table |

The **schema** changes relatively infrequently, usually via migrations; **data** changes continuously through inserts, updates, and deletes. In some database systems like PostgreSQL, the term *schema* also refers to a namespace containing tables. Always clarify whether you mean the *data structure* or the *namespace*.

A row can be thought of as a tuple of values, and a column as an attribute. In the mathematical relational model, a relation is a set of tuples: there is no fixed row order and no duplicate tuples. SQL implements these ideas with pragmatic differences: a table without a key can still hold identical rows; SELECT results usually preserve duplicates unless DISTINCT or grouping is used. **Never rely on physical row storage order**; if ordered output is needed, use ORDER BY.

### 2.1. Choosing the Right Data Types

Data types restrict the domain of values a column is permitted to hold. For example:

- **BIGINT** for large-range integer identifiers.
- **VARCHAR(n)** for length-bounded strings; emails and SKUs need dedicated validation rules in the application or database if required.
- **INTEGER** for quantities.
- **NUMERIC(12,2)** for fixed-precision decimal monetary amounts; avoid binary floating-point types like FLOAT for direct money calculations.
- **TIMESTAMPTZ** (PostgreSQL) for points in time with timezone semantics; applications typically exchange timestamps via Java `Instant` or `OffsetDateTime` compatible with the driver.

Data types form part of the contract between the application and the database. Choices that are too loose allow invalid data in; choices that are too restrictive can cause errors as business requirements evolve.

## 3. From Business Domain to Related Tables

For a sales application, there are four main entities:

1. **customer**: customer information.
2. **product**: current product information.
3. **purchase_order**: an order placed by a customer.
4. **order_item**: a product line item belonging to an order, containing quantity and unit price at order time.

Relationships between them:

~~~mermaid
erDiagram
    CUSTOMER ||--o{ PURCHASE_ORDER : "places"
    PURCHASE_ORDER ||--o{ ORDER_ITEM : "contains"
    PRODUCT ||--o{ ORDER_ITEM : "purchased_in"

    CUSTOMER {
        bigint customer_id PK
        varchar email UK
        varchar full_name
    }
    PRODUCT {
        bigint product_id PK
        varchar sku UK
        numeric current_price
    }
    PURCHASE_ORDER {
        bigint order_id PK
        bigint customer_id FK
        timestamptz created_at
        varchar status
    }
    ORDER_ITEM {
        bigint order_id PK, FK
        bigint product_id PK, FK
        integer quantity
        numeric unit_price
    }
~~~

The **1–n** notation means one customer can have many orders, while each order belongs to one customer. An order has many line items; a product can appear in many orders. Therefore, the **many-to-many** relationship between orders and products is split into the junction table **order_item**.

Sample data:

**customer**

| customer_id | full_name |
| ---: | --- |
| 1 | Nguyễn An |

**product**

| product_id | sku | current_price |
| ---: | --- | ---: |
| 10 | MOUSE-01 | 150000.00 |
| 11 | KEY-01 | 350000.00 |

**purchase_order**

| order_id | customer_id | status |
| ---: | ---: | --- |
| 100 | 1 | PAID |

**order_item**

| order_id | product_id | quantity | unit_price |
| ---: | ---: | ---: | ---: |
| 100 | 10 | 2 | 150000.00 |
| 100 | 11 | 1 | 350000.00 |

The total for order **100** is **2 × 150000 + 1 × 350000 = 650000**. The **unit_price** column records the price at the time of purchase: if **product.current_price** changes later, order history retains the actual transacted amount. This is an example of *intentionally storing a separate historical value* according to business requirements.

## 4. Identifying Keys and Integrity Constraints

### 4.1. Primary Key (PRIMARY KEY)

A **primary key** uniquely identifies each row in a table and cannot be NULL. In **customer**, **customer_id** is the primary key. An auto-generated numeric ID is a form of *surrogate key*; a business-meaningful identifier can also serve as a natural key when it is stable and truly unique.

A primary key can span multiple columns. Under the rule that a product appears at most once per order, **(order_id, product_id)** is the composite primary key of **order_item**. If business rules allow the same product on multiple lines (e.g., different configurations/promotions), the key design must change, such as using **order_item_id** and adding distinguishing attributes.

### 4.2. Foreign Key (FOREIGN KEY)

A **foreign key** ensures that a referencing value points to an existing row in the referenced table, unless the column allows NULL. For example, **purchase_order.customer_id** references **customer.customer_id**.

An order with **customer_id = 999** cannot be saved when customer 999 does not exist (assuming foreign key constraints are enforced). This protects **referential integrity**, even when multiple applications write to the database concurrently.

When deleting a referenced row, choose an appropriate rule such as **RESTRICT / NO ACTION**, **CASCADE**, or **SET NULL** (exact names and check timing depend on the DBMS). For order data requiring historical preservation, it is usually better to prevent deleting referenced customers or products—or apply deactivation—rather than cascading deletes.

### 4.3. Other Constraints

- **NOT NULL**: requires a value, such as customer name and quantity.
- **UNIQUE**: prevents duplicate values across the constrained columns, such as normalized emails per business rules. Handling of multiple NULLs under UNIQUE can vary across DBMSs.
- **CHECK**: validity predicate, such as quantity > 0 and non-negative price.
- **DEFAULT**: supplies a default value when an insert statement omits the column, such as status NEW.

Constraints inside the database complement checks in the Java layer: Java provides user-friendly error messages, while the database serves as the final line of defense when other actors access the data.

## 5. Concrete SQL Schema Declaration

The DDL below uses **PostgreSQL** for illustration. ID generation syntax, timestamp types, and certain constraint details may differ in MySQL, SQL Server, or other DBMSs.

~~~sql
CREATE TABLE customer (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email       VARCHAR(255) NOT NULL UNIQUE,
    full_name   VARCHAR(200) NOT NULL
);

CREATE TABLE product (
    product_id    BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sku           VARCHAR(64) NOT NULL UNIQUE,
    name          VARCHAR(200) NOT NULL,
    current_price NUMERIC(12, 2) NOT NULL
                  CHECK (current_price >= 0)
);

CREATE TABLE purchase_order (
    order_id     BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id  BIGINT NOT NULL REFERENCES customer(customer_id),
    created_at   TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status       VARCHAR(20) NOT NULL DEFAULT 'NEW'
                 CHECK (status IN ('NEW', 'PAID', 'CANCELLED'))
);

CREATE TABLE order_item (
    order_id   BIGINT NOT NULL REFERENCES purchase_order(order_id),
    product_id BIGINT NOT NULL REFERENCES product(product_id),
    quantity   INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0),
    PRIMARY KEY (order_id, product_id)
);
~~~

Note several design decisions:

- Table creation order follows foreign key dependencies: parent tables before referencing tables.
- **order_item** holds both **order_id** and **product_id** to connect orders to products.
- The price stored in **order_item.unit_price** is the locked-in price; **product.current_price** only represents current product information.
- New orders get **status = NEW** via DEFAULT; CHECK permits only the three listed states. CHECK cannot enforce *state transitions* (such as NEW → PAID) by itself; those rules require additional control.
- The FK constraints use PostgreSQL's default delete behavior; actual deletion policies must be designed around historical retention needs.

DDL describes the **shape and invariants of data**, whereas insert, update, and query operations (DML) act upon the rows inside that shape.

## 6. Querying Data from Tables and Rows

### 6.1. Selecting Columns, Filtering Rows, and Sorting

~~~sql
SELECT order_id, created_at, status
FROM purchase_order
WHERE customer_id = 1
ORDER BY created_at DESC, order_id DESC;
~~~

- **SELECT** specifies columns to read.
- **FROM** specifies the source table.
- **WHERE** filters rows matching the predicate.
- **ORDER BY** specifies the return order.

Without ORDER BY, the result **is not guaranteed to have a stable order**, even if one run happens to align with ID order.

### 6.2. Combining Tables with JOIN

~~~sql
SELECT
    o.order_id,
    c.full_name,
    p.sku,
    oi.quantity,
    oi.unit_price
FROM purchase_order AS o
JOIN customer AS c ON c.customer_id = o.customer_id
JOIN order_item AS oi ON oi.order_id = o.order_id
JOIN product AS p ON p.product_id = oi.product_id
WHERE o.order_id = 100
ORDER BY p.sku;
~~~

With the sample data, this query returns **two rows**, one per product in order 100. Seeing **order_id** and **full_name** repeated across result rows is normal: **a one-to-many JOIN can expand one parent row into multiple result rows**. Developers must not assume each order corresponds to a single row after joining with detail tables.

**INNER JOIN** keeps only pairs of rows matching the join condition. **LEFT JOIN** keeps all rows from the left side even when there is no matching row on the right; right-side columns appear as NULL. For example, to include orders with no line items yet:

~~~sql
SELECT o.order_id, oi.product_id
FROM purchase_order AS o
LEFT JOIN order_item AS oi ON oi.order_id = o.order_id;
~~~

If you move conditions on **oi** into WHERE without handling NULL, the query can unintentionally filter out empty orders and defeat the LEFT JOIN.

### 6.3. Grouping to Compute Totals

~~~sql
SELECT
    o.order_id,
    c.full_name,
    SUM(oi.quantity * oi.unit_price) AS total_amount
FROM purchase_order AS o
JOIN customer AS c ON c.customer_id = o.customer_id
JOIN order_item AS oi ON oi.order_id = o.order_id
WHERE o.status = 'PAID'
GROUP BY o.order_id, c.full_name
ORDER BY o.order_id;
~~~

For order 100, **total_amount = 650000.00**. **GROUP BY** collapses rows sharing the same grouping key, and **SUM** totals the line amounts. Because the query uses INNER JOIN, orders without line items do not appear. To include empty orders with a total of 0, use LEFT JOIN and **COALESCE(SUM(...), 0)**.

### 6.4. Inserting and Updating Rows

~~~sql
INSERT INTO customer (email, full_name)
VALUES ('lan@example.com', 'Lê Lan');

UPDATE customer
SET full_name = 'Lê Ngọc Lan'
WHERE email = 'lan@example.com';
~~~

Always verify the WHERE scope before UPDATE or DELETE: omitting WHERE affects every row in the table. In applications, update by a stable identifier such as the primary key, and verify the affected row count when business logic requires exactly one record.

## 7. NULL Values and Result Correctness

**NULL** represents the absence of a value in SQL. It is not synonymous with an empty string, 0, or FALSE. Standard comparisons with NULL evaluate to **UNKNOWN** (three-valued logic: TRUE, FALSE, UNKNOWN).

~~~sql
-- Correct: find rows missing a value
SELECT customer_id
FROM customer
WHERE email IS NULL;

-- Incorrect intent: email = NULL never evaluates to TRUE
SELECT customer_id
FROM customer
WHERE email = NULL;
~~~

In this lesson's schema, **customer.email** is declared NOT NULL so the first query returns no rows; the example illustrates general syntax. When a column permits NULL, use **IS NULL / IS NOT NULL** to check it. Be especially careful with **NOT IN** when the comparison set contains NULL, and with how grouping, filtering, and aggregation treat missing values.

## 8. Normalization: Putting Each Piece of Information in Its Proper Place

A common design mistake is structuring an order table like this:

| order_id | customer_name | customer_email | product_1 | product_2 |
| ---: | --- | --- | --- | --- |
| 100 | Nguyễn An | an@example.com | MOUSE-01 | KEY-01 |

This design causes several problems:

- Columns **product_1**, **product_2** do not scale when an order has 3 or 20 products.
- Customer name and email repeat across many orders; changing an email easily leaves inconsistent records (**update anomaly**).
- Before placing an order, a customer cannot be represented separately if the system only has an orders table (**insertion anomaly**).
- Deleting a customer's sole order can lose the customer's information (**deletion anomaly**).

Splitting into **customer → purchase_order → order_item** solves the core issues by representing each kind of fact in an appropriate table and linking via keys. This idea underpins **normalization**: reducing redundancy and improper data dependencies.

Normalization does not forbid all duplicated data. **order_item.unit_price** is stored separately because it is a historical fact distinct from **product.current_price**. Whenever intentionally denormalizing to optimize queries, document the authoritative source and how consistency is maintained.

## 9. From SQL Rows to Java Objects

In a persistence layer, a SQL row is typically mapped to a Java object or read DTO. The JDBC example below assumes a valid **java.sql.Connection**:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;

final class OrderQueries {
    record OrderRow(long id, String status) {}

    static List<OrderRow> findByCustomer(Connection connection, long customerId)
            throws SQLException {
        String sql =
                "SELECT order_id, status " +
                "FROM purchase_order " +
                "WHERE customer_id = ? " +
                "ORDER BY created_at DESC, order_id DESC";

        List<OrderRow> rows = new ArrayList<>();
        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, customerId);

            try (ResultSet result = statement.executeQuery()) {
                while (result.next()) {
                    rows.add(new OrderRow(
                            result.getLong("order_id"),
                            result.getString("status")
                    ));
                }
            }
        }
        return rows;
    }
}
~~~

Here:

- **PreparedStatement** binds parameters by type, avoiding direct string concatenation of inputs into SQL and reducing SQL injection risk.
- **ResultSet** exposes query rows; Java reads row by row and maps columns to fields.
- **try-with-resources** closes the statement and result set even if an error occurs.
- **long** suits NOT NULL ID columns; if mapping a nullable numeric column, note that **getLong** returns 0 for SQL NULL, so check **wasNull()** or use an appropriate mapping.
- The example assumes the caller manages Connection lifecycle; query code does not open or close the connection itself.

A Java object **does not necessarily correspond one-to-one with a table**: an order-total DTO may come from JOIN and GROUP BY, while a business aggregate can span multiple tables. An order and its line items must be written in **the same transaction** when business logic requires creating them atomically. For example, if inserting the order header succeeds but inserting line items fails, rollback prevents an incomplete order state. Isolation levels and concurrency control are subsequent aspects of persistence; they build on a sound schema but cannot be replaced by schema alone.

## 10. Logical Relations vs. Physical Storage

The relational model describes **what the data means** and **what constraints must hold**. It does not dictate exactly how data pages are arranged on disk. The DBMS decides page layout, index organization, JOIN algorithms, and query execution.

Still, table design directly impacts performance:

- Queries filtering by **purchase_order.customer_id** often warrant indexing that column if customer lookups are frequent.
- Primary keys are usually backed by a unique index in the DBMS, whereas **foreign keys are not automatically indexed in every DBMS**; check your specific system.
- Each index speeds up certain read patterns while increasing storage and write overhead.
- Selecting only needed columns reduces data transfer and Java mapping overhead.

Example optional index in PostgreSQL:

~~~sql
CREATE INDEX idx_purchase_order_customer_created
ON purchase_order (customer_id, created_at DESC);
~~~

This index can help queries filtering by customer and sorting by timestamp. **You cannot claim a query is always faster** without inspecting actual data, value distribution, execution plans, and system load. When performance matters, use **EXPLAIN (ANALYZE, BUFFERS)** in a controlled environment to observe actual execution.

The relational model is especially well suited when data has clear structure, rich constraints, inter-entity relationships, and combinatorial query needs. In return, schema changes must be managed via migrations and complex JOINs require performance attention. Do not choose a model merely because JSON or tables look more convenient; decide based on data structure, integrity requirements, and primary query patterns.

## 11. Common Mistakes and Self-Check

| Symptom | Consequence | Fix |
| --- | --- | --- |
| Storing product lists as columns product_1, product_2... | Line count is capped; hard to filter and aggregate | Use a multi-row **order_item** table |
| Missing primary key or UNIQUE on business identifiers | Duplicate rows, erroneous updates | Declare PK; add UNIQUE where appropriate |
| Storing customer_id without an FK constraint | Orders can point to nonexistent customers | Declare FOREIGN KEY and delete rules |
| Using FLOAT for monetary calculations | Binary floating-point rounding errors | Use NUMERIC/DECIMAL and BigDecimal in Java |
| Using current product price for historical orders | Price changes corrupt historical payment records | Store unit price at transaction time |
| Relying on row insertion order | Pagination/output shifts unpredictably | Use ORDER BY with deterministic tie-breakers |
| One-to-many JOIN then COUNT(*) as order count | Counts line items instead of orders | Group by order or COUNT(DISTINCT order_id), depending on goal |
| Assuming NULL equals 0 or empty string | Missed filter results or wrong logic | Define NULL semantics, use IS NULL |

### Practice Scenario

A system has 100 customers, each with many orders; each order can have many products.

1. **Why not store a list of product_ids in a single string on purchase_order?** Because you cannot enforce foreign keys per product, cannot easily query/aggregate, and cannot control per-line quantities or unit prices.
2. **Which key identifies a row in order_item?** In the stated design, use the composite key (**order_id**, **product_id**) because each product appears at most once per order.
3. **When product price changes from 150000 to 170000, does order 100's total change?** No, because the order total uses **order_item.unit_price** captured at transaction time.
4. **To fetch a customer's newest orders, what should be used?** Filter by **customer_id**, use **ORDER BY created_at DESC, order_id DESC**; consider an index based on measurements.
5. **What if Java saves purchase_order successfully but fails to save order_item?** Use a transaction so both steps commit or roll back together, avoiding incomplete data.

## 12. Key Takeaways

A **table** represents an entity or relationship type; a **row** is a record; a **column** is an attribute with a specific domain. **Primary keys** identify rows, **foreign keys** link tables, and **NOT NULL / UNIQUE / CHECK** protect integrity. SQL queries can join and aggregate data across multiple tables, provided you understand JOIN expansion, NULL logic, and result ordering. A clear relational schema is the foundation for a durable, consistent, and scalable Java persistence layer.
