# Contention on Aggregate Conditions and Non-Existent Rows

Snapshot Isolation allows each transaction to read a consistent snapshot of the data at a point in time. As a result, read statements generally do not have to wait for other transactions writing data. When two transactions update the same row, many DBMSs apply a write conflict rule: only one transaction commits, while the other must roll back or receive a conflict error.

However, not all contention manifests as two transactions writing the same row. One transaction might check `COUNT`, `SUM`, `MIN`, `MAX`, or a condition over a whole set of rows, then update a separate row. Another transaction might read the same condition and update a different row. The two writes do not touch each other, yet their combined outcome can violate a business rule. A similar situation occurs when a query finds no rows and multiple transactions simultaneously decide to insert a new row.

This lesson explains why Snapshot Isolation can miss aggregate and predicate conflicts, how they arise on non-existent rows, and ways to protect business conditions.

## 1. Which Conflicts Does Snapshot Isolation Detect?

In the common Snapshot Isolation model, a transaction reads data from its snapshot. Changes committed by other transactions after the snapshot is established generally do not appear in subsequent reads of the current transaction. When writing, the system checks for conflicts against concurrent changes. A common rule is **first-committer-wins**: if two transactions modify the same row version, the transaction that commits first can succeed and the other is aborted due to a write-write conflict.

For example, two transactions both update the balance of account `A`:

```text
T1: reads A = 100 from snapshot
T2: reads A = 100 from snapshot
T1: writes A = 90
T2: writes A = 80
T1: COMMIT succeeds
T2: COMMIT rejected due to write conflict on A
```

The system can recognize the conflict because both T1 and T2 write the same row A. But if T1 writes row A and T2 writes row B, the system may see no write-write conflict even though both transactions relied on an aggregate condition involving both A and B.

That is an important limitation: Snapshot Isolation prevents many forms of direct write conflict, but by itself does not guarantee every execution schedule is equivalent to some serial order. A prominent anomaly is **write skew**: two transactions read related data from the same snapshot, then write different rows, causing a business invariant to break.

> Note: snapshot creation timing, write conflict handling, and exact isolation level names depend on the DBMS. The sections below describe behavior according to the Snapshot Isolation model; when applying it, cross-check against the documentation of the database system you use.

## 2. Contention on Aggregate Conditions

An aggregate condition is a condition computed across multiple rows or from a result set, for example:

- The number of doctors on call must always be greater than or equal to 1.
- Total reserved quantity must not exceed capacity.
- Total funds allocated to items must not exceed the budget.
- At least one administrator must remain active.
- Reserved seats on a flight must be fewer than the seats allowed for sale.

These conditions are often checked using `COUNT`, `SUM`, or a predicate-filtered query. They depend on the entire set of rows matching the condition, rather than just one specific row.

### Example: At Least One Doctor Must Always Be On Call

Suppose the `doctor_shift` table stores doctors' on-call status:

| doctor_id | on_call |
| --- | --- |
| 10 | TRUE |
| 20 | TRUE |

The business rule is that at least one doctor must always be on call. T1 wants to take doctor 10 off call; T2 wants to take doctor 20 off call. Each transaction checks the number of doctors on call before updating.

```sql
-- T1
BEGIN;
SELECT COUNT(*)
FROM doctor_shift
WHERE on_call = TRUE;
-- Result from T1's snapshot: 2

UPDATE doctor_shift
SET on_call = FALSE
WHERE doctor_id = 10;
COMMIT;
```

```sql
-- T2 running concurrently with T1
BEGIN;
SELECT COUNT(*)
FROM doctor_shift
WHERE on_call = TRUE;
-- Result from T2's snapshot: 2

UPDATE doctor_shift
SET on_call = FALSE
WHERE doctor_id = 20;
COMMIT;
```

The execution schedule can proceed as follows:

| Step | T1 | T2 |
| --- | --- | --- |
| 1 | Reads snapshot: 2 doctors on call | |
| 2 | | Reads same snapshot: 2 doctors on call |
| 3 | Updates doctor 10 to off call | |
| 4 | | Updates doctor 20 to off call |
| 5 | COMMIT | |
| 6 | | COMMIT |

The two transactions write two different rows. Under Snapshot Isolation, without an additional mechanism detecting predicate conflicts, both can commit. The final result is zero doctors on call, even though each transaction individually observed two doctors on call when checking.

This is write skew. Each transaction satisfied the condition on the snapshot it read, yet combining both writes violates the global condition. Checking `COUNT(*)` does not automatically lock all related rows or create a shared write point for both transactions.

### Example: Total Bookings Exceed Capacity

Suppose a room has a capacity of 10 people. The `reservation` table stores bookings. Two concurrent transactions each want to add 6 guests.

```sql
-- Both T1 and T2 read total booked guests from snapshot
SELECT COALESCE(SUM(guest_count), 0)
FROM reservation
WHERE room_id = 7;
-- Both see current total is 0

-- T1 inserts a new row
INSERT INTO reservation(room_id, guest_count)
VALUES (7, 6);

-- T2 inserts another row
INSERT INTO reservation(room_id, guest_count)
VALUES (7, 6);
```

The two transactions insert two new rows with different primary keys. No existing row is updated by both, so per-row write-write conflict checking does not necessarily detect the problem. If both commit, the total booked guests is 12, exceeding capacity 10.

The common thread in both examples is that the write decision is based on a condition spanning multiple rows, yet each transaction writes to a separate row. The aggregate condition must be protected at the dataset level or converted into a shared conflict point.

## 3. Contention on Predicates and Non-Existent Rows

A predicate is a condition defining a set of rows, such as `email = 'a@example.com'`, `status = 'OPEN'`, or `start_time < :end AND end_time > :start`. A query may return one or more rows, or zero rows.

With MVCC-based Snapshot Isolation, a read query generally sees rows matching the snapshot. If no row satisfies the predicate, that only means the current snapshot contains no matching row. It does not mean the system has locked an empty slot to prevent another transaction from inserting a row matching that condition.

### Example: Two Transactions Creating the Same User

Suppose the application checks whether an email already exists before creating an account:

```sql
-- T1
BEGIN;
SELECT user_id
FROM app_user
WHERE email = 'linh@example.com';
-- No rows

-- T2
BEGIN;
SELECT user_id
FROM app_user
WHERE email = 'linh@example.com';
-- Also no rows in T2's snapshot

-- Both transactions attempt to insert
INSERT INTO app_user(email) VALUES ('linh@example.com');
```

If the table lacks a unique constraint on `email`, two rows can be created. The application checked before inserting, but both checks saw the state before the user existed.

If `UNIQUE(email)` exists, only one instance of that email is accepted. One transaction can insert successfully; the other receives a unique constraint violation error or equivalent when the DBMS checks the unique index. Exact error timing depends on the DBMS, but the database constraint is the true barrier protecting uniqueness.

Example constraint declaration:

```sql
ALTER TABLE app_user
ADD CONSTRAINT uq_app_user_email UNIQUE (email);
```

Checking with `SELECT` before `INSERT` is still useful for giving user-friendly messages, but it cannot replace a unique constraint. The application must handle the case where another transaction inserts the same value in the gap between the two statements.

### Example: No Room Booking Rows in a Time Interval

Suppose a meeting room is booked by time interval. T1 checks whether any meeting overlaps 10:00–11:00. T2 checks the same condition. Both see no matching rows, then insert two different meetings with overlapping times.

```sql
SELECT booking_id
FROM room_booking
WHERE room_id = 3
  AND start_time < TIMESTAMP '2026-11-15 11:00:00'
  AND end_time   > TIMESTAMP '2026-11-15 10:00:00';
```

The condition above searches for overlapping intervals. When the result is empty, there is no specific existing row for `SELECT ... FOR UPDATE` to lock. Two transactions can still insert two new rows, each carrying a different `booking_id`, while violating the rule against overlapping room bookings.

A `UNIQUE(room_id, start_time)` constraint only prevents two rows from having the exact same start time; it does not prevent all overlapping intervals. You need a constraint that accurately expresses the non-overlapping condition, or a mechanism to serialize bookings per `room_id`.

## 4. Why Locking Existing Rows Is Not Enough

Standard row locks protect rows that were found. However, a predicate can describe rows that do not exist yet. For example:

```sql
SELECT *
FROM reservation
WHERE room_id = 7;
```

If the result is empty, there is no specific `reservation` row to lock with a row lock. Another transaction can insert a `room_id = 7` row while the first transaction is still open.

Some DBMSs and isolation levels provide range locks, gap locks, or predicate locks. Those mechanisms protect the range described by the query predicate, including positions where new rows could be inserted. Names and implementations vary:

- **Key-range lock:** locks a range of values in an index, preventing conflicting inserts into that range.
- **Gap lock:** locks the gap between index keys, depending on the DBMS and isolation level.
- **Predicate lock:** records a query predicate to detect or prevent operations that alter the predicate's result set.
- **Serializable Snapshot Isolation (SSI):** can track read/write relationships and abort a transaction when it detects dependency structures risking a non-serial schedule, rather than necessarily blocking all operations upfront.

Not all DBMSs use the same mechanism. One MVCC system may let read queries proceed without traditional row locking; another may use range locks at higher isolation levels. Therefore, do not infer locking behavior solely from the SQL statement or the name `REPEATABLE READ`; consult the specific product's documentation.

## 5. Ways to Protect Aggregate Conditions and Predicates

There is no single approach fitting every condition. Choose a mechanism based on the rule to uphold, DBMS capabilities, and contention level.

### Use Serializable When Correctness Over the Whole Condition Is Required

If a business condition depends on a set of rows or an aggregate result, Serializable is the direct choice when the application needs all transactions to produce outcomes equivalent to a serial execution order.

At the Serializable level, the DBMS must prevent or detect dependencies that make the execution schedule non-serializable. Implementations may use range/predicate locking, or track dependencies and abort a transaction at risk. With SSI, transactions can still run concurrently and read snapshots, yet a transaction may end in a serialization failure when the system detects a dangerous dependency structure.

The application must be ready to rerun the **entire transaction** upon receiving a serialization error. Do not rerun only the final statement inside the old transaction because the snapshot and prior decisions may no longer be valid.

### Use Database Constraints

For rules expressible as constraints, let the database check them where data is written:

- `PRIMARY KEY` or `UNIQUE` for uniqueness.
- `FOREIGN KEY` for referential relationships.
- `CHECK` for single-row conditions.
- Exclusion constraints or an equivalent mechanism to prevent overlapping value ranges, if supported by the DBMS.

A unique constraint is the right approach for the email example. For room booking intervals, an exclusion constraint can express that two intervals for the same room must not overlap on DBMSs supporting this constraint type.

Do not assume a regular `CHECK` can safely inspect `SUM` or `COUNT` across other rows. Many DBMSs restrict CHECK to expressions on the current row; even when using a trigger to compute a sum, the trigger still needs proper synchronization to avoid two transactions both computing on a stale snapshot.

### Create a Coordination Row as a Shared Conflict Point

If multiple transactions need to protect the same rule, you can create a row representing the resource or data group. Every transaction modifying that group must update the coordination row within the same transaction. Thereby, transactions produce a write-write conflict on the same row.

For example, a `room_capacity` table storing used seats and capacity:

```sql
UPDATE room_capacity
SET reserved_count = reserved_count + 6
WHERE room_id = 7
  AND reserved_count + 6 <= capacity;
```

The application checks the updated row count:

- If one row was updated, the seats were reserved successfully.
- If zero rows were updated, the room does not exist or insufficient capacity remains per the condition.
- If two transactions update the same row concurrently, the DBMS must synchronize them with write locks or report a conflict according to the isolation level.

The `room_capacity` row becomes the shared coordination point for all booking transactions for room 7. Ensure every write path updates this row; if one flow inserts a `reservation` while skipping the counter, the total condition can still be broken. Updating the counter and inserting booking details must be in the same transaction to avoid data drift.

A similar approach is updating a `version` column on a parent row or guard row. Updating the guard row creates a shared write conflict, forcing one transaction to be rejected or retried instead of letting both commit on different detail rows. Merely locking the guard without creating a conflicting change may not suffice if a transaction-level snapshot was already established before waiting; verify the DBMS's semantics and snapshot acquisition behavior.

### Use Explicit Locks on a Parent Row or Application Locks

Another option is locking an existing parent row, such as the meeting room row, before checking and inserting the booking. Every transaction booking the same room must follow the same locking convention. You can use `SELECT ... FOR UPDATE` on the parent row, or an advisory lock by room id if supported by the DBMS.

Coordination locking works only if all write flows adhere to it. Furthermore, under Snapshot Isolation, watch when the snapshot is created: a transaction that already took a stale snapshot and then waits on a lock may continue reading stale data after acquiring the lock, depending on the DBMS. To be safe, combine locking with updating the guard row, acquire the snapshot after the lock where the model permits, or use Serializable. Verify exact DBMS behavior before relying on this pattern.

### Turn the Aggregate Condition into an Atomically Updatable Resource

If an aggregate condition is used frequently, you can maintain an aggregate row such as `reserved_count`, `active_admin_count`, or `allocated_amount`. Updating the aggregate value with a conditional statement creates a shared write point the database can synchronize.

Budget example:

```sql
UPDATE project_budget
SET allocated_amount = allocated_amount + :amount
WHERE project_id = :project_id
  AND allocated_amount + :amount <= budget_limit;
```

If the update affects zero rows, the application rejects the allocation. If it succeeds, the application inserts the allocation details in the same transaction. If inserting the details fails, rolling back reverts the aggregate change as well.

This pattern makes all allocations for the same project contend on the same `project_budget` row. It avoids recomputing `SUM` over the whole table, though the aggregate row must be kept consistent with detail rows and can become a hotspot under high write volume.

## 6. Choosing a Handling Approach by Condition Type

| Scenario | Risk under Snapshot Isolation | Typically suitable mechanism |
| --- | --- | --- |
| Email must be unique | Two transactions both see the email does not exist and both insert | `UNIQUE(email)` and handle constraint violation errors |
| Cannot double-book a single timestamp | Two transactions both see the business key does not exist yet | `UNIQUE` on the appropriate business key |
| Room booking intervals must not overlap | Two transactions both see no overlapping interval and insert new intervals | Exclusion constraint, range/predicate locking, or Serializable |
| Total seats must not exceed capacity | Two transactions compute the same stale sum and insert different rows | Atomically updated counter row, guard row with write conflict, or Serializable |
| At least one person must remain on duty | Two transactions read the on-duty count and turn off status on two different rows | Serializable, shared coordination lock, or schema with a shared update point |
| Complex predicate across multiple tables | Transactions read the same dataset yet write different rows | Serializable and testing of all relevant write flows |

Database constraints are usually the final line of defense because every connected application must obey them. Application-layer locks can help coordinate, yet are easy to bypass if another write path does not follow the same convention. Serializable fits well when rules are hard to turn into constraints or shared write points.

## 7. Error Handling and Transaction Retries

When the database rejects a transaction due to serialization failure, deadlock, or unique constraint violation, the application must distinguish error types to respond appropriately.

1. **Serialization failure:** roll back the current transaction and retry the entire transaction with a fresh snapshot, if the operation is safe to retry.
2. **Unique constraint violation:** usually means another transaction created the unique value first. You may report that the resource already exists, fetch the existing record, or apply the appropriate business rule; blind retrying is not always appropriate.
3. **Deadlock victim:** the transaction chosen as victim must roll back. The application can retry the entire transaction with bounded attempts and backoff.
4. **Update condition no longer holds:** if `UPDATE ... WHERE ...` updates zero rows, handle it as a business failure result, such as sold out or over budget.

Retries must be bounded and use appropriate jittered delay to prevent many failed transactions from colliding again simultaneously. If the transaction has external side effects such as sending emails or calling payment services, design idempotency or execute side effects only after the transaction commits successfully.

## 8. How to Test a Write Skew Anomaly

When investigating a seemingly impossible data bug, check whether transactions jointly inspect an aggregate condition while writing to different rows.

A test can be run with two sessions:

1. Seed initial data so the aggregate condition holds, e.g., two doctors are both on call.
2. Open two transactions at Snapshot Isolation or an equivalent level.
3. In both transactions, read the same `COUNT(*)` or `SUM(...)` before writing.
4. Have T1 update one row and T2 update a different row.
5. Commit both in a controlled interleaved schedule.
6. Re-read the data in a new transaction and verify the business invariant.

If both commit and the condition is broken, that indicates write skew or a predicate anomaly. Then repeat the test with Serializable or the chosen coordination mechanism enabled. The expected outcome is that one transaction is blocked or rejected, or one must retry, so the final state still satisfies the rule.

When testing non-existent rows, have two transactions query the same business key and both receive empty results before both attempt to insert. Test both with and without constraints. For time-interval predicates, create two intervals with different start times that still overlap to confirm the constraint truly covers the rule rather than only checking duplicate `start_time` values.

## 9. Key Takeaways

- Snapshot Isolation lets transactions read from a consistent snapshot and typically detects conflicts when they write the same row.
- A `COUNT`, `SUM`, or predicate condition can involve multiple rows; two transactions writing different rows can still jointly violate a business invariant.
- Write skew occurs when transactions read the same state and then write to different rows, making the combined outcome invalid.
- A query returning zero rows does not mean an empty slot was locked. Another transaction can still insert a row matching the predicate.
- `UNIQUE` suits uniqueness; time-interval, total capacity, or minimum count conditions require constraints or synchronization mechanisms that accurately express the rule.
- Serializable can prevent or detect dangerous dependencies; applications must handle serialization failures by rolling back and retrying the entire transaction when appropriate.
- A guard row or aggregate row can create a shared write point, but every update flow must follow the same protocol and be verified against DBMS semantics.
- Do not rely on a pre-write `SELECT` check alone to guarantee a global condition in a concurrent transaction environment.
