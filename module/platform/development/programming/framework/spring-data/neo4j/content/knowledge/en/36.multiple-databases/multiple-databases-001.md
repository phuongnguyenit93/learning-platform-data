# Selecting a Fixed Database with Spring Boot Configuration

A Neo4j DBMS can manage multiple databases. Each database holds one graph and has its own transaction scope. In a Spring Data Neo4j (SDN) application, if all repositories of a service always work with the same database, you can select that database directly in Spring Boot configuration.

The property to use is **spring.data.neo4j.database**. This property specifies the target database for operations managed by SDN. It is separate from **spring.neo4j.uri**, which specifies the DBMS address that the Neo4j Java Driver connects to.

For example, an order management application can connect to a server at `bolt://localhost:7687` and select the `orders` database. When this fixed configuration is applied, the application's imperative/reactive repositories and `Neo4jTemplate`/`ReactiveNeo4jTemplate` will query the `orders` database.

After this lesson, you will be able to:

- Distinguish between a Neo4j DBMS, a database, and a Bolt connection address.
- Configure the target database using `spring.data.neo4j.database`.
- Set different databases per Spring profile or environment variable.
- Understand the scope of database selection for SDN repositories and templates.
- Identify when additional configuration is needed for raw Neo4j Java Driver access.
- Verify database existence, online status, and access permissions.
- Recognize the limitations of fixed configuration when an application needs to select a database per tenant or per request.

## 1. Distinguishing Between DBMS, Database, and Driver Connection

The Neo4j Java Driver connects to a Neo4j DBMS over Bolt. A DBMS can manage one or more databases depending on the edition and deployment service.

~~~mermaid
flowchart TD
    A["Spring Boot application"] --> B["Neo4j Java Driver"]
    B -->|"Bolt URI: bolt://localhost:7687"| C["Neo4j DBMS"]
    C --> D["Database: neo4j"]
    C --> E["Database: orders"]
    C --> F["Database: reporting"]
    G["spring.data.neo4j.database = orders"] --> H["SDN database selection"]
    H --> E
~~~

Three concepts must be kept separate:

| Component | Role | Example |
|---|---|---|
| DBMS/server | Neo4j process or cluster managing databases | `localhost:7687` |
| Database | Graph that queries read from or write to | `orders` |
| Driver URI | Connection address to the DBMS | `bolt://localhost:7687` |

The URI does not necessarily indicate the target database. The Driver connects to the server; the database is determined when opening a session or when SDN selects a database for an operation. If no database is specified, Neo4j uses the default database or the user's home database configured on the server.

Therefore, for an SDN application to use a database named `orders`, you must configure the database property separately in addition to the URI.

## 2. Configuring a Fixed Database in application.yml

In `src/main/resources/application.yml`, declare:

~~~yaml
spring:
  neo4j:
    uri: bolt://localhost:7687
    authentication:
      username: neo4j
      password: ${NEO4J_PASSWORD}
  data:
    neo4j:
      database: orders
~~~

In this example:

- `spring.neo4j.uri` configures the endpoint that the Driver connects to.
- `spring.neo4j.authentication.username` and `password` configure the authentication credentials.
- `spring.data.neo4j.database` selects the `orders` database for SDN operations.

In real environments, do not hardcode passwords directly into committed configuration files. Place secrets in environment variables or a secret manager:

~~~yaml
spring:
  neo4j:
    uri: bolt://neo4j.internal:7687
    authentication:
      username: app_user
      password: ${NEO4J_PASSWORD}
  data:
    neo4j:
      database: orders
~~~

Spring Boot supports configuring the same properties using a `.properties` file:

~~~properties
spring.neo4j.uri=bolt://localhost:7687
spring.neo4j.authentication.username=neo4j
spring.neo4j.authentication.password=secret
spring.data.neo4j.database=orders
~~~

Do not use `spring.neo4j.database` for SDN database selection. The exact property name is `spring.data.neo4j.database`.

## 3. Using Environment Variables in Deployment

Spring Boot supports relaxed binding, so you can override configuration with environment variables:

~~~text
SPRING_NEO4J_URI=bolt://neo4j.internal:7687
SPRING_NEO4J_AUTHENTICATION_USERNAME=app_user
SPRING_NEO4J_AUTHENTICATION_PASSWORD=secret-from-secret-store
SPRING_DATA_NEO4J_DATABASE=orders
~~~

Setting `SPRING_DATA_NEO4J_DATABASE=orders` in the runtime environment selects the database without changing the configuration files packaged with the application.

Environment variables can be supplied by Docker Compose, Kubernetes Secret/ConfigMap, deployment systems, or cloud platforms. For passwords, use your platform's secret management mechanism.

## 4. Selecting a Database by Spring Profile

An application can use a separate database in each environment:

~~~yaml
# application-dev.yml
spring:
  data:
    neo4j:
      database: orders_dev
~~~

~~~yaml
# application-prod.yml
spring:
  data:
    neo4j:
      database: orders
~~~

Activate a profile at runtime:

~~~text
SPRING_PROFILES_ACTIVE=prod
~~~

When the `prod` profile is active, Spring Boot loads the corresponding configuration and SDN uses the `orders` database. In the dev environment, the `dev` profile selects `orders_dev`.

Profiles help separate data between development, testing, and production environments. Make sure the corresponding database already exists in each environment; changing the name in YAML does not automatically create a new database.

## 5. Which SDN Components Use the Selected Database

Spring Data Neo4j provides a database selection mechanism for repositories and templates. When `spring.data.neo4j.database` is configured in Spring Boot, queries executed through imperative and reactive repositories, as well as SDN templates, run against the specified database.

| Component | Target Database |
|---|---|
| `Neo4jRepository` | Configured fixed database |
| `ReactiveNeo4jRepository` | Configured fixed database |
| `Neo4jTemplate` | Configured fixed database |
| `ReactiveNeo4jTemplate` | Configured fixed database |
| SDN-configured `Neo4jClient` | Uses the SDN infrastructure's database selection provider |
| SDN-configured `ReactiveNeo4jClient` | Uses the corresponding reactive database selection provider |

Repository example:

~~~java
import java.util.Optional;

import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface OrderRepository
        extends Neo4jRepository<Order, Long> {

    Optional<Order> findByOrderCode(String orderCode);
}
~~~

The repository does not need to pass the database name into each method:

~~~java
Order order = orderRepository.findByOrderCode("ORD-2026-001")
    .orElseThrow();
~~~

SDN uses the database selected from the configuration to execute the query. Similarly, `Neo4jTemplate` and `Neo4jClient` provided by the SDN infrastructure use the database selection provider configured in the application context.

For an application using a fixed database, you do not need to create a custom `DatabaseSelectionProvider` just to repeat the database name from YAML. A custom provider bean can change or override how databases are selected, so only add a provider when you genuinely need custom selection logic.

## 6. Database Configuration Does Not Create the Database in Neo4j

`spring.data.neo4j.database` only selects the database name for SDN to access. Spring Data Neo4j does not automatically create that database.

Before starting the application, ensure that:

- A database exists with the exact configured name.
- The database is in the online state.
- The application account has access permissions to the database.
- The database is compatible with the Neo4j version and the features the application uses.

You can check existing databases using Cypher:

~~~cypher
SHOW DATABASES
~~~

Administrative command to create a database in self-managed Neo4j Enterprise:

~~~cypher
CREATE DATABASE orders IF NOT EXISTS
~~~

Database administration commands must be executed by an account with appropriate privileges. The ability to create multiple databases also depends on the edition and Neo4j service being used. Neo4j Community Edition currently supports exactly one standard database; Enterprise Edition supports multiple standard databases. Some managed services have their own administrative restrictions.

If the database does not exist, is stopped, or the account lacks permissions, repository operations may fail when the Driver opens a session or runs a query. Changing the name in `application.yml` does not replace the database provisioning and permission-granting step.

## 7. Fixed Database and Transactions

In an SDN application using a fixed database, repository operations within the same service transaction work against the configured database:

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    private final OrderRepository orderRepository;
    private final CustomerRepository customerRepository;

    public OrderService(
            OrderRepository orderRepository,
            CustomerRepository customerRepository) {
        this.orderRepository = orderRepository;
        this.customerRepository = customerRepository;
    }

    @Transactional
    public Order createOrder(Order order) {
        customerRepository.findById(order.getCustomerId())
            .orElseThrow();

        return orderRepository.save(order);
    }
}
~~~

Both repositories use the database selected by the SDN configuration. The transaction manager synchronizes the Neo4j transaction for that database.

A Neo4j transaction belongs to a single database. You cannot use a regular transaction to atomically commit changes across multiple different databases. If a use case needs to write to multiple databases, you must design separate transaction boundaries and coordination mechanisms, such as a saga or outbox depending on the business logic.

This is why fixed database configuration fits when one application or one deployment is responsible for one primary graph. It also helps avoid accidentally mixing entities read from one database with entities written to another database.

## 8. Accessing with the Raw Neo4j Java Driver

The `spring.data.neo4j.database` property is for database selection in the Spring Data Neo4j infrastructure. If you open a session directly using the Neo4j Java Driver, specify the database directly via `SessionConfig`:

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

public void writeAuditRecord(Driver driver) {
    SessionConfig config = SessionConfig.builder()
        .withDatabase("orders")
        .build();

    try (Session session = driver.session(config)) {
        session.executeWrite(tx ->
            tx.run(
                "CREATE (:AuditRecord {event: $event})",
                java.util.Map.of("event", "ORDER_CREATED")
            ).consume()
        );
    }
}
~~~

Sessions opened directly via the Driver do not automatically read `spring.data.neo4j.database`. If `SessionConfig.withDatabase(...)` is omitted, the Driver uses the default/home database determined by the server.

If you need custom Cypher while still wanting to use SDN-managed database selection and transactions, prefer injecting the Spring-configured `Neo4jClient` or `ReactiveNeo4jClient` instead of opening a Driver session yourself.

## 9. Verifying Which Database the Application Accesses

You can check from Neo4j Browser or cypher-shell:

~~~cypher
SHOW DATABASES
~~~

To confirm the current database of a session, run:

~~~cypher
CALL db.info() YIELD name
RETURN name
~~~

The result must match the `spring.data.neo4j.database` value of the active profile. You can run the same statement through `Neo4jClient`:

~~~java
String databaseName = neo4jClient.query("""
        CALL db.info() YIELD name
        RETURN name
        """)
    .fetchAs(String.class)
    .mappedBy((typeSystem, record) ->
        record.get("name").asString()
    )
    .one()
    .orElseThrow();
~~~

In integration tests, you should create identifiable data in the target database and call the repository to verify. Do not only verify that the application starts up successfully, because connecting to the DBMS does not prove that repositories are using the right database.

## 10. Notes on the Spring Boot Actuator Health Indicator

The Neo4j Java Driver connects to the DBMS and is not permanently bound to a single database. SDN's database selection information lives at the Spring Data layer. Therefore, Spring Boot's default Neo4j health indicator may check the server's default database instead of the database configured with `spring.data.neo4j.database`.

If the application account has permissions on the `orders` database but lacks permissions on the default `neo4j` database, the default health check may report an error even though SDN queries to `orders` still work.

When encountering this situation:

- Check the logs to distinguish a DBMS connection failure from a permission error on the default database.
- Verify queries directly through an SDN repository or `Neo4jClient`.
- Consider granting appropriate permissions on the default database if security policy permits.
- If you need an accurate health check for the SDN database, implement a health contributor that is aware of the database selection provider.

You should not conclude that the application database is down solely from a health check that does not use the same database selection.

## 11. When Fixed Configuration Is No Longer Appropriate

`spring.data.neo4j.database` applies a fixed selection for the SDN infrastructure in the application context. This is appropriate when each deployment serves only one database.

If the application needs to select a database per tenant, user, or request, a single static configuration value is not enough. Spring Data Neo4j provides `DatabaseSelectionProvider` for imperative and `ReactiveDatabaseSelectionProvider` for reactive to select the database based on context.

Do not try to mutate the configured database name after each request or arbitrarily swap the provider between operations. SDN queries the database selection before interactions; changing the selection between transactions can cause entities read from one database to be written to another database.

For multi-tenant scenarios, clearly design:

- How to authenticate the tenant and determine the valid database.
- How to keep the selection consistent throughout the entire transaction.
- How to restrict a tenant from accessing another tenant's database.
- How to manage connections, transactions, and migrations across multiple databases.
- How to handle a use case that requires coordinating data between databases.

## 12. Common Mistakes

**Using the wrong property.** `spring.neo4j.uri` configures the Driver endpoint; `spring.data.neo4j.database` selects the database for SDN. Do not replace this property with `spring.neo4j.database`.

**Assuming the database name is in the Bolt URI.** The URI specifies the DBMS. SDN selects the database separately via the database selection provider.

**Assuming Spring Data Neo4j automatically creates the database.** The database must be provisioned beforehand and be online.

**Forgetting profile database overrides.** The application might accidentally write to the dev database if the production profile is not activated or configuration is overridden.

**Assuming all Driver access uses the SDN property.** Sessions opened directly via the Driver require `SessionConfig.withDatabase(...)`.

**Creating multiple unnecessary transaction managers or providers.** Spring Boot already auto-configures standard SDN infrastructure. Only add a custom provider when you have custom database selection logic.

**Confusing that one transaction can span multiple databases.** A Neo4j transaction is scoped to a single database; multiple databases require a different coordination mechanism.

**Health check inspecting the default database.** The default health indicator may not be aware of SDN's database selection; verify the target database directly.

## 13. Self-Check

1. How do `spring.neo4j.uri` and `spring.data.neo4j.database` differ?
2. Why can a Neo4j DBMS have multiple databases while the Driver URI does not represent each individual database?
3. What YAML configuration selects the `orders` database for SDN?
4. Do imperative and reactive repositories share the same configured database?
5. Does Spring Data Neo4j automatically create the database if the configured name does not exist yet?
6. Why does a session opened directly via the Driver need `SessionConfig.withDatabase(...)`?
7. Can a single Neo4j transaction atomically write to two databases?
8. Why might the default health indicator check a different database than the one SDN is using?
9. When should you use `DatabaseSelectionProvider` instead of fixed database configuration?

**Hands-on exercise:** Create a Spring Boot application with `OrderRepository` and `CustomerRepository`. Configure `application-dev.yml` to use the `orders_dev` database, and `application-prod.yml` to use the `orders` database. Start the application with each profile, verify the current database using `CALL db.info()`, then save and read an order via the repository. Try opening a raw Driver session to query the `orders` database using `SessionConfig.withDatabase(...)` and compare it with a session that does not specify a database. Finally, check the application account's access permissions and verify that the target database is provisioned before the application starts.

## References

- [Spring Data Neo4j FAQ — Neo4j supports multiple databases](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
- [Spring Data Neo4j API — DatabaseSelectionProvider](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/DatabaseSelectionProvider.html)
- [Spring Data Neo4j API — Neo4jTransactionManager](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/transaction/Neo4jTransactionManager.html)
- [Spring Boot — Common Application Properties](https://docs.spring.io/spring-boot/4.0/appendix/application-properties/index.html)
- [Neo4j Operations Manual — Database administration](https://neo4j.com/docs/operations-manual/current/database-administration/)
- [Neo4j Operations Manual — Create databases](https://neo4j.com/docs/operations-manual/current/database-administration/standard-databases/create-databases/)
