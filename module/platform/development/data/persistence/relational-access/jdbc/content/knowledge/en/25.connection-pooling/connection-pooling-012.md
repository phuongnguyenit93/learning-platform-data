# Graceful Pool Shutdown When the Application Terminates

A Java application accessing a database via **JDBC** typically uses a `DataSource` backed by a **connection pool** to reuse connections. When the application is serving hundreds of requests, process termination cannot simply mean calling `System.exit()` or `DataSource.close()`: there may still be `PreparedStatement`s executing, `ResultSet`s being read, uncommitted transactions, and background tasks waiting for an idle connection. Closing the pool too early can cause those operations to fail; failing to close the pool can leave threads, sockets, and DB resources lingering until the process is killed.

This lesson belongs to the **Connection Pooling** chapter of the **JDBC** module. The goal is to design a **graceful shutdown** procedure: stop accepting new work, let in-flight work finish within a bounded deadline, close request-level resources, return connections to the pool, and finally close **the pool itself**. The lesson also explains the difference between closing a **logical `Connection`** and closing the **pool**, limits of standard `DataSource`, initialization/shutdown in frameworks or containers, handling SIGTERM, timeouts, rollback errors, observability, and testing.

Code snippets use standard Java/JDBC APIs wherever possible. HikariCP examples illustrate **one popular implementation**, without implying standard JDBC mandates `HikariDataSource` or requires using that library.

## 1. Distinguishing Connection, Pool, and Application Lifecycles

In a pooling model there are at least three lifecycles:

| Object | Owner | Proper Way to End | What Must Not Be Confused |
| --- | --- | --- | --- |
| `ResultSet` / `PreparedStatement` | A single DAO/service operation | `try-with-resources` right after reading/writing finishes | Do not let cursors live for the entire application |
| `Connection` obtained from pool | Request, transaction, or unit of work | `Connection.close()` in `try-with-resources` | `close()` usually **returns the logical connection to the pool**, not shutting down the pool |
| Connection pool / pooled `DataSource` | Component that initialized it at app/container scope | Call the **pool's own shutdown API** once, at the right phase | `javax.sql.DataSource` does not define a `close()` method |
| Application process | Runtime/container/orchestrator | Stop ingress, drain tasks, shut down resources | Process disappearance does not equal confirmed rollback |

Normal path:

```text
Application starts
   |
   +-- Create pool (owns physical connections)
   |
   +-- Request A: borrow Connection A ---> SQL ---> close() ---> return to pool
   +-- Request B: borrow Connection B ---> SQL ---> close() ---> return to pool
   |
Shutdown signal received
   |
   +-- Stop accepting new requests/jobs
   +-- Wait for A/B to complete (with deadline)
   +-- Close pool: reject new borrows, clean up physical connections
   +-- Process exits
```

Some pools initialize physical connections eagerly, while others create them on demand. When calling `connection.close()` on a pool-managed connection, the implementation usually puts it back into the idle set for reuse; whether the physical socket is closed is up to the pool. Therefore, **closing the connection after each request is mandatory even when using a pool**, yet it does not replace shutting down the pool.

## 2. Why Does Shutdown Order Matter?

Suppose a process has an order-placement API and a job writing data to the DB:

1. A request is holding a connection and has executed part of a transaction.
2. A shutdown signal arrives.
3. One thread immediately invokes closing the pool.
4. The remaining request tries to `commit()` or another task attempts `getConnection()`.

Consequences vary by pool/driver: new operations may be rejected, in-use connections may be closed/canceled, transactions may roll back, or `commit()` outcomes may become **indeterminate** on disconnect. Never infer that “the pool closed” proves all transactions rolled back.

A generally safer order:

```mermaid
flowchart TD
    A[Receive shutdown signal] --> B[Transition to NOT READY state]
    B --> C[Stop accepting new requests and background tasks]
    C --> D[Wait for running work to return Connections]
    D --> E{Drained before deadline?}
    E -->|Yes| F[Close pool via provider API]
    E -->|No| G[Warn + handle timeout per policy]
    G --> F
    F --> H[Close remaining application resources]
    H --> I[Process exits]
```

Steps may need framework coordination. For example, readiness flips to unready so load balancers stop sending traffic; the server rejects new requests; schedulers/job consumers stop generating work; running services are given time to finish; and finally the **pool owner** invokes shutdown.

Do not use a fixed `Thread.sleep(5000)` instead of tracking in-flight work: sleeping 5 seconds does not tell you whether any transactions remain open, and may be too long when already drained or too short when the DB is slow.

## 3. Closing the Pool Is Not a Generic `DataSource` Method

Standard `javax.sql.DataSource` defines `getConnection()` and related traits, with **no `close()` or `shutdown()`** in the interface. Shutdown API names depend on the pool:

| Connection Source | API and Ownership | Notes |
| --- | --- | --- |
| HikariCP's `HikariDataSource` | `close()` on the object owning the pool | Library API, not standard `DataSource.close()` |
| Apache Commons DBCP 2's `BasicDataSource` | Implementation's `close()` | Only close an instance owned by the application |
| Application server / Jakarta EE managed pool | Container lifecycle | Application only borrows `DataSource`, **must not close it itself** |
| Spring application context managed pool | Bean destruction/lifecycle per config | Avoid closing in two places or destroying bean before workers |
| Framework-wrapped/proxied `DataSource` | Per wrapper and bean contract | Do not blindly cast to a specific implementation |

Type-level error example:

```java
DataSource ds = obtainDataSource();
ds.close(); // COMPILE ERROR: DataSource has no close().
```

Casting `((AutoCloseable) ds).close()` is also not a universal solution: not every `DataSource` implements `AutoCloseable`, and even when it does, **the right to close** still belongs to the component that created the pool. With a pooled `DataSource` received from a container, a service repository normally **has no authority** to shut down the shared instance.

Define **ownership** clearly in architecture: “Whoever creates the pool manages closing the pool.” DAOs only close the `Connection`s they borrow; they do not close the `DataSource` itself.

## 4. A Measurable Shutdown Deadline Table

Graceful shutdown should not wait forever. A shutdown sequence has an **overall deadline** and time budgets for steps. Example for a container given 60 seconds before being killed:

| Step | Illustrative Budget | What to Monitor |
| --- | --- | --- |
| Mark not ready, stop traffic routing | 5 seconds | Are new requests still arriving? |
| Stop schedulers, queue consumers, job timers | 5 seconds | Are workers still initiating new JDBC operations? |
| Wait for running requests/transactions | 35 seconds | Request counts, active connections, hold durations |
| Close pool and remaining resources | 10 seconds | Close completion, close errors |
| Buffer | 5 seconds | Time for logging/termination |

Numbers are **illustrative only**. Real deadlines must align with request timeouts, transaction timeouts, job processing times, orchestrator policies, and pool close behavior. If the DB routinely takes 2 minutes to finish a transaction, you cannot promise a successful 10-second shutdown without cancellation/resumption mechanisms.

In particular, consider **connections being waited on**: time spent waiting in `DataSource.getConnection()` is also part of request lifetime. Once shutdown begins, stop accepting new requests and enforce deadlines so queued requests do not stall shutdown indefinitely.

## 5. Drain Condition: Wait for Work or Wait for Connections?

There are two distinct indicators:

- **In-flight work**: accepted requests/jobs that have not yet finished processing (including while waiting to borrow a connection).
- **Active connections**: logical connections currently borrowed from the pool.

`activeConnections == 0` is a good signal before shutting down the pool, yet **insufficient** to prove the application has no remaining work: a computing request may have just returned a connection and be about to borrow again. Conversely, some tasks intentionally keep a connection open across a long session; that blocks draining even after an HTTP request has responded.

Therefore, the shutdown procedure should:

1. Block **new units of work** at ingress/schedulers/consumers.
2. Count running work at the exact boundary where the application borrows connections.
3. Wait for work to return connections and finish within the allowed deadline.
4. Use pool metrics (`active`, `idle`, `pending`) for **verification/observation**, rather than treating them as the sole work counter.

If another library borrows connections without going through the application's in-flight tracker, draining by that counter will miss it. Account for every place that borrows connections (HTTP, async workers, scheduled tasks, migrations, event consumers) and define ownership boundaries. That is why pooling belongs to the **application lifecycle**, rather than inside individual repositories.

## 6. Java Example: Blocking New Work and Waiting for Running Work

The following pattern uses only **standard Java + JDBC**. It accepts a `DataSource` and a pool-closing callback, because the `DataSource` interface itself has no `close()`. The example uses Java 17+ for concise implementation.

```java
import java.sql.Connection;
import java.sql.SQLException;
import java.time.Duration;
import java.util.Objects;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.locks.Condition;
import java.util.concurrent.locks.ReentrantLock;
import javax.sql.DataSource;

public final class GracefulJdbcPool {
    @FunctionalInterface
    public interface SqlWork<T> {
        T run(Connection connection) throws SQLException;
    }

    @FunctionalInterface
    public interface PoolCloser {
        void closePool() throws Exception;
    }

    private final DataSource dataSource;
    private final PoolCloser poolCloser;
    private final ReentrantLock lock = new ReentrantLock();
    private final Condition noActiveWork = lock.newCondition();
    private final AtomicBoolean shutdownStarted = new AtomicBoolean();
    private boolean accepting = true;
    private int inFlight = 0;

    public GracefulJdbcPool(DataSource dataSource, PoolCloser poolCloser) {
        this.dataSource = Objects.requireNonNull(dataSource);
        this.poolCloser = Objects.requireNonNull(poolCloser);
    }

    // Do not let Connection or ResultSet escape this callback.
    public <T> T withConnection(SqlWork<T> work) throws SQLException {
        Objects.requireNonNull(work);
        registerWork();
        try (Connection con = dataSource.getConnection()) {
            return work.run(con);
        } finally {
            unregisterWork();
        }
    }

    private void registerWork() {
        lock.lock();
        try {
            if (!accepting) {
                throw new RejectedExecutionException(
                        "Application is shutting down, rejecting new JDBC work");
            }
            inFlight++;
        } finally {
            lock.unlock();
        }
    }

    private void unregisterWork() {
        lock.lock();
        try {
            inFlight--;
            if (inFlight == 0) {
                noActiveWork.signalAll();
            }
        } finally {
            lock.unlock();
        }
    }

    private void stopAccepting() {
        lock.lock();
        try {
            accepting = false;
            if (inFlight == 0) {
                noActiveWork.signalAll();
            }
        } finally {
            lock.unlock();
        }
    }

    private boolean awaitDrained(Duration timeout)
            throws InterruptedException {
        long remainingNanos = timeout.toNanos();
        lock.lockInterruptibly();
        try {
            while (inFlight > 0) {
                if (remainingNanos <= 0) {
                    return false;
                }
                remainingNanos =
                        noActiveWork.awaitNanos(remainingNanos);
            }
            return true;
        } finally {
            lock.unlock();
        }
    }

    // Called only by lifecycle owner, exactly once.
    // true: all work passing through wrapper finished before deadline.
    public boolean shutdown(Duration drainTimeout) throws Exception {
        Objects.requireNonNull(drainTimeout);
        if (drainTimeout.isNegative()) {
            throw new IllegalArgumentException("Timeout must be non-negative");
        }
        if (!shutdownStarted.compareAndSet(false, true)) {
            throw new IllegalStateException("Shutdown already started");
        }

        stopAccepting();
        boolean drained = false;
        InterruptedException interrupted = null;
        try {
            drained = awaitDrained(drainTimeout);
        } catch (InterruptedException e) {
            interrupted = e;
        }

        // Even if drain timed out or thread was interrupted,
        // lifecycle owner still attempts to close the pool.
        try {
            poolCloser.closePool();
        } catch (Exception | Error closeFailure) {
            if (interrupted != null) {
                interrupted.addSuppressed(closeFailure);
            } else {
                throw closeFailure;
            }
        }

        if (interrupted != null) {
            Thread.currentThread().interrupt();
            throw interrupted;
        }
        return drained;
    }
}
```

### What Problems Does This Pattern Solve?

- `registerWork()` and `stopAccepting()` share the same lock so there is no gap between “checked still accepting work” and “incremented in-flight counter.” Once shutdown stops new work, already registered work is counted in the drain.
- The counter includes tasks **waiting on `dataSource.getConnection()`**, not just already borrowed connections. That prevents the case where active pool count is 0 while a thread is about to borrow a connection.
- `withConnection` uses `try-with-resources` to return the connection to the pool even if `executeUpdate()` or mapping throws `SQLException`. `finally` decrements the counter after closing the connection completes.
- `awaitDrained` waits via `Condition` and timeout rather than polling with `Thread.sleep`. Returning `true` only guarantees work **going through this wrapper** has finished.
- `shutdown` still attempts closing the pool even when the drain deadline expires or the thread is interrupted; if interrupted and pool closing also fails, the close error is attached to the first exception via `addSuppressed()`.
- `AtomicBoolean` prevents two threads from initiating close simultaneously. This API intentionally throws `IllegalStateException` when shutdown is called a second time so coordination bugs are not hidden. Frameworks should invoke lifecycle shutdown once.

### Important Limitations

The pattern is a **work counter with clear ownership**, not something that automatically stops HTTP servers, message brokers, or schedulers. The ingress layer must still stop accepting new requests/jobs. All code paths using the relevant `DataSource` must go through similar tracking; if a library borrows connections directly, the counter will not see it.

Never return a `Connection`, `PreparedStatement`, or `ResultSet` outside the `withConnection` callback: once the callback returns, the connection has been closed/returned to the pool. If a library starts asynchronous work inside the callback and returns before completion, the counter decrements too early. In that case, manage lifecycle **until the async task genuinely completes**.

When `shutdown()` returns `false`, it means the deadline expired while **work was still running**, not that it rolled back or connections were returned. Closing the pool in this situation may cause partial work to fail; calling code must log warnings, mark commit-related outcomes as indeterminate, and plan resumption/reconciliation.

Excessively large timeouts can overflow `Duration.toNanos()`; the example assumes operationally configured timeouts in a reasonable small range (seconds or minutes). In production, validate timeout bounds and use a configured overall deadline.

## 7. Connecting the Pattern to HikariCP: Who Calls Close?

HikariCP is a popular Java pooling library. `HikariDataSource` both provides `getConnection()` and has `close()` per **HikariCP's** API. The `GracefulJdbcPool` pattern can be initialized from a pool actually owned by the application:

```java
import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;
import java.time.Duration;

HikariConfig config = new HikariConfig();
config.setJdbcUrl(System.getenv("JDBC_URL"));
config.setUsername(System.getenv("DB_USER"));
config.setPassword(System.getenv("DB_PASSWORD"));
config.setMaximumPoolSize(10);
config.setConnectionTimeout(10_000); // Milliseconds on borrow.

HikariDataSource hikari = new HikariDataSource(config);
GracefulJdbcPool managed = new GracefulJdbcPool(
        hikari,
        hikari::close);

// ... Start HTTP server / job consumer,
// ... operations use managed.withConnection(...).
// Once lifecycle owner has stopped ingress and schedulers:
boolean drained = managed.shutdown(Duration.ofSeconds(30));
if (!drained) {
    System.err.println("Pool closed while JDBC work was still active");
}
```

This snippet belongs in **application bootstrap/shutdown**, not inside each HTTP request. Compiling requires HikariCP and the corresponding JDBC driver dependencies. Environment variables are examples only; applications must check for missing config and secure credentials. `setConnectionTimeout(10_000)` controls pool borrow wait time per HikariCP semantics, **not SQL execution time, transaction timeouts, or total shutdown deadlines**.

Never let a framework own/destroy the `HikariDataSource` bean while also calling `managed.shutdown()` from an uncoordinated shutdown hook. Two places closing the pool can race or close it before framework workers stop. When using a container or framework that manages lifecycle, integrate draining into the framework's lifecycle and let **a single owner** perform the close.

### Using DataSource in an Operation

```java
long changed = managed.withConnection(con -> {
    String sql = "UPDATE orders SET status = ? WHERE id = ?";
    try (PreparedStatement ps = con.prepareStatement(sql)) {
        ps.setString(1, "CONFIRMED");
        ps.setLong(2, 42L);
        return (long) ps.executeUpdate();
    }
});
```

This snippet sits inside a method declaring `throws SQLException` with `PreparedStatement` imported; the wrapper-owned connection closes after the callback. If this is one of several SQL statements needing atomic commit, the callback must explicitly manage a transaction; the example illustrates a single operation only. A connection with `autoCommit=true` normally commits DML statements by default, but never rely on that default to assume separate statements are atomic together.

## 8. Running Transactions Must Finish Explicitly Before the Pool Closes

Graceful shutdown cannot replace proper transaction handling in services. A multi-step unit of work needs the same connection and explicit `commit()/rollback()` branches:

```java
managed.withConnection(con -> {
    boolean previous = con.getAutoCommit();
    boolean started = false;
    boolean ended = false;
    Throwable original = null;

    try {
        con.setAutoCommit(false);
        started = true;

        try (PreparedStatement debit = con.prepareStatement(
                "UPDATE accounts SET balance = balance - ? "
              + "WHERE id = ? AND balance >= ?")) {
            debit.setBigDecimal(1, amount);
            debit.setLong(2, fromId);
            debit.setBigDecimal(3, amount);
            if (debit.executeUpdate() != 1) {
                throw new SQLException("Insufficient source account balance");
            }
        }

        try (PreparedStatement credit = con.prepareStatement(
                "UPDATE accounts SET balance = balance + ? WHERE id = ?")) {
            credit.setBigDecimal(1, amount);
            credit.setLong(2, toId);
            if (credit.executeUpdate() != 1) {
                throw new SQLException("Destination account does not exist");
            }
        }

        con.commit();
        ended = true;
        return null;

    } catch (SQLException | RuntimeException | Error failure) {
        original = failure;
        if (started) {
            try {
                con.rollback();
                ended = true;
            } catch (SQLException | RuntimeException | Error rollbackFailure) {
                if (rollbackFailure != failure) {
                    failure.addSuppressed(rollbackFailure);
                }
            }
        }
        throw failure;
    } finally {
        if (started && ended) {
            try {
                con.setAutoCommit(previous);
            } catch (SQLException | RuntimeException | Error resetFailure) {
                if (original != null) {
                    if (resetFailure != original) {
                        original.addSuppressed(resetFailure);
                    }
                } else {
                    throw resetFailure;
                }
            }
        }
    }
});
```

`amount` (`BigDecimal`), `fromId`, and `toId` come from business method inputs; the snippet requires importing `SQLException`, `PreparedStatement`, and `BigDecimal` and using a corresponding `accounts` schema. This is not a complete production transfer design: concurrency control, idempotency, reconciliation, and time bounds are also needed.

Shutdown relevance: **in-flight only decrements after both the callback and `Connection.close()` finish**. If shutdown waits long enough, the transaction ends via this code path before the pool closes. If it times out, the pool may close while `commit()` is still running; do not assume the transaction definitely failed merely because the caller received a connection error. A stable request key or reconciliation mechanism is required before deciding to retry.

Especially, **do not rely on `Connection.close()` to automatically roll back pending changes**. Behavior when closing a connection with an active transaction depends on driver/DB/pool; services must call `rollback()` explicitly on error paths and only return connections to the pool in a safe state.

## 9. Coordinating With Thread Pools, HTTP Servers, and Schedulers

To genuinely drain, stop **work producers** first:

1. Switch readiness to “not accepting new traffic” if the application has health/readiness endpoints.
2. Stop accepting new requests at the HTTP listener or gateway, while letting already accepted requests finish within a deadline.
3. Stop polling and dispatching further messages in queue consumers; avoid pulling extra events and leaving them unacknowledged.
4. Stop schedulers/timers and do not enqueue new jobs.
5. Let executors processing existing work finish, awaiting `awaitTermination(...)` with a finite timeout.
6. Wait for connections to return to the pool and close the pool; finally shut down loggers/telemetry/tracing after recording shutdown info.

Example specifically for an application-owned `ExecutorService`:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.TimeUnit;

executor.shutdown(); // Reject new tasks.
boolean finished = executor.awaitTermination(20, TimeUnit.SECONDS);
if (!finished) {
    // Deadline exceeded: consider canceling per business policy.
    // executor.shutdownNow() only requests interrupt; it DOES NOT guarantee
    // the JDBC driver aborts SQL or transactions roll back.
}
// Afterward, lifecycle owner waits for JDBC work and closes pool.
```

`executor.shutdown()` only blocks tasks submitted to **that executor**. HTTP servers, queue consumers, or other executors may still borrow connections. If an application has multiple worker types, an application-level shutdown coordinator is needed.

`shutdownNow()` may return unstarted tasks and send interrupt signals to workers, yet does not guarantee running SQL statements immediately abort. You may need `Statement.setQueryTimeout(...)`, application deadlines, transaction timeouts, and driver cancel/abort capabilities per actual contract. Do not rush to close the pool without understanding the business consequences of canceling work.

## 10. Shutdown Hooks: When Managing Lifecycle Directly

Standalone Java applications can use a shutdown hook to attempt resource cleanup when the JVM receives a normal termination signal:

```java
Runtime.getRuntime().addShutdownHook(new Thread(() -> {
    try {
        // This is a last line of defense only.
        // Stop ingress/schedulers via lifecycle orchestration first.
        boolean drained = managed.shutdown(Duration.ofSeconds(20));
        if (!drained) {
            System.err.println("JDBC drain timed out before shutdown");
        }
    } catch (Exception e) {
        e.printStackTrace(); // In real apps: appropriate logging.
    }
}, "jdbc-pool-shutdown"));
```

**Limitations of shutdown hooks:**

- Hooks are not guaranteed to run on forced `SIGKILL`/`kill -9`, JVM crashes, power loss, or when the runtime can no longer execute.
- While the JVM is shutting down, hooks must finish within the window allowed by the OS/container. An infinitely waiting hook may be forcibly killed by the OS.
- JVM shutdown hooks can run concurrently without dependency ordering like a lifecycle orchestrator. Do not use scattered hooks and assume the HTTP server will stop before the pool.
- If a framework/server already owns the pool and registers its own shutdown hook, do not add this hook and close the pool a second time.
- Do not call `System.exit()` from inside a shutdown hook, do not spawn new background tasks depending on the pool, and do not assume the application can reopen after the pool has closed.

In applications using Spring, Jakarta EE, Quarkus, Micronaut, or similar containers, prefer the environment's official lifecycle mechanisms. **Exact bean/resource destruction order must be checked against the framework**, never inferred from annotation names; manual shutdown hooks only fit when you genuinely own the lifecycle without overlapping framework management.

## 11. SIGTERM, Readiness, and Deadlines in Containers

In container/orchestrator environments, a shutdown typically proceeds in sequence:

```text
Pod/instance begins termination
     |
     +-- Marked no longer ready for traffic
     +-- Application receives termination signal (usually SIGTERM)
     +-- HTTP server / queue consumers stop accepting new work
     +-- Running work gets time to finish
     +-- Pool is closed by lifecycle owner
     +-- Process exits cleanly before deadline
     |
     +-- If deadline exceeded: runtime may forcibly kill
```

Exact sequence depends on the deployment platform and configuration (such as `terminationGracePeriodSeconds`, `preStop`, readiness, and load balancer behavior in Kubernetes). Simply flipping readiness does not mean **every** request instantly stops arriving; there is propagation delay and keep-alive upstream connections. Thus, inside the application you still need a mechanism to reject new JDBC work such as `stopAccepting()` or stopping listeners.

The deadline must cover **drain time + pool close time + safety margin**, and not exceed the environment's termination grace period. If a shutdown callback blocks indefinitely on the DB, the eventual result may be a forced kill without final logs or rollbacks.

In multi-instance systems, rolling updates should keep enough ready instances serving while one instance drains. Never close one instance's pool from another instance merely because both connect to the same DB.

## 12. When the Wait Deadline Expires: What About Still-Active Connections?

Graceful shutdown can partially fail when work hangs or runs slowly. Once the deadline expires, there is no universal silver bullet:

| State | Risk If Pool Closes Immediately | Handling Direction |
| --- | --- | --- |
| Read-only query running | Query may abort, request fails | Return error/timeout; no DML retry needed |
| Uncommitted write transaction | Rollback may occur or DB state unknown | Attempt rollback per policy; on disconnect, reconcile |
| `commit()` sent but ack not received | May have already committed | Do not blindly retry; use request ID/idempotency |
| Job reading data in chunks | May lose uncheckpointed progress | Persist durable checkpoints after each completed unit |
| Worker produced external side effects | DB transaction cannot undo email/payment | Outbox/idempotency/saga or compensation |
| Connection held past deadline by other code | Application drain counter misses it | Watch pool metrics, find leaks and call sites |

At expiration:

1. Record how much work/connections remain and how long shutdown waited.
2. Stop new work generation and trigger cancellation if business flows permit.
3. Close the pool via provider API within remaining time; **do not assume the pool always waits for all active connections to return on their own**, as behavior differs across implementations.
4. Log/metric the shutdown outcome as `COMPLETED`, `TIMED_OUT`, or `FAILED`, without conflating it with transaction outcomes.
5. For data/side effects in uncertain state, leave hooks for reconciliation when another instance starts.

JDBC's `Connection.abort(Executor)` requests aborting a physical connection in special situations; it **is not a general-purpose standard pool shutdown operation** and may not suit logical connections managed by a pool. Only use forced termination mechanisms documented by the specific pool/driver, understanding their transaction impact.

## 13. Connection Leaks and Limits of Pool Metrics

Without proper connection-closing code, shutdown can hang or require forced closure. Anti-pattern:

```java
// Wrong: acquires Connection without close() on all paths.
Connection con = dataSource.getConnection();
PreparedStatement ps = con.prepareStatement(sql);
ResultSet rs = ps.executeQuery();
return map(rs); // ps, rs, con may remain open.
```

Recommended pattern:

```java
try (Connection con = dataSource.getConnection();
     PreparedStatement ps = con.prepareStatement(sql)) {
    try (ResultSet rs = ps.executeQuery()) {
        return map(rs);
    }
}
```

Here `map(rs)` returns **Java data independent of the cursor** (record/DTO), rather than returning the `ResultSet` itself. When the mapper throws, `try-with-resources` still closes resources; errors from `close()` are attached by Java as suppressed exceptions if a primary exception already exists.

When monitoring pools, commonly useful metrics include:

| Metric | Question |
| --- | --- |
| Active connections | How many connections are currently borrowed? |
| Idle connections | Are idle connections still available to issue? |
| Pending/awaiting borrow | How many requests are waiting to obtain a connection? |
| Borrow duration | How long does `getConnection()` wait? |
| Connection usage duration | How long is a connection held before `close()`? |
| Connection timeout count | Are borrow requests failing due to timeout? |
| Leak detection warning | Is a connection held unusually long? |
| In-flight work during shutdown | Was new work blocked and did remaining work reach 0? |
| Shutdown duration / outcome | Did pool shutdown complete within deadline? |

Metric names, measurement methods, and how active/idle/pending are distinguished **depend on the implementation**. Leak detection is typically a warning mechanism when a connection is borrowed past a threshold; it does not automatically close connections and can emit false alarms on valid long-running queries.

## 14. Do Not Confuse Closing the Pool With Shutting Down the Database

Shutting down a connection pool usually only **frees client resources** and the JDBC sessions it owns. It **does not** mean:

- Commanding the database server to shut down for other applications.
- Deleting data or running migrations.
- Forcing rollback of every transaction the application previously sent.
- Canceling a transaction on a **connection belonging to another application**.
- Immediately terminating all server-side SQL when the network/driver fails.

The DB may continue processing a request it already received, or clean up the session upon detecting disconnect. If a timeout occurs during `commit()`, the outcome may be indeterminate from the client's perspective. Designing **idempotency keys**, transaction logs, and reconciliation queries is therefore crucial even when an application has rock-solid graceful shutdown.

Separation of responsibilities: the application closes **its own pool**, database administration manages the DB server, and a deployment orchestrator controls instance lifecycles. Never use a DBMS `SHUTDOWN` command as a substitute for closing HikariCP/DBCP.

## 15. Single Close, Close Errors, and Ownership

The **pool owner** needs a single close path. Example:

```text
ApplicationBootstrap (creates pool)
  ├── HTTP/API service -------- borrow/close logical Connection
  ├── Scheduled jobs ---------- borrow/close logical Connection
  ├── Message consumers ------- borrow/close logical Connection
  └── ApplicationLifecycle ---- stop ingress, drain, pool.close()
```

Do not design `CustomerRepository.close()` to call `pool.close()`: multiple repositories share the pool, so repository A closing it will break repository B. Nor should you pass a framework-owned pool into another component and let that component call close independently in `@PreDestroy`.

Pool close errors must also be handled:

- If no prior error occurred, a `close` error can be reported as the main shutdown error; log fully, never swallow.
- If already handling another shutdown error (e.g., drain thread interrupted), attach the close error as **suppressed**, preserving the original cause.
- If a framework manages bean lifecycle, let the framework record and report destroy-step errors via its mechanism.
- Do not attempt to reopen a closed pool without a clearly defined fresh start procedure; normal practice is creating a new pool instance on the next application startup.

In `GracefulJdbcPool.shutdown()`, if draining times out, it still closes the pool and returns `false` when close succeeds; if close itself throws an exception, that exception propagates to the caller. **Returning `false` does not mean close failed**, and a close exception does not mean all SQL rolled back. Log “drain outcome,” “pool close outcome,” and “transaction outcome” separately.

## 16. Anti-Patterns to Avoid

| Anti-Pattern | Risk | Alternative |
| --- | --- | --- |
| Calling `DataSource.close()` thinking it is standard JDBC | Does not compile or requires unsafe casting | Use provider's close API known by the owner |
| Closing the pool immediately on SIGTERM | Breaks running requests/transactions | Stop ingress → drain → close |
| Relying on `Thread.sleep(5000)` to drain | Unknown whether work finished | Count in-flight work, executor termination, deadline |
| Only waiting for pool active = 0 | Requests may still be about to borrow connections | Block new work and track in-flight at request/job boundary |
| Skipping Connection close thinking the pool handles it | Pool exhausts, shutdown never drains | `try-with-resources` for every borrow |
| DAO/repository shutting down shared pool | Other services lose DB access | Lifecycle owner closes pool once |
| Closing application-server-owned pool | Violates resource ownership | Let container manage pool |
| Both shutdown hook and framework destroy closing | Races and premature closure | Pick one lifecycle and clear ordering |
| Waiting forever for all transactions | Runtime killed before closing/logging | Deadline and timeout policy |
| Calling `shutdownNow()` and assuming SQL rolled back | Interrupt does not prove DB rollback | Verify outcomes and idempotency |
| Retrying new order immediately on `commit()` timeout | Risk of duplicate writes | Stable request ID, reconciliation |
| Returning Connection/ResultSet from a closed callback | Resource no longer valid | Return DTOs, keep JDBC lifecycle inside callback |
| Using pool idle = 0 as sign pool needs closing | Could be normal load, not shutdown | Use dedicated lifecycle state |
| Treating pool close as stopping DB server | Wrong responsibility boundary | Separate application and DB lifecycles |

## 17. Testing Graceful Shutdown

Test at **three levels**: unit tests for state coordination, integration tests with a real pool/driver, and instance-termination tests in a production-like environment. Do not only check that “`pool.close()` was called”; also verify ordering, deadlines, connection counts, and data state.

### Unit Test Matrix

| Scenario | What to Verify |
| --- | --- |
| No in-flight work | Shutdown finishes quickly, close called once |
| One task running | Shutdown waits for task completion before close |
| Task registered but waiting on borrow | Still counted in drain |
| New work arrives after `stopAccepting()` | Rejected without calling `DataSource.getConnection()` |
| Task throws `SQLException` | Connection closes, in-flight decrements, exception preserved |
| Task throws `RuntimeException` | In-flight still decrements and resources close |
| `Connection.close()` throws error | In-flight eventually still decrements, error reported |
| Timeout expires while work unfinished | Shutdown returns `false` if pool close succeeds |
| Shutdown thread interrupted | Still attempts close; preserves `InterruptedException` and suppressed close |
| Pool close throws error | Caller receives error, no false success reported |
| Two threads call shutdown concurrently | Only one thread starts close, the other gets clear state/error |

In unit tests, use fake `DataSource`/`Connection` and `CountDownLatch` to block/release callbacks at controlled moments; **do not use sleep expecting threads to run in exact order**. A fake close callback recording call counts verifies close only runs after work hits 0 in the normal path.

### Integration Test Matrix

| Test Case | Real Verification |
| --- | --- |
| App using real pool, concurrent requests | No new borrows accepted after stopping ingress |
| Short write transaction before shutdown | Sufficient time to commit, final data accurate |
| Failing transaction before shutdown | Rollback called and connection returned to pool |
| Read query exceeding deadline | Shutdown ends/warns per policy without hanging indefinitely |
| Pool with idle connections | Physical connections cleaned up per provider contract |
| Pool with overdue active connection | Provider behavior verified, not assuming “close always waits” |
| DB temporarily unresponsive during shutdown | Logs/metrics reflect close error or timeout; process can exit |
| SIGTERM in container | Readiness, request drain, pool close follow proper order and deadline |
| Rolling restart of multiple instances | Other instances keep serving without closing DB or another instance's pool |
| Framework owns DataSource bean | No overlapping shutdown calls; destroyed after DB-dependent workers |

**Priority scenario:** create two requests, let request A hold a transaction with a latch; send stop signal; verify new request B is rejected and `pool.close()` has **not** been called yet; release latch; verify A finishes, connection returns, and then close is called once. Repeat with A hanging past the deadline to test the timed-out branch, logs, and actual DB impact.

For write operations involving money/orders, when testing commit-response-loss scenarios use a test or sandbox DB, verify with idempotency keys, and never intentionally sever connections on a production DB.

## 18. Practice Exercises

**Exercise 1 — Assigning owners.** An application has `CustomerDao`, `OrderService`, and `ScheduledReportJob` sharing HikariCP. Design the single location calling `HikariDataSource.close()` and illustrate where components must call `Connection.close()`.

**Exercise 2 — Ordering shutdown.** At SIGTERM, 12 HTTP requests are running, 3 workers are waiting to acquire connections, and 2 jobs are executing SQL. Describe the order of stopping ingress/schedulers, waiting for in-flight work, monitoring metrics, and closing the pool. Why is waiting once for pool active to reach 0 insufficient?

**Exercise 3 — Timeouts.** A container has a 45-second grace period. Propose a budget allocation across readiness, stopping producers, draining, closing, and logging. If a transaction cannot commit before the deadline, how should status be reported and retries handled?

**Exercise 4 — Inducing a race.** Use `CountDownLatch` to test a thread starting `withConnection` right as another thread calls `shutdown()`. Prove work is either registered and waited on to drain, or rejected; no work “slips through” uncounted.

**Exercise 5 — Cleanup errors.** A transaction throws `SQLException A`; rollback throws `SQLException B`; `Connection.close()` throws `SQLException C`. Design a flow preserving A as the primary error and B/C in `getSuppressed()`. Why is logging only C insufficient?

**Exercise 6 — Framework lifecycle.** An application uses a container-provided `DataSource` that already has a bean destroy step. Explain why adding a shutdown hook casting `DataSource` to call `close()` is inappropriate, and state how to integrate draining into the official lifecycle.

## 19. Pre-Deployment Checklist

1. [ ] Identified who creates and owns the pool versus who only borrows `Connection`s?
2. [ ] Every `Connection`, `PreparedStatement`, and `ResultSet` closed via `try-with-resources` within task scope?
3. [ ] Ingress, queue consumers, and schedulers stopped before draining?
4. [ ] In-flight counter includes tasks waiting to borrow, not only active connections?
5. [ ] Overall timeout/deadline configured, never waiting indefinitely?
6. [ ] Exactly one lifecycle owner invokes the pool shutdown API exactly once?
7. [ ] If framework/container owns `DataSource`, DAOs/services never close the pool themselves?
8. [ ] Transactions have explicit `commit()/rollback()`; never relying on `close()` to auto-rollback?
9. [ ] For indeterminate `commit()` outcomes, idempotency keys and reconciliation paths exist?
10. [ ] Verified how the pool handles active connections when shutdown times out?
11. [ ] Accounted for ordering among shutdown hooks, lifecycle callbacks, SIGTERM, and orchestrator grace periods?
12. [ ] Logs/metrics collected for in-flight work, active/idle/pending, duration, timeouts, and shutdown outcomes?
13. [ ] Concurrency tests using latches and integration tests with real pools/drivers exist?
14. [ ] Client pool shutdown is not confused with shutting down the DB server?

**Graceful pool shutdown** is an application-wide protocol, not just a single `close()` call. With JDBC, the reliable sequence is **stop generating new work → wait for running transactions to finish with bounds → return all logical connections → close owned pools → exit process**. When time runs out or DB connectivity fails, no shutdown guarantees in-flight writes rolled back: systems still need parameterized SQL, explicit transactions, idempotency, monitoring, and reconciliation for safe restarts.
