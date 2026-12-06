# Keeping Transactions Short to Reduce Connection Hold Time and Locking

In Java applications using **JDBC**, a transaction turns multiple SQL statements into a single unit of work: **either all confirmed (`commit`) or all discarded (`rollback`)**. However, a transaction that is correct in terms of atomicity can still cause bottlenecks if the application holds it open for too long. Every wait on an external service, data-processing step, or user action while a transaction is open can prolong how long a connection is held from `DataSource` and how long the database holds certain locks.

This lesson belongs to the **Basic Transactions** chapter of JDBC. The goal is to learn how to set transaction boundaries narrow enough for efficient relational database access, while still protecting the consistency of CRUD operations, parameterized SQL, and business rules requiring atomicity.

## 1. Distinguishing connection hold time, transaction duration, and locking

The following three intervals are related but **do not completely overlap**:

| Duration | Start and end | Primary impact |
| --- | --- | --- |
| **Connection hold** | From obtaining `Connection` via `DataSource.getConnection()` until `close()` (with a pool: returning connection to the pool). | Connection is busy; other requests may have to wait for the pool to grant a connection. |
| **Open transaction** | From when the database begins processing work for the transaction until `commit` or `rollback`. JDBC uses `setAutoCommit(false)` to group statements into manual confirmation mode. | Changes are unconfirmed; may hold locks, row versions, or other resources depending on the DBMS. |
| **Lock hold** | From when an operation acquires a lock until it is released per DBMS rules and isolation level. | Other transactions may block when accessing conflicting resources. |

**Example:** a request borrows a connection, updates inventory in 20 ms, makes a 2-second HTTP call to a partner, and only then calls `commit`. The database work is very fast, yet the connection was occupied for over 2 seconds; locks acquired by the `UPDATE` may also be held until the transaction ends. Whether and when each lock type is acquired and released depends on the DBMS, operation type, and isolation level; do not assume every `SELECT` holds write locks until `commit`.

When `autoCommit` is enabled (usually the JDBC default), each statement is confirmed according to JDBC completion rules; for queries producing a `ResultSet`, closing/exhausting the results can affect completion timing. When `autoCommit` is disabled, the application is responsible for ending the transaction. **Calling `setAutoCommit(false)` alone does not mean every DBMS immediately acquires locks**: locks are usually acquired when specific statements execute.

### An illustration of serving capacity

Suppose a pool has 10 connections, every request must hold one connection, and there are no other resource bottlenecks:

| Average connection hold time | Theoretical maximum capacity limited by pool alone |
| --- | ---: |
| 2 seconds/request | About 5 requests/second |
| 100 milliseconds/request | About 100 requests/second |

This is an **illustration**, not a throughput guarantee: CPU, SQL latency, actual pool behavior, locks, and concurrent arrival patterns also affect outcomes. The key point is: **pool wait times can be reduced even without reducing SQL count**, simply by returning connections sooner.

## 2. Principle for placing transaction boundaries

**Start the transaction right next to the work needing atomicity; end it immediately after that work completes or fails.** Perform steps that do not need to be inside the transaction outside this window.

```mermaid
flowchart TD
    A[Receive request] --> B[Validate data and prepare calculations]
    B --> C[Perform independent non-DB work]
    C --> D[Obtain Connection from DataSource]
    D --> E[setAutoCommit false]
    E --> F[Run SQL requiring atomicity]
    F --> G{All succeeded?}
    G -->|Yes| H[commit]
    G -->|No| I[rollback]
    H --> J[Close Connection / return to pool]
    I --> J
    J --> K[Respond; handle post-transaction work appropriately]
```

Before acquiring a `Connection`, you can validate data formats, check authorization using already available information, perform pure Java calculations, and prepare parameters. Inside the transaction, keep only the reads/writes that **must observe the same state or must succeed together**. Right after `commit`/`rollback`, close the connection to release resources. Distinguish the nature of each step: never push a read or check that depends on contended data outside the transaction if doing so breaks business rules.

**Do not hold a transaction open while:**

- Calling REST APIs, payment gateways, email systems, or remote filesystems.
- Waiting for user confirmation, waiting on queues, calling `sleep`, or retrying an external service.
- Processing large reports, generating PDFs, compressing files, or performing pure-Java data transformations.
- Streaming and writing a very large `ResultSet` at the user's download speed.

A request may require those steps, but the workflow should be designed so they do not prolong the JDBC transaction. For instance, if a reliable notification is required after writing data, save an **outbox record** in the same transaction and send the notification via a separate process after `commit`. Calling an external service before/after a transaction does not create atomicity between two systems; multi-system workflows need dedicated mechanisms such as idempotency, outbox, or compensation.

## 3. JDBC example: money transfer in a short transaction

Suppose the relational database has an illustrative accounts table:

```sql
CREATE TABLE accounts (
    id BIGINT PRIMARY KEY,
    balance DECIMAL(19, 2) NOT NULL CHECK (balance >= 0)
);
```

Requirement: deduct money from the source account and add the exact same amount to the destination account. If one operation fails, both changes must be discarded. That is the atomic portion; validating that the amount is valid can happen **before borrowing a connection**. The example below uses `DataSource`, `PreparedStatement`, `BigDecimal`, `commit`, `rollback`, and `try-with-resources`.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.Objects;
import javax.sql.DataSource;

public final class TransferService {
    private final DataSource dataSource;

    public TransferService(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public void transfer(long fromId, long toId, BigDecimal requested)
            throws SQLException {
        // No connection needed to validate DB-independent conditions.
        if (fromId == toId || requested == null || requested.signum() <= 0) {
            throw new IllegalArgumentException("Invalid transfer details");
        }
        BigDecimal amount = requested.setScale(2, RoundingMode.UNNECESSARY);

        // Borrow connection close to the SQL execution point.
        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);
            try {
                debit(connection, fromId, amount);
                credit(connection, toId, amount);
                connection.commit(); // Confirm right after the last operation.
            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        } // close(): returns connection to pool if DataSource is pooled.
    }

    private static void debit(Connection connection, long id, BigDecimal amount)
            throws SQLException {
        String sql = "UPDATE accounts SET balance = balance - ? "
                   + "WHERE id = ? AND balance >= ?";
        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setBigDecimal(1, amount);
            statement.setLong(2, id);
            statement.setBigDecimal(3, amount);
            if (statement.executeUpdate() != 1) {
                throw new SQLException("Source account missing or insufficient balance");
            }
        }
    }

    private static void credit(Connection connection, long id, BigDecimal amount)
            throws SQLException {
        String sql = "UPDATE accounts SET balance = balance + ? WHERE id = ?";
        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setBigDecimal(1, amount);
            statement.setLong(2, id);
            if (statement.executeUpdate() != 1) {
                throw new SQLException("Destination account missing");
            }
        }
    }
}
```

In the example:

1. `BigDecimal` and `setScale(2, RoundingMode.UNNECESSARY)` verify the amount has at most two decimal places **before** acquiring a connection. `PreparedStatement` passes values via `?` parameters, avoiding concatenating SQL from input.
2. `UPDATE ... WHERE balance >= ?` embeds the sufficient-funds check directly in the update statement. This avoids the pattern of **reading balance first and then updating without concurrency protection**. The `CHECK` constraint, if supported and enforced by the DBMS, serves as an extra layer of protection.
3. Both `UPDATE` statements use the **same `Connection`** in one transaction. If affected row counts are wrong, the code throws an error, calls `rollback`, and avoids a partial transfer.
4. `commit` is called immediately after updates finish; there is no HTTP, `sleep`, file I/O, or user wait in between. `try-with-resources` closes each `PreparedStatement` and the connection even when an error occurs.
5. If `rollback` also fails, the rollback error is attached to the original error via `addSuppressed` so the first cause is not hidden.

**Limitations of the example:** this is teaching code for transaction boundaries, not a complete payment system. Bidirectional transfers between the same two accounts can still cause **deadlocks** when two transactions lock rows in opposite orders. In production systems, consider acquiring locks in a fixed ID order, bounded retry policies, and idempotency control. An error during `commit` due to network loss can leave the **commit outcome unclear**; do not automatically assume rollback succeeded or blindly retry the transfer. Real money-transfer operations also require currency management, ledgers, auditing, and additional rules.

### Why must both SQL statements remain in one transaction?

If `debit` and `credit` used two connections with `autoCommit` enabled, the debit could be confirmed before the credit failed. Conversely, both statements inside one JDBC transaction establish an atomic boundary. Shortening a transaction **does not mean splitting SQL statements that must succeed together** into independent transactions.

## 4. Identifying patterns that prolong transactions

### Pattern 1: Making HTTP calls between SQL statements

```text
Bottleneck-prone flow:
  getConnection -> setAutoCommit(false) -> UPDATE
  -> HTTP call (waits 2 seconds) -> UPDATE -> commit -> close

Better-bounded flow when business rules permit:
  prepare data / call independent service
  -> getConnection -> setAutoCommit(false)
  -> UPDATE -> UPDATE -> commit -> close
  -> post-transaction work
```

Moving the HTTP step outside is valid only when it does not break consistency requirements. For example, if charging via an external gateway and saving the internal result are both needed, two systems cannot be made atomic by a single JDBC transaction alone. Design business states, request keys/idempotency, and error recovery instead of holding a connection open across network calls.

### Pattern 2: Reading large datasets and processing row-by-row inside a transaction

```java
// Anti-pattern sketch: iterating many rows and doing slow work before commit.
connection.setAutoCommit(false);
try (PreparedStatement ps = connection.prepareStatement("SELECT ...");
     java.sql.ResultSet rs = ps.executeQuery()) {
    while (rs.next()) {
        // Heavy processing or network streaming here prolongs connection usage.
    }
}
connection.commit();
```

For read-only tasks, consider limiting row volume, keyset/stable pagination, batch processing, and closing `ResultSet`/`Statement` early. For processing needing a consistent snapshot, splitting into multiple reads can alter semantics; decide based on isolation and correctness requirements. **Pagination** reduces connection hold time per batch, but does not guarantee a unified snapshot across pages while data is changing.

### Pattern 3: Borrowing a connection too early, returning it too late

```text
Poor timing placement:
  getConnection -> validate -> buildReport -> SQL -> commit -> renderResponse -> close

Better:
  validate -> buildInputs -> getConnection -> SQL -> commit -> close
  -> renderResponse
```

Even after `commit`, holding the `Connection` while building JSON, sending the response, or generating a report still ties up a pool slot. In JDBC, calling `close()` on a pooled connection typically **returns the connection to the pool**, rather than closing the physical connection; an unpooled `DataSource` may close the actual connection.

### Pattern 4: A single transaction processing too many records

Putting 100,000 updates into one transaction can hold locks and resources for a long time even when using `executeBatch()`. Batching reduces round trips between the application and the database, **without automatically reducing transaction duration**. If records are independent, you can split them into small batches, committing each batch while recording progress and ensuring safe re-execution. If all records strictly must succeed or fail together, splitting transactions breaks that requirement; in that case, reconsider the business design or update strategy.

## 5. Wait times, locks, and isolation levels

Shortening transactions typically shrinks the contention window, though it cannot eliminate every conflict:

- **Write locks:** `UPDATE`/`DELETE` can hold locks on affected rows until the transaction ends. A transaction holding locks for a long time forces other transactions to wait, even if the SQL statement itself took only a few milliseconds.
- **`SELECT ... FOR UPDATE`:** used to lock rows prior to updating in many DBMSs. When used, finish the update quickly and `commit`/`rollback` promptly. Exact syntax and behavior depend on the DBMS.
- **Isolation levels:** `READ COMMITTED`, `REPEATABLE READ`, and `SERIALIZABLE` offer different protection guarantees and contention profiles across DBMSs. Do not lower the isolation level solely to reduce locking if the business requires stronger protection.
- **Deadlocks:** short transactions reduce exposure time, but deadlocks can still occur. Access records in a consistent order, use appropriate indexes, and build a bounded **full-transaction** retry mechanism for retryable errors.
- **Slow SQL statements:** if time is spent primarily inside a single query due to missing indexes, scanning too many rows, or waiting on locks, shifting Java boundaries is not enough; inspect execution plans and data access strategies.

Illustration of two requests modifying the same account:

```text
Transaction A: UPDATE account #7 ───── wait on HTTP ───── COMMIT
Transaction B:                   UPDATE account #7 (may have to wait for A)

Transaction A: UPDATE account #7 ─ COMMIT
Transaction B:                              UPDATE account #7 (waits less)
```

When locks are acquired/released in the diagram is illustrative; DBMSs vary in how they handle read queries, isolation levels, and concurrency mechanisms.

## 6. Timeouts cap excessive waits, but do not replace design

In JDBC, per-statement timeouts can be configured when supported by the driver:

```java
try (PreparedStatement statement = connection.prepareStatement(
        "UPDATE orders SET status = ? WHERE id = ?")) {
    statement.setQueryTimeout(3); // seconds; effect depends on driver/DBMS.
    statement.setString(1, "PAID");
    statement.setLong(2, orderId);
    statement.executeUpdate();
}
```

Distinguish the types of limits:

| Limit | Controls | Note |
| --- | --- | --- |
| **Pool acquisition timeout** (per pool library) | How long a request waits for an idle connection. | Does not shorten a transaction currently holding a connection. |
| `Statement.setQueryTimeout(seconds)` | Execution time of a single statement invocation, if supported by the driver. | Not a timeout for the entire transaction; on statement failure you still must finish the transaction. |
| **Lock timeout / transaction timeout** (per DBMS or infrastructure) | Lock wait time or transaction lifetime. | Configuration/cancellation behavior varies by DBMS; can fail the transaction and require rollback. |

A timeout occurring mid-transaction **does not automatically guarantee all prior changes were rolled back** the way the application expects. Catch the error, `rollback` when appropriate, close the connection, and handle potential indeterminate state after connection/`commit` failures. For retryable errors (such as deadlocks or serialization failures), retry **the entire unit of work** only after identifying the error type and operation safety; each attempt requires a new connection/transaction and a retry cap.

## 7. Measuring exactly where a transaction is prolonged

Do not look solely at HTTP response time and blame everything on SQL. At minimum, distinguish:

1. **Pool wait time:** from before `DataSource.getConnection()` until the method returns.
2. **Connection hold time:** from acquiring `Connection` until after `close()`.
3. **Transaction duration:** from starting the transaction's SQL work until `commit`/`rollback` completes; it can be measured more broadly from `setAutoCommit(false)` to completion, keeping in mind that is an application-side measurement.
4. **SQL and lock-wait time:** record per-statement durations, timeouts, deadlocks, or lock waits using driver and DBMS observability.

On the pool side, monitor active connections, idle connections, and waiting requests. On the DBMS side, look for long-running transactions, lock-waiting transactions, and slow queries. For instance, PostgreSQL has an `idle in transaction` state indicating a session inside a transaction that is currently not executing a statement; equivalents in other DBMSs will differ. Track p95/p99 in addition to averages because a small number of very long transactions can exhaust the pool during peak traffic.

For each optimization change, compare before and after under comparable load: connection hold time, transaction duration, lock wait time, error rate, and completed requests. If moving logic out of the transaction breaks consistency, it is not a valid optimization no matter how nice the performance metrics look.

## 8. Technical pitfalls when ending JDBC transactions

| Situation | Proper handling |
| --- | --- |
| Disabling `autoCommit` but forgetting `commit` or `rollback`. | Always have both success and failure branches; ensure `close()` via `try-with-resources`. |
| Exception occurs after the first `UPDATE`. | `rollback` before leaving the operation block, preserving the original exception and any rollback info. |
| Using two `Connection`s for two SQL statements that must be atomic. | Run those SQL statements on the **same connection, same transaction**. |
| Calling `setAutoCommit(true)` in `finally` before rolling back. | Avoid: per JDBC contract, changing from `false` to `true` while a transaction remains may **confirm the transaction**. End explicitly with `commit` or `rollback` first. |
| Trusting `close()` to roll back identically across all drivers/pools. | Explicitly `rollback` on error. Pools often reset connection state on return, but do not rely on that as a business guarantee. |
| `commit()` throws a network error, immediately re-running a transaction with external effects. | Commit outcome may be indeterminate. Use an operation identifier, status check, and idempotency before retrying. |
| Leaving `ResultSet`/`PreparedStatement` open when no longer used. | Close with `try-with-resources`, especially with streaming/cursor queries. |

**Remember:** A transaction should contain only the exact steps that must be kept consistent by the database. `commit`/`rollback` right after the final step, and return the `Connection` to `DataSource` as soon as possible. Every shortening technique must preserve business correctness; when transactions remain slow, measure connection wait, SQL, and lock times to find the real cause.

## 9. Scenario self-check

An order-placement API performs: input format validation (5 ms), calling a shipping-fee service (700 ms), deducting inventory quantity (15 ms), creating the order record (12 ms), building a confirmation email (200 ms), then `commit`.

Answer for yourself:

1. Which step should move before borrowing a connection? Which step should run after returning the connection?
2. Why should the two SQL statements—updating inventory and creating the order—still stay together in one transaction?
3. If two order requests compete for the last remaining item, is shortening the transaction alone enough to prevent overselling? Which update condition or locking mechanism is still needed?

**Hint:** input format validation and shipping-fee calculation can happen before acquiring a connection if they do not depend on in-transaction data; building and sending the email should run after commit, or use an outbox if reliable delivery is required. Both inventory and order operations must be atomic. For inventory, a conditional update like `UPDATE ... SET quantity = quantity - ? WHERE id = ? AND quantity >= ?` is typically needed, checking the updated row count and rolling back if stock is insufficient. A complete design must also account for network errors, duplicate requests, and consistency with external services.
