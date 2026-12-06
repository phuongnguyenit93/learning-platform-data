# Distinguishing JDBC, MANAGED, and Spring transaction management

MyBatis can execute the exact same UPDATE statement across different transaction management environments. What changes is not the SQL, but who owns the connection, who decides commit or rollback, and who terminates the resource scope.

Three easily confused names are `JdbcTransactionFactory`, `ManagedTransactionFactory`, and `SpringManagedTransactionFactory`. They are not three spellings of the same mechanism. In particular, `MANAGED` in MyBatis configuration does not mean automatically participating in Spring transactions.

This lesson focuses on ownership and selecting configurations per environment. JDBC examples use standalone MyBatis; Spring examples use MyBatis-Spring and a properly managed DataSource.

## 1. Start with three ownership questions

Before looking at annotations or XML, determine:

1. Who acquires and manages the connection for the unit of work?
2. Who holds authority to finish the transaction via commit or rollback?
3. Who closes the connection handle or returns it to the pool?

A sound design answers all three questions consistently. If both MyBatis and a framework believe they own commit, the transaction may finish prematurely. If both think the other will commit, changes may not be saved.

```mermaid
flowchart TD
    A[Runtime environment] --> B{Who coordinates the transaction?}
    B -->|Plain MyBatis app| C[JDBC transaction]
    B -->|External container or coordinator| D[MANAGED per integration contract]
    B -->|Spring| E[MyBatis-Spring and SpringManagedTransactionFactory]
    C --> F[Application completes session transaction]
    D --> G[External coordinator completes transaction]
    E --> H[Spring transaction manager completes transaction]
```

## 2. Overview comparison table

| Aspect | JDBC | MANAGED | Spring integration |
| --- | --- | --- | --- |
| Typical TransactionFactory | `JdbcTransactionFactory` | `ManagedTransactionFactory` | `SpringManagedTransactionFactory` |
| Party deciding commit/rollback | Application via raw SqlSession in JDBC config | External coordinator | Spring transaction manager |
| MyBatis transaction commit/rollback behavior | Can call JDBC as state requires | Does not commit or roll back JDBC itself | Defers when connection belongs to Spring transaction; acts per integration mechanism |
| Common session usage | Opened and closed per unit of work | Per managed environment's contract | Managed Mappers or SqlSessionTemplate |
| Closing connection | Per JDBC transaction and wrapper/pool | Has `closeConnection` policy; default requires attention | Via Spring resource mechanism; avoids early close of transactional connection |
| Creates external coordinator automatically? | No | No | Requires appropriate Spring transaction manager and config |

The table describes usage models; changing the transaction factory name alone is not enough to switch architectures. DataSource, session lifecycle, and coordinator must align under one contract.

## 3. JDBC: MyBatis controls local JDBC transactions

Class:

```java
org.apache.ibatis.transaction.jdbc.JdbcTransactionFactory
```

XML configuration inside environment:

```xml
<transactionManager type="JDBC"/>
```

Or Java:

```java
Environment environment = new Environment(
        "standalone",
        new JdbcTransactionFactory(),
        dataSource);
```

In standalone MyBatis, the application usually opens a non-auto-commit session and completes the unit of work itself:

```java
try (SqlSession session = sqlSessionFactory.openSession(false)) {
    try {
        AccountMapper mapper = session.getMapper(AccountMapper.class);
        mapper.rename(10L, "An Nguyen");
        mapper.rename(20L, "Binh Tran");
        session.commit();
    } catch (RuntimeException failure) {
        session.rollback();
        throw failure;
    }
}
```

Core imports belong to `org.apache.ibatis.session`, `org.apache.ibatis.mapping`, and `org.apache.ibatis.transaction.jdbc` depending on the classes used.

With this configuration, `session.commit()` and `session.rollback()` participate in MyBatis's JDBC transaction control path. The connection is obtained from the DataSource when needed and released according to transaction and DataSource wrapper semantics.

If the DataSource is a pool, closing the handle usually returns the resource to the pool rather than closing the physical socket. Pool lifecycle still belongs to the application or infrastructure managing it.

### Auto-commit must still be chosen properly

`openSession(true)` creates an execution style where statements complete under the connection's auto-commit mode. If two write statements must succeed together, a rollback at the end cannot undo a statement already auto-committed earlier.

In plain JDBC, `openSession(false)` clearly expresses the intent to group statements into an application-completed transaction. Success conditions must also be verified; an UPDATE returning 0 rows does not automatically become a business exception.

## 4. MANAGED: MyBatis delegates commit and rollback externally

Class:

```java
org.apache.ibatis.transaction.managed.ManagedTransactionFactory
```

XML configuration:

```xml
<transactionManager type="MANAGED"/>
```

Key point: MyBatis's MANAGED transaction does not commit or roll back JDBC itself. It assumes an external mechanism bears that responsibility, such as a properly integrated container or coordinator.

Thus, the following snippet does not become a full local transaction merely because of the name MANAGED:

```java
SqlSession session = factoryUsingManaged.openSession(false);
// Execute statements.
session.commit();
```

Calling commit on the session does not force a MANAGED transaction to perform a JDBC commit on behalf of the coordinator. Likewise, do not use `openSession(false)` expecting MyBatis to enforce auto-commit state as in the JDBC transaction factory; connection ownership and state must be configured properly by the managed environment.

### MANAGED does not create a JTA or container transaction

It is how MyBatis participates under an external management contract, not the coordinator itself. Without a real coordinator, unexpected behaviors can occur:

- Connection remains auto-commit, so statements persist individually.
- Connection is non-auto-commit, yet nothing properly completes the transaction.
- Resource closing terminates changes differently from business expectations.

You must verify the actual integration path, not merely that XML parses without error.

## 5. MANAGED still requires configuring connection-closing ownership

A common misconception is "MANAGED does not commit, so it never closes connections either." In fact, there is a `closeConnection` property governing this behavior, and the default must be evaluated against the environment's contract.

If the external coordinator retains connection-closing authority, configuration may require:

```xml
<transactionManager type="MANAGED">
    <property name="closeConnection" value="false"/>
</transactionManager>
```

This is part of an integration contract, not a universal setting for every application. If neither side releases the resource, disabling close can cause leaks.

Document clearly who acquires the handle, who completes the transaction, and who releases it. Changing `closeConnection` merely to silence an error without clarifying commit ownership leaves an ambiguous design.

## 6. SpringManagedTransactionFactory is a different class

Class:

```java
org.mybatis.spring.transaction.SpringManagedTransactionFactory
```

It belongs to MyBatis-Spring, distinct from `ManagedTransactionFactory` in MyBatis core.

Spring integration uses Spring's resource mechanism to obtain the appropriate connection. When the connection already belongs to a Spring transaction, MyBatis's transaction part does not commit or roll back JDBC on behalf of the transaction manager. Release also goes through the mechanism that knows whether the connection is bound to a transaction.

This role works alongside:

- `SqlSessionFactoryBean` or equivalent integration configuration.
- `SqlSessionTemplate` and mapper proxies managed by MyBatis-Spring.
- Spring's transaction manager.
- An appropriate DataSource for those components.

Do not substitute `ManagedTransactionFactory` for `SpringManagedTransactionFactory` simply because both contain the word Managed. Synchronization with Spring cannot be inferred from similar names.

## 7. Java configuration example for Spring

The following example is for manual configuration with a single DataSource. Spring Boot applications with proper auto-configuration do not need duplicate declarations of these beans.

```java
@Configuration
@EnableTransactionManagement
@MapperScan("com.example.account")
public class PersistenceConfig {

    @Bean
    public SqlSessionFactory sqlSessionFactory(DataSource dataSource)
            throws Exception {
        SqlSessionFactoryBean factoryBean = new SqlSessionFactoryBean();
        factoryBean.setDataSource(dataSource);
        factoryBean.setTransactionFactory(new SpringManagedTransactionFactory());
        return factoryBean.getObject();
    }

    @Bean
    public PlatformTransactionManager transactionManager(DataSource dataSource) {
        return new DataSourceTransactionManager(dataSource);
    }
}
```

Imports:

```java
import javax.sql.DataSource;
import org.apache.ibatis.session.SqlSessionFactory;
import org.mybatis.spring.SqlSessionFactoryBean;
import org.mybatis.spring.annotation.MapperScan;
import org.mybatis.spring.transaction.SpringManagedTransactionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.datasource.DataSourceTransactionManager;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.annotation.EnableTransactionManagement;
```

`SqlSessionFactoryBean` has Spring-appropriate defaults; the code sets the transaction factory explicitly to highlight its role in this lesson.

The example assumes mappers use annotations or are loaded from appropriate resources. If using XML in separate locations, configure mapper resources accordingly.

The transaction manager and factory must be bound to the proper data source. When multiple DataSources exist, use explicit configuration and qualifiers; do not assume beans automatically select the right source.

## 8. Spring services do not call commit or close on the template

Example mapper:

```java
public interface AccountMapper {
    @Update("""
        UPDATE app_account
        SET display_name = #{name}
        WHERE id = #{id}
        """)
    int rename(@Param("id") Long id, @Param("name") String name);
}
```

Service:

```java
@Service
public class AccountService {
    private final AccountMapper accountMapper;

    public AccountService(AccountMapper accountMapper) {
        this.accountMapper = accountMapper;
    }

    @Transactional
    public void renameTwo(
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

The mapper uses MyBatis annotations; `@Service` and `@Transactional` belong to Spring. The example assumes the UPDATE affected-row contract matches the driver and test data.

The caller does not call `commit`, `rollback`, or `close` on `SqlSessionTemplate`. Those operations are not manual controls permitted by the template like a raw session; they can throw `UnsupportedOperationException`.

A service call joining an existing transaction may not be the outermost commit boundary. The commit decision occurs at the completion point of the corresponding Spring transaction, not necessarily right when an inner method returns.

## 9. Having a template does not mean having a shared business transaction

Without a surrounding Spring transaction, the template still manages resources per individual call. Two consecutive mapper calls do not automatically become an atomic unit just because they sit in the same service class.

Verify:

- The `@Transactional` call passes through the configured proxy or transaction mechanism.
- Transactions are not bypassed via self-invocation in standard proxy mode.
- The right transaction manager is selected when multiple managers exist.
- Failure exceptions match the rollback policy.

Spring's standard defaults roll back on `RuntimeException` and `Error`. Checked exceptions may need appropriate `rollbackFor` rules. Catching an exception and continuing does not restore a transaction already marked rollback-only to a valid state.

With imperative transactions, context is also typically thread-bound. Offloading work to another thread does not automatically propagate the transaction merely because the same mapper bean or template is used.

## 10. Do not mix two transaction owners arbitrarily

Problematic combinations:

| Practice | Problem |
| --- | --- |
| Spring manages, yet code calls `connection.commit()` | May complete the DB transaction before Spring's intended boundary |
| Using MANAGED in a standalone program with no coordinator | No proper contract to complete transactions |
| Opening raw session inside service assuming template manages it | Bypasses session lifecycle and synchronization mechanisms |
| Child repository opens session and commits | Later service steps cannot roll back already-committed parts |
| Two local transaction managers for two DBs treated as one transaction | No distributed atomicity merely from calling the same service |

A raw session using Spring's transaction factory can retrieve a Spring-bound connection depending on configuration, yet that does not turn a raw session into a template-synchronized session. Avoid that detour unless there is a specific integration requirement and clear ownership testing.

## 11. Isolation, timeout, and read-only belong to the appropriate coordinator

In plain JDBC, the application can choose session-opening overloads by isolation while configuring necessary statement properties.

In Spring, transaction attributes are typically declared at the appropriate Spring boundary. If joining an existing transaction, do not assume an attribute on an inner call automatically alters the isolation of the entire transaction.

`readOnly` is also not a magic transformation making SQL immutable or a substitute for DB write permissions. Exact behavior depends on the transaction manager, driver, and database.

Statement timeout differs from transaction timeout and from connection-borrow wait timeout. Configure at the right layer rather than adding one setting and assuming every request phase shares the same limit.

## 12. A caller-supplied connection does not determine ownership by itself

The API:

```java
sqlSessionFactory.openSession(connection);
```

only states that the caller supplies the connection. The configured transaction factory still governs key parts of commit, rollback, and close.

| Factory | What to remember with supplied connections |
| --- | --- |
| JDBC | Session may commit, roll back, and even close the handle passed by the caller |
| MANAGED | Commit/rollback deferred externally; close follows corresponding policy |
| Spring managed | Must follow Spring resource and transaction contracts; do not infer from having a handle |

If the connection is still used by another component, clarify lifecycle before passing it. Do not apply a simplistic rule that MyBatis only closes connections it acquired from a DataSource itself.

If raw JDBC executes changes outside statements observed by MyBatis, you must also evaluate dirty tracking and transaction completion. Do not use force-commit variants to patch a design with two competing owners.

## 13. Test the same operation under the right management mechanism

An easily observable test is two updates: the first succeeds, and the second is intentionally made to fail.

| Environment | What tests must demonstrate |
| --- | --- |
| Standalone JDBC | Same session, no auto-commit, explicit rollback on failure |
| MANAGED | Real coordinator starts/ends transaction; MyBatis is not treated as commit owner |
| Spring | Service goes through proxy; mappers join the right datasource and transaction manager |

After failure, read from an appropriate observing connection or transaction to confirm the first change was not retained.

Additional checks:

- Connection handles are properly released on both success and failure paths.
- With pools, distinguish logical handle return from closing physical connections.
- Sessions are not reused across threads or after termination.
- Checked and unchecked errors follow the chosen rollback policy.
- A mapper call without a surrounding transaction is not mistaken as atomic with other calls.
- Flushed-but-uncommitted batches are still properly coordinated when a later step fails.
- Caches and Java objects after rollback are not mistaken as committed data.

Checking only the transaction factory class name or the presence of `@Transactional` is insufficient. Data outcomes, connection lifecycles, and actual call paths prove the mechanism works as intended.

## 14. Choose the mechanism for the environment

| Scenario | Configuration direction to consider |
| --- | --- |
| Plain MyBatis program, single DB local transaction | JDBC; application coordinates session and transaction |
| External container/coordinator with clear transaction contract | MANAGED if that is the environment's proper integration mechanism |
| Spring or Spring Boot app using MyBatis-Spring | Spring-integrated factory/template/transaction manager |
| Multiple data sources needing shared atomicity | Evaluate proper coordination mechanism; do not infer from a local factory |
| Legacy code supplying pre-opened connections | Clarify ownership and coordinator before picking factory |

Do not choose MANAGED just to avoid writing commit, and do not choose JDBC in an environment where a framework holds commit authority without evaluating integration. Configuration names must reflect the actual managing party.

## 15. Key takeaways

JDBC lets a standalone MyBatis application coordinate local transactions via the session. MANAGED defers commit and rollback to an external coordinator while still having a connection-closing policy to configure properly. Spring integration uses `SpringManagedTransactionFactory` alongside MyBatis-Spring's session and transaction infrastructure.

Pick one owner for the transaction boundary, and align DataSource, factory, session lifecycle, and call patterns under that contract. Testing mid-sequence failures across multiple statements reveals ownership accuracy far better than reading XML tags or annotations alone.