# Distinguishing Test Code Compilation, Test Discovery, and Test Execution

In Maven and Gradle, a test command typically performs several sequential tasks. Test code is compiled, matching classes are found, the framework identifies test methods, and only then are the tests executed. These three phases are related, but they are not synonymous. A test can compile successfully yet fail to be discovered; a test can be discovered yet not run; or it can run and fail during setup, assertion, or teardown.

**Compilation** confirms that test source code can be turned into bytecode with the required dependencies. **Discovery** determines which tests fall within the execution scope based on compiled classes and the rules of the build tool, framework, engine, and filters. **Execution** runs the lifecycle, test body, and assertions, then records the results. Properly distinguishing these three phases helps teams diagnose CI/CD failures accurately and avoid concluding "tests ran" simply because the build command finished successfully.

## 1. Three Phases in a Test Run

| Phase | Core Question | Typical Work | Evidence to Check |
|---|---|---|---|
| Test compilation | Is the test code valid and does it have the required APIs to compile? | Compile test sources, process test resources, resolve compile dependencies. | Compiler output, task `compileTestJava`, Maven phase `test-compile`, class output directory. |
| Test discovery | Which tests are selected to run? | Scan compiled classes, apply naming conventions, selectors, engines, and filters. | List of discovered tests, discovery log, test count, report. |
| Test execution | What results did the selected tests produce? | Initialize fixtures, run setup, test methods, assertions, teardown, and collect events. | Pass/fail/skip/abort, exceptions, logs, reports, and test results. |

General flow:

```mermaid
flowchart TD
    A[Test source and test resources] --> B[Compile test code]
    B --> C{Compile succeeded?}
    C -->|No| X[Build stops at compilation error]
    C -->|Yes| D[Build tool locates test classes]
    D --> E[Framework / TestEngine discovery]
    E --> F{Any tests selected?}
    F -->|No| Y[Check naming, selectors, filters, and engine]
    F -->|Yes| G[Execute lifecycle and test body]
    G --> H[Collect results and evidence]
```

Each phase can fail independently. If the compiler reports an error, tests do not reach discovery. If discovery returns zero tests, no assertions are executed. If tests have been executed, inspect the results and exceptions to determine whether the failure occurred in setup, the test body, or teardown.

## 2. What Does Test Code Compilation Do?

Test compilation converts source files such as Java into bytecode and checks syntax, data types, imports, and required references on the compile classpath. For Java projects using Maven or Gradle, test code usually resides in `src/test/java`, while test resources such as JSON, YAML, and sample files reside in `src/test/resources`.

During this phase, the compiler can detect:

- Java syntax errors, missing braces, or invalid declarations.
- Non-existent imports or missing test APIs on the compile classpath.
- Calls to non-existent or inaccessible methods, constructors, or fields.
- Data type or method signature mismatches.
- Incompatible Java source/target versions or toolchains.
- Missing configuration for required annotation processors or generated sources.

Example test using Jupiter:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class PriceCalculatorTest {
    @Test
    void appliesDiscountToEligibleOrder() {
        int actual = PriceCalculator.totalAfterDiscount(100_000, 10);

        assertEquals(90_000, actual);
    }
}
```

To compile this snippet, the compile classpath must include the Jupiter API and the production class `PriceCalculator`. The compiler validates annotation names, imports, and method calls. It does not execute `appliesDiscountToEligibleOrder()`, does not evaluate assertions, and does not prove that the Jupiter Engine will find that method at runtime.

**Successful compilation only proves that the source code can be compiled under the current configuration.** It does not prove that tests were discovered or executed. A project can compile tests successfully even when the runtime lacks the engine, tests are excluded by filters, or test classes do not match discovery rules.

## 3. What Layers Make Up Test Discovery?

Test discovery typically involves at least two cooperating layers:

1. **The build tool selects test classes:** Maven Surefire/Failsafe or Gradle Test finds classes in test output according to source sets, naming conventions, include/exclude patterns, task configuration, and execution parameters.
2. **The test framework/engine selects tests inside classes:** JUnit Platform forwards the discovery request to engines. Jupiter Engine identifies tests via the Jupiter API; Vintage Engine identifies JUnit 3/4 tests if present and configured.

Therefore, a file containing the `@Test` annotation is not guaranteed to run. The class must be compiled into the right test output, selected by the build tool, have the corresponding engine on the runtime classpath, and not be excluded by selectors or filters.

Examples of why tests fail to be discovered:

- The class is in the wrong source root and is not compiled into test output.
- The class name does not match the default or configured pattern.
- Test methods use annotations from a different framework than the available engine.
- Jupiter Engine or Vintage Engine is missing from the test runtime classpath.
- Gradle does not have `useJUnitPlatform()` enabled even though tests are written with Jupiter.
- Maven Surefire uses a provider or plugin version that does not support the intended test configuration.
- Tags, engine filters, class name filters, or `--tests` exclude the test from scope.
- The test is marked disabled/ignored, or discovery conditions are not met.

When investigating, inspect both the list of classes selected by the build tool and the list of test methods discovered by the engine. Checking only one of these layers can miss the root cause.

## 4. Where Does Test Execution Start?

After discovery, the build tool or launcher hands the selected tests off to the corresponding runtime. With JUnit Jupiter, the engine manages the lifecycle and invokes test methods according to Jupiter rules.

A test typically goes through activities such as:

1. Initializing the engine/container and test class when needed.
2. Running pre-test callbacks such as `@BeforeAll`, `@BeforeEach`, or extension callbacks.
3. Running the test method.
4. Evaluating assertions and handling exceptions.
5. Running post-test callbacks such as `@AfterEach`, `@AfterAll`, and extension teardown.
6. Reporting status back to the launcher/build tool to generate reports.

Execution can end as `Passed`, `Failed`, `Skipped`, or the equivalent framework status. Failures do not necessarily occur inside the test body: `@BeforeAll` can fail before any method runs; teardown can fail after assertions have already passed; an extension can abort a test conditionally.

A test that is discovered but skipped is still within discovery scope. A test that begins executing and is then aborted is also different from not being discovered. When reading reports, distinguish these statuses and use the definitions of the active framework and build tool.

## 5. Common Java Directories and Tasks

With the default Java plugin, Maven and Gradle have similar source/test output structures in terms of purpose, though they manage lifecycles differently.

| Item | Maven Default | Gradle Java Plugin Default |
|---|---|---|
| Production source | `src/main/java` | `src/main/java` |
| Production resources | `src/main/resources` | `src/main/resources` |
| Test source | `src/test/java` | `src/test/java` |
| Test resources | `src/test/resources` | `src/test/resources` |
| Production class output | `target/classes` | `build/classes/java/main` |
| Test class output | `target/test-classes` | `build/classes/java/test` |
| Compile tests | Maven phase `test-compile` | Task `compileTestJava` |
| Process test resources | Maven resource processing in lifecycle | Task `processTestResources` |
| Execute unit tests | Surefire in phase `test` | Task `test` |

These paths are defaults; source sets, output directories, or plugins can change them. When tests are not found, inspect the project's actual output instead of assuming all classes reside in standard paths.

## 6. Maven: Lifecycle from `test-compile` to `test`

Maven organizes builds using lifecycles and phases. In the default lifecycle, several phases are important for testing:

| Phase | Test-Related Work |
|---|---|
| `validate` | Validate project structure and information before building. |
| `compile` | Compile production sources into `target/classes`. |
| `test-compile` | Compile test sources into `target/test-classes`. |
| `test` | Run unit tests via Maven Surefire when the plugin is configured/bound. |
| `package` | Package the artifact after prior phases. |
| `verify` | Run additional verification steps; can include integration tests via Failsafe. |

When running `mvn test`, Maven executes the phases prior to `test` in order, including compiling production code, processing resources, and compiling test code. Surefire then runs the selected test classes. If `test-compile` fails, Surefire is not invoked.

The command `mvn test-compile` stops at the test compilation phase; it is useful when verifying source code and compile dependencies without running tests. This command does not prove that test discovery or execution succeeds.

### Surefire and Failsafe

- **Maven Surefire** typically runs unit tests in the `test` phase.
- **Maven Failsafe** typically runs integration tests using the `integration-test` goal, then checks results using the `verify` goal.

Failsafe separates executing integration tests from evaluating the final result so that phases like `post-integration-test` have a chance to run teardown before the build is marked failed. Therefore, in standard Failsafe configurations, run `mvn verify` to complete both execution and result verification. Running `mvn integration-test` alone may not execute the `verify` goal.

Minimal configuration example:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <version>${surefire.version}</version>
        </plugin>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-failsafe-plugin</artifactId>
            <version>${failsafe.version}</version>
            <executions>
                <execution>
                    <goals>
                        <goal>integration-test</goal>
                        <goal>verify</goal>
                    </goals>
                </execution>
            </executions>
        </plugin>
    </plugins>
</build>
```

This snippet illustrates how to bind Failsafe goals; version properties and appropriate naming/include patterns, environments, system properties, and setup/teardown must be declared for the project. Surefire and Failsafe have different default class selection rules: commonly `Test*`, `*Test`, `*Tests`, `*TestCase` for Surefire and `IT*`, `*IT`, `*ITCase` for Failsafe. These patterns can be customized.

Common commands:

```bash
# Compile test sources only and process prior phases
mvn test-compile

# Compile and run unit tests via Surefire
mvn test

# Run lifecycle through verify, including Surefire and Failsafe if bound
mvn verify
```

If `mvn test` succeeds but reports zero tests, check whether Surefire was invoked, whether test classes match the pattern, whether the provider is appropriate, and whether the engine is on the test runtime classpath.

## 7. Maven: Compile, Provider Discovery, and Test Execution

In Maven, `test-compile` is a lifecycle phase, whereas Surefire/Failsafe are plugins that execute tests. A plugin determines the appropriate provider based on dependencies, configuration, and version. For JUnit Platform, the corresponding provider works with the Platform to discover tests through engines.

For JUnit Jupiter, dependencies are usually declared in the `test` scope:

```xml
<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>${junit.version}</version>
        <scope>test</scope>
    </dependency>
</dependencies>
```

The aggregate `junit-jupiter` dependency provides the Jupiter components typically needed for test sources and runtime. When configuring dependencies separately, ensure the API is on the compile classpath and the engine is on the test runtime classpath. Surefire needs a version compatible with JUnit Platform; do not upgrade only the JUnit dependency while overlooking the plugin provider.

To inspect actual dependencies, use:

```bash
mvn dependency:tree -Dscope=test
```

This command helps verify API, engine, and provider-related dependencies in the dependency tree. If a dependency is present in the compile scope but missing at runtime, tests can compile without being executed by the appropriate engine.

## 8. Gradle: Task Graph from `compileTestJava` to `test`

The Gradle Java plugin organizes work using a task graph. In the default configuration, key tasks include:

| Task | Role |
|---|---|
| `compileJava` | Compile production sources. |
| `processResources` | Copy/process production resources. |
| `classes` | Aggregate tasks required to produce production classes. |
| `compileTestJava` | Compile test sources. |
| `processTestResources` | Copy/process test resources. |
| `testClasses` | Prepare outputs of the test source set. |
| `test` | Run tests of the default source set. |
| `check` | Run verification checks, typically depending on the `test` task. |
| `build` | Aggregate assemble and check according to plugin configuration. |

The default task graph can be represented as follows:

```mermaid
flowchart TD
    A[compileJava] --> C[classes]
    B[processResources] --> C
    C --> D[compileTestJava]
    E[processTestResources] --> F[testClasses]
    D --> F
    F --> G[test]
    G --> H[check]
    H --> I[build]
```

Actual task dependencies may differ depending on plugins, source sets, and custom tasks. Use `./gradlew test --dry-run` or `./gradlew tasks` / `tasks --all` to inspect the task graph and available tasks.

`./gradlew compileTestJava` only compiles test sources; it does not run tests. `./gradlew test` depends on `testClasses`, then launches the test runtime and executes the selected tests. `./gradlew check` usually includes `test` along with other verification tasks wired into the lifecycle.

## 9. Gradle: Declaring the Framework and Selecting the Test Runtime

Gradle distinguishes dependencies used to compile tests from dependencies needed at execution time. With Jupiter, configuration in Kotlin DSL looks like this:

```kotlin
dependencies {
    testImplementation(platform("org.junit:junit-bom:$junitVersion"))
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.test {
    useJUnitPlatform()
}
```

`testImplementation` places APIs and required test libraries on the compile classpath. `testRuntimeOnly` adds components needed only at runtime. `useJUnitPlatform()` configures the Gradle `Test` task to use JUnit Platform; it does not automatically add Jupiter Engine if the dependency is not declared.

If dependencies are declared separately, the API must be on the compile classpath and Jupiter Engine must be on the runtime classpath. The engine can be declared separately with `testRuntimeOnly("org.junit.jupiter:junit-jupiter-engine")` when the project does not use the aggregate dependency. For JUnit 4 tests running via Platform, both the JUnit 4 API and a compatible Vintage Engine are required.

Gradle versions may differ in how they provide or require the Launcher dependency. Check your Gradle version and dependency report; keep Platform/Jupiter/Vintage artifacts aligned via a BOM or version catalog.

## 10. Gradle: Selecting and Filtering Tests at Execution Time

The Gradle `Test` task selects test classes and methods according to task configuration, the test framework, include/exclude patterns, and command-line filters. For example:

```kotlin
tasks.test {
    useJUnitPlatform {
        includeTags("smoke")
        excludeTags("manual")
    }
    filter {
        includeTestsMatching("com.example.orders.*")
    }
}
```

This configuration illustrates JUnit Platform tag filters and Gradle class/method filters. There is no need to duplicate filters if the task or CI already passes an equivalent selection. A test can be excluded at the Gradle layer before the engine processes it, or excluded at the Platform layer by tag/engine filters.

Run a specific class:

```bash
./gradlew test --tests "com.example.orders.PriceCalculatorTest"
```

Run a method using a Gradle-supported pattern:

```bash
./gradlew test --tests "com.example.orders.PriceCalculatorTest.appliesDiscountToEligibleOrder"
```

If the task matches no tests, whether it fails or completes with zero tests depends on the Gradle version and `Test` task configuration. When running in CI, verify the test count and report; do not rely solely on the exit code.

## 11. Test Source Sets and Integration Tests in Gradle

The default Java plugin provides the `main` and `test` source sets. To separate integration tests from unit tests, teams typically create a dedicated source set and task, or use a project convention plugin.

A conceptual configuration in Kotlin DSL:

```kotlin
val integrationTest by sourceSets.creating {
    compileClasspath += sourceSets.main.get().output
    runtimeClasspath += output + compileClasspath
}

configurations[integrationTest.implementationConfigurationName]
    .extendsFrom(configurations.testImplementation.get())
configurations[integrationTest.runtimeOnlyConfigurationName]
    .extendsFrom(configurations.testRuntimeOnly.get())

val integrationTestTask = tasks.register<Test>("integrationTest") {
    description = "Runs integration tests."
    group = "verification"
    testClassesDirs = integrationTest.output.classesDirs
    classpath = integrationTest.runtimeClasspath
    useJUnitPlatform()
    shouldRunAfter(tasks.test)
}

tasks.check {
    dependsOn(integrationTestTask)
}
```

This is an illustrative configuration skeleton; the project should verify configuration names, inherited dependencies, task lifecycle, and test fixture sharing according to its Gradle version. `shouldRunAfter` only orders tasks when both are selected; it does not create a dependency. `check.dependsOn(integrationTestTask)` is what brings the integration task into the verification lifecycle.

For integration tests, the test runtime may also require database drivers, Testcontainers, mock servers, or other dependencies. Successful integration test compilation does not prove external dependencies are ready; that is an execution precondition and must be managed separately.

## 12. Comparing Maven and Gradle

| Aspect | Maven | Gradle |
|---|---|---|
| Orchestration model | Lifecycle and phases | Task graph and task dependencies |
| Test compilation | Phase `test-compile` | Task `compileTestJava` |
| Preparing test classes | Compiler/resource goals in lifecycle | `testClasses` depends on compile and process resources |
| Default unit test run | Surefire in phase `test` | Task `test` |
| Integration test run | Failsafe `integration-test` and `verify` goals | Typically a dedicated source set/task or convention plugin |
| Test selection | Provider, naming patterns, includes/excludes, system properties | Test task, test framework, `--tests`, include/exclude, and engine/tag filters |
| Framework configuration | `test` dependency scope, Surefire/Failsafe provider | `testImplementation`, `testRuntimeOnly`, `useJUnitPlatform()` |
| Results | Surefire/Failsafe reports and Maven build status | Gradle test reports, XML results, and task outcome |

The two build tools model builds differently, yet both must answer three questions: can the test code compile, which tests are selected, and what results did the tests produce. Do not equate a Maven phase with a Gradle task mechanically; compare them by the work each step performs.

## 13. Reading Reports to Verify Whether Tests Actually Ran

A successful build command may only mean that tasks completed. To confirm tests actually ran, inspect the reports and test count.

With Maven, Surefire and Failsafe typically generate XML/text reports in:

```text
target/surefire-reports/
target/failsafe-reports/
```

With Gradle, default reports are typically located in:

```text
build/reports/tests/test/
build/test-results/test/
```

Paths can vary depending on task/plugin configuration. Reports should indicate the number of tests discovered, executed, passed, failed, skipped/aborted, and container errors if any.

Distinguish these scenarios:

- **No report or task did not run:** the build may have stopped before the test task, the task was skipped, or the configuration did not trigger tests.
- **Report shows zero tests:** check class scanning, naming patterns, selectors, tag/engine filters, and the runtime engine.
- **Tests exist, all skipped/aborted:** tests were discovered, but conditions or annotations prevented normal execution.
- **Tests failed:** inspect the failure message, exception, stack trace, setup, and teardown.
- **Tests passed:** verify that the test count matches the expected scope; a few passing tests do not prove the entire suite was selected.

In CI, archive reports as artifacts and link them to the build ID, commit, task/goal, JDK, dependency lock, and environment. When reports are missing or the test count is abnormally low, the pipeline should warn or fail according to team policy.

## 14. Diagnosing by Phase

Categorizing errors by where they occur shortens investigation time:

| Symptom | Likely Phase | First Check |
|---|---|---|
| `package org.junit.jupiter.api does not exist` | Compilation | Is Jupiter API on the test compile classpath? |
| `cannot find symbol` in tests | Compilation | Are production classes, test helpers, or generated sources configured properly? |
| `compileTestJava`/`test-compile` fails | Compilation | Compiler output, JDK/toolchain, source compatibility, and dependencies. |
| Test classes compiled, but no tests in report | Discovery | Source root/output, naming conventions, selectors/filters, and runtime engine. |
| `No tests found` or zero tests | Discovery | Surefire/Failsafe provider, Gradle test filters, tags, and engine. |
| JUnit 4 tests ignored when running Platform | Discovery | Are the JUnit 4 API and Vintage Engine present? |
| Test starts then fails in `@BeforeEach` | Execution | Fixtures, preconditions, environment, and setup exception. |
| Assertion failure | Execution | Expected/actual, data, build, and evidence. |
| `@AfterEach`/teardown fails | Execution/cleanup | Resources, cleanup callbacks, and root exception. |
| IDE finds tests, CI does not | Possibly any of the three phases | Compare JDK, source sets, runtime dependencies, plugins, tasks, and filters. |

A practical diagnostic workflow:

1. Confirm that the task/phase was actually invoked.
2. Check whether test sources are in the source set and have produced class files.
3. Inspect the compile classpath and runtime classpath, especially APIs and engines.
4. Check build tool scan patterns, selectors, tag filters, and engine filters.
5. Read test reports for discovered, executed, skipped, and failed counts.
6. Only after confirming tests actually ran should you investigate assertions, fixtures, or business logic bugs.

## 15. End-to-End Example: Tests Compile but Do Not Run on CI

Suppose a developer adds `PriceCalculatorTest` using Jupiter. It runs in the IDE, but the Gradle pipeline reports that the `test` task succeeded with zero tests.

1. **Check compilation:** `compileTestJava` completes and the class file exists in `build/classes/java/test`. Thus, the test source compiled.
2. **Check dependencies:** `junit-jupiter-api` is on the compile classpath, but `junit-jupiter-engine` is missing at runtime. The IDE may be supplying its own runner dependency separately.
3. **Check task configuration:** The Gradle `Test` task needs `useJUnitPlatform()` to run Jupiter tests through Platform.
4. **Fix dependency/runtime:** Declare the aggregate `junit-jupiter` dependency or add the appropriate engine at runtime, and enable JUnit Platform.
5. **Re-run discovery:** The test appears in the report and is picked up by the engine.
6. **Confirm execution:** The report shows the method ran; if an assertion fails, only then investigate expected/actual.

This example shows that a passing compile and passing test task are not enough to conclude that tests executed. Check the discovery count and execution report to confirm.

## 16. Recording Metadata to Reproduce Test Runs

When investigating differences between local and CI, capture enough metadata to recreate the same conditions:

- Build tool and Maven/Gradle version.
- JDK/toolchain and runner OS/architecture.
- Goal/phase or task graph executed.
- Test source sets and output directories.
- Test framework API, engine, provider, and dependency versions.
- Selectors, include/exclude patterns, tag/engine filters, and command-line arguments.
- Build ID, commit SHA, and environment configuration.
- Test count, execution results, and report paths.

Do not record credentials, tokens, or secrets in reports. With Maven, save the dependency tree; with Gradle, save dependency insight or a sanitized runtime classpath. When comparing two runs, focus on configuration differences rather than comparing exit codes alone.

## 17. Common Misconceptions

- **Assuming compile pass means tests pass:** the compiler only compiles sources; it does not run assertions.
- **Assuming the `test` task passing means tests ran:** the task can complete with zero tests or all tests filtered out depending on configuration.
- **Confusing discovery with execution:** a test appearing in a discovery report does not mean the test body ran.
- **Declaring only the API and forgetting the engine:** tests compile, but runtime has no engine to execute them.
- **Ignoring naming conventions:** classes not matching Surefire/Failsafe patterns may not be picked up.
- **Running `mvn integration-test` and concluding the integration suite finished:** with Failsafe, run through `verify` to check the final result under standard lifecycles.
- **Confusing Gradle `compileTestJava` with `test`:** the first only compiles; the second executes selected tests.
- **Not reading reports:** looking only at `BUILD SUCCESS` or `BUILD SUCCESSFUL` can overlook zero tests or skipped tests.
- **Comparing IDE and CI without comparing runtimes:** the IDE may use a different JDK, engine, or filter than the build tool.
- **Blaming assertions when tests did not run:** discovery or setup errors must be resolved first.

## 18. Maven and Gradle Operational Checklist

**Compilation**

- [ ] Test sources are in the correct source set/source root.
- [ ] Test resources are processed and appear in the required output.
- [ ] Test APIs, production classes, and helpers are on the compile classpath.
- [ ] JDK/toolchain and compiler options match the project.
- [ ] Test compile task/phase completes and produces class output.

**Discovery**

- [ ] Surefire/Failsafe provider or Gradle Test framework is properly configured.
- [ ] The corresponding TestEngine is on the runtime classpath.
- [ ] Class naming patterns, source sets, selectors, and includes/excludes are accurate.
- [ ] Tag filters and engine filters do not unintentionally exclude tests.
- [ ] Test count/discovery report matches the expected scope.

**Execution and Reporting**

- [ ] Test runtime uses the right JDK, dependencies, and environment.
- [ ] Setup, test body, and teardown are distinguished during investigation.
- [ ] Pass/fail/skip/abort statuses are recorded per convention.
- [ ] XML/HTML reports and logs are saved as run artifacts.
- [ ] Build ID, commit, task/goal, filters, and dependency versions are traceable.
- [ ] The pipeline detects zero tests or abnormally low test counts.

By clearly separating compilation, discovery, and execution, teams can pinpoint which step a test stopped at. Maven expresses this flow through lifecycle phases and the Surefire/Failsafe plugins; Gradle expresses it through the task graph and the `Test` task runtime. Checking compile output, engine/provider, selectors/filters, and report test counts ensures CI actually runs the expected testing scope.
