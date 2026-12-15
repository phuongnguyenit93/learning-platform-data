# Traversing SQLException, SQLState, Vendor Codes, and Cause Chains in JDBC

When a JDBC operation fails, `java.sql.SQLException` does not hold only a single message. It can carry an **SQLState**, a **vendor error code**, a chain of next `SQLException`s, a chain of **underlying causes**, and errors raised while closing resources. If an application logs only `e.getMessage()`, it may miss the true root cause or drop a second failure in a batch.

This knowledge **still applies in current Java 17+ and JDK 26**. `SQLException` is a standard checked exception in `java.sql`, and it also implements `Iterable<Throwable>`. Therefore, two traversal approaches are very useful: a `getNextException()` loop when you want **JDBC errors**, and `for (Throwable item : exception)` when you want to walk **SQLExceptions along with their underlying causes**. Suppressed errors during try-with-resources must be handled separately.

This lesson belongs to the **JDBC Exceptions** topic, explaining:

- How to read `getSQLState()`, `getErrorCode()`, `getClass()`, `getMessage()`, and driver/DBMS metadata.
- Distinguishing `getNextException()`, `getCause()`, `getSuppressed()`, and `SQLException.iterator()`.
- Traversing exceptions with bounds to avoid duplicate/unbounded logging; preserving cause when translating into business errors.
- Meaning of SQLState classes such as `08`, `23`, `28`, `40`, `42`, `01`; not using them as a retry guarantee.
- Handling `SQLWarning`, `BatchUpdateException`, and transient/non-transient/recoverable subclasses.
- A standalone Java 17+ example verified with `javac --release 17` and JDK 24.
- How to diagnose a real DBMS error without leaking secrets or inventing vendor error codes.

## 1. Why Does SQLException Have Multiple Error Branches?

An SQLException can represent errors across many layers: database server, JDBC driver, transaction, connection pool, network, and application. JDBC provides **dedicated links** for multiple SQLExceptions while still inheriting the features of `Throwable` in Java.

```text
SQLException root
  | SQLState=HY000, vendorCode=9001
  |
  +-- getCause() ---------------------> IOException
  |                                     "socket read stopped"
  |
  +-- getNextException() ------------> SQLIntegrityConstraintViolationException
  |                                      SQLState=23505, vendorCode=9002
  |                                      |
  |                                      +-- getCause()
  |                                      |     |
  |                                      |     v
  |                                      |   IllegalStateException
  |                                      |
  |                                      +-- getNextException()
  |                                            |
  |                                            v
  |                                     SQLTransientConnectionException
  |                                      SQLState=08006, vendorCode=9003
  |
  +-- getSuppressed() ----------------> IOException
                                        "statement close failed"
```

This is a **simulated graph** constructed using Java constructors in this lesson, not real vendor codes. The numbers `9001`, `9002`, `9003` simply let you see that each exception has its own code; they **do not represent uniform error codes across all DBMSs**.

| Relationship | Method | Meaning | Traversal Method |
| --- | --- | --- | --- |
| Next JDBC error | `getNextException()` | Links SQLExceptions belonging to the same chain. | `for` loop over `SQLException`. |
| Java cause | `getCause()` | Why the Throwable was created, possibly `IOException`/`RuntimeException`. | Loop over `Throwable` or JDBC iterator. |
| Secondary error on cleanup | `getSuppressed()` | Throwables retained when a primary failure occurs. | Traverse `Throwable[]` separately. |
| Combined SQLExceptions and causes | `SQLException.iterator()` | Returns `Iterator<Throwable>` walking SQLExceptions and their underlying causes. | `for (Throwable t : e)`. |

**Important:** the three link types **do not mean the same thing**. `getNextException()` is not the root cause; `getCause()` does not walk sibling JDBC errors; and `getSuppressed()` is not automatically included in the JDBC iterator's output.

## 2. APIs to Know

| API | Return Value | Notes |
| --- | --- | --- |
| `getMessage()` | `String` | Error description; may be `null` or contain sensitive data. |
| `getSQLState()` | `String` | SQLState; may be `null` if driver/framework does not supply one. |
| `getErrorCode()` | `int` | Vendor-specific code; may be `0` when not supplied. |
| `getNextException()` | `SQLException` | Next exception or `null`. |
| `setNextException(SQLException)` | `void` | **Appends to the end** of the JDBC chain. |
| `iterator()` | `Iterator<Throwable>` | SQLExceptions and causes in the chain. |
| `getCause()` | `Throwable` | Inherited from `Throwable`. |
| `getSuppressed()` | `Throwable[]` | Suppressed errors, typically from cleanup. |
| `getClass()` | `Class<?>` | Java subclass of the error. |
| `printStackTrace()` | `void` | Useful in tests, but data must be restricted in production. |

Constructors taking reason, SQLState, vendor code, and cause create exceptions with complete metadata. Creating just `new SQLException("some error")` leaves SQLState `null` by default and vendor code typically `0`. That **does not mean the SQL operation succeeded**.

### 2.1. SQLException Is a Checked Exception

A JDBC method typically `throws SQLException`. Applications handle it via:

```java
// Snippet assuming a configured DataSource dataSource.
try (Connection connection = dataSource.getConnection()) {
    // Work with JDBC.
} catch (SQLException ex) {
    // Read properties and decide handling.
    throw new IllegalStateException("Database operation failed", ex);
}
```

Keeping `ex` as the **cause** when wrapping preserves the entire SQLException graph (including next exceptions on root). Never just do `throw new RuntimeException(ex.getMessage())`, because doing so drops the cause, stack trace, SQLState, and vendor code.

## 3. SQLState: Standardized String Error Code

SQLState usually has **5 characters**: the first two characters are the **class** (error group), and the last three are the **subclass** (details). JDBC uses X/Open or SQL standard codes depending on the driver. Do not parse SQLState as an integer: some codes start with `0` and some contain letters.

```java
// Snippet inside a method with SQLException ex.
String state = ex.getSQLState();
String group = state != null && state.length() == 5
        ? state.substring(0, 2) : "unknown";
```

For `"23505"`, class = `"23"`, subclass = `"505"`. For `"08006"`, class = `"08"`, subclass = `"006"`. For `"HY000"`, class = `"HY"`. All must be kept as `String`.

### 3.1. Common Classes

| SQLState Class | General Meaning | Key Point to Remember |
| --- | --- | --- |
| `00` | Successful completion | Do not replace `null` with `00000` when the driver provides no state. |
| `01` | Warning | Usually inspect `SQLWarning` as well. |
| `02` | No data | `ResultSet.next()==false` does not mean an SQLException is thrown. |
| `08` | Connection exception | Do not infer safe retry if the transaction outcome is unclear. |
| `22` | Data exception | Conversion/value/type error; inspect detailed code. |
| `23` | Integrity constraint violation | Duplicate key, foreign key, check constraint… |
| `28` | Invalid authorization specification | Check access/credentials; do not log passwords. |
| `40` | Transaction rollback | Deadlock/serialization/rollback; consider retrying **entire transaction**. |
| `42` | Syntax error or access rule violation | Could be schema, privileges, or syntax, not just an SQL typo. |
| `HY` | X/Open/ODBC-style diagnostics, like `HY000` | Do not assume all vendors share the same semantics. |

**Do not hardcode a single “SQLState → retry count” table for all DBMSs.** The same SQLState class may be represented by different subclasses across drivers; vendor-specific codes, Java subclasses, and transaction context matter just as much.

### 3.2. When SQLState Is Null or Not Length 5

Do not write:

```java
// Wrong if state == null:
String family = ex.getSQLState().substring(0, 2);
```

Use a safe helper:

```java
static String stateClass(SQLException error) {
    String state = error.getSQLState();
    return state != null && state.length() == 5
            ? state.substring(0, 2) : "unknown";
}
```

An SQLState other than 5 characters can come from code creating exceptions via non-standard constructors or unusual driver data. Log it as information to investigate rather than trimming/padding strings and erasing abnormal signals.

## 4. Vendor Error Code: Specific to Each DBMS/Driver

`SQLException.getErrorCode()` returns an integer `int`, defined by the vendor. It **is not a global JDBC code**.

```java
// Snippet inside catch(SQLException ex):
System.out.println("state=" + ex.getSQLState());
System.out.println("vendorCode=" + ex.getErrorCode());
```

Things to avoid:

- `getErrorCode() == 0` does not mean the database succeeded: many constructors default to `0`.
- Identical numeric codes from PostgreSQL/MySQL/SQL Server/Oracle Database must not be assumed to mean the same thing.
- Do not conclude which SQLState class a vendor code belongs to without checking driver documentation.
- Do not build business rules by searching substrings in the English message of an SQLException.
- When upgrading a JDBC driver or database, run regression tests on error coding.

A diagnostic event should capture **DBMS name/version, JDBC driver name/version, SQLState, vendor code, Java exception class, and operation name**. When logging, never record raw JDBC URLs with passwords or SQL bind parameters containing PII.

### 4.1. Two Errors in the Same Chain Can Have Different SQLState/Vendor Codes

A root error often reports only `"batch failed"`/`"connection failed"`, while `getNextException()` holds the more specific constraint, SQL conversion, or timeout error. Therefore, traverse **each node**, not just the root.

## 5. Traversing SQLException.getNextException()

`SQLException.getNextException()` returns the SQLException linked via `setNextException()`. Traversal code:

```java
// Snippet placed inside catch(SQLException ex).
for (SQLException current = ex;
     current != null;
     current = current.getNextException()) {

    System.out.println("type=" + current.getClass().getName());
    System.out.println("SQLState=" + current.getSQLState());
    System.out.println("vendorCode=" + current.getErrorCode());
}
```

Each node can carry its own SQLState and vendor code. Do not replace this loop with `for(Throwable cause=ex.getCause();...)` if your goal is finding JDBC next exceptions.

### 5.1. setNextException Appends to the End of the Chain

```java
SQLException root = new SQLException("root", "HY000", 10);
SQLException a = new SQLException("first", "23505", 20);
SQLException b = new SQLException("second", "08006", 30);
root.setNextException(a);
root.setNextException(b);

// root -> a -> b
// root.getNextException() == a
// a.getNextException() == b
```

`setNextException` **does not overwrite node a** when adding b. In ordinary applications, you **read** the chain produced by the driver; `setNextException` is primarily for drivers/frameworks or unit tests.

### 5.2. Defensive Traversal for Loggers

A logger collecting errors across multiple vendors should impose a **node limit and identity tracking** to avoid oversized logs or getting stuck on a malformed graph. This is an application policy, **not a JDBC limitation**.

```java
// Helper snippet inside a class; requires imports java.util.Set,
// java.util.Collections, and java.util.IdentityHashMap.
static void logNextChainSafely(SQLException root) {
    Set<SQLException> visited =
            Collections.newSetFromMap(new IdentityHashMap<>());
    int count = 0;
    for (SQLException current = root;
         current != null && count < 64;
         current = current.getNextException()) {
        if (!visited.add(current)) {
            System.out.println("duplicate/cyclic SQL exception node");
            return;
        }
        count++;
        System.out.println(current.getClass().getSimpleName()
                + " state=" + current.getSQLState()
                + " code=" + current.getErrorCode());
    }
}
```

`IdentityHashMap` compares object identity. The limit `64` is an illustrative choice. In production, explicitly indicate when a chain was truncated rather than pretending all diagnostics were printed.

## 6. Traversing with SQLException.iterator()

`SQLException implements Iterable<Throwable>`. Hence the following code is valid in Java 17+:

```java
for (Throwable item : ex) {
    if (item instanceof SQLException sql) {
        System.out.println("state=" + sql.getSQLState());
        System.out.println("code=" + sql.getErrorCode());
    } else {
        System.out.println("causeType=" + item.getClass().getName());
    }
}
```

**The element type is `Throwable`, not `SQLException`.** Writing `for (SQLException item : ex)` will not compile because the iterator's generic type does not match.

Per Java SE 26 Javadoc, the iterator traverses **each SQLException in the chain along with its underlying causes (if any)**. For example, a root with cause IOException, next SQLException with cause IllegalStateException, and a final next with no cause produces the sequence:

```text
SQLException root
IOException cause of root
SQLException next #1
IllegalStateException cause of next #1
SQLException next #2
```

**Suppressed exceptions are not automatically included in this sequence.** If you need resource-closing errors, read `getSuppressed()` separately.

### 6.1. When to Choose iterator vs getNextException?

- Need only SQLState/vendor code of JDBC errors: use an explicit `getNextException()` loop, with static type `SQLException`.
- Need to also find `IOException`, `IllegalStateException`, or driver-inserted causes: use `for(Throwable t : ex)`.
- Need to inspect cleanup failures: traverse `getSuppressed()` on root and key Throwables.
- If using both iterator **and** next/cause loops for logging, note that the same exception will appear multiple times. Do not double-count them as separate incidents.

### 6.2. Cause Is Not Necessarily an SQLException

`getCause()` has type `Throwable`. It can be `IOException`, `RuntimeException`, or any valid `Throwable` subclass. Therefore, never force-cast:

```java
// Wrong if cause is not an SQLException:
SQLException cause = (SQLException) ex.getCause();
```

Check the type and use `instanceof` when you need SQL-specific fields.

## 7. Suppressed Exceptions with try-with-resources

`Throwable.getSuppressed()` returns secondary errors attached via `addSuppressed()`. In try-with-resources, an error from the `try` body can be primary, while errors from `close()` on `ResultSet`, `Statement`, or `Connection` can be suppressed.

```java
// Integration snippet requiring a real DataSource:
try (Connection connection = dataSource.getConnection();
     Statement statement = connection.createStatement()) {
    statement.executeUpdate("UPDATE sample SET value = 1");
} catch (SQLException primary) {
    for (Throwable suppressed : primary.getSuppressed()) {
        // Log type/cause per security policy; do not log secrets.
    }
    throw primary;
}
```

A suppressed error **does not replace the primary**, nor is it `getNextException()`. If you log only the root SQLState and ignore suppressed errors, you may miss a failing `close()`.

**Do not call `getSuppressed()` on root alone and conclude the whole graph has no other suppressed errors**: causes or next SQLExceptions can also carry their own suppressed errors. For a full audit, a graph walker with an identity set and depth limit must inspect each Throwable node.

## 8. Complete Java 17+ Example: Next Chain, Iterator, Cause, Suppressed

The following program **requires no database**. It explicitly builds a root SQLException, attaches two subsequent SQLExceptions, adds causes/suppressed, and prints properties to observe traversal order. It also constructs `SQLWarning` and `BatchUpdateException` to test related APIs.

The SQLStates `HY000`, `23505`, `08006` and vendor codes `9001/9002/9003` in the demo are **invented by the code**; there is no claim that every DBMS returns these exact codes in the described situations.

### 8.1. File `SQLExceptionChainDemo.java`

```java
import java.io.IOException;
import java.sql.BatchUpdateException;
import java.sql.SQLException;
import java.sql.SQLIntegrityConstraintViolationException;
import java.sql.SQLTransientConnectionException;
import java.sql.SQLWarning;
import java.sql.Statement;
import java.util.Arrays;

public final class SQLExceptionChainDemo {
    private static String sqlStateClass(SQLException error) {
        String state = error.getSQLState();
        return state != null && state.length() == 5
                ? state.substring(0, 2) : "unknown";
    }

    private static void check(String name, boolean ok) {
        if (!ok) throw new AssertionError(name);
        System.out.println(name + "=PASS");
    }

    public static void main(String[] args) {
        SQLException root = new SQLException(
                "write failed", "HY000", 9001,
                new IOException("socket read stopped"));
        SQLException duplicate = new SQLIntegrityConstraintViolationException(
                "duplicate key", "23505", 9002,
                new IllegalStateException("unique-key collision"));
        SQLException temporary = new SQLTransientConnectionException(
                "connection unavailable", "08006", 9003);

        root.setNextException(duplicate);
        root.setNextException(temporary);
        root.addSuppressed(new IOException("statement close failed"));

        int nextCount = 0;
        for (SQLException current = root; current != null;
             current = current.getNextException()) {
            System.out.println("next[" + nextCount + "]="
                    + current.getClass().getSimpleName()
                    + "|SQLState=" + current.getSQLState()
                    + "|class=" + sqlStateClass(current)
                    + "|vendorCode=" + current.getErrorCode());
            nextCount++;
        }

        int iteratorCount = 0;
        for (Throwable item : root) {
            String kind = item instanceof SQLException sql
                    ? "SQLException:" + sql.getSQLState()
                    : item.getClass().getSimpleName();
            System.out.println("iter[" + iteratorCount + "]=" + kind);
            iteratorCount++;
        }

        check("nextCount", nextCount == 3);
        check("iteratorCount", iteratorCount == 5);
        check("rootCause", root.getCause() instanceof IOException);
        check("suppressedCount", root.getSuppressed().length == 1);
        check("lastNext", duplicate.getNextException() == temporary);

        SQLWarning warning = new SQLWarning("nonfatal notice", "01000", 7001);
        warning.setNextWarning(new SQLWarning("second notice", "01004", 7002));
        check("warningChain", "01004".equals(
                warning.getNextWarning().getSQLState()));

        BatchUpdateException batch = new BatchUpdateException(
                "batch incomplete", "23000", 9010,
                new long[] {1, Statement.EXECUTE_FAILED, Statement.SUCCESS_NO_INFO},
                new IOException("batch operation aborted"));
        System.out.println("batchCounts="
                + Arrays.toString(batch.getLargeUpdateCounts()));
        check("batchCountsLength", batch.getLargeUpdateCounts().length == 3);
    }
}
```

### 8.2. Compile and Run

```bash
javac --release 17 -encoding UTF-8 SQLExceptionChainDemo.java
java SQLExceptionChainDemo
```

Executed with those exact two commands on JDK 24 (Java 17 compile target), needing no vendor JDBC driver or DBMS.

### 8.3. Verified Exact Stdout

```text
next[0]=SQLException|SQLState=HY000|class=HY|vendorCode=9001
next[1]=SQLIntegrityConstraintViolationException|SQLState=23505|class=23|vendorCode=9002
next[2]=SQLTransientConnectionException|SQLState=08006|class=08|vendorCode=9003
iter[0]=SQLException:HY000
iter[1]=IOException
iter[2]=SQLException:23505
iter[3]=IllegalStateException
iter[4]=SQLException:08006
nextCount=PASS
iteratorCount=PASS
rootCause=PASS
suppressedCount=PASS
lastNext=PASS
warningChain=PASS
batchCounts=[1, -3, -2]
batchCountsLength=PASS
```

**16 stdout lines total; all assertions PASS.**

### 8.4. Result Analysis

- `next[0..2]` shows root → duplicate exception → temporary connection exception; `setNextException` appends to the end.
- `iter[0..4]` shows the iterator interleaving each SQLException with its cause, in exact verified order: root, IOException, duplicate, IllegalStateException, temporary.
- `nextCount=PASS` proves there are exactly three SQLExceptions in the next chain, **without counting causes**.
- `iteratorCount=PASS` proves the iterator visits five Throwable objects, including **two causes**.
- `rootCause=PASS` and `suppressedCount=PASS` distinguish cause from suppressed.
- `lastNext=PASS` confirms `duplicate.getNextException()==temporary`.
- `warningChain=PASS` verifies `SQLWarning.getNextWarning()`.
- `batchCounts=[1, -3, -2]` are JDBC constants, not negative row counts. The -3/-2 markers are explained separately in section 10.

Do not treat this stdout as the output of a real database: all SQLException objects were constructed in the program.

## 9. SQLWarning: Warnings That Are Usually Not Thrown

`SQLWarning extends SQLException`, yet JDBC typically **attaches warnings to Connection/Statement/ResultSet** so applications can read them without failing the main operation.

Available methods:

- `Connection.getWarnings()` and `clearWarnings()`.
- `Statement.getWarnings()` and `clearWarnings()`.
- `ResultSet.getWarnings()` and `clearWarnings()`.
- `SQLWarning.getNextWarning()` and `setNextWarning()`.

Example with an open `Statement`:

```java
SQLWarning warning = statement.getWarnings();
for (SQLWarning current = warning;
     current != null;
     current = current.getNextWarning()) {
    System.out.println(current.getSQLState());
    System.out.println(current.getErrorCode());
}
statement.clearWarnings();
```

This is an **integration snippet**, not a standalone program; `statement` must be a real open JDBC Statement. Read warnings before clearing them. Having an `SQLWarning` does not mean throwing an `SQLException`, though in import/data-processing systems warnings can indicate conversions, truncation, or unexpected behavior.

`DataTruncation` extends `SQLWarning`, yet whether truncated data is reported as a warning or exception varies by driver/DBMS. Do not rely solely on caught exceptions to claim no data truncation occurred.

## 10. BatchUpdateException and Update Counts

`BatchUpdateException extends SQLException`, used when a JDBC batch encounters errors. Besides `getSQLState()` and `getErrorCode()`, it provides:

- `getUpdateCounts()` returning `int[]`.
- `getLargeUpdateCounts()` returning `long[]`, recommended with `executeLargeBatch()` or when row counts may exceed `Integer.MAX_VALUE`.

Two JDBC constants:

| Constant | Value | Meaning |
| --- | --- | --- |
| `Statement.SUCCESS_NO_INFO` | `-2` | Command succeeded, but the driver did not provide a row count. |
| `Statement.EXECUTE_FAILED` | `-3` | Command failed (usually in batches where the driver continues after failure). |

In the demo, `batchCounts=[1, -3, -2]` means one command affected 1 row, one command failed, and one command succeeded with unknown row count. It **does not** mean “1 minus 3 minus 2 = -4 rows”.

```java
// Snippet inside catch(BatchUpdateException ex):
long[] counts = ex.getLargeUpdateCounts();
for (int i = 0; i < counts.length; i++) {
    long c = counts[i];
    if (c == Statement.EXECUTE_FAILED) {
        System.out.println("batch[" + i + "]: FAILED");
    } else if (c == Statement.SUCCESS_NO_INFO) {
        System.out.println("batch[" + i + "]: SUCCESS_NO_INFO");
    } else {
        System.out.println("batch[" + i + "]: rows=" + c);
    }
}
```

A JDBC driver may **stop** or **continue** after a failing command; if it stops, the counts array may contain only commands processed before the failure. If it continues, `EXECUTE_FAILED` markers may appear. Do not infer that the entire batch rolled back automatically just because `BatchUpdateException` was thrown; transaction/autoCommit policy still governs commit/rollback.

**`getNextException` is the error chain**, while `getLargeUpdateCounts` is data about **the commands**. Do not use the count of chained exceptions in place of the number of failed rows.

## 11. SQLException Subclasses and Retry Decisions

Current JDBC subclasses include:

| Type | Meaning | Handling to Consider |
| --- | --- | --- |
| `SQLTransientException` | Error that may succeed on retry without changing app-level state. | Retry only if operation is safe/idempotent, with backoff and retry budget. |
| `SQLTransientConnectionException` | Transient connection issue, often SQLState class 08. | Check connection and transaction outcome; do not blind-retry writes. |
| `SQLNonTransientException` | Identical retry will not resolve it until the cause is fixed. | Fix SQL/schema/permission/data/config. |
| `SQLIntegrityConstraintViolationException` | Constraint violation, often class 23 or vendor-specific. | Handle duplicate/foreign key/check in business logic. |
| `SQLSyntaxErrorException` | Syntax or access rule, often class 42 or vendor-specific. | Fix SQL/schema/privileges. |
| `SQLInvalidAuthorizationSpecException` | Authentication/authorization, often class 28. | Verify credentials/permissions securely. |
| `SQLRecoverableException` | Requires recovery steps to have a chance of running again. | At minimum close broken connection and acquire a new one; may retry entire transaction. |
| `SQLTimeoutException` | JDBC/statement operation timed out. | Outcome may be unclear; do not immediately repeat writes. |
| `SQLTransactionRollbackException` | Transaction rollback error (often class 40). | May retry entire transaction under an appropriate policy. |
| `SQLDataException` | Data/type/conversion error. | Check input and SQL schema. |
| `SQLFeatureNotSupportedException` | Driver does not support a JDBC feature. | Use a supported feature; identical retry does not help. |

**Do not make retry decisions based solely on a two-character SQLState.** A driver may throw a generic `SQLException` instead of a specific subclass, or use a vendor-specific SQLState. When a connection drops after a write statement, the application may not know whether the DB committed (*ambiguous commit outcome*). Retrying without an idempotency key can cause duplicate writes.

`SQLRecoverableException` per Javadoc requires recovery steps; at minimum closing the current connection and opening another. Retrying the entire transaction may be appropriate, but is not the default for every system.

### 11.1. Never Retry Infinitely

```java
// WRONG illustration — pseudocode, never put in real code:
while (true) {
    try {
        writeToDatabase();
        break;
    } catch (SQLException ex) {
        // Does not check error type, idempotence, or transaction outcome.
    }
}
```

A real retry policy must identify recoverable errors, maximum attempts and wait duration, backoff/jitter, idempotency, transaction state, circuit breaker, and recovery on broken connections.

## 12. A Safe Catch Pattern in Real Applications

```java
// Snippet requiring DataSource dataSource, long accountId,
// and table account(id,status) in a real database:
try (Connection connection = dataSource.getConnection();
     PreparedStatement ps = connection.prepareStatement(
             "UPDATE account SET status = ? WHERE id = ?")) {
    ps.setString(1, "ACTIVE");
    ps.setLong(2, accountId);
    ps.executeUpdate();
} catch (SQLException ex) {
    // Log SQLState, vendor code, JDBC next/cause graph with redaction.
    reportJdbcFailure(ex);
    throw new IllegalStateException("Cannot update account", ex);
}
```

`reportJdbcFailure` is an assumed application helper, not a JDBC method. This snippet **does not run standalone** without a real DataSource/schema/helper. Preserve the exception as cause when wrapping; do not do:

```java
// Wrong because it loses the exception graph:
throw new IllegalStateException(ex.getMessage());
```

### 12.1. Structured Logging Suggestions

An event can contain:

```text
event=jdbc.operation.failed
operation=update-account
exceptionType=java.sql.SQLIntegrityConstraintViolationException
sqlState=23505
sqlStateClass=23
vendorErrorCode=[vendor-specific]
database=[database-product/version]
driver=[jdbc-driver/version]
correlationId=[safe-request-id]
```

Values in brackets must be supplied by the real system; this is a **log template**, not stdout from an execution. Do not log passwords, tokens, raw SQL bind parameters, access tokens, or connection URLs containing credentials.

If `getMessage()` or stack trace logging is needed, send it to a sink with proper access controls, redaction, and rate limiting. Vendor errors can embed SQL literals or sensitive data in the message.

### 12.2. When Collecting the Entire Exception Graph

An in-depth logger can:

1. Traverse next exceptions with an identity set + node limit.
2. For each SQLException, record class, SQLState, and vendor code.
3. Traverse the cause chain or use the JDBC iterator in standard order.
4. Traverse `getSuppressed()` for root and important Throwables.
5. Never count the same Throwable object twice.
6. Truncate and mark the graph if the limit is exceeded.
7. Never mutate the chain via `setNextException`/`initCause`.
8. Protect text fields; never render the raw exception graph to a public API.

In many cases, passing the original `SQLException` object to a logging framework alongside structured attributes is sufficient; there is no need to write a complex custom Throwable graph serializer.

## 13. Diagnosing JDBC Errors with a Checklist

When receiving a real SQLException, check in order:

1. **Which operation failed?** `connect`, `prepareStatement`, `executeQuery`, `executeUpdate`, `executeBatch`, `commit`, `rollback`, or `close`?
2. **Which subclass?** Generic `SQLException`, `SQLTransientException`, `BatchUpdateException`, or a vendor subclass?
3. **Is SQLState valid?** Is it `null`? Which group do the first two characters belong to?
4. **What is the vendor code?** Is it `0`? Which DB vendor/version mapping does it correspond to?
5. **Are there next exceptions?** Traverse `getNextException()` for each SQLException and its codes.
6. **Is there a cause chain?** Does `getCause()` hold an IOException/driver exception or deeper error?
7. **Are there suppressed errors?** Did a `close`/resource cleanup error complicate investigation?
8. **Are there warnings?** If a job has truncated/converted data, read `getWarnings`.
9. **Are there batch counts?** With BatchUpdateException, inspect `getLargeUpdateCounts` and driver policy.
10. **Did the transaction definitely roll back/commit?** If the outcome is ambiguous, do not indiscriminately retry writes.
11. **Does the connection need replacing?** If SQLRecoverableException or unhealthy connection.
12. **Can it be logged without leaking data?** Use redaction, correlation IDs, and secure logs.

### 13.1. Network Errors and Uncertain Commit Outcomes

If a client sends COMMIT and loses connection before receiving a reply, the exception may report a connection error, yet **does not prove the server did not commit**. An SQLState class `08` does not eliminate the risk of duplicate writes. For payments/orders/critical transactions, idempotency keys, unique constraints, transaction reconciliation, or the outbox pattern are essential.

SQLState/vendor code aid technical diagnostics, not replace business transaction semantics.

### 13.2. Information to Include in Incident Reports

- Timestamp, correlation ID, operation name.
- DBMS/version, driver/version, JDK version, connection pool context.
- Java exception subclass and SQLState/vendor code of each important node.
- Cause/suppressed types.
- Transaction boundary and retry attempts (controlled).
- Whether the error occurred at prepare/execute/commit/close or at the network layer.
- Verified solution/mitigation rather than guessing from messages.

Never include secrets, tokens, PII, full SQL data, or raw credentials in reports.

## 14. Testing with a Real DBMS — Do Not Mistake Mock Codes for Vendor Codes

The example in section 8 builds exceptions **via Java constructors**, so it verifies API structure, **not actual database SQLStates**. When regression tests against a specific DBMS are needed:

| Case | Test Environment | What to Record |
| --- | --- | --- |
| Unique constraint violation | Sandbox table with UNIQUE index | Subclass, SQLState, vendor code, next/causes. |
| Foreign key violation | Sandbox table with FK | Same; do not assume code matches unique. |
| SQL syntax/access | Intentionally invalid SQL in sandbox | Class `42` or observed vendor code. |
| Authorization failure | Test user with restricted privileges | SQLState/vendor; do not log password. |
| Network interruption | Controlled fault injection | Cause chain, connection health, outcome ambiguity. |
| Batch partial failure | Batch containing one failing command | BatchUpdateException counts, whether execution continues after failure. |
| Transaction rollback | Safely constructed deadlock/serialization | SQLState 40/subclass, rollback and retry policy. |
| Warning/truncation | Schema/config producing warning | SQLWarning/getNextWarning, raw data correctness. |
| Resource close error | Test double or mock driver | getSuppressed preserves primary. |

Never run deadlock/network faults on a production database. For each result, record DBMS + version + driver + version + schema + operation + observed SQLState/vendor. If the driver does not report the expected class, record the real result rather than modifying the test to force a match with another vendor.

## 15. Common Mistakes

| Mistake | Why Wrong | Right Approach |
| --- | --- | --- |
| Logging only `getMessage()` | Missing SQLState, vendor code, chain, cause, suppressed. | Log with structure and context. |
| `getNextException()==getCause()` | Two different relationships. | Traverse separately or use iterator for SQL+cause. |
| Inspecting only root SQLState | Later nodes carry more specific codes. | Traverse full next chain. |
| Inspecting only cause and forgetting next | Many SQLExceptions are not in the cause chain. | Use `getNextException`. |
| Assuming iterator includes suppressed | Not true. | Traverse `getSuppressed()` separately. |
| `for(SQLException e : root)` | Iterator returns `Throwable`. | Use `for(Throwable t : root)`. |
| Assuming SQLState is always 5 chars and non-null | Can be `null` or non-standard. | Validate before substring. |
| Parsing SQLState as int | Loses leading zeros; `HY000` fails to parse. | Keep as String. |
| Treating vendor code `0` as success | May simply mean no code was supplied. | Check driver info. |
| Same vendor code across all databases | Namespace is vendor-dependent. | Combine with DBMS/driver/version. |
| Retrying all class 08/40 errors | Outcome may be unknown or operation non-idempotent. | Retry policy and transaction logic. |
| Dropping cause when wrapping | Loses stack trace and SQL context. | Wrap using cause-accepting constructor. |
| Assuming SQLWarning throws automatically | Warnings are typically stored on JDBC objects. | Read `getWarnings()`. |
| Treating `-2` or `-3` as negative row counts | These are batch markers. | Use `Statement` constants. |
| Assuming batch failure auto-rolls back | Not guaranteed by JDBC. | Manage transactions explicitly. |
| Ignoring suppressed | Drops cleanup error info. | `getSuppressed()`. |
| Printing raw JDBC URL or SQL bind values | Leaks secrets/PII. | Redact and control access. |
| Unbounded logging on long chains | Adds load and obscures root error. | Cap depth/count. |
| Hardcoding English exception messages | Messages vary by driver/version/locale. | Use subclass/state/vendor/context. |

## 16. Checklist for Java JDBC Applications

- [ ] Read and log `getClass()`/`getSQLState()`/`getErrorCode()` of the root?
- [ ] Distinguish null SQLState and vendor code `0`?
- [ ] Traverse `getNextException()` so linked errors are not missed?
- [ ] Read `getCause()` or use JDBC iterator with the proper `Throwable` type?
- [ ] Traverse `getSuppressed()` when close errors matter?
- [ ] When classifying state, check length 5 before substring?
- [ ] Interpret vendor codes within the specific DBMS/driver namespace?
- [ ] Avoid parsing English messages into business logic?
- [ ] Inspect `SQLTransient`/`SQLNonTransient`/`SQLRecoverable` subclasses?
- [ ] Bound retries with budget, backoff, and idempotency protection?
- [ ] Confirm transaction outcome before retrying writes?
- [ ] On `BatchUpdateException`, inspect `getLargeUpdateCounts`?
- [ ] On `SQLWarning`, read `getWarnings()` at the right time?
- [ ] Preserve original cause when wrapping exceptions?
- [ ] Bound node count, sample/redact logs, and enforce access control?
- [ ] Run Java-only tests building exception chains on the target JDK?
- [ ] Report integration tests on real DBMS/driver separately?
- [ ] Never store passwords, tokens, or sensitive data in error reports?

## 17. Practice Exercises

**A — Next chain:** add a fourth SQLException with state `"22001"`, then predict `nextCount` and `iteratorCount`. With no new cause, by how much does each increase?

**B — Cause chain:** add an IOException as the cause of IllegalStateException on `duplicate`. Does the `getNextException` loop count more items? How does the iterator loop change?

**C — Suppressed:** add a second suppressed exception to root. Why does `root.getSuppressed().length` increase while iterator count stays unchanged?

**D — Null SQLState:** create `new SQLException("unknown database problem")`. Verify `getSQLState()==null` and `getErrorCode()==0`; fix the formatter to avoid NPE.

**E — SQLState class:** try `"08006"` and `"HY000"`. Why shouldn't you use `Integer.parseInt` and why must you use `substring(0,2)`?

**F — SQLWarning:** add a third warning via `setNextWarning` and traverse `getNextWarning()`. Must an exception be thrown to observe warnings?

**G — Batch counts:** replace `getLargeUpdateCounts` with a `long[]` containing `SUCCESS_NO_INFO`/`EXECUTE_FAILED`, and write a formatter that does not interpret them as row counts.

**H — Logging:** add an identity set and limit of 32 to collect exceptions + causes + suppressed without double counting. Ensure raw messages with secrets are not logged.

**I — DB integration:** in a DBMS sandbox, intentionally violate a UNIQUE index and record observed subclass, SQLState, and vendor code. Do they match the demo's synthetic codes?

**J — Retry:** describe a COMMIT whose response was lost due to a connection drop; how do you avoid processing the order twice?

## 18. Self-Check Questions

**1.** Is `SQLException.getNextException` the same as `Throwable.getCause`? — **No.** Next links JDBC errors; cause points to the underlying cause of one Throwable.

**2.** What type does `SQLException.iterator` return? — **`Iterator<Throwable>`**. You can traverse SQLExceptions and causes with enhanced-for, not only SQLException.

**3.** Why is `getSuppressed()` needed separately? — Because SQLException's iterator does not automatically list suppressed exceptions, which usually relate to cleanup failures.

**4.** Which class does SQLState `08006` belong to? — Class `08`, connection exception group by common convention. It does not mean retry is safe for every write.

**5.** Can SQLState `HY000` be parsed as an integer? — No; SQLState is a String and can contain letters.

**6.** Does vendor error code `0` prove the operation succeeded? — No; it may simply be the default if no code was supplied.

**7.** Is `SQLWarning` always thrown? — No; usually read from `Connection/Statement/ResultSet.getWarnings`.

**8.** What do `-2` and `-3` in `BatchUpdateException.getLargeUpdateCounts` mean? — Markers `SUCCESS_NO_INFO` and `EXECUTE_FAILED`, not negative row counts.

**9.** After catching `SQLTransientConnectionException`, can you immediately retry any transaction? — No; check outcome, idempotence, connection state, and retry policy.

**10.** Why is `throw new IllegalStateException(ex.getMessage())` bad practice? — It loses cause and exception graph; use a constructor accepting `ex`.

**11.** If a JDBC driver reports an error using multiple SQLExceptions, how do you read them all? — Traverse `getNextException()` or `SQLException.iterator()`; inspect causes and suppressed separately if needed.

**12.** Did the demo prove a specific DBMS uses code `9002` for duplicate key? — No. Code 9002 was invented by the program; run integration tests against a real vendor.

## 19. Applicable Official Documentation

- [SQLException — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLException.html): `getSQLState`, `getErrorCode`, `getNextException`, `iterator`, constructors.
- [SQLException — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/SQLException.html): `--release 17` code compatibility.
- [SQLWarning — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLWarning.html): warning chain and `getNextWarning`.
- [BatchUpdateException — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/BatchUpdateException.html): counts and failure behavior.
- [Statement — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/Statement.html): `SUCCESS_NO_INFO`, `EXECUTE_FAILED`, `executeLargeBatch`.
- [SQLTransientException — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLTransientException.html): transient behavior.
- [SQLNonTransientException — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLNonTransientException.html): nontransient behavior.
- [SQLRecoverableException — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLRecoverableException.html): recovery and new connection.
- [Throwable — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Throwable.html): causes, suppressed exceptions, and stack traces.
- [java.sql package — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/package-summary.html): current JDBC subclass system.

**Remember:** `SQLException` has **SQLState**, a **vendor-specific error code**, and **getNextException** distinct from **getCause**. `SQLException.iterator()` traverses SQLExceptions together with causes, while `getSuppressed()` must be inspected separately. When handling real errors, combine exception subclass, DBMS/driver version, operation phase, transaction outcome, and security-safe logging; never retry infinitely or infer from English messages.
