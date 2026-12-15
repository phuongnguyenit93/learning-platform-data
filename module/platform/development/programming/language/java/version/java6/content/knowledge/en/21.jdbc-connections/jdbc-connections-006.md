# SQLClientInfoException and Unaccepted Configuration Properties in JDBC (Java 17+)

## 1. Real-World Problem: JDBC Driver Rejects a Client-Info Property

When opening a database connection with JDBC, an application may want to attach **client-describing metadata** to the session: application name, user on whose behalf the work runs, hostname, etc. Some JDBC drivers can forward this metadata into session registers, session parameters, or diagnostic locations on the database server, helping DBAs observe and distinguish query origins.

JDBC defines two overloads:

```java
connection.setClientInfo("ApplicationName", "billing-worker");

Properties values = new Properties();
values.setProperty("ApplicationName", "billing-worker");
connection.setClientInfo(values);
```

This is a **snippet** inside a method that already has `java.sql.Connection connection` and imports `java.util.Properties`. **This is not how you configure a JDBC URL, username/password, timeout, transaction isolation, or SQL session security.** `setClientInfo` is for metadata/diagnostics; it is not allowed to arbitrarily alter connection semantics beyond storing client information under the JDBC contract.

**Not every driver supports every client-info name.** A driver may reject unrecognized names, invalid values, or values exceeding limits. When setting one or more client-info properties fails, JDBC provides a dedicated exception:

- **`java.sql.SQLClientInfoException`** — subclass of `SQLException`.
- **`SQLClientInfoException.getFailedProperties()`** — returns a map of failed property names to `ClientInfoStatus` reason codes.
- **`DatabaseMetaData.getClientInfoProperties()`** — helps inspect the names, length limits, and descriptions advertised by the driver.

This lesson focuses on how to **understand, prevent, diagnose, handle, and test** this error in Java 17+; do not assume any property is supported by every DBMS.

> Terminology note: the prompt says "unaccepted configuration properties". In JDBC, client-info is **connection-descriptive information for accounting, diagnostics, and debugging**; if you need to configure connection behavior, use APIs like `setAutoCommit`, `setReadOnly`, `setTransactionIsolation`, `setSchema`, or valid driver configuration instead of stuffing them into `setClientInfo`.

## 2. What Is JDBC Client Information Used For?

The **standard names listed by JDBC** are:

| Client-info name | Meaning | Required for drivers to support? |
| --- | --- | --- |
| `ApplicationName` | Name of the application currently using the connection. | **No.** |
| `ClientUser` | Name of the user on whose behalf the application is performing work; may differ from the DB login user. | **No.** |
| `ClientHostname` | Hostname where the application is running. | **No.** |

When a driver has a property matching these standard semantics, the specification encourages using the exact standard name. Drivers are still **not forced** to implement all three names. Some drivers also support vendor-specific names; check driver documentation and actual metadata.

**Avoid confusion:**
- `ClientUser` does not change the DB login identity or SQL permissions.
- `ClientHostname` is metadata, not a network-origin verification mechanism.
- `ApplicationName` can name a connection displayed in monitoring tools, but does not modify connection pool mechanics, SQL logging levels, or timeouts.
- A JDBC driver may **defer** pushing client-info values to the database server until a statement is prepared or executed for performance reasons.

### 2.1. Two Overloads of Connection.setClientInfo

```java
void setClientInfo(String name, String value)
        throws SQLClientInfoException;

void setClientInfo(Properties properties)
        throws SQLClientInfoException;
```

These are **illustrative API signatures**, not a standalone Java program.

**Single-property overload:**
- Attempts to set the property named `name` to `value`.
- If `value == null`, requests **clearing the current value of that property**.
- Can throw `SQLClientInfoException` if the driver/server reports an error, including a closed connection.
- Unrecognized name: the driver is required to generate a `SQLWarning`; exact error/truncation behavior depends on the driver and JDBC contract.

**`Properties` overload:**
- **Replaces the entire current set of client-info properties** with the passed set.
- Previously set properties that **do not appear** in the new `Properties` are cleared.
- Passing an **empty `Properties` requests clearing all** existing client-info properties.
- If one or more properties fail to be set, throws `SQLClientInfoException`.
- **There is no guarantee all properties are set atomically.** Some databases may have already applied several properties before an error occurs, so **client-info state after an exception is indeterminate**.

This point matters: do not treat `setClientInfo(Properties)` as a function that "merely merges a few changes". It can wipe existing metadata on the connection if you pass a list omitting earlier fields.

## 3. What Is SQLClientInfoException?

Class declaration:

```java
public class SQLClientInfoException extends SQLException
```

This is the JDK class signature, not user-defined source.

Because it is a subclass of `SQLException`, standard JDBC error methods remain available:
- `getMessage()`: error description.
- `getSQLState()`: driver-supplied SQLState, may be null.
- `getErrorCode()`: vendor-specific code, may be 0.
- `getCause()`: underlying cause if present.
- `getNextException()`: additional `SQLException`s in the chain, if set by the driver.
- `getFailedProperties()`: **data specific** to `SQLClientInfoException`, indicating which properties failed.

**Core detail:** `getFailedProperties()` returns type:

```java
Map<String, ClientInfoStatus>
```

- **Key:** name of the client-info property that could not be set.
- **Value:** failure reason from the `java.sql.ClientInfoStatus` enum.
- This map **does not contain the rejected property values**. Do not try to infer values from error codes.
- An exception constructed via a no-map constructor may return `null` for the failed-properties map; diagnostic code must therefore check for null.

### 3.1. Four ClientInfoStatus Values Still Applicable in Java 17+

| `ClientInfoStatus` code | Official meaning | How to react |
| --- | --- | --- |
| `REASON_UNKNOWN_PROPERTY` | Property name not recognized by the driver. | Check supported names via `DatabaseMetaData` and driver docs; remove or switch to a valid name. |
| `REASON_VALUE_INVALID` | Supplied value is invalid. | Check driver format/character/constraint rules; do not guess fixes blindly. |
| `REASON_VALUE_TRUNCATED` | Value is too large for the property limit. | Check `MAX_LEN`; pick a valid shorter value and retry in a controlled manner. |
| `REASON_UNKNOWN` | Could not be set for an unknown reason. | Inspect `SQLState`, vendor code, exception chain, driver/server logs, and connection health. |

**Do not confuse `ClientInfoStatus` with `SQLState`:**
- `ClientInfoStatus` has four enumerated reasons **per property**.
- `SQLState` is the exception-level SQL/JDBC error status supplied by the driver/server.
- The two mechanisms complement each other and **cannot replace one another**.

### 3.2. "REASON_VALUE_TRUNCATED" Does Not Mean the Value Was Saved

With `setClientInfo(String,String)`, if a value exceeds the maximum length, JDBC allows the driver to either **truncate and generate a warning** or **throw `SQLClientInfoException`**. If the driver **throws an exception**, the requested value **was not set** per this overload's contract.

Therefore:
- `REASON_VALUE_TRUNCATED` in the failed map signals that **the value was too long**, not confirmation that a shortened version was stored.
- If a driver only generates a `SQLWarning` on truncation, the call may return without throwing, yet the actual value may be shortened; a warning-check and readback policy is needed.
- Do not automatically truncate important values just to "get through"; weigh meaning, consistency, and monitoring system metadata.

## 4. Why Can Partial Failure Occur?

Suppose an application tries to set:

```java
Properties requested = new Properties();
requested.setProperty("ApplicationName", "batch-worker");
requested.setProperty("UnknownTag", "blue");
connection.setClientInfo(requested);
```

This is a **snippet**, not an example with a fixed outcome across all drivers. Driver A might accept `ApplicationName` yet not know `UnknownTag`; Driver B might support neither or reject them differently.

Scenarios:
1. **No error:** the driver may accept the request and store metadata per its policy.
2. **Warning:** the driver does not recognize a name or truncates a value per JDBC behavior; check the warning chain and results if supported.
3. **`SQLClientInfoException`:** one or more properties could not be set; inspect the failed map.
4. **Partial failure during bulk set:** some properties were stored before the exception, others were not. There is no guarantee of **transactional atomicity**.
5. **Closed connection or server error:** `SQLClientInfoException` may be thrown even when names/values are valid.

**Operational conclusion:** After `setClientInfo(Properties)` throws an exception, never assume:
- All values rolled back.
- All values failed.
- Keys **absent** from `getFailedProperties()` were definitely applied and are immediately readable.

You must consult metadata/driver docs and, if possible, **read back with `getClientInfo`**, understanding that values may be deferred when sent to the server.

## 5. Checking Supported Properties via DatabaseMetaData

A compliant JDBC driver can advertise client-info properties via:

```java
DatabaseMetaData meta = connection.getMetaData();

try (ResultSet rs = meta.getClientInfoProperties()) {
    while (rs.next()) {
        String name = rs.getString("NAME");
        int maximum = rs.getInt("MAX_LEN");
        String defaultValue = rs.getString("DEFAULT_VALUE");
        String description = rs.getString("DESCRIPTION");
    }
}
```

This is a **snippet** inside a method with `Connection connection` and imports `java.sql.DatabaseMetaData`, `java.sql.ResultSet`. Variables are read and unused in the snippet to illustrate metadata columns; in production use them to drive validation and policy while avoiding logging sensitive values.

The `ResultSet` result has standard columns:

| Column | Returned JDBC type | Meaning |
| --- | --- | --- |
| `NAME` | `String` | Client-info property name supported by the driver. |
| `MAX_LEN` | `int` | Maximum value length per driver metadata. |
| `DEFAULT_VALUE` | `String` | Default value if present. |
| `DESCRIPTION` | `String` | Property description, typically noting where it is stored. |

JDBC specifies the result set is ordered by `NAME`. If no properties are supported, the driver may return an **empty `ResultSet`**. If the driver/server cannot retrieve metadata, `getClientInfoProperties()` may throw `SQLException`.

**Note on `rs.getInt("MAX_LEN")`:** call `rs.wasNull()` if you need to distinguish SQL NULL from `0`. Do not assume `0` or null always means "unlimited"; read the driver docs. Java `String.length()` counts UTF-16 code units; if the driver enforces limits in bytes/Unicode differently, follow the driver's contract.

**Standard names are suggestions, not a mandatory list:** `ApplicationName`, `ClientUser`, and `ClientHostname` may be absent from metadata if the driver does not support them. Do not hardcode names expecting PostgreSQL, MySQL, SQL Server, Oracle, H2, etc. to behave identically.

## 6. Standalone Java 17+ Example: Creating and Reading SQLClientInfoException

The first example **needs no database and no JDBC driver outside the JDK**. We simulate two rejected properties using the official `SQLClientInfoException` constructor, then print error info and status codes.

**Important:** this exercise illustrates **how to read the exception**, **not output from a real JDBC driver**. Code `HY000` and vendor code `24` are chosen synthetically, not mandatory codes for every DB.

Create **`ClientInfoExceptionDemo.java`**:

```java
import java.sql.ClientInfoStatus;
import java.sql.SQLClientInfoException;
import java.sql.SQLException;
import java.util.LinkedHashMap;
import java.util.Map;

public class ClientInfoExceptionDemo {

    public static void main(String[] args) {
        Map<String, ClientInfoStatus> failed = new LinkedHashMap<>();

        failed.put("UnknownTag",
                ClientInfoStatus.REASON_UNKNOWN_PROPERTY);
        failed.put("ApplicationName",
                ClientInfoStatus.REASON_VALUE_TRUNCATED);

        SQLClientInfoException ex = new SQLClientInfoException(
                "Client info rejected",
                "HY000",
                24,
                failed);

        System.out.println("type=" + ex.getClass().getSimpleName());
        System.out.println("sqlState=" + ex.getSQLState());
        System.out.println("vendorCode=" + ex.getErrorCode());
        System.out.println("isSQLException=" + (ex instanceof SQLException));

        ex.getFailedProperties().forEach((name, status) ->
                System.out.println(name + "=" + status));
    }
}
```

### 6.1. Compile and Run

In a terminal using JDK 17 or higher:

```bash
javac -encoding UTF-8 ClientInfoExceptionDemo.java
java ClientInfoExceptionDemo
```

**Exact stdout** compiled/run and verified on JDK:

```text
type=SQLClientInfoException
sqlState=HY000
vendorCode=24
isSQLException=true
UnknownTag=REASON_UNKNOWN_PROPERTY
ApplicationName=REASON_VALUE_TRUNCATED
```

**Explanation:**
1. `LinkedHashMap` preserves insertion order so the two property lines appear deterministically.
2. `SQLClientInfoException` extends `SQLException`, so `isSQLException=true`.
3. `getSQLState()` returns `"HY000"` that **we passed** to the constructor, not guessed by the JDK.
4. `getErrorCode()` returns `24`, also passed to the constructor.
5. `getFailedProperties()` holds **property names and enum statuses**. No actual property values are included; use the map as a diagnostic source without logging sensitive data.

Because it constructs the exception directly, this test always runs with only the JDK. It does not test whether a specific DB supports `ApplicationName`; the next section shows a program connecting to a real database.

## 7. Integration Example with a Real JDBC Driver: metadata → set → catch → readback

The next program **compiles with Java 17+ without external libraries outside the JDK**, because it imports only `java.sql`. To actually connect, runtime **must have a compatible JDBC driver** and a running database. It reads the JDBC URL from an argument and user/password from the environment (if needed), then:

1. Fetches `DatabaseMetaData.getClientInfoProperties()`.
2. Prints property **names** and maximum lengths advertised by the driver.
3. **Only attempts `ApplicationName` if the driver advertises that name**.
4. Catches `SQLClientInfoException` and prints the reason code for each failed property.
5. Reads `getClientInfo("ApplicationName")` to inspect the value currently reported by the driver.

Do not label it "succeeded" merely because `setClientInfo` returned normally; observe warnings/readback according to driver policy.

### 7.1. File JdbcClientInfoInspector.java

```java
import java.sql.ClientInfoStatus;
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.ResultSet;
import java.sql.SQLClientInfoException;
import java.sql.SQLException;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Properties;

public class JdbcClientInfoInspector {

    public static void main(String[] args) throws SQLException {
        if (args.length != 1) {
            System.err.println(
                    "Usage: java JdbcClientInfoInspector <jdbc-url>");
            return;
        }

        Properties login = new Properties();

        String user = System.getenv("DB_USER");
        String password = System.getenv("DB_PASSWORD");

        if (user != null) {
            login.setProperty("user", user);
        }
        if (password != null) {
            login.setProperty("password", password);
        }

        try (Connection connection =
                     DriverManager.getConnection(args[0], login)) {

            Map<String, Integer> available = new LinkedHashMap<>();

            try (ResultSet rs = connection.getMetaData()
                    .getClientInfoProperties()) {

                while (rs.next()) {
                    String name = rs.getString("NAME");
                    int maxLen = rs.getInt("MAX_LEN");

                    available.put(name, maxLen);
                    System.out.println(
                            "supported=" + name + ",maxLen=" + maxLen);
                }
            }

            if (!available.containsKey("ApplicationName")) {
                System.out.println(
                        "ApplicationName not advertised; skipping");
                return;
            }

            String requested = "JdbcClientInfoInspector";

            try {
                connection.setClientInfo("ApplicationName", requested);
                System.out.println("setClientInfo returned normally");
            } catch (SQLClientInfoException e) {
                System.out.println(
                        "setClientInfo failed; state=" + e.getSQLState());

                Map<String, ClientInfoStatus> failures =
                        e.getFailedProperties();

                if (failures == null || failures.isEmpty()) {
                    System.out.println(
                            "No per-property failure details");
                } else {
                    failures.forEach((key, status) ->
                            System.out.println(
                                    "failedProperty=" + key
                                    + ",reason=" + status));
                }
            }

            String stored =
                    connection.getClientInfo("ApplicationName");

            System.out.println(
                    "readbackMatches=" + requested.equals(stored));
        }
    }
}
```

### 7.2. Compile and Run with Your Driver

Compile with JDK only:

```bash
javac -encoding UTF-8 JdbcClientInfoInspector.java
```

At runtime, put the corresponding JDBC driver on the classpath. Use a JDBC URL **without embedded passwords**, supplying credentials from a managed source in your test environment. Example command for Linux/macOS once `JDBC_URL` is configured:

```bash
java -cp ".:driver.jar" JdbcClientInfoInspector "$JDBC_URL"
```

In PowerShell, the classpath and environment variable syntax is:

```powershell
java -cp '.;driver.jar' JdbcClientInfoInspector $env:JDBC_URL
```

`driver.jar` here is a **placeholder filename for your project's real driver JAR**; use the exact name and vendor JDBC URL. If using Maven/Gradle, the driver dependency may already be on the runtime classpath, so run through your project's launcher.

**No fixed stdout is published for this integration program.** Metadata results, supported property lists, `MAX_LEN` numbers, whether `ApplicationName` exists, how warnings are handled, and readback all vary by JDBC driver, DBMS, version, and server configuration.

**Security note:** reading `DB_USER`/`DB_PASSWORD` from the environment is only to simplify testing. Environment variables are not an absolute secret vault; in production, prefer a secret manager/credential provider and datasource configuration per organization policy. Avoid placing passwords in URLs, process arguments, logs, or source code.

### 7.3. Why Does the Program Not Automatically Try Unlisted Property Names?

If the driver does not advertise `ApplicationName`, blindly trying to set it may produce warnings/exceptions or unexpected behavior. The example chooses a **safe skip**. If vendor docs confirm a capability omitted from metadata, treat that as a dedicated integration test case rather than generalizing "all drivers support it".

**Why is `readbackMatches=false` inconclusive?** A driver may have specific readback semantics, write deferredly, or not immediately return the exact requested string. `getClientInfo("ApplicationName")` returning `null` can also mean the property is unsupported or currently unset. Cross-check vendor docs and server-side diagnostics when a product truly depends on this info.

## 8. Catching the Exception Safely in Production Applications

Recommended pattern for setting a non-essential property:

```java
try {
    connection.setClientInfo("ApplicationName", "order-service");

} catch (SQLClientInfoException e) {
    Map<String, ClientInfoStatus> failed =
            e.getFailedProperties();

    if (failed == null || failed.isEmpty()) {
        logger.warn("JDBC client info not accepted; SQLState={}",
                e.getSQLState());
    } else {
        failed.forEach((name, reason) ->
                logger.warn(
                        "JDBC client info rejected; name={}, reason={}",
                        name, reason));
    }
}
```

This is a **snippet**, not a standalone program: `logger` is the application framework's logger and `connection` is already open; imports for `java.sql.SQLClientInfoException`, `java.sql.ClientInfoStatus`, and `java.util.Map` are needed. Log only **name/status**, not the value. In production, vendor code and exception cause may be added **after reviewing content safety**, since exception messages or vendor chains sometimes contain connection details.

If the application **requires** metadata to be present (e.g., mandatory auditing), treating this as a warning and continuing is not always valid: fail setup or switch to another supported tagging/observability mechanism. Policy determines severity based on business needs, but never swallow the exception without an appropriate log/metric.

### 8.1. Order Catch Blocks Properly

`SQLClientInfoException` **is a `SQLException`**. If the same try block contains other JDBC operations requiring separate handling, put the subclass catch first:

```java
try {
    connection.setClientInfo("ApplicationName", "batch-worker");
    connection.getMetaData();
} catch (SQLClientInfoException e) {
    // Client info error: inspect getFailedProperties().
} catch (SQLException e) {
    // Other JDBC error: connection/metadata/driver...
}
```

This is a snippet. Putting `catch (SQLException e)` first makes the subsequent `SQLClientInfoException` block unreachable, causing a Java compile error.

### 8.2. Never Assume the Failed Map Is Non-Null

Some `SQLClientInfoException` constructors allow omitting the failed map; for example, `new SQLClientInfoException()`. For general diagnostic code, handle:
- `failed == null`: no detailed map available.
- `failed.isEmpty()`: no detailed entries.
- Map has entries: iterate `Map.Entry<String,ClientInfoStatus>`.

**Do not treat a null or empty map as proof all properties were stored.** An exception occurred, so inspect SQLState, vendor code, and driver behavior as well.

## 9. SQLWarning When the Driver Does Not Throw

`Connection.setClientInfo` has cases where the API permits or requires the driver to generate a **`SQLWarning`**:
- Unrecognized property name.
- Oversized value where the driver chooses to **truncate** and warn instead of throwing `SQLClientInfoException`.

Pattern for reading the warning chain:

```java
SQLWarning warning = connection.getWarnings();

while (warning != null) {
    System.out.println("warningState=" + warning.getSQLState());
    warning = warning.getNextWarning();
}
```

This is a snippet inside a method with `connection` and importing `java.sql.SQLWarning`; output is not fixed. `getWarnings()` can return `null`. In systems needing diagnostics, log only safe metadata; warning messages can contain sensitive data and must be sanitized.

**Note:** warning chains on a connection may hold warnings from earlier operations. Do not attribute every warning you read to the latest `setClientInfo` call without controlling when warnings arose. Only call `clearWarnings()` when application policy permits, rather than wiping information needed by another component.

## 10. Bulk Set: Non-Atomic and Not a Merge

An often-overlooked distinction:

```java
Properties requested = new Properties();
requested.setProperty("ApplicationName", "import-job");
requested.setProperty("ClientUser", "service-account");
connection.setClientInfo(requested);
```

**No transactional/atomic guarantee.** If `ClientUser` is unsupported, a driver may have already set `ApplicationName` before throwing. By contract, the overall client info state can be indeterminate after an exception.

**Not a partial patch.** Calling `setClientInfo(Properties)` **replaces the existing set** with the passed properties. If the connection previously had `ClientHostname` and you omit it, that property can be cleared. This matters when multiple libraries share one connection.

To change one property without touching others, use the overload:

```java
connection.setClientInfo("ApplicationName", "import-job");
```

This is only API selection guidance; even the single-property overload can still be rejected by the driver.

**Regarding transaction rollback:** do not assume `rollback()` restores client-info metadata to its prior state. Client info is connection/session diagnostic data, not table data guaranteed transactionally across bulk updates. Consult the driver/server contract if the application expects rollback semantics.

## 11. Connection Pooling: Watch Out for Metadata Leaking Between Requests

In a multi-tenant service, many requests may **borrow the same physical connection** from a connection pool over time. If request A sets `ApplicationName`/`ClientUser` and returns the connection to the pool without resetting, request B may observe stale metadata or inaccurate server-side session tags, depending on pool/driver behavior.

Design requirements:
1. Determine whether client-info is **connection-scoped** or reset when the pool recycles connections.
2. For stable shared metadata like service name, attach it during connection initialization managed by the pool/datasource.
3. For per-request/tenant metadata, follow an explicit set/reset procedure and **never put sensitive data** into client info.
4. When resetting one property, the `setClientInfo(name, null)` overload requests clearing the value, though exceptions on reset must still be handled.
5. Do not call `setClientInfo(new Properties())` casually because it clears **all** existing client info, potentially wiping metadata managed by the pool or another framework.
6. Check pool and driver documentation: never assume the pool automatically resets client-info unless explicitly guaranteed.
7. Test with borrow-return-borrow sequences to verify no stale state lingers.

**Client-info is not user authentication/authorization.** Setting `ClientUser="alice"` does not make the database execute with Alice's privileges. Never use this property in place of role-based access control, session authorization, or true auditing.

## 12. When to Continue, When to Stop?

Depending on application type:

| Situation | Handling direction |
| --- | --- |
| `ApplicationName` only helps DBAs identify the service | Can continue the query and log warning/metric if rejected, provided monitoring policy allows. |
| Client-info is a mandatory audit requirement | Fail connection initialization or use a DB-guaranteed tagging mechanism; do not silently proceed. |
| Bulk set partially fails | Inspect `getFailedProperties`, metadata, then read back/check server if needed; do not assume full rollback. |
| Unknown name | Remove/rename per metadata/driver docs; do not retry infinitely with the same name. |
| Invalid value | Validate input per contract; avoid mutating values in ways that lose meaning. |
| Value too long | Determine `MAX_LEN`/vendor constraints; intentionally shorten the value and perform bounded retry. |
| Driver/server I/O error or closed connection | Evaluate connection health and pool lifecycle; do not treat it as merely a wrong property name. |
| Property absent from metadata | Safely skip, fall back in observability, or run controlled vendor-specific tests. |

**Do not retry every `SQLClientInfoException` unconditionally.** For unknown names or invalid values, retrying identically solves nothing and creates log noise plus unnecessary load. For transient connection/server errors, retry logic must follow the application's connection management and idempotency strategy.

## 13. Common Technical Misconceptions

| Misconception | Reality |
| --- | --- |
| "`ApplicationName` is always supported by JDBC drivers." | It is a recommended standard name, **not mandatory**. |
| "`setClientInfo` is how you switch the JDBC login user." | It is only metadata, not authentication/impersonation. |
| "The bulk setter appends two keys." | The bulk setter **replaces the entire set**; omitted keys are cleared. |
| "Seeing `SQLClientInfoException` means every property failed." | Some may have been set partially because DBs are non-atomic. |
| "If name X is missing from the failed map, X definitely succeeded." | Insufficient basis; overall state after a bulk error may be indeterminate. |
| "`REASON_VALUE_TRUNCATED` means a shortened value was saved." | In an exception, it explains why the value was too large and not set under that overload. |
| "`SQLState` and `ClientInfoStatus` are the same." | `SQLState` belongs to the exception; `ClientInfoStatus` belongs to each failed property. |
| "`getClientInfo(name) == null` always means the key is invalid." | It may be unsupported, unset, or have no default. |
| "No need to check warnings if there was no exception." | The driver may warn about unknown names/truncation. |
| "`getClientInfoProperties()` lists all JDBC URL properties." | It describes **client-info properties**, not all driver configuration properties. |
| "`setClientInfo(Properties)` works like a transactional update." | Not guaranteed atomic; rollback is unlikely to restore client info. |
| "`ClientInfo` is always sent to the server immediately." | Drivers may defer sending until statement prepare/execute. |
| "`ClientUser` determines database privileges." | No, SQL privileges come from separate authentication/authorization. |
| "Pool reset automatically clears all client info." | Depends on pool and driver; check the contract. |
| "`getFailedProperties()` is never null." | Constructors without a map can create an exception with a null map. |
| "Put `catch (SQLException)` before `catch (SQLClientInfoException)`." | Catching a subclass after its superclass is unreachable in Java. |

## 14. Practical Testing Checklist

**Test 1 — Metadata discovery:** On each supported driver/DBMS, call `getClientInfoProperties()` and record names/limits. Do not apply one driver's results to all DBMSs.

**Test 2 — Unknown property:** If the test environment permits, try a nonexistent name. Observe exceptions and/or `SQLWarning`; do not claim every vendor will throw.

**Test 3 — Invalid/overlong value:** For a property with a documented `MAX_LEN`, test a value over the limit. Check whether the driver throws an exception or warns/truncates; never test with sensitive data.

**Test 4 — Bulk partial failure:** Place two properties in one `Properties` object and trigger rejection on one of them. After failure, read back or check server state if possible; do not expect all-or-nothing by default.

**Test 5 — Bulk replacement:** Set keys A/B, then call bulk with only A; verify B is cleared per contract if supported by the driver. Test in isolation so other pooled consumers are unaffected.

**Test 6 — Single null clear:** Call `setClientInfo("ApplicationName", null)` on a test connection and observe driver response; do not experiment carelessly on a shared production pool.

**Test 7 — Pool reuse:** Borrow connection, set metadata, return to pool, re-borrow; verify reset policy and request/tenant isolation.

**Test 8 — Unsupported driver:** With a driver that does not support client-info, confirm the application falls back cleanly without crashing simply because diagnostic metadata was rejected.

**Test 9 — Error diagnostics:** Test null, empty, and multi-entry `getFailedProperties`; log names/statuses without logging property values.

**Test 10 — Version upgrades:** Re-test after upgrading JDBC drivers, database servers, or JDKs, because property lists, limits, and behaviors can change even when the `java.sql` API stays compatible.

## 15. Hands-On Exercises

1. **Read metadata:** In a test DB with a valid JDBC driver, call `getClientInfoProperties` and print only `NAME`/`MAX_LEN`; explain why `ApplicationName` might be absent.
2. **Try setting one property:** Pick a key present in metadata and set a short value. Compare state via `getClientInfo(key)` if supported by the driver.
3. **Classify failures:** Write a function mapping each `ClientInfoStatus` to an action `skip / validate / shorten / investigate`. Never retry automatically without a valid reason.
4. **Bulk vs. single:** Demonstrate the difference between `setClientInfo(Properties)` and `setClientInfo(name, value)` on a supporting database/driver.
5. **Handle warnings:** Retrieve `connection.getWarnings()` at the right time after setting to detect unsupported property or truncation warnings.
6. **Pool:** Write an integration test through a datasource/pool proving request A's metadata does not linger erroneously on request B.

## 16. Review Questions

**Question 1.** When does `SQLClientInfoException` occur?

**Answer:** When one or more client-info properties cannot be set on a `Connection` via `setClientInfo`. It extends `SQLException` and carries a failed-properties map when supplied by the driver.

**Question 2.** How do `REASON_UNKNOWN_PROPERTY` and `REASON_VALUE_INVALID` differ?

**Answer:** The first indicates an unrecognized property name; the second indicates an invalid value for a property name.

**Question 3.** Does `REASON_VALUE_TRUNCATED` prove the driver stored a truncated version?

**Answer:** No. In the failed-properties map, it indicates the value was too large so setting that property failed; a driver might choose warning/truncate behavior in another situation.

**Question 4.** How does `getFailedProperties()` differ from `getSQLState()`?

**Answer:** `getFailedProperties` returns the map of failed property names and per-property reasons; `getSQLState` is the general SQLState error status of `SQLException`.

**Question 5.** Does `setClientInfo(Properties)` append keys to the existing set?

**Answer:** No. It replaces the current set. Old keys absent from the new `Properties` are cleared, and bulk sets are not guaranteed to be atomic.

**Question 6.** Which API tells you which client-info names a driver supports?

**Answer:** `connection.getMetaData().getClientInfoProperties()`, reading `NAME`, `MAX_LEN`, `DEFAULT_VALUE`, and `DESCRIPTION`.

**Question 7.** Does `getClientInfo("ApplicationName")` returning `null` prove the name is unsupported?

**Answer:** No. Null could mean unsupported, unset, or no default value; check metadata/driver docs.

**Question 8.** Does setting `ClientUser="alice"` make the database execute with Alice's permissions?

**Answer:** No. Client info is strictly for accounting/diagnostics/debugging, not login/authorization.

**Question 9.** If `setClientInfo` does not throw an exception, should `SQLWarning` be ignored?

**Answer:** Not if strict observability is required. The driver may warn about an unrecognized name or an oversized value that was truncated.

**Question 10.** Why do connection pools need to care about `setClientInfo`?

**Answer:** Metadata can persist on the physical connection after it is returned to the pool, corrupting diagnostic info across requests if not reset properly.

## 17. Production Adoption Checklist

- **Inspect the real driver**: read `DatabaseMetaData.getClientInfoProperties` before picking names/values.
- **Use the right API**: `setClientInfo` is only for client metadata, not login/transaction settings.
- **Distinguish single and bulk**: bulk **replaces the entire set**, omitted keys are cleared; partial failure can occur.
- **Catch `SQLClientInfoException`** and read `getFailedProperties` safely with null/empty checks.
- **Classify all four `ClientInfoStatus` values**; do not confuse them with `SQLState`.
- **Check `SQLWarning` when required**; absence of an exception does not guarantee everything you expected happened.
- **Read back `getClientInfo` if the driver permits** and understand deferred update limits.
- **Do not log property values containing sensitive data**; avoid putting credentials or PII into client info.
- **Manage pooling/resets** when a physical connection serves multiple requests/tenants.
- **Test across drivers/JDKs**; do not assume `ApplicationName` is mandatory.
- **Keep diagnostics non-critical per policy** or intentionally fail setup if auditing requires the info.
- **Use JDBC 17+** and supported APIs; no legacy libraries are needed for `SQLClientInfoException`.

## 18. Official Documentation

- [Oracle Java SE 17 — SQLClientInfoException](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/SQLClientInfoException.html): exception for unset client info properties, failed map, and partial success issues.
- [Oracle Java SE 17 — ClientInfoStatus](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/ClientInfoStatus.html): the four `REASON_*` reasons.
- [Oracle Java SE 17 — Connection](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/Connection.html): the two `setClientInfo` overloads, `getClientInfo`, warnings, and semantics.
- [Oracle Java SE 17 — DatabaseMetaData](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/DatabaseMetaData.html): `getClientInfoProperties` and standard metadata columns.
- [Oracle Java SE 17 — SQLWarning](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/SQLWarning.html): warning chain for non-fatal database issues.
- [Oracle Java SE 25 — SQLClientInfoException](https://docs.oracle.com/en/java/javase/25/docs/api/java.sql/java/sql/SQLClientInfoException.html): API remains current in modern JDKs.
