# How JUnit Platform, Test Engines, and Launchers Relate

When running Java tests from an IDE, Gradle, Maven, or the command line, learners often see that the same test class can be executed from multiple places. This easily creates the impression that the IDE or build tool directly understands the `@Test` annotation and runs each method on its own. In modern JUnit architecture, test discovery and execution are split across **JUnit Platform**, **TestEngine**, and the **launcher tool (launcher client or test runner integration)**.

These three main roles can be pictured as follows:

- **JUnit Platform** provides the foundation and contracts for discovering tests, building a test plan, orchestrating execution, and reporting events.
- **TestEngine** understands a specific test model, finds matching tests, and executes them. For example, the Jupiter Engine runs tests written with JUnit Jupiter; the Vintage Engine supports JUnit 3/4 tests.
- **Launcher tools** such as an IDE, Gradle, Maven Surefire, or ConsoleLauncher build the execution request, invoke the JUnit Platform Launcher, and display results in a form suitable for that environment.

The three components work together so that a command like `./gradlew test` can locate the right tests, select the corresponding engine, run the tests, and return results to CI. Understanding this boundary helps diagnose failures such as "no tests found", "engine not loaded", "passes in IDE but does not run in CI", or "tests compile successfully but are not executed".

## 1. Architecture Overview

JUnit is organized into components with distinct responsibilities. In common JUnit 5 terminology, **JUnit Platform** is the foundation layer, **JUnit Jupiter** is the next-generation test programming model, and **JUnit Vintage** supports running legacy JUnit tests on top of the Platform. `TestEngine` is the extension point that enables the Platform to run multiple test models.

| Component | Role | Examples |
|---|---|---|
| JUnit Platform | Shared infrastructure for discovery, execution, test plans, listeners, and tool integration | Platform Launcher, Engine API, ConsoleLauncher |
| TestEngine | Plugin that understands a test framework or model and performs discovery/execution | Jupiter Engine, Vintage Engine, third-party engines |
| Launcher | API that coordinates engines for a discovery request and dispatches execution events | `Launcher`, `LauncherFactory`, `LauncherDiscoveryRequest` |
| Launcher tool / integration | Provides test selection, configuration, run commands, UI, and reporting | IntelliJ IDEA, Eclipse, Gradle Test, Maven Surefire, ConsoleLauncher |
| Test API | Annotations and APIs used by test authors | `@Test`, `@BeforeEach`, `Assertions`, `@ParameterizedTest` |

Key point to remember: `@Test` belongs to the Jupiter API; the Jupiter Engine understands this annotation. The Platform Launcher does not directly interpret every framework's annotations on its own. The Launcher sends requests to discovered engines; each engine handles the tests belonging to the model it supports.

## 2. JUnit Platform: The Shared Foundation Layer

JUnit Platform is the foundation for external tools to communicate with test engines. It defines essential contracts so tests can be discovered and executed consistently from an IDE, build tool, or Java program.

Common parts of the Platform include:

- **TestEngine API:** the contract an engine implements to register with the Platform, discover tests, and execute the descriptor tree.
- **Launcher API:** the API used by launcher tools or integrating applications to submit discovery requests, build a test plan, and orchestrate execution.
- **ConsoleLauncher:** a command-line interface for discovering and running tests via the Platform.
- **Suite support:** a mechanism to declare and run test suites through the Platform, typically provided by the suite engine and corresponding suite annotations.
- **Reporting and listener API:** event and data structures for tools to collect test statuses, errors, reporting entries, and aggregated results.

The Platform prevents IDEs and build tools from having to build a separate mechanism for every test framework. When a compatible engine exists, tools can use the same contract to discover and run tests.

The Platform does not replace the test framework. It provides the orchestration and integration layer; rules such as `@BeforeEach`, `@ParameterizedTest`, the extension model, and how Jupiter assertions are interpreted belong to Jupiter's API and engine.

## 3. TestEngine: The Plugin That Understands and Runs a Test Model

**TestEngine** is the central extension point of the JUnit Platform. Each engine is responsible for recognizing tests of its model, building a test descriptor tree, and executing the corresponding nodes.

An engine typically performs two phases:

1. **Discovery:** reads the discovery request, applies appropriate selectors/filters, and builds a `TestDescriptor` tree describing the executable containers and tests.
2. **Execution:** receives a selected descriptor tree, executes nodes according to the engine's rules, and sends statuses and events back to the Platform.

Each engine has its own ID so the Platform and tools can filter or identify it. Some common engines:

| Engine | Test model | When to use |
|---|---|---|
| `junit-jupiter` | JUnit Jupiter | Tests using `org.junit.jupiter.api.Test`, Jupiter lifecycle annotations, parameterized tests, and the extension model. |
| `junit-vintage` | JUnit 3 and JUnit 4 | The project still has legacy tests and wants to run them through the JUnit Platform. |
| `junit-platform-suite` | Suites declared with the JUnit Platform Suite API | Grouping and launching test sets using suite annotations. |
| Third-party engines | Test model specific to that framework | When the project uses a framework that provides a compatible `TestEngine`. |

The Jupiter Engine is not an IDE or a build tool. It is the runtime component that executes Jupiter tests. Similarly, the Vintage Engine is not a set of test cases; it is the engine that enables the Platform to run legacy JUnit model tests.

A project can have multiple engines on the test runtime classpath. The Platform can discover those engines within the same run. Engine filters can restrict execution to only Jupiter or Vintage if the tool and configuration allow it.

## 4. Test API and Engine Are Two Separate Dependencies

Test authors typically import annotations and assertions from an API. For tests to actually execute, the runtime needs the corresponding engine. Therefore, successful compilation does not guarantee that tests will be discovered and executed.

Example with Jupiter:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class PriceCalculatorTest {
    @Test
    void appliesDiscountToEligibleOrder() {
        int total = PriceCalculator.totalAfterDiscount(100_000, 10);

        assertEquals(90_000, total);
    }
}
```

`org.junit.jupiter.api.Test` and `Assertions` are the API used to compile the test. The Jupiter Engine is the runtime component that detects classes/methods according to Jupiter rules and executes them. The aggregator dependency `junit-jupiter` is commonly used to bring the required Jupiter components into a project; if dependencies are configured separately, ensure both the API and the engine are present on the proper classpaths.

With JUnit 4 tests, annotations are typically imported from `org.junit.Test`. To run this type of test via the Platform, the project needs the Vintage Engine along with the corresponding JUnit 4 dependency. Adding only the JUnit 4 API to the classpath does not automatically make the Jupiter Engine understand JUnit 4 tests.

## 5. Launcher: Orchestrating Discovery and Execution

The **JUnit Platform Launcher** is the API that launcher tools use to interact with engines. The Launcher receives a `LauncherDiscoveryRequest`, discovers tests from available engines, builds a `TestPlan`, and orchestrates execution.

Key concepts:

- **LauncherDiscoveryRequest:** the discovery request containing selectors, filters, and configuration parameters.
- **DiscoverySelector:** specifies where to look for tests, such as a package, class, method, or unique ID.
- **PostDiscoveryFilter:** filters descriptors after discovery, for example by tag or test/container type.
- **TestPlan:** the discovered test tree model containing executable nodes.
- **TestIdentifier:** identifies a node in the test plan, used to correlate events with a specific container or test.
- **TestExecutionListener:** receives start, finish, skip, failure, and reporting entry events.

The Launcher is a generic orchestrator. It does not need to know the details of how Jupiter executes `@BeforeEach` or how another engine interprets its own tests. It delegates the appropriate work to each engine and aggregates events at the Platform level.

## 6. Flow from Run Command to Results

When a user clicks Run in an IDE or runs `gradle test`, the integration tool translates selections and configuration into a Platform request. High-level flow:

```mermaid
flowchart TD
    A[IDE / Gradle / Maven / ConsoleLauncher] --> B[Create LauncherDiscoveryRequest]
    B --> C[JUnit Platform Launcher]
    C --> D[Discover TestEngines on runtime classpath]
    D --> E[Jupiter Engine]
    D --> F[Vintage Engine]
    D --> G[Other engines if present]
    E --> H[Discovery: TestDescriptor tree]
    F --> H
    G --> H
    H --> I[TestPlan after selectors and filters]
    I --> J[Launcher orchestrates execution]
    J --> K[Engines execute tests and containers]
    K --> L[TestExecutionListener receives events]
    L --> M[IDE view / XML report / Console / CI result]
```

Steps in sequence:

1. The user or pipeline selects the task, class, package, tag, or method to run.
2. The launcher tool creates a discovery request with selectors, filters, and configuration.
3. The Platform finds available engines on the runtime classpath, typically through Java's `ServiceLoader` engine registration mechanism.
4. Each engine receives the relevant portion of the discovery request and returns a descriptor tree.
5. The Platform aggregates discovery results into a `TestPlan`.
6. The Launcher orchestrates execution; engines execute selected containers and tests.
7. Engines send events to the Launcher; the tool's listeners collect statuses and errors.
8. The tool renders the results as an IDE view, console output, XML report, or CI job status.

The diagram is a conceptual model. Internal details such as per-engine discovery, unique ID handling, parallel execution, or how adapters receive events depend on the Platform, engine, and integration tool versions.

## 7. Discovery Request: Selecting Which Tests to Run

The Launcher does not necessarily run all tests on the classpath. It receives a request describing the scope and filtering rules.

**Selectors** determine where to find tests:

- Package selector: discover tests in a package.
- Class selector: discover a specific class.
- Method selector: select a specific method.
- Unique ID selector: select a node identified during a previous discovery or by a tool.
- Classpath root selector: find tests within a classpath location.

**Filters** narrow down the selected scope:

- Engine filter: include only engines with specified IDs or exclude other engines.
- Tag filter: include/exclude tags, such as running only `smoke` or excluding `slow`.
- Class name filter: select classes by name patterns supported by the tool.
- Other filters depending on the tool and API.

For example, a discovery request might select package `com.example.orders` and retain only tests tagged `smoke`. The Jupiter Engine then discovers matching tests in the package and applies the requested tag metadata.

This explains why a test can exist in source code yet not appear during execution: the package selector does not cover the class, the tag is excluded, the engine is filtered out, the class name does not match discovery rules, or the runtime classpath is missing the engine.

## 8. TestDescriptor and TestPlan

An engine describes test structure using a `TestDescriptor` tree. A descriptor can represent an engine, class, nested container, test method, or dynamic test. Descriptors have unique IDs to identify them in the tree.

The Platform uses discovery results to build a `TestPlan`, which is a unified view of discovered nodes. Tools can traverse the test plan to render the test tree in an IDE or decide how to report results.

Distinguish two common node types:

- **Container:** a node containing child nodes, such as an engine, test class, or nested test class. A container can have its own lifecycle and report an execution status.
- **Test:** a node representing a unit of testing with a final outcome such as successful, failed, or aborted.

Not every container is a test method, and the number of containers does not equal the number of assertions. When reading reports, inspect both test and container failures. For example, `@BeforeAll` or class-level setup can fail before test methods begin; the tool may report the error on the class container rather than on a specific test method.

## 9. TestExecutionListener and Execution Outcomes

`TestExecutionListener` allows tools to receive events during the test plan lifecycle. Common callbacks include:

- `testPlanExecutionStarted`: execution of a test plan begins.
- `executionStarted`: a test or container begins.
- `executionSkipped`: a node is skipped, optionally with a reason.
- `executionFinished`: a node finishes with a status and error details if any.
- `reportingEntryPublished`: the engine publishes additional reporting entries.
- `testPlanExecutionFinished`: the entire plan finishes.

Execution outcomes are typically represented by:

| Status | Meaning |
|---|---|
| `SUCCESSFUL` | The node completed execution successfully. |
| `FAILED` | The node failed execution; may include an exception or failure details. |
| `ABORTED` | The node was intentionally aborted or could not complete in a manner represented by the engine. |

`ABORTED` should not be automatically interpreted the same as `FAILED`. For example, an unmet assumption can cause a test to abort according to framework rules. Reporting tools may map this status to their own display format; understand the conventions of the report in use.

A listener is not necessarily where business expected results are decided. It receives events from engines and helps tools record outcomes. Assertions inside tests and engine rules determine whether a test succeeds, fails, or aborts.

## 10. Launcher Tools: IDE, Gradle, Maven, and ConsoleLauncher

These tools can launch the same tests through the Platform, but differ in how they configure runs, select tests, and present results.

| Tool | Role in the execution flow | When commonly used |
|---|---|---|
| IntelliJ IDEA / Eclipse | Integrated test runner in the IDE allowing execution by class/method/tag and interactive result viewing | Local development and debugging. |
| Gradle Test task | Build tool adapter configuring test runtime, engine/filter selection, and report generation | Builds, CI, and task-based test execution. |
| Maven Surefire | Plugin executing tests in the Maven lifecycle and integrating reporting | Maven builds and CI. |
| Maven Failsafe | Plugin commonly used for integration tests in the integration-test/verify phases | Separating integration tests from unit tests in the Maven lifecycle. |
| ConsoleLauncher | Command-line interface of the JUnit Platform | Running directly from terminal or scripts. |
| Launcher API in code | Java program constructing requests, invoking the Launcher, and receiving listener events | Internal test tooling or custom integrations. |

IDEs and build tools are not engines. They are clients or adapters of the Platform. ConsoleLauncher is not an engine either; it is a command-line application using the Launcher API.

An important operational point is that the runtime classpath can differ between an IDE and CI. An IDE may configure the test runtime on its own, whereas a build tool uses dedicated dependency scopes or plugins. Therefore, "works in the IDE" does not prove the pipeline has all required engine and launcher dependencies.

## 11. Dependency Configuration for Gradle

With Gradle, you need the API and engine of the framework you want to run, along with compatible versions across JUnit components. A BOM helps manage aligned component versions.

Example with Gradle Kotlin DSL:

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

`junitVersion` should be declared centrally in a version catalog or `gradle.properties` per project policy. `useJUnitPlatform()` instructs the Gradle Test task to use the JUnit Platform. The launcher runtime dependency ensures integrations have the proper Launcher components; check the guidance for your Gradle version since some versions or plugins may provide or align this dependency automatically.

If the project needs to run JUnit 4 tests via the Platform, add the Vintage Engine and JUnit 4 to the test runtime/compile classpath according to your project's dependency management setup:

```kotlin
dependencies {
    testImplementation("junit:junit:4.13.2")
    testRuntimeOnly("org.junit.vintage:junit-vintage-engine")
}
```

The example above assumes the BOM has already been declared in the earlier dependencies block. Keep the Vintage version compatible with the JUnit Platform/JUnit BOM in use; do not mix arbitrary versions.

## 12. Dependency Configuration for Maven

With Maven, declare the JUnit Jupiter API/engine via the aggregator dependency or corresponding artifacts, then use a Surefire version compatible with the JUnit Platform.

Basic configuration example:

```xml
<properties>
    <junit.version>YOUR_JUNIT_VERSION</junit.version>
    <maven-surefire.version>YOUR_SUREFIRE_VERSION</maven-surefire.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.junit</groupId>
            <artifactId>junit-bom</artifactId>
            <version>${junit.version}</version>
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
</dependencies>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <version>${maven-surefire.version}</version>
        </plugin>
    </plugins>
</build>
```

Replace the placeholders with versions selected and verified as compatible by the project. For integration tests, Maven Failsafe is usually configured separately to run in the appropriate phases. If JUnit 4 tests are needed, declare JUnit 4 and the Vintage Engine in the appropriate scopes; do not expect the Jupiter Engine to run legacy tests automatically.

Do not copy version numbers from another project without checking Java, Gradle/Maven, engine, and plugin requirements. Use a BOM or version catalog to avoid unintended version mismatches among Platform, Jupiter, and Vintage.

## 13. Running Tests via ConsoleLauncher

ConsoleLauncher provides a CLI interface on top of the JUnit Platform. It is useful for checking discovery and execution without depending on an IDE UI.

Conceptual command example:

```bash
java -jar junit-platform-console-standalone.jar execute \
  --select-package com.example.orders \
  --include-tag smoke \
  --details tree
```

The JAR filename here is a placeholder; use the artifact/version appropriate for your project. ConsoleLauncher requires the desired engines on the runtime classpath or inside the corresponding standalone bundle. `--select-package` selects the discovery scope; `--include-tag` filters by tag; `--details tree` requests tree-level result output as supported by your ConsoleLauncher version.

The CLI helps separate IDE integration issues from Platform discovery/runtime issues. If running via ConsoleLauncher also fails to find tests, inspect selectors, engine dependencies, classpath, and tags before investigating test logic.

## 14. Invoking the Launcher API from a Java Program

A Java program can construct a discovery request, invoke the Launcher, and register listeners. This approach is commonly used when building internal test tools or integrating results into a custom system.

Example with a Jupiter class:

```java
import org.junit.platform.launcher.Launcher;
import org.junit.platform.launcher.LauncherDiscoveryRequest;
import org.junit.platform.launcher.LauncherFactory;
import org.junit.platform.launcher.LauncherSession;
import org.junit.platform.launcher.core.LauncherDiscoveryRequestBuilder;
import org.junit.platform.launcher.listeners.SummaryGeneratingListener;

import java.io.PrintWriter;

import static org.junit.platform.engine.discovery.DiscoverySelectors.selectClass;
import static org.junit.platform.launcher.TagFilter.includeTags;

public class TestLauncherExample {
    public static void main(String[] args) {
        LauncherDiscoveryRequest request = LauncherDiscoveryRequestBuilder.request()
            .selectors(selectClass("com.example.orders.PriceCalculatorTest"))
            .filters(includeTags("smoke"))
            .build();

        try (LauncherSession session = LauncherFactory.openSession()) {
            Launcher launcher = session.getLauncher();
            SummaryGeneratingListener listener = new SummaryGeneratingListener();
            launcher.registerTestExecutionListeners(listener);
            launcher.execute(request);

            var summary = listener.getSummary();
            summary.printTo(new PrintWriter(System.out, true));
            summary.printFailuresTo(new PrintWriter(System.err, true));
        }
    }
}
```

The program needs `junit-platform-launcher`, the corresponding engines, and the test classes on the runtime classpath. The static selector/filter imports are provided by the corresponding Platform Engine/Launcher APIs. In a real integration application, manage `LauncherSession` if controlled session lifecycles and discovery resources are needed; do not repeatedly create launchers/sessions arbitrarily without closing resources as specified by your version's API.

This example illustrates the orchestration API. In most application projects, let Gradle, Maven, or the IDE handle launching; invoke the Launcher programmatically only when a specific integration requirement exists.

## 15. LauncherSession and Resource Lifecycle

`LauncherSession` provides a lifecycle scope for related discovery and execution operations. This API is useful for integration tools that need to initialize or release resources tied to a launcher session.

Distinguish:

- **Launcher:** the object orchestrating discovery and execution.
- **LauncherSession:** the scope managing the lifecycle of a launcher session and associated listeners.
- **TestPlan:** the discovered test model for a specific run request.
- **TestExecutionListener:** receives events during plan execution.

Do not confuse `LauncherSession` with the lifecycle of a test class or test method. `@BeforeAll`, `@BeforeEach`, `@AfterEach`, and `@AfterAll` belong to the Jupiter Engine's lifecycle model; `LauncherSession` belongs to the Platform's integration and orchestration layer.

## 16. Suite Engine and Grouping Tests

The JUnit Platform Suite Engine allows defining suites via annotations and running those suites through the Platform. It is an engine responsible for discovering and orchestrating tests selected into a suite.

Example:

```java
import org.junit.platform.suite.api.IncludeTags;
import org.junit.platform.suite.api.SelectPackages;
import org.junit.platform.suite.api.Suite;

@Suite
@SelectPackages("com.example.orders")
@IncludeTags("regression")
class OrderRegressionSuite {
}
```

The project needs the corresponding suite API and Suite Engine dependencies. The suite class acts as the entry point to group tests by package/tag; the tests inside are still executed by the appropriate engine such as Jupiter. The Suite Engine does not replace the Jupiter Engine.

## 17. Version Compatibility and Runtime Classpath

JUnit Platform, Jupiter, and Vintage are published as separate artifacts but require compatible versions. Some errors only surface at runtime because the compile classpath and test runtime classpath differ.

When managing dependencies:

- Use a JUnit BOM or version catalog to align JUnit artifact versions.
- Ensure engines are on the test runtime classpath, not just the API on the compile classpath.
- Verify the Gradle/Maven plugin supports running the JUnit Platform.
- Avoid having multiple versions of `junit-platform-*` or engines present unintentionally.
- When upgrading JUnit, check Java requirements and IDE/build plugin compatibility.
- If running multiple engines in parallel, define engine filters and tag filters clearly so tests are not accidentally omitted.

Do not add Vintage if the project only has Jupiter tests. Do not add Suite Engine if the suite API is not used. Only include engines for test models the project actually uses.

## 18. Diagnosing When Tests Are Not Discovered or Not Executed

When tests do not appear or CI reports zero tests, inspect layer by layer to locate the exact break point:

| Symptom | Layer to inspect | Diagnostic question |
|---|---|---|
| Tests compile but do not appear | Engine / runtime classpath | Is the Jupiter/Vintage Engine present at runtime? |
| JUnit 4 tests are not executed | Vintage Engine | Does the project have JUnit 4 and a compatible Vintage Engine? |
| "No tests found" | Discovery request | Does the selector point to the right package/class/method? Is the class compiled to test output? |
| Some tests are omitted | Filters | Do tag, engine, class name, or method filters exclude them? |
| Runs in IDE but not in CI | Tool integration / classpath | Are plugins, JDK, test tasks, and runtime dependencies identical? |
| Engine not found | Engine registration | Is the engine JAR on the runtime classpath and discoverable? |
| Suite class does not run | Suite API / engine | Are both the Suite API and Suite Engine present? |
| `NoSuchMethodError` or `ClassNotFoundException` | Version alignment | Are Platform/Jupiter/engine artifacts mismatched in version or missing dependencies? |
| Container/class setup fails before test methods | Engine lifecycle / test setup | Is there an error in `@BeforeAll`, an extension, or a container callback? |

A useful verification sequence:

1. Confirm the test class is compiled into the test output directory.
2. Confirm annotations are imported from the right framework (`org.junit.jupiter.api.Test` vs. `org.junit.Test`).
3. Inspect the dependency tree / runtime classpath to verify the engine.
4. Check that the task/plugin is configured to use the JUnit Platform.
5. Run a specific class with a different tool such as ConsoleLauncher to separate discovery errors from adapter issues.
6. Check selectors, tag filters, engine filters, and naming conventions.
7. Check discovery reports and errors in container/lifecycle callbacks.

Do not rush to rename methods or add random annotations before knowing which engine is loaded. Mismatches among API, engine, and launcher are often the root cause of tests not running.

## 19. End-to-End Example: Same Suite Running Locally and in CI

Suppose a project has Jupiter tests in package `com.example.orders`, some legacy JUnit 4 tests in `com.example.legacy`, and a tag-based regression suite.

1. **Declare test APIs:** new code uses the Jupiter API; legacy tests continue using the JUnit 4 API.
2. **Declare engines:** the Jupiter Engine runs new tests; the Vintage Engine lets the Platform discover and run legacy tests.
3. **Configure build tool:** the Gradle Test task enables `useJUnitPlatform()`; engine dependencies are placed on the runtime classpath.
4. **Discovery:** developers select a package or class in the IDE; CI runs the suite/tags per the configured task.
5. **Orchestration:** the Platform Launcher builds a `TestPlan` from available engines and executes selected nodes.
6. **Event collection:** IDE or Gradle listeners receive test start/finish/failure events and produce UI views or XML reports.
7. **Investigating differences:** if the IDE runs legacy tests but CI skips them, check the Vintage Engine and CI runtime dependencies before modifying test code.

When the layers are configured consistently, the same test suite can run from the IDE, command line, and CI while preserving identical discovery/execution semantics. Remaining differences usually lie in selectors, filters, environment, JDK, or adapter configuration and should be recorded in run metadata.

## 20. Common Misconceptions

- **Treating JUnit Platform as a test engine:** the Platform orchestrates and provides contracts; engines are what understand and execute a specific test model.
- **Treating Jupiter API as the engine:** annotations enable compiling tests; the Jupiter Engine handles discovery and execution.
- **Treating the IDE or Gradle as the engine:** they integrate with the Platform Launcher and render results.
- **Assuming adding the JUnit API is enough:** without an engine on the runtime classpath, tests may compile but never run.
- **Assuming Jupiter runs JUnit 4 tests:** JUnit 4 tests require the Vintage Engine when executed through the Platform.
- **Treating ConsoleLauncher as an engine:** it is a CLI frontend that uses the Platform Launcher.
- **Confusing TestPlan with test results:** `TestPlan` describes the discovered test tree; results appear in execution events.
- **Inspecting only test methods:** container or lifecycle setup failures can happen before any method starts.
- **Mixing dependency versions:** incompatible Platform, Jupiter, Vintage, and launcher versions can cause runtime failures.
- **Blaming test code when selectors/filters are wrong:** valid code can be deselected by filters or selectors.

## 21. Checklist for Configuring and Operating JUnit Platform

**Dependencies and engines**

- [ ] Identify the test framework in use: Jupiter, JUnit 4, or another framework.
- [ ] Correct API present to compile tests.
- [ ] Corresponding `TestEngine` present on the runtime classpath.
- [ ] Add Vintage or Suite Engine only when the project requires them.
- [ ] Align versions with a BOM/version catalog and verify JDK compatibility.

**Launcher and runner tools**

- [ ] Gradle/Maven/IDE configured to use JUnit Platform where required.
- [ ] Launcher dependency/runtime integration matches the tool version.
- [ ] Selectors target the right packages/classes/methods.
- [ ] Tag and engine filters do not exclude tests unintentionally.
- [ ] Ability to run a specific test with a standalone tool when diagnosing issues.

**Discovery, execution, and reporting**

- [ ] Tests are discovered in the `TestPlan`.
- [ ] Distinguish containers from test methods when reading reports.
- [ ] Listeners/reports capture start, finish, skip, and failure events.
- [ ] Container-level setup/lifecycle errors are investigated.
- [ ] Build, JDK, engine, config, and run ID are recorded for reproducibility.

When JUnit Platform, `TestEngine`, and launcher tools are clearly distinguished, operating JUnit becomes much more predictable. The Platform provides the shared protocol, engines understand and execute each test model, and the IDE or build tool constructs requests and displays results. Checking runtime dependencies, discovery requests, filters, and integration versions helps teams quickly find why tests are not discovered and ensures the same suite runs consistently across developer machines and CI/CD.
