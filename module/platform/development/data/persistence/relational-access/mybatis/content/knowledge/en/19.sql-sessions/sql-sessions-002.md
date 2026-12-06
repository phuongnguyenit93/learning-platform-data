# Opening a Session from a DataSource or a Provided Connection

`SqlSession` is MyBatis's working scope: it provides mappers, executes statements, holds the local cache, and coordinates with transactions. A session must be created from a properly configured `SqlSessionFactory`.

There are two common paths in plain MyBatis: letting the session acquire a connection from the `DataSource` in `Environment`, or passing an existing JDBC `Connection` into `openSession`. These two paths differ in the connection source and how transaction state is determined, but you must not simply conclude that MyBatis will not close a caller-provided connection.

This lesson focuses on opening a session, resource scope, and transaction ownership. The examples use plain MyBatis's `JdbcTransactionFactory`; Spring integration is distinguished separately.

## 1. DataSource is configured on the factory, not passed directly to openSession

The standard API does not have an `openSession(DataSource)` overload. `DataSource` resides in the `Configuration`'s `Environment`, and the factory then uses that configuration to create sessions.

```mermaid
flowchart LR
    A[DataSource] --> B[Environment]
    C[TransactionFactory] --> B
    B --> D[Configuration]
    D --> E[SqlSessionFactory]
    E --> F[SqlSession]
    F --> G[Connection when execution needs it]
```

Example of creating a factory in Java:

```java
import javax.sql.DataSource;
import org.apache.ibatis.mapping.Environment;
import org.apache.ibatis.session.Configuration;
import org.apache.ibatis.session.SqlSessionFactory;
import org.apache.ibatis.session.SqlSessionFactoryBuilder;
import org.apache.ibatis.transaction.jdbc.JdbcTransactionFactory;

public final class MyBatisFactory {
    private MyBatisFactory() {
    }

    public static SqlSessionFactory create(DataSource dataSource) {
        Environment environment = new Environment(
                "application",
                new JdbcTransactionFactory(),
                dataSource);

        Configuration configuration = new Configuration(environment);
        configuration.addMapper(AccountMapper.class);
        return new SqlSessionFactoryBuilder().build(configuration);
    }
}
```

Here, `DataSource` is already configured by the application—it may be a pool or an unpooled implementation. The factory is usually created once per application configuration and reused to open many short-lived sessions.

Do not create a new connection pool for every business operation. The pool lifecycle belongs to the application or the framework managing it; closing a session does not mean closing the entire pool.

## 2. TransactionFactory determines critical behavior

`Environment` contains not only the connection source but also the `TransactionFactory`. This component creates the transaction that the session's executor will use.

| Configuration | General interpretation |
| --- | --- |
| `JdbcTransactionFactory` | MyBatis manages commit, rollback, and closing the connection via JDBC |
| `ManagedTransactionFactory` | Commit and rollback are delegated to an external mechanism; connection closing behavior has its own configuration |
| MyBatis-Spring integration | Has a transaction factory and session management suitable for Spring |

The examples below assume `JdbcTransactionFactory`. If you change the transaction factory, you must re-evaluate conclusions about commit, rollback, and close; do not swap a class merely to make a resource symptom disappear.

In particular, `ManagedTransactionFactory` still has a connection closing policy by default and has a `closeConnection` property to adjust it. Using it does not automatically mean every connection is kept open forever. Nor does it perform JDBC commit or rollback on behalf of an external coordinator.

## 3. A small Mapper to observe a unit of work

Assume there is a table `app_account(id, display_name)`:

```java
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;
import org.apache.ibatis.annotations.Update;

public interface AccountMapper {
    @Update("""
        UPDATE app_account
        SET display_name = #{displayName}
        WHERE id = #{id}
        """)
    int rename(
            @Param("id") Long id,
            @Param("displayName") String displayName);

    @Select("SELECT COUNT(*) FROM app_account WHERE id = #{id}")
    int countById(@Param("id") Long id);
}
```

Write methods return the affected row count. The calling layer decides whether to accept that result and whether to commit the unit of work.

`AccountMapper` must be registered in the factory, as in the configuration example in section 1. A mapper obtained from a session belongs to that session; it is not an independent object that manages connections on its own.

## 4. Opening a session to acquire a connection from DataSource

### 4.1. Controlling commit explicitly

```java
import org.apache.ibatis.session.SqlSession;

try (SqlSession session = sqlSessionFactory.openSession(false)) {
    try {
        AccountMapper mapper = session.getMapper(AccountMapper.class);
        int rows = mapper.rename(10L, "An Nguyễn");
        if (rows != 1) {
            throw new IllegalStateException("Expected one updated account");
        }
        session.commit();
    } catch (RuntimeException failure) {
        session.rollback();
        throw failure;
    }
}
```

In plain MyBatis with `JdbcTransactionFactory`, `openSession(false)` requests non-auto-commit. Write statements are held in the transaction until commit or rollback.

`try-with-resources` ensures the session is closed. If `DataSource` is a pool, closing the connection handle normally returns the resource to the pool per the pool's contract, without necessarily closing the physical socket.

Parameterless `openSession()` normally creates a non-auto-commit session with the default executor. Writing `false` explicitly can help readers recognize the commit boundary in the example.

### 4.2. Auto-commit

```java
try (SqlSession session = sqlSessionFactory.openSession(true)) {
    AccountMapper mapper = session.getMapper(AccountMapper.class);
    mapper.rename(10L, "An Nguyễn");
}
```

With auto-commit, the JDBC statement is committed according to the connection's mode. Do not use this approach for an operation composed of multiple actions that must succeed or fail together.

If the second action fails, `session.rollback()` cannot restore an earlier auto-committed statement. Auto-commit is a choice about transaction boundaries, not just a way to avoid writing a `commit()` call.

### 4.3. Opening a session does not necessarily borrow a connection immediately

On the path that acquires a connection from `DataSource`, MyBatis can defer borrowing the connection until the transaction or statement needs it. Therefore, the number of `SqlSession` objects created does not necessarily equal the number of connections currently checked out from the pool at the same moment.

`session.getConnection()` is an operation that requests access to the session's connection and may cause the connection to be acquired early. Do not call it just to check state if there is no actual need.

## 5. Passing an existing Connection

Corresponding overload:

```java
SqlSession session = sqlSessionFactory.openSession(connection);
```

On this path, the connection is supplied to the session's transaction. With a standard JDBC configuration, the session uses that handle instead of borrowing another connection from `DataSource` for the session's own statements.

The session's auto-commit state is determined from the passed-in connection. There is no standard `openSession(connection, false)` overload to override it that way. If the caller is allowed to configure the connection, set the appropriate state before opening the session.

Plain MyBatis example:

```java
try (java.sql.Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);

    try (SqlSession session = sqlSessionFactory.openSession(connection)) {
        try {
            AccountMapper mapper = session.getMapper(AccountMapper.class);
            int rows = mapper.rename(10L, "An Nguyễn");
            if (rows != 1) {
                throw new IllegalStateException("Expected one updated account");
            }
            session.commit();
        } catch (RuntimeException failure) {
            session.rollback();
            throw failure;
        }
    }
}
```

The method containing the example must handle or declare `SQLException` from obtaining and configuring the connection. Statement errors through the mapper are usually wrapped by MyBatis in its corresponding exception hierarchy.

The outer resource block ensures the connection is closed even if configuring or opening the session fails. On the standard JDBC path, the inner session may already have closed that handle; JDBC specifies that closing an already closed connection is a no-op.

The example does not grant permission to use the connection after the session ends. It treats the connection scope and session scope as ending together within this unit of work.

## 6. A caller-provided Connection can still be closed by the session

This is the most important point to remember when using `openSession(connection)`.

With `JdbcTransactionFactory`, the transaction uses the provided connection and has a mechanism to close the connection when the session closes. There is no general rule that "MyBatis only closes connections it acquires itself."

```java
Connection connection = dataSource.getConnection();
SqlSession session = sqlSessionFactory.openSession(connection);
session.close();

// Do not assume the connection is still usable here.
```

Detailed behavior also depends on the transaction factory and connection wrapper. A connection proxy might interpret `close()` according to its own mechanism, but code should not rely on it accidentally ignoring close.

If another component still needs to use the same connection afterward, design ownership upfront:

1. Who opens or acquires the connection?
2. Who decides commit and rollback?
3. Who ends the usage scope?
4. Who is allowed to change auto-commit or isolation?
5. Which transaction factory and proxy enforce those permissions?

Addressing only "who calls close" is not enough. Changing the close mechanism while letting two components both commit can still break transaction boundaries.

## 7. Comparing the two ways of opening a session

| Aspect | From DataSource in Environment | From a passed-in Connection |
| --- | --- | --- |
| Handle source | Transaction acquires from DataSource when needed | Caller already holds the handle |
| Source configuration | Resides in the factory | Caller chooses the connection; factory still provides mappers and transaction factory |
| Auto-commit | Chosen via session-open overload on the standard JDBC path | Follows the connection state when opening the session |
| Isolation | Has suitable session-open overloads | Must be managed per the external connection's contract |
| Closing connection | Per transaction factory and DataSource/pool | Still per transaction factory and wrapper; not automatically exempt from close |
| Caller responsibility | Close the session and complete the transaction | Clarify both connection ownership and session ownership |

With both paths, do not share a `SqlSession` across multiple threads. The session holds transaction state, local cache, and executor for the current unit of work.

The factory is reused to create many sessions; sessions should be short-lived to match the work. Do not store a mapper obtained from a closed session for use in a later request.

## 8. Isolation and executor are also session-open options

MyBatis has overloads for isolation, for example:

```java
try (SqlSession session = sqlSessionFactory.openSession(
        TransactionIsolationLevel.READ_COMMITTED)) {
    // Perform unit of work and complete the transaction.
}
```

`TransactionIsolationLevel` belongs to `org.apache.ibatis.session`. The isolation level must be supported by the database and driver, and match business requirements.

An executor can be selected:

```java
try (SqlSession session = sqlSessionFactory.openSession(
        ExecutorType.BATCH, false)) {
    // Call write statements, flush/commit per batch design.
}
```

When passing an existing connection, there is an overload:

```java
SqlSession session = sqlSessionFactory.openSession(
        ExecutorType.SIMPLE, connection);
```

Executor type does not replace auto-commit, does not create new connection ownership, and does not decide transaction isolation on its own.

With batch, mapper calls may only queue statements. Errors and update counts may surface at flush or commit time, so opening the session must go together with a clear batch processing contract.

## 9. Do not let two parties control the transaction simultaneously

An error-prone pattern is calling `session.commit()` while also calling `connection.commit()` in another component without a coordination convention.

Consequences can include:

- Part of the operation is committed before the rest finishes.
- The connection is closed while another component is still using it.
- Cache and executor state do not stay aligned with external JDBC operations.
- The caller assumes rollback can still recover the already committed part.

In plain MyBatis using JDBC transactions, letting the session coordinate commit and rollback for its statements is easiest to follow. When there is an external coordinator, use the proper integration mechanism instead of patching in manual commit calls.

### Mixing raw JDBC requires understanding dirty state

MyBatis tracks its own operations to decide certain commit or rollback behaviors. If code modifies data directly with JDBC on the connection in ways MyBatis cannot observe, do not assume parameterless `session.commit()` or `session.rollback()` always recognizes all external changes.

The API has `commit(true)` and `rollback(true)` variants to request forced execution through the session mechanism when appropriate. However, they do not turn two transaction owners into a sound design. First establish a single place responsible for coordinating and testing raw JDBC changes alongside MyBatis within the same unit of work.

If using a Spring-managed mechanism, do not call these manual commit methods on a Spring-managed session.

## 10. When the Connection belongs to an external framework or coordinator

Having a connection obtained by the application does not mean the application has the right to arbitrarily change its auto-commit, commit, or close it. For example, the connection may be bound to a container- or Spring-managed transaction.

If using `ManagedTransactionFactory`, commit and rollback are left to the external party. Depending on configuration, the transaction can still close the connection; `closeConnection=false` is a partial option when the coordinator requires retaining that control. This is a contract that must be established completely, not a generic replacement recipe for `JdbcTransactionFactory`.

Changing the transaction factory also affects how flushing and ending a unit of work behave. Do not mark a test successful just because the connection is no longer closed; you must prove commit, rollback, cache, and errors all align with the coordinator.

When a framework already has supported MyBatis integration, use that integration path so the session and connection participate properly in the same transaction.

## 11. Distinguishing from MyBatis-Spring and Spring Boot

In an application using MyBatis-Spring, mappers are injected or `SqlSessionTemplate` coordinates with Spring-managed sessions and transactions. A service typically defines the business boundary with `@Transactional` and calls mappers normally.

```java
@Service
public class AccountService {
    private final AccountMapper accountMapper;

    public AccountService(AccountMapper accountMapper) {
        this.accountMapper = accountMapper;
    }

    @Transactional
    public void rename(Long id, String displayName) {
        if (accountMapper.rename(id, displayName) != 1) {
            throw new IllegalStateException("Expected one updated account");
        }
    }
}
```

`@Service` and `@Transactional` here belong to Spring. The mapper, transaction manager, and `SqlSessionFactory` must be configured with the appropriate data source.

On this path:

- Do not manually close injected mappers.
- Do not manually call `commit()` or `rollback()` to decide transactions in place of Spring.
- Do not manually open a raw `SqlSession` and assume it participates in the current transaction merely because it uses the same factory or same `DataSource`.
- Do not share a manual session across requests to save connections.

If a legacy requirement needs access to a Spring-managed connection, follow the proper Spring/MyBatis-Spring API and integration contract. Simply passing a handle into `openSession(connection)` does not automatically reproduce the full semantics of a Spring-managed session.

## 12. Notes when a connection comes from a different database

Mappers, result maps, SQL dialects, and caches belong to the factory configuration. Passing a different connection does not automatically adapt them to that connection's schema or DBMS.

Verify:

| Aspect | Risk when swapping connections arbitrarily |
| --- | --- |
| Schema | Same table name but different columns or types |
| Dialect | Statements configured for a different DBMS |
| TypeHandler | Conversions incompatible with the driver or data |
| Cache | Cache configuration does not automatically use the connection's physical identity as every data isolation boundary |
| Transaction | Caller and session may not share the same management contract |

If serving multiple data sources or multiple data scopes, design factories, routing, and caches purposefully. Do not use `openSession(connection)` as a mechanism to automatically switch all application metadata to a new data source.

## 13. Testing resource and transaction ownership

Meaningful test cases include:

| Case | What to verify |
| --- | --- |
| Open from DataSource, write and commit | Another connection sees the committed data |
| Open from DataSource, write and rollback | Data is not retained |
| Error in the unit of work | Session and handle are released, no partial save outside the contract |
| Open from Connection with auto-commit false | Session uses the designed transaction state |
| Open from Connection with auto-commit true | Do not assume rollback restores an already committed statement |
| Close JDBC session with provided connection | Handle close behavior matches the actual transaction factory and proxy |
| Using a pool | Borrowed and returned connection counts balance on error branches as well |
| Framework-managed transaction | Mapper participates in the same transaction and rolls back properly when the business logic fails |
| Batch | Errors at flush/commit are still handled and resources released |

To test commit or rollback, observe from an appropriately scoped connection or transaction. Re-reading through the same session holding uncommitted changes does not prove the data has been published to another connection.

With pools, distinguish closing a logical handle from closing a physical connection. Measuring only the count of open sockets is not enough to conclude a session leak; a pool may intentionally keep physical connections open for reuse.

## 14. Key takeaways

`DataSource` belongs to the factory's `Environment`; an existing `Connection` can be passed directly when opening a session. Both paths remain subject to the `TransactionFactory`'s behavior.

With `JdbcTransactionFactory`, the session can commit, rollback, and even close a caller-provided connection. Design clearly who owns resources and transactions, keep sessions scoped to the unit of work, and use MyBatis-Spring mechanisms when Spring coordinates transactions. Those boundaries matter more than merely choosing an `openSession` overload.