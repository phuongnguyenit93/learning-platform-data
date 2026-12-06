# Distinguishing DefaultSqlSession from SqlSessionTemplate

`DefaultSqlSession` is the standard implementation of the `SqlSession` API in MyBatis core. It represents a concrete session with its corresponding executor, local cache, and transaction. `SqlSessionTemplate` belongs to MyBatis-Spring, also exposes the `SqlSession` API, but coordinates acquiring and releasing real sessions according to the Spring context.

The key difference lies in lifecycle and transaction ownership. A raw session is typically opened by the application, used within one unit of work, and closed. A template can be a shared bean; each call is routed to the appropriate session rather than having all requests share a single fixed raw session.

## 1. Two classes at two different layers

| Component | Library | Role |
| --- | --- | --- |
| `SqlSession` | MyBatis core | Interface for working with statements, mappers, transactions, and session resources |
| `DefaultSqlSession` | MyBatis core | Implementation holding the state of an actual session |
| `SqlSessionTemplate` | MyBatis-Spring | Implementation/delegator coordinating sessions with Spring, thread-safe for sharing under its contract |

Corresponding packages:

```java
org.apache.ibatis.session.SqlSession
org.apache.ibatis.session.defaults.DefaultSqlSession
org.mybatis.spring.SqlSessionTemplate
```

Applications typically program against `SqlSession` or Mapper interfaces, without calling `DefaultSqlSession`'s constructor directly. `SqlSessionFactory.openSession(...)` creates a raw session per configuration.

In a Spring application, mappers registered through MyBatis-Spring mechanisms typically operate via the template. The caller only sees a Java interface, while underneath there is a layer coordinating sessions and transactions.

```mermaid
flowchart LR
    A[Plain MyBatis Application] --> B[Factory opens raw session]
    B --> C[Concrete DefaultSqlSession]
    D[Spring Service] --> E[Mapper or SqlSessionTemplate]
    E --> F[Acquire session matching context]
    F --> G[Actual session and executor]
```

## 2. DefaultSqlSession holds the state of a unit of work

An actual session holds interconnected states:

- The active executor, such as SIMPLE or BATCH.
- The transaction and connection acquired per configuration.
- The session's local cache.
- Pending batch statements or resources.
- Closed state and execution management metadata.

Therefore, `DefaultSqlSession` is not an object to share across all requests. Two threads using the same session can interfere with each other's cache, transaction, batch, or connection closing time.

Plain MyBatis pattern with `JdbcTransactionFactory`:

```java
try (SqlSession session = sqlSessionFactory.openSession(false)) {
    try {
        AccountMapper mapper = session.getMapper(AccountMapper.class);
        mapper.rename(10L, "An Nguyễn");
        session.commit();
    } catch (RuntimeException failure) {
        session.rollback();
        throw failure;
    }
}
```

The caller is responsible for session scope and completing the transaction per the configuration in use. When closing the session, the transaction factory decides how to release the connection; with a pool, it usually returns the handle to the pool.

Conclusions about commit and rollback in the example are based on plain MyBatis managing JDBC transactions. If the factory uses a transaction factory delegating to an external coordinator, raw session behavior must be interpreted under that mechanism.

## 3. SqlSessionTemplate is not an immortal raw session

A template can be created from a factory configured for Spring integration:

```java
SqlSessionTemplate template = new SqlSessionTemplate(sqlSessionFactory);
```

The template is normally managed as a singleton bean. Sharing the template does not mean sharing a single connection or a single local cache across all requests.

Conceptually, each call proceeds as follows:

1. Look up the session already bound to the current Spring transaction for the corresponding factory.
2. If no suitable session exists yet, open a session per configuration.
3. Delegate the call to the actual session.
4. Coordinate ending the call or the transaction lifecycle.
5. Release the session when it no longer belongs to a retained scope.

This mechanism is carried out by MyBatis-Spring infrastructure, not by the application storing `DefaultSqlSession` in a static variable or custom ThreadLocal.

In Spring Boot, auto-configuration usually already provides the appropriate factory, template, and mapper proxies. Do not create an extra template per request or declare duplicate beans just because you saw a constructor example.

## 4. When there is a Spring transaction and when there is not

### 4.1. With an active transaction

With proper integration configuration, mapper or template calls joining the same transaction use the appropriate session bound to that transaction scope. The session is managed and released along that same lifecycle.

Example of two writes that must succeed together:

```java
@Service
public class AccountService {
    private final AccountMapper accountMapper;

    public AccountService(AccountMapper accountMapper) {
        this.accountMapper = accountMapper;
    }

    @Transactional
    public void renameTwoAccounts(
            Long firstId, String firstName,
            Long secondId, String secondName) {
        if (accountMapper.rename(firstId, firstName) != 1) {
            throw new IllegalStateException("First account was not updated");
        }
        if (accountMapper.rename(secondId, secondName) != 1) {
            throw new IllegalStateException("Second account was not updated");
        }
    }
}
```

Assuming the transaction's rollback policy applies to the thrown exception, an error on the second write causes the unit of work to roll back instead of keeping only the first change.

The service does not call `commit()` or `close()`. The transaction manager and MyBatis-Spring infrastructure handle that part.

### 4.2. Without an enclosing transaction

If there is no matching Spring transaction, the template manages a session per call. In the normal mechanism, the call completes and the session is released after that operation.

Two consecutive mapper calls in the same Java method do not automatically form a shared transaction:

```java
accountMapper.rename(10L, "An Nguyễn");
accountMapper.rename(20L, "Bình Trần");
```

Without an enclosing transaction, do not assume a failure on the second call will roll back the first call. To form a unit of work across multiple statements, place the transaction boundary on a service invoked properly through Spring's mechanism.

That the template is thread-safe for sharing does not mean it infers business boundaries automatically.

## 5. Comparing lifecycle ownership

| Aspect | Raw DefaultSqlSession | SqlSessionTemplate |
| --- | --- | --- |
| Typical scope | A short unit of work | Shared bean coordinating shorter-lived sessions |
| Who opens the real session? | Caller via factory | Template infrastructure when needed |
| Who closes the session? | Caller or coordinator per raw session config | MyBatis-Spring according to context |
| Sharing the object across threads | Do not share a raw session | Template is designed to be shared |
| Commit and rollback | Caller coordinates in plain MyBatis JDBC | Managed by transaction manager or template mechanism |
| Local cache | Belongs to the specific session | Belongs to the actual session the call is using |
| SQL exceptions | Per MyBatis exception hierarchy | Typically translated to Spring's appropriate exception hierarchy |

This compares typical usage models. A raw session can use a framework-managed transaction factory, but opening it manually does not automatically provide the full lifecycle coordinated by the template.

## 6. Do not manually commit, rollback, or close the template

Manual management calls like these are not part of the `SqlSessionTemplate` usage contract:

```java
template.commit();
template.rollback();
template.close();
```

The template does not allow callers to invoke those operations as on a raw session; they can throw `UnsupportedOperationException` per the template API.

Therefore, do not wrap the template in `try-with-resources` just because it implements the `SqlSession` interface. Resource closing would invoke a method callers are not permitted to use that way.

Conversely, an application-opened raw session must be closed explicitly. That raw session and template share the `SqlSession` interface type does not make resource ownership identical.

If code wants to support both models, express the boundary at initialization and injection time—do not arbitrarily pass a `SqlSession` into code that always commits manually and hope the actual object shares the same management contract.

## 7. Mappers from a raw session differ from Spring-managed mappers

### Mapper bound to a raw session

```java
try (SqlSession session = sqlSessionFactory.openSession()) {
    AccountMapper mapper = session.getMapper(AccountMapper.class);
    // Use mapper within this session scope.
}
```

The `mapper` proxy is tied to the session used to create it. Do not store it in a singleton service and call it after the session closes, and do not use it concurrently from multiple threads as a way of sharing a session.

### Mapper injected via MyBatis-Spring

```java
public AccountService(AccountMapper accountMapper) {
    this.accountMapper = accountMapper;
}
```

A Mapper proxy registered by Spring usually works through the template. It can be injected into a singleton service because each call is routed to the appropriate session.

This safety does not make mutable parameter objects safe when modified concurrently by multiple threads. Session scope and application-shared data remain two separate concerns.

## 8. Conditions for Spring transactions to work properly

These components must align:

- Mappers or template use the right `SqlSessionFactory`.
- The factory is configured for Spring integration, typically via `SqlSessionFactoryBean` and a suitable transaction factory.
- The transaction manager manages the right corresponding `DataSource`.
- `@Transactional` calls go through Spring's transaction-applying proxy mechanism.
- The rollback policy matches the exception types the business logic throws.

A `@Transactional` method called internally from the same object may bypass the transaction proxy in standard proxy mode. Private methods or objects instantiated outside Spring may also fail to create transactions as the author intended.

When there are multiple DataSources or transaction managers, having matching bean names in the caller's mind is not enough. Actual configuration must wire the right factory, datasource, and transaction manager for the operation.

### Do not use raw openSession as an arbitrary workaround

Manually calling `sqlSessionFactory.openSession()` inside a Spring service bypasses how the template manages sessions. Depending on the transaction factory, a raw session might still obtain a Spring-related connection, but that does not give it full synchronization on session lifecycle, cache, and exception translation like the template path.

Unless there is a specifically designed integration requirement, keeping a consistent access path through managed mappers or the template is easier to test.

## 9. Differences in exception handling

In plain MyBatis, errors usually pass through MyBatis exceptions, such as `PersistenceException` wrapping the underlying cause.

`SqlSessionTemplate` uses MyBatis-Spring's exception translator when properly configured. Certain data access errors are translated into Spring's `DataAccessException` types, helping the application handle them uniformly alongside other data access components.

Do not infer that every `RuntimeException` gets translated into a JDBC error type. Business exceptions raised by application code retain their own meaning.

When writing services, handle exceptions according to the contract of the data access layer in use. Do not rely on unwrapping a fixed cause chain if the integration mechanism may have translated the exception at the boundary.

Catching and swallowing an exception can also prevent a transaction from ending as expected. Consider both rollback-only state and transaction rules, not merely the presence of `@Transactional`.

## 10. Local cache, session scope, and multiple calls

The local cache belongs to the actual session. With a raw session, the caller sees that scope directly: reads within the same session can use the local cache per configuration.

With a template:

| Context | What to expect |
| --- | --- |
| Multiple calls within the same matching transaction | Can share the session bound to that transaction |
| Calls without a shared transaction | Typically separate session scopes per call |
| Two concurrent requests | Do not share a local cache just because they share the template bean |
| Multiple factories | Sessions and local caches belong to their respective factories and scopes |

The template is not a global result cache. Second-level cache has its own mechanism and configuration; it cannot be deduced merely from whether the session is raw or template-coordinated.

If read results appear stale, inspect the SQL actually sent, local cache, second-level cache, and transaction isolation. Do not assume replacing `DefaultSqlSession` with `SqlSessionTemplate` automatically solves every consistency issue.

## 11. Cursor and lazy loading still require resource scope

A mapper returning `Cursor<T>` may not have finished reading all results when the Java method returns. If the session is released before the caller iterates the cursor, resources may already be closed.

In a Spring application, consume the cursor while the appropriate transaction and session scope remain active. Simply putting `@Transactional` on a method returning a cursor and iterating outside it does not guarantee correctness, because the method's transaction may already have ended when the caller starts iterating.

A suitable boundary pattern is having the transactional method iterate and process data before returning. With lazy loading as well, understand when child data is loaded and whether the caller is still within an allowed scope.

Template resource management spares the application from manual closing, but it does not extend resources indefinitely for objects returned outward.

## 12. ExecutorType and batch when using a template

You can create a template with a specific executor type:

```java
SqlSessionTemplate batchTemplate = new SqlSessionTemplate(
        sqlSessionFactory, ExecutorType.BATCH);
```

Within a transaction that already has a session bound to a factory, do not arbitrarily switch executor types between calls. MyBatis-Spring checks consistency of the bound session and can reject changing executor type mid-scope.

If business logic needs batching, design a consistent scope for using that executor. When separate units of work are needed, choose meaningful transaction boundaries rather than simply creating another template bean to bypass errors.

Batch mode retains MyBatis's batch characteristics:

- Write calls may only queue statements.
- Immediate counts are not final execution results.
- Errors can surface at flush or commit time.
- `flushStatements()` does not mean committing the transaction.

The template can expose flush APIs to handle batching by design; that does not grant permission to call `commit()` or `rollback()` manually on the template.

## 13. Asynchronous threads do not automatically carry transactions

With Spring's standard imperative transaction model, transaction context is bound to the executing thread. Sharing a `SqlSessionTemplate` inside a `CompletableFuture` or another background task does not automatically make that task join the calling thread's transaction.

The template can still be called safely per its shared contract, but it will obtain a session according to the running thread's context. If background work needs its own transaction, place an appropriate transaction boundary on that work.

Do not pass a raw session or a mapper bound to a raw session to another thread to try to preserve a transaction. That is unsafe session-state sharing, not a transaction propagation mechanism.

## 14. Testing must verify behavior, not just class types

| Scenario | What to verify |
| --- | --- |
| Raw JDBC session writes then commits | Data is published after commit |
| Raw JDBC session encounters error | Rollback and proper resource release |
| Template inside `@Transactional` | Multiple mapper calls belong to the expected unit of work |
| Second write fails | First write is not persisted outside the contract |
| Template without an enclosing transaction | Do not assume two calls roll back together |
| Mapper injected into singleton service | Does not retain a fixed raw session across all requests |
| Batch template | Consistent executor and errors handled at flush/commit |
| Cursor | Data consumed before the required session is released |
| Work on another thread | Has its own transaction boundary or clear coordination design |

To test commit or rollback, observe data from an appropriately scoped connection or transaction. Automated tests wrapped in a test framework's transaction can mask the fact that the actual service does not create a transaction as intended; choose test configuration that reflects the question under test.

With pools, track borrowed and returned handles, not just open physical connection counts. A pool keeping physical connections after a session ends is normal reuse behavior.

## 15. Choosing according to the management environment

| Environment | Typical suitable approach |
| --- | --- |
| Plain MyBatis program or CLI tool | Open raw session in a short scope, complete transaction manually, and close |
| MyBatis-Spring application | Managed mappers or `SqlSessionTemplate` |
| Spring service with multiple statements | Transaction at service layer, mappers participate via integration |
| Batch job | Choose executor and clear transaction per the mechanism in use |
| Special integration with external coordinator | Design transaction factory and ownership upfront, test full lifecycle |

You do not need to replace every session API call with Mapper interfaces to get Spring transactions; the template also supports direct statement operations. What must stay consistent is who owns the session and transaction.

## 16. Key takeaways

`DefaultSqlSession` is a concrete stateful session and is not shared across multiple threads. `SqlSessionTemplate` is MyBatis-Spring's coordinator class, which can be shared to acquire sessions suited to the current context.

With a raw session, the caller manages resource scope according to the transaction factory in use. With a template, let Spring and MyBatis-Spring manage commit, rollback, and session closing. `@Transactional` boundaries, DataSource/factory configuration, and proxy invocation decide whether statements belong to the same unit of work.