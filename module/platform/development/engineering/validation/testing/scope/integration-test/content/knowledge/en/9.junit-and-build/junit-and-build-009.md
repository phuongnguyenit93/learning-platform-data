# Running a Single Test from an IDE, Command Line, or CI

> **Chapter:** JUnit and Build  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`  
> **Scope:** Learn to design integration tests verifying real interactions across APIs, services, databases, messaging, and external dependencies; practice JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to keep CI suites stable.

When an integration test fails, developers usually want to re-run **that exact test** rather than waiting minutes or hours for the entire suite. Test selection must preserve what matters: **the same test engine, Spring configuration, real dependencies, fixtures, and assertions**. If the IDE runs one path while CI runs another, a green run on a developer laptop may fail to confirm the bug is actually fixed.

## Learning Objectives

After this lesson, you can:

1. Distinguish selecting a **test method**, **test class**, **test task**, and **test suite**, and explain the isolation level each provides.
2. Run a single JUnit 5 test in an IDE, Maven Surefire, Maven Failsafe, and Gradle; understand how test names and tasks affect **discovery**.
3. Reproduce a Spring Boot + PostgreSQL Testcontainers integration test faithfully from local to CI using the project's build wrapper.
4. Read execution results and verify a test actually ran rather than being skipped, unmatched, or run under the wrong task.
5. Diagnose IDE/CLI/CI differences in JDK, working directory, active profiles, ports, Docker runtime, environment variables, parallelism, and Spring contexts.
6. Design tests with independent fixtures, transactions, and cleanup so running in isolation never hides order dependencies or shared-resource bugs.

## 1. What Does "Running a Single Test" Actually Mean?

A JUnit test can be selected at several granularities:

| Selection Level | Example | What Typically Executes | When to Use |
|---|---|---|---|
| **Method** | `OrderApiIT.createsOrder()` | Selected method plus `@BeforeEach`, `@AfterEach`, `@BeforeAll`, extensions/containers | Investigating a specific failure path |
| **Class** | `OrderApiIT` | All discovered test methods in the class, including nested/parameterized tests | Verifying all behavior of one boundary |
| **Name/tag filter** | `*Order*IT` or `@Tag("integration")` | Tests matching the pattern/tag per engine/build tool | Running a small group of integration tests |
| **Build test task** | Gradle `test`/`integrationTest`, Maven Surefire/Failsafe | Tests chosen by task/plugin and includes/excludes | Verifying one test layer |
| **Lifecycle/pipeline** | Maven `verify`, Gradle `check`, CI workflow | May run multiple tasks, suites, and extra steps | Pre-merge/release verification |

Running a single **method** does not mean only one Java line runs: JUnit extensions, Spring context, `@BeforeAll`, database migrations, and Testcontainers startup may still execute. Those are necessary preconditions for that method. Conversely, running `verify` with a Failsafe filter selecting one class **does not necessarily skip Surefire unit tests**.

A practical rule:

> Choose **the smallest scope that reproduces the failure faithfully**; after fixing it, re-run **the relevant test layer** and required checks before merging.

### Example Scenario

An ordering app has the flow:

```mermaid
flowchart LR
    C["TestRestTemplate"] -->|"POST /orders"| API["Orders API"]
    API --> S["OrderService"]
    S --> DB[("PostgreSQL Testcontainers")]
    S --> OUT[("Outbox table")]
    OUT -.-> PUB["Outbox publisher"]
    PUB -.-> K[("Kafka")]
```

Test `OrderApiIT.createsOrderAndOutbox()` sends a real HTTP request to Spring Boot on `RANDOM_PORT`, verifies a `201` response, and queries two PostgreSQL tables via JDBC. When that method fails, you can run it alone to debug transactions or migrations without running unrelated Kafka consumer tests.

**Limitation:** this test only proves DB/outbox on the chosen path; it does not prove events reach Kafka unless the broker is inside the test's boundary.

## 2. Before Selecting a Test: Identify the Tooling in Use

At minimum, check:

- **JUnit Platform/Jupiter:** does the method use `@Test`, `@ParameterizedTest`, or `@TestFactory`? Which test engine is configured?
- **Build tool:** Maven or Gradle? Prefer the project-supplied wrapper `mvnw`/`gradlew` to avoid build-version drift.
- **Grouping strategy:** Maven Surefire for unit tests and Failsafe for integration tests, or Gradle `test` plus a separate `integrationTest` task?
- **Fully qualified name:** e.g., `com.example.orders.OrderApiIT`, method `createsOrderAndOutbox`.
- **Infrastructure:** does the test need Docker/Testcontainers, HTTP stubs, brokers, schema migrations, or test credentials?
- **Profiles/configuration:** which `application-test.yml`, `@ActiveProfiles("test")`, system properties, or env vars are part of the test contract?

The name `OrderApiIT` **does not force** Maven/Gradle to run the test in "integration mode." Discovery depends on includes/excludes on the test task/plugin. A project might run `*IT` inside `test` or in a dedicated task. Never guess solely from the file suffix.

### How Maven and Gradle Differ in Test Selection

| Question | Maven | Gradle |
|---|---|---|
| Common JUnit runner | Maven Surefire / Failsafe | `Test`-typed tasks |
| Default unit tests | Surefire in `test` phase | `test`, usually attached to `test` source set |
| Dedicated integration tests | Failsafe bound to `integration-test` and `verify` when configured | `integrationTest` task if created/configured |
| Select one class/method | `-Dtest=Class#method` or `-Dit.test=Class#method` | `--tests "package.Class.method"` |
| Filter by tag | Plugin/platform configuration | JUnit Platform `includeTags`/`excludeTags` on task |
| Typical reports | `target/surefire-reports` or `target/failsafe-reports` | `build/test-results/<task>` and `build/reports/tests/<task>` |

These report paths are **common defaults** and can be customized by build scripts.

## 3. Sample JUnit 5 Integration Test for Targeted Execution

Assume a Spring Boot app has `POST /orders` accepting `requestId`, `customerId`, `sku`, and `quantity`, returning JSON with `orderId`; migrations create `orders` and `outbox_events`. The test below enters via HTTP and uses real PostgreSQL.

```java
import com.fasterxml.jackson.databind.JsonNode;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import java.util.Map;
import java.util.UUID;
import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrderApiIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_it")
            .withUsername("it")
            .withPassword("it");

    @DynamicPropertySource
    static void registerDb(DynamicPropertyRegistry properties) {
        properties.add("spring.datasource.url", postgres::getJdbcUrl);
        properties.add("spring.datasource.username", postgres::getUsername);
        properties.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;

    @Test
    void createsOrderAndOutbox() {
        String requestId = "it-" + UUID.randomUUID();
        var request = Map.of(
            "requestId", requestId,
            "customerId", "customer-001",
            "sku", "BOOK-001",
            "quantity", 2
        );

        ResponseEntity<JsonNode> response =
            http.postForEntity("/orders", request, JsonNode.class);

        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.CREATED);
        assertThat(response.getBody()).isNotNull();
        UUID orderId = UUID.fromString(
            response.getBody().path("orderId").asText());

        Integer orders = jdbc.queryForObject(
            "SELECT COUNT(*) FROM orders WHERE id = ? AND request_id = ?",
            Integer.class, orderId, requestId);
        Integer events = jdbc.queryForObject(
            "SELECT COUNT(*) FROM outbox_events " +
            "WHERE aggregate_id = ? AND event_type = ?",
            Integer.class, orderId, "OrderCreated");

        assertThat(orders).isEqualTo(1);
        assertThat(events).isEqualTo(1);
    }
}
```

**Applicability conditions:** this is a teaching template, not a test already run against a learner's repository. It needs the real application, migrations, a valid SKU fixture, Spring Boot Test/JDBC dependencies, JUnit Jupiter, AssertJ, Testcontainers, and a container runtime. If the service calls an Inventory API, start an appropriate HTTP stub so the flow stays on target. Both HTTP and PostgreSQL ports are assigned dynamically.

### What Must Remain True When Running Only One Method?

1. The Testcontainers extension starts PostgreSQL per its declared lifecycle.
2. Spring TestContext creates the application context, reads the JDBC URL from the container, and runs migrations per config.
3. `TestRestTemplate` sends a real request to Spring Boot's listening port.
4. Fixtures/`requestId` never depend on an earlier test method having run.
5. Assertions verify the response and committed rows, not merely an `orderId` returned by a mock.

**Do not** fix a standalone-run failure by removing `@Testcontainers` or mocking the repository: that changes which boundary the test checks. If a test only passes when another class seeded a SKU first, that is an order dependency to fix with explicit fixtures.

## 4. Running a Single Test in an IDE

### IntelliJ IDEA

1. Open `OrderApiIT` in `src/test/java` or `src/integrationTest/java`, depending on project structure.
2. Click the **Run** gutter icon beside `createsOrderAndOutbox` to run just that method, or beside the class name to run the whole class.
3. Choose **Run** or **Debug**; in Debug, place breakpoints where you want to inspect HTTP, transactions, or fixtures.
4. In the results tree, confirm the method actually executed; read stack traces, stdout/stderr, and Spring/Testcontainers startup output.
5. When comparing with CI, check **Build and run using / Run tests using** or equivalent settings: whether the IDE uses the IntelliJ test runner or **delegates to Gradle**. Those two modes can use different tasks, classpaths, JVM arguments, or build-script settings.

Menu labels and UI vary across IDE versions. What matters is preserving **the selected JUnit method, test runner, and runtime configuration**.

### Eclipse and Other IDEs

In Eclipse with JUnit 5 support, select the class or method and choose **Run As → JUnit Test**, verifying the executed test list and failure traces. In VS Code with Java Testing extensions, click the run/debug icon beside the test or in Test Explorer. Other IDEs follow the same principles.

### Why Is the IDE Green While CLI Is Red?

| Divergence | Symptom | How to Reconcile |
|---|---|---|
| IDE uses a different JDK than the build tool | Bytecode, dependency, or behavior differences | Align project JDK, IDE test runner, and CI toolchain |
| IDE runner differs from Gradle/Maven | Different discovery, tags, or properties | Run the exact build task from terminal or delegate tests to the build tool |
| Different working directory | Relative fixture paths fail to load | Use classpath resources or explicit paths; compare working directories |
| Different active profile/env | Hits real DB or wrong stub URL | Check `@ActiveProfiles`, env vars, and properties |
| Docker only works on local laptop | CI cannot start Testcontainers | Check container runtime, daemon, permissions, and networking |
| Test class relies on stale state | IDE run PASS, clean CLI FAIL | Remove order coupling; manage fixture/context/container lifecycles |
| IDE skips resource-generation tasks | Missing migrations/schemas/event fixtures | Verify how the build generates test resources and classpaths |

When divergence is suspected, **use the build tool's CLI command as the canonical reproduction path**, then check whether the IDE matches it.

## 5. Maven Surefire: Selecting Unit Tests or `test`-Phase Tests

Maven Surefire normally runs tests in the `test` phase. Default patterns typically include `Test*`, `*Test`, `*Tests`, and `*TestCase`, though projects may customize them. Suppose you have `OrderServiceTest` and method `rejectsNegativeQuantity`.

**Linux/macOS (or Unix-style wrapper shells):**

```bash
./mvnw -Dtest=OrderServiceTest test
./mvnw "-Dtest=OrderServiceTest#rejectsNegativeQuantity" test
```

**Windows PowerShell:**

```powershell
.\mvnw.cmd "-Dtest=OrderServiceTest#rejectsNegativeQuantity" test
```

In these commands:

- `-Dtest=Class` tells Surefire which class to select.
- `-Dtest=Class#method` narrows to one method. Quote `#` and wildcards when the shell might treat them specially.
- `test` is the Maven lifecycle phase; preceding phases (`compile`, `test-compile`) run as needed.
- If a project runs `*IT` in Surefire too, `-Dtest=OrderApiIT` selects it; if `*IT` is routed to Failsafe, see the next section.

### Results Must Be Verified

After running, check **Tests run / Failures / Errors / Skipped** and reports in `target/surefire-reports`. Exiting 0 while reporting **0 tests executed** is not proof a test passed. When a filter matches nothing, how Surefire handles it depends on version and configuration (it may fail reporting no matching tests).

**Never pass `-DskipTests` or `-Dmaven.test.skip=true`** when the goal is verifying tests: those flags prevent tests from running. Never treat a skipped "SUCCESS" build as fix verification.

## 6. Maven Failsafe: Selecting Integration Tests in the Right Lifecycle

Many projects name integration tests `*IT` or `IT*` and use Maven Failsafe. Common Failsafe patterns are `IT*`, `*IT`, and `*ITCase`, though projects can override them. Failsafe is normally configured with two goals:

- `failsafe:integration-test` runs integration tests in the `integration-test` phase.
- `failsafe:verify` inspects results and fails the build appropriately in `verify`.

**Select only `OrderApiIT` in Failsafe:**

```bash
./mvnw "-Dit.test=OrderApiIT" verify
```

**Select method `createsOrderAndOutbox`:**

```bash
./mvnw "-Dit.test=OrderApiIT#createsOrderAndOutbox" verify
```

**Windows PowerShell:**

```powershell
.\mvnw.cmd "-Dit.test=OrderApiIT#createsOrderAndOutbox" verify
```

These commands only behave as expected **if the Failsafe plugin is configured and bound to the lifecycle** in the build. A default Maven project does not automatically bind Failsafe integration-test execution. Inspect logs to see which goals actually ran.

### Distinguishing `-Dtest` from `-Dit.test`

| Parameter | Target Plugin | Situation |
|---|---|---|
| `-Dtest=OrderServiceTest` | Surefire | Selects tests executed by Surefire |
| `-Dtest=OrderApiIT` | Surefire | May run the IT class under Surefire if config/classpath matches; **not automatically Failsafe** |
| `-Dit.test=OrderApiIT` | Failsafe | Selects integration tests when the plugin is configured |
| `-Dit.test=OrderApiIT#createsOrderAndOutbox` | Failsafe | Selects a single integration test method |

**Important note:** `mvn verify` runs the entire lifecycle up to `verify`. Even when `-Dit.test` filters Failsafe down to one method, Maven can still run **Surefire unit tests and other plugins** in earlier phases. Thus "selecting one integration test in Failsafe" does not always mean "only one test runs in the whole build command." If you genuinely need to skip other tests, configure per-plugin flags deliberately rather than passing a blanket skip flag that drops the integration test too.

After execution, inspect `target/failsafe-reports` to verify the method appears with a real PASS/FAIL status. Avoid invoking `failsafe:integration-test` alone without `verify` when CI should enforce failures.

## 7. Gradle: Running a Specific Class or Method with `--tests`

Gradle uses `Test`-typed tasks to run JUnit. Java projects typically have `test`; if integration tests use a separate source set, there is often an `integrationTest` task declared by the team.

**Linux/macOS:**

```bash
# A class in the test task:
./gradlew test --tests "com.example.orders.OrderServiceTest"

# A method in the test task:
./gradlew test --tests "com.example.orders.OrderServiceTest.rejectsNegativeQuantity"

# If the project defines an integrationTest task:
./gradlew integrationTest --tests "com.example.orders.OrderApiIT"

# A single integration test method:
./gradlew integrationTest --tests "com.example.orders.OrderApiIT.createsOrderAndOutbox"
```

**Windows PowerShell:**

```powershell
.\gradlew.bat test --tests "com.example.orders.OrderServiceTest.rejectsNegativeQuantity"
.\gradlew.bat integrationTest --tests "com.example.orders.OrderApiIT.createsOrderAndOutbox"
```

`--tests` is a **test-name filter on a `Test` task**. It does not add `OrderApiIT` to the classpath if the class lives in another source set; it works only when the class is compiled and belongs to the invoked task.

### Minimal JUnit Platform Configuration

In Gradle Kotlin DSL projects, test tasks must enable JUnit Jupiter:

```kotlin
tasks.test {
    useJUnitPlatform()
}
```

If an `integrationTest` source set already exists, its task can be declared like:

```kotlin
// Assumes sourceSets["integrationTest"] is already configured.
tasks.register<Test>("integrationTest") {
    group = "verification"
    description = "Run integration tests"

    testClassesDirs = sourceSets["integrationTest"].output.classesDirs
    classpath = sourceSets["integrationTest"].runtimeClasspath
    useJUnitPlatform()
    shouldRunAfter(tasks.test)
}
```

This is an **illustrative fragment**, not a complete build script: the `integrationTest` source set, configurations/dependencies, and classpaths must be created first, or Gradle will fail complaining of a missing source set. `shouldRunAfter` only orders tasks **when both are scheduled**; it does not force `test` to run before `integrationTest`. To include integration tests in Gradle `check`, wire `check`'s dependencies explicitly.

### Verifying the Test Actually Ran

- Inspect task output: `> Task :integrationTest` and test/failure counts in the report.
- Open `build/test-results/integrationTest` or `build/reports/tests/integrationTest` per project setup.
- If Gradle reports **No tests found for given includes**, check package, class/method spelling, source set, task, and engine. Do not loosen wildcards blindly until green without knowing what executed.
- Gradle may report `UP-TO-DATE` or reuse build cache when inputs/outputs haven't changed; when **you need a fresh execution to reproduce a runtime bug**, pass `--rerun-tasks` to the chosen task. Note this flag can also re-run upstream dependent tasks and increase cost.

Example re-running a previously executed case:

```bash
./gradlew integrationTest --tests "com.example.orders.OrderApiIT.createsOrderAndOutbox" --rerun-tasks
```

Never use `--rerun-tasks` as a fix for flaky tests. If a test only passes on retries, investigate fixtures, races, timeouts, or dependency state.

## 8. Multi-Module Builds: Selecting the Right Module and Task

In larger repositories, `OrderApiIT` may live in module `orders-service` while commands run at the repository root. Naming **the right test in the wrong module** can report 0 tests or class not found.

### Multi-Module Maven

Suppose the root project has a Maven module with artifactId `orders-service`:

```bash
./mvnw -pl :orders-service "-Dit.test=OrderApiIT#createsOrderAndOutbox" verify
```

`-pl` selects the module; `-am` also builds required upstream modules from source, though filters/plugin executions may then apply across other modules and fail with "no matching tests" in modules lacking that class. Add `-am` only when needed and watch how your build handles filters across dependent modules.

```bash
# Use when upstream modules must also be built;
# check plugin configuration and reports per module.
./mvnw -pl :orders-service -am "-Dit.test=OrderApiIT" verify
```

**Note:** Failsafe must be configured in the target module; Maven `verify` may still run Surefire and other lifecycle goals. Report directories typically reside under `orders-service/`, not necessarily at root.

### Multi-Project Gradle

If a subproject has path `:orders-service` and an `integrationTest` task:

```bash
./gradlew :orders-service:integrationTest --tests "com.example.orders.OrderApiIT.createsOrderAndOutbox"
```

The `:orders-service:` prefix targets the right subproject's task. Adjust if your project uses different paths or module names. Do not run `:orders-service:test` expecting it to pick up `src/integrationTest/java` if source sets are separated.

### Rules to Avoid "Valid Syntax, Wrong Outcome" Commands

1. Identify which module/source set holds the class.
2. Identify which task/plugin executes that source set.
3. Select the method with that task/plugin's exact syntax.
4. Read execution reports to confirm the test was **discovered and run**.
5. If pipelines require migrations/stub initialization, ensure the task has the right dependencies and environment.

## 9. One JUnit 5 Method Does Not Always Mean One Execution

The test engine controls how test cases are discovered and executed, so "filtering by method name" depends on test type.

| JUnit 5 Construct | Example | When Selecting Method |
|---|---|---|
| Regular `@Test` | `createsOrderAndOutbox()` | Typically one test invocation |
| `@ParameterizedTest` | `rejectsInvalidQuantity(int quantity)` | Runs **multiple invocations** across all provided arguments |
| `@RepeatedTest` | `createsOrderRepeatedly()` | Repeats method for configured iterations |
| `@TestFactory` | `dynamicOrderTests()` | Generates dynamic tests at runtime; filtering individual cases differs from static methods |
| `@Nested` | `OrderApiIT.InvalidRequests.rejects...` | Display name, JVM class name, and nested filter syntax can differ |
| `@Disabled` / assumptions | Disabled or aborted tests | Can appear in reports without executing assertions |

Example:

```java
@ParameterizedTest
@ValueSource(ints = {0, -1, 1000})
void rejectsInvalidQuantity(int quantity) {
    // Each value generates one invocation of the same method.
}
```

Filtering by `rejectsInvalidQuantity` normally selects **the method with all invocations** supplied by JUnit rather than only the first argument. IDEs may allow re-running a single invocation from the test tree, whereas CLI/build tools vary by engine version.

### Tag Filtering Differs from Name Filtering

`@Tag("integration")` is metadata for selecting **a set** of tests:

```java
@Tag("integration")
class OrderApiIT {
    @Test
    void createsOrderAndOutbox() { /* ... */ }
}
```

Gradle Kotlin DSL example:

```kotlin
tasks.test {
    useJUnitPlatform {
        includeTags("integration")
    }
}
```

With Maven Surefire/Failsafe, tag filtering uses JUnit Platform group parameters (such as `groups`) depending on plugin/version. A tag does not isolate one method if multiple tests share it; `-Dtest`/`--tests` filter by **name**, while still obeying any other active filters.

## 10. CI: Running the Right Test and Recording Verifiable Results

Running a single integration test in CI is usually done to reproduce a failure quickly or check a focused change. Keep runtime conditions close to standard builds:

- Check out **the exact commit** under evaluation.
- Keep JDK/toolchain, Maven/Gradle wrappers, dependencies, and test profiles consistent.
- Ensure a container runtime is available when using Testcontainers; never skip real PostgreSQL/Kafka simply because CI lacks Docker.
- Grant the runner permissions to create containers/networks, pull images (or use image caches), and reach dynamic ports.
- Isolate fixtures/namespaces per CI job to prevent cross-pipeline collisions.
- Collect JUnit reports and container logs on failure to verify root causes.

### GitHub Actions Example: Running One Failsafe Integration Test

```yaml
name: Focused integration test
on:
  workflow_dispatch:

jobs:
  order-api-it:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"
      - name: Run selected integration method
        run: ./mvnw -B "-Dit.test=OrderApiIT#createsOrderAndOutbox" verify
```

**This is a template workflow**, not a claim your project uses GitHub Actions, Java 21, the Maven wrapper, or Failsafe. Adapt JDK versions, build commands, and Maven plugins to your repository. On self-hosted runners, confirm a compatible container runtime and Docker/Testcontainers permissions exist.

Note that `verify` may still run unit tests and earlier Maven goals before Failsafe. The workflow above **filters the target integration test**, without guaranteeing only one test executes across the entire pipeline if other plugins are active.

### If the Project Uses Gradle with an `integrationTest` Task

Replace the run step with:

```yaml
- name: Run selected Gradle integration method
  run: ./gradlew --no-daemon integrationTest --tests "com.example.orders.OrderApiIT.createsOrderAndOutbox"
```

This command assumes the project defines an `integrationTest` task containing that class. `--no-daemon` bounds daemon lifetime after the CI step; align build cache, container, and memory settings with project policies.

### Defining a Strict Enough CI Verdict

A run counts as **tested** only when:

1. The right commit and right module/task/plugin ran.
2. Reports confirm the selected test **executed**, rather than being skipped/disabled or unmatched.
3. Exit codes/CI statuses reflect real failures and errors.
4. Assertion evidence traverses the integration boundary under test.
5. Logs/reports are preserved adequately for failure analysis.

**Do not use** `continue-on-error: true`, `--continue`, or failure suppression to turn quality gates green. You may run separate report-archival steps unconditionally, but never convert test failures into a PASS job without an explicit engineering decision.

## 11. Systematic Local and CI Failure Reproduction

```mermaid
flowchart TD
    A["CI reports failing test method"] --> B["Confirm module, task, test name, commit"]
    B --> C["Run identical command in local terminal"]
    C --> D{"Does failure reproduce?"}
    D -->|Yes| E["Collect logs + inspect fixture/dependency/transaction"]
    D -->|No| F["Compare JDK, profile, Docker, timing, concurrency, env"]
    E --> G["Fix root cause and re-run target test"]
    F --> G
    G --> H["Run related class/task/suite"]
    H --> I["Official CI confirms and archives reports"]
```

**Recommended steps:**

1. From the failure report, note the **fully qualified class name**, method, build tool/task, commit, and exception type.
2. Pick the matching command for your OS, preferring the project wrapper.
3. Run the method with identical Spring profiles, DB/Kafka containers, and required environment variables.
4. When results diverge, inspect Testcontainers image/version logs, Docker host, networking, dynamic ports, migrations, HTTP stubs, and file permissions.
5. Fix the bug, fixture, or configuration without **narrowing real scope** just to get a PASS.
6. Re-run the method, then its class/task; finally let standard CI verify.

One passing standalone run **does not rule out bugs** triggered only under concurrent execution. If CI fails while local runs keep passing, audit test isolation and re-run under representative parallelism rather than dismissing it as a "CI glitch" without evidence.

## 12. Diagnosing Failures When Selecting and Running a Single Test

### Group A — Test Not Found

| Symptom | Check First | Action |
|---|---|---|
| Maven Surefire reports no matching tests | `-Dtest`, class/method name, module | Verify package/class; select right module/plugin |
| Failsafe misses `OrderApiIT` | `-Dit.test`, is Failsafe bound to lifecycle? | Check POM config and reports in `failsafe-reports` |
| Gradle `No tests found for given includes` | Does `--tests` target the right task/source set? | Target `integrationTest` if class is outside `test` |
| Method was renamed | Command uses old name | Grab exact method name from source/test report |
| JUnit 5 test not discovered | JUnit Jupiter engine, `useJUnitPlatform()`, test runtime dependencies | Restore engine/config aligned with build |
| Test `@Disabled` or conditionally skipped | Skipped/aborted report and annotations | Read skip reason; never report false PASS |
| Report shows 0 tests | Filter unmatched, plugin skipped, or empty task | Treat as **zero test evidence** |

Never fix "0 tests" by blindly disabling `failIfNoTests`/`failIfNoSpecifiedTests` to turn pipelines green. When legitimately needed on dependency-only modules without tests, scope it tightly and still verify target tests executed in the modules containing them.

### Group B — Test Discovered Yet Dependencies Fail to Start

| Symptom | Likely Fault | Proper Investigation |
|---|---|---|
| `Could not find a valid Docker environment` | CI/IDE cannot reach container runtime | Check Docker daemon, runner, permissions, Testcontainers config |
| PostgreSQL `Connection refused` | Container unready, wrong URL/port, or stopped | Check `getJdbcUrl()`, container lifecycle, and Spring context cache |
| `Address already in use` | Test/stub binds fixed port | Use `RANDOM_PORT`, dynamic stub ports, Testcontainers mapped ports |
| Spring context initialization fails | Missing property, broken migration/schema, bad bean wiring | Read root **caused by**, profiles, migration logs |
| HTTP request timeout | Provider/stub unready or wrong dependency URL | Check server readiness, endpoints, DNS/network |
| Kafka consumer misses event | Topic/group/offset/serializer, listener readiness | Check bootstrap servers, consumer state, and event IDs |
| CI missing fixture file | Working directory/classpath mismatch | Use test resources/classpath or explicit paths |

### Group C — Assertion Failure or Flaky Test

- **Class PASS, method FAIL:** fixture in `@BeforeAll` or another test? Static mutable state, data seeded by another test, cached Spring context?
- **Method PASS, full suite FAIL:** another test truncating tables, resetting HTTP stubs, sharing Kafka groups, colliding on keys, or running in parallel?
- **Only CI FAIL:** slower runner, different image version, unready DB migrations, clock/timezone, CPU/memory, or Docker permissions?
- **Sometimes PASS, sometimes FAIL:** assertions using `Thread.sleep`, uncommitted reads, unordered messages, or race conditions?
- **PASS only after retry:** hunt down concurrency/readiness root causes; retries do not prove product correctness.

When diagnosing, capture **correlation IDs**, request/event IDs, original exceptions, image/schema versions, and which real dependencies ran. Never log passwords or tokens.

## 13. Independent Fixtures Are a Prerequisite for Reliable Standalone Runs

A test can be selected accurately by an IDE/CLI and still **fail to run independently** because it relies on another test's data. For example:

```java
@TestMethodOrder(MethodOrderer.OrderAnnotation.class)
class FragileOrderIT {
    static UUID lastCreatedOrderId;

    @Test
    @Order(1)
    void createOrder() {
        // Creates an order and stores its ID in a static field.
    }

    @Test
    @Order(2)
    void publishOrderEvent() {
        // Bad design if dependent on lastCreatedOrderId from test 1.
    }
}
```

When running `publishOrderEvent` alone, `lastCreatedOrderId` can be null. Even if the class passes sequentially, these two tests are not independent. `@TestMethodOrder` has valid uses for intentionally ordered workflow tests, yet **must never mask fixture coupling** across tests meant to be independent.

### Redesigning Given–When–Then

**Order creation scenario:**

```text
Given: valid SKU seeded independently, requestId = fresh UUID
When:  POST /orders over HTTP
Then:  201 + one order and one outbox row matching requestId
```

**Event publishing scenario:**

```text
Given: an unsent outbox event created specifically for this scenario
When:  trigger publisher through a supported entry point
Then:  broker receives event with right eventId, outbox updates status properly
```

The second scenario prepares its own unsent event instead of assuming "createOrder" ran earlier. To verify the **end-to-end chain** create order → publish → consume, write a separate integration/E2E scenario driving the full chain rather than chaining mutable state across independent tests.

### Isolating Data to Execution Scope

| Resource | Isolation Strategy | What to Avoid |
|---|---|---|
| DB rows | Dedicated `requestId`, separate schema/container if needed | `TRUNCATE` shared tables across parallel tests |
| Products/fixtures | Seed per-test products or immutable reference data | Mutating SKU states shared with other tests |
| Kafka events | Unique `eventId`, dedicated topic/group | Sharing `eventId` across scenarios |
| HTTP stubs | Dynamic ports, controlled mapping resets | Global stub resets while other tests use it |
| Files | JUnit `@TempDir`, scenario-scoped filenames | Hardcoding `/tmp/order.json` |
| Spring context | Consistent test profiles and lifecycles | Cached contexts pointing to stopped containers |

### Transactions and HTTP Server Threads

With Spring TestContext, `@Transactional` on a test method typically opens a transaction on the **test thread** and rolls it back when the test ends. Yet an HTTP request under `@SpringBootTest(RANDOM_PORT)` runs on a server thread in its own transaction and can **commit independently**. Thus rolling back the test method **does not delete orders committed over HTTP**.

Running that method a second time can hit leftover rows unless you use unique keys or explicit cleanup. For instance, a fixed `requestId = "test-order"` triggers `409 Conflict` via unique constraints on re-runs. Use UUIDs for standard scenarios; when testing idempotency, **reuse the same ID across requests inside one scenario** while generating fresh IDs across separate scenarios.

### Testcontainers and the Spring Context Cache

A `static @Container` may be stopped by the JUnit Testcontainers extension after its class finishes while Spring TestContext caches the context across classes. If a reused context has `spring.datasource.url` pointing to a stopped container, standalone runs PASS while full suites FAIL. Align container lifecycles with application contexts or invalidate contexts deliberately; avoid rebuilding every context unnecessarily.

## 14. Reading Test Results Properly: PASS Differs from "BUILD SUCCESS"

For any selected integration test, reports should provide:

```text
Build revision: abc123
Module/task: orders-service / Failsafe
Selected test: com.example.orders.OrderApiIT#createsOrderAndOutbox
Discovered: 1 method
Executed: 1 method
Passed: 1
Failed: 0
Errors: 0
Skipped: 0
Runtime: JDK ... / PostgreSQL image ... / Spring profile test
Evidence: HTTP 201 + orders/outbox rows by requestId
```

This is an **illustrative report format**, not live CI output. With `@ParameterizedTest`, executed invocations can exceed the method count. Base real reports on runner outputs without guessing.

Statuses to distinguish:

- **PASS:** assertions executed without error within the configured test boundary.
- **FAIL:** assertions caught an unmet expectation.
- **ERROR:** infrastructure/setup/unhandled exception; still a failed check requiring root-cause triage.
- **SKIPPED/DISABLED:** test never exercised target behavior; never count toward PASS evidence.
- **ABORTED:** assumption or runtime mechanism aborted the test; never equivalent to PASS.
- **NO TESTS:** no test matched the filter or task; fix test selection/discovery.

A `verify` command can exit 0 after executing multiple goals; a Gradle task can report `UP-TO-DATE`. Always **re-run for real** when debugging a failure, read test reports, and use appropriate rerun flags instead of stopping at the word "SUCCESS."

## 15. Quick Command Reference Table

Assume two classes: `OrderServiceTest` run by Surefire/Gradle `test`, and `com.example.orders.OrderApiIT` run by Failsafe/Gradle `integrationTest`. Projects must be configured accordingly.

| Tool and Target | Unix/macOS Command | Windows PowerShell Command |
|---|---|---|
| Maven Surefire — one class | `./mvnw -Dtest=OrderServiceTest test` | `.\mvnw.cmd "-Dtest=OrderServiceTest" test` |
| Maven Surefire — one method | `./mvnw "-Dtest=OrderServiceTest#rejectsNegativeQuantity" test` | `.\mvnw.cmd "-Dtest=OrderServiceTest#rejectsNegativeQuantity" test` |
| Maven Failsafe — one IT class | `./mvnw "-Dit.test=OrderApiIT" verify` | `.\mvnw.cmd "-Dit.test=OrderApiIT" verify` |
| Maven Failsafe — one IT method | `./mvnw "-Dit.test=OrderApiIT#createsOrderAndOutbox" verify` | `.\mvnw.cmd "-Dit.test=OrderApiIT#createsOrderAndOutbox" verify` |
| Gradle test — one class | `./gradlew test --tests "com.example.orders.OrderServiceTest"` | `.\gradlew.bat test --tests "com.example.orders.OrderServiceTest"` |
| Gradle integrationTest — one method | `./gradlew integrationTest --tests "com.example.orders.OrderApiIT.createsOrderAndOutbox"` | `.\gradlew.bat integrationTest --tests "com.example.orders.OrderApiIT.createsOrderAndOutbox"` |

**Verify the actual wrapper path present in your repository.** If no wrapper exists, use a locally installed `mvn`/`gradle` of a compatible version, though wrappers minimize version drift between local and CI. In multi-module Java builds, target the module via Maven `-pl` or Gradle project task paths.

## 16. Practice Exercise: Reproducing a CI Failure Three Ways

**Context:** CI reports `OrderApiIT.createsOrderAndOutbox` failing intermittently with PostgreSQL connection errors. Another test `OrderServiceTest.rejectsNegativeQuantity` always passes. The system uses Spring Boot, PostgreSQL Testcontainers, and an Inventory HTTP stub; the team maintains two build variants: Project A uses Maven Failsafe, Project B uses Gradle task `integrationTest`.

### Tasks

1. Describe how to **run the exact IT method in an IDE** (IntelliJ or another Java IDE), checking run configurations, JDK, and Spring profiles.
2. Write **Maven Failsafe** commands for the `OrderApiIT` class and method, and explain why `verify` might still run Surefire unit tests.
3. Write the **Gradle** command selecting the method in `integrationTest`, and explain what happens if the class lives only in `integrationTest` yet someone runs `test`.
4. Add a **CI** step running just the selected method and describe how to verify the **method actually executed**. Never treat `0 tests` or `SKIPPED` as PASS.
5. List diagnostic data to collect on `Connection refused`: `getJdbcUrl()`, container lifecycle, Spring context cache, image version, startup/readiness, and migration logs.
6. Redesign fixtures so the method runs **independently, repeatedly, and in parallel**: unique request IDs, explicit SKU fixtures, scoped DB cleanup, dynamic HTTP stub ports.
7. After fixing, describe the verification sequence: method → related class/task → standard CI pipeline.

### Suggested Answers

**Maven Failsafe:**

```bash
./mvnw "-Dit.test=OrderApiIT#createsOrderAndOutbox" verify
```

**Gradle when `integrationTest` is declared:**

```bash
./gradlew integrationTest --tests "com.example.orders.OrderApiIT.createsOrderAndOutbox"
```

**Acceptance criteria:**

| Item | Required Evidence |
|---|---|
| Test selection | Report names exact class, method, and task/plugin |
| Real execution | Executed > 0, never `SKIPPED`/`DISABLED` |
| Integration boundary | Spring HTTP + real PostgreSQL via Testcontainers |
| Independent fixture | Method needs no prior class; fresh IDs per scenario |
| CI reliability | Container ready, dynamic URLs, no hardcoded ports or fixed sleeps |
| Post-fix verification | Method PASS then related suite PASS, without downgrading to mock-only tests |

## 17. Checklist Before Concluding a Single-Test Run Succeeded

- [ ] Identified the exact module/source set and JUnit 5 class/method to run.
- [ ] Selected the right plugin/task: Maven Surefire, Maven Failsafe, or Gradle `test`/`integrationTest`.
- [ ] IDE uses JDK, test engine, profiles, classpaths, and runner matching CLI/CI.
- [ ] Command uses wrapper and valid filter syntax; paths and method names match exactly.
- [ ] Logs/reports prove **the test actually executed**, not 0 tests, disabled, skipped, or aborted.
- [ ] Spring context boots cleanly; HTTP server uses `RANDOM_PORT` when needed.
- [ ] Testcontainers has a working container runtime, matching DB/messaging images, and dynamically passed endpoints.
- [ ] Fixtures do not rely on earlier tests, use unique IDs, and clean up within scope.
- [ ] Assertions inspect real HTTP/DB/message state per goal, not only mock calls.
- [ ] Differences between test-thread and HTTP-server-thread transactions are accounted for.
- [ ] Async tests use bounded polling/timeouts rather than fixed sleeps masking timing.
- [ ] Never disabled tests, ignored errors, or used unbounded retries just to get a green status.
- [ ] After fixing, re-verified the class/task/suite and standard pipeline.

**Summary:** Running a single test is about **selecting the right evidence**, not merely filtering a method name. IDEs support fast debugging, Maven/Gradle give repeatable CLI reproduction, and CI validates under shared team conditions. To make results meaningful, keep integration boundaries, fixtures, and real dependencies intact, and confirm the test **actually ran and proved what it claimed**.
