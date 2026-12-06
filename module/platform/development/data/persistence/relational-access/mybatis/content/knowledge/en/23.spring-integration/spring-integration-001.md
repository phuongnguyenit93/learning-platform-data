# The Role of MyBatis-Spring in an Application

MyBatis-Spring is an integration layer that enables MyBatis to work with Spring's resource management, dependency injection, and transaction mechanisms. It allows business code to invoke a Mapper injected as a bean, while the infrastructure selects a `SqlSession`, uses the appropriate connection, and releases resources according to the transaction lifecycle.

MyBatis remains responsible for executing developer-written SQL, binding parameters, and mapping results to Java objects. MyBatis-Spring connects that mechanism with Spring so the application does not have to manually orchestrate sessions and connections in every business method.

## 1. Problems When Using MyBatis Directly in a Spring Application

With plain MyBatis, calling code typically opens a session and manages transactions manually:

```java
try (SqlSession session = sqlSessionFactory.openSession()) {
    AccountMapper mapper = session.getMapper(AccountMapper.class);

    mapper.debit(fromId, amount);
    mapper.credit(toId, amount);

    session.commit();
}
```

Complete code must also handle errors and perform appropriate rollbacks. This approach can make sense in a small Java program that orchestrates a single unit of work on its own, but it causes difficulties if each repository in a Spring application opens its own session.

For example, suppose a service calls two repositories, each opening a session and committing on its own. If the first repository succeeds but the second fails, placing `@Transactional` on the service does not automatically guarantee that the two transactions created separately by the repositories have become one shared transaction.

The problem to solve is making data operations belonging to the same business unit participate properly in a Spring-managed transaction, while avoiding repetitive session open/close and resource-handling code.

## 2. What Does MyBatis-Spring Provide?

| Need | Integration Component | Effect on Application Code |
|---|---|---|
| Create factory from Spring configuration | `SqlSessionFactoryBean` | Factory uses data source, Mappers, and settings declared in Spring |
| Use sessions safely across multiple calls | `SqlSessionTemplate` | Selects sessions according to transaction context and manages session lifecycle |
| Register Mapper interfaces in the container | `MapperFactoryBean`, `@MapperScan` | Injects Mappers directly into services |
| Participate in Spring transactions | MyBatis-Spring transaction integration mechanism | Eligible calls can share the connection and session bound to the transaction |
| Unify data access error handling | Exception translation mechanism | Many data access errors are represented using Spring's `DataAccessException` hierarchy |

These are parts of the same execution path:

```text
Spring Service
    |
    +-- Injected Mapper proxy
            |
            +-- SqlSessionTemplate
                    |
                    +-- SqlSession matching the current transaction
                            |
                            +-- Executor / JDBC
                                    |
                                    +-- connection from DataSource
```

If an active Spring transaction exists and resources are configured properly, the session and connection can be bound to that transaction. Without an enclosing transaction, the template still performs resource management for the call, but it does not create a shared business transaction across multiple independent calls.

## 3. Responsibility Boundaries Across the Three Layers

### 3.1. MyBatis

MyBatis performs tasks tied to querying and mapping:

- Locates the mapped statement based on the Mapper and invoked method.
- Builds dynamic SQL, binds parameters, and uses `TypeHandler`.
- Executes statements and maps results via `resultType` or `resultMap`.
- Manages Executor, batch, and cache mechanisms according to MyBatis configuration.

### 3.2. Spring

Spring provides the bean container, dependency injection, and transaction infrastructure. In a typical declarative transaction flow, a transaction proxy wraps the service method and decides whether to commit or roll back based on execution outcome and configured rules.

### 3.3. MyBatis-Spring

MyBatis-Spring brings these two mechanisms into the same lifecycle. It does not generate business SQL on behalf of a Mapper, nor does it decide which operations belong in a transaction. Application developers must still choose appropriate service boundaries and transaction managers.

For example, having MyBatis-Spring on the classpath does not automatically make every Java method `@Transactional`. Likewise, adding `@Transactional` does not fix a configuration where the Mapper and the transaction manager use two different data sources.

## 4. Core Beans and How They Connect

A typical configuration has the following relationships:

```text
DataSource
    +-- SqlSessionFactoryBean --> SqlSessionFactory
    |                                |
    |                                +-- SqlSessionTemplate
    |                                        |
    |                                        +-- Mapper proxy
    |
    +-- transaction manager
```

### 4.1. SqlSessionFactoryBean

This is a Spring `FactoryBean` used to build a `SqlSessionFactory`. It accepts a `DataSource`, Mapper XML resources, and the required MyBatis settings.

`SqlSessionFactoryBean` is the component that builds the factory; the factory it produces is the object used to open MyBatis sessions. The two names look similar, but they do not have the same role.

### 4.2. SqlSessionTemplate

`SqlSessionTemplate` implements the `SqlSession` API and is a component that can be shared across a Spring application. It coordinates the actual session for each call based on the transaction context.

You should not assume that a singleton template holds a single `SqlSession` directly shared across all threads. A `SqlSession` used directly is not safe to share arbitrarily across threads; the template handles selecting and managing the appropriate session behind the scenes.

Application code usually does not need to inject the template if it only operates through Mappers. The Mapper proxy already uses this mechanism to execute calls.

### 4.3. MapperFactoryBean and Mapper Scan

A Mapper interface has no hand-written implementation class, yet it can still be registered as a bean thanks to `MapperFactoryBean`. `@MapperScan` helps register an entire group of interfaces within a package.

As a result, a service can use constructor injection:

```java
public AccountService(AccountMapper accountMapper) {
    this.accountMapper = accountMapper;
}
```

Successful injection alone does not prove that SQL statements have been loaded correctly. The namespace, statement IDs, and Mapper XML locations must still match the MyBatis configuration.

## 5. Java Configuration Example with Spring

Assume the application already has a `DataSource` bean and compatible versions of MyBatis, MyBatis-Spring, Spring JDBC, and Spring infrastructure. The configuration below illustrates how to wire the components and contains no environment-specific connection details.

```java
package example.config;

import javax.sql.DataSource;

import org.apache.ibatis.session.SqlSessionFactory;
import org.mybatis.spring.SqlSessionFactoryBean;
import org.mybatis.spring.SqlSessionTemplate;
import org.mybatis.spring.annotation.MapperScan;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.support.PathMatchingResourcePatternResolver;
import org.springframework.jdbc.datasource.DataSourceTransactionManager;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.annotation.EnableTransactionManagement;

@Configuration
@EnableTransactionManagement
@MapperScan(
        basePackages = "example.persistence",
        sqlSessionTemplateRef = "sqlSessionTemplate"
)
public class PersistenceConfig {

    @Bean
    public SqlSessionFactory sqlSessionFactory(DataSource dataSource)
            throws Exception {
        SqlSessionFactoryBean factoryBean = new SqlSessionFactoryBean();
        factoryBean.setDataSource(dataSource);
        factoryBean.setMapperLocations(
                new PathMatchingResourcePatternResolver()
                        .getResources("classpath*:mapper/**/*.xml")
        );
        return factoryBean.getObject();
    }

    @Bean
    public SqlSessionTemplate sqlSessionTemplate(
            SqlSessionFactory sqlSessionFactory) {
        return new SqlSessionTemplate(sqlSessionFactory);
    }

    @Bean
    public PlatformTransactionManager transactionManager(
            DataSource dataSource) {
        return new DataSourceTransactionManager(dataSource);
    }
}
```

The key point of the example is that both the factory and the transaction manager receive the same `DataSource`. In an application with multiple data sources, beans must be selected explicitly by name or qualifier instead of leaving the configuration ambiguous.

`SqlSessionFactoryBean` uses a transaction integration mechanism compatible with Spring by default. Do not replace it with a standalone transaction strategy and still expect `@Transactional` to coordinate work the same way as the integrated configuration.

The example above uses explicit bean declarations to make the relationships clear. With a Spring Boot starter, many corresponding beans can be auto-configured; these two styles are not a requirement to duplicate every declaration in the same application.

## 6. Mapper and Transactional Service Example

### 6.1. Mapper Describes Only Data Operations

```java
package example.persistence;

import java.math.BigDecimal;
import org.apache.ibatis.annotations.Param;

public interface AccountMapper {
    int debit(@Param("id") long id,
              @Param("amount") BigDecimal amount);

    int credit(@Param("id") long id,
               @Param("amount") BigDecimal amount);
}
```

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE mapper
        PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
        "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.persistence.AccountMapper">

    <update id="debit">
        UPDATE account
        SET balance = balance - #{amount}
        WHERE id = #{id}
          AND balance &gt;= #{amount}
    </update>

    <update id="credit">
        UPDATE account
        SET balance = balance + #{amount}
        WHERE id = #{id}
    </update>

</mapper>
```

The balance check condition is written directly in the write SQL. MyBatis-Spring does not add this condition on the developer's behalf; it ensures that the write operations participate properly in the declared transaction.

### 6.2. Service Defines the Business Unit

```java
package example.service;

import java.math.BigDecimal;

import example.persistence.AccountMapper;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class AccountService {
    private final AccountMapper accountMapper;

    public AccountService(AccountMapper accountMapper) {
        this.accountMapper = accountMapper;
    }

    @Transactional
    public void transfer(long fromId, long toId, BigDecimal amount) {
        if (amount == null || amount.signum() <= 0) {
            throw new IllegalArgumentException("Amount must be greater than 0");
        }
        if (fromId == toId) {
            throw new IllegalArgumentException("Source and target accounts must be different");
        }

        if (accountMapper.debit(fromId, amount) != 1) {
            throw new IllegalStateException(
                    "Unable to debit from source account");
        }

        if (accountMapper.credit(toId, amount) != 1) {
            throw new IllegalStateException(
                    "Unable to credit target account");
        }
    }
}
```

Assuming the method is invoked through the Spring proxy and both statements use the same transaction resource:

```text
Begin Spring transaction
    |
    +-- debit --> uses session/connection bound to the transaction
    |
    +-- credit --> participates in the same transaction
    |
    +-- both succeed --> commit
    |
    +-- error triggers rollback --> discards uncommitted changes
```

If debit succeeds but credit updates no rows, the service throws `IllegalStateException`. Because this is a runtime exception, under default rules the Spring transaction rolls back.

This example illustrates transaction boundaries, not the complete design of a money transfer system. Monetary contracts, concurrency control, and database constraints must still be designed by the application according to requirements.

## 7. What Happens Without @Transactional?

Mappers can still execute through `SqlSessionTemplate` when no enclosing Spring transaction is present. The template still manages the session and resources for that call; operations outside a Spring transaction are completed according to the template's mechanism.

However, two independent calls do not automatically become a single shared business transaction:

```java
public void transferWithoutTransaction(...) {
    accountMapper.debit(...);
    accountMapper.credit(...);
}
```

If the first write has already completed and the second write fails, you cannot rely solely on MyBatis-Spring to undo the first write. The transaction boundary must be placed at the service level enclosing both operations.

Therefore, "having Spring integration" and "the business unit running in a single transaction" are two separate things to verify.

## 8. Exception Translation Reduces Service Coupling to JDBC

MyBatis-Spring provides a mechanism to translate many data access errors into Spring's `DataAccessException` hierarchy. For example, constraint violations or SQL access errors can be presented using exception types familiar in the Spring ecosystem.

This helps repositories using different data access technologies represent errors more consistently. The exact level of classification also depends on the underlying error, the driver, and the information received by the exception translator.

Do not catch every exception, only log it, and return normally:

```java
try {
    accountMapper.credit(toId, amount);
} catch (RuntimeException ex) {
    // If the error is swallowed and execution continues, the transaction proxy may not see a failure.
}
```

When an error should cause the entire business unit to fail, propagate the error outward or mark the transaction for rollback according to the appropriate policy. Exception translation does not replace business decisions about which errors require rollback.

## 9. Things Integration Does Not Automatically Solve

### 9.1. Self-Invocation and Transaction Proxies

In the standard Spring proxy mechanism, a method inside the same object directly calling another method annotated with `@Transactional` does not pass through the outer proxy the way a call from another bean does.

If a transaction is expected to be created on the internally called method, review the bean boundaries and call path. Do not conclude that a transaction is active solely because the annotation is present in source code.

### 9.2. Checked Exceptions and Rollback Rules

Spring's default rollback rules do not treat every checked exception the same way as a runtime exception. When business logic uses checked exceptions to signal failures that require rollback, configure the appropriate rule, such as `rollbackFor` for the specific exception type.

### 9.3. Multiple DataSources

If a Mapper uses the factory of data source A while `@Transactional` selects the transaction manager of data source B, the operations do not automatically share the intended transaction. Mapper scan, template/factory, and transaction manager must be wired consistently together.

### 9.4. Switching to Another Thread

Thread-bound transaction context does not automatically propagate to a task manually created via an executor or another asynchronous mechanism. Do not pass a `SqlSession` directly to another thread in an attempt to preserve the transaction.

### 9.5. SQL, Mapping, and Performance

MyBatis-Spring does not automatically fix N+1 queries, add indexes, write `JOIN` clauses, alter `resultMap` definitions, or choose an optimal batch size. It provides the foundation for session and transaction management; SQL and data access strategies must still be designed and measured.

## 10. Relationship with Caching and Batching

Because the underlying session bound to a transaction can be shared across multiple Mapper calls within the same service, those calls share the local cache. As a result, the same statement and parameters might not execute SQL a second time within the same transaction when using the default cache scope.

When testing second-level caching, create independent sessions or transactions so that first-level caching is not mistaken for shared caching. Do not attempt to keep a long-lived session in a singleton to take advantage of caching.

With batching, injecting a Mapper does not mean every write automatically switches to `ExecutorType.BATCH`. The Executor type and flush timing must be configured and coordinated properly; do not arbitrarily switch Executor types between calls participating in the same transactional session.

These mechanisms still belong to MyBatis, but how they behave in the application depends on the session lifecycle managed by MyBatis-Spring.

## 11. MyBatis-Spring and the Spring Boot Starter

MyBatis-Spring is the foundational integration library. The MyBatis Spring Boot starter auto-configures many components based on the beans, properties, and libraries present in a Boot application.

| Component | Role |
|---|---|
| MyBatis | SQL, parameters, result mapping, Executor, and caching |
| MyBatis-Spring | Mapper beans, Spring-bound sessions, and transaction coordination |
| MyBatis Spring Boot starter | Dependency packaging and convenient auto-configuration for Boot applications |

You can use MyBatis-Spring in a non-Boot Spring application. When using the Boot starter, you still need to understand the underlying beans to diagnose missing Mappers, unloaded XML files, or an incorrectly selected data source.

Choose library versions compatible with the project's Spring and Java versions. Do not assume every generation of starter, Spring, and MyBatis-Spring can be mixed arbitrarily.

## 12. Verifying Integration Through Behavior

A meaningful integration test should verify both bean wiring and transaction outcomes:

- The Mapper is injected and can invoke an actual SQL statement.
- The factory and transaction manager use the intended data source.
- When two writes succeed, the final persisted data is correct.
- When the first write succeeds and a subsequent step throws a runtime exception, the first change is rolled back.
- The call passes through the actual transaction proxy, not a service object manually instantiated with `new`.

When verifying rollback, read the data back using an appropriate separate transaction or connection after the business unit completes. A test that wraps all operations in a test-level transaction can create transaction boundaries different from the real runtime environment.

When an error occurs, check the three links in order: whether the service has an active transaction, which factory/template the Mapper uses, and which `DataSource` the transaction manager governs. This trace usually explains the issue faster than inspecting a single annotation or line of SQL in isolation.

## 13. Principles for Application Code

Services should describe the unit of work and transaction boundaries; Mappers should describe SQL operations and data mapping. Let MyBatis-Spring select, synchronize, and release sessions through the integration layer.

When this division of responsibilities is kept clear, business code can focus on execution flow and success conditions, while Mapper operations participate properly in Spring's transaction resources. From that foundation, the application continues to control SQL, result mapping, caching, and batching according to specific needs.
