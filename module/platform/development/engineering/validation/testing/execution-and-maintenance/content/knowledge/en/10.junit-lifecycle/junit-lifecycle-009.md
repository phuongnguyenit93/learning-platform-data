# Running Tests Standalone, by Class, and by Suite

JUnit allows selecting test scope ranging from a single method or test class up to a test suite spanning multiple classes or packages. Choosing the right scope helps developers reproduce defects quickly, verify changes in a single class, and run targeted test sets in CI/CD. However, a run's result is only meaningful when each test prepares its own prerequisites, does not depend on execution order, and runs against the right build, configuration, and data.

In test operations, distinguish **how tests are selected** from **test lifecycle**. Selectors determine which tests are discovered and executed. Lifecycle determines when fixtures are created, used, and released as test methods, classes, or suites execute. A test run standalone must still have all required preconditions; running by class or suite can expose bugs involving shared state, ordering, or resource contention.

This article uses JUnit 5, covering JUnit Jupiter for the test and lifecycle model, JUnit Platform for discovery/launcher, and Suite Engine for organizing suites. Illustrative commands use Gradle, Maven, and ConsoleLauncher; exact syntax must match your repository's plugin versions and configuration.

## 1. Three Execution Scopes

Three commonly used scopes:

| Scope | What is selected | When suitable |
|---|---|---|
| Standalone test | A single test method or specific invocation | Reproducing defects, quickly verifying a newly fixed behavior |
| By class | All tests discovered within one class | Thoroughly verifying the behaviors of a component |
| By suite | Test groups declared by class, package, or tag | Smoke, regression, integration, or release verification |

Running a single test method gives the fastest feedback, but may miss interactions with other tests or shared resources. Running the full class broadens scope to cover related scenarios. A suite establishes an explicit contract on which tests must run at a given pipeline stage.

Do not use the count of executed tests as the sole measure of coverage. Track selectors, discovered tests, executed tests, skipped tests, and accompanying environment conditions.

## 2. What Components Make Up JUnit 5?

JUnit 5 is the collective name for three main components:

- **JUnit Platform:** foundation for discovering and launching tests; build tools, IDEs, or ConsoleLauncher invoke this platform.
- **JUnit Jupiter:** programming model and engine for tests written with annotations such as `@Test`, `@BeforeEach`, and `@ParameterizedTest`.
- **JUnit Vintage:** compatibility engine for running tests written with JUnit 3 or JUnit 4 on the JUnit Platform.

When running a selector, the Platform forwards discovery requests to the appropriate engines. Jupiter locates test methods and lifecycle callbacks; Suite Engine processes classes annotated with `@Suite` and forwards their inner selectors to the Platform.

High-level flow:

~~~text
Gradle / Maven / IDE / ConsoleLauncher
                 |
                 v
           JUnit Platform
                 |
        +--------+---------+
        |                  |
        v                  v
   Jupiter Engine      Suite Engine
        |                  |
        v                  v
  @Test methods       @Suite selectors
        |                  |
        +--------+---------+
                 |
                 v
        Test execution events
                 |
                 v
        Reports and evidence
~~~

JUnit Platform does not dictate all project build rules. Gradle or Maven remains responsible for compilation, task selection, classpath provisioning, and report output. Therefore, when a selector finds no tests, inspect both runner configuration and how tests are declared.

## 3. Preparing a Project to Run with JUnit Platform

A project needs engines matching its tests and a build tool configured to use JUnit Platform. For JUnit Jupiter, the common dependency is `junit-jupiter`. If using suite annotations, add `junit-platform-suite` aligned with your JUnit version family.

Gradle Kotlin DSL example:

~~~kotlin
dependencies {
    testImplementation(platform("org.junit:junit-bom:5.11.4"))
    testImplementation("org.junit.jupiter:junit-jupiter")
    testImplementation("org.junit.platform:junit-platform-suite")
}

tasks.test {
    useJUnitPlatform()
}
~~~

Maven example managing versions via the JUnit BOM:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.junit</groupId>
            <artifactId>junit-bom</artifactId>
            <version>5.11.4</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.junit.platform</groupId>
        <artifactId>junit-platform-suite</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

The versions above are examples of aligned version management. Projects should select a suitable JUnit BOM and keep modules on the same version family. With Maven Surefire, use a plugin version supporting JUnit Platform; with Gradle, enable `useJUnitPlatform()` on test tasks.

## 4. Writing Test Classes and Methods That Can Be Selected Individually

JUnit Jupiter uses `@Test` to mark test methods. Classes and methods can be package-private; there is no need to mark everything `public` as in some older frameworks.

Example:

~~~java
package com.acme.orders;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class OrderPricingTest {

    @Test
    void calculatesSubtotalForOneItem() {
        var pricing = new OrderPricing();
        var total = pricing.subtotal(3, 120);

        assertEquals(360, total);
    }

    @Test
    void rejectsNegativeQuantity() {
        var pricing = new OrderPricing();

        assertEquals(
            "Quantity must be positive",
            pricing.validateQuantity(-1)
        );
    }
}
~~~

Method names should describe the behavior and key condition. When re-running a specific test, class and method names form a readable selector. Avoid overloading multiple test methods with the same name if build tools or selectors cannot cleanly distinguish signatures; if overloaded, use the full-signature method selector syntax supported by your runner.

Tests must prepare their own data and fixtures. Never rely on another test having run beforehand to create a required customer, order, or configuration.

## 5. Running a Standalone Test Method with Gradle

With Gradle, the `--tests` option accepts a class name or pattern that may include a method:

~~~bash
./gradlew test --tests "com.acme.orders.OrderPricingTest.calculatesSubtotalForOneItem"
~~~

Run all tests in a class:

~~~bash
./gradlew test --tests "com.acme.orders.OrderPricingTest"
~~~

Run by pattern when classes span multiple packages or need filtering:

~~~bash
./gradlew test --tests "*OrderPricingTest"
~~~

Gradle runs only tests matching the filter within the invoked task. If the project has multiple source sets or tasks such as `integrationTest`, invoke the right task:

~~~bash
./gradlew integrationTest --tests "com.acme.orders.OrderApiIT.createsOrder"
~~~

Task and test class names follow project conventions. If a command finishes without running any tests, check task, source set, package, method name, test engine, and filters before assuming tests PASSED.

## 6. Running a Standalone Test Method with Maven

With Maven Surefire, select classes and methods via the `-Dtest` property:

~~~bash
mvn -Dtest=OrderPricingTest#calculatesSubtotalForOneItem test
~~~

Run an entire class:

~~~bash
mvn -Dtest=OrderPricingTest test
~~~

Run multiple classes by pattern:

~~~bash
mvn -Dtest=OrderPricingTest,OrderDiscountTest test
~~~

Method selection syntax depends on the Surefire version and provider in use. Projects should verify that their plugin version supports method filtering and document the standard command in developer docs. If method names have special characters or overloads, consult the syntax for your pinned Surefire version.

Do not confuse Surefire's `-Dtest` with `-Dincludes` or other plugins' settings. A task may not use Surefire—for instance, integration tests executed via Failsafe—in which case select the proper plugin and phase.

## 7. Selecting Tests with JUnit Platform ConsoleLauncher

ConsoleLauncher lets you pass selectors directly without relying on Gradle's `--tests` or Maven's `-Dtest` syntax. It requires the JUnit Platform Console standalone JAR or corresponding runtime classpath.

Run a class:

~~~bash
java -jar junit-platform-console-standalone.jar execute \
  --select-class com.acme.orders.OrderPricingTest
~~~

Run a method:

~~~bash
java -jar junit-platform-console-standalone.jar execute \
  --select-method "com.acme.orders.OrderPricingTest#calculatesSubtotalForOneItem"
~~~

Run a package:

~~~bash
java -jar junit-platform-console-standalone.jar execute \
  --select-package com.acme.orders
~~~

Scan the classpath to discover tests:

~~~bash
java -jar junit-platform-console-standalone.jar execute \
  --scan-classpath
~~~

Broad classpath scanning can run more tests than intended. In CI, prefer explicit selectors or bounded scan configurations so run scope stays easy to explain.

## 8. Running Tests from an IDE

IDEs typically provide Run or Debug controls next to each test method, class, or suite. This is convenient when investigating failures because you can set breakpoints, inspect variables, and re-run quickly.

When using an IDE, verify:

- The run configuration targets the right module and test source set.
- JDK and classpath match project configuration.
- Environment variables, system properties, and working directory are accurate.
- Profiles, feature flags, and endpoints match the test environment.
- The IDE uses JUnit Platform if required by the project.
- Outcomes do not depend on local personal settings uncommitted to the repository.

A test passing in the IDE yet failing in CI may stem from differences in JDK, timezone, locale, environment variables, data, working directory, or dependency versions. Record necessary differences before concluding a bug only happens in CI.

## 9. Basic Lifecycle of a Test Method

JUnit Jupiter provides callbacks to prepare and release fixtures. For each test method, the typical order is:

~~~text
@BeforeAll
    |
    v
@BeforeEach
    |
    v
@Test
    |
    v
@AfterEach
    |
    v
@AfterAll
~~~

`@BeforeAll` runs once before all tests in the class; `@AfterAll` runs after all tests in the class finish. `@BeforeEach` and `@AfterEach` wrap each test method.

Example:

~~~java
class OrderServiceTest {

    private OrderRepository repository;
    private OrderService service;

    @BeforeAll
    static void startSharedDependency() {
        // Start class-shared dependency if needed.
    }

    @BeforeEach
    void setUp() {
        repository = new InMemoryOrderRepository();
        service = new OrderService(repository);
    }

    @Test
    void createsOrder() {
        var order = service.createOrder("C-100");

        assertEquals("C-100", order.customerId());
    }

    @AfterEach
    void tearDown() {
        repository.clear();
    }

    @AfterAll
    static void stopSharedDependency() {
        // Release dependency started in BeforeAll.
    }
}
~~~

This is an illustrative example; if the repository is strictly in-memory without external resources, `@AfterEach` may not be necessary. For files, sockets, connections, or executors, use proper resource closing mechanisms and ensure teardown runs when assertions fail.

## 10. PER_METHOD and PER_CLASS

JUnit Jupiter defaults to `TestInstance.Lifecycle.PER_METHOD`: creating a fresh test class instance for every test method. This reduces state sharing across test object fields.

Explicit declaration example:

~~~java
@TestInstance(TestInstance.Lifecycle.PER_METHOD)
class CartServiceTest {
    // Each test method gets its own instance.
}
~~~

With `PER_CLASS`, a single instance is used for all test methods in the class:

~~~java
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class CartServiceTest {

    private Cart cart;

    @BeforeAll
    void createSharedFixture() {
        cart = new Cart();
    }

    @Test
    void addsFirstItem() {
        cart.add("BOOK");
        assertEquals(1, cart.itemCount());
    }
}
~~~

`PER_CLASS` allows non-static `@BeforeAll` and `@AfterAll`, but mutable fields can retain state from prior tests. If one test adds an item without resetting, the next test can become order-dependent. Use `PER_CLASS` only when fixtures are designed for safe sharing or explicitly reset.

Do not use test ordering to hide state leakage. Applying `@TestMethodOrder` only fixes order; it does not make tests independent.

## 11. Running an Entire Class and Checking Independence

Running by class fits when verifying all tests for a component. For instance, a service test class may cover valid inputs, boundary values, business errors, and access checks.

Before relying on a class as a regular test unit:

- Each test creates its own required data or uses immutable fixtures.
- Tests do not depend on method execution order.
- Cleanup in one test does not delete data used by another test.
- Mutable fields are reset at the appropriate scope.
- External resources are closed or returned to pools.
- Tests enforce timeouts on waiting operations.
- Every test has assertions tied to specific behaviors.

You can run each method individually and then run the whole class. If individual methods pass yet the class fails, investigate state leakage, shared resources, ordering, concurrency, or data mutated across tests.

## 12. Using Suites to Group Multiple Classes

JUnit Platform Suite allows declaring a suite class with `@Suite` and selecting classes via `@SelectClasses`.

Example:

~~~java
package com.acme.orders;

import org.junit.platform.suite.api.SelectClasses;
import org.junit.platform.suite.api.Suite;
import org.junit.platform.suite.api.SuiteDisplayName;

@Suite
@SuiteDisplayName("Order regression suite")
@SelectClasses({
    OrderPricingTest.class,
    OrderApiTest.class,
    OrderValidationTest.class
})
public class OrderRegressionSuite {
}
~~~

A suite class declares selection scope. Actual test methods remain in their own test classes. When the suite executes, JUnit Platform discovers the selected tests and runs them with the appropriate engine.

Do not duplicate test methods into the suite. Avoid placing business logic or complex test data inside the suite class; leave fixtures and lifecycles to individual test classes or extensions.

## 13. Selecting Suites by Package

If a suite should include all tests discovered in one or more packages, use `@SelectPackages`:

~~~java
@Suite
@SuiteDisplayName("Order and payment integration suite")
@SelectPackages({
    "com.acme.orders",
    "com.acme.payments.integration"
})
public class OrderPaymentIntegrationSuite {
}
~~~

Package selectors automatically pick up new tests added to those packages later. While convenient for self-expanding suites, this can also increase runtime or accidentally pull slow tests into a fast pipeline.

When scope must remain stable, select classes explicitly or combine packages with tag filters. When a package holds both unit and integration tests, distinguish them clearly via tags or source set layout.

## 14. Filtering Suites with Tags

Tags let you select tests by purpose or traits. Tags can be placed on methods or classes:

~~~java
class OrderApiTest {

    @Test
    @Tag("smoke")
    @Tag("critical")
    void createsOrder() {
        // ...
    }

    @Test
    @Tag("regression")
    void rejectsUnknownProduct() {
        // ...
    }

    @Test
    @Tag("slow")
    @Tag("integration")
    void handlesPaymentProviderTimeout() {
        // ...
    }
}
~~~

Suites can filter tests with `@IncludeTags` and `@ExcludeTags`:

~~~java
@Suite
@SuiteDisplayName("Critical order suite")
@SelectPackages("com.acme.orders")
@IncludeTags({"critical", "smoke"})
@ExcludeTags("quarantined")
public class CriticalOrderSuite {
}
~~~

With suite annotations, include tag lists follow Suite Engine filtering semantics; multiple tags listed in `@IncludeTags` act as inclusive selections. If complex AND/OR expressions are needed, configure tag expressions in a supporting runner or launcher configuration and verify actual discovery.

Tags need a consistent vocabulary. Avoid synonymous tags or tagging everything as `smoke` merely to inflate counts. Suites must reflect clear operational intent.

## 15. Running Suites with Gradle, Maven, and ConsoleLauncher

When a suite class resides in the test source set and Suite Engine is on the classpath, the suite can be selected just like a test class.

Gradle:

~~~bash
./gradlew test --tests "com.acme.orders.OrderRegressionSuite"
~~~

Maven Surefire:

~~~bash
mvn -Dtest=OrderRegressionSuite test
~~~

ConsoleLauncher:

~~~bash
java -jar junit-platform-console-standalone.jar execute \
  --select-class com.acme.orders.OrderRegressionSuite
~~~

If the suite belongs to a separate task such as `integrationTest`, invoke that task. If the suite is not discovered, inspect the `junit-platform-suite` dependency, package, class name, test runtime classpath, and plugin versions.

A suite can span multiple engines if a project includes multiple test types and matching dependencies. Reports should show which engines ran and which selectors were applied.

## 16. Selecting Standalone Tests When Investigating Failures

When a test fails inside a suite, you must be able to re-run that exact test to determine whether the failure reproduces.

Recommended workflow:

1. Gather the failing run's Test Case ID, class, method, build, and data.
2. Use a method selector to run the test in isolation.
3. Preserve key conditions: JDK, timezone, locale, feature flags, dataset, and dependencies.
4. Record the new result and evidence under a new Run ID or attempt.
5. Run the full class to detect state leakage.
6. Run the related suite to check broader interactions.
7. Compare outcomes across standalone, class, and suite runs.

If the test fails only within the full suite, check whether:

- An earlier test mutated shared data.
- A `PER_CLASS` fixture failed to reset fields.
- Another test closed a resource still in use.
- Concurrent execution caused contention over files, ports, or records.
- The test depends on ordering or environment state.
- Clocks, random seeds, or external data changed.

Never treat a passing standalone rerun as proof that a defect is fixed. If a test is flaky, collect multiple controlled runs and diagnose the root cause.

## 17. Lifecycle When Running a Suite

Suites organize discovery and selection; fixture lifecycles still belong to the selected test classes and extensions. For instance, `@BeforeEach` in `OrderApiTest` wraps each method of that class, not the entire suite once.

One way to divide responsibilities:

| Component | Responsibility |
|---|---|
| Suite class | Select classes/packages/tags |
| Test class | Group tests sharing scope and related fixtures |
| `@BeforeEach` / `@AfterEach` | Prepare and release per-test data/resources |
| `@BeforeAll` / `@AfterAll` | Manage class-shared resources |
| JUnit Extension | Integrate lifecycles or shared resources per extension contracts |
| Build task / CI job | Select tasks, supply environment config, and collect reports |

Do not place `@BeforeEach` on a suite class expecting it to run before every test method inside the suite. If a shared dependency is needed across classes, manage it in appropriate test classes, extensions, or pipeline provisioning steps.

## 18. Parallel Execution and Shared Resources

JUnit Jupiter supports parallel execution when enabled via configuration. This can be declared in `junit-platform.properties`:

~~~properties
junit.jupiter.execution.parallel.enabled = true
junit.jupiter.execution.parallel.mode.default = concurrent
junit.jupiter.execution.parallel.mode.classes.default = concurrent
junit.jupiter.execution.parallel.config.strategy = dynamic
junit.jupiter.execution.parallel.config.dynamic.factor = 0.5
~~~

These values are illustrative settings. Account for CI worker counts, CPU, database quotas, and downstream service limits. Enabling parallelism can surface race conditions or resource contention if fixtures were not designed for concurrency.

For shared resources, `@ResourceLock` can declare synchronized access regions:

~~~java
@ResourceLock(
    value = Resources.SYSTEM_PROPERTIES,
    mode = ResourceAccessMode.READ_WRITE
)
@Test
void changesSystemProperty() {
    System.setProperty("feature.mode", "test");
    assertEquals("test", System.getProperty("feature.mode"));
}
~~~

Resource locks only protect tests adhering to the same lock convention. They do not replace data isolation or thread-safe design. If a class cannot run safely in parallel, consider `@Execution(ExecutionMode.SAME_THREAD)` or `@Isolated` depending on scope and JUnit version.

## 19. Reporting Discovery and Execution Outcomes

A run should distinguish:

- **Selected:** tests chosen by selectors.
- **Discovered:** tests actually found by engines.
- **Started:** tests that began execution.
- **Successful:** tests that finished successfully.
- **Failed:** tests with failing outcomes.
- **Aborted/Skipped:** tests aborted or skipped due to conditions.
- **Not discovered:** expected tests that the engine did not find.

If a selector matches zero tests, pipelines should surface this clearly instead of treating a green task as successful verification. Check test counts, XML reports, and discovery logs.

Reports should record:

- Run ID and full selector.
- Build/commit and JDK version.
- Gradle/Maven and plugin versions.
- JUnit Platform, Jupiter, and Suite Engine versions.
- Discovered test classes/methods.
- Status and duration of each test.
- Environment, dataset, and feature flags.
- Related logs, reports, and defects.

When re-running a test, create a new attempt rather than overwriting prior results. This separates deterministic failures from intermittent issues.

## 20. Common Errors When Running by Method, Class, and Suite

| Issue | Common cause | How to fix |
|---|---|---|
| Method selector finds no test | Wrong package, method name, or signature | Verify full name and runner syntax |
| Gradle task passes without running tests | Filter mismatch or task lacks test source set | Check test counts and reports |
| Maven does not run suite | Missing Surefire/provider or Suite Engine | Check plugin versions and test runtime dependencies |
| Standalone test PASSES but class FAILS | State leakage or order dependency | Inspect fixtures and mutable data |
| Class PASSES but suite FAILS | Cross-class conflict or shared resources | Run suite sequentially to isolate, then fix isolation |
| Suite suddenly runs slower | Package selector picked up new tests | Review discovered list and tags |
| Tests fail when parallelism is enabled | Race conditions or file/port/database contention | Isolate resources or apply proper locks |
| `@BeforeAll` errors requiring static method | Default `PER_METHOD` lifecycle | Use static callbacks or intentional `PER_CLASS` |
| Behavior differs between IDE and CI | Different JDK, env, working directory, or dependencies | Compare configs and versions |
| Suite does not apply tags as expected | Misconfigured filters or tag metadata | Inspect annotations and discovery output |

## 21. Workflow for Selecting Scope by Goal

Selection can be standardized as follows:

| Situation | Recommended scope | What to confirm |
|---|---|---|
| Editing a single method | Standalone test method | Self-prepared fixtures, reproducible data |
| Editing logic of one class | Full test class | No order dependency |
| Changes across multiple classes in a domain | Class-based or package-based suite | Accurate discovery list |
| Pull request | Smoke/critical suite plus tests relevant to changes | Mandatory tests are not filtered out |
| Nightly regression | Designated regression suite or package | Tags and runtimes remain controlled |
| Investigating suite-only failure | Method -> class -> suite | Keep identical environment and data conditions |
| Verifying parallel execution capability | Suite with parallel config | No unintended shared mutable state |

Selected scope must fit the run's objective. A single method run does not replace regression testing; a large suite does not automatically prove every requirement was checked.

## 22. Pre-Run Checklist

~~~markdown
# JUnit execution checklist

## Selectors and scope
- [ ] Decided whether to run method, class, package, or suite
- [ ] Class, method, and package names are accurate
- [ ] Suite annotations and tag filters match intent
- [ ] Correct Gradle/Maven task and source set chosen
- [ ] Discovered test count matches expectations

## Lifecycle and fixtures
- [ ] Before/After callbacks match scope
- [ ] Tests prepare their own required data
- [ ] PER_METHOD or PER_CLASS selected intentionally
- [ ] Resources close on PASS, FAIL, and setup failures
- [ ] Suite does not rely on test ordering

## Environment and concurrency
- [ ] JDK, JUnit, and plugin versions are correct
- [ ] Environment, dataset, and feature flags recorded
- [ ] Parallelism matches resource capacity
- [ ] Files, sockets, connections, and shared state are isolated
- [ ] Timeouts and cancellation configured

## Results and traceability
- [ ] Run ID and selectors recorded
- [ ] Discovered, started, passed, failed, and skipped distinguished
- [ ] XML/reports and logs persisted
- [ ] Defects linked to tests and evidence
- [ ] Reruns create new attempts without overwriting history
~~~

Adapt the checklist to your project's layout. If the project has integration tasks, separate suites, or multiple engines, add corresponding checks.

## 23. Maintaining Execution Quality in CI/CD

Teams should publish standard commands so developers can run identical selectors locally and in CI. Documentation should explain how to run methods, classes, suites, and integration tasks, as well as where reports live and how to read discovery statuses.

Useful operational metrics:

- Runtime per method, class, and suite.
- Ratio of discovered tests vs. expected count.
- Rate of failures appearing only in class or suite runs.
- Flaky rate and rerun counts.
- Fixture cleanup success rate.
- Worker, thread, and connection pool utilization.
- Count of skipped or undiscovered tests.
- Time from failure detection to reproduction.

As suites grow, split them by purpose and dependency rather than keeping one monolithic suite for everything. Assign owners to tags, packages, and selectors; review suite edits to avoid dropping critical tests or pulling slow tests into fast-feedback stages.

## 24. Principles to Uphold

Running tests standalone helps reproduce a specific behavior; running by class checks related tests within one component; running by suite verifies a scope organized for an operational goal. These three levels complement each other and should be chosen based on the question the run needs to answer.

Selectors only decide which tests run. Lifecycles and fixtures guarantee each test has required preconditions, properly scoped resources, and safe teardown. Tests must be order-independent, backed by reproducible data, and paired with discovery reporting so operators know precisely what executed.

Maintain a continuous control chain from **run objective → selector → test discovery → fixture/lifecycle → test execution → report/evidence → failure analysis → next scope decision**. When this chain is standardized, developers can reproduce tests quickly, teams maintain stable suites, and CI/CD produces traceable results.
