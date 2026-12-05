# @DynamicPropertySource or Service Connection in Spring Boot

When testing Spring Data Neo4j (SDN) with Neo4j Testcontainers, the Bolt port and credentials are usually only known after the container starts. The Spring application needs to receive that exact URI and credentials before creating the Neo4j Driver, repositories, and templates.

There are two common integration approaches:

- `@DynamicPropertySource` registers dynamic values directly into the Spring `Environment`. This approach is flexible and works with Spring TestContext without depending on Spring Boot.
- `@ServiceConnection` lets Spring Boot infer connection details from the container and create a `Neo4jConnectionDetails` bean. This approach is more concise when using Boot auto-configuration.

Both mechanisms solve dynamic endpoint configuration but sit at different levels of abstraction. Choose based on your Spring Boot version, container type, and the level of connection customization required by your tests.

## 1. Why Does Neo4j Test Configuration Need Dynamic Values?

In production, applications typically read the URI from static configuration:

```properties
spring.neo4j.uri=bolt://neo4j.internal:7687
spring.neo4j.authentication.username=neo4j
spring.neo4j.authentication.password=secret
```

In tests, Testcontainers may assign a random host port to avoid conflicts with other services. Therefore, you cannot assume Neo4j is always running on `localhost:7687`.

A `Neo4jContainer` exposes the following details after startup:

- Bolt URL, such as `bolt://localhost:<mapped-port>`.
- Username `neo4j`.
- Password configured via `withAdminPassword(...)` or managed by the container.

Spring needs these values when creating the `Driver`. If properties still point to a production server or default address, tests could connect to the wrong database, fail due to bad credentials, or run against an unrelated local Neo4j instance.

```mermaid
flowchart TD
    A["JUnit starts test"] --> B["Testcontainers starts Neo4j"]
    B --> C["Obtain Bolt URL and credentials"]
    C --> D["Register dynamic properties or ConnectionDetails"]
    D --> E["Spring creates Neo4j Driver"]
    E --> F["SDN creates repositories and templates"]
    F --> G["Integration test runs against real Neo4j"]
```

The goal is to configure the Spring context from the exact container managed by the test before database connection beans are initialized.

## 2. Required Dependencies

An integration test typically needs:

- Spring Boot test support.
- Spring Data Neo4j or `spring-boot-starter-data-neo4j`.
- Testcontainers JUnit Jupiter integration.
- Testcontainers Neo4j module.
- `spring-boot-testcontainers` if using `@ServiceConnection`.

Gradle Kotlin DSL example for Spring Boot 4.x and Testcontainers 2.x:

Testcontainers 2.x uses a new package import for Neo4jContainer. With Spring Boot 3.1–3.5, projects typically use Testcontainers 1.x via Boot's dependency management and import Neo4jContainer from the older package. `@ServiceConnection` has been available since Boot 3.1, though you should not arbitrarily combine Testcontainers 2.x with an older Boot 3.x release.

```kotlin
dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")

    // Only needed when using @ServiceConnection.
    testImplementation("org.springframework.boot:spring-boot-testcontainers")

    testImplementation(platform("org.testcontainers:testcontainers-bom:2.0.5"))
    testImplementation("org.testcontainers:testcontainers-junit-jupiter")
    testImplementation("org.testcontainers:testcontainers-neo4j")
}
```

Use the Testcontainers version managed compatibly with your project's Spring Boot version. The example above shows the declaration for Testcontainers 2.x; do not force version 2.x onto an older Spring Boot project if the project's dependency management expects Testcontainers 1.x.

Testcontainers 2.x uses package `org.testcontainers.neo4j.Neo4jContainer`. In Testcontainers 1.x, the class typically resides in package `org.testcontainers.containers.Neo4jContainer`. When upgrading major versions, verify both dependency artifacts and package imports; do not mix examples from the two generations.

## 3. Using @DynamicPropertySource

`@DynamicPropertySource` belongs to the Spring TestContext Framework, introduced in Spring Framework 5.2.5. The annotated method must be `static` and accept exactly one `DynamicPropertyRegistry` parameter.

The registry adds property name and supplier pairs to the Spring `Environment`. A supplier is invoked only when the property value is resolved, so pass method references like `neo4j::getBoltUrl` rather than reading the value prematurely.

Example using `@DataNeo4jTest` to test a repository:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.data.neo4j.DataNeo4jTest;
import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.neo4j.Neo4jContainer;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@DataNeo4jTest
class MovieRepositoryTest {

    @Container
    static final Neo4jContainer<?> neo4j =
            new Neo4jContainer<>("neo4j:5")
                    .withAdminPassword("test-password");

    @DynamicPropertySource
    static void neo4jProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.neo4j.uri", neo4j::getBoltUrl);
        registry.add(
                "spring.neo4j.authentication.username",
                () -> "neo4j");
        registry.add(
                "spring.neo4j.authentication.password",
                neo4j::getAdminPassword);
    }

    @Autowired
    Neo4jClient neo4jClient;

    @Test
    void connectsToTheContainer() {
        Long count = neo4jClient.query("MATCH (n) RETURN count(n)")
                .fetchAs(Long.class)
                .one()
                .orElseThrow();

        assertThat(count).isZero();
    }
}
```

In this example:

1. `@Testcontainers` activates Testcontainers' JUnit Jupiter extension.
2. `@Container` marks the container managed by the extension.
3. `static` scopes the container to the test class rather than restarting it for each method.
4. `@DynamicPropertySource` registers the URI, username, and password.
5. `@DataNeo4jTest` creates the SDN test slice, including the necessary repository components.

`Neo4jContainer` is configured with an explicit password so the test can register the exact same value the container uses. In projects using `withoutAuthentication()`, do not register a dummy username/password; connection configuration must accurately reflect the container's authentication mode.

### Neo4j Properties to Register

| Property | Value Obtained from Container |
|---|---|
| `spring.neo4j.uri` | `neo4j::getBoltUrl` |
| `spring.neo4j.authentication.username` | Typically `neo4j` |
| `spring.neo4j.authentication.password` | `neo4j::getAdminPassword` |

Spring Boot uses the `spring.neo4j.*` prefix to configure the Neo4j Driver. Do not mistakenly use properties from another client or legacy Neo4j-OGM configuration.

## 4. How Spring Processes Dynamic Properties

`DynamicPropertyRegistry.add(name, supplier)` registers a property whose value is fetched dynamically. The supplier is invoked when Spring needs to resolve the property, not necessarily immediately when the `@DynamicPropertySource` method executes.

Example:

```java
@DynamicPropertySource
static void neo4jProperties(DynamicPropertyRegistry registry) {
    registry.add("spring.neo4j.uri", neo4j::getBoltUrl);
    registry.add("spring.neo4j.authentication.password",
            neo4j::getAdminPassword);
}
```

This is the recommended approach because the container may expose a random mapped port after startup. Do not hardcode `bolt://localhost:7687` and do not assemble the URI manually from a default port.

Dynamic properties have higher precedence than:

- Properties from `@TestPropertySource`.
- Operating system environment variables.
- Java system properties.
- Properties declared via `@PropertySource` or added normally in the application context.

Thus, tests can override environment connection settings without modifying the application's `application.properties`.

However, if Spring Boot is using `@ServiceConnection`, the `ConnectionDetails` from the service connection takes precedence over connection-related properties. Do not register the same URI via both mechanisms and expect the dynamic property to win.

## 5. Using @ServiceConnection in Spring Boot

Spring Boot introduced `@ServiceConnection` in version 3.1. This annotation lets Boot recognize the container type and automatically create the corresponding `ConnectionDetails` bean.

For Neo4j, Boot creates `Neo4jConnectionDetails`. Neo4j auto-configuration uses this bean to create the Driver connecting to the container. The application does not need to register URI, username, and password separately.

Example using Spring Boot 4.x and Testcontainers 2.x:

```java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.neo4j.Neo4jContainer;

@Testcontainers
@SpringBootTest
class MovieIntegrationTest {

    @Container
    @ServiceConnection
    static final Neo4jContainer<?> neo4j =
            new Neo4jContainer<>("neo4j:5")
                    .withAdminPassword("test-password");

    @Test
    void applicationContextConnectsToNeo4j() {
        // Test using injected repositories, services, or Neo4jClient.
    }
}
```

Spring Boot automatically creates `Neo4jConnectionDetails` from `Neo4jContainer`. Auto-configuration uses these connection details to connect to Neo4j inside the container.

To use service connections, add the `org.springframework.boot:spring-boot-testcontainers` dependency to the test classpath. Having only `spring-boot-starter-test` and the Testcontainers Neo4j module is not enough to activate this mechanism.

### Why Does This Require Less Code?

With `@DynamicPropertySource`, the test must know Spring Boot's property names and map each value manually. With `@ServiceConnection`, Boot understands the container type and translates it into a connection abstraction:

```text
Neo4jContainer
      |
      v
@ServiceConnection
      |
      v
Neo4jConnectionDetails
      |
      v
Neo4j auto-configuration
      |
      v
Neo4j Driver
```

Tests do not need to depend directly on the `spring.neo4j.uri` property name or authentication property structure.

## 6. Managing the Container Along the ApplicationContext Lifecycle

Both examples above use the JUnit extension to manage the container. With a static `@Container`, Testcontainers starts the container before the tests in the class and stops it after the class finishes. With a non-static field, the container is typically started and stopped for each test method.

The Spring TestContext Framework can cache and reuse an `ApplicationContext` across multiple test classes. If the container is stopped by the JUnit extension while Spring still holds a context containing a Neo4j Driver pointing to that container, subsequent tests will fail because the Driver is connecting to a stopped server.

When you need to keep the context usable throughout caching, you can let Spring Boot manage the container as a bean:

```java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.testcontainers.neo4j.Neo4jContainer;

@TestConfiguration(proxyBeanMethods = false)
class Neo4jContainerConfiguration {

    @Bean
    @ServiceConnection
    Neo4jContainer<?> neo4jContainer() {
        return new Neo4jContainer<>("neo4j:5")
                .withAdminPassword("test-password");
    }
}
```

Import the configuration into the test:

```java
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;

@SpringBootTest
@Import(Neo4jContainerConfiguration.class)
class MovieIntegrationTest {
    // Container is managed alongside the ApplicationContext lifecycle.
}
```

The container bean is created and stopped with the ApplicationContext. When the context is cached, the container remains running to serve test classes reusing that context.

With Boot versions supporting `@ImportTestcontainers`, shared container declarations can be organized in a separate interface or class and imported into tests. This organization is helpful when multiple test classes need to share a single container configuration.

Do not arbitrarily combine JUnit lifecycle and Spring bean lifecycle on the same container instance. Choose one owner to manage start/stop to avoid premature shutdown or duplicate startup.

## 7. Comparing @DynamicPropertySource and @ServiceConnection

| Criterion | `@DynamicPropertySource` | `@ServiceConnection` |
|---|---|---|
| Provider | Spring TestContext Framework | Spring Boot |
| Minimum version | Spring Framework 5.2.5 | Spring Boot 3.1 |
| How it works | Registers properties via suppliers | Creates `ConnectionDetails` from the container |
| Neo4j URI | Test registers `spring.neo4j.uri` itself | Boot infers it from `Neo4jContainer` |
| Credentials | Test registers username/password itself | Boot retrieves credentials from the container |
| Flexibility | Registers arbitrary properties for many resource types | Focused on Boot-supported service types |
| Dedicated dependency | Spring Test | `spring-boot-testcontainers` |
| Best suited for | Non-Boot Spring, custom properties, unsupported containers | Spring Boot auto-configuration and recognized containers |

### When to Choose DynamicPropertySource?

- The project uses Spring Framework without Spring Boot.
- The project uses Spring Boot older than 3.1.
- The resource is a custom container or external service without a matching `ConnectionDetails` factory.
- The test needs to register custom properties beyond Boot-supported connection details.
- You need exact control over every property passed into `Environment`.

### When to Choose ServiceConnection?

- The project uses Spring Boot 3.1 or newer.
- Testcontainers provides a container type recognized by Boot, such as `Neo4jContainer`.
- The application uses Boot's default Neo4j auto-configuration.
- The test only needs to connect to the container and does not need to manually manage multiple connection properties.

For a modern Spring Boot project using Neo4j Testcontainers, `@ServiceConnection` is usually the cleaner choice. `@DynamicPropertySource` remains valuable when custom properties or special resources need to be wired.

## 8. Combining Service Connections with Custom Properties

A test may need both to connect to Neo4j via a service connection and to register custom dynamic properties for the application. Both mechanisms can coexist when they manage different values.

For example, the service connection supplies the Neo4j endpoint, while a dynamic property supplies the URL of a test stub:

```java
@DynamicPropertySource
static void externalServiceProperties(DynamicPropertyRegistry registry) {
    registry.add("catalog.stub-url", catalogStub::getUrl);
}
```

There is no need to re-register `spring.neo4j.uri`, username, or password if `@ServiceConnection` already creates `Neo4jConnectionDetails`.

If you need to change Neo4j settings not represented by `Neo4jConnectionDetails`, verify whether the property is actually consumed by auto-configuration or overridden by connection details. Do not assume every property under `spring.neo4j.*` overrides a service connection.

## 9. Using GenericContainer or Custom Images

When using GenericContainer in the example below, import the class from the `org.testcontainers.containers` package.

Spring Boot primarily recognizes service connections by container type or Docker image name. Therefore, using the typed `Neo4jContainer` is usually simplest:

```java
@Container
@ServiceConnection
static Neo4jContainer<?> neo4j =
        new Neo4jContainer<>("neo4j:5");
```

If using `GenericContainer<?>` with a custom Neo4j image, Boot cannot always infer the service type from the Java type. You can supply the service name explicitly:

```java
@Container
@ServiceConnection(name = "neo4j")
static GenericContainer<?> neo4j =
        new GenericContainer<>("registry.example/neo4j-test:5")
                .withExposedPorts(7687);
```

However, the custom container must actually expose the protocol and connection info required by the Neo4j driver. `name = "neo4j"` only helps Boot select the connection details factory; it does not magically make an arbitrary image Neo4j-compatible.

If a custom container does not expose the details expected by the factory or uses a custom authentication scheme, `@DynamicPropertySource` or explicit Driver configuration may be more appropriate.

## 10. Using with @DataNeo4jTest and @SpringBootTest

`@ServiceConnection` configures beans auto-configured by Spring Boot. If the application defines its own `Driver` or connection bean that causes auto-configuration to back off, do not assume the service connection will automatically configure that custom bean; configure the custom bean from `Neo4jConnectionDetails` or the appropriate properties.

The two test annotations have different scopes:

| Annotation | Scope |
|---|---|
| `@DataNeo4jTest` | Test slice for entities, repositories, mapping, and Neo4j data access components |
| `@SpringBootTest` | Initializes the full Spring Boot application context for multi-layer integration testing |

With `@DataNeo4jTest`, tests typically need repositories, `Neo4jClient`, or `Neo4jTemplate`. You can use `@DynamicPropertySource` to provide the Testcontainers connection as shown in section 3.

With `@SpringBootTest`, you can test services, transactions, security, or other integrated beans. This is where `@ServiceConnection` often shines, as Boot automatically configures the Neo4j Driver for the whole application.

Do not use `@SpringBootTest` for every repository test when a test slice suffices. A full context initializes more beans and slows down tests.

## 11. Verifying Configuration Connected to the Right Container

Once the context initializes, verify with a small query rather than merely checking that Spring created the beans.

Example:

```java
@Autowired
Neo4jClient neo4jClient;

@Test
void executesQueryAgainstTestDatabase() {
    Optional<Long> count = neo4jClient.query(
                    "MATCH (n) RETURN count(n)")
            .fetchAs(Long.class)
            .one();

    assertThat(count).contains(0L);
}
```

This test assumes the container uses a fresh database with no fixtures yet. If the test has seeded data, verify using a node or marker created specifically for that test.

With a repository, you can save and reload an entity:

```java
@Autowired
MovieRepository movieRepository;

@Test
void savesAndLoadsMovie() {
    Movie movie = new Movie("movie-42", "Graph Testing");

    movieRepository.save(movie);

    Optional<Movie> loaded = movieRepository.findById("movie-42");

    assertThat(loaded)
            .isPresent()
            .get()
            .extracting(Movie::getTitle)
            .isEqualTo("Graph Testing");
}
```

The example assumes the entity has an appropriate constructor and repository. What needs verification is that the operation genuinely goes through SDN and the Neo4j container, rather than a mocked repository.

## 12. Common Pitfalls

| Error | Cause | Resolution |
|---|---|---|
| Connects to `localhost:7687` instead of container | Using hardcoded URI | Use `getBoltUrl()` or `@ServiceConnection` |
| Authentication failed | Password property does not match container | Use matching `withAdminPassword()` and `getAdminPassword()` |
| `@ServiceConnection` not found | Missing `spring-boot-testcontainers` | Add the module to test classpath |
| `Neo4jContainer` not found after upgrade | Testcontainers package changed | Check imports for the major version |
| `@DynamicPropertySource` does not run | Method is non-static or has wrong parameters | Use static method taking `DynamicPropertyRegistry` |
| Supplier returns value too early | Invoked getter directly during registration | Use method reference or lambda |
| Dynamic property fails to override config as expected | `ConnectionDetails` exists from service connection | Check precedence and avoid duplicate URI registration |
| Driver connects to stopped container | JUnit stopped container while Spring context remained cached | Manage container along Spring context lifecycle or configure caching appropriately |
| Container restarts for every test | Non-static field with `@Container` | Use static container when sharing across test class |
| Boot does not recognize GenericContainer | Cannot infer which service the image represents | Use typed container or `@ServiceConnection(name = "neo4j")` |
| Tests only pass locally | CI lacks a Docker-compatible runtime | Configure container runtime in CI and inspect Testcontainers logs |
| Connects to wrong external database | Production properties still active | Verify dynamic URI and never use production credentials in tests |

## 13. Pre-Integration-Test Checklist

1. Which Spring Framework and Spring Boot versions does the project use?
2. Does Spring Framework support `@DynamicPropertySource`?
3. Is Spring Boot 3.1 or newer so `@ServiceConnection` is available?
4. Is the Testcontainers version 1.x or 2.x?
5. Do package imports and Neo4j module dependencies match the Testcontainers version?
6. Does the test need `@DataNeo4jTest` or full `@SpringBootTest`?
7. Does the container use authentication and where is the password configured?
8. Is the URI retrieved from `getBoltUrl()` or `Neo4jConnectionDetails`?
9. Is the container lifecycle compatible with Spring `ApplicationContext` caching?
10. Is there a real query test confirming connection to the right container?

## 14. Self-Check

1. Why should you not hardcode `bolt://localhost:7687` when using Testcontainers?
2. Which Spring Framework version introduced `@DynamicPropertySource`?
3. What signature must a method annotated with `@DynamicPropertySource` follow?
4. Why does `DynamicPropertyRegistry` accept a `Supplier` rather than just a precomputed value?
5. What precedence do dynamic properties have compared to `@TestPropertySource` and environment variables?
6. Which Spring Boot version introduced `@ServiceConnection`?
7. How does `Neo4jConnectionDetails` help Boot configure the Neo4j Driver?
8. Which dependency is required to use `@ServiceConnection` with Testcontainers?
9. When should you choose `@DynamicPropertySource` over `@ServiceConnection`?
10. Why might JUnit stop a container while Spring keeps a cached `ApplicationContext`?
11. What is the difference between Testcontainers 1.x and 2.x regarding the `Neo4jContainer` package?
12. Why should you run a real query to confirm the test is connected to the right Neo4j container?

Understanding both dynamic connection mechanisms enables learners to configure Neo4j Testcontainers matching their exact Spring Framework, Spring Boot, and Testcontainers versions; choose between dynamic properties and service connections; and avoid lifecycle bugs where Spring's Driver continues pointing to a stopped container.

## References

- [Spring Boot — Testcontainers and Service Connections](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html)
- [Spring Boot 3.1 — Improved Testcontainers Support](https://spring.io/blog/2023/06/23/improved-testcontainers-support-in-spring-boot-3-1/)
- [Spring Framework — Context Configuration with Dynamic Property Sources](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/dynamic-property-sources.html)
- [Spring Data Neo4j — Testing with Spring Boot](https://docs.spring.io/spring-data/neo4j/reference/testing/testing-with-spring-boot.html)
- [Testcontainers for Java — Neo4j Module](https://java.testcontainers.org/modules/databases/neo4j/)
