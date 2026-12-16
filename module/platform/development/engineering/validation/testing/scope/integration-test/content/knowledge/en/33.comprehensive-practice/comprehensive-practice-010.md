# Handing Over a Pipeline with Complete Reports, Logs, and Replay Commands

## 1. Practice Context: Is a Green CI Run Enough for Handover?

A team is building a learning platform with integration flows across HTTP APIs, services, PostgreSQL, Kafka/RabbitMQ, Redis, and external services. The test suite uses JUnit Jupiter, Spring TestContext, Testcontainers, migrations, fixtures, and post-commit assertions. The pipeline runs on pull requests, yet when something breaks, maintainers see only:

```text
Job integration-test failed
Process completed with exit code 1
```

There is no JUnit XML, no clue which test class executed, no container logs, and no record of the Gradle task or Spring profile. A teammate runs `./gradlew test` locally, gets a green result, and concludes "CI is flaky". Yet `test` may omit the `integrationTest` source set; local runs might also fall back to H2/mocks while CI runs real PostgreSQL/Kafka.

**Handing over an integration test pipeline is more than sharing a link to a green job.** Maintainers need proof of three things:

1. **Real coverage:** mandatory integration tests were discovered, executed, and none were skipped silently.
2. **Trustworthy results:** pass/fail reflects business assertions and infrastructure status rather than masking errors behind retries, skips, empty filters, or missing reports.
3. **Debuggability:** on failure, reports, relevant logs, execution metadata, and complete local replay commands are available.

This lesson belongs to the **Comprehensive Practice** chapter of module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**, guiding integration test design to verify real interactions across APIs, services, databases, messaging, and external dependencies. Learners practice JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build stable CI suites.

### Learning Objectives

After this lesson, you will be able to:

1. Specify the complete deliverable package required to hand over an integration test pipeline.
2. Configure JUnit, Gradle, and Testcontainers to run the right suite and retain JUnit XML and HTML reports.
3. Design a CI workflow that **tests, collects evidence, and aggregates results** even when a job fails.
4. Include correlation IDs, tenant/operation IDs, and container diagnostics in logs without leaking sensitive data.
5. Ensure CI shards have immutable manifests without missing or duplicate classes.
6. Capture an **execution record** precise enough to replay the exact task, selector, seed, profile, and dependency topology.
7. Write replay recipes for Bash and Windows PowerShell, distinguishing single-test runs from full-shard runs.
8. Classify infrastructure failures, test harness failures, product regressions, and flaky executions.
9. Establish acceptance criteria, checklists, handover procedures, and post-handover monitoring plans.

## 2. What Does a Handover Deliverable Actually Include?

A handover-ready pipeline should include these components:

| Area | Artifact | What the Recipient Can Verify |
| --- | --- | --- |
| Scope | Test inventory, tags, tasks, and acceptance scope | Which tests are mandatory on PR/`main` |
| Configuration | Gradle/JUnit/Testcontainers and Spring profiles | Which real dependencies tests run against |
| Schedule | CI workflows and shard manifests | Which classes belong to which jobs |
| Results | JUnit XML, HTML reports, or viewers | Pass/fail/skip per test, stack traces |
| Diagnostics | Sanitized app/worker/container logs | Whether failure hit API, DB, broker, or test harness |
| Reproduction | Commit, argument list, env allowlist, seed, images | How to run an equivalent local reproduction |
| Reliability | Retry/flake policy, timeouts, concurrency caps | Whether outcomes are trustworthy and stable |
| Operations | Owners, runbooks, artifact retention, escalation | Who fixes what and when to act |
| Security | Secret-management and redaction policies | Artifacts leak zero credentials or learner data |

A pipeline that "has tests" without preserving these artifacts is **capable of running**, not yet **ready for handover and maintenance**.

### Artifacts That Cannot Substitute for One Another

- **JUnit XML** confirms test case outcomes; it does not replace commands or container logs.
- **Job logs** show what Gradle/runners did; they do not replace a report with clear test identities.
- **A screenshot of green CI** does not prove the full test inventory executed.
- **A passing retry** does not erase the preceding attempt's failure.
- **A copy-pasteable command** does not guarantee environment parity if profiles, JDKs, or brokers differ.
- **Voluminous logs** are not **correlated logs** with clear data boundaries.

## 3. Architecture of a Handover-Ready Pipeline

```mermaid
flowchart TD
    P["Pull request / commit SHA"] --> D["Discover test inventory"]
    D --> M["Validate manifest / select shard"]
    M --> W["CI runner + JDK + Gradle wrapper"]
    W --> T["JUnit integrationTest"]
    T --> S["Spring TestContext"]
    S --> DB[("PostgreSQL Testcontainers")]
    S --> K["Kafka/RabbitMQ container"]
    S --> R["Redis / WireMock / storage test"]
    T --> X["JUnit XML + HTML"]
    S --> L["Structured logs + diagnostics"]
    W --> E["Execution record + container metadata"]
    X --> A["Report aggregator"]
    L --> A
    E --> A
    A --> G{"Coverage, test, infrastructure gates"}
    G -->|PASS| OK["Ready to merge / handoff"]
    G -->|FAIL or incomplete| NG["Fail + triage instructions"]
```

This diagram illustrates boundaries; a repository does not necessarily use both Kafka and RabbitMQ. Start only dependencies **participating** in the test contract—never spin up containers just to match a diagram.

Three design axes must align:

1. **Lifecycle:** Testcontainers start → Flyway/context bootstrap → fixture commit → test operation → async completion → assertion → teardown.
2. **Ownership:** every test/shard knows which DB rows/schemas, Kafka topics/groups, Redis prefixes, queues, file roots, and WireMock journals belong to it.
3. **Observability:** every critical interaction carries IDs linking HTTP requests, DB transactions, messages, and outbound calls.

If misaligned, reports may "fail properly" yet fail to pinpoint causes, or tests collide on sibling jobs' resources and corrupt reports.

## 4. Lab Scope and Tooling Assumptions

In this example, the project uses Spring Boot, Java 17+ or Java 21, JUnit Jupiter, Spring Data JPA, Flyway, Testcontainers, PostgreSQL, Kafka, and WireMock. We use **Gradle Kotlin DSL** and illustrate **GitHub Actions**. Verify exact versions and package APIs against the real repository; examples are instructional material, **not an executed workflow**.

Assumed Gradle task name:

```text
:backend:integrationTest
```

This task **does not exist automatically** in every project. It must be defined via source sets, the JVM Test Suite plugin, or an equivalent mechanism. If a repo has only a `test` task, use the task covering the intended test inventory—never switch tasks just to "make something run" and call it CI reproduction.

Illustrative project layout:

```text
backend/
  build.gradle.kts
  src/main/java/com/example/...
  src/main/resources/db/migration/...
  src/integrationTest/java/com/example/it/
    EnrollmentApiIT.java
    EnrollmentOutboxIT.java
    EnrollmentConsumerIT.java
    RejectedEnrollmentIT.java
  src/integrationTest/resources/
    junit-platform.properties
.github/workflows/integration-tests.yml
ci/
  test-manifest.txt
  replay.md
```

This is an **illustrative conceptual structure**, not an instruction to create those files in a workspace. When implementing in practice, pick one explicit execution strategy—class-level selectors, JUnit tags, or manifest-generated filters—avoiding overlapping or leaky independent filters.

## 5. Defining the Test Contract Before Writing the Workflow

Example **student enrollment** flow:

- `POST /enrollments` returns responses matching the API contract.
- PostgreSQL records an enrollment under the corresponding tenant.
- Outbox event `EnrollmentCreated` commits in the same transaction.
- Publisher forwards the event via Kafka.
- Consumer updates a projection or sends a notification to a WireMock-stubbed HTTP dependency.
- An idempotent request never produces two **logical business effects**.
- Closed courses are rejected without emitting forbidden messages or rows.

### Verification Boundary Matrix

| Boundary | Positive Scenario | Negative Scenario | Evidence |
| --- | --- | --- | --- |
| API | Valid request returns 201/200 per contract | Invalid/closed course returns 4xx | HTTP status/body, `requestId` |
| Database | Enrollment/outbox committed | Zero new committed enrollments | SQL query by tenant/`operationId` |
| Messaging | Observer receives event with right `eventId` | Zero forbidden events post-completion | Topic/group/offset, event ID, watermark |
| Consumer | Projection updates once logically | Duplicate delivery creates no double effect | DB projection/dedup rows |
| External HTTP | Notification flows through app gateway to stub | Zero outbound calls outside contract | WireMock journal |
| Cache/files (if any) | Namespaced keys/objects created | Never deletes other tests' resources | Redis keys/file roots |

**Never use HTTP 201 as proof the consumer finished.** A workflow may return before the outbox publisher runs. For async side effects, wait on terminal states, consumer attempt probes, offsets/watermarks, or post-commit oracles per contract.

## 6. Building the Test Inventory and Suite Policy

Before running in parallel, define **which tests must run**. An inventory may list:

```text
com.example.it.EnrollmentApiIT
com.example.it.EnrollmentOutboxIT
com.example.it.EnrollmentConsumerIT
com.example.it.RejectedEnrollmentIT
```

Inventories can come from automated test discovery or controlled manifests. The essential requirement is reconciling **discovered → planned → executed**.

### Test Selection Approaches

| Approach | Pros | Risks |
| --- | --- | --- |
| Single Gradle `integrationTest` task | Simple locally and in CI | Source set must be wired properly |
| `@Tag("integration")` | Separates suites by purpose | Forgotten/misapplied tags skip tests silently |
| `--tests FQN` | Fast single class/method replay | Filter may match 0 tests |
| Static per-shard manifests | Transparent, easy to replay | Must update when adding/renaming classes |
| Duration/resource-aware planner | Better load balancing | Needs validation, versioning, and fallbacks |

**Handover rule:** newly added tests must be auto-discovered/assigned, or CI must fail for unassigned tests. Never let inventory drift turn into "green by omission".

## 7. Gradle: Registering an Explicit `integrationTest` Task

Example Kotlin DSL for a project with the `java` plugin using traditional source sets:

```kotlin
import org.gradle.api.tasks.testing.Test

val integrationTest by sourceSets.creating {
    java.srcDir("src/integrationTest/java")
    resources.srcDir("src/integrationTest/resources")
    compileClasspath += sourceSets.main.get().output
    runtimeClasspath += output + compileClasspath
}

configurations[integrationTest.implementationConfigurationName]
    .extendsFrom(configurations.testImplementation.get())

configurations[integrationTest.runtimeOnlyConfigurationName]
    .extendsFrom(configurations.testRuntimeOnly.get())

tasks.register<Test>("integrationTest") {
    description = "Runs integration tests with real dependencies"
    group = "verification"
    testClassesDirs = integrationTest.output.classesDirs
    classpath = integrationTest.runtimeClasspath

    useJUnitPlatform()
    shouldRunAfter(tasks.test)

    maxParallelForks = 1
    forkEvery = 0

    reports.junitXml.required.set(true)
    reports.html.required.set(true)

    testLogging {
        events("failed", "skipped")
        showStandardStreams = false
        exceptionFormat = org.gradle.api.tasks.testing.logging
            .TestExceptionFormat.FULL
    }
}
```

**Limitations and checks:**

- Requires the `java` plugin and `test` source set configurations; Spring Boot/Gradle JVM Test Suite plugins offer alternative syntax.
- `integrationTestImplementation` must inherit needed dependencies; verify test runtime classpath, annotation processors, and test fixtures in the real project.
- `maxParallelForks=1` caps forked Gradle JVMs in the task, **without disabling** in-JVM JUnit method/class parallelism.
- `reports.junitXml.required=true` enables report generation without guaranteeing any test classes were discovered.
- `shouldRunAfter` only orders tasks **when both run**; it does not trigger `test` automatically.
- Multi-module projects use paths like `:backend:integrationTest`; single-module projects use `integrationTest`.
- JUnit filters/tags must match the inventory consistently.

Depending on Gradle version, exact DSL/SourceSet details may vary; test the config in a real environment after applying all plugins.

## 8. Locking Down JUnit Settings So CI and Local Do Not Diverge

Sample `src/integrationTest/resources/junit-platform.properties`:

```properties
junit.jupiter.execution.parallel.enabled=false
junit.jupiter.execution.parallel.mode.default=same_thread
junit.jupiter.execution.parallel.mode.classes.default=same_thread
junit.jupiter.testinstance.lifecycle.default=per_method
```

Start sequentially to validate fixtures and migrations, then **enable parallelism deliberately** once every test has safe namespaces and cleanup. Example concurrent-classes configuration:

```properties
junit.jupiter.execution.parallel.enabled=true
junit.jupiter.execution.parallel.mode.default=same_thread
junit.jupiter.execution.parallel.mode.classes.default=concurrent
junit.jupiter.execution.parallel.config.strategy=fixed
junit.jupiter.execution.parallel.config.fixed.parallelism=2
```

Never place both property blocks in the same file at once. Execution records must state which mode was active.

### What Scope Does `ResourceLock` Protect?

JUnit `@ResourceLock` coordinates tests managed by the launcher inside a single JVM; it is **not** a distributed lock across Gradle worker JVMs or CI shards. If migrations modify a shared PostgreSQL schema or fault tests restart a shared Kafka broker, isolate resources/containers or coordinate at the job level.

### Spring Context Lifetime Boundaries

Spring TestContext may cache `ApplicationContext` across classes. Testcontainers static `@Container` instances may stop with their class while cached contexts retain Hikari DataSources or Kafka listeners pointing at dead containers. Pipeline handovers must document **container/context ownership** and how stale clients are prevented; use `@DirtiesContext` only when justified and accept the overhead.

## 9. Testcontainers: Real Dependencies and Distinct Resource Names

Testcontainers removes CI reliance on fixed PostgreSQL/Kafka instances on ports 5432/9092. For databases, an example compatible with Spring Boot 3.x/Testcontainers 1.x:

```java
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
class DatabaseBoundaryIT {

    @Container
    static final PostgreSQLContainer<?> POSTGRES =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("integration");

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", POSTGRES::getJdbcUrl);
        registry.add("spring.datasource.username", POSTGRES::getUsername);
        registry.add("spring.datasource.password", POSTGRES::getPassword);
    }
}
```

This is a **configuration skeleton**, not a complete `@SpringBootTest`. Real tests add Spring contexts, repositories/fixtures, migrations, and lifecycle alignment. Kafka/RabbitMQ/Redis must likewise bind dynamic endpoints/connection factories matching their library versions.

### Never Hardcode CI Endpoints Into Local Recipes

- `POSTGRES.getJdbcUrl()` provides the Docker-mapped host/port dynamically.
- Kafka bootstrap servers must come from Testcontainers matching topology/listeners.
- WireMock normally binds `dynamicPort`; gateway beans must read that base URL.
- Filesystem/object storage roots scope by test context or `@TempDir`.

CI may run on Linux runners while local runs use Docker Desktop on Windows; **mapped ports need not match**, whereas dependency type, image/major version, and contracts must match.

## 10. Migrations and Committed Fixtures Underpin Trustworthy Reports

A test passing because Hibernate created temporary tables while production relies on Flyway migrations leaves the real DDL path unverified. For repository/API integration:

- Enable Flyway/Liquibase matching the application.
- Set Hibernate `ddl-auto=validate` when migrations own the schema.
- Verify `flyway_schema_history` or migration metadata post-startup.
- Never "fix" schema mismatches with `ddl-auto=create`/`update`.
- Create tenant/course/student fixtures with unique IDs and commit them before HTTP server/worker threads access them.
- Query final state via appropriate connections/transactions; `flush()` is not `commit()`.

### Committed Fixture Transaction Helper

```java
import org.springframework.transaction.support.TransactionTemplate;

void seedCommitted(TransactionTemplate transactions,
                   Runnable writeFixtures) {
    transactions.executeWithoutResult(status -> writeFixtures.run());
    // Callback finishes and transaction commits before returning.
}
```

Illustrative helper: ensure the transaction manager points at the right DataSource and the callback does not offload work to unfinished background threads. Under `@SpringBootTest(webEnvironment=RANDOM_PORT)`, the HTTP server runs on a separate thread/transaction, so JUnit test-thread rollback **never rolls back** server or Kafka consumer transactions.

**Handover requirement:** document where fixtures are created, who owns state, how async completion is awaited, and how committed rows are cleaned up on failure.

## 11. Namespaces for CI Shards and Test Cases

In parallel CI execution, avoid:

```text
tenant-1
enrollments-test   (shared Kafka topic)
test-group         (shared consumer group)
course:42          (shared Redis key)
build/report.csv   (shared file path)
```

Replace with test-owner IDs:

```text
run:    ci-<run-id>-<attempt>
shard:  shard-<index>
test:   <random UUID token>

PostgreSQL: tenant_id = UUID unique per test
Kafka:      topic it.enrollment.<token>
            consumer group it.consumer.<token>
RabbitMQ:   queue it.notifications.<token>
Redis:      key prefix it:<token>:
Files:      owned @TempDir/<token>/
WireMock:   server/journal owned by test/context
```

CI `run_id` and shard index aid diagnosis, yet retries or concurrent methods still require per-test IDs. Topic names/identifiers must obey provider character/length limits; PostgreSQL schema names have byte-length limits.

### Cleanup Conditions

1. Wait for operations/workers to reach terminal state and observers to finish.
2. Close related consumers, streams, and connections.
3. Delete only rows/keys/topics/files owned by the test.
4. Never call `TRUNCATE CASCADE`, `FLUSHDB`, queue purges, or shared WireMock `resetAll()`.
5. Provide TTL/ephemeral environments or a janitor for orphaned resources after hard CI kills, since `@AfterEach` does not run on hard kills.

Namespacing alone does not make tests "exactly-once"; assertions must still distinguish physical delivery/retries from logical business effects.

## 12. Defining Oracles and Completion Evidence

In integration tests, a strong assertion generally needs three components:

- **Positive control:** proves the observer/endpoint actually connects to the right resource.
- **Business oracle:** expected or forbidden data/events/calls filtered by `tenantId`/`operationId`/`eventId`.
- **Completion boundary:** proves the workflow finished or passed the observation checkpoint rather than polling prematurely.

Example when testing "must not publish event":

```java
// Logic illustration, not standalone runnable code.
triggerRejectedEnrollment(operationId);

// Wait for API/worker/outbox final decision. If pipeline
// retries asynchronously, prove retries are no longer pending.
awaitTerminalDecision(operationId);

assertEquals(0L, outboxQueries.committedForbiddenEvents(operationId));
assertEquals(0L, brokerObserver.forbiddenEventsObserved(operationId));
```

Calling `await().untilAsserted(() -> assertEquals(0, count))` right after a request passes immediately before the producer even runs. Never treat an empty `consumer.poll(100ms)` as proof Kafka received nothing: the consumer might lack partition assignment or read the wrong offset/group.

Under at-least-once messaging, physical deliveries may exceed one. When the contract guarantees **one logical enrollment/notification**, assert database/idempotency outcomes post-completion while logging attempt counts separately for diagnostics.

## 13. Designing Logs Around Integration Boundaries

Useful logs answer **which request, which test, which transaction/event, at which boundary**.

Suggested fields:

| Field | Synthetic Example | Meaning |
| --- | --- | --- |
| `runId` | `ci-298-1` | CI run/attempt |
| `shardId` | `shard-2` | Suite job/partition |
| `testId` | `EnrollmentApiIT.rejectsClosedCourse` | Owning test |
| `tenantId` | Test UUID | Data isolation |
| `operationId` | `op-c4f...` | One logical action |
| `eventId` | `evt-a9e...` | Logical Kafka/RabbitMQ event |
| `traceId` | Correlation trace | Links API → worker |
| `component` | `outbox-publisher` | Log emitter |
| `phase` | `db-commit` / `consumer-ack` | Processing milestone |
| `attempt` | `2` | Retry/delivery attempt |
| `elapsedMs` | `312` | Phase duration |

Sample redacted structured logs:

```json
{"level":"INFO","component":"enrollment-api","runId":"ci-298-1","shardId":"shard-2","operationId":"op-1","phase":"http-accepted","status":201}
{"level":"INFO","component":"outbox","runId":"ci-298-1","operationId":"op-1","eventId":"evt-1","phase":"db-committed"}
{"level":"INFO","component":"kafka-consumer","runId":"ci-298-1","operationId":"op-1","eventId":"evt-1","attempt":1,"phase":"projection-committed"}
```

This is an illustrative schema, not Spring's default format. Real applications use SLF4J MDC, OpenTelemetry/span attributes, or structured logging facilities.

### Correlation Across Async Boundaries

HTTP request ThreadLocal/MDC **does not propagate automatically** to Kafka listener or executor threads. Pass correlation IDs via validated message headers/payloads and set/clear MDC per worker lifecycle. Never treat client-provided `X-Test-Run` or `tenantId` headers as authorization sources; enforce tenant access against authenticated principals.

## 14. Log Levels, Sensitive Data, and Just-Enough Signal

Avoid turning on DEBUG/TRACE for every package across all of CI because:

- Massive logs slow down artifact uploads.
- Hibernate bind-parameter logs can expose PII.
- Tokens, JDBC URL credentials, and HTTP authorization headers can leak.
- Extra logging I/O alters timing in race tests.
- Noisy stack traces bury the primary error.

Recommended policy:

- Default INFO/WARN for major lifecycle and domain phases.
- ERROR with failure reasons, correlation IDs, and exception chains.
- Conditional DEBUG only for the class/namespace under investigation.
- Never log raw JWTs, passwords, API keys, refresh tokens, signed URLs, or real emails/phones.
- Redact HTTP bodies/headers and Testcontainers logs if they might hold secrets.
- Enforce artifact retention and access controls per company policy.

Document secret **names** to inject, never secret values. Replay recipes must never embed `-Ppassword=...` or `Authorization: Bearer ...` inside copyable commands.

## 15. JUnit XML and HTML Reports: Minimum Requirements

Gradle `Test` tasks emit JUnit XML and HTML under task-specific paths, e.g.:

```text
backend/build/test-results/integrationTest/*.xml
backend/build/reports/tests/integrationTest/index.html
```

These paths illustrate a multi-module Gradle build; CI must reference **actual** paths rather than copying `build/test-results/test` for a different task.

Sample JUnit-style XML:

```xml
<testsuite name="com.example.it.EnrollmentApiIT"
           tests="2" failures="1" skipped="0" time="13.27">
  <testcase classname="com.example.it.EnrollmentApiIT"
            name="createsEnrollment" time="5.31"/>
  <testcase classname="com.example.it.EnrollmentApiIT"
            name="rejectsClosedCourse" time="7.96">
    <failure message="Expected no forbidden events">
      AssertionError: found unexpected eventId=evt-1
    </failure>
  </testcase>
</testsuite>
```

Data to collect:

- Test identity: package/class/method or invocation.
- Outcome: passed, failed/error, skipped/aborted.
- Duration and timestamp/run identity where available.
- Failure message and stack trace, sanitized of sensitive data.
- Source metadata: which shard, commit SHA, and Gradle task.
- Retry attempts: distinguish original attempt from reruns.

**Never add `testsuite.time` and all `testcase.time` values if they measure the same executions.** When JUnit/Gradle run concurrently, summing testcase durations also differs from job wall-clock time. Keep the two metrics separate in reports.

## 16. Handover Reports Must Prove Tests Actually Executed

Distinguish three sets:

- `D` — all integration test classes discovered at the commit.
- `A_s` — classes assigned by the planner to shard `s`.
- `E_s` — classes/invocations JUnit actually executed in shard `s`.

When each class runs on one shard by default:

\[
\bigcup_s A_s = D,\qquad A_i \cap A_j = \varnothing\;(i \ne j).
\]

Post-run, compare `E_s` against `A_s` per disabled/skipped-test policy. A valid manifest alone does not prove JUnit/Gradle ran everything.

**Ways pipelines produce false greens:**

- A newly added test class is omitted from shard manifests.
- A `--tests` pattern matches nothing, executing 0 tests.
- A shard crashes before writing XML; the aggregator sees 0 failures in remaining XMLs.
- Tests sit `@Disabled`/conditionally skipped unnoticed.
- A CI job cancels or times out before uploading reports.
- A passing rerun overwrites the failed attempt.
- Gradle reports `NO-SOURCE` or `UP-TO-DATE` when execution was expected.

**Fail closed:** missing manifests, missing required JUnit XML, omitted tests, incomplete shards, or test failures must mark the stage **FAIL/INCOMPLETE**, never PASS.

## 17. Shard Manifests and Test Inventories

Illustrative manifests:

```text
# ci/shards/shard-0.txt
com.example.it.EnrollmentApiIT
com.example.it.RejectedEnrollmentIT

# ci/shards/shard-1.txt
com.example.it.EnrollmentOutboxIT
com.example.it.EnrollmentConsumerIT
```

This shows **two separate files** inside one code block; in practice each file lists only its own classes. For large suites, planners can balance classes by p50/p90 runtime and PostgreSQL/Kafka footprint, provided every plan binds to a version/commit for replay.

### Pre-Run Validation Checks

1. `shardIndex` is valid and its manifest file exists and is non-empty.
2. Every class ID is fully qualified and recognized by test discovery.
3. No duplicate classes across shards unless intentional.
4. Union of manifests matches discovered tests.
5. All jobs use the exact same commit/plan version.
6. Every test declares clear ownership for fixtures, topics/groups/cache keys/file roots.

When shards share a broker/DB, enforce namespaces and concurrency caps; separate shards do not imply isolated brokers/resources.

## 18. Gradle `-P`, `-D`, and Test Worker JVMs

| Source | Example | Behavior |
| --- | --- | --- |
| Project property | `-PitSeed=41852` | Readable in build script via `providers.gradleProperty` |
| Gradle JVM property | `-Dkey=value` | Not forwarded to forked test JVMs by default |
| Environment | `IT_RUN_ID=ci-298` | Inherited by test process unless overridden |
| `Test.systemProperty` | `systemProperty("it.run.seed", "41852")` | Passed to the test JVM |
| `Test.environment` | `environment("IT_RUN_ID", "...")` | Passed to the test process env |

Configure `integrationTest` to forward seed and JUnit parallel flags:

```kotlin
tasks.named<Test>("integrationTest") {
    val seed = providers.gradleProperty("itSeed")
        .orElse("41852")
    val parallel = providers.gradleProperty("itParallel")
        .orElse("false")

    systemProperty("it.run.seed", seed.get())
    systemProperty(
        "junit.jupiter.execution.parallel.enabled",
        parallel.get()
    )
    systemProperty("user.timezone", "UTC")
}
```

`itParallel` controls only **`enabled`**; mode/classes/strategy/threads must also be recorded and applied explicitly. For Spring profiles, pick either `SPRING_PROFILES_ACTIVE` or a test JVM system property—avoid conflicting sources.

**Never pass passwords/tokens via command arguments** like `-Ppassword=...`: they leak via process listings, CI logs, shell history, and build scans. Use secret stores/env injection and record only secret names, never values.

## 19. Illustrative GitHub Actions Workflow: Two Shards with Evidence Retention

This example assumes the repo **already defines** `:backend:integrationTest` and two manifests `ci/shards/shard-0.txt` and `shard-1.txt`. Do not treat this as an already-tested pipeline; verify task names, Java versions, report paths, and action versions in your actual project.

```yaml
name: Integration verification

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  integration:
    runs-on: ubuntu-latest
    timeout-minutes: 35
    strategy:
      fail-fast: false
      matrix:
        shard: [0, 1]

    env:
      IT_RUN_ID: "gh-${{ github.run_id }}-${{ github.run_attempt }}"
      IT_SHARD: "${{ matrix.shard }}"
      IT_SEED: "41852"
      SPRING_PROFILES_ACTIVE: integration

    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"

      - name: Capture non-secret execution metadata
        shell: bash
        run: |
          set -euo pipefail
          mkdir -p ci-evidence
          manifest="ci/shards/shard-$IT_SHARD.txt"
          test -s "$manifest"
          cp "$manifest" ci-evidence/shard-classes.txt

          {
            printf 'commit=%s\n' "$GITHUB_SHA"
            printf 'runId=%s\n' "$IT_RUN_ID"
            printf 'shard=%s\n' "$IT_SHARD"
            printf 'task=%s\n' ':backend:integrationTest'
            printf 'seed=%s\n' "$IT_SEED"
            printf 'profile=%s\n' "$SPRING_PROFILES_ACTIVE"
            printf 'shell=bash\n'
            java -version 2>&1
          } > ci-evidence/invocation.txt

          sha256sum "$manifest" > ci-evidence/manifest.sha256

      - name: Run selected classes
        shell: bash
        run: |
          set -uo pipefail
          mkdir -p ci-evidence
          args=()

          while IFS= read -r testClass || [[ -n "$testClass" ]]; do
            [[ -z "$testClass" || "$testClass" == \#* ]] && continue
            args+=(--tests "$testClass")
          done < ci-evidence/shard-classes.txt

          if [[ ${#args[@]} -eq 0 ]]; then
            echo "Empty shard manifest" >&2
            exit 2
          fi

          ./gradlew :backend:integrationTest \
            "${args[@]}" \
            "-PitSeed=$IT_SEED" -PitParallel=false \
            --no-daemon --stacktrace \
            2>&1 | tee ci-evidence/gradle.log

          rc=${PIPESTATUS[0]}
          printf '%s\n' "$rc" > ci-evidence/test-exit-code.txt
          exit "$rc"

      - name: Upload evidence even after failure
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: integration-shard-${{ matrix.shard }}
          if-no-files-found: warn
          path: |
            ci-evidence/
            backend/build/test-results/integrationTest/
            backend/build/reports/tests/integrationTest/
          retention-days: 14
```

This uses Bash arrays to preserve safe quoting on `--tests` selectors. `tee` saves Gradle stdout/stderr to `ci-evidence/gradle.log`, while `PIPESTATUS[0]` preserves Gradle's exit status so failures stay red.

`fail-fast: false` lets sibling shards finish collecting evidence when one shard fails—it **never** ignores failures. `if: always()` uploads artifacts even on test step failure; if a runner is hard-killed, canceled, or hits disk-full, artifacts can still be missing and must be caught by the aggregator.

### Workflow Pieces to Complete Before Handover

- Pre-run validator comparing discovered inventory against union/disjoint manifests.
- Post-run coverage validator verifying JUnit XML covers assigned classes.
- Aggregator verifying every shard completed/failed/canceled.
- Container logs and Spring structured logs with redaction.
- Image digests, Spring profile, JUnit mode, fixture namespace, and resource budget records.
- Accurate multi-module artifact paths and policy-compliant retention.

Never claim "fully configured" merely from copying this template. Test the workflow with both a **PASS run and an intentionally FAILED run** to verify reports and gates.

## 20. Never Let `tee` Mask the Exit Code

Two proper patterns in Bash:

**Approach A — `pipefail` fails the pipeline:**

```bash
set -euo pipefail
./gradlew :backend:integrationTest \
  --stacktrace 2>&1 | tee ci-evidence/gradle.log
```

**Approach B — capture Gradle's exit code into evidence, then exit with it:**

```bash
set -uo pipefail
./gradlew :backend:integrationTest \
  --stacktrace 2>&1 | tee ci-evidence/gradle.log
gradle_status=${PIPESTATUS[0]}
printf '%s\n' "$gradle_status" > ci-evidence/test-exit-code.txt
exit "$gradle_status"
```

With Approach B, omit `set -e` around the Gradle command so the script proceeds to record the failing exit status. Keep `set -euo pipefail` in environment/manifest prep steps so setup errors fail immediately.

Never set `continue-on-error: true` without a downstream failing gate; doing so hides test failures behind a green pipeline.

## 21. Validating Manifests Before and After Execution

Validator logic:

```text
input:
  discoveredClasses: inventory at current commit
  assignedManifests: shard-0.txt, shard-1.txt

preflight:
  manifest files exist and contain valid selectors
  all selected class IDs belong to discoveredClasses
  union(manifests) == discoveredClasses
  intersection(manifests) == empty
  same source commit + plan version

post-execution:
  every expected shard has invocation + JUnit XML
  every required class has actual testcase outcomes
  fail if a class is missing/disabled outside policy
  fail if job is incomplete, timed out, canceled, or test failed
```

Any class present in a manifest yet missing from JUnit XML demands investigation: conditional skip, tag filter, no source, discovery error, `@BeforeAll` crash, or incomplete job. **Never treat a manifest filename as proof the test actually ran.**

## 22. Collecting Container and Application Logs by Owner

Beyond JUnit XML, collect scoped logs:

- PostgreSQL startup, migrations/SQLSTATE, connection-pool errors.
- Kafka/RabbitMQ startup, assignments, offsets, routing, ack/retry, and DLQ.
- Redis cache namespaces and TTL/evictions where relevant.
- Redacted/filtered WireMock request journals by `operationId`.
- Spring logs from API/service/background workers carrying `traceId`/`eventId`.
- Docker resource metrics, Hikari pool waits, and Kafka lag when contention is suspected.

With Testcontainers (example compatible with Testcontainers 1.x):

```java
import org.slf4j.LoggerFactory;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.containers.output.Slf4jLogConsumer;

class ContainerDiagnostics {

    static void capture(PostgreSQLContainer<?> postgres) {
        var logger = LoggerFactory.getLogger("it.postgres");
        postgres.followOutput(
            new Slf4jLogConsumer(logger).withPrefix("postgres-it"));
    }
}
```

Attach while the container is alive and verify logs reach the uploaded file/console. Never assume logs land in artifacts automatically merely from calling `followOutput`. Once a container stops and removes itself, `getLogs()` is unavailable—capture within the live lifecycle.

**Security:** JPA bind parameters, HTTP headers, and Kafka payloads can contain secrets or learner data. Stick to synthetic fixtures, redaction/masking, and proper artifact access/retention controls.

## 23. Fail-Closed Aggregation, Even When a Shard Fails

An aggregator must:

1. Know the expected shard count and manifest artifacts.
2. Read each job's status: success/failure/canceled/timed-out.
3. Verify each shard has an invocation record and `test-exit-code`.
4. Verify JUnit XML exists, parses cleanly, and covers expected tests.
5. Check missing/duplicate classes and skipped/aborted counts per policy.
6. Sum failures/errors/retries and report wall-clock elapsed time accurately.
7. Surface links to logs and replay instructions.
8. Fail the stage if any required shard is incomplete or did not PASS.

Example downstream matrix job (placed under `jobs` alongside section 19's workflow):

```yaml
  summarize:
    runs-on: ubuntu-latest
    if: always()
    needs: [integration]

    steps:
      - uses: actions/download-artifact@v4
        with:
          pattern: integration-shard-*
          path: downloaded
          merge-multiple: false

      - name: Verify mandatory artifacts
        shell: bash
        run: |
          set -euo pipefail
          for shard in 0 1; do
            root="downloaded/integration-shard-$shard"
            test -s "$root/ci-evidence/invocation.txt"
            test -s "$root/ci-evidence/shard-classes.txt"
            test -s "$root/ci-evidence/test-exit-code.txt"
            test "$(cat "$root/ci-evidence/test-exit-code.txt")" = 0

            find "$root/backend/build/test-results/integrationTest" \
              -name '*.xml' -type f | grep -q .
          done
```

This is a **baseline check**, not a replacement for parsing XML and cross-checking manifests against executed inventory. Verify exact `download-artifact` paths under your workflow's zip/path behavior. If a job crashes before uploading artifacts, this step must fail.

The CI provider's overall job status supplies **additional** evidence beyond XML: test cases might pass while post-test teardown or security scans fail. In GitHub Actions, `needs.integration.result` reflects upstream job status and should be checked alongside artifact completeness.

## 24. Parsing JUnit XML as Structured Data

An analyzer should never grep blindly for `<failure>`. JUnit XML may use `<testsuite>` or `<testsuites>` roots, nested/parameterized tests, `<failure>`, `<error>`, `<skipped>`, and durations at multiple levels.

### Aggregation Algorithm

```text
expectedShards = all shards in frozen plan
finalStatus = PASS

for shard in expectedShards:
    verify immutable manifest and invocation are present
    verify job status and test exit code are known
    if missing/incomplete/canceled/failed:
        mark shard INCOMPLETE or FAIL
        finalStatus = FAIL
        continue collecting available evidence

    xmlFiles = list required JUnit XML reports
    if empty or malformed:
        mark shard INCOMPLETE
        finalStatus = FAIL

    cases = parse XML using a proper XML parser
    count passed, failed, errors, skipped/aborted
    collect classname, name, outcome, attempt, duration
    compare executed identities with assigned manifest
    if missing mandatory tests, forbidden skips or failures:
        finalStatus = FAIL

write summary by shard and test identity
write links to invocation, container logs, full JUnit reports
return nonzero if finalStatus != PASS
```

**Notes:**

- Nested tests can alter `classname` formatting; normalize per runner rules.
- Parameterized/dynamic tests generate multiple invocations per class.
- Retry plugins can emit multiple XML entries per test; preserve attempt numbers.
- `testsuite.time` often includes `testcase.time`; never sum both for elapsed stage duration.
- A `@BeforeAll` failure may appear at the container/suite level.
- Missing reports indicate incomplete execution, never zero failures.

If XML parsing fails or reports are truncated, the aggregator must fail closed.

## 25. Operational Metrics for Reports

Illustrative summary table (not real measured data):

| Shard | Assigned Classes | Executed Cases | Failures | Skipped | Job Time | Outcome |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| 0 | 2 | 9 | 0 | 0 | 3m20s | PASS |
| 1 | 2 | 11 | 1 | 0 | 5m18s | FAIL |
| **Total** | **4** | **20** | **1** | **0** | **5m18s critical path** | **FAIL** |

Because shards run concurrently, stage wall time is determined by the **slowest shard**, plus queue/aggregation time. Total runner-minutes is a separate cost metric.

Track additionally:

- Stage elapsed p50/p95, critical shard, and imbalance ratio.
- Per-class duration p50/p90; container/context startup overhead.
- Planned/discovered/executed counts and skipped/aborted counts.
- Rerun counts and failed attempts before passing.
- Docker startup errors, DB pool waits, and Kafka consumer lag.
- Artifact bytes/retention and log volume.

If the stage slows down, break down queue wait, Gradle build, Spring context, Testcontainers startup, test execution, and uploads. Moving classes across shards will not fix a RAM-starved Docker host or saturated shared broker.

## 26. Execution Record: Preserving Conditions for Replay Commands

A machine-readable record (illustrative only; populate with real run metadata):

```yaml
schemaVersion: 1
run:
  id: "ci-298"
  shardIndex: 1
  shardCount: 2
  attempt: 1
source:
  commitSha: "<actual-commit>"
  workingTree: clean
execution:
  shell: bash
  workingDirectory: "repository root"
  executable: "./gradlew"
  arguments:
    - ":backend:integrationTest"
    - "--tests"
    - "com.example.it.EnrollmentConsumerIT"
    - "-PitSeed=41852"
    - "-PitParallel=false"
    - "--no-daemon"
    - "--stacktrace"
  manifest: "ci/shards/shard-1.txt"
  manifestSha256: "<actual-checksum>"
  jdk: "Temurin 21"
  springProfiles: [integration]
  timezone: UTC
  junitParallelEnabled: false
  gradleForks: 1
  seed: 41852
dependencies:
  postgresImage: "<actual-image-ref-or-digest>"
  kafkaImage: "<actual-image-ref-or-digest>"
  mappedPorts: "dynamic; not reused on local"
fixtures:
  namespace: "generated per test owner"
  migrationVersion: "<actual-version>"
  committedBeforeHttp: true
artifacts:
  junitXml: "junit/integration-shard-1"
  gradleLog: "logs/integration-shard-1"
  containerLog: "containers/integration-shard-1"
result:
  exitCode: 1
  completed: true
secrets:
  requiredNames: ["TEST_PROVIDER_API_KEY"]
  valuesRecorded: false
```

For shards with many classes, point the record to the **immutable manifest** and include its checksum rather than error-prone inline lists. The record must answer:

- **What:** commit, test inventory/task, selectors/tags, shard ID.
- **How:** executable, argument array, working directory, shell, JDK, profiles, JUnit/Gradle concurrency.
- **With what:** dependency image refs, migration/schema, seed, fixture namespace, and feature flags.
- **What happened:** exit code, expected/observed cases, logs, report status.
- **Security:** required secret variable names only, zero values.

While a single command string is handy for display, an argument array preserves flag/quoting semantics cleanly across Bash and PowerShell.

## 27. Replaying One Test Class on Linux/macOS

Sample commands when CI fails in `com.example.it.EnrollmentConsumerIT`, profile `integration`, seed `41852`, task `:backend:integrationTest`:

```bash
git rev-parse HEAD
git status --short
./gradlew --version
docker info

SPRING_PROFILES_ACTIVE=integration \
IT_RUN_ID=local-repro-001 \
./gradlew :backend:integrationTest \
  --tests 'com.example.it.EnrollmentConsumerIT' \
  -PitSeed=41852 \
  -PitParallel=false \
  --no-daemon --stacktrace --info
```

Run from the exact CI working directory and commit. `-PitSeed` and `-PitParallel` reach the test JVM **only if the build script maps them** as in section 18. If CI used a full shard manifest and different JUnit parallelism, this single-class run is a narrowing step, **not equivalent to the full CI run**.

### Post-Local-Run Verification

- Right task ran and discovered/executed tests; never treat exit 0 with 0 tests as passing.
- JUnit XML includes the target class/method.
- Spring profile, database engine/migrations, and Kafka topic/group match.
- Dependency observer positive controls pass.
- Classify outcome as `SAME_FAILURE`, `DIFFERENT_FAILURE`, `PASS`, or `INFRA_FAILURE`.
- Record differences in JDK, OS, Docker topology, worker count, seed, and resource load.

Never copy CI Docker mapped ports/hostnames locally; Testcontainers must allocate fresh local endpoints.

## 28. Replaying on Windows PowerShell

PowerShell uses different quoting, environment variables, and line continuation than Bash. To avoid syntax errors, use single-line commands:

```powershell
git rev-parse HEAD
git status --short
.\gradlew.bat --version
docker info

$oldProfile = $env:SPRING_PROFILES_ACTIVE
$oldRunId = $env:IT_RUN_ID

try {
    $env:SPRING_PROFILES_ACTIVE = "integration"
    $env:IT_RUN_ID = "local-repro-001"

    & .\gradlew.bat :backend:integrationTest --tests "com.example.it.EnrollmentConsumerIT" -PitSeed=41852 -PitParallel=false --no-daemon --stacktrace --info

    if ($LASTEXITCODE -ne 0) {
        Write-Output "Gradle exit code: $LASTEXITCODE"
    }
}
finally {
    if ($null -eq $oldProfile) {
        Remove-Item Env:\SPRING_PROFILES_ACTIVE -ErrorAction SilentlyContinue
    } else {
        $env:SPRING_PROFILES_ACTIVE = $oldProfile
    }
    if ($null -eq $oldRunId) {
        Remove-Item Env:\IT_RUN_ID -ErrorAction SilentlyContinue
    } else {
        $env:IT_RUN_ID = $oldRunId
    }
}
```

This is a template, not a command executed in the workspace. If the path contains spaces, `Set-Location "D:\...\repository"` with the **actual path** beforehand. Never place credentials in commands/history/logs. The PowerShell snippet prints the exit code; in automation, propagate nonzero exit codes up the pipeline rather than merely printing them.

## 29. Replaying the Full Shard When Failures Stem from Cross-Test Interaction

Bash using the manifest from the exact commit/plan version:

```bash
manifest='ci/shards/shard-1.txt'
test -s "$manifest"

args=()
while IFS= read -r testClass || [[ -n "$testClass" ]]; do
  [[ -z "$testClass" || "$testClass" == \#* ]] && continue
  args+=(--tests "$testClass")
done < "$manifest"

if [[ ${#args[@]} -eq 0 ]]; then
  echo "Empty manifest" >&2
  exit 2
fi

SPRING_PROFILES_ACTIVE=integration \
IT_RUN_ID=local-full-shard \
./gradlew :backend:integrationTest \
  "${args[@]}" \
  -PitSeed=41852 -PitParallel=false \
  --no-daemon --stacktrace
```

PowerShell with an argument array:

```powershell
$classes = @(Get-Content -LiteralPath ".\ci\shards\shard-1.txt" |
    Where-Object { $_.Trim() -ne "" -and
                   -not $_.Trim().StartsWith("#") })

if ($classes.Count -eq 0) {
    throw "No classes in manifest"
}

$gradleArgs = @(":backend:integrationTest")
foreach ($testClass in $classes) {
    $gradleArgs += @("--tests", $testClass.Trim())
}
$gradleArgs += @("-PitSeed=41852", "-PitParallel=false",
                 "--no-daemon", "--stacktrace")

& .\gradlew.bat @gradleArgs
if ($LASTEXITCODE -ne 0) {
    throw "Shard failed: $LASTEXITCODE"
}
```

For local replays, pull the manifest **saved inside the CI failure artifacts**. If a later commit rebalanced classes across shards, do not use the newer manifest.

If a class passes alone yet fails inside the full shard, inspect shared fixtures, cached contexts, Redis prefixes, Kafka groups/offsets, WireMock resets, and pool/CPU pressure. Never declare the code sound just because the bug vanishes under lower load.

## 30. Failure Signature Triage Runbook

| Symptom | Check First | Avoid Doing |
| --- | --- | --- |
| Docker startup failure | Daemon, image pull, CPU/RAM/disk | Editing business service code |
| Flyway migration failure | History, SQLSTATE, schema | Disabling migrations, turning on `ddl-auto=create` |
| PostgreSQL connection timeout | Pool, DB connections, shard count | Raising timeouts infinitely |
| Empty Kafka observer | Topic/group/assignment/offset | Concluding nothing published prematurely |
| Duplicate notification | Event ID, attempts, dedup rows, HTTP journal | Counting physical deliveries as logical effects |
| WireMock 404 | Gateway URL and request journal | Unconditionally resetting a shared server |
| Redis key disappeared | Key prefix/eviction/sibling cleanup | Permanently disabling parallelism |
| Export file overwritten | Owned temp root, open handles | Deleting the whole workspace |
| CI-only flakiness | Manifest, fixture ownership, pool metrics | Dismissing because "local is green" |
| Missing artifact | Upload condition, job cancellation, paths | Assuming "0 failures = pass" |
| Gradle exits 0, zero tests | Test filter, source set, discovery | Marking the gate green |

When local reproduction does not match, report:

```text
REPRO_STATUS=PARTIAL
CI_OUTCOME=FAILED
LOCAL_OUTCOME=PASSED
MATCHED=commit, task, test class, JDK, seed
NOT_MATCHED=CI parallel workload, Kafka shared capacity
EVIDENCE=JUnit XML, invocation, container logs
NEXT_ACTION=rerun full shard on comparable runner
            and inspect consumer assignment/DB pool
```

A local PASS under differing conditions never invalidates a CI failure.

## 31. Exercising the FAIL Path Before Accepting the Workflow

Validating a pipeline with a single green run is unsafe. Exercise intentional failures in a **disposable test environment**, then restore code/config:

1. **Intentional wrong assertion:** JUnit XML records the failure, Gradle exits nonzero, pipeline FAILS, and logs upload.
2. **Docker unavailable or image pull failure:** job reports setup/infrastructure failure rather than passing business tests.
3. **Flyway migration mismatch:** context fails clearly; Hibernate does not auto-create the schema to mask it.
4. **Missing manifest:** preflight fails before running tests.
5. **Empty manifest:** prevents running 0 tests and passing.
6. **Non-matching class selector:** discovery/filter or post-execution coverage validator fails.
7. **Missing required JUnit XML:** aggregator marks `INCOMPLETE`.
8. **One shard canceled/timed out:** aggregator refuses to mark green from remaining shards.
9. **Kafka observer reads wrong topic/group:** positive control fails rather than falsely passing negative assertions.
10. **Synthetic token redaction test:** pipeline never exposes raw tokens in artifacts when masking is required.
11. **Two shards sharing a Redis fixture:** isolation control detects collision before switching to unique prefixes.
12. **First attempt fails, rerun passes:** report preserves the failed attempt and reliability metric.
13. **Teardown fails after tests pass:** exit status does not mask critical infrastructure cleanup failures.

### Given–When–Then Matrix

| Given | When | Then |
| --- | --- | --- |
| Wrong business assertion | Run `integrationTest` | Job FAILS, XML/logs contain failure |
| Docker unavailable | Testcontainers starts | Setup error, no fake PASS |
| Missing manifest | CI preflight | Job FAILS with clear reason |
| Selector matches nothing | Gradle run | Coverage validator FAILS |
| Missing XML | Summary step | Stage `INCOMPLETE`/`FAIL` |
| One shard canceled | Aggregator | Does not report pass from remaining shards |
| Worker not yet terminal | Negative oracle | Does not pass early without evidence |
| Cache prefix collision | Parallel CI | Isolation test catches it |
| Synthetic secret marker in output | Artifact scan/redaction | Marker never leaks outside permitted scope |
| Retry PASSES after FAILED | Attempt aggregation | Failed attempt remains counted |

**Never use real credentials or modify live user-facing databases** for fail-path drills. Afterward, restore all faults/selectors/migrations per policy before official handover.

## 32. Handover Package and Recipient Responsibilities

The handover bundle should include a concise metadata table:

| Item | Value to Confirm |
| --- | --- |
| Repository/commit | Repo URL and reviewed commit |
| Workflow | CI provider, workflow/job names, triggers |
| Test task | `:backend:integrationTest` or actual task |
| Test inventory | Discovery source, tags, shard plan version |
| Dependencies | Testcontainers versions/images and shared services |
| Fixtures | Namespace policy, transaction/cleanup ownership |
| Runtime | JDK, Gradle wrapper, CI runner/Docker profile |
| Reports | JUnit XML/HTML, aggregator, and links |
| Logs | Redacted app/container logs, correlation conventions |
| Replay | Invocation record, Bash/PowerShell, single-class/full-shard |
| Stability | Timeouts, retry/flake policy, resource limits |
| Security | Secret injection, artifact access, retention |
| Ownership | Pipeline owner, product/infra/escalation contacts |

### Handing-Over Team Must Prove

- At least one successful run and one intentionally failed run with full artifacts.
- Test discovery omits no new classes and the aggregator catches missing/canceled shards.
- Report readers can trace from test failure to `operationId`/`eventId`/`traceId` in logs.
- Replay commands are generated from invocation records rather than human memory.
- Resource cleanup leaves other tests intact; concurrency limits fit DB/broker/runner capacity.
- Secret values appear nowhere in logs, XML, HTML, or commands.
- Clear runbook stating when to escalate to product engineers, test-infra owners, or security.

### Receiving Team Must Be Able To

1. Open the exact run/commit and read a shard's JUnit XML/HTML.
2. Locate the invocation record and class-to-shard manifest for that failure.
3. Re-run at least one class using the matching task/selector/profile.
4. Know when to escalate from single-class to full-shard replay.
5. Identify the failing boundary: API response, DB commit, broker event, consumer projection, or external call.
6. Distinguish `FAILED`, `INCOMPLETE`, `SKIPPED`, and `PASS`.
7. Know who owns unassigned new tests or Docker runner outages.

**Handover is complete when recipients can trace independently from a CI failure to evidence and replay commands**, not simply when implementers say "it's green".

## 33. Self-Assessment Questions

1. Why might a green CI job still fail to verify integration tests adequately?
2. How do JUnit XML reports, Gradle logs, and execution records differ?
3. How should a pipeline react when a new test is unassigned to any shard?
4. Why is a `--tests` filter matching 0 tests a gate risk?
5. Does `maxParallelForks=1` guarantee JUnit never runs concurrent methods?
6. Does `@ResourceLock` lock resources across two separate CI runner processes?
7. What does Testcontainers provide that a mocked repository cannot?
8. Why must real migrations be verified before Hibernate validation?
9. Why does HTTP 201 not prove the consumer finished?
10. Why does an empty Kafka poll not prove nothing was published?
11. When using `tee`, why do you need `pipefail` or `PIPESTATUS[0]`?
12. What does `if: always()` guarantee on upload steps, and when can artifacts still be lost?
13. Why must the aggregator know the expected shard count independently?
14. What environment details can JUnit XML omit?
15. Why cannot total testcase durations serve as stage elapsed time?
16. What must be saved to replay the exact commit/Gradle task/JUnit mode?
17. Does `-PitSeed=41852` automatically become `System.getProperty("it.run.seed")` in the test JVM?
18. Why might local `./gradlew test` not match CI `integrationTest`?
19. How do PowerShell and Bash differ when passing argument arrays and environment variables?
20. Why never copy CI's Docker mapped port onto a local machine?
21. If a failing class passes alone yet fails in the full shard, what does that suggest?
22. Why include `runId`/`operationId`/`eventId` in structured logs?
23. When can DEBUG/TRACE logging do more harm than good?
24. Why deliberately test missing JUnit XML and canceled-shard paths?
25. Does a passing rerun erase the earlier FAILED attempt?
26. Why does `@Transactional` on the test thread fail to roll back a Kafka listener transaction?
27. How do you catch a test watching the wrong Kafka topic and reporting a false "no event"?
28. When is a dedicated container needed instead of per-test namespaces?
29. Which details must never appear in command/log artifacts for security?
30. What proves the receiving team is genuinely ready to maintain the pipeline?

## 34. Handover Acceptance Checklist

- [ ] Business scope and expected integration boundaries documented.
- [ ] Test inventory/discovery, tags, and Gradle task aligned.
- [ ] Shard manifests carry commit/version/checksum with zero missing/duplicate classes.
- [ ] Gradle/JUnit actually executes tests; zero executed tests never passes.
- [ ] PostgreSQL/messaging/Redis/HTTP stubs use real Testcontainers/endpoints.
- [ ] Migrations, Spring profiles, fixture commits, and transaction boundaries verified.
- [ ] Distinct namespaces/ownership applied for DB rows, broker topics/groups, cache keys, and file roots where needed.
- [ ] Positive controls and async completion evidence included in assertions.
- [ ] JUnit XML/HTML reports reflect the right task and clear test identities.
- [ ] Application/container logs include correlation IDs sufficient to isolate failing phases.
- [ ] Logs and reports contain zero passwords, JWTs, tokens, or real learner data.
- [ ] Gradle exit codes are never masked by `tee` or CI scripts.
- [ ] Artifact uploads execute even when the test step fails.
- [ ] Aggregator fails on missing/malformed XML or canceled/timed-out shards.
- [ ] Skipped/aborted/retried cases are accounted for per policy, never hidden.
- [ ] Stage elapsed time, per-shard duration, and total runner-minutes are kept distinct.
- [ ] Execution records capture args, executable, workdir, shell, JDK, profile, and seed.
- [ ] Dependency image refs, fixture namespaces, migration versions, and manifest hashes are stored.
- [ ] Single-class and full-shard replay commands provided for both Bash and PowerShell.
- [ ] Local replays verify executed test counts and real dependencies.
- [ ] Intentional assertion failures, missing manifests/XML, and cancellation paths tested.
- [ ] Artifact retention and access controls approved.
- [ ] Owners, escalation paths, and triage runbooks assigned.
- [ ] Recipients can read reports and replay failures independently.
- [ ] Unverified scope limits (production load, multi-region brokers, legacy data upgrades) documented explicitly.

## 35. Summary

**Handing over an integration testing pipeline means handing over evidence and reproducibility, not just a green workflow.** Gradle/JUnit must execute the full inventory; Spring TestContext, Testcontainers, database migrations, fixtures/transactions, and messaging boundaries must have clear ownership and lifecycles. JUnit XML records per-test outcomes, correlated logs connect API–DB–broker–HTTP hops, while shard manifests and execution records answer **what ran, with which command, in which environment**.

A trustworthy pipeline **fails closed** whenever tests, reports, or shards are missing—never masking errors with silent reruns or empty selectors. Paired with Bash/PowerShell replay recipes, sanitized logs, signature-based triage runbooks, and recipients who have independently reproduced a failure, the team can maintain a fast, stable, trustworthy CI integration suite that catches real integration bugs.
