# Core Components: Query Processing, Storage Management, and Transaction Management

In a **Database Management System (DBMS)**, the SQL command an application sends is only the starting point. The system must also understand the request, locate data in memory or on disk, coordinate multiple concurrent users, and ensure results remain correct if an operation fails. The three tightly coordinated component groups that carry out this work are the **query processor**, the **storage manager**, and the **transaction manager**.

This lesson belongs to the **Database Management Systems** chapter of the **DATABASE_FUNDAMENTALS** module. It provides the foundational knowledge needed to continue studying tables, keys, integrity constraints, normalization, SQL, indexes, transactions, concurrent access, as well as selecting and operating relational or non-relational databases.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish the responsibilities of the three core component groups in a DBMS and explain how they interact.
2. Describe the path of a query from SQL parsing and planning to execution.
3. Explain why a DBMS needs data pages, buffers, indexes, and a write-ahead log (WAL).
4. Relate transactions to ACID properties, locks, MVCC, isolation levels, and crash recovery.
5. Use an SQL example and an execution plan to identify issues related to queries, I/O, and concurrent access contention.

## 2. The Big Picture of a DBMS

An application may invoke an SQL statement through a driver, data-access library, or ORM. The DBMS receives the request, verifies permissions and data structures, executes the appropriate operation, and returns the result. Internally, three component groups share information and resources:

| Component | Question to Answer | Typical Responsibilities |
|---|---|---|
| **Query processing** | *What needs to be done and how should it be executed?* | Parsing queries, validating table/column names, optimizing plans, executing filtering, joins, sorting, and aggregation. |
| **Storage management** | *Where is the data and how is it accessed?* | Managing files/pages, records, index structures, buffers, and reading/writing physical data. |
| **Transaction management** | *How do multiple operations stay correct under concurrency or failures?* | Coordinating transaction start/completion/abort, isolation levels, locks or record versions, logging, and recovery support. |

~~~mermaid
flowchart TB
    A["Application / SQL client"] --> B["Query processing<br/>Parse → optimize → execute"]
    B <--> C["Storage management<br/>Records, indexes, buffer"]
    C <--> D[("RAM / SSD / disk")]
    E["Transaction management<br/>Transactions, concurrency, recovery"] -. "coordinates access" .-> B
    E -. "coordinates writes / log" .-> C
    F["Catalog, statistics, authorization"] -. "provides metadata" .-> B
~~~

*Conceptual diagram:* the system catalog, user management, memory management, and background processes are also essential; they support multiple components rather than belonging exclusively to one group. Actual process architectures vary across DBMS products.

For example, with a `SELECT` statement, the query processor decides whether to scan the table or use an index; the storage manager fetches the required data pages; the transaction manager determines which record versions the query is allowed to see under the isolation level. With an `UPDATE` statement, the system must also coordinate data modifications, control conflicts, and protect recoverability.

## 3. Query Processor: From SQL to Results

### 3.1. Processing Steps

An SQL statement typically goes through the following steps:

1. **Parsing:** converts the SQL string into a structured representation; reports an error if the syntax is invalid.
2. **Name resolution and semantic checking (binding/validation):** resolves tables, columns, data types, functions, and access permissions—for instance, detecting a non-existent column.
3. **Rewriting and logical plan generation:** expresses the request using relational operators such as selection (filtering), projection, join, grouping, and aggregation. The system may simplify expressions or push filter predicates closer to data sources.
4. **Optimization:** evaluates execution alternatives, estimating intermediate row counts and costs based on statistics, available indexes, read/write capabilities, and query characteristics.
5. **Execution:** runs the operators of the **physical plan** to read records, filter, join, compute, and return data to the application.

A **logical plan** describes what operations to perform; a **physical plan** specifies how to perform them, such as sequential scan vs. index scan, or nested loop join vs. hash join. Two SQL queries can have the same logical meaning yet differ in speed if their execution plans differ.

### 3.2. Example: Sales Reporting Query

The examples below use **PostgreSQL** syntax for illustration; data types, operators, and optimization behavior may differ in MySQL, SQL Server, or another DBMS.

~~~sql
CREATE TABLE products (
    product_id BIGINT PRIMARY KEY,
    name       TEXT NOT NULL,
    price      NUMERIC(12, 2) NOT NULL CHECK (price >= 0),
    stock      INTEGER NOT NULL CHECK (stock >= 0)
);

CREATE TABLE orders (
    order_id   BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    product_id BIGINT NOT NULL REFERENCES products(product_id),
    qty        INTEGER NOT NULL CHECK (qty > 0),
    unit_price NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_orders_time_product
    ON orders (created_at, product_id);
~~~

These two tables model a one-to-many relationship: one product can appear in many orders. The **primary key** ensures unique identification, the **foreign key** protects references, and **CHECK** restricts invalid values. These constraints support data consistency but do not replace business rules in the application.

Suppose we need to summarize the quantity sold for each product over a time range:

~~~sql
SELECT p.product_id, p.name, SUM(o.qty) AS sold_qty
FROM orders AS o
JOIN products AS p ON p.product_id = o.product_id
WHERE o.created_at >= TIMESTAMPTZ '2026-01-01 00:00:00+07'
GROUP BY p.product_id, p.name
ORDER BY sold_qty DESC
LIMIT 10;
~~~

Logically, the DBMS must filter orders by time, join with products, group by product, sum quantities, sort, and take the top 10 rows. Physically, the optimizer might choose to scan `orders` using index `idx_orders_time_product` or perform a full table scan; the decision depends on data volume, filter selectivity, and cost estimates.

You can inspect PostgreSQL's plan using:

~~~sql
EXPLAIN
SELECT p.product_id, p.name, SUM(o.qty) AS sold_qty
FROM orders AS o
JOIN products AS p ON p.product_id = o.product_id
WHERE o.created_at >= TIMESTAMPTZ '2026-01-01 00:00:00+07'
GROUP BY p.product_id, p.name
ORDER BY sold_qty DESC
LIMIT 10;
~~~

Operator names such as `Seq Scan`, `Index Scan`, `Hash Join`, `HashAggregate`, or `Sort` describe the chosen execution strategy. `EXPLAIN (ANALYZE, BUFFERS)` actually executes the statement and adds actual execution times, actual row counts, and buffer usage; when analyzing a data-modifying statement, be cautious because it **can write data**.

> **Note:** Indexes do not automatically make every query faster. For small tables or conditions matching most records, a sequential scan can be cheaper. Indexes also occupy disk space and add work during `INSERT`, `UPDATE`, or `DELETE`.

### 3.3. Statistics and Plan Quality

The optimizer typically relies on **statistics** (row counts, value distributions, selectivity) to estimate how many rows flow through each operator. Underestimating or overestimating can lead to inefficient join algorithms or scan types. When troubleshooting a slow query, compare *estimated* vs. *actual* row counts while also examining I/O volume, filter predicates, and indexes; do not look only at the timing of a single run.

## 4. Storage Manager: From Logical Records to Physical Pages

In SQL, developers work with tables and rows. However, a DBMS typically organizes data into **pages (blocks)** on storage devices, manages record placement inside pages, and provides efficient ways to locate data.

### 4.1. Common Subcomponents

| Subcomponent | Function | Practical Impact |
|---|---|---|
| **File/page manager** | Organizes files, data pages, free space, and record locations. | Determines how physical data blocks are read and written. |
| **Record/access methods** | Provides methods to iterate records, scan tables, and access by key. | Translates requests from the executor into data operations. |
| **Index manager** | Maintains lookup structures such as B-trees; some systems use hash or LSM-trees. | Reduces the amount of data read for suitable queries. |
| **Buffer manager** | Keeps frequently used pages in RAM and decides which pages to load or flush to disk. | Reduces I/O, though modified (*dirty*) pages must be managed. |
| **Durable storage layer** | Writes data files, index files, and coordinates with recovery logs. | Preserves data across restarts under the DBMS's configured guarantees. |

Not all DBMSs store data the same way. PostgreSQL generally stores table rows in a heap and keeps indexes in separate structures; MySQL's InnoDB organizes data by a clustered index; columnar databases prioritize reading only needed columns for analytics; key–value engines may use LSM-trees. Despite structural differences, all must solve layout, access, and persistence.

### 4.2. Buffers and I/O

When an operator needs to read a record:

1. The storage manager identifies the page containing the data (via an index or scan position).
2. The **buffer manager** looks for the page in RAM; on a miss (*cache miss*), the page is read from storage.
3. The executor receives the relevant records. If a record is modified, the buffered page may become **dirty**.
4. The DBMS writes dirty pages out to disk later depending on system policy; this does not necessarily happen the instant `UPDATE` or `COMMIT` is called.

Notably, a **logical read** (referencing a data page) is not the same as a **physical read** from disk: a page already in the buffer can be served without extra disk reads. Consequently, buffer size, query selectivity, and index layout all affect performance.

### 4.3. Write-Ahead Logging (WAL) and Checkpoints

Many transactional DBMSs use a **write-ahead log (WAL)**: a description of changes is written to the log before the associated data pages are durably flushed to the main data files. This rule enables the DBMS to recover committed updates even if data pages had not yet been written to the main files when a crash occurred.

A **checkpoint** establishes a convenient recovery point, such as flushing or syncing relevant pages and recording necessary state. A checkpoint does not mean all logs are immediately deleted; log retention or reuse depends on each system's recovery and replication mechanisms.

WAL tightly links **storage** and **transactions**: the storage manager handles data pages, while the transaction/recovery manager coordinates commit state, logs, and recovery procedures. The actual level of durability also depends on synchronous write settings and the reliability of the storage layer.

## 5. Transaction Manager: Correctness Under Concurrent Operations

A **transaction** is a logical unit of work that an application wants processed consistently. For instance, when placing an order, the system must decrease stock **and** record the order; it must never perform only half the workflow and consider it successful.

### 5.1. The Four ACID Properties

| Property | Meaning | Ordering Example |
|---|---|---|
| **Atomicity** | Transaction changes are completed as a single unit or aborted on failure. | If the order cannot be recorded, the stock deduction in the same transaction is not persisted. |
| **Consistency** | A successful transaction must preserve the constraints and rules expressed in the system. | `CHECK (stock >= 0)` and foreign keys are not violated. |
| **Isolation** | Concurrent transactions cannot observe or affect each other beyond the selected isolation level. | Two customers buying the last item must be handled under concurrency control rules. |
| **Durability** | Once the DBMS confirms a successful commit, changes are protected against crashes within system guarantees. | A confirmed order is still recovered after a server crash. |

**Consistency requires both schema design and business logic.** A DBMS can verify keys, constraints, and integrity declared by the designer, but it cannot automatically know business rules that have not been modeled.

### 5.2. Concurrency-Safe Purchase Transaction Example

The following PostgreSQL code deducts two units of stock and creates an order only if the stock deduction actually succeeds:

~~~sql
BEGIN;

WITH reserved AS (
    UPDATE products
    SET stock = stock - 2
    WHERE product_id = 101
      AND stock >= 2
    RETURNING product_id, price
)
INSERT INTO orders (product_id, qty, unit_price)
SELECT product_id, 2, price
FROM reserved
RETURNING order_id;

COMMIT;
~~~

Assume product `101` already exists. If `INSERT ... RETURNING` returns an `order_id`, both stock deduction and order creation succeeded before `COMMIT` confirms the transaction. If no row is returned, either the product does not exist **or** stock is insufficient; in that case no new order is created and no stock is deducted. The application should check the returned row count, report success only after commit succeeds, and issue `ROLLBACK` when aborting or handling errors in the transaction.

Two design points prevent overselling:

- The `stock >= 2` condition is inside **the same UPDATE statement** as the deduction, rather than reading stock first and performing an unconditional update in a separate step.
- In PostgreSQL, two transactions updating the same row are coordinated via row locks; under `READ COMMITTED`, when a waiting transaction resumes, the `WHERE` condition is re-evaluated against the appropriate row version.

If multiple products must be updated in one order, the application must confirm **all** operations are valid before committing; a failure in one step must trigger a full rollback. Locking rows in a consistent order can help reduce the risk of deadlocks.

### 5.3. Concurrency Control

A DBMS typically combines one or more techniques:

- **Locking:** prevents conflicting operations from accessing the same resource unsafely. Locks may apply at row, page, table, or other granularities depending on the DBMS.
- **MVCC (Multi-Version Concurrency Control):** maintains multiple versions of a record so read queries can observe a consistent snapshot without blocking on every write. Old versions must be cleaned up by the DBMS's reclamation mechanism.
- **Deadlock detection/resolution:** when transactions wait on each other in a cycle, the DBMS may abort one transaction so others can proceed; applications should be prepared to handle retries.
- **Isolation level:** specifies which concurrency effects a transaction may observe, influencing both correctness and concurrency.

Commonly discussed anomalies include *dirty read* (reading uncommitted data), *non-repeatable read* (re-reading a row yields a different result after another transaction commits), *phantom read* (re-running a conditional query returns a changed set of rows), and *serialization anomaly* (the outcome is not equivalent to any valid serial execution order).

| SQL Isolation Level | Core Idea | Key Caveat |
|---|---|---|
| **READ UNCOMMITTED** | Allows the lowest isolation level under the SQL standard. | May permit dirty reads; not every DBMS implements this exact behavior. |
| **READ COMMITTED** | Queries do not read uncommitted data. | Two reads within the same transaction can still see different results. |
| **REPEATABLE READ** | Keeps read results more stable within a transaction. | Exact guarantees regarding phantoms and other anomalies vary by DBMS; implementation specifics still matter. |
| **SERIALIZABLE** | Guarantees outcomes equivalent to a serial schedule. | May wait or abort conflicting transactions; applications need appropriate retry logic. |

For example, PostgreSQL maps `READ UNCOMMITTED` to `READ COMMITTED` behavior. `SERIALIZABLE` may return a serialization failure; retrying must re-execute the **entire transaction**, not just resend the failed statement.

### 5.4. Commit, Rollback, and Recovery

When a transaction succeeds, `COMMIT` confirms the outcome per DBMS rules; `ROLLBACK` discards uncommitted changes of the transaction. For fault tolerance, the DBMS coordinates:

1. **Transaction state:** tracks whether a transaction is in progress, committed, or aborted.
2. **Log/recovery:** records information needed to recover data state; handles committed changes and incomplete work according to the system's recovery algorithm.
3. **Concurrency control:** releases resources, manages conflicts, and enforces visibility of permitted data versions.

For example, a transaction may already be recorded as committed in the log while some data pages remain dirty pages in RAM. If the server loses power, recovery uses the log and saved state to re-establish durable outcomes according to the DBMS's guarantees. Thus, **commit does not mean every data page modified by the transaction has already been written immediately to the table files**.

## 6. How All Three Components Coordinate in a Real Request

Consider the purchase command in Section 5.2; a typical execution path is:

| Step | Participating Component | What Happens |
|---|---|---|
| 1 | Query processing | Parses `WITH ... UPDATE ... INSERT` and validates tables, columns, data types, permissions, and relevant constraints. |
| 2 | Query processing | Chooses a plan to locate `product_id = 101`, typically using the primary key index. |
| 3 | Transaction | Verifies write eligibility, coordinates row locks/versions, and handles contention if concurrent requests update the same row. |
| 4 | Storage | Loads the page containing the product into the buffer (if not already present), modifies data, and updates required structures. |
| 5 | Query processing + storage | Uses `RETURNING` results to insert the order row and update corresponding data/index structures. |
| 6 | Transaction + recovery | Records transaction state and necessary log entries for durable commit per configuration. |
| 7 | DBMS → application | Returns results; the application confirms the order only after verifying row counts and successful commit. |

Even a `SELECT` statement involves all three groups: the processor generates a plan; storage supplies pages; transactions determine which data is visible under the isolation level. Do not picture these three groups as three independent programs running sequentially: in many systems, they are modules with interwoven calls and responsibilities.

## 7. Distinguishing Root Causes When a System Is Slow or Wrong

| Symptom | Component to Check First | Appropriate Diagnostic Step |
|---|---|---|
| `SELECT` returns slowly on a large table | Query processing and indexes | Inspect the `EXPLAIN` plan, filter predicates, join types, and row estimates. |
| Query reads many data pages | Storage and buffer | Check logical/physical reads, cache hit ratio, memory allocation, and scan plan. |
| `UPDATE` waits even though it touches few rows | Transaction management | Check lock-holding transactions, transaction duration, and deadlocks. |
| Two updating transactions lose expected outcomes | Transactions and application logic | Review isolation levels, update predicates, row locks, and retry handling. |
| After a crash, need to verify order status | Transactions, recovery, and operations | Check commit status, logs, recovery mechanisms, and backup/restore procedures. |

Performance diagnosis requires connecting the components. For example, a join plan that produces too many intermediate rows can overwhelm the buffer, increasing I/O and extending lock hold times. Adding indexes or RAM in isolation might not resolve the original root cause.

## 8. Connection to Non-Relational Databases and Data Warehouses

The three functions—**understanding requests, accessing data, and protecting correctness**—also appear in many non-relational systems, though the scope and implementation boundaries may differ:

- In a **document database** or **key–value store**, queries may be expressed via APIs rather than SQL; the system still chooses how to locate records, maintain indexes, and manage storage.
- In a **distributed system**, transaction management may span multiple nodes, coordination protocols, and varying consistency models. Not every product supports multi-record transactions with the same guarantees as a traditional RDBMS.
- In an **analytical data warehouse**, the query engine often optimizes large scans, aggregations, and columnar storage; read/write trade-offs differ from online transaction processing (OLTP) systems.

When choosing a DBMS, consider query patterns, data models, indexing, required transactions, concurrency levels, data volume, and operational strategy. Labels like "SQL" or "NoSQL" alone are insufficient to deduce implementation details, performance, or transactional guarantees.

## 9. Self-Check

**Question 1.** A query using `WHERE` and `JOIN` runs very slowly despite writing no data. Which component chooses how to join the tables, and which component actually reads the required pages?

**Hint:** The query processor chooses the plan; the storage manager supplies pages and records. Both the plan and read counts should be inspected.

**Question 2.** Why can `COMMIT` return success even before every dirty page of the transaction is written to the table files?

**Hint:** WAL and recovery mechanisms protect committed changes under configured durability settings without forcing immediate writes of every individual data page.

**Question 3.** A product has exactly one unit left; two customers send purchase requests nearly simultaneously. Why is running `SELECT stock` followed by an unconditional `UPDATE products SET stock = stock - 1` dangerous?

**Hint:** Both transactions can read the initial stock. You must combine checking and updating atomically, handle locking/conflicts, and create the order only when the update succeeds.

**Question 4.** If an index on `created_at` exists yet the optimizer still chooses `Seq Scan`, is that definitely a bug?

**Hint:** No. For small tables, low-selectivity predicates, or high index-lookup costs, a sequential scan can be completely reasonable.

## 10. Key Takeaways

- The **query processor** turns logical requests into execution plans and runs data operators.
- The **storage manager** organizes records, pages, indexes, and buffers for efficient reading and writing.
- The **transaction manager** coordinates atomicity, isolation, commit/rollback, and recovery to keep results accurate under contention or crashes.
- **WAL, buffers, and MVCC/locking** demonstrate how closely the three components work together: a query simultaneously needs access efficiency, visibility rules, and recoverability.
- To understand a DBMS, trace **statement → plan → page access → transaction coordination → confirmed result**.
