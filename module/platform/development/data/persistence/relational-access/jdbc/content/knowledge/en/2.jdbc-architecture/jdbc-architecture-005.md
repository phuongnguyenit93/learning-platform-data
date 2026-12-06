# Distinguishing Physical Connections and Logical Connections

## 1. Two Concepts in JDBC Architecture

**JDBC (Java Database Connectivity)** is Java's API for accessing relational databases. When an application uses a `Connection` to run SQL, what is visible in Java code is not necessarily the entire connection existing between the application and the database management system (DBMS).

In JDBC architecture, especially when a **connection pool** is present, we must distinguish:

- **Physical connection**: the actual connection resource maintained by the JDBC driver and the database management system to exchange SQL requests. Creating a physical connection typically requires establishing communication, authenticating, and allocating server-side resources.
- **Logical connection**: the `java.sql.Connection` object that application code receives and uses to execute SQL. When a pool is used, this object is usually a **handle/wrapper** representing temporary permission to use a physical connection.

These two concepts differ in **lifecycle and management responsibility**. The application opens/closes the logical handle per unit of work; the pool can keep the physical connection alive longer for reuse. A `Connection` in Java only exposes the JDBC contract, so **you cannot conclude it is a physical connection solely from the `Connection` type**.

> Rule of thumb: a physical connection is a *reusable resource*; a logical connection is *one usage turn of that resource by a piece of application code*.

## 2. Without a Pool: Lifecycles Almost Coincide

With typical direct connections via `DriverManager` or a non-pooled `DataSource`, each time a connection is opened, the driver normally establishes an actual connection to the DBMS:

```text
Java Application
     │
     │ DriverManager.getConnection(...)
     ▼
java.sql.Connection ─── JDBC driver ─── Actual DB connection ─── DBMS
     │
     │ connection.close()
     ▼
  Driver releases corresponding connection
```

Example opening a direct connection:

```java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.SQLException;

public class DirectConnectionExample {
    public static void connect(String url, String user, String password)
            throws SQLException {
        try (Connection connection =
                     DriverManager.getConnection(url, user, password)) {
            System.out.println("Received JDBC connection: " + !connection.isClosed());
            // Execute SQL with connection here.
        } // For a direct connection, close() normally closes the underlying DB connection.
    }
}
```

In this case, **the usage period of the `Connection` object and the lifetime of the physical connection closely align**. Closing `Connection` typically entails releasing the actual connection.

However, `DriverManager` is just a mechanism for finding a driver and obtaining a `Connection`; the API itself does not guarantee every driver or connection URL has exactly one network socket per Java object. Some systems use proxies, special transports, or custom connection management mechanisms. Therefore, understand "physical" as the actual connection resource managed by the driver/DBMS, not mechanically equating it one-to-one with a TCP socket.

## 3. With a Connection Pool: Lifecycles Are Decoupled

A **connection pool** stores already-created physical connections, lends usage rights to the application, and reclaims them when work finishes. Instead of creating and destroying a DB connection for every request, the pool tries to reuse existing resources.

```text
                       JDBC APPLICATION
                              │
                              │ dataSource.getConnection()
                              ▼
                      LOGICAL connection A
                        (Connection)
                              │ used in task A
                              ▼
                  ┌──────────────────────┐
                  │   CONNECTION POOL    │
                  │                      │
                  │ Physical 1: BORROWED │ ────► DBMS
                  │ Physical 2: READY    │ ────► DBMS
                  │ Physical 3: READY    │ ────► DBMS
                  └──────────────────────┘
                              ▲
                              │ connection.close()
                              │ returns usage rights

       Task B can later borrow Physical 1 via LOGICAL connection B.
```

Sequence of a connection borrow:

1. The application calls `dataSource.getConnection()`.
2. If the pool has an appropriate idle physical connection, it issues a logical `Connection` to the application. If none is ready and capacity remains, the pool may create a new physical connection.
3. The application uses the logical `Connection` to create `PreparedStatement`s, run SQL, and process results.
4. The application calls `connection.close()`, usually via `try-with-resources`.
5. The pool reclaims the resource, performs necessary cleanup or validation checks, and can make it available for another borrow.

**Core point:** in a normally operating pool, `close()` on the logical handle usually **ends the borrow**, rather than immediately closing the physical connection. The physical connection can remain alive in the pool to serve the next request. However, the pool can still genuinely close it upon detecting an error, exceeding max lifetime, needing to shrink idle connections, or shutting down the pool.

A physical connection is normally dedicated to **one borrow at a time**. Two tasks must not concurrently use one `Connection` handle to share transaction state; granting exclusive access per borrow is normally the pool's responsibility.

## 4. Comparison Table: Physical vs. Logical

| Criterion | Physical Connection | Logical Connection |
|---|---|---|
| Nature | Actual communication resource with the database | `Connection` object/handle used by the application |
| Managing component | Driver, pool, and DBMS | Application code within a unit of work; pool may provide a wrapper |
| Creation cost | Can take time for networking, auth, and DB resources | If borrowed from a pool with idle resources, usually faster than opening a new physical connection |
| Lifetime | Can span across multiple borrows | Usually short, bounded to a single operation/request/transaction |
| When application calls `close()` | May remain alive when pooled; normally closed if not pooled | Handle ends its valid usage period; no further queries may run through it |
| Reuse | Pool can reuse it for a new borrow | A handle after `close()` must not be reused |
| Visibility from Java code | Not necessarily represented directly by a public object | Usually received via `DataSource.getConnection()` or `DriverManager.getConnection()` |

Example: a web service handles 100 sequential read requests. If all requests acquire and return connections properly, the pool **can** serve many requests using far fewer than 100 physical connections. This does not mean the pool always keeps only one connection open: the number of connections needed depends on **concurrency**, configuration, and connection state.

## 5. `DataSource`, `ConnectionPoolDataSource`, and `PooledConnection`

In JDBC, three interfaces/classes relate directly to this architecture:

| API | Role |
|---|---|
| `javax.sql.DataSource` | Common entry point for **application code** to acquire a `Connection` via `getConnection()` |
| `javax.sql.ConnectionPoolDataSource` | Infrastructure API for a pool manager to create `PooledConnection` objects |
| `javax.sql.PooledConnection` | Represents a physical connection used in standard JDBC pooling; can provide a logical `Connection` via `getConnection()` and notify events related to usage turns |

In the standard JDBC pooling model, a pool manager may obtain a `PooledConnection` from a `ConnectionPoolDataSource`, hold it, and issue logical `Connection` handles to the application via a pool-backed `DataSource`. The pool listens for events such as handle closure or connection errors to manage resources.

```text
Application
   │
   └── DataSource.getConnection() ─────► Logical Connection
              ▲                                │
              │                                │ runs SQL
         Pool manager                         ▼
              │                         Physical connection ───► DBMS
              │
              └── ConnectionPoolDataSource / PooledConnection
                         (infrastructure mechanism that may be used)
```

Business applications **normally only need `DataSource` and `Connection`**, and should not coordinate `PooledConnection` directly or call `PooledConnection.close()` to return pool resources. Managing them belongs to the pool library/container.

Specifically, **`DataSource` does not automatically mean pooling**. The same `DataSource` interface can be implemented as non-pooled or pooled. To know whether `close()` returns a resource to a pool or closes it physically, check the **actual `DataSource` type and configuration**.

## 6. Example of Using a Logical Connection Properly

Suppose the application has configured and passed a `DataSource` to a data access class. The following code works with both pooled and non-pooled `DataSource`s:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import javax.sql.DataSource;

public class CustomerReader {
    private final DataSource dataSource;

    public CustomerReader(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public List<String> findCustomerNames() throws SQLException {
        String sql = "SELECT full_name FROM customers ORDER BY id";
        List<String> names = new ArrayList<>();

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql);
             ResultSet resultSet = statement.executeQuery()) {

            while (resultSet.next()) {
                names.add(resultSet.getString("full_name"));
            }
        }

        return names;
    }
}
```

Assume the `customers` table has columns `id`, `full_name` and `DataSource` is validly configured. Meaning of the snippet:

- `dataSource.getConnection()` is the moment the application **receives permission to use** a `Connection`. With a pool, this is normally a *borrow* operation.
- `prepareStatement`, `executeQuery`, and `next` operate through the borrowed logical handle itself; the application does not need to know which physical connection the driver uses to execute.
- Upon exiting `try-with-resources`, Java closes resources in reverse order: `ResultSet` → `PreparedStatement` → `Connection`.
- If `DataSource` is managed by a pool, calling `Connection.close()` **normally returns usage rights to the pool**. If `DataSource` is not pooled, the behavior is usually closing the actual connection.

Do not store `Connection` in a long-lived shared variable or return it outside once the `try-with-resources` block finishes. A closed `Connection` is no longer a valid handle to execute statements, even when the pool still keeps the underlying physical connection open.

## 7. What Happens When `close()` Is Called?

The method name is the same, but **the effect on physical resources can differ**:

```text
NOT POOLED                          POOLED

getConnection()                     getConnection()
   │                                   │
   ▼                                   ▼
Connection + DB connection         Logical Connection → DB connection
   │                                   │
   │ close()                           │ close()
   ▼                                   ▼
Closes/releases DB connection      Returns handle to pool
                                       │
                                       ▼
                                   DB connection may
                                   remain alive while idle
```

With pooled connections, the pool must also keep things safe for the next borrower. For example, if the previous task changed `autoCommit`, transaction isolation level, read-only mode, schema, or left an open transaction, subsequent borrows could be affected if state is not cleaned up properly.

A good pool typically implements **connection state reset**, closing leftover resources, rolling back unfinished transactions when needed, and discarding broken connections. However, **which properties are reset and how depends on the pool library, driver, and configuration**; do not assume every SQL session state created by the application (such as temporary tables or DBMS-specific session variables) automatically reverts to default.

Therefore, application code still bears responsibility for:

1. **Explicitly ending transactions** with `commit()` or `rollback()` before returning the connection.
2. **Closing `ResultSet`, `Statement`, and `Connection` within scope**, preferring `try-with-resources`.
3. **Never reusing a closed logical handle**, and never passing that handle across concurrently executing tasks.
4. **Never relying on leftover session state from a previous borrow**, even if borrows may share the same physical connection.

Example transaction management skeleton on a handle borrowed from `DataSource`:

```java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);

    try {
        // Execute statements of the same transaction here.
        // Each Statement/ResultSet still needs to be closed properly.
        connection.commit();
    } catch (SQLException | RuntimeException error) {
        try {
            connection.rollback();
        } catch (SQLException rollbackError) {
            error.addSuppressed(rollbackError);
        }
        throw error;
    }
} // Handle is closed/returned to pool after transaction ends.
```

The snippet assumes it sits inside a method declaring `throws SQLException`. When using a transaction-managing framework, follow the framework's transaction mechanism instead of interfering against the transaction scope coordinated by the framework.

## 8. How Many Physical Connections Does a Pool Have, and How Many Logical Borrows?

Suppose a pool is configured with **at most 3 physical connections**. Three independent requests execute SQL concurrently:

| Moment | Physical Connections Borrowed | Physical Connections Idle | Interpretation |
|---|---:|---:|---|
| A borrows | 1 | Depends on pool | A receives a logical handle |
| B and C also borrow | 3 | 0 | Three handles may use three physical connections |
| D also requests a connection | 3 | 0 | D normally waits for a resource return or hits pool timeout |
| A closes handle | 2 | 1 | Pool can reissue the resource to D |
| B, C, and D finish in turn | 0 | Depends on config | Pool may keep idle connections or close some |

This is only an **illustrative scenario** of a three-connection-limited pool. Initial connection opening time, minimum connections, timeouts, validation, and idle connection closing policies are determined by the pool library.

Practical consequences:

- Pools help **reduce how often physical connections are established**, typically improving latency and DB efficiency for applications with many requests.
- Pools **do not remove DBMS connection limits**. Over-sizing the pool can increase pressure on the server.
- If application code forgets to `close()` a handle, the pool can gradually **run out of available connections** (*connection leak*), even when some handles are no longer doing useful work.
- With multiple application instances, total physical connections at the DB side can approximate the sum across active pools, not just a single instance's pool size.

Specifically, **you cannot look at the number of logical `Connection` objects created over a period and directly deduce the number of physical connections**. Ten thousand sequential borrows can repeatedly use just a handful of physical connections; conversely, many concurrent requests can force the pool to open more connections up to the configured limit.

## 9. When a Physical Connection Encounters a Failure

Having a pool does not guarantee physical connections always remain usable. The DB server may restart; the network may drop; a proxy or DBMS may actively close idle connections. The pool can validate connections on borrow or while idle, evict faulty connections, and create new ones according to configured policy.

JDBC provides `Connection.isValid(int timeout)` to ask the driver whether a connection is still valid. However, a check result at one instant **does not guarantee the connection will still work on the next SQL statement**. The application must still handle `SQLException` when operations fail.

When a connection error occurs:

- **The active logical handle** may fail to execute the next SQL statement and must terminate via error handling.
- **The corresponding physical connection** may be marked broken and discarded by the pool instead of reused.
- **A new borrow** may receive a different physical connection or wait for the pool to recreate a resource.
- **The execution status of a write operation or transaction** may be uncertain if the error occurred mid-communication; do not automatically rerun write commands just because you got a new `Connection`.

That is why logging handle borrow/return duration, active/idle connection counts, waiting requests, and connection errors is usually far more useful than comparing object addresses or `hashCode()` of `Connection` objects. **Two different handles can successively use the same physical connection; two similar-looking handles do not prove they use the same DB session.**

## 10. Common Misconceptions

| Misconception | Accurate Explanation |
|---|---|
| "Calling `getConnection()` creates a new TCP connection." | With a pool, it usually just borrows a logical handle over an existing physical connection. |
| "`Connection.close()` always closes the socket to the DB." | With a pool, it normally returns the handle; closing the physical connection is managed by the pool. |
| "Using `DataSource` definitely means there is a connection pool." | `DataSource` is just an interface; check the specific implementation and configuration. |
| "A handle after `close()` still works because the physical connection is open." | The logical handle has ended its usage turn and must not execute further SQL. |
| "A `Connection` can be saved in a global variable for all threads to share." | A handle holds transaction/session state and should be scoped to a unit of work; never share one handle concurrently. |
| "The pool fixes all SQL state automatically so `rollback()` isn't needed." | The application must end transactions properly; reset extent depends on the pool and driver. |
| "Identical `hashCode()` means using the same physical connection." | Java wrapper hashes or identities are not proof of the underlying physical DB session. |
| "A pool of 20 connections means the DB always has exactly 20 sessions." | Actual physical counts vary with creation, idle retention, and eviction policies. |

## 11. Self-Check with a Scenario

Suppose an application uses a pooled `DataSource` and executes:

```java
Connection first = dataSource.getConnection();
first.close();

Connection second = dataSource.getConnection();
try {
    // Run SQL with second.
} finally {
    second.close();
}
```

The correct conclusions are:

1. `first` and `second` represent **two distinct logical borrows**.
2. After `first.close()`, you must not use `first` to execute any further SQL.
3. The pool **may** give `second` the same physical connection that `first` used, though there is no guarantee it is the old physical connection.
4. When `second.close()` completes, the underlying physical connection may remain alive to serve the next borrow.
5. Using `first == second` or `hashCode()` alone cannot determine whether the physical connection was reused.

In real application code, use `try-with-resources` for **both** borrows so connection return happens even if an exception occurs.

**Takeaway:** `Connection` is the JDBC interface that application code sees. In connection pooling, a **logical connection** is a handle scoped to a unit of work, whereas a **physical connection** is the real connection resource managed by the pool/driver that can serve multiple sequential borrows. Understanding this distinction helps close resources properly, manage transactions safely, and size pools for application load.
