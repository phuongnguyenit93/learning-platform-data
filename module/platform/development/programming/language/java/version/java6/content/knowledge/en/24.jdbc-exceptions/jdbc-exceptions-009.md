# StatementEventListener and PreparedStatement Events in a Pool

## 1. Why Does JDBC Need a Separate Listener for PreparedStatement?

In Java, an application typically acquires a `Connection` from a `DataSource`, creates a `PreparedStatement`, binds parameters, executes, and closes the statement via `try-with-resources`. If the system uses a **connection pool** and a **statement pool**, calling `close()` in the application does not necessarily destroy the driver's underlying physical prepared statement resources immediately. The pooling layer may want to **reuse the underlying prepared statement** to save SQL preparation overhead.

However, a dangerous scenario arises: a previously cached prepared statement can **become invalid** after DDL, metadata/schema changes, session state changes, or when the driver detects a vendor-specific reason. If the pool hands out an invalid statement, the next query will fail. The pool needs notification **when a prepared statement is closed or when the driver determines it is invalid**.

JDBC provides two standard APIs for this exact problem:

- `javax.sql.StatementEventListener`: interface receiving two callbacks, `statementClosed(StatementEvent)` and `statementErrorOccurred(StatementEvent)`.
- `javax.sql.StatementEvent`: event carrying the **source PooledConnection**, the **related PreparedStatement**, and, if any, the **SQLException the driver is about to throw**.

Listeners are registered **on `javax.sql.PooledConnection`**, not directly on a `PreparedStatement` and not on every `DataSource`.

The lesson **“StatementEventListener and PreparedStatement Events in a Pool”** belongs to the **JDBC Exceptions** topic, so the focus covers:

1. Mechanism and both callbacks, especially the meaning of **driver-detected invalidation**.
2. Distinguishing closing a statement from a statement becoming invalid; distinguishing statement errors from ordinary query errors and connection errors.
3. Lifecycle of `PooledConnection` / logical `Connection` / `PreparedStatement` and the role of cache invalidation.
4. `StatementEvent.getSource()`, `getStatement()`, `getSQLException()`.
5. Capability `DatabaseMetaData.supportsStatementPooling()` and the **hint** `Statement.setPoolable(boolean)`.
6. Writing observer/pool integration, handling cache eviction, and registering/unregistering listeners at the right time.
7. Common mistakes, concurrency/resource ownership, how to test with Java 17+, and verification against real drivers/pools.

**Scope of the lesson:** Current Java SE includes these interfaces and they are **not legacy APIs to avoid**. However, ordinary applications **do not usually need to implement StatementEventListener themselves**: this is primarily an infrastructure/pool manager API. Many pools/drivers have their own prepared statement caching mechanisms; do not infer they all emit `StatementEvent`s in the same way merely because an application uses `PreparedStatement`.

The main example `StatementPoolingEventsDemo.java` is a Java 17+ program **requiring no external database/driver**. It simulates events via dynamic proxies, compiles with `javac --release 17`, and ran on OpenJDK 24 with **41/41 assertions PASS**. It verifies the API contract and event routing logic; it does not pretend to implement a real physical prepared-statement cache.

## 2. Distinguishing Connection Pools from Statement Pools

### 2.1. Connection Pools Reuse Physical Connections

In a pooled JDBC architecture:

```text
Application
     |
     | DataSource.getConnection()
     v
Logical Connection handle (Connection)
     |
     | delegate / proxy
     v
PooledConnection (physical resource managed by pool)
     |
     v
JDBC driver / database session
```

`javax.sql.PooledConnection` represents the pool's physical connection source. The application normally receives only a **logical `Connection` handle** and calls `Connection.close()` when finished. For a pool, closing the logical handle usually **returns the physical connection to the pool** rather than directly closing the socket.

Conversely, `PooledConnection.close()` closes the **physical connection** managed by the pool. Per Javadoc, ordinary applications do not call this method themselves; the pool manager calls it during shutdown or when the physical connection is no longer usable. Never hold a reference to infrastructure's `PooledConnection` and close it in business code.

### 2.2. Statement Pools Reuse Underlying Prepared Statements

If the pool supports pooling/caching prepared statements:

```text
Connection (logical, borrowed)
     |
     v
PreparedStatement (logical, used by request)
     |
     v
Prepared statement entry owned by statement pool
     |
     v
Driver/database prepared statement resource
```

When the application calls `PreparedStatement.close()`, a statement pool can:
- Close the logical handle (the caller must not reuse it).
- Record that the entry is eligible as a cache candidate.
- Reset parameters, result sets, timeouts, fetch settings, and state depending on implementation.
- Reuse or evict the cache entry according to capacity, schema, session, and invalidation policies.

**Do not think** that the same closed Java `PreparedStatement` object is handed back to the application as if unclosed. The API still considers the logical handle closed; the pool can create **a new logical handle** pointing to the reused physical resource.

### 2.3. Two Different Event Levels

| Management Level | Listener | Event | Purpose |
| --- | --- | --- | --- |
| Connection pool | `ConnectionEventListener` | `ConnectionEvent` | Logical connection closed / connection error, so pool manages physical connections |
| Prepared-statement pool | `StatementEventListener` | `StatementEvent` | PreparedStatement closed / driver detects statement invalid |
| Business layer | Not required to use the two listeners above | `SQLException` on JDBC calls | Business layer handles errors/transactions/retries |

The two event types **do not replace each other**. `statementErrorOccurred` does not by default report that the physical connection is dead, and `connectionErrorOccurred` does not mean “a single prepared statement became invalid”.

## 3. What Does `javax.sql.StatementEventListener` Contain?

Java SE 26 Javadoc defines:

```java
public interface StatementEventListener
        extends java.util.EventListener {

    void statementClosed(StatementEvent event);

    void statementErrorOccurred(StatementEvent event);
}
```

This is an illustrative interface signature; in Java code use the built-in type from `javax.sql`, do not redefine it.

A listener must implement **both abstract methods**, so it is not a single-method `@FunctionalInterface` lambda.

### 3.1. `statementClosed(StatementEvent event)`

The driver invokes this callback when it detects a **PreparedStatement has been closed** and a listener is registered on the related `PooledConnection`.

In a pool, the callback informs the manager that a logical prepared statement is no longer held by a borrower, allowing **cache candidate / release / eviction** processing to begin.

**Do not automatically assume** every closed statement is immediately cached:
- The cache may be disabled or full.
- The statement may be unsuitable for caching.
- The application may have called `setPoolable(false)`.
- The statement may already have been invalidated earlier.
- Driver/pool may impose vendor-specific restrictions.

The callback reports only the **close event**, not a guarantee of reuse.

### 3.2. `statementErrorOccurred(StatementEvent event)`

This callback fires when **the driver determines a PreparedStatement is invalid**. According to Javadoc, the driver calls this method **just before throwing the corresponding SQLException to the application**.

The pool layer can use the callback to:
- Mark the statement invalid.
- Evict the related cache entry.
- Avoid reusing that statement when the borrower calls close after the error.
- Ensure a stale prepared statement never returns to the cache.

**Important:** This is **not** a callback for *every* `SQLException` from every `PreparedStatement`.

For example, an `INSERT` violating a unique constraint may throw `SQLIntegrityConstraintViolationException`/`SQLException`, yet the prepared statement itself remains valid for a subsequent execution with different parameters. Drivers are not obligated to treat every SQL error as “statement invalidation” and emit `statementErrorOccurred`. Conversely, a DDL change invalidating a cached plan is a clear example cited by Javadoc.

Furthermore, `statementErrorOccurred` **does not handle the exception on the application's behalf**: the driver still throws `SQLException`, and the application must still catch/roll back/retry per business and transaction semantics.

## 4. What Data Does `StatementEvent` Carry?

A `javax.sql.StatementEvent` is a subclass of `java.util.EventObject` and provides:

| Method | Return Type | Meaning |
| --- | --- | --- |
| `event.getSource()` | `Object` | Source `PooledConnection` emitting the event |
| `event.getStatement()` | `PreparedStatement` | Statement that was closed or determined invalid |
| `event.getSQLException()` | `SQLException` | Exception the driver is about to throw, or `null` in close-only constructor |

Java SE constructors:

```java
new StatementEvent(PooledConnection source,
                   PreparedStatement statement);

new StatementEvent(PooledConnection source,
                   PreparedStatement statement,
                   SQLException exception);
```

**The first constructor** sets exception to `null` by default. **The second constructor** stores the passed exception. Passing `null` as the source PooledConnection throws `IllegalArgumentException`; an event must have a valid source.

Inside a callback, code typically reads:

```java
@Override
public void statementErrorOccurred(StatementEvent event) {
    PreparedStatement invalid = event.getStatement();
    SQLException error = event.getSQLException();
    Object source = event.getSource(); // PooledConnection
    // Pool-specific invalidation logic.
}
```

This is an **illustrative snippet inside a class implementing StatementEventListener**. Never arbitrarily invoke JDBC methods on `invalid`: the driver has already marked it invalid and may be in the middle of error handling. This info is for the pool to identify/evict, not for the callback to replay SQL.

### 4.1. `getSource` Is Not the PreparedStatement Itself

A common mistake is casting:

```java
PreparedStatement ps =
        (PreparedStatement) event.getSource();
```

This is an **anti-pattern**: `getSource()` is the event's **`PooledConnection`**, whereas `event.getStatement()` is the `PreparedStatement`. Use the right getter to avoid `ClassCastException` and invalidating the wrong resource.

### 4.2. SQLException in the Event vs Exception Received by the Application

For `statementErrorOccurred`, Javadoc states `getSQLException()` is the exception the driver **is about to throw**. In an implementation modeling this contract, the listener sees **the exact same exception object** before the caller catches it. This is tested in the full runnable program.

Listeners can log **SQLState**, vendor error code, and invalidation signals for diagnostics, while redacting SQL/parameter values containing sensitive data. Do not retain heavy `SQLException` objects in cache indefinitely; store only needed metadata.

## 5. Where Are Listeners Registered?

`PooledConnection` declares:

```java
void addStatementEventListener(StatementEventListener listener);

void removeStatementEventListener(StatementEventListener listener);
```

Infrastructure code example:

```java
PooledConnection physical = cpds.getPooledConnection();
StatementEventListener observer = new PoolStatementObserver();

physical.addStatementEventListener(observer);
try {
    // Pool manager operates logical Connections and statements.
} finally {
    physical.removeStatementEventListener(observer);
    physical.close();
}
```

**This is pseudocode/illustrative, not standalone.** `cpds` must be a real `ConnectionPoolDataSource` implementation and `PoolStatementObserver` your implementation. Production applications do not manage physical pools manually if a framework handles it; closing PooledConnection in `finally` here is the responsibility of the **pool manager after stopping lending**, not an action of a business request.

### 5.1. Register on `PooledConnection`, Not `DataSource`

`DataSource.getConnection()` returns a `Connection` to the application. Meanwhile, `ConnectionPoolDataSource.getPooledConnection()` is designed for connection-pool managers and returns a `PooledConnection`.

Do not write:

```java
// API error:
dataSource.addStatementEventListener(observer);
connection.addStatementEventListener(observer);
```

Because standard `DataSource` and `java.sql.Connection` **do not have** such methods. They are methods on **`javax.sql.PooledConnection`**.

### 5.2. Registering and Removing Listeners

The pool manager must remove registrations when no longer interested in events, especially when:
- The physical connection is closed/evicted.
- Pool shutdown/reconfiguration occurs.
- A listener is replaced by another instance.
- A monitoring/plugin layer is uninstalled.

Never leave dangling registrations if they hold references to the pool manager, metrics registry, or long-lived objects. If a listener is registered multiple times, semantics may depend on implementation; establish a clear registration policy and test it.

### 5.3. These Are `javax.sql` Interfaces, Not `jakarta.sql`

In Java SE 26, the package remains **`javax.sql`**, in module `java.sql`. The fact that other Jakarta EE APIs use the `jakarta.*` prefix **does not** rename these standard JDBC interfaces to `jakarta.sql`. Do not alter imports by guessing.

## 6. Two Events in Timeline Order

### 6.1. Normal Statement Close

```text
Application borrows logical Connection
              |
              v
   Connection.prepareStatement(sql)
              |
              v
       PreparedStatement
              |
              v
         execute...
              |
              v
   PreparedStatement.close()
              |
              v
   Driver detects statement close
              |
              v
 StatementEvent(source=PooledConnection,
                statement=that PreparedStatement,
                exception=null)
              |
              v
  listener.statementClosed(event)
              |
              v
   Pool considers cache/release
              |
              v
   Logical statement remains closed
```

The diagram illustrates JDBC's event mechanism. Exact ordering between event dispatch, cache reset, and physical cleanup can vary by driver/pool. **Do not** rely on the application receiving “advance notice” since this listener belongs to infrastructure and is invoked internally by the driver.

### 6.2. Invalid Prepared Statement

```text
Cached/borrowed PreparedStatement
              |
              v
      execute or related action
              |
              v
 Driver determines statement INVALID
              |
              v
 StatementEvent(source=PooledConnection,
                statement=invalid PreparedStatement,
                exception=SQLException)
              |
              v
listener.statementErrorOccurred(event)
              |
              v
Pool marks invalid / evicts cache entry
              |
              v
Driver throws corresponding SQLException
              |
              v
  Application catches SQLException
              |
              v
Rollback / retry / error response policy
```

**Core distinction:** the `statementErrorOccurred` callback runs **before** the exception is thrown to the application, letting the pool evict the invalid entry early. It does not mean the query “auto-retries and succeeds”, nor does it promise a failed update is side-effect-free.

### 6.3. Closing a Logical Connection

```text
Application: connection.close()
              |
              v
Driver/pool: ConnectionEvent
              |
              v
ConnectionEventListener.connectionClosed(...)
              |
              v
Physical connection recycled (pool-specific)
```

Do not confuse **connectionClosed** with **statementClosed**. Closing a connection does not automatically cause the listener to receive a separate `StatementEvent` for every SQL statement ever executed; that depends on driver/implementation and resource-close propagation.

## 7. `supportsStatementPooling` and `setPoolable`

Two related APIs that are **not the same** as statement events:

### 7.1. `DatabaseMetaData.supportsStatementPooling()`

```java
boolean supported =
        connection.getMetaData().supportsStatementPooling();
```

This value indicates whether the **DBMS + JDBC driver supports statement pooling capability** per metadata. It **does not prove**:
- The application enabled statement caching.
- The pool currently holds cache entries.
- A `StatementEventListener` is registered.
- Any specific prepared statement is guaranteed to be reused.
- Cache capacity has free space.

When using `supportsStatementPooling`, combine it with **pool configuration, driver documentation, metrics, and integration tests**.

### 7.2. `Statement.setPoolable(boolean)`

Java SE 26 Javadoc:

```java
statement.setPoolable(true);
boolean requested = statement.isPoolable();
```

`setPoolable` is a **hint/request** to the statement-pool manager; the manager **is free to ignore it**. It applies to internal driver statement caches as well as external statement caches.

JDBC defaults:
- Plain `Statement`: **not poolable** upon creation.
- `PreparedStatement`: **poolable** upon creation.
- `CallableStatement`: **poolable** upon creation.

Thus “PreparedStatement is poolable by default” **does not mean** all drivers/pools have prepared statement caching enabled or will reuse that object.

### 7.3. What Does `setPoolable(false)` Do?

If the application knows a statement is unsuitable for reuse, it can set:

```java
try (PreparedStatement ps =
        connection.prepareStatement("SELECT id FROM documents WHERE id = ?")) {
    ps.setPoolable(false);
    ps.setLong(1, documentId);
    try (ResultSet rs = ps.executeQuery()) {
        // Read results.
    }
}
```

This is an **integration snippet** requiring a real `connection/documentId` and DB. `false` is a hint, **not an absolute command**. The pool may decide to keep or discard the entry based on its configuration and policy.

Crucially: even if the hint is false, `PreparedStatement.close()` still closes the logical statement, and if infrastructure listens for `StatementEvent`, the close callback may still fire. **Pooling eligibility** differs from **event notification**.

## 8. Minimal Listener Implementation Pattern

An infrastructure listener can be written as:

```java
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.StatementEvent;
import javax.sql.StatementEventListener;

public final class LoggingStatementListener
        implements StatementEventListener {

    @Override
    public void statementClosed(StatementEvent event) {
        PreparedStatement statement = event.getStatement();
        // Mark logical statement closed; pool decides whether to reuse
        // its underlying physical cache entry. Do not execute it here.
    }

    @Override
    public void statementErrorOccurred(StatementEvent event) {
        PreparedStatement statement = event.getStatement();
        SQLException failure = event.getSQLException();

        // Invalidate matching cache entry in the pool's own bookkeeping.
        // Do not catch/suppress SQL exception for application.
        if (failure != null) {
            String sqlState = failure.getSQLState();
            int vendorCode = failure.getErrorCode();
            // Record safe diagnostics/metrics only, not raw parameters.
        }
    }
}
```

The code above is a **compilable Java class** (save as `LoggingStatementListener.java`), but it **does not emit events on its own** or create a database; it must be registered on a `PooledConnection` implementation.

Do not close `statement` yourself inside the `statementClosed` callback since it is already closing. Never call `statement.executeQuery()` inside `statementErrorOccurred` because the driver marked it invalid. In a real pool, cache invalidation must map to the exact statement entry of the exact physical connection and protect against concurrency races.

## 9. Complete Practical Program: Mock PooledConnection + 41 Tests

### 9.1. Design and Scope

The Java 17 program below constructs these components:

```text
FakePooledConnection
  │ PooledConnection proxy
  │
  ├── statementListeners:
  │    ├── PoolObserver
  │    └── AuditObserver (registered then removed)
  │
  ├── connectionListeners:
  │    └── ConnectionObserver
  │
  └── getConnection()
       └── logical Connection proxy
            ├── getMetaData()
            │    └── supportsStatementPooling() -> true
            ├── prepareStatement("OK")
            │    └── PreparedStatement proxy
            │         ├── isPoolable() -> true
            │         ├── executeUpdate() -> 1
            │         └── close()
            │              └── statementClosed(event)
            ├── prepareStatement("INVALID")
            │    └── PreparedStatement proxy
            │         └── executeUpdate()
            │              ├── statementErrorOccurred(event)
            │              └── throw same SQLException
            ├── prepareStatement("ORDINARY_ERROR")
            │    └── SQLException without invalidation event
            └── createStatement()
                 └── Statement proxy (no StatementEvent)
```

The test suite intentionally checks:
- **Registering two listeners**, verifying both receive events and `removeStatementEventListener` actually takes effect.
- Checking **source identity** via `event.getSource() == pooled`.
- Checking **statement identity** via `event.getStatement() == ps`.
- Close event has `getSQLException() == null`.
- Invalid event carries the **exact same SQLException object** that `executeUpdate` throws after the callback.
- Separating an **invalidating error** from an **ordinary SQL error** that does not invalidate the cached statement.
- `setPoolable(false)` stops the mock observer from picking the entry as a candidate, while the close callback still fires.
- Plain `Statement` sends no `StatementEvent`.
- `ConnectionEventListener` receives logical connection close, separate from statement events.
- `PooledConnection.close()` closes the physical resource, not a logical connection close.
- A `StatementEvent` must have a non-null `PooledConnection` source.

**Warning:** `PoolObserver.candidates` in the fixture is only a **set of markers** proving a pool manager can record an event. It is **not a real statement cache** and **never reuses a closed Java `PreparedStatement`**. A production pool must separately manage physical/driver statement objects and logical handles. Tracking cache candidates by identity here only illustrates the caching/eviction *decision*, not the full lifecycle of a physical driver statement.

### 9.2. File `StatementPoolingEventsDemo.java`

Save the entire block below into a single file `StatementPoolingEventsDemo.java`.

```java
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.SQLFeatureNotSupportedException;
import java.sql.SQLSyntaxErrorException;
import java.sql.Statement;
import java.util.Collections;
import java.util.IdentityHashMap;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.CopyOnWriteArrayList;
import javax.sql.ConnectionEvent;
import javax.sql.ConnectionEventListener;
import javax.sql.PooledConnection;
import javax.sql.StatementEvent;
import javax.sql.StatementEventListener;

public final class StatementPoolingEventsDemo {
    private static int passed;

    private static void check(String label, boolean ok) {
        if (!ok) throw new AssertionError("FAIL " + label);
        System.out.println("PASS " + label);
        passed++;
    }

    private static <T> T makeProxy(Class<T> type, InvocationHandler h) {
        return type.cast(Proxy.newProxyInstance(
                StatementPoolingEventsDemo.class.getClassLoader(),
                new Class<?>[] { type }, h));
    }

    private static Object objectMethod(
            Object proxy, Method m, Object[] args) {
        return switch (m.getName()) {
            case "equals" -> proxy == args[0];
            case "hashCode" -> System.identityHashCode(proxy);
            case "toString" -> m.getDeclaringClass().getSimpleName()
                    + "-mock";
            default -> throw new IllegalStateException(m.getName());
        };
    }

    static final class StatementState {
        final boolean prepared;
        final String sql;
        boolean closed;
        boolean invalid;
        boolean poolable;

        StatementState(boolean prepared, String sql) {
            this.prepared = prepared;
            this.sql = sql;
            this.poolable = prepared; // JDBC default hint
        }
    }

    static final class FakePooledConnection
            implements InvocationHandler {
        final PooledConnection pooled;

        final CopyOnWriteArrayList<StatementEventListener>
                statementListeners = new CopyOnWriteArrayList<>();

        final CopyOnWriteArrayList<ConnectionEventListener>
                connectionListeners = new CopyOnWriteArrayList<>();

        final Map<PreparedStatement, StatementState> states =
                Collections.synchronizedMap(new IdentityHashMap<>());

        boolean physicalClosed;

        FakePooledConnection() {
            pooled = makeProxy(PooledConnection.class, this);
        }

        StatementState stateOf(PreparedStatement ps) {
            return states.get(ps);
        }

        void notifyClosed(PreparedStatement ps) {
            StatementEvent event = new StatementEvent(pooled, ps);
            for (StatementEventListener l : statementListeners) {
                l.statementClosed(event);
            }
        }

        void notifyInvalid(PreparedStatement ps, SQLException error) {
            StatementEvent event =
                    new StatementEvent(pooled, ps, error);
            for (StatementEventListener l : statementListeners) {
                l.statementErrorOccurred(event);
            }
        }

        @Override
        public Object invoke(Object p, Method m, Object[] args)
                throws SQLException {
            if (m.getDeclaringClass() == Object.class) {
                return objectMethod(p, m, args);
            }

            return switch (m.getName()) {
                case "addStatementEventListener" -> {
                    statementListeners.add(
                            (StatementEventListener) args[0]);
                    yield null;
                }
                case "removeStatementEventListener" -> {
                    statementListeners.remove(
                            (StatementEventListener) args[0]);
                    yield null;
                }
                case "addConnectionEventListener" -> {
                    connectionListeners.add(
                            (ConnectionEventListener) args[0]);
                    yield null;
                }
                case "removeConnectionEventListener" -> {
                    connectionListeners.remove(
                            (ConnectionEventListener) args[0]);
                    yield null;
                }
                case "getConnection" -> {
                    if (physicalClosed) {
                        throw new SQLException("pool closed");
                    }
                    yield connection();
                }
                case "close" -> {
                    physicalClosed = true;
                    yield null;
                }
                default ->
                        throw new SQLFeatureNotSupportedException(
                                m.getName());
            };
        }

        DatabaseMetaData metadata() {
            return makeProxy(DatabaseMetaData.class, (p, m, args) -> {
                if (m.getDeclaringClass() == Object.class) {
                    return objectMethod(p, m, args);
                }
                if (m.getName().equals("supportsStatementPooling")) {
                    return true;
                }
                throw new SQLFeatureNotSupportedException(
                        m.getName());
            });
        }

        Connection connection() {
            return makeProxy(Connection.class,
                    new InvocationHandler() {
                boolean closed;

                @Override
                public Object invoke(
                        Object p, Method m, Object[] args)
                        throws SQLException {
                    if (m.getDeclaringClass() == Object.class) {
                        return objectMethod(p, m, args);
                    }

                    if (m.getName().equals("close")) {
                        if (!closed) {
                            closed = true;
                            ConnectionEvent event =
                                    new ConnectionEvent(pooled);
                            for (ConnectionEventListener l
                                    : connectionListeners) {
                                l.connectionClosed(event);
                            }
                        }
                        return null;
                    }

                    if (m.getName().equals("isClosed")) {
                        return closed;
                    }
                    if (closed) {
                        throw new SQLException(
                                "logical handle closed");
                    }

                    return switch (m.getName()) {
                        case "getMetaData" -> metadata();
                        case "prepareStatement" ->
                                newStatement(true, (String) args[0]);
                        case "createStatement" ->
                                newStatement(false, null);
                        default ->
                                throw new SQLFeatureNotSupportedException(
                                        m.getName());
                    };
                }
            });
        }

        Object newStatement(boolean prepared, String sql) {
            StatementState state =
                    new StatementState(prepared, sql);
            Class<?> type = prepared
                    ? PreparedStatement.class
                    : Statement.class;

            Object stmt = Proxy.newProxyInstance(
                    StatementPoolingEventsDemo.class.getClassLoader(),
                    new Class<?>[] { type },
                    new InvocationHandler() {

                @Override
                public Object invoke(
                        Object p, Method m, Object[] args)
                        throws SQLException {
                    if (m.getDeclaringClass() == Object.class) {
                        return objectMethod(p, m, args);
                    }

                    if (m.getName().equals("close")) {
                        if (!state.closed) {
                            state.closed = true;
                            if (state.prepared) {
                                notifyClosed((PreparedStatement) p);
                            }
                        }
                        return null;
                    }

                    if (m.getName().equals("isClosed")) {
                        return state.closed;
                    }
                    if (state.closed) {
                        throw new SQLException(
                                "statement handle closed");
                    }

                    switch (m.getName()) {
                        case "setPoolable" -> {
                            state.poolable = (Boolean) args[0];
                            return null;
                        }
                        case "isPoolable" -> {
                            return state.poolable;
                        }
                        case "executeUpdate" -> {
                            if (!state.prepared) {
                                throw new SQLFeatureNotSupportedException(
                                        "not a prepared query");
                            }

                            if ("INVALID".equals(state.sql)) {
                                SQLSyntaxErrorException error =
                                        new SQLSyntaxErrorException(
                                                "prepared plan invalid",
                                                "42P01");
                                state.invalid = true;
                                notifyInvalid(
                                        (PreparedStatement) p, error);
                                throw error; // Callback before throw.
                            }

                            if ("ORDINARY_ERROR".equals(state.sql)) {
                                throw new SQLException(
                                        "regular SQL error", "23505");
                            }

                            return 1;
                        }
                        default ->
                                throw new SQLFeatureNotSupportedException(
                                        m.getName());
                    }
                }
            });

            if (prepared) {
                states.put((PreparedStatement) stmt, state);
            }
            return stmt;
        }
    }

    static final class PoolObserver
            implements StatementEventListener {

        final FakePooledConnection pool;
        final Set<PreparedStatement> candidates =
                Collections.newSetFromMap(
                        new IdentityHashMap<>());
        final Set<PreparedStatement> invalid =
                Collections.newSetFromMap(
                        new IdentityHashMap<>());

        int closedCount;
        int invalidCount;
        StatementEvent lastClosed;
        StatementEvent lastError;

        PoolObserver(FakePooledConnection pool) {
            this.pool = pool;
        }

        @Override
        public void statementClosed(StatementEvent event) {
            closedCount++;
            lastClosed = event;

            PreparedStatement stmt = event.getStatement();
            StatementState state = pool.stateOf(stmt);
            if (!invalid.contains(stmt) && state.poolable) {
                candidates.add(stmt);
            }
        }

        @Override
        public void statementErrorOccurred(
                StatementEvent event) {
            invalidCount++;
            lastError = event;

            PreparedStatement stmt = event.getStatement();
            invalid.add(stmt);
            candidates.remove(stmt);
        }
    }

    static final class AuditObserver
            implements StatementEventListener {
        int closed;
        int invalid;

        @Override
        public void statementClosed(StatementEvent e) {
            closed++;
        }

        @Override
        public void statementErrorOccurred(StatementEvent e) {
            invalid++;
        }
    }

    static final class ConnectionObserver
            implements ConnectionEventListener {
        int closed;
        int errors;
        ConnectionEvent last;

        @Override
        public void connectionClosed(ConnectionEvent e) {
            closed++;
            last = e;
        }

        @Override
        public void connectionErrorOccurred(ConnectionEvent e) {
            errors++;
            last = e;
        }
    }

    public static void main(String[] args) throws Exception {
        FakePooledConnection backend =
                new FakePooledConnection();
        PooledConnection pooled = backend.pooled;

        PoolObserver poolEvents = new PoolObserver(backend);
        AuditObserver audit = new AuditObserver();
        ConnectionObserver connEvents =
                new ConnectionObserver();

        pooled.addStatementEventListener(poolEvents);
        pooled.addStatementEventListener(audit);
        pooled.addConnectionEventListener(connEvents);

        Connection logical = pooled.getConnection();

        check("driver-reports-pooling",
                logical.getMetaData()
                        .supportsStatementPooling());

        PreparedStatement first =
                logical.prepareStatement("OK");
        check("prepared-default-poolable",
                first.isPoolable());
        check("successful-prepared-execute",
                first.executeUpdate() == 1);

        first.close();
        check("closed-event-fired",
                poolEvents.closedCount == 1);
        check("closed-event-source-is-pooled",
                poolEvents.lastClosed.getSource() == pooled);
        check("closed-event-statement-identity",
                poolEvents.lastClosed.getStatement() == first);
        check("closed-event-exception-null",
                poolEvents.lastClosed.getSQLException() == null);
        check("closed-becomes-cache-candidate",
                poolEvents.candidates.contains(first));
        check("logical-prepared-closed", first.isClosed());

        first.close();
        check("double-close-does-not-repeat-event",
                poolEvents.closedCount == 1);
        check("second-listener-received-close",
                audit.closed == 1);

        pooled.removeStatementEventListener(audit);

        PreparedStatement invalid =
                logical.prepareStatement("INVALID");
        SQLException caught = null;
        boolean errorAlreadyNotified = false;

        try {
            invalid.executeUpdate();
        } catch (SQLException e) {
            caught = e;
            errorAlreadyNotified =
                    poolEvents.invalidCount == 1;
        }

        check("invalid-statement-throws",
                caught != null);
        check("invalid-error-before-exception",
                errorAlreadyNotified);
        check("invalid-error-event-source",
                poolEvents.lastError.getSource() == pooled);
        check("invalid-error-statement-identity",
                poolEvents.lastError.getStatement() == invalid);
        check("invalid-error-same-sql-exception",
                poolEvents.lastError.getSQLException() == caught);
        check("invalid-flag-seen",
                backend.stateOf(invalid).invalid);
        check("invalid-entry-evicted",
                poolEvents.invalid.contains(invalid)
                && !poolEvents.candidates.contains(invalid));

        invalid.close();
        check("invalid-close-event-still-fires",
                poolEvents.closedCount == 2);
        check("invalid-never-recached",
                !poolEvents.candidates.contains(invalid));
        check("removed-listener-no-more-events",
                audit.closed == 1 && audit.invalid == 0);

        PreparedStatement ordinary =
                logical.prepareStatement("ORDINARY_ERROR");
        int priorInvalidEvents = poolEvents.invalidCount;
        boolean ordinaryErrorThrown = false;

        try {
            ordinary.executeUpdate();
        } catch (SQLException expected) {
            ordinaryErrorThrown =
                    "23505".equals(expected.getSQLState());
        }

        check("ordinary-sql-error-thrown",
                ordinaryErrorThrown);
        check("ordinary-error-not-statement-invalidation",
                poolEvents.invalidCount == priorInvalidEvents);

        ordinary.close();
        check("ordinary-close-event",
                poolEvents.closedCount == 3);
        check("ordinary-close-candidate",
                poolEvents.candidates.contains(ordinary));

        PreparedStatement optedOut =
                logical.prepareStatement("OK");
        optedOut.setPoolable(false);
        check("setpoolable-false-hint",
                !optedOut.isPoolable());

        optedOut.close();
        check("optout-still-closed-event",
                poolEvents.closedCount == 4);
        check("optout-not-cached",
                !poolEvents.candidates.contains(optedOut));

        int beforePlainClose = poolEvents.closedCount;
        Statement plain = logical.createStatement();
        check("plain-statement-default-not-poolable",
                !plain.isPoolable());

        plain.close();
        check("plain-statement-does-not-fire-statement-event",
                poolEvents.closedCount == beforePlainClose);

        check("active-statement-listener-registered",
                backend.statementListeners
                        .contains(poolEvents));

        pooled.removeStatementEventListener(poolEvents);
        PreparedStatement afterRemoval =
                logical.prepareStatement("OK");
        afterRemoval.close();

        check("removed-listener-gets-no-event",
                poolEvents.closedCount == beforePlainClose);
        check("all-statement-listeners-removed",
                backend.statementListeners.isEmpty());

        int oldClosed = poolEvents.closedCount;
        logical.close();

        check("logical-connection-close-event",
                connEvents.closed == 1
                && connEvents.last.getSource() == pooled);
        check("logical-close-does-not-generate-statement-event",
                poolEvents.closedCount == oldClosed);
        check("logical-handle-is-closed",
                logical.isClosed());
        check("physical-still-open-after-logical-close",
                !backend.physicalClosed);

        pooled.close();
        check("pooled-close-marks-physical-closed",
                backend.physicalClosed);

        boolean noNewLogicalConnection = false;
        try {
            pooled.getConnection();
        } catch (SQLException expected) {
            noNewLogicalConnection = true;
        }
        check("cannot-borrow-after-physical-close",
                noNewLogicalConnection);
        check("connection-error-not-emitted-by-logical-close",
                connEvents.errors == 0);

        boolean nullSourceRejected = false;
        try {
            new StatementEvent(null, first);
        } catch (IllegalArgumentException expected) {
            nullSourceRejected = true;
        }
        check("event-requires-pooled-source",
                nullSourceRejected);

        System.out.println("passed=" + passed);
    }
}
```

### 9.3. Compile and Run

Open a terminal in the folder containing `StatementPoolingEventsDemo.java`:

```bash
javac --release 17 -encoding UTF-8 StatementPoolingEventsDemo.java
java StatementPoolingEventsDemo
```

These commands run on Linux/macOS or Windows PowerShell with JDK 17+. No external JDBC driver, real database, HikariCP, Maven, or Gradle needed.

Note: The code runs because `PooledConnection`, `StatementEventListener`, `StatementEvent`, and `ConnectionEventListener` belong to JDK module **`java.sql`**. The dynamic proxy here **implements only the tested methods**; other methods throw `SQLFeatureNotSupportedException`.

### 9.4. Actually Verified Stdout

```text
PASS driver-reports-pooling
PASS prepared-default-poolable
PASS successful-prepared-execute
PASS closed-event-fired
PASS closed-event-source-is-pooled
PASS closed-event-statement-identity
PASS closed-event-exception-null
PASS closed-becomes-cache-candidate
PASS logical-prepared-closed
PASS double-close-does-not-repeat-event
PASS second-listener-received-close
PASS invalid-statement-throws
PASS invalid-error-before-exception
PASS invalid-error-event-source
PASS invalid-error-statement-identity
PASS invalid-error-same-sql-exception
PASS invalid-flag-seen
PASS invalid-entry-evicted
PASS invalid-close-event-still-fires
PASS invalid-never-recached
PASS removed-listener-no-more-events
PASS ordinary-sql-error-thrown
PASS ordinary-error-not-statement-invalidation
PASS ordinary-close-event
PASS ordinary-close-candidate
PASS setpoolable-false-hint
PASS optout-still-closed-event
PASS optout-not-cached
PASS plain-statement-default-not-poolable
PASS plain-statement-does-not-fire-statement-event
PASS active-statement-listener-registered
PASS removed-listener-gets-no-event
PASS all-statement-listeners-removed
PASS logical-connection-close-event
PASS logical-close-does-not-generate-statement-event
PASS logical-handle-is-closed
PASS physical-still-open-after-logical-close
PASS pooled-close-marks-physical-closed
PASS cannot-borrow-after-physical-close
PASS connection-error-not-emitted-by-logical-close
PASS event-requires-pooled-source
passed=41
```

Compiled with `javac --release 17` on OpenJDK 24 and ran successfully: **41/41 checks PASS**.

### 9.5. Interpreting Test Results

| Test | Scenario | Conclusion |
| --- | --- | --- |
| `driver-reports-pooling` | Metadata returns `true` | Capability exists in mock; does not say real cache is active |
| `prepared-default-poolable` | New PreparedStatement | Default JDBC hint is true |
| `successful-prepared-execute` | Simulated SQL "OK" execute | Statement can execute without an invalidation event |
| `closed-event-fired` | Close logical prepared handle | Listener receives callback |
| `closed-event-source-is-pooled` | Check `getSource` | Source is the exact PooledConnection |
| `closed-event-statement-identity` | Check `getStatement` | Exact closed PreparedStatement |
| `closed-event-exception-null` | Close-only constructor | No SQLException attached |
| `closed-becomes-cache-candidate` | Observer bookkeeping | Entry can be marked eligible |
| `logical-prepared-closed` | After `ps.close` | App does not reuse handle |
| `double-close-does-not-repeat-event` | Closed twice | Mock does not double-notify |
| `second-listener-received-close` | Two subscribers present | Both receive event in mock |
| `invalid-error-before-exception` | Invalidating execute | Callback runs **before** caller catches |
| `invalid-error-same-sql-exception` | Compare error object identity | Event carries the exact thrown exception |
| `invalid-entry-evicted` | Invalidation | Candidate is removed |
| `invalid-never-recached` | Close after invalidation | Invalid entry is not returned to candidate set |
| `ordinary-error-not-statement-invalidation` | Ordinary SQL failure | Do not default every SQLException to invalidating |
| `setpoolable-false-hint` | Opt-out pooling | Pooling hint false |
| `optout-still-closed-event` | Opt-out then close | System still sees close event |
| `plain-statement-does-not-fire-statement-event` | Plain `createStatement` | Do not treat plain Statement as PreparedStatement event |
| `removed-listener-gets-no-event` | Unregister listener | Stops receiving events |
| `logical-connection-close-event` | `Connection.close` | Event belongs to `ConnectionEventListener` |
| `physical-still-open-after-logical-close` | Close logical handle | Physical mock still alive |
| `pooled-close-marks-physical-closed` | Pool manager close | Ends physical resource |
| `event-requires-pooled-source` | `new StatementEvent(null,...)` | `IllegalArgumentException` per Javadoc |

**Comparison with real drivers:** An ordinary SQL error may invalidate a statement in another driver/version; the finding “ordinary SQL error does not invalidate” is **behavior of the fixture in its designed scenario**, not a JDBC rule that SQLState `23` never invalidates. Conversely, a driver might catch an error without emitting an event if statement pooling integration is not implemented. Test against the real driver and pool.

## 10. Why the Observer in the Demo Is Not a Real Cache

In `PoolObserver`:

```java
final Set<PreparedStatement> candidates =
        Collections.newSetFromMap(new IdentityHashMap<>());
final Set<PreparedStatement> invalid =
        Collections.newSetFromMap(new IdentityHashMap<>());
```

When `statementClosed` is called, the observer records **the logical statement's identity** to simulate a caching decision. When `statementErrorOccurred` occurs, the observer marks it invalid and removes it from candidates. That illustrates the rule **“never reuse an invalidated entry”**.

In a real pool:
- Must map logical statement handle → driver prepared-statement resource / cache entry.
- Cache key typically depends on SQL text, schema, connection identity, result set options, and driver settings.
- Must handle state cleanup, liveness, transaction boundaries, cache TTL/capacity, and concurrency.
- Must never return the **same closed logical `PreparedStatement`** to the application as if it were still open.
- Error events can arrive concurrently with close. The pool must avoid **evicted then reinserted by close**.
- Because event source is `PooledConnection`, entries must be scoped to their physical connection; never use statement identity from pool A to evict an entry in pool B.

Implementing a production statement cache is a complex infrastructure problem; use a maintained pool/driver and test per its documentation. The demo **does not recommend building your own cache** using a Set of closed statements.

## 11. Invalidation Strategy in Production

### 11.1. Upon Receiving `statementErrorOccurred`

The pool manager should follow these logical steps:

1. Identify the source `PooledConnection` via `event.getSource()`.
2. Identify the PreparedStatement via `event.getStatement()`.
3. Inspect `SQLException` to record safe diagnostics and note that the driver detected invalidation.
4. Mark the corresponding cache entry **invalid** by the pool's exact identity/key.
5. Evict or prevent that entry from returning to cache when the borrower closes it.
6. Release underlying statement resources according to pool/driver ownership.
7. Do not drop the `SQLException` the application needs to receive; never retry queries inside the callback.

### 11.2. Upon Receiving `statementClosed`

The pool manager should:

1. Locate the entry (if the pool caches).
2. If the entry is already invalid → **do not reuse**, dispose per policy.
3. If not invalid and application/manager wants pooling → consider caching.
4. If cache is full/disabled → close underlying physical statement resource per ownership.
5. Never expose a closed logical handle back to the application.

The sequence `statementErrorOccurred` followed by `statementClosed` can occur for the same statement: the demo tested this case. If a listener writes `statementClosed` as “always cache”, the invalid entry re-enters the cache. Therefore **invalidation status must beat close events**.

### 11.3. An SQLException Does Not Mean the Statement Is Invalid

Examples:
- Unique constraint violation.
- Invalid bind data.
- SQL timeout/lock wait.
- Permission/transaction conflict.
- DDL making cached plan stale.
- Driver/server connection error.

**Do not** assume all errors above must fire `statementErrorOccurred`. Only when the driver **determines a PreparedStatement is invalid** is this event API used. Pools may also enforce their own eviction/health-check rules, but those are **pool policies**, not automatically the JDBC StatementEvent contract.

If the physical connection breaks, `ConnectionEventListener.connectionErrorOccurred` and the connection pool's liveness policy may need to act; evicting one statement does not substitute for reconnecting.

## 12. Connection to JDBC Exceptions

This lesson belongs to **JDBC Exceptions**, so it is essential to understand how exceptions propagate:

```text
Driver detects invalid PreparedStatement
               |
               v
Constructs/holds SQLException
               |
               v
statementErrorOccurred(StatementEvent)
  -> getSQLException(): driver error
               |
               v
Driver throws SQLException to application
               |
               v
try/catch SQLException around execute...
               |
               v
Transaction rollback/recovery/business response
```

The listener **does not rethrow SQLException on the application's behalf** and cannot turn a failing query into a succeeding query.

An application may receive `SQLSyntaxErrorException`, `SQLRecoverableException`, `SQLTimeoutException`, or `SQLException` depending on conditions. The subclass name does not by itself indicate whether the statement needs eviction; `StatementEventListener` Javadoc relies on **driver-detected invalidation**. Pools should not inspect `getSQLState()` alone to replay events by assumption.

### 12.1. Example of Driver-Detected Invalidation

A database may invalidate a prepared statement after DDL alters a table, as Javadoc uses as an example. The driver detects the prepared statement is unusable and invokes:

```java
listener.statementErrorOccurred(
        new StatementEvent(pooledConnection, statement, error));
throw error;
```

This is a **snippet describing mock/driver behavior**, not code an application should insert into `catch(SQLException)`. The driver or pool implementation is the party emitting StatementEvent. The app simply handles the `SQLException` received from `execute`.

### 12.2. Is Query Timeout `statementErrorOccurred`?

**Not by default.** A timeout only shows statement execution exceeded a limit; the driver may cancel successfully and the prepared statement remain valid. However, a timeout caused by a broken connection may also invalidate the resource depending on the driver.

Do not use this listener as telemetry for all query timeouts; use application tracing, metrics, JDBC exception handling, and driver/pool-specific instrumentation.

### 12.3. Is a Connection Error `statementErrorOccurred`?

Connection errors usually relate to `ConnectionEventListener.connectionErrorOccurred` and the pool's physical connection eviction policy. A severe error may invalidate many statements on the same connection, yet the event mechanism and recovery scope differ.

If the underlying physical connection is dead, retrying the same statement object is usually invalid. Close borrowed handles and acquire a new connection per recovery policy; never try to “re-cache” prepared statements on a broken connection.

## 13. How to Verify Statement Pooling Is Actually Working

### 13.1. Metadata Is Only Part of It

```java
boolean supported = connection.getMetaData()
        .supportsStatementPooling();
```

A `true` result means only that the driver/database supports the capability. You still need to know pool configuration, whether statement cache is enabled, limits, driver-side caches, and underlying connection scope.

`Statement.isPoolable()` also reports only a flag/hint on the statement; it does not prove a cache hit.

### 13.2. Observing Metrics

If the pool/driver provides telemetry, monitor:
- Prepared statement cache hits/misses.
- Number of cached entries per physical connection.
- Statement close events.
- Invalidation events and evictions.
- Cache entry age, capacity, memory footprint.
- Idle/active physical connections.
- Query/prepare latency before/after enabling caching.
- Number of invalid cached plan failures.
- SQL error rate and connection reset rate.

Do not build an app-wide SQL text cache yourself and assume it equals a driver-side prepared statement cache. Cache scoping by physical connection and session state can be critical.

### 13.3. Testing DDL Invalidation on a Real Database

Example on a test-only DB supporting statement pooling:
1. Open a pooled connection and register infrastructure listeners.
2. Create a prepared statement referencing a temporary table.
3. Execute successfully and close the logical statement.
4. Use DDL to alter/drop/recreate the table per DB transaction constraints.
5. Borrow a statement with the same SQL and cause the driver to detect the cached plan is invalid.
6. Record the real event and SQLException.
7. Verify the pool evicts the invalid entry; subsequent queries run with a new statement if appropriate.
8. Check whether the connection stays healthy or needs reconnecting, per vendor behavior.

**Test isolation is required.** Never run destructive DDL on production tables. Some databases re-prepare automatically or invalidate via other mechanisms and **do not emit events matching an assumed scenario**. Integration tests must accept the driver's documented behavior rather than forcing every DB to emit identical events.

## 14. Concurrency, Listener Threading, and Safety

### 14.1. Which Thread Runs the Callback?

`StatementEventListener` Javadoc specifies the notification contract and **does not mandate that listeners always run on a separate background thread**. An implementation may invoke callbacks directly on the application's close/execute path or on an internal thread.

Therefore callbacks should:
- Be as short and non-blocking as possible.
- Never wait on a long global lock or perform heavy network I/O.
- Never invoke SQL again on an invalidated statement.
- Never throw arbitrary unchecked exceptions that disrupt the driver callback path.
- Synchronize cache state properly across multiple connection/worker threads.
- Record only safe metrics/logging, without serializing `PreparedStatement` references outward.

The demo uses `CopyOnWriteArrayList` to simulate the listener list and `IdentityHashMap` for identity testing. That is a **single-thread fixture** choice. A production cache cannot simply use an unsynchronized `IdentityHashMap` and assume thread safety under concurrent callbacks; an explicit concurrency strategy and race-condition tests are required.

### 14.2. Race Between Invalidation and Close

A race can occur:
- Thread A detects the statement is invalid.
- Thread B or cleanup path closes the logical statement.
- `statementClosed` sees “poolable” and tries to insert the entry into cache.
- `statementErrorOccurred` evicts afterward, or vice versa.

The pool layer should have explicit **state transitions**, e.g. `ACTIVE → CLOSING → INVALID/RELEASED`, ensuring **INVALID forbids reuse** regardless of event order. An atomic state machine is better than a pair of unsynchronized booleans.

### 14.3. Identity Techniques

When a pool must track a specific prepared statement proxy, object identity often differs from logical equality. `IdentityHashMap` in the fixture illustrates mapping by identity rather than trusting proxy `equals/hashCode`. However, when resources are recycled, cache keys also need physical connection ID, SQL text, and statement options; identity alone **is not enough** to manage an entire production cache.

### 14.4. Avoid Retaining Long-Lived References

`StatementEvent` holds `PreparedStatement`, and `getSource` holds `PooledConnection`. If a listener pushes event objects onto a long-lived queue or keeps them in a global metrics registry, it may inadvertently keep physical resources alive longer than necessary. Extract only needed metadata; do not cache raw events/Statements after disposal.

## 15. Standard Usage Pattern in Ordinary Applications

In most business code, **you do not need to register StatementEventListener manually**. Use:

```java
try (Connection connection = dataSource.getConnection();
     PreparedStatement ps = connection.prepareStatement(
             "SELECT name FROM customers WHERE id = ?")) {
    ps.setLong(1, customerId);

    try (ResultSet rs = ps.executeQuery()) {
        if (rs.next()) {
            String name = rs.getString("name");
            // Process customer name per business rules.
        }
    }
}
```

This is an **integration snippet** requiring `javax.sql.DataSource`, imports from `java.sql`, `customerId`, and a real database schema. Connection and transaction logic follow application policy.

Applications should:
- Close `PreparedStatement` via try-with-resources, **even when the pool caches**.
- Never hold a statement after close or across requests.
- Never call `PooledConnection.close()` directly.
- Handle `SQLException` appropriately; never use the listener to “catch all errors”.
- Let the pool/driver handle statement caching/invalidation per contract.

### 15.1. What If You Need to Monitor PreparedStatement Errors?

Use query-execution instrumentation such as tracing/metrics/JDBC proxy logging or pool-specific metrics if the goal is **all SQL errors**. `StatementEventListener` is designed strictly for the statement pooling lifecycle, not as a general callback for every SQL operation.

### 15.2. What If There Is No Pooling?

Do not wire up complex listeners when the driver/pool does not use the `PooledConnection` statement event mechanism. An ordinary `DriverManager.getConnection()` returns a `Connection`; there is no standard API to call `connection.addStatementEventListener(...)` on it. Verify actual requirements before adding abstractions.

## 16. Common Mistakes

**1. Registering `StatementEventListener` on `Connection` instead of `PooledConnection`.**  
Wrong API. Listener registration methods belong to `javax.sql.PooledConnection`.

**2. Assuming `StatementEventListener` is called for every plain `Statement`.**  
No. The contract covers `PreparedStatement` in a statement pool; do not confuse `Connection.createStatement()` with `prepareStatement()`.

**3. Assuming every `SQLException` from `PreparedStatement` triggers `statementErrorOccurred`.**  
Wrong. This callback is for **driver-detected statement invalidation**, not every query failure.

**4. Assuming `statementClosed` means a cache hit or guaranteed statement reuse.**  
No. The callback only emits the close event; the pool decides caching.

**5. Assuming `statementErrorOccurred` replaces application `catch(SQLException)`.**  
No. The driver invokes the callback first and then throws the exception to the application.

**6. Assuming `event.getSource()` is the `PreparedStatement`.**  
Wrong. `getSource()` is the `PooledConnection`; `getStatement()` is the PreparedStatement.

**7. Assuming `getSQLException()` on a close-only event is never null.**  
Wrong. The two-argument close constructor sets the exception to `null`.

**8. Receiving an invalid event without evicting the cache entry.**  
Risks handing back a stale statement after close; mark invalid and evict from cache.

**9. Always caching every statement on `statementClosed`.**  
Failing to check invalid/poolable/capacity risks putting broken resources into the cache.

**10. Treating `setPoolable(false)` as a mandatory command the pool must obey.**  
No. It is a hint, and the manager may ignore it.

**11. Assuming `PreparedStatement` being poolable by default means caching is automatically on.**  
No. Metadata, configuration, and implementation determine actual caching.

**12. Treating `supportsStatementPooling() == true` as proof a listener is registered.**  
No. It only indicates driver/database capability support.

**13. Closing physical `PooledConnection` inside a business request.**  
No. The pool owns the physical connection; the app only closes the logical `Connection`.

**14. Keeping a closed logical `PreparedStatement` to reuse directly.**  
No. The handle is closed; the pool may recycle the underlying resource, but must not make a closed handle usable to the caller.

**15. Using `ConnectionEventListener` in place of `StatementEventListener`.**  
The two events belong to different management levels and carry different payloads.

**16. Catching `SQLTimeoutException` and manually firing `statementErrorOccurred`.**  
Violates the contract: timeout does not prove the statement is invalid, and the driver/pool manages lifecycle events.

**17. Listener performing long blocking I/O or SQL inside the callback.**  
Can stall close/execute paths and cause deadlocks; keep callbacks short.

**18. Failing to synchronize cache data across threads.**  
Prone to invalidation/close races and reusing stale entries. Apply a state machine/concurrency policy.

**19. Storing raw `StatementEvent` objects indefinitely in metrics/log queues.**  
Can retain references to PreparedStatement/PooledConnection, causing resource retention.

**20. Failing to remove listeners when the physical connection closes.**  
Leaks references/registrations depending on implementation; manage lifecycle intentionally.

**21. Assuming the event always arrives before any SQL exception caught by the application.**  
That contract applies only to **driver-detected invalidation** in `statementErrorOccurred`, not every SQLException.

**22. Forgetting to call `PreparedStatement.close()` thinking the pool cleans up automatically.**  
No. The caller must release logical statements in proper scope.

**23. Believing a 41-PASS mock test proves a production driver has real statement caching.**  
No. The mock proves Java contracts and the model; test the exact pool/driver/server version.

**24. Failing to distinguish physical cache entries from logical statement identity.**  
Candidate markers in the demo are not underlying prepared statement resources for apps to reuse.

**25. Keeping cache entries keyed solely by SQL text across all physical connections.**  
Prepared statements may be bound to session/schema/driver options; avoid a simple global SQL key unless allowed by the driver.

**26. Treating `javax.sql` as an old API replaced by `jakarta.sql`.**  
Wrong. JDBC pool event interfaces remain in `javax.sql` in Java SE 26.

## 17. Checklist for Pool/Driver Integration

Before implementing statement pooling or custom listeners:

- [ ] Use `javax.sql.PooledConnection` strictly from infrastructure, never managing physical connections in app code.
- [ ] Verify driver/database support via `DatabaseMetaData.supportsStatementPooling()`, without treating it as cache-enabled state.
- [ ] Identify whether the statement cache is driver-side, pool-side, or application-server-side.
- [ ] Read driver/pool documentation for the **running version** regarding event dispatch, invalidation, and caching.
- [ ] Register `StatementEventListener` on the physical PooledConnection.
- [ ] Test that `statementClosed` carries the source `PooledConnection` and exact PreparedStatement.
- [ ] Test that close-only `StatementEvent.getSQLException()` can be null.
- [ ] Test that `statementErrorOccurred` carries the matching exception before the SQL exception reaches the application.
- [ ] Ensure invalid entries cannot return to cache after close.
- [ ] Do not treat every SQL error as invalidation, nor wipe every cache entry blindly.
- [ ] Remember `Statement.setPoolable` is only a hint and `PreparedStatement`/`Statement` defaults differ.
- [ ] Configure capacity, eviction/TTL, statement state reset, metrics, and physical connection scoping.
- [ ] Verify thread safety of listeners/caches and races among error/close/shutdown.
- [ ] Close logical `PreparedStatement` and `Connection` in proper scope; never let app code close `PooledConnection`.
- [ ] Remove listeners when no longer used; do not hold raw StatementEvent references long-term.
- [ ] Use the connection-event error path to handle physical connection failures; do not substitute statement invalidation.
- [ ] Integration-test with production's DB, driver, pool, and schema migrations/DDL.
- [ ] Review performance with statement caching enabled: hits, misses, memory, session state, latency.

This checklist is for systems that **genuinely need** to manage statement pooling. If an application merely executes normal SQL through an already-configured pool, let the framework manage listeners without adding interfering code.

## 18. Recommended Test Matrix

| Test | Required Fixture | What to Verify |
| --- | --- | --- |
| Register listener | `PooledConnection.addStatementEventListener` | Listener receives events |
| Remove listener | `removeStatementEventListener` | Receives no subsequent events |
| Two listeners | Two subscribers | Both are called while registered |
| Closed event | `PreparedStatement.close()` | `statementClosed`, right source and statement |
| Close exception | 2-argument `StatementEvent` constructor | `getSQLException() == null` |
| Error event | Driver detects invalid | `statementErrorOccurred` before throw |
| Error identity | Event holds SQLException | Object/fields match driver-thrown exception |
| Invalidation evicts | Cache candidate exists | Candidate removed; invalid entry not reused |
| Error then close | Statement invalid then closed | Invalid entry not reinserted |
| Ordinary SQL failure | Simulated unique constraint violation | Does not auto-fire invalidation event |
| Default prepared hint | `PreparedStatement.isPoolable()` | true on creation |
| Opt out pooling | `setPoolable(false)` | Hint false; pool policy still decides |
| Plain Statement | `Connection.createStatement()` | Not treated as PreparedStatement event |
| Logical connection close | `Connection.close` | `ConnectionEventListener.connectionClosed` |
| Physical connection close | `PooledConnection.close` | Physical resource closed in pool |
| No new borrow after close | Closed `PooledConnection` | Driver/pool refuses creating logical handle |
| Event source not null | `new StatementEvent(null, ps)` | `IllegalArgumentException` |
| Production DDL | DB with prepared plan invalidation | Driver/pool-specific evict/reprepare behavior |
| Concurrent invalid/close | Two threads/race | Invalid wins; stale entry not reused |
| Cache full | Capacity reached | Safe LRU/eviction or resource close |
| Pool shutdown | Driver/pool shutdown | Listeners and cached resources cleaned |
| Pool version upgrade | New driver/pool version | No regression in callback/eviction semantics |

**Do not write tests assuming** every vendor definitely emits StatementEvent on a chosen DDL statement. Check the exact driver documentation first, and accept that a vendor implementation may perform repreparation/cache invalidation at another layer.

## 19. Thought Exercises

**Scenario A:** An app acquires a `PreparedStatement` via `Connection.prepareStatement`. A statement hits a unique-constraint violation. Is the listener guaranteed to receive `statementErrorOccurred`?

**No.** The driver calls this event only when determining the prepared statement is invalid. Constraint-violating data does not automatically mean the plan/resource is invalid. The application still catches SQLException to handle the constraint violation.

**Scenario B:** `statementClosed` added an entry to candidates, then `statementErrorOccurred` reports invalid. Can the entry be reused?

**No.** Invalidation must remove the entry from cache and prevent reinsertion. Proper synchronization and a state machine are needed, especially when callbacks are concurrent.

**Scenario C:** `StatementEvent.getSQLException() == null` in a close-only callback. Did the driver forget to send the error?

**No.** The two-argument `StatementEvent` constructor defaults SQLException to null. The event describes only close, not an invalidation error.

**Scenario D:** `DatabaseMetaData.supportsStatementPooling() == true`, yet the app sees zero statement cache hits. Is the driver definitely buggy?

**No.** Capability differs from configuration/active cache; the pool may not enable statement caching, cache keys may not match, or capacity/memory policy may disallow reuse.

**Scenario E:** `PreparedStatement.setPoolable(false)` and then close is called. Can a `statementClosed` event still occur?

**Possibly.** `setPoolable` is only a caching hint; the close event is a separate notification. The mock tested this case.

**Scenario F:** The app calls `connection.close()` on a pooled logical handle. Is the listener guaranteed to receive `statementClosed` for all prior statements?

**No.** That is a connection lifecycle event; statement close events depend on the driver and whether statements are still active.

**Scenario G:** `statementErrorOccurred` runs before the exception is thrown. Should the listener retry the SQL itself?

**No.** It is an infrastructure callback for managing invalid resources. Retrying follows transaction/business policy at the appropriate layer.

**Scenario H:** Can you use `StatementEventListener` in place of the application's JDBC SQL exception handler?

**No.** These callbacks only observe the statement pooling lifecycle; business code still handles SQLException/rollback/error responses.

## 20. Self-Check Questions

**1. Which package is `StatementEventListener` in?**  
`javax.sql`, module `java.sql`; not moved to `jakarta.sql` in Java SE 26.

**2. What are the listener's two methods?**  
`statementClosed(StatementEvent)` and `statementErrorOccurred(StatementEvent)`.

**3. Where is the listener registered?**  
`PooledConnection.addStatementEventListener(listener)`.

**4. Who usually registers this listener in a pooled architecture?**  
The connection/statement pool manager or infrastructure, not ordinary business service code.

**5. When is `statementClosed` called?**  
When the driver detects a related `PreparedStatement` has closed.

**6. When is `statementErrorOccurred` called?**  
When the driver detects a `PreparedStatement` is invalid, just before throwing the associated SQLException to the application.

**7. What does `event.getSource()` return?**  
The source `PooledConnection` emitting the event, typed as `Object` per `EventObject` API.

**8. What does `event.getStatement()` return?**  
The closed or invalid `PreparedStatement`.

**9. Can `event.getSQLException()` be null?**  
Yes. The close-only constructor defaults to null.

**10. Does every SQLException from execute trigger `statementErrorOccurred`?**  
No. Only driver-detected statement invalidation per contract.

**11. Is `supportsStatementPooling()` enough to prove the pool is reusing cached statements?**  
No. It is only capability metadata.

**12. Does `setPoolable(false)` force the pool not to cache a statement?**  
Not strictly; it is a hint.

**13. What is the default `isPoolable` of a new `PreparedStatement`?**  
`true` per JDBC; plain `Statement` defaults to `false`.

**14. Can `StatementEventListener` replace `ConnectionEventListener`?**  
No. The two listeners track different resource types.

**15. Can a closed logical `PreparedStatement` be reused by the app?**  
No. The pool can reuse the underlying resource, not the app's closed logical handle.

**16. If an invalid event arrives and then a close event, what should the pool do?**  
Do not return the invalid entry to cache; invalidation must win.

**17. Why shouldn't an observer retain raw `StatementEvent`s indefinitely?**  
It can hold references to `PooledConnection` and `PreparedStatement`, causing resource retention.

**18. Why don't 41 PASS in the mock prove a production database supports statement events?**  
The mock intentionally emits callbacks; real drivers/pools have their own semantics, configuration, vendor-specific caching, and event delivery.

## 21. Current Official Documentation

- [Oracle Java SE 26 — `javax.sql.StatementEventListener`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/javax/sql/StatementEventListener.html): two callbacks, invalidation notification before SQLException, statement close, and external statement pooling purpose.
- [Oracle Java SE 26 — `javax.sql.StatementEvent`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/javax/sql/StatementEvent.html): constructors, `getStatement()`, `getSQLException()`, `getSource()`, and PooledConnection source requirement.
- [Oracle Java SE 26 — `javax.sql.PooledConnection`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/javax/sql/PooledConnection.html): physical-vs-logical connection, listener registration/removal, connection/statement pooling.
- [Oracle Java SE 26 — `javax.sql.ConnectionEventListener`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/javax/sql/ConnectionEventListener.html): logical connection close and connection-error events.
- [Oracle Java SE 26 — `javax.sql.ConnectionEvent`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/javax/sql/ConnectionEvent.html): PooledConnection event for connection listeners.
- [Oracle Java SE 26 — `javax.sql.ConnectionPoolDataSource`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/javax/sql/ConnectionPoolDataSource.html): source creating PooledConnections for pool managers.
- [Oracle Java SE 26 — `javax.sql` package summary](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/javax/sql/package-summary.html): role of connection pooling and statement pooling in JDBC architecture.
- [Oracle Java SE 26 — `java.sql.DatabaseMetaData`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/DatabaseMetaData.html#supportsStatementPooling()): statement pooling capability check.
- [Oracle Java SE 26 — `java.sql.Statement`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/Statement.html#setPoolable(boolean)): `setPoolable/isPoolable` as hints; defaults of `Statement` and `PreparedStatement`.
- [Oracle Java SE 26 — `java.sql.PreparedStatement`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/PreparedStatement.html): typed prepared SQL statements, `close`, execution, and SQL exceptions.
- [Oracle Java SE 26 — `java.sql.SQLException`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLException.html): chain, SQLState, vendor error code; listener does not replace business error handling.

**Remember:** `StatementEventListener` is part of **JDBC statement pooling infrastructure**, not a global callback for all SQL errors. `statementClosed` signals a closed logical PreparedStatement; `statementErrorOccurred` signals **driver-detected invalidation** and carries the SQLException the driver is about to throw. Pools must distinguish **closed/eligible** from **invalid/evicted**, avoid reusing stale cache entries, and leave application handling of SQLException/transactions to application policy. Verify capability, pooling hints, and real driver/pool behavior before concluding a statement cache is active.
