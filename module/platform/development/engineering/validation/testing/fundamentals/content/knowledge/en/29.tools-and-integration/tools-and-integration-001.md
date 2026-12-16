# Distinguishing Test Frameworks, Runners, Assertion Libraries, and Reporting Tools

A Java project might use JUnit to write tests, Maven to run tests, AssertJ to verify results, and Allure to generate readable reports. These four components often appear together, yet they do not perform the same job. JUnit provides the test programming model and test lifecycle; Maven Surefire integrates test discovery and execution into the build; AssertJ provides expressive ways to state true/false conditions; and Allure collects results along with execution steps and attachments to produce reports.

If a team calls everything a “test framework,” configuration and failure investigation easily get confused. Tests not being discovered may be a runner or engine issue. An incorrect assertion is a test failure. A missing report may be caused by an adapter, artifact format, or publish step. Each layer needs to be understood separately so you know where a failure occurred and which component to inspect.

**Test frameworks, runners, assertion libraries, and reporting tools are distinct roles in the same execution chain.** One product can fulfill multiple roles, and a single role can be provided by several libraries or plugins. What matters is understanding the responsibilities, connection interfaces, and artifacts that each component produces.

This lesson belongs to the **Tools and Integration** chapter of the **VALIDATION_TESTING_FUNDAMENTALS** module. The content uses Java, JUnit Jupiter, Maven Surefire, AssertJ, and Allure as examples to explain architecture, configuration, adapters/plugins, reporting, selection criteria, and how to troubleshoot integration failures.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish a test framework, test runner, assertion library, and reporting tool.
2. Explain each component's responsibilities and how they exchange data.
3. Describe the pipeline from test compilation, discovery, and execution to assertion, artifact generation, and report publishing.
4. Identify the roles of JUnit Platform, Jupiter API, Jupiter Engine, and Maven Surefire in a Java project.
5. Write JUnit tests and use JUnit or AssertJ assertions.
6. Configure a runner in Maven or Gradle to execute tests.
7. Explain how adapters, extensions, engines, and plugins connect tools together.
8. Distinguish test results, JUnit XML, logs, attachments, and HTML reports.
9. Select tools based on language, test type, integration capability, diagnosability, and maintenance cost.
10. Investigate issues such as undiscovered tests, incompatible engines, skipped assertions, or unpublished reports.
11. Integrate a minimal test pipeline and verify its output artifacts.

## 2. Four Roles in a Testing System

| Component | Question it answers | Primary responsibility | Examples |
|---|---|---|---|
| Test framework | How are tests written and organized? | API, annotations, lifecycle, fixtures, extensions, and test model | JUnit Jupiter, TestNG, NUnit, pytest |
| Test runner | Which tests are found and when are they executed? | Discovery, selection, launching, orchestration, and result collection | JUnit Platform Launcher, Maven Surefire, Gradle Test, IDE runner |
| Assertion library | Which conditions are considered true? | Expected/actual comparison, property checks, and failure reporting | JUnit Assertions, AssertJ, Hamcrest |
| Reporting tool | How are results presented and analyzed? | Aggregating results, execution steps, logs, attachments, history, and reports | Allure Report, Surefire reports, CI reports |

Roles can overlap. For instance, JUnit Jupiter provides both a test-authoring API and an assertion API. Maven Surefire is both a build-tool plugin and a test execution integrator. A CI server can display JUnit XML without being a test runner. When analyzing a system, identify the role being discussed rather than relying solely on product names.

## 3. Test Framework: Where Tests Are Described and Organized

A **test framework** provides the programming model so developers write tests according to a consistent convention. A framework typically defines:

- How to mark a test method or test function.
- Lifecycle hooks before and after each test, and before and after a class/suite.
- How to prepare fixtures and dependencies.
- How to organize test suites, groups, tags, or categories.
- How to run parameterized tests and conditional tests.
- How to extend behavior via extensions, hooks, fixtures, or plugins.
- How to report pass, fail, skipped, or aborted status to the execution platform.

The framework separates the description of the behavior under test from the mechanics of launching processes and presenting reports.

### 3.1. Example with JUnit Jupiter

JUnit Jupiter is the programming model of JUnit 5. Tests use annotations such as `@Test`, `@BeforeEach`, `@AfterEach`, and `@ParameterizedTest`.

~~~java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class PriceCalculatorTest {
    private PriceCalculator calculator;

    @BeforeEach
    void setUp() {
        calculator = new PriceCalculator();
    }

    @Test
    void addsShippingFeeToDiscountedSubtotal() {
        int actual = calculator.total(800_000, 30_000, 10);

        // The assertion is shown in the next section.
    }
}
~~~

JUnit manages recognizing annotations, creating test instances according to the lifecycle, invoking setup and teardown, and passing results to the execution platform. The test method still needs an assertion to verify the expected result.

### 3.2. A Framework Does Not Necessarily Provide Every Tool

A framework may provide basic assertions, yet a team may still choose a dedicated assertion library. Nor does a framework necessarily generate rich HTML reports on its own or retain history across builds.

For example:

- JUnit provides annotations, lifecycle, and JUnit Assertions.
- AssertJ adds fluent assertions to express conditions more readably.
- The Allure JUnit adapter collects results and steps to build reports.
- Surefire connects tests to the Maven lifecycle and generates results compatible with CI tools.

### 3.3. Framework and Test Types

A framework may suit some test types better than others. JUnit can structure unit tests, integration tests, and some end-to-end tests; however, the framework does not create integration environments on its own. Database, browser, or message broker tests still require appropriate fixtures, containers, drivers, services, or test doubles.

Do not pick a framework just because it has convenient annotations. Consider resource management, parallel testing, parameterization, timeouts, extensions, and runner integration.

## 4. Test Runner: Discovering and Executing Tests

A **test runner** orchestrates running tests. Depending on the architecture, a runner can:

- Identify test source sets or directories.
- Find tests matching naming conventions, annotations, tags, or filters.
- Select an engine capable of executing the tests.
- Initialize the execution environment and pass configuration.
- Coordinate sequential or parallel test execution.
- Collect results and errors.
- Export result data to reporting adapters or build tools.

The runner answers the question: “In this run, which tests were actually executed?”

### 4.1. A Runner and a Framework Are Not the Same

A class with a `@Test` annotation is not guaranteed to run. The runner must locate the class, choose the right engine, and invoke the corresponding framework.

If the runner does not pick up the right test source set or a filter excludes tests from the suite, the test method will not be called. In that case, adding assertions to the test will not solve the problem.

### 4.2. Runner Examples in Java

In the JUnit 5 ecosystem:

- **JUnit Platform** provides the launching foundation and communicates with test engines.
- **JUnit Jupiter Engine** executes tests written with the Jupiter programming model.
- **Maven Surefire** integrates test execution into the Maven lifecycle.
- **Gradle Test task** integrates test execution into Gradle.
- **IDE runners** allow running tests directly from the IDE.

The JUnit Platform Console Launcher can also launch tests from the command line. It is an alternative runner option compared to Maven or Gradle.

### 4.3. What Is an Engine?

In JUnit Platform, a test engine is a component that understands a specific test model and provides discovery and execution capabilities for it. The Jupiter Engine runs JUnit Jupiter tests. The Vintage Engine supports running JUnit 3/4 tests within the JUnit Platform environment when a project needs backward compatibility.

An engine is not synonymous with a runner:

- The runner/launcher orchestrates the test session.
- The engine understands how to discover and execute tests belonging to the corresponding framework.

If multiple engines are present, the platform can select the appropriate engine for each test type.

## 5. Assertion Library: Checking Expected vs. Actual

An **assertion library** provides an API to express the conditions a test must verify. An assertion takes an actual value, compares it with an expected value, or checks a property. When the condition is not met, it raises an assertion failure so the runner records the test as failed.

Good assertions should:

- Verify the right behavior according to the requirement or contract.
- Use an expected value independent of the actual value.
- Show both expected and actual values whenever possible.
- Provide a helpful failure message for investigation.
- Not ignore important state or side effects.

### 5.1. JUnit Assertions

JUnit Jupiter includes basic assertions:

~~~java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class PriceCalculatorTest {
    private final PriceCalculator calculator = new PriceCalculator();

    @Test
    void calculatesOrderTotal() {
        int actual = calculator.total(800_000, 30_000, 10);

        assertEquals(750_000, actual, "shipping fee must not be discounted");
    }

    @Test
    void rejectsNegativeAmount() {
        assertThrows(
            IllegalArgumentException.class,
            () -> calculator.total(-1, 0, 0)
        );
    }
}
~~~

JUnit Assertions are an assertion API belonging to JUnit Jupiter. They are called inside test methods; they do not require enabling Java language assertions via the `-ea` JVM flag.

### 5.2. AssertJ: Fluent Assertions

AssertJ is a standalone assertion library with a fluent syntax:

~~~java
import org.junit.jupiter.api.Test;
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@Test
void confirmsBooking() {
    BookingResult result = bookingService.confirm("BKG-101");

    assertThat(result.status()).isEqualTo(BookingStatus.CONFIRMED);
    assertThat(result.ticketId()).isNotBlank();
    assertThat(result.total()).isEqualTo(750_000);
}

@Test
void rejectsNegativeAmount() {
    assertThatThrownBy(() -> calculator.total(-1, 0, 0))
        .isInstanceOf(IllegalArgumentException.class)
        .hasMessageContaining("amount");
}
~~~

A fluent API can make assertions on collections, objects, and exceptions easier to read. However, a different assertion library does not automatically make tests better. The team must still choose the right conditions and avoid overly broad or weak assertions.

### 5.3. Can Multiple Assertion Libraries Be Used?

A project can use JUnit Assertions and AssertJ together, but it should establish a clear convention:

- Use one default library for the majority of tests.
- Use the second library only when it provides clearer expressiveness.
- Avoid colliding imports or static imports that leave readers unsure where an assertion comes from.
- Do not create wrappers merely to rename every assertion if the wrapper adds no semantic value.

Avoid having multiple overlapping assertion libraries without a clear maintenance reason.

## 6. Reporting Tool: Turning Execution Results into Usable Evidence

A **reporting tool** collects, organizes, or presents test results. It can provide:

- Total counts of discovered, passed, failed, skipped, and aborted tests.
- Test names, suites, execution durations, and stack traces.
- Expected/actual details from assertion failures.
- Execution steps and logs.
- Screenshots, redacted requests/responses, videos, or attachments.
- History and trends across builds.
- Links to builds, commits, or test cases.

A reporting tool helps developers and testers understand results, but it does not replace the runner and does not guarantee by itself that tests were run properly.

### 6.1. Examples of Report Types

| Report/artifact | Content | Typical consumers |
|---|---|---|
| Console output | Run summary and errors | Developers, CI logs |
| JUnit XML | Test cases, statuses, durations, failures/errors | CI servers, test dashboards |
| Surefire text/XML report | Test results written by Maven Surefire | Developers, CI |
| Allure results | Events, steps, labels, attachments, and statuses | Allure Report |
| HTML report | Browsable and filterable report | QA, developers, stakeholders |
| Coverage report | Code coverage by file/package/branch | Developers, reviewers |

JUnit XML is a widely used interchange format, though you should not assume every tool uses the exact same schema. When integrating, verify the exact format supported by your CI server or reporting tool.

### 6.2. Surefire Reports and Allure Are Different

Maven Surefire typically writes test results to `target/surefire-reports`, including XML and text reports. CI can parse the XML to display test results.

Allure uses a framework-specific adapter to capture events and attachments, writes result data, and then uses the Allure tool to generate an HTML report. Allure reports can provide richer steps, labels, attachments, and result groupings.

The two artifact types serve different needs and can coexist. There is no need to add Allure if your CI's standard reporting already meets the team's goals.

## 7. How Components Fit Together in an Execution Pipeline

A typical Java pipeline can proceed as follows:

~~~text
Commit / Pull Request
        |
        v
Build tool (Maven / Gradle)
        |
        v
Compile production + test source
        |
        v
Test runner / launcher
        |
        v
Test engine (JUnit Jupiter)
        |
        v
Framework lifecycle + test method
        |
        v
Assertion library (JUnit Assertions / AssertJ)
        |
        v
Test result events and failures
        |
        +-----------------------+
        |                       |
        v                       v
JUnit XML / console       Reporting adapter
        |                       |
        v                       v
CI test publisher        Allure result files
        |                       |
        v                       v
CI test summary          Allure HTML report
        |                       |
        +-----------+-----------+
                    |
                    v
           Quality gate / decision
~~~

Steps may be carried out by different plugins or processes. The diagram illustrates the flow of responsibilities and does not require every project to use these exact products.

### 7.1. Who Calls Whom?

1. The developer or CI invokes Maven/Gradle.
2. The build tool compiles sources and starts the test task/plugin.
3. The runner/launcher discovers tests and selects an engine.
4. The engine executes the lifecycle defined by the framework.
5. The test method calls application code and the assertion library.
6. If the assertion passes, the test continues; assertion failures or unexpected exceptions are recorded.
7. A listener or adapter receives test events.
8. The runner/plugin writes result artifacts.
9. The reporting tool or CI publisher reads artifacts and generates reports.
10. The quality gate uses the results to decide whether the build meets its criteria.

### 7.2. Not All Tests Produce the Same Reports

Unit tests may only need JUnit XML. UI tests may need screenshots and videos. API tests may need requests/responses with secrets stripped. Performance tests need timing data, throughput, and percentiles. The reporting pipeline must preserve the right kind of evidence rather than collapsing everything into a single pass/fail count.

## 8. Java Integration Example with JUnit, AssertJ, and Maven

This section illustrates a minimal configuration. Versions are compatibility examples; when applying this, choose versions matching your project's Java runtime, dependency policy, and existing plugins.

### 8.1. Dependencies and Runner in Maven

~~~xml
<project>
  <modelVersion>4.0.0</modelVersion>
  <groupId>example</groupId>
  <artifactId>booking-service</artifactId>
  <version>1.0.0</version>

  <properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>

  <dependencies>
    <dependency>
      <groupId>org.junit.jupiter</groupId>
      <artifactId>junit-jupiter</artifactId>
      <version>5.11.4</version>
      <scope>test</scope>
    </dependency>
    <dependency>
      <groupId>org.assertj</groupId>
      <artifactId>assertj-core</artifactId>
      <version>3.27.3</version>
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
</project>
~~~

In a real project, versions can be managed using a BOM or dependency management to avoid duplicate declarations. The `junit-jupiter` dependency aggregates the API and engine artifacts needed for Jupiter tests. Surefire is the plugin that binds test execution to the Maven lifecycle.

### 8.2. Writing the Test Method

~~~java
import org.junit.jupiter.api.Test;
import static org.assertj.core.api.Assertions.assertThat;

class PriceCalculatorTest {
    @Test
    void appliesDiscountToItemsButNotShipping() {
        PriceCalculator calculator = new PriceCalculator();

        int actual = calculator.total(
            800_000,
            30_000,
            10
        );

        assertThat(actual).isEqualTo(750_000);
    }
}
~~~

In this example:

- JUnit Jupiter provides `@Test` and the test execution model.
- Maven Surefire launches the tests during the Maven build.
- AssertJ performs the expected vs. actual comparison.
- Surefire writes the results for CI or other tools to read.

### 8.3. Running the Tests

~~~bash
mvn test
~~~

This command runs the Maven lifecycle up through the `test` phase. Surefire finds and executes tests matching its configuration. If a test fails, Maven typically returns a non-zero exit code so CI recognizes the build as failed.

### 8.4. Post-Run Artifacts

~~~text
target/
  classes/
  test-classes/
  surefire-reports/
    TEST-example.PriceCalculatorTest.xml
    example.PriceCalculatorTest.txt
~~~

Exact filenames depend on package, class, and configuration. If reports are missing, verify whether tests were discovered, whether Surefire ran, and whether report settings were altered.

## 9. Example: Integrating a Reporting Adapter with Allure

When detailed reports with steps and attachments are needed, a project can integrate Allure with JUnit 5.

### 9.1. What Does an Adapter Do?

An adapter sits between the framework/test execution and the reporting tool. It listens for events such as:

- Test start/finish.
- Step start/finish.
- Assertions or exceptions occurring.
- Labels, parameters, or metadata being attached.
- Attachments being added to results.

The adapter translates those events into a format understood by the reporting tool.

For example, the Allure JUnit 5 adapter receives events from JUnit Platform/Jupiter and writes result files into a configured directory, typically `allure-results`. Afterward, the Allure CLI or plugin builds an HTML report from those files.

### 9.2. Attaching Steps and Attachments

An illustrative example using Allure annotations:

~~~java
import io.qameta.allure.Step;
import org.junit.jupiter.api.Test;

class BookingApiTest {
    @Test
    void createsBooking() {
        String bookingId = createBookingRequest();
        verifyBookingCreated(bookingId);
    }

    @Step("Send create booking request")
    String createBookingRequest() {
        // Call the test API client and return the created ID.
        return "BKG-101";
    }

    @Step("Verify booking was created")
    void verifyBookingCreated(String bookingId) {
        // Read the booking and assert its state.
    }
}
~~~

This is a structural example; the test client and assertions must be filled in for the actual API. Never log tokens, passwords, personal data, or secret payloads into steps or attachments.

With Allure Java, the `@Step` annotation requires a corresponding AspectJ mechanism configured to intercept method calls and record steps. If the project does not use weaving, steps can be created explicitly using the `Allure.step(...)` API. Choose one integration approach and verify that the report actually contains the steps before relying on it.

### 9.3. Generating and Publishing Reports

A typical workflow consists of:

1. The test adapter writes result files.
2. The build or CI saves those files as artifacts.
3. The Allure CLI/plugin reads the result files and builds the HTML report.
4. CI publishes the report or provides a link for the team to view.

Do not confuse the adapter with the report generator:

- The adapter collects and translates events.
- Result files store the input data.
- The generator builds the HTML report.
- CI archives or publishes the results.

If tests pass but no report appears, check each step of this chain.

## 10. How Do Adapters, Extensions, and Plugins Differ?

These terms may be used near one another, yet they typically serve different roles.

| Component | Purpose | Role example |
|---|---|---|
| Adapter | Converts or bridges interfaces between two systems | Allure JUnit adapter converts test events into Allure results |
| Extension | Extends framework lifecycle or behavior | JUnit extension provides parameters, manages resources, or callbacks |
| Engine | Understands and executes a test model | JUnit Jupiter Engine |
| Plugin | Adds functionality to a build tool or reporting tool | Maven Surefire plugin, report-generation plugin |
| Listener/reporter | Receives events and records results | `TestExecutionListener`, CI test result collector |

A plugin may contain an adapter or listener; exact naming depends on the product's architecture. Consult the integration documentation to see where it is loaded, which process it runs in, and which artifacts it creates.

### 10.1. JUnit Extensions

A JUnit extension can:

- Run logic before/after tests.
- Provide parameters to test methods.
- Intercept exception handling.
- Manage resources along the lifecycle.
- Integrate with dependency injection or the test environment.

An extension alters or extends test execution behavior. It is not a reporting adapter by default.

### 10.2. Build Tool Plugins

Maven/Gradle plugins connect tools to the build lifecycle to:

- Run tests.
- Collect results.
- Measure coverage.
- Build reports.
- Enforce quality gates.

Verify that plugin versions and configurations are compatible with Java, the framework, the engine, and the build tool version.

### 10.3. Do Not Install Plugins Just Because They Exist

Every plugin adds dependencies, configuration, failure points, and maintenance overhead. Only add a plugin when there is a concrete need, such as running an engine, generating an artifact, integrating a service, or supplying missing diagnostic information.

## 11. Reporting Artifacts and How to Use Them

An artifact is a file or piece of data produced during a build/test run that can be stored, handed off, or consumed in a later step.

### 11.1. JUnit XML

JUnit XML typically describes:

- Test suites and test cases.
- Test names.
- Execution durations.
- Failure/error/skipped statuses.
- Messages and stack traces.

CI can parse the XML to display summaries and link failures to builds. Artifacts must be retained even when tests fail; if a pipeline only uploads artifacts when the build passes, the team loses its most important evidence.

### 11.2. Allure Results and HTML Reports

Allure result files can hold metadata, steps, statuses, and attachments. The HTML report is built from those result files. Result files or HTML reports should be retained according to a retention policy to support investigation and historical comparisons.

### 11.3. Logs and Attachments

Attachments may include:

- UI screenshots or videos.
- Masked requests/responses.
- Relevant logs or traces.
- Input/output files.
- Data snapshots.
- Performance reports.

Attachments require size limits, retention policies, and sensitive-data filtering. Do not attach the entire system log if only one snippet relates to the test.

### 11.4. Coverage Reports

Coverage tools produce separate execution data and reports. For example, JaCoCo can collect execution data and generate line/branch coverage reports. JaCoCo does not replace a JUnit runner or an assertion library.

A pipeline can produce multiple artifacts:

- JUnit XML for test results.
- Allure reports for steps and attachments.
- JaCoCo XML/HTML for code coverage.
- Logs/traces for investigation.

Each artifact answers a different question.

## 12. Tool Selection Criteria

Do not pick tools purely for popularity or feature count. Start from your testing needs and project environment.

### 12.1. Ecosystem Compatibility

- Language and runtime in use.
- Build tool and CI server.
- Current framework/engine.
- Java or platform version.
- Dependency policy and licenses.
- Support for container environments or test services.

A powerful tool that does not fit your runtime or build pipeline will create substantial overhead.

### 12.2. Expressiveness and Test Organization

- Lifecycle, fixtures, and setup/teardown.
- Parameterized tests and test data.
- Parallel execution.
- Timeouts, retries, and test isolation.
- Extension/plugin API.
- Support for unit, integration, API, or UI tests.

### 12.3. Diagnosability

- Do failure messages clearly show expected/actual values?
- Are stack traces and source locations included?
- Are logs, screenshots, traces, and attachments supported?
- Can tests be linked to requirements, tickets, or commits?
- Is there history to help identify flaky tests?

### 12.4. Integration Capability and Artifact Standards

- Can it export JUnit XML or a format CI understands?
- Is the reporting adapter compatible with the framework version?
- Can artifacts be archived and downloaded?
- Can tests run locally and in CI with consistent configuration?
- Is the plugin actively maintained with an upgrade path?

### 12.5. Total Cost

Consider:

- Learning and adoption time.
- Licensing or infrastructure costs.
- Execution speed.
- Configuration complexity.
- Cost of updating plugins/adapters.
- Hiring availability and knowledge sharing.
- Risk of vendor lock-in or proprietary formats.

### 12.6. Choosing a Minimal Toolset

A small Java project can start with:

- JUnit Jupiter to write and organize tests.
- Maven Surefire or Gradle Test to execute them.
- JUnit Assertions or AssertJ to verify results.
- JUnit XML and default CI reporting.

Add Allure, coverage plugins, browser adapters, or other tools only when a concrete need arises. A small, understandable, and stable toolset is usually easier to maintain than a complex plugin chain the team barely uses.

## 13. Failure Modes When Integrating Tools

| Symptom | Possible cause | How to check |
|---|---|---|
| Green build but reports 0 tests | Wrong source set, naming, filter, or discovery | Check test reports, runner task, and test patterns |
| JUnit 5 tests do not run | Missing Jupiter Engine or runner/provider lacks Platform support | Check dependencies, engine, and Surefire/Gradle version |
| Tests pass in IDE but do not run in CI | IDE runner and build runner have different configurations | Run the same build command locally/in CI and compare configs |
| Annotations are not recognized | Imported JUnit 4/5 by mistake or missing engine | Check package imports and dependency tree |
| Assertions do not fail the test | Assertion not called, caught/ignored, or test not executed | Check control flow, exception handling, and reports |
| AssertJ classes not found | Missing dependency or wrong scope | Check test classpath and dependency resolution |
| XML report does not appear | Runner did not run, reporting disabled, or different output path | Check plugin logs and artifact directories |
| Empty Allure report | Adapter not loaded or wrong result directory | Check adapter, result files, and generate command |
| Allure missing steps/attachments | Annotations or adapter not recording events | Check integration version and how steps are attached |
| CI does not display test results | XML not published or wrong path pattern | Check artifact upload/publisher configuration |
| Tests run twice | Multiple tasks or runners discover the same suite | Check task graph, include/exclude patterns, and CI stages |
| Flaky tests when run in parallel | Shared mutable state, ports, or shared data | Isolate fixtures, namespaces, and resources |
| Results differ between local and CI | Different Java version, timezone, environment, or dependencies | Record runtime, config, and build metadata |
| Report contains sensitive data | Unfiltered attachments/logs | Mask data and review artifact policy |

### 13.1. Investigating Along Component Boundaries

When a pipeline fails, walk through the chain:

1. Does the build compile the tests?
2. Is the runner invoked?
3. Does the runner discover the right number of tests?
4. Is the engine loaded and executed?
5. Does the test method start?
6. Is the assertion called and is its result recorded?
7. Does the adapter receive events?
8. Are artifacts written to the expected location?
9. Does CI/report generator read and publish the artifacts?

Find the first step that fails to produce the expected outcome. This approach avoids changing assertions when the real problem lies in discovery or reporting.

## 14. Gradle Configuration Example

With Gradle, the framework and assertion library play the same roles; the Gradle `Test` task integrates test execution.

~~~kotlin
dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.4")
    testImplementation("org.assertj:assertj-core:3.27.3")
}

tasks.test {
    useJUnitPlatform()
    reports {
        junitXml.required.set(true)
        html.required.set(true)
    }
}
~~~

Run:

~~~bash
./gradlew test
~~~

Gradle uses JUnit Platform when `useJUnitPlatform()` is called. Default reports are typically written under the project's build reports directory. Exact paths depend on configuration and Gradle version.

Do not configure both Maven Surefire and Gradle Test in the same build if the project uses only one build tool. Pick one standard execution path so local and CI runs yield consistent results.

## 15. Hands-On Integration Exercise

### Objective

Integrate a small Java pipeline consisting of the JUnit Jupiter framework, the Maven Surefire runner, the AssertJ assertion library, and JUnit XML reporting artifacts. Then, optionally extend it with the Allure adapter.

### Step 1 – Create the Project and Test Basis

Create a Java project with a `PriceCalculator` class following these rules:

- Item subtotal is 800,000 VND.
- A 10% discount applies only to the item subtotal.
- Shipping fee is 30,000 VND.
- Expected total is 750,000 VND.

Write down the expected result before writing the test.

### Step 2 – Add the Framework and Assertion Library

Add JUnit Jupiter and AssertJ at `test` scope following the Maven configuration in Section 8. Inspect the dependency tree to confirm the test classpath includes the appropriate API and engine.

### Step 3 – Write a Test with an Assertion

~~~java
import org.junit.jupiter.api.Test;
import static org.assertj.core.api.Assertions.assertThat;

class PriceCalculatorTest {
    @Test
    void doesNotDiscountShippingFee() {
        PriceCalculator calculator = new PriceCalculator();

        int actual = calculator.total(800_000, 30_000, 10);

        assertThat(actual).isEqualTo(750_000);
    }
}
~~~

### Step 4 – Execute via the Runner

Run `mvn test`. Verify that:

- The test class is discovered.
- The test method starts and completes.
- The build returns the appropriate exit code.
- The XML test report is generated.

### Step 5 – Verify the Failure Path

Temporarily change the expected value to 749,000 so the test fails. Verify that:

- The assertion failure displays expected and actual values.
- The Maven build returns a failed status.
- The XML report records the test failure.
- CI can read the artifact even when the build fails.

After verification, restore the correct expected value of 750,000. Do not leave experimental edits that corrupt the final test.

### Step 6 – Publish Results

Configure CI to collect JUnit XML files from the Surefire report directory. Verify that the build page displays test names, pass/fail statuses, durations, and failure details.

### Step 7 – Extend with Allure (Optional)

Add an Allure JUnit adapter compatible with your JUnit version. Run the tests and verify that result files are created. Use the Allure CLI or corresponding plugin to generate the HTML report, then archive the report as a build artifact.

### Completion Evidence

- JUnit Jupiter tests are discovered and executed.
- AssertJ detects mismatches between expected and actual values.
- Surefire generates JUnit XML.
- CI displays test results from the XML.
- If Allure is integrated, result files and the HTML report are generated.
- The build preserves evidence when tests fail.

### Self-Assessment Questions

1. If a test is not discovered, should you inspect the framework, runner, or assertion first?
2. If a test fails but no XML file exists, which boundary needs investigation?
3. Why does the Allure adapter not replace the JUnit Jupiter Engine?
4. Why might a test pass in the IDE while reporting 0 tests in CI?
5. Which artifact helps CI display test status, and which artifact provides detailed steps and attachments?

**Suggested Answers:**

1. Start with runner discovery, test source sets, filters, and engines.
2. Check the runner/plugin, output path, report configuration, and whether artifacts are retained when a build fails.
3. The adapter collects and translates events into a reporting format; the engine executes Jupiter tests.
4. The IDE and CI may use different runners, filters, classpaths, or runtimes.
5. JUnit XML usually feeds CI test publishers; Allure results and HTML reports can provide steps, labels, and attachments.

## 16. Common Mistakes

1. **Calling everything a framework:** blurs responsibilities and makes faults hard to locate. Name the framework, runner, assertion library, and reporting tool accurately.
2. **Assuming annotations alone mean a test will run:** annotations only describe tests; the runner and engine must discover and execute them.
3. **Using Java `assert` instead of an assertion library:** Java assertions can be disabled via JVM settings; use JUnit Assertions or AssertJ in tests.
4. **Assuming a reporting tool runs tests:** reporting tools generally consume results or events; the runner orchestrates execution.
5. **Adding redundant adapters:** can create duplicate reports, bloat dependencies, and cause conflicts.
6. **Uploading reports only when builds pass:** loses evidence from failed runs.
7. **Not locking compatible versions:** frameworks, engines, runners, and adapters can become incompatible.
8. **Relying on HTML reports as the sole data source:** retain machine-readable artifacts such as JUnit XML or raw results for CI integration.
9. **Attaching unfiltered logs:** can leak tokens, secrets, or personal data.
10. **Running tests differently locally vs. in CI:** standardize build commands, runtimes, profiles, and configurations.

## 17. Integration Design Checklist

- [ ] The chosen framework fits the language, runtime, and test type.
- [ ] The runner is configured to discover the right test source sets and engines.
- [ ] Framework API and engine versions are compatible.
- [ ] The assertion library provides clear expected/actual values and helpful messages.
- [ ] Tests do not rely on Java language assertions for verification.
- [ ] The reporting tool receives the right events or artifacts.
- [ ] Adapters/plugins are compatible with the framework and runner.
- [ ] Report formats and output paths are defined.
- [ ] CI collects artifacts even when tests or builds fail.
- [ ] Test reports distinguish passed, failed, skipped, and unexecuted tests.
- [ ] Logs and attachments are filtered for secrets and sensitive data.
- [ ] Tests can run using the same build command locally and in CI.
- [ ] Plugin versions and configurations are managed deliberately.
- [ ] Extra tools are not installed without a clear need.
- [ ] The failure path has been verified, not just passing runs.

## 18. Key Takeaways

**A test framework defines how tests are written and organized; a runner discovers and orchestrates execution; an assertion library checks expected against actual; and a reporting tool presents results and evidence.** These roles may be combined in one product or connected through engines, extensions, listeners, adapters, and plugins, yet their responsibilities still need to be distinguished.

In the Java example, JUnit Jupiter provides the programming model and engine; Maven Surefire or Gradle Test integrates execution into the build; JUnit Assertions or AssertJ checks conditions; and JUnit XML and Allure results supply artifacts for CI and reporting. A reliable pipeline must verify discovery, execution, assertions, artifact generation, and publishing.

When selecting tools, prioritize compatibility, diagnosability, artifact formats, maintenance cost, and the team's actual needs. When something breaks, locate the first boundary that does not behave as expected rather than randomly tweaking multiple plugins. Good integration produces repeatable, readable results and sufficient evidence for the team to make quality decisions.
