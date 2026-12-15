# Accessing Driver Extension APIs Through Typed Wrappers in JDBC

## 1. Problem and Objectives

In modern Java, application code typically receives a `java.sql.Connection` from a `DataSource` or `DriverManager`. However, the runtime object may be:

- A connection created directly by the JDBC driver.
- A logical connection handle issued by a pool.
- A proxy from a transaction/monitoring framework.
- A proxy nested outside another wrapper, eventually reaching the driver's connection.

When you need to call an **extension API outside standard JDBC**, such as pgJDBC `org.postgresql.PGConnection` for LISTEN/NOTIFY or COPY, casting directly to the vendor interface can fail even when the underlying driver genuinely has that API. `Connection` only describes the standard contract and **does not guarantee that the outermost layer implements vendor interfaces**.

Java provides an official path: **`java.sql.Wrapper`** with `isWrapperFor(Class<?>)` and `unwrap(Class<T>)`. `Connection` extends `Wrapper`, so applications can query capabilities and obtain the properly typed interface regardless of one or more intermediate wrappers **as long as they correctly implement the JDBC contract**.

After this lesson, you will understand:

1. The difference between a standard `Connection`, a logical connection, a driver delegate, and a vendor extension interface.
2. Why `(VendorType) connection` and `connection instanceof VendorType` cannot detect extensions beneath proxies.
3. How to use `connection.isWrapperFor(ExpectedInterface.class)` and `connection.unwrap(ExpectedInterface.class)` in a type-safe manner, catch `SQLException`, and choose fallbacks.
4. Why `unwrap` may return **the object itself, a delegate, or a compatible proxy**, not necessarily the physical connection.
5. How to pick the right public driver interface instead of internal/implementation classes.
6. How to keep an extension's lifetime **within the lifetime of the borrowed JDBC connection**, without closing the underlying connection behind the pool's back.
7. How to test two wrapper layers, positive/negative cases, SQL errors, connection closing, and pool/driver integration.
8. How to encapsulate vendor-specific logic inside adapters so business code does not depend wholesale on the driver.

This lesson uses knowledge **still valid on Java SE 26**, prioritizing Java 17+. The main hands-on example compiles/runs with JDK 17+ **without a database or external libraries**. It was tested with `javac --release 17` on OpenJDK 24 with **13/13 assertions PASS**. The subsequent pgJDBC sample is an **integration snippet**, requiring real pgJDBC and PostgreSQL.

## 2. Standard JDBC Interfaces and Driver Extensions

`java.sql.Connection` represents a session to a database. It provides standard methods such as:

- `createStatement()`, `prepareStatement(sql)` for querying.
- `setAutoCommit(boolean)`, `commit()`, `rollback()` for managing transactions.
- `getMetaData()` for reading JDBC database metadata.
- `setTransactionIsolation(level)` for configuring transaction isolation.
- `setSchema(...)`, `setReadOnly(...)`, and standardized connection properties.
- `close()` to end the lifetime of the logical/physical handle owned by the caller.

If a task can be accomplished using standard `Connection`, there is **no need** to access the driver's internal object. For example, to disable auto-commit, call `connection.setAutoCommit(false)`; do not unwrap just to mutate a driver-internal field.

However, a driver can provide specialized capabilities:

| Feature | Standard JDBC? | Vendor API that may be provided |
| --- | --- | --- |
| Execute SQL and prepared statements | Yes | No unwrap needed |
| Transaction `commit/rollback` | Yes | Prefer JDBC |
| PostgreSQL LISTEN/NOTIFY notifications | No full equivalent extension in `Connection` | pgJDBC `PGConnection.getNotifications()` |
| PostgreSQL COPY streaming API | No dedicated COPY API in `Connection` | pgJDBC `PGConnection.getCopyAPI()` |
| PostgreSQL replication API | Beyond JDBC core | Appropriate pgJDBC extension |
| Driver-specific session/diagnostic methods | Driver-dependent | Vendor-documented public interface |
| Pool logical/physical lifecycle management | Not an application internal access call | Pool/container responsibility |

**Note:** Although `unwrap` is a standard mechanism, the methods you call after unwrapping remain **non-portable** across vendors. Do not assume an extension shares identical semantics across PostgreSQL, Oracle, SQL Server, or MySQL.

## 3. Contract of `java.sql.Wrapper`

`java.sql.Wrapper` declares two methods:

```java
<T> T unwrap(Class<T> iface) throws SQLException;

boolean isWrapperFor(Class<?> iface) throws SQLException;
```

These are **API signatures**, not a standalone Java class. `Connection`, `Statement`, `PreparedStatement`, `ResultSet`, `DataSource`, and several other JDBC types support this contract through inheritance.

### 3.1. `isWrapperFor` — Checking Capability

`connection.isWrapperFor(DriverFeature.class)` returns true when the receiver:

- Directly implements the requested interface; or
- Is a direct wrapper around an object implementing that interface; or
- Is an indirect wrapper through a chain of delegates/proxies capable of providing that interface.

Otherwise it returns false when no matching interface exists. However, **this method declares `throws SQLException`**, so code must handle errors when the JDBC implementation cannot determine capability.

Java SE 26 Javadoc recommends implementing `isWrapperFor` more cheaply than `unwrap`, allowing callers to check beforehand before unwraps likely to fail. Yet it is not a zero-cost check and does not replace timeouts or connection health checks.

### 3.2. `unwrap` — Returning a Properly Typed Object

`connection.unwrap(DriverFeature.class)` has generic type `T`, so the compiler knows the result is `DriverFeature`; no manual cast to an implementation type is needed afterward.

Javadoc specifies the result may be:

1. The receiver, if the receiver implements the interface.
2. An object inside the wrapper implementing the interface.
3. A **proxy** of the receiver or delegate implementing the interface.
4. The result of querying recursively down the delegate chain.

Therefore **object identity is not promised**, nor is obtaining the physical connection.

If no matching implementation is found, `unwrap` throws **`SQLException`**. This is the proper checked exception in a JDBC context; do not substitute `ClassCastException` from direct casting.

### 3.3. Relationship Between the Two Methods

By contract, if `isWrapperFor(SomeInterface.class)` returns true, `unwrap(SomeInterface.class)` for the same interface **should succeed under stable state**. Yet a connection can close/fail between the two calls. Hence:

```java
if (connection.isWrapperFor(DriverFeature.class)) {
    DriverFeature feature =
            connection.unwrap(DriverFeature.class);
    // Use feature within the connection's lifetime.
}
```

This is an **illustrative snippet** where `connection` and `DriverFeature` are declared in the appropriate scope and the caller handles `SQLException`. Complete logic also needs an unsupported branch and exception policy.

### 3.4. Passing an Exact Interface

The `unwrap(Class<T>)` contract is documented for the **interface** you want to use. Choose the right version's **public driver extension interface**. Do not pass `connection.getClass()` because that is only the outermost wrapper's runtime class; do not pick internal classes by names spotted in stack traces.

A common mistake:

```java
// Not how to obtain a vendor feature:
Connection physical =
        connection.unwrap(Connection.class);
```

Because the outer proxy already implements `Connection`, `unwrap(Connection.class)` may simply return that same proxy. This is **not** an API to "get the underlying physical socket" or bypass the pool.

## 4. Why Are Casts and instanceof Insufficient?

A wrapper chain can look like:

```text
        Application reference
            Connection
                |
                v
       Pool connection proxy
      implements Connection only
                |
                v
        Observability proxy
      implements Connection only
                |
                v
         Driver connection
      implements Connection and
           VendorFeature
```

Consequently:

```text
connection instanceof VendorFeature          = false
connection.isWrapperFor(VendorFeature.class)  = true
connection.unwrap(VendorFeature.class)        = valid vendor API
```

Direct cast:

```java
VendorFeature feature = (VendorFeature) connection;
```

can cause `ClassCastException`. `instanceof` checks only the **outermost** object; it does not inspect delegates.

Using `isWrapperFor`/`unwrap` per contract is better because:

- It does not depend on pool class names.
- It supports multi-layered wrapper chains.
- It returns the exact compile-time type.
- It signals unsupported via JDBC semantics rather than failed casts.
- It works identically across other JDBC types implementing `Wrapper`.

**Condition:** Wrapper implementations must properly support the interface and delegate lookup. If a pool blocks or does not expose an extension, do not try to break the abstraction via reflection or accessing internal fields. Check driver/pool configuration and pick a public fallback/solution.

## 5. Choosing the Right Public Driver API

A actively maintained real-world example: pgJDBC defines **`org.postgresql.PGConnection`**, a public extension interface for PostgreSQL features. `PGConnection` **does not itself extend `java.sql.Connection`**; the driver connection implementation can implement both interfaces.

Pattern:

```java
org.postgresql.PGConnection pg =
        connection.unwrap(org.postgresql.PGConnection.class);
```

This snippet is **not JDK-only**: it requires a matching pgJDBC dependency version. `connection` must genuinely come from the PostgreSQL driver through an open connection, potentially through a pool.

Do not rely on concrete class `org.postgresql.jdbc.PgConnection` or a pool's proxy class. `PGConnection` is the public interface documented by pgJDBC; use the type the vendor commits to supporting.

Other drivers have their own extension APIs:
- Oracle JDBC has several published `oracle.jdbc.*` extension interfaces/classes.
- Microsoft JDBC Driver for SQL Server has public `SQLServer...` types/extension methods.
- Some drivers may provide no extension at all for the feature you want.

**Do not write code guessing vendor type names**. Consult the exact Javadocs of the driver you are running. If an application supports multiple DBs, encapsulate vendor knowledge inside an adapter instead of importing vendor types across every service.

### Compile-Time vs. Runtime Dependencies

Code referencing `PGConnection.class` needs the **pgJDBC JAR at compile time**. Runtime must also load a compatible version. If class versions diverge:

- `NoClassDefFoundError` can result from a missing dependency.
- `NoSuchMethodError` can happen when compiling against a newer API but running with an older JAR.
- Two class loaders can load the same API name into **two distinct `Class` objects**, causing `unwrap` not to recognize the desired type.
- Driver implementations and pools can change wrapper behavior across releases.

Pin/track dependency versions, test the final deployed artifact, and avoid duplicate driver JARs.

## 6. Complete Java 17+ Example: Two Wrapper Layers and Typed Unwrap

The demo creates:

- `driver`: dynamic proxy implementing `Connection` **and** `DriverFeature`.
- `inner`: proxy implementing only `Connection`, wrapping `driver`.
- `outer`: proxy implementing only `Connection`, wrapping `inner`.
- `MissingFeature`: interface implemented by no object in the chain.

There is no real database; `java.lang.reflect.Proxy` is used to write a runnable simulation with far less code than implementing every method of `Connection`.

### 6.1. File `WrapperDemo.java`

```java
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.sql.Connection;
import java.sql.SQLException;
import java.sql.SQLFeatureNotSupportedException;

public final class WrapperDemo {
    // An extension interface need not extend Connection.
    public interface DriverFeature {
        String driverTag() throws SQLException;
    }
    public interface MissingFeature { }

    private static int passed;

    private static void check(String name, boolean ok) {
        if (!ok) throw new AssertionError("FAIL " + name);
        System.out.println("PASS " + name);
        passed++;
    }

    private static final class Layer implements InvocationHandler {
        private final Connection downstream;
        private final boolean driver;
        private boolean closed;

        Layer(Connection downstream, boolean driver) {
            this.downstream = downstream;
            this.driver = driver;
        }

        static Connection create(Connection downstream, boolean driver) {
            Class<?>[] apis = driver
                    ? new Class<?>[]{Connection.class, DriverFeature.class}
                    : new Class<?>[]{Connection.class};

            return (Connection) Proxy.newProxyInstance(
                    WrapperDemo.class.getClassLoader(),
                    apis,
                    new Layer(downstream, driver));
        }

        @Override
        public Object invoke(Object proxy, Method method, Object[] args)
                throws Throwable {
            String name = method.getName();

            if (method.getDeclaringClass() == Object.class) {
                return switch (name) {
                    case "equals" -> proxy == args[0];
                    case "hashCode" -> System.identityHashCode(proxy);
                    case "toString" -> driver
                            ? "driver-mock" : "wrapper-mock";
                    default -> throw new IllegalStateException(name);
                };
            }

            if (name.equals("isClosed")) {
                return closed;
            }

            if (name.equals("close")) {
                if (!closed) {
                    closed = true;
                    if (downstream != null) downstream.close();
                }
                return null;
            }

            if (closed) {
                throw new SQLException("Connection handle is closed");
            }

            if (name.equals("isWrapperFor")) {
                Class<?> iface = (Class<?>) args[0];
                return iface.isInstance(proxy)
                        || (downstream != null
                        && downstream.isWrapperFor(iface));
            }

            if (name.equals("unwrap")) {
                Class<?> iface = (Class<?>) args[0];
                if (iface.isInstance(proxy)) return iface.cast(proxy);
                if (downstream != null) return downstream.unwrap(iface);
                throw new SQLException("Unsupported interface: "
                        + iface.getName());
            }

            if (name.equals("driverTag") && driver) {
                return "mock-driver/1";
            }

            throw new SQLFeatureNotSupportedException(
                    "Not a database: " + name);
        }
    }

    public static void main(String[] args) throws SQLException {
        Connection driver = Layer.create(null, true);
        Connection inner = Layer.create(driver, false);
        Connection outer = Layer.create(inner, false);

        try (Connection borrowed = outer) {
            boolean failedCast = false;
            try {
                DriverFeature ignored = (DriverFeature) borrowed;
            } catch (ClassCastException expected) {
                failedCast = true;
            }

            check("direct-cast-fails", failedCast);
            check("generic-connection",
                    borrowed instanceof Connection);
            check("typed-wrapper-detects-feature",
                    borrowed.isWrapperFor(DriverFeature.class));
            check("unwrap-is-typed",
                    "mock-driver/1".equals(
                            borrowed.unwrap(DriverFeature.class)
                                    .driverTag()));
            check("two-hop-wrapper",
                    inner.isWrapperFor(DriverFeature.class));
            check("unwrap-connection-interface",
                    borrowed.isWrapperFor(Connection.class)
                    && borrowed.unwrap(Connection.class)
                            instanceof Connection);
            check("missing-feature-reported",
                    !borrowed.isWrapperFor(MissingFeature.class));

            boolean throwsSql = false;
            try {
                borrowed.unwrap(MissingFeature.class);
            } catch (SQLException expected) {
                throwsSql = true;
            }
            check("missing-unwrap-throws-sql", throwsSql);

            check("driver-feature-different-from-connection",
                    !Connection.class.isAssignableFrom(
                            DriverFeature.class));
            check("open-during-scope",
                    !borrowed.isClosed() && !driver.isClosed());
        }

        check("outer-closed-after-scope", outer.isClosed());
        check("delegate-closed-in-demo", driver.isClosed());

        boolean deniedAfterClose = false;
        try {
            driver.unwrap(DriverFeature.class).driverTag();
        } catch (SQLException expected) {
            deniedAfterClose = true;
        }
        check("extension-handle-after-close-rejected",
                deniedAfterClose);

        System.out.println("passed=" + passed);
    }
}
```

### 6.2. Compile and Run Commands

In the directory containing the file:

```bash
javac --release 17 -encoding UTF-8 WrapperDemo.java
java WrapperDemo
```

Works identically on Linux/macOS or Windows PowerShell when JDK 17+ is on PATH.

### 6.3. Exact Verified Stdout

```text
PASS direct-cast-fails
PASS generic-connection
PASS typed-wrapper-detects-feature
PASS unwrap-is-typed
PASS two-hop-wrapper
PASS unwrap-connection-interface
PASS missing-feature-reported
PASS missing-unwrap-throws-sql
PASS driver-feature-different-from-connection
PASS open-during-scope
PASS outer-closed-after-scope
PASS delegate-closed-in-demo
PASS extension-handle-after-close-rejected
passed=13
```

The code was compiled with `javac --release 17` and run on OpenJDK 24; all **13/13 assertions PASS**.

### 6.4. Understanding Results by Contract

| Test | Meaning |
| --- | --- |
| `direct-cast-fails` | Outer proxy does not implement extension even though inner driver does. |
| `generic-connection` | Outer is still a `Connection` from the application's perspective. |
| `typed-wrapper-detects-feature` | `isWrapperFor` traverses the delegate chain. |
| `unwrap-is-typed` | `unwrap` returns the typed `DriverFeature`, allowing `driverTag` to be called. |
| `two-hop-wrapper` | An intermediate wrapper also exposes the inner extension. |
| `unwrap-connection-interface` | Outer implements `Connection`, so it can satisfy that interface itself. |
| `missing-feature-reported` | Unsupported interface reports false. |
| `missing-unwrap-throws-sql` | When interface is not found, `unwrap` throws `SQLException`. |
| `driver-feature-different-from-connection` | Extensions are not required to extend `Connection`. |
| `open-during-scope` | Borrowed handle is open inside the try block. |
| `outer-closed-after-scope` | Try-with-resources invokes close on outer. |
| `delegate-closed-in-demo` | The mock implements close propagation across delegates. |
| `extension-handle-after-close-rejected` | The mock throws an error when using the feature after close. |

**Do not confuse the demo with a real pool:** `Layer.close` here actively closes every mock layer for testing. Real pools normally close the **logical handle** and **reuse the physical connection**; never copy this handler verbatim as a connection pool.

## 7. Why Does the Demo Use `java.lang.reflect.Proxy`?

`Connection` has many methods. Implementing all of them manually just to demonstrate two `Wrapper` methods would dilute the lesson. Java dynamic proxies let you choose the interfaces a runtime object implements:

```java
Class<?>[] driverApis = {
    Connection.class, DriverFeature.class
};
Class<?>[] wrapperApis = {
    Connection.class
};
```

`Proxy.newProxyInstance(...)` creates an object with those exact interfaces; `InvocationHandler.invoke` handles method calls.

When the proxy is `outer` and the caller requests `DriverFeature.class`:

1. `iface.isInstance(outer)` is false.
2. `outer` calls `inner.isWrapperFor(iface)` or `inner.unwrap(iface)`.
3. `inner` does not implement the feature either, continuing to `driver`.
4. `driver` implements the feature and returns the typed proxy.
5. The caller uses `DriverFeature` without casting `outer`.

If `MissingFeature.class` is requested, none of the three implement it; `isWrapperFor` returns false and `unwrap` at the end of the chain throws `SQLException`.

In real applications, pools/proxies contain complex logic for statements, transactions, instrumentation, and session resets. The demo runs no SQL and throws `SQLFeatureNotSupportedException` for out-of-scope methods. It is a **contract simulation**, not a production JDBC driver.

## 8. Real-World Integration with pgJDBC

`org.postgresql.PGConnection` is a good example because it is a public extension interface. To compile the Java code you need the matching pgJDBC dependency version; to run it you need a PostgreSQL server and a live connection.

### 8.1. Helper Requiring PGConnection

```java
import java.sql.Connection;
import java.sql.SQLException;
import org.postgresql.PGConnection;

static PGConnection requirePg(Connection connection)
        throws SQLException {
    if (!connection.isWrapperFor(PGConnection.class)) {
        throw new SQLException(
                "This connection does not expose pgJDBC PGConnection");
    }
    return connection.unwrap(PGConnection.class);
}
```

This is an **illustrative method** that must be placed in a class with the pgJDBC runtime dependency. Do not treat it as a JDK-only example; `org.postgresql.*` is not part of `java.sql`.

You can add a fallback if the feature is optional, or fail clearly if the application strictly requires it.

### 8.2. LISTEN/NOTIFY

Current pgJDBC provides `PGConnection.getNotifications()` and overload `getNotifications(int timeoutMillis)`. On an open connection:

```java
import java.sql.Connection;
import java.sql.Statement;
import org.postgresql.PGConnection;
import org.postgresql.PGNotification;

// Inside a method with Connection conn and a real PostgreSQL server:
PGConnection pg = conn.unwrap(PGConnection.class);

try (Statement stmt = conn.createStatement()) {
    stmt.execute("LISTEN orders_changed");
}

PGNotification[] received = pg.getNotifications();
for (PGNotification n : received) {
    System.out.println(n.getName()
            + ": " + n.getParameter());
}
```

This is an **integration snippet, not standalone**. It has no fixed stdout: notification counts depend on server/session/transactions and can be zero. Without a PostgreSQL connection and pgJDBC dependency, the code does not run.

pgJDBC documentation notes there is no dedicated background reader thread for notifications; applications must call `getNotifications` to collect received events. The timeout overload can **block**; `timeoutMillis == 0` can wait indefinitely. Never call an indefinite wait on an HTTP request thread. For production event processing, design a dedicated connection, cancellation/timeouts, retries, and separate lifecycle management.

### 8.3. COPY API

`PGConnection.getCopyAPI()` enables COPY streaming. Snippet:

```java
PGConnection pg = conn.unwrap(PGConnection.class);
org.postgresql.copy.CopyManager copy = pg.getCopyAPI();
```

This code also requires a real pgJDBC dependency/connection; performing COPY also requires SQL, stream input/output, and dedicated exception handling. Do not use the COPY extension merely because you can unwrap it if a standard `PreparedStatement` already meets your needs.

### 8.4. A Vendor Interface Does Not Grant Physical Connection Ownership

Even though pgJDBC provides `PGConnection`, the unwrapped object **does not grant ownership over the physical connection**. Inside a pool:

```java
try (Connection conn = dataSource.getConnection()) {
    PGConnection pg = conn.unwrap(PGConnection.class);
    // Call PostgreSQL API right inside this scope.
}
```

This is an integration snippet needing a configured `dataSource` and pgJDBC. Try-with-resources closes the **borrowed handle**. Do not keep `pg` after the block, and do not close the underlying delegate independently.

## 9. Logical Connection and Physical Connection Are Different

### 9.1. How Does a Connection Pool Work?

Under the `javax.sql.PooledConnection` contract, a pool manages physical database connections and hands **logical `Connection` handles** to the application. When the application calls `close()` on the logical handle, the pool is notified and can **recycle the physical connection** instead of closing the socket.

Therefore:

- **The application owns** the borrowed logical handle within a scope.
- **The pool owns** the physical connection and session lifecycle.
- **The driver extension** obtained from `unwrap` may only be used within the valid scope of the borrowed handle.
- Calling `close()` on the physical connection directly can break the pool, causing connection reuse failures or leaks.

Do not read `unwrap(Connection.class)` as "get physical". The result might even be the pool proxy itself.

### 9.2. Try-with-resources Remains the Right Default

```java
try (Connection conn = dataSource.getConnection()) {
    // Standard JDBC operations
    // Optional driver extension access
}
```

This snippet requires a real `javax.sql.DataSource`. It guarantees the borrowed connection handle is closed even if inner logic throws an exception, per `AutoCloseable` semantics.

For application-managed transactions, commit/rollback before closing per policy. `Connection.close` Javadoc highlights that behavior with an active transaction may be implementation-dependent. If a framework manages transactions, do not manually commit/rollback/change `autoCommit` outside its rules.

### 9.3. Do Not Cache Unwrapped Objects Out of Scope

Lifetime mistake:

```java
// Wrong idea: caching PGConnection in a singleton and
// reusing it in another request after the connection returned to the pool.
```

The extension reference may point to a physical resource currently used by another request or already closed. Consequences:
- Races between requests and transaction boundaries.
- Session state contamination.
- Calling APIs on an invalidated connection.
- Bypassing the wrapper's access/monitoring policies.
- Breaking pool retry/reset semantics.

**Rule:** Borrow connection → unwrap → use feature → finish transaction → close borrowed handle. Never store the extension in a singleton field or return it from a method that already closed the logical handle.

## 10. Do Not Bypass Wrapper Controls

A pool or framework may wrap standard JDBC methods to track:
- Transaction boundaries, auto-commit, commit/rollback.
- Metrics, spans, logging.
- Query timeout/cancellation.
- Resource leaks, session cleanup.
- Application-layer authentication/authorization.

Calling vendor-specific APIs directly on an underlying object may **bypass some of those hooks**. Therefore:

1. Use extensions only when clearly required.
2. Prefer standard `Connection` for standardized tasks.
3. Never use reflection to access private pool delegate fields.
4. Never call driver-specific close/abort/configure methods that desynchronize with the pool.
5. Never share a borrowed `Connection` across threads unless the driver/pool explicitly documents thread safety.
6. With COPY/replication, bound stream sizes, timeouts, and connection lifetimes.
7. With notifications, use a managed listener lifecycle; never block request threads indefinitely.
8. Log failures without exposing database URLs containing credentials or sensitive data.

`unwrap` is a type-safe access gate, **not** a way to evade sandbox/transaction policies.

## 11. Other JDBC Objects Supporting `Wrapper`

It is not only `Connection`. Several JDBC interfaces extend `Wrapper`:

| Receiver | When unwrapping makes sense | What to avoid |
| --- | --- | --- |
| `Connection` | Database session extension | Confusing with physical pool connection |
| `Statement` | Driver-specific statement capability | Expecting `Connection`-level interfaces |
| `PreparedStatement` | Prepared statement extension | Bypassing parameter binding/transaction policy |
| `CallableStatement` | Callable statement extension | Relying on unsupported vendor calls |
| `ResultSet` | ResultSet-specific optimization | Assuming it exposes connection features |
| `DataSource` | DataSource/pool-specific public interface | Using it to bypass pool lifecycle |
| `DatabaseMetaData` | Vendor-specific metadata | Casting to internal implementations |

`Vendor...` types are not always present. Look up **the right extension for the corresponding receiver**. That `ResultSet` implements `Wrapper` does not mean it provides `PGConnection`. Use extensions on the object documented by the vendor.

### Is `isWrapperFor` on `DataSource` the Same as on `Connection`?

Both use the `Wrapper` interface, yet they are **different objects**. A `DataSource` may expose pool configuration APIs, whereas a `Connection` exposes driver/session APIs. Do not call `dataSource.unwrap(PGConnection.class)` simply because the connections it produces talk to PostgreSQL; `PGConnection` is normally an extension on `Connection`.

## 12. Designing Adapters to Reduce Vendor Coupling

An application targeting only PostgreSQL might call `PGConnection` in the persistence layer. To support multiple databases, separating a business interface is cleaner:

```java
public interface DatabaseNotifications {
    java.util.List<String> readPending()
            throws java.sql.SQLException;
}
```

This is an **illustrative interface** without an implementation. A PostgreSQL implementation can take a borrowed connection, unwrap `PGConnection`, and fetch pending events. Other databases can implement it via another mechanism or report unsupported.

Benefits:
- Business logic does not import `org.postgresql.*`.
- Capability detection and diagnostics live in one place.
- Easy to test fallbacks on non-PostgreSQL databases.
- Easier driver/pool version upgrades.
- Timeouts/transactions/connection lifetimes can be managed at a single boundary.

### Is the Capability Optional or Required?

If optional, code can do:

```java
if (conn.isWrapperFor(DriverFeature.class)) {
    DriverFeature ext = conn.unwrap(DriverFeature.class);
    // Fast path via driver extension.
} else {
    // Standard JDBC API or product-approved behavior.
}
```

This is an illustrative snippet using `DriverFeature` declared in the fixture. If the feature is **required**, do not fall back silently to subtly wrong logic. Throw `SQLFeatureNotSupportedException` or a domain exception stating the capability requirement is unmet.

Even when checking beforehand, both `isWrapperFor` and `unwrap` still need an exception policy; do not confuse "unsupported" with "broken connection".

## 13. Unit and Integration Testing

### 13.1. Principle-Level Unit Tests

The fixture verified:
- Outer proxy does not implement the vendor interface; direct cast fails.
- Two wrappers still locate the extension on the delegate.
- `isWrapperFor(Connection.class)` is true.
- `unwrap(DriverFeature.class)` provides a callable method.
- Unsupported interface → false/`SQLException`.
- Connection is closed by try-with-resources.
- Mock disallows using the extension after close.

It **needs no** database and is unaffected by pool versions. This is mechanism-level contract testing.

### 13.2. Integration Tests with Real Drivers/Pools

| Case | Setup | Expectation |
| --- | --- | --- |
| Direct driver | JDBC connection without pool | Vendor interface properly recognized |
| Pooled connection | `DataSource.getConnection()` from pool | Valid wrapper traversal or clear unsupported signal |
| Two proxy layers | Pool + tracing/transaction wrapper | Extension works if wrappers support it |
| Different database | Driver without extension | Fallback or required-feature error |
| Wrong interface | Pass API type not belonging to driver | `isWrapperFor` false; `unwrap` throws `SQLException` |
| Driver upgrade | Swap version in test environment | No linkage/classloader errors |
| Pool handle close | `close` borrowed connection | Unwrapped reference not used afterward |
| Reborrow | Return A to pool, acquire B | A's extension is not retained for reuse |
| Server permissions | Feature requires SQL privileges | Clear SQL error, not mistaken for unwrap failure |
| Transaction manager | Managed transaction | Vendor operations obey policy |
| Packaged artifact | Fat JAR/containers | Driver and API dependencies remain intact |
| Statement/ResultSet extension | Correct JDBC receiver type | Unwraps to right vendor interface |
| Concurrency | Multiple requests | Borrowed handles not shared against contract |

An integration test can use a PostgreSQL instance in CI and pgJDBC, while **managing credentials, database lifecycle, and test isolation**. Never hardcode server ports/passwords or assume the whole system supports an interface merely because the unit fixture passed.

### 13.3. Reasonable Assertions

With a real driver:

```java
try (Connection conn = dataSource.getConnection()) {
    if (!conn.isWrapperFor(PGConnection.class)) {
        throw new AssertionError("PGConnection unavailable");
    }
    PGConnection pg = conn.unwrap(PGConnection.class);
    if (pg == null) {
        throw new AssertionError("Invalid unwrap result");
    }
}
```

This snippet is **not standalone**: it needs a constructed `DataSource`, pgJDBC dependency, PostgreSQL server, and imports. Do not assert `pg == conn` since Javadoc does not guarantee object identity. Do not assert concrete pool proxy class names.

## 14. Common Errors and How to Handle Them

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `ClassCastException` | Casting outer wrapper directly | Use `isWrapperFor`/`unwrap` with an interface |
| `isWrapperFor` false | Interface not exposed or wrong driver | Check public vendor API, pool/config/version |
| `unwrap` throws `SQLException` | Unsupported interface or JDBC error | Catch error; distinguish capability vs. connection failure |
| `NoClassDefFoundError` | Missing vendor API JAR at runtime | Fix dependency packaging |
| `NoSuchMethodError` | Compile/run driver versions mismatched | Pin versions, check classpath |
| `SQLFeatureNotSupportedException` | Driver does not support feature | Fall back or report unsupported |
| Feature fails after close | Reference used outside lifetime | Keep scope inside try-with-resources |
| Database feature error | Permissions/transaction/server config | Fix server-side policy, not just unwrap |
| Pooled connection corrupted | Closed physical delegate outside pool | Close only the borrowed logical handle |
| Unwrapping to `Connection.class` does not yield driver | Outer already is a `Connection` | Unwrap to **the exact extension interface** |
| Unit passes, production fails | Pool/version/classloader differs | Integration test in real environment |

### Misconceptions to Avoid

**1. `connection instanceof VendorInterface` being false means the driver lacks the feature.**  
False. The outer wrapper may not implement the extension while the delegate does.

**2. `unwrap` always returns the pool's innermost object.**  
False. The API allows returning the receiver or an appropriate proxy; it does not imply the physical connection.

**3. Casting to an implementation class because its name appeared in logs.**  
Fragile; that class may be internal and change when upgrading drivers/pools.

**4. `isWrapperFor` never throws an error.**  
False. The method declares `SQLException`.

**5. If `isWrapperFor` is true, you can omit catching `SQLException` on `unwrap`.**  
No. The connection can close/fail between calls; JDBC code still needs error handling.

**6. `unwrap(Connection.class)` bypasses the pool.**  
No. The proxy may return itself because it already implements `Connection`.

**7. Simply adding the vendor JAR to the classpath makes proxies expose extensions.**  
Not necessarily. Pools/wrappers must also support the contract and target the right interface.

**8. You can close the extension handle separately and keep using the pooled connection.**  
No. The extension can affect the physical resource managed by the pool.

**9. You can cache an extension in a singleton and reuse it across requests.**  
No. Its lifetime is no longer than the borrowed connection handle's.

**10. Driver extensions are portable across databases.**  
No. The `unwrap` mechanism is portable; extension APIs are vendor-specific.

**11. Using reflection to read private pool fields when `unwrap` returns false.**  
Not a supported API; can break pooling, security, and module encapsulation.

**12. Setting auto-commit also requires unwrapping.**  
False. `Connection.setAutoCommit` is standard JDBC; call it directly.

**13. `PGConnection` must extend `java.sql.Connection`.**  
No. Public pgJDBC interfaces are independent; driver objects can implement both.

**14. Every `ResultSet` instance can unwrap `PGConnection`.**  
No. The `Wrapper` contract applies per receiver and the interfaces that receiver supports.

**15. Testing with a fake driver is enough to prove a real pool.**  
No. Test against the actual pool and driver/version used in production.

**16. When a connection pool returns the logical handle to the pool, the extension object remains valid.**  
Never assume this. Never use after close/recycle.

**17. Successful unwrap means the PostgreSQL feature is ready on the server.**  
No. Permissions, transactions, network, and server support still matter.

**18. Catching every exception and continuing as if the feature did not matter.**  
No. If the feature is mandatory, fail clearly; if optional, fall back with verified semantics.

## 15. Self-Check Questions

**1. Why can casting `(PGConnection) connection` from a pool fail?**  
Because the outer proxy usually implements only `Connection`, not `PGConnection` directly.

**2. Which standard method checks an interface down the delegate chain?**  
`isWrapperFor(Interface.class)`.

**3. Which standard method returns the typed extension?**  
`unwrap(Interface.class)`, which may throw `SQLException`.

**4. Does `unwrap` always return the physical driver connection?**  
No. It may return the receiver, a delegate, or a matching proxy.

**5. Is `unwrap(Connection.class)` a way to obtain the physical object?**  
No. The outer wrapper implements `Connection` itself and can satisfy it directly.

**6. Does `PGConnection` belong to the JDK or pgJDBC?**  
pgJDBC. Requires compile-time and runtime dependency.

**7. Must `PGConnection` extend `Connection`?**  
No. Extension interfaces can be independent.

**8. Which resource should be closed after using an extension from a pooled connection?**  
Close the original borrowed logical `Connection` via try-with-resources; do not close the physical delegate directly.

**9. If `isWrapperFor` is false, must execution fail?**  
Depends on whether the feature is required or optional. Fall back when semantics are equivalent, or report unsupported.

**10. Should `PGConnection` be stored in a singleton outside the borrowed connection's lifetime?**  
No, because the pool can recycle the session and expire the handle.

**11. Does `Connection.commit` require unwrapping?**  
No. That is standard JDBC.

**12. Why must you test against the production pool if unit mocks pass?**  
Mocks verify contracts; concrete pools/drivers involve classloaders, wrapper behavior, versions, and server state.

**13. If `getNotifications()` returns an empty array, does that mean unwrap failed?**  
No. There may simply be no notifications yet or none delivered yet; check server/session/transaction state.

**14. What does a runtime `NoSuchMethodError` typically suggest?**  
Compile/runtime binary API mismatch or inconsistent driver versions.

**15. What should you do when `unwrap` returns a proxy instead of a concrete driver object?**  
Use the **requested interface**; do not cast further into internal implementation classes.

## 16. Current Documentation

- [Java SE 26 — `java.sql.Wrapper`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/Wrapper.html): contract for `unwrap`, `isWrapperFor`, delegates, and proxies.
- [Java SE 26 — `java.sql.Connection`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/Connection.html): `Connection` extends `Wrapper`/`AutoCloseable`, close and transaction semantics.
- [Java SE 26 — `javax.sql.DataSource`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/javax/sql/DataSource.html): datasource and `Wrapper`.
- [Java SE 26 — `javax.sql.PooledConnection`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/javax/sql/PooledConnection.html): logical handle and physical connection ownership.
- [Java SE 26 — `Statement`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/Statement.html) and [`ResultSet`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/ResultSet.html): JDBC types with `Wrapper`.
- [Java SE 26 — `SQLException`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLException.html), [`SQLFeatureNotSupportedException`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLFeatureNotSupportedException.html): error contracts.
- [Java SE 26 — `Proxy`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/reflect/Proxy.html) and [`InvocationHandler`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/reflect/InvocationHandler.html): dynamic proxy used in the demo.
- [pgJDBC `PGConnection` interface](https://github.com/pgjdbc/pgjdbc/blob/master/pgjdbc/src/main/java/org/postgresql/PGConnection.java): public extension interface of the PostgreSQL JDBC driver.
- [pgJDBC PostgreSQL features](https://vlsi.github.io/pgjdbc/documentation/postgresql-features/): using `Connection.unwrap(PGConnection.class)` for COPY, LISTEN/NOTIFY, and related capabilities.
- [pgJDBC LISTEN/NOTIFY](https://vlsi.github.io/pgjdbc/documentation/postgresql-features/listen-notify/): notifications, timeouts, and lack of a background reader thread.

**Conclusion:** The right way to access JDBC extension APIs is to **request the right public vendor interface** via `isWrapperFor` and `unwrap`, rather than guessing casts on a wrapper. Keep extensions within the lifetime of the borrowed connection, handle `SQLException` and unsupported capabilities, prefer standard JDBC whenever available, and integration-test with real drivers/pools/servers before deploying vendor-dependent features.
