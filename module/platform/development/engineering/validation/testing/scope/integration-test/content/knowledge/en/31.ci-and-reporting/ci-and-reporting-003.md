# Separating Fast Checks from Full Infrastructure Suites

## Learning Objectives

A pull request modifies order-placement logic. The current pipeline runs a single test suite: Spring Boot starts the entire context, PostgreSQL and Kafka Testcontainers boot, migrations execute, and tests seed data, publish messages, and wait for consumers. This suite is valuable because it verifies real interactions, yet it takes several minutes. When a simple assertion fails, developers must wait for the entire infrastructure stack to start just to find out. The team tries to cut runtime by dropping Testcontainers and mocking every repository; the pipeline speeds up, but a SQL migration bug and a Kafka serialization error slip into production.

A sound organization **splits verification into layers with clear purposes**: fast checks for early feedback, focused integration tests for specific boundaries to verify, and a full infrastructure suite for flows involving multiple real dependencies. Every layer has value; what matters is knowing **what each layer proves, when it runs, and what decisions its results inform**.

The lesson **Separating Fast Checks from Full Infrastructure Suites** belongs to the **CI and Reporting** chapter of the `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` module. The module teaches how to design integration tests that verify real interactions across APIs, services, databases, messaging, and external dependencies, practicing JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to keep CI suites stable.

After this lesson, you will be able to:

1. Split suites into fast checks, dependency-focused integration tests, and full-stack/system tests without losing coverage on critical boundaries.
2. Use JUnit 5 tags, Gradle source sets/tasks, or Maven profiles to execute the right test group.
3. Organize pipelines around feedback cost, change risk, dependency readiness, and merge/release authority.
4. Apply Spring TestContext, PostgreSQL/Kafka Testcontainers, WireMock, and fixtures/transactions at the right tier.
5. Isolate test data, containers, consumer groups, ports, clocks, and background jobs during parallel execution.
6. Optimize build caches, dependency caches, context reuse, and container lifecycles without reusing contaminating state.
7. Emit JUnit XML, application/container logs, and failure evidence with correlation IDs while protecting secrets and PII.
8. Manage flaky tests through root-cause investigation, time-bounded quarantine, and transparent rerun policies.
9. Define PR gates, merge gates, nightly suites, and pre-release gates based on real risk.
10. Design CI reports that tell developers **which test failed, which tier failed, which dependency errored, and where the evidence is**.

## 1. Why shouldn't every test be lumped into a single task?

A small test verifying an enum mapper runs in milliseconds. A test verifying an API writing to PostgreSQL needs a Spring context, datasource, and migrations. A test verifying outbox → Kafka → consumer projection requires a real broker, producer, listener, DB, and message wait. When everything sits in one task, every change pays the highest cost.

Conversely, mocking everything makes the suite fast but blinds it to integration bugs. Split tests according to the **real dependencies they must verify**.

| Group | Goal | Dependencies | Expected feedback | Where it runs |
| --- | --- | --- | --- | --- |
| Fast/unit | Pure logic, validation, mapping, policies | No infrastructure | Very fast | Every save/PR |
| Framework slice | Narrowly scoped MVC, JSON, validation, security wiring | Partial Spring, boundaries may be mocked | Fast | Every PR |
| Focused integration | API/service ↔ PostgreSQL or HTTP adapter | One real dependency | Moderate | Every relevant PR |
| Full integration | Multiple real dependencies collaborating | PostgreSQL, Kafka, HTTP fake, storage | Slower | PR critical path/nightly |
| System/E2E | Flows across multiple deployable services | Integrated environment | Slow, resource-heavy | Pre-release/nightly |
| Performance/reliability | Latency, throughput, soak, failover | Controlled measurement environment | Expensive | Scheduled/release gate |

**No single absolute duration fits every repository.** Measure p50/p95 runtimes and startup costs for each group in your project. A 40-second suite might be the fast lane in a large monorepo; a 5-minute suite can be a reasonable integration gate if it guards critical release risks.

## 2. Each tier answers a different kind of question

### Fast checks

- Does the fee calculation function handle boundary cases?
- Does the retry policy produce the right attempt count and backoff?
- Does the mapper preserve all fields?
- Does the state machine forbid transitioning from `CANCELLED` to `SUCCEEDED`?
- Does validation return the expected error codes?

### Focused integration

- Does the repository execute valid SQL against PostgreSQL?
- Does the transaction roll back when the service throws an exception?
- Does Spring MVC convert requests/responses accurately with converters and security filters?
- Does the HTTP client send the right headers and handle responses/timeouts properly?

### Full infrastructure

- Does the outbox relay publish after DB commit?
- Does the Kafka consumer process the event and update the projection?
- Are retries/redeliveries idempotent?
- Do background workers and schedulers coordinate cleanly with DB/HTTP/storage?
- Does an unavailable dependency expose connection, thread, or resource leaks?

### System/E2E

- Can deployed services with real configurations communicate?
- Are auth, routing, secrets, DNS, and schema/version compatibility valid?
- Does a complete user workflow function in a production-like environment?

No tier should claim to answer another tier's questions. A unit test mocking a repository does not prove SQL runs on PostgreSQL. A PostgreSQL + service test does not prove a separate deployable's Kafka consumer is configured properly. E2E does not replace hundreds of fast-feedback unit tests.

## 3. Select tiers by risk, not by test class name

A test with `IntegrationTest` in its name does not necessarily require full infrastructure. Conversely, `OrderServiceTest` might be booting Spring and PostgreSQL. Classify by **behavior to verify and mandatory dependencies**.

| Change | Fast checks | Focused integration | Full infrastructure |
| --- | --- | --- | --- |
| Pricing formula | Unit policy tests | — | — |
| SQL query/index/migration | Mapping/validation unit | PostgreSQL repository + migration | If query affects consumers/workflows |
| Transaction boundary | Unit service logic | PostgreSQL rollback/commit | If outbox/events are involved |
| HTTP controller DTO | MVC slice | `RANDOM_PORT` if real transport/filters need testing | If calling real downstream |
| HTTP client config | Request builder unit | WireMock/MockWebServer | If dependency chain is complex |
| Kafka schema/mapper | Serialization unit | Broker Testcontainers | Consumer + DB + outbox |
| Retry/lease logic | Clock/state-machine unit | DB claim/reclaim | Scheduler + workers + broker |
| Auth filter | Policy unit | Spring Security/MVC slice | Deployed identity provider if needed |
| CI/build config | Static/build validation | Test task selection smoke | Full workflow pipeline |
| Container image/config | Config/unit checks | Start app + DB | Deployable multi-service smoke |

**Pragmatic rule:** run the cheapest test sufficient to prove the modified code, while keeping integration tests for fragile boundaries. When changes touch migrations, transactions, message contracts, or client configs, escalate the verification tier accordingly.

## 4. Test pyramid and test boundaries

~~~mermaid
flowchart TD
    A["Fast checks<br/>Unit, pure policy, mapper"] --> B["Framework slices<br/>MVC, JSON, validation, security"]
    B --> C["Focused integration<br/>PostgreSQL, HTTP adapter"]
    C --> D["Full infrastructure<br/>DB + Kafka + workers + storage"]
    D --> E["System / E2E / Performance<br/>Deployed environment"]
~~~

The pyramid illustrates volume and cost trends, not a mandatory quota. A complex domain may need many integration tests; the goal is simply to avoid forcing every change to boot all dependencies just to catch simple logic errors.

### A good boundary test

A repository integration test should use real PostgreSQL, real migrations, and real queries, without needing Kafka if the repository does not publish events. A Kafka consumer integration test needs a real broker and real DB if the consumer writes to the DB, without booting the entire HTTP API when not testing controllers. Choose the **smallest realistic boundary** to sharpen failure localization.

### When is mocking appropriate?

- External dependencies are not the subject under test and lack a suitable local/container contract.
- Forcing rare branches: timeouts, 503s, malformed responses, duplicate messages.
- Unit/slice tests isolating pure policies.
- Provider sandboxes that are too slow, unstable, or unsuitable for CI.

Mocks must not replace the database when the goal is checking SQL, locking, transaction semantics, or migrations. WireMock does not prove full compatibility with a production HTTP provider; it proves the adapter sends and handles the simulated contract properly.

## 5. Naming and tagging with JUnit 5 by capability

Tags let you select test groups independently of class names. Example:

~~~java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

class RetryPolicyTest {
    @Test
    @Tag("fast")
    void computesBoundedBackoff() {
        // Pure policy; no Spring context or container.
    }
}
~~~

~~~java
import org.junit.jupiter.api.Tag;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
@Tag("integration")
class PostgresOrderRepositoryIT {
    // PostgreSQL Testcontainers + Spring Data/JDBC.
}
~~~

~~~java
import org.junit.jupiter.api.Tag;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
@Tag("full-infra")
class OutboxKafkaWorkflowIT {
    // PostgreSQL + Kafka + application workers.
}
~~~

Tags can be combined:

- `fast`: pure logic, no external infrastructure.
- `slice`: Spring MVC/Jackson/security slice.
- `postgres`: requires PostgreSQL.
- `http`: requires an HTTP fake/server.
- `messaging`: requires Kafka/RabbitMQ/broker.
- `full-infra`: multiple real dependencies collaborating.
- `slow`: time/resource-heavy, needs a separate schedule.
- `quarantined`: temporarily excluded from blocking gates, must carry owner/expiry.

**Do not tag tests based on wishful runtime speed.** A test with `@SpringBootTest` and Testcontainers must not be tagged `fast` simply because the test method is short. A test can carry both `integration` and `postgres` so selectors carry clear semantics.

### Tag inheritance and composed annotations

JUnit 5 tags can be placed at the class or method level; method-level tags supplement class selectors. You can create composed annotations like `@PostgresIntegrationTest` combining `@Tag("integration")`, `@Tag("postgres")`, and Spring configuration to avoid inconsistent annotation copying. Verify exact JUnit Platform version behavior and project conventions.

## 6. Gradle: separate source sets and tasks for integration tests

A Gradle Kotlin DSL setup often uses a dedicated `src/integrationTest/java` source set and `integrationTest` task. The example below is a **template** to adapt to your Gradle/Spring Boot versions, dependency catalog, and active plugins:

~~~kotlin
plugins {
    java
    id("org.springframework.boot") version "3.3.0"
    id("io.spring.dependency-management") version "1.1.6"
}

val integrationTestSourceSet = sourceSets.create("integrationTest") {
    java.srcDir("src/integrationTest/java")
    resources.srcDir("src/integrationTest/resources")

    compileClasspath += sourceSets.main.get().output
    runtimeClasspath += output + compileClasspath
}

configurations[integrationTestSourceSet.implementationConfigurationName]
    .extendsFrom(configurations.testImplementation.get())

configurations[integrationTestSourceSet.runtimeOnlyConfigurationName]
    .extendsFrom(configurations.testRuntimeOnly.get())

dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")

    add(
        integrationTestSourceSet.implementationConfigurationName,
        "org.springframework.boot:spring-boot-starter-test"
    )
    add(
        integrationTestSourceSet.implementationConfigurationName,
        "org.testcontainers:junit-jupiter"
    )
    add(
        integrationTestSourceSet.implementationConfigurationName,
        "org.testcontainers:postgresql"
    )
}

val integrationTest = tasks.register<Test>("integrationTest") {
    description = "Runs tests requiring real integration infrastructure."
    group = "verification"

    testClassesDirs = integrationTestSourceSet.output.classesDirs
    classpath = integrationTestSourceSet.runtimeClasspath

    useJUnitPlatform {
        excludeTags("fast", "slice")
    }

    shouldRunAfter(tasks.test)
}

tasks.check {
    dependsOn(integrationTest)
}
~~~

This is an illustrative configuration and may need adjustments to avoid duplicate dependency declarations and to align annotation processors, test fixtures, JaCoCo, the Spring Boot plugin, and configuration inheritance with build conventions. An internal convention plugin can be used instead of copying the block into every module.

### Why a separate source set helps

- Fast tests and integration tests can use different JVM/system property settings.
- Integration tests get dedicated Testcontainers/WireMock dependencies.
- They can be invoked independently from IDE, CLI, or CI.
- Reports and timeouts can be configured per task.
- A developer running `test` will not accidentally start Docker if the `test` task contains only fast/slice tests.

### Running commands

~~~bash
./gradlew test
./gradlew integrationTest
./gradlew check
~~~

`test` is the fast/slice task by convention; `integrationTest` is the infrastructure task. `check` can include both if required by merge gates. Do not assume every build must run full infra: decide that at the CI stage and branch-protection level.

## 7. Gradle with tags only when avoiding separate source sets

A lighter option keeps tests in `src/test/java` and selects via JUnit tags:

~~~kotlin
tasks.test {
    useJUnitPlatform {
        includeTags("fast", "slice")
    }
}

tasks.register<Test>("integrationTest") {
    useJUnitPlatform {
        includeTags("integration", "postgres", "http", "messaging")
    }
}
~~~

Note that JUnit tag expressions have OR/AND semantics depending on include/exclude configuration; a test carrying both `integration` and `postgres` can match an OR selector. To run tests carrying both `integration` **and** `postgres`, use an explicit expression like `includeTags("integration & postgres")` per your Gradle/API version, or follow a dedicated convention.

**Avoid ambiguous task selectors:** if a full-infra test shares the `integration` tag with a Postgres-only test, the integration task accidentally pulls in the entire Kafka suite. Tags must reflect capabilities, and task expressions must be verified with a smoke selector test.

### When to choose source sets vs. tags?

| Approach | Best suited when | Limitations |
| --- | --- | --- |
| Separate source set | Dependencies, configuration, or lifecycles differ | Longer build setup |
| JUnit tags | Flexible grouping within one source set | Easy to mis-select if tag conventions are weak |
| Both | Large repos with multiple infra groups | Requires shared documentation and conventions |

## 8. Maven: separating Failsafe for the integration-test lifecycle

In Maven, the common pattern runs unit/fast tests via Surefire and integration tests via Failsafe in the `integration-test`/`verify` phases. Abbreviated example:

~~~xml
<properties>
  <maven.compiler.release>17</maven.compiler.release>
  <junit.version>5.10.2</junit.version>
</properties>

<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-surefire-plugin</artifactId>
      <version>3.2.5</version>
      <configuration>
        <excludedGroups>integration,full-infra</excludedGroups>
      </configuration>
    </plugin>

    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-failsafe-plugin</artifactId>
      <version>3.2.5</version>
      <executions>
        <execution>
          <goals>
            <goal>integration-test</goal>
            <goal>verify</goal>
          </goals>
          <configuration>
            <groups>integration</groups>
          </configuration>
        </execution>
      </executions>
    </plugin>
  </plugins>
</build>
~~~

Failsafe's default filename patterns match `IT*`, `*IT`, or `*ITCase`; configure includes/excludes to match your naming conventions. `mvn test` usually runs only Surefire; `mvn verify` runs through the `integration-test` and `verify` phases. Verify tag expressions, profile activations, and plugin versions in the actual project.

**Never run both Surefire and Failsafe on the same test class** due to overlapping includes. Clear separation prevents double execution and duplicated reports.

## 9. What belongs in the fast lane?

A good fast lane catches common mistakes before spinning up infrastructure:

- Pure Java unit tests for validation, state transitions, mapping, retry/backoff, and business rules.
- Serialization tests for JSON/Avro/Protobuf using schema fixtures.
- Controller/service tests with mocks at boundaries when the goal is not testing transport or SQL.
- Spring MVC slices such as `@WebMvcTest` for routing, validation, error mapping, and security filters in scope.
- Static checks, compilation, formatting/linting, and dependency checks per policy.
- Config/property parsing and pure application wiring tests that need no containers.

### Fast lane does not mean mocking everything

If code relies on Spring validation or security converters, a small-context Spring slice test is more realistic than manually mocking the framework. When a SQL query is important, keep a dedicated PostgreSQL integration test. The fast lane should be **cheap and valuable**, not "everything faked."

### Feedback goals

- Fail quickly on compilation or test policy violations.
- Clearly report class/method and assertion.
- Have zero dependence on Docker or external network services.
- Avoid sleeps, remote APIs, or shared data.
- Run offline on laptops once dependencies are cached (depending on the build).

## 10. Focused integration: one real boundary at a time

Sample suites:

| Suite | Real stack | Not needed |
| --- | --- | --- |
| Repository/migration | Spring JDBC/JPA + PostgreSQL Testcontainers | Kafka, HTTP API |
| REST adapter | RestClient/WebClient + WireMock | PostgreSQL if unrelated |
| MVC/security | Spring MVC/security slice | Kafka broker |
| Kafka serializer | Serializer + schema contract | Full API/database |
| Consumer persistence | Kafka Testcontainers + PostgreSQL | External partner HTTP if unrelated |
| Storage adapter | MinIO/Testcontainers or emulator | Broker if not publishing events |

A focused integration test typically offers strong failure localization: if a repository test fails, the bug is likely in SQL, migrations, or mapping; if a full workflow fails, multiple dependencies must be inspected.

### Keep a handful of end-to-end integration tests

Splitting tests must not lose coverage of critical paths. Maintain a curated set of tests verifying critical paths from API to DB/outbox/consumer—just enough to prove wiring and transaction boundaries. These usually run in the full-infra stage.

## 11. Test selection must have a safe fallback

Path-based selection helps, yet can miss tests when shared DTOs, migrations, transaction utilities, or module dependencies affect distant code. File renames, generated code, or build-config edits can also confuse selectors.

Selection rules:

1. Changes within a clear boundary: run the corresponding suite.
2. Changes to shared infrastructure: run a broader scope.
3. Impact cannot be determined: run the full integration suite.
4. Nightly/pre-release still runs the full matrix to audit mapping accuracy.
5. Explicitly record skipped suites and reasons in the CI summary.

**Fail open on coverage:** when uncertain, run more tests. Never allow a broken selector or missing metadata to silently bypass required integration gates.

## 12. Reports: JUnit XML and HTML do not replace each other

Pipelines should output both machine-readable and human-readable reports:

| Report | Consumer | Content |
| --- | --- | --- |
| JUnit XML | CI test publisher, branch checks | Test cases, pass/fail, duration, failure/stack |
| Gradle HTML report | Developers/reviewers | Navigation across suites, classes, methods, output |
| Coverage report | Reviewers/quality gates | Module/branch coverage |
| Structured evidence JSON | Diagnostics automation | IDs, dependency observations, truncated flags |
| Application/container log excerpts | Investigators | Context around failure |
| Build scan (if permitted) | Build engineering | Task graph, cache, duration, environment |

Generate JUnit XML separately per task and shard to prevent overwrites. Gradle places reports under `build/test-results/<task>` and `build/reports/tests/<task>` by default; verify actual paths after customizing the build. CI must publish reports even when test tasks fail.

Failure output should include test class/method, expected/actual, root cause, SQLSTATE/HTTP status, `correlationId`/`operationId`/`jobId`/`eventId`, dependency/container identity, retry/timeout state, artifact paths, and cleanup/quiescence status. Avoid dumping full logs to the terminal; a concise summary paired with structured artifacts is much easier to triage.

## 13. Collecting application and container logs in CI

Spring Boot application logs typically write to the test process's stdout/stderr. They can be captured by the CI runner, `OutputCaptureExtension` for logging tests, a Logback test appender for structured fields, or test-only log files if supported by logging config. Put `correlationId`/`testRunId` into MDC and structured fields to filter specific operations.

PostgreSQL/Kafka/MinIO Testcontainers logs are **Docker container output**, not automatically present in application stdout. Capture them on failure via `getLogs()` or `followOutput()` into a bounded collector. If a container stops before the failure collector runs, logs may become inaccessible; align lifecycles and capture timing accordingly.

Proposed artifact structure:

~~~text
build/
  test-results/
    test/TEST-*.xml
    integrationTest/TEST-*.xml
  reports/tests/
    test/
    integrationTest/
  evidence/
    run-metadata.json
    failures/
      PostgresOrderIT-shouldRollback/
        application.log
        postgres.log
        evidence.json
      OutboxKafkaIT-publishesAfterCommit/
        application.log
        kafka.log
        evidence.json
~~~

This is an **example layout**, not files already created by any worker. Directory names must sanitize test display names, enforce length limits, and prevent path traversal. Per-test folders must not collide during parallel runs or retries.

### Artifact bounds and protection

- Retain JUnit XML/summaries for every run per CI policy.
- Retain fuller container/application logs on failure; on pass, minimal metadata may suffice.
- Enforce bounded tails, byte caps, retention windows, and clear access permissions.
- Redact tokens, passwords, connection strings, PII, and sensitive payloads before publishing.
- Never upload `.env`, private keys, Docker auth configs, or raw secrets.
- Mark logs as truncated if the collector trims output; never present an excerpt as the complete log.

## 14. Sample CI YAML: fast lane first, integration afterward

GitHub Actions example on a Linux runner. The project must have `test`, `postgresIntegrationTest`, and `fullInfraIntegrationTest` Gradle tasks configured by convention. If the build uses different task names, substitute the repository's actual tasks.

~~~yaml
name: validation-tests

on:
  pull_request:
  push:
    branches: [ main ]

permissions:
  contents: read

jobs:
  fast:
    name: fast-tests
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"
      - uses: gradle/actions/setup-gradle@v4
      - name: Compile and fast tests
        run: ./gradlew --no-daemon test
      - name: Publish fast reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: fast-test-reports
          path: |
            **/build/test-results/test/**
            **/build/reports/tests/test/**
          if-no-files-found: warn
          retention-days: 7

  postgres-integration:
    name: postgres-integration
    runs-on: ubuntu-latest
    needs: fast
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"
      - uses: gradle/actions/setup-gradle@v4
      - name: PostgreSQL integration tests
        run: ./gradlew --no-daemon postgresIntegrationTest
      - name: Publish PostgreSQL reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: postgres-integration-reports
          path: |
            **/build/test-results/postgresIntegrationTest/**
            **/build/reports/tests/postgresIntegrationTest/**
            **/build/evidence/**
          if-no-files-found: warn
          retention-days: 7

  full-infrastructure:
    name: full-infra-critical
    runs-on: ubuntu-latest
    needs: postgres-integration
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"
      - uses: gradle/actions/setup-gradle@v4
      - name: Full infrastructure tests
        run: ./gradlew --no-daemon fullInfraIntegrationTest
      - name: Publish full infrastructure reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: full-infra-reports
          path: |
            **/build/test-results/fullInfraIntegrationTest/**
            **/build/reports/tests/fullInfraIntegrationTest/**
            **/build/evidence/**
          if-no-files-found: warn
          retention-days: 14
~~~

Notes:

- GitHub-hosted Ubuntu runners usually have Docker ready for Testcontainers; self-hosted runners need proper Docker daemon, permissions, and networking.
- Testcontainers boots dependencies automatically, so `services:` entries for PostgreSQL/Kafka are unnecessary unless tests intentionally rely on pre-provisioned service containers.
- `needs` establishes fail-fast ordering. To run focused suites in parallel, remove job dependencies while keeping required checks clear.
- Action/Java versions must follow repository policy; example versions do not dictate project upgrades.
- Upload paths must match actual task/report directories; if a task fails before creating reports, use `if-no-files-found: warn`.
- This workflow is a **reference sample**, not to be written directly into a repository for this lesson.

## 15. Docker and Testcontainers on CI runners

Testcontainers requires a Docker-compatible runtime. Before running full suites, verify the Docker daemon is ready, the runner has socket permissions, images pull cleanly from registries/mirrors, DNS/networking and dynamic port mappings work, disk space is sufficient, and container memory/CPU budgets fit. Pin image versions or digests; avoid `latest`, which causes unexpected test shifts.

Use Testcontainers wait strategies and service health checks; never write `sleep 30` in a pipeline step hoping the broker is ready. Readiness must verify the service accepts connections/health probes, not just that the container process is running.

When PostgreSQL and Kafka run together, JVM + Docker daemon + containers demand significant RAM. Small runners cause slowdowns or OOMs. Split heavy suites, cap forks/parallelism, and inspect container exit codes/memory instead of raising test timeouts indefinitely. If Ryuk/resource reaper is disabled by policy, the test harness must clean up resources explicitly.

## 16. Build cache and dependency cache: speed up without caching test state

Gradle build caches and dependency caches reduce compilation and download overhead:

- Cache dependency artifacts and transforms using trusted actions/tooling.
- Use build caching for **cacheable** and deterministic task outputs.
- Do not cache `build/test-results` or failure artifacts across runs as if they represent current results.
- Do not cache PostgreSQL data directories, Kafka logs/offsets, or object storage state across CI jobs.
- Include the Gradle wrapper, JDK, dependency lockfiles, and relevant configurations in cache keys.
- Never share a writable Gradle user home across untrusted jobs.
- Never store secrets or tokens in cache artifacts.

Integration tests depending on external runtime services must not be skipped by the build cache as though stale results replace fresh verification. Compiled/test classes may be cached, but tests must run per gate policy. Image caching speeds up pulls without caching container state; ephemeral CI runners must not rely on cached images as an unverified prerequisite.

## 17. Full infrastructure suite: when do you need multiple real dependencies?

A full integration suite verifies components interacting across an entire workflow:

- Spring Boot API boots with the integration profile.
- PostgreSQL Testcontainers runs real migrations and transactions.
- Kafka/RabbitMQ container receives messages and real consumers process them.
- HTTP partners are simulated via WireMock/MockWebServer to test faults, timeouts, and contracts.
- Object storage such as MinIO is included when file upload/download is a tested boundary.
- Executors, `@Async`, and schedulers are intentionally enabled or disabled per test class.
- Assertions check HTTP, committed DB state, outbox/inbox, messages, outputs, and resource cleanup.

### Not every test needs the whole stack

An order workflow may need PostgreSQL + Kafka without MinIO. An export workflow may need PostgreSQL + object storage without a broker. Full infrastructure means **the set of real dependencies matching the workflow**, not starting every container in the module for every test.

### When the full suite is needed

- Changes to outbox transactions/relays or consumer idempotency.
- Changes to schema/event contracts and producer-consumer compatibility.
- Changes to async job lifecycles, leases, cancellation, retries, or scheduler wiring.
- Changes across multiple service adapters with interdependent ordering or side effects.
- Changes to profile/bean lifecycle configurations affecting multiple integration boundaries.
- Incidents showing bugs that surface only when multiple dependencies interact together.

## 18. Testcontainers: real containers with clear lifecycles

A PostgreSQL integration test:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.test.context.TestPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@SpringBootTest
@Testcontainers
@TestPropertySource(properties = {
    "app.jobs.scheduler.enabled=false"
})
class PostgresOrderIT {

    @Container
    @ServiceConnection
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    // Inject JdbcTemplate/Repository and test migrations.
}
~~~

`@ServiceConnection` is available in Spring Boot 3.1+; in other versions, use `@DynamicPropertySource` to register the JDBC URL, username, and password. Pin image tags or digests per dependency policy, avoiding `latest`, which changes daily. Container images must be pullable in CI with mirrors/caches if network access is restricted.

### Kafka Testcontainers

Use the Kafka container/module matching your Testcontainers version; an example using modern APIs:

~~~java
import org.testcontainers.kafka.KafkaContainer;
import org.testcontainers.utility.DockerImageName;

static final KafkaContainer kafka =
    new KafkaContainer(
        DockerImageName.parse("apache/kafka-native:3.8.0"));
~~~

APIs, packages, and images vary across Testcontainers versions and chosen Kafka images. Some projects use `org.testcontainers.containers.KafkaContainer` or Confluent images; follow pinned project versions instead of copying imports blindly. What matters is a **real** broker with producers/consumers using the container-provided bootstrap server.

### Container lifecycle and Spring context cache

The Testcontainers JUnit extension manages containers via lifecycle annotations. Static `@Container` fields typically live at class scope; instance fields live at method scope. However, Spring TestContext caches `ApplicationContext` instances whose beans hold datasource/client connections pointing to those containers. Never stop a container while a cached context remains alive and subsequent tests use its client.

Options:

- Align container and context lifecycles at class scope.
- Share a suite-wide container with a clear owner, closing Spring contexts before stopping the container.
- Use `@DirtiesContext` selectively when a class intentionally alters lifecycles.
- Use reusable containers in local developer workflows if policy allows; CI must not reuse state across jobs by default.

**Reusable containers are not a test-data cache.** Even when containers live longer, tests must still generate unique IDs, clean up, and keep schemas/states independent.

## 19. Spring TestContext: reuse contexts to save startup time

Spring TestContext caches `ApplicationContext` instances keyed by configuration. Reuse reduces startup overhead, yet introduces risks:

- Singleton beans holding mutable `Clock`, fault gates, metrics probes, or HTTP mocks.
- Schedulers or consumers continuing to run between test methods.
- Test A closing a shared datasource/executor, leaving Test B with a broken cached context.
- `@MockBean`/`@MockitoBean`, profiles, and properties varying cache keys and triggering repeated context startups.
- A test class changing an external server lifecycle while the cached context still points to the old URL.

### Organizational rules

1. Reuse contexts when bean lifecycles are stable and tests clean up fixtures by ID.
2. Avoid mutating global singleton configs inside test methods when per-test boundaries can be injected.
3. Reset test-owned state in `@BeforeEach`/`@AfterEach` and await worker quiescence.
4. Use `@DirtiesContext` only when the context is genuinely altered or unrecoverable resources are closed.
5. Close Spring-managed `DataSource`/executors at context lifecycle boundaries, not per method.
6. Measure actual context startup counts and durations to spot cache-miss costs.

### Separate contexts by configuration group

A class testing the real scheduler may require `app.jobs.scheduler.enabled=true`, while most integration tests require `false`. Do not mutate properties at runtime on a singleton context. Define a **dedicated context configuration** for scheduler wiring tests; keep the total number of contexts small and deliberate.

## 20. Transactions and fixtures: don't let the test tier hide commit boundaries

In DB-backed async processing, test fixtures must commit before another worker reads them. A `@Transactional` test method typically rolls back at the end; background workers on other threads do not automatically join the test transaction.

~~~java
// Pattern: seed committed fixture via JdbcTemplate/repository
// outside a test-managed outer transaction.
UUID jobId = UUID.randomUUID();

jdbc.update("""
    INSERT INTO jobs(job_id, status)
    VALUES (?, 'READY')
    """, jobId);

// Call API/dispatcher; worker runs in its own transaction.
// Then read committed state using a separate query.
~~~

### When to use @Transactional in integration tests?

- Testing synchronous repository/transaction behavior on the same thread, needing fast rollback without async work.
- Verifying specific isolation/rollback behavior under Spring-managed transactions.
- When both fixture creation and assertions live inside the transaction under test.

### When not to use it

- `RANDOM_PORT` HTTP servers handling requests on separate threads.
- `@Async`, schedulers, Kafka listeners, or executor workers reading committed fixtures.
- Verifying real transaction commits/rollbacks across multiple connections.
- Testing outbox relays/consumers or lock contention.
- Pool metrics tests measuring connection release after requests/workers finish.

Use unique fixture IDs, committed setup transactions, and exact cleanup instead of assumed rollbacks.

## 21. Isolating data across suites and CI workers

Parallel CI lowers wall-clock time but raises the risk of two tests colliding on a row, topic, or key.

| Resource | Isolation mechanism |
| --- | --- |
| PostgreSQL rows | UUID/`testRunId` prefix, exact cleanup |
| Schema/database | Per-job schema or database when strong isolation is needed |
| Kafka topic | Per-run topic or event IDs/group namespace |
| Consumer group | Dedicated group ID per test to avoid observer partition contention |
| WireMock | Dedicated server instance or reset after quiescence |
| MinIO/object store | Dedicated bucket/prefix per run ID |
| HTTP port | Dynamic port; never hardcode shared ports |
| Redis keys | Test-run prefix + TTL cleanup |
| Clock/fault gates | Per-test fixture, no mutable globals |
| Spring context | Reuse only when bean lifecycles/state are safe |
| Test reports | Dedicated output path per task/shard |
| Container logs | Explicit source/container ID and run ID |

### Unique namespace example

~~~java
String namespace =
    "it-" + System.getenv().getOrDefault(
        "CI_RUN_ID", UUID.randomUUID().toString());

String topic = "orders-" + namespace;
String group = "projection-" + namespace;
String objectPrefix = namespace + "/";
~~~

In production-like integration tests, Kafka topic and consumer group names have character and length limits; normalize namespaces rather than inserting raw branch names with special characters. If the broker/container cannot create arbitrary topics dynamically, pre-provision namespaces and clean up via appropriate APIs.

### Bounded parallelism

Do not set Gradle `maxParallelForks` higher than the runner's CPU, RAM, Docker, and PostgreSQL capacity. Starting many Spring contexts and containers simultaneously can make the suite **slower** due to contention. Benchmark throughput across worker counts; cap concurrency per integration task. Tests relying on global mutable state or shared external resources must serialize or lock rather than merely generating unique IDs.

## 22. CI pipeline: fast feedback first, heavy infrastructure later

A PR pipeline typically has these stages:

~~~mermaid
flowchart TD
    A["Checkout + resolve dependencies"] --> B["Compile + static checks"]
    B --> C["Fast unit tests"]
    C --> D["Framework slice tests"]
    D --> E{"Fast lane passed?"}
    E -->|No| X["Fail PR with fast report"]
    E -->|Yes| F["Focused integration: PostgreSQL / HTTP"]
    F --> G{"Boundary tests passed?"}
    G -->|No| Y["Fail PR with dependency evidence"]
    G -->|Yes| H["Full infrastructure critical workflows"]
    H --> I{"Full suite passed?"}
    I -->|No| Z["Fail PR with app + container artifacts"]
    I -->|Yes| J["Merge eligibility"]
~~~

**Not every repository must mirror this identically.** Services with high transaction/outbox risk may require the full-integration critical path as a PR gate. Large repositories may run broader suites nightly as long as PR gates still verify impacted boundaries and merge/release policies accept the residual risk.

### Which stages can run in parallel?

- Compilation and independent static checks can run in parallel.
- Fast unit tests and slice tests can run in parallel if they share no mutable state.
- PostgreSQL repository tests and HTTP adapter tests can run in parallel on adequately sized runners.
- Full DB+Kafka workflow tests may need dedicated workers or namespaces.
- Never parallelize suites sharing the same database, topic, or WireMock instance without isolation.

### Sensible fail-fast

If compilation or fast tests fail, booting a Kafka container is rarely useful. If a focused PostgreSQL migration test fails, another independent test may still run to gather additional evidence, though running an expensive full suite by default makes little sense once the common environment is broken.

## 23. PR gate, merge gate, nightly, and release gate

| Gate | Trigger | Purpose | Required? |
| --- | --- | --- | --- |
| Local pre-commit | Developer action | Format/static/fast subset | By convention |
| PR fast | Every PR/push | Compile, unit, slice | Usually required |
| PR focused integration | Every PR or on boundary changes | Relevant DB/HTTP/message boundary | By risk |
| PR full critical | PRs impacting critical paths | Outbox/consumer/job lifecycle | Required if release risk is high |
| Nightly broad | Scheduled | Full suite, repeated tests, broader matrix | By policy |
| Pre-release | Release candidate | Full infra/system smoke, migration/compatibility | Usually required |
| Performance/soak | Scheduled/release | SLO, saturation, leak accumulation | Separate gate |

### Avoid "nightly only" for critical tests

If a broken migration can break every deployment, it should not be discovered hours post-merge in a nightly run. Keep at least one PostgreSQL migration/critical repository integration test in the PR gate. Nightly is for broad combinations, stress, failover, longer-running workflows, and expensive matrices.

### Branch protection and required checks

Check names should remain stable and reflect stages, e.g., `fast-tests`, `postgres-integration`, `full-infra-critical`. Dynamic job names per branch complicate branch protection and risk allowing merges when key checks never ran. When using path filters, required checks should always emit an explicit status (skipped/neutral policy or an aggregator job) to avoid "missing check" hangs or accidental bypasses.

## 24. Selecting tests by change scope (test impact analysis)

PR times can be reduced by mapping code areas to suites:

| Change | Minimum suite to select |
| --- | --- |
| `pricing/` | Fast pricing tests; order pricing integration if persistence affected |
| `repository/` or SQL migration | PostgreSQL integration |
| `api/` DTO/controller | MVC slice; `RANDOM_PORT` if filters/HTTP transport changed |
| `http-client/` | WireMock adapter integration |
| `messaging/` event schema | Serialization/contract + Kafka integration |
| `consumer/` | Kafka + DB consumer integration |
| `jobs/`, `scheduler/` | Job state/Clock tests + DB/worker wiring |
| `security/` | Policy unit + Spring Security integration |
| `build.gradle.kts`/CI config | Build task selection + workflow smoke |
| Shared domain/transaction layer | Broad integration suite |
| Unknown dependency impact | Run broader suite |

### Dependency graphs matter more than path strings

A change to a shared transaction utility can impact repositories, consumers, and jobs even if the path sits in `common/`. Test impact analysis needs a dependency graph/module ownership model or reviewed manual declarations. Never use overly naive path filters to skip critical tests.

### Full suites still run periodically

Impact selection optimizes feedback without permanently abandoning coverage. Run broad suites nightly/pre-release to catch mapping gaps in the dependency graph or unexpected cross-module impacts.

## 25. Sharding and parallel execution

For large suites, test classes can be split into shards:

- Shard A: PostgreSQL repositories/migrations.
- Shard B: HTTP adapters/MVC.
- Shard C: Kafka consumers/outbox.
- Shard D: async jobs/schedulers/storage.

Each shard requires deterministic test selection, isolated data/container/topic namespaces if sharing infra, isolated JUnit XML outputs, separate log artifact paths, resource caps, and an aggregator compiling the summary. The aggregator must fail if a required shard is missing per policy.

### When does parallelism hurt?

If each shard boots its own Spring context + PostgreSQL + Kafka container, startup overhead and memory pressure can outweigh speedups. Measure total wall-clock and compute costs rather than looking at a single fast shard. Multiple tests can share a container using isolated namespaces if isolation is solid and lifecycles are clear.

`maxParallelForks`, `forkEvery`, and `org.gradle.parallel` affect tasks and test worker processes differently. Set `maxParallelForks` specifically on the integration task, starting low (e.g., 1–2) and benchmarking. Never increase forks, containers, and job concurrency simultaneously without measuring CPU, RAM, and DB connections.

## 26. Flaky tests: classify, don't just rerun

A test that fails once and passes on rerun is a **signal**, not evidence to ignore.

| Type | Example | Action |
| --- | --- | --- |
| Timing/race | Short sleep, unbounded await | Use events/latches/Awaitility, fix synchronization |
| Isolation | Shared IDs/topic/clock | Dedicated namespaces, exact cleanup |
| Lifecycle | Context closing datasource early | Fix owner/lifecycle |
| Environment | Docker disk/RAM/network | Collect runner/container diagnostics |
| External instability | Flaky remote sandbox | Use controlled fakes or sandbox contract stage |
| Bad test assertion | Assuming unguaranteed ordering | Align assertion with contract semantics |
| Product defect | Real race/timeout | Fix the application, do not quarantine |
| Data/migration | Stale schema state | Deterministic migrations and fixtures |

### Rerun policy

- Allow **one diagnostic rerun** to gather evidence, without letting a passing rerun turn the initial failure green.
- If CI retries automatically, report `flaky/retried` explicitly and preserve original failures and artifacts.
- Never retry indefinitely until green.
- Quarantined tests must have an owner, issue, deadline/expiry, and reason; never leave critical suites permanently skipped.
- If a flaky test touches security, transaction integrity, data loss, or idempotency, treat it as a high-priority risk.
- Track flaky rates per suite and commit, not only overall pass rates.

**Never use reruns to mask real bugs.** A deadlock or duplicate event may surface only under rare interleavings; a passing rerun does not mean the race disappeared.

## 27. Timeouts and diagnostics per layer

| Timeout | Configured where | What to report on expiry |
| --- | --- | --- |
| Test method watchdog | JUnit/Gradle | Test class/method, thread dump |
| Awaitility condition | Test code | Last observed DB/job state |
| Hikari acquisition | DataSource | Pool active/idle/waiting |
| SQL lock/query | PostgreSQL/driver | SQLSTATE, blocking PIDs, transactions |
| HTTP connect/read | HTTP client | Target category, attempt, timeout type |
| Kafka processing | Consumer/retry config | Group, partition, offset, attempt |
| Container readiness | Testcontainers | Container logs/exit code |
| Whole CI job | Workflow runner | Stage, command, artifacts |

Test method timeouts do not automatically cancel tasks or roll back transactions on worker threads. Teardown must reject new submissions, release gates, await quiescence, and clean up fixtures only after workers stop writing. If cleanup times out, report the failure and diagnostics rather than wiping state indiscriminately to force a green run.

### Useful failure summary

~~~text
Suite: full-infra-critical
Test: OutboxKafkaIT.publishesAfterCommit
Result: FAILED
Failure stage: consumer projection
Correlation: <sanitized-correlation-id>
Operation: <test-operation-id>
PostgreSQL: committed outbox row = 1
Kafka: producer ACK observed; consumer attempt = 2
Projection: not visible before deadline
Hikari: active=0, waiting=0 after teardown
Artifacts: application.log, postgres.log, kafka.log, evidence.json
~~~

Values are illustrative. Reports must distinguish **observed**, **not observed**, and **unknown**; a producer ACK does not prove the consumer committed the projection. Never include credentials or sensitive payloads in summaries.

## 28. Test reports must identify the failing tier and dependency

An aggregate dashboard stating only "Integration tests: 1 failed" is insufficient. Group by stage:

- Fast checks: compile, unit, framework slices.
- Focused integration: PostgreSQL, HTTP, security, storage.
- Full infrastructure: DB + broker + worker + downstream.
- System/performance: environment, deployment, load profile.

Each group reports total tests, passed/failed/skipped, duration, flaky/retried, task name, and artifact links. Keep **skip reasons** explicit; skipping via path filter differs from skipping due to quarantine or a missing dependency.

The aggregator job must wait for all required shards, fail if a required shard fails to run or lacks reports, sum test counts without double-counting retries, link every failure to the exact job/shard artifact, and keep the required check status stable for branch protection.

## 29. CI security: logs, artifacts, and dependency credentials

Full infrastructure suites may use test-only credentials to connect to containers or sandboxes. Controls:

- Use dummy, scoped, short-lived credentials.
- Never log environment variables, JDBC URLs containing passwords, HTTP `Authorization` headers, or broker SASL secrets.
- Never expose CI secrets to forked pull requests unless platform policy explicitly permits it safely.
- Be cautious with untrusted PR code executing inside jobs permitted to publish, deploy, or read secrets.
- Match artifact access/retention to repository sensitivity; never make logs public by default.
- Redact request/response bodies and database values.
- Pin actions/plugins/dependencies per supply-chain policy.
- Apply least-privilege permissions to CI tokens; grant write only when a stage genuinely needs it.
- Never store secrets inside Gradle caches, Docker layers, or Testcontainers image labels.

**Failure evidence is controlled data**, not an unrestricted dump of the runtime environment.

## 30. Local parity: developers can run the exact CI selectors

Developers should be able to invoke the same selectors:

~~~bash
./gradlew test
./gradlew postgresIntegrationTest
./gradlew fullInfraIntegrationTest
~~~

Repository documentation should specify the JDK/Gradle version and wrapper, Docker requirements, which tasks need no Docker, which boot PostgreSQL/Kafka/MinIO, how to select a single class/method, profiles/test properties, scheduler defaults, report paths, and how to enable controlled diagnostics.

### Running a single test class

~~~bash
./gradlew postgresIntegrationTest --tests "*PostgresOrderIT"
~~~

With separate tasks/source sets, Gradle `--tests` filters by class/method names within that task. If nothing matches, Gradle may report no tests selected or succeed with empty results depending on configuration; verify the report rather than assuming the command ran the suite.

Parity does not mean every machine achieves identical performance. Local Docker may be faster or slower than CI. The goal is matching test code, selectors, images/configs/fixtures, and semantics—not identical millisecond runtimes.

## 31. Sample Gradle configuration for suite-specific tasks

A build can register specialized tasks:

~~~kotlin
tasks.register<Test>("postgresIntegrationTest") {
    description = "Runs PostgreSQL-backed integration tests."
    group = "verification"

    testClassesDirs = integrationTestSourceSet.output.classesDirs
    classpath = integrationTestSourceSet.runtimeClasspath

    useJUnitPlatform {
        includeTags("integration & postgres")
    }

    maxParallelForks = 1
    shouldRunAfter(tasks.test)
}

tasks.register<Test>("fullInfraIntegrationTest") {
    description = "Runs workflows requiring multiple real dependencies."
    group = "verification"

    testClassesDirs = integrationTestSourceSet.output.classesDirs
    classpath = integrationTestSourceSet.runtimeClasspath

    useJUnitPlatform {
        includeTags("full-infra")
    }

    maxParallelForks = 1
    shouldRunAfter(tasks.named("postgresIntegrationTest"))
}
~~~

This continues the **source-set template in Section 6**, not a standalone complete configuration. The Gradle/JUnit Platform version must support tag expressions; both tasks read the same compiled classes while applying distinct selectors. If `full-infra` tests also carry the `integration` tag, expressions and task policies must isolate the right groups. Ensure `check` depends on the required merge-policy tasks rather than running only `test` by mistake.

### Verify task selectors with a smoke run

1. Run `./gradlew tasks --all` to verify tasks are registered.
2. Run a representative test class in each tier.
3. Inspect JUnit XML for expected test counts.
4. Confirm the fast task does not start Docker.
5. Confirm integration tasks actually start the intended dependencies.
6. Confirm the full-infra task does not unintentionally re-run the entire fast suite.

## 32. Common CI mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Running every test in one `test` task | Slow feedback, hard to classify | Separate source sets/tags/tasks |
| Mocking every repository | Misses SQL/migration/transaction bugs | PostgreSQL integration tests |
| Running full infra unconditionally on every PR | High cost, long queues | Fast lane + focused + critical full |
| Running full suite only nightly | Critical bugs detected too late | Critical boundary gates in PR |
| Path filters without dependency graphs | Important tests skipped | Broader fallback runs |
| Using `sleep` to wait for containers | Flaky and wasteful | Readiness/health checks |
| Caching test results/state | Stale results replace fresh checks | Cache dependencies/compilation only |
| Too many parallel forks | Docker/DB/CPU contention | Benchmark and cap concurrency |
| Shared DB/topic/clock | Cross-test contamination | Namespaces and cleanup |
| Rerunning until green | Masks races and product defects | Preserve original failure, time-bounded quarantine |
| Not uploading reports on failure | Difficult diagnosis | Upload artifacts with `always` |
| Uploading full logs/raw env | Leaks secrets/PII | Redact, bound, enforce retention |
| Missing required checks in branch protection | Merging without running suites | Stable aggregator/required status |
| Test times out while worker keeps running | Late writes, resource leaks | Await quiescence before cleanup |
| Unowned quarantine | Coverage stays missing indefinitely | Owner + issue + expiry |

## 33. Suite decision matrix for the integration testing module

| Use case | Fast | Focused integration | Full infrastructure |
| --- | --- | --- | --- |
| JUnit state machine/mapper | Yes | — | — |
| Spring MVC validation/error mapping | Possible via slice | When real HTTP filters are needed | — |
| PostgreSQL repository/migration | Insufficient | PostgreSQL Testcontainers | If affecting outbox/workflows |
| Spring transaction rollback | Unit insufficient | DB transaction integration | If messaging side effects exist |
| HTTP adapter timeout/retry | Policy unit | WireMock/MockWebServer | If chaining multiple services |
| Testcontainers lifecycle | — | Container smoke | Multi-container workflow |
| Kafka serializer/schema | Serialization unit | Broker contract | Producer → consumer → DB |
| Outbox/consumer idempotency | State logic unit | PostgreSQL + Kafka | Critical end-to-end |
| Background job lease/reclaim | Clock/state unit | DB claim/reclaim | Scheduler + workers + external effects |
| Storage upload/download | Mapping/policy unit | MinIO adapter | Job + DB + broker + storage |
| Connection/stream cleanup | Helper/unit | Real pool/client | Repeated failures across workflows |
| CI selectors/build config | Static/fast | Task smoke | Full pipeline workflow |
| Performance/soak | — | Does not replace benchmarks | Controlled load environment |

## 34. Practical exercise: designing CI for the Order & Notification Service

**Context:** A service uses Spring Boot, PostgreSQL, outbox, a Kafka consumer, an HTTP Inventory adapter, and an async notification worker. The suite currently has 600 tests; all run in a single task and PRs take 18 minutes.

Steps:

1. Classify the 600 tests by real dependencies: pure unit, Spring slice, PostgreSQL, HTTP, Kafka+DB, full workflow, performance.
2. Apply consistent JUnit tags; establish conventions preventing Testcontainers classes from entering the fast lane.
3. Create a Gradle `integrationTest` source set or dedicated tags/tasks; add `postgresIntegrationTest` and `fullInfraIntegrationTest`.
4. Run `./gradlew test` on a machine without Docker to confirm the fast lane boots no containers.
5. Start PostgreSQL Testcontainers and run real migrations in the focused stage.
6. Start Kafka + PostgreSQL in the full-infrastructure stage; test outbox publishing, consumer projections, and idempotency.
7. Use WireMock for Inventory HTTP faults; never call real external partners in PR jobs.
8. Disable the Spring scheduler by default; enable it in a dedicated wiring test class.
9. Seed committed fixtures using unique IDs; clean up after worker quiescence.
10. Separate CI jobs: fast → focused DB/HTTP → full critical; upload JUnit XML and bounded evidence on failure.
11. Pin JDK/Gradle/container images, cache dependencies and compiled outputs, but never cache DB/Kafka/test results.
12. Set Docker/Gradle parallelism per runner capacity; benchmark 1, 2, and 4 workers.
13. Add path impact mapping for migrations, messaging, HTTP adapters, and shared transaction code; fall back to the full suite when uncertain.
14. Run broad nightly suites, repeated-failure checks, and performance/soak suites separately.
15. Configure required checks/branch protection, an aggregator, and policies for skipped/quarantined tests.
16. Produce failure reports showing test tier, `correlationId`/`operationId`, SQLSTATE, HTTP status, consumer offset, app/container logs, and cleanup status.
17. Trigger an intentional failure at each tier; verify reports capture sufficient evidence without leaking secrets.
18. Compare PR feedback time, compute cost, flaky rate, and defect detection before and after; never optimize runtime by deleting boundary coverage.

**Completion criteria:** Developers get fast feedback from the fast lane; critical boundaries still execute against real dependencies; full critical workflows have appropriate gates; reports pinpoint tiers and root causes; parallel/repeated runs never leak state; required checks cannot be accidentally bypassed.

## 35. Pre-review checklist for CI design

| Question | Expected evidence |
| --- | --- |
| Do fast, focused integration, and full infra have distinct goals? | Suite map/documentation |
| Is each test tiered by real dependencies? | JUnit tags/source sets |
| Does the fast lane run without Docker? | Local/CI smoke evidence |
| Do PostgreSQL tests use a real DB for SQL/transactions? | Testcontainers + migrations |
| Do Kafka tests use a real broker for consumer semantics? | Broker integration |
| Do HTTP faults use controlled fakes/servers? | WireMock/MockWebServer |
| Does the full suite boot only needed dependencies? | Dependency matrix |
| Are Gradle/Maven task selectors clear and non-overlapping? | Test XML per task |
| Does `check`/merge gate depend on the right required tasks? | Build task graph |
| Are critical PR boundaries checked early? | Required checks |
| Do nightly/pre-release runs still execute the broad matrix? | Scheduled/release workflow |
| Does the test impact selector have a fallback? | Shared dependency policy |
| Does container readiness use health/wait strategies? | No arbitrary sleep |
| Do Spring contexts and container lifecycles have owners? | Lifecycle tests |
| Are async fixtures committed before workers run? | Transaction boundaries |
| Do parallel tests use unique namespaces? | IDs/topics/groups/buckets |
| Is Docker/DB/CPU concurrency capped? | Runner resource measurements |
| Does the build cache avoid reusing test state? | Cache policy |
| Are JUnit XML/HTML reports published on failure? | CI artifacts |
| Are container/application logs bounded and sanitized? | Failure evidence |
| Are secrets/PII excluded from artifacts and caches? | Redaction/access policy |
| Do flaky reruns preserve original failures? | Retry metadata |
| Do quarantines have owners and expirations? | Issue/expiry tracking |
| Do per-tier timeouts include diagnostics? | SQL/HTTP/pool/container evidence |
| Do test timeouts prevent late worker writes? | Quiescence cleanup |
| Do shards avoid overwriting reports? | Unique artifact paths |
| Does the aggregator fail if a required shard is missing? | Branch status |
| Do local tasks match CI selectors? | Developer instructions |
| Do performance SLOs run in appropriate environments? | Load test/percentile report |
| Do suite reruns leave zero orphan data/resources? | Repeated-run evidence |

## 36. Summary

**A strong CI pipeline does not choose between fast and realistic.** It layers verification so every change receives early feedback from unit/slice tests, verifies key boundaries with focused integration tests, and validates critical workflows with full infrastructure tests. Costlier suites remain essential when testing transactions, messaging, workers, schedulers, and external effects; they simply belong where purpose and policy dictate.

Organize JUnit tags/source sets and Gradle/Maven tasks by real dependencies; place PostgreSQL/Kafka Testcontainers and HTTP fakes at proper boundaries; isolate fixtures, contexts, and containers; cap parallelism to runner capacity; publish JUnit reports and sanitized failure evidence. **Never cache runtime-dependent test results, never rerun until green, and never use path filters to bypass critical coverage.**

**Key takeaway:** Fast lanes shorten defect discovery time; full infrastructure suites prove real components collaborate properly. A trustworthy pipeline delivers both while reporting **which tiers ran, what was skipped, where the evidence resides, and what conditions permit merging or releasing**.
