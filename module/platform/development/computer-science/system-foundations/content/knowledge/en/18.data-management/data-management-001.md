# Why a Database Management System Is Needed Instead of Just Reading and Writing Files

## 1. The problem: being able to store data does not mean being able to manage it

A program can store data in a file using very basic operations: opening a file, reading bytes, writing bytes, and closing the file. For a small application, this approach can be completely appropriate. For example, a program writes configuration to a JSON file or saves a log record to a text file.

Difficulties arise when data grows, multiple users or processes use it concurrently, searching by multiple conditions is required, or the system must ensure that data does not enter an inconsistent state when the program fails. At that point, the application has to solve many problems itself: data formatting, searching, concurrent updates, validity checking, access control, backup, and recovery.

A **Database Management System (DBMS)** provides a software layer to organize, query, update, protect, and recover data. A DBMS still relies on the underlying operating system and storage device mechanisms, but it manages those operations according to consistent rules and can coordinate across multiple applications.

In the **Computer Science System Foundations** course, this topic connects file I/O operations with the operating system, memory, concurrency, persistent storage, and system reliability.

## 2. What must an application do itself if it only uses files?

Suppose a store keeps customer and order information in CSV files. The application must decide on its own:

- Which fields each line contains, their order, data types, and how empty/null values are represented.
- How to find a customer by ID, filter orders by date, or sort by total amount without reading the entire dataset.
- When modifying a record, how to avoid overwriting data just updated by another process.
- If the program stops mid-write, how to detect and repair a partially written file.
- How to keep customer information across multiple files from becoming inconsistent.
- Who is allowed to read or modify data, and how changes are recorded.
- How to back up data and restore it to a usable state after a failure.

It is possible to build these mechanisms yourself. The operating system also provides file locks, access permissions, write operations, and synchronization mechanisms. However, when applications combine these themselves, the development team has to design, test, and maintain their own data management system. Different applications may solve these differently, making it hard to share data and ensure uniform behavior.

### 2.1. Duplicate data causes anomalies

Suppose customer information is copied into both **customers.csv** and **orders.csv**:

| customer_id | customer_name | phone | order_id | total |
|---|---|---|---|---:|
| C01 | An | 0901000001 | O100 | 500000 |
| C01 | An | 0901000001 | O101 | 250000 |
| C02 | Bình | 0902000002 | O102 | 800000 |

If customer An changes their phone number, the application must find and update every copy. If it only updates one file, the data becomes inconsistent. If a customer's last order is deleted and customer information only appears in order rows, the application can accidentally lose the customer's information altogether.

These are forms of **data anomalies**:

- **Update anomaly:** the same piece of information must be modified in multiple places; missing one place creates an inconsistency.
- **Insertion anomaly:** an entity cannot be added without another accompanying entity, or dummy data must be fabricated to satisfy the file structure.
- **Deletion anomaly:** deleting a record can also lose other information that still needs to be kept.

A good data design reduces unnecessary repetition. In a relational database, customer information is typically stored in the **customers** table, while the **orders** table references the customer via a foreign key.

## 3. What is a DBMS and how does it differ from a database?

These two concepts are related but not synonymous:

- **Database:** a collection of data organized according to a model and meaningful for a business domain.
- **Database Management System (DBMS):** software that defines structure, stores, queries, updates, controls access, coordinates concurrent access, and recovers a database.

For example, product and order data form a database; PostgreSQL, MySQL, SQLite, and Microsoft SQL Server are DBMSs. Each system has its own architecture, interfaces, features, and limitations.

A DBMS does not automatically make data correct. It provides tools and mechanisms for applications to describe rules, execute controlled updates, and protect data. Developers still must design a sound model, define appropriate constraints, and handle errors when calling the DBMS.

## 4. Where does a DBMS sit in the system?

An application typically communicates with a DBMS through a library or driver. The application sends a query or operation request; the DBMS parses the request, chooses an execution strategy, coordinates data access, and returns the result.

~~~mermaid
flowchart TD
    APP["Application"]
    DRIVER["Library / Driver"]
    DBMS["Database Management System"]
    PARSER["Query Parsing & Optimization"]
    TX["Transaction & Concurrency Management"]
    STORAGE["Buffer, Page & Index Management"]
    FILES["Data Files · Indexes · Logs"]
    OS["Operating System"]
    DEVICE["SSD / HDD"]

    APP --> DRIVER --> DBMS
    DBMS --> PARSER
    DBMS --> TX
    DBMS --> STORAGE
    PARSER --> STORAGE
    TX --> STORAGE
    STORAGE --> FILES
    FILES --> OS --> DEVICE
~~~

This is a conceptual model. A real DBMS may be split into multiple processes or services, using shared memory, network communication, and multiple storage layers. An embedded DBMS like SQLite can run directly inside the application process, while a client-server DBMS typically runs as a separate service.

A DBMS also uses a buffer (a buffer pool or internal page cache) to keep frequently used data pages in RAM. When needed, the system reads or writes these pages to and from the storage device. A transaction log (or write-ahead log) helps the DBMS recover changes after a failure. Thus, a DBMS continues to build upon the memory tiers and I/O mechanisms studied in system foundations.

## 5. Problems a DBMS solves

### 5.1. Describing structure and data types

A DBMS allows defining tables, columns, data types, relationships, and rules. For example:

~~~sql
CREATE TABLE customers (
    customer_id   INTEGER PRIMARY KEY,
    customer_name VARCHAR(200) NOT NULL,
    phone         VARCHAR(30) UNIQUE
);

CREATE TABLE orders (
    order_id      INTEGER PRIMARY KEY,
    customer_id   INTEGER NOT NULL,
    order_date    DATE NOT NULL,
    total_amount  DECIMAL(12, 2) NOT NULL CHECK (total_amount >= 0),
    FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
);
~~~

In this example:

- **PRIMARY KEY** uniquely identifies each customer or order.
- **NOT NULL** requires the field to have a value.
- **UNIQUE** prevents duplicate phone numbers in the table.
- **CHECK** restricts the total amount to be non-negative.
- **FOREIGN KEY** ensures an order references an existing customer.

These are **integrity constraints**. When constraints are declared in the DBMS, multiple applications can rely on a single shared set of rules. Exact syntax and level of support may vary across DBMSs.

### 5.2. Querying data on demand

With CSV files, an application often has to read line by line, parse fields, filter, and sort on its own. With a relational DBMS, an application can describe the desired result using SQL:

~~~sql
SELECT c.customer_name, o.order_id, o.total_amount
FROM customers AS c
JOIN orders AS o
  ON o.customer_id = c.customer_id
WHERE o.order_date >= DATE '2026-01-01'
  AND o.total_amount >= 500000
ORDER BY o.total_amount DESC;
~~~

SQL is a declarative language: the statement describes what data to retrieve and under what conditions, while the DBMS decides how to execute it. The query optimizer can choose the join order, how to use indexes, and the data reading strategy based on statistics and cost estimates.

This separates **query intent** from **physical access details**. When the storage layout or indexes change, the application usually does not need to rewrite its entire file-reading algorithm.

### 5.3. Accelerating lookups with indexes

If we need to look up a customer by **phone**, the DBMS might have to scan the entire table when no suitable index exists. An index is an auxiliary structure that helps locate records more efficiently:

~~~sql
CREATE INDEX idx_orders_order_date
ON orders(order_date);
~~~

Many relational DBMSs use B-trees (or variants) for ordered indexes; some support hash indexes or other specialized index types. Indexes can speed up filtering, joining, and sorting in appropriate cases.

Indexes also carry costs:

- Consume additional storage space.
- Make insert, update, and delete operations more complex because indexes must be updated.
- May not be helpful if a query returns most of the table or if filter conditions do not match the column order of the index.

Therefore, indexes should not be created for every column. Decisions should be based on actual queries and execution plans.

### 5.4. Data sharing and access control

Multiple applications or users can access the same database. A DBMS supports authentication, roles, and permissions such as reading tables, inserting records, or executing procedures. Least-privilege permissions can be granted to each account.

Access control at the DBMS level is an important protective layer, but it does not replace overall system security. Applications still need to protect credentials, encrypt connections when appropriate, validate inputs, manage secrets, and avoid putting sensitive data into logs unnecessarily.

### 5.5. Coordinating concurrent updates

Suppose inventory has 5 units of a product. Two staff members place orders for 4 units each almost simultaneously. If both applications read the quantity as 5, independently compute 1 remaining, and write the result back, both may believe their order succeeded. The final stored quantity could end up as 1, even though 8 units in total were promised.

A DBMS provides concurrency control mechanisms such as locking, Multi-Version Concurrency Control (MVCC), or other coordination techniques. The exact mechanism depends on the system and the transaction isolation level.

### 5.6. Recovery after failures

A process may crash, a server may lose power, or a storage device may fail mid-update. A DBMS uses logs and recovery mechanisms to determine which changes were completed and which need to be undone or replayed.

With **write-ahead logging (WAL)**, necessary log information is written durably before the corresponding data page is written to its main storage location. After a crash, the DBMS can use the log to recover a consistent state according to its rules. Exact guarantees also depend on write synchronization settings, hardware, and the DBMS.

## 6. Transactions and ACID

A **transaction** is a group of data operations processed by the DBMS as a single logical unit. For example, creating an order might include deducting inventory, inserting an order header, and inserting line items. If only part of it is executed, the data can become inconsistent.

Transactional DBMSs typically describe ACID properties:

- **Atomicity:** a transaction is treated as all-or-nothing; if it fails before committing, its changes can be rolled back.
- **Consistency:** a valid transaction must take the database from one constraint-satisfying state to another constraint-satisfying state. The DBMS enforces declared constraints; the application must still accurately model business rules.
- **Isolation:** concurrent transactions are controlled so results do not violate the chosen isolation level. Different isolation levels may permit different read phenomena.
- **Durability:** once committed successfully according to the DBMS's guarantees, changes persist across failures within the scope the system commits to handle.

Not all DBMSs or configurations provide the same level of guarantees. For example, a system may allow a weaker isolation level to increase throughput; configuring commit acknowledgment before data is durably flushed can also alter guarantees upon power loss. You should check the DBMS documentation and actual configuration.

### 6.1. Order placement transaction example

An inventory deduction operation can be written in SQL as follows:

~~~sql
BEGIN;

UPDATE inventory
SET quantity = quantity - 2
WHERE product_id = 42
  AND quantity >= 2;

-- The application checks the number of updated rows.
-- If not exactly 1 row, execute ROLLBACK and report out of stock.

INSERT INTO orders(order_id, customer_id, order_date)
VALUES (1001, 7, CURRENT_DATE);

INSERT INTO order_items(order_id, product_id, quantity)
VALUES (1001, 42, 2);

COMMIT;
~~~

The application only executes the INSERT statements and COMMIT if the inventory update succeeds on exactly one row. If the product does not exist or the quantity is insufficient, the application rolls back the transaction. The conditional update checks and deducts the quantity in a single operation, reducing the risk of two transactions reading the same stale quantity and overwriting each other's result.

This is a conceptual example; syntax for checking updated row counts, error handling, and lock levels must be adjusted for the specific driver and DBMS. In a real application, code must handle errors at every step and ensure rollback whenever an operation fails.

## 7. Comparing direct file storage and using a DBMS

| Aspect | File read/write only | Using a DBMS |
|---|---|---|
| Data structure | Application defines and parses format itself | Declare schema and data types in the DBMS |
| Search, filter, join | Usually must scan and process manually | Query language and query optimizer provided |
| Concurrent updates | Application coordinates locks and writes itself | Built-in concurrency control mechanisms |
| Data integrity | Checked individually in each application | Centralized keys and constraints can be declared |
| Transactions | Build write/undo workflows manually | DBMS provides transactions per supported level |
| Recovery | Design formats, copies, and recovery procedures manually | Built-in logging and recovery mechanisms |
| Data access control | Usually relies on file permissions and app logic | Accounts, roles, and data-level permissions |
| Operational cost | Low for simple problems | Deployment, configuration, monitoring, and backup costs |

A DBMS consolidates many data management responsibilities into a shared system. In return, the application depends on the DBMS, requires proper schema design, and needs ongoing database operations.

## 8. What types of DBMS exist?

There are many DBMS models, each suited to different data shapes and access patterns:

- **Relational DBMS:** organizes data into tables with rows and columns, typically queried with SQL. Well suited for structured data, clear relationships, and transactional needs.
- **Document database:** stores records as documents, typically JSON or similar structures. Useful when data has a flexible schema or related objects are usually read together.
- **Key-value DBMS:** looks up values by key, typically suited for caches, sessions, or simple low-latency accesses.
- **Wide-column DBMS:** organizes data by column families and distributes it in ways suited to certain high-volume read/write workloads.
- **Graph database:** models nodes and edges, convenient when relationships between entities are the primary focus of queries.

The term NoSQL is commonly used for a group of non-relational models, though systems in this group vary widely in querying, consistency, and transactions. There is no single best DBMS for every application. Selection should be based on data structure, access patterns, transaction requirements, scalability, and operational capability.

## 9. When are files still a reasonable choice?

A DBMS is not necessary for all data. Files are often appropriate when:

- Data is small, simply structured, and managed by only one program or one person.
- Data is mainly read sequentially, such as images, audio, video, config files, or exported reports.
- The application needs an independent interchange format that is easy to copy or process with many tools.
- Complex queries, concurrent updates, or multi-step transactions are not needed.
- The operational cost of running a DBMS outweighs its benefits.

Even applications using a DBMS often store files outside the database, such as large images or documents. The database can store the file path, identifier, size, content type, and access permissions. Some systems may store binary content directly in the DBMS if transactions and unified management are needed; the choice depends on requirements.

An important consideration is the consistency boundary. If files and database records are updated separately, a failure can leave one side succeeded and the other failed. The application must have a procedure to handle this, such as writing temporary files, confirming state, and cleaning up or retrying.

## 10. Costs and limitations of using a DBMS

A DBMS solves many problems but adds a component that must be managed:

- Requires installation, configuration, upgrades, monitoring, and backups.
- Requires designing schemas, indexes, queries, and permission strategies.
- Poor queries or unsuitable indexes can still be slow.
- Locks and long transactions can force other transactions to wait.
- A single database server can become a bottleneck or single point of failure if the architecture lacks redundancy.
- As data grows large, partitioning, replication, distribution, or capacity scaling can make the system more complex.

Using a DBMS does not automatically solve performance or reliability issues. You must measure queries, observe resources, inspect execution plans, test restoring from backups, and evaluate concurrent load. Backups must also be verified via test restores; merely having backup files without proving restorability is not enough to guarantee recovery.

## 11. Principles for working safely with a DBMS

1. **Use parameterized queries:** do not concatenate user input directly into SQL strings. This reduces the risk of SQL injection.
2. **Grant least privilege:** an application's database account should only have the permissions needed for its functionality.
3. **Place constraints where data is managed:** use primary keys, foreign keys, NOT NULL, UNIQUE, and CHECK where appropriate to protect shared integrity.
4. **Keep transactions short:** avoid holding locks for long periods or waiting on user interaction while a transaction remains open.
5. **Handle errors and retry carefully:** lock errors, dropped connections, or concurrency conflicts may require rollback and retry. For operations that might be submitted repeatedly, design idempotency or request identifier keys to avoid creating duplicate transactions.
6. **Monitor and test backups:** set appropriate schedules, protect copies, and practice restoring.
7. **Measure before optimizing:** identify which queries are slow, which data is frequently accessed, and whether indexes are actually being used.

## 12. Connection to system foundations

A DBMS is a clear example of building an abstraction layer on top of lower-level system mechanisms:

- **Operating system:** provides processes, threads, virtual memory, access permissions, filesystems, and I/O interfaces.
- **CPU and memory:** execute DBMS code, hold data pages in RAM, and use hardware caches for speed.
- **Concurrency:** allows multiple threads or requests to operate simultaneously without corrupting data structures.
- **Storage devices:** persist data files, indexes, and logs across restarts.
- **Networking:** enables applications on other machines to send requests to a server DBMS.
- **Virtualization and containers:** help package runtime environments, though persistent data still needs appropriate storage volumes and independent backups.

When an application only reads and writes files, it may control fewer components but has to handle problems itself once data becomes shared and requires high reliability. When using a DBMS, the application delegates part of that responsibility to a specialized data management system while still needing to understand how to design, configure, and operate it.

## 13. Key takeaways

- Files are a way to store bytes; to manage shared data, applications also need structure, querying, synchronization, integrity, security, and recovery.
- A DBMS provides shared interfaces and mechanisms for multiple applications to store, query, and update data.
- Schemas, indexes, constraints, and SQL help manage structure and query data.
- Transactions and concurrency control help coordinate multiple operations and users.
- Logs and recovery mechanisms help protect data against failures within the scope supported by the DBMS.
- A DBMS carries operational costs and is not needed for every file; the choice depends on data requirements and workload.
- A DBMS still relies on the operating system, memory, storage devices, and networking, so understanding system foundations helps design and operate databases better.
