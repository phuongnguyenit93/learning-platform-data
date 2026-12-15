# JDBC Connection.abort(Executor) — Terminating a Connection When Resources Must Be Reclaimed

**Topic:** Java 7 — JDBC  
**Lesson:** Terminating a connection with `abort` when reclamation is needed  
**Scope:** Java 17+ and JDBC 4.1 or later. `java.sql.Connection.abort(Executor)` was introduced in Java 7 and **remains supported in modern Java**. Content focuses on recovering from broken JDBC connections without using obsolete methods. Test code runs on JDK 17+ and simulates JDBC behavior using `java.lang.reflect.Proxy`; programs interacting with real databases require a JDBC driver, connection configuration, and separate integration tests.

## 1. Scenario: Connection Is No Longer Reliable or Normal Release Is Stuck

When communicating with a database, an application normally performs:

```text
Acquire Connection → Prepare/Execute SQL → Commit/Rollback → Close/Return to Pool
```

In the normal flow, `Connection.close()` or `try-with-resources` is how **connections are released**; with a connection pool, calling `close()` on the proxy typically **returns the connection to the pool** rather than closing the physical socket.

However, abnormal situations occur:

- A network partition causes a JDBC call to hang for a long time in socket read/write operations.
- The driver detects lost connectivity, making the connection state **unreliable**.
- A running database task cannot finish and a coordinator needs to orchestrate **session reclamation**.
- The system is shutting down and the pool wants to discard unrecoverable physical connections.
- `Statement.cancel()` is unavailable or fails to free a connection broken at the network layer.
- A connection cannot be returned to the pool because session/transaction state cannot be safely cleaned up.

Java JDBC provides `Connection.abort(Executor)` for these cases. It is a **connection termination mechanism**, not a default optimization for every request and **not** an independent "transaction abort" with rollback/commit semantics.

### 1.1. Core Idea

```text
                           Normal
                             |
     Work done → commit/rollback per contract → close()
                             |
                        Pool/release

                          Abnormal
                             |
          Connection untrusted / stuck I/O / retire
                             |
          Connection.abort(managedAbortExecutor)
                             |
         Connection marked closed per contract
                             |
   Resource release tasks may still run on Executor
                             |
          Do not use/do not return that connection
                             |
   Create/borrow another connection per recovery policy
```

The easiest point to confuse: **`abort` is not the same as `close`**, not the same as `Statement.cancel`, and does not mean "the transaction rolled back successfully". Both the API contract and how the driver/pool executes it must be understood.

### 1.2. When Should You Learn This Method?

When building applications using JDBC directly or investigating pool exhaustion, stuck queries, connection leaks, database failover, or service shutdown. It is a useful recovery capability, but **does not replace query timeouts, socket/network timeouts, pool timeouts, transaction boundaries, or monitoring**.

## 2. Official Contract of Connection.abort(Executor)

Signature in `java.sql.Connection`:

```java
void abort(Executor executor) throws SQLException;
```

This is an API signature, not a complete Java file.

Per JavaDoc, when terminating an **open connection** with `abort`:

1. The connection is **marked closed**.
2. The physical connection to the database is closed during termination.
3. Resources associated with the connection are released.
4. Threads currently accessing the connection either **proceed to completion** or receive `SQLException`.

**Important:** releasing resources can take considerable time. When `abort` **returns**, the connection is already **marked closed**, yet the executor may **still be executing cleanup tasks**. Therefore:

- Do not assume the socket has vanished completely merely because the method returned.
- Do not reuse the `Connection` after `abort`.
- Do not shut down or cancel the executor in a way that prevents newly submitted cleanup tasks from running.
- Do not assume running SQL statements succeeded at the business level.
- Do not use `abort` as a protocol to confirm rollback/commit.

### 2.1. Where Does the Executor Come In?

The `executor` argument is a `java.util.concurrent.Executor`. The driver may use it to run resource termination/closing work. Some drivers have synchronous cleanup steps, while others submit tasks; **not every driver behaves identically**.

```java
connection.abort(abortExecutor);
```

This is a snippet where `abortExecutor` must be provided by a component with valid lifecycle ownership. It does not have to be an `ExecutorService`; the signature takes the `Executor` interface.

**Do not pass `null`:** on an open connection, the API contract specifies `SQLException` when `executor` is null. Do not try `connection.abort(null)` to let the driver "pick its own executor".

### 2.2. Abort When the Connection Is Already Closed

JavaDoc states that **calling `abort` on an already-closed connection is a no-op**. Thus it is not a way to "reopen" a connection or an instruction forcing endless repeated cleanup. Still, do not rely on no-op idempotence to let multiple controllers freely abort a pooled connection; **ownership** and races with queries/return-to-pool must still be controlled.

### 2.3. Exceptions

`abort` declares `SQLException`, which can occur due to DB access errors or an invalid executor, and drivers may have implementation-specific errors per contract. An executor rejecting tasks can throw a runtime exception such as `RejectedExecutionException` in practice; exact exception behavior depends on the driver and executor.

**Do not write:**

```java
try {
    connection.abort(null);
} catch (Exception ignored) {
    // Assume closed cleanly.
}
```

This is an **anti-pattern**, not recommended usage. Catching and ignoring all errors loses resource state visibility, hinders investigating pool exhaustion, and can mask the original business error.

## 3. Comparing close, abort, cancel, Timeouts, and Validation

| Tool | Target | Goal | Appropriate Situation |
| --- | --- | --- | --- |
| `Connection.close()` | Entire connection handle | Release during normal lifecycle | After finishing/rolling back a request |
| `Connection.abort(Executor)` | Entire connection | Terminate connection when retirement/reclamation is needed | Broken connection, emergency recovery, administrative shutdown |
| `Statement.cancel()` | One statement | Request cancellation of an executing SQL statement if driver/DBMS supports | Slow query where connection may remain usable |
| `Statement.setQueryTimeout(seconds)` | Statement | Limit statement execution time | Guarding against ordinary hanging queries |
| `Connection.setNetworkTimeout(executor, millis)` | Connection | Limit wait time for a DB reply per request; can close connection on timeout | Network partition/stuck socket read |
| `Connection.isValid(timeoutSeconds)` | Connection | Check if connection is still valid | Health check/validation per policy |
| `DataSource.getConnection()` | Pool / DataSource | Lease a connection for use | Starting a unit of work |
| Pool-specific eviction API | Physical connection in pool | Remove an unsafe connection from reuse | Using a pool like HikariCP, per pool contract |
| JDBC driver connect/socket timeout | Connection setup/network | Protect connect/read phases at driver level | Driver-dependent; requires vendor config |

### 3.1. close Is the Normal Path, abort Is a Recovery Mechanism

Example:

```java
try (Connection connection = dataSource.getConnection()) {
    // Perform normal business work.
    // Transaction commit/rollback per application contract.
}
```

This is a snippet requiring `DataSource dataSource` and business code. If using a pool, `close()` on the logical connection normally returns the handle to the pool. Do not replace every `close` call with `abort`, as that destroys physical connection reuse and causes connection churn.

### 3.2. cancel Only Targets a Statement

`statement.cancel()` can be called from another thread to request canceling a statement when supported by the driver and DBMS. If cancel works and the connection state remains safe, you can **continue using the connection** per policy (after cleaning up transaction/session state if needed).

`Connection.abort` is **stronger**: its goal is terminating the entire connection, potentially affecting all statements attached to it. Do not use `abort` merely to "skip a slow query" if `setQueryTimeout`/`cancel` suffices and the connection stays valid.

### 3.3. setQueryTimeout and setNetworkTimeout Are Not the Same

`Statement.setQueryTimeout(int seconds)` governs SQL statement execution limits; upon exceeding the limit, the driver attempts per contract to cancel the statement and report a timeout. `Connection.setNetworkTimeout(Executor, int milliseconds)` protects cases where a JDBC call waits on a database reply under network faults, and the connection may be marked closed when network timeout fires.

**Do not confuse units:** query timeout is in **seconds**; network timeout is in **milliseconds**. `0` generally indicates no timeout set under the respective contract, so do not pass zero thinking "timeout immediately".

Support and precision depend on the driver/DBMS. `setNetworkTimeout` may throw `SQLFeatureNotSupportedException` if unsupported by the driver. Read driver docs and integration-test network failure cases.

### 3.4. DriverManager Login Timeout Is Not a Query Timeout

`DriverManager.setLoginTimeout` or a driver/pool `loginTimeout` setting only applies to the **connection establishment phase**, not an already-running SQL query. Do not rely on login timeout expecting it to kill a connection stuck inside `executeQuery()`.

## 4. Decision Flow for Whether to Abort

A maintainable evaluation flow:

```text
Query or transaction has an issue
       |
       v
Is it a statement error still recoverable?
       |
       +---- Yes ---> cancel/query timeout/rollback or close per policy
       |
       +---- No / connection no longer trustworthy
                         |
                         v
             Does a pool manage physical connections?
                         |
              +----------+----------+
              |                     |
              v                     v
          Pool present          Direct JDBC
              |                     |
              v                     v
      Pool-supported eviction   Connection.abort(executor)
      /mark broken              when reclamation is needed
              |                     |
              +----------+----------+
                         |
                         v
              Stop all activity on handle
                         |
                         v
              Check transaction outcome
              and retry/idempotency plan
```

**No single signal suffices for all drivers.** An `SQLException` does not necessarily mean the connection is broken. For instance, SQL syntax errors, constraint violations, or SQL deadlocks may call for rollback/retry depending on kind without **requiring physical connection abort**. Conversely, network errors, driver "connection is broken" errors, server shutdown, or stuck I/O may require retiring the session.

### 4.1. SQLState and Classification

SQLState class `08xxx` generally relates to **connection exceptions** and is a signal to consider retiring the connection, though:

- Not all drivers populate SQLState identically.
- SQL exceptions have `getNextException()` and cause chains that provide essential context.
- Pools may have their own classifiers for evaluating broken connections.
- A timeout while a query is processing can leave the **transaction outcome unknown**.
- Do not blindly abort connections based solely on `message.contains("timeout")`.

**Use error mappings documented by the driver and pool**, metrics by SQLState/cause, and clear rules distinguishing normal close/rollback from fatal abort.

### 4.2. Escalation Timing

Consider `abort` when:

1. Query timeout/cancel mechanisms cannot guarantee reasonable progress.
2. The connection is no longer reliable enough to continue SQL or be reused in the pool.
3. The coordinator owns lifecycle authority over that connection.
4. An executor is available to support cleanup.
5. The service has clear retry, unknown-transaction-outcome, logging, and monitoring policies.
6. The system has verified driver/pool behavior under corresponding fault scenarios.

If the connection is still healthy, **use normal close/rollback**. Aborting a connection incurs the cost of rebuilding sockets, authentication, and session state.

## 5. Application Code: Connection Abort with a Managed Executor

For direct JDBC, a controller may hold an `Executor` for termination/cleanup. Example **snippet in a service that already has a DataSource or Connection factory**:

```java
ExecutorService abortExecutor = Executors.newFixedThreadPool(2);
// abortExecutor belongs to application/pool lifecycle, not created/destroyed per query.

void retireBrokenConnection(Connection connection, SQLException rootFailure)
        throws SQLException {
    try {
        connection.abort(abortExecutor);
    } catch (SQLException cleanupFailure) {
        rootFailure.addSuppressed(cleanupFailure);
    }
    throw rootFailure;
}
```

This is a **design snippet**, not a self-compiling file. It illustrates a sufficiently long-lived executor and preserving the original failure cause. Do not use this snippet as a mandatory rule when connections are managed via pool proxies; with pools, follow the specific eviction contract.

### 5.1. Do Not Create and Shut Down an Executor in the Same Call

Anti-pattern:

```java
ExecutorService executor = Executors.newSingleThreadExecutor();
connection.abort(executor);
executor.shutdownNow(); // Can disrupt submitted resource cleanup.
```

This snippet illustrates an operational bug. Per JavaDoc, cleanup tasks may still be running **after `abort` returns**. `shutdownNow` attempts to interrupt running tasks and drops pending ones, making it unsuitable when the driver needs to release resources.

**Better:** the executor is owned by the service/pool and remains alive throughout recovery. During service shutdown, do not terminate the cleanup executor prematurely; coordinate stopping admissions, retiring resources, `shutdown()`, and `awaitTermination` with deadlines.

### 5.2. Do Not Use a Direct Executor in All Situations

`Executor direct = Runnable::run` executes tasks immediately on the **caller thread**. It is useful in **simulations/tests** to verify that code calls `executor.execute`, but in production if the goal is isolating potentially blocking cleanup, a direct executor can tie up the coordinator thread.

Use an executor with independent threads and suitable capacity when the driver may perform time-consuming work. The exact duration of `Connection.abort`/cleanup is not automatically "capped by a deadline" simply because you passed an executor.

### 5.3. Bounding Capacity and Rejection

If too many connections break simultaneously, an executor with an unbounded queue can accumulate cleanup tasks, while an undersized executor can backlog. If already `shutdown()`, `execute` may throw `RejectedExecutionException`. You need a strategy:

- A dedicated, managed executor for resource termination.
- Capacity/bounded queue sized appropriately for physical connection counts.
- Handling plan for rejected tasks, logs/metrics, and driver-specific fallback.
- Never hold application locks while calling abort if cleanup might need those locks.
- Never allow external users to arbitrarily trigger connection abort commands.
- Test catastrophic scenarios where many connections time out together.

**Do not assume drivers always submit exactly one task or always submit asynchronously.** `Executor` is a contracted argument; driver implementation details must be measured/verified.

## 6. Program 1: Simulating the Abort Contract and No-Op When Closed

**Testing note:** because Java SE does not bundle a universal runnable database/JDBC driver in JDK 17, the standalone demos below use dynamic proxies simulating `Connection`/`Statement`. They test **how application code invokes JDBC APIs, manages executors, handles errors, and tracks lifecycles**; they **do not prove** any real driver releases network sockets exactly as simulated.

Create `AbortContractDemo.java`:

```java
import java.lang.reflect.Proxy;
import java.sql.*;
import java.util.concurrent.Executor;
import java.util.concurrent.atomic.*;
public class AbortContractDemo {
  public static void main(String[] args) throws Exception {
    AtomicBoolean closed = new AtomicBoolean();
    AtomicInteger cleanupCalls = new AtomicInteger();
    Connection connection = (Connection) Proxy.newProxyInstance(
        Connection.class.getClassLoader(), new Class<?>[]{Connection.class},
        (proxy, method, values) -> {
          switch (method.getName()) {
            case "abort":
              Executor executor = (Executor) values[0];
              if (executor == null) throw new SQLException("missing executor");
              if (closed.compareAndSet(false, true))
                executor.execute(cleanupCalls::incrementAndGet);
              return null;
            case "close": closed.set(true); return null;
            case "isClosed": return closed.get();
            case "isValid": return !closed.get();
            default: throw new SQLFeatureNotSupportedException(method.getName());
          }
        });
    connection.abort(Runnable::run);
    connection.abort(Runnable::run);
    System.out.println("closed=" + connection.isClosed());
    System.out.println("cleanup-calls=" + cleanupCalls.get());
    System.out.println("second-abort-noop=" + (cleanupCalls.get() == 1));
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all AbortContractDemo.java
java AbortContractDemo
```

**Verified stdout:**

```text
closed=true
cleanup-calls=1
second-abort-noop=true
```

### 6.1. Explanation

- The Proxy only supports methods needed for testing; real `Connection`s have many more methods managed by the JDBC driver.
- `AtomicBoolean closed` simulates connection state.
- `abort(Runnable::run)` invokes the cleanup task directly, so the example deterministically prints a cleanup count of 1.
- The second `abort` call when closed simulates the no-op.
- `isClosed` reports true after abort.

**Do not infer that a real driver necessarily runs cleanup exactly once** or executes it on the caller thread. That is a choice of the simulation, not a strict task-count requirement from JDBC.

## 7. Program 2: abort Returns While Cleanup Still Runs

The JavaDoc contract allows resource cleanup to **continue on the executor** after `abort` returns. We use a latch to hold back the cleanup task, demonstrating **two asynchronous milestones**.

Create `AbortAsyncCleanupDemo.java`:

```java
import java.lang.reflect.Proxy;
import java.sql.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicBoolean;
public class AbortAsyncCleanupDemo {
  public static void main(String[] args) throws Exception {
    AtomicBoolean closed = new AtomicBoolean();
    AtomicBoolean cleanupComplete = new AtomicBoolean();
    CountDownLatch started = new CountDownLatch(1);
    CountDownLatch permitCleanup = new CountDownLatch(1);
    ExecutorService executor = Executors.newSingleThreadExecutor();
    Connection connection = (Connection) Proxy.newProxyInstance(
        Connection.class.getClassLoader(), new Class<?>[]{Connection.class},
        (proxy, method, values) -> {
          switch (method.getName()) {
            case "abort":
              closed.set(true);
              ((Executor) values[0]).execute(() -> {
                started.countDown();
                try {
                  permitCleanup.await();
                  cleanupComplete.set(true);
                } catch (InterruptedException ex) {
                  Thread.currentThread().interrupt();
                }
              });
              return null;
            case "isClosed": return closed.get();
            case "close": closed.set(true); return null;
            default: throw new SQLFeatureNotSupportedException(method.getName());
          }
        });
    try {
      connection.abort(executor);
      if (!started.await(5, TimeUnit.SECONDS)) throw new AssertionError("cleanup not started");
      System.out.println("closed-after-return=" + connection.isClosed());
      System.out.println("cleanup-pending=" + !cleanupComplete.get());
      permitCleanup.countDown();
      executor.shutdown();
      if (!executor.awaitTermination(5, TimeUnit.SECONDS)) throw new AssertionError("cleanup hung");
      System.out.println("cleanup-finished=" + cleanupComplete.get());
    } finally {
      permitCleanup.countDown();
      executor.shutdownNow();
    }
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all AbortAsyncCleanupDemo.java
java AbortAsyncCleanupDemo
```

**Verified stdout:**

```text
closed-after-return=true
cleanup-pending=true
cleanup-finished=true
```

**Meaning:**

1. `abort` marks closed and submits a task to the executor.
2. The task signals started and waits on a test-held latch.
3. `abort` has returned while `cleanupComplete` is still false.
4. Main lets cleanup proceed, calls `shutdown()` (not `shutdownNow`), then `awaitTermination`.
5. Cleanup finishes and the executor terminates.

**This is a simulation**, not a real driver latency measurement. A driver may handle part synchronously, use multiple tasks, or face network errors making cleanup slow; applications must avoid mistaking abort's return for resource cleanup being fully settled.

## 8. Program 3: Null Executor and Repeated abort Calls on Closed Connection

Create `AbortArgumentDemo.java`:

```java
import java.lang.reflect.Proxy;
import java.sql.*;
import java.util.concurrent.Executor;
import java.util.concurrent.atomic.*;
public class AbortArgumentDemo {
  public static void main(String[] args) throws Exception {
    AtomicBoolean closed = new AtomicBoolean();
    AtomicInteger operations = new AtomicInteger();
    Connection connection = (Connection) Proxy.newProxyInstance(
        Connection.class.getClassLoader(), new Class<?>[]{Connection.class},
        (proxy, method, values) -> {
          switch (method.getName()) {
            case "abort":
              if (values[0] == null) throw new SQLException("executor is null");
              if (closed.compareAndSet(false, true)) {
                operations.incrementAndGet();
                ((Executor) values[0]).execute(() -> {});
              }
              return null;
            case "isClosed": return closed.get();
            case "close": closed.set(true); return null;
            default: throw new SQLFeatureNotSupportedException(method.getName());
          }
        });
    boolean rejected = false;
    try { connection.abort(null); } catch (SQLException ex) { rejected = true; }
    boolean openAfterInvalid = !connection.isClosed();
    connection.abort(Runnable::run);
    connection.abort(Runnable::run);
    System.out.println("null-rejected=" + rejected);
    System.out.println("open-after-reject=" + openAfterInvalid);
    System.out.println("abort-once=" + (operations.get() == 1));
    System.out.println("closed=" + connection.isClosed());
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all AbortArgumentDemo.java
java AbortArgumentDemo
```

**Verified stdout:**

```text
null-rejected=true
open-after-reject=true
abort-once=true
closed=true
```

### 8.1. Note on Edge Cases

The demo tests `null` **while the connection is open** and calls `abort` again with a valid executor after closing. Do not use it to deduce the null-vs-closed check order of all JDBC drivers when passing null to an already-closed connection; the safe policy is **always pass a valid Executor**.

Do not write retry loops calling abort repeatedly to "make sure the socket really closes" — the API contract does not turn a second call into a completion barrier for the first cleanup.

## 9. Program 4: Coordinator Interrupting a Stuck Query (Simulated)

A difficult situation is when one thread is executing `Statement.execute(...)` and another acting as controller must reclaim the connection. Per the spec, `abort` is an option an administrator thread can use when a connection is still accessed externally and other I/O calls are stuck.

**Important:** never attempt this test on a real database without timeouts/watchdogs and an isolated environment; certain network faults can cause execution to hang indefinitely.

Create `AbortWatchdogDemo.java`:

```java
import java.lang.reflect.Proxy;
import java.sql.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicBoolean;
public class AbortWatchdogDemo {
  public static void main(String[] args) throws Exception {
    AtomicBoolean closed = new AtomicBoolean();
    CountDownLatch enteredQuery = new CountDownLatch(1);
    CountDownLatch released = new CountDownLatch(1);
    Statement statement = (Statement) Proxy.newProxyInstance(
        Statement.class.getClassLoader(), new Class<?>[]{Statement.class},
        (proxy, method, values) -> {
          switch (method.getName()) {
            case "execute":
              enteredQuery.countDown();
              if (!released.await(5, TimeUnit.SECONDS))
                throw new SQLException("simulated stalled query");
              if (closed.get()) throw new SQLNonTransientConnectionException("aborted", "08006");
              return true;
            case "close": return null;
            default: throw new SQLFeatureNotSupportedException(method.getName());
          }
        });
    Connection connection = (Connection) Proxy.newProxyInstance(
        Connection.class.getClassLoader(), new Class<?>[]{Connection.class},
        (proxy, method, values) -> {
          switch (method.getName()) {
            case "createStatement": return statement;
            case "abort":
              closed.set(true);
              ((Executor) values[0]).execute(released::countDown);
              return null;
            case "isClosed": return closed.get();
            case "close": closed.set(true); return null;
            default: throw new SQLFeatureNotSupportedException(method.getName());
          }
        });
    ExecutorService queryWorker = Executors.newSingleThreadExecutor();
    ExecutorService cleanupExecutor = Executors.newSingleThreadExecutor();
    try {
      Future<Boolean> result = queryWorker.submit(() -> {
        try (Statement stmt = connection.createStatement()) {
          return stmt.execute("SELECT 1");
        }
      });
      boolean started = enteredQuery.await(5, TimeUnit.SECONDS);
      if (!started) throw new AssertionError("query not started");
      connection.abort(cleanupExecutor);
      boolean gotSqlError = false;
      try { result.get(5, TimeUnit.SECONDS); }
      catch (ExecutionException ex) { gotSqlError = ex.getCause() instanceof SQLException; }
      System.out.println("query-started=" + started);
      System.out.println("worker-sql-error=" + gotSqlError);
      System.out.println("connection-closed=" + connection.isClosed());
    } finally {
      released.countDown();
      cleanupExecutor.shutdownNow();
      queryWorker.shutdownNow();
      cleanupExecutor.awaitTermination(5, TimeUnit.SECONDS);
      queryWorker.awaitTermination(5, TimeUnit.SECONDS);
    }
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all AbortWatchdogDemo.java
java AbortWatchdogDemo
```

**Verified stdout:**

```text
query-started=true
worker-sql-error=true
connection-closed=true
```

### 9.1. How to Read the Demo Correctly

- The query thread simulates an SQL call waiting on `CountDownLatch`.
- Main is the **coordinator**, waiting for the signal that the query entered `execute`, then calling `Connection.abort` from another thread.
- The executor runs a task releasing the latch, allowing the query thread to proceed.
- The query thread sees closed and reports `SQLNonTransientConnectionException`; main receives it via `Future.get`.
- Thread resources have deadlines and cleanup in `finally`.

**This only demonstrates building a test harness** with JDBC interfaces without a DB. It does not prove a real driver can unblock stuck socket I/O under every type of network failure. Real conclusions require driver-specific integration tests with fault injection (see testing section).

### 9.2. Do Not Share One Connection Across Concurrent Business Requests

A JDBC connection should not be used concurrently by multiple independent requests without clear lifecycle/ownership. In the demo, the coordinator thread has authority to abort the worker's connection because they belong to **the same test job**, not one request arbitrarily aborting someone else's connection.

When a connection comes from a pool, calls on the proxy vs physical session can have different semantics; use pool-provided APIs to retire physical connections when available.

## 10. Preserving the Original Failure Cause When abort Also Fails

On a failure path, there may be:

1. **Primary failure:** query/commit failed due to lost connection.
2. **Cleanup failure:** `connection.abort(executor)` also throws `SQLException`.

If code replaces the primary error with the cleanup error, debugging becomes much harder. `Throwable.addSuppressed` lets you keep both:

```java
SQLException primary = originalFailure;
try {
    connection.abort(abortExecutor);
} catch (SQLException cleanupFailure) {
    primary.addSuppressed(cleanupFailure);
}
throw primary;
```

This is a **snippet**; `originalFailure`/`connection`/`abortExecutor` must be supplied in scope. It does not mean ignoring cleanup failures; we **attach them to the primary error**.

### 10.1. Runnable Program: Preserved Root Cause

Create `AbortErrorPreservationDemo.java`:

```java
import java.lang.reflect.Proxy;
import java.sql.*;
import java.util.concurrent.Executor;
public class AbortErrorPreservationDemo {
  static SQLException preserveRoot(SQLException primary, Connection connection, Executor executor) {
    try {
      connection.abort(executor);
    } catch (SQLException cleanupError) {
      primary.addSuppressed(cleanupError);
    }
    return primary;
  }
  public static void main(String[] args) throws Exception {
    Connection connection = (Connection) Proxy.newProxyInstance(
        Connection.class.getClassLoader(), new Class<?>[]{Connection.class},
        (proxy, method, values) -> {
          if (method.getName().equals("abort"))
            throw new SQLException("cleanup problem", "HY000");
          if (method.getName().equals("isClosed")) return false;
          throw new SQLFeatureNotSupportedException(method.getName());
        });
    SQLException original = new SQLNonTransientConnectionException("connection lost", "08006");
    SQLException recorded = preserveRoot(original, connection, Runnable::run);
    System.out.println("root-message=" + recorded.getMessage());
    System.out.println("root-sqlstate=" + recorded.getSQLState());
    System.out.println("suppressed-errors=" + recorded.getSuppressed().length);
    System.out.println("abort-error-kept=" + recorded.getSuppressed()[0].getMessage().equals("cleanup problem"));
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all AbortErrorPreservationDemo.java
java AbortErrorPreservationDemo
```

**Verified stdout:**

```text
root-message=connection lost
root-sqlstate=08006
suppressed-errors=1
abort-error-kept=true
```

### 10.2. Errors Other Than SQLException

An executor may reject tasks, or an application may encounter interruption/cancellation. Do not catch broad `Throwable` and treat every error as a transient SQL failure. If recovery policy needs to catch `RejectedExecutionException` to handle a closed executor source, handle it specifically and preserve the appropriate root cause.

If the driver/pool attaches `SQLException.getNextException()`, logs/correlation should preserve the chain without leaking credentials, sensitive SQL parameters, or user data into logs.

## 11. Do Not Turn Every SQL Exception into an Abort

A constraint violation such as a unique-key error prevents a statement from finishing, yet the physical connection **is not necessarily broken**. A driver network-level error that closes the connection may demand retirement instead of returning to the pool.

Applications need an **error classifier** based on driver/pool documentation and business boundaries. The policy example below takes a pre-computed `unrecoverable` boolean; **it does not blindly guess** every `SQLException` is fatal.

### 11.1. Runnable Program: Normal Close vs Abort When Untrusted

Create `AbortReleasePolicyDemo.java`:

```java
import java.lang.reflect.Proxy;
import java.sql.*;
import java.util.concurrent.Executor;
import java.util.concurrent.atomic.AtomicInteger;
public class AbortReleasePolicyDemo {
  static Connection fake(AtomicInteger closes, AtomicInteger aborts) {
    return (Connection) Proxy.newProxyInstance(Connection.class.getClassLoader(),
        new Class<?>[]{Connection.class}, (proxy, method, values) -> {
          switch (method.getName()) {
            case "close": closes.incrementAndGet(); return null;
            case "abort": aborts.incrementAndGet(); ((Executor) values[0]).execute(() -> {}); return null;
            case "isClosed": return closes.get() + aborts.get() > 0;
            default: throw new SQLFeatureNotSupportedException(method.getName());
          }
        });
  }
  static void release(Connection connection, boolean unrecoverable, Executor executor)
      throws SQLException {
    if (unrecoverable) connection.abort(executor);
    else connection.close();
  }
  public static void main(String[] args) throws Exception {
    AtomicInteger normalCloses = new AtomicInteger(), normalAborts = new AtomicInteger();
    AtomicInteger brokenCloses = new AtomicInteger(), brokenAborts = new AtomicInteger();
    release(fake(normalCloses, normalAborts), false, Runnable::run);
    release(fake(brokenCloses, brokenAborts), true, Runnable::run);
    System.out.println("normal-close=" + normalCloses.get());
    System.out.println("normal-abort=" + normalAborts.get());
    System.out.println("broken-abort=" + brokenAborts.get());
    System.out.println("broken-close=" + brokenCloses.get());
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all AbortReleasePolicyDemo.java
java AbortReleasePolicyDemo
```

**Verified stdout:**

```text
normal-close=1
normal-abort=0
broken-abort=1
broken-close=0
```

The goal is solely distinguishing the **policy branch**. The simulation has no DB and cannot prove whether `close` returns a proxy to a pool or `abort` closes a driver's socket.

### 11.2. Limitations of the unrecoverable Boolean

Production needs a dedicated place responsible for classifying connection state. For example:

- SQLState class 08 or "broken connection" information from the pool.
- Driver documentation regarding connection errors, transactions, and reconnects.
- Fault-injection testing with socket close/network partition.
- Pools with their own connection validation/eviction policies.
- System shutdown or failover state.

Do not let external business clients pass `unrecoverable=true` to arbitrarily destroy physical connections. That should be a decision at the infrastructure layer with ownership.

## 12. Coordinating Query Timeout, Network Timeout, Cancel, and Abort

Preventing problems early is usually better than having to abort once stuck. Timeout layers can be combined:

```text
Request deadline at application layer
  |
  +-- connection acquisition timeout in pool
  |
  +-- Statement.setQueryTimeout(seconds)
  |
  +-- Connection.setNetworkTimeout(executor, milliseconds)
  |
  +-- driver connect/socket timeout (vendor-specific)
  |
  +-- watchdog / escalation to Connection.abort or pool eviction
```

### 12.1. Query Timeout

`Statement.setQueryTimeout(3)` sets a **3-second** limit for execution per contract; it is not necessarily a limit on the entire business request including queueing, connection acquisition, row fetching, and downstream processing.

When a query timeout occurs, the driver attempts to cancel and reports `SQLTimeoutException` per documented behavior. If a network failure prevents cancel from executing, the connection may need stronger measures. Consult driver docs.

### 12.2. Network Timeout

`Connection.setNetworkTimeout(executor, 10_000)` sets **10,000 ms**, i.e., 10 seconds, to wait for a reply to a request. Per JavaDoc, if the network timeout expires while waiting for a response, the driver **marks the connection closed** and associated resources become unusable.

**Do not treat this as a timer that "kills every JDBC method after exactly 10 seconds" across all drivers**, and remember it may be unsupported. Test with the real driver version and database.

### 12.3. Cancel

`Statement.cancel()` is a request to cancel a statement. It can be called from another thread, though if unsupported by the driver/DBMS it may throw `SQLFeatureNotSupportedException`. Do not treat a returned cancel call as guaranteed proof that the DB transaction rolled back; inspect the result and transaction state.

### 12.4. Runnable Program: Distinguishing Four Operations

Create `AbortTimeoutToolsDemo.java`:

```java
import java.lang.reflect.Proxy;
import java.sql.*;
import java.util.concurrent.Executor;
import java.util.concurrent.atomic.AtomicInteger;
public class AbortTimeoutToolsDemo {
  public static void main(String[] args) throws Exception {
    AtomicInteger querySeconds = new AtomicInteger();
    AtomicInteger networkMillis = new AtomicInteger();
    AtomicInteger canceled = new AtomicInteger();
    AtomicInteger aborted = new AtomicInteger();
    Statement statement = (Statement) Proxy.newProxyInstance(
        Statement.class.getClassLoader(), new Class<?>[]{Statement.class},
        (proxy, method, values) -> {
          switch (method.getName()) {
            case "setQueryTimeout": querySeconds.set((Integer) values[0]); return null;
            case "cancel": canceled.incrementAndGet(); return null;
            case "close": return null;
            default: throw new SQLFeatureNotSupportedException(method.getName());
          }
        });
    Connection connection = (Connection) Proxy.newProxyInstance(
        Connection.class.getClassLoader(), new Class<?>[]{Connection.class},
        (proxy, method, values) -> {
          switch (method.getName()) {
            case "setNetworkTimeout": networkMillis.set((Integer) values[1]); return null;
            case "createStatement": return statement;
            case "abort": aborted.incrementAndGet(); ((Executor) values[0]).execute(() -> {}); return null;
            case "close": return null;
            default: throw new SQLFeatureNotSupportedException(method.getName());
          }
        });
    connection.setNetworkTimeout(Runnable::run, 10_000);
    try (Statement stmt = connection.createStatement()) {
      stmt.setQueryTimeout(3);
      stmt.cancel();
    }
    connection.abort(Runnable::run);
    System.out.println("query-timeout-seconds=" + querySeconds.get());
    System.out.println("network-timeout-ms=" + networkMillis.get());
    System.out.println("statement-cancel=" + canceled.get());
    System.out.println("connection-abort=" + aborted.get());
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all AbortTimeoutToolsDemo.java
java AbortTimeoutToolsDemo
```

**Verified stdout:**

```text
query-timeout-seconds=3
network-timeout-ms=10000
statement-cancel=1
connection-abort=1
```

**How to read correctly:** the proxy records arguments/method calls; it **does not execute SQL**, does not create a real network timeout, and does not prove a statement was canceled on a DBMS. It verifies that the service passes the right **seconds/milliseconds units** and invokes the appropriate methods.

### 12.5. Order of Applying Deadlines

A design usually has an **overall request deadline** greater than or equal to internal sub-components, though timeouts are not always chosen mechanically in strictly increasing order. Consult SLA targets, retries, transaction timeouts, driver socket timeouts, and network behavior to set suitable limits.

If `setNetworkTimeout` is smaller than query timeout, the connection may be closed before the query timeout executes — an important finding when investigating "why a statement timeout caused the whole connection to drop".

## 13. Connection Pools and Physical Connections: What Gets Terminated?

With a popular pool like HikariCP:

- `DataSource.getConnection()` usually returns a **proxy** representing a borrowed connection.
- `close()` on the proxy normally returns the connection to the pool after cleanup.
- An **unhealthy** connection needs to be **retired/evicted**, rather than letting the pool hand it to the next request.
- Pools may expose dedicated APIs or auto-detect broken connections via SQLException/SQLState.
- Do not manually unwrap the physical connection and call `abort` if doing so bypasses the pool's lifecycle.
- Do not assume `Connection.abort` on a proxy always has identical semantics to calling it on the physical connection; check the pool/driver version.

A specific current HikariCP API is `HikariDataSource.evictConnection(Connection)` to ask the pool to evict a connection. **This is a HikariCP library API, not part of `java.sql.Connection` or Java SE**. Actual usage requires the HikariCP dependency and adherence to pool lifecycle/ownership.

### 13.1. Architectural Example: Using a Dedicated Port to Avoid Hard-Coding Pool APIs

```java
interface PoolEvictor {
    void evict(Connection connection) throws SQLException;
}

// With a real pool, the adapter calls the vendor-supported eviction API.
// With direct JDBC, infrastructure may choose connection.abort(executor)
// per policy without using a pooling proxy.
```

This is an **architectural snippet**, lacking imports and implementations so **not a standalone program**. It helps separate "unsafe connection" logic from how each pool actually removes physical connections.

### 13.2. Runnable Program: Simulating Choosing Eviction or Close

Create `AbortPoolEvictionDemo.java`:

```java
import java.lang.reflect.Proxy;
import java.sql.*;
import java.util.concurrent.atomic.AtomicInteger;
public class AbortPoolEvictionDemo {
  interface PoolEvictor { void evict(Connection connection) throws SQLException; }
  static Connection fake(AtomicInteger closed) {
    return (Connection) Proxy.newProxyInstance(
        Connection.class.getClassLoader(), new Class<?>[]{Connection.class},
        (proxy, method, values) -> {
          if (method.getName().equals("close")) { closed.incrementAndGet(); return null; }
          if (method.getName().equals("isClosed")) return closed.get() > 0;
          throw new SQLFeatureNotSupportedException(method.getName());
        });
  }
  public static void main(String[] args) throws Exception {
    AtomicInteger poolEvictions = new AtomicInteger();
    AtomicInteger normalCloses = new AtomicInteger();
    PoolEvictor poolPolicy = connection -> poolEvictions.incrementAndGet();
    Connection broken = fake(normalCloses);
    poolPolicy.evict(broken);
    Connection healthy = fake(normalCloses);
    healthy.close();
    System.out.println("pool-evictions=" + poolEvictions.get());
    System.out.println("normal-closes=" + normalCloses.get());
    System.out.println("eviction-contract-is-external=true");
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all AbortPoolEvictionDemo.java
java AbortPoolEvictionDemo
```

**Verified stdout:**

```text
pool-evictions=1
normal-closes=1
eviction-contract-is-external=true
```

**Note:** the demo only verifies the adapter callback is called on the decision branch; it **does not fully simulate physical session removal**. For production, read your pool's documentation and inspect connection count/retired count metrics to confirm broken sessions are no longer reused.

### 13.3. Do Not Call Abort Again on a Proxy Already Returned to the Pool

A dangerous situation is keeping a reference to a logical connection, returning it to the pool, and then having a delayed watchdog call `abort` on the stale reference. Because connection ownership has ended, you have no right to treat it as still representing the original job's dedicated physical session.

**Solution:** attach watchdogs/cancellations to a **lease/ownership token** of the request/connection; on close/pool return, invalidate the token. Only retire while still holding ownership, or delegate retirement to the pool itself so it performs atomic lifecycle handling.

## 14. Preventing Multiple Controllers from Aborting the Same Connection

When a single request has:

- Query timeout.
- Network watchdog.
- Global service shutdown.
- Admin cancel.
- Circuit breaker.
- Connection-pool health event.

...multiple observers may concurrently decide "need to abort". Even though `abort` on a closed connection is a no-op, the system still needs a **single point of ownership** to ensure no race with returning the connection to the pool or accidentally triggering two retry workflows for the same job.

A simple mechanism for **one logical request** is CAS:

```java
if (retired.compareAndSet(false, true)) {
    connection.abort(abortExecutor);
}
```

This is a snippet; `retired` is an `AtomicBoolean` in request state, with `connection` and executor provided. CAS does not solve all pool ownership races, but it stops multiple controllers of **the same request** from trying to abort the same handle.

### 14.1. Runnable Program: Only One Coordinator Wins Abort Rights

Create `AbortSingleOwnerDemo.java`:

```java
import java.lang.reflect.Proxy;
import java.sql.*;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;
public class AbortSingleOwnerDemo {
  public static void main(String[] args) throws Exception {
    AtomicBoolean retired = new AtomicBoolean();
    AtomicInteger abortCalls = new AtomicInteger();
    Connection connection = (Connection) Proxy.newProxyInstance(
        Connection.class.getClassLoader(), new Class<?>[]{Connection.class},
        (proxy, method, values) -> {
          if (method.getName().equals("abort")) {
            abortCalls.incrementAndGet();
            ((Executor) values[0]).execute(() -> {});
            return null;
          }
          if (method.getName().equals("isClosed")) return abortCalls.get() > 0;
          throw new SQLFeatureNotSupportedException(method.getName());
        });
    ExecutorService coordinators = Executors.newFixedThreadPool(4);
    try {
      List<Callable<Boolean>> attempts = new ArrayList<>();
      for (int i = 0; i < 4; i++) {
        attempts.add(() -> {
          if (!retired.compareAndSet(false, true)) return false;
          connection.abort(Runnable::run);
          return true;
        });
      }
      List<Future<Boolean>> results = coordinators.invokeAll(attempts, 5, TimeUnit.SECONDS);
      int selected = 0;
      for (Future<Boolean> result : results) if (result.get()) selected++;
      System.out.println("selected-owners=" + selected);
      System.out.println("abort-invocations=" + abortCalls.get());
      System.out.println("is-closed=" + connection.isClosed());
    } finally {
      coordinators.shutdownNow();
      coordinators.awaitTermination(5, TimeUnit.SECONDS);
    }
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all AbortSingleOwnerDemo.java
java AbortSingleOwnerDemo
```

**Verified stdout:**

```text
selected-owners=1
abort-invocations=1
is-closed=true
```

**Within scope:** four controllers race on `compareAndSet`; only one gets to call `abort`. **Do not assume** every SQL exception scenario is solved by an `AtomicBoolean` alone — you still need a business state machine (RUNNING, CANCELLING, FAILED, COMPLETED), connection lease ownership, transaction outcomes, and metrics.

### 14.2. Race with Commit

Just as a watchdog decides to abort, a transaction may have just sent `COMMIT` and the server may or may not have applied it. CAS only controls **how many controllers call abort**, not whether commit succeeded or failed. That is an independent concern requiring a recovery policy as in Section 16.

## 15. Shut-Down Executor and RejectedExecutionException

A bug in recovery paths: the service already shut down the executor, yet code still calls `connection.abort(closedExecutor)`. The driver may try `executor.execute(task)` and get rejected.

### 15.1. Runnable Program: Simulating Rejection

Create `AbortExecutorRejectionDemo.java`:

```java
import java.lang.reflect.Proxy;
import java.sql.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;
public class AbortExecutorRejectionDemo {
  public static void main(String[] args) throws Exception {
    ExecutorService executor = Executors.newSingleThreadExecutor();
    executor.shutdown();
    AtomicInteger cleanup = new AtomicInteger();
    Connection connection = (Connection) Proxy.newProxyInstance(
        Connection.class.getClassLoader(), new Class<?>[]{Connection.class},
        (proxy, method, values) -> {
          if (method.getName().equals("abort")) {
            ((Executor) values[0]).execute(cleanup::incrementAndGet);
            return null;
          }
          throw new SQLFeatureNotSupportedException(method.getName());
        });
    boolean rejected = false;
    try { connection.abort(executor); }
    catch (RejectedExecutionException ex) { rejected = true; }
    System.out.println("executor-rejected=" + rejected);
    System.out.println("cleanup-not-scheduled=" + (cleanup.get() == 0));
    System.out.println("precondition-violation=true");
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all AbortExecutorRejectionDemo.java
java AbortExecutorRejectionDemo
```

**Verified stdout:**

```text
executor-rejected=true
cleanup-not-scheduled=true
precondition-violation=true
```

This is **not** a guarantee that every JDBC driver throws `RejectedExecutionException` specifically when the executor is shut down. The demo shows that passing an executor unable to run tasks is a **design risk**. A real driver might behave differently, report another error, or perform partial cleanup; verify with the real driver.

### 15.2. Better Lifecycle Design

- **Start:** initialize the dedicated recovery executor before accepting requests.
- **Normal service:** executor is always ready when a connection needs retirement.
- **Quiesce:** stop accepting new requests/borrows; allow current jobs to finish or fail.
- **Retire:** abort broken connections, wait for cleanup within deadline and monitor metrics.
- **End:** `shutdown()` and `awaitTermination` on the executor; only afterward close the resource owner.
- **Forced shutdown:** record incomplete cleanup and leak risks; do not claim all physical connections were handled.

Do not let callers arbitrarily shut down the shared executor while other operations still need it.

## 16. Transaction Outcome After Abort: May Be Unknown

**Most important business safety point:** `Connection.abort` is **not** a successful `rollback()` call and is not a confirmation signal that SQL effects were or were not committed.

Consider two timelines:

```text
Scenario A:
Client ── INSERT ── COMMIT ──X network lost
Server ── INSERT ── commit success ── response lost
Client receives no ACK; aborts connection
=> Data MAY have committed even though client got an error.

Scenario B:
Client ── INSERT ──X network lost before COMMIT arrives
Server did not receive or finish COMMIT
Client aborts connection
=> Transaction MAY NOT have committed.

Both look identical to the client: "did not receive success acknowledgment".
```

If a client calls abort and then **retries a non-idempotent transaction**, there is a risk of executing side effects twice. For payments/orders/resource-creation, you need:

1. A unique **idempotency key** for the logical operation.
2. A database unique constraint or deduplication in the processing layer.
3. A way to query server state to verify the operation outcome.
4. Clear transaction boundaries.
5. An error-classified retry policy rather than retrying every SQLException.
6. Controls on side effects in systems outside the DB.
7. Never logging "rolled back successfully" when only `Connection.abort()` occurred.

### 16.1. Runnable Program: Unknown Commit Acknowledgment

Create `AbortUnknownOutcomeDemo.java`:

```java
import java.util.*;
public class AbortUnknownOutcomeDemo {
  enum Outcome { ACKNOWLEDGED, UNKNOWN }
  static Outcome classify(boolean receivedCommitAck) {
    return receivedCommitAck ? Outcome.ACKNOWLEDGED : Outcome.UNKNOWN;
  }
  public static void main(String[] args) {
    String operationId = "operation-42";
    Set<String> accepted = new HashSet<>();
    accepted.add(operationId);
    boolean deduplicated = !accepted.add(operationId);
    System.out.println("lost-ack-status=" + classify(false));
    System.out.println("known-ack-status=" + classify(true));
    System.out.println("duplicate-id-detected=" + deduplicated);
    System.out.println("need-server-verification=true");
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all AbortUnknownOutcomeDemo.java
java AbortUnknownOutcomeDemo
```

**Verified stdout:**

```text
lost-ack-status=UNKNOWN
known-ack-status=ACKNOWLEDGED
duplicate-id-detected=true
need-server-verification=true
```

**Limitation:** `HashSet` simulates an idempotency store within **a single JVM**, not durable transaction guarantees or distributed exactly-once. Production needs persistent storage, constraints, atomic insert/commit, and corresponding recovery queries.

### 16.2. Do Not Call rollback on an Aborted Connection

After `abort` marks a connection closed, do not assume `rollback()` can be called successfully on the same handle. If a transaction was in flight, the DBMS/driver has its own rollback policy when a session drops, but **exact timing and final state** must be confirmed via database/driver documentation; a client-side rollback call after abort cannot serve as a guarantee.

### 16.3. What Should Be Logged?

An incident log should include:

- Operation ID/idempotency key (without secrets).
- Safe connection acquisition/lease ID for log correlation.
- SQLState, vendor error code, exception class (avoid raw PII).
- Configured deadlines and which layer timed out.
- Driver/pool/database versions.
- Last acknowledged transaction state.
- Whether `Statement.cancel`/`Connection.abort`/pool eviction was invoked.
- Cleanup wait/connection replacement outcome.
- Retry status and server verification outcome.

Never write database passwords, JDBC URLs with credentials, auth tokens, or sensitive query parameters to logs.

## 17. Real Design with DataSource and Pool

### 17.1. Direct JDBC Without a Pool

A service might obtain a `Connection` from `DriverManager` or a non-pooling `DataSource`, using `try-with-resources` for the normal path and having a **dedicated error path** to abort if the connection loses trustworthiness.

**Real-world pseudocode:**

```text
Acquire connection
Prepare/execute statement with query timeout
If success:
   Commit if manual transaction
   Close normally
If SQL error:
   Classify error + transaction outcome
   If recoverable:
       Rollback/close according to transaction policy
   Else if known unrecoverable:
       Stop other operations on connection
       Abort using managed executor
       Preserve error + suppressed cleanup failures
   Verify/deduplicate before retry
```

This is **pseudocode** and cannot be pasted directly into a Java file. If you use a connection pool, retirement should be driven through a pool adapter as described earlier, without arbitrarily bypassing the pool.

### 17.2. When the Pool Already Handles Broken Connections

Many pools detect fatal connection errors when a statement throws an exception. If the pool has already marked the connection broken and automatically removes the physical session when the logical proxy is closed, the application may not need to call `abort` directly.

**Avoid invoking two eviction mechanisms assuming it is always benign.** Instead:

1. Read pool docs.
2. Know what delegated behavior the connection proxy has.
3. Rely on error classifiers and pool metrics.
4. If manual eviction is truly needed, use the public API supported by the pool.
5. Test connection replacement after fault injection.

### 17.3. Understanding `HikariDataSource.evictConnection`

This is a **library API**, not Java SE. It allows an application to tell the pool to evict a specific connection. How the pool handles immediate/soft eviction depends on the borrowed/returned state of the connection per the version's documentation and implementation. **Do not import HikariCP into standalone Java SE examples**; they will not compile without the dependency.

### 17.4. Do Not Create a New DataSource After Every Abort

If one physical connection breaks, usually let the **pool manage replacement** per configuration. Destroying an entire DataSource/pool and recreating it after a single failure can cause a connection storm, lose pooling benefits, and overload the database, unless incident recovery policy truly requires replacing the whole pool.

## 18. Testing on a Real Database: Mandatory Verifications

The eleven Java SE programs in this article tested **API invocation and simulated applications**. None of them established a real connection to PostgreSQL/MySQL/SQL Server/Oracle. Confirming the physical effects of `abort` requires integration testing.

### 18.1. Suggested Test Matrix

| Test | Setup | Observations to Collect |
| --- | --- | --- |
| Normal release | Successful query then `close` | Pool borrowed count decreases / connection reusable |
| Abort an open connection | Borrow connection, call `abort(executor)` per driver/pool policy | `isClosed`, session retired, resources eventually reclaimed |
| Abort when already closed | `close` first then `abort` with valid executor | Driver behavior matches no-op contract |
| Null executor | On open connection call `abort(null)` | `SQLException`; does not mask root failure |
| Long-running query | Bounded delayed query in test environment | Worker and controller do not hang past deadline |
| Network partition | Fault injection at network proxy | Ability to unblock blocked reads; network timeout vs abort |
| DB restart/failover | Stop/restart test DB | Pool evicts bad sessions and creates replacements |
| Driver unsupported feature | Test `setNetworkTimeout`/`Statement.cancel` | `SQLFeatureNotSupportedException` or fallback policy |
| Pool proxy lifecycle | Borrow → mark broken/evict → borrow again | Old physical session is not reused |
| Abort executor shut down | Stop executor first in sandbox | Error/recovery metrics; test does not hang |
| Concurrent aborts | N coordinators with ownership token | One logical request retires only once |
| Transaction lost ACK | Cut connection around COMMIT of test transaction | Status may be UNKNOWN; dedup/reconcile |
| Shutdown race | Stop admission then retire active sessions | Cleanup executor stays alive long enough |
| Resource leak | Bounded loop in sandbox | Active sockets/threads/DB connections eventually drop |

**Never run network-breaking fault-injection tests on a production database**. Use isolated test containers/DBs, restricted test credentials, max durations, and cleanup watchdogs. Do not let tests hang indefinitely in CI.

### 18.2. What Evidence Should Be Collected?

- Driver/DBMS/pool versions and JDBC URL **with credentials stripped**.
- Recorded `Connection.isClosed` after abort.
- Pool borrowed/idle/total metrics.
- Server-side session count and session IDs (if DB supports).
- Time from abort request until worker unblocks.
- Time from abort return until resource cleanup/physical session removal.
- Error received by query worker and transaction state.
- Retry counts/idempotency outcomes.
- Timeout values with explicit units.
- Executor active/queued/rejected threads.

### 18.3. An Often-Overstated Conclusion

If `connection.isClosed()==true` immediately after abort, that **does not by itself prove**:
- the physical TCP socket has finished being cleaned up by the OS,
- the server rolled back or committed as guessed,
- all server-side locks have already been released,
- the pool has created a replacement connection,
- all client workers have stopped running,
- all external side effects outside the database were reverted.

`isClosed` is a JDBC handle-state signal, not a measurement system for overall health or distributed transactions.

## 19. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `abort` after every normal query | Destroys physical connections unnecessarily | `close`/try-with-resources |
| Thinking `abort` only stops one statement | Affects entire connection | `Statement.cancel` or query timeout |
| Passing null executor | `SQLException` per contract | Supply valid executor |
| Creating executor then calling `shutdownNow` right away | Cleanup tasks interrupted/dropped | Executor has service/pool lifecycle |
| Using direct executor for slow network cleanup | Caller unexpectedly blocked | Appropriate managed executor; test driver |
| Passing an already-shut-down executor | Tasks may be rejected | Maintain proper capacity/lifecycle |
| Assuming abort can never block | May have synchronous work before return | Watchdogs, deadlines, and driver tests |
| Assuming abort return = physical cleanup complete | Resource cleanup may continue | Monitor/reconcile completion |
| Treating abort = rollback | Commit outcome may be unknown | Verify, idempotency, and transaction policy |
| Retrying non-idempotent transaction after lost ACK | May duplicate side effects | Idempotency key/unique constraint |
| Using `isClosed` to infer server session/locks are gone | Wrong measurement level | Server-side metrics and DB checks |
| Catching `SQLException` and dropping primary cause | Poor debugging and error propagation | Suppress cleanup failures |
| Catching all `Throwable` silently | Can hide critical errors | Catch intentional exceptions |
| Calling `rollback` after abort and trusting success | Connection already unusable | Handle transaction state before / verify server |
| Calling abort through pool proxy without understanding semantics | Pool lifecycle bypassed/races | Pool-supported eviction API |
| Unwrapping raw connection to bypass pool | Broken pool inventory | Infrastructure adapter/pool contract |
| Keeping reference after returning connection to pool | Watchdog may hit an expired lease | Owner token/cancel handle |
| Relying solely on SQLState string comparison | May misclassify errors | Driver/pool-aware classifier |
| Thinking setQueryTimeout replaces network timeout | Network faults can block cancellation | Coordinate timeout layers |
| Mixing up seconds vs milliseconds timeout units | Timeout off by x1000 | Name variables with unit suffixes |
| `setNetworkTimeout` unsupported by driver | Unexpected SQLException | Feature detection/fallback |
| Testing with fake Proxy and claiming real driver works | False evidence | Integration tests with real DB |
| No quota on abort tasks | Cleanup queue or threads may overload | Bounded executor/admission |
| Letting users command arbitrary connection aborts | DoS/killing others' transactions | Authorization, ownership, and audit |
| Logging JDBC password/SQL parameters | Data leak | Scrub/redact telemetry |
| Aborting entire pool over one broken connection | Connection storm | Individual pool eviction per policy |

## 20. Code Review Checklist for Connection.abort

1. Does the situation truly require **terminating the connection**, or merely closing/canceling a statement?
2. Is there a policy distinguishing normal close from unrecoverable connections?
3. Is JDBC `Connection.abort(Executor)` used from a supported API?
4. Is a non-null executor capable of `execute`ing tasks passed?
5. Is the executor lifetime managed by the app/pool, not shut down prematurely?
6. Is a direct executor avoided when cleanup could block a critical caller thread?
7. Is there bounded capacity/rejection policy if many connections fail concurrently?
8. Is it understood that `abort` returns once marked closed while cleanup tasks may still run?
9. Is all further use of `Connection`/`Statement` avoided after abort?
10. Is the connection ownership token retained until retirement completes per policy?
11. If using a pool, is the specific pool's eviction contract followed?
12. Is arbitrary unwrapping of physical connections avoided?
13. Are references avoided from being aborted after the logical connection returns to the pool?
14. Is `Statement.setQueryTimeout` used with **seconds** when appropriate?
15. Is `Connection.setNetworkTimeout` used with **milliseconds** when supported by the driver?
16. Is `Statement.cancel` distinguished from connection-level abort?
17. Was behavior tested on the real driver/DBMS version before relying on it?
18. Are query workers and watchdogs coordinated to avoid aborting another request's connection?
19. Are primary SQL exceptions preserved when cleanup also fails?
20. Are SQLState, vendor code, and root cause logged safely?
21. Is it understood that an aborted transaction can have an **UNKNOWN outcome**, without assuming rollback?
22. Is there an idempotency key or DB constraint on retries?
23. Are infinite retries avoided for non-idempotent transactions?
24. Are server session counts/pool metrics monitored after abort?
25. Is concluding socket cleanup completion solely from `isClosed` avoided?
26. Are there integration tests for network partitions, server restarts, stuck queries, and shutdown races?
27. Are fault-injection tests guaranteed to use isolated environments and deadlines?
28. Are permissions to trigger administrative aborts restricted?
29. Are obsolete APIs avoided in new implementations?
30. Is there a resource reclamation procedure before the service shuts down the executor?

## 21. Practical Exercises

**Exercise 1 — Understanding the contract.** Run `AbortContractDemo`. Explain why the second abort creates no additional cleanup task in the simulation; compare with what JavaDoc actually guarantees.

**Exercise 2 — Async cleanup.** Run `AbortAsyncCleanupDemo`. Draw three timestamps: abort returns, cleanup task starts, cleanup task finishes. Why must `shutdownNow` not be called immediately?

**Exercise 3 — Null executor.** Run `AbortArgumentDemo`. Write a validation helper ensuring `executor != null` before calling `abort`.

**Exercise 4 — Watchdog.** Run `AbortWatchdogDemo`. Replace the query delay with another latch and deadline; ensure the test cannot hang forever.

**Exercise 5 — Exceptions.** Run `AbortErrorPreservationDemo`. Add logging of SQLState for the root and suppressed error without logging credentials.

**Exercise 6 — Release policy.** Run `AbortReleasePolicyDemo`. Propose a classifier using SQLState/driver/pool metadata, aborting only when truly unrecoverable.

**Exercise 7 — Timeout units.** Run `AbortTimeoutToolsDemo`. Change query timeout to 5 seconds and network timeout to 15_000 ms. Why are the two units different?

**Exercise 8 — Pool eviction.** Run `AbortPoolEvictionDemo`. Write an adapter for the pool used in your project (adding a separate dependency), and test that the physical connection does not return to the active pool.

**Exercise 9 — Ownership race.** Run `AbortSingleOwnerDemo` with 20 controllers. Design a CAS tied to a request lease and cancel the watchdog when the connection closes.

**Exercise 10 — Executor rejection.** Run `AbortExecutorRejectionDemo`. Design a fallback when the executor cannot run without claiming cleanup completed.

**Exercise 11 — Unknown outcome.** Run `AbortUnknownOutcomeDemo`. Put operation IDs into a real database unique index or idempotency store; test lost commit response scenarios.

**Exercise 12 — Comparison.** Create a table clearly stating the effects of `close`, `Statement.cancel`, `setQueryTimeout`, `setNetworkTimeout`, and `abort` on connections/statements.

**Exercise 13 — Transaction.** Create a real test DB in a sandbox, perform an `INSERT` with an idempotency key, simulate lost ACK around COMMIT, and check server data before retrying.

**Exercise 14 — Pool.** Use a supported connection pool and test `close` returning the connection; then simulate a broken connection and verify eviction/new borrow.

**Exercise 15 — DB failover.** In a sandbox, restart the database while a query is running; measure worker exit time and pool replacement. Use a max watchdog so CI cannot hang.

**Exercise 16 — Network partition.** Using network proxy fault injection, compare `setNetworkTimeout` with a controller calling `abort`. Confirm real driver support.

**Exercise 17 — Shutdown.** Design service shutdown in the order: stop admission → abort broken sessions → await cleanup executor → terminate pool. Test for zero thread leaks.

**Exercise 18 — Metrics.** Measure counts of `abort_requested`, `abort_failed`, `cleanup_pending`, `pool_evicted`, active connections, and `transaction_outcome_unknown`.

**Exercise 19 — Security.** Design a policy defining who can trigger administrative aborts, what audit logs are recorded, and how sensitive JDBC URLs/SQL parameters are redacted.

**Exercise 20 — Production incident.** Given the symptom "connection pool exhausted, some JDBC calls stuck", write a runbook covering pool metrics inspection, network/driver timeouts, root-cause classification, safe eviction, transaction reconciliation, and ensuring transactions are not rerun in a way that causes duplicates.

## 22. Summary

- `Connection.abort(Executor)` is a **current** JDBC API used to **terminate** a connection for emergency resource reclamation, not a replacement for `close()` on normal paths.
- When `abort` returns, the connection is already **marked closed**, yet the executor may still have active **cleanup tasks**.
- The **Executor** must be valid, non-null, sufficiently long-lived, and appropriately sized. If shut down too early or rejecting tasks, recovery may be incomplete.
- `Statement.cancel` and `setQueryTimeout` target statements; `setNetworkTimeout` targets network waits; `abort` acts on the **entire connection**.
- With pools, consult pool-specific semantics/eviction APIs; do not manually unwrap physical connections or abort handles already returned to the pool.
- A single `SQLException` is not always a reason to abort. Classify by driver/pool and connection condition.
- **Do not assume abort = rollback**. If a COMMIT acknowledgment is lost, the transaction outcome may be **UNKNOWN**; server verification and idempotency are needed before retrying.
- Preserve the root SQL exception; attach cleanup failures to suppressed exceptions or monitoring.
- The `Proxy` examples in this article are **only unit tests simulating API behavior**: runnable on JDK 17+, but no substitute for integration testing against a real DBMS/driver.
- Test network faults, pool eviction, cleanup latency, timeouts, and transaction reconciliation in a sandbox before relying on `abort` as a production recovery mechanism.

## Official Documentation and Reference Sources

- [Connection — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/java/sql/Connection.html): `abort(Executor)`, `close()`, `setNetworkTimeout`, `isClosed`, `isValid`, and transaction lifecycle.
- [Connection — Java SE 17 API](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/Connection.html): Java 17 compatible contract.
- [Statement — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/java/sql/Statement.html): `cancel()`, `setQueryTimeout(int)`, and `SQLTimeoutException`.
- [SQLException — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/java/sql/SQLException.html): SQLState, vendor error code, nextException chain.
- [SQLNonTransientConnectionException — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/java/sql/SQLNonTransientConnectionException.html): connection error classification.
- [Executor — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Executor.html): `execute(Runnable)` contract.
- [ExecutorService — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ExecutorService.html): `shutdown`, `shutdownNow`, `awaitTermination`.
- [DataSource — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/javax/sql/DataSource.html): creating connections in applications.
- [pgJDBC — Connection parameters](https://jdbc.postgresql.org/documentation/use/): example driver documentation on query/socket/connect timeouts; applies only when using PostgreSQL JDBC.
- [HikariCP — HikariDataSource source](https://github.com/brettwooldridge/HikariCP/blob/dev/src/main/java/com/zaxxer/hikari/HikariDataSource.java): pool `evictConnection` API and lifecycle.
