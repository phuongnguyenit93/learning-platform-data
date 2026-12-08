# Distinguishing Test Compilation from Test Execution

In a Java project, test code is also source code. It must be compiled before the Java Virtual Machine can load and run the tests. However, **test compilation** and **test execution** are two distinct activities with separate inputs, classpaths, and goals.

Test compilation verifies that test files have valid syntax and types, that referenced classes can be found on the compile classpath, and that test code can be transformed into bytecode. Test execution loads that bytecode, discovers methods or classes marked as tests, invokes the test engine, runs the code, and evaluates the results.

Therefore, a project can compile tests successfully and still have tests fail at runtime. Conversely, if test code fails to compile, the test execution step cannot run those tests. Understanding this boundary helps you read build logs accurately, choose the right task when checking, and determine whether an error belongs to the compiler or to program execution.

## 1. Two Activities with Different Goals

| Aspect | Test Compilation | Test Execution |
|---|---|---|
| Goal | Transform test source code into bytecode | Run tests and evaluate behavior |
| Primary inputs | `.java` files in the test source set, main output, compile classpath, and compiler options | Test/main bytecode, test runtime classpath, test engine, and runtime environment |
| Direct tool | Java compiler (`javac`) via the build tool | Test runner and test engine such as JUnit Platform/Jupiter or TestNG |
| Output | Test `.class` files | Pass/fail/skip results, reports, and logs |
| Typical errors | Syntax errors, cannot find symbol, missing test API on compile classpath | Assertion failures, exceptions, missing runtime dependencies, test engine not found |
| Runs test methods? | No | Yes |

For example, the compiler can verify that calling `assertEquals(expected, actual)` is valid and that the `OrderService` class exists. It does not invoke `OrderService.createOrder()` to check the actual return value. Method invocation, assertion evaluation, and pass/fail recording only happen when tests are executed.

## 2. Where Does Test Code Live?

With the Gradle Java plugin and Maven, the common convention is to place test source code in `src/test/java` and test resources in `src/test/resources`:

```text
order-service/
└── src/
    ├── main/
    │   ├── java/
    │   │   └── com/example/OrderService.java
    │   └── resources/
    │       └── application.properties
    └── test/
        ├── java/
        │   └── com/example/OrderServiceTest.java
        └── resources/
            └── fixtures/order.json
```

`src/main/java` contains application source code. `src/test/java` contains source code used only for testing. `src/test/resources` contains fixtures, sample data, and test-specific configurations.

The build tool organizes them into two separate source sets or output groups. As a result, test-only classes and libraries do not automatically become regular runtime dependencies of the released application.

These directories are default conventions, not mandatory restrictions. Gradle can configure `sourceSets`; Maven can configure source/test source directories in the POM or via plugins.

## 3. The Test Compilation Phase

### 3.1. What Does the Compiler Do?

The Java compiler reads test source code and checks the conditions required to produce bytecode:

- Valid Java syntax.
- Correct use of data types and method signatures.
- Referenced classes, interfaces, methods, and fields can be resolved.
- Imports point to packages and types present on the appropriate compile classpath or module path.
- Language options and bytecode versions are compatible with compiler settings.

Example test:

```java
package com.example;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class OrderServiceTest {
    @Test
    void createsOrderWithExpectedStatus() {
        OrderService service = new OrderService();

        String status = service.createOrder();

        assertEquals("CREATED", status);
    }
}
```

During compilation, the compiler checks that `OrderService` can be found, `createOrder()` exists with a compatible return type, the JUnit API is on the compile classpath, and assertion calls are valid. The compiler does not call `createOrder()` and does not compare the return value against `"CREATED"`.

If `createOrder()` actually returns `PENDING`, the test code can still compile successfully. The mismatch is only detected when the test runs and the assertion is evaluated.

### 3.2. Test Compile Classpath

Test code typically uses both the application's main classes and testing libraries. Therefore, the test compile classpath usually includes:

- Compiled output of the main source code.
- Dependencies required to compile the test source code.
- Other compile dependencies inherited by the test configuration according to build tool rules.

For instance, a test calling `new OrderService()` needs to see the `OrderService` class. A test importing `org.junit.jupiter.api.Test` needs the JUnit API on the compile classpath.

If JUnit is only on the runtime classpath and missing from the compile classpath, the compiler reports package- or symbol-not-found errors when processing imports and annotations. Conversely, if a test compiles but lacks the test engine at runtime, the issue may only appear when running tests.

### 3.3. Test Resources Are Processed Separately

Tests may need JSON, CSV, or properties files. The build tool processes `src/test/resources` and places them into the test output so tests can load them via classpath resource APIs.

Example:

```java
try (var input = getClass().getResourceAsStream("/fixtures/order.json")) {
    if (input == null) {
        throw new IllegalStateException("Missing test fixture");
    }
    // Read fixture data
}
```

Processing test resources and compiling test code are two separate tasks. An aggregating task may require both to finish before tests run.

### 3.4. Test Compilation Outputs

With the Gradle Java plugin, compiled test classes are placed by default in `build/classes/java/test`, and test resources are processed into `build/resources/test`. With Maven, outputs typically reside in `target/test-classes`.

Gradle example:

```text
build/
├── classes/java/main/
│   └── com/example/OrderService.class
├── resources/main/
│   └── application.properties
├── classes/java/test/
│   └── com/example/OrderServiceTest.class
└── resources/test/
    └── fixtures/order.json
```

The `.class` files in `classes/java/test` are compiler outputs. They are not pass/fail results and do not prove that tests have run.

## 4. The Test Execution Phase

### 4.1. Test Runner and Test Engine

After tests are compiled, the test runner is responsible for launching the test execution process. The runner needs to know how to locate tests, which framework handles them, and which classpath provides runtime components.

With JUnit 5, the JUnit Platform provides the foundation for running tests, and JUnit Jupiter is the test engine that handles tests written with Jupiter APIs such as `@Test`, `@BeforeEach`, and `@AfterEach`. Other frameworks use their corresponding engines or providers.

The execution process typically includes these steps:

1. Construct the test runtime classpath or module path.
2. Start the test runner.
3. Discover tests matching the engine, class names, annotations, and filters.
4. Instantiate test classes and run framework lifecycle callbacks.
5. Invoke test methods.
6. Evaluate assertions and record outcomes.
7. Collect logs, exceptions, and reports.

A test can compile successfully yet go undiscovered if the class or method name does not match discovery rules, a filter excludes it, or the required engine is absent from the runtime classpath.

### 4.2. Test Runtime Classpath

The runtime classpath can contain components that the compiler does not need to check source code, but the test runner needs during execution. For example:

- JUnit engine or TestNG runtime.
- Test support libraries needed only at runtime.
- Database drivers or service clients for integration tests.
- Mocking, fixture, or assertion libraries with runtime components.
- The application's runtime dependencies.

Having a dependency on the compile classpath does not guarantee that all runtime components are present. Therefore, you should distinguish `testCompileClasspath` from `testRuntimeClasspath` in Gradle, or test scope and the dependency tree in Maven.

### 4.3. Assertions Are Only Evaluated at Runtime

An assertion is a condition a test uses to compare actual results with expected results. Example:

```java
assertEquals("CREATED", status);
```

The compiler only checks whether the `assertEquals` call is valid in terms of types and signature. Only when the test runner invokes the test method does JUnit evaluate the assertion. If the actual value does not match the expected value, the test is recorded as failed.

Similarly, exceptions thrown by application code, timeouts, database connection failures, or environment configuration errors are only observed during test execution, unless they cause an error during compilation itself (which is rare for typical runtime issues).

### 4.4. Execution Outcomes

The test runner records the status of each test, typically including:

- **Passed:** the test ran and all expected conditions succeeded.
- **Failed:** the test ran, but an assertion or verification condition was not met.
- **Aborted/Skipped:** the test was aborted or skipped based on a condition, framework rule, or configuration.
- **Error:** the test did not complete due to an unhandled exception or environment error not treated as an assertion failure.

Exact status names and display formats depend on the test framework and build tool. Reports help identify which tests ran, which failed, and relevant stack traces or diagnostic details.

## 5. The Two Steps in the Gradle Java Plugin

The Gradle Java plugin creates separate tasks for compiling tests, processing test resources, and executing tests. Common tasks:

| Task | Responsibility |
|---|---|
| `compileJava` | Compiles main source code |
| `processResources` | Processes main resources |
| `classes` | Aggregates required main outputs |
| `compileTestJava` | Compiles test source code |
| `processTestResources` | Processes test resources |
| `testClasses` | Aggregates compiled classes and resources of the `test` source set |
| `test` | Executes discovered tests |

Conceptual task graph:

```mermaid
flowchart TD
    A["compileJava"] --> C["classes"]
    B["processResources"] --> C
    C --> D["compileTestJava"]
    E["processTestResources"] --> F["testClasses"]
    D --> F
    F --> G["test"]
    G --> H["Test reports"]
```

This diagram illustrates the typical relationships of the Java plugin. An actual task graph may include additional tasks, dependencies, and configurations added by other plugins or the build script.

### 5.1. Compiling Test Code Only

Run:

```bash
./gradlew compileTestJava
```

Gradle executes the prerequisite tasks needed to produce main outputs and the compile classpath, then compiles the test code. This command does not instruct the `test` task to execute test methods.

If the test code has syntax errors or cannot find the JUnit API, the command may fail at `compileTestJava`. If compilation succeeds, you only know that the test sources can be converted into bytecode under the current configuration.

### 5.2. Preparing Full Test Classes Without Executing Tests

Run:

```bash
./gradlew testClasses
```

The aggregating `testClasses` task requires the outputs of tasks such as `compileTestJava` and `processTestResources`. It prepares test outputs for the runner to use, without executing the tests.

This is useful when you want to verify that test code and fixtures are prepared without starting the test runner or integration services.

### 5.3. Executing Tests

Run:

```bash
./gradlew test
```

The `test` task depends on test classes and the runtime classpath. Gradle launches test execution, discovers matching tests, and records results. If test sources fail to compile, prerequisite tasks fail so tests cannot execute.

You can filter a subset of tests:

```bash
# Run only tests with matching names
./gradlew test --tests "com.example.OrderServiceTest"

# Run a specific test method
./gradlew test --tests "com.example.OrderServiceTest.createsOrderWithExpectedStatus"
```

Filters only affect which tests are executed; they do not turn `compileTestJava` into a step that evaluates assertions. Test code must be compiled before the runner can invoke it.

### 5.4. Configuring JUnit Jupiter in Gradle

Groovy DSL example:

```groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.10.3'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

tasks.named('test') {
    useJUnitPlatform()
}
```

Here:

- `testImplementation` provides the JUnit API for test compilation and dependencies needed in the test configuration.
- `testRuntimeOnly` provides the launcher needed only when running tests.
- `useJUnitPlatform()` configures the `test` task to use the JUnit Platform to discover and execute tests.

If the JUnit API is missing from the compile classpath, `compileTestJava` may fail with a message that `org.junit.jupiter.api` cannot be found. If the engine or required runtime components are missing, test code may compile while test execution fails to run properly or discovers no tests. Analyze the error at the corresponding task and runtime classpath.

### 5.5. Gradle Test Reports

After `test` runs, the Gradle Java plugin typically generates an HTML report at:

```text
build/reports/tests/test/index.html
```

XML results typically reside in:

```text
build/test-results/test/
```

Paths can be customized. Reports show which tests passed, failed, or were skipped; on failure, you can inspect assertion messages and stack traces to identify the cause.

## 6. Test Compilation and Test Execution in Maven

Maven organizes builds into lifecycles and phases. In the default lifecycle, test-related phases appear in this order:

```text
process-resources
        |
        v
compile
        |
        v
process-test-resources
        |
        v
test-compile
        |
        v
test
```

Each phase can trigger one or more plugin goals. For a typical Java Maven project:

| Phase | Typical Work |
|---|---|
| `process-test-resources` | Copies/processes test resources |
| `test-compile` | Compiles source code in the test source directory |
| `test` | Runs unit tests via the Maven Surefire Plugin |

### 6.1. Compiling Test Code Only with Maven

Run:

```bash
./mvnw test-compile
```

Maven executes prior phases of the default lifecycle up to `test-compile`, including compiling main source code, processing test resources, and compiling test source code. This command does not reach the `test` phase, so Surefire does not run unit tests in the standard lifecycle flow.

If test sources contain compiler errors, Maven stops at `test-compile`. If the command succeeds, it confirms that test code compiled, not that assertions ran.

### 6.2. Executing Tests with Maven

Run:

```bash
./mvnw test
```

Maven executes the required phases prior to `test`, including `test-compile`, and then runs the Maven Surefire Plugin goal bound to the `test` phase. Surefire discovers and runs tests according to its configuration and discovery rules.

Thus, `mvn test` typically both compiles test code and executes tests. If you want to separate the two steps for investigation, you can run `mvn test-compile` first, followed by `mvn test`.

### 6.3. Configuring JUnit 5 in Maven

Example snippet in `pom.xml`:

```xml
<properties>
    <maven.compiler.release>21</maven.compiler.release>
    <junit.version>5.10.3</junit.version>
</properties>

<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>${junit.version}</version>
        <scope>test</scope>
    </dependency>
</dependencies>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <version>3.5.2</version>
        </plugin>
    </plugins>
</build>
```

The JUnit dependency has `test` scope, so it serves both compilation and execution of the project's tests. Maven Surefire is responsible for running unit tests in the `test` phase. Actual plugin versions and settings should be managed according to project policy, such as via a parent POM or `pluginManagement`.

### 6.4. Surefire Reports

Maven Surefire typically writes reports to:

```text
target/surefire-reports/
```

Report files help identify the number of tests run, failed tests, errors, and execution times. If `test-compile` succeeds but `test` fails, open the Surefire reports to see which test experienced the failure.

## 7. Comparing Gradle and Maven Commands

| Goal | Gradle Java Plugin | Maven Default Lifecycle |
|---|---|---|
| Compile main source code | `compileJava` | `compile` |
| Process test resources | `processTestResources` | `process-test-resources` |
| Compile test code | `compileTestJava` | `test-compile` phase |
| Prepare all test outputs | `testClasses` | No exact single default phase equivalent; `test-compile` completes pre-test preparation steps |
| Execute unit tests | `test` | `test` phase via Surefire |
| Inspect runnable work | `./gradlew tasks --all` | `./mvnw help:describe` or check lifecycle/plugin goals |

Differences in organization:

- Gradle allows invoking individual tasks. `compileTestJava` only compiles tests; `test` is the task that executes tests and depends on the required preparation tasks.
- Maven uses sequential phases. Calling `test-compile` runs earlier phases through test compilation; calling `test` continues to the test execution phase.

Do not assume two commands behave identically merely because their names look similar. Identify the phase or task the command requests and the work attached to it.

## 8. Classifying Errors by Stage

### 8.1. Test Compilation Errors

Example messages:

```text
error: cannot find symbol
    OrderService service = new OrderService();
    ^
```

Or:

```text
package org.junit.jupiter.api does not exist
```

These are compiler errors. Possible causes include:

- Incorrect class or method names in the test.
- Missing imports or wrong package declarations.
- The dependency containing the test API is not on the test compile classpath.
- Main source code is not included on the test classpath.
- Misconfigured source set or test source directory.
- Compiler options or Java version incompatible with the source code.

The investigation path is to inspect the test compilation task, source files, and compile classpath. Re-running the test runner will not resolve compiler errors.

### 8.2. Tests Compile Successfully but Are Not Discovered

Possible causes:

- Class or method names do not match discovery rules.
- Test annotations do not belong to the configured framework/engine.
- `useJUnitPlatform()` is not enabled on the Gradle `Test` task.
- Test engine is missing from the runtime classpath.
- Test filters exclude the class or method.
- The test source set is not included in the task being executed.

In this case, inspect the runner configuration, engine, runtime classpath, and test filters. Do not assume tests ran just because `.class` files exist.

### 8.3. Tests Are Discovered but Fail

Example:

```text
expected: <CREATED> but was: <PENDING>
```

This is an assertion failure. Test code compiled, the runner invoked the test, and the verification condition failed. Read the assertion, input data, and application logic to find the cause.

### 8.4. Tests Error Due to the Runtime Environment

For example, a test needs to connect to a database, but CI has not started the database yet. Test code can compile cleanly, yet at runtime it receives `Connection refused` or times out.

This is a runtime/test environment error. Check supporting services, environment variables, ports, credentials, and integration test configuration.

### 8.5. Quick Diagnostic Table

| Symptom | Problematic Stage | What to Check |
|---|---|---|
| `cannot find symbol` in a test file | Test compilation | Test code, imports, compile classpath |
| `package ... does not exist` for JUnit API | Test compilation | `testImplementation` or Maven test dependency |
| `No tests found` | Test discovery/execution | Engine, naming convention, annotations, and filters |
| `NoClassDefFoundError` when tests run | Test runtime | Runtime dependencies and classpath |
| `expected ... but was ...` | Test execution | Assertions and application behavior |
| `Connection refused` | Test execution/environment | Integration services and runtime configuration |
| Tests are skipped | Test execution/configuration | Skip conditions, assumptions, filters, and reports |

## 9. Why Successful Test Compilation Does Not Prove Quality

The compiler only checks part of a program's correctness. It does not verify that:

- Called methods return the right results.
- Databases persist data accurately.
- HTTP endpoints return expected statuses and bodies.
- Race conditions or concurrency bugs do not occur.
- Configuration files exist in the deployment environment.
- Test fixtures contain appropriate content.
- All tests were discovered and executed.

Therefore, compiling tests is a necessary condition for tests to run, not a substitute for test execution. A compile-only test command is useful for quick checks, while CI pipelines generally need to execute tests before considering a build verified.

Conversely, test execution does not completely replace compilation. When test sources change, the build must recompile so the runner executes the corresponding updated bytecode. The build tool links both steps to ensure tests run against the current sources.

## 10. Incremental Builds and Task Outcomes

Gradle tracks task inputs and outputs to decide when a task needs to re-run. Therefore, when invoking `./gradlew test`, not every test compilation task or every test necessarily runs from scratch.

Common task outcomes in Gradle logs:

- `SUCCESS`: the task executed successfully.
- `UP-TO-DATE`: inputs and outputs are still valid, so the task was skipped.
- `FROM-CACHE`: outputs were restored from the build cache.
- `NO-SOURCE`: no matching sources to process.
- `SKIPPED`: the task was skipped due to a condition or configuration.
- `FAILED`: the task failed.

If `compileTestJava` is `UP-TO-DATE`, it means Gradle did not need to recompile test code given current inputs/outputs. It does not mean tests ran. The `test` task has its own outcome and can execute or be skipped according to its own state.

Similarly, if tests have no sources or no tests are discovered, a task may report `NO-SOURCE` or a zero-test result depending on configuration. Read individual task outcomes and reports rather than only looking at the final `BUILD SUCCESSFUL` line.

For custom tasks, declare inputs and outputs accurately. If an environment variable affects tests but is omitted from the relevant task's inputs, incremental builds may not reflect environment changes as intended. Standard Gradle test tasks already manage many common inputs, but custom tasks and integration setups still need careful modeling.

## 11. Running Steps Individually to Investigate

When a build fails, you can isolate steps to locate the boundary of the issue.

### Gradle

```bash
# Compile test source code only
./gradlew compileTestJava

# Compile and process test resources
./gradlew testClasses

# Execute tests
./gradlew test

# Run tests with more detailed logging
./gradlew test --info

# Force tasks to re-run to investigate up-to-date/cache state
./gradlew test --rerun-tasks
```

### Maven

```bash
# Compile test code, without running the test phase
./mvnw test-compile

# Compile and run unit tests
./mvnw test

# Run with debug logging
./mvnw -X test
```

Gradle's `--rerun-tasks` is useful when verifying whether a task was skipped due to incremental state or caching. Maven's `-X` generates very verbose logs; only use it during investigations because the output can be long and contain configuration details that require careful handling.

## 12. Unit Tests and Integration Tests in the Workflow

Distinguishing compilation from execution is also important when a project has multiple test groups.

- **Unit tests** typically verify small logic units, run fast, and have minimal reliance on external services.
- **Integration tests** verify multiple collaborating components and may require databases, message brokers, HTTP services, or containers.

Both groups have a test compilation step and a test execution step. However, a project can use separate source sets and tasks for integration tests to isolate dependencies, runtime classpaths, and execution conditions.

With Maven, the Failsafe Plugin is commonly used for integration tests in the `integration-test` and `verify` phases. Separating `verify` lets Maven aggregate results after integration tests and teardown steps complete. Standard unit tests still run via Surefire in the `test` phase.

With Gradle, you can create a separate source set and `Test` task for integration tests. That task requires compiled test classes, a runtime classpath, and appropriate supporting services. Do not assume the default `test` task automatically runs all integration tests in the project.

## 13. Incorporating Both Steps into a CI Pipeline

A pipeline generally needs to compile test code and execute tests before producing an artifact considered verified. With the Gradle Java plugin, `./gradlew build` wires verification and assembly steps by plugin convention; the `build` task depends on `check` and `assemble`, where `check` includes standard test tasks.

With Maven, running `./mvnw verify` passes through the preceding phases of the default lifecycle, including `compile`, `test-compile`, `test`, and configured `verify` steps.

Conceptual flow:

```mermaid
flowchart TD
    A["Checkout source"] --> B["Compile main source"]
    B --> C["Compile test source"]
    C --> D["Prepare test resources and runtime"]
    D --> E["Execute tests"]
    E -->|"Pass"| F["Package artifact"]
    E -->|"Fail"| G["Stop and inspect test report"]
    F --> H["Verify / publish according to pipeline policy"]
```

In practice, processing test resources can run in parallel with compiling tests if the task graph allows; the diagram above shows the logical prerequisites that must complete before tests run. Pipelines may add static analysis, coverage, integration tests, security scans, or publishing steps.

Crucially, the CI command must actually request the test execution task or phase. If a pipeline only invokes `compileTestJava` or Maven's `test-compile`, it has only verified that test code compiles. It has not verified that tests pass.

## 14. Practice Exercise

A Gradle project has `OrderService.java` in `src/main/java` and `OrderServiceTest.java` in `src/test/java`. The test uses JUnit Jupiter and reads the fixture `src/test/resources/fixtures/order.json`.

Answer the following:

1. Which task compiles `OrderService.java`?
2. Which task compiles `OrderServiceTest.java`?
3. Which task processes the `order.json` fixture?
4. If `./gradlew compileTestJava` succeeds, what do we know and what do we not know yet?
5. Which task actually invokes the `createsOrderWithExpectedStatus()` method?
6. If tests compile but are not discovered, which components need to be checked?
7. If an assertion reports `expected CREATED but was PENDING`, which stage does the error belong to?
8. In Maven, which command stops at test compilation and which continues to run unit tests?
9. Why does `BUILD SUCCESSFUL` after `compileTestJava` not prove that tests passed?

You can verify this by running `./gradlew compileTestJava`, `./gradlew testClasses`, and `./gradlew test` in turn. Observe which tasks appear in the log, which output directories are created, and which reports only appear after test execution runs. With Maven, compare `./mvnw test-compile` and `./mvnw test`, then inspect the `target/surefire-reports` directory.

When reading build logs, always identify whether an error occurred in the test compilation task or the test execution task. Compilation confirms that test sources can become bytecode; execution confirms that tests are discovered, run, and produce results. The two steps are linked in the build pipeline, yet they answer two distinct quality questions.
