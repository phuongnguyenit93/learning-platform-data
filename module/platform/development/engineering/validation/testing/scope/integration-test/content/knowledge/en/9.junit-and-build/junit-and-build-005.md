# Maven Failsafe and the `integration-test`, `verify` Lifecycle

## 1. Why Do Integration Tests Need a Separate Build Lifecycle?

When working with Java/Spring, development teams typically have two parallel needs: running simple tests for fast feedback, and verifying that real components such as APIs, services, databases, messaging, or HTTP clients cooperate properly. The second group may require a packaged application, PostgreSQL/Kafka started successfully, prepared fixtures, and resource teardown after checks complete.

If all integration tests are placed solely in the regular `test` phase, teams run into trouble when they need to start a server before tests and **stop the server even if tests fail**. If you only run `mvn integration-test`, Maven can stop before teardown steps and test verdict evaluation execute.

**Maven Failsafe Plugin** supports this style of testing through two goals:

- `failsafe:integration-test`: executes integration tests and records results, typically in the `integration-test` phase.
- `failsafe:verify`: reads Failsafe results and decides the build outcome in the `verify` phase.

This design lets Maven proceed through the `post-integration-test` phase to run teardown before failing the build on integration test assertion failures.

This lesson belongs to the **JUnit and Build** chapter in module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`. The module focuses on designing integration tests with JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to verify real interactions across APIs, services, PostgreSQL, messaging, and external dependencies while maintaining a stable CI suite.

### Learning Objectives

After this lesson, you can:

1. Distinguish Maven Surefire and Maven Failsafe by purpose, execution phase, and test class discovery.
2. Explain the sequence `test`, `package`, `pre-integration-test`, `integration-test`, `post-integration-test`, and `verify`.
3. Configure `maven-failsafe-plugin` properly in `pom.xml` so JUnit 5 integration tests run via `mvn verify`.
4. Explain why `mvn integration-test` is usually insufficient for a complete integration test cycle.
5. Create tests using Spring Boot, JUnit 5, and PostgreSQL Testcontainers with isolated data.
6. Intentionally run or skip integration tests using Maven properties and inspect reports.
7. Design CI pipelines with no missed tests, no duplicate runs, and safe teardown.

## 2. Understanding Maven Phase Ordering

Maven distinguishes **lifecycle**, **phase**, and **plugin goal**:

- A *lifecycle* is a build process consisting of ordered phases.
- A *phase* is a milestone in that process, such as `test` or `verify`.
- A *plugin goal* is a concrete task, such as `surefire:test` or `failsafe:integration-test`, that can be bound to a phase.

Part of the Maven default lifecycle:

~~~text
validate
   |
compile
   |
test-compile
   |
test                     ← Surefire typically runs unit tests
   |
package                  ← Packages JAR/WAR if configured
   |
pre-integration-test     ← Prepares environment if plugins are bound
   |
integration-test         ← Failsafe executes integration tests
   |
post-integration-test    ← Teardown if plugins are bound
   |
verify                   ← Failsafe evaluates test results
~~~

When you tell Maven to run **a phase**, Maven executes all preceding phases in the same lifecycle. Each phase only performs work if matching goals are bound to it (via packaging defaults or POM configuration).

### 2.1. Command Reference Table

| Command | Maven Runs Up To | Key Things to Remember |
| --- | --- | --- |
| `mvn test` | `test` | Runs Surefire per configuration; does not reach Failsafe phases. |
| `mvn package` | `package` | Builds artifact; stops before `integration-test`. |
| `mvn integration-test` | `integration-test` | Does not run `post-integration-test` or `verify`. |
| `mvn verify` | `verify` | Runs setup, integration tests, teardown, and final verification when goals are bound. |
| `mvn failsafe:integration-test` | Direct goal call | Does not automatically run earlier lifecycle preparation phases. |
| `mvn failsafe:verify` | Direct goal call | Does not automatically run ITs beforehand. |

**Operational rule:** once Failsafe is properly configured, use `mvn verify` for a full integration test cycle, especially in CI.

### 2.2. Integration Lifecycle Diagram

~~~mermaid
flowchart TD
    A[validate / compile / test-compile] --> B[test: Surefire]
    B --> C[package]
    C --> D[pre-integration-test: prepare resources]
    D --> E[integration-test: Failsafe runs IT]
    E --> F[post-integration-test: teardown]
    F --> G[verify: Failsafe evaluates results]
    G --> H{Reports valid and passing?}
    H -- Yes --> I[BUILD SUCCESS]
    H -- No --> J[BUILD FAILURE]
~~~

This diagram shows logical relationships. Maven **does not automatically start Docker or servers** merely by reaching `pre-integration-test`. That only happens when plugin goals are configured or when JUnit/Testcontainers manages resources inside the tests.

## 3. Surefire vs. Failsafe: Both Run Tests, Different Responsibilities

Both Maven plugins can run JUnit Platform/JUnit Jupiter when compatible dependencies and providers are present. The crucial differences lie in **build stage** and **when failures are reported**.

| Criterion | Surefire | Failsafe |
| --- | --- | --- |
| Common role | Unit tests, fast tests | Integration tests |
| Execution goal | `surefire:test` | `failsafe:integration-test` |
| Typical phase | `test` | `integration-test` |
| IT verdict goal | No separate Failsafe-style step | `failsafe:verify` in `verify` |
| On assertion failure | Usually fails immediately in `test` | Records results and defers failure until `verify` |
| Default class patterns | `Test*.java`, `*Test.java`, `*Tests.java`, `*TestCase.java` | `IT*.java`, `*IT.java`, `*ITCase.java` |
| Default report path | `target/surefire-reports/` | `target/failsafe-reports/` |
| Command used | `mvn test` | `mvn verify` when goals are bound |

### 3.1. Naming Convention Example

~~~text
src/test/java/com/example/shop/
├── pricing/
│   └── PriceCalculatorTest.java       # Surefire
├── ordering/
│   ├── OrderValidationTest.java       # Surefire
│   ├── OrderPersistenceIT.java        # Failsafe
│   └── OrderOutboxAtomicityIT.java    # Failsafe
└── payment/
    └── PaymentConsumerIT.java        # Failsafe
~~~

A class annotated with `@SpringBootTest` or `@Testcontainers` **is not automatically picked up by Failsafe**; Failsafe must be declared in the POM, tests must reside in the right source set, and class names must match discovery rules. Similarly, `@Tag("integration")` only filters tests if the runner is configured to read that tag.

### 3.2. Do Not Equate "Integration" with "Must Be Slow"

A `@WebMvcTest` can check routing, validation, and JSON integration quickly; per project strategy, it may run under Surefire. A class checking migrations/transactions against real PostgreSQL should go through Failsafe if the team wants a distinct infrastructure stage.

Naming/runner decisions depend on **build policy and verification risk**, not merely the presence of an annotation.

## 4. Why Does Failsafe Defer Failures Until `verify`?

### 4.1. The Problem When a Test Fails Before Teardown

Suppose a real HTTP test requires:

1. `pre-integration-test`: start the packaged JAR as a server on a test port.
2. `integration-test`: send requests to the server, check responses and database state.
3. `post-integration-test`: stop the server, release ports and resources.
4. `verify`: report the final test result.

If the runner aborts the build as soon as step 2 fails, step 3 may never execute. Failsafe is designed to record failures during IT execution and turn those failures into a Maven build failure only at the `verify` goal.

~~~mermaid
sequenceDiagram
    participant M as Maven
    participant S as Setup Plugin
    participant F as Failsafe
    participant T as Teardown Plugin
    M->>S: pre-integration-test
    S-->>M: Application ready
    M->>F: failsafe:integration-test
    F-->>M: Record summary with test failures
    Note over M,F: Defer test failure verdict
    M->>T: post-integration-test
    T-->>M: Stop app, close resources
    M->>F: failsafe:verify
    F-->>M: BUILD FAILURE
~~~

### 4.2. Limitations of This Mechanism

Failsafe handles **test failures recorded by the runner**; it does not guarantee teardown always runs in every situation:

- Compile or unit test failures in earlier phases stop Maven before IT setup.
- Setup plugin failures in `pre-integration-test` prevent later phases from running.
- Killed JVMs, CI runner OOMs, or container runtime crashes break the lifecycle.
- Teardown plugin failures can fail the build before reaching `verify`.

For self-managed infrastructure outside the test JVM, include an extra CI-job-level cleanup fallback on cancellation or system errors. For Testcontainers, let JUnit/Testcontainers manage containers in the appropriate scope unless manual Maven setup/teardown is genuinely required.

### 4.3. Do Not Stop at `mvn integration-test`

A dangerous mistake:

~~~bash
mvn integration-test
~~~

Even though Failsafe ran `*IT` classes, this command **has not reached** `post-integration-test` or `failsafe:verify`. Maven's exit code may not reflect IT assertion failures, and bound teardown steps have not executed.

Use instead:

~~~bash
mvn verify
~~~

Distinguish technical goals: **test execution** happens in `integration-test`; **determining build status from IT outcomes** happens in `verify`.

## 5. Minimal Failsafe Configuration in `pom.xml`

A basic configuration fragment:

~~~xml
<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-surefire-plugin</artifactId>
      <version>3.5.2</version>
    </plugin>

    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-failsafe-plugin</artifactId>
      <version>3.5.2</version>
      <executions>
        <execution>
          <id>integration-tests</id>
          <goals>
            <goal>integration-test</goal>
            <goal>verify</goal>
          </goals>
        </execution>
      </executions>
    </plugin>
  </plugins>
</build>
~~~

This example uses version `3.5.2` to illustrate a concrete configuration; this is **not a claim of the latest version**. Real projects must choose an approved version compatible with their JDK/JUnit stack.

This fragment goes inside a `pom.xml` that already defines `project`, dependencies, and other settings. Maven Failsafe binds `integration-test` and `verify` to their respective phases via plugin metadata; declaring both goals as shown ensures `mvn verify` runs both.

### 5.1. Declaring JUnit 5

If the app uses the Spring Boot parent/BOM, standard test dependency:

~~~xml
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-test</artifactId>
  <scope>test</scope>
</dependency>
~~~

Without Spring Boot, declare JUnit Jupiter explicitly with proper version management:

~~~xml
<dependency>
  <groupId>org.junit.jupiter</groupId>
  <artifactId>junit-jupiter</artifactId>
  <version>5.11.4</version>
  <scope>test</scope>
</dependency>
~~~

This JUnit version is an example. When using the Spring Boot BOM, normally let the BOM manage versions instead of pinning individual JUnit Platform/Jupiter versions separately. Tests must have a compatible JUnit Jupiter engine/provider for Maven to discover them.

### 5.2. Default Test Discovery Rules

Failsafe normally looks for:

~~~text
**/IT*.java
**/*IT.java
**/*ITCase.java
~~~

Surefire defaults to:

~~~text
**/Test*.java
**/*Test.java
**/*Tests.java
**/*TestCase.java
~~~

For example, `OrderPersistenceIT.java` matches Failsafe, while `OrderServiceTest.java` matches Surefire.

Putting a file in a package named `integration` is not enough for Failsafe to find it if the class name does not match. Also do not assume `*IntegrationTest` defaults to Failsafe: that suffix ends in `Test` and is typically picked up by Surefire by default.

### 5.3. When You Want to Use `*IntegrationTest` Naming

You can override Failsafe's rules:

~~~xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-failsafe-plugin</artifactId>
  <version>3.5.2</version>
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
      <include>**/*IntegrationTest.java</include>
      <include>**/*IT.java</include>
    </includes>
  </configuration>
</plugin>
~~~

However, Surefire also selects `*IntegrationTest.java` by default (matching `*Test.java`). To avoid duplicate execution, exclude them in Surefire:

~~~xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-surefire-plugin</artifactId>
  <version>3.5.2</version>
  <configuration>
    <excludes>
      <exclude>**/*IntegrationTest.java</exclude>
    </excludes>
  </configuration>
</plugin>
~~~

New projects are usually easier to operate with one simple convention: `*Test` for Surefire, `*IT` for Failsafe. Regardless of convention, inspect reports to prevent **a class running twice** or **never running at all**.

## 6. Spring Boot, JUnit 5, and PostgreSQL Testcontainers Integration Test Example

### 6.1. Assumed Contract

The application provides:

- API `POST /api/orders` taking `clientOrderId`, `sku`, `quantity`.
- Valid requests return HTTP `201 Created`.
- Service inserts a row into `orders` with status `CREATED`.
- Service inserts an `OrderCreated` row into `outbox_events` in the same transaction.
- Spring Boot runs migrations to create the PostgreSQL schema on application context startup.

Test goal: prove the API → service → PostgreSQL interaction and outbox persistence. Not yet testing the Kafka publisher or real HTTP sockets.

### 6.2. Related Dependencies

In a Spring Boot app with aligned dependency management:

~~~xml
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
  </dependency>
  <dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>junit-jupiter</artifactId>
    <scope>test</scope>
  </dependency>
  <dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>postgresql</artifactId>
    <scope>test</scope>
  </dependency>
  <dependency>
    <groupId>org.postgresql</groupId>
    <artifactId>postgresql</artifactId>
    <scope>runtime</scope>
  </dependency>
</dependencies>
~~~

This example uses Testcontainers 1.x naming; real project versions may use different artifacts/modules and must be aligned with a BOM or dependency management. The app must also have Spring MVC, JDBC/JPA, and migration dependencies; if those starters are already in the POM, do not duplicate them.

### 6.3. Test Class Following the Failsafe Convention

Placed at `src/test/java/com/example/orders/OrderPersistenceIT.java`:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.UUID;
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

@SpringBootTest
@AutoConfigureMockMvc
@Testcontainers
class OrderPersistenceIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void postgresProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired MockMvc mockMvc;
    @Autowired JdbcTemplate jdbc;

    @Test
    void createsOrderAndCorrespondingOutboxEvent() throws Exception {
        String id = UUID.randomUUID().toString();

        String body = """
                {
                  "clientOrderId": "%s",
                  "sku": "BOOK-001",
                  "quantity": 2
                }
                """.formatted(id);

        mockMvc.perform(post("/api/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content(body))
            .andExpect(status().isCreated());

        Integer orderCount = jdbc.queryForObject(
                """
                SELECT COUNT(*) FROM orders
                WHERE client_order_id = ? AND status = 'CREATED'
                """,
                Integer.class, id);

        Integer eventCount = jdbc.queryForObject(
                """
                SELECT COUNT(*) FROM outbox_events
                WHERE aggregate_key = ? AND event_type = 'OrderCreated'
                """,
                Integer.class, id);

        assertThat(orderCount).isEqualTo(1);
        assertThat(eventCount).isEqualTo(1);
    }
}
~~~

**Example limits:** this illustrates a test for an app with matching controllers, schemas, migrations, and business logic; it is not a standalone Java snippet for an empty project. The container is real PostgreSQL, while `MockMvc` runs Spring MVC in the test process without opening a real HTTP socket. To test real web servers/sockets/TLS, use `@SpringBootTest(webEnvironment = RANDOM_PORT)` and a real HTTP client.

### 6.4. Why Not Put `@Transactional` on This Test?

A test-managed transaction can roll back after the test, and if MVC/services run on the same thread, assertions can read **uncommitted** data. When proving durable persistence across transaction boundaries, understand the threads and connections behind your reads and avoid mistaking a test rollback for proof of commit.

In multi-class suites sharing Testcontainers, also ensure the Spring context cache does not hold datasources pointing to containers stopped after an earlier class; align container, context, and fixture lifecycles across the whole suite.

### 6.5. Execution Schedule When Running Maven

~~~text
mvn test
  └── Surefire: runs *Test, typically skips OrderPersistenceIT

mvn verify
  ├── Surefire: runs *Test
  ├── package
  ├── pre-integration-test (if setup goals exist)
  ├── Failsafe: discovers OrderPersistenceIT
  │   ├── Testcontainers starts PostgreSQL
  │   ├── Spring Boot starts context and migrations
  │   └── JUnit runs createsOrderAndCorrespondingOutboxEvent
  ├── post-integration-test (if teardown goals exist)
  └── Failsafe verify: evaluates integration test results
~~~

In this example, Testcontainers is managed per class by its extension, so no POM Docker start/stop plugins are required.

## 7. When Are `pre-integration-test` and `post-integration-test` Used?

These two phases are especially useful when requiring **services outside the test JVM**, such as a separately running Spring Boot JAR on a random/fixed port, a sample application, an HTTP gateway, or a dedicated test environment.

| Phase | Example Goal (Depending on Real Plugins) | Role |
| --- | --- | --- |
| `pre-integration-test` | Start packaged app and await readiness | Environment preparation |
| `integration-test` | `failsafe:integration-test` | Send HTTP requests / test business behavior |
| `post-integration-test` | Stop app and clean up resources | Teardown |
| `verify` | `failsafe:verify` | Evaluate summary, report build status |

There is no default start/stop plugin for all applications. When using Spring Boot Maven Plugin, Cargo, or Docker plugins, configure goals/ports/lifecycles based on the specific plugin and system.

### 7.1. Readiness Is Not the Same as Container Started

If tests require real PostgreSQL/Kafka, seeing a container `running` or a port open does not prove the database accepts JDBC or Kafka topics/consumers are ready.

Typical readiness preconditions:

- PostgreSQL: real JDBC connection succeeds, migrations complete, schema contains required tables.
- Kafka: broker metadata/topics exist, listener assignment completes when tests depend on subscriptions.
- HTTP stub: server listens on port and scenario mappings are registered.
- Spring app: context initializes cleanly and readiness reflects the dependencies under test.

Use wait strategies/bounded polling when needed. `Thread.sleep(5000)` does not prove readiness.

### 7.2. Is Teardown Guaranteed If Setup Fails?

No. If a setup plugin in `pre-integration-test` fails before Failsafe runs, Maven can abort and never reach `post-integration-test`. When CI is canceled abruptly, you also should not expect Maven to always clean up. For resources external to the test JVM, configure fallback cleanup at the runner or infrastructure layer—such as CI cleanup steps triggered on failure/cancellation per CI policy.

### 7.3. When Maven Setup/Teardown Goals Are Unnecessary

If each class uses `@Testcontainers` and `@Container`, Testcontainers manages start/stop inside the JUnit lifecycle; sometimes zero goals are needed in Maven's setup/teardown phases. Failsafe still handles selecting, executing, reporting, and verifying test results.

## 8. Key Maven Commands for Daily Work and Debugging

Assuming the POM configures Surefire/Failsafe:

| Command | Expected Outcome | Notes |
| --- | --- | --- |
| `mvn test` | Runs Surefire in `test` phase | Suitable for fast feedback. |
| `mvn package` | Early checks and builds artifact | Does not reach Failsafe phases. |
| `mvn verify` | Runs phases through `verify` | Full IT workflow. |
| `mvn clean verify` | Cleans old outputs and runs through `verify` | Suitable for clean CI runs. |
| `mvn -DskipITs verify` | Skips Failsafe ITs while running remaining build steps | Must not be reported as ITs passing. |
| `mvn -Dit.test=OrderPersistenceIT verify` | Selects a single Failsafe test class | Used during debugging. |
| `mvn -DskipTests verify` | Typically skips both Surefire and Failsafe tests | Not a green test result. |
| `mvn -Dmaven.test.skip=true package` | Skips both test compilation and execution in supporting plugins | Use only intentionally. |

### 8.1. `-Dtest` vs. `-Dit.test`

~~~bash
mvn -Dtest=OrderServiceTest test
mvn -Dit.test=OrderPersistenceIT verify
~~~

- `-Dtest` is the selector normally used for Surefire.
- `-Dit.test` is Failsafe's selector.

When running an IT-only module, Surefire may find no classes matching default rules and run nothing during `test`; that is not necessarily an error. Still verify that Failsafe ran the expected ITs.

### 8.2. Do Not Abuse Skip Properties

- `skipITs`: skips Failsafe integration tests.
- `skipTests`: typically skips test execution in both Surefire and Failsafe, though test code may still compile.
- `maven.test.skip`: can skip test compilation too depending on plugins, bypassing compilation verification of test code.

If pipeline gates use these properties, they must display **skipped** status rather than printing misleading summaries claiming integration tests passed.

### 8.3. Running a Single IT Class While Still Reaching `verify`

~~~bash
mvn -B -ntp -Dit.test=OrderPersistenceIT verify
~~~

`-B` is batch mode and `-ntp` disables transfer progress for cleaner CI logs. Filtering to one class does not remove the need to reach `verify` so Failsafe evaluates the verdict.

## 9. Test Reports and Failure Conditions

Typical default report directories:

~~~text
target/
├── surefire-reports/
│   ├── TEST-*.xml
│   └── *.txt
└── failsafe-reports/
    ├── TEST-*.xml
    ├── *.txt
    └── failsafe-summary.xml
~~~

- `surefire-reports` holds Surefire unit/fast test results.
- `failsafe-reports` holds IT execution results.
- `failsafe-summary.xml` contains the summary used by `failsafe:verify` to decide build outcomes.

Actual paths and filenames can be customized via plugin config or vary across providers/versions. When debugging, prioritize inspecting XML reports and Maven logs for the module running tests.

### 9.1. What Happens When an IT Fails?

Suppose `OrderPersistenceIT` fails on a SQL constraint:

~~~text
maven-surefire-plugin:test             → unit tests pass
maven-failsafe-plugin:integration-test → OrderPersistenceIT FAIL
post-integration-test                  → teardown if bound
maven-failsafe-plugin:verify           → BUILD FAILURE
target/failsafe-reports/               → XML, stack trace, summary
~~~

Therefore **never look at a single log line from `failsafe:integration-test` and conclude the whole build succeeded**; check the final exit code of `mvn verify`.

### 9.2. The Scary Case: "0 Tests" Yet Green Build

Common causes:

- Naming the class `OrderPersistenceIntegrationTest` while leaving Failsafe at its default `*IT` pattern.
- Missing Failsafe execution or binding only `verify` without `integration-test`.
- An unactivated Maven profile.
- `skipITs` or `skipTests` passed implicitly in CI.
- Includes, excludes, or JUnit tag filters excluding every class.

For modules **required to contain ITs**, you can configure:

~~~xml
<configuration>
  <failIfNoTests>true</failIfNoTests>
</configuration>
~~~

Place this in that module's Failsafe plugin configuration. Do not enable it blindly across every module if some valid modules only contain unit tests; those would fail merely for having no integration tests. CI should also check **executed IT counts** from reports against expected baselines alongside checking the exit code.

### 9.3. Do Not Use `testFailureIgnore` to Fake a Green Gate

A build misses IT failures if it:

- Only invokes `mvn integration-test` and skips `verify`.
- Disables tests via skip flags.
- Sets `testFailureIgnore` without independent report verification.
- Runs Failsafe with broken filters and does not monitor test counts.
- Filters out failing tests without an explicit policy.

You may intentionally skip tests in an artifact-build-only workflow, but that workflow cannot serve as evidence that integrations work.

## 10. JUnit 5 Tags and Grouping with Failsafe

Tests can be tagged:

~~~java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag("db")
class OrderPersistenceIT {
    @Test
    void persistsOrder() {
        // ...
    }
}

@Tag("kafka")
class PaymentConsumerIT {
    @Test
    void handlesPaymentEvent() {
        // ...
    }
}
~~~

Under default naming, both classes are found by Failsafe because of the `IT` suffix. To run only the `db` group, configure Failsafe:

~~~xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-failsafe-plugin</artifactId>
  <version>3.5.2</version>
  <executions>
    <execution>
      <goals>
        <goal>integration-test</goal>
        <goal>verify</goal>
      </goals>
    </execution>
  </executions>
  <configuration>
    <groups>db</groups>
  </configuration>
</plugin>
~~~

`groups` is supported by the JUnit Platform provider for tag filtering in compatible configs. **Note:** hardcoding `db` excludes the `kafka` group. Use explicit profiles or CI jobs when splitting groups, and keep an aggregate gate running all required groups.

Keep three organizational axes separate:

| Axis | Examples | Purpose |
| --- | --- | --- |
| Runner/lifecycle | `*Test`, `*IT` | Surefire vs. Failsafe |
| Dependency type | `db`, `kafka`, `external-http` | Provision/run needed infrastructure groups |
| Domain area | `ordering`, `payment` | Locate tests when modifying features |

Adding a tag does not automatically make a test discovered or run in a different Maven phase.

## 11. Testcontainers Inside the Failsafe Lifecycle

### 11.1. Maven Orchestrates the Build, JUnit Manages Tests, Testcontainers Manages Containers

| Mechanism | Owned Lifecycle | Example |
| --- | --- | --- |
| Maven | Build phases and plugin goals | `pre-integration-test`, `verify` |
| Failsafe | Discovery, execution, results | `OrderPersistenceIT` |
| JUnit Jupiter | Test class/method lifecycles | `@BeforeEach`, `@AfterAll` |
| Testcontainers extension | Per-test/class containers | Instance/static `@Container` |
| Spring TestContext | Application context and cache | `@SpringBootTest` |
| Fixtures/cleanup | Scenario business data | Order ID, event ID, Kafka topic/key |

A JVM can retain a Spring context after the JUnit extension stops a class-level container. When a later class reuses the context, a datasource pointing to the old container causes failures. To avoid mismatches, pick container lifecycles lasting at least as long as the context (e.g., per-JVM singletons or Spring-managed containers when appropriate), or invalidate contexts intentionally.

### 11.2. Container Started Does Not Equal Readiness

Tests can fail before `@Test` because of Spring context startup or migrations. Do not blame Failsafe discovery when logs show the database was not ready.

Inspect layer by layer:

1. Container runtime is operational.
2. Container passes protocol readiness (PostgreSQL JDBC, Kafka bootstrap).
3. Schemas/migrations or topics/mappings are ready.
4. Spring context starts cleanly.
5. Isolated fixtures are created and committed when required.
6. Business assertions execute.

### 11.3. Async Messaging Needs Business State Waiting

Suppose an IT publishes a Kafka message and verifies a consumer updates an order:

~~~java
String eventId = UUID.randomUUID().toString();

kafkaTemplate.send(
        "payments.captured", eventId,
        new PaymentCaptured(eventId, orderId))
    .get(5, TimeUnit.SECONDS);

// Producer ack does not mean the consumer has finished processing.
await()
    .atMost(Duration.ofSeconds(15))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() ->
        assertThat(orderProbe.statusOf(orderId)).isEqualTo("PAID"));
~~~

This shows the scenario core; configure `KafkaTemplate`, listeners, Awaitility, fixtures, database, and serializers appropriately. Wait for consumer readiness/assignment if test risk depends on active subscriptions. Never replace wait conditions with fixed `Thread.sleep`.

### 11.4. Sharing a Container Does Not Mean Sharing Fixtures

One PostgreSQL container can serve multiple IT classes, yet each test still needs its own `clientOrderId`, ID-scoped queries, and self-owned data cleanup. With Kafka, Redis, or WireMock, message keys, consumer groups, cache keys, and mappings/journals need proper isolation. Failsafe does not isolate business state automatically.

## 12. CI Structure Using Surefire + Failsafe

A straightforward pipeline:

~~~mermaid
flowchart TD
    A[Pull request] --> B[Checkout, JDK, Maven]
    B --> C[Compile + Surefire]
    C --> D{Fast tests pass?}
    D -- No --> E[Fail, save Surefire reports]
    D -- Yes --> F[Verify: Failsafe with real infra]
    F --> G{Integration tests pass?}
    G -- No --> H[Fail, save Failsafe + container logs]
    G -- Yes --> I[Merge gate passed]
~~~

### 12.1. Minimal CI Command

~~~bash
mvn -B -ntp clean verify
~~~

CI runners need compatible JDK/Maven, Docker or a container runtime if using Testcontainers, image pull access, and adequate CPU/RAM and networking. Secrets/credentials must come from the CI secret store, never hardcoded or printed to logs.

### 12.2. Splitting Fast Lane and Infra Lane

One design:

~~~text
Job A: mvn -B -ntp test
Job B: mvn -B -ntp verify
~~~

Job A gives early feedback. Job B runs both Surefire in `test` (unless configured otherwise) and Failsafe; this may duplicate unit test runs. If optimizing to avoid duplication, configure test selection explicitly and verify **no mandatory group is dropped**.

Different jobs typically run in separate processes/JVMs: a static singleton Testcontainer in Job A is not shared with Job B, and packaged artifacts may need rebuilding or explicit handoff.

### 12.3. Running Partial Suites by Risk

A PR touching database schemas should run DB ITs; a PR modifying Kafka event schemas should run producer/consumer ITs. Still, if both groups are mandatory before merge, they must be gated somewhere before merge rather than letting critical defects surface only in nightly builds.

When using Maven profiles to enable heavy groups, declare the profiles in the POM with clear names and criteria. `mvn -Pextended verify` only works if `extended` is actually defined.

## 13. Multi-Module Maven Reactors

Example repository:

~~~text
commerce-parent/
├── pom.xml
├── domain/
│   └── pom.xml
├── order-service/
│   └── pom.xml
└── payment-worker/
    └── pom.xml
~~~

- `domain` may have only unit tests.
- `order-service` needs PostgreSQL ITs.
- `payment-worker` needs Kafka + PostgreSQL ITs.

From root:

~~~bash
mvn -B -ntp verify
~~~

Maven walks the reactor along the dependency graph. Plugin executions must **take effect in modules containing ITs**. The parent uses `pluginManagement` to align versions/configuration, yet putting a plugin in `pluginManagement` alone **does not automatically bind Failsafe goals** in child modules.

### 13.1. Parent and Module Configuration

Example version management in parent:

~~~xml
<build>
  <pluginManagement>
    <plugins>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-failsafe-plugin</artifactId>
        <version>3.5.2</version>
      </plugin>
    </plugins>
  </pluginManagement>
</build>
~~~

Modules needing Failsafe must have active plugin/execution declarations—either inside `<build><plugins>` of the module or inherited via proper execution config from parent. Be careful with `failIfNoTests` if pure domain modules contain no ITs.

### 13.2. Selecting Relevant Modules

~~~bash
mvn -pl order-service -am verify
~~~

`-pl` selects the module; `-am` also builds reactor dependencies required by the selected module. This command **does not** run ITs of unrelated modules such as `payment-worker` if they are not in the build set.

Check IT reports per module to verify which classes actually ran.

## 14. Common Configuration Errors and Diagnostics

| Symptom | Likely Cause | Action |
| --- | --- | --- |
| `mvn test` does not run `OrderPersistenceIT` | Surefire ignores `*IT` by default | Use `mvn verify` with Failsafe. |
| `mvn verify` runs 0 ITs | Goals unbound, wrong class name, skip flag, or tag filter | Inspect POM, logs, Failsafe reports. |
| An IT runs twice | `*IntegrationTest` included by both plugins | Standardize convention or add excludes. |
| `mvn integration-test` ends green despite failed assertion | Never reached `failsafe:verify` | Run `mvn verify`. |
| Server never stops | Never reached `post-integration-test` or teardown plugin failed | Bind teardown, add CI cleanup. |
| Spring context fails before test method | Broken DB, migration, or bean config | Inspect startup exception / container logs. |
| `No tests were executed` | Mismatched JUnit dependencies/provider or filters | Check discovery and dependency alignment. |
| Green build with 0 ITs | Failsafe found no classes, `failIfNoTests` unset | Add test-count checks on required modules. |
| Docker unavailable on CI | Runner lacks container runtime/permissions | Fix runner environment; do not silently disable ITs. |
| Flaky Kafka test | Consumer unassigned, async state not reached | Readiness, unique IDs, condition-based polling. |
| Passes standalone, fails in suite | Shared state, context cache vs. container lifecycle mismatch | Isolate fixtures and align lifecycles. |
| Job skips ITs yet reports passed | Skip flags used carelessly | Report skipped status; remove skip flags from merge gates. |

### 14.1. Diagnostic Checklist When Failsafe Skips Tests

1. Verify classes reside in `src/test/java` and match `*IT` or configured patterns.
2. Verify the POM binds **both Failsafe goals** in an execution.
3. Run `mvn clean verify` in the right module.
4. Confirm logs show both `maven-failsafe-plugin:integration-test` and `maven-failsafe-plugin:verify`.
5. Inspect `target/failsafe-reports` for counts, summaries, and stack traces.
6. Check `-DskipITs`, `-DskipTests`, `groups`, includes/excludes, and profiles.
7. If classes are still missed, verify JUnit Jupiter/Platform dependencies and plugin versions.
8. Once running, verify `verify`'s final exit code reflects an intentional failure in a safe test environment.

Never accept `BUILD SUCCESS` as complete proof if the suite expects ITs yet reports show **0 tests executed**.

## 15. Example Test Strategy for Ordering Domain

Suppose requirements include: invalid requests rejected; atomic order + outbox writes; publisher emits events; consumer processes payments and updates orders.

| Class Name | Runner | Entry Point | What Is Verified | Infrastructure |
| --- | --- | --- | --- | --- |
| `OrderValidationTest` | Surefire | Spring MVC slice | HTTP `400` on invalid requests | Spring MVC |
| `OrderPersistenceIT` | Failsafe | API/service | Order and outbox exist | PostgreSQL |
| `OrderRollbackIT` | Failsafe | API/service with outbox failure | No partial commit | PostgreSQL |
| `OrderPublisherIT` | Failsafe | Publisher | Kafka record has right key/payload | Kafka, DB if needed |
| `PaymentConsumerIT` | Failsafe | Publish event | Order becomes `PAID` | Kafka + PostgreSQL |

Defining tests by boundary risk lets Failsafe pinpoint failures accurately. You do not need one monolithic class booting PostgreSQL, Kafka, Redis, and WireMock for every scenario.

Reliable CI runs Surefire frequently and Failsafe for mandatory integrations before merge. Passing unit tests prove only what Surefire checked; passing ITs must be confirmed separately by Failsafe `verify` and reports.

## 16. Practice Exercises

### Exercise 1 — Which Command Runs Teardown?

A project binds server start to `pre-integration-test`, Failsafe to `integration-test`, server stop to `post-integration-test`, and verification to `verify`. The team runs:

~~~bash
mvn integration-test
~~~

An integration test fails, the server remains running, and Maven exits as if successful.

**Question:** why? What command should replace it?

**Hint:** `integration-test` precedes `post-integration-test` and `verify`; Failsafe defers failing the build. Use `mvn verify` to run teardown and evaluate summaries.

### Exercise 2 — Which Plugin Runs Which Test?

Given three classes:

~~~text
OrderServiceTest.java
OrderPersistenceIT.java
OrderPersistenceIntegrationTest.java
~~~

The POM uses default Surefire/Failsafe rules.

**Question:** which classes do Surefire and Failsafe select? How should you rename or classify them so DB ITs run only in Failsafe?

**Hint:** `OrderServiceTest` and `OrderPersistenceIntegrationTest` end in `Test`, so Surefire selects both. `OrderPersistenceIT` belongs to Failsafe. Use the `IT` suffix for DB ITs or configure consistent includes/excludes.

### Exercise 3 — Spotting False Greens

CI runs:

~~~bash
mvn -B -DskipITs verify
~~~

The dashboard reports "All integration tests passed."

**Question:** is that conclusion valid?

**Hint:** no; Failsafe ITs were skipped. The build succeeded without verifying integrations. Remove skip flags on mandatory gates, inspect reports/counts, and surface skipped status accurately.

### Exercise 4 — Modules Without ITs

A parent Maven POM enables `failIfNoTests=true` for Failsafe across the reactor; module `domain` has only unit tests.

**Question:** what issue occurs? What is a better design?

**Hint:** valid IT-free modules fail. Enforce `failIfNoTests` only on modules responsible for integration tests, or validate counts per module/profile in CI.

### Exercise 5 — DB Startup Failure vs. Assertion Failure

`OrderPersistenceIT` uses `@SpringBootTest` and PostgreSQL Testcontainers. Before JUnit enters the method, Flyway migration fails because the table lacks permission to create an index.

**Question:** should you add `Thread.sleep(30_000)` to fix it? What should you inspect?

**Hint:** this is a migration/config failure, not proof the DB needed more startup time. Read context startup exceptions, JDBC URLs, user permissions, migration logs, and container logs. Fix the root cause before re-running.

## 17. Checklist for Adopting Failsafe in Projects and CI

- [ ] `*Test` and `*IT` naming conventions are explicit with no duplicate runs or dropped classes.
- [ ] POM uses Surefire/Failsafe versions compatible with JUnit 5.
- [ ] Failsafe execution binds both `integration-test` and `verify` goals.
- [ ] CI runs through `verify` rather than stopping at `integration-test`.
- [ ] Out-of-JVM setup and teardown bind cleanly to `pre-integration-test` and `post-integration-test`.
- [ ] Cleanup fallback exists if CI cancels or setup fails.
- [ ] Testcontainers/DB/broker readiness and migrations/topics/stub mappings are valid.
- [ ] Spring context and container lifecycles stay compatible when caching contexts across classes.
- [ ] Fixtures use isolated IDs/correlation keys and never rely on another test's data.
- [ ] Transactions, commits/rollbacks, and cleanup match integration test goals.
- [ ] Async messaging tests await business state with bounded deadlines.
- [ ] Debug `-Dit.test` commands and JUnit selectors/filters work accurately.
- [ ] Surefire and Failsafe reports are archived in CI, alongside container logs on failure.
- [ ] Modules requiring ITs cannot pass falsely with `0 tests`.
- [ ] Skip flags are used intentionally and never reported by dashboards as passed.
- [ ] Critical schema, transaction, and messaging integration tests are gated before merge per policy.

## 18. Summary

**Maven Surefire** typically runs tests in the `test` phase. **Maven Failsafe** runs integration tests in `integration-test`, records results so Maven can proceed through `post-integration-test`, and **renders the pass/fail verdict in `verify`**.

Organizing reliable JUnit/Spring/Testcontainers integration tests coordinates three layers: Maven orchestrates the lifecycle, Failsafe discovers/executes/verifies tests, and JUnit/Spring/Testcontainers manage environments and data at the proper boundaries. Use `mvn verify` in CI, inspect reports to prove tests ran, and isolate fixtures, transactions, and asynchronous state.

**A green build only has value when required integration tests ran, Failsafe verified their outcomes, and test resources followed clean lifecycles.**
