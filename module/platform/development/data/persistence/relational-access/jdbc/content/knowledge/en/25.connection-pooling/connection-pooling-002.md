# Flow of Borrowing, Using, Logical Closing, and Reusing Connections in JDBC

When a Java application uses **JDBC** to read or write relational data, it needs a `java.sql.Connection`. Creating a new physical connection for every request may require establishing a network channel, authenticating with the database server, initializing a session, and allocating resources; if done continuously under high load, that overhead can become a bottleneck. A **connection pool** maintains a set of reusable physical connections, while the application **borrows a logical connection**, uses it briefly, and then **closes the handle to return it to the pool**.

This lesson belongs to the **Connection Pooling** chapter of the **JDBC** module. The focus is on the **borrow → use → logical close → clean/validate → reuse** flow, how `DataSource`, `Connection`, `PreparedStatement`, `ResultSet`, and transactions work together, as well as what can happen when the pool runs out of connections, a connection session breaks, or the application forgets to close resources.

> **Most important rule:** With a `DataSource` configured to use a pool, the application must call **`Connection.close()`** after every borrow. In the typical pool model, this command closes the **logical handle** and returns the resource to the pool; it **does not necessarily close the physical socket/connection**. Conversely, if the `DataSource` does not use a pool, `close()` usually closes the physical connection itself. Never infer behavior solely from the `DataSource` interface name.

## 1. Why Is a Connection Pool Needed?

An application with many concurrent requests can access the database in two ways.

**Without a pool** (conceptual model):

```text
Request A: open physical connection → run SQL → close physical connection
Request B: open physical connection → run SQL → close physical connection
Request C: open physical connection → run SQL → close physical connection
```

**With a pool**:

```text
                              Connection Pool
                            ┌───────────────────┐
Request A ── borrow ───────>│ P1: in use        │
Request B ── borrow ───────>│ P2: in use        │
                            │ P3: ready         │
Request C ── borrow P3 ────>│ P3: in use        │
                            └───────────────────┘
Request A ── close() ──────> P1 returns to borrowable state
Request D ── getConnection() ─> granted a handle to P1 (for example)
```

A pool can reduce repeated connection setup overhead, bound the total number of DB sessions opened from an application, and provide policies for managing failed or aged connections. However, a pool **does not enable a single physical connection to process infinite requests concurrently**. If all connections are currently borrowed, subsequent requests may have to wait, time out, or be rejected depending on configuration.

### Benefits and Limitations

| Expected Benefit | What Must Not Be Inferred |
|---|---|
| Reuse connection sessions instead of opening new ones continuously | Not every `DataSource` automatically has a pool. |
| Limit the number of physical connections to the DBMS | Does not guarantee every request gets a connection immediately. |
| Reclaim and replace invalid connections | Cannot rescue an already failed transaction or replace idempotency. |
| Track borrowed/waiting/idle connection counts | Does not replace closing `ResultSet` and `Statement`. |
| Improve throughput for suitable workloads | An oversized pool can still cause DB bottlenecks, lock contention, or exceed DBMS limits. |

Using a pool properly is a **resource lifecycle management** problem. Connection count or driver type is only one part of the design.

## 2. Distinguishing Physical Connections and Logical Handles

A **physical connection** is the communication session that the pool maintains with the DBMS. A **logical handle** is the `Connection` object that application code receives from `DataSource.getConnection()`; in a pool, the handle is typically a wrapper/proxy representing an allocated physical connection.

Suppose the application calls:

```java
try (Connection connection = dataSource.getConnection()) {
    // Use connection within this scope.
}
```

When exiting the `try` block:

- Java automatically calls `connection.close()`.
- **With a pooled DataSource:** the pool is notified that the handle has been returned; it may end any unfinished transaction according to policy, clean state, and return the physical connection to the available list, or discard the connection if broken.
- **With an unpooled DataSource:** `close()` usually closes the physical connection resource.

When another request calls `getConnection()`, it may be assigned **the exact physical session just returned**, or a different session. The application must not rely on a subsequent borrow always receiving the same physical connection, the same session ID, or the same temporary state from a previous session.

| Object / Concept | Who Manages It? | When Does Its Lifecycle End? |
|---|---|---|
| Pooled `DataSource` | Application bootstrap / framework / container | Usually lives for the entire application lifecycle and is then shut down. |
| Physical connection to DBMS | Pool and driver | When the pool actively closes it, encounters an error, reaches max lifetime, or application shuts down. |
| Logical `Connection` returned by `getConnection()` | Code borrowing the connection | When code calls `close()`; the handle can no longer be used to run SQL. |
| `PreparedStatement` | Code executing the SQL statement | When the statement is closed or its parent connection ends. |
| `ResultSet` | Code iterating over query results | When the result set is closed or its parent resource ends. |
| JDBC Transaction | `Connection` and DBMS | On `commit()/rollback()` or according to corresponding transaction rules. |

**Do not confuse “called `close()`” with “closed the physical connection.”** The purpose of a pool is to separate these two operations, allowing the application to close handles consistently while still leveraging underlying connection resources.

## 3. Complete Flow: From Borrowing to Reuse

A typical lifecycle can be visualized as follows:

```mermaid
sequenceDiagram
    participant A as Request A
    participant Pool as Pooled DataSource
    participant DB as DBMS
    participant B as Request B
    A->>Pool: getConnection()
    Pool-->>A: Logical Connection A (bound to session P1)
    A->>DB: PreparedStatement / ResultSet on P1
    DB-->>A: Data or update count
    A->>DB: commit() / rollback() if in transaction
    A->>Pool: Connection.close()
    Note over Pool: End borrow, clean state, validate P1
    B->>Pool: getConnection()
    Pool-->>B: Logical Connection B (may rebind to P1)
    B->>DB: SQL in new borrow
    B->>Pool: Connection.close()
```

This model consists of **six stages**:

1. **Acquire resource:** `dataSource.getConnection()` requests a handle. The pool looks for an eligible idle connection; if none is available, it may create a new physical connection if within limits, or wait for a handle to be returned.
2. **Hand over:** the pool issues a logical handle for that specific borrow. From here, application code owns the responsibility of closing the handle.
3. **Use:** create `PreparedStatement`, bind values, execute SQL, read `ResultSet`; optionally start and complete a transaction.
4. **Logical close:** call `Connection.close()`, usually automatically via `try-with-resources`. Application code **must not continue using a closed handle**.
5. **Clean and evaluate:** the pool applies its return policy: handle unfinished transactions, restore settings, check whether the connection is still valid, and mark idle or discard.
6. **Reuse:** a subsequent borrow receives a new handle associated with an eligible physical connection.

Not all pools perform every cleanup step **at the exact same moment**; some operations may occur on return, on re-borrow, or during maintenance cycles. Therefore, **do not treat a specific reset policy as a universal JDBC guarantee**.

### State Transitions of a Physical Connection

```mermaid
stateDiagram-v2
    [*] --> Creating: pool initializes when needed
    Creating --> Idle: connection valid
    Idle --> InUse: application borrows
    InUse --> Returning: close() logical handle
    Returning --> Idle: cleanup/check succeeded
    Returning --> Discarded: connection broken or expired
    Idle --> Discarded: idle/max lifetime/validation
    Discarded --> [*]: physical close
    Creating --> Discarded: creation failed
```

The state chart above describes the **physical connection**. A closed logical handle does not transition from `closed` back to `open`; a new borrow must obtain a new handle from `getConnection()`, even though the pool may reuse the same physical session.

## 4. Standard JDBC Example: Borrow Connection, Read Data, Return to Pool

Suppose the application has a table:

```sql
CREATE TABLE product (
    id BIGINT PRIMARY KEY,
    name VARCHAR(120) NOT NULL,
    stock INTEGER NOT NULL
);
```

When looking up a product name by ID, use `PreparedStatement` with `?` instead of concatenating data into SQL:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class ProductRepository {
    private final DataSource dataSource;

    public ProductRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public String findName(long id) throws SQLException {
        String sql = "SELECT name FROM product WHERE id = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {

            ps.setLong(1, id);

            try (ResultSet rs = ps.executeQuery()) {
                return rs.next() ? rs.getString("name") : null;
            }
        }
    }
}
```

This is a **standard JDBC** example, independent of any specific pool library API. If `dataSource` is a configured pooled DataSource, each call to `findName(...)`:

1. Borrows a connection handle at `getConnection()`.
2. Prepares the parameterized SQL statement on that handle.
3. Reads a single row if present.
4. Closes `ResultSet`, `PreparedStatement`, and `Connection` in reverse order of opening.
5. Returns the handle to the pool; the pool can reuse the physical connection for a later request.

If `dataSource` is not configured to use a pool, the code is still correct regarding resource management, though `close()` may then close the physical connection. **Put pooling in the DataSource configuration, not by omitting `close()` calls in the DAO.**

### Why Pass `DataSource` Instead of Storing a Shared `Connection`?

`DataSource` is a **connection provider** and in common pool implementations can be shared across many requests. Meanwhile, a `Connection` represents a session with transactions, state, and cursor resources, so **it should not be stored as a shared field across threads**.

```java
// Appropriate: store the application-provided DataSource with long scope.
private final DataSource dataSource;

// Inappropriate: hold a Connection borrowed from the pool as a singleton field
// and use it for all requests without ever closing it.
// private final Connection sharedConnection;
```

Use a borrowed `Connection` for **one clear unit of work**. Multiple `PreparedStatement`s can share that connection if one business operation requires the same transaction. However, each independent thread/request should generally borrow its own handle instead of operating concurrently on a shared `Connection`.

## 5. Logical `close()` Is Not Physical `close()`

This distinction easily causes confusion when first observing a connection pool.

### After Close, Can the Connection Object Still Be Used?

No. For an already closed handle:

```java
Connection c = dataSource.getConnection();
try {
    // Use c for the current work.
} finally {
    c.close();
}

// Do not continue using c for executeQuery()/prepareStatement().
```

Even though the underlying physical connection may be retained by the pool, **handle `c` must not be reused**. If you want to do more work, call `dataSource.getConnection()` and receive a new handle. `Connection.isClosed()` generally indicates whether the handle is closed, but should not be used as a mechanism to “wake up” a connection.

### Does `close()` Guarantee Reusing the Same Physical Session?

No. The pool can:

- Put the connection back into the idle list and hand it to another request.
- Close the connection because it exceeded `maxLifetime` or an expiration policy.
- Discard the connection because the DBMS reported an error or a health check failed.
- Create a new physical connection when demand grows and the limit has not been reached.
- Proactively shrink the pool when load drops.

Therefore, proper testing must focus on **closing handles and stable resource operation**, rather than relying on `c1 == c2`, `System.identityHashCode(c)`, or assuming the session ID of two borrows must be identical.

### Who Actually Decides “Return to Pool”?

The pool implementation layer or application environment (such as an application server) controls the logical meaning of `Connection.close()` for the handles it issues. This is not a feature that an unpooled `Connection` can turn on by itself.

At the JDBC API level, there are also `javax.sql.ConnectionPoolDataSource` and `javax.sql.PooledConnection` intended for pooling infrastructure components, but business code **usually only works with `javax.sql.DataSource` and `java.sql.Connection`**. Manually calling `PooledConnection` management APIs is not required to use an already configured pool.

## 6. Transactions Within a Borrow: Must End Explicitly

A connection has transaction state. If the application disables auto-commit and updates data, it must decide to **commit or rollback before returning the handle**. Do not rely on default behavior when returning an unfinished transaction.

Suppose adding a stock receipt and increasing product stock must succeed together. With an illustrative table:

```sql
CREATE TABLE stock_receipt (
    id BIGINT PRIMARY KEY,
    product_id BIGINT NOT NULL,
    added_quantity INTEGER NOT NULL CHECK (added_quantity > 0)
);
```

Business pattern using **one borrowed connection** for both operations:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class StockService {
    private final DataSource dataSource;

    public StockService(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void receive(
            long receiptId,
            long productId,
            int quantity
    ) throws SQLException {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }

        String insertReceipt =
                "INSERT INTO stock_receipt (id, product_id, added_quantity) "
                + "VALUES (?, ?, ?)";
        String increaseStock =
                "UPDATE product SET stock = stock + ? WHERE id = ?";

        try (Connection connection = dataSource.getConnection()) {
            // Configure before executing the first write statement.
            connection.setAutoCommit(false);

            try {
                try (PreparedStatement receipt =
                             connection.prepareStatement(insertReceipt);
                     PreparedStatement stock =
                             connection.prepareStatement(increaseStock)) {

                    receipt.setLong(1, receiptId);
                    receipt.setLong(2, productId);
                    receipt.setInt(3, quantity);

                    if (receipt.executeUpdate() != 1) {
                        throw new SQLException("Failed to create stock receipt");
                    }

                    stock.setInt(1, quantity);
                    stock.setLong(2, productId);

                    if (stock.executeUpdate() != 1) {
                        throw new SQLException("Product not found");
                    }
                }

                // Only commit when both SQL statements succeed.
                connection.commit();

            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    failure.addSuppressed(rollbackError);
                }
                throw failure;
            }

            // No need to call setAutoCommit(true) here:
            // return handle in close() so the pool cleans/resets per configuration.
        }
    }
}
```

**Important:** The example does not assume every pool always resets auto-commit identically according to standard. A pool used in production must be **configured and tested** to restore state between borrows, or the application must adhere to the state management contract of the specific pool. If the connection belongs to a framework's transaction manager environment, commit/rollback boundaries may be coordinated by the manager; do not mix manual commits with transactions owned by the manager.

In this pure JDBC example, the code calls `commit()` or attempts `rollback()` **before** `Connection.close()`. In normal cases, the pool only receives a connection whose transaction the application has logically ended.

### Do Not Enable Auto-Commit Before Rollback

A very dangerous mistake:

```java
// Wrong if there are uncommitted changes:
connection.setAutoCommit(true);
// Only afterward think about connection.rollback().
```

According to JDBC semantics, switching auto-commit from off to on while a transaction is active can **commit the current transaction**. Therefore, do not use `setAutoCommit(true)` as a “cleanup” measure in an error branch.

**Correct business order:** on success, `commit()`; on failure, attempt `rollback()`; only then return the handle for the pool to manage subsequent state. How `autoCommit`/isolation/readOnly etc. are reset must follow the contract of the pool or transaction manager in use.

### What If Rollback Fails?

During a network failure or DBMS outage, `rollback()` can also throw `SQLException`. The example above uses `failure.addSuppressed(rollbackError)` so the original root cause is not lost. When a connection is no longer healthy, the pool must have a mechanism to **discard invalid connections** instead of handing them out indiscriminately to another request.

One more important limitation: if `commit()` throws an error due to a lost response, the application sometimes **cannot know for certain whether the DBMS committed or not**. Do not immediately retry business operations with side effects without a unique request ID/idempotency and a reconciliation mechanism. A pool replacing a broken connection **cannot determine the outcome of the previous transaction for you**.

## 7. Session State Can Leak Between Borrows

A JDBC connection has many attributes or states that can be modified during use:

| State Group | API or Example | Risk If Carried Over to the Next Borrow |
|---|---|---|
| Auto-commit | `setAutoCommit(false)` | The next request may assume each statement commits immediately when in fact an unfinished transaction remains. |
| Isolation | `setTransactionIsolation(...)` | Subsequent queries run with a different isolation level than expected, increasing contention or changing read behavior. |
| Read-only | `setReadOnly(true)` | Subsequent requests may fail to write or receive different optimization behavior. |
| Catalog/schema | `setCatalog(...)`, `setSchema(...)` | SQL without schema qualification may run against a different namespace. |
| Session-level SQL | `SET ...`, temporary tables, session variables, time settings | The pool may not auto-detect or be able to reset every change depending on DBMS/driver. |
| Open transaction | Uncommitted/unrolled-back DML | Locks/resources or unconfirmed changes may persist, causing inconsistency or affecting other borrowers. |
| ResultSet/cursor/statement | Unclosed `ResultSet` and `PreparedStatement` | Resource leaks, held cursors, increased server load, or hindered reuse. |

You should not assume every pool resets **all** of the properties above. Popular pools typically have mechanisms to track/reset certain JDBC properties, but **arbitrary session SQL** such as DBMS-specific variables or temporary tables may require a separate strategy.

### State Control Principles

1. Business code must always **end the transactions** it creates.
2. Avoid using `Connection` to set arbitrary session state without a reset plan.
3. If isolation/read-only/catalog/schema is changed, understand the contract of the pool and framework. When code owns the state, consider purposefully restoring it after the transaction completes; do not reset mid-transaction.
4. Shared default settings should be configured at the DataSource/pool management layer rather than letting each DAO invent a different default.
5. Test multiple consecutive requests to verify that borrower B does not see arbitrary state left behind by borrower A.

**Specifically:** A logical `Connection` returned to the pool may be reset by the pool at `close()` or on the next borrow. Still, the portable rule for applications remains **do not leave unfinished transactions** and **do not depend on session state persisting from a previous borrow**.

## 8. Borrowing a Connection When the Pool Is Full

Suppose a pool has at most 10 active connections and all 10 are borrowed. The 11th request needs a connection to execute a `SELECT`.

What happens depends on implementation and configuration:

- The request may **wait** for a handle to be `close()`d by another request.
- If the wait time exceeds a threshold, `getConnection()` may throw `SQLException` or a pool-specific connection exception.
- Some configurations allow the pool to create more connections up to the limit; if the DBMS rejects new connections, the borrow operation can also fail.
- If the application forgets to close handles, the pool can be exhausted even though each individual SQL query runs very quickly.

```mermaid
flowchart LR
    R["Request needs Connection"] --> P{"Pool has valid idle session?"}
    P -->|Yes| A["Grant handle"]
    P -->|No| C{"Can create more within limit?"}
    C -->|Yes| N["Create physical connection"] --> A
    C -->|No| W["Wait for handle return"]
    W -->|Returned in time| A
    W -->|Timeout expired| E["Connection borrow error"]
    A --> U["Run SQL and close()"]
    U --> P
```

**Connection borrow timeout** differs from **query timeout** and **lock timeout**:

| Timeout Type | Phase | Example Consequence |
|---|---|---|
| Acquisition/borrow timeout | `DataSource.getConnection()` waiting for pool to grant a handle | No SQL has run yet, but the request is rejected due to resource exhaustion. |
| Query timeout | `Statement.executeQuery()/executeUpdate()` executing | The SQL statement is canceled/terminated per driver/DBMS; transaction state must be handled. |
| Lock timeout | DBMS waiting for a lock held by another transaction | The SQL command fails due to waiting too long for a lock. |
| Connection/network timeout | Network connection or auth/communication hangs/fails | The handle or physical session may be marked broken. |

You should not cure pool exhaustion by **increasing pool size indefinitely**. If requests hold connections for a long time or there is a leak, increasing the size only masks the root cause and can push the DBMS into overload.

### Tip: Borrow as Late as Possible, Return as Early as Possible

Example of suboptimal code:

```java
try (Connection connection = dataSource.getConnection()) {
    // Make an HTTP call to another service taking several seconds.
    // Parse a large file without using the DB.
    // Only then run a very short SELECT.
}
```

The connection is occupied during both the HTTP call and file parsing, even though no SQL is executed. A better organization is to perform computation and data preparation **before borrowing**, then borrow for the necessary SQL and return immediately. If a transaction must span a business decision, consistency must be evaluated and operations requiring atomicity must not be split; you can still optimize to avoid holding a connection during unrelated waits.

## 9. Signs of Connection Leaks and Prevention

A **connection leak** occurs when the application borrows a handle but fails to return it to the pool according to the expected lifecycle. Example:

```java
// Wrong: no guarantee of close() if executeQuery() throws an exception.
Connection connection = dataSource.getConnection();
PreparedStatement ps =
        connection.prepareStatement("SELECT name FROM product WHERE id = 1");
ResultSet rs = ps.executeQuery();
// Method returns or throws here without closing resources.
```

The consequence can be **active/in-use** count rising steadily, **idle** dropping to 0, waiting threads increasing, and timeouts in `getConnection()`. This is not necessarily a database failure; sometimes it is simply code not returning connections.

Common solution:

```java
try (Connection connection = dataSource.getConnection();
     PreparedStatement ps = connection.prepareStatement(
             "SELECT name FROM product WHERE id = ?")) {

    ps.setLong(1, 1L);

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            System.out.println(rs.getString("name"));
        }
    }
}
```

**`try-with-resources`** closes resources in reverse order of declaration:

1. Close the query's `ResultSet`.
2. Close `PreparedStatement`.
3. Call `Connection.close()` to return the handle.

Even if `executeQuery()` or code inside the loop throws an exception, Java still attempts to close the created resources. Exceptions thrown during closing are handled via try-with-resources *suppressed exceptions*, preserving the primary error in many cases.

### True Leaks and Long-Held Connections Are Two Different Things

A request running a valid transaction that takes 10 seconds also occupies the handle for 10 seconds. Some pools have **leak detection** that emits warnings if a handle is held beyond a threshold; such warnings can be **false positives** for valid long transactions. You should not treat every leak warning as proof of a missing `close()`, but you must investigate the stack trace and hold duration.

Questions to measure:

- From which stack trace/code location was the handle borrowed?
- Is there any exception/return path that bypasses `close()`?
- Is a large `ResultSet` being read for too long while holding the connection?
- Are HTTP calls or non-DB lock waits happening while borrowing the connection?
- Is a transaction left open due to missing commit/rollback?
- Are pool size and concurrency appropriate for the DB's capacity?

## 10. Validation, Eviction, and Dead Connections

An idle physical connection does not mean it is guaranteed to still be usable. The DBMS may close connections that are inactive for too long, network devices may sever sessions, the server may restart, or a session may be invalidated.

Pools typically have strategies for:

1. **Validation** on borrow or on a schedule to check whether a connection is still alive.
2. **Eviction** to remove broken or aged sessions.
3. **Replenishment** to create replacement sessions when load/configuration requires it.
4. **Shutdown** to close physical sessions when the pool stops operating.

JDBC provides `Connection.isValid(int timeout)` to check whether a connection is still valid as supported by the driver. Some pools use this API or run a **validation query** according to their own rules. Business applications usually do not need to manually call validation before **every SQL statement** if the pool already manages connection health; doing so adds extra round trips while still not eliminating failures occurring **after** the check.

```java
// Illustrative when you genuinely need to check the capability of a borrowed connection:
try (Connection connection = dataSource.getConnection()) {
    boolean valid = connection.isValid(2); // Timeout in seconds.
    if (!valid) {
        throw new SQLException("Invalid connection");
    }
}
```

The snippet above cannot guarantee the connection will still be valid on the next SQL command. You must still handle `SQLException` and transaction state. With a pooled DataSource, let the pool proactively discard broken physical sessions through its mechanism; do not manually retain a failed handle for reuse.

### Do Not Confuse Connection Age With Borrow Duration

- **Idle timeout:** the duration a session stays idle before the pool considers closing it, depending on configuration.
- **Maximum lifetime:** the age limit of a physical session according to pool policy, even if the session has been reused many times.
- **Borrow timeout:** the time a request waits to receive a handle when the pool is full.
- **Leak detection threshold:** the warning threshold for a handle held too long, not necessarily a connection-closing mechanism.

Specific parameter names vary by pool library. Do not assume a `maxLifetime` setting will immediately close a connection **currently in use by the application** right at expiration; deferring retirement until the handle is returned is common behavior.

## 11. Who Configures and Who Closes the Pool?

For a Java application to use a pool, a component must provide a configured `DataSource`: for instance, a pooling library, container, or framework. **The `javax.sql.DataSource` API does not itself specify pool size, validation strategy, or specific timeout parameters.**

Division of responsibilities:

| Layer | Responsibility |
|---|---|
| Application config / dependency injection | Create and configure the pooled `DataSource`; manage credentials, connection info, pool size, and timeouts. |
| Pool / driver | Maintain physical sessions, issue logical handles, track usage, validate, reset, evict, and shut down. |
| DAO / repository | Borrow handle when needed, create and close `PreparedStatement/ResultSet`, bind parameters safely. |
| Service / business layer | Determine transaction scope; ensure commit/rollback and reasonable connection hold time. |
| Application at shutdown | Close the **pool/DataSource** using the specific implementation's API to release physical connections. |

**Each request must close its `Connection`, but should not close the entire pool** after every request. A pool is a long-lived shared resource, typically cleaned up once when the application shuts down.

### `DataSource` vs `ConnectionPoolDataSource`

In JDBC there are two easily confused interfaces:

- `javax.sql.DataSource`: used by applications to call `getConnection()`. A DataSource **may** implement pooling or not.
- `javax.sql.ConnectionPoolDataSource`: an API for pool managers to obtain `PooledConnection`; it is **not** the generic name for a complete pool with concurrency config, metrics, or lifecycle for applications.

Business code does not need to hold `PooledConnection` directly or register pool event listeners just to read a table. With the common approach, configure the pool once, inject `DataSource` into DAOs/services, and always use `try-with-resources`.

## 12. Pool Size: Observe Before Tuning

There is no formula saying “larger pool means faster.” Useful connection count depends on actual query concurrency, how long each transaction holds a connection, DBMS capacity, `max_connections` limits, application instance count, query plans, and lock contention.

For example, if there are three application instances, each with a maximum pool of 20 connections, the total connections **that can be requested from the application side** reaches 60, excluding admin tools and other services. If the DBMS allows fewer sessions than that, increasing individual pool sizes will not solve the problem.

Metrics typically worth monitoring:

| Metric | Meaning in the Borrow/Return Flow |
|---|---|
| Active / in-use connections | Number of connections currently borrowed. |
| Idle connections | Number of sessions currently ready to be allocated. |
| Pending / waiting requests | Number of tasks waiting for a handle. |
| Connection acquisition time | Time `getConnection()` takes to return a handle. |
| Connection usage/hold time | Time the application holds the handle from borrow to `close()`. |
| Acquisition timeout / failed borrows | Number of failed borrows due to overload or connection issues. |
| Connection creation/validation failures | Ability to open new sessions or verify old sessions is experiencing issues. |

**Signals to analyze together:** active constantly equals max + waiting rising + borrow timeouts rising. The cause could be an undersized pool, slow DB, long transactions, deadlocks, leaks, or network errors. Metrics alone are insufficient to choose a fix without SQL logs and transaction durations.

For an application with very short queries, a small but steady pool can outperform a large one. For business-required long transactions, increasing the pool may improve capacity up to a point, but you must measure DBMS load capacity and total connections across all applications.

## 13. Common Mistakes in the Borrow–Return Cycle

| Mistake | Consequence | Correct Practice |
|---|---|---|
| Not calling `Connection.close()` thinking the pool will auto-reclaim | Handle stays held, pool exhausts, subsequent requests time out. | Use try-with-resources for every borrow. |
| Thinking `close()` always destroys physical connection so holding Connection long | Increases resource occupancy and risk of improper sharing across requests. | Close logically fast so the pool can reuse. |
| Holding `Connection` in a singleton service | Multiple threads may share transactions/cursors unsafely. | Hold `DataSource` in service; borrow Connection per operation. |
| Still using old `connection` variable after returning handle | `SQLException`, invalid behavior. | Each subsequent operation must borrow a new handle. |
| Returning Connection when transaction has not committed/rolled back | Pool must handle unfinished state; may hold locks or raise errors. | Explicitly end transaction before close. |
| Enabling `setAutoCommit(true)` in error branch to reset | May commit active transaction. | Rollback before changing state or returning handle. |
| Relying on session variables/schema from a previous borrow | Next physical connection may differ or be reset by pool. | Set needed state within each borrow per contract. |
| Forgetting to close `ResultSet` / `PreparedStatement` | Wastes DB cursors/resources, leaks, and slows reuse. | Close all child resources via try-with-resources. |
| Calling `isValid()` manually before every query | Adds network work without preventing post-validation failures. | Use pool mechanisms and handle SQLException properly. |
| Increasing `maxPoolSize` unchecked when pool runs out | DBMS may overload, connection errors increase. | Measure hold time, waiting, query latency, and leaks. |
| Using the same `Connection` for multiple concurrent requests | Mixes transactions and SQL state, cursor errors. | Each unit of work borrows its own handle. |
| Closing pooled DataSource after each request | Loses reuse capability, breaks other requests. | Close pool only in application shutdown lifecycle. |
| Retrying business operation immediately after network error on `commit()` | May duplicate an already committed transaction. | Use idempotency and reconciliation, distinguishing borrow/query/commit errors. |

## 14. Practice Exercises to Observe the Lifecycle

Exercises should be run on a **test database** with your application's specific driver and pool; do not use production data to intentionally exhaust connections.

### Exercise 1 — Two Sequential Requests Using the Same DataSource

1. Initialize a pooled DataSource at the application configuration layer.
2. Call `ProductRepository.findName(42)` twice in a row.
3. Enable pool metrics; observe active increasing during borrow and decreasing after `close()`; idle may increase.
4. Do not test with `connection1 == connection2`. What needs to be proven is that **the handle was returned** and the pool can satisfy subsequent borrows.

### Exercise 2 — Forgetting to Close Connections

1. Set a small pool size in the test environment, such as 2 connections.
2. Intentionally borrow two handles without `close()`ing them; have a third request call `getConnection()`.
3. Observe the wait time or borrow timeout error per configuration.
4. Close both handles in `finally`, verify new requests can borrow connections again.

### Exercise 3 — Exception Inside `ResultSet`

1. Write a DAO using `try-with-resources` for `Connection`, `PreparedStatement`, and `ResultSet`.
2. Intentionally throw a `RuntimeException` after `rs.next()`.
3. Based on pool metrics/logs, confirm active count returns to the initial level after unwinding.
4. Compare with code that skips `close()` to see how leaks form.

### Exercise 4 — Unfinished Transaction

1. Borrow a connection, `setAutoCommit(false)`, modify a row without committing.
2. Call `rollback()` then `close()`; borrow again to read back, confirming the change was not persisted.
3. Re-check `getAutoCommit()` state in the new borrow according to **pool configuration**; do not treat one fixed value as a guarantee across all implementations.
4. Do not rely on closing a handle with an unfinished transaction to verify business rollback; that is behavior to avoid in applications.

### Exercise 5 — Changing Isolation/ReadOnly

1. On connection A, set `setReadOnly(true)` or a non-default isolation, then finish work and return the handle.
2. Borrow connection B and inspect the state; record whether the pool restored it or not.
3. If changing DBMS-specific session-level SQL settings, additionally verify whether they get reset.
4. Establish rules for using session state aligned with pool capabilities instead of assuming all properties automatically reset to defaults.

### Exercise 6 — Broken Physical Connection

1. Using an isolated environment, simulate a DBMS restart or dropped session in a controlled manner.
2. Observe that a request can still receive `SQLException` whether the pool has validation or not.
3. Verify the pool discards the broken session, can recreate connections, and new requests recover per configuration.
4. Do not blindly retry non-idempotent write operations if the error occurred at commit.

### Exercise 7 — Concurrent Load and Pool Size

1. Measure active, idle, pending, borrow latency, and query latency metrics.
2. Increase concurrent requests in a controlled manner for a workload consisting mostly of short SQL.
3. Compare a few pool sizes within DBMS limits; find a suitable throughput/latency point.
4. If active constantly equals the limit, inspect **connection hold time** before deciding to increase the pool.

## 15. Self-Check Questions

**1. When calling `Connection.close()` on a handle borrowed from a pool, is the socket to the DBMS always closed?**

No. In a pooled DataSource, that operation usually **returns the logical handle to the pool** so the physical connection can be reused. The physical connection may be retained or discarded by the pool according to policy.

**2. After `close()`, can the old `Connection` object still be used if we know the pool still has the physical connection?**

No. The closed handle has reached the end of its lifecycle. To run more SQL, you must call `DataSource.getConnection()` to borrow a new handle.

**3. Does `DataSource` mean a pool is being used?**

No. `DataSource` only standardizes the mechanism for obtaining connections; pooling depends on the specific implementation and configuration.

**4. Why do `PreparedStatement` or `ResultSet` also need to be closed even when `Connection` is in try-with-resources?**

Because they hold their own resources such as cursors/statement handles. Closing early reduces resource retention and clarifies lifecycles; you should not rely entirely on indirect cleanup by the connection or pool.

**5. Can an uncommitted transaction be safely “resolved” with `setAutoCommit(true)` right before close?**

No. Switching auto-commit from off to on can commit pending changes. You need to commit or rollback according to business outcome before returning the handle.

**6. If a pool runs out of connections, is increasing `maxPoolSize` always the solution?**

No. You must inspect connection leaks, handle hold times, slow queries, DB locks, total connections across instances, and DBMS capacity.

**7. Why shouldn't a new request rely on `setSchema(...)` configured by a previous request?**

Because the pool may reset the session or provide a different physical session. Relying on session state across borrows makes outcomes dependent on the pool and scheduling.

**8. If `commit()` fails due to connection loss, the pool can issue a healthy connection again; so can we immediately resend the write operation?**

Not necessarily. The previous commit outcome may be unknown; a new healthy connection does not prove the old transaction was not confirmed. You must use idempotency/reconciliation according to business requirements.

## 16. Checklist When Using a Pooled DataSource

- Is `DataSource` **actually** configured with a pool, and is it clear who creates and shuts down the pool?
- Does every `getConnection()` have `try-with-resources` or `finally` guaranteeing `close()` on all paths?
- Does the code **avoid** sharing open `Connection`, `PreparedStatement`, or `ResultSet` across independent requests/threads?
- For multi-step transactions, is **the same connection** used, with `setAutoCommit(false)` at the right time, commit on success, and rollback on failure?
- Is **closing the logical handle** distinguished from **closing the physical connection**, without trying to reuse closed handles?
- Are properties such as auto-commit, isolation, read-only, schema, catalog, and specific session state managed per pool/DBMS contract?
- Are active, idle, pending, borrow latency, hold time, borrow timeout, and broken-connection cases measured?
- Is holding connections during non-transaction CPU/HTTP/user-wait work avoided?
- Are mid-transaction failure flows, rollback failures, indeterminate commit errors, and broken physical connection eviction tested?
- Are there integration tests confirming handles are returned on both success and exception paths?

**Key takeaway:** `DataSource.getConnection()` **borrows** a connection handle; `PreparedStatement` and `ResultSet` use resources within that borrow; `Connection.close()` **ends the borrow** and in a pooling model usually **returns the logical handle to the pool**. The pool is responsible for managing physical connections and reusability, while the application must close handles promptly, end transactions explicitly, and not rely on leftover session state from a previous request. That is the foundation of safe, stable, and efficient JDBC when multiple requests access a database concurrently.
