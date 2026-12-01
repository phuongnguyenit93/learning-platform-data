# Limitations of Row Locking When Protected Rows Do Not Yet Exist

Row locking is a common way to protect a record while a transaction reads and then updates it. However, there is an important limitation: **if the row to be protected does not yet exist, a query searching for that row may lock no rows at all**. One transaction can check and observe "no data yet", while another transaction checks at the same time and also decides to insert. Both act on an empty state without any mechanism protecting the data range or query condition.

This is a common race condition in "check-then-insert" operations. To handle it properly, distinguish existing-row locks from range/predicate locks, and choose an appropriate mechanism such as a unique constraint, locking an existing coordinator row, advisory locks, or an isolation level capable of predicate protection.

## 1. Row Locks Only Protect Rows the System Can Lock

Suppose an application needs to create a room booking if no booking yet exists for room 5 on November 20.

A commonly seen implementation is:

~~~sql
BEGIN;

SELECT booking_id
FROM room_booking
WHERE room_id = 5
  AND booking_date = DATE '2026-11-20'
FOR UPDATE;

-- If no row exists, create a new booking.
INSERT INTO room_booking (room_id, booking_date, customer_id)
VALUES (5, DATE '2026-11-20', 101);

COMMIT;
~~~

`FOR UPDATE` requests locks on the rows found by the query. If the query returns an existing row, the DBMS can lock the corresponding row or index resource per the engine's mechanism. However, if the query returns **zero rows**, there is no existing tuple to lock via ordinary row locking.

Two transactions can interleave as follows:

| Order | T1 | T2 |
|---|---|---|
| 1 | Checks room 5 booking on Nov 20, finds no result | |
| 2 | | Checks same condition, also finds no result |
| 3 | Inserts booking for customer 101 | |
| 4 | | Inserts booking for customer 202 |
| 5 | Commit | |
| 6 | | Commit |

Without a constraint or appropriate range protection mechanism, both rows can be inserted. The rule "each room has at most one booking for that date" is violated even though both transactions used `FOR UPDATE`.

The issue lies in what needs protection. When the row does not yet exist, the application actually wants to protect **the condition that no row satisfies the predicate**, rather than protecting a specific existing row.

## 2. Distinguishing Row Locks, Range Locks, and Predicate Locks

The following three concepts are related but not identical:

- **Row/record lock:** locks an existing row or index record. It prevents conflicting operations on that exact record.
- **Gap/key-range lock:** locks the gap between index keys or a key range. It can prevent other transactions from inserting a new key into the protected range.
- **Predicate lock:** represents a logical condition read by a transaction, such as `room_id = 5 AND booking_date = date X`. This mechanism protects the meaning of the query over the dataset, even when no row currently matches the condition.

Not every DBMS implements these three types in the same way. Some engines use range locks to block inserts. Some engines track read–write dependencies and abort a transaction if the schedule is not serializable. Another mechanism is placing an explicit lock on an existing logical resource.

The takeaway is: **locking an existing row does not automatically equate to protecting all future rows that might appear and satisfy a query predicate**.

## 3. Different Behaviors Across DBMSs

### 3.1. PostgreSQL: Row Locks Do Not Lock Positions of Non-Existent Rows

In PostgreSQL, `SELECT ... FOR UPDATE` locks the returned rows. If the query finds zero rows, no row lock is placed on a future row that might be inserted.

Example:

~~~sql
BEGIN;

SELECT booking_id
FROM room_booking
WHERE room_id = 5
  AND booking_date = DATE '2026-11-20'
FOR UPDATE;

-- If the result is empty, the statement does not lock an "empty" row.
COMMIT;
~~~

Another transaction can still insert a row matching that condition, unless another mechanism prevents the insert.

At the `SERIALIZABLE` level, PostgreSQL uses **Serializable Snapshot Isolation (SSI)**. The system tracks predicate reads using `SIREAD` predicate locks. This metadata detects read–write dependencies rather than immediately blocking other transactions from inserting. If dependencies create a non-serializable schedule, PostgreSQL can abort a transaction with a serialization failure error.

This means:

- `FOR UPDATE` under `READ COMMITTED` does not protect a non-existent row.
- `SERIALIZABLE` can protect predicate correctness by detecting conflicts and aborting transactions.
- The application must handle serialization failures and retry the entire transaction.

### 3.2. MySQL InnoDB: Gap Locks and Next-Key Locks

InnoDB has **gap lock** and **next-key lock** mechanisms to protect index ranges.

- A gap lock locks the interval between index records, restricting other transactions from inserting new keys into that gap.
- A next-key lock combines an index record lock with a lock on the gap immediately preceding that record.
- These locks typically appear during locking reads or search/range scans at `REPEATABLE READ`.

Example:

~~~sql
START TRANSACTION;

SELECT booking_id
FROM room_booking
WHERE room_id = 5
  AND booking_date = '2026-11-20'
FOR UPDATE;

-- Depending on indexes and access path, InnoDB may protect
-- the index range containing the non-existent key's position.

COMMIT;
~~~

However, do not deduce that every `FOR UPDATE` locks the exact desired range. Lock scope depends on:

- Isolation level.
- Index used for the lookup.
- Whether the search condition is an equality match on a unique index or a range query.
- Access path and the actual rows scanned.

At `READ COMMITTED`, InnoDB generally disables gap locking for ordinary index searches and scans, except in cases like foreign-key checks and duplicate-key checks. Thus, the same query can offer different protection when the isolation level changes.

When relying on gap/next-key locks, verify indexes and actual behavior on your running InnoDB version. A query lacking a suitable index can lock a wider range than intended and reduce concurrency.

### 3.3. SQL Server: Key-Range Locks in SERIALIZABLE

SQL Server can use **key-range locks** at the `SERIALIZABLE` isolation level to protect the index range read by a query. A range lock prevents other transactions from inserting a new key matching the predicate until the lock-holding transaction ends.

Example:

~~~sql
SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;
BEGIN TRANSACTION;

SELECT BookingId
FROM dbo.RoomBooking
WHERE RoomId = 5
  AND BookingDate = '2026-11-20';

-- Even if no row exists, the index range can still be locked.
-- Another transaction cannot insert a key matching the predicate
-- until this transaction ends.

COMMIT TRANSACTION;
~~~

You can use the `HOLDLOCK` table hint to request `SERIALIZABLE`-equivalent semantics for that table reference. For example, combining `UPDLOCK` and `HOLDLOCK` when locking a range for read-then-write operations:

~~~sql
BEGIN TRANSACTION;

SELECT BookingId
FROM dbo.RoomBooking WITH (UPDLOCK, HOLDLOCK)
WHERE RoomId = 5
  AND BookingDate = '2026-11-20';

-- Check result and INSERT if not yet present.

COMMIT TRANSACTION;
~~~

`UPDLOCK` alone should not be treated as a complete guarantee for an empty predicate. `HOLDLOCK` or `SERIALIZABLE` isolation expresses the requirement to hold range protection until transaction end. Effectiveness and lock breadth also depend on indexes and the execution plan; without a suitable index, the system may use a broad lock range or lock more resources than expected.

## 4. Unique Constraints: Best Choice for Non-Duplicate Key Conditions

If the business rule can be expressed as "each key combination may have at most one row", let the database enforce it with a `UNIQUE` constraint or unique index.

Example:

~~~sql
ALTER TABLE room_booking
ADD CONSTRAINT uq_room_booking_day
UNIQUE (room_id, booking_date);
~~~

Both T1 and T2 may check and see no booking yet. At insert time, however, the DBMS coordinates concurrent operations on the unique key. Only one row can commit; the other transaction receives a duplicate key error or follows the DBMS's upsert syntax.

The application flow can be simpler:

~~~sql
INSERT INTO room_booking (room_id, booking_date, customer_id)
VALUES (5, DATE '2026-11-20', 101);
~~~

The application handles a unique constraint violation as "the slot is already booked." There is no need to rely on a preceding `SELECT` to decide uniqueness.

In PostgreSQL, you can use:

~~~sql
INSERT INTO room_booking (room_id, booking_date, customer_id)
VALUES (5, DATE '2026-11-20', 101)
ON CONFLICT (room_id, booking_date) DO NOTHING;
~~~

The application then checks the inserted row count or re-reads the existing booking per business rules.

Constraints are a strong, clear way to enforce uniqueness because they apply to every write path, even when multiple services or processes access the database concurrently. However, `UNIQUE(room_id, booking_date)` only protects that exact combination. It cannot directly express complex conditions like "no two overlapping time ranges" or "the group total does not exceed a limit."

## 5. Using an Existing Coordinator Row to Protect a Group of Data

When an invariant cannot be expressed as a unique key, you can lock a row representing the resource or group of data. That row must already exist before transactions need it.

For example, the `room` table already has a row for room 5. Every transaction creating or modifying bookings for that room must lock the room row before checking bookings:

~~~sql
BEGIN;

SELECT room_id
FROM room
WHERE room_id = 5
FOR UPDATE;

-- Check bookings only after acquiring the room lock.
SELECT booking_id
FROM room_booking
WHERE room_id = 5
  AND booking_date = DATE '2026-11-20';

-- If no booking exists, create the booking.
INSERT INTO room_booking (room_id, booking_date, customer_id)
VALUES (5, DATE '2026-11-20', 101);

COMMIT;
~~~

If T1 has locked room 5's row, T2 must wait. When T1 commits, T2 acquires the lock and only then checks bookings. Under `READ COMMITTED`, the read after acquiring the lock sees the booking just committed by T1 and can reject the operation.

This protects the rule only if **every transaction that can alter bookings locks the same coordinator row before checking and writing**. Another service bypassing the lock step can still cause a race condition.

The advantage is that the coordinator row exists even when zero bookings exist. The downside is that operations on the same room are serialized even if they involve different dates. You can introduce finer-grained coordinator rows per resource/date pair if higher concurrency is required.

Also pay attention to the transaction snapshot. If a transaction already read booking state before locking the coordinator row at a transaction-level snapshot isolation level, subsequent reads might still see the old snapshot. Acquire the coordinator lock before any condition-dependent reads and select an isolation level suited to your DBMS.

## 6. Advisory Locks: Locking a Logical Resource Without a Row

Some DBMSs support **advisory locks**. This is a lock on an application-chosen logical identifier without needing a corresponding table row.

PostgreSQL provides session-level and transaction-level advisory locks. For operations needing automatic release when the transaction ends, use a transaction-scoped lock:

~~~sql
BEGIN;

-- Logical lock representing room 5 and the requested date.
SELECT pg_advisory_xact_lock(5005, 20261120);

-- Only after acquiring the logical lock, inspect data.
SELECT booking_id
FROM room_booking
WHERE room_id = 5
  AND booking_date = DATE '2026-11-20';

-- INSERT if not yet present.

COMMIT;
~~~

If T1 and T2 use the same advisory lock for the same logical resource, only one transaction can pass through the check–write region at a time. The lock is released when the transaction commits or rolls back.

Advisory locks are useful when locking a concept that has no record yet, such as "room 5 on date X", "a username currently being registered", or "a sync job for customer Y".

However, advisory locks are a coordination convention owned by the application:

- Every relevant write path must use the exact same rule to map resources to lock keys.
- Two processes must compute the exact same lock key for the same resource.
- If using a hash function, account for possible lock collisions between two distinct resources.
- Advisory locks do not automatically stop another client from bypassing the lock and writing directly to the table.
- Keep transaction-scoped locks inside the same transaction performing the check and write.

Advisory locks do not replace data constraints. If the rule is uniqueness, keep a unique constraint as the database's final line of defense.

## 7. Protecting Complex Conditions Such as Non-Overlapping Time Ranges

Some rules do not merely require that a specific key not exist, but require that no row matches a complex predicate.

For example, a room must not have two overlapping bookings in time. `UNIQUE(room_id, start_time)` alone is insufficient because two intervals can overlap even with different start times.

You can use a specialized constraint if the DBMS supports it. PostgreSQL provides exclusion constraints for time-range cases:

~~~sql
CREATE EXTENSION IF NOT EXISTS btree_gist;

CREATE TABLE room_booking (
    booking_id BIGSERIAL PRIMARY KEY,
    room_id BIGINT NOT NULL,
    during TSTZRANGE NOT NULL,
    EXCLUDE USING gist (
        room_id WITH =,
        during WITH &&
    )
);
~~~

`&&` tests whether two ranges overlap. The constraint mandates that the same room cannot have two overlapping time ranges. The DBMS checks concurrent inserts/updates and rejects violating changes.

This example is specific to PostgreSQL; identical syntax and constraint types are not available in every database. On other DBMSs, you may need `SERIALIZABLE`, key-range locks, a coordinator row, or a schema storing discrete slots with a unique key.

Whenever a business condition can be expressed as a constraint, prefer letting the database validate it atomically. If range locks or logical locks must be used, identify precisely which predicate is protected and verify whether all write paths follow the same protocol.

## 8. Comparing Protection Mechanisms When Rows Do Not Exist

| Mechanism | What it protects | Strengths | Limitations |
|---|---|---|---|
| `SELECT ... FOR UPDATE` on rows | Existing rows returned by the query | Simple, fits when rows already exist | Empty results may create no row locks |
| Gap/next-key lock | Index key gaps | Prevents inserts into protected gaps | Depends on engine, isolation level, indexes, and access path |
| Predicate/key-range lock | Range matching the query predicate | Protects even when no rows exist | May lock broadly or increase waits; implementations vary |
| `SERIALIZABLE` | Transaction schedule and related predicates | Protects complex rules at transaction level | May block or abort; requires retries |
| Unique/exclusion constraint | Data rules expressible as constraints | Applies to every write path | Expresses only constraint-supported condition types |
| Guard row | Resource group represented by an existing row | Easy to control read–write order | Every writer must comply; can create hotspots |
| Advisory lock | Application-identified logical resource | Can lock resources with no rows yet | Requires shared convention; clients skipping lock can still write |

## 9. Common Design Mistakes

**Using only SELECT followed by INSERT**

Two transactions can both read an empty result. Without a constraint or range lock, both can insert duplicate data.

**Assuming FOR UPDATE always locks empty slots**

Statement semantics and lock scope differ across PostgreSQL, InnoDB, and SQL Server. Know whether the engine locks rows, index gaps, or predicates.

**Creating the guard row on demand without protecting guard creation**

If the coordinator row does not yet exist, two transactions may both try creating it. Pre-create it or use a unique key/upsert to ensure a single representative row exists.

**Only one service uses the coordinator lock**

If a batch job, admin tool, or another service writes directly without acquiring the same lock, the invariant can still break. Funnel writes through a controlled execution path or reinforce with constraints.

**Lowering the isolation level while keeping old assumptions**

Gap locks, key-range locks, and predicate tracking depend on the isolation level. Changing transaction configuration can silently strip away the protection a query previously relied on.

**Not treating contention errors as normal business outcomes**

When a constraint reports duplicate key or `SERIALIZABLE` aborts a transaction, the application must distinguish "resource was already created by another transaction" from an unretryable system error. Roll back and re-read state according to business rules.

## 10. Safe Design Process for "Create If Not Exists" Operations

When implementing this pattern, follow these steps:

1. **Define the exact uniqueness rule or predicate.** For example, one booking per room/day, or no overlapping booking intervals.
2. **Choose the appropriate protection mechanism.** Use unique/exclusion constraints if expressible; otherwise, consider `SERIALIZABLE`, range locks, guard rows, or advisory locks.
3. **Acquire protection before checking.** For guard rows or advisory locks, acquire the lock before the `SELECT` checking the condition.
4. **Check and write inside the same transaction.** Do not leave an unprotected gap between checking and inserting.
5. **Handle contention outcomes.** Classify and handle duplicate keys, serialization failures, or lock timeouts explicitly.
6. **Retry the entire transaction when needed.** Re-read data and re-evaluate conditions; never reuse a decision from a stale snapshot.
7. **Test with two concurrent transactions.** Ensure both execute the check query before either commits to accurately reproduce the race condition.

## 11. Checklist When Choosing Locks for Non-Existent Rows

- [ ] Can the query return empty while the logical resource still needs protection?
- [ ] Does the locking statement protect existing rows, index gaps, or predicates?
- [ ] Does the isolation level alter gap locks or key-range locks?
- [ ] Can the condition be expressed via `UNIQUE`, exclusion constraints, or other constraints?
- [ ] Is there a stable parent/guard row to lock before checking?
- [ ] If using advisory locks, do all writers generate the lock key identically?
- [ ] Does any transaction read the condition before acquiring the coordinator lock?
- [ ] Does the application handle duplicate keys, serialization failures, and retries at the right transaction boundary?
- [ ] Do tests reproduce two transactions simultaneously observing empty results?

Row locking works well when records already exist. When a record does not yet exist, what needs protection is usually the insertion slot or the query predicate defining the logical resource. Depending on the DBMS, you can use gap/next-key locks, key-range locks, or predicate tracking; in application design, unique constraints, coordinator rows, and advisory locks are also vital options. Identify precisely what needs protection, acquire the protection before checking, and keep the check–write sequence inside the same transaction.
