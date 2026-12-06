# Passing Connection Details via Configuration and Properties

In **JDBC (Java Database Connectivity)**, a Java application needs to know **where to connect**, **which account to use**, and **how the driver should connect** before accessing a relational database. Those details are passed from application configuration to JDBC, typically via a connection URL, username/password, and a `java.util.Properties` object.

This lesson belongs to the **Drivers and Configuration** chapter. It focuses on using `DriverManager.getConnection(String, Properties)`, loading data from configuration files and environment variables, distinguishing general properties from driver-specific properties, and applying rules to protect connection information in real-world applications.

After this lesson, you will be able to: create connections without hard-coding passwords; define configuration sources and precedence; load `.properties` files yourself; distinguish application `Properties` from driver `Properties`; and handle missing configuration without leaking secrets.

## 1. Why Move Connection Details Out of Source Code?

Consider opening a connection directly:

~~~java
Connection connection = DriverManager.getConnection(
        "jdbc:postgresql://localhost:5432/inventory",
        "app_user",
        "example_password" // Example only; never put real passwords in code.
);
~~~

This style is easy to read when learning JDBC, yet unsuitable for operations: database addresses differ across development, testing, and production environments; credentials can be rotated; and putting passwords in code increases exposure risk via Git, code reviews, logs, or build artifacts.

A sound design separates two responsibilities:

- **Configuration sources**: the runtime environment, configuration files, JVM parameters, or a secret management system provide the values.
- **Connection creation code**: reads and validates those values, builds the URL/`Properties`, invokes JDBC, and returns a `Connection` for the application to use.

~~~text
                         CONFIGURATION SOURCES
                      ┌──────────────────────┐
                      │ Environment vars     │
                      │ .properties files    │
                      │ JVM -D / app config  │
                      │ Secret manager       │
                      └──────────┬───────────┘
                                 │ read, validate, select values
                                 ▼
                      ┌──────────────────────┐
                      │ Application config   │
                      │ jdbcUrl, user, ...   │
                      └──────────┬───────────┘
                                 │ build Properties for driver
                                 ▼
                      ┌──────────────────────┐
                      │ DriverManager        │
                      │ .getConnection(...)  │
                      └──────────┬───────────┘
                                 ▼
                            JDBC Driver
                                 │
                                 ▼
                             Database
~~~

**Externalizing configuration from code** does not mean every configuration source is equally secure. For instance, `.properties` files or environment variables containing passwords still must be protected with proper access controls and deployment processes.

## 2. Three Groups of Information to Distinguish

| Group | Example | Where Used |
| --- | --- | --- |
| **JDBC address** | `jdbc:postgresql://db.example.internal:5432/inventory` | Passed separately in the `url` parameter of `getConnection(...)` |
| **Authentication info** | `user`, `password`, or token/other auth mechanisms | Usually stored in `Properties`, passed via username/password overload, or handled via driver-specific auth |
| **Driver options** | TLS encryption, certificates, socket connect timeout, application name | Key/value entries in `Properties` or the JDBC URL, per the *exact driver's* documentation |

JDBC defines standard interfaces and overloads, yet **does not standardize the names of all configuration properties**. Keys `user` and `password` are widely used, whereas `sslmode`, `encrypt`, `connectTimeout`, and `socketTimeout` only apply when supported by the corresponding driver. Units and values can also differ.

A typical JDBC URL begins with the `jdbc:` prefix. The syntax of the remainder is decided by the driver; therefore, do not assemble database names, ports, or query parameters using one single rule across all database systems.

## 3. Using `DriverManager.getConnection` with `Properties`

`DriverManager` has three common overloads:

~~~java
DriverManager.getConnection(url);
DriverManager.getConnection(url, username, password);
DriverManager.getConnection(url, properties);
~~~

The third overload accepts a `java.util.Properties`. It is a collection of *key → value* pairs; in typical JDBC configuration, both key names and values are represented as strings.

Minimal example:

~~~java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.SQLException;
import java.util.Properties;

public final class DirectJdbcConnection {
    public static Connection open(String url, String user, String password)
            throws SQLException {

        Properties properties = new Properties();
        properties.setProperty("user", user);
        properties.setProperty("password", password);

        return DriverManager.getConnection(url, properties);
    }
}
~~~

Calling `getConnection(url, properties)` instructs `DriverManager` to find a JDBC driver matching the URL and pass those properties to that driver when establishing the connection. **The driver JAR must still be present at runtime**; creating `Properties` alone does not cause JDBC to install a driver.

Proper resource usage:

~~~java
try (Connection connection =
             DirectJdbcConnection.open(jdbcUrl, dbUser, dbPassword)) {
    // Create PreparedStatement and execute SQL while the connection is open.
} // Always close Connection when no longer needed.
~~~

In both snippets above, `jdbcUrl`, `dbUser`, and `dbPassword` are supplied from external configuration; source code contains no fixed credentials.

**Note:** `Properties` is a Java object for passing configuration—it is **not** a connection pool, nor does it automatically encrypt or secure values. `properties.setProperty("password", ...)` keeps the password in process memory; avoid writing that object to logs.

## 4. Common Configuration Sources in Java

### 4.1. Environment Variables

Environment variables are well-suited for supplying values when running applications on a developer machine, in containers, or in deployment pipelines.

~~~java
String jdbcUrl = System.getenv("DB_JDBC_URL");
String username = System.getenv("DB_USER");
String password = System.getenv("DB_PASSWORD");
~~~

`System.getenv(...)` returns `null` if a variable does not exist; check values before passing them to JDBC. This allows the same binary to run across multiple environments with different configurations.

Example variable names might be:

~~~text
DB_JDBC_URL = jdbc:postgresql://db.example.internal:5432/inventory
DB_USER     = inventory_app
DB_PASSWORD = (supplied by the deployment system)
~~~

Names and values are illustrative only. Do not place real passwords in documentation, shell commands saved to history, screenshots, or logs.

### 4.2. `.properties` Files

An application configuration file can store non-sensitive values:

~~~properties
# config/database.properties
jdbc.url=jdbc:postgresql://localhost:5432/inventory
# Driver-specific property: PostgreSQL driver recognizes this key.
driver.connectTimeout=5
# Enable TLS verification when the environment has matching CA/certificate config.
driver.sslmode=verify-full
~~~

Here, `jdbc.url` is an **application-chosen key name**. JDBC does not read that key automatically. The `driver.` prefix is also an **application-defined convention** to mark keys meant to be forwarded to the driver; in the later example, the program strips this prefix before constructing the `Properties` passed to JDBC.

You can load a `.properties` file with `Properties.load(...)`:

~~~java
import java.io.Reader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Properties;

Properties config = new Properties();

try (Reader reader = Files.newBufferedReader(
        Path.of("config/database.properties"), StandardCharsets.UTF_8)) {
    config.load(reader);
}

String jdbcUrl = config.getProperty("jdbc.url");
~~~

`Properties.load(Reader)` reads characters from a `Reader`; with `Files.newBufferedReader(..., UTF_8)`, the example handles UTF-8 encoded files. Conversely, the `Properties.load(InputStream)` overload uses the Latin-1/ISO-8859-1 encoding convention of the properties format; keep this in mind when files contain Vietnamese or Unicode characters. Special characters such as `=`, `:`, and `\\` have escaping rules in `.properties` syntax.

A `.properties` file is not automatically located and loaded by JDBC merely because of its extension. **The application or framework must explicitly read** the file and forward the necessary values to the driver or `DataSource`.

### 4.3. JVM System Properties

Java also has **system properties** read via `System.getProperty(...)`; for example, a program may accept a JVM argument:

~~~text
-Dapp.jdbc.url=jdbc:postgresql://localhost:5432/inventory
~~~

And read it with:

~~~java
String jdbcUrl = System.getProperty("app.jdbc.url");
~~~

JVM system properties and the `java.util.Properties` passed to JDBC are two distinct concepts: `System.getProperty("app.jdbc.url")` only reads process configuration; it **does not automatically push** that value into `DriverManager`. Avoid passing secrets via command-line arguments because they can appear in command history or process listings.

### 4.4. Secret Managers and Frameworks

In production applications, sensitive information is usually supplied by a configuration/secret manager, then passed to the connection-creating layer or a configured `DataSource`. Frameworks such as Spring can read their own framework keys and build a `DataSource`, yet that is framework behavior—**not core JDBC automatically understanding every key in a file**.

## 5. Complete Example: Config File + Environment Variables + Properties

The following example establishes a clear precedence order:

- URL: prefer `DB_JDBC_URL` if set and non-blank; otherwise use `jdbc.url` from the file.
- Username and password: read from `DB_USER` and `DB_PASSWORD`, never placed in the sample file.
- Keys starting with `driver.` in the file: strip the prefix and add them to the `Properties` sent to the driver.
- `user` and `password` from environment variables are written last so the file cannot override them.

~~~java
import java.io.IOException;
import java.io.Reader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.SQLException;
import java.util.Properties;

public final class JdbcConnectionFactory {

    private static final String DRIVER_PREFIX = "driver.";

    private JdbcConnectionFactory() {
    }

    public static Connection open(Path configPath)
            throws IOException, SQLException {

        Properties appConfig = new Properties();

        try (Reader reader = Files.newBufferedReader(
                configPath, StandardCharsets.UTF_8)) {
            appConfig.load(reader);
        }

        String url = required(
                firstNonBlank(System.getenv("DB_JDBC_URL"),
                        appConfig.getProperty("jdbc.url")),
                "DB_JDBC_URL or jdbc.url");

        String user = required(System.getenv("DB_USER"), "DB_USER");
        String password = required(
                System.getenv("DB_PASSWORD"), "DB_PASSWORD");

        Properties driverProps = new Properties();

        for (String key : appConfig.stringPropertyNames()) {
            if (key.startsWith(DRIVER_PREFIX)
                    && key.length() > DRIVER_PREFIX.length()) {

                String driverKey = key.substring(DRIVER_PREFIX.length());
                driverProps.setProperty(
                        driverKey, appConfig.getProperty(key));
            }
        }

        // Credentials come from environment variables and are always set last.
        driverProps.setProperty("user", user);
        driverProps.setProperty("password", password);

        return DriverManager.getConnection(url, driverProps);
    }

    private static String firstNonBlank(String preferred, String fallback) {
        return preferred != null && !preferred.isBlank()
                ? preferred : fallback;
    }

    private static String required(String value, String key) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                    "Missing required configuration: " + key);
        }
        return value;
    }
}
~~~

*This code uses `String.isBlank()` and `Path.of(...)` (Java 11 or later). In this example, an empty password is treated as missing configuration; systems permitting empty passwords can adjust validation rules per their policy.*

How to call it:

~~~java
import java.nio.file.Path;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;

String sql = "SELECT id, name FROM products WHERE id = ?";

try (Connection connection = JdbcConnectionFactory.open(
             Path.of("config/database.properties"));
     PreparedStatement statement = connection.prepareStatement(sql)) {

    statement.setLong(1, 42L);

    try (ResultSet rows = statement.executeQuery()) {
        if (rows.next()) {
            System.out.println(rows.getLong("id")
                    + ": " + rows.getString("name"));
        }
    }
}
~~~

The example assumes the database contains a `products(id, name)` table and a compatible PostgreSQL JDBC driver is available at runtime. The `open(...)` method returns an open connection; **the caller owns the responsibility of closing `Connection`** via `try-with-resources`. `PreparedStatement` and `ResultSet` are also closed within their respective scopes.

In a real application, to avoid reading files and opening connections manually on every request, configuration is normally read once at startup; the infrastructure layer creates a `DataSource` or connection pool and injects it into repositories.

## 6. Two `Properties` Layers Do Not Share the Same Key Set

The `JdbcConnectionFactory` example uses **two distinct objects**:

1. `appConfig`: application data containing custom keys like `jdbc.url` and `driver.connectTimeout`.
2. `driverProps`: contains only keys the driver actually understands, such as `user`, `password`, and `connectTimeout`.

Separating these two layers avoids accidentally forwarding application-specific settings to the driver.

| Key in Application File | How the Example Handles It | Value/Key Sent to JDBC |
| --- | --- | --- |
| `jdbc.url=...` | Used as the URL parameter unless overridden by env var | `getConnection(url, ...)` |
| `driver.connectTimeout=5` | Strips `driver.` prefix | `connectTimeout=5` |
| `driver.sslmode=verify-full` | Strips `driver.` prefix | `sslmode=verify-full` |
| `app.featureX=true` | Does not match prefix; handled separately by app | Not forwarded to driver |
| `DB_USER` in environment | Read and validated | `user=...` |
| `DB_PASSWORD` in environment | Read and validated | `password=...` |

Runtime behavior depends on the driver. For example, the names `connectTimeout` and `sslmode` in the table pertain to the PostgreSQL driver and **are not uniform JDBC properties across all vendors**. For other databases, consult that driver's documentation before keeping the same configuration.

### When Both the URL and `Properties` Define the Same Key

Some drivers accept parameters via both the URL and `Properties`:

~~~text
jdbc:postgresql://localhost:5432/inventory?sslmode=require
~~~

And simultaneously:

~~~java
properties.setProperty("sslmode", "verify-full");
~~~

If the same key appears in both the URL and `Properties`, **which value takes precedence may depend on the driver**. JDBC guarantees no universal precedence rule in this case. Define each property in **one place** by convention, especially for SSL/TLS and security settings.

If multiple *application* configuration sources are accepted, explicitly define precedence in your code and configuration docs; do not confuse that with duplicate-key resolution rules inside the *driver*.

## 7. SSL/TLS and Timeout Configuration: Do Not Assume Portability

Properties affecting security and reliability must be set deliberately.

| Goal | Common Mechanism | What to Check |
| --- | --- | --- |
| Encrypt and authenticate DB server | Driver-specific TLS/SSL options (e.g., `sslmode` for PostgreSQL) | Whether mode verifies hostname/certificate; CA/trust store |
| Limit opening socket/connection | Driver-specific connect timeout | Key name and whether unit is seconds or milliseconds |
| Limit waiting for network data | Driver socket read timeout or `Connection.setNetworkTimeout(...)` | Scope, unit, and behavior when connection stops responding |
| Limit SQL execution | `Statement.setQueryTimeout(int seconds)` | Set per statement, **not** a global connection property |
| Limit waiting to borrow from pool | Pool configuration | Different from driver TCP connect timeout |
| Limit login phase | `DriverManager.setLoginTimeout(int seconds)` or `DataSource`/driver config | Applicable scope and support level; not for limiting SQL execution |

Do not copy `connectTimeout`/`socketTimeout` names between drivers without checking docs; names and units may differ. Do not treat TLS “enabled” as “full server verification”: options that encrypt traffic **without checking server identity** still leave risks. In production deployments, configure certificates and hostname verification appropriate for the DB.

`DriverManager.setLoginTimeout(...)` has a broader scope than a single call in the Java process; do not mutate it continuously per request. `Statement.setQueryTimeout(...)` takes **seconds**, whereas `Connection.setNetworkTimeout(...)` takes **milliseconds** and requires a valid `Executor`; these two APIs serve different purposes.

## 8. When Applications Use a `DataSource` or Connection Pool

`DriverManager.getConnection(url, props)` works well for simple demos, small utilities, or CLI tools. In server applications, `javax.sql.DataSource` is commonly used because it can be configured once, manage connections via a pool, and be injected into repositories:

~~~java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.SQLException;

public final class InventoryService {
    private final DataSource dataSource;

    public InventoryService(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void performDatabaseWork() throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            // Use Connection via JDBC API.
        }
    }
}
~~~

`DataSource` is a **connection-retrieval interface**; the interface itself does not guarantee pooling. A pool like HikariCP has **pool** settings (max connection count, borrow wait timeout) while also providing a way to pass **driver-specific connection properties** down to the driver. These are two different configuration layers.

Illustrative example with HikariCP (requires the library, not part of core JDBC):

~~~java
import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;

HikariConfig poolConfig = new HikariConfig();
poolConfig.setJdbcUrl(jdbcUrl);
poolConfig.setUsername(dbUser);
poolConfig.setPassword(dbPassword);
poolConfig.setMaximumPoolSize(10);
poolConfig.setConnectionTimeout(2_000L); // Waiting to borrow from pool: milliseconds.

// PostgreSQL JDBC driver property, not a universal standard:
poolConfig.addDataSourceProperty("sslmode", "verify-full");

HikariDataSource dataSource = new HikariDataSource(poolConfig);

// Manage dataSource across the application lifecycle;
// close dataSource on shutdown, not per request.
~~~

In this HikariCP snippet, `jdbcUrl`, `dbUser`, and `dbPassword` all come from configuration. `setConnectionTimeout(2_000L)` is the limit for **waiting to borrow a connection from the pool**, not the TCP socket connect timeout. When a repository closes a pooled `Connection`, it is usually returned to the pool for reuse. `HikariDataSource` is closed when the pool reaches the end of its lifecycle.

Note: Standard JDBC code creating `PreparedStatement` objects and iterating `ResultSet` objects remains virtually unchanged when switching the `Connection` source from `DriverManager` to `DataSource`; what changes is **where configuration lives and how connection lifecycles are managed**.

## 9. Protecting Connection Details

Connection details can expose internal hostnames, DB users, passwords, tokens, or certificate paths. Practical rules:

- **Never commit secrets** in source code, public test fixtures, Git-tracked `.properties` files, or documentation examples. Provide a sample config containing only keys and placeholder values.
- **Never log full URLs/`Properties`**: some drivers allow embedding credentials in URL query parameters. Additionally, `Properties.toString()` can expose passwords.
- **Grant least-privilege DB accounts** tailored to the operations the app performs. A read-only account should not have schema-altering or DB-admin rights.
- **Use secure channels for secrets** such as a secret manager and appropriate injection mechanisms; if local files are unavoidable, enforce strict permissions and keep them out of source control.
- **Rotate credentials** and manage connection/pool lifecycles accordingly, since existing open connections may persist after a password change.
- **Validate TLS configuration** with proper certificates and hostnames; do not disable verification just to “make the connection work”.
- **Avoid printing sensitive details in errors**. You may log error type, SQLState, vendor code, and an event identifier; only log sanitized URLs if needed.

Environment variables are convenient, yet can still be read by anyone with machine access, diagnostic tools, or deployment tooling. They do not inherently provide security equivalent to a secret manager.

## 10. Validating Configuration and Diagnosing Connections

Split troubleshooting into three layers:

| Failure Location | Examples | Action |
| --- | --- | --- |
| **Reading configuration** | Missing `DB_PASSWORD`, file does not exist, blank `jdbc.url` | Report missing key name; check source/precedence; do not print secret values |
| **Locating driver** | `No suitable driver found` or URL rejected | Check driver JAR at runtime, URL, and driver discovery |
| **Opening connection** | Bad credentials, DB down, TLS, firewall, timeout | Inspect `SQLException`, SQLState, vendor code, DB logs, network, and driver parameters |

You can diagnose by separating configuration errors from JDBC errors:

~~~java
import java.io.IOException;
import java.nio.file.Path;
import java.sql.Connection;
import java.sql.SQLException;

try (Connection connection = JdbcConnectionFactory.open(
        Path.of("config/database.properties"))) {

    // Only execute database work after obtaining a Connection.
} catch (IllegalArgumentException configError) {
    System.err.println("Configuration error: "
            + configError.getMessage());
} catch (IOException configIoError) {
    System.err.println("Cannot read DB configuration file");
} catch (SQLException jdbcError) {
    System.err.println("JDBC SQLState: " + jdbcError.getSQLState());
    System.err.println("JDBC vendor code: " + jdbcError.getErrorCode());
}
~~~

This example deliberately does **not** print password values or the entire `Properties` object. In real applications, route errors through controlled logging/monitoring systems rather than just `System.err`.

Once a connection is opened, always close it with `try-with-resources`. If opening fails, there is no valid `Connection` to close; if opening succeeds and subsequent work fails, Java closes the resources declared in the `try` header.

## 11. Common Misconceptions

| Misconception | Correct Understanding |
| --- | --- |
| “Creating a `database.properties` file makes JDBC read it automatically.” | The application must load the file or a framework must process it and pass properties to the driver/`DataSource`. |
| “`java.util.Properties` automatically secures passwords.” | It is simply an in-memory key/value data structure. |
| “`jdbc.url` is a mandatory JDBC key name.” | It is an application-chosen key; `DriverManager` accepts the URL via a separate parameter. |
| “TLS/timeout key names are identical across all JDBC drivers.” | Driver-specific options must be checked per vendor. |
| “Putting the same key in both the URL and Properties means Properties always wins.” | Precedence between those two sources at the driver level may be determined by the driver. |
| “Pool `setConnectionTimeout` is the TCP `connectTimeout`.” | One limits waiting to borrow from the pool; the other typically limits opening a physical connection in the driver. |
| “Switching DBs only requires changing the URL while keeping everything else.” | You may need to change the driver JAR, SQL dialect, security config, and driver-specific keys. |
| “Putting passwords in environment variables makes them completely safe.” | You still must manage environment read permissions, logs, deployment configs, and secret lifecycles. |

## 12. Hands-On Exercises

Suppose your `config/database.properties` file contains only:

~~~properties
jdbc.url=jdbc:postgresql://localhost:5432/inventory
driver.connectTimeout=5
driver.sslmode=verify-full
~~~

And the system runs with `DB_USER` and `DB_PASSWORD` securely supplied.

1. **Changing DB address:** Set `DB_JDBC_URL` to another test URL. With `JdbcConnectionFactory` in section 5, which URL is used? *Answer:* The environment variable URL (if non-blank) takes precedence over `jdbc.url` in the file.
2. **Checking key name:** Does the driver actually receive `driver.connectTimeout` or `connectTimeout`? *Answer:* The example code strips the `driver.` prefix, so it receives `connectTimeout`.
3. **Missing password:** If `DB_PASSWORD` is absent, at which stage does the failure occur? *Answer:* Configuration validation throws `IllegalArgumentException` before calling `DriverManager`, without waiting for the DB to fail.
4. **Switching to MySQL:** Is keeping `driver.sslmode=verify-full` as-is valid? *Answer:* Do not assume so; check the corresponding TLS syntax and properties of the MySQL JDBC driver.
5. **Adding a pool:** A repository currently calls `DriverManager.getConnection(...)` directly. Which responsibilities should move? *Answer:* The configuration layer creates and owns the `DataSource`/pool; the repository accepts `DataSource` and closes `Connection` after each operation.

## 13. Key Takeaways

**`Properties` is the bridge from application configuration to the JDBC driver, not a file auto-loader or security mechanism.** Clearly identify where URLs, username/password, and driver properties come from; validate required values; document precedence when multiple sources exist; and consult driver documentation for every non-standardized key.

For small utilities, `DriverManager.getConnection(url, properties)` is a clear way to connect. For server applications, configure a `DataSource`/pool in a separate layer and pass it to repositories. In either case, closing connections properly, keeping secrets out of source code and logs, and verifying TLS configuration are essential practices.
