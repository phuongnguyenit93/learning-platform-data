# Determining connection and transaction state after a timeout

## 1. A timeout does not mean the SQL failed and rolled back

In a Java application using **JDBC**, timeouts are often treated as a simple error: the statement ran too long, the driver threw `SQLException`, the application closes the connection and retries. However, for operations that write data, this assumption can cause **duplicate processing** or leave a transaction in an unusable state.

Consider transferring 25.00 between two accounts:

```text
Application                         DBMS
    |                                 |
    | UPDATE source account           |
    | UPDATE destination account      |
    | INSERT request ID               |
    | COMMIT                          |
    | ------------------------------> |
    |                    Commit may have succeeded
    |       X response lost           |
    | SQLException / socket timeout   |
    |                                 |
    | Retry immediately? May transfer another 25.00.
```

A timeout in `executeUpdate()` **differs** from a timeout in `commit()`, and a timeout waiting for `DataSource.getConnection()` is even more different. Sometimes only the statement was canceled; sometimes the transaction must roll back; sometimes the connection is broken; and sometimes **it is unknown whether the transaction committed**.

To react properly, determine **three distinct state axes**:

1. **Operation state:** did the SQL/cancellation complete, get rejected, or remain unconfirmed?
2. **Transaction state:** not started, open, rollback confirmed, commit confirmed, or outcome unknown?
3. **Connection state:** is the handle open, can the DBMS session still communicate or is it broken/severed, and is it safe to reuse?

**A statement throwing `SQLTimeoutException` does not answer all three questions.** This is the foundation for designing safe timeout, cancellation, and retry policies.

## 2. Timeout layers along the JDBC path

Time limits can be enforced by the application, pool, driver, DBMS, or network. Though all called "timeout", they stop different stages:

| Layer | Common API/config | Affected target | Does it prove transaction rollback? |
| --- | --- | --- | --- |
| **Pool borrow** | HikariCP `connectionTimeout` | Waiting on `DataSource.getConnection()` | **No**; the failed borrow itself has not run SQL for this attempt |
| **JDBC statement** | `Statement.setQueryTimeout(seconds)` | Statement execution time per driver | **No**; JDBC asks the driver to try canceling, but transaction handling depends on DBMS |
| **Active cancellation** | `Statement.cancel()` | Asks driver to cancel running statement | **No**; this is a request, not rollback confirmation |
| **JDBC network** | `Connection.setNetworkTimeout(executor, millis)` | Waiting for network responses per driver support | **No**; when exceeded, the connection may become unusable |
| **Socket/driver** | Properties like `socketTimeout`, `readTimeout` (driver-specific names) | Waiting on socket read/write or response | **No**; DBMS-side operation state may remain unknown |
| **DBMS statement** | PostgreSQL `statement_timeout`; equivalents in other DBMSs | Commands running on server | **Does not guarantee** the whole transaction rolls back on every system |
| **DBMS lock wait** | `lock_timeout`, `innodb_lock_wait_timeout`, etc. | Lock wait time | **Does not guarantee** the whole transaction is aborted |
| **Transaction/session timeout** | Transaction limits, idle-in-transaction limits | Session or entire transaction | Must verify specific DBMS rules |
| **Application deadline** | HTTP request timeout, `Future`, cancellation token | Request service duration | **No**; expiring the app deadline does not automatically end DB transactions |

Two easily confused time units:

```java
statement.setQueryTimeout(3); // 3 SECONDS: per JDBC.

// In supporting drivers, Connection.setNetworkTimeout takes MILLISECONDS:
// connection.setNetworkTimeout(executor, 2_000);
```

`setQueryTimeout` is not a standard SQL command setting a DBMS timeout; drivers may use a cancel protocol, DBMS-specific timeouts, or another mechanism. `setNetworkTimeout` also does not replace business deadlines and does not guarantee covering every operation across all drivers.

**Note:** PostgreSQL or MySQL examples below are DBMS-specific. Do not copy `SET` statements verbatim to another database system.

## 3. Determining transaction outcome instead of guessing from exceptions

A useful outcome model for the application:

| Business outcome of attempt | Meaning | Can it be retried? |
| --- | --- | --- |
| **`NOT_STARTED`** | No changes from this attempt were sent to the DBMS | Can retry if cause is transient |
| **`ROLLBACK_CONFIRMED`** | Transaction containing operations was confirmed rolled back by DBMS; commit not called | Conditionally: retry the **entire** new transaction |
| **`COMMIT_CONFIRMED`** | `commit()` returned successfully | Do not reapply changes, even if subsequent cleanup fails |
| **`UNKNOWN`** | Work started but neither rollback nor `commit()` outcome could be verified | Do not retry blindly; reconcile durable data |

These are **application-defined** labels, not constants in JDBC. Among them, `UNKNOWN` is the most critical state to preserve, especially when a timeout occurs near `commit()`.

```mermaid
flowchart TD
    A["Start processing attempt"] --> B{"Opened transaction and wrote data?"}
    B -- "No" --> C["NOT_STARTED"]
    B -- "Yes" --> D{"Called commit()?"}
    D -- "No" --> E["Error or timeout"]
    E --> F{"Did rollback() confirm success?"}
    F -- "Yes" --> G["ROLLBACK_CONFIRMED"]
    F -- "No" --> H["UNKNOWN"]
    D -- "Called" --> I{"Did commit() return success?"}
    I -- "Yes" --> J["COMMIT_CONFIRMED"]
    I -- "No" --> H
    H --> K["Reconcile idempotency key on primary DB"]
```

**Important:** calling `rollback()` **after `commit()` has reported an error** does not produce solid proof that the DBMS did not execute the commit. Once you have entered the commit phase without receiving confirmation, the outcome must stay `UNKNOWN` until properly reconciled.

Conversely, if an error occurs before calling `commit()`, the application rolls back on **that transaction's own connection**, and receives success confirmation, there is basis to conclude the changes within the transaction were undone—provided there were no side effects outside the transaction.

## 4. Connection state differs from transaction state

After a timeout, developers often try:

```java
boolean closed = connection.isClosed();
boolean valid = connection.isValid(2);
boolean autoCommit = connection.getAutoCommit();
```

These methods answer **different questions**:

| Check | Tells you | **Does NOT tell you** |
| --- | --- | --- |
| `isClosed()` | Whether the JDBC `Connection` handle was marked closed on the driver/handle side | Whether the DBMS is still running a statement or the transaction committed |
| `isValid(timeoutSeconds)` | Driver determined the connection is usable per its validation check | Whether the previous transaction rolled back/committed, or business state is safe to retry |
| `getAutoCommit()` | Current auto-commit mode setting (if readable) | Whether a transaction ended or the last statement committed |
| `getTransactionIsolation()` | Configured isolation level | Whether an incomplete transaction exists |
| `getWarnings()` | `SQLWarning` chain reported by driver | Whether a timeout undid data or DBMS is still processing |

For example, `isClosed() == false` **does not prove** the socket is still healthy. `isValid(2) == true` may only verify that a fresh validation probe ran successfully; it cannot reconstruct the outcome of an earlier `commit()`.

If the driver or DBMS put the transaction in a **failed/aborted** state, the connection may still be open and able to communicate yet **cannot execute further business SQL in that transaction** until rolled back. PostgreSQL is a classic example: after an SQL error in a transaction, subsequent statements are rejected with `25P02` until `ROLLBACK`.

**Do not run a liveness check in the middle of an uncertain transaction and then keep using it for more writes**, as if `isValid` cleaned up state. The proper order is to resolve/recover the transaction boundary first, then decide whether to keep the connection.

## 5. Distinguishing SQL statement state before and after timeout

When an `UPDATE` times out, ask:

1. Did the timeout occur **before the driver sent the command**, while waiting on the server, or after the server finished processing yet before the response reached Java?
2. Did the server cancel **the statement** or is it still processing?
3. Are other statements in the **same transaction** still intact?
4. Is `autoCommit` enabled? If enabled, a DML statement can commit on its own as soon as the DBMS completes it, even if Java never receives the response.

Two cases worth distinguishing:

**Manual transaction (`autoCommit=false`):**

```text
BEGIN
UPDATE account_a -- succeeded
UPDATE account_b -- timed out

If COMMIT has NOT been called:
  try rollback on the same Connection.
  - rollback confirmed: entire transaction undone.
  - rollback failed/connection lost: state uncertain,
    connection may be unsafe to reuse.
```

**Auto-commit (`autoCommit=true`):**

```text
UPDATE wallets SET balance = balance - 25 WHERE account_id = 1;
-- Driver timed out while waiting for response.

Cannot assume the UPDATE was not executed or committed by DBMS.
A subsequent rollback() is not a way to undo a completed
auto-commit statement.
```

If an operation has critical side effects, use explicit transaction boundaries, idempotency keys, and reconciliation mechanisms. Configuring a timeout **does not make an `UPDATE` automatically safe to retry**.

## 6. `setQueryTimeout()` and `SQLTimeoutException`

`Statement.setQueryTimeout(int seconds)` sets a time threshold for statement execution per the JDBC driver. If the driver determines the threshold was exceeded, it may throw `SQLTimeoutException` — a subclass of `SQLException`.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.SQLTimeoutException;
import javax.sql.DataSource;

public final class SlowQueryReader {
    private final DataSource dataSource;

    public SlowQueryReader(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void showCustomer(long customerId) throws SQLException {
        String sql = """
                SELECT customer_id, full_name
                FROM customers
                WHERE customer_id = ?
                """;

        try (Connection c = dataSource.getConnection();
             PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setLong(1, customerId);
            ps.setQueryTimeout(3); // Seconds.

            try (ResultSet rs = ps.executeQuery()) {
                if (rs.next()) {
                    System.out.println(rs.getString("full_name"));
                }
            }
        } catch (SQLTimeoutException timedOut) {
            // Sample is a pure read SELECT; do not automatically assume
            // another write transaction rolled back.
            System.err.println(
                    "Query timed out: " + timedOut.getSQLState());
            throw timedOut;
        }
    }
}
```

This snippet requires Java 17+ (SQL text blocks) and assumes `customers(customer_id, full_name)` exists. `setQueryTimeout(0)` usually means **unlimited timeout for this API**, not that the entire network/DBMS stack cannot time out.

Key points:

- JDBC timeouts are a **request/monitoring mechanism enforced by the driver**, not a clock guaranteeing statement termination at a fixed millisecond.
- Once timeout is detected, the driver must attempt to cancel the statement as it is able; when the server receives and finishes canceling does not necessarily match when the client receives the exception.
- Not every timeout is returned specifically as `SQLTimeoutException`; some drivers return plain `SQLException` or `SQLTransientConnectionException`/`SQLNonTransientConnectionException` depending on the error.
- Do not treat `SQLTimeoutException` as proof that **the entire transaction rolled back**.
- For a pure read `SELECT`, retrying usually carries lower side-effect risk, yet still requires considering locks, open transactions, deadlines, and DBMS load.

## 7. `Statement.cancel()` is a cancel request, not `rollback()`

JDBC allows sending a request to cancel an executing statement:

```java
// From another coordinator thread, while the statement is running:
statement.cancel();
```

`Statement.cancel()` is designed so one thread can request canceling a statement executed by another thread, **if supported by the DBMS and driver**. However, the API is not a two-phase protocol confirming "the statement had no side effects"; `cancel()` can throw an error, be unsupported, arrive after the statement already finished, or cause the executing thread to receive an exception.

```mermaid
sequenceDiagram
    participant W as JDBC execution thread
    participant C as Cancel-requesting thread
    participant D as Driver / DBMS
    W->>D: executeUpdate()
    C->>D: Statement.cancel()
    Note over C,D: Cancel signal may arrive late
    D-->>W: Success or SQLException
    W->>D: If COMMIT not called: attempt ROLLBACK
    D-->>W: Rollback confirmation or error
```

Practical rules:

1. **Do not use `cancel` instead of `rollback`.** When a statement is canceled, the transaction may still be open, marked failed, or still hold changes from earlier statements.
2. **Do not share a `Connection` across multiple business threads.** One thread calling `Statement.cancel()` on a known statement is different from multiple threads concurrently executing arbitrary SQL on one connection.
3. **Do not reuse a statement/connection without resolving post-cancel state.** Depending on the driver, cancel may affect session protocol or open cursors.
4. **Do not cancel and immediately rerun with a new request ID.** With DML and nearby commits, reconcile state first.
5. **Respect request deadlines.** If the HTTP client disconnected, the application must still ensure proper transaction/connection cleanup; interrupting a Java thread does not mean the DBMS stopped working.

With `Future.cancel(true)`, the thread interrupt flag only requests canceling the Java task per the executor mechanism. It **does not guarantee** the JDBC driver or DBMS stops SQL on its own. Design cancellation through proper APIs/drivers and release resources.

## 8. Error codes classify causes, not outcomes

`SQLException` carries rich diagnostic information:

```java
catch (SQLException error) {
    System.err.printf(
            "type=%s, SQLState=%s, vendorCode=%d%n",
            error.getClass().getSimpleName(),
            error.getSQLState(),
            error.getErrorCode());

    for (SQLException next = error.getNextException();
         next != null;
         next = next.getNextException()) {
        System.err.println("next SQLState=" + next.getSQLState());
    }
    throw error;
}
```

This snippet belongs inside a contextual `try/catch` block. You should also log **request ID, operation name, execution stage**, and elapsed time; avoid logging credentials, SQL with sensitive values, or real account numbers.

| Example code/class | Common place | Meaning and limitation |
| --- | --- | --- |
| `08` (SQLState class) | Many JDBC drivers | Connection error; **do not** infer commit status solely from this code |
| `40001` | PostgreSQL and several DBMSs | Serialization failure; transaction may be retried after confirming prior transaction ended |
| `40P01` | PostgreSQL | Deadlock; transaction aborted per PostgreSQL semantics |
| `57014` | PostgreSQL | Query canceled, possibly due to statement timeout or cancel request |
| `25P02` | PostgreSQL | Transaction is already in failed state, usually requires rollback before further SQL |
| `55P03` | PostgreSQL | Lock unavailable or lock timeout depending on situation |
| `1205` (vendor error code) | MySQL InnoDB | Lock wait timeout; by default may roll back only the statement, not the whole transaction |
| `1213` (vendor error code) | MySQL InnoDB | Deadlock victim; must confirm transaction was rolled back per DBMS |
| `1205` (vendor error code) | SQL Server | Deadlock victim; **same number but different meaning** from MySQL `1205` |
| `ORA-01013` | Oracle Database | Operation canceled; does not itself prove the whole transaction was undone |
| `HYT00`/`HYT01` | Some drivers and ODBC environments | Timeout notice per driver convention, not proof of commit/rollback |

Not all drivers populate `SQLState` or vendor codes the same way. When classifying, consider **DBMS, driver, transaction phase, and error code together**. Message text varies across versions and locales, so do not use string matching as the sole basis.

### PostgreSQL and MySQL can differ after statement timeout

In PostgreSQL, a failing SQL statement inside a transaction normally puts the transaction into an *aborted* state; the application must `ROLLBACK` or use a savepoint as designed before continuing. In MySQL InnoDB, a **lock wait timeout** by default may only fail the current statement, keeping the transaction and prior changes alive; server settings can change this behavior.

Thus the answer to "does a timeout roll back the transaction?" must always be grounded in **the exact timeout type, exact DBMS, and configuration**. A safe general policy for a multi-DML business unit is to **actively roll back the entire transaction while still possible** before deciding to retry.

## 9. JDBC pattern: recording verifiable transaction outcomes

The next example illustrates **how to track the commit phase and rollback result** in an internal transfer attempt. It does not hide uncertain states behind a generic `SQLException`. Assume PostgreSQL and the schema:

```sql
CREATE TABLE wallet_accounts (
    account_id BIGINT PRIMARY KEY,
    balance DECIMAL(18,2) NOT NULL,
    CONSTRAINT ck_wallet_nonnegative CHECK (balance >= 0)
);

CREATE TABLE wallet_transfers (
    request_id VARCHAR(64) PRIMARY KEY,
    source_id BIGINT NOT NULL REFERENCES wallet_accounts(account_id),
    destination_id BIGINT NOT NULL REFERENCES wallet_accounts(account_id),
    amount DECIMAL(18,2) NOT NULL CHECK (amount > 0),
    CONSTRAINT ck_accounts_distinct CHECK (source_id <> destination_id)
);

INSERT INTO wallet_accounts (account_id, balance)
VALUES (1, 100.00), (2, 40.00);
```

Idea: record a **unique** `request_id` in the same transaction as the two balance updates. If commit succeeds, balances become 75.00 and 65.00, and the `wallet_transfers` row exists simultaneously.

### 9.1. One attempt has four outcome types

The Java 17+ example below uses `DataSource`, `PreparedStatement`, `BigDecimal`, and manages `Connection` directly. The method returns a record containing the known outcome along with any diagnostic exception. **It intentionally does not retry automatically.**

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class TransferAttemptService {
    public enum Outcome {
        NOT_STARTED,
        ROLLBACK_CONFIRMED,
        COMMIT_CONFIRMED,
        UNKNOWN
    }

    public record Attempt(Outcome outcome, SQLException error) {}

    private final DataSource dataSource;

    public TransferAttemptService(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public Attempt transferOnce(
            String requestId, long sourceId, long destinationId,
            BigDecimal inputAmount) {

        if (requestId == null || requestId.isBlank()
                || requestId.length() > 64
                || sourceId == destinationId
                || inputAmount == null || inputAmount.signum() <= 0) {
            throw new IllegalArgumentException("Invalid request");
        }
        BigDecimal amount =
                inputAmount.setScale(2, RoundingMode.UNNECESSARY);

        Outcome outcome = Outcome.NOT_STARTED;
        SQLException failure = null;
        Connection connection = null;

        try {
            connection = dataSource.getConnection();
            boolean oldAutoCommit = connection.getAutoCommit();
            if (!oldAutoCommit) {
                throw new SQLException(
                        "Example requires a Connection with no active transaction");
            }

            connection.setAutoCommit(false);
            outcome = Outcome.UNKNOWN; // Entered phase that may mutate data.
            boolean commitInvoked = false;
            boolean transactionEnded = false;

            try {
                insertRequest(
                        connection, requestId, sourceId,
                        destinationId, amount);

                if (debit(connection, sourceId, amount) != 1) {
                    throw new SQLException(
                            "Source account missing or insufficient balance");
                }
                if (credit(connection, destinationId, amount) != 1) {
                    throw new SQLException(
                            "Destination account does not exist");
                }

                commitInvoked = true;
                connection.commit();
                transactionEnded = true;
                outcome = Outcome.COMMIT_CONFIRMED;
            } catch (SQLException error) {
                failure = error;

                if (!commitInvoked) {
                    try {
                        connection.rollback();
                        transactionEnded = true;
                        outcome = Outcome.ROLLBACK_CONFIRMED;
                    } catch (SQLException rollbackFailure) {
                        error.addSuppressed(rollbackFailure);
                        // Keep UNKNOWN: rollback could not be confirmed.
                    }
                }
                // After commit has been called, do not infer from rollback
                // that the earlier commit definitely did not occur.
            } finally {
                // Only reset autoCommit once transaction end is confirmed.
                if (transactionEnded) {
                    try {
                        connection.setAutoCommit(oldAutoCommit);
                    } catch (SQLException resetFailure) {
                        if (failure == null) {
                            failure = resetFailure;
                        } else {
                            failure.addSuppressed(resetFailure);
                        }
                        // Preserve already-confirmed outcome.
                    }
                }
            }
        } catch (SQLException beforeOrOutsideTransaction) {
            if (failure == null) {
                failure = beforeOrOutsideTransaction;
            } else {
                failure.addSuppressed(beforeOrOutsideTransaction);
            }
        } finally {
            if (connection != null) {
                try {
                    connection.close(); // Close handle, return to pool if pooled.
                } catch (SQLException closeFailure) {
                    if (failure == null) {
                        failure = closeFailure;
                    } else {
                        failure.addSuppressed(closeFailure);
                    }
                    // Cleanup error does not erase prior commit/rollback evidence.
                }
            }
        }

        return new Attempt(outcome, failure);
    }

    private static void insertRequest(
            Connection c, String id, long sourceId,
            long destinationId, BigDecimal amount) throws SQLException {
        String sql = """
                INSERT INTO wallet_transfers
                    (request_id, source_id, destination_id, amount)
                VALUES (?, ?, ?, ?)
                """;
        try (PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setString(1, id);
            ps.setLong(2, sourceId);
            ps.setLong(3, destinationId);
            ps.setBigDecimal(4, amount);
            if (ps.executeUpdate() != 1) {
                throw new SQLException("Could not insert request_id");
            }
        }
    }

    private static int debit(
            Connection c, long id, BigDecimal amount) throws SQLException {
        try (PreparedStatement ps = c.prepareStatement("""
                UPDATE wallet_accounts
                SET balance = balance - ?
                WHERE account_id = ? AND balance >= ?
                """)) {
            ps.setBigDecimal(1, amount);
            ps.setLong(2, id);
            ps.setBigDecimal(3, amount);
            ps.setQueryTimeout(3);
            return ps.executeUpdate();
        }
    }

    private static int credit(
            Connection c, long id, BigDecimal amount) throws SQLException {
        try (PreparedStatement ps = c.prepareStatement("""
                UPDATE wallet_accounts
                SET balance = balance + ?
                WHERE account_id = ?
                """)) {
            ps.setBigDecimal(1, amount);
            ps.setLong(2, id);
            ps.setQueryTimeout(3);
            return ps.executeUpdate();
        }
    }
}
```

Usage example:

```java
TransferAttemptService service = new TransferAttemptService(dataSource);

TransferAttemptService.Attempt result = service.transferOnce(
        "PAY-001", 1L, 2L, new BigDecimal("25.00"));

switch (result.outcome()) {
    case COMMIT_CONFIRMED ->
            System.out.println("Transfer succeeded (commit confirmed)");
    case ROLLBACK_CONFIRMED ->
            System.out.println("Rolled back; inspect error before retrying");
    case NOT_STARTED ->
            System.out.println("No changes executed for this request");
    case UNKNOWN ->
            System.out.println("Outcome unclear; must reconcile PAY-001");
}
```

### 9.2. Why doesn't the sample close the connection and claim it rolled back?

Several details are deliberate:

- `commitInvoked` is set **right before `commit()`**. If `commit()` errors or times out, the attempt retains outcome `UNKNOWN`, even if the connection was lost.
- When an error happens **before `commit()`**, the code attempts rollback and only records `ROLLBACK_CONFIRMED` when `rollback()` returns normally.
- If `commit()` returns normally, `COMMIT_CONFIRMED` is kept even if restoring `autoCommit` or calling `close()` afterward throws an error.
- If `connection.setAutoCommit(false)` fails **before sending any DML**, the business outcome of the attempt remains `NOT_STARTED`; the connection may still need to be discarded because session state is unclear.
- `setQueryTimeout(3)` is applied to the two update commands. `INSERT` and `COMMIT` do not automatically inherit this limit. Timeouts must be designed comprehensively across stages if required by business logic.
- The sample only illustrates **one JDBC transaction** and how to distinguish outcomes; it does not yet implement full circuit breakers, retry budgets, broken-connection replacement, or framework transaction managers.

When a connection encounters a network error or uncertain transaction state, **do not put it back into write flows**. Calling `close()` on the handle is the application's responsibility; whether the pool evicts the **broken physical connection** depends on the driver/pool's detection capabilities. When needed, use the pool's eviction API per its contract — do not assume every `close()` destroys the socket.

## 10. Reconciling when commit or statement outcome is uncertain

For a non-idempotent operation (such as debiting funds), **do not** generate a new `request_id` and rerun just because Java threw a timeout.

With the schema in section 9, query reconciliation on the **primary DB** using a fresh connection:

```sql
SELECT source_id, destination_id, amount
FROM wallet_transfers
WHERE request_id = ?;
```

Handling procedure:

1. Use the **same stable request ID** the client originally sent.
2. If a committed record is found, compare exact source account, destination account, and amount. If identical, the request's outcome was already applied; if different, report an **idempotency key conflict**.
3. If no record is seen yet, **do not assume** the first transaction failed. It may still be committing, not yet visible on a replica, or the read may be using a stale snapshot.
4. Only retry when policy resolves ambiguity, or unique keys + atomic transactions guarantee duplicate attempts are handled safely and potential concurrent in-flight transactions are accounted for.
5. If verification is not possible, return a status such as `PENDING_RECONCILIATION` and use a controlled reconciliation process. Do not report "definitively failed" based solely on a timeout.

With the same `request_id`, the `PRIMARY KEY` constraint on `wallet_transfers` blocks two transactions from **both committing the same request ID**, provided recording the key and all business mutations share the same transaction. On a key collision, roll back the failing retry, read the committed record, and compare payloads; do not switch to another key to "bypass the error".

If the workflow involves email, queues, or external payment APIs outside the DB, a JDBC transaction cannot roll back those side effects. Use external service idempotency and patterns like **transactional outbox** when appropriate.

## 11. Timeout handling runbook in production

A transaction-phase runbook is far more reliable than "catch exception and retry":

| Timeout timing | Recommended procedure |
| --- | --- |
| **Waiting to borrow connection** | Attempt has no connection to run SQL yet; check pool pending/active metrics, borrow limits, DBMS capacity. Do not increase pool size blindly |
| **During read-only SELECT, no write transaction open** | Close resources; retry query if useful within deadline and without adding abnormal load |
| **During DML with `autoCommit=true`** | Cannot be sure whether SQL committed; reconcile using business key/identifier |
| **During DML with `autoCommit=false`, before commit** | Attempt `rollback()` on the same connection; only once rollback is confirmed consider retrying the whole transaction |
| **Rollback fails or connection is lost** | Do not reuse transaction; outcome UNKNOWN, evict/quarantine connection per pool and reconcile |
| **After calling `commit()` without receiving success** | Outcome UNKNOWN; do not rerun side effects; read durable state on primary DB |
| **Commit succeeded, but closing statement/connection threw** | Transaction committed; do not turn cleanup failure into a reason to rerun DML |
| **Command `cancel()`ed by user** | Check whether DML/transaction was involved; cancel does not auto-rollback; clean up transaction and return appropriate status |

A common control flow:

```text
1. Attach request ID before running.
2. Track current phase:
   NOT_STARTED -> EXECUTING -> COMMIT_INVOKED -> COMMIT_CONFIRMED
3. On timeout:
   a. If before commit: roll back and mark rolled back if confirmed.
   b. If commit already called: keep UNKNOWN when unconfirmed.
4. Do not reuse a Connection with unknown state.
5. Reconcile primary DB by request ID; verify payload.
6. If retriable: acquire new Connection + transaction, retry entire unit,
   with maxAttempts/backoff/deadline.
7. Log and measure timeouts per layer; never log sensitive data.
```

## 12. Timeouts, connection pools, and session validity

With a pooled `DataSource`, `Connection.close()` normally returns the **logical handle** to the pool. It does not necessarily close the socket immediately. Distinguish:

- **Pool acquisition timeout:** failed to obtain a handle within the wait limit; `getConnection()` may throw `SQLException`. This is a pool capacity issue, not a `Statement` running too long.
- **Validation failure:** the pool detected a physical connection is no longer alive and can evict it.
- **Network timeout after borrowing:** a command or commit may be in an unknown state; the pool does not know the business outcome.
- **Connection still active yet silent:** the app holds a handle/transaction while waiting on HTTP; keepalives for **pool-idle** connections generally do not apply.

If a connection suffers a severe error, the framework/pool may have rules to invalidate the physical connection. Do not use `Connection.isValid(...)` as a "transaction sanitizer"; even a valid connection may still hold an aborted transaction or previously committed data.

When timeout spikes occur, measure **active/idle/pending connections**, borrow duration, SQL latency, lock waits, network errors, validation failures, and JDBC error codes. Raising `connectionTimeout` does not speed up SQL queries; raising `setQueryTimeout` does not fix a connection leak.

## 13. Retry is only safe with sufficient evidence

After a timeout, applications often want to retry. A sound policy evaluates:

- **Transient?** Deadlocks, serialization failures, or temporary network errors may recover, whereas syntax errors or constraint violations should not be retried with the same data.
- **Transaction outcome?** `ROLLBACK_CONFIRMED`, `COMMIT_CONFIRMED`, or `UNKNOWN`? The same `SQLException` has different consequences depending on phase.
- **Idempotent?** Does the request carry a unique idempotency key written in the same transaction, and can payloads be compared?
- **Budget remaining?** Are `maxAttempts`, jittered backoff, and overall request deadline enforced?
- **External side effects?** If present, separate deduplication/outbox is needed.

Illustrative policy parameters:

| Parameter | Example | Meaning |
| --- | --- | --- |
| `maxAttempts` | 3, including initial attempt | Prevents infinite retries |
| `initialBackoff` | 50 ms | Avoids slamming DB immediately after error |
| `maxBackoff` | 500 ms | Caps unbounded delay growth |
| `deadline` | Per API SLA | Stop retrying once time budget expires |
| `idempotencyKey` | `PAY-001` reused throughout | Reconciliation and duplicate-application prevention |

If `ROLLBACK_CONFIRMED` and the error is recoverable, **retrying the entire transaction** on a fresh connection is a conditional option. If `COMMIT_CONFIRMED`, return success or the appropriate completed business status; if `UNKNOWN`, reconcile first.

Some environments use a transaction manager or framework with its own retry policy. Do not nest an extra JDBC retry loop inside a framework retry loop without aligning **transaction boundaries**, to avoid compounding retries and multiplying executions.

## 14. Testing the moments most easily misjudged

Do not test only a slow sleeping `SELECT`; actively inject failures at different moments using a real DBMS/driver and two independent connections when needed:

| Test case | Expected outcome to verify |
| --- | --- |
| Pool exhausted, `getConnection()` times out | No DML from new request ran; do not conclude other system transactions rolled back |
| `setQueryTimeout` on slow `SELECT` | Driver reports error or cancels per contract, closes resources cleanly |
| Second DML hits statement timeout, rollback succeeds | Both first and second DML are uncommitted; outcome `ROLLBACK_CONFIRMED` |
| Second DML times out, rollback also fails | Record `UNKNOWN` and do not reuse connection |
| Driver/DBMS reports transaction aborted | Continue only after valid rollback; do not run more UPDATEs in failed transaction |
| Timeout with `autoCommit=true` | Do not retry UPDATE lacking idempotency without reconciling |
| Response lost right after sending `COMMIT` | May have committed; only one `request_id` row, balances do not change twice |
| `commit()` succeeds yet `close()` throws | Still recognize `COMMIT_CONFIRMED`, do not retry side effects |
| `Statement.cancel()` arrives late | Statement may already be done; do not treat cancel as rollback |
| MySQL lock wait timeout | Distinguish statement rollback vs transaction rollback per configuration |
| PostgreSQL statement timeout inside transaction | Recognize aborted/rolled-back transaction state |
| Two concurrent requests with same `request_id` | Unique constraint and reconciliation logic prevent duplicate application |
| Network timeout while calling `Connection.isValid` | Do not infer transaction outcome from liveness checks |

In concurrency tests, use `CountDownLatch` or barriers to enforce ordering where two transactions start, hold locks, and proceed to commit. Do not rely solely on `Thread.sleep` and assume the server ran the command in time. When simulating network faults at commit time, verify data **from a fresh connection to the primary DB**, not just client-side exceptions.

### What to measure in logs and metrics

Record at least: request ID, transaction phase (`EXECUTING`, `COMMIT_INVOKED`...), timeout type, execution duration, SQLState, vendor error code, `rollback` outcome, and whether the connection was evicted. Never log full SQL containing secret parameters or personal data.

Key operational indicators to watch are **rate of UNKNOWN outcomes, retry count, reconciled request count, lock wait volume, timeouts by layer**, and evicted pool connections. An application constantly returning timeouts without catching duplicate side effects creates far higher business risk than a merely slow query.

## 15. Post-timeout checklist

1. **Identify timeout source:** pool acquisition, JDBC query, DB lock/statement, network, transaction, or request deadline?
2. **Know the timing:** `executeQuery`, `executeUpdate`, `cancel`, `rollback`, `commit`, or `close`?
3. **Do not infer state solely from `isClosed/isValid/getAutoCommit`.** These APIs do not tell whether the transaction committed or rolled back.
4. **If before commit and connection still works:** attempt transaction rollback, concluding success only upon confirmation.
5. **If commit was called and response is missing:** keep `UNKNOWN`, never assume commit definitively failed.
6. **Do not reuse broken connections/transactions:** close handle, let driver/pool evict physical connection per contract; mark broken/evict explicitly when needed.
7. **Prevent duplicate execution:** maintain idempotency key, unique constraint, and sufficient data to reconcile payloads after failure.
8. **Retry conditionally:** retry only the entire business operation in a new transaction when safe, with backoff, deadline, and attempt cap.
9. **Distinguish DBMSs:** PostgreSQL, MySQL InnoDB, SQL Server, and Oracle differ in error/rollback/cancel behavior.
10. **Test exact failure phases:** especially timeouts right before/after `COMMIT` and cleanup errors after a successful commit.

**Key takeaway:** After a JDBC timeout, separate **connection status**, **SQL statement result**, and **transaction state**. `Connection.isValid()` only checks whether the session can communicate, while `SQLTimeoutException` and `Statement.cancel()` are not rollback confirmations. If rollback is confirmed before commit, retrying can be considered; if commit is confirmed, do not rerun; if outcome remains **UNKNOWN**, reconcile with a durable request ID before performing side effects a second time.
