# Reproducing Write Skew on a Multi-Row Invariant

*Write skew* occurs when two transactions both read a valid state, each updates a different row, and then both commit. Each individual change looks valid in isolation, but the combined outcome violates a business rule spanning multiple rows.

This lab uses two independent connection sessions to reproduce the bug. We will use the rule: **every shift must always have at least one doctor on call**. After reproducing the issue under snapshot isolation, we re-run with `SERIALIZABLE` to observe how the DBMS rejects a non-serializable schedule.

## 1. Objectives and Experimental Setup

After completing this lesson, you will be able to:

- Run two truly concurrent transactions over two separate connections.
- Control read, write, and commit ordering to reproduce write skew.
- Explain why two `UPDATE` statements on different rows do not necessarily produce a write conflict.
- Distinguish write skew from lost update.
- Compare outcomes under snapshot isolation and `SERIALIZABLE`.
- Test protecting an invariant with a shared guard row.

Run this on a dedicated test database. Never run data reset commands in an environment with production business data. Open two terminal windows or two SQL editor sessions, each using an independent connection to the same database.

The main exercise uses PostgreSQL so you can clearly observe the difference between `REPEATABLE READ` (snapshot isolation in PostgreSQL) and `SERIALIZABLE` (Serializable Snapshot Isolation). The final sections describe adjustments for trying other DBMSs.

## 2. Building the Initial Data

Each row represents one doctor's on-call status for a shift. The primary key consists of `shift_id` and `doctor_id`, so two doctors in the same shift are two distinct rows.

~~~sql
DROP TABLE IF EXISTS doctor_shift;

CREATE TABLE doctor_shift (
    shift_id  BIGINT  NOT NULL,
    doctor_id BIGINT  NOT NULL,
    on_call   BOOLEAN NOT NULL,
    PRIMARY KEY (shift_id, doctor_id)
);

INSERT INTO doctor_shift (shift_id, doctor_id, on_call)
VALUES
    (42, 1, TRUE),
    (42, 2, TRUE);
~~~

Verify the initial state:

~~~sql
SELECT shift_id, doctor_id, on_call
FROM doctor_shift
WHERE shift_id = 42
ORDER BY doctor_id;

SELECT COUNT(*) AS doctors_on_call
FROM doctor_shift
WHERE shift_id = 42
  AND on_call = TRUE;
~~~

Expected result:

| shift_id | doctor_id | on_call |
|---:|---:|---|
| 42 | 1 | TRUE |
| 42 | 2 | TRUE |

`doctors_on_call` equals 2. The business invariant is: the number of doctors on call for shift 42 must always be greater than or equal to 1.

A doctor can end their shift if at least one doctor remains on call after the change. In real applications, count checks are often performed by a service or stored procedure. To observe the anomaly, we will run the checking `SELECT` in each session and then perform separate `UPDATE`s.

## 3. Experiment A: Reproducing Write Skew with Two Sessions

Set both sessions to `REPEATABLE READ`. In PostgreSQL, each transaction reads from a stable snapshot. The critical requirement is that **both sessions must read a count of 2 before either session commits**.

### 3.1. Session 1 — Begin and Read

In the Session 1 window, run:

~~~sql
BEGIN ISOLATION LEVEL REPEATABLE READ;

SELECT COUNT(*) AS doctors_on_call
FROM doctor_shift
WHERE shift_id = 42
  AND on_call = TRUE;
~~~

Result:

~~~text
doctors_on_call
---------------
2
~~~

Keep the transaction open. Do not run `UPDATE` or `COMMIT` yet.

### 3.2. Session 2 — Begin and Read the Same State

In the Session 2 window, run:

~~~sql
BEGIN ISOLATION LEVEL REPEATABLE READ;

SELECT COUNT(*) AS doctors_on_call
FROM doctor_shift
WHERE shift_id = 42
  AND on_call = TRUE;
~~~

Session 2 must also see 2. At this point, both transactions have made decisions based on a state where two doctors are on call.

If Session 2 sees 1, another transaction modified the data or the operation order was wrong. Stop, roll back both sessions, and restore the initial data before continuing.

### 3.3. Session 1 — Update Doctor 1's Row

Switch back to Session 1:

~~~sql
UPDATE doctor_shift
SET on_call = FALSE
WHERE shift_id = 42
  AND doctor_id = 1;
~~~

The `UPDATE` must affect exactly one row. Do not commit yet.

### 3.4. Session 2 — Update Doctor 2's Row

In Session 2:

~~~sql
UPDATE doctor_shift
SET on_call = FALSE
WHERE shift_id = 42
  AND doctor_id = 2;
~~~

The `UPDATE` must also affect exactly one row. The two sessions are modifying two different rows, so there is no direct write conflict on the same row.

### 3.5. Commit Both Sessions

Commit Session 1:

~~~sql
COMMIT;
~~~

Then commit Session 2:

~~~sql
COMMIT;
~~~

With this schedule under PostgreSQL `REPEATABLE READ`, both transactions can commit successfully. Each transaction writes only a distinct row and encounters no same-row update conflict.

Verify the outcome using a fresh session or after both transactions have finished:

~~~sql
SELECT shift_id, doctor_id, on_call
FROM doctor_shift
WHERE shift_id = 42
ORDER BY doctor_id;

SELECT COUNT(*) AS doctors_on_call
FROM doctor_shift
WHERE shift_id = 42
  AND on_call = TRUE;
~~~

Final state:

| shift_id | doctor_id | on_call |
|---:|---:|---|
| 42 | 1 | FALSE |
| 42 | 2 | FALSE |

`doctors_on_call` equals 0. The invariant "every shift must have at least one doctor on call" has been violated, even though both transactions committed successfully.

This is write skew.

## 4. Reading the Schedule and Identifying Why the Bug Occurs

The schedule just executed can be written as follows:

| Order | Session 1 (T1) | Session 2 (T2) |
|---|---|---|
| 1 | BEGIN, establish snapshot S1 | |
| 2 | Reads 2 doctors on call | |
| 3 | | BEGIN, establish snapshot S2 |
| 4 | | Reads 2 doctors on call |
| 5 | Sets doctor 1 to FALSE | |
| 6 | | Sets doctor 2 to FALSE |
| 7 | COMMIT | |
| 8 | | COMMIT |

The two transactions have overlapping read sets: both read the predicate on shift 42 and both see two on-call rows. However, their write sets are disjoint:

- WS(T1) = {doctor_shift(42, 1)}
- WS(T2) = {doctor_shift(42, 2)}

Both write decisions depend on the shared condition "at least two people are still on call". Neither transaction knows that the other is also relying on the exact same condition to let someone else end their shift.

This dependency can be represented as:

~~~mermaid
flowchart TD
    S["Initial state: doctors 1 and 2 are both on call"]
    S --> R1["T1 reads predicate: count is 2"]
    S --> R2["T2 reads predicate: count is 2"]
    R1 --> W1["T1 writes doctor 1 row = FALSE"]
    R2 --> W2["T2 writes doctor 2 row = FALSE"]
    W1 --> C["Both commit"]
    W2 --> C
    C --> B["Invariant violated: 0 doctors on call"]
~~~

Key insight: snapshot isolation typically prevents two transactions from overwriting the same row via update conflicts, but it does not automatically stop two transactions from writing different rows when their decisions depend on the same multi-row predicate.

## 5. Distinguishing Write Skew from Lost Update

Both anomalies can stem from reading stale state, yet their schedule structures differ.

| Criterion | Lost update | Write skew |
|---|---|---|
| Write set | Two transactions write the same row or value | Two transactions write different rows |
| Data read | Usually read the same target value to be updated | Read the same predicate or multi-row relationship |
| Direct write conflict | Can be detected on the same row | May not occur because written rows are distinct |
| Incorrect result | One change is overwritten or lost | Combined outcome violates an invariant |
| Example | Two withdrawals overwrite the balance based on an old value | Two doctors both leave a shift, leaving nobody on call |

In the lost update example, both T1 and T2 write `account.balance`. In write skew, T1 writes doctor 1's row while T2 writes doctor 2's row. Therefore, checking only for write conflicts on the same row is insufficient to protect every multi-row invariant.

## 6. Experiment B: Re-Running Under SERIALIZABLE

Restore the data before re-running:

~~~sql
UPDATE doctor_shift
SET on_call = TRUE
WHERE shift_id = 42;
~~~

Confirm the count is 2. Then start two new transactions at `SERIALIZABLE`.

### 6.1. Both Sessions Read the Snapshot

Session 1:

~~~sql
BEGIN ISOLATION LEVEL SERIALIZABLE;

SELECT COUNT(*) AS doctors_on_call
FROM doctor_shift
WHERE shift_id = 42
  AND on_call = TRUE;
~~~

Session 2:

~~~sql
BEGIN ISOLATION LEVEL SERIALIZABLE;

SELECT COUNT(*) AS doctors_on_call
FROM doctor_shift
WHERE shift_id = 42
  AND on_call = TRUE;
~~~

Both read 2. Do not run `UPDATE` or `COMMIT` in either session until both `SELECT` statements have completed.

### 6.2. Both Sessions Update Their Separate Rows

Session 1:

~~~sql
UPDATE doctor_shift
SET on_call = FALSE
WHERE shift_id = 42
  AND doctor_id = 1;
~~~

Session 2:

~~~sql
UPDATE doctor_shift
SET on_call = FALSE
WHERE shift_id = 42
  AND doctor_id = 2;
~~~

Commit Session 1 first:

~~~sql
COMMIT;
~~~

Then attempt to commit Session 2:

~~~sql
COMMIT;
~~~

PostgreSQL SSI tracks read–write dependencies involving predicates. With this write-skew schedule, the engine must abort one transaction to avoid accepting a non-serializable outcome. One of the two sessions receives a serialization failure, typically SQLSTATE `40001`. The error may be raised at the write statement or at `COMMIT`, depending on the execution schedule and detection point.

Once a transaction receives an error, end it with:

~~~sql
ROLLBACK;
~~~

If the transaction is marked aborted, subsequent statements cannot continue business work inside that transaction.

### 6.3. Retry the Entire Transaction and Re-Check the Condition

Suppose Session 2 was the aborted transaction. Do not re-run only the `UPDATE` for doctor 2. Start a brand new transaction and re-read the state:

~~~sql
BEGIN ISOLATION LEVEL SERIALIZABLE;

SELECT COUNT(*) AS doctors_on_call
FROM doctor_shift
WHERE shift_id = 42
  AND on_call = TRUE;
~~~

This time the result is 1, because the surviving transaction committed doctor 1's shift end.

The business rule only allows the update if the on-call count is greater than 1. Therefore, the application must reject doctor 2's request and not run `UPDATE`. End the new transaction:

~~~sql
COMMIT;
~~~

Re-check:

~~~sql
SELECT doctor_id, on_call
FROM doctor_shift
WHERE shift_id = 42
ORDER BY doctor_id;
~~~

The valid outcome is that one doctor remains on call. `SERIALIZABLE` does not make business decisions on the application's behalf; it rejects an unsafe schedule. The application must retry the entire operation, re-read the data, and re-evaluate the business condition.

## 7. Interpreting Outcomes Across Runs

| Experiment | Observable outcome | Final invariant |
|---|---|---|
| PostgreSQL `REPEATABLE READ` | Both transactions write different rows and can commit | Can be violated |
| PostgreSQL `SERIALIZABLE` | One transaction can be aborted with a serialization failure | Protected if the application retries and re-checks properly |
| PostgreSQL `READ COMMITTED` with a schedule where both SELECTs run before both UPDATEs | Both reads can see 2; both separate UPDATEs can commit | Can be violated |
| PostgreSQL `SERIALIZABLE` where the application ignores errors or fails to retry properly | Transaction is aborted, but application may misreport or leave partial work | Depends on application handling |

Results depend on the exact isolation level and execution schedule. If Session 2 only executes `SELECT` after Session 1 has already committed, it sees 1 doctor remaining on call and rejects the change; that schedule does not reproduce write skew.

## 8. Experiment C: Protecting with a Shared Guard Row

Another approach is to create a row representing the shift itself. Every transaction changing doctor status in that shift must lock the guard row before reading the on-call count.

Create the guard table and seed data:

~~~sql
CREATE TABLE shift_guard (
    shift_id BIGINT PRIMARY KEY
);

INSERT INTO shift_guard (shift_id)
VALUES (42)
ON CONFLICT (shift_id) DO NOTHING;

UPDATE doctor_shift
SET on_call = TRUE
WHERE shift_id = 42;
~~~

Run both sessions at `READ COMMITTED` to illustrate locking. Session 1:

~~~sql
BEGIN ISOLATION LEVEL READ COMMITTED;

SELECT shift_id
FROM shift_guard
WHERE shift_id = 42
FOR UPDATE;

SELECT COUNT(*) AS doctors_on_call
FROM doctor_shift
WHERE shift_id = 42
  AND on_call = TRUE;

-- Only allow the update if on-call count > 1.
UPDATE doctor_shift
SET on_call = FALSE
WHERE shift_id = 42
  AND doctor_id = 1;
~~~

Keep Session 1 open after the `UPDATE`. Do not commit yet so the lock on `shift_guard(42)` remains held.

While Session 1 holds the guard row lock, run Session 2:

~~~sql
BEGIN ISOLATION LEVEL READ COMMITTED;

SELECT shift_id
FROM shift_guard
WHERE shift_id = 42
FOR UPDATE;

-- This SELECT FOR UPDATE must wait for Session 1 to commit.
~~~

While Session 2 is waiting on `SELECT FOR UPDATE`, switch back to Session 1 and run:

~~~sql
COMMIT;
~~~

Only after Session 1 commits does Session 2's `SELECT FOR UPDATE` complete and acquire the lock. Continue in Session 2:

~~~sql
SELECT COUNT(*) AS doctors_on_call
FROM doctor_shift
WHERE shift_id = 42
  AND on_call = TRUE;

-- Current count is now 1.
-- Do not run UPDATE because the business condition no longer holds.

COMMIT;
~~~

The `shift_guard(42)` row is a pre-existing synchronization point, so transactions can lock it even when the set of detail rows being checked may change. This approach is only valid if **every relevant write path acquires the same guard lock before reading the predicate**. Any batch job or service bypassing this convention can still break the invariant.

Under isolation levels using transaction-level snapshots, avoid reading the predicate before acquiring the guard lock. If the snapshot was already established earlier, a read after waiting for the lock may still observe stale state. Acquire the guard lock before the condition-dependent read and verify behavior on the target DBMS.

## 9. Testing on Other DBMSs

The two-session concept remains the same: both transactions must read the same initial state and then write different rows before committing. Exact syntax and behavior depend on the engine.

### 9.1. MySQL InnoDB

Verify both tables use InnoDB and set the isolation level per session:

~~~sql
SET TRANSACTION ISOLATION LEVEL REPEATABLE READ;
START TRANSACTION;

SELECT COUNT(*)
FROM doctor_shift
WHERE shift_id = 42
  AND on_call = TRUE;
~~~

Repeat in the second session. After both read 2, each session updates a different `doctor_id` and commits. With InnoDB and this schedule writing two separate rows, snapshot reads do not automatically cause same-row write conflicts; write skew can be reproduced.

To test stronger protection, try `SERIALIZABLE`, but read the documentation for your specific InnoDB version and record actual behavior of locking reads, gap/next-key locks, and returned errors. Do not deduce results solely from the isolation level name.

### 9.2. SQL Server SNAPSHOT

First, an administrator must enable snapshot isolation on the test database:

~~~sql
ALTER DATABASE [ConcurrencyLab]
SET ALLOW_SNAPSHOT_ISOLATION ON;
~~~

In each session:

~~~sql
SET TRANSACTION ISOLATION LEVEL SNAPSHOT;
BEGIN TRANSACTION;

SELECT COUNT(*)
FROM dbo.DoctorShift
WHERE ShiftId = 42
  AND OnCall = 1;
~~~

After both sessions read 2, update two different rows and commit. Snapshot isolation can allow both transactions to commit because they do not modify the same row. Repeat with `SERIALIZABLE` to observe range locking and differences in blocking behavior.

Do not confuse `READ_COMMITTED_SNAPSHOT` with transaction-level `SNAPSHOT`. These are two distinct row-versioning modes.

### 9.3. PostgreSQL SERIALIZABLE

PostgreSQL does not require enabling a database-level option to use `SERIALIZABLE`. This level is chosen per transaction via `BEGIN ISOLATION LEVEL SERIALIZABLE`. SSI tracks dependencies and can return SQLSTATE `40001`; the application must retry the entire transaction.

When comparing across DBMSs, document the version, engine, isolation level, autocommit setting, indexes, operation schedule, and error codes. Do not treat one engine's behavior as a universal rule for another engine.

## 10. Why Is a Simple CHECK Constraint Not Enough?

A constraint such as:

~~~sql
CHECK (on_call IN (TRUE, FALSE))
~~~

only validates that a single row's value is legal. It cannot enforce that the total number of rows with `on_call = TRUE` in each shift remains greater than or equal to 1.

This is a multi-row invariant. It requires a mechanism that coordinates transactions evaluating that predicate together, such as:

- `SERIALIZABLE` with retries on serialization failure.
- A guard row locked by every writer before reading.
- An aggregate/counter row updated atomically and maintained within the same transaction.
- A specialized constraint if the DBMS provides a constraint type suited to the rule.

Do not place a `COUNT(*)` query inside a trigger and assume the trigger makes the check atomic. A trigger still operates under the isolation level and locking rules of the transaction that fires it.

## 11. Deviations That Prevent Reproducing the Anomaly

If the two sessions do not produce the expected outcome, inspect the operation ordering before drawing conclusions about the engine.

| Symptom | Common cause | How to check |
|---|---|---|
| Session 2 reads 1 instead of 2 | Session 1 committed before Session 2 read | Reset data and re-run; ensure both SELECTs complete before any UPDATE |
| Session 2 blocks on UPDATE | Both transactions accidentally update the same row or a trigger updates a shared row | Verify distinct `doctor_id`s; inspect triggers and lock waits |
| A transaction aborts immediately at REPEATABLE READ | Another writer or extra conflict outside the lab | Close other sessions, reset data, inspect errors and deadlock reports |
| SERIALIZABLE raises no error on a run | Execution windows did not overlap properly or read predicate did not cover written rows | Ensure both read the predicate before writing and check the same shift |
| Final state does not match expected table | UPDATE affected 0/multiple rows or initial data was dirty | Check primary keys, affected row counts, and seed data |
| Session remains in aborted state | An earlier statement errored inside the transaction | Run `ROLLBACK` before starting a new transaction |

Every run should start from a clean data state. Never re-run half of an old schedule after one session has committed or errored.

## 12. Recording Experiment Results

So others can reproduce your results, record:

| Field | Value to capture |
|---|---|
| Database and version | Product name, major/minor/build |
| Storage engine/table type | E.g., InnoDB or disk-based tables |
| Isolation level | REPEATABLE READ, SNAPSHOT, SERIALIZABLE... |
| Session count | Two independent connections |
| Initial data | Both doctors have `on_call = TRUE` |
| Read order | T1 reads 2, then T2 reads 2, before any UPDATE |
| Write order | T1 writes doctor 1; T2 writes doctor 2 |
| Commit order | Note explicitly which session committed first |
| Outcome | Commit/abort, affected row count, SQLSTATE/vendor code |
| Final invariant | Remaining on-call doctors must be at least 1 |

Do not just write "tested SERIALIZABLE". Record the full execution schedule, because a non-overlapping sequential test cannot prove write-skew protection.

## 13. Practice Checklist

- [ ] Created two independent connections to the same test database?
- [ ] Confirmed initial data has exactly two doctors on call?
- [ ] Started transactions at the target isolation level?
- [ ] Both sessions read a count of 2 before either session wrote or committed?
- [ ] Each transaction updated a different doctor row?
- [ ] Committed in the specified order and recorded the results?
- [ ] Inspected the final state and remaining on-call doctor count?
- [ ] Repeated the exact same schedule under `SERIALIZABLE`?
- [ ] Handled serialization failure with `ROLLBACK` and a fresh transaction?
- [ ] Re-read the predicate and re-checked the business rule on retry?
- [ ] Tested a guard row and ensured every writer follows the same protocol?
- [ ] Documented version, engine, isolation level, and error codes for reproducibility?

Two-session experiments demonstrate that write skew occurs when transactions rely on the same multi-row predicate while writing disjoint rows. A consistent snapshot alone does not protect global invariants. Preventing the bug requires a coordination mechanism such as `SERIALIZABLE`, a guard row, or atomic updates on an aggregate row; when the DBMS aborts a transaction, the application must retry the entire business operation and re-evaluate its condition against fresh data.
