# Testcontainers with Neo4j Matching the Target Version

## Lesson Objectives

Spring Data Neo4j (SDN) maps entities, relationships, and repositories to Neo4j. Unit tests can check service logic or mock repositories, but they cannot prove that Cypher actually executes cleanly on the server, that mappings build the right graph, or that transactions roll back as expected.

Testcontainers launches a real Neo4j server inside Docker when integration tests run. The crucial point of this lesson is choosing the exact Neo4j image corresponding to your target environment. If production runs Neo4j 5.26.0 Community, integration tests should run that same version and edition rather than using a generic tag like `neo4j:5` or `latest`.

This lesson guides you through pinning the image version, declaring Testcontainers dependencies, connecting Spring Boot to the container, writing integration tests for repositories and Cypher, preparing schemas/fixtures, managing container lifecycle, and understanding the limits of single-node testing compared to a production environment.

## 1. Why Is Real Neo4j Needed in Integration Tests?

Mocking repositories is helpful when verifying whether a service calls the right collaborators. However, mocks do not execute Cypher and do not run SDN's mapping engine. A test can pass even if a query has invalid syntax, property names mismatch, a relationship direction is inverted, or constraints have not been created.

Integration tests with real Neo4j can verify:

- SDN connects using the Neo4j Java Driver.
- `@Node`, `@Id`, `@Relationship`, and `@RelationshipProperties` are mapped properly.
- Derived queries and custom `@Query` methods execute correctly in Cypher.
- `Neo4jTemplate` and `Neo4jClient` operate on a real graph.
- Uniqueness constraints, indexes, and migrations work with the target server version.
- Transactions commit and roll back as configured.
- Data types and conversions are accepted by Neo4j.

Testcontainers does not replace unit tests. Keep fast unit tests for pure Java logic, and use a focused suite of integration tests to verify the contract between the application and Neo4j.

## 2. Three Versions to Distinguish

When saying "use the same target version", distinguish three components:

| Component | Example | Version Decision |
|---|---|---|
| Neo4j server image | `neo4j:5.26.0-community` | Should match the exact production version and edition |
| Testcontainers Java | `2.0.5` or current release line | Compatible with the project's Java, JUnit, and Spring Boot |
| Neo4j Java Driver | Managed by Spring Boot/SDN dependency management | Choose a driver version compatible with SDN and the server |

The Testcontainers version is not the Neo4j server version. Upgrading Testcontainers from 2.0.4 to 2.0.5 does not mean the container automatically moves Neo4j to a new version. The Neo4j server version is determined by the Docker image tag.

Similarly, do not set the Neo4j Java Driver version to match the server version. The driver and server have separate release cycles; let Spring Boot or Spring Data Neo4j dependency management pick a compatible driver.

## 3. Pinning the Exact Neo4j Docker Image

Suppose production is running Neo4j 5.26.0 Community. Tests should use the specific tag:

```text
neo4j:5.26.0-community
```

Avoid tags that float over time:

```text
neo4j:latest
neo4j:5
neo4j:5-community
```

Tags specifying only major/minor do not pin the patch version. When the image updates, the same test suite could suddenly run against a different server version with no source code changes.

If production uses Enterprise, use the corresponding Enterprise image. If production uses plugins like APOC, custom procedures, extensions, or specific settings, the test environment needs the same components installed and configured to verify the relevant behavior.

You can use a build variable or system property as a single source of truth:

```text
neo4j.test.image=neo4j:5.26.0-community
```

In CI, pass the exact same image value declared in the deployment configuration. When production upgrades its version, update the test image in the same pull request or release change so tests and the target environment do not drift apart.

If strict reproducibility of image contents is required, you can pin the image digest in addition to the tag. The specific tag makes the version readable; the digest locks the exact image artifact pulled.

## 4. Adding Testcontainers Dependencies

With Gradle and Testcontainers 2.x, declare the required test modules:

```groovy
dependencies {
    testImplementation "org.springframework.boot:spring-boot-starter-test"
    testImplementation "org.springframework.boot:spring-boot-testcontainers"

    testImplementation platform("org.testcontainers:testcontainers-bom:2.0.5")
    testImplementation "org.testcontainers:testcontainers-junit-jupiter"
    testImplementation "org.testcontainers:testcontainers-neo4j"
}
```

If your project's Spring Boot BOM already manages the Testcontainers version, prefer the existing dependency management and do not declare another Testcontainers BOM with a conflicting version.

With Maven, the corresponding configuration:

If not using Spring Boot dependency management to manage Testcontainers, import the Testcontainers BOM in `dependencyManagement`:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.testcontainers</groupId>
            <artifactId>testcontainers-bom</artifactId>
            <version>2.0.5</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
</dependency>

<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-testcontainers</artifactId>
    <scope>test</scope>
</dependency>

<dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>testcontainers-junit-jupiter</artifactId>
    <scope>test</scope>
</dependency>

<dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>testcontainers-neo4j</artifactId>
    <scope>test</scope>
</dependency>
```

The examples above use Testcontainers 2.x. For projects still on Testcontainers 1.x, the artifact coordinates and Java packages differ:

| Testcontainers 1.x | Testcontainers 2.x |
|---|---|
| `org.testcontainers:neo4j` | `org.testcontainers:testcontainers-neo4j` |
| `org.testcontainers:junit-jupiter` | `org.testcontainers:testcontainers-junit-jupiter` |
| `org.testcontainers.containers.Neo4jContainer` | `org.testcontainers.neo4j.Neo4jContainer` |

Do not mix 1.x dependencies with 2.x class packages. Choose one release line supported by your Spring Boot version and current dependencies, then use the exact artifact coordinates and imports for that release line.

## 5. Starting Neo4jContainer with JUnit Jupiter

With Testcontainers 2.x, the Neo4j module provides `Neo4jContainer`. Example using a static container for the entire test class:

```java
import org.junit.jupiter.api.Test;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.neo4j.Neo4jContainer;

import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

@Testcontainers
class Neo4jContainerSmokeTest {

    @Container
    static final Neo4jContainer neo4j =
            new Neo4jContainer("neo4j:5.26.0-community")
                    .withAdminPassword("test-password");

    @Test
    void shouldStartNeo4j() {
        assertTrue(neo4j.isRunning());
        assertNotNull(neo4j.getBoltUrl());
    }
}
```

`@Testcontainers` activates the JUnit extension. `@Container` marks the container managed by the extension. A `static` field has class-level lifecycle; an instance field is typically started and stopped for each test method.

Use a dedicated password for tests. Never reuse production credentials or put real secrets into source code.

The Neo4j Testcontainers module is based on the official Neo4j Docker image and supports Neo4j 5.x images. The container provides a Bolt URL for the application or Driver to connect once the server is ready.

## 6. Connecting Spring Boot Using @ServiceConnection

With a Spring Boot version that supports service connections and the matching Testcontainers Neo4j module, `@ServiceConnection` lets Spring Boot automatically create `Neo4jConnectionDetails` from the container.

Example:

```java
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.neo4j.Neo4jContainer;

@Testcontainers
@SpringBootTest
class CustomerRepositoryIntegrationTest {

    @Container
    @ServiceConnection
    static final Neo4jContainer neo4j =
            new Neo4jContainer("neo4j:5.26.0-community")
                    .withAdminPassword("test-password");

    // Autowire repositories and execute integration tests.
}
```

The `spring-boot-testcontainers` dependency is required in test scope. Service connection supplies connection details to Spring Boot auto-configuration; these connection details take precedence over corresponding connection settings in application properties.

Verify that your Spring Boot version supports Neo4j service connections with the chosen Testcontainers module version. For older Boot versions or configurations not using service connections, `@DynamicPropertySource` can be used instead.

## 7. Connecting with @DynamicPropertySource

`@DynamicPropertySource` lets you pass the Bolt URL and credentials from the container into the Spring Environment:

```java
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.neo4j.Neo4jContainer;

@Testcontainers
@SpringBootTest
class CustomerRepositoryIntegrationTest {

    @Container
    static final Neo4jContainer neo4j =
            new Neo4jContainer("neo4j:5.26.0-community")
                    .withAdminPassword("test-password");

    @DynamicPropertySource
    static void neo4jProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.neo4j.uri", neo4j::getBoltUrl);
        registry.add("spring.neo4j.authentication.username",
                () -> "neo4j");
        registry.add("spring.neo4j.authentication.password",
                neo4j::getAdminPassword);
    }
}
```

These properties are used by Spring Boot Neo4j auto-configuration to build the Driver. Do not hardcode the Bolt port because Testcontainers typically maps to a random host port; fetch the URL directly from the container.

Use one of the two connection mechanisms: `@ServiceConnection` or `@DynamicPropertySource`. There is no need to duplicate configuration if service connection already supplies full connection details.

## 8. Managing the Container Along the Spring Context Lifecycle

The JUnit extension stops the container when the test class finishes. Meanwhile, the Spring TestContext Framework can cache an `ApplicationContext` and reuse it for another test class. If a cached context still holds a Driver connected to a stopped container, subsequent tests will fail with connection errors.

For Spring Boot tests with cached contexts, you can manage the container as a Spring bean so the container lifecycle aligns with the context:

```java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.testcontainers.neo4j.Neo4jContainer;

@TestConfiguration(proxyBeanMethods = false)
class Neo4jTestContainerConfiguration {

    @Bean
    @ServiceConnection
    Neo4jContainer neo4jContainer() {
        return new Neo4jContainer("neo4j:5.26.0-community")
                .withAdminPassword("test-password");
    }
}
```

Import the configuration into the test:

```java
@DataNeo4jTest
@Import(Neo4jTestContainerConfiguration.class)
class CustomerRepositoryTest {
    // Repository is configured by the test slice.
}
```

When the container is a Spring bean, Spring initializes and starts the container before the beans that depend on it, and stops it when the context closes. This works well for test suites sharing a cached context.

`@DataNeo4jTest` provides repositories, client, template, and transaction manager; this test slice also applies an imperative transaction by default to each test method. Therefore, reading data back inside the same test may still be inside the test's own transaction. When you need to verify commit or rollback of a service across real transaction boundaries, use `@SpringBootTest` without a test-method transaction or actively manage transactions in the test.

Do not enable globally reusable containers just to speed things up without understanding leftover data state. Reusing containers can introduce test order dependencies if fixtures are not cleaned up.

## 9. Writing Integration Tests for SDN Repositories

Suppose we have a Customer entity:

```java
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Customer")
public class Customer {

    @Id
    @GeneratedValue
    private Long id;

    private String name;

    private String email;

    // Constructor, getters, and setters omitted.
}
```

Repository:

```java
import java.util.Optional;

import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface CustomerRepository
        extends Neo4jRepository<Customer, Long> {

    Optional<Customer> findByEmail(String email);
}
```

Integration test:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.Optional;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.data.neo4j.DataNeo4jTest;
import org.springframework.context.annotation.Import;

@DataNeo4jTest
@Import(Neo4jTestContainerConfiguration.class)
class CustomerRepositoryTest {

    @Autowired
    CustomerRepository customerRepository;

    @Test
    void shouldSaveAndFindCustomer() {
        Customer customer = new Customer();
        customer.setName("Alice");
        customer.setEmail("alice@example.test");

        Customer saved = customerRepository.save(customer);

        assertThat(saved.getId()).isNotNull();

        Optional<Customer> found =
                customerRepository.findByEmail("alice@example.test");

        assertThat(found)
                .isPresent()
                .get()
                .extracting(Customer::getName)
                .isEqualTo("Alice");
    }
}
```

This example verifies mapping and a derived query against a real Neo4j database. In actual tests, ensure entity constructors and accessors match your project's mapping model.

`@DataNeo4jTest` is suitable when you only need to test repositories, the mapping context, and data access components. Use `@SpringBootTest` when you need to test services, transaction boundaries, security, configuration, or multiple application beans working together.

## 10. Verifying Relationship Mapping

In a graph, verifying that a node is saved is not enough. You must verify relationship type, direction, properties, and target node data.

Example:

```java
import java.util.List;

import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

@Node("Movie")
public class Movie {

    @Id
    @GeneratedValue
    private Long id;

    private String title;

    @Relationship(type = "ACTED_IN", direction = Relationship.Direction.INCOMING)
    private List<Person> actors;

    // Constructor, getters, and setters omitted.
}
```

A test should:

1. Create Person and Movie.
2. Save Movie with the actors list according to the mapping.
3. Load Movie back from the repository.
4. Confirm the actor is hydrated.
5. Use Cypher to inspect the relationship type and edge direction.
6. Confirm no duplicate edges are created after updating the entity.

If using `@RelationshipProperties`, verify that properties on the relationship are also saved and read properly. Errors in direction or relationship type usually cannot be caught by mocked repositories.

## 11. Testing Custom Cypher and Neo4jClient

A custom query may have valid syntax yet return a projection or graph shape that does not match the expected mapping. Integration tests must execute the query on the target Neo4j version.

Repository example:

```java
import java.util.Optional;

import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;

public interface CustomerRepository
        extends Neo4jRepository<Customer, Long> {

    @Query("""
        MATCH (c:Customer {email: $email})
        RETURN c
        """)
    Optional<Customer> findCustomerByEmail(String email);
}
```

The test needs to confirm:

- The query runs successfully on the pinned Neo4j image.
- Parameters are bound properly.
- Result mapping returns the right entity/projection.
- The empty-result case is handled properly.
- A query returning multiple results is not unintentionally forced into a single-value return type.

With `Neo4jClient`, you can inspect the graph directly:

```java
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.data.neo4j.core.Neo4jClient;

@Autowired
Neo4jClient neo4jClient;

long countCustomers() {
    return neo4jClient.query(
                    "MATCH (c:Customer) RETURN count(c) AS total")
            .fetchAs(Long.class)
            .one()
            .orElse(0L);
}
```

Use the client in tests to verify actual database state, especially when repository mappings abstract away certain graph details.

## 12. Preparing Schema and Migrations in Tests

If the application requires uniqueness constraints, indexes, or schema migrations, integration tests should create the schema using the same migration tool and Cypher version used in deployment.

Do not simply define entities and expect SDN to create every constraint automatically. Modern SDN does not replace database schema management via migrations.

A test workflow might include:

1. Start the Neo4j container with the exact image.
2. Run schema migrations.
3. Verify constraints/indexes exist.
4. Load fixtures.
5. Execute repository/service tests.
6. Clean up test data.

Example checking constraints:

```cypher
SHOW CONSTRAINTS;
```

If a migration uses syntax available only in a newer Neo4j version, tests running on an older image will catch the discrepancy. This is why pinning the exact target version image is necessary.

Keep migration tests separate from regular logic tests if schema initialization is expensive. Still, maintain at least one integration test running migrations from an empty database to ensure the schema deployment path is repeatable.

## 13. Test Data and Test Isolation

Tests should not depend on data created by other tests. You can isolate tests using one of these strategies:

- Clean the graph before each test and create dedicated fixtures.
- Use a separate database for the test suite if supported by the server/edition.
- Use a namespace or test run ID inside data keys.
- Spin up a dedicated container for a test class when differing configuration is needed.

Example cleaning up data in a test database:

```java
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.data.neo4j.core.Neo4jClient;
import org.junit.jupiter.api.BeforeEach;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;

@SpringBootTest
@Import(Neo4jTestContainerConfiguration.class)
class CustomerGraphIntegrationTest {

    @Autowired
    Neo4jClient neo4jClient;

    @BeforeEach
    void cleanGraph() {
        neo4jClient.query("MATCH (n) DETACH DELETE n").run();
    }
}
```

The command above deletes all nodes and relationships in the database currently selected by the client. It does not drop schema constraints and indexes. Only use it on an isolated test database, never on a production connection or shared database.

If a test suite runs in parallel, one test wiping the entire graph can delete another test's data. When running in parallel, use separate databases/containers or delete strictly by a namespace owned by that test.

Do not assume every test automatically rolls back all Neo4j operations. Understand the transaction semantics of the test slice and verify data cleanup properly.

## 14. Testing Transaction Rollback

An essential integration test is confirming that graph changes roll back when a service throws an exception.

Service example:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CustomerService {

    private final CustomerRepository customerRepository;

    public CustomerService(CustomerRepository customerRepository) {
        this.customerRepository = customerRepository;
    }

    @Transactional
    public void createThenFail(Customer customer) {
        customerRepository.save(customer);
        throw new IllegalStateException("Simulated failure");
    }
}
```

Test:

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;

@SpringBootTest
@Import(Neo4jTestContainerConfiguration.class)
class CustomerTransactionIntegrationTest {

    @Autowired
    CustomerService customerService;

    @Autowired
    CustomerRepository customerRepository;

    @Test
    void shouldRollbackGraphWriteWhenServiceFails() {
        Customer customer = new Customer();
        customer.setName("Temporary");
        customer.setEmail("temporary@example.test");

        assertThatThrownBy(() -> customerService.createThenFail(customer))
                .isInstanceOf(IllegalStateException.class);

        assertThat(customerRepository.findByEmail("temporary@example.test"))
                .isEmpty();
    }
}
```

The test must call the service through its Spring bean proxy, not by instantiating the object with `new`. Query the graph again after the transaction ends to verify the node does not exist.

If the test method or test slice has an enclosing outer transaction, pay attention to transaction propagation and how the test framework manages transactions. The goal is to verify rollback of a real service transaction, not merely observe uncommitted state inside the same open transaction.

## 15. Matching the Target Version and Edition

Using the same version tag is the first step. Check other environment attributes that can alter behavior:

| Attribute | When Must It Match? |
|---|---|
| Neo4j major/minor/patch | When testing Cypher, indexes, constraints, driver compatibility, and migrations |
| Community/Enterprise | When using Enterprise-only features |
| APOC or other plugins | When queries or stored procedures depend on plugins |
| Neo4j configuration | When tests rely on procedure, memory, or transaction settings |
| Authentication/authorization | When testing access permissions, roles, or database privileges |
| Database topology | When testing clustering, routing, failover, or causal consistency |

Example enabling the APOC plugin if production requires it:

```java
new Neo4jContainer("neo4j:5.26.0-community")
        .withAdminPassword("test-password")
        .withPlugins("apoc");
```

The plugin must be compatible with the Neo4j version in the image. Do not add a plugin in tests if production lacks it and queries do not need it, as doing so can mask a missing deployment dependency.

For Enterprise Neo4j 5.x, use the appropriate Enterprise image and accept the license terms per Neo4j's instructions. Do not use Enterprise images in CI unless the pipeline has a valid license acceptance mechanism.

Example of an Enterprise 5.x container requiring license acceptance configuration per Neo4j's guidelines:

```java
new Neo4jContainer("neo4j:5.26.0-enterprise")
        .withEnv("NEO4J_ACCEPT_LICENSE_AGREEMENT", "yes")
        .withAdminPassword("test-password");
```

## 16. Testcontainers Does Not Automatically Simulate a Production Cluster

A standard `Neo4jContainer` runs a single Neo4j server instance. It is well suited for repository, Cypher, mapping, constraint, basic transaction, and migration tests.

It does not automatically simulate:

- A multi-member Neo4j cluster.
- Routing and failover.
- Replication lag or network partitions.
- Causal consistency across members.
- Load balancing and topology changes.
- Backup/restore or large-scale production operations.

If the application depends on those characteristics, add a testing layer against a cluster or corresponding staging environment. Do not conclude cluster behavior is correct solely because a single-node Testcontainers test passed.

## 17. Running in CI

Testcontainers requires a compatible container runtime, typically Docker Engine or a Docker-compatible environment. Developer machines and CI runners must have access to the Docker daemon.

A basic pipeline:

1. Install the JDK and build tool as specified by the project.
2. Verify the Docker daemon is ready.
3. Run unit tests.
4. Run integration tests using Testcontainers.
5. Collect container logs when tests fail.
6. Clean up containers and volumes according to Testcontainers lifecycle.

Do not rely on a pre-running Neo4j container on a developer's machine as the CI default; the goal is for tests to spin up a clean, reproducible environment themselves.

If CI uses Docker-in-Docker or a remote Docker daemon, verify network configuration and port mapping. Testcontainers provides the Bolt URL and mapped port; do not assume the container is always reachable at `localhost:7687`.

You can increase startup timeouts when CI is slow, though you should investigate the root cause if containers consistently take long to start. Avoid adding fixed `Thread.sleep` calls to wait for the database; use the wait strategies and readiness checks provided by the Testcontainers module.

## 18. Diagnosing Common Failures

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Docker daemon unavailable | Docker not running or CI does not expose socket | Check container runtime and permissions |
| Neo4j container fails to start | Wrong tag, insufficient RAM, invalid configuration | Inspect container logs and image |
| Connection refused | App connects before Neo4j is ready or uses wrong URL | Use container Bolt URL and readiness wait |
| Authentication failed | Username/password mismatch | Use credentials from container |
| Tests run on different version than production | Using `neo4j:5` or `latest` tag | Pin full version tag |
| Service connection not created | Missing `spring-boot-testcontainers` or unsupported version | Check Boot version and dependencies |
| `Neo4jContainer` class not found | Import does not match Testcontainers major version | Verify 1.x vs 2.x package/artifact |
| Subsequent tests fail because container stopped | JUnit extension stopped container while context was cached | Manage container as Spring bean or import container configuration |
| Order-dependent tests | Graph data left over from previous test | Clean fixtures or use dedicated database/container |
| Migration passes locally but fails in CI | Local Neo4j image differs from CI version | Use the same image tag/digest |
| APOC procedure does not exist | Plugin not installed in container | Configure compatible plugin |
| Constraint test fails due to old data | Graph not cleaned or fixture duplicates | Start with clean database and normalize fixtures |

## 19. Reproducible Testcontainers Setup Workflow

When adding Testcontainers to an SDN module:

1. Identify the Neo4j version, edition, and plugins used in the target environment.
2. Pin the Docker image with a full version tag or digest.
3. Choose a Testcontainers major version compatible with Spring Boot, JUnit, and Java.
4. Use the exact dependency artifacts and packages for the chosen major version.
5. Initialize `Neo4jContainer` with a dedicated test password.
6. Connect Spring via `@ServiceConnection` or `@DynamicPropertySource`.
7. Choose `@DataNeo4jTest` for repository/mapping tests or `@SpringBootTest` for full application flows.
8. Run schema migrations on a clean test database.
9. Create fixtures and test repositories, relationships, Cypher, and transactions.
10. Isolate data across tests.
11. Capture container logs on failure.
12. Run the same image in CI and update the test image whenever production versions change.

## 20. Self-Check

1. Why do mocked repositories not replace integration tests with real Neo4j?
2. How does the Neo4j server image version differ from the Testcontainers library version?
3. Why should you pin a full version tag instead of using `neo4j:5` or `latest`?
4. Why should you not manually set the Neo4j Java Driver version to match the server version?
5. How do Testcontainers 1.x and 2.x differ in dependency artifacts and packages?
6. What connection details does `Neo4jContainer` provide to the application?
7. How does `@ServiceConnection` help Spring Boot connect to the container?
8. When should `@DynamicPropertySource` be used?
9. Why might a container managed as a Spring bean be better suited than a JUnit static container with cached contexts?
10. What needs to be checked when testing relationship mapping?
11. Why should migrations be run against a Neo4j image matching the target version?
12. How do you isolate data across integration tests?
13. Why must you call a service through a Spring proxy when testing transaction rollback?
14. Which cluster behaviors can single-node Testcontainers not prove?
15. What is needed to run Testcontainers reliably in CI?

Configure Testcontainers with the exact Neo4j image your deployment environment uses. Write a repository integration test saving and reading a Customer node, a test verifying relationship direction, a test executing custom Cypher, and a test verifying rollback. Then run schema migrations on a clean container, run the full test suite twice to verify data independence, and confirm CI uses the exact same image tag as the target environment.

## References

- [Testcontainers for Java — Neo4j Module](https://java.testcontainers.org/modules/databases/neo4j/)
- [Testcontainers — Neo4j Module](https://testcontainers.com/modules/neo4j/)
- [Spring Boot Reference — Testcontainers](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html)
- [Spring Boot Reference 3.5 — Testcontainers](https://docs.spring.io/spring-boot/3.5/reference/testing/testcontainers.html)
- [Spring Data Neo4j — Testing and configuration reference](https://docs.spring.io/spring-data/neo4j/reference/)
- [Spring Data Neo4j — With Spring Boot and @DataNeo4jTest](https://docs.spring.io/spring-data/neo4j/reference/testing/testing-with-spring-boot.html)
- [Neo4j Java Driver Manual](https://neo4j.com/docs/java-manual/current/)
