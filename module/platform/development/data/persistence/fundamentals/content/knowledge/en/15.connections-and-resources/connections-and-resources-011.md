# Bounding Data-Access Resource Sharing Across Threads

In the **Connections and Resources** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module, an important design question is: **which database-access objects can be safely shared across multiple Java threads, and which must remain confined to a single task or transaction?**

For example, a web application handles hundreds of concurrent requests. Requests can share a `DataSource` managing a connection pool, yet sharing a `Connection` running a transaction, a `PreparedStatement` holding mutable parameters, or a `ResultSet` iterating rows is dangerous. Consequences include hard-to-reproduce query bugs, mixed parameters across requests, committing each other's changes, exhausting connections, or returning inconsistent results.

In Java persistence, understanding resource ownership and concurrency boundaries helps you design repositories, govern transactions, handle connection errors, and optimize performance under real load. This lesson focuses on **JDBC**, connection pools, **JPA/Hibernate**, Spring, and asynchronous flows; driver- or framework-specific behaviors are noted where needed.

## 1. The Problem: Two Threads Using One Connection Simultaneously

Suppose a service stores a JDBC connection in a field on a singleton object:

```java
public final class UnsafeOrderService {
    private final Connection sharedConnection;

    public UnsafeOrderService(Connection connection) {
        this.sharedConnection = connection;
    }

    public void updateOrder(long orderId, String state) throws SQLException {
        String sql = "UPDATE orders SET status = ? WHERE id = ?";
        try (PreparedStatement ps = sharedConnection.prepareStatement(sql)) {
            ps.setString(1, state);
            ps.setLong(2, orderId);
            ps.executeUpdate();
        }
    }
}
```

If two HTTP requests invoke `updateOrder` concurrently, both use the exact same **database session**. Creating two distinct `PreparedStatement` instances does not create two independent transactions, because transaction state belongs to the `Connection`.

A risky execution schedule when `autoCommit=false`:

| Time | Thread A | Thread B | State |
| --- | --- | --- | --- |
| T1 | `UPDATE` order A | — | Same connection has uncommitted changes |
| T2 | — | `UPDATE` order B | Both changes may belong to the same transaction |
| T3 | — | `commit()` | B may commit **A's changes too** |
| T4 | A hits error, calls `rollback()` | — | Cannot undo what was already committed at T3 |

Exact behavior when multiple operations hit one `Connection` also depends on the driver, protocol, and concurrency mechanism. **Do not treat the schedule above as guaranteeing the driver lets commands run in parallel**; some drivers may serialize, block, or error. The core point stands: **synchronizing method calls on a single connection does not give each request an independent transaction**.

Even with `synchronized` preventing two threads from calling methods on the connection at the exact same instant, if Thread A starts a transaction and Thread B runs before A finishes, they still share transaction state. True isolation requires **a dedicated transaction context per unit of work**, usually via a pool-issued connection dedicated for the transaction scope.

## 2. Classifying Resources: How Widely Can They Be Shared?

There is no single rule saying "all database objects are thread-safe" across Java persistence. Distinguish resource-provider objects from objects holding **operational state**.

| Object / resource | Recommended sharing scope | Reason |
| --- | --- | --- |
| Pooled `DataSource` designed for concurrent access | **Shared** at application level | Manages connection borrows; built to serve multiple threads |
| JDBC `Connection` | **One owner at a time**, bound to task/transaction | Holds session state, `autoCommit`, isolation, and transaction |
| `Statement` / `PreparedStatement` / `CallableStatement` | **Do not share while in use** across threads | Holds mutable parameters, results, batch state, and execution state |
| `ResultSet` | **Do not share active cursor** across threads | Cursor position, lifecycle, and data tied to statement/connection |
| `DatabaseMetaData` / `ResultSetMetaData` | Evaluate per connection/result set lifecycle and driver contract | Do not assume thread-safety for objects referencing live resources |
| JPA `EntityManagerFactory` | Can be **shared**, usually singleton | Factory designed to create/supply persistence contexts |
| `EntityManager` or Hibernate `Session` | **One unit of work/transaction**, never concurrent across threads | Holds persistence context, first-level cache, dirty checking |
| Framework-managed Spring Data repository bean | Bean can be shared per standard config | Usually proxies/delegates to resources bound to the current transaction; does not make underlying entities/sessions thread-safe |
| Result objects copied to immutable DTOs | Safe to share if truly immutable | No longer holds open DB cursors or transactions |

**Note:** `DataSource` can only be safely shared according to its specific implementation contract; most mainstream connection pools are built for this. A custom `DataSource` with mutable state still needs thread-safety review. Conversely, never claim the JDBC API guarantees `Connection` and statements are thread-safe across all drivers.

### 2.1. Share the Factory, Confine the Session

Visualize the distinction as follows:

```mermaid
flowchart TB
    DS["DataSource / connection pool (shared)"]
    T1["Thread A: operation A"] --> C1["Connection A (borrowed separately)"]
    T2["Thread B: operation B"] --> C2["Connection B (borrowed separately)"]
    T3["Thread C: operation C"] --> C3["Connection C (borrowed separately)"]
    DS --> C1
    DS --> C2
    DS --> C3
    C1 --> S1["A's Statement + ResultSet"]
    C2 --> S2["B's Statement + ResultSet"]
    C3 --> S3["C's Statement + ResultSet"]
    C1 --> R1["close → return to pool"]
    C2 --> R2["close → return to pool"]
    C3 --> R3["close → return to pool"]
```

In this diagram, **threads do not need a permanent physical connection for life**. Thread A borrows a connection for one unit of work, finishes, and returns it to the pool; afterward, Thread B or C can borrow **that same physical connection** in a separate lease. The pool manages allocation and state cleanup per its contract.

## 3. Why Should Active `Connection` Objects Not Be Shared?

`Connection` holds state affecting every statement executed over it:

- **Transaction state:** `autoCommit`, uncommitted changes, `commit()`, `rollback()`, savepoints.
- **Isolation level:** `setTransactionIsolation(...)`; changes can alter read/write semantics of other statements on the same session.
- **Session state:** current schema, session variables, temporary tables, client or DB options.
- **Resource lifecycle:** associated statements/cursors, cancel commands, connection errors, and `close()` behavior.

If one thread toggles `autoCommit` or isolation, another thread sharing the connection is affected. If one thread closes the connection while another is reading a `ResultSet`, reads fail. Some drivers allow only one thread to communicate on a connection at a time; even if a driver supports multiplexed statements, **that does not equal multiple independent transactions**.

A subtle bug is storing a `Connection` inside a singleton repository:

```java
// Do not do this:
public final class CustomerRepository {
    private final Connection connection;

    public CustomerRepository(DataSource ds) throws SQLException {
        this.connection = ds.getConnection();
    }
}
```

This repository borrows one connection and keeps it indefinitely. It risks concurrent multi-threaded access, fails to return the connection to the pool between requests (costing a pool slot), and retains a dead reference if the network drops. **Store `DataSource` (or a connection-providing abstraction) rather than storing a long-lived connection.**

### 3.1. What Does `Connection.close()` Mean in a Pool?

With typical pools, calling `close()` on a **logical connection** returns the lease to the pool; it does not necessarily close the physical TCP socket. Pools usually have mechanisms to reset `autoCommit`, isolation, or rollback unfinished transactions, though exact behavior varies by implementation/config.

Applications must not rely on "the pool will automatically fix every mistake": the transaction owner should explicitly commit/rollback, close statements and result sets, and never hand a connection to another task to keep using after `close()`.

In environments with a transaction framework, manually opening and closing a connection outside the transaction manager can start a **different transaction** from the service's active transaction. Use connection-acquisition mechanisms compatible with your application's transaction manager.

## 4. `PreparedStatement` and `ResultSet`: Mutable Per-Call State

A `PreparedStatement` holds **bound parameters**, batch state, and execution state. If two threads mutate parameters on the same statement concurrently, one query may execute using values belonging to another request.

```java
// WRONG example if ps is shared across two threads.
void findOrder(PreparedStatement ps, long id) throws SQLException {
    ps.setLong(1, id);
    try (ResultSet rs = ps.executeQuery()) {
        // Read data ...
    }
}
```

Suppose A calls `setLong(1, 100)`, and B calls `setLong(1, 200)` before A calls `executeQuery()`. Depending on the driver, A might run with parameter `200`, throw an error, or hit unexpected execution behavior. Creating a `PreparedStatement` once to "save prepare calls" does not make it safe for concurrent sharing across requests.

`ResultSet` is likewise a **stateful cursor**:

```java
while (rs.next()) {
    long id = rs.getLong("id");
    // Cursor position changes on each call to next().
}
```

If one thread calls `rs.next()` while another calls `rs.getLong()`, there is no guarantee both are reading the same row. Furthermore, closing a statement typically closes its active result set; re-executing a statement can close its current result set per JDBC rules.

Therefore:

- Create `PreparedStatement` and `ResultSet` **inside the connection-usage scope**.
- Close `ResultSet` before or together with `PreparedStatement`, and only then return `Connection` when the caller owns that connection.
- **Never return a `ResultSet`, database-backed lazy `Stream`, or ORM entity with lazy associations** to code executing after the transaction/connection closes without proper lifecycle design.
- To pass data across threads, **materialize** results into DTOs holding no references to cursors/DB sessions, and control DTO immutability.

### 4.1. Is Statement Caching the Same as Sharing Statements?

Many drivers/pools support **prepared statement caching**. This is generally a mechanism reusing resources within a single connection or at the driver/server level per its contract; it does not mean application code should store a `static PreparedStatement` and hand it to every request.

Evaluate cache value against your real workload: number of distinct SQL shapes, connection counts, cache size, server memory, and prepare savings. Do not enable caching or set unbounded cache sizes just to reduce Java object allocations.

## 5. Safe JDBC Pattern: One Borrow Scope per Operation

A repository can share a `DataSource` while **borrowing and returning connections inside each unit of work**:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import javax.sql.DataSource;

public final class OrderReader {
    private final DataSource dataSource;

    public OrderReader(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public List<OrderSummary> findRecent(long customerId, int limit)
            throws SQLException {
        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException("limit out of range");
        }

        String sql = """
            SELECT id, status
            FROM orders
            WHERE customer_id = ?
            ORDER BY created_at DESC, id DESC
            LIMIT ?
            """;

        List<OrderSummary> rows = new ArrayList<>();
        try (Connection c = dataSource.getConnection();
             PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setLong(1, customerId);
            ps.setInt(2, limit);
            ps.setQueryTimeout(5); // Seconds; support and precision vary by driver.

            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) {
                    rows.add(new OrderSummary(
                        rs.getLong("id"),
                        rs.getString("status")
                    ));
                }
            }
        }
        return List.copyOf(rows); // Structurally unmodifiable list.
    }

    public record OrderSummary(long id, String status) {}
}
```

With this code, multiple threads **can call `findRecent` concurrently on the same `OrderReader`**, provided `DataSource` supports concurrent access. Each call borrows its own connection within scope and creates its own statement and result set. Local variables belong exclusively to each thread's invocation.

`List.copyOf` prevents structural list modification; in the example, `OrderSummary` is a record containing only `long` and `String`, so data passed across threads retains no DB connection or mutable state. For DTOs containing arrays, mutable collections, or JPA entities, evaluate immutability across the **entire object graph**.

`setQueryTimeout` adds one SQL execution bound under JDBC, yet never treat it as the total wait budget: **waiting to borrow a connection from the pool** happens prior to `prepareStatement()` and needs its own timeout in pool settings. Depending on the driver, query timeouts also have precision and statement-cancellation limitations.

### 5.1. Multiple Repositories in One Transaction Must Share Context

If an operation requires two atomic steps, the service must own the transaction boundary. In manual JDBC, both repositories **receive the same `Connection` from the service**, instead of each calling `getConnection()`:

```java
public void transfer(DataSource ds, long from, long to, long amount)
        throws SQLException {
    try (Connection c = ds.getConnection()) {
        if (!c.getAutoCommit()) {
            throw new SQLException("Expected fresh autoCommit=true");
        }
        c.setAutoCommit(false);

        try {
            accountRepository.debit(c, from, amount);
            accountRepository.credit(c, to, amount);
            c.commit();
        } catch (SQLException | RuntimeException failure) {
            try {
                c.rollback();
            } catch (SQLException rollbackFailure) {
                failure.addSuppressed(rollbackFailure);
            }
            throw failure;
        }
    }
}
```

This is illustrative code; `accountRepository` and `debit/credit` are implemented by the application, and `DataSource` is assumed to supply a connection with no open transaction. Production code needs balance checks, handling unknown commit status on network errors, idempotency, and pool reset policies.

Here, **sharing the connection is right because both repositories are invoked sequentially within one service-coordinated transaction**. Never extrapolate that to "we can pass that connection to two parallel workers." Local JDBC transactions share one context; if both steps must be atomic, keep them inside one transaction with SQL operations executed and coordinated sequentially.

## 6. Running Parallel Tasks: Each Task Borrows Its Own Connection

When independent tasks can execute in parallel, the standard pattern is to **share the pool**, letting each task borrow a connection only while it actually needs one:

```mermaid
flowchart LR
    A["Executor / 8 parallel tasks"] --> B1["Task 1"]
    A --> B2["Task 2"]
    A --> B3["Task 3"]
    P["DataSource pool capped at 4 connections"] --> B1
    P --> B2
    P --> B3
    B1 --> C1["Borrow, query, close"]
    B2 --> C2["Borrow, query, close"]
    B3 --> C3["Borrow, query, close"]
```

If 8 tasks run concurrently while the pool issues at most 4 connections, some tasks must **wait** for a resource. That is normal behavior to cap concurrent DB load, provided wait times are bounded and do not cause prolonged resource starvation.

Example processing multiple independent customers with `ExecutorService`:

```java
ExecutorService executor = Executors.newFixedThreadPool(4);
try {
    List<Future<List<OrderReader.OrderSummary>>> futures =
        new ArrayList<>();

    for (long customerId : customerIds) {
        futures.add(executor.submit(() ->
            orderReader.findRecent(customerId, 20)
        ));
    }

    for (Future<List<OrderReader.OrderSummary>> future : futures) {
        List<OrderReader.OrderSummary> result = future.get();
        consume(result); // Process DTOs, do not retain ResultSet.
    }
} finally {
    executor.shutdown();
}
```

In this example, `orderReader.findRecent(...)` borrows a connection **inside the task** and closes it before returning DTOs. `Future.get()` can throw `ExecutionException` wrapping task errors or `InterruptedException`; callers need timeout, cancellation, interrupt restoration, and lingering-task policies matching application needs. `shutdown()` stops new submissions yet **does not wait for running tasks to finish**; in long-lived services, executors are typically managed at the application lifecycle level with controlled shutdown rather than created per request.

**Never use this pattern to run two halves of the same atomic transaction.** Each task gets its own connection/transaction, with no single `commit()` ensuring all tasks succeed or rollback together. If business rules demand atomicity across multiple DB actions, redesign work boundaries or use an appropriate coordination mechanism.

### 6.1. `CompletableFuture` and Blocking Queries

A misleading pattern:

```java
CompletableFuture<Order> future =
    CompletableFuture.supplyAsync(() -> repository.findOrder(orderId));
```

`supplyAsync` does not automatically propagate the caller's transaction context. Without an explicit `Executor`, it typically uses the common fork-join pool, which is rarely suitable for running large volumes of **thread-blocking** JDBC queries. Use a bounded, dedicated executor for blocking workloads paired with an appropriately sized connection pool.

Offloading JDBC work to an executor frees the caller's thread from waiting directly, yet **does not turn JDBC into non-blocking database communication**. Tasks still wait to borrow connections, wait on the network, or wait on DB locks.

## 7. Transaction Boundaries and Spring: Context Is Typically Thread-Bound

In Spring using imperative transaction management, transaction context is usually **bound to the executing thread** via framework resource synchronization. A `@Transactional` service and properly configured repositories can share the same transaction on that thread:

```java
@Service
public class OrderService {
    private final OrderRepository orders;
    private final InventoryRepository inventory;

    public OrderService(OrderRepository orders, InventoryRepository inventory) {
        this.orders = orders;
        this.inventory = inventory;
    }

    @Transactional
    public void placeOrder(long productId, int qty) {
        int changed = inventory.decreaseIfAvailable(productId, qty);
        if (changed != 1) {
            throw new IllegalStateException("Insufficient stock");
        }
        orders.insert(productId, qty);
        // Both repositories join the Spring-coordinated transaction,
        // assuming configuration uses matching transaction manager/resources.
    }
}
```

Repository methods here are hypothetical APIs. With standard Spring JDBC or JPA configurations, the framework coordinates resources within the transaction; **repositories neither need nor should manually `commit` or `close` framework-managed connections**.

### 7.1. What Happens When Switching Threads Mid-Way?

A common mistake:

```java
@Transactional
public void placeOrder(long productId, int qty) {
    inventory.decreaseIfAvailable(productId, qty);

    CompletableFuture.runAsync(() -> {
        orderRepository.insert(productId, qty);
    });
    // Method returns; outer transaction may commit.
}
```

The `runAsync` task normally runs on a **different thread**. The caller's imperative transaction **does not automatically propagate to that thread**. Worse, `placeOrder()` can finish and commit before the async task even completes. Thus stock deduction and order insertion are no longer atomic.

Do not "fix" this by extracting the outer transaction's `Connection` or `EntityManager` and passing it straight to the task: those resources and transaction states are not built for concurrent two-thread usage. If both steps must commit together, execute them inside one clearly coordinated transaction; if asynchrony is required, design **two independent units of work** with consistency mechanisms such as an outbox, idempotency, or saga where appropriate.

Likewise, never assume `@Async`, scheduled tasks, callbacks, or event listeners automatically inherit the calling thread's transaction. Explicitly verify when the task runs, whether a new transaction opens, and how failures/retries affect other steps. With Spring proxy-based transactions, self-invocation can also bypass `@Transactional` or `@Async` interceptors when calls do not pass through the proxy.

### 7.2. Do Not Confuse with Reactive Transactions

In reactive applications, such as Spring WebFlux with R2DBC, transaction context can flow through the **reactive context**, not using imperative JDBC's thread-binding rules. Never apply JDBC `ThreadLocal` assumptions onto a reactive pipeline, nor pass a JDBC `Connection` into a reactive stream pretending it is non-blocking.

## 8. `EntityManager`, Hibernate `Session`, and Persistence Context

With JPA/Hibernate, the critical stateful resource is not only the JDBC `Connection`: `EntityManager`/`Session` also maintains the **persistence context** (first-level cache), tracking managed entities, dirty checking, flushing, and transaction lifecycles.

```java
// Do not create one EntityManager and share it for concurrent multi-thread writes:
EntityManager sharedEntityManager = entityManagerFactory.createEntityManager();

// Thread A and B both call sharedEntityManager.find/persist/flush...
```

An `EntityManager` must never be assumed thread-safe. Two threads mutating managed entities concurrently can corrupt dirty checking, mix first-level cache state, or fail on `flush`. Hibernate `Session` is similarly designed as a scoped unit of work, **not a shared session across concurrent requests**.

Conversely, `EntityManagerFactory` is designed to be shared and produce `EntityManager` instances in appropriate scopes. In Spring/JPA, a field injected with `@PersistenceContext` is usually a **Spring-managed proxy**: the proxy routes calls to the `EntityManager` matching the current transaction. Multiple beans calling through the proxy does not mean a single **actual `EntityManager`** should be passed across threads.

| Object | Appropriate usage |
| --- | --- |
| `EntityManagerFactory` | Managed at app lifecycle, shared to create/provide `EntityManager` |
| Actual `EntityManager` | Used within one unit of work/transaction; closed when app-created |
| Spring shared `EntityManager` proxy | Safe to inject into beans as supported by framework; each thread/transaction gets its proper context |
| Managed JPA entity | Mutable, may hold lazy associations, bound to context; not automatically safe across threads |
| Immutable DTO/projection | Suitable for passing across threads after all needed data is fetched |

### 8.1. Lazy Loading and Sharing Data After a Transaction

Suppose a controller fetches an entity and passes it to another task:

```java
Order order = orderRepository.findById(id).orElseThrow();
CompletableFuture.runAsync(() -> {
    // May access lazy collection after EntityManager closed,
    // causing LazyInitializationException or unsafe state access.
    process(order.getItems());
});
```

Do not assume because `order` is an ordinary Java object it is decoupled from the database. An entity can hold proxies and lazy collections; accessing them after the transaction closes can fail, while accessing them from multiple threads while the context is open can be unsafe.

Instead, fetch a projection/DTO containing all required data **within the owning thread's transaction**, then pass immutable DTOs:

```java
public record OrderItemView(long productId, int quantity) {}
public record OrderView(long id, List<OrderItemView> items) {
    public OrderView {
        items = List.copyOf(items);
    }
}
```

These records are part of a DTO design; ensure `OrderItemView` and nested fields contain no mutable/lazy state either. `List.copyOf` protects list structure, not automatically making mutable elements immutable.

## 9. Virtual Threads Do Not Make Connections Infinite

Java 21 made **virtual threads** production-ready, enabling many blocking-style tasks with typically lower thread-management cost than platform threads across many I/O workloads. However:

- Virtual threads **do not create additional physical DB connections**. Each running JDBC transaction still needs a connection per pool contract.
- If 10,000 virtual threads access the DB concurrently while the pool allows only 20 connections, most tasks will **wait to check out**; DB throughput does not magically scale 500x.
- Never borrow a connection and hold it while a task waits on external APIs, user input, or long sleeps; the connection pool remains a scarce resource.
- Never use `ThreadLocal<Connection>` as a connection cache living for the thread's lifetime. With frequently spawned virtual threads, that causes leaks/prolonged holds and makes transaction management and cleanup uncontrollable.
- Certain drivers, native calls, or synchronized blocks may incur different overheads under virtual threads; benchmark and monitor on your actual JDK/driver rather than assuming every JDBC call scales infinitely.

The principle of borrowing connections **inside each task** remains identical:

```java
try (ExecutorService executor = Executors.newVirtualThreadPerTaskExecutor()) {
    List<Future<Integer>> jobs = new ArrayList<>();
    for (long customerId : customerIds) {
        jobs.add(executor.submit(() -> {
            // queryCount() borrows and closes its connection within the task.
            return orderReader.queryCount(customerId);
        }));
    }
    for (Future<Integer> job : jobs) {
        System.out.println(job.get());
    }
}
```

This example requires **Java 21 or higher**; `queryCount` is an illustrative method following the resource borrow/return pattern from Section 5. Modern `ExecutorService` implements `AutoCloseable`; when closing the executor, understand waiting and cancellation behavior against your application's timing requirements. Never use virtual thread counts as an excuse to bypass bounding concurrent requests hitting the DB.

## 10. Connection Pool Size and Concurrency Limits

Having more requests does not mean raising `maximumPoolSize` to hundreds or thousands is better. Every physical connection typically consumes memory, sockets, and server-side DB resources. Many concurrent queries also contend for CPU, I/O, locks, and memory. An oversized pool can slow the DB down or exceed server connection limits.

### 10.1. Distinguish Three Durations

When observing a query, distinguish:

1. **Connection acquisition / pool wait:** task waits because the pool has lent out all slots.
2. **Connection hold time:** from borrow to return; includes query time, lock waits, Java work while borrowed, and commit/rollback.
3. **Database query/transaction execution:** DB executing SQL, waiting on I/O, locks, or server work.

If SQL takes only 5 ms yet requests hold connections for 2 seconds for file processing or external HTTP calls in between, the pool exhausts fast despite optimal SQL. Reducing **connection hold time** often helps more than merely enlarging the pool.

By an application of **Little's Law** in a steady system:

\[
L \approx \lambda \times W,
\]

where \(L\) is the average number of tasks holding the resource, \(\lambda\) is task arrival/completion rate, and \(W\) is average resource hold duration. As an **illustrative** example, 200 DB operations/second holding a connection for an average of 0.05 seconds yields an average of roughly \(200 \times 0{,}05 = 10\) concurrent borrows.

The number **10 is only an average**, not the optimal pool size. Traffic bursts, tail latency distributions, long transactions, instance counts, workload type, DB resources, and server limits all matter. Use load testing to pick pool sizes and worker counts rather than relying on one formula.

### 10.2. Total Connections Across Multiple Instances

Suppose 6 application instances each configure a max pool of 30 connections; theoretically the pools can request up to **180 connections** on the DB, excluding admin processes, other services, or replica connections. Scaling out pods/servers can breach DB limits even when per-instance pool settings stay unchanged.

When scaling, balance:

- Requests per instance and actual concurrency hitting the DB.
- Max DB-permitted connections and reserves for admin/recovery.
- CPU/I/O load and query throughput when many connections are active together.
- Checkout timeout limits and error/load-shedding policies when the pool saturates.
- Possibility of **two simultaneous borrows per request**, such as calling Spring `REQUIRES_NEW` or manually borrowing deeper in the call stack.

If a request holds connection A and tries to borrow connection B while the pool is exhausted by other requests doing the same, prolonged waits or resource deadlocks can occur. Transaction and propagation design must account for nested connection needs, not just HTTP request volume.

### 10.3. Set Timeouts at Multiple Boundaries

| Limit | Where usually applied | What it protects |
| --- | --- | --- |
| Pool connection acquisition timeout | Connection pool | Prevents waiting forever when no idle connection exists |
| Network/connect timeout | Driver / network | Cuts hangs when DB connection fails to respond |
| Statement/query timeout | JDBC `setQueryTimeout`, DB, or framework | Bounds runaway queries per supported mechanism |
| Lock wait timeout | DB or transaction | Prevents waiting indefinitely on locks |
| Transaction timeout | Transaction manager / DB | Bounds duration of one transactional unit |
| Request/job deadline | HTTP server / executor / job worker | Allows cancellation/load shedding at the business layer |

Do not assume a timeout at one layer **immediately and safely cancels and reclaims all resources** at every lower layer. For instance, `Future.cancel(true)` requests interrupting a task, yet whether the JDBC driver reacts promptly depends on implementation. When a task is canceled, ensure termination paths still release statements/connections where possible and incomplete transactions are handled per contract.

## 11. Subtle Bug Patterns

### 11.1. `ThreadLocal<Connection>` Without Clear Cleanup

```java
private static final ThreadLocal<Connection> CURRENT = new ThreadLocal<>();

void open(DataSource ds) throws SQLException {
    CURRENT.set(ds.getConnection());
}
```

This creates a **connection leak** risk without strict `close()` and `remove()` inside `finally`. With thread pools, the same worker thread serves consecutive requests; leftover state can be misused by a later request. With virtual threads, keeping connections per thread lifetime wastes connections unnecessarily.

Transaction frameworks may use `ThreadLocal` **internally** in a controlled manner tied to transaction scope and cleanup. That is **no reason** for application code to build its own global connection registry using `ThreadLocal`.

### 11.2. Returning a `Stream`/Cursor When the Connection Is Already Closed

```java
Stream<Order> findOrders() {
    try (Connection c = dataSource.getConnection()) {
        // Design error: creates a lazy Stream backed by ResultSet
        // and returns it after c has already closed.
        return createLazyStreamFromDatabase(c);
    }
}
```

`createLazyStreamFromDatabase` is a hypothetical example. Returning before data is consumed while the connection closes causes downstream stream consumers to fail or misbehave. To stream large datasets, design APIs keeping connection/transaction scope **wrapping the entire consumption window**, with explicit stream closing and read deadlines; or paginate and return materialized DTOs.

### 11.3. Calling External APIs While Holding a Connection

```text
Borrow Connection
  -> SELECT data
  -> wait 3 seconds on external HTTP API
  -> UPDATE/COMMIT
Return Connection
```

If 100 requests do this simultaneously, the pool saturates despite tiny query times. Narrow borrow/transaction scopes to DB-only work, and assess consistency when decoupling external calls. Where data commits and event publishing must align, use patterns like transactional outbox instead of holding DB transactions across the network.

### 11.4. Using `synchronized` to "Protect" a Global Connection

```java
public synchronized void save(Order order) {
    // Every request queues up to use one fixed connection.
}
```

`synchronized` may serialize concurrent calls on **one Java object**, yet turns all DB access into a single-file bottleneck and offers zero protection across multiple JVM instances. If transactions span multiple methods without locking **the entire scope**, requests can still interleave transaction state. Standard design lets the pool issue separate connections per borrow and lets the DB enforce data concurrency control.

### 11.5. Swallowing Exceptions and Returning a Connection with an Incomplete Transaction

```java
try {
    updateData(connection);
} catch (SQLException ignored) {
    // No rollback, no error propagation, keeps reusing connection.
}
```

Some DBs put transactions into an aborted state after SQL errors, requiring rollback before continuing. Even where continuing is permitted, swallowing errors risks partial writes or falsely reporting success. Transaction owners must enforce explicit commit/rollback, preserve original errors, and never return connections in an indeterminate state without proper cleanup.

## 12. Testing and Observing Safe Sharing

Unit tests calling a repository sequentially rarely catch cross-thread resource mix-ups. Appropriate tests should run against **a database and driver matching deployment**, or an integration environment equivalent in transaction, connection, and isolation behavior.

### 12.1. Test Cases to Include

1. **Multiple independent reads:** invoke a singleton repository concurrently with distinct parameters; verify every result matches its request with no parameter cross-contamination.
2. **Transaction isolation:** one transaction rolls back after another commits; confirm A's rollback neither reverts nor commits B's data when they must be independent.
3. **Small pool, heavy load:** set a tiny max pool in tests, launch many tasks, and verify wait times, timeouts, and completion order without hanging indefinitely.
4. **Mid-flight failure:** throw exceptions during `ResultSet` processing or after an `UPDATE`; verify `PreparedStatement`, `ResultSet`, and connections close/return and transactions roll back when needed.
5. **Async tasks:** run `@Async` or `CompletableFuture`, confirming callers do not assume transactions propagate across thread boundaries.
6. **JPA lazy entities:** close the transaction before passing data to a worker; check that APIs return complete DTOs independent of closed persistence contexts.
7. **Cancellation and shutdown:** cancel jobs waiting on the pool or running queries; verify connections return to idle and broken connections are handled.

To trigger concurrent schedules intentionally, place a `CountDownLatch` or `CyclicBarrier` before reads, after reads, or before commits. **Starting two threads simultaneously does not guarantee reproducing every race condition**: insert synchronization checkpoints deliberately and assert final data state rather than merely checking no exceptions were thrown.

### 12.2. Operational Metrics to Monitor

| Metric | Warning sign | How to investigate |
| --- | --- | --- |
| Pool active/idle/pending connections | Active hits limit, pending rises | Connection hold times, slow queries, long transactions |
| Connection acquisition time | Requests wait long for pool | Pool size, instance count, concurrent queries, DB load |
| Connection timeout count | System cannot supply connections in time | Overload, leaks, nested-borrow deadlocks |
| Leak detection (if supported by pool) | Connection held past threshold | Inspect stack trace and task lifecycle; leak warnings are signals, not absolute proof |
| Transaction duration/rollback count | Prolonged transactions, frequent errors | Non-DB work inside transactions, deadlocks, lock waits |
| DB active sessions/locks | Sessions waiting on locks or high CPU/I/O | Query plans, contending transactions, DB configuration |
| `Connection closed`, cursor, or lazy-loading errors | Resources used past lifetime | APIs returning `ResultSet`/lazy entities or premature closes from another thread |

With pools like HikariCP, metric names vary by exporter config and version. Always cross-check pool metrics against DB metrics; plenty of idle pool connections cannot explain every slow query, while a CPU-saturated DB can still run slowly even with spare pool slots.

### 12.3. Pre-Production Checklist

- **Shared** components are factories, pools, repository beans, or services holding no global mutable connections/cursors.
- Every JDBC operation has a clear **connection owner**, with `try-with-resources` or a transaction manager coordinating resource cleanup.
- `PreparedStatement`, `ResultSet`, and actual `EntityManager` instances are bounded to appropriate lifecycles; live cursors/transactions are never passed across threads.
- Multi-repository transactions share **the right context** and are not split across executors.
- Pools, executors, timeouts, database limits, and instance counts are balanced under realistic load.
- Rules exist for rollback, retry, idempotency, and handling unknown commit outcomes on connection loss.
- Concurrency tests, failure checks, and metric observability are integrated into development/operations.

## 13. Self-Check Questions

**Question 1.** Multiple HTTP requests can share one `HikariDataSource` yet should not share one active transactional JDBC `Connection`. Why?

**Hint:** Pools are built to coordinate concurrent connection borrows; a connection itself carries session/transaction state that requests must isolate. One thread committing/rolling back on a shared connection affects another thread's work.

**Question 2.** If each thread creates its own `PreparedStatement` while sharing a single `Connection`, are their transactions independent?

**Hint:** No. Transactions belong to the connection; two separate statements do not create two independent transactions.

**Question 3.** Why shouldn't a repository return a `ResultSet` to a controller and immediately close the connection inside the repository?

**Hint:** `ResultSet` relies on a live statement/connection. Closing before the consumer finishes reading triggers errors; map to DTOs while the connection is open or design explicit streaming scopes.

**Question 4.** A `@Transactional` method calls `CompletableFuture.runAsync(...)` to write another table. Does the async work automatically join the same transaction?

**Hint:** Usually not in Spring imperative transaction management. Transaction context does not propagate across thread boundaries automatically; design explicitly or execute sequentially inside one transaction.

**Question 5.** Increasing virtual threads from 100 to 10,000—does that let a 20-connection JDBC pool run 10,000 SQL commands concurrently?

**Hint:** No. The pool caps borrowed connections; most tasks wait. Throughput still depends on DB resources and query cost.

**Question 6.** When a pool saturates, is increasing `maximumPoolSize` sufficient by itself?

**Hint:** No. Investigate connection hold time, queries/lock waits, non-DB network calls holding connections, total connections across all instances, and DB capacity under load. Oversized pools can make the system slower.

**Key takeaway:** **Share `DataSource` or factories to allocate resources; confine `Connection`, statements, cursors, and persistence contexts to the unit of work they serve.** Clear ownership boundaries, bounded pools, properly coordinated transactions, and concurrency testing form the foundation for stable Java persistence under load.
