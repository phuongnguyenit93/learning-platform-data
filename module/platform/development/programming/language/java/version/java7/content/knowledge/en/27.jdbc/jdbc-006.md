# Java 7 — JDBC: Network Timeout and Executor Ownership

## 1. Problem: A JDBC Connection Can Wait Too Long for a Response

In a Java application connecting to a database via JDBC, a query can be slow because of SQL or locks; however, there is another dangerous situation: **the driver has sent a request to the database and receives no response** due to a network outage, middlebox failure, or unreachable server. The thread calling JDBC may block for a very long time on a network operation.

Since JDBC 4.1 (an API present since Java 7), `java.sql.Connection` has two methods:

```java
void setNetworkTimeout(Executor executor, int milliseconds)
        throws SQLException;

int getNetworkTimeout() throws SQLException;
```

These are **API signatures**, not a standalone program. `setNetworkTimeout` requires an `Executor` and a **threshold in milliseconds**. When the driver determines the threshold is exceeded, JDBC specifies that the connection is marked **closed**, associated resources are released, and the waiting call throws `SQLException`. This mechanism is more drastic than an ordinary SQL statement timeout.

The topic "Network Timeout and Executor Ownership" has **two inseparable parts**:

1. Setting the network timeout with the right purpose, unit, precedence relative to query/transaction timeouts, and expiration behavior.
2. Determining **who creates, who lends, and who is allowed to shut down the Executor**, because an executor shut down too early cannot handle asynchronous work needed by the driver.

This lesson targets Java 17+, using APIs that remain supported. It avoids obsolete resource management practices and does not assume all JDBC drivers implement timeouts identically.

### 1.1. A Simple Example

Suppose a business request runs a SELECT statement. Normally:

```text
Application thread                      Database
      |                                    |
      |--- send SQL request -------------->|
      |                                    | process SQL
      |<------------- result --------------|
      | return result to caller            |
```

But if the network drops the response:

```text
Application thread                  Network / Database
      |                                    |
      |--- send request ------------------>|
      |                                    X response path lost
      | [waiting on network I/O response]  |
      |        ...
      |    network timeout detected by driver
      |             |
      v             v
  SQLException, connection marked closed
  -> do not reuse this connection for another query
```

`setNetworkTimeout` is designed in the JDBC specification for **rare but severe unresponsive situations**, especially when socket reads can hang for long periods. It is **not** a replacement for all kinds of application timeouts.

## 2. Why Is There an Executor Argument?

Signature:

```java
connection.setNetworkTimeout(executor, 15_000);
```

consists of:

- `connection`: an existing, open JDBC `Connection`.
- `executor`: an object executing `Runnable` tasks according to the mechanism used by Java/the driver.
- `15_000`: threshold of **15,000 ms = 15 seconds** for a database request response per the API contract.

`Executor` is an **interface** in `java.util.concurrent`. There is no requirement that the argument be a `Thread` object or that a new executor be created per call. You can pass a long-lived `ExecutorService` managed by the infrastructure/connection-pool manager layer.

The JDBC driver may need the executor to perform tasks supporting timeout handling or connection cancellation/release. **Scheduling, how many times the driver invokes the executor, and internal mechanisms are implementation-dependent**. Applications should rely only on the **public JDBC contract**, not guess exactly when a driver creates a task.

### 2.1. Executor Does Not Mean Queries Run Asynchronously

`setNetworkTimeout(executor, ...)` does **not** automatically move `statement.executeQuery()` onto an executor thread. Queries are still invoked on the application thread in standard synchronous JDBC fashion. The executor argument is supplied for the driver to use when it needs to run related work per its design.

Do not think of `Executor` as "where all SQL gets dispatched". If you need asynchronous query submission, that is an application-layer concurrency model requiring separate timeout, cancellation, and transaction-context management.

### 2.2. Do Not Pass `Runnable::run` Directly to Bypass Thread Management

A synchronous `Executor` such as:

```java
Executor inline = Runnable::run;
```

is a valid implementation of the Java interface, but it runs the `Runnable` **directly on the calling thread**. In situations requiring timeout/release handling while the calling thread may be blocked, an inline executor can defeat the purpose of independent dispatch. Use an executor suitable for the driver that can run work **independently of the waiting JDBC thread**; check the driver vendor's specific requirements.

### 2.3. Do Not Pass null

`connection.setNetworkTimeout(null, 15_000)` is invalid under the JDBC contract and may throw `SQLException`. Do not "pass null to let the driver pick a thread pool" unless the vendor provides a dedicated API for that behavior.

### 2.4. Do Not Share an Executor and Let One Module Shut It Down

If service A, service B, and the connection pool share an executor, an individual request must not call `shutdown()` on that executor after finishing its SQL. Stopping authority must belong to the **executor's owner** — typically an application lifecycle component or pool/infrastructure manager.

## 3. What Exactly Does Network Timeout Limit?

Per the Java SE 17 Javadoc, `setNetworkTimeout` sets the **maximum period a Connection or objects created from the Connection will wait for the database to reply to any single request**.

Points to distinguish:

- It limits the **wait time for a database request reply** as the driver implements the contract.
- It does **not** mean an HTTP API request with multiple SQL statements must finish within a total budget of exactly `milliseconds`.
- A single JDBC call may generate **multiple internal driver↔database exchanges**. Java lets the driver decide whether the threshold applies to the whole call or each sub-request.
- Calling `setNetworkTimeout` **does not alter requests already sent and waiting**.
- If a driver lacks millisecond resolution, the spec states it may **round up to the nearest second**.
- Not every driver supports the method; `SQLFeatureNotSupportedException` is an official possibility.
- A network timeout of **0** means **no JDBC network timeout limit is set**, not "timeout immediately".
- Negative values are invalid arguments and the JDBC API reports `SQLException`.
- This timeout is a severe safeguard, so set it such that **normal timeouts usually have a chance to trigger first**.

### 3.1. Valid Value

```java
connection.setNetworkTimeout(networkExecutor, 15_000);
```

This is a snippet in a method with an open `Connection connection` and an `Executor networkExecutor` managed by the caller/infrastructure.

### 3.2. Reading Back the Configuration

```java
int networkMillis = connection.getNetworkTimeout();
```

The returned value is in **milliseconds**, not seconds. `getNetworkTimeout()` may throw `SQLException` or `SQLFeatureNotSupportedException` depending on the driver/connection state. Do not assume the getter will always return the exact number you passed on every driver/implementation, as rounding policies or wrappers/pools may intervene.

### 3.3. Disabling Only the JDBC Network Timeout

```java
connection.setNetworkTimeout(networkExecutor, 0);
```

This **removes the JDBC network timeout threshold** on that connection. It does not disable all OS, socket, driver, load balancer, or database timeouts. In production, **do not arbitrarily set 0** just because you are returning a connection to a pool; the pool may have a different baseline policy.

### 3.4. Setting the Threshold Too High or Too Low

- Too low: legitimate network jitter can be treated as a fatal error, causing connections to close repeatedly.
- Too high: when the network truly stops responding, JDBC-calling threads may wait too long, impacting thread pools and SLAs.
- The appropriate threshold must reflect the driver, network topology, real latency, SLOs, query timeout, and transaction timeout.

No single value like 5,000, 15,000, or 30,000 ms is automatically right for every system. Values in examples are merely **illustrative configurations**, not mandatory standards.

## 4. Network Timeout Differs from Query Timeout, Login Timeout, and Request Deadlines

This table is critical because they control **different phases**.

| Mechanism | Example API | Unit | Primary Control |
| --- | --- | --- | --- |
| Connection/login timeout | `DataSource.setLoginTimeout(seconds)` | Seconds | Wait time to establish connection per DataSource/driver |
| Query timeout | `Statement.setQueryTimeout(seconds)` | Seconds | Statement execution time per JDBC contract |
| JDBC network timeout | `Connection.setNetworkTimeout(executor, milliseconds)` | **Milliseconds** | Wait time for DB reply per request per driver |
| Connection liveness check | `Connection.isValid(timeoutSeconds)` | Seconds | Wait limit for validity check |
| Transaction timeout | Framework/container/DB setting | Platform-dependent | Budget/limit for the entire transaction |
| Socket/connect/read timeout | Specific JDBC driver config | Driver-dependent | Connection/socket I/O time |
| HTTP/request deadline | Web framework/service | Usually duration | End-to-end request budget |
| Pool connection acquisition timeout | Specific connection pool | Pool-dependent | Wait time for a free connection from the pool |

**Important:** not every timeout is a standard method on `Connection`. Pool-acquisition timeouts and driver socket timeouts are usually **vendor/connection-pool configurations**, not standardized under a universal JDBC property name.

### 4.1. Statement.setQueryTimeout()

```java
try (PreparedStatement statement =
             connection.prepareStatement("SELECT id FROM demo_items")) {
    statement.setQueryTimeout(5);
    try (ResultSet rs = statement.executeQuery()) {
        while (rs.next()) {
            long id = rs.getLong(1);
            // Process id.
        }
    }
}
```

This is a **practical integration snippet**, not a standalone program: it needs `java.sql.*` imports, a connection from a DB/driver, and an application-managed `demo_items` table.

Per Java SE 17, `setQueryTimeout(5)` sets **5 seconds** (default `0` means unlimited); drivers must apply it to `execute`, `executeQuery`, and `executeUpdate`. Drivers may choose to apply it across `ResultSet` as well, and batch semantics can differ by vendor.

If the driver detects a query timeout, it attempts to cancel the statement and throws `SQLTimeoutException` per the contract. That **does not automatically mean the Connection is closed** if the network is still healthy; you must still inspect the actual error, transaction state, and reusability.

### 4.2. Connection.setNetworkTimeout()

```java
connection.setNetworkTimeout(networkExecutor, 15_000);
```

This does not set a "15-second query timeout", but rather a **15-second severe network guard**. If triggered, **the connection is marked closed**, and both the connection and associated statements can no longer be used normally.

### 4.3. Prioritizing Timeouts by Purpose

Illustrative policy example:

```text
Login timeout:          3 seconds (connection establishment phase)
Query timeout:          5 seconds (executing one statement)
JDBC network timeout:  15 seconds (waiting on abnormal network reply)
HTTP request budget:   depends on multiple steps and overall request SLA
```

Here, 5 seconds is **shorter** than 15 seconds to give the query timeout a chance to cancel a normal SQL statement before the severe network guard closes the connection. Login timeout controls a **different phase**, not "3 seconds from the start of SELECT".

**There is no standard rule forcing networkMillis > querySeconds×1000 in every application**. It is a reasonable policy choice recommended by Java docs for ordering timeouts, but you must consider transaction timeouts, driver socket settings, server characteristics, and workloads.

### 4.4. One Network Timeout Is Not an End-to-End Timeout

Suppose code runs three SQL queries, each taking 10 seconds. A 15-second network timeout does **not** guarantee all three complete within 15 seconds. It protects each reply wait as defined by the driver. If a 20-second request deadline is required, the application must add **deadline propagation/cancellation** at the request layer and involved components.

### 4.5. Do Not Confuse Units

```java
statement.setQueryTimeout(5);            // 5 SECONDS
connection.setNetworkTimeout(executor, 5); // 5 MILLISECONDS
```

The two `5` integers have **units differing by a factor of 1,000**. This is a very easy configuration bug to make. Name variables clearly such as `querySeconds` and `networkMillis`; if using `Duration` in application code, convert safely and validate `int` bounds before calling JDBC.

## 5. If Network Timeout Actually Expires, What Happens to the Connection?

Java SE 17 documentation specifies:

1. The driver determines that a database request was not answered within the threshold.
2. The waiting JDBC method returns by throwing `SQLException`.
3. The Connection is marked **closed**.
4. The driver releases associated resources; objects created from the connection also become unusable per the contract.
5. Subsequent operations, except documented exceptions such as `close`, `isClosed`, or `Connection.isValid`, may result in `SQLException`.

### 5.1. Do Not Retry Queries on a Timed-Out Connection

Wrong:

```java
try {
    statement.executeQuery();
} catch (SQLException error) {
    statement.executeQuery(); // Dangerous: connection may already be closed.
}
```

This is an **anti-pattern**, with `statement` already defined. If a network timeout closed the connection, retrying on the same connection is invalid. You must **close/discard the connection**, acquire a new connection from the DataSource/pool, and evaluate whether business-level retry is permitted.

### 5.2. Query Timeout Is Not Network Timeout

If a query timeout occurs while the network is still functioning, per JDBC the statement may be canceled and the connection **might still be usable**. However, you must still examine transaction state, driver behavior, and error details; never promise that every `SQLTimeoutException` leaves a connection reusable.

If the network timeout triggers before the query timeout, or query cancellation fails due to the network, JDBC specifies the connection cannot continue to be used.

### 5.3. You Cannot Always Know Whether a Transaction Committed

For example, a client sends COMMIT but the network drops before receiving the reply: the client cannot tell if the server succeeded in committing. This is called an **ambiguous outcome**. Do not automatically retry INSERT/UPDATE/COMMIT without an idempotency key, unique constraint, or suitable transaction/reconciliation protocol.

A network timeout is **not** a transaction rollback guarantee. The connection closing does not prove the preceding operation left the database untouched.

### 5.4. Why Is Closing Just the Connection Not Enough?

If driver tasks using the executor are still active, the application must also manage its own executor lifecycle. Distinguish the two resources:

- **Connection**: uses try-with-resources or a connection-pool-managed logical lease.
- **Executor**: created by its owner, passed to the driver, shared if appropriate, and shut down by the owner when no longer needed.

Closing a connection **does not mean** shutting down the executor; conversely, shutting down the executor is not a way to close a database connection.

## 6. Distinguishing Ownership: Owner, Borrower, and Driver

The **Owner** is the component responsible for creating the resource, managing its lifetime, and closing it. A **Borrower** only uses the resource within its granted scope and **does not close it** unless permitted by contract.

A common architecture:

```text
Application / Infrastructure Lifecycle (OWNER)
    |
    +-- ExecutorService networkControlExecutor
    |       |--- passed to JDBC Connection A
    |       |--- passed to JDBC Connection B
    |       +--- possible driver control tasks
    |
    +-- DataSource / Connection Pool
            |--- Connection A lease
            |--- Connection B lease
            +--- Connection C lease

Request handler 1: borrows connection lease and Executor
Request handler 2: borrows connection lease and Executor
Request handler 3: borrows connection lease and Executor

On app shutdown:
  1) Stop admission/new requests.
  2) Drain/cancel in-flight JDBC work per policy.
  3) Close pool/leases and let necessary driver cleanup run.
  4) OWNER shutdown + awaitTermination executor.
```

This is a **reference ownership pattern**, not the single lifecycle for every library. If the connection pool or framework manages its own executor, the app must follow the **pool's contract** rather than creating extra executors or closing pool-owned resources.

### 6.1. Borrowers Must Not Call Shutdown

Wrong:

```java
void executeOneQuery(Connection connection, ExecutorService borrowed)
        throws SQLException {
    try {
        connection.setNetworkTimeout(borrowed, 15_000);
        // SQL query...
    } finally {
        borrowed.shutdown(); // Wrong: executor is owned by another layer!
    }
}
```

This is an **anti-pattern snippet**: a borrower closes a resource it did not create. Other requests may be using that executor, the driver may need further callbacks, and new submissions will be rejected.

Better: if the method only needs `execute(Runnable)`, accept type `Executor` instead of `ExecutorService`, avoiding directly exposing `shutdown()` inside the method.

### 6.2. Owner Creates a Long-Lived Executor

```java
ExecutorService networkExecutor =
        Executors.newFixedThreadPool(2);
```

This is a snippet in a lifecycle component importing `java.util.concurrent.*`. It is **not** a recommendation to always use two threads; sizing should depend on driver behavior, workload, and coordination needs. With a connection pool holding many connections, a long-lived shared executor is usually better than creating a new executor per request.

### 6.3. A Dedicated ExecutorService per Query Is Leak-Prone

Bad example:

```java
void run(Connection connection) throws SQLException {
    ExecutorService executor = Executors.newSingleThreadExecutor();
    connection.setNetworkTimeout(executor, 15_000);
    // No shutdown; thread lives unnecessarily.
}
```

This is an **anti-pattern** because the method creates an executor without properly managing its lifecycle. Adding `executor.shutdown()` right after the setter risks the driver needing the executor in subsequent operations. The owner should create the executor at the **application/service/pool** scope, or if truly per-connection, ensure its lifetime spans at least connection usage and appropriate cleanup.

### 6.4. Shutting Down Too Early Can Cause Task Rejection

After `ExecutorService.shutdown()`, new submit/execute calls may hit `RejectedExecutionException`. If the driver needs to enqueue a timeout or abort task later, it may fail to execute as intended. The JDBC API does not specify every failure mode when an executor rejects tasks; **avoid the risk** by keeping the executor alive for its proper lifetime.

### 6.5. Shutdown Does Not Equal All Callbacks Completed

`shutdown()` only stops accepting new tasks while letting already-submitted tasks continue. `awaitTermination(timeout, unit)` lets the owner wait until tasks truly finish. `shutdownNow()` attempts to interrupt running tasks, with **no guarantee** all callbacks stop immediately.

In Java 17, `ExecutorService` **does not extend `AutoCloseable`**, so use `try/finally`, `shutdown()`, and `awaitTermination()`. Do not write `try (ExecutorService e=...)` expecting `javac --release 17` to compile it.

## 7. What Characteristics Should a JDBC Executor Have?

A suitable executor should:

- **Have a clear owner** and a lifetime longer than the operations that may need it.
- Be able to run work **independently** of the thread calling JDBC that may be blocked on the network.
- Not depend on the same worker pool already experiencing **starvation** from waiting JDBC calls.
- Not be shut down merely because a single request finished.
- Have reasonable queue/capacity/rejection policies.
- Have monitoring for active threads, queue saturation, rejected tasks, and shutdown.
- Not host very slow business tasks that push driver callbacks behind a backlog.
- Comply with the documentation of the driver and pool in use.

### 7.1. Do Not Share an Executor Saturated by Blocking SQL If Starvation Is Possible

Suppose a pool has only two workers and both are waiting on network I/O. If the driver must schedule a timeout/abort task onto that same stalled pool, no worker is free. **This is a design risk**, not a promise that every driver works that way. Separate a dedicated control executor or use the executor recommended by the driver/pool.

### 7.2. Do Not Assume ForkJoinPool.commonPool Is Suitable by Default

The common pool is shared by many components and primarily tuned for splittable CPU computation. If driver callbacks can block or need isolation, using commonPool makes load and lifecycle harder to manage. Moreover, a module does not own commonPool and should not shut it down. Choose an executor per vendor contracts and infrastructure design.

### 7.3. ThreadFactory Can Name Threads for Observability

You can configure thread names like `jdbc-control-1`, `jdbc-control-2` in the owner-created executor service. This aids thread dumps and monitoring. However, do not use thread names as proof that the driver must invoke the executor on every `setNetworkTimeout` call: scheduling behavior is driver-dependent.

### 7.4. Do Not Treat Executor as an Application Timeout Scheduler

`Executor` only has `execute(Runnable)`. It does **not** have `schedule(Runnable, delay)` like `ScheduledExecutorService`. Counting timeout duration is part of driver/JDBC semantics, not achieved by user code writing `Thread.sleep(milliseconds)` inside the executor.

Do not write:

```java
executor.execute(() -> {
    Thread.sleep(15_000); // Not a JDBC network timeout implementation.
});
```

This is a pseudo **anti-pattern** (doesn't even handle InterruptedException); it does not close the connection properly. The timeout mechanism is the driver's responsibility.

## 8. Complete Java 17+ Program: Testing the JDBC API with a Mock Connection

Because the lesson needs to **compile and run without an external DB server or JDBC driver**, the first example uses a Java **dynamic proxy** creating a mock object implementing `java.sql.Connection`.

**Limitations to understand before running:** This is a **test double (mock/fake)**. It **does not send SQL over the network, does not accurately simulate a real JDBC driver**, and **does not prove socket timeouts occur**. It only verifies:

1. Signatures and calling `setNetworkTimeout(Executor, int)` / `getNetworkTimeout()`.
2. Sharing one executor across two logical connections.
3. Methods do not shut down an executor owned by the caller.
4. Zero value, negative timeout, unsupported driver.
5. `abort(executor)` can dispatch a cleanup callback in the mock model and mark the connection closed.
6. **Only the owner** shuts down the executor after connections/cleanup finish.

**File: `NetworkTimeoutContractDemo.java`**

```java
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.sql.Connection;
import java.sql.SQLException;
import java.sql.SQLFeatureNotSupportedException;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executor;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class NetworkTimeoutContractDemo {
    private static final class FakeDriver implements InvocationHandler {
        private final boolean supportsTimeout;
        private int timeoutMillis;
        private boolean closed;
        private CountDownLatch abortedTaskFinished;

        FakeDriver(boolean supportsTimeout) {
            this.supportsTimeout = supportsTimeout;
        }

        Connection connection() {
            return (Connection) Proxy.newProxyInstance(
                    Connection.class.getClassLoader(),
                    new Class<?>[]{Connection.class}, this);
        }

        @Override
        public Object invoke(Object proxy, Method method, Object[] args)
                throws Exception {
            switch (method.getName()) {
                case "setNetworkTimeout" -> {
                    if (closed) throw new SQLException("connection closed");
                    if (!supportsTimeout) {
                        throw new SQLFeatureNotSupportedException("not supported");
                    }
                    Executor executor = (Executor) args[0];
                    int value = (Integer) args[1];
                    if (executor == null || value < 0) {
                        throw new SQLException("bad arguments");
                    }
                    timeoutMillis = value;
                    return null;
                }
                case "getNetworkTimeout" -> {
                    if (!supportsTimeout) {
                        throw new SQLFeatureNotSupportedException("not supported");
                    }
                    if (closed) throw new SQLException("connection closed");
                    return timeoutMillis;
                }
                case "abort" -> {
                    Executor executor = (Executor) args[0];
                    if (executor == null) throw new SQLException("null executor");
                    closed = true;
                    abortedTaskFinished = new CountDownLatch(1);
                    executor.execute(abortedTaskFinished::countDown);
                    return null;
                }
                case "close" -> {
                    closed = true;
                    return null;
                }
                case "isClosed" -> {
                    return closed;
                }
                case "isValid" -> {
                    return !closed;
                }
                case "toString" -> {
                    return "FakeJdbcConnection";
                }
                default -> throw new SQLFeatureNotSupportedException(
                        "Mock only supports timeout/lifecycle methods");
            }
        }
    }

    public static void main(String[] args) throws Exception {
        ExecutorService ownedExecutor = Executors.newSingleThreadExecutor();
        try {
            FakeDriver driverA = new FakeDriver(true);
            FakeDriver driverB = new FakeDriver(true);
            try (Connection a = driverA.connection();
                 Connection b = driverB.connection()) {
                a.setNetworkTimeout(ownedExecutor, 12_000);
                b.setNetworkTimeout(ownedExecutor, 15_000);
                System.out.println("A timeout ms = " + a.getNetworkTimeout());
                System.out.println("B timeout ms = " + b.getNetworkTimeout());
                System.out.println("executor still open = " +
                        !ownedExecutor.isShutdown());

                a.setNetworkTimeout(ownedExecutor, 0);
                System.out.println("A disabled = " +
                        (a.getNetworkTimeout() == 0));

                boolean invalidRejected = false;
                try {
                    a.setNetworkTimeout(ownedExecutor, -1);
                } catch (SQLException expected) {
                    invalidRejected = true;
                }
                System.out.println("negative timeout rejected = " +
                        invalidRejected);

                boolean unsupported = false;
                try (Connection c = new FakeDriver(false).connection()) {
                    c.setNetworkTimeout(ownedExecutor, 5_000);
                } catch (SQLFeatureNotSupportedException expected) {
                    unsupported = true;
                }
                System.out.println("unsupported detected = " + unsupported);

                b.abort(ownedExecutor);
                System.out.println("B closed after abort = " + b.isClosed());
                System.out.println("abort callback done = " +
                        driverB.abortedTaskFinished.await(5, TimeUnit.SECONDS));
            }
        } finally {
            ownedExecutor.shutdown();
            if (!ownedExecutor.awaitTermination(5, TimeUnit.SECONDS)) {
                ownedExecutor.shutdownNow();
            }
        }
        System.out.println("owned executor terminated = " +
                ownedExecutor.isTerminated());
    }
}
```

Compile and run (no JDBC driver/DB needed):

```bash
javac --release 17 NetworkTimeoutContractDemo.java
java NetworkTimeoutContractDemo
```

**Stdout verified on Windows/JDK 24, Java 17-compatible:**

```text
A timeout ms = 12000
B timeout ms = 15000
executor still open = true
A disabled = true
negative timeout rejected = true
unsupported detected = true
B closed after abort = true
abort callback done = true
owned executor terminated = true
```

### 8.1. Role of the Dynamic Proxy

`Proxy.newProxyInstance` creates an object implementing the `Connection` interface. `FakeDriver.invoke()` responds to selected methods used in the demo. Other methods intentionally throw `SQLFeatureNotSupportedException`; this is not a full-featured JDBC driver.

### 8.2. Two Connections Sharing One Executor Is Valid

Both `a.setNetworkTimeout(ownedExecutor, ...)` and `b.setNetworkTimeout(ownedExecutor, ...)` receive the **same executor**. An executor can be shared across multiple connections if the owner designs and sizes it appropriately. Calling the setter itself does not cause the executor to shut down.

### 8.3. Timeout Configuration Belongs to the Connection, Not the Executor

The two connections receive different values 12,000 ms and 15,000 ms in the mock, even with the same executor. This illustrates that **network timeout thresholds are configured per Connection**; the executor is a supporting execution resource, not an object holding a "global timeout" for all connections.

### 8.4. Why Use CountDownLatch?

The mock `abort` submits a callback to the executor and returns. `CountDownLatch.await` waits for the simulated callback to finish before the owner shuts down. The `Connection.abort` Javadoc states that resource release **may continue after abort returns**.

However, the demo does **not** prove a real JDBC driver necessarily submits one callback or calls `countDown` similarly. Execution details and post-abort task status are implementation-specific.

### 8.5. Why Is "executor still open = true" Important?

It proves the code configuring the two connections **does not usurp shutdown authority** over the executor. In practice, if multiple requests share an executor, shutting it down from a short-lived method would break other requests and driver cleanup.

### 8.6. Why Only Mock Behavior Was Tested, Not Real Network Timeouts

A real network timeout requires a JDBC driver and database/network fault injection. The fake above does not wait 12 or 15 seconds and does not close a connection due to a stalled socket read. Never treat output "A timeout ms = 12000" as proof that a production driver supports network or exact deadlines.

## 9. Java 17+ Program: Expressing Timeout Policy and Checking Ordering

A service can group configuration numbers with **explicit units** and catch nonsensical configurations at startup.

**File: `TimeoutPolicyDemo.java`**

The following program presents an **example application policy**: login timeout must be positive, query timeout must be positive, and network timeout must be positive and greater than query timeout. This is **not mandatory JDBC validation**: JDBC permits 0 to disable network timeout and permits different timeout levels depending on the use case. This record is intentionally stricter than the API to illustrate a "network timeout as last guard" configuration.

```java
import java.util.concurrent.TimeUnit;

public class TimeoutPolicyDemo {
    private record Policy(int loginSeconds, int querySeconds,
                          int networkMillis) {
        Policy {
            if (loginSeconds <= 0 || querySeconds <= 0 ||
                    networkMillis <= 0) {
                throw new IllegalArgumentException("timeouts must be positive");
            }
            long queryMillis = TimeUnit.SECONDS.toMillis(querySeconds);
            if (networkMillis <= queryMillis) {
                throw new IllegalArgumentException(
                        "network guard must be greater than query timeout");
            }
        }
    }

    public static void main(String[] args) {
        Policy p = new Policy(3, 5, 15_000);
        System.out.println("login timeout seconds = " + p.loginSeconds());
        System.out.println("query timeout seconds = " + p.querySeconds());
        System.out.println("network timeout millis = " + p.networkMillis());
        System.out.println("query before network = " +
                (TimeUnit.SECONDS.toMillis(p.querySeconds()) <
                 p.networkMillis()));

        boolean wrongOrderRejected = false;
        try {
            new Policy(3, 12, 5_000);
        } catch (IllegalArgumentException expected) {
            wrongOrderRejected = true;
        }
        System.out.println("wrong order rejected = " + wrongOrderRejected);
    }
}
```

Run:

```bash
javac --release 17 TimeoutPolicyDemo.java
java TimeoutPolicyDemo
```

**Stdout verified on Windows/JDK 24:**

```text
login timeout seconds = 3
query timeout seconds = 5
network timeout millis = 15000
query before network = true
wrong order rejected = true
```

### 9.1. Why Use TimeUnit?

`TimeUnit.SECONDS.toMillis(querySeconds)` makes unit conversion explicit and safer than writing `querySeconds * 1000` with `int`, which can overflow for large values. Here, the comparison uses `long`; `networkMillis` remains `int` per the JDBC signature.

### 9.2. Should Configuration Accept Duration?

Yes: `java.time.Duration` is a good abstraction in application code, converting to `int` milliseconds/seconds when calling JDBC. However, you must validate:

- Non-negative or positive values per policy.
- Conversion might exceed `Integer.MAX_VALUE` milliseconds.
- Durations with sub-millisecond parts may be rounded/truncated when changing units.
- Never confuse `Duration.ofSeconds(15)` with passing `15` ms to the setter.

If business logic needs a duration exceeding the `int` ms limit, do not silently cast; choose a cap or a specific driver setting with a different documented range.

### 9.3. Relationship with Transaction Timeout

JDBC documentation recommends setting network timeout high enough not to trigger before normal timeouts such as transaction timeouts. The example record only compares against **query timeout**, without modeling transaction framework timeouts. In production, evaluate the entire timeout stack, request deadlines, and recovery policy.

## 10. Java 17+ Program: Borrowers Must Not Close the Executor

To isolate **ownership** completely from driver implementations, this example uses only `java.util.concurrent`, simulating a component receiving an `Executor` to dispatch callbacks. There is no Connection or DB, because the goal is proving **the borrower uses, the owner closes**.

**File: `BorrowedExecutorDemo.java`**

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executor;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class BorrowedExecutorDemo {
    private static void useBorrowed(Executor executor,
                                    CountDownLatch completed) {
        executor.execute(completed::countDown);
        // Never close/shutdown an executor owned by our caller.
    }

    public static void main(String[] args) throws Exception {
        ExecutorService owner = Executors.newFixedThreadPool(2);
        boolean allCallbacks;
        boolean remainedOpen;
        try {
            CountDownLatch completed = new CountDownLatch(3);
            useBorrowed(owner, completed);
            useBorrowed(owner, completed);
            useBorrowed(owner, completed);
            allCallbacks = completed.await(5, TimeUnit.SECONDS);
            remainedOpen = !owner.isShutdown();
        } finally {
            owner.shutdown();
            if (!owner.awaitTermination(5, TimeUnit.SECONDS)) {
                owner.shutdownNow();
            }
        }
        System.out.println("callbacks completed = " + allCallbacks);
        System.out.println("borrowed executor remained open = " + remainedOpen);
        System.out.println("owner terminated executor = " +
                owner.isTerminated());
    }
}
```

Run:

```bash
javac --release 17 BorrowedExecutorDemo.java
java BorrowedExecutorDemo
```

**Stdout verified on Windows/JDK 24:**

```text
callbacks completed = true
borrowed executor remained open = true
owner terminated executor = true
```

### 10.1. Why Does the Method Only Accept Executor?

`useBorrowed(Executor executor, ...)` only needs `execute()`, not `shutdown()` authority. Accepting the minimal interface expresses intent: the method **does not own the lifecycle**.

### 10.2. Why Does the Owner Call shutdown After Callbacks Finish?

`CountDownLatch.await` waits for all three callbacks to complete. Only then does the owner close the pool in `finally`. In real JDBC, situations can be more complex: driver callbacks may not expose handles you manage, so the owner must design shutdown after stopping operations and releasing the connection pool.

### 10.3. What If awaitTermination Times Out?

The demo calls `shutdownNow()` if tasks fail to finish in time. In production, you may need warning logs, additional deadlines, and tracking of remaining tasks. `shutdownNow()` is an effort to interrupt tasks, with **no guarantee** all stop immediately.

### 10.4. Is This a JDBC Query Example?

No. It demonstrates the executor ownership principle in Java concurrency. To apply it to JDBC, services/pools can **borrow the same Executor** via `Connection.setNetworkTimeout` and only the owner stops the executor.

## 11. Integration Pattern with Real DataSource and PreparedStatement

In real applications, use `javax.sql.DataSource` to create/lease Connections; this is the Java-recommended API rather than relying directly on a global DriverManager setup.

Below is a **compilable Java 17+ class template**, runnable only when the application provides:
- A `DataSource` configured with a real JDBC driver and database.
- An `orders` table with `id` and `status` columns.
- An active Executor owned by the infrastructure layer.

**Integration template file: `JdbcTimeoutUseCase.java`** — class has no `main()` because it depends on application wiring; **no fixed stdout** to avoid fabricating database responses.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.concurrent.Executor;
import javax.sql.DataSource;

public final class JdbcTimeoutUseCase {
    private final DataSource dataSource;
    private final Executor networkExecutor;

    public JdbcTimeoutUseCase(DataSource dataSource,
                              Executor networkExecutor) {
        this.dataSource = Objects.requireNonNull(dataSource);
        this.networkExecutor = Objects.requireNonNull(networkExecutor);
    }

    public List<Long> findReadyOrderIds() throws SQLException {
        List<Long> ids = new ArrayList<>();
        try (Connection connection = dataSource.getConnection()) {
            connection.setNetworkTimeout(networkExecutor, 15_000);
            try (PreparedStatement statement = connection.prepareStatement(
                    "SELECT id FROM orders WHERE status = ?")) {
                statement.setString(1, "READY");
                statement.setQueryTimeout(5);
                try (ResultSet result = statement.executeQuery()) {
                    while (result.next()) {
                        ids.add(result.getLong(1));
                    }
                }
            }
        }
        return ids;
    }
}
```

### 11.1. Where Is the Executor Owned?

The constructor only receives `Executor` and keeps a reference to **use** it, never calling `shutdown()`. The application configuration component creates an appropriate `ExecutorService`, passes it to `JdbcTimeoutUseCase`, and **closes that exact ExecutorService during application shutdown** after operations/pools no longer need it.

### 11.2. Where Is the Connection Owned?

`findReadyOrderIds()` borrows a `Connection` from the DataSource within a try-with-resources scope and closes the logical connection handle at the end. If the DataSource is a connection pool, `close()` on the logical handle normally **returns the connection to the pool** rather than closing the physical socket immediately. Resetting network timeout and connection state is the pool's responsibility/configuration; do not guess or override arbitrarily.

### 11.3. PreparedStatement and ResultSet Must Be Closed

Try-with-resources closes `ResultSet`, `PreparedStatement`, and `Connection` when leaving scope, even if an exception is thrown. Closing these JDBC resources **does not shut down the executor**. Obtain timeout/transaction behavior from the actual driver/pool contract.

### 11.4. What If the Driver Does Not Support setNetworkTimeout?

The method can throw `SQLFeatureNotSupportedException`, a subclass of `SQLException`. In the pattern above, the exception propagates to the caller rather than silently ignoring an important safety policy. Applications may choose to fail startup or use a verified **driver-specific socket/read timeout** configured on the pool; however, do not claim that `setQueryTimeout` alone fully replaces network timeout functionality.

### 11.5. Should You Reset Network Timeout in finally?

If the connection is **pool-supplied**, check whether the pool resets connection state on return. Many pools manage connection attributes per their own policies. Do not unconditionally call `setNetworkTimeout(executor, 0)` right before `close()`, as it could corrupt the baseline timeout of the pooled physical connection.

For an application-owned connection shared across coordinated scopes, you can read `getNetworkTimeout()` beforehand, adjust it temporarily, and restore it **if the connection is still open**. However, handle exceptions in `finally` carefully so you don't mask the primary error. In production, applying a consistent policy at connection creation/checkout is usually simpler.

## 12. Ensuring Driver Support: SQLFeatureNotSupportedException

The JDBC interface defines `setNetworkTimeout`, which **does not mean every vendor driver must implement it**. If unsupported, the Javadoc specifies `SQLFeatureNotSupportedException`.

### 12.1. Do Not Catch and Assume Timeout Is Still Active

Wrong:

```java
try {
    connection.setNetworkTimeout(executor, 15_000);
} catch (SQLFeatureNotSupportedException ignored) {
    // Dangerous: application proceeds as if network is protected.
}
```

This is an anti-pattern if the timeout is a mandatory operational requirement. If ignored, JDBC calls may still hang indefinitely under poor network conditions.

Better:

```java
try {
    connection.setNetworkTimeout(executor, 15_000);
} catch (SQLFeatureNotSupportedException unsupported) {
    throw new SQLException(
            "JDBC driver cannot enforce the required network timeout",
            unsupported);
}
```

This is a **snippet inside a method**; logging/alerting and fallback strategies depend on the app. In production, many teams verify capability at startup or in integration tests instead of waiting for the first failure in production traffic.

### 12.2. Driver Alternatives May Exist

Some drivers offer **connectTimeout**, **socketTimeout**, **readTimeout**, **queryTimeout**, or similarly named properties. These are **not uniform across vendors** and may be configured in the JDBC URL, DataSource properties, or proprietary APIs. Consult the exact driver version in use and test real network faults before claiming equivalence to `setNetworkTimeout`.

### 12.3. The Getter Can Also Be Unsupported

`connection.getNetworkTimeout()` can also throw `SQLFeatureNotSupportedException`. Do not use the getter as a "free capability probe" and assume every driver shares identical semantics. Use connection integration tests, vendor documentation, and pool configuration.

## 13. Connection.abort(Executor): Related, Not Identical to setNetworkTimeout

JDBC provides:

```java
connection.abort(executor);
```

`abort` is designed to **terminate an open connection**, usable from an administrative thread when a stuck connection must be released. Java 17 documentation states:

- The connection is marked closed.
- The physical connection to the database is closed.
- Associated resources are released.
- Threads currently accessing the connection either proceed to completion or throw SQLException.
- When `abort` returns, the connection is marked closed, though the executor **may still be running tasks** to release resources.
- Calling `abort` on an already-closed connection is a no-op.

### 13.1. When to Use abort?

Use it under a controlled **cancellation/emergency policy**, e.g., an administrator wants to free a network-hung connection per driver/pool requirements. Never use `abort` whenever a normal query finishes: use `close()` or return the logical connection to the pool via try-with-resources.

### 13.2. Automatic Network Timeout Differs from Active Abort

- `setNetworkTimeout` pre-configures a threshold for the driver to detect and close the connection if waiting too long for a reply.
- `abort` is an active call to terminate the connection.

Both involve an executor and can terminate a connection, yet they **are not the same API**, and an abort call cannot automatically be treated as a query timeout.

### 13.3. Why Calling shutdown on the Executor Right After abort Can Be Wrong

The Javadoc clearly states the executor **may still handle resource release after abort returns**. If the owner calls `shutdownNow()` immediately, cleanup can be interrupted. If a borrower shuts down a shared executor, it is even worse because it impacts other connections.

The owner should coordinate:
- Stop new work.
- Call abort when policy allows.
- Monitor connection/pool shutdown and driver cleanup as observable.
- Give submitted tasks a chance to finish.
- Finally shut down the executor and awaitTermination with a reasonable deadline.

### 13.4. An Executor Does Not Guarantee Every Cleanup Completes

Even with an active executor, network/driver errors can occur. `abort` does not make a broken connection reusable; it does not "undo" DB operations with unknown outcomes. Recovery policies and diagnostics are required.

## 14. Separating Connection Pool Lifecycle from Executor Lifecycle

In many production applications, both are managed by a framework:

```text
App runtime
  |--> DataSource / JDBC connection pool
  |      |--> logical Connection lease (request 1)
  |      |--> logical Connection lease (request 2)
  |      |--> physical database connections
  |
  |--> ExecutorService (if app-owned)
         |--> driver support tasks / abort callbacks

Request 1 finishes:
  close(logical Connection) -> pool manages return/eviction
  DO NOT shutdown(ExecutorService).

Entire app finishes:
  stop admission -> drain in-flight -> pool close
  -> owner shutdown(ExecutorService) -> awaitTermination.
```

### 14.1. Pools May Alter Physical Connection State

A `Connection` returned by a pool may be a **wrapper** around a physical connection. `setNetworkTimeout` might be forwarded to the driver or managed by the pool in its own way. Pool/driver documentation governs how resets happen. Calling `close()` on the logical handle **does not necessarily** close the socket.

Do not assume `getNetworkTimeout()` after checkout is always 0, as the pool may apply a nonzero baseline.

### 14.2. Do Not Retain Logical Connections After Closing

If try-with-resources closes the connection, do not keep a `PreparedStatement`/`ResultSet` from it to read on another thread. When a network timeout closes the connection, dependent objects are affected too. The JDBC lifecycle contract must be respected.

### 14.3. Do Not Concurrently Use One Connection Across Threads Unless Driver Guarantees It

Some JDBC drivers/pools do not support concurrent operations on the same Connection. Network timeout does not make a Connection immutable/thread-safe. A logical JDBC transaction typically belongs to a single thread/unit of work, or follows concurrency support confirmed in driver docs. Sharing an `Executor` **does not mean** a `Connection` should be shared across requests.

### 14.4. Stop the Pool Before Stopping the Executor?

If the executor may be used by the driver for timeouts/aborts while the pool is closing connections, keep it alive long enough. Exact ordering depends on integration and whether the pool owns the executor; document dependencies so shutdown does not create a wait cycle.

## 15. Fault Scenarios to Test in a Test Environment

Network timeout is a fault-tolerance feature; **testing only the happy path is insufficient**.

### 15.1. Database Fails to Reply to a Request

When simulating packet loss/network partition after a query is sent, measure:

- Does the waiting thread exit per policy?
- Does the driver throw SQLException?
- Is the Connection marked closed and removed by the pool?
- Are associated Statements/ResultSets still usable?
- Are any threads/resources held for too long?
- Does the application perform safe business retries?

Do not demand exact wall-clock timing like 15,000 ms down to the millisecond: drivers may round, network faults are not perfectly deterministic, and there may be multiple internal requests.

### 15.2. Slow Query While Network Is Healthy

A deliberately CPU/lock-slow SQL query may hit `setQueryTimeout` first while `setNetworkTimeout` is set higher. The expectation is that the statement timeout is handled while the connection may remain usable if appropriate. However, DB/driver conditions may require rolling back the transaction or evicting the connection from the pool; do not hardcode an assumption that "every query timeout leaves the connection alive".

### 15.3. Network Timeout Before Query Timeout

Misordered configuration or a badly degraded network can trigger the network guard first. In that case the connection closes. Test that code does not attempt to reuse the connection and that the pool creates/leases a new one per policy.

### 15.4. Premature Executor Shutdown

You can design controlled integration tests confirming the system **never shuts down the shared executor** during a request scope. Do not intentionally break production by killing a shared executor; use test doubles/fault injection and inspect lifecycle logs.

### 15.5. Driver Does Not Support Network Timeout

Write a test with a mock like the demo or a driver in a test environment that lacks the method, verifying the application **fails fast** if network timeout is mandatory. If falling back, test the chosen vendor-specific timeout itself.

### 15.6. Connection Pool Reused After Borrow

Test leasing a logical connection, configuring its timeout, and returning it to the pool. Does the next checkout receive the proper baseline per pool policy? Do not extrapolate from a different driver's behavior. Ensure timeouts do not leak between clients with differing policies.

### 15.7. Shutdown with Pending Transactions

Test the sequence: stop accepting new requests → wait for or cancel running transactions → close pool → owner shuts down executor. Observe threads, connection metrics, and shutdown errors. Avoid deadlocks caused by pool shutdown waiting on an already-stopped executor.

## 16. Timeouts Do Not Equal Safe Cancellation in All Cases

An application might wrap a JDBC task in `Future.get(timeout)`:

```java
Future<?> queryFuture = executor.submit(() -> runQuery());
queryFuture.get(5, TimeUnit.SECONDS);
```

This is an **illustrative snippet**: `executor` and `runQuery` are application-defined. It limits **how long the caller waits on the Future**, without guaranteeing JDBC network I/O was canceled or the connection closed when the Future times out. If the worker is blocked inside the driver, `Future.cancel(true)` may fail to interrupt the socket read depending on the driver.

Therefore, layer protections:

- Caller deadline: bounds how long the user/API waits.
- Query timeout: driver requests statement cancellation per API.
- Network timeout: network-hang guard that may close the connection.
- Driver socket/connect timeout: vendor-specific settings if needed.
- Transaction recovery: handles possibly unknown DB state.

### 16.1. Do Not Spawn New Tasks While Forgetting to Cancel Old Ones

If the caller times out while the old JDBC task keeps running, immediately retrying a new task can hit the DB with **duplicate queries** and exhaust the connection pool. Track in-flight operations, cancellation, retry budgets, and idempotency.

### 16.2. Do Not Confuse Query Timeout with Pool-Acquisition Timeout

If no connection is free, a thread may wait inside `dataSource.getConnection()` **before ever obtaining a Connection to call setNetworkTimeout**. That belongs to pool acquisition/login configuration. Setting a network timeout on a connection cannot fix an exhausted pool upfront.

## 17. Millis Values, Overflow, and Safe Configuration

The JDBC signature uses `int milliseconds`. That means you cannot pass an arbitrarily large `long` milliseconds without validation.

### 17.1. Configuring with Duration

An application-layer helper:

```java
static int positiveMillis(Duration timeout) {
    Objects.requireNonNull(timeout, "timeout");
    long millis = timeout.toMillis();
    if (millis <= 0 || millis > Integer.MAX_VALUE) {
        throw new IllegalArgumentException("timeout out of JDBC range");
    }
    return (int) millis;
}
```

This is a **snippet** importing `java.time.Duration` and `java.util.Objects`. When Duration is not a whole number of milliseconds, `toMillis()` may truncate sub-ms parts; if that affects SLAs, add rounding/validation policy. `Duration.toMillis()` can also throw `ArithmeticException` if conversion overflows `long`.

### 17.2. Check Bounds Before Casting

Wrong:

```java
int networkMillis = (int) duration.toMillis();
```

If Duration is too large, casting `long→int` **truncates bits** and can yield a negative or unexpected number. Validate first, like the helper above.

### 17.3. Zero Has Special Meaning, Not "Unconfigured"

If application configuration omits a value, use an explicit state type like `Optional<Duration>`/a config object to distinguish:
- Leave pool/vendor default.
- Explicitly set nonzero network timeout.
- Explicitly disable with 0.

Do not convert missing configurations into 0 and accidentally disable the pool's baseline timeout.

### 17.4. Drivers May Round

JDBC states that if a driver lacks millisecond resolution, it may round up to the nearest second. Thus 1,500 ms may effectively become 2 seconds depending on the driver. If an application needs strict millisecond deadlines, test the real driver/network and consider alternative architectures rather than relying solely on the setter.

## 18. Testing Logic Independently of Real Networks

Two test categories should remain **separate**:

### 18.1. Unit Tests with Fake Connection

Unit tests can use dynamic proxies like `NetworkTimeoutContractDemo` to verify:
- Application calls `setNetworkTimeout` with the expected `Executor` and millis.
- Failure states propagate.
- Caller never shuts down a borrowed executor.
- `Connection.close` is called upon scope exit.
- Unsupported driver behavior is handled per policy.

Unit tests **do not prove** a database driver's ability to break a real socket read.

### 18.2. Integration Tests with Real Driver/Database

Use the exact database/driver version deployed in production, induce network faults in a controlled test environment, and observe real behavior. Include tests for:
- Normal responses.
- Slow server query processing.
- Network drop after request transmission.
- Timeout while reading multi-batch results.
- Timeout during a write transaction.
- Pool recovery and reconnection.
- Shutdown while a request is blocked.
- Drivers supporting only certain timeouts.

Do not run destructive fault injection against production databases.

### 18.3. Assertions to Avoid

- "Task always times out at exactly 15,000 ms; 1 ms off is a bug."
- "When query timeout occurs, Connection is definitely closed."
- "When network timeout occurs, Connection can still be reused."
- "Calling the setter definitely submits exactly 1 Runnable to the Executor."
- "If Future.get() times out, the JDBC driver has stopped executing."
- "Connection.close() must shut down any Executor."
- "Every JDBC driver supports setNetworkTimeout."
- "An uncertain commit outcome after network failure is impossible."

### 18.4. Assertions to Include

- Timeout policy uses correct units and ranges.
- Connection is closed if the driver detects a network timeout per contract.
- No new queries issued on a connection marked closed.
- Unsupported driver errors are handled.
- Shared executor remains active throughout connection usage.
- Owner shuts down pool/executor in order with deadlines.
- Query timeout and network timeout are configured independently.
- Transaction retries follow an idempotency/reconciliation policy.

## 19. Operational Monitoring

Useful metrics:

- Count of network timeout events/SQLExceptions classified by SQLState/vendor code.
- Query timeout events/SQLTimeoutException.
- Connection pool active/idle/pending acquisition counts.
- Checkout, execution, result streaming, commit, and close durations.
- Rate of connections marked broken/evicted/recreated.
- Callbacks received by the executor, active threads, queue size, and rejection count (if measurable).
- Thread dumps for blocked JDBC calls.
- TCP/network fault metrics and database server logs.
- Ambiguous transaction outcomes and retry/duplicate counts.
- Shutdown/drain duration during deployments.
- Percentage of DataSources/drivers genuinely supporting network timeout.

### 19.1. Do Not Log Passwords or Connection Strings Containing Secrets

When logging SQLExceptions, you may record SQLState, vendor code, operation name, timeout policy, anonymized connection ID, and correlation ID. Do not write JDBC URLs with passwords or SQL literals containing sensitive data into logs.

### 19.2. Do Not Rely on Only One Exception Class

A network failure may surface as different `SQLException` subclasses depending on driver and root cause. `SQLTimeoutException` is neither the sole indicator of a network timeout nor always a sign of a closed connection. Use SQLState, vendor code, connection health, pool diagnostics, and driver docs to classify.

### 19.3. Why Monitor Executor Rejections?

If the executor is already shut down or its queue overflows, submitted tasks may be rejected. This can indicate lifecycle/sizing bugs. Do not assume the JDBC driver always logs errors in a fixed format; build monitoring around the owned executor and vendor integrations.

## 20. Common Mistakes

**1. "`setNetworkTimeout(..., 15)` means 15 seconds."** Wrong; 15 milliseconds.

**2. "`setQueryTimeout(15)` means 15 milliseconds."** Wrong; 15 seconds.

**3. "Network timeout guarantees an entire HTTP request stays within deadline."** Wrong; it governs waiting for database replies per the driver.

**4. "Network timeout is identical to query timeout."** Wrong; network timeout can close the connection.

**5. "If query timeout expires, the connection is always closed."** Not the default JDBC contract; depends on network/driver/transaction state.

**6. "If network timeout expires, just retry on the same connection."** Wrong; the connection is marked closed per contract.

**7. "`setNetworkTimeout` makes queries run asynchronously."** Wrong; the executor is a tool the driver may use for timeout/cleanup support.

**8. "Executor is the SQL query worker pool of the Connection."** Wrong; there is no guarantee SQL runs there.

**9. "A request may shut down the shared executor once its SQL finishes."** Wrong; borrowers lack closing authority.

**10. "Every query should create `newSingleThreadExecutor`."** No; usually creates overhead/leaks and hard-to-manage lifetimes.

**11. "Java 17 `ExecutorService` works with try-with-resources."** Wrong; Java 17 does not implement AutoCloseable.

**12. "`Connection.close` automatically shuts down the executor passed to the setter."** No such contract exists.

**13. "Once `Connection.abort` returns, no cleanup tasks remain."** Wrong; Javadoc permits the executor to keep running.

**14. "`Runnable::run` definitely creates an independent worker."** Wrong; it executes inline on the calling thread.

**15. "Pass null for executor so the driver chooses its own."** Not per standard API; null is invalid.

**16. "Sharing an executor means every Connection shares the same network timeout."** Wrong; timeout is configured per connection.

**17. "Calling the setter changes the timeout of already-waiting JDBC requests."** No; the API states it does not affect outstanding requests.

**18. "Timeout 0 means fail immediately."** Wrong; 0 sets no JDBC network timeout limit.

**19. "Every JDBC driver supports `setNetworkTimeout` because the interface declares it."** Wrong; drivers may not support it.

**20. "Catching `SQLFeatureNotSupportedException` and ignoring it still protects the network."** No; lacking protection requires an explicit fallback or fail-fast policy.

**21. "Network timeout timing is always exact to the millisecond."** Wrong; drivers may round up to seconds.

**22. "A JDBC method always sends only one network request."** Wrong; drivers may split it into multiple transmissions.

**23. "`getNetworkTimeout` always returns the exact setter value even through pools/wrappers."** Cannot promise without checking the implementation; inspect at runtime.

**24. "Once the pool closes, the executor can stop before cleanup."** Not always true; check dependencies.

**25. "Stopping the executor is equivalent to closing the Connection."** Wrong; two separate resources.

**26. "Setting network timeout on Connection fixes waiting for pool acquisition."** Wrong; there is no Connection yet at that stage.

**27. "`Future.get(timeout)` cancels socket reads in JDBC."** No; it only bounds how long the caller waits on the Future.

**28. "`Future.cancel(true)` guarantees the driver stops running SQL."** No; interrupt support depends on the driver.

**29. "Network timeout automatically rolls back every transaction."** Wrong; write/commit outcomes may be unknown.

**30. "On timeout, retrying INSERT immediately definitely won't duplicate."** Wrong; idempotency/reconciliation is required.

**31. "No need to close ResultSet/PreparedStatement if network timeout is set."** Wrong; try-with-resources remains essential.

**32. "A borrower should take ExecutorService and call shutdown to be clean."** Wrong; accept Executor when only execute is needed.

**33. "Letting a shared executor clog with blocking SQL won't affect callbacks."** It can cause starvation; proper sizing/isolation is required.

**34. "A mock Connection proves real network faults are handled."** Wrong; unit tests only check wiring/lifecycle.

**35. "Every connection pool resets `setNetworkTimeout` identically."** No; read pool docs and test the exact version.

**36. "Setting timeout very low always improves reliability."** Wrong; can repeatedly drop healthy connections.

**37. "Casting `Duration.toMillis` to int needs no overflow check."** Wrong; casting can alter the value.

**38. "Query timeout is in seconds and network timeout is also in seconds."** Wrong; they use different units.

**39. "`setNetworkTimeout` makes the DB server immediately stop computing SQL."** No; a client-side JDBC network timeout is not proof the server canceled/rolled back.

**40. "Every `SQLTimeoutException` reports the exact same root cause."** No; observe context and driver SQLState as well.

## 21. Practical Implementation Checklist

- [ ] Determined need for protection against network partitions/hanging socket reads?
- [ ] Does the actual JDBC driver support `Connection.setNetworkTimeout`?
- [ ] Verified on the exact driver version and connection pool version?
- [ ] Timeout uses **milliseconds**, not confused with queryTimeout seconds?
- [ ] Network timeout set sufficiently higher than normal timeouts per policy?
- [ ] If transaction timeout exists, compared precedence and total budget?
- [ ] If HTTP deadline exists, distinguished end-to-end deadline from per-request network timeout?
- [ ] Treated timeout 0 as "disable" rather than 0 ms?
- [ ] Negative values rejected?
- [ ] If config uses Duration, checked `int` millis range/overflow?
- [ ] Not assuming millisecond-exact timeout firing?
- [ ] Not assuming the setter alters outstanding requests?
- [ ] Not assuming network timeout applies before a connection exists?
- [ ] Executor is non-null and suitable for the driver?
- [ ] Executor can perform work independently of a blocked JDBC thread?
- [ ] Executor is never shut down by requests/borrowers?
- [ ] Owner of ExecutorService clearly defined as app/service/pool?
- [ ] Not creating a new executor per query without clear reason/lifecycle?
- [ ] Not shutting down executor right after `setNetworkTimeout`?
- [ ] Not relying on commonPool and then trying to shut down the shared pool?
- [ ] Executor protected from starvation by other blocking operations?
- [ ] Owner implements lifecycle: stop admission, drain/cancel, close resources, and shutdown/await?
- [ ] In Java 17, using shutdown/finally instead of try-with-resources for ExecutorService?
- [ ] Connection and ResultSet/PreparedStatement use try-with-resources?
- [ ] If using a pool, verified its network-timeout reset policy on lease return?
- [ ] Not sharing one Connection across threads contrary to driver contract?
- [ ] On query timeout, checking transaction/connection state instead of blindly reusing?
- [ ] On network timeout, discarding closed connection and obtaining a new one?
- [ ] Not retrying writes/commits when outcome is unclear without idempotency?
- [ ] `SQLFeatureNotSupportedException` handled explicitly?
- [ ] If falling back to driver socket timeout, checked vendor docs?
- [ ] Real network faults tested, not just mocks?
- [ ] Slow query with healthy network tested?
- [ ] Pool recovery/connection eviction tested?
- [ ] Monitoring configured for timeout rates, executor rejections, thread counts, and pool health?
- [ ] Logs distinguish SQLState/vendor code and protect credentials?
- [ ] APIs used are current in Java 17+, without legacy assumptions?

## 22. Self-Check Questions

**1.** What parameters does `Connection.setNetworkTimeout` take? — `Executor` and `int milliseconds`.

**2.** What is the unit of network timeout? — Milliseconds.

**3.** What is the unit of `Statement.setQueryTimeout`? — Seconds.

**4.** What does network timeout value 0 mean? — No JDBC network timeout limit is set.

**5.** What happens if milliseconds is negative? — `SQLException` per JDBC contract.

**6.** What if executor is null? — `SQLException` per JDBC contract.

**7.** What may a driver throw if it does not support network timeout? — `SQLFeatureNotSupportedException`.

**8.** Where are query timeout and network timeout set? — Query timeout on `Statement`, network timeout on `Connection`.

**9.** When network timeout actually expires, what happens to the Connection? — Marked closed and should not be reused.

**10.** Does query timeout necessarily close the Connection? — Not by default if the network still works and the driver handles cancellation; verify actual state.

**11.** Does `setNetworkTimeout` alter already-outstanding JDBC requests? — No.

**12.** Can a driver round timeout values? — Yes, if it lacks millisecond resolution.

**13.** Does `setNetworkTimeout` mean an entire HTTP request timeout? — No.

**14.** Does the Executor run all SQL statements? — There is no such contract.

**15.** Should `Runnable::run` be used as the default executor for network timeout? — No, if independent callback execution is required; check driver requirements.

**16.** Can one ExecutorService be supplied to two Connections? — Yes, if the owner designs/sizes it properly.

**17.** Who is allowed to shut down the executor? — The component that **owns** it, not arbitrary borrowers.

**18.** Why not create an executor per query? — Overhead, resource leaks, and hard-to-guarantee lifetimes.

**19.** Is Java 17's `ExecutorService` `AutoCloseable`? — No.

**20.** What is the risk of stopping the executor right after the setter? — The driver may still need the executor for later work.

**21.** Can `abort(Executor)` return before cleanup completes? — Yes.

**22.** Does `Connection.close()` shut down the executor? — Not per the JDBC contract.

**23.** What unit does `DataSource.setLoginTimeout` use? — Seconds.

**24.** Which API owns pool acquisition timeout? — The connection pool, not `Connection.setNetworkTimeout`.

**25.** Does `Future.get(timeout)` necessarily cancel JDBC I/O? — No, it only limits how long the caller waits on the Future.

**26.** If a network timeout happens after a COMMIT request, is the DB guaranteed not to have committed? — No, the outcome may be unknown.

**27.** Should writes be retried automatically when the outcome is unknown? — Only under an idempotency/reconciliation policy.

**28.** What is the risk of catching `SQLFeatureNotSupportedException` and ignoring it? — Safety policies may go unenforced.

**29.** What does a dynamic proxy mock prove? — API wiring, ownership, and simulated responses; it does not prove real network faults.

**30.** Why are integration tests with a real driver/database needed? — Timeout/cancel/pool recovery depend on implementations and networks.

**31.** Why monitor executor queue/rejection metrics? — To detect premature shutdown, saturation, and lifecycle bugs.

**32.** How many seconds is `15` in `setNetworkTimeout`? — 0.015 seconds.

**33.** How many seconds is `15_000` in `setNetworkTimeout`? — 15 seconds.

**34.** What intent does a 5-second query timeout and 15-second network timeout express? — Query cancellation normally gets a chance to run before the severe network guard.

**35.** Why not unconditionally reset timeout to 0 when returning a pooled Connection? — The pool may enforce a different baseline policy.

## 23. Official Documentation — Java SE 17

- [Connection — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/Connection.html): `setNetworkTimeout`/`getNetworkTimeout`, closed connection semantics, `abort(Executor)`, outstanding requests, driver support, and timeout ordering.
- [Statement — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/Statement.html): `setQueryTimeout(int seconds)`, `SQLTimeoutException`, and `cancel()`.
- [PreparedStatement — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/PreparedStatement.html): parameterized SQL usage and closing resources.
- [DataSource — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/javax/sql/DataSource.html): connection management, `setLoginTimeout`, and pooling.
- [Executor — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/Executor.html): `execute(Runnable)` contract.
- [ExecutorService — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ExecutorService.html): `shutdown()`, `shutdownNow()`, `awaitTermination()`, and owner management.
- [SQLException — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/SQLException.html): JDBC errors and SQLState/vendor code.
- [SQLFeatureNotSupportedException — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/SQLFeatureNotSupportedException.html): API unsupported by the driver.
- [SQLTimeoutException — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/SQLTimeoutException.html): JDBC timeout.
- [Duration — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/Duration.html): representing durations and unit conversion.

**Remember:** `Connection.setNetworkTimeout(executor, milliseconds)` is a **millisecond** guard protecting JDBC when the database fails to reply; this timeout can **close the Connection**, unlike `Statement.setQueryTimeout(seconds)`. The passed Executor is an **owned resource** that a request/borrower must never shut down; it needs a long enough lifetime for the driver to complete its work. Connection/ResultSet/Statement must still be closed per their own ownership; with pools, account for state reset and recovery policies. `abort(Executor)` may return before cleanup finishes. Check driver support for the API, distinguish timeout types, never reuse closed connections, and never retry database writes when the outcome is unknown. Unit tests with mocks only test wiring; test real network faults with an actual driver/database before claiming production protection.
