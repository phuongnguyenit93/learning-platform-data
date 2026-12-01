# Reproducing Lost Update via a Read–Compute–Write Sequence

**Lost update** occurs when two transactions both read the same stale value, independently compute new values in the application layer, and each writes back the full value. The later write can overwrite the earlier transaction's result, causing one change to be lost even though both transactions commit successfully.

This lab uses two independent database sessions to reproduce the bug in exact sequence: **read → compute → write**. Next, we switch the write strategy to an atomic update, a pessimistic lock, or a version check to observe how the anomaly is prevented. The focus is on observing the interleaving between two sessions and understanding why an otherwise valid `UPDATE` statement can overwrite data if the submitted value was calculated from a stale read.

## 1. Objectives and Experimental Setup

After completing this exercise, you will be able to:

- Open two independent sessions and step through two transactions one operation at a time.
- Construct a deterministic interleaving so both sessions read the same initial value.
- Compute new values in the application layer and write absolute values to reproduce a lost update.
- Compute the expected result and compare it against the actual outcome after both commits.
- Fix the bug using an update based on the current value inside the database.
- Fix the bug using `SELECT ... FOR UPDATE` or an equivalent locking mechanism.
- Use an optimistic version column to detect writes based on stale data.
- Recognize how isolation levels can alter the outcome of the same execution schedule.

We use PostgreSQL at `READ COMMITTED` for the main experiment because its behavior is easy to observe: a plain `SELECT` does not hold row locks after the statement ends, and each statement under `READ COMMITTED` takes a fresh snapshot. You can run this with two `psql` windows, two SQL client tabs, or two distinct physical connections.

**Important:** the two windows must use two different connections/sessions. Two application tabs sharing one connection or one transaction do not produce the intended concurrency experiment.

## 2. Preparing the Test Table

Run the setup once in an administrative session before opening sessions A and B:

```sql
DROP TABLE IF EXISTS account_demo;

CREATE TABLE account_demo (
    account_id INTEGER PRIMARY KEY,
    balance    INTEGER NOT NULL CHECK (balance >= 0),
    version    INTEGER NOT NULL DEFAULT 0
);

INSERT INTO account_demo (account_id, balance, version)
VALUES (1, 100, 0);

SELECT * FROM account_demo;
```

Initial state:

| account_id | balance | version |
|---:|---:|---:|
| 1 | 100 | 0 |

Suppose two independent business requests withdraw money from this account concurrently:

- T1 wants to subtract 10.
- T2 wants to subtract 20.

If both succeed, the correct final balance must be:

```text
100 - 10 - 20 = 70
```

`balance` uses integers so the exercise stays focused on concurrency without noise from currency rounding rules. In production systems, monetary data types should be chosen in minor units or an appropriate `NUMERIC/DECIMAL` precision.

## 3. Opening Two Independent Sessions

Open two terminal windows and connect to the same database. For example with `psql`:

```bash
psql "host=localhost port=5432 dbname=demo user=demo_user"
```

Run that command twice to establish two separate connections. You can label them for easy identification:

```sql
-- Run in session A
SET application_name = 'lost-update-session-A';

-- Run in session B
SET application_name = 'lost-update-session-B';
```

Do not run both flows inside a single connection. We need transaction state and read values to remain independent between the two sessions.

## 4. Experiment 1: Reproducing Lost Update

In this experiment, each session reads the balance, computes the new balance itself, and sends an absolute value in `UPDATE`. Neither session locks the row during its plain read.

### Step 1: Session A Reads and Computes

Run in session A:

```sql
BEGIN ISOLATION LEVEL READ COMMITTED;

SELECT balance
FROM account_demo
WHERE account_id = 1;
```

The result is `100`. Application A keeps this value in memory and calculates:

```text
balance_A_new = 100 - 10 = 90
```

Pause session A here. Do not run `UPDATE` or commit yet.

### Step 2: Session B Also Reads and Computes

Run in session B:

```sql
BEGIN ISOLATION LEVEL READ COMMITTED;

SELECT balance
FROM account_demo
WHERE account_id = 1;
```

Session B also receives `100`, because A has not written its change yet. Application B calculates:

```text
balance_B_new = 100 - 20 = 80
```

Pause B. At this point, both applications believe the current value is 100, even though each holds a different pending calculation.

### Step 3: Session A Writes and Commits

Return to session A:

```sql
UPDATE account_demo
SET balance = 90
WHERE account_id = 1;

COMMIT;
```

The database stores `balance = 90`.

### Step 4: Session B Writes the Value Computed from Stale Data

Return to session B:

```sql
UPDATE account_demo
SET balance = 80
WHERE account_id = 1;

COMMIT;
```

The database stores `balance = 80`. B's statement overwrites 90 with 80 because the application sent an absolute value computed from its initial read.

### Step 5: Verify the Result

Run in any session:

```sql
SELECT account_id, balance
FROM account_demo
WHERE account_id = 1;
```

Result:

| Outcome | Balance |
|---|---:|
| Initial value | 100 |
| T1 subtracting 10 per T1's calculation | 90 |
| T2 subtracting 20 per T2's calculation | 80 |
| Correct value if both withdrawals are applied | **70** |
| Actual value after lost update | **80** |

T1's effect was lost. Both T1 and T2 reported successful commits, yet the system reflects only the subtraction of 20. `CHECK (balance >= 0)` does not catch this bug because 80 is still a valid value under the constraint.

## 5. Execution Schedule of the Two Sessions

The interleaving just executed can be illustrated as follows:

```text
Session A                         Session B
------------------------------    ------------------------------
BEGIN                             BEGIN
SELECT balance -> 100             SELECT balance -> 100
Compute 100 - 10 = 90             Compute 100 - 20 = 80
UPDATE balance = 90
COMMIT
                                  UPDATE balance = 80
                                  COMMIT

Final result: balance = 80
```

The problem lies in each application performing arithmetic on a local copy of the read value. `UPDATE balance = 80` does not tell the database "subtract 20 from the current value"; it says "set balance to 80". Therefore, even if the current value has changed from 100 to 90, the statement still replaces it with 80.

This is a lost update following the application-tier read–compute–write pattern. The two `UPDATE` statements do not even need to execute at the exact same instant. As long as B's read happens before A commits and B's write happens after A commits, B can still overwrite A's result.

## 6. Experiment 2: Using an Atomic Update

One fix is to let the database perform the transformation on the current value rather than sending back a value computed from a prior read.

Reset the data in one session after both previous transactions have ended:

```sql
UPDATE account_demo
SET balance = 100,
    version = 0
WHERE account_id = 1;
```

Session A runs:

```sql
BEGIN;

UPDATE account_demo
SET balance = balance - 10
WHERE account_id = 1;

COMMIT;
```

Session B runs concurrently or afterwards:

```sql
BEGIN;

UPDATE account_demo
SET balance = balance - 20
WHERE account_id = 1;

COMMIT;
```

When both `UPDATE` statements contend on the same row, PostgreSQL coordinates the writes with a row lock. Under `READ COMMITTED`, if one `UPDATE` has to wait for the other transaction, once the lock is released it evaluates the expression against the current committed version of the row. Because the expression is `balance - amount`, both deductions are applied:

```text
100 - 10 = 90
90 - 20  = 70
```

The final result is `70`, regardless of which transaction acquires the row lock first, provided both operations are valid and commit.

### 6.1. Adding a Sufficient-Balance Condition

For accounts, avoiding lost updates is not enough; negative balances must also be prevented. Place the guard directly inside the same `UPDATE` statement:

```sql
UPDATE account_demo
SET balance = balance - :amount
WHERE account_id = :account_id
  AND balance >= :amount;
```

The application must inspect the affected row count:

- `1`: update succeeded; the balance was sufficient at the moment the database applied the write.
- `0`: account does not exist or balance is insufficient (you can read again inside the transaction to distinguish if needed).

For example, if two sessions concurrently withdraw 80 and 50 from a balance of 100, only one operation can succeed. After the first commits, the second evaluates the predicate against the current balance of 20 or 50 and updates nothing if funds are insufficient.

### 6.2. When Is an Atomic Update Not Enough?

An atomic update works well when the business rule can be expressed directly as an expression on the current row, such as incrementing/decrementing counters or deducting inventory quantities. If the application must read multiple columns, apply complex logic, or update multiple related rows, explicit transactions and locking may be required to protect the entire decision.

## 7. Experiment 3: Locking the Row Before Reading with SELECT FOR UPDATE

Another approach is to acquire an exclusive lock on the row before reading the balance. The second session must wait and only reads after the first session completes.

Reset the data:

```sql
UPDATE account_demo
SET balance = 100,
    version = 0
WHERE account_id = 1;
```

### Step 1: Session A Locks and Reads

```sql
BEGIN ISOLATION LEVEL READ COMMITTED;

SELECT balance
FROM account_demo
WHERE account_id = 1
FOR UPDATE;
```

A reads `100` and holds the row lock until the transaction ends. Application A computes the new balance as `90`.

### Step 2: Session B Requests the Same Lock

In session B:

```sql
BEGIN ISOLATION LEVEL READ COMMITTED;

SELECT balance
FROM account_demo
WHERE account_id = 1
FOR UPDATE;
```

B's statement waits because A holds the row lock. B cannot read and compute on the same row until A finishes its transaction.

### Step 3: A Writes and Commits

In session A:

```sql
UPDATE account_demo
SET balance = 90
WHERE account_id = 1;

COMMIT;
```

After commit, the lock is released.

### Step 4: B Resumes and Reads the New Value

B's waiting `SELECT ... FOR UPDATE` resumes. Under PostgreSQL `READ COMMITTED`, B locks and receives the updated row version with `balance = 90`. B calculates `90 - 20 = 70`:

```sql
UPDATE account_demo
SET balance = 70
WHERE account_id = 1;

COMMIT;
```

The final result is `70`. B does not write based on the stale 100 value because it only reads after acquiring the lock.

### 7.1. Why Lock Before Reading?

If the application reads first, computes first, and only acquires the lock afterward, another transaction can still modify the row in the meantime. The lock must be acquired before reading the decision-making data and held until the write is complete.

`SELECT FOR UPDATE` is PostgreSQL syntax and is also supported by InnoDB with corresponding locking-read semantics. SQL Server uses hints such as `UPDLOCK` or other transaction/locking mechanisms. Consult the specific DBMS documentation regarding lock duration, isolation levels, and post-wait behavior.

## 8. Experiment 4: Optimistic Locking with a Version Column

Optimistic locking lets multiple sessions read without holding long-lived row locks, but requires the `UPDATE` statement to confirm the data has not changed since it was read.

The table already has a `version` column. Reset:

```sql
UPDATE account_demo
SET balance = 100,
    version = 0
WHERE account_id = 1;
```

### Step 1: Both Sessions Read the Same Version

Session A:

```sql
BEGIN;
SELECT balance, version
FROM account_demo
WHERE account_id = 1;
```

Session B:

```sql
BEGIN;
SELECT balance, version
FROM account_demo
WHERE account_id = 1;
```

Both receive `balance = 100`, `version = 0`. A computes 90; B computes 80.

### Step 2: A Performs a Version-Checked Update

```sql
UPDATE account_demo
SET balance = 90,
    version = version + 1
WHERE account_id = 1
  AND version = 0;

COMMIT;
```

One row is updated; `version` becomes 1.

### Step 3: B Attempts to Update Using the Version It Read

```sql
UPDATE account_demo
SET balance = 80,
    version = version + 1
WHERE account_id = 1
  AND version = 0;
```

Zero rows are updated because the current version is 1. The application detects the conflict via row count 0 and rolls back transaction B:

```sql
ROLLBACK;
```

B must re-read the fresh data (`balance = 90`, `version = 1`), recompute `70`, and retry in a new transaction:

```sql
BEGIN;

UPDATE account_demo
SET balance = 70,
    version = version + 1
WHERE account_id = 1
  AND version = 1;

COMMIT;
```

The final result is 70. Optimistic locking does not stop two sessions from reading the same data; it prevents a session from silently writing based on an outdated version without detecting the conflict.

### 8.1. Critical Requirements for Version Checks

- Every update path touching the row must increment `version`.
- The `UPDATE` must include `WHERE version = :version_read`.
- The application must check the affected row count; never ignore a result of 0.
- On conflict, re-read and recompute the entire decision that depended on stale data.
- `version` should use a sufficiently large type and never be arbitrarily reset in ways that allow old values to collide.

Optimistic versioning works best when conflicts are rare and retries are cheap. If the same row is under heavy write contention, many requests may fail and retry; pessimistic locking or resource serialization may be a better fit.

## 9. Comparing the Three Fixes

| Approach | Protection mechanism | Result when two sessions update concurrently |
|---|---|---|
| Atomic update | Database applies the expression to the current value | Both additions/subtractions are applied sequentially on the same row |
| Pessimistic lock | Locks the row before reading and holds until write finishes | Later session waits, then reads the latest consistent value |
| Optimistic version | Write succeeds only if version still matches the read version | One session succeeds; the other detects conflict and must retry |

No single option is always best. Atomic updates are simple when the logic fits in one statement. Pessimistic locking fits when multiple values must be read to make a decision inside a critical section. Optimistic locking fits when contention is low and the application can handle retries.

## 10. How Do Isolation Levels Affect Behavior?

The outcome of a read–compute–write schedule depends on the DBMS and isolation level. Distinguish snapshot read behavior from write behavior and conflict-detection mechanisms.

### 10.1. PostgreSQL READ COMMITTED

This is the level used in the main experiment. Each statement gets a new snapshot. A plain `SELECT` does not hold row locks after completion, so two sessions can both read 100. If B later runs `UPDATE ... SET balance = 80` after A commits, B can update the current version to the absolute value 80. The lost update is reproduced.

### 10.2. PostgreSQL REPEATABLE READ and SERIALIZABLE

In PostgreSQL, `REPEATABLE READ` uses a transaction-wide snapshot. If B read the row in an older snapshot and A updated and committed that row before B attempts its update, B typically receives:

```text
ERROR: could not serialize access due to concurrent update
```

Transaction B is aborted and must restart from the beginning with a new snapshot. `SERIALIZABLE` can also abort a transaction to preserve serializable schedules. This is specific to PostgreSQL; do not generalize isolation level names to other DBMSs without checking their documentation.

### 10.3. MySQL InnoDB

InnoDB defaults to `REPEATABLE READ`. A plain `SELECT` can read from a snapshot, whereas an `UPDATE` performs a current read and acquires a write lock on the latest version. If the application sends an absolute value calculated from a stale snapshot, the update can still overwrite the current version with that stale value. Therefore, `REPEATABLE READ` alone does not replace atomic expressions, locking before reading, or optimistic versioning.

### 10.4. SQL Server

Under locking `READ COMMITTED`, shared locks from a plain `SELECT` are typically released after the statement. An application that reads a balance, computes client-side, and sends `UPDATE SET balance = <stale computed value>` can still overwrite another update. `READ_COMMITTED_SNAPSHOT` changes reads to row versioning, but does not automatically turn an absolute value calculated from a snapshot into a safe update.

SQL Server `SNAPSHOT` detects update conflicts and can abort a transaction when a row has been modified by another transaction since its snapshot. `rowversion` is also commonly used as an optimistic concurrency token in conditional `UPDATE` statements.

## 11. A Variant: Two Sessions Withdrawing Concurrently and Negative Balances

A lost update can mask an even more severe business bug. Suppose `balance` is 100, T1 wants to withdraw 80, and T2 wants to withdraw 50. Both read 100:

```text
T1 reads 100 -> checks 100 >= 80 -> valid
T2 reads 100 -> checks 100 >= 50 -> valid
```

If each session writes an absolute balance from its own calculation:

```text
T1 writes 20
T2 writes 50
```

The final result is 50 and one withdrawal is lost. If replaced with two unconditional subtractions:

```sql
UPDATE account_demo SET balance = balance - 80 WHERE account_id = 1;
UPDATE account_demo SET balance = balance - 50 WHERE account_id = 1;
```

the balance could become `-30`. Both approaches are wrong if overdrafts are forbidden by business rules.

The correct write must enforce the guard at the database level:

```sql
UPDATE account_demo
SET balance = balance - :amount
WHERE account_id = 1
  AND balance >= :amount;
```

With two concurrent transactions under PostgreSQL `READ COMMITTED`, one statement waits for the other; upon resuming, the condition is evaluated against the current row version. Only one withdrawal can succeed when the combined amount exceeds the balance. The application must inspect the row count and return an error for the insufficient-funds withdrawal.

## 12. Distinguishing Lost Update from Other Anomalies

Lost update is not the same as every other concurrency bug:

| Anomaly | Description | Example |
|---|---|---|
| Lost update | A write based on stale data overwrites the result of another write | Two sessions both read 100 and then write 90 and 80 |
| Dirty read | Reading uncommitted data from another transaction | T2 reads a value written by T1 and then T1 rolls back |
| Non-repeatable read | Re-reading the same row in one transaction sees a different committed value | T1 reads 100, T2 updates to 90 and commits, T1 re-reads 90 under permissive isolation |
| Phantom read | Re-running a predicate query sees a changed set of rows | T2 inserts a row matching the predicate between two reads by T1 |
| Write skew | Transactions write different rows based on the same snapshot, jointly breaking a rule | Two doctors both turn off their own on-call shifts because each sees the other still on call |

This experiment focuses on lost update on a single row. Other anomalies may require range locks, predicate protection, or stronger isolation levels.

## 13. Cleaning Up and Re-Running the Experiment

After each variant, restore the table to its initial state once no transactions remain open:

```sql
UPDATE account_demo
SET balance = 100,
    version = 0
WHERE account_id = 1;
```

If a session is left in `idle in transaction` state from an interrupted exercise, run `COMMIT` or `ROLLBACK` in that specific session before resetting. Never run a reset while another session still holds locks or is actively running an experiment.

You can verify the state with:

```sql
SELECT * FROM account_demo WHERE account_id = 1;
```

To avoid affecting real data, always use a test database/schema and never run `DROP TABLE` in an environment containing production or shared business data.

## 14. Self-Check Questions

1. Why can two sessions both read `balance = 100` even though each session is inside its own transaction?
2. In the first experiment, what does `UPDATE balance = 80` express differently from `UPDATE balance = balance - 20`?
3. Why do a unique constraint or `CHECK (balance >= 0)` not automatically prevent lost updates?
4. If B reads first and only acquires `FOR UPDATE` after A commits, is B still protecting a calculation based on stale data?
5. Why must `SELECT ... FOR UPDATE` happen before the application reads data used for computation?
6. What condition does optimistic versioning use to detect conflicts, and what must the application do when row count is 0?
7. Why can PostgreSQL `REPEATABLE READ` abort B whereas `READ COMMITTED` allows the overwriting schedule in this experiment?
8. When is an atomic `UPDATE` sufficient, and when are multi-row locks or predicate protection needed?

## 15. Conclusion

Lost updates can be reproduced deterministically with two independent sessions: both read the same value, compute new values separately in the application, and the second write sets an absolute value computed from stale data. Both transactions can commit while one update is silently lost.

To prevent this bug, choose a mechanism suited to the business logic: express the change as an atomic update, lock the row before reading and hold the lock until the write finishes, or use a version check to detect stale writes and retry. At the same time, verify the isolation semantics of the DBMS in use; identical isolation level names do not guarantee identical schedule behavior across database engines.
