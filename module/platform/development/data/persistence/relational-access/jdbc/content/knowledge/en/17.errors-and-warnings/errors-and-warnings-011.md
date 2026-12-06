# Designing Retry Policies Around Transaction State and Idempotency

## 1. Retrying an SQL Statement Can Create a New Business Bug

Java applications using **JDBC** frequently encounter transient errors when working with relational databases: connection drops, timeouts, deadlocks, conflicts under high isolation levels, or a restarting DBMS service. The natural reaction is "catch `SQLException` and re-run." However, **retrying at the wrong boundary** can cause a request to be processed twice.

Suppose an application transfers 100.00 from account A to B via three operations: debit, credit, and log history. Right after the DBMS receives `COMMIT`, the network drops before the application receives confirmation:

```text
Application                      DBMS
    |                                |
    |  UPDATE A, UPDATE B, INSERT    |
    | -----------------------------> |
    |  COMMIT                        |
    | -----------------------------> |
    |                 Commit succeeds
    |       X (connection lost)      |
    |  SQLException                  |
    |                                |
    |  Re-run whole flow without checking?
    |  => Risk of transferring another 100.00 a second time.
```

From the application's side, `commit()` throwing `SQLException` **is insufficient to prove** the transaction rolled back. Conversely, when the DBMS confirms rollback completed after a deadlock, the application may retry a **new transaction** if business rules allow.

**A safe retry policy must combine two independent questions:**

1. **What was the ending state of the previous transaction?** Definitely rolled back, definitely committed, or indeterminate?
2. **Is re-executing the same request safe?** Is there a unique request key and a mechanism to detect/deduplicate against already-committed results?

Do not rely solely on exception type or `SQLState` to answer both.

## 2. Distinguishing JDBC State, Errors, and Transaction Outcomes

`SQLState` is an **SQL error classification code**, whereas "transaction state" here means **the commit/rollback outcome of a business unit**. The two concepts are related but not identical.

| Observed State | What Is Known | Reasonable Action |
| --- | --- | --- |
| **Transaction not started** | No changes occurred within the operation scope | May attempt again if error is transient and retry budget remains |
| **Executing, not yet committed** | Some DML may have run, but is not yet confirmed | Attempt `rollback()` on the same `Connection` |
| **Rollback confirmed** | DBMS confirmed that transaction was undone | May retry the **entire** business operation from the start if cause is retryable |
| **Commit confirmed** | DBMS confirmed the transaction | Return success result; do not re-run steps with side effects |
| **Outcome indeterminate** | Error at commit time, lost session, or unconfirmed rollback | Reconcile durable data via idempotency key; if evidence is insufficient, keep "pending verification" status |

There is no universal JDBC method like `Connection.getTransactionOutcome()` returning all states above. The application must **track the current execution stage**, results of `commit/rollback` calls, and have a verification mechanism via committed data.

Example timeline:

```mermaid
flowchart TD
    A["Create request with stable request_id"] --> B["Open Connection, autoCommit=false"]
    B --> C["Execute all DML"]
    C --> D{"Error before calling COMMIT?"}
    D -- "Yes" --> E["Attempt ROLLBACK"]
    E --> F{"Rollback confirmed by DBMS?"}
    F -- "Yes" --> G["ROLLED_BACK: consider retry"]
    F -- "No" --> H["UNKNOWN: reconcile request_id"]
    D -- "No" --> I["Call COMMIT"]
    I --> J{"COMMIT returned success?"}
    J -- "Yes" --> K["COMMITTED: finish"]
    J -- "No" --> H
    H --> L{"Found record with same request_id?"}
    L -- "Yes, payload matches" --> K
    L -- "No / cannot query" --> M["Pending verification, do not retry blindly"]
```

**Important:** a `rollback()` returning success *after* a `commit()` call failed still does not prove the earlier commit did not occur. Keep status **UNKNOWN** if you already entered the commit phase without receiving a success confirmation.

## 3. Reading `SQLException` to Learn the Cause, Not Guess the Outcome

JDBC exposes information via `SQLException.getSQLState()`, `getErrorCode()`, `getMessage()`, `getNextException()`, and the cause chain `getCause()`.

```java
import java.sql.SQLException;
import java.util.HashSet;
import java.util.Set;

public final class SqlErrorReporter {
    private SqlErrorReporter() {}

    public static void report(SQLException failure) {
        Set<SQLException> visited = new HashSet<>();
        SQLException current = failure;

        while (current != null && visited.add(current)) {
            System.err.printf(
                    "SQLState=%s, vendorCode=%d, type=%s%n",
                    current.getSQLState(),
                    current.getErrorCode(),
                    current.getClass().getSimpleName());
            current = current.getNextException();
        }
    }
}
```

The example intentionally **avoids printing full SQL or user parameters**. In production applications, logs should include request ID, error codes, and transaction stage, while controlling personal data, secrets, and account numbers when logging.

Some common SQL-convention `SQLState` groups:

| Group / Code | Example Meaning | How to Retry? |
| --- | --- | --- |
| **`08`** | Connection error | May be transient, yet **commit outcome may be indeterminate** |
| **`40`** | Transaction rollback | May retry entire transaction when DBMS actually rolled back and error is transient |
| **`40001`** | Serialization failure; depending on DBMS may apply to deadlock | Usually requires starting a new transaction; bound attempt count |
| **`23`** | Data constraint error, e.g., unique/foreign key | Usually input error or business conflict; duplicate idempotency key requires **reconciliation** |
| **`22`** | Data value/type error | Fix data or conversion rules, do not retry as-is |
| **`42`** | SQL syntax error or invalid DB object | Fix SQL/schema/permissions appropriately, do not retry immediately |
| **`HYT00` / `HYT01`** | Timeout per some drivers/ODBC standard | Analyze stage and DBMS; do not assume transaction rolled back |

Common vendor-specific example codes (verify version, driver, and DBMS documentation):

- **PostgreSQL:** `40001` (serialization failure), `40P01` (deadlock), `55P03` (lock not available or lock timeout); `23505` is unique key violation, not an error worth blindly retrying in general.
- **MySQL InnoDB:** deadlock typically has vendor error code `1213`, lock wait timeout typically `1205`. Depending on configuration and error path, lock wait timeout may abort only the **statement** rather than the entire transaction: roll back explicitly before retrying.
- **SQL Server:** deadlock victim errors typically have error number `1205` (different meaning from MySQL's `1205`); the driver may return specific `SQLState`s. Therefore, do not classify solely by error number without DBMS identification.
- **Oracle Database:** `ORA-00060` (deadlock), `ORA-08177` (cannot serialize access for this transaction), `ORA-00054` (resource busy with NOWAIT or timeout). Analyze impact on the transaction and roll back appropriately.

Not all drivers return meaningful `SQLState`s, and vendor codes can vary by situation. An `SQLTimeoutException` also does not guarantee the server has not executed the statement. **Being classified as retryable does not equate to confirmation that retrying is safe.**

### Distinguishing Errors, Warnings, and Batch Results

`SQLWarning` is usually a warning that does not fail the statement. Check via `Statement.getWarnings()` or `Connection.getWarnings()` in the appropriate scope; treat a warning as a mandatory rollback error only when business or data rules genuinely require it.

With JDBC batching, `BatchUpdateException.getUpdateCounts()` can indicate which statements executed or failed before the error. However, **counts do not prove changes committed**. When a batch is inside a transaction, roll back the whole unit if an error prevents completing the business operation; do not retry only "uncounted" statements without clear transaction boundaries and idempotency.

## 4. Decision Policy: When to Retry, When to Stop?

A useful retry policy includes these conditions:

1. **The cause is likely transient**, such as a deadlock or serialization conflict; invalid SQL or invalid data usually needs fixing.
2. **The previous attempt ended safely** (confirmed rollback), or there is a result reconciliation mechanism for UNKNOWN states.
3. **The entire business unit is retried from the start**, using a new `Connection` and transaction; do not re-run a single `UPDATE` inside a failed transaction.
4. **The same request uses the same idempotency key**, never generating a new key per retry.
5. **There is a retry budget and backoff**, avoiding infinite loops, extra DBMS load, or hanging user requests too long.

| Situation | Auto-Retry? | Reason |
| --- | --- | --- |
| Deadlock/serialization error and `rollback()` confirmed success | **Conditional** | Old transaction is undone; can re-run whole flow on new connection |
| Connection error **before any DML ran** | **Conditional** | No DB side effects created yet by the request, if confirmed before start |
| `INSERT` fails because business key already exists | **Do not immediately re-run** | Look up idempotency key, compare payload, return existing result or report conflict |
| Data violates CHECK, foreign key, wrong type/SQL syntax | **No** | Repeating identical data/statement is unlikely to resolve error |
| Connection lost during or after `commit()` | **Do not retry blindly** | Commit may already be recorded; reconcile first |
| Rollback failed or transaction state unclear | **Do not retry blindly** | No proof of previous attempt's outcome |
| Lock wait timeout | **Conditional** | Roll back transaction as needed, retry within time limits and priority policy |
| External payment API outside DB was called | **Do not decide using JDBC transaction alone** | Must have idempotency or reconciliation flow on the external system |

This principle can be summarized as a logical condition:

```text
retry =
    recoverable error
    AND attempts remain within budget
    AND (
        prior transaction confirmed not committed
        OR request has idempotency mechanism and reconciliation flow
    )
```

For transactions in UNKNOWN state, the second branch **does not allow unconditional looping**: you must use an idempotency key and reconciliation flow designed to prevent side effects from being applied twice.

## 5. Business-Level Idempotency

An operation is **idempotent** if executing it multiple times with the same request yields a business outcome equivalent to executing it once. For example:

- `UPDATE users SET preferred_language = 'vi' WHERE user_id = ?` is generally idempotent for **that column value** if there are no other side effects.
- `UPDATE wallets SET balance = balance - 100 WHERE wallet_id = ?` is **not** idempotent: running twice deducts 200.
- `INSERT` with a unique `request_id` helps identify an already-processed request, but must be recorded **in the same transaction** as the business changes.

The idempotency key should be **generated at the request-ingestion boundary**, passed across every attempt, and remain stable across retries. Do not generate a new `UUID.randomUUID()` inside each retry attempt, as the DBMS will treat it as an entirely different request.

**Do not equate "duplicate key" with "same business operation."** The system must store enough data to compare: operation type, source/target accounts, amount, currency, or related object identifiers. If the key matches but the payload differs, return a conflict error to avoid attributing one request's outcome to another.

Multiple requests can arrive concurrently with the same idempotency key. Therefore, "`SELECT` sees absent then `INSERT`" is **not enough** to protect against race conditions; you must have a **uniqueness constraint in the DBMS**. Concurrent transactions sharing a key will be serialized/rejected by the uniqueness mechanism, instead of both creating records successfully.

## 6. Table Design to Support Post-Failure Reconciliation

The following **PostgreSQL** example illustrates an internal transfer request. Balances must be updated and the request marker recorded in **the same transaction**:

```sql
CREATE TABLE accounts (
    account_id BIGINT PRIMARY KEY,
    balance DECIMAL(18, 2) NOT NULL,
    CONSTRAINT ck_accounts_balance CHECK (balance >= 0)
);

CREATE TABLE applied_transfers (
    request_id VARCHAR(64) PRIMARY KEY,
    source_id BIGINT NOT NULL REFERENCES accounts(account_id),
    target_id BIGINT NOT NULL REFERENCES accounts(account_id),
    amount DECIMAL(18, 2) NOT NULL,
    CONSTRAINT ck_transfer_amount CHECK (amount > 0),
    CONSTRAINT ck_distinct_accounts CHECK (source_id <> target_id)
);

INSERT INTO accounts (account_id, balance)
VALUES (1, 150.00), (2, 30.00);
```

Rules when requesting to transfer `25.00` from account `1` to `2` with key `TX-2026-001`:

1. Inside the transaction, **insert `request_id` first**. If the key already exists, roll back the current attempt and read the committed record.
2. Deduct `25.00` from the source account using `UPDATE ... WHERE balance >= ?`. Check `executeUpdate() == 1`.
3. Add `25.00` to the target account. Check `executeUpdate() == 1`.
4. Call `commit()` only when all three steps succeed.

Once committed successfully, `applied_transfers` serves as **durable proof** that the writes in this transaction committed together. Querying by `request_id` against the **primary database** after the old connection fails determines whether the request was applied.

If inserting the key succeeds but deducting money fails, **the key must roll back as well**. Never persist a separate "processed" marker and commit before transferring money; that marker would trick later attempts into thinking the operation completed. If tracking a `PENDING` state outside the transaction scope is needed, that is a **different workflow design** requiring dedicated state transitions and recovery rules.

## 7. JDBC Implementation for a Single Transaction Attempt

The following Java 17+ example handles **one attempt only**. It uses `DataSource`, `PreparedStatement`, and a single `Connection` shared across all three DML statements. Deciding whether to retry is left to the orchestrator in section 8.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class TransferTransaction {
    private final DataSource dataSource;

    public TransferTransaction(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void applyOnce(
            String requestId, long sourceId, long targetId,
            BigDecimal rawAmount) throws SQLException {

        if (requestId == null || requestId.isBlank()
                || requestId.length() > 64 || sourceId == targetId
                || rawAmount == null || rawAmount.signum() <= 0) {
            throw new IllegalArgumentException("Invalid transfer request");
        }
        BigDecimal amount = rawAmount.setScale(
                2, RoundingMode.UNNECESSARY);

        try (Connection connection = dataSource.getConnection()) {
            boolean originalAutoCommit = connection.getAutoCommit();
            if (!originalAutoCommit) {
                throw new SQLException(
                        "Example requires a Connection without an active transaction");
            }
            connection.setAutoCommit(false);

            boolean finished = false;
            Throwable originalFailure = null;
            try {
                insertRequest(
                        connection, requestId, sourceId, targetId, amount);

                if (debit(connection, sourceId, amount) != 1) {
                    throw new IllegalStateException(
                            "Source account missing or insufficient balance");
                }

                if (credit(connection, targetId, amount) != 1) {
                    throw new IllegalStateException(
                            "Target account missing");
                }

                connection.commit();
                finished = true;
            } catch (SQLException | RuntimeException failure) {
                originalFailure = failure;
                try {
                    connection.rollback();
                    finished = true;
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            } finally {
                // Restore autoCommit only after the transaction has ended.
                if (finished) {
                    try {
                        connection.setAutoCommit(originalAutoCommit);
                    } catch (SQLException resetFailure) {
                        if (originalFailure != null) {
                            originalFailure.addSuppressed(resetFailure);
                        } else {
                            throw resetFailure;
                        }
                    }
                }
            }
        }
    }

    private static void insertRequest(
            Connection c, String key, long source, long target,
            BigDecimal amount) throws SQLException {
        String sql = """
                INSERT INTO applied_transfers
                    (request_id, source_id, target_id, amount)
                VALUES (?, ?, ?, ?)
                """;

        try (PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setString(1, key);
            ps.setLong(2, source);
            ps.setLong(3, target);
            ps.setBigDecimal(4, amount);
            if (ps.executeUpdate() != 1) {
                throw new SQLException("Failed to record request_id");
            }
        }
    }

    private static int debit(
            Connection c, long account, BigDecimal amount)
            throws SQLException {
        String sql = """
                UPDATE accounts
                SET balance = balance - ?
                WHERE account_id = ? AND balance >= ?
                """;

        try (PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setBigDecimal(1, amount);
            ps.setLong(2, account);
            ps.setBigDecimal(3, amount);
            return ps.executeUpdate();
        }
    }

    private static int credit(
            Connection c, long account, BigDecimal amount)
            throws SQLException {
        String sql = """
                UPDATE accounts
                SET balance = balance + ?
                WHERE account_id = ?
                """;

        try (PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setBigDecimal(1, amount);
            ps.setLong(2, account);
            return ps.executeUpdate();
        }
    }
}
```

Usage for a single transaction (assuming `dataSource` is already configured):

```java
TransferTransaction transaction = new TransferTransaction(dataSource);

transaction.applyOnce(
        "TX-2026-001", 1L, 2L, new BigDecimal("25.00"));
```

If commit succeeds, balances become `125.00` and `55.00` respectively, and `applied_transfers` has one row with `request_id = 'TX-2026-001'`.

**Boundary of this example:** `applyOnce()` demonstrates atomic transaction execution and recording an idempotency key; **it is not yet a complete retry policy**. It can throw exceptions at `commit()`, during connection close, or when restoring `autoCommit`, so merely seeing an exception from calling `applyOnce()` **does not prove** the transaction rolled back. Even if `rollback()` is called after a commit error and returns success, the earlier commit may already have completed.

In production systems, the orchestration layer needs a result or exception **carrying transaction phase information** (before commit, rollback confirmed, commit invoked/pending, after commit) instead of guessing state from `SQLException` externally. With connection pools or transaction managers, follow their contracts on connection recovery/closing; never reuse a `Connection` with unknown state for the next attempt.

## 8. Orchestrating Retries and Reconciling by Idempotency Key

An orchestrator design can define three explicit outcome types:

```java
public enum TransactionOutcome {
    COMMIT_CONFIRMED,
    ROLLBACK_CONFIRMED,
    UNKNOWN
}
```

`ROLLBACK_CONFIRMED` is assigned only when **there is sufficient evidence** the previous transaction did not commit and rollback was confirmed by the DBMS; do not base it merely on `SQLState`. `UNKNOWN` is used especially when an error occurs after invoking `commit()` or when outcome information is lost.

Orchestrator pseudocode:

```text
submit(command, idempotencyKey):
    validate(command, idempotencyKey)
    deadline = now + retryBudget
    attempt = 0

    loop:
        // Always read from primary with appropriate consistency level.
        existing = lookupCommitted(idempotencyKey)
        if existing exists:
            if existing.payload differs from command:
                return CONFLICT_SAME_KEY_DIFFERENT_PAYLOAD
            return ALREADY_APPLIED

        attempt++
        result = executeWholeTransactionWithOutcome(command, idempotencyKey)

        if result is COMMIT_CONFIRMED:
            return APPLIED

        if result is UNKNOWN:
            // Do not treat "not found yet" as "not committed."
            existing = reconcileCommitted(idempotencyKey)
            if existing exists and payload matches:
                return ALREADY_APPLIED
            return PENDING_RECONCILIATION

        // Reaches here only when the old transaction is ROLLBACK_CONFIRMED.
        if result was duplicate-idempotency-key:
            existing = lookupCommitted(idempotencyKey)
            if existing exists:
                return ALREADY_APPLIED if payload matches else CONFLICT
            return RETRY_OR_RECONCILE_WITH_CAUTION

        if not isTransient(result.error):
            return FAILED_NON_RETRYABLE

        if attempt >= maxAttempts or deadlineReached:
            return RETRY_BUDGET_EXHAUSTED

        backoffWithJitter(attempt)
        // Repeat from the beginning, on a new transaction and Connection.
```

This is a **business algorithm**, not directly runnable Java code. `executeWholeTransactionWithOutcome` must classify the transaction ending phase, close/evict broken connections, and preserve the original error. A real API should return meaningful status codes to callers; `PENDING_RECONCILIATION` prevents returning "definitely failed" when the outcome remains uncertain.

**Why is "key not found" not enough to prove failure?** The first transaction may still be committing, a read replica may lag, the read session may see an old snapshot, or the data store may be temporarily unreachable. Read from the primary, use a fresh transaction/snapshot when needed, and draw conclusions only per consistency guarantees the system actually provides.

With the same request ID, a DBMS unique constraint prevents **two transactions from committing the same key record**; it protects business logic only if recording the key and all business effects live in **the same transaction**. If a request spans multiple databases or external systems, separate coordination mechanisms are needed.

### Retrying After Unique Key Duplicate

When `INSERT applied_transfers` returns a duplicate `request_id` error, do not immediately interpret it as "success." On PostgreSQL, a transaction containing an SQL error normally enters an *aborted* state and needs `rollback` before executing further queries.

Safe procedure:

1. End the duplicate-key attempt with rollback (or discard broken connection).
2. Open a new transaction or connection, and read the committed record by `request_id`.
3. Compare `source_id`, `target_id`, and `amount` against the original request.
4. **Match:** return already-applied result. **Mismatch:** report key conflict. **Unable to query:** preserve error/pending reconciliation per policy; do not rush to generate a new key.

Example reconciliation query:

```sql
SELECT source_id, target_id, amount
FROM applied_transfers
WHERE request_id = ?;
```

Map the amount via `ResultSet.getBigDecimal("amount")` and compare numeric values with `compareTo` when appropriate; `BigDecimal.equals` also checks `scale`. For operations involving currency, action type, pricing formula version, or fees, store and verify those attributes in the request fingerprint.

## 9. Retry Bounds and Backoff

Retries are a source of traffic. If thousands of requests retry simultaneously right after a deadlock or connection glitch, the system can enter a *retry storm*.

An example policy could be:

| Parameter | Illustrative Value | Meaning |
| --- | --- | --- |
| `maxAttempts` | 3 attempts, including the first | Prevents infinite retries |
| `initialBackoff` | 50 ms | Spacing right after a transient error |
| `maxBackoff` | 500 ms | Caps wait time from growing too large |
| `jitter` | Random within wait interval | Prevents clients from retrying in lockstep |
| `deadline` | Depends on request processing time limit | Prevents one request from holding resources too long |

These numbers are **examples only**, not JDBC defaults. Choose them based on real latency, connection count, DBMS timeouts, API SLAs, and the severity of side effects.

A common exponential delay formula:

```text
cap = min(maxBackoff, initialBackoff * 2^(attempt - 1))
sleep = random(0, cap)
```

Here `attempt` is the **retry count** starting at 1, excluding the initial run. If the HTTP request was canceled or insufficient time remains before the deadline, stop and return an appropriate status; the system should not default to continuing background retries unless a job/queue mechanism was designed for it.

**Never use backoff as a substitute for state verification.** Waiting 500 ms does not turn an UNKNOWN commit into ROLLED_BACK. Reconcile before deciding next steps.

## 10. Special Cases Requiring Attention

### 10.1. Deadlock, Serialization Failure, and Lock Timeout

When the DBMS reports deadlock/serialization conflict, check DBMS guarantees about transaction abortion. Once rollback is confirmed or the transaction is known aborted, start a **new transaction** and re-run all steps; avoid re-running only the final `INSERT`.

A lock timeout does not always abort the whole transaction (for example, MySQL configuration may abort only a single statement). In plain JDBC, the clear choice is usually **rolling back the entire business unit** before considering a retry. If rollback fails, transition to unknown state.

### 10.2. Errors in `executeBatch()`

For multi-statement batches, `BatchUpdateException` may hold update counts `SUCCESS_NO_INFO` or `EXECUTE_FAILED`, depending on driver and continue-on-error mode. Do not build a "retry only failed statements" policy for operations requiring atomicity unless you know exactly how far the transaction committed.

Prefer running batches inside manual transactions, rolling back the whole batch on mandatory failure, and then **retrying the entire business unit** if safe. For very large batches, consider splitting into independent business units with separate idempotency keys and durable progress tracking.

### 10.3. Connection Error at Commit Time

After `commit()` throws an error:

- Log request ID, timestamp, and `COMMIT_INVOKED` stage to aid lookup.
- Do not tell the user the transaction "rolled back" without proof.
- Query the committed idempotency record on the primary; if indeterminate, retain pending/reconciliation status.
- If `close()` or connection property restoration fails **after `commit()` already returned success**, the business operation may still have succeeded; avoid turning the result into "needs re-run."

### 10.4. JDBC Transactions Do Not Cover External Side Effects

If an internal transfer finishes and must then call a notification API or external payment service outside the DB, a transaction on `Connection` cannot roll back emails or HTTP requests.

One coordination pattern is the **transactional outbox**: write a "transfer completed" event into an `outbox` table in the same transaction as balances and `applied_transfers`. A post-commit worker sends notifications and marks progress. To prevent duplicate sends, receivers need idempotency keys or deduplication; outbox generally provides **at-least-once delivery**, not automatic exactly-once for external effects.

## 11. Testing the Policy Rather Than Only a Single Statement

Integration tests must evaluate **committed data, side-effect execution counts, and returned status**. You can use a real DBMS in a test environment, two independent connections, and controlled fault injection.

| Test Case | Condition | Expected Result |
| --- | --- | --- |
| First-time success | Transfer `25.00`, new key | Both balances updated, exactly one key record |
| Resend same key / same payload | First already committed | No additional deduction; returns `ALREADY_APPLIED` or prior outcome |
| Resend same key / different payload | Change amount or account | Reports conflict, no new updates occur |
| Error before commit, rollback succeeds | Simulate failure in credit step | Both key insert and debit are rolled back |
| Retryable deadlock | Two transactions contend for locks | Retries entire flow after rollback, within budget |
| Syntax error or non-key constraint | Bad input/SQL | Does not wastefully retry repeatedly |
| Connection lost right at commit | No commit confirmation | Reconciles key; does not apply side effects twice |
| Primary unreachable for reconciliation | Commit UNKNOWN | Returns indeterminate status for follow-up handling |
| Key written first but subsequent UPDATE fails | Same transaction | Leaves no fake key claiming success |
| Two concurrent requests with same key | Two connections run in parallel | At most one operation commits; the other reconciles |
| Batch with one failed statement | Batch in transaction | Saves no partial results if atomicity is required |

When testing concurrency, use `CountDownLatch`/barriers to coordinate when each transaction acquires locks or enters commit; avoid relying solely on `Thread.sleep` to guess ordering. Verify data from **a separate connection** after the transaction ends, not solely from the value returned by the service.

Key assertions include:

1. **Data conservation:** post-transfer amounts follow rules (e.g., sum of both balances unchanged if no fees).
2. **Uniqueness:** each `request_id` has at most one row in `applied_transfers`.
3. **No duplicate side effects:** replaying the same request multiple times causes no further balance changes.
4. **Explicit unknown handling:** application never converts UNKNOWN to FAILED and issues a new request ID automatically.
5. **Retry budget:** never exceeds attempt limits or deadlines even when DBMS continuously throws transient errors.

## 12. Checklist for JDBC Applications

Before deploying a retry policy for CRUD, transactions, or batching, verify:

1. **Business boundary:** exactly which `INSERT`/`UPDATE`/`DELETE` statements must succeed together.
2. **Transaction ownership:** one `Connection` for the entire unit, `autoCommit=false`, proper `commit/rollback` and resource closing.
3. **Contextual error classification:** `SQLState`, vendor error code, transaction stage, rollback outcome, commit outcome.
4. **Policy on UNKNOWN:** reconciliation query by idempotency key against primary, never guessing from timeouts.
5. **Durable idempotency key:** unique key stored in the same transaction, with payload compared before accepting an existing result.
6. **Proper retry scope:** new transaction from the start, new connection when needed; never reuse a failed transaction or retry an isolated step lacking context.
7. **Backoff and bounds:** attempt limit, jitter, deadline, and appropriate resource limits.
8. **External side effects:** dedicated idempotency/reconciliation mechanisms, using outbox where appropriate.
9. **Real failure testing:** deadlocks, lock timeouts, connection drops around commit, duplicate requests, and batch errors.

**Remember:** In JDBC, asking "is this error retryable?" is only the first step. A safe policy must know **the outcome of the prior transaction** and **be able to prove side effects were not applied twice**. When rollback is confirmed, consider retrying the entire business unit; when commit succeeded, finish; when the outcome is indeterminate, reconcile using the **idempotency key** and committed data before deciding.
