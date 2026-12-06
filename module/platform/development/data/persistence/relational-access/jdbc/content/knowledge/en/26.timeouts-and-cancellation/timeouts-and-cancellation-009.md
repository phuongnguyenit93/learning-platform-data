# Propagating time limits from requests to individual data operations in JDBC

In a Java application using **JDBC**, an HTTP request might need to read a customer, check inventory, and then update an order. If each data operation sets its own timeout of **5 seconds**, a request with four operations can take more than 20 seconds, not counting pool connection borrow time, Java processing, and response transmission. This happens even though every SQL statement "obeyed its own timeout".

The solution is to propagate **a shared request time limit** (*request deadline*) across the service and repository layers. Before each operation, the application computes the **remaining time**, selects an appropriate wait bound, rejects new work when the budget is exhausted, and ends transactions properly on errors. This is the core focus of the **Timeouts and Cancellation** chapter in the **JDBC** module: using standard APIs such as `DataSource`, `Connection`, `PreparedStatement`, `ResultSet`, `Statement.setQueryTimeout()`, and `Statement.cancel()` without confusing a timeout call with a guarantee of stopping at the exact desired instant.

**Core principle:** *Propagate the same deadline; do not reissue the full duration at each layer.* An SQL statement's timeout, connection wait time, and request duration are **three distinct scopes**; only coordinating them produces properly bounded behavior.

## 1. Why don't individual timeouts create an overall deadline?

Suppose the endpoint `POST /orders` has a 3-second processing budget:

```text
Request starts:                           t = 0 ms
    │
    ├─ Wait on DataSource.getConnection(): 450 ms
    │
    ├─ SELECT customer details:            700 ms
    │
    ├─ SELECT check inventory:             900 ms
    │
    ├─ UPDATE record order:                600 ms
    │
    └─ Build response:                     250 ms
                                          ───────
                               Total:     2900 ms
```

If every SQL statement receives `setQueryTimeout(3)`, each statement can take nearly **3 seconds** unaware of how much earlier steps consumed. The request can exceed its deadline. Conversely, if the first step took 2.5 seconds, the next SQL step should receive only **the remaining budget**, not a fresh 3 seconds.

Better:

```text
Request deadline = start instant + granted budget

Before getConnection(): 3000 ms left
After getConnection():  2550 ms left
Before SELECT #2:       1850 ms left
Before UPDATE:           950 ms left
Before response:         350 ms left
```

The numbers above are illustrative. Upon reaching a step where **remaining time is 0**, do not start another expensive operation hoping it finishes before the limit.

### Timeouts and deadlines are not the same

| Concept | Meaning | Example |
| --- | --- | --- |
| **Timeout** | Maximum interval for *one operation*, usually measured from when that operation starts | "One SQL query at most 2 seconds" |
| **Deadline** | Expiration instant for the budget of *the entire unit of work* | "The whole request must finish before instant D" |
| **Remaining time** | `deadline - current instant`, shrinking after each step | "Before the third step, 650 ms remain" |
| **Cancellation** | Signal asking an in-flight task to stop | `Statement.cancel()` or a framework cancellation signal |
| **Rollback** | Undoing uncommitted transaction changes per database contract | `Connection.rollback()` |

**Expiration does not mean cancellation and rollback are done.** A deadline is an application policy; the JDBC driver, network, and database still must cooperate to terminate the running statement. A write operation may have completed on the server even when Java receives a timeout error.

## 2. Which "clocks" actually operate in JDBC

| Layer | Typical API or configuration | What it bounds | What it does NOT guarantee by itself |
| --- | --- | --- | --- |
| Whole request | Deadline passed by application/framework | End-to-end budget across service, DAO, and other tasks | Does not automatically interrupt running SQL |
| Borrowing connection from pool | Pool-specific *acquisition/borrow timeout* | Wait time for `DataSource.getConnection()` to return a connection | Not equivalent to driver physical connection creation time |
| Connection setup | `DataSource.setLoginTimeout(seconds)`, driver connect timeout property | Part or all of connection creation/login per implementation | Not a standard API to set per-request borrow deadlines |
| SQL statement | `Statement.setQueryTimeout(seconds)` | Asks driver to apply limit to statement operation per its support | Does not guarantee the whole request, all fetches, or commit stop on the dot |
| Connection network | `Connection.setNetworkTimeout(executor, millis)` | Bounds response wait time for certain JDBC network requests | Does not replace query timeout or rollback policy; may render connection unusable |
| Command cancel | `Statement.cancel()` | Asks driver to cancel currently executing statement | Does not confirm with certainty that server stopped or rolled back |
| Transaction | Transaction manager, server/driver-specific limits | Bounds transaction scope if supported and configured | Not provided as a universal "transaction timeout" via a single JDBC setter |
| Socket/read | Driver network/socket properties | Bounds certain socket operations | Not a business limit; units and scope vary across drivers |

**Watch the units:** `setQueryTimeout(int)` and `setLoginTimeout(int)` take **seconds**; `setNetworkTimeout(..., int)` takes **milliseconds**. Pool properties may take milliseconds, seconds, or `Duration` structures depending on the library. Never copy a value like "2000" between timeout types without verifying the unit.

A request with a 1-second deadline while the pool is configured with a 30-second borrow timeout will not be properly constrained just because every subsequent SQL statement has a timeout. The request can **hang right at `getConnection()`** before any `PreparedStatement` is created.

## 3. Choosing the deadline clock: `System.nanoTime()`, not wall-clock subtraction

Within a single Java process, `System.nanoTime()` is suitable for measuring **elapsed durations**. It uses an arbitrary origin and is not directly affected by system calendar clock adjustments like `System.currentTimeMillis()`.

You can store:

```text
startNanos    = System.nanoTime()
budgetNanos   = granted request duration
elapsedNanos  = System.nanoTime() - startNanos
remaining     = max(0, budgetNanos - elapsedNanos)
```

For reasonable request durations, this avoids comparing wall-clock timestamps and avoids overflow from adding a huge deadline. **`nanoTime()` values only have meaning inside the same timing domain**; never send them over HTTP to another machine and compare directly. If upstream passes a deadline timestamp or remaining duration, convert it at the request boundary into a new **relative budget** on the local process's monotonic clock.

### Reusable `RequestDeadline` class across service and DAO

Java 8+ example:

```java
import java.sql.SQLTimeoutException;
import java.util.concurrent.TimeUnit;

public final class RequestDeadline {
    private static final long MAX_BUDGET_MILLIS =
            TimeUnit.DAYS.toMillis(1);

    private final long startedNanos;
    private final long budgetNanos;

    private RequestDeadline(long budgetMillis) {
        this.startedNanos = System.nanoTime();
        this.budgetNanos =
                TimeUnit.MILLISECONDS.toNanos(budgetMillis);
    }

    public static RequestDeadline start(long budgetMillis) {
        if (budgetMillis <= 0
                || budgetMillis > MAX_BUDGET_MILLIS) {
            throw new IllegalArgumentException(
                    "Budget must be between 1 ms and 1 day");
        }
        return new RequestDeadline(budgetMillis);
    }

    public long remainingNanos() {
        long elapsed = System.nanoTime() - startedNanos;
        return Math.max(0L, budgetNanos - elapsed);
    }

    public void requireTime(String stage)
            throws SQLTimeoutException {
        if (remainingNanos() == 0L) {
            throw new SQLTimeoutException(
                    "Request deadline exceeded before " + stage);
        }
    }

    // JDBC query timeout uses whole seconds.
    public int queryTimeoutSeconds() throws SQLTimeoutException {
        long remaining = remainingNanos();
        if (remaining == 0L) {
            throw new SQLTimeoutException(
                    "No request budget remains for SQL");
        }

        long nanosPerSecond = TimeUnit.SECONDS.toNanos(1);
        long roundedUpSeconds =
                1L + (remaining - 1L) / nanosPerSecond;
        return (int) Math.min(
                (long) Integer.MAX_VALUE, roundedUpSeconds);
    }
}
```

**Design choices explained:**

- Create exactly **one instance** at the start of the request and pass the same object down to services and repositories. Never call `RequestDeadline.start(3000)` again inside each DAO.
- `remainingNanos()` reflects the remaining budget, including Java processing, pool wait, and all SQL queries already executed.
- When budget runs out, `requireTime(...)` throws an **application-detected** `SQLTimeoutException`. Do not treat this exception class as proof that the database canceled an operation on its own.
- `queryTimeoutSeconds()` rounds **up to whole seconds** because JDBC has no millisecond parameter for `setQueryTimeout()`. If 10 ms remain, the method returns `1`, potentially allowing SQL to run **990 ms past the deadline**. Thus it is *best effort*, not a nanosecond-exact deadline.
- Avoid `0` as the SQL timeout when budget runs out: under JDBC, `setQueryTimeout(0)` means **unlimited query timeout**.
- The example caps budgets at one day to keep duration math and casting straightforward. In production systems, this cap should be much smaller and aligned with infrastructure deadlines.

When requests invoke nested operations, never "renew" the deadline. If a service has a shorter local limit, the effective limit for the operation must be **the smaller of the request's remaining budget and the local limit**.

## 4. Passing the deadline through layers instead of keeping globals

A testable structure:

```text
HTTP Controller
  │ creates one RequestDeadline from request budget
  ▼
OrderService.placeOrder(command, deadline)
  │
  ├─ CustomerRepository.find(id, deadline)
  │
  ├─ InventoryRepository.reserve(product, qty, deadline)
  │
  └─ OrderRepository.insert(command, deadline)
       │
       ▼
    JDBC DataSource / Connection / PreparedStatement
```

Illustrative signatures:

```java
public interface CustomerRepository {
    Customer findById(long id, RequestDeadline deadline)
            throws SQLException;
}

public interface InventoryRepository {
    boolean reserve(long productId, int quantity,
                    RequestDeadline deadline)
            throws SQLException;
}

public interface OrderRepository {
    void insert(Order order, RequestDeadline deadline)
            throws SQLException;
}
```

`Customer` and `Order` here are application-defined domain types. The key idea is that **every repository receives the same `RequestDeadline` object**, rather than taking a fixed timeout number and starting a new clock. Explicit parameter passing can be replaced by a framework's structured context, provided it propagates across async boundaries and is not lost when switching threads.

**Deadline and cancellation token are two distinct signals:** a deadline answers "how much time remains?", while a token answers "has the caller or an upper layer asked to cancel the request?". When a client disconnects early, cancellation can arrive **before the deadline expires**; applications need a policy combining both rather than watching only the clock.

## 5. Complete JDBC example: two SELECTs sharing the same remaining budget

The example below reads a customer's name and then counts that customer's orders using **two consecutive SQL statements**. It demonstrates propagating the deadline to **each `PreparedStatement`**, instead of granting a fresh 3 seconds per statement.

Assume tables `customers(id, full_name)` and `orders(id, customer_id)`:

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;
import java.util.Optional;

public final class CustomerOverviewRepository {
    private final DataSource dataSource;

    public CustomerOverviewRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public Optional<CustomerOverview> load(
            long customerId, RequestDeadline deadline)
            throws SQLException {

        Objects.requireNonNull(deadline);
        deadline.requireTime("borrowing connection");

        // DataSource.getConnection() has no standard overload
        // accepting a per-borrow deadline/timeout.
        try (Connection connection = dataSource.getConnection()) {
            deadline.requireTime("first query");

            String customerSql =
                    "SELECT full_name FROM customers WHERE id = ?";
            String customerName;

            try (PreparedStatement statement =
                         connection.prepareStatement(customerSql)) {
                statement.setLong(1, customerId);
                statement.setQueryTimeout(
                        deadline.queryTimeoutSeconds());

                try (ResultSet rs = statement.executeQuery()) {
                    if (!rs.next()) {
                        deadline.requireTime("returning missing customer");
                        return Optional.empty();
                    }
                    customerName = rs.getString("full_name");
                }
            }

            deadline.requireTime("order count query");

            String countSql =
                    "SELECT COUNT(*) FROM orders WHERE customer_id = ?";
            long orderCount;

            try (PreparedStatement statement =
                         connection.prepareStatement(countSql)) {
                statement.setLong(1, customerId);
                statement.setQueryTimeout(
                        deadline.queryTimeoutSeconds());

                try (ResultSet rs = statement.executeQuery()) {
                    if (!rs.next()) {
                        throw new SQLException(
                                "COUNT(*) query returned no row");
                    }
                    orderCount = rs.getLong(1);
                }
            }

            deadline.requireTime("returning customer overview");
            return Optional.of(
                    new CustomerOverview(
                            customerId, customerName, orderCount));
        }
    }

    public static final class CustomerOverview {
        public final long id;
        public final String fullName;
        public final long orderCount;

        public CustomerOverview(
                long id, String fullName, long orderCount) {
            this.id = id;
            this.fullName = fullName;
            this.orderCount = orderCount;
        }
    }
}
```

Example call at the start of a request:

```java
RequestDeadline deadline = RequestDeadline.start(3_000);

CustomerOverviewRepository repository =
        new CustomerOverviewRepository(dataSource);

Optional<CustomerOverviewRepository.CustomerOverview> result =
        repository.load(101L, deadline);
```

**Read the behavior carefully:**

1. Time spent waiting on `getConnection()` **consumes the deadline**, because the instance was created before borrowing. If the pool takes too long and then issues a connection, `requireTime(...)` right after borrowing detects the exhausted budget and `try-with-resources` immediately returns the connection.
2. However, `requireTime(...)` **cannot interrupt `getConnection()` while it is blocking**. Borrow wait time must be governed by an appropriate pool policy and observed via acquire/timeout metrics.
3. `setQueryTimeout(...)` is called **before each SQL statement** with seconds computed from the latest remaining budget. The second statement does not receive the original full budget again.
4. This is a read example. If a consistent snapshot across both queries is needed, consider database transactions and isolation levels; a deadline does not guarantee two `SELECT`s see the exact same data state.
5. Calling `requireTime(...)` after each stage prevents returning a success result once the limit has expired, though it **cannot turn back time** and cannot stop every SQL statement from running past the mark due to second-level granularity/driver behavior.

In real applications, methods handling large results may iterate through `rs.next()` thousands of times. If delays happen in **Java processing after JDBC returns rows**, check the deadline at appropriate points inside the loop, not only before `executeQuery()`.

## 6. The problem with waiting for a connection from the pool

The standard `DataSource` API only offers `getConnection()` and `getConnection(username, password)`. It **does not provide a `getConnection(deadline)` method** to set a different acquisition timeout per request.

Connection pools typically have dedicated settings:

- **Borrow/acquisition timeout:** limits how long a request waits to be granted a connection from the pool.
- **Connection creation/login/connect timeout:** limits opening a physical connection to the database; may be controlled by the driver or pool policy.
- **Validation timeout:** time allowed to check whether an idle connection is still valid.
- **Connection hold duration:** how long the application keeps a connection from borrow to return; not a timeout itself, yet critical to pool exhaustion risk.

**HikariCP-specific** example to illustrate scope (not `javax.sql.DataSource` API):

```java
// When the project uses HikariCP and already has JDBC configuration.
HikariConfig config = new HikariConfig();
config.setJdbcUrl(jdbcUrl);
config.setUsername(user);
config.setPassword(password);
config.setMaximumPoolSize(12);
config.setConnectionTimeout(1_000); // ms: borrow wait time
HikariDataSource pool = new HikariDataSource(config);
```

You must import `com.zaxxer.hikari` classes and include the HikariCP dependency to run this snippet. `1_000` is illustrative only; minimum values and validity depend on the version. With Commons DBCP, Tomcat JDBC Pool, or an application server's pool, property names and scopes may differ. **Do not use `DataSource.setLoginTimeout(...)` as a default way to bound per-request pool queues.**

If a request has a 500 ms deadline while the pool has a 10-second borrow timeout, application code cannot guarantee stopping at 500 ms solely by calling `requireTime()` after `getConnection()`. Coordinate pool policy with request deadlines, or use async/timeout acquisition supported by the pool while ensuring late-granted connections are still closed properly.

**Do not rely on `Future.cancel(true)` on a thread blocked in `getConnection()` to guarantee connection return:** interrupting the thread may fail to abort the JDBC operation, and a connection could be allocated after the caller gave up waiting. If an async design is mandatory, ensure ownership and closing of the connection even in late-grant or timeout-vs-allocation race scenarios.

## 7. What can `Statement.setQueryTimeout()` do, and what are its limits?

`Statement.setQueryTimeout(int seconds)` applies to statements, including `PreparedStatement` via inheritance from `Statement`.

```java
try (PreparedStatement statement = connection.prepareStatement(
        "SELECT id FROM products WHERE id = ?")) {

    statement.setLong(1, productId);

    int seconds = deadline.queryTimeoutSeconds();
    statement.setQueryTimeout(seconds);

    try (ResultSet rs = statement.executeQuery()) {
        while (rs.next()) {
            deadline.requireTime("processing result rows");
            // Read/map data per business requirements.
        }
    }
}
```

**Technical limitations:**

- The unit is **whole seconds**. If 300 ms remain, setting `1` second can allow SQL to overshoot the request deadline. JDBC has no standard milli/nanosecond parameter for `setQueryTimeout()`.
- `0` means **no query timeout limit**; avoid accidentally rounding remaining time down to `0`.
- JDBC asks the driver to make a best effort to apply the timeout during execution; driver/server implementations vary, and not every driver supports it fully.
- When a statement limit is exceeded, the driver typically throws `SQLTimeoutException` once it attempts cancellation; in practice, other `SQLException`s may appear depending on the product and failure stage.
- Do not assume the timeout covers **connection borrowing, the entire fetch phase, Java data reading, transaction commit, rollback, or connection closing**.
- `setQueryTimeout()` is not an API to bound an entire transaction. Inside a multi-SQL transaction, each statement must receive **the remaining budget**.
- Statements may also face local DBMS limits (e.g., server-level SQL execution limits) that are stricter or looser than the JDBC-requested limit. Verify precedence in the real environment.

If the driver does not support `setQueryTimeout()` and throws `SQLFeatureNotSupportedException`, the application must have a database/driver-appropriate strategy rather than silently dropping deadline control while still claiming strict request bounds.

### Local limit shorter than the request deadline

Suppose a report may take at most 2 seconds even if the request still has 7 seconds left. Combine them:

```java
int requestRemainingSeconds =
        deadline.queryTimeoutSeconds();
int statementLimitSeconds = 2;

statement.setQueryTimeout(
        Math.min(requestRemainingSeconds, statementLimitSeconds));
```

This bounds the statement by both scopes, though still at **second granularity** and not as a strict guarantee of returning before the deadline. If sub-second bounds are needed, investigate database/driver-level timeouts or alternative designs; do not rely on rounding up to create false precision.

## 8. `Connection.setNetworkTimeout()` differs from query timeout

JDBC supports:

```java
import java.sql.Connection;
import java.sql.SQLException;
import java.util.concurrent.Executor;

// connection and executor are managed by the infrastructure layer.
public static void configureNetworkTimeout(
        Connection connection,
        Executor executor,
        int timeoutMillis) throws SQLException {

    connection.setNetworkTimeout(executor, timeoutMillis);
}
```

`setNetworkTimeout(executor, millis)` aims to bound how long the driver waits for network responses during JDBC operations, per driver contract and support. It is **not a safe substitute for `setQueryTimeout()`**:

- Query timeout targets **SQL statements**; network timeout targets **communication operations over the connection**.
- Network timeout may close or render the `Connection` unusable upon expiration. Treat the connection as suspect and let the pool evict it per supported mechanisms.
- The `executor` parameter belongs to the JDBC driver's mechanism for necessary async abort work; do not spawn a new thread pool per SQL statement and forget to close it.
- If altering network timeout on a pooled connection, understand the pool's state-reset policy and never blindly restore state if the connection is broken.
- Some drivers do not fully support the API and may throw `SQLFeatureNotSupportedException`; support depends on driver version.

Therefore, network timeout is usually configured **at the connection infrastructure layer**, alongside socket/driver and pool timeouts. Do not let individual DAOs arbitrarily mutate `setNetworkTimeout()` without clear ownership and cleanup rules.

## 9. `Statement.cancel()` and request cancellation are "requests", not undo confirmations

Suppose the client cancels a request while a query is still running. `Statement.cancel()` is the JDBC API to **propose canceling the current SQL statement**, typically from another thread:

```java
// Assume statement is executing on another thread.
try {
    statement.cancel();
} catch (SQLException cancellationFailure) {
    // Record cancel failure; do not conclude the server stopped.
}
```

Race conditions exist:

```text
Thread A: statement.executeUpdate() ─────────────► completes
Thread B:                      statement.cancel()
                                │
                                └─ cancel request arrives too late
```

Or `cancel()` is sent while the driver/network cannot reach the server; or the server already did partial work, committed, or is processing rollback per transaction semantics. Therefore:

1. **Do not treat `cancel()` returning normally as proof the database rolled back.**
2. **Do not treat client disconnect as proof JDBC/SQL stopped.**
3. If running multiple operations in a transaction, the `Connection` owner must decide rollback and handle rollback errors.
4. If a write/commit was sent and the outcome is unclear, **do not retry blindly**; use an idempotency key, reconciliation, or business-safe write patterns.
5. Never reuse a connection whose transaction state is unknown after timeout/cancel; follow the pool's eviction policy.

An advanced deadline manager can use a **shared `ScheduledExecutorService`** to schedule `cancel()` upon expiration, but must safely coordinate the lifecycles of `Statement`, the cancel task, transaction, and connection. When the statement completes, any pending cancel task must be canceled; races between "query just finished" and "cancel fired" must still be tolerated and handled.

Conceptual sketch, **not a guarantee of timely cancellation**:

```java
// scheduler is a shared ScheduledExecutorService managed by infrastructure.
// statement is already created; deadline is shared across the request.
long remaining = deadline.remainingNanos();
deadline.requireTime("scheduling SQL");

ScheduledFuture<?> cancellation = scheduler.schedule(() -> {
    try {
        statement.cancel();
    } catch (SQLException ignored) {
        // In production, log internally per policy.
    }
}, remaining, TimeUnit.NANOSECONDS);

try {
    // Synchronous call; driver may not respond to cancel immediately.
    statement.execute();
} finally {
    cancellation.cancel(false);
}
```

This snippet uses `ScheduledFuture` and `TimeUnit` (imported from `java.util.concurrent`), and **must not create a separate scheduler per request**. It illustrates passing the same remaining time to a cancel signal, without handling all edge cases of cancel colliding with statement close, broken connections, or SQL continuing on the server. Production code needs dedicated state management, logs/callbacks, and broken-connection handling; in many cases `setQueryTimeout()` plus verified server-side timeouts suffice.

**Interrupting a thread does not equal canceling SQL.** `Future.cancel(true)` sets the interrupt flag on the Java thread, yet how a JDBC driver reacts depends on the implementation. Never rely on interrupts alone to assert a write transaction stopped.

## 10. Multi-step transactions: the deadline must live with the transaction

Suppose an order-placement workflow consists of:

1. Conditionally decrementing inventory.
2. Inserting the order.
3. Writing a business audit log.
4. Committing all three changes.

If the deadline expires after step 2, the service must **roll back** instead of continuing to step 3 or returning success before `commit()` completes.

The transaction template below holds one `Connection` across multiple operations. `reserveInventory(...)`, `insertOrder(...)`, and `insertAudit(...)` are application-defined helpers that **use the passed-in `Connection`** and compute query timeouts from the same `RequestDeadline` before each statement:

```java
public void placeOrder(
        long customerId,
        long productId,
        int quantity,
        RequestDeadline deadline) throws SQLException {

    deadline.requireTime("borrowing for order transaction");

    try (Connection connection = dataSource.getConnection()) {
        deadline.requireTime("starting order transaction");

        boolean originalAutoCommit = connection.getAutoCommit();
        if (!originalAutoCommit) {
            throw new SQLException(
                    "Expected a connection without an active transaction");
        }

        connection.setAutoCommit(false);
        boolean transactionEnded = false;
        Throwable primaryFailure = null;

        try {
            deadline.requireTime("reserving inventory");
            reserveInventory(connection, productId, quantity, deadline);

            deadline.requireTime("inserting order");
            insertOrder(connection, customerId, productId,
                    quantity, deadline);

            deadline.requireTime("writing audit");
            insertAudit(connection, customerId, productId, deadline);

            // Check before commit, though no standard JDBC API
            // enforces a millisecond deadline specifically on commit().
            deadline.requireTime("committing order");
            connection.commit();
            transactionEnded = true;

        } catch (SQLException | RuntimeException | Error failure) {
            primaryFailure = failure;

            if (!transactionEnded) {
                try {
                    connection.rollback();
                    transactionEnded = true;
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
            }
            throw failure;

        } finally {
            // Only restore autoCommit once the transaction is
            // confirmed ended by commit or rollback.
            if (transactionEnded) {
                try {
                    connection.setAutoCommit(originalAutoCommit);
                } catch (SQLException restoreFailure) {
                    if (primaryFailure != null) {
                        primaryFailure.addSuppressed(restoreFailure);
                    } else {
                        throw restoreFailure;
                    }
                }
            }
        }
    }
}
```

This snippet is meant to sit **inside a service class with a `DataSource dataSource` field** and helper methods not shown here, rather than being a standalone runnable class. Cleanup error handling highlights key points:

- The deadline is created **outside the method** and does not restart when the transaction begins.
- All helpers use the **same connection** and must bound each statement from the remaining budget.
- If a step fails or the deadline expires, the code attempts **rollback**. Even when the deadline is exhausted, transaction/resource cleanup must still occur; never skip rollback just because budget ran out.
- After `commit()` succeeds, the transaction ended. After `rollback()` succeeds, `autoCommit` can be restored. If rollback fails, **do not set `autoCommit=true`**, because switching mode can accidentally commit an unrolled-back transaction.
- If `commit()` throws `SQLException` due to connection loss, database state may be **uncertain**; attempting rollback is cleanup, not proof the server did not commit. The service needs reconciliation/idempotency before retrying.
- `close()` on a pooled `Connection` normally returns usage rights to the pool; a broken connection or uncertain transaction must be discarded per the pool's specific mechanism. Eviction cannot be guaranteed through a single generic JDBC setter.

**Deadlines do not replace a transaction manager.** If a framework owns transactions, repositories must never call `commit()`, `rollback()`, or `setAutoCommit(true)` themselves. Integrate propagation/cancellation with the active transaction manager and avoid two layers owning the same transaction.

## 11. Retries must use remaining budget, not create a fresh deadline

A serialization failure or deadlock can be retried under a defined policy. However, if each retry creates a new 3-second deadline, three attempts can stretch to 9 seconds **before counting backoff**, breaking the original limit.

Right mental model:

```text
Request deadline: 3000 ms

Attempt 1: 800 ms  → retriable error
Backoff:   100 ms
Remaining: 2100 ms

Attempt 2: 1500 ms → error
Backoff:   200 ms
Remaining:  400 ms

Attempt 3: check budget, try only if enough remains per policy;
           DO NOT grant another 3000 ms
```

In Java code, keep the same `RequestDeadline`:

```java
for (int attempt = 1; attempt <= 3; attempt++) {
    deadline.requireTime("starting database attempt " + attempt);

    try {
        performWholeTransaction(deadline);
        break;
    } catch (SQLException failure) {
        if (!isRetryableTransactionFailure(failure) || attempt == 3) {
            throw failure;
        }

        long remaining = deadline.remainingNanos();
        if (remaining == 0L) {
            throw failure;
        }

        // Backoff must be capped by the remaining budget.
        // retryDelayNanos and performWholeTransaction are app-defined,
        // not JDBC APIs.
        long delay = Math.min(retryDelayNanos(attempt), remaining);
        TimeUnit.NANOSECONDS.sleep(delay);
    }
}
```

This is **Java pseudocode for a retry loop**: it assumes helpers are defined and the enclosing method handles `InterruptedException` (restoring the interrupt flag or propagating appropriately). In real applications, do not treat every `SQLException` as retriable; `SQLState 40001` in some DBMSs denotes a serialization failure, though you must cross-check driver/database and transaction semantics.

If `performWholeTransaction(...)` sends emails or calls a payment service, rerunning it can cause duplicate effects. Use idempotency, an outbox, or separate external side effects from the DB transaction. In particular, **a timeout right after sending `COMMIT` does not guarantee the transaction did not commit**; retries must rely on reconciliation or idempotency keys, not exception class alone.

### Do not sleep away the entire budget

A useful retry loop must leave time for SQL execution, rollback, and response serialization. If 2 ms remain, calling `sleep(2 ms)` and starting a new transaction is almost pointless. Use a **minimum remaining budget threshold** for starting a new attempt, configured from real latencies. Backoff must also abort when the request receives a cancellation token.

## 12. Timeouts in batches and multi-row reads

### Batching

A single `executeBatch()` call can run many accumulated statements. `Statement.setQueryTimeout()` on a batch **does not provide an exact, uniform whole-request deadline contract across all drivers**. Test whether the timeout applies to the entire batch or individual elements and whether the driver keeps executing after errors.

When `BatchUpdateException` occurs:

- Read `getUpdateCounts()` to inspect what the driver reported.
- Check `getNextException()`, SQLState, and error codes.
- If the whole batch belongs to an uncommitted transaction, the owner decides rollback.
- Do not resend the entire batch without knowing which part ran, committed, and is idempotent.
- If splitting a batch into smaller chunks, set each `executeBatch()` timeout from **the same deadline**, rather than re-granting the initial duration to each chunk.

### Multi-row reading and streaming

Even when `executeQuery()` returns quickly, reading a `ResultSet` can take long due to fetching more rows from the server or Java mapping work:

```java
try (ResultSet rs = statement.executeQuery()) {
    int processed = 0;

    while (rs.next()) {
        if ((processed++ & 127) == 0) {
            deadline.requireTime("mapping ResultSet");
        }

        // Read columns, map DTO, write to output...
    }
}
```

Checking every 128 rows is an **illustrative choice** to amortize clock calls; it does not strictly enforce the deadline if one `rs.next()` blocks long or mapping a single row is heavy. Drivers may fetch in batches; `setFetchSize(...)` is only a hint in many implementations. If tight deadlines are needed during streaming reads, combine driver/network timeouts with a supported cancellation strategy.

Never keep a `ResultSet`, `Statement`, or `Connection` alive across a long user interaction merely because the external client has not finished reading the entire response.

## 13. Catching timeout errors at the right scope and logging enough facts

When a timeout occurs, first identify **which stage it happened in**:

| Stage | Symptoms | Investigation path |
| --- | --- | --- |
| Before acquiring connection | Pool borrow timeout | Active/idle/pending, connection hold duration, max connections |
| Creating physical connection | Login/connect/socket timeout | DNS/TCP/TLS, auth, DB connection limits, driver |
| `executeQuery()`/`executeUpdate()` | `SQLTimeoutException` or driver error | Query plan, lock waits, query timeout, server statement limit |
| Reading `ResultSet` | Fetch/network timeout or app deadline exceeded | Fetch size, large data volume, streaming, network, mapping CPU |
| `commit()` | Timeout/connection loss | Uncertain commit outcome; reconcile, never retry blindly |
| `rollback()` | Transaction cleanup failure | Suspect connection; suppressed info, pool eviction policy |
| `close()` | Connection close/return failure | Pool/driver, try-with-resources suppressed error, leaked resources |

Useful logs/metrics:

- Stable operation names like `orders.reserve`, `orders.insert`; **never log sensitive SQL parameters**.
- `requestDeadlineBudgetMs`, `elapsedMs`, and `remainingMs` when each operation starts.
- `connection.acquire.duration`, `statement.duration`, processed row count, and connection hold duration.
- Pool `active/idle/pending`, borrow timeout count, creation failures, connection validation duration.
- `SQLState`, `SQLException.getErrorCode()`, exception class, rollback/cancel/close errors attached via `addSuppressed()` where appropriate.
- Trace ID tying events across HTTP, service, DAO, and database; never expose raw SQL error messages or connection strings in public responses.

**Do not equate `SQLTimeoutException` with a single database outcome.** An exception thrown by `RequestDeadline.requireTime()` before any SQL ran differs completely from one thrown by the driver while a statement was running; logs should record `stage` explicitly for accurate analysis.

## 14. Testing deadline propagation on real JDBC

Test in an isolated environment with **the exact driver, pool, and database version** intended for production. Java mocks help verify deadline math, yet only integration tests confirm how the database cancels queries, returns results, or handles transactions.

| Scenario | How to exercise | What to verify |
| --- | --- | --- |
| Two queries sharing one deadline | Make first query slow in a controlled way, then run second query | Second query gets **remaining budget**, not original timeout |
| Deadline expires before query | Wait until duration expires, then call DAO | No new SQL sent; clear deadline error reported |
| Pool saturated | Hold all connections in test pool | `getConnection()` waits/times out per pool config; post-borrow `requireTime()` cannot interrupt it |
| Query exceeds limit | Run slow SQL on test DB | Observe `setQueryTimeout()`, exception class, and whether server stops statement |
| Client cancels mid-query | Use app cancel mechanism or `Statement.cancel()` | Do not assume cancel guarantees rollback; resources released |
| Failure right after `INSERT` | Simulate connection drop only in isolated environment | No blind retry; reconciliation/idempotency works |
| Deadline mid-transaction | Step 1 succeeds, then time runs out before step 2 | Transaction rolls back, no partial business commit |
| Rollback fails | Inject controlled failure on test connection | Auto-commit not blindly re-enabled; pool evicts suspect connection |
| Retry with backoff | Induce retriable serialization/deadlock error | All attempts share same deadline and cap attempt count |
| Multi-row ResultSet | Read large data / multi-batch fetch | Deadline checked during mapping and resources closed on time |

### Practice exercises

1. Write a `RequestDeadline` class backed by `System.nanoTime()`. Explain why rounding JDBC timeouts down to `0` is dangerous.
2. Create two DAO methods taking `RequestDeadline`: one `SELECT` and one parameterized `UPDATE`. Measure and log remaining time before each SQL statement.
3. Configure a pool with only two connections. Hold both in two threads and call `getConnection()` from a third thread. Observe how borrow timeout differs from query timeout.
4. Build a two-step transaction; let the deadline expire after the first step and verify rollback in the test database.
5. Test `Statement.cancel()` against a controlled long query. Record exception type, actual time for the driver to return, and subsequent connection state.
6. Implement at most three retries for a driver-confirmed serialization error. Never initialize a new deadline and never retry when commit outcome is uncertain.
7. Write a short report: application deadline, pool borrow timeout, query timeout, driver network timeout, server timeout, test results, and unguaranteed residual risks.

### Self-check questions

- Why does setting `setQueryTimeout(3)` on three SQL statements not guarantee the overall request finishes under 3 seconds?
- Can `RequestDeadline` using `nanoTime()` be sent directly to another machine and compared against that machine's `nanoTime()`?
- If 100 ms remain, does `setQueryTimeout(1)` guarantee the SQL finishes under 100 ms?
- Can `DataSource.setLoginTimeout()` be used to set different per-request pool borrow deadlines?
- If `Statement.cancel()` returns normally, can you conclude the transaction rolled back?
- Why is a timeout error at `commit()` more dangerous than a deadline failure detected **before starting SQL**?
- When retrying after a deadlock, which budget must backoff and the new transaction consume?
- After the deadline expires, why must you still attempt rollback/resource cleanup instead of skipping all cleanup?

## 15. Summary of principles

1. **Create one deadline at the start of the request** and pass it through every service/DAO. Never allocate a fresh full timeout per SQL statement.
2. **Use a monotonic clock** to compute remaining time; never compare `System.nanoTime()` values across different machines.
3. **Separate bounding scopes**: pool wait, connection creation, query, network, transaction, and whole-request deadlines are different clocks.
4. **Use `Statement.setQueryTimeout()` knowingly**: unit is seconds, `0` is unlimited, rounding up does not guarantee exact deadlines.
5. **Never equate cancellation with rollback**: `Statement.cancel()` and interrupts are best-effort signals per driver capability.
6. **Transactions must end explicitly**: commit on success, roll back on error; handle connections with uncertain state per pool policy.
7. **Retries consume the remaining budget** and apply only to safely retriable errors; require idempotency/reconciliation when writes have uncertain outcomes.
8. **Measure and test in real environments**: track acquire time, SQL time, fetch, cancel latency, driver errors, connection hold time, and consumed deadline.

**Conclusion:** in JDBC, propagating deadlines from requests down to individual data operations controls **the time budget of the entire business flow**, rather than merely setting a number of seconds on `PreparedStatement`. By combining monotonic deadlines, pool borrow policies, driver/server timeouts, cancellation handling, and explicit transactions, applications respond far more consistently under heavy load and system faults — while still accepting that timeouts/cancellations do not themselves prove a write operation was undone.
