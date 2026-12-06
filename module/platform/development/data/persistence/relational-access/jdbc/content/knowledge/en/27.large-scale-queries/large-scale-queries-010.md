# Canceling Reads and Closing Resources When the Caller Stops Early

A **JDBC** query can return hundreds of thousands or millions of rows. Java applications normally iterate over a `ResultSet` and process row by row instead of loading everything into a `List`. But what happens when a user closes a report download page, an HTTP client disconnects, a task needs only the first 100 rows, or a processor detects invalid data at row 7?

Without upfront design, the read loop can continue to the end of the result set, holding onto a pooled `Connection`, `PreparedStatement`, server-side cursor, memory buffers, and network resources. Under high load, abandoned reads can exhaust the connection pool even though no caller is waiting anymore. Conversely, if another thread arbitrarily closes a connection currently in use by a JDBC thread, errors can leak into active transactions and leave `commit()` outcomes indeterminate.

This lesson belongs to the **Large-scale Queries** chapter of the **JDBC** module. The goal is to establish **clear resource ownership, early-stop paths, and controlled cancellation** via `DataSource`, `Connection`, `PreparedStatement`, and `ResultSet`; distinguish loop exit from `Statement.cancel()`; combine timeouts and cancel signals; prevent connection leaks; preserve primary exceptions; and test scenarios where callers stop needing data.

## 1. Three distinct "early stop" scenarios

Not every stop request calls for the same API.

| Scenario | Example | Right goal | Primary tool |
| --- | --- | --- | --- |
| **Normal consumption stop** | Only the first matching row is needed, or the caller wants at most 100 rows | Exit the loop and release cursor/statement/connection | `break` or `return` **inside** `try-with-resources` |
| **External cancellation request** | HTTP client disconnects while the worker is still reading | Signal the worker to stop and, if blocked in JDBC, ask the driver to cancel the command | Cancellation signal + `Statement.cancel()` (if supported) + cleanup |
| **Deadline exceeded or fault** | Query runs too long, network stalls, request times out | Bound wait time and free resources as soon as possible | `setQueryTimeout()`, deadlines, cancel, appropriate network/driver timeouts |

**Do not call `cancel()` mechanically on every `break`.** An intentional read stop may only need to close the `ResultSet`; `cancel()` is meant for requesting cancellation of an executing or blocked statement, and drivers may respond with a SQL error. At the same time, **never assume `ResultSet.close()` immediately aborts a query running on the server**: cancellation behavior and latency depend on the DB and driver.

## 2. Resource lifecycle when traversing a large result set

JDBC resources form an ownership chain:

```text
DataSource / connection pool
  └─ borrow Connection
       └─ create PreparedStatement
            └─ execute and obtain ResultSet
                 └─ iterate row by row
                      └─ finish / early stop / error / cancel request

Close in reverse order:
ResultSet.close() -> PreparedStatement.close() -> Connection.close()
```

For pooled connections, `Connection.close()` normally **returns the logical connection to the pool** rather than shutting down the pool. Closing `PreparedStatement` usually closes its active `ResultSet`, yet declaring **each resource** in `try-with-resources` makes ownership explicit and ensures cleanup on failure paths.

Distinguishing the operations:

| Operation | Primary effect | What NOT to infer |
| --- | --- | --- |
| `break` / `return` | Exits the Java loop | Automatically closes cursors/connections without a resource-management scope |
| `ResultSet.close()` | Releases JDBC resources tied to the result set | Guarantees all server-side DB work stopped instantly |
| `Statement.close()` | Closes the statement and its associated result sets | A portable way to cancel a statement running in another thread |
| `Connection.close()` | Ends the caller's logical connection lifecycle | Guarantees uncommitted transactions roll back identically across all pools/drivers |
| `Statement.cancel()` | Requests canceling statement execution, when supported by driver/DB | Guarantees instant abort, rolled-back transactions, or reusable statement state |
| `Thread.interrupt()` | Sets the Java thread's interrupt flag | Guarantees a blocked JDBC driver stops immediately |
| `Statement.setQueryTimeout(seconds)` | Sets a statement execution time limit per driver capability | An absolute deadline covering the entire streaming/serialization pass |

Key rule: **the thread owning the lifecycle must exit the `try-with-resources` scope**. A thread receiving a cancel signal may invoke `cancel()` on an active statement as a targeted JDBC mechanism, yet should not arbitrarily read or close the `ResultSet` on the worker's behalf without a verified synchronization/ownership protocol.

## 3. Baseline pattern: stopping at row N and auto-closing resources

Example finding up to 100 orders whose `id` exceeds a threshold. Use `?` parameters instead of concatenating input into SQL:

```sql
CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    amount NUMERIC(18, 2) NOT NULL,
    status VARCHAR(24) NOT NULL
);
```

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class LimitedOrderReader {
    private LimitedOrderReader() {}

    public record OrderSummary(
            long id, long customerId, BigDecimal amount) {}

    @FunctionalInterface
    public interface OrderVisitor {
        // true: keep reading; false: enough data received.
        boolean accept(OrderSummary order);
    }

    public static long readUntilStopped(
            DataSource source,
            long afterId,
            int maxRows,
            OrderVisitor visitor) throws SQLException {

        if (maxRows <= 0) {
            throw new IllegalArgumentException("maxRows must be > 0");
        }
        String sql = """
                SELECT id, customer_id, amount
                FROM orders
                WHERE id > ?
                ORDER BY id
                """;

        try (Connection con = source.getConnection();
             PreparedStatement ps = con.prepareStatement(
                     sql,
                     ResultSet.TYPE_FORWARD_ONLY,
                     ResultSet.CONCUR_READ_ONLY)) {

            ps.setLong(1, afterId);
            ps.setFetchSize(256);    // Hint, not a streaming guarantee.
            ps.setQueryTimeout(30);  // Seconds, driver/DB dependent.

            try (ResultSet rs = ps.executeQuery()) {
                long consumed = 0;
                while (consumed < maxRows && rs.next()) {
                    OrderSummary row = new OrderSummary(
                            rs.getLong("id"),
                            rs.getLong("customer_id"),
                            rs.getBigDecimal("amount"));
                    consumed++;
                    if (!visitor.accept(row)) {
                        break;
                    }
                }
                return consumed;
            }
        }
    }
}
```

Callers can use it as:

```java
long count = LimitedOrderReader.readUntilStopped(
        dataSource, 0L, 100, order -> {
            System.out.println(order.id() + ": " + order.amount());
            return order.amount().signum() >= 0;
        });
```

**Why is this pattern safer than returning `ResultSet`?**

1. `ResultSet`, `PreparedStatement`, and `Connection` are all declared in `try-with-resources`.
2. When `visitor` returns `false` or `maxRows` is reached, `break`/`return` still runs cleanup for all resources.
3. If the mapper/callback throws `RuntimeException` or a getter throws `SQLException`, cleanup still executes; any secondary `close()` exception is attached by Java via `getSuppressed()` when a primary exception exists.
4. `OrderSummary` is a JDBC-detached Java record; the callback never holds onto `ResultSet` or the connection after returning.
5. `PreparedStatement` projects only needed columns and specifies `ORDER BY id` for predictable output.

**Limitation:** this stops consumption at the Java layer; the driver may already have prefetched or buffered many rows prior to `break`. `setFetchSize(256)` is only a hint, not a guarantee of fetching exactly 256 rows per trip or holding only 256 rows in RAM. When the caller knows upfront it only needs 100 rows, add **`LIMIT ?`/`FETCH FIRST ... ROWS ONLY` per DB syntax** to bound work on the server.

The code also assumes the callback is **synchronous and short-lived**. Never retain JDBC-backed references in `OrderSummary` outside scope, never launch async jobs reusing `ResultSet`, and avoid slow HTTP calls or heavy computation inside the callback while holding the connection.

## 4. Push limits down to SQL instead of stopping only in Java loops

Compare two queries:

```sql
-- Java layer stops on its own after 100 rows:
SELECT id, customer_id, amount
FROM orders
WHERE id > ?
ORDER BY id;

-- PostgreSQL/MySQL, DB knows the limit upfront:
SELECT id, customer_id, amount
FROM orders
WHERE id > ?
ORDER BY id
LIMIT ?;
```

Limiting in SQL lets the database choose a suitable execution plan and cuts data transferred to the client. Not every DB supports `LIMIT`; SQL standard uses `FETCH FIRST` depending on version/support, while SQL Server uses `TOP` or `OFFSET ... FETCH`. Pick your vendor's syntax and **supply the limit via a bind parameter where the driver allows**.

For large datasets, prefer **keyset pagination** across multiple turns:

```sql
SELECT id, customer_id, amount
FROM orders
WHERE id > ?
ORDER BY id
LIMIT ?;
```

After successfully processing a page, save `lastProcessedId` as the starting mark for the next page. This avoids skipping millions of records like large `OFFSET`s, subject to these requirements:

- `id` must be a unique, immutable, properly indexed sort key; for multi-column sorts, checkpoints must store **all** ordering columns.
- Save checkpoints **only after the corresponding processing unit finishes**. If emails were sent or external systems updated before checkpointing, ensure idempotency to avoid duplicate effects.
- Rows inserted, updated, or deleted between pages can alter the scanned set relative to the initial snapshot; pick isolation/snapshots per business needs.
- When the caller stops early, close the current page's `ResultSet` before returning, even if unread pages remain.

For "does any matching row exist?" checks, rather than fetching rows and calling `break`, consider `SELECT EXISTS(...)` or a single-row query. The best early stop is **not asking the server to produce excess results in the first place**.

## 5. When is `Statement.cancel()` actually needed?

`Statement.cancel()` is the JDBC API to **request canceling an executing SQL statement** if supported by the driver and DB. By JDBC design, one thread can call `cancel()` on a statement currently executing in another thread. This is an intentional exception to the general rule against concurrent access to JDBC objects.

Real-world situations:

- A worker is blocked in `ps.executeQuery()` on a heavy query when the caller cancels the request.
- A worker is blocked in `rs.next()` while the driver fetches more data and the client disconnects.
- A job exceeds its deadline and cannot wait solely for the Java loop to poll a cancellation flag.

However, `cancel()` is a **request**, not a confirmation that the database has halted all work:

- The driver may not support it, throwing `SQLFeatureNotSupportedException` or another `SQLException`.
- The cancel command may arrive **after the query has finished**, or too early before execution starts.
- The running query may throw a SQL error, often with vendor-specific SQLState/error codes; never assume identical error codes across drivers.
- After cancellation, the statement/transaction may no longer be in a clean state; evaluate the connection and roll back when needed.
- A cancel signal does not prove write transactions rolled back or an earlier `commit()` failed.

Separate the flow cleanly:

```text
Caller stops needing data
   |
   +-- Set "stop requested" flag for worker
   |
   +-- If a statement is active:
   |      call Statement.cancel() (best effort)
   |
   +-- Worker observes stop flag / cancel error
          |
          +-- Exit try-with-resources scope
                 -> close ResultSet
                 -> close PreparedStatement
                 -> close Connection
```

**Never** close the shared `Connection` from another thread solely upon a cancel signal unless your system uses an explicit abort protocol supported by the pool and driver. The canceling thread should only request cancellation; the worker remains responsible for closing the resources it owns.

## 6. Example: cancellation signal from another thread

The pattern below separates the **stop flag** from the **active statement**. It uses `AtomicBoolean` for the stop signal and `AtomicReference<Statement>` so the canceler can issue `Statement.cancel()`.

```java
import java.sql.SQLException;
import java.sql.Statement;
import java.util.concurrent.CancellationException;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicReference;

public final class JdbcStopSignal {
    private final AtomicBoolean requested = new AtomicBoolean();
    private final AtomicReference<Statement> active = new AtomicReference<>();
    private final AtomicReference<SQLException> cancelFailure =
            new AtomicReference<>();

    // Safe to call from an HTTP disconnect or timeout thread.
    public void requestStop() {
        requested.set(true);
        Statement statement = active.get();
        if (statement != null) {
            attemptCancel(statement);
        }
    }

    // Worker registers its own Statement before executeQuery().
    public void attach(Statement statement) {
        active.set(statement);
        if (requested.get()) {
            attemptCancel(statement);
        }
    }

    // Worker clears reference before leaving scope / closing Statement.
    public void detach(Statement statement) {
        active.compareAndSet(statement, null);
    }

    public void throwIfStopped() {
        if (requested.get()) {
            CancellationException cancelled =
                    new CancellationException("Caller stopped reading");
            SQLException extra = cancelFailure.get();
            if (extra != null) {
                cancelled.addSuppressed(extra);
            }
            throw cancelled;
        }
    }

    public SQLException cancelFailure() {
        return cancelFailure.get();
    }

    private void attemptCancel(Statement statement) {
        try {
            statement.cancel();
        } catch (SQLException failure) {
            // Do not throw SQLException on the signaling thread.
            // Keep it for logging/monitoring in the coordinator layer.
            cancelFailure.compareAndSet(null, failure);
        }
    }
}
```

Integrating it with the read loop:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public static long scanUntilCancelled(
        DataSource source,
        long afterId,
        JdbcStopSignal stop,
        java.util.function.LongConsumer consumeId) throws SQLException {

    String sql = "SELECT id FROM orders WHERE id > ? ORDER BY id";
    try (Connection con = source.getConnection();
         PreparedStatement ps = con.prepareStatement(
                 sql,
                 ResultSet.TYPE_FORWARD_ONLY,
                 ResultSet.CONCUR_READ_ONLY)) {

        ps.setLong(1, afterId);
        ps.setFetchSize(256);
        ps.setQueryTimeout(30);

        stop.attach(ps);
        try {
            stop.throwIfStopped();
            try (ResultSet rs = ps.executeQuery()) {
                long rows = 0;
                while (true) {
                    stop.throwIfStopped();
                    if (!rs.next()) {
                        break;
                    }
                    stop.throwIfStopped();
                    consumeId.accept(rs.getLong("id"));
                    rows++;
                }
                return rows;
            }
        } finally {
            stop.detach(ps);
        }
    }
}
```

`scanUntilCancelled(...)` is an example method placed inside a class with matching imports; `JdbcStopSignal stop` is the shared instance on which the coordinator calls `requestStop()`. `LongConsumer` runs synchronously; if the callback performs long I/O, it needs its own stop or timeout path. Never pass `ResultSet` or `PreparedStatement` into the callback.

### Why does code still need timeouts?

`stop.throwIfStopped()` only runs when the Java thread **returns** from `executeQuery()` or `rs.next()`. If the JDBC driver is blocked waiting on network/DB and ignores `cancel()`, the loop cannot check the flag promptly. `setQueryTimeout(30)` adds another safety layer, though **whether it covers subsequent fetches in `rs.next()` depends on the driver**; therefore configure appropriate socket/network timeouts per driver/DB docs and overall request deadlines.

The sample also has an **unavoidable race with `AtomicReference` alone**: cancel may arrive right before `executeQuery()` starts, when `cancel()` had nothing running to abort yet, allowing the query to execute. Systems requiring strict deadlines must combine driver timeouts, deadlines, and connection-eviction policies when cancellation fails; never describe this pattern as an instantaneous hard-abort guarantee.

If `cancel()` runs right as `Statement` closes, the implementation may throw `SQLException`; the code captures it for diagnostics rather than treating it as proof the query failed. `cancelFailure()` is secondary info: if the query throws a primary `SQLException`, preserve the primary failure and attach/log secondary cancel failures where helpful.

## 7. Thread interrupts, Future cancellation, and HTTP disconnects

Common cancellation signals in Java include:

- `Thread.currentThread().isInterrupted()` or `Thread.interrupted()`: Java thread interrupt state.
- `Future.cancel(true)`: requests task cancellation and may interrupt the running thread.
- Request-cancellation callbacks from HTTP frameworks, gRPC, or reactive subscribers.
- Elapsed deadlines measured against an application monotonic clock/timeout.

**None of these automatically equals `Statement.cancel()`.** Many JDBC drivers do not guarantee that interrupting a thread blocked in socket I/O immediately aborts SQL. With `CompletableFuture`, `cancel(true)` also cannot be relied upon to interrupt the underlying JDBC thread.

Typical architecture:

1. When a request begins, create a **cancellation context** owning a stop flag and, where appropriate, a temporary reference to the active statement.
2. The worker polls the flag at sensible points before/between fetches.
3. When the framework reports disconnect/cancel, its callback calls `requestStop()` rather than leaving a connection held for an abandoned request.
4. If blocked, the callback requests `Statement.cancel()`; once unblocked, the worker closes `ResultSet`, `Statement`, and `Connection`.
5. Deadlines and driver policies protect against cases where `cancel()` has no effect; monitor connection release latency.

Never leave an unmonitored thread running indefinitely for an abandoned request. For streaming APIs, **stopping network writes** and **stopping DB reads** must be wired together: closing the output stream does not stop the JDBC thread unless coordinated via a stop signal.

## 8. Timeouts: query, network, and deadlines are not the same thing

JDBC offers several wait limits:

| Limit | API or config location | Scope and limitations |
| --- | --- | --- |
| Query timeout | `Statement.setQueryTimeout(int seconds)` | Driver-enforced statement execution limit; does not by default cover all fetches/serialization |
| Network timeout | `Connection.setNetworkTimeout(Executor, int milliseconds)` | Limits network I/O waits per driver contract; may mark the connection unusable afterward |
| Connection borrow timeout | Pool config, e.g., `connectionTimeout` | Wait time to acquire a connection, **does not** limit SQL runtime |
| Socket/read timeout | Driver/vendor properties | Can sever stalled network reads; check docs and failure modes |
| Overall deadline | Request/job framework and application | Covers borrowing connection, running SQL, fetching, processing, and responding |

Under JDBC, `setQueryTimeout(0)` means **no time limit**; avoid accidentally setting `0` when long queries must be capped. Depending on the driver, `SQLTimeoutException` or another `SQLException` may be thrown. `Connection.setNetworkTimeout(...)` requires a suitable `Executor` and driver support; never alter it carelessly on a pooled connection without considering pool state resets.

**No single timeout guarantees "once the deadline expires, all resources are instantly freed."** If the DB loses network connectivity mid-fetch, account for socket settings, pool validation, and alerting paths. Also distinguish timeouts **before DML runs** from timeouts happening after a write statement or `commit()` may already have succeeded.

## 9. Choosing fetchSize and understanding driver streaming limits

`PreparedStatement.setFetchSize(n)` is a **hint** letting the driver tune how rows are retrieved; it does not mean the ResultSet holds at most `n` rows in memory. Some drivers buffer results; some use server-side cursors; some require special configuration.

For example, with **PostgreSQL JDBC**, a server-side cursor setup typically needs `autoCommit=false`, matching result set types, and `fetchSize > 0`. This snippet **only illustrates settings to consider**, not complete production transaction code:

```java
Connection con = dataSource.getConnection();
con.setAutoCommit(false);
PreparedStatement ps = con.prepareStatement(
        "SELECT id FROM orders ORDER BY id",
        ResultSet.TYPE_FORWARD_ONLY,
        ResultSet.CONCUR_READ_ONLY);
ps.setFetchSize(500);
ResultSet rs = ps.executeQuery();
// Iterate data, close rs and ps, then end transaction properly
// with commit/rollback, restore autoCommit if needed,
// and finally close connection.
```

**This snippet is intentionally pseudocode about configuration, not a copy-paste template**: it lacks `try-with-resources` and cleanup branches. Never deploy it verbatim in production. On real pooled connections, manage transactions, rollback, and state restoration safely even when callbacks stop early or throw. Other drivers/DBs do not share the same `autoCommit=false` requirement.

Guidance:

- If results are small or bounded by SQL `LIMIT`, a normal query with `try-with-resources` may suffice.
- If results are huge and must be read completely, verify true streaming on the **deployed driver and DB**, measuring memory, round trips, server cursors, and connection hold time.
- If callers frequently stop early, prefer SQL limits, keyset pagination, or cursors supporting early close; never rely on fetch size as a cancellation mechanism.
- If holding long read transactions, check isolation levels, snapshot retention, MVCC resources, locks, and connection pool pressure.

When a read query sets `autoCommit=false` solely for streaming, an early stop must still **end the transaction** cleanly rather than closing `ResultSet` and leaving a dangling transaction. If rollback fails, never blindly toggle `autoCommit(true)` lest pending work be implicitly committed.

## 10. Reading BLOBs/CLOBs or large streams: closing every layer

Reading a row with a large column (BLOB/CLOB) can open an `InputStream`/`Reader` alongside `ResultSet`. Example:

```java
import java.io.InputStream;
import java.io.OutputStream;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;

public static void copyAttachment(
        DataSource source, long attachmentId, OutputStream out)
        throws Exception {

    String sql = "SELECT content FROM attachments WHERE id = ?";
    try (Connection con = source.getConnection();
         PreparedStatement ps = con.prepareStatement(sql)) {
        ps.setLong(1, attachmentId);

        try (ResultSet rs = ps.executeQuery()) {
            if (!rs.next()) {
                return;
            }
            try (InputStream input = rs.getBinaryStream("content")) {
                if (input == null) {
                    return; // content column is SQL NULL.
                }
                byte[] buffer = new byte[8192];
                for (int read; (read = input.read(buffer)) >= 0; ) {
                    if (read > 0) {
                        out.write(buffer, 0, read);
                    }
                }
            }
        }
    }
}
```

Here `DataSource` imports `javax.sql.DataSource`, and `out` is **caller-owned** so the helper does not close `out`. If the caller closes an HTTP socket, `out.write(...)` throws `IOException`; `try-with-resources` still closes `InputStream`, `ResultSet`, `PreparedStatement`, and `Connection` in order.

Some drivers keep column streams valid only while the cursor remains on the current row. Never call `rs.next()` or close `rs` before finishing the row's stream. For multi-gigabyte streams, never call `getBytes()` when memory cannot hold the whole payload.

This pattern handles **cleanup on output error**, without active cancellation of a blocked `input.read(...)`. For network streaming APIs, combine request cancellation, timeouts, and driver policies as above. Never spawn another thread to call `close()` on an input/ResultSet while the worker is reading unless the driver documents safe concurrent behavior.

## 11. Avoiding the trap of returning Stream or Iterable wrapping ResultSet

A seemingly convenient API:

```java
// Anti-pattern: leaking a JDBC cursor outside its ownership scope.
public ResultSet findMany() throws SQLException {
    Connection con = dataSource.getConnection();
    PreparedStatement ps = con.prepareStatement("SELECT ...");
    return ps.executeQuery();
}
```

The caller receives only `ResultSet` without knowing it must close `PreparedStatement` and `Connection`. When the caller stops early, the connection can remain leased forever. Returning an `Iterator<T>` or `Stream<T>` backed by `ResultSet` carries the exact same hazard.

Example:

```java
Stream<Order> orders = repository.streamOrders();
orders.limit(10).forEach(this::consume);
// No guarantee a terminal operation calls close() automatically.
```

Java `Stream` has `onClose(...)` and implements `AutoCloseable`, yet **terminal operations such as `findFirst()` and `limit(...).forEach(...)` do not invoke `close()` automatically**. If you truly return a Stream, the repository API must attach a close handler releasing **ResultSet → Statement → Connection**, define behavior when unconsumed, and require callers to write:

```java
try (Stream<Order> orders = repository.streamOrders()) {
    orders.limit(10).forEach(this::consume);
} // Invokes Stream.close() to trigger the close handler.
```

Callers can still forget to close it. For general business code, **scoped callbacks like `withRows(visitor)`** or methods returning bounded DTOs/`List`s as in section 3 carry far less risk because JDBC lifetimes stay inside one scope.

If streaming into an HTTP response, clarify who calls close when the response fails or the client disconnects. Never attach `onClose` assuming the framework automatically triggers it on every abort path; verify the contract and write integration tests.

## 12. Primary exceptions vs. cleanup failures: never lose the root cause

Suppose `rs.next()` hits a network error (`SQLException A`), then exiting scope causes `rs.close()` to throw `SQLException B` and `con.close()` to throw `SQLException C`. With `try-with-resources`, **A is preserved as the primary exception**, while B and C appear in `A.getSuppressed()`.

```text
rs.next()                 -> SQLException A (primary failure)
ResultSet.close()         -> SQLException B
PreparedStatement.close() -> succeeds or adds suppressed failure
Connection.close()        -> SQLException C

Caller receives A
  ├─ suppressed: B
  └─ suppressed: C
```

Never write manual `finally` blocks calling `close()` where a cleanup error overwrites the original failure:

```java
// Avoid:
try {
    readRows();
} finally {
    connection.close(); // A new SQLException can mask the read failure.
}
```

If `cancel()` throws `SQLException`, distinguish secondary cancel errors from primary SQL failures. Never rewrite every `SQLException` after a stop signal into a generic "canceled" error while discarding `cause`, `SQLState`, and `vendor error code`. That hides real connection drops or DB faults.

Logging example:

```java
import java.sql.SQLException;
import java.util.logging.Level;
import java.util.logging.Logger;

public static void logReadFailure(
        Logger logger, SQLException failure) {
    logger.log(Level.WARNING,
            "JDBC read failed; state=" + failure.getSQLState()
            + ", vendorCode=" + failure.getErrorCode(),
            failure);
    for (SQLException next = failure.getNextException();
         next != null; next = next.getNextException()) {
        logger.log(Level.WARNING,
                "Additional JDBC error, state=" + next.getSQLState(),
                next);
    }
}
```

Logging a throwable typically captures stack trace, cause, and suppressed exceptions; `getNextException()` is the chained SQL error list to inspect when present. Never log user data, file payloads, tokens, or connection-string passwords. For normal caller-requested stops, you need not log severe errors like a DB outage, though metrics for "cancel requested," "cancel failed," and connection release latency remain valuable.

## 13. What if a transaction is open when canceling a read?

Even a read-only query may sit inside an `autoCommit=false` transaction:

- Closing `ResultSet` **does not end the transaction**. The transaction may still retain snapshots/locks or await commit/rollback.
- If the read-only transaction was opened purely to stream, early stopping must end the transaction per design (typically `rollback()` or controlled `commit()`), restore connection state, and return it to the pool.
- If earlier writes exist in the same transaction, stopping a read **does not automatically permit committing** those writes; the transaction owner must decide whether to roll back the entire unit of work.
- Canceling a statement can put the transaction into an aborted state depending on the DB (for instance, certain errors in PostgreSQL prevent running further commands before rollback).
- If `rollback()` fails, the connection may be unsafe; never blindly call `setAutoCommit(true)` since toggling auto-commit can commit pending changes under the JDBC contract.

**Conceptual transaction-management outline, not a template that ignores errors:**

```text
borrow Connection
read oldAutoCommit
setAutoCommit(false)
try:
    execute query, consume rows
    if caller stopped early: stop reading
    close ResultSet + PreparedStatement
    finish read transaction (commit/rollback per contract)
catch failure:
    rollback if transaction started
    if rollback fails: attach suppressed, evict connection if needed
finally:
    restore connection state only when transaction ended safely
    close Connection (return to pool if safe)
```

For long report exports, **short pages/transactions** are usually safer and easier to operate than holding one read transaction for tens of minutes. Balance isolation levels and checkpoints against DB pressure.

**Never equate** `cancel()` on a `SELECT` with canceling an order-creation or money-transfer API. If a caller stops after `commit()` has been sent and the app loses the response, data state may be indeterminate; use idempotency and reconciliation before retrying.

## 14. Backpressure: if the consumer is slow, the producer must slow down

When pushing rows from a `ResultSet` to an HTTP stream or queue, two rates interact:

1. **Producer:** DB/driver supplying rows via `rs.next()`.
2. **Consumer:** client receiving, serializing, or storing each row.

If the producer outpaces the consumer and the app puts rows into an unbounded queue, millions of DTOs can fill memory even with a small JDBC fetch size.

```mermaid
flowchart LR
    DB[(Database)] --> RS[ResultSet]
    RS --> MAP[Map one row]
    MAP --> B[Bounded buffer]
    B --> OUT[HTTP / consumer]
    OUT -. Cancel .-> STOP[Stop flag]
    STOP -. Request cancel .-> RS
```

Ways to manage this:

- Iterate synchronously as "read one row → serialize/send → read next row"; when output stalls, reading pauses naturally or halts if unwanted.
- If using an async queue, use a **bounded capacity** with cancellation-aware put/get operations; never use unbounded queues.
- Check the stop signal before the next fetch and after returning from blocking I/O.
- Set deadlines and release connections on client disconnect; never keep DB cursors open waiting indefinitely on users.
- When only part of the data is needed, prefer SQL limits/keyset pagination to avoid generating wasted work.

In reactive frameworks, wrapping JDBC in `Flux`/`Publisher` does not turn synchronous JDBC drivers into non-blocking I/O. When offloading to a worker pool, explicitly wire cancel signals to stop the JDBC loop and assign resource-cleanup ownership. Never run blocking JDBC I/O arbitrarily on an HTTP framework's event loop.

## 15. What to monitor to detect abandoned reads

A pooled system should track at least:

| Metric / log | Meaning |
| --- | --- |
| `jdbc_read_started`, `jdbc_read_finished` | Queries starting and completing full lifecycles |
| `jdbc_read_rows_consumed` | Rows actually processed, **not** rows scanned by DB |
| `jdbc_read_stop_early` | Caller stopped needing data before exhaustion |
| `jdbc_cancel_requested` / `jdbc_cancel_failed` | Cancel frequency and cancel-call errors |
| `jdbc_read_close_duration_ms` | Time spent closing `ResultSet`/`Statement`/`Connection` |
| `jdbc_read_total_duration_ms` | Total borrow + query + fetch + processing duration |
| Pool active / idle / pending | Connections currently leased, idle, and waiting |
| Connection usage duration | Whether connections stay held long after callers stopped |
| DB active queries / open cursors | Whether server queries keep running after request cancel |
| SQLState/vendor code | Distinguishes timeouts, cancellations, disconnects, and query errors |

If "caller canceled" metrics spike while active pool connections stay high, workers may be blocked in `next()`, adapters may not forward cancellation, callbacks may fail to exit, or connections may be leaking. Inspect thread/stack dumps, active DB queries (with proper authorization), open cursors, and connection hold durations.

Never deduce from "HTTP response closed" that JDBC already freed its resources. Both lifecycles must be **explicitly linked via stop signals and cleanup**.

## 16. Anti-patterns to avoid

| Anti-pattern | Consequence | Alternative |
| --- | --- | --- |
| Returning `rs` from repository and forgetting statement/connection | Unclear close ownership, pool leaks | Scoped callback or `Stream` requiring `close` |
| `break` out of loop without `try-with-resources` | Cursors/connections stay open | Properly close ResultSet, Statement, Connection |
| Caller disconnects while worker keeps running `while (rs.next())` | Wastes DB/network, exhausts pool | Wire caller cancellation into worker |
| Relying solely on `Future.cancel(true)` to stop JDBC | Interrupts may not abort blocking SQL | Combine `Statement.cancel()`, timeouts, and cleanup |
| Calling `Connection.close()` from cancel-receiving thread | Races with thread using connection | Signal stop and call `Statement.cancel()` when supported |
| Treating `cancel()` as synchronous and guaranteed | Leaves resources active past deadlines | Timeouts/monitors, handle cancel failures and driver rules |
| Treating `setFetchSize(100)` as loading at most 100 rows | Driver may buffer everything | SQL `LIMIT`, keyset, streaming verification |
| Loading millions of rows into `List` then filtering 10 | OOM, wasted work | Filter/limit in SQL or process row by row |
| `Stream.limit(10)` without closing JDBC-backed Stream | Terminal ops do not call `close()` | `try (Stream<T> ... )` or scoped API |
| Launching async callback and exiting JDBC scope | Async tasks touch closed resources | Process synchronously in scope or manage explicit lifetimes |
| `SELECT *` with unused large BLOBs | Transfers unnecessary data | Project needed columns, stream within scope |
| Closing ResultSet and assuming transaction ended | Snapshots/locks stay held | Finish commit/rollback per policy |
| Retrying DML blindly after `cancel()` | Duplicate writes or weird transaction state | Classify errors, idempotency/reconciliation |
| Swallowing `SQLException` during reads and returning empty list | Masks DB failure as "no data" | Propagate primary failure, preserve suppressed cleanup |
| Unbounded queue bridging JDBC to HTTP stream | Producer blows memory when consumer lags | Backpressure/bounded queue and cancellation |

## 17. Testing early stops and concurrency failures

Test at two levels: **unit tests** for close/signaling protocols, and **integration tests** against a real driver, pool, and DB to confirm `cancel`, streaming, transactions, and connection release.

### 17.1. Unit test matrix

| Scenario | Expected outcome |
| --- | --- |
| Empty query | `rs.next() == false`, all resources closed |
| Visitor returns false at row 7 | Only 7 rows passed to visitor; ResultSet/Statement/Connection closed |
| `maxRows = 100` when DB has more | Callback invoked at most 100 times; connection released |
| Visitor throws `RuntimeException A` | A is primary exception; all resources closed |
| `rs.next()` throws `SQLException A`, `rs.close()` throws B | Caller receives A with B in suppressed |
| `Connection.close()` throws C while handling A | A remains primary exception, C suppressed |
| Caller sends stop **before** attaching statement | Worker sees flag and never executes SQL |
| Caller sends stop while `executeQuery()` blocks | `cancel()` requested; worker closes resources on exit |
| Caller sends stop while waiting in `rs.next()` | Stops iterating after signal; fallback timeout present |
| `Statement.cancel()` throws `SQLException` | Error captured/logged without masking primary SQL cause |
| Caller sends stop right as statement closes | No crash or double-close chaos; race error captured |
| Output callback throws `IOException` | InputStream/ResultSet/Statement/Connection still close |
| Early stop mid-BLOB stream | Closes input stream before closing ResultSet |
| Stop after operation completed | Never corrupts resources reused by another request |

With mock/fake JDBC objects, count `close()` invocations and coordinate blocking points using `CountDownLatch`. **Never use `Thread.sleep()` to fake thread ordering**; cancel-vs-close races are flaky unless tests synchronize deterministically.

### 17.2. Integration test matrix

| Scenario | What to verify |
| --- | --- |
| Query returns huge rows, visitor stops at row 10 | Pool active count returns to baseline after method exits |
| Long query canceled from another thread | How driver responds, error code, whether DB halts query |
| `next()` must fetch additional batches from server | Whether cancel and timeouts take effect mid-fetch |
| Server-side cursor read with `fetchSize > 0` | Actual memory, round trips, `autoCommit`, cursor, and transaction |
| Network drop mid-read | No leak, SQLState classification, pool evicts broken connection |
| HTTP client disconnects mid-stream | Response stops and JDBC worker finishes within deadline |
| Cancel arrives after statement already finished | Never cancels a statement reused by another request |
| Closing BLOB stream mid-transfer | Driver releases cursor/connection without hanging |
| Read-transaction rollback fails | Primary/suppressed errors preserved; unsafe connection not reused |
| Large result with SQL `LIMIT` and keyset | No excess data fetched; checkpoints do not skip/duplicate per policy |

Measure **time from caller stop signal until pool active drops**; timing how fast `requestStop()` returns is not enough. Tests simulating dropped connections or canceling long queries must run against test DB environments without disrupting production.

## 18. Practice exercises

**Exercise 1 — Stop after N rows.** Write a method using `DataSource` and `PreparedStatement` reading `orders` in ascending `id` order. Have the visitor return `false` at row 25. Using fake JDBC or an integration test, confirm all three resources close even if the visitor throws.

**Exercise 2 — HTTP disconnect.** An endpoint streams millions of transactions to a client. Design wiring from the disconnect event into `JdbcStopSignal` and the read worker. Explain why `Future.cancel(true)` alone is insufficient.

**Exercise 3 — Fix a leaky API.** A repository returns `Stream<Order>` wrapping a `ResultSet`; the caller invokes `findFirst()` without closing the stream. Rewrite it as a callback API or `try-with-resources` with a close handler, explaining who owns resources.

**Exercise 4 — Query timeout and fetch size.** Test `setFetchSize(500)` and `setQueryTimeout(15)` on a real driver. Measure differences between timeouts during `executeQuery()` versus mid-fetch `rs.next()`; document actual support limits rather than guessing.

**Exercise 5 — Large file streaming.** Write a method using `getBinaryStream` to copy a BLOB to an `OutputStream`. Have a simulated output throw `IOException` after 1 MiB. Verify the stream, result set, statement, and connection all close.

**Exercise 6 — Read transaction.** With PostgreSQL JDBC and server-side cursors, explain why certain streaming setups require `autoCommit=false`; design cleanup when callers stop early so no dangling transaction returns to the pool.

**Exercise 7 — Cancel vs. close race.** Write a two-thread test where one thread reads while the other sends cancel right as the statement closes. List all valid outcomes (cancel takes effect, query already finished, cancel fails on closed statement) and how the code preserves the primary SQL error.

## 19. Implementation checklist

- [ ] Is data bounded in SQL upfront (`LIMIT`/pagination) when requirements are known rather than scanning everything?
- [ ] Are `ResultSet`, `PreparedStatement`, and `Connection` managed with `try-with-resources` in proper scope?
- [ ] When callers stop early, do `break`/`return` paths cleanly run resource cleanup?
- [ ] Are ResultSets/Connections never returned outside closed scopes or handed to async tasks?
- [ ] Are cancellation signals wired to the worker, especially on HTTP client disconnects?
- [ ] Is `Statement.cancel()` used where needed and supported, without treating it as guaranteed?
- [ ] Are query timeouts, network/driver timeouts, and overall deadlines properly set?
- [ ] Does the worker avoid relying solely on `Thread.interrupt()` to abort blocking JDBC calls?
- [ ] Is `setFetchSize()` treated as a hint, with real streaming verified on the target DB/driver?
- [ ] Are BLOBs/CLOBs streamed within row/ResultSet lifecycles and closed in proper order?
- [ ] If returning `Stream`, do callers use `try-with-resources` backed by full resource-closing handlers?
- [ ] Are read-connection transactions ended explicitly, never returned dangling to the pool?
- [ ] Are primary SQL exceptions preserved without secondary close/cancel/rollback errors masking root causes?
- [ ] Are metrics collected for cancellations, early stops, connection release time, and active DB queries?
- [ ] Do integration tests cover cancellation in `executeQuery()`, `rs.next()`, BLOBs, and DB/network faults?

In **JDBC**, **stopping data consumption** and **canceling active SQL work** are related yet distinct actions. `break`/`return` inside `try-with-resources` handles intentional read termination; `Statement.cancel()`, timeouts, and caller signals handle blocked execution; and `ResultSet.close()`, `PreparedStatement.close()`, and `Connection.close()` complete resource lifecycles. Designing all three upfront lets applications handle large-scale queries without holding connections hostage once callers leave.
