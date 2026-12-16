# Detecting Skipped Tests or Tests Missed by the Build Tool

## 1. A Green Build Can Hide a Test Suite That Never Ran

Gradle's `BUILD SUCCESSFUL` or Maven's `BUILD SUCCESS` **does not automatically prove** that integration tests executed. If the test task is never invoked, classes lie outside the source set, JUnit engines fail to discover tests, tag configurations exclude everything, or annotations disable the whole suite, builds can still finish green while critical assertions never ran.

Imagine an ordering service changing a PostgreSQL column in a way that breaks `OrderRepository`. The team has an `OrderPersistenceIT` class intended to catch the bug through Spring Boot and Testcontainers. Yet CI only runs Maven Surefire with unit-test patterns while `*IT` belongs to an unconfigured or uninvoked Failsafe setup. Result: a green build with **zero integration evidence from that class**.

In the **JUnit and Build** chapter of module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, learners design and operate tests verifying real interactions across APIs, services, databases, messaging, and external dependencies. Alongside JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation, you must manage **CI test discoverability and execution**. A well-written test that runners never discover offers zero regression protection.

### Learning Objectives

- Distinguish **undiscovered**, **filtered out**, **skipped/aborted**, **uninvoked task**, and **executed**.
- Understand the roles of JUnit Platform, Jupiter/Vintage engines, and execution conditions.
- Diagnose why Gradle fails to find integration tests due to source sets, tasks, tags, or filters.
- Distinguish Maven Surefire/Failsafe, `*Test` vs. `*IT` conventions, and `test` vs. `verify` phases.
- Inspect JUnit XML, HTML, and console outputs to catch `0 tests` or all-`skipped` suites.
- Place **CI guards** verifying reports, non-skipped counts, and presence of mandatory tests.
- Distinguish "missing test results" from tests failing due to Docker, Spring context, migrations, or assertions.

## 2. "Not Failing" Statuses Mean Very Different Things

| Status | What Happens in Practice | Evidence Product Works? |
|---|---|---|
| **Task not invoked** | CI runs `compileJava` or `test` without calling the integration task/plugin. | No, for the unrun suite. |
| **Class outside source set** | File exists on disk yet compiler never compiles it into test output. | No. |
| **Not discovered by JUnit** | Class may compile, yet engine/annotation/pattern fails to recognize tests. | No. |
| **Discovered but filtered out** | Include/exclude tags, packages, classes, or task filters drop the test. | No, for excluded tests. |
| **Selected yet skipped/aborted** | `@Disabled`, environment conditions, or assumptions bypass test body/assertions. | No, for skipped tests. |
| **Executed and passed** | Setup, test body, and assertions completed cleanly. | Yes, within the executed assertions' scope. |
| **Executed and failed/errored** | Assertion failed, setup/context/container broke, or exception thrown. | Failure signal to investigate; not "missing." |

A Gradle task reporting `UP-TO-DATE` or `FROM-CACHE` is another case: the build reused **prior outputs**, without necessarily executing tests freshly in the current job. That is not `@Disabled`. When release policy requires running real ITs against new dependencies, force a fresh execution and match reports to that run.

### Three Levels of CI Controls

1. **Were the task/plugin invoked and did they emit reports?**
2. **Did at least the required number of non-skipped tests execute?**
3. **Did the most critical tests appear and execute?**

Level 2 cannot replace level 3: if 50 tests run while `OrderPersistenceIT` vanishes due to a wrong tag, the total of 50 still clears thresholds and turns CI green.

## 3. JUnit Discovery Chain from Java File to Report

```mermaid
flowchart TD
    A["Test source file"] --> B{"Source set + compile?"}
    B -- "No" --> X["No test class"]
    B -- "Yes" --> C{"Gradle task / Maven plugin runs?"}
    C -- "No" --> Y["Suite never invoked"]
    C -- "Yes" --> D{"JUnit Platform + matching engine?"}
    D -- "No" --> Z["No discovery or launcher error"]
    D -- "Yes" --> E{"Discovered and allowed by filters?"}
    E -- "No" --> F["Test excluded from execution set"]
    E -- "Yes" --> G{"Disabled / condition / assumption?"}
    G -- "Yes" --> H["Skipped or aborted"]
    G -- "No" --> I["Run setup + test body + assertions"]
    I --> J["JUnit XML/HTML report"]
    H --> J
    J --> K["CI checks counts + required test IDs"]
```

Do not jump straight into reading `@Test` bodies when CI never even put the class on the test classpath. When seeing "no tests," diagnose strictly in order: **CI command → source set/compile → plugin/engine → filters → conditions → reports**.

## 4. JUnit 5: Platform, Engines, and Annotations

### 4.1. Component Roles

**JUnit Platform** handles discovery and launching. **JUnit Jupiter** supplies the `org.junit.jupiter.api.Test` programming model and engine for JUnit 5. **JUnit Vintage** is an optional engine to run legacy JUnit 3/4 tests on the Platform.

Common reasons tests do not run:

- Sources use Jupiter `@Test`, yet Gradle tasks lack `useJUnitPlatform()` in setups requiring it.
- Runtime classpath lacks the JUnit Jupiter engine or a compatible launcher.
- Project still has JUnit 4 tests (`org.junit.Test`/`@RunWith`), yet runner only configures Jupiter without Vintage.
- Package or engine include/exclude rules drop the class.
- A `@TestFactory` produces **0 dynamic cases** due to an empty input provider even though the factory method ran.

Minimal Jupiter test:

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class JUnitDiscoverySmokeTest {
    @Test
    void jupiterEngineFindsThisMethod() {
        assertEquals(4, 2 + 2);
    }
}
```

Jupiter classes and methods **do not have to be `public`**. If this minimal example does not show up in the target task's report, fix engine and build discovery before investigating Testcontainers.

### 4.2. Verify Imports Match the Engine

```java
// Jupiter:
import org.junit.jupiter.api.Test;

// JUnit 4 uses a different import:
// import org.junit.Test;
```

Do not confuse "the project has JUnit libraries" with "every needed engine is active." JUnit 4 tests do not automatically become Jupiter tests just because you upgraded Gradle or Spring Boot.

JUnit Jupiter also supports `@ParameterizedTest`, `@RepeatedTest`, `@Nested`, `@TestFactory`, and `@TestTemplate`. Tests with dynamic display names or parameters may appear in XML under names differing from the Java method name; account for that when CI checks test identities.

## 5. Distinguishing Skip, Abort, and Filter

### 5.1. Disabling via `@Disabled`

```java
import org.junit.jupiter.api.Disabled;
import org.junit.jupiter.api.Test;

class InventoryClientIT {
    @Test
    @Disabled("Fixing contract fixture; tracked in issue IT-42")
    void reservesInventoryThroughHttp() {
        // Body and assertions do not run.
    }
}
```

JUnit records the test as **skipped**, not passed. Adding a reason helps humans, yet never substitutes for execution proof; disabling a mandatory test should trigger policy alerts for missing coverage.

### 5.2. Environment Conditions

```java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;

@Tag("integration")
@EnabledIfEnvironmentVariable(
    named = "RUN_INTEGRATION_TESTS", matches = "true"
)
class OrdersDatabaseIT {
    @Test
    void writesPostgres() {
        // Does not run if env var does not match.
    }
}
```

If CI forgets to set `RUN_INTEGRATION_TESTS=true`, the test is **discovered yet skipped**. Likewise, `@EnabledOnOs`, `@DisabledOnOs`, `@EnabledIfSystemProperty`, and custom conditions can suppress tests by environment.

For mandatory integration suites, schedule execution via explicit CI tasks; if tests still carry conditions, verify **zero required tests were skipped**.

### 5.3. Assumptions

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assumptions.assumeTrue;

class MessagingIT {
    @Test
    void consumesOrderCreated() {
        assumeTrue(Boolean.getBoolean("messaging.ready"));
        // Zero consumer proof when assumeTrue is false.
    }
}
```

When an assumption fails, JUnit marks the test **aborted**; many XML adapters emit it as `skipped`. An aborted test proves nothing about the consumer.

### 5.4. Gradle/Maven Filters Drop Tests from Reports Entirely

If a task uses `includeTags 'integration'` while a class has `@Tag("slow")`, the test may **be completely absent from XML** instead of appearing with `<skipped/>`. Similarly, class/package filters can exclude whole suites without generating any skipped testcases.

Thus, checking "how many skipped" is insufficient; compare against **the expected mandatory tests**.

### 5.5. Testcontainers Without Docker

Testcontainers offers `@Testcontainers(disabledWithoutDocker = true)` to skip tests when Docker is unavailable. Useful on developer laptops, yet in CI jobs responsible for verifying PostgreSQL/Kafka, it risks **skipping the entire suite while leaving the build green**.

When Docker is mandatory, use Docker-capable runners, let infrastructure errors surface clearly, and enforce CI guards blocking zero-executed suites. **Missing Docker does not count as a passing integration run.**

## 6. Gradle: Source Sets, Tasks, Tags, and Test Filters

### 6.1. An IT Directory Does Not Create an `integrationTest` Task Automatically

The standard Java plugin creates the `test` source set and `test` task. Adding `src/integrationTest/java` **does not automatically** create an integration suite. To use that directory, configure a source set or Gradle JVM Test Suite along with classpaths and a task.

Alternatively, smaller projects keep tests in `src/test/java` and split unit/integration via tags. This **Gradle Groovy DSL** config illustrates that setup:

```groovy
plugins {
    id 'java'
}

// Assumes test dependencies and JUnit Platform/Jupiter
// are declared appropriately for Spring Boot and Testcontainers.

tasks.named('test', Test) {
    useJUnitPlatform {
        excludeTags 'integration'
    }
}

tasks.register('integrationTest', Test) {
    group = 'verification'
    description = 'JUnit integration tests'

    dependsOn tasks.named('testClasses')
    testClassesDirs = sourceSets.test.output.classesDirs
    classpath = sourceSets.test.runtimeClasspath

    useJUnitPlatform {
        includeTags 'integration'
    }
    shouldRunAfter tasks.named('test')
}

tasks.named('check') {
    dependsOn tasks.named('integrationTest')
}
```

**Verify:**

- `test` selects only tests without the `integration` tag.
- `integrationTest` selects tests with `@Tag("integration")` in the same `test` source set.
- `check` depends on `integrationTest`.
- CI actually calls `check` or `integrationTest` without excluding the task via `-x` or conditions.
- If zero tests carry the `integration` tag, the task runs zero cases: report-checking gates are still necessary.

This snippet does not configure `src/integrationTest/java`; if using a dedicated source set, use the corresponding configuration instead. Never mix this config with a separate folder assuming the build finds everything automatically.

### 6.2. Tests Carry the Matching Tag

```java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag("integration")
class OrderPersistenceIT {
    @Test
    void createsOrderAndPersistsIt() {
        // Spring + HTTP + PostgreSQL Testcontainers.
    }
}
```

The `*IT` suffix alone does not route the test into `integrationTest` in the example above. **Tags and task configuration** govern that.

### 6.3. Run Commands on Windows

```powershell
# Run unit tests via the test task:
.\gradlew.bat test --info

# Run the declared integration test task:
.\gradlew.bat integrationTest --info

# Verify discovery of a specific class:
.\gradlew.bat integrationTest --tests "*OrderPersistenceIT" --rerun-tasks --info

# Verify check lifecycle wired via dependency:
.\gradlew.bat check --info
```

If `integrationTest` is not defined, Gradle fails reporting the task wasn't found; it never auto-discovers `*IT`. These commands are documentation examples, not an instruction to run builds while authoring lessons.

### 6.4. Meaning of Gradle Task Outcomes

| Gradle Signal | Correct Interpretation | Next Step |
|---|---|---|
| `NO-SOURCE` | Task found no matching test sources/classes. | Inspect source set, compile output, `testClassesDirs`. |
| `SKIPPED` | Task bypassed by a condition/task config. | Inspect `onlyIf`, build flags, task graph. |
| `UP-TO-DATE` | Gradle reused outputs considered valid. | If fresh execution is mandatory, re-run and inspect fresh XMLs. |
| `FROM-CACHE` | Task pulled outputs from build cache. | Define cache policy for tests with dynamic dependencies. |
| No testcases in XML | Zero tests reported in that XML file. | Inspect engine, tags, filters, and task. |
| Testcases with `skipped` | Tests skipped at JUnit level. | Inspect `@Disabled`, conditions, assumptions, Docker mode. |

**Note:** `UP-TO-DATE`/`FROM-CACHE` is not JUnit skipped. Those occur at **the build-task layer**, whereas `@Disabled` operates at **the test-method layer**.

### 6.5. `--tests` and Failing When No Tests Match

Gradle supports `--tests` for selecting a class/method, along with filter options like:

```groovy
tasks.named('integrationTest', Test) {
    filter {
        setFailOnNoMatchingTests(true)
    }
}
```

This helps when **a specific test filter is applied**; it cannot replace checking executed counts and mandatory test identities when no filter is passed or when tag filters drop every case.

## 7. Maven Surefire and Failsafe

### 7.1. Right Class Name, Wrong Plugin

Maven Surefire usually runs in `test` with default patterns such as:

- `Test*.java`
- `*Test.java`
- `*Tests.java`
- `*TestCase.java`

Maven Failsafe normally serves integration tests and matches:

- `IT*.java`
- `*IT.java`
- `*ITCase.java`

These are standard defaults overridable via `includes`/`excludes` and profiles. If a class is named `OrderPersistenceIT` and CI **only runs `mvn test`**, Surefire ignores it even with flawless Jupiter annotations.

### 7.2. Sample Failsafe Configuration

```xml
<build>
  <plugins>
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
        <!-- Enable only on modules required to have integration tests. -->
        <failIfNoTests>true</failIfNoTests>
      </configuration>
    </plugin>
  </plugins>
</build>
```

The plugin version here is an **illustrative pinned version**, not a claim of the latest release. Select versions compatible with your real Java/JUnit/Spring stack. Without Failsafe executions bound to the lifecycle, do not assume Spring Boot enables integration tests merely because test dependencies exist.

### 7.3. Two Goals, Distinct Roles

`failsafe:integration-test` executes tests and records outcomes; `failsafe:verify` evaluates failures during `verify`. Thus, with the plugin configured above, run **`mvn verify`** for the full lifecycle instead of stopping at `integration-test`.

```powershell
# Unit tests with Surefire:
mvn test

# Lifecycle running Failsafe integration tests when configured:
mvn clean verify

# Inspect one Surefire test:
mvn -Dtest=JUnitDiscoverySmokeTest test

# Inspect one Failsafe class:
mvn -Dit.test=OrderPersistenceIT verify
```

### 7.4. Flags and Settings That Can Make Tests Vanish

| Flag / Setting | Effect to Check |
|---|---|
| `-DskipTests` | Skips test execution in supporting plugins. |
| `-Dmaven.test.skip=true` | Can skip both test compilation and execution. |
| `<skipTests>true</skipTests>`, `<skip>true</skip>` | Disables Surefire/Failsafe per scope and plugin. |
| `-Dtest=...`, `-Dit.test=...` | Runs only filtered subset, omitting everything else. |
| Failsafe enabled only in a profile | CI omitting that profile silently skips ITs. |
| Multi-module plugin only in `pluginManagement` | Sets version/config without actually activating the plugin in modules needing tests. |

`failIfNoTests` fits modules **required** to have ITs. Never enable it carelessly across aggregator or pure library modules lacking integration tests. Even on required suites, discovering one test still requires checking **non-skipped counts and required test cases**.

## 8. JUnit, Spring Boot, and PostgreSQL Testcontainers Example

Suppose an app exposes `POST /api/orders`, persists orders in PostgreSQL, and returns `201 Created`. The integration test verifies **HTTP server → Spring service → repository → PostgreSQL**. This illustrates **the test path that must be discovered**; adapt endpoints, tables, and DTOs to your real application.

```java
import java.util.UUID;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.Assertions;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@Tag("integration")
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrderPersistenceIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_it");

    @DynamicPropertySource
    static void database(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;

    private String requestId;

    @Test
    void createsOrderAndPersistsIt() {
        requestId = "it-" + UUID.randomUUID();
        var request = new CreateOrderRequest(requestId, "SKU-42", 2);

        var response = http.postForEntity(
            "/api/orders", request, OrderResponse.class
        );

        Assertions.assertEquals(
            HttpStatus.CREATED, response.getStatusCode()
        );
        Assertions.assertNotNull(response.getBody());
        Assertions.assertEquals(
            requestId, response.getBody().requestId()
        );

        Long count = jdbc.queryForObject(
            "SELECT COUNT(*) FROM orders WHERE request_id = ?",
            Long.class, requestId
        );
        Assertions.assertEquals(1L, count);
    }

    @AfterEach
    void cleanup() {
        if (requestId != null) {
            jdbc.update(
                "DELETE FROM orders WHERE request_id = ?", requestId
            );
        }
    }

    record CreateOrderRequest(
        String requestId, String sku, int quantity
    ) {}

    record OrderResponse(Long id, String requestId) {}
}
```

### 8.1. Conditions So the Class Doesn't Just "Sit on Disk"

- File resides in a source set compiled and scanned by Gradle/Maven.
- JUnit Jupiter engine/Platform is on the task's runtime classpath.
- `@Tag("integration")` matches the Gradle integration task if tag-filtered.
- `*IT` matches Maven Failsafe when using that naming convention.
- CI calls the right task/phase without disabling tests via build flags.
- No `@Disabled`, conditions, or assumptions bypass cases on mandatory runners.
- Docker/PostgreSQL Testcontainers is ready without disabling ITs when Docker is missing.
- The integration task's JUnit report includes testcase `OrderPersistenceIT.createsOrderAndPersistsIt` **not skipped**.

This test verifies HTTP and PostgreSQL under the stated conditions; it **does not** prove Kafka, inventory providers, or the full production topology. Messaging needs a real broker/consumer and dedicated message/projection assertions. Also, since the HTTP server executes on another thread from JUnit, `@Transactional` on the test thread does not roll back server-committed rows; the example cleans up by `requestId`.

## 9. Reading JUnit XML: A Report Alone Does Not Guarantee Execution

### 9.1. Matching Reports to Tools

| Task/Plugin | Common Report | Notes |
|---|---|---|
| Gradle `test` | `build/test-results/test/TEST-*.xml` | Belongs to the `test` unit task. |
| Gradle `integrationTest` | `build/test-results/integrationTest/TEST-*.xml` | Report matches configured task name. |
| Gradle HTML | `build/reports/tests/integrationTest/index.html` | Summarizes counts, skips, and errors. |
| Maven Surefire | `target/surefire-reports/TEST-*.xml` | Covers only Surefire-reported tests. |
| Maven Failsafe | `target/failsafe-reports/TEST-*.xml` | Covers only Failsafe-reported tests. |

Paths can be overridden; in multi-module builds, reports live under each module. Inspect **reports from the current job**; stale XML from an earlier build proves nothing about the latest execution.

### 9.2. Example Skipped Testcases

```xml
<testsuite name="com.example.orders.OrderPersistenceIT"
           tests="2" skipped="1" failures="0" errors="0">
  <testcase classname="com.example.orders.OrderPersistenceIT"
            name="createsOrderAndPersistsIt"/>
  <testcase classname="com.example.orders.OrderPersistenceIT"
            name="publishesOrderCreated">
    <skipped message="Disabled pending Kafka fixture"/>
  </testcase>
</testsuite>
```

`tests="2"` does not mean two cases ran. Only one testcase lacks `<skipped/>`. If every case is skipped or no XML exists, the pipeline has zero evidence for those assertions. Filtered tests can **disappear from XML completely** rather than showing as skipped.

## 10. Anti-False-Green CI Guard in PowerShell

The PowerShell snippet below illustrates a Windows CI step **after** running a Gradle integration task. It checks the fresh run's reports, counts non-skipped testcases, and requires a critical method to be present. This is **example code** for pipelines, not a directive to create scripts or run builds while writing documentation.

```powershell
# Run fresh and clear prior outputs before inspecting reports.
.\gradlew.bat clean integrationTest --no-build-cache

$directory = "build/test-results/integrationTest"
$files = @(Get-ChildItem -Path $directory -Filter "TEST-*.xml" -File -ErrorAction SilentlyContinue)
if ($files.Count -eq 0) {
    throw "CI GUARD: Missing integrationTest JUnit XML."
}

$cases = @()
foreach ($file in $files) {
    [xml]$document = Get-Content -LiteralPath $file.FullName -Raw
    $cases += @($document.SelectNodes("//testcase"))
}

$total = $cases.Count
$skipped = @($cases | Where-Object {
    $null -ne $_.SelectSingleNode("skipped")
}).Count
$notSkipped = $total - $skipped

Write-Host ("Integration tests: total={0}, skipped={1}, non-skipped={2}" -f $total, $skipped, $notSkipped)
if ($notSkipped -lt 1) {
    throw "CI GUARD: Zero integration tests executed."
}

# Replace package/method with the real ID in your module's report.
$required = @($cases | Where-Object {
    $_.classname -eq "com.example.orders.OrderPersistenceIT" -and
    $_.name -eq "createsOrderAndPersistsIt"
})
if ($required.Count -ne 1) {
    throw "CI GUARD: Missing required testcase OrderPersistenceIT."
}
if ($null -ne $required[0].SelectSingleNode("skipped")) {
    throw "CI GUARD: Required testcase was skipped."
}
```

### 10.1. Understanding the Guard's Limits

- `$notSkipped` includes executed **failed/errored** tests; the build runner must fail when assertions fail. This guard primarily blocks **missing execution**.
- XML names for `@DisplayName`, `@ParameterizedTest`, or dynamic tests may differ from Java method names; adapt matching to actual reports.
- Adjust paths if source sets/report dirs differ. In multi-module repos, aggregate the right XMLs; never count unit reports to validate an empty integration suite.
- `clean` and `--no-build-cache` prevent treating stale artifacts as fresh executions in this example. If CI intentionally allows test caching, establish rules verifying artifact provenance.
- Some **aborted** tests are exported as `skipped`; verify your adapter/report format so aborted tests aren't mistaken for passes.
- Non-skipped testcase counts **do not prove assertion quality**. Pair guards with scope reviews: HTTP, repositories, PostgreSQL, messaging, and real external dependencies must actually be exercised.

### 10.2. What Changes for Maven?

The principle stays identical: run `mvn clean verify` with Failsafe configured, read XML from `target/failsafe-reports`, and verify case counts/skips and required test IDs. `failIfNoTests` fits only modules **required to hold ITs**; it still cannot detect when a required case was filtered out or disabled.

## 11. Quick Diagnosis of Why Tests Disappear

| Symptom | Possible Reason | What to Check |
|---|---|---|
| CI has no IT reports | Task/plugin never invoked or report path differs | Commands, task graph, Maven lifecycle, artifact paths. |
| Gradle `NO-SOURCE` | Wrong source set or empty classpath output | Folders, compile output, `testClassesDirs`. |
| Gradle task runs 0 tests | Missing engine, filters/tags exclude all, wrong source set | `useJUnitPlatform`, Jupiter runtime, tags. |
| Maven Surefire omits `OrderPersistenceIT` | Default pattern excludes `*IT` | Failsafe + `mvn verify` or configured includes. |
| Failsafe in POM yet `mvn test` green | Only ran up to `test` phase | Need `verify` and plugin execution. |
| XML has N tests, N skipped | `@Disabled`, conditions, assumptions, or Docker skip | Annotations and runtime environment. |
| One class vanishes while others run | Changed package, tag, name, or include pattern | Required test manifest / CI canary. |
| Works in IDE only, missing in CLI | Divergent launcher/engine/profile and task | Run build wrapper and check CLI reports. |
| `UP-TO-DATE`, `FROM-CACHE` | Build reused earlier results | Decide policy on forcing reruns vs. accepting cache. |
| Spring context fails before test body | Setup/bean/migration/dependency error | Preserve root cause; never hide behind `@Disabled`. |
| Kafka test skips due to missing Docker | Runner/condition unmet for mandatory check | Fix runner and execution gate; never report suite passed. |

**Effective investigation order:** verify **what CI invoked** → does the class compile → do JUnit/engines see it → do filters exclude it → do conditions skip it → what do reports record → only then inspect setup and business outcomes. Do not raise PostgreSQL timeouts if `OrderPersistenceIT` was never even discovered.

## 12. Separating "Did Not Run" from "Ran and Failed"

### 12.1. Docker/Testcontainers Fails to Start

When a test is discovered and tries to start `PostgreSQLContainer` while the Docker daemon is down, the build normally fails at setup (unless configured to skip without Docker). That represents **no business result** due to an infrastructure failure, distinct from a missing class in reports. Keep Docker and container startup logs; never mark it passed.

### 12.2. Spring TestContext or Migrations Fail

`Failed to load ApplicationContext` indicates bootstrap failed—due to production bean wiring, datasource, Flyway/Liquibase, active profiles, or fixtures. Never solve this by disabling the test to keep pipelines green; classify and fix the root cause.

### 12.3. Assertion Fails After HTTP/DB Executed

If HTTP returns `201` yet the DB row is missing, the test ran and gathered real evidence of an integration contract failure. Investigate transactions, JDBC URLs, schemas, service mappings, or async side effects—not "Gradle couldn't find the test."

### 12.4. Beware Tests That "Ran" with Weak Assertions

A test asserting only `verify(mockRepository).save()` can be discovered and pass without **touching real PostgreSQL**. Enforce two independent checks: (1) the test executed, and (2) it traversed the boundary promised by its name and goal. With `RANDOM_PORT`, server transactions differ from JUnit's transaction, requiring explicit cleanup of committed data.

## 13. Risk-Based CI Policy

Not every integration test needs to run everywhere, yet define clearly where each suite is **mandatory** and where omitting it is **permitted**.

| Tier | Goal | Rule on Unexecuted Tests |
|---|---|---|
| Developer local | Fast feedback, targeted runs per change | May skip ITs locally, never infer they passed. |
| Pull request CI | Protect essential contracts | Required ITs must never vanish or be skipped. |
| Main branch | Broad regression coverage | Run IT suite per policy; enforce reports and thresholds. |
| Nightly/staging | Multi-service scenarios and hard faults | Publish results separately; skips never count as passes. |

**Illustrative** report example, not measured output from a live project:

```text
Job: pr-1842
Commit: abcdef1
Unit task: test
  testcases: 428, skipped: 2, failures: 0
Integration task: integrationTest
  required: yes
  invoked: yes
  testcases: 36, skipped: 0, failures: 0
  required test OrderPersistenceIT.createsOrderAndPersistsIt: executed
  report: build/test-results/integrationTest/TEST-*.xml
Conclusion: required integration suite executed and passed
```

Never emit that final conclusion if the integration task lacks reports, all cases were skipped, or the database-protecting class disappeared.

## 14. Exercise: Find Four Causes of False-Green CI

**Context:** a Spring Boot project has `OrderPersistenceIT` (PostgreSQL Testcontainers), `OrderEventIT` (Kafka Testcontainers), `InventoryHttpClientIT` (WireMock), and `JUnitDiscoverySmokeTest` (small smoke test).

### Case A — Gradle Lacks `integrationTest` Definition

Files sit in `src/integrationTest/java`, while CI only calls:

```powershell
.\gradlew.bat test
```

**Question:** why are there no ITs? What must be added?

**Solution:** the Java plugin does not auto-create an integration source set/task from a folder. Configure a source set/JVM Test Suite, JUnit Platform, task, and CI job wiring. Then verify `build/test-results/integrationTest` XMLs and required tests.

### Case B — Maven Runs Only the `test` Phase

`OrderPersistenceIT` has proper annotations, yet `mvn test` passes green with Surefire listing only `*Test`.

**Solution:** `*IT` normally belongs to Failsafe; configure `integration-test` and `verify` executions, run `mvn verify`, and check `target/failsafe-reports`. On modules requiring ITs, enable `failIfNoTests` and XML guards.

### Case C — All Kafka Tests Skipped

`OrderEventIT` uses `@EnabledIfEnvironmentVariable(named="RUN_KAFKA_IT", matches="true")`, yet CI never sets the variable. XML shows 6 cases, 6 skipped.

**Solution:** tests were discovered without executing assertions. For pipelines requiring Kafka ITs, fix the CI/condition and guard against all-skipped suites. Never treat 6 cases in XML totals as 6 passing tests.

### Case D — Changing a Tag Drops an Essential Class

Task filters `includeTags 'integration'`; `OrderPersistenceIT` gets changed to `@Tag("slow")`. Other tests still run, keeping non-skipped > 0.

**Solution:** counting tests is insufficient; check **for `OrderPersistenceIT`'s identity** in reports. Restore the tag per policy or update filters deliberately. When a required class is absent, fail CI even if other cases pass.

### Completion Criteria

- Pinpoint the exact stage where tests dropped: source set, task, plugin, filter, or condition.
- Locate XML/HTML reports for the matching task/plugin.
- Configure `non-skipped` thresholds and required-case identity checks.
- Distinguish Docker/Spring startup errors from skips.
- Never downgrade mandatory tests to optional just to keep builds green.

## 15. JUnit and Build Configuration Review Checklist

- [ ] Are all test classes in the right source sets and compile outputs?
- [ ] Does the pipeline actually invoke the Gradle/Maven integration task or plugin?
- [ ] Are JUnit Platform and Jupiter (or Vintage if needed) engines active with the test framework?
- [ ] Do `*Test`/`*IT` names and include/exclude patterns match project conventions?
- [ ] Do Gradle `useJUnitPlatform()`, `includeTags`/`excludeTags`, and `--tests` avoid accidental exclusions?
- [ ] Do Maven Surefire/Failsafe bind the right executions/lifecycle; does CI call `verify` when needed?
- [ ] Are `skipTests`, `maven.test.skip`, or Gradle task exclusions barred against policy?
- [ ] Do `@Disabled`, conditional annotations, and assumptions avoid masking required tests?
- [ ] Does missing Docker fail CI explicitly instead of silently skipping Testcontainers?
- [ ] Do XML/HTML reports belong to the right task, module, and current CI run?
- [ ] Are testcase, skipped, and non-skipped counts checked against thresholds?
- [ ] Are identities of API–DB/messaging-protecting IT classes/methods verified?
- [ ] Are `UP-TO-DATE`/`FROM-CACHE` handled according to execution policy?
- [ ] Are `NO-SOURCE` or 0 executions prevented from reporting "integration tests passed"?
- [ ] Are Spring context/migration failures preserved with root causes rather than `@Disabled`?
- [ ] Do executed tests contain assertions hitting real target dependencies?
- [ ] Are CI artifacts free of tokens/secrets or sensitive data?

## 16. Self-Check Questions

**1. Does `BUILD SUCCESSFUL` prove integration tests ran?** No. Inspect invoked tasks/plugins, matching XML reports, non-skipped counts, and required test IDs.

**2. Does Gradle auto-create an `integrationTest` task when it sees `src/integrationTest/java`?** Not with the standard Java plugin. Configure a source set/JVM Test Suite and task.

**3. Why does default Maven Surefire typically ignore `OrderPersistenceIT`?** Because default patterns target unit test names; `*IT` is usually handled by Failsafe when configured and run via `verify`.

**4. Does `tests="4", skipped="4"` mean four tests passed?** No. Four cases were reported, yet none executed their assertions.

**5. Does `@Tag("integration")` guarantee execution?** No. A build task must include that tag, the class must compile, the engine must discover it, and the job must invoke the task.

**6. Is `failOnNoMatchingTests` enough to replace a CI guard?** No; it applies when explicit filters match nothing and does not prove critical classes weren't omitted or skipped.

**7. Is `FROM-CACHE` the same as `@Disabled`?** No. One is Gradle reusing task outputs; the other is JUnit skipping test execution.

**8. When Docker is missing and Testcontainers skips tests, does the suite count as verifying PostgreSQL?** No. That is missing integration evidence that CI must catch.

**9. Why can `non-skipped > 0` still be a false green?** Because critical tests can vanish while less critical tests still run; check required class identities.

**10. If `ApplicationContext` fails, was the test undiscovered?** Not necessarily. The test may have been selected and failed during setup; read exceptions/reports to tell them apart.

**Conclusion:** an integration test protects the system only when it is **compiled, discovered, selected properly, unskipped, and executed**. Explicitly manage JUnit Platform/engines, Gradle/Maven tasks, naming patterns, and filters; inspect JUnit XML to prevent "green builds with empty suites." Then assertions against Spring APIs, PostgreSQL, Kafka, and external dependencies provide trustworthy evidence in CI.
