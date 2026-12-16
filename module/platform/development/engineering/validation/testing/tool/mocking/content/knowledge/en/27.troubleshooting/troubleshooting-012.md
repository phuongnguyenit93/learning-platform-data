# `MockMaker`, Byte Buddy, and Java Agent Initialization Errors

In the **Troubleshooting** chapter of module `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`, we practice identifying an error category deeper than wrong stubbing or `verify`: Mockito **cannot even initialize its mock-creation mechanism**, especially when needing an **inline mock maker**, **Byte Buddy**, or a **Java agent** to transform bytecode at runtime. In those cases, tests fail **before Arrange–Act–Assert**, even though the SUT's Java code and test expectations are completely sound.

This module focuses on using **test doubles and Mockito** to isolate dependencies in Java unit tests: distinguishing mock, stub, fake, and spy; using stubbing, argument matchers, `verify`, and `ArgumentCaptor` just enough; and avoiding locking down implementation details during refactoring. With `MockMaker` errors, diagnosis must target the right layer too: **do not edit matchers or add `lenient()` when Mockito cannot create a mock in the first place**.

Messages typically start with phrases like `Could not initialize plugin: interface org.mockito.plugins.MockMaker`, `Could not initialize inline Byte Buddy mock maker`, `Could not self-attach to current VM`, or `Java ... is not supported by the current version of Byte Buddy`. The first sentence is merely the **symptom**; the deeper `Caused by` chain usually reveals the actionable root cause.

> **Most important rule:** identify the **test JVM**, the **mock maker actually required**, **compatible Mockito–Byte Buddy versions**, the **environment's instrumentation/agent capability**, and the **deepest root cause in the stack trace** before changing builds, JVM flags, or tests.

Exercises use Java 17 and JUnit Jupiter for illustration. Exact Java/Mockito/Byte Buddy versions vary by project; instructions involving Java agents must be checked against your active library set rather than copied blindly from any single example.

## 1. Learning Objectives

After this lesson, you can:

1. Explain what `MockMaker` is and why `Mockito.mock(...)` can fail before the SUT runs.
2. Distinguish **subclass mock makers**, **inline mock makers**, Byte Buddy, and **Java Instrumentation/agents** by role.
3. Read a `MockitoException → MockitoInitializationException → technical cause` chain and pinpoint what to investigate.
4. Separate bytecode/JDK compatibility errors from missing dependencies, conflicting library versions, attach permissions, or restricted JVM environments.
5. Run small **probe tests** for mocking interfaces, `final` classes, static mocking, and constructor mocking to isolate capabilities.
6. Understand dynamic agent loading warnings on newer Java releases and distinguish **warnings** from **test failures**.
7. Know when configuring a Java agent at JVM startup fits and why you should not add JVM flags blindly.
8. Propose alternatives using interfaces, constructor injection, `Clock`, or fakes to avoid unnecessary instrumentation dependencies.
9. Avoid confusing `MockMaker` initialization failures with `UnnecessaryStubbingException`, `WantedButNotInvoked`, `TooManyActualInvocations`, or application logic bugs.

## 2. Four Components Along One Initialization Path

For Mockito to create a mock, it needs a `MockMaker` selected according to configuration and version. A simplified view:

```mermaid
flowchart TD
    T["JUnit 5 test<br/>Mockito.mock / @Mock"] --> M["Mockito API + MockMaker plugin"]
    M --> K{"Mock creation mechanism"}
    K -->|"Subclass"| S["Generate appropriate subclass/proxy"]
    K -->|"Inline"| I["Byte Buddy instrumentation"]
    I --> J["java.lang.instrument.Instrumentation<br/>via Java agent"]
    J --> V["JVM supports redefine/retransform"]
    S --> O["Mock object"]
    V --> O
```

| Component | Role | Example related failure |
| --- | --- | --- |
| **Mockito API** | Provides `mock`, `@Mock`, `when`, `verify`, `mockStatic`, `mockConstruction`. | Calling an API missing in the runtime version; classpath conflict. |
| **`MockMaker` plugin** | Decides how Mockito creates mocks for a given class type. | Plugin fails to load; selected maker lacks a feature. |
| **Byte Buddy** | Generates and transforms bytecode needed for mocking. | Unsupported class file version; mismatched/missing dependency. |
| **Java agent / Instrumentation** | Supplies JVM-level bytecode manipulation for inline mocking. | JVM disallows attach or agent failed to load properly. |
| **Test JVM and runtime environment** | Determines executing JDK, VM vendor, container, runtime image, startup flags. | IDE uses a different JDK than CI; Attach API absent in stripped runtime. |

Not every mock requires the **inline mechanism**. For interfaces or inheritable classes, Mockito can operate via another mechanism in an appropriate setup. Yet in many modern Mockito releases, the **inline mock maker is the default**, so instrumentation errors can surface even when merely calling `mock(SomeInterface.class)` if default plugin initialization fails.

### Vocabulary Distinctions

- **`MockMaker`** is Mockito's extension interface/SPI, not a "mock" that users write for an SUT.
- **Byte Buddy** is a bytecode generation/transformation library, not a replacement for JUnit or Mockito.
- **Java agent** is a JAR loaded by the JVM to participate in instrumentation; "agent" here is neither a test double, background worker, nor an "AI agent".
- **Attach** means loading an agent into an already-running JVM, unlike a **startup agent** passed via `-javaagent` at launch.
- **Mock initialization** happens before most assertions; failures at this stage do not prove business logic is broken.

## 3. Different `MockMaker`s and Their Capabilities

By design, Mockito supports multiple mock creation mechanisms. Exact availability depends on version and environment.

| Mechanism | Typical capabilities | Limits to remember |
| --- | --- | --- |
| **Subclass mock maker** | Creates mocks for many interfaces and non-final classes. | Cannot use subclassing to override `final` classes/methods; lacks inline-style static/constructor mocking. |
| **Inline mock maker** | Can mock many `final` classes/methods, plus `mockStatic` and `mockConstruction` under suitable conditions. | Requires instrumentation; cannot mock every JVM core class, native/VM intrinsic, or static initializer. |
| **Proxy-based mock maker** in supported setups | Relies on Java proxies for certain interfaces. | Unsuitable for arbitrary classes; no static/constructor mocking. |

**Mockito 5** made the inline mock maker the default in standard Mockito distributions; Mockito 4 or earlier projects enabled inline differently. **Never infer** which maker is active purely from a dependency name: a plugin config file, dependency version, or special runtime can alter selection.

In many older projects, plugin config lives in a test runtime resource:

```text
mockito-extensions/org.mockito.plugins.MockMaker
```

Containing entries like:

```text
mock-maker-inline
```

which selects the inline maker in versions/setups needing explicit activation. Some setups pick the subclass maker via its corresponding plugin name. **This is an architectural explanation**, not an instruction to create or edit plugin files whenever an error hits. To fix real issues, determine where that resource comes from, which Mockito version is active, and whether duplicates exist on the classpath.

### Two Conclusions to Avoid

**False:** "Mockito failed on a `final` class so we must add a Java agent in every case." A project configured with the subclass maker simply lacks `final` mocking support—that is a **maker selection mismatch**, not necessarily an attach failure.

**False:** "With the inline maker active, we can mock `System`, `Thread`, or any JVM behavior." Core JVM classes and static initialization carry special restrictions; misusing static mocks can disrupt the test runner itself.

## 4. Which Errors Actually Belong in This Lesson?

When a test fails, classify **before editing**:

| Prominent message | Possible cause group | What to check first? |
| --- | --- | --- |
| `Could not initialize plugin: interface org.mockito.plugins.MockMaker` | Mockito failed to initialize the plugin. | Read the **nested cause**: missing class, Byte Buddy error, or agent? |
| `Could not initialize inline Byte Buddy mock maker` | Inline maker lacks required instrumentation. | VM/JDK, attach/startup agent, Byte Buddy compatibility. |
| `Could not self-attach to current VM` | Attaching agent into running JVM failed. | Does runtime have Attach API, permissions, and VM policy? |
| `Java ... is not supported by the current version of Byte Buddy` | Current Byte Buddy does not support that JDK/class file version. | Dependency graph, test runtime JDK, and Byte Buddy version. |
| `Unsupported class file major version ...` | Bytecode reader/transformer cannot parse class file version. | Compile vs. runtime JDK, which library threw, which class was transformed. |
| `NoClassDefFoundError: net/bytebuddy/...` | Byte Buddy or sub-module missing/skewed at runtime. | Test runtime dependency path; resolved versions. |
| `NoSuchMethodError` / `IncompatibleClassChangeError` involving Mockito/Byte Buddy | Version skew or multiple versions on classpath. | Artifacts loaded at runtime and dependency conflicts. |
| `Cannot mock/spy ... final class` | Active maker may not support `final` classes. | Check active maker and whether `final` mocking is necessary. |
| `The used MockMaker ... does not support ... static mocks` | Active maker does not support `mockStatic`. | Choose capable maker; consider avoiding static mocks. |
| `UnnecessaryStubbingException` | Unused stub in test, **not** agent init. | Inspect stubbing and SUT paths. |
| `WantedButNotInvoked`, `TooManyActualInvocations` | Interactions mismatch verification, **not** `MockMaker`. | Inspect `verify`, matchers, call counts. |

These lines are **recognition patterns**, not a promise that Mockito uses identical wording across every release. The root cause can even originate from another framework sharing Byte Buddy, such as a coverage or instrumentation tool; inspect the classes and artifacts in the stack trace instead of blaming Mockito automatically.

## 5. How to Read Stack Traces: Walking Down from Wrapper to Root Cause

An abbreviated trace may be structured like:

```text
org.mockito.exceptions.base.MockitoException:
  Could not initialize plugin:
  interface org.mockito.plugins.MockMaker
    ...
Caused by: org.mockito.exceptions.base.MockitoInitializationException:
  Could not initialize inline Byte Buddy mock maker.
    ...
Caused by: java.lang.IllegalStateException:
  Could not self-attach to current VM ...
```

This is a **structural illustration**, not output from one fixed version.

Read in order:

1. **First failing line:** which test and where? `@Mock` inside extension, direct `mock(...)`, or a `mockStatic(...)` call?
2. **Outer `MockitoException`:** may only state the plugin failed to initialize—the **symptom**.
3. **Inner `MockitoInitializationException`:** may pinpoint the inline maker or Byte Buddy.
4. **Deepest meaningful `Caused by`:** attach failure, class file version, missing class, JVM policy, native environment, or dependency mismatch.
5. **Runtime context:** did tests run from IDE, Gradle/Maven, CI, which JVM, and which test fork?
6. **Smallest failing operation:** does mocking an interface fail too, only `final` classes, or only `mockStatic`?

### Distinguishing Root Causes from Noise

A long log may include:

```text
WARNING: A Java agent has been loaded dynamically
WARNING: Dynamic loading of agents will be disallowed by default
         in a future release
```

On newer JDKs, that is a **dynamic agent loading policy warning**, not proof that Mockito failed to create mocks. If tests **still pass**, your task is planning future agent compatibility, not fixing a nonexistent assertion error.

If a test fails with `Could not initialize inline Byte Buddy mock maker` caused by `AttachNotSupportedException`, a nearby agent warning gives useful context yet **never replaces the actual cause**. Stopping at "WARNING" without reading the exception beneath easily leads to adding the wrong JVM flags.

## 6. Minimal Probe Tests: Identifying Which Layer Fails

Do not start diagnosing inside a full Spring Boot context test with dozens of mocks when you can isolate a tiny probe. The set below uses Java 17, JUnit 5, and Mockito. **Each probe tests a distinct capability.**

### 6.1. Small Business Objects for Probing Mock Creation

```java
// RateGateway.java
interface RateGateway {
    long rateFor(String tier);
}

// QuoteService.java
final class QuoteService {
    private final RateGateway rates;

    QuoteService(RateGateway rates) {
        this.rates = rates;
    }

    long total(String tier, int quantity) {
        if (tier == null || tier.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid quote");
        }
        return Math.multiplyExact(rates.rateFor(tier), quantity);
    }
}

// FinalTaxPolicy.java
final class FinalTaxPolicy {
    int percent() {
        return 10;
    }
}

// IdGenerator.java
final class IdGenerator {
    static String next() {
        return java.util.UUID.randomUUID().toString();
    }
}

// CheckoutReferenceService.java
final class CheckoutReferenceService {
    String generate() {
        return IdGenerator.next();
    }
}
```

`QuoteService` is the real SUT; `RateGateway` is an interface collaborator suitable for mocking without changing business classes. `FinalTaxPolicy` and `IdGenerator` serve solely as **instrumentation capability probes**; they are not examples to mock by default in good designs.

### 6.2. Interface Mock Probe

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class InterfaceMockProbeTest {
    @Test
    void canMockInterfaceAndRunRealSut() {
        RateGateway gateway = mock(RateGateway.class);
        when(gateway.rateFor("GOLD")).thenReturn(125_000L);

        QuoteService sut = new QuoteService(gateway);

        assertEquals(250_000L, sut.total("GOLD", 2));
        verify(gateway).rateFor("GOLD");
    }
}
```

If the test **already fails at** `mock(RateGateway.class)`, the problem lies in global plugin/mock-maker initialization or dependencies/runtime—**not** pricing logic or matchers.

Some environments can mock interfaces via proxy/subclass makers without inline instrumentation; hence this probe **does not guarantee** the agent works. It is simply a baseline for comparison.

### 6.3. `final` Class Probe

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class FinalClassMockProbeTest {
    @Test
    void canMockFinalClassIfMakerSupportsIt() {
        FinalTaxPolicy policy = mock(FinalTaxPolicy.class);
        when(policy.percent()).thenReturn(15);

        assertEquals(15, policy.percent());
    }
}
```

If mocking an interface succeeds while mocking `final` fails, inspect the **active maker and `final`-mocking support**. Do not assume Byte Buddy version is at fault; a valid subclass maker intentionally does not support `final` classes.

### 6.4. Static Mocking Probe on an Application-Owned Class

```java
import org.junit.jupiter.api.Test;
import org.mockito.MockedStatic;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mockStatic;

class StaticMockProbeTest {
    @Test
    void mocksOnlyApplicationOwnedStaticHelper() {
        CheckoutReferenceService sut =
                new CheckoutReferenceService();

        try (MockedStatic<IdGenerator> ids =
                mockStatic(IdGenerator.class)) {
            ids.when(IdGenerator::next).thenReturn("ORD-TEST");

            assertEquals("ORD-TEST", sut.generate());
            ids.verify(IdGenerator::next);
        }
    }
}
```

This probe requires a **mock maker supporting static mocks**, usually the inline maker. Always close `MockedStatic` with `try-with-resources` to avoid leaking scope across tests on the same thread. Never use `mockStatic(System.class)` or `mockStatic(Thread.class)` as probes: core VM classes have special restrictions/side effects, so failures there **do not represent** whether the agent itself initialized.

### 6.5. Constructor Mocking Probe

```java
// LegacyClient.java
class LegacyClient {
    LegacyClient(String endpoint) {}

    String fetch() {
        return "REAL";
    }
}

// LegacyFacade.java
class LegacyFacade {
    String load() {
        return new LegacyClient("test-endpoint").fetch();
    }
}
```

```java
import org.junit.jupiter.api.Test;
import org.mockito.MockedConstruction;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mockConstruction;
import static org.mockito.Mockito.when;

class ConstructionMockProbeTest {
    @Test
    void interceptsConstructionWhenMakerSupportsIt() {
        try (MockedConstruction<LegacyClient> clients =
                mockConstruction(LegacyClient.class,
                        (mock, context) ->
                                when(mock.fetch()).thenReturn("FAKE"))) {

            assertEquals("FAKE", new LegacyFacade().load());
            assertEquals(1, clients.constructed().size());
        }
    }
}
```

Constructor mocking is not a way to **skip static initialization** (`<clinit>`). JVM class initialization is a separate mechanism; Mockito cannot use `mockConstruction` to make static initializer errors vanish.

**Probe selection rule:** start with interfaces, then `final` classes, then static/construction only if the application **genuinely** requires those capabilities. Not every test suite needs to run all of these probes.

## 7. Practical Explanation of Byte Buddy and Bytecode Versions

Java class files carry a **major version** that increments with Java releases. Common examples: Java 17 uses major **61**, Java 21 uses major **65**. Byte Buddy must understand the class format it needs to generate or transform.

An error such as:

```text
Java 21 (65) is not supported by the current version of Byte Buddy
```

or:

```text
Unsupported class file major version 65
```

suggests the **bytecode-processing library at runtime does not understand the encountered class file**. Yet seeing `Unsupported class file major version` does not automatically implicate Mockito: other tools like frameworks, compiler plugins, or bytecode libraries can throw similar errors.

### Three Versions to Distinguish

1. **JDK running tests:** `java.version` / `java.vm.name` inside the **actual test JVM**, not merely the default terminal `java`.
2. **Application bytecode target:** `--release` or compiler target settings may differ from the runtime JDK.
3. **Resolved Mockito–Byte Buddy at test runtime:** the versions actually loaded at runtime, not just direct declarations.

For example, a project might **compile with `--release 17` yet execute tests on JDK 21**. Byte Buddy/agents still must match the runtime JDK and classes being instrumented. Never look solely at `sourceCompatibility = 17` and assume everything is aligned.

### Do Not Rush to "Experimental" Flags

Some Byte Buddy versions include an experimental property to bypass class-file version checks. Adding a system property does not upgrade an old library to fully support a new JDK; it often merely **shifts the failure into the next bytecode transformation step**. The first fix should be **aligning compatible dependencies** and checking the executing JDK.

## 8. When Byte Buddy, Byte Buddy Agent, or Mockito Have Version Skew

Projects sometimes resolve a newer `mockito-core` while transitively being forced onto an older `byte-buddy` or `byte-buddy-agent` by:

- Internal dependency constraints or BOMs.
- Another test library declaring a forced version override.
- Dependency conflict resolution picking an incompatible version.
- An IDE running with a different classpath than the build tool.
- Shading/relocation or packaging JARs omitting classes.
- Multiple Mockito/Byte Buddy versions appearing from test runners/plugins.

Stack traces may contain:

```text
java.lang.NoClassDefFoundError: net/bytebuddy/agent/ByteBuddyAgent
```

or:

```text
java.lang.NoSuchMethodError: net.bytebuddy...
```

**Missing class** and **missing method** messages do not merely say "add a JVM agent". They often reveal **missing runtime classpath artifacts** or **binary incompatibility** across libraries.

### How to Inspect the Dependency Graph

In a Gradle project, inspect the **resolved test runtime classpath**, for example:

```text
gradlew.bat dependencies --configuration testRuntimeClasspath
gradlew.bat dependencyInsight --dependency byte-buddy --configuration testRuntimeClasspath
gradlew.bat dependencyInsight --dependency mockito-core --configuration testRuntimeClasspath
```

In a Maven project, use the filtered dependency tree:

```text
mvn dependency:tree -Dincludes=org.mockito,net.bytebuddy
```

These are **reference commands for maintainers**, not commands executed while authoring this lesson. Exact syntax may require adjustment for custom configurations, multi-module builds, or specialized test-classpath plugins.

**What to record:** the **resolved** versions, how many times each artifact appears, which dependency pulled it in, and which artifacts the test JVM loads. Fixes may involve removing broken overrides, aligning BOMs, upgrading the Mockito/Byte Buddy set per their compatibility matrix, or fixing shading. Never force an arbitrary Byte Buddy version without checking compatibility with your chosen Mockito version.

## 9. Java Agents: Self-Attach vs. Startup Loading

Inline mocking needs suitable Java Instrumentation. Some Mockito configurations obtain instrumentation by **loading a Java agent into the running JVM**. This is called **dynamic attachment** or self-attachment depending on the mechanism.

Conceptually there are two paths:

```mermaid
flowchart LR
    A["Launch test JVM"] --> B{"Agent supplied at startup?"}
    B -->|"Yes"| C["-javaagent:/path/to/agent.jar"]
    B -->|"No"| D["Runtime attempts dynamic attach if needed"]
    C --> E["Instrumentation ready"]
    D --> F{"Does VM allow attach?"}
    F -->|"Yes"| E
    F -->|"No"| G["MockMaker initialization failure"]
    E --> H["Inline mock maker uses instrumentation"]
```

**Startup agent:** the JVM receives `-javaagent:/path/to/compatible-agent.jar` from the start. Whether the **Mockito core JAR itself works as a startup agent** depends on whether that Mockito version includes the Java agent entry point in its manifest. Check your version's docs and JAR rather than pointing blindly at an arbitrary JAR assuming it defines `Premain-Class`.

**Dynamic attach:** the agent attaches to the VM after startup. This mechanism can be restricted by the JDK/runtime, security policies, containers, VM vendor, build tools, or JVM flags.

### Why Might Dynamic Attach Fail?

Common causes to inspect:

- Running on a **stripped runtime image** lacking required attach support.
- Using a **specialized VM/runtime** lacking the instrumentation capability Mockito expects.
- Agent attachment blocked by **JVM/security/container policies**.
- Test JDK differs from the machine's installed JDK, breaking attach/helper tooling expectations.
- Incompatible process permissions or launcher/VM options.
- Another agent interfering with class loading/transformation and disrupting Mockito.
- Byte Buddy/Mockito is too old for the executing JDK.

No single JVM flag fixes every scenario. Read the specific **cause**, such as `AttachNotSupportedException`, classloader errors, missing Attach API, or unsupported VM messages.

### Java 21 and Dynamic Agent Loading Warnings

JDK 21 emits a warning on **dynamic agent loading** signaling upcoming policy changes. This has two consequences:

- A test can **pass** while printing warnings: not proof that Mockito failed.
- If an environment blocks dynamic attach or enforces stricter policies, tests fail: consider a **valid startup agent** or a design less dependent on inline instrumentation.

Some JVMs support flags like `-XX:+EnableDynamicAgentLoading` to control/permit dynamic loading when appropriate. **Never use that flag as a default fix or substitute for finding the root cause.** Flags may only affect policies/warnings without fixing Byte Buddy versions, missing classes, attach permissions, or VMs lacking instrumentation.

Likewise, never blindly add `--add-opens` for every package. **Module access** is a separate issue when stack traces report `InaccessibleObjectException`, and opening random packages cannot cure missing plugins, missing agents, or incompatible class file versions.

## 10. Startup Agent Configuration: Examples and Limits

When your Mockito version **supports a startup Java agent** and the project requires inline instrumentation, one strategy is configuring the **test JVM** with the right Mockito agent JAR (or compatible agent per that version's official documentation).

General JVM argument form:

```text
-javaagent:/absolute/path/to/compatible-mockito-agent.jar
```

The JAR filename here is a **placeholder**, not a literal artifact. The JVM requires that JAR to declare an appropriate manifest entry point. On Windows, if the path contains spaces, quote/escape the argument properly for the launcher and build tool; never paste an unquoted path with spaces straight into a terminal.

### Illustrative Gradle Groovy DSL Configuration

A **conceptual pattern** for a project whose Mockito core version supports startup agent usage:

```groovy
configurations {
    mockitoAgent
}

dependencies {
    // Pick a real Mockito version compatible with the project JDK.
    // Never leave literal <MOCKITO_VERSION> in a real build.
    testImplementation "org.mockito:mockito-junit-jupiter:<MOCKITO_VERSION>"
    mockitoAgent "org.mockito:mockito-core:<MOCKITO_VERSION>"
}

tasks.withType(Test).configureEach {
    // Resolve from dedicated config instead of guessing Gradle cache paths.
    jvmArgs("-javaagent:" + configurations.mockitoAgent.singleFile)
}
```

**This is a configuration example to illustrate the approach**; it has not been executed and does not replace official docs for your Mockito/Gradle versions. If the project already configures agents/coverage (JaCoCo, tracing), inspect how JVM arguments are merged; avoid accidentally overwriting `argLine`/`jvmArgs` and dropping other agents.

Checklist when applying:

1. **Match the exact version set** between Mockito test dependencies and the supporting agent JAR.
2. **Verify the JAR supports startup agent mode.** Otherwise the JVM rejects it before running a single test.
3. **Attach the argument to the right test task/fork**, not just the main application run.
4. **Check IDE behavior:** running tests directly in an IDE might bypass the configured Gradle test task.
5. **Watch multi-module builds:** `testRuntimeClasspath` and agent configurations can differ across subprojects.
6. **Do not accidentally overwrite coverage agents** or other instrumentation tools.
7. **Never use "enabling an agent" to mask a broken dependency graph.** Version skew must be resolved properly.

With Maven Surefire/Failsafe, the same idea applies: pass the agent argument into the **test fork JVM** while preserving existing arguments, especially when JaCoCo or other plugins manage `argLine`. Exact syntax depends on plugin versions, so do not copy a single `-javaagent` snippet expecting it to work for every POM.

### What If the Project Does Not Need Inline Mocking?

If the SUT only depends on interfaces and has no need to mock `final`/static/constructors, you may consider a **non-inline mock maker** if permitted by your Mockito version and runtime policies. However, switching makers can break other tests in the suite that rely on static/final/constructor mocking. This is a **suite-wide decision**, never a blind hotfix for one test.

## 11. `@Mock`, `MockitoExtension`, and Lifecycle: What Is Not the Cause?

A test might look like:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class QuoteServiceTest {
    @Mock RateGateway gateway;

    @Test
    void calculatesQuoteWithoutRealGateway() {
        when(gateway.rateFor("GOLD")).thenReturn(125_000L);

        QuoteService sut = new QuoteService(gateway);
        assertEquals(250_000L, sut.total("GOLD", 2));
    }
}
```

`MockitoExtension` helps JUnit 5 manage mock annotations and lifecycle/strictness behavior. If the `MockMaker` plugin fails to initialize, the extension can report failure **before the test method begins**. In that case:

- **Adding `@ExtendWith(MockitoExtension.class)` again** will not fix Byte Buddy/agents.
- **Switching `@Mock` to `Mockito.mock(...)`** may help isolate the failure point, yet usually does not fix plugin loading.
- **Enabling `lenient()`** only affects strict stubbing, never making agent attachment work.
- **Changing `any()` to `eq()`** is unrelated to mock initialization.
- **Removing `verifyNoMoreInteractions`** has no effect on plugin initialization.

Conversely, if `@Mock` fields were simply never initialized by JUnit/Mockito, the SUT receives `null` and throws `NullPointerException` when calling the collaborator. That is a **test fixture/lifecycle** bug, not necessarily a `MockMaker` bug. Distinguish **failing while creating a mock** from **never creating a mock because annotations went unprocessed**.

## 12. When Mocking `final`/Static/Constructors Fails Individually

Three distinct cases require distinct explanations:

### 12.1. Interface Mock Passes, `final` Class Mock Fails

The active maker may be the subclass maker, or the platform disallows inline instrumentation. Direction:

- Check which mock maker is active per version/config.
- Question whether mocking that `final` class is necessary; prefer an interface port.
- If mandatory, use a maker supporting the feature with valid instrumentation.
- Do not strip `final` from production code just to make tests run if immutability is an intentional design choice.

### 12.2. Interface/`final` Pass, `mockStatic` Fails

The active maker may not provide static mocking, or the targeted static class cannot be safely instrumented. Test with a **small application-owned static helper** like `IdGenerator` in section 6 instead of `System`, `Thread`, or core library classes.

When using `MockedStatic`:

```java
try (MockedStatic<IdGenerator> ids = mockStatic(IdGenerator.class)) {
    ids.when(IdGenerator::next).thenReturn("ORD-TEST");
    // Act and assertions.
}
```

Always close the scope. Remember `mockStatic` does not **re-run** static initializers, does not **reset** JVM class initialization, and does not automatically apply across other threads/workers.

### 12.3. `MockedConstruction` Fails

`MockedConstruction` relies on an appropriate mechanism to intercept construction. It does not guarantee replacing every object creation path or fixing JVM errors thrown **before constructors run**, such as exceptions in static initializers.

A more sustainable approach when possible: replace `new LegacyClient(...)` inside the SUT with constructor injection or a factory port. Tests then mock only the interface/factory without needing constructor interception.

## 13. Refactoring Example to Avoid Complex `MockMaker` Needs

Suppose legacy code hard-wires `System.currentTimeMillis()` and `UUID.randomUUID()`:

```java
final class LegacyInvoiceService {
    String issue() {
        return java.util.UUID.randomUUID() + "-"
                + System.currentTimeMillis();
    }
}
```

Beginners might try static-mocking `UUID` and `System` to control time/IDs. That both expands instrumentation demands and touches core VM classes.

A far more testable design injects two small dependencies:

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

interface InvoiceIdSource {
    String nextId();
}

record IssuedInvoice(String id, Instant createdAt) {}

final class InvoiceService {
    private final InvoiceIdSource ids;
    private final Clock clock;

    InvoiceService(InvoiceIdSource ids, Clock clock) {
        this.ids = Objects.requireNonNull(ids);
        this.clock = Objects.requireNonNull(clock);
    }

    IssuedInvoice issue() {
        return new IssuedInvoice(
                ids.nextId(), Instant.now(clock));
    }
}
```

Unit test using a **mock interface** and a **real yet fixed `Clock`**:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class InvoiceServiceTest {
    @Test
    void issuesDeterministicInvoiceWithoutStaticMocking() {
        InvoiceIdSource ids = mock(InvoiceIdSource.class);
        when(ids.nextId()).thenReturn("INV-101");

        Instant fixed = Instant.parse("2026-10-15T09:30:00Z");
        Clock clock = Clock.fixed(fixed, ZoneOffset.UTC);

        InvoiceService sut = new InvoiceService(ids, clock);

        assertEquals(
                new IssuedInvoice("INV-101", fixed),
                sut.issue());
        verify(ids).nextId();
    }
}
```

**Value of this refactoring:**

- The SUT still runs real logic; the test does not mock `InvoiceService` itself.
- No static mocking of `System`, `UUID`, or constructor interception needed.
- Independent of CI machine wall-clock timestamps.
- `InvoiceIdSource` is a simple collaborator mockable via basic mechanisms.
- The test verifies one key interaction and asserts business values, without inspecting internal `Clock.fixed` implementation.

Still, if the environment **cannot initialize any Mockito mock at all** because the default inline plugin fails, even the interface test above will fail. Refactoring reduces **need for advanced instrumentation**; it does not magically fix broken classpaths or incompatible JVMs. When needed, a **fake** implementing the interface has zero Mockito dependency:

```java
final class FixedInvoiceIds implements InvoiceIdSource {
    @Override
    public String nextId() {
        return "INV-101";
    }
}
```

A test using `new FixedInvoiceIds()` and `Clock.fixed(...)` exercises SUT logic without creating any Mockito mock.

## 14. Why Mocking System Classes and Static Initializers Is Dangerous

Inline instrumentation is not omnipotent. Two categories must be separated:

**Static methods:** some methods on application-owned classes can be mocked with `mockStatic(...)` when the maker and JVM support it.

**Static initializers (`static { ... }` or static field initialization):** handled by the JVM during class initialization. Mockito provides no general mechanism to re-run `<clinit>` or undo initialized static state. An `ExceptionInInitializerError` can leave behind `NoClassDefFoundError` on subsequent uses in the same JVM; adding `mockStatic` will not safely "restart" the class.

Counterexample:

```java
final class GlobalConfiguration {
    static final String ENDPOINT = loadConfigAtClassInit();

    private static String loadConfigAtClassInit() {
        // Example of a failing config source.
        throw new IllegalStateException("Configuration unavailable");
    }
}
```

If the JVM fails to initialize `GlobalConfiguration`, the real problem is **side effects inside class initialization**, not a missing Mockito matcher. For testability, turn the configuration source into an injected interface/provider rather than reading from a static initializer with irreversible side effects.

Core classes like `System` or `Thread` participate in the JVM's own mechanics and test runner infrastructure. Static mocking on them can be rejected by Mockito or trigger recursion/platform instability. Use **`Clock`**, configuration adapters, and injectable gateways instead of trying to mock every system function.

## 15. IDE Passes, CI Fails: Build a Comparison Table Before Editing

`MockMaker` initialization errors are often **environment-dependent**. The IDE might use a full JDK while CI runs a stripped runtime or test fork with stricter policies.

| Comparison dimension | What to collect | Why it helps |
| --- | --- | --- |
| **Test runtime JDK** | `java.version`, `java.vendor`, `java.vm.name` | Identifies the actual VM running tests, not just the compiler version. |
| **Test launcher** | IDE, Gradle, Maven Surefire/Failsafe, custom runner | Each launcher can pass different classpaths and JVM args. |
| **Mockito/Byte Buddy** | Resolved versions, dependency conflicts, duplicate JARs | Resolves missing classes or bytecode incompatibilities. |
| **Agent startup flags** | Is `-javaagent` present? Is it passed to test forks? | Instrumentation may depend on startup args. |
| **Dynamic attach policy** | VM options, container policies, whether runtime image includes Attach API | Explains attach failures. |
| **Other frameworks/agents** | Coverage, profilers, tracing, application agents | May conflict over bytecode transformers or load order. |
| **Test type** | Interface/final/static/construction; isolated vs. full suite | Separates maker limitations from test state leaks. |
| **Unit test JVM** | Specific test task/fork/subprocess | An external `java -version` command may not match the test VM. |

A **temporary Java diagnostic snippet for runtime inspection**:

```java
System.out.println("java.version = "
        + System.getProperty("java.version"));
System.out.println("java.vendor = "
        + System.getProperty("java.vendor"));
System.out.println("java.vm.name = "
        + System.getProperty("java.vm.name"));
```

Do not leave these `println` lines across the whole test suite. Move them into build logs or diagnostic issue notes. A completely different JDK version can be the root clue even when test code did not change.

### Build Tools Can Also Spawn Multiple JVM Forks

Configuring `-javaagent` on the main application **does not guarantee** Gradle/Maven test forks receive it. If a subset of tests runs in another task or plugin worker, configure the right target. When tests pass in the IDE yet fail in CI, compare the **actual test process JVM arguments**, not just build scripts on disk.

## 16. When Is an Error Unrelated to the Agent?

Several messages occur only after mocks were created successfully:

| Error | Symptom | Where to check |
| --- | --- | --- |
| `UnnecessaryStubbingException` | Stub created yet unused by SUT. | Remove unused stub; check test branches, do not touch agents. |
| `PotentialStubbingProblem` | Invocation mismatches stub under strictness. | Inspect matchers/arguments/stubbing setup. |
| `WantedButNotInvoked` | Verification expected an interaction that never occurred. | Did SUT take that branch, and is it the right mock instance? |
| `TooManyActualInvocations` | More matching calls than `times(n)`. | Loops, retries, callbacks, test miscounting. |
| `TooFewActualInvocations` | Fewer matching calls than expected. | Filters, early returns, incomplete callbacks. |
| `InvalidUseOfMatchersException` | Mixed matchers with raw values in the same invocation. | Use `eq(...)` for remaining parameters. |
| `NotAMockException` | `verify(...)` or stubbing received a non-mock object. | Check fixture and variable passed to Mockito. |
| `NullPointerException` from null `@Mock` field | Unprocessed annotations or wrong lifecycle. | Check `MockitoExtension`/`MockitoAnnotations`. |

**Do not apply the same remedy to every Mockito error.** Matcher/verification errors are fixed in test code; `MockMaker`/Byte Buddy/agent errors live in runtime, dependencies, or instrumentation support.

## 17. Common Wrong Fixes

### "Add Every JVM Flag Just to Be Safe"

Copying `--add-opens`, `-XX:+EnableDynamicAgentLoading`, `-Djdk.attach.allowAttachSelf=true`, or an unknown agent JAR can make environments harder to reproduce without solving the cause. Each flag has a specific purpose depending on VM/version. Only add one when **the stack trace and version documentation** show it is needed.

### "Upgrade Byte Buddy Alone to Latest"

Mockito and Byte Buddy have compatibility constraints. Upgrading one piece alone can cause `NoSuchMethodError` or other initialization failures. Prefer a **verified dependency alignment** and inspect which dependency is forcing an older version.

### "Switch to `@MockBean`/`@MockitoBean` and Done"

In web slices or Spring contexts, bean-mock annotations replace collaborators **inside the Spring `ApplicationContext`**; they will not fix JVM instrumentation if Mockito cannot instantiate mocks. **Bean registration** and **mock creation** are two separate problems requiring separate diagnosis.

### "Remove All `final` Keywords"

`final` can express meaningful API invariants. If a single `final` collaborator is hard to mock, consider an interface/adapter. Never strip `final` everywhere or distort production design into forced inheritance just to work around broken test setup.

### "Reset Mockito Framework or Mocks"

`Mockito.reset(mock)` only handles stubbing/invocation state on an already-created mock; it **cannot fix** missing agents, Byte Buddy versions, or plugin loading. When plugin init fails, you often **do not even have a mock to reset**.

### "Make Tests Pass with `@Disabled`"

Disabling tests just to bypass environment failures hides regression coverage. If a feature genuinely must be skipped on a specific unsupported runtime, establish an explicit test matrix policy rather than silently dropping `static`/`final` coverage.

## 18. Ordered Isolation Workflow That Works

```mermaid
flowchart TD
    A["Test fails creating mock"] --> B["Read deepest root cause"]
    B --> C{"Missing class / NoSuchMethod?"}
    C -->|"Yes"| D["Inspect test runtime dependency graph"]
    C -->|"No"| E{"Unsupported class file / Java version?"}
    E -->|"Yes"| F["Align Mockito–Byte Buddy with test JDK"]
    E -->|"No"| G{"Agent attach / instrumentation?"}
    G -->|"Yes"| H["Check VM, Attach API, policy,<br/>valid startup agent"]
    G -->|"No"| I["Probe interface/final/static,<br/>inspect MockMaker plugin"]
    D --> J["Re-run minimal probe"]
    F --> J
    H --> J
    I --> J
    J --> K{"Probe passes?"}
    K -->|"Yes"| L["Re-run SUT tests and related suite"]
    K -->|"No"| B
```

Practical checklist:

1. **Capture the full error** from the very first failure, not just the `Could not initialize plugin` line.
2. **Locate the root cause** inside the `Caused by` blocks: classpath, VM, attach, or bytecode version.
3. **Inspect the actual test JVM:** version/vendor/VM, classpath, agent args, and how tests launch.
4. **Isolate the smallest probe:** `mock(Interface.class)`, then `final`, `mockStatic`, or `mockConstruction` if genuinely needed.
5. **Verify the selected `MockMaker`** via version/config/plugin resources instead of guessing from an import line.
6. **Inspect the resolved dependency graph**, especially Mockito, Byte Buddy, and Byte Buddy Agent.
7. **If agent/attach failed**, determine if the runtime supports instrumentation; when configuring a startup agent, verify JAR/manifest/version and test forks.
8. **If Byte Buddy/JDK failed**, align dependencies instead of adding matchers or random flags.
9. **Prefer designs needing less instrumentation:** interface ports, constructor injection, `Clock`, fakes.
10. **Re-run probes, SUT tests, and a representative suite** rather than concluding from a single passing test.
11. **Record root cause and minimal change** in incident notes so CI/teammates can reproduce it.
12. **Separate technical setup checks from business behavior QA:** succeeding at mock creation does not mean business assertions are valid.

### Incident Recording Template for the Team

```text
Test: FinalClassMockProbeTest.canMockFinalClassIfMakerSupportsIt
Where: Mockito.mock(FinalTaxPolicy.class)
Test JVM: JDK <version>, <vendor>, <VM name>
Runner: IDE / Gradle test / Maven Surefire
Mockito: <resolved version>
Byte Buddy + Agent: <resolved versions>
Selected maker/config: <evidence>
Root cause: <deepest relevant Caused by>
Minimal reproducer: interface PASS/FAIL; final PASS/FAIL;
                   static PASS/FAIL (if relevant)
Resolution: <dependency alignment / VM config / valid startup agent /
             redesign boundary>
Remaining gaps: <integration tests / JDK matrix / runtime restrictions>
```

The template uses **placeholders** to record real observations; never fabricate version numbers or claim an active mock maker without verifying it.

## 19. Typical Diagnostic Scenarios

### Scenario A — Newer Java, Older Byte Buddy

**Symptom:** tests start, Mockito tries creating a mock, and the cause states `Java ... is not supported by the current version of Byte Buddy`.

**Direction:** inspect the test runtime JDK and dependency graph; pick a Mockito/Byte Buddy set supporting the active Java class file version. Do not swap `@Mock` for `mock(...)` or add `lenient()`, because both still use the same underlying infrastructure.

### Scenario B — Full JDK Passes, Stripped Runtime Fails

**Symptom:** IDE passes while CI reports `Could not self-attach` or missing Attach API errors.

**Direction:** compare runtime images and launchers. If inline mocking is required, look into supplying a supported startup agent or using an appropriate JDK/test JVM. If the project only mocks interfaces, consider a non-instrumentation maker or fakes. Never assume a JVM flag will magically restore modules stripped from the runtime image.

### Scenario C — CI Only Prints a Dynamic Agent Loading Warning

**Symptom:** all tests pass, yet logs print a dynamic agent loading warning.

**Direction:** this is a **future compatibility/policy** concern, not an assertion failure. Plan for a proper startup agent or test restructuring per project strategy; do not blindly silence warnings while ignoring agent guidance.

### Scenario D — Interface Passes Yet `final` Fails

**Symptom:** `mock(RateGateway.class)` passes; `mock(FinalTaxPolicy.class)` fails because `final` is unsupported.

**Direction:** check the active mock maker; it may be the subclass maker. Use an interface port if domain design allows, or a maker supporting `final` with valid instrumentation. Do not assume Byte Buddy fails to recognize the JDK.

### Scenario E — Mockito Class Missing Byte Buddy Agent

**Symptom:** `NoClassDefFoundError` or `ClassNotFoundException` involving `net.bytebuddy.agent`.

**Direction:** the resolved test runtime classpath is missing a dependency or had its version excluded/overridden. Inspect BOMs/constraints/packaging instead of pointing `-javaagent` at a random JAR to mask missing classes.

### Scenario F — Only Static Mocking Core JVM Classes Is Rejected

**Symptom:** interface/`final` mocks and application static helpers pass, yet trying to mock `System` or `Thread` fails.

**Direction:** this is likely a **target class limitation**, not a global agent failure. Use time/config abstractions or adapters. Never treat testing core JVM classes as the sole check of inline capability.

### Scenario G — Passes Alone, Fails Under Parallel Suite Execution

**Symptom:** `mockStatic` opens a scope, then another task misses the mock or other tests are impacted.

**Direction:** inspect **thread-bound scopes**, `MockedStatic` closing, execution order, and concurrency. Do not confuse static-mock scope issues with Byte Buddy initialization failures. When suites share mutable static state, isolate tests instead of resetting plugins arbitrarily.

### Scenario H — Mock Initializes Fine Yet Stubbing Fails

**Symptom:** mock is created and test runs, then reports `UnnecessaryStubbingException`.

**Direction:** execution already passed `MockMaker`. The issue is an unused stub or wrong branch; fix Arrange/test instead of adding agents.

## 20. Self-Check Exercises

**Exercise 1.** `Mockito.mock(Interface.class)` throws `Could not initialize plugin: MockMaker` before any `when` runs. Should you fix matchers first?

**Answer:** No. The error occurred in the mock/plugin creation layer; read the nested cause and inspect Mockito–Byte Buddy–JVM/agent setup.

**Exercise 2.** A test prints `A Java agent has been loaded dynamically` yet still passes. Is that proof Byte Buddy is failing?

**Answer:** No. That may simply be a dynamic attach policy warning. Plan for future compatibility, but do not treat a warning by itself as a Mockito exception.

**Exercise 3.** Tests run on JDK 21 while an older Byte Buddy reports class file major 65 is unsupported. Do you need `--add-opens` first?

**Answer:** No. The main symptom is class file / bytecode version support. Check dependency resolution and upgrade/align a compatible library set.

**Exercise 4.** Why doesn't `@ExtendWith(MockitoExtension.class)` fix an agent attach error?

**Answer:** The extension manages Mockito lifecycle in JUnit; it still depends on a working `MockMaker`/Instrumentation layer to create mocks.

**Exercise 5.** Interface mocking passes while `final` class mocking fails. What is one valid explanation?

**Answer:** The active maker may not support `final`, such as the subclass maker. Verify the maker and technical requirements before tweaking JVM flags.

**Exercise 6.** With `MockedStatic<IdGenerator>`, why use `try-with-resources`?

**Answer:** To close the static mock scope and avoid leaking stubbed behavior into subsequent tests on the same thread. It does not fix JVM class initialization errors.

**Exercise 7.** If tests use `Clock.fixed` and `InvoiceIdSource` instead of static-mocking `System`/`UUID`, does the JVM no longer need Mockito/Byte Buddy at all?

**Answer:** Not if tests still mock interfaces with Mockito and the default maker needs initialization. However, this design removes complex static instrumentation needs; fakes can replace mocks completely if required.

**Exercise 8.** What does a `NoSuchMethodError` involving `net.bytebuddy` suggest checking?

**Answer:** Binary incompatibility/version skew or classpath mismatch; inspect resolved artifacts, not just attach flags.

**Exercise 9.** Why is running `java -version` in a terminal not enough to determine the JDK JUnit uses?

**Answer:** The IDE, build tool, or test fork may launch a different JDK. Verify the version inside the **actual test JVM**.

**Exercise 10.** Mockito reports `WantedButNotInvoked` after creating the mock successfully. Should you attach a Java agent?

**Answer:** Not as a first step. That is a verification failure; inspect SUT branches, mock instance wiring, arguments, and callback timing.

**Exercise 11.** Can `mockConstruction` make the JVM skip a failing static initializer?

**Answer:** No. Constructor interception and class initialization are distinct mechanisms; `<clinit>` failures must be fixed in class design/initialization.

**Exercise 12.** Why can't just any JAR be passed to `-javaagent`?

**Answer:** The JVM requires an agent JAR with a compatible manifest/entry point; select an artifact matching your Mockito version and test runtime rather than guessing by filename.

**Exercise 13.** If a test passes in the IDE and fails on CI with an attach error, what are the first three facts to compare?

**Hint:** Test JVM/runtime image, resolved Mockito–Byte Buddy versions, and the **test process's** JVM args/attach policies.

**Exercise 14.** Another library also using Byte Buddy throws `Unsupported class file major version`. Should you automatically blame Mockito?

**Answer:** No. Read the deep stack trace, the class being transformed, and which artifact actually threw before concluding.

**Exercise 15.** In a Spring test, a mock bean is missing from the context. Is that necessarily a `MockMaker` error?

**Answer:** No. It may be a bean registration or test slice configuration error. Only investigate under this lesson's group when Mockito fails to construct mock objects with plugin/Byte Buddy/agent causes.

## Key Takeaways

**`MockMaker` initialization failures occur in the test-double creation layer, not verification.** To fix properly, read the **nested root cause**; identify runtime Mockito–Byte Buddy versions, the test JDK/VM, the active maker, and how Java Instrumentation is provided. Distinguish **dependency mismatches**, **unsupported bytecode versions**, **restricted attach**, **makers lacking `final`/static/constructor support**, and **dynamic agent load warnings**. Use probes in sequence—interface → `final` → static/construction—when isolating capabilities, avoiding core classes like `System`/`Thread` as probes. Configure `-javaagent` only with supported JARs/versions/test forks rather than guessing JVM flags. Whenever possible, use interfaces, dependency injection, `Clock`, and fakes to reduce instrumentation needs; once mocks work, test **business contracts** with just-enough stubbing/`verify` rather than locking down implementation details.
