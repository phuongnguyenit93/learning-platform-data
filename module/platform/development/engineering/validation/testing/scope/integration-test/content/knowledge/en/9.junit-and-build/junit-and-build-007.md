# Separating Classpaths, Test Runtime, and Infrastructure-Dependent Configuration

An integration test can **compile cleanly** yet fail to run because it lacks the PostgreSQL JDBC driver, JUnit Platform launcher, a container runtime, or the right broker address. Conversely, dumping every test library into application dependencies bloats deployment artifacts, causes version conflicts, or pulls testing tools into production.

To test real integrations across APIs, services, databases, messaging, and external systems, separate three questions:

1. **What is on each classpath?** Which code is needed to compile main, unit tests, and integration tests? Which libraries are needed at runtime?
2. **How are tests executed?** How does Gradle/Maven discover and run JUnit Jupiter? Do unit and integration tests have distinct tasks, sources, and lifecycles?
3. **Which infrastructure does the environment provide?** Are Docker/container runtime, PostgreSQL, brokers, HTTP stubs, networking, secrets, and dynamic configuration ready for tests?

This lesson belongs to the **JUnit and Build** chapter of module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`. It focuses on configuring JUnit, Spring TestContext, and Testcontainers, managing fixtures, transactions, and data isolation, and building stable, diagnosable CI suites.

## 1. Three Layers of Responsibility That Must Never Be Conflated

```mermaid
flowchart TB
    A["Build: main + test source sets"] --> B["Classpath: compile / runtime"]
    B --> C["JUnit Platform + test runner"]
    C --> D["Spring TestContext and application"]
    D --> E["JDBC client / Kafka client / HTTP client"]
    E --> F[("PostgreSQL / broker / HTTP stub")]
    G["Container runtime, network, env, credentials"] --> F
    G --> D
    H["CI pipeline"] --> A
    H --> G
```

Having a client library on the classpath **does not mean** the server exists. For example:

- `org.postgresql:postgresql` provides the JDBC driver so the JVM can talk to PostgreSQL, but it does not start PostgreSQL.
- `org.testcontainers:postgresql` provides classes to control a PostgreSQL container, yet still requires a container runtime and compatible image.
- `spring-boot-starter-test` bundles common test utilities, yet the app still needs migrations, a datasource, and required beans.
- `junit-jupiter` lets you write Jupiter tests, yet the test runner must use JUnit Platform to discover and run them.
- Kafka clients send/receive messages without creating a broker unless Testcontainers, Compose, or external infrastructure supplies one.

**First diagnostic rule:** if an error says a class is missing, check dependencies/classpaths. If classes exist yet cannot connect to a server, check infrastructure, host/port, readiness, and config. If tests are not discovered, check JUnit Platform and build tool test selection.

## 2. Understanding Classpaths in Java Projects

A classpath is the set of class directories and JAR libraries searched by the compiler or JVM. A Java project can have several task-specific classpaths:

| Classpath / Scope | Primary Contents | Where Used |
|---|---|---|
| **Main compile classpath** | APIs and libraries needed to compile `src/main/java` | Compiler building application code |
| **Main runtime classpath** | App classes plus libraries needed at runtime | When starting the application |
| **Test compile classpath** | Main classes + libraries permitted when compiling tests | Compiler building `src/test/java` |
| **Test runtime classpath** | Main/test classes + libraries needed to run JUnit | Gradle/Maven JVM test worker |
| **Integration-test compile classpath** | Main classes + APIs/frameworks needed to compile integration tests | Compiler for integration source set/module |
| **Integration-test runtime classpath** | Main/integration classes + drivers, engines, clients, and test runtime libs | JVM running integration tests |

Configuration names and classpath resolution differ between Gradle and Maven. Notably, **do not assume adding a dependency to `testImplementation` automatically makes it visible to a custom integration source set**; a new source set has its own configurations and must be wired explicitly.

### 2.1. Example: Same Class Needed at Different Times

Suppose application code uses `java.sql.DataSource` and Spring Data JPA, while the PostgreSQL driver loads via JDBC Service Provider at runtime:

- During **main compilation**, app code may not directly import `org.postgresql.Driver`, so the driver is not strictly required on the main compile classpath.
- When **running main or tests against PostgreSQL**, the JDBC driver must be on the corresponding runtime classpath.
- During **test compilation**, annotations like `@Test`, `@SpringBootTest`, `@Testcontainers`, and `PostgreSQLContainer` must be present via test compile dependencies.
- During **test execution**, compatible JUnit runtime engines/launchers and real PostgreSQL infrastructure (when connecting for real) are required.

If main code directly imports a driver class, compile classpath needs differ. Declare dependencies according to **how code actually uses each library**.

### 2.2. Gradle `api`, `implementation`, `compileOnly`, and `runtimeOnly`

With Gradle's Java / Java Library plugins:

| Configuration | General Behavior | Example |
|---|---|---|
| `api` | Dependency appears in the Java library's public API and is exposed to consumers under the Java Library plugin | Library types exposed in public signatures |
| `implementation` | Main code needs it to compile and run; not exposed as part of the library's public API | Spring Web, Spring Data |
| `compileOnly` | Needed only at compile time, not placed on runtime classpath | Compile-time-only annotations where appropriate |
| `runtimeOnly` | Not needed to compile main code, required at runtime | PostgreSQL JDBC driver if app code does not import driver classes directly |
| `testImplementation` | Dependencies used to compile and run default tests | Spring Boot Test, AssertJ, Testcontainers test classes |
| `testCompileOnly` | Needed only when compiling tests | APIs supplied separately in specialized test runtimes |
| `testRuntimeOnly` | Needed only when running tests | JUnit Platform launcher or runtime implementation |

Common pitfall: `runtimeOnly` does not mean "production-only." A driver in main `runtimeOnly` normally flows into the **test runtime classpath** through Gradle's default Java source set layout because integration tests execute main code and require that driver.

## 3. Dependency Example for Spring Boot, JUnit, and Testcontainers

Suppose an application uses Spring Boot, Spring Web, Spring Data JPA, PostgreSQL, and Testcontainers Java. In `build.gradle.kts` of a project with the Spring Boot plugin and dependency management configured:

```kotlin
dependencies {
    // Main application dependencies.
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-data-jpa")

    // Driver required when starting the app against PostgreSQL.
    runtimeOnly("org.postgresql:postgresql")

    // Test frameworks, assertions, and JUnit integration.
    testImplementation("org.springframework.boot:spring-boot-starter-test")

    // Example artifact coordinates for Testcontainers Java 1.x.
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")

    // Ensures Gradle has the matching launcher for JUnit Platform.
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
```

This is an illustrative snippet for a project with a **compatible BOM or dependency management**, not a complete standalone build file. Testcontainers changed artifact/package structures across major versions; coordinates here follow the 1.x line. On another major line, match the corresponding modules and coordinates without mixing artifacts from different major versions.

**Why not declare Testcontainers as `implementation`?** Testcontainers is a test-time tool for starting dependencies; most apps do not need it in production runtime. Keeping it in `testImplementation` preserves a clean boundary between test tooling and deployable artifacts.

### 3.1. Dependency Map for a Concrete Integration Test

| Component | Dependency or Precondition | Primary Scope |
|---|---|---|
| `@Test`, JUnit/AssertJ assertions | Spring Boot Test starter or equivalent JUnit/AssertJ bundle | Test compile/runtime |
| `@SpringBootTest`, Spring TestContext | Spring Boot Test starter | Test compile/runtime |
| `@Testcontainers` / `@Container` | Testcontainers JUnit Jupiter integration | Test compile/runtime |
| `PostgreSQLContainer` | Testcontainers PostgreSQL module | Test compile/runtime |
| JDBC driver | PostgreSQL JDBC | Application/test runtime |
| Entities, repositories, controllers | Classes in `src/main/java` | Main output, also on test classpath |
| Migrations | Flyway/Liquibase and migration files if used | Appropriate runtime/classpath resources |
| PostgreSQL server | Image and container runtime | Infrastructure outside JVM |
| JUnit runner | Gradle `Test` task or Maven Surefire/Failsafe | Build/test execution |

You cannot fix a stopped Docker daemon by adding a JAR. Likewise, starting a PostgreSQL container does not fix a missing JUnit test engine.

### 3.2. Spotting Mis-Scoped Dependencies

Examples:

```text
Compile error:
  package org.testcontainers.containers does not exist
→ Testcontainers module is missing from the compile classpath
  of the source set containing the test.

Runtime error:
  No suitable driver found for jdbc:postgresql:...
→ Driver may be missing from the runtime classpath
  or JDBC URL/driver config is misconfigured.

JUnit output:
  No tests found / 0 tests executed
→ Check JUnit Platform config, engine, filters, class names,
  packages, source set, and testClassesDirs.

Testcontainers output:
  Could not find a valid Docker environment
→ Check container runtime and Docker access permissions;
  this is an infrastructure precondition, not a Java compile classpath bug.
```

Actual messages depend on framework versions and deeper root causes. Always read the full stack trace before swapping dependencies, as unrelated faults can produce similar symptoms.

## 4. JUnit Jupiter: Writing, Discovering, and Executing Tests

JUnit 5 components are frequently confused:

- **JUnit Jupiter API:** annotations and assertions for writing Jupiter tests.
- **Jupiter TestEngine:** engine executing Jupiter tests through JUnit Platform.
- **JUnit Platform:** discovery/execution foundation used by compatible Gradle or Maven plugins.
- **JUnit Platform Launcher:** API allowing callers to launch discovery/execution; some build tools/runtimes need the launcher dependency explicitly.

```mermaid
flowchart LR
    SRC["Class with @Test"] --> COMP["Test compilation"]
    COMP --> RUN["Gradle Test / Maven test plugin"]
    RUN --> PLAT["JUnit Platform"]
    PLAT --> ENG["Jupiter TestEngine"]
    ENG --> EXEC["Execute tests / extensions"]
    EXEC --> SPRING["SpringExtension / Testcontainers"]
```

Adding only the JUnit API without the right engine/runner lets code compile while running zero tests. Spring Boot Starter Test manages many dependencies for you, yet you must still verify build tool configuration such as `useJUnitPlatform()` in Gradle.

### 4.1. A Minimal Test to Verify the Runner

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class MathSmokeTest {

    @Test
    void computesSum() {
        assertEquals(4, 2 + 2);
    }
}
```

If `MathSmokeTest` is not discovered, do not investigate Docker or PostgreSQL yet. First confirm the test task includes the right source set, compiled classes exist, the engine is present, tag/package filters do not exclude it, and Gradle/Maven uses JUnit Platform.

### 4.2. Different Classpaths Do Not Guarantee Different Java Processes Everywhere

Gradle typically runs tests in worker JVMs managed by `Test` tasks; Maven Surefire/Failsafe also have fork settings. Process count and forking depend on build configuration. Two tasks may run in separate JVMs, or certain configurations reuse processes according to build policy.

Therefore never rely on `static` variables or in-memory JVM counters for unique IDs across workers. Isolate test data inside **truly shared resources** such as databases, caches, or brokers.

## 5. Separating Unit Tests and Integration Tests in Gradle

Two common strategies:

1. Keep everything in `src/test/java` while classifying via JUnit `@Tag` and filtering in `Test` tasks.
2. Create a dedicated source set such as `src/integrationTest/java` with its own compile/runtime classpaths and `Test` task.

A **separate source set** fits when integration tests have substantially different dependencies, runtimes, resources, or lifecycles from unit tests. Either way, an `*IT` name alone never guarantees a Gradle task runs or skips a class; configure discovery/filters explicitly.

### 5.1. Example Source Set and `integrationTest` Task

The snippet below targets `build.gradle.kts` of a project with the Java plugin and main/test dependencies from Section 3:

```kotlin
// Gradle Kotlin DSL; add to a build.gradle.kts with the Java plugin applied.
val integrationTestSourceSet = sourceSets.create("integrationTest") {
    java.srcDir("src/integrationTest/java")
    resources.srcDir("src/integrationTest/resources")

    // Integration tests need compiled application classes.
    compileClasspath += sourceSets["main"].output
    runtimeClasspath += output + compileClasspath
}

// Allow integration tests to use test frameworks declared for unit tests.
configurations[integrationTestSourceSet.implementationConfigurationName]
    .extendsFrom(configurations["testImplementation"])

configurations[integrationTestSourceSet.runtimeOnlyConfigurationName]
    .extendsFrom(configurations["testRuntimeOnly"])

val integrationTestTask = tasks.register<Test>("integrationTest") {
    description = "Runs integration tests requiring real dependencies."
    group = "verification"

    testClassesDirs = integrationTestSourceSet.output.classesDirs
    classpath = integrationTestSourceSet.runtimeClasspath

    useJUnitPlatform()
    shouldRunAfter(tasks.test)
}

// Per team policy: if check should always run integrationTest,
// add this dependency once CI runners have matching infrastructure.
// tasks.named("check") { dependsOn(integrationTestTask) }
```

With this configuration, the source layout can look like:

```text
src/
  main/
    java/...                  # application code
    resources/...             # application configuration, migrations
  test/
    java/...                  # unit + slice tests
    resources/...
  integrationTest/
    java/...                  # Spring + PostgreSQL/broker integration
    resources/application-it.yml
```

**Explanation of key lines:**

- `sourceSets.create("integrationTest")` creates a source group with associated classpaths.
- `compileClasspath += sourceSets["main"].output` lets the new tests see compiled application classes.
- `extendsFrom(testImplementation)` reuses declared test dependencies; without wiring it, JUnit/Testcontainers modules may be missing in the new source set.
- `extendsFrom(testRuntimeOnly)` ensures test runtime-only dependencies such as the launcher appear on the integration runtime classpath.
- `testClassesDirs` and `classpath` tell Gradle which classes to run and with which libraries.
- `shouldRunAfter(tasks.test)` **only requests ordering when both tasks run together**; it does not make `integrationTest` run automatically when invoking `test`.
- `useJUnitPlatform()` forces the task to use JUnit Platform instead of assuming a legacy default.

Some projects share test helpers in `src/test/java`. A new source set **does not automatically** see compiled output from `test`; to share fixtures cleanly, consider the Java Test Fixtures plugin or a shared test-library module rather than unclear lifecycle/classpath coupling.

### 5.2. Running Tasks in CI

```bash
# Fast feedback loop, no database/broker required:
./gradlew test

# When the runner has a container runtime or proper test infrastructure:
./gradlew integrationTest

# Both tasks, if needed by the pipeline:
./gradlew test integrationTest
```

These commands assume the project's Gradle wrapper and a shell supporting `./gradlew`; on Windows you can use `gradlew.bat`. If integration tests require Docker and a runner lacks Docker, `integrationTest` fails even while `test` passes. That is a required pipeline precondition, not a reason to silently drop tests.

### 5.3. Alternative: Using JUnit Tags in the Default Source Set

If the project does not yet need separate directories, annotate:

```java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag("integration")
class OrderRepositoryIT {

    @Test
    void writesToDatabase() {
        // Runs against real PostgreSQL.
    }
}
```

With Gradle `Test` tasks, configure filters so fast tests exclude `integration` while another task includes it. **Both tasks must be configured explicitly** for test classpaths, includes/excludes, and runners; annotations alone do not split pipelines. Avoid creating both a separate integration source set and overlapping tag filters haphazardly, which can run tests twice or not at all.

## 6. Separating Test Runtime in Maven

Maven expresses scopes differently from Gradle:

| Maven Dependency Scope | Basic Meaning | Situation |
|---|---|---|
| `compile` | Present in normal compile and runtime | Libraries needed by application code |
| `runtime` | Present at runtime and test, typically not main compile | JDBC driver unused directly at compile time |
| `test` | For compiling and running tests; excluded from packaged app runtime | JUnit, AssertJ, Testcontainers |
| `provided` | Needed at compile/test, expected from runtime container | Certain app-server APIs or specialized builds |

Maven typically uses `maven-surefire-plugin` for the `test` phase and `maven-failsafe-plugin` for integration tests in `integration-test` and `verify`.

Example Failsafe snippet in `pom.xml` where plugin versions are already managed:

```xml
<build>
  <plugins>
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
    </plugin>
  </plugins>
</build>
```

By common default conventions, Surefire discovers `*Test` while Failsafe discovers `*IT` or `*ITCase`. Check your project's actual naming patterns and includes/excludes, as plugins/configs may be customized.

```bash
# Run unit tests via Surefire:
mvn test

# Run full lifecycle through verify, including Failsafe if configured:
mvn verify
```

**Note:** running `mvn integration-test` alone may miss verification/cleanup steps bound to `verify`. In pipelines, use `mvn verify` or an explicitly designed lifecycle. Maven lacks a built-in equivalent to Gradle source sets; supporting `src/integrationTest/java` requires extra plugins/build configuration or a separate test module.

## 7. Three Dependency Categories to Distinguish in Integration Tests

### 7.1. JVM Libraries on the Classpath

These are JARs and classes:

- JUnit Jupiter/TestEngine, assertion libraries.
- Spring TestContext, Spring JDBC/JPA, HTTP/Kafka clients.
- JDBC drivers.
- Testcontainers core and service-specific modules.
- Serialization libraries, migration libraries.

These are managed through Gradle/Maven dependency resolution and classpaths.

### 7.2. Services Running Outside the JVM

These are processes or endpoints contacted over JDBC, HTTP, AMQP, Kafka, or Redis:

- PostgreSQL, MySQL, MongoDB.
- Kafka, RabbitMQ, Redis.
- HTTP stubs or sandboxes.
- Object storage/search engines.
- Integrated internal services.

They can be launched via Testcontainers, Compose, CI services, Kubernetes, or a shared environment. Declaring `testImplementation` does not create these services.

### 7.3. Infrastructure Configuration and Access Permissions

Even when a service exists, the app can still fail to connect due to:

- Host/port hardcoded for a developer laptop.
- Invalid credentials or missing permissions.
- Incompatible TLS/SASL and truststores.
- Broker advertising listeners unreachable by clients.
- Network policies, proxies, or DNS blocking connections.
- Unready services or unmigrated schemas.
- Wrong Spring profile causing tests to hit staging/production.

These belong to the **runtime environment** and cannot be solved purely through classpaths.

```mermaid
flowchart TD
    A["Integration test fails"] --> B{"Compiles?"}
    B -- "No" --> C["Check compile classpath, imports, versions"]
    B -- "Yes" --> D{"JUnit discovers test?"}
    D -- "No" --> E["Check engine/launcher, source set, filters"]
    D -- "Yes" --> F{"Application context starts?"}
    F -- "No" --> G["Check runtime JARs, profiles, properties, beans"]
    F -- "Yes" --> H{"Connects to dependency?"}
    H -- "No" --> I["Check container runtime, host/port, readiness, TLS"]
    H -- "Yes" --> J["Check contract, transactions, fixtures, and assertions"]
```

## 8. Integrating Testcontainers into Spring TestContext

An integration test can boot the Spring Boot application context inside the JVM, start PostgreSQL with Testcontainers, send requests through `MockMvc`, and verify stored records.

Assume the app has `POST /api/orders` returning `201 Created`, an `OrderRepository`, and schemas migrated before tests. Code below is an **illustrative skeleton** requiring real domain code, security, and project dependencies to execute.

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import java.util.UUID;

import com.jayway.jsonpath.JsonPath;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest
@AutoConfigureMockMvc
class OrderApiPostgresIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine")
                    .withDatabaseName("orders_it");

    @DynamicPropertySource
    static void datasource(DynamicPropertyRegistry properties) {
        properties.add("spring.datasource.url", postgres::getJdbcUrl);
        properties.add("spring.datasource.username", postgres::getUsername);
        properties.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired
    MockMvc mvc;

    @Autowired
    OrderRepository orders;

    @Test
    void createOrder_persistsInRealPostgresql() throws Exception {
        String customerId = "it-" + UUID.randomUUID();
        String request = """
            {
              "customerId": "%s",
              "items": [{"sku": "book-01", "quantity": 2}]
            }
            """.formatted(customerId);

        var response = mvc.perform(post("/api/orders")
                    .contentType(MediaType.APPLICATION_JSON)
                    .content(request))
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.id").isNotEmpty())
                .andReturn();

        String id = JsonPath.read(
                response.getResponse().getContentAsString(), "$.id");

        var saved = orders.findById(UUID.fromString(id));
        assertThat(saved).isPresent();
        assertThat(saved.orElseThrow().getCustomerId())
                .isEqualTo(customerId);
    }
}
```

### 8.1. Which Classpath Elements Are Exercised Here?

| Code / Behavior | Requirement |
|---|---|
| `@Test`, JUnit extensions | JUnit Jupiter API/engine/launcher on compatible test runtime |
| `@SpringBootTest`, `@AutoConfigureMockMvc` | Spring Boot Test and Spring MVC stack |
| `@Container`, `PostgreSQLContainer` | Testcontainers JUnit + PostgreSQL modules |
| `getJdbcUrl()` and datasource | PostgreSQL JDBC driver at runtime |
| `OrderRepository`, `OrderEntity` | Main source set compiled output |
| Migrations before queries | Flyway/Liquibase/schema configured in test runtime |
| PostgreSQL server | Docker/container runtime and PostgreSQL image |
| `POST /api/orders` | App controller, service, security, and JSON contract |

This example does not prove Kafka consumers or payment providers work. When focusing on persistence, configure brokers/payments appropriately for the scope (faked/stubbed outside the boundary or covered in separate suites) rather than forcing every repository test to boot the entire system.

### 8.2. Dynamic Properties Matter More Than Static Config Files

With Testcontainers, host ports can change on every run. Feed connection details dynamically to the application context:

```java
@DynamicPropertySource
static void database(DynamicPropertyRegistry registry) {
    registry.add("spring.datasource.url", postgres::getJdbcUrl);
    registry.add("spring.datasource.username", postgres::getUsername);
    registry.add("spring.datasource.password", postgres::getPassword);
}
```

Do not hardcode `spring.datasource.url=jdbc:postgresql://localhost:5432/...` in test profiles unless pipelines intentionally provision a protected static database. Hardcoded ports can silently connect tests to a developer's local PostgreSQL, producing false greens or polluting local data.

In Spring Boot versions supporting `@ServiceConnection` with `spring-boot-testcontainers`, projects can leverage automatic connection details for supported containers. Pick one consistent mechanism per version without layering overlapping properties without knowing precedence.

## 9. Organizing Infrastructure-Dependent Configuration

### 9.1. Separate Test Profiles with Explicit Purpose

You can use an `it` profile with a dedicated file such as `src/integrationTest/resources/application-it.yml`:

```yaml
spring:
  jpa:
    hibernate:
      ddl-auto: validate
  flyway:
    enabled: true

logging:
  level:
    org.springframework.test.context: INFO
```

This is illustrative config; `ddl-auto: validate` makes sense when migrations manage schemas, though verify against your project. **Never hardcode a datasource URL** here when `@DynamicPropertySource` or `@ServiceConnection` supplies it dynamically. Never copy production secrets into test resources where they can get packaged or stored in build artifacts.

Activate the profile on test classes:

```java
import org.springframework.test.context.ActiveProfiles;

@ActiveProfiles("it")
@SpringBootTest
class OrderServiceIT {
    // ...
}
```

Profiles select configuration; naming a profile `it` does not itself guarantee the app uses the test database. Verify which properties are actually bound into datasources/Kafka clients, especially if CI environment variables override them.

### 9.2. Categorizing Configuration by Source

| Configuration | Appropriate Source | Why? |
|---|---|---|
| Test environment feature flags | Profile file / test resources | Easy to inspect and version-control |
| Testcontainers port/JDBC URL | `@DynamicPropertySource` or service connection | Depends on container runtime and dynamic ports |
| Containerized Kafka bootstrap servers | Dynamic property from Kafka module | Avoids hardcoded listeners/hosts |
| HTTP stub base URL | Dynamic property from stub | Stub binds random port to avoid collisions |
| Secrets for external sandboxes | Secret store / CI env for authorized jobs | Kept out of source code |
| Test tenant / correlation ID | Per-invocation fixture scope | Avoids collisions across tests and workers |
| Multi-service deployment infra | Pipeline/IaC/versioned deployment configs | Reflects real topology and networking |

Do not confuse **the application starts** with **the configuration targets the right dependency**. A test may silently boot with H2 or an unintended datasource via auto-configuration fallback; when testing PostgreSQL, verify the real engine/schema when that compatibility is a key risk.

### 9.3. External HTTP and Messaging

A payment provider can be replaced with an HTTP stub to test retries, timeouts, and schemas while keeping the real HTTP client at the test boundary. Similarly, messaging tests need real producers, serializers, brokers, and consumers when verifying publish/consume.

- The HTTP stub gets a dynamic base URL; tests send requests there and verify bodies/headers and retry counts.
- Kafka containers supply bootstrap servers via the appropriate module API; avoid hardcoding `localhost:9092`.
- Consumer tests await final results via bounded polling rather than fixed `Thread.sleep`.
- When not testing the broker, narrow tests may swap publishers with controlled adapters; document clearly what the test **does not** prove.
- External sandboxes should have dedicated compatibility tests with isolated test data, quotas, and secrets.

## 10. What Infrastructure Does Testcontainers Need to Run in CI?

Adding `org.testcontainers:postgresql` only puts Testcontainers **into the JVM**. To launch real PostgreSQL containers, CI needs:

| External Requirement | Consequence if Missing |
|---|---|
| Accessible container runtime with proper permissions | Testcontainers cannot create containers |
| Reachable registry/images or preloaded cache | Image pulls fail or setup stalls |
| Sufficient CPU, RAM, disk for DB/broker | Startup timeouts, OOMs, corrupted state |
| Working network/port mapping | Connection refused or unreachable broker metadata |
| Accurate health/readiness checks | Tests start before services are ready |
| Ability to run migrations and fixtures | App boots yet schema/data are invalid |
| Access to required test secrets | Auth failures or hitting wrong endpoints |
| Cleanup of containers, volumes, and networks | Resource leaks across CI runs |

Depending on the runner, the Docker daemon may use a local socket or remote endpoint; access must obey CI infrastructure policies. Do not casually add privileged flags or disable security controls without technical justification and approval.

### 10.1. Typical Order of an Integration Test Job

```mermaid
flowchart LR
    A["Checkout exact commit"] --> B["Restore dependency cache"]
    B --> C["Prepare runtime + images"]
    C --> D["Compile main + integration tests"]
    D --> E["Start containers / readiness"]
    E --> F["Migrations + fixtures"]
    F --> G["JUnit assertions"]
    G --> H["Test reports + logs/diagnostics"]
    H --> I["Cleanup"]
```

Regardless of which step fails, the pipeline should collect available diagnostics and tear down test resources per policy. With concurrent CI workers, cap parallelism and allocate appropriate quotas. Cached images speed up runs without changing version/configuration accuracy requirements.

### 10.2. Tiering Pipelines by Feedback Loop

| Tier | Required Pieces | When It Runs |
|---|---|---|
| Fast unit/slice | JVM, JUnit Platform, mocks/appropriate collaborators | Every commit or PR |
| Database integration | Spring context + PostgreSQL driver + Testcontainers + container runtime | PRs touching persistence paths |
| Messaging integration | Kafka/RabbitMQ client, broker module, container runtime | PRs or messaging verification pipelines |
| External contract | HTTP client, matching stub/sandbox | PRs with stubs; sandboxes on schedule or contract changes |
| Deployed multi-service | Services, networks/secrets, controlled ephemeral/staging stack | Pre- or post-deployment per risk |

Measure execution duration, p95, non-reproducible failure rates, and rerun counts. Optimize context startup, container count, and fixtures before stripping away real boundaries the tests exist to verify.

## 11. Test Runtime Also Involves Data and Transaction Lifecycles

Correct classpaths and ready containers alone do not produce stable integration tests. In stateful systems, **fixtures and transactions** decide whether outcomes are reproducible.

Example order creation check:

```text
Given:
  customerId = unique(UUID)
  idempotencyKey = unique(UUID)
  migrated PostgreSQL container
When:
  POST /api/orders with valid payload
Then:
  HTTP 201
  order is committed and readable in PostgreSQL
  only one order exists for idempotencyKey
Cleanup:
  delete only test-owned data if the database is shared
```

### 11.1. Isolating by Real Resource Type

| Resource | How to Reduce Cross-Test / Worker Interference |
|---|---|
| Database | Unique IDs/tenants, ownership-based cleanup, dedicated schemas/databases when needed |
| Redis/cache | Prefix by test run + invocation; never `FLUSHDB` on shared instances |
| Kafka/RabbitMQ | Unique event/correlation IDs, topics/queues/groups per isolation policy |
| HTTP stub | Per-test stub scope, reset mappings/logs after each case |
| Files/object storage | Per-invocation keys/prefixes, scoped cleanup |
| External sandbox | Dedicated test accounts/quotas; never delete other teams' data |

When multiple `Test` tasks or CI workers run concurrently, a `static AtomicLong` only guarantees uniqueness within one JVM, not across processes. Use UUIDs or run-namespaced tokens per invocation, keeping the same ID only when intentionally testing retries/duplicates.

### 11.2. Do Not Confuse Test Rollback with Real Transactions

`@Transactional` on a test can auto-roll back at completion, yet:

- A real HTTP server on `RANDOM_PORT` normally handles requests in another thread/transaction.
- Kafka consumers or `@Async` methods typically run separate transactions.
- `REQUIRES_NEW` can commit independently of the test transaction.
- Published events or outbound HTTP requests are never rolled back by the database.

When testing **commits**, let application transactions finish, read committed data, and clean up explicitly. When testing unit/repository logic inside one transaction, test rollback fits better.

### 11.3. Container Lifecycles and Spring Context Caching

Spring TestContext caches application contexts across classes with compatible configurations. A `static @Container` managed by JUnit typically lives for one test class. If a cached context keeps a datasource pointing to a stopped container, subsequent classes pass standalone yet fail in the full suite.

Solution: align container lifecycles with context lifecycles, or refresh contexts only when genuinely needed; when using suite-level containers, implement deterministic data reset and cleanup strategies. Do not treat enabling container reuse as a default CI fix.

## 12. Layered Failure Diagnostics

| Symptom | First Layer to Inspect | Action |
|---|---|---|
| `package org.junit.jupiter.api does not exist` | Test compile classpath | Check Jupiter API/test starter on the right source set |
| `package org.testcontainers.containers does not exist` | Integration compile classpath | Check dependency/module and `extendsFrom` wiring |
| `NoClassDefFoundError` at test runtime | Runtime classpath or version mismatch | Inspect missing class and dependency tree |
| `No tests found` | Test discovery / build task | Check Jupiter engine/launcher, `useJUnitPlatform`, filters, and class dirs |
| `No suitable driver` | JDBC runtime/config | Check driver, URL, datasource properties |
| `Could not find a valid Docker environment` | CI container runtime | Check Docker/endpoint/permissions, not just JARs |
| Container starts yet connection refused | Mapped port, host, readiness | Use dynamic connection details; check logs/health |
| Spring context fails on datasource | Properties/profiles/migrations/beans | Read deepest root cause, schema, and config order |
| Kafka metadata fetch times out | Advertised listeners / bootstrap servers | Use right Kafka module and supplied endpoint |
| Passes standalone, fails in suite | Caching/lifecycle/isolation | Inspect Spring context, stopped containers, colliding fixtures |
| Fails only in CI parallel runs | Resource contention | Isolate schemas/topics/keys or cap parallelism |
| Green tests yet production SQL fails | Insufficiently faithful environment | Run compatible engine/version and real migrations |
| `integrationTest` does not run with `test` | Task relationships | Invoke task explicitly or wire into `check` per policy |

**Disciplined investigation steps:**

1. Confirm which task actually ran and how many tests were discovered.
2. Separate compile errors, test runtime errors, and infrastructure connection failures.
3. Inspect classpath/dependency graphs for class errors; inspect logs/containers/ports for network errors.
4. Verify the application context uses the right profiles, datasource/broker, and image versions.
5. Inspect fixtures, transactions, and post-test state, especially under parallel execution.
6. Record the root cause and reproduction steps; never just bump timeouts or re-run until green.

## 13. Practice Exercise: Splitting Runtimes to Preserve Fast Feedback

**Context:** an ordering service has an HTTP controller, Spring Data repository, PostgreSQL, and an `OrderCreated` publisher. Currently all tests reside in `src/test/java`. `./gradlew test` takes a long time because each class boots PostgreSQL and a broker; CI occasionally fails when Docker is unavailable.

Achieve three goals:

- **Fast tests:** check business rules and HTTP validation at appropriate unit/slice levels.
- **Database integration:** run Spring TestContext and PostgreSQL Testcontainers to verify migrations, transactions, and persistence.
- **Messaging integration:** boot a real broker only for tests checking publish/consume.

Reference layout:

```text
src/test/java/
    OrderPricingTest.java
    OrderControllerValidationTest.java

src/integrationTest/java/
    OrderRepositoryIT.java
    OrderApiPostgresIT.java
    OrderMessagingIT.java
```

| Test | Required JVM Dependencies | Required Infrastructure | Assertions |
|---|---|---|---|
| `OrderPricingTest` | JUnit/AssertJ | None | Totals, business rules |
| `OrderControllerValidationTest` | Spring MVC Test | No PostgreSQL needed if controller has suitable collaborators | JSON binding, HTTP 400/validation |
| `OrderRepositoryIT` | Spring Test, JPA/JDBC, PostgreSQL driver, Testcontainers | PostgreSQL container | Real constraints/queries/transactions |
| `OrderApiPostgresIT` | Spring Boot Test, MockMvc, driver, Testcontainers | PostgreSQL container | HTTP → service → persisted data |
| `OrderMessagingIT` | Spring Kafka or Rabbit client, broker module, JUnit | Broker and DB if checking side effects | Consumer handles events properly, duplicates/retries |

### 13.1. Self-Verification Steps

1. Run `./gradlew test` and confirm no containers start if fast tests do not need them.
2. Run `./gradlew integrationTest` on a runner with a container runtime. Confirm a real PostgreSQL container is used.
3. Temporarily remove `runtimeOnly("org.postgresql:postgresql")` in an environment without another driver source. Observe the runtime failure and restore the dependency.
4. Temporarily remove the JUnit Platform runner/engine. Observe tests failing to run and restore configuration.
5. Simulate a CI runner lacking container runtime permissions. Distinguish this infrastructure failure from compilation errors.
6. Re-run database integration tests across two invocations with distinct data, confirming cleanup and order independence.
7. For messaging tests, use unique event IDs and await final processing results instead of fixed sleeps.

The "temporarily remove" steps are **practice exercises on a controlled branch/test environment**, never run on release pipelines or environments holding critical data.

### 13.2. Self-Assessment Questions

- Why can `runtimeOnly("org.postgresql:postgresql")` be sufficient when main code does not import `org.postgresql.Driver`?
- Why is having `testImplementation("org.testcontainers:postgresql")` still insufficient to run tests in CI?
- How does `shouldRunAfter(tasks.test)` differ from `dependsOn(tasks.test)`?
- Why can the `integrationTest` source set fail compilation even when `test` compiles cleanly?
- How do Maven `test` and `verify` differ when Surefire/Failsafe are configured?
- Why does a green `@Transactional` rollback test not prove Kafka side effects were rolled back?
- How can you detect a test accidentally hitting a locally installed PostgreSQL instead of PostgreSQL Testcontainers?

## 14. Checklist Before Finalizing JUnit and Build Configuration

- [ ] Clearly separated compile classpath, runtime classpath, test compile, and test runtime.
- [ ] Test dependencies are kept out of production runtime unless needed by the app.
- [ ] JUnit Platform, Jupiter engine/launcher, and test tasks have compatible versions/configs.
- [ ] Gradle source sets or Maven test lifecycles run the right tests without gaps or duplicates.
- [ ] Integration source set accesses main output and required test dependencies.
- [ ] JDBC driver, migration engine, and serializers/clients exist on the real runtime classpath.
- [ ] Testcontainers modules and Docker/container runtime are treated as two distinct preconditions, both satisfied.
- [ ] Database/broker image versions and configs match test goals.
- [ ] Container addresses/ports/credentials are supplied dynamically, never hardcoded from local laptops.
- [ ] Test profiles and property override precedence are explicit; no production secrets are used.
- [ ] Fixtures/transactions/cleanup allow tests to run independently and reproducibly on re-runs.
- [ ] Spring context cache and container lifecycles are designed to stay compatible.
- [ ] Messaging/outbound HTTP tests use real/stub infrastructure matching the boundary under test.
- [ ] CI runs infra-dependent test groups only on capable runners without silently skipping tests.
- [ ] Logs, test reports, and timing metrics exist to separate code bugs from environment errors.

## Conclusion

**Classpath** determines which classes the JVM sees at compile and runtime; **test runtime** governs how JUnit, Spring TestContext, and clients execute; and **infrastructure configuration** determines whether real servers and resources exist, are ready, and are addressed properly. A trustworthy integration suite handles all three layers: declaring dependencies in the right scopes, configuring Gradle/Maven tasks and JUnit Platform accurately, and provisioning PostgreSQL, brokers, or HTTP stubs reproducibly via Testcontainers. Paired with isolated fixtures, proper transaction boundaries, and CI checks, teams gain fast feedback from narrow tests while still catching real integration defects.
