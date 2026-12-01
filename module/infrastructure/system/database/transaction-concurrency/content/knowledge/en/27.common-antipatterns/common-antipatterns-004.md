# Assuming Snapshot Isolation Always Guarantees Serializability

Snapshot isolation gives each transaction a consistent view of committed data as of a point in time. This read model avoids dirty reads and generally allows readers not to wait on writers for ordinary data rows. Many DBMSs also detect conflicts when two transactions simultaneously modify the same row based on an older version.

Those properties are very useful, but **snapshot isolation is not synonymous with serializable isolation**. Two transactions can read the same snapshot, write to different rows, and both COMMIT, while the final state violates a business rule spanning multiple rows. This phenomenon is commonly known as **write skew**.

A common mistake is seeing that every transaction reads consistent data, has no dirty reads, and does not overwrite the same row, and then concluding that the execution schedule is equivalent to serial execution. That conclusion is not true in all cases.

This lesson explains the difference between snapshot isolation and serializability, how write skew creates a read-write dependency cycle, real-world examples, how to protect invariants using constraints, guard rows, atomic updates, or SERIALIZABLE, and how to write tests proving the system does not rely on a false assumption.

## 1. Distinguishing snapshot isolation and serializability

### 1.1. What is snapshot isolation?

Under snapshot isolation (SI), a transaction reads committed data versions belonging to its snapshot. Changes made by the transaction itself are also visible within that transaction according to the DBMS's rules.

Conceptually:

- A transaction establishes its snapshot point as defined by the DBMS, typically when the transaction first accesses data.
- Reads observe data committed as of that point.
- Writers create new versions rather than exposing uncommitted data to readers.
- If two transactions contend to update the same row, many SI implementations detect the conflict and abort one transaction.
- Transactions with disjoint write sets can still both commit, even if they read data affecting each other.

A snapshot provides a consistent view of the past. It does not automatically lock every condition or predicate that the transaction read.

### 1.2. What is serializable isolation?

An execution schedule is serializable if the outcome of committed transactions is equivalent to a schedule in which each transaction ran to completion in some serial order.

For example, a concurrent schedule of T1 and T2 must be equivalent to one of two orders:

~~~text
T1 finishes -> T2 finishes
or
T2 finishes -> T1 finishes
~~~

Transactions do not actually have to run one after another. The database may run them concurrently, provided the committed outcome matches a valid serial order.

This condition is stronger than each transaction merely seeing a consistent snapshot. A snapshot can be valid at the start, yet decisions based on that snapshot can conflict in a way that cannot be arranged into any serial order.

### 1.3. Serializable does not mean error-free

Even under SERIALIZABLE, a transaction can:

- Wait on locks.
- Be chosen as a deadlock victim.
- Be aborted due to a serialization failure.
- Require a retry.
- Fail due to UNIQUE, CHECK, or FOREIGN KEY constraints.
- Time out.

The guarantee of this isolation level is that committed transactions adhere to the DBMS's serializable semantics. The database may reject a transaction to uphold that guarantee.

Therefore, the application still needs error handling, rollbacks, full-transaction retries, and idempotency.

### 1.4. Do not equate serializable with strict serializable

Serializable requires outcomes equivalent to some serial order. Strict serializable additionally requires that order to respect the real-time ordering of transactions where one finishes before another starts.

The two concepts are related but not identical. When a distributed system requires real-time ordering guarantees, you must explicitly verify which level of guarantee the DBMS or storage service provides.

## 2. Why can a consistent snapshot still produce wrong results?

### 2.1. Snapshots protect the read view, not every business rule

Suppose an on-call room has two doctors. The rule is that at least one doctor must always be on call.

Initially:

| Doctor | Status |
|---|---|
| A | ON |
| B | ON |

Two transactions begin nearly simultaneously:

- T1 reads that both A and B are on call.
- T2 also reads that both A and B are on call.
- T1 decides to turn off A.
- T2 decides to turn off B.
- T1 and T2 update different rows.
- Both COMMIT.

Result:

| Doctor | Final status |
|---|---|
| A | OFF |
| B | OFF |

Each transaction read a consistent snapshot. Each updated only one row. No two writers wrote to the same row. Yet the invariant "at least one doctor on call" was broken.

### 2.2. Interleaved schedule

~~~text
Initial state: A=ON, B=ON

T1: BEGIN SNAPSHOT
T2: BEGIN SNAPSHOT

T1: read A=ON, B=ON
T2: read A=ON, B=ON

T1: UPDATE A SET status='OFF'
T2: UPDATE B SET status='OFF'

T1: COMMIT
T2: COMMIT

Final state: A=OFF, B=OFF
~~~

If only one transaction ran, it would see the other doctor still on call and could reject the operation. When both read the old state, each transaction's decision looks valid on its own.

### 2.3. This is write skew

Write skew occurs when:

1. Transactions read a dataset related to the same invariant.
2. Each transaction writes to a different set of rows.
3. The individual writes do not collide under SI's write-write conflict detection.
4. When the writes are combined, the final state violates the invariant.

The key point is that **transactions do not need to update the same row to create a logical conflict**.

### 2.4. Same snapshot does not mean the same decision is safe

Snapshot isolation lets T1 and T2 read the same historical state. That can cause both to make a decision based on a condition that held in the snapshot, yet no longer holds once both commit.

A decision like "proceed only if the current total is under the limit" depends on a set of rows, not just one row. If the database does not protect the predicate or a row representing the limit, two transactions can both pass the check.

## 3. Write conflicts and read-write conflicts

### 3.1. Write-write conflict

Two transactions modify the same row:

~~~text
T1 reads row A
T2 reads row A

T1 updates A
T2 updates A

T1 COMMITs
T2 attempts to COMMIT
~~~

Many snapshot isolation implementations use a first-updater-wins or first-committer-wins rule. One transaction may be aborted because the row changed since its snapshot.

This mechanism helps prevent certain lost updates on the same row.

### 3.2. Read-write dependency

T1 reads row B. Later T2 writes row B. If T1 read the old version and T2 committed a new version, T1's decision depended on a value that T2 changed.

This is a read-write dependency. Some literature calls it a read-write anti-dependency.

### 3.3. Write skew needs no write-write conflict

In the on-call doctor example:

- T1 reads A and B, but writes only A.
- T2 reads A and B, but writes only B.

The write sets of the two transactions are disjoint. Same-row conflict detection has no obvious reason to abort either transaction.

However, T1 read B which T2 modified; T2 read A which T1 modified. Two read-write dependencies form a cycle.

### 3.4. Serialization graph

A schedule can be analyzed using a serialization graph. Each node is a transaction; edges represent dependency relationships between two transactions.

For write skew:

- T1 reads old versions of A/B.
- T2 writes B after T1's snapshot.
- T2 reads old versions of A/B.
- T1 writes A after T2's snapshot.

There are two anti-dependency edges:

~~~text
T1 --rw--> T2
T2 --rw--> T1
~~~

The graph contains a cycle. We cannot order T1 before T2 because of the edge T2 -> T1; nor can we order T2 before T1 because of T1 -> T2.

The committed schedule is not equivalent to any serial order. This is why SI does not guarantee serializability in general.

## 4. Example 1: the rule that someone must always be on call

### 4.1. Schema and data

~~~sql
CREATE TABLE dbo.DoctorShift (
    DoctorId INT PRIMARY KEY,
    IsOnCall BIT NOT NULL
);

INSERT INTO dbo.DoctorShift (DoctorId, IsOnCall)
VALUES (1, 1), (2, 1);
~~~

Invariant:

~~~sql
SELECT COUNT(*)
FROM dbo.DoctorShift
WHERE IsOnCall = 1;
~~~

The result after every committed transaction must be greater than or equal to 1.

### 4.2. Session A

~~~sql
SET TRANSACTION ISOLATION LEVEL SNAPSHOT;
BEGIN TRANSACTION;

SELECT DoctorId, IsOnCall
FROM dbo.DoctorShift
WHERE IsOnCall = 1;

-- Here T1 sees both doctors on call.
-- Synchronize with Session B before updating.

UPDATE dbo.DoctorShift
SET IsOnCall = 0
WHERE DoctorId = 1;

COMMIT TRANSACTION;
~~~

### 4.3. Session B

~~~sql
SET TRANSACTION ISOLATION LEVEL SNAPSHOT;
BEGIN TRANSACTION;

SELECT DoctorId, IsOnCall
FROM dbo.DoctorShift
WHERE IsOnCall = 1;

-- Here T2 also sees both doctors on call.
-- Synchronize with Session A before updating.

UPDATE dbo.DoctorShift
SET IsOnCall = 0
WHERE DoctorId = 2;

COMMIT TRANSACTION;
~~~

To reproduce write skew, both sessions must finish reading before either updates. A test harness with a barrier can be used; do not rely on manually running two SQL windows at random.

### 4.4. Why can both commit?

T1 writes `DoctorId=1`. T2 writes `DoctorId=2`. Different rows mean no direct write-write conflict on the same row.

Both checked the condition from the initial snapshot. Without a mechanism protecting cross-row invariants, both can commit and take everyone off call.

### 4.5. Oracle

After both transactions finish, open a new connection:

~~~sql
SELECT COUNT(*) AS OnCallCount
FROM dbo.DoctorShift
WHERE IsOnCall = 1;
~~~

The oracle must verify `OnCallCount >= 1`. Do not merely verify that the two `UPDATE` statements raised no exceptions.

## 5. Example 2: exceeding total quota

### 5.1. Rule

A group has a total quota of 100. Members have already used 90. Two concurrent requests want to increase usage by 7 and 8.

Each request individually reads the sum 90 and sees:

- 90 + 7 <= 100.
- 90 + 8 <= 100.

If the two transactions write to two different member rows, both can commit. The final total is 105.

### 5.2. Schedule

~~~text
Initial total used = 90, limit = 100

T1 snapshot: SUM(used) = 90
T2 snapshot: SUM(used) = 90

T1: increase member A by 7
T2: increase member B by 8

T1 COMMIT
T2 COMMIT

Final total used = 105
~~~

There is no lost update on a single row. The failure lies in the aggregate invariant.

### 5.3. Why checking the sum in the application is not enough

Two transactions can both run `SELECT SUM` from their snapshots. Passing the check at read time does not lock the entire row set or predicate to prevent another transaction from altering the total before writing.

If the limit is a group-wide figure, consider storing the used counter on a representative quota row and updating it atomically.

## 6. Example 3: two overlapping reservations

### 6.1. Rule

In the same room, there must not be two ACTIVE reservations with overlapping time intervals.

With half-open intervals `[start, end)`, two intervals overlap when:

~~~text
A.start < B.end AND B.start < A.end
~~~

### 6.2. Competing schedule

~~~text
T1 checks no schedule overlaps 10:00-11:00
T2 checks no schedule overlaps 10:30-11:30

T1 has not INSERTed yet
T2 has not INSERTed yet

Both see no reservations

T1 INSERTs 10:00-11:00
T2 INSERTs 10:30-11:30

Both COMMIT
~~~

The two transactions insert two different new rows. Relying solely on snapshot reads without a predicate-protection mechanism allows both to succeed.

### 6.3. This is a predicate anomaly

A transaction does not depend only on a specific existing row. It depends on the condition "no row exists with an overlapping interval."

Another transaction can create a new row that invalidates that condition. The first transaction's snapshot does not automatically turn a predicate into an exclusive lock over all possible values that might be inserted.

## 7. Distinguishing SI from other phenomena

### 7.1. Dirty read

A dirty read is reading uncommitted data from another transaction. Snapshot isolation avoids dirty reads by reading committed versions.

### 7.2. Non-repeatable read

A non-repeatable read occurs when a transaction reads the same row twice and observes different values. Snapshot transactions typically preserve the same version across statements, avoiding this anomaly within the snapshot's scope.

### 7.3. Phantom

A phantom is a new or changed row appearing in a predicate query's result between reads.

Snapshot transactions typically retain the same snapshot, so read statements within the transaction do not see phantoms committed after the snapshot. However, that does not mean the predicate is locked to prevent another transaction from inserting rows matching the condition.

Another transaction can still insert a row that causes the business invariant to be violated in the final state. This is a form of write skew / predicate anomaly.

### 7.4. Lost update

A lost update typically involves two transactions updating the same value based on stale data. SI can detect same-row conflicts and abort one transaction.

However, preventing lost updates on the same row does not mean preventing write skew across multiple rows.

### 7.5. Write skew

Write skew is when transactions read a shared dataset but write to disjoint parts of it. Each transaction does not necessarily overwrite the other's changes, yet combining the changes violates the invariant.

This is the classic anomaly proving SI is not equivalent to serializable.

## 8. RCSI is not transaction-level serializability either

### 8.1. READ_COMMITTED_SNAPSHOT in SQL Server

RCSI is a database option that makes standard READ COMMITTED queries read versions as of the start of each statement.

It differs from SNAPSHOT isolation:

| Characteristic | RCSI | SNAPSHOT |
|---|---|---|
| Snapshot | Per statement | Entire transaction |
| Two SELECTs in one transaction | Can see new commits between statements | Same snapshot view |
| Database option | `READ_COMMITTED_SNAPSHOT ON` | `ALLOW_SNAPSHOT_ISOLATION ON` |
| Session isolation | READ COMMITTED | SNAPSHOT |

RCSI reduces reader-writer blocking for ordinary SELECTs, but does not provide a stable snapshot across multiple statements.

### 8.2. Read-then-write under RCSI

Because each statement gets its own snapshot, one transaction can read a condition, and then another transaction changes the data before the first transaction writes.

If logic relies solely on the prior SELECT without atomic UPDATEs, constraints, or appropriate locking, race conditions can still happen.

RCSI must not be treated as a mechanism protecting a cross-row business invariant.

### 8.3. SQL Server SNAPSHOT

SQL Server allows SNAPSHOT isolation when the database enables `ALLOW_SNAPSHOT_ISOLATION`. A transaction gets a transaction-level consistent snapshot and can receive an update conflict when attempting to modify a row changed by another transaction since its snapshot.

This still does not prevent write skew if two transactions write to different rows.

### 8.4. Do not infer semantics from isolation level names across DBMSs

DBMSs may use identical isolation level names with different implementations.

For example:

- PostgreSQL REPEATABLE READ uses snapshot isolation and can allow write skew.
- PostgreSQL SERIALIZABLE adds Serializable Snapshot Isolation (SSI) to detect dependency structures that can lead to anomalies and abort transactions as needed.
- SQL Server SNAPSHOT and RCSI have different snapshot scopes; SERIALIZABLE relies on locks and key-range protection.
- InnoDB REPEATABLE READ has consistent reads, locking reads, gap/next-key locks, and its own semantics; do not label it SI merely from its name.

Always consult documentation for the exact DBMS and version. Test on the production engine instead of assuming the same name implies the same behavior.

## 9. PostgreSQL: REPEATABLE READ and SERIALIZABLE

### 9.1. REPEATABLE READ uses transaction snapshots

PostgreSQL REPEATABLE READ provides a stable snapshot for the transaction. SELECT statements within the transaction see the same committed data state according to that snapshot.

Two transactions can read the same snapshot and update different rows. Since there is no write conflict on the same row, both can commit in a write skew scenario.

### 9.2. Two-session test example

~~~sql
-- Session A
BEGIN ISOLATION LEVEL REPEATABLE READ;

SELECT COUNT(*)
FROM doctor_shift
WHERE is_on_call;

-- After Session B also finishes reading:
UPDATE doctor_shift
SET is_on_call = false
WHERE doctor_id = 1;

COMMIT;
~~~

~~~sql
-- Session B
BEGIN ISOLATION LEVEL REPEATABLE READ;

SELECT COUNT(*)
FROM doctor_shift
WHERE is_on_call;

-- After Session A also finishes reading:
UPDATE doctor_shift
SET is_on_call = false
WHERE doctor_id = 2;

COMMIT;
~~~

Without additional protection, both can commit. Results must be verified with an invariant query after both sessions conclude.

### 9.3. SERIALIZABLE uses SSI

PostgreSQL SERIALIZABLE uses Serializable Snapshot Isolation. It tracks read-write dependencies that could produce a non-serializable schedule. When a dangerous structure is detected, PostgreSQL can abort a transaction with `SQLSTATE 40001`.

This mechanism does not need to turn every SELECT into long-held shared locks like traditional locking SERIALIZABLE. PostgreSQL uses predicate-lock information to track dependencies; these predicate locks do not behave like ordinary exclusive locks that block writers.

### 9.4. The application must retry serialization failures

When PostgreSQL reports `serialization_failure`, the current transaction has failed. The application must:

1. Roll back the transaction.
2. Start a new transaction.
3. Re-read the data.
4. Recompute the decision.
5. Re-execute the entire business unit of work.
6. Bound the retry count and use appropriate backoff.

Do not retry only the final UPDATE based on an old snapshot.

### 9.5. Serializable can abort a transaction even without a deadlock

SSI can detect a dependency cycle without any lock-wait cycle. Therefore, a serialization failure is not a deadlock.

Classify SQLSTATEs and log `deadlock_detected` (`40P01`) separately from `serialization_failure` (`40001`).

## 10. SQL Server: SNAPSHOT and SERIALIZABLE

### 10.1. Enabling SNAPSHOT

The database must allow it:

~~~sql
ALTER DATABASE YourDatabase
SET ALLOW_SNAPSHOT_ISOLATION ON;
~~~

Sessions use:

~~~sql
SET TRANSACTION ISOLATION LEVEL SNAPSHOT;
BEGIN TRANSACTION;

-- Queries read from the transaction snapshot.

COMMIT TRANSACTION;
~~~

### 10.2. Same-row conflict is not predicate protection

SQL Server SNAPSHOT can abort a transaction when it detects a row was updated after its snapshot. However, two transactions updating two different rows can still both commit.

Therefore, same-row tests are insufficient to prove cross-row invariants are protected.

### 10.3. SERIALIZABLE and key-range locks

SQL Server SERIALIZABLE uses locks to protect data and predicate ranges according to the access path. Key-range locks can prevent another transaction from inserting rows into a range the transaction is checking.

Range locking capability depends on indexes and plans. A wide scan query can produce broader range locks than expected and increase blocking/deadlocks.

### 10.4. Deliberate use of UPDLOCK/HOLDLOCK

`UPDLOCK` can be used to serialize read-then-update on a representative row, or `HOLDLOCK` to apply SERIALIZABLE semantics to a specific table reference.

Hints must be used with a clear understanding of resources and transaction scope. Do not add hints arbitrarily as they can introduce new blocking or deadlocks.

## 11. Ways to protect cross-row invariants

### 11.1. Prefer constraints when the rule can be expressed

If a rule can be expressed as a constraint, let the database enforce it where every writer must pass through.

For example:

- UNIQUE for business keys.
- Filtered/partial unique index for a single ACTIVE row.
- CHECK for single-row conditions.
- FOREIGN KEY for referential relationships.
- Exclusion constraints in PostgreSQL for non-overlapping intervals when the model fits.

Constraints have the advantage that batches, APIs, workers, and admin tools must all obey them.

Not every aggregate invariant can be expressed with CHECK. For instance, CHECK is not a general tool for counting other rows in a table. Check DBMS limitations before choosing a constraint.

### 11.2. Atomic conditional UPDATE

If the quota is stored on a single row:

~~~sql
UPDATE dbo.GroupQuota
SET Used = Used + @Amount
WHERE GroupId = @GroupId
  AND Used + @Amount <= LimitValue;
~~~

If row count equals 1, quota is granted. If 0, quota is insufficient or the group does not exist.

The statement checks and updates the same row in a single atomic operation. Two competing requests on the same row are serialized by the DBMS's write mechanism.

This is usually simpler than SELECTing a sum and then updating multiple rows.

### 11.3. Materialize the invariant onto a representative row

If the rule is the total quota of a group, you can store a quota row containing:

- `LimitValue`.
- `Used`.
- `Version`.
- `UpdatedAt`.

Every operation increasing/decreasing quota must update the representative row in the same transaction as the detail rows.

For example:

~~~sql
BEGIN TRANSACTION;

UPDATE dbo.GroupQuota
SET Used = Used + @Amount
WHERE GroupId = @GroupId
  AND Used + @Amount <= LimitValue;

IF @@ROWCOUNT <> 1
BEGIN
    ROLLBACK TRANSACTION;
    THROW 50001, 'Quota exceeded', 1;
END;

INSERT INTO dbo.GroupUsage (GroupId, MemberId, Amount)
VALUES (@GroupId, @MemberId, @Amount);

COMMIT TRANSACTION;
~~~

Ensure every write path updates the quota row. If a batch import skips this step, the invariant can be broken again.

### 11.4. Guard row

A guard row is a representative row locked or updated by every related transaction before checking the invariant.

PostgreSQL example using a row lock:

~~~sql
BEGIN;

SELECT guard_id
FROM invariant_guard
WHERE guard_id = 1
FOR UPDATE;

-- Read detail rows after acquiring the guard.
-- Check invariant and apply changes.

COMMIT;
~~~

SQL Server example:

~~~sql
BEGIN TRANSACTION;

SELECT GuardId
FROM dbo.InvariantGuard WITH (UPDLOCK, HOLDLOCK)
WHERE GuardId = 1;

-- Read detail data, check, and write.

COMMIT TRANSACTION;
~~~

Every transaction that can affect the same invariant must use the same guard row. If one writer skips the guard, it can break the guarantee.

### 11.5. Guard rows under snapshot isolation must create a write conflict

There is an important detail: merely reading or waiting for a lock on a guard row is not necessarily enough if the transaction still holds an old snapshot.

In SI implementations, a transaction can wait on a lock and still continue reading from a snapshot established earlier. If it only acquires a lock without creating a version conflict, the second transaction can continue using stale data.

One design pattern is updating a version/counter on the guard row within the same transaction:

~~~sql
UPDATE invariant_guard
SET version = version + 1
WHERE guard_id = 1;
~~~

If two transactions both update the guard row from the same snapshot, the DBMS's write-conflict mechanism can abort one transaction. The aborted transaction must retry the entire business unit with a fresh snapshot.

This turns a predicate conflict into a write conflict on a shared row. Verify exact DBMS semantics and ensure every writer updates the guard row.

### 11.6. SERIALIZABLE for predicates

If the invariant depends on a condition across multiple rows or the existence of rows in a range, SERIALIZABLE may be the direct choice.

Example: checking no reservation overlaps a time range before INSERT. SERIALIZABLE must protect the predicate according to the DBMS's semantics, not merely lock the rows already found.

Depending on the engine, the mechanism may be key-range locks, predicate tracking/SSI, or an equivalent method. Inspect plans, indexes, and serialization/deadlock errors under concurrent load.

### 11.7. Application locks or advisory locks

An application lock / advisory lock keyed by a business key, such as `room_id` or `group_id`, can be used. This is useful when a predicate has no natural representative row.

Determine:

- Whether the lock lives in the database or a distributed service.
- Session scope vs. transaction scope.
- How it is released when a connection drops.
- Timeouts and deadlock behavior.
- Whether all writers follow the same convention.
- Whether a fencing token is needed when using leases in a distributed system.

An in-memory mutex in one JVM does not protect multiple application instances.

## 12. Choosing a mechanism by invariant type

| Invariant type | Mechanism to consider | Notes |
|---|---|---|
| Unique business key | UNIQUE/partial unique | Normalize keys and tenant scope |
| Single-row condition | CHECK or atomic UPDATE | Put condition directly in UPDATE |
| Quota/total quantity | Counter/guard row + conditional UPDATE | Every writer must update the same row |
| Non-overlapping time intervals | Exclusion constraint or SERIALIZABLE/guard | Define interval boundaries clearly |
| At least one row remains ACTIVE | Guard row, SERIALIZABLE, or remodel | Classic write skew |
| Balanced ledger/totals | Single atomic transaction, constraint/ledger design | Verify both debit and credit |
| A job has only one owner | Atomic claim, lease, and fencing token | Prevent stale workers from continuing to write |
| Multiple statements need same snapshot | SNAPSHOT/REPEATABLE READ | Does not automatically protect predicates |
| Schedule must be serializable | SERIALIZABLE/SSI | Application must handle retries |

## 13. Designing proper retries when serializable aborts a transaction

### 13.1. Retry the entire transaction

A serialization failure indicates the current transaction cannot be accepted under the requested isolation level. Previous read-based decisions may no longer be valid.

Retry pattern:

~~~text
for attempt in 1..maxAttempts:
    BEGIN transaction at SERIALIZABLE
    try:
        read current state
        validate business invariant
        perform all writes
        COMMIT
        return success
    catch serialization/deadlock:
        ROLLBACK if transaction still active
        if attempts exhausted:
            return retryable conflict
        wait with bounded backoff and jitter
~~~

Do not retry only the final statement. Re-read and recompute the entire transaction.

### 13.2. Distinguishing retryable errors from business errors

Safe to retry:

- Serialization failures.
- Deadlock victims if the operation is safe.
- Certain transient lock conflicts per policy.

Do not blindly retry:

- UNIQUE violations indicating another request already created the resource.
- CHECK/FOREIGN KEY violations.
- Validation failures.
- Same idempotency key with a different payload.
- Business rule rejections.

The application must classify SQLSTATE/vendor codes and exception causes.

### 13.3. Backoff and limits

Use:

- Maximum retry count.
- Increasing backoff.
- Jitter.
- Overall deadline.
- Retry count metrics.
- Logging operation ID and attempt number.

Unbounded retries can trigger retry storms and worsen contention.

### 13.4. Side effects outside the database

If a transaction sends emails, calls a payment provider, or publishes messages before committing, retries can duplicate side effects.

Use a transactional outbox, provider-side idempotency keys, and consumer inbox/dedup. Emit side effects only through a recoverable protocol.

### 13.5. Ambiguous COMMIT is a separate case

If the connection drops while COMMIT is in flight, the client may not know whether the transaction committed. Do not handle this like an ordinary serialization failure.

Use an operation ID / idempotency key to query the committed outcome before deciding to re-run.

## 14. Tests proving SI does not automatically guarantee serializability

### 14.1. Same-row test

Create two transactions updating the same row based on an old snapshot.

Goal:

- Verify whether the DBMS detects write-write conflicts per its semantics.
- Verify one transaction is aborted or waits as expected for the engine.
- Verify the application rolls back and retries properly.

This test is not sufficient to test write skew.

### 14.2. Two-different-rows test

Use the "at least one doctor on call" invariant.

Initial data:

~~~sql
INSERT INTO doctor_shift (doctor_id, is_on_call)
VALUES (1, true), (2, true);
~~~

Two actors using separate connections:

~~~text
Actor A:
  BEGIN SNAPSHOT
  SELECT both rows
  Signal read-complete
  Wait barrier
  UPDATE doctor A to OFF
  COMMIT

Actor B:
  BEGIN SNAPSHOT
  SELECT both rows
  Signal read-complete
  Wait barrier
  UPDATE doctor B to OFF
  COMMIT
~~~

The barrier must ensure both transactions finish reading before writing.

### 14.3. Post-test oracle

~~~sql
SELECT COUNT(*)
FROM doctor_shift
WHERE is_on_call = true;
~~~

The result must be `>= 1`.

Run the test under SI to prove write skew can occur with an unprotected design. Then re-run with the protection mechanism and verify the invariant holds.

### 14.4. SERIALIZABLE test

Run the same schedule at SERIALIZABLE. The DBMS may:

- Block one transaction.
- Detect a dependency cycle.
- Pick a transaction to abort.
- Return a serialization/deadlock error.

Do not assert that a specific transaction must win. Assert that the final state preserves the invariant and the application handles aborted transactions properly.

### 14.5. Guard row test

Add a guard row update in each transaction before reading/checking detail data.

Verify:

- Both transactions cannot complete based on the same guard version.
- The losing transaction rolls back/conflicts.
- The retry re-reads the fresh state.
- The final invariant remains true.

### 14.6. Test for a writer bypassing the guard

Intentionally create a write path that does not update the guard row, such as a batch import or admin path. Verify the test detects the broken invariant.

This test proves a guard row is effective only when every writer obeys the protocol.

### 14.7. Predicate insert test

Use two transactions that both check for no overlapping reservations and then INSERT overlapping intervals. Run under SI and SERIALIZABLE/constraints to compare.

The oracle must search for pairs of overlapping ACTIVE intervals. Do not check only the count of successful INSERTs.

## 15. Creating deterministic test schedules in Java

### 15.1. Use independent connections

Each actor must have its own connection and transaction. Never share one connection between two threads.

~~~java
ExecutorService executor = Executors.newFixedThreadPool(2);
CyclicBarrier afterRead = new CyclicBarrier(2);

Callable<Void> actorA = () -> {
    try (Connection connection = dataSource.getConnection()) {
        connection.setAutoCommit(false);
        // Configure isolation per test.
        readBothDoctors(connection);
        afterRead.await(5, TimeUnit.SECONDS);
        turnDoctorOff(connection, 1);
        connection.commit();
    }
    return null;
};

Callable<Void> actorB = () -> {
    try (Connection connection = dataSource.getConnection()) {
        connection.setAutoCommit(false);
        // Configure isolation per test.
        readBothDoctors(connection);
        afterRead.await(5, TimeUnit.SECONDS);
        turnDoctorOff(connection, 2);
        connection.commit();
    }
    return null;
};
~~~

This is an illustrative skeleton. You must roll back in `finally` if the transaction has not committed and collect exceptions from each actor.

### 15.2. Do not use sleep

`Thread.sleep` does not guarantee both transactions finished reading or are holding the exact state required for the test.

Use barriers/latches to control synchronization points. Use timeouts on barriers so tests do not hang indefinitely, though a harness timeout is not proof that the database rolled back.

### 15.3. Oracle uses a fresh connection

After actors finish, use an independent connection to read committed state. Do not read from an actor's open transaction or from an ORM cache.

### 15.4. Record each actor's outcome

Explicitly record:

- Successful commit.
- Serialization failure.
- Deadlock victim.
- Constraint violation.
- Timeout.
- Connection loss.
- Rollback failure.

A test can pass even if one actor is aborted, provided that outcome is part of the contract and the final invariant is preserved.

## 16. Questions to ask before choosing SNAPSHOT

- Does the transaction read one row or a set of rows?
- Does the business rule depend on a sum, count, range, or "non-existence"?
- Can two transactions write different rows while affecting the same rule?
- Is there a guard row or aggregate counter?
- Do all writers follow the same protocol?
- Does the database detect same-row write conflicts?
- Does the isolation level detect read-write cycles or only write-write conflicts?
- Is a snapshot needed per statement or for the entire transaction?
- Can the invariant be expressed via UNIQUE/CHECK/exclusion constraints?
- Can the logic be turned into an atomic conditional UPDATE?
- Does the DBMS's SERIALIZABLE use locking or SSI?
- Does the application already retry entire transactions?
- Do side effects have idempotency/outbox?
- Do tests simulate two transactions reading the same snapshot and writing different rows?

## 17. Common misconceptions

**"A consistent snapshot means a transaction is equivalent to running alone."**

False. A snapshot is a stable read view. Other transactions can still write different rows that invalidate the current transaction's decision.

**"No lost updates means no anomalies."**

False. SI can prevent same-row write conflicts while still permitting multi-row write skew.

**"If every transaction checks the condition before writing, the condition always holds."**

False. Two transactions can both check from a stale snapshot. The condition must be protected by constraints, locks, atomic updates, or a serializable mechanism.

**"If every transaction reads the same snapshot, the final result must match a serial order."**

False. Write skew creates a read-write dependency cycle so no valid serial order exists.

**"RCSI and SNAPSHOT are the same."**

False. RCSI typically creates a snapshot per statement; SNAPSHOT creates a transaction-level snapshot. Both still require protecting write invariants.

**"REPEATABLE READ is always equivalent to SI across all DBMSs."**

False. Isolation level names are insufficient to infer semantics. Read the documentation for your engine and version.

**"SERIALIZABLE never aborts transactions."**

False. A DBMS can block, detect deadlocks, or abort serialization conflicts to uphold serializable guarantees.

**"Only the rows that were read need to be locked."**

False. An invariant may depend on a predicate or non-existent rows. You must protect the range/predicate or use an appropriate guard row/constraint.

**"A guard row only needs SELECT FOR UPDATE."**

Not always sufficient under snapshot isolation. If a transaction retains an old snapshot after waiting on a lock, it may continue using stale data. Guard designs must create a write conflict or use SERIALIZABLE per DBMS semantics.

**"Retrying one UPDATE statement is enough."**

False. Read data and prior decisions may be stale. Retries generally must re-run the entire transaction.

**"Running sequential tests is enough."**

False. Write skew appears only when transactions read the same snapshot before writing. Barrier-based concurrency tests are required.

**"Every DBMS handles write skew the same way."**

False. Mechanisms and isolation level names differ. Run tests on your production DBMS and document configuration.

## 18. Process for choosing an isolation level and protecting invariants

1. **Write down the business invariant.** Define the condition that must hold after every committed transaction.
2. **Identify the data scope.** Single row, multiple rows, aggregate, predicate, or time interval.
3. **List all writers.** APIs, batches, workers, triggers, consumers, and admin tools.
4. **Look for write skew schedules.** Two transactions reading state and writing different rows.
5. **Check constraints.** Use UNIQUE, CHECK, FK, or exclusion constraints if expressible.
6. **Prefer atomic updates.** Combine checks and modifications into one conditional statement where appropriate.
7. **Consider a guard row.** Every writer must update/lock the same representative row.
8. **Consider SERIALIZABLE.** Use when predicates or the entire execution schedule must be protected.
9. **Design retries.** Retry the whole transaction with bounded attempts and backoff.
10. **Protect side effects.** Use idempotency and outbox/inbox.
11. **Write deterministic tests.** Force two transactions to read the same snapshot before writing.
12. **Run on the actual engine.** Matching version, isolation, indexes, driver, and connection pool.
13. **Verify with an oracle.** Check the invariant after all transactions finish.
14. **Monitor production.** Track serialization failures, deadlocks, retries, lock waits, and invariant violations.

## 19. Decision matrix

| Requirement | Snapshot isolation | Serializable |
|---|---|---|
| Read committed data consistently | Yes | Yes |
| Avoid dirty reads | Yes | Yes |
| Keep a stable view across multiple statements | Usually yes in transaction-level SI | Yes per transaction semantics |
| Detect same-row write conflicts | Usually yes | Yes |
| Prevent all write skew | No | Yes, if transactions run properly within serializable scope |
| Protect predicates/ranges | Not automatic | Yes per DBMS semantics |
| Can abort transactions | Yes on write conflicts | Yes on deadlocks/serialization conflicts |
| Version/lock overhead | Version store and conflict handling | Engine-dependent: range locks or SSI/predicate tracking |
| Retries may be needed | Yes | Yes |

This table is conceptual guidance. Verify exact DBMS semantics because snapshot isolation and serializable are implemented differently across systems.

## 20. Conclusion

Snapshot isolation provides a consistent view and generally prevents direct write conflicts on the same row. However, a business invariant can depend on multiple rows or a predicate. Two transactions reading the same stale snapshot and writing different rows can both commit and produce write skew.

To protect such rules, define the invariant first, identify competing read-write schedules, and pick the appropriate mechanism: constraints, atomic conditional updates, a guard row with a write conflict, or SERIALIZABLE. When the database aborts a transaction due to a serialization conflict, the application must retry the entire business unit with fresh data. Finally, verify with deterministic concurrency tests on the exact production DBMS and configuration; a test updating only the same row is not enough to prove snapshot isolation is serializable.
