# Comparing Locks, Version Checks, Constraints, and SERIALIZABLE for the Same Problem

When multiple transactions modify data concurrently, a business rule can be broken even though every individual SQL statement executes successfully. For example, a room has a capacity of 10 people. Two transactions both read the total booked seats as 6, and each adds 3 people. If both commit, the new total is 12 and exceeds capacity.

There are multiple ways to protect the same rule: pessimistic locking to force transactions to wait on each other, optimistic locking to detect changed versions, constraints so the database rejects invalid states, or the `SERIALIZABLE` isolation level to ensure results equivalent to a serial execution order. These approaches can be combined, yet they do not cover the same scope and are not interchangeable in every situation.

This lesson uses the shared room-capacity problem to compare all four approaches. Afterward, it expands to multi-row invariants, guidance for selecting a solution, and how to test under concurrent load.

## 1. The Common Problem: Booked Seats Must Not Exceed Capacity

Suppose a room has a capacity of 10 people. The `reservation` table stores bookings, each potentially covering multiple guests:

```sql
CREATE TABLE reservation (
    reservation_id BIGINT PRIMARY KEY,
    room_id        BIGINT NOT NULL,
    guest_count    INTEGER NOT NULL CHECK (guest_count > 0)
);
```

The application must ensure for each room:

```text
SUM(reservation.guest_count) <= room.capacity
```

This is a multi-row invariant. The total guest count is summed across multiple reservations, while capacity lives on the room row. Two transactions can insert two distinct reservation rows, so they do not necessarily have a direct write conflict on the same row.

### Execution Schedule That Causes Failure

Suppose room 7 currently has 6 seats booked, leaving 4 free. T1 wants to add 3 guests and T2 also wants to add 3 guests.

| Step | Transaction T1 | Transaction T2 |
| --- | --- | --- |
| 1 | Read sum: 6 | |
| 2 | | Read sum: 6 |
| 3 | Check 6 + 3 <= 10: true | |
| 4 | | Check 6 + 3 <= 10: true |
| 5 | INSERT reservation for 3 guests | |
| 6 | | INSERT reservation for 3 guests |
| 7 | COMMIT | |
| 8 | | COMMIT |

The final result is 6 + 3 + 3 = 12. Both transactions passed validation against the data they read, yet the combined effect of both writes violates the invariant.

This is a classic example of write skew or a predicate anomaly under an insufficiently strong isolation level. The issue to solve is preventing two booking decisions from both relying on the stale sum of 6 and both being accepted.

## 2. Approach 1: Pessimistic Locking

Pessimistic locking assumes conflicts may occur and acquires a lock before checking, only modifying data afterward. Other transactions needing a conflicting lock on the same resource must wait.

One implementation locks a row representing the room. The `room` table stores capacity:

```sql
CREATE TABLE room (
    room_id  BIGINT PRIMARY KEY,
    capacity INTEGER NOT NULL CHECK (capacity > 0)
);
```

The booking transaction locks the room row via a locking read:

```sql
BEGIN;

SELECT capacity
FROM room
WHERE room_id = 7
FOR UPDATE;

SELECT COALESCE(SUM(guest_count), 0) AS reserved
FROM reservation
WHERE room_id = 7;

-- Application verifies reserved + :new_guest_count <= capacity.

INSERT INTO reservation(reservation_id, room_id, guest_count)
VALUES (:reservation_id, 7, :new_guest_count);

COMMIT;
```

T1 locks the `room_id = 7` row before summing. T2 wanting to book the same room must lock that exact row, so T2 waits. Only after T1 commits does T2 acquire the lock, check the sum against the updated state, and decide whether enough seats remain. This requires the sum query to observe fresh data per engine semantics. For instance, PostgreSQL under `READ COMMITTED` takes a fresh snapshot per statement. In InnoDB under `REPEATABLE READ`, consistent reads use the transaction's snapshot; if the transaction established its snapshot before waiting for the guard, the subsequent sum query could still see stale data. Therefore, acquire the guard before any relevant consistent read, or use locking/current reads or an appropriate isolation level per engine documentation. Merely acquiring a guard lock does not refresh an existing snapshot.

### Why Lock the Room Row Instead of Only Existing Reservations?

If querying existing reservations returns a few rows, locking those rows does not necessarily stop another transaction from inserting a new row matching `room_id = 7`. If no reservations exist yet, there are no child rows to lock at all. The `room` row is an always-present resource that can serve as a **guard row** on which all booking transactions contend.

The mandatory rule is that every write path capable of changing the room's occupied capacity must lock the same `room` row before reading the sum and inserting, editing, or deleting reservations. If an API, batch job, or admin operation skips this rule, the guard lock no longer protects the invariant.

### Advantages and Costs

- **Advantages:** straightforward reasoning; the later transaction reads state after the earlier transaction finishes; suitable when conflicts are frequent or retries are costly.
- **Costs:** transactions may wait; multiple bookings for the same room are serialized; holding locks long reduces throughput.
- **Risks:** deadlocks can still happen if transactions lock multiple resources in different orders. Maintain consistent lock ordering and short transactions.

### When to Use It?

Choose pessimistic locking when resources are hot, conflicts are frequent, or the application must inspect data after gaining exclusive access. The guard row pattern works well when a clear parent row represents the group of data, such as a room, account, warehouse, or project.

Note: `FOR UPDATE` syntax and post-wait snapshot behavior vary across DBMSs. The example above illustrates engines supporting locking reads. SQL Server requires appropriate table hints; SQLite lacks row-level `FOR UPDATE` and typically coordinates writers via specific transaction modes. Always verify the behavior of your target engine.

## 3. Approach 2: Optimistic Locking (Optimistic Version Check)

Optimistic locking does not hold locks while the application reads and computes. Instead, it uses a `version` column to detect whether another transaction modified the resource since the previous read.

To enforce the capacity invariant, add a reserved counter and version to the room row:

```sql
CREATE TABLE room_capacity (
    room_id        BIGINT PRIMARY KEY,
    capacity       INTEGER NOT NULL,
    reserved_count INTEGER NOT NULL DEFAULT 0,
    version        BIGINT NOT NULL DEFAULT 0,
    CONSTRAINT ck_room_capacity
        CHECK (capacity > 0 AND reserved_count >= 0
               AND reserved_count <= capacity)
);
```

When reading the room, the application receives `reserved_count` and `version`. When adding 3 guests, it performs a conditional update:

```sql
UPDATE room_capacity
SET reserved_count = reserved_count + 3,
    version = version + 1
WHERE room_id = 7
  AND version = :expected_version
  AND reserved_count + 3 <= capacity;
```

If the statement updates exactly one row, the application can insert the reservation in the same transaction. If it updates 0 rows, the version changed, the room does not exist, or capacity is insufficient; the transaction must roll back or handle the outcome appropriately.

### How This Approach Prevents Two Bookings from Using the Same Version

Suppose T1 and T2 both read `reserved_count = 6`, `version = 12`:

| Step | Transaction T1 | Transaction T2 |
| --- | --- | --- |
| 1 | Read counter 6, version 12 | |
| 2 | | Read counter 6, version 12 |
| 3 | UPDATE with version 12, increment counter to 9 and version to 13 | |
| 4 | | UPDATE with version 12, must wait or hits write conflict |
| 5 | COMMIT | |
| 6 | | Condition version 12 no longer matches or transaction reports conflict |

Only one transaction can advance the guard row from version 12 to the new version. The other transaction must re-read the fresh state and recalculate. Both the counter update and the reservation row must reside in the same transaction so that if the INSERT fails, the counter rolls back as well.

### Advantages and Costs

- **Advantages:** avoids holding long locks while the application computes; clearly detects stale updates; fits low-contention data and ORMs with built-in versioning.
- **Costs:** transactions can fail at write time and require retries; under frequent conflicts, retry overhead can become large.
- **Risks:** per-row versions on detail records do not protect multi-row invariants. You must place a shared version on a guard row or aggregate row updated by all relevant transactions.

### Conditions for an Optimistic Guard to Work

1. Every transaction affecting room 7's capacity updates the same `room_capacity` row.
2. The UPDATE checks the old `version` in `WHERE` and increments version in the same statement.
3. The application verifies the affected row count.
4. Updating the counter and inserting/deleting the reservation live in the same transaction.
5. Upon a version mismatch or serialization/write conflict, roll back completely and re-read fresh state before retrying.

Under snapshot-based isolation levels, two transactions modifying the same guard row often trigger a write-write conflict; one transaction may be aborted rather than merely seeing 0 updated rows. Handle both outcomes per your engine and driver. Never assume every DBMS reports conflicts the exact same way.

### When to Use It?

Choose optimistic versioning when conflicts are rare, non-database computation takes relatively long, or the application can recompute easily. If all bookings contend on a very hot counter row, pessimistic locking or atomic conditional updates may be more effective.

## 4. Approach 3: Database Constraints

Constraints declare data states that the database is forbidden from persisting. Their advantage is protecting every write path, even when an application forgets input validation.

In our example, the constraint:

```sql
CHECK (reserved_count >= 0 AND reserved_count <= capacity)
```

ensures `room_capacity` never holds a negative counter or exceeds capacity. However, it only inspects columns on **a single row**. It does not automatically sum rows in `reservation`.

### What Can Constraints Protect?

- `PRIMARY KEY` guarantees each room or reservation has a unique identifier.
- `NOT NULL` ensures mandatory fields such as `room_id`, `guest_count`, and `capacity` cannot be omitted.
- `CHECK (guest_count > 0)` ensures every reservation has a positive guest count.
- `CHECK (reserved_count <= capacity)` ensures the room-row counter never exceeds capacity.
- `UNIQUE` can protect a business key, such as assigning a specific seat to at most one reservation.
- Foreign keys ensure a reservation references an existing room.

Example schema adding foreign keys and row constraints:

```sql
CREATE TABLE room (
    room_id  BIGINT PRIMARY KEY,
    capacity INTEGER NOT NULL CHECK (capacity > 0)
);

CREATE TABLE reservation (
    reservation_id BIGINT PRIMARY KEY,
    room_id        BIGINT NOT NULL,
    guest_count    INTEGER NOT NULL CHECK (guest_count > 0),
    FOREIGN KEY (room_id) REFERENCES room(room_id)
);
```

These constraints are very useful, yet still do not express:

```text
Total guest_count of all reservations belonging to the same room_id
must be less than or equal to room.capacity.
```

A standard `CHECK` is not a safe mechanism to query `SUM` over other rows. Nor should you assume a summing trigger is automatically concurrency-safe; triggers require appropriate locking or isolation to avoid two transactions summing against stale snapshots.

### Combining Constraints with an Aggregate Row

A common design maintains `reserved_count` on the room row and updates it in the same transaction as reservation rows. Then:

- Conditional UPDATE checks remaining capacity.
- Database coordinates concurrent updates on the same `room_capacity` row.
- CHECK guards the counter's domain.
- Transaction ensures the counter and reservation rows commit or roll back together.

Example:

```sql
BEGIN;

UPDATE room_capacity
SET reserved_count = reserved_count + :guests,
    version = version + 1
WHERE room_id = :room_id
  AND reserved_count + :guests <= capacity;

-- If not exactly one row updated: ROLLBACK.

INSERT INTO reservation(reservation_id, room_id, guest_count)
VALUES (:reservation_id, :room_id, :guests);

COMMIT;
```

This pattern requires every cancellation or modification flow to update the counter by the same rules. A reconciliation mechanism is needed to detect counter drift against detail sums caused by application bugs or legacy data.

### Constraints for Unique Keys and Time Intervals

For other problems, constraints can solve the invariant directly:

- No duplicate emails: `UNIQUE(email)`.
- Each student enrolls once per course: `UNIQUE(course_id, student_id)`.
- One seat held by at most one person: `UNIQUE(room_id, seat_no)`.
- Non-overlapping time intervals: use an exclusion constraint or equivalent mechanism if supported by the DBMS.

Constraints are usually the strongest choice when rules can be expressed directly. They do not depend on every service remembering to call the same helper. However, not every multi-row invariant takes the form of a unique key or single-row expression.

### Advantages and Limitations

- **Advantages:** database is the single enforcement point; protects data across multiple applications; violations are caught right at the point of write.
- **Limitations:** CHECK primarily protects the current row; a simple CHECK cannot enforce sums across multiple rows; constraints do not replace transactions when multiple tables must update atomically.
- **Costs:** adding constraints may require migrations and verifying legacy data; unique indexes can introduce waits when multiple transactions insert the same value.

## 5. Approach 4: SERIALIZABLE

`SERIALIZABLE` is the isolation level requiring concurrent transaction outcomes to be equivalent to some serial execution order. It is the general choice when an invariant depends on a set of rows or a predicate that is hard to express with a simple constraint.

For the capacity problem, T1 and T2 both read:

```sql
SELECT COALESCE(SUM(guest_count), 0)
FROM reservation
WHERE room_id = 7;
```

Then each inserts 3 more guests. Under Serializable, the engine must prevent or detect dependencies that would allow both to commit and push the total over 10. Depending on the engine, the second transaction may wait, be rejected on write, or receive a serialization failure at commit.

Conceptual example:

```sql
-- Exact SET TRANSACTION syntax depends on the DBMS.
BEGIN;
SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;

SELECT COALESCE(SUM(guest_count), 0)
FROM reservation
WHERE room_id = 7;

-- Application verifies current sum + new guests <= capacity.
INSERT INTO reservation(reservation_id, room_id, guest_count)
VALUES (:reservation_id, 7, :new_guest_count);

COMMIT;
```

This illustrates the logic required under Serializable; where and how isolation level is declared must follow your driver and DBMS. Some engines use range/predicate locks; others use MVCC with dependency tracking and abort a transaction if a non-serializable schedule is detected.

### Serialization Failure Is a Valid Outcome

Serializable does not mean every transaction is guaranteed to commit. When two transactions conflict, the database may abort one to preserve serializability guarantees. The application must:

1. Recognize serialization errors by engine/driver error code.
2. Roll back the failed transaction.
3. Start a new transaction with a fresh snapshot.
4. Re-read the total booked count and re-evaluate the business decision.
5. Retry the entire transaction up to a bounded number of attempts.

Never retry only the final INSERT statement. The insert decision was based on the total read from a stale snapshot; the entire unit of work must be re-read and recomputed.

### Advantages and Costs

- **Advantages:** protects complex multi-row dependencies; reduces the need to hand-craft guards for every predicate; correctness model is easy to state.
- **Costs:** transactions can abort and require retries; performance depends on contention, engine, and execution plans; serialization failures must be monitored.
- **Risks:** if the application lacks proper retries, users see transient errors; if the operation has external side effects outside the database, retries require idempotency.

### When to Use It?

Choose Serializable when invariants depend on datasets, write flows are complex, or it is hard to ensure every write path uses the same guard. It offers clean semantics, provided you measure performance and build retry handling from the start.

## 6. Comparing All Four Approaches on the Same Problem

| Criterion | Pessimistic Locking | Optimistic Locking | Constraint | SERIALIZABLE |
|---|---|---|---|---|
| How errors are prevented | Lock guard before reading and writing | Compare shared version on update | Reject violating states | Prevent or detect non-serializable schedules |
| Detection / blocking point | Before or while acquiring lock | At UPDATE/CAS operation | At constraint check | During execution or at commit |
| Can it block/wait? | Yes | May wait on write conflict | May wait when contending on unique/index | May wait, depending on engine |
| Can it require retry? | On deadlock/timeout | On version conflict | On unique conflict per business logic | On serialization failure |
| Protects multiple rows? | Yes if locking proper guard/range and all paths comply | Yes if all paths update the same version guard | Only if rule is expressible via suitable constraint or redesigned data model | Yes, per Serializable semantics |
| Strengths | Explicit coordination before deciding | No long locks held during computation | Data protection inside the database | General-purpose for dependencies and predicates |
| Weaknesses | Lock waits, deadlocks, contention | Conflicts/retries; needs shared guard for multi-row invariants | CHECK does not protect multi-row sums | Retries and concurrency cost depend on workload |

No single approach wins in every scenario. You can layer them: `CHECK` to guard counters, optimistic versioning or pessimistic locking to coordinate counter updates, and Serializable for other operations with complex predicates.

## 7. Choosing an Approach by the Nature of the Invariant

Before choosing a mechanism, classify the invariant's scope:

### Single-Row Invariants

Examples: `quantity >= 0`, `start_time < end_time`, or `amount > 0`.

- Use `NOT NULL` if the value must always be present.
- Use `CHECK` for row-level expressions.
- Use conditional UPDATEs to check and mutate atomically.
- Add versioning if multiple actors edit the same row and stale updates must be caught.

Example:

```sql
UPDATE inventory
SET quantity = quantity - :requested
WHERE product_id = :product_id
  AND quantity >= :requested;
```

Pair with `CHECK (quantity >= 0)` to guard final state across every write path.

### Uniqueness Invariants

Examples: email, order code, or `(course_id, student_id)` pair must be unique.

- Use `PRIMARY KEY` or `UNIQUE`.
- Never rely on `SELECT` before `INSERT` to enforce uniqueness.
- Handle duplicate/unique violations as normal concurrency outcomes.

### Invariants Depending on Multi-Row Sums or Counts

Examples: total bookings within capacity, always at least one person on call, or allocated budget within limit.

- Use a guard row or aggregate row with pessimistic locking when conflicts are frequent.
- Use a shared version when conflicts are rare and retries are cheap.
- Use Serializable when predicates are complex or multiple write paths are hard to coordinate.
- Combine with CHECK on the aggregate row to guard that row's bounds.

### Invariants Involving Ranges or Predicates

Examples: two bookings must not overlap, or no row may be inserted into a locked range.

- Prefer exclusion constraints if supported by the engine.
- If relying on range/key-range locks, inspect indexes and isolation levels.
- If reliable constraints or range locks are unavailable, consider Serializable.

## 8. How Can Approaches Be Combined?

In production systems, these approaches frequently complement one another.

### Constraint + Pessimistic Locking

The guard row is locked before reading the sum. `CHECK` prevents the counter from exceeding capacity. The transaction inserts the reservation and updates the counter together. Locking coordinates bookings; the constraint protects the aggregate row's state if a code path has a bug.

### Constraint + Optimistic Locking

The aggregate row has both `version` and `CHECK`. Each transaction updates conditionally on the expected version and remaining capacity. If zero rows update, roll back. The constraint still guards the value domain against any other write path.

### Serializable + Constraint

Serializable protects cross-row relationships. Constraints enforce local conditions like `guest_count > 0`, primary keys, and foreign keys. When a transaction hits a serialization failure, the application retries the whole transaction; when data violates a constraint, the application handles the corresponding business error.

### Pessimistic Lock + Serializable

Explicit locks on hot resources can reduce contention, while Serializable protects other complex predicates. However, explicit locks do not replace understanding Serializable semantics; also avoid redundant locking that increases contention.

## 9. Common Design Mistakes

### Checking Sums with SELECT Followed by INSERT

Two transactions can both read a stale sum and both insert. Pre-write checks do not synchronize decisions on their own.

### Locking Only Existing Child Rows

If the query finds no rows, there are no row locks on future rows. When rules govern newly inserted rows, lock a guard, use range/predicate locks, constraints, or Serializable.

### Adding a Version to Each Reservation Without a Shared Version

Two transactions inserting or updating different rows never collide on each other's row version. Per-row versions do not catch write skew on totals.

### Assuming CHECK Can Sum Other Rows

CHECK evaluates expressions on the row being written. It is not a safe mechanism for computing table-wide `SUM` under concurrency. Maintain a coordinated counter or use Serializable.

### Using a Guard While One Write Path Bypasses It

Another batch job or service can break the invariant if it fails to update the same guard row. The rule must apply to every write path.

### Retrying at the Wrong Scope

When an optimistic conflict or serialization failure occurs, roll back and re-run the entire transaction whose decisions relied on stale data. Do not retry only the final statement.

### Forgetting to Check Updated Row Count

With CAS or conditional UPDATE, zero updated rows indicates a conflict or an unmet business condition. If the application ignores that count, subsequent steps can corrupt consistency.

## 10. Decision Process

Follow this sequence when designing a transaction:

1. Write the invariant as an explicit expression, e.g., `reserved_count <= capacity` or `COUNT(on_call = TRUE) >= 1`.
2. Identify the scope: single row, unique key, multiple rows, or predicate/range.
3. For single-row conditions, prefer `NOT NULL`, `CHECK`, and conditional UPDATE.
4. For uniqueness, use PRIMARY KEY or UNIQUE.
5. For multi-row rules with a stable representative resource, consider a guard row or aggregate row.
6. Choose pessimistic locking when conflicts are frequent; choose optimistic versioning when conflicts are rare and retries are cheap.
7. Choose Serializable when protecting complex predicates or when ensuring every write path follows a guard is difficult.
8. Design error handling for deadlocks, lock timeouts, optimistic conflicts, unique violations, and serialization failures.
9. Test with multiple connections and controlled interleaved schedules.
10. Monitor lock waits, retry rates, serialization failures, and constraint violations after deployment.

## 11. Testing the Same Invariant Across All Four Approaches

For a fair comparison, keep the same initial dataset and the same schedule: two transactions each booking 3 more guests when 6 of 10 seats are taken.

### Testing Pessimistic Locking

1. T1 locks the guard row for room 7.
2. T2 requests the same lock and waits.
3. T1 reads total 6, adds 3, updates data, and commits.
4. T2 acquires the lock and reads the new total 9.
5. T2 sees `9 + 3 > 10` and rejects the booking.

Expected outcome: only T1 succeeds; T2 cannot decide based on the stale total.

### Testing Optimistic Versioning

1. T1 and T2 both read the aggregate row at version 12.
2. T1 performs CAS from version 12 to 13, increments counter to 9, and commits.
3. T2 attempts CAS with version 12.
4. T2 receives a conflict or updates 0 rows.
5. T2 rolls back, re-reads counter 9, and rejects adding 3.

Expected outcome: only one transaction can advance the stale version.

### Testing Constraints

1. Update the counter via an atomic conditional statement.
2. Attempt another statement trying to set `reserved_count = 11`.
3. Verify CHECK rejects value 11.
4. Run two concurrent transactions updating the same counter row and verify neither transaction can push the counter past capacity.

Expected outcome: CHECK protects the aggregate row; concurrency coordination comes from row update conflicts and the UPDATE predicate.

### Testing Serializable

1. T1 and T2 both start Serializable transactions.
2. Both read sum 6 from the reservation predicate for room 7.
3. Both attempt to insert 3 more guests.
4. Commit under an interleaved schedule.
5. Verify the database blocks or aborts at least one transaction due to a serialization conflict.
6. Retry the aborted transaction under a fresh snapshot; re-checking sees sum 9 and rejects.

Expected outcome: no final committed schedule pushes the total above 10.

Tests must run against the actual DBMS and isolation level. Engines differ in locking, dependency detection, and when errors are raised; sequential tests cannot prove concurrent behavior.

## 12. Key Takeaways

- Pessimistic locking acquires locks before checking and forces conflicting transactions to wait; suitable when conflicts are frequent or a guard resource must be serialized.
- Optimistic locking uses a shared version to detect modified data; suitable when conflicts are rare and retrying the whole transaction is acceptable.
- Per-row versions do not protect multi-row invariants when transactions modify different rows. A shared version guard or another mechanism is required.
- PRIMARY KEY, UNIQUE, NOT NULL, and CHECK enforce rules expressible by the database; standard CHECK does not automatically check sums across multiple rows.
- An aggregate row combining conditional UPDATE and CHECK turns a sum invariant into a single shared write point, though all write paths must maintain the counter in the same transaction.
- SERIALIZABLE protects multi-row and predicate dependencies under serializability semantics; applications must handle serialization failures by rolling back and retrying the entire transaction.
- Constraints can be combined with pessimistic locking, optimistic locking, or Serializable to build defense in depth.
- Choose the approach based on invariant scope, contention level, retry feasibility, DBMS semantics, and operational cost.
