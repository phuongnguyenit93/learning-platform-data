# @DataNeo4jTest and Loaded Configuration Scope

## Lesson Objectives

After this lesson, you will be able to:

- Explain `@DataNeo4jTest` as a test slice dedicated to Spring Data Neo4j (SDN).
- Know which auto-configurations, entities, repositories, and beans are loaded by default.
- Distinguish between auto-configured Neo4j infrastructure and the Neo4j database that the test must provide itself.
- Add services, converters, test beans, and `@ConfigurationProperties` when a test needs them.
- Choose between `@DataNeo4jTest` and `@SpringBootTest` based on the scope to verify.
- Configure tests with Neo4j Testcontainers or a test harness.
- Understand default transaction rollback and limitations when testing reactive repositories.

## 1. What Is @DataNeo4jTest Used For?

`@DataNeo4jTest` is Spring Boot's slice testing annotation for Neo4j data-access components. It creates a Spring `ApplicationContext` scoped to the data-access layer required to test mapping, repositories, and queries.

A test typically needs these components:

- Entities mapped with `@Node` and `@RelationshipProperties`.
- Spring Data Neo4j repositories.
- `Neo4jClient` for running Cypher directly.
- `Neo4jTemplate` or `ReactiveNeo4jTemplate`.
- The corresponding Driver and transaction infrastructure.

`@DataNeo4jTest` lets Spring Boot auto-configure Neo4j-related components while limiting component scanning so tests start quickly and stay focused on the data layer.

Minimal example:

```java
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.data.neo4j.test.autoconfigure.DataNeo4jTest;

@DataNeo4jTest
class MovieRepositoryTest {

    @Autowired
    MovieRepository movieRepository;

}
```

With JUnit Jupiter, there is no need to add `@ExtendWith(SpringExtension.class)` because the annotation already integrates the Spring Test extension. With JUnit 4, `@RunWith(SpringRunner.class)` is required.

## 2. Note the Annotation Package by Spring Boot Version

The package of `@DataNeo4jTest` changed during Spring Boot 4's modularization. Import the exact package matching the project's Boot version.

| Spring Boot | Annotation Package | Containing Module |
| --- | --- | --- |
| Boot 3.x | `org.springframework.boot.test.autoconfigure.data.neo4j.DataNeo4jTest` | `spring-boot-test-autoconfigure`, usually pulled in via `spring-boot-starter-test` |
| Boot 4.x | `org.springframework.boot.data.neo4j.test.autoconfigure.DataNeo4jTest` | `spring-boot-data-neo4j-test` |

Test dependency example with Spring Boot 3:

```gradle
dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")
}
```

With Spring Boot 4, add the Neo4j test module alongside the standard test libraries:

```gradle
dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.boot:spring-boot-data-neo4j-test")
}
```

The Java examples in this lesson use the Boot 4 package for consistency with the current module structure. If the project uses Boot 3, replace the import `org.springframework.boot.data.neo4j.test.autoconfigure.DataNeo4jTest` with `org.springframework.boot.test.autoconfigure.data.neo4j.DataNeo4jTest`. Spring Boot versions should be managed consistently through Spring Boot dependency management or a BOM.

## 3. Which Configurations Are Loaded?

`@DataNeo4jTest` locates the main application configuration (`@SpringBootConfiguration`, typically the class with `@SpringBootApplication`) based on the test's package and then applies the test slice filters. It enables only the auto-configurations relevant to Neo4j testing.

The main infrastructure groups include:

| Component | Role |
| --- | --- |
| Neo4j Driver auto-configuration | Creates the Driver from connection details or `spring.neo4j.*` properties |
| SDN data auto-configuration | Creates mapping context, conversions, client, and template |
| Repository auto-configuration | Discovers and registers Neo4j repositories |
| Reactive Neo4j auto-configuration | Provides reactive client/template/repositories when the appropriate reactive dependencies are present |
| Transaction auto-configuration | Configures the relevant transaction infrastructure |
| Test service connection integration (if module present) | Receives connection details from Testcontainers `@ServiceConnection` |

The exact list of auto-configuration classes differs between Boot 3 and Boot 4 due to package name and module structure changes. For example, Boot 3.5 uses classes such as `Neo4jAutoConfiguration`, `Neo4jDataAutoConfiguration`, `Neo4jRepositoriesAutoConfiguration`, and their reactive variants. Boot 4 moves them into packages `org.springframework.boot.neo4j.autoconfigure` and `org.springframework.boot.data.neo4j.autoconfigure`.

What matters is understanding the enabled functional groups rather than relying on internal class names of a specific Boot version.

## 4. How Is Component Scanning Restricted?

By default, the test slice scans components belonging to the Neo4j data layer:

- Node entities annotated with `@Node`.
- Relationship properties annotated with `@RelationshipProperties`.
- Repository interfaces supported by SDN within the package scan scope.
- Auto-configurations related to Neo4j.

Regular application beans such as `@Component`, `@Service`, `@Controller`, and `@ConfigurationProperties` classes are not component-scanned as they would be in a full application.

Example:

```java
@Service
public class MovieService {

    private final MovieRepository movieRepository;

    public MovieService(MovieRepository movieRepository) {
        this.movieRepository = movieRepository;
    }
}
```

With `@DataNeo4jTest` alone, `MovieService` does not automatically appear in the context simply because it is annotated with `@Service`. The repository that the service depends on is still created, but the service must be explicitly imported if the test wants to verify it.

Similarly, a custom configuration bean:

```java
@Configuration
public class MovieSearchConfiguration {
    // Configuration beans for the application
}
```

should not be expected to load automatically in full as with `@SpringBootTest`. Add only the required configurations using `@Import` or `@TestConfiguration`.

## 5. Adding Required Services and Configurations with @Import

If you want to test a service together with a repository within the slice scope, you can import the service directly:

```java
import org.springframework.boot.data.neo4j.test.autoconfigure.DataNeo4jTest;
import org.springframework.context.annotation.Import;

@DataNeo4jTest
@Import(MovieService.class)
class MovieServiceTest {

    @Autowired
    MovieService movieService;

    @Autowired
    MovieRepository movieRepository;

}
```

`@Import` brings the exact needed class into the test context. The service's constructor dependencies, such as repositories created by the slice, are injected normally.

If you need beans only for testing, you can declare a `@TestConfiguration`:

```java
import java.time.Clock;

import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;

@TestConfiguration(proxyBeanMethods = false)
class MovieTestConfiguration {

    @Bean
    Clock testClock() {
        return Clock.systemUTC();
    }
}
```

Then import the configuration:

```java
@DataNeo4jTest
@Import({
    MovieService.class,
    MovieTestConfiguration.class
})
class MovieServiceTest {
    // Tests
}
```

This keeps the required service and test beans in the test context without enabling component scanning across the entire application.

## 6. Adding @ConfigurationProperties

If a service or converter needs a configuration class annotated with `@ConfigurationProperties`, register that class using `@EnableConfigurationProperties`:

```java
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app.movie")
public record MovieProperties(
    int maximumRecommendations,
    boolean includeUnreleased
) {
}
```

In the test:

```java
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.boot.data.neo4j.test.autoconfigure.DataNeo4jTest;

@DataNeo4jTest(properties = {
    "app.movie.maximum-recommendations=5",
    "app.movie.include-unreleased=false"
})
@EnableConfigurationProperties(MovieProperties.class)
class MovieRepositoryTest {

    @Autowired
    MovieProperties movieProperties;

}
```

`@EnableConfigurationProperties` registers the specific properties class. Without declaring it, do not assume `@ConfigurationProperties` will be automatically discovered in the test slice.

You can use the `properties` attribute of `@DataNeo4jTest` to add values to the test's Spring Environment. For longer or shared configuration sets, place them in an `application-test.properties` file and activate the test profile if the application structure requires it.

## 7. Adjusting Scope with Annotation Attributes

Beyond `properties`, the annotation provides several attributes to fine-tune the test slice:

| Attribute | Purpose |
| --- | --- |
| `includeFilters` | Adds bean types normally excluded from component scanning by the slice filter |
| `excludeFilters` | Excludes additional beans from the scan scope |
| `useDefaultFilters` | Controls whether default component scanning filters are used |
| `excludeAutoConfiguration` | Excludes one or more auto-configurations from the test |
| `properties` | Adds properties directly to the test Environment |

You can use `excludeAutoConfiguration` to exclude a specific auto-configuration using the actual class for your Boot version. Only do so when you know clearly which beans are unneeded and will not remove infrastructure the repository relies on. If a test is missing a bean due to restricted component scanning, prefer `@Import` or `@EnableConfigurationProperties` before changing global filters.

## 8. @DataNeo4jTest Does Not Create a Neo4j Database

A very common point of confusion: the test slice creates Spring infrastructure, but **does not automatically start or provision a Neo4j database** and does not generate a connection URI, username, or password.

The application still needs a reachable database. Options include:

- Neo4j Testcontainers: runs Neo4j in Docker, well suited for integration tests close to production.
- Neo4j test harness: launches an embedded Neo4j instance inside the same JVM, convenient for testing certain extensions or procedures; performance and timing do not accurately represent a production server.
- A pre-provisioned test Neo4j server: configure a dedicated URI and credentials for the test environment.

Do not point tests at shared development or production databases. Write tests can create, update, or delete nodes and relationships.

### 8.1. Configuring with Spring Boot Service Connection and Testcontainers

With Spring Boot supporting `@ServiceConnection`, Boot can obtain connection details directly from the Neo4j container. Add Spring Boot's Testcontainers module and the Testcontainers Neo4j module.

Example with Testcontainers 2.x and a Spring-managed container:

```gradle
dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.boot:spring-boot-testcontainers")
    testImplementation("org.testcontainers:testcontainers-neo4j")
}
```

Test example:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.data.neo4j.test.autoconfigure.DataNeo4jTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.testcontainers.neo4j.Neo4jContainer;

@DataNeo4jTest
@Import(MovieRepositoryTest.Neo4jContainerConfiguration.class)
class MovieRepositoryTest {

    @TestConfiguration(proxyBeanMethods = false)
    static class Neo4jContainerConfiguration {

        @Bean
        @ServiceConnection
        Neo4jContainer neo4jContainer() {
            return new Neo4jContainer("neo4j:5")
                .withAdminPassword("test-password");
        }
    }

    @Autowired
    MovieRepository movieRepository;

    @Test
    void savesAndFindsMovie() {
        Movie saved = movieRepository.save(
            new Movie("Dune")
        );

        assertThat(movieRepository.findById(saved.getId()))
            .isPresent()
            .get()
            .extracting(Movie::getTitle)
            .isEqualTo("Dune");
    }
}
```

`@ServiceConnection` produces connection details that Neo4j auto-configuration can consume. Because the container is declared as a Spring bean, Spring manages starting and stopping the container alongside the ApplicationContext; this integrates smoothly with context caching across multiple test classes. Tests do not need to manually set URI and password properties if the connection factory receives that service connection.

The package of `Neo4jContainer` depends on the Testcontainers major version. The example above uses Testcontainers 2.x; Testcontainers 1.x uses the older `org.testcontainers.containers.Neo4jContainer` package and corresponding artifact. Keep Testcontainers modules on the same major version.

### 8.2. Configuring with DynamicPropertySource

If not using `@ServiceConnection`, you can register connection properties dynamically:

```java
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

@DynamicPropertySource
static void neo4jProperties(DynamicPropertyRegistry registry) {
    registry.add("spring.neo4j.uri", neo4j::getBoltUrl);
    registry.add("spring.neo4j.authentication.username", () -> "neo4j");
    registry.add(
        "spring.neo4j.authentication.password",
        neo4j::getAdminPassword
    );
}
```

Properties are added before Spring creates the Driver. Property names must match the Spring Boot configuration in use. If the test uses a named database, you can add `spring.neo4j.database`.

If managing the container with the JUnit Testcontainers extension, pay attention to container lifecycle and Spring caching the ApplicationContext across test classes. Never let a reused context hold a Driver pointing to a container that has already stopped. You can tie the container lifecycle to the Spring context or configure the test context appropriately.

## 9. Entity, Repository, and Test Slice Example

Simple entity:

```java
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Movie")
public class Movie {

    @Id
    @GeneratedValue
    private Long id;

    private String title;

    protected Movie() {
    }

    public Movie(String title) {
        this.title = title;
    }

    public Long getId() {
        return id;
    }

    public String getTitle() {
        return title;
    }
}
```

Repository:

```java
import java.util.Optional;

import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface MovieRepository
        extends Neo4jRepository<Movie, Long> {

    Optional<Movie> findByTitle(String title);
}
```

Test slice:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.data.neo4j.test.autoconfigure.DataNeo4jTest;

@DataNeo4jTest
class MovieRepositoryTest {

    @Autowired
    MovieRepository movieRepository;

    @Test
    void savesAndFindsMovieByTitle() {
        movieRepository.save(new Movie("Dune"));

        assertThat(movieRepository.findByTitle("Dune"))
            .isPresent()
            .get()
            .extracting(Movie::getTitle)
            .isEqualTo("Dune");
    }
}
```

This test verifies entity mapping, node saving, and derived queries against a real database. In a real project, add Testcontainers, a test harness, or a Neo4j test server configuration before running.

The example uses `@GeneratedValue` so SDN manages the ID. If an entity uses an application-assigned business ID, design `@Version` according to SDN's optimistic locking rules; do not skip versioning requirements just to shorten a test example.

## 10. Beans Available for Injection in the Test Slice

Common beans a Neo4j test can use:

| Bean | When to Use |
| --- | --- |
| Repository interface | Testing CRUD, derived queries, custom `@Query` |
| `Neo4jClient` | Executing Cypher directly and checking results below the repository layer |
| `Neo4jTemplate` | Testing entity mapping and operations through the template |
| `Neo4jMappingContext` | Inspecting entity metadata or specialized mapping configuration |
| `Neo4jTransactionManager` | Testing imperative transactions |
| Reactive client/template/repository | Testing reactive data access when appropriate dependencies and auto-configurations are present |

There is no need to declare these beans manually if auto-configuration already provides them. If a bean is not created, check classpath dependencies, connection properties, package scanning, and auto-configuration conditions before adding a manual bean.

## 11. Default Transaction Behavior of @DataNeo4jTest

`@DataNeo4jTest` is meta-annotated with `@Transactional`. For imperative tests, each test method runs inside a test-managed transaction and rolls back by default when it finishes.

This keeps tests independent:

1. The test creates nodes and relationships.
2. The repository reads the data back within the same transaction.
3. Assertions verify the results.
4. Spring rolls back the transaction after the test.
5. The next test does not see the rolled-back changes.

There is no need to delete data in `@AfterEach` if all write operations properly participate in the test transaction. However, if a test uses a separate Driver/session, manual transactions, or calls external systems outside the transaction manager, changes might not roll back with the test transaction.

You can disable the default transaction for tests that need to verify real commits or run multi-transaction flows:

```java
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

@DataNeo4jTest
@Transactional(propagation = Propagation.NOT_SUPPORTED)
class NonTransactionalMovieRepositoryTest {
}
```

Once the test transaction is disabled, the test must manage its own data: use a separate database/container, clean up data by test keys, or recreate the database for each test group. Do not rely on default rollback anymore.

## 12. Special Notes When Testing Reactive Access

SDN supports both imperative and reactive programming models. However, the test transaction implicitly applied by `@DataNeo4jTest` is an imperative transaction. It does not automatically wrap reactive publishers to roll back reactive operations.

For reactive repositories:

- Do not assume test-level `@Transactional` will roll back reactive operations.
- Disable the imperative test transaction with `@Transactional(propagation = Propagation.NOT_SUPPORTED)`.
- If you need to verify reactive transactions, use `TransactionalOperator` or a reactive service with `@Transactional` returning `Mono`/`Flux` and the proper reactive transaction manager.
- Check whether the context has a `ReactiveNeo4jTransactionManager`. Do not assume having a reactive repository automatically creates the reactive transaction manager; if it is missing, declare this bean and build a `TransactionalOperator` from it.
- Subscribe to publishers in tests using `StepVerifier`; do not call `block()` as a substitute for testing a reactive pipeline.

Example test without an imperative test transaction:

```java
import org.springframework.boot.data.neo4j.test.autoconfigure.DataNeo4jTest;
import org.junit.jupiter.api.Test;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

@DataNeo4jTest
@Transactional(propagation = Propagation.NOT_SUPPORTED)
class ReactiveMovieRepositoryTest {
    // Inject reactive repository and verify with StepVerifier.
}
```

If a test needs to verify a group of reactive operations rolling back together, you can use `TransactionalOperator`:

The following example assumes the test has injected `reactiveMovieRepository` and `transactionalOperator`, and has an unsaved `movie`:

```java
import reactor.core.publisher.Mono;
import org.springframework.transaction.reactive.TransactionalOperator;
import reactor.test.StepVerifier;

Mono<Void> work = reactiveMovieRepository.save(movie)
    .then(Mono.error(new IllegalStateException("force rollback")));

StepVerifier.create(transactionalOperator.transactional(work))
    .expectError(IllegalStateException.class)
    .verify();
```

After the publisher completes, use the reactive repository to read the data back and confirm the transaction rolled back. The test must be configured with the appropriate reactive transaction manager; do not use the imperative `Neo4jTransactionManager` as a substitute.

## 13. When to Choose @SpringBootTest Instead of @DataNeo4jTest?

Choose the annotation based on the scope you want to verify:

| Need | Appropriate Annotation |
| --- | --- |
| Node/relationship mapping, repository CRUD, and queries | `@DataNeo4jTest` |
| Repository combined with `Neo4jClient` or template | `@DataNeo4jTest` |
| Business service that can be imported individually into the test slice | `@DataNeo4jTest` + `@Import` |
| Controllers, security, web filters, and HTTP endpoints | `@SpringBootTest` or `@WebMvcTest`/`@WebFluxTest` with appropriate configuration |
| Verifying the full application context and wiring across multiple modules | `@SpringBootTest` |
| Testing near-production configuration against a real database | `@SpringBootTest` + Testcontainers |

`@SpringBootTest` creates a broader context, usually including application component scanning and auto-configurations across the whole application. It suits application-level integration tests, though startup time and required dependencies are typically larger.

If you only need to test a repository, using a full context can slow down tests and let failures in web, security, or unrelated services obscure data-layer issues.

## 14. Verifying the Loaded Context Scope Directly

When unsure whether a bean is included in the slice, you can inspect the ApplicationContext directly:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationContext;
import org.springframework.boot.data.neo4j.test.autoconfigure.DataNeo4jTest;

@DataNeo4jTest
class Neo4jSliceScopeTest {

    @Autowired
    ApplicationContext applicationContext;

    @Test
    void loadsRepositoryButNotRegularServiceByDefault() {
        assertThat(applicationContext.getBeansOfType(MovieRepository.class))
            .isNotEmpty();

        assertThat(applicationContext.getBeansOfType(MovieService.class))
            .isEmpty();
    }
}
```

This snippet illustrates the default behavior when `MovieService` is not imported and no extra filters are configured. If the service class is imported by another configuration, the second assertion should reflect the actual configuration.

You can use the same approach to verify whether converters, configuration properties, or test beans were imported properly. It is a direct diagnostic when a test fails with `NoSuchBeanDefinitionException`.

## 15. Common Pitfalls

| Error | Cause | Resolution |
| --- | --- | --- |
| Cannot import `DataNeo4jTest` | Using Boot 3 package in a Boot 4 project or missing the test module | Check Boot version and dependencies |
| Repository not injected | Repository is outside the package scan or not enabled | Place test under the right root package or configure repository scanning |
| Service not injected | Regular `@Service` is excluded by slice filters | Use `@Import(Service.class)` |
| Converter or custom config missing | Configuration is outside default slice scope | Import the required configuration |
| `@ConfigurationProperties` bean missing | Test slice does not automatically scan properties classes | Use `@EnableConfigurationProperties` |
| Test context starts but cannot connect to Neo4j | URI/credentials not configured or database not running | Use Testcontainers, harness, or test server |
| Assuming test slice creates an embedded database | Confusing test infrastructure with database runtime | Provision a separate database |
| Test data remains after execution | Writes did not join the test transaction or rollback was disabled | Check transaction manager and cleanup |
| Reactive test does not roll back | Default test transaction is imperative | Use NOT_SUPPORTED and TransactionalOperator |
| Test context loads too many beans | Using `@SpringBootTest` for a simple repository test | Use `@DataNeo4jTest` |
| Context holds connection to stopped container | Container lifecycle is shorter than Spring context cache | Manage container with context or adjust cache/lifecycle |
| Tests pass individually but fail in a suite | Shared data or test order dependency | Isolate database and eliminate shared mutable state |

## 16. Process for Choosing and Configuring the Test Slice

When creating tests for an SDN feature, you can follow this sequence:

1. Determine whether you only need to test mapping/repositories or the entire application context.
2. Choose `@DataNeo4jTest` if the primary scope is the Neo4j data layer.
3. Verify the annotation package and test module for your Spring Boot version.
4. Place the test in a package where it can locate the application's `@SpringBootConfiguration`.
5. Confirm repositories and entities are within the package scan.
6. Add services/configurations via `@Import`; add properties via `@EnableConfigurationProperties`.
7. Provide a dedicated Neo4j test database via Testcontainers, test harness, or a test server.
8. Verify that imperative tests roll back properly.
9. If using reactive, disable the imperative test transaction and set up dedicated reactive transaction tests.
10. Only switch to `@SpringBootTest` when tests need to verify application-level wiring or behavior.

## 17. Self-Check Questions

1. Is `@DataNeo4jTest` a test slice or a full application context?
2. Which entity types does the annotation automatically scan?
3. Why is a `@Service` class not injected by default?
4. How do you import a service into the test slice?
5. How do you register `@ConfigurationProperties` in a test?
6. How does the package of `@DataNeo4jTest` differ between Boot 3 and Boot 4?
7. Which Neo4j auto-configuration groups are enabled in the slice?
8. Why does having a test context not mean a Neo4j database has been started?
9. How does Testcontainers `@ServiceConnection` help configure the connection?
10. Why does an imperative test transaction roll back when a test finishes?
11. Why does default rollback not apply to reactive access?
12. When should you choose `@SpringBootTest` instead of `@DataNeo4jTest`?
13. How do you verify whether a bean is actually present in the ApplicationContext?
14. Why do you need database isolation when running tests in parallel?

## References

- [Spring Boot 3.5 – DataNeo4jTest API](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/test/autoconfigure/data/neo4j/DataNeo4jTest.html)
- [Spring Boot 4.0 – DataNeo4jTest API](https://docs.spring.io/spring-boot/4.0/api/java/org/springframework/boot/data/neo4j/test/autoconfigure/DataNeo4jTest.html)
- [Spring Boot 3.5 – Test Slices and Auto-configuration](https://docs.spring.io/spring-boot/3.5/appendix/test-auto-configuration/slices.html)
- [Spring Boot 4.0 – Test Slices and Auto-configuration](https://docs.spring.io/spring-boot/4.0/appendix/test-auto-configuration/slices.html)
- [Spring Data Neo4j – Testing with Spring Boot and @DataNeo4jTest](https://docs.spring.io/spring-data/neo4j/reference/testing/testing-with-spring-boot.html)
- [Spring Boot – Testcontainers and Service Connections](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html)
- [Spring Boot – Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html)

## Conclusion

`@DataNeo4jTest` creates a focused test slice for SDN: it loads Neo4j-related auto-configurations, scans entities and repositories, and provides the appropriate client, template, and transaction infrastructure. Regular services, components, and `@ConfigurationProperties` are not automatically included in the context; import or enable the exact classes the test needs.

The test slice does not start or provision a Neo4j database. Supply a dedicated Neo4j test database via Testcontainers, a test harness, or a test server and configure connection details before Spring creates the Driver. For imperative access, test transactions roll back by default when tests finish; for reactive access, disable the imperative test transaction and manage reactive transactions with `TransactionalOperator` when testing atomicity.

Choose `@DataNeo4jTest` for mapping and repositories, deliberately expand the context when services or converters are needed, and use `@SpringBootTest` for tests requiring the entire application. Understanding configuration boundaries keeps tests faster, easier to diagnose, and accurately targeted at the component being verified.
