# Reconciling Expected Tests with Discovered and Executed Tests

## 1. A green pipeline may not have run enough integration tests

A Spring Boot team expects CI to execute 70 integration scenarios: 25 REST API scenarios, 20 PostgreSQL scenarios, 15 Kafka scenarios, and 10 external HTTP service scenarios. Following a build script edit, the pipeline turns green in 2 minutes—dramatically faster than last week. Yet JUnit XML reports only 43 test cases. Zero tests failed. Is this a performance breakthrough, or did half the suite vanish?

A **passing pipeline does not prove every expected test was discovered or executed**. Scenarios can disappear due to wrong source sets, class matching patterns, missing JUnit engines, wrong Maven lifecycles, tag filters, `@Disabled`, dynamic tests created only at runtime, `UP-TO-DATE` Gradle tasks, missing CI shards, or uncollected reports. Others may start yet abort, time out, or crash before flushing results. These belong to **test evidence credibility**, not merely business pass/fail outcomes.

The lesson **"Reconciling Expected Tests with Discovered and Executed Tests"** belongs to the **CI and Reporting** chapter of the `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` module. The module teaches how to design integration tests verifying real interactions across APIs, services, databases, messaging, and external dependencies with JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation for stable CI suites.

### Learning Outcomes

After this lesson, you will be able to:

1. Clearly distinguish **expected tests**, **discovered tests**, **started tests**, **finished tests**, and **reported tests**.
2. Design an inventory/manifest specifying scenarios, owners, suites, boundaries, and minimum execution criteria.
3. Configure JUnit Jupiter, Gradle, and Maven to reduce silent test omission.
4. Detect "zero tests found" conditions where a pipeline still reports green.
5. Classify passed, failed, skipped, aborted, and unreported tests.
6. Reconcile results across multiple tasks, forks, modules, and CI shards without double-counting.
7. Apply JUnit Platform test plans/listeners and JUnit XML within each source's exact limits.
8. Enforce strong acceptance gates for integration tests across PostgreSQL, Kafka, API, and HTTP boundaries.
9. Establish a triage workflow whenever executed test counts diverge from plans.

## 2. Five distinct sets in the test lifecycle

A CI run involves at least five sets that must be separated:

- **E — Expected:** scenarios/tests the team committed to verify in the current pipeline and scope, sourced from a reviewed test inventory/manifest.
- **D — Discovered:** test descriptors located by the JUnit Platform engine or test framework given the configured classpath, selectors, and filters.
- **S — Started:** test executions actually initiated by the runner.
- **F — Finished:** test executions reaching a terminal outcome—success, failure, or aborted; skipped tests normally never record an execution start.
- **R — Reported:** outcomes written into artifacts/reporting systems and genuinely linked to the exact CI run.

~~~mermaid
flowchart LR
    E["Expected inventory E"] --> RECON["Reconciliation gate"]
    SRC["Test source + classpath"] --> DISC["JUnit Platform discovery D"]
    DISC --> FIL["Selection, filters, conditions"]
    FIL --> RUN["Started S"]
    RUN --> FIN["Finished F"]
    FIN --> XML["JUnit XML / execution events R"]
    XML --> RECON
    RECON --> DEC{"Complete and credible?"}
    DEC -->|"Yes"| GREEN["Accept CI evidence"]
    DEC -->|"No"| GAP["Fail or investigate gap"]
~~~

Not every expected scenario maps 1:1 to a single JUnit invocation:

- A `@ParameterizedTest` can generate multiple executions from one method.
- A `@RepeatedTest` creates multiple runs.
- A `@TestFactory` registers dynamic tests **during factory execution**, after initial discovery.
- `@Nested` and container descriptors appear in the test plan yet are not executable test cases.
- `@Disabled` or execution conditions allow discovery while preventing start.
- A test might run in a different task than the designated integration suite.

Before computing discrepancies, always establish the **counting unit**: business scenario ID, JUnit test descriptor, method, invocation, or execution attempt.

## 3. Why expected tests do not equal @Test method count

Consider the business requirement: "Over-limit orders return HTTP 422, write nothing to DB, and publish no Kafka event." The team writes one test:

~~~java
@Tag("integration")
@Test
@DisplayName("IT-ORDER-017: Over-limit request has no side effect")
void rejectsOverLimitWithoutPersistingOrPublishing() {
    // Send real HTTP to app, inspect real DB/Kafka.
}
~~~

This is **one inventory scenario**, possibly asserting across three boundaries. Conversely, a `@ParameterizedTest` covering 12 limit tiers yields 12 invocations, representing either one requirement family or 12 business cases depending on team definitions.

### Proposed three-level identification

| Level | Example | Purpose |
| --- | --- | --- |
| Requirement/scenario ID | `IT-ORDER-017` | Trace what must be verified |
| Test implementation reference | `OrderLimitIT#rejectsOverLimitWithoutPersistingOrPublishing` | Locate code |
| Execution identity | Engine unique ID + invocation context + CI run/shard/attempt | Reconcile executions and duplicates |

Display names aid human readability yet shift during refactors or parameter formatting. JUnit Platform unique IDs reliably identify descriptors **within a single discovery/execution plan**, though they should not be assumed permanent across JUnit upgrades, parameter edits, or class restructuring. Scenario IDs in an inventory offer more durable business identifiers when managed cleanly.

### Reconciliation rules

One requirement can map to multiple tests, and one test can verify multiple requirements. Avoid arbitrary one-to-one assumptions. Record explicit relationships:

~~~text
Scenario IT-ORDER-017
  → primary implementation: OrderLimitIT#rejectsOverLimitWithoutPersistingOrPublishing
  → owning suite: integrationTest
  → boundaries: API, PostgreSQL, Kafka
  → required for PR: yes
  → minimum execution: at least one completed invocation
~~~

If a test is discovered yet omits promised DB/Kafka assertions, count reconciliation alone **cannot** verify scenario quality. Pair reconciliation with code reviews of test content and boundary coverage.

## 4. Discrepancy taxonomy: expected, discovered, started, finished, reported

Assuming test identities are normalized into a common space, fundamental discrepancies include:

| Discrepancy | Initial meaning | Investigation path |
| --- | --- | --- |
| `E \ D` | Expected yet not discovered | Source set, selectors, engines, naming, tags/filters |
| `D \ E` | Discovered yet missing from inventory | Unregistered new test, wrong suite, stale manifest |
| `D \ S` | Descriptor exists yet never started | Disabled, conditions, execution-time filters, parent skipped |
| `S \ F` | Started yet never reached terminal outcome | Process crash, hard kill, reporter error, incomplete run |
| `F \ R` | Runner finished yet missing from reports | Artifact upload, XML parsing, overwritten XML, missing shard |
| `R \ F` | Report contains tests absent from this run's execution | Stale artifacts, cross-run merge error, caching, duplicate files |
| Duplicate in R | Same case appears repeatedly without distinguishing attempts | Retries, overlapping shards, bad report merges |

These set expressions represent a **logical model**, not raw formulas applied straight to JUnit XML. `D` contains engine descriptors while `E` contains scenario IDs—mapping comes first. `S` and `F` can hold multiple execution attempts per scenario; normalize units and keep attempt metadata.

### Equations you must never assume

- `|E| = |D|` **does not** prove every expected scenario ran properly.
- `|D| = |R|` **does not** prove everything finished successfully.
- `R has 0 failures` **does not** prove `D` is non-empty.
- `R has 100 tests` **does not** prove 100 distinct scenarios, due to parameterized/repeated tests and retries.
- `test task SUCCESS` **does not** prove code executed in this run if the task resolved via up-to-date/cache or held zero tests.

You must establish **sufficient tests and accurate identities** before evaluating pass/fail outcomes.

## 5. Maintaining a test inventory as the source of truth for E

Teams should maintain expected scenarios **independently of runner outputs**. Using the previous run's count as the next run's expectation allows a broken discovery pass to shrink the baseline silently.

Illustrative manifest:

~~~yaml
version: 1
module: VALIDATION_TESTING_SCOPE_INTEGRATION_TEST
suite: integrationTest
scenarioUnits:
  - id: IT-ORDER-017
    owner: order-team
    requirement: reject-over-limit-without-side-effects
    implementation: com.acme.orders.OrderLimitIT#rejectsOverLimit
    boundaries: [http, postgres, kafka]
    requiredOn: [pull-request, main]
    minimumCompleted: 1
    allowSkipped: false

  - id: IT-PAYMENT-004
    owner: payment-team
    requirement: timeout-does-not-double-charge
    implementation: com.acme.payment.PaymentRetryIT#timeoutIsIdempotent
    boundaries: [http-stub, postgres]
    requiredOn: [main]
    minimumCompleted: 1
    allowSkipped: false
~~~

This is a **team-defined schema**, not a file generated automatically by JUnit. Manage it via YAML, JSON, CSV, or a database. Key fields:

- **Stable scenario ID** and business contract description.
- **Owner** accountable when a test stops being discovered.
- **Expected suite/profile** (PR, main, nightly, or manual).
- **Implementation mapping** to test class, method, or invocation family.
- **Required boundaries** preventing mocked unit tests from masquerading as integration tests.
- **Minimum completion** and policy for skipped/aborted states.
- **Lifecycle status** when scenarios are retired or replaced under review.

Never auto-append newly discovered classes into the inventory and immediately count them as reviewed. Equally, update outdated manifests intentionally in PRs with justification rather than clinging to an immutable "golden count."

## 6. Scoping E to real pipelines

Projects operate distinct suites:

| Pipeline | Expected to run | May legitimately not run |
| --- | --- | --- |
| Local fast feedback | Unit tests and selected integration | Heavy reliability suites |
| Pull request | Unit + integration smoke + database/message contracts | Long-running chaos/sandbox tests |
| Main branch | Full integration suite, migration tests | Certain external sandbox flows per policy |
| Nightly | Retry/fault/rebalance/rebuild scenarios | Tests restricted to manual triggers |
| Release | Full risk-based verification + reports | Approved quarantined tests |

If `IT-PAYMENT-004` is required only on `main`, a PR run should not flag it as missing from PR expectations. Conversely, never rewrite `E` after inspecting test reports just to force green; establish expected scope from workflow/branch policy **prior to execution**.

### Environment-bound manifests

A Docker-dependent test cannot run on a runner lacking Testcontainers support; if it is a mandatory integration gate, the pipeline must report missing capability, fail, or route to a capable runner—never silently skip and pass the gate. Environment exclusions must be explicit and owned.

## 7. How test discovery actually works

Under JUnit Platform, the flow generally follows:

~~~mermaid
flowchart TD
    SRC["Source/test classes"] --> BUILD["Compile + test runtime classpath"]
    BUILD --> LAUNCHER["JUnit Platform Launcher"]
    LAUNCHER --> ENG["Test engines"]
    ENG --> SEL["Selectors + discovery filters"]
    SEL --> PLAN["Discovered TestPlan"]
    PLAN --> EXEC["Execution conditions + scheduling"]
    EXEC --> RES["Execution events/results"]
    RES --> REP["JUnit XML/HTML/CI reports"]
~~~

Reasons tests fail to appear:

1. File was not compiled into the test source set.
2. Test class sits outside the task's classpath.
3. Build tool filters exclude the class/method.
4. Matching JUnit Jupiter engine is missing.
5. Engine rejects class/method: missing annotation, bad visibility/extension, invalid `@Nested` structure.
6. Tag/exclude filters drop tests.
7. A different task owns integration tests and CI never called it.
8. Incompatible Launcher/engine versions.
9. Module or shard was omitted by the CI matrix.
10. A discovery exception truncated the plan or aborted the task before reporting.

**Important:** JUnit Platform discovery does not necessarily know every dynamic invocation upfront because `@TestFactory` registers children at execution time. Hence "initial TestPlan test count" differs from "runtime registrations/executions" in suites with dynamic tests.

## 8. JUnit Jupiter: annotations affecting counts and statuses

### 8.1. Standard tests

~~~java
@Tag("integration")
class OrderRepositoryIT {

    @Test
    void persistsOrderIntoPostgres() {
        // Uses real PostgreSQL.
    }
}
~~~

When the test engine loads, the task includes the class, and filters match, this method appears as a test descriptor and starts unless disabled/skipped by conditions.

### 8.2. Disabled is not absent

~~~java
@Disabled("Pending migration to new schema")
@Test
void readsLegacySchema() {
    // Will not run while the disabled condition holds.
}
~~~

A known yet skipped test differs from an undiscovered test. Reports must record the **reason** and enforce policy:

- If mandatory on PRs, `@Disabled` must fail the reconciliation gate (unless covered by a formal, expiring waiver).
- Temporarily quarantined tests require an owner, incident ID, expiry, and restoration plan.
- A disabled test never counts as "successfully verified."

### 8.3. Assumption aborts differ from assertion failures

~~~java
@Test
void requiresExternalFeatureFlag() {
    Assumptions.assumeTrue(featureAvailable());
    // Subsequent assertions run only when the assumption holds.
}
~~~

A failed assumption normally yields **`ABORTED`**, neither an assertion failure nor successful coverage. On mandatory integration gates, track aborted tests separately and treat them as unproven behavior.

### 8.4. Parameterized, repeated, and dynamic tests

~~~java
@ParameterizedTest(name = "amount={0}")
@ValueSource(ints = {0, 1, 100, 1000})
void validatesAmount(int amount) {
    // One method yielding multiple invocations.
}
~~~

One method can spawn four executions. `@RepeatedTest(20)` produces 20 invocations. `@TestFactory` registers dynamic children at runtime. Reconcile using **scenario-family** inventory mappings or declared expected invocation counts rather than equating `@Test` method counts directly to JUnit XML testcase counts.

### 8.5. Nested and container descriptors

`@Nested` builds a tree of test containers; container nodes are not test leaves. Counting every `TestIdentifier` in `TestPlan` inflates totals with classes, nested containers, and template nodes. Filter by `isTest()` when counting executable test descriptors and track dynamic registrations separately.

## 9. Gradle: ensure integrationTest exists and is actually invoked

A Spring Boot Gradle project might place unit and integration tests in `src/test/java` separated by `*IT` naming. The Groovy DSL example below separates two test tasks **sharing one compiled test source set**:

~~~groovy
plugins {
    id 'java'
}

tasks.named('test', Test) {
    useJUnitPlatform()
    filter {
        excludeTestsMatching '*IT'
    }
    reports {
        junitXml.required = true
        html.required = true
    }
}

tasks.register('integrationTest', Test) {
    description = 'Run integration test classes with the IT suffix'
    group = 'verification'

    testClassesDirs = sourceSets.test.output.classesDirs
    classpath = sourceSets.test.runtimeClasspath

    useJUnitPlatform()

    filter {
        includeTestsMatching '*IT'
    }

    shouldRunAfter(tasks.named('test'))

    reports {
        junitXml.required = true
        html.required = true
    }
}
~~~

To ensure `check` always requires integration tests, link it:

~~~groovy
tasks.named('check') {
    dependsOn(tasks.named('integrationTest'))
}
~~~

**Crucial distinction:** `shouldRunAfter` controls ordering only when both tasks already enter the task graph; it **never** causes `integrationTest` to run automatically. Either `dependsOn` or explicit CI invocation puts the task in the graph. Real projects may use `src/integrationTest/java` or the JVM Test Suite plugin instead of suffixes; reconciliation always confirms the active task and runtime classpath.

### 9.1. Do not confuse compiling/discovering with executing

`OrderFlowIT` can compile cleanly without being selected by any test task. Conversely, classes placed in `src/integrationTest/java` are neither compiled nor run by standard `test` source sets without extra setup. Test inventories should specify target tasks/source sets so missing tests point directly to the right config.

### 9.2. Invoke both tasks instead of relying on `build` or `test` out of habit

Example CI stage needing both unit and integration suites:

~~~bash
./gradlew clean test integrationTest --continue
~~~

`--continue` tells Gradle to keep running independent tasks after a failure to gather fuller reports. It **never** turns failures into passes: if any test task fails, the overall build still fails. Other projects wire both into `check`; inspect the actual task graph rather than assuming.

### 9.3. Zero tests can still exit with build success

A test task whose filters or compilation yield zero candidates can exit 0 or simply warn "no tests" depending on Gradle version/config. Some versions offer fail-on-no-tests options, yet never rely on that alone across all projects. A **post-run reconciliation gate** should fail whenever mandatory integration tasks report 0 tests or omit inventoried scenarios.

### 9.4. Exclusions must be reviewed, not silently multiplied

A class can be dropped via:

- `filter.includeTestsMatching` / `excludeTestsMatching`.
- `Test` task class-file includes/excludes.
- JUnit tag filters.
- `-D...` or Gradle `--tests` subsetting.
- Build profiles or CI branch conditions.
- Test engine/provider or discovery errors.

Log and capture active filters in CI metadata. If a PR adds `excludeTestsMatching('*KafkaIT')` to silence a red build, the expected inventory must flag the missing scenario immediately.

## 10. Maven: Surefire and Failsafe are two separate phases

In Maven Java/Spring projects, conventions typically use:

- **Surefire** for unit tests in the `test` phase.
- **Failsafe** for integration tests in `integration-test` and result verification in `verify`, when bound appropriately.

Illustrative configuration:

~~~xml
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
~~~

Manage plugin/engine versions via project/`pluginManagement` for reproducibility. These patterns illustrate the `*IT` convention; verify your project's actual include rules and Failsafe discovery.

### 10.1. Why `mvn test` skips integration tests

Running:

~~~bash
mvn -B test
~~~

halts after the `test` phase, never entering `integration-test`/`verify`. If the inventory requires Failsafe integration tests while CI invokes only `mvn test`, the pipeline turns green with zero integration tests run. Typically, run through `verify`:

~~~bash
mvn -B verify
~~~

In multi-module Maven builds, also audit reactor/module selection: modules containing integration tests can be skipped by `-pl`, inactive profiles, or CI conditionals.

### 10.2. Do not merge Surefire and Failsafe counts blindly

By default, XML reports often land in:

~~~text
target/surefire-reports/TEST-*.xml
target/failsafe-reports/TEST-*.xml
~~~

Tag each report with its originating module and task instead of summing raw `tests` counts. Overlapping includes/excludes between Surefire and Failsafe execute the same class twice, inflating testcase counts without adding scenario coverage.

### 10.3. Detecting empty suites is an explicit check

Passing `mvn verify` is insufficient if Failsafe discovered zero critical tests. While plugin versions offer fail-if-no-tests flags, you still need an independent inventory check because "running at least one test" does not prove **all expected tests** ran.

## 11. JUnit Platform TestPlan: measuring discovery at the source

The JUnit Platform Launcher can construct a `TestPlan` prior to execution, catching "tests missing from the test engine" before XML parsing.

Java example (JUnit Platform Launcher API; match packages/imports to your version):

~~~java
import static org.junit.platform.engine.discovery.DiscoverySelectors
    .selectPackage;

import org.junit.platform.launcher.Launcher;
import org.junit.platform.launcher.LauncherDiscoveryRequest;
import org.junit.platform.launcher.TestIdentifier;
import org.junit.platform.launcher.TestPlan;
import org.junit.platform.launcher.core.LauncherDiscoveryRequestBuilder;
import org.junit.platform.launcher.core.LauncherFactory;

public final class JUnitDiscoveryAudit {

    public static void main(String[] args) {
        LauncherDiscoveryRequest request =
            LauncherDiscoveryRequestBuilder.request()
                .selectors(selectPackage("com.acme.integration"))
                .build();

        Launcher launcher = LauncherFactory.create();
        TestPlan plan = launcher.discover(request);

        long initialTests = plan.countTestIdentifiers(
            TestIdentifier::isTest
        );

        if (initialTests == 0) {
            throw new IllegalStateException(
                "No integration tests discovered"
            );
        }

        System.out.println(
            "initialDiscoveredTestDescriptors=" + initialTests
        );
    }
}
~~~

**Important:** this works only when executed with the **exact runtime classpath, engines, selectors, and filters** of the real integration task. Running a standalone launcher with different selectors and comparing counts against Gradle creates false discrepancies. Also, initial `TestPlan` counts exclude dynamic children registered later by `@TestFactory`.

### 11.1. Never count containers as test cases

`TestPlan` holds engine roots, classes, nested classes, template nodes, and executable tests. `countTestIdentifiers(TestIdentifier::isTest)` avoids counting container descriptors when tracking leaf descriptors. Still, business scenario coverage requires mapping back to the inventory rather than assuming 1:1 parity.

### 11.2. Unloaded test classes must also be caught

A launcher scanning `com.acme.integration` misses a class moved into `com.acme.legacy.it`. Explicit inventory mappings expose that gap. Auditing works best **inside the real build/test task or identical config** rather than maintaining a parallel test topology.

## 12. Tracking discovery, start, finish, and skips with TestExecutionListener

JUnit XML shows executed testcases and outcomes, yet often hides descriptors **discovered but never started**. For deeper reconciliation, attach a JUnit Platform `TestExecutionListener` to the launcher.

### 12.1. Thread-safe listener illustration

~~~java
import java.util.Set;
import java.util.Map;
import java.util.HashSet;
import java.util.concurrent.ConcurrentHashMap;

import org.junit.platform.engine.TestExecutionResult;
import org.junit.platform.launcher.TestExecutionListener;
import org.junit.platform.launcher.TestIdentifier;
import org.junit.platform.launcher.TestPlan;

public final class IntegrationExecutionAuditListener
        implements TestExecutionListener {

    private final Set<String> discovered =
        ConcurrentHashMap.newKeySet();

    private final Set<String> dynamic =
        ConcurrentHashMap.newKeySet();

    private final Set<String> started =
        ConcurrentHashMap.newKeySet();

    private final Set<String> skipped =
        ConcurrentHashMap.newKeySet();

    private final Map<String, TestExecutionResult.Status> finished =
        new ConcurrentHashMap<>();

    @Override
    public void testPlanExecutionStarted(TestPlan plan) {
        for (TestIdentifier root : plan.getRoots()) {
            for (TestIdentifier id : plan.getDescendants(root)) {
                if (id.isTest()) {
                    discovered.add(id.getUniqueId());
                }
            }
        }
    }

    @Override
    public void dynamicTestRegistered(TestIdentifier id) {
        if (id.isTest()) {
            dynamic.add(id.getUniqueId());
        }
    }

    @Override
    public void executionStarted(TestIdentifier id) {
        if (id.isTest()) {
            started.add(id.getUniqueId());
        }
    }

    @Override
    public void executionSkipped(TestIdentifier id, String reason) {
        if (id.isTest()) {
            skipped.add(id.getUniqueId());
        }
    }

    @Override
    public void executionFinished(
            TestIdentifier id, TestExecutionResult result) {
        if (id.isTest()) {
            finished.put(id.getUniqueId(), result.getStatus());
        }
    }

    @Override
    public void testPlanExecutionFinished(TestPlan plan) {
        Set<String> known = new HashSet<>(discovered);
        known.addAll(dynamic);

        Set<String> notStarted = new HashSet<>(known);
        notStarted.removeAll(started);
        notStarted.removeAll(skipped);

        long successful = finished.values().stream()
            .filter(s -> s == TestExecutionResult.Status.SUCCESSFUL)
            .count();

        long failed = finished.values().stream()
            .filter(s -> s == TestExecutionResult.Status.FAILED)
            .count();

        long aborted = finished.values().stream()
            .filter(s -> s == TestExecutionResult.Status.ABORTED)
            .count();

        System.out.printf(
            "discoveredInitial=%d dynamic=%d started=%d " +
            "finished=%d successful=%d failed=%d aborted=%d " +
            "skipped=%d unexplainedNotStarted=%d%n",
            discovered.size(), dynamic.size(), started.size(),
            finished.size(), successful, failed, aborted,
            skipped.size(), notStarted.size()
        );
    }
}
~~~

### 12.2. Registering the listener with the test runner launcher

Use `ServiceLoader` via a resource file:

~~~text
src/test/resources/META-INF/services/org.junit.platform.launcher.TestExecutionListener
~~~

File contents:

~~~text
com.acme.testing.IntegrationExecutionAuditListener
~~~

When the runner/build tool creates a Launcher with auto-registration enabled per your JUnit Platform version, the listener receives callbacks. Custom runners can also register listeners programmatically. **Verify the listener actually fires**; placing the class on the classpath does not guarantee instrumentation in every environment.

### 12.3. Limitations of the sample listener

- This probes **a single Launcher execution/JVM**, not aggregated state across forks or shards.
- It prints only summary counts; production auditors should write a JSON/JSONL manifest with run ID, task, engine, unique ID, source, status, and attempt to reconcile identities.
- Skipping a parent container can skip children without identical direct test callbacks; handle skip propagation per your JUnit version's semantics.
- Dynamic tests register mid-execution, so never assert 1:1 equality between `initialDiscovered` and total executions.
- A hard kill prevents `testPlanExecutionFinished` from running; reconciliation must verify explicit task/run completion markers and catch missing reports.
- Concurrent test threads emit parallel callbacks; `ConcurrentHashMap` and concurrent sets prevent races in the snippet, whereas real artifact writers need synchronization/atomic writes.
- Never log raw parameterized arguments if display names contain PII, credentials, or sensitive payloads.

Production reporting pipelines should emit **per-test event records** rather than counts alone so engineers know precisely which test vanished.

## 13. What JUnit XML can and cannot tell you

JUnit XML is the standard interchange format between Gradle/Maven and CI platforms. Simple example:

~~~xml
<testsuite name="OrderApiIT" tests="3" failures="1"
           errors="0" skipped="1" time="1.52">
  <testcase classname="com.acme.orders.OrderApiIT"
            name="createsOrder" time="0.30"/>
  <testcase classname="com.acme.orders.OrderApiIT"
            name="rejectsInvalidOrder" time="0.11">
    <failure message="Expected 422 but got 500"/>
  </testcase>
  <testcase classname="com.acme.orders.OrderApiIT"
            name="requiresUnavailableFeature" time="0.00">
    <skipped message="Feature disabled"/>
  </testcase>
</testsuite>
~~~

You can read: three testcase entries, one failure, one skipped; yet XML alone cannot answer:

- How many tests were expected initially? XML lacks the inventory.
- Were tests dropped at discovery? Usually invisible.
- Was a skipped entry `@Disabled` or an aborted assumption? Mapping varies by reporter.
- Were dynamic tests registered at runtime before the process crashed prior to writing reports?
- Which commit/run produced the report if metadata is absent?
- Does `tests=3` mean three independent business scenarios or three invocations of one parameterized method?

### 13.1. Count testcase entries instead of blindly trusting testsuite attributes

Report producers vary across XML schemas and fields. `<testsuites>` may wrap nested `<testsuite>` elements, and root/child totals can duplicate aggregates. When building comparators, parse `<testcase>` entries scoped by report source rather than summing parent and child attributes together.

### 13.2. Map aborted, skipped, and failure explicitly

JUnit Platform distinguishes `SUCCESSFUL`, `FAILED`, and `ABORTED` execution results, reporting skipped tests via a separate event. A runner's JUnit XML might map aborted tests to `<skipped>` or another tag; verify your Gradle/Maven version's exact output. For mandatory scenarios, gates must never treat aborted or skipped tests as proven passes.

### 13.3. XML files do not prove the task executed in the current run

Lingering files in `build/test-results`, or Gradle `UP-TO-DATE`/`FROM-CACHE` restoring outputs, can place XML on disk even though **zero test methods ran** in this CI run. Reusing cached test results can be valid under strict policies, yet integration gates verifying live dependencies and freshness must separate `executed now`, `reused certified result`, and `no evidence`.

## 14. Building a minimal comparator from expected inventory and JUnit XML

A pragmatic first step requires mandatory integration test classes to appear in XML with zero failures or skips. This **reconciles only at the reported-class level**, complementing rather than replacing JUnit discovery listeners and scenario mappings.

### 14.1. Class-level manifest

~~~json
{
  "suite": "integrationTest",
  "requiredClasses": [
    "com.acme.orders.OrderApiIT",
    "com.acme.orders.OrderRepositoryIT",
    "com.acme.messaging.OrderEventsIT",
    "com.acme.http.PaymentClientIT"
  ]
}
~~~

This manifest is a simplified projection of the full inventory (`E`). If a class holds four tests yet XML reports only one testcase, class-level checks miss the three absent methods. Treat this as a **minimum guard**; catching missing scenarios requires stable scenario IDs and execution audits.

### 14.2. Illustrative Python comparator

~~~python
from collections import defaultdict
from pathlib import Path
import json
import sys
import xml.etree.ElementTree as ET

def read_reported_cases(report_root: Path):
    report_files = sorted(report_root.rglob("TEST-*.xml"))
    if not report_files:
        raise RuntimeError(
            "No JUnit XML report files: tests may not have run"
        )

    by_class = defaultdict(list)

    for file in report_files:
        root = ET.parse(file).getroot()
        for testcase in root.iter("testcase"):
            class_name = testcase.get("classname", "").strip()
            case_name = testcase.get("name", "").strip()

            if testcase.find("failure") is not None:
                status = "failed"
            elif testcase.find("error") is not None:
                status = "error"
            elif testcase.find("skipped") is not None:
                status = "skipped"
            else:
                status = "reported-success"

            if class_name:
                by_class[class_name].append({
                    "case": case_name,
                    "status": status,
                    "source": str(file)
                })

    return report_files, by_class

def main():
    if len(sys.argv) != 3:
        raise SystemExit(
            "Usage: check.py expected-classes.json REPORT_ROOT"
        )

    expected_data = json.loads(
        Path(sys.argv[1]).read_text(encoding="utf-8")
    )
    expected = set(expected_data["requiredClasses"])

    files, cases = read_reported_cases(Path(sys.argv[2]))
    found = set(cases)
    missing = sorted(expected - found)
    unexpected = sorted(found - expected)

    invalid = {
        class_name: [
            entry for entry in cases.get(class_name, [])
            if entry["status"] != "reported-success"
        ]
        for class_name in sorted(expected & found)
    }
    invalid = {
        name: entries for name, entries in invalid.items()
        if entries
    }

    print("reportFiles:", len(files))
    print("expectedClasses:", len(expected))
    print("reportedClasses:", len(found))
    print("missingClasses:", missing)
    print("unexpectedClasses:", unexpected)
    print("nonPassingExpectedCases:", invalid)

    if missing or invalid:
        raise SystemExit(1)

if __name__ == "__main__":
    main()
~~~

Example invocation after the test task completes:

~~~bash
python check.py expected-classes.json build/test-results
~~~

This is a **learning algorithm sample**, not a pre-existing script in your project. For Maven, report roots may be `target/surefire-reports` or `target/failsafe-reports`; multi-module/sharded builds need structured artifact collection.

### 14.3. Key limitations of the comparator

- Proves only that class names appear in JUnit XML, **not that all expected methods/scenarios executed**.
- `reported-success` means no `failure`/`error`/`skipped` child elements appeared in that format—**not verified live execution** if reports differ structurally or are stale.
- Flags classes with skipped cases without distinguishing optional from mandatory skips.
- Prints unexpected classes without failing; stricter policies may require reviewing every `D \ E`.
- Merges same-class entries across shards; duplicate/attempt detection belongs in a separate aggregation step.
- Custom XML namespaces or missing `classname` attributes require parser adapters.
- Crashes can produce malformed/truncated XML; parse errors must fail the gate rather than being ignored.

**Full `E/D/S/F/R` reconciliation requires per-test audit events carrying scenario ID, test identifier, run ID, task, shard, attempt, and terminal status.**

## 15. Designing execution audit records mergeable across CI

A machine-readable event record should carry at least:

~~~json
{
  "runId": "ci-4812",
  "commitSha": "abcd1234",
  "module": "orders-service",
  "task": "integrationTest",
  "shard": "2-of-4",
  "forkId": "jvm-1",
  "engine": "junit-jupiter",
  "scenarioIds": ["IT-ORDER-017"],
  "testUniqueId": "[engine:junit-jupiter]/[class:...]/[method:...]",
  "displayName": "IT-ORDER-017: Over-limit request",
  "event": "FINISHED",
  "status": "SUCCESSFUL",
  "attempt": 1,
  "durationMillis": 643
}
~~~

These fields represent a **custom audit schema**. `testUniqueId` is not guaranteed stable across refactors or JUnit versions; `scenarioIds` comes from inventory/test metadata. `attempt` separates retries from accidental duplicate scheduling across shards. `runId`/`commitSha` guard against stale XML.

### 15.1. Event types to collect

| Event | Purpose |
| --- | --- |
| `DISCOVERED` | Confirm descriptor existed in the plan at discovery |
| `DYNAMIC_REGISTERED` | Track dynamic children added during execution |
| `STARTED` | Confirm the test actually began executing |
| `FINISHED_SUCCESSFUL` | Completed with pass |
| `FINISHED_FAILED` | Completed with failure |
| `FINISHED_ABORTED` | Aborted due to assumption/abort semantics |
| `SKIPPED` | Never started due to condition or `@Disabled` |
| `TASK_STARTED` | Confirm the test task genuinely launched |
| `TASK_FINISHED` | Confirm task completion and reporter flush opportunity |
| `SHARD_COMPLETED` | Confirm all shard artifacts/reports uploaded |

`S \ F` cannot be detected reliably without tracking abnormal run/task/process exits. Killed processes may drop buffered events; use append-only streams or CI-side lifecycle markers and flag missing terminal markers.

### 15.2. Correlating events with a strong key

An execution key can be:

~~~text
(runId, module, task, shard, forkId,
 testUniqueId, invocationOrAttemptId)
~~~

Never rely solely on `displayName`, since parameterized invocations can collide or format differently. Never rely solely on `testUniqueId` across CI runs, as it lacks run identity.

### 15.3. Avoid turning auditing into a bottleneck

Parallel integration suites must not let every test thread contend over locks writing one shared JSON file. Use concurrent queues, event streams, or per-fork temporary files merged post-task. Reporters must flush cleanly and emit a completion marker; on crash, reconciliation catches the missing artifact instead of assuming pass.

### 15.4. Test names can contain sensitive data

Parameterized tests sometimes embed emails, customer IDs, tokens, or real payloads into display names. Mask/sanitize audit records; avoid putting raw arguments into unprotected cloud CI artifacts. Scenario IDs and synthetic fixture IDs usually suffice.

## 16. Collecting artifacts per task, module, and shard

Broken report aggregation corrupts `R` even when `F` is valid. For example, two shards upload to the same artifact name `test-results` and the second overwrites the first; dashboards display half the tests while the build turns green.

### 16.1. Minimum metadata accompanying every artifact

~~~yaml
runId: ci-4812
commitSha: abcd1234
module: orders-service
task: integrationTest
shardIndex: 2
shardCount: 4
testEngine: junit-jupiter
executionMode: executed-now
taskOutcome: SUCCESS
startedAt: "2026-12-12T10:00:00Z"
finishedAt: "2026-12-12T10:02:30Z"
reportFileCount: 14
~~~

Generate this metadata from real CI runtime state, never manually. `executionMode` should distinguish:

- `executed-now`: tests genuinely started in this run.
- `reused-result`: test output restored from cache with policy-valid provenance.
- `skipped-task`: task skipped due to conditions.
- `missing/unknown`: insufficient evidence.

### 16.2. Artifact naming

~~~text
ci-4812/
  orders-service/
    unitTest/
      shard-1-of-1/
        TEST-OrderServiceTest.xml
        execution-events.jsonl
        task-metadata.json
    integrationTest/
      shard-1-of-4/
        TEST-OrderApiIT.xml
        execution-events.jsonl
        task-metadata.json
      shard-2-of-4/
        TEST-OrderRepositoryIT.xml
        execution-events.jsonl
        task-metadata.json
      shard-3-of-4/
        TEST-OrderEventsIT.xml
        execution-events.jsonl
        task-metadata.json
      shard-4-of-4/
        TEST-PaymentClientIT.xml
        execution-events.jsonl
        task-metadata.json
~~~

Namespace artifacts by run/module/task/shard to prevent overwrites. When shard counts vary dynamically, metadata must inform the aggregator of the **total shard count**; any missing shard must fail the gate rather than letting the aggregator pass based only on present files.

### 16.3. Never count retries as multiple scenarios

If a test fails attempt 1 and passes attempt 2, it yields two execution attempts and two report entries. Counting that as two expected tests is wrong. Preserve each attempt with its terminal status; policy may classify the scenario "passed after retry," yet the **first-attempt failure** must stay visible and tracked as flakiness.

## 17. Sample CI workflow preserving reports on test failure

Illustrative GitHub Actions workflow (adjust action versions, security, and artifact names per organizational policy):

~~~yaml
name: integration-verification

on:
  pull_request:
  push:
    branches: [main]

jobs:
  verification:
    runs-on: ubuntu-latest
    timeout-minutes: 30

    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'
          cache: gradle

      - name: Run unit and integration tests
        run: ./gradlew clean test integrationTest --continue

      - name: Upload test XML even on failure
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: junit-${{ github.run_id }}-${{ github.run_attempt }}
          path: |
            **/build/test-results/**/TEST-*.xml
            **/build/reports/tests/**
          if-no-files-found: error
~~~

In this example, `${{ ... }}` denotes GitHub Actions expressions, not shell variables. Ensure real workflows actually define `integrationTest`, provide Docker/Testcontainers, configure permissions/retention, and execute a **reconciliation gate** after collecting reports.

### 17.1. Uploads always run, yet missing tests must still fail the gate

`if: always()` preserves reports when tests fail. It never excuses test failures; red test steps must fail the job per policy. When adding `E/D/S/F/R` reconciliation, ensure mismatches fail the workflow. If the test task never ran due to compilation errors, reconciliation should report "no execution evidence" rather than passing.

### 17.2. Production workflows should pin action versions and restrict permissions

`@v4` tags are illustrative. In production, pin full commit SHAs and govern permissions and third-party action supply chains per policy. Because CI artifacts can hold stack traces or sensitive output, enforce retention and access controls.

### 17.3. Never mis-cache test evidence

Caching Gradle/Maven dependencies differs from caching **test execution outcomes**. Whenever build tools restore test outputs from cache, record that mode explicitly and enforce policy:

- For deterministic unit tests with complete cache keys, result reuse may be acceptable.
- For integration tests hitting DBs, Kafka, or external services, caches may misrepresent current environments; most teams require live execution at gates.
- `--rerun-tasks` or adjusted cache/up-to-date rules can force re-execution when needed, with measured cost.
- Never point to leftover XML after skipping `clean` or restoring build cache to claim tests ran in this run.

## 18. CI matrices/sharding: reconcile every piece, not just totals

Suppose 100 expected scenarios split across four shards of 25 scenarios each. Possible outcomes:

| Shard A | Shard B | Shard C | Shard D | Interpretation |
| ---: | ---: | ---: | ---: | --- |
| 25 | 25 | 25 | 25 | Counts match, still reconcile IDs |
| 30 | 20 | 25 | 25 | Total matches, possibly rebalanced or skewed assignments |
| 25 | 25 | 25 | No artifact | Missing shard, gate fails |
| 25 | 25 | 25 | 25 with 5 duplicate IDs | Potentially 5 other scenarios missing despite sum = 100 |
| 25 | 25 | 25 skipped | 25 | D known yet zero successful executions in C |
| 25 | 25 | 25 cached | 25 | Separate `reused-result` from `executed-now` per policy |

### 18.1. Reconcile normalized identity sets

After mapping executions to scenario IDs, compute:

~~~text
E = expected scenario IDs for CI run
X = distinct scenario IDs with acceptable completed execution

missing = E - X
unexpected = X - E
duplicateAssignments = scenario IDs scheduled on >1 shard
~~~

Note: if a scenario requires multiple executions (parameterized dimensions, retry/failure cases), `X` must apply the scenario's full acceptance rule rather than treating a single passing testcase as completing the entire scenario.

### 18.2. Never infer valid distribution from total counts

Shard A running 40 tests and Shard B running 60 tests can still be valid if assignments shifted deliberately and the manifest reflects it. Conversely, 25/25/25/25 can be broken if 10 tests ran twice and 10 others were dropped. **Reconcile identities before calculating coverage percentages.**

### 18.3. Detecting partial artifact uploads

The aggregator must wait for all expected shard completion markers or fail on timeout. If a shard crashes mid-XML write, parse errors must fail the gate; never swallow exceptions and treat missing files as "0 failures."

## 19. Selected tests, tag filters, and branch-based selection

JUnit tags enable purposeful suite selection:

~~~java
@Tag("integration")
@Tag("messaging")
class OrderEventsIT {

    @Test
    void commitsProjectionAfterKafkaEvent() {
        // Real Kafka + PostgreSQL.
    }
}
~~~

Build tools can filter:

~~~groovy
tasks.named('integrationTest', Test) {
    useJUnitPlatform {
        includeTags 'integration'
        excludeTags 'quarantined'
    }
}
~~~

When using tag filters, manifest `E` must align with the pipeline's active tag selection. Never register `IT-ORDER-017` as mandatory on PRs while excluding its tag by default without a waiver.

### 19.1. Manually selected tests do not represent the full suite

Running `./gradlew integrationTest --tests com.acme.orders.OrderApiIT` executes a subset. Green results help debug, yet do not certify the full integration suite. Audit metadata should record selectors and filter overrides; if CI accidentally retains a debug `--tests` flag, the expected inventory immediately catches the gap.

### 19.2. Time-bounded and owned quarantine

Flaky tests can be quarantined to avoid blocking every pipeline, provided records track:

- Scenario ID and owner.
- Root cause/incident.
- Start date and expiration date.
- Where the test still executes (e.g., nightly).
- Accepted risk and replacement coverage where needed.
- Criteria for returning to mandatory gates.

Quarantine should never simply delete entries from `E` to turn dashboards green. Surface them distinctly as `expected-but-waived` with waiver metadata and expiry checks.

## 20. CI gates must verify completeness before passing

A robust gate enforces two layers:

1. **Completeness:** every mandatory scenario was selected, started, finished, and backed by valid evidence.
2. **Outcome correctness:** mandatory executions succeeded per policy—never failed, aborted, skipped, timed out, or assumed passed from stale caches/reports.

### 20.1. Suggested policy

| Condition | Mandatory PR integration scenario | Optional/nightly scenario |
| --- | --- | --- |
| Absent from inventory | Review new test, update mapping before counting coverage | Same |
| In inventory yet not discovered | Fail completeness gate | Report missing on pipelines requiring execution |
| Discovered yet skipped/disabled | Fail unless covered by owned, unexpired waiver | Report skipped; may be acceptable per scope |
| Started yet not finished | Fail; investigate process/task crash | Fail if suite was required to run |
| Finished FAILED | Fail | Fail in pipelines containing the scenario |
| Finished ABORTED | Fail if evidence is required | Per policy, never counts as pass |
| Finished SUCCESSFUL yet missing report | Fail evidence gate | Investigate artifact/reporting |
| Report from another run | Reject | Reject |
| Successful reused result from cache | Accept only if policy permits and provenance verified | Per policy |
| Finished SUCCESSFUL with matching-run report | Accept if mapping/scenario coverage is sufficient | Accept |

Without clear definitions of "mandatory," tests can quietly vanish through tag/filter edits. A strong inventory is an **evidence contract**, not merely a file list.

### 20.2. Computing coverage in the right units

Given mandatory expected scenarios \(E_m\) and scenarios with **sufficient policy-compliant executions and valid evidence** \(A\):

\[
\text{Mandatory Evidence Coverage}=\frac{|A \cap E_m|}{|E_m|}
\]

For tests requiring multiple parameter variants, `A` includes the scenario only when **all required variants** pass, not after a single passing case. If \(E_m\) is unexpectedly empty, the gate must block or mark "not applicable" per contract rather than reporting 100%.

Report companion metrics alongside it:

- **Discovery completeness:** discovered expected implementations / expected implementations.
- **Execution completeness:** mandatory scenarios started with terminal events / expected mandatory scenarios.
- **Evidence completeness:** mandatory scenarios with matching-run reports / expected mandatory scenarios.
- **Mandatory pass coverage:** mandatory scenarios meeting acceptance policy / expected mandatory scenarios.
- **Flake signal:** first-attempt failure rate and pass-after-retry count.
- **Task freshness:** `executed-now` vs. `reused-result`/`skipped-task`.

### 20.3. Use counts as signals, not replacements for identity matching

A report stating "100 expected, 100 executed" may actually reflect 90 valid tests and 10 duplicated runs. Use counts for monitoring, while **set reconciliation by scenario ID** pinpoints exact gaps and extras. Always scope every count (module, task, shard, branch, run ID).

## 21. Integration-specific flaws that distort reports

### 21.1. Tests running only when Docker is available

A Testcontainers test might:

- Fail setup because the Docker daemon is unready.
- Skip via environment logic or execution conditions.
- Escape discovery by sitting outside the source set/task.
- Run and pass while mistakenly hitting a non-container service instead of the intended container.

When PostgreSQL/Kafka are mandatory boundaries, gates must verify dependency availability and execution evidence. **Skipping tests because Docker is unavailable does not verify integration behavior.**

### 21.2. A `@SpringBootTest` runs with the target boundary mocked

For example, `OrderKafkaIT` boots a Spring context using a mocked Kafka producer/consumer or `@MockBean` replacing the very dependency the requirement demands real. The runner logs `SUCCESSFUL`. This is a **test depth failure**, not a discovery bug; the inventory should declare boundaries (real Kafka, real DB, real HTTP client to stub), and code review/test architecture must verify assertions actually cross them.

Counts of `@SpringBootTest` or Testcontainers annotations prove nothing about boundary coverage if assertions miss side effects.

### 21.3. Async tests finishing before business effects occur

~~~java
@Test
void sendsOrderEvent() throws Exception {
    kafkaTemplate.send("orders.events", orderId, payload)
        .get(10, TimeUnit.SECONDS);
    // Never asserts the listener committed the projection.
}
~~~

This passes once the broker accepts the record, even if the consumer never processes it. For committed API → Kafka → DB scenarios, await a completion marker or version:

~~~java
await().atMost(Duration.ofSeconds(20))
    .untilAsserted(() ->
        assertThat(readProjection(orderId).version())
            .isEqualTo(expectedVersion)
    );
~~~

This skeleton uses a project-defined `readProjection` helper. Assert real state and side effects, not just version fields. A "pass" report still hides defects when assertions stop short of the boundary.

### 21.4. Background threads causing flakes or un-flushed results

A test method can finish successfully while background jobs continue running. `@AfterEach` deletes fixtures before the consumer finishes, randomly breaking subsequent tests. CI reports reflect only assertions inside the test thread, not safety of trailing side effects. Await completion/quiescence and perform owner-scoped cleanup before ending tests.

### 21.5. Test slices running inside the integration task without being full integration

A `@WebMvcTest` or repository slice might run inside `integrationTest`. That is fine when verifying a slice contract, yet it must not be counted as full HTTP → service → PostgreSQL integration. Manifests should record scope by actual boundaries rather than task names.

## 22. Dashboards should expose gaps by ID, not just a green light

A useful summary for developers and reviewers:

| Component | Planned | Discovered | Started | Finished | Reported | Accepted |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| HTTP/API | 25 | 25 | 25 | 25 | 25 | 25 |
| PostgreSQL | 20 | 20 | 20 | 20 | 20 | 19 |
| Kafka/messaging | 15 | 12 | 11 | 11 | 10 | 9 |
| External HTTP | 10 | 10 | 8 | 8 | 8 | 8 |
| **Total (example)** | **70** | **67** | **64** | **64** | **63** | **61** |

This table assumes 1:1 mapping from expected scenarios to test descriptors/executions with no extra dynamic invocations. In production, avoid adding sets of mixed units directly; dashboards must normalize identities and state their policy. Columns can swap to scenario-family completeness when parameterized tests exist.

### 22.1. The missing list is the primary output of reconciliation

~~~text
CI RUN ci-4812 / commit abcd1234

MISSING_DISCOVERY:
- IT-KAFKA-014  OrderEventsIT#publishesTransactionalOutbox
- IT-KAFKA-015  OrderEventsIT#retriesConsumerAfterRestart

DISCOVERED_BUT_NOT_STARTED:
- IT-HTTP-009   PaymentClientIT#usesIdempotencyKey

STARTED_WITHOUT_FINISH:
- IT-KAFKA-012  OrderProjectionIT#recoversFromRebalance

FINISHED_BUT_NOT_REPORTED:
- IT-DB-018     MigrationIT#keepsBackwardCompatibility

FAILED_OR_ABORTED:
- IT-DB-019     TransactionIT#rollsBackOnConflict FAILED

REPORT_AGGREGATION:
- Expected shard 3-of-4 artifact missing
~~~

Saying "CI green but only 63/70 ran" gives engineers few clues. Reconciliation should list scenario IDs, test mappings, tasks, shards, and reason codes so responders know whether to fix source sets, filters, runtimes, or artifact pipelines.

### 22.2. Never let pass badges conceal missing evidence

Distinguish dashboard statuses:

- **Verified:** all mandatory scenarios executed and reported cleanly.
- **Failed test:** execution completed with failed assertions or exceptions.
- **Incomplete:** missing discovery, execution, or reports, or interrupted run.
- **Waived/quarantined:** intentionally excluded with approval and expiry.
- **Not applicable:** excluded from this pipeline's declared scope.

"Zero failures" is merely a count; it never implies **Verified** when completeness fails.

### 22.3. Trend metrics catch silent suite shrinkage

Track across commits:

- Expected scenario counts and reviewed additions/removals.
- Discovered/started/finished/reported counts.
- `E \ D` and `D \ E` deltas.
- Skipped/aborted/failed counts per suite.
- Artifact completeness per shard.
- Test and startup durations.
- Runtime modes: `executed-now`/`cached`/`skipped`.
- First-attempt failures and pass-after-retry counts.

If test counts drop suddenly by 30% alongside a faster pipeline, investigate immediately before celebrating a CI speedup.

## 23. Triage workflow when expected tests go unreported

### Step 1 — Verify expected scope

Read the versioned test inventory, branch policy, and profile. Confirm whether the scenario is mandatory in this pipeline and check for unexpired waivers. Never alter `E` using runner output.

### Step 2 — Verify task and source set

In Gradle:

- Did `integrationTest` or `check` actually run?
- Was the class compiled into the task's source set?
- Are `testClassesDirs` and `classpath` accurate?
- Are filters, tags, `--tests`, or excludes dropping it inadvertently?
- Was the task outcome `SUCCESS`, `SKIPPED`, `UP-TO-DATE`, or `FROM-CACHE`?

In Maven:

- Did CI call `verify` or only `test`?
- Are Failsafe goals bound properly?
- Was the module excluded by reactor/profile flags?
- Do include/exclude patterns match `*IT`?

### Step 3 — Verify JUnit engine and discovery

- Is `junit-jupiter-engine` on the test runtime classpath?
- Were any discovery exceptions logged?
- Do test classes/methods have valid annotations, `@Nested` structure, visibility, and selectors?
- Did `@TestFactory` register dynamic children properly?
- Does the JUnit `TestPlan` contain the expected descriptor?
- Are task-specific tag filters or execution conditions filtering it?

### Step 4 — Verify execution

If `D` holds the test yet `S` lacks it: check disabled/conditional annotations or skipped parents. If `S` holds it yet `F` lacks it: inspect OOM kills, process crashes, timeouts, CI cancellations, deadlocks, or lost reporter events. If `F` is aborted: inspect assumptions, environment checks, or interruptions; never count as pass.

### Step 5 — Verify report aggregation

- Were XML files generated and parsed cleanly?
- Do reports match the exact run ID and commit?
- Is any shard, job, or module missing its artifact?
- Did duplicate artifact names overwrite files?
- Did retries double-count results?
- Did the CI collector silently ignore malformed XML?

### Step 6 — Restore evidence and rerun with scope

Once fixed, rerun the exact task and scope. Preserve records of the failed/missing run without erasing history. If a test must be skipped intentionally, issue a formal waiver rather than editing manifests to hide gaps.

## 24. Hand-computation exercise on E/D/S/F/R

Suppose a run defines eight mandatory scenario IDs:

~~~text
E = {
  IT-API-01, IT-API-02,
  IT-DB-01, IT-DB-02,
  IT-KAFKA-01, IT-KAFKA-02,
  IT-HTTP-01, IT-HTTP-02
}
~~~

The JUnit discovery audit records:

~~~text
D = {
  IT-API-01, IT-API-02,
  IT-DB-01, IT-DB-02,
  IT-KAFKA-01,
  IT-HTTP-01, IT-HTTP-02,
  IT-LEGACY-99
}

S = {
  IT-API-01, IT-API-02,
  IT-DB-01, IT-DB-02,
  IT-KAFKA-01,
  IT-HTTP-01
}

F:
  IT-API-01   SUCCESSFUL
  IT-DB-01    SUCCESSFUL
  IT-DB-02    FAILED
  IT-KAFKA-01 SUCCESSFUL
  IT-HTTP-01  ABORTED

R:
  IT-API-01   SUCCESSFUL
  IT-DB-01    SUCCESSFUL
  IT-DB-02    FAILED
  IT-HTTP-01  ABORTED
~~~

Assume each scenario maps 1:1 to one JUnit execution, `D`/`S`/`F`/`R` are already mapped to scenario IDs, and zero retries occurred.

### Questions

1. Which scenarios belong to `E \ D`?
2. Which scenario belongs to `D \ E`?
3. How many discovered tests never started? Which IDs?
4. Which test started yet has no terminal finish?
5. Which test finished yet went unreported?
6. How many mandatory scenarios hold successful report evidence?
7. Should this pipeline be considered Verified? Why or why not?
8. If `IT-HTTP-02` is `@Disabled` due to a missing external provider, how should it be handled?
9. If someone drops in an XML containing `IT-KAFKA-01` `SUCCESSFUL` from an earlier run, does that resolve the missing report?
10. If `IT-LEGACY-99` is a valid new test, what must happen to the inventory?

### Guided solutions

- `E \ D = {IT-KAFKA-02}`: one mandatory scenario was not discovered.
- `D \ E = {IT-LEGACY-99}`: one test was discovered without being registered in the inventory; review and map it.
- `D \ S = {IT-HTTP-02, IT-LEGACY-99}`: two descriptors never started; pull specific reasons from listener/conditions.
- `S \ F = {IT-API-02}`: one test started without a terminal event; investigate process crashes/reporting.
- `F \ R = {IT-KAFKA-01}`: execution finished yet never surfaced in current artifacts.
- Mandatory scenarios with **successful report evidence** number only `IT-API-01` and `IT-DB-01` (2/8). `IT-KAFKA-01` succeeded on the runner yet lacks a report, failing evidence completeness.
- The pipeline is **not Verified** due to missing discovery, skipped/unstarted tests, incomplete execution, failure, aborted status, and a missing report.
- A `@Disabled` mandatory test requires an owned, expiring waiver or environment remediation—never implicit pass.
- Reports from old runs are invalid; recover/collect the true artifact or run a controlled rerun.
- Valid new tests must be added with mappings and owners to `E` in a reviewed change.

### Implementation exercise

Generate an `expected-classes.json` from the project inventory (never from reports), attach the JUnit Platform audit listener to `integrationTest`, and emit XML plus audit events in CI. Deliberately exclude one `*IT` class via a filter on a practice branch. The gate must pinpoint the missing ID even when remaining tests pass; remove the filter, rerun, and confirm completeness recovers. Also test `@Disabled`, an unexecuted Maven Failsafe module, and a shard missing its artifact to verify distinct error paths.

## 25. Review checklist: do expected, discovered, and executed tests match?

### Planning and inventory

- [ ] A reviewed, versioned inventory/manifest exists, never inferred solely from the prior run's report.
- [ ] Every mandatory scenario has a stable ID, owner, business requirement, and implementation mapping.
- [ ] Manifests specify PR/main/nightly/release scopes and required environments.
- [ ] Retired, moved, or renamed tests are updated in the inventory via reviewed changes.
- [ ] Parameterized, repeated, and dynamic tests define explicit counting and acceptance rules per scenario.
- [ ] Expected boundary coverage distinguishes API, Spring service, PostgreSQL, Kafka, HTTP stubs, and external sandboxes.
- [ ] Waivers and quarantined tests specify owners, reasons, expirations, and replacement coverage where needed.

### Discovery and task selection

- [ ] CI genuinely invokes `integrationTest` or the corresponding Failsafe goals.
- [ ] Test source sets and runtime classpaths contain expected classes and methods.
- [ ] JUnit Platform Launcher and Jupiter engine are compatible and present.
- [ ] Gradle/Maven class patterns align with actual naming conventions.
- [ ] Filters, tags, `--tests`, and CI branch conditions are logged and checked against the inventory.
- [ ] Mandatory classes cannot be skipped due to Docker/OS/feature conditions while turning the gate green.
- [ ] Zero tests discovered in a required suite triggers a failure/alert.
- [ ] Discovery reports separate test descriptors from containers.
- [ ] Dynamic test registrations are tracked separately when `@TestFactory` is used.

### Execution and outcomes

- [ ] Every mandatory scenario completes at least its required number of executions.
- [ ] Skipped, disabled, and aborted tests never automatically pass.
- [ ] Listeners capture `STARTED`/`FINISHED` and catch missing terminal events after crashes.
- [ ] Execution attempts/retries are tracked to avoid inflating scenario counts.
- [ ] Tests passing on retry still surface first-attempt failures/flakes.
- [ ] Async integration tests await real Kafka/DB/HTTP completion and assert business effects.
- [ ] Tests hit real dependencies across boundaries promised in the inventory.
- [ ] Context/cache/task execution modes are never mistaken for `executed-now` tests.
- [ ] Killed, timed-out, or cancelled test processes cannot yield "empty green" reports.

### Reporting and aggregation

- [ ] JUnit XML is emitted per task/module/shard without overwrites.
- [ ] Test report parsers inspect all testcase entries and map failures/errors/skips per actual format.
- [ ] Every expected shard emits a completion marker and artifacts.
- [ ] Malformed, truncated, or missing files cause failures rather than silent skips.
- [ ] Reports embed unmistakable provenance (run ID, commit SHA, or manifest).
- [ ] Reports from retries or cached tasks tag their exact source and attempt.
- [ ] Aggregators reconcile identities, not raw `tests` sums alone.
- [ ] Unexpectedly discovered tests trigger review rather than silent auto-import into the inventory.
- [ ] Missing `E \ D`, `D \ S`, `S \ F`, and `F \ R` gaps are clearly classified.
- [ ] Report uploads execute even when tests fail; failing test tasks preserve failure status.
- [ ] Test metadata and logs never leak customer PII, tokens, secrets, or raw HTTP payloads.

### CI operations and decisions

- [ ] Gates enforce both **completeness** and **successful outcomes**.
- [ ] Dashboards show planned/discovered/started/finished/reported/accepted counts per scope.
- [ ] Commit-over-commit trends spot unexpected suite shrinkage.
- [ ] A path exists to rerun `integrationTest` fully and benchmark independently of caches.
- [ ] A documented procedure exists for tracing missing tests across Gradle/Maven/JUnit and CI artifacts.
- [ ] Edits to exclusions or waivers require review and auditing.
- [ ] "0 failed" is never equated with "100% of tests ran."
- [ ] Green CI claims apply strictly to scenarios backed by real evidence.

## 26. Summary: CI must prove the **right tests** ran, not only that **the tests that ran were green**

Test reconciliation verifies a core promise: **the integration scenarios the team committed to check were discovered by tooling, genuinely started, finished cleanly, and fully reported under the exact pipeline/run**.

Remember five questions:

1. **Expected:** Which scenario IDs *must* this pipeline check today?
2. **Discovered:** Did the engine locate their exact implementations?
3. **Started:** Did those tests execute, or were they dropped by filters, `@Disabled`, or task skips?
4. **Finished:** Did they reach verified terminal statuses, or did the process die mid-run?
5. **Reported:** Is the evidence complete, bound to the exact commit/task/shard, and free of caching, staleness, or overwrites?

~~~mermaid
flowchart TD
    E["Inventory: expected scenario IDs"] --> MAP["Map to test implementation / suite"]
    MAP --> D["JUnit discovery audit"]
    D --> S["Execution lifecycle audit"]
    S --> R["JUnit XML + shard artifacts"]
    R --> G{"Completeness + outcome gate"}
    G -->|"Pass"| ACCEPT["Verified CI evidence"]
    G -->|"Mismatch"| FAIL["Fail with exact missing IDs + reason"]
    FAIL --> FIX["Repair classpath/filter/runner/report"]
    FIX --> D
~~~

An XML report showing 0 failures proves little if 20 tests vanished during discovery, four were disabled, or a shard failed to upload artifacts. Conversely, surfacing discrepancies between expected and discovered tests catches broken configurations before integration bugs escape CI.

In **`VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`**, tests spanning REST APIs, Spring services, PostgreSQL, Kafka, transactions, Testcontainers, and HTTP dependencies demand rigorous evidence: **right scenarios, real integration boundaries, verified execution outcomes, and intact report provenance**. That is the basis for trustworthy, sustainably operated integration suites in CI.
