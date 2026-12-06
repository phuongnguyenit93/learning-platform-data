# Write Skew Between Transactions

In the **Isolation** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module, *write skew* is a critical phenomenon when designing the storage layer for Java applications: **two concurrent transactions read the same business condition, each modifies different data, and after both commit, the shared condition is violated**.

Write skew is especially easy to overlook when an application uses versioned reads (*Multi-Version Concurrency Control*, MVCC) or *snapshot isolation*. Each transaction may see a consistent data snapshot, read no uncommitted changes, and avoid directly overwriting the other transaction's row, yet **the final outcome is still wrong from a business perspective**.

This lesson clarifies the symptoms, the sequence in which write skew occurs, the limits of isolation levels, how to design SQL and transaction boundaries in Java, and how to verify the fix.

## 1. An Example: At Least One Doctor Must Always Be On Call

Suppose a shift has two doctors, **An** and **Bình**, and both are currently on call. The mandatory rule is:

> **For every shift, at least one doctor must have `on_call = true`.**

A doctor may only leave the shift if another doctor remains on call. The application performs a leave request by:

1. Counting the number of doctors currently on call for the shift.
2. If the count is greater than 1, setting the requesting doctor's `on_call` to `false`.
3. Committing the transaction.

Consider **two requests processed concurrently**:

| Time | Transaction T1: An requests leave | Transaction T2: Bình requests leave |
| --- | --- | --- |
| T0 | Initial data: An on call, Bình on call | Total on-call doctors = **2** |
| T1 | Reads and sees **2** doctors on call | |
| T2 | | Reads and sees **2** doctors on call |
| T3 | Updates **An** to off call | |
| T4 | | Updates **Bình** to off call |
| T5 | `COMMIT` succeeds | |
| T6 | | `COMMIT` succeeds |
| Result | An is off call | Bình is off call → **0** doctors on call |

T1 checked "Bình is still on call", and T2 checked "An is still on call". Both observations were true **within each transaction's own snapshot**, yet no longer true once both completed.

```text
Initial state:
    An = on call   Bình = on call    ⇒ 2 doctors on call
       │                │
       └────┐      ┌────┘
            ▼      ▼
        T1 reads 2 T2 reads 2
            │      │
       T1 edits An T2 edits Bình
            │      │
            └──┬───┘
               ▼
          Both transactions commit
               ▼
    An = off call  Bình = off call   ⇒ 0 doctors on call (WRONG)
```

This is **write skew**. It is not one transaction overwriting the other's value: T1 only updates An's row, and T2 only updates Bình's row. The conflict lies in **a rule that depends on multiple rows**.

## 2. Precise Definition and Conditions for Occurrence

Write skew is an isolation anomaly in which multiple transactions read related facts and then write to disjoint data items in a way that makes the combined outcome non-equivalent to any valid serial execution schedule.

The typical pattern is:

- **Shared invariant:** a condition spanning multiple rows, multiple records, or an aggregate must always hold, such as `COUNT(on_call) >= 1`.
- **Read before deciding:** T1 and T2 both rely on data at a point in time that excludes each other's changes.
- **Disjoint write sets:** T1 and T2 modify different rows, so they do not necessarily encounter a direct *write-write* conflict.
- **Insufficiently protected check:** the database allows both to commit even though the combined changes break the invariant.

Two transactions writing to two different rows is not automatically write skew. It is only called write skew when the operations **depend on data the other transaction read/wrote** and produce an outcome that cannot be explained by any valid serial ordering under the business rules.

In the doctor example, if T1 runs to completion **before** T2 begins, T2 sees only one doctor on call and **must reject** Bình's leave request. If T2 runs first, T1 must reject An. There is no valid serial ordering where **both** can leave. Allowing both to commit therefore demonstrates a lack of required isolation.

### Dependency Cycle Causing Write Skew

T1 reads Bình's state to decide whether to update An. T2 reads An's state to decide whether to update Bình. This creates two dependencies:

```text
T1 reads Bình ────► T2 modifies Bình
T2 reads An   ────► T1 modifies An
```

This is a *read-write dependency cycle*: each transaction makes a decision based on data that the other transaction modifies, which had not yet appeared in the snapshot it read. That is why checking for conflicts only on **the same row being `UPDATE`d** is not enough to detect write skew.

## 3. Reproducing in PostgreSQL at REPEATABLE READ

The following example uses **PostgreSQL**, where `REPEATABLE READ` uses a mechanism equivalent to *snapshot isolation* and can still allow write skew. Practice with **two independent SQL connections** to the same database. Maintain the exact interleaving order between Session A and Session B.

### 3.1. Create the Table and Sample Data

Run once outside both transactions:

```sql
CREATE TABLE shift_duty (
    shift_id   BIGINT NOT NULL,
    doctor_id  BIGINT NOT NULL,
    on_call    BOOLEAN NOT NULL,
    PRIMARY KEY (shift_id, doctor_id)
);

INSERT INTO shift_duty (shift_id, doctor_id, on_call)
VALUES
    (7, 101, TRUE),   -- An
    (7, 202, TRUE);   -- Bình

SELECT doctor_id, on_call
FROM shift_duty
WHERE shift_id = 7
ORDER BY doctor_id;
-- 101 | true
-- 202 | true
```

The table has a primary key to prevent duplicating a doctor on the same shift. **This primary key cannot express** the rule "always keep at least one doctor on call" because the rule involves **multiple rows**.

### 3.2. Sessions A and B Both See Two Doctors On Call

**Session A — T1:**

```sql
BEGIN ISOLATION LEVEL REPEATABLE READ;

SELECT COUNT(*) AS active_doctors
FROM shift_duty
WHERE shift_id = 7 AND on_call = TRUE;
-- Result: 2

-- Pause; do NOT UPDATE/COMMIT yet.
```

**Session B — T2:** run before A updates:

```sql
BEGIN ISOLATION LEVEL REPEATABLE READ;

SELECT COUNT(*) AS active_doctors
FROM shift_duty
WHERE shift_id = 7 AND on_call = TRUE;
-- Result: 2

-- Pause; both transactions now have their initial snapshots.
```

At this moment, both T1 and T2 believe their leave operation is valid, because they see more than 1 doctor on call.

### 3.3. Both Sessions Update Different Rows

**Session A:**

```sql
UPDATE shift_duty
SET on_call = FALSE
WHERE shift_id = 7 AND doctor_id = 101 AND on_call = TRUE;
-- Updates 1 row, only An's row.

COMMIT;
```

**Session B**, after A has committed:

```sql
UPDATE shift_duty
SET on_call = FALSE
WHERE shift_id = 7 AND doctor_id = 202 AND on_call = TRUE;
-- Updates 1 row, only Bình's row.

COMMIT;
```

With PostgreSQL at `REPEATABLE READ`, this execution schedule can allow **both transactions to commit**, because they update different rows. T2 uses the snapshot established in step 3.2, so it does not automatically re-read the condition "how many doctors remain on call" against T1's new data.

Open a new transaction to check:

```sql
SELECT COUNT(*) AS active_doctors
FROM shift_duty
WHERE shift_id = 7 AND on_call = TRUE;
-- 0: the business invariant has been violated.
```

**Key takeaway:** all data read by T1 and T2 was **committed** data at the time of their respective snapshots; they did not perform dirty reads. The failure stems from **two decisions that are valid individually but invalid when combined**.

To re-run the example, reset both rows to `TRUE` outside the practice transactions:

```sql
UPDATE shift_duty
SET on_call = TRUE
WHERE shift_id = 7;
```

## 4. Why Are REPEATABLE READ and Snapshot Isolation Not Enough?

The level `REPEATABLE READ` by name suggests that a transaction re-reading the same row will not see values changed by another transaction. In PostgreSQL, the snapshot mechanism ensures each transaction sees a stable snapshot. However:

- **A stable snapshot does not guarantee that the result of two transactions matches running sequentially.**
- **Preventing two transactions from writing the same row does not automatically prevent bugs when they write two different rows.**
- **Checking `COUNT(*)` first and then `UPDATE` afterward does not turn `COUNT(*) >= 1` into a database-enforced constraint.**

Write skew is the classic counterexample to the claim "once you have snapshot isolation, every transaction is safe for business consistency."

DBMSs behave differently. In MySQL/InnoDB, `REPEATABLE READ` also uses MVCC for many regular read queries; locking queries and write operations have additional locking rules. SQL Server, Oracle, and other DBMSs have different isolation levels, snapshot modes, or conflict mechanisms. Therefore, evaluating a write skew schedule requires specifying **the DBMS, version, engine, query type, and locking mechanism**; you cannot deduce it solely from the label `REPEATABLE READ`.

### How Does Write Skew Differ from Familiar Anomalies?

| Phenomenon | What makes it different | Comparison with the doctor shift case |
| --- | --- | --- |
| **Dirty read** | Reading an **uncommitted** change from another transaction. | Does not occur: T1 and T2 only read committed data. |
| **Non-repeatable read** | Re-reading the same row and seeing a different value due to another transaction's commit. | Does not need to occur: each transaction's snapshot stays stable. |
| **Phantom read** | Re-running a conditional query and the matching row set changes. | Does not need to occur within one transaction: T1/T2 may read `COUNT` only once. |
| **Lost update** | One transaction overwrites and erases another transaction's update on the same item. | Does not occur: T1 edits An, T2 edits Bình, both updates are preserved. |
| **Write skew** | Two transactions read a shared invariant and then write different items, breaking the invariant. | **Matches:** both doctors go off call despite requiring at least one on call. |

**Atomicity alone does not cure write skew:** each transaction still commits its own statements completely. **Consistency also requires design:** local constraints like `NOT NULL`, `UNIQUE`, or `CHECK (on_call IN (TRUE, FALSE))` do not protect the invariant "at least one doctor on call" across multiple rows without an additional mechanism.

## 5. First Fix: SERIALIZABLE

A strong solution is to execute **the entire check-and-update operation** at `SERIALIZABLE`, with a DBMS that properly implements serializability guarantees. This isolation level requires committed transactions to produce an outcome equivalent to some serial execution schedule.

In PostgreSQL, *Serializable Snapshot Isolation* (SSI) detects dangerous dependencies between transactions. With the schedule where both doctors read 2 and both request leave, both cannot validly commit together. The database will reject at least one transaction, typically with SQLSTATE **`40001`** (*serialization_failure*).

Reset the data to practice, then run **in both sessions**:

**Session A:**

```sql
BEGIN ISOLATION LEVEL SERIALIZABLE;

SELECT COUNT(*) FROM shift_duty
WHERE shift_id = 7 AND on_call = TRUE;
-- 2

UPDATE shift_duty
SET on_call = FALSE
WHERE shift_id = 7 AND doctor_id = 101 AND on_call = TRUE;

-- Do not COMMIT yet; switch to Session B.
```

**Session B:**

```sql
BEGIN ISOLATION LEVEL SERIALIZABLE;

SELECT COUNT(*) FROM shift_duty
WHERE shift_id = 7 AND on_call = TRUE;
-- 2, because A has not committed.

UPDATE shift_duty
SET on_call = FALSE
WHERE shift_id = 7 AND doctor_id = 202 AND on_call = TRUE;

-- Do not COMMIT yet.
```

Now `COMMIT` in A and B one after another. Under this conflicting schedule, PostgreSQL must prevent both results from being saved as though both transactions were valid; one side may fail with `40001` at a statement or at commit time. The failed transaction must be **executed again from the beginning**: re-read the on-call count and re-decide, at which point only 1 remains and the next leave request must be rejected.

### Retrying Properly on Serialization Failure

A common mistake is re-running only the final `UPDATE` after an error. The `COUNT(*)` value read earlier **is no longer trustworthy for a new attempt**. You must re-run the entire transaction logic:

```text
for attempt = 1..MAX_ATTEMPTS:
    BEGIN SERIALIZABLE
    SELECT count of on-call doctors
    if <= 1: ROLLBACK and report cannot leave
    UPDATE the requesting on-call doctor
    COMMIT
    if success: finish
    if serialization_failure (40001):
        ROLLBACK if needed
        wait briefly with randomized jitter; retry the entire flow
    if other error: handle per error type, do not retry unconditionally
```

In practice, cap the number of attempts, record conflict counts, and avoid calling external APIs or sending irreversible notifications inside the retryable transaction block. If the connection drops right at commit, the transaction status may be unknown to the client: use a unique request ID and check status before re-issuing a business action with one-time effects.

SERIALIZABLE fixes schedule anomalies, but **does not fix faulty business logic**. If the program fails to check the remaining-doctors condition, a serial schedule can still let everyone leave. All operations participating in protecting the invariant must also use compatible strategies.

## 6. Second Fix: Locking a Representative Row Before Checking

When business logic centers on a specific group of rows, you can **serialize requests on the same group** by locking a representative row. For shifts, use one `shifts` row per shift and require every leave operation to lock this row **before counting**.

Prepare the representative table:

```sql
CREATE TABLE shifts (
    id BIGINT PRIMARY KEY
);

INSERT INTO shifts (id) VALUES (7);
```

Each leave transaction runs under the **READ COMMITTED** workflow:

```sql
BEGIN ISOLATION LEVEL READ COMMITTED;

SELECT id
FROM shifts
WHERE id = 7
FOR UPDATE;
-- Holds the lock on shift 7's row until COMMIT/ROLLBACK.

SELECT COUNT(*) AS active_doctors
FROM shift_duty
WHERE shift_id = 7 AND on_call = TRUE;
-- Application allows proceeding only if COUNT > 1.

-- Only when COUNT > 1 and the doctor is actually on call:
UPDATE shift_duty
SET on_call = FALSE
WHERE shift_id = 7 AND doctor_id = 101 AND on_call = TRUE;
-- Application must verify exactly 1 row was updated.

COMMIT;
```

This is the **outline of a success branch**: if the shift does not exist, active doctors are less than or equal to 1, or `UPDATE` does not affect exactly one row, the application must `ROLLBACK` instead of calling `COMMIT`.

If T1 holds the lock on shift 7's row, T2 trying to request leave on the same shift will **have to wait**. After T1 commits, T2 acquires the lock and executes **a separate `SELECT COUNT(*)`** at `READ COMMITTED`; this `SELECT` sees the updated on-call count. When only one person remains, T2 rejects the request.

**Why emphasize READ COMMITTED?** In DBMSs using a fixed snapshot at `REPEATABLE READ`, a transaction whose snapshot began before waiting for a lock might continue seeing stale data even after acquiring the lock. Do not assume that locking a representative row combined with any snapshot level automatically solves write skew. In this PostgreSQL example, reading the count in a separate statement after holding the lock at `READ COMMITTED` is an essential part of the design.

The representative-row locking solution has requirements:

- Every transaction that can affect the shift's invariant **must lock the same representative row before checking**, including operations by background jobs or admins.
- Never call slow APIs or wait for user input while holding locks; keep transactions short.
- If an operation spans multiple shifts, lock the rows in a **consistent order** to reduce deadlocks.
- Locking reduces concurrency for **the same shift**, while different shifts can still be processed in parallel.
- If the `shifts` table holds parent keys for `shift_duty` in the real model, add foreign keys; the simplified example above focuses only on the locking strategy.

Placing `SELECT ... FOR UPDATE` only on **the requesting doctor's own row** is not enough: two doctors modify two different rows and do not wait for each other. To lock staff rows directly, you would have to lock **the entire related row set** under a consistent protocol and consider the risk of the row set changing. A fixed representative row is usually easier to define as a protective boundary.

## 7. Third Fix: Consolidating the Invariant onto a Controlled Row

Another option is to **represent the on-call count as a counter on the shift row**, and then decrement the counter with a conditional update. Every leave request writes to the counter row, turning a multi-row dependency into a direct write conflict handled by the database.

Example separate summary table, after syncing initial values with the roster table:

```sql
CREATE TABLE shift_capacity (
    shift_id       BIGINT PRIMARY KEY,
    on_call_count  INTEGER NOT NULL CHECK (on_call_count >= 1)
);

INSERT INTO shift_capacity (shift_id, on_call_count)
VALUES (7, 2);
```

Within **a single transaction**, before letting a doctor go off call:

```sql
BEGIN ISOLATION LEVEL READ COMMITTED;

UPDATE shift_capacity
SET on_call_count = on_call_count - 1
WHERE shift_id = 7 AND on_call_count > 1;
-- MUST check updated row count = 1; if 0 then ROLLBACK.

UPDATE shift_duty
SET on_call = FALSE
WHERE shift_id = 7 AND doctor_id = 101 AND on_call = TRUE;
-- MUST check updated row count = 1; if 0 then ROLLBACK.

COMMIT;
```

When two concurrent transactions decrement the counter, they write **the same row**. In PostgreSQL `READ COMMITTED`, the later transaction waits for the update lock if needed, re-evaluates `on_call_count > 1` on the current value, and only succeeds if enough on-call doctors remain. The `CHECK` constraint provides an extra layer of defense.

This method requires a **strict data update convention**: if any write path modifies `shift_duty` without updating `shift_capacity` accordingly, the counter can drift from reality. Triggers, stored procedures, restricted write privileges, or centralizing all write paths in a service alongside periodic reconciliation can be applied.

Another variant is to **place the protected information on the same row** right in the schema design, allowing enforcement through a single `UPDATE ... WHERE ...`. This fits when the business model allows, though you should not force unrelated data into one row merely to avoid transactional solutions.

## 8. Java/JDBC Example Using Representative-Row Locking

In Java applications, write skew commonly arises in the service layer following a "read-check → write data" pattern, especially when each request uses a separate connection and transaction. The following example for leaving shift 7 (applicable to any `shiftId`) uses **READ COMMITTED + `FOR UPDATE` on the shift row**.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class ShiftService {
    private final DataSource dataSource;

    public ShiftService(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void leaveDuty(long shiftId, long doctorId) throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            connection.setTransactionIsolation(
                    Connection.TRANSACTION_READ_COMMITTED);
            connection.setAutoCommit(false);

            try {
                // All requests for the same shift must lock this exact row.
                try (PreparedStatement lock = connection.prepareStatement(
                        "SELECT id FROM shifts WHERE id = ? FOR UPDATE")) {
                    lock.setLong(1, shiftId);
                    try (ResultSet rows = lock.executeQuery()) {
                        if (!rows.next()) {
                            throw new IllegalArgumentException(
                                    "Shift not found");
                        }
                    }
                }

                int active;
                try (PreparedStatement count = connection.prepareStatement(
                        "SELECT COUNT(*) FROM shift_duty " +
                        "WHERE shift_id = ? AND on_call = TRUE")) {
                    count.setLong(1, shiftId);
                    try (ResultSet rows = count.executeQuery()) {
                        rows.next();
                        active = rows.getInt(1);
                    }
                }

                if (active <= 1) {
                    throw new IllegalStateException(
                            "At least one doctor must remain on call");
                }

                try (PreparedStatement update = connection.prepareStatement(
                        "UPDATE shift_duty SET on_call = FALSE " +
                        "WHERE shift_id = ? AND doctor_id = ? AND on_call = TRUE")) {
                    update.setLong(1, shiftId);
                    update.setLong(2, doctorId);
                    if (update.executeUpdate() != 1) {
                        throw new IllegalArgumentException(
                                "Doctor is not currently on call");
                    }
                }

                connection.commit();
            } catch (SQLException | RuntimeException error) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    error.addSuppressed(rollbackError);
                }
                throw error;
            }
        }
    }
}
```

Points to evaluate before moving to production:

1. **Transaction boundary** wraps acquiring the lock, checking the invariant, and updating; do not split into separate auto-committing methods.
2. **Execution order** matters: lock the shift row first, then read the on-call count with a separate `SELECT` in the same transaction at `READ COMMITTED`.
3. **Conditional update** only modifies a doctor who is still on call, while checking the exact updated row count; do not assume the doctor or record is valid.
4. **Rollback** happens when there are too few doctors on call, the doctor is not found, or an SQL error occurs; business exceptions terminate the transaction before commit.
5. **Connection pool** needs to restore isolation and auto-commit properties according to pool conventions. Do not let connection state changes leak into other requests.
6. **Deadlocks/timeouts** can occur if other flows lock tables or rows in the reverse order; classify SQLSTATE and design bounded retries if appropriate.
7. **Authorization** must be checked in the service before making data modifications; locking and isolation do not replace authentication or authorization.

The snippet only illustrates a synchronous "leave shift" operation on one database. If the business logic sends notifications, writes events, or updates another service, ensure idempotency handling and consider the *transactional outbox* pattern to avoid emitting external effects before data commits.

In Spring, you can use `@Transactional(isolation = Isolation.READ_COMMITTED)` on the service method and invoke the `SELECT ... FOR UPDATE` query via a repository, provided all operations share **the same transaction manager/transaction** and the locking protocol is followed by all write flows. Verify proxy behavior, rollback rules, and actual JPA/ORM query execution.

## 9. Another Example: Reserving When Only One Slot Remains

Suppose a class has a maximum of **30 students** and currently has 29. Two new students are processed concurrently across two transactions:

```text
T1: SELECT COUNT(*) FROM enrollments WHERE class_id = 12;  -- 29
T2: SELECT COUNT(*) FROM enrollments WHERE class_id = 12;  -- 29
T1: INSERT enrollment (class_id=12, student_id=501);       -- one new row
T2: INSERT enrollment (class_id=12, student_id=502);       -- another row
T1: COMMIT
T2: COMMIT
Final result: 31 students, exceeding the limit of 30.
```

This can also be **write skew** under a snapshot model that allows both transactions to commit: each transaction relies on a shared count condition and then writes to a different row. A unique key `(class_id, student_id)` prevents one student from enrolling twice, but **does not limit the total number of students** in the class.

Protection is similar to the doctor shift problem: a representative row for the class is locked before checking the count, a `remaining_seats` column is decremented with `UPDATE ... WHERE remaining_seats > 0`, or checking and inserting happen in a `SERIALIZABLE` transaction with retry handling. All enrollment, cancellation, class transfer, and seat-adjustment paths must align to avoid breaking the invariant.

## 10. Testing and Diagnosing Write Skew

A valid test must intentionally create **two independent overlapping transactions**, because a sequential chain of operations usually does not expose the bug:

1. Initialize data with exactly two doctors on call and confirm `COUNT(*) = 2`.
2. Open two transactions at the level under test on **two different connections**.
3. Use a synchronization point in the test so **both complete the condition-reading step** before allowing either transaction to commit.
4. Have the two transactions update **two different rows** and finish; record commit outcomes, SQLSTATE, and updated row counts.
5. From a new connection, verify the invariant: `SELECT COUNT(*) ... WHERE on_call = TRUE` must always be **>= 1**.
6. Re-run with the chosen strategy: SERIALIZABLE, representative-row locking, or counter updates; verify that at most one leave request is accepted.

If using `SERIALIZABLE`, the test should verify that **the rejected transaction is retried from the start** and ultimately returns a valid business outcome. If using representative-row locking, verify that the second transaction only reads the on-call count **after** the first transaction releases the lock.

In operations, signals to monitor include `40001` errors, deadlocks, lock wait times, optimistic lock conflicts, and retry counts. These are metrics for understanding contention levels, not proof that every conflict is write skew. Protecting an invariant may increase retries or lock waits under high load; trade off based on correctness and throughput requirements.

### Common Misconceptions

| Claim | Why it is inaccurate |
| --- | --- |
| "Two transactions don't edit the same row, so there is no conflict." | They can still depend on the rows the other transaction read. |
| "Using MVCC and REPEATABLE READ is safe enough." | Stable snapshots can still allow write skew. |
| "`SELECT COUNT(*)` already checked the condition, so committing is safe." | The condition can become false due to another transaction committing concurrently. |
| "Adding an index will solve write skew." | Indexes improve query plans, not enforce multi-row invariants. |
| "Locking only the requesting doctor's row is enough." | Two transactions locking two different rows can still let both leave. |
| "Having `CHECK` on each row guarantees at least one doctor on call." | Per-row constraints cannot directly express the total on-call count for the shift. |
| "On a serializable error, just re-run the `UPDATE` statement." | You must re-read and re-decide within **the entire transaction**. |
| "SERIALIZABLE will automatically fix all business bugs." | It guarantees serial-equivalent ordering; the logic applied in that order must still be right. |

## 11. Choosing an Approach for Java Applications

There is no single best choice for every workload. Start by writing down the **invariant**, identifying **which rows a decision depends on**, and examining **which operations can run concurrently**.

| Approach | Strengths | Costs and prerequisites |
| --- | --- | --- |
| **SERIALIZABLE** | Protects transaction histories generally, well suited to complex multi-read conditions. | Must retry rejected transactions; cost can rise with contending workloads. |
| **Representative-row locking** | Easy to express "one transaction decides per group at a time." | Every write path must follow the protocol; keep transactions short and manage lock waits. |
| **Counter and conditional update** | Turns check-and-write into an operation on the same row; can be very efficient. | Must keep the counter synced with detail data, including error cases and out-of-band writes. |
| **Schema/constraint redesign** | Enforces invariants in the DB across all write paths. | May require changing the data model and running careful migrations. |

When business data evolves across schema versions, re-evaluate constraints and locks: adding a new write path can bypass an old protocol. When tuning queries, measure both **lock-wait latency** and **retry counts** alongside SQL execution time. A safe persistence layer combines a proper data model, tight transactions, connection-error handling, and sound operational practices.

## 12. Self-Check Questions

**Question 1.** Two doctors both see two doctors on call, each modifies their own row, and both commit, leaving 0 doctors on call. Why is this not a lost update?

Because **no update was overwritten**: both changes persist after commit. The discrepancy arises because the shared rule "at least one doctor must stay on call" was violated.

**Question 2.** Why does `READ COMMITTED` typically prevent dirty reads yet fail to stop write skew if the application simply reads the on-call count and modifies two different rows?

Because data that was committed at check time can **become stale/invalid** when another transaction commits concurrently. There is no lock, constraint, or isolation level protecting the multi-row condition.

**Question 3.** In PostgreSQL, if you raise a transaction from `REPEATABLE READ` to `SERIALIZABLE` and receive error `40001`, how do you handle it?

Roll back or end the failed transaction, then **re-execute the entire transaction**, including reading and checking the on-call count, with a bounded attempt limit. If only one doctor remains on call, reject the leave request.

**Question 4.** If you lock `shifts(id=7)` and then read `COUNT(*)` under PostgreSQL `READ COMMITTED`, what condition is mandatory for the solution to be correct?

Every flow capable of altering shift 7's invariant must lock **the same shift row before checking**, the count must run after holding the lock, and checking, updating, and committing must belong to the same transaction.

**Question 5.** Why does merely adding `UNIQUE (class_id, student_id)` fail to prevent two enrollments from pushing a class from 29 to 31 students?

A unique constraint checks for **duplicate enrollment of one student in one class**, not **the maximum headcount** of the class. Capacity limits require a separate concurrency control mechanism.

## Conclusion

Write skew occurs when multiple transactions rely on **the same business condition**, write to **different rows**, and commit together to produce a state that **no valid serial ordering would permit**. It demonstrates that avoiding dirty reads, avoiding same-row lost updates, and seeing a stable snapshot are still insufficient for invariants spanning multiple records.

When building the persistence layer for Java, clearly define invariants, transaction boundaries, and all relevant write paths. Depending on the model, you can use `SERIALIZABLE` with whole-transaction retries, lock a representative row before checking, or use conditional updates on aggregated data. A sound design causes **competing transactions to wait, be rejected, or retry** when necessary, rather than allowing two seemingly valid requests to corrupt the data together.
