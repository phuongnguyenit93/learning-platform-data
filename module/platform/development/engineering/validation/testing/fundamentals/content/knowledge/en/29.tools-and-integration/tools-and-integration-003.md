# Role of Build Tools in Compiling and Executing Tests

> **Tools and Integration** — A lesson in the **VALIDATION_TESTING_FUNDAMENTALS** module. In a software project, source code cannot be tested directly as a finished product. A build system gathers source code and resources, resolves dependencies, compiles, prepares classpaths, discovers and executes tests, and produces artifacts and reports. Understanding a build tool's role helps testers and developers know which tests actually ran, why a test was not discovered, which dependencies were used, and whether results are reproducible locally and in CI. This lesson uses Gradle and JUnit as examples while explaining concepts applicable across many build tools.

## Learning Objectives

After this lesson, you will be able to:

1. Explain the role of a build tool in transforming source code into runnable and testable artifacts.
2. Distinguish building, compilation, test execution, and packaging.
3. Describe source sets, source directories, resource directories, and output directories.
4. Explain how dependency resolution selects libraries and versions for each configuration.
5. Distinguish compile classpath, test compile classpath, and test runtime classpath.
6. Understand relationships among tasks such as `compileJava`, `classes`, `compileTestJava`, `testClasses`, `test`, `check`, and `build`.
7. Explain test discovery, test engines, and reasons a test may not be discovered.
8. Configure a Gradle project using JUnit Jupiter to compile and run tests.
9. Read results and XML/HTML reports, and distinguish test failures from build failures.
10. Identify common misconfigurations in dependencies, source sets, tasks, and CI.
11. Apply Gradle Wrapper, dependency locking, and practices needed to improve build reproducibility.
12. Design a CI flow that compiles, executes tests, archives reports, and returns accurate statuses.

## 1. Opening Scenario: Tests Exist in the Repository but Do Not Run in CI

A developer adds a Java class and a JUnit test to verify price calculation. When run from the IDE, the test passes. Yet the CI pipeline reports a successful build with no tests executed.

Upon investigation, the team finds:
- Test sources were placed in a custom directory while Gradle still used the default source directory.
- Test classes were never compiled into test output.
- JUnit Jupiter API was in compile dependencies, but the JUnit Platform engine was absent at runtime.
- The `test` task was not configured to use JUnit Platform.
- CI only ran the `assemble` task, so tests were never executed.
- XML reports were not archived as artifacts, preventing reviewers from seeing the actual test count.

Each problem belonged to a different part of the build process. Looking only at the final line “BUILD SUCCESSFUL” is not enough to conclude the test suite ran.

The build tool helps answer:
- Which source code was compiled?
- Which resources were included in the output?
- Which dependencies were selected?
- Which tasks executed and which were skipped as up-to-date?
- Which test classes were found?
- Which test engine executed the tests?
- Where are reports stored?
- Did CI run the right lifecycle task?

**A successful build is meaningful only with respect to the tasks requested.** If the pipeline does not request the test task, the build can succeed without executing a single test.

## 2. What Is a Build Tool and What Problems Does It Solve?

### 2.1. Concept

A **build tool** automates the steps needed to turn a project's source code and resources into usable, testable, packageable, or deployable outputs.

A build tool typically manages:
- Source and resource structure.
- Dependencies and library versions.
- Compilers and toolchains.
- Tasks and inter-task dependencies.
- Test frameworks and test execution.
- Packaging and artifacts.
- Reports, logs, and check results.
- Incremental builds and caching.
- Build environment configuration.
- CI/CD integration.

Gradle, Maven, Ant, and similar tools differ in configuration models yet all address build orchestration.

### 2.2. Building Is More Than Compiling

A typical build workflow may include:

1. Reading project configuration and plugins.
2. Identifying source sets and resources.
3. Resolving dependencies.
4. Compiling production source code.
5. Copying or processing resources.
6. Compiling test sources.
7. Assembling the test classpath.
8. Discovering and executing tests.
9. Generating reports.
10. Packaging artifacts.
11. Running other verification steps along the lifecycle.

Not every build command performs all steps. The executed set of tasks depends on what the user requested, applied plugins, and the configured task graph.

### 2.3. Why Use a Build Tool Instead of Manual Commands?

If each developer manually runs the compiler, downloads libraries, and invokes the test runner:
- Different machines may use different dependency versions.
- Step ordering can easily diverge.
- Classpaths may miss or include extra libraries.
- Tests might not run in CI.
- Bugs become difficult to reproduce.
- Consistent artifacts are hard to produce.
- Compiler or framework upgrades are easy to overlook.

Build tools capture these rules as versioned configuration that can be reviewed, executed automatically, and integrated into pipelines.

### 2.4. Build Tools and Test Frameworks Have Distinct Roles

| Component | Primary role | Examples |
| --- | --- | --- |
| Build tool | Orchestrates compilation, dependencies, tasks, tests, and artifacts | Gradle |
| Compiler | Translates source code into executables or bytecode | Java compiler |
| Test framework | Provides the API and model for writing tests | JUnit Jupiter |
| Test engine | Discovers and executes tests for a framework | JUnit Jupiter Engine |
| Test runner | Coordinates execution and collects results | Gradle Test task |
| CI server | Runs builds along a pipeline and stores results | Jenkins, GitHub Actions |

Gradle does not replace JUnit. JUnit does not decide the project's overall dependencies, compilation, or packaging. The two coordinate through plugins and tasks.

## 3. Main Steps in Building and Testing

### 3.1. Dependency Resolution

The build tool reads declared dependencies and locates matching artifacts:
- Group/module/version.
- Repositories.
- Transitive dependencies.
- Compatible variants and attributes.
- Requested configurations.
- Constraint or exclusion rules.

### 3.2. Compilation

The compiler compiles sources using the selected toolchain and classpath. For Java, outputs are typically `.class` bytecode files.

### 3.3. Resource Processing

Resources such as config files, templates, or test data are copied or processed into the corresponding output directories.

### 3.4. Test Compilation

Test sources are compiled using:
- Test sources.
- Outputs of the production source set.
- Test compile dependencies.
- Appropriate compiler options.

### 3.5. Test Execution

The test runner:
- Finds test classes.
- Constructs the runtime classpath.
- Starts the test engine/provider.
- Executes tests.
- Collects statuses and failures.

### 3.6. Reporting and Packaging

The build tool can produce:
- HTML test reports.
- JUnit XML reports.
- Logs.
- JAR or WAR archives.
- Other plugin-specific artifacts.

Test reports and packaged artifacts are separate outputs. A successfully built JAR does not prove tests ran.

## 4. Source Sets: Organizing Source Code and Resources

### 4.1. What Is a Source Set?

In the Gradle Java plugin, a **source set** is a logical group of sources and resources treated as a single compilation unit. A source set defines:
- Source directories.
- Resource directories.
- Compilation and resource-processing outputs.
- Associated dependency configurations.
- Classpaths for compile and runtime.

The Java plugin provides two standard source sets:
- **main:** production source code and resources.
- **test:** test source code and resources.

### 4.2. Default Layout

A simple Gradle Java project typically looks like:

~~~text
project/
├── settings.gradle.kts
├── build.gradle.kts
├── gradle/
│   └── wrapper/
├── src/
│   ├── main/
│   │   ├── java/
│   │   └── resources/
│   └── test/
│       ├── java/
│       └── resources/
└── build/
    ├── classes/
    ├── resources/
    ├── reports/
    └── test-results/
~~~

Meaning:
- `src/main/java`: production source code.
- `src/main/resources`: production resources.
- `src/test/java`: test source code.
- `src/test/resources`: resources used only for tests.
- `build/`: generated outputs, not sources to edit directly.

### 4.3. Source Set Outputs

With the Java plugin, outputs typically go under `build/classes` and `build/resources` per source set. Exact paths may change depending on plugins or configuration.

Never edit `.class` files in build output to change logic. Edit the source or configuration and run the corresponding build task.

### 4.4. Customizing Source Directories

If a project uses a non-default layout, declare it explicitly instead of expecting Gradle to guess.

Example:

~~~kotlin
sourceSets {
    main {
        java.setSrcDirs(listOf("app/src"))
        resources.setSrcDirs(listOf("app/resources"))
    }

    test {
        java.setSrcDirs(listOf("verification/src"))
        resources.setSrcDirs(listOf("verification/resources"))
    }
}
~~~

This example uses Kotlin DSL. When changing source directories, verify:
- Does the IDE recognize the source roots properly?
- Does the compiler task pick up the files?
- Does the test task pick up test outputs?
- Are resources placed on the runtime classpath?
- Does CI use the exact same configuration as local builds?

### 4.5. Custom Source Sets for Integration Tests

A project can define a dedicated source set for integration tests to separate them from unit tests:

~~~kotlin
val integrationTest by sourceSets.creating {
    compileClasspath += sourceSets.main.get().output
    runtimeClasspath += output + compileClasspath
}

configurations[integrationTest.implementationConfigurationName]
    .extendsFrom(configurations.testImplementation.get())

configurations[integrationTest.runtimeOnlyConfigurationName]
    .extendsFrom(configurations.testRuntimeOnly.get())

tasks.register<Test>("integrationTest") {
    description = "Runs integration tests."
    group = "verification"
    testClassesDirs = integrationTest.output.classesDirs
    classpath = integrationTest.runtimeClasspath
    shouldRunAfter(tasks.test)
}
~~~

This is an illustrative configuration. In a real project, explicitly define isolated dependencies, compile tasks, resource tasks, filters, reports, and relationships with `check`/`build`. Creating a source set does not automatically wire its task into the lifecycle.

### 4.6. Why Separate Unit and Integration Tests?

Separating source sets or tasks helps:
- Run fast unit tests on every edit.
- Run integration tests when services or containers are available.
- Manage separate dependencies.
- Apply tailored timeout and retry policies.
- Report test scopes separately.
- Select test suites per CI stage.

Do not split just to create extra folders. There should be a clear reason involving scope, dependencies, duration, or execution mechanism.

## 5. Dependency Resolution and Dependency Configurations

### 5.1. What Is a Dependency?

A dependency is a library or artifact a project needs to compile, run, or test.

Examples:
- JUnit Jupiter API for writing tests.
- JUnit Jupiter Engine for executing tests on JUnit Platform.
- Mockito for creating mocks.
- Jackson for handling JSON.
- PostgreSQL driver for database connections.
- A production library for business logic.

### 5.2. Categorizing Dependencies by Purpose

The Gradle Java plugin provides common configurations:

| Configuration | Purpose |
| --- | --- |
| `implementation` | Dependencies needed to compile and run the module, not exposed as the library's public API |
| `api` | Dependencies exposed as part of the library's public API when using the `java-library` plugin |
| `compileOnly` | Needed at compile time but not included on the runtime classpath via this configuration |
| `runtimeOnly` | Needed at runtime but not needed to compile source code |
| `testImplementation` | Dependencies needed to compile and run tests |
| `testCompileOnly` | Needed only when compiling tests |
| `testRuntimeOnly` | Needed only when running tests |

Configurations have inheritance relationships. Understand which configuration supplies dependencies to which tasks rather than dumping every library into `implementation`.

### 5.3. Dependency Declaration Example

~~~kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    implementation("com.example:pricing-core:1.4.0")

    testImplementation("org.junit.jupiter:junit-jupiter:5.11.4")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}
~~~

Names and versions in this example are illustrative. Real projects should use organization-approved versions or a managed version catalog.

### 5.4. How Dependency Resolution Works

When a task needs a configuration, Gradle:
1. Identifies declared direct dependencies.
2. Reads artifact metadata.
3. Traverses transitive dependencies.
4. Applies version constraints, conflict resolution, and rules.
5. Selects variants matching the consumer's attributes.
6. Downloads artifacts from repositories if not cached.
7. Produces a resolved configuration for the task.

Dependency resolution can differ by configuration. Test runtime may need engines or drivers absent from the production compile classpath.

### 5.5. Transitive Dependencies

One library can depend on another. For example, an HTTP library may pull in a logging API or codec. These indirect dependencies are transitive dependencies.

Keep in mind:
- One direct dependency may request a different version than another.
- Gradle resolves conflicts using rules and constraints.
- Exclusions can remove a library needed at runtime.
- The dependency tree helps trace where an artifact originated.

You can inspect with:

~~~text
./gradlew dependencies
./gradlew dependencyInsight --dependency junit-jupiter --configuration testRuntimeClasspath
~~~

Exact tasks and reports depend on the project and Gradle version.

### 5.6. Dynamic Versions and Their Risks

Declarations like `5.+` or `latest.release` can cause the same commit to resolve different dependencies at different times. This hurts build reproducibility.

Prefer:
- Explicit versions or a managed version catalog.
- Appropriate dependency constraints.
- Dependency locking when needed.
- Verification metadata/checksums or signatures per policy.
- Trusted repositories.
- Reviewing dependency changes.

### 5.7. Do Not Confuse Test Dependencies with Production Dependencies

JUnit normally belongs in `testImplementation` or `testRuntimeOnly`. Never put a test framework in `implementation` merely to make tests compile. Doing so can leak test dependencies into production runtimes or artifacts.

## 6. Classpath: What Do the Compiler and Test Runner See?

### 6.1. What Is a Classpath?

A classpath is the set of paths to classes and resources that the compiler or JVM searches to locate types, libraries, and assets when compiling or running.

One task can have a different classpath from another. Therefore, “a declared dependency” does not imply “every task sees that dependency.”

### 6.2. Main Compile Classpath

When compiling production code, the compiler needs:
- Main sources.
- Dependencies required to resolve referenced types.
- The matching compiler/toolchain.

Configurations such as `implementation`/`api`/`compileOnly` and related ones contribute to the compile classpath per the plugin.

### 6.3. Test Compile Classpath

Tests need to see:
- Test sources.
- Main source set outputs.
- Dependencies required to compile tests, such as the JUnit API and Mockito API.

If the JUnit API is missing from the test compile classpath, annotations like `@Test` or assertion APIs will not resolve.

### 6.4. Test Runtime Classpath

When running tests, the JVM needs:
- Main outputs.
- Test outputs.
- Main runtime dependencies.
- Test runtime dependencies.
- The appropriate test engine/provider and launcher.

A common error is tests compiling cleanly yet failing to run because the engine is missing from the runtime classpath or the test platform is unconfigured.

### 6.5. Classpath Diagram

~~~mermaid
flowchart TD
    A["src/main/java"] --> B["compileJava"]
    C["Main compile dependencies"] --> B
    B --> D["main output"]
    E["src/test/java"] --> F["compileTestJava"]
    D --> F
    G["Test compile dependencies"] --> F
    F --> H["test output"]
    D --> I["test runtime classpath"]
    H --> I
    J["Main runtime dependencies"] --> I
    K["Test runtime dependencies + test engine"] --> I
    I --> L["Gradle Test task / JUnit Platform"]
~~~

### 6.6. Investigating Classpath Errors

When compilation or test execution reports a missing class:
1. Identify the failing task.
2. Determine whether the missing class is needed at compile time or runtime.
3. Check which configuration declares the dependency.
4. Inspect the resolved dependency report.
5. Check source set outputs and task classpaths.
6. Check version or variant compatibility.
7. Re-run the specific task with appropriate logging.

Never work around errors by manually adding JARs in the IDE. Build configuration is the shared source of truth for CI and fellow developers.

## 7. Task Graph and Relationships Between Tasks

### 7.1. What Is a Task?

In Gradle, a task is a unit of work declared explicitly or supplied by a plugin. Examples:
- `compileJava`.
- `processResources`.
- `classes`.
- `compileTestJava`.
- `processTestResources`.
- `testClasses`.
- `test`.
- `check`.
- `jar`.
- `assemble`.
- `build`.

Tasks can declare dependencies on other tasks. Gradle constructs a task graph before execution.

### 7.2. Common Java Tasks

| Task | Role |
| --- | --- |
| `compileJava` | Compiles main Java sources |
| `processResources` | Processes/copies main resources |
| `classes` | Assembles outputs required for the main source set |
| `compileTestJava` | Compiles test Java sources |
| `processTestResources` | Processes/copies test resources |
| `testClasses` | Prepares outputs for the test source set |
| `test` | Executes tests |
| `check` | Runs verification tasks attached to the lifecycle |
| `jar` | Packages main outputs into a JAR |
| `assemble` | Produces artifacts according to plugins |
| `build` | Lifecycle task combining verification and assembly |

Task names and graphs can be extended or altered by plugins. Inspect your project's task graph rather than assuming all builds match.

### 7.3. General Relationships

~~~mermaid
flowchart TD
    A["compileJava"] --> C["classes"]
    B["processResources"] --> C
    C --> F["compileTestJava"]
    D["processTestResources"] --> E["testClasses"]
    F --> E
    E --> G["test"]
    G --> H["check"]
    C --> I["jar"]
    I --> J["assemble"]
    H --> K["build"]
    J --> K
~~~

This diagram illustrates the standard Java plugin flow; tasks may run in parallel when there is no mandatory ordering dependency.

### 7.4. Distinguishing `dependsOn`, `mustRunAfter`, and `shouldRunAfter`

- **`dependsOn`:** the current task requires the specified task to complete before it executes.
- **`mustRunAfter`:** if both tasks are present in the graph, enforces ordering; does not add the other task to the graph.
- **`shouldRunAfter`:** hints at ordering if feasible; not guaranteed in all situations.

This is a critical distinction. Setting `shouldRunAfter(test)` on `integrationTest` does not mean the build will automatically run `test` beforehand.

### 7.5. Inspecting the Task Graph

Useful commands:

~~~text
./gradlew tasks
./gradlew tasks --all
./gradlew test --dry-run
./gradlew test --info
~~~

- `tasks` lists common tasks.
- `tasks --all` shows a more detailed list.
- `--dry-run` prints the tasks that would run without executing their actions.
- `--info` provides additional execution details.

Exact output varies by version and plugins.

## 8. Build Lifecycle: Initialization, Configuration, and Execution

### 8.1. Initialization

Gradle determines which projects participate in the build and reads multi-project structure. `settings.gradle` or `settings.gradle.kts` typically declares the root project and subprojects.

### 8.2. Configuration

Gradle evaluates build scripts, applies plugins, creates tasks, and resolves task dependencies. During this phase, the task graph is assembled for the current request.

### 8.3. Execution

Gradle executes the task graph honoring dependencies and required conditions. A task may:
- Execute its actions.
- Be marked `UP-TO-DATE`.
- Retrieve outputs from the build cache.
- Be skipped due to conditions.
- Fail, preventing dependent tasks from proceeding.

### 8.4. Lifecycle Tasks

With the Java plugin:
- `test` executes the test source set.
- `check` serves as the aggregation point for verification tasks.
- `assemble` produces artifacts.
- `build` combines `check` and `assemble`.

Therefore:
- `./gradlew test`: requests running the `test` task and its dependencies.
- `./gradlew check`: requests the verification lifecycle, typically including `test`.
- `./gradlew assemble`: creates artifacts without requiring tests by default.
- `./gradlew build`: runs verification and assembly per the plugins.

A pipeline that only runs `assemble` can build a JAR successfully without running tests. Choose tasks according to your goal.

### 8.5. `clean` Does Not Equal Quality Verification

`clean` deletes managed build outputs inside the build directory. It helps verify builds from a clean slate, yet:
- Does not replace tests.
- Does not prove dependencies are safe.
- Does not guarantee build reproducibility.
- Can wipe out diagnostic outputs if run before saving artifacts.

In CI, `clean test` or `clean build` is often helpful for testing from a clean state; incremental builds still need verification when they are part of everyday workflows.

## 9. Test Discovery: Why Are Tests Found or Missed?

### 9.1. What Is Test Discovery?

Test discovery is the process by which a test runner locates test classes, methods, or descriptors eligible for execution according to the framework and configuration.

With Gradle, the `Test` task uses test classes directories, the runtime classpath, filters, and the test framework/platform to determine runnable tests.

### 9.2. JUnit 5 Comprises API, Engine, and Platform

JUnit 5 is often called JUnit Jupiter for its authoring model, yet its architecture consists of:
- **JUnit Platform:** the launching platform for test engines.
- **JUnit Jupiter API:** annotations and APIs for writing tests.
- **JUnit Jupiter Engine:** executes Jupiter tests.
- **JUnit Platform Launcher:** launcher component used by integration tools.

In modern Gradle setups, dependencies and plugins must ensure the necessary components appear on the appropriate classpaths.

### 9.3. Configuring Gradle to Use JUnit Platform

~~~kotlin
tasks.test {
    useJUnitPlatform()
}
~~~

Without `useJUnitPlatform()`, Gradle may select another test provider depending on configuration. When writing JUnit Jupiter tests, configure the matching platform and engine.

### 9.4. Test Names and File Locations

By common convention:
- Test sources live under `src/test/java`.
- Test class names end with `Test`, `Tests`, or `TestCase`.
- Methods carry appropriate annotations like `@Test`.

Gradle applies default include rules for test classes in Java test tasks, though plugins, filters, and project settings can alter discovery. Never assume a class name alone guarantees a test will run.

### 9.5. Undiscovered Tests

Common reasons:
- Test sources are placed in the wrong directory.
- Source set lacks custom directory declarations.
- Classes were not compiled.
- Class names fail include/exclude patterns.
- Test methods lack annotations.
- JUnit engine is missing at runtime.
- Wrong test platform configured.
- Task filters exclude tests.
- Tags or include patterns exclude tests.
- The `test` task is absent from the executed pipeline.

### 9.6. Checking Discovery and Test Counts

When 0 tests are reported:
1. Verify the `test` task actually executed.
2. Verify `testClasses` produced outputs.
3. Inspect test source sets.
4. Check the test runtime classpath and engine.
5. Check `useJUnitPlatform` or the matching provider.
6. Inspect filters, tags, and naming.
7. Open HTML/XML reports.
8. Read Gradle logs at an appropriate verbosity level.

Never treat “BUILD SUCCESSFUL, 0 tests” as a passing test suite. That simply means the build found no tests within the current task's scope.

## 10. Complete Gradle and JUnit Jupiter Example

### 10.1. Project Configuration

File `build.gradle.kts`:

~~~kotlin
plugins {
    java
}

group = "com.example"
version = "1.0.0"

repositories {
    mavenCentral()
}

dependencies {
    implementation("com.example:pricing-core:1.4.0")

    testImplementation("org.junit.jupiter:junit-jupiter:5.11.4")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
    }
}

tasks.test {
    useJUnitPlatform()

    testLogging {
        events("passed", "skipped", "failed")
    }
}
~~~

This is an illustrative configuration:
- The `java` plugin creates standard Java source sets and tasks.
- `repositories` declares dependency sources.
- `implementation` provides libraries for production code.
- `testImplementation` supplies test APIs.
- `testRuntimeOnly` provides the launcher needed at runtime per configuration.
- `toolchain` requests Java 21 for tasks using the Java toolchain.
- `useJUnitPlatform` enables JUnit Platform.
- `testLogging` selects events printed to the console.

Projects may manage versions via a version catalog or dependency platform rather than hardcoding them directly in build scripts.

### 10.2. Production Code

File `src/main/java/com/example/PriceCalculator.java`:

~~~java
package com.example;

public class PriceCalculator {
    public int totalAfterDiscount(int subtotal, int discount) {
        if (subtotal < 0 || discount < 0 || discount > subtotal) {
            throw new IllegalArgumentException("Invalid amount");
        }
        return subtotal - discount;
    }
}
~~~

### 10.3. JUnit Tests

File `src/test/java/com/example/PriceCalculatorTest.java`:

~~~java
package com.example;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class PriceCalculatorTest {

    private final PriceCalculator calculator = new PriceCalculator();

    @Test
    void subtractsDiscountFromSubtotal() {
        assertEquals(800, calculator.totalAfterDiscount(1000, 200));
    }

    @Test
    void acceptsZeroDiscount() {
        assertEquals(1000, calculator.totalAfterDiscount(1000, 0));
    }

    @Test
    void rejectsDiscountGreaterThanSubtotal() {
        assertThrows(
            IllegalArgumentException.class,
            () -> calculator.totalAfterDiscount(1000, 1200)
        );
    }
}
~~~

These tests illustrate:
- Valid flow.
- Boundary value with zero discount.
- Invalid input.

### 10.4. Running Tasks

~~~text
./gradlew clean test
./gradlew test
./gradlew check
./gradlew build
~~~

- `clean test`: clears build outputs then runs tests and dependent tasks.
- `test`: runs the `test` task.
- `check`: runs the verification lifecycle.
- `build`: runs verification and assembly.

On Windows, `gradlew.bat` can be used instead of `./gradlew`. The Gradle Wrapper is preferred so projects pin their own Gradle distribution.

### 10.5. Expected Outcome

When tests run:
- Main sources are compiled.
- Test sources are compiled.
- JUnit Platform discovers Jupiter tests.
- Tests execute.
- Results are written to `test-results`.
- HTML reports are generated.

If any test fails, Gradle normally marks the `test` task as failed and the build command exits with a non-zero code. CI must preserve this status instead of continuing as though all tests passed.

## 11. Test Reports: Reading Results Properly

### 11.1. HTML Reports

With the Gradle Java plugin, HTML reports for the `test` task are typically located at:

~~~text
build/reports/tests/test/index.html
~~~

The report can display:
- Total tests.
- Passed/failed/skipped counts.
- Test classes and methods.
- Exceptions and stack traces.
- Execution times.
- Assertion failure details.

Paths may differ if a project configures another destination.

### 11.2. JUnit XML Reports

XML reports are usually saved under:

~~~text
build/test-results/test/
~~~

Each XML file represents results for a test group or test class depending on the runner. CI servers typically parse JUnit XML to:
- Display test results.
- Track history.
- Mark pipelines as failed.
- Link test failures to builds.

### 11.3. Distinguishing Compile Failures, Test Failures, and Infrastructure Failures

| Failure type | Symptoms | Investigation direction |
| --- | --- | --- |
| Compilation failure | Compiler reports syntax/type/classpath error | Sources, compiler, dependencies, and toolchain |
| Test failure | Tests ran, but assertions or test logic failed | Expected/actual, defects, data, and environment |
| Test discovery issue | `test` task runs with 0 or missing tests | Source sets, naming, filters, engines |
| Dependency resolution failure | Artifacts cannot be downloaded or resolved | Repositories, versions, network, credentials |
| Test infrastructure failure | Runner, container, or dependency unavailable | CI agents, services, quotas, network |
| Build configuration failure | Script/plugin/task graph error | Gradle DSL, plugin versions, and configuration |

A failed test is evidence of a deviation under the conditions run. A compilation failure is not a test failure; tests may not have executed at all. Reports must preserve the accurate status.

### 11.4. Do Not Ignore Test Failures

Settings like `ignoreFailures` can allow a build to proceed despite failing tests. Use this only when an explicit workflow tracks and handles the results; never use it to manufacture a green pipeline.

If test failures block releases, CI must return a failed status or an equivalent controlled state.

## 12. Reproducible Builds: Reproducing Results Between Local and CI

### 12.1. What Is a Reproducible Build?

A reproducible build enables identical sources, configuration, dependencies, and controlled environments to produce consistent results according to defined criteria.

Distinguish:
- **Repeatable execution:** re-running the same process yields equivalent test results.
- **Reproducible artifact:** identical inputs yield identical artifacts by definition, potentially byte-for-byte.
- **Hermetic build:** minimizes undeclared or uncontrolled external dependencies.

Not every project requires byte-for-byte reproducibility in every task, yet variables capable of altering outcomes must be controlled.

### 12.2. Gradle Wrapper

Repositories should commit:
- `gradlew`.
- `gradlew.bat`.
- `gradle/wrapper/gradle-wrapper.jar`.
- `gradle/wrapper/gradle-wrapper.properties`.

The wrapper ensures developers and CI run the project-specified Gradle version rather than expecting each machine to install an arbitrary version.

### 12.3. Locking Dependency Versions

Practices:
- Use explicit versions or a managed version catalog.
- Enable dependency locking when needed.
- Review lockfiles during upgrades.
- Use dependency verification per policy.
- Avoid dynamic versions.
- Use only trusted repositories.
- Track plugin versions.

Example enabling dependency locking:

~~~kotlin
dependencyLocking {
    lockAllConfigurations()
}
~~~

Then generate or update lock state using the project's appropriate task and review changes in source control. Never commit unverified lockfiles.

### 12.4. Java Toolchain

Compiler and runtime versions can alter outcomes. A Java toolchain explicitly configures the Java version used for compilation and testing.

~~~kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
    }
}
~~~

CI must be able to supply or download the toolchain per policy. Verify vendor, version, and toolchain configuration if required by the project.

### 12.5. Controlling the Environment

Factors to watch:
- Locale.
- Timezone.
- Encoding.
- File path behavior.
- Environment variables.
- System properties.
- Clocks and random seeds.
- Network endpoints.
- Feature flags.
- Container/image versions.
- Database migration versions.

Never let tests implicitly rely on a developer machine's local timezone or file paths.

### 12.6. Incremental Builds and Build Cache

Gradle can skip tasks if inputs/outputs appear unchanged or restore outputs from the cache.

This speeds up builds, provided tasks declare inputs and outputs accurately. If a custom task reads a file without declaring it as an input, Gradle may erroneously mark it `UP-TO-DATE`.

When investigating discrepancies:
- Run `clean` to verify from clean outputs.
- Compare incremental vs. clean builds.
- Inspect task inputs/outputs.
- Check cache keys and configuration.
- Do not blindly purge caches before collecting evidence.

### 12.7. Build Scans and Diagnostic Data

Gradle Build Scans or equivalent reports help inspect:
- Task execution.
- Dependency resolution.
- Task timings.
- Build environment.
- Cache behavior.
- Failure details.

Sharing build scans must adhere to organizational security policies because they can expose environment details or project metadata.

## 13. Integrating Builds and Tests into CI

### 13.1. CI Must Run the Right Lifecycle Task

A basic Java pipeline needs to:
1. Check out source code.
2. Install or select the right JDK.
3. Validate the Gradle Wrapper.
4. Run tests or verification tasks.
5. Archive XML/HTML reports even when tests fail.
6. Package artifacts if preceding steps meet criteria.
7. Return the accurate exit status.

If the goal is running unit tests, `./gradlew test` may suffice. To run full Java plugin verification, use `check` or `build` per project policy.

### 13.2. GitHub Actions Example

~~~yaml
name: Java verification

on:
  push:
  pull_request:

jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Set up JDK
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"

      - name: Validate Gradle Wrapper
        uses: gradle/actions/wrapper-validation@v4

      - name: Run tests
        run: ./gradlew clean test

      - name: Upload test reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: test-reports
          path: |
            **/build/reports/tests/**
            **/build/test-results/**
~~~

Illustrative example. In real projects:
- Choose action versions according to maintenance and security policy.
- Ensure the JDK is compatible with the Gradle wrapper.
- Configure least-privilege permissions.
- Avoid printing secrets to logs.
- Add Gradle caching if configured safely.
- For multi-project builds, verify artifact patterns capture reports across all modules.

### 13.3. Preserving Reports Even When Tests Fail

The report-upload step normally needs an always-run condition, such as `if: always()`. Uploading only when the job succeeds discards the very evidence needed when tests fail.

However, uploading reports must never turn a failing exit code into success. The pipeline must preserve:
- Job status.
- Test report artifacts.
- Logs.
- Build metadata.

### 13.4. Splitting Stages by Duration and Risk

A pipeline can separate:
- Fast compilation and unit tests.
- Static analysis and checks.
- Integration tests.
- API/UI tests.
- Scheduled or release-gate performance/resilience tests.
- Packaging and artifact publishing.

Avoid configurations where a skipped stage still lets an overall summary claim all tests finished.

### 13.5. Parallel Execution

Gradle can execute tasks in parallel at the project or test-process level depending on settings. Parallel tests require:
- Isolated data.
- Dedicated resources.
- No order dependencies.
- Non-conflicting ports and file paths.
- Safe cleanup.
- Concurrency suited to quotas.

Increasing worker counts can speed up CI, yet can also overload dependencies and introduce flakiness.

## 14. Useful Gradle Commands for Testers

| Goal | Command | Notes |
| --- | --- | --- |
| List tasks | `./gradlew tasks` | Common tasks |
| List all tasks | `./gradlew tasks --all` | Includes less common tasks |
| Run tests | `./gradlew test` | Default test source set |
| Run verification | `./gradlew check` | Verification lifecycle |
| Run build | `./gradlew build` | Verification and assembly |
| Clean then test | `./gradlew clean test` | Verify from clean state |
| Inspect dependencies | `./gradlew dependencies` | Can specify a configuration |
| Analyze dependency | `./gradlew dependencyInsight --dependency junit-jupiter --configuration testRuntimeClasspath` | Inspect source and version |
| Preview planned tasks | `./gradlew test --dry-run` | Does not execute task actions |
| Verbose logs | `./gradlew test --info` | Useful for troubleshooting |
| Run one test class | `./gradlew test --tests com.example.PriceCalculatorTest` | Filter by class name |
| Run one test method | `./gradlew test --tests com.example.PriceCalculatorTest.subtractsDiscountFromSubtotal` | Filter by method |

Exact filtering depends on the framework and Gradle version. For parameterized or dynamic test names, inspect how the runner displays descriptors.

On Windows, `gradlew.bat` accepts the same arguments.

## 15. Common Configuration Mistakes and Fixes

| Mistake | Symptom | Investigation/remedy |
| --- | --- | --- |
| Running only `assemble` in CI | Green build with no tests | Call `test`, `check`, or `build` as required |
| Test sources in wrong directory | 0 tests or tests not compiled | Check `sourceSets` and `testClasses` |
| Missing JUnit Engine | Tests compile but discovery fails | Check `testRuntimeClasspath` |
| Missing `useJUnitPlatform` | JUnit Jupiter does not run as expected | Configure `tasks.test.useJUnitPlatform()` |
| Placing JUnit in `implementation` | Test dependencies leak into production | Use `testImplementation`/`testRuntimeOnly` |
| Declaring only JUnit API | Annotations compile but runtime lacks engine | Add engine/platform per configuration |
| Dynamic versions | Today's build differs from earlier builds | Pin versions and review dependency updates |
| Wrong Java toolchain | Compiles locally, fails in CI | Configure and install consistent JDKs |
| Filters exclude tests | Subset of tests never runs | Check include/exclude, tags, and `--tests` |
| Custom task not wired to `check` | Build runs yet skips integration tests | Attach task to lifecycle via `dependsOn` where appropriate |
| Custom task lacks inputs/outputs | Incremental build wrongly skips task | Declare task inputs/outputs accurately |
| Reports uploaded only on success | Evidence lost when tests fail | Upload reports with an `always` condition |
| Uncontrolled `ignoreFailures` | Green pipeline despite failing tests | Preserve exit status and track explicit exceptions |
| Parallel runs with shared data | Race conditions and flakiness | Isolate fixtures, accounts, ports, and cleanup |
| Trusting IDE results alone | Passes locally, differs in CI | Run Gradle Wrapper from terminal and in CI |

## 16. Hands-On Exercise: Investigating a Green Build with Zero Tests

### Context

A Java project has:
- Production code in `src/main/java`.
- Tests in `qa/unit`.
- JUnit Jupiter 5.
- Gradle Wrapper.
- A CI pipeline running `./gradlew assemble`.
- A developer running tests from the IDE and seeing them pass.
- No test results in CI reports.
- A team goal to integrate both unit tests and integration tests.

### Tasks

1. Explain why `assemble` does not prove tests ran.
2. Check whether the `test` source set points to `qa/unit`.
3. Identify dependencies needed for JUnit API and engine.
4. Configure the test task to use JUnit Platform.
5. Identify classpaths required for test compilation and runtime.
6. Design an `integrationTest` source set/task or explain why a dedicated task is warranted.
7. Choose the lifecycle task for CI to execute unit tests and integration tests.
8. Identify HTML/XML reports to archive.
9. Explain how to guarantee local and CI builds use the same Gradle and Java versions.
10. Propose a check ensuring CI does not report Pass when test discovery unexpectedly yields 0 tests.

### Suggested Analysis

**1. `assemble` vs. `test`**

`assemble` focuses on producing artifacts. With the Java plugin, `test` belongs to the verification lifecycle; `build` combines `check` and `assemble`. Because the pipeline invokes `assemble`, there is no request to run tests.

**2. Source sets**

Because tests live in `qa/unit`, declare that path in `sourceSets.test.java` and verify `testClasses` outputs.

**3. Dependencies**

Use `testImplementation` for JUnit Jupiter API/aggregate dependencies; ensure the engine and launcher are on the test runtime classpath according to the Gradle/JUnit versions.

**4. Test platform**

Configure `tasks.test { useJUnitPlatform() }`.

**5. Classpath**

Test compile requires main outputs and test compile dependencies. Test runtime requires main outputs, test outputs, main/test runtime dependencies, and engines.

**6. Integration tests**

Create a separate source set and `Test` task if integration tests need different dependencies, environments, or timeouts. Ensure the task is wired into `check` if release gates require it.

**7. CI task**

Run `check` or `build` per policy; if separate integration tests are needed, wire the task into the lifecycle or invoke it explicitly in the pipeline.

**8. Reports**

Archive `build/reports/tests` and `build/test-results` across all modules; upload even when tasks fail.

**9. Reproducibility**

Commit the Wrapper, configure Java toolchains, lock dependencies where needed, use explicit versions, and verify environment configuration.

**10. Zero-test guard**

Check test counts in reports or use a CI assertion/script per project conventions to catch anomalies. Do not assume every module task must have at least one test if some modules contain none; define expectations by module or suite.

## 17. Self-Check Questions

**Question 1.** How does a build tool differ from a test framework?

**Answer:** A build tool orchestrates dependencies, compilation, tasks, test execution, and artifacts. A test framework provides the API, model, and engine for writing, discovering, and executing tests.

**Question 2.** What is a source set?

**Answer:** A group of sources and resources managed by the build system as a unit, with its own outputs, classpaths, and configurations.

**Question 3.** Why might tests compile cleanly yet fail to run?

**Answer:** A test engine or launcher may be missing at runtime, the right platform may not be enabled, filters may exclude tests, or the test task is not included in the requested task graph.

**Question 4.** How does `testImplementation` differ from `implementation`?

**Answer:** `testImplementation` supplies dependencies to the test source set; `implementation` supplies dependencies to production components. Proper separation prevents leaking test frameworks unnecessarily into production runtime/APIs.

**Question 5.** How do `test` and `check` differ?

**Answer:** `test` executes the default test source set; `check` is the verification lifecycle task, typically depending on `test` and other verification tasks.

**Question 6.** Does `assemble` run tests by default?

**Answer:** With the Java plugin, `assemble` focuses on building artifacts and does not automatically require tests. `build` combines `check` and `assemble`.

**Question 7.** What does the test runtime classpath require?

**Answer:** Main outputs, test outputs, production/test runtime dependencies, and the required test engine/launcher.

**Question 8.** How does the Gradle Wrapper support reproducibility?

**Answer:** It specifies the Gradle distribution for the repository so local machines and CI use the exact configured Gradle version.

**Question 9.** Why must XML reports be archived even when tests fail?

**Answer:** Reports contain test results and evidence needed for investigation; a failing pipeline does not diminish the report's value.

**Question 10.** What does `BUILD SUCCESSFUL` with 0 tests mean?

**Answer:** The task graph completed without error, yet no tests were discovered within that task/configuration scope. Investigate source sets, engines, filters, and invoked tasks before concluding the test suite passed.

## 18. Summary

Build tools form the orchestration backbone for compiling and executing tests. To understand and use them effectively:

- Build tools manage sources, resources, dependencies, toolchains, task graphs, test execution, reports, and artifacts.
- Source sets define groups of sources/resources, outputs, and configurations; the Java plugin typically creates `main` and `test`.
- Dependency resolution selects libraries according to configurations, repositories, versions, constraints, and transitive dependencies.
- Compile classpath, test compile classpath, and test runtime classpath serve distinct stages.
- Tasks `compileJava`, `classes`, `compileTestJava`, `testClasses`, and `test` form the preparation and execution chain for tests.
- JUnit Jupiter needs the API to compile tests and the matching engine/platform for discovery and execution.
- `test`, `check`, `assemble`, and `build` serve different purposes; running `assemble` does not prove tests ran.
- Test discovery depends on source sets, outputs, naming/filters, engines, and the runtime classpath.
- HTML/XML reports are essential evidence; archive them even when pipelines fail.
- Gradle Wrapper, Java toolchains, dependency locking, explicit versions, and controlled environments make builds reproducible.
- CI must run the proper lifecycle task, preserve exit status, detect unexpected zero-test runs, and archive reports.
- When troubleshooting errors, distinguish compilation failures, dependency failures, discovery issues, test failures, and infrastructure failures.

**Practical rule:** before trusting a `BUILD SUCCESSFUL` line, verify which tasks actually ran, which tests were discovered, which engine and classpath were used, how many tests produced results, and where reports are stored. A trustworthy build accounts for both how artifacts are built and the testing evidence backing them.
