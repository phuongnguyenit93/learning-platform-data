# JDBC Connections: Client Info, setClientInfo, and getClientInfo

## Learning Objectives

In JDBC, **`java.sql.Connection`** represents a session with the database through a driver. Alongside transactions and connection settings, JDBC has **client information properties**: string name/value pairs used for **accounting, diagnostics, and debugging** of the connection. They can help database administrators identify which application or workload is using a session, but they are **not an authentication or authorization mechanism**.

This lesson focuses directly on four APIs:

- **`Connection.setClientInfo(String name, String value)`**: modifies a single client-info property.
- **`Connection.setClientInfo(Properties properties)`**: replaces the current set of client-info properties.
- **`Connection.getClientInfo(String name)`**: reads one property's value.
- **`Connection.getClientInfo()`**: retrieves a `Properties` object representing the current client-info properties supported by the driver.

After this lesson, you will be able to:

1. Understand where client info is stored, its limitations, and when it should or should not be used.
2. Distinguish the **single-property** setter overload from the **full-set replacement `Properties`** overload.
3. Discover supported property names and **`MAX_LEN`** via **`DatabaseMetaData.getClientInfoProperties()`**, instead of assuming every driver supports `ApplicationName`.
4. Understand **`null`**, **`SQLWarning`** warnings, **`SQLClientInfoException`**, and the **`getFailedProperties()`** map.
5. Handle **potentially non-atomic bulk updates**, avoiding false assumptions about transaction rollback.
6. Place client info properly in the lifecycle of applications using **`DataSource`/connection pools** without exposing sensitive data.
7. Compile/run a Java 17+ program self-testing the contract using a **test double** without external JDBC drivers; clearly distinguish simulated results from real database behavior.
8. Build integration tests against a real driver to confirm support, lengths, readback, and database-side monitoring.

**Scope:** Standard **`java.sql`** APIs remain present in modern Java SE, e.g., running with **OpenJDK 24.0.2 --release 17**. Only current, applicable knowledge is covered.

## 1. What Is Client Info Used For?

A system often has multiple services sharing one database:

~~~text
orders-api ───────┐
billing-worker ───┼─> JDBC Connection(s) ──> Database server
report-service ───┘            │
                               └── optional client-info metadata
                                   ApplicationName = orders-api
                                   ClientUser      = job-42
                                   ClientHostname  = node-7
~~~

If supported by the driver/server, this information can appear in **session parameters, special registers, system tables, or metadata/monitoring views**, helping diagnose which application a connection originates from.

**JDBC does not require every driver to support the same names or store them via the same mechanism.** A driver may defer updating metadata on the server side until the next SQL prepare/execute to avoid extra round trips. Do not assume every monitoring view reflects a value immediately after `setClientInfo`.

### 1.1. Client Info Is Not Authentication

Client info values are supplied by the application; for instance, setting **`ClientUser=admin`** does not turn the DB session into an admin account. Real privileges remain controlled by database authentication, roles/grants, and application authorization.

Comparison table:

| API / mechanism | Purpose |
| --- | --- |
| **`setClientInfo`/`getClientInfo`** | Describes the client for accounting/diagnostics/debugging |
| **`DataSource.getConnection` / `DriverManager.getConnection`** | Creates connections and passes connection-opening settings |
| **`setAutoCommit`, `commit`, `rollback`** | Controls transactions |
| **`setSchema`, `setCatalog`** | Selects the connection's namespace/schema |
| **`setTransactionIsolation`** | Adjusts transaction isolation level |
| **`setNetworkTimeout`** | Controls JDBC network wait limits |
| **Tracing/logging** | Tracks requests and distributed context |
| **Database roles/grants** | Controls data access permissions |

Do not use client info to replace existing JDBC configuration APIs. By contract, aside from storing information for diagnostics, `setClientInfo` **must not alter any other behavior of the `Connection`**.

### 1.2. Properties Belong to Connection Scope

Each **`Connection`** carries its own client info set. With multiple concurrent connections, setting a property on connection A does not set it on connection B.

When a connection pool reuses a physical session, a property set for earlier work may still be present if the driver/pool/application does not reset it. Thus client info must be managed alongside **connection ownership and lifecycle**, especially for per-request properties.

## 2. Standard Connection Methods

Primary signatures:

~~~java
// Summary of API signatures, not a standalone class.
void setClientInfo(String name, String value)
        throws SQLClientInfoException;

void setClientInfo(Properties properties)
        throws SQLClientInfoException;

String getClientInfo(String name)
        throws SQLException;

Properties getClientInfo()
        throws SQLException;
~~~

| Method | Behavior |
| --- | --- |
| **`setClientInfo(name,value)`** | Sets one key; a **`null`** value clears that key's value |
| **`setClientInfo(Properties)`** | The passed set **replaces** the existing client info set |
| **`getClientInfo(name)`** | Returns the value or **`null`** when unset/no default or unsupported |
| **`getClientInfo()`** | Returns current client-info property values as `Properties` |

**`getClientInfo(name)` returning `null` does not prove the key is unsupported.** It could be a supported key that has no value yet and no default. To confirm support, read the metadata.

### 2.1. Single-Property Setter

~~~java
// Illustrative snippet when variable connection holds a valid Connection.
connection.setClientInfo("ApplicationName", "orders-api");
String name = connection.getClientInfo("ApplicationName");

// Clear a key when no longer needed.
connection.setClientInfo("ApplicationName", null);
~~~

Do not assume the getter reflects every detail on the database server or that the driver always supports the property. If a name is unrecognized, the driver should generate a **warning**; other errors can raise **`SQLClientInfoException`**.

### 2.2. Setter with Properties Replaces, Does Not Merge

~~~java
// Illustrative snippet.
Properties replacement = new Properties();
replacement.setProperty("ClientUser", "job-42");
connection.setClientInfo(replacement);
~~~

If `ApplicationName` was previously set yet **`replacement` does not contain `ApplicationName`**, the `Properties` overload **clears the old value** per contract. It does not append `ClientUser` while keeping other keys intact.

**To update a single property**, prefer the `String,String` overload.

**To replace the entire metadata set**, use the `Properties` overload when you truly own the entire set and have defined error handling. Do not call `getClientInfo()` and mutate the local `Properties` expecting the `Connection` to update itself; call the appropriate setter.

### 2.3. Empty Properties and Null Values

~~~java
connection.setClientInfo(new Properties()); // Clears the entire client info set.
connection.setClientInfo("ClientUser", null); // Clears only ClientUser.
~~~

The two calls have different scopes. With a connection pool, clearing the **entire set** could accidentally wipe an `ApplicationName` managed by the pool or a monitoring agent. If the goal is merely removing per-request metadata, clear only the request's key or restore prior values per pool policy.

**`Properties` is a Java class for `String` keys/values**; do not try storing `null` values in it. Use the `String,String` overload with `null` to clear a single key.

## 3. Standard Yet Optional Client Info Names

The JDBC `Connection` Javadoc lists standard names:

| Name | Description |
| --- | --- |
| **`ApplicationName`** | Name of the application currently using the connection |
| **`ClientUser`** | User/context on whose behalf the application is working; may differ from DB username |
| **`ClientHostname`** | Hostname of the machine running the client application |

**Drivers are not required to support all three names.** If a driver has a property matching the semantics of one of these three standard names, it should use the standard name. Some DBMSs/drivers provide extra names, such as accounting info, though they are not a universal set usable across every DBMS.

Never set `ClientUser` to an email address, access token, or session ID containing sensitive data. Client info serves diagnostics/monitoring, which often has different access controls and retention than the application itself.

### 3.1. ClientUser Is Not the SQL Login

~~~text
Actual DB account: service_account
ClientUser metadata: report-job-42
~~~

The database still checks permissions using **`service_account`** and the session's actual privileges. `ClientUser` is merely descriptive and can be arbitrarily mis-set by a caller.

### 3.2. Distinguishing Connection Properties

**`DriverPropertyInfo`** and properties passed into **`DriverManager.getConnection(...)`** govern **connection creation configuration**. They are distinct from **Connection client-info properties** read/written after the connection is created.

For example, a JDBC URL having a driver-specific **`applicationName`** option does not prove **`setClientInfo("ApplicationName",...)`** is supported by that driver; verify against that exact driver/version's documentation and metadata.

## 4. Discovering Driver Capabilities via DatabaseMetaData

Do not guess. **`DatabaseMetaData.getClientInfoProperties()`** returns a **`ResultSet`** describing the properties the driver actually supports:

~~~java
// Illustrative snippet with a real Connection connection.
try (ResultSet rs =
        connection.getMetaData().getClientInfoProperties()) {
    while (rs.next()) {
        String name = rs.getString("NAME");
        int maxLength = rs.getInt("MAX_LEN");
        String defaultValue = rs.getString("DEFAULT_VALUE");
        String description = rs.getString("DESCRIPTION");
        System.out.println(name + ": max=" + maxLength);
    }
}
~~~

Standard columns:

| Column | Type | Meaning |
| --- | --- | --- |
| **`NAME`** | `String` | Property name supported by the driver |
| **`MAX_LEN`** | `int` | Maximum length for the value |
| **`DEFAULT_VALUE`** | `String` | Default value, may be null |
| **`DESCRIPTION`** | `String` | Description, typically stating where the property is stored on the server |

Per Javadoc, the `ResultSet` is ordered by **`NAME`**. If the driver supports no client info, the result may be an empty set.

### 4.1. Workflow Using Metadata

1. Obtain a `Connection` from `DataSource`.
2. Call **`connection.getMetaData().getClientInfoProperties()`**.
3. Look for a **`NAME`** matching the property you plan to use.
4. Read **`MAX_LEN`**, description, and default.
5. Validate the application's value against driver rules.
6. Set using the appropriate overload and check warnings/exceptions.
7. Read back with the getter if needed, or verify via DBMS monitoring per driver docs.

If a property is absent from metadata, do not assume sending it will force the DBMS to store it.

### 4.2. Watch Out for Unicode and MAX_LEN

`MAX_LEN` is the limit reported by JDBC metadata, but when applying it to Unicode text, check driver/DBMS docs to see if it counts **UTF-16 code units, Unicode code points, bytes, or uses a custom rule**. A Vietnamese string or emoji can have different sizes under those counts.

**Do not assume `value.length()` always equals the real server limit.** It is a useful preliminary check in some environments, not a replacement for integration tests.

## 5. How Do Drivers Store Client Info?

Per the JDBC spec, a driver stores properties in an appropriate database-side location, such as a special register, session parameter, or system table column. For performance, a driver **may defer** sending the value to the server until a SQL statement is prepared/executed.

This leads to important precautions:

- The setter can return before the DBMS monitoring view updates.
- Drivers can apply different rules to validate/bound values.
- A database may expose session metadata for monitoring without full getter readback APIs.
- Property names, limits, reset behavior, and observability are **vendor-dependent**.
- Client info is specified for diagnostics/accounting and does not alter SQL permissions, transaction isolation, or query plans under the standard contract.

If the application needs request correlation inside the DBMS, test both **when metadata becomes visible** and **pool behavior**, rather than calling the setter once and trusting the server stored it.

### 5.1. Not Transaction Data

**`setClientInfo`** is not standardized as a transactional operation that rolls back like `INSERT`/`UPDATE`. Do not call **`connection.rollback()`** expecting request A's metadata to revert to defaults. Manage cleanup via `Connection` lifecycle instead.

### 5.2. Not a Replacement for Tracing

Client info belongs to **one `Connection`**. A single request may span multiple database connections, microservices, or background jobs. It does not automatically provide distributed tracing context, transaction spans, or security auditing. When end-to-end tracing is needed, use a proper tracing pipeline and attach only non-sensitive attributes to JDBC client info if supported by the driver.

## 6. SQLWarning, SQLClientInfoException, and ClientInfoStatus

### 6.1. Warning When a Name Is Unrecognized

JDBC requires drivers to generate a warning when a client info name being set is unrecognized. When needed, inspect the chain:

~~~java
// Illustrative snippet.
SQLWarning warning = connection.getWarnings();
while (warning != null) {
    System.err.println(
            "JDBC warning: " + warning.getSQLState()
                    + ", code=" + warning.getErrorCode());
    warning = warning.getNextWarning();
}
~~~

**Do not log secrets/values** in warning diagnostics. Once processed per policy, **`connection.clearWarnings()`** can be called, though do not clear warnings before observing code reads them.

### 6.2. Values Exceeding Maximum Length

When a value exceeds the limit, a driver may:

- **Truncate and generate a `SQLWarning`**.
- **Throw `SQLClientInfoException`**, since under the single-property setter contract the requested value was not set successfully.

Therefore an application should not assert that **every driver must throw** or **every driver must truncate**. Test both behaviors on the driver used in production.

### 6.3. SQLClientInfoException Adds failedProperties

**`SQLClientInfoException`** extends `SQLException` and provides:

~~~java
// Illustrative snippet inside catch (SQLClientInfoException e).
Map<String, ClientInfoStatus> reasons = e.getFailedProperties();
~~~

**`ClientInfoStatus`** defines four enum values:

| Value | Meaning |
| --- | --- |
| **`REASON_UNKNOWN`** | Unknown reason for rejection |
| **`REASON_UNKNOWN_PROPERTY`** | Property name not recognized by driver |
| **`REASON_VALUE_INVALID`** | Value is invalid |
| **`REASON_VALUE_TRUNCATED`** | Value is too long |

In diagnostics, read **`getFailedProperties()`**, SQLState, vendor error code, and the error chain. Do not rely solely on the exception message; do not guess a status when the driver provides no specific reason.

### 6.4. Bulk Updates May Not Be Atomic

**`setClientInfo(Properties)`** replaces the entire set. If setting one of several properties fails, JDBC allows some DBMSs to **have already applied some properties before throwing the exception**. Therefore, after a failure:

- Do not assume all values remain in their previous state.
- Do not assume no values were written.
- Read **`getFailedProperties()`** to identify rejected keys.
- If needed, read back state and restore within the scope owned by the application.
- If a pooled session risks metadata leakage and cannot be recovered, evict the physical connection using pool-supported mechanisms.
- Do not use `rollback` expecting to undo metadata.

A bulk client-info update is **not** an atomic SQL transaction under the JDBC contract.

## 7. Standalone Java 17+ Example: Connection Test Double

To run without a DB server, URL, or password, the example uses **`java.lang.reflect.Proxy`** to build a minimal test double for **`Connection`**, **`DatabaseMetaData`**, and **`ResultSet`**. It simulates several behaviors permitted by the JDBC spec.

**Clear distinction:** This is **not a real JDBC driver**. Values, warnings, `MAX_LEN`, and bulk application order are **deliberately simulated** for observability and testing. You must still run integration tests on a real JDBC driver before trusting behavior in production.

The program demonstrates:

1. Metadata advertises `ApplicationName` and `ClientUser`, each up to 16 characters.
2. Initial getter returns `null`.
3. Single-property setter sets `ApplicationName`.
4. Bulk setter with only `ClientUser` clears `ApplicationName`.
5. Single-key setter with `null` clears `ClientUser`.
6. An unknown property is simulated to generate a `SQLWarning`.
7. An oversized value throws `SQLClientInfoException` with `REASON_VALUE_TRUNCATED`.
8. A bulk update fails after applying one property, showing why atomicity must not be assumed.

### 7.1. File ClientInfoContractDemo.java

~~~java
import java.lang.reflect.Proxy;
import java.sql.ClientInfoStatus;
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.ResultSet;
import java.sql.SQLClientInfoException;
import java.sql.SQLException;
import java.sql.SQLFeatureNotSupportedException;
import java.sql.SQLWarning;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Properties;
import java.util.TreeSet;

public final class ClientInfoContractDemo {
    // SELF-CONTAINED TEST DOUBLE, NOT A REAL JDBC DRIVER/DATABASE.
    private static final Map<String, Integer> LIMITS =
            Map.of("ApplicationName", 16, "ClientUser", 16);

    public static void main(String[] args) throws SQLException {
        try (Connection connection = fakeConnection()) {
            try (ResultSet rs =
                    connection.getMetaData().getClientInfoProperties()) {
                List<String> properties = new ArrayList<>();
                while (rs.next()) {
                    properties.add(rs.getString("NAME") + ":"
                            + rs.getInt("MAX_LEN"));
                }
                System.out.println("supported=" + String.join(",", properties));
            }

            System.out.println("before=" +
                    connection.getClientInfo("ApplicationName"));
            connection.setClientInfo("ApplicationName", "orders-api");
            System.out.println("single=" +
                    connection.getClientInfo("ApplicationName"));

            Properties replacement = new Properties();
            replacement.setProperty("ClientUser", "batch-7");
            connection.setClientInfo(replacement);
            System.out.println("afterBulkApp=" +
                    connection.getClientInfo("ApplicationName"));
            System.out.println("afterBulkUser=" +
                    connection.getClientInfo("ClientUser"));
            System.out.println("allKeys=" +
                    new TreeSet<>(connection.getClientInfo().stringPropertyNames()));

            connection.setClientInfo("ClientUser", null);
            System.out.println("cleared=" + connection.getClientInfo("ClientUser"));

            connection.setClientInfo("UnknownKey", "value");
            System.out.println("unknownRead=" +
                    connection.getClientInfo("UnknownKey"));
            System.out.println("warning=" +
                    connection.getWarnings().getMessage());

            try {
                connection.setClientInfo(
                        "ApplicationName", "this-value-is-too-long");
                throw new AssertionError("Expected SQLClientInfoException");
            } catch (SQLClientInfoException e) {
                System.out.println("invalidReason="
                    + e.getFailedProperties().get("ApplicationName"));
            }

            Properties partial = new Properties();
            partial.setProperty("ApplicationName", "partial-ok");
            partial.setProperty("ClientUser", "value-too-long-for-our-demo");
            try {
                connection.setClientInfo(partial);
                throw new AssertionError("Expected bulk failure");
            } catch (SQLClientInfoException e) {
                System.out.println("bulkFailure="
                    + e.getFailedProperties().get("ClientUser"));
                System.out.println("partialApp="
                    + connection.getClientInfo("ApplicationName"));
            }
        }
    }

    private static Connection fakeConnection() {
        Map<String, String> values = new HashMap<>();
        SQLWarning[] warning = new SQLWarning[1];
        boolean[] closed = new boolean[1];
        return (Connection) Proxy.newProxyInstance(
                ClientInfoContractDemo.class.getClassLoader(),
                new Class<?>[] {Connection.class},
                (proxy, method, args) -> {
                    String name = method.getName();
                    if (name.equals("close")) {
                        closed[0] = true; return null;
                    }
                    if (name.equals("isClosed")) {
                        return closed[0];
                    }
                    if (name.equals("toString")) {
                        return "ClientInfoFakeConnection";
                    }
                    if (closed[0]) {
                        throw new SQLException("Connection closed");
                    }
                    if (name.equals("getMetaData")) {
                        return fakeMetaData();
                    }
                    if (name.equals("getClientInfo")) {
                        if (args == null || args.length == 0) {
                            Properties result = new Properties();
                            values.forEach(result::setProperty);
                            return result;
                        }
                        return values.get((String) args[0]);
                    }
                    if (name.equals("setClientInfo")) {
                        if (args.length == 2) {
                            setOne(values, warning,
                                    (String) args[0], (String) args[1]);
                        } else {
                            values.clear();
                            Properties props = (Properties) args[0];
                            for (String key : new TreeSet<>(
                                    props.stringPropertyNames())) {
                                setOne(values, warning, key,
                                        props.getProperty(key));
                            }
                        }
                        return null;
                    }
                    if (name.equals("getWarnings")) {
                        return warning[0];
                    }
                    if (name.equals("clearWarnings")) {
                        warning[0] = null; return null;
                    }
                    throw new SQLFeatureNotSupportedException(
                            "Fake does not implement " + name);
                });
    }

    private static void setOne(Map<String, String> values,
                               SQLWarning[] warning,
                               String key, String value)
            throws SQLClientInfoException {
        Integer maximum = LIMITS.get(key);
        if (maximum == null) {
            warning[0] = new SQLWarning("unknown property");
            return;
        }
        if (value != null && value.length() > maximum) {
            throw new SQLClientInfoException(
                    "Too long", Map.of(key,
                        ClientInfoStatus.REASON_VALUE_TRUNCATED));
        }
        if (value == null) {
            values.remove(key);
        } else {
            values.put(key, value);
        }
    }

    private static DatabaseMetaData fakeMetaData() {
        return (DatabaseMetaData) Proxy.newProxyInstance(
                ClientInfoContractDemo.class.getClassLoader(),
                new Class<?>[] {DatabaseMetaData.class},
                (proxy, method, args) -> {
                    if (method.getName().equals("getClientInfoProperties")) {
                        return fakePropertyRows();
                    }
                    throw new SQLFeatureNotSupportedException();
                });
    }

    private static ResultSet fakePropertyRows() {
        String[] names = {"ApplicationName", "ClientUser"};
        int[] pos = {-1};
        return (ResultSet) Proxy.newProxyInstance(
                ClientInfoContractDemo.class.getClassLoader(),
                new Class<?>[] {ResultSet.class},
                (proxy, method, args) -> {
                    switch (method.getName()) {
                        case "next":
                            return ++pos[0] < names.length;
                        case "getString":
                            String col = (String) args[0];
                            if ("NAME".equals(col)) return names[pos[0]];
                            if ("DEFAULT_VALUE".equals(col)) return null;
                            if ("DESCRIPTION".equals(col)) return "demo";
                            throw new SQLException("Unexpected column " + col);
                        case "getInt":
                            if ("MAX_LEN".equals((String) args[0])) return 16;
                            throw new SQLException("Unexpected int column");
                        case "close":
                            return null;
                        default:
                            throw new SQLFeatureNotSupportedException();
                    }
                });
    }
}
~~~

### 7.2. Compile and Run Commands

Run in the directory containing the file above, with **JDK 17 or higher**:

~~~bash
javac -encoding UTF-8 --release 17 ClientInfoContractDemo.java
java ClientInfoContractDemo
~~~

These commands are also valid in Windows PowerShell. The program requires no network, DBMS, driver library, URL, or credentials.

### 7.3. Exact Stdout

~~~text
supported=ApplicationName:16,ClientUser:16
before=null
single=orders-api
afterBulkApp=null
afterBulkUser=batch-7
allKeys=[ClientUser]
cleared=null
unknownRead=null
warning=unknown property
invalidReason=REASON_VALUE_TRUNCATED
bulkFailure=REASON_VALUE_TRUNCATED
partialApp=partial-ok
~~~

**Verified 12 lines of stdout** when compiled with **javac 24.0.2 --release 17** and run on OpenJDK 24.0.2. This is **the fake's output**, not guaranteed output from a real driver.

### 7.4. Reading the Test Results

- **supported=...**: fake metadata provides two names and a limit of 16.
- **before=null**: `ApplicationName` has no value yet.
- **single=orders-api**: single-key setter updates successfully.
- **afterBulkApp=null**: `setClientInfo(Properties)` replaces the entire set and clears absent keys.
- **afterBulkUser=batch-7**: keys present in `Properties` are set.
- **allKeys=[ClientUser]**: fake snapshot currently has one key set.
- **cleared=null**: `null` via the `String,String` overload clears the value.
- **unknownRead=null**: the fake does not store unknown keys.
- **warning=unknown property**: the fake explicitly produces a `SQLWarning`.
- **invalidReason=REASON_VALUE_TRUNCATED**: the fake simulates a driver choosing an exception when a value is too long.
- **bulkFailure=...**: the `ClientUser` key is rejected in a bulk update.
- **partialApp=partial-ok**: the fake applies the first key before failing on the second key; this illustrates **partial failure**, not a requirement that every driver applies keys in the same order.

### 7.5. Why Use a Dynamic Proxy?

**`Connection`** has many methods unrelated to the client info topic. Implementing all of `Connection` manually just to test two setters/getters would bloat the code. **`java.lang.reflect.Proxy`** is the current JDK mechanism to build a test double focused on the specific methods being tested.

The handler intentionally throws **`SQLFeatureNotSupportedException`** for all other methods. **Do not use this fake proxy as a production JDBC driver**, do not use it to prove networking/transactions/server monitoring, and do not feed real data into it.

## 8. When Using a Real Connection

In applications, `Connection` typically comes from a **`DataSource`** or pool. With a borrowed `Connection`, support can be checked and `ApplicationName` set following this pattern:

~~~java
// Illustrative snippet: dataSource pre-configured by the application.
try (Connection connection = dataSource.getConnection()) {
    boolean supportsApplicationName = false;
    try (ResultSet metadata =
            connection.getMetaData().getClientInfoProperties()) {
        while (metadata.next()) {
            if ("ApplicationName".equals(metadata.getString("NAME"))) {
                supportsApplicationName = true;
                break;
            }
        }
    }

    if (supportsApplicationName) {
        String prior = connection.getClientInfo("ApplicationName");
        try {
            connection.setClientInfo("ApplicationName", "orders-api");
            // Perform JDBC work on this exact connection.
        } finally {
            connection.setClientInfo("ApplicationName", prior);
        }
    }
}
~~~

**This is an illustrative snippet, not a standalone program**, because `dataSource` and business operations are supplied by the application. Production code must also handle: `MAX_LEN` length, warnings, `SQLClientInfoException`, reset failure, original failures being masked by exceptions from `finally`, and how the pool invalidates a connection when state cannot be cleaned.

If a property is unsupported, business logic should normally still execute without that extra metadata. Separate optional metadata tagging from SQL execution instead of accidentally skipping business work when `support=false`.

### 8.1. Use DataSource Instead of Hardcoding URLs/Passwords

Do not place users/passwords in example source code or command lines merely to demonstrate APIs. In real applications, **`DataSource`** should be configured with secret management, network security, and pool settings per deployment standards. Client info carries no credentials and provides no secrecy guarantees.

### 8.2. Checking Warnings/Exceptions After Setting

In addition to **`getClientInfo()`**, check **`getWarnings()`** if you need to know whether the driver warned about unsupported keys or truncation. On exceptions, inspect `failedProperties` and preserve the error chain. If metadata setup is optional, policy must decide whether such a failure is an operational warning or should fail the request; avoid silently ignoring every `SQLException` by default.

### 8.3. Drivers May Defer Updates

A client-info value may not appear immediately on server views until the `Connection` prepares/executes a statement. Testing that `getClientInfo` returns the expected value does not prove every DB-side monitoring tool sees the value at the same instant. Verify timing with your exact driver/server in an integration environment.

## 9. Connection Pooling and Cleanup Responsibilities

Example of two consecutive requests:

~~~text
Pool holds physical session P1
    │
    ├─ Request A: setClientInfo("ClientUser", "request-A")
    │             executes SQL
    │             returns Connection handle
    │
    └─ Request B: borrows session P1 again
                  may see stale metadata if not reset
~~~

**`Connection.close()` in a pool usually returns the handle to the pool**, not necessarily closing the physical session immediately. There is no universal guarantee that a pool automatically resets every client-info property; check the pool/driver contract.

To avoid attribution leaks:

1. Clearly distinguish **application-level** keys (rarely changed) from **request-level** keys.
2. On borrowing a `Connection`, set request metadata if supported.
3. When work finishes, restore/clear the keys owned by the request.
4. Put cleanup inside **`finally`**, even when SQL fails.
5. If restoring fails, log appropriately and **evict/invalidate** the connection via pool API when dirty session state is risked.
6. Test two consecutive borrows, not just a single successful request.
7. Do not assume **`rollback`** or **`close()`** resets client-info metadata.
8. Avoid **`setClientInfo(new Properties())`** if doing so erases keys managed by the pool or monitoring components.

**Beware of exceptions in `finally`:** if business SQL threw a `SQLException` and cleanup throws `SQLClientInfoException`, the cleanup exception can mask the original error unless code explicitly preserves/suppresses it properly. For critical systems, use a scope helper or pool hook with a policy that preserves the primary failure.

### 9.1. Do Not Attach Sensitive User Data to Client Info

`ClientUser` is self-reported metadata that can show up in DB administration views. Never attach emails, phone numbers, JWTs, passwords, session tokens, PII, or query payloads to properties. A vetted job/tracing identifier may be more suitable, subject to retention/access controls.

### 9.2. Do Not Use Metadata for Security Decisions

A session with `ClientUser=alice` does not prove Alice was authenticated by the application. Database privileges remain bound to DB accounts/roles; business authorization is performed by the system. Never use a client-settable string to grant privileges or bill accounts without an independent authentication source.

## 10. Common Errors

| Symptom | Cause | Resolution |
| --- | --- | --- |
| `getClientInfo("ApplicationName")` returns `null` | Unset property, no default, or unsupported | Query metadata; do not rely on `null` to infer support |
| `setClientInfo` throws no error yet server does not show it | Driver deferral or driver-specific behavior | Test monitoring timing, warnings, and docs |
| Bulk setter wipes existing keys | `Properties` overload replaces the whole set | Use `String,String` setter when changing one key |
| Bulk failure leaves different state | Partial update was already applied | Read back and restore/evict depending on pool |
| Unknown property does not throw | Driver created a `SQLWarning` | Read `getWarnings`, verify `NAME` support |
| Overly long value gets truncated | Driver chose truncate + warning | Check `MAX_LEN`, warnings, and readback |
| `SQLClientInfoException` | Property rejected or connection/DB error | Check `getFailedProperties`, SQLState, vendor code |
| `ClientUser` set yet SQL permissions unchanged | Client info is not authorization | Use authentication/roles/grants |
| Metadata remains on session after rollback | Client info is not transaction state | Reset explicitly in lifecycle |
| Request B sees A's `ClientUser` | Pool reused unreset session | Clean up in `finally`, test borrow/return |
| `ApplicationName` missing on vendor B | Property set is vendor-dependent | Discover via `DatabaseMetaData` |
| Unicode unexpectedly truncated | Driver measures limit differently from Java `length` | Test against vendor docs and encoding |
| DB logs contain tokens/user identifiers | Sensitive data sent as metadata | Never pass secrets/PII via client info |
| `getClientInfo()` omits supported names | Unset/default values or `Properties` representation | Use `DatabaseMetaData` for names, getter for current values |
| Cannot set after `close` | Connection is closed | Manage proper scope; do not use handle after close |

### 10.1. Debugging Workflow

1. Record non-sensitive environment metadata: **driver version, DBMS version, pool version**.
2. Use **`getClientInfoProperties()`** to list `NAME`/`MAX_LEN`/`DEFAULT_VALUE`/`DESCRIPTION`.
3. Check spelling/casing of property names, limits, and validation rules.
4. Set keys with the right overload; if modifying a single key, do not use bulk `Properties`.
5. Read getters and the `SQLWarning` chain.
6. On exception, inspect `failedProperties`, SQLState, and vendor code.
7. On bulk failure, do not treat state as rolled back.
8. If server monitoring differs, test prepare/execute timing.
9. When using a pool, test borrowed connections before and after cleanup.
10. Cross-check specific JDBC driver documentation; do not infer vendor behavior from the test double.

## 11. Integration Testing with a Real Database

**A test double does not replace integration testing.** A minimal matrix:

| Scenario | What to verify |
| --- | --- |
| Read metadata | Which keys the driver supports, their `MAX_LEN`/defaults/descriptions |
| `ApplicationName` | Whether set/get succeeds, null/empty cases |
| Unsupported key | Warning and behavior when a name is unrecognized |
| Value exceeding limit | Truncate + warning or `SQLClientInfoException` |
| Unicode values | How the driver counts limits and handles encoding |
| Bulk replacement | Whether absent keys are cleared per contract |
| Bulk partial failure | Readback and recovery strategy |
| Server monitoring | Which session view shows metadata; after which operation it appears |
| Commit/rollback | Do not assume metadata is undone |
| Pool reuse | Request A does not corrupt Request B's metadata |
| Closed connection | Setter/getter errors per contract |
| Reconnect/failover | Whether driver/pool re-applies metadata |
| Logging/privacy | No credentials/PII in DB monitoring/logs |

Whenever upgrading the JDBC driver or DBMS, re-run these integration tests because supported names, lengths, and server propagation timing can change.

### 11.1. Testing Pool Reuse

Borrow Connection A, attach test metadata, and execute a non-mutating SQL query; return it to the pool. Borrow Connection B under controlled session reuse conditions; verify metadata did not leak from A to B. Repeat when SQL throws an error and when metadata reset fails.

Do not run tests using real secrets/users or on unauthorized production databases.

### 11.2. Managing Observability

When using client info for diagnostics, record events such as:

- Which property was set/reset.
- Whether the driver supported that property.
- Warning/error codes, without sensitive values.
- Association with the designed `Connection`/borrow scope.
- Driver/DBMS versions and timestamps where appropriate.

Never turn client info into an event log store or trusted audit trail. It is only session metadata that can be overwritten and lacks equivalent security guarantees.

## 12. Exercises

1. Replace `ApplicationName` in the test program with a value longer than 16 characters; predict the status in `SQLClientInfoException`.
2. After setting `ApplicationName`, call **`setClientInfo("ClientUser", "job-42")`** instead of the bulk setter; verify whether `ApplicationName` remains.
3. Call **`setClientInfo(new Properties())`** then read `getClientInfo()` and `getClientInfo("ApplicationName")` in the test double.
4. Add **`ClientHostname`** to `LIMITS` and fake metadata, and verify the `ResultSet` is sorted by `NAME`.
5. Modify the fake implementation to **truncate + `SQLWarning`** instead of throwing on oversized values, and compare valid behaviors.
6. Simulate `REASON_VALUE_INVALID` for a rejected value and design a way to report key/reason without logging secret contents.
7. Build a bulk-failure test where one key is written before the failure occurs; write appropriate restoration logic.
8. Write a helper that reads metadata and returns an immutable `Map` of property name to max length; verify the `ResultSet` is closed.
9. In a DB test with a real driver, verify whether database monitoring reflects metadata immediately when `setClientInfo` produces no warning, or only after SQL prepare/execute.
10. Design a connection pool borrow/return test ensuring request B never sees request A's `ClientUser`.
11. Explain why `ClientUser=admin` does not change DB privileges.
12. Create a logging policy: log only property name, status, SQLState, and reason; never log values or tokens.

## 13. Pre-Production Checklist

- [ ] Client info is used only for **accounting/diagnostics/debugging**, not authorization.
- [ ] Driver support for keys is checked via **`DatabaseMetaData.getClientInfoProperties`**.
- [ ] Read **`NAME`/`MAX_LEN`/`DEFAULT_VALUE`/`DESCRIPTION`** and validate per driver.
- [ ] Do not assume `ApplicationName`/`ClientUser`/`ClientHostname` are always available.
- [ ] Never send secrets, tokens, user PII, or sensitive data.
- [ ] When updating a single key, use the `String,String` setter.
- [ ] When using `Properties`, understand it is a **full replacement**, not a merge.
- [ ] `null` clears one key; empty `Properties` clears the metadata set.
- [ ] Inspect warning chains and `SQLClientInfoException.getFailedProperties()`.
- [ ] Do not assume bulk updates are atomic or that rollback restores client info.
- [ ] Account for driver/server defer-to-next-statement behavior.
- [ ] Manage lifecycle/pooling; reset or restore used metadata.
- [ ] When reset fails, do not return potentially dirty sessions to the pool.
- [ ] Every `ResultSet`/`Connection` is properly scoped and closed via try-with-resources.
- [ ] Integration tests have run against the actual driver/DBMS/pool.
- [ ] Versioning and diagnostics rules are in place in case driver behavior changes.

## Conclusion

**`Connection.setClientInfo`/`getClientInfo`** is the standard API for setting and reading **client metadata** on a JDBC `Connection`. Supported property sets vary across drivers; always query **`DatabaseMetaData.getClientInfoProperties()`**. The **`String,String`** setter modifies one key and accepts `null` to clear it, whereas the **`Properties`** setter **replaces the entire set** and can fail partially.

Inspect **`SQLWarning`** and **`SQLClientInfoException.getFailedProperties()`** when needed, manage cleanup for connection pools, and never mistake client info for authentication, transaction state, or distributed tracing. Simulations help understand the API, yet only **integration tests on a real driver/server** determine how a property is supported, stored, and observed.

**Current official JDK documentation:**

- [Connection — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/Connection.html)
- [DatabaseMetaData — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/DatabaseMetaData.html)
- [SQLClientInfoException — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLClientInfoException.html)
- [ClientInfoStatus — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/ClientInfoStatus.html)
- [SQLWarning — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLWarning.html)
- [Connection — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/Connection.html)
