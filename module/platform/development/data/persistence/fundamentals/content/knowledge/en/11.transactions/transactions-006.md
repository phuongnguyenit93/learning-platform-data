# Transaction Boundaries and Connection Ownership

In the **Transactions** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module, two crucial decisions in the persistence layer are: **which code determines when a transaction starts and ends**, and **which code is responsible for acquiring, using, and returning the database connection**. If these two responsibilities are unclear, a repository may `commit` too early, a lower layer may close an upper layer's connection, or two SQL statements thought to share a transaction may execute on two different connections.

When building Java applications, transaction boundaries directly relate to service/repository design, data consistency, concurrency control, isolation, connection failures, and performance. This lesson uses a **money transfer between two accounts in the same database** to explain the concepts; the same principles apply when placing orders, updating inventory, writing invoices, and updating multiple related tables.

## 1. Distinguishing Transactions, Connections, and Business Scope

| Concept | Meaning | Example |
| --- | --- | --- |
| **Business operation** | Work the application needs to complete | Transferring 100,000 VND from A to B |
| **DB transaction** | Group of operations processed by the DB with one `commit` or `rollback` decision | Debiting A and crediting B both succeed or both abort |
| **Connection** (connection/session) | Communication session with the DB, represented in JDBC by `java.sql.Connection` | The connection executing the two `UPDATE` statements |
| **Transaction boundary** | The start and end points of a transactional unit | Service method `transfer(...)` |
| **Connection ownership** | Responsibility for acquiring, managing state, and returning/closing the connection | Service or transaction manager |
| **Connection pool** | Component issuing logical connections, managing and reusing physical connections | `DataSource.getConnection()` and `Connection.close()` |

In ordinary JDBC, **a local DB transaction is tied to a single connection**. SQL statements that must commit or roll back together must join the same **transaction context** and use the corresponding connection. Two repositories using the same database URL while calling `getConnection()` independently do not automatically form a shared transaction.

A DB transaction scope does not need to span an entire HTTP request. A request may authenticate, call an external API, access the DB, and build a response; only the DB steps that must preserve consistency together belong inside the transaction. Conversely, a business operation spanning two independent databases or services cannot typically achieve atomicity with a single local JDBC transaction alone.

### 1.1. Relation to ACID

- **Atomicity:** changes inside the transaction are committed or rolled back as a single unit.
- **Consistency:** constraints and data invariants must be preserved. The database helps, yet the application must still design valid business rules.
- **Isolation:** determines how a transaction sees and is affected by concurrent transactions.
- **Durability:** after the database confirms a successful commit, changes are persisted durably per the DBMS's guarantees and configuration.

A DB `rollback` **does not** undo an email already sent or an external payment already completed. Having a transaction also does not fix a "read balance then overwrite" algorithm that breaks under concurrent updates; proper isolation and update patterns are still required.

## 2. Where Should the Transaction Boundary Be Placed?

The **service/use-case** layer is usually the right place to decide the transaction boundary because it knows which steps make up a business operation. A repository knows how to read/write data but usually does not know whether the entire business operation is complete.

```mermaid
flowchart TD
    A["Money transfer request A → B"] --> B["TransferService owns transaction boundary"]
    B --> C["Borrow one Connection from DataSource"]
    C --> D["setAutoCommit(false)"]
    D --> E["Repository debits A on this Connection"]
    E --> F["Repository credits B on this Connection"]
    F --> G{"All steps succeeded?"}
    G -->|Yes| H["commit"]
    G -->|No| I["rollback"]
    H --> J["close: return connection to pool"]
    I --> J
```

A simple rule is that **whichever component creates the lifetime scope of a resource ends that scope**:

| Component | Responsibility |
| --- | --- |
| Service managing JDBC manually | Borrow `Connection`, begin transaction, call repositories, commit/roll back, and return the connection |
| Repository receiving `Connection` from caller | Run SQL; close `PreparedStatement`/`ResultSet` it created; never commit, roll back, or close the passed-in connection |
| Repository running a standalone operation without a caller's transaction | If it borrows its own connection, close it itself; accept that this connection/transaction is independent |
| Spring's `PlatformTransactionManager` | Coordinates transactions, connections/EntityManager, and cleanup on behalf of business code |
| Connection pool | Manages physical connections, issuing and reclaiming logical connections per configuration |

Never store an active `Connection` as a shared field in a singleton or share it across multiple threads writing concurrently: it holds session and transaction state and cannot be assumed thread-safe for concurrent use.

## 3. `autoCommit` in JDBC

JDBC connections normally have `autoCommit = true` by default. Each SQL statement is then executed and completed as its own transaction unit; the exact completion point may depend on statement type and result-set lifecycle.

```java
try (Connection c = dataSource.getConnection()) {
    debitAccount(c, fromId, amount);
    creditAccount(c, toId, amount);
}
```

If `autoCommit` is enabled, the debit statement may already have committed before the credit statement fails. Sharing a connection in the snippet above is **still insufficient** to guarantee atomicity of both statements without controlling the transaction.

```java
connection.setAutoCommit(false);
// Execute the SQL statements that must be atomic on the same connection.
connection.commit();  // Or rollback() on failure.
```

Understand clearly:

1. `setAutoCommit(false)` changes the transaction mode. The database may start the actual transaction when the first SQL statement executes.
2. After `commit()` or `rollback()`, if `autoCommit` remains `false`, subsequent SQL statements on the connection may enter **a new transaction**.
3. Calling `setAutoCommit(true)` while a transaction is still unfinished can **commit** that transaction per JDBC rules. Never use it as unconditional cleanup after rollback fails.
4. A pool may configure `autoCommit`, isolation, and custom reset mechanics. Know the exact connection-state contract that `DataSource` provides to the application.

## 4. JDBC Example: Transferring Money Using One Connection

Suppose the database has the table:

```sql
CREATE TABLE accounts (
    id BIGINT PRIMARY KEY,
    balance NUMERIC(18, 2) NOT NULL CHECK (balance >= 0)
);
```

A transfer needs to debit the sender's balance and credit the receiver's balance. If the sender lacks funds or the receiver does not exist, all changes must be discarded. The following Java example uses a `DataSource` providing a connection for a **local JDBC transaction**.

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class TransferService {
    private final DataSource dataSource;

    public TransferService(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void transfer(long fromId, long toId, BigDecimal amount)
            throws SQLException {
        if (fromId == toId || amount == null || amount.signum() <= 0) {
            throw new IllegalArgumentException("Invalid transfer");
        }

        try (Connection c = dataSource.getConnection()) {
            // Example contract: fresh connection has no active TX
            // and the pool issues it with autoCommit=true.
            if (!c.getAutoCommit()) {
                throw new SQLException("Expected autoCommit=true");
            }
            c.setAutoCommit(false);

            try {
                debit(c, fromId, amount);
                credit(c, toId, amount);
                c.commit();
            } catch (SQLException | RuntimeException failure) {
                try {
                    c.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
            // try-with-resources will call c.close().
        }
    }

    private static void debit(Connection c, long accountId, BigDecimal amount)
            throws SQLException {
        String sql = """
            UPDATE accounts
               SET balance = balance - ?
             WHERE id = ? AND balance >= ?
            """;
        try (PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setBigDecimal(1, amount);
            ps.setLong(2, accountId);
            ps.setBigDecimal(3, amount);
            if (ps.executeUpdate() != 1) {
                throw new SQLException("Source missing or insufficient balance");
            }
        }
    }

    private static void credit(Connection c, long accountId, BigDecimal amount)
            throws SQLException {
        String sql = """
            UPDATE accounts
               SET balance = balance + ?
             WHERE id = ?
            """;
        try (PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setBigDecimal(1, amount);
            ps.setLong(2, accountId);
            if (ps.executeUpdate() != 1) {
                throw new SQLException("Destination account missing");
            }
        }
    }
}
```

**Analysis:**

- `transfer` is the **transaction owner**: only it decides `commit` or `rollback`. Both data methods receive the exact same `Connection`.
- `UPDATE ... SET balance = balance - ? WHERE balance >= ?` performs conditional debiting directly in the DB rather than reading the balance into Java and overwriting a potentially stale value. Checking `executeUpdate() == 1` detects an invalid account or insufficient funds.
- `PreparedStatement` is closed in the method that created it. `Connection` is closed in the service; with a pool, `close()` on the logical connection usually **returns the connection to the pool** rather than directly closing the physical socket.
- If a step fails before a successful commit, the service attempts a rollback. If rollback also errors, that error is attached via `addSuppressed()` so the primary exception is not obscured.

**Limitations of the example:** the code assumes `DataSource` provides connections with no open transaction and `autoCommit=true`, and that the pool is configured to clean up transaction state upon connection return. In a real system, verify the pool's reset contract and broken-connection handling. If `commit()` or the network errors, the caller may **not know** whether the DB committed or not, even after attempting rollback. For transfer operations, you need a unique request ID (*idempotency key*), persistent state for reconciliation, and retry rules to avoid double execution.

When separating repositories from the service, a clear contract is:

```java
public interface AccountRepository {
    int withdraw(Connection c, long id, BigDecimal amount)
            throws SQLException;

    int deposit(Connection c, long id, BigDecimal amount)
            throws SQLException;
}
```

In this model, the repository **does not** call `dataSource.getConnection()` inside `withdraw` or `deposit`. If each repository acquires its own connection, they may run in separate transactions, preventing the service's rollback from undoing changes already committed on a repository's connection.

## 5. Mistakes That Break Ownership and Boundaries

### 5.1. Repository Commits Too Early

```java
void withdraw(Connection c, long accountId, BigDecimal amount)
        throws SQLException {
    // UPDATE accounts ...
    c.commit(); // Wrong if c was passed in by the service.
}
```

If the subsequent credit step fails, the service's rollback cannot undo the already-committed debit. The repository does not know whether the entire business operation has finished, so it has no authority to terminate the caller's transaction.

### 5.2. Repository Closes the Caller's Connection

```java
void withdraw(Connection passedConnection) throws SQLException {
    try (Connection c = passedConnection) {
        // UPDATE accounts ...
    } // Closes the connection the service still needs to use.
}
```

With a pool, `close()` can return the connection to the pool while the service still needs to execute the next SQL statement or roll back. The repository should only close statements and result sets that it creates itself.

### 5.3. Two Connections Are Not One Transaction

```java
try (Connection c1 = dataSource.getConnection();
     Connection c2 = dataSource.getConnection()) {
    c1.setAutoCommit(false);
    c2.setAutoCommit(false);
    // debit(c1, ...); credit(c2, ...);
    // c1.commit() followed by c2.commit() is NOT an atomic commit.
}
```

`c1.commit()` can succeed while `c2.commit()` fails, leaving a partial update. Two connections pointing to the same DB still have separate local transactions. Coordinating distributed transactions requires separate mechanisms; it is no substitute for the simpler option of using the same connection when the operation works on a single DB.

### 5.4. Holding a Transaction While Calling External Services

```text
BEGIN
  UPDATE accounts ...
  call external HTTP API (may be slow or time out)
  UPDATE transfer_log ...
COMMIT
```

The application may hold DB connections and locks while waiting on the network, increasing lock waits, deadlocks, execution time, and pool exhaustion risk. If the external API already executed the action, a DB rollback cannot undo that work either.

When an operation both writes to a DB and needs to emit an event, the **transactional outbox** is one approach: save the business change and an "event to publish" record in the **same DB transaction**, then let another worker publish the event after commit. Both publisher and receiver still need duplicate/idempotency handling. For workflows spanning multiple services, saga/compensation can be considered according to consistency needs.

## 6. Spring `@Transactional`: The Framework Owns the Transaction

In a Spring application, the common practice is declaring the boundary on the service method with `@Transactional`, letting `PlatformTransactionManager` handle the transaction, commit/rollback, and cleanup. Repositories participate in the transaction when using the **matching transaction manager and framework-managed resources**, such as JDBC via `JdbcTemplate` bound to the corresponding `DataSource`, or JPA via a properly configured `EntityManager`.

```java
@Service
public class TransferService {
    private final AccountRepository accounts;

    public TransferService(AccountRepository accounts) {
        this.accounts = accounts;
    }

    @Transactional
    public void transfer(long fromId, long toId, BigDecimal amount) {
        if (amount == null || amount.signum() <= 0 || fromId == toId) {
            throw new IllegalArgumentException("Invalid transfer");
        }
        if (accounts.withdrawIfEnough(fromId, amount) != 1) {
            throw new IllegalStateException("Insufficient balance");
        }
        if (accounts.deposit(toId, amount) != 1) {
            throw new IllegalStateException("Destination missing");
        }
        // Transaction manager commits when the method completes per configuration.
    }
}
```

This is an example of **transaction boundary placement**. `withdrawIfEnough` and `deposit` are assumed application-implemented repository methods. Simply placing the annotation on the service while repositories open connections via a mechanism **not integrated with the transaction manager** can still split the transaction.

### 6.1. Transaction Propagation

| Spring Mode | When a Transaction Already Exists | Effect |
| --- | --- | --- |
| `REQUIRED` (default) | Joins the current transaction | Usually suitable for child services within one business operation |
| `REQUIRES_NEW` | Suspends current transaction, creates an independent transaction | Inner transaction can commit even if outer transaction rolls back; may require an extra connection |
| `MANDATORY` | Requires a caller-provided transaction | Useful when a method must never run outside a defined unit of work |
| `SUPPORTS` | Joins if present; otherwise runs without a managed transaction | Unsuitable when the operation requires atomicity |
| `NOT_SUPPORTED` | Suspends transaction, runs without a managed transaction | Be cautious with write operations that must remain consistent |

In the common Spring proxy model, a bean method directly calling another `@Transactional` method on **the same bean** (*self-invocation*) usually bypasses the proxy, preventing the annotation on the called method from taking effect. `@Async`, new threads, or callbacks outside the current context also do not automatically carry the transaction bound to the initial thread.

Spring typically rolls back by default on `RuntimeException` and `Error`, yet **does not roll back by default on every checked exception**. If business logic requires rollback on checked exceptions, declare it explicitly:

```java
@Transactional(rollbackFor = Exception.class)
public void performBusinessOperation() throws Exception {
    // Repository statements that must complete together.
}
```

When the transaction manager owns the transaction, a repository must not manually call `commit()`, `rollback()`, or `close()` on the framework-coordinated connection. With JPA/Hibernate, `flush` synchronizes data to the DB but **does not mean commit**; flushed changes can still be rolled back. `@Transactional(readOnly = true)` is primarily a hint/optimization depending on framework and DBMS, not an absolute write-prevention control.

## 7. Transaction Scope Affects Locks and Concurrency

A transaction that is too long may hold row locks, snapshots, or other DB resources longer than needed; a transaction that is too short may split steps that must be atomic.

Example of two transfer transactions updating accounts in reverse order:

```text
T1: UPDATE A → holds lock A; then waits for lock B
T2: UPDATE B → holds lock B; then waits for lock A
```

This is a **deadlock** situation. One way to reduce risk is locking/updating accounts in a **consistent ID order** across all business branches, though it cannot eliminate all deadlock causes. The database may abort one transaction to break the wait cycle. The application must recognize the error and, when appropriate, retry the **entire transaction**, not just the SQL statement that failed.

In PostgreSQL, SQLSTATE `40P01` (deadlock detected) and `40001` (serialization failure) are common examples where retrying the whole transactional unit should be considered, with a capped retry count and delay between attempts. If the client loses connection during commit and does not know whether the transaction finished, never blindly retry the transfer: look up the transaction via its unique business ID/idempotency key.

Isolation level also impacts correctness. `READ COMMITTED` allows certain query results to change between SQL statements within one transaction. `SERIALIZABLE` provides stronger guarantees equivalent to a serial schedule, yet may require re-running a transaction when conflicts occur. Choose isolation, locks, and SQL style according to **business invariants** rather than assuming that wrapping a transaction around code makes all reads and writes safe under contention.

## 8. Savepoints and Nested Transactions

Inside an active transaction, a `Savepoint` can mark a point to roll back partial work:

```java
Savepoint checkpoint = connection.setSavepoint();
try {
    executeOptionalUpdate(connection);
} catch (SQLException optionalFailure) {
    connection.rollback(checkpoint);
    // Caller decides whether to continue or roll back everything.
}
// Outer transaction still needs commit() or rollback().
```

Rolling back to a savepoint does not create an independent transaction and **does not end the outer transaction**. Remaining changes still depend on the final commit/rollback decision. Savepoint support, post-error continuation, and constraints depend on the driver/DB.

In Spring, `PROPAGATION_NESTED` can use savepoints when supported by the transaction manager and resource. It differs from `REQUIRES_NEW`: a new transaction can commit independently, whereas remaining changes after a savepoint still depend on the outer transaction.

## 9. Connection Errors, Uncertain Commits, and Resource Reclamation

Transaction error handling must distinguish **failures before commit** from **not knowing whether commit succeeded**:

| Scenario | Handling Approach |
| --- | --- |
| Repository reports error before commit | Attempt rollback on the same connection; do not report business success |
| Rollback fails | Record both original error and rollback error; treat connection state as untrusted; clean up resource per pool contract |
| `commit()` returns error or connection drops | Do not assert the DB did not commit; look up transaction ID/idempotency key before retrying |
| Commit succeeds but `close()` or pool return fails | Do not automatically re-run the business operation; DB may already have committed |
| Transaction holds connection too long | Inspect lock waits, transaction duration, pool exhaustion, and work movable outside the transaction |
| Deadlock/serialization/timeout | Check DB error codes and bounded, safe retry policy for the entire unit of work |

`try-with-resources` guarantees calling `close()` when leaving scope, even when an exception occurs, yet **does not decide commit or rollback itself**. Closing a connection while a transaction is still open can behave differently across DBs/drivers/pools; the owner should explicitly finish the transaction whenever possible before returning the resource.

In operations, monitor borrowed connections, pool wait times, transaction duration, lock waits, deadlocks, rollbacks, and retries. Attach a correlation ID/business operation ID to logs for tracing, without logging passwords or sensitive connection secrets.

## 10. Design and Testing Process

1. **Define business invariants:** what must always hold, such as the sum of two account balances staying constant after a transfer?
2. **Choose transaction boundaries:** which SQL statements must be atomic; eliminate non-DB network calls from lock-holding windows when possible.
3. **Assign clear ownership:** the service or transaction manager creates and ends the transaction; repositories close only the statements/result sets they create.
4. **Verify shared transaction context:** in JDBC, confirm the same `Connection`; in Spring, confirm compatible transaction manager and resource acquisition.
5. **Analyze concurrency:** examine conditional updates, lock ordering, isolation levels, optimistic/pessimistic locking, and contention scenarios.
6. **Design error handling:** rollback, rollback failure, uncertain commit, timeout, idempotency, and retries.
7. **Evaluate operations:** transaction duration, connection leaks, pool exhaustion, and resource reset policies.

Useful integration test cases: a successful transfer updates both accounts; an error in the credit step rolls back the debit step; insufficient funds or missing destination yields no partial update; concurrent requests preserve invariants and handle deadlocks appropriately; simulating connection loss during commit demonstrates reconciliation preventing duplicate execution.

### Self-Check

**Question 1.** A service calls two repositories, each acquiring its own `Connection` and committing itself. Do the two operations form an atomic transaction?

**Hint:** No. A shared local connection/transaction or a transaction manager coordinating the right resources is needed.

**Question 2.** Should a repository receiving a `Connection` from a service use `try (Connection c = passedConnection)`?

**Hint:** No. The repository would close the caller-owned connection; it should only close the `PreparedStatement` and `ResultSet` objects it creates.

**Question 3.** Why shouldn't `setAutoCommit(true)` be called unconditionally in `finally` after rollback fails?

**Hint:** Switching modes can commit an open transaction. You must track connection state and let the pool/framework handle cleanup per contract.

**Question 4.** When a client loses connection during a transfer `commit()`, can it immediately retry because the DB definitely did not commit?

**Hint:** No. The outcome may be uncertain on the client side; a unique business ID and persistent status reconciliation are required before deciding to retry.

**Key takeaway:** **Transaction boundaries belong to the entire business operation; connection ownership belongs to the component managing the resource lifecycle.** Separating these two responsibilities clearly helps Java applications commit/roll back properly, handle connection errors, prevent connection leaks, and maintain consistency under concurrent operations.
