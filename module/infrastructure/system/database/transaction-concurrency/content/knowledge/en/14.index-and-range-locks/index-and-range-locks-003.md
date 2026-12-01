# Range Locks, Gap Locks, Next-Key Locks, and Predicate Locks: Distinguishing Their Goals

When a transaction queries data by condition, locking the rows already found is sometimes still not enough to protect the result. Another transaction can insert a new row satisfying the condition while the first transaction is running. That new row is called a **phantom row**, and the phenomenon where the result set changes due to concurrent operations is called a **phantom read**.

Database management systems use several mechanisms to protect data ranges or query predicates: **range locks**, **gap locks**, **next-key locks**, and **predicate locks**. They are related but not synonymous. A range lock describes protecting an interval of keys; a gap lock protects the empty space between index keys; a next-key lock combines an index record with the gap immediately preceding it; and a predicate lock represents the logical condition a transaction has read.

The key distinction lies in **the protection target** and **the implementation**. One mechanism may block an insert immediately; another only records dependencies to detect non-serializable schedules and then aborts a transaction. The same goal of preventing phantoms can be achieved with different techniques depending on the DBMS and isolation level.

## 1. The Phantom Problem: Locking Existing Rows Is Not Enough

Suppose the `employee` table has an index on the `salary` column, and T1 needs to read all employees with salaries from 80 up to (not including) 100:

```sql
SELECT employee_id, salary
FROM employee
WHERE salary >= 80
  AND salary < 100;
```

At the time T1 reads, the result has two rows:

| employee_id | salary |
|---:|---:|
| 10 | 82 |
| 25 | 95 |

While T1 is still running, T2 inserts a new employee with `salary = 90` and commits. If T1 re-runs the query and sees the new row, the result set has changed even though the original rows were not modified.

```text
T1: SELECT salary >= 80 AND salary < 100
    Result: 82, 95
          |
          | T2 INSERT salary = 90; COMMIT
          v
T1: re-runs the same condition
    Result: 82, 90, 95
```

An `S` lock on the two rows 82 and 95 only protects those two existing rows. It does not necessarily prevent T2 from creating a new row whose index key falls between them. To keep the predicate-matched dataset stable, the system must protect the entire range where new rows could appear or track dependencies on the query condition.

Phantoms are especially important when a query checks a business rule, for example:

- No meeting room booking overlaps with the requested time slot.
- No open order exists for the same customer ID and transaction type.
- The number of matching records has not exceeded a limit.
- No other employee currently holds a unique role.

If only found rows are locked, another transaction can insert a new row that invalidates the initial check.

## 2. Key Ranges and the Role of Indexes

Range/gap/next-key mechanisms typically rely on the ordering of index keys. Imagine a B-tree index with values:

```text
10 -------- 20 -------- 30 -------- 40
```

Between two existing keys lie logical gaps:

```text
(-∞, 10) | (10, 20) | (20, 30) | (30, 40) | (40, +∞)
```

A new row with key value 25 will be inserted into the interval `(20, 30)`. If transaction T1 needs to protect an index condition covering this interval, the DBMS must have a way to prevent or detect the insertion of 25.

In practice, ranges are defined by index keys, not necessarily by the display order of a single column. With a composite index `(tenant_id, salary)`, key order is lexicographical across both components. Query predicates, collation, data types, index column order, and the execution plan all affect the scope that can be protected.

Indexes are critical because they provide an ordered structure for the DBMS to define boundaries. Without a suitable index, the DBMS may have to scan a wider scope or lock at a coarser granularity. The same logical query with different execution plans can produce different lock footprints.

## 3. Range Lock — Locking a Key Range

**Range lock** is a general term for protecting an interval of key values in order to coordinate read/update operations with inserts or key modifications falling inside that interval.

In SQL Server, the specific concept commonly encountered is the **key-range lock**. When running at the `SERIALIZABLE` isolation level, SQL Server can lock intervals in an index to prevent other transactions from inserting new keys satisfying the query predicate until the transaction ends.

For example:

```sql
SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;
BEGIN TRANSACTION;

SELECT employee_id, salary
FROM dbo.Employee
WHERE salary >= 80
  AND salary < 100;

-- T1 continues processing before ending the transaction.
COMMIT;
```

If there is a suitable index on `salary`, SQL Server can use key-range locks to protect the relevant range. Another transaction trying to insert an employee with `salary = 90` may have to wait until T1 finishes.

A range lock is not a single lock mode with an identical definition across all DBMSs. It is an umbrella term for locking a key region; each product has its own representation, mode names, boundaries, and checking algorithms. In SQL Server, a key-range lock can combine a range-lock component with a lock on the index key itself.

### 3.1. Some Key-Range Lock Modes in SQL Server

SQL Server has the following common key-range modes:

| Mode | General meaning |
|---|---|
| `RangeS-S` | Shared lock on the range and shared lock on the associated index key |
| `RangeS-U` | Shared lock on the range, using an update component on the index key |
| `RangeI-N` | Range check lock during insert; the lock component on the index key is null |
| `RangeX-X` | Exclusive lock on the range and exclusive lock on the associated index key |

These modes interact with other locks in the lock manager. You should not assume a query always acquires one fixed mode: the actual mode depends on the operation, isolation level, query plan, and contention state.

### 3.2. Goal of a Range Lock

A range lock protects **an interval in index key space**. Thereby, the system can prevent a new key from appearing within a region that has already been read or updated, preserving query semantics inside a transaction under the appropriate isolation level.

Range locks are frequently discussed in SQL Server, though the idea of protecting key ranges also appears in other mechanisms. Do not equate the term range lock with InnoDB's gap lock or predicate locks in SSI-based systems.

## 4. Gap Lock — Locking the Empty Space Between Index Keys

A **gap lock** protects the empty space between existing index key values. Its primary goal is to prevent another transaction from inserting a new record into that gap while the lock remains in effect.

Suppose an index has two consecutive keys 20 and 30. A gap lock on `(20, 30)` protects the space between the two keys:

```text
Index key:       20                         30
                  |--------------------------|
Gap lock:             (20, 30)
                       blocks inserting 25
```

If T1 holds a gap lock on `(20, 30)`, T2 cannot insert a row with index key 25 until the lock is released or the transaction ends according to the DBMS's rules.

A gap lock does not necessarily lock the two bounding records like a pair of regular data locks. It targets the gap where a new key could be inserted. This distinguishes it from a record lock, which only protects an existing record.

### 4.1. Gap Locks in MySQL InnoDB

InnoDB uses gap locks during certain index searches and scans, particularly when range protection is needed at the `REPEATABLE READ` isolation level. A locking statement such as `SELECT ... FOR UPDATE` can place locks on index records and gaps associated with the range scan.

For example:

```sql
-- Assume InnoDB and REPEATABLE READ.
START TRANSACTION;

SELECT *
FROM employee
WHERE salary > 20
  AND salary < 30
FOR UPDATE;

-- T1 continues processing; other transactions may be blocked
-- when inserting an index key inside the protected range.
COMMIT;
```

Exact behavior depends on the index used, query boundaries, and isolation level. In particular, do not assume every `SELECT` creates gap locks. A normal InnoDB consistent read typically uses MVCC to read a snapshot and does not place gap locks the way a locking read does.

In `READ COMMITTED`, InnoDB generally disables gap locking for normal searches/scans, except in certain cases needed to protect foreign-key checks and duplicate-key checks. Therefore, the same statement can exhibit different insert-blocking behavior when the isolation level changes.

### 4.2. Gap Locks and Insert Intention Locks

InnoDB also has an **insert intention lock**. This is a lock signal indicating that a transaction is preparing to insert at a position inside a gap. It coordinates concurrent inserts into the same interval; inserts at different positions within the same gap do not necessarily block each other, as long as they do not conflict with a held gap/next-key lock.

An insert intention lock is not a gap lock in the sense of long-lived gap protection. It is a lock used to express insertion intent and check for conflicts against locks protecting the gap.

## 5. Next-Key Lock — Locking a Record and the Gap Before It

A **next-key lock** is a mechanism specific to InnoDB. It combines:

1. A record lock on an index record.
2. A gap lock on the empty space immediately preceding that record in index order.

If two consecutive index keys are 20 and 30, the next-key lock associated with key 30 can be understood as protecting the interval `(20, 30]`: the gap after 20 up to 30, plus the record with key 30 itself.

```text
Index:       20                         30                         40
             |--------------------------|--------------------------|
Next-key:        (20, 30]                  (30, 40]
                 gap + record 30          gap + record 40
```

Because the lock covers both the record and the preceding gap, a next-key lock can simultaneously prevent modifying/deleting the existing record and prevent inserting a new key into the space before it. This is how InnoDB protects range scans from phantoms when locking is required.

### 5.1. Example with a Sequence of Keys

Suppose an index has values `10`, `20`, `30`. A next-key lock attached to record 20 protects the interval `(10, 20]`:

- T2 cannot insert value 15 into gap `(10, 20)` while the gap lock is active.
- T2 also cannot update/delete record 20 in a way that conflicts with the record lock.
- Record 10 is not inside this `(10, 20]` next-key lock; it belongs to another next-key scope if locked.

InnoDB also uses a `supremum` pseudo-record to represent the position after the largest key on an index page/range. Thus, a range scan at the end of an index can also lock the gap above the highest value. Check the index scan and actual lock diagnostics for the exact footprint.

### 5.2. Relationship Between Gap Locks and Next-Key Locks

| Mechanism | Protected target | Typical effect |
|---|---|---|
| Record lock | An existing index record | Prevents conflicting operations on that record |
| Gap lock | Empty space between index keys | Prevents inserting a new key into the gap |
| Next-key lock | Current record and the gap immediately before it | Protects both the record and the insertion region right before it |

A next-key lock can be viewed as a composite of record lock + gap lock in InnoDB's model. A pure gap lock does not automatically mean the records at both ends of the interval are locked in the same way.

## 6. Predicate Lock — Locking a Logical Condition

A **predicate lock** describes the logical scope that a query has read. Rather than only saying "lock row 10" or "lock index interval `(20, 30)`", it expresses that the transaction depends on a condition such as:

```sql
WHERE salary >= 80 AND salary < 100
```

The goal is to detect or prevent operations that alter the predicate's result set, including inserting a new row that satisfies the condition. Hence, a predicate lock can protect even rows that did not exist at the time of the query.

Predicate locking is a logical-level concept. One DBMS may implement this goal using range locks on an index; another DBMS may track read-write conflicts via metadata without blocking writers at the moment of write.

### 6.1. Predicate Locks and Serializable Snapshot Isolation in PostgreSQL

PostgreSQL uses Serializable Snapshot Isolation (SSI) to provide the `SERIALIZABLE` isolation level on top of MVCC. The system tracks read-write dependencies that could make a transaction schedule non-serializable. These tracking markers are commonly called predicate locks or `SIReadLock`.

Important point: PostgreSQL's `SIREAD` predicate lock **does not act like a conventional blocking lock**. A writing transaction can continue modifying data; PostgreSQL records dependency relationships and can abort a transaction with a serialization error if it detects a dangerous conflict structure.

For example:

```sql
BEGIN TRANSACTION ISOLATION LEVEL SERIALIZABLE;

SELECT employee_id, salary
FROM employee
WHERE salary >= 80
  AND salary < 100;

-- Another transaction can INSERT a row matching the predicate.
-- PostgreSQL tracks read-write conflicts and may abort a
-- transaction if the schedule is no longer guaranteed serializable.

COMMIT;
```

The application must be ready to handle serialization errors and retry the entire transaction when appropriate. Do not expect T2 to always block immediately at the `INSERT` statement simply because T1 holds a predicate lock. This behavior differs from a gap/next-key lock aimed at blocking inserts within an interval.

PostgreSQL can place SIREAD locks at the tuple, page, or relation level depending on the query plan and predicate-lock management. Tracking granularity can be promoted to a coarser level to control memory overhead; coarser tracking can increase the number of detected conflicts and aborts.

### 6.2. A Predicate Lock Is Not Necessarily a Physical Lock on Every Value

A predicate is a logical condition that can describe a very large or infinite set of possible values. A DBMS does not necessarily create a separate lock entry for every value in that set. It can use indexes, ranges, pages, tables, or dependency-tracking structures to represent the condition.

Therefore, when reading a DBMS's documentation, determine whether "predicate lock" refers to:

- An actual blocking lock on a corresponding range or object.
- Metadata recording that a transaction read a predicate for dependency detection.
- A general mechanism in serializability theory, not yet tied to a specific implementation.

## 7. Comparing the Four Concepts by Goal

| Concept | Protected target | Primary goal | How inserts that might match the condition are handled |
|---|---|---|---|
| Range/key-range lock | A key interval in an index | Protect a key scope and prevent phantoms by coordinating operations in the interval | Usually blocked if the insert request conflicts with the range lock |
| Gap lock | Empty space between index keys | Prevent creating new keys in the gap | Inserts into the gap must wait or fail per locking rules |
| Next-key lock | An index record plus the gap immediately before it | Combine protecting an existing record and the insertion space before it | Inserts into the gap are blocked; conflicting operations on the record are also blocked |
| Predicate lock | The query's logical condition | Protect predicate correctness/serializability, including non-existent rows | May be blocked or merely recorded as a dependency; depends on implementation |

Several key differences:

- Range locks and gap locks both concern intervals, but "range lock" is a broader term that can include locking keys in the range; "gap lock" emphasizes the empty space between keys.
- Next-key lock is a specific InnoDB combination consisting of a record and the gap before that record.
- Predicate lock refers to a logical condition. One system may use range locks to implement predicate protection, whereas predicate locks in PostgreSQL SSI are a dependency-tracking mechanism that does not block writers the way gap locks do.
- All four concepts relate to phantoms or serializability, which does not mean they share the same modes, hold durations, or waiting behavior.

## 8. Same Query, Different DBMS Protections

Suppose T1 reads employees with `salary` in `[80, 100)` and T2 wants to insert `salary = 90`.

### 8.1. SQL Server: Key-Range Lock

Under `SERIALIZABLE`, SQL Server can acquire key-range locks on the index interval matching the predicate. T2 may have to wait when inserting a key inside the protected range.

```sql
SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;
BEGIN TRANSACTION;

SELECT employee_id, salary
FROM dbo.Employee
WHERE salary >= 80 AND salary < 100;

-- Keep transaction open to observe lock scope.
COMMIT;
```

If the `HOLDLOCK` hint is needed, understand that it requests semantics equivalent to `SERIALIZABLE` for that table reference. Actual locks depend on indexes and the execution plan.

### 8.2. MySQL InnoDB: Gap/Next-Key Lock

In locking range scans under `REPEATABLE READ`, InnoDB can place next-key locks on index entries and associated gaps. T2 inserting a key inside a protected gap may have to wait.

```sql
SET TRANSACTION ISOLATION LEVEL REPEATABLE READ;
START TRANSACTION;

SELECT employee_id, salary
FROM employee
WHERE salary >= 80 AND salary < 100
FOR UPDATE;

-- T1 holds locks until COMMIT or ROLLBACK.
COMMIT;
```

Remember that locking reads and normal consistent reads behave differently. `FOR UPDATE` requests locks; a plain `SELECT` in InnoDB typically reads a snapshot via MVCC. `READ COMMITTED` also changes gap-lock usage for most normal searches/scans.

### 8.3. PostgreSQL: Predicate Tracking in SSI

Under `SERIALIZABLE`, PostgreSQL tracks predicate reads with SIREAD locks and checks read-write dependencies. T2 can execute the insert; if concurrent transactions create a non-serializable structure, one transaction may be aborted with a serialization error.

```sql
BEGIN TRANSACTION ISOLATION LEVEL SERIALIZABLE;

SELECT employee_id, salary
FROM employee
WHERE salary >= 80 AND salary < 100;

-- COMMIT may fail with a serialization failure
-- if concurrent transactions create a dangerous conflict.
COMMIT;
```

This is an important practical difference: SQL Server key-range locks and InnoDB gap/next-key locks generally coordinate inserts by blocking; PostgreSQL SSI may let writers proceed and then detect conflicts and abort a transaction. Both approaches aim to guarantee the required isolation semantics, but the application experience under contention differs.

## 9. Isolation Level Determines When Range Protection Is Needed

Lock scope and timing depend on the isolation level and statement type.

| Isolation level / read mode | Typical goal or behavior |
|---|---|
| Read Committed | Each statement may see a new snapshot; phantoms can appear between statements |
| MVCC-based Repeatable Read | Can maintain a stable snapshot, though phantom/anomaly protection depends on the DBMS |
| Serializable using range locking | Protects ranges so inserts/updates cannot break predicates already read |
| Serializable using SSI | Tracks dependencies and aborts a transaction if the schedule risks being non-serializable |

You cannot infer from the name `REPEATABLE READ` alone that every DBMS uses next-key locks or blocks all phantoms. For example, InnoDB and PostgreSQL use different mechanisms despite both supporting this isolation level name.

## 10. Indexes and Query Plans Affect the Lock Footprint

Range/gap/next-key locks typically rely on indexes to define intervals. Consider the query:

```sql
SELECT *
FROM orders
WHERE tenant_id = 7
  AND order_no >= 1000
  AND order_no < 2000;
```

With a composite index `(tenant_id, order_no)`, the DBMS can seek a contiguous range starting with `tenant_id = 7` and bounded by `order_no`. With only an index on `order_no`, the lock scope and number of scanned rows may differ. Without a suitable index, the DBMS may scan much more data and lock a wider scope than expected.

Points to check:

- Does the column order in the composite index match the filter conditions?
- Do the conditions form a contiguous range in index order?
- Are there data-type conversions, functions, or collations changing index usability?
- Does the execution plan use an index seek/range scan or a table scan?
- Does the DBMS lock secondary index keys, clustered/heap records, or both?
- Is lock scope escalated or widened when too many entries are scanned?

Predicate locks are also affected by the execution plan in their physical representation. For instance, PostgreSQL can track at the tuple, page, or relation level. When tracking granularity is coarser, the system may detect conservative extra conflicts even when concurrent transactions actually touch different subsets of data.

## 11. Impact on Performance and Deadlocks

Range-protecting locks prevent phantoms but can reduce concurrency. A gap lock over a wide interval can block many inserts even though those rows did not exist when the query began. A next-key lock also protects the associated record and can block conflicting updates/deletes.

Common impacts:

- **Lock waits:** a transaction inserting or updating a key inside the range must wait for the transaction holding the lock.
- **Deadlocks:** two transactions hold different ranges and then request each other's range/record in opposite orders.
- **Serialization aborts:** under non-blocking SSI, multiple transactions can run concurrently, but one is aborted when the system detects a dangerous dependency structure.
- **Reduced throughput:** the wider the lock scope, the more independent operations may be affected.
- **Tracking overhead:** predicate/range tracking requires metadata, conflict checks, and cleanup when transactions end.

Ways to reduce contention:

1. Create appropriate indexes so the DBMS can bound narrow ranges.
2. Keep transactions short; avoid external service calls or waiting on user input while holding range locks.
3. Access multiple ranges in a consistent order to reduce deadlocks.
4. Use an isolation level that matches the actual business rule; do not arbitrarily raise every query to `SERIALIZABLE`.
5. Implement retries for serialization failures and deadlocks with bounded attempts and backoff.
6. Measure lock waits, deadlocks, serialization aborts, and transaction durations under realistic workloads.

Do not lower the isolation level merely to eliminate lock waits if doing so removes phantom protection required by business rules. First identify which data invariants must hold.

## 12. Common Confusions

**Gap lock and next-key lock are the same thing.** Incorrect. A gap lock protects empty space; InnoDB's next-key lock combines the gap preceding an index record with that record itself.

**Range locks only lock rows already in the result.** Incorrect. A range lock aims to protect a key range, including positions where new rows matching the predicate could be inserted.

**Predicate locks always block INSERT statements.** Incorrect. Implementation depends on the DBMS. PostgreSQL's SIREAD predicate locks serve dependency tracking and do not block writers like traditional gap locks.

**Every SELECT places gap locks.** Incorrect. In InnoDB, normal consistent reads use MVCC; locking reads and write operations are what can place record/gap/next-key locks depending on isolation level and query plan.

**REPEATABLE READ behaves identically across all DBMSs.** Incorrect. Phantom and anomaly protections differ by DBMS. Check specific product documentation.

**Having an index guarantees locking only the exact predicate range.** Incorrect. Actual scope also depends on index structure, query predicates, the execution plan, and how the DBMS acquires locks.

**Predicate lock is just another name for next-key lock.** Incorrect. A predicate lock represents a logical condition; a next-key lock is a specific physical mechanism in InnoDB.

## 13. How to Diagnose a Blocked or Aborted Query

When a transaction cannot insert/update or hits a serialization failure, identify which mechanism is protecting the range:

1. Identify the DBMS, version, and isolation level of each transaction.
2. Check whether the query uses a locking read, `SERIALIZABLE`, `HOLDLOCK`, or similar hints.
3. Read the execution plan to identify the index and key range scanned.
4. Check whether held locks are record, gap, next-key, key-range, or predicate/SIREAD locks.
5. Identify which transaction holds the lock, which requests the insert/update, and the involved resource/index key.
6. For PostgreSQL SSI, inspect serialization failures and transactions with read-write dependencies; do not look only for a lock wait since writers may not block.
7. For InnoDB, inspect lock-wait/deadlock reports to distinguish record locks, gap locks, and next-key locks.
8. For SQL Server, inspect the key-range lock mode and index key protected by the lock manager.
9. Check whether transactions hold locks too long, scan too wide a range, or access indexes in inconsistent orders.
10. Only change isolation/indexes/locking hints after clearly identifying the invariant to protect and the impact on other transactions.

## 14. Summary of Each Mechanism's Goal

When analyzing range locks, start with the question "What is the DBMS protecting?":

- If it protects an interval in index key order, think of a **range/key-range lock**.
- If it only protects empty space where a new key can be inserted, that is a **gap lock**.
- If it protects both an index record and the gap immediately preceding it under InnoDB's mechanism, that is a **next-key lock**.
- If it protects a logical condition a query read, including rows that might appear later, that is **predicate protection**; its implementation may be blocking locks or dependency tracking.

These mechanisms all address the phantom problem and range-query correctness, but they differ in protected target, conflict-detection timing, and how competing transactions are handled. Understanding the differences helps read lock reports accurately, design suitable indexes, and choose the right isolation level for business requirements.
