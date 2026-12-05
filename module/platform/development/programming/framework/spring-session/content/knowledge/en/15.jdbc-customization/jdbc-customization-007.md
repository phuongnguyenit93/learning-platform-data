# Selecting a Transaction Manager with `@SpringSessionTransactionManager`

Spring Session JDBC needs a transaction manager to execute session persistence operations in the database. A Spring Boot application can simultaneously use multiple `PlatformTransactionManager` beans: one manager for the business database, one manager for the session database, or separate managers for each data system. If Spring Session picks the wrong manager, session read/write operations may run against the wrong `DataSource`, fail to acquire a connection, or miss the transaction boundaries intended by the architecture.

`@SpringSessionTransactionManager` is a qualifier that marks the `PlatformTransactionManager` bean dedicated to Spring Session. Spring Boot can use this qualifier when auto-configuring Spring Session JDBC, allowing the application to specify which manager the session repository must use. The annotation helps select the bean; it does not create a transaction manager, does not create a `DataSource`, and does not turn two databases into a distributed transaction.

This lesson explains the role of the transaction manager in Spring Session JDBC, how to use the annotation when there is one or multiple managers, its relationship with `@Primary` and `@Transactional`, the transaction boundaries to understand clearly, and how to verify configuration in a multi-DataSource application.

## 1. Why Does Spring Session JDBC Need to Select a Transaction Manager?

Spring Session JDBC stores sessions and session attributes in relational tables. The repository uses JDBC to load sessions, save changes, delete sessions, and clean up expired records. These statements must run against a specific `DataSource` and inside an appropriate transaction.

In a simple application, there is only one `DataSource` and one `PlatformTransactionManager`. Spring Boot can usually use that manager for both business operations and Spring Session. As the application grows, there may be several managers:

- `businessTransactionManager` manages the orders database.
- `sessionTransactionManager` manages the Spring Session database.
- `auditTransactionManager` manages the audit or reporting database.

When there are multiple beans of type `PlatformTransactionManager`, Spring needs a selection rule. `@Primary` designates the generally preferred bean for injection points without an explicit qualifier. However, Spring Session may need a dedicated manager rather than the `@Primary` business manager. `@SpringSessionTransactionManager` provides a dedicated marker for Spring Boot auto-configuration.

```mermaid
flowchart TD
    A[Spring Boot ApplicationContext] --> B[PlatformTransactionManager beans]
    B --> C[businessTransactionManager]
    B --> D[sessionTransactionManager]
    B --> E[auditTransactionManager]
    D -->|@SpringSessionTransactionManager| F[Spring Session JDBC auto-configuration]
    F --> G[JdbcIndexedSessionRepository]
    G --> H[Session DataSource]
    C --> I[Business @Transactional services]
    I --> J[Business DataSource]
```

Selecting the right manager ensures the session repository uses the right resources and transaction strategy. It also makes configuration easier to read: maintainers can look at the annotated bean and see which transaction manager is dedicated to Spring Session.

## 2. `@SpringSessionTransactionManager` Is a Qualifier, Not a Transaction Manager

This annotation belongs to Spring Boot and is used to mark the `PlatformTransactionManager` bean that Spring Session should use. In Spring Boot versions that support the annotation, the typical package is:

```java
import org.springframework.boot.autoconfigure.session.SpringSessionTransactionManager;
```

A minimal example:

```java
@Bean
@SpringSessionTransactionManager
PlatformTransactionManager sessionTransactionManager(DataSource dataSource) {
    return new JdbcTransactionManager(dataSource);
}
```

In this example, `new JdbcTransactionManager(dataSource)` creates the actual transaction manager. `@SpringSessionTransactionManager` only marks that bean so Spring Boot selects it as the manager for Spring Session JDBC.

The annotation does not do the following:

- It does not create or configure a `DataSource`.
- It does not open a transaction at `ApplicationContext` startup.
- It does not automatically apply to all `@Transactional` methods in the application.
- It does not replace `@Primary` or qualifiers used for business injection.
- It does not provide distributed transactions across multiple databases.
- It does not guarantee that saving a session always commits together with a business transaction.

Apply the annotation on the transaction manager bean, not on a service method or repository method. Also confirm that the Spring Boot version in use includes this annotation; on older unsupported versions, use manual configuration matching that version's API or upgrade according to your project's dependency management.

## 3. When There Is Only One Transaction Manager

If the application has one `DataSource` and one JDBC transaction manager, you generally do not need to mark a separate manager for Spring Session. Auto-configuration can use the single available manager.

Example:

```java
@Configuration
public class DatabaseConfiguration {

    @Bean
    PlatformTransactionManager transactionManager(DataSource dataSource) {
        return new JdbcTransactionManager(dataSource);
    }
}
```

In a typical Spring Boot application, the `DataSource` and transaction manager beans may already be auto-configured; the example above merely illustrates an application declaring its own manager. When only one manager exists, adding the qualifier provides little value and can make configuration unnecessarily complex.

Before creating a new bean, check whether Boot already creates a transaction manager. Having both an auto-configured manager and an added custom manager can introduce multiple beans and make manager selection ambiguous. Only declare one explicitly when specific configuration is needed, such as having multiple DataSources or changing the manager type.

## 4. Marking a Separate Manager When Multiple DataSources Exist

A common architecture separates the session database from the business database. In that case, you must mark both the `DataSource` and the transaction manager dedicated to sessions. Spring Boot provides `@SpringSessionDataSource` for the `DataSource` and `@SpringSessionTransactionManager` for the transaction manager in supported versions.

Example configuring two DataSources:

```java
import javax.sql.DataSource;

import com.zaxxer.hikari.HikariDataSource;
import org.springframework.boot.autoconfigure.session.SpringSessionDataSource;
import org.springframework.boot.autoconfigure.session.SpringSessionTransactionManager;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.boot.jdbc.DataSourceBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Primary;
import org.springframework.jdbc.support.JdbcTransactionManager;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
public class MultiDatabaseConfiguration {

    @Bean
    @Primary
    @ConfigurationProperties("app.datasource.business")
    HikariDataSource businessDataSource() {
        return DataSourceBuilder.create()
                .type(HikariDataSource.class)
                .build();
    }

    @Bean
    @SpringSessionDataSource
    @ConfigurationProperties("app.datasource.session")
    HikariDataSource sessionDataSource() {
        return DataSourceBuilder.create()
                .type(HikariDataSource.class)
                .build();
    }

    @Bean
    @Primary
    PlatformTransactionManager businessTransactionManager(
            DataSource businessDataSource) {
        return new JdbcTransactionManager(businessDataSource);
    }

    @Bean
    @SpringSessionTransactionManager
    PlatformTransactionManager sessionTransactionManager(
            @SpringSessionDataSource DataSource sessionDataSource) {
        return new JdbcTransactionManager(sessionDataSource);
    }
}
```

In this example:

- `businessDataSource` is `@Primary`, so unqualified injections generally receive the business database.
- `sessionDataSource` is marked `@SpringSessionDataSource` so Spring Boot chooses it for Spring Session JDBC.
- `businessTransactionManager` is `@Primary`, matching business services using default `@Transactional`.
- `sessionTransactionManager` is marked `@SpringSessionTransactionManager` so Spring Session auto-configuration picks the corresponding manager.

When multiple beans of the same type exist, marking the business manager `@Primary` prevents unqualified `@Transactional` services from accidentally picking the session manager. At the same time, the dedicated qualifier prevents Spring Session from having to use the `@Primary` manager when that manager governs a different `DataSource`.

Properties example:

```yaml
app:
  datasource:
    business:
      jdbc-url: jdbc:postgresql://db-business:5432/orders
      username: orders_app
      password: ${ORDERS_DB_PASSWORD}
      maximum-pool-size: 20
    session:
      jdbc-url: jdbc:postgresql://db-session:5432/sessions
      username: session_app
      password: ${SESSION_DB_PASSWORD}
      maximum-pool-size: 10
```

The `app.datasource.*` prefixes are application-defined configuration. Spring Boot does not bind them automatically into two pools without `@ConfigurationProperties` beans as shown. In real systems, you may also need to configure drivers, pool timeouts, health checks, and secret management.

## 5. Relationship Between `@SpringSessionTransactionManager` and `@Primary`

The two annotations serve different purposes:

| Annotation | Selection Scope | Meaning |
| --- | --- | --- |
| `@Primary` | General injection when multiple beans of the same type exist and the injection point specifies no qualifier | Default preferred bean |
| `@SpringSessionTransactionManager` | Spring Boot auto-configuration of Spring Session JDBC | Marks the manager dedicated to session repository operations |
| `@Qualifier("...")` | Specific injection point in application code | Selects a bean by the specified name/qualifier |

A single bean can carry both `@Primary` and `@SpringSessionTransactionManager` if the same transaction manager is truly appropriate for both business logic and sessions. However, when two databases are separate, you should usually have distinct managers: the business manager as `@Primary`, and the session manager carrying the Spring Session qualifier.

Do not place `@Primary` on the session manager just so Spring Session recognizes it. Doing so can cause every default `@Transactional` service to run against the session database, causing errors or writing business data to the wrong place. Clearly distinguish the application's default manager from the session-specific manager.

## 6. Specifying the Transaction Manager for `@Transactional`

`@SpringSessionTransactionManager` does not alter the manager selection rules for all `@Transactional` annotations in the application. Business services should still specify a manager when multiple data sources exist, or use the `@Primary` manager if that is an intentional default choice.

Example:

```java
@Service
public class OrderService {

    @Transactional("businessTransactionManager")
    public void submitOrder(long orderId) {
        // Update the order in the business database.
    }
}
```

If a service genuinely operates on the session database (an uncommon case in typical business code), it can specify the session manager:

```java
@Transactional("sessionTransactionManager")
public void performSessionStoreMaintenance() {
    // Perform session data maintenance via supported repository/API.
}
```

Avoid querying Spring Session tables directly with SQL in a service just to use this manager. Prefer `SessionRepository` or Spring Session APIs to avoid coupling to the internal schema. The second `@Transactional` example only illustrates how to select a manager for a method that intentionally interacts with the session database.

## 7. Does the Session Transaction Manager Synchronize with Business Transactions?

This is the most important concept to understand when choosing a manager. A transaction manager controls transactions on the resource it manages. If sessions and business logic use two different DataSources, two transaction managers create two independent transactions. A commit on the business database does not automatically commit or roll back the session database.

In a typical Servlet flow:

1. The filter reads the session from the repository before the controller runs.
2. The business service opens a transaction via `@Transactional`.
3. The service updates the business database and commits.
4. Request processing continues to completion.
5. The Spring Session filter saves session changes through the transaction manager chosen for Spring Session.

Because session saving typically occurs at the end of the request after the service transaction has finished, the two operations are usually not in the same transaction. An order can commit while saving the session fails; the response may error even though the business transaction succeeded. Conversely, saving a session attribute must never be treated as proof that a business transaction committed.

If sessions and business logic share a single `DataSource` and the same transaction manager, operations can participate in the same transaction when actually invoked within the same transaction context with matching propagation. However, do not infer that solely because they point to the same database. Filter lifecycle and repository save timing are the deciding factors.

If business data and critical state must be updated atomically, store both in business tables within the same transaction. Sessions should hold UI state or reproducible references. If a distributed transaction across two databases is genuinely required, design an appropriate distributed transaction or saga/outbox workflow; the qualifier does not provide that capability.

## 8. What Happens If No Bean Is Marked?

Auto-configuration behavior depends on the Spring Boot version and how many beans exist. When only one matching transaction manager exists, Boot can usually use that single manager. When multiple managers exist, the dedicated qualifier helps choose the manager for Spring Session. If no suitable bean exists or multi-manager configuration is ambiguous, the application may fail to start, the repository may fail to initialize properly, or the selected manager may not be the one intended.

When diagnosing:

- Check the number of `PlatformTransactionManager` beans in the `ApplicationContext`.
- Note each bean's name, manager type, and the `DataSource` it manages.
- Check which bean carries `@Primary`.
- Check which bean carries `@SpringSessionTransactionManager`.
- Check whether the session `DataSource` carries `@SpringSessionDataSource` when multiple DataSources exist.
- Inspect Spring Boot's auto-configuration conditions and startup logs.

Do not jump to conclusions from bean names like `transactionManager` or `sessionTransactionManager` alone. Spring selects by type, qualifiers, and auto-configuration conditions. A bean name carries no special effect by itself unless explicitly configured or referenced.

## 9. Manual Configuration Outside Spring Boot Auto-Configuration

`@SpringSessionTransactionManager` is a Spring Boot convenience. If an application does not use Boot auto-configuration or configures Spring Session JDBC manually, you must create and pass transaction operations/managers into the repository according to the API of your Spring Session version.

Conceptually, a JDBC repository needs:

- `JdbcOperations` connected to the session `DataSource`.
- `TransactionOperations` built from the transaction manager governing that exact `DataSource`.
- Repository configuration and the Servlet filter registered once.

Example explicitly creating a `TransactionTemplate`:

```java
@Bean
TransactionOperations sessionTransactionOperations(
        @SpringSessionTransactionManager
        PlatformTransactionManager sessionTransactionManager) {
    return new TransactionTemplate(sessionTransactionManager);
}
```

This is a `TransactionOperations` bean that can be used when configuring the repository manually. How this bean is wired into `JdbcIndexedSessionRepository`'s constructor or custom configuration depends on the Spring Session API version. With Spring Boot, it is usually better to let auto-configuration use qualifiers rather than manually constructing a parallel repository/filter.

If using plain Spring Session configuration, do not assume Boot annotations will automatically pick the manager because Boot auto-configuration may not be active. In that case, pass the right `TransactionOperations` into the repository or use the configuration mechanism provided by your Spring Session version. Check your version's API and avoid registering two `SessionRepositoryFilter` beans.

## 10. Testing the Selected Manager

Tests must verify not only that the `ApplicationContext` starts successfully, but that the repository actually uses the intended `DataSource`/manager.

Useful verification steps:

1. Start a context containing both business and session DataSources.
2. Verify that `businessTransactionManager` is `@Primary` and `sessionTransactionManager` carries `@SpringSessionTransactionManager`.
3. Verify each manager is bound to the correct `DataSource`.
4. Create a session over HTTP and confirm the row is written to the session database.
5. Execute a business transaction and confirm the data appears only in the business database.
6. Induce a controlled error in a session operation or repository test to verify rollback occurs on the right database and does not accidentally roll back an already committed business transaction.
7. Run two instances against the same session `DataSource` to verify both read/write the same session.
8. Test startup failure when intentionally omitting the qualifier or configuring ambiguous beans in a test context, if the project wishes to guard configuration with tests.

For instance, a test checking metadata of both DataSources can obtain a `Connection` from each bean and verify the expected database product/catalog. Do not log JDBC URLs containing credentials, passwords, or sensitive connection details.

A test can verify qualifiers by querying beans by annotation or injecting with qualifiers:

```java
@Autowired
@SpringSessionTransactionManager
PlatformTransactionManager sessionTransactionManager;

@Autowired
@Qualifier("businessTransactionManager")
PlatformTransactionManager businessTransactionManager;
```

This test confirms the annotated bean can be injected. To confirm the repository actually uses that manager, verify session write behavior on the right database or trace transactions in an integration test.

## 11. Common Mistakes

- **Marking the wrong manager:** the session repository may run transactions on the business `DataSource` or fail to find required resources.
- **Marking only the DataSource and forgetting the transaction manager:** when multiple managers exist, manager selection can remain ambiguous or behave unexpectedly.
- **Using `@Primary` instead of the dedicated qualifier:** the default business manager may be chosen as the session manager despite a separate session database, or vice versa.
- **Assuming the annotation creates a manager:** the `PlatformTransactionManager` bean must still be declared or auto-configured.
- **Assuming business `@Transactional` automatically uses the session manager:** this annotation is for Spring Session auto-configuration's manager selection, not for changing default service rules.
- **Assuming two managers on two databases commit atomically:** a distributed transaction or different business design is required; the qualifier does not synchronize commits.
- **Creating multiple managers for the same DataSource without reason:** can make transaction resource binding confusing and configuration ambiguous.
- **Checking only the bean without checking the repository:** having the right bean in the `ApplicationContext` is not enough to prove session rows are written to the right database.
- **Using Boot annotations in a setup without Boot auto-configuration:** the annotation may go unused; the repository must be configured manually.

## 12. Deployment Checklist

Before releasing, verify:

- [ ] The number of `DataSource` and `PlatformTransactionManager` beans in the application has been identified.
- [ ] When there is one manager, redundant bean declarations have been avoided.
- [ ] When there are multiple managers, the session manager is marked with `@SpringSessionTransactionManager` if supported by the Boot version.
- [ ] The session `DataSource` is marked with `@SpringSessionDataSource` when separate selection is needed.
- [ ] The default business manager is marked `@Primary` or explicitly referenced via a qualifier.
- [ ] Each transaction manager manages the right `DataSource`.
- [ ] It is understood that session save transactions and business transactions may commit at different times.
- [ ] The annotation is not expected to provide distributed transactions.
- [ ] Tests verify session rows go to the right database and business rows go to the right database.
- [ ] Multiple instances sharing the session database have been tested.
- [ ] If not using Boot auto-configuration, the repository is configured with the right `TransactionOperations` and the filter is registered only once.

## 13. Knowledge Self-Check

You have understood this lesson if you can answer:

- What bean type does `@SpringSessionTransactionManager` mark and which component does it serve?
- Why is the annotation a qualifier rather than a transaction manager itself?
- When can Spring Boot use a single manager without a dedicated qualifier?
- How does `@Primary` differ from `@SpringSessionTransactionManager`?
- Why should a multi-DataSource application separately mark the session `DataSource` and session transaction manager?
- Does `@SpringSessionTransactionManager` make `@Transactional` services automatically use the session manager?
- Why can a session transaction be independent of a business transaction even within the same Spring application?
- What must be checked to prove the session repository is writing to the right database?

`@SpringSessionTransactionManager` helps Spring Boot choose the right transaction manager for Spring Session JDBC in applications with multiple managers. Treat it as an explicit bean selection marker: the transaction manager must still govern the right `DataSource`, `@Primary` still serves the application's default choice, and session transactions do not automatically become business transactions. Testing the repository against a real database is the final confirmation that the configuration works as intended by the architecture.
