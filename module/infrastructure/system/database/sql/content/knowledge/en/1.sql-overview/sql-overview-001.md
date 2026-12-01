# What Is SQL, What Problems Does It Solve, and Where Is It Used?

When an application only has a few pieces of information, we can write them into a file or a spreadsheet. But imagine an e-commerce website with millions of customers, orders being created continuously, multiple staff members updating statuses at the same time, and the business team needing to view daily revenue. At that point, the application must **store data in an organized way, retrieve the right information, keep data consistent, and allow concurrent use by multiple users**.

**SQL (Structured Query Language)** is the standard language used to work with data in relational database management systems. SQL describes *what data to retrieve or change*; the database management system is responsible for executing that request.

After this lesson, you will understand what SQL is, how SQL relates to relational databases, what practical problems SQL solves, the basic statements, and common scenarios where SQL is used in software systems.

## 1. Distinguishing SQL, a Database, and a Database Management System

Three concepts often go together, yet serve different roles:

| Concept | Role | Examples |
|---|---|---|
| **Database** | An organized collection of data stored for use | Customer, order, and product data of a store |
| **Database Management System (DBMS)** | Software that manages storing, accessing, updating, protecting, and recovering data | PostgreSQL, MySQL, SQLite, Microsoft SQL Server, Oracle Database |
| **SQL** | A language for sending requests to a DBMS: creating structures, reading, inserting, updating, deleting, and controlling data | `SELECT`, `INSERT`, `UPDATE`, `DELETE`, `CREATE TABLE` |

Most of the management systems listed above are **Relational Database Management Systems (RDBMS)**. They organize data primarily as **tables** made up of **columns** and **rows**. Tables can link to one another through keys.

For example: the `khach_hang` table stores customer information; the `don_hang` table stores orders and contains the corresponding customer ID. Instead of repeating a customer's name and email in every order, the application stores the customer ID to link data between the two tables.

Typical interaction flow:

```text
User
   │ interacts with the website/app
   ▼
Application (e.g., Java/Spring Boot)
   │ sends SQL statements via a driver/database connection
   ▼
DBMS (PostgreSQL, MySQL, ...)
   │ checks permissions, plans, and executes
   ▼
Stored data tables
   │ returns results or execution status
   ▼
Application displays information to the user
```

**Key takeaway:** SQL is not a database or a server program. SQL is the language; a DBMS is the software that understands and executes that language. PostgreSQL and MySQL both use SQL, but may differ in extended syntax, data types, and features.

## 2. What Problems Does SQL Solve?

### 2.1. Storing Structured and Related Data

A system needs to know which customer each order belongs to, and which order and product each order line item belongs to. When organized into tables with keys, data is easier to link and govern than storing a large list filled with repeated information.

Simple relationship example:

```text
khach_hang                                don_hang
┌──────────┬───────┐                     ┌────────┬──────────┬───────────┐
│ ma_khach │ ten   │                     │ ma_don │ ma_khach │ tong_tien │
├──────────┼───────┤                     ├────────┼──────────┼───────────┤
│        1 │ An    │───┐                 │    101 │        1 │    120000 │
│        2 │ Bình  │   └───────────────► │    102 │        1 │     80000 │
│        3 │ Chi   │                     │    103 │        2 │    250000 │
└──────────┴───────┘                     │    104 │        3 │     50000 │
                                         └────────┴──────────┴───────────┘
```

`khach_hang.ma_khach` is the **primary key**, uniquely identifying a customer. `don_hang.ma_khach` is the **foreign key**, referencing an existing customer. One customer can have many orders: this is a **one-to-many** relationship.

### 2.2. Finding, Filtering, and Aggregating Data Quickly on Demand

Applications usually do not need to read all data. Users might ask:

- Which orders have been paid?
- What is the total value of customer An's orders?
- How many orders has each customer placed this month?
- Which product has the highest revenue?

SQL provides operations such as **filtering (`WHERE`)**, **sorting (`ORDER BY`)**, **joining tables (`JOIN`)**, and **aggregating (`COUNT`, `SUM`, `AVG`, ...)**. The DBMS chooses how to execute them based on table structure, indexes, statistics, and actual data. Therefore, proper queries and appropriate database design can handle large datasets without the application having to load the entire table into memory to compute results itself.

### 2.3. Ensuring Data Integrity

Meaningful data must follow rules. For example:

- Each customer has a unique identifier: `PRIMARY KEY`.
- Email cannot be duplicated when present: `UNIQUE`.
- Customer name is required: `NOT NULL`.
- Total amount cannot be negative: `CHECK (tong_tien >= 0)`.
- An order must reference a real customer: `FOREIGN KEY`.

These **constraints** are checked by the DBMS when data is written, helping prevent inconsistencies even when multiple applications connect simultaneously. For example, if `ma_khach = 999` does not exist, an insert order statement referencing that ID will be rejected when the foreign key constraint is enforced.

### 2.4. Keeping Multiple Related Operations Consistent

In a money transfer, deducting money from account A without adding it to account B is an invalid state. A **transaction** lets you group multiple operations into a single unit: either all of them are confirmed with `COMMIT`, or uncommitted changes are canceled with `ROLLBACK`.

Relational management systems typically provide **ACID** properties to support transaction correctness:

| Property | Basic Meaning |
|---|---|
| Atomicity | A transaction either completes in full or is rolled back |
| Consistency | A valid transaction preserves data constraints |
| Isolation | Concurrent transactions are controlled to prevent unintended interference |
| Durability | Committed changes are stored persistently according to the DBMS's guarantees |

Isolation levels, locking mechanisms, and failure behavior vary across DBMSs and configurations. Transactions do not automatically fix every bug in business logic; applications still need proper design and error handling.

### 2.5. Serving Multiple Users and Protecting Access Permissions

An e-commerce website, banking application, or ticketing system can have many users reading and writing data at the same time. The DBMS supports connection management, contention handling, transactions, backups, and recovery. SQL also includes permission commands such as `GRANT` and `REVOKE` in DBMSs that support them.

Applications should not allow users to enter arbitrary SQL statements or concatenate input values directly into statements. When receiving values from forms or APIs, use **parameterized queries / prepared statements** to mitigate SQL injection, while granting the DB account only the minimum necessary privileges.

## 3. End-to-End Example: Managing Customers and Orders with SQL

The examples below use common SQL syntax that can run with little or no modification across many RDBMSs. Table and column names omit diacritics for easier use in programming environments. To practice, run the statements in order inside a test database.

### 3.1. Creating Tables and Defining Relationships

```sql
CREATE TABLE khach_hang (
    ma_khach INTEGER PRIMARY KEY,
    ten VARCHAR(100) NOT NULL,
    email VARCHAR(255) UNIQUE
);

CREATE TABLE don_hang (
    ma_don INTEGER PRIMARY KEY,
    ma_khach INTEGER NOT NULL,
    tong_tien DECIMAL(12, 2) NOT NULL CHECK (tong_tien >= 0),
    trang_thai VARCHAR(30) NOT NULL,
    FOREIGN KEY (ma_khach) REFERENCES khach_hang(ma_khach)
);
```

`CREATE TABLE` defines the **schema** (table structure), data types, and constraints. The `tong_tien` column uses `DECIMAL` to represent monetary amounts accurately in base-10 digits, avoiding binary rounding errors of floating-point types. This example focuses on two tables; a real system also needs tables for products, order details, payments, status history, and so on.

### 3.2. Inserting Data

```sql
INSERT INTO khach_hang (ma_khach, ten, email)
VALUES
    (1, 'An',   'an@example.com'),
    (2, 'Bình', 'binh@example.com'),
    (3, 'Chi',  'chi@example.com');

INSERT INTO don_hang (ma_don, ma_khach, tong_tien, trang_thai)
VALUES
    (101, 1, 120000, 'DA_THANH_TOAN'),
    (102, 1,  80000, 'CHO_THANH_TOAN'),
    (103, 2, 250000, 'DA_THANH_TOAN'),
    (104, 3,  50000, 'DA_THANH_TOAN');
```

`INSERT INTO` adds new rows. Each order uses `ma_khach` to indicate the owning customer; there is no need to duplicate the customer's name and email into the orders table.

### 3.3. Reading and Filtering Data

```sql
SELECT ma_don, ma_khach, tong_tien
FROM don_hang
WHERE trang_thai = 'DA_THANH_TOAN'
ORDER BY tong_tien DESC;
```

Expected result with the data above:

| ma_don | ma_khach | tong_tien |
|---:|---:|---:|
| 103 | 2 | 250000.00 |
| 101 | 1 | 120000.00 |
| 104 | 3 | 50000.00 |

- `SELECT` specifies the columns to retrieve; `FROM` specifies the source table.
- `WHERE` retains rows matching the condition; `=` compares values, while `AND`/`OR` combine conditions.
- `ORDER BY ... DESC` sorts from largest to smallest (`ASC` is ascending).

SQL is a **declarative** language: the statement specifies the desired result, while the DBMS decides in what order to read tables, use indexes, and execute operations to return that result.

### 3.4. Combining Two Tables with `JOIN`

```sql
SELECT k.ten, d.ma_don, d.tong_tien
FROM khach_hang AS k
JOIN don_hang AS d ON d.ma_khach = k.ma_khach
WHERE d.trang_thai = 'DA_THANH_TOAN'
ORDER BY d.ma_don;
```

| ten | ma_don | tong_tien |
|---|---:|---:|
| An | 101 | 120000.00 |
| Bình | 103 | 250000.00 |
| Chi | 104 | 50000.00 |

`k` and `d` are **table aliases**. `JOIN ... ON` matches rows with the same customer ID. In this example, `JOIN` defaults to `INNER JOIN`: only matching row pairs are returned. When you need to keep customers who do not have any orders yet, you can learn about `LEFT JOIN` in the lesson on table joins.

### 3.5. Aggregating with `GROUP BY`

```sql
SELECT
    k.ten,
    COUNT(*) AS so_don_da_thanh_toan,
    SUM(d.tong_tien) AS tong_da_chi
FROM khach_hang AS k
JOIN don_hang AS d ON d.ma_khach = k.ma_khach
WHERE d.trang_thai = 'DA_THANH_TOAN'
GROUP BY k.ma_khach, k.ten
ORDER BY tong_da_chi DESC;
```

| ten | so_don_da_thanh_toan | tong_da_chi |
|---|---:|---:|
| Bình | 1 | 250000.00 |
| An | 1 | 120000.00 |
| Chi | 1 | 50000.00 |

`GROUP BY` groups rows by the grouping key; `COUNT(*)` counts the rows in each group, and `SUM` adds up the total amount. The `WHERE` condition is applied **before** grouping, so orders awaiting payment do not contribute to the totals. This output is a form of reporting data without needing to write a loop over every order in the application.

### 3.6. Updating and Deleting Data

Suppose order 102 has just been paid:

```sql
UPDATE don_hang
SET trang_thai = 'DA_THANH_TOAN'
WHERE ma_don = 102;
```

If you need to delete a properly identified test order:

```sql
DELETE FROM don_hang
WHERE ma_don = 102;
```

These two statements illustrate two **independent operations**: after `UPDATE`, check the data before deciding whether to run the `DELETE` example. In production environments, many business workflows retain order history and use a canceled status instead of physical deletion. **Always carefully consider the `WHERE` condition when using `UPDATE`/`DELETE`**: omitting the condition can affect the entire table.

### 3.7. Grouping Changes in a Transaction

Suppose you want to update two orders in the same processing batch and confirm only if both operations succeed:

```sql
BEGIN;

UPDATE don_hang
SET trang_thai = 'DA_THANH_TOAN'
WHERE ma_don = 101;

UPDATE don_hang
SET trang_thai = 'DA_THANH_TOAN'
WHERE ma_don = 102;

COMMIT;
```

If an error occurs **before `COMMIT`**, the application can use `ROLLBACK` to cancel the uncommitted changes. Note: the statement to start a transaction and autocommit behavior may differ depending on the DBMS and tool being used (for example, some systems use `START TRANSACTION`); check the transaction/autocommit mode of your practice environment.

## 4. Common Categories of SQL Statements

| Common Category | Purpose | Representative Statements |
|---|---|---|
| **DDL** — Data Definition Language | Define or modify database object structures | `CREATE`, `ALTER`, `DROP` |
| **DML** — Data Manipulation Language | Insert, update, delete data | `INSERT`, `UPDATE`, `DELETE` |
| **DQL** — Data Query Language | Query data (a common grouping in introductory materials) | `SELECT` |
| **TCL** — Transaction Control Language | Control transactions | `COMMIT`, `ROLLBACK`, `SAVEPOINT` |
| **DCL** — Data Control Language | Manage access permissions | `GRANT`, `REVOKE` |

This is a **classification for learning purposes**; not every reference or DBMS uses the exact same category boundaries. When starting out, `SELECT`, `INSERT`, `UPDATE`, `DELETE`, `CREATE TABLE`, `JOIN`, and `GROUP BY` are the core components to understand first.

## 5. Where Is SQL Used?

| Context | Typical Data Stored | Representative Queries/Operations |
|---|---|---|
| **E-commerce** | Customers, products, inventory, orders | Look up orders by customer, update inventory, calculate revenue statistics |
| **Banking and finance** | Accounts, balances, transactions, payment history | Look up transactions, record changes in consistent transactions |
| **Booking and logistics** | Trips, tickets, seats, schedules | Check availability, reserve seats, track deliveries |
| **Education** | Students, courses, enrollments, grades | List students in a class, calculate average scores |
| **Healthcare and administration** | Records, appointments, invoices | Look up records by granted permissions, generate reports |
| **Data analytics, BI, and data warehouses** | Aggregated data from multiple sources | Monthly total revenue, customer segmentation, dashboards |
| **Desktop/mobile apps and devices** | Local data, caches, catalogs | Read/write data on-device using embedded databases like SQLite |

In backend systems, SQL typically sits **behind an API or service layer**. For example, a user calls the API `GET /orders?status=paid`; a Java program receives the request, checks access permissions, builds a parameterized query, executes it through **JDBC**, a data access library, or an ORM such as **JPA/Hibernate**, and then returns a JSON result. An ORM can generate SQL on the developer's behalf, but understanding SQL is still necessary for designing data models, inspecting queries, optimizing performance, and troubleshooting errors.

SQL is also used directly by data analysts in query tools and analytics platforms. There, the goal may be reading and aggregating large volumes of data; in transactional applications, the goal is usually recording changes accurately for individual business operations. It is the same SQL, yet system design and optimization approaches can differ.

## 6. Is SQL Always the Best Choice?

SQL is especially useful when data has a relatively clear structure, involves relationships across multiple entities, requires combined queries, needs data constraints, and/or relies on critical transactions. However, storage technology choices still depend on real-world requirements.

| Solution | Suitable When | Limitations to Consider |
|---|---|---|
| **Spreadsheets (Excel/Google Sheets)** | Manual entry and analysis of small datasets, simple collaboration | Difficult to control transactions, relationships, and concurrent load of large applications |
| **JSON/CSV files** | Exchanging, importing/exporting, or storing simple configurations and data | Do not natively provide relational queries, indexes, and transaction management like an RDBMS |
| **SQL-based RDBMS** | Business systems with linked tables, diverse queries, and integrity requirements | Requires proper schema design, operations, and tuning |
| **NoSQL databases** | Certain needs for flexible documents, key–value, graphs, or specialized distributed workloads | Query models, transactions, and consistency guarantees vary by product; not all NoSQL systems can be treated identically |

"SQL vs. NoSQL" is not an absolute either-or decision. A product might use an RDBMS for orders, a search engine for full-text search, and a key–value cache for frequently accessed data. Some non-relational systems also support SQL-like query languages; conversely, modern RDBMSs can store and query JSON.

Furthermore, **SQL does not automatically make every query fast**. Queries missing conditions, improper joins, unsuitable indexes, or poor data design can consume excessive resources. Indexes help the DBMS find certain data faster, but they take up storage space and incur overhead on updates. Optimization must be grounded in actual data, query patterns, and execution plans.

## 7. Common Misconceptions When Learning SQL

**"SQL is only used to read data."** Not true. Beyond `SELECT`, SQL also defines tables, writes changes, controls transactions, and manages permissions depending on DBMS features.

**"Knowing SQL means knowing how to administer PostgreSQL/MySQL."** SQL is an important part. DBMS administration also includes configuration, backup, recovery, monitoring, access control, operations, and incident troubleshooting.

**"Every DBMS uses the exact same SQL."** There is a shared core of standard syntax, but data types, pagination syntax (`LIMIT`, `FETCH FIRST`, ...), date/time functions, auto-incrementing keys, and specialized features can differ. When using a specific DBMS, consult that system's documentation.

**"Every SQL table must be independent, unrelated to other tables."** On the contrary, the ability to express relationships via keys and `JOIN` queries is the core strength of the relational model.

**"Empty data is always equal to an empty string or zero."** In SQL, `NULL` represents a missing/unknown or inapplicable value, which differs from `''` and `0`. To check for `NULL`, use `IS NULL` or `IS NOT NULL`, not `= NULL`.

**"A `SELECT` statement always returns results in stored order."** Relational tables do not guarantee row order in results without `ORDER BY`. If the UI requires a stable order, the query must specify an appropriate sort order.

## 8. From Identifying the Problem to Writing a Query

When facing a data requirement, you can reason in the following sequence:

1. **Identify entities**: does the system manage customers, orders, products, or what information?
2. **Identify attributes and relationships**: what columns does each entity need, what is its primary key, and which entities does it link to?
3. **Identify correctness rules**: required values, uniqueness, valid relationships, which operations need a shared transaction?
4. **Express the data question**: which columns to retrieve (`SELECT`), from which tables (`FROM`/`JOIN`), how to filter (`WHERE`), whether aggregation (`GROUP BY`) or sorting (`ORDER BY`) is needed?
5. **Place it in application context**: who is allowed to view/edit, which input values need parameterization, and will the result be displayed or used in business processing?

For example, the question *"Which customers have paid orders over 100,000 VND?"* can be translated into the query:

```sql
SELECT DISTINCT k.ma_khach, k.ten
FROM khach_hang AS k
JOIN don_hang AS d ON d.ma_khach = k.ma_khach
WHERE d.trang_thai = 'DA_THANH_TOAN'
  AND d.tong_tien > 100000
ORDER BY k.ma_khach;
```

With the initial dataset, the result is **An** and **Bình**. `DISTINCT` ensures each customer appears only once even if they have multiple orders meeting the condition. This is the foundational mindset when learning SQL: translating a business question into operations over structured datasets.

## 9. Self-Check Questions

**Question 1.** A database stores customers and orders. Why should an order reference the customer ID instead of copying the full name and email into every order?

Hint: think about duplicate information, updating an email address, and ensuring an order belongs to a valid customer.

**Question 2.** A store wants to display unpaid orders sorted by total amount descending. In `SELECT`, which clauses would you combine?

Hint: `FROM don_hang`, `WHERE trang_thai = 'CHO_THANH_TOAN'`, `ORDER BY tong_tien DESC`.

**Question 3.** An operation consists of deducting inventory and creating a payment record. If the second step fails, what mechanism helps prevent applying only half of the changes?

Guided answer: place the changes that need to be consistent inside a **transaction** and handle `COMMIT`/`ROLLBACK` properly, while also managing errors and concurrent access.

**Question 4.** Java/Spring Boot sends a `SELECT` to PostgreSQL; among the three components *the application, SQL, PostgreSQL*, which component executes the query and manages the data?

Answer: **PostgreSQL** is the DBMS that executes SQL and manages the data. The application sends the request and processes the result; SQL is the language of that request.

## Conclusion

SQL is the core language for **defining, querying, and modifying structured data** in relational databases. SQL helps applications find information, combine multiple tables, build reports, enforce constraints, and coordinate changes through transactions. It appears in backends, business systems, reporting, data analytics, and even embedded databases.

The most important starting point is distinguishing the **SQL language** from **DBMS software**, understanding that data is organized into **tables, rows, columns, and keys**, and practicing expressing real-world questions using `SELECT`, `WHERE`, `JOIN`, and `GROUP BY`. Subsequent lessons can dive deeper into table design, advanced queries, transactions, indexes, and performance tuning.
