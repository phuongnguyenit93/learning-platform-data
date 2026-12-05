# Neo4j Test Harness and Connecting Over Bolt When Appropriate

Neo4j Test Harness starts a lightweight Neo4j instance directly inside the test JVM. The harness can open a Bolt endpoint for the Neo4j Java Driver to connect to; this allows Spring Data Neo4j (SDN) to run repositories, templates, and `Neo4jClient` against a real database without installing a separate Neo4j server. When testing an application, this approach is useful for entity mapping, relationships, and Cypher. However, the harness is still a single local instance; if you need to verify Docker packaging, TLS, routing, cluster failover, or production topology, use Testcontainers or a matching Neo4j environment.

This lesson belongs to the **SPRING_DATA_NEO4J** module, focusing on building the graph data layer via node entities, relationships, repositories, and Cypher. We use `Person`, `Movie`, and `ACTED_IN` to set up the harness, connect SDN over Bolt, write repository integration tests, manage fixtures, and choose the right tool for each test level.

## 1. What Problem Does Test Harness Solve?

A pure Java unit test can verify conversion or validation logic without Neo4j. However, the following behaviors depend on a real database:

- How SDN maps `@Node`, `@Relationship`, and properties to the graph.
- Whether repository methods generate Cypher matching the intended model and query.
- Whether custom Cypher is valid and returns the right shape for mapping.
- Constraints, indexes, transactions, and relationship persistence working as expected.
- Whether the Neo4j Java Driver can connect and execute queries over Bolt.

Test Harness provides a Neo4j instance for testing that can configure extensions/procedures, fixtures, and a Bolt endpoint. It is well suited for fast, repeatable integration tests running in the same JVM as the test process.

Key point: SDN does not call the Harness's embedded kernel directly. SDN uses the Neo4j Java Driver; the application still connects to the database via the Bolt URI exposed by the Harness. Thus, tests verify the entire path from repository through the Driver to the Bolt server.

## 2. Choosing Test Harness, Testcontainers, or a Shared Database

| Tool | How It Runs | Best Suited For | Main Limitation |
|---|---|---|---|
| Neo4j Test Harness | Neo4j runs in-process inside the test JVM | Testing Cypher, SDN mapping, repositories, procedures/extensions, and local Bolt | Does not fully simulate production processes/containers/networks/clusters |
| Neo4j Testcontainers | Neo4j server runs in a separate container | Testing close to a real server environment, plugins, config, versions, TLS, or images | Requires Docker/compatible container runtime; startup is usually heavier |
| Shared Neo4j test server | Tests connect to an installed or staging server | Team-managed integration environment testing | Requires data isolation, lifecycle management, and preventing tests from affecting one another |
| Mock repository/driver | Does not run Neo4j | Unit testing business logic and error handling | Does not test Cypher, mapping, or real transactions |

There is no single choice for every test. Harness fits when you need a real database with lightweight setup. Testcontainers fits when you need to verify server packaging and configuration closer to deployment. Mocks fit when only testing database-independent logic.

## 3. Adding the Neo4j Test Harness Dependency

The harness is only needed in test scope. With Maven:

```xml
<dependency>
    <groupId>org.neo4j.test</groupId>
    <artifactId>neo4j-harness</artifactId>
    <version>${neo4j.version}</version>
    <scope>test</scope>
</dependency>
```

With Gradle:

```groovy
dependencies {
    testImplementation "org.neo4j.test:neo4j-harness:${neo4jVersion}"
}
```

Here `neo4j.version` or `neo4jVersion` is a version compatible with the Neo4j release line the application is testing against. Let Spring Boot/SDN dependency management or the project's BOM manage the version if available; do not pick the latest Harness version independently if it pulls in a Neo4j server with a different major/minor version than the application stack. When upgrading Neo4j, upgrade the Harness following the compatibility matrix and read the release notes.

The application also needs SDN/Neo4j Driver dependencies in main source and `spring-boot-starter-test` (or equivalent JUnit Jupiter, Spring Test, AssertJ) in test scope. There is no need to declare a separate Neo4j server runtime just to use the Harness.

## 4. Starting Neo4j In-Process and Obtaining the Bolt URI

The modern Harness API uses `Neo4jBuilders` and `Neo4j`:

```java
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.neo4j.harness.Neo4j;
import org.neo4j.harness.Neo4jBuilders;

class Neo4jHarnessLifecycleTest {

    static Neo4j embeddedDatabase;

    @BeforeAll
    static void startDatabase() {
        embeddedDatabase = Neo4jBuilders.newInProcessBuilder()
            .withDisabledServer()
            .build();
    }

    @AfterAll
    static void stopDatabase() {
        if (embeddedDatabase != null) {
            embeddedDatabase.close();
        }
    }
}
```

`newInProcessBuilder()` creates an instance in the same JVM. `withDisabledServer()` disables the HTTP server unnecessary for this test; the Bolt connector is still provided by the Harness for the Driver to connect. `boltURI()` returns the URI with the port assigned by the Harness to this instance.

Do not hardcode `bolt://localhost:7687`: test ports may be dynamically assigned and multiple tests may run in parallel. Always obtain the URI from `embeddedDatabase.boltURI()`.

The Harness can additionally be configured with fixtures, procedures, functions, or unmanaged extensions using the corresponding builder methods. Only enable the HTTP server if the test actually needs an HTTP endpoint or calls extensions over HTTP; for SDN repositories and the Java Driver, Bolt is sufficient.

## 5. Connecting Spring Data Neo4j with DynamicPropertySource

When using the Spring Boot `@DataNeo4jTest` slice, pass the Harness's Bolt URI into the `spring.neo4j.uri` property. `@DynamicPropertySource` lets you register properties dynamically before Spring creates the Driver bean:

```java
import org.neo4j.harness.Neo4j;
import org.springframework.boot.test.autoconfigure.data.neo4j.DataNeo4jTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

@DataNeo4jTest
class SomeNeo4jRepositoryTest {

    // Started in @BeforeAll as shown in the previous section.
    static Neo4j embeddedDatabase;

    @DynamicPropertySource
    static void neo4jProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.neo4j.uri", embeddedDatabase::boltURI);
        registry.add("spring.neo4j.authentication.username", () -> "neo4j");
        registry.add("spring.neo4j.authentication.password", () -> null);
    }
}
```

This is a minimal template focused solely on lifecycle and properties. The next section combines this configuration with a repository and a complete test method. The default Test Harness usually uses test authentication settings; if you enable authentication in the builder/configuration, provide the matching username/password.

Spring contexts are cached between test classes. If you close the Harness after one class while the Spring context remains cached and reused, the Driver in the context may still point to a closed URI. You can use `@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)` for test classes with their own lifecycle, or use a shared Harness with a lifecycle covering the entire test suite.

## 6. Complete Repository Integration Test

Suppose we have a `Movie` entity with business ID `movieId`:

```java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Movie")
public class Movie {

    @Id
    private String movieId;

    private String title;

    private Integer released;

    protected Movie() {
    }

    public Movie(String movieId, String title, Integer released) {
        this.movieId = movieId;
        this.title = title;
        this.released = released;
    }

    public String getMovieId() { return movieId; }
    public String getTitle() { return title; }
    public Integer getReleased() { return released; }
}
```

Repository:

```java
import java.util.Optional;

import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface MovieRepository extends Neo4jRepository<Movie, String> {

    Optional<Movie> findByTitle(String title);
}
```

Test:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.neo4j.harness.Neo4j;
import org.neo4j.harness.Neo4jBuilders;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.data.neo4j.DataNeo4jTest;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

@DataNeo4jTest
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class MovieRepositoryHarnessTest {

    static Neo4j embeddedDatabase;

    @Autowired
    MovieRepository movieRepository;

    @BeforeAll
    static void startDatabase() {
        embeddedDatabase = Neo4jBuilders.newInProcessBuilder()
            .withDisabledServer()
            .build();
    }

    @AfterAll
    static void stopDatabase() {
        embeddedDatabase.close();
    }

    @DynamicPropertySource
    static void neo4jProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.neo4j.uri", embeddedDatabase::boltURI);
        registry.add("spring.neo4j.authentication.username", () -> "neo4j");
        registry.add("spring.neo4j.authentication.password", () -> null);
    }

    @Test
    void shouldSaveAndReadMovieThroughRepository() {
        Movie saved = movieRepository.save(
            new Movie("M-100", "The Graph", 2025)
        );

        assertThat(saved.getMovieId()).isEqualTo("M-100");

        assertThat(movieRepository.findById("M-100"))
            .get()
            .extracting(Movie::getTitle)
            .isEqualTo("The Graph");

        assertThat(movieRepository.findByTitle("The Graph"))
            .get()
            .extracting(Movie::getReleased)
            .isEqualTo(2025);
    }
}
```

This example uses Spring Boot 3.x imports. With Spring Boot 4.x, the Neo4j test module was split out and the package of `@DataNeo4jTest` moved to `org.springframework.boot.data.neo4j.test.autoconfigure.DataNeo4jTest`; use the artifact and package matching your project's major version. Do not mix Boot 3 and Boot 4 annotations/packages in the same test.

`@DataNeo4jTest` is a test slice: it configures SDN infrastructure and scans matching entities/repositories, but does not automatically start a database. The Harness and `@DynamicPropertySource` provide the connection. Regular `@Component` beans or business services are not scanned automatically in the slice; use `@Import(...)` if a test needs them, or use `@SpringBootTest` when testing the entire application context.

## 7. Using Bolt Directly When Testing the Driver

If a test needs to verify the behavior of the Java Driver, sessions, transactions, or Bolt URI without going through a repository, you can connect directly:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;
import org.neo4j.driver.Session;
import org.neo4j.harness.Neo4j;
import org.neo4j.harness.Neo4jBuilders;

class BoltConnectionTest {

    @Test
    void driverCanRunCypherAgainstHarness() {
        try (Neo4j embedded = Neo4jBuilders.newInProcessBuilder()
                .withDisabledServer()
                .build();
             Driver driver = GraphDatabase.driver(embedded.boltURI());
             Session session = driver.session()) {

            long count = session.executeWrite(tx -> {
                tx.run("""
                    CREATE (:Person {personId: 'P-100', name: 'An'})
                    """).consume();

                return tx.run("MATCH (p:Person) RETURN count(p) AS total")
                    .single()
                    .get("total")
                    .asLong();
            });

            assertThat(count).isEqualTo(1L);
        }
    }
}
```

Here the Driver connects to the Bolt URI opened by the Harness. If the Harness is configured with authentication, pass `AuthTokens.basic(...)` or an appropriate token to `GraphDatabase.driver(...)`. This example does not use `@DataNeo4jTest`; it tests the direct path through the Driver.

There is no need to use the Driver directly when the goal is only to test repository mapping. Prefer `Neo4jRepository`, `Neo4jTemplate`, or `Neo4jClient` as used by the actual application to test at the proper integration layer.

## 8. What Does Testing Over Bolt Actually Test?

Test Harness starts the database in-process, yet the Driver still talks to the database over Bolt. Therefore, such tests can catch:

- Bolt connector failing to start or a misconfigured URI.
- Driver failing to create a session or transaction.
- Cypher sent via the Driver having syntax or parameter errors.
- Repository/SDN failing to map results received through the Driver.
- Transaction commit/rollback behaving unexpectedly.

However, it does not automatically test:

- Firewalls, DNS, load balancers, or network policies between two containers/hosts.
- TLS certificate chains and production encryption configurations.
- Cluster routing, read replicas, primary election, or failover.
- Connection pool behavior under real network load.
- Filesystem, memory, CPU, or kernel differences between the test JVM and the deployment server.

Because the Harness runs in the same JVM, connection errors can differ from situations where the application and Neo4j run in separate processes/containers. To test those factors, run Neo4j via Testcontainers or a staging environment configured like production.

## 9. Using Fixtures to Prepare the Graph

Tests should create small, meaningful, and independent graphs. You can build fixtures with Cypher via `Neo4jClient` in `@BeforeEach`:

```java
import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.data.neo4j.core.Neo4jClient;

@Autowired
Neo4jClient neo4jClient;

@BeforeEach
void createFixture() {
    neo4jClient.query("""
        CREATE (p:Person {personId: 'P-1', name: 'An'})
        CREATE (m:Movie {movieId: 'M-1', title: 'The Graph'})
        CREATE (p)-[:ACTED_IN]->(m)
        """).run();
}
```

With `@DataNeo4jTest`, the test slice runs inside a transaction by default and rolls back when the test finishes. Fixtures created through the same Spring-managed client typically participate in that test transaction. Do not assume this applies to operations executed via an independent Driver/session.

If manual data cleanup is needed, use dedicated namespace keys per test or delete only the specific labels/relationships created by the test. Avoid `MATCH (n) DETACH DELETE n` on a shared database as it can wipe data from other tests running in parallel.

## 10. Test Transactions and Limitations with Reactive Access

`@DataNeo4jTest` defaults to an imperative test transaction and rolls back after each test. This is convenient for imperative `Neo4jRepository`.

If testing reactive repositories or services, do not assume the imperative test transaction covers reactive publishers. Spring Data Neo4j notes that you must use `TransactionalOperator` to test reactive transactions or call a service method configured with the proper reactive transaction manager. Example:

```java
import org.springframework.transaction.reactive.TransactionalOperator;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

@Autowired
TransactionalOperator transactionalOperator;

@Test
void shouldExecuteReactiveWorkInTransaction() {
    Mono<Long> count = reactivePersonRepository.count()
        .as(transactionalOperator::transactional);

    StepVerifier.create(count)
        .expectNextCount(1)
        .verifyComplete();
}
```

The snippet illustrates wrapping a publisher with the transaction operator; real tests need fixtures and assertions suited to the data. Never call `.block()` in reactive tests solely for convenient assertions; use `StepVerifier` to subscribe and assert signals.

## 11. When Is Testcontainers Needed Instead of Harness?

Switch to Testcontainers or Neo4j staging when tests require one or more of the following conditions:

- Testing the exact Neo4j image/version to be deployed.
- Enabling plugins such as APOC or extensions with production-like configuration.
- Testing TLS, authentication, authorization, and server configuration.
- Testing connections from an application container to a database container over a network.
- Testing imports, file access, memory config, or server process startup behavior.
- Testing edition-specific features or database configurations unavailable in the default Harness.

Testcontainers Neo4j provides a container with a dynamic Bolt URL. With SDN, the configuration principle resembles the Harness: start the container, register URI/credentials via `@DynamicPropertySource`, then let Spring build a Driver connecting to that endpoint.

Lifecycle skeleton example (Testcontainers module API depends on the version used):

```java
import org.springframework.boot.test.autoconfigure.data.neo4j.DataNeo4jTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.neo4j.Neo4jContainer;

@DataNeo4jTest
@Testcontainers
class Neo4jContainerTest {

    @Container
    static Neo4jContainer<?> neo4j = new Neo4jContainer<>("neo4j:5")
        .withAdminPassword("test-password");

    @DynamicPropertySource
    static void neo4jProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.neo4j.uri", neo4j::getBoltUrl);
        registry.add("spring.neo4j.authentication.username", () -> "neo4j");
        registry.add("spring.neo4j.authentication.password", neo4j::getAdminPassword);
    }
}
```

This is a conceptual example; `Neo4jContainer` imports, `@Testcontainers`/`@Container` annotations, and dependency coordinates must match your Testcontainers version. Choose an image tag matching the major/minor supported by the application; do not use the floating `latest` tag for reproducible tests.

A single-node Testcontainers setup also does not test cluster failover. If you need to test routing and primary election, you must build a multi-member topology or use a real staging cluster environment.

## 12. Testing Procedures and Extensions

The Harness is especially useful when developing stored procedures or extensions that run inside Neo4j. You can register procedure classes with the builder before starting:

```java
Neo4j embedded = Neo4jBuilders.newInProcessBuilder()
    .withDisabledServer()
    .withProcedure(MovieProcedures.class)
    .build();
```

Then use the Driver via `embedded.boltURI()` to call the procedure with Cypher:

```cypher
CALL custom.movieTitles()
YIELD title
RETURN title;
```

The Harness can configure fixtures and extensions to test the procedure's contract in an isolated environment. Verify that procedure annotations/registrations and dependencies match the exact Neo4j version in use.

## 13. Parallel Test Execution and Lifecycle Management

Each test needs independent database state. There are several ways to organize this:

- One shared Harness per test class, combined with transaction rollback or namespaced fixtures.
- A fresh Harness per test when complete isolation is needed, at the cost of increased startup time.
- One shared Harness for the suite with fixtures cleaned up by test ID, avoiding parallel execution of tests that overwrite the same data.

Avoid sharing a single `Session` across test threads. `Driver` is thread-safe and can be shared; `Session` holds transaction state and should not be used concurrently from multiple threads.

Ensure the Harness is closed even when tests fail. You can use `@AfterAll`, a JUnit extension, or `try-with-resources` depending on the lifecycle. If using Spring context caching, coordinate closing the context and the Harness so Driver beans do not point to a shut-down endpoint.

## 14. Common Pitfalls

| Error | Cause | Resolution |
|---|---|---|
| Hardcoding `bolt://localhost:7687` | Port may be dynamically assigned or occupied | Use `embeddedDatabase.boltURI()` |
| Adding `neo4j-harness` only, yet Spring fails to connect | Harness URI not supplied to `spring.neo4j.uri` | Register URI with `@DynamicPropertySource` |
| Using an incompatible Harness version | Harness pulls in a server/dependency differing from the SDN stack | Align versions with supported Neo4j and BOM |
| Thinking `withDisabledServer()` also disables Bolt | Confusing the HTTP server with the Bolt connector | Use `boltURI()`; only enable HTTP when needed |
| Closing the Harness while Spring context remains cached | Driver still points to a closed server | Use shared lifecycle or `@DirtiesContext` |
| Assuming `@DataNeo4jTest` provides a database itself | Test slice only configures Spring infrastructure | Start Harness/Testcontainers and supply connection properties |
| Expecting `@DataNeo4jTest` to load all services | Test slice does not scan all components | Use `@Import` or `@SpringBootTest` |
| Assuming independent Driver operations roll back with Spring test transaction | Driver opens a separate transaction/session | Clean up separately or use Spring-managed client in tests |
| Reactive tests relying on imperative test transaction | Reactive transactions require Reactor context/manager | Use `TransactionalOperator` and `StepVerifier` |
| Deleting the entire graph in `@BeforeEach` when running in parallel | One test can wipe another test's data | Use fixture namespaces or separate databases |
| Using Harness to conclude cluster failover works | Harness defaults to a single in-JVM instance | Use cluster topology in staging or a dedicated test setup |

## 15. Checklist for Choosing and Writing Integration Tests

- Identify whether the test needs to check mapping/Cypher, Driver/Bolt, server config, or clustering.
- Use Harness for fast, repeatable SDN repository and Cypher tests.
- Keep `neo4j-harness` in test scope with a version compatible with the Neo4j runtime.
- Start the Harness once under a clear lifecycle and close it after tests finish.
- Retrieve the URI via `boltURI()`; do not hardcode ports.
- Register `spring.neo4j.uri` and credentials via `@DynamicPropertySource`.
- Use `@DataNeo4jTest` for repository slices; `@SpringBootTest` when the full application context is needed.
- Use `Neo4jClient`/repositories to test the SDN path; use the Driver directly when testing specific Bolt/Driver behavior.
- Manage fixtures and rollbacks; do not assume an independent Driver participates in the Spring test transaction.
- For reactive transactions, use `TransactionalOperator` or a properly configured reactive service.
- Use Testcontainers when production-like process/container/config/plugin/TLS fidelity is needed.
- Use a real cluster or multi-member topology when testing routing/failover.
- Avoid sharing mutable fixtures or Sessions between tests running in parallel.

## 16. Practice Exercises

1. Add `neo4j-harness` to test scope with a version compatible with your Neo4j runtime.
2. Start the Harness using `Neo4jBuilders.newInProcessBuilder()` and inspect `boltURI()`.
3. Write a `@DataNeo4jTest` using `@DynamicPropertySource` to connect SDN to the Harness.
4. Save and load a `Movie` via `Neo4jRepository`; verify ID and properties.
5. Create `Person`, `Movie`, and `ACTED_IN` via `Neo4jClient` and verify the graph through the repository.
6. Use `GraphDatabase.driver(embedded.boltURI())` to run a query over Bolt.
7. Register a procedure with `.withProcedure(...)` and invoke it via Cypher.
8. Create a test using `@Import` to bring a business service into `@DataNeo4jTest`.
9. Compare rollback behavior of repository operations versus direct Driver operations.
10. Write a reactive repository test using `StepVerifier` and `TransactionalOperator`.
11. Replace the Harness with Testcontainers and configure a dynamic Bolt URL.
12. List what the Harness cannot verify regarding TLS, Docker networking, routing, and cluster failover.

Upon completion, you should understand that Test Harness is an in-process Neo4j instance while SDN and the Java Driver still connect via a Bolt URI. Choose Harness for fast integration tests of mapping, repositories, and Cypher; choose Testcontainers or a staging cluster when verifying server configuration, networking, TLS, routing, or production-like failover.

## References

- [Spring Data Neo4j — Testing with Spring Boot and @DataNeo4jTest](https://docs.spring.io/spring-data/neo4j/reference/testing/testing-with-spring-boot.html)
- [Spring Boot — Auto-configured Data Neo4j Tests](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html)
- [Neo4j Java Reference — Setting up a plugin project and Test Harness](https://neo4j.com/docs/java-reference/current/extending-neo4j/project-setup/)
- [Neo4j Java Reference — Testing user-defined procedures and functions](https://neo4j.com/docs/java-reference/current/extending-neo4j/user-defined-procedures-functions/)
- [Neo4j Java Reference — Bolt connector for embedded Neo4j](https://neo4j.com/docs/java-reference/current/java-embedded/bolt/)
- [Neo4j Java Driver Manual](https://neo4j.com/docs/java-manual/current/)
