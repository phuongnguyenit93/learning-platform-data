# Fixing Write Skew with Explicit Locks or Serializable Isolation

Write skew is a concurrency anomaly that occurs when multiple transactions read a valid shared state, then write to different rows and both COMMIT, causing the combined final data to violate a business invariant. Snapshot isolation can detect two transactions modifying the same row, yet does not necessarily detect cases where they modify different rows based on the same snapshot.

To fix write skew, you must protect the **shared business decision**. You can do this with an explicit lock on a representative row, locking related rows in a deterministic order, atomically updating a counter, or using the SERIALIZABLE mechanism actually provided by your DBMS. The chosen mechanism must cover all write paths that can affect the invariant.

This lesson uses the rule "there must always be at least one doctor on call" as a running example. We will reproduce the write skew schedule, analyze why locking only the modified row does not automatically solve every predicate, build a guard row, compare explicit locks with SERIALIZABLE across DBMSs, and design retries and tests to prove the bug is prevented.

## 1. Start from the Invariant to Protect

### 1.1. Example: Always Having at Least One Person On Call

Suppose a team has two doctors on call. The business rule allows turning off one doctor's on-call status, but forbids turning off the last on-call person.

Invariant:

\[
COUNT(\text{IsOnCall = true}) \ge 1
\]

Initial data:

| DoctorId | IsOnCall |
|---:|---|
| 1 | true |
| 2 | true |

Two concurrent requests each want to turn off one doctor. If each request independently reads the on-call count and decides, both can observe a count of 2 and both conclude the operation is valid.

### 1.2. Why Does Each Transaction Appear Valid on Its Own?

If executed serially:

- T1 reads two doctors on call and turns off doctor 1. Doctor 2 remains.
- T2 reads the new state, sees only one doctor left on call, and rejects turning off doctor 2.

Or in the reverse order, T2 succeeds first and T1 is rejected.

In either order, only one doctor is turned off. The invariant holds.

### 1.3. Write Skew Schedule

When both transactions read the initial snapshot:

~~~text
Initial state: Doctor 1 = ON, Doctor 2 = ON

T1: BEGIN SNAPSHOT
T2: BEGIN SNAPSHOT

T1: reads COUNT(ON) = 2
T2: reads COUNT(ON) = 2

T1: UPDATE Doctor 1 to OFF
T2: UPDATE Doctor 2 to OFF

T1: COMMIT
T2: COMMIT

Final state: Doctor 1 = OFF, Doctor 2 = OFF
~~~

T1 writes only row 1. T2 writes only row 2. Their write sets do not intersect, so same-row write-conflict detection may abort neither transaction.

### 1.4. Wrong Outcomes Do Not Necessarily Throw Exceptions

Both UPDATE statements can return a row count of 1. Both COMMIT successfully. There is no deadlock, no lost update, and no constraint violation.

Only when checking the invariant afterward do you discover the team has nobody left on call. This is why tests must inspect the final business state, not merely HTTP responses or exception counts.

## 2. Identify the Exact Scope to Serialize

### 2.1. Which Data Should Be Locked?

Write skew does not necessarily live on the row being updated. It lives in the condition that transactions read together:

- "At least one person remains on call."
- "Total quota has not exceeded the limit."
- "No existing booking overlaps this interval."
- "No account is currently marked as default."
- "The count of ACTIVE orders has not reached the maximum."

If you lock only the row a transaction is about to modify, two transactions can still lock two different rows and together break a shared rule.

### 2.2. Find a Shared Synchronization Point

There are three common approaches:

1. **Guard row:** a row representing the group, room, account, or resource. Every transaction affecting the invariant must lock or update this row first.
2. **Predicate/range locking:** use SERIALIZABLE or scoped locking reads to protect the search condition, including rows that do not yet exist.
3. **Constraints or atomic updates:** convert the rule into a condition the database can verify atomically, such as UNIQUE, exclusion constraints, or conditional counter updates.

The synchronization point must match the business scope. If the invariant applies per group, lock a guard by `group_id`. If it applies per room, lock by `room_id`.

### 2.3. Avoid Locking More Broadly Than Necessary

If every group in the system shares a single global guard row, unrelated operations must wait for one another.

Examples:

- One guard for the entire system: simple, but high contention.
- One guard per tenant: reduces cross-tenant contention.
- One guard per group/room/account: lets independent groups run concurrently.

Choose granularity matching the invariant scope. Do not split finer to the point where two transactions affecting the same rule lock two different guards.

### 2.4. All Writers Must Follow the Same Protocol

The primary API might lock the guard properly while a batch import, worker, admin tool, or another stored procedure bypasses the guard. In that case, the invariant can still be broken.

List every writer:

- Synchronous APIs.
- Background workers.
- Message consumers.
- Webhooks.
- Batch imports/backfills.
- Admin tools.
- Triggers/stored procedures.
- Reconciliation jobs or manual interventions.

A locking protocol is effective only if every relevant write path participates.

## 3. Approach 1: Using a Guard Row to Protect the Invariant

### 3.1. What Is a Guard Row?

A guard row is a pre-created row representing the scope of an invariant. Transactions wishing to modify data within that scope must acquire a lock on this row before reading and deciding.

Example table:

~~~sql
CREATE TABLE InvariantGuard (
    ScopeId INT PRIMARY KEY,
    Version BIGINT NOT NULL
);
~~~

One row per group:

~~~sql
INSERT INTO InvariantGuard (ScopeId, Version)
VALUES (10, 0), (20, 0);
~~~

Group 10 and group 20 have separate guards. Operations on group 10 do not wait on operations on group 20.

### 3.2. Why Update the Version Column?

Under locking READ COMMITTED, simply locking the guard and holding it until transaction end is usually sufficient if all transactions acquire the lock before reading detail data.

However, under snapshot isolation, a transaction can continue reading the snapshot established before it waited on the lock. Merely waiting on or reading a guard row does not necessarily refresh an older snapshot.

A stronger safeguard is **incrementing Version on the guard row within the same transaction**. Two transactions affecting the same invariant then write to the same row. The DBMS's write-write conflict detector can abort a transaction operating on a stale snapshot.

~~~sql
UPDATE InvariantGuard
SET Version = Version + 1
WHERE ScopeId = @ScopeId;
~~~

`Version` must genuinely change. Do not issue a dummy UPDATE that leaves the value unchanged expecting every DBMS to treat it as a write conflict.

### 3.3. Standard Sequence

For an operation turning off on-call status:

1. Start a transaction.
2. Lock or update the group's guard row.
3. Verify the guard row exists and the update succeeded.
4. Re-read doctor statuses within the group's scope.
5. Check the invariant.
6. Apply the status change.
7. COMMIT.
8. On conflict or deadlock, roll back and retry the entire transaction per policy.

~~~text
BEGIN
  |
  v
Lock/update guard for Group 10
  |
  v
Read current on-call doctors
  |
  v
Would this operation leave at least one ON?
  |                         |
  | yes                     | no
  v                         v
Update selected doctor    Reject operation
  |
  v
COMMIT
~~~

### 3.4. Why Must the Guard Be Acquired Before Reading Data?

If a transaction reads a snapshot first and acquires the guard afterward, the read data may already be stale. In some DBMSs, a snapshot does not change simply because the transaction waited for a lock.

Acquire the guard right at the start of the transaction, before reading the rows your decision depends on. Under snapshot isolation, updating the guard produces a write conflict if a competing transaction updated the guard since the current snapshot began.

### 3.5. No Code Path May Bypass the Guard

For example, the API for turning off a doctor uses the guard, while a batch import updates directly:

~~~sql
UPDATE DoctorShift
SET IsOnCall = 0
WHERE DoctorId = @DoctorId;
~~~

The batch job can break the invariant without creating any conflict on the guard. Encapsulate the protocol in a shared stored procedure/service or restrict direct write privileges so all writers go through the same path.

## 4. Explicit Guard Locking in PostgreSQL

### 4.1. READ COMMITTED with SELECT FOR UPDATE

PostgreSQL can lock the guard row using `SELECT FOR UPDATE`:

~~~sql
BEGIN;

SELECT scope_id
FROM invariant_guard
WHERE scope_id = 10
FOR UPDATE;

-- Read detail data after acquiring the guard.
SELECT doctor_id, is_on_call
FROM doctor_shift
WHERE scope_id = 10;

-- Check invariant, update if valid.

COMMIT;
~~~

Under READ COMMITTED, each statement gets its own snapshot. If the second transaction waits on the guard, after acquiring the lock it runs the subsequent detail SELECT with a fresh snapshot, so it sees committed changes from the earlier transaction.

The row lock is held until the transaction ends. Other transactions requesting conflicting lock modes on the same guard must wait.

### 4.2. Do Not Confuse Row Locking with Stale Snapshot Protection

If a transaction uses REPEATABLE READ or SNAPSHOT semantics, the transaction may already have a fixed snapshot. A `SELECT FOR UPDATE` locks the guard without necessarily updating the guard row.

If the earlier transaction did not modify the guard, the later transaction can wait, acquire the lock, and still continue reading its old snapshot for consistent reads. Therefore, to prevent write skew under snapshot isolation, update a version column on the guard row or use SERIALIZABLE.

Example:

~~~sql
BEGIN ISOLATION LEVEL REPEATABLE READ;

UPDATE invariant_guard
SET version = version + 1
WHERE scope_id = 10;

-- If another transaction already updated the guard after this snapshot,
-- PostgreSQL can return a serialization failure.

SELECT doctor_id, is_on_call
FROM doctor_shift
WHERE scope_id = 10;

-- Check and write changes.

COMMIT;
~~~

When two transactions both update the guard from stale snapshots, one may receive SQLSTATE 40001. That transaction must roll back and restart from the beginning with a fresh snapshot.

### 4.3. PostgreSQL SERIALIZABLE Uses SSI

PostgreSQL SERIALIZABLE uses Serializable Snapshot Isolation (SSI). The engine tracks read-write dependencies that could produce a non-serializable schedule.

In the two-doctor example:

- T1 reads both A and B.
- T2 reads both A and B.
- T1 writes A.
- T2 writes B.

SSI can detect the dangerous dependency structure and abort one transaction with a serialization failure, typically SQLSTATE 40001.

Predicate locks in SSI exist to track dependencies; they do not act like conventional exclusive locks that always force writers to block behind readers.

### 4.4. Handling Serialization Failures

After error 40001:

1. ROLLBACK the current transaction.
2. Start a new transaction at SERIALIZABLE.
3. Re-read the data.
4. Re-check the condition.
5. Re-execute the entire operation.
6. Stop when successful or retry budget is exhausted.

Do not retry only the final UPDATE based on an old COUNT result.

## 5. Explicit Guard Locking in SQL Server

### 5.1. READ COMMITTED with RCSI

When a database enables `READ_COMMITTED_SNAPSHOT`, standard READ COMMITTED queries read the version as of statement start. You can request a lock on the guard row using UPDLOCK and HOLDLOCK:

~~~sql
BEGIN TRANSACTION;

SELECT ScopeId
FROM dbo.InvariantGuard WITH (UPDLOCK, HOLDLOCK)
WHERE ScopeId = @ScopeId;

-- Read detail state after acquiring the guard.
SELECT DoctorId, IsOnCall
FROM dbo.DoctorShift
WHERE ScopeId = @ScopeId;

-- Check and update.

COMMIT TRANSACTION;
~~~

UPDLOCK requests an update lock; HOLDLOCK applies SERIALIZABLE semantics to the table reference. Appropriate locks are held for the transaction's duration. Other transactions using the same guard must wait or conflict depending on lock modes.

Because the detail SELECT executes after acquiring the guard, under READ COMMITTED/RCSI it gets a fresh statement snapshot after the earlier transaction commits.

### 5.2. SNAPSHOT Isolation: Updating the Guard Row

If a session uses SNAPSHOT, you can increment the guard version inside the transaction:

~~~sql
SET TRANSACTION ISOLATION LEVEL SNAPSHOT;
BEGIN TRANSACTION;

UPDATE dbo.InvariantGuard
SET Version = Version + 1
WHERE ScopeId = @ScopeId;

IF @@ROWCOUNT <> 1
BEGIN
    ROLLBACK TRANSACTION;
    THROW 50001, 'Invariant guard not found', 1;
END;

SELECT DoctorId, IsOnCall
FROM dbo.DoctorShift
WHERE ScopeId = @ScopeId;

-- Check and update.

COMMIT TRANSACTION;
~~~

If another transaction already updated the guard since the current transaction's snapshot began, SQL Server SNAPSHOT can return an update conflict, typically error 3960. The conflicted transaction must roll back.

This turns a multi-row dependency into a write conflict on a single shared row. The guard update must occur before reading business data, and every writer must use the same guard.

### 5.3. SERIALIZABLE and Key-Range Locks

SQL Server SERIALIZABLE retains read locks and can use key-range locks to protect predicates. Example checking a reservation interval before INSERT:

~~~sql
SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;
BEGIN TRANSACTION;

IF NOT EXISTS (
    SELECT 1
    FROM dbo.Reservation
    WHERE RoomId = @RoomId
      AND StartTime < @RequestedEnd
      AND EndTime > @RequestedStart
      AND Status = 'ACTIVE'
)
BEGIN
    INSERT INTO dbo.Reservation
        (RoomId, StartTime, EndTime, Status)
    VALUES
        (@RoomId, @RequestedStart, @RequestedEnd, 'ACTIVE');
END
ELSE
BEGIN
    ROLLBACK TRANSACTION;
    THROW 50002, 'Reservation overlaps', 1;
END;

COMMIT TRANSACTION;
~~~

SERIALIZABLE can lock index ranges associated with the predicate to prevent phantoms. Effectiveness and lock breadth depend on indexes and execution plans. A broad scan can increase blocking.

If specific range locking is needed, create an appropriate index and inspect deadlock graphs/lock waits under concurrent load.

### 5.4. UPDLOCK and HOLDLOCK for Predicates

Another approach is using hints on the table reference:

~~~sql
BEGIN TRANSACTION;

IF NOT EXISTS (
    SELECT 1
    FROM dbo.Reservation WITH (UPDLOCK, HOLDLOCK)
    WHERE RoomId = @RoomId
      AND StartTime < @RequestedEnd
      AND EndTime > @RequestedStart
      AND Status = 'ACTIVE'
)
BEGIN
    INSERT INTO dbo.Reservation
        (RoomId, StartTime, EndTime, Status)
    VALUES
        (@RoomId, @RequestedStart, @RequestedEnd, 'ACTIVE');
END;

COMMIT TRANSACTION;
~~~

HOLDLOCK is equivalent to SERIALIZABLE for that table reference. UPDLOCK helps contending transactions acquire update locks earlier. Inspect plans and indexes because an interval predicate may not map cleanly to a simple range on a single index.

## 6. Guard Locking in MySQL InnoDB

### 6.1. SELECT FOR UPDATE

InnoDB supports locking reads:

~~~sql
START TRANSACTION;

SELECT scope_id
FROM invariant_guard
WHERE scope_id = 10
FOR UPDATE;

-- After acquiring the guard, read and check detail data.
SELECT doctor_id, is_on_call
FROM doctor_shift
WHERE scope_id = 10;

-- Apply change if the invariant still holds.

COMMIT;
~~~

`SELECT FOR UPDATE` is a current read and acquires locks on accessed records/index entries. Another transaction trying to update or lock the same guard must wait.

### 6.2. Read Order Matters Under REPEATABLE READ

InnoDB REPEATABLE READ uses a consistent snapshot for plain SELECTs. The snapshot is typically established on the first consistent read.

If a transaction runs a plain SELECT on detail data before locking the guard, the snapshot may already be fixed. Waiting on `SELECT FOR UPDATE` afterward does not automatically refresh the earlier snapshot.

Therefore, with the guard pattern:

1. Start the transaction.
2. Acquire the guard via `SELECT FOR UPDATE` or update the guard.
3. Only then run any needed plain consistent reads.
4. Check and write.
5. Commit.

You can use locking reads for data requiring current state, keeping in mind that locking reads return the current committed version and have different semantics from plain SELECT.

### 6.3. Updating the Guard Version

A clear alternative is:

~~~sql
START TRANSACTION;

UPDATE invariant_guard
SET version = version + 1
WHERE scope_id = 10;

-- Check ROW_COUNT() = 1.
-- Read data and execute operation.

COMMIT;
~~~

`UPDATE` acquires a write lock on the guard. Competing transactions in the same scope must wait. If relying on consistent snapshots, pay attention to InnoDB's consistent read rules and place the guard operation before the first consistent read.

### 6.4. SERIALIZABLE and Next-Key Locks

InnoDB SERIALIZABLE strengthens locking semantics. In applicable cases, range scans can use next-key locks (record + gap) to protect index ranges and prevent phantoms.

Indexes heavily influence lock scope. If a predicate lacks a suitable access path, the engine may scan and lock more records than intended.

Deadlocks can still happen. InnoDB chooses a victim and rolls back the transaction; the application must recognize error 1213/SQLSTATE 40001 and retry the entire transaction.

## 7. Oracle: Using SELECT FOR UPDATE and Checking Semantics

### 7.1. READ COMMITTED

You can lock the guard row:

~~~sql
SELECT scope_id
FROM invariant_guard
WHERE scope_id = :scope_id
FOR UPDATE;
~~~

The row lock is held until COMMIT or ROLLBACK. Transactions in the same scope must wait before reading/writing protected data.

Under READ COMMITTED, statements reading after acquiring the lock can see changes committed before that statement began.

### 7.2. SERIALIZABLE and Snapshot Semantics

Oracle SERIALIZABLE provides transaction-level read consistency and can return ORA-08177 when a transaction attempts to modify a row changed by another transaction after the current transaction began.

However, do not infer solely from the isolation level name that all write skew or predicate anomalies are prevented via the same mechanism as PostgreSQL SSI or SQL Server key-range locks. Test the exact invariant on your Oracle version and use guard rows/constraints where needed.

### 7.3. Updating the Guard Row

Updating a guard version within the same transaction creates a shared write point:

~~~sql
UPDATE invariant_guard
SET version = version + 1
WHERE scope_id = :scope_id;
~~~

If a competing transaction already updated the guard after the current snapshot, Oracle can return ORA-08177. The application must roll back the transaction as a business unit and retry.

### 7.4. Rollback Scope and Retry

Oracle often rolls back only the statement that hit a deadlock or serialization conflict depending on the error's semantics; earlier changes in the transaction may still remain. For business operations requiring atomicity, the application should explicitly roll back the entire transaction before retrying.

Do not mechanically assume PostgreSQL or SQL Server whole-transaction rollback rules apply identically to Oracle.

## 8. Approach 2: Locking Relevant Rows Directly

### 8.1. Lock All Rows Participating in the Decision

If the invariant involves only an existing, well-defined set of rows, you can lock them directly.

PostgreSQL/MySQL:

~~~sql
BEGIN;

SELECT doctor_id, is_on_call
FROM doctor_shift
WHERE scope_id = 10
ORDER BY doctor_id
FOR UPDATE;

-- Check on-call count.
-- Update the chosen row.

COMMIT;
~~~

SQL Server:

~~~sql
BEGIN TRANSACTION;

SELECT DoctorId, IsOnCall
FROM dbo.DoctorShift WITH (UPDLOCK, HOLDLOCK)
WHERE ScopeId = 10
ORDER BY DoctorId;

-- Check on-call count.
-- Update the chosen row.

COMMIT TRANSACTION;
~~~

Locking rows in `DoctorId` order reduces the risk of two transactions acquiring the same set of locks in opposite orders.

### 8.2. Locking Existing Rows Does Not Always Protect Non-Existent Rows

If the predicate is "no reservation overlaps this interval", `SELECT FOR UPDATE` may find zero rows. There is no row lock on a row that does not exist.

To protect empty gaps you need:

- SERIALIZABLE/range locking per your DBMS.
- A pre-existing guard row for the resource.
- Dedicated constraints.
- A data model converting the predicate into a unique key or representative row.

Never rely on `SELECT FOR UPDATE` returning an empty result as an exclusive lock over any future rows that might be inserted.

### 8.3. Lock Acquisition Order Must Be Stable

If one transaction locks Doctor 1 then Doctor 2, while another locks Doctor 2 then Doctor 1, a deadlock can happen.

Establish a global order, such as ascending primary key:

~~~text
Lock scope guard
Lock account rows by AccountId ascending
Lock inventory rows by Sku ascending
Lock order rows by OrderId ascending
~~~

Every code path must obey the same order. Triggers or stored procedures must also be factored into resource ordering.

### 8.4. When Is Direct Locking Appropriate?

Appropriate when:

- The set of rows is small and already exists.
- The rows to lock are known upfront.
- All writers use the same order.
- You want to read and then update those exact rows.
- You do not need to protect broad predicates or non-existent rows.

If the invariant depends on a dynamic set, range, or aggregate, a guard row, constraint, or SERIALIZABLE is usually clearer.

## 9. Approach 3: Using SERIALIZABLE to Protect the Schedule

### 9.1. What Does SERIALIZABLE Do?

Serializable isolation requires the outcome of committed transactions to be equivalent to some valid serial ordering.

A DBMS can achieve this via:

- Acquiring and holding read locks.
- Key-range/gap locks to protect predicates.
- Tracking read-write dependencies and aborting transactions when dangerous cycles are detected.
- Engine-specific hybrid mechanisms.

Not all DBMSs implement SERIALIZABLE in the same way.

### 9.2. PostgreSQL: SSI

PostgreSQL SERIALIZABLE uses SSI. It allows concurrent transactions to read snapshots while tracking read-write dependencies. When a dependency structure that could create a non-serializable schedule is detected, the engine aborts one transaction.

With write skew, one transaction can receive SQLSTATE 40001. This is a serialization failure, not necessarily a deadlock, as no lock-wait cycle is required.

### 9.3. SQL Server: Locks and Key-Range Protection

SQL Server SERIALIZABLE holds read locks until transaction end and uses key-range locks when predicate protection is needed. This can block INSERT/UPDATE operations that would introduce phantoms within the read range.

Indexes and plans determine actual lock breadth. SERIALIZABLE can reduce concurrency and increase blocking and deadlocks if transactions are long or touch many resources.

### 9.4. MySQL InnoDB: Next-Key/Gap Locking

InnoDB SERIALIZABLE applies stronger locking behavior than READ COMMITTED/REPEATABLE READ. Range scans can use next-key locks to protect index ranges.

Inspect indexes, access paths, and lock waits. A query lacking a suitable index can lock far more broadly than expected.

### 9.5. Oracle: Do Not Infer Semantics from the Name

Oracle SERIALIZABLE uses transaction-level consistent reads and detects certain write conflicts with ORA-08177. Because its detection differs from PostgreSQL SSI and SQL Server range locking, reproduce the exact invariant you need to protect on Oracle.

If a predicate is vulnerable to write skew, use an updated guard row, explicit locking, or suitable constraints rather than relying solely on the name SERIALIZABLE.

### 9.6. Set the Isolation Level Before Starting the Transaction

In JDBC, the isolation level must be configured before the transaction starts in the manner supported by your driver/transaction manager:

~~~java
try (Connection connection = dataSource.getConnection()) {
    connection.setTransactionIsolation(Connection.TRANSACTION_SERIALIZABLE);
    connection.setAutoCommit(false);

    try {
        // Read, check, and write the entire business unit.
        connection.commit();
    } catch (SQLException ex) {
        connection.rollback();
        throw ex;
    }
}
~~~

A framework transaction manager may manage connections and isolation instead of raw JDBC code. Verify that the configuration actually applies to the transaction rather than mutating a connection already inside an active transaction.

## 10. Approach 4: Remodeling Data to Turn a Predicate into One Row

### 10.1. Store a Representative Counter

For quotas, instead of having every request run SUM over many rows, store `Used` and `LimitValue` on a single quota row.

~~~sql
UPDATE GroupQuota
SET Used = Used + @Amount
WHERE GroupId = @GroupId
  AND Used + @Amount <= LimitValue;
~~~

If row count is 1, quota is granted. If row count is 0, insufficient quota remains.

Every detail update must accompany the counter change inside one transaction.

### 10.2. Guard Count for On-Call Staff

You can store `OnCallCount` in a group summary row. When turning off a doctor:

~~~sql
UPDATE GroupOnCallSummary
SET OnCallCount = OnCallCount - 1
WHERE ScopeId = @ScopeId
  AND OnCallCount > 1;
~~~

If row count is 1, proceed to update `DoctorShift` in the same transaction. If row count is 0, reject because this is the last on-call person.

The counter and detail rows must update atomically. If one transaction updates the summary without updating `DoctorShift`, or vice versa, data will diverge. Use constraints/triggers/procedures or write permissions to ensure every writer obeys the protocol.

### 10.3. Convert Invariants into Single-Row State

Some rules can be modeled via a single row:

- A reservation slot has a single status and owner.
- A coupon has `remaining_uses`.
- A job has an owner, lease, and fencing token.
- An account has a current version and status.

When multiple transactions update that representative row, the database has an explicit write-conflict point.

### 10.4. Constraints Remain the Best Protection When Expressible

Examples:

- UNIQUE for business keys.
- Partial/filtered unique index for at most one ACTIVE row.
- CHECK for intra-row conditions.
- FOREIGN KEY for referential integrity.
- PostgreSQL exclusion constraint for non-overlapping intervals.

Constraints do not replace every serialization mechanism, but they enforce rules at the database layer against all writers.

## 11. Comparing Approaches

| Approach | What does it protect? | Primary cost | Risks to control |
|---|---|---|---|
| Guard row + lock | An invariant within guard scope | Transactions sharing scope must wait | Writers bypassing the guard |
| Guard row + version update | Converts read dependency into write conflict under SI | Hot row and retries | Stale snapshot, wrong retry scope |
| Direct row locking | An existing set of rows | Locking many rows | Phantoms and lock ordering |
| SERIALIZABLE | Schedule/predicates per DBMS semantics | Blocking or abort/retry | Engine differences, contention |
| Atomic conditional UPDATE | Condition on a single row/counter | Hot row serialization | Counter drifting from detail rows |
| UNIQUE/CHECK/exclusion | Rules expressible via constraints | Index/constraint maintenance | Cannot express all aggregates |
| Application/advisory lock | A business key or resource | Lock lifecycle/coordination | Non-compliant writers, distributed locking |

## 12. Choosing an Approach by Scenario

### 12.1. At Least One Doctor Must Be On Call

Options:

- Guard row per group, updating version before reading.
- Locking a summary row holding `OnCallCount`.
- SERIALIZABLE with the right predicate.
- Modeling a representative status row.

If the system has many independent groups, scope guards by `ScopeId` to avoid locking the entire system.

### 12.2. Total Quota Must Not Exceed Limit

Prefer a quota row with an atomic conditional UPDATE. There is no need to run `SELECT SUM` and compute in the application if a reliable counter can be maintained.

If quota is derived across multiple data types and cannot be safely materialized, use a guard or SERIALIZABLE.

### 12.3. Non-Overlapping Reservations

Prefer a dedicated constraint if the DBMS supports it and the model fits, such as a PostgreSQL exclusion constraint. Otherwise, use SERIALIZABLE/range locking or a guard row per `RoomId`.

Locking existing rows with `FOR UPDATE` does not protect empty intervals if no reservations exist yet.

### 12.4. Only One ACTIVE Record

A partial/filtered unique index can express the rule directly. For example, only one default ACTIVE record per tenant:

~~~sql
CREATE UNIQUE INDEX UX_DefaultActive
ON UserPreference(TenantId, PreferenceType)
WHERE IsDefault = 1 AND IsActive = 1;
~~~

Filtered/partial index syntax varies by DBMS. Use the exact syntax for your engine.

### 12.5. Transfers Across Multiple Accounts

Lock accounts in ascending `AccountId` order or use an appropriate serialization mechanism. Update debit/credit in a single transaction. Enforce balance checks with conditional UPDATEs and ensure a balanced ledger.

Retries must preserve the same transfer ID to avoid double-booking.

## 13. Error Handling and Retries

### 13.1. Explicit Locking Can Cause Blocking or Deadlocks

Guard rows serialize transactions within the same scope. If a transaction holds a guard for a long time, subsequent requests must wait.

Keep transactions short:

- No HTTP calls inside transactions.
- No waiting for user input.
- No large file processing.
- No sleeping for coordination.
- Read/write only the required data.
- Commit as soon as finished.

### 13.2. Serializable Isolation Can Reject a Transaction

Depending on the engine, a transaction may receive:

- PostgreSQL serialization failure: SQLSTATE 40001.
- PostgreSQL deadlock: SQLSTATE 40P01.
- SQL Server deadlock victim: error 1205.
- SQL Server SNAPSHOT update conflict: typically 3960.
- MySQL InnoDB deadlock: error 1213 / SQLSTATE 40001.
- Oracle serialization conflict: ORA-08177.

Error codes must be classified per driver/framework; do not catch every `SQLException` and retry uniformly.

### 13.3. Retry the Entire Transaction

When a transaction fails with a serialization failure or deadlock victim, previously read data may be stale. Safe pattern:

1. Roll back the failed transaction per DBMS semantics.
2. Start a new transaction.
3. Re-read current data.
4. Re-check the invariant.
5. Recompute the decision.
6. Execute all changes.
7. Commit.
8. Stop on success or when retry budget is exhausted.

Do not retry only the final UPDATE statement.

### 13.4. Backoff and Deadlines

Use bounded retries, exponential backoff, and jitter. Total retry time must fit within the request or job deadline.

If many requests retry immediately at the exact same instant, they can create a retry storm and repeat the same conflict.

### 13.5. External Side Effects Outside the Database

Rollback does not undo emails, payment captures, or HTTP calls already executed. For operations with side effects:

- Write an outbox event in the same transaction.
- Publish the event after commit.
- Consumers use inbox/dedup.
- Use a stable idempotency key across retries.
- Reconcile if the COMMIT outcome is uncertain.

## 14. Common Mistakes When Applying Guard Rows

### 14.1. Missing Guard Row

`SELECT FOR UPDATE` on a key that finds no row does not automatically create a shared guard row across all DBMSs/isolation levels.

Pre-create guard rows for each scope, or use an appropriate constraint/serializable mechanism to protect creation.

### 14.2. Only SELECTing the Guard Without Updating Under Snapshot Isolation

Under snapshot isolation, a transaction can continue using its stale snapshot after waiting on a lock. If you want the guard to act as a version conflict point, update a version/counter inside the transaction.

### 14.3. Reading Data Before Locking the Guard

The transaction may have already fixed an old snapshot. Acquire or update the guard before reading data used to make decisions.

### 14.4. Locking the Guard After Calling External Services

If a transaction holds the guard while making HTTP calls, requests in the same scope wait longer. If you call a provider before committing and the transaction rolls back, side effects may persist even though the database recorded nothing.

Decouple external calls via an outbox or idempotent workflow.

### 14.5. Some Writers Bypass the Guard

Batches, admin tools, or triggers can break the invariant. Create shared APIs/stored procedures, restrict write permissions, and test all writers.

### 14.6. Global Guard Row Creates a Hotspot

One guard for the whole system forces unrelated operations to wait on one another. Partition guards to match the exact invariant scope.

### 14.7. Inconsistent Acquisition Order for Multiple Guards

If one transaction acquires guard A then B while another acquires B then A, deadlocks can happen. Sort keys in a deterministic order before acquiring locks.

### 14.8. Checking Only Responses

Two requests can both return success even though the invariant was broken. Always query committed state using an independent connection and run an oracle check.

## 15. Hands-On Exercise: Reproducing and Fixing Write Skew

### 15.1. Preparing Data

SQL Server example:

~~~sql
CREATE TABLE dbo.DoctorShift (
    ScopeId INT NOT NULL,
    DoctorId INT NOT NULL,
    IsOnCall BIT NOT NULL,
    CONSTRAINT PK_DoctorShift PRIMARY KEY (ScopeId, DoctorId)
);

INSERT INTO dbo.DoctorShift (ScopeId, DoctorId, IsOnCall)
VALUES (10, 1, 1), (10, 2, 1);

CREATE TABLE dbo.InvariantGuard (
    ScopeId INT PRIMARY KEY,
    Version BIGINT NOT NULL
);

INSERT INTO dbo.InvariantGuard (ScopeId, Version)
VALUES (10, 0);
~~~

Configure the database to allow SNAPSHOT isolation if reproducing with SQL Server SNAPSHOT.

### 15.2. Reproducing the Bug with Two Sessions

Session A:

~~~sql
SET TRANSACTION ISOLATION LEVEL SNAPSHOT;
BEGIN TRANSACTION;

SELECT COUNT(*) AS OnCallCount
FROM dbo.DoctorShift
WHERE ScopeId = 10 AND IsOnCall = 1;

-- Wait until Session B finishes reading.
UPDATE dbo.DoctorShift
SET IsOnCall = 0
WHERE ScopeId = 10 AND DoctorId = 1;

COMMIT TRANSACTION;
~~~

Session B:

~~~sql
SET TRANSACTION ISOLATION LEVEL SNAPSHOT;
BEGIN TRANSACTION;

SELECT COUNT(*) AS OnCallCount
FROM dbo.DoctorShift
WHERE ScopeId = 10 AND IsOnCall = 1;

-- Proceed only after Session A has also read.
UPDATE dbo.DoctorShift
SET IsOnCall = 0
WHERE ScopeId = 10 AND DoctorId = 2;

COMMIT TRANSACTION;
~~~

To produce an exact schedule, use a test harness with a barrier after SELECT. Do not rely on manually executing two query windows near the same time.

### 15.3. Oracle Before the Fix

~~~sql
SELECT COUNT(*) AS OnCallCount
FROM dbo.DoctorShift
WHERE ScopeId = 10 AND IsOnCall = 1;
~~~

The valid result must be >= 1. If it equals 0, the test reproduced write skew.

### 15.4. Fixing with Guard Version

Session A:

~~~sql
SET TRANSACTION ISOLATION LEVEL SNAPSHOT;
BEGIN TRANSACTION;

UPDATE dbo.InvariantGuard
SET Version = Version + 1
WHERE ScopeId = 10;

IF @@ROWCOUNT <> 1
BEGIN
    ROLLBACK TRANSACTION;
    THROW 50001, 'Guard row missing', 1;
END;

SELECT COUNT(*) AS OnCallCount
FROM dbo.DoctorShift
WHERE ScopeId = 10 AND IsOnCall = 1;

-- Only turn off the doctor if at least one person remains after the operation.
UPDATE dbo.DoctorShift
SET IsOnCall = 0
WHERE ScopeId = 10
  AND DoctorId = 1
  AND IsOnCall = 1
  AND (SELECT COUNT(*)
       FROM dbo.DoctorShift
       WHERE ScopeId = 10 AND IsOnCall = 1) > 1;

COMMIT TRANSACTION;
~~~

Session B follows the exact same sequence and `ScopeId` while updating `DoctorId=2`.

Both transactions write to the guard row. One transaction may be blocked or receive an update conflict depending on snapshot timing and DBMS. On conflict, roll back and retry the entire transaction. On retry, it reads the new state, sees only one doctor left on call, and rejects turning off the last person.

This example illustrates the mechanism. In production code, check the affected row count of the doctor update, distinguish "not found" from "insufficient on-call staff", and execute checks/writes under an atomic protocol.

### 15.5. Simpler Approach with a Summary Row

If the system maintains a reliable `OnCallCount`, you can use:

~~~sql
BEGIN TRANSACTION;

UPDATE dbo.GroupOnCallSummary
SET OnCallCount = OnCallCount - 1
WHERE ScopeId = 10
  AND OnCallCount > 1;

IF @@ROWCOUNT <> 1
BEGIN
    ROLLBACK TRANSACTION;
    THROW 50002, 'Cannot turn off the last on-call doctor', 1;
END;

UPDATE dbo.DoctorShift
SET IsOnCall = 0
WHERE ScopeId = 10
  AND DoctorId = @DoctorId
  AND IsOnCall = 1;

IF @@ROWCOUNT <> 1
BEGIN
    ROLLBACK TRANSACTION;
    THROW 50003, 'Doctor state changed', 1;
END;

COMMIT TRANSACTION;
~~~

Both transactions contend on updating the same summary row. The `OnCallCount > 1` condition is evaluated atomically. Ensure every change to `IsOnCall` updates the summary row in the same transaction.

### 15.6. Fixing with SERIALIZABLE

You can run the same check and update under SERIALIZABLE. The DBMS protects the schedule per engine semantics. Outcomes may include one transaction waiting, hitting a deadlock, or hitting a serialization failure.

After running, verify:

~~~sql
SELECT COUNT(*) AS OnCallCount
FROM dbo.DoctorShift
WHERE ScopeId = 10 AND IsOnCall = 1;
~~~

The invariant must hold. The application must handle aborted transactions by retrying the entire business operation.

## 16. Writing Deterministic Concurrency Tests in Java

### 16.1. One Connection per Actor

Each actor must have its own connection and transaction. Never share a connection or an `EntityManager` participating in the same transaction across two threads.

~~~java
ExecutorService pool = Executors.newFixedThreadPool(2);
CyclicBarrier afterRead = new CyclicBarrier(2);

Callable<Result> actorA = () -> {
    try (Connection connection = dataSource.getConnection()) {
        connection.setAutoCommit(false);
        // Configure isolation per test.
        int count = readOnCallCount(connection, 10);
        afterRead.await(5, TimeUnit.SECONDS);
        return turnOffDoctor(connection, 10, 1, count);
    }
};

Callable<Result> actorB = () -> {
    try (Connection connection = dataSource.getConnection()) {
        connection.setAutoCommit(false);
        // Configure isolation per test.
        int count = readOnCallCount(connection, 10);
        afterRead.await(5, TimeUnit.SECONDS);
        return turnOffDoctor(connection, 10, 2, count);
    }
};
~~~

This is an illustrative skeleton. Each actor must commit on success and roll back in a `finally` block on failure. The controller must collect exceptions and shut down the executor cleanly.

### 16.2. Testing Both the Broken Version and the Fixed Version

Broken version:

- Both actors finish reading before the barrier.
- Both write to two different rows.
- Run under snapshot isolation.
- Confirm a state with zero on-call doctors can occur.

Fixed version:

- Both actors update/lock the same guard before reading data.
- Or run under SERIALIZABLE.
- One operation may hit a conflict/retry.
- The final oracle confirms `OnCallCount >= 1`.

### 16.3. Do Not Assert Which Actor Must Win

The scheduler, DBMS, and deadlock detector may pick different winning transactions. Tests should not hardcode that A always succeeds or B always fails.

Assert instead:

- No final state violates the invariant.
- Each request's outcome obeys the business contract.
- Transaction conflicts are properly classified.
- Retries run inside fresh transactions.
- No duplicate side effects occur.
- Connections returned to the pool have no lingering failed transactions.

### 16.4. Test a Writer Bypassing the Guard

Create an actor simulating a batch/admin job that does not update the guard. The test should demonstrate that a non-compliant write path can break the invariant.

Then move that write path into the shared stored procedure/service or restrict permissions so the protocol cannot be bypassed.

### 16.5. Run on the Production DBMS

H2 or mock repositories do not accurately simulate the lock manager, MVCC, SSI, key-range locks, and rollback semantics of SQL Server/PostgreSQL/MySQL/Oracle.

Run tests on the exact engine, version, isolation level, indexes, triggers, and connection pool closest to production.

## 17. Observing and Measuring Costs After Fixing

### 17.1. Metrics to Monitor

- Lock wait count on the guard.
- Guard hold duration.
- Deadlock count.
- Serialization failure/update conflict count.
- Retry count and retry exhaustion count.
- p95/p99 latency for operations in the same scope.
- Throughput per scope/tenant.
- Long-running open transaction count.
- Invariant violation count during reconciliation.

### 17.2. A Guard Row Can Become a Hot Row

A guard row creates a serialization point. This is intentional to protect invariants, though if scope is too broad, throughput can drop.

Reduce contention by:

- Partitioning guards to match the exact business scope.
- Shortening transactions.
- Minimizing SQL statements after acquiring the guard.
- Making no external service calls inside transactions.
- Locking only the affected scope.
- Considering atomic counters or constraints.
- Avoiding guard updates for operations that cannot affect the invariant.

### 17.3. SERIALIZABLE Can Increase Abort Rates

With SSI, many transactions reading/writing the same data region can generate serialization conflicts. With locking SERIALIZABLE, range locks can increase blocking.

Monitor both latency and retry rates. If retries spike sharply, review transaction duration, indexes, predicate ranges, and the data model.

### 17.4. Do Not Drop Protection Simply Because Benchmarks Lose Throughput

If an invariant has high business value, high throughput with corrupted data is not optimal. Compare protection approaches across:

- Correctness.
- Throughput.
- Tail latency.
- Retry cost.
- Operational complexity.
- Ability for all writers to comply.

## 18. Common Bad Choices

**"Locking the row the transaction is about to modify is enough."**

False. Two transactions can write two different rows and still break an aggregate invariant together. You must lock a shared synchronization point or protect the predicate.

**"SELECT FOR UPDATE on the guard always refreshes the snapshot."**

False. Locking does not automatically change a transaction's snapshot. Under SI, create a write conflict on the guard with a version update or use appropriate SERIALIZABLE mechanisms.

**"SELECT FOR UPDATE finding zero rows already locks the empty gap."**

Not true across all DBMSs/isolation levels. A non-existent row does not automatically create a guard. Use pre-existing representative rows, range locking, or constraints.

**"Only the main API needs to acquire the guard."**

False. Batches, workers, triggers, admin tools, and other stored procedures can also break the invariant.

**"Locking the entire table is simpler."**

It may prevent many schedules, but it crushes concurrency and causes broad contention. Scope locks to the invariant.

**"SERIALIZABLE has the same implementation across all databases."**

False. PostgreSQL SSI, SQL Server key-range locks, and InnoDB next-key locking differ. Oracle also has distinct semantics. Test on the exact engine.

**"If a transaction is aborted, you only need to retry the last SQL statement."**

False. Earlier read decisions may already be stale. Retry the entire transaction.

**"A test updating the same row proves write skew is fixed."**

False. Write skew typically updates different rows. Tests must force two transactions to read the same snapshot before writing different rows.

**"Guard rows create no contention."**

False. A guard is a synchronization point. Choose a sensible scope and measure wait times.

**"A Java mutex protects all instances."**

False. An in-memory mutex only coordinates threads inside a single process. Multiple instances need database locks or distributed coordination with proper leases/fencing tokens.

## 19. Solution Selection and Implementation Checklist

Before releasing:

- Is the business invariant written as a verifiable condition?
- Does the guard scope match the tenant/group/room/resource?
- Does the guard row exist before transactions run?
- Is the guard locked/updated before reading business data?
- Does snapshot isolation produce write conflicts on the guard?
- Does any transaction only lock the guard without creating a version conflict?
- Do all APIs, batches, workers, triggers, and admin paths comply?
- Are there predicates/non-existent rows requiring range protection?
- Are indexes supporting queries and lock scopes appropriate?
- Is acquisition order for multiple locks deterministic?
- Does any transaction hold locks while calling external services?
- Do retries re-execute the entire transaction?
- Do retries have limits, backoff, and idempotency?
- Are there write skew tests using two different rows?
- Are there tests for writers bypassing the guard?
- Does the oracle read committed state using a fresh connection?
- Are lock waits, conflicts, deadlocks, and retries instrumented with metrics?

## 20. End-to-End Process for Fixing a Write Skew Bug

1. **Reproduce the bug.** Use two independent connections and a barrier so both read the same state before writing.
2. **Write the invariant.** Define the condition that must hold after every committed transaction.
3. **Determine scope.** Identify the data group that transactions affect together.
4. **Choose the synchronization point.** Constraint, atomic counter, guard row, explicit row/range lock, or SERIALIZABLE.
5. **Match DBMS semantics.** Verify snapshot timing, lock retention, range protection, and possible errors returned.
6. **Fix all writers.** APIs, workers, batches, and admin paths must follow the same protocol.
7. **Keep transactions short.** Perform no external side effects while holding guards.
8. **Design retries.** Retry the entire transaction after serialization/deadlock conflicts.
9. **Check idempotency/outbox.** Never let retries duplicate side effects.
10. **Write regression tests.** Use deterministic schedules and an oracle against committed data.
11. **Run on the real engine.** Match production version and configuration.
12. **Measure after deployment.** Compare correctness, throughput, latency, lock waits, and retry rates.

## 21. Conclusion

Write skew arises when transactions read a shared condition but write different rows. Locking only the modified rows may create no conflict, yet the combined result breaks the invariant.

The fix is creating a shared synchronization point for the business decision: a guard row updated or locked before reading, direct locks on appropriate rows/ranges, an atomic update on a representative row, constraints, or SERIALIZABLE per your DBMS's actual semantics. Under snapshot isolation, pay special attention to the fact that waiting on a lock alone does not refresh a stale snapshot; updating a guard version turns a read-write dependency into a write conflict.

After fixing, re-run the concurrent schedule using a barrier, check the invariant from an independent connection, and confirm full-transaction retries are safe. A solution that works only for the main API or only under serial execution still fails to protect data in a multi-writer system.
