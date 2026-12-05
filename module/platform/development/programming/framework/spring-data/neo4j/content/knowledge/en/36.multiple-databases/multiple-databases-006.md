# Keeping the Right Database When Coordinating Repositories, Templates, and Clients

## Lesson Objectives

A Spring Data Neo4j (SDN) application can work with multiple databases on the same Neo4j server or with multiple different Neo4j servers. For example, order data resides in the `orders` database, audit data resides in `audit`, and analytics data is stored in a separate Neo4j cluster.

In SDN, repositories, `Neo4jTemplate`, and `Neo4jClient` can all access Neo4j, but each component must be bound to the right `Driver`, database selection, and transaction manager. If configuration is out of sync, a service might read an entity from one database and then write the entity or execute Cypher against another database.

This lesson explains how to organize components per database, how to select databases statically or per tenant, how to map repositories with `@EnableNeo4jRepositories`, how to coordinate templates and clients within the same transaction, and how to write tests that catch cross-database mistakes.

## 1. Distinguishing Multiple Databases from Multiple Neo4j Servers

Before configuring, determine whether the application connects to multiple databases on the same server or multiple independent servers.

| Model | Driver | Database Selection Method |
|---|---|---|
| Multiple databases on the same Neo4j server/cluster | Usually share a single `Driver` | Select the database when creating a session via `DatabaseSelectionProvider` |
| Multiple Neo4j servers/clusters | Each server has its own corresponding `Driver` | Choose the right Driver; each Driver can still select specific databases |
| Single database shared across the entire application | One `Driver` | Use the default database or static configuration |

`Driver` represents the connection to a server/cluster and manages the connection pool. The specific database is selected when opening a session. Therefore, if `orders` and `audit` live on the same cluster, you do not need to create two Drivers just because there are two databases. You can use one Driver and create two client/template/transaction manager groups with separate database selections.

If the two databases live on two different servers, create two separate Drivers and bind each component group to the right Driver. Never create a new Driver for each request or each repository operation.

SDN does not automatically create databases. Databases must be created beforehand using administration tools, scripts, or appropriate migrations. The connecting account also needs access permissions on the target databases.

The ability to create and run multiple databases simultaneously depends on the Neo4j edition, license, and server configuration. Confirm that your target environment supports the number of databases the application needs.

## 2. Three Components That Must Stay on the Same Database

A database access group in an application typically has three main components:

- **Repository:** provides derived query methods, custom Cypher, and CRUD operations.
- **Neo4jTemplate:** performs domain object mapping, lookups, and graph persistence. SDN repositories use the template to execute.
- **Neo4jClient:** executes Cypher directly and supports parameter binding; the client also integrates with Spring transaction management.

In addition to those three components, you need a **transaction manager** managing transactions for the right database.

A group can be modeled as follows:

```mermaid
flowchart TD
    S[Service] --> R[OrdersRepository]
    S --> T[OrdersTemplate]
    S --> C[OrdersNeo4jClient]
    R --> T
    T --> C
    C --> D[Driver]
    TM[OrdersTransactionManager] --> D
    P[OrdersDatabaseSelectionProvider] --> C
    P --> TM
    D --> DB[(Database orders)]
```

In this group, the repository is backed by `OrdersTemplate`; the template uses `OrdersNeo4jClient`; the client and transaction manager use the same Driver and the same database selection provider. As a result, queries via the repository, template, or client can all participate in the same Neo4j transaction.

When adding the `audit` database, create a corresponding group with distinct bean names. Never let `audit` repositories accidentally fall back to the default `orders` template, or let the `audit` client participate in an `orders` transaction.

## 3. Selecting a Static Database with spring.data.neo4j.database

If the entire application works with only one database other than the default database, you can configure it in Spring Boot:

```yaml
spring:
  data:
    neo4j:
      database: orders
```

With this configuration, the auto-configured SDN repositories and `Neo4jTemplate` use the `orders` database. The configuration also applies to the corresponding imperative and reactive components.

This is the simplest approach when the application has only one target database. This property does not create two separate repository groups for `orders` and `audit`; it sets the shared database for the auto-configured SDN infrastructure.

If you need to bind some repositories to `orders` and others to `audit`, configure named clients, templates, and transaction managers. If you need to choose a database per request tenant, use a dynamic database selection provider.

## 4. What Is DatabaseSelectionProvider?

`DatabaseSelectionProvider` is SDN's imperative SPI that indicates which database should be used before a repository or template interacts with Neo4j.

There are two common ways to create a provider:

```java
import org.springframework.data.neo4j.core.DatabaseSelectionProvider;

// Select a fixed database.
DatabaseSelectionProvider ordersProvider =
        DatabaseSelectionProvider.createStaticDatabaseSelectionProvider("orders");

// Let Neo4j choose the default database.
DatabaseSelectionProvider defaultProvider =
        DatabaseSelectionProvider.getDefaultSelectionProvider();
```

If you want custom logic, implement a provider returning `DatabaseSelection`:

```java
import org.springframework.data.neo4j.core.DatabaseSelection;
import org.springframework.data.neo4j.core.DatabaseSelectionProvider;

public class OrdersDatabaseSelectionProvider
        implements DatabaseSelectionProvider {

    @Override
    public DatabaseSelection getDatabaseSelection() {
        return DatabaseSelection.byName("orders");
    }
}
```

`DatabaseSelection.byName("orders")` selects the database named `orders`. `DatabaseSelection.undecided()` means no database name is specified, leaving the server to choose the default database.

The provider is consulted before repository/template interactions. Therefore, if the provider returns different databases per request, the application must manage the selection context consistently. In particular, the database must be determined when the transaction starts and must not change between operations within that transaction.

## 5. Creating a Client, Transaction Manager, and Template Group for the orders Database

Suppose the application uses a Spring Boot-configured Driver and has two databases `orders` and `audit` on the same cluster. We create a dedicated bean group for `orders`.

### Declaring provider, client, transaction manager, and template

Place the following beans in one configuration class. The example uses a Driver provided by Spring Boot and a fixed database named `orders`:

```java
import org.neo4j.driver.Driver;
import org.springframework.beans.factory.BeanFactory;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.mapping.callback.EntityCallbacks;
import org.springframework.data.neo4j.core.DatabaseSelectionProvider;
import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.data.neo4j.core.Neo4jMappingContext;
import org.springframework.data.neo4j.core.Neo4jTemplate;
import org.springframework.data.neo4j.core.transaction.Neo4jTransactionManager;

@Configuration(proxyBeanMethods = false)
public class OrdersNeo4jConfiguration {

    @Bean("ordersDatabaseSelectionProvider")
    DatabaseSelectionProvider ordersDatabaseSelectionProvider() {
        return DatabaseSelectionProvider
                .createStaticDatabaseSelectionProvider("orders");
    }

    @Bean("ordersNeo4jClient")
    Neo4jClient ordersNeo4jClient(
            Driver driver,
            @Qualifier("ordersDatabaseSelectionProvider")
            DatabaseSelectionProvider provider) {
        return Neo4jClient.with(driver)
                .withDatabaseSelectionProvider(provider)
                .build();
    }

    @Bean("ordersTransactionManager")
    Neo4jTransactionManager ordersTransactionManager(
            Driver driver,
            @Qualifier("ordersDatabaseSelectionProvider")
            DatabaseSelectionProvider provider) {
        return Neo4jTransactionManager.with(driver)
                .withDatabaseSelectionProvider(provider)
                .build();
    }

    @Bean("ordersTemplate")
    Neo4jTemplate ordersTemplate(
            @Qualifier("ordersNeo4jClient") Neo4jClient client,
            Neo4jMappingContext mappingContext,
            @Qualifier("ordersTransactionManager")
            Neo4jTransactionManager transactionManager,
            BeanFactory beanFactory) {
        return new Neo4jTemplate(
                client,
                mappingContext,
                EntityCallbacks.create(beanFactory),
                transactionManager);
    }
}
```

The client is built from the shared Driver and the fixed `orders` provider. The template uses the client and transaction manager from the same group. `EntityCallbacks.create(beanFactory)` loads Spring Data callback beans so the template preserves entity lifecycle callbacks on save.

**Mandatory requirement:** `Neo4jClient` and `Neo4jTransactionManager` must use the same `DatabaseSelectionProvider` instance. SDN verifies whether the database selected by the client matches the database of the active managed transaction. If two providers can return different databases, a query may be rejected when participating in a transaction.

If the application does not need custom templates, SDN's default configuration can create a template for a single database. When creating multiple templates manually, pass the matching client, mapping context, and transaction manager to each template.

## 6. Binding Repositories to the Right Template and Transaction Manager

Use `@EnableNeo4jRepositories` to specify the repository package, template, and transaction manager that the package uses:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.repository.config.EnableNeo4jRepositories;

@Configuration
@EnableNeo4jRepositories(
        basePackages = "com.example.orders.repository",
        neo4jTemplateRef = "ordersTemplate",
        transactionManagerRef = "ordersTransactionManager")
public class OrdersRepositoryConfiguration {
}
```

Two key attributes:

| Attribute | Meaning |
|---|---|
| `neo4jTemplateRef` | Bean name of the `Neo4jTemplate` used by the repositories |
| `transactionManagerRef` | Bean name of the `Neo4jTransactionManager` used by the repositories |

If unspecified, SDN uses the default `neo4jTemplate` and `transactionManager` beans. When multiple databases exist, declare these explicitly to prevent repositories from accidentally binding to default beans.

Place each database's repositories in a separate package, for example:

```text
com.example.orders.repository
com.example.audit.repository
```

Each package gets its own `@EnableNeo4jRepositories` configuration. This layout makes it immediately clear to reviewers which database each repository belongs to.

## 7. Creating the Corresponding Group for the audit Database

The `audit` database needs its own provider, though if it resides on the same cluster it can share the Driver. Place the following beans in a separate configuration class, such as `AuditNeo4jConfiguration`:

```java
import org.neo4j.driver.Driver;
import org.springframework.beans.factory.BeanFactory;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.mapping.callback.EntityCallbacks;
import org.springframework.data.neo4j.core.DatabaseSelectionProvider;
import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.data.neo4j.core.Neo4jMappingContext;
import org.springframework.data.neo4j.core.Neo4jTemplate;
import org.springframework.data.neo4j.core.transaction.Neo4jTransactionManager;

@Configuration(proxyBeanMethods = false)
public class AuditNeo4jConfiguration {

    @Bean("auditDatabaseSelectionProvider")
    DatabaseSelectionProvider auditDatabaseSelectionProvider() {
        return DatabaseSelectionProvider
                .createStaticDatabaseSelectionProvider("audit");
    }

    @Bean("auditNeo4jClient")
    Neo4jClient auditNeo4jClient(
            Driver driver,
            @Qualifier("auditDatabaseSelectionProvider")
            DatabaseSelectionProvider provider) {

        return Neo4jClient.with(driver)
                .withDatabaseSelectionProvider(provider)
                .build();
    }

    @Bean("auditTransactionManager")
    Neo4jTransactionManager auditTransactionManager(
            Driver driver,
            @Qualifier("auditDatabaseSelectionProvider")
            DatabaseSelectionProvider provider) {

        return Neo4jTransactionManager.with(driver)
                .withDatabaseSelectionProvider(provider)
                .build();
    }

    @Bean("auditTemplate")
    Neo4jTemplate auditTemplate(
            @Qualifier("auditNeo4jClient") Neo4jClient client,
            Neo4jMappingContext mappingContext,
            @Qualifier("auditTransactionManager")
            Neo4jTransactionManager transactionManager,
            BeanFactory beanFactory) {

        return new Neo4jTemplate(
                client,
                mappingContext,
                EntityCallbacks.create(beanFactory),
                transactionManager);
    }
}
```

Repository configuration for `audit`:

```java
@Configuration
@EnableNeo4jRepositories(
        basePackages = "com.example.audit.repository",
        neo4jTemplateRef = "auditTemplate",
        transactionManagerRef = "auditTransactionManager")
public class AuditRepositoryConfiguration {
}
```

Once configured, the bean relationships can be summarized as:

| Component | Database orders | Database audit |
|---|---|---|
| Driver | `driver` | `driver` |
| Selection provider | `ordersDatabaseSelectionProvider` | `auditDatabaseSelectionProvider` |
| Client | `ordersNeo4jClient` | `auditNeo4jClient` |
| Transaction manager | `ordersTransactionManager` | `auditTransactionManager` |
| Template | `ordersTemplate` | `auditTemplate` |
| Repository package | `com.example.orders.repository` | `com.example.audit.repository` |

When multiple beans of the same type exist, use `@Qualifier` at every injection point needing a specific bean. If you also keep Spring Boot's default auto-configuration, clearly decide which group is the default; you can mark default beans with `@Primary` or customize configuration to avoid ambiguous injections.

## 8. Calling Repository, Template, and Client in the Same Transaction

Suppose a service needs to update an order through a repository and then run a direct Cypher statement to record metadata. Both operations must use the same `orders` group.

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    private final OrderRepository orderRepository;
    private final Neo4jClient ordersClient;

    public OrderService(
            OrderRepository orderRepository,
            @Qualifier("ordersNeo4jClient") Neo4jClient ordersClient) {
        this.orderRepository = orderRepository;
        this.ordersClient = ordersClient;
    }

    @Transactional(transactionManager = "ordersTransactionManager")
    public void confirmOrder(String orderNumber) {
        Order order = orderRepository.findByOrderNumber(orderNumber)
                .orElseThrow();

        order.setStatus("CONFIRMED");
        orderRepository.save(order);

        ordersClient.query("""
                MATCH (o:Order {orderNumber: $orderNumber})
                SET o.confirmedByService = true
                """)
                .bind(orderNumber).to("orderNumber")
                .run();
    }
}
```

The service specifies `ordersTransactionManager`. The repository is bound to `ordersTemplate` and `ordersTransactionManager`; the client is built from the same Driver and provider. Therefore, queries through the repository and queries through the client can participate in the same transaction.

If you inject a different `Neo4jClient` configured for the `audit` database and call it inside an `orders` transaction, SDN detects the database mismatch. The proper design is to use `ordersNeo4jClient` for operations inside an `orders` transaction and `auditNeo4jClient` inside an `audit` transaction.

Do not open a session directly via the Driver and assume it automatically participates in a Spring transaction. If you need raw Cypher while participating in a Spring transaction, use a `Neo4jClient` configured with the same Driver and provider as the transaction manager.

## 9. When Are Multiple Drivers Needed?

If `orders` lives on cluster A while `audit` lives on cluster B, each cluster needs its own Driver. In that case, each bean group must keep the matching pair of Driver and provider:

```java
@Bean("ordersNeo4jClient")
Neo4jClient ordersNeo4jClient(
        @Qualifier("ordersDriver") Driver driver,
        @Qualifier("ordersDatabaseSelectionProvider")
        DatabaseSelectionProvider provider) {
    return Neo4jClient.with(driver)
            .withDatabaseSelectionProvider(provider)
            .build();
}

@Bean("auditNeo4jClient")
Neo4jClient auditNeo4jClient(
        @Qualifier("auditDriver") Driver driver,
        @Qualifier("auditDatabaseSelectionProvider")
        DatabaseSelectionProvider provider) {
    return Neo4jClient.with(driver)
            .withDatabaseSelectionProvider(provider)
            .build();
}
```

The corresponding transaction manager must also use the right Driver:

```java
@Bean("ordersTransactionManager")
Neo4jTransactionManager ordersTransactionManager(
        @Qualifier("ordersDriver") Driver driver,
        @Qualifier("ordersDatabaseSelectionProvider")
        DatabaseSelectionProvider provider) {
    return Neo4jTransactionManager.with(driver)
            .withDatabaseSelectionProvider(provider)
            .build();
}
```

Apply the same rule to `auditTransactionManager`. Do not use `ordersDriver` with `auditDatabaseSelectionProvider` if the `audit` database only exists on the other cluster.

A Driver's lifecycle should be managed by Spring and reused. A Driver manages a connection pool and is designed to be shared across threads. Never create a new Driver per request, repository, or query.

## 10. Dynamic Database Selection per Tenant

Some systems share the same entity model across multiple tenants, with each tenant having its own database. In that case, you can use a dynamic `DatabaseSelectionProvider` instead of creating a repository package per tenant.

Example illustrating an application-managed `TenantContext` component:

```java
@Bean
DatabaseSelectionProvider tenantDatabaseSelectionProvider(
        TenantDatabaseRegistry registry) {

    return () -> {
        String tenantId = TenantContext.requireCurrentTenant();
        String databaseName = registry.databaseFor(tenantId);

        return DatabaseSelection.byName(databaseName);
    };
}
```

`TenantDatabaseRegistry` is an application component that maps an authenticated tenant ID to a valid database name. Never use a raw string sent by the client in a header or request directly as the database name. If the tenant does not exist or is unauthorized, the provider must reject the request rather than silently falling back to the default database.

This same dynamic provider must be used by both `Neo4jClient` and `Neo4jTransactionManager`. Repositories and templates using that client/manager group will automatically select the database according to the tenant context.

### Keeping the Tenant Stable Within a Transaction

Database selection can be queried at different interaction points. If the tenant context changes mid-way, the application risks reading an entity from database A and performing the next operation on database B.

Therefore:

1. Authenticate the tenant before starting a service transaction.
2. Bind the tenant to a request/security context with a clear lifecycle.
3. Never mutate the tenant context while a transaction is running.
4. Only switch tenants at a new business boundary after the previous transaction has completed.
5. Never pass an entity read from database A to database B's template to save.

Spring Data Neo4j explicitly warns that changing databases between calls can lead to missing data, extra data, or saving entities to the wrong database. This is a critical bug in multi-tenant systems.

## 11. Database Selection in Reactive Applications

WebFlux applications or reactive repositories use a separate SPI: `ReactiveDatabaseSelectionProvider`. This interface returns `Mono<DatabaseSelection>`, not the imperative `DatabaseSelectionProvider`.

Example retrieving the tenant from the reactive security context:

```java
import org.springframework.data.neo4j.core.DatabaseSelection;
import org.springframework.data.neo4j.core.ReactiveDatabaseSelectionProvider;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import reactor.core.publisher.Mono;

@Bean
ReactiveDatabaseSelectionProvider reactiveTenantDatabaseSelectionProvider(
        TenantDatabaseRegistry registry) {

    return () -> ReactiveSecurityContextHolder.getContext()
            .map(context -> context.getAuthentication())
            .filter(authentication -> authentication.isAuthenticated())
            .map(authentication -> (TenantPrincipal) authentication.getPrincipal())
            .map(principal ->
                    DatabaseSelection.byName(
                            registry.databaseFor(principal.tenantId())))
            .switchIfEmpty(Mono.error(
                    new IllegalStateException("Tenant context is required")));
}
```

In the reactive stack, do not read the tenant using thread-local-based `SecurityContextHolder`. Use `ReactiveSecurityContextHolder` or proper context propagation to keep the tenant in the Reactor Context.

The remaining components use their reactive counterparts:

| Imperative | Reactive |
|---|---|
| `DatabaseSelectionProvider` | `ReactiveDatabaseSelectionProvider` |
| `Neo4jClient` | `ReactiveNeo4jClient` |
| `Neo4jTemplate` | `ReactiveNeo4jTemplate` |
| `Neo4jTransactionManager` | `ReactiveNeo4jTransactionManager` |
| `@EnableNeo4jRepositories` | `@EnableReactiveNeo4jRepositories` |

`@EnableReactiveNeo4jRepositories` also has `neo4jTemplateRef` and `transactionManagerRef`, pointing respectively to `ReactiveNeo4jTemplate` and `ReactiveNeo4jTransactionManager`. When configuring multiple databases, apply the same naming and pairing rules as imperative.

## 12. Separating Transactions by Database

Each `Neo4jTransactionManager` is configured for one Driver and database selection. If there are two independent databases, treat them as two separate transaction boundaries.

When two groups share one Driver, do not nest an `audit` transaction inside an `orders` transaction (or vice versa) within the same execution context. SDN synchronizes native transactions per Driver and checks the client's database selection against the active transaction. Let the first transaction finish before starting a transaction on the other database; for business flows that must write to multiple databases, prefer an outbox or a coordinator without an outer transaction spanning both steps.

Example:

```java
@Transactional(transactionManager = "ordersTransactionManager")
public void updateOrder() {
    // Operations belonging to the orders database.
}
```

```java
@Transactional(transactionManager = "auditTransactionManager")
public void writeAuditRecord() {
    // Operations belonging to the audit database.
}
```

Do not assume a single `@Transactional` annotation can atomically commit or roll back across multiple Neo4j databases. The `orders` transaction manager does not automatically enlist an `audit` transaction into a shared distributed transaction.

If a business operation must write to both databases, design explicit coordination:

- Write the primary data and an outbox event in the same transaction on the source database.
- A worker reads the outbox and writes to the target database in a separate transaction.
- Use a stable event ID to prevent duplicate processing.
- Persist processing state and apply bounded retries for transient errors.
- If a subsequent step fails, use retries or compensating actions per business rules.

This lets the system recover when one database commits successfully while the other is temporarily unavailable.

If you only need to perform two independent operations sequentially, a coordinator can call the `orders` write service so its transaction completes, and then call the `audit` write service to open a separate transaction. Do not place an outer `@Transactional` on the coordinator with either transaction manager when both groups share one Driver.

## 13. Entities and IDs Must Be Interpreted Within Database Scope

Two databases can contain entities of the same type and the same ID value. For example, both `orders` and `audit` databases may have a node with internal ID `42`. Those two nodes are two independent entities because IDs are only meaningful within their respective databases.

Avoid:

- Fetching an entity from `ordersTemplate` and saving it via `auditTemplate`.
- Using an entity's ID in database A to look up an entity in database B without an appropriate business key.
- Holding onto an entity and changing the tenant/database context before saving.
- Assuming the same mapping class implies the same record across databases.

You can share `Neo4jMappingContext` if the databases share the same entity model and conversions. If each database has a different set of entities, mappings, or conversions, declare separate mapping contexts and specify `neo4jMappingContextRef` for each repository group.

An entity loaded from a database should be processed within that same database. If data must move between databases, transfer a DTO or business payload with an explicit identifier, then create/update the target entity through the right template.

## 14. Database Management and Access Permissions

SDN only selects the database when executing queries; it does not auto-create databases or auto-grant permissions to accounts.

Before deploying, confirm:

1. The target database is created and online.
2. The Driver account has access permissions on that database.
3. Required uniqueness constraints, indexes, and schemas are deployed.
4. Database names in providers match actual names on the server.
5. Each repository group is bound to the right template and transaction manager.
6. Administrative or migration queries run under an account with appropriate privileges.

You can inspect databases in Neo4j using the administration command:

```cypher
SHOW DATABASES;
```

Database creation and lifecycle management generally belong to migrations or operational workflows. Never allow user requests to create arbitrary databases.

For multi-tenancy, the tenant-to-database registry needs an allowlist. Also restrict the Neo4j account's privileges so a tenant cannot reach an unauthorized database merely by altering a tenant ID in a request.

## 15. Testing to Catch Wrong-Database Access

Unit tests only verify that a service calls the injected repository or client. They do not prove the bean points to the right real database. Integration tests with separate databases are required.

### Testing repositories and templates

1. Prepare two databases `orders` and `audit`.
2. Create distinct markers or test data in each database.
3. Call `OrderRepository` and verify it only reads `orders` data.
4. Call `AuditRepository` and verify it only reads `audit` data.
5. Save entities via each repository and inspect the corresponding database.
6. Confirm that sharing the same ID across the two databases does not mix data.

### Testing Neo4jClient in a transaction

1. Start a service method with `ordersTransactionManager`.
2. Read or write an entity through `OrderRepository`.
3. Run Cypher through `ordersNeo4jClient`.
4. Deliberately throw an error to roll back the transaction.
5. Re-read the data and confirm both operations rolled back.

If a client whose provider selects `audit` is used inside an `orders` transaction, tests should verify the system detects the database mismatch rather than writing to the wrong database.

### Testing tenant routing

- Tenant A only reads/writes database A.
- Tenant B only reads/writes database B.
- Tenants missing from the registry are rejected.
- Requests without a tenant do not silently fall back to the default database when business logic requires a tenant.
- Tenant context does not change during a transaction.
- With WebFlux, verify the tenant is preserved when the reactive flow switches schedulers or crosses asynchronous operators.

### Testing transactions across multiple databases

If a use case writes to both `orders` and `audit`, simulate the source database committing while the target database fails. Verify that the outbox or coordination mechanism can retry without creating duplicate audit records.

## 16. Common Mistakes

| Mistake | Cause | Fix |
|---|---|---|
| Repository always reads the default database | Database or provider not configured | Configure `spring.data.neo4j.database` or a provider |
| Two repositories accidentally use the same database | Both point to the default template | Create separate templates and use `neo4jTemplateRef` |
| Repository writes to the right DB, but service transaction is wrong | Service omits transaction manager | Use `@Transactional(transactionManager = "...")` |
| `Neo4jClient` does not participate in repository transaction | Client uses a different Driver or provider | Share the same Driver and same provider with the transaction manager |
| Database mismatch error inside transaction | Client and transaction manager choose different DBs | Synchronize provider instance and tenant context |
| Entity read from DB A gets saved to DB B | Mixing entities across two databases | Keep entities in their own database; map via DTOs if needed |
| Creating one Driver per database on the same server | Confusing database with server connection | Share one Driver, create separate clients/providers |
| Using one Driver for two servers | Driver targets a single endpoint/cluster | Create a separate Driver per server |
| Invalid tenant falls back to the default database | Provider uses `undecided()` as an arbitrary fallback | Fail closed when tenant is missing or invalid |
| Tenant changes mid-transaction | Database provider returns different results as context shifts | Keep tenant fixed from start to end of transaction |
| Using `SecurityContextHolder` in reactive flow | Context is not bound to the current thread | Use `ReactiveSecurityContextHolder` |
| Expecting one `@Transactional` to commit two DBs atomically | Each DB has its own transaction manager | Use an outbox, saga, or compensation |
| SDN cannot find the database | Database not created or account lacks permissions | Create the database and grant privileges before running |
| Multiple beans of the same type cause injection errors | Specific bean not disambiguated | Use `@Qualifier` and define clear default beans |

## 17. Safe Configuration Workflow

When adding a new database to an SDN application, follow these steps in order:

1. Determine whether the database is on the current server/cluster or a different server.
2. If on the same server, reuse the Driver; if on a different server, create a dedicated Driver.
3. Verify the database exists and the account has access permissions.
4. Create a static or dynamic `DatabaseSelectionProvider`.
5. Create `Neo4jClient` using the right Driver and provider.
6. Create `Neo4jTransactionManager` using the same Driver and the same provider instance.
7. Create `Neo4jTemplate` from the corresponding client, mapping context, and transaction manager.
8. Bind repository packages using `neo4jTemplateRef` and `transactionManagerRef`.
9. Use `@Qualifier` when injecting clients, templates, or Drivers when multiple beans of the same type exist.
10. Specify the transaction manager at the service boundary.
11. Test that repositories, templates, and clients all access the right database.
12. If writing to multiple databases, design an outbox or separate coordination workflow.

## 18. Self-Check

1. Does a Neo4j Driver represent a server or a database?
2. When multiple databases reside on the same cluster, why is usually only one Driver needed?
3. What is the responsibility of `DatabaseSelectionProvider`?
4. Which repositories and templates does `spring.data.neo4j.database` affect?
5. Why does a multi-database application need multiple client/template/transaction manager groups?
6. What are `neo4jTemplateRef` and `transactionManagerRef` used for?
7. Why must `Neo4jClient` and `Neo4jTransactionManager` use the same provider instance?
8. How can a query executed through `Neo4jClient` participate in a repository's transaction?
9. Why should you not change the tenant/database context mid-transaction?
10. Which SPI does a reactive application use to select a database?
11. Why does a single transaction manager not automatically create a distributed transaction across multiple databases?
12. How do you test to catch an entity being read from one database and written to another?

Configure two databases `orders` and `audit` on the same Neo4j server. Share one Driver, create two providers, two clients, two transaction managers, and two templates. Bind two repository packages to the right template and transaction manager using `@EnableNeo4jRepositories`. Write a service that updates an order using a repository and runs additional Cypher with a client in the same transaction. Then try injecting the `audit` client into the `orders` transaction to observe the database mismatch. Finally, test tenant routing and simulate a use case writing to both databases to design how failures on one side are handled.

## References

- [Spring Data Neo4j — FAQ: Multiple databases](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
- [Spring Data Neo4j — DatabaseSelectionProvider API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/DatabaseSelectionProvider.html)
- [Spring Data Neo4j — DatabaseSelection API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/DatabaseSelection.html)
- [Spring Data Neo4j — Neo4jClient API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/Neo4jClient.html)
- [Spring Data Neo4j — Neo4jClient.Builder API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/Neo4jClient.Builder.html)
- [Spring Data Neo4j — Neo4jTransactionManager API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/transaction/Neo4jTransactionManager.html)
- [Spring Data Neo4j — EnableNeo4jRepositories API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/repository/config/EnableNeo4jRepositories.html)
- [Spring Data Neo4j — ReactiveDatabaseSelectionProvider API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/ReactiveDatabaseSelectionProvider.html)
- [Spring Data Neo4j — EnableReactiveNeo4jRepositories API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/repository/config/EnableReactiveNeo4jRepositories.html)
