# Organizing Integration Tests in JUnit Platform

## 1. Why Organize Integration Tests into a Separate Test Suite?

In a Spring Boot application, a test verifying a pure calculation function can run in a few milliseconds; a test calling a REST API, querying PostgreSQL, or sending a message through Kafka may need to start an application context, containers, migrations, and listeners. If all of these are mixed into a single group without conventions, development teams typically face three problems:

- **Missing test evidence:** CI only runs classes named `*Test` and skips `*IT` classes; pull requests pass green even though migrations/database behavior were never checked.
- **Wrong test scope:** every change to a pure function has to wait for PostgreSQL/Kafka to start; or mock-based tests are reported as "integration" even though they never connect to real infrastructure.
- **Hard to investigate and isolate:** tests share data, depend on execution order, and behave differently between IDE, build commands, and CI; infrastructure errors get mistaken for business logic bugs.

**JUnit Platform** provides the foundation for discovering and executing tests from multiple test engines. **JUnit Jupiter** provides the test-writing API and extension model. **Build tools** such as Gradle or Maven decide which group is selected, which command runs, and when failures stop the pipeline. **Spring TestContext and Testcontainers** connect those tests to the application and its real dependencies.

In the **JUnit and Build** chapter of module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, we organize tests to verify real interactions across APIs, services, databases, messaging, and external dependencies. Examples use JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build a stable CI test suite.

### Learning Objectives

After this lesson, you can:

1. Distinguish JUnit Platform, Jupiter, TestEngine, extensions, and the role of Gradle/Maven.
2. Name, tag, group tests by scope, and run the right test suite from an IDE or CI.
3. Use `@BeforeEach`, `@BeforeAll`, `@TestInstance`, and Spring TestContext with the proper lifecycle.
4. Write integration tests using `MockMvc`, PostgreSQL Testcontainers, and assertions on committed data.
5. Separate unit and integration sets in Gradle or Maven without missing or duplicating tests.
6. Control parallel execution, shared resources, container lifecycles, reports, and CI failure diagnostics.

## 2. JUnit Platform, Jupiter, and TestEngine: Three Distinct Roles

In the modern JUnit ecosystem, you should not lump everything together under "JUnit runner."

| Component | Responsibility | Example |
| --- | --- | --- |
| **JUnit Platform** | Standardizes test discovery, filtering, planning, and execution across engines | IDE or Gradle requests running tests tagged `integration` |
| **JUnit Jupiter** | API and engine for tests written with `@Test`, `@ParameterizedTest`, `@Nested`, and extensions | A test verifying an enrollment creation API |
| **TestEngine** | Engine enabling the Platform to discover and run a test type | Jupiter engine; Vintage engine when running legacy JUnit 4 tests |
| **JUnit Platform Suite** | Declares test groups by package/class/tag/engine via annotations | `@Suite`, `@SelectPackages`, `@IncludeTags` |
| **Spring TestContext / SpringExtension** | Creates/caches ApplicationContext, injects beans, manages Spring integration | `@SpringBootTest`, `@ActiveProfiles`, `@Sql` |
| **Testcontainers JUnit Jupiter extension** | Starts/stops containers according to test lifecycle when using `@Testcontainers` and `@Container` | PostgreSQL/Kafka running during tests |
| **Gradle/Maven** | Builds classpaths, selects test tasks/phases, passes filters, outputs reports, and returns exit codes | `./gradlew integrationTest`; `mvn verify` |

Typical execution path:

```mermaid
flowchart TB
    Entry["IDE / Gradle / Maven / CI"] --> Launcher["JUnit Platform Launcher"]
    Launcher --> Filters["Discovery + selectors + tag filters"]
    Filters --> Jupiter["Jupiter TestEngine"]
    Filters --> Other["Other engines if installed"]
    Jupiter --> Lifecycle["JUnit lifecycle<br/>@BeforeEach, @Test, @AfterEach"]
    Lifecycle --> Extensions["SpringExtension + TestcontainersExtension"]
    Extensions --> App["Spring ApplicationContext<br/>Controller → Service → Repository"]
    App --> Pg[("PostgreSQL Testcontainer")]
    Extensions --> Broker[("Kafka / HTTP stub if in scope")]
    Jupiter --> Result["Test result + report"]
    Result --> Entry
```

JUnit Platform **does not automatically know** whether a test needs Docker. A class tagged `integration` is only metadata; to test a real database, test code must still start the database/adapter and send requests across the boundary being proved.

### Discovery vs. Execution

**Discovery** decides which tests belong to the run set: classes/packages, names, engines, tags, file patterns, and build-tool filters. **Execution** starts the lifecycle, invokes test methods, and aggregates results. A test excluded by a filter produces no pass/fail result because **it never ran**.

This is why when CI reports "BUILD SUCCESSFUL" yet no database tests appear, you need to check **discovered test counts, tags, class names, and tasks/phases** before concluding the application code is correct.

## 3. Directory, Class Naming, and Tag Conventions

There are two common ways to organize tests; choosing consistently matters more than picking one universal template.

### Option A — Shared `src/test/java`, Separated by JUnit Tags

```text
src/
  main/java/com/example/learning/...
  test/java/com/example/learning/
    enrollment/
      EnrollmentServiceTest.java
      EnrollmentControllerWebTest.java
      EnrollmentApiIntegrationTest.java
    messaging/
      EnrollmentPublisherIntegrationTest.java
      AccessConsumerIntegrationTest.java
  test/resources/
    application-test.yml
    db/testdata/...
```

Both unit test and integration test classes are compiled from the `test` source set; at execution time, Gradle/JUnit filters by tag. For example:

```java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag("integration")
@Tag("database")
class EnrollmentRepositoryIntegrationTest {

    @Test
    void uniqueConstraintRejectsDuplicateEnrollment() {
        // Initialize a real DB and verify the real constraint in a complete test.
    }
}
```

The name `IntegrationTest` ends with `Test`, so it matches many default class filters. The `integration` tag marks suite selection; the `database` tag enables finer filtering by dependency. Conventions should be centralized in the project so integration classes do not **forget to include the tag**.

**Pros:** minimal build configuration, easy to use `MockMvc`/Spring test and share test dependencies. **Cons:** all integration tests still compile during general test compilation; it separates the **execution** step but does not separate classpaths or source compilation.

### Option B — Separate Source Set or Test Suite

```text
src/
  main/java/...
  test/java/...              # Unit and web slice tests
  integrationTest/java/...   # API-to-DB, messaging, external HTTP
  integrationTest/resources/
    application-test.yml
    db/testdata/...
```

Gradle can configure an additional source set or use the JVM Test Suite plugin; Maven projects can follow Surefire/Failsafe conventions or add a test source root if needed. This separates source code and classpaths, but requires explicit management of dependencies, resources, and tasks/phases. **Do not** create a new directory assuming the build will automatically discover and run it.

### Which Tags Should You Apply?

| Tag | Suggested Meaning | Notes |
| --- | --- | --- |
| `integration` | Test crosses at least one boundary between real components | Not merely because a class extends something or uses `@SpringBootTest` |
| `database` | Involves SQL/JPA/JDBC against a real database | Does not apply to tests mocking repositories |
| `messaging` | Goes through a real broker, serializer/listener, or publisher | Calling `consumer.handle` directly is not enough |
| `external-http` | Runs a real HTTP client against a stub/sandbox server | May use WireMock |
| `slow` | High-cost group run only on a schedule/specific verification gate | Avoid using as a substitute for scope description |

Avoid dozens of hard-to-maintain tags. A practical rule is a **high-level purpose tag** (`integration`) plus a **primary risk dependency tag** (`database` or `messaging`) when filtering is needed.

### Grouping Tags with a Custom Annotation

If many classes declare `@Tag("integration")`, you can create a project annotation:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import org.junit.jupiter.api.Tag;

@Target({ElementType.TYPE, ElementType.METHOD})
@Retention(RetentionPolicy.RUNTIME)
@Tag("integration")
public @interface IntegrationTestTag {}
```

Then annotate test classes with `@IntegrationTestTag`. JUnit Jupiter supports meta-annotations such as `@Tag`. This annotation only packages metadata; it **does not automatically start Spring or Testcontainers**. Avoid naming it `@IntegrationTest` if another annotation with that name and different behavior already exists in the project.

## 4. Test Lifecycle in Jupiter: Setting Up Data at the Right Time

JUnit Jupiter provides lifecycle hooks:

| Hook | When It Runs | Recommended Use |
| --- | --- | --- |
| `@BeforeAll` | Once before all test methods in the class | Prepare class-level test resources, check baseline preconditions |
| `@BeforeEach` | Before each test method execution | Create learner/course fixtures with unique IDs |
| `@Test` | Scenario action and assertions | Call API, query DB, observe events |
| `@AfterEach` | After each test method | Reset stubs, clean up data by ID if needed |
| `@AfterAll` | After all test methods in the class | Release self-managed resources |
| `@TestInstance(PER_CLASS)` | One shared test instance for the entire class | Allows non-static `@BeforeAll` and intentional state sharing |
| `@Nested` | Groups sub-scenarios via nested classes | Separates success and rejection cases |

By default, Jupiter creates a **new test instance per test method** (`PER_METHOD`). This prevents accidentally sharing mutable fields across tests. If switched to `PER_CLASS`, fields such as `learnerId` or counters can carry over from the previous test to the next; you must actively reset them and consider thread safety if running in parallel.

### Containers and Fixtures Have Different Lifecycles

With the Testcontainers JUnit Jupiter extension:

```java
@Testcontainers
class ExampleDatabaseIT {
    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @BeforeEach
    void createFixture() {
        // Each test creates its own data after the container has started.
    }
}
```

A `static` container is typically managed at the **test class** level; a non-static container is managed at the **test method** level in the extension mechanism. For multi-method tests, using one class-level container and per-method fixtures usually balances speed with independence. Do not rely on method execution order to prepare data.

When combining with the **Spring TestContext cache**, watch out for one pitfall: Spring may reuse an application context across test classes while a static `@Container` from an earlier class has already stopped. The cached context may hold a datasource pointing to the old container. Design container lifecycles and context caching consistently—for example, give classes with private containers separate contexts or manage shared containers with an appropriate lifecycle; do not rush to add `@DirtiesContext` to every test because it slows CI down.

### Avoid Order-Dependent Testing

```java
// Anti-pattern if two tests depend on each other:
@Test void firstCreatesEnrollment() { /* ... */ }
@Test void secondReadsEnrollmentCreatedByFirst() { /* ... */ }
```

JUnit should not be used as a workflow engine where each test leaves state for the next. If you need to verify a "create then query" flow, put the entire scenario in **one test method** or create the fixture in `@BeforeEach`. `@TestMethodOrder` has legitimate uses for very specific workflow tests, but it should never be a fix for coupled fixtures.

## 5. End-to-End Example for the API-to-PostgreSQL Scope

The following example assumes a Spring Boot application has:

- A REST endpoint `POST /api/enrollments` accepting `learnerId` and `courseId`;
- A service creating an enrollment with status `ACTIVE`; successful requests return `201`;
- Duplicate enrollment requests for the same ID pair are rejected with `409`;
- PostgreSQL has tables `learners(id, email)`, `courses(id, code, status)`, and `enrollments(id, learner_id, course_id, status)`;
- Migrations have created the tables and unique constraint `(learner_id, course_id)`.

These endpoints, schemas, and status codes are used to **illustrate how to organize tests**, not to prescribe them for real applications. Adjust fixtures, authorization, and dependencies to match your project.

### 5.1. Complete Integration Test Class Pattern

```java
import java.util.UUID;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Tag("integration")
@Tag("database")
@Testcontainers
@SpringBootTest
@ActiveProfiles("test")
@AutoConfigureMockMvc
class EnrollmentApiIntegrationTest {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;

    private UUID learnerId;
    private UUID courseId;

    @BeforeEach
    void createIndependentFixture() {
        learnerId = UUID.randomUUID();
        courseId = UUID.randomUUID();

        jdbc.update(
            "INSERT INTO learners(id, email) VALUES (?, ?)",
            learnerId, "learner-" + learnerId + "@example.test"
        );
        jdbc.update(
            "INSERT INTO courses(id, code, status) VALUES (?, ?, ?)",
            courseId, "course-" + courseId, "OPEN"
        );
    }

    @Test
    void postCreatesActiveEnrollmentInPostgres() throws Exception {
        mvc.perform(post("/api/enrollments")
                .contentType(MediaType.APPLICATION_JSON)
                .content(requestBody()))
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.status").value("ACTIVE"));

        String storedStatus = jdbc.queryForObject(
            """
            SELECT status FROM enrollments
            WHERE learner_id = ? AND course_id = ?
            """,
            String.class, learnerId, courseId
        );
        assertThat(storedStatus).isEqualTo("ACTIVE");
    }

    @Test
    void duplicateIsRejectedWithoutCreatingSecondRow() throws Exception {
        mvc.perform(post("/api/enrollments")
                .contentType(MediaType.APPLICATION_JSON)
                .content(requestBody()))
            .andExpect(status().isCreated());

        mvc.perform(post("/api/enrollments")
                .contentType(MediaType.APPLICATION_JSON)
                .content(requestBody()))
            .andExpect(status().isConflict());

        Integer rows = jdbc.queryForObject(
            """
            SELECT COUNT(*) FROM enrollments
            WHERE learner_id = ? AND course_id = ?
            """,
            Integer.class, learnerId, courseId
        );
        assertThat(rows).isEqualTo(1);
    }

    private String requestBody() {
        return """
            {"learnerId":"%s","courseId":"%s"}
            """.formatted(learnerId, courseId);
    }
}
```

This test uses Spring TestContext, `MockMvc`, PostgreSQL Testcontainers, and verifies data through real JDBC queries. When the build uses `includeTags("integration")`, JUnit Platform selects this test class. When the build uses `excludeTags("integration")`, this class is excluded from fast test runs.

**Limitations of the sample:** it does not build the endpoint/service/migrations for you, and `MockMvc` does not open an HTTP socket. If Spring Security protects the API, authenticate the test properly so requests pass through the filter chain. If you need to prove outbox and event behavior, add outbox data assertions and real Kafka tests in their own scope; do not conclude "Kafka received the event" just because the database contains an outbox row.

### 5.2. Fixture and Transaction Placement in the Lifecycle

- The `@BeforeEach` fixture creates unique IDs so tests can run independently of order.
- Calling `mvc.perform(...)` passes through the in-process REST adapter, service, repository, and PostgreSQL.
- Assertions read database state after the request rather than relying on `verify(mock)` calls.
- The test class **does not** place `@Transactional` just to roll back all changes: with `MockMvc` running on the same thread, the test's transaction can wrap the request and turn commit assertions into "false greens."

If the test uses a real HTTP server with `@SpringBootTest(webEnvironment = RANDOM_PORT)`, requests normally run on another thread and the test transaction cannot roll back data committed by the server. Use a dedicated test DB, unique IDs, and controlled cleanup.

### 5.3. Distinguishing Scope from Test Names and Annotations

`@SpringBootTest` only indicates that a Spring application context is created; it is **not enough to prove database integration**. If the repository is mocked, the test executes no real SQL. Conversely, `@DataJpaTest` with real PostgreSQL can verify JPA mappings/constraints, but it does not verify HTTP request mapping.

Write test names that reflect both the **stimulus** and the **evidence**: for example, `postCreatesActiveEnrollmentInPostgres` or `duplicateIsRejectedWithoutCreatingSecondRow`. Names like `testIntegrationWorks` are hard to read and offer no help when investigating failures.

## 6. Using `@ParameterizedTest` and `@Nested` While Keeping Tests Independent

Integration tests often have many invalid inputs sharing the same assertion pattern. JUnit Jupiter supports parameterized tests to express them clearly.

```java
@ParameterizedTest(name = "[{index}] invalid body: {0}")
@ValueSource(strings = {
    "{",
    "{\"learnerId\":\"not-a-uuid\",\"courseId\":\"22222222-2222-4222-8222-222222222222\"}",
    "{\"learnerId\":null,\"courseId\":null}"
})
void invalidRequestDoesNotCreateEnrollment(String body) throws Exception {
    mvc.perform(post("/api/enrollments")
            .contentType(MediaType.APPLICATION_JSON)
            .content(body))
        .andExpect(status().isBadRequest());
}
```

This sample assumes DTO validation for null and security allowing requests to reach MVC; otherwise, the `400` assertion must be adjusted to match the contract. Tests should also check **no side effects** when required by the scope, such as querying by a specific ID/correlation ID. Each dataset in `@ParameterizedTest` is a separate execution, so fixtures must be designed accordingly.

`@Nested` can group cases sharing the same context:

```java
@Nested
class WhenCourseIsClosed {
    @Test
    void rejectsEnrollment() {
        // Create a dedicated CLOSED fixture and verify the result.
    }
}
```

Avoid shared mutable state across nested tests or relying on one test running before another. Well-themed test groups make reports easier to read and help pinpoint which part of the contract broke.

## 7. Gradle: Two Tasks, Shared Test Sources, Tag Filtering

In a Java Gradle project using `src/test/java`, you can define a `test` task for the fast suite and an `integrationTest` task for tests tagged `integration`. The example below uses **Gradle Kotlin DSL** (`build.gradle.kts`):

```kotlin
plugins {
    java
}

dependencies {
    // Example uses dependency versions managed by Spring Boot/BOM.
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.named<Test>("test") {
    useJUnitPlatform {
        excludeTags("integration")
    }
}

val integrationTest by tasks.registering(Test::class) {
    description = "Runs JUnit Platform tests tagged integration"
    group = "verification"

    // Shared test source set: only the executed subset changes.
    testClassesDirs = sourceSets.test.get().output.classesDirs
    classpath = sourceSets.test.get().runtimeClasspath

    useJUnitPlatform {
        includeTags("integration")
    }

    shouldRunAfter(tasks.named("test"))
}

tasks.named("check") {
    dependsOn(integrationTest)
}
```

Versionless dependency coordinates are only valid when the project already imports an appropriate BOM/dependency management; a plain Gradle project must declare versions or a platform. Spring Boot/JUnit/Testcontainers must be aligned on a compatible version matrix. If using older Gradle or different plugin structures, adjust the DSL accordingly.

### Execution Commands and Semantics

```bash
./gradlew test
./gradlew integrationTest
./gradlew check

# Run a single class selected by the build task (subject to active filters):
./gradlew integrationTest --tests "*EnrollmentApiIntegrationTest"
```

| Command | Test Set Run Under Example Config | Meaning |
| --- | --- | --- |
| `./gradlew test` | Tests without the `integration` tag | Fast feedback |
| `./gradlew integrationTest` | Tests with the `integration` tag | API-to-DB, messaging, HTTP integration |
| `./gradlew check` | Verification tasks, including `test` and `integrationTest` when wired via dependency | Full pre-merge verification gate |
| `./gradlew integrationTest --tests "...` | Subset of integration tests permitted by both name and tag | Investigating a specific test |

**Two easily confused details:**

1. `shouldRunAfter` only affects **ordering when both tasks are scheduled**; it does not add `integrationTest` to `check`. The `dependsOn` line does that.
2. Both tag filtering and class names participate in selection: if an integration test forgets `@Tag("integration")`, it may mistakenly run under `test`; if a test lies outside the source set or is excluded by a class filter, neither task runs it.

In a project that only wants to run integration tests nightly, you may **omit wiring** this task into `check` and configure CI separately. However, there must be an explicit job/required check so tests are not skipped before release.

### When Do You Need a Separate Source Set?

If integration tests use heavy libraries or separate resources, use `src/integrationTest/java` and `src/integrationTest/resources`, configuring a source set/JVM Test Suite so Gradle builds corresponding compile/runtime classpaths. At that point, tests are separated not only at execution time, but also in source placement and dependencies.

A proper setup must ensure:

- Integration tests have access to `main` code, JUnit Jupiter, Spring Test, and Testcontainers.
- The test task points to the **correct** `testClassesDirs` and `classpath`.
- Resources such as `application-test.yml`, `@Sql` scripts, and JSON mappings are on the runtime classpath.
- `check` or the CI pipeline actually invokes the integration task.

Do not create a separate source set and leave the test task pointing to `sourceSets.test` if your goal is to run code from `sourceSets.integrationTest`. If using Gradle JVM Test Suite, follow the project's DSL and plugin/version; do not configure both mechanisms in parallel and run classes twice.

## 8. Maven: Using Surefire and Failsafe in the Right Build Phases

In Maven, the common convention is naming unit tests `*Test.java` and integration tests `*IT.java` under `src/test/java`. The two plugins have distinct roles:

- **Maven Surefire** runs tests during the `test` phase.
- **Maven Failsafe** runs integration tests during the `integration-test` phase and verifies results during the `verify` phase.

Basic pattern configuration example:

```xml
<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-surefire-plugin</artifactId>
      <configuration>
        <excludes>
          <exclude>**/*IT.java</exclude>
        </excludes>
      </configuration>
    </plugin>

    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-failsafe-plugin</artifactId>
      <executions>
        <execution>
          <goals>
            <goal>integration-test</goal>
            <goal>verify</goal>
          </goals>
        </execution>
      </executions>
      <configuration>
        <includes>
          <include>**/*IT.java</include>
        </includes>
      </configuration>
    </plugin>
  </plugins>
</build>
```

Plugin versions must be pinned or managed in parent/`pluginManagement` compatible with JUnit Platform; the XML snippet highlights **how classification works**. Projects configured to select by tag instead of suffix are also valid, but avoid combining conflicting filters that exclude tests or run them twice.

```bash
mvn test
mvn verify
```

In this configuration:

- `mvn test` runs the Surefire suite, typically unit tests and lightweight pattern-matched tests.
- `mvn verify` runs preceding phases, including `test`, `integration-test`, and Failsafe's `verify` step.
- Failsafe normally defers failing the build on integration test failures until the `verify` goal, allowing lifecycle post-processing steps to execute. To get the full verdict, use `mvn verify`.

**Naming note:** the Gradle example in the previous section used `EnrollmentApiIntegrationTest` with tags; if applying Maven Failsafe by suffix, you can name the class `EnrollmentApiIT` or adjust `includes` accordingly. Do not assume a test tagged `integration` will be run by Failsafe if the plugin is only selecting `**/*IT.java`.

### Choosing an Easily Verifiable Policy

| Project | Primary Policy | Verifiable Signal |
| --- | --- | --- |
| Gradle, shared source set | `@Tag("integration")` + task filter | `integrationTest` report contains exact count of tagged tests |
| Gradle, separate source set | `src/integrationTest` + separate task/suite | Compiles and executes the exact test output |
| Maven convention | `*IT.java` + Failsafe | `mvn verify` runs integration tests; Surefire does not duplicate them |
| Multiple test tracks | Additional `database`/`messaging` tags + clear pipelines | Each job reports exact test counts and dependencies used |

## 9. JUnit Platform Suite: When Is It Needed and When Not?

If you want to package a set of tests by package/tag into a named entry point, you can use the JUnit Platform Suite API:

```java
import org.junit.platform.suite.api.IncludeTags;
import org.junit.platform.suite.api.SelectPackages;
import org.junit.platform.suite.api.Suite;

@Suite
@SelectPackages("com.example.learning.integration")
@IncludeTags("integration")
public class IntegrationTestSuite {
}
```

Running a suite with JUnit Platform requires the corresponding suite dependencies (for example, `org.junit.platform:junit-platform-suite` aligned with your managed JUnit version). A suite selects tests within the declared packages/tags; it does not automatically connect those tests to a database.

**Watch out for duplicate runs:** if the build discovers test classes directly while also running a suite class that selects them, a test may execute twice. When using a suite as an entry point, configure the build/IDE to intentionally **select either the suite or the member classes**. With simple Gradle tag filtering, most projects **do not need** a suite class.

JUnit Platform also supports class/package selectors and filters in the Launcher API. Those fit specialized tooling; for normal applications, build task/tag configuration is an easier starting point to maintain.

## 10. Organizing Tests by Integration Boundary and Execution Time

Do not lump every container-backed test into one giant class. Split them by the question a failure needs to answer:

| Group | Entry Point and Real Parts | Oracle (Evidence) | Dependencies |
| --- | --- | --- | --- |
| Web slice | `MockMvc` → controller; intentionally mocked service | HTTP status, JSON, validation, service called/not called | Spring MVC |
| Persistence IT | Repository/JDBC → PostgreSQL | Mappings, constraints, migrations | PostgreSQL Testcontainers |
| API-to-DB IT | `MockMvc` → service → repository → DB | Response and post-commit data | Spring context + PostgreSQL |
| Publisher IT | Outbox → publisher → Kafka | Event topic/key/schema, retries | PostgreSQL + Kafka |
| Consumer IT | Test producer → Kafka → listener → service | DB effect, idempotency, DLQ | Kafka + DB/HTTP stub per scope |
| Outbound HTTP IT | Client adapter → HTTP stub server | URL, headers, request/response, timeouts | WireMock/MockWebServer |
| Smoke end-to-end | HTTP client → deployed service and dependencies | Critical business journey | Staging/sandbox |

Example naming and tags:

```java
@Tag("integration")
@Tag("messaging")
class EnrollmentPublisherIntegrationTest {
    // Write outbox fixture, run real publisher, consume record via Kafka.
}
```

**Which boundary is being tested dictates where mocks go.** If a test aims to prove Kafka receives messages, do not mock the producer/broker. If a test only aims to prove HTTP error mapping, you can mock the service and skip Docker.

### Asynchronous Scenarios

For publishers/consumers, do not use `Thread.sleep(2000)` as an oracle. You can use Awaitility in integration tests:

```java
await()
    .atMost(Duration.ofSeconds(10))
    .untilAsserted(() ->
        assertThat(enrollmentQueries.countProcessed(eventId))
            .isEqualTo(1)
    );
```

This code is an assertion pattern requiring the Awaitility dependency, `Duration`, and an appropriate query method. The goal is waiting for an **observable condition** and failing with a clear timeout rather than depending on CI machine speed. If verifying the **absence** of a side effect, there must be a completion signal (ack/DLQ/status) before concluding the absence is correct.

## 11. Parallel Execution: Speeding Up Without Losing Isolation

JUnit Jupiter has a parallel execution mechanism, usually enabled via configuration; never assume every test in a project always runs sequentially or is always parallelizable. For integration tests, race conditions between tests usually come from **shared resources**, not business algorithms.

Example `src/test/resources/junit-platform.properties`:

```properties
# A safe starting point for tests sharing DBs, topics, and containers.
junit.jupiter.execution.parallel.enabled=false
```

Once fixtures and infrastructure are isolated, you can evaluate increasing parallelism. For resources with a fixed identity within the same JVM, JUnit Jupiter provides `@ResourceLock`:

```java
import org.junit.jupiter.api.parallel.ResourceAccessMode;
import org.junit.jupiter.api.parallel.ResourceLock;

@ResourceLock(value = "shared-enrollment-topic",
              mode = ResourceAccessMode.READ_WRITE)
class EnrollmentMessagingIntegrationTest {
    // Tests inside the JVM respect the same resource lock.
}
```

**Limitation:** `@ResourceLock` coordinates tests managed by Jupiter within the same suitable execution process; it **does not lock resources across two JVM forks, two Gradle workers, or two CI machines**. If two pipelines share an external DB/topic, you must isolate via separate databases/schemas, topics/consumer groups, or namespaces.

### Resources to Isolate per Test

- **PostgreSQL:** unique UUIDs, separate schemas/databases/containers when needed; avoid `TRUNCATE` on shared tables across parallel tests.
- **Kafka:** unique event IDs, correlation IDs, and appropriate topics or consumer group IDs; prevent a test consumer from picking up another test's records.
- **HTTP stub:** reset mappings and recorded requests per test; do not depend on test order.
- **Clock and feature flags:** control per scenario; never let one test mutate global state and forget to restore it.
- **Spring context:** reuse when configurations are compatible; avoid mutable singletons/shared beans carrying data from earlier tests.

A test should behave consistently when **run alone, run in the full suite, and re-run**. If results change based on ordering, fix the fixture or resource ownership before reaching for `@TestMethodOrder` or increasing timeouts.

## 12. Spring TestContext, Containers, and Transactions in Failure Reports

### Context Cache

Spring TestContext normally caches ApplicationContexts to speed up runs. Two test classes with equivalent context configurations can reuse beans and datasources. However, if one class uses a PostgreSQL container whose lifecycle ends early and another class reuses that context, connections may break.

**How to handle:** clearly define whether containers are owned per class, per class group, or across the whole JVM, and design context caching accordingly. Only use `@DirtiesContext` when the context genuinely must be recreated because state/configuration was mutated, never as a substitute for fixture management.

### Test Transactions vs. Application Transactions

`@Transactional` on a test can make repository slice tests roll back data after each method, which is appropriate when verifying SQL/JPA mappings within a single transaction. But if the goal is proving **the API committed the enrollment and outbox**, an outer test transaction can blur commit boundaries.

With synchronous `MockMvc`, the test's transaction can interfere with the service's transaction. With an HTTP server running on another thread, rolling back the test does not erase data committed by the server. Therefore:

1. Fixtures must have explicit transactions/commits.
2. The test should trigger the entry point under verification.
3. Assertions on durable data must run after the business request/transaction completes, through an appropriate observation connection.
4. Outbox write failure branches must verify rollback of **both** the enrollment and the event.

### Failures When CI Lacks Docker

Testcontainers requires Docker or a compatible runtime. If a container fails to start, that is a test execution environment failure—different from business logic failing an assertion. Reports must preserve the original exception and container logs; do not skip integration tests en masse and treat a green pipeline as integration proof.

## 13. Reports, Filters, and Proof That Tests Actually Ran

When configured properly, JUnit Platform returns results to the build tool. Gradle and Maven can generate XML/HTML reports for CI display. Common paths:

```text
Gradle:
  build/test-results/test/
  build/reports/tests/test/
  build/test-results/integrationTest/
  build/reports/tests/integrationTest/

Maven:
  target/surefire-reports/
  target/failsafe-reports/
```

These are **common default paths** and may change depending on build configuration; check the actual project artifacts. In pipelines, archive test XMLs alongside relevant logs on failure so reviewers know which tests executed.

A trustworthy report answers:

- How many tests were **discovered** and how many were **executed** in the integration task/phase?
- Were tests **skipped**, **disabled**, or **filtered out**? Why?
- Did integration tests connect to real PostgreSQL/Kafka/HTTP stubs or accidentally use mocks/in-memory DBs?
- Did failure happen at **container startup**, **Spring context initialization**, **fixture setup**, **business action**, or **assertion**?
- Do tests pass when run independently and repeatedly, or only in the current order?

### Do Not Suppress Failure Signals

Avoid configuring `ignoreFailures = true` on required verification tasks or `-Dmaven.test.failure.ignore=true` on pipelines serving as quality gates. You may use them in explicitly labeled exploratory jobs, but required checks must reflect integration test failures.

One way to reduce hard-to-diagnose failures is including specific entity/event IDs in assertions and capturing container logs/stack traces from setup on failure. Never put passwords, tokens, secrets, or real user data into logs.

## 14. An Illustrative CI Plan

```mermaid
flowchart TD
    Change["Push / Pull Request"] --> Compile["Compile + static checks"]
    Compile --> Unit["JUnit task: test<br/>exclude integration"]
    Unit --> Integration["JUnit task: integrationTest<br/>include integration"]
    Integration --> Db["PostgreSQL + migrations"]
    Integration --> Msg["Kafka Testcontainers"]
    Integration --> Http["HTTP stub"]
    Db --> Reports["Reports + logs + test counts"]
    Msg --> Reports
    Http --> Reports
    Reports --> Gate{"Required checks pass?"}
    Gate -->|Yes| Ready["Ready for review / merge per policy"]
    Gate -->|No| Fix["Investigate test and environment"]
```

**Practical recommendation:** fast unit tests run on every commit; integration tests covering critical boundaries run on PRs and before merge; end-to-end smoke tests run in staging after deployment. If the integration suite grows large, split tasks/jobs by `database`, `messaging`, and `external-http` tags, while keeping an aggregate gate to ensure no mandatory group is omitted.

When splitting jobs by tag, do not assume multiple tags in one filter imply logical AND. Check tag expression syntax and build tool semantics. For instance, JUnit Platform has tag expressions to select `integration` combined with `database`; simply passing multiple tags to a filter can mean **accepting any one of the tags**, depending on the configuration API.

## 15. Common Configuration and Organization Mistakes

| Symptom | Likely Cause | Fix |
| --- | --- | --- |
| Task `integrationTest` succeeds but runs 0 tests | Tag mismatch, task points to wrong source set, test not discovered | Check test counts, filters, and `testClassesDirs` |
| Integration test runs inside fast `test` | Forgot `@Tag("integration")` or misconfigured exclude filter | Standardize tags/annotations, add class checks |
| A test runs twice | Both suite class and direct discovery run; overlapping tasks | Pick one selection mechanism, avoid direct suite re-discovery |
| IDE green, CI does not run `*IT` classes | Surefire/Failsafe convention or class pattern mismatch | Align patterns and `mvn verify` command |
| Running Gradle `check` misses integration tests | Used `shouldRunAfter` without `dependsOn` | Wire verification task or explicit CI job |
| Spring context errors when moving to another class | Cached context points to stopped container | Align container lifecycle and context cache |
| DB test green on H2 but fails on deploy | Test does not use the same database engine/schema | PostgreSQL Testcontainers + real migrations |
| Integration test green yet Kafka receives no events | Mocked publisher, no real broker | Run publisher/consumer through Kafka container |
| Results change under parallel execution | Colliding fixtures/topics/groups, shared mutable state | Unique UUIDs, resource isolation, proper locks |
| Test passes only after another class runs | Order-dependent fixtures or stale data | Create independent Given state per test |
| CI hangs waiting for events | Unbounded sleep or retry without timeout | Wait on condition with timeout and logs |
| Report lacks startup root cause | Saved assertion logs only, dropped container logs | Capture Docker/Testcontainers and Spring logs |

## 16. Practical Exercise: Designing a JUnit Platform Suite for a Learning Platform

A team currently has these classes:

```text
EnrollmentDomainTest
EnrollmentControllerWebTest
EnrollmentRepositoryIntegrationTest
EnrollmentApiIntegrationTest
OutboxPublisherIntegrationTest
AccessConsumerIntegrationTest
PartnerAccessHttpIntegrationTest
```

CI currently runs only `./gradlew test`. The team discovered a broken PostgreSQL migration with no failing test; later they added an integration task, but Kafka tests ran twice and tests sharing a topic failed intermittently.

### Requirements

Identify the **tags, entry point, real dependencies, task/build command, and oracle** for each test.

| Test | Appropriate Tags | Boundary and Oracle | Task |
| --- | --- | --- | --- |
| `EnrollmentDomainTest` | No `integration` needed | Pure domain rules, no container needed | `test` |
| `EnrollmentControllerWebTest` | Can stay in fast suite if service is mocked | MVC JSON/validation/error mapping | `test` |
| `EnrollmentRepositoryIntegrationTest` | `integration`, `database` | Repository → PostgreSQL, constraints/migrations | `integrationTest` |
| `EnrollmentApiIntegrationTest` | `integration`, `database` | API → service → PostgreSQL; response + DB state | `integrationTest` |
| `OutboxPublisherIntegrationTest` | `integration`, `messaging` | Outbox → Kafka; topic/key/schema | `integrationTest` |
| `AccessConsumerIntegrationTest` | `integration`, `messaging` | Kafka → listener → service; DB effect/idempotency | `integrationTest` |
| `PartnerAccessHttpIntegrationTest` | `integration`, `external-http` | Real HTTP client → stub; headers/errors/timeouts | `integrationTest` |

**Implementation plan:**

1. Standardize classes and tags, choosing either a shared source set or a separate source set per project needs.
2. Create the `integrationTest` task with `useJUnitPlatform` and `includeTags("integration")`; exclude the same tag from `test`.
3. Attach the task to a required CI check or use a mandatory integration job; verify executed test counts in reports.
4. Use PostgreSQL/Kafka Testcontainers and HTTP stubs for the appropriate boundaries; do not draw conclusions from mocks.
5. Generate unique fixture IDs and separate topics/consumer groups when running in parallel; manage Spring context/container lifecycles.
6. Run each class standalone, run the full `integrationTest` suite, and re-run to catch order dependencies.
7. If using `@Suite` for a subset, avoid simultaneously discovering those classes directly in the same run.

### Self-Assessment Questions

1. How does JUnit Platform differ from JUnit Jupiter?
2. Why does adding `@Tag("integration")` not automatically prove a real database is used?
3. Under what conditions will a class named `*IT` be selected by a tag-based Gradle task?
4. How do `shouldRunAfter` and `dependsOn` differ?
5. Why should Maven use `mvn verify` to get a complete verdict from Failsafe?
6. Why must static `@Container` and the Spring TestContext cache coordinate lifecycles?
7. How can `@Transactional` on an API integration test distort assertions about commits?
8. When a Kafka test runs twice, how should you inspect suites, tags/filters, and resource isolation?
9. Does `@ResourceLock` protect a topic across two different CI runners?
10. What minimum evidence is needed to know integration tests actually ran in CI?

## 17. Review Checklist for an Integration Test Suite

- [ ] Class names and tags reflect the real boundary actually tested.
- [ ] Build tasks/phases discover the right classes without duplicating runs across suites.
- [ ] Commands to run the fast suite and the integration suite are unambiguous.
- [ ] The integration task/phase is a required verification gate at the right stage.
- [ ] Tests use the right entry point: HTTP/`MockMvc`, service, repository, Kafka, or HTTP client per scope.
- [ ] Dependencies under proof run for real; mocks/stubs sit outside the boundary.
- [ ] Fixtures are created independently per test method without order dependencies.
- [ ] Spring context cache and Testcontainers lifecycles are compatible.
- [ ] Test transactions do not mask application commits/rollbacks.
- [ ] Kafka and asynchronous work are awaited conditionally with timeouts.
- [ ] Parallelism settings and shared resources have an isolation strategy.
- [ ] Test count reports, skips, failures, and setup logs are archived in CI.
- [ ] Tests pass standalone, across the whole suite, and on repeated runs with consistent results.

## 18. Summary

Organizing integration tests in JUnit Platform is about designing **discovery, selection, execution, and reporting paths** matched to the boundaries being verified. JUnit Jupiter provides tests, lifecycles, and extensions; Spring TestContext boots the application and manages contexts; Testcontainers supplies real databases or brokers; and Gradle/Maven wire them into explicit tasks and CI stages. Only when tests are selected properly, use independent fixtures, verify committed side effects, and avoid duplication or omission does a "green" result serve as useful evidence that APIs, services, databases, messaging, and external dependencies work together according to contract.
