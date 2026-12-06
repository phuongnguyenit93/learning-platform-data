# Checking Driver Version and Server Compatibility in JDBC

In the **Drivers and Configuration** chapter, an essential step before putting an application into operation is verifying **which JDBC driver is actually in use** and **whether that driver is compatible with the database server (DBMS)**. A project may declare the right dependency yet load a different JAR version at runtime; or a driver may connect successfully yet lack a feature the application needs.

**JDBC (Java Database Connectivity)** is Java's API for accessing relational databases. JDBC provides a way to retrieve driver and server information via `java.sql.DatabaseMetaData`, as well as test certain practical connection capabilities. This lesson teaches a verification process, how to interpret results, and how to evaluate compatibility without guessing from JAR filenames.

## 1. Types of Versions to Distinguish

When someone says “JDBC version”, clarify which one they mean:

| Component | Example Information | How to Inspect | Role |
|---|---|---|---|
| **Driver version** | Vendor name, driver JAR version number | `DatabaseMetaData.getDriverName()`, `getDriverVersion()` | Identifies the library currently handling the connection |
| **JDBC API version reported by driver** | JDBC 4.x | `getJDBCMajorVersion()`, `getJDBCMinorVersion()` | Indicates the JDBC API spec level the driver reports supporting |
| **DBMS server version** | PostgreSQL, MySQL, SQL Server, Oracle... and server version | `getDatabaseProductName()`, `getDatabaseProductVersion()` | Identifies the DBMS the connection is talking to |
| **Java runtime version** | JDK/JRE 11, 17, 21... | `java.version` or `Runtime.version()` | Determines whether the driver can load/run on the JVM |
| **Deployed library version** | Driver on classpath/runtimeClasspath | Dependency tree, actual JAR | Detects drift between declaration and executed code |

These version layers **are not synonymous**. For instance, a driver supporting JDBC 4.x is not automatically compatible with every DBMS server version, and a newer driver release is not guaranteed to run on an overly old Java runtime.

Relationships to verify:

```text
Java Application
    |
    +-- Java runtime/JDK -------------- can execute the driver's bytecode?
    |
    +-- JDBC API ---------------------- does driver expose needed API/features?
    |
    +-- Actual JDBC driver ------------ right type, right version?
    |
    +-- Connection protocol, TLS, auth -- compatible with server config?
    |
    +-- DBMS server ------------------- compatible version/SQL/features?
```

Proper compatibility assessment requires checking **both official vendor support documentation and actual application behavior in the target environment**.

## 2. Checking Dependencies and Java Runtime Before Connecting

### 2.1. Identify the Declared Driver Type

In modern projects, drivers are normally added via Maven or Gradle. The following examples illustrate artifact coordinates only; `<version>` must be chosen from vendor documentation:

```xml
<!-- PostgreSQL JDBC driver: Maven dependency example -->
<dependency>
    <groupId>org.postgresql</groupId>
    <artifactId>postgresql</artifactId>
    <version>PHIEN_BAN_DA_KIEM_TRA</version>
</dependency>
```

```groovy
// Gradle Groovy DSL: runtime JDBC driver configuration example.
dependencies {
    runtimeOnly 'org.postgresql:postgresql:PHIEN_BAN_DA_KIEM_TRA'
}
```

Some common driver families:

| DBMS | Common Artifact / Driver | Typical JDBC URL Prefix |
|---|---|---|
| PostgreSQL | `org.postgresql:postgresql` | `jdbc:postgresql:` |
| MySQL | `com.mysql:mysql-connector-j` | `jdbc:mysql:` |
| Microsoft SQL Server | `com.microsoft.sqlserver:mssql-jdbc` | `jdbc:sqlserver:` |
| Oracle Database | Oracle JDBC drivers in the `ojdbc` family | `jdbc:oracle:` |

Artifact names and packaging can evolve over time. For Oracle, SQL Server, and vendors shipping multiple JAR variants, select the artifact/package matching your Java runtime. The URL must also match the active driver accurately; **JDBC does not mandate a single URL syntax across all DBMSs**.

In real projects, inspect the **final resolved runtime dependency** rather than only reading `pom.xml` or `build.gradle`:

```bash
# Maven: view dependency tree and resolved versions.
mvn dependency:tree

# Gradle: view application runtime classpath.
./gradlew dependencies --configuration runtimeClasspath
```

These are reference commands for appropriate project setups; Gradle configuration names may vary if the project does not use standard Java plugins. If multiple versions of the same driver type appear, determine which version the class loader selects.

### 2.2. Check the Actual Java Runtime

```bash
java -version
```

Inside the application:

```java
System.out.println("Java runtime: " + System.getProperty("java.version"));
System.out.println("Java vendor : " + System.getProperty("java.vendor"));
```

Note that the JDK version used for **compiling** may differ from the JVM version **running** the application inside a container/server. Always check on the real runtime environment.

Errors such as `UnsupportedClassVersionError` typically indicate library bytecode was compiled for a newer Java version than the current JVM. Do not downgrade dependency versions arbitrarily: verify the list of Java runtimes still supported by the driver vendor alongside your project's security requirements.

## 3. Retrieving Driver and DBMS Versions via `DatabaseMetaData`

Once connected, a `Connection` object provides `DatabaseMetaData`:

```java
try (Connection connection = dataSource.getConnection()) {
    DatabaseMetaData meta = connection.getMetaData();

    System.out.println("Driver: " + meta.getDriverName());
    System.out.println("Driver version: " + meta.getDriverVersion());

    System.out.println("JDBC API: "
            + meta.getJDBCMajorVersion() + "."
            + meta.getJDBCMinorVersion());

    System.out.println("Database: " + meta.getDatabaseProductName());
    System.out.println("Server version: " + meta.getDatabaseProductVersion());
}
```

In this snippet, `dataSource` is a preconfigured `javax.sql.DataSource`. A connection must succeed before server metadata can be read; if handshake or authentication fails, the code cannot retrieve the server version.

### 3.1. Important Methods

| `DatabaseMetaData` Method | Returned Information |
|---|---|
| `getDriverName()` | JDBC driver name supplied by the driver |
| `getDriverVersion()` | Full version string of the driver |
| `getDriverMajorVersion()` / `getDriverMinorVersion()` | Major/minor components of the driver version |
| `getJDBCMajorVersion()` / `getJDBCMinorVersion()` | Major/minor components of the JDBC specification version the driver reports supporting |
| `getDatabaseProductName()` | DBMS product name |
| `getDatabaseProductVersion()` | DBMS version string reported by the driver |
| `getDatabaseMajorVersion()` / `getDatabaseMinorVersion()` | Major/minor components of the DBMS version |

Three pieces of information most often confused:

1. `getDriverVersion()` reflects the **driver build**, not the server version.
2. `getDatabaseProductVersion()` reflects the **DBMS identified by the connection**, not the JAR build.
3. `getJDBCMajorVersion()` and `getJDBCMinorVersion()` reflect the **JDBC API specification level**, not the driver or DBMS version.

DBMS info can be affected by gateways/proxies or how the driver interprets protocol metadata. When using connection proxies, wire-compatible DB products, or managed database services, cross-check metadata against the version published by the platform.

### 3.2. Standalone Diagnostic Program

The following example reads configuration from environment variables, opens a connection via `DriverManager`, prints all version layers, and checks selected JDBC capabilities. It executes **no** data-modifying SQL.

```java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.DriverManager;
import java.sql.ResultSet;
import java.sql.SQLException;

public final class JdbcCompatibilityCheck {

    private static String requireEnv(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                    "Missing required environment variable: " + key);
        }
        return value;
    }

    public static void main(String[] args) throws SQLException {
        String url = requireEnv("JDBC_URL");
        String user = requireEnv("JDBC_USER");
        // Password may be empty in demo environments configured that way.
        String password = System.getenv("JDBC_PASSWORD");
        if (password == null) {
            throw new IllegalArgumentException("Missing JDBC_PASSWORD");
        }

        System.out.println("Java runtime: "
                + System.getProperty("java.version"));

        try (Connection connection =
                     DriverManager.getConnection(url, user, password)) {

            DatabaseMetaData meta = connection.getMetaData();

            System.out.printf("Driver        : %s%n", meta.getDriverName());
            System.out.printf("Driver version: %s%n", meta.getDriverVersion());
            System.out.printf("Driver major/minor: %d.%d%n",
                    meta.getDriverMajorVersion(),
                    meta.getDriverMinorVersion());

            System.out.printf("JDBC API      : %d.%d%n",
                    meta.getJDBCMajorVersion(),
                    meta.getJDBCMinorVersion());

            System.out.printf("DBMS          : %s%n",
                    meta.getDatabaseProductName());
            System.out.printf("Server version: %s%n",
                    meta.getDatabaseProductVersion());
            System.out.printf("Server major/minor: %d.%d%n",
                    meta.getDatabaseMajorVersion(),
                    meta.getDatabaseMinorVersion());

            System.out.printf("Transactions  : %s%n",
                    meta.supportsTransactions());
            System.out.printf("Savepoints    : %s%n",
                    meta.supportsSavepoints());
            System.out.printf("Batch updates : %s%n",
                    meta.supportsBatchUpdates());
            System.out.printf("Generated keys: %s%n",
                    meta.supportsGetGeneratedKeys());
            System.out.printf("Scroll-insensitive ResultSet: %s%n",
                    meta.supportsResultSetType(
                            ResultSet.TYPE_SCROLL_INSENSITIVE));
            System.out.printf("READ_COMMITTED isolation: %s%n",
                    meta.supportsTransactionIsolationLevel(
                            Connection.TRANSACTION_READ_COMMITTED));

        } catch (SQLException error) {
            // SQLState and vendor error code are helpful when finding the cause.
            System.err.println("Could not verify JDBC/DBMS.");
            System.err.println("SQLState: " + error.getSQLState());
            System.err.println("Vendor code: " + error.getErrorCode());
            throw error;
        }
    }
}
```

This code uses `String.isBlank()` (Java 11+) and classes from `java.sql`. Running it requires the matching JDBC driver on the classpath/runtimeClasspath, a reachable database, and `JDBC_URL`, `JDBC_USER`, and `JDBC_PASSWORD` set. Never log passwords or URLs containing secrets.

Example **output format** (the values below are illustrative only and do not represent a specific driver or DBMS release):

```text
Java runtime: <java-version>
Driver        : <driver-name>
Driver version: <driver-version>
Driver major/minor: <driver-major>.<driver-minor>
JDBC API      : <jdbc-major>.<jdbc-minor>
DBMS          : <database-product>
Server version: <database-version>
Server major/minor: <database-major>.<database-minor>
Transactions  : true
Savepoints    : true
Batch updates : true
Generated keys: true
Scroll-insensitive ResultSet: false
READ_COMMITTED isolation: true
```

Do not interpret the example's `true`/`false` values as guarantees for any specific driver; run the program with the exact driver, server, and configuration intended for deployment.

## 4. Testing Actual Capabilities, Not Just Comparing Version Numbers

A successful connection only confirms the driver and server completed connection setup under the current settings. It **does not prove** every query, data type, stored procedure, or JDBC feature works properly.

`DatabaseMetaData` provides several feature checks:

| Feature Needed by Application | Initial Check |
|---|---|
| Transactions | `supportsTransactions()` |
| Savepoints inside transactions | `supportsSavepoints()` |
| Batch updates | `supportsBatchUpdates()` |
| Keys generated by INSERT | `supportsGetGeneratedKeys()` |
| Scrollable ResultSet | `supportsResultSetType(...)` |
| Updatable ResultSet | `supportsResultSetConcurrency(type, concurrency)` |
| Stored procedures | `supportsStoredProcedures()` |
| Specific isolation level | `supportsTransactionIsolationLevel(level)` |

For example, an application relying on savepoints can guard that code path:

```java
DatabaseMetaData meta = connection.getMetaData();
if (!meta.supportsTransactions() || !meta.supportsSavepoints()) {
    throw new SQLException(
            "Current connection does not meet transaction/savepoint requirements");
}

// Create savepoints only when managing transactions manually.
connection.setAutoCommit(false);
// Savepoint sp = connection.setSavepoint("before_optional_step");
```

The `supports...` methods reflect capabilities **reported by the driver**. For critical features, add integration tests against the target server to verify:

- The driver returns data accurately for real SQL types (such as `DECIMAL`, `TIMESTAMP`, JSON/UUID where supported by the DBMS).
- Application SQL executes under the target server version, schema, and active privileges.
- Transactions, commit/rollback, isolation, locking, and generated keys behave properly.
- Batching, stored procedures, ResultSet type/concurrency, and extensions work when actually used by the app.
- TLS, authentication, timeouts, and connection pooling operate reliably under the deployment configuration.

Not every driver or DBMS supports the entire JDBC API. If a feature is unsupported, the driver may return `false` in metadata or throw `SQLFeatureNotSupportedException` (a subtype of `SQLException`), depending on the operation and API contract.

## 5. Cross-Checking the Official Compatibility Matrix

To reach a well-founded “compatible” conclusion, follow these steps in clear order.

### Step 1: Record the Active Version Stack

At minimum, record:

```text
Running Java runtime    : _______________________
Actual JDBC driver      : _______________________
Driver version          : _______________________
Driver-reported JDBC API: _______________________
Actual DBMS/server      : _______________________
DBMS version            : _______________________
Special TLS/auth/proxy  : _______________________
Features required       : _______________________
```

If the application uses a connection pool, framework, or app server, record both the datasource configuration and the actual JAR source. Some environments load drivers from shared libraries instead of the application classpath.

### Step 2: Check Exact Vendor Documentation

Read the **support matrix**, installation docs, and release notes for the **exact driver version**. Verify:

1. Minimum/maximum Java versions supported by the driver; some vendors ship multiple JAR variants per Java release.
2. Official supported DBMS server version range, including newly upgraded servers or older ones nearing end-of-support.
3. Specialized features needed: data types, auth methods, TLS, Kerberos, stored procedures, bulk operations, high availability.
4. Known bugs, security patches, and default configuration changes between driver releases.

Start with official documentation from PostgreSQL JDBC, MySQL Connector/J, Microsoft JDBC Driver for SQL Server, or Oracle JDBC, matching your application's DBMS. **Compatibility matrices cannot be deduced from the JDBC API version alone**, as each vendor maintains its own support window that changes over time.

### Step 3: Verify Directly on the Target Server

Inspect metadata via `DatabaseMetaData` as shown above, then run integration tests covering the SQL and APIs your application uses.

If you need to check server version with a DBMS-specific SQL query (such as server version functions), use syntax confirmed by the vendor. **There is no standard `SELECT VERSION()` query valid across all DBMSs**; `DatabaseMetaData.getDatabaseProductVersion()` is a more portable JDBC starting point.

### Step 4: Record Results and Embed in the Upgrade Process

Store the “expected versions” together with test evidence, rather than merely noting that current connections succeed. Whenever swapping drivers, upgrading Java, changing servers, or altering TLS/auth, rerun the verification checks.

| Component | Verified? | Evidence |
|---|---|---|
| Driver loaded at runtime | □ | `getDriverName()` / `getDriverVersion()` |
| Driver supports active Java | □ | Support matrix and `java -version` |
| Server within supported range | □ | DBMS version and driver docs |
| Required JDBC features | □ | Metadata and integration tests |
| Protocol/TLS/authentication | □ | Test connection in target environment |
| Application SQL/transactions | □ | Integration tests |

## 6. Avoiding Pitfalls When Inspecting the Loaded Driver

### 6.1. Multiple Drivers May Be Present

JDBC 4.0 and later support automatic driver registration via service providers when the driver library is properly packaged and visible to the class loader. Thus, with modern drivers, manual `Class.forName("...Driver")` is usually **unnecessary**.

You can ask `DriverManager` which driver matches a URL:

```java
import java.sql.Driver;
import java.sql.DriverManager;
import java.sql.SQLException;

String url = System.getenv("JDBC_URL");
Driver candidate = DriverManager.getDriver(url);

System.out.println("Driver class: " + candidate.getClass().getName());
System.out.println("Reported major/minor: "
        + candidate.getMajorVersion() + "."
        + candidate.getMinorVersion());
```

`getDriver(url)` returns the first registered driver visible to `DriverManager` under active class-loading rules that accepts the URL. This is a **candidate** check, not definitive proof for live sessions if the application actually obtains connections via a separate `DataSource`. To inspect an open connection, prefer `connection.getMetaData()`.

### 6.2. Distinguishing Declared Version from Executed Version

Common causes of discrepancies:

- A transitive dependency pulls in a different driver version.
- The application server supplies its own JDBC JAR; libraries are loaded in an unexpected order.
- An older JAR remains inside a container image, plugin folder, or `lib/`.
- Build caches or deployed artifacts are stale.
- An application defines multiple `DataSource` instances, each pointing to a different server/driver type.

When multiple datasources exist, **check each connection individually** rather than taking one connection as representative of the whole system.

If you need to locate the JAR defining the driver class at runtime, inspect its Java code source:

```java
Class<?> driverClass = DriverManager.getDriver(url).getClass();
var source = driverClass.getProtectionDomain().getCodeSource();
System.out.println(source == null ? "<unknown>" : source.getLocation());
```

This output is for internal diagnostics. It may not display completely in modular runtime images, app servers, or specialized class loaders; do not expose sensitive deployment paths in public logs.

## 7. Common Errors and Verification Steps

| Symptom | Possible Cause | Verification Step |
|---|---|---|
| `No suitable driver found for jdbc:...` | Missing JAR at runtime, wrong URL, driver unregistered/invisible to classloader | Check URL, resolved runtime dependencies, driver loading |
| `ClassNotFoundException` on `Class.forName(...)` | Requested driver class absent or outdated class name | Verify artifact and current driver docs |
| `UnsupportedClassVersionError` | Driver compiled for newer Java than active JVM | Compare `java -version` with JAR's Java requirement |
| `NoSuchMethodError` / `AbstractMethodError` | Library version conflict or runtime API mismatch | Compare compile/runtime classpaths; check for duplicate JARs |
| Cannot connect after server upgrade | Protocol, TLS, auth, endpoint, or driver support-range change | Check server logs, release notes, network config, TLS |
| Connects, but SQL fails | SQL dialect, data types, permissions, or feature differences across server versions | Run a small query, check SQLState and DBMS features |
| `SQLFeatureNotSupportedException` | API feature missing in current driver/DBMS | Check `supports...` and feature docs |
| Connects, but wrong timezone/encoding | Session config, data types, or conversion rules | Run data round-trip tests on target DBMS |

When a `SQLException` occurs, capture **SQLState**, vendor error code, and the chained exception list:

```java
try {
    // JDBC operation to diagnose.
} catch (SQLException error) {
    for (SQLException current = error;
         current != null;
         current = current.getNextException()) {
        System.err.printf(
                "SQLState=%s, vendorCode=%d, message=%s%n",
                current.getSQLState(),
                current.getErrorCode(),
                current.getMessage());
    }
    throw error;
}
```

SQLState class `08` typically relates to connection issues, `28` to authentication/authorization, and `0A` to unsupported features per SQLState convention. Still, DBMSs maintain vendor-specific error codes: consult the vendor documentation rather than guessing solely from the message prefix.

Never log passwords, tokens, or full JDBC URLs if they contain secrets. Enabling JDBC tracing or driver debug logs should also be controlled carefully, since logs can include SQL, parameters, or internal metadata.

## 8. Upgrading Drivers or Servers in a Controlled Way

Suppose an application runs reliably and the team plans to upgrade PostgreSQL server, MySQL server, or a DBMS driver. A sound process:

1. **Establish a baseline:** record Java runtime, driver version, JDBC API, server version, and active features.
2. **Check support:** verify the driver ↔ Java ↔ DBMS matrix and read release notes, especially sections on TLS, auth, and SQL/type mapping.
3. **Update dependencies:** select a vendor-supported driver version and eliminate duplicate/unwanted JARs from the classpath.
4. **Run staging diagnostics:** verify `getDriverVersion()` and `getDatabaseProductVersion()` report the intended new versions.
5. **Run integration tests:** focus on real SQL, transactions, batching, generated keys, timestamps, concurrency errors, and connection pool recovery.
6. **Deploy with monitoring:** watch connection failures, timeouts, retry counts, and SQLState; keep a rollback plan for configuration/releases if needed.

Example internal tracking matrix (populate from vendor docs and actual environments):

| Environment | Java Runtime | JDBC Driver | DBMS/Server | Connection | SQL & Transactions |
|---|---|---|---|---|---|
| Local | [version] | [version] | [version] | [PASS/FAIL] | [PASS/FAIL] |
| Test/Staging | [version] | [version] | [version] | [PASS/FAIL] | [PASS/FAIL] |
| Production | [version] | [version] | [version] | [verified] | [verified] |

A **successful local connection does not substitute for staging/production checks**, as DBMS versions, TLS policies, proxies, and authentication setups often differ.

## 9. Self-Check Questions

**Question 1.** How do `getDriverVersion()` and `getDatabaseProductVersion()` differ?

**Answer:** The first reports the JDBC driver library version; the second reports the DBMS version identified by the connection.

**Question 2.** If a driver reports JDBC API 4.x, is that enough to confirm it supports every PostgreSQL/MySQL/Oracle/SQL Server release?

**Answer:** No. The JDBC API and the DBMS protocol/server version are two separate compatibility dimensions. Consult the official support matrix and run real tests.

**Question 3.** When an application uses savepoints, what should be checked first?

**Answer:** `DatabaseMetaData.supportsSavepoints()` along with `supportsTransactions()`, followed by testing savepoint operations inside a real transaction on the target DBMS.

**Question 4.** Why does replacing the JDBC JAR on a developer machine not guarantee an application server uses the new version?

**Answer:** Classpath/runtimeClasspath, transitive dependencies, server libraries, or container images may still load another version. Check connection metadata in the actual running environment.

**Question 5.** If the Java runtime is too old to load a driver, which error typically appears?

**Answer:** `UnsupportedClassVersionError`; compare the actual JVM version against the JAR's Java requirement.

**Question 6.** A connection succeeds, yet the app throws `SQLFeatureNotSupportedException` when using a particular feature. Can you conclude the driver and server are fully compatible?

**Answer:** No. Review documentation and metadata for that feature, then select an alternative approach or a tested compatible version.

## 10. Key Takeaways When Working with JDBC

To verify compatibility in JDBC, start with **runtime evidence**: `Connection.getMetaData()` identifies the driver, JDBC spec level, and connected server; `supports...` provides an initial capability check. Next, verify **official support documentation for the exact driver version** and run **integration tests against the target DBMS**. Recording Java runtime, active driver, DBMS/server, and essential features helps teams catch configuration drift early and upgrade safely.
