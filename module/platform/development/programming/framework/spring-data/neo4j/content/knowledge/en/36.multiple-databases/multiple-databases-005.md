# Using Multiple Drivers or Transaction Managers When Connecting to Multiple Systems

## Lesson Objectives

After this lesson, you will be able to:

- Distinguish between multiple databases inside the same Neo4j server and multiple independent Neo4j servers or endpoints.
- Decide when to use a single `Driver` with `DatabaseSelectionProvider` versus when multiple `Driver` instances are needed.
- Declare multiple named `Driver`, `Neo4jClient`, `Neo4jTemplate`, and `Neo4jTransactionManager` beans.
- Bind each repository group to the right template, mapping context, and transaction manager.
- Select a transaction manager via `@Transactional` and avoid injecting the wrong bean when multiple beans of the same type exist.
- Understand atomicity limits when a business operation writes to multiple databases or multiple systems.
- Identify the corresponding configuration for reactive repositories.

## 1. Identify the Right Problem Before Creating Multiple Drivers

An application can access multiple graph databases in different ways. Distinguish between three scenarios:

| Scenario | Typical Appropriate Configuration |
| --- | --- |
| Multiple differently named databases on the same Neo4j server | One `Driver`; select database via `spring.data.neo4j.database` or `DatabaseSelectionProvider` |
| Multiple Neo4j servers, clusters, endpoints, or independent credential sets | Each endpoint needs a separate `Driver`; each repository group binds to its corresponding client, template, and transaction manager |
| Neo4j alongside another database system such as PostgreSQL or MongoDB | Use a separate transaction manager for each technology; clearly define transaction boundaries and coordination |

Do not create additional Drivers merely because one Neo4j server hosts multiple databases. A Driver connects to a server/cluster; the database name is selected at the session or transaction level.

Conversely, if the application connects to two independent Neo4j endpoints—for example, one server holding catalog data and another holding order data—two Drivers give each connection its own URI, credentials, pool, and lifecycle.

## 2. When to Use One Driver with Multiple Databases?

Neo4j supports multiple databases within a single DBMS. If all repositories and templates in the application use one fixed database, you can configure it in Spring Boot:

```yaml
spring:
  neo4j:
    uri: bolt://neo4j.internal:7687
    authentication:
      username: app
      password: ${NEO4J_PASSWORD}
  data:
    neo4j:
      database: catalog
```

With this configuration, SDN repositories and templates use the `catalog` database. SDN does not auto-create the database; the database must be provisioned beforehand via administration tools or migrations.

If you need to select a database per tenant or per request, you can provide an imperative `DatabaseSelectionProvider` or a reactive `ReactiveDatabaseSelectionProvider`. The provider returns the `DatabaseSelection` corresponding to the target database.

Example provider selecting a fixed database:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.core.DatabaseSelection;
import org.springframework.data.neo4j.core.DatabaseSelectionProvider;

@Configuration
class CatalogDatabaseSelectionConfiguration {

    @Bean
    DatabaseSelectionProvider catalogDatabaseSelectionProvider() {
        return () -> DatabaseSelection.byName("catalog");
    }
}
```

In custom client and transaction manager configuration, pass the same provider:

```java
@Bean("catalogClient")
Neo4jClient catalogClient(
        @Qualifier("sharedDriver") Driver driver,
        @Qualifier("catalogDatabaseSelectionProvider")
        DatabaseSelectionProvider selectionProvider) {

    return Neo4jClient.with(driver)
        .withDatabaseSelectionProvider(selectionProvider)
        .build();
}

@Bean("catalogTransactionManager")
Neo4jTransactionManager catalogTransactionManager(
        @Qualifier("sharedDriver") Driver driver,
        @Qualifier("catalogDatabaseSelectionProvider")
        DatabaseSelectionProvider selectionProvider) {

    return new Neo4jTransactionManager(driver, selectionProvider);
}
```

If another repository group uses the `orders` database on the same server, you can create a separate provider, client, and transaction manager for that database while still sharing the same Driver. The client and transaction manager for the same repository group must receive the same provider so the database is chosen consistently within a transaction.

The database is determined when the transaction starts. Do not change the database selection between repository calls within the same transaction. Also do not mix entities loaded from one database with entities persisted to another database as if they belonged to the same graph.

## 3. When Are Multiple Drivers Needed?

Use multiple Drivers when the connections are genuinely distinct, such as:

- Two Neo4j servers with different URIs.
- Two independent clusters or environments.
- Two separate credential sets or access permission scopes.
- One connection to a production system and another to a historical archive system.
- The application needs separate connection pools, timeouts, routing, or TLS configuration per endpoint.

Each Driver manages its own connections and connection pool. Drivers are designed to be long-lived and shared across components; never create a new Driver per request or per repository method.

Example configuration for two connections:

```yaml
app:
  neo4j:
    catalog:
      uri: ${CATALOG_NEO4J_URI}
      username: ${CATALOG_NEO4J_USERNAME}
      password: ${CATALOG_NEO4J_PASSWORD}
    orders:
      uri: ${ORDERS_NEO4J_URI}
      username: ${ORDERS_NEO4J_USERNAME}
      password: ${ORDERS_NEO4J_PASSWORD}
```

The two endpoints may belong to the same environment or reside in different systems. Configuration names `catalog` and `orders` help identify each connection in the Spring context.

## 4. Declaring Multiple Drivers and SDN Infrastructure

When there are multiple beans of type `Driver`, do not inject by type alone when Spring cannot resolve a unique bean. Use `@Qualifier` to specify which Driver is passed to the client and transaction manager.

The example below illustrates two imperative graph servers. Each group has:

- Its own Driver.
- Its own Neo4jClient.
- Its own Neo4jMappingContext.
- Its own Neo4jTransactionManager.
- Its own Neo4jTemplate.

```java
import java.util.Set;

import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.data.neo4j.core.Neo4jTemplate;
import org.springframework.data.neo4j.core.convert.Neo4jConversions;
import org.springframework.data.neo4j.core.mapping.Neo4jMappingContext;
import org.springframework.data.neo4j.core.transaction.Neo4jTransactionManager;

@Configuration(proxyBeanMethods = false)
public class MultiNeo4jInfrastructureConfiguration {

    @Bean(name = "catalogDriver", destroyMethod = "close")
    Driver catalogDriver(
            @Value("${app.neo4j.catalog.uri}") String uri,
            @Value("${app.neo4j.catalog.username}") String username,
            @Value("${app.neo4j.catalog.password}") String password) {

        return GraphDatabase.driver(
            uri,
            AuthTokens.basic(username, password)
        );
    }

    @Bean(name = "ordersDriver", destroyMethod = "close")
    Driver ordersDriver(
            @Value("${app.neo4j.orders.uri}") String uri,
            @Value("${app.neo4j.orders.username}") String username,
            @Value("${app.neo4j.orders.password}") String password) {

        return GraphDatabase.driver(
            uri,
            AuthTokens.basic(username, password)
        );
    }

    @Bean
    Neo4jConversions neo4jConversions() {
        return new Neo4jConversions();
    }

    @Bean("catalogClient")
    Neo4jClient catalogClient(
            @Qualifier("catalogDriver") Driver driver) {

        return Neo4jClient.with(driver).build();
    }

    @Bean("ordersClient")
    Neo4jClient ordersClient(
            @Qualifier("ordersDriver") Driver driver) {

        return Neo4jClient.with(driver).build();
    }

    @Bean("catalogTransactionManager")
    Neo4jTransactionManager catalogTransactionManager(
            @Qualifier("catalogDriver") Driver driver) {

        return new Neo4jTransactionManager(driver);
    }

    @Bean("ordersTransactionManager")
    Neo4jTransactionManager ordersTransactionManager(
            @Qualifier("ordersDriver") Driver driver) {

        return new Neo4jTransactionManager(driver);
    }

    @Bean("catalogMappingContext")
    Neo4jMappingContext catalogMappingContext(
            Neo4jConversions conversions) {

        Neo4jMappingContext context =
            new Neo4jMappingContext(conversions);

        context.setInitialEntitySet(Set.of(
            Product.class,
            Category.class
        ));

        return context;
    }

    @Bean("ordersMappingContext")
    Neo4jMappingContext ordersMappingContext(
            Neo4jConversions conversions) {

        Neo4jMappingContext context =
            new Neo4jMappingContext(conversions);

        context.setInitialEntitySet(Set.of(
            PurchaseOrder.class,
            OrderLine.class
        ));

        return context;
    }

    @Bean("catalogTemplate")
    Neo4jTemplate catalogTemplate(
            @Qualifier("catalogClient") Neo4jClient client,
            @Qualifier("catalogMappingContext")
            Neo4jMappingContext mappingContext,
            @Qualifier("catalogTransactionManager")
            Neo4jTransactionManager transactionManager) {

        return new Neo4jTemplate(
            client,
            mappingContext,
            transactionManager
        );
    }

    @Bean("ordersTemplate")
    Neo4jTemplate ordersTemplate(
            @Qualifier("ordersClient") Neo4jClient client,
            @Qualifier("ordersMappingContext")
            Neo4jMappingContext mappingContext,
            @Qualifier("ordersTransactionManager")
            Neo4jTransactionManager transactionManager) {

        return new Neo4jTemplate(
            client,
            mappingContext,
            transactionManager
        );
    }
}
```

The `Product`, `Category`, `PurchaseOrder`, and `OrderLine` entities are application domain classes mapped with the corresponding SDN annotations. Each mapping context should know the entities belonging to the graph domain it manages.

Several important configuration rules:

- `catalogClient` and `catalogTransactionManager` must use the same `catalogDriver` bean.
- `ordersClient` and `ordersTransactionManager` must use the same `ordersDriver` bean.
- A template must receive the client, mapping context, and transaction manager from the same group.
- Do not share a single template across two different Drivers.
- `Neo4jConversions` can be shared if both graphs use the same converter set; if mappings differ, declare separate converters/contexts.
- Driver lifecycle is managed by Spring and closed when the application context shuts down. Never close a Driver manually after each query.

In applications with more complex configuration, you can create beans in separate configuration classes per system instead of grouping everything into one class.

## 5. Binding Repository Packages to the Right Template and Transaction Manager

Declaring multiple Drivers is not enough. Spring Data needs to know which repositories use which infrastructure.

Use multiple `@EnableNeo4jRepositories` configurations and specify three references:

- `neo4jTemplateRef`: the template that executes repository operations.
- `neo4jMappingContextRef`: the mapping context containing entity metadata.
- `transactionManagerRef`: the transaction manager controlling repository operations.

Configuration for catalog:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.repository.config.EnableNeo4jRepositories;

@Configuration(proxyBeanMethods = false)
@EnableNeo4jRepositories(
    basePackages = "com.example.catalog.repository",
    neo4jTemplateRef = "catalogTemplate",
    neo4jMappingContextRef = "catalogMappingContext",
    transactionManagerRef = "catalogTransactionManager"
)
public class CatalogRepositoryConfiguration {
}
```

Configuration for orders:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.repository.config.EnableNeo4jRepositories;

@Configuration(proxyBeanMethods = false)
@EnableNeo4jRepositories(
    basePackages = "com.example.orders.repository",
    neo4jTemplateRef = "ordersTemplate",
    neo4jMappingContextRef = "ordersMappingContext",
    transactionManagerRef = "ordersTransactionManager"
)
public class OrdersRepositoryConfiguration {
}
```

The two repository packages must be kept separate so each repository is registered by only one configuration. If the same repository interface is scanned by two registrars, the application can encounter duplicate beans or repositories bound to the wrong infrastructure.

Suggested package layout:

```text
com.example
├── catalog
│   ├── domain
│   └── repository
│       └── ProductRepository.java
└── orders
    ├── domain
    └── repository
        └── PurchaseOrderRepository.java
```

Thanks to explicit references, `ProductRepository` always uses the catalog graph, while `PurchaseOrderRepository` always uses the orders graph.

## 6. Selecting the Right Transaction Manager in Services

When there are multiple `Neo4jTransactionManager` beans, do not let `@Transactional` pick a bean implicitly by default. Specify the transaction manager explicitly via the `transactionManager` or `value` attribute.

Example catalog write service:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CatalogService {

    private final ProductRepository productRepository;

    public CatalogService(ProductRepository productRepository) {
        this.productRepository = productRepository;
    }

    @Transactional(transactionManager = "catalogTransactionManager")
    public Product renameProduct(String id, String newName) {
        Product product = productRepository.findById(id)
            .orElseThrow();

        product.setName(newName);

        return productRepository.save(product);
    }
}
```

The orders write service selects the other manager:

```java
@Service
public class OrderService {

    private final PurchaseOrderRepository orderRepository;

    public OrderService(PurchaseOrderRepository orderRepository) {
        this.orderRepository = orderRepository;
    }

    @Transactional(transactionManager = "ordersTransactionManager")
    public PurchaseOrder save(PurchaseOrder order) {
        return orderRepository.save(order);
    }
}
```

The transaction manager name in the annotation must match the declared bean name. If omitted when multiple transaction managers exist, Spring may fail to resolve a unique manager or use an unintended default manager.

Repositories are also bound to a transaction manager via `transactionManagerRef`. However, in business-layer services, declaring the manager explicitly makes it clear to readers which graph the transaction covers.

## 7. Injecting Neo4jClient or Neo4jTemplate Directly

A service may use a client or template instead of a repository. When multiple beans of the same type exist, `@Qualifier` is still required.

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.stereotype.Service;

@Service
public class CatalogQueryService {

    private final Neo4jClient catalogClient;

    public CatalogQueryService(
            @Qualifier("catalogClient") Neo4jClient catalogClient) {
        this.catalogClient = catalogClient;
    }

    public long countProducts() {
        return catalogClient
            .query("MATCH (p:Product) RETURN count(p) AS total")
            .fetchAs(Long.class)
            .one()
            .orElse(0L);
    }
}
```

Similarly, if you need mapped operations via a template:

```java
@Service
public class OrderGraphService {

    private final Neo4jTemplate ordersTemplate;

    public OrderGraphService(
            @Qualifier("ordersTemplate") Neo4jTemplate ordersTemplate) {
        this.ordersTemplate = ordersTemplate;
    }
}
```

Do not inject `Neo4jClient` or `Neo4jTemplate` by type alone when multiple beans of that type exist. Binding the wrong client can make queries succeed while reading from or writing to the wrong system.

## 8. Multiple Databases on the Same Server with Different Fixed Databases per Repository Group

There is an intermediate variant between the two approaches above: a single Driver where each repository group always targets a different database on the same server.

For example:

- `catalog` uses the `catalog` database.
- `orders` uses the `orders` database.

You can create two separate `DatabaseSelectionProvider` beans while sharing one Driver:

```java
@Bean("catalogSelection")
DatabaseSelectionProvider catalogSelection() {
    return () -> DatabaseSelection.byName("catalog");
}

@Bean("ordersSelection")
DatabaseSelectionProvider ordersSelection() {
    return () -> DatabaseSelection.byName("orders");
}
```

Each group builds its client and transaction manager from the shared Driver and its corresponding provider:

```java
@Bean("catalogClient")
Neo4jClient catalogClient(
        @Qualifier("sharedDriver") Driver driver,
        @Qualifier("catalogSelection")
        DatabaseSelectionProvider selection) {

    return Neo4jClient.with(driver)
        .withDatabaseSelectionProvider(selection)
        .build();
}

@Bean("catalogTransactionManager")
Neo4jTransactionManager catalogTransactionManager(
        @Qualifier("sharedDriver") Driver driver,
        @Qualifier("catalogSelection")
        DatabaseSelectionProvider selection) {

    return new Neo4jTransactionManager(driver, selection);
}
```

The `orders` group is configured similarly with `ordersSelection`, `ordersClient`, and `ordersTransactionManager`.

This avoids creating extra connection pools when only the database name differs. Each repository group still has its own template and transaction manager to select its respective database.

## 9. Combining Neo4j with Another Database System

An application may store graphs in Neo4j and other business data in PostgreSQL, MySQL, or another system. In that case, Spring typically has multiple transaction managers, for example:

- `catalogTransactionManager`: Neo4j catalog transaction manager.
- `ordersTransactionManager`: Neo4j orders transaction manager.
- `transactionManager`: JPA or JDBC transaction manager, depending on configuration.

A `@Transactional` method selects one specific manager. That manager controls the resource it manages; it does not automatically span every database the service calls.

Example JPA service:

```java
@Transactional(transactionManager = "transactionManager")
public void updateCustomer(Customer customer) {
    customerRepository.save(customer);
}
```

Example Neo4j service:

```java
@Transactional(transactionManager = "catalogTransactionManager")
public Product saveProduct(Product product) {
    return productRepository.save(product);
}
```

If a use case writes to both Neo4j and PostgreSQL, do not assume two independent transaction managers will automatically commit or roll back as a single distributed transaction. One transaction may commit while the other fails.

For business workflows requiring cross-system consistency, consider:

- A transactional outbox to write an event in the same transaction as one data source, then publish the event to the other system.
- A saga or compensating workflow when a later step fails.
- An idempotency key so operations can be safely retried.
- Breaking the workflow into stateful, recoverable steps.

Do not use a Neo4j transaction manager to try to control JDBC/JPA transactions. Nor should you treat calling two services with `@Transactional` on different managers as a cross-database atomicity guarantee.

## 10. Transaction Limits When Writing to Multiple Neo4j Servers

Each `Neo4jTransactionManager` is bound to one Driver and the transactions/sessions of that connection. If a method needs to write to both the catalog server and the orders server, the two managers create two separate local transactions.

Example flow:

1. Write product to catalog.
2. Write product reference to orders.
3. The second step fails.

The catalog transaction may already have committed before the orders transaction fails. Spring does not automatically roll back an already committed transaction on the first server.

If the business flow must behave as a cohesive process, design intermediate states, an outbox, retries, or compensation. Do not hold a long transaction open on one server while waiting on another server or an external API.

If the data genuinely requires a shared ACID transaction, re-evaluate storage boundaries and architecture. Two independent Neo4j servers do not become a single shared transaction merely because they run in the same Spring application context.

## 11. Reactive Configuration with Multiple Connections

With reactive SDN, the separation principles remain the same as imperative, though the infrastructure types differ:

| Imperative | Reactive |
| --- | --- |
| `Neo4jClient` | `ReactiveNeo4jClient` |
| `Neo4jTemplate` | `ReactiveNeo4jTemplate` |
| `Neo4jTransactionManager` | `ReactiveNeo4jTransactionManager` |
| `@EnableNeo4jRepositories` | `@EnableReactiveNeo4jRepositories` |

`@EnableReactiveNeo4jRepositories` has `neo4jTemplateRef`, `neo4jMappingContextRef`, and `transactionManagerRef` attributes. These references must point to the corresponding reactive beans.

Example reactive transaction manager selection:

```java
@Bean("catalogReactiveTransactionManager")
ReactiveNeo4jTransactionManager catalogReactiveTransactionManager(
        @Qualifier("catalogDriver") Driver driver) {

    return new ReactiveNeo4jTransactionManager(driver);
}
```

When using reactive repositories, transactional methods must return `Mono` or `Flux` and use the appropriate reactive transaction manager:

```java
@Transactional(transactionManager = "catalogReactiveTransactionManager")
public Mono<Product> renameProduct(String id, String newName) {
    return reactiveProductRepository.findById(id)
        .switchIfEmpty(Mono.error(
            new IllegalArgumentException("Product not found")
        ))
        .flatMap(product -> {
            product.setName(newName);
            return reactiveProductRepository.save(product);
        });
}
```

Do not use the imperative `Neo4jTransactionManager` for reactive repositories. Each reactive repository group must also be bound to the right reactive template and reactive transaction manager.

## 12. Managing Connection Pools and Driver Lifecycle

A Driver maintains a connection pool and is meant to be reused throughout the application lifecycle. With multiple Drivers, each Driver has its own pool and resources.

Keep in mind:

- Never create a Driver inside a controller or service method.
- Use Spring-managed singleton beans.
- Close Drivers when the application context shuts down.
- Configure pool size, connection timeouts, and retries appropriately per endpoint.
- Monitor each Driver's pool separately; total connections can grow quickly when connecting to multiple servers.
- Use a secret manager or environment variables to supply credentials.
- Grant only the minimum required database privileges to each Driver.
- Name beans to reflect the system and purpose they serve.

Do not add `@Primary` arbitrarily just to silence errors about multiple beans of the same type. If there is a true default connection, you can mark it primary, but repositories and services should still use explicit references to avoid hitting the wrong database.

## 13. Testing Multi-Database Configurations

Integration tests must prove that repositories actually connect to the intended graph. Simply verifying that the Spring context starts up is not enough.

Checks to include:

1. Spin up two Neo4j test databases or two independent test containers.
2. Write a node through the catalog repository.
3. Write a different node through the orders repository.
4. Read back through each repository and confirm the data is present.
5. Query through the other repository and confirm the other graph's data is not visible.
6. Test that services use the right `@Transactional` manager by triggering an error and verifying rollback on the target database.
7. Verify Drivers are closed on context shutdown if custom lifecycle configuration is used.

If both databases live on the same server, you can use two database names and one Driver with separate providers. If testing two independent servers, use two test containers or isolated endpoints to verify Driver separation.

## 14. Common Mistakes

| Mistake | Cause | Fix |
| --- | --- | --- |
| Unnecessarily creating multiple Drivers for databases on the same server | Confusing database name with server endpoint | Use one Driver and `DatabaseSelectionProvider` |
| Multiple Drivers injected by type alone | Spring cannot resolve a unique bean | Use `@Qualifier` |
| Client and transaction manager use two different Drivers | Transaction resources do not match the client | Share the same Driver bean within a group |
| Two repository configs scan the same package | Repositories registered twice or bound to wrong infrastructure | Separate packages and set `basePackages` clearly |
| Forgetting `neo4jTemplateRef` | Repository may fall back to default template | Point to the template for the right Driver |
| Forgetting `transactionManagerRef` | Repository may fall back to default transaction manager | Specify the manager per repository group |
| Mapping context missing relevant entities | SDN lacks metadata to map the graph | Declare the full initial entity set |
| `@Transactional` omits manager name | Wrong manager used or ambiguity error | Set `transactionManager` explicitly |
| Using one manager for two Drivers | Manager only synchronizes transactions of its configured Driver | Create a separate manager per Driver |
| Assuming two managers create an atomic cross-server transaction | Local transactions commit independently | Use an outbox, saga, or compensation |
| Using imperative manager with reactive repositories | Execution models are incompatible | Use reactive client/template/manager |
| Creating a Driver per request | Opens multiple pools, wasting resources and connections | Use a singleton Driver bean |
| Sharing identical credentials across all systems | Access permissions are not isolated | Grant least-privilege credentials per endpoint |
| Changing database selection mid-transaction | Operations may target different graphs | Select a stable database at transaction start |

## 15. Multi-Connection Design Workflow

When adding a second Neo4j connection, proceed in order:

1. Determine whether it is another database on the same server or an independent endpoint.
2. If only the database name differs, prefer one Driver and database selection.
3. If endpoint/credentials/pool are independent, create a dedicated Driver.
4. Create `Neo4jClient` and `Neo4jTransactionManager` from the right Driver.
5. Create the mapping context and template for the corresponding entity group.
6. Separate repository packages and configure `@EnableNeo4jRepositories` with all required references.
7. Use `@Qualifier` in services and `transactionManager` in `@Transactional`.
8. Identify which use cases write to one database and which coordinate across multiple resources.
9. If cross-resource consistency is needed, design an outbox/saga or compensation.
10. Test the right endpoint, right database, right transaction manager, and Driver lifecycle.

## 16. Self-Check Questions

1. What is the difference between multiple databases on the same Neo4j server and multiple Neo4j servers?
2. When is a single Driver with `DatabaseSelectionProvider` sufficient?
3. Why should each independent endpoint have its own Driver?
4. Which SDN beans need to be created separately per Driver?
5. What roles do `neo4jTemplateRef` and `transactionManagerRef` play in `@EnableNeo4jRepositories`?
6. Why is `@Qualifier` needed when multiple `Driver` or `Neo4jClient` beans exist?
7. How do you select the right transaction manager with `@Transactional`?
8. Why must the client and transaction manager in the same group share the same Driver?
9. Can one transaction manager control transactions for two independent Drivers?
10. Why do two local transactions not automatically form an atomic cross-database commit?
11. When should you use a transactional outbox or saga?
12. Which client, template, and transaction manager types do reactive repositories require?
13. Why should you not create a new Driver per request?
14. What checks prove that a repository is accessing the right database?

## References

- [Spring Data Neo4j 8.1 – FAQ: Multiple databases and database selection](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
- [Spring Data Neo4j – EnableNeo4jRepositories API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/repository/config/EnableNeo4jRepositories.html)
- [Spring Data Neo4j – AbstractNeo4jConfig API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/config/AbstractNeo4jConfig.html)
- [Spring Data Neo4j – Neo4jClient API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/Neo4jClient.html)
- [Spring Data Neo4j – Neo4jTransactionManager API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/transaction/Neo4jTransactionManager.html)
- [Spring Data Neo4j – EnableReactiveNeo4jRepositories API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/repository/config/EnableReactiveNeo4jRepositories.html)
- [Spring Framework – Declarative transaction management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative.html)

## Conclusion

When connecting to multiple systems, first distinguish differently named databases on the same Neo4j server from independent endpoints. One Driver can serve multiple databases through database selection; multiple servers or independent credentials require separate Drivers.

In SDN, each repository group must be bound to the right `Neo4jClient`, `Neo4jTemplate`, mapping context, and `Neo4jTransactionManager`. Use `@Qualifier`, `neo4jTemplateRef`, `neo4jMappingContextRef`, `transactionManagerRef`, and `@Transactional(transactionManager = ...)` to make selections explicit. For reactive applications, use the corresponding reactive components.

Each transaction manager controls transactions only for the resource it manages. Writing to multiple databases or multiple servers does not automatically become a shared ACID transaction. Design an outbox, saga, or compensation when business logic needs to coordinate multiple resources. Clear bean separation, long-lived Driver management, and endpoint-accurate testing prevent misdirected writes and keep transactions well-controlled in Spring Data Neo4j applications.
