# Reading a Snapshot Does Not Mean Protecting Multi-Row Invariants

MVCC allows a transaction to read a consistent data *snapshot* without blocking every writing transaction. This mechanism improves concurrency, yet a consistent snapshot does not by itself guarantee that decisions based on that snapshot will preserve every business rule spanning multiple rows.

A common pitfall is **write skew**: two transactions read the same valid state, each modifies a different row, and then both commit. Because they do not overwrite the same row, the DBMS may see no direct write conflict. Nevertheless, the combined outcome of the two transactions violates a global invariant.

## 1. What Does an MVCC Snapshot Guarantee?

MVCC (*Multi-Version Concurrency Control*) retains multiple versions of a row over a period of time. When a transaction reads, the DBMS selects the version matching the transaction's snapshot. Consequently, normal read operations can proceed while other transactions create new versions, rather than always waiting on write locks.

A snapshot lets a query see a consistent data state according to the rules of the active isolation level. The time scope of the snapshot depends on the DBMS and isolation level:

- At **READ COMMITTED**, many DBMSs create a new snapshot for each read statement. Two `SELECT` statements in the same transaction can see two different committed states.
- At **REPEATABLE READ / SNAPSHOT**, consistent reads normally use the same snapshot throughout the transaction.
- At **SERIALIZABLE**, the DBMS must guarantee that transaction outcomes are equivalent to some valid serial execution order. The system may lock, wait, or abort a transaction to uphold this guarantee.

The key point is that a snapshot describes **the data a transaction is permitted to see**. It does not lock every row relevant to a business condition, nor does it guarantee that multiple transactions using the same snapshot will make mutually compatible decisions.

## 2. What Is a Multi-Row Invariant?

An *invariant* is a condition that must always hold for committed data. Some invariants involve only a single row, such as a balance never being negative. Other invariants depend on relationships across multiple rows:

- Every shift must have at least one doctor on duty.
- Total funds allocated across line items must not exceed a project's budget.
- A meeting room must not have two overlapping reservations in time.
- The count of confirmed seats must not exceed an event's capacity.
- An account cannot be concurrently debited by multiple operations if total withdrawals exceed a shared limit.

Such invariants are typically expressed as a condition over a set of rows, such as `COUNT(*)`, `SUM(...)`, or the existence of at least one row satisfying a condition. One transaction can read all necessary rows and observe the condition holds. However, if another transaction also reads the same state and modifies a different subset of rows, the two individual decisions can still make the condition false after both commit.

## 3. Write Skew: Two Transactions Remove the Last On-Call Doctor

Suppose a shift has two doctors. The business rule is:

> Every shift must always have at least one doctor in the on-call state.

Illustrative table:

~~~sql
CREATE TABLE doctor_shift (
    shift_id  BIGINT  NOT NULL,
    doctor_id BIGINT  NOT NULL,
    on_call   BOOLEAN NOT NULL,
    PRIMARY KEY (shift_id, doctor_id)
);
~~~

Initial data for shift 42:

| shift_id | doctor_id | on_call |
|---:|---:|---|
| 42 | 1 | TRUE |
| 42 | 2 | TRUE |

Two transactions run concurrently under snapshot-level isolation. Both check the number of on-call doctors before modifying data.

**Transaction T1:**

~~~sql
BEGIN ISOLATION LEVEL REPEATABLE READ;

SELECT COUNT(*)
FROM doctor_shift
WHERE shift_id = 42
  AND on_call = TRUE;

-- T1 sees 2 doctors on call.
-- The application allows doctor 1 to end their shift.

UPDATE doctor_shift
SET on_call = FALSE
WHERE shift_id = 42
  AND doctor_id = 1;

COMMIT;
~~~

**Transaction T2:**

~~~sql
BEGIN ISOLATION LEVEL REPEATABLE READ;

SELECT COUNT(*)
FROM doctor_shift
WHERE shift_id = 42
  AND on_call = TRUE;

-- T2 also sees 2 doctors on call.
-- The application allows doctor 2 to end their shift.

UPDATE doctor_shift
SET on_call = FALSE
WHERE shift_id = 42
  AND doctor_id = 2;

COMMIT;
~~~

Suppose both `SELECT` statements run before either transaction commits. Both T1 and T2 read a snapshot with two doctors on call. T1 updates doctor 1's row; T2 updates doctor 2's row.

| Order | T1 | T2 |
|---|---|---|
| 1 | Reads snapshot: 2 doctors on call | |
| 2 | | Reads same state: 2 doctors on call |
| 3 | Sets doctor 1 to FALSE | |
| 4 | | Sets doctor 2 to FALSE |
| 5 | Commit | |
| 6 | | Commit |

The two transactions write to **two different rows**. Therefore, they do not necessarily produce a write conflict on the same row. Both can commit successfully in a DBMS and isolation level that allows write skew.

Final state:

| doctor_id | on_call |
|---:|---|
| 1 | FALSE |
| 2 | FALSE |

The invariant "every shift has at least one doctor on call" has been violated.

This is write skew: each transaction made a valid decision based on the snapshot it saw, yet the combined result of the transactions is invalid.

## 4. Why Is Data Still Wrong Without a Write Conflict?

Distinguish the set of data read from the set of data written:

- T1 reads the state of all of shift 42, yet writes only doctor 1's row.
- T2 also reads the state of all of shift 42, yet writes only doctor 2's row.
- The two write sets do not overlap, yet both write decisions depend on the same condition across the entire shift.

Many snapshot isolation mechanisms detect or prevent cases where two transactions modify the same row in a way that causes lost updates. However, if two transactions modify different rows, no direct write conflict may appear. The DBMS cannot infer every business relationship across rows merely by observing which rows are updated.

This can be visualized as follows:

~~~mermaid
flowchart TD
    S["Initial snapshot: doctors 1 and 2 both on call"]
    S --> T1["T1 reads condition: 2 on call"]
    S --> T2["T2 reads condition: 2 on call"]
    T1 --> W1["T1 updates doctor 1 row"]
    T2 --> W2["T2 updates doctor 2 row"]
    W1 --> C["Both transactions commit"]
    W2 --> C
    C --> I["Result: no doctor remains on call"]
~~~

The snapshot remained consistent. The problem lies in the system allowing two independent actions based on the same global condition without a coordination step to protect that condition.

## 5. Distinguishing Write Skew from Other Concurrency Bugs

| Anomaly | Characteristic | Example |
|---|---|---|
| Dirty read | Reading uncommitted data of another transaction | T2 reads a balance updated by T1, then T1 rolls back |
| Non-repeatable read | Re-reading the same row in one transaction and getting a different value | T1 reads balance, T2 updates and commits, T1 reads again |
| Lost update | Two transactions concurrently update the same value; one change can overwrite the other | Two transactions both read quantity 10 and both write 9 |
| Write skew | Transactions read the same condition across multiple rows but write different rows | Two doctors both end their shifts based on a snapshot showing two on call |

Write skew is especially hard to spot because logs may show every `UPDATE` succeeded and no row was overwritten. To detect the bug, you must check the invariant after considering the combined outcome of the transactions.

## 6. Behavior Depends on Isolation Level and DBMS

Do not equate all `REPEATABLE READ` levels or all MVCC modes across DBMSs. Similar isolation level names do not guarantee identical implementations.

| DBMS | Snapshot / Read Behavior | Multi-Row Invariant Protection |
|---|---|---|
| PostgreSQL | `REPEATABLE READ` uses a transaction-level snapshot and can allow write skew when transactions modify different rows. | `SERIALIZABLE` uses Serializable Snapshot Isolation (SSI) to track read-write dependencies; the system can abort a transaction when non-serializability risk is detected. |
| MySQL InnoDB | `REPEATABLE READ` uses a read view for consistent reads. Locking reads and write statements follow separate current-version read rules. | `SERIALIZABLE` provides stronger isolation; row locks and range locks depend on the query, indexes, and execution plan. |
| SQL Server | `SNAPSHOT` lets transactions read consistent versions. `READ_COMMITTED_SNAPSHOT` provides statement-scoped snapshots when using `READ COMMITTED`. | `SERIALIZABLE` uses locks to prevent conflicting changes, including key-range locks when query range protection is needed. |

In PostgreSQL, `REPEATABLE READ` behaves close to snapshot isolation and the on-call doctor scenario can happen. `SERIALIZABLE` adds dependency checks to detect execution schedules that cannot be equivalent to a serial order.

In SQL Server, `SNAPSHOT` can detect conflicts when two transactions update the same row that changed since their snapshots. That does not mean all write skew across different rows is detected. `READ_COMMITTED_SNAPSHOT` is also not equivalent to transaction-level `SNAPSHOT`: its snapshots are scoped per statement.

In InnoDB, distinguish standard consistent reads from locking reads like `SELECT ... FOR UPDATE`. The two read types can see different data versions within the same transaction depending on the isolation level. When investigating, identify the exact statements, indexes, isolation level, and actual lock types.

## 7. How to Protect Multi-Row Invariants

There is no single technique suited to every invariant. Choose a coordination mechanism matching the business condition and DBMS.

### 7.1. Use SERIALIZABLE When Results Equivalent to Serial Execution Are Needed

If a transaction's decision depends on a condition spanning multiple rows, `SERIALIZABLE` is the general choice to ask the DBMS to protect execution schedule correctness.

Example in PostgreSQL:

~~~sql
BEGIN ISOLATION LEVEL SERIALIZABLE;

SELECT COUNT(*)
FROM doctor_shift
WHERE shift_id = 42
  AND on_call = TRUE;

-- Only allow ending the shift if more than 1 person is on call.
UPDATE doctor_shift
SET on_call = FALSE
WHERE shift_id = 42
  AND doctor_id = 1
  AND on_call = TRUE;

COMMIT;
~~~

If a concurrent schedule produces write skew, PostgreSQL SSI can abort one transaction with a serialization failure error. The application must catch this error and rerun the entire transaction in a new transaction.

Handling in other DBMSs may involve lock waits, deadlock detection, or returning serialization errors. Rely on specific error codes of the driver and DBMS.

`SERIALIZABLE` can reduce concurrency or increase transaction retry rates. This level also does not eliminate all deadlocks caused by lock acquisition order. It provides a guarantee on serializable outcomes; the application must still handle aborted transactions.

### 7.2. Lock a Shared Coordinating Row Before Checking the Condition

Another approach is creating a coordinating lock row (*guard row*) for each group of data to protect. Every transaction modifying the group's state must lock the guard row first, and only then read the condition and update detail rows.

For example, given a table:

~~~sql
CREATE TABLE shift_guard (
    shift_id BIGINT PRIMARY KEY
);
~~~

Each shift has exactly one corresponding row in `shift_guard`. With PostgreSQL or MySQL InnoDB at `READ COMMITTED`, you can execute:

~~~sql
BEGIN ISOLATION LEVEL READ COMMITTED;

-- Always lock the guard row before reading shift status.
SELECT shift_id
FROM shift_guard
WHERE shift_id = 42
FOR UPDATE;

-- Read after acquiring the guard lock.
SELECT COUNT(*)
FROM doctor_shift
WHERE shift_id = 42
  AND on_call = TRUE;

-- Application updates only if another person remains on call.
UPDATE doctor_shift
SET on_call = FALSE
WHERE shift_id = 42
  AND doctor_id = 1
  AND on_call = TRUE;

COMMIT;
~~~

If T1 already acquired the guard lock, T2 must wait. Only after T1 commits can T2 acquire the lock and read the state updated by T1. T2 therefore sees only one doctor remains on call and rejects the request to end the shift.

This mechanism protects the invariant only when **every relevant write path follows the exact same protocol**:

1. Acquire the guard row lock first.
2. Read and check the condition after acquiring the lock.
3. Update the detail rows.
4. Commit before releasing the lock.

Do not read a snapshot or check the condition before acquiring the guard lock. With an isolation level using transaction-level snapshots, an earlier read can cause later reads to keep seeing the stale snapshot. Choose an isolation level and read type appropriate for the DBMS.

SQL Server has its own corresponding locking syntax, such as reading the guard row with `UPDLOCK` to hold an update lock within the transaction. Verify specific hints and lock scope per query.

### 7.3. Use an Aggregate Row as an Atomic Synchronization Point

If the invariant can be expressed via a counter or aggregate, you can store that value in a coordinating row and update it with a single conditional statement.

For example, `shift_guard` stores the count of on-call doctors:

~~~sql
CREATE TABLE shift_guard (
    shift_id BIGINT PRIMARY KEY,
    on_call_count INTEGER NOT NULL CHECK (on_call_count >= 1)
);
~~~

When a doctor wants to end a shift, the transaction decrements the counter provided the count is still greater than 1:

~~~sql
BEGIN;

UPDATE shift_guard
SET on_call_count = on_call_count - 1
WHERE shift_id = 42
  AND on_call_count > 1;

-- Application must verify exactly 1 row was updated.
-- Otherwise, ROLLBACK because further decrement is not allowed.

UPDATE doctor_shift
SET on_call = FALSE
WHERE shift_id = 42
  AND doctor_id = 1
  AND on_call = TRUE;

-- If the doctor row UPDATE does not update exactly 1 row,
-- ROLLBACK to revert the counter change as well.

COMMIT;
~~~

Concurrent transactions must all update the same `shift_guard` row. The DBMS will coordinate writes to this row. The second transaction can decrement the counter only after the first write's result is processed; the `on_call_count > 1` condition is evaluated against the value per the DBMS's update rules. If the condition no longer holds, the transaction must roll back.

The counter is trustworthy only when every insert, delete, or doctor status change updates it in the same transaction. If any code path updates `doctor_shift` directly while bypassing `shift_guard`, the two data sources can drift out of sync. A unified write convention, write-permission controls, or encapsulating operations in a suitable stored procedure/service is required.

This approach is useful when an aggregate condition is accessed frequently. In return, the aggregate row can become a contention hotspot under heavy write traffic.

### 7.4. Use Constraints When the Invariant Can Be Expressed Directly

Prefer database-managed constraints if the invariant fits available constraint types:

- `PRIMARY KEY` guarantees primary key uniqueness.
- `UNIQUE` guarantees no duplicate values or value combinations within the constraint scope.
- `FOREIGN KEY` guarantees valid referential relationships.
- `CHECK` guarantees conditions on data that the constraint supports checking.

However, standard `CHECK` constraints fit single-row conditions. Do not assume a `CHECK` expression counting or aggregating other rows will protect a cross-row invariant under all concurrent schedules. For conditions like "every group must have at least one active row," you need coordination mechanisms such as `SERIALIZABLE`, a guard row, or an atomic counter.

### 7.5. Do Not Simply Check in the Application Layer Before Writing

The following pattern is not safe enough when multiple transactions run concurrently:

1. Application runs `SELECT` to check the condition.
2. Application sees the condition is valid.
3. Application decides to allow the update.
4. Application sends `UPDATE` afterward.

The gap between the check step and the write step allows another transaction to modify the data. Both application instances can see the condition hold and both take actions that break it.

Validation in the application layer remains necessary for user-friendly error messages. Yet invariant protection must live inside an atomic mechanism or a synchronization mechanism guaranteed by the database.

## 8. Retrying When the DBMS Aborts a Transaction

When using `SERIALIZABLE` or locking mechanisms, a transaction can be aborted due to serialization failure, deadlock, or update conflict. This is a normal part of concurrency control.

A safe retry workflow should:

1. Accurately identify retryable error types from the DBMS error code or exception.
2. Roll back or close the current transaction.
3. Start a new transaction to re-read the latest state.
4. Rerun the entire business operation, including the invariant check step.
5. Limit the number of attempts and add backoff with increasing wait intervals.
6. Ensure external side effects such as sending emails, charging payments, or publishing messages are not unintentionally duplicated.

Do not rerun only the `UPDATE` statement of an aborted transaction. Earlier decisions were made from a stale snapshot and must be recomputed in the new transaction.

## 9. How to Test for Write Skew

A useful test must control the timing of two transactions so both read the same snapshot before writing.

With the on-call doctor example, a test can be structured as follows:

1. Prepare two doctor rows both with `on_call = TRUE`.
2. Open T1 and T2 at the isolation level under test.
3. Have T1 read the count of on-call doctors; keep the transaction open.
4. Have T2 read the same condition before T1 commits.
5. Have T1 update doctor 1.
6. Have T2 update doctor 2.
7. Commit both and re-check the invariant.

Expected results depend on the protection mechanism:

- With snapshot isolation that allows write skew, the test can show both commit and the invariant is violated.
- With `SERIALIZABLE`, one transaction may wait or be aborted; upon retry, it must re-read the state and reject the operation if only one doctor remains.
- With a guard row, the second transaction must wait for the coordinating lock and then check the new state.
- With an atomic counter, only one decrement from 2 to 1 is accepted; the next attempt must not alter detail data.

Do not test by merely calling the service sequentially twice. If the first transaction has already committed before the second transaction reads, the second transaction sees the new state and will not reproduce write skew.

## 10. Choosing a Mechanism by Invariant Type

| Need | Suitable Mechanism | What Must Be Managed |
|---|---|---|
| Invariant expressible via `UNIQUE`, `FK`, or suitable `CHECK` | Database constraint | Choose the right constraint scope and semantics |
| Multiple transactions read a multi-row condition and then update | `SERIALIZABLE` | Handle serialization failures and retry the entire transaction |
| Operations belonging to one group must be serialized | Guard row | Every writer must lock the same row before reading the condition |
| Condition expressible as a counter or aggregate | Atomic conditional update on aggregate row | Maintain the counter in the same transaction across all write paths |
| Business validation needing friendly messages | Application validation combined with atomic mechanism | Do not rely solely on a `SELECT` check before `UPDATE` |

## 11. Checklist When Designing Multi-Row Invariants

- [ ] Does the business condition depend on multiple rows or a set of rows defined by a predicate?
- [ ] Is the snapshot created at statement scope or transaction scope?
- [ ] Can two transactions read the same state and then update different rows?
- [ ] Does the active isolation level allow write skew?
- [ ] Can the condition be expressed as a database-enforced constraint?
- [ ] If using a guard row, do all write paths lock the same row before reading the condition?
- [ ] If using a counter, do all detail changes update the counter within the same transaction?
- [ ] If using `SERIALIZABLE`, does the application retry the entire transaction after serialization errors?
- [ ] Does testing actually create two overlapping transactions reading the same snapshot?

MVCC helps transactions read consistent data and reduces reads waiting on writes. However, the consistency of a snapshot does not mean decisions across multiple transactions will preserve a multi-row invariant. When a business rule depends on an entire dataset, an explicit coordination mechanism is required: appropriate constraints, `SERIALIZABLE` level, a shared coordinating lock, or an atomic update on an aggregate row.
