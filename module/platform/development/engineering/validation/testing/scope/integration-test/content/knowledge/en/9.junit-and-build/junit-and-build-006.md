# Gradle Test Tasks or JVM Test Suites for Integration Tests

> **Chapter:** JUnit and Build  
> **Module:** VALIDATION_TESTING_SCOPE_INTEGRATION_TEST  
> **Context:** Learn to design integration tests that verify real interactions across APIs, services, databases, messaging, and external dependencies. Practice JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build a stable CI suite.

## Learning Objectives

After this lesson, you can:

1. Explain the roles of **JUnit**, **Gradle Test tasks**, **source sets**, and **JVM Test Suites** when running integration tests.
2. Configure an independent **integrationTest** task using Gradle Kotlin DSL, JUnit Platform, and appropriate classpaths.
3. Configure **JVM Test Suite** so Gradle manages source sets, dependencies, and test tasks declaratively.
4. Choose an organizational approach suited to Spring Boot projects using PostgreSQL, Kafka, or real dependencies via Testcontainers.
5. Design run commands and CI pipelines distinguishing unit tests from integration tests; read reports and troubleshoot common configuration errors.

## 1. Why Organize Integration Tests into a Separate Group?

A unit test checking an inventory calculation function can run in milliseconds with in-memory objects. By contrast, an integration test for the **HTTP API → application service → repository → PostgreSQL** flow must boot a Spring context, run migrations, have a real database, seed fixtures, and re-read data after the request. If Kafka is involved, the test also needs a broker, producer/consumer, and bounded waits for asynchronous processing.

Lumping everything into one test group without distinguishing scope creates problems:

- Small edits to pure business logic may have to wait for containers to start.
- CI struggles to distinguish which tests need Docker/a container runtime and which can run on minimal runners.
- Test reports fail to separate logic bugs from migration, broker, environment, or fixture failures.
- It becomes difficult to run critical integration tests on pull requests and deeper suites on deployment/scheduled pipelines.
- Tests sharing a Spring context, database, or Kafka easily suffer order dependencies and collisions under parallel runs.

**Gradle** organizes compilation and execution of test groups. **JUnit** defines test cases and assertions. **Spring TestContext** initializes the application context, dependency injection, and test transaction support. **Testcontainers** runs real dependencies like PostgreSQL/Kafka in containers. These tools complement rather than replace each other.

~~~mermaid
flowchart TD
    G[Gradle build] --> U[test task]
    G --> I[integrationTest task]
    U --> J[JUnit Platform]
    I --> J
    J --> UT[Unit test: logic + mocks]
    J --> IT[Integration test: Spring context]
    IT --> S[API + service + repository]
    S --> P[(PostgreSQL Testcontainers)]
    IT --> K[(Kafka Testcontainers if needed)]
    G --> C[check verification lifecycle]
    C -. Build-configured relationship .-> U
    C -. Optional dependency .-> I
~~~

**check** is a Gradle lifecycle task. Creating an extra Test task or custom JVM Test Suite **does not automatically** make it run during **check**. The build author must make that decision intentionally and reflect it in CI.

## 2. Distinguishing Key Concepts

| Concept | Role | Key Thing to Remember |
|---|---|---|
| **JUnit Jupiter** | Annotations such as `@Test`, `@BeforeEach`, `@Tag`, and execution via JUnit Platform | Does not automatically pick databases or Gradle tasks |
| **Gradle Test task** | Runs JVM tests with test classes, runtime classpath, filters, and reports | Multiple tasks may exist: `test`, `integrationTest`, `contractTest` |
| **Source set** | Group of source code, resources, compile/runtime classpaths | Directory `src/integrationTest/java` requires a source set or suite |
| **Dependency configuration** | Declares libraries for compile/runtime | `testImplementation` is not automatically visible to custom source sets |
| **JVM Test Suite** | Declares suite, framework, dependencies, and targets so Gradle wires related components | Custom suites must declare their own dependencies |
| **Spring TestContext** | Builds/optionally caches `ApplicationContext`, configures environments and test transactions | Test rollback cannot clean up side effects in another process |
| **Testcontainers** | Starts PostgreSQL, Kafka, or real services inside containers | Requires an accessible container runtime locally and in CI |
| **check** | Aggregates build verification tasks | Must explicitly configure whether `integrationTest` belongs to `check` |

**Manual Test tasks** and **JVM Test Suites** are both ways of configuring **an integration test group for Gradle**. In this lesson both use **JUnit Platform** to execute JUnit 5. The primary difference lies in build declaration and management, not in how business assertions are written.

## 3. Directory Structure and Separation of Responsibilities

~~~text
inventory-service/
├─ build.gradle.kts
└─ src/
   ├─ main/
   │  ├─ java/                  # Production application
   │  └─ resources/             # Configuration, migrations
   ├─ test/
   │  ├─ java/                  # Unit tests
   │  └─ resources/
   └─ integrationTest/
      ├─ java/                  # Integration tests
      └─ resources/
         └─ application-integration-test.yml
~~~

Examples:

- **StockCalculatorTest** in **src/test/java** verifies pure functions and mocked logic branches.
- **ReservationPersistenceIT** in **src/integrationTest/java** calls the controller, service, repository, and real PostgreSQL.
- **ReservationEventConsumerIT** tests a Kafka consumer writing to the DB, and can live in the same suite if it shares similar environments and run schedules.
- **OrderInventorySystemIT** runs two real applications; it can live in another suite if it needs separate deployment environments and execution preconditions.

The **IT** suffix helps human readers identify the test, yet **does not automatically** cause Gradle to put it in `integrationTest`. Tasks rely on configured source sets/suites or filters. Likewise, **src/integrationTest/resources** holds integration-specific resources rather than automatically appearing in unit tests.

Integration tests need classes from **main**, yet **do not implicitly** see helpers in **src/test/java**. To share test data builders across test groups, consider the **java-test-fixtures** plugin or a dedicated fixture module with explicit dependencies; avoid implicit reliance on the `test` source set's compiled output.

## 4. Option A: Creating a Source Set and Gradle Test Task Manually

This approach gives direct control over source sets, classpaths, and tasks. It suits projects that already have custom test configurations or need fine-grained tweaks on Gradle `Test` tasks.

### 4.1. Example `build.gradle.kts`

Example using the Java plugin and JUnit Jupiter. Versions are **illustrative values** and should be managed uniformly via your project's version catalog/BOM rather than treated as the latest versions.

~~~kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    testImplementation(platform("org.junit:junit-bom:5.11.4"))
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
    // If using Spring/Testcontainers, declare the corresponding test
    // dependencies here or in integration-specific configurations.
}

val integrationTestSourceSet = sourceSets.create("integrationTest") {
    java.srcDir("src/integrationTest/java")
    resources.srcDir("src/integrationTest/resources")

    // Integration tests compile against production classes.
    compileClasspath += sourceSets.main.get().output
    runtimeClasspath += output + compileClasspath
}

// Share dependencies declared for unit tests.
// This does NOT share compiled classes from src/test/java.
configurations.named(
    integrationTestSourceSet.implementationConfigurationName
) {
    extendsFrom(configurations.testImplementation.get())
}
configurations.named(
    integrationTestSourceSet.runtimeOnlyConfigurationName
) {
    extendsFrom(configurations.testRuntimeOnly.get())
}

tasks.named<Test>("test") {
    useJUnitPlatform()
}

val integrationTestTask by tasks.registering(Test::class) {
    description = "Runs integration tests with real dependencies."
    group = "verification"

    testClassesDirs = integrationTestSourceSet.output.classesDirs
    classpath = integrationTestSourceSet.runtimeClasspath
    useJUnitPlatform()

    // Enforces order only when both tasks are scheduled.
    shouldRunAfter(tasks.named("test"))
}

tasks.named("check") {
    dependsOn(integrationTestTask)
}
~~~

### 4.2. Analyzing the Configuration

1. **`sourceSets.create("integrationTest")`** defines where test code is compiled and resources are read from.
2. **`compileClasspath += main.output`** grants tests access to production classes in the same project.
3. **`runtimeClasspath += output + compileClasspath`** includes compiled output and runtime dependencies.
4. **`extendsFrom(testImplementation/testRuntimeOnly)`** lets integration tests reuse declared test libraries. It does not place classes from **`src/test/java`** on the classpath.
5. **`testClassesDirs`** and **`classpath`** wire the right compiled classes/runtime classpath into the task; omitting them can prevent test discovery or cause missing-class errors.
6. **`useJUnitPlatform()`** tells Gradle to run JUnit Jupiter.
7. **`shouldRunAfter(test)`** is an ordering rule when both tasks are selected; it does not force `integrationTest` to run `test`.
8. **`check.dependsOn(integrationTestTask)`** adds integration tests to the build's verification lifecycle.

If the project puts **`spring-boot-starter-test`**, **Testcontainers JUnit Jupiter**, and **Testcontainers PostgreSQL** in **`testImplementation`**, inheriting them as shown makes them available to integration tests. To give integration tests separate dependencies, declare **`integrationTestImplementation`** and **`integrationTestRuntimeOnly`** instead of inheriting everything.

### 4.3. When Should `integrationTest` Stay Out of `check`?

If CI has a separate job provisioning Docker, or a system integration suite is too heavy for every PR, you can omit **`dependsOn(integrationTestTask)`** from **`check`** and call **`./gradlew integrationTest`** in another job.

Key requirement: **a CI step must genuinely invoke `integrationTest`** at the right stage. Removing the dependency while only calling **`check`** silently skips custom integration tests without errors.

## 5. Option B: Gradle JVM Test Suite

**JVM Test Suite** provides a higher-level declarative syntax for defining suites. Instead of manually wiring source sets, configurations, and `Test` tasks, you register a suite and let Gradle manage those parts consistently.

In Gradle versions supporting JVM Test Suite, you can apply **`id("jvm-test-suite")`**. The Java plugin in modern Gradle versions also integrates test suite support; declaring the plugin explicitly makes the intent clear.

### 5.1. Example `build.gradle.kts` with Two Suites

~~~kotlin
plugins {
    java
    id("jvm-test-suite")
}

repositories {
    mavenCentral()
}

testing {
    suites {
        val test by getting(JvmTestSuite::class) {
            useJUnitJupiter("5.11.4")
        }

        val integrationTest by registering(JvmTestSuite::class) {
            useJUnitJupiter("5.11.4")

            dependencies {
                // Give the suite access to application sources and dependencies.
                implementation(project())

                // Versions are illustrative; align with your project.
                implementation(
                    "org.springframework.boot:spring-boot-starter-test:3.4.3"
                )
                implementation(
                    "org.testcontainers:junit-jupiter:1.20.4"
                )
                implementation(
                    "org.testcontainers:postgresql:1.20.4"
                )
            }

            targets {
                all {
                    testTask.configure {
                        shouldRunAfter(tasks.named("test"))
                    }
                }
            }
        }
    }
}

// Custom suites are not automatically wired into check.
tasks.named("check") {
    dependsOn(testing.suites.named("integrationTest"))
}
~~~

Once configured, Gradle uses **`src/integrationTest/java`** and **`src/integrationTest/resources`** by convention for the **`integrationTest`** suite, creating a default JVM target and an **`integrationTest`** Test task. Do not create a source set with the same name manually.

**Version note:** The example uses Testcontainers Java **1.x** and an illustrative set of versions, without claiming they are the latest. When a project uses a different major version, check artifacts, packages, APIs, and compatibility with your Gradle/Spring Boot versions. Use a unified BOM/version catalog to avoid pulling conflicting JUnit/Testcontainers versions.

### 5.2. Custom Suites Do Not Inherit `testImplementation` by Default

Unlike the manual source set example using **`extendsFrom`**, a custom JVM Test Suite must declare the dependencies it needs:

- **`implementation(project())`** so tests can access production code of the current project.
- **`useJUnitJupiter(...)`** to select the JUnit Jupiter framework.
- **`implementation(...)`** for Spring Boot Test and Testcontainers modules.
- **`targets { all { testTask.configure { ... } } }`** to configure the `Test` task generated by the suite.

If you only declare **`testImplementation("...spring-boot-starter-test...")`** in the project and move tests into a custom suite without adding its dependencies, compilation will fail looking for **`SpringBootTest`**, **`JdbcTemplate`**, or **`PostgreSQLContainer`**.

### 5.3. Do Not Duplicate Suites and Tasks

If JVM Test Suite already registers **`integrationTest`**, do not also call **`sourceSets.create("integrationTest")`** or **`tasks.register<Test>("integrationTest")`** as in the manual setup. These two styles are **mutually exclusive alternatives** for the same test group; creating duplicate objects causes errors or conflicts.

## 6. Comparison to Guide Your Decision

| Criterion | Manual Source Set + Test Task | JVM Test Suite |
|---|---|---|
| **Declaration style** | Manually create source set, classpaths, configurations, and Test task | Register suite, dependencies, framework, target |
| **Source directories** | Customizable or convention-based | Follows suite conventions, e.g., `src/integrationTest/java` |
| **JUnit Platform** | Configure **`useJUnitPlatform()`** on Test task | Configure **`useJUnitJupiter()`** on suite |
| **Dependencies** | Can inherit `testImplementation` | Custom suite declares its own dependencies |
| **Access to production code** | Add `main.output` to classpath | Add `implementation(project())` |
| **Task customization** | Directly on the Test task | Via `testTask` of the suite target |
| **Scaling to multiple test groups** | Must wire components manually for each group | Register additional suites as needed |
| **Existing projects** | Convenient when custom source sets/tasks already exist | Requires reviewing existing dependency declarations |
| **New projects** | Useful when deep customization or special requirements exist | Easy to manage multiple test groups uniformly |

**Recommendation:** If an existing project already has clear, stable manual `Test` tasks, there is no need to migrate just to change syntax. For new projects or projects with groups like **`integrationTest`**, **`contractTest`**, and **`smokeTest`**, JVM Test Suite helps keep each group's dependencies and purpose consistent.

## 7. Practical Example: API → Spring → Real PostgreSQL

Gradle only controls how tests are compiled and run. The **integration evidence** must live inside JUnit assertions. Consider a hypothetical Inventory Service with **`POST /v1/reservations`** taking **`orderId`**, **`sku`**, and **`quantity`**:

- Stock has **`available = 3`**; a request with **`quantity = 2`** returns **`201`** with **`status=RESERVED`**.
- Afterward, `available` drops to **`1`**, and the database holds exactly **one reservation** for `orderId`.
- Migrations created **`stock(sku, available)`** and **`reservations(order_id, ...)`**.

This is an illustrative contract; adapt endpoints, responses, and schemas to match your real application.

### 7.1. JUnit Test Placed in `src/integrationTest/java`

~~~java
import java.util.UUID;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Testcontainers
@SpringBootTest
@AutoConfigureMockMvc
class ReservationPersistenceIT {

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

    private final String suffix = UUID.randomUUID().toString();
    private final String sku = "SKU-IT-" + suffix;
    private final String orderId = "ORD-IT-" + suffix;

    @BeforeEach
    void givenStock() {
        jdbc.update(
            "insert into stock(sku, available) values (?, ?)",
            sku, 3
        );
    }

    @AfterEach
    void cleanData() {
        jdbc.update(
            "delete from reservations where order_id = ?",
            orderId
        );
        jdbc.update("delete from stock where sku = ?", sku);
    }

    @Test
    void reservationPersistsAndReducesStock() throws Exception {
        mvc.perform(post("/v1/reservations")
                    .contentType(MediaType.APPLICATION_JSON)
                    .content("""
                        {"orderId":"%s","sku":"%s","quantity":2}
                        """.formatted(orderId, sku)))
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.status").value("RESERVED"))
            .andExpect(jsonPath("$.reservationId").isNotEmpty());

        Integer available = jdbc.queryForObject(
            "select available from stock where sku = ?",
            Integer.class, sku
        );
        Integer count = jdbc.queryForObject(
            "select count(*) from reservations where order_id = ?",
            Integer.class, orderId
        );

        assertEquals(1, available);
        assertEquals(1, count);
    }
}
~~~

The example uses **`SpringBootTest`**, **`MockMvc`**, **`JdbcTemplate`**, and **PostgreSQL Testcontainers**. It requires the Inventory Service, migrations, and matching dependencies to **already exist in the project**; this cannot run standalone without application code.

**Why is this an integration test?** The request travels through Spring MVC, the application service, the repository, and real PostgreSQL; assertions inspect post-API DB state. **`MockMvc`** executes at the servlet layer inside the test process without opening a network server. To test TCP/TLS/proxies, run a real HTTP server in the test scope.

**Data isolation:** The test generates unique SKU/`orderId`, seeds a deterministic fixture, and cleans up in foreign-key order. If the app also uses outbox, audit, or async consumers, cleanup must cover those side effects too. Unique IDs alone do not isolate every dependency.

**Transactions:** Do not blindly add **`@Transactional`** expecting test rollback to clean up everything. When requests run in another server/transaction or Kafka consumers run in another process, Spring TestContext's rollback does not undo those side effects. For tests proving commits or durability, observe real state after the action finishes.

### 7.2. Extending to Kafka

When a test checks **Inventory Consumer** reading events from Kafka, you need a real broker and **`spring.kafka.bootstrap-servers`** configured with the Testcontainers bootstrap servers. In the test, wait for listener readiness, publish an event with a unique `eventId`, and await the target state using bounded polling (such as Awaitility).

Confirming only that the producer called publish or that Kafka holds a message **does not prove the consumer processed it**. For replay tests, ensure relevant records were received/processed or ignored before asserting no duplicate side effects occurred.

## 8. Running Tasks, Filtering Tests, and Reading Results Correctly

With either configuration style, you get an **`integrationTest`** task, and in the examples it is wired into **`check`**.

~~~bash
# Run unit tests in the default test sources.
./gradlew test

# Run only the integration tests group.
./gradlew integrationTest

# Filter a specific class in the integrationTest group.
./gradlew integrationTest --tests '*ReservationPersistenceIT'

# Run verification tasks wired into check.
./gradlew check

# When diagnosing configuration/test failures.
./gradlew integrationTest --info --stacktrace
~~~

On Windows, invoke **`gradlew.bat`** appropriately for your shell; always use the project's **Gradle Wrapper** so all machines use the selected Gradle version.

| Command | What It Executes | Do Not Infer |
|---|---|---|
| **`test`** | Classes in the default `test` source set/suite | Does not automatically run a separate `integrationTest` |
| **`integrationTest`** | Classes configured for the `integrationTest` task/suite | Does not prove DB/broker readiness if tests skip real setup |
| **`integrationTest --tests ...`** | Filters classes or methods inside `integrationTest` | Does not discover classes in a source set outside the task |
| **`check`** | Verification tasks wired into the lifecycle | Does not include `integrationTest` unless configured |
| **`build`** | Full build lifecycle, usually including `check` with Java plugin | Does not guarantee a custom suite is wired into `check` |

If you see **`NO-SOURCE`**, inspect directories, source sets/suites, and expected test classes. **`UP-TO-DATE`** can be a valid outcome of incremental builds; when investigating, inspect inputs, outputs, and test filters instead of jumping to conclusions that no tests exist.

A verification gate is trustworthy only if tests are actually discovered, assertion failures produce non-zero exit codes, and CI preserves evidence for investigation.

## 9. A Transitional Third Option: JUnit `@Tag` in the Same Source Set

If a small project currently keeps both unit and integration tests in **`src/test/java`**, you can use **`@Tag("integration")`** and run two distinct `Test` tasks. This works as a **temporary alternative** to a dedicated source set or JVM Test Suite.

~~~java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag("integration")
class ReservationPersistenceIT {
    @Test
    void persistsThroughRepository() {
        // Place integration assertions here.
    }
}
~~~

Kotlin DSL:

~~~kotlin
tasks.named<Test>("test") {
    useJUnitPlatform {
        excludeTags("integration")
    }
}

val integrationTest by tasks.registering(Test::class) {
    description = "Runs tests tagged integration."
    group = "verification"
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
~~~

In the tag-only approach, both tasks compile **the same `test` source set** and share dependencies, filtering tests by tag:

- **`test`** excludes tests tagged `integration`.
- **`integrationTest`** accepts only tests tagged `integration`.
- A test missing the tag can land in the wrong group; sharing a source set blurs dependency and resource boundaries.
- Creating a tag-only task alongside an **`integrationTest`** task generated by JVM Test Suite causes a name collision; pick one orchestration mechanism.

Thus, tag-only fits transitional stages. Once suites grow more complex or require distinct container runtimes, a dedicated source set or JVM Test Suite clarifies boundaries.

## 10. Distinguishing `shouldRunAfter`, `mustRunAfter`, and `dependsOn`

Three frequently confused pipeline configuration concepts:

| Gradle Configuration | Meaning |
|---|---|
| **`shouldRunAfter(test)`** | When both tasks appear in the task graph, Gradle prefers ordering `test` before `integrationTest`; soft ordering rule |
| **`mustRunAfter(test)`** | Stricter ordering requirement if both tasks are selected; still adds no task dependency |
| **`dependsOn(test)`** | Whenever the current task is invoked, Gradle adds `test` to the tasks that must run before it |

For many pipelines, **`shouldRunAfter`** paired with invoking **`check`** or selecting both tasks is enough. Avoid forcing **`integrationTest.dependsOn(test)`** if a CI job needs to run integration tests independently of unit tests for debugging or re-runs.

Gradle task order is also **not business execution order**: integration tests must never assume an earlier unit test seeded fixtures or wrote to a database. Every integration test must establish an independent starting state.

When assertions fail, Gradle `Test` tasks normally fail and return a non-zero exit code so CI fails. **`ignoreFailures = true`** can mask violations of a verification gate; do not enable it on quality-gating suites without another mandatory failure-reporting mechanism.

## 11. JUnit Reports and Diagnosing Failures

Normally each `Test` task writes reports under its own name:

~~~text
build/
├─ reports/
│  └─ tests/
│     ├─ test/index.html
│     └─ integrationTest/index.html
└─ test-results/
   ├─ test/                 # Machine-readable results
   └─ integrationTest/      # Machine-readable results
~~~

When a task fails in CI, collect **JUnit XML**, HTML reports when useful, application/container logs, and correlation IDs or test IDs. You can configure task failure logging:

~~~kotlin
tasks.named<Test>("integrationTest") {
    testLogging {
        events("failed", "skipped")
        showExceptions = true
        showCauses = true
        showStackTraces = true
    }
}
~~~

Keep demo/fixture data separate from production secrets; connection/test logs must avoid leaking tokens, passwords, or sensitive data.

### Common Symptoms

| Symptom | Likely Cause | What to Check |
|---|---|---|
| **Task `integrationTest` not found** | Task/suite not registered or invoked on wrong module | `gradle tasks`, plugins, right build script |
| **`NO-SOURCE`** | Wrong source directory or no test classes in source set/suite | Path `src/integrationTest/java`, test files, compiled classes |
| **JUnit tests not discovered** | Missing JUnit Platform/engine, wrong annotation or filter | `useJUnitPlatform`/`useJUnitJupiter`, runtime dependencies, `@Tag` |
| **Cannot find `SpringBootTest`** | Custom source set/suite missing Spring dependency | `integrationTestImplementation` or suite dependencies |
| **Cannot find production classes** | Manual source set missing `main.output` or suite missing `implementation(project())` | Compile/runtime classpath |
| **Docker daemon unavailable** | Runner lacks container runtime or permissions | Docker/runtime, job permissions, runner resources |
| **PostgreSQL connection refused** | Hardcoded host/port, container not ready, or context cached stale URL | `DynamicPropertySource`, container lifecycle, readiness |
| **Table does not exist** | Migrations did not run, wrong schema, wrong datasource | Flyway/Liquibase logs, JDBC URL, Spring profile |
| **Passes standalone, fails in full suite** | Shared fixture data, broken cleanup, or stale container/context cache | Test IDs, DB state, test order, container scope |
| **Kafka timeout** | Consumer not subscribed, wrong topic/group/serializer, or processing error | Listener logs, topic, offset, `eventId`, retries |
| **`check` passes green without running integration** | Custom task not wired to `check` or CI invokes another task | Actual task graph and pipeline |

**Special issue with Spring TestContext cache:** If an `ApplicationContext` is reused across multiple test classes while each class manages its own **static `@Container`** and the earlier container stopped, the cached datasource can keep pointing to a dead container. Align container lifecycles with context scope, or refresh contexts when connection details change. **`@DirtiesContext`** can help in targeted cases, though overusing it slows suites down.

## 12. Designing CI Pipelines by Cost and Risk

A workflow can be tiered:

~~~mermaid
flowchart TD
    A[Pull request] --> B[Compile + unit test]
    B --> C{Unit tests pass?}
    C -->|No| D[Fail fast]
    C -->|Yes| E[Integration tests with real DB/broker]
    E --> F{Integration tests pass?}
    F -->|No| G[Save reports + logs]
    F -->|Yes| H[Build artifact]
    H --> I[Deploy to integration environment]
    I --> J[System integration smoke]
    J --> K{Real flows pass?}
    K -->|No| G
    K -->|Yes| L[Allow next stage]
~~~

This pipeline illustrates **operational sequence**, not Gradle automatically deploying after `check`. Organizations configure each job and environment individually.

| Stage | Reference Command | Environment | Evidence |
|---|---|---|---|
| Fast feedback | **`./gradlew test`** | JDK, no Docker needed if unit tests are pure | Logic and small branches pass |
| Component integration | **`./gradlew integrationTest`** | JDK, container runtime, needed PostgreSQL/Kafka | Migrations, persistence, transactions, messaging |
| Combined verification | **`./gradlew check`** | All tasks wired into `check` | Build gate across selected checks |
| Post-deploy system smoke | Dedicated suite/task or tool | Multiple real services and integration network | API interactions, network/auth config, cross-system state |

An integration test suite using Testcontainers for **real PostgreSQL** while only booting the Order app still tests interactions among **Order's** components. It does not prove the real Inventory System receives messages and processes them properly. Include both systems in test scope to make cross-system claims.

### 12.1. Infrastructure Requirements for Testcontainers

- CI runners have a container runtime, proper permissions, and enough CPU/RAM/disk.
- Images are pinned to exact versions; avoid **`latest`** tags when reproducibility matters.
- JDBC URLs or Kafka bootstrap servers are read dynamically from containers; never hardcode developer machine ports.
- Database/broker readiness and consumer subscription state must be guaranteed when timing matters for event emission.
- Migrations/fixtures run deterministically without relying on leftover data from prior runs.
- Async polling uses bounded deadlines and logs for timeout diagnostics.

### 12.2. Do Not Start Every Dependency for Every Test

If **`ReservationPersistenceIT`** only checks JPA and transactions, it needs real PostgreSQL without Kafka. If **`ReservationEventConsumerIT`** checks a Kafka consumer writing to the DB, it needs both broker and database. You can split **`databaseIntegrationTest`**, **`messagingIntegrationTest`**, or **`systemSmokeTest`** into separate groups when dependencies and run schedules genuinely differ.

Splitting groups is an architectural decision with maintenance cost. Avoid creating dozens of suites differing only in name while sharing identical sources, dependencies, and schedules.

### 12.3. Parallel Execution and Shared Data

Gradle can run tasks/test workers in parallel when configured. That does not automatically isolate databases, Kafka topics, consumer groups, or caches. Two distinct tests updating the same SKU still collide even with separate `orderId` values.

Inside **one** scenario testing two orders competing for the last unit of stock, both requests intentionally share a SKU. Across **two** independent scenarios, provision separate SKUs, namespaces, topics, or resources. With test rollbacks when requests run on another server/process, side effects may persist and break subsequent tests.

## 13. Practice Exercises

### Exercise A: Choosing a Build Model

A Spring Boot project has **180 unit tests**, **40 PostgreSQL integration tests**, and **10 Kafka consumer tests**. Pull requests need fast feedback; CI has Docker, whereas some developer laptops lack a container runtime.

Propose source sets or JVM Test Suites, dependencies per group, which tasks belong to **`check`**, and commands per CI job. Ensure developers can still run unit tests on machines without Docker while key pipelines never skip integration tests.

**Hint:** Use **`test`** for unit tests and **`integrationTest`** for real-dependency tests; if `integrationTest` is not attached to `check`, ensure a mandatory CI job calls it. Optionally split out a Kafka suite when runtime and resource differences warrant it.

### Exercise B: Find What Is Missing in the Test Task

Consider this snippet:

~~~kotlin
val integrationTestSourceSet = sourceSets.create("integrationTest")

tasks.register<Test>("integrationTest") {
    useJUnitPlatform()
}
~~~

Identify the missing pieces: **main output on compile/runtime classpaths**, **`integrationTest` dependencies**, **`testClassesDirs`**, **task runtime classpath**, conditions for wiring into **`check`**, and how to confirm tests actually ran.

**Hint:** Registering a task named `integrationTest` does not make Gradle guess which classes and libraries to load.

### Exercise C: Flaky Tests in CI

**ReservationPersistenceIT** passes standalone, yet running the full suite intermittently triggers **duplicate key**, **table does not exist**, or **connection refused**. One **`@Transactional`** test still leaves behind a Kafka message after rolling back.

Analyze each issue separately:

1. Shared fixture data and missing cleanup.
2. Wrong datasource/schema or incomplete migrations.
3. Spring context cache holding the JDBC URL of a stopped container.
4. Test transaction not covering consumers or separate HTTP servers.

Propose how to verify via reports, container logs, test IDs, JDBC URLs, and pre/post-test DB state.

## 14. Checklist Before Adding `integrationTest` to Builds and CI

- [ ] Chosen one primary model: **Test task + source set** or **JVM Test Suite** for `integrationTest`.
- [ ] Source set/suite accesses production code and required resources.
- [ ] JUnit Platform/Jupiter, Spring TestContext, Testcontainers, and runtime dependencies sit on the right classpaths.
- [ ] Test task specifies accurate **`testClassesDirs`/`classpath`** or uses a JVM Test Suite target.
- [ ] Custom suite does not collide with manual tasks/source sets named `integrationTest`.
- [ ] Decided explicitly whether **`check`** runs `integrationTest` or CI runs a separate mandatory job.
- [ ] Tests are genuinely discovered; assertion failures fail the verification gate.
- [ ] CI provisions a compatible container runtime when tests use real PostgreSQL/Kafka.
- [ ] Hosts, ports, JDBC URLs, and bootstrap servers come dynamically from Testcontainers.
- [ ] Spring context, container lifecycles, and fixture setup/cleanup are stable.
- [ ] Negative tests check for zero unintended side effects; positive tests observe real state.
- [ ] Async messaging tests include readiness checks, polling, deadlines, and processing evidence.
- [ ] Unit tests run standalone without needing integration test fixtures/databases.
- [ ] **`test`/`integrationTest`** logs and reports are collected separately on CI failures.
- [ ] Parallel runs cause no data collisions across independent scenarios.
- [ ] Test scope is named accurately: real DB/broker does not automatically equal multi-system end-to-end.

**Key takeaway:** **Gradle Test tasks** or **JVM Test Suites** govern how tests **compile, receive dependencies, execute, and report**. **JUnit** defines the checks, **Spring TestContext** boots the application, and **Testcontainers** provisions real dependencies. Clean build configuration empowers developers to run the right suite deliberately and gives CI clear pre-deployment integration evidence.
