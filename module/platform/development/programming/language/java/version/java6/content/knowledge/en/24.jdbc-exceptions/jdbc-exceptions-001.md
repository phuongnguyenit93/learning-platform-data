# JDBC Exceptions: SQLTransientException, SQLNonTransientException, and SQLRecoverableException

## Learning Objectives

**SQLException** is the central exception in JDBC. When an SQL statement or Connection operation fails, the application needs to know not only the **cause** but also whether to **stop, retry the operation, or recreate the connection and transaction**. JDBC distinguishes three exception groups that have direct implications for recovery strategies:

- **SQLTransientException**: an error that may disappear when the operation is retried **without the application having to fix the root cause at the application level**.
- **SQLNonTransientException**: as long as the root cause has not been fixed, retrying the same operation tends to keep failing.
- **SQLRecoverableException**: the operation may succeed after the application performs **recovery steps**. According to the API, at a minimum it must **close the current Connection, acquire a new Connection**, and then, if safe, **replay the entire transaction** (or distributed transaction branch).

**Key Warning:** The exception type describes recoverability at the JDBC layer; **it does not prove that replaying a business operation is safe**. If a client sends COMMIT and loses the connection before receiving a response, the transaction may have already committed. Retrying a payment or an INSERT without idempotency can cause double effects.

After this lesson, you will be able to:

1. Read the **JDBC exception hierarchy** and common subclasses accurately.
2. Distinguish **operation retry** from **full transaction replay** and **reconnect**.
3. Understand **SQLState, vendor error code, getNextException(), getCause(), getSuppressed()**.
4. Avoid the misconception that **SQLState class 08 is always transient**.
5. Understand why **SQLTransactionRollbackException** requires an appropriate transaction boundary.
6. Evaluate **idempotency**, commit outcome ambiguity, and external side effects before retrying.
7. Write a policy with **bounded attempts, backoff, jitter, deadline, cancellation, and connection cleanup**.
8. Compile and run a standalone **Java 17+** example simulating the three exception groups using JDBC dynamic proxies.
9. Distinguish a tested Java simulation from behavior that must be verified against a real database driver/server.

**Current Version:** APIs in **java.sql** remain supported in Java 17+ and Java SE 26. The runnable sample in this lesson was tested on **OpenJDK 24.0.2**, using **javac --release 17**. Only current, applicable knowledge is used.

## 1. JDBC Exception Hierarchy

~~~text
java.lang.Exception
  └── java.sql.SQLException
      ├── SQLTransientException
      │   ├── SQLTimeoutException
      │   ├── SQLTransactionRollbackException
      │   └── SQLTransientConnectionException
      │
      ├── SQLNonTransientException
      │   ├── SQLDataException
      │   ├── SQLFeatureNotSupportedException
      │   ├── SQLIntegrityConstraintViolationException
      │   ├── SQLInvalidAuthorizationSpecException
      │   ├── SQLNonTransientConnectionException
      │   └── SQLSyntaxErrorException
      │
      ├── SQLRecoverableException
      │
      ├── BatchUpdateException
      ├── SQLClientInfoException
      ├── SQLWarning
      └── other branches
~~~

The three main groups are **three direct subclasses of SQLException**; SQLRecoverableException is not a subclass of SQLTransientException. Therefore, code that only catches **SQLTransientException** will not automatically catch **SQLRecoverableException**.

**BatchUpdateException**, **SQLClientInfoException**, and **SQLWarning** also do not automatically fall into those three groups. In particular, SQLWarning is usually retrieved via **Statement.getWarnings()** or **Connection.getWarnings()**, and should not be treated as a request error that must be retried.

### 1.1. Quick Comparison

| Class | Meaning | Default Decision to Consider |
| --- | --- | --- |
| **SQLTransientException** | May succeed on retry if the temporary condition passes | Retry only if the operation is repeatable and deadline/budget remain |
| **SQLNonTransientException** | The same operation is likely to fail again unless the cause is fixed | Stop; fix SQL, data, permissions, schema, or driver |
| **SQLRecoverableException** | Requires app-level recovery, at least a new connection | Close old connection; restore state and replay the entire transaction if safe |
| **Unclassified SQLException** | Insufficient information to retry automatically | Stop, collect SQLState/vendor code and driver docs |
| **SQLWarning** | Warning information | Process the warning chain; do not treat as an automatic retry decision |

### 1.2. Same Error Name, Different Business Impact

Two services may receive the same SQLTransientException yet require different reasonable actions. A **pure SELECT** (without side effects) can usually be retried within budget. An **UPDATE balance = balance + 100** must not be re-issued if it is unknown whether the previous attempt committed.

Therefore, a retry decision has two layers: **JDBC recoverability** and **business safety to repeat**.

## 2. SQLTransientException: Errors That May Clear on Retry

**SQLTransientException extends SQLException**. According to Javadoc, it describes an error where the previously failed operation **might** succeed if retried **without application-level intervention** to change the cause.

The keyword is **“might”**, not “guaranteed”. Transient does not mean infinite retries, nor does it prove that the old transaction is still valid.

### 2.1. Direct Subclasses

| Subclass | Typically Represents | What Must Be Checked |
| --- | --- | --- |
| **SQLTimeoutException** | Query/login timeout according to the related JDBC timeout APIs | The statement may have caused side effects; is there remaining deadline? |
| **SQLTransactionRollbackException** | Transaction rollback, such as serialization/deadlock according to the driver | Should the entire transaction be replayed rather than only the last statement? |
| **SQLTransientConnectionException** | Connection error assessed by the driver as temporary | Is the connection still healthy or does a new one need to be created? |

**SQLTimeoutException** can occur when a query exceeds a threshold, the server is overloaded, or the network is slow. If a fixed SQL query always takes several minutes while the timeout is 1 second, retrying many times only wastes resources; the query/configuration needs to be fixed first.

**SQLTransactionRollbackException** is commonly associated with SQLState class **40**. When a transaction is rolled back, earlier successful steps in the same transaction no longer exist either; do not retry only the final statement while ignoring the full business context.

**SQLTransientConnectionException** may use SQLState class **08**, but not all class 08 errors are transient: JDBC also has **SQLNonTransientConnectionException**.

### 2.2. Deadlock/Serialization Conflict Example

~~~text
BEGIN transaction
  1. SELECT required data
  2. UPDATE inventory quantity
  3. INSERT order / outbox record
COMMIT
~~~

When the transaction is rolled back due to a serialization conflict at step 3, the right approach if the operation is repeatable is:

1. End the failed transaction scope.
2. Wait an appropriate backoff if needed.
3. Start a new transaction.
4. Run the **entire workflow** again with the same input and idempotency policy.
5. Commit and verify the business result.

Do not re-send only the INSERT step into an already rolled-back transaction and expect the system to be correct.

### 2.3. Timeout Does Not Prove the Server Did Nothing

~~~text
Client sends UPDATE or COMMIT
            │
            ▼
Server may have executed/committed
            │
Client times out/loses connection before response
            │
            ▼
Client cannot know the actual outcome for certain
~~~

If a non-idempotent operation is repeated, **double insert, double charge, or duplicate event** can occur. A timeout is only an error signal, not proof of rollback.

## 3. SQLNonTransientException: Fix the Root Cause

**SQLNonTransientException extends SQLException**. This class indicates that unless the root cause is fixed, **repeating the exact same** operation will not resolve the problem under JDBC classification.

| Subclass | Example | How to Handle |
| --- | --- | --- |
| **SQLSyntaxErrorException** | Malformed query/missing column or driver-defined violation | Fix query/schema/query builder |
| **SQLIntegrityConstraintViolationException** | Unique/FK/check constraint | Fix data or reconcile idempotency |
| **SQLDataException** | Conversion, overflow, invalid data | Validate input/type mapping |
| **SQLInvalidAuthorizationSpecException** | Incorrect account/privileges/authorization config | Fix credentials/permissions; do not log secrets |
| **SQLFeatureNotSupportedException** | Driver/API/DBMS does not support the feature | Choose a supported approach or upgrade the driver |
| **SQLNonTransientConnectionException** | Connection failed due to a cause that will not resolve on its own | Fix endpoint/TLS/auth/config or related component |

**Non-transient does not mean permanent.** After deploying a migration or granting the right permissions, the operation can succeed. It means **do not retry while the same cause has not changed**.

### 3.1. Invalid Syntax Does Not Fix Itself

~~~java
// Illustrative snippet, not a standalone Java file.
try (PreparedStatement ps = connection.prepareStatement(
        "SELEC label FROM widgets")) {
    ps.executeQuery();
} catch (SQLSyntaxErrorException e) {
    // Do not repeat the same broken statement just because retry budget remains.
    throw e;
}
~~~

No amount of backoff automatically turns **SELEC** into **SELECT**.

### 3.2. Unique Constraint Violation and Idempotency

An INSERT with an idempotency key may hit a **unique constraint violation** because the previous request already completed. That case can be handled with a **status query and result comparison** per contract, instead of retrying the INSERT. Clearly distinguish “returning the previous result for a duplicate request” from “re-running a write operation”.

## 4. SQLRecoverableException: Recover Connection and Entire Transaction

**SQLRecoverableException extends SQLException directly**. Java SE 26 Javadoc describes an error where the operation may succeed if the application performs **recovery steps**, then replays the **entire transaction** or a **transaction branch** in a distributed transaction.

**At a minimum:** **close the current connection, acquire a new connection**. Do not continue using the same physical session or old PreparedStatement and call execute again.

~~~text
SQLRecoverableException
     │
     ▼
Close/discard broken connection
     │
     ▼
Acquire new connection from pool/DataSource
     │
     ▼
Establish necessary transaction and session state
     │
     ▼
If commit outcome is unclear: reconcile first
     │
     ▼
Replay entire transaction when safe
~~~

Closing the connection restores DB access capability; **it does not prove that the old transaction rolled back**.

### 4.1. Ambiguous COMMIT Outcome Scenario

Suppose a payment:

~~~text
1. INSERT payment event
2. UPDATE balance
3. COMMIT sent to DB
4. DB may have committed
5. Connection lost before client receives ACK
~~~

Opening a new connection only lets you check/access the system again; it does not automatically answer **“did the payment complete?”**. Re-issuing the whole transaction without idempotency risks creating the effect a second time.

You must design an **idempotency key, unique constraint, operation-status query, reconciliation, transactional outbox**, or equivalent mechanism before deciding whether to replay or return the previous result.

### 4.2. State to Rebuild on the New Connection

The new connection may not preserve:

- Auto-commit, transaction isolation, schema/catalog, read-only settings.
- Temporary tables, session variables, tenant context.
- Prepared statements, cursors, ResultSet, JDBC LOB locators.
- Client-info metadata for diagnostics.
- Locks and session-local effects.
- State managed by an XA/JTA transaction coordinator.

Do not blindly copy all state from the failed connection; use pool/transaction-manager configuration according to ownership. **Do not transfer ResultSet/PreparedStatement from the old Connection to the new Connection**.

### 4.3. Distributed Transactions

For XA/JTA, Javadoc mentions a **transaction branch**. Distributed transaction recovery is the job of the transaction manager/coordinator following the recovery protocol. Do not catch recoverable and arbitrarily create a new XA branch, because the previous branch's outcome may already be committed or in an in-doubt state.

## 5. Retries Must Be Safe at the Business Level

Ask the critical question before every retry: **“If the previous attempt already succeeded on the server but the response was lost, will this attempt cause an unintended side effect?”**

| Operation | Preliminary Safety Policy | Reason |
| --- | --- | --- |
| Pure, side-effect-free SELECT | May be retried with bounds | No mutation; results may change over time |
| SELECT calling a data-writing function | Not by default | Even though named SELECT, it can mutate state |
| UPDATE balance = balance + 100 | No blind retry | May add twice |
| INSERT generating a new UUID per attempt | No blind retry | May create duplicate logical records |
| INSERT with idempotency key and dedupe | Retry/reconcile can be designed | Must verify result and uniqueness |
| UPDATE setting an absolute value | Depends | Triggers/outbox/audit may still run repeatedly |
| COMMIT timeout/lost response | No blind retry | Commit outcome unknown |
| Transaction confirmed rolled back and repeatable workflow | May retry **entire transaction** | Still need to control external side effects |
| Sending email/payment API before DB commit | No blind retry of whole workflow | External side effect may have already occurred |

Do not rely on SQL form alone to conclude full idempotency. Triggers, CDC, audit logs, or business events can occur even when the SQL statement looks simple.

### 5.1. Tools That Help Ensure Safety

- A unique **idempotency key** per business request.
- A **unique constraint** with deduplication/result lookup.
- A **transactional outbox** for publishing DB-related events.
- A **reconciliation query** after connection loss.
- An **operation state machine** (pending/completed/failed).
- **At-least-once delivery and idempotent consumer** for message processing.
- **Separating canonical business data from localized/log strings**; do not use text messages to determine transaction outcomes.

These are application-level responsibilities, not automatic features of SQLException.

## 6. SQLState, Vendor Code, Cause, and Next Exception

An SQLException often carries rich information:

~~~java
// Illustrative snippet inside catch (SQLException ex).
String sqlState = ex.getSQLState();
int vendorCode = ex.getErrorCode();
String message = ex.getMessage();
Throwable cause = ex.getCause();
SQLException next = ex.getNextException();
Throwable[] suppressed = ex.getSuppressed();
~~~

**SQLState** follows X/Open or SQL standard conventions; it can be null. **Vendor code** depends on the DBMS/driver and is not portable across vendors. **Message** is for diagnostics, not a contract to parse, and may contain sensitive inputs/tables/parameters.

**getNextException()** differs from **getCause()**: it is a linked chain of SQLExceptions. **getSuppressed()** may contain exceptions thrown when try-with-resources closes resources while a primary error is being thrown.

### 6.1. Commonly Associated SQLState Classes

| First Two Characters | Common Group | JDBC Subclass |
| --- | --- | --- |
| **08** | Connection exception | SQLTransientConnectionException **or** SQLNonTransientConnectionException |
| **40** | Transaction rollback | SQLTransactionRollbackException |
| **42** | Syntax/access rule | SQLSyntaxErrorException |
| **23** | Integrity constraint | SQLIntegrityConstraintViolationException |
| **22** | Data exception | SQLDataException |
| **28** | Authorization specification | SQLInvalidAuthorizationSpecException |
| **0A** | Unsupported feature | SQLFeatureNotSupportedException |

**There is no rule that SQLState starting with 08 is always retryable.** Connection exception classes can differ despite sharing the same SQLState class. A JDBC driver may also throw a **generic SQLException** or use vendor-specific codes instead of the expected Java subtype.

The values **08006, 08001, 40001, 42000, HY000, HYT00** in the demo program are **deterministic simulated** values, not a guarantee that every database returns the exact same codes.

### 6.2. Inspecting the Next-Exception Chain

~~~java
// Illustrative snippet with SQLException ex.
for (SQLException e = ex; e != null; e = e.getNextException()) {
    System.err.println("SQLState=" + e.getSQLState()
            + ", vendorCode=" + e.getErrorCode());
}
~~~

In production, limit the element count and guard against abnormal cyclic chains, and do not log SQL parameters/passwords/PII. Do not see a transient error in the next chain and decide to blind-retry if the primary exception or commit outcome is unclear.

### 6.3. Do Not Parse Messages to Retry

~~~java
// Incorrect policy code, illustrating only what to avoid.
if (ex.getMessage().contains("timeout")) {
    runMutationAgain();
}
~~~

Exception messages can be localized or change across vendors. “Timeout” does not specify whether the server committed. Prefer runtime subtype, tested SQLState/vendor mapping, and the business **safe-to-repeat policy**.

## 7. Bounded Retry, Backoff, and Pool Discipline

A production policy needs:

1. **Safe-to-repeat** confirmed by the business contract.
2. **Transaction owner** authorized to retry the entire workflow.
3. **Classification** by subclass, not just string message.
4. **Connection health** and proper recovery when recoverable.
5. **maxAttempts** including the initial attempt.
6. **End-to-end deadline** (request/SLA budget).
7. **Exponential backoff + jitter**, not a busy loop.
8. **Cancellation/interrupt** preserved.
9. **Resource cleanup** via try-with-resources and pool APIs.
10. **Observability** by type, SQLState, count, and duration without leaking data.
11. **Driver-specific mapping** verified on the target server/version.
12. **Default STOP** for unknown errors.
13. **Circuit breaker/concurrency controls** to prevent retry storms.

~~~text
Repeatable operation
        │
        ▼
Attempt 1 with new Connection
        │
      success ───> RETURN
        │ error
        ▼
Close ResultSet/Statement/Connection
        │
        ▼
Classify JDBC error + check business safety
        │
  ┌─────┼────────────────────────┐
  ▼     ▼                        ▼
Transient Recoverable      NonTransient/Unknown
  │     │                        │
  └──┬──┘                        └──> STOP
     │
     ▼
Deadline, budget remain, not cancelled?
     │
 no ─┴───> STOP
     │ yes
     ▼
Backoff+jitter → new attempt
~~~

### 7.1. Illustrative Backoff

~~~java
// Illustrative snippet; requires importing ThreadLocalRandom.
static void pauseBeforeRetry(int retryNumber) throws InterruptedException {
    int shift = Math.min(Math.max(retryNumber - 1, 0), 4);
    long upperBound = Math.min(1_000L, 50L << shift);
    long millis = java.util.concurrent.ThreadLocalRandom.current()
            .nextLong(upperBound + 1);
    Thread.sleep(millis);
}
~~~

This example **does not yet include deadline/cancellation checks** and is not called in the main test program so stdout stays deterministic. If the thread is interrupted, propagate/re-interrupt per the service contract. When many clients fail together, jitter/backpressure helps avoid everyone sending queries at the same instant.

### 7.2. Recoverable Requires Renewing the Connection

Connection.close() in a connection pool usually **returns the logical handle to the pool**, not necessarily closing the physical socket. With SQLRecoverableException, ensure that **the broken physical connection is not re-issued**, using pool error handling or appropriate eviction/invalidation APIs.

A test double counting Connection.close **does not prove** that a real pool evicted the physical session. Integration tests with the real JDBC driver and pool are required.

## 8. Standalone Java 17+ Example

The following program uses **dynamic proxies for Connection, PreparedStatement, and ResultSet** to create a **test double** without needing a DBMS, JDBC URL, credentials, or external JARs. It does not execute real SQL and does not simulate transactions/COMMIT; it only simulates errors in **executeQuery()** of a **SELECT assumed to be side-effect-free**.

It tests recoverable/reconnect, transient rollback, timeout, nontransient syntax error, generic SQLException, exhausted attempts, same SQLState with different Java classes, safe-to-repeat flag, SQLException chaining, and closed connection counts.

**Important:** Do not copy this SELECT retry loop into INSERT/UPDATE/COMMIT. It also omits retry delays/deadlines; those parts were explained above.

### 8.1. File JdbcExceptionPolicyDemo.java

~~~java
import java.lang.reflect.Proxy;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.SQLFeatureNotSupportedException;
import java.sql.SQLNonTransientConnectionException;
import java.sql.SQLRecoverableException;
import java.sql.SQLSyntaxErrorException;
import java.sql.SQLTimeoutException;
import java.sql.SQLTransactionRollbackException;
import java.sql.SQLTransientConnectionException;
import java.sql.SQLTransientException;

public final class JdbcExceptionPolicyDemo {
    enum Decision { RECONNECT, RETRY, STOP }

    @FunctionalInterface
    interface ConnectionFactory {
        Connection open() throws SQLException;
    }

    static Decision decide(SQLException problem, boolean repeatIsSafe) {
        if (!repeatIsSafe) return Decision.STOP;
        if (problem instanceof SQLRecoverableException) return Decision.RECONNECT;
        if (problem instanceof SQLTransientException) return Decision.RETRY;
        // Includes SQLNonTransientException and unclassified SQLException.
        return Decision.STOP;
    }

    // Only for a genuinely side-effect-free, repeatable SELECT.
    // No writes or ambiguous commit are ever retried here.
    static String readWithRetries(ConnectionFactory factory, long id, int maxAttempts)
            throws SQLException {
        if (maxAttempts < 1) throw new IllegalArgumentException("maxAttempts");
        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            try (Connection connection = factory.open();
                 PreparedStatement ps = connection.prepareStatement(
                         "SELECT label FROM widgets WHERE id = ?")) {
                ps.setLong(1, id);
                try (ResultSet rs = ps.executeQuery()) {
                    return rs.next() ? rs.getString(1) : null;
                }
            } catch (SQLException failure) {
                Decision decision = decide(failure, true);
                if (decision == Decision.STOP || attempt == maxAttempts) {
                    System.out.println("stop attempt=" + attempt
                            + " kind=" + decision
                            + " state=" + failure.getSQLState());
                    throw failure;
                }
                // The previous connection has been closed by try-with-resources.
                // A new one is acquired at the start of the next attempt.
                System.out.println("retry attempt=" + attempt
                        + " kind=" + decision
                        + " state=" + failure.getSQLState());
                // In production: bounded exponential backoff + jitter + deadline.
            }
        }
        throw new AssertionError("unreachable");
    }

    public static void main(String[] args) throws SQLException {
        ScriptedFactory recoverable = new ScriptedFactory(
                new SQLRecoverableException("Session lost", "08006", 1001));
        System.out.println("recoverableResult="
                + readWithRetries(recoverable, 42, 3));
        System.out.println("recoverableConnections="
                + recoverable.opened + "/" + recoverable.closed);

        ScriptedFactory transientFailure = new ScriptedFactory(
                new SQLTransactionRollbackException(
                        "Serialization conflict", "40001", 1213));
        System.out.println("transientResult="
                + readWithRetries(transientFailure, 42, 3));
        System.out.println("transientConnections="
                + transientFailure.opened + "/" + transientFailure.closed);

        ScriptedFactory timeout = new ScriptedFactory(
                new SQLTimeoutException("Query timed out", "HYT00", 3));
        System.out.println("timeoutResult="
                + readWithRetries(timeout, 42, 2));

        ScriptedFactory nontransient = new ScriptedFactory(
                new SQLSyntaxErrorException("Bad SQL", "42000", 1064));
        try {
            readWithRetries(nontransient, 42, 3);
        } catch (SQLSyntaxErrorException e) {
            System.out.println("nontransientState=" + e.getSQLState());
        }
        System.out.println("nontransientConnections="
                + nontransient.opened + "/" + nontransient.closed);

        ScriptedFactory unknown = new ScriptedFactory(
                new SQLException("Unclassified", "HY000", 77));
        try {
            readWithRetries(unknown, 42, 3);
        } catch (SQLException e) {
            System.out.println("unknownState=" + e.getSQLState());
        }

        ScriptedFactory exhausted = new ScriptedFactory(
                new SQLTransactionRollbackException("Conflict 1", "40001"),
                new SQLTransactionRollbackException("Conflict 2", "40001"),
                new SQLTransactionRollbackException("Conflict 3", "40001"));
        try {
            readWithRetries(exhausted, 42, 3);
        } catch (SQLTransactionRollbackException e) {
            System.out.println("exhaustedState=" + e.getSQLState());
        }
        System.out.println("exhaustedConnections="
                + exhausted.opened + "/" + exhausted.closed);

        System.out.println("state08Transient=" + decide(
                new SQLTransientConnectionException("Busy", "08001"), true));
        System.out.println("state08NonTransient=" + decide(
                new SQLNonTransientConnectionException("Bad config", "08001"), true));
        System.out.println("unsafeRecoverable=" + decide(
                new SQLRecoverableException("Commit outcome unknown", "08006"), false));

        SQLException primary = new SQLException("Primary", "HY000", 1);
        primary.setNextException(new SQLException("Secondary", "01000", 2));
        System.out.println("nextExceptionState="
                + primary.getNextException().getSQLState());
    }

    // Deterministic JDBC test double; does not contact a database.
    static final class ScriptedFactory implements ConnectionFactory {
        final SQLException[] failures;
        int opened;
        int closed;
        ScriptedFactory(SQLException... failures) {
            this.failures = failures;
        }

        @Override
        public Connection open() {
            int current = opened++;
            SQLException scripted = current < failures.length
                    ? failures[current] : null;
            boolean[] isClosed = {false};
            return (Connection) Proxy.newProxyInstance(
                    JdbcExceptionPolicyDemo.class.getClassLoader(),
                    new Class<?>[] {Connection.class},
                    (proxy, method, args) -> {
                        switch (method.getName()) {
                            case "prepareStatement":
                                return statement(scripted);
                            case "close":
                                if (!isClosed[0]) {
                                    isClosed[0] = true;
                                    closed++;
                                }
                                return null;
                            case "isClosed":
                                return isClosed[0];
                            default:
                                throw new SQLFeatureNotSupportedException(
                                        "Not implemented in fake: " + method.getName());
                        }
                    });
        }

        static PreparedStatement statement(SQLException scripted) {
            return (PreparedStatement) Proxy.newProxyInstance(
                    JdbcExceptionPolicyDemo.class.getClassLoader(),
                    new Class<?>[] {PreparedStatement.class},
                    (proxy, method, args) -> {
                        switch (method.getName()) {
                            case "setLong":
                            case "close":
                                return null;
                            case "executeQuery":
                                if (scripted != null) throw scripted;
                                return resultSet();
                            default:
                                throw new SQLFeatureNotSupportedException(
                                        "Not implemented in fake: " + method.getName());
                        }
                    });
        }

        static ResultSet resultSet() {
            boolean[] next = {true};
            return (ResultSet) Proxy.newProxyInstance(
                    JdbcExceptionPolicyDemo.class.getClassLoader(),
                    new Class<?>[] {ResultSet.class},
                    (proxy, method, args) -> {
                        switch (method.getName()) {
                            case "next":
                                if (next[0]) {
                                    next[0] = false;
                                    return true;
                                }
                                return false;
                            case "getString":
                                return "widget-42";
                            case "close":
                                return null;
                            default:
                                throw new SQLFeatureNotSupportedException(
                                        "Not implemented in fake: " + method.getName());
                        }
                    });
        }
    }
}
~~~

### 8.2. Compile and Run

~~~bash
javac -encoding UTF-8 --release 17 JdbcExceptionPolicyDemo.java
java JdbcExceptionPolicyDemo
~~~

Windows PowerShell uses the same two commands above. The program does not require a DataSource, JDBC URL, database server, or libraries outside the JDK.

### 8.3. Verified Exact Stdout

~~~text
retry attempt=1 kind=RECONNECT state=08006
recoverableResult=widget-42
recoverableConnections=2/2
retry attempt=1 kind=RETRY state=40001
transientResult=widget-42
transientConnections=2/2
retry attempt=1 kind=RETRY state=HYT00
timeoutResult=widget-42
stop attempt=1 kind=STOP state=42000
nontransientState=42000
nontransientConnections=1/1
stop attempt=1 kind=STOP state=HY000
unknownState=HY000
retry attempt=1 kind=RETRY state=40001
retry attempt=2 kind=RETRY state=40001
stop attempt=3 kind=RETRY state=40001
exhaustedState=40001
exhaustedConnections=3/3
state08Transient=RETRY
state08NonTransient=STOP
unsafeRecoverable=STOP
nextExceptionState=01000
~~~

**Exact match of 22 stdout lines** after compiling on OpenJDK 24.0.2 with **--release 17**. This is a **JDBC test double** result, not the output of a real database.

### 8.4. Interpreting the Cases

**Recoverable:** Attempt 1 throws SQLRecoverableException (08006). The handler classifies it as **RECONNECT**, closes the old Connection, acquires a new Connection on the next attempt, and receives widget-42. **recoverableConnections=2/2** verifies cleanup in the fake.

**Transient rollback:** Attempt 1 throws SQLTransactionRollbackException (40001). The SELECT operation is safe so the retry succeeds; **transientConnections=2/2**.

**Timeout:** SQLTimeoutException (HYT00) is classified as RETRY for a read-only operation. A timeout on UPDATE/COMMIT may have a different outcome, so do not generalize.

**Non-transient:** SQLSyntaxErrorException (42000) stops immediately on attempt 1. **nontransientConnections=1/1** verifies the Connection is closed.

**Unknown:** Generic SQLException HY000 stops under default STOP; do not retry merely because an error message sounds temporary.

**Retry exhaustion:** Three consecutive transient errors cause retries after attempts 1 and 2; attempt 3 terminates with failure, with no fourth attempt.

**Same SQLState, different class:** With the same 08001, transient connection returns RETRY while nontransient connection returns STOP.

**Unsafe operation:** If the flag repeatIsSafe=false, the policy returns STOP even for SQLRecoverableException.

**Next-exception:** The second SQLException in the chain has SQLState 01000, accessed via getNextException.

## 9. Integrating with a Real DataSource

With a real DataSource and widgets(id,label) table:

~~~java
// Illustrative snippet in the same package; DataSource dataSource is already configured.
String result = JdbcExceptionPolicyDemo.readWithRetries(
        dataSource::getConnection, 42L, 3);
~~~

**Use only for genuinely side-effect-free SELECTs.** The sample helper opens/closes a Connection on each attempt and does not handle write transactions, COMMIT, outbox, or distributed transactions; it also does not implement backoff/deadlines in the main runnable code.

For multi-statement transactions, retry must live at the **service/transaction coordinator**:

1. Start a new transaction under the owner.
2. Re-run the **entire workflow**, not only the last statement.
3. If rollback is confirmed, replay is possible when the business operation is repeatable.
4. If the connection is recoverable, close the broken session and acquire a new connection.
5. If the COMMIT outcome is unclear, reconcile/check idempotency first.
6. With JTA/XA, let the transaction manager handle branch recovery.
7. Do not copy a failed Connection/ResultSet/PreparedStatement/LOB locator.
8. When rollback/close also throws an error, preserve the original exception, attach suppressed, or record cleanup errors per policy.

## 10. BatchUpdateException and Partial Results

**BatchUpdateException extends SQLException directly** and is not automatically one of the three groups. It provides **getUpdateCounts()** describing the results of commands in the batch.

~~~java
// Illustrative snippet inside catch (BatchUpdateException e).
int[] counts = e.getUpdateCounts();
// Interpret per JDBC/vendor contract; do not assume the whole batch is atomic.
~~~

The driver may continue or stop at the failing element depending on its implementation; auto-commit, transaction mode, savepoints, and side effects also affect the final state. Do not retry the entire batch if some statements succeeded before the error occurred, unless idempotency/transaction design proves it safe.

With **SQLRecoverableException from COMMIT**, you may not even know the state of the entire batch; you must query/reconcile by business key.

## 11. Connection Pooling and Errors During Cleanup

Connection.close() on a pooled logical connection usually only **returns the handle**, without guaranteeing the physical socket is closed. When receiving SQLRecoverableException, verify that the pool detects the broken connection and **evicts/invalidates the physical session** via supported APIs.

To implement reliably:

- Do not reuse the old connection once it is recoverable.
- Let the DataSource/pool manage acquisition, monitoring, and eviction.
- Do not arbitrarily call abort/close on the physical session outside the pool contract.
- Bound retries and concurrency to avoid exhausting the pool.
- When Statement.close/Connection.close throws SQLException, preserve primary + suppressed information.
- If clean session state cannot be guaranteed, do not re-issue the suspect session to the next request.
- Verify pool/version-specific SQLState mapping with integration tests.

## 12. Common Mistakes and How to Fix Them

| Problem | Consequence | Fix |
| --- | --- | --- |
| Catching SQLException and retrying every error | Duplicate data and DB overload | Classify + business safety |
| Catching only SQLTransientException | Missing recoverable errors | Remember the 3 sibling branches |
| Recoverable but reusing old Connection | Session may still be broken | Close/acquire a new connection |
| Recoverable but re-running only the last statement | Missing transaction state | Replay entire transaction if safe |
| Transaction rollback but reusing old transaction | Broken workflow | Create a new transaction |
| Retrying SQL syntax error | Repeated bug and extra load | Fix query/schema |
| Retrying update when COMMIT ACK is lost | May write twice | Idempotency/reconciliation |
| Treating all SQLState 08 as transient | Pointless retries on config errors | Java subtype + vendor mapping |
| Parsing only the “timeout” message | Wrong decision | SQLState/type, safety policy |
| Retrying generic SQLException | Hides unknown root cause | Default STOP |
| Missing maxAttempts/deadline | Hung requests, retry storm | Budget/deadline/backoff |
| Missing jitter | Simultaneous load spike | Jitter/circuit breaker |
| Swallowing InterruptedException | Cancelled request keeps running | Propagate/re-interrupt |
| Not closing resources before new attempt | Connection leak | try-with-resources |
| Mistaking pool close for physical eviction | Reusing broken session | Test pool invalidation |
| Batch retry ignoring updateCounts | Duplicate partial work | Analyze batch outcome |
| Logging raw SQLException message and SQL parameters | Data/PII leak | Redaction/sanitized codes |
| Fake unit tests pass while real driver differs | Production bug | Integration tests with real driver |

## 13. Integration Testing with Real DBMS/Driver

| Test | Result to Verify |
| --- | --- |
| Syntax error | Subclass, SQLState/vendor code, and fail fast |
| Unique constraint | Correct mapping, idempotency policy |
| Serialization conflict/deadlock | Transaction rollback and whole-transaction replay |
| Query timeout | Connection validity/cancellation/side effects |
| Connection outage | Driver's recoverable vs transient/nontransient mapping |
| Pool eviction | Broken physical session is not reused |
| SQLState class 08 | Do not default all state 08 to transient |
| Connection acquisition failure | Budget/deadline and pool saturation |
| COMMIT response lost | Business reconciliation/idempotency |
| Batch partial failure | Update counts and transaction boundaries |
| XA recovery | Coordinator/branch semantics |
| Suppressed exceptions | Root cause preserved when cleanup fails |
| Concurrent clients retry | Jitter, throttling, circuit breaker |
| Vendor upgrade | Mapping changes when driver/DBMS version changes |

**Do not intentionally trigger network failovers, database outages, or commit ambiguity in production to learn.** Use a test database and controlled fault injection.

### 13.1. Testing Ambiguous Commit Outcomes

1. Create a unique operation key.
2. Send a write transaction, simulating response loss right after the point where COMMIT could succeed.
3. Open a new connection via recovery.
4. Query by the operation key to determine state.
5. If the result already exists, return the previous result; if not, use retry with deduplication.
6. Verify there are not two payments, two orders, or two outbox events for the same logical operation.
7. Record outcome metrics without logging secrets.

## 14. Practice Exercises

1. Compile/run the example and explain recoverableConnections=2/2.
2. Change SQLRecoverableException to SQLTransientConnectionException with SQLState 08006; check Decision.
3. Change SQLSyntaxErrorException to SQLIntegrityConstraintViolationException and explain STOP.
4. Change maxAttempts=3 to 2 in the exhausted scenario; predict opened/closed.
5. Add SQLTimeoutException for a safe SELECT, then test an operation with side effects to explain the different policy.
6. Test two different subclasses with the same SQLState 08001.
7. Add an SQLException cause and nextException, and write a diagnostic helper with a loop limit.
8. Implement an end-to-end deadline + exponential backoff + jitter.
9. Add cancellation/interruption propagation.
10. Design a transaction runner that replays the entire workflow after a serialization rollback.
11. Design an idempotency table for lost COMMIT responses.
12. Create a pool connection invalidation test on SQLRecoverableException.
13. Simulate BatchUpdateException with various update counts.
14. Write a vendor-specific mapping with default STOP and test across driver versions.
15. Add retry metrics/tracing without recording sensitive SQL parameters.

## 15. Production Checklist

- [ ] Distinguish SQLTransientException, SQLNonTransientException, SQLRecoverableException, and unknown.
- [ ] Do not mistake SQLRecoverableException for a subclass of SQLTransientException.
- [ ] Safe-to-repeat is confirmed by the business operation, not by class/SQL name.
- [ ] For mutations/unknown COMMIT outcomes, have idempotency and reconciliation.
- [ ] SQLTransactionRollbackException is handled at the **transaction boundary**.
- [ ] SQLRecoverableException leads to **closing the old connection and acquiring a new one**.
- [ ] New session/transaction state is established intentionally.
- [ ] Non-transient and unclassified SQLExceptions do not blind-retry by default.
- [ ] SQLState/vendor mapping is verified against the real driver/version.
- [ ] Bounded maxAttempts, overall deadline, backoff, and jitter are in place.
- [ ] Cancellation/interrupts are respected.
- [ ] try-with-resources guarantees ResultSet/Statement/Connection cleanup.
- [ ] Connection pool has a mechanism to invalidate broken connections.
- [ ] BatchUpdateException is handled according to updateCounts/partial results.
- [ ] Tests exist for deadlock, timeout, failover, commit ambiguity, and XA if used.
- [ ] Secrets/PII/sensitive SQL parameters are not logged.
- [ ] Do not use fake demos in place of integration tests with a real database.
- [ ] Do not use retries to mask syntax, integrity, authorization, or schema bugs.

## Conclusion

**SQLTransientException** expresses an error that may temporarily clear on retry, yet retrying must still remain **business-safe**, with a budget and deadline. **SQLNonTransientException** requires fixing the root cause before trying the same operation. **SQLRecoverableException** requires **application-level recovery**: at a minimum closing the old Connection, acquiring a new Connection, and replaying the entire transaction/branch only after verifying the prior outcome and repeatability.

**Exception type, SQLState, and vendor code are diagnostic information, not a license to replay write transactions.** For read-only SELECTs without side effects, short retries can be useful. For payments/orders/COMMITs with unknown outcomes, prioritize idempotency, reconciliation, and transaction ownership.

**Current Official Documentation:**

- [SQLException — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLException.html)
- [SQLTransientException — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLTransientException.html)
- [SQLNonTransientException — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLNonTransientException.html)
- [SQLRecoverableException — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLRecoverableException.html)
- [SQLTransactionRollbackException — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLTransactionRollbackException.html)
- [SQLTimeoutException — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLTimeoutException.html)
- [SQLTransientConnectionException — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLTransientConnectionException.html)
- [SQLNonTransientConnectionException — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLNonTransientConnectionException.html)
- [BatchUpdateException — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/BatchUpdateException.html)
- [Connection — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/Connection.html)
