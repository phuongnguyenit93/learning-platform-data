# Running TestCase-Based Tests via JUnit Platform with a Compatible Engine

## 1. Why Changing the Test Runner Can Make Flow Tests Disappear?

A Spring Web Flow project may have test classes extending `AbstractXmlFlowExecutionTests` from years ago. When the build switches to JUnit Platform to run newer tests, those classes still compile yet vanish from test reports. Looking only at a green build summary, a team might assume critical transitions are still protected.

The key distinction is that **JUnit Platform does not mean JUnit Jupiter**. The Platform orchestrates test discovery and execution; an engine understands a specific test programming model. For classes extending `junit.framework.TestCase`, the compatible engine in this setup is **JUnit Vintage**.

This lesson belongs to the **Flow Testing** chapter of the `SPRING_WEB_FLOW` module. Its goal is to keep existing state/event navigation tests, bring them into the same execution pipeline as new tests, and prove they are genuinely executed. This allows continuing to test multi-step web journeys without rewriting the entire test harness first.

### Version Scope of Examples

Examples illustrate the **Spring Web Flow 3.0.1** test API using JDK 17, **JUnit 5.10.3 BOM**, `junit:junit:4.13.2`, and **Maven Surefire 3.2.5**. The Gradle branch uses Gradle 8.x Groovy syntax. This is a concrete baseline for explaining the mechanism, not a claim that these versions are the newest or a requirement to downgrade an existing project.

The build snippets add onto a project that already has compatible Spring Web Flow dependencies. If a project uses the Spring Boot BOM or another dependency management platform, designate a single owner for the JUnit version and inspect the effective dependency tree before applying changes.

## 2. The Inheritance Chain Determines the Test Model

In Spring Web Flow 3.0.1, the base class hierarchy is:

```text
BookingFlowTests
  → AbstractXmlFlowExecutionTests
  → AbstractExternalizedFlowExecutionTests
  → AbstractFlowExecutionTests
  → junit.framework.TestCase
```

The [AbstractFlowExecutionTests 3.0.1](https://raw.githubusercontent.com/spring-projects/spring-webflow/v3.0.1/spring-webflow/src/main/java/org/springframework/webflow/test/execution/AbstractFlowExecutionTests.java) source confirms this class extends `TestCase` and provides helpers like `startFlow`, `resumeFlow`, `assertCurrentStateEquals`, and `assertFlowExecutionEnded`.

Consequently, a test like the following uses the JUnit 3 model even if the source file lives in a project full of JUnit 5 dependencies:

```java
public void testStartsAtChooseRoom() {
    startFlow(new MockExternalContext());
    assertCurrentStateEquals("chooseRoom");
}
```

Notice the keywords: `public`, return type `void`, name starting with `test`, and zero parameters. Adding the Jupiter dependency does not automatically turn this method into a Jupiter test.

| Component | Responsibility | Runs `TestCase` on its own? |
| --- | --- | --- |
| `junit:junit:4.13.2` | Provides JUnit 4 API and `junit.framework` compatibility API | Not enough for Platform to have an engine |
| `junit-platform-launcher` | API to launch and collect results on Platform | Owns no test model |
| `junit-jupiter-api` | Annotations and API for writing Jupiter tests | Not the Vintage engine |
| `junit-jupiter-engine` | Discovers and runs Jupiter tests | Does not run naming-convention JUnit 3 tests |
| `junit-vintage-engine` | Discovers and runs JUnit 3/4 model tests | Yes, with compatible dependencies |

Per the [JUnit 5.10.3 User Guide](https://docs.junit.org/5.10.3/user-guide/index.html#overview-what-is-junit-5), Vintage supports JUnit 3/4 tests on the Platform and requires JUnit 4.12 or newer on the classpath or module path. Choosing `junit:junit:4.13.2` still supports `junit.framework.TestCase`; there is no need to add `junit:3.8.2` separately.

## 3. Distinguishing the Runner Path from the Flow Execution Path

```mermaid
flowchart TD
    A[IDE or build tool] --> B[JUnit Platform launcher]
    B --> C[Vintage Engine]
    B --> D[Jupiter Engine if present]
    C --> E[TestCase: setUp → test... → tearDown]
    E --> F[Spring Web Flow test harness]
    F --> G[XML flow, states, events, actions, scopes]
    D --> H[Standalone Jupiter tests]
```

The engine handles discovering and invoking tests. The Spring Web Flow test harness handles building and running flows. These are two distinct diagnostic layers:

- If tests are not discovered, inspect engines, classpath, filters, and class/method signatures.
- If execution enters the test method yet fails at `startFlow`, inspect XML, beans, expressions, or flow configuration.
- If the flow runs yet assertions fail, inspect states, outcomes, and expected behavioral contracts.

Adding Vintage does not automatically configure Spring MVC, conversion services, or validation like production. Nor does a test using mock views prove HTML templates render accurately.

## 4. Configuring Maven So Platform Has Vintage

### 4.1. Test Dependencies

In the `pom.xml` of the module containing tests, add or merge the following into the existing configuration:

```xml
<properties>
    <junit.version>5.10.3</junit.version>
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
    <!-- Keep the application's existing Spring Web Flow dependency. -->
    <dependency>
        <groupId>junit</groupId>
        <artifactId>junit</artifactId>
        <version>4.13.2</version>
        <scope>test</scope>
    </dependency>

    <dependency>
        <groupId>org.junit.vintage</groupId>
        <artifactId>junit-vintage-engine</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

Keep `junit` in `test` scope so test code can compile base classes extending `TestCase`. Vintage is needed on the test runtime classpath. The BOM aligns versions of JUnit-family artifacts; a BOM alone does not pull any engine onto the classpath.

When you also want to run Jupiter tests in the same module, add this dependency under `dependencies`:

```xml
<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <scope>test</scope>
</dependency>
```

Do not add Jupiter just to make `TestCase` tests work. That dependency serves dedicated tests written in the Jupiter model.

### 4.2. Configuring Surefire

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <version>3.2.5</version>
            <configuration>
                <failIfNoTests>true</failIfNoTests>
            </configuration>
        </plugin>
    </plugins>
</build>
```

The [Surefire 3.2.5 with JUnit Platform](https://maven.apache.org/surefire-archives/surefire-3.2.5/maven-surefire-plugin/examples/junit-platform.html) documentation describes supplying Vintage to run JUnit 3/4 tests on the Platform. This example places the engine in the module's dependencies; do not simultaneously add a second engine version under plugin dependencies without a specific reason.

For projects already managing Surefire in a parent POM, edit the place that owns the configuration or inspect the effective POM. Do not create conflicting plugin declarations just to duplicate the same XML block.

`failIfNoTests` catches builds where the whole run executes zero tests. It does not prove legacy tests ran if the module also contains Jupiter tests. Therefore, also run the legacy class selectively and inspect the report.

### 4.3. Run a Single Class First, Then the Module

Sample PowerShell commands in the Maven module directory:

```powershell
.\mvnw.cmd '-Dtest=example.flow.BookingFlowTests' test
.\mvnw.cmd test
```

If the project has no Maven Wrapper, use the corresponding Maven binary installed in your environment. For multi-module builds, target the module containing the tests; do not infer tests ran solely from an aggregator module's summary.

With class name `BookingFlowTests`, the `Tests` suffix matches Surefire 3.2.5's default inclusion pattern. Names like `BookingFlowSpec` require an explicit include configuration. Default patterns are listed in [Surefire: Inclusions and Exclusions](https://maven.apache.org/surefire-archives/surefire-3.2.5/maven-surefire-plugin/examples/inclusion-exclusion.html).

## 5. Equivalent Gradle Configuration

Below is the addition to a Groovy `build.gradle` in a module that applies the Java plugin and already includes Spring Web Flow:

```groovy
dependencies {
    testImplementation platform('org.junit:junit-bom:5.10.3')
    testImplementation 'junit:junit:4.13.2'
    testRuntimeOnly 'org.junit.vintage:junit-vintage-engine'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'

    // Add only if the module also has Jupiter tests:
    // testImplementation 'org.junit.jupiter:junit-jupiter'
}

tasks.withType(Test).configureEach {
    useJUnitPlatform()

    testLogging {
        events 'passed', 'failed', 'skipped'
    }
}
```

Both conditions must hold together: the task enables JUnit Platform, and runtime includes the right engine. `testRuntimeOnly` suffices to run the engine without exposing engine APIs to test source code. Declaring the launcher explicitly also keeps test runtime from implicitly depending on a tool-supplied library. See [Gradle: Testing in Java & JVM projects](https://docs.gradle.org/current/userguide/java_testing.html).

Illustrative commands from the directory with the wrapper:

```powershell
.\gradlew.bat test --tests 'example.flow.BookingFlowTests' --rerun-tasks
.\gradlew.bat test
```

`--rerun-tasks` is helpful during initial verification to avoid reading cached results from an up-to-date task; it is unnecessary for routine runs.

If existing configuration contains:

```groovy
useJUnitPlatform {
    includeEngines 'junit-jupiter'
}
```

then merely adding Vintage to dependencies is not enough, because the filter excludes it. For mixed runs, remove that restriction or allow both `junit-jupiter` and `junit-vintage`. For a dedicated legacy task, allow only `junit-vintage`.

## 6. A Small Flow to Verify the Real Execution Path

To separate engine failures from business logic bugs, start with a small flow having two screens and two outcomes. Assumed example resource layout:

```text
src/main/resources/flows/booking/booking-flow.xml
src/test/java/example/flow/BookingFlowTests.java
```

Contents of `booking-flow.xml`:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
        http://www.springframework.org/schema/webflow
        https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <view-state id="chooseRoom">
        <transition on="next" to="review"/>
        <transition on="cancel" to="cancelled"/>
    </view-state>

    <view-state id="review">
        <transition on="confirm" to="reserve"/>
        <transition on="back" to="chooseRoom"/>
    </view-state>

    <action-state id="reserve">
        <evaluate expression="bookingService.reserve()"/>
        <transition on="success" to="completed"/>
        <transition on="unavailable" to="review"/>
    </action-state>

    <end-state id="completed"/>
    <end-state id="cancelled"/>
</flow>
```

In a real application, the service typically accepts a booking model and server-derived principal or identifier. The example omits form binding to focus on the engine, event dispatching, and navigation outcomes.

This XML flow can be built in tests with mock views; it does not provide `chooseRoom` or `review` templates for browsers. Do not deploy this example directly as a complete web feature.

## 7. Writing Tests per TestCase Conventions

The class below has **four test methods**, each starting an independent flow execution:

```java
package example.flow;

import org.springframework.webflow.config.FlowDefinitionResource;
import org.springframework.webflow.config.FlowDefinitionResourceFactory;
import org.springframework.webflow.test.MockExternalContext;
import org.springframework.webflow.test.MockFlowBuilderContext;
import org.springframework.webflow.test.execution.AbstractXmlFlowExecutionTests;

public class BookingFlowTests extends AbstractXmlFlowExecutionTests {
    private BookingServiceStub bookingService;

    @Override
    protected void setUp() throws Exception {
        super.setUp();
        bookingService = new BookingServiceStub();
        setCacheFlowDefinition(false);
    }

    @Override
    protected FlowDefinitionResource getResource(
            FlowDefinitionResourceFactory resourceFactory) {
        return resourceFactory.createClassPathResource(
                "/flows/booking/booking-flow.xml", getClass());
    }

    @Override
    protected void configureFlowBuilderContext(
            MockFlowBuilderContext builderContext) {
        builderContext.registerBean("bookingService", bookingService);
    }

    public void testStartsAtChooseRoom() {
        startFlow(new MockExternalContext());

        assertCurrentStateEquals("chooseRoom");
        assertEquals(0, bookingService.calls);
    }

    public void testCancelEndsWithoutReservation() {
        startFlow(new MockExternalContext());
        sendEvent("cancel");

        assertFlowExecutionEnded();
        assertFlowExecutionOutcomeEquals("cancelled");
        assertEquals(0, bookingService.calls);
    }

    public void testConfirmCompletesReservation() {
        startFlow(new MockExternalContext());
        sendEvent("next");
        assertCurrentStateEquals("review");
        assertEquals(0, bookingService.calls);

        sendEvent("confirm");

        assertFlowExecutionEnded();
        assertFlowExecutionOutcomeEquals("completed");
        assertEquals(1, bookingService.calls);
    }

    public void testUnavailableCanBeRetried() {
        bookingService.available = false;
        startFlow(new MockExternalContext());
        sendEvent("next");
        sendEvent("confirm");

        assertCurrentStateEquals("review");
        assertFalse(getFlowExecution().hasEnded());
        assertEquals(1, bookingService.calls);

        bookingService.available = true;
        sendEvent("confirm");

        assertFlowExecutionEnded();
        assertFlowExecutionOutcomeEquals("completed");
        assertEquals(2, bookingService.calls);
    }

    private void sendEvent(String eventId) {
        MockExternalContext context = new MockExternalContext();
        context.setEventId(eventId);
        resumeFlow(context);
    }

    public static class BookingServiceStub {
        private boolean available = true;
        private int calls;

        public String reserve() {
            calls++;
            return available ? "success" : "unavailable";
        }
    }
}
```

`getResource` points to a classpath resource; the leading `/` resolves from the classpath root rather than relative to package `example.flow`. Resource declaration and test class extension mechanics are shown in [AbstractXmlFlowExecutionTests 3.0.1](https://raw.githubusercontent.com/spring-projects/spring-webflow/v3.0.1/spring-webflow/src/main/java/org/springframework/webflow/test/execution/AbstractXmlFlowExecutionTests.java).

`configureFlowBuilderContext` registers the stub under the exact bean name referenced by XML. [MockFlowBuilderContext](https://raw.githubusercontent.com/spring-projects/spring-webflow/v3.0.1/spring-webflow/src/main/java/org/springframework/webflow/test/MockFlowBuilderContext.java) supports registering beans and subflows for the test environment. There is no need to boot an entire web application context just so one service stub can be found.

Each `sendEvent` creates a fresh context corresponding to a new interaction. `setEventId` prepares the event for the mock view on resume, as documented in [MockExternalContext](https://raw.githubusercontent.com/spring-projects/spring-webflow/v3.0.1/spring-webflow/src/main/java/org/springframework/webflow/test/MockExternalContext.java). It sends no real HTTP request and does not test production repository execution keys.

### Why Disable Caching in the Example?

The stub holds state and is recreated per test. We disable flow definition caching so the newly built flow binds to the current fixture's stub. The base class offers caching and disables it by default; the explicit call makes the example's intent clear. If enabling caching for speed, inspect the lifecycle of dependencies retained in the definition. See [AbstractExternalizedFlowExecutionTests 3.0.1](https://raw.githubusercontent.com/spring-projects/spring-webflow/v3.0.1/spring-webflow/src/main/java/org/springframework/webflow/test/execution/AbstractExternalizedFlowExecutionTests.java).

Do not use a shared `static` stub just to sidestep lifecycle issues. Doing so introduces order-dependent results and conflicts when parallel execution is enabled.

### What Do the Assertions Protect?

| Test | Protected condition |
| --- | --- |
| `testStartsAtChooseRoom` | Flow starts on room selection; no reservation yet |
| `testCancelEndsWithoutReservation` | Cancel branch ends with right outcome without calling save |
| `testConfirmCompletesReservation` | Must pass through review; only confirm calls reserve |
| `testUnavailableCanBeRetried` | Out-of-stock returns to review; retry can complete successfully |

This tests flow orchestration; it does not prove the booking service properly handles transaction contention or prevents duplicates. The stub simply models service outcomes per the contract expected by the flow.

## 8. Keeping the TestCase Lifecycle Consistent

### 8.1. setUp and tearDown Remain the Base Class Hooks

With `TestCase`, fixtures are prepared in `setUp()` and cleaned up in `tearDown()`. When overriding, use `@Override` so the compiler verifies signatures and call `super` per the inheritance contract. The [JUnit 4.13.2 TestCase source](https://raw.githubusercontent.com/junit-team/junit4/r4.13.2/src/main/java/junit/framework/TestCase.java) shows the `setUp`, test method, and `tearDown` call sequence.

Resource cleanup pattern if a test actually opens its own resources:

```java
@Override
protected void tearDown() throws Exception {
    try {
        // Close resources opened by this class's fixture, if any.
    } finally {
        super.tearDown();
    }
}
```

The flow example above opens no external resources, so it does not need an empty `tearDown`. For complex fixtures, handle partial initialization failures too; never assume every resource always opened cleanly.

Annotations like `@BeforeEach`, `@AfterEach`, or `@ExtendWith(MockitoExtension.class)` belong to the Jupiter model. Vintage does not apply Jupiter extensions during legacy runs. If a mock relies on a Jupiter extension inside a `TestCase` class, the test may receive `null` even when the test method itself is discovered.

### 8.2. Method Discovery Rules Still Matter

Under standard `TestCase` discovery, the class must be `public` with an appropriate `public` constructor; test methods must be `public`, take zero parameters, return `void`, and begin with `test`. Do not add constructors requiring dependency injection as a Jupiter extension might support.

The following example is not a valid legacy test method by naming convention:

```java
// Inside a TestCase class, this name is not automatically discovered like test...()
public void startsAtChooseRoom() {
    // ...
}
```

Rename it to `testStartsAtChooseRoom`, or write a standalone Jupiter class with a suitable harness. How `TestSuite` collects methods is shown in [JUnit 4.13.2 TestSuite](https://raw.githubusercontent.com/junit-team/junit4/r4.13.2/src/main/java/junit/framework/TestSuite.java).

### 8.3. Avoid Mixing Two Test Models in One Class

Do not add `org.junit.jupiter.api.Test` onto `test...` methods in a legacy flow class just to make them show up in an IDE. When both engines are present, mixing models can cause the same logic to be discovered by multiple engines under different lifecycles. Higher reported test counts do not mean higher behavioral coverage.

Likewise, `@RunWith` and `@ExtendWith` are not two names for the same mechanism. Add a runner or extension only when the test actually belongs to that model and its configuration requires it. Running `TestCase` under Vintage does not require `@RunWith(JUnitPlatform.class)`.

In legacy tests, assertions are inherited from `TestCase`. Calling assertions from another library does not determine which engine executes the test. Distinguish assertion libraries from discovery/lifecycle mechanisms.

## 9. Coexistence of Legacy Tests and Jupiter Tests

A module can keep `BookingFlowTests` under Vintage while adding Jupiter tests in separate classes. The small example below merely observes both models appearing together in reports; it is no substitute for business testing:

```java
package example.flow;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertNotNull;

class BookingResourceJupiterTest {
    @Test
    void flowDefinitionIsOnClasspath() {
        assertNotNull(getClass().getResource(
                "/flows/booking/booking-flow.xml"));
    }
}
```

Running this class requires the Jupiter dependency listed in the configuration section. With just the two example classes and no other tests, the expected total is four legacy flow tests plus one Jupiter test. In real projects, compare per-class test lists separately rather than assuming a hard module-wide total of five.

During transition, maintain clear boundaries:

- Tests extending the `TestCase` harness: `test...` convention, `setUp`/`tearDown` fixtures, executed via Vintage.
- Standalone Jupiter tests: `@Test`, Jupiter fixtures and extensions, executed via Jupiter Engine.
- Shared data or helpers: plain Java where possible, avoiding reverse dependencies on a single engine's lifecycle.

Never run an entire `TestCase` from a single Jupiter `@Test` method that calls each method sequentially. That collapses reports into one test, skips per-case fixtures, and lets a failure in the first case block subsequent cases from running.

## 10. Proving Tests Ran on the Platform Path

Strong proof consists of three parts: the build tool uses Platform, runtime includes Vintage, and legacy tests appear with concrete results.

### 10.1. Inspect Resolved Configuration

With Maven, check the log of a selective run targeting `BookingFlowTests`; under the article's Surefire setup, the active provider must be `org.apache.maven.surefire.junitplatform.JUnitPlatformProvider`. If the log shows an older JUnit 3/4 provider, a passing test run does not prove it went through Platform.

Inspect dependencies and effective configuration using:

```powershell
.\mvnw.cmd dependency:tree '-Dscope=test'
.\mvnw.cmd help:effective-pom
```

For Gradle, inspect the runtime classpath of the test source set:

```powershell
.\gradlew.bat dependencies --configuration testRuntimeClasspath
.\gradlew.bat dependencyInsight --dependency junit-vintage-engine --configuration testRuntimeClasspath
```

Verify that `junit-vintage-engine`, `junit:junit:4.13.2`, and Platform artifacts resolve consistently. With BOM 5.10.3, the Platform group uses the `1.10.3` version line; do not force every artifact to `5.10.3` simply because they belong to the JUnit 5 ecosystem.

If using a custom source set like `flowTest`, inspect its corresponding configuration and task; the default source set's `testRuntimeClasspath` does not reflect custom tasks.

### 10.2. Check Reports at Class and Method Levels

With default settings, Maven writes reports under `target/surefire-reports`; Gradle writes XML results under `build/test-results/test` and HTML reports under `build/reports/tests/test`.

Minimum verification checklist:

1. Class `example.flow.BookingFlowTests` appears in the freshly generated results.
2. All four `test...` method names from the example are present.
3. Failure/error/skipped counts match the scenario under verification.
4. Reports come from the current run, not stale files left over from a previous build.

When an IDE displays a tree grouped by engine, the legacy class should appear under Vintage. If the IDE omits engine names, cross-check the build command, runtime classpath, and a selective run of that class.

### 10.3. Use a Deliberate Failure to Verify the Error Reporting Path

In a practice branch, temporarily change `testStartsAtChooseRoom`'s assertion to a guaranteed wrong state:

```java
assertCurrentStateEquals("stateDoesNotExist");
```

Run that class selectively. The run must fail and pinpoint the exact modified assertion. Then restore `chooseRoom` and rerun to verify the result returns to passing.

If the run stays green despite a broken assertion, do not trust the setup: the test may have been skipped, another class may be running, or reports may be stale. This exercise tests error reporting, not a change to keep in the test suite.

### 10.4. Run Legacy Tests Separately When Checking for Omissions

A legacy-only Gradle task can restrict `includeEngines 'junit-vintage'` and select only legacy classes. When configuring a custom task, wire the source set's test classes and runtime classpath properly; naming the task alone is not enough.

With Surefire 3.2.5, an engine filter can be applied in a profile dedicated to legacy verification:

```xml
<configuration>
    <includeJUnit5Engines>
        <engine>junit-vintage</engine>
    </includeJUnit5Engines>
    <failIfNoTests>true</failIfNoTests>
</configuration>
```

This snippet merges into the profile's plugin configuration, not as a reason to turn the main build into Vintage-only. Applying it module-wide excludes Jupiter tests. Always run key classes selectively when verifying a migration; a module task with other tests can still pass even if one test group disappears.

## 11. Diagnosing by Failure Phase

| Symptom | Phase to inspect | Resolution |
| --- | --- | --- |
| Fails to compile due to missing `junit.framework.TestCase` | Test compile classpath | Add `junit:junit` in the appropriate test scope/configuration |
| Only Jupiter tests appear | Engine or filter | Check Vintage on runtime classpath and `includeEngines`/`excludeEngines` |
| Reports no `TestEngine` found | Platform runtime | Add the engine executing the target model; launcher alone is insufficient |
| Vintage fails to initialize due to JUnit version | Overridden dependency | Verify `junit:4.13.2` resolved; remove conflicts with JUnit 3.x |
| `NoSuchMethodError` in Platform packages | Version mismatch across artifacts | Check BOM, pinned dependencies, and IDE classpath |
| `No tests found` for a class | Selector or test form | Check full class name, `public` class, and `public void test...()` methods |
| `No tests found in ...` under legacy branch | `TestCase` conventions | Do not use Jupiter method signatures in Vintage-only classes |
| Mock is null even though test ran | Fixture/lifecycle | Move setup into legacy hooks; do not expect Jupiter extensions |
| XML not found on `startFlow` | Resource lookup | Check classpath path and whether resources are copied to runtime |
| `bookingService` not found | Flow/context building | Check `configureFlowBuilderContext` and bean name |
| Reserve action runs yet no matching transition | Event contract | Check `success`/`unavailable` strings returned by service |
| Same test logic appears twice | Mixed models or suites | Check for Jupiter annotations in `TestCase` classes or overlapping suite/class selection |
| Single test passes, full suite fails | Fixture isolation | Hunt for static stubs, cached definitions holding old dependencies, and shared data |

Do not fix an engine problem by altering a working transition. Conversely, once a stack trace enters `startFlow` and reports a missing bean, adding more engines will not solve that root cause.

In an IDE, reimport the build configuration and rerun using the same task as CI whenever possible. An IDE providing its own bundled JUnit runner does not prove the build server's runtime has the same dependencies.

## 12. Testing Boundaries and Incremental Migration Path

### 12.1. What the Example Does Not Verify

The example uses a mock context and a service stub. It does not test form binding, conversion errors, grouped Bean Validation, Spring MVC handler adapters, templates, CSRF, session snapshot persistence, or expired execution-key recovery. Each capability needs tests at the appropriate boundary.

If a flow invokes subflows, register a stub subflow to test parent inputs/outputs and outcomes, and test the subflow separately. If the XML uses flow model inheritance, use the harness's model resource hook to supply parent models. Putting Vintage on the classpath does not automatically supply those dependencies.

For error recovery, distinguish two levels:

- Expected business outcomes: e.g., `unavailable` returns the user to review, as demonstrated.
- Exceptions and infrastructure failures: require dedicated scenarios covering exception handlers, transactions, and the application's restart policy.

Do not use the `unavailable` test to conclude the flow handles all exceptions or preserves data after session loss.

### 12.2. Migrating to Jupiter Class by Class

Vintage keeps the test pipeline stable during transition. When ready to migrate a flow test to Jupiter, first establish a harness or composition approach compatible with your Web Flow version. Simply swapping imports and adding `@Test` while still extending `TestCase` is not a clean migration.

A practical sequence:

1. Inventory legacy tests and the state/outcome behaviors they protect.
2. Get them running reliably through Platform and Vintage; verify the failure-reporting path.
3. Pick one class to migrate along with its lifecycle, dependency setup, and matching assertions.
4. Cross-check old vs. new behavior, especially cancel, back, error, and retry branches.
5. Remove the corresponding legacy class to avoid accidentally running duplicate scenarios.
6. Remove Vintage from the module only when no tests or suites still depend on the legacy model.

Never treat a higher test count as the sole goal. One test asserting the right outcome and service call count protects behavior better than many tests that call `startFlow` without checking results.

## 13. Practice Exercise

The steps below guide learners running in a practice project; this document does not claim the build commands were executed during authoring.

| Step | Action | Observable signal |
| --- | --- | --- |
| 1 | Create the flow and `BookingFlowTests` in the practice project | XML on classpath; tests compile |
| 2 | Add Vintage and enable JUnit Platform | All four legacy methods are discovered |
| 3 | Run only the legacy class selectively | Results contain exactly the four class tests |
| 4 | Temporarily change one assertion to an invalid state | Build fails and names the exact method |
| 5 | Restore the assertion and rerun | Results return to passing |
| 6 | Add the illustrative Jupiter class and its dependency | Both classes run together; example alone totals five tests |
| 7 | Temporarily restrict engines to Jupiter in a practice branch | Observe the legacy class drop out of the result list |
| 8 | Restore the mixed configuration and run the full module | Both legacy and Jupiter test lists are complete |
| 9 | Add a test for the `back` event from review | Returns to `chooseRoom`, reserve not called |
| 10 | Run from both the IDE and the build tool | Same key classes and methods execute |

Upon completion, learners should be able to explain why `junit:junit:4.13.2` still runs JUnit 3-style tests, why a BOM or `useJUnitPlatform()` alone is insufficient, and why a green build must still be checked against the executed test list. This is the foundation for keeping flow tests trustworthy when changing runners or gradually adopting a newer test model.
