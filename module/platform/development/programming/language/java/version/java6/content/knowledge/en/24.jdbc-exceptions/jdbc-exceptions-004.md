# SQLSyntaxErrorException and SQLInvalidAuthorizationSpecException in JDBC (Java 17+)

## 1. When Do These Two Exceptions Occur?

In a Java application using JDBC, errors do not appear only when the server drops the connection. Two common scenarios occur at different stages:

- **Invalid SQL statement**: SQL has syntax errors, references a nonexistent table/column, uses syntax incompatible with the DBMS dialect, or violates SQL-related access rules. JDBC has the subclass `java.sql.SQLSyntaxErrorException` for errors with SQLState **class `42`** or other cases defined by the driver vendor.
- **Invalid authentication/authorization credentials when establishing a connection**: wrong username/password, mismatched authentication configuration, expired credentials, or a login rule rejected depending on the DBMS. JDBC has the subclass `java.sql.SQLInvalidAuthorizationSpecException` for SQLState **class `28`** or cases defined by the driver vendor.

Both are **`SQLNonTransientException`s**: under JDBC classification, retrying **the exact same request under the same conditions** is not expected to succeed automatically unless the cause is fixed. Do not solve them with an infinite fast retry loop.

Both exceptions are declared in **module `java.sql`**, available since JDBC 4 and still supported in Java 17, 21, 25, and modern JDKs. There is no need for legacy APIs or custom error libraries to read the information that `SQLException` already provides.

Typical scenarios:

```text
        Java application
                |
       DataSource/DriverManager
                |
      JDBC connection handshake
                |
       credential/authentication
                |
             class 28 error
                |
    SQLInvalidAuthorizationSpecException

         Connection OK
                |
     PreparedStatement/execute
                |
      parse/bind/plan/check rules
                |
            class 42 error
                |
       SQLSyntaxErrorException
```

**Important:** the diagram helps explain common causes, **not guarantee that a given JDBC driver will throw the exact subclass** in all cases. A driver may throw a generic `SQLException` with the appropriate SQLState, or a vendor-specific exception type. You must inspect **subclass + SQLState + vendor code + driver documentation**, not just check the class name.

Lesson objectives:
1. Know the exact class hierarchy and meaning of SQLState `42`/`28`.
2. Distinguish SQL syntax errors, table access privilege errors, and connection-time authentication errors.
3. Safely read `getSQLState()`, `getErrorCode()`, `getNextException()`, and `getCause()`.
4. Catch exceptions in the right order and design realistic retry/fallback strategies.
5. Write parameterized JDBC code, configure credentials safely, and set up appropriate observability.
6. Run a standalone Java 17+ example without a database, then apply it to integration tests with a real driver.

## 2. Inheritance Hierarchy: SQLException → SQLNonTransientException

```text
java.lang.Exception
  |
  +-- java.sql.SQLException
          |
          +-- java.sql.SQLNonTransientException
                   |
                   +-- SQLSyntaxErrorException
                   |
                   +-- SQLInvalidAuthorizationSpecException

Other branches of SQLException:
  +-- SQLTransientException       (an error group that may be retried)
  +-- SQLRecoverableException     (requires recovery steps)
  +-- SQLWarning                  (warning)
```

The two classes in this topic **do not extend SQLException directly**; they extend `SQLNonTransientException`, which itself extends `SQLException`.

| Class | Group | General Meaning |
| --- | --- | --- |
| `SQLException` | Root | Data access/JDBC error with SQLState, vendor code, and chain. |
| `SQLNonTransientException` | Non-temporary per contract | Fix the condition/cause before retrying. |
| `SQLSyntaxErrorException` | Non-transient | SQLState class `42` or vendor-specified condition; issue with SQL statement/access rules. |
| `SQLInvalidAuthorizationSpecException` | Non-transient | SQLState class `28` or vendor-specified condition; invalid credential/authorization when establishing connection. |
| `SQLTransientException` | Potentially temporary | Same operation may succeed on retry if conditions change naturally, though still needs a bounded policy. |
| `SQLRecoverableException` | Requires recovery | May need to recreate connection or restore state before retrying the entire transaction. |

**The word “non-transient” does not mean “permanent incident”.** After fixing SQL, completing a migration, granting proper privileges, or rotating valid credentials, the operation can succeed. It means **retrying as-is without fixing the cause** is not considered an appropriate handling strategy.

Nor should you infer the reverse: if a driver only throws a generic `SQLException`, you cannot conclude the error is transient. **Runtime subclass** and **actual retryability** are two different pieces of information.

### 2.1. Constructors of the Two Classes

Both classes have common constructors:

```java
new SQLSyntaxErrorException(
        "Invalid SQL", "42601", 0);

new SQLInvalidAuthorizationSpecException(
        "Invalid credentials", "28P01", 0);
```

This is a **snippet to construct simulated errors**, not errors produced by a driver. The SQLStates follow common PostgreSQL conventions: `42601` relates to syntax error, `28P01` relates to invalid password. These strings are **not mandatory outputs of every DBMS**. `vendorCode=0` is passed directly into the constructor rather than being a default code expected from a failing database.

Besides the three-argument constructor, there is an overload taking `Throwable cause`:

```java
new SQLSyntaxErrorException(
        "Database rejected SQL", "42000", 101, cause);
```

This is a snippet assuming `Throwable cause` already exists; not a standalone Java file. `reason` is the diagnostic message, `SQLState` is usually five characters, `vendorCode` is a vendor-defined number, and `cause` holds the underlying error. Instantiating a subclass yourself does not make the JDBC engine execute SQL or check credentials.

## 3. SQLSyntaxErrorException: SQLState Class 42

According to Java SE 17/25 Javadoc, `SQLSyntaxErrorException` is a subclass of `SQLNonTransientException` used when **SQLState class is `42`** or under vendor-specific conditions.

**SQLState class** is the first two characters of the SQLState string. In standard SQL conventions, class `42` is typically described as **“syntax error or access rule violation”**. Therefore, in application handling, this group is broader than the phrase “SQL typo” suggested by the Java class name.

Examples:
- `SELECT` missing a keyword, comma, parenthesis, or having an invalid expression.
- Querying the wrong column/table/schema after a migration change.
- SQL dialect mismatch: syntax valid on DBMS A but invalid on B.
- SQL statement rejected due to an **SQL access rule** or missing table/view privilege as represented by the driver.
- Referencing an object hidden or nonexistent for the current principal.
- Application-generated query using wrong quote/identifier style for the dialect.

**Do not claim every missing-table or missing-privilege error belongs to class `42` across all drivers.** DBMSs often have varied error codes and subclass mappings; a driver may throw a generic `SQLException` or another type even when SQLState starts with `42`.

### 3.1. SQLState Class 42 and Vendor Codes: Examples, Not a Global Standard Table

| Example SQLState | Common Interpretation | Portability Note |
| --- | --- | --- |
| `42000` | General syntax error/access rule violation. | Many drivers use this code, though context and vendor codes vary. |
| `42601` | PostgreSQL: syntax_error. | Vendor-specific subclass code, not used by all DBMSs. |
| `42501` | PostgreSQL: insufficient_privilege. | Belongs to class `42` even though the main issue is privilege; not necessarily malformed SQL. |
| `42S02` | SQLSTATE commonly used in some systems for base table/view not found. | Not uniform across DBMSs; check vendor docs. |

**Common misconception:** `SQLSyntaxErrorException` is not a Java parser that can fix your SQL. It only describes an **error category provided by the driver**. The app should not extract SQL text from the exception and add/remove characters to retry, as that can introduce SQL injection or wrong data operations.

### 3.2. Fixing Class 42 Errors in the Deployment Lifecycle

When this error occurs:
1. Identify the operation and the **normalized/controlled** SQL statement, avoiding printing raw user input or secrets.
2. Inspect `getSQLState()`, `getErrorCode()`, and the error chain.
3. Cross-check the **actual schema**, applied migrations, column/table names, schema search path, and identifier quoting.
4. Check the running database's SQL dialect and JDBC driver version.
5. If SQLState indicates an **access rule violation**, check database principals/roles/grants. Do not change passwords just because the subclass name says “syntax”.
6. Fix SQL/migrations/privileges following least privilege and run integration tests.
7. **Do not fast-retry infinitely** with the same unfixed SQL.

The following SQL statement is *intentionally invalid*:

```sql
SELEC user_id FROM app_users WHERE user_id = ?
```

When executed, the DBMS may report a parser error, often linked to class `42`, but **that does not mean every JDBC driver is guaranteed to throw `SQLSyntaxErrorException`**. For valid SQL, use placeholders for data:

```sql
SELECT user_id FROM app_users WHERE user_id = ?
```

The `?` is a bind parameter for **values**, and cannot substitute for table/column names or SQL keywords. Do not build SQL by concatenating `"WHERE name = '" + input + "'"`. When an SQL object name must be dynamic, use an allowlist and DBMS-appropriate quoting.

## 4. SQLInvalidAuthorizationSpecException: SQLState Class 28

`SQLInvalidAuthorizationSpecException` is a subclass of `SQLNonTransientException` used when **SQLState class is `28`** or under vendor-specific conditions. Per Javadoc, it indicates that the **authorization credentials presented during connection establishment are not valid**.

Possibilities to investigate (depending on DBMS/driver):
- Incorrect username/password or locked/expired account.
- Application using the wrong secret from dev/staging/prod environment.
- Credential rotation occurred, but the service/pool was not updated yet.
- Mismatched authentication method, database principal, or connection endpoint.
- Server policy rejects a principal during connection authorization.
- Driver/server emits a class `28` message with a specific access code.

Examples:
- SQLState `28000` is commonly used for *invalid authorization specification*.
- SQLState `28P01` in PostgreSQL commonly means *invalid_password*.

These are **examples per SQLState/vendor conventions**, not a rule that every database returns `28000` or `28P01` for a wrong password. Some drivers report generic `SQLException`, `SQLNonTransientConnectionException`, or other codes; consult your vendor's documentation.

### 4.1. Connection-Time Authentication Differs from SQL Execution Privileges

This is the central distinction of this topic.

| Scenario | Example | Group to Investigate |
| --- | --- | --- |
| Cannot log in to DB | Wrong credentials, account lost CONNECT privilege. | Authentication/authorization during **connection establishment**, usually class `28`. |
| Logged in to DB, but cannot `SELECT` table | Connection OK, query rejected due to GRANT/role. | Access rules **at the SQL statement level**, possibly class `42`/`42501` depending on vendor. |
| Malformed SQL syntax | Typed `SELEC`. | SQL parser/dialect, usually class `42`. |
| Connection dropped | Network/socket/server restart. | Possibly class `08` and connection exceptions; **do not automatically classify** as class `28`. |
| Foreign key/unique key violation | Duplicate key INSERT, nonexistent FK. | Usually class `23`/`SQLIntegrityConstraintViolationException`, not these two classes. |

**Do not equate database login with end-user login.** If a web application uses a service account to connect to the DB and the secret is wrong, `SQLInvalidAuthorizationSpecException` is a **configuration/backend** incident. Never return “end user's password is wrong” simply because the database connection failed.

**Do not solve every permission failure by changing the database password.** If connection succeeded and the statement was rejected due to `GRANT`, fixing roles/privileges/schema is the relevant path; preserve least privilege.

### 4.2. Checking Privileges Safely

An investigation procedure:
1. Identify the environment/endpoint being connected to (without printing the full JDBC URL containing secrets).
2. Verify the datasource/connection pool uses the **right principal**, authentication policy, and current password/token.
3. Check the secret manager, rotation lifecycle, config version, and credential cache TTL.
4. Check account lock/expiration, CONNECT privilege, or DBMS-defined auth mapping.
5. If SSL/TLS handshake failed, determine whether it is a network/TLS error or credentials error rather than guessing from a short message.
6. Fix configuration/credentials per organizational process without retrying thousands of times and worsening account lockout.
7. After fixing, re-establish the connection pool (if needed), run a controlled connection test, and restore traffic.

**Warning:** Do not log passwords, tokens, private keys, connection strings containing credentials, or sensitive parameterized SQL content. Some driver exception messages/causes may include connection details; do not output raw messages to public logs without reviewing them.

## 5. What Diagnostic Information Does SQLException Provide?

Both subclasses inherit `SQLException` methods:

| Method | Returns | Usage |
| --- | --- | --- |
| `getSQLState()` | `String` (nullable) | Inspect class `42`, `28`, and detailed sub-states. |
| `getErrorCode()` | `int` | Vendor-specific error code; code `0` does not by itself mean “no error”. |
| `getMessage()` | `String` | Driver explanation, may contain sensitive info. |
| `getNextException()` | `SQLException` or null | Read driver-chained SQL errors. |
| `getCause()` | `Throwable` or null | Underlying network/auth/parser/driver error. |
| `iterator()` | `Iterator<Throwable>` | Traverse SQLExceptions and causes per iterator API. |
| `getSuppressed()` | `Throwable[]` | Other errors suppressed during try-with-resources/rollback. |

**SQLState is not guaranteed to be present:** constructor `new SQLException("message")` does not populate SQLState, so `getSQLState()` can be `null`. Therefore, **do not write `ex.getSQLState().startsWith("42")`** without checking null first.

**SQLState is not the vendor code:** `getSQLState()` is a string code per XOPEN/SQL standard rules declared by the driver; `getErrorCode()` is a vendor-specific integer. They do not replace each other.

**SQLState class** is usually the first two characters, while the last three indicate subcondition. To choose actions from SQLState, use a **tested mapping table for the real driver**, rather than relying solely on the two-character prefix for complex recovery paths. In particular, class `42` includes SQL access rule violations, not purely parser typos.

### 5.1. getSQLStateType

`DatabaseMetaData.getSQLStateType()` can indicate whether the driver uses XOPEN or SQL-standard SQLState conventions. For an integration environment needing multi-driver compatibility, check metadata/vendor docs rather than assuming every subcode shares the same meaning. Grouping into `28`/`42` is only a preliminary diagnostic step, not a complete SQLState translator.

### 5.2. getNextException Differs from getCause

`SQLException.getNextException()` forms a **chain of SQL exceptions** supplied additionally by the driver; `Throwable.getCause()` is the underlying cause of **a single error**. One exception can have both simultaneously. `SQLException` also implements `Iterable<Throwable>` to traverse the chain and causes.

Example:

```java
SQLException head =
        new SQLException("Operation failed", "HY000", 5);

head.setNextException(
        new SQLSyntaxErrorException("Bad SQL", "42000", 7));

for (SQLException current = head;
        current != null;
        current = current.getNextException()) {
    System.out.println(
            current.getSQLState() + ":" + current.getErrorCode());
}
```

This is a **snippet**, requiring imports `java.sql.SQLException`, `SQLSyntaxErrorException`. It traverses the `getNextException()` chain and **does not automatically traverse cause/suppressed exceptions**. If a driver creates an unusually long chain, production code should cap logged items; do not print raw messages containing sensitive information.

`getNextException` is not `getSuppressed()`. Try-with-resources may suppress errors when closing `Connection`/`Statement`; read suppressed when investigating cleanup failures, and do not treat suppressed as the primary SQL statement error.

## 6. Standalone Java 17+ Demo: Classifying the Two Groups and SQLState

To learn the contract without depending on a JDBC driver, we **construct exceptions directly using official JDK constructors**. The example verifies:
- `instanceof SQLSyntaxErrorException` and `instanceof SQLInvalidAuthorizationSpecException`.
- SQLState class `42`/`28` when the driver **only returns `SQLException`**.
- `SQLNonTransientException` as a runtime class hierarchy check, not an automatic retry decision algorithm.
- Safe handling of `null` SQLState.
- `getNextException()` traversing the SQL exception chain.

Create file **`JdbcExceptionClassifierDemo.java`**:

```java
import java.sql.SQLException;
import java.sql.SQLNonTransientException;
import java.sql.SQLSyntaxErrorException;
import java.sql.SQLInvalidAuthorizationSpecException;

public final class JdbcExceptionClassifierDemo {

    enum Category {
        SQL_STATEMENT_OR_ACCESS_RULE,
        INVALID_LOGIN_AUTHORIZATION,
        OTHER
    }

    static Category classify(SQLException ex) {
        if (ex instanceof SQLInvalidAuthorizationSpecException) {
            return Category.INVALID_LOGIN_AUTHORIZATION;
        }
        if (ex instanceof SQLSyntaxErrorException) {
            return Category.SQL_STATEMENT_OR_ACCESS_RULE;
        }

        String state = ex.getSQLState();
        if (state == null || state.length() < 2) {
            return Category.OTHER;
        }

        return switch (state.substring(0, 2)) {
            case "28" -> Category.INVALID_LOGIN_AUTHORIZATION;
            case "42" -> Category.SQL_STATEMENT_OR_ACCESS_RULE;
            default -> Category.OTHER;
        };
    }

    private static void show(SQLException ex) {
        System.out.println(ex.getClass().getSimpleName()
                + " state=" + ex.getSQLState()
                + " category=" + classify(ex)
                + " nonTransientType="
                + (ex instanceof SQLNonTransientException));
    }

    public static void main(String[] args) {
        show(new SQLSyntaxErrorException(
                "Invalid statement", "42601", 0));
        show(new SQLInvalidAuthorizationSpecException(
                "Invalid credentials", "28P01", 0));
        show(new SQLException(
                "Access rule violated", "42501", 0));
        show(new SQLException("No SQLState"));

        SQLException root = new SQLException(
                "Operation failed", "HY000", 5);
        root.setNextException(new SQLSyntaxErrorException(
                "SQL grammar problem", "42000", 7));

        int i = 0;
        for (SQLException next = root;
                next != null;
                next = next.getNextException()) {
            System.out.println("chain[" + i++ + "]="
                    + next.getSQLState()
                    + " vendorCode=" + next.getErrorCode());
        }
    }
}
```

### 6.1. Compile and Run

With **JDK 17 or higher**, no JDBC driver download needed:

```bash
javac -encoding UTF-8 JdbcExceptionClassifierDemo.java
java JdbcExceptionClassifierDemo
```

**Exact stdout verified with `javac` and `java`:**

```text
SQLSyntaxErrorException state=42601 category=SQL_STATEMENT_OR_ACCESS_RULE nonTransientType=true
SQLInvalidAuthorizationSpecException state=28P01 category=INVALID_LOGIN_AUTHORIZATION nonTransientType=true
SQLException state=42501 category=SQL_STATEMENT_OR_ACCESS_RULE nonTransientType=false
SQLException state=null category=OTHER nonTransientType=false
chain[0]=HY000 vendorCode=5
chain[1]=42000 vendorCode=7
```

### 6.2. Explanation of Each Output Line

1. `SQLSyntaxErrorException` with `42601` is classified as **SQL_STATEMENT_OR_ACCESS_RULE**, by both subclass and class `42`.
2. `SQLInvalidAuthorizationSpecException` with `28P01` is classified as **INVALID_LOGIN_AUTHORIZATION**, by both subclass and class `28`.
3. Generic `SQLException` with `42501` is **not** an instance of `SQLNonTransientException`, so `nonTransientType=false`; however, the classifier still recognizes class `42` from SQLState. This proves **classification by SQLState differs from classification by runtime class**.
4. `SQLException` without SQLState returns `null` and does not cause a `NullPointerException` because it was checked.
5. The two `chain` lines prove `setNextException` and `getNextException` can store/read additional SQL exceptions with different states and vendor codes.

**Limitations of the example:** It constructs exceptions itself; it does not test which JDBC driver throws which type, does not connect to a database, and does not prove `42601`/`28P01` are globally portable codes. `classify` returns a **preliminary** diagnostic category; it does not decide specific actions like rotating credentials, adjusting SQL privileges, or retrying without evidence from the real system.

### 6.3. Why Name It SQL_STATEMENT_OR_ACCESS_RULE?

If you named every SQLState starting with `42` `SYNTAX_TYPO`, you might send an operator to fix the SQL query when the real error is `42501`: the principal lacks `SELECT` or an access rule was denied. A broader group prevents false conclusions; then use the full SQLState, vendor code, and driver docs to diagnose.

### 6.4. When Subtype and SQLState Conflict

Javadoc allows **vendor-specified conditions**. Receiving `SQLSyntaxErrorException` with an SQLState other than `42`, or `SQLInvalidAuthorizationSpecException` with a null SQLState, is not necessarily a bug in your code. In the example, the classifier checks subtype first and falls back to SQLState; production should log both and avoid automatic retries or secret rotation when signals conflict.

## 7. Compilable Java 17+ JDBC Program Requiring Driver/DB to Run

The following snippet illustrates that login errors can occur when **opening a connection**, while class `42` errors can occur when **preparing or executing an SQL statement**. The code requires no driver at compile time (using only `java.sql`), but running it requires a database/driver and matching schema.

The application assumes a table:

```sql
-- Illustrative SQL only; create table per DBMS dialect/schema.
-- app_users(user_id BIGINT, display_name VARCHAR(...))
SELECT display_name FROM app_users WHERE user_id = ?
```

Table/SQL must be adapted for a real database. There is no claim that every driver has a table named `app_users`. SQL `?` binds **userId**; do not concatenate user input into SQL.

### 7.1. File JdbcFailureHandling.java

```java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.SQLInvalidAuthorizationSpecException;
import java.sql.SQLSyntaxErrorException;
import java.util.Properties;

public final class JdbcFailureHandling {

    private static void report(SQLException e) {
        for (SQLException current = e;
                current != null;
                current = current.getNextException()) {

            String state = current.getSQLState();
            String category;

            if (current instanceof SQLInvalidAuthorizationSpecException
                    || (state != null && state.startsWith("28"))) {
                category = "LOGIN_AUTHORIZATION";
            } else if (current instanceof SQLSyntaxErrorException
                    || (state != null && state.startsWith("42"))) {
                category = "SQL_STATEMENT_OR_ACCESS_RULE";
            } else {
                category = "OTHER_JDBC_FAILURE";
            }

            System.err.println("category=" + category
                    + " sqlState=" + state
                    + " vendorCode=" + current.getErrorCode());
        }
    }

    public static void main(String[] args) throws SQLException {
        if (args.length != 2) {
            System.err.println(
                "Usage: java JdbcFailureHandling <jdbc-url> <user-id>");
            return;
        }

        long userId = Long.parseLong(args[1]);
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
                     DriverManager.getConnection(args[0], login);
             PreparedStatement ps = connection.prepareStatement(
                "SELECT display_name FROM app_users WHERE user_id = ?")) {

            ps.setLong(1, userId);

            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) {
                    System.out.println(rs.getString(1));
                }
            }
        } catch (SQLException e) {
            report(e);
            throw e;
        }
    }
}
```

### 7.2. Compile

```bash
javac -encoding UTF-8 JdbcFailureHandling.java
```

Both `JdbcFailureHandling.java` and `JdbcExceptionClassifierDemo.java` **compiled successfully** on a modern JDK. `JdbcFailureHandling` has no fixed stdout without knowing the URL, driver, credentials, schema, and data. Only the first simulated program has **verified deterministic stdout**.

### 7.3. Running on Linux/macOS

Assuming the vendor driver JAR is named `driver.jar` (a **hypothetical filename**); supply your test environment's JDBC URL in `JDBC_URL`:

```bash
java -cp ".:driver.jar" JdbcFailureHandling "$JDBC_URL" 42
```

On **Windows PowerShell** (different classpath separator):

```powershell
java -cp '.;driver.jar' JdbcFailureHandling $env:JDBC_URL 42
```

If credentials are required, the demo reads `DB_USER` and `DB_PASSWORD` from the environment. **Environment variables are not a secret vault**; production should use a secret manager, datasource/pool-managed credentials, and proper TLS/connection security configuration. Do not place passwords in source code, Git, JDBC URLs, process arguments, or stdout. In Maven/Gradle builds, place the driver in runtime dependencies; `driver.jar` is not an artifact pre-installed by the JDK.

### 7.4. Why Catch a General SQLException in the JDBC Example?

Because two subclasses alone cannot capture all driver differences. The code:
- Catches `SQLException` once covering errors on connect, prepare, or execute.
- Checks `instanceof` first, then SQLState **class `28`/`42`** if the driver returns the superclass.
- Traverses `getNextException()` and prints only **category, SQLState, vendor code**, avoiding printing passwords/SQL values/messages.
- Rethrows the original exception so the caller/connection pool can manage failure state; does not assume logging allows continuing.
- **Does not** auto-retry when category is `LOGIN_AUTHORIZATION` or `SQL_STATEMENT_OR_ACCESS_RULE`.

The example is only an observability step. In a real application, return appropriate responses/health status, manage rollback, pool reset, and incident escalation per service context. Do not alter schema, grant privileges, or rotate secrets from an error handler.

## 8. Catching the Two Subclasses Specifically in a Service

If the driver is confirmed to use the specific JDBC subclasses, multiple catch branches can be used:

```java
try (Connection connection = dataSource.getConnection();
     PreparedStatement ps = connection.prepareStatement(
             "SELECT display_name FROM app_users WHERE user_id = ?")) {

    ps.setLong(1, userId);

    try (ResultSet rs = ps.executeQuery()) {
        // Consume data while ResultSet is open.
    }

} catch (SQLInvalidAuthorizationSpecException e) {
    // Authentication/authorization on connection open: check secret,
    // principal, and authentication policy.
} catch (SQLSyntaxErrorException e) {
    // Check SQL dialect/schema, and possibly GRANT/access rules.
} catch (SQLException e) {
    // Other JDBC errors or driver not using specific subclasses.
}
```

This is a **snippet**, not a standalone Java file: `dataSource` is a configured `javax.sql.DataSource`, `userId` is a valid long/variable; JDBC classes must be imported. Specific exception branches must be **placed before** `catch (SQLException e)` because they inherit from `SQLException`; catching the superclass first makes subclass catches unreachable and causes a compiler error.

**Even when using specific catches, still keep a general SQLException branch.** Some drivers return generic SQLException with a meaningful SQLState; catching only two subclasses could lose classification. If a JDBC operation running inside a transaction fails, handle rollback appropriately and do not continue using the transaction/connection assuming it is healthy.

### 8.1. Do Not Catch in the Wrong Place

**`SQLInvalidAuthorizationSpecException` usually occurs during connection creation**, before code even has a PreparedStatement. Catching it only around `ps.executeQuery()` does not cover authentication failures in `dataSource.getConnection()`. Use try-with-resources or try/catch spanning both connect and SQL execution, as in the two examples.

**`SQLSyntaxErrorException` may be detected at `prepareStatement` or `executeQuery`** depending on when the driver/server prepares on the server. Do not write tests that strictly assume parser errors are only thrown during `executeQuery`.

## 9. Retry Policy: Why These Two Error Types Differ from Deadlock

**Do not retry as-is**:
- Malformed SQL syntax: the SQL remains invalid on every send.
- Missing table/schema: migration/schema is still unfixed.
- Missing privilege: required permissions have not been granted.
- Wrong login credentials: the same password keeps getting rejected, and rapid retries can also lock the account or increase alert noise.

**Retry only after corrective action has fixed the cause**, for example:
- Deploying the corrected SQL/migration.
- DBA granting standard permissions per process, not automatically granting broad privileges.
- Secret rotation completed, pool picks up new credentials, and connections are recreated.
- DB configuration/role policy fixed.

Compare with other classes:
- `SQLTransientException`: errors described as potentially succeeding on retry without application-level changes, e.g., some contention/transient connection cases; still requires backoff and limits.
- `SQLTransactionRollbackException`: may involve deadlock/serialization failure; if retried, must design idempotency and **retry the entire transaction** per DBMS contract.
- `SQLRecoverableException`: may require closing/recreating the connection or recovery steps before retrying the operation.
- `SQLNonTransientException`: the cause must be fixed; an automatic retry loop is usually futile.

**Do not put every SQLState prefix into a global “retry true/false” table** ignoring vendor docs and business semantics. For instance, `42501` is an SQL privilege error, not a parsing typo, and requires a different fix. Some errors appear transient during a deployment/config rollout, yet that is no reason to retry infinitely at the request layer.

### 9.1. Intentionally Incorrect Retry Loop

```java
// WRONG pattern: do not use in production.
for (;;) {
    try {
        executeBrokenSql();
        break;
    } catch (SQLSyntaxErrorException error) {
        // Repeats the same broken SQL; never fixes the cause.
    }
}
```

This is **pseudocode**; `executeBrokenSql()` is undefined. It illustrates an anti-pattern, not a runnable Java program. For `SQLInvalidAuthorizationSpecException`, a similar loop with an old password accomplishes nothing while causing account locks or overloading the DB authentication service.

## 10. SQL Injection, Database Privileges, and Trust Boundaries

A backend can receive a “syntax error” not because a developer made a typo, but because **SQL strings were concatenated from untrusted data**:

```java
// WRONG: SQL injection and quoting bug.
String sql = "SELECT * FROM app_users WHERE name = '"
        + userInput + "'";
```

This is an intentionally wrong snippet; never use in practice. If `userInput` contains quote characters or SQL markup, syntax errors or unauthorized query alteration can occur. **Do not fix this by catching SQLSyntaxErrorException, stripping quotes, and retrying**.

Use parameter binding:

```java
try (PreparedStatement ps = connection.prepareStatement(
        "SELECT user_id FROM app_users WHERE name = ?")) {

    ps.setString(1, userInput);

    try (ResultSet rs = ps.executeQuery()) {
        // Read results; do not concatenate values into SQL text.
    }
}
```

This is a snippet inside a method having `Connection connection` and `String userInput`. `PreparedStatement` binds data as parameters, reducing SQL injection and quoting errors. It does **not** allow binding table names/column names via `?`; dynamic SQL identifiers require an allowlist and vendor-appropriate identifier quoting.

**Least privilege principle**: connections should only have the SQL privileges needed by the service. When encountering `42501`, granting broad `SUPERUSER` or dropping all policies just to make a query run is a serious risk. Check specific grants and migrations.

## 11. Observing Errors: Safe and Sufficient Logging

Relatively safe fields to include in logs/metrics **after checking organizational policies**:
- An application-defined **operation ID** (no need for raw SQL text).
- Runtime JDBC exception class name (`SQLSyntaxErrorException`, `SQLException`…).
- Full SQLState (or prefix) and vendor error code.
- Service/environment code containing no secrets.
- Connection pool identifier or datasource alias excluding URLs with passwords.
- Correlation ID/trace ID assigned per policy.
- Occurrence counts/latency/endpoint at aggregate levels, keeping cardinality bounded.

Example:

```java
String state = ex.getSQLState();

logger.warn("jdbc.failure operation={} sqlState={} vendorCode={}",
        operationName, state, ex.getErrorCode());
```

This is a **snippet**; `logger` from the application's logging framework, `SQLException ex`, and `String operationName` must exist. The `{}` placeholder API matches many loggers like SLF4J; **the JDK does not provide a built-in logger named `logger`** in this snippet. It will not compile standalone without configuring a logging library.

Never log unconditionally:
- Raw username/password/token.
- SQL containing directly interpolated sensitive values.
- JDBC URLs containing credentials or network secrets.
- Unscrubbed full exception chains/messages/causes from the driver.
- User-provided form input or PII.

**SQLState `28` details should not be returned to end users.** If a backend service account expired, that is an internal incident requiring an operations alert; do not let a public API state that a specific DB account was locked or hint at authentication policies.

### 11.1. SQLState and Metrics

To prevent metrics cardinality explosion:
- Label by **class prefix `28`/`42`** or normalized classification tags.
- Do not use dynamic SQL strings, query parameters, or full exception messages as labels.
- Monitor trends after every deployment/migration/credential rotation.
- Separate **connection establishment** errors from **statement execution** errors if the application has phase data.

Do not automatically label `retryable=true` just because SQLState is unknown. Unknown states require an explicit policy decision.

## 12. Connection Pooling and Credential Rotation

In real applications, a `DataSource` or pool typically creates and reuses connections. An `SQLInvalidAuthorizationSpecException` can affect:
- **Pool startup**: initial connection creation fails due to wrong secret.
- **Pool refill**: existing connections keep running, but the pool fails to create new connections because credentials changed.
- **Credential rotation**: a new token is updated, yet the pool still caches old secrets or physical connections; requires a reload/recreate mechanism per vendor/pool.
- **Multi-tenant setup**: wrong principal/identity chosen due to tenant → connection config mapping.
- **Failover**: the new endpoint has different authentication rules or the user was not provisioned properly.

Operational procedures should include:
1. Using a secret manager and per-environment datasource config.
2. Verifying database privileges of the service principal per least privilege.
3. Monitoring login failures with rate limiting and properly tuned alerts.
4. After rotation, updating pool/connection factories according to library guidelines.
5. Testing new credentials with a controlled connection test, not unbounded retries.
6. Deleting/rotating old secrets per policy; never keep passwords in logs or ticket screenshots.
7. Never opening connections to an untrusted endpoint just to “bypass” authentication errors.

**Do not use `Connection.setClientInfo("ClientUser", "...")` to switch principals**. Client info is only diagnostic metadata and does not perform authentication/authorization for the JDBC connection.

### 12.1. SELECT Privileges and Login Can Fail Differently

An account can connect successfully yet lack `SELECT` on table `app_users`. In that case, the error may be `42501`/class `42` or another vendor code, **not necessarily `SQLInvalidAuthorizationSpecException`**. Separate checking connection identity from checking object grants.

When schema migrations change owners/grants, both syntax/undefined-table errors and access errors in group `42` can occur. Good practice is running migration tests using the **service's own role**, not only an admin role on a developer machine.

## 13. Common Mistakes and How to Fix Them

| Misconception | Consequence | Correct Understanding |
| --- | --- | --- |
| “Class name SQLSyntaxErrorException means only typos.” | Missing SQL access rule violations. | SQLState class `42` can include access rules; check detailed/vendor code. |
| “Any permission error is SQLInvalidAuthorizationSpecException.” | Fixing credentials in the wrong direction. | Class `28` mostly relates to connection-time credentials; query privileges can be class `42`. |
| “Throwing SQLSyntaxErrorException always means SQLState 42.” | Ignoring vendor-specific conditions/null state. | Record both subtype and separate SQLState. |
| “Drivers must throw these exact two JDBC subclasses.” | Missing generic SQLExceptions. | Catch general SQLException and inspect SQLState/vendor code. |
| “Non-transient means an issue that can never be fixed.” | Hesitating to fix and recover. | Fix the cause, then try again. |
| “Non-transient can be retried 10,000 times waiting for it to clear.” | Extra load, lockouts, and log spam. | Do not retry unboundedly; have a clear recovery mechanism. |
| “42501 is a syntax error requiring SQL text changes.” | Applying the wrong fix. | Check missing SQL privilege per vendor. |
| “28P01 is used by every DBMS for wrong password.” | Misdiagnosing other vendors. | PostgreSQL example code; check driver docs. |
| “getErrorCode() is the same as getSQLState().” | Wrong type and meaning. | SQLState is a String, vendor code is an int. |
| “getSQLState() is never null.” | NullPointerException in error handler. | Check null and length before prefix classification. |
| “getNextException is the same as getCause.” | Losing chain or cause data. | Traverse the SQL exception chain and Throwable causes separately. |
| “No SQLNonTransientException subtype means retryable.” | Wrongly retrying generic SQLException. | Runtime class does not guarantee transient semantics. |
| “Putting catch SQLException before subclass catches.” | Java reports unreachable catch. | Catch subclasses before superclass or handle together once. |
| “DataSource.getConnection succeeded so all queries are authorized.” | Queries fail due to grants/schema. | Test permissions on actual tables/views with the service principal. |
| “SQLSTATE 42 means SQL injection.” | Jumping to security conclusions. | Syntax/access rule errors do not prove an attack; use bind parameters/validation. |
| “SQLSTATE 28 means the end user entered the wrong password.” | Internal leak and wrong response. | Distinguish DB service principal from end-user auth. |
| “Logging entire JDBC exceptions is always safe.” | Leaks connection info/PII/secrets. | Scrub logs and metric labels; use operation ID. |
| “Recreating the pool once will always fix login failure.” | Still fails if secret/role is wrong. | Fix the cause, verify connection, then manage the pool. |

## 14. Distinguishing from Other SQLExceptions

The two classes in this lesson are part of a wider hierarchy. When designing error-handling code, avoid grouping them incorrectly:

| Common Subclass/SQLState Class | Signal | Why Not These Two Classes? |
| --- | --- | --- |
| `SQLIntegrityConstraintViolationException` / `23` | Unique key, foreign key, check violation. | Data violates constraint; fix data/transaction. |
| `SQLDataException` / `22` | Numeric overflow, invalid conversion, data exceptions. | Invalid data value/type, not purely SQL syntax. |
| `SQLTransactionRollbackException` / `40` | Transaction rollback/deadlock/serialization. | May need whole-transaction retry after temporary conditions. |
| `SQLTransientConnectionException` / `08` in some cases | Temporary connection failure. | Related to availability/connectivity, not necessarily credentials. |
| `SQLNonTransientConnectionException` / `08` in some cases | Connection cannot recover naturally. | Wrong connection/network state, not equivalent to SQLState 28. |
| `SQLTimeoutException` | Query/login timeout per API. | Time expired; requires timeout/cancellation control. |
| `SQLFeatureNotSupportedException` / `0A` | Driver does not support JDBC feature. | Change feature/mapping/driver, not syntax/login. |

This table is only for orientation. SQLState class and JDBC subclass also depend on vendor-specific behavior; for example, the same `08` may be reflected by different subclasses depending on scenario and driver.

Do not infer from the hierarchy that every `SQLException` can be fully classified using two SQLState characters. When a reliable retry policy is needed, you must have **integration tests** and database-specific policies.

## 15. Systematic Testing

### 15.1. Unit Tests Without a DB

Use `JdbcExceptionClassifierDemo` in section 6 to verify:
- `instanceof` accurately detects both subclasses.
- SQLState `"42601"` classifies as `42`.
- `"28P01"` classifies as `28`.
- Generic `SQLException("...", "42501")` still gets classified as `42` via SQLState.
- Null SQLState does not throw an exception in the handler.
- `getNextException` is traversed and prints codes accurately.

You can add unit cases for SQLState `""`, `"4"`, or vendor-specific nonstandard codes to ensure safe `OTHER` fallback without calling `substring` before checking length.

### 15.2. Integration Tests with a Real JDBC Driver/DBMS

**Test 1 — SQL syntax:** run an intentionally invalid SQL statement on a test database. Catch `SQLException` and record runtime class, SQLState, and vendor code. **Do not assert the subclass before testing**.

**Test 2 — Missing table/column:** use a test schema and query a nonexistent object. Check whether SQLState follows class `42` on the driver and inspect the real diagnostic message.

**Test 3 — Privilege:** create a principal with connect privilege but lacking `SELECT` on a test table; verify type/SQLState. Do not experiment with production users/roles.

**Test 4 — Invalid login:** use intentionally wrong test credentials with bounded attempts; avoid brute force/account lockout. Read the exception from `getConnection`; do not log secrets.

**Test 5 — Credential rotation:** after updating to the correct secret, test pool refresh and creating new physical connections per driver/pool guidelines.

**Test 6 — Missing/generic SQLState:** if the driver throws generic SQLException, verify the handler still classifies by state without losing the original error; if state is null, return `OTHER`.

**Test 7 — Exception chain:** with a driver populating `getNextException`, verify logging/metrics do not drop secondary errors while also not leaking data.

**Test 8 — Transaction:** if an error occurs mid-transaction, roll back and check connection state. Do not continue committing after a statement fails without handling it.

**Test 9 — Multi-vendor:** run against real DBMS/driver versions, comparing subclass + SQLState + code; do not clone PostgreSQL logic to SQL Server/Oracle/MySQL without verification.

**Test 10 — Security:** confirm logs contain no passwords, raw SQL with PII, or secret JDBC URLs; confirm parameter binding prevents injection.

**Test 11 — Observability:** dashboards count class `28` separately from class `42`, alerting when a deployment spikes class `42` or credential rotation spikes class `28`.

**Test 12 — Recovery:** change SQL/schema/grants/credentials in a test environment and confirm the operation **only succeeds after fixing the cause**, not by retrying unchanged.

### 15.3. JDBC Driver Version and Schema Migrations Are Part of Testing

A JDBC code snippet compiling on the JDK does not prove the driver will return the expected exception subclass. The integration suite should pin/describe:
- Java runtime and JDBC driver version.
- DBMS version, SQL dialect, database/schema name.
- Connection principal and role grants in the test environment.
- Migration version and schema state.
- Expected SQLState + vendor code for *each* test/vendor.
- Expected application action (fail fast, alert, blocked retry, correction).

When upgrading the JDBC driver, database server, or changing authentication plugins, rerun the tests. Java exception APIs are stable, whereas mapping specific server errors to subclasses is typically vendor driver logic.

## 16. Designing Incident Handling in Backend Applications

### 16.1. When Class 42 Errors Appear After Deploy

Suppose a deployment renamed `display_name` to `name_display`, yet one service still runs the old query. Every user-read request fails:

1. Alert based on statement errors with class `42`/vendor code.
2. Compare database schema migrations with SQL in the release.
3. Isolate the failing service/revision; roll back deployment or ship a fix per procedure.
4. Do not retry every request dozens of times, as that only increases load.
5. After fixing, run smoke tests with the service's database role, not just admin.
6. Do not expose raw SQL/personal data in public responses.

### 16.2. When Class 28 Errors Appear at Startup

Suppose secret rotation completed, yet the deployment still uses the old password:

1. Fail connection initialization in a controlled way; avoid reporting the service “healthy” if features require the DB.
2. Alert the operations team, check secret version and pool configuration.
3. Update secrets/roles only through secure channels; never print passwords.
4. Refresh the pool or perform a managed restart if needed.
5. Test connections with the corrected principal, then restore traffic.
6. Do not apply “infinite retry until fixed”, which can trigger account lockout.

### 16.3. When Query Permissions Are Rejected

This may be SQLState class `42` rather than a parser bug:
1. Identify the connected principal.
2. Check specific privileges on the table, view, sequence, or function required by the statement.
3. Review schema ownership/default privileges and grants created in migrations.
4. Propose granting **only the required privileges**, without broadening to admin roles.
5. Retest with the service role in the integration environment.

**Three scenarios require three different actions** even though all may be wrapped in `SQLException`. Therefore, handlers should classify errors without replacing humans or operational workflows for granting permissions/credentials.

## 17. Review Questions

**Question 1.** What common superclass do `SQLSyntaxErrorException` and `SQLInvalidAuthorizationSpecException` share?

**Answer:** Both extend `SQLNonTransientException`, which extends `SQLException`.

**Question 2.** Which SQLState class is associated with SQLSyntaxErrorException?

**Answer:** Class `42`, per API syntax rules, which in SQL conventions can include syntax errors or access rule violations. Vendor-specific conditions may also exist.

**Question 3.** Which SQLState class is associated with SQLInvalidAuthorizationSpecException?

**Answer:** Class `28`, relating to invalid authentication/authorization credentials provided during connection establishment, or vendor-defined conditions.

**Question 4.** Is `42501` always an SQL syntax typo?

**Answer:** No. In PostgreSQL, that code usually means insufficient_privilege; check grants, SQL access rules, and vendor docs.

**Question 5.** Is `28P01` a universal wrong-password code?

**Answer:** No. It is a common PostgreSQL code; other databases have different codes and exception mappings.

**Question 6.** Why is `nonTransientType=false` for the generic `SQLException` with state `42501` in the demo?

**Answer:** Because `instanceof SQLNonTransientException` checks the runtime class, and the created instance is a generic `SQLException`. Do not infer from `false` that the error can be safely retried.

**Question 7.** Can `SQLException.getSQLState()` be null?

**Answer:** Yes. Constructors or drivers may not provide an SQLState. Check null/length before calling `startsWith` or `substring`.

**Question 8.** Is `getNextException()` the same as `getCause()`?

**Answer:** No. `getNextException` is a chain of additional SQLExceptions; `getCause` is the Throwable cause of one exception.

**Question 9.** Why shouldn't you retry the same wrong password or broken SQL many times?

**Answer:** These are typically non-transient errors requiring fixing the root cause; infinite retries do not help, add load, and can lock database accounts.

**Question 10.** Should an app using a service account to connect to a DB return “end user entered wrong password” when getting SQLInvalidAuthorizationSpecException?

**Answer:** No. That is a login/authorization error of the backend database principal, not proof of an invalid end-user password.

**Question 11.** How do you prevent SQLSyntaxErrorException caused by SQL injection/quoting?

**Answer:** Use `PreparedStatement` to bind data, validate inputs, allowlist dynamic SQL identifiers, and never concatenate raw input into SQL.

**Question 12.** Why is catching only the two subclasses not enough?

**Answer:** Drivers may throw a generic `SQLException` with SQLState `28`/`42` or another class. You need a general catch and must inspect SQLState/vendor code.

**Question 13.** Does `SQLNonTransientException` mean you cannot retry even after fixing a migration/credential?

**Answer:** No. Fixing the cause and then retrying in a controlled manner is reasonable; just do not expect retrying **without fixing the cause** to resolve the error.

**Question 14.** Will catching `SQLException` before `SQLSyntaxErrorException` compile?

**Answer:** No, if they are sequential catches for the same try block with the subclass catch after the superclass; the subclass catch will be unreachable and the compiler reports an error.

## 18. Production Checklist

1. Catch `SQLException` completely, with specific branches or a classifier for class `42`/`28`.
2. Check `instanceof`, but also read `getSQLState()`, `getErrorCode()`, and vendor docs.
3. Do not assume every driver throws the exact subclass; do not infer subtype when SQLState is null.
4. Do not confuse **SQL access rules** with **DB login credentials**.
5. Fix SQL syntax errors by fixing SQL/dialect/schema/migrations and running integration tests.
6. Fix authentication errors by checking principal, secret rotation, endpoint, and pool lifecycle.
7. Fix SQL permissions using least privilege, never granting admin to bypass errors.
8. Do not infinitely retry non-transient errors; only retry in a controlled way after fixing the cause.
9. Use `PreparedStatement` to bind parameters; whitelist SQL identifiers if dynamic SQL is required.
10. For failed connections/transactions, roll back/close/recreate per driver and pool documentation.
11. Do not log passwords, tokens, raw SQL containing PII, JDBC URLs with credentials, or unscrubbed exception messages.
12. Monitor SQLState/vendor codes with bounded cardinality; separate connect errors from execute errors.
13. Run unit tests for null/generic/subclass/exception-chain SQLStates.
14. Run integration tests against real driver + DBMS + service role, verifying migrations/grants.
15. When upgrading Java/driver/server or auth plugins, re-run contract tests instead of relying on old mappings.
16. Keep current `java.sql` APIs on Java 17+; no legacy libraries are needed for these two classes.

## 19. Official Documentation

- [Java SE 17 — SQLSyntaxErrorException](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/SQLSyntaxErrorException.html): SQLState class 42 contract and vendor-specified conditions.
- [Java SE 25 — SQLSyntaxErrorException](https://docs.oracle.com/en/java/javase/25/docs/api/java.sql/java/sql/SQLSyntaxErrorException.html): reference confirming API remains supported in newer JDKs.
- [Java SE 17 — SQLInvalidAuthorizationSpecException](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/SQLInvalidAuthorizationSpecException.html): SQLState class 28 contract and connection-time authorization credentials.
- [Java SE 25 — SQLInvalidAuthorizationSpecException](https://docs.oracle.com/en/java/javase/25/docs/api/java.sql/java/sql/SQLInvalidAuthorizationSpecException.html): current API and constructors.
- [Java SE 17 — SQLNonTransientException](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/SQLNonTransientException.html): meaning of errors requiring root-cause fixes.
- [Java SE 25 — SQLException](https://docs.oracle.com/en/java/javase/25/docs/api/java.sql/java/sql/SQLException.html): SQLState, vendor code, getNextException, iterator, cause.
- [Java SE 17 — PreparedStatement](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/PreparedStatement.html): bind parameters and execute.
- [Java SE 17 — DatabaseMetaData](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/DatabaseMetaData.html): `getSQLStateType()` and driver metadata.
- [Java SE 17 — DriverManager](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/DriverManager.html): creating JDBC connections.
- [Java SE 17 — SQLTransactionRollbackException](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/SQLTransactionRollbackException.html): distinguishing transaction rollback errors.
