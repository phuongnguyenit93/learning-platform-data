# JDBC URL Structure and Connection Properties

## 1. Where Does the JDBC URL Fit in Connection Architecture?

**JDBC (Java Database Connectivity)** is Java's standard API for accessing relational databases. When an application needs to execute SQL, it must obtain a `java.sql.Connection`. The JDBC driver implemented by the database vendor or a third party is the component that understands the actual wire protocol.

In a Java application, the **JDBC URL** string usually answers these questions: which driver/protocol to use, where to locate the server or database file, which database or service to access, and what connection options apply. Alongside the URL, a driver can accept **connection properties** such as username, password, timeouts, and security options.

Example of a PostgreSQL URL:

~~~text
jdbc:postgresql://db.example.internal:5432/sales?sslmode=verify-full
~~~

The URL above is illustrative only. The application requires the PostgreSQL JDBC driver, a reachable server, an existing `sales` database, and properly configured TLS/certificates.

**Lesson objective:** read URL structures, recognize similarities and differences across drivers, pass properties appropriately, distinguish timeout types, keep credentials secret, and diagnose basic connection errors.

## 2. General JDBC URL Syntax

JDBC defines a general URL form:

~~~text
jdbc:<subprotocol>:<subname>
~~~

Where:

- **`jdbc:`** is the prefix identifying a JDBC URL.
- **`subprotocol`** identifies the driver type or JDBC protocol, such as `postgresql`, `mysql`, `sqlserver`, `oracle`, `sqlite`, `h2`.
- **`subname`** contains the connection details defined by that specific driver. It may include a network address, port, database name, file path, service name, or parameters.

**Important:** only the skeleton above is universal. JDBC **does not define a single host/port/database/query string template shared by all drivers**. Characters such as `//`, `/`, `?`, `&`, semicolons, `@`, and character encoding rules depend on the driver. Therefore, do not take a PostgreSQL URL and simply swap `postgresql` for `oracle` or `sqlserver`.

Consider the PostgreSQL example:

~~~text
jdbc:postgresql://db.example.internal:5432/sales?sslmode=verify-full
│    │          │                    │    │     │
│    │          │                    │    │     └─ Option understood by pgJDBC
│    │          │                    │    └─────── Database name: sales
│    │          │                    └──────────── TCP port: 5432
│    │          └───────────────────────────────── Server host: db.example.internal
│    └──────────────────────────────────────────── Subprotocol: postgresql
└───────────────────────────────────────────────── JDBC prefix
~~~

In this URL, `?sslmode=verify-full` uses the URL parameter syntax supported by **pgJDBC**, not a mandatory or universal security syntax across all drivers.

### Commonly Confused Components

| Component | Common Meaning | Limits to Remember |
|---|---|---|
| Host | DNS name or address of database server | Drivers may support multiple hosts, instances, or local files |
| Port | Port the database service listens on | Default port depends on DBMS; can be changed in server configuration |
| Database/catalog | Logical database to connect to | Some drivers use database name, service name, or another identifier |
| Schema | Namespace for tables inside a database | Not necessarily the path segment of a JDBC URL |
| Username/password | Login identity | Can be passed via properties, other auth mechanisms, or connection pool config |
| Options | TLS, timeout, charset, driver behavior... | Names, types, and units are defined by the driver |

For example, in PostgreSQL, `/sales` identifies the **database**, not a table or a schema named `sales`. Default schema and `search_path` are separate concepts.

## 3. How Do JDBC URLs Differ Across Drivers?

The table below uses placeholder values `db.example.internal`, database/service `sales`, and common ports. These values **are not configurations for every system**.

| DBMS / Driver | Illustrative JDBC URL | Syntax Characteristics |
|---|---|---|
| PostgreSQL (pgJDBC) | `jdbc:postgresql://db.example.internal:5432/sales` | `//host:port/database` |
| MySQL Connector/J | `jdbc:mysql://db.example.internal:3306/sales` | `//host:port/database` |
| Microsoft SQL Server | `jdbc:sqlserver://db.example.internal:1433;databaseName=sales` | Connection properties usually separated by `;` |
| Oracle JDBC Thin (service name) | `jdbc:oracle:thin:@//db.example.internal:1521/SALESPDB` | Prefix `oracle:thin:@//` followed by service name |
| SQLite JDBC (third-party driver) | `jdbc:sqlite:./data/sales.db` | File path; no TCP server required |
| H2 (in-memory) | `jdbc:h2:mem:sales` | In-memory database following H2 syntax |

### 3.1. PostgreSQL and MySQL URL Examples with Options

~~~text
# PostgreSQL (pgJDBC)
jdbc:postgresql://db.example.internal:5432/sales?sslmode=verify-full&connectTimeout=10

# MySQL Connector/J
jdbc:mysql://db.example.internal:3306/sales?sslMode=VERIFY_IDENTITY&connectTimeout=5000
~~~

This illustrates **two drivers with their own property names and time units**:

- In pgJDBC, `connectTimeout=10` is in **seconds**.
- In MySQL Connector/J, `connectTimeout=5000` is in **milliseconds**.
- pgJDBC's `sslmode=verify-full` and Connector/J's `sslMode=VERIFY_IDENTITY` are modes intended to verify both the certificate and server identity, though trust store/CA setup must still fit the environment.

Even when property names look identical, **never assume identical units, defaults, or behaviors across drivers**. Parameters in examples must be verified against the exact driver version used by your project.

### 3.2. SQL Server and Oracle Examples

~~~text
# Microsoft JDBC Driver for SQL Server
jdbc:sqlserver://db.example.internal:1433;databaseName=sales;encrypt=true;trustServerCertificate=false

# Oracle JDBC Thin by service name
jdbc:oracle:thin:@//db.example.internal:1521/SALESPDB
~~~

For Microsoft SQL Server, semicolons delimit properties according to Microsoft JDBC Driver rules. When values contain special characters, the driver has specific escaping rules; do not blindly apply HTTP-style URL encoding.

For Oracle, syntax varies by service name, SID, or connect descriptor. The example above uses a **service name**, and an equivalent string cannot be inferred from a PostgreSQL URL. TLS/Oracle Net options must also be configured according to Oracle documentation.

### 3.3. Embedded Databases and File Paths

`jdbc:sqlite:./data/sales.db` may resolve the file relative to the program's working directory, depending on the driver. `jdbc:h2:mem:sales` typically points to an in-process memory database. Creation, sharing, and lifecycle rules for embedded databases must be checked in driver docs: **there is no universal rule that closing a `Connection` always deletes or always preserves the database**.

Relative paths can cause an application to work on a developer machine yet open a different database when deployed as a service/container because the **working directory** changes. Manage absolute paths or mounted volumes carefully in deployment environments when using file-based databases.

## 4. What Categories of Connection Properties Exist?

Beyond the target address, connections often require several groups of properties:

| Category | Examples | Purpose |
|---|---|---|
| Authentication | `user`, `password`, authentication mode | Verify identity and access rights |
| Transport security | TLS/SSL mode, CA/trust store, hostname to verify | Protect data on the wire and authenticate the server |
| Connection setup | Connection timeout, login timeout, keepalive | Control wait time for connection setup and socket traits |
| Network I/O | Socket/read timeout | Limit network wait duration as defined by the driver |
| Driver behavior | Encoding, batch rewrite, prepared statement caching, server-side cursor | Customize how the driver interacts with the database |
| Fault tolerance | Multiple hosts, failover, load balancing, retry | Coordinate targets and recovery behavior if supported by the driver |
| Session | Default schema, application name, timezone, session options | Configure connection context when supported by driver/database |

**Not all items in the table are standard JDBC URL properties.** Some exist only on specific drivers, and others must be configured via `DataSource`, a connection pool, or SQL statements executed after connecting.

For example, `setAutoCommit(false)` and `setTransactionIsolation(...)` are methods on `java.sql.Connection`. `Statement.setQueryTimeout(...)` applies to executing a SQL statement. They do not automatically become identically named URL parameters across all drivers.

## 5. Passing Configuration via `DriverManager`

`java.sql.DriverManager` provides several ways to open a connection. Two common overloads:

~~~java
Connection getConnection(String url, String user, String password)
Connection getConnection(String url, java.util.Properties info)
~~~

With `Properties`, you can put the username/password and driver-supported options into a single configuration object:

~~~java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.DriverManager;
import java.sql.SQLException;
import java.util.Properties;

public final class JdbcUrlConnectionExample {
    private static String requiredEnv(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing environment variable: " + key);
        }
        return value;
    }

    public static void main(String[] args) throws SQLException {
        // Example DB_JDBC_URL:
        // jdbc:postgresql://db.example.internal:5432/sales
        String jdbcUrl = requiredEnv("DB_JDBC_URL");
        Properties properties = new Properties();
        properties.setProperty("user", requiredEnv("DB_USER"));
        properties.setProperty("password", requiredEnv("DB_PASSWORD"));

        try (Connection connection =
                     DriverManager.getConnection(jdbcUrl, properties)) {
            DatabaseMetaData metadata = connection.getMetaData();
            System.out.println("Database: " + metadata.getDatabaseProductName());
            System.out.println("Driver: " + metadata.getDriverName());
        }
    }
}
~~~

The program requires the right JDBC driver for the database on the runtime classpath or module path and real credentials in environment variables. The example uses `String.isBlank()` (Java 11+).

With JDBC 4.0+, drivers usually self-register through the Java service provider mechanism if properly packaged, so `Class.forName("...Driver")` is normally not needed. However, if the driver is not loaded, the JAR is missing, the URL is unsupported, or module/class loaders differ, `DriverManager` can throw `SQLException` with a message such as `No suitable driver`.

**Never print `properties` or passwords to logs.** A `Properties` object does not mask secrets when converted to a string.

### 5.1. Setting Driver Properties in `Properties`

For instance, if you are **certain you are using pgJDBC**, you can write:

~~~java
Properties options = new Properties();
options.setProperty("user", requiredEnv("DB_USER"));
options.setProperty("password", requiredEnv("DB_PASSWORD"));
options.setProperty("sslmode", "verify-full");   // pgJDBC
options.setProperty("connectTimeout", "10");     // pgJDBC: seconds
options.setProperty("socketTimeout", "30");      // pgJDBC: seconds

try (Connection connection =
             DriverManager.getConnection(requiredEnv("DB_JDBC_URL"), options)) {
    // Execute SQL while the Connection remains open.
}
~~~

This snippet is specific to the **PostgreSQL JDBC driver**, not a standard property list usable as-is with MySQL, SQL Server, or Oracle. `sslmode=verify-full` only works when CA certificates and the server hostname can be properly validated.

If a property is set **both in the URL and in `Properties`**, do not rely on a general precedence assumption: duplicate-key precedence is determined by the driver. Specify each value in **one place** whenever possible, and check driver documentation if your project requires explicit precedence rules.

### 5.2. Handling Special Characters in URLs

With drivers using `?` and `&` for options, `&` separates properties. In the SQL Server example, `;` is the typical delimiter. Embedding passwords, paths, or special characters directly in the URL can confuse URL parsing.

There is no universal rule guaranteeing `URLEncoder.encode(...)` works for every part of a JDBC URL. Escaping and encoding for database names, usernames, or property values must follow the **respective driver**. One way to reduce risk is to place credentials in `Properties`/secret configuration and keep only the target location in the URL, provided the driver supports that approach.

## 6. `DataSource`: Configuring Connections for Long-Lived Applications

`javax.sql.DataSource` is the abstraction that supplies `Connection` instances to an application. An implementation may open connections directly or be configured to use a **connection pool**. Pooling is a characteristic of the implementation and configuration, **not a default of every `DataSource`**.

~~~mermaid
flowchart TD
    C["Deployment configuration<br/>URL, credentials, TLS, timeouts"] --> DS["DataSource implementation<br/>(may use connection pool)"]
    APP["Repository / Service"] -->|"getConnection()"| DS
    DS -->|"java.sql.Connection"| APP
    APP -->|"PreparedStatement / SQL"| DB[("Database")]
    APP -->|"close()"| DS
~~~

Repository code only needs to know the interface:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class OrderCounter {
    private final DataSource dataSource;

    public OrderCounter(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public long countOrders() throws SQLException {
        String sql = "SELECT COUNT(*) FROM orders";
        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql);
             ResultSet result = statement.executeQuery()) {
            if (!result.next()) {
                throw new SQLException("Count query returned no rows");
            }
            return result.getLong(1);
        }
    }
}
~~~

Details of creating a `DataSource`—such as property names for the JDBC URL, username/password, pool limits, and borrow timeout—depend on the **driver, connection-pool library, or framework**. There is no standard `DataSource.setJdbcUrl(...)` across all implementations; HikariCP and vendor implementations each have their own configuration API.

Note that the application must still `close()` the connection in `try-with-resources`. With a pool, this call typically returns the logical handle back to the pool for reuse.

### Comparing the Two Entry Points

| Question | `DriverManager` | `DataSource` |
|---|---|---|
| Where is the JDBC URL passed? | Directly to `getConnection(...)` | In implementation or framework configuration |
| Returned API | `java.sql.Connection` | `java.sql.Connection` |
| Separating configuration from repositories | Must be organized manually | Fits naturally with DI and centralized configuration |
| Connection pooling | Not provided by `DriverManager` | Available if the implementation uses a pool |
| Typical fit | Learning examples, small tools | High-traffic backend apps, production |

## 7. Distinguishing Connection-Related Timeouts

Setting an ambiguous `timeout=30` parameter easily leads to confusion. Different stages can have separate time limits:

~~~mermaid
flowchart LR
    A["Wait for pool to issue Connection"] --> B["Open socket / login"]
    B --> C["Execute SQL"]
    C --> D["Wait for socket data"]
    D --> E["Read ResultSet"]
    E --> F["Close / return to pool"]
~~~

| Timeout Type | What It Limits | Where It Is Set |
|---|---|---|
| Pool acquisition timeout | Waiting to borrow an available connection from the pool | Pool library configuration; no standard JDBC name |
| Login timeout | Waiting for connection establishment/login | `DriverManager.setLoginTimeout(int)` or `DataSource.setLoginTimeout(int)`, in seconds; enforcement depends on driver |
| Connect timeout | Part or all of network connection setup per driver | Driver-specific property; **verify the unit** |
| Socket/read timeout | Waiting on network read operations per driver/socket | Driver-specific property |
| Query timeout | Maximum execution time for a `Statement` per JDBC | `Statement.setQueryTimeout(int)`, in seconds; execution/cancellation depends on driver/database |
| Connection network timeout | Waiting for network operations per `Connection` | `Connection.setNetworkTimeout(executor, milliseconds)` when supported by driver |

Example:

~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement =
             connection.prepareStatement("SELECT id FROM orders WHERE id = ?")) {

    statement.setQueryTimeout(15); // JDBC: seconds
    statement.setLong(1, orderId);

    try (ResultSet result = statement.executeQuery()) {
        if (result.next()) {
            System.out.println(result.getLong("id"));
        }
    }
}
~~~

This snippet assumes `dataSource` and `orderId` exist in scope. `setQueryTimeout(15)` does not replace connect timeout, socket timeout, or pool wait timeout. Drivers can also differ in limitations and behavior when canceling a timed-out query.

**Classic unit pitfall:** pgJDBC's `connectTimeout=10` means 10 **seconds**; MySQL Connector/J's `connectTimeout=5000` means 5000 **milliseconds**. Copying the value `10` between the two drivers can cause connections to fail almost immediately.

## 8. TLS, Credentials, and Keeping Configuration Secret

JDBC URLs often contain target addresses and TLS options. When connecting over a network that is not fully trusted, care about both **transport encryption** and **server verification**:

1. **Encryption:** protects transmitted data from eavesdropping on the wire.
2. **Certificate verification:** trusts the proper CA/certificate chain.
3. **Hostname verification:** verifies the certificate was issued for the exact hostname, reducing the risk of connecting to the wrong server.

For example, `sslmode=verify-full` (pgJDBC) or `sslMode=VERIFY_IDENTITY` (Connector/J) expresses intent to verify server identity according to the driver's capabilities. For SQL Server, `encrypt=true;trustServerCertificate=false` is commonly used to require encryption while validating certificates per driver configuration. Check CA/trust store requirements, DNS names, and the actual driver version.

**Do not fix certificate errors by disabling server verification**, such as setting `trustServerCertificate=true` or equivalent modes in production. The right fix is correcting the certificate, hostname, or trust configuration per system policy.

### Where to Store Configuration

| Storage Option | Assessment |
|---|---|
| Username/password hard-coded in Java code | Avoid: easily leaked via Git, logs, and artifacts |
| Password embedded directly in JDBC URL | Discourage: URLs may appear in logs, stack traces, or monitoring tools |
| Runtime environment variables | Better than hard-coding in demos/simple deployments; still requires environment access control |
| Secret manager and authorized config store | More suitable for multi-service production environments |
| Shared high-privilege database account | Avoid: violates the principle of least privilege |

The code example above reads `DB_JDBC_URL`, `DB_USER`, and `DB_PASSWORD` from environment variables and does **not** print password values. In operational environments, set up proper credential provisioning, rotation, and access controls.

### Per-Environment Configuration Model

~~~text
Development:  URL -> localhost / test database
Test:         URL -> dedicated database, test data
Staging:      URL -> staging database, staging credentials
Production:   URL -> production database, verified TLS, production secrets
~~~

A program can run **the exact same connection code** and obtain URLs/properties from each environment's configuration. Double-check the target environment name, account permissions, reachability, migrations, and data before running writes; never copy production credentials into exercises or sample repository configs.

## 9. Special URL Cases to Watch Out For

### 9.1. IPv6 Addresses and DNS

Some drivers accept URL host syntax with IPv6 addresses enclosed in square brackets, such as `[2001:db8::10]`. However, support, host formatting, and resolution depend on the driver. Using stable DNS names generally makes TLS hostname configuration easier to manage, since many TLS modes require certificates to match the URL host.

The loopback address `localhost` refers to the **network environment of the running process itself**. Inside a container, `localhost` normally refers to **that container**, not automatically the host machine or another container running the database.

### 9.2. Multiple Hosts, Failover, Load Balancing

Some drivers support multiple hosts or specialized URLs for primary/replica setups. Syntax and algorithms for host selection, retries, load balancing, and read-only routing vary significantly.

Do not assume a multi-host string automatically provides safe failover, or that the driver automatically routes read-only SQL to replicas. Consult the driver documentation and your database's transaction/topology model. Retrying a write operation with an unknown outcome can cause duplicate writes.

### 9.3. Default Schema, Timezone, and Session State

Settings such as default schema or timezone may be configured via driver properties, server variables, or SQL at the start of a session. Which values are supported and which data types they affect depend on the database.

For instance, **the database name in the URL is not enough to determine the timezone of a `TIMESTAMP` column**. Applications must establish conventions for data types, timezones, driver conversions, and instant representations per DBMS.

### 9.4. Special Characters in Database Names or Properties

Each driver may have its own escaping rules for `;`, `&`, `=`, spaces, slashes, and non-ASCII characters. For URLs embedding file paths, distinguish filesystem syntax from URL syntax. Always check the official documentation of the active driver and verify with a real connection rather than applying a generic URL-encoding function everywhere.

## 10. Diagnosing Common Configuration Errors

`SQLException` may expose `getSQLState()`, `getErrorCode()`, a message, and chained exceptions. SQLState helps classify errors, but **vendor codes and message wording are inconsistent across drivers**.

| Symptom | Possible Cause | How to Check |
|---|---|---|
| `No suitable driver` | Missing JDBC driver, wrong URL subprotocol, or driver not loaded | Check runtime dependencies, URL prefix, and matching driver |
| Host resolution failure / connection refused | Wrong DNS, host, port, firewall, or database not listening | Check network from the exact machine/container running the app and actual endpoint |
| Connection hangs too long | Connect/login/socket timeout misconfigured; unresponsive network | Check each timeout and its **unit** per driver |
| Authentication failed | Wrong username/password, auth mechanism, or server config | Check secrets, user account, and permissions; do not log passwords |
| Database does not exist / cannot select | Wrong database name or service name | Verify target using admin tools and vendor URL syntax |
| TLS handshake / certificate failed | Incompatible trust store/CA, hostname, certificate, or TLS version | Verify certificate and server validation mode; avoid disabling verification |
| Connection pool exhausted | Unclosed connections, long-running queries holding connections, or undersized pool | Check `try-with-resources`, transactions, and pool metrics |
| Table not found despite successful connection | Wrong database/schema, `search_path`, permissions, or letter casing | Check current database, schema, and SQL statement |
| Garbled charset/date-time values | Inconsistent driver, database, or data type configuration | Inspect SQL types, charset, timezone, and conversion rules |

### Useful Error-Logging Pattern Without Leaking Secrets

~~~java
try (Connection connection = dataSource.getConnection()) {
    System.out.println("Connected: " + connection.isValid(2));
} catch (SQLException ex) {
    System.err.println("SQLState: " + ex.getSQLState());
    System.err.println("Vendor code: " + ex.getErrorCode());
    System.err.println("Type: " + ex.getClass().getSimpleName());
    // Log detailed message through a controlled logger
    // after ensuring URLs containing credentials cannot leak.
    throw ex;
}
~~~

This example sits inside a method with `dataSource` and `throws SQLException`. `Connection.isValid(int timeout)` expects a wait duration in **seconds**. It checks whether the connection is still valid at the moment of the call, though it does not guarantee subsequent queries will succeed.

For deeper diagnostics, record the **environment name, driver type and version, SQLState, exception type, error category, and timestamp**, while stripping usernames/passwords/tokens, sensitive URLs, and user data from logs.

## 11. Practical Principles When Preparing JDBC URLs

1. **Identify the exact driver and version** before writing a URL. Read the driver documentation for host, port, database/service syntax, and property names.
2. **Separate configuration per environment.** Supply URLs, credentials, and TLS/trust settings from configuration/secret providers rather than hard-coding them.
3. **Set parameters deliberately.** Avoid specifying the same property in multiple places; note timeout units and test actual values.
4. **Prefer full TLS verification** over networks. Provision valid certificates/trust stores and hostnames.
5. **Use a centrally configured `DataSource`** for long-lived applications, with a pool when load warrants it; avoid creating unnecessary new connections per internal operation.
6. **Close `Connection`, `Statement`, and `ResultSet`** using `try-with-resources`. Calling `close()` is especially vital with connection pools.
7. **Test connectivity from the actual application runtime environment**: DNS, port, credentials, TLS, database/service, and permissions.
8. **Do not conflate timeout types.** A query execution timeout does not replace a socket connect timeout or pool wait timeout.

## 12. Self-Check Questions

1. In `jdbc:postgresql://db.internal:5432/orders`, which part is the subprotocol and which part is the database name?
2. Why can `jdbc:mysql://...` not be turned into a SQL Server URL simply by replacing `mysql` with `sqlserver`?
3. Can `user` and `password` be placed in `Properties` instead of the URL? What must be checked if the same property also appears in the URL?
4. In pgJDBC, how does `connectTimeout=5` differ in units from the same number `5` in MySQL Connector/J?
5. Does `Statement.setQueryTimeout(30)` guarantee that waiting for a connection from a pool times out after 30 seconds? Why or why not?
6. If TLS fails because the hostname does not match the certificate, why is disabling certificate validation not an acceptable production fix?
7. Why might `jdbc:sqlite:./data/app.db` point to a different file when an application moves from a developer machine into a container?

**Key takeaway:** A JDBC URL tells the driver **how and where to connect**, but its exact syntax and properties belong to **each driver's contract**. Java code can obtain a `Connection` via `DriverManager` or `DataSource`. Good configuration design simultaneously controls **correct target, authentication, TLS, timeouts, connection lifecycle, and secrets**.

### References

- [Java SE 21 — `DriverManager`](https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/java/sql/DriverManager.html)
- [Java SE 21 — `Connection`](https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/java/sql/Connection.html)
- [Java SE 21 — `javax.sql.DataSource`](https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/javax/sql/DataSource.html)
- [PostgreSQL JDBC Driver — Connection parameters](https://jdbc.postgresql.org/documentation/use/)
- [MySQL Connector/J — Connection URL syntax](https://dev.mysql.com/doc/connector-j/en/connector-j-reference-jdbc-url-format.html)
- [Microsoft JDBC Driver for SQL Server — Building the connection URL](https://learn.microsoft.com/en-us/sql/connect/jdbc/building-the-connection-url)
- [Oracle JDBC — Data Sources and URLs](https://docs.oracle.com/en/database/oracle/oracle-database/21/jjdbc/data-sources-and-URLs.html)
