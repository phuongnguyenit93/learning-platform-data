# Running Tests in the Build Chain: Inputs and Outcomes

Testing is a verification step in the build process. When running `test`, Gradle prepares test source code and test resources, builds the required classpath, discovers matching tests, executes them, and collects the results. Thus, the outcome of a run depends on the source code contents, build configuration, and execution environment.

To interpret results accurately, distinguish three things: **which inputs were used**, **which tasks ran in the task graph**, and **what the test results indicate**. A `BUILD SUCCESSFUL` line only indicates that the tasks executed in that build completed without error; you must check the status of the `test` task and its reports to know what tests actually ran.

## 1. Where Testing Fits in the Build Chain

In a Java project using the Gradle Java Plugin, test code typically lives in the `test` source set, separate from application code in the `main` source set:

```text
src/
├── main/
│   ├── java/          # Main source code
│   └── resources/     # Resources used when running the application
└── test/
    ├── java/          # Test source code
    └── resources/     # Resources specific to testing
```

Gradle provides tasks to process both source groups. Under a standard Java configuration, the dependency chain can be visualized as follows:

```mermaid
flowchart TD
    A[compileJava] --> C[classes]
    B[processResources] --> C
    D[compileTestJava] --> F[testClasses]
    E[processTestResources] --> F
    C --> D
    C --> G[test]
    F --> G
    G --> H[check]
    I[assemble] --> J[build]
    H --> J
```

Meaning of the main tasks:

| Task | Role |
|---|---|
| `compileJava` | Compiles main source code in `src/main/java`. |
| `processResources` | Copies and processes resources of the `main` source set. |
| `classes` | Aggregates the steps needed to produce outputs for main source code. |
| `compileTestJava` | Compiles source code in `src/test/java` using the test classpath. |
| `processTestResources` | Prepares resources in `src/test/resources`. |
| `testClasses` | Aggregates compiled outputs and resources of the `test` source set. |
| `test` | Executes discovered tests according to configuration. |
| `check` | Lifecycle task for quality verification; with the Java Plugin, it depends on `test` and can include additional checks. |
| `build` | Aggregate build task; depends on packaging (`assemble`) and verification (`check`). |

The diagram illustrates dependency relationships for clarity; it is not a promise that Gradle always runs tasks in a fixed linear list. Gradle constructs a task graph from the requested tasks and `dependsOn` relationships; independent tasks may run in a different order or in parallel if configuration allows.

When requesting `test`, Gradle only needs to run tasks in the dependency graph of `test`. When requesting `check`, `test` becomes part of the verification workflow. When requesting `build`, Gradle executes both the packaging branch and the verification branch. Therefore, running `test`, `check`, and `build` covers different scopes of work.

## 2. Inputs of a Test Run

Inputs are not just test files. They can be broken down into the following groups.

### 2.1. Main Source Code and Compiled Outputs

Tests usually verify the behavior of main source code. Gradle must compile the `main` source set and include its output on the test classpath. If main source code fails to compile, test steps depending on it cannot run normally.

For example, a business class in `src/main/java` can be called from a test:

```java
public class PriceCalculator {
    public int total(int unitPrice, int quantity) {
        return unitPrice * quantity;
    }
}
```

The test uses the compiled class to verify behavior:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class PriceCalculatorTest {
    @Test
    void calculatesTotal() {
        PriceCalculator calculator = new PriceCalculator();

        assertEquals(600, calculator.total(200, 3));
    }
}
```

The example uses JUnit Jupiter. The project must declare the corresponding dependencies and configure the test engine so Gradle can discover and run this test. Simply placing a `@Test` annotation in a file does not automatically guarantee the framework is configured.

### 2.2. Test Source Code

Files in `src/test/java` describe scenarios to verify, input data, calls to the code under test, and assertion conditions.

When compiling tests, the compiler needs to see:

- The classes and methods called by the tests.
- Testing framework APIs, such as JUnit.
- Supporting libraries used by tests, such as data generators or mocking libraries.
- Other types and dependencies present on the test compile classpath.

Syntax errors, invalid imports, or missing dependencies can cause `compileTestJava` to fail before Gradle begins executing tests. That is a test compilation failure, not a failed assertion.

### 2.3. Test Resources

Files in `src/test/resources` are prepared for the test runtime. They can be JSON, XML, configuration files, sample data, templates, or files used for result comparison.

For example, a test reads `sample-order.json` from the classpath:

```java
try (var stream = getClass().getResourceAsStream("/sample-order.json")) {
    if (stream == null) {
        throw new IllegalStateException("Missing test resource");
    }
    // Read and verify sample data
}
```

If a resource is placed in the wrong folder, misnamed, or omitted from the test runtime classpath, the test can fail even though the Java code compiled successfully.

### 2.4. Compile and Runtime Dependencies

Gradle distinguishes dependencies needed when compiling tests from dependencies needed when executing tests. With the Java Plugin, common configurations include:

| Configuration | Purpose |
|---|---|
| `testImplementation` | Libraries test code needs for compilation and execution. |
| `testCompileOnly` | Libraries needed only to compile tests, not placed on the runtime classpath by this configuration. |
| `testRuntimeOnly` | Libraries needed when running tests, such as the test engine or framework runtime components. |

Example JUnit Jupiter configuration in Gradle Groovy DSL:

```groovy
dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.x.x'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.x.x'
}

tasks.named('test') {
    useJUnitPlatform()
}
```

Version numbers in the example are illustrative placeholders; real projects must choose compatible versions and may manage them via version catalogs or another centralized mechanism. `useJUnitPlatform()` tells Gradle to run tests through the JUnit Platform. If a project uses a different framework or engine, configuration must match that framework.

Missing libraries can cause errors at two different moments:

- Missing dependency on the compile classpath: tests fail to compile, typically failing at `compileTestJava`.
- Missing engine or required classes on the runtime classpath: tests may compile, yet fail to be discovered or fail to launch when the `test` task starts.

### 2.5. Test Discovery and Selection Configuration

The `test` task needs to know which framework to run, which classes are in scope, and how to launch the test process. Scope can be affected by:

- The test engine and framework configuration.
- Include/exclude rules or framework tags.
- Command-line filters, such as `--tests`.
- Task-specific configuration in build scripts.
- Conditions that disable or skip the task.

Example running a single test class:

```bash
./gradlew test --tests "com.example.PriceCalculatorTest"
```

On Windows, you can use the `gradlew.bat` wrapper:

```powershell
.\gradlew.bat test --tests "com.example.PriceCalculatorTest"
```

Filters help isolate failures and shorten the development loop. However, the result of a filtered run only reflects tests matching the filter; it does not prove the entire test suite passes.

### 2.6. Execution Environment

Tests execute within a concrete environment. Factors that can affect outcomes include:

- JDK version and JVM options.
- Operating system, architecture, locale, timezone, and default encoding.
- Environment variables, system properties, and working directory.
- Files, temporary directories, permissions, and network ports.
- Databases, message brokers, HTTP services, or external systems needed by integration tests.
- Leftover data from previous runs and shared state across tests.

A test that runs reliably on one developer's machine may fail in CI if the CI environment lacks a service, uses different settings, or omits required environment variables. For tests requiring external services, it must be clear who starts the service, where connection settings come from, and how data is created and cleaned up.

Environment inputs should be explicitly declared and controlled. Unit tests should generally avoid depending on the network or externally running services; integration tests may use real services or test environments, provided there are corresponding setup and teardown steps.

## 3. How Does Gradle Process Inputs?

When receiving a task request, Gradle configures the build to determine projects, plugins, tasks, and dependency relationships. Gradle then builds the task graph for the current request and executes the required tasks.

For testing, the general flow is:

1. Gradle configures tasks and related dependencies.
2. Main source code is compiled and main resources are prepared as needed.
3. Test source code is compiled; test resources are prepared.
4. The `test` task sets up the execution environment and test classpath.
5. The framework or test engine discovers tests within scope.
6. Tests are executed; Gradle receives events and outcomes from the test process.
7. Gradle writes results and generates reports as configured.
8. The outcome of `test` is propagated to dependent tasks such as `check` and `build`.

Gradle usually runs tests in separate worker processes to isolate test execution from the build orchestration process. Task configuration can adjust process forking, fork counts, and parallelism. If tests share files, ports, or mutable data, parallel execution can expose race conditions that sequential execution did not reveal.

### 3.1. Task Inputs and Up-to-Date Checking

Gradle tracks inputs and outputs declared by tasks. For tasks with properly described inputs and outputs, Gradle can determine whether a task needs to run again.

For example, when test source code, main source code, resources, or related dependencies change, the test task may need to re-run. If inputs are unchanged and outputs remain valid, Gradle can mark the task `UP-TO-DATE`. If the build cache is configured and a matching entry exists, Gradle can restore outputs from cache (`FROM-CACHE`).

This means a build run does not necessarily re-execute every test. Check task statuses to distinguish freshly executed tests from outputs reused from a prior run. To force re-running a task during investigation, use:

```bash
./gradlew test --rerun-tasks
```

This command forces the requested tasks to re-execute, though it will not fix tests that rely on external state or are flaky.

Gradle can only make accurate decisions within the scope of inputs/outputs declared by the build and understood by the tool. If a test reads a file outside the project, calls a remote service, or depends on hidden data not represented in task configuration, changes to that data may not be fully reflected in up-to-date/cache decisions. Therefore, tests should minimize hidden state and explicitly declare required environment conditions.

## 4. Outcomes of a Test Run

Outcomes need to be read at multiple levels. Do not look only at a single summary line at the end of the terminal output.

### 4.1. Individual Test Outcomes

Testing frameworks usually report a status for each test case:

| Status | Meaning |
|---|---|
| Passed | The test ran and all assertions succeeded. |
| Failed | The test ran, but an assertion or operation in the test threw an error. |
| Skipped/Disabled | The test was not executed due to framework conditions or configuration. |

Exact status names and display details depend on the framework. A skipped test is not equivalent to a passed test: it provides no evidence that the tested behavior works correctly.

### 4.2. Outcome of the `test` Task

Gradle summarizes execution results into a task outcome. Common task outcomes:

| Task Outcome | Interpretation |
|---|---|
| `SUCCESS` | The task executed and completed successfully. For `test`, no test failures caused the task to fail. |
| `FAILED` | The task failed, either because a test failed or due to an error during setup/execution. |
| `UP-TO-DATE` | Gradle determined existing outputs are still valid, so the task did not need to re-run. |
| `FROM-CACHE` | Gradle restored matching outputs from the build cache. |
| `NO-SOURCE` | The task had no matching sources to process. Investigate, as the project might have no tests yet or the source set may not be located/configured as expected. |
| `SKIPPED` | The task did not run due to conditions, configuration, or being excluded from the execution request. |

These statuses describe the task, not individual test cases. For instance, `UP-TO-DATE` does not mean tests just ran again; `SKIPPED` also cannot be interpreted as "all tests passed."

### 4.3. Test Reports

Under the default Java Plugin configuration, the `test` task typically generates two main outputs inside `build/`:

```text
build/
├── test-results/
│   └── test/                 # XML results and test execution data
└── reports/
    └── tests/
        └── test/
            └── index.html    # HTML report for viewing in a browser
```

Paths can change if the build script customizes the `Test` task or report destinations. The HTML report is convenient for reading summaries, drilling into individual classes/tests, and viewing stack traces. XML reports are suited for CI servers or automated result aggregation systems.

When a task fails, reports may still contain tests that ran prior to the failure. Open the report to check test counts, failed tests, skipped tests, and detailed causes. Do not assume that the absence of a report means all tests passed; the task might have stopped before reaching the execution or reporting stage.

### 4.4. Exit Code of the Build Command

When running Gradle from a terminal or CI, the process returns an exit code:

- Exit code `0`: the Gradle command completed successfully.
- Non-zero exit code: the command failed; inspect logs and reports to find the failing task.

If `test` fails, dependent tasks `check` and `build` normally fail as well. This prevents CI from treating a build as passing when mandatory tests fail.

However, exit code `0` only holds meaning within the scope of the tasks actually requested and executed. If someone excludes `test` from the task graph, configuration causes the task to be skipped, or a filter runs only a subset of tests, the build can succeed without verifying the full test suite. When evaluating CI, check the invoked command, task graph, `test` task status, and reports.

## 5. Running Tests at Different Scopes

The following commands illustrate how to select test scopes. Use the repository's Gradle Wrapper to keep Gradle versions consistent between developer machines and CI.

Run all tests in the current project:

```bash
./gradlew test
```

Run the aggregate verification task:

```bash
./gradlew check
```

Run `build`, including both assemble and check branches:

```bash
./gradlew build
```

Run tests of a specific Gradle subproject:

```bash
./gradlew :service-api:test
```

Run a specific test class or test method using Gradle's filter:

```bash
./gradlew test --tests "com.example.PriceCalculatorTest"
./gradlew test --tests "com.example.PriceCalculatorTest.calculatesTotal"
```

Increase log verbosity to observe tasks and execution details:

```bash
./gradlew test --info
```

Print stack traces when investigating errors:

```bash
./gradlew test --stacktrace
```

On Windows, replace `./gradlew` with `gradlew.bat` or `.\gradlew.bat` depending on your shell. Project, package, and test names in these examples are illustrative; replace them with actual names from your repository.

## 6. Diagnosing Failures by Stage

Not every failure encountered when running `test` is an assertion failure. Identify the last completed task and the first failing task.

| Symptom | Possible Failing Stage | What to Check |
|---|---|---|
| `compileJava` fails | Main source compilation | Java syntax, types, dependencies, and JDK. |
| `processResources` fails | Main resource preparation | Paths, read/write permissions, and resource processing configuration. |
| `compileTestJava` fails | Test code compilation | Imports, annotations, test APIs, test compile classpath, and JDK compatibility. |
| `processTestResources` fails or test reports missing file | Test resource preparation/reading | Filename, location under `src/test/resources`, classpath, and encoding. |
| No tests discovered | Test discovery | Test engine, `useJUnitPlatform()` configuration, include/exclude rules, class names, and filters. |
| Assertion fails | Test execution | Input values, expected results, application logic, and test data. |
| Service connection fails | Environment setup or integration test | Whether the service is running, host/port, credentials, environment variables, and readiness. |
| Fails only when running in parallel | Interaction between tests or shared resources | Files, ports, databases, mutable data, ordering, and cleanup. |
| Fails only on CI | Environment differences | JDK, OS, timezone, locale, secrets, services, and paths. |

A practical investigation routine can follow this order:

1. Read the first task marked `FAILED` in the log; determine whether the error occurred during compilation, preparation, or execution.
2. If the error occurred inside `test`, open the HTML report and locate the failing test case.
3. Read the assertion message and stack trace to pinpoint inputs, actual output, and where the failure happened.
4. Re-run just the relevant test with `--tests` to shorten the feedback loop.
5. If the failure is flaky, inspect shared state, data, timing, parallelism, and environment dependencies.
6. After fixing, re-run the relevant test and then run the scope required by the pipeline, such as `check` or `build`.

Do not alter an assertion just to make a test green before confirming business requirements and root cause. The test may be catching a real bug in source code or test data.

## 7. Ensuring Reliable Test Inputs

Test results are only valuable when inputs and execution conditions are understandable, controlled, and repeatable. Useful principles include:

- **Explicit data:** each test creates or loads the data it needs; avoid relying on leftover data from an earlier test.
- **Order independence:** tests must be able to run individually without requiring another test to run beforehand to set up state.
- **Resource cleanup:** close streams, connections, servers, and containers, and delete temporary files after use.
- **State isolation:** avoid sharing mutable static state; if a database or directory must be shared, use per-test naming and cleanup rules.
- **Time control:** do not assume tests always run in a fixed timezone or at a fixed instant; use a controllable clock when logic depends on time.
- **Minimize external dependencies:** use mocks or fakes for unit tests; reserve real connections for integration tests with explicit environment setup.
- **Document configuration:** document required JDK, environment variables, and services so teammates and CI can reproduce runs.
- **Distinguish pass from skip:** track disabled or excluded tests so missing coverage is not mistaken for a passing result.

When increasing worker counts or enabling parallel execution, re-verify isolation. A test that passes in isolation but fails alongside other tests usually signals shared resources or state.

## 8. End-to-End Example of Reading a Run

Suppose a project has `PriceCalculator` and `PriceCalculatorTest`. A developer runs:

```bash
./gradlew test
```

Gradle parses the request, builds the task graph, and checks inputs for related tasks. If needed, Gradle compiles main code, prepares main resources, compiles tests, and prepares test resources. Then the `test` task launches the configured test engine.

Suppose the test passes `unitPrice = 200`, `quantity = 3` and expects a total of `600`. There are three typical scenarios:

**Case A — Test passes:** the method returns `600`, and the assertion succeeds. The `test` task completes successfully, and the report records the test as passed.

**Case B — Test fails:** the method returns `500`, while the assertion expects `600`. The test executed, but the assertion failed; Gradle marks the `test` task `FAILED`, the report logs expected/actual values, and the build returns a non-zero exit code.

**Case C — Test does not run:** the task finds no matching tests, is skipped, or Gradle determines outputs are up-to-date. In this situation, you cannot conclude that the test just ran and passed. Inspect the task outcome, filters, configuration, and reports to understand why.

These three scenarios show why you must read test case outcomes, task statuses, and the overall Gradle command result together.

## 9. Checklist for Reading Results Locally or on CI

Before concluding that a build has been tested successfully, verify:

- [ ] The invoked Gradle command includes `test`, `check`, or `build` as required by the pipeline.
- [ ] The right project/subproject and test filters were selected.
- [ ] Test source code compiled and the test engine was loaded.
- [ ] The `test` task ran, or an `UP-TO-DATE`/`FROM-CACHE` status has a valid reason.
- [ ] There are no failed tests; the count of skipped/disabled tests is understood.
- [ ] XML/HTML reports are accessible and reflect the run under review.
- [ ] Required services, environment variables, and configurations are present in CI.
- [ ] The Gradle command's exit code is used by CI to determine pass/fail.

Testing in the build chain is a verification step with concrete inputs, scope, and outputs. Inputs determine which tests can compile and run; the task graph determines what work gets executed; reports together with task statuses tell you what was actually verified. Reading all three parts helps distinguish a build that genuinely executed and passed tests from a build that merely finished because test tasks were outside the execution scope.
