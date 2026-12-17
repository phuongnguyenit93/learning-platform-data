# Why Do We Need Databases When We Already Have Files and Spreadsheets?

> **Chapter:** The Big Picture  
> **Scope:** DATABASE_FUNDAMENTALS — fundamentals of database management systems, relational and non-relational models, tables, keys, constraints, SQL, transactions, concurrent access, indexes, and data operation principles.

## 1. The Problem Starts with a Very Familiar Spreadsheet

Suppose a newly opened online store uses a spreadsheet to manage orders. Each row contains order ID, customer name, phone number, product, quantity, price, and payment status. At first, one staff member enters a few orders per day, so this approach is fast, easy to inspect, and requires virtually no setup effort.

After a few months, the store has five people working together: an order taker, a cashier, a packer, a customer service representative, and a report compiler. They begin encountering issues:

- Two people handle the last remaining unit in stock at the same time and both confirm the sale as successful.
- A customer changes their phone number, yet the old information remains on many orders; it is unclear which cells should be updated.
- Order IDs are entered twice, quantity is `-2`, or order status says `paid` even though no money has been collected.
- Revenue reports differ because people filter different rows, or count a multi-item order as multiple orders.
- The file is overwritten, deleted, or accidentally shared with someone who is not authorized to view customer data.

The problem is not simply that **the spreadsheet has too many rows**. The problem is that the data has become the **shared state of a business operation**: multiple people and programs must read, update, and rely on the same accurate dataset. This is when we need to understand databases and database management systems.

### After This Lesson, You Will Be Able To

1. Distinguish files, spreadsheets, databases, and Database Management Systems (DBMS).
2. Explain why shared data gives rise to duplication, integrity, concurrency, and recovery issues.
3. Identify how tables, keys, constraints, queries, transactions, and indexes solve each group of problems.
4. Decide when to keep using files or spreadsheets and when to adopt a DBMS.
5. Outline a roadmap for migrating a workflow from a spreadsheet to a database-backed application.

## 2. Understanding the Four Concepts Accurately

A **file** is a unit of data storage, such as `orders.csv`, `customers.json`, a text file, or a product image. A file answers the question *where data is written and in what format*. With CSV, values are typically represented as rows and columns; with JSON, data can be nested objects.

A **spreadsheet** is a tool for organizing, entering, calculating, and visualizing data by cells, rows, and columns. Excel or Google Sheets suits interactive calculations, quick summaries, lightweight collaboration, and tasks where humans need to view and edit directly. Online spreadsheets can support co-editing, sharing permissions, and version history; however, they do not automatically provide all the business constraints and transaction mechanisms an ordering system requires.

A **database** is a collection of data organized to serve a purpose, with rules governing structure and relationships between data elements. A database can follow a relational model (linked tables) or a non-relational model (e.g., document, key-value, graph). This term refers to the organized dataset, not inherently to a specific piece of software.

A **Database Management System (DBMS)** is software that manages storing, querying, updating, access control, and recovery of a database. PostgreSQL, MySQL, and SQLite are examples in the relational DBMS group. Ultimately, DBMSs still write data down to files or storage devices; their value lies in **the rules and mechanisms provided above that storage layer**.

| Perspective | CSV/JSON File | Spreadsheet | Database via DBMS |
|---|---|---|---|
| Typical interaction | Programmatic file read/write | Humans edit cells and formulas | Applications or users send queries/update commands |
| Data structure | Format-based, usually defined by the application | Rows, columns, cells, formulas; fairly flexible | Schema, data types, and/or data rules depending on the system |
| Data relationships | Self-defined reference IDs | Lookups/formulas, manual links | Relationships, keys, and referential checks where supported |
| Concurrent operations | Must build coordination/locking manually if needed | Co-editing possible, but hard to enforce multi-step business rules | Transactions and concurrency control according to DBMS capabilities |
| Correctness | Mostly the responsibility of the program or human operator | Partial support via data validation/formulas | Can enforce types, keys, constraints, and transactions |
| Querying & reporting | Write processing code | Filters, pivot tables, functions, charts | SQL or dedicated query APIs, with optimization |
| Long-term administration | Depends on backup procedures and application | Depends on tooling and operational habits | Access control, backup, recovery, and monitoring depending on system and config |

**Note:** The comparison table describes typical capabilities, not absolute limits. It is possible to write software that manages CSV files very strictly; it is also possible to misconfigure a DBMS and lose data. Choosing the right tool and operating it properly remains the responsibility of the engineering team.

## 3. First Problem: One Fact Lives in Too Many Places

Consider the data exported as CSV below:

```csv
order_id,customer_email,customer_name,product,qty,unit_price_vnd,status
DH001,lan@example.com,Lan,Chuot,2,150000,PAID
DH001,lan@example.com,Lan,Ban phim,1,450000,PAID
DH002,lan@example.com,Lan,Chuot,1,150000,NEW
```

The first two rows belong to the same order `DH001` because that order has two products. This representation works for reporting, but it also repeats the email, customer name, and order status on every product line. When changing the status of `DH001`, if only the first row is edited, the same order ends up with two different statuses. If Lan changes her display name, some rows might get updated while others do not.

In data design, these are forms of **update anomaly**. Repetition also creates insertion and deletion anomalies: without an order yet, it is hard to store a new customer if everything must live in the orders table; deleting the last order may accidentally wipe out the only record of that customer.

### Separating Data by Entities and Relationships

In the relational model, we typically identify entities such as `customers`, `products`, `orders`, and `order_items`. Each entity holds an appropriate group of facts; tables link via identifiers.

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : places
    ORDERS ||--|{ ORDER_ITEMS : contains
    PRODUCTS ||--o{ ORDER_ITEMS : appears_in
    CUSTOMERS {
        int customer_id PK
        string email UK
        string full_name
    }
    ORDERS {
        int order_id PK
        int customer_id FK
        datetime created_at
        string status
    }
    PRODUCTS {
        int product_id PK
        string product_name
        int stock
    }
    ORDER_ITEMS {
        int order_id PK,FK
        int line_no PK
        int product_id FK
        int quantity
        decimal unit_price_vnd
    }
```

- **Primary key (PK):** uniquely identifies each record, e.g., `orders.order_id`.
- **Foreign key (FK):** references a real record in another table, e.g., `orders.customer_id` points to `customers.customer_id`.
- **Constraint:** specifies valid values, such as unique emails, quantity greater than 0, or customer ID must exist.
- **Normalization:** a set of table design techniques to reduce unnecessary repetition and insertion/update/deletion anomalies. It does not mean eliminating all duplicated data in every situation.

The product price in `products` can be the **current list price**, whereas `order_items.unit_price_vnd` is the **locked-in price at purchase time**. Retaining the price at transaction time is intentional: changing today's list price must not alter the amount of yesterday's order. Good design clearly distinguishes error-prone duplicate data from historical data that must be stored separately.

Here is an example of creating a relational schema in SQL. Exact syntax may vary across DBMSs:

```sql
CREATE TABLE customers (
    customer_id INTEGER PRIMARY KEY,
    email VARCHAR(255) NOT NULL UNIQUE,
    full_name VARCHAR(120) NOT NULL
);

CREATE TABLE products (
    product_id INTEGER PRIMARY KEY,
    product_name VARCHAR(200) NOT NULL,
    stock INTEGER NOT NULL CHECK (stock >= 0)
);

CREATE TABLE orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers(customer_id),
    created_at TIMESTAMP NOT NULL,
    status VARCHAR(20) NOT NULL
        CHECK (status IN ('NEW', 'PAID', 'CANCELED'))
);

CREATE TABLE order_items (
    order_id INTEGER NOT NULL REFERENCES orders(order_id),
    line_no INTEGER NOT NULL,
    product_id INTEGER NOT NULL REFERENCES products(product_id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_vnd DECIMAL(14, 0) NOT NULL CHECK (unit_price_vnd >= 0),
    PRIMARY KEY (order_id, line_no)
);
```

This example shows that a DBMS can reject operations such as creating an order with a non-existent customer ID or adding a line item with a negative quantity. However, not every business rule can be expressed solely via `CHECK` or `FOREIGN KEY`. A rule like *a shipped order cannot revert to new status*, for example, typically still requires checks in application logic or an appropriate business mechanism.

## 4. Second Problem: Multiple People Modifying the Same State

Suppose only **one** unit of a product remains in stock. Staff A and Staff B both open the inventory view while the value is `1`:

| Time | Staff A | Staff B |
|---|---|---|
| 09:00:01 | Reads stock = 1 | Reads stock = 1 |
| 09:00:02 | Confirms sale of 1 unit | Confirms sale of 1 unit |
| 09:00:03 | Writes stock = 0 | Writes stock = 0 |

If both rely on a stale data snapshot and operations are uncoordinated, both orders may be accepted even though only one unit existed. The final value `0` even hides the oversale. This is an example of a **race condition** and can be accompanied by a **lost update**.

DBMSs support **transactions** and concurrency coordination mechanisms. A transaction groups related changes so the system can confirm them to succeed together or abort on error. With many relational DBMSs, learners will encounter the four **ACID** properties:

| Property | Practical meaning |
|---|---|
| **Atomicity** | A group of operations either succeeds together or is rolled back according to transaction semantics. |
| **Consistency** | A valid transaction preserves defined constraints; business rules must still be designed correctly. |
| **Isolation** | Limits concurrent transactions from improperly interfering with each other's results; the isolation level determines which anomalies can still occur. |
| **Durability** | Once a transaction is committed, the DBMS has mechanisms to preserve the result according to its durability guarantees and system configuration. |

In the inventory example, one approach is a **conditional update directly inside the DBMS**, followed by checking the affected row count:

```sql
BEGIN;

UPDATE products
SET stock = stock - 1
WHERE product_id = 12 AND stock >= 1;

-- The application must verify that exactly 1 row was updated.
-- If 0 rows: out of stock or product ID does not exist -> ROLLBACK.
-- If successful: create the order and order items in the same transaction.

COMMIT;
```

When two transactions compete for the same product row, the DBMS coordinates updates using its locking/concurrency mechanism. The `stock >= 1` condition prevents two sales from both successfully deducting from the last unit, **provided that** every code path deducting stock follows that rule, the application checks the update result, and it confirms the order only when the entire transaction succeeds. If writing the order fails, the application must roll back the transaction. Merely wrapping `BEGIN` and `COMMIT` around a flawed workflow does not automatically make it correct.

Beyond inventory management, transactions are critical in fund transfers between accounts, reservations, invoice numbering, and any multi-step operation that must share a unified business outcome. Isolation levels, locks, conflict detection, and transaction retry strategies must be chosen per system.

## 5. Third Problem: Asking Data the Right Question at the Right Time

In a spreadsheet, we can filter paid orders and compute the sum. This is convenient when the scope is small and reporting is exploratory. When multiple applications need the data — storefront, accounting, shipping service, executive reports — each place copying and filtering in its own way easily creates multiple versions of the truth.

A DBMS provides consistent querying mechanisms. With relational databases, **SQL (Structured Query Language)** allows selecting, joining, filtering, grouping, and aggregating data. For instance, to view the value of each paid order:

```sql
SELECT
    o.order_id,
    c.full_name,
    SUM(oi.quantity * oi.unit_price_vnd) AS total_vnd
FROM orders AS o
JOIN customers AS c ON c.customer_id = o.customer_id
JOIN order_items AS oi ON oi.order_id = o.order_id
WHERE o.status = 'PAID'
GROUP BY o.order_id, c.full_name
ORDER BY o.order_id;
```

We do not have to duplicate customer names onto every data row to produce reports; the query uses relationships between tables. The total amount is also computed from the **price at purchase time** in `order_items`, avoiding accidental use of the current list price.

When queries frequently look up a customer's orders over time, we can consider adding an **index**:

```sql
CREATE INDEX idx_orders_customer_time
    ON orders(customer_id, created_at);
```

An index works much like a book's lookup index: it enables the DBMS to locate relevant rows without scanning the entire table for certain query patterns. However, indexes consume disk space and add update overhead on writes. A DBMS may also choose not to use a specific index if the query optimizer estimates another plan is better. Therefore, **measuring actual queries** and inspecting execution plans matters more than indexing every column.

An SQL query returns accurate results only when source data, metric definitions, and query conditions are accurate. For example, revenue must clarify whether canceled orders, refunds, discounts, taxes, and shipping fees are included. The DBMS executes queries, but it does not decide on behalf of the business what *revenue* means.

## 6. Fourth Problem: Data Must Be Safe and Recoverable

With only a shared file, copying or renaming the file can inadvertently break workflows; when someone deletes a row, recovering a trustworthy data source can be difficult. Systems using a DBMS gain tools to design controls:

- **Authorization:** restrict which accounts can read, insert, update, or delete which types of data. For example, warehouse staff need to see item codes and quantities, but do not necessarily need access to customer payment details.
- **Integrity constraints:** block malformed data, non-existent references, or out-of-domain values.
- **Logging and monitoring:** depending on the DBMS and configuration, track errors, query activity, and events for investigation or operations.
- **Backup and recovery:** establish backup policies, test restore capabilities, and, with supported configurations, perform point-in-time recovery.
- **Connection and data protection:** combine authentication, least privilege, encryption in transit/at rest, and application secret management.

**A DBMS does not automatically guarantee security or good backups.** You must configure permissions, choose backup methods, define Recovery Point Objective (RPO) and Recovery Time Objective (RTO), test restores regularly, and monitor failures. Database replicas improve availability in certain architectures, yet they do not replace backups: an accidental deletion can be replicated to the replica.

## 7. Where Does the DBMS Sit in an Application?

```mermaid
flowchart TD
    U[Users and other systems] --> A[Application / API]
    A -->|Reads, writes, transactions| D[DBMS]
    D --> S[(Data on storage devices)]
    D -->|Per backup policy| B[(Backups)]
    A --> R[Reports / CSV exports]
```

The application is responsible for user experience and most business rules: who can place an order, when cancellation is allowed, and which screens each role sees. The DBMS is responsible for maintaining data according to configured constraints, transactions, permissions, and storage mechanisms. Both layers **complement each other**; we should neither push all business logic into a spreadsheet nor expect the DBMS to understand every business rule on its own.

In a real application, clients usually call an API rather than connecting directly to the DBMS with high-privilege accounts. The API authenticates requests, applies business authorization, sends parameterized queries, and handles transactions; the DBMS connection uses an account granted appropriate privileges. That is a common architectural pattern, not the only deployment model.

## 8. When Are Files or Spreadsheets Still a Good Choice?

Not all data belongs in a complex management system. A club hosting a one-off event with 30 registrants and one list coordinator can do the job well with a spreadsheet. Program execution logs or configuration files are usually well suited to files; images, videos, and large documents can reside in object storage while the DBMS stores metadata and reference paths.

| Scenario | Reasonable approach | Reason |
|---|---|---|
| Personal shopping list, one-off report | Spreadsheet | Easy to edit, calculate, share; low operational cost |
| Exporting data to another system or saving analysis outputs | CSV/JSON or suitable file format | Simple, flexible, easy to exchange |
| Personal app with structured data running on a single machine | Embedded DBMS like SQLite may fit | Provides SQL, constraints, and transactions without running a separate DB server |
| Multi-staff sales system where orders and stock update concurrently | Relational DBMS is usually a good choice | Needs relationships, transactions, concurrency control, and reliable reporting |
| Flexible content with frequently changing structure | Consider a document DBMS | Convenient for document-level access; still must evaluate consistency and query needs |
| Very large event store for historical analytics | Data warehouse or dedicated analytics system | Optimized for aggregations, large-scale scans, and reporting |

There is no universal threshold like **"more than 10,000 rows requires a database"**. A table of a few hundred rows involving money, concurrent updates by multiple people, and strict consistency may need a DBMS early. Conversely, an immutable multi-million-row file used for batch analysis can remain a sensible choice.

### Six Questions to Guide the Decision

1. **Is the data a shared source of truth?** Do multiple teams need to read/write the same state, or does one person just build reports?
2. **What is the consequence of bad data?** Losing a personal note differs from overselling inventory or miscalculating balances.
3. **Must multi-step updates succeed together?** For instance, deducting stock while creating an order and recording payment.
4. **Do multiple users or services write concurrently?** Do conflict resolution rules need to be clearly enforced?
5. **Does the data have relationships, rules, and recurring queries?** E.g., customer–order–order line items, unique identifiers, periodic reports.
6. **Is there operational capacity?** Who manages accounts, monitoring, backups, recovery, upgrades, and incident handling?

If many of the early answers are "yes", a DBMS typically brings clear benefits. If the need is merely flexible calculations by a small group, a spreadsheet may still suffice. Decisions should rest on **workload characteristics and risk** before data volume.

## 9. How Do Relational Databases, Non-Relational Databases, and Data Warehouses Differ?

The word "database" is not exclusively synonymous with SQL or relational tables:

- **Relational databases:** represent data via tables, rows, columns, keys, and relationships; well suited when referential constraints, transactions, and multi-entity joins are needed. PostgreSQL, MySQL, and SQLite are examples.
- **Non-relational databases (NoSQL):** encompass multiple models. Document stores hold JSON-like objects; key-value stores look up by key; graph stores represent vertices and edges. Each system has distinct query, transaction, and consistency characteristics. "NoSQL" does not mean schemaless or lacking transactions.
- **Data warehouses:** typically aggregate data from multiple sources for historical analysis and large-scale reporting. Order-processing systems usually optimize for many small updates (OLTP); data warehouses usually optimize for large reads and aggregations (OLAP). They can work together: applications write to the operational database, and data pipelines load validated data into the analytical warehouse.

An organization can use **multiple technologies for different needs**, including files and spreadsheets. For example, orders are transactional data in a relational DBMS, product images live in object storage, access events go to a log collector, analytical data goes to a data warehouse, and managers download reports into spreadsheets to review. The goal is not to eliminate all files; the goal is to place **the right responsibility** in the right tool.

## 10. How to Migrate from a Spreadsheet to a DBMS?

Do not start by "dumping every cell of the spreadsheet into one SQL table" and calling it done. A pragmatic roadmap for the store example:

1. **Define canonical data and rules:** clarify which order IDs are unique, when orders can be edited, valid statuses, and how totals are calculated. Agree on data ownership.
2. **Clean existing data:** identify duplicate IDs, blank cells, wrong prices, and inconsistent dates. Distinguish valid repetition such as multiple product lines in one order from data-entry duplication.
3. **Design the model and constraints:** separate customers, products, orders, and order items; choose primary keys, foreign keys, and key constraints. Keep a single master copy only when it genuinely represents the same fact.
4. **Load and reconcile data:** perform a test import into the DBMS; compare customer counts, order counts, line item counts, total amounts, and exceptions against the source data. Retain an accessible copy of the source for reference.
5. **Have the application work with the DBMS:** use an interface/API to enter, look up, and update data; wrap necessary operations in transactions; test concurrent writes by two users and mid-flight failures.
6. **Establish operations before going live:** configure role-based access, take backups and test restores, monitor errors, and define incident response and ad-hoc export procedures.

With small data and simple requirements, an embedded DBMS can be an appropriate starting point. For multi-user networked applications, a server or managed DBMS with matching operational practices may be warranted. There is no need to pick the largest system on day one.

## 11. Common Misconceptions

**"A database is just a spreadsheet with more rows."** Capacity is one aspect; the deeper difference lies in how relationships, data validation, concurrent access, transactions, and recovery are managed.

**"Putting data into a database automatically makes it accurate."** A DBMS only enforces the rules that have been designed and configured. If an application sends wrong business codes, flawed revenue formulas, or overly broad permissions, results can still be wrong or unsafe.

**"Whenever multiple people need to edit, spreadsheets are completely unusable."** Many online spreadsheets support collaboration very well. What matters is the volume of business rules, the criticality of correctness, and operations that must remain consistent across multiple records.

**"Using transactions eliminates all concurrency bugs."** Transactions are foundational, but you still must choose appropriate isolation levels, design safe updates, handle conflicts, and retry when necessary.

**"Adding indexes makes every query faster."** Indexes help certain query patterns, yet consume storage and add write overhead. Effectiveness also depends on data, filter predicates, and the DBMS query optimizer.

**"A DBMS is always better than files."** Immutable files, config files, exported reports, and multimedia data have distinct traits. Sometimes files are simpler, easier to manage, and more suitable.

## 12. Self-Check with Three Scenarios

**Scenario A.** A teacher collects 25 sign-up forms for a weekend class, edits them alone, and exports an attendance sheet at the end. What do you choose?  
*Hint:* A spreadsheet is a reasonable choice; setting up a DBMS for this goal would likely add unnecessary work.

**Scenario B.** Three staff members take bookings for a bus trip with two seats left; successful payment must map to the exact reserved seat. What do you need?  
*Hint:* A shared data source, unique ticket/order IDs, transactions, and concurrency control to prevent double-booking the same seat; external payment failures or slow callbacks must be handled. A DBMS helps, though workflow design remains essential.

**Scenario C.** A company wants a three-year regional revenue trend combining sales, CRM, and accounting data. Should all reports run directly against the live customer-facing ordering database?  
*Hint:* Consider an analytical system or data warehouse synced from sources with shared metric definitions. Heavy aggregation queries directly on a transactional system can degrade operational performance.

### Takeaways

Files store data; spreadsheets help humans work directly with data; a DBMS lets multiple actors **share and mutate data under rules**. The need for a DBMS becomes clearest when managing relationships, integrity, transactions, concurrent access, recurring queries, and recovery. Even so, a DBMS does not replace designing business rules, cleaning data, or careful system operation. The next lesson can dive deeper into the specific models and components behind these capabilities.
