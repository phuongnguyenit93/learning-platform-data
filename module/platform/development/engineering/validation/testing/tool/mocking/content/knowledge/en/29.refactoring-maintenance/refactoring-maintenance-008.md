# Checking Interactions Between Mocking Agents and Coverage Tools

## 1. Why Can Coverage Change with the Exact Same Test Suite?

A Java team can run into a puzzling situation:

- Mockito unit tests pass **green** on a developer's machine.
- Enabling JaCoCo to measure coverage reports **0%** on some classes, missing data, or new tests start failing when mocking `final` classes, static methods, or constructors.
- Running a single test passes, yet running the full suite on CI fails with errors mentioning **Java agent**, **Byte Buddy**, **instrumentation**, or **class transformation**.
- After upgrading the JDK, Mockito prints a dynamic agent loading warning, even though tests and coverage reports previously worked.

To diagnose accurately, separate two questions:

1. **Which objects' behavior did Mockito replace, and at which boundary?**
2. **Which bytecode did the coverage tool observe actually executing?**

Mockito can use *bytecode instrumentation* to construct certain kinds of mocks. JaCoCo also uses a Java agent to insert coverage probes into bytecode. Both tools can participate in the test JVM simultaneously, yet **their purposes and signals are not the same**.

**Core principle:** Calling a mock does not mean its real implementation executed. If a test simply calls a method on a mock and receives a stubbed result, seeing 0% coverage on the real method is usually **expected behavior**, not a conflict between agents.

This lesson belongs to the **Refactoring and Maintenance** chapter of the module practicing test doubles and Mockito in Java: using stubs, matchers, `verify`, and `ArgumentCaptor` in right measure, while maintaining the test environment across JDK, Mockito, JaCoCo, and build-tool upgrades.

### Learning Objectives

After this lesson, you can:

1. Distinguish Java agents, mock makers, and coverage instrumentation.
2. Explain why real code inside a mocked collaborator is not counted toward coverage.
3. Inspect Mockito inline / Byte Buddy and JaCoCo operating together in a test JVM.
4. Configure and verify Java agents via Gradle/Maven without hiding JVM options.
5. Diagnose 0% coverage, dynamic attach warnings, transformation errors, and mis-scoped reports.
6. Confirm that valid refactors do not break tests and coverage measures **executed business code**.

## 2. Three Layers Often Lumped Together as "Mocking Agent"

| Component | Role | Typical Activity |
| --- | --- | --- |
| **Mockito API** | Creates mocks/spies, stubs responses, and verifies invocations | `mock(...)`, `@Mock`, `when(...).thenReturn(...)`, `verify(...)` |
| **Mock maker + Byte Buddy** | Generates/transforms classes so Mockito intercepts calls in certain modes | Subclassing, inline mocking, redefinition/retransformation depending on mock type |
| **Java instrumentation agent** | Participates in JVM class loading/transformation | `-javaagent:path/to/agent.jar` or runtime attach when supported |
| **JaCoCo Java agent** | Inserts probes and records execution data for coverage | JaCoCo agent in test JVM; HTML/XML reports from execution data |

Mockito 5 uses the **inline mock maker** by default in supported environments, enabling mocking of many `final` classes/methods and scoped static/constructor mocking. Depending on JDK version and execution setup, Mockito/Byte Buddy may require `java.lang.instrument.Instrumentation`; if not provided at startup, Mockito may attempt **dynamic attach**.

JaCoCo has its own Java agent. When enabling the Gradle JaCoCo plugin or Maven `jacoco:prepare-agent` goal normally, the test JVM is configured with JaCoCo's agent. JaCoCo measures executed code via probes in bytecode; it **does not check Mockito verifications** and **does not infer behavior from stubbing**.

### 2.1. Instrumentation Lifecycle Diagram

```mermaid
flowchart TD
    A["Gradle/Maven launches test JVM"] --> B["JaCoCo agent initializes coverage"]
    A --> C["Mockito/Byte Buddy obtains Instrumentation when needed"]
    B --> D["JVM loads/transforms classes"]
    C --> D
    D --> E["JUnit runs real SUT and mocks"]
    E --> F["JaCoCo records execution data"]
    E --> G["Mockito records mock invocations"]
    F --> H["JaCoCo builds report from class files and data"]
    G --> I["Mockito verify(...) evaluates interactions"]
```

This is a conceptual diagram, **not asserting a fixed transformation order**. Actual ordering depends on JVM startup options, class-loading timing, runtime retransformation, and tool versions. When the same class is transformed by multiple tools, compatibility must be verified with the real test suite; reordering agents is not a universal fix.

### 2.2. What Counts as Coverage?

JaCoCo analyzes bytecode instructions/branches marked as executed according to agent-collected data. It does **not** treat:

- a `when(mock.method()).thenReturn(...)`,
- a `verify(mock).method(...)`,
- an instantiated mock object, or
- an implementation merely sitting on the classpath

as evidence that **the collaborator's real method body executed**.

When the real SUT executes, JaCoCo can record coverage for **the SUT**. When a collaborator is mocked and its real method does not execute, the collaborator's code gets no coverage from that call. That is a unit-test isolation choice, not a measurement bug.

## 3. Look at the Actual Executed Code, Not Just Percentages

Suppose a service computes shipping fees:

```java
public final class ShippingService {
    private final RateGateway gateway;

    public ShippingService(RateGateway gateway) {
        this.gateway = gateway;
    }

    public long total(long goodsVnd, String region) {
        if (goodsVnd <= 0) {
            throw new IllegalArgumentException("goods must be positive");
        }
        if (goodsVnd >= 300_000L) {
            return goodsVnd;
        }
        return Math.addExact(goodsVnd, gateway.feeFor(region));
    }
}
```

If a test stubs `gateway.feeFor("HCM")` to return `15_000L` and calls `service.total(100_000L, "HCM")`:

1. `ShippingService`'s constructor and real logic execute.
2. Mockito supplies the faked fee from `RateGateway`.
3. The body of an HTTP adapter implementing `RateGateway` **does not run**.
4. `verify(gateway).feeFor("HCM")` only checks the invocation; it does not run the adapter.

| Class / Method | Does This Unit Test Run Real Code? | Expected Coverage |
| --- | --- | --- |
| `ShippingService.total(...)` | **Yes** | Exercised branches can be recorded |
| `RateGateway.feeFor(...)` on mock | **No** | Not evidence of implementation coverage |
| Real HTTP adapter implementing `RateGateway` | **No** | Needs separate adapter tests if coverage is desired |
| Mockito/Byte Buddy internals | Infrastructure activity, not a business coverage target | Usually should not appear in product reports |

Therefore, before "fixing coverage", clarify **the test scope and type**. A report showing 0% on an adapter can be completely accurate if every test only mocks the interface; to measure the adapter, test the real adapter rather than trying to force Mockito or JaCoCo to mark unexecuted code.

## 4. Complete Java 17 Example: Mock Boundaries While Keeping Domain Logic Real

In this section, we build a test illustrating the difference between **real service/policy coverage** and mocked implementations.

Illustrative rules:

- `subtotalVnd` must be positive.
- `REGULAR` customers receive no discount.
- `VIP` customers receive a 10% discount, truncating fractional VND.
- If discounted goods total 300,000 VND or more, shipping is free.
- Otherwise, `ShippingFeePort` supplies the regional shipping fee.
- Negative shipping fees are invalid and must be rejected.

We create **real domain policies** and mock **two external dependency ports**.

### 4.1. Domain Enum, Policy, and Ports

Each public declaration goes in its own file under `src/main/java/com/example/checkout/`.

`CustomerTier.java`:

```java
package com.example.checkout;

public enum CustomerTier {
    REGULAR,
    VIP
}
```

`DiscountPolicy.java`:

```java
package com.example.checkout;

import java.util.Objects;

public final class DiscountPolicy {
    public long discountVnd(long subtotalVnd, CustomerTier tier) {
        if (subtotalVnd <= 0) {
            throw new IllegalArgumentException("subtotal must be positive");
        }
        Objects.requireNonNull(tier, "tier");
        return switch (tier) {
            case REGULAR -> 0L;
            case VIP -> Math.multiplyExact(subtotalVnd, 10L) / 100L;
        };
    }
}
```

`CustomerTierPort.java`:

```java
package com.example.checkout;

public interface CustomerTierPort {
    CustomerTier tierOf(String customerId);
}
```

`ShippingFeePort.java`:

```java
package com.example.checkout;

public interface ShippingFeePort {
    long feeFor(String region);
}
```

`DiscountPolicy` is a pure domain calculation executable in memory. Mocking it too would drop policy coverage **simply because tests intentionally bypassed the real method**.

### 4.2. SUT and Result

`CheckoutQuote.java`:

```java
package com.example.checkout;

public record CheckoutQuote(
        long subtotalVnd,
        long discountVnd,
        long shippingVnd,
        long totalVnd) {}
```

`CheckoutQuoteService.java`:

```java
package com.example.checkout;

import java.util.Objects;

public final class CheckoutQuoteService {
    private static final long FREE_SHIPPING_THRESHOLD = 300_000L;

    private final CustomerTierPort tierPort;
    private final ShippingFeePort shippingPort;
    private final DiscountPolicy policy;

    public CheckoutQuoteService(
            CustomerTierPort tierPort,
            ShippingFeePort shippingPort,
            DiscountPolicy policy) {
        this.tierPort = Objects.requireNonNull(tierPort, "tierPort");
        this.shippingPort = Objects.requireNonNull(shippingPort, "shippingPort");
        this.policy = Objects.requireNonNull(policy, "policy");
    }

    public CheckoutQuote quote(
            String customerId, String region, long subtotalVnd) {
        if (customerId == null || customerId.isBlank()
                || region == null || region.isBlank()
                || subtotalVnd <= 0) {
            throw new IllegalArgumentException("Invalid checkout request");
        }

        CustomerTier tier = Objects.requireNonNull(
                tierPort.tierOf(customerId), "Customer tier is missing");

        long discount = policy.discountVnd(subtotalVnd, tier);
        long afterDiscount = Math.subtractExact(subtotalVnd, discount);

        long shipping = 0L;
        if (afterDiscount < FREE_SHIPPING_THRESHOLD) {
            shipping = shippingPort.feeFor(region);
            if (shipping < 0) {
                throw new IllegalStateException("Invalid shipping fee");
            }
        }

        return new CheckoutQuote(
                subtotalVnd,
                discount,
                shipping,
                Math.addExact(afterDiscount, shipping));
    }
}
```

When tests call `quote(...)`, the real SUT and policy run; Mockito only supplies data from the tier/fee ports. No real database, HTTP call, or shipping carrier is accessed.

### 4.3. JUnit Jupiter Test with `MockitoExtension`

Create `src/test/java/com/example/checkout/CheckoutQuoteServiceTest.java`:

```java
package com.example.checkout;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class CheckoutQuoteServiceTest {
    @Mock CustomerTierPort tierPort;
    @Mock ShippingFeePort shippingPort;

    private CheckoutQuoteService service;

    @BeforeEach
    void setUp() {
        service = new CheckoutQuoteService(
                tierPort, shippingPort, new DiscountPolicy());
    }

    @Test
    void vipDiscountAndShippingExecuteRealBusinessLogic() {
        when(tierPort.tierOf("C-VIP")).thenReturn(CustomerTier.VIP);
        when(shippingPort.feeFor("HCM")).thenReturn(15_000L);

        CheckoutQuote result =
                service.quote("C-VIP", "HCM", 200_000L);

        assertEquals(
                new CheckoutQuote(200_000L, 20_000L, 15_000L, 195_000L),
                result);
        verify(shippingPort).feeFor("HCM");
    }

    @Test
    void freeShippingSkipsExternalLookup() {
        when(tierPort.tierOf("C-REG"))
                .thenReturn(CustomerTier.REGULAR);

        CheckoutQuote result =
                service.quote("C-REG", "HN", 300_000L);

        assertEquals(
                new CheckoutQuote(300_000L, 0L, 0L, 300_000L),
                result);
        verifyNoInteractions(shippingPort);
    }

    @Test
    void rejectsNegativeShippingFee() {
        when(tierPort.tierOf("C-REG"))
                .thenReturn(CustomerTier.REGULAR);
        when(shippingPort.feeFor("HCM")).thenReturn(-1L);

        assertThrows(IllegalStateException.class,
                () -> service.quote("C-REG", "HCM", 100_000L));
    }

    @Test
    void validatesBeforeConsultingAnyPort() {
        assertThrows(IllegalArgumentException.class,
                () -> service.quote(" ", "HCM", 100_000L));
        verifyNoInteractions(tierPort, shippingPort);
    }
}
```

In this test's JaCoCo report:

- `CheckoutQuoteService` executes and has multiple branches covered.
- Real `DiscountPolicy` executes for both `VIP` and `REGULAR` tiers.
- `CustomerTierPort` and `ShippingFeePort` are mocked interfaces; tests **do not execute adapter implementations**.
- `verify(...)` protects contractual interactions without increasing adapter code coverage.

**Do not expect 100% branch coverage from these four tests alone.** They do not cover all cases: `null` tier, multiple invalid-input forms, rounding boundaries, and overflow. This example demonstrates the relationship between real code execution and coverage tools, not a complete suite.

## 5. Separating "Code Did Not Run" from "Agent Failed to Record Data"

Two symptoms look alike on dashboards yet require different resolutions:

### Case A — Proper Mock, 0% Adapter Coverage

```java
when(shippingPort.feeFor("HCM")).thenReturn(15_000L);

CheckoutQuote quote = service.quote("C-VIP", "HCM", 200_000L);

verify(shippingPort).feeFor("HCM");
```

If `HttpShippingFeeAdapter` was never instantiated or invoked in the test, JaCoCo cannot mark lines inside that adapter as executed. **This is not a JaCoCo–Mockito conflict.** To test the adapter, instantiate the real adapter and use an appropriate HTTP test/mock server to verify URIs, status codes, and JSON.

### Case B — Real Service Ran Yet Report Still Shows 0%

If `CheckoutQuoteService.quote(...)` was genuinely invoked by JUnit and assertions ran across branches, yet the report still shows **0% for the SUT itself**, investigate collection/reporting configuration:

- Was the test JVM launched with the JaCoCo agent?
- Did tests run inside another forked JVM that was not instrumented?
- Does an execution data file exist from this run?
- Does the report task depend on the test execution task?
- Is the report reading **class files from the exact same build** and data from the right module/variant?
- Is an exclude filter hiding the target class/package?
- Was the `.exec` file deleted or overwritten after running tests?
- If using offline instrumentation, are transformed class files being passed into reporting improperly?
- Are there class ID mismatches, transformation errors, or JDK support errors in logs?

**Rule:** Before concluding two agents "clash", run a minimal check with an **unmocked real class** executing and verify whether JaCoCo records it. Only then do you have valid evidence of an instrumentation or reporting issue.

## 6. Plain Mocks, Spies, Static Mocks: How Does Coverage Differ?

| Test Double Type | Does Real Method Body Run? | Implication for JaCoCo |
| --- | --- | --- |
| `mock(Repository.class)` with `thenReturn(...)` | Usually **no** | Only SUT code calling the mock can be covered |
| `@Mock` with `verify(...)` | Does not run collaborator body merely due to verification | `verify` does not alter coverage |
| `spy(realObject)`, unstubbed method called | **Yes**, when the real method runs | Real method code can be covered |
| `doReturn(...).when(spy).method(...)` | Stubbed method body **does not** run on invocation | Does not automatically cover that method |
| `mockStatic(Utility.class)` with stubbed static method | Stubbed body does not run for real | Never treat static mocking as testing utility logic |
| `mockConstruction(Client.class)` | Constructor mocked/intercepted per Mockito rules instead of normal init | Does not prove real constructor/transport executed |

Example:

```java
DiscountPolicy realPolicy = new DiscountPolicy();
assertEquals(20_000L,
        realPolicy.discountVnd(200_000L, CustomerTier.VIP));
```

This test executes the real policy. By contrast:

```java
DiscountPolicy policyMock = mock(DiscountPolicy.class);
when(policyMock.discountVnd(200_000L, CustomerTier.VIP))
        .thenReturn(20_000L);

assertEquals(20_000L,
        policyMock.discountVnd(200_000L, CustomerTier.VIP));
```

only confirms Mockito returns the stubbed value; it **does not prove** `DiscountPolicy`'s discount formula executed. If policy coverage is expected to rise, the fix is not swapping agents—it is using the **real object** with requirement-driven assertions.

### 6.1. Spies Are an Exception Requiring Precision

```java
DiscountPolicy spyPolicy = spy(new DiscountPolicy());
assertEquals(20_000L,
        spyPolicy.discountVnd(200_000L, CustomerTier.VIP));
```

When unstubbed, a spy executes the real method and JaCoCo can record that code. Yet a spy is not the preferred way to "gain coverage"; using a real object is simpler.

With a spy, `when(spy.method()).thenReturn(...)` can **invoke the real method right during configuration**, causing unintended side effects and unexpected coverage. If you must stub a spy, consider:

```java
doReturn(20_000L)
        .when(spyPolicy).discountVnd(200_000L, CustomerTier.VIP);
```

In that case, do not use the test outcome to claim the real calculation method was verified. Coverage gained from a real call **during setup** also does not ensure assertions are bug-sensitive.

## 7. What Can Genuinely Conflict Between Java Agents?

JaCoCo and Mockito/Byte Buddy can both participate in **instrumentation**. Depending on mock types and setup, a class may:

1. Receive JaCoCo probes when loaded by the JVM.
2. Later be **retransformed** by Mockito inline / Byte Buddy to intercept method invocations.
3. Or pass through a different transformation sequence when the test JVM starts.

Most supported configurations of modern versions run fine together. However, when upgrading JDKs, compilers, agents, or enabling offline instrumentation, errors related to bytecode/transformer limits can occur.

Log symptoms to inspect:

- `MockitoInitializationException` or messages stating the inline mock maker could not initialize.
- `Could not modify all classes ...` / failure to mock a class due to instrumentation or retransformation failure.
- `Unsupported class file major version`, `IllegalClassFormatException`, `VerifyError`.
- Warnings or errors about dynamic agent attach on newer JDKs.
- JaCoCo reporting class ID mismatches or missing matching class files.
- Tests executing yet execution data remaining empty, missing, or unread by reporting.

**Not all of these errors come from combining JaCoCo and Mockito.** For example, "unsupported class file version" typically reflects a **tool version that does not yet support the current JDK's bytecode**. Read root causes and versions in logs before reordering agents.

### 7.1. Why Agent Ordering Is Not a Universal Cure-All

`-javaagent` options are loaded during JVM startup, yet tools may register transformers, load classes, and retransform at different points. Swapping two `-javaagent` flags might alter results for one specific combination, yet it:

- cannot fix **real code being mocked**,
- cannot fix a report pointing at the wrong module,
- cannot fix a Byte Buddy/JaCoCo version incompatible with the JDK,
- and does not guarantee every class gets retransformed properly.

Investigate instrumentation order **only after** verifying test scopes, versions, startup options, and execution data collection.

## 8. Java 21 and Mockito Self-Attach Agent Warnings

Starting in JDK 21, JEP 451 introduced warnings on **dynamic agent loading** in preparation for restricting dynamic attach in future releases. On certain Java/Mockito/Byte Buddy combinations, creating mocks via the inline maker can emit warnings like:

```text
WARNING: A Java agent has been loaded dynamically (...)
WARNING: Dynamic loading of agents will be disallowed
         by default in a future release.
```

This is an illustrative message, not exact verbatim output for every release. **The warning does not mean JaCoCo corrupted coverage** or that tests failed; it indicates an agent was attached to the JVM after startup.

The long-term fix per Mockito guidance on modern JDKs is **configuring Mockito as a startup Java agent**, rather than relying on dynamic self-attach in the test environment:

```text
java -javaagent:/path/to/mockito-core.jar ...
```

In a real build, pass the exact Mockito JAR supporting the agent entry point for **your chosen version**. The command snippet above illustrates syntax only, not a full runnable command.

### 8.1. Do Not Confuse Attach-Permitting Flags with Startup Configuration

Some guides mention `-XX:+EnableDynamicAgentLoading`. That flag governs JVM permission/capability for **dynamic agent loading** depending on JDK; it is **not equivalent** to initializing Mockito via `-javaagent` at startup, does not fix missing dependencies or bytecode incompatibility, and does not make coverage measurements more accurate.

Avoid applying unfamiliar JVM flags across all CI environments merely to silence warnings. Document explicitly:

1. Which JDK runs the test JVM?
2. Which Mockito and Byte Buddy versions are in use?
3. Which mock maker is active?
4. Is the Mockito agent supplied at startup?
5. Is the JaCoCo agent supplied to the **exact same test-executing JVM**?

A Java environment disallowing attach or locked by security policy can **genuinely fail** if inline mocking needs instrumentation not supplied upfront. That is an environment configuration error to fix intentionally, not a Mockito assertion error.

## 9. Gradle Configuration: JaCoCo and Mockito Agent in the Test JVM

The example below targets **Gradle Groovy DSL** in a Java module using JUnit Jupiter. The goal is making it clear that JaCoCo is managed by the Gradle JaCoCo plugin while the Mockito agent is supplied to the test JVM via `jvmArgs`.

```groovy
plugins {
    id 'java'
    id 'jacoco'
}

repositories {
    mavenCentral()
}

// Example assumes compatible versions provided via gradle.properties
// or -P: mockitoVersion, junitVersion, jacocoVersion.
def mockitoVersion = providers.gradleProperty("mockitoVersion").get()
def junitVersion = providers.gradleProperty("junitVersion").get()

configurations {
    mockitoAgent
}

dependencies {
    testImplementation(
            "org.junit.jupiter:junit-jupiter:" + junitVersion)
    testImplementation(
            "org.mockito:mockito-core:" + mockitoVersion)
    testImplementation(
            "org.mockito:mockito-junit-jupiter:" + mockitoVersion)

    // Only the Mockito JAR itself is needed for -javaagent.
    // Byte Buddy still comes from regular test/runtime dependencies.
    mockitoAgent("org.mockito:mockito-core:" + mockitoVersion) {
        transitive = false
    }
}

jacoco {
    toolVersion = providers.gradleProperty("jacocoVersion").get()
}

tasks.withType(Test).configureEach {
    useJUnitPlatform()

    // Mockito receives Instrumentation right when the test JVM starts.
    jvmArgs("-javaagent:" +
            configurations.mockitoAgent.singleFile.absolutePath)
}

tasks.named('jacocoTestReport') {
    dependsOn(tasks.named('test'))
    reports {
        html.required = true
        xml.required = true
    }
}
```

**Conditions for this example:**

- The project must supply three real, compatible version properties (`mockitoVersion`, `junitVersion`, `jacocoVersion`). The snippet does not pick current versions itself.
- This is a simple single-module Java example, not a mandatory template for every multi-project build.
- `mockito-core` on `testImplementation` still requires its declared runtime dependencies, including a matching Byte Buddy; the `mockitoAgent` configuration disables transitives **solely to fetch the single agent JAR**.
- The `jacoco` plugin configures JaCoCo for supported test tasks; **do not manually attach another JaCoCo JAR via `jvmArgs`** when the plugin already manages the agent.
- The report task reads data produced by the test task; running a standalone report before tests may have no execution data.
- If multiple tasks exist such as `integrationTest`, configure and aggregate execution data across tasks explicitly; do not assume `jacocoTestReport` automatically merges every JVM.

For projects using version catalogs or Spring dependency management, adapt dependency notation to your project rather than creating **two different Mockito versions** for `testImplementation` and the agent.

### 9.1. Verification Steps in Gradle

Illustrative commands typically run at the appropriate module/build root:

```text
./gradlew clean test jacocoTestReport
```

On Windows, use `gradlew.bat`. Inspect:

- Individual JUnit test results.
- Test JVM logs regarding agents/Byte Buddy.
- Execution data files configured by the plugin and HTML/XML reports.
- Source/class files matching the build just run.

This article **does not execute Gradle commands**. Any test numbers or statuses discussed are expectations for you to verify when deploying.

## 10. Maven Configuration: Do Not Overwrite JaCoCo's `argLine`

In Maven, a classic mistake is the JaCoCo plugin setting JVM arguments in the `argLine` property while `maven-surefire-plugin` **overwrites the whole property** with a different agent string. Tests still run, yet JaCoCo never attaches to the test JVM.

The snippet below illustrates coordinating with **Maven Surefire** (not a complete `pom.xml`):

```xml
<properties>
    <!-- Use compatible version managed by the project. -->
    <mockito.version>PROJECT_SELECTED_VERSION</mockito.version>
    <argLine></argLine>
</properties>

<build>
    <plugins>
        <plugin>
            <groupId>org.jacoco</groupId>
            <artifactId>jacoco-maven-plugin</artifactId>
            <executions>
                <execution>
                    <goals>
                        <goal>prepare-agent</goal>
                    </goals>
                </execution>
                <execution>
                    <id>report</id>
                    <phase>verify</phase>
                    <goals>
                        <goal>report</goal>
                    </goals>
                </execution>
            </executions>
        </plugin>

        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <configuration>
                <!-- @{argLine}: late evaluation of the JaCoCo property. -->
                <argLine>@{argLine} "-javaagent:${settings.localRepository}/org/mockito/mockito-core/${mockito.version}/mockito-core-${mockito.version}.jar"</argLine>
            </configuration>
        </plugin>
    </plugins>
</build>
```

Explanation:

- `jacoco:prepare-agent` prepares the proper agent option and normally writes it into Maven property `argLine`.
- Surefire uses **late property evaluation** `@{argLine}` to preserve JaCoCo's agent portion when launching the forked JVM.
- The same `argLine` appends the Mockito startup agent matching the project's version.
- `<argLine></argLine>` avoids unset-property errors if JaCoCo does not run; in real projects check whether other plugins share that property.
- Mockito/Byte Buddy/JUnit dependencies, plugin versions, repositories, fork configs, and JAR acquisition must fit your project's build. The local Maven repository path here is a common example, not guaranteed across all environments (mirrors, offline repos, or custom packaging).
- Never hardcode a personal laptop path into CI.

If a project uses Maven Failsafe for integration tests, that is a separate JVM/task: configure execution data and reporting accordingly. Never assume integration-test coverage automatically appears in a unit-test-only JaCoCo report.

### 10.1. Rules for Coordinating `argLine`

| Configuration | Possible Outcome | What to Do |
| --- | --- | --- |
| Surefire uses `@{argLine}` and appends Mockito agent | Keeps JaCoCo + Mockito startup agent | Verify both appear in the real JVM |
| Surefire hardcodes `argLine` for Mockito only | JaCoCo gets dropped from test execution | Preserve JaCoCo's `argLine` |
| JaCoCo runs only `report`, without `prepare-agent`/data | Missing execution data | Configure agent during test phase |
| Build runs Surefire and Failsafe across forks | Data split across JVMs/tasks | Collect and merge execution data properly |

Never fix coverage reports by faking 100% thresholds or generating an empty `jacoco.exec` file. Ensure the real JVM genuinely writes data.

## 11. A Controlled Experiment to Isolate Agent Errors

When CI fails only when JaCoCo is enabled, instead of randomly disabling plugins, run a control matrix on **the exact same JDK and dependency set**:

| Run | Test Kind | JaCoCo | Mockito Inline Involved? | Objective |
| --- | --- | --- | --- | --- |
| A | Plain JUnit calling real `DiscountPolicy` | Enabled | No mocks needed | Verify JaCoCo measures a real class |
| B | JUnit + Mockito interface mock `CustomerTierPort` | Enabled | Depends on mock maker | Verify real SUT + basic mock |
| C | Narrow-scope Mockito final/static mock | Enabled | Yes | Check transform/retransform alongside JaCoCo |
| D | Same test C | Temporarily disabled for one diagnostic run | Yes | Compare whether agent interaction is involved |
| E | Same test C | Enabled | Mockito agent at startup | Check dynamic attach issues |

**How to read results:**

- A produces no coverage either → investigate JaCoCo/build/report first before blaming Mockito.
- A and B work; C fails with JaCoCo on yet passes in D → strong signal to inspect agent/instrumentation compatibility or that special mock type.
- C fails even with JaCoCo disabled → inline mocking / JDK / Byte Buddy or unsupported class itself is likely involved, not an agent clash.
- C succeeds yet report misses real executed classes → check paths, filters, class IDs, and execution data.
- E resolves attach errors → record startup agent config in the build instead of relying on personal machine JVM behavior.

This matrix is a **diagnostic plan**, not a claim that any specific combination definitely fails. Disable JaCoCo only temporarily to isolate causes; re-enable coverage once root cause is found if required by the pipeline.

### 11.1. Small Narrow-Scope Test for Static Mocking

When checking whether Mockito inline works alongside a coverage agent, you can test a simple static helper:

```java
// src/main/java/com/example/checkout/LegacyFee.java
package com.example.checkout;

public final class LegacyFee {
    private LegacyFee() {}

    public static long calculate(long subtotalVnd) {
        return Math.multiplyExact(subtotalVnd, 10L) / 100L;
    }
}
```

```java
// src/test/java/com/example/checkout/LegacyFeeMockingTest.java
package com.example.checkout;

import org.junit.jupiter.api.Test;
import org.mockito.MockedStatic;
import org.mockito.Mockito;

import static org.junit.jupiter.api.Assertions.assertEquals;

class LegacyFeeMockingTest {
    @Test
    void scopedStaticMockAndRealMethodAreDistinct() {
        try (MockedStatic<LegacyFee> mocked =
                     Mockito.mockStatic(LegacyFee.class)) {
            mocked.when(() -> LegacyFee.calculate(100L))
                    .thenReturn(7L);

            // Stubbed value from Mockito, not the real formula.
            assertEquals(7L, LegacyFee.calculate(100L));
        }

        // Outside scope, the real method runs.
        assertEquals(10L, LegacyFee.calculate(100L));
    }
}
```

This test has two specific objectives:

1. Verify Mockito can **open and close a static mocking scope** in the test JVM.
2. Distinguish the stubbed method from the real method when reading coverage.

When inspecting JaCoCo's report for `LegacyFee.calculate(...)`, **only the call outside the scope proves the real method executed**. Never treat `mocked.when(...)` or asserting 7 as testing the 10% formula.

`MockedStatic` must be closed with `try-with-resources`; static mocking is scoped to the thread creating the mock and can affect subsequent calls on that thread if left unclosed. Parallel tests or multithreaded code require explicit scope management rather than relying on global static mocks.

## 12. Diagnosing Wrong Class Reports or Class ID Mismatches in JaCoCo

A report missing coverage does not always mean JaCoCo probes failed. JaCoCo also requires **execution data to match the exact class bytes used to generate the report**.

Example of a broken pipeline:

1. Tests run against class build A and record execution data.
2. CI then recompiles into class build B or applies different instrumentation.
3. Reporting reads class B against execution data from A.
4. Class IDs mismatch; coverage disappears or triggers mismatch errors.

Maintenance rules:

- Keep tests, execution data, and class files within one clearly traced build.
- Never grab `jacoco.exec` from one branch/build and pair it with different class files.
- If using **offline instrumentation** (JaCoCo transforms classes prior to running), follow the workflow providing original class files to reporting; avoid re-instrumenting already offline-instrumented classes or stacking the online agent on top without supported configuration.
- Check whether shading, bytecode enhancement, obfuscation, or code generation altered class bytes.
- In multi-module builds, aggregated reports need matching execution data and class directories from every module.

Do not confuse a class ID mismatch with Mockito's `WantedButNotInvoked`. They belong to two completely different systems: **coverage data mapping** and **interaction verification**.

## 13. Symptom-Based Diagnostic Questions

| Symptom | Likely Cause | First Check | Evidence-Based Fix |
| --- | --- | --- | --- |
| Adapter 0%, service covered | Adapter is mocked, never ran | Is the real adapter created in tests? | Add separate adapter tests if needed |
| Real service ran yet report 0% | Wrong JaCoCo agent/data/report | Does test JVM have JaCoCo agent? Is exec data fresh? | Fix test/report configuration |
| Mockito cannot mock final/static | Inline mock maker / Instrumentation / Byte Buddy failure | Stack trace and JDK/versions | Align versions, supply startup agent if appropriate |
| Dynamic agent warning on Java 21+ | Agent attached after JVM startup | JVM logs and Mockito agent startup | Configure explicit `-javaagent` |
| Fails only with JaCoCo + static mock | Possible transformer/retransform issue | Matrix tests A–E, class/agent versions | Upgrade compatible versions, narrow mock scope, isolate |
| `Unsupported class file major version` | Agent/tool does not support JDK bytecode | JaCoCo, Mockito, Byte Buddy, JDK versions | Upgrade tools per compatibility matrix |
| Tests pass yet new class missing from report | Wrong exclude/filter/report input | Report scope/`classDirectories` | Fix includes/excludes and source sets |
| Coverage shifts after refactor despite green tests | Executed code paths or report mapping changed | Code diff and class files | Inspect branch behavior, never force scores |
| Previous build report differs from next | Stale data/class files or task cache | Compare with a clean build | Synchronize artifacts/build stages |
| Coverage misses integration tests | Different task/fork/source sets | Is JaCoCo attached to `integrationTest`? | Configure data collection/merging |
| Passes in IDE, fails in Gradle/CI | Differing JVM args/JDK/classpath | Compare JDK, fork, agent options | Standardize test runtime |
| Test verifies mock yet policy stays uncovered | Policy code never ran | Is policy mocked or stub-spied? | Use real policy, independent assertions |

### 13.1. Useful Order for Reading Logs

1. Confirm the **actual test JVM** (not just the Gradle daemon or Maven process JDK).
2. Check Mockito, Byte Buddy, JaCoCo, JUnit, and build plugin versions.
3. Check which `-javaagent` flags appear when the test JVM starts; compare against intended config.
4. Read the **root cause** in stack traces rather than stopping at a wrapper `MockitoException`.
5. Run control tests: unmocked (`DiscountPolicy`), interface mock, then final/static.
6. If tests pass yet metrics look wrong, inspect execution data files, class IDs, excludes, and report tasks.
7. Document versions and fixes so issues do not recur on future JDK or dependency upgrades.

Do not dump all JVM properties or environment variables containing tokens/secrets into CI logs just to diagnose agents. Collect only authorized JVM flags, classpath/version info, and relevant reports.

## 14. High Coverage Does Not Replace Assertion Quality

Even when JaCoCo measures 100% line coverage on a method, a test can still be weak:

```java
when(tierPort.tierOf("C-VIP")).thenReturn(CustomerTier.VIP);
CheckoutQuote result = service.quote("C-VIP", "HCM", 200_000L);
assertNotNull(result);  // Too weak if the requirement is exact fee calculation.
```

To catch a bug like "dropped discount calculation", tests need an independent expected value:

```java
assertEquals(
        new CheckoutQuote(200_000L, 20_000L, 15_000L, 195_000L),
        result);
```

And to verify a required boundary side effect, use `verify(...)` with concrete arguments when needed by the contract. Yet never inflate coverage by:

- stubbing every branch and verifying every interaction,
- mocking the SUT itself,
- forcing a spy to invoke real methods during setup just to hit lines,
- or writing assertions matching whatever a mock returned without running domain logic.

**Coverage measures executed paths; mutation testing, independent expected outputs, and contract reviews evaluate how sensitive tests are to bugs.** When both agents run together, the objective remains properly tested real code—not getting every class to display 100%.

## 15. Maintenance Practices When Upgrading JDK, Mockito, or JaCoCo

A controlled upgrade workflow:

1. **Save a baseline:** current test JDK, Mockito/Byte Buddy/JaCoCo versions, JVM flags, test pass rate, and coverage report on a clean branch.
2. **Upgrade as a compatible set:** check release notes and bytecode support for both JaCoCo and Byte Buddy/Mockito on the target JDK. Avoid accidentally pulling two Byte Buddy versions via dependency conflicts.
3. **Run smoke tests:** plain JUnit with real policy; Mockito interface mocks; final/static mocking if used by the project.
4. **Verify agent startup:** on JDKs requiring startup instrumentation, configure Mockito `-javaagent` intentionally and preserve JaCoCo's agent.
5. **Run the full flow:** test tasks, coverage reports, excludes, class directories, and execution data after a clean build.
6. **Compare in context:** did coverage rise/fall from added code, changed logic, or changed report scope? Never judge solely from total percentages.
7. **Keep config in the build:** do not rely on personal environment variables or IDE settings absent from CI.
8. **Keep tests resilient to refactoring:** verify outcomes and contract-bound interactions; never verify every internal method just to pad metrics.

If a tool version hits an incompatibility, prefer upgrading to a maintained release supporting your current JDK. Consider workarounds like switching mock makers or removing static mocking only after evaluating test impact; never disable coverage or strictness long-term to hide bugs.

## 16. Practice Exercises

1. **Read coverage at the right layer.** Mock `ShippingFeePort` and call `CheckoutQuoteService.quote(...)`. Why does JaCoCo record coverage for the service yet not for `HttpShippingFeeAdapter`?
2. **Control without Mockito.** Write a JUnit test calling `new DiscountPolicy().discountVnd(200_000L, VIP)`. If JaCoCo still reports 0% for the policy, what will you check first?
3. **Wrong mock target.** Replace `new DiscountPolicy()` with `mock(DiscountPolicy.class)`, stub a 20,000 VND discount, and observe whether the real logic still runs. State the false-confidence risk.
4. **Final/static mocking.** Use a scoped `MockedStatic<LegacyFee>` and then call the real method outside scope. Point out which invocation tests the real formula and why the scope must close.
5. **Isolating agent errors.** Non-mocking tests run fine yet a static-mock test fails with a Byte Buddy error. Build a matrix toggling JaCoCo and Mockito startup agent to pinpoint the cause.
6. **Java 21 dynamic attach.** Read the dynamic agent warning in logs; explain the difference between startup `-javaagent` and runtime attach. Why does the warning alone not prove JaCoCo coverage is wrong?
7. **Gradle.** Write a JaCoCo plugin config and a `mockitoAgent` configuration using the exact same Mockito version. Point out the test and report tasks, avoiding attaching JaCoCo twice.
8. **Maven.** Suppose `jacoco:prepare-agent` populates `argLine` yet Surefire overwrites it with a Mockito-only string. Fix using late evaluation and explain why execution data went missing.
9. **Reading class ID mismatch.** One job collects JaCoCo data from build A yet reporting uses build B's class files. Explain why reporting cannot map probes accurately.
10. **Multi-module.** Unit tests and integration tests run in separate JVMs/tasks. List the execution data and class directories needing aggregation; why doesn't a unit-test-only report represent the whole module?
11. **Coverage vs. mutation.** Create an `assertNotNull(...)` test and mutate discount logic to always return 0. If the test stays green despite high line coverage, which assertion should you add?
12. **Safe refactoring.** Change how `DiscountPolicy` computes the calculation while keeping results identical for all valid inputs. Tests should stay green; explain why `verify(policy).discountVnd(...)` is unnecessary when `policy` is a real object.

### Self-Assessment Checklist

- [ ] I distinguish Mockito verification from JaCoCo execution coverage.
- [ ] I understand mocks/stubs normally do not execute a collaborator's real method implementation.
- [ ] I know JaCoCo and Mockito/Byte Buddy can both use JVM instrumentation.
- [ ] I do not jump to "agent conflict" merely because a mocked adapter shows 0% coverage.
- [ ] I know how to build a plain-JUnit control with real code when investigating JaCoCo.
- [ ] I identify the exact test JVM, startup `-javaagent`, and tool versions.
- [ ] I understand Java 21 dynamic attach warnings and intentional startup agent configuration.
- [ ] I know how to preserve JaCoCo's `argLine` when adding Mockito's agent in Maven.
- [ ] I know the Gradle JaCoCo plugin normally manages JaCoCo's agent on test tasks itself.
- [ ] I check execution data, class IDs, class directories, and excludes before altering code.
- [ ] I use mock ports to isolate I/O while keeping domain logic real and expected values independent.
- [ ] I treat coverage as supporting information, not sole proof of test quality.

**Takeaway:** Mockito and JaCoCo can both participate in the test JVM via instrumentation, yet they measure/control **two different dimensions**. Mockito simulates and verifies interactions; JaCoCo observes **real bytecode executed**. When coverage looks unusual, first ask **did real code run or was it mocked?**, and only then investigate **startup agents, JDK/Byte Buddy/JaCoCo versions, execution data, and report class files**. Building minimal controls, fixing configuration from evidence, and anchoring assertions to business contracts keeps tests stable across refactors and tooling upgrades.
