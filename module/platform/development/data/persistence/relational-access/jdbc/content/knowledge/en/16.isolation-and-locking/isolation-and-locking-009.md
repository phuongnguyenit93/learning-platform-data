# Identifying Deadlocks and Transaction Serialization Failures in JDBC

In the **Isolation and Locking** chapter, two errors that frequently appear when multiple transactions access data concurrently are **deadlocks** and **serialization failures**. Both can cause a transaction to be aborted or require re-execution, yet **their causes and prevention strategies are different**.

With **JDBC**, a Java application connects to a relational database via a driver or `DataSource`, uses `PreparedStatement` and `ResultSet` for SQL operations, and uses `Connection` to control transactions. Distinguishing these two errors accurately helps an application handle concurrent CRUD, pick appropriate isolation levels, and build retry mechanisms that neither lose nor duplicate data.

After this lesson, you will be able to:

- Describe the lock wait cycle leading to a deadlock and how the DBMS chooses a victim transaction.
- Explain why a non-serializable execution schedule can fail even without any lock wait cycle.
- Inspect `SQLException`, `SQLState`, and DBMS vendor error codes to identify the situation.
- Design short transactions, consistent lock ordering, and retries of the **entire unit of work** in a new transaction.
- Distinguish retryable errors, lock timeouts, optimistic locking conflicts, and undetermined `commit()` outcomes.

## 1. At a Glance: Deadlock and Serialization Failure

| Aspect | Deadlock | Serialization failure |
| --- | --- | --- |
| Nature | Transactions **wait for each other's resources/locks in a cycle**, unable to proceed together | The DBMS cannot confirm a transaction history satisfying **serializable** requirements |
| Typical condition | Two transactions hold different locks and request each other's locks | Concurrent reads/writes form dependencies that could yield outcomes not equivalent to any serial order |
| Requires a lock wait cycle? | Yes, under the lock-wait deadlock model | **No** |
| Can it happen at `READ COMMITTED`? | Possible | Some DBMSs only report serialization errors in conflict-tracking modes/mechanisms such as `SERIALIZABLE`; behavior varies by DBMS |
| Behavior on detection | The DBMS usually picks one transaction as a victim and aborts it to release locks | The DBMS may abort one transaction to preserve serializability, even at `COMMIT` time |
| Prevention | Acquire locks in a fixed order, keep transactions short, use proper indexes | Design invariants properly, choose suitable isolation, implement full-transaction retry |
| Immediate recovery | End/roll back the failed transaction, retry when safe | End the failed transaction, re-read fresh data, and re-execute the entire logic |
| Example PostgreSQL error code | `40P01` (`deadlock_detected`) | `40001` (`serialization_failure`) |

**Key point:** A DBMS can detect deadlocks across multiple isolation levels; raising or lowering isolation **does not guarantee eliminating deadlocks**. Conversely, a serialization error does not necessarily indicate that transactions are stuck in a lock wait cycle.

## 2. How Does a Deadlock Form?

Suppose two accounts have rows `accounts.id = 10` and `accounts.id = 20`. Concurrently, transactions T1 and T2 both need to modify both accounts, but **in opposite orders**:

| Time | T1 | T2 |
| --- | --- | --- |
| 1 | `UPDATE accounts ... WHERE id = 10` → holds lock on row 10 | — |
| 2 | — | `UPDATE accounts ... WHERE id = 20` → holds lock on row 20 |
| 3 | Wants `UPDATE ... WHERE id = 20` → **waits for T2** | — |
| 4 | — | Wants `UPDATE ... WHERE id = 10` → **waits for T1** |
| 5 | T1 waits for T2 | T2 waits for T1 |

```mermaid
flowchart LR
    T1["Transaction T1<br/>holding lock on row 10"] -->|"waiting for lock on row 20"| T2["Transaction T2<br/>holding lock on row 20"]
    T2 -->|"waiting for lock on row 10"| T1
```

This is a **cycle** in the *wait-for graph*. If both keep holding their locks and waiting for each other, neither transaction can finish on its own. The DBMS typically runs a deadlock detector and picks one transaction to abort so the other can proceed.

### Illustrative SQL Schedule Using Two Sessions

*Session A – T1:*

```sql
BEGIN;
UPDATE accounts SET balance_cents = balance_cents + 1
WHERE id = 10;

-- After session B has modified row 20:
UPDATE accounts SET balance_cents = balance_cents + 1
WHERE id = 20; -- May have to wait.
```

*Session B – T2:*

```sql
BEGIN;
UPDATE accounts SET balance_cents = balance_cents + 1
WHERE id = 20;

-- While session A is waiting on row 20:
UPDATE accounts SET balance_cents = balance_cents + 1
WHERE id = 10; -- Creates wait cycle.
```

This illustrates SQL under locking mechanisms of common DBMSs; `BEGIN` is used to denote transactions in an SQL client. In **plain JDBC**, applications typically use `conn.setAutoCommit(false)` and then `commit()`/`rollback()` instead of sending `BEGIN` directly.

**Possible outcome:** PostgreSQL reports `SQLSTATE 40P01` to one of the two sessions; InnoDB may report a deadlock error with vendor code **1213**. The remaining transaction is freed from the wait cycle. Never assume **T1** or **T2** is always the victim: selection depends on the DBMS and situation.

### Why Does Ordering Locks Reduce Deadlocks?

If every transaction **always locks row 10 before row 20**, T2 may wait for T1 on row 10, but T2 does not already hold row 20 to make T1 wait in return. A wait cycle of that form will not arise.

However, consistent ordering only **reduces** deadlocks; it does not guarantee eliminating them completely. A DBMS may also lock indexes, foreign keys, rows modified by triggers, or other resources. All update paths must be evaluated together.

## 3. How Does a Serialization Failure Occur?

The `SERIALIZABLE` isolation level requires the outcome of concurrent transactions to match some **serial** execution order. A DBMS may enforce this using locks, read/write dependency tracking, MVCC/SSI mechanisms, or other methods.

A **serialization failure** occurs when the DBMS determines a transaction cannot be confirmed while still satisfying the required isolation constraint. In PostgreSQL, the common SQLSTATE is **`40001`**. The error can be raised during a read, a write, or when calling `commit()`.

### Write Skew Example: At Least One Doctor Must Remain on Call

Sample table:

```sql
CREATE TABLE on_call (
    shift_id   BIGINT NOT NULL,
    doctor_id  BIGINT NOT NULL,
    is_on_call BOOLEAN NOT NULL,
    PRIMARY KEY (shift_id, doctor_id)
);
```

In shift `shift_id = 7`, two doctors `101` and `202` are both on call. Business rule: **each shift must always have at least one doctor on call**.

Two concurrent transactions both run:

```sql
SELECT COUNT(*)
FROM on_call
WHERE shift_id = 7 AND is_on_call = TRUE;

-- Only allow going off call if the count is greater than 1.
```

T1 sees `2`, then updates `doctor_id = 101` to off call. T2 also sees `2`, then updates `doctor_id = 202` to off call. The two `UPDATE`s write to **two different rows**.

| Step | T1 | T2 |
| --- | --- | --- |
| 1 | Counts on-call doctors → 2 | — |
| 2 | — | Counts on-call doctors → 2 |
| 3 | Takes doctor 101 off call | — |
| 4 | — | Takes doctor 202 off call |
| 5 | Attempts to commit | Attempts to commit |

If both commit against their old snapshots, the shift is left with **0 doctors**, violating the rule. No lock wait cycle is required: each side updates a different row.

With a `SERIALIZABLE` implementation having proper conflict detection (such as PostgreSQL Serializable Snapshot Isolation), the DBMS can **abort one of the two transactions** with `40001`. The retried transaction reads the fresh state (only one doctor left on call) and rejects the request to go off call.

```mermaid
sequenceDiagram
    participant T1 as T1: doctor 101
    participant DB as Serializable DBMS
    participant T2 as T2: doctor 202
    T1->>DB: SELECT COUNT → 2
    T2->>DB: SELECT COUNT → 2
    T1->>DB: UPDATE 101 → off call
    T2->>DB: UPDATE 202 → off call
    T1->>DB: COMMIT
    DB-->>T1: Success (example)
    T2->>DB: COMMIT
    DB-->>T2: 40001 serialization failure (example)
    Note over T2,DB: Retry the full transaction and read fresh COUNT
```

**Note:** This is *one illustrative schedule*, not a guarantee that every DBMS errors at `COMMIT` or chooses T2 as the victim. A system might detect conflicts earlier, block preemptively, or use another coordination method.

At a lower isolation level, such as some snapshot isolation implementations, *write skew* may go unprevented. Thus, **proper isolation is part of invariant design**, alongside SQL constraints and business logic.

## 4. Identifying Errors When Working with JDBC

When an SQL statement fails, JDBC normally throws `SQLException`, potentially carrying `SQLState`, a DBMS-specific vendor error code, a chained list of exceptions, and `SQLException` subclasses.

```java
import java.sql.SQLException;

public static void logSqlFailure(SQLException error) {
    for (SQLException current = error;
         current != null;
         current = current.getNextException()) {
        System.err.printf(
            "SQLState=%s, vendorCode=%d, type=%s%n",
            current.getSQLState(),
            current.getErrorCode(),
            current.getClass().getSimpleName()
        );
    }
}
```

Do not log raw sensitive parameters or full SQL containing personal data. Include the operation name, request ID, retry attempt count, and transaction duration for diagnostics.

### Common Error Code Table

| DBMS / context | Typical indicator | Interpretation |
| --- | --- | --- |
| PostgreSQL | `SQLSTATE 40P01` | `deadlock_detected` |
| PostgreSQL | `SQLSTATE 40001` | `serialization_failure` |
| MySQL/InnoDB | Vendor code `1213`, usually SQLSTATE `40001` | Deadlock; engine may roll back victim transaction |
| MySQL/InnoDB | Vendor code `1205`, usually SQLSTATE `HY000` | Lock wait timeout; distinct from deadlock |
| SQLState class `40` | Codes starting with `40` | Transaction rollback error class; **not every code means deadlock** |
| SQLState class `08` | Codes starting with `08` | Connection error; commit outcome may be unknown |
| JDBC, no exception | `executeUpdate() == 0` | May be an optimistic locking conflict or no matching row; **not a deadlock** |

**Do not infer from a single code independently of the DBMS.** For instance, `40001` means serialization failure in standard SQLSTATE, yet MySQL commonly uses it for InnoDB deadlocks (vendor code `1213`). To distinguish them for monitoring or user guidance, combine the DBMS type, SQLState, and vendor code.

JDBC provides classes like `SQLTransactionRollbackException` and `SQLTransientException`. These are useful hints, though drivers map specific errors differently. Do not rely solely on `instanceof` to retry every case.

### Sample Classifier Function for Two Specific DBMSs

```java
import java.sql.SQLException;

enum Dbms { POSTGRESQL, MYSQL }
enum ConflictKind {
    DEADLOCK, SERIALIZATION_FAILURE, LOCK_TIMEOUT,
    CONNECTION_FAILURE, OTHER
}

static ConflictKind classify(SQLException e, Dbms dbms) {
    String state = e.getSQLState();
    int vendorCode = e.getErrorCode();

    if (state != null && state.startsWith("08")) {
        return ConflictKind.CONNECTION_FAILURE;
    }

    if (dbms == Dbms.POSTGRESQL) {
        if ("40P01".equals(state)) return ConflictKind.DEADLOCK;
        if ("40001".equals(state)) {
            return ConflictKind.SERIALIZATION_FAILURE;
        }
    }

    if (dbms == Dbms.MYSQL) {
        if (vendorCode == 1213) return ConflictKind.DEADLOCK;
        if (vendorCode == 1205) return ConflictKind.LOCK_TIMEOUT;
    }

    return ConflictKind.OTHER;
}
```

The snippet above illustrates mapping only for **PostgreSQL and MySQL/InnoDB**. In real applications, verify against the active driver/DBMS version, optionally traverse `getNextException()`, and define explicit policies per error kind. Not every `OTHER` code is permanently unretryable, but you should not retry automatically without evidence.

## 5. Distinguishing Deadlocks, Lock Wait Timeouts, and Business Conflicts

Three situations are frequently confused:

### 5.1. Deadlock: There Is a Wait Cycle

T1 holds lock A and waits for B; T2 holds lock B and waits for A. The DBMS detects the cycle and aborts one transaction.

### 5.2. Lock Wait Timeout: Waiting Too Long Without Necessarily Having a Cycle

T1 holds lock A while running a long transaction. T2 merely waits for A and holds no resource T1 needs. After a time limit, the DBMS reports a **lock timeout**. This may be a one-way wait relationship:

```mermaid
flowchart LR
    T2["T2 waiting"] -->|"waiting for lock A"| T1["T1 holding lock A"]
```

There is no edge pointing back, so **there is insufficient evidence of a deadlock**.

In MySQL/InnoDB, by default many lock wait timeouts roll back only the **waiting statement**, whereas a deadlock typically causes the engine to roll back the **entire victim transaction**. Configuration, engine, and error type affect actual behavior; do not apply one rule mechanically to every DBMS. In multi-step business transactions, the safe approach remains a full rollback whenever the state is unclear.

### 5.3. Optimistic Locking: No Matching Row

```sql
UPDATE customers
SET email = ?, version = version + 1
WHERE id = ? AND version = ?;
```

If `executeUpdate()` returns `0`, the data may have been modified by someone else so `version` no longer matches. This is an **application-detected version conflict**, not necessarily a deadlock or serialization failure.

Depending on business logic, the application can return a conflict error to the user, reload the record, or merge changes. Never retry with the exact same stale `expectedVersion` because it will continue failing.

## 6. How Does the Isolation Level Affect Behavior?

JDBC uses `Connection.setTransactionIsolation(...)` to request an isolation level; support and specific implementation depend on the DBMS.

```java
import java.sql.Connection;
import java.sql.SQLException;

static void configureIsolation(Connection conn) throws SQLException {
    // Set before running the transaction's SQL statements.
    conn.setTransactionIsolation(
        Connection.TRANSACTION_SERIALIZABLE
    );
    conn.setAutoCommit(false);
}
```

Standard isolation levels are summarized below:

| JDBC Isolation Level | Practical meaning | Relation to concurrency errors |
| --- | --- | --- |
| `TRANSACTION_READ_UNCOMMITTED` | May allow reading uncommitted data depending on DBMS | Does not prevent deadlocks; actual support varies |
| `TRANSACTION_READ_COMMITTED` | Avoids dirty reads under standard model | Deadlocks can still occur; some multi-row invariants are unprotected |
| `TRANSACTION_REPEATABLE_READ` | Limits fluctuations on re-reads per DBMS definition/implementation | Not equivalent to serializability; anomalies may remain depending on engine |
| `TRANSACTION_SERIALIZABLE` | Requires results equivalent to serial execution | DBMS may lock, detect conflicts, and abort transactions with serialization failure |

Do not assume calling `setTransactionIsolation(SERIALIZABLE)` causes **all operations to execute sequentially in real time**. The DBMS can still run multiple transactions in parallel and abort one if the schedule fails serializability rules.

**Safe practices:**

- Set isolation **before starting** the transaction's SQL statements; changing isolation mid-transaction may be forbidden or driver/DBMS-dependent.
- Re-read with `getTransactionIsolation()` when verifying the state of a connection provided by a pool.
- Avoid keeping `SERIALIZABLE` for every operation if unnecessary, as it can increase locking/waiting or retry rates depending on DBMS and workload.
- Do not lower isolation merely to silence error messages; evaluate whether business rules remain protected.

## 7. Preventing Deadlocks with Consistent Lock Ordering

For two account rows, the application can proactively lock in **ascending ID order** before writing. The example below uses `SELECT ... FOR UPDATE`, supported by PostgreSQL and MySQL/InnoDB; locking syntax/methods in other DBMSs must be adjusted.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public final class AccountLocking {
    private AccountLocking() {}

    // Use only inside a transaction with manual commit enabled.
    public static void lockBothInIdOrder(
        Connection conn, long accountA, long accountB
    ) throws SQLException {
        if (conn.getAutoCommit()) {
            throw new SQLException(
                "Manual transaction required before locking multiple rows"
            );
        }
        if (accountA == accountB) {
            throw new IllegalArgumentException("Both accounts must be distinct");
        }

        long first = Math.min(accountA, accountB);
        long second = Math.max(accountA, accountB);

        String sql = "SELECT id FROM accounts WHERE id = ? FOR UPDATE";

        // Lock each row in the order determined by the application.
        for (long id : new long[] { first, second }) {
            try (PreparedStatement ps = conn.prepareStatement(sql)) {
                ps.setLong(1, id);
                try (ResultSet rs = ps.executeQuery()) {
                    if (!rs.next()) {
                        throw new SQLException("Account not found: " + id);
                    }
                }
            }
        }

        // Once both locks are held, the caller updates balances
        // on THIS SAME conn, then commits/rolls back the entire transaction.
    }
}
```

Compared to a multi-row query with `ORDER BY`, locking two rows **via two separate queries in a fixed order** makes lock acquisition intent explicit and avoids assuming the DBMS always acquires locks in result-set sort order.

The pattern should be invoked from the transaction-owning service, for example:

```java
conn.setAutoCommit(false);
try {
    AccountLocking.lockBothInIdOrder(conn, sourceId, targetId);
    debitAccount(conn, sourceId, amountCents);
    creditAccount(conn, targetId, amountCents);
    conn.commit();
} catch (SQLException | RuntimeException error) {
    try {
        conn.rollback();
    } catch (SQLException rollbackError) {
        error.addSuppressed(rollbackError);
    }
    throw error;
}
```

The caller snippet illustrates sequence and assumes `conn` is supplied by an outer layer responsible for restoring state and closing/returning the connection after the transaction ends. `debitAccount` and `creditAccount` are business JDBC operations that must share `conn` and check updated row counts. Production code must also validate amounts, overflow, balance constraints, and other business rules.

### Principles for Reducing Deadlocks

- **Standardize table and row access ordering** across business flows touching the same datasets.
- **Keep transactions short:** run only necessary SQL; do not wait on user interaction or slow HTTP calls while holding locks.
- **Index `WHERE`/JOIN conditions properly:** avoid scanning/locking overly broad ranges; actual locking depends on query plans.
- **Reduce contention:** avoid funneling every update onto a single hot summary counter row if another design works.
- **Consistent access:** use parameterized `PreparedStatement`, check updated row counts, and maintain clear transaction boundaries.
- **Still handle deadlocks:** optimizing lock order reduces probability, not the need for controlled retries.

## 8. Proper Retry: Re-Executing the Entire Transaction

After a deadlock or serialization failure, **work inside the aborted transaction must be re-executed from the beginning**: read fresh data, recompute decisions, and re-apply changes per business rules.

Incorrect example:

```java
// Wrong intent: after a serialization failure at write time,
// only re-running the final UPDATE on the old transaction.
updateFinalRow(conn);
```

Reasons:

1. The old transaction may already have been automatically rolled back by the DBMS or be in an errored state.
2. Earlier `SELECT` results may be stale; for example, the count of on-call doctors has changed.
3. A **new connection/transaction** must be used for the next attempt; never keep assumptions from an old snapshot and locks.
4. If external side effects occurred (sending email, payment), retrying can cause duplicate execution.
5. Errors during `commit()` from connection loss can leave outcomes **unknown**; do not retry blindly.

### Bounded Retry Wrapper for PostgreSQL

This snippet illustrates classifying **two PostgreSQL SQLStates**: `40P01` and `40001`. Use the same policy only after verifying the current DBMS/driver behavior. The `work` unit must contain **all business query and update work**, with no side effects outside the database.

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.SQLException;
import java.util.Objects;

public final class PgTransactionRetry {
    private static final int MAX_ATTEMPTS = 3;

    @FunctionalInterface
    public interface SqlWork<T> {
        T execute(Connection conn) throws SQLException;
    }

    private final DataSource dataSource;

    public PgTransactionRetry(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public <T> T execute(SqlWork<T> work) throws SQLException {
        for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
            if (attempt > 1) {
                // Simple backoff. Production code should add jitter.
                try {
                    Thread.sleep(50L * attempt);
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    throw new SQLException(
                        "Operation cancelled while waiting to retry",
                        interrupted
                    );
                }
            }

            // Obtain a fresh connection for EACH attempt.
            try (Connection conn = dataSource.getConnection()) {
                boolean originalAutoCommit = conn.getAutoCommit();
                conn.setAutoCommit(false);

                boolean transactionEnded = false;
                boolean rollbackSucceeded = false;
                Throwable failure = null;

                try {
                    T result = work.execute(conn);
                    conn.commit();
                    transactionEnded = true;
                    return result;
                } catch (SQLException | RuntimeException error) {
                    failure = error;
                    try {
                        conn.rollback();
                        transactionEnded = true;
                        rollbackSucceeded = true;
                    } catch (SQLException rollbackError) {
                        error.addSuppressed(rollbackError);
                    }

                    if (error instanceof SQLException sqlError
                            && rollbackSucceeded
                            && isPgRetryable(sqlError)
                            && attempt < MAX_ATTEMPTS) {
                        continue; // Only after successful rollback.
                    }
                    throw error;
                } finally {
                    // Do not switch to autoCommit=true if rollback failed:
                    // that risks committing a dangling transaction.
                    if (transactionEnded) {
                        try {
                            conn.setAutoCommit(originalAutoCommit);
                        } catch (SQLException restoreError) {
                            if (failure != null) {
                                failure.addSuppressed(restoreError);
                            } else {
                                // Transaction already committed successfully.
                                // Cleanup errors must not trigger a retry.
                                throw new SQLException(
                                    "Commit succeeded; error restoring connection",
                                    "HY000",
                                    restoreError
                                );
                            }
                        }
                    }
                }
            }
        }
        throw new IllegalStateException("Unreachable");
    }

    private static boolean isPgRetryable(SQLException error) {
        // PostgreSQL codes; do not use for every DBMS.
        String state = error.getSQLState();
        return "40P01".equals(state) || "40001".equals(state);
    }
}
```

**Read the code's limitations carefully:**

- The same **`work` is invoked from the start** on each attempt; inside it must re-read current state, re-check business rules, and update on the freshly obtained connection.
- Each attempt has its own transaction. When the driver reports `40P01` or `40001`, the code still requires `rollback()` to succeed before looping. If rollback fails, do not keep retrying automatically.
- If `commit()` returns a connection error (`SQLState` class `08` or unknown failure), the code **does not** retry; actual state must be reconciled.
- Errors restoring connection state **after a successful commit** are reported separately and not treated as deadlocks/serialization failures to avoid duplicating business execution.
- This example targets **PostgreSQL** and does not classify MySQL vendor code `1213`. The `50L * attempt` wait is kept simple for readability; under high load use exponential backoff with jitter, total timeout caps, and retry metrics.
- The `DataSource`/pool must be configured to evict broken connections and reset state properly. If `rollback()` fails, never force `autoCommit = true` before returning the connection.

Example usage:

```java
PgTransactionRetry executor = new PgTransactionRetry(dataSource);

executor.execute(conn -> {
    int active = countOnCallDoctors(conn, shiftId);
    if (active <= 1) {
        throw new IllegalStateException(
            "Shift must keep at least one doctor"
        );
    }
    setDoctorOffCall(conn, shiftId, doctorId);
    return null;
});
```

`countOnCallDoctors` and `setDoctorOffCall` represent two JDBC operations using `PreparedStatement` on the **same `conn`**. To handle the write skew scenario above, the transaction must run at an isolation level ensuring serializability; configure `TRANSACTION_SERIALIZABLE` on the connection **before starting each attempt's work**, while considering DBMS constraints and behavior.

### Criteria Required Before Retrying

| Question | If the answer is "no" |
| --- | --- |
| Is the error confirmed transient and retryable on this DBMS? | Return the error instead of retrying |
| Is it certain the old transaction did not commit? | Reconcile, use an idempotency key; do not blindly re-run |
| Has it rolled back or did the DBMS definitely abort the transaction? | Do not reuse old state |
| Can the **entire** decision be re-run on fresh data? | Redesign the transaction |
| Are all side effects protected against duplication? | Require outbox/idempotency or compensation |
| Are retry count, total time, and backoff bounded? | Avoid infinite retry loops and retry storms |

Errors such as unique constraint violations, syntax errors, invalid fields, or permission errors **do not fix themselves** on retry. With optimistic locking conflicts, business logic typically reloads data, prompts the user, or merges changes rather than re-submitting the stale record.

## 9. Diagnosing Deadlocks and Serialization Failures in Production

Error messages alone are insufficient to understand why load spiked or why two transactions contended. Combine information from both the application and the DBMS.

### Observing from the JDBC Application

Record:

- **Business unit name** (e.g. `transferFunds`, `reserveSeat`) and request/correlation ID.
- DBMS, `SQLState`, vendor code, `SQLException` subclass name, and the `getNextException()` chain.
- Attempt count, rolled-back transactions, transaction duration, wait time, and retry-exhaustion rate.
- Isolation level at transaction start, whether savepoints exist, and which workflow step failed.
- Metrics grouped by error kind: deadlock, serialization, lock timeout, and connection/unknown-commit errors.

Do **not** log verbatim SQL strings containing sensitive values or personal records. When tracing SQL, prefer named query identifiers and scrubbed parameters.

### Observing from PostgreSQL

Tools available with appropriate privileges:

```sql
-- Inspect sessions waiting on resources and blocking sessions.
SELECT pid,
       state,
       wait_event_type,
       wait_event,
       pg_blocking_pids(pid) AS blocking_pids
FROM pg_stat_activity
WHERE datname = current_database();
```

Indicators such as `wait_event_type = 'Lock'` show a session is waiting for a lock. **A single blocking relationship does not prove a deadlock**; you must identify a wait cycle or check deadlock reports in the server log. Depending on configuration, PostgreSQL logs deadlock details and involved transactions.

### Observing from MySQL/InnoDB

```sql
SHOW ENGINE INNODB STATUS;
```

The latest detected deadlock section usually helps identify the transactions, held/awaited locks, and chosen victim. In supported versions, `performance_schema.data_locks` and `performance_schema.data_lock_waits` help inspect live lock state. Privileges and data completeness depend on configuration.

### Root-Cause Chain Analysis

Suppose a funds-transfer endpoint deadlocks frequently:

1. Identify the two or more specific SQL statements from logs and transaction IDs.
2. Check the sets of rows/tables they access and the **order** of access.
3. Check whether indexes, foreign keys, and triggers expand lock scopes.
4. Check transaction hold times and whether external systems or unrelated work run while locks are held.
5. Also verify that rollback/retry preserves business invariants and creates no duplicate transactions.

For serialization failures, also analyze **all data read before making the decision**, read predicates, update conditions, and the business rule that isolation must protect. Look beyond `UPDATE`d rows; values read by `SELECT` can also create dependencies causing failures.

## 10. Common Implementation Mistakes

### 10.1. Retrying Only the Failed SQL Statement

If the entire transaction was aborted, prior queries and computations are no longer valid. You must **re-run the whole transaction** when policy permits.

### 10.2. Continuing to Use a Connection in a Failed Transaction

PostgreSQL may mark a transaction as *aborted* after `40P01` or `40001`; subsequent statements cannot execute normally. Roll back/close the old transaction and establish a clean new transaction.

### 10.3. Retrying Without Knowing Whether `commit()` Succeeded

If the connection drops right at commit, the DBMS may have committed while the response was lost. Unconditional retries can charge money or create orders twice. Require idempotency keys, unique constraints, and reconciliation workflows.

### 10.4. Treating Every `executeUpdate() == 0` as a Deadlock

Without an exception, there is no basis to label it a deadlock. Inspect `WHERE` predicates, version conflicts, or business rules.

### 10.5. Lowering Isolation to Reduce Errors Without Verifying Correctness

If the application must ensure each shift keeps an on-call doctor, lowering isolation from `SERIALIZABLE` may let both requests succeed while breaking the invariant. Fix design and constraints before tuning retry rates.

### 10.6. Holding Transactions While Waiting on HTTP, Users, or Slow Tasks

Long transactions extend lock/snapshot lifetimes and increase wait, deadlock, timeout, or serialization failure probabilities. Shrink the atomic portion of work.

### 10.7. Assuming One Standard Lock Order Eliminates All Deadlocks

Triggers, foreign keys, indexes, and other access paths can acquire additional unexpected locks. Log and monitor errors under real workloads even after ordering rows.

## 11. Case-Study Exercises

**Scenario A.** T1 locks row 1, T2 locks row 2, T1 waits for row 2, T2 waits for row 1. What kind of error is this and how do you mitigate it?

**Answer:** Deadlock due to a wait cycle. Standardize lock ordering across transactions (e.g., ascending ID), shorten lock hold times, and handle retries when the DBMS aborts a transaction.

**Scenario B.** Two `SERIALIZABLE` transactions both read the count of on-call doctors and update two different rows. One receives PostgreSQL `40001` on `commit()`. Is this definitely a deadlock?

**Answer:** No. `40001` is a serialization failure. It can arise from non-serializable read/write dependencies even with no lock wait cycle. Re-execute the entire transaction with fresh data if eligible for retry.

**Scenario C.** MySQL/InnoDB returns vendor code `1213`, SQLSTATE `40001`. Should reporting rely solely on `40001` to label it a "serialization error"?

**Answer:** No. On MySQL, `1213` is typically a deadlock. Combine vendor code with driver/DBMS documentation.

**Scenario D.** T2 waits for T1 holding a row too long and receives a lock wait timeout. No wait edge from T1 to T2 is observed. Does this prove a deadlock?

**Answer:** No. It may simply be a one-way lock wait timing out. Distinguish timeouts from deadlocks and check post-error transaction state per DBMS.

**Scenario E.** The first attempt of a SERIALIZABLE transaction aborts after reading data. On retry, should you reuse the earlier `COUNT(*)` value?

**Answer:** No. The new attempt must re-read data and recompute business conditions to decide whether writing is allowed.

**Scenario F.** A network error hits right at `commit()`, leaving the application unsure if the DBMS committed. Should it immediately retry the money transfer?

**Answer:** No. Reconcile state and use duplicate-prevention mechanisms like idempotency keys/unique transaction IDs. Blind retries risk transferring money twice.

**Scenario G.** You ordered locks, yet still observe deadlocks when a trigger updates another table. Does that contradict consistent lock ordering?

**Answer:** No. The principle must cover **every lock-acquisition path**, including indexes, triggers, foreign keys, and secondary operations; ordering just two main rows does not cover every lock in a transaction.

## Key Takeaways

- A **deadlock** is a cyclic lock wait among transactions; a **serialization failure** is an execution schedule that cannot be confirmed under serializability rules. The two errors **can be related but are not synonymous**.
- **Classify using DBMS + SQLState + vendor code**: PostgreSQL commonly uses `40P01` for deadlock and `40001` for serialization; MySQL/InnoDB commonly uses vendor code `1213` for deadlock.
- **A lock timeout does not by itself prove a deadlock**, and `executeUpdate() == 0` may simply be a business/optimistic locking conflict.
- **Reduce deadlocks** via fixed lock ordering, short transactions, proper indexes, and low contention; still prepare error-handling branches.
- **Retry properly** means rolling back/ending the old transaction, re-executing the **entire business logic with fresh data** in a new transaction, capping attempts, and using backoff.
- **Never retry blindly when commit outcome is unknown**; applications need idempotency and reconciliation to prevent duplicates. Isolation levels must protect the right invariants, not merely reduce reported error counts.
