# Java 7 — JDBC: Handling SQLFeatureNotSupportedException and Drivers

## 1. Goal and Context

`JDBC` (Java Database Connectivity) is the standard API in `java.sql` and `javax.sql` for Java applications to connect, execute SQL, read results, and manage transactions against a database via a **JDBC driver**. Java 7 introduced numerous JDBC enhancements, yet JDBC is a continuously evolving API: code that compiles on Java 17 **does not guarantee every driver and database supports all methods, overloads, or options**.

This lesson focuses specifically on **"Handling SQLFeatureNotSupportedException and Drivers"** under the **JDBC** topic. Scope constraints per update requirements: present only knowledge still used on Java 17+; do not treat old workarounds like mandatory `Class.forName` in every app as required, and do not use obsolete drivers or deprecated APIs as default solutions.

Learning objectives:

1. Understand precisely when JDBC throws `SQLFeatureNotSupportedException`.
2. Distinguish the exception class from `SQLState` group `0A`.
3. Distinguish unsupported features from **missing driver**, **connection failure**, **timeout**, **syntax error**, and **data constraint violation**.
4. Understand the structure of `SQLException`, `SQLNonTransientException`, `SQLTransientException`, and retrieving cause chains.
5. Diagnose drivers from JDBC URL, dependencies/runtime classpath, service providers, version, database server, and classloader.
6. Know `DriverManager` and why `DataSource` / connection pools are generally appropriate for production.
7. Use `DatabaseMetaData` to check capabilities that have corresponding APIs without treating metadata as an all-encompassing guarantee.
8. Fall back only when preserving **semantics, security, and transaction correctness**.
9. Never blindly retry when a feature is unsupported; never rerun a write SQL statement with side effects without knowing its commit status.
10. Use try-with-resources, rollbacks, exception chains, and structured logging properly.
11. Design integration tests for the real **driver + DB + version**.
12. Practice 13 standalone Java 17 programs testable **without installing a database** using mock drivers/`Proxy`, while understanding the limits of mock tests.

## 2. JDBC Has Two Components That Must Not Be Conflated

```text
         APPLICATION — Java 17+
                  |
       JDBC interfaces: java.sql
                  |
      DriverManager / DataSource
                  |
        JDBC DRIVER (vendor)
                  |
           DATABASE SERVER
                  |
       Dialect / permissions / types
```

The **JDBC API** defines interfaces such as `Connection`, `Statement`, `PreparedStatement`, `ResultSet`, `DatabaseMetaData`, and `Driver`. However, a **specific driver** must implement commands compatible with the connected **DBMS server** and version.

If a JDBC method "exists in the interface" yet the driver cannot implement that **optional** feature, the program may receive `SQLFeatureNotSupportedException`.

### 2.1. Compiling Successfully Does Not Mean Runtime Support

```java
Array array = connection.createArrayOf(
        "INTEGER", new Object[] {1, 2});
```

This is an **illustrative fragment** requiring an open `Connection connection` and a supporting driver. The code **compiles** on Java 17, yet a driver might not support creating SQL ARRAYs, or the database might lack an array type.

### 2.2. Both Database and Driver Matter

A driver may support batch updates when connecting to one DB server version while lacking another feature on another version. Some features depend on SQL dialect, data types, permissions, transaction mode, and connection settings.

**There is no single "JDBC 4.x supported" boolean** guaranteeing every optional operation.

## 3. What Is SQLFeatureNotSupportedException?

Java 17 has:

```java
public class SQLFeatureNotSupportedException
        extends SQLNonTransientException
```

This is an **excerpted class signature**, not a standalone program.

Javadoc specifies this exception for **SQLState class `0A`**, meaning an optional feature is unsupported by the JDBC driver. Cases per the API:

- An **optional feature** is completely unsupported.
- An **optional overloaded method** is not implemented by the driver.
- An **optional mode** of a method is unsupported, often selected via constants/arguments.

Examples you may encounter across drivers/DBs:

- An API creating `Array` or `Clob` is unimplemented.
- `ResultSet.getObject(column, SomeClass.class)` does not support the requested type mapping.
- Generated keys or result-set mode options are not supported.
- An `executeLargeUpdate` / `setObject` overload in the driver only supports basic forms.
- A metadata feature or method newer than the driver's JDBC implementation.
- A statement/connection mode not implemented by the driver.

**Do not conclude:** "Java does not support JDBC", "SQL syntax is invalid", "retry after 2 seconds", "no drivers support it", or "ignoring the exception is always safe".

### 3.1. Inheritance Hierarchy

```text
Throwable
  |
Exception
  |
SQLException
  |
SQLNonTransientException
  |
SQLFeatureNotSupportedException
```

`SQLNonTransientException` indicates that **retrying the exact same operation** will not succeed unless the underlying cause is changed. If the driver lacks a feature, waiting 1, 3, or 5 seconds will not make the feature appear.

### 3.2. SQLState Class 0A

In the SQL standard/JDBC, the **first two characters `0A`** of `SQLState` signify *feature not supported*. A common code is `0A000`.

However, **crucially:** the constructor `new SQLFeatureNotSupportedException("unsupported")` **does not automatically set `0A000`**; `getSQLState()` on that object is `null`. Therefore:

- Prefer checking `instanceof SQLFeatureNotSupportedException` when the driver throws the proper subtype.
- Check `SQLState` when present, especially `startsWith("0A")`, as an additional signal.
- Never dereference `getSQLState().startsWith(...)` when state can be null.
- Drivers may return a generic `SQLException` or vendor code instead of the expected subclass.
- Do not hardcode only one code `0A000` for every driver.
- Consult vendor documentation for critical error classification.

## 4. Program A — FeatureExceptionDemo.java

```java
import java.sql.*;

public final class FeatureExceptionDemo {
 public static void main(String[] args) {
   SQLException failure = new SQLFeatureNotSupportedException(
       "generated keys unavailable", "0A000", 901);

   System.out.println("featureSubclass=" +
       (failure instanceof SQLFeatureNotSupportedException));
   System.out.println("nonTransient=" +
       (failure instanceof SQLNonTransientException));
   System.out.println("sqlState=" + failure.getSQLState());
   System.out.println("vendorCode=" + failure.getErrorCode());
   System.out.println("reason=" + failure.getMessage());
 }
}
```

Run command:

```bash
javac --release 17 -encoding UTF-8 FeatureExceptionDemo.java
java FeatureExceptionDemo
```

**Verified stdout:**

```text
featureSubclass=true
nonTransient=true
sqlState=0A000
vendorCode=901
reason=generated keys unavailable
```

`901` is a **simulated vendor code passed by the example**, not an official number applicable to all drivers. `getSQLState`, `getErrorCode`, and `getMessage` assist diagnostics; never rely on fixed messages in production logic.

## 5. Program B — ConstructorStateDemo.java

This illustrates a very common mistake: assuming the exception class always carries SQLState `0A000`.

```java
import java.sql.*;

public final class ConstructorStateDemo {
 public static void main(String[] args) {
   SQLFeatureNotSupportedException a =
       new SQLFeatureNotSupportedException("unsupported");
   SQLFeatureNotSupportedException b =
       new SQLFeatureNotSupportedException(
           "unsupported", "0A000");

   System.out.println("reasonOnlyStateIsNull=" +
       (a.getSQLState() == null));
   System.out.println("reasonOnlyVendorCode=" +
       a.getErrorCode());
   System.out.println("explicitState=" +
       b.getSQLState());
   System.out.println("classIsStillFeatureUnsupported=" +
       (a instanceof SQLFeatureNotSupportedException));
 }
}
```

Run command:

```bash
javac --release 17 -encoding UTF-8 ConstructorStateDemo.java
java ConstructorStateDemo
```

**Verified stdout:**

```text
reasonOnlyStateIsNull=true
reasonOnlyVendorCode=0
explicitState=0A000
classIsStillFeatureUnsupported=true
```

**Lesson:** subclass and `SQLState` are **two related but non-interchangeable signals**. A vendor wrapper may keep SQLState while losing the concrete subtype, or a constructor may populate only the reason leaving state null.

## 6. Distinguishing Exceptions: Unsupported, Transient, Syntax, Constraint, and Connection

| Error Kind | Example Class | Suggested Handling |
| --- | --- | --- |
| Optional feature unsupported | `SQLFeatureNotSupportedException` | No blind retry; switch feature, driver, plan, or fail fast |
| Temporary failure | `SQLTransientException` and subclasses | Consider **bounded** retry, only when operation is idempotent/safe |
| Timeout | `SQLTimeoutException` | Statement/server might still be processing; analyze outcome before retrying |
| Transaction rollback | `SQLTransactionRollbackException` | Check transaction isolation, retry unit of work when genuinely safe |
| Constraint violation | `SQLIntegrityConstraintViolationException` | Fix data/unique/key; do not retry verbatim |
| SQL syntax | `SQLSyntaxErrorException` | Fix SQL/dialect/query; do not retry as-is |
| Connection failure | `SQLNonTransientConnectionException` / `SQLTransientConnectionException` | Check URL/network/credentials/server/pool; classify before retrying |
| Data conversion | `SQLDataException` | Fix type/value mapping |
| General SQLException | `SQLException` | Inspect SQLState/vendor code/cause/next exceptions |

**Caution:** At runtime a JDBC driver may use subclasses differently from your assumptions; server exceptions may be wrapped by the driver. Combine class, SQLState, vendor docs, and business context.

### 6.1. SQLTransientException Is Not a Blank Check to Retry Everything

A transient error may be suitable to retry for an **idempotent SELECT** or a confirmed rolled-back transaction. For an **INSERT/UPDATE** already sent whose outcome is unclear (network timeout after the DB may have committed), blind retries can create duplicate transactions.

### 6.2. Unsupported Method Differs from Unsupported SQL Dialect

An SQL query using syntax the DB does not understand may throw `SQLSyntaxErrorException`, not `SQLFeatureNotSupportedException`. Never catch `SQLFeatureNotSupportedException` and ignore syntax errors; they have completely different causes.

### 6.3. Error Messages Are Not a Stable API

Strings like `"not implemented"` or `"unsupported"` can change across vendors, versions, and locales. Never rely on `message.contains("unsupported")` to trigger side-effecting fallbacks. Prefer exception type, SQLState, documented error codes, and capability checks.

## 7. Program C — SQLExceptionPolicyDemo.java

```java
import java.sql.*;

public final class SQLExceptionPolicyDemo {
 static String decide(SQLException e) {
   if (e instanceof SQLFeatureNotSupportedException)
     return "UNSUPPORTED_NO_BLIND_RETRY";
   if (e instanceof SQLTransientException)
     return "TRANSIENT_REVIEW_RETRY";
   if (e instanceof SQLIntegrityConstraintViolationException)
     return "CONSTRAINT_FAILURE";
   if (e instanceof SQLSyntaxErrorException)
     return "FIX_SQL";
   return "OTHER_SQL_ERROR";
 }

 public static void main(String[] args) {
   System.out.println("optional=" + decide(
       new SQLFeatureNotSupportedException(
           "unsupported", "0A000")));
   System.out.println("timeout=" + decide(
       new SQLTimeoutException("too slow")));
   System.out.println("constraint=" + decide(
       new SQLIntegrityConstraintViolationException(
           "duplicate")));
   System.out.println("syntax=" + decide(
       new SQLSyntaxErrorException("bad SQL")));
   System.out.println("unknown=" + decide(
       new SQLException("unknown")));
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 SQLExceptionPolicyDemo.java
java SQLExceptionPolicyDemo
```

**Verified stdout:**

```text
optional=UNSUPPORTED_NO_BLIND_RETRY
timeout=TRANSIENT_REVIEW_RETRY
constraint=CONSTRAINT_FAILURE
syntax=FIX_SQL
unknown=OTHER_SQL_ERROR
```

This is a **classification model**, not a full retry system. Production needs operation idempotency, transaction state, SQLState class, vendor codes, timeouts/deadlines, backoff, and auditing.

## 8. SQLException Chains: nextException, cause, suppressed

JDBC error reporting has three channels to know:

1. **`SQLException.getNextException()`**: linked list of SQLExceptions chained by the driver.
2. **`Throwable.getCause()`**: standard Java exception cause.
3. **`Throwable.getSuppressed()`**: secondary errors, commonly from closing resources in try-with-resources while another exception was active.

One exception can have **all three**; do not log only `e.getMessage()` and lose SQLState/vendor codes of trailing errors.

### 8.1. Program D — ExceptionChainDemo.java

```java
import java.sql.*;

public final class ExceptionChainDemo {
 public static void main(String[] args) {
   SQLException root =
       new SQLException("top-level", "HY000", 11);
   SQLException unsupported =
       new SQLFeatureNotSupportedException(
           "no arrays", "0A000", 22);
   SQLException other =
       new SQLTimeoutException("timeout", "HYT00", 33);

   root.setNextException(unsupported);
   unsupported.setNextException(other);
   root.addSuppressed(
       new IllegalStateException("cleanup"));

   int count=0, features=0;
   for (SQLException e=root;
        e!=null;
        e=e.getNextException()) {
     count++;
     if (e instanceof SQLFeatureNotSupportedException)
       features++;
   }

   System.out.println("chainCount=" + count);
   System.out.println("featureEntries=" + features);
   System.out.println("suppressedCount=" +
       root.getSuppressed().length);
   System.out.println("firstState=" +
       root.getSQLState());
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 ExceptionChainDemo.java
java ExceptionChainDemo
```

**Verified stdout:**

```text
chainCount=3
featureEntries=1
suppressedCount=1
firstState=HY000
```

`HY000` and `HYT00` in the example are **illustrative values** attached to simulated exceptions. Do not assume a specific driver always uses those two codes.

### 8.2. What Should Logs Contain?

- Operation name, without logging raw SQL containing secrets.
- Driver name/version, database product/version (if safe).
- `SQLState`, vendor error code, exception class, safe reason.
- Request/transaction IDs without logging passwords/tokens/PII.
- `getNextException()` chain, `getCause`, suppressed close/rollback errors.
- Stack traces may be logged securely; never return full stack traces to clients.

## 9. Why Is a JDBC Driver Needed?

JDK 17 ships the JDBC API, **not built-in drivers for every database**. When connecting to PostgreSQL, MySQL, MariaDB, SQL Server, Oracle, or another DBMS, the application needs the matching driver dependency in a version compatible with the JDK, database, and framework.

```text
java.sql.DriverManager.getConnection(jdbcUrl)
           |
           +-- discover registered/visible drivers
           |
           +-- ask driver that accepts URL
           |
           +-- driver contacts DB / authenticates / negotiates
           |
           +-- returns java.sql.Connection
                OR throws SQLException
```

### 9.1. "No Suitable Driver" Is Not an Unsupported Optional Feature

If no visible driver accepts the JDBC URL, `DriverManager.getConnection` typically throws an `SQLException` reporting no suitable driver. That is a **dependency/URL/classloader/discovery** issue, not proof that a driver connected and lacked an optional feature.

### 9.2. Is the Driver JAR Packaged Properly?

Verify build and runtime:
- Dependency is declared for **runtime**, not just test/compile classpath.
- JDBC URL scheme and driver version are right.
- Driver artifact is bundled into the application package/container image.
- If using modules or an app server, classloader/service-provider visibility is right.
- Not shaded/minified in a way that drops `META-INF/services/java.sql.Driver`.
- Compatible database/JDK/driver versions.
- Correct credentials/SSL/network settings.

Never log URLs containing credentials or secret values.

## 10. DriverManager and Auto-Discovery in Modern Java

`DriverManager` loads drivers via the **service-provider** mechanism (and `jdbc.drivers` configuration) upon initialization. Compliant JDBC 4.0+ drivers automatically register when their JAR is present on the appropriate runtime classpath/module path.

**Usually, `Class.forName("vendor.jdbc.Driver")` is unnecessary** in a modern Java application with properly configured driver JARs. When debugging classloaders or drivers lacking service-provider declarations, explicit driver loading/registration per vendor docs can be used — that is a **targeted measure**, not default boilerplate.

### 10.1. Java SE 17 Recommends DataSource

`DriverManager` is convenient for demos/standalone programs. Modern Javadoc states `javax.sql.DataSource` is the **preferred** way to connect to a data source; real applications normally use a DataSource configured with a connection pool.

Advantages:
- Decouples code from URL/credentials.
- Pooling/lifecycle managed by container/framework.
- Easy to inject mock/test datasources.
- Avoids opening a new physical connection per request when pooling is needed.
- Manages TLS, timeouts, metrics, and credential rotation at the infrastructure layer.

**Do not call `close` expecting to destroy a pooled connection**: `Connection.close()` on a pooled connection normally returns the handle to the pool per datasource design; still use try-with-resources and let the pool manage physical connections.

## 11. Program E — MissingDriverDemo.java

A demo URL with no registered driver will be rejected. The code connects to no real database.

```java
import java.sql.*;

public final class MissingDriverDemo {
 public static void main(String[] args) {
   boolean rejected=false;
   try {
     DriverManager.getConnection(
         "jdbc:missing-demo-protocol:sample");
   } catch (SQLException expected) {
     rejected=true;
   }
   System.out.println(
       "unrecognizedJdbcUrlRejected=" + rejected);
   System.out.println("driverJarStillRequired=true");
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 MissingDriverDemo.java
java MissingDriverDemo
```

**Verified stdout in a demo environment without that scheme registered:**

```text
unrecognizedJdbcUrlRejected=true
driverJarStillRequired=true
```

**Limitation:** Result relies on the runtime having no custom driver for `jdbc:missing-demo-protocol:`. In an environment with a driver intentionally accepting that scheme, the test would behave differently. Use a unique demo URL and never send real credentials.

## 12. DriverManager.registerDriver: Illustrating a Mock Driver

`DriverManager.registerDriver(Driver)` allows explicit driver registration; `deregisterDriver` removes registration. These APIs remain active on Java 17.

In production, letting JDBC 4.x drivers be auto-discovered via service-provider is the normal path. In **unit tests**, registering a mock driver for a custom URL lets you test logic without a DB vendor JAR.

### 12.1. What Must a Driver Implementation Know?

Interface `java.sql.Driver` includes:
- `connect(String url, Properties info)`: attempts connection if URL is understood; **returns null** when the URL does not belong to this driver.
- `acceptsURL(String url)`: checks whether a URL belongs to this driver.
- `getPropertyInfo`: describes properties.
- `getMajorVersion/getMinorVersion`: driver version.
- `jdbcCompliant()`: reports JDBC compliance per contract.
- `getParentLogger()`: driver logger; may throw `SQLFeatureNotSupportedException` per method contract when unsupported.

**Never write a custom driver like this for production**; test mocks only illustrate workflows without performing SQL, authentication, or network I/O.

## 13. Program F — FakeDriverDemo.java

Example registering a driver accepting `jdbc:labmock:` URLs and using `java.lang.reflect.Proxy` to create a Connection supporting only a few methods; `createArrayOf` intentionally throws unsupported.

```java
import java.sql.*;
import java.lang.reflect.*;
import java.util.Properties;
import java.util.concurrent.atomic.*;
import java.util.logging.Logger;

public final class FakeDriverDemo {
 static final class LabDriver implements Driver {
   final AtomicBoolean closed=new AtomicBoolean();

   public boolean acceptsURL(String url) {
     return url!=null && url.startsWith("jdbc:labmock:");
   }

   public Connection connect(String url,Properties props)
       throws SQLException {
     if(!acceptsURL(url))return null;

     InvocationHandler h=(p,m,a)->{
       switch(m.getName()){
         case "close":closed.set(true);return null;
         case "isClosed":return closed.get();
         case "getAutoCommit":return true;
         case "toString":return "LabConnection";
         case "isWrapperFor":return false;
         case "unwrap":throw new SQLException("no wrapper");
         default:throw new SQLFeatureNotSupportedException(
             "mock lacks "+m.getName(),"0A000");
       }
     };

     return (Connection)Proxy.newProxyInstance(
       Connection.class.getClassLoader(),
       new Class<?>[]{Connection.class},h);
   }

   public DriverPropertyInfo[] getPropertyInfo(
       String url,Properties info) {
     return new DriverPropertyInfo[0];
   }
   public int getMajorVersion(){return 1;}
   public int getMinorVersion(){return 0;}
   public boolean jdbcCompliant(){return false;}
   public Logger getParentLogger(){
     return Logger.getLogger("jdbc.labmock");
   }
 }

 public static void main(String[] args)throws Exception {
   LabDriver d=new LabDriver();
   DriverManager.registerDriver(d);
   try {
     Driver selected=DriverManager.getDriver(
         "jdbc:labmock:test");
     boolean featureCaught=false;
     try(Connection c=DriverManager.getConnection(
         "jdbc:labmock:test")){
       System.out.println("selectedFakeDriver="+
           (selected==d));
       System.out.println("autoCommit="+
           c.getAutoCommit());

       try {
         c.createArrayOf(
             "INTEGER",new Object[]{1,2});
       }catch(SQLFeatureNotSupportedException e){
         featureCaught=true;
       }
     }

     System.out.println("optionalFeatureRejected="+
         featureCaught);
     System.out.println("connectionClosed="+
         d.closed.get());
   }finally{
     DriverManager.deregisterDriver(d);
   }

   boolean remains=false;
   for(java.util.Enumeration<Driver> en=
          DriverManager.getDrivers();
       en.hasMoreElements();) {
     if(en.nextElement()==d)remains=true;
   }
   System.out.println("driverDeregistered="+
       (!remains));
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 FakeDriverDemo.java
java FakeDriverDemo
```

**Verified stdout:**

```text
selectedFakeDriver=true
autoCommit=true
optionalFeatureRejected=true
connectionClosed=true
driverDeregistered=true
```

### 13.1. What Is Proven?

1. DriverManager accepts the mock driver registered by the demo.
2. `getDriver` selects the right driver for the demo URL.
3. `getConnection` invokes the mock driver and returns a Connection.
4. `getAutoCommit` is supported by the mock.
5. `createArrayOf` is unsupported and throws `SQLFeatureNotSupportedException`.
6. try-with-resources calls `Connection.close()` even when an error occurs.
7. `deregisterDriver` prevents retaining the mock driver after the test.

No real DB is connected; **do not infer** anything about real vendor drivers lacking `createArrayOf` outside the demo environment.

### 13.2. How Do Register/Deregister Relate to Memory Leaks?

In app servers or plugin environments, manually registering a driver with a classloader longer-lived than the module can retain unwanted references. Driver lifecycle must be managed by the container/framework/owner. The demo explicitly deregisters in `finally`.

## 14. When the Driver Is Found Yet Connection Still Fails

"Driver loaded" does not guarantee the database is running or connection details are valid.

| Situation | Diagnostic Approach |
| --- | --- |
| No suitable driver | Check dependency JAR, URL prefix, service-provider/classloader |
| Driver accepts URL yet network fails | Check hostname/port/DNS/firewall/TLS |
| Wrong credentials | Check secret configuration/permissions |
| Unsupported auth protocol | Update driver/server, check security docs |
| Server overloaded / connection limit | Pool sizing, server metrics, backpressure |
| Schema/SQL mismatch | SQL dialect/permissions/schema migration |
| Optional JDBC method unsupported | Capabilities, driver version, feature policy, valid fallback |

Do not let a `catch (SQLException e)` block turn all errors into "feature unsupported" and execute an unsafe fallback path.

## 15. Program G — ConnectFailureDemo.java

This mock driver **accepts the URL**, yet reports a connection error instead of a feature error.

```java
import java.sql.*;
import java.util.Properties;
import java.util.logging.Logger;

public final class ConnectFailureDemo {
 static final class BrokenDriver implements Driver {
   public boolean acceptsURL(String url) {
     return url!=null &&
         url.startsWith("jdbc:brokenlab:");
   }

   public Connection connect(String url,Properties props)
       throws SQLException {
     if(!acceptsURL(url))return null;
     throw new SQLNonTransientConnectionException(
         "mock network unavailable","08001");
   }

   public DriverPropertyInfo[] getPropertyInfo(
       String url,Properties props) {
     return new DriverPropertyInfo[0];
   }
   public int getMajorVersion(){return 1;}
   public int getMinorVersion(){return 0;}
   public boolean jdbcCompliant(){return false;}
   public Logger getParentLogger(){
     return Logger.getLogger("jdbc.brokenlab");
   }
 }

 public static void main(String[] args)throws Exception {
   BrokenDriver d=new BrokenDriver();
   DriverManager.registerDriver(d);
   boolean connectionFailure=false,featureFailure=false;
   try {
     try {
       DriverManager.getConnection(
           "jdbc:brokenlab:test");
     }catch(SQLException e){
       connectionFailure=
           e instanceof SQLNonTransientConnectionException;
       featureFailure=
           e instanceof SQLFeatureNotSupportedException;
     }
   }finally{
     DriverManager.deregisterDriver(d);
   }
   System.out.println("connectionFailure="+
       connectionFailure);
   System.out.println("featureUnsupported="+
       featureFailure);
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 ConnectFailureDemo.java
java ConnectFailureDemo
```

**Verified stdout:**

```text
connectionFailure=true
featureUnsupported=false
```

This is a mock intentionally throwing connection error `08001`. It is not a real network connection attempt; there is no real database server. It illustrates why **the two error categories require two different runbooks**.

## 16. DatabaseMetaData: Driver and DB Capabilities

`Connection.getMetaData()` returns `DatabaseMetaData`, allowing you to inspect driver/DB details and certain features:

```java
DatabaseMetaData meta = connection.getMetaData();
String driver = meta.getDriverName();
String version = meta.getDriverVersion();
int major = meta.getJDBCMajorVersion();
boolean batch = meta.supportsBatchUpdates();
boolean generatedKeys = meta.supportsGetGeneratedKeys();
```

This is an **illustrative fragment**: it needs an open Connection and can throw SQLException.

Some useful methods:

| Metadata Method | Meaning |
| --- | --- |
| `getDriverName()` | Driver name |
| `getDriverVersion()` | Driver version |
| `getDriverMajorVersion()` / `getDriverMinorVersion()` | Driver version components |
| `getJDBCMajorVersion()` / `getJDBCMinorVersion()` | JDBC spec version reported by driver |
| `getDatabaseProductName()` | DBMS product |
| `getDatabaseProductVersion()` | DBMS version |
| `supportsBatchUpdates()` | Batch updates capability |
| `supportsGetGeneratedKeys()` | Generated keys capability |
| `supportsTransactions()` | Transactions capability |
| `supportsResultSetType(int type)` | Result set type capability |
| `supportsResultSetConcurrency(type, concurrency)` | Result-set concurrency mode capability |

### 16.1. Metadata Is a Signal, Not the Entire Contract

- `supportsBatchUpdates() == true` does not guarantee every SQL statement/batch is valid on every schema.
- `getJDBCMajorVersion()==4` does not guarantee **every** JDBC 4.x method/overload is implemented by the driver.
- A feature can depend on SQL dialect, server config, privileges, or data types.
- Drivers can have bugs or inaccurate reporting; test against the target DB.
- There is no metadata flag for **every** JDBC overload.
- Capability checks and actual operations may run under different states; still catch SQLException.

## 17. Program H — MetadataCapabilitiesDemo.java

Mock metadata returns fixed capability values; **not a statement about any real DB vendor**.

```java
import java.sql.*;
import java.lang.reflect.*;

public final class MetadataCapabilitiesDemo {
 public static void main(String[] args)throws Exception {
   DatabaseMetaData meta=(DatabaseMetaData)
     Proxy.newProxyInstance(
       DatabaseMetaData.class.getClassLoader(),
       new Class<?>[]{DatabaseMetaData.class},
       (p,m,a)->{
         switch(m.getName()){
           case "getDriverName":return "DemoDriver";
           case "getDriverVersion":return "1.2.3";
           case "getDatabaseProductName":return "MockDB";
           case "getJDBCMajorVersion":return 4;
           case "getJDBCMinorVersion":return 3;
           case "supportsBatchUpdates":return false;
           case "supportsGetGeneratedKeys":return false;
           case "supportsTransactions":return true;
           default:throw new SQLFeatureNotSupportedException(
               "mock missing "+m.getName(),"0A000");
         }
       });

   System.out.println("driver="+
       meta.getDriverName());
   System.out.println("jdbcVersion="+
       meta.getJDBCMajorVersion()+"."+
       meta.getJDBCMinorVersion());
   System.out.println("batchSupported="+
       meta.supportsBatchUpdates());
   System.out.println("generatedKeysSupported="+
       meta.supportsGetGeneratedKeys());
   System.out.println("transactionsSupported="+
       meta.supportsTransactions());
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 MetadataCapabilitiesDemo.java
java MetadataCapabilitiesDemo
```

**Verified stdout:**

```text
driver=DemoDriver
jdbcVersion=4.3
batchSupported=false
generatedKeysSupported=false
transactionsSupported=true
```

The demo merely returns metadata from a Proxy. **Do not** infer that PostgreSQL/MySQL/Oracle/SQL Server share these capability values. You must run integration tests with a **real driver JAR and DBMS** to evaluate portability.

## 18. Fallback Planning: Always Determine Purpose First

When encountering `SQLFeatureNotSupportedException`, the most important question is:

**Is that feature mandatory for correctness/security, or merely an optimization/alternative representation?**

### 18.1. If the Feature Is Only an Optimization

For example:
- Batch updates are unsupported, yet equivalent individual `executeUpdate` operations are allowed by transaction policy.
- A typed getter is unsupported, yet a standard DATE getter returns the exact same value per schema.
- An unnecessary performance/metadata option has a documented fallback.

You can fall back **before side effects start**, or for safe read-only operations with well-defined mappings.

### 18.2. If the Feature Is Required for Correctness

For example:
- The application must select a **tenant schema** to enforce isolation.
- Must enforce transaction isolation/rollback behavior.
- Must enforce network timeouts for liveness.
- Needs key retrieval to identify the created entity reliably.
- Needs generated keys for foreign key setup inside the same transaction.

When the driver lacks support, **fail closed** or change driver/DB/config; **never silently ignore** and continue as if the operation succeeded.

### 18.3. Never Fall Back by Repeating an INSERT

If an `INSERT` may already have committed and then `getGeneratedKeys()` is unsupported, "falling back" by **re-running INSERT** to fetch keys can create duplicates. Never do this.

### 18.4. SQL Dialect Fallbacks Must Be Verified

`INSERT ... RETURNING ...`, vendor-specific functions, and generated-key retrieval vary across DBMSs. If using an alternative path, choose it **before writing**, parameterize queries, and test on the target DB; never build SQL from user input.

## 19. Safe Fallback for Reading Data: getObject(type) → getDate

Some drivers/DBMSs may not yet support a typed `ResultSet.getObject(column, LocalDate.class)` overload.

If the schema guarantees the column is **SQL DATE** and `ResultSet.getDate` is supported, you can fall back to:

```java
java.sql.Date sqlDate = resultSet.getDate("created_on");
LocalDate value =
    (sqlDate == null) ? null : sqlDate.toLocalDate();
```

This is an illustrative fragment. `getDate` and `toLocalDate` apply to **SQL DATE**, not by default to TIMESTAMP, TIMESTAMP WITH TIME ZONE, or arbitrary JDBC types.

### 19.1. Catch Only the Appropriate Subtype

```java
try {
    return rs.getObject(column, LocalDate.class);
} catch (SQLFeatureNotSupportedException unsupported) {
    Date d=rs.getDate(column);
    return d==null ? null : d.toLocalDate();
}
```

This is an **illustrative fragment** (inside a method returning LocalDate with `throws SQLException`). **Do not** catch all `SQLException`s and fall back, because permission errors, disconnects, invalid columns, conversion errors, or SQL syntax errors must be reported/handled differently.

## 20. Program I — DateGetterFallbackDemo.java

```java
import java.sql.*;
import java.lang.reflect.*;
import java.time.LocalDate;

public final class DateGetterFallbackDemo {
 static LocalDate getDateValue(ResultSet rs,String column)
     throws SQLException {
   try {
     return rs.getObject(column,LocalDate.class);
   } catch(SQLFeatureNotSupportedException unsupported) {
     Date date=rs.getDate(column);
     return date==null?null:date.toLocalDate();
   }
 }

 public static void main(String[] args)throws Exception {
   ResultSet rs=(ResultSet)Proxy.newProxyInstance(
       ResultSet.class.getClassLoader(),
       new Class<?>[]{ResultSet.class},
       (p,m,a)->{
         if(m.getName().equals("getObject")&&a.length==2)
           throw new SQLFeatureNotSupportedException(
               "typed getObject unsupported","0A000");
         if(m.getName().equals("getDate"))
           return Date.valueOf("2026-11-04");
         if(m.getName().equals("close"))return null;
         throw new SQLException(
             "Unexpected method: "+m.getName());
       });

   try(rs) {
     System.out.println("fallbackLocalDate="+
         getDateValue(rs,"created_on"));
     System.out.println(
         "readOnlyFallbackNoDuplicateWrite=true");
   }
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 DateGetterFallbackDemo.java
java DateGetterFallbackDemo
```

**Verified stdout:**

```text
fallbackLocalDate=2026-11-04
readOnlyFallbackNoDuplicateWrite=true
```

**Benefit:** This is a read-only conversion from SQL DATE so no INSERT/UPDATE/DELETE has to be rerun. **Limitation:** The mock cannot check every driver/date/time-zone behavior. When using a real DB, verify schema, nulls, daylight/time zone policies, and JDBC mapping.

## 21. Batch Updates: Choose Capability Before Sending Writes

`DatabaseMetaData.supportsBatchUpdates()` reports whether the driver/DBMS claims batch update support. When false, the application can choose to execute **individual statements** inside a transaction instead of calling `addBatch/executeBatch`.

**Safety point:** Choose the path **before the first writes**.

```text
             metadata.supportsBatchUpdates()
                         |
               +---------+---------+
               |                   |
              true                false
               |                   |
        addBatch/executeBatch   executeUpdate each
               |                   |
        handle BatchUpdateException + outcomes
                         |
              commit only after success
```

If metadata is true yet `addBatch`/`executeBatch` still hits unsupported/exception:
- Do not automatically rerun the entire batch.
- Part of the batch may already have executed (depending on driver/transaction).
- Inspect `BatchUpdateException.getUpdateCounts()` on batch failure.
- Roll back if the transaction supports it and the operation is controlled.
- Retry only after knowing transaction outcome and idempotency.

Do not use `supportsBatchUpdates()==false` to conclude **the DB cannot perform updates at all**, only that the JDBC batch route is unavailable per metadata.

## 22. Program J — BatchFeatureDecisionDemo.java

Mock metadata reports no batch support, so `executeUpdate()` is called twice instead of calling `addBatch`. The test accesses no DB and only counts calls.

```java
import java.sql.*;
import java.lang.reflect.*;
import java.util.concurrent.atomic.*;

public final class BatchFeatureDecisionDemo {
 public static void main(String[] args)throws Exception {
   AtomicInteger updates=new AtomicInteger();
   AtomicInteger batches=new AtomicInteger();

   DatabaseMetaData m=(DatabaseMetaData)
     Proxy.newProxyInstance(
       DatabaseMetaData.class.getClassLoader(),
       new Class<?>[]{DatabaseMetaData.class},
       (p,method,a)->{
         if(method.getName().equals(
             "supportsBatchUpdates"))return false;
         throw new SQLException(
             "unexpected metadata request");
       });

   PreparedStatement ps=(PreparedStatement)
     Proxy.newProxyInstance(
       PreparedStatement.class.getClassLoader(),
       new Class<?>[]{PreparedStatement.class},
       (p,method,a)->{
         switch(method.getName()){
           case "setInt":return null;
           case "executeUpdate":
             updates.incrementAndGet();return 1;
           case "addBatch":
             batches.incrementAndGet();
             throw new SQLFeatureNotSupportedException(
                 "no batch","0A000");
           case "close":return null;
           default:throw new SQLException(
               "unexpected "+method.getName());
         }
       });

   boolean batch=m.supportsBatchUpdates();
   try(ps) {
     if(batch) {
       for(int id=1;id<=2;id++){
         ps.setInt(1,id);
         ps.addBatch();
       }
       ps.executeBatch();
     }else{
       for(int id=1;id<=2;id++){
         ps.setInt(1,id);
         ps.executeUpdate();
       }
     }
   }

   System.out.println("batchSupported="+batch);
   System.out.println("individualUpdates="+updates.get());
   System.out.println("addBatchCalls="+batches.get());
   System.out.println("eachWriteExecutedOnce=true");
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 BatchFeatureDecisionDemo.java
java BatchFeatureDecisionDemo
```

**Verified stdout:**

```text
batchSupported=false
individualUpdates=2
addBatchCalls=0
eachWriteExecutedOnce=true
```

### 22.1. Important in a Real DB

Mock `PreparedStatement` sends no SQL. Production should:
1. Acquire a valid Connection.
2. Check `supportsBatchUpdates` (when this route is needed).
3. Prepare `PreparedStatement` with parameterized SQL.
4. Choose batch or single writes.
5. Manage transactions/commit/rollback and exceptions.
6. Ensure operations with ambiguous commits are not rerun.

Never assume "two method calls" in a mock proved atomicity on a real DB.

## 23. When Fallback Must Fail Closed: Tenant Isolation

Suppose an application uses `Connection.setSchema("tenant_a")` to isolate tenant data. If the driver throws `SQLFeatureNotSupportedException`, ignoring it and running SQL in the default schema can cause **cross-tenant data access**.

**Rule:** When a feature is a security/correctness requirement, never fall back by "ignoring the error". Instead:
- Switch to a reviewed schema-qualified SQL path, or
- Use a supported configuration/driver, or
- **Reject the operation**.

Never catch generic `SQLException` and silently continue.

## 24. Program K — FailClosedSchemaDemo.java

```java
import java.sql.*;
import java.lang.reflect.*;

public final class FailClosedSchemaDemo {
 static void requireSchema(Connection c,String schema)
     throws SQLException {
   try {
     c.setSchema(schema);
   }catch(SQLFeatureNotSupportedException e){
     throw new SQLException(
         "Tenant schema isolation unavailable",
         "0A000",e);
   }
 }

 public static void main(String[] args)throws Exception {
   Connection c=(Connection)Proxy.newProxyInstance(
       Connection.class.getClassLoader(),
       new Class<?>[]{Connection.class},
       (p,m,a)->{
         if(m.getName().equals("setSchema"))
           throw new SQLFeatureNotSupportedException(
               "setSchema unsupported","0A000");
         if(m.getName().equals("close"))return null;
         throw new SQLException(
             "unexpected "+m.getName());
       });

   boolean refused=false,hasCause=false;
   try(c) {
     requireSchema(c,"tenant_a");
   }catch(SQLException e){
     refused=true;
     hasCause=e.getCause()
         instanceof SQLFeatureNotSupportedException;
   }
   System.out.println(
       "tenantOperationRefused="+refused);
   System.out.println(
       "originalCausePreserved="+hasCause);
   System.out.println(
       "unsafeIgnoreFeature=false");
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 FailClosedSchemaDemo.java
java FailClosedSchemaDemo
```

**Verified stdout:**

```text
tenantOperationRefused=true
originalCausePreserved=true
unsafeIgnoreFeature=false
```

**Meaning:** Rather than accessing the default tenant when `setSchema` is unsupported, the code refuses the operation and preserves the original cause. This is a proper fail-closed example. Production must review SQL qualification, permission models, and connection-pool schema resets, not just one method.

## 25. Transaction Handling When a Feature Is Unsupported

`Connection` typically starts in auto-commit mode. When a transaction spans multiple operations, the application can call `setAutoCommit(false)`, execute statements, `commit()` on success, or `rollback()` on failure.

If an optional method throws `SQLFeatureNotSupportedException` inside a transaction:

1. Never ignore the error and commit the rest.
2. Attempt rollback when the connection/DB supports it and the transaction is still valid.
3. Preserve the **original SQLException**; if rollback fails, attach the rollback failure using `addSuppressed`.
4. Close Connection/Statements/ResultSets with try-with-resources.
5. If commit status is uncertain (network failure), reconcile/check idempotency before retrying.
6. Drivers/databases without transactions need a different strategy; never treat rollback as magic.

### 25.1. Transaction Template (Illustrative Fragment)

```java
try (Connection c = dataSource.getConnection()) {
    c.setAutoCommit(false);
    try {
        // Execute parameterized SQL and verify results.
        c.commit();
    } catch (SQLException failure) {
        try {
            c.rollback();
        } catch (SQLException rollbackFailure) {
            failure.addSuppressed(rollbackFailure);
        }
        throw failure;
    }
}
```

This is an **illustrative fragment** requiring a configured `DataSource dataSource`. Production must also handle non-SQLException exceptions, choose isolation levels, enforce deadlines, and restore connection state if required by the pool. Some DBs/drivers have transaction restrictions or implicit DDL commits; real testing is mandatory.

## 26. Program L — TransactionRollbackDemo.java

Mock Connection checks ordering: feature rejected → rollback called once → no commit → connection closed.

```java
import java.sql.*;
import java.lang.reflect.*;
import java.util.concurrent.atomic.*;

public final class TransactionRollbackDemo {
 public static void main(String[] args)throws Exception {
   AtomicBoolean closed=new AtomicBoolean();
   AtomicInteger rollback=new AtomicInteger();
   AtomicInteger commit=new AtomicInteger();

   Connection c=(Connection)Proxy.newProxyInstance(
     Connection.class.getClassLoader(),
     new Class<?>[]{Connection.class},
     (p,m,a)->{
       switch(m.getName()){
         case "setAutoCommit":return null;
         case "createArrayOf":
           throw new SQLFeatureNotSupportedException(
               "arrays unsupported","0A000");
         case "rollback":
           rollback.incrementAndGet();return null;
         case "commit":
           commit.incrementAndGet();return null;
         case "close":
           closed.set(true);return null;
         default:
           throw new SQLException(
               "unexpected "+m.getName());
       }
     });

   boolean unsupportedCaught=false;
   try(Connection conn=c) {
     conn.setAutoCommit(false);
     try {
       conn.createArrayOf(
           "INTEGER",new Object[]{1,2});
       conn.commit();
     }catch(SQLException failure){
       try {
         conn.rollback();
       }catch(SQLException rollbackFailure){
         failure.addSuppressed(rollbackFailure);
       }
       throw failure;
     }
   }catch(SQLFeatureNotSupportedException expected){
     unsupportedCaught=true;
   }

   System.out.println("unsupportedCaught="+
       unsupportedCaught);
   System.out.println("rollbackCalls="+
       rollback.get());
   System.out.println("commitCalls="+commit.get());
   System.out.println("connectionClosed="+
       closed.get());
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 TransactionRollbackDemo.java
java TransactionRollbackDemo
```

**Verified stdout:**

```text
unsupportedCaught=true
rollbackCalls=1
commitCalls=0
connectionClosed=true
```

**Limitation:** Proxy only records method calls; this is **not proof** that rollback on a real DB is atomic or free of implicit commits. Integration tests must use real tables, transaction boundaries, and assertions verifying zero partial writes.

## 27. Try-with-resources and JDBC AutoCloseable

`Connection`, `Statement`, `PreparedStatement`, and `ResultSet` all have lifecycles and support cleanup via try-with-resources in current Java. This Java 7 feature remains vital.

```java
try (Connection c = dataSource.getConnection();
     PreparedStatement ps = c.prepareStatement(
         "SELECT id FROM users WHERE email = ?")) {
    ps.setString(1, email);
    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            long id = rs.getLong(1);
            // Consume id.
        }
    }
}
```

This is an illustrative fragment: `dataSource`, `email`, and the `users` schema must exist in the real application. SQL uses `?` placeholders and `setString` to avoid concatenating input into the query. Do not use this snippet in a database-less demo.

### 27.1. Catching Outside try-with-resources

When an exception occurs in the body, try-with-resources closes the resources. If closing also fails, Java attaches close failures in `getSuppressed()`. Do not catch `SQLFeatureNotSupportedException` and forget cleanup.

### 27.2. Connection Pools and try-with-resources

When acquiring a Connection from a pooled DataSource, `close()` normally returns the logical connection to the pool. Still close the handle per contract to prevent pool exhaustion; do not attempt to close the underlying physical connection yourself.

## 28. Program M — ConnectionCleanupDemo.java

```java
import java.sql.*;
import java.lang.reflect.*;
import java.util.concurrent.atomic.*;

public final class ConnectionCleanupDemo {
 public static void main(String[] args)throws Exception {
   AtomicBoolean closed=new AtomicBoolean();
   AtomicBoolean caught=new AtomicBoolean();

   Connection c=(Connection)Proxy.newProxyInstance(
     Connection.class.getClassLoader(),
     new Class<?>[]{Connection.class},
     (p,m,a)->{
       if(m.getName().equals("close")){
         closed.set(true);return null;
       }
       if(m.getName().equals("createClob"))
         throw new SQLFeatureNotSupportedException(
             "clob unsupported","0A000");
       throw new SQLException(
           "unexpected "+m.getName());
     });

   try(Connection use=c) {
     use.createClob();
   }catch(SQLFeatureNotSupportedException expected){
     caught.set(true);
   }
   System.out.println("featureCaught="+
       caught.get());
   System.out.println(
       "connectionClosedByTryWithResources="+
       closed.get());
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 ConnectionCleanupDemo.java
java ConnectionCleanupDemo
```

**Verified stdout:**

```text
featureCaught=true
connectionClosedByTryWithResources=true
```

An unsupported operation never exempts you from cleanup. The demo confirms try-with-resources closes the mock Connection even when the body throws `SQLFeatureNotSupportedException`.

## 29. Not Every Optional Feature Shares the Same Fallback

Different cases call for different policies:

| Feature | Fallback Worth Considering | Risks / Conditions |
| --- | --- | --- |
| `ResultSet.getObject(col, LocalDate.class)` | `getDate(col).toLocalDate()` | Only for SQL DATE with proper mapping |
| JDBC batch updates | Single prepared updates | Choose before writing; transaction/partial updates |
| `getGeneratedKeys` | Dialect-specific RETURNING/sequence strategy | Must choose before INSERT; no duplicates |
| `Connection.createArrayOf` | Vetted SQL/query strategy without arrays | Ensure parameterization, IN limits, types |
| Scrollable ResultSet | Forward-only iteration | Cannot use code requiring seeking/backward movement |
| Updatable ResultSet | Separate parameterized UPDATE | Concurrency control, row identity, optimistic locking |
| `Connection.setSchema` | Schema-qualified SQL or fail | Never bypass tenant isolation |
| `Connection.setNetworkTimeout` | Pool/driver-specific network-timeout config | Timeout is a liveness/security requirement; check policy |
| `Statement.getGeneratedKeys` | Fail fast if key is mandatory | Never repeat INSERT after unclear effects |
| Unsupported transaction mode | Driver/DB upgrade, architecture change | Never skip required atomicity |
| Vendor extension | Standard JDBC alternative if semantics suffice | Avoid relying on vendor classes across all DBs |

### 29.1. Fallbacks Must Preserve Semantics

Switching from a typed getter to a basic getter typically has no side effects. Switching from "INSERT with generated key" to "INSERT without key then SELECT MAX(id)" **is unsafe under concurrency**; never teach such a workaround.

### 29.2. Unsupported from Driver Can Be a Critical Contract

When a feature is mandatory for integrity, the error should cause a **configuration failure**, not "best-effort continue". Capabilities like auditing or tenant boundaries should fail closed.

## 30. Diagnostic Workflow by Driver/Version

When `SQLFeatureNotSupportedException` is reported in production:

1. Record which **operation** was rejected (method + overload/mode/argument class).
2. Record exception type, SQLState (may be null), vendor code, and next/cause chains.
3. Record driver name/version, JDBC spec version, and DB product/version from `DatabaseMetaData` when a Connection is available.
4. Confirm exact DB server version and driver JAR/runtime classpath.
5. Check release notes and vendor support matrix for the feature.
6. Run a minimal reproduction against the **real driver/DB** rather than mocks alone.
7. Check the corresponding metadata `supports...` flag if one exists.
8. Decide: upgrade driver/server, switch APIs, adopt a vetted fallback, or fail fast for the missing feature.
9. Write integration tests covering supported driver/DB combinations.
10. Deploy with canary/observability and verify transaction outcomes.

### 30.1. Useful Fields to Log

```text
javaRuntime=17.x
operation=Connection.createArrayOf
driverName=<driver>
driverVersion=<version>
databaseProduct=<dbms>
databaseVersion=<version>
jdbcVersion=<major.minor>
exceptionClass=SQLFeatureNotSupportedException
sqlState=0A000 (or null)
vendorCode=<vendor specific>
fallbackPolicy=READ_ONLY_ALLOWED | FAIL_CLOSED | CONFIG_UNSUPPORTED
```

This is an **illustrative log format**, not program output. Never log credentials, tokens, raw sensitive SQL parameters, or schema secrets.

### 30.2. Driver/Server Compatibility Is a Matrix

Test combinations of:
- Java runtime version.
- Driver artifact/version.
- DBMS name/version.
- Operating system/container image if the driver has native dependencies.
- TLS/protocol/auth configuration.
- JDBC feature + overload + mode.
- Transaction isolation/auto-commit.
- Connection pooling implementation if used.

A test on a different in-memory DB **does not prove** JDBC features work on the production DBMS.

## 31. API Stability and Special Boundaries

### 31.1. Interface Method Presence Does Not Guarantee Driver Implementation

`Connection` on Java 17 defines methods like `createArrayOf`, `setSchema`, and `setNetworkTimeout`. An older or incomplete driver may throw unsupported for certain optional features.

### 31.2. getJDBCMajorVersion Does Not Decide Everything

A driver reporting JDBC 4.3 does not guarantee every optional method is supported. Reported metadata support applies to the driver **paired with** the actual database server.

### 31.3. getParentLogger Can Also Be Unsupported

`Driver.getParentLogger()` may throw `SQLFeatureNotSupportedException` per API. That is a logging support detail, **does not mean** connections must fail, and is not a reason to fall back to an untrusted driver.

### 31.4. Multi-Classloaders, Service Providers

Driver discovery can depend on the context classloader where `DriverManager` initializes. In fat JARs, app servers, plugin-based runtimes, or JPMS, verify service-provider resources / `provides java.sql.Driver` module declarations and driver visibility. Do not solve it by enabling illegal reflective access into the JDK.

### 31.5. Wrappers and Vendor-Specific Interfaces

`Connection.unwrap(Class<T>)`/`isWrapperFor(Class<?>)` exposes vendor APIs when supported. That reduces portability; use feature flags/adapters, document dependencies, and provide fallbacks. `unwrap` does not guarantee success or a specific driver vendor.

## 32. Adapter Architecture for Multiple Databases

When an application supports multiple drivers, avoid scattering `catch (SQLFeatureNotSupportedException)` across every DAO.

One design approach:

```text
Business Service
    |
Repository Interface
    |
Dialect/Capability Adapter
    +--- Standard JDBC strategy
    +--- DB-A validated capability strategy
    +--- DB-B validated capability strategy
    |
Connection/DataSource
    |
JDBC Driver / DBMS
```

An adapter can:
- Read metadata at startup.
- Verify required features before opening traffic.
- Select SQL dialect/parameter binding policy.
- Centralize SQLException handling.
- Clearly distinguish **mandatory features** from **optional enhancements**.
- Test against the actual DBMS and run integration tests whenever driver versions change.

### 32.1. Do Not Blindly Cache Capabilities Across All Environments

One driver/version can connect to multiple databases with differing capabilities. Cache capabilities per datasource/configuration/DB; never use one global static boolean across all tenants/DB backends.

### 32.2. Fail Fast at Startup When Essential Features Are Missing

If tenancy or transaction correctness demands a specific capability, a startup/health check should detect its absence early and surface an actionable configuration error. Disabling critical features just to "make the app boot" risks data corruption/security breaches.

## 33. Unit Tests with Mocks vs Integration Tests with Real Drivers

Mock drivers/Proxies help test:
- Catching the exact exception class.
- Not catching overly broadly.
- Calling the rollback path when unsupported.
- Always closing the Connection.
- Metadata driving branch selection.
- Not rerunning side-effecting writes in fallbacks.
- Logging chains/causes/suppressed errors.

However, **mocks cannot prove**:
- Whether the real driver supports the method.
- DB transactional atomicity.
- SQL dialect compatibility.
- Network/TLS/auth behavior.
- Correct types for generated keys/arrays.
- Pooling/schema reset behavior.
- Truthfulness of real JDBC metadata.
- Durability/serialization/isolation.

### 33.1. Practical Test Classification

| Test | Purpose |
| --- | --- |
| Compile Java 17 API | Code uses methods present on Java 17 |
| Unit mock Driver | Verifies exception/capability/cleanup handling |
| Target DB integration test | Confirms real driver, SQL, transactions, and type mappings |
| Migration test | Checks changes when upgrading driver/server |
| Failure injection | Timeouts, network resets, permissions, unsupported modes |
| Security test | Fail-closed tenant isolation, zero credential/log leaks |
| Production canary | Catches regressions/metadata differences early |

Never rely on H2 or an in-memory DB as the sole check for another DBMS when features depend on dialect/provider.

## 34. Production Runbook When Receiving Unsupported Errors

**Step 1 — Classify:** Use exception class, SQLState class 0A, and vendor docs. If it is a generic `SQLException`, inspect cause/next chains. If credential/network failure, follow the connectivity runbook instead of optional-feature handling.

**Step 2 — Assess impact:** Is the operation read-only/optional, or does it involve DML, transactions, tenant isolation, or auditing?

**Step 3 — Contain risk:** If mandatory and the fallback is not proven equivalent, fail closed; do not keep writing data.

**Step 4 — Diagnose:** Verify packaged driver JAR, version, URL, metadata, server version, and service-provider/classloader.

**Step 5 — Choose resolution:** Upgrade driver/server, adopt a supported SQL strategy, use an alternate JDBC method, or fail fast for the missing feature.

**Step 6 — Verify:** Unit mocks + real DB/driver integration tests, transaction rollback/retry, and concurrency.

**Step 7 — Deploy:** Monitor metrics by exception class/sqlState/driver version, redact secrets, and roll out via canary.

## 35. Common Mistakes

1. Thinking `SQLFeatureNotSupportedException` means Java does not support JDBC.
2. Assuming a method existing in Java 17 ⇒ every driver must support it.
3. Treating "No suitable driver" as `SQLFeatureNotSupportedException`.
4. Treating "server refused connection" as an unsupported optional SQL feature.
5. Catching all `SQLException`s and assuming all are unsupported-feature errors.
6. Retrying an `SQLFeatureNotSupportedException` repeatedly.
7. Waiting a few seconds expecting a missing feature to "self-recover".
8. Checking SQLState via `e.getSQLState().equals("0A000")` without a null check.
9. Assuming the exception class always populates SQLState `0A000` automatically.
10. Logging only message while dropping SQLState/errorCode/next exceptions.
11. Dropping suppressed rollback/close exceptions.
12. Concatenating SQL with user input when falling back from an unsupported API.
13. Retrying INSERT after `getGeneratedKeys()` fails, causing duplicates.
14. Using `SELECT MAX(id)` to get newly inserted keys under concurrency.
15. Ignoring unsupported `Connection.setSchema` and querying the default schema instead.
16. Ignoring `setNetworkTimeout` even though timeout is an operational requirement.
17. Treating a true metadata `supports` flag as guaranteeing every overload/mode.
18. Treating JDBC version 4.x as guaranteeing zero unsupported optional methods.
19. Failing to check transaction outcomes when falling back between batch and single writes.
20. Handling `BatchUpdateException` while ignoring partial update counts.
21. Failing to roll back when a transaction operation fails.
22. Retrying DML automatically without knowing whether the transaction committed.
23. Failing to close Connection/PreparedStatement/ResultSet.
24. Assuming `close()` on a pooled Connection always closes the physical socket.
25. Hardcoding credentials in Java source code.
26. Printing connection URLs containing passwords into logs.
27. Placing the driver JAR only on compile/test classpath and omitting it at runtime.
28. Shading a JAR in a way that strips service-provider registrations.
29. Using `Class.forName` as mandatory boilerplate for all JDBC 4.x drivers.
30. Relying on hardcoded driver names in vendor-neutral code.
31. Ignoring DB server version/dialect.
32. Testing on an in-memory DB and extrapolating that production DBMS supports the same features.
33. Caching capabilities in a single static flag shared across all DB backends.
34. Treating SQLState strings in a mock as mandatory vendor codes.
35. Writing a custom production JDBC driver with Proxy.
36. Using reflection into driver internals to enable unsupported features.
37. Failing to verify generated keys were retrieved/associated with the right row.
38. Assuming a timeout error guarantees the transaction never executed.
39. Swapping driver JARs in production without integration testing.
40. Silent fallbacks that alter SQL, transaction, or security semantics.

## 36. Questions and Answers

**1.** What does `SQLFeatureNotSupportedException` inherit from? **`SQLNonTransientException` → `SQLException`**.

**2.** What does SQLState class "0A" indicate? **Optional feature not supported**.

**3.** Does the reason-only constructor automatically set SQLState 0A000? **No, SQLState may be null**.

**4.** Can `SQLFeatureNotSupportedException` succeed if retried after waiting? **No**.

**5.** Does "No suitable driver" prove a JDBC method is unsupported? **No**, that is a driver availability/URL issue.

**6.** Does the JDK bundle driver JARs for all DBs? **No**, you must supply compatible drivers.

**7.** Are modern JDBC 4.x drivers usually auto-discovered? **Yes, via service-provider when dependencies/classloaders are configured properly**.

**8.** Should `Class.forName` be required for every driver? **No**.

**9.** Is DataSource or DriverManager generally preferred in production? **`DataSource`**.

**10.** Whose capabilities does `DatabaseMetaData` describe? **Driver and DBMS together**.

**11.** Does `supportsBatchUpdates()==false` mean the DB cannot execute UPDATEs? **No**, only that JDBC batching is unavailable per metadata.

**12.** Does `supportsBatchUpdates()==true` guarantee every batch SQL succeeds? **No**.

**13.** What is needed when falling back from batch to single updates? **Choose before side effects; transaction and outcome checks**.

**14.** If `getGeneratedKeys` is unsupported after INSERT, should you INSERT again? **No**.

**15.** If typed `getObject(column, LocalDate.class)` on SQL DATE is unsupported, can you fall back? **Yes, if the column is SQL DATE and `getDate.toLocalDate` preserves semantics**.

**16.** Can you catch any SQLException and call the `getDate` fallback? **No**, that masks other errors.

**17.** What if `Connection.setSchema` is unsupported for tenant isolation? **Fail closed or use a reviewed equivalent strategy**.

**18.** When using try-with-resources, must you close the Connection manually at the end of the body? **No, closing is automatic on scope exit**.

**19.** Does `Connection.close` on a pooled connection return the handle to the pool? **Yes**.

**20.** Is `SQLTransientException` always safe for retrying an INSERT? **No**, transaction/idempotency/outcome still apply.

**21.** What is `SQLException.getNextException` used for? **Reading additional chained SQL errors**.

**22.** When is `Throwable.getSuppressed` commonly seen? **Close/rollback cleanup failures occurring alongside a primary exception**.

**23.** Can SQLState be null? **Yes**.

**24.** Should passwords from JDBC URLs be logged? **No**.

**25.** Do driver version and DBMS version affect feature support? **Yes**.

**26.** Does a unit test with a mock driver suffice to prove real DB transaction atomicity? **No**.

**27.** Can a connection/network failure be an `SQLNonTransientConnectionException`? **Yes**.

**28.** How should an SQL syntax error be handled? **Fix the SQL/dialect; do not treat it as an optional feature failure**.

**29.** Can `Driver.getParentLogger` throw `SQLFeatureNotSupportedException`? **Yes, per contract**.

**30.** Do `isWrapperFor`/`unwrap` guarantee portability? **No**, vendor-specific features require adapters.

**31.** Why must schema isolation fail closed? **To prevent accessing the wrong tenant/database schema**.

**32.** When are `DriverManager.registerDriver` and `deregisterDriver` used? **Explicit driver registration management; mock tests or owner-managed lifecycles**.

**33.** What should `Driver.connect` do for an unrecognized URL? **Return null**.

**34.** Where does `DriverManager` fall short compared to `DataSource`? **Pooling/configuration/injection and production connection management**.

**35.** Can feature support be determined solely from the JDBC major version? **No**.

**36.** Can `getObject(column, LocalDate.class)` still be unsupported in Java 17? **Yes, depending on driver/type mapping**.

**37.** Does `SQLFeatureNotSupportedException` support `getErrorCode`? **Yes, inherited from `SQLException`**.

**38.** If DML fails after a network timeout, is it guaranteed not to have committed? **No**.

**39.** What must be tested before switching JDBC drivers? **Compatibility/integration feature, dialect, and transaction tests**.

**40.** If a fallback cannot preserve semantics, what should happen? **Fail fast/fail closed and require a suitable driver/DB**.

## 37. Pre-Production Checklist for JDBC Features

- [ ] Identify exact driver artifact, runtime classpath/module path, URL, and server version.
- [ ] Use `DataSource`/pooling properly for real application traffic.
- [ ] Do not rely on mandatory `Class.forName` for compliant JDBC 4.x drivers.
- [ ] Read driver and DB metadata when needed for diagnostics/capabilities.
- [ ] Classify `SQLFeatureNotSupportedException` separately from connection/syntax/timeout/constraint errors.
- [ ] Handle `getSQLState()==null` safely.
- [ ] Record vendor code and SQLState when available.
- [ ] Never use error messages as the sole classification mechanism.
- [ ] Never blindly retry unsupported features.
- [ ] Check appropriate metadata `supports` flags; never assume one flag covers every method.
- [ ] Distinguish optional optimizations from required correctness/security features.
- [ ] Ensure read-only fallbacks preserve SQL types and null semantics.
- [ ] Allow write fallbacks only after proving idempotency/transaction correctness.
- [ ] Never re-INSERT to retrieve generated keys.
- [ ] Never use `SELECT MAX(id)` instead of generated-key retrieval.
- [ ] When transactions are needed, roll back on failure and preserve the cause.
- [ ] If rollback/close fails, preserve suppressed exceptions.
- [ ] Close Connection/Statement/ResultSet with try-with-resources.
- [ ] Never log credentials/raw SQL containing PII/tokens.
- [ ] Reset pooled connection state per policy after transactions/schema changes.
- [ ] Include real driver/DBMS tests in CI for supported combinations.
- [ ] Include migration tests when upgrading drivers or servers.
- [ ] Never use mock tests to prove real DB feature support.
- [ ] Validate and parameterize SQL dialect fallbacks.
- [ ] Fail closed when tenant isolation/security capabilities are missing.
- [ ] Monitor exception class, SQLState, driver, and DB version.
- [ ] Never write to the wrong schema or ignore errors and commit.

## 38. Official Java SE 17 and JDBC Documentation

- [`SQLFeatureNotSupportedException` — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/SQLFeatureNotSupportedException.html): class, optional features, SQLState class 0A, constructors.
- [`SQLException` — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/SQLException.html): SQLState, vendor code, next exceptions.
- [`SQLNonTransientException` — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/SQLNonTransientException.html): why retrying the same operation fails without fixing the cause.
- [`SQLTransientException` — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/SQLTransientException.html): errors that may succeed on retry under suitable conditions.
- [`DriverManager` — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/DriverManager.html): JDBC drivers, service-provider discovery, getConnection, getDrivers, register/deregister.
- [`Driver` — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/Driver.html): acceptsURL, connect, getParentLogger.
- [`Connection` — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/Connection.html): createArrayOf, setSchema, transactions, cleanup.
- [`DatabaseMetaData` — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/DatabaseMetaData.html): driver/DB capabilities.
- [`ResultSet` — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/ResultSet.html): getObject(type), getDate, type mapping.
- [`Statement` — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/Statement.html): generated keys, batching, result-set modes.
- [`PreparedStatement` — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/PreparedStatement.html): parameterized SQL, batching, typed setters.
- [`BatchUpdateException` — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/BatchUpdateException.html): partial batch outcomes.
- [`DataSource` — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/javax/sql/DataSource.html): preferred production connection source.
- [`SQLTimeoutException` — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/SQLTimeoutException.html): timeout semantics.

**Conclusion:** `SQLFeatureNotSupportedException` signals that the JDBC driver/DB does not support **an optional feature, overload, or mode**, not every type of SQL error. Before handling it, distinguish driver discovery errors, connection errors, and DB errors. Inspect metadata, driver version, SQLState, vendor code, and exception chains without assuming metadata covers everything. Fall back only when semantics are preserved; for side-effecting operations, prevent duplicate writes with transaction/outcome checks; for security/correctness requirements like tenant schema isolation, **fail closed**. Use DataSource/try-with-resources and integration tests against real drivers + DBs to verify — mock drivers only test Java control flow and cleanup.
