# RDBMS and the Relationship Between Relational Management Systems and SQL

When an application needs to store customers, orders, and the relationships between them, a **Relational Database Management System (RDBMS)** is a common choice. **SQL (Structured Query Language)** is the standardized language that helps applications and users define, read, modify, and control data within that system.

These two concepts are closely tied yet not identical: **an RDBMS is the software that manages data and enforces rules; SQL is the language used to express requests against that data**. This lesson focuses on their roles in database management fundamentals while connecting them to table structures, keys, integrity constraints, normalization, transactions, concurrent access, and indexes.

## 1. Distinguishing Database, DBMS, RDBMS, and SQL

| Concept | Nature | Primary Role | Example |
|---|---|---|---|
| **Database** | An organized and stored collection of data | Holds the information to be managed | Customer and order data for a store |
| **DBMS (Database Management System)** | General-purpose database management software | Stores, retrieves, protects, and coordinates access to data | A relational management system or a document management system |
| **RDBMS** | A DBMS based on the relational model | Manages tables, logical relationships, keys, constraints, and data operations | PostgreSQL, MySQL, Microsoft SQL Server, Oracle Database, SQLite |
| **SQL** | A declarative language for working with data | Describes the data to retrieve or the operation to perform | `SELECT`, `INSERT`, `CREATE TABLE`, `COMMIT` |

An RDBMS typically supports SQL as its primary access interface. However, an SQL statement by itself does not store data: the RDBMS must parse the statement, check permissions and constraints, choose an execution strategy, and then read or write data. Conversely, SQL also appears in many data analytics tools and in certain non-purely-relational systems or systems with SQL-compatible interfaces.

High-level interaction flow:

```mermaid
flowchart LR
    A["Application / User"] -->|"Sends SQL statement"| B["RDBMS"]
    B --> C["Parses and validates statement"]
    C --> D["Plans and executes"]
    D <--> E[("Tables, indexes, data")]
    D -->|"Results or errors"| A
```

For example, when an application sends `SELECT full_name FROM customers WHERE customer_id = 1;`, SQL describes the **desired result**; the DBMS decides whether to scan the table or use an index, applies permission checks, and returns the result. The query author generally does not specify step-by-step physical data reads.

## 2. The Relational Model as the Foundation of an RDBMS

In the relational model, a **relation** is theoretically a set of **tuples** over a set of **attributes**. When implemented with SQL, we typically work with:

- **Table**: a structure storing data in columns and rows; a table usually represents an entity type or a relationship.
- **Column**: an attribute with a name and data type, such as `email VARCHAR(255)`.
- **Row**: a record consisting of values for the columns, such as a single customer.
- **Schema**: definitions of tables, columns, data types, keys, constraints, and related objects.
- **Primary key (PK)**: uniquely identifies a row; primary key values must be unique and non-`NULL`.
- **Foreign key (FK)**: a column or group of columns referencing a referenceable key in another table (or the same table), maintaining links and referential integrity.

For example, one customer can have many orders:

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : "has"
    CUSTOMERS {
        integer customer_id PK
        varchar full_name
        varchar email UK
    }
    ORDERS {
        integer order_id PK
        integer customer_id FK
        date ordered_at
        numeric total_amount
        varchar status
    }
```

The **one-to-many (1–N)** relationship is represented by `orders.customer_id` referencing `customers.customer_id`. There is no need to repeat the customer's full name and email on every order; a `JOIN` combines the data when needed.

**Note on theory vs. practical SQL:** a mathematical relation is a set and therefore has no duplicate tuples or fixed order. SQL query results can normally contain duplicate rows (*bag/multiset semantics*); use `DISTINCT` when deduplication is required. Tables and query results also **have no guaranteed ordering** without `ORDER BY`.

### Keys and Constraints Protect Data Quality

| Constraint | Meaning | Example |
|---|---|---|
| `PRIMARY KEY` | Uniquely identifies a row; cannot be empty | Each customer has a `customer_id` |
| `FOREIGN KEY` / `REFERENCES` | Referenced data must be valid according to FK rules | An order cannot point to a non-existent customer |
| `NOT NULL` | Disallows missing values in a column | Every customer must have a name |
| `UNIQUE` | Prevents duplicate values or combinations according to DBMS rules | Prevents two customers from sharing the same email |
| `CHECK` | Enforces a logical condition | Total amount is non-negative; status belongs to an allowed set |
| `DEFAULT` | Supplies a default value if none is provided on insert | Default order status is `NEW` |

Constraints checked by the RDBMS take effect whether data is written from a web application, an import job, or an admin tool. Validating only in the application UI will not guarantee that every write path obeys the same rules.

## 3. SQL as the Declarative Interface of an RDBMS

SQL is called a **declarative language** because the author typically describes *what data is wanted or what change is desired*; the RDBMS engine determines the execution plan. Common statement categories include:

| Group | Purpose | Representative Statements |
|---|---|---|
| **DDL** – Data Definition Language | Define and alter structure | `CREATE`, `ALTER`, `DROP` |
| **DML** – Data Manipulation Language | Insert, update, and delete data | `INSERT`, `UPDATE`, `DELETE` |
| **Data Querying** (often called DQL) | Read and aggregate data | `SELECT` |
| **DCL** – Data Control Language | Grant and revoke privileges | `GRANT`, `REVOKE` |
| **TCL** – Transaction Control Language | Control transactions | `BEGIN` / `START TRANSACTION`, `COMMIT`, `ROLLBACK` |

This is a **grouping for learning purposes**; not all documentation or DBMSs separate DQL from DML in the exact same way.

These commands are sent via command-line tools, admin consoles, database drivers, or application APIs. In real applications, user input should be passed using **parameterized (prepared) queries** instead of concatenating input strings directly into SQL, in order to prevent SQL injection.

## 4. End-to-End Walkthrough Example: Customers and Orders

The SQL examples below use **PostgreSQL syntax** and can be practiced in an empty database. Other RDBMSs may require adjustments for auto-generated identity columns, data types, result limiting, or transaction handling.

### Step 1: Create Tables Using DDL

```sql
CREATE TABLE customers (
    customer_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name   VARCHAR(100) NOT NULL,
    email       VARCHAR(255) NOT NULL UNIQUE
);

CREATE TABLE orders (
    order_id     INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id  INTEGER NOT NULL REFERENCES customers(customer_id),
    ordered_at   DATE NOT NULL,
    total_amount NUMERIC(12, 2) NOT NULL CHECK (total_amount >= 0),
    status       VARCHAR(12) NOT NULL DEFAULT 'NEW'
                 CHECK (status IN ('NEW', 'PAID', 'CANCELLED'))
);
```

Here:

- `IDENTITY` lets the RDBMS generate an identifier automatically when inserting a row.
- `orders.customer_id` is a foreign key: you cannot insert an order for a non-existent customer ID.
- `NUMERIC(12, 2)` is better suited than floating-point types for monetary values requiring exact representation to two decimal places in this example.
- `CHECK` prevents invalid data such as `total_amount = -100` or `status = 'UNKNOWN'`.

This design models each order's total amount; in a full e-commerce system, there are typically also product tables, order line items, and pricing calculation rules.

### Step 2: Insert Data Using DML

```sql
INSERT INTO customers (full_name, email)
VALUES
    ('An',   'an@example.com'),
    ('Bình', 'binh@example.com'),
    ('Chi',  'chi@example.com');

INSERT INTO orders (customer_id, ordered_at, total_amount, status)
VALUES
    ((SELECT customer_id FROM customers WHERE email = 'an@example.com'),
     DATE '2026-12-01', 500000, 'PAID'),
    ((SELECT customer_id FROM customers WHERE email = 'an@example.com'),
     DATE '2026-12-02', 200000, 'NEW'),
    ((SELECT customer_id FROM customers WHERE email = 'binh@example.com'),
     DATE '2026-12-03', 300000, 'PAID');
```

This creates three customers: An has two orders, Bình has one order, and Chi has no orders yet. The subqueries looking up `customer_id` by email keep the example independent of what starting number the identity sequence generates.

If you try to insert another customer with email `an@example.com`, the RDBMS will reject it due to the `UNIQUE` violation. If you insert an order with a non-existent `customer_id`, the RDBMS will reject it due to the foreign key violation.

### Step 3: Read and Filter Data Using SELECT

```sql
-- Retrieve only paid orders.
SELECT order_id, customer_id, ordered_at, total_amount
FROM orders
WHERE status = 'PAID'
ORDER BY ordered_at DESC, order_id DESC;
```

`SELECT` specifies the columns to return; `FROM` specifies the source; `WHERE` filters records; `ORDER BY` guarantees ordering by the specified criteria. In real projects, select only the columns needed rather than defaulting to `SELECT *`, especially on large tables or tables containing sensitive columns.

### Step 4: Combine Tables Using JOIN

```sql
SELECT
    o.order_id,
    c.full_name,
    o.ordered_at,
    o.total_amount
FROM orders AS o
INNER JOIN customers AS c
    ON c.customer_id = o.customer_id
WHERE o.status = 'PAID'
ORDER BY o.order_id;
```

`INNER JOIN` returns pairs of rows matching the join condition: on the sample data, the result is the paid orders for An and Bình. Foreign keys protect the relationship during writes; `JOIN` **reads** data from related tables to build the desired output. The two mechanisms serve different roles.

### Step 5: Aggregate Data While Retaining Customers Without Orders

```sql
SELECT
    c.customer_id,
    c.full_name,
    COUNT(o.order_id) AS so_don_da_thanh_toan,
    COALESCE(SUM(o.total_amount), 0) AS tong_tien_da_thanh_toan
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
   AND o.status = 'PAID'
GROUP BY c.customer_id, c.full_name
ORDER BY tong_tien_da_thanh_toan DESC, c.customer_id;
```

Results on the sample data **before any subsequent updates**:

| Customer | Paid Order Count | Paid Total Amount |
|---|---:|---:|
| An | 1 | 500000 |
| Bình | 1 | 300000 |
| Chi | 0 | 0 |

`LEFT JOIN` preserves all customers from the left table, including Chi who has no orders. The `o.status = 'PAID'` condition is placed in `ON` so customers without paid orders are not dropped. Moving this condition into `WHERE` without proper handling would filter out rows with `NULL` values on the orders side.

`COUNT(o.order_id)` counts orders with non-`NULL` IDs, so it returns 0 for Chi; `COUNT(*)` after a `LEFT JOIN` would count the `NULL`-extended row as well. `SUM` over a set with no non-null values returns `NULL`, so `COALESCE(..., 0)` is used to display 0.

### Step 6: Update Data Within a Transaction

```sql
BEGIN;

UPDATE orders
SET status = 'PAID'
WHERE customer_id = (
    SELECT customer_id
    FROM customers
    WHERE email = 'an@example.com'
)
  AND status = 'NEW';

COMMIT;
```

This example updates An's `NEW` order to `PAID`. After `COMMIT`, re-running the aggregation query will show An has **2 paid orders totaling 700000**. In a real workflow, payment processing must also verify authorization, order state, idempotency, and payment gateway outcomes; updating status directly here only illustrates SQL.

`BEGIN` starts a transaction; `COMMIT` finalizes changes; to discard all *uncommitted* changes in a transaction, use `ROLLBACK`. A transaction can contain multiple SQL statements to group changes that must remain consistent. Undoing a change that has already been `COMMIT`ted is not guaranteed by `ROLLBACK` alone.

## 5. How Do SQL and Relational Operations Relate?

The relational model provides the mathematical foundation for describing data and transformations; SQL provides a practical syntax for expressing corresponding requests:

| Idea in the Relational Model | Common SQL Expression | Meaning Example |
|---|---|---|
| **Selection** | `WHERE` | Retrieve orders with `status = 'PAID'` |
| **Projection** | Column list in `SELECT` | Retrieve only `order_id` and `total_amount` |
| **Join** | `INNER JOIN`, `LEFT JOIN` | Attach customer name to each order |
| **Union, intersection, difference** | `UNION`, `INTERSECT`, `EXCEPT` | Combine or compare result sets |
| **Grouping and aggregation** | `GROUP BY`, `COUNT`, `SUM` | Compute revenue per customer |

SQL extends the pure relational model, notably in its representation of `NULL` values, aggregate operations, and keeping duplicate rows by default. Therefore, not every rule of mathematical relations maps directly to SQL table behavior.

**Written order and logical processing order differ.** A query is typically written as:

```sql
SELECT customer_id, COUNT(*) AS so_don
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id
HAVING COUNT(*) >= 2
ORDER BY so_don DESC;
```

Conceptually, the logical evaluation order can be understood as **FROM/JOIN → WHERE → GROUP BY → HAVING → SELECT → ORDER BY**. `WHERE` filters rows before grouping; `HAVING` filters groups after aggregation. This is an order **for reasoning about results**, not a promise about physical read and execution order: the RDBMS optimizer may choose an equivalent, more efficient execution plan.

### NULL Values Must Be Handled Intentionally

`NULL` represents an unknown or missing value under the current data modeling; it is not equivalent to 0 or an empty string. In SQL, the expression `total_amount = NULL` must not be used to find missing values. Write `IS NULL` or `IS NOT NULL` instead. Comparisons involving `NULL` usually evaluate to logical `UNKNOWN`; `WHERE` keeps only rows where the condition evaluates to `TRUE`.

## 6. What Does an RDBMS Guarantee Beyond Running SELECT?

### Transactions and ACID

An RDBMS typically provides a transaction mechanism with **ACID** properties:

- **Atomicity:** changes within a transaction are committed as a single unit or rolled back if the transaction fails.
- **Consistency:** a successful transaction must preserve the constraints the database is configured to enforce; end-to-end business correctness still requires proper design.
- **Isolation:** concurrent transactions observe and affect each other according to the chosen isolation level, which is not implicitly equivalent to serial execution.
- **Durability:** committed data is protected by the RDBMS's storage and recovery mechanisms.

**Concurrent access** occurs when multiple users read and write data simultaneously. For example, two transactions both reading inventory before deducting can cause incorrect updates without suitable conditions. An RDBMS uses locks, Multi-Version Concurrency Control (*MVCC*), or equivalent techniques depending on the product. To avoid lost updates and anomalies, you must select an isolation level, conditional update operations, locks, or conflict controls suitable for the business logic.

### Indexes and the Query Optimizer

An **index** is an auxiliary data structure that helps the RDBMS locate or sort data more efficiently for certain query patterns. For example:

```sql
CREATE INDEX idx_orders_customer_date
ON orders (customer_id, ordered_at);
```

This index **can** be helpful when querying a customer's orders by date; effectiveness depends on table size, selectivity, data distribution, and the execution plan. Indexes carry storage and write-maintenance costs and are not guaranteed to be chosen for every query. Primary keys and `UNIQUE` constraints are typically backed by unique indexes in common RDBMSs; **do not assume every foreign key automatically gets an index**.

You can inspect query plans using each system's tooling, such as `EXPLAIN` in PostgreSQL. Performance tuning should be grounded in actual queries and data, not merely the number of indexes.

### Permissions, Backup, and Recovery

An RDBMS typically manages accounts, roles, and privileges such as reading, modifying, or creating tables. Administrative operations also include backups, monitoring, connection configuration, recovery, and resource management. SQL provides privilege commands, but overall security still depends on system configuration, access controls, and operations.

## 7. Good Relational Design Makes SQL Easier to Write and Data Less Error-Prone

**Normalization** is the process of organizing data to reduce unnecessary duplication and avoid anomalies during inserts, updates, and deletes. For instance, if the `orders` table stored customer name and email in *every order*, changing an email might require updating many rows; missing a row would leave data inconsistent.

When `customers` and `orders` are separated, customer details live in one place, and orders store only `customer_id` as a reference. SQL `JOIN` lets you recombine them when needed. This is the synergy between **relational data design** and **SQL querying capabilities**.

At an introductory level, it helps to remember the common normal forms:

- **1NF:** each cell holds a single value within the chosen model's scope, without repeating groups of columns serving the same role.
- **2NF:** satisfies 1NF, and non-key attributes do not depend on only part of a composite candidate key.
- **3NF:** satisfies 2NF and eliminates improper transitive dependencies from keys to non-key attributes, per the formal definition of functional dependencies.

Splitting into more tables is not automatically better. Normalization, controlled denormalization, index selection, and reporting structures must weigh read/write demands, consistency requirements, data volume, and operational cost.

## 8. Relationship Between RDBMS, SQL, and Non-Relational Data Systems

| Criterion | Relational DBMS (RDBMS) | Non-Relational DBMS (e.g., document, key–value, graph) |
|---|---|---|
| Common model | Tables and relationships via keys | Documents, key–value pairs, vertices–edges, or other models |
| Querying approach | Usually SQL | May use APIs, specialized query languages, or SQL interfaces |
| Data structure | Schema and constraints enforced by the DBMS | Schema/constraint capabilities vary significantly by product |
| Linking data | Foreign keys and `JOIN` are standard mechanisms | May embed, reference, or use graph traversal |
| Transactions | Usually supports full ACID transactions | Must check transaction capabilities and scope for each specific system |

An RDBMS is often well suited when data has a relatively clear structure, relationships between entities matter, strict constraints are needed, and queries join multiple tables. Non-relational systems may be better suited for other specific data and access requirements, such as flexible documents or graph path queries. **You cannot conclude that non-relational systems always lack transactions, or that RDBMSs are always slower**; each product and workload must be evaluated individually.

Even within the RDBMS family, **SQL has dialects**: PostgreSQL, MySQL, SQL Server, Oracle, and SQLite differ on some data types, functions, ID generation syntax, result limits, upserts, and DDL inside transactions. When migrating between DBMSs, verify compatibility and retest queries, constraints, and applications.

## 9. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "SQL is a database management system." | SQL is a language; the RDBMS is the software that manages and executes operations. |
| "Having a foreign key automatically joins two tables' data." | A foreign key validates references; `JOIN` produces combined results during queries. |
| "Data is returned in the order it was inserted." | There is no ordering guarantee unless `ORDER BY` is specified. |
| "Every SELECT result automatically removes duplicate rows." | SQL generally keeps duplicate rows; use `DISTINCT` when needed. |
| "Indexes always make queries faster." | Indexes have overhead and only help for suitable query patterns. |
| "Using transactions makes race conditions impossible." | Outcomes depend on isolation levels and how concurrent business logic is implemented. |
| "All RDBMSs run the exact same SQL syntax." | SQL has a common standard, but each system has its own dialect and behavioral differences. |

## 10. Self-Check and Application

**Question 1.** Why should `orders.customer_id` be a foreign key while queries still need a `JOIN` to fetch the customer's name?

**Hint:** The FK protects the relationship between the two tables during writes; `JOIN` combines columns to read from both tables.

**Question 2.** Why does the payment summary query use `LEFT JOIN` and place `status = 'PAID'` in the `ON` condition?

**Hint:** To retain customers who have no paid orders yet; putting the condition in `WHERE` could exclude them from the results.

**Question 3.** Write SQL to find customers who have no orders at all.

```sql
SELECT c.customer_id, c.full_name
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
WHERE o.order_id IS NULL;
```

On the sample data, this query returns Chi. Another option is using `NOT EXISTS`.

**Question 4.** If two applications concurrently deduct from the same account balance, why is placing `balance >= 0` in a `CHECK` constraint not necessarily enough to satisfy the full business rule?

**Hint:** You must design the deduction operation, balance check condition, isolation level, or conflict control appropriately to handle two transactions reading the stale balance simultaneously. Constraints protect storage invariants but do not replace the full business workflow on their own.

### Key Takeaway

An RDBMS implements the relational data model and provides mechanisms for **storage, constraints, transactions, concurrency control, and query optimization**. SQL is the language to **define and manipulate** data managed by the RDBMS. Understanding this division of roles helps you design tables and keys more accurately, write `JOIN` and aggregation queries properly, and avoid assuming an SQL statement by itself guarantees system-wide integrity, performance, or safety.
