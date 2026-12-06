# Detecting Connection, Statement, and ResultSet Leaks in JDBC

## 1. What Is a JDBC Resource Leak?

JDBC (Java Database Connectivity) provides Java's standard API for accessing relational databases. Each SQL request can use multiple resources across the application, JDBC driver, and database management system (DBMS): network connections, sessions, statements, cursors, data buffers, or transaction state.

A **JDBC resource leak** occurs when the application finishes using a resource but fails to close or return it to the proper managing layer. The most critical resources to monitor are:

- **`Connection`:** represents a database access session. A directly opened connection typically holds a socket and DBMS session; a connection obtained from a pool is a resource *lease* that must be returned.
- **`Statement`, `PreparedStatement`, `CallableStatement`:** represent SQL execution objects. The driver/DBMS may retain state or resources while a statement remains open.
- **`ResultSet`:** represents rows returned by a query. Depending on the driver, it may involve a server-side cursor, buffers, and resources that need releasing when reading finishes.

A Java method returning does not mean every resource borrowed by that method has been closed. The garbage collector primarily manages Java memory; **do not rely on GC, finalizers, or garbage-collection timing to release JDBC resources**. Resource lifecycles must be actively managed.

For example, an API may work normally under light traffic, then after several hours start throwing connection exhaustion errors: if every request borrows a connection from the pool and forgets to call `close()`, connections gradually cease to be available for new requests.

## 2. Resource Chain and Closing Relationships

Typically, an application opens a connection, creates a statement, runs SQL, and obtains a `ResultSet`. Each object has its own usage scope:

```mermaid
flowchart TD
    A["DataSource or DriverManager"] --> B["Connection"]
    B --> C["PreparedStatement / Statement"]
    C --> D["ResultSet"]
    D --> E["Process each row"]
    E --> F["close ResultSet"]
    F --> G["close Statement"]
    G --> H["close Connection / return to pool"]
```

**General rule:** a resource created later should normally be closed earlier. Java supports this rule via `try-with-resources`; resource variables are automatically closed in **the reverse order of declaration**.

Several JDBC actions help release associated resources:

| Action | Meaning in JDBC |
| --- | --- |
| `ResultSet.close()` | Releases resources attached to that result set when no longer needed |
| `Statement.close()` | Releases statement resources; the current `ResultSet` created by it is also closed |
| Executing new SQL on the same `Statement` | Normally the statement's current `ResultSet` is closed; unsuitable if you still need to read it |
| `Connection.close()` | Releases JDBC connection resources; with a pool, usually returns the borrow lease to the pool |
| `commit()` / `rollback()` | Ends the transaction; **does not replace** closing the active JDBC handles in use |

Although closing a statement or connection may cause underlying resources to close, **you should still explicitly close each `ResultSet`, `Statement`, and `Connection` that your code owns**. This makes lifecycles readable, releases resources sooner, and reduces reliance on driver-specific details.

## 3. Distinguishing Real Leaks from Legitimately Active Resources

Not every open connection is a leak. A system may keep multiple **idle connections in a pool** for reuse, or have legitimately slow queries currently executing. You must distinguish:

| Situation | Is it a leak? | Reason |
| --- | --- | --- |
| Pool has 10 idle connections ready to serve requests | Not necessarily | This may simply be the physical connection count maintained by pool configuration |
| One request is running slow SQL and still borrowing a connection | Inconclusive | Could be valid work, a slow query, or a transaction held too long |
| Method returned while still holding a borrowed connection with no owner left | Usually yes | There is no clear path closing/returning the resource |
| Request threw an exception before calling `connection.close()` | High risk | The error branch may have skipped the closing operation |
| Iterating a large `ResultSet` for several minutes | Inconclusive | Could be valid streaming, though cursor hold time must be monitored |
| Every API call increases borrowed connections without dropping when requests finish | Strong signal | Must inspect acquire/release paths and actual activity |

The following signs are **symptoms**, not solitary proof of a leak:

- Requests wait to acquire a connection from the pool and then time out, even though the DBMS has not necessarily hit its physical connection limit.
- The number of borrowed (*active/in-use*) connections rises steadily and fails to return to normal levels after load drops.
- Open sessions/cursors/statements in the DBMS grow abnormally, if the DBMS supports observing those metrics.
- Driver memory or DBMS-side resources increase over time; the application experiences frequent GC or new queries slow down.
- Restarting the application makes symptoms temporarily disappear, only to reappear after a comparable number of requests.

Conversely, a pool configured to keep many physical connections pre-opened does not necessarily have a problem, since **open physical connections** differ from **unreturned borrow leases**.

## 4. Common Patterns That Leak `Connection`

### 4.1. Omitting `close()` on the success path

The following snippet borrows a new connection on every call and never returns it:

```java
// BAD EXAMPLE: does not close connection acquired from DataSource.
public int countOrders(DataSource dataSource) throws SQLException {
    Connection connection = dataSource.getConnection();
    try (PreparedStatement statement = connection.prepareStatement(
            "SELECT COUNT(*) FROM orders");
         ResultSet rows = statement.executeQuery()) {
        rows.next();
        return rows.getInt(1);
    }
}
```

`PreparedStatement` and `ResultSet` are closed automatically, yet **`Connection` is not in the resource list**, so it stays held after the method returns. When using a connection pool, every request can consume another borrow lease.

Fix: place the connection inside `try-with-resources` so it is returned on both the success path and exception path:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public class OrderCounter {
    public static int countOrders(DataSource dataSource)
            throws SQLException {
        String sql = "SELECT COUNT(*) FROM orders";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql);
             ResultSet rows = statement.executeQuery()) {
            if (!rows.next()) {
                throw new SQLException("COUNT query returned no rows");
            }
            return rows.getInt(1);
        }
    }
}
```

At the end of the block, Java sequentially calls `rows.close()`, `statement.close()`, and then `connection.close()`. If code inside the block throws an exception, those close calls are still attempted.

### 4.2. Closing only on the success path, forgetting the error branch

```java
// BAD EXAMPLE: a SQLException can skip close().
Connection connection = dataSource.getConnection();
PreparedStatement statement = connection.prepareStatement(sql);
statement.executeUpdate();
statement.close();
connection.close();
```

If `prepareStatement()` or `executeUpdate()` throws an error, the `close()` lines below will not run. `try-with-resources` is the fundamental solution. In legacy code forced to use `finally`, close each resource in safe branches and ensure a close error on the first resource does not prevent closing remaining resources.

## 5. `Statement` and `PreparedStatement` Leaks

When a service shares a connection managed by an upper layer, it is still responsible for closing statements it creates itself:

```java
// BAD EXAMPLE: statement is not closed.
public void updateStatus(Connection connection, long id)
        throws SQLException {
    PreparedStatement statement = connection.prepareStatement(
        "UPDATE orders SET status = ? WHERE id = ?");
    statement.setString(1, "DONE");
    statement.setLong(2, id);
    statement.executeUpdate();
}
```

If the service runs repeatedly inside a long transaction or on a long-lived connection, statements can accumulate resources before the connection closes.

Fix by **closing the statement where it is created** while preserving the caller's ownership of the connection:

```java
public void updateStatus(Connection connection, long id)
        throws SQLException {
    String sql = "UPDATE orders SET status = ? WHERE id = ?";

    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setString(1, "DONE");
        statement.setLong(2, id);
        statement.executeUpdate();
    }
}
```

In this example, the service **does not close `connection`** because the connection was passed in by the caller. The caller or transaction manager must decide when to close/return the connection to the pool. This is an important ownership split: each layer closes only the resources it owns, avoiding having a repository accidentally close a transaction still in use at a higher layer.

Other common mistakes:

- Creating statements in a loop but closing only the last one; each iteration needs a clear lifecycle.
- Failing to close a statement on early exit via `return`, `break`, or exception.
- Keeping a statement in a singleton/service shared across requests; JDBC statements are not safe by default for concurrent use from multiple threads.
- Confusing closing `ResultSet` with the statement already being closed; the two resources have separate lifecycles.

## 6. `ResultSet` and Cursor Leaks

A `ResultSet` can be tied to a cursor and buffers on the driver/DBMS side. If code reads only a few rows and drops the reference without closing `ResultSet`, associated resources may persist longer than intended.

Risky example:

```java
// BAD EXAMPLE: ResultSet is not explicitly closed.
PreparedStatement statement =
        connection.prepareStatement("SELECT id FROM orders");
ResultSet rows = statement.executeQuery();
if (rows.next()) {
    System.out.println(rows.getLong("id"));
}
// No close() for rows or statement.
```

Fix using nested resources to process `ResultSet` right away:

```java
String sql = "SELECT id FROM orders ORDER BY id";
try (PreparedStatement statement = connection.prepareStatement(sql);
     ResultSet rows = statement.executeQuery()) {
    while (rows.next()) {
        long id = rows.getLong("id");
        processOrder(id);
    }
}
```

In this example, `processOrder(long)` represents business processing defined by the application. The connection remains owned by the caller and is not closed in this block.

**Note:** JDBC specifies that closing a `Statement` closes the current `ResultSet` created by that statement. However, that is no reason to skip managing `ResultSet`: closing promptly when no longer needed shortens cursor hold time and clarifies resource scope.

### 6.1. Do not return a live `ResultSet` outside the scope that closed the statement

The opposite bug to a leak is **closing too early**:

```java
// BAD EXAMPLE: ResultSet is returned, yet statement has been closed.
public ResultSet findOrders(Connection connection) throws SQLException {
    try (PreparedStatement statement = connection.prepareStatement(
            "SELECT id FROM orders")) {
        return statement.executeQuery();
    }
}
```

When exiting the block, `statement.close()` closes `ResultSet`. The caller receives an unusable object. If you want to pass data across service boundaries, map rows into DTOs/records or use a callback executing within the open scope; do not pass a live `ResultSet` to another layer without clearly defining ownership of the statement and connection.

## 7. `try-with-resources`: The Most Important Preventive Measure

In Java, resources implementing `AutoCloseable` can be declared in `try-with-resources`. `Connection`, `Statement`, and `ResultSet` all satisfy this condition.

Example with a complete lifecycle:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public class CustomerLookup {
    private final DataSource dataSource;

    public CustomerLookup(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public String findEmail(long customerId) throws SQLException {
        String sql = "SELECT email FROM customers WHERE id = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, customerId);

            try (ResultSet rows = statement.executeQuery()) {
                if (!rows.next()) {
                    return null;
                }
                return rows.getString("email");
            }
        }
    }
}
```

Safety properties:

1. The connection closes even when there is no matching customer and the code returns `null` early.
2. If `prepareStatement` or `executeQuery` throws `SQLException`, resources created beforehand are still closed.
3. `ResultSet` closes before `PreparedStatement` and `Connection`.
4. Each method invocation owns an independent connection borrow; no connection is stored in a singleton field.

### 7.1. What if both SQL execution and resource closing fail?

Java keeps the exception thrown inside the `try` body as the primary error and stores errors occurring during resource closing as **suppressed exceptions**. They can be inspected via `Throwable.getSuppressed()`:

```java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.executeUpdate();
} catch (SQLException error) {
    System.err.println("Primary error: " + error.getMessage());
    for (Throwable suppressed : error.getSuppressed()) {
        System.err.println("Error closing resource: "
                + suppressed.getMessage());
    }
    throw error;
}
```

This snippet assumes `sql` and `dataSource` are available. When inspecting errors, do not log parameters containing sensitive data or database credentials. Suppressed exceptions help because a connection-close error could mask information if legacy code used a careless `finally` block.

## 8. Monitoring the Connection Pool to Spot Leaks

In production applications, the connection pool is often the first observation point. Different pool libraries name metrics differently, yet metrics can be grouped as follows:

| Metric | Meaning | Interpretation |
| --- | --- | --- |
| Active / in-use connections | Connections currently borrowed by the application | Rising with load is normal; failing to drop once load recedes requires investigation |
| Idle / available connections | Connections free to serve requests | Idle dropping to 0 while active hits the limit signals exhaustion of capacity |
| Pending / waiting requests | Requests waiting to acquire a connection | Spikes may come from leaks, slow SQL, long transactions, or an undersized pool |
| Acquisition wait time | Time spent waiting to borrow a connection | Reflects pool pressure and return rate |
| Connection usage / borrow duration | How long a single borrow lease is held | Abnormal if requests finish quickly yet connections stay held long |
| Timeout acquiring connection | Borrow found no connection available within timeout | Symptom of pool exhaustion, does not yet identify root cause |

**Necessary warning:** "Pool active reached maximum" is not enough to conclude a leak. If the database is slow or traffic spikes, many connections may be serving legitimate work. Combine pool metrics with request rate, SQL execution time, transaction duration, and session state in the DBMS.

### 8.1. Using the pool's leak detection feature

Some connection pools include **leak detection**: when a connection is borrowed longer than a threshold, the pool logs a warning with the stack trace of where it was borrowed. For example, with **HikariCP**, the setting is typically named `leakDetectionThreshold`, in milliseconds:

```properties
# Illustrative example while investigating; tune for actual workload.
leakDetectionThreshold=30000
```

The value above illustrates a 30-second threshold and only applies when placed in the proper configuration for your HikariCP version. Actual runtimes of long reports may be legitimate; a warning after 30 seconds is a **lead to investigate**, not proof of a leak. Logging many stack traces also carries operational overhead, so configure it according to environment and diagnostic goals.

Specifically, pool-level leak detection observes **unreturned connections**. It does not automatically pinpoint every `Statement` or `ResultSet` held too long inside a connection still legitimately in use.

## 9. Observing Statements, Cursors, and Sessions in the Database

When pool metrics do not fully explain symptoms, cross-check DBMS-side information:

- Active and waiting sessions.
- Long-running queries, queries waiting on locks, or sessions in an open-transaction state.
- Open cursor/statement counts if the DBMS provides corresponding metrics or system views.
- Transaction duration, temporary resources, and related I/O activity.

Every DBMS has its own monitoring tools; you cannot assume the same inspection query works across PostgreSQL, Oracle, MySQL, and SQL Server. For example, PostgreSQL provides system views such as `pg_stat_activity` to inspect sessions and query states; other DBMSs have equivalent tables, views, or tools.

Correlate by **timestamp, request ID, and connection/session ID** whenever possible. For instance, a request that already ended in application logs while the DBMS session still holds an open transaction for minutes may point to a missing close/rollback path or another component owning that session.

Do not blindly terminate all open sessions based solely on a rising chart: idle pooled connections and valid business transactions can be disrupted. Locate the faulty session first and determine an operationally safe handling plan.

## 10. Step-by-Step Diagnostic Workflow When a Leak Is Suspected

A practical investigation workflow starts from measurable symptoms and narrows down to the responsible code path:

### Step 1 — Confirm the symptom and timing

Record error timestamps, affected endpoints/jobs, connection-acquisition timeout messages, request volume, SQL latency, and in-use/idle connection counts. Note whether the issue occurs as load rises or persists after load drops.

### Step 2 — Distinguish leaks from long-running work

If many slow queries, locks, or long transactions are genuinely active, prioritize determining why they hold connections so long. If active count climbs with every batch of requests and **is not returned** once requests complete, the evidence for a leak is much stronger.

### Step 3 — Locate connection acquisition sources

Find call sites of `DataSource.getConnection()` or `DriverManager.getConnection()`. Inspect every exit path: success, early `return`, validation errors, SQL errors, timeouts, task cancellations, and asynchronous callbacks. Verify who owns the connection on each code path.

### Step 4 — Inspect statements and result sets

For every `prepareStatement` / `createStatement` and `executeQuery`, locate its `try-with-resources` scope or equivalent closing mechanism. Watch for statements created inside loops, cursors returned to other layers, and partially read results.

### Step 5 — Check transactions and the pool

Verify `commit()` / `rollback()`, transaction duration, whether a connection is shared across threads, and whether the pool logs stack traces for overly long borrows. If errors occur only with pooled connections, check pool configuration and how the framework manages transactions.

### Step 6 — Reproduce under control and verify

Repeatedly execute both successful and failing requests in a test environment. Observe active connections rising during execution and returning to baseline after requests end. Verify statement/cursor counts stabilize within reasonable driver/DBMS limits. Do not test only a happy-path request: many leaks appear exclusively on rare exception branches.

```mermaid
flowchart TD
    A["Pool timeout / rising cursors / unreturned resources"] --> B["Measure active, idle, pending, and latency"]
    B --> C{"Are valid queries or transactions genuinely running long?"}
    C -- "Yes" --> D["Investigate SQL, locks, transactions, processing speed"]
    C -- "No / unexplained" --> E["Trace getConnection, executeQuery call sites"]
    E --> F["Check success and exception paths"]
    F --> G["Fix ownership and try-with-resources"]
    G --> H["Replay load, verify resources are returned"]
    D --> H
```

## 11. Notes on Large Queries, Streaming, and Asynchronous Processing

Reading a `ResultSet` row by row can save application memory, yet **can hold the connection and cursor throughout the entire reading process**. If each row calls an external HTTP API, writes slowly to a file, or waits on a user, a connection can be held far too long even though the application did not forget to close it.

Example with a resource-hold-time issue:

```java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(
             "SELECT id FROM orders ORDER BY id");
     ResultSet rows = statement.executeQuery()) {
    while (rows.next()) {
        callSlowExternalService(rows.getLong("id"));
    }
}
```

This example assumes `callSlowExternalService(long)` is a slow I/O operation. Resources here **are closed properly**, yet only after processing every single row; pressure on the pool can still be severe.

Improvements depend on the problem:

- Query only needed columns, limit results, or split work into smaller SQL pages/chunks where appropriate.
- Convert `ResultSet` data into small DTOs/batches, close JDBC resources, and only then call external systems.
- Use `setFetchSize` and cursors/streaming per driver documentation for large row counts; understand that fetch size is a **hint**, and does not automatically cap total rows or shorten connection ownership.
- Set query timeouts, bound transaction duration, and design task cancellation; close resources on cancelled branches too.

### 11.1. Do not pass live JDBC handles across asynchronous boundaries

If a method returns a `Stream<T>` or callback using `ResultSet` directly inside, the caller must clearly know **when the stream is consumed and who closes it**. A cursor-backed stream returned outward without an explicit closing contract very easily holds pool connections too long.

In code using thread pools or reactive APIs, avoid keeping a `Connection` or `ResultSet` open and handing it off to multiple independent threads. Traditional JDBC drivers typically expose blocking APIs and are not safe by default for concurrent access on a single connection.

## 12. Resource Ownership in Common Architectures

| Architecture | Who closes `Connection`? | Who closes `Statement` / `ResultSet`? |
| --- | --- | --- |
| Java script calling `DriverManager.getConnection()` | Code that creates and owns the connection | Code creating statement/result set |
| Service calling `DataSource.getConnection()` itself | Service returns connection to pool via `close()` | Service or helper directly creating handles |
| Repository receiving `Connection` from caller | Caller/transaction manager | Repository closes statement/result set it creates |
| Framework transaction management | Framework/transaction manager per framework contract | Framework or data-access layer per corresponding contract |
| API returning DTO from a single query | Component owning the query scope | Close all JDBC resources before returning DTO |

Do not create a `Connection` in a singleton's constructor and share it across all requests; doing so easily mixes ownership and transaction state. With a pool, borrow connections for the required scope and return them as soon as database work ends.

### 12.1. Transactions must end before closing the connection

If the application sets `connection.setAutoCommit(false)` itself, it must `commit()` on success or `rollback()` on failure **before** closing the connection. Per JDBC, closing a connection with an active transaction has implementation-dependent behavior; do not assume it always rolls back.

```java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);
    try {
        // Run statements in the same transaction.
        performDatabaseWork(connection);
        connection.commit();
    } catch (SQLException | RuntimeException failure) {
        try {
            connection.rollback();
        } catch (SQLException rollbackError) {
            failure.addSuppressed(rollbackError);
        }
        throw failure;
    }
}
```

This example assumes `performDatabaseWork(Connection)` runs SQL and **does not close the connection itself**. The current method owns its own connection obtained from `DataSource`; if running inside a framework already managing transactions, do not call `setAutoCommit`, `commit`, or `rollback` yourself on the framework's connection.

Even when rollback fails, the `try-with-resources` block still attempts to close the connection. A failed connection may need to be evicted or reset by the pool; this belongs to the specific pool's contract and health-check mechanism.

## 13. Common Misconceptions

| Misconception | Accurate explanation |
| --- | --- |
| Java has GC so connections do not need closing | GC does not guarantee timely release of sockets, sessions, and cursors |
| Only `Connection` needs closing, `ResultSet` does not matter | Closing each handle in its proper scope releases resources earlier and eases verification |
| Pool having 20 open connections means 20 leaked connections | Pool may intentionally keep 20 physical connections pre-opened for reuse |
| High pool active definitely means a leak | Slow SQL, long transactions, or traffic spikes can also cause high active counts |
| A leak warning definitely means `close()` was forgotten | Warnings are based on borrow duration; valid long-running queries also trigger them |
| Iterating `ResultSet.next()` row by row uses few resources | Driver may buffer data and connection/cursor remain held until closed |
| `Statement.close()` does not affect `ResultSet` | Closing a statement closes the current `ResultSet` it created |
| Calling `commit()` returns the connection to the pool | Commit ends the transaction, and does not replace `Connection.close()` |
| Mid-method exceptions are rare so don't need handling | Exception branches are a common leak source; use `try-with-resources` |
| Closing the connection in a repository is always right | If the connection is owned by caller/framework, the repository must not close it |
| Increasing pool size fixes a leak | A larger pool only delays resource exhaustion if code still fails to return connections |

## 14. Self-Check Questions

**Question 1.** A method uses `try-with-resources` for `PreparedStatement` and `ResultSet` but borrows `Connection` outside the block and forgets to close it. What resource can the method leak?

**Answer:** The unreturned connection borrow lease, especially noticeable with a connection pool. Closing statements/result sets does not substitute for `connection.close()`.

**Question 2.** The pool reports active hitting maximum and many requests time out acquiring a connection. Can you immediately conclude there is a connection leak?

**Answer:** Not yet. You must correlate request load, slow queries, long transactions, connection hold times, and whether active counts drop when work finishes.

**Question 3.** Why is returning a `ResultSet` out of a method while `PreparedStatement` is inside `try-with-resources` wrong?

**Answer:** The statement closes when the method exits, causing the current `ResultSet` to close as well. The caller receives an invalidated cursor. Read and map data while the scope is open.

**Question 4.** A query iterates over 1 million rows and calls an external HTTP API for each row. The code closes all resources properly, yet the pool frequently runs dry. Is this necessarily a leak?

**Answer:** No. This may be holding connections too long due to slow work. Split into batches, move non-DB processing outside, and shorten cursor open time.

**Question 5.** In a method receiving a `Connection` from a transaction manager, should you call `connection.close()` right after finishing a `PreparedStatement`?

**Answer:** Not unilaterally. Close the statement/result set you created yourself, while the connection remains the transaction manager's responsibility.

**Question 6.** When using `try-with-resources` and both the SQL statement and `close()` throw errors, how do you inspect the resource-closing error?

**Answer:** Inspect `Throwable.getSuppressed()` on the primary exception; Java records errors thrown while closing resources as suppressed exceptions.

## 15. Principles to Remember

**Detecting JDBC leaks requires combining operational signals with checking resource ownership in source code.** `Connection` must be closed/returned to the pool at the right owning layer; `Statement` and `ResultSet` should be closed immediately after finishing. `try-with-resources` is the default choice, yet you must still mind transactions, error handling, streaming, and resource-managing frameworks. A long-open resource can be a leak or legitimate slow work: rely on pool metrics, DBMS status, and execution branches to identify the cause.
