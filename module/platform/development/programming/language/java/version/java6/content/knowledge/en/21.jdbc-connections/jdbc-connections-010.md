# Connection Pools, Proxies, and Distinguishing Logical vs. Physical Connections in JDBC

In JDBC, the same `java.sql.Connection` interface can represent either a **direct connection** created by a JDBC driver or a **logical handle** temporarily lent to the application by a **connection pool**. With a pool, calling `Connection.close()` on the handle typically **returns connection ownership back to the pool**, rather than immediately tearing down the database session/socket at the physical layer.

A pool usually uses a **proxy/wrapper** implementing `Connection`: the wrapper intercepts `close()`, tracks whether the borrow is still valid, forwards allowed JDBC calls, and coordinates with the pool to reset session state. Thus, two distinct Java `Connection` objects **can reuse the exact same physical database connection at different times**.

This knowledge still applies to **Java 17+ and current JDKs**, based on `java.sql.Connection`, `javax.sql.DataSource`, `javax.sql.ConnectionPoolDataSource`, `javax.sql.PooledConnection`, and `ConnectionEventListener`. The lesson includes a standalone Java 17+ example verified on JDK 24 to observe logical/physical lifecycles **without installing a database**. The example uses a simulated physical resource, so **it is not a production-usable pool**.

## 1. What Will You Learn?

- Distinguish **physical connections**, **logical connections/leases**, **wrappers/proxies**, **pool managers**, and **`DataSource`**.
- Explain why `close()` on a logical handle does not always close the physical connection, and when a pool actually closes a physical one.
- Understand how `PooledConnection.getConnection()` differs from `PooledConnection.close()` and how pools receive events.
- Use `try-with-resources` properly, avoiding slot leaks and reuse of a closed handle.
- Understand why `autoCommit`, isolation, schema, and session state must be rolled back/reset before reuse.
- Identify pool exhaustion, borrow timeouts, query timeouts, network failures, dead connections, and leak detection.
- Configure pools and observe active/idle/waiting/lifetime metrics sensibly.
- Run a single-slot mock program with two borrows creating only one physical connection, and verify 14 lines of output.
- Know the limits of proxies, `unwrap`, transaction managers, and multi-tenancy concerns.

## 2. Nature of Physical and Logical Connections

| Object / concept | Lifetime scope | What happens when it ends? |
| --- | --- | --- |
| **Physical DB connection** | Real connection session, potentially including socket, TLS, authentication, server-side session, and transaction state. | Closed by pool/driver on shutdown, eviction, fatal error, or as required by lifecycle policy. |
| **Logical `Connection`** | One **borrow** by an operation/request. | `Connection.close()` invalidates the handle and usually returns the slot to the pool. |
| **Connection pool** | Application lifetime or database resource manager component. | Manages physical count, issues/reclaims handles, validation, reset, eviction, and shutdown. |
| **Proxy/wrapper** | Usually tied to a single borrow. | Intercepts methods like `close` and forwards other methods to driver/physical. |
| **`DataSource`** | Factory held/injected by the application. | Implementation may be basic or pooling; the interface does not guarantee a pool itself. |

A timeline diagram of two requests:

```text
Request A                    Connection pool                 Database
   |                                |                            |
   +-- ds.getConnection() --------->|                            |
   |                                +-- physical #1 open ------->|
   |<------ logical handle A -------|                            |
   +-- execute SQL through A -------+-- driver/physical #1 ----->|
   +-- A.close() ------------------>|                            |
   |                                +-- slot #1 available        |
   |                                                             |
Request B                    Connection pool                    |
   +-- ds.getConnection() --------->|                            |
   |<------ logical handle B -------+-- reuse physical #1        |
   +-- execute SQL through B -------+-- driver/physical #1 ----->|
   +-- B.close() ------------------>|                            |
                                    |                            |
App shutdown ---------------------->+-- close physical #1 ------>|
```

`A` and `B` can be **two different Java objects** accessing physical #1 during non-overlapping intervals. No API requires issuing a fixed physical connection for every request: the pool can pick, create, discard, or replace physical connections based on health and policy.

**Do not equate wrapper identity with DB session identity.** `connectionA == connectionB`, the proxy class name, or `System.identityHashCode` are not reliable indicators of physical database sessions. Use driver/pool instrumentation when measuring physical connections.

## 3. Why Do We Need Connection Pooling?

A real connection can incur DNS, TCP/TLS handshakes, authentication, session initialization, DB locks/state, and server resources. Opening and closing a physical connection for every HTTP request can impose heavy connection-creation cost and DBMS load.

A pool enables **reusing** healthy physical connections. However:

1. A pool does not create infinite capacity: physical count is bounded by configuration and DB server capacity.
2. A pool does not eliminate network/SQL latency, lock contention, or transaction failures.
3. A borrowed physical connection is generally not used concurrently by two independent borrowers without synchronization.
4. The pool must detect broken connections, avoiding re-issuing unusable resources.
5. The pool must guard against resource leaks and state leaking from one borrower to the next.

**Connection pooling is an optimization and lifecycle management mechanism**, not a guarantee that every query runs faster or that connection errors disappear.

### 3.1. DataSource Does Not Mean Pool

`javax.sql.DataSource` is a factory for connections, considered by the Java SE API to be preferable over `DriverManager` in applications. Documentation describes **basic**, **connection-pooling**, and **distributed-transaction** implementations.

```java
// Snippet inside a method, with DataSource already injected:
try (Connection c = dataSource.getConnection()) {
    // Use Connection and close when finished.
}
```

The syntax is identical between basic and pooling `DataSource`s. With a basic implementation, `close()` may close the real physical resource; with a pooled implementation, it typically returns a logical handle. Using the `DataSource` interface **does not give JDBC a pool automatically**.

## 4. `Connection.close` on Both Types of Connections

`Connection` extends `AutoCloseable` and `java.sql.Wrapper`. Applications should use:

```java
// Snippet needing imports java.sql.Connection and javax.sql.DataSource:
try (Connection c = dataSource.getConnection()) {
    // Perform JDBC work within the borrow scope.
}
```

Upon leaving the block, Java calls `c.close()` even if the body throws an exception.

**When unpooled:** the driver can close the real connection resource and release the corresponding server session.

**When pooled:** the proxy is usually marked closed, the pool reclaims the slot, resets state, and retains the physical connection if healthy; if the physical connection is unusable, the pool closes/replaces it.

**On pool shutdown/eviction:** the management layer closes physical connections per implementation contract; business applications do not call `PooledConnection.close()` directly.

### 4.1. Why Must You Not "Skip Close to Save Connections"?

If you omit `close()` on a logical handle, the pool still considers the slot **borrowed**, even when the request no longer needs it. Many such requests exhaust all pool slots, forcing new requests to wait or time out.

Conversely, `try-with-resources` returns the slot promptly **without losing physical reuse benefits**. Never call `System.gc()` or rely on finalizers to reclaim resources; garbage collection is not a reliable connection lifecycle mechanism.

If both the body and `close()` throw exceptions, Java `try-with-resources` semantics preserve the primary error and attach the close failure via `getSuppressed()`. Log the full exception tree at an appropriate boundary for investigation.

## 5. Standard Infrastructure JDBC Pooling APIs

Interfaces in package `javax.sql` **still belong to Java SE, module `java.sql`**. This `javax.sql` name is not a removed JDBC API; current Java applications continue using it.

### 5.1. `ConnectionPoolDataSource` Creates Physical PooledConnections

`javax.sql.ConnectionPoolDataSource` is a **factory for `PooledConnection`**. It defines methods:

```java
PooledConnection getPooledConnection() throws SQLException;
PooledConnection getPooledConnection(String user, String password)
        throws SQLException;
```

These are **illustrative API signatures**, not a standalone compilable source file. `ConnectionPoolDataSource` is typically provided by the driver so middleware/pool managers can create physical connections. It is **not itself a complete pool**, and does not provide queuing, timeout, eviction, or monitoring policies by itself.

### 5.2. `PooledConnection` Manages the Physical Connection

`javax.sql.PooledConnection` represents a physical connection in the standard JDBC pooling model:

```java
// Snippet intended for pool managers, not how applications use JDBC:
Connection logical = pooled.getConnection();
pooled.close();
```

- `PooledConnection.getConnection()` returns a **logical `Connection` handle** backed by the managed physical connection.
- `Connection.close()` on the logical handle signals the driver/pool that the borrow has ended.
- `PooledConnection.close()` **closes the physical connection**.
- Pool managers hold `PooledConnection`, while applications normally see only `java.sql.Connection`.

Therefore **never cast `Connection` to `PooledConnection`** or close the physical layer yourself in service code. They are two separate abstractions.

### 5.3. `ConnectionEventListener`

A pool management layer can register a `javax.sql.ConnectionEventListener` via `PooledConnection.addConnectionEventListener(...)`:

| Callback | Meaning |
| --- | --- |
| `connectionClosed(ConnectionEvent event)` | Application closed the logical `Connection`; pool knows the physical slot can be reused. |
| `connectionErrorOccurred(ConnectionEvent event)` | Driver detected a fatal error making the physical connection unfit for reuse. |

**`connectionClosed` is a logical handle event**, not an assertion that the TCP socket just closed. `connectionErrorOccurred` usually leads the pool to discard/close the physical connection. Normal SQL constraint or syntax errors **do not necessarily** fatally break the physical connection.

Some modern pools use their own internal wrapper and lifecycle implementations without exposing these objects directly to applications. The standard interfaces remain useful for understanding the model.

### 5.4. Statement Pooling Differs from Connection Pooling

JDBC also defines `StatementEventListener` / `StatementEvent` for prepared statement pooling in supporting implementations. Having a connection pool **does not imply** the system has a prepared statement cache. Do not assume drivers/pools always cache statements as you expect.

## 6. What Role Does the Proxy/Wrapper Play?

A connection pool may hand out an object implementing `Connection` backed internally by a wrapper/proxy. It can:

- Intercept `close()` to **return to pool** instead of closing physical.
- Maintain a separate "closed" flag for the **logical lease**.
- Reject method calls after close by throwing `SQLException`.
- Forward `prepareStatement`/`commit`/`rollback`/`setAutoCommit` to the real connection.
- Track transaction state, borrow duration, and warnings/errors.
- Detect fatal connection failures and assist pool eviction.
- Restrict operations that could violate resource ownership.

Proxies may be implemented as concrete classes, decorators, generated bytecode/proxy classes, or `java.lang.reflect.Proxy`. **Do not inspect class names to guess the pool library**, as implementation names can change across versions.

### 6.1. Wrapper APIs

`Connection` extends `java.sql.Wrapper`:

```java
boolean isWrapperFor(Class<?> iface) throws SQLException;
<T> T unwrap(Class<T> iface) throws SQLException;
```

They provide access to interfaces supported by the driver/wrapper, **without promising** every pool exposes physical objects or permits closing the underlying physical connection. When using vendor-specific APIs via `unwrap`, respect the logical handle's lifetime and the pool's contract.

### 6.2. After Close, the Handle Must Be Considered Invalid

In pooling:

```text
logical-A.close()   -> logical-A.isClosed() may be true
physical-P          -> remains open in the pool
logical-B           -> new handle reusing physical-P
```

Do not pass `logical-A` into an async task after it has been returned. A live Java reference **does not extend the lease**. A closed connection proxy does not become valid again simply because the pool has an idle physical connection.

## 7. Complete Java 17+ Example, Without a Database

To avoid depending on a DBMS, we use a **mock single-slot `DataSource`**:

- A `Physical` object represents a physical DB session, **opening no sockets**.
- Each `getConnection` issues a **Java dynamic proxy** for `Connection`.
- Only one borrow is active at a time; a second borrow while the slot is busy throws `SQLTransientConnectionException`.
- Logical `close` returns the slot and invalidates the handle.
- On return with `autoCommit=false`, the demo **increments a simulated rollback counter** and resets state to true.
- The next borrow creates a new logical proxy while reusing the same existing `Physical`.
- `pool.close()` closes the simulated physical resource.

**This is strictly an educational demo**, not a real connection pool/driver: there is no networking, SQL, database, real transactions, validation, wait queues, credentials, leak detection, or transaction isolation. Any method not explicitly listed throws `SQLFeatureNotSupportedException`. Never use this class in production.

### 7.1. File `LogicalVsPhysicalDemo.java`

```java
import java.io.PrintWriter;
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.sql.Connection;
import java.sql.SQLException;
import java.sql.SQLFeatureNotSupportedException;
import java.sql.SQLTransientConnectionException;
import java.util.logging.Logger;
import javax.sql.DataSource;

public final class LogicalVsPhysicalDemo {
    static final class OneSlotDataSource implements DataSource, AutoCloseable {
        private static final class Physical {
            final int id;
            boolean open = true;
            boolean autoCommit = true;

            Physical(int id) { this.id = id; }
        }

        private Physical physical;
        private boolean borrowed;
        private boolean shutdown;
        private int physicalOpens;
        private int physicalCloses;
        private int logicalReturns;
        private int simulatedRollbacks;
        private PrintWriter logWriter;
        private int loginTimeout;

        @Override
        public synchronized Connection getConnection() throws SQLException {
            if (shutdown) throw new SQLException("Pool is shut down");
            if (borrowed) throw new SQLTransientConnectionException("No free slot");
            if (physical == null || !physical.open) {
                physical = new Physical(++physicalOpens);
            }
            borrowed = true;
            InvocationHandler h = new LogicalHandler(physical);
            return (Connection) Proxy.newProxyInstance(
                    LogicalVsPhysicalDemo.class.getClassLoader(),
                    new Class<?>[] {Connection.class}, h);
        }

        private final class LogicalHandler implements InvocationHandler {
            private final Physical target;
            private boolean closed;

            LogicalHandler(Physical target) { this.target = target; }

            @Override
            public Object invoke(Object proxy, Method method, Object[] args)
                    throws Throwable {
                String name = method.getName();
                if (name.equals("close")) {
                    synchronized (OneSlotDataSource.this) {
                        if (!closed) {
                            closed = true;
                            if (borrowed) {
                                if (!target.autoCommit) {
                                    simulatedRollbacks++;
                                    target.autoCommit = true;
                                }
                                borrowed = false;
                                logicalReturns++;
                            }
                        }
                    }
                    return null;
                }
                if (name.equals("isClosed")) {
                    synchronized (OneSlotDataSource.this) {
                        return closed || !target.open;
                    }
                }
                if (name.equals("toString")) {
                    return "LogicalHandle(physical-" + target.id + ")";
                }
                if (name.equals("equals")) return proxy == args[0];
                if (name.equals("hashCode")) return System.identityHashCode(proxy);
                if (name.equals("isWrapperFor")) {
                    return ((Class<?>) args[0]).isInstance(proxy);
                }
                if (name.equals("unwrap")) {
                    Class<?> type = (Class<?>) args[0];
                    if (type.isInstance(proxy)) return type.cast(proxy);
                    throw new SQLException("Not a supported wrapper");
                }
                synchronized (OneSlotDataSource.this) {
                    if (closed || !target.open) {
                        throw new SQLException("Logical handle is closed");
                    }
                    return switch (name) {
                        case "getAutoCommit" -> target.autoCommit;
                        case "setAutoCommit" -> {
                            target.autoCommit = (Boolean) args[0];
                            yield null;
                        }
                        default -> throw new SQLFeatureNotSupportedException(
                                "Demo does not implement: " + name);
                    };
                }
            }
        }

        synchronized int physicalOpens() { return physicalOpens; }
        synchronized int physicalCloses() { return physicalCloses; }
        synchronized int logicalReturns() { return logicalReturns; }
        synchronized int simulatedRollbacks() { return simulatedRollbacks; }
        synchronized boolean physicalOpen() {
            return physical != null && physical.open;
        }

        @Override
        public synchronized void close() {
            if (!shutdown) {
                shutdown = true;
                if (physical != null && physical.open) {
                    physical.open = false;
                    physicalCloses++;
                }
            }
        }

        @Override
        public Connection getConnection(String user, String password)
                throws SQLException {
            throw new SQLFeatureNotSupportedException("No authentication in mock");
        }
        @Override public synchronized PrintWriter getLogWriter() {
            return logWriter;
        }
        @Override public synchronized void setLogWriter(PrintWriter out) {
            logWriter = out;
        }
        @Override public synchronized int getLoginTimeout() {
            return loginTimeout;
        }
        @Override public synchronized void setLoginTimeout(int seconds) {
            loginTimeout = seconds;
        }
        @Override public Logger getParentLogger() {
            return Logger.getLogger("demo.pool");
        }
        @Override public <T> T unwrap(Class<T> type) throws SQLException {
            if (type.isInstance(this)) return type.cast(this);
            throw new SQLException("Not a supported wrapper");
        }
        @Override public boolean isWrapperFor(Class<?> type) {
            return type.isInstance(this);
        }
    }

    public static void main(String[] args) throws SQLException {
        OneSlotDataSource pool = new OneSlotDataSource();
        try (pool) {
            Connection first = pool.getConnection();
            try (first) {
                System.out.println("physical.opens=" + pool.physicalOpens());
                System.out.println("first.autoCommit=" + first.getAutoCommit());
                first.setAutoCommit(false);
                System.out.println("first.autoCommitChanged=" + first.getAutoCommit());
                try {
                    pool.getConnection();
                } catch (SQLTransientConnectionException expected) {
                    System.out.println("whileBorrowed=" + expected.getMessage());
                }
            }
            System.out.println("first.isClosed=" + first.isClosed());
            System.out.println("physical.openAfterReturn=" + pool.physicalOpen());
            System.out.println("simulatedRollbacks=" + pool.simulatedRollbacks());
            try {
                first.getAutoCommit();
            } catch (SQLException expected) {
                System.out.println("staleHandle=" + expected.getMessage());
            }

            try (Connection second = pool.getConnection()) {
                System.out.println("second.sameHandle=" + (first == second));
                System.out.println("second.autoCommit=" + second.getAutoCommit());
                System.out.println("physical.opensAfterReuse=" + pool.physicalOpens());
            }
            System.out.println("logical.returns=" + pool.logicalReturns());
            System.out.println("physical.closesBeforeShutdown=" + pool.physicalCloses());
        }
        System.out.println("physical.closesAfterShutdown=" + pool.physicalCloses());
    }
}
```

### 7.2. Compile and Run

```bash
javac --release 17 -encoding UTF-8 LogicalVsPhysicalDemo.java
java LogicalVsPhysicalDemo
```

The example uses `switch` expressions (Java 17 supported), JDK `Proxy`, and `try (first)` valid for effectively final variables. No Maven, Gradle, database, or external JDBC driver is needed.

### 7.3. Actual Verified Output on JDK 24

**Exact stdout comprising 14 lines:**

```text
physical.opens=1
first.autoCommit=true
first.autoCommitChanged=false
whileBorrowed=No free slot
first.isClosed=true
physical.openAfterReturn=true
simulatedRollbacks=1
staleHandle=Logical handle is closed
second.sameHandle=false
second.autoCommit=true
physical.opensAfterReuse=1
logical.returns=2
physical.closesBeforeShutdown=0
physical.closesAfterShutdown=1
```

Explanation:

1. `physical.opens=1`: the pool created only one simulated physical.
2. `first.autoCommit=true` then `first.autoCommitChanged=false`: one borrower modifies state.
3. `whileBorrowed=No free slot`: single-slot pool is occupied; the demo intentionally does not wait for a timeout.
4. `first.isClosed=true`: after try-with-resources, the first logical handle is invalidated.
5. `physical.openAfterReturn=true`: physical stays alive for the next borrower.
6. `simulatedRollbacks=1`: the demo simulates transaction cleanup; **no real database rollback happened**.
7. `staleHandle=Logical handle is closed`: the old handle is rejected when reused.
8. `second.sameHandle=false`: a fresh Java proxy is issued.
9. `second.autoCommit=true`: state has been reset.
10. `physical.opensAfterReuse=1`: the physical was reused without creating a new instance.
11. `logical.returns=2`: both borrows were returned.
12. `physical.closesBeforeShutdown=0`: returning a logical handle does not close the physical.
13. `physical.closesAfterShutdown=1`: the pool closes the simulated physical at shutdown.

**Note:** the list above groups explanations slightly, while the actual stdout contains all 14 lines shown in the code fence. `physical.opens` does not count sockets; it only counts mock objects to test lifecycle. Never use the mock as a benchmark or validation of database performance.

## 8. The Biggest Issue with Reuse: Transaction and Session State

A physical connection does not only hold a socket; it also holds session state that borrowers can modify. If request A borrows and returns a connection, and request B receives the same physical connection without state reset, the application can misbehave or leak data.

| State | How it changes | Risk on reuse |
| --- | --- | --- |
| `autoCommit` | `setAutoCommit(false)`. | Next request does not auto-commit, holding transactions/locks unintentionally. |
| Active transaction | Uncommitted/unrolled-back DML. | A's transaction/locks affect B. |
| Isolation level | `setTransactionIsolation(...)`. | B reads data with unexpected consistency guarantees. |
| `readOnly` | `setReadOnly(true)`. | B unexpectedly fails to run write operations. |
| Catalog/schema | `setCatalog` / `setSchema`. | B reads/writes the wrong DB namespace or tenant. |
| Holdability | `setHoldability`. | `ResultSet` behavior changes across commits. |
| Warnings | `SQLWarning`. | Diagnostics mix events from the previous borrower. |
| Session variables | SQL `SET ...`, search path, timezone. | B uses leftover settings from A. |
| Temp objects/cursors | Temporary tables/cursors. | Resource leaks or cross-request data exposure. |
| Network timeout/client info | `setNetworkTimeout` / `setClientInfo`. | Unexpected latency or metadata. |

**There is no JDBC guarantee that every connection pool automatically resets all state altered via arbitrary SQL.** Many pools track standard setters, yet session variables mutated through native SQL may go undetected. Test thoroughly with your deployed driver/pool.

### 8.1. Do Not Enable autoCommit Instead of Rolling Back

Under the JDBC contract, `setAutoCommit(true)` can **commit an active transaction** upon state transition. Therefore, if a request errors after `setAutoCommit(false)`, do not simply set it back to true and consider it clean. Explicitly **commit or roll back** before returning the connection.

Snippet for applications managing transactions manually (not a standalone program):

```java
try (Connection c = dataSource.getConnection()) {
    c.setAutoCommit(false);
    try {
        // Execute the transaction's PreparedStatements here.
        c.commit();
    } catch (SQLException | RuntimeException original) {
        try {
            c.rollback();
        } catch (SQLException rollbackFailure) {
            original.addSuppressed(rollbackFailure);
        }
        throw original;
    }
}
```

The method containing this snippet must declare `throws SQLException` and have a real `DataSource dataSource`. If a transaction manager/framework is present, let the framework manage transactions; never manually commit/rollback a connection participating in a coordinated transaction.

`try-with-resources` still closes the logical handle even if transaction code throws. Preserving `original` and `rollbackFailure` aids accurate incident diagnosis.

### 8.2. JDBC `beginRequest` and `endRequest`

`Connection.beginRequest()` / `endRequest()`, introduced in Java 9 (JDBC 4.3), are **request-boundary hints** for drivers/pools. Default implementations may do nothing; applications should not treat them as guarantees that transactions rolled back or physical connections closed.

For modern pooling implementations, `Connection`/`PooledConnection` documentation describes how pool managers use request boundaries or closing logical handles on return. This **does not replace** the application's responsibility to call `close()` after a borrow.

## 9. When a Pool Runs Out of Slots, What Happens?

A pool has a `maxPoolSize` (exact name depends on the library). When all physical connections are busy:

- The pool may wait for a connection to be returned.
- The pool may create more physical connections if below the limit.
- If waiting exceeds the deadline, the pool throws a borrow error, typically via `SQLException` or a subclass.
- If the database refuses additional connections, physical creation failures may manifest as network/authentication/server-capacity errors.

In the demo, capacity = 1 and **there is no wait queue**, so the second request immediately throws `SQLTransientConnectionException("No free slot")`. This is designed for deterministic testing and **does not describe the default of every real pool**.

### 9.1. Timeouts Are Not All One Type

| Type | Applies to | Watch out for |
| --- | --- | --- |
| Pool acquisition timeout | How long borrower waits for a **slot**. | Usually a pooling-library-specific property. |
| Connection/login timeout | Establishing a physical connection to the DBMS. | Not the same as waiting for a pool slot. |
| Network/socket timeout | Waiting on network I/O. | Depends on driver and infrastructure. |
| Query timeout | Executing a SQL statement. | `Statement.setQueryTimeout` and driver behavior. |
| Transaction timeout | Entire business transaction. | May be controlled by framework/transaction manager. |

`DataSource.setLoginTimeout` is not a universal standard API controlling all wait/borrow timeouts across every pool. Names such as `connectionTimeout`, `idleTimeout`, `maximumPoolSize`, and `maxLifetime` can be **library-specific configurations**, not standard `DataSource` methods.

### 9.2. Why Is Increasing Pool Size Not Always Better?

If many requests execute heavy SQL, raising session counts can cause DB server contention, consuming RAM, sockets, and locks. Rough sizing formula:

```text
Total potential physical DB connections
≈ (application replicas × max connections per pool)
  + jobs, admin tools, migrations, monitoring, and other clients
```

Compare this total against server limits and real workloads. Do not pick a "huge" pool size just to dodge timeouts without measuring query duration, active/idle/waiting counts, and database CPU/locks.

## 10. Metrics and Connection Leaks

| Metric | Explanation |
| --- | --- |
| Active/borrowed | Connections currently held by the application. |
| Idle/available | Connections ready to be borrowed. |
| Pending/waiting | Requests waiting to borrow. |
| Borrow duration | How long a logical handle is held. |
| New physical opens | Count/rate of new physical connections. |
| Evictions | Physicals removed due to error, idle time, max lifetime, or shutdown. |
| Validation failures | Resources failing health checks. |
| Borrow timeouts | Slot wait deadlines exceeded. |
| Leak warnings | Borrower held connection unusually long compared to policy threshold. |

**A leak warning does not mean the pool reclaimed the handle.** Long queries or legitimate transactions can trigger warnings if the threshold is too low. Log relevant traces/operation IDs, examine SQL/transaction duration, and close connections in proper scope instead of merely enlarging the pool.

**The count of proxy objects can far exceed the count of physical DB sessions.** Because every borrow creates a logical handle, counting Java `Connection` objects in a heap profiler must be interpreted accordingly.

## 11. Validation, Fatal Errors, and Eviction

Idle physical connections can be closed by the DB/network while unused. A healthy pool usually employs a strategy:

1. Check `Connection.isValid(timeout)` if the driver supports it properly.
2. Or use a validation query/heartbeat per driver/pool contract.
3. Set idle/maximum lifetimes aligned with DB server and load balancer timeouts.
4. Detect fatal connection errors and discard unsafe physical connections.
5. Replace physical connections when needed and the DB is ready.
6. Avoid retry storms if the database is experiencing an outage.
7. Close all owned physical connections upon clean pool shutdown.

**`Connection.isClosed()` is not a complete network health check**. An unclosed logical handle does not prove the server is still reachable; network failures may surface only during I/O.

`ConnectionEventListener.connectionErrorOccurred` signals that the driver considers the pooled connection no longer safe. Conversely, **not every `SQLException` is fatal**; syntax, unique constraint, or business errors do not necessarily break the physical connection. Pools/drivers must classify errors appropriately.

## 12. Transaction-Aware Proxies and Multiple Wrapper Layers

In framework-based systems, the `Connection` object received by an application may be wrapped through several layers:

```text
Application code
      |
Transaction-aware Connection wrapper
      |
Metrics / tracing proxy
      |
Connection pool logical proxy
      |
Driver physical connection
      |
Database server
```

This is a general illustration; not every application has every layer. A transaction manager may hold one connection for a transaction and reuse it across repository methods; the pool proxy ensures return-to-pool; the driver speaks the DB protocol.

**Do not rely on `connection.getClass().getName()` to identify the physical driver.** When vendor-specific access is needed, use `isWrapperFor`/`unwrap` per implementation-permitted APIs, while never retaining unwrapped objects after handle closure or trying to bypass physical management.

If a framework owns the transaction, obey framework contracts to avoid double commits or premature closes. Never pass a handle across threads when transaction context is scoped to one thread/execution.

## 13. Multi-Tenancy: State Leaking Between Borrowers

Dangerous example:

```text
Tenant A request:
  borrow physical #1
  SET search_path = tenant_a
  query...
  return physical #1  (session state not reset)

Tenant B request:
  borrow physical #1
  query without explicit schema
  -> may accidentally access tenant_a
```

This is a DBMS-dependent illustration. If an application uses schema switching, session variables, or role switching, **state reset is a security requirement**, not just an optimization.

Safeguards:

- Design tenant isolation via database permissions, query scoping, and schema policies.
- Explicitly reset schema/session variables per driver/database contract.
- Test sequential borrows A → B on the same pool.
- Never assume every pool detects mutations made via raw SQL `SET ...`.
- Do not use a pool wrapper as a security sandbox; it is a resource management mechanism.
- For multi-tenant workloads requiring strict boundaries, consider separate pools/credentials or DB roles per security model.

## 14. Sample JDBC Code Using DataSource in a Real Application

The following example is an **integration snippet**, requiring a real `DataSource`, JDBC driver, schema, and matching table:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

static String readDisplayName(DataSource dataSource, long id)
        throws SQLException {
    String sql = "SELECT display_name FROM accounts WHERE id = ?";
    try (Connection c = dataSource.getConnection();
         PreparedStatement ps = c.prepareStatement(sql)) {
        ps.setLong(1, id);
        try (ResultSet rs = ps.executeQuery()) {
            return rs.next() ? rs.getString(1) : null;
        }
    }
}
```

The code illustrates proper ownership:

- Acquires the connection at the start of the operation and **closes it at the end of scope**.
- `PreparedStatement` parameterizes input; never concatenates user data directly into SQL.
- `ResultSet`/statement/connection close in reverse order.
- Business code does not try to manipulate physical connections directly.
- The `DataSource`/pool implementation owns the physical lifecycle.
- No singleton shared JDBC connection across requests.

This **has no fixed stdout** because it must connect to a real database. Only `LogicalVsPhysicalDemo` in section 7 is self-contained and tested on Java 17+.

## 15. When Is a Physical Connection Closed?

| Scenario | Logical handle | Physical resource |
| --- | --- | --- |
| Application closes pooled handle normally | Invalidated / returned. | Usually stays alive in the pool. |
| Application forgets to close handle | Continues holding slot. | Kept away from other borrowers, causing exhaustion. |
| Pool receives fatal error | Handle reports error or closes per implementation. | Physical is usually evicted and closed. |
| Idle/lifetime eviction | Only handles unborrowed physicals under safe policy. | Physical is closed/replaced. |
| Pool shutdown | Pool stops issuing new borrows. | Cleans up owned physicals per lifecycle. |
| No pooling | Driver `Connection` closes directly. | Usually closes real session/resource. |
| GC of Java wrapper | Not a reliable cleanup operation. | Must never depend on finalization. |

Do not assume every pooled handle close keeps the physical connection intact: the pool may choose to evict if the resource expired or errored. The API does not guarantee physical identity across borrows.

## 16. Common Mistakes

| Misconception | Why it is wrong | Correct approach |
| --- | --- | --- |
| "`Connection.close` always tears down the socket." | A pooled `Connection` is usually a logical handle. | Distinguish closing logical vs. physical. |
| "Using `DataSource` guarantees a pool." | `DataSource` is a factory with basic implementations too. | Choose and configure a pooling implementation. |
| "Skipping close lets the pool reuse it." | Skipping close keeps the slot borrowed. | Always close the logical handle when done. |
| "Two different `Connection`s mean two physicals." | Multiple logical handles can reuse the same physical. | Use metrics/driver diagnostics. |
| "`isClosed` false guarantees the DB is alive." | Not a complete health check. | Validate per pool/driver. |
| "`PooledConnection.close` just returns the slot." | It closes the **physical connection**. | Let the pool manager own this method. |
| "`ConnectionPoolDataSource` is a full pool." | It only creates `PooledConnection`s. | Needs a pool manager. |
| "`connectionClosed` event means TCP closed." | The event means the logical handle closed. | Understand event ownership. |
| "Every `SQLException` must destroy the physical." | Non-fatal SQL errors can leave the connection valid. | Classify errors. |
| "Resetting `autoCommit=true` always rolls back." | It may commit the active transaction. | Commit/roll back intentionally. |
| "Pools automatically reset all session variables." | SQL `SET` state can fall outside tracking. | Design/test state cleanup. |
| "One connection should be shared by all threads." | State/transactions can collide. | Borrow per operation. |
| "Bigger pools are always better." | DB servers have capacity/lock contention limits. | Measure workloads and DB limits. |
| "Acquisition timeout is query timeout." | Waiting for a slot differs from waiting for a query. | Configure separately. |
| "`unwrap` always retrieves the physical connection." | Implementations can hide/restrict it. | Respect the `Wrapper` contract. |
| "Leak detector fixes leaks automatically." | Usually only emits warnings. | Scope and close resources properly. |
| "The demo mock is a production connection pool." | Lacks DB, SQL, health, queuing, TLS. | Use a trusted pooling library. |

## 17. Hands-On Exercises

**A.** Remove `close()` on the first handle in the demo; explain why the second borrow is rejected and why forgetting to close on a server causes exhaustion.

**B.** Remove `first.setAutoCommit(false)`; re-run and check `simulatedRollbacks`. Why does state cleanup matter for the next borrower?

**C.** After `first.close()`, try calling `first.getAutoCommit()`. Explain why an open physical connection does not make the old handle reusable.

**D.** Expand the mock to 2 slots and design a wait queue with a timeout. Analyze race conditions when multiple threads return/borrow simultaneously, and why mocks should not go to production.

**E.** On a real database, start a transaction and roll back, return the connection, re-borrow it, and verify state and locks did not leak to the next borrow.

**F.** Using a database supporting per-tenant schemas, test borrower A changing schema and borrower B receiving the same physical connection. Write explicit cleanup logic.

**G.** Observe a production pool's metrics: active/idle/pending, borrow latency, physical creations, idle evictions, and validation failures. Distinguish physical count from Java proxy object count.

**H.** Test shutdown once all handles have been returned; check physical closes. On a real pool, define how to handle in-flight borrowers when shutting down the service.

## 18. Production Checklist

1. Verify whether the `DataSource` actually pools or is only a basic factory.
2. Acquire and close `Connection` in the right scope, preferring `try-with-resources` when code owns the connection.
3. Never keep a logical handle in a singleton or use it after close.
4. Distinguish active/idle/physical counts from wrapper object counts.
5. Size pools based on DB connection limits and replica count, not just peak request count.
6. Separate pool borrow timeout from driver login/network timeout and statement query timeout.
7. Configure validation/eviction aligned with server idle timeouts.
8. Establish policies to roll back/reset `autoCommit`, isolation, `readOnly`, schema, and session variables.
9. For multi-tenancy, test cross-tenant state leakage.
10. Classify fatal vs. non-fatal `SQLException`s.
11. Enable metrics and leak detection with realistic thresholds, avoiding false-positive noise.
12. Manage pool shutdown and health checks via framework lifecycle.
13. Use `isWrapperFor`/`unwrap` strictly per driver/pool contract without bypassing physical ownership.
14. Do not confuse `PooledConnection.close` with application `Connection.close`.
15. Use a maintained, proven pooling library rather than a mock demo implementation.
16. Test real JDBC/DB resources with dedicated integration tests outside the demo.

## 19. Self-Check Questions

**1.** Does `DataSource.getConnection()` always return a physical driver object? — **No.** When pooling, it usually returns a logical `Connection` wrapper.

**2.** Does `Connection.close()` on a pooled handle necessarily close the physical connection? — **No.** It usually returns the slot to the pool. The pool may close the physical connection on eviction/shutdown/fatal errors.

**3.** How do `PooledConnection.getConnection()` and `PooledConnection.close()` differ? — **The first creates a logical handle; the second closes the physical connection** per JDBC contract.

**4.** Why can two logical handles use one physical connection? — **Because the pool reuses the physical connection sequentially** after the previous borrower returns the slot.

**5.** Why must you not skip closing to avoid DB connection-open overhead? — **Skipping close retains the slot and causes leaks.** The pool decides whether to keep the physical connection open.

**6.** Is `ConnectionEventListener.connectionClosed` a closed socket? — **No**, it is the logical handle close event in standard pooling.

**7.** Why is `setAutoCommit(true)` not a rollback? — Because changing state can **commit the active transaction**; transactions must be handled intentionally.

**8.** Does `DataSource` provide a connection pool automatically? — **No**, it is only a factory interface; a pooling implementation is required.

**9.** Does `isClosed() == false` prove the DB is healthy? — **No**, validation and network failure handling are needed.

**10.** Why is `physical.opensAfterReuse=1` while `logical.returns=2`? — Two handles were borrowed/returned, and one simulated physical connection was reused.

## 20. Current Official Java Documentation

- [DataSource — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/javax/sql/DataSource.html): basic/pooled/distributed implementations and connection creation contract.
- [ConnectionPoolDataSource — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/javax/sql/ConnectionPoolDataSource.html): factory for `PooledConnection`.
- [PooledConnection — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/javax/sql/PooledConnection.html): physical vs. logical handles, events, and closing physical connections.
- [ConnectionEventListener — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/javax/sql/ConnectionEventListener.html): logical close and fatal connection errors.
- [Connection — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/Connection.html): `close`, transactions, `autoCommit`, `isValid`, `beginRequest`/`endRequest`.
- [Wrapper — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/Wrapper.html): `isWrapperFor`/`unwrap`.
- [javax.sql package — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/javax/sql/package-summary.html): overview of `DataSource`, connection pooling, and statement pooling.
- [SQLException — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLException.html): connection errors and diagnostic info.

**Remember:** A logical `Connection` is a **borrow lease**; a physical connection is the **actual DB resource**. With a connection pool, `close()` on a logical handle usually **returns the slot**, while the physical connection stays open for reuse. `PooledConnection.close()` belongs to the management layer and closes the physical connection. Always return handles in proper scope, clean up transaction/session state, configure validation/limits, and use a `DataSource`/pool implementation suited to your real database.
