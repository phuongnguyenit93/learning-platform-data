# Connection pools, timeouts, and interaction with virtual threads

> **Scope:** Java 27 — **Database Access** chapter. This lesson covers the JDBC connection lifecycle, using a connection pool, distinguishing timeout layers, designing tasks with **virtual threads**, and diagnosing connection waits. Only currently supported mechanisms are used; JDBC examples are based on Java SE 27, while HikariCP sections are explicitly noted as a third-party library whose settings must be verified against the deployed version.

## 1. The problem: virtual threads are plentiful, database connections remain finite

Virtual threads allow an application to run many I/O-waiting tasks without dedicating an OS platform thread to each task for the entire wait. However, the number of concurrent **database connections** remains bounded by the database, pool configuration, CPU/disk capacity, and the SQL workload itself.

Consider a service with:

- 5,000 virtual threads handling incoming requests.
- A JDBC connection pool configured for at most 12 connections.
- Each task needing a connection to execute a query.
- Several queries taking noticeable time due to the database or network.

In a model where **each task borrows one connection at a time**, at most roughly 12 tasks can hold connections from this pool simultaneously. Remaining tasks wait for the pool to issue a connection or are rejected when the wait timeout expires.

~~~text
  5,000 request tasks (virtual threads)
                    │
                    ▼
             DataSource.getConnection()
                    │
                    ▼
          ┌───────────────────────┐
          │ JDBC connection pool  │
          │ maxPoolSize = 12      │
          │  ├── 12 borrowed      │──▶ Database
          │  └── rest waiting     │
          └───────────────────────┘
                    │
                    └─ Borrow timeout exceeded → SQLException
~~~

**Virtual threads are not database connections.** Separate three distinct resources:

1. **Virtual thread:** unit representing application work.
2. **JDBC connection:** stateful session with the database, often resource-intensive.
3. **Pool:** connection manager enforcing limits, reuse policies, queuing, validation, and eviction of broken connections.

### 1.1. Questions this lesson answers

After this lesson, you should be able to explain:

- Why `DataSource` **does not mean** every implementation is pooled.
- When `Connection.close()` returns a logical connection to a pool.
- How a pool's `connectionTimeout` differs from `setQueryTimeout` and `setNetworkTimeout`.
- Why a virtual thread waiting on a pool **does not by itself prove carrier pinning**.
- How to choose connection limits from database capacity and connection hold time.
- When a timeout can leave transaction state **uncertain**, forbidding blind retries.
- Which metrics to examine when p95/p99 latency spikes and pool pending requests climb.

## 2. DataSource, Connection, and pool: core concepts

`javax.sql.DataSource` is an interface provided by Java SE in the `java.sql` module. It is a **factory for obtaining connections**, recommended by Oracle documentation over writing direct `DriverManager.getConnection(...)` calls in applications needing configured DataSource management.

There are several kinds of `DataSource` implementations:

- **Basic DataSource:** each call may create a fresh physical connection.
- **Pooled DataSource:** connections participate in a connection pool managed by a pool manager.
- **DataSource with transaction management:** additionally managed for transactions by a framework/container, often with pooling.

**Not every `DataSource` automatically provides a pool.** The interface contract does not mandate a maximum connection count, borrow queue, or specific metrics. Those properties come from the implementation or framework supplying the `DataSource`.

### 2.1. Distinguishing physical connections and logical connections

With a typical pool:

~~~text
Application                 Pool manager                 Database
    │                           │                            │
    ├─ getConnection() ────────▶│                            │
    │                           ├─ pick available connection │
    │◀──── connection handle ───┤                            │
    │                           │                            │
    ├─ prepareStatement(...) ───────────────────────────────▶│
    │◀──────────── ResultSet ────────────────────────────────┤
    │                           │                            │
    ├─ connection.close() ─────▶│ mark connection returned   │
    │                           │ (may keep socket/DB session)│
    └───────────────────────────┴────────────────────────────┘
~~~

The `Connection` your code receives may be a **logical wrapper/proxy**. Calling `close()` on the handle typically means **returning the connection to the pool** if still usable, rather than immediately closing the TCP socket or physical database session.

However, that is a characteristic of a **pooled implementation**, not a promise that `Connection.close()` always returns to a pool. With a basic `DataSource` or `DriverManager`, closing normally releases the physical connection.

**The universal rule:** code that borrows a connection must call `close()` when exiting its ownership scope, ideally via `try-with-resources`. Let the pool decide how physical connections are reused.

### 2.2. Pools do not infinitely scale database transaction throughput

A pool amortizes connection creation/authentication, avoids opening and closing physical connections per operation, and caps DB sessions allocated to the application. It **does not optimize SQL queries**, conjure missing indexes, or increase database CPU/IOPS.

Raising `maximumPoolSize` too high can actually:

- Increase memory pressure and connection-state overhead on the DB.
- Increase contention on DB locks, I/O, and CPU.
- Increase open concurrent transactions and deadlock risk.
- Exceed total allowed DB connections when multiple replicas run.
- Worsen p99 latency even though pool queues appear shorter.

## 3. A request should hold a connection for the smallest reasonable scope

Example of a repository reading a single record without sharing `Connection` across tasks.

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;
import java.util.Optional;
import javax.sql.DataSource;

public final class CustomerRepository {
    private final DataSource dataSource;

    public record Customer(long id, String displayName) {}

    public CustomerRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public Optional<Customer> findById(long id) throws SQLException {
        if (id <= 0) {
            throw new IllegalArgumentException("id must be positive");
        }

        String sql = """
                SELECT id, display_name
                FROM customers
                WHERE id = ?
                """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                     connection.prepareStatement(sql)) {

            statement.setLong(1, id);
            statement.setQueryTimeout(3); // seconds, driver-dependent

            try (ResultSet rows = statement.executeQuery()) {
                if (!rows.next()) {
                    return Optional.empty();
                }
                return Optional.of(new Customer(
                        rows.getLong("id"),
                        rows.getString("display_name")));
            }
        }
    }
}
~~~

**Example contract:**

- `dataSource` is created/configured outside the repository and may be a pooled DataSource.
- Each call to `findById` borrows its own connection only for the duration of execution.
- `PreparedStatement` uses `?` placeholders; input IDs are never concatenated into SQL.
- `setQueryTimeout(3)` requests a statement timeout in **seconds**, subject to JDBC driver/DB support and cancellation behavior.
- `Optional.empty()` indicates a **successful query that found no matching row**.
- Borrow, SQL, timeout, or I/O failures → `SQLException` or appropriate subtype, **never** converted silently into `Optional.empty()`.
- `ResultSet` closes before `PreparedStatement`; statement closes before connection upon exiting `try-with-resources`.

The code above is standard Java 27 JDBC. Running it for real requires a `customers(id, display_name)` schema, a JDBC driver, and a configured `DataSource` matching the database. No embedded database is bundled with Java SE.

### 3.1. Why not store a connection in a repository field?

Flawed design:

~~~java
// Never do this in a repository shared across requests:
class BadRepository {
    private final Connection sharedConnection;

    BadRepository(Connection sharedConnection) {
        this.sharedConnection = sharedConnection;
    }
}
~~~

`Connection` holds session state such as auto-commit, transaction, isolation, and active statements/result sets. Never assume a connection shared concurrently across multiple virtual threads is safe. JDBC driver thread-safety guarantees vary, and sharing one connection easily causes transaction interference.

**Share the `DataSource`**, not a mutable connection across independent requests. Each unit of work borrows a handle, uses it, and returns it promptly.

### 3.2. Never return a ResultSet/Stream backed by a closed connection

Wrong:

~~~java
// Never return ResultSet after connection/statement is closed:
// try (Connection c = ds.getConnection();
//      PreparedStatement ps = c.prepareStatement(sql)) {
//     return ps.executeQuery();
// }
~~~

Once the block exits, resources backing `ResultSet` are closed or invalid. Always **materialize returned data** into records, lists, or domain objects before scope exit. If streaming massive results is required, design explicit ownership and lifecycle across iteration with time bounds and backpressure.

## 4. Borrow–return lifecycle and what exhausts a pool

A connection borrow (*checkout*) typically proceeds as follows:

1. Caller invokes `dataSource.getConnection()`.
2. Pool locates a valid idle connection, or creates one if below maximum and capacity permits.
3. If none is available, caller may **wait** up to the pool's configured limit.
4. Caller receives a logical handle and runs statements/transactions.
5. Caller closes statements/result sets and calls `Connection.close()`.
6. Pool resets/returns/evicts the connection per implementation policy and session state.

Common failure modes:

| Situation | Impact |
| --- | --- |
| Missing `close()` | Connection stays leased, idle count shrinks, other requests stall |
| Long-running transaction | Connection stays busy while not running SQL; may hold DB locks |
| Slow query | Every query holds a connection longer, dropping pool throughput |
| Borrowing connection before calling an HTTP API | Extends hold time while waiting on an external service |
| Pool size too large | DB forced to serve more sessions than optimal |
| Pool size too small for measured workload | Requests queue on acquire despite spare DB headroom |
| Missing or overly long timeout | Queues grow, cascading latency upward to callers |
| No proper timeout/cancellation | Tasks may hang indefinitely |
| Returned connection misses session reset | Subsequent caller inherits unexpected auto-commit/schema/isolation |

**Holding a connection only while actively accessing the DB** is one of the highest-leverage ways to raise concurrency without increasing pool size.

## 5. Timeout layers: similar names, different scopes

“A 5-second database timeout” is an **incomplete specification**. There are multiple distinct wait stages, typically belonging to different components.

| Timeout | Waiting on what? | Typical config level | Unit |
| --- | --- | --- | --- |
| Pool acquisition timeout | Waiting for pool to issue a logical connection | Pool implementation, e.g. HikariCP `connectionTimeout` | Usually ms |
| Database login/connect timeout | Opening physical connection, handshake, DB login | JDBC driver, `DataSource.setLoginTimeout`, driver URL/properties | API dependent, often seconds |
| Connection validation timeout | Verifying physical connection liveness | Pool, `Connection.isValid(timeout)` | API dependent |
| Statement/query timeout | Waiting for statement execution / driver cancel | `Statement.setQueryTimeout(seconds)` | Seconds |
| Network timeout | Waiting on DB response for a JDBC request | `Connection.setNetworkTimeout(executor, milliseconds)` or driver socket settings | ms |
| Transaction timeout | Max active lifetime of a transaction | Framework/transaction manager/DB, no single standard JDBC property | Framework dependent |
| Request/deadline timeout | End-to-end time budget for HTTP/job | App layer/HTTP server/task owner | ms or `Duration` |
| Pool idle timeout | How long an idle connection may remain before retirement | Pool implementation | Usually ms |
| Max lifetime | Maximum age of a physical connection before replacement | Pool implementation | Usually ms |

### 5.1. Three critical traps

**First:** a pool's borrow timeout **does not** cap SQL execution time once a connection is issued.

**Second:** statement query timeout **does not** replace pool borrow timeout. When requests cannot borrow a connection, they fail before creating a statement.

**Third:** a transaction timeout or HTTP request deadline **does not automatically propagate** to every JDBC driver and network call. Verify how your framework and driver propagate timeouts and cancellation.

### 5.2. Request timeline

~~~text
Request starts
    │
    ├── wait for pool connection ───[pool acquisition timeout]
    │
    ├── execute SQL ────────────────[query timeout / network timeout]
    │
    ├── process data
    │
    ├── commit/rollback ────────────[appropriate DB/driver timeout]
    │
    └── respond
          │
          └────────────────[end-to-end request deadline]──────────
~~~

A request can take **longer** than a query timeout because it also includes borrow wait, result mapping, commit, and other steps. Setting `queryTimeout=3` seconds does not mean `requestDeadline=3` seconds.

## 6. Java SE 27 JDBC timeout APIs

### 6.1. DataSource.setLoginTimeout(int seconds)

~~~java
import javax.sql.DataSource;

static void configureLoginTimeout(DataSource source)
        throws java.sql.SQLException {
    source.setLoginTimeout(5); // seconds
}
~~~

`setLoginTimeout(5)` sets the limit the DataSource/driver uses when attempting to **establish a DB connection** per the JDBC contract. A value of 0 means using the default system timeout if any; otherwise no limit.

Do not confuse this API with HikariCP's `connectionTimeout`: the latter usually controls **how long a client waits to borrow a connection from the pool**. With a pooled DataSource, verify how both timeouts apply per the implementation and driver.

### 6.2. Statement.setQueryTimeout(int seconds)

~~~java
try (var connection = dataSource.getConnection();
     var statement = connection.prepareStatement(
             "SELECT display_name FROM customers WHERE id = ?")) {

    statement.setLong(1, 42L);
    statement.setQueryTimeout(3); // seconds

    try (var rows = statement.executeQuery()) {
        while (rows.next()) {
            System.out.println(rows.getString(1));
        }
    }
}
~~~

This snippet sits inside a method with `dataSource` and `SQLException` handling; it is not a standalone class to copy verbatim.

`Statement.setQueryTimeout` sets the number of **seconds** the driver waits for a statement to execute; upon expiry, the driver at least attempts to cancel the statement and may throw `SQLTimeoutException`. Server-side cancellation, whether the connection remains usable, and exact timing precision depend on the driver/DB.

**Never assume SQL cancellation completes instantaneously**, or that written data was not committed merely because the caller caught an exception. For write transactions, inspect transaction state explicitly.

### 6.3. Connection.setNetworkTimeout(Executor, milliseconds)

~~~java
import java.sql.Connection;
import java.util.concurrent.Executor;

static void configureNetworkTimeout(
        Connection connection,
        Executor timeoutExecutor) throws java.sql.SQLException {

    connection.setNetworkTimeout(timeoutExecutor, 5_000); // ms
}
~~~

`setNetworkTimeout` bounds how long the driver waits for a database response to a JDBC request, per the driver contract. It is a stronger hammer than query timeout: when exceeded, the driver may mark the connection **closed and unusable**, because network state may no longer permit safe reuse.

- **Unit is milliseconds**, unlike `setQueryTimeout`.
- Requires an appropriate `Executor`; the snippet accepts an externally managed executor.
- Drivers may not support this API and throw `SQLFeatureNotSupportedException`.
- Not an end-to-end deadline for the whole request.
- Changing timeouts on a pooled connection interacts with the pool's and driver's **session state reset**; do not override it arbitrarily if a framework already manages it.

Per the Javadoc, network timeout is designed for situations where DB responses stall indefinitely due to network failures. Set it higher than normal business timeouts where appropriate so query/transaction timeouts have a chance to fire first.

### 6.4. Distinguishing timeouts, cancellation, and SQL errors

In JDBC:

- `SQLTimeoutException` indicates the driver detected the corresponding timeout limit and initiated cancellation per contract.
- `SQLException` can stem from many causes (closed connection, schema error, permissions, deadlocks, protocol errors...).
- A pool may throw a `SQLException` subtype when **waiting too long to borrow a connection**; do not assume the exact subtype is identical across all pools.
- `Statement.cancel()` only requests cancellation where supported by the DBMS and driver.
- `Thread.interrupt()` or `Future.cancel(true)` does not guarantee that every blocking JDBC call aborts immediately.

When deciding on retries, classify by **SQLState, vendor error code, transaction boundary, and idempotency**, never merely by whether the exception class name contains “timeout.”

## 7. Configuring a pool with HikariCP: clearly scoped example

**HikariCP is a third-party library**, not part of Java SE 27. To run this example, declare a current HikariCP version compatible with your JDK, JDBC driver, and database in your dependency manager.

Example initializing a pool in the composition root (where application dependencies are wired):

~~~java
import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;
import java.util.Objects;

public final class DataSources {
    private DataSources() {}

    public static HikariDataSource createFromEnvironment() {
        String url = Objects.requireNonNull(
                System.getenv("DB_JDBC_URL"), "DB_JDBC_URL");
        String username = Objects.requireNonNull(
                System.getenv("DB_USERNAME"), "DB_USERNAME");
        String password = Objects.requireNonNull(
                System.getenv("DB_PASSWORD"), "DB_PASSWORD");

        var config = new HikariConfig();
        config.setJdbcUrl(url);
        config.setUsername(username);
        config.setPassword(password);

        config.setPoolName("orders-pool");
        config.setMaximumPoolSize(12);
        config.setConnectionTimeout(1_500); // ms: wait for pool borrow
        config.setValidationTimeout(1_000); // ms: validation
        config.setMaxLifetime(1_500_000);   // ms: illustrative

        return new HikariDataSource(config);
    }
}
~~~

**These numbers illustrate configuration only; they are not defaults or recommended production values.** Verify your HikariCP version and DB conditions before choosing values. For instance, `validationTimeout` must satisfy HikariCP constraints and not exceed `connectionTimeout` per official guidance.

In a small application, pool lifetime can be managed like this:

~~~java
public class App {
    public static void main(String[] args) throws Exception {
        try (var dataSource = DataSources.createFromEnvironment()) {
            var repository = new CustomerRepository(dataSource);
            System.out.println(repository.findById(42L));
        } // shut down pool when the application exits
    }
}
~~~

**Distinct ownership:**

- `HikariDataSource` is the pool living across the lifetime of the application or a managed component.
- `Connection` is a **short-lived borrowed handle** per operation/transaction.
- Repositories only **hold a reference to `DataSource`** and must never call `close()` on the `DataSource` per query.
- Closing the pool while requests are still running must coordinate with graceful shutdown.
- Never log passwords or embed real credentials in source code.

### 7.1. Common HikariCP properties

| Property | Role | Common pitfall |
| --- | --- | --- |
| `maximumPoolSize` | Caps total pool connections (idle + active) | Never scale proportionally to virtual thread count |
| `minimumIdle` | Target number of idle connections | When unset, behavior depends on HikariCP version defaults |
| `connectionTimeout` | Max wait for a caller borrowing a connection | **Does not cap query duration** |
| `validationTimeout` | Max duration for validation checks | Does not replace query timeout |
| `maxLifetime` | Max lifetime before a connection retires | Does not forcibly kill an active leased connection mid-transaction |
| `idleTimeout` | Idle duration before a connection may retire | May have no effect when running a fixed-size pool |
| `keepaliveTime` | Periodically checks some **idle** connections | Does not fix hung queries or active leased connections |
| `leakDetectionThreshold` | Warns when a handle is held too long | **Not** an enforced connection-reclaim timeout |

Exact meanings and constraints can change between releases. Verify settings against the official README and docs at `github.com/brettwooldridge/HikariCP`, together with your JDBC driver documentation.

### 7.2. Why maxLifetime must account for database-side timeouts

Physical connections can be terminated by the server, proxies/load balancers, firewalls, or session age limits. Pools should generally validate and retire connections **before or in alignment with** infrastructure timeouts to avoid handing out stale connections.

However:

- A connection currently **borrowed** should not be severed by the pool simply for hitting normal age; HikariCP retires it per pool contract.
- `maxLifetime` **does not** replace statement/network timeouts.
- `keepaliveTime` does not guarantee a database session can never die.
- A connection can drop **at any moment**, even right after passing pool validation.

The application still must handle `SQLException` sensibly and define clear transaction boundaries.

## 8. How do virtual threads interact with a pool?

In Java 27, virtual threads suit readable synchronous-style JDBC code:

~~~java
var customer = repository.findById(customerId);
~~~

When blocking on unmount-capable I/O, the JDK can suspend the virtual thread and use the carrier thread for other work. Still, JDBC interaction **depends on how the driver performs I/O, native calls, and internal synchronization**. There is no blanket guarantee that every driver/version unmounts optimally in all cases.

### 8.1. A virtual thread can wait on a connection without holding a platform thread

Modern pools typically implement connection waiting using synchronization primitives. While a virtual thread waits on the pool to grant a connection, it does not necessarily occupy a carrier thread during the wait.

Example:

~~~text
Tasks 1-10 ──────▶ borrow 10 connections ──▶ run SQL
Tasks 11-1000 ───▶ wait on pool (queued/pending)
                       │
                       ├─ connection returned → proceed
                       └─ wait timeout expires → pool acquisition timeout
~~~

Oracle Java SE 27 notes explicitly that **database connection pools themselves serve as a semaphore**. A pool capped at 10 connections already bounds concurrent tasks using connections; you normally **do not need another semaphore with the exact same limit in front of the pool**.

Note: waiting **is not resource-free**. Deep queues still consume memory for task state, request contexts, open HTTP sockets, and can elevate tail latency.

### 8.2. Do not create a fixed virtual-thread pool just to throttle the DB

Never use virtual threads as a fixed worker pool modeled after platform-thread pools:

~~~java
// Do not aim for "only 10 virtual threads to protect 10 DB connections."
// A virtual thread represents a single task with its own lifetime.
~~~

When running many independent tasks, use `Executors.newVirtualThreadPerTaskExecutor()` or a properly configured framework; the connection pool limits leased connections on its own.

Example spawning independent tasks and collecting results:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import javax.sql.DataSource;

public final class CustomerBatchLookup {
    public static List<Optional<CustomerRepository.Customer>> lookupAll(
            DataSource dataSource,
            List<Long> customerIds)
            throws InterruptedException, ExecutionException {

        var repository = new CustomerRepository(dataSource);

        try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
            var futures = new ArrayList<
                    Future<Optional<CustomerRepository.Customer>>>();

            for (long id : customerIds) {
                futures.add(executor.submit(() -> repository.findById(id)));
            }

            var results = new ArrayList<
                    Optional<CustomerRepository.Customer>>();

            for (var future : futures) {
                results.add(future.get()); // Do not ignore exceptions
            }

            return List.copyOf(results);
        }
    }
}
~~~

Here `CustomerRepository` comes from Section 3 and all tasks share the **`DataSource`**, not a **`Connection`**. `Future.get()` may throw `ExecutionException` wrapping JDBC errors from tasks; on success, the code waits for all results.

**Limitations of the example:** if one task fails, the method can throw before draining remaining futures; `executor.close()` waits for remaining tasks per contract without custom cancellation or error aggregation. For huge batches or tight latency budgets, bound submitted tasks, handle fail-fast/cancellation, and protect memory explicitly. Virtual threads are cheaper than platform threads, **not free to spawn unbounded requests or futures**.

### 8.3. When is an additional semaphore useful?

If a pool already caps connections, placing `Semaphore(10)` right in front of a 10-connection pool usually just builds **two queues**.

A dedicated semaphore makes sense when protecting a **different resource or budget**:

- An external payment API that tolerates only 5 concurrent calls.
- An endpoint running **very heavy** DB work that needs a stricter budget than the overall pool.
- A tenant requiring an isolated concurrency quota separate from other tenants.
- Background workloads leaving capacity reserved for interactive traffic.

When using a semaphore, define clearly **which resource** is gated, permit acquisition timeouts, cancellation, and where wait times are measured.

~~~java
import java.util.concurrent.Callable;
import java.util.concurrent.Semaphore;

public final class LimitedHeavyOperation {
    private final Semaphore permits = new Semaphore(3);

    public <T> T run(Callable<T> work) throws Exception {
        permits.acquire(); // interruptible
        try {
            return work.call();
        } finally {
            permits.release();
        }
    }
}
~~~

Never accidentally stack two identical semaphore/pool queues; whenever multiple queues exist, monitor both to find the real bottleneck.

## 9. Transactions increase connection hold time

A connection used in a transaction can hold more DB resources than a simple read-only query: transaction state, locks, and a pool slot.

Wrong lifetime example:

~~~java
// Never do this unless the HTTP call genuinely belongs inside a DB transaction:
// try (Connection c = dataSource.getConnection()) {
//     c.setAutoCommit(false);
//     callExternalPaymentGateway();  // Can time out for seconds
//     updateDatabase(c);
//     c.commit();
// }
~~~

The connection stays leased while waiting on an HTTP API. With 12 connections and all tasks waiting on external services inside transactions, the pool saturates while the database executes almost no SQL.

### 9.1. Scoping principles

- Borrow a connection **right before DB access is needed**.
- Finish statements/result sets before returning the connection.
- For transactions, explicitly `commit` or `rollback` per contract before closing.
- Never hold a connection while performing remote I/O that need not belong to the same atomic unit.
- Never pass a `Connection` to multiple virtual threads to operate concurrently on the same session.
- When business steps span a DB and external services, design appropriate transaction/outbox/saga/idempotency workflows; **JDBC transactions do not cover HTTP calls**.

### 9.2. Transaction example with rollback and suppressed exceptions

The following illustrates transferring an amount in minor currency units (e.g., cents). The schema assumes `accounts(id, balance_cents)` with sufficient numeric range. The transaction executes two `UPDATE`s with no remote calls.

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.Objects;
import javax.sql.DataSource;

public final class TransferRepository {
    private final DataSource dataSource;

    public TransferRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public void transfer(long fromId, long toId, long cents)
            throws SQLException {

        if (fromId <= 0 || toId <= 0 || fromId == toId
                || cents <= 0) {
            throw new IllegalArgumentException("Invalid transfer");
        }

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);

            try {
                String debitSql = """
                        UPDATE accounts
                        SET balance_cents = balance_cents - ?
                        WHERE id = ? AND balance_cents >= ?
                        """;
                String creditSql = """
                        UPDATE accounts
                        SET balance_cents = balance_cents + ?
                        WHERE id = ?
                        """;

                try (PreparedStatement debit =
                             connection.prepareStatement(debitSql);
                     PreparedStatement credit =
                             connection.prepareStatement(creditSql)) {

                    debit.setQueryTimeout(5);
                    debit.setLong(1, cents);
                    debit.setLong(2, fromId);
                    debit.setLong(3, cents);

                    if (debit.executeUpdate() != 1) {
                        throw new IllegalStateException(
                                "Source missing or insufficient funds");
                    }

                    credit.setQueryTimeout(5);
                    credit.setLong(1, cents);
                    credit.setLong(2, toId);

                    if (credit.executeUpdate() != 1) {
                        throw new IllegalStateException(
                                "Destination account not found");
                    }
                }

                connection.commit();
            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }
}
~~~

**Reading the example accurately:**

- `DataSource.getConnection()` borrows a connection; `try-with-resources` closes/returns it on scope exit.
- `setAutoCommit(false)` creates a caller-managed transaction instead of using default auto-commit across two steps requiring atomicity.
- Both `UPDATE`s must succeed before `commit()`.
- If execution or validation throws, the code attempts `rollback()` and preserves any rollback failure in `suppressed`.
- Drivers/pools/frameworks may reset connection state on handle return; when application code manages connections directly, verify your pool's return/rollback/autoCommit policy.
- This transaction **does not replace** DB constraints, validation, deadlock handling, monetary arithmetic rules, or isolation policies. Production operations must be tested on the deployed DBMS.
- If `commit()` times out or loses connectivity, the caller may **not know whether the transaction committed**. Attempting rollback after a commit error does not prove the DB reverted. Never auto-retry transfers without idempotency and reconciliation.

## 10. End-to-end deadlines and cancellation

Suppose an HTTP request has a **2-second** budget. An illustrative budget breakdown:

~~~text
Request deadline (2,000 ms)
  ├─ Pool wait                  200 ms
  ├─ SQL + fetch results        900 ms
  ├─ Mapping / business logic   200 ms
  ├─ Response                   100 ms
  └─ Variance margin            600 ms
~~~

These figures are **illustrative target budgets**, not limits automatically enforced by JDBC. They take effect only when the application enforces deadlines across steps and configures compatible pool/driver settings.

### 10.1. Which timeout should fire first?

In many setups:

- **Pool borrow timeout** should be short enough so requests do not pile up indefinitely in queues during overload.
- **Query timeout** should reflect the maximum acceptable SQL runtime, accounting for driver timeout granularity.
- **Network timeout** serves as the last line of defense when DB communication stalls badly.
- **Request deadline** must encompass borrowing, SQL, commit/rollback, and other work.

There is no single “right order for every system.” Still, having a short request deadline while JDBC calls can hang much longer without effective cancellation is dangerous.

### 10.2. Timeouts do not mean rollback succeeded

A timeout can fire:

- Before a connection was borrowed: the query never started.
- While a statement is running: the DB may have processed **part** or all of it before cancellation.
- After the DB committed but before the client received confirmation: the outcome may be **ambiguous**.
- During a network failure on the connection: the connection may no longer be safe to use.

Therefore, write APIs need idempotent retry semantics (request IDs/unique constraints), transactional boundaries, and reconciliation policies. Never equate every `SQLTimeoutException` with “nothing happened.”

### 10.3. Virtual-thread interruption

Virtual threads obey `Thread.interrupt()` and task cancellation, yet the JDBC driver determines how far blocking inside the driver responds to interrupts. For instance, `Future.cancel(true)` **requests** interruption; it does not guarantee the server aborts SQL and releases the DB connection instantaneously.

When handling `InterruptedException` in the application layer:

~~~java
try {
    doInterruptibleWork();
} catch (InterruptedException failure) {
    Thread.currentThread().interrupt();
    return;
}
~~~

This snippet shows interruption policy; `doInterruptibleWork()` is an illustrative interruptible method. Never catch and swallow interruptions to “stabilize” timeouts, as that can keep tasks and connections alive past allowed limits.

## 11. Sizing a connection pool: based on database capacity, not thread count

Pool size is a **database resource decision**. No single formula fits all workloads. Variables to measure:

- DB CPU count, concurrency capacity, I/O, and connection limits.
- Request rate hitting the DB; read/write ratio.
- Connection **hold time** (including transactions, result mapping, and non-SQL work).
- Number of application replicas, background workers, and admin tools sharing the DB.
- Lock contention, transaction isolation, deadlocks, query plans, and indexes.
- Latency SLAs and pool queuing capacity during traffic spikes.

### 11.1. Total connection budget across multiple replicas

Suppose the DB allows at most 100 sessions, reserving 20 for maintenance, administration, background jobs, and miscellaneous clients. Four application replicas share the remainder:

~~~text
DB maximum connections: 100
  ├─ Reserved outside app replicas: 20
  └─ Budget for app replicas:       80

With 4 replicas:
  4 × maxPoolSize(12) = 48 maximum connections from this pool group.
~~~

**48** stays under 80, yet that does not mean 12 is optimal. The DB might hit peak throughput at fewer active queries, or traffic might not utilize all 12 connections. With multiple pools, batch jobs, or horizontal scaling, compute the **grand total**:

~~~text
Σ(maxPoolSize of each pool/replica) + other clients
    ≤ Actual DB connection budget
~~~

For multi-tenant workloads or pools targeting multiple databases/clusters, budget separately **per backend**. Never allocate 100% of the DB's declared max connections to primary request traffic without headroom.

### 11.2. Estimating concurrency from connection hold time

A steady-state heuristic uses **Little's law**:

`L ≈ λ × W`

Where:

- `L`: average number of concurrently borrowed connections.
- `λ`: rate of tasks **actually borrowing a DB connection** per second.
- `W`: average duration each task holds a connection, in seconds.

Example:

~~~text
200 DB operations / second
× 0.04 seconds holding connection / operation
≈ 8 average active connections
~~~

8 is **not** a recommendation to set pool size to 8: traffic arrives in bursts, hold times have long tails, and queries hit contention and error spikes. Inspect **p95/p99 borrow wait**, active usage, queue depth, and DB metrics before choosing headroom.

**Measure W from connection borrow to connection return**, not total HTTP request duration when the request performs other work.

### 11.3. Why raising pool size can slow everything down

If the DB is CPU/IOPS-bound or transactions contend on shared rows:

- Adding connections increases SQL tasks competing for resources.
- Queries wait longer on DB locks.
- Longer transactions hold connections and locks even longer.
- Per-operation latency rises, keeping active connections occupied longer.
- Pool queues can actually grow despite increasing pool size.

This is a negative feedback loop: **more connections → slower DB → longer hold times → connection starvation again**. Fixes include optimizing SQL/indexes, shortening transactions, appropriate batching, bounding concurrency, or offloading read workloads rather than endlessly increasing connections.

## 12. Production metrics and tracing

A useful dashboard separates **pool wait** from **query duration**, **connection hold time**, and **database-side waits**.

| Metric | Meaning | Question to answer |
| --- | --- | --- |
| Active connections | Number of currently borrowed handles | Is the pool frequently hitting maximum? |
| Idle connections | Connections ready for immediate use | Can new requests be served right away? |
| Pending/waiting acquisition | Tasks waiting for a connection | Is a persistent queue forming? |
| Total connections | Total active + idle per pool | Is the pool creating/retiring connections abnormally? |
| Connection acquire duration | Time spent in `getConnection()` | Is the bottleneck **before SQL even runs**? |
| Connection usage/hold duration | Time from borrow to return | Are transactions/callbacks holding connections too long? |
| Query execution duration | SQL, DB, and network time | Is the query slow or the acquire slow? |
| Acquisition timeout count | Failures to obtain a connection in time | Overload, leaks, or misconfigured pool? |
| Connection creation/validation failures | Inability to open or validate connections | DB restart, network, credentials, limits? |
| Leak detection warnings | Handles held past threshold | Real leak or legitimate slow query/transaction? |
| DB active sessions/locks | Database-side load and locking | Does the DB still have headroom? |
| Request p50/p95/p99, error rate | End-to-end user experience | Did a pool change improve the SLA? |

### 12.1. Measuring borrow duration with a monotonic clock

~~~java
import java.sql.Connection;
import java.sql.SQLException;
import java.util.concurrent.TimeUnit;
import javax.sql.DataSource;

static void runOperation(DataSource source) throws SQLException {
    long startNanos = System.nanoTime();

    try (Connection connection = source.getConnection()) {
        long borrowNanos = System.nanoTime() - startNanos;
        System.out.println("borrowMs="
                + TimeUnit.NANOSECONDS.toMillis(borrowNanos));

        // Execute database work within this connection scope.
    }
}
~~~

`System.nanoTime()` fits measuring **elapsed time** because it does not depend on wall-clock time. In production, tag metrics with useful low-cardinality labels like pool/service/operation, avoiding high-cardinality labels like per-request IDs or SQL containing input values.

### 12.2. HikariCP Pool MXBean (when using HikariCP)

Point-in-time gauges can be read via `HikariPoolMXBean`:

~~~java
import com.zaxxer.hikari.HikariDataSource;
import com.zaxxer.hikari.HikariPoolMXBean;

static void printPoolState(HikariDataSource pool) {
    HikariPoolMXBean stats = pool.getHikariPoolMXBean();
    if (stats == null) {
        return; // Pool not yet initialized or unavailable
    }

    System.out.println("active=" + stats.getActiveConnections());
    System.out.println("idle=" + stats.getIdleConnections());
    System.out.println("waiting=" + stats.getThreadsAwaitingConnection());
    System.out.println("total=" + stats.getTotalConnections());
}
~~~

These are **point-in-time** values that can change right after reading. They are neither transactionally consistent snapshots nor substitutes for acquisition/usage duration histograms. Production deployments typically export metrics via Micrometer/Prometheus/JMX or their monitoring stack rather than printing to stdout.

**Never** capture metrics by logging full JDBC connection URLs if those URLs contain credentials or tokens.

### 12.3. Virtual thread metrics and JFR

When running virtual threads, also observe:

- Running/waiting task counts, request queues, and cancellations.
- CPU utilization and GC pauses.
- `jdk.VirtualThreadPinned` from JFR when investigating carrier pinning.
- Thread dumps and `jcmd Thread.vthread_scheduler` to inspect scheduler state when scheduling issues are suspected.
- JDBC driver/DB metrics and pool acquisition metrics to pinpoint the true source of blocking.

**A virtual thread in `WAITING` inside `getConnection()` is not enough to conclude a scheduler or JVM bug.** It may simply be waiting per the pool's contract.

## 13. Java 27, JDBC drivers, and pinning

In JDK 21–23, certain blocking operations performed while a virtual thread held an intrinsic monitor could pin the carrier thread. **Starting in JDK 24, JEP 491 updated synchronized monitors**, allowing virtual threads to block and unmount properly without pinning **merely for holding `synchronized`**.

Therefore, on **Java 27**:

- Do not automatically assume a driver using `synchronized` is incompatible with virtual threads.
- Do not rewrite all `synchronized` code to `ReentrantLock` solely based on JDK 21–23 advice.
- Still watch **lock contention**: a monitor still allows only one thread at a time, so long critical sections can stall other tasks.
- Native/JNI/foreign function frames and certain VM conditions can still pin carriers.
- A JDBC driver with specific native/network behavior can still affect carriers; test on your exact driver, JDK, and DB versions.
- DB connection pool contention and carrier pinning **are two separate problems** and must not be conflated.

### 13.1. Symptoms and diagnosis

| Symptom | Evidence | Action |
| --- | --- | --- |
| Pool active = max; waiting rising; few JFR pinned events | Pool metrics, query/hold time | Shorten connection hold, optimize DB, adjust capacity with benchmarks |
| Frequent long pinned events, stack reaching native/VM | JFR `jdk.VirtualThreadPinned`, reason/stack | Investigate native callback/driver or unmounting blocker |
| Frequent monitor enter waits | JFR `jdk.JavaMonitorEnter`, thread dump | Reduce contention while preserving invariants |
| High DB CPU, rising query latency | DB metrics, SQL profiles, locks | Optimize queries or lower DB concurrency |
| Acquire timeouts while active is low | Pool creation/validation errors, connectivity | Check physical connectivity, DB restarts, credentials, networking |
| Request timeout before query starts | Borrow wait and request deadline | Inspect pool queue and admission control |
| Query timeout after successful borrow | Driver SQL timeout, DB execution | Inspect query plans/indexes, cancellation, and transaction outcome |

Never conclude “few pinned events means no blocking”: most virtual-thread-friendly blocking unmounts cleanly.

### 13.2. Taking proper thread dumps

Run JDK diagnostics with appropriate permissions on the **target JVM process**:

~~~text
jcmd <pid> VM.version
jcmd <pid> Thread.dump_to_file -format=json threads.json
jcmd <pid> Thread.vthread_scheduler
~~~

For a JFR recording:

~~~text
jcmd <pid> JFR.start name=DbWait settings=profile duration=60s filename=db-wait.jfr
jfr print --events jdk.VirtualThreadPinned,jdk.SocketRead,jdk.JavaMonitorEnter db-wait.jfr
~~~

This is an **example runbook**; adjust capture timing, output directories, and permissions. For severe pinning, inspect stacks and reasons; for pool exhaustion, prioritize **pool pending/acquire times and DB-side diagnostics**.

## 14. Step-by-step investigation when the pool reports “connection timeout”

Suppose a service throws a connection borrow error after 1.5 seconds. Systematic triage:

### Step 1 — Separate acquire timeouts from query timeouts

Inspect the stack trace:

- Exception inside `dataSource.getConnection()` → suspect pool acquisition or connection creation.
- Exception inside `statement.executeQuery()`/`executeUpdate()` → suspect query, network, or DB.
- Exception inside `commit()` → check for **ambiguous transaction outcomes**.

Never lump all three into an untagged `db_timeout` counter on a dashboard.

### Step 2 — Inspect pool state at the time of failure

Collect:

- `active`, `idle`, `total`, `waiting`.
- Maximum pool size, acquisition timeout, and validation timeout.
- Connection usage duration and acquisition duration.
- New connection creation rates and creation/validation failures.

If `active == maximumPoolSize` and `waiting` is high, the pool may be exhausted. However, if active is low and total does not grow, investigate DB/network/validation failures or pool config rather than raising maximum size.

### Step 3 — Find where connections are held too long

Common culprits:

- Transactions with slow queries or DB lock waits.
- ORM transactions opened before calling an HTTP API.
- Unclosed `ResultSet`/`Statement`/`Connection` handles.
- Heavy data mapping while still holding a connection.
- Tasks with wait loops lacking timeouts.
- Database failovers slowing validation or new connection creation.

Correlate stack traces, pool leak warnings, tracing spans, and DB active sessions over the **same timestamp window**.

### Step 4 — Check total database load

On the database:

- Connection count and `idle-in-transaction` sessions.
- Query latency, execution plans, and slow query logs.
- Lock waits, deadlocks, and transaction durations.
- CPU, IOPS, storage queues, and network errors.
- Connection limits and all other clients sharing the DB.

Even a 12-slot pool can overload a DB with heavy queries; even a 100-slot pool can drain quickly if 100 connections sit idle inside long transactions.

### Step 5 — Apply the right fix

- Real leak → ensure `close()` on all handles and fix ownership.
- Long hold time → shorten transactions, keep non-DB I/O out of scope.
- Slow queries → tune SQL/indexes and transactions.
- Pool undersized while DB has headroom → cautiously test raising size with benchmarks.
- DB overloaded → throttle concurrency, add admission control, or use caches/read replicas where appropriate.
- Connection/validation errors → fix networking, credentials, failover, and driver settings.
- Heavy request backlog → enforce deadlines, queue bounds, and observable load shedding.
- Proven native pinning → investigate the driver/native code path rather than labeling every acquire wait as pinning.

### Step 6 — Compare before and after

Do not declare victory solely because acquisition timeouts disappeared. Check:

- Throughput and request p95/p99.
- DB CPU, lock waits, and slow SQL.
- Pool pending/active/idle counts and hold times.
- Error rate, retry count, and timeout count.
- Driver/JFR scheduler/pinning events if relevant.

**The goal is end-to-end stability**, not maximizing active connection counts.

## 15. Testing pool + virtual threads together

Tests should validate concurrency contracts, timeouts, and resource ownership.

### 15.1. Scenarios to verify

1. **Borrow/return:** borrowing and closing a connection decrements active count per pool metrics.
2. **Pool limit:** concurrent tasks never exceed the configured maximum physical connections.
3. **Acquisition timeout:** when all connections are leased, new borrowers wait and fail per pool policy.
4. **Query timeout:** slow SQL triggers configured driver/DB timeout; exception and connection usability are verified.
5. **Interrupted task:** canceling a waiting task checks how the driver/pool honors cancellation per contract.
6. **Exception path:** SQL errors, mapping errors, or runtime exceptions never leak connections.
7. **Transaction rollback:** a failing update never leaves half-committed data.
8. **Commit ambiguity:** connection drop during commit does not trigger uncontrolled retries.
9. **Pool shutdown:** graceful shutdown stops accepting new tasks and drains in-flight critical work.
10. **Multi-replica load:** combined DB connections across instances stay within budget.

### 15.2. Minimal pool capacity test scenario

Suppose a test pool is capped at **2 connections**:

~~~text
Task A borrows connection 1 and holds at a barrier
Task B borrows connection 2 and holds at the same barrier
Task C calls getConnection() while the pool is full
    → Task C waits up to acquire timeout

When A returns its connection:
    → C borrows it and proceeds

When neither A nor B returns within the allowed time:
    → C fails with a pool acquisition timeout
~~~

Tests can use `CountDownLatch` to deterministically reproduce “two connections currently leased,” rather than relying on `Thread.sleep` or flaky timing. When testing against a real database, use a dedicated schema/instance so production traffic is never disturbed.

**Never** assert that an acquisition timeout fires at an exact millisecond like 1,500 ms: schedulers, I/O, and timeout implementation policies have jitter. Assert a reasonable time window and expected error type/cause.

### 15.3. Do not test only single isolated queries

One fast query does not prove a pool survives 500 concurrent requests. Test:

- Fraction of requests hitting the DB.
- Borrow times on both success and failure paths.
- Transaction durations under load.
- Result row counts and mapping/serialization times.
- Retry storms following network hiccups.
- Load from batch/background jobs sharing the pool.
- Impact of `maxPoolSize` and replica counts on the DB.

## 16. Anti-patterns to avoid

| Anti-pattern | Why it is wrong | Replacement |
| --- | --- | --- |
| “10,000 virtual threads need 10,000 DB connections” | Virtual threads and connections are distinct resources | Size pool to DB capacity and measured usage |
| Setting pool size to CPU core count blindly | Core count ignores queries, locks, I/O, and replicas | Load test and track metrics |
| Creating a new `DataSource`/pool per request | Spikes sessions and pool creation/teardown overhead | Single managed pool matching application lifetime |
| Calling `DriverManager.getConnection()` per request thinking it pools | DriverManager is not a pooling abstraction | Use a pooled DataSource when needed |
| Storing `Connection` as a mutable singleton | Transaction/statement interference and leaks | Share `DataSource`, borrow per scope |
| Skipping `Connection.close()` expecting pool auto-reclaim | Pool steadily exhausts | `try-with-resources` |
| Calling `dataSource.close()` after every query | Destroys the shared pool for other requests | Close only during owner shutdown |
| Holding connections during external API calls | Inflates hold time, exhausts pool | Narrow transactions to actual DB scope |
| Treating pool `connectionTimeout` as query timeout | Queries can still run far longer | Configure statement/driver timeouts separately |
| Treating `setQueryTimeout` as pool borrow timeout | Does not bound `getConnection()` | Configure pool acquisition timeout |
| Setting network timeout too short | Drops valid long-running operations | Choose from driver/DB SLAs and align deadlines |
| Catching all `SQLException` and returning empty | Masks infrastructure failure as missing data | Classify errors; propagate causes |
| Retrying writes after timeout without idempotency | Risks repeating committed transactions | Request IDs / DB constraints / reconciliation |
| Adding a semaphore identical to pool size | Two queues, harder observability | Rely on the pool; separate semaphore only for a different budget |
| Raising pool size when DB CPU/locks are saturated | Slows DB down further | Optimize DB or throttle concurrency |
| Running JDBC calls across multiple threads on one Connection | No general thread-safety contract; shared transaction | One connection owned per unit of work |
| Thinking virtual thread `WAITING` means carrier pinning | Many waits unmount properly | JFR + pool metrics + thread dumps |
| Relying on `-Djdk.tracePinnedThreads` for Java 27 | Legacy advice for JDK 21–23 | JFR `jdk.VirtualThreadPinned` on JDK 24+ |
| Relying on leak warnings to auto-release handles | Leak detection usually only logs warnings | Fix ownership/scope and hold durations |
| Closing ResultSet/Connection after returning a lazy stream | Stream reads closed resources | Materialize in scope or design explicit lifecycle |

## 17. Production design checklist

- [ ] Verified which actual pool implementation, version, and metrics back the current `DataSource`.
- [ ] `DataSource` lives for the application lifecycle, never created/closed per request.
- [ ] Each task/transaction scopes its own logical connection.
- [ ] Every `Connection`/`Statement`/`ResultSet` closes via `try-with-resources`.
- [ ] No `ResultSet` or lazy stream escapes closed resource scopes.
- [ ] `PreparedStatement` uses bound parameters rather than concatenating input into SQL.
- [ ] DB/timeout errors are never turned into `Optional.empty()`.
- [ ] Pool borrow, login/connect, validation, statement, network, and request deadlines are separated.
- [ ] Timeouts are never treated as proof a write did not happen or a transaction rolled back.
- [ ] Write operations have idempotency/correlation IDs and controlled retry policies.
- [ ] Transactions do not hold connections while waiting on remote services unless strictly required.
- [ ] Pool sizing accounts for replicas, batch workers, reserved DB connections, and DB capacity.
- [ ] Virtual thread count is never used as the target DB connection count.
- [ ] No redundant semaphore mirrors the pool unless gating a distinct documented budget.
- [ ] Metrics exist for active/idle/pending, borrow duration, hold duration, query latency, and timeouts.
- [ ] DB metrics track CPU, lock waits, active sessions, and slow SQL.
- [ ] Clear waits/cancellations exist when the DB or pool saturates.
- [ ] Tested on the target JDBC driver and JDK 27, especially for interruption and network behavior.
- [ ] If pinning is suspected, checked JFR/stacks under JEP 491 rather than blaming `synchronized` by default.
- [ ] Tested pool exhaustion, transaction rollback, commit ambiguity, and graceful shutdown.
- [ ] Never log credentials, sensitive SQL bind values, or connection URLs containing secrets.
- [ ] Load-test plan exists before/after tuning `maximumPoolSize` or timeouts.

## 18. Official sources and related references

- [Java SE 27 API — DataSource](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/javax/sql/DataSource.html) — connection factory, login timeout, DataSource types.
- [Java SE 27 API — Connection](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/java/sql/Connection.html) — transactions, auto-commit, close, network timeout, rollback, commit.
- [Java SE 27 API — PreparedStatement](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/java/sql/PreparedStatement.html) — parameterized SQL and execution.
- [Java SE 27 API — Statement](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/java/sql/Statement.html) — `setQueryTimeout`, `cancel`, `SQLTimeoutException`.
- [Java SE 27 API — SQLException](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/java/sql/SQLException.html) — SQLState, vendor error code, cause, chained exceptions.
- [Java SE 27 API — SQLTimeoutException](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/java/sql/SQLTimeoutException.html) — timeout reported by the JDBC driver.
- [Java SE 27 — Virtual Threads](https://docs.oracle.com/en/java/javase/27/core/virtual-threads.html) — virtual threads, semaphores, database connection pools, and warning against pooling virtual threads.
- [Java SE 27 API — Executors](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Executors.html) — `newVirtualThreadPerTaskExecutor()`.
- [Java SE 27 API — Semaphore](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Semaphore.html) — task budgets per resource.
- [Java SE 27 — jcmd Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html) — virtual thread scheduler dumps and JFR.
- [JEP 444 — Virtual Threads](https://openjdk.org/jeps/444) — virtual threads finalized in Java 21.
- [JEP 491 — Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491) — monitor behavior from JDK 24+, avoiding outdated pinning advice.
- [HikariCP — README and configuration](https://github.com/brettwooldridge/HikariCP) — `maximumPoolSize`, `connectionTimeout`, `validationTimeout`, lifecycle settings, and pooling diagnostics (library outside the JDK).

**Conclusion:** Java 27 lets virtual threads handle large numbers of I/O-bound tasks, yet database connections remain a **finite resource**. Connection pools exist to reuse and cap connections; they are not virtual-thread pools. Sound design **borrows late and returns early**, separates every timeout layer, avoids holding connections across long transactions, preserves error details, and monitors **pool queues, connection hold times, SQL latency, and DB capacity** together. When a service slows down, distinguish pool exhaustion from genuine pinning before changing configuration or code.
