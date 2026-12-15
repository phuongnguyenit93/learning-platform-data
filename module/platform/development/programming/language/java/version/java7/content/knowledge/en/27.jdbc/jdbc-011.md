# JDBC: Testing Query Failures, Transaction Failures, and Close Failures in Java

## 1. Why Testing Only the Happy Path Is Not Enough

A Java repository may run fine when the database is healthy, queries return expected data, and every `close()` call succeeds. Real systems, however, fail at **many different points**:

- The pool fails to supply a `Connection`.
- The driver cannot prepare the statement via `prepareStatement()`.
- Calling `executeQuery()` or `executeUpdate()` throws `SQLException`.
- A result is created, yet `ResultSet.next()` or `getString()` fails mid-read.
- One update operation partially succeeds and the subsequent statement fails.
- `commit()` fails, leaving the transaction outcome **unknown** to the application.
- The application tries `rollback()`, and rollback itself fails too.
- `ResultSet.close()`, `PreparedStatement.close()`, or `Connection.close()` throws right after primary processing succeeded or failed.

If you only write tests like "mock `executeQuery()` returning a `ResultSet` and assert data is correct", you have not verified resource cleanup paths, transaction operation ordering, root-exception preservation, or what happens if a failure occurs after the database already received a command.

This article focuses on **"Testing Query Failures, Transaction Failures, and Close Failures"** under **JDBC**. The emphasis is on **fault-injection design, per-branch assertions, and distinguishing unit tests from integration tests**. The APIs used remain current in modern Java: JDBC `Connection`, `PreparedStatement`, `ResultSet`, `SQLException`, `DataSource`, `try-with-resources` (Java 7+), and `Throwable.getSuppressed()`. The demonstration program **compiles and runs on Java 17**.

### Learning Objectives

After this lesson, you can:

1. Map out all **failure points** across a JDBC call.
2. Build a **fault-injection matrix** instead of a single generic test throwing `SQLException`.
3. Verify the **primary** exception alongside secondary exceptions from `close` or `rollback` (**suppressed**).
4. Distinguish query read errors from transaction errors and cleanup errors.
5. Verify `commit` is called only when preceding steps finish; `rollback` is attempted on transaction failure per policy.
6. Understand why **a commit exception does not prove uncommitted**, so arbitrary transactions must not be retried automatically.
7. Maintain proper ownership/lifetimes of `Connection`, `Statement`, and `ResultSet` when both initialization and closing can fail.
8. Write pure-Java JDBC test doubles to test control flow, complemented by **real database/driver** tests.
9. Write durable assertions: close order, primary error, suppressed errors, DB state, idempotency, and pool health.
10. Avoid relying on unguaranteed driver internals or obsolete APIs.

## 2. Failure Model and Responsibility Boundaries

Consider a read query:

```text
DataSource / pool
      |
      | getConnection()              <-- can fail
      v
Connection
      |
      | prepareStatement(sql)        <-- can fail
      v
PreparedStatement
      |
      | setParameter(...)            <-- can fail
      | executeQuery()               <-- can fail
      v
ResultSet
      |
      | next(), getXXX(...)          <-- can fail mid-way
      v
DTO / application data

Cleanup (reverse order):
ResultSet.close() --> PreparedStatement.close() --> Connection.close()
       ^                      ^                       ^
       |                      |                       |
       close errors can occur at any step
```

For a write transaction, add:

```text
Connection.setAutoCommit(false)
       |
       v
executeUpdate()/executeBatch()/SQL statements
       |
       +--> success --> commit()
       |
       +--> error ----> best-effort rollback()
       |
       v
Close statements and logical connection
```

**Three layers requiring separate verification:**

- **Java language contract:** try-with-resources closes resources in reverse order, keeps the primary exception, and attaches close failures to `getSuppressed()`.
- **JDBC contract:** methods can throw `SQLException`; connections have transaction state, commit/rollback, close, and SQLState/vendor error codes.
- **Business contract:** when to retry, when to abort, whether idempotency is needed, how to handle ambiguous commit outcomes, and who owns resource cleanup.

Test doubles can prove the first layer and part of how code calls the second. **Only a real database/driver can verify real SQL/transaction effects**.

## 3. Failure Matrix to Cover

An effective test matrix names each failure point and expected outcome upfront:

| Injection Point | Direct Effect | What to Assert | What Not to Infer |
| --- | --- | --- | --- |
| `getConnection` | No Connection obtained | Error propagates; do not try to close an unacquired object | "Pool leaked" if connection was never obtained |
| `prepareStatement` | Connection exists, no valid statement yet | Connection is closed; prepare error is primary | Uncreated statement still gets `close` |
| `setXxx` | Parameter binding fails | Statement/connection close; query not executed | SQL already ran |
| `executeQuery` | No result set obtained | Statement/connection close; query error is primary | ResultSet exists to close |
| `ResultSet.next/getXxx` | Failure while iterating/mapping results | Close RS → Statement → Connection; read error is primary | Reading some rows means full query success |
| `executeUpdate` | Failure inside transaction | Attempt rollback; never commit on failure branch | Statement failure means DB definitely unchanged |
| `commit` | Transaction confirmation fails | Record unknown outcome, cautious retry policy; attempt rollback if valid | DB definitely rolled back/did not commit |
| `rollback` | Could not undo as hoped | Preserve original error, append rollback failure | Transaction definitely recovered |
| `ResultSet.close` | Cleanup error after or alongside body | Primary if no prior error; suppressed if body failed | Query must be rerun |
| `Statement.close` | Cleanup error | Remaining resources are still attempted to close | Statement close always means Connection close |
| `Connection.close` | Resource release/return error | Exception observed; report telemetry/check pool | Physical connection definitely closed or returned cleanly |

**One failure can trigger others.** For instance, `executeQuery` throws `SQLException`, and then both `PreparedStatement.close` and `Connection.close` throw too. Tests must verify what is **primary** and what is preserved as **suppressed**.

### 3.1. Do Not Lump All Cases into `assertThrows(SQLException.class, ...)`

A test like this is insufficient:

```java
assertThrows(SQLException.class, repository::load);
```

This is illustrative syntax of a unit testing framework providing `assertThrows`, not part of the standard JDK. Without checking message/type/phase/event sequence, the test can PASS due to a **completely different error** (such as a connection close failure) and hide the executeQuery error you meant to test.

Better assertions check:

- Was the error injected at **executeQuery** or **ResultSet.next**?
- Is the **primary exception** the expected object/message/SQLState?
- Was `ResultSet` created or not?
- Were all successfully created resources closed or **attempted to close**?
- Does `getSuppressed()` contain cleanup errors in the expected **order**?
- For transactions, were `commit/rollback` invoked properly?
- Where was the final business/DB state verified?

## 4. SQLException and Error Structure

`SQLException` carries important diagnostic fields:

- `getMessage()`: error description, potentially driver-dependent.
- `getSQLState()`: SQLState code if provided by the driver.
- `getErrorCode()`: vendor error code if present.
- `getCause()`: standard Java cause.
- `getNextException()`: additional JDBC chained exceptions.
- `getSuppressed()`: secondary errors added by try-with-resources or application code.

**`getNextException()` and `getSuppressed()` are two distinct mechanisms.**

### 4.1. Primary and Suppressed in try-with-resources

Example:

```java
try (Connection c = dataSource.getConnection();
     PreparedStatement ps = c.prepareStatement(sql);
     ResultSet rs = ps.executeQuery()) {
    throw new SQLException("read failure");
}
```

This is illustrative code inside a method with `throws SQLException` and variables already declared; the body intentionally throws. If all three `close` calls also throw, the hierarchy resembles:

```text
Primary: SQLException("read failure")
Suppressed:
  SQLException("close ResultSet")
  SQLException("close PreparedStatement")
  SQLException("close Connection")
```

This **illustrates simulated errors thrown by each close**, not messages produced by every JDBC driver. Java initializes resources **left to right**, closes **right to left**, and **keeps attempting to close** remaining resources even if one close step throws.

### 4.2. If the Body Succeeds Yet Closing Fails

If SQL and mapping succeed but `ResultSet.close()` throws, **the close exception becomes primary**. If closing the statement and connection also fail, they become suppressed exceptions on that first close error.

Thus, proper tests separate:

1. **Body failure**: primary comes from SQL/mapping; close failures are suppressed.
2. **Close-only failure**: primary comes from the first failing resource close; later close failures are suppressed.
3. **No error**: no exception; all resources close cleanly.
4. **Resource initializer failure**: primary comes from resource acquisition/creation; resources **already successfully initialized earlier** still close.

### 4.3. Rollback Errors Attached by Application Code

Try-with-resources attaches `close` errors automatically, yet **does not attach `rollback` errors to the active SQL exception**, because rollback is an application-invoked method rather than automatic resource closing.

Common pattern:

```java
catch (SQLException | RuntimeException original) {
    try {
        connection.rollback();
    } catch (SQLException rollbackFailure) {
        original.addSuppressed(rollbackFailure);
    }
    throw original;
}
```

This is an illustrative snippet in a scope with an active `connection` and transaction, placed where the caller genuinely owns the transaction. It preserves the original exception to diagnose the initial failure while keeping rollback failure details.

**Never attach a Throwable as suppressed on itself**, as Java rejects self-suppression; each distinct error needs its own instance and clear policy.

### 4.4. What Should Be Caught?

In typical repositories, `SQLException` is the focus. However, mapping logic may throw `RuntimeException`; if a transaction has started and the code owns it, runtime failures usually require rollback as well.

Do not swallow all `Throwable`s and proceed normally. `Error` usually indicates severe JVM failures; handling policy belongs at the application layer. Try-with-resources still attempts resource cleanup during stack unwinding, yet **does not automatically invoke rollback** merely because an `Error` occurred.

## 5. Designing Testable Code: Decoupling the Connection Source

Instead of opening connections deep inside methods using hardcoded URLs, inject a `DataSource` or a lightweight abstraction.

Example:

```java
@FunctionalInterface
interface ConnectionSource {
    Connection open() throws SQLException;
}
```

This is an illustrative interface requiring imports `java.sql.Connection` and `java.sql.SQLException`.

In an application with a real database:

```java
ConnectionSource source = dataSource::getConnection;
```

In unit tests:

```java
ConnectionSource source = fakeSession::open;
```

Both snippets assume `dataSource` and `fakeSession` are defined. The key point is that repository code **does not need to know** whether the connection is real or a test double: it calls the exact same API, while the test double can **inject errors at exact points** the test wants to verify.

### 5.1. Prefer Real DataSource in Production

`javax.sql.DataSource` remains the current JDBC abstraction and normally integrates with connection pools. The `ConnectionSource` interface is only a thin wrapper for demos/tests. In real projects, having repository constructors accept `DataSource` is very common.

No complex hierarchy is needed just to mock `getConnection`; the goal is **creating a replaceable boundary** free of credentials or network in unit tests.

### 5.2. Ownership Must Be Explicitly Documented

If a repository calls `dataSource.getConnection()` itself, the repository typically **owns** the logical connection and must close it via try-with-resources. If a framework/transaction manager passes in a connection **already participating in a caller-owned transaction**, the repository **must not close** that connection unless the contract grants ownership.

Tests must reflect actual ownership. An assertion "Connection closed once" would be **wrong** for code running inside a framework-managed transaction scope, even though it is right for a repository borrowing its own connection.

## 6. Testing Read Query Failures

A properly scoped query method:

```java
static String findName(ConnectionSource source) throws SQLException {
    try (Connection c = source.open();
         PreparedStatement ps =
                 c.prepareStatement("SELECT name FROM users WHERE id = ?")) {
        ps.setLong(1, 7L);
        try (ResultSet rs = ps.executeQuery()) {
            return rs.next() ? rs.getString("name") : "NONE";
        }
    }
}
```

This is a complete Java method needing `ConnectionSource`/imports in the same file. This exact code is used in the test program at the end of the lesson.

### 6.1. Happy Path

Test double returns:

- `prepareStatement(...)` → PreparedStatement.
- `setLong(1, 7)` → no error.
- `executeQuery()` → ResultSet.
- `next()` → true on first row.
- `getString("name")` → "Ada".

Expected result `"Ada"` and closing order:

```text
close:ResultSet
close:PreparedStatement
close:Connection
```

**No real database is needed** just to verify the order Java calls `close`. However, the test double does not prove real DB SQL returns "Ada" — that is the purpose of integration tests.

### 6.2. Failure Right at executeQuery

If `ps.executeQuery()` throws `SQLException("query failure")`:

- **No ResultSet was successfully created**, so do not expect `ResultSet.close()`.
- `PreparedStatement` was created, so closing it is attempted.
- `Connection` was created, so closing it is attempted.
- `query failure` is primary.
- If closing statement/connection also throws, they become suppressed.

**Proper tests verify that ResultSet close is never called if ResultSet was never initialized.**

### 6.3. Failure While Reading ResultSet

`executeQuery()` returned `ResultSet`, then `rs.next()` throws `SQLException("read failure")`:

- `ResultSet` was successfully created, so closing it is attempted.
- Statement and Connection close must also be attempted.
- `read failure` is primary if close errors happen afterward.
- When some rows have been read before failing, **do not silently return a "partial success" business result** unless the contract allows it with explicit status signaling.

For reports/aggregations, publish results only after all needed data is read and processed; otherwise, a mid-stream failure could be mistaken for "no data".

### 6.4. Do Not Confuse "0 Rows" with Failure

`rs.next()==false` is **a valid outcome**, not an exception. Tests should include a dedicated case for empty result sets, especially for repositories returning `Optional.empty()` or empty lists.

Do not throw SQLException merely because a query returned no rows if the domain permits "not found"; business "not found" and database connection failure belong to two different layers.

### 6.5. Column Reading and Mapping Failures

`rs.getString`, `getLong`, and `getObject` can throw `SQLException` when data/columns/drivers have issues. Mapping can also throw runtime exceptions during type conversion.

Test at least:

- `next()` succeeds, `getXxx()` fails.
- SQL `NULL` columns handled per contract (primitive getters and `wasNull()` when needed).
- Mapping exceptions do not leak resources.
- If a repository maps ResultSet to DTOs, **never return a lazy stream** backed by a closed cursor.

## 7. Testing Transactions: Commit, Rollback, and Commit Failures

### 7.1. Transaction Boundaries Should Be Explicit

With `autoCommit=false`, the application must decide:

- When a transaction **starts**.
- Which statements belong to the transaction.
- Business conditions to **commit**.
- Which exceptions trigger **rollback**.
- How to preserve rollback failures without masking the original error.
- Who closes the Connection and when.
- If commit fails leaving DB outcome uncertain, how the system will **reconcile or handle idempotency**.

Pattern used in the demo:

```java
static void updateStatus(ConnectionSource source) throws SQLException {
    try (Connection c = source.open()) {
        c.setAutoCommit(false);
        try {
            try (PreparedStatement ps = c.prepareStatement(
                    "UPDATE users SET active = ? WHERE id = ?")) {
                ps.setBoolean(1, true);
                ps.setLong(2, 7L);
                if (ps.executeUpdate() != 1) {
                    throw new SQLException("unexpected row count");
                }
            }
            c.commit();
        } catch (SQLException | RuntimeException failure) {
            try {
                c.rollback();
            } catch (SQLException rollbackFailure) {
                failure.addSuppressed(rollbackFailure);
            }
            throw failure;
        }
    }
}
```

This is a complete Java method given `ConnectionSource` and imports. It uses a method-owned connection; do not apply it verbatim when a framework manages transactions. The example is intentionally simple to test ordering, **not** production code handling every failure mode, retry, commit ambiguity, or distributed transaction.

### 7.2. Success: Update, Commit, Then Close

If `executeUpdate()==1` and statement close succeeds:

```text
open
autoCommit=false
prepare
update
close:PreparedStatement
commit
close:Connection
```

Order matters: the statement closes after execution, then the method calls `commit`, and finally the connection closes.

Test assertions:

- `setAutoCommit(false)` occurred.
- `executeUpdate` occurred.
- `commit` occurred.
- **No rollback call** on the success branch.
- Connection closes exactly once per method ownership.
- Do not treat "query returned 1" as proof the real database committed: unit tests only verify **calls**.

### 7.3. executeUpdate Failure: Rollback Is Attempted

If `executeUpdate()` throws `SQLException("update failure")`, the code:

1. Exits PreparedStatement's try-with-resources, attempting to close the statement.
2. Enters the transaction catch block.
3. Attempts `rollback()`.
4. Rethrows **the update error itself**.
5. Exits outer try-with-resources, attempting to close the connection.

Tests must verify **no commit** on update failure. Even if rollback succeeds, that only tells you the test double's rollback call finished, not what changes a real database rolled back; integration tests must inspect persisted state.

### 7.4. If Statement.close Fails Before Commit

An easily overlooked detail: statement close occurs at the end of `try (PreparedStatement ps...)`, **before `c.commit()`**. If statement close throws `SQLException`, execution exits the block via the exception and enters the transaction catch block: **commit is never called**, and rollback is attempted.

This reflects **code structure**: if an application wants to decouple "SQL executed successfully" from "statement cleanup succeeded", it needs an explicit policy and tests for each case. Never assume statement close failures should always be ignored so commit proceeds; nor assume they mean the SQL failed.

### 7.5. Commit Throwing an Exception Does Not Prove Rollback Actually Occurred

This is the single most critical issue when testing transactions on a real database.

If `c.commit()` throws `SQLException` due to lost connection/timeout:

- **The application may not know** whether the database received/committed the command before the link dropped.
- Attempting `rollback()` after a commit failure is best-effort recovery, **not proof that rollback took effect** if the transaction already committed or the connection is dead.
- Never automatically retry a **non-idempotent** write, as that can apply side effects twice.
- Use transaction IDs/business request IDs, idempotency keys, unique constraints, operation status lookups, or reconciliation depending on the system.

A unit test with a mock that always throws `SQLException("commit failure")` only proves the code handles the exception, **not the commit outcome on the server**.

### 7.6. If Rollback Also Throws

Suppose primary is `commit failure`, rollback throws `rollback failure`, and `Connection.close` throws `close Connection`:

```text
Primary: commit failure
Suppressed #1: rollback failure   (attached via code calling addSuppressed)
Suppressed #2: close Connection   (attached by try-with-resources)
```

In the tested example, this exact order is asserted. It reflects control flow and error timing; never interpret `rollback failure` as a cause replacing the commit error.

### 7.7. If Update, statement.close, Rollback, and connection.close All Fail

Compound scenario:

```text
executeUpdate() -> "update failure"      PRIMARY
PreparedStatement.close() -> "close PreparedStatement"
rollback() -> "rollback failure"
Connection.close() -> "close Connection"
```

Result with **the example's try/catch structure**:

```text
Primary: update failure
Suppressed (in exact order):
  close PreparedStatement
  rollback failure
  close Connection
```

This happens because statement close is attached as suppressed by Java upon exiting the inner try-with-resources; rollback failure is attached via `addSuppressed` in catch; finally connection close is attached by the outer TWR as the exception continues unwinding.

**Not every repository must have this exact order if nested try/catch blocks are arranged differently**. What should be asserted is the expected control flow of the **code under test**, not one rigid formula for all JDBC programs.

### 7.8. setAutoCommit(false) Failure Needs Its Own Case

In the example method, `c.setAutoCommit(false)` sits **before** the transaction-managing try/catch block. If it throws `SQLException`, the connection is already managed by the outer TWR so **closing is still attempted**, yet the code **does not call rollback** in the catch block below because execution never entered it.

Do not say "every JDBC error definitely calls rollback"; only errors inside the **designed catch scope** do so. Production may need to determine transaction state if changing auto-commit fails and handle per driver/provider.

### 7.9. If Rollback Fails, Should Commit Be Tried?

**No.** Rollback failure is not a signal to "try commit to finish the transaction". When transaction state is uncertain, the application must report/handle failure rather than committing an incomplete set of changes. Exact handling depends on DB type, connection health, and transaction manager.

## 8. When Connection.close Fails: What Behavior Should Be Tested?

`Connection.close()` is called by TWR when the connection scope ends. Per JDBC, if a transaction is still active when `close()` is called, the outcome is **implementation-defined**: applications should **explicitly commit or roll back before closing**.

Hence there are two test groups:

**Unit tests** — verify code attempts to close the connection per ownership, close errors do not mask primary errors, and pool-return behavior is invoked properly through abstractions.

**Integration tests** — verify database and pool state when a connection closes mid-transaction; specific driver behavior must never be inferred from a dynamic proxy.

### 8.1. Pooled Connections Are Logical Wrappers

In services with a connection pool, `close()` normally **returns the logical connection to the pool** rather than immediately closing the physical socket. Tests should watch:

- Slots are returned after success/exception.
- No borrowed connections retained after method return.
- Transaction state is reset/rolled back per configured provider policy.
- Pool does not exhaust after repeated failures.
- Close errors are reported so the pool evicts broken connections if supported.

**Do not assert that every close produces a TCP disconnect event**, unless intentionally testing a specific provider and mode.

### 8.2. Do Not Double-Close Just to Fix Errors

With try-with-resources, Java has already attempted close. If `close` throws an exception, **do not blindly call close a second time**: you may break pooled wrapper semantics or mask errors. Let the owner/provider handle the broken resource, emit telemetry, and test per contract.

### 8.3. Close Does Not Equal Commit

If an SQL update succeeded yet the application has not committed, TWR does not decide the business transaction. Relying on close to roll back/commit is non-portable. Tests must observe explicit `commit`/`rollback` and inspect real DB state when needed.

## 9. Combining Testing Layers Effectively

### 9.1. Unit Tests: Fault Injection with Test Doubles

Focus is control flow:

- Mock `ConnectionSource.open` can throw on demand.
- `prepareStatement` can throw.
- `executeQuery` can throw before ResultSet exists.
- `ResultSet.next` or `getXxx` can throw after ResultSet exists.
- `executeUpdate` can throw or return unexpected row counts.
- `commit` and `rollback` can throw individually or together.
- Each resource's `close` can throw and record call order.

**Strengths:** fast, deterministic, no network needed, reproduces rare failure timings hard to force deterministically on a real DB.

**Limitations:** proves nothing about SQL syntax, isolation, locks, triggers, network failures, durability, or real DB rollback/commit policies.

### 9.2. Integration Tests: Real Database and Rollback State

A solid integration test can:

1. Open a transaction in an **isolated test database**.
2. Insert or update test data with a unique ID.
3. Deliberately cause an SQL error in a subsequent statement after an earlier one succeeded.
4. Have the repository roll back.
5. Open a **separate connection** and assert the data **was not committed**.
6. Measure pool checkout/checkin counts before and after the test.
7. Clean up test data and avoid shared state between test cases.

Never use a production DB for tests. Use a dedicated test schema or containerized DB. If testing on H2/SQLite while production uses PostgreSQL/MySQL/Oracle, understand that isolation, types, DDL auto-commit, SQL dialects, and network errors can differ; run supplementary tests against the real DB/driver for critical requirements.

### 9.3. Testing Transaction Commit Failures with Controlled Fault Injection

This is a hard integration test: it requires a network proxy/fault injector or appropriate server-side fault to simulate dropping connectivity right at commit.

It may be impossible to tell from the client whether the server committed. What must be verified is that the application **does not falsely report "definitely not written"**, does not blindly retry, and has **reconciliation/idempotency**.

Never drop production networks to test this.

### 9.4. Contract Tests Across Driver, DataSource, and Pool

When using a connection pool or transaction manager:

- Verify Connection wrappers return to the pool after exceptions.
- Verify stale connections are evicted from the pool per config on fatal errors.
- Verify auto-commit, read-only, isolation, and schema reset per provider contract on return.
- If code owns transactions, verify commit/rollback.
- If a **framework owns transactions**, use the framework's transaction testing facilities rather than manually closing framework-provided connections.

The goal is not asserting every driver shares identical internals, but that **the application maintains all product invariants**.

### 9.5. Load Testing and Comparing Metrics

A system can PASS unit tests yet leak connections on callbacks/lazy streams or rare branches. Measure:

- Active/idle/pending pool connections.
- Checkout duration, connect timeouts, and connection acquisition errors.
- SQL errors by operation, SQLState, and vendor code.
- Commit success/failure, rollback attempts/failures.
- Resource close exceptions.
- Request success/error/timeout/retry rates.
- Difference between acquired and released connections after a test run becomes quiescent.

Do not treat a single fluctuating active pool count as proof of a leak, as other workers may be using connections. Use a controlled test environment and stable measurement boundaries.

## 10. Compiled and Passing Java 17+ Program

File **`JdbcFailureTestingDemo.java`** below is a **standalone program**, needing no database, external JDBC driver, or third-party test library.

It uses `java.lang.reflect.Proxy` to implement **only the JDBC methods the program invokes**. A `Session` holds a set of `Fault`s to intentionally throw `SQLException` at:

`OPEN`, `PREPARE`, `EXECUTE_QUERY`, `READ_ROW`, `EXECUTE_UPDATE`, `COMMIT`, `ROLLBACK`, `CLOSE_RESULT`, `CLOSE_STATEMENT`, `CLOSE_CONNECTION`.

The test suite verifies **ten scenarios**:

1. Successful query, proper close order.
2. `executeQuery` failure, followed by statement/connection close failures.
3. `ResultSet.next` failure, all three closes fail.
4. Body succeeds yet all three closes fail.
5. `prepareStatement` fails after connection creation.
6. Successful transaction update, commit occurs before connection close.
7. `executeUpdate` failure → rollback, no commit.
8. `commit` failure + `rollback` failure + `Connection.close` failure.
9. `executeUpdate` failure + statement close failure + rollback failure + connection close failure.
10. `ConnectionSource.open` failure → zero resources to close.

**We make no claim of connecting to a real database.** The test double solely checks Java-side logic, interface calls, and try-with-resources semantics. Anything requiring real SQL must use integration tests in an appropriate environment.

### 10.1. Complete JdbcFailureTestingDemo.java

```java
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.EnumSet;
import java.util.List;
import java.util.stream.Collectors;

public final class JdbcFailureTestingDemo {
    enum Fault {
        OPEN, PREPARE, EXECUTE_QUERY, READ_ROW, EXECUTE_UPDATE,
        COMMIT, ROLLBACK, CLOSE_RESULT, CLOSE_STATEMENT, CLOSE_CONNECTION
    }

    @FunctionalInterface
    interface ConnectionSource {
        Connection open() throws SQLException;
    }

    private static void check(boolean ok, String description) {
        if (!ok) throw new AssertionError(description);
    }

    static String findName(ConnectionSource source) throws SQLException {
        try (Connection c = source.open();
             PreparedStatement ps =
                     c.prepareStatement("SELECT name FROM users WHERE id = ?")) {
            ps.setLong(1, 7L);
            try (ResultSet rs = ps.executeQuery()) {
                return rs.next() ? rs.getString("name") : "NONE";
            }
        }
    }

    static void updateStatus(ConnectionSource source) throws SQLException {
        try (Connection c = source.open()) {
            c.setAutoCommit(false);
            try {
                try (PreparedStatement ps = c.prepareStatement(
                        "UPDATE users SET active = ? WHERE id = ?")) {
                    ps.setBoolean(1, true);
                    ps.setLong(2, 7L);
                    if (ps.executeUpdate() != 1) {
                        throw new SQLException("unexpected row count");
                    }
                }
                c.commit();
            } catch (SQLException | RuntimeException failure) {
                try {
                    c.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }

    static final class Session implements InvocationHandler {
        final EnumSet<Fault> faults;
        final List<String> events = new ArrayList<>();
        final Connection connection = proxy(Connection.class);
        final PreparedStatement statement = proxy(PreparedStatement.class);
        final ResultSet result = proxy(ResultSet.class);
        boolean first = true;

        Session(Fault... failures) {
            faults = failures.length == 0
                    ? EnumSet.noneOf(Fault.class)
                    : EnumSet.copyOf(Arrays.asList(failures));
        }

        private <T> T proxy(Class<T> api) {
            return api.cast(Proxy.newProxyInstance(
                    api.getClassLoader(), new Class<?>[] {api}, this));
        }

        Connection open() throws SQLException {
            events.add("open");
            fail(Fault.OPEN, "open failure");
            return connection;
        }

        private void fail(Fault point, String message) throws SQLException {
            if (faults.contains(point)) throw new SQLException(message);
        }

        @Override
        public Object invoke(Object receiver, Method method, Object[] args)
                throws SQLException {
            String name = method.getName();
            switch (name) {
                case "prepareStatement":
                    events.add("prepare");
                    fail(Fault.PREPARE, "prepare failure");
                    return statement;
                case "setLong":
                case "setBoolean":
                    return null;
                case "executeQuery":
                    events.add("query");
                    fail(Fault.EXECUTE_QUERY, "query failure");
                    return result;
                case "next":
                    events.add("next");
                    fail(Fault.READ_ROW, "read failure");
                    boolean available = first;
                    first = false;
                    return available;
                case "getString":
                    return "Ada";
                case "executeUpdate":
                    events.add("update");
                    fail(Fault.EXECUTE_UPDATE, "update failure");
                    return 1;
                case "setAutoCommit":
                    events.add("autoCommit=false");
                    return null;
                case "commit":
                    events.add("commit");
                    fail(Fault.COMMIT, "commit failure");
                    return null;
                case "rollback":
                    events.add("rollback");
                    fail(Fault.ROLLBACK, "rollback failure");
                    return null;
                case "close":
                    if (receiver == result) {
                        events.add("close:ResultSet");
                        fail(Fault.CLOSE_RESULT, "close ResultSet");
                    } else if (receiver == statement) {
                        events.add("close:PreparedStatement");
                        fail(Fault.CLOSE_STATEMENT, "close PreparedStatement");
                    } else {
                        events.add("close:Connection");
                        fail(Fault.CLOSE_CONNECTION, "close Connection");
                    }
                    return null;
                case "toString":
                    return "JDBC proxy test double";
                default:
                    throw new UnsupportedOperationException(
                            "Test double unsupported: " + name);
            }
        }

        List<String> closeEvents() {
            return events.stream().filter(s -> s.startsWith("close:"))
                    .collect(Collectors.toList());
        }

        boolean saw(String event) {
            return events.contains(event);
        }
    }

    static SQLException expectSql(String expectedMessage, SqlAction action)
            throws Exception {
        try {
            action.run();
            throw new AssertionError(
                    "Expected SQLException: " + expectedMessage);
        } catch (SQLException exception) {
            check(expectedMessage.equals(exception.getMessage()),
                    "Unexpected primary error: " + exception.getMessage());
            return exception;
        }
    }

    @FunctionalInterface
    interface SqlAction {
        void run() throws SQLException;
    }

    static void suppressed(SQLException primary, String... expected) {
        String[] actual = Arrays.stream(primary.getSuppressed())
                .map(Throwable::getMessage).toArray(String[]::new);
        check(Arrays.equals(actual, expected),
                "Suppressed mismatch: " + Arrays.toString(actual));
    }

    public static void main(String[] args) throws Exception {
        Session normal = new Session();
        check("Ada".equals(findName(normal::open)), "happy query");
        check(normal.closeEvents().equals(List.of(
                "close:ResultSet", "close:PreparedStatement",
                "close:Connection")), "reverse close order");
        System.out.println("query success and close order = PASS");

        Session queryFailure = new Session(
                Fault.EXECUTE_QUERY, Fault.CLOSE_STATEMENT,
                Fault.CLOSE_CONNECTION);
        SQLException queryError = expectSql("query failure",
                () -> findName(queryFailure::open));
        suppressed(queryError,
                "close PreparedStatement", "close Connection");
        check(queryFailure.closeEvents().equals(List.of(
                "close:PreparedStatement", "close:Connection")),
                "query failed before result opened");
        System.out.println(
                "query error primary; two close errors suppressed = PASS");

        Session readFailure = new Session(Fault.READ_ROW, Fault.CLOSE_RESULT,
                Fault.CLOSE_STATEMENT, Fault.CLOSE_CONNECTION);
        SQLException readError = expectSql("read failure",
                () -> findName(readFailure::open));
        suppressed(readError, "close ResultSet",
                "close PreparedStatement", "close Connection");
        System.out.println(
                "result read error; three closes attempted = PASS");

        Session closeOnly = new Session(Fault.CLOSE_RESULT,
                Fault.CLOSE_STATEMENT, Fault.CLOSE_CONNECTION);
        SQLException closeError = expectSql("close ResultSet",
                () -> findName(closeOnly::open));
        suppressed(closeError,
                "close PreparedStatement", "close Connection");
        System.out.println("close-only primary and suppressed = PASS");

        Session prepareFailure = new Session(
                Fault.PREPARE, Fault.CLOSE_CONNECTION);
        SQLException prepareError = expectSql("prepare failure",
                () -> findName(prepareFailure::open));
        suppressed(prepareError, "close Connection");
        check(prepareFailure.closeEvents().equals(
                List.of("close:Connection")),
                "partially initialized close");
        System.out.println(
                "partial initialization cleans connection = PASS");

        Session transactionSuccess = new Session();
        updateStatus(transactionSuccess::open);
        check(transactionSuccess.saw("autoCommit=false")
                && transactionSuccess.saw("update")
                && transactionSuccess.saw("commit")
                && !transactionSuccess.saw("rollback"),
                "successful transaction behavior");
        check(transactionSuccess.closeEvents().equals(List.of(
                "close:PreparedStatement", "close:Connection")),
                "transaction close order");
        System.out.println(
                "transaction success commits before close = PASS");

        Session updateFailure = new Session(Fault.EXECUTE_UPDATE);
        SQLException updateError = expectSql("update failure",
                () -> updateStatus(updateFailure::open));
        suppressed(updateError);
        check(updateFailure.saw("rollback")
                && !updateFailure.saw("commit"),
                "update failure rollback");
        System.out.println("update failure rolls back = PASS");

        Session commitFailure = new Session(Fault.COMMIT, Fault.ROLLBACK,
                Fault.CLOSE_CONNECTION);
        SQLException commitError = expectSql("commit failure",
                () -> updateStatus(commitFailure::open));
        suppressed(commitError, "rollback failure", "close Connection");
        check(commitFailure.saw("commit")
                && commitFailure.saw("rollback"),
                "commit failure rollback attempt");
        System.out.println(
                "commit/rollback/close failures preserved = PASS");

        Session combinedFailure = new Session(Fault.EXECUTE_UPDATE,
                Fault.CLOSE_STATEMENT, Fault.ROLLBACK,
                Fault.CLOSE_CONNECTION);
        SQLException combinedError = expectSql("update failure",
                () -> updateStatus(combinedFailure::open));
        suppressed(combinedError, "close PreparedStatement",
                "rollback failure", "close Connection");
        check(!combinedFailure.saw("commit")
                && combinedFailure.saw("rollback"),
                "combined failure transaction flow");
        System.out.println(
                "update/close/rollback failure ordering = PASS");

        Session openFailure = new Session(Fault.OPEN);
        SQLException opened = expectSql("open failure",
                () -> findName(openFailure::open));
        suppressed(opened);
        check(openFailure.closeEvents().isEmpty(),
                "failed resource acquisition cannot be closed");
        System.out.println(
                "open failure creates no close attempt = PASS");

        System.out.println("checks = PASS");
    }
}
```

### 10.2. Java 17 Commands and Exact Stdout

```bash
javac --release 17 -Xlint:all -Werror -encoding UTF-8 JdbcFailureTestingDemo.java
java JdbcFailureTestingDemo
```

Result **compiled and ran on JDK 17** with zero warnings; exact stdout:

```text
query success and close order = PASS
query error primary; two close errors suppressed = PASS
result read error; three closes attempted = PASS
close-only primary and suppressed = PASS
partial initialization cleans connection = PASS
transaction success commits before close = PASS
update failure rolls back = PASS
commit/rollback/close failures preserved = PASS
update/close/rollback failure ordering = PASS
open failure creates no close attempt = PASS
checks = PASS
```

The program prints no random strings, timestamps, or scheduler-dependent ordering; output can be matched deterministically.

### 10.3. Why Use a Proxy?

`Connection`, `PreparedStatement`, and `ResultSet` are large JDBC interfaces with many methods. A dynamic proxy can simulate **only the methods needed by the test**, record an event log, and throw `SQLException` at configured points.

Advantages:

- No external driver/database required to test control flow.
- Can trigger multiple close exceptions simultaneously.
- Records resource close order.
- Can verify which methods **were not called**, e.g., no commit after an update failure.
- No modification to Java/JDBC source code or server needed.

**Limitation:** a simple proxy is not a full JDBC driver. It knows nothing about real SQL, real connections, server transaction state, network timeouts, or pool implementations. It throws `UnsupportedOperationException` if code calls an unsimulated method; that helps flag an incomplete test double rather than silently returning fake values.

### 10.4. Why Should Test Cases Not Be Merged Together?

If the same Session simulates both an `executeQuery` failure and a `ResultSet` read failure, **the `executeQuery` failure triggers first**, no ResultSet ever exists, and you **never test the read failure**. Placing faults precisely per case provides meaningful coverage.

Similarly, if testing "close-only" while the body also throws, you cannot prove the first close error becomes primary; the body exception will be primary. That is why a **separate case** is required where the body succeeds and closes fail.

### 10.5. Why Assert Events That **Did Not** Happen?

A transaction test should assert both:

- On success: `commit` was called, `rollback` was not called.
- On update failure: `rollback` was called, **commit was not called**.
- On open failure: **no attempt to close an unacquired resource**.

Asserting only "rollback was called" fails to catch a buggy implementation that calls **commit first** and then rolls back. Negative assertions catch ordering/branching bugs.

### 10.6. Why Not Demand Mock Tests Prove Real DB Rollback?

Dynamic proxies merely emit a `"rollback"` event; they have no database state to undo. To verify durability, isolation, triggers, locks, and persisted rows, run integration tests against a real DB. Clearly distinguishing this in test reports is a quality requirement, not a minor caveat to ignore.

## 11. Reading and Reporting Exceptions Safely

A JDBC failure in production might look like:

```java
catch (SQLException error) {
    logSqlStateAndVendorCode(error);

    for (Throwable suppressed : error.getSuppressed()) {
        logCleanupFailure(suppressed);
    }
    throw error;
}
```

This is a **non-standalone illustrative snippet** using project-defined logging methods.

Record:

- Operation name or SQL fingerprint (do not log raw parameters containing sensitive data).
- Request/transaction correlation ID.
- SQLState, vendor error code, and throwable class.
- Primary exception and suppressed exceptions.
- Failure phase: ACQUIRE, PREPARE, EXECUTE, READ, COMMIT, ROLLBACK, CLOSE.
- Pool metrics/connection lifecycle info as appropriate.

**Never log usernames/passwords, access tokens, or full query parameters containing PII** just to debug JDBC.

### 11.1. Do Not Retry Automatically on Every SQLException

`SQLException` is a broad family. Some errors reflect data validation/constraints, others contention/timeouts/connections; there is no rule "retry every SQLException three times".

Retry decisions require:

1. Error classification per SQLState/vendor contract and driver.
2. Knowing whether the operation is **read-only** or has side effects.
3. Determining transaction state and whether commit happened/is happening/is uncertain.
4. An idempotency key when retrying writes.
5. Overall deadlines, backoff, retry caps, and circuit-breaker safeguards if needed.
6. Ensuring no duplicate logical operations are created.

### 11.2. Commit Ambiguity Must Surface in Business APIs

A service must not return "definitely not written" merely because `commit` threw an exception. In distributed systems, a connection can drop **after the server committed yet before the client received the response**.

For critical business flows, record an operation ID within the transaction and provide a status-lookup mechanism by ID. When the outcome is unclear, report **UNKNOWN/REQUIRES_RECONCILIATION**, rather than pretending it failed cleanly and is safe to retry.

### 11.3. Rollback Failure Does Not Mean Auto-Commit

A rollback failure indicates **the rollback operation failed/could not be confirmed**, not proof the database committed or rolled back. Inspect actual server/transaction-manager state depending on error type and connectivity.

## 12. Testing with Connection Pools, Frameworks, and Async

### 12.1. Who Owns the Transaction?

If a repository calls `DataSource.getConnection()` and `setAutoCommit(false)` itself, it may own the transaction as in the example.

If a framework (Spring/Jakarta Transactions) supplies a connection already enlisted in a transaction:

- The framework controls commit/rollback and connection lifecycle.
- Tests should assert interactions with the **framework transaction boundary**, rather than forcing the repository to call `commit/close` itself.
- Do not wrap a framework-owned connection in TWR if the framework contract forbids it.

**No single rule "always call rollback in repository" fits every architecture.** The rule is that every transaction has **one clear owner**.

### 12.2. Pooled Connection Close Failures Need Dedicated Tests

With a pool, `Connection.close` errors can happen when the wrapper returns the connection or the pool detects a broken connection. Integration tests should measure pool health and request latency, rather than asserting the physical socket closed at the exact moment the wrapper closed.

### 12.3. Never Pass a Live ResultSet Arbitrarily Across Async Threads

A method returning `CompletableFuture` and closing `Connection/Statement/ResultSet` on the original thread can cause cursor read failures when the async task runs. If results need async processing, map to DTOs/immutable payloads **within the JDBC scope** or transfer resource ownership via an abstraction with explicit lifecycle, and test cancellation/closing.

### 12.4. Timeouts Do Not Always Stop Server-Side SQL

A request timeout or `Future.get(timeout)` expiration may only time out the waiting thread, **without proving the server canceled the statement**. If SQL timeouts are required, use driver-supported APIs like `Statement.setQueryTimeout()` or provider-supported cancellation, and verify with integration tests.

Do not treat an HTTP-layer "timeout" exception as proof the database applied no changes.

## 13. Anti-Patterns: Tests That Look Right Yet Miss Bugs

### 13.1. Asserting Only the Exception Type

```java
assertThrows(SQLException.class, () -> repo.findName());
```

Can PASS due to a close error instead of an executeQuery error. Verify the **exact fault point, primary message/state, and cleanup sequence**.

### 13.2. Mocking "Return Null" When executeQuery Fails

To test `SQLException`, **throw SQLException**. Returning `null` from a mock can trigger `NullPointerException` in ResultSet-consuming code, failing to exercise real JDBC error paths and giving false confidence.

### 13.3. Mocking a ResultSet Even When the Query Never Returned One

If `executeQuery` threw, no ResultSet was initialized. A test asserting `rs.close` in that case is wrong about resource lifecycles.

### 13.4. Letting Close Errors Mask Query Errors

A careless `finally { statement.close(); }` can replace the primary exception if `close()` throws. Try-with-resources preserves the body error and attaches close errors. If manual closing is unavoidable, implement explicit suppression handling.

### 13.5. Not Attempting Rollback When Update Fails

If the method owns the transaction, catching only to log and return without rollback leaves transaction state dangling until close; because `Connection.close` with an active transaction is implementation-defined, never rely on close as automatic rollback.

### 13.6. Putting Commit in finally

`finally { connection.commit(); }` can commit partial changes when an exception occurred. Commit belongs on the **success branch**, and rollback on the **failure branch** per transaction policy.

### 13.7. Retrying Immediately After a Commit Exception

If the DB committed yet the reply was lost, retrying a non-idempotent transaction can duplicate side effects. Use operation IDs, unique constraints, status reconciliation, and retry policies.

### 13.8. Counting Physical Socket Closes in Unit Tests

Mocked unit tests prove the code **calls close**. They do not prove the pool/provider closes physical sockets or releases server cursors properly. Those require integration tests/provider telemetry.

### 13.9. Forgetting to Test Partial Initialization

`getConnection` succeeds, `prepareStatement` fails: Connection must still close. Developers often miss this branch when testing body exceptions only after all resources succeeded initializing.

### 13.10. Forgetting Suppressed Errors on Rollback

If rollback also fails, overwriting the original exception with the rollback error drops the **initial business/SQL cause** from logs. Keep primary and call `addSuppressed` properly; in unit tests assert error order and types.

### 13.11. Asserting Method Calls Only, Ignoring DB State

A mocked `commit` call does not prove the DB committed. Integration tests must read persisted rows on another connection after commit/rollback to confirm real effects.

### 13.12. Failing to Test Exceptions Mid-Read in ResultSet

If ResultSet returns a few rows and then `next()` fails, code might accidentally return a partial list as success. Tests must define partial-result contracts and verify resource cleanup.

## 14. Practical Test Matrix with Descriptive Test Names

| Suggested Test Name | Fault Injection | Core Assertion |
| --- | --- | --- |
| `querySuccessClosesInReverseOrder` | None | Result and RS → PS → C |
| `connectionAcquireFailureDoesNotCloseUncreatedResource` | OPEN | Exception propagates, 0 closes |
| `prepareFailureClosesConnection` | PREPARE | Only C closed, primary prepare |
| `executeFailurePreservesCloseErrors` | EXECUTE_QUERY + PS/C close | Primary execute; 2 suppressed |
| `readFailureClosesAllResources` | READ_ROW + 3 closes | Primary read; 3 suppressed |
| `closeOnlyFailureBecomesPrimary` | 3 closes, body OK | RS close primary; PS/C suppressed |
| `successfulUpdateCommitsBeforeClose` | None | Commit 1, rollback 0, C close |
| `updateFailureRollsBack` | EXECUTE_UPDATE | Commit 0, rollback 1 |
| `statementCloseFailureTriggersRollback` | CLOSE_STATEMENT | Per method structure, no commit and rollback called |
| `commitFailureAttemptsRollback` | COMMIT | Rollback attempted per policy |
| `commitRollbackCloseFailuresAllVisible` | COMMIT + ROLLBACK + C close | Primary commit; 2 suppressed |
| `updateCloseRollbackFailuresKeepPrimary` | UPDATE + PS close + ROLLBACK + C close | Primary update; 3 suppressed |
| `emptyResultIsNotSqlFailure` | ResultSet.next false | Empty outcome, closes |
| `runtimeMappingFailureStillCloses` | Mapping RuntimeException | All RS/PS/C closed |
| `poolReturnsSlotAfterError` | Driver/pool integration | Active checkout returns to baseline |
| `dbRollbackActuallyUndoesWrites` | Real DB SQL fail | Persisted state contains no partial write |

The full demo executes **10 main tests**; the additional matrix tests are suggestions to expand coverage for your project, and **must never be reported as run before actually running them**.

## 15. Exercises with Answers

### Exercise 1 — No Connection Obtained

`DataSource.getConnection()` throws `SQLException`. Should a test assert `Connection.close()` was called?

**Answer:** No. If no valid Connection was obtained, no resource was created for the caller and there is no object to close. The test should assert the exception propagates properly.

### Exercise 2 — Partial Initialization

Connection succeeds, yet `prepareStatement()` fails. Which resource must still be closed?

**Answer:** Connection; PreparedStatement was never successfully initialized so there is no PS to close.

### Exercise 3 — Query Execute Failure

`executeQuery()` throws before returning a ResultSet. Should the test see `ResultSet.close()`?

**Answer:** No. Only resources successfully initialized are automatically closed by TWR.

### Exercise 4 — Row Read Failure

`ResultSet.next()` throws `SQLException` after ResultSet creation. What is the expected close order?

**Answer:** ResultSet → PreparedStatement/Statement → Connection.

### Exercise 5 — Close-Only Error

The query body succeeds, yet `ResultSet.close` throws, and PS/C closes throw too. What is the primary exception?

**Answer:** The first `ResultSet` close error in closing order; subsequent close errors are suppressed.

### Exercise 6 — Query + Close Errors

`executeQuery` throws primary, and `Statement.close` fails too. Should the close error replace primary?

**Answer:** No. TWR keeps the query error as primary and attaches the close error via `getSuppressed()`.

### Exercise 7 — Suppressed vs Cause

Is `getSuppressed` always identical to `SQLException.getNextException` or `getCause`?

**Answer:** No. They are separate exception structures serving different purposes.

### Exercise 8 — Update Failure

In a transaction with `autoCommit=false`, `executeUpdate` throws `SQLException`. What should the transaction branch attempt?

**Answer:** Rollback (if the method owns the transaction and Connection allows), never commit; preserve the original error.

### Exercise 9 — Rollback Also Fails

Rollback throws `SQLException` after an update failure. How do you avoid losing the update error?

**Answer:** `original.addSuppressed(rollbackFailure)` then rethrow original, while letting TWR handle closing.

### Exercise 10 — Commit Failure

`commit()` throws `SQLException` due to a lost socket. Is the database guaranteed not to have committed?

**Answer:** No. The outcome may be unknown; idempotency/reconciliation is required instead of blind retries of side effects.

### Exercise 11 — Closing Connection in an Active Transaction

Can you assume `Connection.close()` definitely rolls back when `autoCommit=false`?

**Answer:** No. JDBC specifies an implementation-defined outcome when closing with an active transaction; commit/roll back explicitly before closing.

### Exercise 12 — PreparedStatement.close Failure

In the transaction sample, statement close fails right before `c.commit()`. Why might commit never be called?

**Answer:** Close occurs at the end of try-with-resources inside the transaction block; the exception transfers control flow to catch to roll back.

### Exercise 13 — Exception Order

In the demo: update fails → statement close fails → rollback fails → connection close fails. What are the primary and three suppressed exceptions in order?

**Answer:** Primary `update failure`; suppressed `close PreparedStatement`, `rollback failure`, `close Connection`.

### Exercise 14 — Mock vs Database

A JDBC proxy records a `"commit"` event. Does that verify data was committed on the server?

**Answer:** No. It only verifies the call. You must use a real database and read persisted state to check.

### Exercise 15 — SQLState

Should tests assert that every driver's `SQLException` message is always `"syntax error near ..."`?

**Answer:** No. Messages and vendor codes vary by provider/version. Use codes/contracts suited to the environment instead of hardcoding cross-driver messages in integration tests.

### Exercise 16 — Runtime Mapping

`ResultSet.getString` succeeds yet the mapper throws `IllegalArgumentException`. Are resources closed by TWR?

**Answer:** Yes. TWR cleans up on scope exit due to runtime exceptions; if a transaction is inside the catch scope, check rollback policy as well.

### Exercise 17 — Empty ResultSet

`rs.next()` returns false. Should that be treated as an SQL execution error?

**Answer:** Not by default. An empty result is a valid outcome requiring its own test per domain contract.

### Exercise 18 — Pool

After 100 failed requests, the pool active count keeps climbing. What should be investigated?

**Answer:** Unreturned connections, lazy streams/callbacks holding resources, close failures, concurrency, and pool configuration. Observe at a quiescent state rather than concluding from a live snapshot.

### Exercise 19 — Transaction Owner

A framework manages the transaction/Connection. Should the repository manually `commit/rollback/close` the framework-supplied Connection?

**Answer:** Not arbitrarily. Respect the ownership and transaction manager contract; write tests appropriate for the framework layer.

### Exercise 20 — Retries

A non-idempotent write fails on commit. Should it immediately retry three times to ensure success?

**Answer:** No. If the server committed while the client lost the reply, retrying can cause duplicates. Require operation identity/idempotency and status checks.

### Exercise 21 — HTTP Timeout

An HTTP request times out while a DB query is running. Does that prove the server-side query stopped?

**Answer:** No. You need provider-supported JDBC timeouts/cancellation and integration tests observing server state.

### Exercise 22 — Connection.close Error

TWR calls `Connection.close()` and it throws `SQLException`. Does a unit test prove the physical socket closed?

**Answer:** No. With pooled wrappers, close typically returns the logical connection; physical lifecycle depends on the pool/provider.

### Exercise 23 — Choosing the Injection Point

To test `ResultSet.close` failing after the body returned data, should you inject the fault at `executeQuery` or `ResultSet.close`?

**Answer:** Only at `ResultSet.close` for the close-only case; injecting `executeQuery` first prevents ResultSet creation so its close is never tested.

### Exercise 24 — Why Assert Not-Called?

An update-failure test already verified `rollback` was called. Why still assert `commit` was not called?

**Answer:** Because a buggy implementation could call both commit and rollback; negative assertions catch such ordering/branching bugs.

### Exercise 25 — Safe Logging

On a JDBC failure, should you log all query parameters, credentials, and connection URLs with passwords?

**Answer:** No. Log operation ID, SQL fingerprint, SQLState/vendor code, and primary/suppressed errors; avoid leaking secrets/PII.

### Exercise 26 — Database Dialect

Tests passed against a different-vendor in-memory DB. Is that enough to prove production DB behavior?

**Answer:** No. SQL dialects, transaction behavior, and drivers/pools can differ. Run contract/integration tests on the production provider for critical requirements.

## 16. QA Checklist for a JDBC Repository

- [ ] Know every point that can throw: acquire, prepare, bind, execute, read, commit, rollback, close.
- [ ] Separate query, transaction, and close failures into independent test cases.
- [ ] Do not assert only `SQLException.class`; verify the exact fault point.
- [ ] Successfully created resources are attempted to close on scope exit.
- [ ] Resources not yet created **are not** expected by tests to be mock-closed.
- [ ] JDBC resource close order is proper: ResultSet → Statement → Connection.
- [ ] Body errors remain primary; subsequent close errors are suppressed.
- [ ] Close-only failures can become primary.
- [ ] Multiple close failures do not block cleanup of remaining resources.
- [ ] Distinguish `getSuppressed()`, `getNextException()`, and `getCause()`.
- [ ] When the repository owns the transaction, commit occurs on the success path.
- [ ] When update fails, do not commit; rollback is attempted per policy.
- [ ] Rollback failures are recorded without masking the original error.
- [ ] Commit exceptions are treated as **potentially unknown outcomes**.
- [ ] Never retry side-effecting writes without idempotency/reconciliation.
- [ ] Never use `Connection.close` instead of explicit commit/rollback.
- [ ] Never close a Connection owned by a framework/transaction manager outside contract.
- [ ] Separate unit doubles from real-database integration tests.
- [ ] Verify persisted DB state via an independent connection in integration tests.
- [ ] Verify pool checkout/checkin on success/error paths and inspect quiescent baselines.
- [ ] Never return a ResultSet/lazy stream after resources closed.
- [ ] Test query timeouts/cancellations per provider, not relying on HTTP timeouts.
- [ ] Never log secrets, access tokens, or PII inside SQL parameters.
- [ ] Test empty results so they are not mistaken for SQLException.
- [ ] Test mapping RuntimeExceptions still clean up resources.
- [ ] Test both initialization failures and close failures.
- [ ] Ensure test doubles fail fast on unsimulated JDBC methods.
- [ ] Avoid assertions coupled to cross-vendor SQL exception messages.
- [ ] All examples use JDBC/TWR still valid in modern Java.
- [ ] Sample Java code compiles and runs under JDK 17.

## 17. Official Java/JDBC Documentation

- [Java SE 17 — Connection](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/Connection.html): `commit()`, `rollback()`, `setAutoCommit()`, `close()`, and active transaction notes on close.
- [Java SE 17 — PreparedStatement](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/PreparedStatement.html): parameter binding, `executeQuery`, and `executeUpdate`.
- [Java SE 17 — ResultSet](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/ResultSet.html): `next()`, getters, `close()`, and cursor lifecycle.
- [Java SE 17 — Statement](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/Statement.html): `close()` and ResultSet dependency.
- [Java SE 17 — SQLException](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/SQLException.html): SQLState, vendor code, `getNextException`.
- [Java SE 17 — Throwable](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Throwable.html): `addSuppressed`, `getSuppressed`.
- [JLS Java SE 17 `14.20.3 — try-with-resources](https://docs.oracle.com/javase/specs/jls/se17/html/jls-14.html#jls-14.20.3): left-to-right initialization, reverse closing, exception suppression.
- [Java SE 17 — DataSource](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/javax/sql/DataSource.html): Connection acquisition abstraction.
- [Java SE 17 — Proxy](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/Proxy.html): dynamic proxy used as a test double.

## 18. Summary

A strong JDBC test suite does not merely prove SQL **works when everything goes well**. It intentionally injects faults at every stage of the pipeline, verifying resource cleanup, transaction ownership, and exception handling order.

When `executeQuery` fails, ResultSet may not exist yet, yet already-opened Statement/Connection must still be cleaned up. When `ResultSet.next` fails, all three resources must be attempted to close. When closing also fails, **the original SQL error must not be lost**; Java try-with-resources keeps it primary and attaches close failures via `getSuppressed()`. If **only** closing fails, the first close exception becomes primary.

In transactions, only success commits; failures are handled per the owner's rollback policy; rollback failures must be recorded without masking the original exception. In particular, **`commit()` throwing an exception does not prove the server did not commit** — prevent duplicate retries via idempotency and state reconciliation whenever business operations have side effects.

Finally, pure-Java JDBC test doubles are valuable for testing logic, exceptions, and close ordering deterministically; **real databases, drivers, transactions, and connection pools** must be verified through separate integration tests. This approach is both practical and fully aligned with **Java 17+ and current JDBC APIs**.
