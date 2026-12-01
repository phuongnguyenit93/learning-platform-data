# Secondary Indexes, Base-Row Lookups, and Lock Acquisition Order

In InnoDB, a secondary index helps locate rows without scanning the entire clustered index. However, a secondary index entry usually does not contain all of a row's data. It stores the indexed column values along with the primary key so InnoDB can look up the base row in the clustered index.

For a regular read-only query, looking up the clustered index may be necessary to fetch columns not present in the index. For a locking read or write operation, the locking mechanism must also protect the corresponding data record. Consequently, an SQL statement filtering through a secondary index can place locks on both the secondary index entry and the row in the clustered index. The index scan order and lookup path affect lock acquisition order, which in turn can contribute to blocking or deadlocks.

This article focuses on MySQL InnoDB. Specific lock modes and how they are displayed depend on the isolation level, execution plan, MySQL version, and statement type. When you need to know the exact scope, inspect the execution plan and lock instrumentation while the transaction is still open.

## 1. What Do the Clustered Index and Secondary Indexes Store?

InnoDB organizes table data according to a clustered index. Typically the clustered index is the primary key (`PRIMARY KEY`). Leaf pages of the clustered index hold the column data of the rows.

A secondary index has its own structure. Each entry stores the secondary key columns and the primary key of the corresponding row. The primary key serves as the identifier for finding the row in the clustered index.

For example:

```sql
CREATE TABLE users (
    id BIGINT NOT NULL,
    email VARCHAR(200) NOT NULL,
    status VARCHAR(20) NOT NULL,
    display_name VARCHAR(100) NOT NULL,
    PRIMARY KEY (id),
    UNIQUE KEY uk_users_email (email),
    KEY ix_users_status (status)
) ENGINE = InnoDB;
```

With data:

| id | email | status | display_name |
|---:|---|---|---|
| 10 | an@example.test | ACTIVE | An |
| 20 | binh@example.test | ACTIVE | Bình |
| 30 | chi@example.test | LOCKED | Chi |

You can visualize the indexes as follows:

```text
Clustered index PRIMARY (id)
┌──────────────────────────────────────────────┐
│ id=10 | email=an@...   | status=ACTIVE | An   │
│ id=20 | email=binh@... | status=ACTIVE | Bình │
│ id=30 | email=chi@...  | status=LOCKED | Chi  │
└──────────────────────────────────────────────┘

Secondary index uk_users_email (email, id)
┌───────────────────────────────────┐
│ an@example.test   -> id=10        │
│ binh@example.test -> id=20        │
│ chi@example.test  -> id=30        │
└───────────────────────────────────┘

Secondary index ix_users_status (status, id)
┌───────────────────────────────────┐
│ ACTIVE -> id=10                   │
│ ACTIVE -> id=20                   │
│ LOCKED -> id=30                   │
└───────────────────────────────────┘
```

The diagram is simplified. For a non-unique secondary index, InnoDB appends the primary key to the entry to distinguish rows sharing the same secondary key value. For a unique secondary index, the unique value is still stored alongside the primary key in the index structure.

If a table has no suitable primary key or non-nullable unique index to serve as the clustered index, InnoDB can generate an internal clustered index using a row ID. In application design, declare an explicit primary key so row identification is stable and predictable.

## 2. Lookup via Secondary Index Then Back to the Base Row

Suppose the application runs:

```sql
SELECT id, email, display_name
FROM users
WHERE status = 'ACTIVE';
```

Because `status` has a secondary index, the optimizer can use `ix_users_status` to find `ACTIVE` entries. The index entry provides `id`, but does not contain `email` or `display_name`. InnoDB must use each `id` to look up the corresponding row in the clustered index.

Conceptual flow:

```text
SQL: WHERE status = 'ACTIVE'
             |
             v
   Secondary index ix_users_status
             |
             | find ACTIVE entries
             v
       Get primary key id
             |
             v
      Clustered index PRIMARY
             |
             | look up row by id
             v
      Fetch email, display_name
             |
             v
      Return result to application
```

This is commonly called a secondary-index lookup or clustered index lookup. If the secondary index contains all required columns, a regular read query can be served by a covering index without reading the full base row.

### A Covering Index Does Not Mean Skipping Row Locks

For an ordinary consistent read, a covering index can reduce clustered index accesses. However, for a locking read such as `SELECT ... FOR UPDATE`, InnoDB needs to lock the accessed records and the corresponding clustered record. Do not conclude that simply because `EXPLAIN` reports `Using index`, a locking read will not lock the base row.

Distinguish between two queries:

```sql
-- Regular consistent read: acquires no row locks.
SELECT id
FROM users
WHERE email = 'an@example.test';

-- Locking read: must lock the selected row.
SELECT id
FROM users
WHERE email = 'an@example.test'
FOR UPDATE;
```

The second query can find the entry via `uk_users_email` and still needs to lock the row's record in the clustered index. Having `id` already present in the secondary entry does not eliminate the row-locking requirement for a locking read.

## 3. Why Can One Statement Produce Multiple Lock Entries?

When a locking read finds rows through a secondary index, InnoDB may need to protect all of:

1. The secondary index entry the query used to locate the row.
2. The corresponding record in the clustered index holding the row data.
3. Related gaps or next-key ranges if required by the search type and isolation level.

Therefore, inspecting `performance_schema.data_locks` can show multiple rows for a single logical table row. For instance, the same transaction may hold locks on both `uk_users_email` and `PRIMARY`. These are not necessarily duplicate locks or two different rows; they can be two parts of the same access path.

With a range query on a non-unique secondary index, InnoDB can lock an index range wider than the number of returned rows. Under `REPEATABLE READ`, a next-key lock combines a record lock with a gap lock to prevent inserts into the protected range. Thus, the lock footprint depends on the index and scan scope, not just the final row count.

Modes visible in `LOCK_MODE` include forms such as `S`, `X`, `S,GAP`, `X,GAP`, `X,REC_NOT_GAP`, or corresponding next-key forms. Exact display format and details vary by version. Read the mode alongside `INDEX_NAME`, `LOCK_DATA`, and the running SQL statement.

## 4. Lock Acquisition Order Follows the Actual Access Path

When a transaction accesses multiple rows, the database must acquire the locks needed to protect them. The order can be influenced by:

- Which index the optimizer chooses to locate rows.
- The order in which entries are scanned in the index.
- How InnoDB looks up the corresponding clustered index records.
- Which indexes must be modified by an INSERT, UPDATE, or DELETE statement.
- Unique-key checks, foreign-key checks, and related internal operations.
- The execution plan and how the statement is executed in the current database version.

Therefore, do not rely on column order in SQL or value order inside `IN (...)` to claim the database definitely acquires locks in that order. The optimizer may pick a different access path, and the engine may have to lock additional index records or associated intervals.

### Example of Two Different Access Paths

Suppose the `users` table has two indexes:

- `PRIMARY(id)` — locates rows directly by primary key.
- `uk_users_email(email)` — locates rows by email then looks up the clustered row.

Session A locks row id=10 by email, then locks row id=20 by primary key:

```sql
-- Session A
START TRANSACTION;

SELECT id
FROM users
WHERE email = 'an@example.test'
FOR UPDATE;
-- Suppose this returns id=10; search path uses uk_users_email.

SELECT id
FROM users
WHERE id = 20
FOR UPDATE;
-- Locks row id=20 via PRIMARY.
```

Session B acquires locks in the reverse order:

```sql
-- Session B
START TRANSACTION;

SELECT id
FROM users
WHERE id = 20
FOR UPDATE;

SELECT id
FROM users
WHERE email = 'an@example.test'
FOR UPDATE;
```

If A has locked row 10 and B has locked row 20, A's second statement may wait on B; B's second statement may wait on A. The two transactions form a wait cycle and the database can detect a deadlock.

```text
Session A                              Session B
---------                              ---------
Locks users via email: id=10
                                       Locks users via PRIMARY: id=20
Lock id=20 -> waits for B
                                       Lock email of id=10 -> waits for A

              A <------> B
                 DEADLOCK
```

This example illustrates how two different access paths and lock orders can create a deadlock. Exact locking also depends on isolation level, unique lookups, the execution plan, and data state. Test on the exact MySQL version to confirm details.

## 5. Updating a Secondary-Index Column Causes Extra Locking Work

When a statement modifies an unindexed column, InnoDB locks the row and updates the clustered record. When modifying a column included in a secondary index, the engine must also update the secondary index structure.

For example:

```sql
UPDATE users
SET status = 'LOCKED'
WHERE id = 10;
```

Because `status` is in `ix_users_status`, InnoDB must update the corresponding index entry: the old entry is removed from the `ACTIVE` value region and a new entry is added to the `LOCKED` region. This process must be coordinated with the clustered row and related indexes.

If `email` is updated, InnoDB must also maintain the unique secondary index `uk_users_email` and check for no duplicate values. Concurrent transactions updating email can contend on index entries or encounter duplicate-key errors.

An INSERT must also create the clustered record and entries for secondary indexes. A DELETE must mark/remove the related entries. These changes increase the number of index structures a transaction must access and can widen opportunities for conflict.

This is why a write operation on a row can interact with another transaction looking up the row via a secondary index, even when the two SQL statements superficially reference different columns.

## 6. Unique Secondary Index vs. Non-Unique Secondary Index

### Unique Lookup on the Full Key

For a query finding a single row by all columns of a unique index:

```sql
SELECT id
FROM users
WHERE email = 'an@example.test'
FOR UPDATE;
```

If `email` is unique and the value exists, InnoDB can use a unique lookup to lock the specific record, usually without locking the surrounding gap. After locating the secondary entry, it still needs to protect the corresponding clustered record.

### Non-Unique Range or Prefix

For the query:

```sql
SELECT id
FROM users
WHERE status = 'ACTIVE'
FOR UPDATE;
```

`status` is not unique. InnoDB may have to scan multiple consecutive entries in `ix_users_status`. Under `REPEATABLE READ`, a range scan can use next-key locks/gap locks. If only a few rows are returned while a wide index region must be scanned, other operations may be blocked on those related records or gaps.

Under `READ COMMITTED`, InnoDB generally reduces gap locking for normal searches/index scans; gap locks may still be used for foreign-key and duplicate-key checks. The same query can produce a different lock footprint when the isolation level changes.

## 7. Execution Plans Help Identify Which Index Is Used

Do not infer the access path from SQL text alone. Use `EXPLAIN` to see which index the optimizer expects to choose:

```sql
EXPLAIN FORMAT=JSON
SELECT id, email, display_name
FROM users
WHERE status = 'ACTIVE'
FOR UPDATE;
```

Fields to inspect:

- `key`: the index the optimizer expects to use.
- `possible_keys`: indexes eligible according to the optimizer's estimates.
- `access_type` or `type`: access method such as `const`, `eq_ref`, `ref`, `range`, `index`, or `ALL`.
- `rows` and `rows_examined_per_scan`: estimated number of rows to read.
- `filtered`: percentage of rows remaining after filter conditions.
- `used_key_parts`: which parts of a composite index are used.
- `attached_condition` or `index_condition`: conditions applied at each stage.

If `key = ix_users_status`, the access path can start from the secondary index. If `key = PRIMARY` or `access_type = ALL`, the access path is different and the lock scope may change.

`EXPLAIN` is a plan/estimate, not a list of actual locks. `EXPLAIN ANALYZE` executes the query to measure actual rows and timing; with a locking read, executing it can acquire locks. Use it only in a test environment or a controlled transaction.

### Why Can a Plan Change?

The optimizer may pick a different index when:

- The proportion of `ACTIVE` rows in the table changes.
- The table grows or data distribution skews.
- Index statistics are updated.
- Indexes are added or dropped.
- Query conditions or parameter values change.
- A MySQL version changes optimizer algorithms.

When the plan changes, scan order and lock acquisition order can also change. A query that behaves steadily in a test environment can produce a different lock footprint when production data is larger or distributed differently.

## 8. Observing Locks on Secondary Indexes and Clustered Indexes

In MySQL 8.0, `performance_schema.data_locks` shows currently held or waiting locks. You can filter by table:

```sql
SELECT
    ENGINE_TRANSACTION_ID,
    THREAD_ID,
    OBJECT_SCHEMA,
    OBJECT_NAME,
    INDEX_NAME,
    LOCK_TYPE,
    LOCK_MODE,
    LOCK_STATUS,
    LOCK_DATA
FROM performance_schema.data_locks
WHERE OBJECT_SCHEMA = DATABASE()
  AND OBJECT_NAME = 'users'
ORDER BY ENGINE_TRANSACTION_ID, INDEX_NAME, LOCK_DATA;
```

Example output may show the same transaction holding locks on both `uk_users_email` and `PRIMARY`. This aligns with looking up via the secondary index and then protecting the clustered row. Not every query creates exactly two rows or the same two lock modes; the count depends on the access path and operation type.

Important columns:

- `INDEX_NAME`: the index being locked, e.g. `uk_users_email`, `ix_users_status`, or `PRIMARY`.
- `LOCK_TYPE`: typically `RECORD` or `TABLE`.
- `LOCK_MODE`: lock mode and gap/record-only flags if applicable.
- `LOCK_STATUS`: `GRANTED` or a waiting status such as `WAITING`, depending on version.
- `LOCK_DATA`: relevant index key value; may not be fully displayed in every case.
- `ENGINE_TRANSACTION_ID`: the engine transaction owning the lock.

### Seeing Who Is Waiting on Whom

```sql
SELECT
    waits.REQUESTING_ENGINE_TRANSACTION_ID AS waiting_trx,
    waits.BLOCKING_ENGINE_TRANSACTION_ID AS blocking_trx,
    requested.OBJECT_SCHEMA,
    requested.OBJECT_NAME,
    requested.INDEX_NAME AS waiting_index,
    requested.LOCK_MODE AS waiting_mode,
    requested.LOCK_DATA AS waiting_key,
    blocking.INDEX_NAME AS blocking_index,
    blocking.LOCK_MODE AS blocking_mode,
    blocking.LOCK_DATA AS blocking_key
FROM performance_schema.data_lock_waits AS waits
JOIN performance_schema.data_locks AS requested
  ON requested.ENGINE_LOCK_ID = waits.REQUESTING_ENGINE_LOCK_ID
JOIN performance_schema.data_locks AS blocking
  ON blocking.ENGINE_LOCK_ID = waits.BLOCKING_ENGINE_LOCK_ID;
```

This query helps correlate the waiting request's index/key with the blocking lock. Performance Schema privileges may be restricted; column names and exact output details should be verified for your version.

### Combining Process List and InnoDB Status

```sql
SHOW FULL PROCESSLIST;
SHOW ENGINE INNODB STATUS\G
```

The process list shows the SQL statement and connection state. InnoDB status provides transactions, lock waits, and the most recent deadlock. Use them alongside `data_locks` to link a connection to its transaction and the locked index.

## 9. Testing Lock Order Through Two Access Paths

You can verify the impact of secondary indexes with an experiment in an isolated database. Create a table:

```sql
CREATE TABLE lock_order_test (
    id BIGINT NOT NULL,
    email VARCHAR(200) NOT NULL,
    note VARCHAR(100),
    PRIMARY KEY (id),
    UNIQUE KEY uk_lock_order_email (email)
) ENGINE = InnoDB;

INSERT INTO lock_order_test (id, email, note) VALUES
(10, 'an@example.test', 'row-10'),
(20, 'binh@example.test', 'row-20');
```

Session A fetches row 10 via the unique secondary index, then row 20 via the primary key:

```sql
START TRANSACTION;

SELECT id
FROM lock_order_test
WHERE email = 'an@example.test'
FOR UPDATE;

SELECT id
FROM lock_order_test
WHERE id = 20
FOR UPDATE;
```

Session B does the reverse:

```sql
START TRANSACTION;

SELECT id
FROM lock_order_test
WHERE id = 20
FOR UPDATE;

SELECT id
FROM lock_order_test
WHERE email = 'an@example.test'
FOR UPDATE;
```

To trigger contention, execute the first statement in both sessions first, and only then execute the second statement. One session may wait and InnoDB may detect a deadlock. If a deadlock occurs, read `SHOW ENGINE INNODB STATUS\G` and `performance_schema.data_locks` to inspect the actual cycle.

After each round, end any remaining transaction with `COMMIT` or `ROLLBACK`, then confirm no lock waits remain. Retry with the access order aligned to see whether deadlocks subside. Do not run this experiment on production tables.

## 10. Reducing Deadlock Risk Caused by Multiple Indexes

### Use a Consistent Row Access Order

If a transaction accesses multiple rows, every code path should use the same logical order, such as ascending by primary key. Avoid having flow A fetch rows by email then id, while flow B fetches by id then email in the opposite order.

If business logic must query via a secondary index, you can first fetch the set of primary keys to process, sort by primary key, and lock each row in that order inside the transaction. However, the step reading the id list and the step locking rows must still be designed to handle concurrent changes; merely sorting a list in Java does not by itself guarantee all index/gap locks are acquired in that order.

### Reduce the Number of Indexes Requiring Updates

Every secondary index adds write work. When an indexed column changes, InnoDB must maintain its entry. Only create indexes useful for the workload; avoid redundant indexes or duplicate prefixes without a clear reason.

### Use Selective Query Predicates

A suitable index helps the engine scan fewer records. For locking reads or UPDATE/DELETE statements, this generally reduces the number of records that can be locked and the lock hold duration. Check `EXPLAIN` after index changes.

### Keep Transactions Short

Read, validate, update, and commit within a short window. Do not call external services or wait for user input while holding locks on clustered rows and secondary indexes.

### Retry Deadlocks Safely

Deadlocks can still happen. When InnoDB returns a deadlock error, the application should roll back and re-run the entire transaction if the operation is safe to retry. The retry must re-read data and recompute decisions rather than reusing stale results. Bound retries and ensure external side effects outside the database are not duplicated.

## 11. Common Confusions

| Confusion | Accurate understanding |
|---|---|
| A secondary index contains the entire row. | Secondary entries typically contain the indexed columns and primary key; fetching other columns requires a clustered index lookup. |
| If a query only selects columns in the secondary index, a locking read does not lock the base row. | A locking read must protect the corresponding data record; a covering index does not eliminate the need to lock the clustered record. |
| One logical row always corresponds to one lock entry. | Locks may exist on the secondary index, clustered index, and gap/next-key ranges. |
| Value order in `WHERE id IN (...)` dictates lock acquisition order. | The optimizer and access path decide the actual scan order; do not rely on textual list order. |
| Deadlocks only occur when two SQL statements lock the same index. | Transactions traversing different indexes can still lock the same rows or related resources in opposite orders. |
| Adding an index always reduces deadlocks. | An index can narrow scans, yet also creates extra structures to maintain and can alter lock acquisition order. |
| `EXPLAIN` lists the exact locks that will be acquired. | `EXPLAIN` describes an estimated plan; observe `data_locks` during an actual transaction to confirm. |

## 12. Investigation Workflow When Suspecting Secondary-Index Blocking

1. Record the SQL statement, connection id, transaction id, and isolation level.
2. Run `EXPLAIN FORMAT=JSON` to identify the index and access path.
3. Inspect `performance_schema.data_locks` filtered by table and transaction id.
4. Check `INDEX_NAME`, `LOCK_MODE`, and `LOCK_DATA` to identify secondary index, PRIMARY, and gap/record locks.
5. Use `data_lock_waits` to find the waiting session and blocking session.
6. Cross-check the process list and `information_schema.innodb_trx` to see which transactions have been open a long time.
7. Inspect the deadlock report if a wait cycle occurred.
8. Attempt to reproduce in a test environment with the same indexes, data, and isolation level.
9. Evaluate access order, redundant indexes, predicates, and transaction hold duration.
10. After modifying queries or indexes, re-verify the execution plan and lock footprint.

## 13. Self-Check

**What does an InnoDB secondary index usually store to locate the base row?**

It stores the secondary key columns along with the row's primary key. The primary key enables InnoDB to look up the record in the clustered index.

**Why can `SELECT ... FOR UPDATE` via a secondary index create locks on both the secondary index and PRIMARY?**

InnoDB needs to protect the entry used to locate the row and the corresponding clustered record. A locking read still must lock the data row even if the primary key is already inside the secondary entry.

**Why can two transactions accessing the same two rows via different indexes deadlock?**

They may acquire locks on the involved records in different orders. When each transaction holds one row and waits for the other row held by the peer transaction, a wait cycle forms.

**Is `EXPLAIN` enough to conclude the lock scope?**

No. It shows the planned path and estimates. You must combine `performance_schema.data_locks`, `data_lock_waits`, and concurrency testing to verify actual locks.

**What is a simple way to reduce deadlocks caused by access order?**

Standardize lock acquisition order across multiple rows and tables in all code paths, shorten transaction duration, and use suitable indexes to avoid broad scans.

When analyzing locking through secondary indexes, trace the entire path: **the secondary entry found, the primary key leading to the clustered row, the indexes requiring maintenance, and the order in which the transaction acquires each lock**. The execution plan shows the intended access path; lock instrumentation and two-session experiments confirm what actually happens in the live environment.
