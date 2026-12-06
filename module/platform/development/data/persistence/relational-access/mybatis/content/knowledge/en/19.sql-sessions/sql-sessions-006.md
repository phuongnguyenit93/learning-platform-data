# Obtaining a Mapper Tied to the SqlSession Lifecycle

`SqlSession.getMapper` returns a proxy implementing the Mapper interface. The proxy uses the provided `SqlSession` to execute statements corresponding to the Java methods. Therefore, in plain MyBatis, a Mapper obtained from a session should only be used while that session remains open and owned by the current task.

When integrating MyBatis-Spring, Mapper beans typically work through `SqlSessionTemplate`, a class that manages sessions according to Spring transactions. An injected Mapper can outlive any single database session. Distinguish these two ownership models to avoid using a Mapper after closing its session, sharing a session across threads, or accidentally splitting one business operation into multiple independent transactions.

## 1. Three objects with different lifecycles

| Object | Role | Typical scope |
|---|---|---|
| `SqlSessionFactory` | Creates sessions from the initialized configuration | Long-lived in the application for a configuration/datasource |
| Plain `SqlSession` | Executes statements, manages executor, local cache, and transactions | A short work scope, not shared arbitrarily |
| Mapper from a plain session | Proxy delegating methods to operations on the issuing session | Must not exceed the owning session's lifecycle |

Basic flow:

```text
SqlSessionFactory
    -> openSession()
        -> SqlSession
            -> getMapper(UserMapper.class)
                -> Mapper proxy
                    -> statements run through that session
```

Obtaining a Mapper does not mean obtaining an independent object that can reopen connections whenever needed. In [MyBatis's MapperProxy](https://mybatis.org/mybatis-3/xref/org/apache/ibatis/binding/MapperProxy.html), the proxy holds a reference to the `SqlSession` used to create it.

Obtaining the proxy also does not mean a query runs immediately. Statements are executed when the corresponding Mapper method is called; when the connection is acquired also depends on the session, executor, and transaction mechanism in use.

## 2. Preparing a Mapper with a clear contract

Assume table `app_user` has columns `tenant_id`, `id`, and `email`. The tenant/id pair identifies the record to read or update.

Minimal result model:

```java
package com.example.users;

public class User {
    private Long id;
    private String email;

    public User() {}

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }
    public String getEmail() { return email; }
    public void setEmail(String email) { this.email = email; }
}
```

Mapper:

```java
package com.example.users;

import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;
import org.apache.ibatis.annotations.Update;

public interface UserMapper {
    @Select({
        "SELECT id, email FROM app_user",
        "WHERE tenant_id = #{tenantId} AND id = #{userId}"
    })
    User findById(@Param("tenantId") long tenantId,
                  @Param("userId") long userId);

    @Update({
        "UPDATE app_user SET email = #{email,jdbcType=VARCHAR}",
        "WHERE tenant_id = #{tenantId} AND id = #{userId}"
    })
    int changeEmail(@Param("tenantId") long tenantId,
                    @Param("userId") long userId,
                    @Param("email") String email);
}
```

Before obtaining the Mapper, the interface and statements must be registered in the configuration. With plain Java configuration, registration can look like:

```java
configuration.addMapper(UserMapper.class);
```

If using XML, the namespace and statement IDs must match the Mapper/methods and the XML must be loaded properly. `getMapper` does not generate missing SQL from method names as a query-derivation mechanism.

## 3. Proper usage with plain MyBatis

```java
import org.apache.ibatis.session.SqlSession;

try (SqlSession session = sqlSessionFactory.openSession()) {
    UserMapper mapper = session.getMapper(UserMapper.class);
    User user = mapper.findById(10L, 100L);
    // Process the result within the current work scope.
}
```

`try-with-resources` closes the session when exiting the block, even if the Mapper call raises an error. The Mapper has no separate close operation to call; the object owning the resource is the session.

A plain repository can hold the factory and create a session in each read method:

```java
package com.example.users;

import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;

public class UserReader {
    private final SqlSessionFactory sqlSessionFactory;

    public UserReader(SqlSessionFactory sqlSessionFactory) {
        this.sqlSessionFactory = sqlSessionFactory;
    }

    public User findById(long tenantId, long userId) {
        try (SqlSession session = sqlSessionFactory.openSession()) {
            UserMapper mapper = session.getMapper(UserMapper.class);
            return mapper.findById(tenantId, userId);
        }
    }
}
```

Here, the class holds the session-creating configuration, not a session or raw Mapper kept forever for every call. A `User` object with all scalar properties loaded can be returned after the session closes.

Obtaining a Mapper inside a session is also covered in the [MyBatis getting started guide](https://mybatis.org/mybatis-3/getting-started.html#acquiring-a-sqlsession-from-sqlsessionfactory).

## 4. Do not return a raw Mapper outside the session block

This is a lifecycle bug:

```java
public UserMapper createMapper() {
    try (SqlSession session = sqlSessionFactory.openSession()) {
        return session.getMapper(UserMapper.class);
    }
}
```

When the method returns, the session is already closed. The returned proxy still references the old session; a subsequent SQL call will not reattach it to a new session and may fail because the executor/session is closed.

A similar mistake is creating the Mapper in a constructor and closing the session:

```java
// Do not use this pattern for a long-lived repository.
try (SqlSession session = sqlSessionFactory.openSession()) {
    this.userMapper = session.getMapper(UserMapper.class);
}
```

Keeping the session open forever just to keep that proxy working is not an appropriate fix either. It extends resources, transactions, and local caches beyond the intended scope of work.

The fixes are:

- Keep the factory, then open a session and obtain the Mapper within the actual work scope.
- Or use a Mapper bean managed by MyBatis-Spring if the application integrates Spring.

Do not look solely at the `UserMapper` type to determine lifecycle. You must know whether the proxy was created from a plain session or from a framework's session manager.

## 5. Multiple Mappers in one session, same transaction scope

One session can provide multiple Mappers:

```java
UserMapper userMapper = session.getMapper(UserMapper.class);
AuditMapper auditMapper = session.getMapper(AuditMapper.class);
```

They are different proxies, but they perform work through the same session. This is useful when an operation needs to update a user and write an audit record in one transaction.

Example audit Mapper, assuming table `user_audit` has the corresponding columns:

```java
package com.example.audit;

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

Register both Mappers in the configuration. With plain MyBatis and a non-auto-commit JDBC transaction, a service can do:

```java
try (SqlSession session = sqlSessionFactory.openSession(false)) {
    try {
        UserMapper users = session.getMapper(UserMapper.class);
        AuditMapper audit = session.getMapper(AuditMapper.class);

        int changed = users.changeEmail(10L, 100L, "new@example.test");
        if (changed != 1) {
            throw new IllegalStateException("Could not update exactly one user");
        }
        audit.recordEmailChange(10L, 100L);

        session.commit();
    } catch (RuntimeException e) {
        session.rollback();
        throw e;
    }
}
```

The example focuses on lifecycle and assumes updates produce changes according to how the project's driver reports row counts. Data rules, authorization, and handling unchanged emails should be completed per business requirements.

`getMapper` does not create a separate transaction per proxy. Commit/rollback belongs to the session and the transaction model managing it. Commit does not automatically close the session; however, keep the session within a clear scope of work rather than reusing it across unrelated tasks.

If two repositories each call `openSession()` and commit separately, they do not automatically form one atomic transaction just because they are called consecutively in the same Java method. When a shared unit of work is needed, share the session/transaction at the coordinating layer or use the framework's transaction mechanism.

## 6. Do not cache a raw Mapper as a singleton

A common mistaken design is:

```text
Application startup
  -> Open one SqlSession
  -> Obtain UserMapper
  -> Store UserMapper in a static field
  -> Every request reuses it
```

The proxy retains the initial session, so every SQL call goes through one execution state. `DefaultSqlSession` is not designed for concurrent use by multiple threads. Consequences can involve transactions, executors, local caches, and resources being closed by the wrong owner.

Do not wrap `synchronized` around a singleton raw Mapper just to keep that design running. Session ownership still spans the wrong scope and forces all tasks to depend on a single resource.

Long-lived and short-lived artifacts must be clearly separated:

```text
Long-lived: factory, initialized configuration, service/repository matching the integration model.
Short-lived: raw session and raw Mappers obtained from the session for a single work scope.
```

The cost of obtaining a Mapper proxy is not a default reason to keep a session open forever. MyBatis has internal metadata management; optimizing by altering resource lifecycles requires evidence and proper design, not assuming proxies must be cached by the application.

## 7. Why can a Spring Mapper bean be injected long-term?

With MyBatis-Spring, the normal flow is:

```text
Service holds Mapper bean
    -> Mapper works through SqlSessionTemplate
        -> Template selects the session matching the current Spring transaction
            -> Session executes SQL
```

`SqlSessionTemplate` can be shared across DAOs/Mappers; it manages usage, commit/rollback, and closing sessions according to transaction configuration. Thus, holding a framework-created Mapper in a service field is normal usage. See the [SqlSessionTemplate documentation](https://mybatis.org/spring/sqlsession.html).

Example service in Spring Boot integrated with MyBatis-Spring and proper Mapper scanning configuration:

```java
package com.example.users;

import com.example.audit.AuditMapper;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class UserService {
    private final UserMapper users;
    private final AuditMapper audit;

    public UserService(UserMapper users, AuditMapper audit) {
        this.users = users;
        this.audit = audit;
    }

    @Transactional
    public void changeEmail(long tenantId, long userId, String email) {
        int changed = users.changeEmail(tenantId, userId, email);
        if (changed != 1) {
            throw new IllegalStateException("Could not update user");
        }
        audit.recordEmailChange(tenantId, userId);
    }
}
```

The example assumes calls go through Spring's transaction proxy, both Mappers participate in the right datasource/transaction manager, and input has been validated per business rules. The service does not call `commit`, `rollback`, or `close` on the Spring-managed session.

Mapper beans are registered via mechanisms like `@MapperScan` or `MapperFactoryBean`; simply writing `@Service` does not make MyBatis automatically create every Mapper interface. Injection is described in [MyBatis-Spring documentation on Mappers](https://mybatis.org/spring/mappers.html).

Do not manually create a raw `DefaultSqlSession` inside a service and assume it joins the same Spring transaction as the injected Mappers. The two resource management paths must be understood and configured consistently.

## 8. Distinguishing cases that look similar on the Java side

| Mapper source | Can be kept long-term in a service? | Who manages the concrete session? |
|---|---|---|
| `rawSession.getMapper(...)` | Not beyond the raw session scope | Code that opens/closes the raw session |
| Mapper bean created by MyBatis-Spring under standard config | Yes | `SqlSessionTemplate` and Spring's transaction mechanism |
| `sqlSessionTemplate.getMapper(...)` | Per template/configuration lifecycle | Template selects and manages the execution session |
| A mocked Mapper in tests | Depends on test | Proves nothing about real sessions |

Two proxies may both implement `UserMapper` yet carry different ownership models. Blanket rules like "Mappers are never thread-safe" or "Mappers are always safe singletons" lack context.

Also distinguish proxy safety from input data objects. A Mapper bean suitable for sharing does not make a mutable DTO concurrently modified by multiple threads safe.

## 9. Do not carry a raw Mapper into an asynchronous task

Scope violation example:

```java
try (SqlSession session = sqlSessionFactory.openSession()) {
    UserMapper mapper = session.getMapper(UserMapper.class);
    executor.submit(() -> mapper.findById(10L, 100L));
}
```

The task may run after the session has already closed. Even if it runs before the block ends, the task can still use the session concurrently with the owning thread.

A read pattern with plain MyBatis is opening the session inside the task itself:

```java
executor.submit(() -> {
    try (SqlSession session = sqlSessionFactory.openSession()) {
        UserMapper mapper = session.getMapper(UserMapper.class);
        return mapper.findById(10L, 100L);
    }
});
```

For write tasks, design commit/rollback in the task itself or use an appropriate transaction mechanism. Only pass the needed data to the task; do not pass a raw session or a proxy bound to the calling thread's session.

In Spring, a transaction bound to the current thread does not automatically propagate to another thread just because the task calls the same Mapper bean. Async tasks need their own transaction boundaries when required. A shareable Mapper proxy does not mean calls across multiple threads share one transaction.

## 10. Returned data and unloaded data have different lifecycles

A `User` with `id` and `email` fully loaded can be used after the reading session closes. That object is Java data, not a Mapper, and does not require keeping the session open just to read existing fields.

However, if the model has lazy relations or an in-progress `Cursor`, the result may still depend on subsequent database access. Do not assume every graph returned from a service is ready for serialization.

Clear control measures:

- Load needed data within the appropriate service/transaction scope.
- Convert into a response DTO containing completed values.
- With a `Cursor`, keep the session lifecycle long enough for consumption and close resources in the right place.

Do not keep a raw Mapper inside a DTO to "load more on demand." That causes the data contract to carry hidden execution resources and lifecycles.

## 11. Configuration errors and lifecycle errors must be diagnosed differently

| Symptom | What to check |
|---|---|
| Mapper type is not known | Interface is not registered in the right Configuration |
| `Invalid bound statement (not found)` | Method has no matching statement or XML was not loaded |
| Executor/session is already closed | Proxy still holds an out-of-scope raw session |
| Data does not commit | Transaction boundaries, auto-commit, session management path |
| Two operations do not rollback together | Were two independent sessions/transactions opened? |
| Unstable behavior under load | Is a raw session or mutable data being shared? |
| Mapper hits the wrong database | Mapper bound to the wrong factory/template/datasource |
| Async tasks fail sporadically | Did the task capture the caller's Mapper/session? |

With multiple datasources, check which factory or template the Mapper is bound to. An interface registered in factory A does not automatically become a Mapper of factory B; having the same Java type does not prove queries run against the right database.

Fixing package scanning will not resolve a Mapper used after its session closed. Conversely, keeping a session open longer will not fix an unregistered statement. Identify the problem layer before changing configuration.

## 12. Verifying lifecycle with real use cases

Scenarios that should appear in integration tests:

| Scenario | What to verify |
|---|---|
| Open session, get Mapper, read, then close | Data is accurate and resources are released |
| Two Mappers in one raw session | Participate in the designed transaction scope |
| Error on the second write of an operation | First operation rolls back per contract |
| A raw Mapper called after close in a test fixture | Lifecycle misuse is caught |
| Multiple calls through a Spring Mapper | Template uses suitable sessions without improperly sharing a raw session |
| Task running on another thread | Task has its own resources and transaction when needed |
| Multiple datasources | Mapper accesses the right data source |
| Results with lazy/Cursor | Unloaded data is not used after losing required resource scope |

Mocking a Mapper does not test these points because it neither holds a session nor participates in a real executor. Tests should observe rollbacks, queries, resource lifecycles, and transaction boundaries matching how the application integrates MyBatis.

The practical principle is placing the Mapper in the exact scope of its session management mechanism: raw Mappers are used with their owning raw session, while Spring Mapper beans go through the framework's template and transactions. When opening, using, and closing ownership are clear, Mapper calls maintain consistent transactional and data-access behavior.