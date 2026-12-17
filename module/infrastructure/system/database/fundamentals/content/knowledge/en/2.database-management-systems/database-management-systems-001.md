# What Is a DBMS and What Responsibilities Does It Handle?

## Learning Objectives

After this lesson, learners will be able to:

- Explain what a **Database Management System** (**DBMS**) is and distinguish a DBMS from a database, an application, and a storage server.
- Identify the core responsibilities of a DBMS: defining and querying data, protecting integrity, coordinating transactions and concurrent access, storage, recovery, and security.
- Distinguish between **the mechanisms provided by a DBMS** and **how designers, developers, and operators use and configure those mechanisms**.
- Explain how a DBMS participates in a real-world request, such as creating an order without overselling available stock.

## 1. Why Does a System Need a DBMS?

Suppose an online store has thousands of products, millions of orders, and many buyers shopping at the same time. If the application writes data files directly on its own, the engineering team has to handle a long list of questions themselves:

- How do you quickly find a customer's orders by date?
- What happens if two people buy an item that only has one unit left?
- How do you ensure an order does not reference a non-existent customer?
- If power is lost right in the middle of writing an order, how do you detect and recover a valid state?
- What information can customer support staff view, and who is allowed to delete data?

A **DBMS** is software that manages structured or semi-structured data, providing an interface for applications and people to define, access, modify, and administer data. A DBMS handles many common concerns around **correctness, performance, concurrency, durability, and security** so that each application does not have to build every mechanism from scratch.

Within database fundamentals, three concepts need to be separated:

| Concept | Nature | Example |
| --- | --- | --- |
| **Database** | An organized collection of data stored for retrieval and use. | Tables for customers, orders, and products along with the data inside them. |
| **DBMS** | Software that manages a database and executes operations on the data. | PostgreSQL, MySQL, MongoDB, Redis. |
| **Application** | Software that implements business workflows, using a DBMS through an access interface. | E-commerce website, order service, inventory management app. |

A **database server** usually refers to the machine or process running the DBMS, while a **managed database service** is a deployment model in which a provider handles certain operational tasks. These terms are related, but they are not synonymous with DBMS.

A simple architecture:

```mermaid
flowchart LR
    U["User"] --> A["Application / API"]
    A -->|"SQL, query command, or driver"| D["DBMS"]
    D --> S[("Data, indexes, metadata")]
    D --> L[("Transaction / recovery log")]
    O["Administrator / operations tools"] --> D
```

The DBMS sits between data consumers and the storage layer. The application sends logical requests (for example, "fetch orders for customer A"), and the DBMS determines how to execute those requests against physical data. Specific capabilities depend on the DBMS type and deployment configuration.

## 2. Map of Core Responsibilities

| Responsibility Area | What Does the DBMS Do? | Illustrative Scenario |
| --- | --- | --- |
| **Structure and metadata definition** | Stores table/collection definitions, data types, relationships, indexes, and system information. | Knows column `email` belongs to table `khach_hang` and must be unique. |
| **Data access and modification** | Provides APIs/query languages to create, read, update, and delete; processes and returns results. | Finds the most recent orders for a customer. |
| **Efficient query execution** | Chooses query plans, uses indexes, and selects appropriate read/write mechanisms. | Filters millions of orders by customer ID and timestamp. |
| **Data integrity** | Validates declared data types, keys, and constraints. | Rejects an order referencing a non-existent customer. |
| **Transactions** | Groups operations into a unit that succeeds or fails according to system guarantees. | Deducts inventory and writes an order within the same transaction. |
| **Concurrency control** | Coordinates simultaneous read/write sessions according to the chosen isolation level. | Two people place orders at the same time for a low-stock product. |
| **Storage and recovery** | Manages data pages/files, buffer memory, logs, and failure recovery mechanisms. | Restores a consistent state after a process crash. |
| **Security and access control** | Authenticates, authorizes, restricts operations, and supports logging/auditing depending on the system. | A reporting account is granted read-only access. |
| **Connectivity and operability** | Manages connection sessions, exposes status metrics, and provides administrative tools. | Monitors connections and detects slow queries. |
| **Availability and scalability** | Many DBMSs support replication, partitioning, failover, or integrate with corresponding solutions. | Maintains a replica to reduce service downtime. |

The rows in this table describe **capability areas**; this does not mean every DBMS provides all of them to the same degree. For example, the transaction and relational constraint mechanisms of an SQL DBMS can differ substantially from those of a key–value store.

## 3. Data Definition and Structural Protection

In a **Relational Database Management System** (RDBMS), data is typically represented as tables made up of rows and columns. The DBMS stores the **schema** and **metadata** describing column types, keys, constraints, and indexes.

The example below uses PostgreSQL-style syntax:

```sql
CREATE TABLE khach_hang (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email VARCHAR(255) NOT NULL UNIQUE,
    ho_ten VARCHAR(100) NOT NULL
);

CREATE TABLE don_hang (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    khach_hang_id BIGINT NOT NULL REFERENCES khach_hang(id),
    tong_tien NUMERIC(12, 2) NOT NULL CHECK (tong_tien >= 0),
    trang_thai VARCHAR(20) NOT NULL DEFAULT 'moi'
        CHECK (trang_thai IN ('moi', 'da_thanh_toan', 'da_huy')),
    ngay_tao TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

These constraints have specific meanings:

- `PRIMARY KEY` uniquely identifies a row in a table.
- `NOT NULL` disallows missing values in a required column.
- `UNIQUE` prevents duplicate values within the constrained scope, here the email address.
- `REFERENCES` creates a **foreign key** to prevent an order from referencing a non-existent customer.
- `CHECK` enforces domain conditions, such as non-negative order totals and status values restricted to an allowed set.
- `DEFAULT` supplies a default value when an insert statement omits the column.

The DBMS checks declared constraints whenever data changes. However, **the DBMS does not automatically infer all business rules**: a condition like "refunds only within 30 days", for instance, must be designed and enforced using appropriate mechanisms in the application and/or database.

Schemas also lay the groundwork for later chapters covering keys, data dependencies, normalization, and organizing tables to reduce duplication. **Choosing the right data model and defining the right constraints** remains the designer's responsibility; the DBMS protects what has been configured.

## 4. Querying and Processing Data

A DBMS provides a query language or API to perform operations commonly known as **CRUD**: Create, Read, Update, Delete. For RDBMSs, SQL is the standard interface; for non-relational systems, operations may use document queries, key–value commands, or graph query languages.

For example, viewing a customer's orders:

```sql
SELECT kh.email, dh.id, dh.tong_tien, dh.ngay_tao
FROM don_hang AS dh
JOIN khach_hang AS kh ON kh.id = dh.khach_hang_id
WHERE kh.email = 'lan@example.com'
ORDER BY dh.ngay_tao DESC;
```

Conceptually, the DBMS must parse the statement, verify table/column names and access permissions, select an **execution plan**, read the data, and return the result set. The **query optimizer** in many RDBMSs compares alternatives such as table scans, index usage, or join strategies based on statistics and estimated costs.

If queries filtering by customer and creation date occur frequently, we can create an index:

```sql
CREATE INDEX idx_don_hang_khach_ngay
    ON don_hang (khach_hang_id, ngay_tao);
```

An index is a structure that helps retrieve data matching certain conditions faster in many cases. In return, an index consumes additional storage and adds overhead when inserting, updating, or deleting data. **Having an index does not guarantee the DBMS will always use it or that every query will be fast**; you must evaluate actual queries, selectivity, execution plans, and measured metrics.

## 5. Transactions, ACID, and Concurrent Access

A **transaction** is a group of operations processed by the DBMS under specific guarantees. For RDBMSs that support ACID transactions, the four properties are typically described as follows:

| Property | Meaning | Example |
| --- | --- | --- |
| **Atomicity** | Changes in a transaction are accepted as a single unit; when a transaction fails, uncommitted changes are rolled back. | Never persisting only half of an order creation and inventory deduction. |
| **Consistency** | A valid transaction moves the database from one state satisfying configured constraints to another state that continues to satisfy them. | Never breaking declared foreign keys or `CHECK` constraints. |
| **Isolation** | Concurrent transactions observe and affect each other according to the configured **isolation level**. | Defines which updates from another transaction a transaction can see. |
| **Durability** | Once the DBMS confirms a successful `COMMIT`, changes remain persistent according to the system's storage guarantees and configuration. | A committed order remains intact after a process restart. |

**Example: preventing overselling inventory.** Suppose table `san_pham` has a non-negative integer column `ton_kho`. When a customer buys one product, the application can use a conditional update:

```sql
BEGIN;

UPDATE san_pham
SET ton_kho = ton_kho - 1
WHERE id = 101 AND ton_kho >= 1
RETURNING ton_kho;

-- Application checks the number of updated rows:
-- 0 rows: ROLLBACK and report out of stock.
-- 1 row: proceed to INSERT order/order items, then COMMIT.
```

A conditional update ensures **checking and deducting inventory happen in the same write operation**, avoiding the common bug of "reading that stock is available, then deducting later" across two independent statements. For **the entire workflow** to be correct, the application still must check the affected row count, write all related tables, and decide whether to `COMMIT` or `ROLLBACK`. In practice, you also need to account for error handling, transaction retries, and preventing duplicate orders when requests are retried.

When multiple connections access the same data, the DBMS uses mechanisms such as **locking**, **Multi-Version Concurrency Control** (MVCC), or other concurrency techniques. Common isolation levels include Read Committed, Repeatable Read, and Serializable, though exact semantics vary by product. **ACID does not mean all concurrent sessions always behave as if executed serially**: the default isolation level may permit certain anomalies, so you must choose the level that matches business requirements.

## 6. Storage, Logging, and Recovery

A DBMS organizes data in memory and on storage devices: laying out data files/pages, managing buffers/caches, maintaining indexes, updating metadata, and recording information needed for recovery. Developers typically work with logical rows, documents, or keys rather than deciding the physical location of every record.

Many RDBMSs use a **write-ahead log (WAL)** or an equivalent log: recording necessary change details into the log according to strict rules before the corresponding data pages are fully written out. When a failure occurs, the DBMS can use the log and its recovery mechanisms to restore a consistent state according to committed transactions.

Three activities must be clearly distinguished:

| Mechanism | Primary Purpose | Does Not Replace |
| --- | --- | --- |
| **Crash recovery** | Brings the database back to a consistent state after a process or machine failure. | Backups when data is accidentally deleted or severely corrupted. |
| **Backup and restore** | Creates recoverable copies at a point in time or across a time window; can combine with logs for point-in-time recovery. | High-availability architecture and instant handling of all outages. |
| **Replication** | Maintains copies of data in one or more locations for availability, read scaling, or other goals. | Independent backups; accidental errors or deletions can be replicated to replicas. |

The DBMS **provides the capabilities and tools**, but operators must decide the backup schedule, storage locations, access permissions, retention periods, and recovery testing. Two common metrics are **RPO** (maximum acceptable data loss measured in time) and **RTO** (target time to restore service). Configuring logging, backups, and replication must be grounded in these targets.

## 7. Security, Connectivity, and Operational Administration

The DBMS is a critical control point because many applications and users may share access to the same data store. Common capabilities include:

- **Authentication**: verifying the connecting account or identity.
- **Authorization**: granting permissions to read, write, alter structure, or administer at supported scopes (database, table, column, row, etc.).
- **Data protection**: supporting encrypted connections, integration with storage encryption, or related mechanisms; deployment scope depends on the DBMS and infrastructure.
- **Logging and auditing**: providing activity, query, or event logs, or integrating with monitoring systems when configured.
- **Connection and session management**: allowing multiple clients to connect via protocols/drivers while enforcing connection and resource limits.
- **Maintenance and diagnostic tools**: supporting statistics, execution plan inspection, tracking slow queries, locks, resource usage, and storage health.

Example of least-privilege permissions in PostgreSQL (assuming the `bao_cao` account was created beforehand):

```sql
GRANT CONNECT ON DATABASE cua_hang TO bao_cao;
GRANT USAGE ON SCHEMA public TO bao_cao;
GRANT SELECT ON TABLE khach_hang, don_hang TO bao_cao;
```

These commands only illustrate **granting certain read permissions** and do not by themselves prove an account is strictly read-only: pre-existing privileges, inherited roles, permissions on other objects, and security policies must all be reviewed. Applications must also handle connection secrets securely, prevent SQL injection using parameterized queries, and enforce end-user business permissions. A DBMS cannot inherently know which employee is allowed to view which customer's orders if that rule has not been designed.

In operations, a DBMS can support replication, failover, and partitioning, but **actual availability belongs to the entire architecture**: networking, storage, applications, failover procedures, and testing all affect the outcome.

## 8. Do Relational and Non-Relational DBMSs Play the Same Role?

The shared goal is to **manage data reliably and provide appropriate access methods**, but models and guarantees can differ:

| DBMS Category | Typical Model | Key Considerations |
| --- | --- | --- |
| **Relational (RDBMS)** | Tables, rows, columns, keys, relationships; typically uses SQL. | Strong at JOINs, relational constraints, and multi-table transactions; e.g., PostgreSQL, MySQL. |
| **Document** | JSON/BSON documents or similar structures. | More flexible schemas, often suited for document-shaped data; transactions and schema validation depend on product/configuration, e.g., MongoDB. |
| **Key–value** | Keys mapped to values. | Very direct key-based access; query capabilities, durability, and transactions vary by system, e.g., Redis. |
| **Graph** | Vertices, edges, and attributes/relationships. | Optimized for representing and querying multi-hop connected relationships; e.g., Neo4j. |

You should not assume that **non-relational systems have no transactions**, or that **relational systems are always slow**: characteristics must be verified on the specific product, version, configuration, and real workload. Choose a DBMS based on data structure, query patterns, consistency requirements, scale, availability, and the team's operational capability.

## 9. Responsibility Boundaries: DBMS, Application, and Operators

A common misconception is treating the DBMS as a system that "automatically solves every data-related problem." In reality, responsibilities are divided:

| Scenario | What the DBMS Supports/Guarantees | Remaining Work |
| --- | --- | --- |
| Preventing orders from referencing non-existent customers | Enforces `FOREIGN KEY` when defined. | Designers model the relationship and specify how customer deletion is handled. |
| Preventing overselling out-of-stock products | Transactions, conditional writes, locks, and constraints. | The application implements the order flow, out-of-stock handling, and retry/idempotency. |
| Querying order lists quickly | Indexes, optimizer, buffer cache, and analysis tools. | Engineering teams design queries, choose indexes, and measure performance. |
| Preserving data after a crash | Logs, recovery mechanisms, and configured durability guarantees. | Operations teams organize backups, monitoring, restore drills, and disaster recovery plans. |
| Allowing only authorized users to view data | Accounts, roles, GRANT/REVOKE, and configured security features. | The application authenticates end users, maps business permissions, and protects connection credentials. |

### Combined Scenario: Two Customers Buying the Last Item

1. Two order requests arrive at the **order service**, which checks accounts, purchase rules, and input data.
2. Each request opens a **transaction** against the DBMS; the application issues a conditional inventory update.
3. The DBMS coordinates the two concurrent writes using its concurrency mechanism, ensuring updates cannot bypass the condition and applicable constraints.
4. The request whose update succeeds creates order records with valid foreign keys and executes `COMMIT`. The request that updates zero rows executes `ROLLBACK` and returns an out-of-stock response.
5. The DBMS manages durable data after commit according to configuration; monitoring and backup systems organized by operations help meet recovery targets.

The key takeaway is that **DBMS mechanisms combined with how the application uses those mechanisms** produce correct business behavior. Merely creating a product table with a stock column is not enough to prevent overselling.

## 10. Misconceptions to Avoid

- **"A DBMS is just a place to store files."** Beyond storage, a DBMS handles queries, constraints, transactions, concurrency, and security.
- **"Once you use a DBMS, data is automatically accurate."** A DBMS only enforces designed rules and the guarantees the product provides; business-incorrect data can still satisfy every `CHECK` constraint.
- **"Using transactions eliminates all concurrency bugs."** Operations must still be designed properly, with an appropriate isolation level and conflict/retry handling when needed.
- **"Having a replica means you already have a backup."** A replica can receive unintended changes as well; independent backups and restore testing are required.
- **"Adding more indexes always makes the application faster."** Indexes consume storage, add write overhead, and may not be selected by the optimizer.

## Summary

A DBMS is the central software component in a data architecture, enabling applications to **define, store, query, and modify data under controllable guarantees**. For database fundamentals, the core pillars to remember are **data models and constraints; queries and indexes; transactions and concurrency control; logging and recovery; security and operations**.

Upcoming topics on table design, keys, normalization, SQL, ACID, isolation levels, indexes, and choosing between relational and non-relational systems all build on these responsibilities. When evaluating any DBMS, ask: **what guarantees does the system provide, what needs to be configured, and what work must the application handle to meet business requirements?**
