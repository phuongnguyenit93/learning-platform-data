# Manual Configuration with AbstractNeo4jConfig

Spring Data Neo4j (SDN) requires several infrastructure components to connect to Neo4j, map nodes and relationships to Java objects, execute repositories, and participate in Spring transactions. When using Spring Boot, most of these beans are auto-configured from dependencies and connection properties. In a Spring Framework application without Spring Boot, you can declare Java configuration manually by extending **AbstractNeo4jConfig**.

**AbstractNeo4jConfig** is the base configuration class for **imperative SDN**. It provides default infrastructure beans and requires the application to supply a Neo4j Java **Driver**. This keeps configuration centralized in one place: connection details, entity scanning scope, repository scanning scope, and database selection can all be controlled explicitly.

After this lesson, you will be able to:

- Explain the role of **AbstractNeo4jConfig** in a non-Boot Spring context.
- Declare a **Driver** and the annotations needed to enable repositories and transactions.
- Configure packages containing node entities and repositories.
- Select a default database and extend the configuration when the application has custom requirements.
- Troubleshoot common errors when the Spring context initializes or when the application connects to Neo4j.

## 1. When Should You Use AbstractNeo4jConfig?

You can use SDN without Spring Boot. In a plain Spring context, the application must register SDN's connection and Spring integration components itself. **AbstractNeo4jConfig** supports this scenario by providing a pre-built base configuration.

This class is appropriate when:

- The application uses Spring Framework without Spring Boot.
- The application needs full control over how the Neo4j Java Driver is created.
- Package layouts or database selection must be declared explicitly.
- The team wants explicit control over infrastructure beans instead of relying on auto-configuration.

If the application already uses Spring Boot, the **spring-boot-starter-data-neo4j** starter is usually the simpler choice. Spring Boot can auto-configure the Driver and SDN components from environment properties. Avoid manually creating duplicate beans alongside those already provided by auto-configuration, as doing so can cause conflicts or cause the application to pick up the wrong configuration.

**AbstractNeo4jConfig** serves the imperative model, where repositories and services return regular objects or collections. If the application uses reactive repositories and reactive transactions, look at **AbstractReactiveNeo4jConfig** along with **@EnableReactiveNeo4jRepositories**; do not mix both access models within the same execution flow.

## 2. Infrastructure Components Provided by the Configuration Class

SDN builds multiple access layers on top of the Neo4j Java Driver:

1. **Driver** manages connections and the connection pool to the Neo4j server.
2. **Neo4jClient** provides a lower-level API for running Cypher and working with results.
3. **Neo4jTemplate** understands entity metadata and supports operations on domain objects.
4. Repositories provide persistence and query APIs tailored to each business domain interface.

When extending **AbstractNeo4jConfig**, you supply the **Driver**; the base configuration class creates the required SDN components, including **Neo4jClient**, **Neo4jTemplate**, **Neo4jMappingContext**, **PlatformTransactionManager**, and **Neo4jBookmarkManager**. It also exposes extension points such as **DatabaseSelectionProvider**, **Neo4jConversions**, and Cypher-DSL configuration.

| Component | Role |
|---|---|
| **Driver** | Connects to Neo4j, manages the pool, and creates sessions |
| **Neo4jClient** | Executes Cypher directly; suited for low-level custom queries |
| **Neo4jTemplate** | Operates on SDN-mapped data |
| **Neo4jMappingContext** | Stores metadata about node entities and property mapping |
| **PlatformTransactionManager** | Synchronizes Neo4j transactions with Spring's transaction mechanism |
| **Neo4jBookmarkManager** | Manages bookmarks to coordinate causal consistency when working with Neo4j |
| **DatabaseSelectionProvider** | Determines which database an operation targets |

You do not need to re-declare all of these beans in a typical configuration. Let the base class create the default beans and override extension points only when you have a specific requirement. The **driver()** method is the only mandatory method to implement.

## 3. Declaring the Java Configuration

Suppose the application has the following packages:

~~~text
com.acme.graph
├── config
│   └── Neo4jManualConfiguration.java
├── domain
│   ├── Customer.java
│   └── Product.java
├── repository
│   └── CustomerRepository.java
└── service
    └── CustomerService.java
~~~

The configuration class can be written as follows:

~~~java
package com.acme.graph.config;

import java.util.Collection;
import java.util.List;

import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.PropertySource;
import org.springframework.core.env.Environment;
import org.springframework.data.neo4j.config.AbstractNeo4jConfig;
import org.springframework.data.neo4j.core.DatabaseSelectionProvider;
import org.springframework.data.neo4j.repository.config.EnableNeo4jRepositories;
import org.springframework.transaction.annotation.EnableTransactionManagement;

@Configuration
@PropertySource("classpath:neo4j.properties")
@EnableNeo4jRepositories(
    basePackages = "com.acme.graph.repository"
)
@EnableTransactionManagement
public class Neo4jManualConfiguration extends AbstractNeo4jConfig {

    private final Environment environment;

    public Neo4jManualConfiguration(Environment environment) {
        this.environment = environment;
    }

    @Bean(destroyMethod = "close")
    @Override
    public Driver driver() {
        String uri = environment.getRequiredProperty("app.neo4j.uri");
        String username = environment.getRequiredProperty("app.neo4j.username");
        String password = environment.getRequiredProperty("app.neo4j.password");

        return GraphDatabase.driver(
            uri,
            AuthTokens.basic(username, password)
        );
    }

    @Override
    protected Collection<String> getMappingBasePackages() {
        return List.of("com.acme.graph.domain");
    }

    @Bean
    @Override
    protected DatabaseSelectionProvider databaseSelectionProvider() {
        String database = environment.getProperty(
            "app.neo4j.database",
            "neo4j"
        );

        return DatabaseSelectionProvider
            .createStaticDatabaseSelectionProvider(database);
    }
}
~~~

This example uses **Environment** to read properties, avoiding hardcoding usernames or passwords in source code. **@PropertySource** loads a properties file from the classpath. The contents of **neo4j.properties** might look like:

~~~properties
app.neo4j.uri=bolt://localhost:7687
app.neo4j.username=neo4j
app.neo4j.database=neo4j
~~~

The password is read from the **app.neo4j.password** property. You can supply this property via the **APP_NEO4J_PASSWORD** environment variable or a secret manager integrated into the Spring Environment. In deployment environments, never commit passwords to the repository. The local URI value in the example is for development only; if Neo4j requires TLS or uses routing, choose the URI scheme matching your infrastructure—such as a secure or routing scheme supported by the server.

### 3.1. Why Is Each Annotation Needed?

- **@Configuration** registers this class as a Spring bean definition source.
- **@PropertySource** loads connection properties from the properties file into **Environment**.
- **@EnableNeo4jRepositories** enables scanning and proxy generation for repository interfaces in the specified packages.
- **@EnableTransactionManagement** enables proxying so **@Transactional** calls are managed by the transaction manager.
- **@Bean** registers the Driver in the Spring container. **destroyMethod = "close"** instructs Spring to close the Driver when the context shuts down.

**Driver** is an application-wide shared object with an internal connection pool. Do not create a new Driver per request or per repository method. Sessions are created per unit of work and must be closed after use; let SDN APIs manage session lifecycles when working through repositories, the template, or the client.

## 4. Declaring Entity and Repository Scan Scopes

The two scan scopes serve different purposes:

**Repository scanning** is controlled by **@EnableNeo4jRepositories**. **basePackages** points to packages containing interfaces such as **CustomerRepository**. If a repository resides outside the declared packages, Spring will not create a bean for that interface and the application may fail with a missing bean error on injection.

**Entity scanning** is controlled by **getMappingBasePackages()**. **AbstractNeo4jConfig** uses these packages to locate classes annotated with **@Node** and build metadata in **Neo4jMappingContext**. By default, the base class falls back to the package of the concrete configuration class. When entities live in other packages, override this method as shown in the example to declare their location accurately.

For example, a repository can be declared as:

~~~java
package com.acme.graph.repository;

import org.springframework.data.neo4j.repository.Neo4jRepository;

import com.acme.graph.domain.Customer;

public interface CustomerRepository
        extends Neo4jRepository<Customer, Long> {
}
~~~

If entities span multiple packages, return all packages to scan:

~~~java
@Override
protected Collection<String> getMappingBasePackages() {
    return List.of(
        "com.acme.graph.domain.customer",
        "com.acme.graph.domain.catalog"
    );
}
~~~

Do not confuse the repository scan package with the entity scan package. Repositories are data-access interfaces; entities are classes describing nodes in the graph. Both must be properly discovered by Spring Data Neo4j for the application to create repositories and map returned data.

## 5. Selecting the Database for the Application

Neo4j can host multiple databases within a single DBMS. If unspecified, SDN uses the default database configured on the Neo4j server. **DatabaseSelectionProvider** lets you specify which database SDN operations target.

In the configuration example, the provider is created with:

~~~java
DatabaseSelectionProvider.createStaticDatabaseSelectionProvider("neo4j")
~~~

This is a static selection: every operation using this provider targets the specified database. If the application only uses the default database, you can keep the default provider supplied by **AbstractNeo4jConfig** and omit the override method.

For applications that select a database per tenant or per request context, do not swap database names via ad-hoc string concatenation in Cypher. Design an appropriate **DatabaseSelectionProvider**, clearly identify the tenant data source, enforce access permissions, and ensure the selected database stays consistent throughout the entire transaction. Dynamic database selection must be designed specifically; the static provider example above does not perform tenant-based routing.

## 6. Transactions in Manual Configuration

**AbstractNeo4jConfig** provides a **PlatformTransactionManager** backed by the Driver you declare. With **@EnableTransactionManagement** enabled, Spring can apply transactions to service methods annotated with **@Transactional**.

For example, a business operation recording a purchase can wrap saving the object graph in a service-level transaction boundary:

~~~java
package com.acme.graph.service;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.acme.graph.domain.Customer;
import com.acme.graph.domain.Product;
import com.acme.graph.repository.CustomerRepository;

@Service
public class CustomerService {

    private final CustomerRepository customerRepository;

    public CustomerService(CustomerRepository customerRepository) {
        this.customerRepository = customerRepository;
    }

    @Transactional
    public Customer registerPurchase(
            Customer customer,
            Product product) {
        // Assume customer.addPurchase updates the PURCHASED
        // relationship in Customer's object graph.
        customer.addPurchase(product, 1);
        return customerRepository.save(customer);
    }
}
~~~

This example assumes the **Customer** entity has a domain method **addPurchase** to add a **PURCHASED** relationship to the object graph before saving. The repository persists the graph according to the declared mapping. For business operations involving multiple related reads or writes, place the transaction boundary in the service so operations participate in a single unit of work. If an operation inside the transaction fails and an exception propagates according to Spring's rollback rules, changes within that transaction are rolled back. This prevents partially written business state.

Not every direct Driver operation automatically joins an active Spring transaction. If you obtain the **Driver** and manually create sessions/transactions, you must understand Neo4j Java Driver transaction management and how to synchronize with the active transaction. When Spring transaction integration is required, prefer repositories, **Neo4jTemplate**, or **Neo4jClient** configured by SDN.

## 7. Extension Points of AbstractNeo4jConfig

In addition to **driver()** and **getMappingBasePackages()**, the base configuration class provides several methods to customize behavior when needed:

| Method | When to Override |
|---|---|
| **databaseSelectionProvider()** | Select a non-default database or implement a database selection policy |
| **neo4jConversions()** | Register converters for domain types requiring custom conversion |
| **cypherDslConfiguration()** | Choose a configuration or dialect for Cypher-DSL when the application uses this library |
| **getMappingBasePackages()** | Entities live outside the configuration class's default package |

Override only when there is a specific requirement. For example, if a domain property type is not mapped as desired by SDN, explore custom conversions before replacing the entire **Neo4jMappingContext**. If you only need to change the database, override **DatabaseSelectionProvider**; there is no need to rewrite **Neo4jClient** or **Neo4jTemplate**.

When advanced driver tuning is needed, the Neo4j Java Driver lets you pass a **Config** object to **GraphDatabase.driver(...)** to adjust the connection pool, timeouts, and other connection options. Choose values based on actual workload and the Neo4j server's resource limits. Do not arbitrarily inflate the connection pool, because concurrent connections also depend on server capacity and the number of application instances.

## 8. Verifying Configuration and Handling Errors

After building the Spring context, verify from infrastructure up to the data access layer:

1. Confirm the properties file is loaded and URI, username, and password have values.
2. Confirm the Driver can establish a connection to the right Neo4j server.
3. Verify the selected database exists and the account has access rights.
4. Verify entity packages are scanned and **@Node** classes have valid metadata.
5. Verify repository interfaces reside in the packages declared in **@EnableNeo4jRepositories**.
6. Run a simple read query through **Neo4jClient** or a repository to confirm the entire configuration chain.

A Cypher-level connectivity check query can be:

~~~cypher
RETURN 1 AS connectivityCheck
~~~

Common errors:

| Symptom | Causes to Check |
|---|---|
| Authentication error during connection setup | Wrong username/password, secret not loaded, or restricted account |
| Cannot connect to server | URI, port, DNS, firewall, TLS, or Neo4j server status |
| Repository bean not found | Wrong **basePackages** or **@EnableNeo4jRepositories** not enabled |
| Entity not recognized | Package in **getMappingBasePackages()** does not contain **@Node** classes |
| **@Transactional** does not take effect | Missing **@EnableTransactionManagement**, service call bypassing Spring proxy, or transaction manager not registered |
| Queries run against unexpected database | Check default database and **DatabaseSelectionProvider** |

For long-running applications, include connectivity health checks and error logs with enough context while avoiding logging passwords, tokens, or sensitive data. When the Spring context closes, the Driver must be closed to release the pool and connection resources.

## 9. Self-Check

1. Why does **AbstractNeo4jConfig** require the application to implement **driver()**?
2. Which two scanning scopes do **@EnableNeo4jRepositories** and **getMappingBasePackages()** control?
3. Which components does the base configuration class create so SDN can work with repositories and transactions?
4. When an application uses a database other than the default, what is the role of **DatabaseSelectionProvider**?
5. Why should you not create a new Neo4j **Driver** for each request?

**Practice Exercise:** Create a non-Boot Spring context for a library graph management application. Write a **LibraryNeo4jConfig** class extending **AbstractNeo4jConfig** that reads the URI and credentials from a properties file or environment variables, enables repository scanning, specifies the package containing **@Node** classes, and configures the **library** database. Create a service with a **@Transactional** method that saves an entity along with a related relationship. Finally, start the Spring context, run the query **RETURN 1 AS connectivityCheck**, and call a repository method to verify that the configuration works.

## References

- [Spring Data Neo4j Reference Documentation — Using Spring Data Neo4j without Spring Boot](https://docs.spring.io/spring-data/data-graph/docs/7.1.x/reference/html/)
- [Spring Data Neo4j API — AbstractNeo4jConfig](https://docs.spring.io/spring-data/data-neo4j/docs/current/api/org/springframework/data/neo4j/config/AbstractNeo4jConfig.html)
- [Neo4j Java Driver Manual](https://neo4j.com/docs/java-manual/current/)
