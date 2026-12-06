# Retrying after a timeout when the write outcome is unknown

A Java application using **JDBC** sends an `INSERT`, `UPDATE`, or `DELETE`, but times out before receiving a response. The hard question is not just "should we retry?", but **"did the database already execute and commit the previous command?"**. If the answer is unclear, retrying an operation lacking duplicate protection can deduct inventory twice, create two orders, or process a payment again.

In the **Timeouts and Cancellation** chapter, this lesson focuses on strategies for **retrying after a timeout when the write outcome is unknown** (*ambiguous/unknown write outcome*). We will distinguish `Statement`, network, and transaction timeouts; analyze `commit()`/`rollback()` boundaries; design idempotency keys and unique constraints; and implement `DataSource`, `Connection`, `PreparedStatement`, and `ResultSet` examples to **verify the outcome before deciding to retry**.

> **Core principle:** A timeout tells you about **the application or driver waiting for / receiving a response**; it does not prove that no change occurred in the DBMS. Never automatically resend a write operation with cumulative effects without idempotency or a reconciliation workflow.

## 1. Why can a timeout conceal a successful write?

Suppose an inventory service handles a request to reserve 3 units of `sku=81`:

```sql
UPDATE inventory
SET available = available - 3
WHERE sku = 81 AND available >= 3;
```

The following sequence can occur:

```mermaid
sequenceDiagram
    participant A as Java application
    participant D as JDBC driver / network
    participant B as DBMS
    A->>D: executeUpdate()
    D->>B: UPDATE inventory
    B->>B: Execute UPDATE
    B--xD: Response lost or too slow
    D-->>A: SQLException / timeout
    Note over A,B: Application does not know if UPDATE ran
    A->>D: Resend the same UPDATE?
    Note over B: If the first one committed, may deduct 3 more units
```

With `autoCommit=true`, each statement commits per JDBC/DBMS statement-completion rules. When the application hits a timeout, the change **may already have committed**, remain uncommitted, have been canceled, or still be executing on the DB. Blindly resending `UPDATE available = available - 3` can apply the same business intent twice.

With `autoCommit=false`, `executeUpdate()` returning success **does not mean committed**. The application normally gets a chance to call `rollback()` if an error occurs before commit; however, if the connection drops or `commit()` was sent and the reply never arrived, the transaction outcome can still be **unknown**.

### Classifying milestones in the write lifecycle

| Milestone | What the application knows for sure | What CANNOT be inferred |
| --- | --- | --- |
| SQL not sent yet | The DB has not been asked to run this command. | Does not apply to other side effects from earlier steps. |
| `executeUpdate()` returns row count, `autoCommit=false` | Driver reported SQL executed successfully inside transaction. | That the transaction definitely committed. |
| `executeUpdate()` throws timeout | Application did not receive normal statement result. | That the command definitely did not run or rolled back. |
| `rollback()` succeeds on uncommitted transaction | Transactional DB changes were undone. | That non-DB side effects were also undone. |
| `commit()` returns success | DBMS/driver confirmed transaction commit. | Does not guarantee external non-DB services completed. |
| `commit()` throws connection loss/timeout | Application lacks reliable commit confirmation. | That the transaction definitely succeeded or failed. |
| Error after DB committed yet before HTTP response reached client | DB wrote data, yet caller does not know the outcome. | Whether resending HTTP with a new key is safe. |

**Distinguish "write command succeeded" from "business intent applied exactly once".** A system can see SQL succeed twice and thereby violate an exactly-once ordering requirement.

## 2. Timeout types and cancellation mechanisms in JDBC

| API or situation | Primary scope | Notes on failure |
| --- | --- | --- |
| `Statement.setQueryTimeout(int seconds)` | Bounds statement execution time per driver support; `0` usually means unlimited. | On timeout, driver tries to cancel statement; cancel does not mean transaction rolled back. |
| `Statement.cancel()` | Asks driver to cancel running statement. | It is a **cancel request**; no general guarantee the DB did not partially execute or rolled back. |
| `Connection.setNetworkTimeout(Executor, int milliseconds)` | Bounds driver wait time on network operations per contract/support. | May render connection unusable; cannot determine commit outcome from network error alone. |
| Pool connection borrow timeout | How long `DataSource.getConnection()` waits when pool lacks connections. | If no connection was borrowed to start the operation, that failed borrow sent no SQL for this attempt. |
| Connect/login timeout | Time to establish DB connection. | Distinct from SQL execution timeout and commit timeout. |
| DBMS-enforced transaction/lock timeout | DBMS blocks or rejects transaction on its own limits. | SQLState and rollback semantics depend on DBMS; verify whether transaction remains valid. |
| HTTP client / API gateway timeout | Caller stops waiting for service response. | Service may keep processing and commit after client disconnected. |

`SQLTimeoutException` is a subclass of `SQLTransientException` and `SQLException`. For query timeout, the JDBC driver is expected to at least **have attempted to cancel** the statement when raising `SQLTimeoutException`. However, that **does not prove cancellation succeeded** or the entire transaction rolled back.

`SQLTransientException` indicates an error potentially recoverable on a later attempt—**not a license to retry every write operation**. Distinguish technical retriability from **business-safe repeatability**.

### Example setting timeout on PreparedStatement

```java
String sql = "UPDATE inventory "
           + "SET available = available - ? "
           + "WHERE sku = ? AND available >= ?";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setInt(1, 3);
    ps.setLong(2, 81L);
    ps.setInt(3, 3);
    ps.setQueryTimeout(5); // Seconds; enforcement scope decided by driver.

    int changed = ps.executeUpdate();
    if (changed != 1) {
        throw new SQLException("Insufficient stock");
    }
}
```

This is a method body using a caller-managed `connection`. `setQueryTimeout(5)` does not create an **overall deadline** across retries, does not bound `commit()` by default, and does not replace ending the transaction. With drivers or DBMSs lacking full support, timing and thrown exceptions may differ.

## 3. Three very different retry cases

### Case A — Operation never sent to the DB

For instance, a service fails to borrow a connection because the pool is full **before starting any SQL for this request**. That failed borrow itself wrote no data. You may retry per load policy, while avoiding infinite tight wait loops that worsen overload. Do not apply this conclusion if the request already performed other writes in earlier steps.

### Case B — Statement timeout inside an uncommitted transaction

If `autoCommit=false` and failure occurs before calling `commit()`, the application should attempt `rollback()` to end the transaction:

```java
connection.setAutoCommit(false);
try {
    performSqlWork(connection); // SQL statements; commit() NOT called yet.
} catch (SQLException failure) {
    try {
        connection.rollback();
    } catch (SQLException rollbackError) {
        failure.addSuppressed(rollbackError);
    }
    throw failure;
}
// Runs only if SQL statements succeeded.
// If commit() fails, RECONCILE; do not lump into the catch above.
connection.commit();
```

This is an **illustrative skeleton**: `performSqlWork(connection)` represents application-defined SQL, and the caller still manages connection/transaction lifecycles. The full example in section 6 handles both milestones in detail. If rollback succeeds before any commit on a genuinely transactional DBMS, uncommitted changes of that transaction are undone. If rollback also fails due to connection loss, **never claim rollback succeeded for sure**. Once `commit()` has begun, rolling back after a commit error cannot reliably determine the earlier commit's outcome.

### Case C — Commit outcome unknown

For instance, the DBMS received `COMMIT`, flushed durable logs, and confirmed internally, but the socket dropped before the driver received the reply. Java sees `SQLException`; data may still have committed.

In this case, **reconcile over a fresh connection** and reuse the same request identifier (*idempotency key*) if retrying. Never rely on `Connection.isClosed()`, `isValid()`, timeout exceptions, or old connection state to deduce whether commit succeeded or failed.

## 4. Foundation of safe retries: idempotency key

**Idempotency** in this lesson means: submitting **the same business intent** multiple times with **the same request key** must not produce duplicate corresponding write effects. The key is typically generated at request origin (client/API or job intake) and **kept unchanged across all retries**.

A strategy for deducting inventory:

1. Generate a unique `request_id` for the intent "reserve 3 units of SKU 81".
2. Within one transaction, **insert `request_id` into a table with a `PRIMARY KEY` or `UNIQUE` constraint**.
3. Only when recording the new key succeeds, execute `UPDATE inventory SET available = available - 3 ...`.
4. Commit **both the request record and the inventory change in the same transaction**.
5. On timeout, query using `request_id` against a consistent read source; if a valid record exists, the transaction already applied—do not deduct inventory a second time.
6. When retrying and hitting a duplicate key, **reconcile payload**; the same key with different `sku`/`quantity` must be treated as a conflict rather than returning fake success.

The crux is a **DBMS-enforced unique constraint**, not a pre-check `SELECT` followed by `INSERT` without a unique key. Two threads can both read "not found" and both write if the DB lacks a constraint. Once committed with the same key, a second `INSERT` cannot commit a duplicate row while the unique constraint holds.

### Illustrative schema

```sql
CREATE TABLE inventory (
    sku BIGINT PRIMARY KEY,
    available INTEGER NOT NULL CHECK (available >= 0)
);

CREATE TABLE inventory_reservations (
    request_id VARCHAR(80) PRIMARY KEY,
    sku BIGINT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    FOREIGN KEY (sku) REFERENCES inventory(sku)
);
```

The `inventory_reservations` table is not merely a log: it is the **committed transaction trace** of a reservation request. By convention in this lesson, each row is persisted only when the **same transaction** succeeded in deducting inventory. The table holds no row for a failed, rolled-back deduction.

In multi-tenant systems, idempotency keys should be **scoped per tenant/user** (e.g., composite `PRIMARY KEY (tenant_id, request_id)`) with access control enforced; never allow one customer to probe outcomes using another customer's key. You can also store a canonical payload hash, operation type, and status to detect duplicates/conflicts across workflows.

## 5. Why a post-timeout SELECT check alone is still not enough

Suppose `request_id=abc-123` was sent on connection A. Connection A is waiting on a lock or sent `COMMIT` without receiving a reply yet. Connection B runs:

```sql
SELECT sku, quantity
FROM inventory_reservations
WHERE request_id = ?;
```

If B sees a committed row with matching payload, it can confirm the write succeeded **per the transactional contract of the schema above**. If B sees no row yet, several possibilities remain:

- A has not finished its transaction yet; the row is uncommitted so B cannot see it.
- A rolled back and the operation genuinely failed.
- A committed yet B read from a **lagging read replica**, or inside a stale transaction snapshot.
- A fresh error occurred during the check.

Therefore **"no row found" does not equal "the first attempt definitely failed"**. For reconciliation, prefer querying the **primary DB or a suitably consistent source**, using a fresh read rather than reusing an old transaction snapshot. If still unseen after checking, keep status **unverified** and consider retrying only with **the same `request_id`**, bounded attempts, wait limits, and the unique constraint.

If transaction A is still running, a retry `INSERT` with the same key may **wait on a lock**, get rejected for duplicate key once A commits, or succeed if A rolls back. This is the desired protection of deduplication, though it can trigger new lock errors or timeouts; never infer from seeing `0` rows once that the key is free.

## 6. JDBC example: write operation with deduplication key and transaction

The next example creates a **transactional unit** comprising:

1. `INSERT` an `inventory_reservations` row with a unique `request_id`.
2. Conditional `UPDATE` deducting stock so it stays non-negative.
3. `commit()` both changes.

If a step before `commit` fails, attempt `rollback`. If **`commit` was already called and errored**, do not treat a subsequent rollback as proof the transaction did not execute; check the outcome using a separate connection.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;
import javax.sql.DataSource;

public final class InventoryReservationService {
    private final DataSource primaryDataSource;

    public InventoryReservationService(DataSource primaryDataSource) {
        // Must access primary DB / consistent read source for reconciliation.
        this.primaryDataSource = Objects.requireNonNull(primaryDataSource);
    }

    public enum Observation {
        APPLIED,           // Committed request observed with matching payload.
        KEY_CONFLICT,      // Same key but different payload.
        NOT_YET_CONFIRMED  // Row not seen yet; does not imply failure.
    }

    private static void validate(String requestId, long sku, int quantity) {
        if (requestId == null || requestId.isEmpty()
                || requestId.length() > 80
                || sku <= 0 || quantity <= 0) {
            throw new IllegalArgumentException("Invalid reservation request");
        }
    }

    public void reserveOnce(String requestId, long sku, int quantity)
            throws SQLException {
        validate(requestId, sku, quantity);

        // Manage transaction in example only when no framework
        // transaction manager owns the connection.
        try (Connection connection = primaryDataSource.getConnection()) {
            if (!connection.getAutoCommit()) {
                throw new SQLException(
                        "Example requires Connection initially with autoCommit=true");
            }
            connection.setAutoCommit(false);

            boolean commitAttempted = false;
            boolean transactionFinished = false;
            Throwable primaryFailure = null;
            try {
                String claimSql = "INSERT INTO inventory_reservations "
                        + "(request_id, sku, quantity) VALUES (?, ?, ?)";
                try (PreparedStatement claim =
                             connection.prepareStatement(claimSql)) {
                    claim.setString(1, requestId);
                    claim.setLong(2, sku);
                    claim.setInt(3, quantity);
                    claim.setQueryTimeout(5);
                    if (claim.executeUpdate() != 1) {
                        throw new SQLException("Failed to record request");
                    }
                }

                String stockSql = "UPDATE inventory "
                        + "SET available = available - ? "
                        + "WHERE sku = ? AND available >= ?";
                try (PreparedStatement update =
                             connection.prepareStatement(stockSql)) {
                    update.setInt(1, quantity);
                    update.setLong(2, sku);
                    update.setInt(3, quantity);
                    update.setQueryTimeout(5);
                    if (update.executeUpdate() != 1) {
                        // Insufficient stock or missing SKU;
                        // request claim row must also roll back.
                        throw new SQLException("Insufficient stock or unknown SKU");
                    }
                }

                commitAttempted = true;
                connection.commit();
                transactionFinished = true;
            } catch (SQLException | RuntimeException failure) {
                primaryFailure = failure;
                if (!commitAttempted) {
                    try {
                        connection.rollback();
                        transactionFinished = true;
                    } catch (SQLException rollbackError) {
                        failure.addSuppressed(rollbackError);
                    }
                }
                // If commit() was called and failed: outcome is uncertain.
                // Do not use rollback on this connection as proof
                // the transaction did not commit.
                throw failure;
            } finally {
                if (transactionFinished) {
                    // Do not switch to autoCommit=true if an uncertain
                    // transaction remains: switching may commit implicitly.
                    try {
                        connection.setAutoCommit(true);
                    } catch (SQLException resetError) {
                        if (primaryFailure != null) {
                            primaryFailure.addSuppressed(resetError);
                        } else {
                            throw resetError;
                        }
                    }
                }
                // Connection.close() runs per pool/driver contract;
                // production needs eviction/reset policy for broken connections.
            }
        }
    }

    public Observation observe(String requestId, long sku, int quantity)
            throws SQLException {
        validate(requestId, sku, quantity);
        String sql = "SELECT sku, quantity "
                   + "FROM inventory_reservations WHERE request_id = ?";

        // Borrow fresh connection to primary; do not reuse stale snapshot.
        try (Connection connection = primaryDataSource.getConnection()) {
            if (!connection.getAutoCommit()) {
                throw new SQLException(
                        "Reconciliation requires a fresh read with autoCommit=true");
            }
            try (PreparedStatement ps = connection.prepareStatement(sql)) {
                ps.setString(1, requestId);
                ps.setQueryTimeout(5);
                try (ResultSet rs = ps.executeQuery()) {
                    if (!rs.next()) {
                        return Observation.NOT_YET_CONFIRMED;
                    }
                    if (rs.getLong("sku") != sku
                            || rs.getInt("quantity") != quantity) {
                        return Observation.KEY_CONFLICT;
                    }
                    return Observation.APPLIED;
                }
            }
        }
    }
}
```

### Usage and post-error decision

```java
InventoryReservationService service =
        new InventoryReservationService(primaryDataSource);

String requestId = "reserve-2026-001"; // Keep unchanged across retries.
long sku = 81L;
int quantity = 3;

try {
    service.reserveOnce(requestId, sku, quantity);
    System.out.println("Reservation confirmed in DB");
} catch (SQLException failure) {
    // Illustrative handling branch; does not retry automatically.
    InventoryReservationService.Observation seen;
    try {
        seen = service.observe(requestId, sku, quantity);
    } catch (SQLException checkFailure) {
        failure.addSuppressed(checkFailure);
        throw failure; // Unverified; do not treat as failed.
    }

    switch (seen) {
        case APPLIED:
            System.out.println("Previous attempt committed; do not write again");
            break;
        case KEY_CONFLICT:
            throw new IllegalStateException(
                    "Idempotency key already used for different payload", failure);
        case NOT_YET_CONFIRMED:
            // Do not conclude rolled back or never executed.
            // Return unverified status or retry SAME key with backoff,
            // attempt cap, after error classification and DB load check.
            throw failure;
    }
}
```

**This is a JDBC illustration, not a complete retry engine.** `NOT_YET_CONFIRMED` must be handled by the orchestration layer per business policy; failures during `observe()` must also be preserved and return an unverified status rather than turning into "unwritten". The code assumes `inventory` and `inventory_reservations` match the schema above in a transactional DBMS.

**Safety properties of this design:**

1. **`request_id` is inserted before deducting stock inside the same transaction.** If the key already committed, a rerun cannot reach `UPDATE inventory`; the DBMS enforces this via `PRIMARY KEY`.
2. If `UPDATE` returns `0`, the code rolls back **both the key and any stock changes**. The sample treats this as a business error ("insufficient stock/unknown SKU"); in real applications, distinguish it from timeout/transient errors with a dedicated business exception.
3. `commitAttempted` separates errors **before commit** from errors **after calling commit**. `commit()` throwing must not be treated as certain rollback, even if the connection closed or network dropped.
4. `observe()` confirms `APPLIED` only when the committed row appears and `sku`/`quantity` **match exactly**. Reusing a request key with a different payload must be rejected.
5. If `INSERT` on a retry hits a duplicate key, the retry's transaction must end/roll back; **then** look up by key to reconcile. `reserveOnce()` already rolls back when failure happens before `commit`.
6. Connection pool `close()` **is not proof of successful rollback**. Configure/test the pool to roll back or discard untrustworthy connections, especially after network/commit failures.

With unique-key transactions, a concurrent retry while the prior transaction is still uncommitted may **block on a lock**, time out again, or hit a unique violation once the first transaction commits. Use jittered backoff, concurrency caps, and avoid holding connections while waiting.

## 7. Bounded retry policy with reconciliation

A service-level algorithm can be described as:

```text
Input: fixed requestId + canonical payload
limits: max attempts / overall deadline / jittered backoff

Each attempt:
    try JDBC transaction with same requestId and same payload
    if commit confirmed → succeed
    if deterministic business error → reject per business contract
    if SQL/timeout error or uncertain commit:
        re-read via fresh Connection to primary
        if key exists with matching payload → confirm already applied
        if key exists with different payload → return conflict error
        if not seen / unreadable:
            do not assume rolled back
            if error is retriable and budget remains:
                return Connection, sleep backoff, retry SAME key
            else:
                return "unverified" status, queue reconciliation
```

Key rules:

| Rule | Reason |
| --- | --- |
| **One key per business intent** | Never generate a new key per retry, as that bypasses deduplication. |
| **Keep payload unchanged** | One key with two different payloads is not the same request. |
| **DB `UNIQUE`/`PRIMARY KEY` constraint** | A pre-check `SELECT` cannot prevent race conditions. |
| **Retain idempotency keys long enough** | Purging dedup rows before the retry window closes allows old requests to apply again. |
| **Never reuse a connection with uncertain transaction error** | Session, transaction, or network state may be untrustworthy. |
| **Read from primary/consistent source** | Lagging read replicas can hide committed writes. |
| **Cap attempts and overall deadline** | Infinite retries increase contention, lock waits, pool exhaustion, and DB load. |
| **Backoff outside transactions/Connections** | Do not occupy a connection while sleeping before retry. |
| **Classify errors and recoverability** | Deterministic data violations, auth errors, or bad SQL will not heal on retry. |
| **Do not rely solely on `SQLTransientException`** | "Retriable" at driver level does not mean business side effects may repeat. |
| **Record investigative metadata** | Correlation ID, request ID, SQLState, vendor code, commit milestone, and reconciliation status are more useful than sensitive SQL logs. |

Situations suited for conditional retry include transient connection failures, deadlocks/serialization failures **once the prior transaction is confirmed rolled back**, or uncertain commits when operations are idempotent. Never auto-retry `NOT NULL`/foreign-key errors, key reuse with altered payload, or business errors like "insufficient stock" without new state/intent.

When retrying a transaction due to serialization failure, retry **the entire transaction** with revalidated inputs, not merely the last SQL statement in a broken transaction. On uncertain commits, **reconcile first**; the idempotency key still protects even if the re-read missed a row because the earlier transaction is still running.

## 8. How do auto-commit and batches complicate this?

### When autoCommit=true

`PreparedStatement.executeUpdate()` can create an automatic commit boundary per statement. If a timeout occurs after the DB applied and committed yet before Java received the reply, a subsequent `rollback()` **cannot undo an already-committed transaction**. Therefore, never use `autoCommit=true` for flows needing multiple SQL calls and an idempotency key combined into one atomic write.

### When autoCommit=false

You control the `commit()` boundary more clearly:

```java
connection.setAutoCommit(false);
// INSERT request_id and UPDATE business data in the same transaction.
// Verify row counts reported by executeUpdate().
connection.commit();
```

Yet **connection loss during `commit`** remains an indeterminate state. Using `setAutoCommit(false)` does not eliminate all timeouts; it enables building a sound transactional and reconciliation design.

### When using executeBatch()

`BatchUpdateException.getUpdateCounts()` reports per-command results from the driver, including `Statement.SUCCESS_NO_INFO` and `Statement.EXECUTE_FAILED` where applicable. **The counts array does not prove which commands were committed.** If multiple batches run inside one uncommitted transaction, rollback can usually undo the whole batch; if each batch commits separately, retries require checkpoints and idempotency keys per chunk or per row depending on business logic.

## 9. Avoiding duplicate side effects outside the database

Suppose a transaction writes an order and then the application **sends an email**, **calls a payment gateway**, or **publishes an event**. Even with an idempotency key in the orders table, a DB transaction **cannot wrap** an already-sent HTTP call or email. Resending after a timeout can trigger external side effects twice.

Two commonly considered designs:

- **Transactional outbox:** inside the same DB transaction, persist business data and an `outbox` row with a unique event key. A worker reads committed events and dispatches them externally. The worker can still resend on lost responses, so receivers need deduplication/idempotency or duplicate-safe handling.
- **Target-system idempotency:** if the payment API supports an `Idempotency-Key`, reuse **the same key** across all retries of the same payment. Check the provider's contract for key storage, retention window, payload comparison, and in-flight request handling; do not assume all services offer identical guarantees.

Resending an `UPDATE status='PAID'` might produce the same final value, yet triggers, logs, notifications, or other actions can still repeat. Thus **"SQL looks idempotent" does not mean the whole workflow is idempotent**.

## 10. Testing different failure timings

To verify safe retries, test with the **exact DBMS, driver, and pool** your system uses. Do not simulate failures merely by guessing `Thread.sleep()` suffices; use fault-injection tools, test network proxies, controlled lock blocking, and explicit synchronization points.

| Failure timing | What to verify |
| --- | --- |
| Timeout waiting to borrow connection, no SQL sent | No DB mutation from unstarted operation; proper backpressure/retry policy. |
| Timeout while `INSERT request_id` has not returned | Rollback attempted, no half-transaction committed; retry with same key does not duplicate effect. |
| Timeout while `UPDATE inventory` waits on lock | SQLState/lock timeout handled properly, rollback before reusing connection. |
| Connection lost **before** `commit` and rollback fails | Rollback not marked certain; reconcile and verify pool evicts broken connection. |
| DB committed yet `commit` reply lost | Re-read key confirms `APPLIED`, stock not deducted twice. |
| Retry while first transaction is still running | Unique constraint prevents both transactions from committing the same key; no infinite wait. |
| Same key with different payload | Reports `KEY_CONFLICT`, never returns fake success. |
| Re-read hits lagging replica | Missing row is not treated as uncommitted; reconcile via primary/consistent source. |
| Retries exhaust budget | Returns unverified status and persists reconciliation info, stops generating unbounded load. |
| DB commit succeeded, outbound event timed out | Outbox and receiver idempotency prevent duplicate side effects. |

### Observability and operations

Measure **timeout counts by type**, connection errors, rollback successes/failures, uncertain commits, reconciliations yielding `APPLIED`, key conflicts, retry rate, and end-to-end latency until confirmation. Never write full payment card numbers, tokens, sensitive content, or parameter-interpolated SQL to logs.

When `commit()` or network I/O cannot be confirmed, **do not return that connection to serve new requests if state is untrustworthy**. Physical connection eviction/recreation depends on the pool/driver library; verify it experimentally rather than trusting `close()` as rollback confirmation.

## 11. Typical mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Catching `SQLTimeoutException` and rerunning `UPDATE balance=balance-?` with a new key. | Can double-deduct funds/stock if first attempt committed. | Reuse old key, enforce unique constraint, and reconcile. |
| Treating `Statement.cancel()` as proof nothing was written. | Cancel may arrive late, fail, or leave transaction unrolled back. | Verify transaction and outcome via DB. |
| Assuming `executeUpdate() == 1` means committed. | Confuses statement result with transaction outcome. | Confirm only after successful `commit()` or reconciling committed data. |
| On `commit()` error, calling `rollback()` and retrying immediately. | Rollback does not prove the earlier commit did not occur. | Reconcile by key; never reuse connection of unknown state. |
| `SELECT` misses the key, so code generates a **new key**. | Old transaction may still be running; two write intents can both commit. | Retry same key under unique constraint. |
| Using only `SELECT WHERE request_id=?` before `INSERT`. | Race condition between two concurrent requests. | Enforce `PRIMARY KEY`/`UNIQUE` in DB. |
| Using a read replica to decide immediate retry. | Replication lag hides committed changes. | Read primary/consistent source for reconciliation. |
| Reusing the same key without checking payload. | Returns result of a different request or hides client bugs. | Compare payload/tenant/operation type. |
| Retrying without cap on an open connection. | Exhausts pool, lengthens transactions, increases contention. | Back off outside Connection, with time/attempt bounds. |
| Believing JDBC transactions wrap email/external APIs. | Side effects can execute twice. | Outbox and target-system idempotency. |

## 12. Practice exercise

A JDBC service receives a request to **deduct 2 units** of `sku=50`. The client sends `request_id='R-777'`; the service opens a transaction, inserts the request ID into a unique table, and deducts stock. When calling `commit()`, the network drops. The client times out and resends.

1. Why can you not conclude the first attempt failed just because `commit()` threw `SQLException`?
2. Should the client resend `request_id='R-777'` or generate a new key? Why?
3. A fresh connection reads `R-777` with `sku=50` and `quantity=2`. Should it run another `UPDATE inventory SET available = available - 2`?
4. The fresh connection **does not see** `R-777` yet. Can you conclude for certain the old transaction rolled back? What could happen if the old transaction is still waiting?
5. If it reads `R-777` with `quantity=3`, what response makes sense?
6. If the first attempt already sent a confirmation email **outside the transaction** before losing the response, is inventory-table idempotency enough to prevent sending the email twice?

**Guided answers:**

1. The DB may have committed while the response was lost in transit; a Java exception is not enough to infer durable transaction state.
2. Use the **same `R-777`** because it represents the same business intent. A new key loses duplicate protection.
3. No. A committed record with matching payload is the confirmed trace of the operation in this transactional design; return the existing success result.
4. No. The prior transaction may not have committed yet or the read connection may lack consistency; retrying with the same key may wait, hit the unique constraint, or succeed if the prior transaction rolls back.
5. Report an **idempotency key conflict**; do not treat two differing payloads as the same request.
6. No. You need an outbox and/or idempotency/deduplication at the email sender/receiver per system contract.

**Key takeaway:** **A timeout does not mean rollback.** Distinguish statement, network, and commit timeouts; bound JDBC transactions properly; persist an **idempotency key** alongside business changes under `UNIQUE`/`PRIMARY KEY`; when outcome is unclear, **reconcile over a fresh connection to a consistent source** before considering retrying **the same key**, with backoff and limits. A check finding no row does not prove the old operation definitely failed, and DB transactions do not automatically wrap external side effects.
