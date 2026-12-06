# Session commit and rollback ownership

A method may hold a `SqlSession` reference, but that does not mean it is permitted to terminate the transaction. The authority to decide commit or rollback must belong to the component that knows the full scope of work and aligns with the transaction mechanism managing the resource.

In plain MyBatis using JDBC transactions, the component that opens the session for a business operation is usually where the transaction outcome is decided. In MyBatis-Spring, that authority belongs to the transaction manager according to Spring's declarative or programmatic boundaries. With `MANAGED` transactions, MyBatis delegates transaction termination to the external management system.

This lesson focuses on **who gets to decide**, so that individual SQL operations can be composed into a business operation without accidentally committing early, rolling back a caller's work, or closing resources prematurely.

## 1. Distinguishing resource usage from transaction termination

There are three related but distinct responsibilities:

| Responsibility | Question to answer |
|---|---|
| SQL execution | Which component calls the Mapper and handles statement results? |
| Transaction termination | Which component decides whether the entire work is accepted or canceled? |
| Resource closing | Which component opens/provides the session and is responsible for closing/returning the resource? |

A repository may only execute SQL and return row counts. The service coordinating two repositories has sufficient context to accept both changes. When managed by a framework, the service declares the business boundary while the transaction manager performs commit/rollback.

A useful rule: one physical transaction needs one clear outcome-management mechanism. Participating components do not unilaterally terminate the shared transaction simply because their own operation succeeded.

## 2. Identifying ownership by integration model

| Model | Who decides commit/rollback? | How session is used |
|---|---|---|
| Plain MyBatis, JDBC transaction, non-auto-commit | Component opening the session for the unit of work | Explicitly commit/roll back and ensure close |
| Plain MyBatis with auto-commit | JDBC/database accepts each statement under that mode | Cannot roll back parts already auto-committed |
| MyBatis `MANAGED` transaction | External container/transaction management system | Follow external resource lifecycle and configuration |
| MyBatis-Spring inside a Spring transaction | Spring transaction manager | Mapper/template joins the transaction; do not commit manually |
| MyBatis-Spring outside a Spring transaction | Integration mechanism auto-completes each data call | Do not assume multiple calls form one shared transaction |

The Java type `SqlSession` is not enough to identify ownership: a raw session and a `SqlSessionTemplate` can both appear under that interface while having different management behavior.

MyBatis provides different transaction factories; see [transactionManager configuration](https://mybatis.org/mybatis-3/configuration.html#environments).

## 3. Plain MyBatis: the service opening the session owns the final decision

Suppose changing a user's email and recording an audit must succeed together. Two statements are provided by registered Mappers:

```java
package com.example.users;

import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Update;

public interface UserMapper {
    @Update({
        "UPDATE app_user",
        "SET email = #{email,jdbcType=VARCHAR}, version = version + 1",
        "WHERE tenant_id = #{tenantId} AND id = #{userId}"
    })
    int changeEmail(@Param("tenantId") long tenantId,
                    @Param("userId") long userId,
                    @Param("email") String email);
}
```

```java
package com.example.users;

import org.apache.ibatis.annotations.Insert;
import org.apache.ibatis.annotations.Param;

public interface AuditMapper {
    @Insert({
        "INSERT INTO user_audit (tenant_id, user_id, event_type)",
        "VALUES (#{tenantId}, #{userId}, 'EMAIL_CHANGED')"
    })
    int recordEmailChange(@Param("tenantId") long tenantId,
                          @Param("userId") long userId);
}
```

The example assumes tables have corresponding columns, the tenant/id pair identifies one user, `version` is non-null, and the tables support transactions. Email format rules, authorization, and business constraints must be checked by the application.

Component owning the session:

```java
package com.example.users;

import org.apache.ibatis.session.ExecutorType;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;

public class UserChangeService {
    private final SqlSessionFactory sqlSessionFactory;

    public UserChangeService(SqlSessionFactory sqlSessionFactory) {
        this.sqlSessionFactory = sqlSessionFactory;
    }

    public void changeEmail(long tenantId, long userId, String email) {
        if (tenantId <= 0 || userId <= 0
                || email == null || email.trim().isEmpty()) {
            throw new IllegalArgumentException("Invalid request");
        }

        try (SqlSession session =
                     sqlSessionFactory.openSession(ExecutorType.SIMPLE, false)) {
            try {
                UserMapper users = session.getMapper(UserMapper.class);
                AuditMapper audit = session.getMapper(AuditMapper.class);

                changeWithinUnitOfWork(users, audit, tenantId, userId, email);
                session.commit();
            } catch (RuntimeException | Error failure) {
                try {
                    session.rollback();
                } catch (RuntimeException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }

    private void changeWithinUnitOfWork(UserMapper users, AuditMapper audit,
                                       long tenantId, long userId, String email) {
        if (users.changeEmail(tenantId, userId, email) != 1) {
            throw new IllegalStateException("Failed to update exactly one user");
        }
        if (audit.recordEmailChange(tenantId, userId) != 1) {
            throw new IllegalStateException("Failed to record audit");
        }
    }
}
```

`changeWithinUnitOfWork` executes two operations and reports results by completing or throwing an error. It does not commit on its own. The outer method knows the full unit of work, so it holds the final decision and the session lifecycle.

The `SIMPLE` executor is used in the example so that row counts returned immediately from Mappers follow regular execution semantics. If switching to batch, a result-checking step must be designed at the appropriate flush point.

## 4. A helper receiving a session has no implicit right to close or terminate it

A helper may receive a session provided by the caller:

```java
public int updateEmail(SqlSession session,
                       long tenantId, long userId, String email) {
    UserMapper mapper = session.getMapper(UserMapper.class);
    return mapper.changeEmail(tenantId, userId, email);
}
```

The proper contract of this helper is:

```text
Receive a resource managed by the caller.
Execute the assigned operation.
Return the result or propagate the error.
Do not commit, roll back, or close the caller's session.
```

Incorrect pattern:

```java
public int updateEmail(SqlSession session,
                       long tenantId, long userId, String email) {
    int rows = session.getMapper(UserMapper.class)
            .changeEmail(tenantId, userId, email);
    session.commit(); // Terminates the caller's prior work as well.
    return rows;
}
```

If the service already made another change in the same session before calling the helper, committing here may accept that change too. The helper does not commit only "its own statement."

Rollback has a similar scope: it can cancel all uncommitted changes in the shared transaction, not only the part created by the helper. If a component detects that the business operation cannot proceed, the clear coordination approach is to throw an error or failure signal so the owner decides per contract.

An API can be designed to be granted transaction management authority, but that authority must be explicit. Never infer authority merely because a parameter has type `SqlSession`.

## 5. Independence in source code does not mean independence in transactions

There are two opposite architectural mistakes:

### Child component commits the shared transaction

```text
Service: change A
  -> Repository: change B then commit
Service: change C fails
  -> rollback cannot undo already-committed A/B
```

### Child component unintentionally opens its own transaction

```text
Service wants A and B atomic
  -> Repository A opens session A, writes and commits
  -> Repository B opens session B, fails
```

In the second scenario, there is no shared transaction merely because both repositories are called from the same method. Two sessions can use two connections and have two independent transaction outcomes.

If the operation requires atomicity, the service must coordinate within the same transaction mechanism. If an operation intentionally has an independent part—such as a log designed to persist even if the main work fails—that is a separate decision that must be declared and verified, not a hidden commit inside a DAO.

## 6. JDBC and MANAGED transactions have different ownership

With plain MyBatis configuration:

```xml
<transactionManager type="JDBC"/>
```

MyBatis uses the JDBC connection's transaction operations according to the appropriate mode. In the `JdbcTransaction` implementation, commit/rollback relies on the connection and auto-commit state; see [JdbcTransaction source](https://mybatis.org/mybatis-3/xref/org/apache/ibatis/transaction/jdbc/JdbcTransaction.html).

With:

```xml
<transactionManager type="MANAGED"/>
```

MyBatis does not commit or roll back the connection itself; an external management system owns the transaction lifecycle. Do not call `session.commit()` and conclude that the container transaction has been accepted.

Connection closing authority is another option. `MANAGED` by default may close the connection; configuring `closeConnection=false` is used when the container contract requires not doing so. See [ManagedTransaction](https://mybatis.org/mybatis-3/xref/org/apache/ibatis/transaction/managed/ManagedTransaction.html).

This shows that "not owning commit" does not automatically imply every detail of close. You must examine the actual transaction factory and integration contract.

If the application passes an existing `Connection` to `openSession(connection)`, you should likewise not assume the session will neither commit nor close that connection. Behavior still depends on the transaction factory wrapping the connection. Clearly determine who provides the resource, who completes the transaction, and who is allowed to close the resource before mixing direct JDBC with MyBatis.

## 7. Spring owns transaction outcomes via the transaction manager

In MyBatis-Spring, Mapper beans usually go through `SqlSessionTemplate`. The service declares the business boundary; the transaction manager completes the transaction per configuration.

```java
package com.example.users;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class SpringUserChangeService {
    private final UserMapper users;
    private final AuditMapper audit;

    public SpringUserChangeService(UserMapper users, AuditMapper audit) {
        this.users = users;
        this.audit = audit;
    }

    @Transactional
    public void changeEmail(long tenantId, long userId, String email) {
        if (tenantId <= 0 || userId <= 0
                || email == null || email.trim().isEmpty()) {
            throw new IllegalArgumentException("Invalid request");
        }
        if (users.changeEmail(tenantId, userId, email) != 1) {
            throw new IllegalStateException("Failed to update user");
        }
        if (audit.recordEmailChange(tenantId, userId) != 1) {
            throw new IllegalStateException("Failed to record audit");
        }
    }
}
```

The example assumes the call passes through a Spring transaction proxy, Mappers are configured with the proper datasource/factory, and the executor contract matches row-count checking.

There is no `session.commit()` in the service. Spring decides when the transaction actually finishes. If the method joins a transaction opened by the caller, returning from the method does not necessarily coincide with the database commit.

MyBatis-Spring forbids manually calling `commit`, `rollback`, or `close` on a Spring-managed session; those operations throw `UnsupportedOperationException`. Outside a Spring transaction, data calls through the integration are automatically committed by its mechanism, so multiple consecutive calls do not automatically form an atomic operation. See [MyBatis-Spring transaction documentation](https://mybatis.org/spring/transactions.html).

Do not grab the connection from a managed resource and call `connection.commit()` to bypass that rule. It breaks coordination among the transaction manager, session, cache, and co-participating components.

## 8. If programmatic management is needed in Spring, use Spring's tools

There are use cases requiring transaction boundaries chosen in code rather than via annotations. In the Spring model, use `TransactionTemplate` or the corresponding transaction manager API, rather than falling back to a raw session to commit manually.

Conceptual example with injected Mappers:

```java
transactionTemplate.execute(status -> {
    if (users.changeEmail(tenantId, userId, email) != 1) {
        throw new IllegalStateException("Failed to update user");
    }
    audit.recordEmailChange(tenantId, userId);
    return null;
});
```

`transactionTemplate` is configured with the transaction manager matching the Mappers. The callback performs the work; the template together with the manager is responsible for completing the transaction according to the chosen propagation and rules.

Annotations and templates are two ways of declaring boundaries in the same management model. There is no need to call `SqlSession.commit()` at the end of the callback.

If a component participating in a transaction detects a failure but must catch the exception, it needs to propagate the rollback signal through the manager mechanism, such as setting rollback-only when appropriate. Do not mask an error by returning normally and hoping the outside automatically knows the work must be canceled.

## 9. Error rules are part of the ownership contract

The owner needs to know what counts as success. A statement returning `0` rows does not necessarily throw an exception, yet can cause the business operation to fail. The service must check that condition instead of committing merely when "there is no SQLException."

Conversely, catching every error and returning a default value can trick the owner into thinking the work succeeded. With Spring, rollback rules also depend on exception types and configuration. Checked exceptions do not by default share the same behavior as runtime exceptions in standard default configurations.

When multiple methods participate in one Spring transaction, an inner part may already mark it rollback-only. Catching the error and continuing does not clear that state; the outer part may still be unable to commit as expected. Design failure signals and transaction boundaries so that the final outcome is predictable.

If rollback or close also raises an error, preserving the original cause aids proper diagnosis. However, a failed rollback does not prove whether the preceding transaction was committed or aborted; state must be reconciled against the actual environment and error type.

## 10. Commit(true), flush, and close do not transfer ownership

APIs that appear able to "force" an outcome actually serve different roles:

| Operation | Role | What it cannot do |
|---|---|---|
| `commit(true)` | Requests transaction handling when change tracking needs forcing | Bypass an external manager or revoke auto-commit |
| `rollback(true)` | Forces rollback handling in supported models | Undo an already-committed transaction |
| `flushStatements()` | Executes/flushes batch and returns results | Become the decision to accept the overall transaction |
| `close()` | Ends session/resource usage rights | Substitute for an intentional successful commit |
| `clearCache()` | Clears local cache per API | Commit or roll back data |

If using direct JDBC via connection, MyBatis may not recognize changes the same way as Mapper calls. That may relate to the force overloads, but it does not mean any arbitrary helper is allowed to force-commit the caller's resource.

With batch, a component permitted to flush to inspect results is still not necessarily the commit owner. One step may need to know statements executed successfully while the entire business operation still has to wait for other steps before being accepted.

## 11. Ownership must also be clear across threads or datasources

A raw `SqlSession` is not an object to be shared across multiple threads. Passing a Mapper/session to another task does not allow that task to safely join the calling thread's transaction.

In Spring, a thread-bound transaction does not automatically propagate to an asynchronous task. The task needs its own boundary or an orchestration architecture designed for that requirement. Do not take the fact that the task can call the same Mapper bean as proof it belongs to the same transaction.

Similarly, two `SqlSessionFactory` instances for two datasources do not automatically share an atomic transaction. You must know which transaction manager manages which datasource and whether an appropriate coordination mechanism exists.

If intentionally splitting an import into independent chunks, the owner of each chunk must be clear and reporting must reflect which chunks committed. Rolling back a later chunk does not undo earlier completed chunks.

## 12. Document ownership in API contracts and code reviews

An API receiving a session or connection should state clearly:

```text
Who provides the resource?
Does the method only execute SQL or open a unit of work?
Does it commit/roll back/close?
Are failures reported via exceptions or return values?
Does it participate in an external transaction?
```

This can be expressed through code structure rather than a long document: a helper accepts only Mappers to execute operations; a service opens a raw session in a clear block; or a Spring service uses injected Mappers with declarative transaction boundaries.

Signs to inspect during review:

- A DAO adds `commit` after a statement despite being called from multiple business operations.
- A helper wraps a caller-provided session in `try-with-resources` and closes it.
- A `@Transactional` service opens a raw session and commits independently.
- A repository opens its own transaction when its name/contract does not indicate that.
- A call is offloaded to another thread while keeping a proxy from a raw session.

Not every `openSession` in a repository is wrong: a standalone method can be designed to own its entire work. The point is that this contract must match how upper layers compose the method.

## 13. Verifying ownership through data behavior

Useful verification cases:

| Scenario | Expected behavior |
|---|---|
| Two statements succeed together | Visible as committed only after the boundary decided by the owner |
| Second statement fails | No unintended committed first part remains |
| Helper called within transaction having prior changes | Helper does not commit/roll back the caller's work |
| Helper receives session still needed by caller | Does not close the passed-in session |
| Spring service joins outer transaction | Does not prematurely accept data when inner method returns |
| Call outside Spring transaction | Understand auto-commit mechanism; do not assume multi-step atomicity |
| MANAGED transaction | External container/manager decides final outcome |
| Batch flushed then business operation fails | Flush is not treated as commit |
| Two datasources or cross-thread task | Do not assume a shared transaction |

Verify data using an independent session/connection after the transaction completes. Re-reading in the same session may see uncommitted data or cached data, which is insufficient to prove ownership was enforced properly.

Mocking Mappers does not reproduce premature commits in a repository or resources closed in the wrong place. Integration testing is needed with the application's actual transaction factory, transaction manager, and datasource.

Commit/rollback authority should belong to a clearly defined work-management boundary, not every place capable of invoking SQL. Only when participating components execute their assigned piece and report results clearly can MyBatis coordinate multiple Mappers in a consistent transaction without unintended session-termination decisions.