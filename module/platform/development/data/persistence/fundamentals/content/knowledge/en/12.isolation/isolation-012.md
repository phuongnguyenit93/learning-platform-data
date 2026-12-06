# Distinguishing Snapshot Isolation from Serializability

> **Chapter:** Isolation  
> **Scope:** `DATA_PERSISTENCE_FUNDAMENTALS` — understanding principles of durable data storage, schema and query design; choosing isolation levels, concurrency control, and persistence boundaries for Java; handling transaction errors, schema evolution, security, backups, and performance.

## Learning Objectives

After this lesson, learners can:

1. Describe a data **snapshot** and how **snapshot isolation (SI)** lets transactions read consistent data versions.
2. Distinguish a **serial execution schedule** from a **serializable execution schedule**.
3. Explain why SI can still allow **write skew** when two transactions read the same condition yet update different rows.
4. Understand why PostgreSQL `REPEATABLE READ` typically implements SI, whereas `SERIALIZABLE` uses Serializable Snapshot Isolation (SSI) to prevent non-serializable schedules.
5. Choose ways to protect business invariants using isolation levels, locking/updating a representative record, and whole-transaction retries in Java applications.

## 1. Core Problem: Consistency at Read Time Is Not Enough for Consistency at Write Time

Suppose a hospital has a rule: **every shift must have at least one doctor on call**. In shift `42` there are two doctors, A and B, and both are currently on call.

Two requests arrive at nearly the same time:

- A wants to end the shift, but only if at least one other doctor remains.
- B also wants to end the shift under the same condition.

If both transactions read the data before anyone ends the shift, each transaction sees two doctors on call. Each transaction independently infers that leaving the shift is safe. Then A modifies A's row, and B modifies B's row. When both commit, no doctor remains on call.

Neither transaction read "dirty" data nor saw a snapshot mixed across points in time. The problem is that **two decisions based on an older snapshot do not necessarily form an outcome that could occur if the transactions executed one after another**.

That is the crucial boundary between **snapshot isolation** and **serializability**.

## 2. What Is Serializability?

An *execution schedule* (*schedule/history*) describes the ordering of read, write, and commit/rollback operations across multiple transactions.

**Serial execution** means one transaction finishes before another begins executing its operations; the commands of the two transactions do not interleave.

**Serializable execution** allows operations to interleave to exploit concurrency, but the outcomes observed by committed transactions must match **at least one serial execution order** of those exact transactions. Not only the final state of tables, but also the values read and decisions depending on them are part of correctness.

For the shift example, the two valid serial orders are:

| Order | First transaction | Second transaction | Outcome |
| --- | --- | --- | --- |
| A then B | A sees 2 people, lets A leave shift | B sees 1 person left, must reject | B remains on call |
| B then A | B sees 2 people, lets B leave shift | A sees 1 person left, must reject | A remains on call |

If a concurrent schedule **allows both A and B to leave**, that result cannot be explained by either of the two valid serial orders above. This schedule is **not serializable**.

A DBMS can achieve serializability via locking, conflict validation, MVCC combined with dependency tracking, or other techniques. "Serializable" describes a **guarantee on outcomes**, not a requirement that the DBMS actually run transactions one by one in physical execution.

## 3. How Do Snapshots and Snapshot Isolation Work?

### 3.1. Snapshots in MVCC Databases

In **Multi-Version Concurrency Control (MVCC)**, a row can exist in multiple versions produced by different transactions. When reading, the DBMS determines which version is visible to a transaction based on its snapshot and DBMS rules.

A snapshot represents the set of committed changes a transaction is permitted to observe at the time the snapshot is created. It usually keeps readers from having to wait on every writer, yet **a snapshot is not a physical copy of the entire database**.

For example, a transaction begins when two account balances are `500` and `300`. Another transaction transfers `100` from the first account to the second and commits. With a sufficiently stable snapshot, the initial reading transaction continues seeing versions `500` and `300` from the same committed state, rather than seeing the combination "deducted but not yet added."

Within a transaction, changes made by **that transaction itself** are usually still visible to its own subsequent read operations; a "consistent snapshot" does not freeze a transaction against its own writes.

### 3.2. Typical Guarantees of Snapshot Isolation

SI typically has the following properties:

1. A transaction executes regular read queries over a **consistent snapshot of committed data**, kept stable according to system rules.
2. Changes from uncommitted transactions are not exposed to other transactions as committed data.
3. Two concurrent transactions attempting to write **the same row/conflicting key** are usually not both allowed to commit under the system's write-conflict detector, often expressed as *first-committer-wins* or *first-updater-wins* depending on implementation.
4. Transactions can concurrently update **different rows**, even after reading a shared business condition. This is where SI falls short of guaranteeing serializability.

Details such as when snapshots are created, how conflicts are detected, and locking query types depend on the DBMS. Do not assume every product behaves identically merely because they share an isolation level name.

**In PostgreSQL**, `READ COMMITTED` uses a fresh snapshot per regular statement. `REPEATABLE READ` provides a stable snapshot for the transaction's queries in a manner corresponding to SI; the snapshot is established when the transaction runs its first eligible statement, not merely upon executing `BEGIN`. `SERIALIZABLE` goes further to protect serializability.

### 3.3. Which Bugs Does Snapshot Isolation Prevent?

| Phenomenon | PostgreSQL `READ COMMITTED` | PostgreSQL `REPEATABLE READ` (SI) | PostgreSQL `SERIALIZABLE` |
| --- | --- | --- | --- |
| Reading uncommitted data (*dirty read*) | No | No | No |
| Two reads of the same row see different values due to another commit | Possible | No, for regular reads on the snapshot | No for valid committed schedules |
| Re-querying sees row set change due to another commit (*phantom*) | Possible | No under regular snapshot reads | No in the sense of serial-equivalent commit schedules |
| Two transactions modify the same row from an old snapshot | DB coordinates locks, though SQL phrasing can still cause logical overwrites | PostgreSQL detects update conflict and may abort one transaction | Conflicts are controlled; may abort one transaction |
| Two transactions modify different rows, breaking a shared invariant (*write skew*) | Possible | **Possible** | Cannot both commit if forming a non-serializable schedule |

**Note:** the table describes PostgreSQL behavior, not a universal definition of all ANSI isolation levels. For instance, another DBMS's `REPEATABLE READ` may carry different locking and phantom behavior; `SNAPSHOT` in SQL Server is configured separately.

## 4. Proving SI Is Not Equivalent to Serializability via Write Skew

### 4.1. Create Data and Invariant

Suppose the application stores shifts as follows:

```sql
-- PostgreSQL
CREATE TABLE shift_doctor (
    shift_id BIGINT NOT NULL,
    doctor_id BIGINT NOT NULL,
    on_call BOOLEAN NOT NULL,
    PRIMARY KEY (shift_id, doctor_id)
);

INSERT INTO shift_doctor (shift_id, doctor_id, on_call)
VALUES (42, 101, TRUE), (42, 202, TRUE);
```

Business rule: within each `shift_id`, the total count of rows with `on_call = TRUE` must be **greater than or equal to 1**. The primary key prevents duplicate doctors in the same shift, yet **cannot automatically enforce a counting rule across multiple rows**. `CHECK (on_call IN (...))` also cannot protect this aggregate condition.

### 4.2. Two Transactions Running Concurrently

Each connection below runs a separate transaction at `REPEATABLE READ`. To reproduce write skew, **both must finish the `SELECT` statement and see the result 2 before either transaction commits**.

**Session A:**

```sql
BEGIN ISOLATION LEVEL REPEATABLE READ;

SELECT COUNT(*) AS doctors_on_call
FROM shift_doctor
WHERE shift_id = 42 AND on_call = TRUE;
-- Result 2. Pause so Session B also reads.

UPDATE shift_doctor
SET on_call = FALSE
WHERE shift_id = 42 AND doctor_id = 101;

COMMIT;
```

**Session B:**

```sql
BEGIN ISOLATION LEVEL REPEATABLE READ;

SELECT COUNT(*) AS doctors_on_call
FROM shift_doctor
WHERE shift_id = 42 AND on_call = TRUE;
-- Result 2, read before Session A commits.

UPDATE shift_doctor
SET on_call = FALSE
WHERE shift_id = 42 AND doctor_id = 202;

COMMIT;
```

The code blocks are **interleaved per the table below**, not executed with all of Session A before Session B:

| Step | Session A | Session B | Key point |
| --- | --- | --- | --- |
| 1 | `BEGIN`, `SELECT COUNT = 2` | | A creates a snapshot with two doctors on call. |
| 2 | | `BEGIN`, `SELECT COUNT = 2` | B also creates a snapshot with two doctors on call. |
| 3 | `UPDATE doctor 101 = FALSE` | | A modifies row 101. |
| 4 | | `UPDATE doctor 202 = FALSE` | B modifies row 202, disjoint from A's row. |
| 5 | `COMMIT` | | A can commit. |
| 6 | | `COMMIT` | B can also commit under SI. |

Result:

```sql
SELECT COUNT(*) AS doctors_on_call
FROM shift_doctor
WHERE shift_id = 42 AND on_call = TRUE;
-- 0: the "at least one doctor on call" invariant is violated.
```

Each transaction read a consistent snapshot. Neither transaction wrote to a row the other transaction was writing. Therefore, SI's **write-write conflict** detector does not necessarily block either transaction.

### 4.3. Why Can This Schedule Never Be Serial Equivalent?

Suppose A ran and committed completely **before** B. When B's turn came to read, B would see only doctor 202 left; the business rule would prevent B from leaving. Conversely, if B ran and committed before A, A would have to be rejected.

The schedule where both transactions read count 2 and both commit is not equivalent to either possibility above. Therefore, the schedule is **write skew** and **not serializable**.

You can view this through a **dependency graph**:

- A reads the row/state showing B on call; B writes `on_call = FALSE` on that row → read-write dependency from A to B.
- B reads the row/state showing A on call; A writes `on_call = FALSE` on that row → read-write dependency from B to A.
- Both directions form a **cycle**; no serial order satisfies both data views.

```mermaid
flowchart LR
    A["Transaction A<br/>Reads A+B<br/>Writes A = off call"] -->|"Reads before B's write"| B["Transaction B<br/>Reads A+B<br/>Writes B = off call"]
    B -->|"Reads before A's write"| A
```

This is why you must distinguish two kinds of conflicts: **both writing the same record** versus **reading data that another transaction modifies, altering the business conclusion**. SI usually prevents write-write conflicts on the same row, yet can miss read-write dependency cycles.

## 5. How Does PostgreSQL SERIALIZABLE Differ from SI?

In PostgreSQL, `SERIALIZABLE` uses **Serializable Snapshot Isolation (SSI)**. Transactions still read from MVCC snapshots, while the DBMS simultaneously tracks read-write dependencies across overlapping transactions. If it detects a dependency structure that could lead to a non-serializable schedule, PostgreSQL **aborts at least one involved transaction** instead of letting all commit.

To re-test the example, restore both doctors to `TRUE` after the test transactions finish, then open two new sessions and run:

```sql
BEGIN ISOLATION LEVEL SERIALIZABLE;

SELECT COUNT(*) AS doctors_on_call
FROM shift_doctor
WHERE shift_id = 42 AND on_call = TRUE;
-- Both sessions are arranged to read 2.

-- Session A updates doctor_id = 101.
-- Session B updates doctor_id = 202.
-- Each session updates its own row only if COUNT > 1.

COMMIT;
```

With the concurrent write-skew schedule from the prior section, **it is impossible for both transactions to commit successfully and leave 0 doctors on call**, provided the transactions enforce the rule and the isolation level is applied consistently. One transaction may receive SQLSTATE `40001` (*serialization_failure*) during writing or commit; the application must roll back and decide to retry that entire transaction.

SSI does not mean every `SELECT` turns into `SELECT ... FOR UPDATE`. PostgreSQL has a predicate/read-dependency tracking mechanism (observable as `SIReadLock`) to detect serialization risks. These read markers differ from exclusive locks that block writers; thus SSI preserves concurrency while potentially raising serialization errors that require handling.

**Practical limitations:**

- A transaction may be aborted due to dangerous-conflict detection even when the application considers the final outcome acceptable. That is the cost of guaranteeing serializability and conservative conflict detection.
- Do not blindly retry only the failing SQL statement; re-run **the entire read, check, and write logic** in a new transaction, because inputs from the old snapshot may no longer hold.
- Operations affecting the same invariant must follow a compatible protection strategy; if one write path skips business checks or runs with a weaker uncoordinated mechanism, a single `SERIALIZABLE` transaction cannot "fix" every system flaw.
- Serializability concerns the consistency of **database transactions**. It does not pull emails, HTTP calls, or external payment services into the same transaction.

## 6. Designing in Java: Setting Isolation and Retries at the Right Boundary

Java's persistence layer must bind business decisions to a real transaction. Example using Spring JDBC for the leave-shift feature with PostgreSQL:

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Isolation;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ShiftTransactionService {
    private final JdbcTemplate jdbc;

    public ShiftTransactionService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional(isolation = Isolation.SERIALIZABLE)
    public void leaveShift(long shiftId, long doctorId) {
        Integer onCallCount = jdbc.queryForObject(
            """
            SELECT COUNT(*)
            FROM shift_doctor
            WHERE shift_id = ? AND on_call = TRUE
            """,
            Integer.class,
            shiftId
        );

        if (onCallCount == null || onCallCount <= 1) {
            throw new IllegalStateException("Shift needs one on-call doctor");
        }

        int rows = jdbc.update(
            """
            UPDATE shift_doctor
            SET on_call = FALSE
            WHERE shift_id = ? AND doctor_id = ? AND on_call = TRUE
            """,
            shiftId,
            doctorId
        );

        if (rows != 1) {
            throw new IllegalStateException("Doctor not on call");
        }
    }
}
```

To handle serialization errors, create **a separate orchestration layer** calling the transactional bean. Each call to `leaveShift` passes through Spring's proxy, creating a fresh transaction per configuration; when `40001` occurs, the failed transaction must finish before retrying:

```java
import org.springframework.dao.CannotSerializeTransactionException;
import org.springframework.stereotype.Service;

@Service
public class ShiftApplicationService {
    private final ShiftTransactionService transactions;

    public ShiftApplicationService(ShiftTransactionService transactions) {
        this.transactions = transactions;
    }

    // This method does not run inside an already-open transaction.
    public void leaveShiftWithRetry(long shiftId, long doctorId) {
        final int maxAttempts = 3;

        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            try {
                transactions.leaveShift(shiftId, doctorId);
                return;
            } catch (CannotSerializeTransactionException failure) {
                if (attempt == maxAttempts) {
                    throw failure;
                }
                // Short backoff + jitter can be used per system policy.
                // Next iteration re-invokes the entire transaction.
            }
        }
    }
}
```

**Important conditions for applying this:**

1. Spring must manage `JdbcTemplate`, `DataSource`, and the corresponding transaction manager; queries must belong to the same transaction. Avoid self-invocation bugs calling `@Transactional` methods via `this.method()` under standard proxy mode.
2. The example assumes the driver and Spring's exception translator map `40001` to `CannotSerializeTransactionException`. In real systems, verify exception mapping for your driver/framework versions; you may need to inspect SQLSTATE on the root cause.
3. Retries take place **outside the rolled-back transaction**. Do not keep the "on-call doctors" list read from the failed attempt; the new attempt must re-run `SELECT COUNT` and re-check from scratch.
4. If the retry finds only one person left on the shift, `IllegalStateException` is returned as a **business error**, not a serialization failure to keep retrying.
5. Set a retry limit and appropriate backoff strategy. Do not retry infinitely; monitor `40001` rates and latency to spot long transactions or contention hotspots.
6. The example focuses on concurrency control; real applications must verify leave permissions, shift existence, unassigned doctors, and authorization rules. Do not treat isolation levels as a replacement for security checks.

In many applications, serialization errors surface only after the `COMMIT` step. Inspect the failure path of the entire transaction manager, not merely catching around an `UPDATE` statement. If the connection drops at commit and **you do not know whether the transaction committed**, that differs from `40001` explicitly rejected by the DB; use a unique request ID and check durable state before re-sending an operation with side effects.

## 7. Alternative Ways to Protect Invariants Without Choosing SERIALIZABLE

Not every application needs `SERIALIZABLE` by default for all queries. You can protect **a specific invariant** by intentionally creating a write conflict, provided all relevant write paths obey the protocol.

### 7.1. Using a Shared Representative Row (*Guard Row*)

Add a table managing shift version state:

```sql
CREATE TABLE shift_guard (
    shift_id BIGINT PRIMARY KEY,
    version BIGINT NOT NULL DEFAULT 0
);

INSERT INTO shift_guard (shift_id, version) VALUES (42, 0);
```

Every transaction changing the on-call doctor count of shift `42` **updates the `shift_guard` row before reading and modifying the roster**:

```sql
BEGIN ISOLATION LEVEL REPEATABLE READ;

-- Writes to the same representative row, even if modifying different doctors.
UPDATE shift_guard
SET version = version + 1
WHERE shift_id = 42;
-- Verify exactly 1 row was updated.

SELECT COUNT(*) AS doctors_on_call
FROM shift_doctor
WHERE shift_id = 42 AND on_call = TRUE;
-- If count <= 1: ROLLBACK and reject leaving shift.

UPDATE shift_doctor
SET on_call = FALSE
WHERE shift_id = 42 AND doctor_id = 101 AND on_call = TRUE;

COMMIT;
```

The statements only illustrate **Session A's valid branch**; Session B does the same for doctor 202. When two `REPEATABLE READ` transactions try updating the same guard row on stale snapshots, PostgreSQL prevents both from completing this write conflict; the failed transaction must retry from the start to see fresh data. The count condition re-evaluated in the new transaction prevents an empty shift.

This approach increases write contention on the guard row, yet encapsulates a shift's invariant without raising the entire system to `SERIALIZABLE`. Ensure every action capable of altering the on-call doctor set (joining, leaving, switching shifts, deleting profiles) participates in the protocol and handles transaction failures.

### 7.2. Locking Before Reading at READ COMMITTED

Another approach is locking the representative row:

```sql
BEGIN ISOLATION LEVEL READ COMMITTED;

SELECT shift_id
FROM shift_guard
WHERE shift_id = 42
FOR UPDATE;

-- After holding the lock, re-read COUNT in a new statement.
SELECT COUNT(*)
FROM shift_doctor
WHERE shift_id = 42 AND on_call = TRUE;

-- Check condition; UPDATE; COMMIT or ROLLBACK.
```

If **all relevant write paths lock the guard before acting**, transactions on the same shift pass sequentially through the check-and-update section. At `READ COMMITTED`, `SELECT COUNT` after acquiring the lock can see commits that occurred before that statement started. Verify the guard row exists and keep the transaction open until writing completes.

Do not blindly copy this locking trick into `REPEATABLE READ` and expect it to refresh a previously established snapshot: a transaction's snapshot does not automatically change just because it waited on a lock. If using SI, **updating the same guard row** as in section 7.1 creates a clearer write conflict.

### 7.3. Conditional Update on a Single Row

If the invariant can be expressed as an update on **a single row**, you often do not need multi-statement read-then-modify:

```sql
UPDATE inventory
SET available = available - 1
WHERE product_id = 88 AND available >= 1;
```

Check the updated row count: `1` (reserved) or `0` (insufficient stock / missing row). This is quite different from the shift example: the inventory invariant is controlled right on the single row being modified. When a condition spans multiple rows, a single standalone `UPDATE` does not automatically protect the aggregate count.

## 8. How to Choose Between SI and Serializability?

| Scenario | SI may fit when... | Serializability or stronger protocol needed when... |
|---|---|---|
| Read-only reports | Multiple queries need a stable snapshot; no write decisions alter cross-row invariants. | Report has other requirements for point-in-time, freshness, or consistency with non-DB operations; evaluate individually. |
| Editing records by ID | Mostly touches one row; appropriate version/write-conflict checks exist. | Edit decision relies on relationships/totals across multiple rows that can change concurrently. |
| Scheduling, booking, member limits | Guard rows, locks, constraints, or conditional updates protect the invariant. | Rules depend on multiple rows / conditional queries without a complete dedicated safeguard. |
| Financial transactions and ledger entries | Atomic locks/updates and explicit, reconcilable constraints are designed. | Multiple aggregate conditions must hold concurrently that SI does not protect on its own. |

The guiding principle is **where the business invariant resides**, not simply "whether the transaction has multiple `SELECT`s." When an invariant depends on only one row, constraints/conditional updates can be cheaper and clearer. When an invariant depends on a set of rows mutable under concurrent transactions, model read-write dependencies and pick an enforcing mechanism.

**Verify actual implementations:** `READ COMMITTED`, `REPEATABLE READ`, `SNAPSHOT`, and `SERIALIZABLE` are names with non-uniform details across PostgreSQL, MySQL, SQL Server, and others. Java applications must not rely on Spring's `Isolation` enum names while skipping documentation and concurrency tests on the real DBMS/version.

## 9. Concurrency Testing and Operational Monitoring

### 9.1. Scenarios to Test

| Scenario | How to construct | Expected outcome |
|---|---|---|
| Two doctors leave shift under SI | Both run `SELECT COUNT = 2` before either commits; update two different rows. | Both may commit, leaving 0 on call: reproduces write skew. |
| Same schedule at `SERIALIZABLE` | Re-run with two serializable transactions on initial data. | Cannot both commit to create an empty shift; at least one is rejected/rolled back and needs retry. |
| Retrying an aborted transaction | Trigger conflict then re-invoke the entire transaction. | Retry reads fresh state; if 1 person remains, returns business error. |
| Writing to the same row under SI | Two transactions modify the same record from competing snapshots. | PostgreSQL prevents both from committing updates based on stale snapshots. |
| Partial transaction failure | Intentionally trigger an error mid-update. | Rolls back all changes belonging to the transaction. |
| Connection loss around commit | Simulate controlled client/DB failure. | Application queries request ID/status and avoids duplicate effects. |

A reliable test must **synchronize both transactions' read timing**; merely sending two requests "nearly simultaneously" without guaranteeing both see the initial state may fail to reproduce the bug.

### 9.2. Costs and Operations

SI is often useful for read flows needing stable snapshots and high concurrency. PostgreSQL's SERIALIZABLE retains many MVCC benefits, though tracking dependencies and aborting/retrying transactions also consumes resources:

- **Long transactions** hold snapshots longer, increasing version storage pressure and overlap probability with other transactions.
- **Unindexed queries** or large range scans can expand tracked dependencies and raise serialization failure risk. Proper indexes improve query efficiency, though they do not replace business logic checks.
- **Retry storms** on contended hotspots can amplify load; bound attempts, use backoff/jitter, and monitor SQLSTATE `40001`, latency, and failure rates.
- **Inconsistent write paths** easily break invariants even if some services choose `SERIALIZABLE`. Inventory all APIs, jobs, imports, and migrations capable of modifying data under the same rule.
- **Connection errors and uncertain commit outcomes** require idempotency and reconciliation; serialization retries and retrying a request with an unknown commit outcome are two distinct cases.

Serializability protects transaction schedules inside the database, yet does not replace authorization, prepared statements, input validation, backup/restore, or reliable event publishing to external systems. When updating the DB and sending external notifications, consider **transactional outbox** and duplicate-event handling; never assume a DB rollback revokes an already-succeeded HTTP call.

## 10. Self-Check Questions

1. Two transactions both read a consistent snapshot; why is that not enough to conclude their schedule is serializable?
2. If both transactions write to the same row, what mechanism does SI typically use to handle it? Why did the shift example still fail when they wrote two different rows?
3. In the shift example, prove that letting both A and B leave cannot correspond to either A → B or B → A.
4. What is the practical difference between PostgreSQL `REPEATABLE READ` and `SERIALIZABLE` when a read-write dependency cycle exists?
5. Why is retrying a `40001`-failed `UPDATE` inside the old transaction wrong? Which step must be re-read?
6. Under what conditions do a guard row and `SELECT ... FOR UPDATE` at `READ COMMITTED` prevent write skew? Why does merely waiting on a lock not refresh a snapshot in SI?
7. For single-row stock deduction, when is `UPDATE ... WHERE available >= ?` sufficient without a serializable transaction?
8. If `COMMIT` returns a connection error and the client does not know the final outcome, why can retrying the whole request be dangerous even if code handles `40001`?

## Key Takeaways

**Snapshot isolation** provides a consistent data view and typically prevents two competing transactions from modifying the same record concurrently, yet **does not automatically guarantee serializability** when transactions read a shared condition and write different rows. **Serializability** requires every accepted commit schedule to be equivalent to some serial order; PostgreSQL implements this at `SERIALIZABLE` using SSI and may abort transactions for the application to retry.

When designing persistence for Java, start with **business invariants**, identify data read and written by all relevant transactions, and choose appropriate isolation levels or conflict/locking mechanisms. Retries must open a new transaction, re-read data, and only treat success as confirmed once the commit outcome is known.
