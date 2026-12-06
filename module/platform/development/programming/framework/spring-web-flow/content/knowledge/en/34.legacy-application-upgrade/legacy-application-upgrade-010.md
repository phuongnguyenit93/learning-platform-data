# Verifying Legacy JUnit Test Suites and Test Engine Configuration

After upgrading a Spring Web Flow application, the build still passes green, yet the executed test count drops from dozens to just a few. No transition failures are reported because the legacy test classes were never run by the new engine at all. This is a form of lost regression protection easily mistaken for a successful upgrade.

This lesson belongs to the **Legacy Application Upgrade** chapter of the **SPRING_WEB_FLOW** module. Its focus is identifying the JUnit model of the legacy test suite, configuring the right engine and build tool, and proving that checks for states, events, binding, validation, scopes, and recovery still execute after the upgrade.

## 1. Distinguish Test Code, Engine, and Runner Tooling

For a test to run, several layers must align:

```text
Test class / method
        ↓
Discovery rules and filters of the task/plugin
        ↓
JUnit Platform and corresponding engine, if using Platform
        ↓
Lifecycle, fixtures, assertions, and result reporting
```

Having a dependency containing `@Test` only lets the code compile. It does not prove the runtime includes a matching engine or that the build task selects the right classes.

| Component | Role |
| --- | --- |
| JUnit 3 | `TestCase` model, `public void test...()` methods, and `setUp()`/`tearDown()` |
| JUnit 4 | `org.junit.Test` annotation model, runners, rules, and matching lifecycle |
| JUnit Jupiter | `org.junit.jupiter.api.*` model, extensions, and the Jupiter engine |
| JUnit Platform | Infrastructure for discovering and executing test engines |
| JUnit Vintage | Engine executing JUnit 3/4 tests on JUnit Platform |
| Maven Surefire/Failsafe, Gradle `Test`, IDE | Selects tasks, classpaths, filters, and execution integration |

JUnit Vintage requires JUnit 4.12 or higher on the classpath/module path; the JUnit 4 library includes the `junit.framework` compatibility API for JUnit 3–style tests. JUnit 6 documentation also marks Vintage as deprecated and positions it for temporary migration use rather than an indefinite support commitment. See [JUnit User Guide: Overview](https://docs.junit.org/6.0.2/overview).

Select the JUnit line based on the project's JVM and tooling. For example, JUnit 6 requires Java 17 or higher; do not bump the BOM to a new line just to fix a missing engine while ignoring the current Java baseline.

## 2. Why Can Web Flow Tests Still Be JUnit 3?

Familiar XML flow test support classes follow an inheritance chain like:

```text
junit.framework.TestCase
    └── AbstractFlowExecutionTests
          └── AbstractExternalizedFlowExecutionTests
                └── AbstractXmlFlowExecutionTests
                      └── CheckoutFlowExecutionTests
```

`AbstractFlowExecutionTests` extends `junit.framework.TestCase`; see the [AbstractFlowExecutionTests API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/test/execution/AbstractFlowExecutionTests.html). Therefore, upgrading Spring or adding Jupiter does not automatically change the execution model of these subclasses.

Example legacy test valid under the base class convention:

```java
public void testStartFlow() {
    startFlow(new MockExternalContext());
    assertCurrentStateEquals("edit");
}
```

The method does not need Jupiter's `@Test` to be discovered as a JUnit 3–style test. Renaming it to `startsAtEdit()` and merely adding the Jupiter annotation changes the execution model, not just the naming style.

The inheritance hierarchy and test declaration conventions appear in the [AbstractXmlFlowExecutionTests API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/test/execution/AbstractXmlFlowExecutionTests.html).

## 3. Inventory the Test Suite Before Changing Configuration

Before upgrading, record key class names, test counts, the tasks running them, and outcomes. After upgrading, compare the exact same scope instead of staring only at `BUILD SUCCESS`.

| Code Signal | Initial Classification | What to Check |
| --- | --- | --- |
| Directly or indirectly `extends TestCase` | JUnit 3–style test | `test...` methods, lifecycle, and engine/runner |
| `extends AbstractXmlFlowExecutionTests` | Web Flow harness using `TestCase` model | Do legacy tests still run under Vintage or equivalent? |
| `import org.junit.Test` | JUnit 4 annotated test | Runners, rules, JUnit 4 runtime, and Vintage on Platform |
| `import org.junit.jupiter.api.Test` | Jupiter test | Jupiter engine and extensions |
| `@RunWith(SpringRunner.class)` | JUnit 4 Spring integration | Do not swap mechanically for Jupiter annotations |
| `@ExtendWith(SpringExtension.class)` | Jupiter Spring integration | Does it provide the required context and lifecycle? |
| `suite()` or dedicated suite classes | Test aggregation mechanism | Does the suite omit classes or cause duplicate runs? |

In the project being upgraded, source searches can help build the inventory, for example:

```powershell
rg -n 'AbstractXmlFlowExecutionTests|junit\.framework\.TestCase|org\.junit\.Test|org\.junit\.jupiter\.api\.Test' src/test

rg -n 'setUp\(|tearDown\(|@RunWith|@ExtendWith|@BeforeEach|@Before|suite\(' src/test
```

These commands illustrate how practitioners inspect their own project. String searches do not replace reading superclasses, as many tests inherit through internal base classes without mentioning these names directly in the file.

### Build a Task and Engine Ownership Map

```text
CheckoutFlowExecutionTests → test task → TestCase model → Vintage on Platform
DraftPolicyTests          → test task → Jupiter
CheckoutMvcIT             → integrationTest/Failsafe task → Jupiter + Spring
```

Task names are merely project conventions. What matters is that every class has an explicit execution home, is neither dropped between two tasks nor accidentally executed twice.

## 4. Recognizing Lifecycle Bugs When Mixing Models

Three fixture setup approaches look similar yet do not substitute for one another:

| Model | Before Each Test | After Each Test |
| --- | --- | --- |
| JUnit 3 `TestCase` | Override `setUp()` | Override `tearDown()` |
| JUnit 4 annotations | `@Before` | `@After` |
| Jupiter | `@BeforeEach` | `@AfterEach` |

In a standard `TestCase` run, `setUp()` and `tearDown()` form the lifecycle contract. The [JUnit TestCase source](https://github.com/junit-team/junit4/blob/main/src/main/java/junit/framework/TestCase.java) shows the sequence calling setup, test, and teardown. JUnit 4 also uses [JUnit3Builder](https://github.com/junit-team/junit4/blob/main/src/main/java/org/junit/internal/builders/JUnit3Builder.java) to recognize `TestCase` subclasses and pick the right runner.

A common mistake:

```java
public class CheckoutFlowExecutionTests extends AbstractXmlFlowExecutionTests {
    private OrderService orderService;

    @org.junit.jupiter.api.BeforeEach
    void prepare() {
        orderService = new StubOrderService();
    }

    public void testConfirm() {
        // When this case runs under the TestCase/Vintage model,
        // Jupiter's BeforeEach annotation does not supply setup for it.
    }
}
```

The result can be uninitialized dependencies or tests running against stale state. Changing `@BeforeEach` to `@Before` is also not the right default fix for a subclass still using the `TestCase` model.

If keeping the legacy model, prepare fixtures by overriding the proper contract:

```java
@Override
protected void setUp() throws Exception {
    super.setUp();
    orderService = new StubOrderService();
}
```

If overriding `tearDown()`, make sure to invoke the parent lifecycle when needed, typically inside `finally`. Also remember that if `setUp()` fails before the test runs, partially created resources cannot be assumed cleaned up by `tearDown()`; resource setup needs proper failure handling.

### Do Not Attach Two Models to the Same Method

A method both named `testConfirm()` and annotated with `org.junit.jupiter.api.Test` inside a `TestCase` subclass can be discovered by multiple engines depending on discovery rules. Fixtures, lifecycles, or side effects may then execute twice.

Choose one model per class during the transition phase. Calling a Jupiter assertion inside a legacy test does not switch engines; assertions are plain Java calls, whereas discovery and lifecycle are governed by the execution model.

## 5. Keeping Legacy Tests Running on Platform Intentionally

A transitional setup can keep both Jupiter and Vintage active:

```text
TestCase / JUnit 4 tests → Vintage
Jupiter tests            → Jupiter engine
Both run via             → JUnit Platform
```

The goal is maintaining regression protection while upgrading the application, then gradually migrating eligible test groups. You do not need to rewrite every flow test before proving the existing suite still runs.

### Gradle Kotlin DSL Example

```kotlin
val junitVersion: String by project

dependencies {
    testImplementation(platform("org.junit:junit-bom:$junitVersion"))

    testImplementation("org.junit.jupiter:junit-jupiter")
    testImplementation("junit:junit:4.13.2")

    testRuntimeOnly("org.junit.vintage:junit-vintage-engine")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform {
        includeEngines("junit-jupiter", "junit-vintage")
    }
}
```

`junitVersion` must be declared according to your project's selected version set, such as in build version management. The BOM aligns Platform/Jupiter/Vintage artifacts of that line; never assume Platform version numbers always equal Jupiter's across every JUnit generation.

If Spring Boot or an organizational platform already manages JUnit, pick one authoritative version source rather than importing a second BOM that causes unintended overrides.

`testRuntimeOnly` fits engines and launchers not directly invoked by test code. If tests use launcher APIs, place that dependency on the compile classpath accordingly. JUnit 4 is declared explicitly because tests or superclasses reference `junit.framework`/`org.junit`.

`useJUnitPlatform()` and engine/launcher dependencies are documented in [Gradle: Testing in Java & JVM projects](https://docs.gradle.org/current/userguide/java_testing.html).

The `includeEngines(...)` filter in the example intentionally preserves both engines. If the project uses another engine, adjust or drop that restriction; including only `junit-jupiter` silently excludes Vintage tests even when the Vintage JAR is present.

If integration tasks use separate source sets or classpaths, verify they receive the required dependencies. Calling `useJUnitPlatform()` on a task does not automatically add engines to that task's classpath.

### Maven Example

The snippet below uses version properties declared by the project. It illustrates aligned management, not a standalone runnable POM.

```xml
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

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <version>${maven-surefire-plugin.version}</version>
            <configuration>
                <failIfNoTests>true</failIfNoTests>
            </configuration>
        </plugin>
    </plugins>
</build>
```

Choose a Surefire version supporting JUnit Platform and compatible with your JUnit/JDK choices. Provider selection mechanisms vary by plugin version: Surefire 3.6.0+ docs describe running JUnit via Platform and supporting Vintage for JUnit 4.12+. Do not apply an old plugin's provider matrix mechanically to a newer plugin. See [Maven Surefire: Using JUnit](https://maven.apache.org/surefire/maven-surefire-plugin/examples/junit.html).

Some plugins auto-wire an appropriate engine; always inspect the actual resolved provider/runtime rather than inferring from declared dependencies alone. Explicit configuration is still needed to avoid overriding engines with mismatched versions.

`failIfNoTests` catches tasks executing zero tests within their configured scope. It does not catch cases where Jupiter runs 10 tests while all 40 legacy tests are skipped. In multi-module builds, apply this policy only to modules/tasks expected to have tests.

## 6. A Legacy Web Flow Test Class With an Explicit Lifecycle

Suppose the app has an illustrative flow starting at `edit` and allowing cancellation:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
          https://www.springframework.org/schema/webflow/spring-webflow.xsd">
    <view-state id="edit" view="checkoutForm">
        <transition on="cancel" to="cancelled" bind="false" />
    </view-state>
    <end-state id="cancelled" />
</flow>
```

The path in the test below illustrates where the XML lives inside the app under test. In a real project, point to actual production definitions and matching dependencies.

```java
package com.example.webflow;

import org.springframework.webflow.engine.builder.support.FlowDefinitionResource;
import org.springframework.webflow.engine.builder.support.FlowDefinitionResourceFactory;
import org.springframework.webflow.test.MockExternalContext;
import org.springframework.webflow.test.execution.AbstractXmlFlowExecutionTests;

public class CheckoutFlowExecutionTests extends AbstractXmlFlowExecutionTests {
    private boolean fixtureReady;

    @Override
    protected void setUp() throws Exception {
        super.setUp();
        fixtureReady = true;
    }

    @Override
    protected FlowDefinitionResource getResource(
            FlowDefinitionResourceFactory factory) {
        return factory.createFileResource(
                "src/main/webapp/WEB-INF/flows/checkout/checkout-flow.xml");
    }

    public void testStartsAtEdit() {
        assertTrue("Fixture must be initialized", fixtureReady);

        startFlow(new MockExternalContext());

        assertCurrentStateEquals("edit");
    }

    public void testCancelEndsWithCancelled() {
        assertTrue("Fixture must be initialized", fixtureReady);
        startFlow(new MockExternalContext());

        MockExternalContext context = new MockExternalContext();
        context.setEventId("cancel");
        resumeFlow(context);

        assertFlowExecutionEnded();
        assertFlowExecutionOutcomeEquals("cancelled");
    }

    @Override
    protected void tearDown() throws Exception {
        try {
            fixtureReady = false;
        } finally {
            super.tearDown();
        }
    }
}
```

The example adds no Jupiter annotations. Two `public void test...()` methods paired with `setUp()` consistently express the `TestCase` model. The `fixtureReady` assertion merely demonstrates checking that setup ran; real fixtures construct stubs, test data, and resources instead of a flag.

This tests flow definition execution in a mock environment. It does not prove real JSP rendering, HTTP binding, CSRF, or real session stores work. MVC integration tests using a different JUnit model may reside in separate classes with their own engine and lifecycle.

## 7. Check Class Names, Filters, and Tasks Before Blaming a Missing Engine

Missing test execution does not always mean Vintage is missing. A task filter may have excluded the class before it ever reached the engine.

### Maven Surefire and Failsafe

Surefire includes these patterns by default:

```text
Test*.java
*Test.java
*Tests.java
*TestCase.java
```

Thus `CheckoutFlowExecutionTests` matches `*Tests`. Default patterns and customization are covered in [Surefire: Inclusions and Exclusions](https://maven.apache.org/surefire/maven-surefire-plugin/examples/inclusion-exclusion.html).

Failsafe uses different defaults, including `IT*.java`, `*IT.java`, and `*ITCase.java`; see [Failsafe: Inclusions and Exclusions](https://maven.apache.org/surefire/maven-failsafe-plugin/examples/inclusion-exclusion.html). A class named `CheckoutMvcIT` will not run under `mvn test` if the project delegates it to Failsafe during the integration lifecycle.

To execute integration tasks, the project needs appropriate Failsafe executions/goals and must run through `verify`; merely adding JUnit dependencies does not configure that lifecycle. Nor should you rename classes en masse just to "make them run" if renaming shifts responsibility from integration tasks to unit tasks.

### Other Filters

- `include`/`exclude` rules on plugins or Gradle tasks.
- `includeEngines`/`excludeEngines` on Platform.
- Jupiter Tags or JUnit 4 Categories and their mappings.
- Unexecuted build profiles, source sets, or modules.
- Tests skipped/disabled or aborted by assumptions.
- Legacy manually listed suites that omit newer classes or duplicate runs.
- IDE runner configurations diverging from CI tasks.

Do not rely permanently on `--tests` or `-Dtest` to patch broken suite discovery. Targeting one class aids diagnostics; the full suite still requires accurate discovery rules.

## 8. Prove Tests Executed via Reports and Scope Comparison

In an application project, you can run one representative class first:

```powershell
.\mvnw.cmd "-Dtest=CheckoutFlowExecutionTests" test
```

Or with Gradle:

```powershell
.\gradlew.bat test --tests "com.example.webflow.CheckoutFlowExecutionTests" --rerun-tasks
```

Then execute the full task configured by the project:

```powershell
.\mvnw.cmd verify
```

Or:

```powershell
.\gradlew.bat test
```

If Gradle defines dedicated integration tasks, run those too; `test` does not automatically include custom source sets. In multi-module builds, target the right module or reactor/build scope.

### Read Reports Instead of Only Exit Codes

Common default locations, which may be customized:

```text
Maven Surefire: target/surefire-reports
Maven Failsafe: target/failsafe-reports
Gradle:        build/test-results/<task-name>
Gradle HTML:   build/reports/tests/<task-name>
```

Cross-check at least class names, critical test method names, executed/skipped/failure counts, and the executing task. If the tool reports unique IDs or engines, verify those too; do not assume every XML format prints engine names directly.

Example desired evidence:

| Group | Before Upgrade | After Upgrade | Conclusion |
| --- | --- | --- | --- |
| Flow `TestCase` suite | Startup, confirm, cancel, recovery present | Same cases appear in reports | Legacy protection intact |
| Action Jupiter suite | Business rules present | Matching cases still execute | New engine active |
| MVC integration | Binding, validation, session present | Integration task reports full scope | Classes outside unit task not dropped |

Test counts can legitimately shift when splitting, merging, or parameterizing tests. Do not chase identical raw counts at all costs; explain any delta and prove old behaviors remain covered.

During configuration verification on a controlled working branch, you can temporarily invert an assertion in a critical test to prove the task actually fails on that assertion, then revert it immediately. Never leave such negative checks in committed code, and never confuse "no tests found" with running tests and catching wrong behavior.

## 9. Symptom-Based Diagnostics

| Symptom | Investigate First |
| --- | --- |
| Green build, zero tests run | Task discovery, skip flags, classpath, and engines |
| Jupiter runs, legacy Web Flow tests vanish | Vintage/legacy JUnit runner and engine filters |
| `NoClassDefFoundError: junit/framework/TestCase` | Missing legacy JUnit API on test runtime classpath |
| Tests discovered, yet stubs are null | Mixed lifecycle models or `setUp` never invoked |
| Order submission action invoked twice | Duplicate engine discovery, duplicate suites, or repeated tasks |
| Runs in IDE, skipped in CI | IDE runner vs. CI profiles/modules/tasks and CI classpath |
| `NoSuchMethodError` in JUnit Platform | Mismatched Platform/Jupiter/Vintage/launcher or provider artifacts |
| `javax.servlet`/`jakarta.servlet` error after tests run | Spring/Servlet/mock web stack compatibility; not necessarily the engine |
| Integration cases never appear | Failsafe or integration task never configured/invoked |

Inspect test runtime dependencies whenever version skew is suspected:

```powershell
.\mvnw.cmd dependency:tree "-Dincludes=junit:*,org.junit:*,org.junit.platform:*,org.junit.jupiter:*,org.junit.vintage:*"
```

Or:

```powershell
.\gradlew.bat dependencies --configuration testRuntimeClasspath

.\gradlew.bat dependencyInsight --dependency junit-platform --configuration testRuntimeClasspath
```

A `junit-jupiter-api` dependency alone is not proof that the Jupiter engine runs. Conversely, adding Vintage will not fix an overly old plugin, overly restrictive filters, or an uninvoked task.

If test classes use Spring TestContext, check both the runner/extension and context configuration. `@RunWith(SpringRunner.class)` on JUnit 4 classes and `@ExtendWith(SpringExtension.class)` on Jupiter are distinct execution contracts; never swap the annotation alone while ignoring lifecycle, transactions, or remaining rules.

## 10. Gradually Migrating to Jupiter Without Losing Test Contracts

A practical migration sequence:

1. Keep the legacy suite running via compatibility support and document scope evidence.
2. Pick a simple group, such as POJO action or validator tests free of the `TestCase` harness.
3. Migrate all related annotations, lifecycles, rules/runners, and assertions together.
4. Run the new class standalone and verify parity with the old class.
5. Remove the old execution path for the migrated group to prevent double runs.
6. Retain legacy flow tests until a verified replacement harness or structure exists.
7. Remove Vintage only when no remaining test groups or superclasses depend on the old model.

Example standalone Jupiter class:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class QuantityPolicyTests {
    private QuantityPolicy policy;

    @BeforeEach
    void prepare() {
        policy = new QuantityPolicy();
    }

    @Test
    void rejectsZeroQuantity() {
        assertFalse(policy.accepts(0));
    }

    @Test
    void acceptsPositiveQuantity() {
        assertTrue(policy.accepts(2));
    }

    static class QuantityPolicy {
        boolean accepts(int quantity) {
            return quantity > 0;
        }
    }
}
```

`QuantityPolicy` is an example business object from the application, not a Web Flow API. This class does not extend `TestCase`, so Jupiter annotations and lifecycles express the new model cleanly.

### Commonly Missed Changes During Migration

| Legacy Contract | What to Review When Migrating |
| --- | --- |
| JUnit 4 `@Test(expected = ...)` | Wrap only the target call in `assertThrows` |
| `@Rule`/`@ClassRule` | Equivalent Jupiter Extension or purposeful mechanism |
| `@Before`/`@After` or `setUp`/`tearDown` | New lifecycle annotations and superclass calls |
| Spring or Mockito Runner | New extension/config and mock initialization timing |
| Assertions with message first | Jupiter normally places failure messages after compared values |
| Timeout | Check thread/transaction effects rather than converting mechanically |
| Legacy Categories and Suites | New tags/discovery/tasks must preserve the same scope |

Annotations, assertions, and migration guidance are covered in the [JUnit 5 User Guide](https://docs.junit.org/5.12.1/user-guide/index.html). Always consult documentation matching your project's JUnit line, especially when upgrading both platform and build plugin majors.

Never migrate an `AbstractXmlFlowExecutionTests` subclass to Jupiter merely by stripping `test` prefixes and slapping on `@Test`. If replacing the harness, explicitly re-establish XML loading, execution creation, stub registration, state resets, and outcome checks. Any custom wrapper also needs a clear lifecycle; calling legacy test methods directly will not invoke setup/teardown like a runner does.

## 11. Completion Criteria for Auditing a Legacy Test Suite

The audit is complete when you have evidence for:

- Every test group is classified by execution model and owning build task.
- Engines/providers and runtime dependencies align with those models.
- Critical test cases appear in post-upgrade test reports.
- Setup/teardown, mocks, test data, and transactions follow the proper lifecycle.
- No classes run twice unintentionally.
- Any count deltas are explained by intentional changes.
- CI and documented local commands cover the exact protected scope.
- Keeping Vintage or scheduling its removal matches the selected JUnit baseline.

Web Flow behaviors worth keeping on your comparison checklist include: startup, valid events, error branches, back navigation, cancellation, subflow outputs, and recovery. Integration-layer binding, validation, and session tests must also retain clear execution homes.

A green build matters only when the necessary tests actually executed. For legacy Spring Web Flow apps, tracing the JUnit inheritance chain, verifying engines, and cross-checking reports preserve regression safety before further modernizing the test suite.
