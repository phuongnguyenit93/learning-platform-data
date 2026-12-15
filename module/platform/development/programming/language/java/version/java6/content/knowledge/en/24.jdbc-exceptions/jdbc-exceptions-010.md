# JDBC Exceptions: Preserving Error Causes When Translating to Application Exceptions

## Learning Objectives

In JDBC, when **Connection**, **PreparedStatement**, or **ResultSet** encounters an error, the driver typically reports a **java.sql.SQLException** or one of its subclasses. However, the application's service/domain/controller layers usually do not want to expose JDBC APIs, SQL text, internal error messages, or vendor error codes. That situation calls for **exception translation**: converting a persistence-layer exception into an **application exception** with business meaning while **still preserving the root cause**.

Example:

~~~text
JDBC driver / Database
        │
        ▼
SQLIntegrityConstraintViolationException
  SQLState=23505, vendorCode=7301
  cause=IOException
  nextException=SQLException(...)
  suppressed=SQLException from close()
        │
        │  catch (SQLException original)
        ▼
OrderStorageException("ORDER_STORE_FAILED", original)
        │
        ├── Public code/message: stable, contains no SQL/PII
        └── getCause(): the exact original SQLException
              ├── getSQLState()/getErrorCode()
              ├── getNextException()
              ├── getCause()
              └── getSuppressed()
~~~

**Core principle:** When wrapping, **pass the original exception object into a constructor accepting Throwable**. Do not copy only the error message. In Java, the standard way is **super(message, cause)** in a custom exception. This preserves the causal link for debugging, tracing, and controlled handling at the appropriate layer, while the new exception's message can be designed safely, structurally, and without tying it to a database vendor.

This lesson helps you:

1. Understand **Throwable.getCause**, **SQLException.getSQLState/getErrorCode**, **SQLException.getNextException**, **Throwable.getSuppressed**, and how they relate.
2. Write **custom checked/unchecked application exceptions** with a constructor taking **cause**, calling **super(message, cause)**.
3. Distinguish the **cause chain**, **JDBC next-exception chain**, and **suppressed exceptions**; when wrapping, know at which level to access data.
4. Separate **public error message/code** from **private diagnostics** to avoid leaking SQL text, accounts, access tokens, and personal data.
5. Wrap only at the appropriate **abstraction boundary**, avoiding redundant multi-layer wrapping or duplicate logging.
6. Understand how **try-with-resources** preserves the primary error and records cleanup errors as suppressed exceptions.
7. Handle **SQLException subclasses**, SQLState/vendor codes, and retry policies without losing the original error or blind-retrying writes.
8. Compile and run a standalone **Java 17+** program using a JDBC test double, creating an error with cause/next/suppressed, wrapping it into StorageFailure, and verifying all details.
9. Design **unit/integration tests** for error translation from real JDBC drivers.
10. Recognize anti-patterns: **throw new AppException(e.getMessage())**, **throw new RuntimeException()** without cause, catching only to print stacktrace, manually replacing stacktrace, or collapsing all SQLExceptions into one meaningless error code.

**Scope:** These APIs remain fully valid in Java 17+ and Java SE 26; the example was compiled with **javac --release 17** and tested on **OpenJDK 24.0.2**. It does not rely on any deprecated legacy exception mechanism.

## 1. Why Translate SQLException?

In a layered architecture:

~~~text
HTTP / gRPC / UI
       │
       ▼
  Application Service
       │
       ▼
  Repository / DAO
       │
       ▼
    JDBC Driver
       │
       ▼
      DBMS
~~~

The Repository knows **Connection**, **PreparedStatement**, **ResultSet**, SQLState, and vendor error codes. The Service cares about **unable to store order**, **data conflict**, or **storage temporarily unavailable**. The Controller cares about **public error codes**, HTTP status, and safe messages for clients.

If SQLException leaks across every layer, many business interfaces become coupled to JDBC, client APIs easily expose SQL details or vendor errors, and business code ends up handling persistence errors outside its responsibility.

If you merely convert to **new RuntimeException("Save failed")** without storing cause, debuggers lose the original SQL stack trace, SQLState, vendor error code, exceptions chained via **getNextException**, and suppressed close errors.

**The goal of exception translation is not erasing JDBC traces**, but **separating public abstraction from private diagnostics**.

### 1.1. Two Sides of the Same Error

| Aspect | Intended For | Should Contain |
| --- | --- | --- |
| **Application error** | Service/controller, API contract | Stable error code, data-free description, controlled operation context |
| **Underlying SQLException** | Secure logging, telemetry, operations team | SQLState, vendorCode, subclass, cause, nextException, suppressed |
| **API response** | Untrusted client | Public error code, safe message, appropriate correlation ID |
| **Internal trace** | Authorized debuggers | Cause chain/stacktrace classified securely, bounded and redacted |

**Do not copy SQLException.getMessage() directly into a public error message.** A database driver may embed key values, table/column names, SQL fragments, user data, or connection strings inside the message.

### 1.2. When Not to Wrap

Not every place needs a custom exception:

- If a method is already a public **JDBC-level helper** declaring **throws SQLException**, it can leave the exception intact for a caller with appropriate responsibility.
- If a layer can genuinely handle the error and continue safely, it can handle it in place rather than wrapping.
- If the same abstraction already has a semantically rich exception with full cause, **do not wrap it in another identical layer just to reword text**.
- If service-layer code already received **OrderStorageException**, there is no need to wrap it again in “ServiceFailure” just to hide it.
- Never catch **Error**, **InterruptedException**, or unrelated runtime exceptions and turn all of them into “database error”; that hides bugs and breaks cancellation semantics.

Wrapping should happen at an **abstraction boundary**, such as **JDBC DAO/Repository → Application persistence error**, where changing the public contract provides real value.

## 2. Exception Chain Types in Java/JDBC

### 2.1. Throwable.getCause(): Causal Link

A **Throwable** can hold a **cause**, which is another Throwable that led to its creation. For example:

~~~text
OrderStorageException
      │ getCause()
      ▼
SQLIntegrityConstraintViolationException
      │ getCause()
      ▼
IOException
~~~

This is the **cause chain**. In stack traces printed via printStackTrace, Java usually renders it as **Caused by:**. This structure lets you preserve high-level context while still tracing down to the low-level root cause.

**Cause is not a message.** When creating the exception:

~~~java
throw new OrderStorageException("ORDER_STORE_FAILED", original);
~~~

the custom constructor should call **super(message, original)** or equivalent, rather than appending **original.toString()** to the message and discarding the reference to original.

### 2.2. SQLException.getNextException(): JDBC Error Chain

SQLException provides the method:

~~~java
SQLException next = sqlException.getNextException();
~~~

This is an **additional SQLException chain** set by the driver or application via **setNextException(SQLException)**. It **differs from the cause chain**. One SQLException can simultaneously have:

~~~text
SQLException (primary)
    │
    ├── getCause() ────────────> IOException
    │
    ├── getNextException() ────> SQLException (additional diagnostic)
    │                             └── getNextException() → ...
    │
    └── getSuppressed() ───────> SQLException (resource close failure)
~~~

If you wrap **the primary SQLException object itself** via a cause constructor, all child links above remain intact. If you wrap only the message string, they become unreachable from the chain.

**SQLException implements Iterable<Throwable>**: a for-each loop over SQLException traverses chained SQLExceptions and causes in the API-defined order. Still, when separating primary SQLState from next exceptions clearly, explicit method reads are often easier to audit and bound.

### 2.3. Throwable.getSuppressed(): Companion Errors

**Suppressed exceptions** are a separate branch from cause. A typical case:

1. **PreparedStatement.executeUpdate()** throws the primary SQLException.
2. During unwinding, **PreparedStatement.close()** also throws an SQLException.
3. **try-with-resources** keeps the SQLException from executeUpdate as the **primary exception**.
4. The SQLException from close is added to **primary.getSuppressed()**.

If the repository subsequently translates primary into an application exception via cause, **suppressed remains on the original SQLException**:

~~~java
// Suppose appError is the application exception wrapping original SQLException.
SQLException original = (SQLException) appError.getCause();
Throwable[] closeFailures = original.getSuppressed();
~~~

**Do not assume** appError.getSuppressed() contains the same cleanup errors. The new wrapper and original cause are **two distinct Throwables**, each with its own suppressed list. To find cleanup failures, inspect **original.getSuppressed()**.

### 2.4. Quick Distinction Table

| API | Reflects | Preserved When Wrapped with Cause? |
| --- | --- | --- |
| **Throwable.getCause()** | Cause of the Throwable | Yes, wrapper.getCause() points to original |
| **SQLException.getSQLState()** | SQLState code of SQLException | Yes, accessed on original |
| **SQLException.getErrorCode()** | Vendor code of SQLException | Yes, accessed on original |
| **SQLException.getNextException()** | Chained SQLException | Yes, since original object is preserved |
| **Throwable.getSuppressed()** | Suppressed errors on that Throwable | Yes, on original; not auto-copied to wrapper |
| **Throwable.getStackTrace()** | Stack frames at failure point | Kept on original; wrapper has its own stack trace |
| **Throwable.getMessage()** | Detail message | Original message kept; wrapper has its own public message |

## 3. Standard Way to Write Custom Application Exceptions

### 3.1. Choosing Checked vs Unchecked

An application exception can:

- **extends RuntimeException**: no need to declare **throws** in method signatures; suits frameworks/application layers with centralized persistence-failure handling.
- **extends Exception**: checked exception, forcing callers to catch or declare; suitable if the error is part of a business contract handled directly.

**No Java rule requires all persistence errors to be unchecked.** Choose according to architecture, API contracts, and how the application expects callers to handle them. Both approaches preserve cause via **super(message, cause)**.

### 3.2. Unchecked Exception with Stable Code

~~~java
// Illustrative snippet; Java 17+.
public final class OrderStorageException extends RuntimeException {
    private final String errorCode;

    public OrderStorageException(
            String errorCode, String safeMessage, SQLException cause) {
        super(safeMessage, java.util.Objects.requireNonNull(cause));
        this.errorCode = java.util.Objects.requireNonNull(errorCode);
    }

    public String errorCode() {
        return errorCode;
    }
}
~~~

**safeMessage** is an application-defined message and must not be constructed by concatenating **cause.getMessage()**. **errorCode** is an application-controlled public code and need not match SQLState/vendor codes.

Not every application needs to expose a dedicated getter for the underlying SQLException in its public API. **getCause()** is already available; the application can use it strictly for server-side logging/monitoring.

### 3.3. Checked Variant

~~~java
// Illustrative snippet for APIs using checked exceptions.
public final class StorageOperationException extends Exception {
    public StorageOperationException(String safeMessage, SQLException cause) {
        super(safeMessage, java.util.Objects.requireNonNull(cause));
    }
}
~~~

If the API chooses checked, callers can declare **throws StorageOperationException** and catch per business logic. The JDBC cause is preserved just like the unchecked variant.

### 3.4. Wrapping at the Repository Boundary

~~~java
// Snippet with Connection connection, long orderId, and validated data.
try (PreparedStatement ps = connection.prepareStatement(
        "INSERT INTO orders(id, status) VALUES (?, ?)")) {
    ps.setLong(1, orderId);
    ps.setString(2, "NEW");
    ps.executeUpdate();
} catch (SQLException original) {
    throw new OrderStorageException(
            "ORDER_STORE_FAILED",
            "Unable to save order",
            original);
}
~~~

**This is an illustrative snippet, not a standalone runnable file.** A real Connection and schema must exist. Because the repository owns the Statement, it uses try-with-resources; meanwhile, the Connection may be owned by a transaction manager/caller, so do not close Connection if this scope does not own it.

If Statement.close also fails while executeUpdate fails, **try-with-resources attaches the close failure to original.getSuppressed() before catch runs**. The cause constructor keeps the original object with those suppressed exceptions inside.

## 4. Anti-Patterns That Lose Causes or Leak Data

### 4.1. Copying Only Message, Losing Cause

~~~java
// WRONG: loses SQLState, vendorCode, cause, next exceptions, and suppressed.
catch (SQLException e) {
    throw new RuntimeException(e.getMessage());
}
~~~

The new wrapper has **getCause() == null**. Logging the wrapper may omit the original stack trace. Additionally, driver messages can contain emails, table names, input data, or SQL text.

### 4.2. Creating an Exception Without Cause

~~~java
// WRONG: does not preserve the causal link.
catch (SQLException e) {
    throw new IllegalStateException("Database operation failed");
}
~~~

Although the message is safer than the previous example, the root cause is severed and debugging becomes much harder.

### 4.3. Throwing the Same Error as a Message String

~~~java
// WRONG: keeps text but drops the object.
catch (SQLException e) {
    throw new RuntimeException("SQL problem: " + e);
}
~~~

**e.toString()** is only a String. It does not substitute for **Throwable cause**, and can leak vendor/private details into public messages.

### 4.4. Logging Only and Swallowing the Error

~~~java
// WRONG: caller thinks the operation succeeded.
catch (SQLException e) {
    e.printStackTrace();
}
~~~

If the operation is INSERT order, returning normally after failure can make upper layers send false confirmations, drop events, or return a wrong HTTP 200. **Never swallow errors** unless the business logic genuinely has a designed safe fallback.

### 4.5. Logging Full Details at Every Layer

An error logged in repository, service, controller, and again by a global exception handler can appear four times with stack traces containing sensitive data. A sensible rule is **translate at boundary, log once at the right observability boundary**, keeping the cause inside the object and applying proper redaction.

Never print raw SQLException messages or printStackTrace directly to HTTP responses, public logs, browser consoles, or low-security channels.

### 4.6. Catching Throwable Too Broadly

~~~java
// WRONG: hides bugs or serious errors.
try {
    performJdbcWork();
} catch (Throwable t) {
    throw new RuntimeException("Database failed", t);
}
~~~

**Throwable** includes Error. Errors such as OutOfMemoryError should not be turned into business persistence errors. Catch **SQLException** at the JDBC boundary or catch API-specified types.

## 5. Cause Constructor vs initCause

### 5.1. Prefer super(message, cause)

**Throwable(String message, Throwable cause)** is the official constructor for recording cause at object creation time. Custom exceptions should provide matching overloads:

~~~java
public final class RepositoryException extends RuntimeException {
    public RepositoryException(String message, SQLException cause) {
        super(message, cause);
    }
}
~~~

This is concise, clear, and avoids creating an exception and mutating its state afterward.

### 5.2. initCause Is Only a Fallback

**Throwable.initCause(Throwable)** remains supported. It is useful for exception types lacking a cause-accepting constructor, yet **can be called at most once** and cannot be called after a constructor already set a cause (even setting null). Calling it twice can throw **IllegalStateException**. It also forbids a throwable from becoming its own cause.

~~~java
IllegalStateException ex = new IllegalStateException("Old API message");
ex.initCause(sqlFailure);
throw ex;
~~~

**This snippet assumes `sqlFailure` is an existing Throwable.** For new custom exceptions, **design a cause-accepting constructor** instead of relying on initCause.

### 5.3. Do Not Fake the Original Stack Trace

Never manually call **setStackTrace()** with a copied stack trace, never replace cause with a string-only exception, and never create a wrapper by cloning stack traces while dropping the cause. **The wrapper's stack trace** shows where translation occurred; **the cause's stack trace** shows where JDBC originally failed. Both complement each other.

## 6. Complete Java 17+ Example: Wrapping SQLException Without Losing Traces

The program **JdbcCausePreservationDemo.java** below uses a **JDBC test double** via **java.lang.reflect.Proxy**. It intentionally simulates:

1. An **SQLIntegrityConstraintViolationException** with **SQLState=23505**, **vendorCode=7301**, and an **IOException** as root cause.
2. An additional SQLException via **setNextException** with SQLState=01000.
3. **PreparedStatement.executeUpdate()** throwing the primary exception.
4. **PreparedStatement.close()** also throwing SQLException (state HY000), which **try-with-resources automatically attaches as suppressed onto the primary exception**.
5. Repository catching SQLException and translating to **StorageFailure extends RuntimeException**, using **super(safeMessage, original)**.
6. Client seeing safe publicCode/publicMessage; service/debug still retrieving the **exact original Throwable reference** via getCause.
7. Wrapping another SQLTransactionRollbackException to prove subclass and SQLState remain intact.
8. A wrong wrapper without cause losing the causal link.
9. **initCause** still preserving cause when an older class lacks a suitable constructor.

**Note:** This is a test double **without a DB connection, real SQL execution, or real transactions**. The SQLStates/vendor codes are test-invented values, not outputs from a database product. The goal is accurately verifying **Java/JDBC exception semantics**, not simulating a full driver.

### 6.1. File JdbcCausePreservationDemo.java

~~~java
import java.io.IOException;
import java.lang.reflect.Proxy;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.SQLFeatureNotSupportedException;
import java.sql.SQLIntegrityConstraintViolationException;
import java.sql.SQLTransactionRollbackException;
import java.util.Objects;

public final class JdbcCausePreservationDemo {

    static final class StorageFailure extends RuntimeException {
        private final String publicCode;

        StorageFailure(String publicCode, SQLException cause) {
            super("Unable to save order", Objects.requireNonNull(cause));
            this.publicCode = Objects.requireNonNull(publicCode);
        }

        String publicCode() {
            return publicCode;
        }
    }

    static final class SimulatedDriver {
        final SQLException primary = new SQLIntegrityConstraintViolationException(
                "Duplicate key for secret@example.invalid",
                "23505", 7301, new IOException("synthetic I/O failure"));

        SimulatedDriver() {
            primary.setNextException(
                    new SQLException("Additional vendor diagnostic", "01000", 91));
        }

        PreparedStatement prepare() {
            return (PreparedStatement) Proxy.newProxyInstance(
                JdbcCausePreservationDemo.class.getClassLoader(),
                new Class<?>[] {PreparedStatement.class},
                (proxy, method, args) -> {
                    switch (method.getName()) {
                        case "setLong": return null;
                        case "executeUpdate": throw primary;
                        case "close":
                            throw new SQLException(
                                    "Cleanup failed", "HY000", 99);
                        default:
                            throw new SQLFeatureNotSupportedException(
                                    "Fake method not implemented: " + method.getName());
                    }
                });
        }
    }

    static void saveOrder(SimulatedDriver driver) {
        try (PreparedStatement ps = driver.prepare()) {
            ps.setLong(1, 7L);
            ps.executeUpdate();
        } catch (SQLException original) {
            throw new StorageFailure("ORDER_STORE_FAILED", original);
        }
    }

    public static void main(String[] args) {
        SimulatedDriver driver = new SimulatedDriver();
        try {
            saveOrder(driver);
        } catch (StorageFailure applicationError) {
            SQLException original = (SQLException) applicationError.getCause();
            System.out.println("appCode=" + applicationError.publicCode());
            System.out.println("publicMessage=" + applicationError.getMessage());
            System.out.println("sameCause=" + (original == driver.primary));
            System.out.println("causeType="
                    + original.getClass().getSimpleName());
            System.out.println("sqlState=" + original.getSQLState());
            System.out.println("vendorCode=" + original.getErrorCode());
            System.out.println("rootCause="
                    + original.getCause().getClass().getSimpleName());
            System.out.println("nextState="
                    + original.getNextException().getSQLState());
            System.out.println("suppressedCount="
                    + original.getSuppressed().length);
            System.out.println("suppressedState="
                    + ((SQLException) original.getSuppressed()[0]).getSQLState());
            System.out.println("publicMessageLeaksSecret="
                    + applicationError.getMessage().contains("secret@"));
            System.out.println("wrapperSuppressedCount="
                    + applicationError.getSuppressed().length);
        }

        SQLException retryable = new SQLTransactionRollbackException(
                "Serialization conflict", "40001", 1205);
        StorageFailure wrappedRetryable =
                new StorageFailure("ORDER_STORE_FAILED", retryable);
        System.out.println("transientCauseType="
                + wrappedRetryable.getCause().getClass().getSimpleName());
        System.out.println("transientState="
                + ((SQLException) wrappedRetryable.getCause()).getSQLState());

        RuntimeException lost = new RuntimeException("Operation failed");
        System.out.println("badWrapperCause=" + lost.getCause());

        IllegalStateException legacy = new IllegalStateException(
                "Legacy-style message");
        legacy.initCause(retryable);
        System.out.println("initCauseRetainsOriginal="
                + (legacy.getCause() == retryable));
    }
}
~~~

### 6.2. Compile and Run

Save the file as exact name **JdbcCausePreservationDemo.java**, using **JDK 17 or higher**:

~~~bash
javac -encoding UTF-8 --release 17 JdbcCausePreservationDemo.java
java JdbcCausePreservationDemo
~~~

These commands work in Windows PowerShell and Unix-like shells. **No DBMS, JDBC URL, username/password, Maven, Gradle, or JDBC driver JAR needed.** The fake PreparedStatement implements only the methods called by the example, while other methods deliberately report SQLFeatureNotSupportedException.

### 6.3. Verified Exact Stdout

~~~text
appCode=ORDER_STORE_FAILED
publicMessage=Unable to save order
sameCause=true
causeType=SQLIntegrityConstraintViolationException
sqlState=23505
vendorCode=7301
rootCause=IOException
nextState=01000
suppressedCount=1
suppressedState=HY000
publicMessageLeaksSecret=false
wrapperSuppressedCount=0
transientCauseType=SQLTransactionRollbackException
transientState=40001
badWrapperCause=null
initCauseRetainsOriginal=true
~~~

**Compiled and ran successfully on OpenJDK 24.0.2 with --release 17, matching all 16 stdout lines.** The program uses simulated values so output is deterministic; **it is not a claim that real drivers return the exact same SQLState/vendorCode**.

### 6.4. Explanation of Each Result Group

**Valid application exception:**

- **appCode=ORDER_STORE_FAILED**: public error code owned by the application.
- **publicMessage=Unable to save order**: stable message, keeping driver messages out of the public contract.
- **sameCause=true**: the wrapper points to the **exact same SQLException object**, not a recreated object carrying only a message.
- **causeType=SQLIntegrityConstraintViolationException**: original JDBC subtype is preserved.
- **sqlState=23505**, **vendorCode=7301**: fields of the original SQLException remain accessible.
- **rootCause=IOException**: the underlying Throwable cause stays in the cause chain.

**JDBC next-exception chain:**

- **nextState=01000**: the original SQLException has a next exception; wrapping did not drop it.
- **getNextException() differs from getCause()**. The program explicitly tests both.

**Suppressed cleanup error:**

- **suppressedCount=1**, **suppressedState=HY000**: while executeUpdate threw the primary SQLException, close also threw; try-with-resources added the close failure to original.getSuppressed().
- **wrapperSuppressedCount=0**: suppressed errors do not automatically move up to StorageFailure. You must inspect the original cause to read them.
- Thus this test proves both the primary failure and secondary cleanup failure are preserved.

**Message security:**

- **publicMessageLeaksSecret=false**: the wrapper's message does not contain the simulated sensitive string from the underlying SQLException.
- **This does not mean the entire exception is redacted**: calling printStackTrace() on the wrapper makes Java print the cause, including the original JDBC message. Never expose stack traces or raw cause objects to client APIs/public logs.

**Classification and anti-pattern:**

- **transientCauseType=SQLTransactionRollbackException**, **transientState=40001**: when the wrapper preserves cause, the JDBC error class and SQLState can still be inspected by an authorized handler.
- **badWrapperCause=null**: creating a RuntimeException with only a message does not retain original.
- **initCauseRetainsOriginal=true**: initCause still works, though a cause-accepting constructor should be preferred for new custom exceptions.

## 7. Preserving Cause Is Not Enough: Preserve Proper Classification Policy

When translating SQLException to an application exception, you may still need to classify:

- **SQLTransientException**: may be worth retrying if the operation is repeatable and budget/deadline remain.
- **SQLNonTransientException**: fix the root cause instead of blind-retrying.
- **SQLRecoverableException**: application-level recovery, at minimum closing the old Connection and opening a new Connection; may need to replay the entire transaction when **safe**.
- **SQLIntegrityConstraintViolationException**: may relate to unique/FK/check constraints; return “already exists” only after confirming business semantics, not solely from the class name.
- **SQLTransactionRollbackException**: may be a rollback from deadlock/serialization, requiring replaying the entire transaction rather than the last statement.

Wrapping **does not turn SQLRecoverableException into a RuntimeException safe to retry unconditionally**. If a COMMIT response was lost, the outcome may be unclear, and directly retrying an UPDATE/payment can execute the effect twice.

### 7.1. Classify Before Wrapping

~~~java
// Illustrative snippet inside catch (SQLException original).
boolean mayBeTransient = original instanceof SQLTransientException;
boolean requiresConnectionRecovery =
        original instanceof SQLRecoverableException;

throw new OrderStorageException(
        "ORDER_STORE_FAILED",
        "Unable to save order",
        original);
~~~

The repository layer can store **classification metadata** inside the exception/domain result if required by the application contract, yet **must not create a public retry flag** solely from Java subtype without evaluating idempotency. Code should centralize policy decisions instead of scattering retry logic across DAO/service/controller.

### 7.2. Or Classify After Wrapping

~~~java
// Illustrative snippet; applicationError is an OrderStorageException.
Throwable cause = applicationError.getCause();
if (cause instanceof SQLRecoverableException recoverable) {
    // Recovery per transaction owner and business-safety contract.
}
~~~

Pattern matching **instanceof** is supported in Java 17. Do not initiate replay merely upon seeing the cause is recoverable. First assess whether the transaction may have committed and whether the operation has idempotency protection.

### 7.3. Avoid Replaying at the Wrong Transaction Boundary

A “Storage failed” application exception may be thrown after:

~~~text
BEGIN
  INSERT order
  UPDATE inventory
  INSERT outbox event
COMMIT
~~~

If an error caused the transaction to definitely roll back, retrying may need to re-run the **entire workflow**. If a COMMIT response was lost, the outcome is unknown; you must **reconcile by operation ID** before replaying. A repository-level catch must not unilaterally decide all of that if it does not own the transaction.

**Preserving cause** is necessary for debugging, while **preserving transaction/commit semantics** is necessary for system correctness.

## 8. Exception Translation and Public API Responses

A sensible layering approach:

1. Repository catches **SQLException original** and creates **OrderStorageException(safeMessage, original)**.
2. Application service decides the business action: retry if proven safe-to-repeat, or return an error.
3. Global error handler maps the **application error code** to a safe HTTP/gRPC response.
4. Server observability records error classification and correlation ID, logging driver/cause details only to authorized channels with proper redaction.

Example **public response**:

~~~json
{
  "code": "ORDER_STORE_FAILED",
  "message": "Unable to save order",
  "requestId": "req-example-123"
}
~~~

**This is illustrative JSON**, without SQLState/vendorCode, SQL text, email, or database endpoint. The ID is a dummy value, not real data.

Information that **should not be returned directly** via public APIs:

- SQL statements with parameter values or containing user input.
- Unscreened SQLException.getMessage().
- Database account, JDBC URL, internal hostname, or credentials.
- Full stack trace, next exception chain, and suppressed diagnostics.
- Unique key values containing emails/personal identifiers.
- Internal vendor codes if they fingerprint database infrastructure.

### 8.1. Do Not Drop Diagnostics Just to Avoid Data Leaks

The right solution is not deleting cause, but **controlling where cause is serialized/logged**. Internally, operations teams may need SQLState, vendor code, driver version, sanitized operation name, connection context, and error correlation ID.

If your organization enforces strict log security policies, collect **sanitized** fields instead of printing full stack traces. Keeping cause in memory **does not force** public loggers to render it.

### 8.2. Avoid Serializing Exception Objects

Never pass a RuntimeException/Throwable directly to a JSON serializer expecting nested causes to be safe. Throwable has many fields and nested relationships. Build a dedicated **response DTO** containing only approved fields.

### 8.3. When to Use HTTP 409 vs 500?

An **SQLIntegrityConstraintViolationException** does not automatically prove a case should return **409 Conflict**. It could be an internal foreign-key bug or an infrastructure constraint. Only when the business contract clearly defines “resource already exists” or a client-resolvable conflict should the service map to 409. Other cases may be a server error with a safe public code.

Likewise, never return 503 merely because any SQLException was wrapped as a persistence exception; verify it is genuinely service unavailable and provide appropriate retry guidance.

## 9. When Multiple Places Throw, Preserve Cause Intentionally

### 9.1. Wrap at Abstraction Transitions

~~~text
JDBC SQLException
      │
      ▼
Repository translates to OrderStorageException + original cause
      │
      ▼
Service uses the exact OrderStorageException
      │
      ▼
Controller/API creates safe response
~~~

If the service catches OrderStorageException only to throw new ServiceException("Failure", e) without adding meaning/domain context, the system accumulates noisy wrapper layers and makes locating key errors harder.

If there is a genuine second abstraction transition (e.g., storage failure broke a business transaction with its own error code), wrapping while preserving cause is still fine, provided there is a **clear reason** and a stable public error contract.

### 9.2. Do Not “Replace” SQLException with a New Causeless SQLException

~~~java
// WRONG: constructs another SQLException from message only.
catch (SQLException e) {
    throw new SQLException("Persistence failed", e.getSQLState());
}
~~~

This looks like it keeps SQLState, yet **drops the original object**, potentially losing vendor code, original subclass, nested cause, next chain, and suppressed cleanup errors.

If a contract truly forces throwing a new SQLException, **SQLException has constructors accepting cause**, e.g.:

~~~java
// Illustrative snippet when API must continue declaring throws SQLException.
catch (SQLException original) {
    throw new SQLException(
            "Persistence failed", original.getSQLState(),
            original.getErrorCode(), original);
}
~~~

Still, when “translating to an application exception”, the new class should reflect the **application abstraction** rather than cloning another SQLException.

### 9.3. Do Not Copy Only getStackTrace

~~~java
// WRONG: stacktrace copy is not a causal link.
RuntimeException copy = new RuntimeException("Failed");
copy.setStackTrace(original.getStackTrace());
throw copy;
~~~

This loses the original SQL runtime type and essential methods. Preserving original cause is the right approach.

## 10. Error Context: Add the Right Info, Avoid Confusing Error Sources

An application exception can add:

- **Operation code**: ORDER_STORE_FAILED, ORDER_LOOKUP_FAILED.
- **Stable subsystem name**: storage, customer repository.
- **Correlation ID** if permitted by policy.
- **Internal retry classification** when clearly defined.
- **Sanitized context**: excluding raw SQL parameters, tokens, passwords, PII.

Do not use **SQLException.getMessage()** as a default context field. The message may carry private data. A Java exception with cause can still be logged on internal channels per policy, while keeping **public responses** separate.

### 10.1. Avoid Interpolating Raw SQL

Avoid:

~~~java
// WRONG code: can leak SQL statements and data in logs/APIs.
throw new RuntimeException(
        "SQL failed: " + sql + " params=" + params, original);
~~~

Even though cause is kept, the wrapper's message already embeds potentially sensitive data. Use an **operation code** and controlled fields instead.

### 10.2. Are SQLState/Vendor Code Enough to Debug?

Not always: DBMS version, driver name/version, schema migration state, connection pool status, trace ID, and exception chain may be needed. Still, do not log everything at DEBUG level in production if security or cost risks exist.

A good internal event template might look like:

~~~text
operation=ORDER_STORE
publicCode=ORDER_STORE_FAILED
jdbcExceptionType=SQLIntegrityConstraintViolationException
sqlState=23505
vendorCode=7301
correlationId=req-example-123
causePresent=true
nextExceptionCount=1
suppressedCount=1
~~~

**These values are illustrative test data**, not real production logs. Omit SQL parameters and email addresses.

## 11. try-with-resources and Preserving Cleanup Errors

### 11.1. Why finally Easily Masks Errors When Written Improperly

If code closes resources manually in finally:

~~~java
// Snippet illustrating a pattern prone to masking errors.
try {
    doJdbcWork();
} finally {
    statement.close(); // If close throws, it can mask the primary error.
}
~~~

If **doJdbcWork()** throws SQLException and **statement.close()** also throws SQLException, callers may see only the close failure unless handled carefully.

### 11.2. try-with-resources Preserves the Primary Error

~~~java
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.executeUpdate(); // Throws primary SQLException.
} catch (SQLException original) {
    // original.getSuppressed() may contain SQLException from ps.close().
    throw new OrderStorageException(
            "ORDER_STORE_FAILED", "Unable to save order", original);
}
~~~

**sql** and **connection** are provided by the caller; this is an illustrative snippet. With try-with-resources, Java preserves the first exception from the body as primary and calls addSuppressed for close errors.

**If the body succeeds and close fails**, the close exception becomes primary. Therefore, do not assume every SQLException caught after TWR came from execute.

### 11.3. Custom Cleanup with Multiple JDBC Resources

In code unable to use TWR for a specific resource, you must:

- Keep the **primary Throwable**.
- Attempt to clean up every created resource.
- If cleanup fails, **addSuppressed** onto primary when appropriate.
- If no primary exists, decide to report the cleanup failure as primary.
- Never suppress primary onto itself (Java forbids self-suppression).
- Never catch and discard every cleanup error without an operational policy.

**Throwable.addSuppressed** remains supported and is used by Java TWR; it is not a legacy API. Use it when multiple sibling failures genuinely occur rather than trying to turn every error into an uninformative long chain.

### 11.4. Accessing Suppressed at the Right Level After Wrapping

~~~java
// Illustrative snippet once StorageFailure applicationError is caught.
Throwable original = applicationError.getCause();
Throwable[] cleanup = original.getSuppressed();

// Do not assume applicationError.getSuppressed() equals cleanup.
~~~

As in the runnable example, wrapperSuppressedCount=0 while original suppressedCount=1. **This is the expected result**, not a Java bug.

## 12. Translating SQL Errors to Application Exceptions Inside Transactions

### 12.1. Repository Is Not the Transaction Owner

If a transaction manager opens Connection and transaction, the repository should usually manage only PreparedStatement/ResultSet; do not commit/rollback or close Connection yourself unless granted ownership.

Exception translation:

~~~text
Service transaction scope
      │
      ├── Repository.saveA() → JDBC
      ├── Repository.saveB() → JDBC
      ├── Repository.saveC() → JDBC error
      │                       └── DomainStorageException(cause=SQLException)
      │
      └── Transaction manager decides rollback/recovery
~~~

If a repository catches SQLException, calls commit/rollback, and “turns the error into success”, the transaction manager may lose track of true state. Preserving cause gives the coordinator/handler context, while **never replacing ownership protocols**.

### 12.2. Do Not Lose Rollback/Commit Outcome Information

With **SQLTransactionRollbackException**, the application may need to replay the entire transaction if the workflow is repeatable. With **SQLRecoverableException**, a new Connection is required. With **lost COMMIT response**, the outcome may already be committed: do not blind-retry; reconcile by idempotency key/status.

When wrapping, the original SQLException class remains in the cause chain, yet handlers must **be cautious about transaction outcomes**. “Cause is transient” does not mean “mutation repeatable”.

### 12.3. Transaction Side Effects Outside JDBC

In a workflow that both writes to the DB and sends an email or message, DB rollback does not recall the already-sent email/message. Retrying the entire workflow without idempotency/outbox can send multiple times. Cause preservation aids diagnostics; correctness requires a **business-level consistency strategy**.

## 13. Exceptions During Batch or LOB Execution

### 13.1. BatchUpdateException

**BatchUpdateException** holds **update counts** for statements in the batch and may have next exceptions. If you copy only the message into an AppException, you lose the ability to inspect partial outcomes. By keeping the original cause, authorized layers can inspect:

~~~java
// Illustrative snippet after catching an application exception with JDBC cause.
Throwable cause = applicationError.getCause();
if (cause instanceof java.sql.BatchUpdateException batch) {
    int[] counts = batch.getUpdateCounts();
    // Interpret per JDBC/driver/transaction contract.
}
~~~

Even with counts, **do not assume the whole batch can be retried**: partial successes or unclear commit outcomes may exist.

### 13.2. SQLClientInfoException

**SQLClientInfoException** provides **getFailedProperties()**, indicating rejected client information properties. Keeping the original SQLException preserves that subclass's dedicated map if callers truly need to investigate.

~~~java
// Illustrative snippet; applicationError has SQLException as cause.
Throwable cause = applicationError.getCause();
if (cause instanceof java.sql.SQLClientInfoException clientInfoError) {
    var failed = clientInfoError.getFailedProperties();
    // Log property names/reasons safely; do not log sensitive values.
}
~~~

Do not build a new generic SQLException solely from SQLState if you need subclass data such as update counts or failed properties.

### 13.3. LOB/SQLXML Resource Failures

An operation may fail while reading data or freeing Blob/Clob/SQLXML. If close/free during cleanup also fails, preserve primary and secondary errors at the right levels. **free()** on JDBC LOBs does not change DB data; it releases object resources. Never discard the primary read/write cause and throw only “cleanup failed”.

## 14. Testing Application Exception Translation

### 14.1. Unit Tests Without a DBMS

Use a test double or stub DAO producing SQLException with SQLState, vendor code, cause, next, and suppressed. Key assertions:

| Check | Expected |
| --- | --- |
| Stable public code | ORDER_STORE_FAILED |
| Safe public message | Does not copy driver message, SQL, or PII |
| Wrapper.getCause | Exact reference to original SQLException |
| Cause runtime class | Preserves subclass, e.g. SQLIntegrityConstraintViolationException |
| SQLState/vendorCode | Accessible from original |
| Root cause | Underlying Throwable still present |
| Next exception | Original SQL chain intact |
| Suppressed | Close failure preserved on original |
| Wrapper suppressed | Not required to be copied from original by default |
| Retry classification | Can inspect original subtype without auto blind-retrying |
| No swallowed failure | Repository throws error to caller |
| No duplicate logging | Single layer responsible for rendering errors |
| Safe API response | Does not serialize Throwable/stacktrace |

The runnable code in section 6 is itself a unit demonstration satisfying many rows above without needing a DBMS.

### 14.2. Integration Tests with a Real JDBC Driver

Some driver/DBMS behaviors cannot be proven by fakes:

1. Which **SQLException subtype**, SQLState, and vendorCode does a duplicate unique key produce?
2. Does the driver chain **getNextException()** on batch/failover errors?
3. How can Statement/ResultSet/Connection.close attach suppressed errors?
4. How do transaction rollback/commit failures map?
5. Does the connection pool close/evict broken sessions properly?
6. Do error messages contain sensitive client data/SQL parameters?
7. Does error translation behavior change when driver or DBMS versions are upgraded?
8. Does the global error handler return only public fields?
9. How many times is an error logged? Is there a trace/correlation ID for internal lookup?
10. Does the cause chain preserve specific subclasses like BatchUpdateException and counts?
11. SQLState fields can be null; do loggers/metrics handle null safely?
12. Do transaction boundaries preserve service failure and rollback policies?

**Never intentionally induce destructive errors on a production database**. Create appropriate test schemas/data and use low-privilege credentials for testing.

### 14.3. Testing for Zero Data Leaks

Choose a synthetic string like secret@example.invalid inside the test's underlying SQLException. Verify:

- **Public message** does not contain that string.
- **Response DTO** does not contain the original cause.
- **Internal diagnostics** record only sanitized SQLState/vendor code and permitted context.
- **Do not print full stack traces** in public channels.
- Log channels carrying full causes must be reviewed for access permissions and retention.
- Redaction mechanisms exist when driver messages contain PII or tokens.

In the program, **publicMessageLeaksSecret=false** proves the public message alone is safe; it **does not prove stack traces are automatically sanitized**.

## 15. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| new AppException(e.getMessage()) | Loses original cause and leaks message | Cause constructor + safeMessage |
| new RuntimeException("failed") | Lacks SQLState/vendor code/original stack | super(message, cause) |
| new SQLException("error", state) | Loses subtype/next/suppressed if original dropped | Use cause constructor or keep original |
| Catch then printStackTrace and return | Reports false success | Propagate appropriate application exception |
| Multiple wrap layers without reason | Long, confusing stack traces | Wrap at abstraction boundary |
| Log full exception at every layer | Duplicate logs, possible data leaks | Log once at appropriate boundary |
| Drop cause for redaction | Loses diagnostics | Keep cause internally, separate public DTO |
| Serialize exception object to JSON | Leaks SQL/PII/stacktrace | Response DTO with safe fields only |
| Copy stacktrace manually without cause | Loses chain and subtype | Keep original Throwable reference |
| Treat getNextException as getCause | Misses JDBC diagnostics | Read both chains separately |
| Treat wrapper.getSuppressed as original's suppressed | Misses cleanup failure | Read original.getSuppressed |
| Catch Throwable/Exception too broadly | Hides programming bugs and cancellation | Catch SQLException at JDBC boundary |
| Retry solely from SQLState | Wrong commit/transaction outcome | Business safe-to-repeat + driver mapping |
| Generic wrapper hides BatchUpdateException | Cannot read counts | Keep original subclass in cause |
| Catch SQLRecoverableException and rerun old statement | Uses broken session | Reconnect, replay entire transaction when safe |
| Custom constructor taking only String | Hard to preserve cause | Add (message, Throwable) overload |
| initCause after constructor already set cause | IllegalStateException | Pick one single way to assign cause |
| finally close masks primary error | Loses initial execute error | try-with-resources/addSuppressed |
| Fake test passes → assume vendor behaves identically | Wrong driver assumptions | Real integration tests |

## 16. Practice Exercises

1. Run the program and explain why **sameCause=true** even though the wrapper and SQLException are two different objects.
2. Change the wrapper to **new RuntimeException(original.getMessage())** and compare getCause, SQLState, and public message.
3. Change to **new RuntimeException("Failed", original)** and explain why cause is preserved yet the application error contract remains unclear.
4. Change the fake error's SQLState/vendorCode and verify original values remain intact after wrapping.
5. Remove **setNextException(...)** and inspect nextState; write code handling null safely.
6. Change fake close not to throw SQLException; predict suppressedCount.
7. Add a second SQLException close failure via nested resources; check suppressed count/order.
8. Try **printStackTrace** on the wrapper in a **local test environment**, observe Caused by/Suppressed, and explain why stack traces must not be exposed on public APIs.
9. Create a checked StorageOperationException extends Exception with a constructor accepting the original SQLException.
10. Write a global exception handler returning a safe error DTO without serializing Throwable.
11. Add an SQLTransactionRollbackException check on the underlying cause and build a **whole-transaction** retry policy when the operation is idempotent.
12. Create a fake BatchUpdateException containing updateCounts; verify the wrapper still allows accessing counts.
13. Create an SQLException whose getCause() is IOException and has another next SQLException; draw the graph diagram.
14. Write a logger recording **operation/code/SQLState/vendorCode** without database messages/SQL parameters.
15. Test that SQLException.getSQLState() can be null; prevent metrics from crashing.
16. Try calling **initCause** twice and catch IllegalStateException; explain why a cause-accepting constructor is better.
17. Verify that an application exception at the service layer is not re-wrapped solely to alter text.
18. Design integration tests against a test DB for unique constraints, batch failures, and cleanup errors.
19. Design a redaction policy so internal logs retain root causes without disseminating credentials/PII.
20. Explain why **preserving cause** helps observability yet **does not replace idempotency** in write business logic.

## 17. Production Checklist

- [ ] Translate SQLException only at clear abstraction boundaries.
- [ ] Custom application exceptions have a cause-accepting constructor calling super(message, cause).
- [ ] Original SQLException object remains the cause or sits in the cause chain.
- [ ] Public code/message are app-defined and contain no SQL/PII/secrets.
- [ ] Never use driver getMessage()/toString() as the public message.
- [ ] Never serialize Throwable/stacktrace/nextException into API responses.
- [ ] SQLState/vendor code, class name, and correlation ID are safely queryable internally.
- [ ] Distinguish cause chain, SQLException next-exception chain, and suppressed chain.
- [ ] When try-with-resources close fails, primary exception is preserved and close failure is suppressed.
- [ ] Never catch Throwable and turn everything into a persistence failure.
- [ ] Never duplicate-log across every layer or drop errors and return success.
- [ ] Never manually overwrite stack traces to fake causes.
- [ ] Never use initCause when a constructor already sets cause; new custom exceptions should have cause constructors.
- [ ] Never blind-retry solely because the underlying exception is transient/recoverable.
- [ ] Commit ambiguity requires idempotency/reconciliation, without losing transaction context.
- [ ] BatchUpdateException/update counts and subclass metadata remain accessible.
- [ ] Tests exist for driver errors, cleanup errors, SQLState=null, next/suppressed, and public responses.
- [ ] Docs/logging/exception mapping match the current JDBC driver + database versions.
- [ ] Connection/PreparedStatement/ResultSet are closed according to ownership without breaking the transaction manager.
- [ ] Never use a JDBC test double as proof of real SQL execution by a driver.

## Conclusion

**Preserving the error cause when translating to application exceptions** is a core design requirement of JDBC systems. The standard pattern is **catch (SQLException original) → throw new ApplicationException(safeMessage, original)**, with custom constructors calling **super(message, cause)**. Every detail of the original SQLException (SQLState, vendor code, subtype, next chain, cause, and suppressed cleanup errors) remains accessible from cause.

Public layers receive only **safe codes and messages**; diagnostic layers can access full causes under security procedures. Do not discard cause merely for redaction, and never log or serialize full exceptions where clients can see them. At the same time, preserving cause aids observability and error classification, yet **does not prove retrying is safe**, especially when a transaction COMMIT outcome is unknown.

**Current Official Documentation:**

- [Throwable — Java SE 26 (getCause, constructors, initCause, suppressed)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Throwable.html)
- [SQLException — Java SE 26 (SQLState, vendorCode, next exception)](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLException.html)
- [SQLIntegrityConstraintViolationException — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLIntegrityConstraintViolationException.html)
- [SQLTransactionRollbackException — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLTransactionRollbackException.html)
- [BatchUpdateException — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/BatchUpdateException.html)
- [SQLClientInfoException — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLClientInfoException.html)
- [Throwable — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Throwable.html)
- [SQLException — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/SQLException.html)
