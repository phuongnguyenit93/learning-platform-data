# Lock Granularity: Row, Page, Table, and Database Objects

In a database management system (DBMS), a lock is a mechanism that coordinates concurrent access to data or data structures. When a transaction reads, updates, deletes, or alters structures, the DBMS can place locks on the relevant resources so other transactions cannot perform conflicting operations before the current transaction completes.

**Lock granularity** indicates how large a resource unit a lock protects. That unit can be a row, a storage page, an entire table, a partition, an index, object metadata, or even an entire database. Lock granularity directly affects concurrency, lock management overhead, and contention among transactions.

DBMSs do not necessarily support the same set of lock granularities or implement them identically. Therefore, the row, page, and table levels in this article represent a common conceptual model; when analyzing a specific system, consult that DBMS's documentation.

## 1. Why Does Lock Granularity Matter?

Suppose the `Account` table has two rows:

| account_id | balance |
|---:|---:|
| 101 | 1,000,000 |
| 202 | 2,000,000 |

Transaction A updates account 101, while transaction B updates account 202. If the DBMS can lock individual rows separately, the two transactions can usually execute concurrently because they affect two different resources. If the DBMS locks the entire table in exclusive mode, transaction B may have to wait even though it is not modifying the same row as transaction A.

Fine granularity typically allows more transactions to run in parallel, but the DBMS must create, store, look up, and release more lock entries. Coarse granularity reduces the number of lock entries to manage, but can force transactions that do not touch the same data to wait for each other.

This trade-off can be viewed through two competing goals:

- **Increasing concurrency:** the closer the lock is to the data actually being used, the fewer transactions are unnecessarily blocked.
- **Reducing management overhead:** a lock on a large region of data can replace many small locks, reducing memory usage and lock manager work.

No single granularity is always best. A DBMS chooses or switches granularity based on the operation type, execution plan, indexes, configuration, system load, and its locking policy.

## 2. Common Lock Granularity Levels

A simple hierarchical model can be represented as follows:

```text
Database
└── Schema / object
    ├── Table or partition
    │   ├── Data page or index page
    │   │   └── Row / record / index key
    │   └── ...
    ├── Index
    └── Other objects and metadata
```

This is a conceptual diagram, not a mandatory structure tree for every DBMS. A DBMS may directly lock index keys, partitions, or objects without representing all intermediate levels. Some DBMSs also do not use page locks for ordinary data operations.

Lock granularity and lock mode are two different concepts:

- **Granularity** answers: which resource does the lock protect and how broad is it?
- **Lock mode** answers: what is the transaction allowed to do with that resource and how can other transactions access it?

For example, a shared lock (Shared, `S`) usually allows multiple transactions to read a resource simultaneously, while an exclusive lock (Exclusive, `X`) usually prevents other transactions from reading or writing in conflicting ways. An `S` lock can be placed at the row level or the table level; an `X` lock can also exist at multiple levels. Therefore, knowing only the `X` mode is not enough to conclude whether a lock blocks one row or the entire table.

## 3. Row-Level Locks

A row-level lock protects a specific row in a table. This is a fine granularity, suited to operations that only need to read or modify a small number of rows.

For example, two sessions update two different accounts:

```sql
-- Transaction A
BEGIN TRANSACTION;
UPDATE Account
SET balance = balance - 100000
WHERE account_id = 101;
-- COMMIT or ROLLBACK after completing business logic
```

```sql
-- Transaction B
BEGIN TRANSACTION;
UPDATE Account
SET balance = balance + 200000
WHERE account_id = 202;
-- COMMIT or ROLLBACK after completing business logic
```

If the DBMS uses separate exclusive locks for individual rows and the two statements locate two different rows, they can update concurrently. Both transactions may still hold additional locks at higher levels to signal that they are locking resources underneath; that does not mean the entire table is exclusively locked.

Row-level locks have the following characteristics:

- **Advantage:** limits the scope of conflict, generally allowing multiple transactions to modify different rows in the same table.
- **Cost:** a statement affecting thousands of rows may require very many lock entries, increasing memory consumption and lock manager work.
- **Limitation:** a row lock does not guarantee that only a single simple physical record is affected. For tables with indexes, the DBMS may lock records or corresponding index keys; a single operation may need to lock multiple resources.

Row locks also do not automatically solve all predicate-based query issues. For instance, a transaction checks that there are no orders in a time window and then creates a new order. If the DBMS locks only existing rows, another transaction can insert a new row satisfying that condition. This phenomenon is related to phantom reads. At an appropriate isolation level, the DBMS may use key-range locks, predicate locks, or equivalent mechanisms to protect the entire value range, depending on the DBMS.

Therefore, you must distinguish between locking an existing row and locking a predicate or key range that could include rows inserted in the future.

## 4. Page-Level Locks

A page is a storage unit that a DBMS uses to organize data or index entries. One page typically contains multiple rows or multiple index entries. Page size and organization depend on the DBMS.

A page-level lock protects the entire page. If one page contains multiple rows, a page lock can affect operations on multiple rows residing on that same page, even when transactions do not intend to update the same row.

For example, page P contains rows 101, 102, and 103. Transaction A needs to modify row 101, while transaction B needs to modify row 103. If both operations require an exclusive lock on the same page P, they may have to wait for each other. With individual row locks, both operations can potentially run concurrently.

Page locks sit between row locks and table locks in breadth:

- **Fewer lock entries than row locks:** one lock can represent an entire group of rows on the same page.
- **Narrower scope than table locks:** other pages in the table can still be accessed concurrently if lock modes are compatible.
- **Can increase local contention:** rows that are logically unrelated in business logic but share the same page can still conflict.

Page locks are not used the same way by every DBMS. SQL Server can use page locks in certain situations and provides related lock hints. MySQL's InnoDB primarily locks index records, key ranges, and related resources at the logical level; ordinary DML operations are not simply described as locking an entire page. PostgreSQL also has row locks and table locks for transaction coordination, while protecting pages in memory typically involves latches. Therefore, do not infer that every DBMS takes a page lock on every update.

### Page Locks and Page Latches Are Not the Same

A common misconception is treating a page lock and a page latch as the same concept:

| Criterion | Page Lock | Page Latch |
|---|---|---|
| Purpose | Coordinates transaction access and enforces concurrency rules | Protects in-memory page structures while the DBMS performs internal operations |
| Hold duration | May persist until transaction end, depending on mode and DBMS | Usually very brief, for the duration of an internal operation |
| Scope of meaning | Logical access permissions of transactions | Physical integrity of memory structures |
| Visibility | Typically appears in lock and lock-wait views | Typically appears in separate latch-wait statistics |

A page may need a latch while the DBMS modifies its structure, while at the same time transactions hold logical locks on rows or index keys inside that page. The two mechanisms solve two different problems.

## 5. Table-Level Locks

A table-level lock protects the entire table as an object. This granularity is broader than row or page locks, so it can affect many operations even when they access different rows.

Table locks can be useful in cases such as:

- A bulk operation affecting most or all of a table.
- A maintenance process requiring controlled concurrent access to a table.
- An operation requiring a broad lock mode by DBMS design.
- An application explicitly locking a table to perform a sequence of operations requiring table-wide mutual exclusion.

The impact of a table lock depends on the **lock mode**. A table-level shared lock may allow multiple transactions to read simultaneously, whereas a table-level exclusive lock typically blocks conflicting read or write operations on the table. Thus, saying "the table is locked" is not enough to determine exactly how much other transactions are blocked.

Illustrative SQL Server syntax example:

```sql
-- Hint requesting an exclusive lock at the table level
BEGIN TRANSACTION;

SELECT *
FROM dbo.Account WITH (TABLOCKX, HOLDLOCK);

-- Perform the necessary work
COMMIT TRANSACTION;
```

`TABLOCKX` requests a table-level exclusive lock; `HOLDLOCK` requests holding lock semantics equivalent to the `SERIALIZABLE` isolation level for the table reference within the corresponding statement/transaction scope. This is SQL Server-specific syntax, not standard SQL that can be used verbatim on every DBMS. Using table locks can also sharply reduce concurrency, so there must be a clear business justification and impact verification before applying it.

### Intention Locks

In systems supporting multiple lock granularities, the DBMS needs to know which child resources a transaction is locking before granting a broad lock at a parent level. An intention lock records that a transaction intends to acquire or currently holds locks at a lower level.

Common modes in SQL Server include:

- `IS` (Intent Shared): the transaction intends to acquire or holds shared locks at a lower level.
- `IX` (Intent Exclusive): the transaction intends to acquire or holds exclusive locks at a lower level.
- `SIX` (Shared with Intent Exclusive): the transaction holds a shared lock at the current level and intends to hold exclusive locks on some child resources.

For example, when updating a row in a table, the DBMS may hold an `IX` lock at the table level and an `X` lock at the row level. The `IX` lock helps the DBMS recognize that the table has a transaction modifying data underneath. When another transaction wants to acquire an exclusive lock on the entire table, the DBMS can check the intention lock at the table level to detect the conflict without scanning every row.

An intention lock does not mean the entire table is exclusively locked. It is a signal about locks at lower levels. DBMSs may use different mode names and compatibility rules, so consult the documentation of the DBMS you are using.

## 6. Locks on Database Objects

Beyond rows, pages, and tables, a DBMS also manages locks on other objects. "Database object" is a broad concept; the exact scope depends on the DBMS architecture.

### 6.1. Indexes

An index is a data structure that aids searching and sorting records. When inserting, updating, or deleting data, the DBMS may have to modify both the data row and one or more index entries. Consequently, a transaction may hold locks on index keys or index structures, even when the SQL statement only mentions the table.

In SQL Server, lock resources can be represented at the `KEY` or `OBJECT` level. In InnoDB, record locks are attached to index records; which index is used and the query predicates can affect the set of locks held. This explains why two statements updating the same table but using different query plans or indexes can produce different locking patterns and contention levels.

### 6.2. Partitions

A large table may be divided into multiple partitions by date range, geographic region, or another partition key. Some DBMSs support locking or operating at the partition level, helping confine the impact to the portion of data that needs processing.

For example, an order history table is partitioned by month. An archival process for old data can operate on a single month's partition instead of the entire table, if the DBMS and table design support that approach. The ability to lock partitions individually, switch partitions, or maintain partitions is a DBMS-specific feature.

### 6.3. Schema, Metadata, and Table Structure

Structural changes such as `ALTER TABLE`, creating or dropping indexes, renaming objects, or modifying metadata may require locks to prevent a running query from having the structure changed underneath it mid-execution.

Some DBMSs have dedicated metadata locks or schema locks. In SQL Server, for example, there are schema lock modes such as `Sch-S` (Schema Stability) and `Sch-M` (Schema Modification). Schema locks protect the use or modification of object definitions; they are not equivalent to ordinary row locks.

Therefore, a data-reading statement can be forced to wait on a DDL operation due to a conflict at the metadata or schema level, even though the two operations are not updating the same data row.

### 6.4. Database-Level Locks

A database-level lock has a very broad scope. It can appear during administrative activities, maintenance, state transitions, or operations requiring database-wide coordination. For ordinary DML, DBMSs usually try to use narrower granularities to avoid blocking all unrelated activities.

Do not assume that every transaction exclusively locks the entire database when it starts. A DBMS may hold certain database-level locks in compatible modes to verify access permissions or protect metadata, while placing data locks at the table, row, or other resource levels.

## 7. Multiple Lock Levels Can Coexist

A transaction does not necessarily hold only one lock at one level. When updating a row, it can hold a lock on the row or index key, along with intention locks at parent levels. This mechanism helps the DBMS manage the resource hierarchy.

Conceptual example:

```text
Transaction A
  Database: appropriate coordination lock
    Table Account: IX (intent to update child resources)
      Page P: depends on DBMS and operation
        Row / Index key 101: X (exclusive)
```

This is not a mandatory lock list for every DBMS. A system may skip the page level, use `KEY` locks instead of a direct row representation, or manage partition locks using a different structure.

When a transaction requests a broader lock, the DBMS must evaluate both existing locks at child levels and intention locks at parent levels. Lock compatibility rules determine whether the new request is granted immediately or must wait.

### Lock Escalation

If a transaction holds too many small locks, management overhead can grow significantly. Some DBMSs have a lock escalation mechanism: replacing many row-level or page-level locks with a single broader lock, usually at the table or partition level.

For example, a transaction updating tens of thousands of rows in the same table may start with many small locks. Upon reaching escalation criteria defined by the DBMS, the system may replace them with a broader lock. This reduces the number of lock entries, but can force other transactions to wait even when they only need to access a few unrelated rows.

Key points to remember:

- Escalation thresholds and conditions vary by DBMS, version, configuration, and memory pressure.
- Not every DBMS has the same escalation mechanism; some systems manage locks differently.
- Lock escalation is a resource-management decision by the DBMS, not necessarily a sign of a poorly written query.
- The risk of holding too many locks can be reduced by splitting large workloads into reasonably sized smaller transactions, provided that splitting still preserves business consistency requirements.

## 8. How Does the DBMS Choose Lock Granularity?

Applications typically describe **what needs to be done** via SQL statements and transaction boundaries. The DBMS decides **which resources to lock**, the lock mode, hold duration, and lock granularity according to its rules.

Factors that commonly influence that choice include:

1. **Operation type:** reads, updates, deletes, inserts, or structural changes have different locking needs.
2. **Number of affected rows:** single-row operations may use narrow locks; bulk operations may generate many locks or switch to a broader granularity.
3. **Query predicates and indexes:** the chosen index determines which resources the DBMS must traverse and protect.
4. **Transaction isolation level:** the isolation level affects which conflicts must be prevented and how long locks are held. Some DBMSs also use MVCC or versioned reads to reduce blocking read locks.
5. **System load and resources:** lock count, memory allocated for locks, and internal policies can affect granularity transitions.
6. **DBMS-specific capabilities:** lock hint syntax, partition locking support, and escalation policies differ across products.

Some DBMSs allow users to provide lock granularity hints. For example, SQL Server provides hints such as `ROWLOCK`, `PAGLOCK`, `TABLOCK`, and `TABLOCKX`. These hints are SQL Server-specific mechanisms. They can influence how the DBMS chooses locks, but should not be treated as a universal guarantee that the system will always keep an exact granularity in every situation. Mechanisms like lock escalation and operation requirements still apply.

Forcing lock granularity should only be done after identifying a specific problem, understanding its impact on other transactions, and benchmarking under representative load. Adding `ROWLOCK` does not automatically make a query faster; it can increase lock count and management overhead. Using table locks does not automatically make bulk operations more efficient if it creates a bottleneck for the rest of the application.

## 9. Lock Granularity and Transaction Isolation Levels

Lock granularity is often confused with transaction isolation levels, but the two concepts answer different questions:

- **Isolation level** defines which read/write anomalies a transaction must avoid, such as dirty reads, non-repeatable reads, or phantom reads.
- **Lock granularity** describes the resource unit that a specific lock protects.

The isolation level can influence the lock type, hold duration, and whether the DBMS needs range locks. However, you cannot directly deduce that an isolation level always corresponds to row locks or table locks.

For example, one DBMS may use shared locks to protect read data at a given isolation level, whereas another DBMS uses MVCC to return the appropriate data version without blocking writers in the same way. Even within a single DBMS, DML operations and DDL operations may use different locking mechanisms.

When investigating a concurrency issue, examine the isolation level, lock mode, locked resource, and lock hold duration together. Changing only the isolation level or forcing only lock granularity without understanding the root cause can create new problems.

## 10. How to Analyze a Lock Contention Scenario

When a transaction has to wait, determine the following in order:

1. **Which transaction is waiting?** Identify the statement, start time, and wait duration.
2. **Which resource is being locked?** Is it a row, index key, page, table, partition, or metadata?
3. **What are the lock modes on both sides?** Check whether the requested lock and the held lock conflict.
4. **Is the scope broader than the application expected?** For example, a query updating one row is waiting on a table lock or metadata lock.
5. **Why did the DBMS choose that granularity?** Inspect the execution plan, indexes, number of affected rows, isolation level, and possibility of lock escalation.
6. **How long is the transaction holding the lock?** A transaction left open too long or waiting on external operations while holding locks can prolong contention.

Specific diagnostic details vary by DBMS. SQL Server provides DMVs and lock/wait monitoring tools; PostgreSQL provides views such as `pg_locks` combined with session info; MySQL/InnoDB provides lock and transaction information in system tables corresponding to the version. When using these tools, read the documentation for your running version and cross-reference both the blocking and blocked transactions.

A typical scenario is a query updating many rows without an appropriate index. The DBMS may have to scan large amounts of data, hold locks on many resources, and increase conflict probability. Improving query predicates or indexes can reduce the number of resources accessed and lock hold duration. However, adding indexes also increases work during inserts, updates, and deletes, so both reads and writes must be evaluated.

## 11. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| Row locking means a transaction only holds one lock. | A transaction can lock multiple rows, multiple index keys, and hold intention locks at higher levels. |
| Two transactions modifying two different rows definitely cannot block each other. | They can still conflict due to page locks, table locks, index locks, metadata locks, or other resources. |
| Table locks always block all read operations. | Whether reads are blocked depends on the lock mode and the DBMS compatibility rules. |
| Every DBMS locks pages when updating rows. | Page-lock management varies; some DBMSs use index record locks and separate page-protection mechanisms. |
| Page locks and page latches are the same thing. | Locks coordinate transaction access; latches protect in-memory structures during brief internal operations. |
| Choosing `ROWLOCK` always improves performance. | Many small locks can increase management overhead; lock hints must be evaluated per scenario and DBMS. |
| Higher isolation levels mean broader lock granularity. | Isolation levels affect concurrency rules, while actual granularity depends on the DBMS and execution mechanism. |
| Database-level locking means every transaction exclusively locks the whole DB. | Database-level locks serve many purposes and modes; ordinary DML typically also uses narrower data granularities. |

## 12. Quick Comparison of Granularities

| Granularity | Protected Unit | Primary Benefit | Primary Trade-off |
|---|---|---|---|
| Row | A single row or corresponding record resource | High concurrency when transactions modify different rows | Many lock entries when operating on many rows |
| Page | A page containing multiple rows or index entries | Fewer lock entries compared to per-row locking | Operations on different rows on the same page may contend |
| Table | The entire table | Simpler management for large-scope operations | Can block many transactions not modifying the same row |
| Partition | A data subset belonging to a partitioned table | Confines impact to one part of the table | Depends on DBMS partitioning features and locking behavior |
| Object / metadata | Index, schema, definition, or specific object | Protects structure and consistency when accessing/altering objects | Can make DDL or object-dependent queries wait |
| Database | Database-wide resource or state | Suitable for certain administrative and broad coordination tasks | Very wide impact scope if lock modes are incompatible |

When designing and operating applications, start by identifying which resources a statement actually accesses, how long the transaction holds locks, and which lock modes the DBMS uses. Only then consider changing indexes, splitting transactions, adjusting isolation levels, or hinting lock granularity. An approach grounded in locked resources and lock-wait evidence addresses the true cause of contention, rather than changing lock granularity by guesswork.
