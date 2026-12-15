# Automatic Discovery of java.sql.Driver via the Service Provider Mechanism in JDBC

Since **JDBC 4.0 (Java 6)**, Java applications can **automatically discover JDBC drivers** through the **Java Service Provider** mechanism. Instead of always calling `Class.forName("driver-class-name")` to force class loading, a typical application only needs a **standard-compliant driver JAR on the runtime classpath or module path**, and then calls `DriverManager.getConnection(...)` with an appropriate JDBC URL. When initialized, `DriverManager` uses service-provider loading to find implementations of `java.sql.Driver`.

This knowledge **still applies in Java 17+ and current JDKs**. However, automatic driver discovery is **different** from successfully opening a connection: the application still needs the exact driver dependency, database URL, access permissions, credentials, and proper network/TLS connectivity.

`java.sql.Driver` is a **service type**, an interface. A provider is a class implementing this interface. On the classpath, a provider is declared using a file with the exact name **`META-INF/services/java.sql.Driver`**. In a JPMS named module, a provider can be declared using `provides java.sql.Driver with ...`. `DriverManager` manages a registry of registered drivers and selects the driver that understands the URL when connecting.

This lesson belongs to the **JDBC Connections** topic and dives into:

- How `DriverManager` initializes, finds service providers, registers drivers, and selects a driver for a URL.
- Distinguishing discovery, registration, URL matching, and connection.
- The exact name and content of the service descriptor.
- When `Class.forName` is unnecessary, and when classloader/module details matter.
- A **Java 17+ example runnable immediately without a database**, verified in both states: **with and without the descriptor**.
- Troubleshooting `SQLException: No suitable driver`, packaging bugs, fat JARs, plugins, TCCL, and dynamic loading.
- The role of `DataSource`/connection pooling and security/driver lifecycle considerations.

## 1. Overall Architecture

| Component | Function |
| --- | --- |
| `java.sql.Driver` | Interface implemented by a JDBC driver. Has `connect(...)` and `acceptsURL(...)`. |
| `java.sql.DriverManager` | Manages the set of drivers, finds a driver matching the URL, and invokes it to open a connection. |
| `java.util.ServiceLoader` | Underlying mechanism for finding service provider implementations. |
| `META-INF/services/java.sql.Driver` | Service configuration file for the **classpath**. |
| `DriverManager.registerDriver(driver)` | Registers an instance into `DriverManager`'s registry. |
| `DriverManager.getDriver(url)` | Finds a driver that understands the URL; **does not open a connection**. |
| `DriverManager.getConnection(url, ...)` | Requests opening a real `Connection` if the driver can perform it. |
| `javax.sql.DataSource` | Connection-acquisition abstraction; Java docs recommend preferring it for production applications. |

Learning diagram:

```text
Application + driver library
         |
         v
runtime classpath / module path
         |
         v
META-INF/services/java.sql.Driver
or JPMS provides java.sql.Driver with ...
         |
         v
DriverManager first initialization
         |
         v
ServiceLoader<java.sql.Driver>
         |
         v
Load/instantiate provider
         |
         v
Provider self-registers DriverManager.registerDriver(...)
         |
         v
DriverManager.getDriver("jdbc:demo:memory")
         |
         v
DriverManager.getConnection("jdbc:demo:memory")
         |
         v
Driver.connect(url, properties)
         |
         +-- Unrecognized URL -> null
         +-- Recognized URL but error -> SQLException
         +-- Success -> Connection
```

This diagram describes the typical flow, **not a guarantee of the internal order of every vendor driver**. How a driver performs registration is part of its implementation; the Java API recommends that a driver create and register its instance when the driver class is loaded.

### 1.1. Three Separate Concerns

**Discovery:** the runtime environment locates the provider class. Having `DriverImpl.class` on the classpath does not automatically mean `ServiceLoader` will find it. The service descriptor or module declaration must be correct.

**Registration:** `DriverManager` maintains **registered driver instances**. A driver implementation typically calls `DriverManager.registerDriver` in a static initializer or according to its own design. Normal applications do not need to call registration manually when the driver JAR is properly prepared.

**Connection:** `getConnection` selects and invokes a driver to open a connection. A driver can be discovered and registered yet still fail due to URL, credentials, TLS, server down, or network timeout.

Never use a "driver discovered" result as proof that the database is operational.

## 2. Why Does JDBC 4.0 No Longer Require Applications to Call Class.forName?

In modern JDBC programs, usually all you need is:

```java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.SQLException;

// Illustrative snippet inside a method declared throws SQLException:
try (Connection c = DriverManager.getConnection(
        "jdbc:vendor:database", user, password)) {
    // Use the Connection created by a real driver.
}
```

`"jdbc:vendor:database"` is an **explanatory placeholder**, not a real connection URL. Vendor-specific URLs must come from driver documentation; `user`/`password` should come from a configuration layer or secret manager. The example **cannot run standalone** without a matching driver and database.

Before the JDBC SPI mechanism, code might proactively trigger a driver via:

```java
// Explicit class loading style still occasionally seen in legacy code:
Class.forName("vendor.jdbc.Driver");
```

`Class.forName` is still a valid Java API. However, for JDBC 4.0+ drivers with **properly registered services**, the application **does not need to know the driver class name** to load it manually. If you regularly have to add `Class.forName` to make things run, inspect your runtime dependencies, service descriptor, and classloader before treating it as a permanent fix.

**Explicit loading/registration may still be needed** in environments that intentionally manage drivers dynamically, such as isolated plugin classloaders. That is not a general rule for all applications.

### 2.1. The JDK Includes DriverManager, Not Every Database Driver

The `java.sql` module provides the **JDBC API**, not pre-bundled drivers for PostgreSQL/MySQL/SQL Server. The vendor's driver JAR or chosen implementation must still be present at runtime.

Successfully compiling a class that only imports `java.sql.DriverManager` **does not prove** a database driver exists at runtime. `DriverManager` is only the driver management facility.

## 3. Contract of java.sql.Driver

`java.sql.Driver` is an interface in the `java.sql` module. A JDBC driver must implement these methods:

| Method | Meaning |
| --- | --- |
| `connect(String url, Properties info)` | Attempts to create a Connection; **returns null** if the driver does not understand the URL; throws `SQLException` if it understands the URL but cannot connect. |
| `acceptsURL(String url)` | Indicates whether the driver recognizes the URL. |
| `getPropertyInfo(String url, Properties info)` | Supplies descriptions of connection properties. |
| `getMajorVersion()` / `getMinorVersion()` | Reports driver version. |
| `jdbcCompliant()` | Returns true only if it genuinely meets JDBC compliance requirements. |
| `getParentLogger()` | Accesses the driver's parent logger per the API. |

### 3.1. Driver.connect Must Not "Claim" Every URL

Suppose `DemoDriver` only supports `jdbc:demo:`:

```java
// Snippet inside a Driver implementation:
@Override
public boolean acceptsURL(String url) {
    return url != null && url.startsWith("jdbc:demo:");
}

@Override
public Connection connect(String url, Properties info) throws SQLException {
    if (!acceptsURL(url)) {
        return null;
    }
    // Create the actual Connection or throw SQLException on failure.
}
```

If the URL belongs to another vendor, the driver must return `null` so `DriverManager` can try the next driver. If the URL **is valid for it** but the server is unreachable, throw an informative `SQLException`, rather than returning `null` as if the URL did not belong to it.

`DriverManager.getDriver(url)` and `getConnection(url)` are not the same. The first finds a driver that understands the URL; the second may open a socket, authenticate credentials, negotiate TLS, and initialize DB resources.

### 3.2. Do Not Guess JDBC URL Formats

A JDBC URL typically takes the form `jdbc:subprotocol:subname`, though the trailing details depend on the vendor. `jdbc:demo:memory` in this lesson is a **simulated URL**, not a database engine built into the JDK. When working with a real database, use the URL, options, and driver class officially published by the vendor.

## 4. The Service Descriptor Name Must Be Exact

For the **classpath**, the driver JAR contents need the file:

```text
META-INF/services/java.sql.Driver
```

If the implementation class is `demo.jdbc.DemoDriver`, the file content is:

```text
demo.jdbc.DemoDriver
```

The **file name** is the fully qualified name of the **service**; the **file content** is the fully qualified name of the **provider implementation**.

Common mistakes:

- `META-INF/services/demo.jdbc.DemoDriver`: confusing the service name and provider name.
- `META-INF/services/java.sql.Driver.txt`: adding an extension prevents `ServiceLoader` from matching the exact name.
- `META-INF/services/javax.sql.Driver`: wrong service package.
- Leaving this file only in the source tree without packaging it into the runtime JAR/classpath.
- Misspelling the provider class name, making the class non-public/not implementing the interface, or having an invalid constructor.
- Packaging a shaded JAR and overwriting/losing descriptors during merging.
- Placing the metadata file under the wrong classpath root (e.g., an unwanted extra `resources` folder level).

A service file can list multiple provider classes, one per line; comments start with `#`. In Java, this file follows the standard `ServiceLoader` format; use UTF-8 **without BOM** for portability.

Command to list JAR entries:

```bash
jar tf driver.jar
```

This is a command to inspect a **hypothetical** JAR. After building, you should see both the provider class **and** `META-INF/services/java.sql.Driver`. If multiple driver dependencies are bundled in a fat JAR, configure **merging of service descriptors**, rather than simply copying class files.

### 4.1. What Happens When the Descriptor Is Missing?

`DemoDriver.class` may reside completely on the runtime classpath while **nothing triggers class initialization**. `ServiceLoader` lacks the metadata to locate the class; `DriverManager` has no registered driver, so `getDriver("jdbc:demo:...")`/`getConnection` may report `No suitable driver`.

In the hands-on section, we verify this exact behavior using **two runtime classpaths**: one with the descriptor, and one containing all driver classes without the descriptor. The app never calls `Class.forName` itself.

## 5. When Does DriverManager Discover and Register Drivers?

Java SE 26 documentation for `DriverManager` states:

- `DriverManager` initialization is **lazy**.
- `DriverManager` discovers `java.sql.Driver` service providers using `ServiceLoader`.
- Current implementations locate providers via the **thread context classloader (TCCL)** of the thread that triggers driver initialization.
- In addition to SPI, the `jdbc.drivers` system property still supports a list of driver class names.
- When selecting a connection, `DriverManager` only considers drivers **accessible to the caller** according to its classloader.

A common issue in containers: thread A touches `DriverManager` first with a TCCL that cannot see plugin X, and later plugin X is loaded by another classloader. Subsequent `getConnection` calls are not guaranteed to make `DriverManager` repeat the entire service provider discovery.

### 5.1. Discovery Does Not Equal Registration

`ServiceLoader` locates and instantiates the provider object. `DriverManager` maintains its **own registry** via `registerDriver`/`deregisterDriver`. The `Driver` Java API recommends that a driver class create and register an instance when the class is loaded.

Example in `DemoDriver`:

```java
static {
    try {
        DriverManager.registerDriver(new DemoDriver());
    } catch (SQLException e) {
        throw new ExceptionInInitializerError(e);
    }
}
```

The snippet above lives **inside the driver library**, not in the application. The app only knows the `java.sql.Driver` interface and calls `DriverManager`.

Each vendor may choose different implementation details; what the application needs is **a driver that is registered and accessible**, not knowledge of the vendor driver's constructors or static blocks.

### 5.2. Inspecting Drivers Actually Visible to the Caller

`DriverManager.getDrivers()` returns `Enumeration<Driver>`; `DriverManager.drivers()` (available since Java 9) returns `Stream<Driver>`, **containing only drivers accessible to the caller**.

```java
// Diagnostic Java 17+ snippet inside a method:
DriverManager.drivers()
        .forEach(d -> System.out.println(d.getClass().getName()));
```

Do not treat this list as "all JDBC drivers installed on the machine". Do not treat enumeration order as a stable priority order for drivers with overlapping URLs.

## 6. Complete Java 17+ Demo: Auto-Discovery With and Without a Service Descriptor

This example builds a **simulated JDBC driver** requiring no database installation, to demonstrate the SPI mechanism with real APIs. The driver returns a `Connection` as a Java dynamic proxy supporting three observable operations: `close`, `isClosed`, and `toString`. All other methods throw `SQLFeatureNotSupportedException`; the driver **does not support SQL and is not for production**.

Structure:

```text
jdbc-spi-demo/
  driver-src/demo/jdbc/DemoDriver.java
  app-src/demo/JdbcDiscoveryDemo.java
  build/
    driver/
      demo/jdbc/DemoDriver.class
      demo/jdbc/DemoDriver$1.class
      META-INF/services/java.sql.Driver
    app/demo/JdbcDiscoveryDemo.class
    no-spi/demo/jdbc/DemoDriver.class
    no-spi/demo/jdbc/DemoDriver$1.class
```

The files below are complete code compiled with `javac --release 17`.

### 6.1. Driver: `driver-src/demo/jdbc/DemoDriver.java`

```java
package demo.jdbc;

import java.lang.reflect.InvocationHandler;
import java.lang.reflect.Proxy;
import java.sql.Connection;
import java.sql.Driver;
import java.sql.DriverManager;
import java.sql.DriverPropertyInfo;
import java.sql.SQLException;
import java.sql.SQLFeatureNotSupportedException;
import java.util.Properties;
import java.util.logging.Logger;

public final class DemoDriver implements Driver {
    static {
        try {
            DriverManager.registerDriver(new DemoDriver());
        } catch (SQLException e) {
            throw new ExceptionInInitializerError(e);
        }
    }

    public DemoDriver() {}

    @Override
    public boolean acceptsURL(String url) {
        return url != null && url.startsWith("jdbc:demo:");
    }

    @Override
    public Connection connect(String url, Properties properties) throws SQLException {
        if (!acceptsURL(url)) {
            return null;
        }
        InvocationHandler handler = new InvocationHandler() {
            private boolean closed;

            @Override
            public Object invoke(Object proxy, java.lang.reflect.Method method,
                                 Object[] args) throws Throwable {
                return switch (method.getName()) {
                    case "close" -> { closed = true; yield null; }
                    case "isClosed" -> closed;
                    case "toString" -> "MockConnection(" + url + ")";
                    case "isWrapperFor" -> false;
                    default -> throw new SQLFeatureNotSupportedException(
                            "Demo is not a real database: " + method.getName());
                };
            }
        };
        return (Connection) Proxy.newProxyInstance(
                DemoDriver.class.getClassLoader(),
                new Class<?>[] { Connection.class },
                handler);
    }

    @Override
    public DriverPropertyInfo[] getPropertyInfo(String url, Properties info) {
        return new DriverPropertyInfo[0];
    }

    @Override public int getMajorVersion() { return 1; }
    @Override public int getMinorVersion() { return 0; }
    @Override public boolean jdbcCompliant() { return false; }
    @Override public Logger getParentLogger() {
        return Logger.getLogger("demo.jdbc");
    }
}
```

**Analysis:**

- The class implements `Driver` and has a public no-arg constructor so `ServiceLoader` can instantiate it.
- The static initializer calls `DriverManager.registerDriver(new DemoDriver())` per contract; the application does not need to call it.
- `acceptsURL` accepts only URLs starting with `jdbc:demo:`.
- `connect` returns `null` when the URL does not belong to the driver; returns a mock `Connection` if it does.
- `InvocationHandler` merely demonstrates creating an object implementing `Connection`; there is no database/transaction/query.
- `getParentLogger` returns a normal Java logger; `jdbcCompliant` must be `false` because the fake driver does not meet JDBC compliance.
- The class contains an anonymous nested implementation compiled by `javac` into `DemoDriver$1.class`; when testing without the descriptor, **the nested class must also be copied**, otherwise `connect` would encounter `NoClassDefFoundError`.

**Why might there be two `DemoDriver` objects?** `ServiceLoader` may instantiate a provider instance while the static initializer creates another instance to register with `DriverManager`. In the demo, what matters is that the registry holds **one registered driver** via the static block; instance details are an implementation decision.

### 6.2. App: `app-src/demo/JdbcDiscoveryDemo.java`

```java
package demo;

import java.sql.Connection;
import java.sql.Driver;
import java.sql.DriverManager;
import java.sql.SQLException;

public final class JdbcDiscoveryDemo {
    public static void main(String[] args) throws SQLException {
        long registered = DriverManager.drivers()
                .filter(d -> d.getClass().getName().equals("demo.jdbc.DemoDriver"))
                .count();
        System.out.println("registered=" + registered);

        try {
            Driver selected = DriverManager.getDriver("jdbc:demo:memory");
            System.out.println("selected=" + selected.getClass().getName());

            Connection c = DriverManager.getConnection("jdbc:demo:memory");
            try (c) {
                System.out.println("connection=" + c);
                System.out.println("closed.inTry=" + c.isClosed());
            }
            System.out.println("closed.afterTry=" + c.isClosed());
        } catch (SQLException ex) {
            System.out.println("sqlState=" + ex.getSQLState());
            System.out.println("message=" + ex.getMessage());
        }
    }
}
```

The application **does not import `DemoDriver`**, and does not call `Class.forName` or `registerDriver`. It calls only the JDBC API.

- `DriverManager.drivers()` is a diagnostic step counting the exact class name so it does not depend on other drivers in the JVM.
- `getDriver` finds the driver understanding `jdbc:demo:memory` without creating a connection.
- `getConnection` invokes the driver and receives the proxy.
- `try (c)` is valid try-with-resources on Java 17, closing the connection after the block.
- If discovery fails, `getDriver` throws `SQLException` and the app reports SQLState/message.

### 6.3. Service Descriptor

File:

```text
build/driver/META-INF/services/java.sql.Driver
```

Content:

```text
demo.jdbc.DemoDriver
```

Place it under the **classpath root `build/driver`**, not under `build/app` unless you want service metadata to belong to the app artifact. The application must not instantiate `DemoDriver` directly.

### 6.4. Running on Bash (Linux/macOS)

```bash
mkdir -p build/driver/META-INF/services build/app build/no-spi/demo/jdbc

javac --release 17 -encoding UTF-8 -d build/driver \
  driver-src/demo/jdbc/DemoDriver.java

javac --release 17 -encoding UTF-8 -d build/app \
  app-src/demo/JdbcDiscoveryDemo.java

printf 'demo.jdbc.DemoDriver\n' \
  > build/driver/META-INF/services/java.sql.Driver

# Case A: with service descriptor.
java -cp "build/driver:build/app" demo.JdbcDiscoveryDemo

# Case B: keep all classes, but do not copy descriptor.
cp build/driver/demo/jdbc/DemoDriver*.class build/no-spi/demo/jdbc/
java -cp "build/no-spi:build/app" demo.JdbcDiscoveryDemo
```

The classpath separator on Linux/macOS is `:`. These commands require no real database, no Maven/Gradle, and no external vendor driver.

### 6.5. Running on PowerShell (Windows)

```powershell
New-Item -ItemType Directory -Force build/driver,build/app,build/no-spi/demo/jdbc,build/driver/META-INF/services | Out-Null

javac --release 17 -encoding UTF-8 -d build/driver driver-src/demo/jdbc/DemoDriver.java
javac --release 17 -encoding UTF-8 -d build/app app-src/demo/JdbcDiscoveryDemo.java

$utf8 = New-Object System.Text.UTF8Encoding($false)
[IO.File]::WriteAllText("build/driver/META-INF/services/java.sql.Driver", "demo.jdbc.DemoDriver" + [Environment]::NewLine, $utf8)

java -cp 'build/driver;build/app' demo.JdbcDiscoveryDemo

Copy-Item build/driver/demo/jdbc/DemoDriver*.class -Destination build/no-spi/demo/jdbc/
java -cp 'build/no-spi;build/app' demo.JdbcDiscoveryDemo
```

Windows separates classpaths with `;`. `UTF8Encoding($false)` creates a service configuration file without a BOM. In Windows PowerShell 5.1, avoid writing a UTF-8 file with a BOM, which prepends a hidden character to the provider name.

### 6.6. Actual Verified Stdout on JDK 24

**Case A — with descriptor and driver class:**

```text
registered=1
selected=demo.jdbc.DemoDriver
connection=MockConnection(jdbc:demo:memory)
closed.inTry=false
closed.afterTry=true
```

**Case B — driver class present but without descriptor:**

```text
registered=0
sqlState=08001
message=No suitable driver
```

Two separate Java processes were run after compiling with `--release 17`; the lines above are the **actual stdout** of the JDK 24 test run. The `No suitable driver`/SQLState `08001` output was verified on that runtime; do not rely on the exact English message instead of error categories across all drivers/JDKs.

**Lesson from Case B:** if you only copy class files and lose `META-INF/services/java.sql.Driver`, `ServiceLoader` has no way to know the provider for automatic discovery. Because the application never loads the driver class name manually, the registry remains empty in the test. This proves why the descriptor matters.

**Limitations:** the Connection in Case A is just a proxy and does not process SQL. `createStatement`, transactions, metadata, and other unsupported methods throw `SQLFeatureNotSupportedException`. Do not use this driver in production applications.

## 7. Diagnosing "No suitable driver" by Root Cause

When you see the error:

```text
java.sql.SQLException: No suitable driver
```

classify it:

| Category | Symptoms | How to verify |
| --- | --- | --- |
| **Missing JAR** | App compiles, but runtime lacks vendor driver. | Print runtime classpath/module path, check dependency scopes and artifacts. |
| **Missing/wrong service descriptor** | Driver class is present but not automatically registered. | Open JAR, inspect `META-INF/services/java.sql.Driver` and its contents. |
| **Wrong URL** | Driver is registered, but no driver accepts the URL. | Compare against vendor URL docs, test `DriverManager.getDriver(url)`. |
| **Classloader visibility** | Plugin/app server invokes `DriverManager` from a different classloader. | Check TCCL of init thread, caller loader, and driver class identity. |
| **JPMS module** | Provider module fails to resolve or lacks `provides`. | Inspect module graph and module descriptor. |
| **Class initialization failure** | `ServiceLoader` finds provider, but it fails to initialize. | Check transitive dependencies, `ServiceConfigurationError`/initializer failure. |
| **Fat JAR packaging** | Merging multiple JARs overwrites service descriptors. | Configure a service descriptor merger, inspect the final output artifact. |
| **Late dynamic loading** | JAR loaded after `DriverManager` has already initialized. | Design explicit registration/lifecycle; do not expect automatic rescanning. |
| **Database/network/auth failure** | Driver was selected, but `connect` failed. | Read `SQLException`, SQLState, vendor code/cause; check server/TLS/credentials. |

**Distinction:** a `No suitable driver` error does not mean the database is down. If `getDriver(url)` returns a driver while `getConnection(url)` fails, the failure likely occurred after discovery. Do not turn every `SQLException` into "missing driver".

### Minimal Diagnostic Snippet

```java
// Snippet inside application, importing java.sql.DriverManager:
DriverManager.drivers().forEach(driver ->
        System.out.println("driver=" + driver.getClass().getName()));
```

Do not use logged driver lists to infer connection success: `DriverManager.drivers` only shows drivers **accessible to the caller**.

For `SQLException`, use `getSQLState()`, `getErrorCode()`, `getCause()`, `getNextException()` with an appropriate logging framework. Avoid printing passwords, tokens, or JDBC URLs containing credentials to logs.

## 8. TCCL, Classloader Isolation, and Plugin Systems

According to the current `DriverManager` implementation note, service-provider loading on initial setup uses the **thread context classloader**. In servers/plugin hosts, each webapp or plugin may have its own classloader; therefore a driver present in plugin A does not mean plugin B can use it.

```java
// Environment diagnostic snippet:
ClassLoader loader = Thread.currentThread().getContextClassLoader();
System.out.println("TCCL=" + loader);
```

Consequences:

- `DriverManager` may already have initialized from a thread that could not see the desired driver JAR.
- A driver may be registered, yet **another caller lacks the required classloader visibility**, so `getDriver/getConnection/getDrivers` cannot use or see it.
- Classes with the same name loaded by two different classloaders do not share the same class identity.
- Modifying TCCL in a thread pool can affect many other SPIs; change it only intentionally and restore it in `finally`.

Calling `ServiceLoader.reload()` on a `ServiceLoader` instance created by the application **is not a way to tell `DriverManager` to rediscover its registry**. `DriverManager` maintains its own state and has its own registration mechanism.

### Hot-Loading Requires a Dedicated Lifecycle

For systems that intentionally add drivers at runtime:

1. Manage when classloaders/module layers are created.
2. Register the driver instance within the accessible scope via `DriverManager.registerDriver` when appropriate.
3. Ensure callers use the right classloader/driver.
4. Manage connections, pools, thread resources, and cleanup when the plugin stops.
5. If a driver is deregistered, existing connections are **not guaranteed to close automatically** (implementation-dependent).
6. Avoid retaining plugin classloaders long-term via static registries/references.

Do not automatically deregister every driver in the JVM from a plugin that does not own them.

## 9. JPMS: Named Modules Providing java.sql.Driver

For classpath driver JARs, `META-INF/services` is standard registration. In **JPMS named module** applications, provider modules typically use `provides`:

```java
// module-info.java of a driver module, illustrative snippet:
module demo.jdbc.driver {
    requires java.sql;
    provides java.sql.Driver with demo.jdbc.DemoDriver;
}
```

- `requires java.sql` because the service interface lives in module `java.sql`.
- `provides ... with ...` declares the implementation to the module-aware `ServiceLoader`.
- The provider module must **be resolved** and have a valid implementation; merely placing a JAR file in a folder is not enough.
- The standard `java.sql` module declares `uses java.sql.Driver` per the Java SE 26 module descriptor; normal applications calling `DriverManager` do not need to call `ServiceLoader` themselves.
- If a **named module application** calls `ServiceLoader.load(Driver.class)` directly, it must declare `uses java.sql.Driver` in its own module to satisfy `ServiceLoader`.
- Do not confuse the `META-INF/services` file for the classpath with the `provides` directive for named modules.

The descriptor snippet above is **not a complete modular project**. The demo in section 6 was verified in classpath mode, with no claim of separately testing module mode.

In JDK 9+ (including 17+), service discovery on the module path also depends on module resolution/layers. Consult your build tool and vendor driver documentation to configure your system properly.

## 10. DriverManager, DataSource, and Connection Pooling

`DriverManager.getConnection` is a low-level connection factory convenient for examples and simple programs. It **does not provide pooling**.

Current Java documentation for `DriverManager` clearly states that **`javax.sql.DataSource` is the preferred way** to obtain database connections in applications.

```java
import java.sql.Connection;
import java.sql.SQLException;
import javax.sql.DataSource;

// Snippet inside a service, dataSource already configured/injected:
try (Connection c = dataSource.getConnection()) {
    // Business JDBC operations.
}
```

Achievable benefits:

- Decouples JDBC URLs, driver credentials, and TLS settings from business code.
- Better dependency injection and testability.
- Pooling, metrics, resource limits/timeouts if **supported by the `DataSource` implementation**.
- Swapping data sources without embedding driver class names in business code.
- Managing pool lifecycle on application shutdown.

**`DataSource` does not automatically guarantee pooling**: an appropriate implementation/pool and proper configuration are needed. Whether using `DataSource` or `DriverManager`, the database driver/implementation must still be present at runtime.

## 11. Security Concerns When Auto-Loading Third-Party Drivers

The Driver SPI can **execute code inside the JVM at discovery/initialization time**. Thus, the service provider mechanism is a **trusted** extension mechanism, not a sandbox for untrusted code.

- Only use JDBC driver dependencies from organization-approved sources with version management and vulnerability scanning.
- Do not load and run untrusted JDBC JARs simply because their descriptor file is syntactically valid.
- Supply JDBC URLs/credentials according to vendor guidance and security policy; do not store passwords in source code or CLI commands.
- Verify TLS/certificates/hostname verification according to the vendor driver; SPI auto-discovery **does not set up secure TLS by itself**.
- Do not print entire `Properties` containing usernames/passwords or tokens into logs.
- Avoid putting passwords in the URL when a dedicated secrets channel exists; URLs are easily captured by logs/telemetry.
- Use `PreparedStatement` with real SQL to prevent SQL injection; automatic driver discovery does not replace parameter binding.
- Close `Connection`, `Statement`, and `ResultSet` via lifecycle/try-with-resources.
- Do not treat the mock driver in this lesson as proof that database, network, or transactions have been tested.

## 12. Registration and Deregistration Lifecycle

`DriverManager` maintains a static registry in the JVM. API:

```java
// Illustrative API snippet, not a standalone program:
DriverManager.registerDriver(driver);
DriverManager.registerDriver(driver, action);
DriverManager.deregisterDriver(driver);
```

`DriverAction` is an optional callback notifying a driver when it is deregistered. This capability remains supported, though not required for standard CRUD applications.

In app servers/plugins, a classloader leak can occur if a registry retains a driver from a classloader that is no longer alive. Proper deregistration management on unload is necessary, but **do not call `deregisterDriver` after every connection**. Open connections are not automatically closed by contract simply because a driver is deregistered; connection behavior depends on the driver.

Applications using a DataSource/pool must still close the pool/threads/timers according to their lifecycle. Do not expect `DriverManager` deregistration to replace full resource cleanup.

## 13. Common Mistakes

| Mistake | Why it is wrong | How to fix |
| --- | --- | --- |
| "The JDK has `java.sql` so it comes with PostgreSQL/MySQL drivers." | The API is separate from driver implementations. | Add the right JDBC driver dependency at runtime. |
| "Having the class file guarantees auto-discovery." | `ServiceLoader` must locate the provider via descriptor/module metadata. | Keep `META-INF/services/java.sql.Driver` or `provides`. |
| "You must call `Class.forName` for every connection." | JDBC 4.0+ supports SPI auto-discovery. | Fix packaging/loader/URL instead of forcing a legacy workaround. |
| "Having the descriptor means the DB connects successfully." | Discovery does not verify server/credentials/TLS. | Handle `getConnection` and `SQLException` separately. |
| "`No suitable driver` only happens from missing JARs." | It can also be due to URL or classloader. | Check registry, URL, module path, and TCCL. |
| "`Driver.connect` should throw on another driver's URL." | The contract requires returning `null` if the URL does not belong to the driver. | Check `acceptsURL` before connecting. |
| "URL recognized but DB down should return `null`." | Failures on an accepted URL must throw `SQLException`. | Propagate the actual connection failure cause. |
| "`DriverManager.drivers()` lists every driver in the JVM." | It only includes drivers accessible to the caller. | Check classloader/caller visibility. |
| "Copying classes into a fat JAR is enough." | Service descriptors can be lost during shading. | Merge descriptors and inspect the final artifact. |
| "Changing classpath after init triggers a rescan." | SPI initialization is lazy and does not promise automatic rescanning. | Manage dynamic registration/lifecycle explicitly. |
| "Module path works just like classpath." | Named modules use `provides` and module resolution. | Configure JPMS properly. |
| "`DriverManager` includes a connection pool." | `DriverManager` only selects and opens connections. | Use a `DataSource`/pool implementation when needed. |
| "Deregistering a driver closes all connections." | Active-connection behavior is implementation-dependent. | Close connections/pools according to lifecycle. |
| "Running `ServiceLoader.load` alone checks `DriverManager`." | `ServiceLoader` discovery and `DriverManager`'s registry are not identical. | Test `getDriver`/`drivers()` from the actual caller. |
| "Logging raw URLs and connection `Properties` is safe." | They may contain credentials. | Redact logs and manage secrets. |

## 14. QA Checklist for Real JDBC Applications

- [ ] Does the driver JAR match the JDK and database version?
- [ ] Is the dependency scoped for **runtime**, not just compile/test?
- [ ] Does the provider class implement `java.sql.Driver` and instantiate cleanly?
- [ ] Is the classpath descriptor exact: `META-INF/services/java.sql.Driver`? If module path, is `provides` correct?
- [ ] Does the final JAR/fat JAR preserve metadata and class names after relocation?
- [ ] Does `DriverManager.getDriver(url)` locate the driver for the exact vendor JDBC URL?
- [ ] Can the TCCL and caller classloader see the provider?
- [ ] Is the database actually reachable, with vendor-appropriate TLS/credentials?
- [ ] Does `getConnection` report useful SQLState/cause on failure without leaking secrets?
- [ ] Are connections closed via try-with-resources or pool lifecycle?
- [ ] Has production considered `DataSource`/pooling and resource limits?
- [ ] Do hot-load/unload scenarios handle registration/deregistration and classloader cleanup?
- [ ] Do tests cover both cases: **with metadata** and **class only without metadata**?
- [ ] Are "driver discovered" checks kept separate from real database integration tests?

## 15. Hands-On Exercises

**A — Remove the descriptor.** Keep all `DemoDriver*.class` files on the classpath but remove `META-INF/services/java.sql.Driver`. Re-run the app and explain `registered=0`; why is this a more accurate test than deleting the entire driver JAR?

**B — Mismatched URL.** Change the URL `jdbc:demo:memory` to `jdbc:other:memory`. Predict the error in `getDriver` and explain why `DemoDriver`'s `connect` must return `null` for that URL.

**C — `Class.forName` and the legacy mechanism.** In **a separate test** without the descriptor, load `demo.jdbc.DemoDriver` using `Class.forName` before calling `DriverManager.drivers()`. What did the static initializer do? Why should this not be added by default to every JDBC 4.0+ app?

**D — Packaging a JAR.** Use `jar` to build an artifact from `build/driver`, inspect `jar tf`, and put the JAR on the classpath. Modify the metadata and check the output.

**E — `ServiceLoader` vs. registry.** Run `ServiceLoader.load(Driver.class)` in an appropriate test program and compare with `DriverManager.drivers()`. Distinguish provider discovery from registered instances.

**F — Named module.** Create a module descriptor `provides java.sql.Driver with demo.jdbc.DemoDriver`, run it with a properly resolved module path, and compare with the classpath variant.

**G — `DataSource`.** With a real driver, replace service code using `DriverManager.getConnection` with `DataSource.getConnection`, inject the `DataSource`, and test a pooled implementation. Do not use a mock `Connection` to benchmark DB performance.

## 16. Self-Check Questions

**Question 1.** Does JDBC 4.0 still require apps to call `Class.forName` for every driver?

**Answer:** No. A properly SPI-packaged driver JAR is automatically discovered by `DriverManager` upon initialization; the application can call `getConnection` directly.

**Question 2.** What is the service descriptor name on the classpath?

**Answer:** `META-INF/services/java.sql.Driver`. Its content specifies the fully qualified implementation class name.

**Question 3.** If a driver class exists in a JAR without the descriptor, is it automatically discovered?

**Answer:** Not guaranteed. Without another explicit loading/registration mechanism in the app, `ServiceLoader` will not find that provider via the service file; the demo yields `registered=0`.

**Question 4.** Must `DriverManager` rediscover SPI on every `getConnection` call?

**Answer:** No. `DriverManager` initializes lazily and keeps its own registry. Hot-loading plugins must manage discovery/registration.

**Question 5.** Does `getDriver(url)` call the database?

**Answer:** No, it identifies a driver that understands the URL. `getConnection` is what attempts to create a `Connection`.

**Question 6.** Should a driver return `null` when it recognizes the URL but the server is unreachable?

**Answer:** No. When the URL belongs to the driver and connecting fails, throw `SQLException`; `null` is reserved for URLs not belonging to that driver.

**Question 7.** Why might two callers in the same JVM see different lists of drivers?

**Answer:** `DriverManager` enforces classloader visibility and caller access checks. The TCCL at initialization time also affects discovery.

**Question 8.** Does using `DataSource` always provide a connection pool automatically?

**Answer:** No. `DataSource` is a connection-creation abstraction; pooling requires a suitable implementation and configuration.

**Question 9.** When a driver is deregistered, are open `Connection`s guaranteed to close?

**Answer:** No. Effects on active connections are implementation-specific; manage connection/pool lifecycles separately.

## 17. Official References Still Applicable

- [DriverManager — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/DriverManager.html): auto-discovery, lazy init, TCCL, `jdbc.drivers`, registry, connection APIs.
- [Driver — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/Driver.html): `connect`/`acceptsURL` contract, registration advice.
- [java.sql package summary — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/package-summary.html): JDBC 4.0 auto driver discovery.
- [java.sql module — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/module-summary.html): JDBC module and `uses java.sql.Driver`.
- [ServiceLoader — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ServiceLoader.html): service descriptors, provider discovery, JPMS `provides`.
- [Connection — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/Connection.html): connection lifecycle, `AutoCloseable`.
- [SQLException — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLException.html): SQLState, vendor error code, and cause.
- [DataSource — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/javax/sql/DataSource.html): preferring `DataSource` for managing connection sources.

**Remember:** Automatic driver discovery = **service metadata or module `provides` + loadable implementation + registration with `DriverManager` + driver visible to caller**. `DriverManager` then selects the driver understanding the JDBC URL; opening the connection can still fail due to the database, credentials, or network. `Class.forName` is not mandatory for properly packaged JDBC 4.0+ drivers; in modern applications, manage dependencies, security, classloaders, and consider `DataSource`/pooling.
