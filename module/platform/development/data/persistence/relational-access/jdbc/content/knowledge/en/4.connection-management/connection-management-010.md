# Safe Scope for Sharing a Connection Across Multiple Threads in JDBC

In the **Connection Management** chapter, a key question when building concurrent applications is: **can a single `java.sql.Connection` object be shared across multiple Java threads?** The practical answer is **do not concurrently use one `Connection` for multiple independent tasks**. Depending on the driver and usage, some operations may be supported, yet JDBC provides no general guarantee that concurrent use of the same connection is safe across all drivers, operations, and transactions.

**JDBC (Java Database Connectivity)** is the Java API for accessing relational databases. A `Connection` represents a database session carrying mutable state. Therefore, you must clearly define **who owns the connection, who has authority to end the transaction, and when the connection returns to the pool**. This lesson explains safety boundaries, common concurrency bugs, and how to structure code properly in multi-threaded applications.

## 1. Why Is `Connection` a Stateful Resource?

A `Connection` is not merely a "wire for sending SQL." It can manage or reflect states such as:

- **Auto-commit:** `setAutoCommit(false)` determines whether SQL statements participate in the same transaction.
- **Transaction:** `commit()`, `rollback()`, and `setSavepoint()` affect uncommitted work on the connection.
- **Isolation level:** `setTransactionIsolation(...)` can change how transactions observe concurrent data.
- **Read-only mode, schema/catalog:** `setReadOnly(...)`, `setSchema(...)`, and `setCatalog(...)` can change context for subsequent commands depending on DBMS/driver.
- **Server-side session state:** temporary tables, session variables, SQL settings, locks, cursors, and session-bound resources, depending on the DBMS.
- **Statements/ResultSets:** open statements and result sets have lifecycles tied to the connection.

For example, thread A calls `connection.setAutoCommit(false)`, and then thread B runs `UPDATE` on **that exact** `connection`. If thread A calls `rollback()`, B's operation can be undone along with A's transaction. `rollback()` does not distinguish which Java thread submitted which SQL statement.

**Transaction boundaries are connection-session boundaries**, not automatically per-Java-thread boundaries. Even `TRANSACTION_SERIALIZABLE` does not turn two threads sharing one `Connection` into two independent transactions.

## 2. Distinguishing Shareable Objects from Owned Objects

| Object | Rule in Multi-Threaded Applications | Reason |
|---|---|---|
| `DataSource` backed by a concurrency-safe pool | Can be shared as a central connection source across threads | The pool manages borrowing/returning connections and resource distribution |
| Active `Connection` in use | Should have **one owner at a time**, scoped to a unit of work/transaction | Carries shared transaction and session state |
| `PreparedStatement` / `Statement` | Keep within the scope owning the `Connection`; do not pass arbitrarily to other threads | Tied to the connection and SQL execution state |
| `ResultSet` | Read and close within the scope owning the statement/connection | Cursors and data can be invalidated when statement/connection state changes |
| Framework transaction manager | Use per framework contract, typically binding transaction context to threads | Transactions have specific context-propagation rules |

**Core distinction:** sharing a **thread-safe pooled `DataSource`** differs from directly sharing a **`Connection` borrowed from the pool**. Multiple threads can concurrently call `dataSource.getConnection()`; on each successful borrow, the pool must ensure it never hands the same physical connection to two active owners at the same time. When an owner calls `close()` on the connection proxy, the pool usually reclaims the resource for the next borrow.

`DataSource` is an interface; exact concurrency support and lifecycle rules depend on the implementation. For production applications, use a pool documented by its vendor to support multi-threaded access, rather than assuming every `DataSource` implementation shares the same guarantees.

## 3. Concurrency Bugs When Two Threads Share a `Connection`

Suppose an application holds `Connection shared` in a singleton, and requests A and B run on two different threads:

```text
Time            Thread A                        Thread B
-------------------------------------------------------------------
t1              shared.setAutoCommit(false)
t2                                              UPDATE order B
t3              UPDATE order A
t4              shared.rollback()
t5                                              B thinks UPDATE succeeded
-------------------------------------------------------------------
Reality: B may have joined A's transaction and been rolled back.
```

This is a *transaction interference* bug: the two requests had separate intents, yet the `Connection` did not isolate them into two separate transactions.

Other dangerous scenarios:

1. **Prematurely committing work:** A is partway through writes when B calls `commit()` on the same connection, confirming partial changes from A too early.
2. **Altering session state:** A calls `setSchema(...)` or `setTransactionIsolation(...)`, and B executes SQL in an unexpected context.
3. **Closing while another thread uses it:** B calls `close()` while A is executing or reading a `ResultSet`; A can receive `SQLException` and lose resources.
4. **Sharing statements/cursors:** two threads call `executeQuery()`, overwrite parameters, or close the same `PreparedStatement`/`ResultSet`, causing inconsistent data or resource errors.
5. **Holding connections too long:** one thread waits on an external task while holding a connection, starving the rest of the application.
6. **Unexpected cancellation/timeouts:** one thread tries to cancel a running task without proper coordination, causing the other thread to fail and leaving transaction state ambiguous.

Importantly, these bugs **are not eliminated merely by raising the isolation level**, because isolation primarily coordinates **different transactions** on the database side. Two threads sharing one connection usually interfere with **the very same transaction state**.

## 4. Anti-Pattern: Storing `Connection` in a Singleton or Static Field

The following code illustrates what **not to do**:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

public final class UnsafeOrderRepository {
    // The exact same Connection is shared across all requests/threads.
    private final Connection sharedConnection;

    public UnsafeOrderRepository(Connection sharedConnection) {
        this.sharedConnection = sharedConnection;
    }

    public void updateStatus(long orderId, String status) throws SQLException {
        sharedConnection.setAutoCommit(false);
        try (PreparedStatement statement = sharedConnection.prepareStatement(
                "UPDATE orders SET status = ? WHERE order_id = ?")) {
            statement.setString(1, status);
            statement.setLong(2, orderId);
            statement.executeUpdate();
            sharedConnection.commit();
        } catch (SQLException error) {
            sharedConnection.rollback();
            throw error;
        }
    }
}
```

Even though each call creates a new `PreparedStatement`, `sharedConnection` still carries shared transaction state. If two threads enter `updateStatus` concurrently, one call can commit or roll back the other call's changes. Nor is the connection returned to the pool per request lifecycle.

Making the field a `static Connection` widens the blast radius across the whole application; placing a `Connection` in an HTTP session or shared cache suffers from the same flaw.

### Why Is `synchronized` Around Individual JDBC Calls Insufficient?

Suppose you lock only individual statements:

```java
synchronized (connection) {
    connection.setAutoCommit(false);
}
// Another thread can interleave right here.
synchronized (connection) {
    doBusinessUpdate(connection);
}
// Another thread can interleave before commit.
synchronized (connection) {
    connection.commit();
}
```

Each individual operation holds the lock, yet **the whole transaction is no longer atomic across threads**. To coordinate on a single connection, you would have to lock the entire scope of work: opening the transaction, all statements and cursors, commit/rollback, state restoration, and resource cleanup. Doing so serializes all work sequentially and still depends on driver specifics, error handling, and the connection's origin.

In most applications, **using a separate pool-allocated connection per task** is cleaner and more efficient. Never use `synchronized` as a default bandage for a shared connection.

## 5. Safe Pattern: Share `DataSource`, Borrow `Connection` per Unit of Work

A repository can be safely shared across multiple threads if it **holds no active `Connection` or `PreparedStatement` in instance fields**, storing only a concurrency-safe `DataSource`:

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public final class OrderRepository {
    private final DataSource dataSource;

    public OrderRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public long countOrdersByCustomer(long customerId) throws SQLException {
        String sql = "SELECT COUNT(*) FROM orders WHERE customer_id = ?";

        // Each call borrows a connection in its own scope.
        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {

            statement.setLong(1, customerId);
            try (ResultSet resultSet = statement.executeQuery()) {
                resultSet.next();
                return resultSet.getLong(1);
            }
        } // Closes ResultSet -> Statement -> Connection.
    }
}
```

Prerequisites for the example: table `orders` with column `customer_id` exists, and `DataSource` is configured and supports concurrent use. Since this repository only reads data, it does not need to open a manual transaction. `try-with-resources` ensures the connection is returned even when SQL throws an error.

With a connection pool, calling `connection.close()` usually **returns the logical connection to the pool** rather than immediately closing the physical socket. That detail depends on the pool and never permits retaining a `Connection` reference for reuse after `close()`.

### Example Calling the Repository from Multiple Threads

```java
import java.sql.SQLException;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public final class ConcurrentOrderQueries {

    public static void run(OrderRepository repository) {
        ExecutorService executor = Executors.newFixedThreadPool(4);
        try {
            List<Long> customerIds = List.of(10L, 20L, 30L, 40L);

            List<CompletableFuture<Long>> tasks = customerIds.stream()
                    .map(id -> CompletableFuture.supplyAsync(() -> {
                        try {
                            return repository.countOrdersByCustomer(id);
                        } catch (SQLException error) {
                            throw new CompletionException(error);
                        }
                    }, executor))
                    .toList();

            for (int i = 0; i < tasks.size(); i++) {
                System.out.printf("Customer %d has %d orders%n",
                        customerIds.get(i), tasks.get(i).join());
            }
        } finally {
            executor.shutdown();
        }
    }
}
```

The example uses Java 16+ for `Stream.toList()`; on older Java versions, use `collect(Collectors.toList())`. Its safety lies in the fact that **each task calls the method to acquire and close its own connection**. Do not create one `Connection` outside and pass that reference into all four tasks.

The pool must be configured with capacity suited to actual demand, not necessarily matching thread count. If all connections are currently borrowed, `getConnection()` may wait and timeout per configuration; that is a resource-bounding mechanism, not a reason for multiple threads to share one active connection.

## 6. Transaction Scope: One Owner for the Entire Sequence of Operations

A multi-statement transaction must use **the same connection**, but this **does not mean sharing a connection across threads**. Instead, one task/thread borrows a connection and sequentially executes all steps that must commit/rollback together.

Example of a simple money transfer between two accounts in the same database:

```java
import javax.sql.DataSource;
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

public final class TransferService {
    private final DataSource dataSource;

    public TransferService(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void transfer(long fromId, long toId, BigDecimal amount)
            throws SQLException {
        if (amount == null || amount.signum() <= 0 || fromId == toId) {
            throw new IllegalArgumentException("Invalid transfer");
        }

        try (Connection connection = dataSource.getConnection()) {
            boolean originalAutoCommit = connection.getAutoCommit();
            boolean finished = false;

            // Start a transaction owned solely by this call.
            connection.setAutoCommit(false);
            try {
                try {
                    int debit;
                    try (PreparedStatement stmt = connection.prepareStatement(
                            "UPDATE accounts "
                          + "SET balance = balance - ? "
                          + "WHERE id = ? AND balance >= ?")) {
                        stmt.setBigDecimal(1, amount);
                        stmt.setLong(2, fromId);
                        stmt.setBigDecimal(3, amount);
                        debit = stmt.executeUpdate();
                    }
                    if (debit != 1) {
                        throw new SQLException("Source account has insufficient funds or does not exist");
                    }

                    int credit;
                    try (PreparedStatement stmt = connection.prepareStatement(
                            "UPDATE accounts SET balance = balance + ? WHERE id = ?")) {
                        stmt.setBigDecimal(1, amount);
                        stmt.setLong(2, toId);
                        credit = stmt.executeUpdate();
                    }
                    if (credit != 1) {
                        throw new SQLException("Target account not found");
                    }

                    connection.commit();
                    finished = true;
                } catch (SQLException | RuntimeException error) {
                    try {
                        connection.rollback();
                        finished = true;
                    } catch (SQLException rollbackError) {
                        error.addSuppressed(rollbackError);
                    }
                    throw error;
                }
            } finally {
                // Avoid enabling auto-commit when the transaction has not ended:
                // switching false -> true can cause remaining work to commit.
                if (finished) {
                    connection.setAutoCommit(originalAutoCommit);
                }
            }
        }
    }
}
```

The example assumes table `accounts(id, balance)` with `balance` as `DECIMAL`, a primary key on `id`, and appropriate balance constraints. Real financial operations must also handle idempotency, balance policies, ledger entries, deadlock/timeout retries, and uncertain `commit()` outcomes on connection loss.

Key points:

1. `TransferService` can be instantiated once and invoked by many requests **if `DataSource` supports concurrent borrowing**; it stores no connection as a field.
2. One `transfer(...)` call borrows **one connection** for both debit and credit steps, keeping both in the same transaction.
3. Updated row counts must be checked; `executeUpdate()` can return `0` without throwing an error.
4. On error, `rollback()` attempts to undo all uncommitted work on the connection **belonging to this call**.
5. Auto-commit is restored only after the transaction has ended; if rollback fails, the connection must be considered unsafe for continued use.

An opposite mistake must also be avoided: having each helper within the same business operation call `dataSource.getConnection()` separately and run `UPDATE`s on different connections. Those helpers will not automatically belong to the same manual JDBC transaction; pass **the connection owned by one transaction flow** to synchronous helpers or let a framework transaction manager coordinate.

## 7. Connection Pool: Sharing Access Capability, Not Ownership

You can picture a pool as granting sessions sequentially by turn:

```text
               DataSource / Connection Pool
                         |
         +---------------+---------------+
         |               |               |
         v               v               v
    Connection A    Connection B    Connection C
         |               |               |
         v               v               v
    Task/thread 1   Task/thread 2   Task/thread 3
         |               |               |
       close()         close()         close()
         \               |               /
          +---- Return connections ------+
                 (can be reused sequentially)
```

In the diagram, "Connection A/B/C" represent distinct borrows. A pool may reuse the same physical connection **after** the previous borrow has ended; that is fundamentally different from two threads sharing ownership of a physical resource at the same time.

Each borrow must follow these principles:

- Acquire the connection as close as possible to SQL execution, and return it immediately upon completion.
- Use `try-with-resources` to close `ResultSet`, `Statement`, and `Connection`, even on errors.
- Never keep `Connection`, `PreparedStatement`, or `ResultSet` in caches, singletons, long-lived objects, asynchronous callbacks, or external responses.
- End transactions with `commit()` or `rollback()`; never rely on `close()` as an implicit rollback.
- When manually changing isolation, read-only, schema, or auto-commit, ensure safe state restoration before returning to the pool. Common pools have reset mechanisms, yet applications must still follow the pool's contract.
- When using a transaction manager, never manually call `commit()` or `close()` on a framework-managed connection unless the framework documentation requires it.

A **connection leak** happens when a connection is borrowed and not returned promptly. Under concurrent load, leaks exhaust the pool and cause new requests to wait/timeout. Configuring monitoring for active connections, waiting requests, and connection hold times is far more useful than endlessly increasing pool size.

## 8. Asynchronous Scenarios and Transaction Context Propagation

### 8.1. Do Not Pass a `Connection` into Another Task Running Concurrently

Avoid writing this:

```java
try (Connection connection = dataSource.getConnection()) {
    CompletableFuture<Void> task = CompletableFuture.runAsync(() -> {
        // Bad design: another task uses a connection borrowed on the current thread.
        // May run concurrently or after try-with-resources has already closed it.
        useConnection(connection);
    });
    // Outer flow might also keep using the connection.
}
```

Even if the task currently happens to finish before `close()` runs, thread scheduling can change. The problem becomes even worse if both tasks call `commit()`/`rollback()` or read the same `ResultSet`.

Instead, pass **input data** (IDs, query parameters, immutable DTOs) to the task, and let the task acquire its own connection:

```java
CompletableFuture<Long> task = CompletableFuture.supplyAsync(() -> {
    try {
        return repository.countOrdersByCustomer(customerId);
    } catch (SQLException error) {
        throw new CompletionException(error);
    }
}, executor);
```

If tasks must form **one atomic transaction**, letting each task borrow its own connection will not put them in a shared transaction. The simple approach is running related SQL statements **sequentially on one connection within a single unit of work**, or choosing a distributed transaction mechanism if the architecture genuinely requires multiple transactional resources.

### 8.2. Spring `@Transactional` and `@Async`

Many transaction frameworks bind transaction state to the current thread. In standard Spring `@Transactional`, synchronous transaction models use thread-bound resources; launching `@Async`, `CompletableFuture`, or spawning a new thread **does not automatically propagate the transaction to the new thread**.

Therefore:

- Do not assume an `@Async` task joins the caller's transaction.
- Do not manually pass a transaction-manager-owned connection into an async task.
- If the async task needs its own transaction, let the framework establish a transaction boundary inside the task itself, per appropriate configuration.
- If a business flow strictly requires atomicity, redesign the work boundary instead of trying to share one `Connection` across threads.

Reactive models or non-thread-bound transaction managers handle context differently; follow the specific framework documentation. Never mechanically apply `ThreadLocal` rules to every architecture.

### 8.3. `ThreadLocal` Does Not Automatically Make `Connection` Safe

`ThreadLocal<Connection>` may give each thread its own reference, yet **does not automatically provide transaction management, ownership, or proper resource cleanup**. In executors or web servers, threads are reused across requests; without `remove()` and `close()` in `finally`, connections can leak or prior requests' state can spill into subsequent requests.

Prefer proven pools and transaction managers over writing custom per-thread connection holders.

## 9. Are There Any Cases Where One `Connection` Is Used from Multiple Threads?

Distinguish **concurrent access** from **sequential handoff**:

| Scenario | Assessment |
|---|---|
| Two threads concurrently executing SQL/commit/rollback on the same connection | Should be avoided; highly prone to transaction and session-state interference |
| Thread A finishes, ensures no open statements/result sets remain, then hands connection to Thread B | Sequential coordination is possible per driver contract, though complex and usually unnecessary with a pool |
| One thread holds a connection while another tries closing it to "cancel" it | Not a standard cancellation mechanism; can cause errors and indeterminate state |
| One thread cancels a statement running on another thread via `Statement.cancel()` | JDBC provides this API **if supported by driver and DBMS**; applies strictly to intentional cancellation, not general thread-safety across connection operations |
| Multiple threads calling `dataSource.getConnection()` on a thread-safe pool | Standard and appropriate architecture |

`Statement.cancel()` serves a specific purpose: one thread can request cancelling a statement executing on another thread if supported by the driver/DBMS. Cancellation outcome and timing can vary; you must handle `SQLException` and re-verify transaction state before continuing. You can use `Statement.setQueryTimeout(...)` and service-layer time limits to reduce the need for cross-thread intervention.

Some drivers document which operations are internally synchronized, or may support multiple statements running on one connection under specific conditions. **Those are guarantees specific to that driver and configuration**, not a general JDBC rule permitting arbitrary sharing. When required, read the exact driver version's documentation, clearly define the transaction owner, protect all shared state, and write real concurrency integration tests.

## 10. How to Test Multi-Threaded Designs

Testing only proves behavior under the conditions executed; you cannot conclude from one successful run that all concurrent executions are safe. For multi-threaded JDBC applications, perform:

1. **Test concurrent requests** reading/writing through repositories; verify each request keeps an isolated transaction and results do not interfere.
2. **Inject deliberate failures** mid-transaction; ensure rollback affects only that request's work and never undoes another request's data.
3. **Test with pool smaller than thread count**; verify threads waiting on connections follow timeout rules rather than handing one active connection to two requests.
4. **Check for leaks:** every path, including exceptions and cancellations, must close statements/result sets and return connections.
5. **Test session state:** after transactions modifying isolation/auto-commit/read-only/schema, confirm the next borrow receives the expected baseline configuration.
6. **Test DBMS failures:** connection loss, deadlocks, timeouts, and failed commits; never keep using connections whose state is no longer trustworthy.

A valuable test is running **two independent transactions** where transaction A intentionally rolls back while B commits. With proper pooling and SQL logic, A's rollback must never undo B's changes just because both requests ran concurrently.

## 11. Safe Connection Design Checklist

| Question | Recommended Direction |
|---|---|
| Does a repository/service have a `static Connection` or shared `Connection` field? | Remove it; store a concurrency-safe `DataSource` |
| Does one transaction need multiple SQL statements? | Use one connection under one owner throughout the sequence |
| Multiple parallel read/write tasks? | Each task borrows its own connection from the pool |
| Sharing `Statement` or `ResultSet` across threads? | Keep reading/writing within the same ownership scope; map to DTOs after reading |
| Using `CompletableFuture` or `@Async`? | Define an independent transaction for the task; do not pass open connections |
| Using `synchronized` to "patch" a shared connection? | Revisit transaction boundaries and ownership; prefer a pool |
| Could exceptions prevent returning a connection? | Use `try-with-resources`, end transactions explicitly, and monitor the pool |
| Does a driver claim specific multi-threaded support? | Read official support conditions and test against the exact version/DBMS |

## 12. Self-Check Questions

**Question 1.** A singleton service holds `private final DataSource dataSource`. Multiple threads call its methods, each acquiring a connection with `getConnection()` and closing it in `try-with-resources`. Is this design appropriate?

**Answer:** Yes, provided the `DataSource`/pool implementation supports concurrent use and each borrow is properly lifecycle-managed. What is shared is the connection provider, not an active connection itself.

**Question 2.** Thread A calls `setAutoCommit(false)` on a shared connection. Thread B runs an `UPDATE` on that connection. Then A calls `rollback()`. Is B independent of A?

**Answer:** No. `rollback()` applies to the connection's transaction, so B's changes can also be undone.

**Question 3.** If you wrap individual calls to `executeUpdate()`, `commit()`, and `rollback()` with `synchronized (connection)`, is it safe?

**Answer:** Not yet. Calls from another transaction can still interleave between them. Protecting individual operations does not guarantee atomicity across **the whole transaction**.

**Question 4.** You want to run four independent `SELECT` queries in parallel. What is the right structure?

**Answer:** Use an executor with four tasks; each task borrows and closes its own connection via `DataSource`. Never pass one open connection to all four tasks.

**Question 5.** Can you use four connections across four threads and call `commit()` on each to form one shared atomic JDBC transaction?

**Answer:** No. Each connection has its own transaction boundary. For a manual JDBC transaction, execute the work on one connection; multi-resource problems require an appropriate transaction coordination mechanism.

**Question 6.** Does the ability to call `Statement.cancel()` from another thread prove `Connection` is completely thread-safe?

**Answer:** No. It is a specific cancellation capability dependent on the driver/DBMS, not a guarantee of concurrent safety across all JDBC APIs.

**Question 7.** Why should you avoid storing a connection in a `ThreadLocal` on a thread pool without cleanup?

**Answer:** Threads are reused for other requests; connections can leak, retain old transactions/session settings, or be used outside their intended scope.

In JDBC, the safest choice for most multi-threaded applications is **sharing a concurrency-safe `DataSource`, while allocating `Connection`s per unit of work or transaction with a clear owner**. Ending transactions and closing resources before handing access back for subsequent work prevents state interference, accidental rollbacks, and connection pool exhaustion.
