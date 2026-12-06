# Retrying Entire Transactions When Safe Conditions Are Met in JDBC

In Java systems accessing a relational database via JDBC, two requests can concurrently read and modify the same data. When **transaction isolation** and **locking** prevent unsafe execution schedules, a DBMS sometimes must abort a transaction with a **serialization failure**, **deadlock**, or other contention error. An otherwise valid operation can fail simply because multiple transactions ran concurrently.

Retrying can help complete the business operation, yet **is only valid when it is certain the old transaction did not commit, the entire operation can be re-executed, and the error belongs to a retryable category**. Retrying only the failed SQL statement, retrying infinitely, or retrying after a commit with an unknown outcome can corrupt data.

This lesson belongs to the **Isolation and Locking** chapter of JDBC. We will define retry conditions, identify errors via `SQLException` and `SQLState`, re-execute the **entire transaction** using a fresh `Connection`, handle `rollback()`, cap attempt counts, apply backoff, and distinguish retryable errors from undetermined commit outcomes.

## 1. Why Can a Valid Transaction Still Fail?

Consider two funds transfer transactions:

- **T1:** reads account A, updates A, then updates B.
- **T2:** reads account B, updates B, then updates A.

If T1 holds a lock on A, T2 holds a lock on B, and each waits for the other's lock, a **deadlock** can form.

```text
T1: holds A ──────────── waits for B
       ▲                     │
       │                     ▼
T2: waits for A ◀──────── holds B

The DBMS detects the wait cycle and usually picks one transaction as victim.
```

The DBMS reports an error and aborts according to product rules. If T1 is aborted, the program must finish cleaning up transaction state and can then **re-run T1 from the start**. On the new attempt, the contention schedule may have changed so the transaction succeeds.

Another example is a **serialization failure** at `SERIALIZABLE`. The DBMS detects that it cannot complete the transaction with an outcome equivalent to any valid serial order, so it rejects one transaction to preserve correctness.

Do not treat every concurrency error as a deadlock, nor assume using `SERIALIZABLE` eliminates errors: stronger isolation levels can **increase the likelihood that a transaction must be retried** to preserve consistency.

## 2. Retrying an SQL Statement and Retrying the Entire Transaction Are Different

Suppose ordering logic consists of:

1. Read inventory quantity.
2. Check requested quantity.
3. Insert order.
4. Decrement inventory.
5. `commit()`.

A transaction under `SERIALIZABLE` may fail at step 4 or even at commit time. Re-running only `UPDATE inventory` means the decision computed from the initial read may no longer be valid. Therefore, when the DBMS signals a transaction retry, you must **re-run the entire business decision based on data read inside the transaction**, not just the failing statement.

```mermaid
flowchart TD
    A["Receive request with stable business payload"] --> B["Start new transaction on Connection"]
    B --> C["Read data and validate conditions"]
    C --> D["Execute all update SQL statements"]
    D --> E{"Error before commit?"}
    E -- "No" --> F["Attempt commit"]
    E -- "Yes" --> G["Roll back entire transaction"]
    G --> H{"Retryable error, rollback succeeded, attempts left, and side effects safe?"}
    H -- "Yes" --> I["Close Connection, short backoff"] --> B
    H -- "No" --> J["Stop and report error"]
    F --> K{"Commit succeeded?"}
    K -- "Yes" --> L["Return success"]
    K -- "No or unknown" --> M["Reconcile outcome; do not retry blindly"]
```

**The entire transaction** includes the `SELECT` queries leading to decisions, condition checks, and all `INSERT`/`UPDATE`/`DELETE` statements. Values fetched from the DB in the previous attempt must be re-read. Request inputs such as order ID, amount, and user-submitted quantity stay stable across attempts unless business rules dictate otherwise.

Avoid letting a JDBC helper call `commit()` prematurely: once part of a transaction has committed, retrying the whole operation is no longer a clean replay.

## 3. Conditions for Safe Retries

A `SQLException` becomes a retry candidate only if it **simultaneously** meets all of the following conditions:

| Condition | Practical meaning |
|---|---|
| Error is **recoverable via retry** | The DBMS/driver confirms a transient contention or state suitable for retry, such as serialization failure |
| Old transaction **definitely did not commit** | Error occurred before commit was attempted, or there is reliable DBMS confirmation that commit was aborted |
| Rollback/transaction abort is properly confirmed | The old transaction can be closed and a new one started; failed state is never reused |
| Every operation can be re-run | Re-read data, re-check business conditions, never reuse stale read results |
| No unrecoverable external side effects | No sending emails, charging cards via API, publishing messages, or writing files inside the retryable block without safeguards |
| Request has duplicate-prevention if needed | Unique request/order ID, business key, or idempotency record |
| Resource limits exist | Explicit attempt cap, timeout, backoff, and cancellation support |

**These conditions form a logical AND**, not an optional checklist. For instance, error `40001` is classic to retry in PostgreSQL, yet if the application already charged a payment over HTTP before the DB error, re-running the whole service could charge the customer a second time.

### Cannot Conclude from Exception Type Alone

JDBC provides `SQLTransientException` and `SQLTransactionRollbackException`, describing errors expected to succeed upon retry. However, **checking `instanceof SQLTransientException` alone is insufficient**: drivers classify errors differently, commit status may be uncertain, and business logic may still trigger side effects.

Retry decisions should be based on the **specific DBMS**, `SQLState`, vendor error code, the phase where the failure occurred, and whether the entire transaction can safely re-run.

## 4. Identifying Common Errors by SQLState and DBMS

`SQLException.getSQLState()` provides the SQLSTATE code when available from the driver; `getErrorCode()` is typically the vendor-specific error code. SQLSTATE is a helpful starting point, though it does not replace the documentation for the deployed DBMS/driver.

| DBMS / scenario | Common indicator | Should the entire transaction retry? |
|---|---|---|
| PostgreSQL: serialization failure | SQLSTATE `40001` | **Possible**, if transaction did not commit and other safety criteria hold |
| PostgreSQL: deadlock detected | SQLSTATE `40P01` | **Possible**, after explicit transaction abort/rollback |
| MySQL InnoDB: deadlock | Error code `1213`, usually SQLSTATE `40001` | **Possible**, after re-running the entire transaction |
| MySQL InnoDB: lock wait timeout | Error code `1205`, usually SQLSTATE `HY000` | **Policy-dependent**: by default InnoDB may roll back only the statement; must roll back the whole transaction before considering retry |
| Unique/foreign key constraint violation | E.g. PostgreSQL `23505` or `23503` | **Usually no**: data or business rules must be addressed; blind retry will not resolve it |
| SQL syntax or missing table/column | E.g. SQLSTATE class `42` | **No**: code or schema must be fixed |
| Auth or permission error | SQLSTATE class `28` or DB code | **No**: do not auto-retry transaction |
| Connection lost around commit | Potentially SQLSTATE class `08` or transport error | **Never automatically**: must verify whether commit actually occurred |

Specifically, "timeout" covers multiple mechanisms: query timeout, lock wait timeout, pool checkout timeout, TCP network timeout, or whole-transaction timeout. Never lump them all under one `retry=true` rule.

Some protocols/DBMSs use serialization failure when checking concurrent constraints and can raise errors on **`commit()`**, not solely on SQL statements. To retry that case, the application needs explicit evidence that the DBMS **aborted the transaction**, rather than assuming every commit error is safe to retry.

## 5. Core Rule: A Fresh Transaction for Every Attempt

In JDBC, each attempt should have a clear lifecycle:

```text
Attempt 1:
  getConnection()
  setAutoCommit(false)
  SELECT + check + UPDATE + INSERT
  serialization/deadlock error
  rollback()
  close()

[backoff]

Attempt 2:
  getConnection()       <-- gets clean transaction/connection
  setAutoCommit(false)
  RE-SELECT + RE-check + UPDATE + INSERT
  commit()
  close()
```

Obtaining a fresh `Connection` per attempt is an easily verifiable pattern with `DataSource` and connection pools: each attempt has an independent resource scope, and old statements/result sets are never reused. The pool may hand back the same *physical connection*, provided it restores safe state before handing it out. If reusing a connection directly, verify that the prior transaction ended and session state was properly reset.

Do not call `rollback()` and immediately re-run the **last SQL statement** on the same `PreparedStatement` as if prior decisions were still valid.

`setAutoCommit(false)` must be set before DML statements in the transaction. Never call `setAutoCommit(true)` to "reset" after an error when transaction state is unclear, because switching modes can end/commit an active transaction under JDBC rules.

## 6. Complete Example: Funds Transfer with Bounded Retry

This example targets **PostgreSQL** with an appropriate JDBC driver. We use `SERIALIZABLE` isolation to demonstrate one cause of `40001`. When the DBMS rejects a transaction due to serialization failure or deadlock before commit, the program rolls back and starts a **new transaction**, up to three attempts.

Sample schema:

```sql
CREATE TABLE accounts (
    id       BIGINT PRIMARY KEY,
    balance  NUMERIC(18, 2) NOT NULL CHECK (balance >= 0)
);

INSERT INTO accounts (id, balance)
VALUES (1, 500000.00), (2, 300000.00);
```

A request transferring `150000.00` from account 1 to account 2 must ensure no funds are deducted if the source has insufficient balance and no funds are lost if the target account does not exist.

### 6.1. Java Code Re-Executing the Entire Transaction

```java
import javax.sql.DataSource;
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.concurrent.ThreadLocalRandom;

public final class TransferWithRetry {
    private static final int MAX_ATTEMPTS = 3;

    private TransferWithRetry() {
    }

    public static void transfer(
            DataSource dataSource,
            long sourceId,
            long targetId,
            BigDecimal amount)
            throws SQLException, InterruptedException {

        if (dataSource == null) {
            throw new IllegalArgumentException("Missing DataSource");
        }
        if (sourceId == targetId) {
            throw new IllegalArgumentException("Both accounts must be distinct");
        }
        if (amount == null || amount.signum() <= 0) {
            throw new IllegalArgumentException("Amount must be positive");
        }

        for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
            boolean retry = false;

            // Each attempt gets an independent JDBC Connection/resource scope.
            try (Connection connection = dataSource.getConnection()) {
                connection.setTransactionIsolation(
                        Connection.TRANSACTION_SERIALIZABLE);
                connection.setAutoCommit(false);

                boolean commitAttempted = false;

                try {
                    // Must re-read and recompute decisions on every attempt.
                    BigDecimal balance = readBalance(connection, sourceId);
                    if (balance.compareTo(amount) < 0) {
                        throw new SQLException("Insufficient balance");
                    }

                    int debited = debit(connection, sourceId, amount);
                    if (debited != 1) {
                        throw new SQLException("Unable to debit source");
                    }

                    int credited = credit(connection, targetId, amount);
                    if (credited != 1) {
                        throw new SQLException("Target account not found");
                    }

                    commitAttempted = true;
                    connection.commit();
                    return;

                } catch (SQLException failure) {
                    boolean rollbackSucceeded = true;
                    try {
                        connection.rollback();
                    } catch (SQLException rollbackFailure) {
                        rollbackSucceeded = false;
                        failure.addSuppressed(rollbackFailure);
                    }

                    if (!commitAttempted
                            && rollbackSucceeded
                            && isRetryablePostgres(failure)
                            && attempt < MAX_ATTEMPTS) {
                        retry = true;
                    } else {
                        // Includes business errors and any commit errors.
                        // Commit errors must not be retried blindly.
                        throw failure;
                    }

                } catch (RuntimeException failure) {
                    try {
                        connection.rollback();
                    } catch (SQLException rollbackFailure) {
                        failure.addSuppressed(rollbackFailure);
                    }
                    throw failure;
                }
            }

            // Connection is closed/returned to pool; do not hold locks while waiting.
            if (retry) {
                long baseMillis = 50L * (1L << (attempt - 1));
                long jitterMillis =
                        ThreadLocalRandom.current().nextLong(50L);

                try {
                    Thread.sleep(baseMillis + jitterMillis);
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    throw interrupted;
                }
            }
        }

        throw new IllegalStateException("No retry attempts remaining");
    }

    private static boolean isRetryablePostgres(SQLException error) {
        String state = error.getSQLState();
        return "40001".equals(state) || "40P01".equals(state);
    }

    private static BigDecimal readBalance(
            Connection connection, long id) throws SQLException {

        String sql = "SELECT balance FROM accounts WHERE id = ?";

        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setLong(1, id);

            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    throw new SQLException("Source account not found");
                }
                return rs.getBigDecimal("balance");
            }
        }
    }

    private static int debit(
            Connection connection, long id, BigDecimal amount)
            throws SQLException {

        String sql = "UPDATE accounts SET balance = balance - ? " +
                     "WHERE id = ? AND balance >= ?";

        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setBigDecimal(1, amount);
            ps.setLong(2, id);
            ps.setBigDecimal(3, amount);
            return ps.executeUpdate();
        }
    }

    private static int credit(
            Connection connection, long id, BigDecimal amount)
            throws SQLException {

        String sql = "UPDATE accounts SET balance = balance + ? " +
                     "WHERE id = ?";

        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setBigDecimal(1, amount);
            ps.setLong(2, id);
            return ps.executeUpdate();
        }
    }
}
```

Example call:

```java
TransferWithRetry.transfer(
        dataSource, 1L, 2L, new BigDecimal("150000.00"));
```

**Intentional scope of the example:** this operation only reads and writes **a single transactional database**; it sends no emails, calls no external APIs, publishes no messages, and mutates no non-transactional state. A real funds transfer must add a unique transaction ID, business audit logs, deduplication, reconciliation, and bank/external-system failure handling.

### 6.2. Why Is This Pattern Conservative at `commit()`?

The `commitAttempted` flag is set to `true` right before `connection.commit()`. If commit fails, the code **does not automatically retry**, even if a subsequent `rollback()` returns cleanly. On network errors, the JDBC client cannot know for sure whether the DBMS persisted the commit. Re-running the entire transfer in that scenario could create a **double transfer**.

In PostgreSQL, a `40001` error confirmed as an aborted transaction at `COMMIT` can be eligible for retry under a dedicated policy. However, that requires explicit rules **for the DBMS/driver/SQLSTATE and transaction state**. The example above intentionally restricts retries to errors caught **before** invoking commit, avoiding the assumption that every `SQLException` at commit shares the same semantics.

Even when commit succeeds, `Connection.close()` or returning the connection to the pool can fail afterward. Callers must not assume every exception escaping the method means "no data was written". Designing unique request IDs and business-state lookups is vital whenever outcomes may be ambiguous.

### 6.3. Why Both `SELECT` and `UPDATE ... balance >= ?`?

`SELECT` represents a **business decision that must be recomputed** upon retry. The `balance >= ?` predicate on `UPDATE` acts as a safeguard checking the balance at update time, avoiding full reliance on a stale read under concurrency. Across isolation levels and DBMSs, locking/snapshot rules affect validity; conditional SQL does not replace all isolation requirements.

In a transaction spanning multiple tables or complex rules, all decision-driving data—including prices, limits, order status, and inventory—must be re-read if they influence the business outcome.

## 7. Never Retry Blindly When Commit Outcome Is Uncertain

This is the most critical boundary to avoid duplicating data.

Suppose an application sends `COMMIT` to the database and loses connectivity before receiving a response:

```text
Application             Network / DBMS
    |                        |
    | ------ COMMIT -------> |
    |                        |  (may have committed)
    | <--- connection lost -X |
    |                        |
    | Outcome: UNKNOWN       |
```

From the application's perspective, two possibilities exist:

1. The DBMS committed, but the response was lost.
2. The DBMS did not commit, and the transaction was aborted.

Retrying immediately without knowing the outcome risks processing the request twice. A safer approach:

- Assign each **business request** a stable identifier, such as `request_id`, generated **once** by the requester.
- Record this identifier alongside the business outcome inside the transaction, guarded by a `UNIQUE` constraint where appropriate.
- When commit status is unknown, query the status by that ID on a healthy connection, reading from a sufficiently consistent source (avoiding lagging read replicas unless guaranteed).
- Retry only after confirming the prior attempt did not succeed, or when an idempotent design can return the prior result without repeating side effects.
- If still unverifiable, route the request to reconciliation/manual review rather than falsely reporting success or silently re-running it.

Example schema for deduplication keys:

```sql
CREATE TABLE transfer_requests (
    request_id VARCHAR(100) PRIMARY KEY,
    from_account BIGINT NOT NULL,
    to_account BIGINT NOT NULL,
    amount NUMERIC(18, 2) NOT NULL,
    status VARCHAR(20) NOT NULL
);
```

Inside the transfer transaction, `request_id` can be inserted into this table alongside updating balances. The unique key prevents two rows with the same ID, **though a unique key alone is not enough**: you still need to design how duplicate requests return the original outcome, verify matching payloads, and handle concurrency while another request is in flight.

Do not treat every duplicate key error as retryable. If the same request ID was already processed, business logic must read the prior result; retrying a creation insert will keep hitting the constraint.

## 8. External Side Effects Change Safety Conditions

A JDBC transaction can be rolled back, but sending emails, calling HTTP APIs, writing files, or publishing messages to a broker **do not necessarily** participate in that transaction.

**Dangerous example:**

```java
// Illustrates a pattern to avoid:
connection.setAutoCommit(false);
try {
    updateOrder(connection);
    paymentGateway.charge(card, amount); // External side effect!
    connection.commit();
} catch (SQLException e) {
    connection.rollback();
    // Retrying the whole block could call charge(...) a second time.
}
```

If SQL fails after the API already charged the card, DB rollback does not refund the charge. A retry could charge the card again.

Common architectural solutions:

- **Transactional outbox:** write the business change and an event row to emit **in the same DB transaction**. After commit, a worker sends the message; consumers should be idempotent.
- **External API idempotency keys:** send a stable request key if supported by the API, and query transaction status on ambiguous responses.
- **Saga/compensation:** use discrete steps and business compensating actions across independent systems when no shared transaction exists.
- **Move side effects post-commit:** execute them only once commit is confirmed; for critical workflows, an outbox is still needed to avoid losing events if the process crashes right after commit.

Even within the DB alone, sequences/identity generators may not roll back with a transaction in some DBMSs. Therefore, never assume auto-incremented IDs remain gapless after rollbacks/retries.

## 9. Backoff, Jitter, and Retry Limits

If 100 requests hit a lock error and all retry immediately in lockstep, they can keep colliding and worsen contention.

**Backoff** is a wait interval increasing with attempt count; **jitter** adds small randomness so requests do not wake up simultaneously.

```text
Attempt 1: retryable error -> sleep ~50–100 ms
Attempt 2: retryable error -> sleep ~100–150 ms
Attempt 3: fails again     -> stop, return contextual error
```

Numbers are illustrative, not an optimal default for every service. Limits must reflect SLA, transaction length, load capacity, latency, contention levels, and request deadlines.

Practical guidelines:

1. **Finite attempts:** e.g., maximum 3; once exhausted, fail explicitly—never swallow errors.
2. **Sleep between transactions:** roll back and close/return the connection before waiting; avoid holding locks or active connections during backoff.
3. **Include jitter and overall deadline:** cap total elapsed time to avoid breaching HTTP, queue consumer, or upstream service timeouts.
4. **Respect interruption/cancellation:** never catch and ignore `InterruptedException`; restore the interrupt flag and stop retrying.
5. **Observability:** log attempt count, SQLSTATE, wait duration, and final outcome; monitor retry rates and lock wait times.
6. **Avoid uncontrolled multi-layer retries:** HTTP client, service, ORM, and DAO layers all retrying can multiply calls exponentially.

For requests with fixed deadlines, check remaining time before sleeping or starting a new attempt; do not start a transaction if insufficient time remains to finish it. If contention errors occur continuously, fix data access patterns and lock configuration rather than relying solely on retries.

## 10. Reducing Conflicts Through Transaction Design

Retries are a recovery mechanism, **not a substitute** for reducing contention.

### 10.1. Keep Transactions Short

Put only operations requiring atomicity inside a transaction. Avoid network API calls, file I/O, heavy computation, or user input waits while holding a transaction open. Short transactions shorten lock hold times and lower deadlock probability.

### 10.2. Lock in a Consistent Order

If operations frequently update multiple shared rows, maintain a consistent lock acquisition order. For instance, when transferring between two accounts, lock in ascending `account_id` order rather than sender-first/receiver-second if locking and isolation design require it. Consistent access ordering reduces wait cycles without eliminating every deadlock.

### 10.3. Use Conditional Update Queries

`UPDATE inventory SET available = available - ? WHERE sku = ? AND available >= ?` verifies inventory inside the update operation itself. Check the affected row count afterward. This avoids certain check-then-act bugs, though decisions spanning multiple rows/constraints may still require higher isolation/locking.

### 10.4. Choose Isolation Levels by Business Needs

JDBC constants `Connection.TRANSACTION_READ_COMMITTED`, `TRANSACTION_REPEATABLE_READ`, and `TRANSACTION_SERIALIZABLE` express standard isolation levels, though MVCC/locking implementations and prevented phenomena vary across DBMSs.

- Lower levels may permit more concurrent schedules, leaving the application responsible for protecting needed business invariants.
- `SERIALIZABLE` prevents non-serializable outcomes per DBMS rules, yet may require transaction retries on conflict.
- `SELECT ... FOR UPDATE` or explicit locking statements can help, though syntax, lock timing, and isolation interactions are DBMS-dependent.

Do not upgrade the whole system to `SERIALIZABLE` just to "eliminate race conditions" without evaluating throughput, wait times, and retry overhead.

## 11. Distinguishing Transaction Retry, Connection Retry, and Full Request Retry

Different retry scopes are often conflated:

| Scope | Example | Conditions |
|---|---|---|
| **Connection retry** | Cannot obtain a connection before any SQL runs | Can open a new connection on transient failures, with limits and deadlines |
| **Transaction retry** | PostgreSQL `40001` before commit | Explicit rollback/abort, re-run all SQL and decisions in a fresh transaction |
| **Business/request retry** | Client never receives a response after service processing | Requires request/idempotency key and reconciliation when outcome is unknown |
| **External side-effect retry** | Payment API timeout | Follows external system policy and separate idempotency key; never inferred from JDBC rollback |

A JDBC connection drop while executing SQL can also leave state ambiguous, especially near commit or alongside external side effects. Never infer that `SQLTransientConnectionException` automatically permits re-running an entire business workflow.

**Low-level retries should only run when that layer has full visibility into an operation's effects and outcomes.** For multi-step workflows, the service layer is usually the right place to manage the retry loop because it knows the full business logic to replay.

## 12. Integration Testing Retry Branches

A useful test verifies **final data state** and **business execution count**, rather than merely asserting no exception was thrown.

### Scenario A — Transient Conflict Followed by Success

Set up two concurrent transactions on the same row/table so the DBMS genuinely returns a verified retryable error (e.g., `40001` or `40P01` in PostgreSQL). Ensure that after rollback, the new attempt re-reads data and commits exactly once in the end.

### Scenario B — Invalid Input Data

Transfer a negative amount, exceed available balance, or use a nonexistent account. Business errors must not retry, must leave balances unchanged, and must report the right cause.

### Scenario C — Exhausting Retry Attempts

Force consecutive serialization failures in tests (e.g., via fault injection in the DAO layer without breaking a real DB). Verify stopping after the configured limit, no infinite loop, and no connection held during backoff.

### Scenario D — Rollback Also Fails

Simulate a `SQLException` during `rollback()`. Verify the original error is preserved, the rollback failure is attached as suppressed, and **no** retry occurs when old transaction termination is unconfirmed.

### Scenario E — Unknown Commit Outcome

Simulate network loss after sending commit. Verify the program **does not automatically replay the operation**. Test `request_id` lookup, reconciliation, and idempotency workflows.

### Scenario F — External Side Effects

Insert a simulated message/email send after the SQL write step. Force the transaction to fail and retry: if the side effect fires multiple times, the design fails safety criteria. Fix with an outbox or idempotent API and re-test.

### Scenario G — Concurrency Changes Conditions

Two requests contend over the same balance/stock. After one transaction aborts, the retry attempt must re-read available stock. If stock was sufficient on the first read but insufficient on the second, the application must return **out of stock** instead of forcing an update from the stale snapshot.

Track operational metrics such as average attempts, p95/p99 transaction latency, `40001`/`40P01` frequency, timeouts, commit error rates, and requests needing reconciliation. A sudden spike in retry rate is often a signal to check indexes, lock hold durations, or contention.

## 13. Pre-Production Retry Checklist

1. **DBMS/driver:** are exact SQLStates/error codes and corresponding transaction states verified?
2. **Transaction boundary:** are all reads, checks, and writes of the business operation inside a single retryable unit?
3. **Pre-retry state:** is there proof the old transaction did not commit and was explicitly rolled back/aborted?
4. **Connections:** does each attempt start with clean transaction state and properly close `ResultSet`/`PreparedStatement`/`Connection`?
5. **External effects:** do emails, HTTP APIs, messages, files, or external systems have outbox/idempotency/compensation?
6. **Uncertain commit:** is there a unique request ID and lookup/reconciliation workflow instead of blind retries?
7. **Bounds:** are max attempts, backoff/jitter, deadlines, interruption handling, and logging/metrics in place?
8. **Verification:** have mid-transaction failures, commit failures, rollback failures, sustained conflicts, and real concurrency scenarios been tested on the target DBMS?

## Key Takeaways

- **Retrying the entire transaction** means re-running **reads, business decisions, and SQL statements** in a fresh transaction after the prior attempt ended safely.
- **`40001` and `40P01` in PostgreSQL** are common retry candidates; eligibility still depends on failure phase, rollback success, and side effects.
- **Never retry blindly after commit/connection-loss errors** when DBMS commit status is unknown; use reconciliation and idempotency.
- **Do not retry every `SQLException`**; constraint, syntax, data, or permission errors require fixing root causes.
- **Cap attempts, use backoff/jitter, and close connections before waiting** to avoid amplifying contention.
- **Reduce deadlocks and serialization failures by design** with short transactions, consistent lock ordering, conditional updates, and appropriate isolation levels.

In JDBC, safe retries start from knowing **what committed, what aborted, and whether the entire business unit can be re-executed**. Once those conditions are verified, a bounded retry loop helps applications tolerate transient conflicts while preserving data consistency.
