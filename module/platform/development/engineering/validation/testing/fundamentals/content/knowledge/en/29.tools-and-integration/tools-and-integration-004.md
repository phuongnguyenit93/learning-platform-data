# Test Discovery and the Risk of Green Builds Running Zero Tests

## Learning Objectives

A CI pipeline can finish with a `BUILD SUCCESSFUL` message even when zero test cases were actually executed. This happens when the test task is absent from the task graph, the source set is empty, filters exclude every test, the framework cannot find a matching engine, or all tests are marked disabled/skipped. Looking solely at the green pipeline indicator can mislead the team into believing the build was verified.

Test discovery is the process by which the build tool and test framework locate classes, methods, or test definitions eligible for execution. With Gradle, discovery depends on source sets, compiled class directories, classpaths, `Test` task configuration, filters, and test frameworks/engines.

This lesson focuses on Gradle and JVM frameworks, particularly JUnit Platform/JUnit Jupiter. The concepts also help learners diagnose other automated testing pipelines.

After this lesson, learners will be able to:

- Describe the flow from test sources to compiled test classes, discovery, execution, and reporting.
- Distinguish naming conventions, annotations, framework adapters, test engines, and launchers/providers.
- Inspect source sets, `testClassesDirs`, classpaths, and custom test tasks.
- Distinguish class-file filters from test-name or method-name filters.
- Explain `NO-SOURCE`, `SKIPPED`, `UP-TO-DATE`, `FROM-CACHE`, disabled tests, and skipped test cases.
- Configure mechanisms to fail when no tests are found or filters match nothing.
- Add CI gates to catch cases where no tests actually executed.
- Read XML/HTML evidence and resolve common causes of undiscovered tests.

## 1. Where Does Test Discovery Sit in the Build Process?

Test discovery does not start at an isolated `@Test` annotation. Gradle must first know which task to run, where test classes reside, and which frameworks sit on the runtime classpath.

General flow:

~~~text
Source files
    |
    v
Source set + compile task
    |
    v
Compiled test classes + resources
    |
    v
Gradle Test task
    |  testClassesDirs
    |  classpath
    |  include/exclude/filter
    v
Framework adapter / launcher
    |
    v
Test engine discovers tests
    |
    v
Execute tests
    |
    v
Results + XML/HTML reports
    |
    v
CI evaluates evidence and build result
~~~

This breaks down into six questions:

1. **Is the task included in the task graph?** If the pipeline only runs `assemble`, the `test` task may not run.
2. **Are test sources compiled?** Files in the wrong directory or an undeclared source set can yield zero test classes.
3. **Does the task scan the right directory?** `testClassesDirs` must point to the corresponding source set's output.
4. **Do filters retain the target classes/tests?** `include`, `exclude`, `filter`, and `--tests` can narrow the scope down to nothing.
5. **Are the framework and engine compatible?** Valid annotations without an engine or with the wrong framework configured on the task can still yield zero discovered tests.
6. **Do tests actually execute?** Tests that are discovered yet disabled, skipped, or restored from cache do not represent a fresh execution.

`BUILD SUCCESSFUL` merely states that the tasks in that build caused no errors under the current settings. To conclude tests ran, you must inspect task outcomes and test results.

## 2. Source Sets and Where Gradle Looks for Tests

### 2.1. Default Source Sets

When the Java plugin is applied, Gradle creates `main` and `test` source sets along with compile and `test` tasks. Typical layout:

~~~text
src/
  main/
    java/
    resources/
  test/
    java/
    resources/
~~~

With the Kotlin/JVM plugin, tests typically live in `src/test/kotlin`; the plugin configures corresponding compile tasks and classpaths as well. Groovy projects can use `src/test/groovy` when the appropriate plugin is applied.

Key dependency configurations for the `test` source set:

- `testImplementation`: APIs/frameworks needed when compiling tests.
- `testCompileOnly`: dependencies needed only at compile time.
- `testRuntimeOnly`: engines, launchers, or dependencies needed only when running tests.
- `testRuntimeClasspath`: the resolved set of dependencies used by the `test` task at execution time.

A test file can exist on disk without belonging to any source set's source directory. In that case, Gradle never compiles it and produces no `.class` file for discovery.

### 2.2. What Inputs Does a `Test` Task Receive?

A `Test`-type task relies on two core inputs:

- `testClassesDirs`: directories containing compiled test classes.
- `classpath`: production classes and libraries needed to run tests.

The Java plugin automatically wires the `test` task to the `test` source set's output. When creating a custom `Test` task, the build script author must configure both inputs explicitly. Naming a task `integrationTest` does not tell Gradle on its own which classes to run.

### 2.3. Custom Source Sets

Example of a project separating integration tests from unit tests:

~~~text
src/
  main/java/
  test/java/                 # unit tests
  integrationTest/java/      # integration tests
~~~

A custom source set creates its own dependency configurations and compile tasks. The matching test task must use that source set's outputs and runtime classpath. Merely creating the `src/integrationTest/java` directory without declaring the source set means Gradle may never compile files inside it.

## 3. Naming, Annotations, and Recognition Rules

Class names, annotations, and frameworks all affect discovery, and each framework applies different rules.

### 3.1. Naming Conventions

Names like `PaymentServiceTest`, `OrderRepositoryTests`, or `TestAccountPolicy` signal test classes to readers and usually match build-tool defaults. However, a proper class name does not guarantee discovery:

- The class may not be in the output directory scanned by the task.
- `include` or `exclude` rules may drop the class.
- The framework adapter may not match the annotations used.
- The needed engine may be missing from the runtime classpath.
- The class may be `abstract` or contain only helpers with no framework-recognized tests.

Conversely, not every framework mandates a single naming suffix. Determine the exact rules of your Gradle task and framework rather than renaming classes by guesswork.

### 3.2. Annotations Must Come from the Right Library

Example with JUnit Jupiter:

~~~kotlin
import org.junit.jupiter.api.Test
import org.junit.jupiter.api.Assertions.assertEquals

class PaymentServiceTest {
    @Test
    fun sameIdempotencyKeyDoesNotCreateSecondCharge() {
        val first = service.pay(request, "request-123")
        val retry = service.pay(request, "request-123")

        assertEquals(first.transactionId, retry.transactionId)
    }
}
~~~

`org.junit.jupiter.api.Test` is the JUnit Jupiter annotation. It differs from JUnit 4's `org.junit.Test` and TestNG's `org.testng.annotations.Test`. A wrong import can prevent the expected engine from recognizing a test even when the method looks like one.

Common annotations:

| Framework | Example annotations | Gradle adapter/config |
| --- | --- | --- |
| JUnit 4 | `org.junit.Test` | `useJUnit()` or run via JUnit Vintage Engine |
| JUnit Jupiter | `org.junit.jupiter.api.Test`, `@ParameterizedTest`, `@Nested` | `useJUnitPlatform()` |
| TestNG | `org.testng.annotations.Test` | `useTestNG()` |

For JUnit 3/4, Gradle uses detection rules such as extending `TestCase`/`GroovyTestCase`, `@RunWith`, or `@Test` methods. For TestNG, `@Test`-annotated methods serve as detection signals. For JUnit Platform, Gradle applies `include`/`exclude` to filter classes; the respective engine handles test discovery inside those classes. The `scanForTestClasses` property does not control JUnit Platform discovery.

### 3.3. Test Classes and Methods Must Be Eligible

Common reasons a test goes unrecognized:

- The annotation is imported from a different framework.
- The method lacks the required annotation, or the annotation sits on a helper method.
- The class is `abstract` or merely a shared base class.
- Test sources failed to compile due to compile errors, source directories, or dependencies.
- Tests were excluded by filters.
- The framework does not support the test declaration style being used.

JUnit Jupiter supports regular tests, parameterized tests, nested tests, and dynamic tests via their respective annotations/APIs. Those tests still require the Jupiter engine on the runtime classpath. Do not assume naming a method starting with `test` will make Jupiter execute it.

## 4. Framework Adapters, Engines, and Launchers/Providers

A test framework needs a compatible execution component in Gradle. Common JVM ecosystem concepts include:

- **Gradle Test adapter:** configuration specifying whether the task uses JUnit 4, JUnit Platform, or TestNG.
- **Launcher:** component orchestrating discovery and execution on JUnit Platform.
- **Test engine:** plugin performing discovery and execution for a framework, such as Jupiter Engine or Vintage Engine.
- **Provider/framework runtime:** runtime library matching the framework. The term “provider” appears in some tools/build ecosystems; in Gradle, verify the exact adapter and runtime dependencies required by the task.

### 4.1. JUnit Platform Does Not Automatically Bundle Every Engine

JUnit 5 is a modular platform:

- **JUnit Platform** provides the launching foundation.
- **JUnit Jupiter** provides the test-authoring model and Jupiter Engine.
- **JUnit Vintage** provides an engine to run JUnit 3/4 tests on JUnit Platform.

`useJUnitPlatform()` selects the testing platform; it does not automatically add every engine to the classpath. If a project includes only the API without an engine, tests may fail to be discovered or execution may fail reporting a missing engine.

Example:

~~~kotlin
dependencies {
    testImplementation(platform("org.junit:junit-bom:<junit-version>"))
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.named<Test>("test") {
    useJUnitPlatform()
}
~~~

`junit-jupiter` is an aggregate dependency covering both Jupiter API and engine. The launcher is declared at runtime per current Gradle guidance. Using the BOM keeps JUnit module versions aligned.

To run JUnit 3/4 tests on JUnit Platform, add Vintage Engine and the corresponding JUnit library:

~~~kotlin
dependencies {
    testCompileOnly("junit:junit:<junit4-version>")
    testRuntimeOnly("org.junit.vintage:junit-vintage-engine")
}
~~~

If a project runs JUnit 4 directly, configure the task with `useJUnit()` and declare JUnit 4 on the test classpath; there is no need to switch to JUnit Platform merely to make tests discoverable.

### 4.2. TestNG

For TestNG, add the TestNG dependency and configure:

~~~kotlin
dependencies {
    testImplementation("org.testng:testng:<testng-version>")
}

tasks.named<Test>("test") {
    useTestNG()
}
~~~

Do not configure `useJUnitPlatform()` and expect a TestNG engine to run automatically if no compatible engine exists at runtime. Align the task configuration with your actual runtime dependencies.

### 4.3. Checking the Runtime Classpath

When test sources compile yet fail to discover or run, inspect dependencies on the runtime classpath:

~~~bash
./gradlew dependencies --configuration testRuntimeClasspath
~~~

Cross-check APIs, engines, launchers, and versions. For JUnit Platform, check which engines are present and which are included/excluded inside `useJUnitPlatform { ... }`. An `includeEngines("junit-vintage")` setting excludes the Jupiter Engine from that task's scope.

## 5. Filters: Source Sets, Class Files, and Test Names

Gradle has several filtering layers. Confusing these layers is a common reason tests disappear.

### 5.1. Class File Include/Exclude

`include` and `exclude` on a `Test` task apply to scanned class files:

~~~kotlin
tasks.named<Test>("test") {
    include("**/*Test.class")
    exclude("**/*SlowTest.class")
}
~~~

These are path patterns for class files in the output directory, not method name patterns. If a test class is named `PaymentSpec` yet only `**/*Test.class` is included, that class can be filtered out before the engine ever sees it.

### 5.2. Test Filters by Class or Method Name

`filter` operates on test names reported back to Gradle by the framework:

~~~kotlin
tasks.named<Test>("test") {
    filter {
        includeTestsMatching("com.acme.payment.*")
        includeTestsMatching(
            "com.acme.order.OrderServiceTest.rejectsDuplicatePayment"
        )
        isFailOnNoMatchingTests = true
    }
}
~~~

Filters can also be passed on the command line:

~~~bash
./gradlew test --tests "com.acme.payment.*"
./gradlew test --tests "com.acme.order.OrderServiceTest.rejectsDuplicatePayment"
~~~

The `--tests` pattern can specify classes or methods and supports `*` wildcards. Filters declared in the build script still remain active when running from the command line. Consequently, a valid `--tests` argument can still select nothing if an `include`/`exclude` rule already dropped the class.

### 5.3. Distinguishing Filtering Layers

| Mechanism | Target filtered | Example | Risk |
| --- | --- | --- | --- |
| Source set | Source files compiled | `src/test/java` | Files in wrong directory never produce classes |
| `testClassesDirs` | Class directories scanned by task | `build/classes/java/test` | Task points to wrong output directory |
| `include`/`exclude` | Class files by path | `**/*Test.class` | Class excluded before discovery |
| Engine include/exclude | Framework engine | `includeEngines("junit-vintage")` | Engine owning the tests is excluded |
| `filter`/`--tests` | Reported class/method/test names | `--tests "PaymentTest.*"` | Pattern does not match |

When tests are missing, inspect layers from the outside in. Never change annotations before confirming the source set and task are scanning the right directory.

## 6. Discovered Tests That Do Not Execute

Not finding tests and finding tests that get skipped are two distinct states.

### 6.1. Disabled or Ignored Tests

JUnit Jupiter has `@Disabled`; JUnit 4 has `@Ignore`; TestNG supports `@Test(enabled = false)` and corresponding ignore mechanisms. Example:

~~~kotlin
import org.junit.jupiter.api.Disabled
import org.junit.jupiter.api.Test

class PaymentGatewayTest {
    @Disabled("Waiting for provider sandbox to be available")
    @Test
    fun retriesAfterProviderTimeout() {
        // This test is discovered but not executed.
    }
}
~~~

The test is declared, yet the framework does not execute that method. Reports typically record it as `skipped`. If every test is disabled, the task may report zero failures and a green pipeline even though no assertions ran.

### 6.2. Assumptions and Runtime Conditions

A test can be aborted/skipped when an assumption fails, such as when the environment lacks a feature or data precondition. This differs from an assertion failure. Assumptions are useful when a test only makes sense under defined conditions, but they must not be used to hide a CI setup missing required dependencies or services.

### 6.3. Skipped Tasks

A `Test` task can be skipped due to:

- `enabled = false`.
- `onlyIf { ... }` returning `false`.
- Command-line exclusion via `-x test` or `--exclude-task test`.
- A pipeline calling only tasks that do not depend on `test`, such as `assemble`.
- A custom task not wired into `check`.
- CI conditions or properties inadvertently turning tests off.

This is a task-level status, not an individual test-case status.

## 7. Reading Gradle Task Statuses Accurately

| Status | Meaning | Did new tests execute in this build? |
| --- | --- | --- |
| `SUCCESS` | Task ran and finished with no errors per current config | Possibly; check reports and test counts |
| `FAILED` | Task or tests failed | Possibly ran; check reports to see which tests |
| `NO-SOURCE` | No matching input sources; task skipped | No |
| `SKIPPED` | Task skipped due to condition, disabled state, or exclusion | No |
| `UP-TO-DATE` | Inputs/outputs unchanged; Gradle reused existing outputs | Did not re-run this time |
| `FROM-CACHE` | Outputs restored from build cache | Did not re-run this time |

`UP-TO-DATE` and `FROM-CACHE` are not necessarily errors. They indicate Gradle reused previously computed results. However, if pipeline policy requires fresh test execution on the current runner, clearly distinguish cached results from new executions.

In addition to task status, reports record per-test-case statuses:

- **Passed:** test executed and assertions succeeded.
- **Failed:** test executed, yet an assertion or test execution failed.
- **Skipped:** test skipped by the framework, e.g., `@Disabled`.
- **Aborted:** test halted due to an assumption or abort condition; exact representation depends on framework/reporter.

A `SUCCESS` task can still contain `SKIPPED` test cases. Checking task outcomes alone is therefore insufficient.

## 8. Why Can a Build Be Green with Zero Tests?

Primary causes:

| Cause | What happens | Clues to check |
| --- | --- | --- |
| No test sources | `test` task becomes `NO-SOURCE` | Source directories, task logs, and compiled files |
| Wrong source set | Test files never compile into task outputs | `sourceSets`, `compileTestJava`, `compileTestKotlin` |
| Task not invoked | `test` task missing from task graph | CI commands, `check`, task dependencies |
| Custom task misconfigured | `testClassesDirs` or `classpath` empty/wrong | Build script of custom task |
| Filters drop all classes | No matching classes remain | `include`, `exclude`, `--tests` |
| Wrong framework/annotations | Engine fails to recognize tests | Annotation imports, `useJUnitPlatform`, `useJUnit`, `useTestNG` |
| Missing engine/launcher | Runtime lacks discovery components | `testRuntimeClasspath` |
| Tests disabled | Tests discovered yet not executed | `@Disabled`, `@Ignore`, `enabled = false` |
| Task disabled or excluded | Task does not run | `enabled`, `onlyIf`, `-x`, CI conditions |
| Cached results reused | Gradle skips executing fresh tests | `UP-TO-DATE`, `FROM-CACHE` |

Before Gradle 9.0, some configurations allowed test tasks to complete without discovering any tests and without automatically failing. Gradle 9.0 added failure behavior when test sources exist yet zero tests are discovered. Even so, `NO-SOURCE`, uninvoked tasks, disabled tasks, or suites where all tests are disabled still require explicit checks.

## 9. Configuring Fail-on-No-Tests

### 9.1. `failOnNoDiscoveredTests`

Starting in Gradle 9.0, `AbstractTestTask` exposes the `failOnNoDiscoveredTests` property. It defaults to `true`: the task fails if test sources exist yet no tests are discovered during execution.

This guardrail catches situations where:

- Test sources compiled, yet annotations do not match.
- The framework or engine is misconfigured.
- Classes were all filtered out during discovery.
- The test framework did not recognize test definitions as expected.

This property does not turn an empty source set into an error. When there are no source inputs, the task can become `NO-SOURCE` and never enter discovery.

### 9.2. `failOnNoMatchingTests`

`failOnNoMatchingTests` applies when a test filter is configured yet matches no tests. It protects selective runs like `--tests "com.acme.payment.*"` from false greens when package/class names change or patterns contain typos.

Configure this property explicitly on tasks and filters even when your Gradle version uses a sensible default, so the project's intent stays clear in reviews.

### 9.3. These Two Properties Do Not Replace an Execution Gate

| Scenario | `failOnNoDiscoveredTests` | `failOnNoMatchingTests` |
| --- | --- | --- |
| Test sources exist, engine discovers no tests | Effective | Not necessarily |
| Filter configured yet matches no tests | When filters exist, filter behavior is governed by `failOnNoMatchingTests` | Effective |
| No source files (`NO-SOURCE`) | Does not catch this case | No |
| Task absent from task graph | No | No |
| Task has `enabled=false` or `onlyIf=false` | No | No |
| Tests discovered, all disabled/skipped | Not guaranteed to fail | No |
| Task outputs restored from cache | No fresh discovery in this run | No |

Therefore, CI needs post-conditions inspecting both task outcomes and test reports.

## 10. Sample Gradle Configuration for JUnit Jupiter

The following example uses Kotlin DSL and targets Gradle 9.0 or later:

~~~kotlin
import org.gradle.api.tasks.testing.Test

plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    testImplementation(platform("org.junit:junit-bom:<junit-version>"))
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()

    // Gradle 9.0+: fail if test sources exist yet discovery finds no tests.
    failOnNoDiscoveredTests.set(true)

    // Fail if configured filters select no tests.
    filter {
        isFailOnNoMatchingTests = true
    }
}
~~~

Replace `<junit-version>` with the JUnit version managed via your project's version catalog or BOM. Avoid copying an old version across individual dependencies where API, engine, and launcher could drift out of sync.

On Gradle versions below 9.0, omit `failOnNoDiscoveredTests` if the API is unsupported. Keep `failOnNoMatchingTests` and add a CI report-checking gate to catch zero-test builds.

### 10.1. Example Test and Disabled Test

~~~kotlin
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Disabled
import org.junit.jupiter.api.Test

class OrderPolicyTest {
    @Test
    fun acceptsOrderWithinLimit() {
        val result = policy.evaluate(orderWithinLimit)
        assertEquals(Decision.ACCEPT, result)
    }

    @Disabled("Partner system fixture not ready yet")
    @Test
    fun rejectsPartnerResponseWithInvalidSignature() {
        // This test is discovered but not executed.
    }
}
~~~

If the first test runs and passes while the second is disabled, the report must show one passed and one skipped. If every test is disabled, a guard checking only whether tests were discovered is still insufficient to guarantee assertions ran.

### 10.2. Example Integration Test Source Set and Task

A separate source set must be wired to its corresponding task and the lifecycle verification task:

~~~kotlin
import org.gradle.api.tasks.testing.Test

val integrationTest by sourceSets.creating {
    compileClasspath += sourceSets.main.get().output
    runtimeClasspath += sourceSets.main.get().output
}

configurations[integrationTest.implementationConfigurationName]
    .extendsFrom(configurations["testImplementation"])
configurations[integrationTest.runtimeOnlyConfigurationName]
    .extendsFrom(configurations["testRuntimeOnly"])

val integrationTestTask = tasks.register<Test>("integrationTest") {
    description = "Runs integration tests."
    group = "verification"
    testClassesDirs = integrationTest.output.classesDirs
    classpath = integrationTest.runtimeClasspath
    useJUnitPlatform()
    failOnNoDiscoveredTests.set(true)
    filter {
        isFailOnNoMatchingTests = true
    }
    shouldRunAfter(tasks.named("test"))
}

tasks.named("check") {
    dependsOn(integrationTestTask)
}
~~~

Key points to note:

- The source set creates separate dependency configurations and outputs.
- The task must use `integrationTest.output.classesDirs` and `integrationTest.runtimeClasspath`.
- `shouldRunAfter` only orders tasks if both appear in the graph; it does not add tasks to the graph.
- `check.dependsOn(integrationTestTask)` is what ensures integration tests run when the pipeline invokes `check`.
- If manual source-set splitting is unnecessary, consider the JVM Test Suite plugin to model suites and targets following Gradle conventions.

## 11. What Evidence Must CI Verify?

CI should not inspect only the final `BUILD SUCCESSFUL` line. A reliable gate must confirm the task was requested, the task outcome is valid, and reports show executed tests.

### 11.1. Run the Right Lifecycle Task

With the Java plugin, `check` depends on `test`, and `build` depends on `check`. Pipelines should invoke verification tasks such as:

~~~bash
./gradlew clean check --console=plain
~~~

To force fresh execution on the current runner instead of reusing prior outputs, apply a rerun policy:

~~~bash
./gradlew clean check --no-build-cache --rerun-tasks --console=plain
~~~

This option is slower; enable it only when CI policy requires proof of fresh execution. `UP-TO-DATE` or `FROM-CACHE` can be valid in latency-optimized pipelines if the organization accepts prior results for identical inputs.

Do not use `assemble` as the sole gate when testing is required. Wire custom tasks into `check` or invoke them directly in the pipeline.

### 11.2. Check Task Outcomes

For every required suite, CI or reviewers need to know:

- Did the task appear in logs/the task graph?
- Was the task `NO-SOURCE` or `SKIPPED`?
- Was the task `UP-TO-DATE`/`FROM-CACHE`, and does policy permit reused results?
- Did the task finish with 0 tests?
- Were tests disabled/skipped en masse?

If a mandatory suite reports `NO-SOURCE`, the pipeline should fail or require explicit justification. Never treat `NO-SOURCE` as automatic success for a mandatory suite.

### 11.3. Inspect JUnit XML and HTML Reports

Gradle typically generates:

- XML: `build/test-results/test/`.
- HTML: `build/reports/tests/test/index.html`.

Custom tasks get dedicated directories named after the task, e.g., `build/test-results/integrationTest/` and `build/reports/tests/integrationTest/`.

JUnit XML commonly includes attributes such as `tests`, `failures`, `errors`, and `skipped`. CI can aggregate suite reports and enforce:

1. Reports exist for every mandatory suite.
2. Total discovered tests exceed 0.
3. Executed tests were not all skipped/disabled.
4. `failures` and `errors` equal 0 for the pipeline to pass.
5. Reports are archived even when the build fails to aid investigation.

An illustrative check:

\[
\text{Executed count} = \text{tests} - \text{skipped}
\]

If a suite has `tests = 12`, `skipped = 12`, and `failures = 0`, the pipeline must not conclude 12 tests passed. Under this reporting formula, the executed count is 0.

XML schemas can vary by framework and reporter. Inspect actual generated reports before writing a parser; avoid double-counting parent and nested child suites if the XML nests suites.

### 11.4. Archive Evidence Even When CI Fails

GitHub Actions example:

~~~yaml
steps:
  - name: Run verification
    run: ./gradlew clean check --console=plain

  - name: Upload test evidence
    if: always()
    uses: actions/upload-artifact@v4
    with:
      name: test-evidence
      path: |
        **/build/test-results/**/*.xml
        **/build/reports/tests/**
      if-no-files-found: warn
~~~

In production pipelines, add a post-check validating test counts per mandatory suite. `if: always()` retains XML/HTML when tests fail or builds abort early. If reports are missing, CI should identify which suite lacked evidence instead of silently passing.

### 11.5. Evidence to Record on Every Run

- Commit SHA and build identifier.
- Gradle wrapper, JDK, and test framework versions.
- Invoked tasks, task outcomes, and applied filters.
- Test runtime classpath or engine details needed for diagnostics.
- Total passed, failed, skipped, and aborted counts where supported.
- Relevant XML/HTML reports and logs.
- Environment, service dependencies, and test data versions.

This information helps distinguish product defects from discovery errors or pipeline misconfigurations.

## 12. Diagnostic Workflow When Builds Are Green Yet Show No Tests

Work from broadest scope to narrowest:

### Step 1: Confirm the Task Was Invoked

Read the CI command and Gradle log. If `:project:test` or the expected suite task is absent, check whether the pipeline calls `check`, whether custom tasks are wired to `check`, and whether `-x` or skip conditions are active.

### Step 2: Confirm Sources Were Compiled

Inspect file paths, source sets, and compile tasks. If `compileTestJava`/`compileTestKotlin` reports `NO-SOURCE`, find why files do not belong to the source set. Do not start by changing annotations.

### Step 3: Confirm Outputs and Classpath

Inspect `testClassesDirs`, `classpath`, and `testRuntimeClasspath`. For custom `Test` tasks, compare output directories against the intended source set.

### Step 4: Confirm Filters

Temporarily remove method-name filters, inspect `include`/`exclude`, `--tests`, engine includes/excludes, and `scanForTestClasses` if using a framework that supports it. Then re-apply filters one by one.

### Step 5: Confirm Framework and Engine

Match annotation imports against `useJUnit()`, `useJUnitPlatform()`, or `useTestNG()`. Verify runtime dependencies contain the matching engine/launcher and check for version conflicts.

### Step 6: Read Reports

Determine whether tests were undiscovered, disabled, aborted, or the task did not run. Inspect XML and HTML reports rather than relying solely on console summaries.

### Step 7: Check Caching and CI Conditions

If tasks are `UP-TO-DATE` or `FROM-CACHE`, verify whether policy permits reusing prior results. Check environment variables, properties, `onlyIf`, task exclusions, and job conditions.

## 13. Common Errors and Remedies

| Symptom | Possible cause | Remedy |
| --- | --- | --- |
| `test` is `NO-SOURCE` | Empty source set or files in wrong directory | Inspect source directories and plugins |
| `test` task does not appear | Pipeline runs `assemble` or task not wired into graph | Run `check`; wire custom tasks to `check` |
| Classes compile yet fail discovery | Wrong annotations, missing engine, or filter drops class | Check imports, runtime classpath, and filters |
| JUnit Jupiter tests do not run | Using `useJUnit()` or missing Jupiter Engine | Select `useJUnitPlatform()` and add Jupiter dependency |
| JUnit 4 tests do not run on Platform | Missing Vintage Engine | Add `junit-vintage-engine` or use JUnit 4 adapter directly |
| TestNG tests do not run | Task uses wrong framework or lacks TestNG runtime | Configure `useTestNG()` and dependency |
| Full run works yet `--tests` returns nothing | Wrong pattern or another filter excludes class | Use full class name, check build script filters |
| Only skipped tests appear | `@Disabled`, `@Ignore`, assumptions, or environment conditions | Inspect XML, review skip reasons and suite requirements |
| Gradle 8 build green with zero tests | No default discovery guard equivalent to Gradle 9 | Add CI post-condition on XML |
| Gradle 9 still hits `NO-SOURCE` | No source inputs so task skips discovery | Require sources/reports/test counts per suite in CI |
| Integration tests skip during `check` | Only `shouldRunAfter` declared, no dependency | Use `check.dependsOn(integrationTestTask)` |
| Task `UP-TO-DATE` | Inputs/outputs unchanged | Accept cache or force fresh run per policy |
| Test compile fails yet pipeline green | Compile/test task outside invoked lifecycle or failure masked | Invoke `check`, check `ignoreFailures` and job conditions |

## 14. Mistakes to Avoid

1. **Equating `BUILD SUCCESSFUL` with executed tests.** Always verify task outcomes and reports.
2. **Looking only at discovered test counts.** Tests discovered yet all disabled produce zero execution evidence.
3. **Enabling only `failOnNoDiscoveredTests`.** This guard does not catch `NO-SOURCE`, uninvoked tasks, or disabled tasks.
4. **Confusing `include` with `--tests`.** One filters class files; the other filters test names reported by the framework.
5. **Assuming `useJUnitPlatform()` adds engines automatically.** Matching runtime dependencies are still required.
6. **Putting tests in arbitrary folders without declaring source sets.** File presence does not mean Gradle will compile them.
7. **Using only `shouldRunAfter` to wire tasks.** It creates no task-graph dependency.
8. **Disabling tests via properties without visibility.** Skip conditions require reasons, owners, and expiration dates.
9. **Treating `UP-TO-DATE` as tests just ran.** It is a reused result, not a fresh execution.
10. **Dropping reports when pipelines fail.** Losing evidence makes investigation harder.
11. **Counting disabled tests as passed.** Distinguish total, skipped, and actually executed tests.
12. **Using overly broad or narrow filters without guards.** Package/class renames can leave pipelines selecting zero tests.

## 15. Test Discovery Configuration Review Checklist

- [ ] CI invokes `check` or mandatory verification tasks.
- [ ] `test` task appears in the task graph.
- [ ] Source sets contain the expected test directories.
- [ ] Compile tasks emit test classes in expected output directories.
- [ ] `testClassesDirs` and `classpath` match the source set.
- [ ] Annotation imports match the framework.
- [ ] Adapters, engines, and launchers/providers are on the runtime classpath.
- [ ] `include`/`exclude`, engine filters, and `--tests` do not filter out all tests.
- [ ] `failOnNoDiscoveredTests` is enabled on Gradle 9.0+.
- [ ] `failOnNoMatchingTests` is enabled for filters.
- [ ] Mandatory suites are never `NO-SOURCE` or `SKIPPED` without justification.
- [ ] Reports show executed tests and not all are skipped.
- [ ] XML/HTML reports are archived even when CI fails.
- [ ] Cache policies distinguish reused results from fresh runs.

## 16. Practice Exercise

A Kotlin/JVM project on Gradle 9.1 has this configuration:

~~~kotlin
dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter-api:<version>")
}

tasks.named<Test>("test") {
    useJUnit()
    filter {
        includeTestsMatching("com.acme.payment.*")
    }
}
~~~

Test files live in `src/test/kotlin/com/acme/payment/PaymentServiceTest.kt` and use `org.junit.jupiter.api.Test`. CI runs `./gradlew assemble`. The pipeline turns green, yet `build/test-results/test/` does not exist.

Answer the following:

1. Identify at least four reasons tests were not executed.
2. Fix the dependencies and framework adapter for JUnit Jupiter.
3. Update the CI command to execute tests via a lifecycle task.
4. Add `fail-on-no-discovered-tests` and `fail-on-no-matching-tests` guards for Gradle 9.1.
5. State two additional CI checks needed to prevent green builds when suites are empty or all tests are disabled.

<details>
<summary>Suggested Solution</summary>

Causes:

- CI only runs `assemble`, not `check`, so the `test` task is not necessarily in the task graph.
- The task calls `useJUnit()` while sources use JUnit Jupiter annotations.
- Dependencies declare only the Jupiter API, missing the engine and launcher per current Gradle guidance.
- Filters may not match package/class names or other filters may drop them.
- If source sets/tasks do not pick up `src/test/kotlin`, test files are never compiled.

Example fix:

~~~kotlin
dependencies {
    testImplementation(platform("org.junit:junit-bom:<junit-version>"))
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
    failOnNoDiscoveredTests.set(true)
    filter {
        isFailOnNoMatchingTests = true
    }
}
~~~

CI command:

~~~bash
./gradlew clean check --console=plain
~~~

CI must verify that the `test` task actually executed or that cached results comply with policy; mandatory suites must produce XML reports; total discovered tests must exceed 0; and tests must not all be skipped. Archive XML/HTML for review as well. Because `failOnNoDiscoveredTests` does not catch `NO-SOURCE` or uninvoked tasks, CI post-checks remain necessary.

</details>

## Conclusion

Test discovery is a connected chain spanning the task graph, source sets, compiled outputs, classpaths, filters, framework adapters, and engines. Break even one link and Gradle may miss tests or omit the task from the build. Even when tests are discovered, `disabled`/`skipped`, `NO-SOURCE`, `SKIPPED`, `UP-TO-DATE`, and `FROM-CACHE` all mean different things.

To prevent false green builds, configure the right framework and runtime engine, wire every mandatory suite into `check`, enable `failOnNoDiscoveredTests` on Gradle 9.0+ and `failOnNoMatchingTests` when using filters. Afterward, CI must verify reports exist, tests executed, and evidence is preserved even upon failure. Only by understanding both task outcomes and counts of passed, failed, and skipped tests can a team conclude a pipeline truly verified the software.

## References

- [Gradle User Manual: Testing in Java & JVM projects](https://docs.gradle.org/current/userguide/java_testing.html) — test detection, source sets, frameworks, filters, reports, and troubleshooting.
- [Gradle DSL: Test](https://docs.gradle.org/current/dsl/org.gradle.api.tasks.testing.Test.html) — `Test` task, `failOnNoDiscoveredTests`, framework adapters, and class directories.
- [Gradle User Manual: Upgrading to Gradle 9.0](https://docs.gradle.org/current/userguide/upgrading_major_version_9.html) — behavior change when test sources exist yet no tests are discovered.
- [Gradle User Manual: Java Plugin](https://docs.gradle.org/current/userguide/java_plugin.html) — source sets and tasks created by the Java plugin.
