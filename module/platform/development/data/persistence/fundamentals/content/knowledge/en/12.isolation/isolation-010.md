# SERIALIZABLE Level and the Conflict-Handling Cost of Maintaining Serial Equivalence

In a Java application with a **persistence** layer, transactions typically read current data, verify business rules, and then write the outcome. When multiple transactions run concurrently, each transaction may be correct in isolation yet **the overall outcome becomes wrong**. The **SERIALIZABLE** isolation level addresses this by requiring committed transactions to produce effects equivalent to **some valid serial execution order**.

That requirement has a cost: the database must block certain operations, track dependencies, or **abort conflicting transactions so the application can retry**, depending on the implementation. This lesson belongs to the **Isolation** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module, connecting directly to how Java designs transaction boundaries, error handling, query optimization, and concurrency control. Detailed examples use PostgreSQL to illustrate one concrete implementation; other DBMSs may use different strategies.

## 1. Learning Outcomes

After this lesson, you can:

1. Explain **serial equivalence / serializability** and distinguish it from "only one transaction can run at a time."
2. Identify **write skew** scenarios that transactions at lower isolation levels may fail to prevent.
3. Understand why SERIALIZABLE must resolve conflicts and why a valid transaction can still be rejected at commit time.
4. Write **SERIALIZABLE** transactions and implement safe **whole-transaction retries** in Java.
5. Evaluate costs in terms of locking, dependency tracking, retry rates, resource retention time, and end-to-end latency.

## 2. What Does "Serial Equivalence" Mean?

Suppose **T1** and **T2** are two transactions, each consisting of multiple data reads and writes.

- **Serial execution:** T1 completes before T2 starts, or vice versa; the two transactions do not interleave.
- **Concurrent execution:** the read/write steps of T1 and T2 can interleave to utilize resources and reduce wait times.
- **Serializable schedule:** even though execution steps interleave, the effects can be explained as if the committed transactions ran one after another in **some order**.

Simple example: an account has **100 points**. T1 adds 10 points, T2 adds 20 points. If both increment operations execute properly and record as two transactions, the final result is 130 points, compatible with **T1 → T2** or **T2 → T1**.

However, **merely comparing the final value of one column is not enough** to check serializability. You must also consider read results, decisions based on read data, and dependencies between transactions. A schedule can return read results **that could never appear in any serial execution order**.

~~~text
Serial execution A:    [ T1: read, process, write ] [ T2: read, process, write ]

Serial execution B:    [ T2: read, process, write ] [ T1: read, process, write ]

Concurrent execution:  T1: read ------ process -------- write --- commit
                       T2: --- read ------ process --- write -------- commit

SERIALIZABLE only accepts effects reducible to a valid serial order.
~~~

**SERIALIZABLE does not force every transaction to wait for others from start to finish.** The DBMS can let them run concurrently and resolve genuinely conflicting situations. SERIALIZABLE also does not automatically mean **linearizability / strict serializability**: that is a stronger guarantee regarding real-time wall-clock ordering between operations/transactions. When a system requires real-time ordering or distributed transactions across multiple DBs, inspect the exact infrastructure guarantees.

## 3. Counterexample: Two Doctors Leave the Shift Together

Hospital rule: **at least one doctor must always be on call**. Two doctors, A and B, are both on call. Each doctor is allowed to leave the shift if at least one other person remains on call.

Sample table:

~~~sql
-- PostgreSQL
CREATE TABLE duty_doctors (
    id BIGINT PRIMARY KEY,
    on_call BOOLEAN NOT NULL
);

INSERT INTO duty_doctors (id, on_call)
VALUES (101, TRUE), (102, TRUE);
~~~

### 3.1. Two Valid Transactions When Run Individually

Transaction **T1**: doctor 101 requests leave, sees two people on call, and turns off their own on-call status.

Transaction **T2**: doctor 102 does the same.

If T1 finishes completely before T2 runs:

1. T1 reads the count of on-call doctors as **2**, updates doctor 101 to **FALSE**, and commits.
2. T2 reads the count of on-call doctors as **1**, must reject the leave request, and **must not** update.
3. Doctor 102 remains on call; the rule still holds.

The order T2 then T1 yields a symmetric outcome: only one person leaves. **There is no valid serial order allowing both to leave**, provided each transaction properly executes its read and check rule.

### 3.2. Write Skew Bug When Both Transactions Read the Old Snapshot

Consider the following schedule:

| Time | Transaction T1 (doctor 101) | Transaction T2 (doctor 102) |
|---|---|---|
| 1 | Starts, reads **COUNT(on_call) = 2** | |
| 2 | | Starts, reads **COUNT(on_call) = 2** |
| 3 | Updates doctor **101 → FALSE** | |
| 4 | | Updates doctor **102 → FALSE** |
| 5 | COMMIT | |
| 6 | | COMMIT |

The two transactions **write to two different rows**, so a mechanism that only blocks concurrent updates to **the same row** may miss this business conflict. If both commit, the on-call count becomes **0**. Each transaction "read accurately at its point in time", yet the combined outcome breaks the invariant "at least one person on call."

This is **write skew**: transactions read a shared dataset to make decisions and then write different rows, rendering concurrent decisions mutually incompatible.

~~~mermaid
flowchart LR
    A["T1 reads: 2 on call"] --> B["T1 writes: doctor 101 off call"]
    C["T2 reads: 2 on call"] --> D["T2 writes: doctor 102 off call"]
    B --> E["If both commit: 0 on call"]
    D --> E
    E --> F["Violates business rule"]
~~~

**DBMS note:** in PostgreSQL, **REPEATABLE READ** is based on snapshot isolation and can allow this kind of schedule when two transactions update different rows. Do not generalize that conclusion to every database based only on the isolation level name; **REPEATABLE READ** implementations vary across DBMSs.

## 4. How Does SERIALIZABLE Handle Write Skew?

When both transactions run at SERIALIZABLE, the DBMS must ensure **the committed transactions** are equivalent to some serial order. In the doctor example, if both T1 and T2 read 2 on call, decide to leave, and modify their own rows, **both cannot be allowed to commit with that effect**.

One way to resolve this is:

1. Both T1 and T2 are allowed to read, check, and proceed with work.
2. The DBMS recognizes a concurrent dependency producing a non-serializable schedule.
3. The DBMS **aborts one transaction**, returning an identifiable error (PostgreSQL typically uses SQLSTATE **40001**, *serialization_failure*).
4. The application **rolls back if needed**, then **retries from the beginning** on the aborted transaction.
5. On the retry, the transaction reads the fresh state (only one doctor remains on call) and rejects the leave request per business rules.

There is no guarantee which doctor "wins"; the outcome depends on the schedule and DBMS mechanics. The error can occur during statement execution or at **COMMIT**. Some DBMSs also use locks to force transactions to wait, rather than relying primarily on aborts and retries.

### 4.1. SERIALIZABLE Does Not Replace Business Checks

Simply raising the isolation level is insufficient if the application **fails to read/check the condition** "at least one person on call", or if another write path deliberately bypasses this rule. A transaction can be completely serializable and still implement wrong business logic.

The goal is to combine:

- **Business invariant:** at least one doctor on call.
- **Check and update within the same transaction:** read COUNT, decide, update.
- **Strong enough isolation for relevant transactions:** prevent concurrent results that violate the invariant.
- **Retry and business outcome handling:** an aborted transaction must not be treated as completed.

For rules expressible with **PRIMARY KEY**, **UNIQUE**, **FOREIGN KEY**, **CHECK**, or a conditional UPDATE on the same row, leverage those mechanisms first. SERIALIZABLE is especially helpful when rules depend on **multiple rows or query result sets**, which are difficult to express with a single-row constraint.

## 5. SQL Experiment on PostgreSQL

Use **two separate SQL sessions/connections** to observe how two transactions interleave. Assume table **duty_doctors** is created as in section 3 and both rows have **on_call = TRUE** before each test run.

### 5.1. Testing Under REPEATABLE READ

**Session A:**

~~~sql
BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ;

SELECT COUNT(*) AS on_call_count
FROM duty_doctors
WHERE on_call = TRUE;
-- Expected: 2

-- Do not COMMIT yet; switch to Session B so B also reads.
UPDATE duty_doctors
SET on_call = FALSE
WHERE id = 101;

-- COMMIT after Session B has read and written its own row.
COMMIT;
~~~

**Session B:**

~~~sql
BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ;

SELECT COUNT(*) AS on_call_count
FROM duty_doctors
WHERE on_call = TRUE;
-- Once both have snapshots containing two doctors: 2

UPDATE duty_doctors
SET on_call = FALSE
WHERE id = 102;

COMMIT;
~~~

To reproduce the schedule, **do not run all of Session A before starting Session B**; pause the sessions between read/write steps as in the timeline table in section 3.2. In PostgreSQL REPEATABLE READ, when both transactions use appropriate snapshots and update two different rows, both can commit, creating write skew.

### 5.2. Switching to SERIALIZABLE

Restore the test data **after the previous transactions have ended**:

~~~sql
UPDATE duty_doctors SET on_call = TRUE;
~~~

Run the exact same schedule, changing only the transaction start statement in **both sessions**:

~~~sql
BEGIN TRANSACTION ISOLATION LEVEL SERIALIZABLE;
~~~

When two transactions exhibit the conflicting read/write pattern above, PostgreSQL SSI prevents **both from committing** successfully. One side will receive an error similar to:

~~~text
ERROR: could not serialize access due to read/write dependencies among transactions
SQLSTATE: 40001
~~~

Exact error text and timing depend on the situation; programs **should classify by SQLSTATE** rather than matching literal message strings.

The experiment demonstrates only one schedule. If the two transactions do not genuinely overlap—for example, T2 begins after T1 already committed and sees one doctor on call—both can finish **without a serialization error**, because T2 will reject leaving on its own per the rule.

## 6. Inside PostgreSQL: Serializable Snapshot Isolation (SSI)

PostgreSQL implements SERIALIZABLE using **Serializable Snapshot Isolation (SSI)**. This is a representative example of the strategy **allow concurrent execution, track dependencies, and abort a transaction when necessary**. Not every DBMS uses SSI; some implementations use range locks, read/write locks, or other coordination mechanisms.

### 6.1. Why Is "Same Snapshot" Not Enough?

Snapshot isolation gives a transaction a consistent data snapshot and typically detects **write-write** conflicts on the same row. However, write skew in the doctor example occurs through **read-write** interactions across rows:

- T1 reads that doctor 102 is still on call; T2 subsequently writes doctor 102's status to FALSE.
- T2 reads that doctor 101 is still on call; T1 subsequently writes doctor 101's status to FALSE.

Both decisions rely on data that the other transaction modifies. If T1 must precede T2 to explain the first dependency, yet T2 must precede T1 to explain the second dependency, they form a **dependency cycle**, and no valid serial order exists.

~~~text
T1 reads doctor 102's status
    \____ (T2 writes changes to data T1 read) ____> T2

T2 reads doctor 101's status
    \____ (T1 writes changes to data T2 read) ____> T1

          T1 --------> T2
           ^            |
           |____________|
          Cycle: cannot serialize both
~~~

In serializability theory, this is a form of **read-write antidependency**. SSI observes dangerous relationships and decides to abort a transaction as needed. The cycle diagram above aids intuition; the actual SSI algorithm tracks **dangerous structures** involving dependencies and commit metadata, which is more nuanced than "abort immediately on any direct cycle."

### 6.2. SIREAD / Predicate Locking to Track Read Data

PostgreSQL uses read tracking markers, often displayed as **SIReadLock**, to know which data or query ranges a transaction relied upon. When another transaction writes to that data, the DBMS has the basis to identify read-write relationships.

Points to distinguish:

- **SIReadLock is not a regular read lock that forces writers to wait**. It primarily serves SSI conflict detection.
- Markers can be attached at row, page, or relation level; when the system runs short of fine-grained tracking memory, granularity can be promoted to broader scopes.
- Queries scanning many rows or entire tables can create broad read markers and **increase the risk of false-positive conflicts**.
- PostgreSQL may abort a transaction because of a potentially dangerous conflict history, even if the application believes two requests "did not truly contend." That is a **false positive** in conservative detection, not evidence of data corruption.

SSI avoids locking every reader/writer upfront, but in return requires memory, dependency-tracking work, and abort/retry handling. Although SIReadLock does not block writes like a traditional shared lock, transactions can still wait on **write locks, row locks, or relation locks** for other reasons.

### 6.3. Conditions for SERIALIZABLE Reasoning to Hold

If multiple write paths act on the same invariant, **all relevant transactions must use a compatible coordination mechanism**. In PostgreSQL, to rely on SSI guarantees for the application, ensure the relevant read/write transactions all use SERIALIZABLE or another sufficiently strong protection mechanism. Mixing transactions at weaker isolation levels without analysis can undermine business assumptions.

SERIALIZABLE guarantees apply to operations managed by the database inside the transaction. It **does not** automatically roll back a sent email, an executed HTTP call, or an operation on another database without external transaction/coordination mechanisms.

## 7. Conflict-Handling Costs: There Is No "Free Safety"

SERIALIZABLE can be an excellent fit for critical business logic, yet requiring serial equivalence introduces costs that must be measured under realistic workloads.

| Cost category | Cause | Observable signs |
|---|---|---|
| **Dependency / lock tracking** | DBMS must remember read datasets and conflict relationships | CPU, lock-management memory, queries with wide read scopes |
| **Transaction aborts** | A schedule cannot allow all transactions to commit | **SQLSTATE 40001** errors, transaction rollbacks |
| **Retries** | Application must re-read, recompute, and re-write from scratch | Increased SQL execution counts, higher latency |
| **Wait times** | Some SERIALIZABLE strategies use locks/waits; SSI still has normal write locks | Lock waits, busy connections, timeouts |
| **Resource contention** | Long transactions hold snapshots, locks, and connections longer | Pool exhaustion, long transactions, rising tail latency |
| **Reduced throughput** | More work is aborted or waiting | Lower commits/second despite high attempt counts |

There is no universal rule like "SERIALIZABLE is always X% slower." A mostly read workload with short, non-overlapping transactions may incur very small overhead. Conversely, many transactions reading a hot dataset and updating related rows can trigger frequent serialization errors.

### 7.1. Expected Cost of Retries

For illustration, suppose each transaction attempt has an independent probability **p** of being aborted due to conflict, and **1 − p** of succeeding. With unlimited retries and constant probability, the expected number of attempts per success is:

\[
E[\text{attempts}] = \frac{1}{1-p}
\]

For example, with **p = 0.2**, the ideal average is **1.25 attempts** per successful transaction. This is **only an explanatory model**: in real systems, attempts are usually **not independent**; synchronized retries can cause further collisions, longer transactions raise load, and capping retries forces some requests to return errors.

Therefore, looking only at "count of eventually successful transactions" hides wasted SQL runs, CPU, and I/O. Measure **attempt counts**, **40001 rates**, **time to eventual success**, and **requests exhausted past retry limits**.

### 7.2. Query Patterns That Easily Amplify Conflicts

- **Full-table reads before writing:** e.g., counting all rows with status TRUE even when business logic concerns only one small group.
- **Long-lived transactions:** many SQL operations, heavy Java processing, or network service calls inside the transaction.
- **Hot keys:** many requests modifying the same state-control row, such as a summary account or global counter.
- **Decisions over wide datasets:** reading a large set to make a small update makes many transactions mutually dependent.
- **Immediate, synchronized retries:** all failed requests re-sent instantly, colliding again on the same data.

A specific consideration: replacing "count all doctors" with reading **only the doctors of the target shift**, backed by an appropriate index, narrows the involved data scope. Still, index tuning is not a substitute for transaction guarantees.

## 8. Java JDBC: Re-running the Entire Transaction on SQLSTATE 40001

Serialization errors are an expected outcome in a system using SERIALIZABLE under concurrent load. For PostgreSQL, **SQLSTATE 40001** is the standard signal used to decide on a retry.

**Rule:** after a serialization failure, re-run **the entire transaction**, including **every read used to make decisions**, not just the final UPDATE statement. Keeping the old COUNT value would make decisions based on an outdated snapshot.

Below is a Java example using JDBC 4.x. The **leaveDuty** method checks that at least one doctor remains on call after the requested doctor leaves the shift. Each attempt acquires a fresh connection from DataSource, runs its own SERIALIZABLE transaction, and allows up to three attempts.

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class DutyService {
    private static final int MAX_ATTEMPTS = 3;
    private final DataSource dataSource;

    public DutyService(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void leaveDuty(long doctorId) throws SQLException {
        for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
            try {
                leaveDutyOnce(doctorId);
                return;
            } catch (SQLException failure) {
                boolean serializationFailure =
                        "40001".equals(failure.getSQLState());

                if (!serializationFailure || attempt == MAX_ATTEMPTS) {
                    throw failure;
                }

                // One transaction failed; next attempt opens a new transaction.
                // Production should apply bounded backoff + jitter here.
                // DO NOT reuse the previous COUNT result or Connection.
            }
        }
    }

    private void leaveDutyOnce(long doctorId) throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            // This example owns a new transaction; do not accept a connection
            // already inside a transaction managed by another layer.
            if (!connection.getAutoCommit()) {
                throw new SQLException("Connection already has an outer transaction");
            }

            int oldIsolation = connection.getTransactionIsolation();
            connection.setTransactionIsolation(
                    Connection.TRANSACTION_SERIALIZABLE);
            connection.setAutoCommit(false);

            boolean transactionEnded = false;
            try {
                int onCallCount;
                try (PreparedStatement query = connection.prepareStatement(
                        "SELECT COUNT(*) FROM duty_doctors WHERE on_call = TRUE");
                     ResultSet result = query.executeQuery()) {
                    result.next();
                    onCallCount = result.getInt(1);
                }

                if (onCallCount <= 1) {
                    throw new IllegalStateException(
                            "Cannot leave the shift without any doctor");
                }

                int updated;
                try (PreparedStatement update = connection.prepareStatement(
                        "UPDATE duty_doctors "
                        + "SET on_call = FALSE "
                        + "WHERE id = ? AND on_call = TRUE")) {
                    update.setLong(1, doctorId);
                    updated = update.executeUpdate();
                }
                if (updated != 1) {
                    throw new IllegalStateException(
                            "Doctor does not exist or is no longer on call");
                }

                connection.commit();
                transactionEnded = true;
            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                    transactionEnded = true;
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            } finally {
                // Restore only when the transaction ended cleanly.
                // If rollback failed, do not re-enable auto-commit to avoid
                // accidentally committing work in an indeterminate state.
                if (transactionEnded) {
                    connection.setAutoCommit(true);
                    connection.setTransactionIsolation(oldIsolation);
                }
            }
        }
    }
}
~~~

**Success path:** the transaction reads the on-call doctor count, validates the condition, updates exactly one row, and commits. If a concurrent transaction creates a non-serializable schedule, JDBC receives a **SQLException** with SQLSTATE **40001**; the code rolls back if needed, closes that attempt's connection, and retries starting from reading the doctor count.

**Business rejection path:** if only one doctor remains on call, the method throws **IllegalStateException**; that is a valid business outcome and **must not be retried blindly**. If all three retries are exhausted due to 40001, the error propagates to the caller to return a temporary failure or schedule a retry per policy.

**Scope of the example:** the code explicitly manages connections, transactions, and isolation levels. Production systems also need **bounded randomized backoff**, retry-count metrics, timeouts, and a connection pool policy that **resets/discards** broken connections. If rollback fails or commit status is unknown, never treat a connection as safe for reuse. Errors restoring connection properties should also be logged and handled per pool rules. The snippet focuses on illustrating the retry decision; real systems should configure pools/frameworks accordingly.

### 8.1. Indeterminate COMMIT Errors Are a Different Case

**Serialization failure (40001)** indicates the transaction did not commit as intended and is suitable for re-running the entire unit of work once the transaction is cleaned up.

**A connection failure while sending COMMIT** can leave the client **not knowing** whether the DBMS committed before the response was lost. Do not treat every **SQLException** as 40001 and retry unconditionally, especially for funds transfers, order placement, or billing operations.

For operations whose effects must not be duplicated, use a stable **operation_id / idempotency key** stored within the same transaction, verifying status before re-issuing a request whose commit result was ambiguous. In addition, side effects outside the database (sending email, HTTP calls, publishing messages) should be separated from the retryable part, such as via a **transactional outbox**.

## 9. When Using Spring: The Retry Boundary Must Sit Outside the Transaction

In Spring, the isolation level can be requested via annotation:

~~~java
@Service
public class DutyCommandService {
    private final DutyRepository repository;

    public DutyCommandService(DutyRepository repository) {
        this.repository = repository;
    }

    @Transactional(isolation = Isolation.SERIALIZABLE)
    public void leaveDutyOnce(long doctorId) {
        int count = repository.countOnCall();
        if (count <= 1) {
            throw new IllegalStateException("At least one doctor must remain on call");
        }
        if (repository.markOffDuty(doctorId) != 1) {
            throw new IllegalStateException("Unable to update doctor");
        }
    }
}
~~~

This is illustrative code: Spring imports and the two **DutyRepository** methods must be implemented in the application. The transaction manager usually commits when the method returns; therefore, a serialization failure can also happen **after the method body finishes**, right when the interceptor attempts to commit.

Consequently:

1. **The caller outside the transaction** is responsible for bounding retry attempts.
2. Each retry calls **the `@Transactional` method through the Spring proxy**, creating a fresh transaction; avoid self-invocation from within the same object where the proxy is bypassed.
3. Only retry errors identified as transient/retryable; Spring exception classes depend on the driver and exception translation. Inspect SQLSTATE / root cause when identifying serialization errors.
4. Ensure external non-DB side effects **are not executed multiple times** if the transaction must retry.

If using **@Retryable** or another retry interceptor, verify **interceptor ordering** so the retry wraps the entire transaction. Never mix manual commit/rollback on a connection managed by Spring.

## 10. Strategies to Reduce Conflicts While Keeping Business Logic Correct

No single solution is optimal for every problem. Choose based on **data invariants, query patterns, and contention levels**.

### 10.1. Keep Transactions Short

Start the transaction close to the first SQL statement requiring consistency; check/write the mandatory conditions; commit as soon as sufficient information is gathered. Avoid holding a transaction open to make HTTP calls, render PDFs, send emails, read large files, or perform heavy computation that does not need data locks.

In Java, this also reduces how long a JDBC Connection is checked out from the pool, how long snapshots are retained, and the probability of overlapping concurrent transactions.

### 10.2. Narrow the Read Set and Use Appropriate Indexes

If the rule is "at least one doctor on call **per shift**", model the shift in the schema and filter by **shift_id**, rather than counting across the entire hospital. An index serving that specific filter query can reduce scanned pages, read-tracking footprint, and execution cost.

Example when the schema includes **shift_id**:

~~~sql
-- Design example for a shift model with shift_id:
SELECT COUNT(*)
FROM duty_doctors
WHERE shift_id = :shift_id AND on_call = TRUE;

-- Consider an appropriate index after measuring queries and write load:
-- CREATE INDEX ... ON duty_doctors(shift_id) WHERE on_call = TRUE;
~~~

The SQL lines only illustrate scoping the constraint per shift; **shift_id does not yet exist in the DDL in section 3**, so the schema must be updated if used for real. The **:shift_id** syntax is a named parameter used by some SQL libraries, not standard PostgreSQL JDBC bind parameter syntax; use **?** in plain JDBC.

Do not create indexes solely to "fix SERIALIZABLE" without measuring **EXPLAIN**, scanned pages, write overhead, and 40001 rates.

### 10.3. Leverage DB-Level Invariants and Intentional Locking

Many rules can be protected more simply:

- **UNIQUE** for requirements that codes must not duplicate.
- **CHECK** for single-row conditions, such as non-negative balances.
- **Conditional UPDATE** when checking and writing on the same row.
- **Locking a coordinating record** with **SELECT ... FOR UPDATE**, or updating a summary row representing the dataset, if designed so every write flow obeys it.

For example, if all shift updates must lock the same representative shift row before counting and modifying doctors, transactions can be ordered by that lock even at a lower isolation level. This approach can **reduce serialization aborts at the cost of increased wait times and hot-lock bottlenecks**. You must ensure every write path follows the exact same protocol.

### 10.4. Choose Isolation Level by Business Need

| Need | Direction to consider |
|---|---|
| Catalog lookups, stats reads tolerating changes during read | DBMS default isolation level may fit; define consistency requirements first |
| Updating an order by ID with condition expressed in one UPDATE | Atomic operations/constraints often matter more than raising the whole service to SERIALIZABLE |
| Rules spanning multiple rows, prone to write skew or decision-affecting phantoms | SERIALIZABLE or a proven locking protocol |
| Long, read-only reports needing a consistent snapshot | Consider read-only transactions at an appropriate isolation level; avoid holding snapshots too long |
| Transactions updating hot rows at high frequency | Measure lock waits, retries, and consider data modeling, load partitioning, or coordination |

Do not raise **every transaction across the entire application** to SERIALIZABLE by default when most workflows do not need it; doing so can add overhead and risk from retry errors in flows not designed to handle them.

### 10.5. Special Optimization for Read-Only Transactions

PostgreSQL supports **SERIALIZABLE READ ONLY DEFERRABLE**:

~~~sql
BEGIN TRANSACTION ISOLATION LEVEL SERIALIZABLE READ ONLY DEFERRABLE;

SELECT COUNT(*) FROM duty_doctors WHERE on_call = TRUE;

COMMIT;
~~~

For read-only transactions, **DEFERRABLE** can cause the transaction to **wait for a safe snapshot** at query start to avoid dependency-tracking overhead and prevent serialization failures during subsequent reads. The price is **wait time before processing can begin**. This is a PostgreSQL-specific feature; do not use it for transactions that need to write data.

## 11. Observing and Measuring Costs in Real Systems

To evaluate effectiveness, measure **the right signals** instead of treating SERIALIZABLE as a black box.

### 11.1. At the Java Application Layer

Record metrics by business operation / query name:

- **transaction_attempts_total**: total attempts, including initial attempt and retries.
- **transaction_serialization_failures_total**: count of **SQLSTATE 40001** errors.
- **transaction_retry_exhausted_total**: count of requests exhausting retries without succeeding.
- **transaction_duration**: per-attempt latency and **end-to-end** request latency including retries.
- **transaction_success_total** and business error codes: to distinguish valid business rejections from infrastructure conflicts.

Do not log SQL containing passwords, tokens, or unnecessary PII. Attach **correlation ID** and **operation_id** for reconciliation without leaking sensitive data.

### 11.2. In PostgreSQL

Inspect database-wide summary stats:

~~~sql
SELECT
    datname,
    xact_commit,
    xact_rollback,
    deadlocks
FROM pg_stat_database
WHERE datname = current_database();
~~~

**xact_rollback** reflects all rolled-back transactions tracked in stats, **not the count of 40001 errors**. **deadlocks** counts deadlocks, which are not equivalent to serialization failures. Combine application SQLSTATE metrics or database logs to know the exact frequency of serialization failures.

Monitor long-running open transactions:

~~~sql
SELECT
    pid,
    state,
    now() - xact_start AS transaction_age,
    wait_event_type,
    wait_event
FROM pg_stat_activity
WHERE datname = current_database()
  AND xact_start IS NOT NULL
ORDER BY xact_start;
~~~

Inspect **SIReadLock** footprints when diagnosing SSI:

~~~sql
SELECT locktype, mode, granted, COUNT(*) AS lock_count
FROM pg_locks
WHERE mode = 'SIReadLock'
GROUP BY locktype, mode, granted
ORDER BY lock_count DESC;
~~~

**pg_locks** output is a point-in-time snapshot at query execution; do not infer all 40001 causes solely from SIReadLock counts. Access to stats views and detail visibility also depend on user privileges and PostgreSQL version.

### 11.3. Controlled Load Experiments

1. Create representative data and define the **business invariant** to protect.
2. Run multiple Java threads across low-contention data groups, then gradually increase threads targeting hot groups.
3. Measure simultaneously **throughput**, **40001** rate, retries/request, p95/p99 latency, and busy connection count.
4. Compare against intentional locking or atomic UPDATE solutions if they protect the same invariant.
5. Verify data correctness **after the test**; high speed with a violated invariant is a failure.

For the two-doctor demo, the invariant to assert is **COUNT(*) WHERE on_call = TRUE >= 1** after all transactions complete. For rigorous verification, runs need controlled concurrent schedules, sufficient attempts, and final state verification.

## 12. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| "SERIALIZABLE forces the DB to run transactions one by one." | It requires **effects matching a serial order**, while still allowing concurrent execution. |
| "If two transactions don't write the same row, there's no conflict." | **Read-write dependencies** can create write skew even when writing different rows. |
| "A valid SQL transaction is guaranteed to commit." | It can be aborted with **40001** due to dependencies with another transaction. |
| "Retrying only the failed SQL statement is enough." | You must re-run **the entire transaction**, including reads used for decisions. |
| "SERIALIZABLE guarantees application logic is right." | Proper business checks and data constraints are still required. |
| "Error 40001 is a deadlock." | **40001** is serialization failure; PostgreSQL deadlocks typically carry **40P01**. |
| "More retries always guarantee success." | Unbounded retries can cause load storms; limits and backoff are required. |
| "With SERIALIZABLE, sending email inside a transaction is safe." | External non-DB side effects do not roll back when a transaction aborts. |
| "SERIALIZABLE has the same mechanism and cost in all DBMSs." | Guarantees and implementation algorithms must be checked per specific DBMS. |
| "Adding indexes definitely eliminates all 40001 errors." | Indexes can narrow read scopes but do not eliminate all business conflicts. |

## 13. Self-Check Exercises

### Exercise 1 — Analyzing an Execution Schedule

Two doctors A and B are both on call. T1 and T2 both read COUNT = 2, and then turn off A's and B's on-call status respectively. If both commit, is the schedule serializable?

**Suggested answer:** No. In any serial execution order, the second transaction must see COUNT = 1 and reject the leave. A schedule letting both leave does not match any valid serial order.

### Exercise 2 — Finding What Must Be Retried

Transaction T1 uses JDBC:

1. Reads available seats for a class.
2. If seats remain, inserts a registration row.
3. Commit receives **SQLSTATE 40001**.

When retrying, can you keep the "available seats" value read in step 1?

**Suggested answer:** No. You must open a new transaction and re-read; the result in step 1 belonged to a rejected snapshot/schedule.

### Exercise 3 — Choosing a Solution with Coordinating Locks

A system has a **shift** table, one row per shift, and a **duty_doctors** table. Every operation changing on-call doctors can be required to run **SELECT ... FOR UPDATE** on the corresponding shift row before checking and updating.

How does that solution differ from SERIALIZABLE with SSI?

**Suggested answer:** Locking the shift row makes transactions on the same shift **wait for each other and serialize deliberately** if all write paths comply. SSI lets them run concurrently and aborts one side when dangerous dependencies are detected. Locking can increase wait time; SSI can increase retries.

### Exercise 4 — Calculating Retry Cost

Suppose the probability of a single attempt being aborted by conflict is **20%**, independent across attempts, with unlimited retries. What is the expected number of attempts under the simple model?

**Suggested answer:** \(1/(1-0.2) = 1.25\) attempts per successful transaction. In real systems you must measure because retries alter contention levels.

### Exercise 5 — Distinguishing Errors

A service receives two SQLSTATE errors in two situations:

- **40001** when a transaction is rejected due to concurrent scheduling.
- **23505** when inserting an order code duplicates a UNIQUE constraint.

Should both be retried unconditionally?

**Suggested answer:** No. **40001** is typically an appropriate case to retry **the entire transaction**. **23505** may be a genuine duplicate-code business error; only handle/retry if the code-generation algorithm and business policy clearly define how to resolve it. All retries must be bounded and protect idempotency.

### Exercise 6 — Interpreting Metrics

After enabling SERIALIZABLE, PostgreSQL's **xact_rollback** metric rises. Can you immediately conclude "every rollback is an SSI error"?

**Suggested answer:** No. xact_rollback includes many causes; measure **SQLSTATE 40001** in the application, inspect logs, and combine with other metrics.

## 14. Takeaways to Apply in the Persistence Layer

**SERIALIZABLE** guarantees that the effects of committed transactions can be explained by some valid serial execution order. It prevents schedules causing anomalies like **write skew**, even when transactions write **different rows** while making decisions based on each other's data.

Stronger guarantees come with the cost of dependency tracking, waiting, rollbacks, and **retrying entire transactions**. In PostgreSQL, SSI tracks read-write dependencies and can return **SQLSTATE 40001**; Java applications must treat that as a retry-design signal, not merely a random SQL error.

When designing persistence for real business workflows, define invariants first, keep transaction boundaries short, use suitable isolation levels or locks, ensure all relevant write paths obey the rules, and then measure conflict rates and latency under load. For operations with external non-DB side effects or uncertain COMMIT outcomes, add idempotency/outbox mechanisms and reconciliation policies. Done this way, SERIALIZABLE becomes a clear tool for **preserving data correctness as system concurrency grows**, with operational costs understood and controlled.
