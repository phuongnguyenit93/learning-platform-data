# Opening and Closing Sessions with try-with-resources

## 1. Lesson Objectives

In the **Setup** chapter of the **MYBATIS** module, properly managing the `SqlSession` lifecycle is a baseline condition for stable SQL execution. A Mapper with valid SQL and mappings can still fail if a session is used after closing, connections are held too long, or changes go uncommitted.

MyBatis lets you actively write SQL and map parameters and results to Java objects. `SqlSession` is the execution context for those operations; it ties into the `Executor`, local cache, and JDBC resources. This lesson teaches how to open sessions in the right scope, close them with `try-with-resources`, and separate resource cleanup from transaction decisions.

After this lesson, you will be able to:

- Distinguish the lifecycles of `SqlSessionFactory`, `SqlSession`, and Mapper proxies.
- Write a read operation and a write operation with clear resource management.
- Explain when `commit` is needed and when `rollback` is needed.
- Predict behavior when the `try` body or `close()` throws an exception.
- Avoid returning streaming resources or Mappers tied to an already-closed session.
- Distinguish plain MyBatis from sessions managed by MyBatis-Spring.

## 2. Objects with Different Lifecycles

| Object | Typical Lifecycle in Plain MyBatis | Primary Responsibility |
| --- | --- | --- |
| `SqlSessionFactoryBuilder` | Used during factory construction | Reads configuration and builds the factory |
| `SqlSessionFactory` | Reused across the application | Creates `SqlSession` instances |
| `SqlSession` | Short-lived, per unit of work | Executes statements and coordinates resources/transactions |
| Mapper proxy from session | Bound to the session that created it | Translates interface calls into statements |
| `Cursor` | Scoped while the session remains active | Reads results incrementally and manages related read resources |

A single `SqlSessionFactory` can be shared to create sessions for many requests. A standard `DefaultSqlSession` must not be shared across threads.

You should not rebuild the entire factory for every `SELECT`. Conversely, you must not hold a plain session in a `static` field for all requests to share.

The proper flow is typically:

```text
Application startup
    -> Create SqlSessionFactory once

Each unit of work
    -> Open SqlSession
    -> Obtain Mapper and execute operations
    -> Commit or rollback if needed
    -> Close SqlSession
```

## 3. Why Use try-with-resources?

`SqlSession` implements the resource-closing contract and works with `try-with-resources`:

```java
try (SqlSession session = factory.openSession()) {
    // Use session within this scope.
}
```

Java invokes `close()` upon leaving the `try` block, even when:

- The body completes normally.
- A `return` statement executes.
- An exception is thrown.
- Supported Java control-flow leaves the block.

This places resource closing right alongside opening, rather than relying on developers remembering to write a `finally` branch along every path.

"Automatic closing" should not be mistaken for an absolute guarantee against every process termination scenario. If the JVM is forcefully killed or crashes severely, Java threads may get no chance to run cleanup code.

### 3.1. Compared with Manual Closing

The pattern below can skip `close()` if the query throws an exception:

```java
SqlSession session = factory.openSession();
UserMapper mapper = session.getMapper(UserMapper.class);
String name = mapper.findNameById(1L);
session.close();
```

`try-with-resources` structures this cleanly:

```java
try (SqlSession session = factory.openSession()) {
    UserMapper mapper = session.getMapper(UserMapper.class);
    String name = mapper.findNameById(1L);
}
```

The benefit here is resource management. Decisions to commit or rollback must still be expressed explicitly per operation requirements.

## 4. Building the Factory and Closing Configuration Resources

Resources used to read configuration also need closing, though their lifecycle differs from the factory's:

```java
import java.io.IOException;
import java.io.Reader;

import org.apache.ibatis.io.Resources;
import org.apache.ibatis.session.SqlSessionFactory;
import org.apache.ibatis.session.SqlSessionFactoryBuilder;

public final class MyBatisBootstrap {
    private MyBatisBootstrap() {
    }

    public static SqlSessionFactory buildFactory() throws IOException {
        try (Reader reader = Resources.getResourceAsReader(
                "mybatis-config.xml")) {
            return new SqlSessionFactoryBuilder().build(reader);
        }
    }
}
```

This example assumes `mybatis-config.xml` is on the classpath, defines a valid data source, and registers required Mappers.

When the method returns, the `Reader` closes. The built factory continues serving the application; keeping the `Reader` open is unnecessary for the factory to keep working.

`SqlSessionFactory` is not placed in `try-with-resources` like `SqlSession` in this example. If the application owns a connection pool, the pool's lifecycle must be managed via the API or framework that created it.

## 5. Example: Reading Data and Returning Materialized Values

### 5.1. Minimal Mapper

Assume an `app_user` table with primary key `id` and display name `display_name`:

```java
package example.persistence;

import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;
import org.apache.ibatis.annotations.Update;

public interface UserMapper {
    @Select("SELECT display_name FROM app_user WHERE id = #{id}")
    String findNameById(@Param("id") Long id);

    @Update("UPDATE app_user SET display_name = #{name} WHERE id = #{id}")
    int updateName(@Param("id") Long id, @Param("name") String name);
}
```

This Mapper must be registered with the factory. Annotations keep the example concise; session closing does not change when moving SQL to XML, `resultMap`, or dynamic SQL.

### 5.2. Reading Within Session Scope

```java
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;
import example.persistence.UserMapper;

public final class UserQueries {
    private final SqlSessionFactory factory;

    public UserQueries(SqlSessionFactory factory) {
        this.factory = factory;
    }

    public String findName(Long id) {
        try (SqlSession session = factory.openSession()) {
            UserMapper mapper = session.getMapper(UserMapper.class);
            return mapper.findNameById(id);
        }
    }
}
```

Sequence when a name is found:

```text
Open session
    -> Obtain Mapper
    -> SELECT and map to String
    -> Evaluate return value
    -> Close session
    -> Return String to caller if no close error occurs
```

`String` is a fully materialized value. It does not require an open `ResultSet` to be usable after the session closes.

If no row exists, a single-result `SELECT` method can return `null`. To distinguish that case with another contract, handle it in your application API; do not extend the session's lifetime just to inspect a null value.

### 5.3. Does SELECT Require commit?

For a simple `SELECT` with no write operations, calling `commit` is not required just to receive the result string. However, a read transaction can still involve snapshots, locks, or resources depending on the SQL and DBMS.

Therefore, still close the session promptly. Do not conclude that "read-only" means sessions and connections can stay open indefinitely.

## 6. Writing Data: close Does Not Replace commit

`factory.openSession()` normally opens a session with auto-commit disabled. For a unit of work's changes to persist durably, call `commit()` once all work succeeds.

Example renaming a user:

```java
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;
import example.persistence.UserMapper;

public final class UserCommands {
    private final SqlSessionFactory factory;

    public UserCommands(SqlSessionFactory factory) {
        this.factory = factory;
    }

    public void renameUser(Long id, String newName) {
        if (id == null || newName == null || newName.trim().isEmpty()) {
            throw new IllegalArgumentException("Missing valid ID or name");
        }

        try (SqlSession session = factory.openSession()) {
            UserMapper mapper = session.getMapper(UserMapper.class);
            int affectedRows = mapper.updateName(id, newName);

            if (affectedRows != 1) {
                throw new IllegalStateException("Did not update exactly one user");
            }

            session.commit();
        }
    }
}
```

`updateName` succeeding first indicates the write statement was processed in the current context. It does not mean the transaction has committed yet.

If execution reaches `commit()` cleanly, changes are confirmed per the configured transaction mechanism. Afterward, `try-with-resources` closes the session.

If an exception occurs before `commit`, the `try` block still closes the session. In plain MyBatis with JDBC transactions and MyBatis-tracked writes, closing a session with uncommitted changes invokes the appropriate rollback path. That does not turn `close()` into a business "success" or "failure" decision; it is a cleanup safeguard at resource end.

Do not extend this conclusion to externally managed transactions, direct JDBC commands outside session tracking, or statements the database auto-commits such as certain DDL.

### 6.1. Common Mistake Easily Overlooked

```java
try (SqlSession session = factory.openSession()) {
    UserMapper mapper = session.getMapper(UserMapper.class);
    mapper.updateName(1L, "New Name");
    // Missing commit.
}
```

The `try` block closes resources properly, yet the write operation was never confirmed as intended by the application. "Using `try-with-resources`" does not equate to "data saved successfully."

### 6.2. Auto-commit Changes Transaction Semantics

```java
try (SqlSession session = factory.openSession(true)) {
    UserMapper mapper = session.getMapper(UserMapper.class);
    mapper.updateName(1L, "New Name");
}
```

The `true` argument requests auto-commit. Under the matching JDBC mode, statements commit automatically rather than waiting for a final commit at the end of the unit of work.

If two `UPDATE` statements must succeed or fail together, auto-commit usually fails to express that boundary. A statement already committed is not undone just because the next statement throws an exception or the session subsequently closes.

## 7. Explicit Rollback When Handling Errors Inside the Session

To make rollback intent explicit, place a `try/catch` inside the resource scope. The session must still be open when calling `rollback`.

```java
public void renameUserWithExplicitRollback(Long id, String newName) {
    try (SqlSession session = factory.openSession()) {
        try {
            UserMapper mapper = session.getMapper(UserMapper.class);
            int affectedRows = mapper.updateName(id, newName);

            if (affectedRows != 1) {
                throw new IllegalStateException("Unexpected updated row count");
            }

            session.commit();
        } catch (RuntimeException failure) {
            try {
                session.rollback();
            } catch (RuntimeException rollbackFailure) {
                failure.addSuppressed(rollbackFailure);
            }
            throw failure;
        }
    }
}
```

This illustrative method belongs to a class holding a `factory` field as in the previous example. It focuses on failure paths of MyBatis operations that typically throw unchecked exceptions; applications must adjust exception contracts to fit actual work.

Three rules to preserve:

1. Rollback occurs before leaving the session scope.
2. The original exception is rethrown so the caller knows the work failed.
3. If rollback also fails, that error is attached to the original exception rather than masking the primary cause.

Do not add a `catch` just to log and swallow the error. Swallowing exceptions misleads callers into thinking the operation succeeded.

### 7.1. Do Not Roll Back After the Resource Has Closed

Incorrect structure:

```java
SqlSession session = factory.openSession();
try (SqlSession ignored = session) {
    // Perform work.
} catch (RuntimeException failure) {
    session.rollback(); // Session already passed through close before this catch.
    throw failure;
}
```

A `catch` outside the resource block runs after closing. If you need to act on the session in the error branch, place that handler inside `try-with-resources` as in the earlier template.

### 7.2. Commit Failure Does Not Always Mean No Changes Occurred

If the connection drops right at commit time, the application may not immediately know whether the database committed or not. Calling `rollback` in the `catch` branch does not resolve that ambiguity either.

Operations requiring retries need idempotent design or state reconciliation. Do not automatically retry the entire operation just because every failure exits the same `try` block.

## 8. Exceptions in the Body vs. Exceptions on Close

`try-with-resources` enforces an important exception-preservation rule:

| Scenario | What the Caller Observes |
| --- | --- |
| Body succeeds, close succeeds | Normal completion |
| Body throws error, close succeeds | Error from the body |
| Body succeeds, close throws error | Error from closing |
| Body throws error and close also throws | Body error is primary; close error is suppressed |

You can inspect suppressed errors from the exception:

```java
for (Throwable suppressed : failure.getSuppressed()) {
    // Route into the application's error observability mechanism.
}
```

Do not read only the first message line if the stack trace shows suppressed exceptions. Close or rollback errors can explain why a resource did not return to the expected state.

Another consequence: a `return` inside the `try` block does not bypass `close()`. Even if the return value was computed, if `close()` fails, the caller may receive an exception instead of the return value.

If `commit` succeeded and then `close` failed, do not conclude the change rolled back. Distinguish business state in the database from application-side resource cleanup errors.

## 9. Multiple Resources and Closing Order

Resources declared in one `try-with-resources` header close in reverse declaration order. This helps when a later resource depends on an earlier one.

Example Mapper streaming user names:

```java
import org.apache.ibatis.annotations.Select;
import org.apache.ibatis.cursor.Cursor;

public interface UserStreamMapper {
    @Select("SELECT display_name FROM app_user ORDER BY id")
    Cursor<String> scanNames();
}
```

After registering this Mapper:

```java
try (SqlSession session = factory.openSession();
     Cursor<String> names = session.getMapper(UserStreamMapper.class)
                                   .scanNames()) {
    for (String name : names) {
        System.out.println(name);
    }
}
```

This snippet requires importing `SqlSession` and having `factory` as shown earlier. Calling `Cursor.close()` may require the caller to handle or declare checked exceptions per `Cursor`'s Java contract.

Closing order is:

```text
1. Close Cursor
2. Close SqlSession
```

If creating the `Cursor` fails after the `SqlSession` has already opened, the initialized session resource is still closed.

An erroneous pattern is returning a `Cursor` while closing the session immediately:

```java
public Cursor<String> brokenScan() {
    try (SqlSession session = factory.openSession()) {
        return session.getMapper(UserStreamMapper.class).scanNames();
    }
}
```

The caller receives a `Cursor` tied to a closed read context. If you want a streaming API, clearly define who owns and closes both read contexts. For introductory examples, the safest approach is consuming the `Cursor` completely within the session scope.

For a materialized `List` of DTOs, it can generally be used after the session closes. However, do not extend that assumption to lazy-loading properties or deferred-read resources without verifying exact configuration and behavior.

## 10. Session Scope and Unit of Work

### 10.1. One Unit of Work Can Involve Multiple Mappers

If two operations must belong to the same transaction, they generally need the same session context in plain MyBatis:

```java
try (SqlSession session = factory.openSession()) {
    OrderMapper orders = session.getMapper(OrderMapper.class);
    InventoryMapper inventory = session.getMapper(InventoryMapper.class);

    // Perform related operations across both Mappers.
    // Check business conditions and update counts.

    session.commit();
}
```

`OrderMapper` and `InventoryMapper` here are illustrative interfaces configured in the project. The snippet highlights resource scope, not a full ordering business workflow.

If each call opens and commits its own session, an outer `try` block does not combine them into a shared transaction.

### 10.2. Holding a Session Too Long Has a Cost

Do not open a session and then wait for user input, call slow external APIs, or perform unrelated tasks before closing it.

Depending on the execution path, a session can hold a connection, transaction, locks, read resources, and local cache data. Short scopes reduce resource hold times and clarify the data state seen by the unit of work.

### 10.3. Do Not Share Sessions Across Threads

Improper example:

```java
// Do not keep a shared plain SqlSession as static state.
private static SqlSession sharedSession;
```

For concurrent processing, share the factory and open sessions per thread's unit of work. Multiple tasks having separate sessions does not mean they automatically participate in a shared atomic transaction.

Do not pass a Mapper bound to the current session into an asynchronous task and let the `try` block finish before that task runs. By the time the task uses the Mapper, the session may already be closed.

## 11. Resources Affected by close

Closing a `SqlSession` ends the session's execution context, including coordinating closing of the `Executor` and transaction/connection resources managed by the configured mechanism.

If the `DataSource` uses a pool, application-side closing typically returns the connection to the pool per the pool's contract. It does not necessarily close the physical server connection immediately.

Therefore:

- You must still close the session even with a connection pool.
- Do not hold a session open to "reuse" a connection.
- Do not equate closing a session with shutting down the entire `DataSource`.
- Do not equate closing a session with clearing caches at every level or across the application.

The local cache is scoped to the session and its configuration. Second-level cache has a different lifecycle and policy. `TypeHandler` converts parameters and results; it does not close sessions for you.

In batch mode, also distinguish `flushStatements()` from `commit`. Flushing sends batched statements to the appropriate execution stage, whereas commit confirms the transaction. Do not rely on imminent session closing to treat unconfirmed batched writes as succeeded.

## 12. When Integrating Spring Boot and MyBatis-Spring

The `openSession()` and `commit()` examples in this lesson apply when application code manages plain MyBatis directly.

With MyBatis-Spring integration, injected Mappers typically operate through `SqlSessionTemplate`. This component coordinates sessions with Spring's transaction context. The service layer normally expresses transaction boundaries via mechanisms like `@Transactional` paired with an appropriate transaction manager.

In that model, do not wrap an injected `SqlSessionTemplate` in `try-with-resources` to close it yourself, and do not manually call `commit`/`rollback` following the plain session pattern. Manual lifecycle calls do not belong to the template's standard contract.

Nor should you manually open a separate session from a factory inside a service assuming it automatically joins the active Spring transaction. Use the proper integration mechanism and configured resources.

| Context | Who Opens and Closes the Session? | Who Decides the Transaction? |
| --- | --- | --- |
| Plain MyBatis | Application code, typically via `try-with-resources` | Application code calling `commit`/`rollback` per configured mechanism |
| Mapper via MyBatis-Spring | Integration component managing by context | Configured Spring transaction mechanism |
| Internal API receiving a session from caller | Session owner per API contract | Coordinator of the unit of work |

An important rule is that **the party that creates or is assigned ownership of a resource must clearly own closing it**. A helper taking a session to run one statement should not close the caller's session unless the contract assigns that responsibility.

## 13. Diagnosing Common Errors

| Symptom | Possibilities to Consider | What to Check |
| --- | --- | --- |
| Connection exhaustion under load | Sessions unclosed or held too long | Session open paths, error branches, and resource hold times |
| `UPDATE` runs yet changes vanish on next read | Missing `commit` or unexpected `rollback` | Auto-commit setting and `commit` placement |
| Partial work saved after error | Auto-commit enabled or multiple separate transactions | Session/transaction boundaries per operation |
| Mapper fails after creator method finishes | Returned Mapper bound to closed session | Lifetimes of Mapper and session |
| `Cursor` cannot continue reading | Session or `Cursor` already closed | Read within active resource scope |
| Update succeeded yet method still throws | Error after commit, possibly in `close` | Distinguish commit timing from cleanup step |
| Original cause hidden when rollback fails | Rollback exception overwrote primary error | Preserve primary exception and inspect suppressed exceptions |
| Unpredictable behavior under concurrency | Shared plain session | Switch to per-unit-of-work sessions |

When investigating, trace operation boundaries: where the session opened, whether `commit` was called, when the first exception occurred, and who owns closing. Do not inspect a single SQL statement in isolation.

## 14. Scenarios Worth Verifying When Applying

To verify session management in a real project, pick critical behaviors:

1. `SELECT` succeeds and returns values after the `try` block ends.
2. `SELECT` throws an error, yet the connection is released per lifecycle.
3. `UPDATE` and `commit` succeed, and data is observed from a fresh session.
4. An error occurs before `commit`, and unconfirmed changes are absent in an appropriate verification read.
5. A unit of work has two writes, the second fails, and atomicity holds overall.
6. `Cursor` is consumed and closed before the session.
7. An error during closing does not erase the primary body exception.

Reading back in the same write session can see uncommitted changes. Thus, when checking whether data is confirmed, pick a verification read context matching your isolation level and avoid mistaking in-transaction visibility for committed data.

The scenarios above are implementation guidelines, not claims that the lesson's code snippets were executed in the current environment.

## 15. Self-Check

1. Why should `SqlSessionFactory` be reused while `SqlSession` is opened per unit of work?
2. Does a `return` inside `try-with-resources` skip `close()`?
3. Why does closing a session not replace committing a write operation?
4. If both the block body and `close()` throw exceptions, which is the primary exception?
5. Why shouldn't you return a Mapper or `Cursor` bound to a session about to close?
6. Is a connection returned to a pool physically closed?
7. Should you apply the `openSession/commit/close` pattern to a Mapper bean managed by MyBatis-Spring?

**Answer Guide:**

1. The factory is a reusable session creator; a session carries resource and transaction context requiring short scope and must not be shared arbitrarily across threads.
2. No. The return value is evaluated, yet Java still runs `close()`; if closing fails, the caller may receive an exception.
3. `commit` confirms transactional changes; `close` releases resources and can trigger rollback for unconfirmed writes in matching plain usage.
4. The body's exception is primary; the close error is attached as suppressed.
5. They still depend on that session's execution context or read resources.
6. Not necessarily; the pool may keep the physical connection open for reuse.
7. Do not substitute manual management for Spring integration; let the integration component and configured transactions coordinate.

An understandable session scope has clear opening, closing, and transaction decisions. `try-with-resources` enforces structured resource closing in normal Java flow; commit, rollback, and business boundaries must be designed alongside it.