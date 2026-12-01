# Databases, Management Systems, Tables, Rows, and Columns

When a retail application needs to store customers, orders, and payment amounts, the data must persist after the application shuts down, be searchable, and remain consistent when used by many people simultaneously. A **database** helps organize that data; a **database management system (DBMS)** provides the mechanisms to store, access, and protect it. In a relational database, data is primarily represented as **tables**, consisting of **rows** and **columns**.

These are the foundational concepts for reading, writing, and understanding SQL statements. This lesson uses a customer and order management system as an example; the SQL statements below illustrate how data structures turn into concrete operations.

## 1. The Big Picture: Where Does Data Live?

Consider a simple processing flow:

```mermaid
flowchart LR
    A["User / Application"] -->|"Sends SQL statements"| B["Database Management System (DBMS)"]
    B -->|"Reads, writes, checks constraints"| C[("Database")]
    C --- D["khach_hang table"]
    C --- E["don_hang table"]
```

| Component | Question It Answers | Primary Role |
| --- | --- | --- |
| **Database** | Where is data organized? | A structured collection of related data managed for long-term persistence. |
| **Database Management System (DBMS)** | What manages and grants access to data? | Software that processes queries, reads/writes, enforces permissions, constraints, transactions, and various administrative functions. |
| **SQL** | How does an application communicate with a relational DB? | A language used to define, query, and modify data as well as certain objects in the DB. |
| **Table** | How is a category of data represented? | A structure made up of columns and rows, typically describing a group of entities or events. |
| **Row** | What is an individual record? | A set of values across the columns, such as one customer's information. |
| **Column** | What attributes does each record have? | A named data field with a data type and optional constraints. |

**Example:** A store uses PostgreSQL to manage its data. PostgreSQL is the **DBMS**; a database named `shop` is a **database**; `khach_hang` is a **table** inside the database; customer An's record is a **row**; `ho_ten` is a **column**. The statement `SELECT ho_ten FROM khach_hang;` is **SQL** used to ask the DBMS to read data.

A single management system can manage multiple databases. Each database can contain many tables and other objects such as indexes, views, or constraints. How databases/schemas are partitioned and what access scope exists between them depend on the specific management system.

## 2. What Is a Database?

A **database** is a collection of data organized according to a defined model to support storage, lookup, updates, and consistency. Data is not just lines of text: structure and relationships between data matter just as much.

For example, a store needs to save:

- **Customers:** customer ID, full name, email, city.
- **Orders:** order ID, ordering customer, order date, total amount.
- **Products:** product ID, name, price, sale status.

If everything were stored in separate plain text files, the program would have to solve many problems itself: two people editing at the same time, filtering data by conditions, preventing duplicate customer IDs, or handling a write operation that fails halfway through. A database together with a DBMS provides the foundation to handle these situations.

### 2.1. Relational Databases

In a **relational database**, data is modeled as relations, commonly presented as tables. Each table has defined columns; rows hold the corresponding values. Tables can relate to one another via keys.

For instance, instead of repeating the customer's full name and email on every order, the orders table stores `khach_hang_id` to link to the corresponding customer. This reduces duplicate data and clearly identifies who an order belongs to.

Beyond the relational model, there are other models such as document, key–value, or graph. **SQL** is commonly used with relational database management systems; the details of this lesson focus on that model.

### 2.2. Data vs. Data Structure

Distinguish between two layers:

- **Structure (schema/definition):** which tables exist, what their column names and data types are, which columns cannot be left empty, and how tables link together.
- **Actual data:** the rows currently stored, such as customer `1 - An` or order `101`.

When a new customer arrives, we normally **insert a row** into the existing table; we do not create a new table. Only when the business needs to store a date of birth that did not exist before do we consider **altering the table structure** to add a column.

In some DBMSs, the word `schema` also refers to a **namespace** containing tables and objects (such as PostgreSQL's `public.khach_hang`). Context tells you whether someone means a structural description in general or a specific DBMS schema.

## 3. What Does a Database Management System (DBMS) Do?

A **DBMS (Database Management System)** is software that acts as an intermediary between the application/user and the managed data. The application sends requests; the DBMS parses and executes them according to established permissions and rules.

Common responsibilities include:

1. **Storage and retrieval:** writing data to persistent storage and reading it back per query.
2. **SQL processing:** parsing statements and choosing an appropriate execution strategy.
3. **Integrity enforcement:** checking constraints such as non-duplicate primary keys or foreign keys pointing to valid records.
4. **Concurrency coordination:** supporting multiple concurrent sessions and controlling the effects of simultaneous operations.
5. **Transaction management:** supporting grouping changes so they succeed together or roll back when needed, according to the system's transaction mechanisms and isolation levels.
6. **Security and operations:** supporting accounts, authorization, logging, and backup/recovery mechanisms depending on the product and configuration.

Popular relational DBMSs include **PostgreSQL, MySQL, MariaDB, Microsoft SQL Server, Oracle Database, and SQLite**. PostgreSQL/MySQL/SQL Server typically run as services capable of handling many connections; SQLite is an embedded database library that usually stores a database in a single file. They can all use SQL, though they do not support identical syntax and features in every detail.

**Important distinction:** A DBMS is the *management software*; a database is the *collection of data and objects managed by that software*. SQL is the *language for requesting operations*, not an interchangeable name for a DBMS or a database.

## 4. Tables, Rows, Columns, and Data Cells

Picture a `khach_hang` table with data:

| khach_hang_id | ho_ten | email | thanh_pho |
| ---: | --- | --- | --- |
| 1 | An | an@example.com | Hà Nội |
| 2 | Bình | binh@example.com | Đà Nẵng |
| 3 | Chi | `NULL` | `NULL` |

Here:

- **The `khach_hang` table** holds customer information.
- **The `khach_hang_id` column** represents the customer ID; **`ho_ten`**, **`email`**, and **`thanh_pho`** represent other attributes.
- **The first row** is a complete record for customer An: ID `1`, email `an@example.com`, city `Hà Nội`.
- **A data cell** is the intersection of a row and a column; customer Bình's `thanh_pho` cell contains the value `Đà Nẵng`.

In relational terminology, a row is also called a **tuple**, and a column is also called an **attribute**. In practical SQL, the terms *row* and *column* are more common.

### 4.1. Columns Define What Values Can Be Stored

Each column typically has:

| Component | Example | Meaning |
| --- | --- | --- |
| **Column name** | `ho_ten` | Identifies the attribute for querying. |
| **Data type** | `VARCHAR(100)` | Intended for character strings up to the declared maximum length. |
| **Nullability** | `NOT NULL` | Disallows `NULL` values in that column. |
| **Constraint** | `UNIQUE` | Disallows duplicate values within the constraint scope per DBMS rules. |
| **Default value** | `DEFAULT ...` | A value the DBMS can fill in when an insert omits the column. |

Commonly used data types:

- `INTEGER` / `INT`: whole numbers, such as customer IDs.
- `VARCHAR(n)`: character strings up to a declared maximum length.
- `DATE`: calendar dates.
- `DECIMAL(p, s)`: decimal numbers with specified precision and scale; more suitable than floating-point numbers when storing monetary values with clear rounding rules.
- `BOOLEAN`: true/false values, with varying support across DBMSs.

Data types help prevent storing values in the wrong format. For example, a date column typed as `DATE` lets the management system handle dates as dates rather than arbitrary strings.

### 4.2. Rows Store Individual Records

A **row** holds values corresponding to the table's columns. In a customer table, each row represents one customer. When a new customer is inserted, the number of rows increases; the number of columns stays the same.

Three points to remember:

- **Row order is not guaranteed.** SQL does not inherently treat a "first row" or "last row" as fixed. When you want a deterministic result order, use `ORDER BY`.
- **A table does not automatically guarantee each row is unique without appropriate constraints.** When a stable identifier is needed, design a primary key.
- **`NULL` is not the same as `0`, an empty string `''`, or the text `'NULL'`.** It indicates an unknown, missing, or inapplicable value depending on the column's meaning.

For example, with customer Chi, `email = NULL` means email information has not been recorded. To find rows with missing values, use `IS NULL`, not the `= NULL` comparison:

```sql
SELECT khach_hang_id, ho_ten
FROM khach_hang
WHERE email IS NULL;
```

The result on the example data is customer `3 - Chi`.

### 4.3. What Should a Table Represent?

Typically, a table represents **one kind of entity or event**: customers, orders, products, or payment attempts. The table name helps readers understand the kind of data; columns describe attributes of that kind; each row is a specific instance.

Do not think "every table is an Excel file": the visual grid may resemble a spreadsheet, but a DBMS enforces data types, constraints, keys, transactions, and multi-table relationships. A table also has no cell-address semantics like `A1`; queries identify data using column names, conditions, and keys.

## 5. Primary Keys and Foreign Keys Link Tables

In a multi-table system, uniquely identifying a record and connecting records to one another are essential.

### 5.1. Primary Key

A **primary key (`PRIMARY KEY`)** is a column or group of columns used to uniquely identify each row in a table. Primary key values cannot be `NULL` and cannot be duplicated.

For `khach_hang`, choose `khach_hang_id` as the primary key:

| khach_hang_id | ho_ten |
| ---: | --- |
| 1 | An |
| 2 | Bình |
| 3 | Chi |

Another customer with `khach_hang_id = 1` cannot be inserted while the primary key constraint is enforced by the DBMS. Full name is unsuitable as a primary key because multiple people can share the same name and names can change.

A primary key can consist of multiple columns (a composite primary key), though for introductory examples a single identifier is simpler to work with.

### 5.2. Foreign Key

A **foreign key (`FOREIGN KEY`)** is a column or group of columns that references a key in another table (or the same table), creating a referential integrity constraint. In the example:

**Table `khach_hang`**

| khach_hang_id (PK) | ho_ten |
| ---: | --- |
| 1 | An |
| 2 | Bình |
| 3 | Chi |

**Table `don_hang`**

| don_hang_id (PK) | khach_hang_id (FK) | ngay_dat | tong_tien |
| ---: | ---: | --- | ---: |
| 101 | 1 | 2026-11-01 | 250000.00 |
| 102 | 1 | 2026-11-03 | 120000.00 |
| 103 | 2 | 2026-11-03 | 300000.00 |

The `don_hang.khach_hang_id` column references `khach_hang.khach_hang_id`:

- Orders `101` and `102` both belong to customer **An**.
- Order `103` belongs to customer **Bình**.
- Customer **Chi** currently has no orders.

This is a **one-to-many** relationship: one customer can have many orders; in this example structure, each order belongs to exactly one customer.

```mermaid
erDiagram
    khach_hang ||--o{ don_hang : "places"
    khach_hang {
        INTEGER khach_hang_id PK
        VARCHAR ho_ten
        VARCHAR email
        VARCHAR thanh_pho
    }
    don_hang {
        INTEGER don_hang_id PK
        INTEGER khach_hang_id FK
        DATE ngay_dat
        DECIMAL tong_tien
    }
```

If you try to insert an order with `khach_hang_id = 999` when no customer `999` exists, a DBMS enforcing the foreign key will reject the operation. A foreign key column **can repeat** across multiple child rows: that is necessary because one customer can place multiple orders.

A foreign key is not `NOT NULL` by default; depending on the design, missing values may be allowed. This example uses `NOT NULL` to require every order to have a customer.

## 6. From Data Model to SQL Statements

We will create the two tables, insert data, and then query it. The examples below use common relational SQL constructs. Each DBMS may have differences in syntax, data types, auto-generated IDs, and how certain constraints are enabled.

### 6.1. Creating Tables: Structure and Constraints

```sql
CREATE TABLE khach_hang (
    khach_hang_id INTEGER PRIMARY KEY,
    ho_ten VARCHAR(100) NOT NULL,
    email VARCHAR(255) UNIQUE,
    thanh_pho VARCHAR(100)
);

CREATE TABLE don_hang (
    don_hang_id INTEGER PRIMARY KEY,
    khach_hang_id INTEGER NOT NULL,
    ngay_dat DATE NOT NULL,
    tong_tien DECIMAL(12, 2) NOT NULL CHECK (tong_tien >= 0),
    FOREIGN KEY (khach_hang_id)
        REFERENCES khach_hang (khach_hang_id)
);
```

Reading the statement from the outside in:

1. `CREATE TABLE khach_hang`: declares a table named `khach_hang`.
2. Each inner line describes a column with its name and data type, such as `ho_ten VARCHAR(100)`.
3. `NOT NULL` requires a value to be provided; `UNIQUE` enforces uniqueness within the appropriate scope.
4. `PRIMARY KEY` establishes the primary key.
5. `CHECK (tong_tien >= 0)` expresses the rule that the total amount cannot be negative.
6. `FOREIGN KEY ... REFERENCES ...` constrains the customer ID in the orders table to reference a valid key in the customers table.

The `CREATE TABLE` command defines the **structure**. After running the command, the table may still contain **no data rows at all**.

### 6.2. Inserting Rows: `INSERT`

```sql
INSERT INTO khach_hang
    (khach_hang_id, ho_ten, email, thanh_pho)
VALUES
    (1, 'An', 'an@example.com', 'Hà Nội'),
    (2, 'Bình', 'binh@example.com', 'Đà Nẵng'),
    (3, 'Chi', NULL, NULL);

INSERT INTO don_hang
    (don_hang_id, khach_hang_id, ngay_dat, tong_tien)
VALUES
    (101, 1, '2026-11-01', 250000.00),
    (102, 1, '2026-11-03', 120000.00),
    (103, 2, '2026-11-03', 300000.00);
```

The column names in the first parentheses are the **columns that will receive data**; each tuple of values in `VALUES` creates **one row**. The order of values must match the listed column order. For example, `101` is the order ID; the `1` next to it is the ID of the customer who placed the order.

Foreign key values must reference existing customers, so in this example we insert customers **first**, and then insert orders. Single quotes enclose string literals and date strings in these illustrative statements; `NULL` is a SQL keyword, without quotes.

### 6.3. Reading Columns and Filtering Rows: `SELECT`

```sql
SELECT khach_hang_id, ho_ten, thanh_pho
FROM khach_hang
WHERE thanh_pho = 'Đà Nẵng'
ORDER BY khach_hang_id;
```

Meaning:

- `SELECT khach_hang_id, ho_ten, thanh_pho`: chooses **which columns to return**.
- `FROM khach_hang`: reads data from the customers **table**.
- `WHERE thanh_pho = 'Đà Nẵng'`: keeps only **rows** matching the condition.
- `ORDER BY khach_hang_id`: sorts results by customer ID.

Result:

| khach_hang_id | ho_ten | thanh_pho |
| ---: | --- | --- |
| 2 | Bình | Đà Nẵng |

A `SELECT` statement can return 0, 1, or many rows depending on the data and filter condition. If you write `SELECT * FROM khach_hang;`, the `*` requests all columns currently selected from that table. In real applications, listing columns explicitly helps keep results predictable and reduces fetching unnecessary data.

### 6.4. Joining Tables: `JOIN`

Because the orders table only stores the customer ID, a **JOIN** is needed to display the customer's full name alongside order information:

```sql
SELECT
    k.ho_ten,
    d.don_hang_id,
    d.tong_tien
FROM khach_hang AS k
JOIN don_hang AS d
    ON d.khach_hang_id = k.khach_hang_id
ORDER BY d.don_hang_id;
```

Result:

| ho_ten | don_hang_id | tong_tien |
| --- | ---: | ---: |
| An | 101 | 250000.00 |
| An | 102 | 120000.00 |
| Bình | 103 | 300000.00 |

`k` and `d` are table aliases, keeping column names concise and clarifying which table each column belongs to. The `ON` condition specifies how rows match via keys. This is an `INNER JOIN` (the `INNER` keyword can be omitted), so customer Chi **does not appear** because she has no matching orders yet. If you want to include customers with no orders, you can learn about `LEFT JOIN` in the advanced queries lesson.

### 6.5. Modifying or Deleting Rows

`UPDATE` modifies values in rows that match the condition:

```sql
UPDATE khach_hang
SET thanh_pho = 'Huế'
WHERE khach_hang_id = 3;
```

This command changes customer Chi's city; it **does not add a column or create a new row**.

`DELETE` removes rows that match the condition:

```sql
DELETE FROM don_hang
WHERE don_hang_id = 103;
```

Deleting reduces the number of rows in `don_hang`, while the table's column definitions remain intact. `UPDATE` and `DELETE` statements can affect multiple rows if the condition matches multiple records; omitting `WHERE` can affect the entire table. Practice data-modification commands on a test database.

### 6.6. Grouping SQL Commands by Purpose

| Group | Example Commands | Job |
| --- | --- | --- |
| **DDL** — Data Definition Language | `CREATE TABLE`, `ALTER TABLE`, `DROP TABLE` | Create and modify definitions of data objects. |
| **DML** — Data Manipulation Language | `INSERT`, `UPDATE`, `DELETE` | Insert, update, and delete data in rows. |
| **Data Querying** — often called DQL | `SELECT` | Read and combine data on demand; some classifications group `SELECT` under DML. |

Beyond these commands, SQL also includes commands for permission management and transactions, depending on the DBMS. Beginners should first grasp the difference between **changing structure** and **changing data**.

## 7. Common Confusions

| Confusion | Accurate Understanding |
| --- | --- |
| "SQL is the database itself." | SQL is the language; a database is where data is organized; a DBMS processes commands and manages the data. |
| "Creating a table means data already exists." | `CREATE TABLE` creates the table definition; `INSERT` adds concrete rows. |
| "Columns and rows are both data fields." | A column defines an attribute; a row is a record holding the corresponding values. |
| "Having the same customer ID across tables is forbidden." | A primary key must be unique within its own table; a foreign key can repeat to represent a one-to-many relationship. |
| "If there is no email, store the string 'NULL'." | `NULL` is SQL's marker for a missing value, distinct from the text string `'NULL'`. |
| "`SELECT` always returns data in insertion order." | Never rely on row ordering unless you use `ORDER BY`. |
| "`WHERE email = NULL` finds empty emails." | Use `WHERE email IS NULL` to test for `NULL` values. |
| "Every order must repeat all customer information." | You can store the foreign key `khach_hang_id` and join tables when needed. |

### How to Think When Designing a New Table

Before writing SQL, ask yourself:

1. **What kind of thing or event does the table store?** For example: customers or orders.
2. **What does a single row represent?** One unique customer, one placed order, or one product line item within an order?
3. **Which attributes need to be stored as columns?** Names, dates, IDs, amounts... and which data types fit?
4. **How do you uniquely identify each row?** Which primary key should you choose?
5. **Which other tables does this table relate to?** Which foreign keys represent those relationships?
6. **Which rules must always hold?** No duplicate IDs, required names not missing, non-negative amounts, valid referenced customer IDs...

Answering these questions clarifies the data structure before writing SQL statements.

## 8. Hands-On Practice with the Customer–Order Example

Run the two `CREATE TABLE` statements and then the two `INSERT` statements from Section 6 in a fresh test database, then try answering:

**Exercise 1.** Retrieve only the ID and full name of customers who have an email.

```sql
SELECT khach_hang_id, ho_ten
FROM khach_hang
WHERE email IS NOT NULL
ORDER BY khach_hang_id;
```

**Expected result:** An and Bình. Chi has no email so she does not satisfy `IS NOT NULL`.

**Exercise 2.** Count the number of records in the `don_hang` table before running the `DELETE` statement in Section 6.5.

```sql
SELECT COUNT(*) AS so_don_hang
FROM don_hang;
```

**Expected result:** `3`. The `COUNT(*)` function counts the number of rows in the result, not the number of columns.

**Exercise 3.** View all orders for customer An (ID `1`), sorted by order ID.

```sql
SELECT don_hang_id, ngay_dat, tong_tien
FROM don_hang
WHERE khach_hang_id = 1
ORDER BY don_hang_id;
```

**Expected result:** Orders `101` and `102`. The filter condition is based on the **foreign key** value, while the displayed data corresponds to the **columns** listed in `SELECT`.

**Exercise 4.** Suppose you try to insert an order with `khach_hang_id = 999`, even though the `khach_hang` table has no ID `999`. Predict the outcome.

**Explanation:** A DBMS enforcing the foreign key constraint will report a referential integrity error. To save the order, you must reference a valid customer (or change the data design per business requirements, rather than dropping the constraint just to make the command pass).

> **Key Takeaways:** A database holds organized data; a DBMS manages the data; SQL is the language for issuing requests. In the relational model, a table has **columns** describing attributes and **rows** holding individual records. Primary keys identify rows, foreign keys link tables, and SQL statements operate on structures or data according to the declared rules.
