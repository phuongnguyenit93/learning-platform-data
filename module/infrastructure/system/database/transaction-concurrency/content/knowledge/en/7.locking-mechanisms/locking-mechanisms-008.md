# Metadata Locks and Their Impact on DDL or Long-Running Transactions

When a statement reads or writes data using a table, the database management system must ensure the table's definition is not modified in a way that makes that statement inconsistent. The metadata lock (commonly abbreviated **MDL**) protects this definition. Consequently, even a read-only transaction can force a statement altering the table's structure to wait.

This is a common reason why an apparently simple `ALTER TABLE` hangs for a long time, or why new queries suddenly slow down behind a DDL statement waiting for a lock. To understand this phenomenon, you need to distinguish metadata locks from row locks, know when locks are held, and know how to find the transaction holding the lock.

The SQL examples in this article focus on **MySQL**, specifically MySQL using InnoDB. MDL is a mechanism at the MySQL server layer, whereas row locks are a storage engine mechanism. Other DBMSs have their own metadata locking or relational locking mechanisms; mode names, hold durations, and diagnostic queries cannot be applied verbatim across systems.

## 1. What Is Metadata and Why Must It Be Locked?

Metadata describes the structure and access paths of objects in a database. For a table, metadata can include:

- Table name, schema, and object type.
- Column names, data types, order, and attributes.
- Indexes, primary keys, foreign keys, and constraints.
- Definitions of views, triggers, or related objects.

When executing `SELECT`, `INSERT`, `UPDATE`, or `DELETE`, the server must interpret the statement based on the object's definition. If another session concurrently renames the table, drops a column, or replaces the table definition, the running statement could reference a structure that no longer exists or no longer matches the structure it prepared to use.

MDL coordinates metadata access across sessions. A session acquires an appropriate lock when accessing an object; a session wanting to change the definition must acquire a lock mode compatible with the locks currently held. If two requests are incompatible, one request must wait.

Metadata locks do not lock individual records. A `SELECT` statement might not lock any InnoDB rows in the row-locking sense, yet still hold an MDL on the table. Conversely, a transaction can wait on a row lock even with no metadata contention. The two mechanisms solve two different types of conflicts.

## 2. When Is MDL Acquired and Released?

MySQL automatically acquires MDL when a statement accesses the objects it needs. Applications typically do not need to write an explicit `LOCK METADATA` statement. Hold duration depends on the request type and statement or transaction boundaries.

### Autocommit Mode

With `autocommit=1` and no explicit transaction open, each statement is usually its own transaction. When the statement finishes and the transaction automatically commits, the MDL associated with that transaction is released. A `SELECT` running in a few milliseconds therefore normally holds MDL for only a brief time.

```sql
SELECT id, status
FROM orders
WHERE id = 42;
-- Statement ends; the autocommit transaction ends with it.
```

### Explicit Transactions

When an application opens a transaction with `START TRANSACTION` or `BEGIN`, the MDL on accessed tables can be held until the transaction ends with `COMMIT` or `ROLLBACK`. This remains true even if the `SELECT` has already returned its results and the application runs no further SQL statements on that table.

```sql
START TRANSACTION;

SELECT id, status
FROM orders
WHERE id = 42;

-- Application processes results, calls other services, or waits on user input.
-- The transaction is still open, so MDL may still be held.

COMMIT;
```

This point is easily overlooked during incident investigation: **ending a query does not mean ending the transaction**. If a read transaction stays open for several minutes and leaves its connection idle, it can still hold MDL and block DDL.

### Lock Hold Durations

In `performance_schema.metadata_locks`, the `LOCK_DURATION` column indicates the duration of a lock request. Common values include:

| Value | General Meaning |
|---|---|
| `STATEMENT` | The lock is tied to the statement execution lifetime. |
| `TRANSACTION` | The lock is held until the transaction ends. |
| `EXPLICIT` | The lock has a duration managed by an explicit locking mechanism. |

This is useful diagnostic information. When investigating a long-held MDL, check `LOCK_DURATION`, transaction state, and transaction start time; do not look solely at the last SQL statement in the process list.

## 3. Lock Modes and Compatibility

MDL has several internal modes, such as `SHARED_READ`, `SHARED_WRITE`, `SHARED_UPGRADABLE`, `SHARED_NO_WRITE`, `SHARED_NO_READ_WRITE`, and `EXCLUSIVE`. Specific mode names depend on the statement type and execution phase. You do not need to memorize the full list to troubleshoot incidents; what matters is understanding two groups of behavior:

- Data read or write operations typically acquire a shared metadata lock. Shared requests are compatible under MySQL rules so multiple sessions can access the table concurrently.
- Operations altering definitions require stronger modes; some phases require an exclusive lock (`EXCLUSIVE`). This lock conflicts with existing MDLs held on the same object, so DDL must wait for the relevant transactions to finish.

For example, `SELECT` and `UPDATE` can access a table concurrently according to the engine's data locking rules. However, `ALTER TABLE` modifies the table definition and must coordinate with sessions using that table's metadata. Having zero row locks does not eliminate this coordination requirement.

Do not assume every DDL holds an exclusive lock for its entire runtime. Each DDL type, storage engine, MySQL version, and execution algorithm can use different modes in different phases. Some operations allow DML to proceed during most of the processing, yet still need to acquire or upgrade MDL during start or completion phases.

## 4. Why Can a Read Transaction Make DDL Wait?

Consider three sessions working on the `orders` table simultaneously.

**Session A — opens a transaction and reads the table:**

```sql
START TRANSACTION;

SELECT id, status
FROM orders
WHERE id = 42;

-- Does not commit or roll back immediately.
```

Session A has finished reading, but the transaction remains open. MDL on `orders` can continue to be held.

**Session B — alters the table structure:**

```sql
ALTER TABLE orders
ADD COLUMN source VARCHAR(30);
```

Session B needs a stronger metadata lock privilege to modify the definition. If Session A's MDL has not been released, the DDL request must wait.

**Session C — runs a new query:**

```sql
SELECT COUNT(*)
FROM orders;
```

While Session B's exclusive lock request is waiting, Session C's new request can also be queued behind the DDL request, depending on the lock mode and queue state. This prevents a continuous stream of new shared requests from jumping ahead and starving the DDL. As a result, query C may wait even though it does not alter the table and Session A is only reading.

Typical sequence:

```text
Session A                       Session B                       Session C
---------                       ---------                       ---------
START TRANSACTION
SELECT orders
  holds MDL
                                ALTER TABLE orders
                                  waits for MDL
                                                                SELECT orders
                                                                  may wait in queue
COMMIT
  releases MDL
                                ALTER TABLE proceeds
                                completes
                                                                SELECT proceeds
```

This chain reaction where multiple sessions become blocked is commonly called a **lock convoy** or lock queue pileup. One long-open transaction can cause far wider impact than a single query alone: DDL waits, subsequent queries also wait, active connections spike, and application latency cascades.

## 5. Why Are Long Transactions Usually the Root Cause?

A long transaction does not have to update many rows. It can hold MDL for a long time simply because the transaction boundary has not closed. Common scenarios include:

- An application opens a transaction before making HTTP/RPC calls, sending emails, or waiting for external service responses.
- A workflow reads data and waits for user interaction before committing.
- An exception-handling branch fails to roll back or returns a connection to the pool with a transaction still open.
- A batch job processes too much data inside a single transaction.
- A connection with `autocommit=0` executes a read statement and sits idle without committing or rolling back.
- A query runs for a very long time and has not finished, so the statement-scoped MDL remains active.

Distinguish two cases: a long-running statement can hold locks throughout execution; a transaction that has finished its statement but has not ended can continue holding locks afterward. The second case is often harder to spot because `PROCESSLIST_INFO` may be empty while the transaction still exists.

## 6. Does Online DDL Eliminate MDL?

No. Online DDL algorithms reduce the duration or degree of DML blocking for supported operations, but that does not mean DDL requires no metadata coordination.

In MySQL, options such as `ALGORITHM=INSTANT`, `ALGORITHM=INPLACE`, `ALGORITHM=COPY`, and `LOCK=NONE` describe the execution method or the level of concurrent access allowed. Availability depends on the version, alteration type, storage engine, and table structure.

- `ALGORITHM=INSTANT` can modify certain metadata without rebuilding the entire table data. Even so, the statement still needs to acquire the appropriate MDL and may have to wait for older transactions.
- `ALGORITHM=INPLACE` allows some operations to execute in place and can support concurrent DML. Each operation still has lock requirements in specific phases.
- `ALGORITHM=COPY` typically creates and copies data into a new structure, so duration and impact can be larger.
- `LOCK=NONE` requires the operation to support concurrent reads and writes during the applicable phase. It does not mean no MDL is needed in any phase.

The following example works only if the MySQL version and alteration type support those options:

```sql
ALTER TABLE orders
ADD COLUMN source VARCHAR(30),
ALGORITHM=INPLACE,
LOCK=NONE;
```

If the combination of algorithm and lock level is unsupported, MySQL may reject the statement. Check the documentation for your exact version and test on an equivalent table structure before deploying. In particular, even instant DDL can stall waiting for MDL held by an old open transaction.

Many DDL statements in MySQL also cause an implicit commit. Therefore, do not place DDL in the middle of a sequence of DML operations assuming the entire sequence can roll back as a normal transaction. Verify the commit behavior of specific statements in the MySQL documentation.

## 7. Distinguishing MDL Waits from Row-Lock Waits

Both wait types can appear simultaneously, but require different diagnostic data sources.

| Indicator | Metadata Lock Wait | InnoDB Row-Lock Wait |
|---|---|---|
| Contended object | Table or object metadata | InnoDB record, lock range, or data resource |
| Common cause | DDL needs an incompatible lock mode with sessions using the table | Two transactions conflict during locking reads or data updates |
| Process list state | May show `Waiting for table metadata lock` | May show an InnoDB lock wait state or other waiting state |
| Primary diagnostic sources | `performance_schema.metadata_locks`, `sys.schema_table_lock_waits` | `performance_schema.data_locks`, `performance_schema.data_lock_waits`, `information_schema.innodb_trx` |
| Typical resolution | End the transaction holding MDL or handle the waiting DDL | Handle the transaction holding row locks, reduce data contention, or change access order |

`innodb_lock_wait_timeout` governs InnoDB lock wait duration; it is not the primary variable for bounding MDL wait duration. For metadata locks, MySQL provides `lock_wait_timeout`. Confusing these two variables can cause timeout tuning to target the wrong type of wait.

## 8. Investigating Waiting MDLs in MySQL

### Step 1: Find the waiting session

```sql
SHOW FULL PROCESSLIST;
```

Look for sessions with the state `Waiting for table metadata lock`. Record the connection ID, wait duration, database, SQL statement, and host of that session. The waiting SQL statement is often DDL, though you should verify rather than assume.

### Step 2: Inspect held or waiting MDLs

MySQL provides `performance_schema.metadata_locks` to inspect MDL requests. The following query filters pending locks and locks on the table under investigation:

```sql
SELECT
    t.PROCESSLIST_ID AS connection_id,
    t.PROCESSLIST_USER AS user_name,
    t.PROCESSLIST_HOST AS host_name,
    t.PROCESSLIST_DB AS database_name,
    t.PROCESSLIST_TIME AS process_time_seconds,
    t.PROCESSLIST_STATE AS process_state,
    ml.OBJECT_TYPE,
    ml.OBJECT_SCHEMA,
    ml.OBJECT_NAME,
    ml.LOCK_TYPE,
    ml.LOCK_DURATION,
    ml.LOCK_STATUS,
    t.PROCESSLIST_INFO AS current_sql
FROM performance_schema.metadata_locks AS ml
LEFT JOIN performance_schema.threads AS t
    ON t.THREAD_ID = ml.OWNER_THREAD_ID
WHERE ml.LOCK_STATUS = 'PENDING'
   OR (
       ml.OBJECT_SCHEMA = 'appdb'
       AND ml.OBJECT_NAME = 'orders'
   )
ORDER BY
    ml.LOCK_STATUS,
    t.PROCESSLIST_TIME DESC;
```

Replace `appdb` and `orders` with the actual schema and table. `PENDING` is a waiting request; `GRANTED` is a granted lock. Compare rows on the same object to find the session holding a lock incompatible with the waiting session. The `PROCESSLIST_INFO` column may be `NULL` if the connection is idle; that does not prove the transaction has ended.

### Step 3: Find long-open transactions

```sql
SELECT
    trx_id,
    trx_mysql_thread_id AS connection_id,
    trx_started,
    TIMESTAMPDIFF(SECOND, trx_started, NOW()) AS transaction_age_seconds,
    trx_state,
    trx_rows_locked,
    trx_rows_modified,
    trx_query
FROM information_schema.innodb_trx
ORDER BY trx_started;
```

Cross-reference `connection_id` with the process list and `performance_schema.threads`. A transaction with an empty `trx_query` can still be open and holding MDL. Transaction open duration is often more meaningful than the runtime of the last SQL statement.

### Step 4: Use summary views if available

On systems with the MySQL `sys` schema installed and required instrumentation enabled, the following view helps inspect relationships between waiting and blocking sessions:

```sql
SELECT *
FROM sys.schema_table_lock_waits;
```

This view is useful for quickly locating `waiting` and `blocking` threads, object names, and lock details. If the view does not exist or returns no data, fall back to `performance_schema.metadata_locks` and check Performance Schema configuration, permissions, and server version.

## 9. How to Reduce Risk and Handle Incidents

### Design Short Transactions

- Open a transaction right before the group of data operations requiring consistency.
- Commit or roll back immediately after completing that group of operations.
- Do not hold a transaction open while making network service calls, sending notifications, waiting for users, or doing work that does not need database atomicity.
- Set reasonable timeouts for processing steps and ensure every error branch rolls back or closes the transaction.
- For large batches, consider splitting into small batches with clear commit boundaries while evaluating business consistency requirements.

### Prepare DDL Properly

- Check for long-open transactions before running a migration.
- Run DDL during a window when you can monitor and intervene if needed.
- Verify that the DDL algorithm and lock level are supported by your exact version, engine, and table structure.
- Set an appropriate metadata lock wait timeout for the migration session so a DDL does not sit waiting unexpectedly long.
- Track both MDL wait time and DDL execution time; they are two separate intervals.

For example, you can limit the MDL wait duration specifically for the migration connection:

```sql
SET SESSION lock_wait_timeout = 10;

ALTER TABLE orders
ADD COLUMN source VARCHAR(30);
```

The value above is only an example. Choose a timeout matching your deployment window and how the system handles failed migrations. The timeout limits how long this session waits for the lock; it does not automatically release the transaction holding the lock.

### Roll Out Schema Changes in Multiple Steps

For high-impact changes, the **expand-and-contract** pattern allows the application and schema to transition gradually:

1. **Expand:** add the new structure in a way compatible with the currently running application version, such as adding a nullable column.
2. **Deploy:** deploy application code capable of working with both old and new structures.
3. **Backfill:** update data in small batches, monitoring load and transaction duration.
4. **Switch:** shift read/write flows to the new structure once data is ready.
5. **Contract:** in a separate deployment, remove the old column or structure once no application version depends on it anymore.

This approach does not eliminate MDL. It reduces the scope of change performed at once and avoids coupling a risky migration with a long-running data transaction.

### Choose Actions Carefully When Blocked

When detecting DDL waiting on MDL, identify the lock-holding session, business owner, and transaction state before intervening. If the lock-holding session is a legitimate application flow, prefer letting the application finish the transaction or coordinating with the service owner. If you need to cancel a waiting DDL, `KILL QUERY <connection_id>` can cancel the waiting session's statement. If you need to terminate the lock-holding session, `KILL CONNECTION <connection_id>` closes the connection and forces the transaction to roll back; rollback can take time.

Do not pick a connection ID solely based on runtime or `Sleep` state. Cross-reference the locked object, `LOCK_STATUS`, transaction start time, and rollback impact. Killing the wrong session can discard uncommitted work or trigger heavy rollback load.

## 10. Checklist When a DDL Command Hangs

1. Confirm whether the process list shows a session in `Waiting for table metadata lock`.
2. Identify the schema, table, and waiting DDL statement.
3. Query `performance_schema.metadata_locks` to find `PENDING` requests and `GRANTED` MDLs on the same object.
4. Cross-reference threads with `information_schema.innodb_trx` to find long-open transactions, including idle ones.
5. Identify the owner of the lock-holding session and why the transaction has not ended.
6. Choose a controlled action: wait for commit, ask the application to close the transaction, cancel the waiting DDL, or terminate the blocking session after assessing rollback cost.
7. After resolution, verify the DDL completed, downstream queries cleared, and no transactions remain orphaned.

## 11. Self-Check

**A `SELECT` statement has already finished inside an explicit transaction. Why does `ALTER TABLE` in another session still have to wait?**

Because the reading session's transaction has not ended. MDL can be held until `COMMIT` or `ROLLBACK`, even after the `SELECT` has returned results and locked no rows.

**Why do new queries sometimes get blocked as well while a DDL is waiting?**

The DDL request requires a stronger lock mode and can take priority in the queue. New requests on the same object may queue behind the waiting request, creating a cascading pileup.

**Does `LOCK=NONE` guarantee DDL will not wait for metadata locks?**

No. That option requests the level of concurrent access supported during the applicable phase. DDL still requires metadata coordination and can wait on older transactions.

**Should you check `innodb_lock_wait_timeout` or `lock_wait_timeout` when DDL waits on MDL?**

`lock_wait_timeout` is the variable governing metadata lock wait duration. `innodb_lock_wait_timeout` governs InnoDB lock wait duration, typically for data locks.

**Can a connection in the `Sleep` state hold MDL?**

Yes. If the connection is inside an uncommitted or un-rolled-back transaction, it may not be executing any SQL statement yet still hold previously acquired MDLs.

When analyzing a DDL incident, trace three facts: **which object is locked, which session holds the lock, and when that transaction ends**. Those three facts separate a genuinely slow DDL from a DDL merely waiting for an old transaction to release metadata.
