# JDBC Connections: `Wrapper.isWrapperFor` and `unwrap`

## Learning Objectives

When a Java application accesses a database, the object returned by `DataSource.getConnection()` or a connection pool may **not be the exact underlying driver object**. It may be a proxy/wrapper created by a pool, framework, observability layer, or the JDBC driver itself. The standard `java.sql.Wrapper` interface lets you check for and access **an interface behind wrapper layers** without risky direct casting.

After this lesson, you will be able to:

- Understand the purpose of `java.sql.Wrapper` in JDBC and know which APIs use it, such as `Connection`, `Statement`, `PreparedStatement`, `ResultSet`, `DatabaseMetaData`, and `DataSource`.
- Read the exact contract of `boolean isWrapperFor(Class<?> iface) throws SQLException` and `<T> T unwrap(Class<T> iface) throws SQLException`.
- Distinguish **the receiver object**, **direct delegate**, **delegate behind multiple wrapper layers**, and **returned proxy**.
- Check interface support before accessing driver-specific extensions, keeping a **standard JDBC** path when a driver does not provide the requested interface.
- Understand that `isWrapperFor` returning `true` guarantees the matching `unwrap` succeeds under a compliant JDBC implementation's contract, yet **does not guarantee returning the exact identity of the raw physical connection**.
- Avoid common connection pool mistakes: direct casting, using unwrapped objects outside connection scope, double closing, or bypassing pool transaction/close management.
- Compile and run **a standalone Java 17+ example**, simulating two layers of `Connection` proxies and an inner extension interface without installing any driver or database.
- Structure integration tests with **real drivers and pools** when adopting this mechanism in an application, because unwrapping depends on implementation and driver version.

**Special Note:** the knowledge presented follows the JDBC API **still valid in Java SE 26**. `Wrapper` is a standard interface in `java.sql` (present since Java 6/JDBC 4.0 and still used in modern JDKs), not a legacy feature needing replacement. Examples prioritize Java 17+.

## 1. Why Does JDBC Need `Wrapper`?

Java applications usually interact only with standard interfaces:

```java
Connection connection = dataSource.getConnection();
PreparedStatement statement = connection.prepareStatement("SELECT 1");
ResultSet resultSet = statement.executeQuery();
```

The snippet above **illustrates code inside a method**, requiring a configured `DataSource` and a real JDBC driver; it is not a standalone program.

In practice, `connection` may be an object issued by a connection pool:

```text
Business code
    |
    |  Connection (JDBC interface)
    v
Connection pool proxy
    |
    v
Metrics / tracing wrapper
    |
    v
JDBC driver connection
    |
    +--> Vendor-specific feature interface
```

If the driver vendor provides an extra API beyond standard JDBC, such as accessing a specialized setting, doing the following is **unreliable**:

```java
// Unsafe if connection is a pool proxy:
VendorConnection nativeConnection = (VendorConnection) connection;
```

`VendorConnection` here is a **placeholder name** for a driver type, not a standard Java SE API. If `connection` is actually a proxy implementing `java.sql.Connection` without **implementing the vendor type**, casting can throw `ClassCastException`.

The solution is to query the object through the `Wrapper` interface:

```java
if (connection.isWrapperFor(VendorFeature.class)) {
    VendorFeature feature = connection.unwrap(VendorFeature.class);
    feature.enableVendorOption();
}
```

`VendorFeature` and `enableVendorOption` are **illustrative APIs** without full definitions in this snippet. Production code must use the actual interface provided by the JDBC driver library, and only when a feature is genuinely needed. The self-runnable example in this lesson defines `VendorFeature` itself to observe the mechanism without pretending it is a real driver API.

**Core point:** `Connection` may not directly be an instance of the extension interface, yet **it knows how to unwrap to an inner object** that has that interface.

## 2. What Does `java.sql.Wrapper` Define?

The Java SE 26 Javadoc declares exactly two methods:

```java
boolean isWrapperFor(Class<?> iface) throws SQLException;

<T> T unwrap(Class<T> iface) throws SQLException;
```

These are **API signatures**, not a manual redefinition of the `Wrapper` interface.

`Wrapper` resides in package `java.sql` within the standard `java.sql` module. Core JDBC interfaces are designed to extend `Wrapper`, so applications normally call directly:

```java
connection.isWrapperFor(MyInterface.class);
connection.unwrap(MyInterface.class);
```

rather than casting `Connection` to `Wrapper`. However, you can write helpers accepting `Wrapper` when sharing logic across `Connection`, `Statement`, `ResultSet`, and other JDBC objects.

### 2.1. Quick Comparison

| API | Purpose | Return | Possible errors |
| --- | --- | --- | --- |
| `isWrapperFor(Class<?> iface)` | Asks whether the current object or a delegate it wraps supports the interface. | `boolean` | `SQLException` if an error occurs determining unwrap capability |
| `unwrap(Class<T> iface)` | Obtains an object or proxy **implementing interface T** to invoke its methods. | `T` | `SQLException` if no supporting object is found or another JDBC error occurs |

**Same parameter:** both accept a `Class` object representing **the interface to access**, such as `Connection.class` or `SomeVendorExtension.class`. Do not pass interface names as `String`s or arbitrary driver-generated class names.

### 2.2. What Does `isWrapperFor` Actually Check?

According to Java SE 26:

- Returns `true` if the receiver object **implements that interface itself**.
- Or returns `true` if it **directly or indirectly wraps** an object implementing that interface.
- Otherwise returns `false`.
- May throw `SQLException` if the check cannot be performed due to an error.
- Designed as a **relatively inexpensive check** compared to attempting an `unwrap` that might fail.
- When `isWrapperFor(iface)` returns `true`, a contract-compliant implementation must allow `unwrap(iface)` to succeed.

A normal `Connection` already implements `Connection`, so `connection.isWrapperFor(Connection.class)` must in principle be `true`. This is **not** proof that another driver connection sits underneath; the current object itself may simply implement that interface.

### 2.3. What Does `unwrap` Return?

The Javadoc states `unwrap(iface)` returns an object **implementing the requested interface**. It may be:

1. The receiver itself, if that object implements the interface.
2. The directly wrapped delegate object.
3. A delegate behind multiple wrapper layers.
4. **A proxy** representing one of the objects above.

Therefore, proper usage is:

```java
MyExtension extension = connection.unwrap(MyExtension.class);
// Use methods belonging to interface MyExtension.
```

Do not assume:

```java
// NOT a general guarantee:
connection.unwrap(Connection.class) == connection
```

Returning the same reference may hold for some implementations, but it is **not a mandatory JDBC invariant**. Nor may you assume `unwrap` always returns a **raw physical connection** stripped of all proxies.

### 2.4. When an Interface Is Unsupported

If neither the receiver nor its delegates implement the requested interface, `unwrap` must throw `SQLException` per contract. Do not rely on it returning `null` to signal unsupported.

```java
if (!connection.isWrapperFor(VendorFeature.class)) {
    // Vendor feature is unavailable through this Connection.
} else {
    VendorFeature feature = connection.unwrap(VendorFeature.class);
    // Specialized feature can be used.
}
```

**Distinction:** `false` means "the requested interface is absent", whereas an exception from `isWrapperFor` means "unable to check due to an error". Do not catch every `SQLException` and treat it as `false`; infrastructure errors still need handling.

## 3. "Directly Implements" vs. "Indirectly Wraps"

Imagine:

```text
Connection outerProxy : Connection, Wrapper
        |
        v
Connection innerProxy : Connection, Wrapper
        |
        v
VendorSession : VendorFeature
```

`outerProxy` does not implement `VendorFeature`, yet it can discover the delegate:

```text
outerProxy.isWrapperFor(VendorFeature.class)
    |
    +--> outerProxy implements directly? NO
    |
    +--> innerProxy implements directly? NO
    |
    +--> innerProxy wraps VendorSession? YES
    |
    +--> true
```

And:

```text
outerProxy.unwrap(VendorFeature.class)
    |
    +--> searches for interface through wrapper layers
    |
    +--> VendorSession or proxy for VendorSession
    |
    +--> invokes driverTag() via VendorFeature
```

This is the exact behavior `Wrapper` was designed to standardize. An application may not know how many proxies sit inside a pool/framework.

**However:** "standard wrapping" depends on the implementation. If a third-party proxy fails to implement `Wrapper` rules properly or blocks access to a delegate, you have no license to bypass it via reflection into private pool fields. When issues arise, inspect the driver/pool version and actual contract.

## 4. JDBC Interfaces That Already Extend `Wrapper`

Per Java SE 26 Javadoc, the following interfaces provide `isWrapperFor`/`unwrap`:

| Interface | Usage example |
| --- | --- |
| `java.sql.Connection` | Connection wrapped by a driver or pool |
| `java.sql.Statement` | Statement created by driver/framework |
| `java.sql.PreparedStatement` | Prepared statement, possibly wrapped by a statement cache |
| `java.sql.CallableStatement` | Stored procedure call through proxy |
| `java.sql.ResultSet` | Result set wrapped by tracing/driver |
| `java.sql.DatabaseMetaData` | Connection metadata from driver |
| `java.sql.ResultSetMetaData` | Per-column metadata |
| `java.sql.ParameterMetaData` | Prepared parameter metadata |
| `javax.sql.DataSource` | Connection-creating object, possibly a pooled `DataSource` |
| `javax.sql.RowSet` and subinterfaces | Standard row-set structures with `Wrapper` |
| `javax.sql.RowSetMetaData` | Rowset metadata |

**Mind the scope:** Calling `dataSource.unwrap(SomeConnectionInterface.class)` is not equivalent to `dataSource.getConnection().unwrap(SomeConnectionInterface.class)`. `DataSource` represents a **factory**, whereas `Connection` represents **a connection session**; they are distinct objects wrapping different delegates.

Likewise, `statement.unwrap(VendorStatementExtension.class)` and `connection.unwrap(VendorConnectionExtension.class)` serve two different targets. Not every `Wrapper` can traverse to every other JDBC object in an application.

## 5. Practical Usage: Check Support Before Unwrapping

In an application with a vendor driver and connection pool, a safe pattern is:

```java
try (Connection connection = dataSource.getConnection()) {
    if (connection.isWrapperFor(MyVendorExtension.class)) {
        MyVendorExtension extension =
                connection.unwrap(MyVendorExtension.class);
        extension.applyFeature();
    } else {
        // Portable JDBC path or choose not to use this feature.
    }
}
```

**This is an illustrative integration snippet, not self-runnable**: it needs a real `dataSource` and `MyVendorExtension`/`applyFeature` supplied by the driver. The `try-with-resources` block manages **the `Connection` object received by the application from the pool**.

### 5.1. Why Check First?

- Avoids assuming every driver version supports the interface.
- Avoids assuming every proxy implements the vendor interface directly.
- Enables choosing a standard processing path when the extension is unavailable.
- Expresses feature detection cleanly instead of scattering `ClassCastException` catches.
- Avoids unnecessary failing `unwrap` calls.

Still, `isWrapperFor` also declares `throws SQLException`. Do not treat it as an error-free check or a "pure API" needing no exception handling.

### 5.2. What If Support Changes Between Check and Use?

By contract, `true` should lead to a successful `unwrap` under valid conditions. However, **no contract turns a closed, disconnected, or pool-reclaimed connection into a permanently usable object**. In real code, continue handling `SQLException` from `unwrap` and subsequent operations.

Do not use `isWrapperFor` as a health check or connectivity test. It does not replace `Connection.isValid(timeout)`, timeout rules, or required SQL/transaction operations.

### 5.3. When Should You Call unwrap Directly?

If software **cannot operate at all** without a mandatory extension, you can call `unwrap(MyVendorExtension.class)` directly, catch `SQLException`, and return a clear configuration error. When the extension is an **optional feature**, the `isWrapperFor` followed by `unwrap` pattern is usually cleaner and more appropriate.

**Calling both is not mandatory** as a rigid rule. Choose based on business policy and driver contract.

## 6. Standalone Java 17+ Example: Two Connection Proxy Layers, One Vendor Interface

To verify without installing a DB or driver, the following program uses `java.lang.reflect.Proxy` to create two objects implementing `Connection`. Each proxy delegates `isWrapperFor` and `unwrap` to the object it wraps.

**Transparent limitation:** This is a **simulation of `Wrapper` behavior**, **not a JDBC driver**, and executes no SQL. `Connection` methods outside the demo's minimal set throw `SQLFeatureNotSupportedException`; the example proves only the wrapper contract and simple proxy lifecycle. For evaluating real drivers/pools, see the integration testing section.

### 6.1. File Tree

```text
jdbc-wrapper-demo/
└── JdbcWrapperDemo.java
```

No external libraries outside the JDK are needed; `java.sql` is a standard module.

### 6.2. Complete File `JdbcWrapperDemo.java`

```java
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.sql.Connection;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.SQLFeatureNotSupportedException;
import java.sql.Wrapper;

public final class JdbcWrapperDemo {
    public interface VendorFeature {
        String driverTag();
    }

    private static final class VendorSession implements VendorFeature {
        @Override
        public String driverTag() { return "DEMO_DRIVER"; }
    }

    private static final class ConnectionProxyHandler implements InvocationHandler {
        private final Object delegate;
        private boolean closed;

        ConnectionProxyHandler(Object delegate) { this.delegate = delegate; }

        @Override
        public Object invoke(Object proxy, Method method, Object[] args)
                throws SQLException {
            String name = method.getName();
            if (name.equals("isWrapperFor")) {
                Class<?> iface = (Class<?>) args[0];
                return iface.isInstance(proxy)
                        || iface.isInstance(delegate)
                        || (delegate instanceof Wrapper w && w.isWrapperFor(iface));
            }
            if (name.equals("unwrap")) {
                Class<?> iface = (Class<?>) args[0];
                if (iface.isInstance(proxy)) return iface.cast(proxy);
                if (iface.isInstance(delegate)) return iface.cast(delegate);
                if (delegate instanceof Wrapper w) return w.unwrap(iface);
                throw new SQLException("No object implements " + iface.getName());
            }
            if (name.equals("close")) {
                closed = true;
                if (delegate instanceof Connection c) c.close();
                return null;
            }
            if (name.equals("isClosed")) return closed;
            if (name.equals("toString")) return "DemoConnectionProxy";
            if (name.equals("equals")) return proxy == args[0];
            if (name.equals("hashCode")) return System.identityHashCode(proxy);
            throw new SQLFeatureNotSupportedException(
                    "This example is not a database driver: " + name);
        }
    }

    private static Connection wrap(Object delegate) {
        return (Connection) Proxy.newProxyInstance(
                JdbcWrapperDemo.class.getClassLoader(),
                new Class<?>[] {Connection.class},
                new ConnectionProxyHandler(delegate));
    }

    private static void check(String label, boolean result) {
        if (!result) throw new AssertionError(label);
        System.out.println(label + "=true");
    }

    public static void main(String[] args) throws SQLException {
        Connection inner = wrap(new VendorSession());
        Connection outer = wrap(inner);

        check("outerIsConnection", outer instanceof Connection);
        check("outerNotVendorFeature", !(outer instanceof VendorFeature));
        check("supportsJdbcInterface", outer.isWrapperFor(Connection.class));
        check("supportsIndirectVendor", outer.isWrapperFor(VendorFeature.class));

        VendorFeature feature = outer.unwrap(VendorFeature.class);
        check("unwrapVendorTag", feature.driverTag().equals("DEMO_DRIVER"));
        check("unwrapJdbcType", outer.unwrap(Connection.class) instanceof Connection);
        check("unrelatedInterfaceFalse", !outer.isWrapperFor(ResultSet.class));

        boolean failedAsExpected = false;
        try {
            outer.unwrap(ResultSet.class);
        } catch (SQLException expected) {
            failedAsExpected = true;
        }
        check("unsupportedUnwrapThrowsSQLException", failedAsExpected);

        outer.close();
        check("outerClosed", outer.isClosed());
        check("innerClosed", inner.isClosed());
    }
}
```

### 6.3. Compile and Run

In the directory containing the file:

```bash
javac --release 17 JdbcWrapperDemo.java
java JdbcWrapperDemo
```

Works identically in PowerShell, cmd, or Bash terminals if JDK 17+ `javac`/`java` is on `PATH`.

### 6.4. Exact Verified Stdout on OpenJDK 24

```text
outerIsConnection=true
outerNotVendorFeature=true
supportsJdbcInterface=true
supportsIndirectVendor=true
unwrapVendorTag=true
unwrapJdbcType=true
unrelatedInterfaceFalse=true
unsupportedUnwrapThrowsSQLException=true
outerClosed=true
innerClosed=true
```

These are **10 assertion-checked tests**, not an unconditional list of printouts. If any check fails, `check(...)` throws `AssertionError` and the program halts. The code was compiled with `javac --release 17` and run on JDK 24.

### 6.5. Interpreting Each Output Line

| Line | What it proves |
| --- | --- |
| `outerIsConnection` | The outer proxy implements `java.sql.Connection`. |
| `outerNotVendorFeature` | The outer proxy **does not directly implement** the vendor interface, making direct casting inappropriate. |
| `supportsJdbcInterface` | The object implements `Connection` itself, so it supports unwrapping to that interface. |
| `supportsIndirectVendor` | `isWrapperFor` traverses outer → inner → `VendorSession`. |
| `unwrapVendorTag` | `unwrap(VendorFeature.class)` accesses the deeply nested interface and calls its method. |
| `unwrapJdbcType` | `unwrap(Connection.class)` returns an object implementing `Connection`, without checking identity. |
| `unrelatedInterfaceFalse` | No `ResultSet` exists in the wrapping chain, so the check returns `false`. |
| `unsupportedUnwrapThrowsSQLException` | `unwrap(ResultSet.class)` throws `SQLException` rather than returning `null`. |
| `outerClosed` | The outer proxy receives the close call. |
| `innerClosed` | The demo implementation forwards close to the inner proxy. |

**Do not generalize the demo's `close` behavior to real pools:** a pooled connection's `close()` typically returns the logical connection to the pool rather than necessarily closing a physical DB socket. The demo only illustrates simulating wrapper lifecycle. Never build a production `Connection` proxy based on the 30-line demo handler: JDBC has dozens of methods requiring strict contracts, error handling, and transaction management.

## 7. Analyzing the Mechanism in `ConnectionProxyHandler`

### 7.1. Why `Proxy.newProxyInstance`?

`java.sql.Connection` is a large interface. Writing a class implementing all of it just to illustrate two `Wrapper` methods would obscure the lesson. Java dynamic proxies let you choose which interfaces the runtime object implements:

```java
return (Connection) Proxy.newProxyInstance(
        JdbcWrapperDemo.class.getClassLoader(),
        new Class<?>[] {Connection.class},
        new ConnectionProxyHandler(delegate));
```

This is a **snippet inside the `wrap` helper**. We use the demo class's `ClassLoader` so the proxy can implement the right interface at runtime.

**Do not use reflection to unwrap real drivers.** In production JDBC applications, call `Connection.isWrapperFor`/`unwrap` directly per contract; dynamic proxies are solely a tool to build an illustrative model in this lesson.

### 7.2. Check Self First

`iface.isInstance(proxy)` checks whether the current proxy implements the requested interface. If `iface=Connection.class`, this condition holds. This is why `isWrapperFor(Connection.class)` can return `true` **even without a delegate**.

### 7.3. Check Direct Delegate

`iface.isInstance(delegate)` checks the immediate inner delegate. If the delegate already implements `VendorFeature`, no deeper traversal is needed.

### 7.4. Recurse Through Nested Wrappers

`delegate instanceof Wrapper w && w.isWrapperFor(iface)` delegates the query onward if the delegate is also a `Wrapper`. For example, `outer` knows `inner`, and `inner` knows `VendorSession`. `unwrap` likewise recurses down the same chain.

**For real drivers:** never assume the wrapper chain is always a simple list or free of cycles; pool/driver implementations are responsible for managing that. The demo example has no cycles and is not a production wrapper library.

### 7.5. Return Proxy or Delegate Typed to the Interface

`iface.cast(proxy)` is a checked dynamic cast; it runs only after `iface.isInstance(proxy)`. If the delegate matches, `iface.cast(delegate)` is returned. The indirect path calls `w.unwrap(iface)` per contract.

Avoid taking an `Object raw` and casting it to an implementation class different from the requested interface. If code truly needs a specialized API, request **the exact interface needed**.

### 7.6. Unsupported Path Throws `SQLException`

`throw new SQLException("No object implements " + iface.getName());` demonstrates the required outcome when no matching interface is found. This is the exception specified by the `unwrap` contract, rather than `ClassCastException` from arbitrary casting.

### 7.7. Why Are Other JDBC Methods Not Implemented?

The handler intentionally throws:

```java
throw new SQLFeatureNotSupportedException(
        "This example is not a database driver: " + name);
```

This expresses the mock's limitation. `SQLFeatureNotSupportedException` is a `SQLException` subclass used when an optional JDBC feature is unsupported. **This does not mean** real drivers or connections use that exact exception for all `unwrap` failures: the `Wrapper.unwrap` contract only requires `SQLException` when the interface is not found.

## 8. `DataSource` Differs from `Connection` When Unwrapping

`javax.sql.DataSource` also extends `Wrapper`. However, `DataSource` wrappers typically handle **configuration and connection provisioning**, rather than representing a DB session directly.

```java
// dataSource is a configured DataSource:
if (dataSource.isWrapperFor(VendorDataSourceConfig.class)) {
    VendorDataSourceConfig settings =
            dataSource.unwrap(VendorDataSourceConfig.class);
    // Use settings if this API is actually supported.
}

try (Connection connection = dataSource.getConnection()) {
    if (connection.isWrapperFor(VendorConnectionFeature.class)) {
        VendorConnectionFeature feature =
                connection.unwrap(VendorConnectionFeature.class);
        // Feature belonging to this connection session.
    }
}
```

This is an **illustrative integration snippet**, with two placeholder vendor interface names; it is not standalone. Read the real driver Javadoc before writing such code.

| Object | Scope |
| --- | --- |
| `DataSource` | Factory/pool configuration and connection provisioning |
| `Connection` | A logical JDBC session, transaction context, and session lifecycle |
| `Statement` / `PreparedStatement` | A statement, prepared operation, and statement-specific options |
| `ResultSet` | Result set and cursor-related capabilities |

**Do not infer:** if `DataSource` supports `VendorDataSourceConfig`, every `Connection` from that `DataSource` can also `unwrap` to that type. The two wrapper chains are distinct.

## 9. `Statement`, `PreparedStatement`, and `ResultSet`

When a driver provides a dedicated extension for prepared statements, unwrapping the right target object matters more than "unwrapping as deep as possible".

Model example:

```java
try (Connection connection = dataSource.getConnection();
     PreparedStatement ps = connection.prepareStatement(
             "SELECT id FROM orders WHERE id = ?")) {
    ps.setLong(1, id);

    if (ps.isWrapperFor(MyStatementExtension.class)) {
        MyStatementExtension extra = ps.unwrap(MyStatementExtension.class);
        extra.setDriverSpecificHint();
    }

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            long orderId = rs.getLong(1);
            // Process results.
        }
    }
}
```

This is an **illustrative snippet**, requiring `dataSource`, `id`, an `orders` table, and a vendor-supplied extension. It cannot run without a database.

Some JDBC pools also wrap `Statement` to manage statement caching or metrics; thus casting `ps` directly to a vendor type is unreliable as well.

**Order and lifecycle note:** Extension methods must be invoked at times permitted by the driver, such as before execution if they affect statement execution. Do not retain `extra` for reuse after `ps` has been closed.

## 10. How Do `Class.cast`, `instanceof`, and `unwrap` Differ?

### `instanceof`

```java
boolean direct = connection instanceof MyVendorInterface;
```

Checks whether the directly held object implements the interface. If it is a pooled proxy that does not implement the vendor interface yet wraps an object that does, the result can be `false`.

### `Class.isInstance`

```java
boolean direct = MyVendorInterface.class.isInstance(connection);
```

Similar to `instanceof`, with the interface represented by a runtime `Class`. Does not traverse the delegate chain automatically.

### `Class.cast`

```java
MyVendorInterface x = MyVendorInterface.class.cast(connection);
```

Casts only the object held directly; **can throw `ClassCastException`**, does not query `Wrapper`, and does not recurse through pools.

### `Wrapper.isWrapperFor`

```java
boolean available = connection.isWrapperFor(MyVendorInterface.class);
```

Can return `true` even when `instanceof` returns `false`, because the wrapper knows the interface exists on a delegate. Can throw `SQLException`.

### `Wrapper.unwrap`

```java
MyVendorInterface x = connection.unwrap(MyVendorInterface.class);
```

Retrieves an object or proxy implementing the requested interface; can throw `SQLException` when unsupported. This is the **standard JDBC API** for accessing delegate capabilities.

**Conclusion:** `unwrap` is not merely another form of `Class.cast`. It can traverse wrapper layers, check contracts, and return an appropriate proxy.

## 11. Interfaces Are an Important Requirement

Javadoc describes the `iface` parameter as a `Class` **defining an interface**. In Java, `Class<T>` syntax permits passing other class types, yet that **does not mean drivers are responsible for supporting unwrapping to every concrete implementation class**.

Prefer:

```java
if (connection.isWrapperFor(VendorExtensionInterface.class)) {
    VendorExtensionInterface vendor =
            connection.unwrap(VendorExtensionInterface.class);
}
```

over:

```java
// Do not rely on a concrete class not guaranteed by the driver:
Object x = connection.unwrap(SomeInternalDriverClass.class);
```

Both names here are **hypothetical**, not Java SE packages. If driver docs describe specific usage with a concrete type, that is a **vendor-specific contract**; do not turn it into a general JDBC guarantee.

Benefits of interfaces:

- Decouples applications from implementation details that can change across driver versions.
- Enables mocks/fakes to test capabilities at the interface layer.
- Simplifies optional feature handling.
- Reduces any perceived need for reflective access to internal pool classes.
- Clarifies supported methods and lifetimes.

## 12. Working with Connection Pools: Protecting Resource Lifecycle

This section is critical when applications use HikariCP, application server pools, or another pooling library.

### 12.1. A "Pooled Connection" Can Be a Logical Handle

A pool issues a `Connection` to the caller. When the caller invokes `close()`, it usually **returns the logical handle to the pool** instead of closing the physical socket. Exact details are decided by the pool.

`unwrap` may return another proxy or an inner driver object. **Do not assume the returned object shares the same `close` rules as the logical handle.**

### 12.2. Do Not Close the Raw Delegate Separately

**Unsafe:**

```java
Connection pooled = dataSource.getConnection();
Connection raw = pooled.unwrap(Connection.class);
raw.close();
pooled.close();
```

This snippet is an **illustrative anti-pattern**. The issue is not that `unwrap(Connection.class)` always returns the raw connection; it might return a proxy or itself. The issue is that **the application is trying to manage two references** as two independently owned resources when they may represent the same logical/physical session. If it actually touches the physical delegate, closing outside pool lifecycle can destroy a connection managed by the pool.

**Proper direction:**

```java
try (Connection pooled = dataSource.getConnection()) {
    if (pooled.isWrapperFor(MyVendorExtension.class)) {
        MyVendorExtension ext = pooled.unwrap(MyVendorExtension.class);
        ext.doVendorOperation();
    }
    // JDBC operations use the same pooled handle.
}
// Only close the pooled object issued to the caller.
```

This is an illustrative pattern requiring a real driver extension. **Connection ownership** resides on the handle from `DataSource`; the extension is used within that lifetime.

### 12.3. Do Not Cache Delegates Long-Term

`unwrap` does not mean creating a connection you can keep forever. Avoid storing:

```java
// Anti-pattern: global variable holding an extension tied to a temporary connection.
static Object cachedUnwrapped;
```

If a request borrows a connection from a pool, storing a delegate in a singleton can:

- Point to a connection already returned to the pool.
- Bypass the current request's transaction controls.
- Cause use-after-close or calls into another request's session.
- Disrupt the application server/pool's metrics or validation.
- Violate concurrency/thread-safety limits.

**All actions on the extension must occur while the logical connection is still validly owned**, following driver and pool documentation.

### 12.4. Do Not Replace Standard Transaction APIs with Vendor Hacks

When JDBC already offers standard methods like `setAutoCommit`, `setReadOnly`, `setTransactionIsolation`, `commit`, `rollback`, `setNetworkTimeout`, or `isValid`, prefer those APIs whenever they meet requirements. Do not unwrap merely to call an equivalent method on an internal implementation.

This reduces driver coupling and avoids bypassing pool reset/transaction synchronization rules.

## 13. When the Interface Is Unsupported: Fallback Policies

Not every vendor feature is essential.

### 13.1. Optional Features

```java
static boolean tryVendorFeature(
        Connection connection, VendorExtensionInterface.class) {
    // Conceptual idea only, NOT a valid Java signature.
    return false;
}
```

The snippet above is **only a conceptual sketch**; to avoid misleading signatures, use the real generic helper in section 13.2. **Do not copy this sketch into a project.**

**Correct model:**

```java
if (connection.isWrapperFor(MyVendorExtension.class)) {
    connection.unwrap(MyVendorExtension.class).applyOptionalFeature();
} else {
    // Continue with standard JDBC, if the feature is genuinely optional.
}
```

If the extension is absent, code still runs along the portable path; do this only when skipping the extension does not alter business correctness.

### 13.2. Generic Helper to Check and Retrieve Extensions

A reusable helper across `Wrapper` types:

```java
import java.sql.SQLException;
import java.sql.Wrapper;
import java.util.Optional;

public final class JdbcExtensionSupport {
    private JdbcExtensionSupport() {}

    public static <T> Optional<T> tryUnwrap(
            Wrapper wrapper, Class<T> extensionType) throws SQLException {
        if (!wrapper.isWrapperFor(extensionType)) {
            return Optional.empty();
        }
        return Optional.of(wrapper.unwrap(extensionType));
    }
}
```

This is a **standalone Java class** using current APIs, compilable on Java 17+, though it is only a helper with no `main`; when integrating, pass a type actually supported by the driver.

Usage example:

```java
Optional<MyVendorExtension> ext =
        JdbcExtensionSupport.tryUnwrap(
                connection, MyVendorExtension.class);
if (ext.isPresent()) {
    ext.get().applyOptionalFeature();
}
```

Note: `Optional.of(...)` assumes the driver obeys the `unwrap` contract and returns a non-null object when supported. If an unusual vendor driver returns null, that is an implementation/contract issue to investigate, not something to silently treat as success.

**Do not swallow `SQLException`:** the helper still declares `throws SQLException`. Connection access or driver configuration errors belong in the application's JDBC error handling layer.

### 13.3. Mandatory Features

If business logic cannot operate without the extension, throw a clear configuration error:

```java
if (!connection.isWrapperFor(RequiredVendorFeature.class)) {
    throw new SQLException(
            "Configured JDBC driver/pool does not expose required interface");
}
RequiredVendorFeature feature =
        connection.unwrap(RequiredVendorFeature.class);
```

This is an **integration snippet**; `RequiredVendorFeature` is only an example. Never fall back silently to unsafe logic if the extension is truly required for data/transactions.

## 14. Driver and Library Compatibility

**`Wrapper` is a stable API**, while **vendor extension interfaces are not portable**.

### 14.1. Dependencies

Code referencing `VendorExtension.class` must compile against the library providing that interface. If the interface resides in the driver JAR, the project may need to declare the appropriate dependency. Avoid arbitrary string `Class.forName(...)` and reflection just to dodge a dependency when a clean adapter can be designed.

For multi-driver support, an **adapter pattern** isolating vendor handling from business code is usually preferable:

```text
BusinessService
       |
       v
PortableRepository (java.sql)
       |
       +--> Default JDBC operations
       |
       +--> VendorAdapterA (optionally unwraps VendorAInterface)
       |
       +--> VendorAdapterB (optionally unwraps VendorBInterface)
```

### 14.2. Changing Drivers or Upgrading Versions

When upgrading drivers, re-verify:

- Does the extension interface still exist in the same package?
- Does the connection pool still expose that interface via `isWrapperFor` and `unwrap`?
- Did extension API semantics change when running inside a transaction?
- Can equivalent behavior now be implemented with newer standard JDBC?
- Did the pool add/remove a proxy layer that breaks casting to an implementation class?
- Are timing constraints relative to close/reuse/prepare/execute still valid for the extension?

**Do not treat results from one driver as a rule for all drivers.**

### 14.3. Class Loaders and Module Paths

JDBC drivers/pools may run inside application servers, plugin class loaders, or named modules. An interface with the "same name" loaded from **two different class loaders** is not the same `Class` object. `isWrapperFor(iface)` takes an exact `Class<?>`, so dependency and class loader alignment affects results.

In large projects, avoid duplicating vendor APIs in incompatible class loaders; verify the classpath/module path and how the application deploys drivers.

## 15. Distinguishing Related Errors

| Symptom | Common meaning | Resolution |
| --- | --- | --- |
| `ClassCastException` when casting a pooled connection to a vendor implementation | Outer proxy does not implement the concrete type | Switch to `isWrapperFor`/`unwrap` with an interface |
| `isWrapperFor(...) == false` | Interface not exposed by the wrapper chain | Use portable path or report missing required capability |
| `isWrapperFor(...)` throws `SQLException` | JDBC error determining unwrap capability | Handle/log via JDBC error path; do not treat as `false` by default |
| `unwrap(...)` throws `SQLException` | Interface not found or error during unwrap | Check type/driver/pool; catch `SQLException` with helpful messaging |
| `SQLFeatureNotSupportedException` | Optional JDBC feature unsupported by driver | Check JDBC alternatives and driver capabilities |
| `connection.isClosed() == true` | Logical handle already closed | Do not use extensions tied to that connection |
| Extension works yet transaction behavior is odd | Bypassed pool/framework semantics | Use standard JDBC when available; read driver/pool docs |
| Cannot import vendor interface | Missing dependency or version mismatch | Add appropriate driver API; avoid casting by implementation name |
| Same driver behaves differently through a pool | Pool applies its own proxy/wrapper policy | Test driver and pool together via integration tests |
| `unwrap(Connection.class)` does not return "raw" as expected | Wrappers may return themselves or a proxy | Do not use `Connection.class` to break out of pool layers |
| Extension stops working after try-with-resources | Connection already returned to the pool | Do not retain extension beyond connection borrow lifetime |

### `SQLException` Does Not Always Mean "Unsupported"

The `unwrap` contract requires `SQLException` when the interface is not found, yet `isWrapperFor` can also throw due to internal errors. Therefore in critical applications, classify messages/causes/SQLState per **the specific driver contract** instead of using a catch-all that turns every error into a missing feature.

## 16. Testing with Real Drivers and Pools

The mock example in section 6 tests the **algorithmic contract**, yet does not prove behavior on PostgreSQL, SQL Server, Oracle, MySQL, or a specific pool. Before production deployment, run **integration tests**:

| Test case | What to verify |
| --- | --- |
| Standard JDBC without extensions | `Connection` runs queries/transactions normally without depending on `unwrap` |
| `isWrapperFor(Connection.class)` | Returns true for objects implementing `Connection` per contract |
| Supported driver extension | `isWrapperFor(VendorInterface.class)` is true and `unwrap` returns an object implementing it |
| Unsupported interface | `isWrapperFor` is false; `unwrap` throws `SQLException` if called |
| Direct driver, no pool | Behavior matches driver Javadoc |
| Same driver through pool | Behavior holds through the pool proxy |
| Two wrapper layers | Extension remains exposed if implementations support it |
| Execute vendor method | Output/side effects are correct inside transactions |
| `close`/return to pool | No connection leaks, no improper closing of raw physical sessions |
| Reuse across requests | Extension is not retained across requests |
| Statement extension | `Statement` or `PreparedStatement` unwraps to the right type at the right time |
| ResultSet extension | Cursor not retained after result set closes |
| Driver version upgrade | API and behavior do not break unexpectedly |
| Failure path | `SQLException` logged/classified, rollback and cleanup handled properly |

### Test Suggestion Combined with `try-with-resources`

```java
try (Connection c = dataSource.getConnection()) {
    if (!c.isValid(3)) {
        throw new SQLException("Connection invalid");
    }
    if (c.isWrapperFor(MyVendorExtension.class)) {
        MyVendorExtension ext = c.unwrap(MyVendorExtension.class);
        ext.runCheck();
    }
}
```

This is an **integration template**, requiring `dataSource`, real driver interfaces/methods, a DB, and environment-appropriate timeouts. `isValid(3)` validates the connection per JDBC contract with timeout in seconds; **it is a different check from `isWrapperFor`**.

**Do not build tests relying solely on the class name of `c.getClass()`**. Pools or drivers can change implementations/proxies while remaining completely JDBC-compliant. Test against **interfaces, behavior, and ownership**.

## 17. Common Design Mistakes and How to Avoid Them

1. **Directly casting a pooled connection** to a driver class and catching `ClassCastException`: use `isWrapperFor` + `unwrap` with an interface; otherwise choose a portable fallback or report configuration failure.
2. **Assuming `unwrap` always returns the raw physical connection**: Javadoc permits returning a proxy; there is no guarantee of identity, physical sockets, or direct management rights.
3. **Closing both proxy and delegate as two separate resources**: close only the handle issued by `DataSource` per documented lifecycle.
4. **Storing an extension in a static/cached variable**: can outlive the logical connection; use it strictly within the request/transaction scope that borrowed the connection.
5. **Calling `unwrap` with concrete internal driver classes** based on guesswork: the API expects a `Class` defining an interface; rely on vendor-supported interfaces.
6. **Swallowing all `SQLException`s** and assuming unsupported: distinguish "extension absent" from infrastructure failures.
7. **Treating `isWrapperFor` as a health check**: it does not prove the DB is still connected or a transaction is valid.
8. **Equating `DataSource` and `Connection` unwrapping**: they have different ownership scopes and are not guaranteed to expose the same interfaces.
9. **Using extensions when standard JDBC has an equivalent**: couples code to a vendor and may bypass pool logic.
10. **Relying on class identity/`getClass().getName()`** in business logic: proxies can change on pool upgrades.
11. **Testing only the raw driver without the pool**: production applications may use different proxies than integration tests.
12. **Omitting the vendor interface dependency**: code can miss classes at compile/runtime or hit incompatible class loaders.

## 18. Self-Check Questions

**1. Which package does `Wrapper` belong to, and does it need dependencies outside the JDK?**

`java.sql.Wrapper` is in the standard `java.sql` module. No external dependency is needed to call this API. Using a specific driver's extension interface requires the corresponding driver library.

**2. Does `isWrapperFor(iface)` check the current object or the whole delegate chain?**

Both. If the object implements the interface itself, it returns true; if it directly or indirectly wraps an object implementing the interface, it also returns true per contract.

**3. If `connection instanceof VendorFeature` returns false, can `isWrapperFor(VendorFeature.class)` return true?**

Yes. `connection` may be a pool proxy implementing only `Connection`, wrapping a delegate that has `VendorFeature`.

**4. Does `unwrap(Connection.class)` always return the raw connection and always differ from `connection`?**

No. It can return the same object, a delegate, or a proxy implementing `Connection`. Never use it to assume you have escaped the pool.

**5. Does calling `unwrap(UnsupportedInterface.class)` when unsupported return null?**

By contract, it throws `SQLException` when no object implementing that interface is found. Do not use null checks as the default handling path.

**6. Is calling `isWrapperFor` before `unwrap` mandatory?**

No. If the feature is mandatory, you can call `unwrap` and handle `SQLException`. When optional, checking first cleanly decides the fallback path.

**7. Can `isWrapperFor` throw `SQLException`?**

Yes. It is not a guaranteed error-free check. `false` and `SQLException` are two distinct states.

**8. Should you close an `unwrap`ped object immediately after use?**

Not by default. If it is the delegate of a pooled logical connection, closing it directly can break pool lifecycle. Keep ownership on the caller-borrowed `Connection`, unless the vendor explicitly documents another management contract.

**9. If `DataSource` implements `Wrapper`, must `dataSource.unwrap(Connection.class)` return a `Connection`?**

No. `DataSource` is a factory, not a `Connection` session. You can only unwrap interfaces supported by the `DataSource` or its own delegates.

**10. If standard JDBC already has a method equivalent to a vendor feature, which should you choose?**

Usually prefer standard JDBC for portability, reduced coupling, and better alignment with connection pooling/transaction management.

**11. Why test through a real connection pool if the fake demo passed?**

Because each pool/driver can expose different extensions, proxy structures, and close semantics. The demo only verifies a simulated implementation of part of `Wrapper`.

**12. Does `isWrapperFor(Connection.class) == true` prove the `Connection` is connected to the DB?**

No. It only confirms access to the `Connection` interface, not a liveness check. Use `isValid` or appropriate JDBC operations for health checks.

## Official Documentation and Current Best Practices

- [Oracle Java SE 26 — `java.sql.Wrapper`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/Wrapper.html): contract for `isWrapperFor` and `unwrap`, delegate chains, and proxy return rules.
- [Oracle Java SE 26 — `java.sql.Connection`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/Connection.html): extends `Wrapper`, `AutoCloseable`, `isValid`, transactions, and closing.
- [Oracle Java SE 26 — `java.sql.Statement`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/Statement.html): statement extends `Wrapper`.
- [Oracle Java SE 26 — `java.sql.PreparedStatement`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/PreparedStatement.html): prepared statements and JDBC extension handling.
- [Oracle Java SE 26 — `java.sql.ResultSet`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/ResultSet.html): result sets and wrapper APIs.
- [Oracle Java SE 26 — `javax.sql.DataSource`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/javax/sql/DataSource.html): `DataSource` extends `Wrapper`, connection provider, and pooling lifecycle.
- [Oracle Java SE 26 — `java.sql.SQLException`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLException.html): checked exceptions, SQLState, and diagnostics.
- [Oracle Java SE 26 — `SQLFeatureNotSupportedException`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLFeatureNotSupportedException.html): when a driver does not support an optional JDBC feature.
- [Microsoft Learn — JDBC Driver for SQL Server: Wrappers and interfaces](https://learn.microsoft.com/en-us/sql/connect/jdbc/wrappers-and-interfaces): real-world driver example supporting `Wrapper`; do not turn vendor details into general JDBC rules.

**Remember:** `isWrapperFor(MyInterface.class)` asks whether the JDBC object **directly or indirectly exposes an interface**; `unwrap(MyInterface.class)` returns an **object or proxy implementing that interface**, or throws `SQLException` when unsupported. It is the standard bridge for JDBC driver-specific features in proxy/pool systems, **not a tool for bypassing connection ownership, transactions, or lifecycle**. Unwrap only when needed, always prefer portable JDBC if it satisfies business requirements, and test with real drivers/pools before release.
