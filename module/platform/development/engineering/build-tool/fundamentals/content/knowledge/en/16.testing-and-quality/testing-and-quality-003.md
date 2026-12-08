# Organizing Unit Tests and Integration Tests in the Build Chain

A reliable build chain must verify both the small-scale logic of individual components and how components collaborate when running together. **Unit tests** focus on a single unit of source code in a narrow scope; **integration tests** verify collaboration across multiple components or with external systems such as databases, HTTP services, filesystems, or message brokers.

In Gradle, these two testing groups can be organized into separate source sets and tasks. This organization gives each group appropriate dependencies, classpaths, configurations, and execution times. You then wire the test tasks into the **check** lifecycle task so that the **build** command executes all verification steps.

## 1. How Do Unit Tests and Integration Tests Differ?

### Unit Tests

Unit tests verify the behavior of a small unit, typically a class or a group of functions with clear responsibilities. The goal is to detect logic errors without starting the entire system.

For example, an order price calculation class can be tested with various inputs:

~~~java
class PriceCalculator {
    int total(int unitPrice, int quantity) {
        if (unitPrice < 0 || quantity < 0) {
            throw new IllegalArgumentException("Values must be non-negative");
        }
        return unitPrice * quantity;
    }
}
~~~

Unit test:

~~~java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class PriceCalculatorTest {
    private final PriceCalculator calculator = new PriceCalculator();

    @Test
    void calculatesTotal() {
        assertEquals(150, calculator.total(50, 3));
    }

    @Test
    void rejectsNegativeQuantity() {
        assertThrows(
            IllegalArgumentException.class,
            () -> calculator.total(50, -1)
        );
    }
}
~~~

Unit tests typically have these characteristics:

- Run quickly and can be executed frequently.
- Use controlled data.
- Do not depend on the network, real databases, or shared services.
- Easy to pinpoint the root cause on failure.
- Can use fakes, stubs, or mocks when a dependency needs isolation.

Not every unit test needs to mock every dependency. If a small object can run with its real, simple, and deterministic implementation, using it directly often makes tests easier to read.

### Integration Tests

Integration tests verify components collaborating together. The scope can cover multiple layers within the same application, the application with a database, or the application with an external service.

For example, instead of testing only a price calculation method, an integration test can verify saving and reading an order through the service, repository, and database:

~~~java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class OrderRepositoryIntegrationTest {
    private final OrderRepository repository = TestDatabase.createRepository();

    @Test
    void savesAndLoadsOrder() {
        Order order = new Order("ORD-100", 250);

        repository.save(order);

        Order loaded = repository.findById("ORD-100").orElseThrow();
        assertEquals(250, loaded.total());
    }
}
~~~

**TestDatabase.createRepository()** here represents setting up a test database. In a real project, this could be a dedicated database, a database running in a container, or a test service managed by a fixture.

Integration tests typically:

- Take longer to run than unit tests.
- Require resource initialization and cleanup.
- May need a database, filesystem, server, or network.
- Verify configuration, mapping, serialization, and real communication.
- Require data control to prevent tests from interfering with each other.

### Quick Comparison

| Criterion | Unit Tests | Integration Tests |
|---|---|---|
| Scope | A small unit of logic | Multiple collaborating components |
| Goal | Verify behavior and business rules | Verify real wiring and interactions |
| Speed | Usually fast | Usually slower |
| External dependencies | Usually isolated | May use real implementations |
| Environment | Minimal requirements | May require services or dedicated data |
| Typical location | **src/test/java** | **src/integrationTest/java** |
| Gradle task | **test** | **integrationTest** created by the project |

The two test types complement each other. Unit tests help catch logic bugs early; integration tests catch issues when components combine, such as faulty SQL, connection configuration, or incompatible serialization.

## 2. How Does the Build Chain Typically Organize Testing?

With the Java plugin, Gradle creates the **main** and **test** source sets along with their corresponding compilation and testing tasks.

A simple build chain can be visualized as:

~~~text
build
├── check
│   └── test
│       ├── compileTestJava
│       └── processTestResources
└── assemble
    └── jar
        └── classes
            ├── compileJava
            └── processResources
~~~

In this structure:

- **compileJava** compiles main source code.
- **compileTestJava** compiles unit test source code.
- **test** runs tests belonging to the **test** source set.
- **check** is the lifecycle task aggregating verification steps.
- **assemble** creates build artifacts.
- **build** combines **check** and **assemble**.

When a project adds an integration test task, that task does not automatically become part of **check** simply because its name contains the word "test". The task must be wired explicitly:

~~~text
build
├── check
│   ├── test
│   └── integrationTest
└── assemble
~~~

Once a dependency from **check** to **integrationTest** is added, the **build** command pulls both testing groups into the graph.

## 3. Organizing Test Directories

A common Java project layout:

~~~text
my-app/
├── src/
│   ├── main/
│   │   ├── java/
│   │   └── resources/
│   ├── test/
│   │   ├── java/
│   │   └── resources/
│   └── integrationTest/
│       ├── java/
│       └── resources/
└── build.gradle.kts
~~~

Meaning:

- **src/main/java**: application source code.
- **src/main/resources**: resources packaged with the application.
- **src/test/java**: unit tests.
- **src/test/resources**: data and configuration for unit tests.
- **src/integrationTest/java**: integration tests.
- **src/integrationTest/resources**: data and configuration for integration tests.

The Gradle Java plugin automatically recognizes **main** and **test**. The **integrationTest** source set is an additional source set created by the project, so its classpaths, dependency configurations, and execution task must be configured separately.

Other names such as **functionalTest** or **acceptanceTest** can be used if they match how the team partitions tests. What matters is that the source set and task names clearly express the testing scope.

## 4. Dependencies for Each Test Group

Unit tests and integration tests can share a framework such as JUnit Jupiter, while integration tests sometimes need extra libraries or drivers to connect to test environments.

Example dependencies in Kotlin DSL:

~~~kotlin
dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.10.2")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")

    // Dependencies specific to integration tests can be added
    // to integrationTestImplementation after creating the source set.
}
~~~

Common configurations:

| Configuration | Purpose |
|---|---|
| **testImplementation** | Dependencies needed to compile unit tests |
| **testRuntimeOnly** | Dependencies needed only when running unit tests |
| **integrationTestImplementation** | Dependencies needed to compile integration tests |
| **integrationTestRuntimeOnly** | Dependencies needed only when running integration tests |
| **integrationTestCompileOnly** | Dependencies needed only on the integration test compile classpath |

If integration tests need the same framework and some of the test dependencies as unit tests, integration test configurations can extend from the corresponding test configurations. This avoids declaring the same framework twice.

Do not automatically make integration tests inherit all production or unit test dependencies if unnecessary. Keep dependencies explicit so each test group's classpath remains easy to control.

## 5. Creating the `integrationTest` Source Set in Gradle Kotlin DSL

The following example creates the **integrationTest** source set, lets integration tests access compiled classes from **main**, inherits necessary test dependencies, and creates the **integrationTest** task.

~~~kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.10.2")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

val integrationTestSourceSet = sourceSets.create("integrationTest") {
    // Integration tests need access to production classes.
    compileClasspath += sourceSets.main.get().output
    runtimeClasspath += sourceSets.main.get().output
}

// Reuse shared testing framework and dependencies.
configurations.named(integrationTestSourceSet.implementationConfigurationName) {
    extendsFrom(configurations.testImplementation.get())
}

configurations.named(integrationTestSourceSet.runtimeOnlyConfigurationName) {
    extendsFrom(configurations.testRuntimeOnly.get())
}

configurations.named(integrationTestSourceSet.compileOnlyConfigurationName) {
    extendsFrom(configurations.testCompileOnly.get())
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}

val integrationTestTask = tasks.register<Test>("integrationTest") {
    description = "Runs integration tests."
    group = "verification"

    testClassesDirs = integrationTestSourceSet.output.classesDirs
    classpath = integrationTestSourceSet.runtimeClasspath

    // Ensure the source set is compiled before running.
    dependsOn(integrationTestSourceSet.classesTaskName)

    // If test and integrationTest are both selected, run test first.
    shouldRunAfter(tasks.test)
}

// Wire integration tests into the verification lifecycle.
tasks.named("check") {
    dependsOn(integrationTestTask)
}
~~~

Key parts:

1. **sourceSets.create("integrationTest")** creates the additional source set.
2. **compileClasspath** and **runtimeClasspath** add the output of the **main** source set, allowing tests to access application code.
3. Integration test configurations inherit unit test dependencies.
4. **tasks.withType<Test>().configureEach { useJUnitPlatform() }** enables JUnit Platform for both tasks.
5. **tasks.register<Test>("integrationTest")** creates a dedicated execution task.
6. **dependsOn(integrationTestSourceSet.classesTaskName)** ensures test classes are compiled first.
7. **shouldRunAfter(tasks.test)** sets ordering when both tasks are selected.
8. **check** depends on **integrationTest**, so **build** includes integration tests.

Configuration names are retrieved from the source set to avoid manual string concatenation. For example, the **integrationTest** source set creates configurations named **integrationTestImplementation** and **integrationTestRuntimeOnly**.

If integration tests need a dedicated library, you can add it:

~~~kotlin
dependencies {
    add(
        integrationTestSourceSet.implementationConfigurationName,
        "org.testcontainers:junit-jupiter:1.19.8"
    )
}
~~~

This example illustrates adding a dependency to the source set's implementation configuration. Actual versions and libraries should match the project's Java, Gradle, and test environment.

## 6. Configuring Unit Tests and Integration Tests Separately

The **test** and **integrationTest** tasks can have different settings.

For example, unit tests can run with an appropriate number of workers and without external services:

~~~kotlin
tasks.named<Test>("test") {
    useJUnitPlatform()
    maxParallelForks = 2
}
~~~

Integration tests might need environment variables, system properties, or timeout settings:

~~~kotlin
tasks.named<Test>("integrationTest") {
    useJUnitPlatform()

    systemProperty("app.environment", "test")
    environment("DATABASE_NAME", "app_integration_test")

    maxParallelForks = 1
}
~~~

The example above assumes the test environment has a matching database. Never point integration tests at a production database or a shared database where tests could modify someone else's data.

Shared settings can be applied to all `Test` tasks:

~~~kotlin
tasks.withType<Test>().configureEach {
    useJUnitPlatform()
    testLogging {
        events("passed", "skipped", "failed")
    }
}
~~~

Then configure each task individually as needed. This reduces duplication while still allowing integration tests to have different environments and parallelism levels from unit tests.

## 7. Integrating Integration Tests into the Build Chain

Three actions must be distinguished:

- **Registering the task:** Gradle knows the **integrationTest** task exists.
- **Ordering:** specifies which task runs before which if both are selected.
- **Adding a lifecycle dependency:** ensures the task is selected when invoking an aggregating task such as **check** or **build**.

Example:

~~~kotlin
tasks.named("check") {
    dependsOn(integrationTestTask)
}
~~~

This is the configuration that causes **integrationTest** to be selected when running **check**.

Meanwhile:

~~~kotlin
tasks.named<Test>("integrationTest") {
    shouldRunAfter(tasks.test)
}
~~~

only requires integration tests to run after unit tests if both are already in the graph. **shouldRunAfter** does not pull **test** into the graph when only **integrationTest** is invoked, nor does it pull **integrationTest** into the graph when only **test** is invoked.

You can visualize it as:

~~~text
./gradlew test
    └── test

./gradlew integrationTest
    └── integrationTest

./gradlew check
    ├── test
    └── integrationTest
        (ordering constrained if both are selected)

./gradlew build
    ├── check
    │   ├── test
    │   └── integrationTest
    └── assemble
~~~

To run all tests with one command, invoke:

~~~bash
./gradlew check
~~~

To also build artifacts:

~~~bash
./gradlew build
~~~

## 8. When Should Integration Tests Run?

Not every test group needs to run at every development step.

A common strategy:

| Stage | Unit Tests | Integration Tests |
|---|---|---|
| Local development | Run frequently | Run when related code changes |
| Pull request | Run in full | Run essential subset |
| CI on main branch | Run in full | Run in full per policy |
| Before release | Run in full | Run in full and test production-like environment |
| Quick check | Select relevant tests | May be skipped if unrelated |

The exact setup depends on build duration and risk level. If integration tests are fast and stable, all of them can be wired into **check**. If a group of integration tests needs special environments or runs very slowly, the team can create a dedicated task and put an appropriate subset into the regular pipeline.

Regardless of the chosen strategy, ensure the release pipeline includes a verification step for integration tests that the team considers mandatory. Having a task defined in the build script does not mean CI runs it automatically.

## 9. Running and Filtering Tests with Gradle

Run unit tests:

~~~bash
./gradlew test
~~~

Run integration tests:

~~~bash
./gradlew integrationTest
~~~

Run both through the lifecycle task:

~~~bash
./gradlew check
~~~

Run the full build:

~~~bash
./gradlew build
~~~

Filter by class or method name with the **--tests** option:

~~~bash
./gradlew test --tests "com.example.service.PriceCalculatorTest"
~~~

For integration tests:

~~~bash
./gradlew integrationTest --tests "com.example.integration.OrderRepositoryIntegrationTest"
~~~

Enable more detailed logging:

~~~bash
./gradlew integrationTest --info --console=plain
~~~

When you only want to see which tasks are selected without executing task actions:

~~~bash
./gradlew check --dry-run --console=plain
~~~

A dry run helps confirm whether **integrationTest** is pulled into the graph via **check**. **SKIPPED** lines in a dry run only indicate plan preview mode, not actual test outcomes.

## 10. Test Reports and Results

Gradle's **Test** task generates HTML reports and XML results. For the **test** task, reports are typically located at:

~~~text
build/reports/tests/test/index.html
build/test-results/test/
~~~

For the **integrationTest** task, reports are typically located at:

~~~text
build/reports/tests/integrationTest/index.html
build/test-results/integrationTest/
~~~

Reports can show:

- Total number of tests executed.
- Passed, failed, or skipped tests.
- Execution duration.
- Assertions or exceptions that caused failures.
- Associated test classes and methods.

In CI, XML results are commonly used for the CI system to collect and display test reports. HTML is useful when developers need to investigate a failing test locally.

Do not only look at **BUILD SUCCESSFUL** and ignore the actual number of tests executed. A task can run yet find zero tests if the source set, test class pattern, or framework configuration is wrong.

## 11. Managing Data and Environments for Integration Tests

Integration tests often interact with stateful resources. If multiple tests share a database or directory, tests can interfere with each other.

Several helpful principles:

### Use a Dedicated Test Environment

Create a dedicated test database or schema. Never put production connection details in test configuration files.

### Create Reproducible Data

Each test should create the data it needs or use controlled fixtures. Avoid relying on data created by a previously executed test.

### Clean Up After Tests

Close connections, delete test data, and stop servers/containers after tests finish. Use test framework lifecycle hooks or fixtures with clear cleanup responsibilities.

### Isolate Parallel Tests

If multiple tests run concurrently, use a separate database/schema or resource name for each test. For systems using dynamic ports, avoid hardcoding a shared port.

### Avoid Depending on Unstable Services

If integration tests call external services, establish reasonable retry strategies, timeouts, and controllable test environments. Tests depending directly on public services can fail due to network issues or external maintenance.

### Keep Tests Independent of Execution Order

A test should not require another test to run beforehand to set up state. Gradle can run tasks in parallel, and test order within a task should not be used as a data management mechanism.

## 12. Controlling Execution Time and Stability

Integration tests can account for most of the build time. Some ways to keep them under control:

- Start only the services that are actually needed.
- Use shared fixtures with clear lifecycles instead of restarting heavy services for every test when safe to do so.
- Partition tests by group or tag so CI selects the right subset.
- Set timeouts for network and database operations.
- Avoid fixed sleeps; wait for real conditions with a time limit.
- Retain enough logs to identify the environment and data causing errors.
- Run tests in parallel only when resources are isolated.

You can configure the number of workers for a `Test` task:

~~~kotlin
tasks.named<Test>("integrationTest") {
    maxParallelForks = 1
}
~~~

This value limits the number of forked test processes for that task. If integration tests share resources, starting with one fork is usually easier to manage. Once tests are properly isolated, the team can increase parallelism to reduce duration.

Do not use **ignoreFailures = true** to hide failures in mandatory tests. If there are optional tests or tests for special environments, design separate tasks and pipelines so statuses are communicated clearly.

## 13. Distinguishing Test Tasks, Source Sets, and Lifecycle Tasks

Three concepts are often confused:

| Concept | Example | Role |
|---|---|---|
| Source set | **main**, **test**, **integrationTest** | Defines a group of sources, resources, and classpaths |
| Test task | **test**, **integrationTest** | Executes compiled test classes |
| Lifecycle task | **check**, **build** | Aggregates tasks toward a broader goal |

A source set does not run tests by itself. A test task needs to know test class directories and the runtime classpath. A lifecycle task must depend on the test task to include it in the build chain.

For example, creating the **integrationTest** source set without registering a task only creates the source structure and configurations. Creating the **integrationTest** task without wiring it to **check** means the task only runs when invoked directly or required by another task.

## 14. End-to-End Practical Example

Suppose a Java application has unit tests and integration tests using JUnit 5.

**Step 1: Create directories**

~~~text
src/
├── main/java/
├── test/java/
└── integrationTest/java/
~~~

**Step 2: Declare shared dependencies**

~~~kotlin
dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.10.2")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}
~~~

**Step 3: Create the `integrationTest` source set**

~~~kotlin
val integrationTestSourceSet = sourceSets.create("integrationTest") {
    compileClasspath += sourceSets.main.get().output
    runtimeClasspath += sourceSets.main.get().output
}
~~~

**Step 4: Inherit test dependencies**

~~~kotlin
configurations.named(integrationTestSourceSet.implementationConfigurationName) {
    extendsFrom(configurations.testImplementation.get())
}

configurations.named(integrationTestSourceSet.runtimeOnlyConfigurationName) {
    extendsFrom(configurations.testRuntimeOnly.get())
}
~~~

**Step 5: Register the integration test execution task**

~~~kotlin
val integrationTestTask = tasks.register<Test>("integrationTest") {
    group = "verification"
    description = "Runs integration tests."

    testClassesDirs = integrationTestSourceSet.output.classesDirs
    classpath = integrationTestSourceSet.runtimeClasspath

    dependsOn(integrationTestSourceSet.classesTaskName)
    shouldRunAfter(tasks.test)
    useJUnitPlatform()
}
~~~

**Step 6: Wire into `check`**

~~~kotlin
tasks.named("check") {
    dependsOn(integrationTestTask)
}
~~~

**Step 7: Run tests**

~~~bash
./gradlew test
./gradlew integrationTest
./gradlew check
./gradlew build
~~~

**Step 8: Inspect reports**

Open each task's HTML report inside **build/reports/tests/**. If a task does not run or finds no tests, check the source set output, test class directories, runtime classpath, and JUnit Platform configuration.

## 15. Common Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| **integrationTest** does not run when calling **build** | The task is not wired into **check** or another lifecycle task | Add **dependsOn(integrationTestTask)** to **check** |
| Test classes not found | Source set or **testClassesDirs** is misconfigured | Check **integrationTest.output.classesDirs** and compilation tasks |
| Production classes not found | **main** output is missing from compile/runtime classpath | Add **sourceSets.main.output** to the integration test classpaths |
| JUnit engine not found | Missing runtime dependency for the test framework | Check **integrationTestRuntimeOnly** and JUnit Platform configuration |
| Unit tests run on JUnit 5, but integration tests do not | **useJUnitPlatform()** was only configured on the **test** task | Configure it for all **Test** tasks or specifically for **integrationTest** |
| Tests fail because a port or database is already in use | Multiple tests share resources or run in parallel | Isolate data, schemas, and ports, and reduce **maxParallelForks** when needed |
| Tests pass locally but fail on CI | Environment differences, environment variables, or dependent services | Declare environments explicitly and inspect CI logs |
| Integration tests run multiple times unexpectedly | The task is wired into multiple branches or invoked across multiple lifecycle tasks | Inspect the task graph and dependencies to trace how it is requested |

## 16. Key Principles to Remember

- Unit tests check logic in a narrow scope; integration tests check collaboration between multiple components or external systems.
- The Gradle Java plugin provides the **main** and **test** source sets; integration tests usually need a separate source set and task.
- Integration tests must have the main output on their compile and runtime classpaths to use application code.
- Integration test configurations can inherit framework dependencies from unit tests to avoid duplicate declarations.
- A **Test** task needs test class directories, a runtime classpath, and the corresponding compilation task.
- **shouldRunAfter** only constrains ordering when both tasks are selected; **dependsOn** is what pulls a task into the graph.
- Wire integration tests into **check** so **build** runs them through the verification lifecycle.
- Use each `Test` task's own reports to inspect results and investigate failures.
- Isolate databases, files, ports, and test services to avoid order dependencies or shared state.
- Adjust parallelism based on resource isolation capability and build duration.
- CI must run the test groups required by the project's quality policy; merely registering a task does not automatically execute it.

Organizing unit tests and integration tests into separate groups helps the build chain clearly reflect the testing goal, duration, and environment of each group. When tasks are wired properly into the **check** lifecycle, the team can run unit tests quickly during development while ensuring integration tests execute during required verification steps.
