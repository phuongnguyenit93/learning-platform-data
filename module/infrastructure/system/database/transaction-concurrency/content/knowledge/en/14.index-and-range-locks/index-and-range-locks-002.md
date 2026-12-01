# Locking Existing Rows vs. Protecting Unoccupied Value Ranges

When a transaction locks a row, the DBMS can prevent other transactions from modifying or deleting that specific row until the lock is released. However, many business rules depend on **a set of rows defined by a query condition**, including rows that do not yet exist.

For example, a transaction checks that there are no orders numbered between `1000` and `1099`, and then creates order `1050`. If another transaction also checks the same range before the first commits, both may see that range as empty. Locking existing rows is not enough to protect this case because there are no rows in the empty range to lock.

To handle this, some concurrency mechanisms protect **key ranges** or track **read predicates**. The DBMS can then prevent another transaction from inserting new values into the protected range, or detect a dangerous dependency and abort one transaction. The implementation differs across database management systems.

## 1. Locking Existing Rows Does Not Protect Rows About to Be Inserted

Suppose the `Orders` table has the following rows:

| order_no | status |
|---:|---|
| 1000 | CLOSED |
| 1020 | OPEN |
| 1100 | OPEN |

Transaction A needs to check and process orders numbered from `1030` to `1090`. There are currently no rows in this range. Transaction B wants to insert order `1050`.

If A only locks rows it found, A cannot lock `1050` because that row does not exist yet. B can insert the new row while A is still processing. When A re-queries or commits, the set of rows matching the condition may have changed.

```text
Initial state of the order_no index:

       1000             1020                         1100
         |                |                            |
---------+----------------+----------------------------+---->
                          [ range 1030..1090 ]
                          no row keys yet to lock

Transaction A: reads range 1030..1090, sees empty
Transaction B: inserts order_no = 1050
Transaction A: continues assuming the range is still empty
```

This is a case of a **phantom read**: the same predicate-based query can return a different set of rows within a transaction because another transaction inserted or deleted matching rows. The issue is not merely the value of a single row; it is a change in membership of the result set.

Locking existing rows and protecting value ranges address two different scopes:

- **Row lock:** protects an already-existing record, typically via the record or its corresponding index entry.
- **Range/gap protection:** protects a segment in index order, including positions where a new value could be inserted.

Not every DBMS uses range locks that block inserts. Some systems use range/gap locks; PostgreSQL uses predicate tracking in Serializable Snapshot Isolation to detect conflicts without blocking every insert upfront.

## 2. How Are Key Ranges Defined?

Key ranges are typically understood in terms of the ordering of an index. Suppose an index has keys `10`, `20`, `30`. The positions between these keys form intervals where new values can appear:

```text
       gap          gap          gap          gap
        |            |            |            |
   -----+-----10-----+-----20-----+-----30-----+----->
     before 10    (10,20)      (20,30)      after 30
```

This is a conceptual diagram. A DBMS may represent range boundaries using index keys, sentinels, or internal structures of its own. An interval may be open, closed, or determined by the query predicate; how exact boundary values are handled depends on comparison semantics and the access plan.

For example:

```sql
SELECT *
FROM Orders
WHERE order_no >= 1030
  AND order_no < 1090;
```

This query defines a range on `order_no`. If there is a suitable index on that column, the DBMS can identify the relevant index entries and gaps without examining the whole table. Another transaction trying to insert `order_no = 1050` enters the range protected by the reading transaction, if the DBMS mechanism and isolation level require phantom protection.

A key range does not necessarily correspond to a contiguous byte range in a data file. It is a logical range in index order. Two rows adjacent in index order may live on different physical pages; conversely, many distinct rows may share the same physical page.

## 3. Why Indexes Affect the Lock Scope

The DBMS usually uses an index to locate matching values and determine which positions need protection. Therefore, the chosen index has a major impact on the scope and number of locks.

### 3.1. A Suitable Index Helps Bound the Range

Suppose queries frequently check orders by `order_no`:

```sql
CREATE INDEX ix_orders_order_no ON Orders(order_no);
```

When running a range query on `order_no`, the DBMS can follow the index order and identify the segment to lock or track. Without a suitable index, the DBMS may have to scan many rows. The actual lock scope can be wider than expected, potentially creating contention across nearly the entire table depending on the DBMS mechanism.

### 3.2. Composite Indexes and Lexicographical Order

With a composite index:

```sql
CREATE INDEX ix_orders_status_created
ON Orders(status, created_at);
```

Index order is sorted by `status` first, and then by `created_at` within the same `status` value. The query:

```sql
SELECT *
FROM Orders
WHERE status = 'OPEN'
  AND created_at >= TIMESTAMP '2026-11-01 00:00:00'
  AND created_at <  TIMESTAMP '2026-12-01 00:00:00';
```

can use the index slice corresponding to `status = 'OPEN'` and the time range within that group. If predicates do not match the index column order, the DBMS may have to scan a larger scope or pick a different index.

Therefore, when investigating range locks, inspect the execution plan (`EXPLAIN` or equivalent tool), the column order in the index, and the actual filter predicates. You cannot deduce lock scope from the SQL text alone while ignoring the access path.

### 3.3. Indexes Do Not Replace Concurrency Rules

Creating an index helps the DBMS locate a range efficiently and can reduce the number of scanned resources. However, an index by itself does not prevent phantoms at every isolation level. The DBMS must enforce locking or dependency-detection rules appropriate to the active isolation level.

## 4. Range Locks and Phantom Reads

A phantom read occurs when a transaction re-runs a query with the same condition and receives a different set of rows because another transaction committed changes causing new rows to match or stop matching the condition.

For example, transaction A checks the count of `OPEN` orders within a date range:

```sql
SELECT COUNT(*)
FROM Orders
WHERE status = 'OPEN'
  AND created_at >= '2026-11-01'
  AND created_at <  '2026-12-01';
```

While A is executing business logic, transaction B inserts an `OPEN` order in November. If A runs the statement again, the count may increase. Locking the rows A originally found does not necessarily prevent B from inserting a new row.

Range locking solves this by protecting the value range described by the query predicate. Depending on the DBMS, the insert may have to wait until the range lock is released. With conflict detection, operations may proceed, but one transaction will be aborted when the DBMS determines the schedule is no longer safe.

What needs protection is **the predicate's result set**, not merely the rows currently in that set. A predicate can be a simple condition like `order_no BETWEEN 1030 AND 1090`, or a multi-column condition like `status = 'OPEN' AND created_at >= ...`.

## 5. InnoDB: Gap Locks and Next-Key Locks

MySQL's InnoDB uses index record locks and, in appropriate situations, gap locks or next-key locks to prevent phantoms.

### 5.1. Gap Lock

A gap lock protects the interval between index entries. Its primary goal is to prevent another transaction from inserting a new index key into that gap. It does not lock an existing row.

For example, an index has values `10`, `20`, `30`. A transaction can hold a lock on the gap `(10,20)` to prevent another transaction from inserting `15` into that gap while the lock remains active.

### 5.2. Next-Key Lock

A next-key lock combines a lock on an index record with a lock on the gap immediately before that record. You can visualize it as:

```text
Next-key lock on key 20:

       interval (10,20] is protected
   -----------[ 20 ]-------------------->
        gap       record
```

In InnoDB, next-key locking is an important mechanism for locking ranges during locking reads, `UPDATE`, or `DELETE` statements with predicates under applicable isolation levels. It can protect both existing records and relevant insertion positions in index order.

### 5.3. Locking Read Example

In InnoDB, you can perform a locking query inside a transaction:

```sql
SET TRANSACTION ISOLATION LEVEL REPEATABLE READ;
START TRANSACTION;

SELECT *
FROM Orders
WHERE order_no >= 1030
  AND order_no < 1090
FOR UPDATE;

-- Check status and perform related updates.

COMMIT;
```

In `REPEATABLE READ`, InnoDB can use next-key/gap locks on the scanned index range to protect against phantoms. Another transaction trying to insert an index key within the locked range may have to wait.

The lock scope depends on the index and access plan. If the query lacks a suitable index and must scan many rows, the number of locked resources can be large. For a unique lookup on an existing unique key, InnoDB typically only needs to lock the matching record without locking the gap before it. Cases where lookups find no record, range locks, and isolation conditions should be evaluated for the exact version and execution plan.

### 5.4. Impact of Isolation Level

In InnoDB, `REPEATABLE READ` is MySQL's common default and uses next-key locking for many range-locking operations. In `READ COMMITTED`, gap locking is generally disabled for locking reads, `UPDATE`, and `DELETE`, except in certain cases such as foreign-key checks and duplicate-key checks. Thus, changing the isolation level can alter whether inserts are allowed into a range being read.

Do not assume every ordinary `SELECT` locks a range. To perform a locking read, the statement typically needs `FOR UPDATE` or `FOR SHARE` depending on intent and MySQL version syntax. A regular MVCC snapshot read behaves differently from a locking read.

## 6. SQL Server: Key-Range Locks

SQL Server supports key-range locks to prevent phantoms when transactions run at the `SERIALIZABLE` isolation level. The DBMS uses indexes to represent key ranges and coordinates range protection with locks on index keys.

For example:

```sql
SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;
BEGIN TRANSACTION;

SELECT order_no, status
FROM dbo.Orders
WHERE order_no >= 1030
  AND order_no < 1090;

-- Perform business checks and modifications.

COMMIT TRANSACTION;
```

If there is a suitable index on `order_no`, SQL Server can acquire range locks on the relevant index segment. Another transaction attempting to insert `order_no = 1050` may have to wait until transaction A finishes.

SQL Server has key-range lock modes such as `RangeS-S`, `RangeS-U`, and insert-related modes. The mode names indicate how the DBMS coordinates range locks with locks on index keys. At the application level, what matters is that `SERIALIZABLE` protects both existing rows and ranges where phantoms could appear.

`HOLDLOCK` is a hint with semantics equivalent to `SERIALIZABLE` for that table reference in the corresponding statement. For example:

```sql
BEGIN TRANSACTION;

SELECT order_no
FROM dbo.Orders WITH (HOLDLOCK)
WHERE order_no >= 1030
  AND order_no < 1090;

-- Work that needs protection...

COMMIT TRANSACTION;
```

Actual lock scope still depends on indexes, the execution plan, other locks, and the isolation level. Without an appropriate index, SQL Server may have to use a wider lock scope or lock more resources than expected. You can use `sys.dm_tran_locks` along with related DMVs to observe locks in a test environment.

## 7. PostgreSQL: Predicate Locks and SSI

PostgreSQL takes a different approach. At the `SERIALIZABLE` isolation level, PostgreSQL uses **Serializable Snapshot Isolation (SSI)** to detect read-write dependencies that could make a transaction schedule non-serializable.

PostgreSQL uses predicate locks, typically shown with mode `SIReadLock`, to record the data regions a serializable transaction has read. These locks serve conflict tracking; they do not act as conventional blocking locks and do not directly stop another transaction from inserting into that range.

For example:

```sql
BEGIN TRANSACTION ISOLATION LEVEL SERIALIZABLE;

SELECT order_no, status
FROM orders
WHERE order_no >= 1030
  AND order_no < 1090;

-- Check and update related data.

COMMIT;
```

Another transaction can insert a matching row while the transaction above is running. PostgreSQL tracks dependencies between reads and writes. If dependencies form a dangerous structure that could violate serializability, one transaction may be aborted with a serialization failure (`SQLSTATE 40001`). The application must retry the entire transaction according to an appropriate policy.

A key point to remember: `SELECT ... FOR UPDATE` in PostgreSQL locks the rows that are found. It does not create InnoDB-style gap locks to block all non-existent rows in a range. To guarantee serializability for predicate-based rules, use `SERIALIZABLE` and handle serialization errors according to PostgreSQL guidance.

## 8. Comparing Range Protection Across DBMSs

| DBMS | Typical mechanism | How inserts into the range are handled | What to watch out for |
|---|---|---|---|
| MySQL InnoDB | Gap locks and next-key locks | May block inserts into a locked gap | Depends on isolation level, index, and access plan; `READ COMMITTED` disables most gap locking |
| SQL Server | Key-range locks under `SERIALIZABLE` | May block inserts into the protected range | Check index and execution plan; scope may widen without a suitable index |
| PostgreSQL | Predicate locks and SSI under `SERIALIZABLE` | Usually lets operations proceed, then detects dependencies and may abort a transaction | Predicate locks are for tracking, not blocking; the application must retry serialization errors |

Do not use the terms "gap lock", "next-key lock", "key-range lock", and "predicate lock" as though they were identical mechanisms. They all aim to protect rules that depend on a range of data, but the timing and conflict-resolution mechanics differ.

## 9. Row Locks, Range Locks, and UNIQUE Constraints

A simple rule like "each customer has at most one invoice per billing period" should usually be enforced with a unique constraint:

```sql
ALTER TABLE Invoice
ADD CONSTRAINT uq_invoice_customer_period
UNIQUE (customer_id, invoice_period);
```

A `UNIQUE` constraint is a data guardrail enforced by the DBMS. If two transactions simultaneously insert the same pair of values, at most one transaction can create a valid record; the other receives a duplicate-key error or equivalent outcome.

Range locking has a broader scope than a specific unique key. It is useful when business logic depends on a set of conditions, for example:

- No two reservations may overlap in time for the same room.
- No new orders may be inserted into a number range currently being finalized.
- A count of records matching a condition within a range must not exceed a limit.
- A transaction needs to ensure a query result set does not change before completion.

Some DBMSs support stronger constraints, such as PostgreSQL exclusion constraints for non-overlapping rules over ranges. If a rule can be expressed as a constraint, that is usually a reliable safeguard because it applies to every write path. Range locks and `SERIALIZABLE` are transaction-control tools for broader rules.

## 10. Illustrative Scenario: Capping Enrollment Slots

Suppose a class can have at most 20 students. Two transactions both read the current student count as 19, and each registers one more student.

```text
Transaction A                       Transaction B
-------------                       -------------
Count students = 19                 Count students = 19
Sees 1 slot left                    Sees 1 slot left
Insert student A                    Insert student B
Commit                              Commit

Result: 21 students (exceeds limit)
```

If you only lock existing student rows, two transactions can both read 19 rows and insert two different new rows. Individual row locks do not necessarily protect an aggregate count condition.

Several approaches can address this:

1. Use `SERIALIZABLE` with the DBMS's appropriate predicate protection so conflicting transactions cannot both commit.
2. Create a `ClassCapacity` row for the class and update the slot count with a conditional atomic statement, e.g., incrementing `enrolled_count` only if its current value is less than 20. The aggregate row becomes an explicit synchronization point.
3. Use a shared business-level lock by `class_id`, ensuring all enrollment flows acquire the lock before checking and writing. Constraints should still protect rules expressible in the schema.

Example of an atomic conditional update:

```sql
UPDATE ClassCapacity
SET enrolled_count = enrolled_count + 1
WHERE class_id = 7
  AND enrolled_count < capacity;
```

The application checks the affected row count. If it is 1, the slot was reserved successfully; if it is 0, the class is full or does not exist. Creating the enrollment record and incrementing the counter must occur within the same transaction so the counter and student list do not drift out of sync.

## 11. How to Test Range-Locking Behavior

When you need to verify whether a DBMS protects a range, use two independent sessions in a test environment and an explicit index.

A conceptual test procedure:

1. Create a table and an index on the column queried by range.
2. Insert a few keys on both sides of the test interval so the middle interval contains no rows.
3. In session A, begin a transaction and run the query with the isolation level or locking clause under test.
4. Keep transaction A open.
5. In session B, attempt to insert a value inside the interval.
6. Observe whether B is blocked, allowed to continue, or later receives a serialization error.
7. Commit/rollback session A and observe how session B proceeds.
8. Retry with different isolation levels and query plans to compare.

When interpreting results, distinguish between:

- B waiting on a data lock or range lock.
- B inserting successfully while A may be aborted upon commit.
- B being rejected by a constraint such as `UNIQUE`.
- B waiting on an unrelated lock not directly tied to the predicate under test.

Diagnostic tools vary by DBMS. MySQL has InnoDB lock wait and transaction diagnostics; SQL Server has `sys.dm_tran_locks` and blocking information; PostgreSQL has `pg_locks`, where predicate locks can appear as `SIReadLock`, along with serialization error logs. Do not rely on query duration alone to conclude the lock type.

## 12. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| Locking all found rows is enough to protect a conditional query. | New rows can be inserted into the range and satisfy the condition; range protection or predicate dependency detection is required. |
| A key range is a special row in the table. | It is a logical range in index order, which may include positions with no rows yet. |
| Every DBMS uses gap locks. | InnoDB has gap/next-key locks; SQL Server has key-range locks; PostgreSQL SSI tracks predicates using a different mechanism. |
| PostgreSQL `FOR UPDATE` locks the entire range. | It locks the rows found; predicate guarantees under `SERIALIZABLE` rely on SSI and may abort a transaction. |
| Indexes always make the lock scope small. | A suitable index can narrow the scope; an unsuitable index or full scan can widen the contention scope. |
| `READ COMMITTED` always prevents phantoms. | Many DBMSs allow phantoms at this level; exact behavior depends on the product and read mechanism. |
| Range locks and UNIQUE constraints are interchangeable. | UNIQUE enforces a specific uniqueness rule; range locks protect a range or predicate within a transaction. |
| PostgreSQL predicate locks block INSERT operations. | Predicate locks in SSI primarily record dependencies; conflicts may be resolved by aborting a transaction. |

## 13. Choosing a Protection Mechanism

When business logic depends on data that may not yet exist, first define the predicate scope that needs protection. If the rule only involves an existing row, row locking may fit. If the rule involves all values in a range or all rows matching a predicate, you need range protection or dependency detection appropriate for the DBMS and isolation level.

Next, inspect the index the DBMS actually uses. The index governs lock ordering and can change the scope of scanned resources. Finally, determine whether conflicts will be handled by lock waiting or by aborting a transaction; the application must implement timeouts, error handling, and full-transaction retries where needed.

Row locks protect existing records. Range locks and predicate mechanisms extend control to values that have no rows yet. Understanding this distinction helps prevent phantoms, design indexes aligned with queries, and choose the right isolation level for each business rule.
