# ORDER BY, LIMIT, and Lock Scope Requiring Empirical Verification

A query with `ORDER BY` and `LIMIT` typically returns a small result set. However, the number of rows returned does not tell you exactly how many records the database had to read and lock during execution. The lock scope depends on the chosen index, scan order, filter predicates, isolation level, and how the storage engine executes locking reads.

In MySQL InnoDB, `SELECT ... FOR UPDATE` can lock the scanned index records and the corresponding clustered index records. When scanning an index range under `REPEATABLE READ`, InnoDB can also use next-key locks to protect the gaps between records. Consequently, `LIMIT 10` is not a guarantee that only 10 records or 10 lock ranges are affected.

To know the actual lock scope, inspect the execution plan, examine active locks in `performance_schema.data_locks`, and test contention with another transaction. This article focuses on MySQL InnoDB; other database systems have different locking models and diagnostic tools.

## 1. ORDER BY and LIMIT Describe the Result, Not the Lock Scope

Suppose the system has a `jobs` table containing tasks for workers to claim:

```sql
CREATE TABLE jobs (
    id BIGINT PRIMARY KEY,
    status VARCHAR(20) NOT NULL,
    priority INT NOT NULL,
    created_at DATETIME(6) NOT NULL,
    KEY ix_jobs_claim (status, priority, id)
) ENGINE = InnoDB;
```

A worker wants to claim 10 jobs in `READY` status, highest priority first:

```sql
START TRANSACTION;

SELECT id, priority, created_at
FROM jobs
WHERE status = 'READY'
ORDER BY priority, id
LIMIT 10
FOR UPDATE;

-- Update status of the claimed ids.
-- COMMIT after the claim operation finishes.
```

`ORDER BY priority, id` specifies the result order. `LIMIT 10` caps the number of returned rows. `FOR UPDATE` requests locks on the records required for the locking read until the transaction ends.

In InnoDB, locking reads only take effect inside a transaction; if `autocommit` is enabled and the statement runs standalone outside an explicit transaction, `FOR UPDATE` does not hold locks for a subsequent processing step. Use `START TRANSACTION`/`BEGIN` or disable autocommit for the unit of work needing locks, then end with `COMMIT` or `ROLLBACK`.

These three clauses play distinct roles:

- `ORDER BY` determines the logical order of result rows.
- `LIMIT` bounds the number of result rows.
- `FOR UPDATE` asks the database to lock accessed data according to the execution plan and storage-engine rules.

If the database can read directly in order from an index, it may stop scanning once it finds enough matching rows. If it must take another access path and sort afterward, it may have to examine many more candidates before determining the first 10 rows. Inspect the execution plan and actual locks to know what happens in your specific case.

## 2. Indexes Determine the Scan Path

The index `ix_jobs_claim (status, priority, id)` fits the query because:

1. `status` is filtered by an equality condition (`status = 'READY'`).
2. After fixing `status`, subsequent entries are sorted by `priority` then `id`.
3. The database can traverse entries in the requested order and stop once it finds enough matching rows, if the execution plan picks that scan path.

Column order in a composite index matters. For a query filtering on a single `status` value and sorting by `priority, id`, the index `(status, priority, id)` is usually more useful than `(priority, id)` because it can bound the scan region starting from `status`.

Compare the two definitions:

```sql
-- Supports filtering by status first, then reading in priority order.
CREATE INDEX ix_jobs_claim
ON jobs (status, priority, id);

-- May have to scan across many priorities before filtering status.
CREATE INDEX ix_jobs_priority
ON jobs (priority, id);
```

The second index can still assist `ORDER BY`, but if `READY` rows are sparse among many other statuses, the engine may have to traverse many entries before collecting 10 matching rows. Exact columns and ordering should be based on workload, data distribution, and the execution plan.

### Adding a Tie-Breaker Column for Deterministic Ordering

If you only write:

```sql
ORDER BY priority
LIMIT 10
```

then multiple rows sharing the same priority have no deterministic order among them. Subsequent runs may return a different subset when the execution plan or data changes. Add a unique key as a tie-breaker:

```sql
ORDER BY priority, id
LIMIT 10
```

Deterministic ordering makes worker job distribution and scan-scope testing easier to reason about. It also enables `(status, priority, id)` to support the required sort order.

## 3. Why LIMIT Does Not Guarantee Locking Only N Rows

Returned results and scanned index records are two different concepts. A locking read may visit many index records to find rows matching the predicate. InnoDB applies locks based on records visited along the execution path, and with a secondary index can also lock the corresponding clustered index records.

Factors that make the lock scope wider than the number of returned rows include:

- No suitable index exists for the filter predicate or sort order.
- The index supports `ORDER BY` but not efficient filtering, forcing the engine to scan past many non-matching rows.
- Remaining filter conditions are evaluated after reading index entries or after fetching data from the clustered index.
- The lock scope under `REPEATABLE READ` includes next-key locks or gap locks to prevent inserts into the protected range.
- The execution plan changes when statistics, data, or query parameters change.

For example, the following query returns at most 10 rows:

```sql
SELECT id, priority
FROM jobs
WHERE status = 'READY'
  AND priority <= 3
ORDER BY priority, id
LIMIT 10
FOR UPDATE;
```

With `(status, priority, id)` as the index, the search region can be well bounded. With a different index or no suitable index, the engine may have to scan more broadly. The number of rows returned is still at most 10 in both cases, yet the lock footprint can differ substantially.

Do not turn "InnoDB locks scanned records" into a simplistic formula claiming every row the optimizer ever touched definitely remains locked until commit. Predicate pushdown, access type, isolation level, lock type, and execution phase can all influence behavior. Observe `data_locks` in an open transaction and test concurrent operations to verify behavior on your specific MySQL version.

## 4. ORDER BY May Require Filesort

If no index provides the required order, MySQL may use `filesort`. This name does not mean it always writes a file to disk; it is MySQL's name for an extra sorting step.

For example, the query:

```sql
SELECT id, priority
FROM jobs
WHERE status = 'READY'
ORDER BY priority, id
LIMIT 10
FOR UPDATE;
```

can use `ix_jobs_claim` to traverse in order. If that index does not exist or the optimizer chooses another path, the execution plan may show `Using filesort`.

When sorting is required, the database must examine candidates to determine result order. `LIMIT` can help the algorithm reduce how much data it retains or sorts, but it does not automatically turn the access path into a range scan of just 10 records. Especially with locking reads, do not infer lock scope from the final result having only 10 rows.

If a query frequently uses `ORDER BY ... LIMIT`, consider designing a composite index matching the equality predicate and sort order. Then verify the optimizer actually chooses that index in an environment with production-like data and statistics.

## 5. Next-Key Locks and Gap Locks Extend Scope Beyond Records

InnoDB uses record locks to lock an index record. Under `REPEATABLE READ`, a range scan can use **next-key locks**, combining a record lock on an index record with a gap lock on the interval immediately preceding that record. Gap locks protect spaces between keys, preventing other transactions from inserting new keys into the locked region.

For example, suppose an index has keys `10`, `20`, `30`, `40`. A range locking read may lock relevant records and gaps depending on conditions and access path:

```text
... ( -∞, 10 ] ( 10, 20 ] ( 20, 30 ] ( 30, 40 ] ( 40, +∞ )
          ^          ^          ^          ^
       next-key   next-key   next-key   next-key
```

This is a conceptual illustration, not a guarantee that a given query locks all those intervals. Actual scope depends on the scanned range, index used, boundary conditions, and isolation level.

A query using an equality predicate on all columns of a unique index to find a single existing row typically needs only a record lock on that row, without surrounding gap locks. However, if searching by a range, a non-unique prefix, or a non-existent key, gap/next-key locks can appear under `REPEATABLE READ`.

Under `READ COMMITTED`, InnoDB generally disables gap locking for normal searches and index scans; gap locks may still be used for foreign-key checks and duplicate-key checks. Thus, the same query can produce different lock footprints between `READ COMMITTED` and `REPEATABLE READ`.

## 6. Example: Worker Claiming Jobs with ORDER BY, LIMIT, and SKIP LOCKED

A multi-worker queue often wants each worker to claim a batch of jobs without waiting on other workers holding rows. MySQL supports `SKIP LOCKED` for locking reads:

```sql
START TRANSACTION;

SELECT id
FROM jobs
WHERE status = 'READY'
ORDER BY priority, id
LIMIT 10
FOR UPDATE SKIP LOCKED;

-- Use the claimed ids to update status.
UPDATE jobs
SET status = 'RUNNING'
WHERE id IN (101, 102, 103);

COMMIT;
```

The id list in the `UPDATE` statement is just an example; the application must use the exact ids returned by `SELECT`.

`SKIP LOCKED` skips rows locked by other transactions instead of waiting on them. This is useful for queues, though the result is no longer a conventional consistent view of the table: locked rows are omitted. Do not use it for reports requiring complete rows.

`SKIP LOCKED` also does not mean a worker definitely locks exactly 10 index records. To find 10 unlocked rows, the engine may have to step through more entries. If rows at the head of the list are frequently locked, workers may scan deeper into the index. With gap locks or wide access paths, other inserts and updates can still be affected.

A transaction should finish quickly after claiming jobs. Do not keep the transaction open while the worker performs long work outside the database; commit the claimed status first, then process the job and write results in a separate transaction when needed.

## 7. NOWAIT and SKIP LOCKED Do Not Replace Index Design

MySQL provides `NOWAIT` and `SKIP LOCKED` for locking reads:

```sql
-- Return an error immediately if waiting on a row lock is needed.
SELECT id
FROM jobs
WHERE status = 'READY'
ORDER BY priority, id
LIMIT 10
FOR UPDATE NOWAIT;
```

```sql
-- Skip rows that are currently locked.
SELECT id
FROM jobs
WHERE status = 'READY'
ORDER BY priority, id
LIMIT 10
FOR UPDATE SKIP LOCKED;
```

`NOWAIT` helps the application respond quickly when target rows are busy. `SKIP LOCKED` helps workers pick up other rows. Both control behavior when encountering row locks; neither guarantees a small scan range, eliminates gap locks, nor handles other waits such as metadata locks.

If a query must scan hundreds of thousands of index entries to find 10 rows, `SKIP LOCKED` does not fix the access-path problem. Design suitable indexes and predicates, then re-measure.

## 8. Check the Execution Plan Before Inferring the Lock Footprint

Use `EXPLAIN` to see how the optimizer expects to access data:

```sql
EXPLAIN FORMAT=JSON
SELECT id, priority, created_at
FROM jobs
WHERE status = 'READY'
ORDER BY priority, id
LIMIT 10
FOR UPDATE;
```

Fields to pay attention to depending on output format:

- `key`: index the optimizer expects to use.
- `type` or `access_type`: access method such as `range`, `ref`, `eq_ref`, `index`, or `ALL`.
- `rows` and `rows_examined_per_scan`: estimated number of rows the optimizer expects to inspect.
- `filtered`: estimated percentage of rows remaining after filtering.
- `using_filesort` or `Using filesort`: indicates an extra sorting step.
- `attached_condition` and index condition details: which predicates are applied at each stage.

`EXPLAIN` shows the plan and estimates, not proof of the exact locks granted during an actual run. `EXPLAIN ANALYZE` executes the statement to measure actual rows and timing; with a locking read, this can acquire locks and impact data. Use it only in a test environment or a controlled transaction, never casually in production.

After adding or modifying an index, re-run `EXPLAIN` with representative data and parameters. Stale statistics, skewed data distributions, or different parameters can cause the optimizer to select a different access path.

## 9. Observing Actual Locks with Performance Schema

In MySQL 8.0, `performance_schema.data_locks` displays InnoDB data locks currently held or waiting. Example query:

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
  AND OBJECT_NAME = 'jobs'
ORDER BY THREAD_ID, INDEX_NAME, LOCK_DATA;
```

Important columns:

- `OBJECT_NAME`: table holding locks.
- `INDEX_NAME`: index associated with the record lock; may be a secondary index or `PRIMARY`.
- `LOCK_TYPE`: typically `RECORD` or `TABLE`.
- `LOCK_MODE`: lock mode. You may see `X`, `S`, `X,GAP`, `X,REC_NOT_GAP`, or variants depending on lock type and version.
- `LOCK_STATUS`: `GRANTED` if granted, `WAITING` or corresponding wait status if not yet granted depending on version display.
- `LOCK_DATA`: key value or related record info; may not be complete in every case.

With a secondary index, you may see locks on the index used to find rows and locks on the corresponding clustered index. Do not count rows in `data_locks` and treat that as the result row count: one row can generate multiple lock entries and one entry can represent a record/gap range.

### Finding Who Is Waiting on Whom

```sql
SELECT
    REQUESTING_ENGINE_TRANSACTION_ID AS waiting_trx,
    REQUESTING_THREAD_ID AS waiting_thread,
    BLOCKING_ENGINE_TRANSACTION_ID AS blocking_trx,
    BLOCKING_THREAD_ID AS blocking_thread,
    REQUESTING_ENGINE_LOCK_ID,
    BLOCKING_ENGINE_LOCK_ID
FROM performance_schema.data_lock_waits;
```

This view helps identify which transaction is waiting on which transaction. You can join `data_locks` on engine lock id to see the involved object, index, and lock mode.

### Checking InnoDB Status

```sql
SHOW ENGINE INNODB STATUS\G
```

The `TRANSACTIONS` and `LATEST DETECTED DEADLOCK` sections can provide additional details about transactions, lock waits, and deadlocks. This is a point-in-time snapshot when executed; combine it with `data_locks` and `data_lock_waits` to understand the ongoing situation.

Privileges to read Performance Schema may be restricted. Column names, statuses, and display details depend on the MySQL version. Verify the actual schema before embedding monitoring queries into operational tooling.

## 10. Two-Session Experiment to Verify Lock Scope

An execution plan is only part of the evidence. A more direct check is keeping transaction A open and testing potentially conflicting operations from transaction B. Run this in a test database with controlled data.

### Data Setup

```sql
CREATE TABLE jobs_test (
    id BIGINT PRIMARY KEY,
    status VARCHAR(20) NOT NULL,
    priority INT NOT NULL,
    note VARCHAR(100),
    KEY ix_jobs_test (status, priority, id)
) ENGINE = InnoDB;

INSERT INTO jobs_test (id, status, priority, note) VALUES
(1, 'READY', 1, 'a'),
(2, 'READY', 2, 'b'),
(3, 'READY', 3, 'c'),
(4, 'READY', 4, 'd'),
(5, 'READY', 5, 'e'),
(6, 'READY', 6, 'f'),
(7, 'DONE', 1, 'g');
```

### Session A: Acquire Locks and Hold the Transaction

```sql
SET SESSION TRANSACTION ISOLATION LEVEL REPEATABLE READ;
START TRANSACTION;

SELECT id, priority
FROM jobs_test
WHERE status = 'READY'
ORDER BY priority, id
LIMIT 3
FOR UPDATE;

-- Keep transaction open to observe.
```

### Session B: Try Updating Different Rows

Run one statement at a time, recording which runs immediately and which waits:

```sql
-- Row inside the selected top 3.
UPDATE jobs_test SET note = 'locked-row' WHERE id = 2;

-- READY row outside the top 3.
UPDATE jobs_test SET note = 'later-ready' WHERE id = 5;

-- Row with a different status.
UPDATE jobs_test SET note = 'done-row' WHERE id = 7;

-- Insert a key positioned inside the sorted READY region.
INSERT INTO jobs_test (id, status, priority, note)
VALUES (8, 'READY', 2, 'new-row');
```

Do not run all statements inside the same transaction if the first one already blocked; each test case should be controlled separately for clear observation. While Session B is waiting, check `performance_schema.data_locks` and `data_lock_waits` from a third monitoring session.

### Comparing Access Paths and Isolation Levels

Repeat the experiment with variations:

1. Keep index `(status, priority, id)` and confirm the optimizer uses it.
2. Use `IGNORE INDEX (ix_jobs_test)` in the test environment to see how the plan and locks change without a suitable index.
3. Try `READ COMMITTED` instead of `REPEATABLE READ` to observe differences in gap locking.
4. Try `LIMIT 1`, `LIMIT 3`, and `LIMIT 5`.
5. Try `ORDER BY priority, id` versus an ordering not supported by the index.

After each round, end transaction A with `ROLLBACK` or `COMMIT`, verify waiting sessions are released, and only then start the next round. Do not arbitrarily use `KILL` to clean up experiments.

Record the following results:

- Exact SQL and isolation level.
- `EXPLAIN` output and chosen index.
- Relevant rows in `performance_schema.data_locks`.
- Session B operation and whether it ran immediately, waited, or was rejected.
- MySQL version, engine, and relevant configuration.

This experiment demonstrates lock scope in a specific environment. Do not extrapolate results from a small dataset to assert that every production execution plan will behave identically.

## 11. Changes That Can Alter Lock Scope

| Change | What to re-verify |
|---|---|
| Adding or dropping a composite index | Did the optimizer switch from range/ref scan to full scan or filesort? |
| Changing index column order | Do the equality predicate and `ORDER BY` still match an index prefix? |
| Changing the proportion of `READY` rows | Did the number of index entries scanned to find N rows increase? |
| Changing `LIMIT` | Does the scan stop earlier; which gap/record locks are held? |
| Changing isolation level | Did gap/next-key locking change? |
| Adding a secondary filter predicate | Is the predicate applied inside the index or after fetching the row? |
| Skewed data distribution | Do statistics cause the optimizer to choose a different access path? |
| Changing MySQL version | Did optimizer behavior, lock instrumentation, or engine behavior change? |

A schema change intended purely to speed up queries can alter both scan path and lock footprint. Therefore, after adding an index or upgrading MySQL, re-verify critical locking queries.

## 12. Ways to Narrow the Lock Scope

### Design Indexes Around Predicates and Ordering

For queries with equality predicates followed by sort order, consider a composite index of the form:

```text
(equality columns, range/order columns, unique key as tie-breaker)
```

For example `(status, priority, id)` for `status = ? ORDER BY priority, id`. Do not create an index based solely on a single query; weigh write overhead, storage, and other queries.

### Select Only Needed Columns

Avoid `SELECT *` if a worker only needs `id` to claim a job. Smaller projection reduces I/O and can sometimes allow index-only/covering access when appropriate, though do not assume a covering index eliminates all clustered index locks for a locking read.

### Keep Transactions Short

Acquire locks, update status, and commit quickly. Do not hold `FOR UPDATE` while making HTTP calls, processing files, or waiting for workers to complete tasks. A wide lock footprint held briefly can still have an impact, while a long transaction raises conflict probability and wait duration.

### Use SKIP LOCKED Deliberately

For queues, `SKIP LOCKED` can help workers pick other rows instead of waiting. Accept that processing order may skip busy rows and does not guarantee strict FIFO. Monitor rows skipped for too long to avoid starvation.

### Do Not Lower Isolation Level Just to Reduce Locks

`READ COMMITTED` generally reduces gap locks in normal InnoDB range scans, yet alters snapshot and phantom semantics. Choose isolation levels strictly according to business requirements and test the invariants that must be protected.

## 13. Checklist When an ORDER BY LIMIT Query Locks Wider Than Expected

1. Confirm the statement is actually a locking read (`FOR UPDATE` or `FOR SHARE`) and a transaction is open.
2. Record isolation level, autocommit setting, and how long the transaction holds locks.
3. Run `EXPLAIN` to identify index, access type, row estimates, and `Using filesort`.
4. Check whether the index matches equality predicates, ranges, and `ORDER BY` ordering.
5. Check `performance_schema.data_locks` to see locked indexes, lock modes, and keys.
6. Check `data_lock_waits` to identify waiting and blocking sessions.
7. Use a second session to test updating or inserting at positions inside/outside the result region.
8. Repeat with representative data, isolation levels, and actual execution plans.
9. Adjust indexes or queries, then re-verify both performance and lock footprint.
10. Ensure the transaction ends immediately after the locking operation.

## 14. Self-Check

**Does `ORDER BY priority LIMIT 10 FOR UPDATE` guarantee locking only the 10 returned rows?**

No. `LIMIT` bounds the number of result rows. The lock footprint also depends on the scanned index, filter conditions, execution order, isolation level, and related next-key/gap locks.

**Why can index `(status, priority, id)` fit a queue query?**

The `status = ?` predicate fixes the leading column; subsequent columns provide the `priority, id` order. The engine can scan the needed region and order more efficiently if the optimizer selects that index.

**What does `Using filesort` mean when investigating locks?**

It signals MySQL needs an extra sorting step instead of reading results directly in index order. Check candidate counts and actual locks; do not infer lock scope solely from the final row count.

**How does a next-key lock differ from a record lock?**

A record lock protects a single index record. A next-key lock combines a record lock with a gap lock on the interval preceding the record, preventing new keys from being inserted into that interval.

**How can you tell whether a query locks wider than expected?**

Read the execution plan, inspect `performance_schema.data_locks` and `data_lock_waits`, and use a second session to test updates/inserts on related keys in a test transaction.

When evaluating a locking query with `ORDER BY` and `LIMIT`, clearly separate **logical results, physical scan paths, and granted locks**. Only by cross-checking all three against the execution plan and real lock observations can you tell whether limiting results truly narrows the lock scope in your running system.
