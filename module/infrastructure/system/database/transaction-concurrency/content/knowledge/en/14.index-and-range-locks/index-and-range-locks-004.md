# Unique-Key Queries vs. Range-Condition Queries

How a query locates data directly affects the scope the DBMS must protect under concurrent transactions. Querying by a unique key typically identifies at most one row. Querying by a range can depend on multiple index keys, including positions where no row currently exists.

This distinction is especially important for **gap locks**, **key-range locks**, and **predicate locks**. An exact lookup on a unique index usually has a small access scope. A range query needs to protect the entire set of matching rows and may need to protect positions where new rows could be inserted. The actual scope also depends on the DBMS, isolation level, chosen index, and execution plan.

One important point: SQL predicates and lock scopes are not always identical. The optimizer picks an access path; the engine may lock the scanned index records, the gaps between them, index pages, or logical predicates. A query without a suitable index can end up with a wider protection scope than intended.

## 1. Two Query Forms with Different Meanings

Suppose an account table has `account_id` as its primary key:

~~~sql
CREATE TABLE account (
    account_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    balance DECIMAL(18, 2) NOT NULL
);
~~~

The following query searches by unique key:

~~~sql
SELECT account_id, balance
FROM account
WHERE account_id = 42;
~~~

Because `account_id` is the primary key, this condition identifies at most one row. If the row exists, the DBMS can directly locate a single key in the unique index.

Meanwhile, the following query searches by a range condition:

~~~sql
SELECT account_id, balance
FROM account
WHERE balance >= 1000
  AND balance < 5000;
~~~

The query can return multiple rows. It also describes a value range: accounts with a balance from 1,000 up to less than 5,000. When query results need protection against concurrent changes, the system may have to track or lock the entire corresponding index range, not only the rows being returned.

## 2. Unique Keys Enforce Data Uniqueness

A unique constraint or primary key ensures no two rows share the same key value under the constraint's rules.

For example:

~~~sql
ALTER TABLE account
ADD CONSTRAINT uq_account_customer
UNIQUE (customer_id);
~~~

The condition:

~~~sql
SELECT *
FROM account
WHERE customer_id = 9001;
~~~

can return at most one row. A unique index helps the engine seek a single key point rather than searching an entire set of matching keys.

However, distinguish between two types of guarantees:

- **Unique constraint** protects data uniqueness. Two transactions inserting the same `customer_id` cannot both commit rows violating the constraint.
- **Locking reads or isolation levels** protect a transaction's read–write relationship. They determine whether another transaction can modify or insert data affecting that read.

A `SELECT` query by unique key does not by itself create a unique constraint. If the searched column has no uniqueness constraint, an equality predicate can still return multiple rows and cannot be treated as a unique point lookup.

Even when a unique index exists, looking up a non-existent key requires separate consideration. The system may have no row on which to place a row lock. Some engines may protect the insertion position with a gap/key-range lock; other engines may track the predicate and abort a transaction if a non-serializable schedule is detected.

## 3. B-Trees Turn Query Conditions into Points and Ranges

Many relational indexes use a B-tree or a B-tree variant. Index keys are kept in sorted order, allowing the engine to seek a specific key or scan from a start point to an end point.

For example, an index on `customer_id` has keys:

~~~text
1001
1008
1015
1022
1030
1044
~~~

Searching for `customer_id = 1015` is seeking a specific point.

Searching for `customer_id >= 1010 AND customer_id < 1035` is scanning a range, encompassing keys 1015, 1022, and 1030 along with the positions between them that could accept new keys.

You can visualize this as:

~~~text
Point lookup:
    1001  1008  [1015]  1022  1030  1044
                    ^
                 one key

Range scan:
    1001  1008  [1015  1022  1030]  1044
                  <----- range ---->
~~~

With a point lookup on a unique index, the engine can locate a single key. With a range scan, the engine must traverse a span of keys. If the transaction must guarantee no new rows appear in that span, the locking or serializability-control mechanism must protect the entire range.

The lock scope does not necessarily consist only of rows returned by `SELECT`. A range can contain unoccupied gaps between two index keys. If another transaction inserts a new key into that position, the range query's result can change. This is a phantom case.

## 4. Equality on a Unique Index vs. Equality on a Non-Unique Index

Two queries both use `=`, yet do not mean the same thing:

~~~sql
-- account_id is the PRIMARY KEY
SELECT *
FROM account
WHERE account_id = 42;
~~~

~~~sql
-- customer_id may not be unique
SELECT *
FROM account
WHERE customer_id = 42;
~~~

The first query searches for at most one row. The second query can match multiple rows if `customer_id` has no uniqueness constraint.

For InnoDB, a locking read using a unique search condition on a unique index that finds a row typically only needs to lock the found index record, without locking the gap before it. However, if the searched unique key **does not exist**, the engine has no record to lock; under `REPEATABLE READ`, the key lookup can protect the gap containing the insertion position. With a non-unique index or a range condition, next-key/gap locking may be used on the scanned records and gaps.

Do not apply this InnoDB rule to PostgreSQL or SQL Server. Each engine protects point lookups and ranges differently.

## 5. Range Conditions and Phantoms

Suppose a system needs to guarantee no two bookings exist for the same room over a date range.

~~~sql
SELECT booking_id
FROM room_booking
WHERE room_id = 5
  AND booking_date >= DATE '2026-11-20'
  AND booking_date < DATE '2026-11-27';
~~~

Current results might include the 20th, 22nd, and 25th. Yet another transaction could insert a booking for the 23rd after the query ran.

If the first transaction relied on current results to conclude dates were available, the new insert makes that conclusion false. The system must protect the predicate:

room_id = 5 AND booking_date >= start date AND booking_date < end date

Rather than locking only the rows returned by `SELECT`.

Phantoms occur when a transaction re-runs the same condition and sees rows added or missing because another transaction inserted/deleted/updated data matching the predicate. Locking existing rows can prevent updates to those rows, but does not necessarily prevent a new row from appearing in the range.

## 6. InnoDB: Record Locks, Gap Locks, and Next-Key Locks

InnoDB uses the following index lock types in locking reads and write operations:

- **Record lock:** locks an existing index record.
- **Gap lock:** locks the space between index records, preventing new keys from being inserted into that space.
- **Next-key lock:** combines a record lock with the gap immediately preceding the index record.

### 6.1. Looking Up One Row by Unique Key

For example, `account_id` is the primary key:

~~~sql
START TRANSACTION;

SELECT balance
FROM account
WHERE account_id = 42
FOR UPDATE;

-- Update the found account.
UPDATE account
SET balance = balance - 100
WHERE account_id = 42;

COMMIT;
~~~

With a unique search condition where the row exists, InnoDB typically locks the corresponding record rather than the gap as well. This is an appropriately narrow scope for a single row to be updated.

If `account_id = 42` does not yet exist, there is no record to lock. Under `REPEATABLE READ`, a locking search can place a gap lock on the interval where that key would be inserted to stop another transaction from creating a matching row while the current transaction still holds protection.

### 6.2. Scanning an Index Range

For example:

~~~sql
START TRANSACTION;

SELECT account_id, balance
FROM account
WHERE account_id >= 100
  AND account_id < 200
FOR UPDATE;

COMMIT;
~~~

InnoDB can use next-key locks on the scanned index records and related gaps. Other transactions may be blocked when inserting keys into the protected range.

The exact scope depends on the index and execution plan. If the condition uses a unique index with a unique search condition, the scope can be much smaller than a range scan on a non-unique index.

### 6.3. How Isolation Levels Affect Gap Locks

In InnoDB `REPEATABLE READ`, gap/next-key locking is used extensively for locking reads, range `UPDATE`s, and range `DELETE`s to prevent phantoms in corresponding scenarios.

In `READ COMMITTED`, InnoDB generally disables gap locking for normal index searches and scans; certain cases such as foreign-key checks and duplicate-key checks may still use gap locks. Thus, you cannot change the isolation level and still assume the protection scope remains unchanged.

When analyzing, check:

- Whether the statement is a locking read or merely an MVCC consistent read.
- The active isolation level.
- The chosen index and the columns forming the index key.
- Which records/gaps are actually locked.
- Which resource other transactions are waiting on.

## 7. SQL Server: Key-Range Locks When Range Protection Is Needed

SQL Server uses key-range locks at the `SERIALIZABLE` isolation level to prevent other transactions from inserting new keys into a range a transaction is reading.

Example of a point lookup on a unique index:

~~~sql
SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;
BEGIN TRANSACTION;

SELECT AccountId, Balance
FROM dbo.Account
WHERE AccountId = 42;

COMMIT TRANSACTION;
~~~

If key 42 exists, the engine can lock the corresponding index key. If the key does not exist, range protection can prevent another transaction from inserting that value until the transaction ends.

Example of a range query:

~~~sql
SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;
BEGIN TRANSACTION;

SELECT AccountId, Balance
FROM dbo.Account
WHERE AccountId >= 100
  AND AccountId < 200;

COMMIT TRANSACTION;
~~~

The DBMS must protect the appropriate index range to prevent phantoms. In SQL Server, key-range lock modes appear with names such as `RangeS-S`, `RangeS-U`, or `RangeI-N` in diagnostic output. The specific mode depends on the operation type and lock interactions.

`HOLDLOCK` can be used to apply `SERIALIZABLE` semantics to a table reference. When reading and then writing, `UPDLOCK` can be combined with `HOLDLOCK` to coordinate update operations.

Lock scope depends on indexes and the access path. Without a suitable index, SQL Server may have to scan many keys or use a wider scope, increasing blocking. Inspect the execution plan and lock information instead of guessing from SQL syntax alone.

## 8. PostgreSQL: Row Locks and Predicate Tracking Are Not the Same

PostgreSQL uses MVCC for ordinary read queries. `SELECT ... FOR UPDATE` locks returned rows, but does not place a row lock on empty space when the query finds no rows.

At the `SERIALIZABLE` level, PostgreSQL uses SSI and `SIREAD` predicate locks to track reads. These locks do not block writes like a conventional gap lock. They help the system detect read–write dependencies that could lead to non-serializable schedules. If there is a risk, PostgreSQL can abort a transaction with a serialization failure.

For example:

~~~sql
BEGIN ISOLATION LEVEL SERIALIZABLE;

SELECT booking_id
FROM room_booking
WHERE room_id = 5
  AND booking_date >= DATE '2026-11-20'
  AND booking_date < DATE '2026-11-27';

-- Another transaction can execute INSERT,
-- though the commit schedule may cause one transaction to abort.

COMMIT;
~~~

Key differences:

- InnoDB gap/next-key locks and SQL Server key-range locks can block inserts into a range.
- PostgreSQL SSI tracks dependencies and can abort a transaction to protect serializability.
- `SELECT ... FOR UPDATE` in PostgreSQL still locks only the rows found.

Applications using `SERIALIZABLE` must detect serialization failures and retry the entire transaction in a new transaction. Never re-run only the final `INSERT`/`UPDATE` statement, because earlier decisions may have relied on a snapshot that is no longer valid.

## 9. Indexes Determine the Range the Engine Must Scan

Suppose a query searches bookings by room and date:

~~~sql
SELECT booking_id
FROM room_booking
WHERE room_id = 5
  AND booking_date >= DATE '2026-11-20'
  AND booking_date < DATE '2026-11-27';
~~~

A suitable index might be:

~~~sql
CREATE INDEX ix_room_booking_room_date
ON room_booking (room_id, booking_date);
~~~

With a B-tree composite index, keys are ordered by column sequence:

1. `room_id`
2. `booking_date` within each `room_id` value

The equality condition on `room_id` identifies a contiguous region of the index. The range condition on `booking_date` then bounds the scan inside that region.

This is a commonly helpful design pattern:

**Equality columns first, range columns after.**

For example:

| Query predicate | Suggested index |
|---|---|
| `room_id = 5` | `(room_id)` |
| `room_id = 5 AND booking_date = day X` | `(room_id, booking_date)` |
| `room_id = 5 AND booking_date in range` | `(room_id, booking_date)` |
| `customer_id = 9 AND status = 'OPEN' AND created_at in range` | `(customer_id, status, created_at)` |

Column order should be based on actual workload, selectivity, other queries, and prefix reusability. Simply placing the highest-selectivity column first is not always right; equality conditions, range conditions, and sort order all influence the access path.

With index `(room_id, booking_date)`, a query filtering only by `booking_date` without `room_id` may not effectively utilize the leading prefix. The engine may pick a different index or scan more data.

## 10. Writing Range Conditions to Leverage Indexes

Queries can share the same business meaning while differing in how well they can use an index.

Example with dates:

~~~sql
-- Half-open interval form, usually friendly to B-tree indexes.
SELECT *
FROM room_booking
WHERE booking_date >= DATE '2026-11-20'
  AND booking_date < DATE '2026-11-21';
~~~

Compared with:

~~~sql
-- A function applied to the column can reduce usability of a standard index.
SELECT *
FROM room_booking
WHERE DATE(booking_timestamp) = DATE '2026-11-20';
~~~

For timestamps, a half-open interval is generally safer than `BETWEEN` across two date literals because it avoids guessing end-of-day timestamps:

~~~sql
WHERE booking_timestamp >= TIMESTAMP '2026-11-20 00:00:00'
  AND booking_timestamp <  TIMESTAMP '2026-11-21 00:00:00'
~~~

`BETWEEN` is usually inclusive of both endpoints. For adjacent time intervals, `>= start AND < end` prevents a boundary timestamp from being counted in two intervals.

Not every expression with a function is unable to use an index. Some DBMSs support expression indexes or computed-column indexes. Still, if you want queries to use a standard index, avoid wrapping indexed columns in functions or transformations not supported by the index.

## 11. Unique Indexes Do Not Replace Complex Predicate Protection

A unique index works great for "at most one row per key". For example:

~~~sql
CREATE UNIQUE INDEX uq_room_booking_day
ON room_booking (room_id, booking_date);
~~~

It prevents two rows with the same room and date. However, if the rule is "no two booking time intervals overlap", a unique index on `(room_id, start_time)` is not enough. Two intervals can start at different times and still overlap.

Similarly, a unique index does not by itself protect aggregate conditions such as:

- Total bookings for an event must not exceed capacity.
- Each shift must retain at least one active employee.
- Total budget allocations in a group must not exceed a limit.

Those rules need specialized constraints if supported by the DBMS, or transaction mechanisms such as `SERIALIZABLE`, range locks, guard rows, or atomic counter updates.

## 12. How to Observe Actual Indexes and Locks

Do not deduce lock scope from query syntax alone. Inspect the execution plan and DBMS lock diagnostics.

| DBMS | Plan inspection | Lock observation |
|---|---|---|
| PostgreSQL | `EXPLAIN` or `EXPLAIN (ANALYZE, BUFFERS)` when safe to run | `pg_locks`; `SIReadLock` may appear under `SERIALIZABLE` |
| MySQL InnoDB | `EXPLAIN` and `EXPLAIN ANALYZE` depending on version | `performance_schema.data_locks` and `data_lock_waits` |
| SQL Server | Actual/estimated execution plan | `sys.dm_tran_locks` and `sys.dm_os_waiting_tasks` |

When reading lock diagnostics, check which isolation level the transaction is running at and whether the statement is a locking read. A plain `SELECT` under MVCC may not hold row locks the way `SELECT ... FOR UPDATE` does.

Check the chosen index, number of rows scanned, lock scope, and waiting transactions. If a range query scans nearly the whole table, the protection scope may be wider than expected and block many unrelated operations.

## 13. Example Strategy Selection by Requirement

| Business requirement | Query pattern | Mechanism to consider |
|---|---|---|
| Update one account with known ID | Equality on primary key | Row lock on existing row |
| Prevent duplicate customer codes | Equality on unique key and `INSERT` | `UNIQUE` constraint |
| Disallow duplicate room/day bookings | Equality on room/day combination | `UNIQUE(room_id, booking_date)` |
| Disallow overlapping bookings in a time range | Predicate on time interval | Exclusion constraint, `SERIALIZABLE`, or appropriate range locking |
| Sum rows in a group then update | Range/predicate read and write another row | `SERIALIZABLE`, guard row, or atomically updated aggregate row |
| Allow creating a record only when no matching record exists | Check-then-insert by predicate | Unique constraint if expressible; otherwise guard/advisory lock or `SERIALIZABLE` |

## 14. Checklist When Designing Key- and Range-Based Queries

- [ ] Is the lookup column actually a `PRIMARY KEY` or `UNIQUE`?
- [ ] Is the query a point lookup or a range scan?
- [ ] Might the row not yet exist at query time?
- [ ] Does the mechanism lock records, gaps, key ranges, or predicates?
- [ ] Does the isolation level change the lock scope?
- [ ] Does the index follow the right column order (equality first, range after) for this workload?
- [ ] Does the predicate use expressions that hinder index usage?
- [ ] Does the execution plan scan a wider range than necessary?
- [ ] If duplicates must be prevented, can `UNIQUE` or a suitable constraint be used?
- [ ] If using `SERIALIZABLE` or SSI, does the application handle retrying the entire transaction?

Unique-key queries typically locate a single point in an index and can limit lock scope to one record. Range queries describe an entire span of keys, so protecting them may require gap locks, key-range locks, or predicate tracking to handle phantoms. Good indexes help the engine find and protect the required range more efficiently, but indexes alone do not enforce every business invariant. Pair an appropriate access path with constraints or an isolation level suited to the data rules you must preserve.
