# Registering Neo4jClient, Neo4jTemplate, and Neo4jTransactionManager

This lesson belongs to the **Configuration and Architecture** chapter of the **SPRING_DATA_NEO4J** module. When building a graph data layer, an application typically needs several ways to interact with the same Neo4j database: running Cypher directly, mapping nodes and relationships into entities, and managing transactions using Spring's transaction mechanism. Spring Data Neo4j provides `Neo4jClient`, `Neo4jTemplate`, and `Neo4jTransactionManager` for these three needs.

The three components must be configured consistently. They must share the same `Driver` and the same database selection strategy so repositories, the template, the client, and `@Transactional` can participate in the same transaction. With pure Java configuration, `AbstractNeo4jConfig` already provides most of this infrastructure. With Spring Boot, the starter automatically registers the required beans based on application configuration.

## 1. Role of Each Component

Before registering beans, distinguish each class's responsibility:

| Component | Responsibility | When to Use |
|---|---|---|
| `Driver` | Manages connections to the Neo4j server, the connection pool, and sessions | Foundational component shared by all other layers |
| `Neo4jClient` | Executes Cypher and maps results in an application-defined way | Custom queries, Cypher procedures, or results that do not fit a standard entity |
| `Neo4jTemplate` | Provides persistence operations and entity mapping based on the mapping context | Saving, finding, counting, and working with node entities without creating a dedicated repository |
| `Neo4jTransactionManager` | Connects Neo4j native transactions with Spring's transaction mechanism | Using `@Transactional` or `TransactionTemplate` for Neo4j operations |

`Neo4jClient` works closer to Cypher and the Java Driver. The application usually writes the query itself, binds parameters, and decides how to read each column in a record. `Neo4jTemplate` works at the domain-model level: it uses mapping metadata to convert between Java entities and graph structures. Spring Data Neo4j repositories also build on the registered template and transaction infrastructure.

`Neo4jTransactionManager` implements `PlatformTransactionManager`. Spring uses it to open, commit, or roll back Neo4j transactions when running within a managed transaction scope. It is neither a connection pool nor a replacement for `Driver`.

## 2. Registering Infrastructure with AbstractNeo4jConfig

In an imperative application without Spring Boot, the common Java configuration approach is extending `AbstractNeo4jConfig`. This base class creates components such as the mapping context, conversions, `Neo4jClient`, `Neo4jTemplate`, and the transaction manager. The application must supply a `Driver` so those beans can connect to Neo4j.

Configuration example:

```java
import java.net.URI;

import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.config.AbstractNeo4jConfig;
import org.springframework.data.neo4j.repository.config.EnableNeo4jRepositories;

@Configuration
@EnableNeo4jRepositories(
    basePackages = "com.example.graph.repository",
    neo4jTemplateRef = "neo4jTemplate",
    transactionManagerRef = "transactionManager"
)
public class Neo4jConfiguration extends AbstractNeo4jConfig {

    @Value("${app.neo4j.uri}")
    private URI uri;

    @Value("${app.neo4j.username}")
    private String username;

    @Value("${app.neo4j.password}")
    private String password;

    @Bean(destroyMethod = "close")
    @Override
    public Driver driver() {
        return GraphDatabase.driver(
            uri,
            AuthTokens.basic(username, password)
        );
    }
}
```

Externalize connection details from source code, for example in environment configuration:

```yaml
app:
  neo4j:
    uri: ${NEO4J_URI:bolt://localhost:7687}
    username: ${NEO4J_USERNAME:neo4j}
    password: ${NEO4J_PASSWORD}
```

In this example:

- `@Configuration` registers the class in the Spring application context.
- `@EnableNeo4jRepositories` specifies the package containing repositories. The `neo4jTemplateRef` and `transactionManagerRef` attributes link repositories to the exact registered beans.
- `driver()` provides a shared `Driver`. `destroyMethod = "close"` instructs Spring to close the driver when the application context stops.
- `AbstractNeo4jConfig` registers the remaining infrastructure beans based on the driver and mapping context.

Do not create a new `Driver` in each service or on each repository call. The Driver is designed to be shared across the application; it manages the connection pool and should live for the lifetime of the application context.

### Selecting the Target Database

If the server uses only the default database, the provider supplied by `AbstractNeo4jConfig` is sufficient. When you need to target a specific database, override `databaseSelectionProvider()`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.data.neo4j.core.DatabaseSelection;
import org.springframework.data.neo4j.core.DatabaseSelectionProvider;

@Bean
@Override
protected DatabaseSelectionProvider databaseSelectionProvider() {
    return () -> DatabaseSelection.byName("customer-graph");
}
```

The `customer-graph` database must already exist and the connecting account must have permission to access it. This provider is used by `AbstractNeo4jConfig` to configure both the client and the transaction manager. If you manually create replacement beans, pass the same provider to both components to prevent queries and transactions from targeting two different databases.

## 3. Beans Registered in the Application Context

When extending `AbstractNeo4jConfig`, the application does not need to manually instantiate each component in a basic setup. The main beans provided are as follows:

| Bean Name | Exposed Bean Type | Role |
|---|---|---|
| `driver` | `Driver` | Connects to Neo4j; supplied by the application |
| `neo4jClient` | `Neo4jClient` | Executes Cypher and maps records |
| `neo4jTemplate` | `Neo4jOperations` (implemented by `Neo4jTemplate`) | Entity operations and graph mapping |
| `transactionManager` | `PlatformTransactionManager` (implemented by `Neo4jTransactionManager`) | Manages Neo4j transactions |
| `neo4jMappingContext` | `Neo4jMappingContext` | Entity mapping metadata |
| `neo4jConversions` | `Neo4jConversions` | Custom data type conversions |
| `databaseSelectionProvider` | `DatabaseSelectionProvider` | Selects the database for operations |

The `neo4jTemplate(...)` method in the base configuration exposes the `Neo4jOperations` abstraction; the created bean instance is `Neo4jTemplate`. Therefore, you can inject `Neo4jOperations` to depend on the general contract without coupling services to the concrete implementation.

Similarly, the `transactionManager(...)` method exposes the `PlatformTransactionManager` type, while the created implementation for Neo4j is `Neo4jTransactionManager`. Application services typically only need to depend on the `PlatformTransactionManager` abstraction if constructing a `TransactionTemplate` manually.

The default bean names matter to `@EnableNeo4jRepositories`: by default, repositories look for `neo4jTemplate` and `transactionManager`. If you rename either bean, update `neo4jTemplateRef` or `transactionManagerRef` accordingly.

## 4. Configuration with Spring Boot

With Spring Boot, the `spring-boot-starter-data-neo4j` dependency activates auto-configuration for the Neo4j Driver and Spring Data Neo4j. Most applications only need to supply connection properties:

```yaml
spring:
  neo4j:
    uri: ${NEO4J_URI:bolt://localhost:7687}
    authentication:
      username: ${NEO4J_USERNAME:neo4j}
      password: ${NEO4J_PASSWORD}
  data:
    neo4j:
      database: ${NEO4J_DATABASE:neo4j}
```

Spring Boot creates the required beans for the driver, client, template, mapping, and transaction manager according to the dependency versions in use. Repositories are discovered based on the application's configured packages; if you want to specify a separate package, use `@EnableNeo4jRepositories` with appropriate parameters.

In an application already using auto-configuration, avoid declaring a duplicate set of `Driver`, `Neo4jClient`, `Neo4jTemplate`, and transaction manager beans. If customization is needed, inspect the auto-configuration conditions for your Spring Boot version and replace only the specific bean that needs changing. Never arbitrarily pair a `Neo4jClient` from one driver with a transaction manager from another driver.

## 5. Using Neo4jClient for Custom Cypher

`Neo4jClient` is suitable when you need control over the Cypher statement or want to map results into a custom structure. For example, finding a customer's name by their ID property:

```java
import java.util.Optional;

import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.stereotype.Service;

@Service
public class CustomerLookupService {

    private final Neo4jClient neo4jClient;

    public CustomerLookupService(Neo4jClient neo4jClient) {
        this.neo4jClient = neo4jClient;
    }

    public Optional<String> findName(String customerId) {
        return neo4jClient.query("""
                MATCH (c:Customer {id: $id})
                RETURN c.name AS name
                """)
            .bind(customerId).to("id")
            .fetchAs(String.class)
            .mappedBy((typeSystem, record) -> record.get("name").asString())
            .one();
    }
}
```

The application binds parameters with `.bind(...).to(...)`, avoiding concatenating input directly into Cypher strings. `fetchAs(String.class)` declares the desired result type and `mappedBy(...)` converts the value in the record into a Java type. The `one()` method returns an `Optional` because the query might not find a matching node.

For write queries that do not need to return an entity, you can use `run()`:

```java
neo4jClient.query("""
        MATCH (c:Customer {id: $id})
        SET c.name = $name
        """)
    .bind(customerId).to("id")
    .bind(newName).to("name")
    .run();
```

`Neo4jClient` does not automatically turn every Cypher result into a domain entity the way the template does. When mapping complex results, provide an appropriate mapper or consider using `Neo4jTemplate` or a repository.

## 6. Using Neo4jTemplate for Entity Operations

`Neo4jTemplate` provides high-level persistence operations and uses Spring Data Neo4j's mapping metadata. When injected via the `Neo4jOperations` interface, a service can save entities, find by ID, or count entities:

```java
import java.util.Optional;

import com.example.graph.domain.Customer;
import org.springframework.data.neo4j.core.Neo4jOperations;
import org.springframework.stereotype.Service;

@Service
public class CustomerGraphService {

    private final Neo4jOperations neo4jTemplate;

    public CustomerGraphService(Neo4jOperations neo4jTemplate) {
        this.neo4jTemplate = neo4jTemplate;
    }

    public Customer save(Customer customer) {
        return neo4jTemplate.save(customer);
    }

    public Optional<Customer> findById(String id) {
        return neo4jTemplate.findById(id, Customer.class);
    }

    public long countCustomers() {
        return neo4jTemplate.count(Customer.class);
    }
}
```

The ID type passed to `findById` must match the `@Id` property of the `Customer` entity. The template fits well when you need entity operations without creating a repository solely for a few basic actions. Repositories remain the better choice when you want a clear domain-level data access API, derived queries, or `@Query` methods organized around an aggregate.

## 7. Managing Transactions with Neo4jTransactionManager

`Neo4jTransactionManager` connects Neo4j native transactions with Spring's transaction abstraction. When a service method is annotated with `@Transactional`, Spring opens a transaction before executing the method and commits when the method completes normally. If an error occurs that matches rollback rules, the transaction is rolled back.

Example combining a repository and the client in the same service:

```java
import com.example.graph.repository.CustomerRepository;
import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CustomerService {

    private final CustomerRepository customerRepository;
    private final Neo4jClient neo4jClient;

    public CustomerService(
            CustomerRepository customerRepository,
            Neo4jClient neo4jClient) {
        this.customerRepository = customerRepository;
        this.neo4jClient = neo4jClient;
    }

    @Transactional
    public void renameCustomer(String id, String newName) {
        customerRepository.findById(id)
            .orElseThrow(() -> new IllegalArgumentException("Customer not found"));

        neo4jClient.query("""
                MATCH (c:Customer {id: $id})
                SET c.name = $name
                """)
            .bind(id).to("id")
            .bind(newName).to("name")
            .run();
    }
}
```

Reads via the repository and writes via `Neo4jClient` can participate in the same Spring-managed transaction when they share the configured driver, database selection, and transaction manager. If the write query fails and the error triggers a transaction rollback, changes within that transaction are reverted.

`@Transactional` operates through a Spring proxy. Calls must pass through the proxy for a transaction to start; one method calling another method on the same object (self-invocation) or calling a private method does not automatically start a new transaction just because the target method has the annotation. For internal flows needing explicit control, you can use `TransactionTemplate`.

### Using TransactionTemplate

`TransactionTemplate` is useful when you need to define a transaction boundary within a code block or inside a method not invoked through a proxy:

```java
import org.springframework.stereotype.Service;
import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

@Service
public class CustomerMaintenanceService {

    private final TransactionTemplate transactionTemplate;
    private final Neo4jClient neo4jClient;

    public CustomerMaintenanceService(
            PlatformTransactionManager transactionManager,
            Neo4jClient neo4jClient) {
        this.transactionTemplate = new TransactionTemplate(transactionManager);
        this.neo4jClient = neo4jClient;
    }

    public void deactivateCustomer(String id) {
        transactionTemplate.executeWithoutResult(status -> {
            neo4jClient.query("""
                    MATCH (c:Customer {id: $id})
                    SET c.active = false
                    """)
                .bind(id).to("id")
                .run();
        });
    }
}
```

If the application has multiple `PlatformTransactionManager` beans, inject the right manager with `@Qualifier` or configure explicit bean names. In that case, `@Transactional(transactionManager = "...")` must also point to the exact bean name. Repositories can declare `transactionManagerRef` in `@EnableNeo4jRepositories` to use the Neo4j-specific transaction manager.

## 8. Ensuring Client and Transaction Manager Share the Same Configuration

A common configuration mistake is having `Neo4jClient` and `Neo4jTransactionManager` use different `Driver` or `DatabaseSelectionProvider` instances. When that happens, a query may fail to join an open transaction, or the query and transaction may target different databases.

When manually managing replacement beans (in a standalone configuration, without duplicating beans inherited from `AbstractNeo4jConfig`), pass the same dependencies:

```java
import org.neo4j.driver.Driver;
import org.springframework.context.annotation.Bean;
import org.springframework.data.neo4j.core.DatabaseSelectionProvider;
import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.data.neo4j.core.transaction.Neo4jTransactionManager;
import org.springframework.transaction.PlatformTransactionManager;

@Bean
public Neo4jClient neo4jClient(
        Driver driver,
        DatabaseSelectionProvider databaseSelectionProvider) {
    return Neo4jClient.create(driver, databaseSelectionProvider);
}

@Bean
public PlatformTransactionManager transactionManager(
        Driver driver,
        DatabaseSelectionProvider databaseSelectionProvider) {
    return new Neo4jTransactionManager(driver, databaseSelectionProvider);
}
```

This configuration snippet illustrates that both components must use the same `Driver` and provider. In an application already extending `AbstractNeo4jConfig`, you do not need to re-declare these two beans unless customization is required; the base configuration already creates them and wires the shared dependencies. If you manually manage `Neo4jTemplate`, ensure it uses the `Neo4jClient` and `Neo4jMappingContext` from the same infrastructure set.

Neo4j supports multiple databases. If a transaction targets database A, client operations participating in that transaction must also use the same database selection. Do not arbitrarily switch database selection mid-flight within a single transaction.

## 9. When the Application Has Multiple Data Sources

An application can use both Neo4j and a relational database. Each resource type needs its corresponding transaction manager. For example, `JpaTransactionManager` manages JPA transactions, while `Neo4jTransactionManager` manages Neo4j transactions.

Placing two annotations or calling two repositories inside the same method does not automatically create a distributed transaction spanning both systems. The Neo4j Java Driver transaction managed by `Neo4jTransactionManager` is a native Neo4j transaction; do not assume it automatically participates in an XA/JTA transaction alongside a relational database. If business logic must coordinate multiple data sources, design an appropriate coordination mechanism—typically an outbox/saga pattern with compensation and retries. A local transaction manager cannot roll back a resource controlled by another manager.

When multiple transaction managers exist:

- Give beans clear names and use `@Qualifier` when injecting.
- Specify the manager in `@Transactional(transactionManager = "neo4jTransactionManager")` if the Neo4j bean has that name.
- Configure `transactionManagerRef` on `@EnableNeo4jRepositories` to match the actual bean name.
- Define data consistency boundaries between Neo4j and the relational database; consider publishing post-commit events or using an outbox when asynchronous synchronization is needed.

## 10. Verifying the Configuration

After configuring the components, you can verify the application context and transaction behavior through integration tests using the Neo4j test harness or Testcontainers.

Points to verify:

1. The application context starts cleanly and only one `Driver` bean is used by the intended Neo4j infrastructure.
2. Beans exist for `Neo4jClient`, `Neo4jOperations`/`Neo4jTemplate`, and `PlatformTransactionManager` implemented by `Neo4jTransactionManager`.
3. Repositories are discovered in the right package and use the expected `neo4jTemplateRef` and `transactionManagerRef`.
4. A `Neo4jClient` query binds parameters successfully and returns the expected data type.
5. `Neo4jTemplate.save(...)` and `findById(...)` map entities consistently with the mapping context.
6. A `@Transactional` service method can combine a repository and `Neo4jClient` within the same transaction.
7. When an error is intentionally thrown after a write operation inside a transaction, data rolls back as expected.
8. When the application context shuts down, the driver is closed properly according to its lifecycle.

Do not merely check that beans exist. A configuration can start up successfully yet still behave incorrectly if repositories reference the wrong template, the client targets a different database, or the transaction manager manages the wrong driver.

## 11. Imperative and Reactive Scopes

This lesson focuses on the imperative APIs: `Neo4jClient`, `Neo4jTemplate`, and `Neo4jTransactionManager`. If your application uses the reactive stack, use the corresponding components such as `ReactiveNeo4jClient`, `ReactiveNeo4jTemplate`, and `ReactiveNeo4jTransactionManager`, and keep transactions within the same reactive pipeline. Do not mix imperative APIs with a reactive transaction manager in a single execution flow and expect them to share a transaction automatically.

## 12. Configuration Guidelines

- Use a single shared `Driver` singleton in the application context and close it when the application shuts down.
- Let `AbstractNeo4jConfig` or Spring Boot auto-configuration create the client, template, and transaction manager in standard setups.
- Use `Neo4jClient` when you need custom Cypher and deliberate record mapping.
- Use `Neo4jTemplate` when you need entity operations backed by mapping metadata without creating a dedicated repository.
- Use `Neo4jTransactionManager` through `@Transactional` or `TransactionTemplate` to manage Neo4j transactions.
- Keep the same `Driver` and `DatabaseSelectionProvider` across the client and transaction manager.
- When multiple transaction managers exist, explicitly specify which bean is used on services and repositories.
- Do not treat a Neo4j transaction as a distributed transaction spanning other systems.

When these three components are registered properly and share the same connection configuration, the application can coordinate Cypher queries, entity operations, and transactions within a unified data architecture. This keeps the persistence layer's boundaries clear while still supporting repositories, the template, and custom queries.

## References

- [Spring Data Neo4j – AbstractNeo4jConfig API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/config/AbstractNeo4jConfig.html)
- [Spring Data Neo4j – Neo4jTransactionManager API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/transaction/Neo4jTransactionManager.html)
- [Spring Data Neo4j – FAQ and configuration examples](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
- [Spring Data Neo4j – EnableNeo4jRepositories API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/repository/config/EnableNeo4jRepositories.html)
