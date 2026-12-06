# Coordinating Java 21 Virtual Threads With Practical JDBC Connection Limits

## Learning Objectives

**Virtual threads** were standardized in **Java 21**, enabling synchronous thread-per-task code without dedicating a separate OS thread to every waiting task. For applications accessing databases via **JDBC**, this is an advantage when many requests wait on I/O. However, one thing remains unchanged: **virtual threads do not create extra physical connections that the database can serve**.

If a service uses `Executors.newVirtualThreadPerTaskExecutor()` to run thousands of queries concurrently, tasks still have to obtain a `Connection` from a `DataSource`. A connection pool only lends out the configured number of connections, and the DBMS still has its own session, memory, CPU, lock, and resource limits. Without appropriate concurrency limits and backpressure, an application can turn a “thread shortage” problem into “thousands of virtual threads waiting for connections,” timeouts, and database overload.

This lesson in the **Connection Pooling** chapter explains how to coordinate Java 21 virtual threads with JDBC pools in applications using `PreparedStatement`, `ResultSet`, CRUD, and transactions.

After this lesson, you will be able to:

- Distinguish the count of **virtual threads**, **borrowed connections**, **physical connections**, and **running database queries**.
- Estimate pool limits from DBMS connection budgets, instance counts, and connection hold times.
- Use `Executors.newVirtualThreadPerTaskExecutor()` alongside mechanisms that **limit waiting/executing tasks**, rather than spawning unbounded queries.
- Open, use, and return `Connection` in the right scope, instead of sharing connections across virtual threads.
- Understand the role of timeouts, task cancellation, thread pinning, JFR, and connection pool metrics.
- Pick configuration values via benchmarks on the real DBMS/driver instead of assuming “more threads means faster.”

## 1. A Virtual Thread Is Not a JDBC Connection

Imagine an API receiving 2,000 concurrent requests, each wanting to run a SQL query. With Java 21, the application can spawn 2,000 virtual threads at far lower cost than creating 2,000 platform threads. Yet if the pool only has 12 physical connections:

- At any given moment, at most around **12 tasks** can be borrowing a connection from **that pool**.
- Remaining tasks will **wait in the pool's connection acquisition mechanism**, be rejected, or time out.
- The database **does not** automatically gain execution capacity just because Java has more virtual threads.
- If a task holds its connection after querying to call HTTP, wait on users, or do slow data processing, it still occupies a slot in the pool.

```mermaid
flowchart LR
    A["2,000 requests / virtual threads"] --> B["Limit DB tasks / backpressure"]
    B --> C["JDBC DataSource / connection pool"]
    C --> D1["Connection 1"]
    C --> D2["Connection 2"]
    C --> D3["... Connection 12"]
    D1 --> E["DBMS: CPU, I/O, locks, session limits"]
    D2 --> E
    D3 --> E
```

**Rule:** virtual threads are a way to **schedule work on the JVM side**; connections are **finite resources on the JDBC/DBMS side**. These two layers must be bounded and measured separately.

### 1.1. Quantities Easy to Confuse

| Quantity | Meaning | Scales Automatically With Virtual Threads? |
| --- | --- | --- |
| **Live virtual threads** | Java tasks currently running or waiting | Can grow very large |
| **Platform/carrier threads** | OS threads executing virtual threads while *mounted* | Does not scale 1:1 with virtual threads |
| **Pool maximum size** | Connections the pool allows maintaining/issuing within that pool | **No** |
| **Active/borrowed connections** | Connections currently lent out and not yet returned | Bounded by pool and DB state |
| **Waiting connection requests** | `getConnection()` calls waiting on the pool | Can grow if input is unbounded |
| **Active DB sessions / queries** | Sessions and SQL statements currently processed by the DBMS | Depends on DBMS, config, and workload |
| **Open transactions** | Transaction scopes not yet committed/rolled back | Can grow when tasks hold connections long |

A pool can maintain idle connections, so **physical connection count** does not always equal **active connection count**. A single connection can also execute multiple sequential SQL statements, and a transaction can span multiple statements. Do not treat these metrics as the same quantity.

## 2. Why Are Virtual Threads Still Useful With JDBC?

JDBC provides synchronous APIs: `DataSource.getConnection()`, `PreparedStatement.executeQuery()`, `ResultSet.next()`, or `Connection.commit()` can block the calling thread while waiting. Virtual threads enable an easy-to-read “one thread per request/task” model that can use thread resources more efficiently when the waiting portion **is appropriately supported by the runtime/driver**.

Synchronous service example:

```java
public OrderSummary findOne(DataSource dataSource, long orderId)
        throws SQLException {
    String sql = "SELECT id, status FROM orders WHERE id = ?";

    try (Connection connection = dataSource.getConnection();
         PreparedStatement ps = connection.prepareStatement(sql)) {
        ps.setLong(1, orderId);

        try (ResultSet rs = ps.executeQuery()) {
            if (!rs.next()) {
                throw new SQLException("Order not found");
            }
            return new OrderSummary(
                rs.getLong("id"),
                rs.getString("status")
            );
        }
    }
}

public record OrderSummary(long id, String status) {}
```

This is an illustrative snippet inside a Java class with the corresponding JDBC and `DataSource` imports. When invoked from a virtual thread, the code **still uses the exact standard JDBC APIs**, without needing to rewrite SQL into asynchronous APIs.

Still, you cannot assume **every operation of every JDBC driver unmounts virtual threads while waiting**. Native code or synchronization constructs causing *pinning* can hold carrier threads during blocking. Actual benefits must be measured on the exact JDK, driver, and DBMS.

**You do not create virtual threads to speed up a single SQL query.** The main benefit lies in handling many tasks with wait time without dedicating an OS platform thread to each task, while SQL runtime still depends on the database and query.

## 3. Do Not Grow Pools Into the Thousands Just Because Virtual Threads Are Cheap

A physical connection to the DBMS has its own cost: session, server-side memory, network protocol, statements/cursors, transaction state, and potentially database thread/process resources. Over-growing a pool can:

- Cause more DBMS context switching and CPU/I/O contention.
- Increase concurrent transactions, deadlocks, or lock waits.
- Exhaust allowed server connections, affecting other applications.
- Submit more simultaneous queries than can be processed, degrading p95/p99 latency.
- Increase memory pressure on both application and DBMS sides.
- Cascade failures when multiple instances simultaneously ramp up connections or retries.

### 3.1. Calculating the System-Wide Connection Budget

Suppose the DBMS allows at most **80 connections**, yet you must reserve **20 connections** for administration, migration tools, and other applications. The service runs **5 concurrent instances**.

A preliminary per-instance limit, if dividing all remaining capacity evenly, is:

\[
P_{\max,\text{instance}}
\le
\left\lfloor
\frac{C_{\text{DB}} - C_{\text{reserve}}}
     {N_{\text{instances}}}
\right\rfloor
\]

\[
P_{\max,\text{instance}}
\le
\left\lfloor\frac{80-20}{5}\right\rfloor=12
\]

**12 is only this example's connection-budget ceiling, not the optimal pool size.** The DBMS may hit CPU/I/O limits well before reaching 80 sessions; benchmark and consider choosing a smaller pool.

In real calculations, also include:

- Replicas/instances during **peak** auto-scaling, not just the count running at inspection time.
- Other pools in the same application (read/write, per-tenant, batch jobs).
- Connections used by background workers, migrations, health checks, or other applications.
- Connections reserved for failover and administrative services.
- Limits of a proxy or database connection broker if architecture includes an intermediary tier.

A service with 5 replicas, each setting pool `maximum=30`, can create **up to 150 connections** for that group alone, even though the application only sees “30” in one configuration file.

### 3.2. Connection Hold Time Affects Pool Demand

An initial estimate uses Little's Law:

\[
L \approx \lambda \times W
\]

Where:

- `L`: **average borrowed connections** for the workload under consideration.
- `λ`: rate of connection borrows (borrows/second), not necessarily equal to HTTP requests.
- `W`: time a connection is held from borrow to return (seconds).

As a hypothetical example, suppose a service generates **120 connection borrows/second** with an average hold time of **60 ms**:

\[
L \approx 120 \times 0.060 = 7.2
\]

The result suggests an **average** demand of about 7.2 borrowed connections. It does **not** mean a pool size of 8 is guaranteed enough for peak load, nor does it directly reflect p95 latency, bursts, lock waits, or long transactions. Use this number to form a hypothesis, then measure representative load and keep headroom inside the DBMS budget.

**Improving connection hold time is usually better than growing pools endlessly.** For example, do not hold a `Connection` while calling an external HTTP service or waiting to write a large response to a client.

## 4. Limiting Concurrency at Two Layers: Tasks and Connections

When an application uses virtual threads, distinguish at least two limits:

1. **In-flight task limit**: how many tasks can concurrently wait for or perform DB access.
2. **Physical connection limit**: connection pool configuration and actual DBMS limits.

For instance, `maxInFlight = 24` and max pool size `12` means at most 24 tasks from this workflow are waiting or running, of which **at most 12 tasks** hold connections from that pool if no other resource shares it. The remaining tasks wait for connections. This is not advice that every system needs a 2:1 ratio; measure connection acquisition wait and tune accordingly.

```mermaid
flowchart TD
    A["Potentially huge work source"] --> B{"In-flight slot available?"}
    B -->|Yes| C["Submit task onto virtual thread"]
    B -->|No| D["Wait for completion / reject / backpressure"]
    C --> E["dataSource.getConnection()"]
    E --> F{"Pool has connection?"}
    F -->|Yes| G["PreparedStatement + ResultSet"]
    F -->|No| H["Wait up to pool timeout"]
    G --> I["Close Connection, release slot"]
    H --> I
    I --> B
```

**Pool size is not an ingress request-limiting mechanism.** A pool can protect the database by keeping connection counts under a ceiling, yet thousands of virtual threads can still pile up in the pool queue and time out en masse. Limit waiting tasks before sending them to acquire connections, especially with batch jobs or event consumers that can generate work rapidly.

### 4.1. Three Ways to Implement Backpressure

| Approach | Where Placed | Benefit | Notes |
| --- | --- | --- | --- |
| **Bound in-flight tasks** | Batch orchestrator, worker, or event consumer | Avoids spawning thousands of tasks waiting on DB | Must handle completion, errors, and cancellation |
| **Semaphore guarding DB section** | Before `getConnection()` in service | Limits contention for a specific workload class | If every request still spawns a virtual thread before the semaphore, request queues still need bounds |
| **Admission/rate limiting** | HTTP ingress, message consumer, job scheduler | Rejects or defers early under overload | Return reasonable retry signals; do not lose messages |

These limiting layers complement the pool; they **do not replace** the pool. Using a local semaphore in a single instance also does not enforce a cluster-wide limit across multiple replicas; system-wide connection budgets must still be summed.

## 5. Java 21 Example: Virtual Threads With Bounded DB Tasks

Here is a complete example processing a list of order IDs. Each task acquires a `Connection` from `DataSource`, queries with `PreparedStatement`, reads `ResultSet`, and returns the connection immediately afterward.

The coordinator uses `Executors.newVirtualThreadPerTaskExecutor()`, **but does not submit unboundedly**. It permits at most `maxInFlight` uncollected tasks concurrently via `ExecutorCompletionService`.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;
import java.util.concurrent.CompletionService;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorCompletionService;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import javax.sql.DataSource;

public final class VirtualThreadOrderReader {
    public record OrderView(long id, String status) {}

    public static void process(Iterable<Long> orderIds,
                               DataSource dataSource,
                               int maxInFlight)
            throws InterruptedException, ExecutionException {
        Objects.requireNonNull(orderIds, "orderIds");
        Objects.requireNonNull(dataSource, "dataSource");

        if (maxInFlight <= 0) {
            throw new IllegalArgumentException(
                "maxInFlight must be a positive integer"
            );
        }

        // Java 21: each submitted task gets its own virtual thread.
        try (ExecutorService executor =
                 Executors.newVirtualThreadPerTaskExecutor()) {

            CompletionService<OrderView> completed =
                new ExecutorCompletionService<>(executor);
            int inFlight = 0;

            try {
                for (Long boxedId : orderIds) {
                    long orderId = Objects.requireNonNull(boxedId);

                    // Throttle producer when enough uncollected tasks are active.
                    if (inFlight == maxInFlight) {
                        consume(completed.take().get());
                        inFlight--;
                    }

                    completed.submit(() -> loadOne(dataSource, orderId));
                    inFlight++;
                }

                while (inFlight > 0) {
                    consume(completed.take().get());
                    inFlight--;
                }
            } catch (InterruptedException | ExecutionException
                     | RuntimeException error) {
                // Signal cancellation to running tasks; JDBC may not
                // stop immediately upon interrupt.
                executor.shutdownNow();
                throw error;
            }
        }
    }

    private static OrderView loadOne(DataSource dataSource, long orderId)
            throws SQLException {
        String sql = """
            SELECT id, status
              FROM orders
             WHERE id = ?
            """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setLong(1, orderId);

            // Not all drivers enforce timeout identically.
            ps.setQueryTimeout(10);

            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    throw new SQLException(
                        "Order not found id=" + orderId
                    );
                }
                return new OrderView(
                    rs.getLong("id"),
                    rs.getString("status")
                );
            }
        }
    }

    private static void consume(OrderView view) {
        // Illustrative output only; real systems should forward to
        // a resource-bounded sink/handler.
        System.out.println(view.id() + ": " + view.status());
    }
}
```

Assume the `orders` table already exists with `id` and `status` columns; `DataSource` is a **preconfigured JDBC pool** outside the example. `ExecutorCompletionService` returns results in **completion order**, not guaranteed input ID order.

### 5.1. Why Doesn't the Example Create One Future for Every Row?

An unsafe implementation iterates over 1 million IDs, calls `executor.submit(...)` 1 million times, and only afterward iterates the `Future` list. Even though each virtual thread is relatively lightweight, you would still create:

- 1 million tasks and result/future tracking objects.
- Huge numbers of threads waiting on `getConnection()`.
- Heap pressure, virtual thread stack memory, and mass timeouts/logs.
- Huge queues with no clear priority or cancellation policy.

The example uses `maxInFlight` to cap unfinished tasks held at one time. On reaching the threshold, the coordinator **waits for one completed result** before submitting more. That also avoids accumulating a `Future` list proportional to the entire input source.

**Capping unfinished tasks** does not automatically optimize parallel query count. Pick the value based on pool size, query type, DB speed, connection hold time, and p95 targets.

### 5.2. Why Use try-with-resources?

Each task acquires its own connection:

```text
Virtual thread N
  -> dataSource.getConnection()
  -> prepareStatement(...)
  -> executeQuery()
  -> read ResultSet / build DTO
  -> ResultSet.close()
  -> PreparedStatement.close()
  -> Connection.close()  (usually returns to pool)
```

**Do not** pass the same `Connection` object to multiple virtual threads running SQL concurrently. A JDBC connection holds transaction state, `autoCommit`, warnings, and statement resources; concurrent use on the same connection is not thread-safe by default. Pools let many tasks **borrow separate connections** and return them upon completion.

If a business operation has multiple SQL statements requiring atomicity, **one task** owns **one connection** and controls `commit()/rollback()` in the same scope. Never split two halves of a local transaction across two virtual threads that each borrow a separate connection and expect them to share the same transaction.

### 5.3. Risks and Limitations of the Example

- SQL errors inside the callable are wrapped in `ExecutionException` by `Future.get()`. Callers must inspect `getCause()` to classify `SQLException`, rather than just logging the wrapper message.
- `shutdownNow()` sends cancellation/interrupt signals. It **does not guarantee** queries running on the DBMS are canceled or connections return immediately.
- `ExecutorService.close()` in Java 21 waits for the executor to terminate per its semantics. If a JDBC call is stuck and the driver ignores interruption, waiting can still drag on. You need pool, query, network, and end-to-end application deadlines.
- `setQueryTimeout(10)` may ask the driver to bound **statement execution**, not total connection wait time. Support and precision depend on the driver.
- `consume(...)` in the example prints to stdout; real systems must bound memory and speed of the data sink. DB tasks must not hold connections while waiting on slow sinks.
- Tasks that have already committed DML **are not automatically reverted** if another task fails. The example is read-only; for writes, decide transactions/chunks/idempotency separately.

## 6. Using a Semaphore When Each HTTP Request Is a Virtual Thread

In Java 21 applications, the HTTP framework may already spawn a virtual thread per request. You do not need to open another executor inside each request just to call JDBC. Instead, you can use a **shared Semaphore in the service** to limit tasks entering the database section.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.SQLTransientConnectionException;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import javax.sql.DataSource;

public final class LimitedOrderLookup {
    private final DataSource dataSource;
    private final Semaphore dbSlots;

    public LimitedOrderLookup(DataSource dataSource, int maxDbOperations) {
        if (maxDbOperations <= 0) {
            throw new IllegalArgumentException("maxDbOperations must be positive");
        }
        this.dataSource = java.util.Objects.requireNonNull(dataSource);
        this.dbSlots = new Semaphore(maxDbOperations);
    }

    public String findStatus(long orderId)
            throws SQLException, InterruptedException {

        // Limit permit wait: do not queue indefinitely.
        if (!dbSlots.tryAcquire(2, TimeUnit.SECONDS)) {
            throw new SQLTransientConnectionException(
                "DB service overloaded; unable to acquire processing slot"
            );
        }

        try {
            String sql = "SELECT status FROM orders WHERE id = ?";

            try (Connection c = dataSource.getConnection();
                 PreparedStatement ps = c.prepareStatement(sql)) {
                ps.setLong(1, orderId);
                ps.setQueryTimeout(10);

                try (ResultSet rs = ps.executeQuery()) {
                    return rs.next() ? rs.getString("status") : null;
                }
            }
        } finally {
            dbSlots.release();
        }
    }
}
```

Notable points:

- `tryAcquire(timeout)` has a bounded wait. On expiration, the application **rejects/defers** the operation instead of waiting indefinitely.
- The permit is released only after `Connection.close()` inside `try-with-resources` completes.
- If interrupted **while waiting on the semaphore**, `InterruptedException` propagates; the semaphore loses no permits because acquisition never succeeded.
- The semaphore only guards **this application layer**; the pool and DBMS remain independent limits.
- If hundreds of thousands of requests are still accepted and each has a virtual thread waiting on the semaphore, the system can still accumulate tasks. Add **admission control** at HTTP ingress or upstream orchestration.
- Choose `maxDbOperations` within the instance's DB work budget, accounting for other services sharing the pool. Do not automatically treat it as an obligatory copy of `maximumPoolSize`.

The example returns `null` when no row is found; real APIs should define clearly how to map this to HTTP 404 or `Optional<String>`. `SQLTransientConnectionException` here is an error type the application proactively throws to signal overload; **it does not guarantee the client may retry** if a write operation has an indeterminate outcome.

### Semaphores and Pools Can Both Form Queues

If a semaphore allows 40 tasks into the DB section while the pool only has 10 connections, 30 tasks may still wait on `getConnection()`. Two queues still exist: at the semaphore and inside the pool. When `connection acquisition p95` climbs, revisit permit counts, request limits, and connection hold times rather than simply raising timeouts.

## 7. Timeouts and Cancellation: Multiple Layers Needed, Not Just Future.cancel

In a JDBC request, time can pass across multiple stages:

```mermaid
flowchart LR
    A["Wait for admission / semaphore"] --> B["Wait for Connection from pool"]
    B --> C["Wait for DB to process SQL"]
    C --> D["Read ResultSet / transfer data"]
    D --> E["Close resources / commit"]
```

| Interval | Available Mechanism | Notes |
| --- | --- | --- |
| Waiting on semaphore | `tryAcquire(timeout, unit)` | Proactively rejects under overload |
| Waiting for pool connection | **Pool acquisition/connection timeout** | Usually a pool-specific config, not a uniform JDBC property |
| Statement execution | `Statement.setQueryTimeout(seconds)` | Driver-dependent; does not cover all steps |
| Driver network I/O | Driver socket/network timeouts; JDBC APIs like `setNetworkTimeout(...)` | Support, units, and effectiveness vary by DBMS/driver |
| Waiting on `Future` | `future.get(timeout, unit)` | Caller timeout does not prove the DB-side query stopped |
| Total request duration | API/service deadline and coordinated cancellation | Must align with upstream layer timeouts |

If a virtual thread is interrupted while waiting on the pool or reading data, driver/pool behavior varies. Some operations exit early; others do not. `Statement.cancel()` can help interrupt a query, though instant cancellation is not guaranteed on every DBMS. When a timeout happens, you still must close resources and evaluate whether the transaction remains valid.

Especially for **write** commands and `Connection.commit()`: if a network error occurs right at commit, the outcome may be **indeterminate**. Do not conclude that an interrupt or timeout means rollback succeeded; require idempotency and reconciliation with a stable request ID.

### 7.1. Do Not Use Timeouts as a Mechanism to Increase Throughput

Raising connection timeout from 2 seconds to 60 seconds can lower immediate errors while letting more requests sit in queues longer. If the pool is consistently saturated, evaluate slow SQL, long transactions, missing indexes, DB CPU, scaling needs, and pool configuration instead of just extending wait times.

## 8. Virtual Thread Pinning and JDBC Driver Impact

In Java 21, a virtual thread can normally **unmount** from its carrier when hitting supported blocking operations. However, it can become **pinned** when blocking in certain contexts, such as inside a `synchronized` block/method or native/foreign calls under Java 21 rules.

If a driver or library around JDBC holds a monitor and blocks for a long time while communicating with the database, the virtual thread can hold its carrier thread, reducing concurrency benefits. Still, **you must not claim every JDBC driver pins virtual threads**. Observe empirically.

### 8.1. Distinguishing Two Causes of Slowness

| Symptom | Typical Evidence | Action Direction |
| --- | --- | --- |
| Many virtual threads waiting on pool | Active connections near maximum, pending acquisition rising, pool timeouts | Optimize connection hold time, limit in-flight tasks, review pool/DB budget |
| Carriers pinned during blocking JDBC ops | JFR records `jdk.VirtualThreadPinned`, stack trace points to blocking/pinning site | Check driver/JDK, avoid holding monitors across long I/O, test appropriate versions |
| Database actually slow | DB-side query latency, lock waits, CPU/I/O rising | Optimize SQL, indexes, transactions, and schema |
| Slow caller/sink | Long connection hold time yet small SQL execution time | Move slow processing after returning the connection |
| Unbounded waiting work | Virtual thread count/heap climbing without pool active necessarily rising | Bounded task submission and admission control |

### 8.2. Observing Pinning on Java 21

Helpful options:

- **Java Flight Recorder (JFR)**: inspect `jdk.VirtualThreadPinned` events with stack traces alongside slow DB I/O windows. Events have a recording threshold, so **having no events does not completely prove zero pinning**.
- In Java 21 test environments, `-Djdk.tracePinnedThreads=full` can print stack traces when eligible pinning occurs. This is a diagnostic flag and should not be enabled unconditionally in production due to potential log noise.
- Cross-check with pool metrics: if active connections are capped at 8 while thousands of virtual threads wait, that is first an **admission/pool contention** issue; JFR then helps separate out pinning.
- Compare the same workload on the exact **JDK 21, driver version, and DBMS version**; avoid drawing conclusions from synthetic benchmarks using only `Thread.sleep()`.

You do not necessarily have to “convert every `synchronized` to `ReentrantLock`.” Only investigate monitors that genuinely exhibit long blocking or observable pinning; do not alter synchronization without evidence and testing.

## 9. Transactions and Connection Ownership in Virtual Threads

Virtual threads **do not change JDBC transaction rules**. With local transactions, a business scope requiring atomic SQL statements must share **one `Connection`**. Therefore:

- One virtual thread handling a business operation can borrow a connection, call `setAutoCommit(false)`, execute the required DML, and `commit()` or `rollback()` before returning the connection.
- Do not split “debit” to virtual thread A and “credit” to virtual thread B if each borrows its own connection, assuming `rollback()` in A cancels B.
- Do not store `Connection` in global variables or default `ThreadLocal`s per virtual thread. With huge virtual thread counts, holding connections for thread lifetimes can exhaust the pool and become hard to control.
- Do not let a service/repository toggle `autoCommit` or commit a connection managed by another layer.
- With connection pools, `close()` normally **returns the logical connection to the pool**, rather than closing the physical socket; check the pool's reset policy, open-transaction rollback, and session state handling.

### 9.1. Short Transaction Skeleton Example

```java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);
    try {
        // PreparedStatements for one business operation use this connection.
        updateFirstTable(connection);
        updateSecondTable(connection);
    } catch (SQLException | RuntimeException error) {
        try {
            connection.rollback();
        } catch (SQLException rollbackError) {
            error.addSuppressed(rollbackError);
        }
        throw error;
    }

    // Do not treat an error right at commit() as guaranteed proof of rollback.
    connection.commit();
}
```

This is an **illustrative fragment** assuming `updateFirstTable` and `updateSecondTable` exist and throw `SQLException` when needed. The `catch` boundary intentionally handles errors occurring **before commit**, whereas errors at `commit()` require evaluating indeterminate state. Cleanup/pool reset must follow the pool and driver contract.

**Do not place `setAutoCommit(true)` unconditionally in `finally`** when it is unknown whether the transaction ended safely, because switching from manual to auto-commit can commit pending changes.

### 9.2. Do Not Hold Connections During Non-DB Work

Unfavorable pattern:

```java
try (Connection connection = dataSource.getConnection()) {
    OrderView order = loadOrder(connection, id);
    remoteApiCall(order);       // May take several seconds.
    expensiveFormatting(order); // Does not need the DB.
}
```

If there is no reason to stay inside the same transaction, read data into DTOs and close the connection **before** calling external APIs or performing heavy formatting. For `ResultSet` streaming/LOBs or transactions requiring consistency, weigh the trade-off: you cannot close the connection before reading finishes, so spooling or another workflow may be needed.

At the same time, virtual threads do not make external HTTP calls automatically participate in a JDBC transaction; when coordinating multiple systems, use outbox, idempotency, or appropriate compensation.

## 10. Metrics to Monitor in Production

Instead of setting pool maximums mechanically from CPU counts or virtual thread counts, establish a measurement set:

| Metric | Question Answered |
| --- | --- |
| **Pool active/idle/max** | How many connections are borrowed, idle, or hitting the ceiling? |
| **Pending/awaiting connection** | How many tasks are waiting on the pool? |
| **Connection acquisition p50/p95/p99** | How long from requesting until receiving a connection? |
| **Connection usage/hold time** | How long do tasks hold connections; are they held across HTTP/CPU work? |
| **DB session count** | Are all replicas and other services approaching the DB budget? |
| **Query latency, locks, deadlocks** | Is the DBMS limited by SQL execution or data contention? |
| **Transaction duration and rollback rate** | Are there long transactions or frequent retries? |
| **Virtual thread count and JFR pinning** | Is task creation bounded, and is the runtime hitting pinning? |
| **Heap/GC and pending tasks** | Is queued work piling up in memory? |
| **Request error/timeout/retry rates** | Are users receiving errors and storming retries when the pool saturates? |

### 10.1. Distinguishing Pool Wait From Database Wait

Suppose request p95 climbs from 80 ms to 3 seconds. Looking solely at `executeQuery()` duration is insufficient. Measure separately:

```text
Request duration
  = admission / queue wait
  + waiting for pool to grant Connection
  + SQL execution and ResultSet reading
  + other work
  + resource/transaction closing cost
```

If `getConnection()` takes 2.5 seconds while the query is only 20 ms, prioritize checking pool contention, connection leaks, or connection hold times. If `getConnection()` is always fast while SQL is slow, increasing the pool can overload the DBMS further.

A **connection leak** here is usually a borrow that is not returned, not necessarily a Java socket leak. Many pools have detection tools for long-held connections; treat them as investigation hints, not absolute proof that code omitted `close()`.

## 11. Benchmarking Methodology and Choosing Configuration

A useful experiment keeps the DBMS/driver/JDK, schema, indexes, network latency, and query volume steady. You can explore multiple combinations instead of picking a number by gut feeling:

| Hypothetical Scenario | Pool Max/Instance | In-Flight DB Tasks | What to Measure |
| --- | ---: | ---: | --- |
| A | 8 | 8 | Baseline, minimal pool wait |
| B | 8 | 24 | Impact of queuing and bursts |
| C | 12 | 12 | Does a larger pool actually raise throughput? |
| D | 12 | 36 | Pool waits, timeouts, and memory under heavier task submission |
| E | 16 | 16 | Does it hit DB connection budget or lock contention? |

These numbers are **only hypothetical test candidates**; discard any config exceeding the cluster-wide connection budget upfront. You can benchmark both platform threads and virtual threads to understand thread-scheduling benefits; query/database results remain an independent factor.

### Measurement Steps

1. Confirm the DBMS's maximum budget, peak replica count, other pools, and reserved connections.
2. Identify read/write APIs/workloads, connection hold times, `ResultSet` sizes, and transaction frequencies.
3. Start with a relatively small pool within budget and set an appropriate in-flight limit.
4. Warm up, ramp load in steps, and measure across multiple runs; do not conclude from a single run.
5. Record **completed** throughput, p95/p99 response times, pool wait times, DBMS CPU/locks, and errors.
6. Compare as pool grows: does throughput scale proportionally, or do p95/lock waits merely worsen?
7. Check virtual-thread pinning with JFR if performance is unexpectedly low.
8. Pick a configuration with headroom for bursts and failover; retest when scaling replica counts.

Example interpretation: if raising the pool from 8 to 16 barely nudges throughput while database CPU and lock waits double, continuing to grow the pool **is not** the solution. Conversely, if SQL is light and pool waits are high while the DBMS has spare capacity, increasing the pool within budget may help.

## 12. Common Mistakes

| Mistake | Impact | Fix |
| --- | --- | --- |
| “Virtual threads are cheap, so set pool to 1,000 connections.” | DBMS runs out of sessions/CPU/RAM, heavy lock waits | Budget connections and load-test |
| Submitting every ID to a virtual-thread executor immediately | Queues/futures/virtual threads pile up, pool timeouts | Bound in-flight tasks and apply backpressure |
| Increasing only connection acquisition timeout | Masks overload, inflates tail latency | Measure pool wait/hold, throttle input |
| Creating one connection and sharing across hundreds of virtual threads | Transaction and connection state races | One task owns its own connection, returns promptly |
| Binding a connection to a virtual thread's `ThreadLocal` | Hard to return connection, ties up pool for task lifetime | Try-with-resources and short scopes |
| Holding connection across slow HTTP calls | Active pool saturates even with fast SQL | Move non-DB work after closing connection |
| Treating `future.cancel(true)` as having canceled SQL | Query may still run, transaction indeterminate | Driver cancel/timeouts and cleanup, reconciliation |
| Letting each virtual thread auto-grow pool size | Total connections exceed cluster-wide quota | Manage config centrally per replica |
| Never measuring pinning yet assuming JDBC is always nonblocking | May waste carrier threads on specific drivers | JFR, profiling per version |
| Reading huge row counts/LOBs while holding connection | Long connection hold time and large heap | Controlled streaming, pagination/spooling |
| Calling `commit()` in a separate virtual thread on another task's connection | Unclear transaction boundaries, broken concurrency | Single connection/transaction owner |
| Infinite retries when DB is busy | Causes retry storms and amplifies load | Bounded retries, backoff, and admission control |
| Benchmarking only one instance | Misses cluster-wide connection limits | Test full replica count, failover, and mixed workloads |

## 13. Practice Exercises

**Exercise 1 — Pool budget.** A DBMS has a 100-connection limit and must reserve 28 for other services/admin. A Java service runs at most 6 replicas. What is the per-replica pool ceiling if split evenly?

*Answer:* `floor((100 - 28) / 6) = 12` connections/replica. This is the **connection-budget ceiling**, not yet the optimal size.

**Exercise 2 — Virtual thread count.** A service has 5,000 live virtual threads and a max pool of 16. Can it simultaneously borrow 5,000 connections from that pool?

*Answer:* No; borrowed connections from the pool are bounded by pool configuration and pool/DBMS state. Many virtual threads will wait.

**Exercise 3 — Little's Law.** One instance generates 80 connection borrows/second with an average hold time of 75 ms. Estimate average borrowed connections?

*Answer:* `80 × 0.075 = 6`. Measure bursts, p95/p99, and DB CPU/locks to choose pool max.

**Exercise 4 — Bounded submission.** Why does using `newVirtualThreadPerTaskExecutor()` not mean you should immediately submit 1 million query tasks?

*Answer:* Physical connections remain finite, and tasks/futures/virtual-thread state/queues still consume resources. Limit in-flight work and process results incrementally.

**Exercise 5 — Timeouts.** A virtual thread calls `future.get(1, SECONDS)` and times out. Can you conclude the SQL on the DBMS side was canceled?

*Answer:* No. Caller timeout does not guarantee the JDBC statement or database transaction stopped.

**Exercise 6 — Pinning.** p95 jumps sharply, and JFR shows many `jdk.VirtualThreadPinned` events with stacks inside the driver. Next investigation steps?

*Hint:* Identify the blocking segment under a monitor/native call, compare JDK/driver versions, inspect carrier utilization and pool waits; only change synchronization mechanisms with evidence.

**Exercise 7 — Transactions.** A business operation involves two UPDATEs that must commit together. Should each UPDATE run on its own virtual thread, each calling `getConnection()`, and then one thread call `rollback()` on failure?

*Answer:* No. Two connections typically create two separate local transactions; rolling back one does not cancel the other. Use the same connection within one coordinated scope or an appropriate transaction manager.

## Conclusion

**Java 21 virtual threads improve scheduling of I/O-waiting tasks, but do not give the database extra connections or free SQL execution capacity.** With JDBC, maintain a clear boundary: virtual threads own tasks; `DataSource`/pools issue finite connections; the DBMS dictates physical limits and query costs. Compute pool max from the cluster-wide budget, bound **in-flight** DB work, return connections promptly with `try-with-resources`, enforce timeouts and overload rejection, and monitor acquisition waits, hold times, DB CPU/locks, and pinning on Java 21. When these limits and responsibilities are managed separately, virtual threads let Java applications keep a simple synchronous JDBC style while still protecting the database against heavy concurrent load.
