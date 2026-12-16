# Configuring the Agent by Active JDK and Mockito Version

> **Chapter:** Tools and Environment. **Module:** `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. This lesson focuses on configuring a **Java agent** for Mockito according to the JDK running unit tests and the Mockito version, so you can reliably practice test doubles, stubbing, argument matchers, `verify`, and `ArgumentCaptor`. Tooling setup is a prerequisite; the ultimate goal remains verifying Java code behavior without making tests brittle during refactoring.

## 1. Why does Mockito sometimes need a Java agent?

Mockito creates test doubles through a mechanism called a **mock maker**. Two mechanisms must be distinguished:

- **Subclass mock maker:** Generates a subclass and overrides methods. Works well for many interfaces and regular classes, yet cannot override `final` methods and does not provide static mocking.
- **Inline mock maker:** Uses **Byte Buddy** alongside **JVM Instrumentation** to alter class definitions, supporting scenarios like mocking `final` classes/methods and Mockito-supported static mocking APIs. This mechanism requires permission to instrument classes.

A **Java agent** is a JAR loaded by the JVM via the startup option `-javaagent:/path/to/agent.jar`. The agent can receive `Instrumentation` right when the JVM starts. If instrumentation is not already available, the inline mock maker may fall back on **dynamic attach** (attaching an agent to an already-running JVM).

On **JDK 21 and above**, dynamic agent loading can emit a warning under JEP 451; some environments or security policies also restrict dynamic attach. Therefore, in Mockito versions supporting startup agent mode, **configuring `-javaagent` on the test-executing JVM** makes instrumentation explicit, reliable, and independent of runtime self-attachment.

```text
                  JUnit Jupiter test
                         |
                         v
                   Mockito mock
                    /          \
           subclass mock maker   inline mock maker
                |                    |
          regular subclass     Byte Buddy + Instrumentation
                                     |
                            +--------+---------+
                            |                  |
                       -javaagent at       dynamic attach
                       JVM startup         (may warn or be blocked)
```

Three components are **not interchangeable**:

1. `org.mockito:mockito-core` holds Mockito's API and engine. In **Mockito 5 releases supporting startup agent usage**, the `mockito-core` JAR itself can be passed via `-javaagent`.
2. `org.mockito:mockito-junit-jupiter` supplies `MockitoExtension` to support `@Mock` and the JUnit Jupiter lifecycle. This extension **does not replace** JVM startup agent configuration.
3. `org.junit.jupiter:junit-jupiter` lets you declare and run tests on JUnit Platform; JUnit does not decide Mockito's mock maker.

For example, `when(mock.foo()).thenReturn(x)` is **stubbing**; `verify(mock).foo()` checks interactions; `-javaagent` only relates to the execution environment of **certain mock mechanisms**. Installing the agent correctly will not turn a failing assertion into a passing one.

## 2. Before configuring: identify the JDK and versions actually in use

At least three Java concepts must be separated: the **JDK used to compile**, the **JDK launching the build tool**, and the **JDK running the test process**. They can differ due to Maven Toolchains, Gradle toolchains, IDE settings, or CI.

| What to check | How to check | Reason |
| --- | --- | --- |
| Java on terminal | `java -version` | Shows the shell's default Java, not proof that the test JVM uses it. |
| Maven's Java | `mvn -version` or wrapper `mvnw` | Surefire/Failsafe can fork a separate process, especially when toolchains are used. |
| Gradle's Java | `./gradlew --version` and `javaToolchains` / `Test` task config | The Gradle daemon and test JVM can run different versions. |
| Mockito runtime | Dependency tree and actual resolved `mockito-core` version | Determines the mock maker, APIs, and matching JAR for the agent. |
| Byte Buddy | Inspect `byte-buddy` and `byte-buddy-agent` versions on the test runtime classpath | Byte Buddy incompatible with the JDK's class-file version breaks instrumentation. |
| Test type | Mocking interfaces, `final` classes, static methods, spies, or constructors | Not every mock requires the inline mock maker. |
| Test environment | IDE runner, Maven/Gradle, CI/container | Each runner configures JVM arguments in a different place. |

Typical commands to inspect the environment and dependencies:

```text
java -version
mvn -version
mvn dependency:tree -Dincludes=org.mockito,net.bytebuddy

./gradlew --version
./gradlew dependencies --configuration testRuntimeClasspath
./gradlew dependencyInsight --dependency mockito-core --configuration testRuntimeClasspath
```

On Windows, use `.\mvnw.cmd` or `.\gradlew.bat` if the project includes a wrapper. Inspect dependencies **resolved on the test runtime**, because a transitive library can shift the Mockito or Byte Buddy version away from what you expected.

### 2.1. Version-based compatibility rules

| Scenario | Characteristics | How to handle |
| --- | --- | --- |
| **Mockito 4.x default** | Uses subclass mock maker by default; `final`/static support requires intentionally enabling inline | If only mocking interfaces/non-`final` classes, do not add an agent out of habit. If inline is needed, use the `mockito-inline`/extension setup matching your exact Mockito 4 release. |
| **Mockito 5.x** | Inline mock maker is the default; Mockito 5 requires Java 11 or higher | Choose Mockito and Byte Buddy releases supporting the JDK that actually runs tests; use a startup agent if required by the environment or to avoid dynamic attach. |
| **Mockito 5 + JDK 21+** | Dynamic agent loading may emit warnings; attach-restricted environments may block it | Prefer a startup agent if supported by your Mockito release; verify the setup on the right test JVM runner. |
| **JDK newer than Byte Buddy supports** | May throw unsupported class-file version errors even with an agent configured | Upgrade compatible dependencies. An agent flag cannot substitute for bytecode support. |
| **Special runtimes** like Android / native image | Do not automatically provide full HotSpot JVM instrumentation | Check platform-specific mocking tools; consider hand-written test doubles or a suitable mock maker. |

**There is no single Mockito/JDK pair “right for every project.”** Versions in the configuration examples below serve as illustrations, not claims of being the latest releases. When upgrading your JDK, confirm the support matrix in the documentation of the Mockito, Byte Buddy, and test runner versions you use.

### 2.2. What does the JDK 21 warning say?

You may see a message resembling:

```text
WARNING: A Java agent has been loaded dynamically ...
WARNING: Dynamic loading of agents will be disallowed by default
         in a future release
```

This warning **does not mean tests failed**; it indicates an agent was attached dynamically. That agent could belong to Mockito or another tool. Identify which JAR is mentioned, which JDK is executing tests, and whether `-javaagent` was passed at startup to the right process.

Do not treat `-XX:+EnableDynamicAgentLoading` or `-Djdk.attach.allowAttachSelf=true` as the default fix. These options control dynamic attachment, depend on JVM version/policy, and are not equivalent to a proactive startup agent. Silencing the warning also will not fix a Byte Buddy/JDK incompatibility.

## 3. Choosing the agent path: use the right JAR and matching Mockito version

For **Mockito 5 versions supporting `mockito-core` as a Java agent**, the JVM argument format to pass is:

```text
-javaagent:/absolute/path/to/mockito-core-<version>.jar
```

`<version>` above is a placeholder—**do not copy it literally**. Build tools should resolve the JAR to its real path locally or on CI. If test runtime uses Mockito version **X**, supply the agent from that exact **X**, rather than using a mismatched Mockito JAR.

Do not blindly point to `mockito-junit-jupiter` (the JUnit extension) or just any JAR with “agent” in its name. The JVM requires a valid JAR with the corresponding manifest entry, such as `Premain-Class`. On older Mockito versions that do not support the declaration below, consult the mechanism specific to that version; passing `-javaagent` to a JAR lacking an entrypoint stops the JVM before tests even run.

**Only attach the agent to the test-running process**, never to production startup commands unless separately required. In multi-module builds, verify that the module containing the `Test` task or Surefire actually receives the configuration, instead of adding it only to the root project and assuming every submodule inherits it.

## 4. Configuring Gradle Kotlin DSL with Mockito 5

This example uses **Gradle Kotlin DSL**, JUnit Jupiter, and Mockito 5 with **illustrative** versions. Mockito `5.18.0` is pinned here purely as an example to keep both dependency paths aligned; when applying it, select a version verified by your project as compatible with the actual JDK.

In `build.gradle.kts` of the module containing tests:

```kotlin
import org.gradle.api.tasks.Classpath
import org.gradle.api.tasks.testing.Test
import org.gradle.process.CommandLineArgumentProvider

val mockitoVersion = "5.18.0" // Illustrative; align with your project.
val mockitoAgent by configurations.creating

dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.4")
    testImplementation("org.mockito:mockito-junit-jupiter:${mockitoVersion}")

    // Need only the mockito-core JAR for the JVM to use as an agent.
    mockitoAgent("org.mockito:mockito-core:${mockitoVersion}") {
        isTransitive = false
    }
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()

    jvmArgumentProviders.add(object : CommandLineArgumentProvider {
        @get:Classpath
        val agentClasspath = mockitoAgent

        override fun asArguments(): Iterable<String> =
            listOf("-javaagent:${agentClasspath.singleFile.absolutePath}")
    })
}
```

Part-by-part explanation:

1. `testImplementation` puts JUnit, Mockito APIs, and `MockitoExtension` on the test classpath.
2. `mockitoAgent` is a dedicated configuration letting Gradle resolve the exact `mockito-core` JAR. `isTransitive = false` keeps the configuration to a single file, matching `singleFile`.
3. `jvmArgumentProviders` supplies **one intact JVM argument** to each `Test` task; this also works safely when file paths contain spaces.
4. `@Classpath` declares the agent file as a task input so Gradle tracks changes and caching properly.
5. `tasks.withType<Test>().configureEach` applies to `Test` tasks in the configured module. If there are other subprojects, apply it to the right subprojects or via an intentional shared convention.

If you already use a **version catalog**, ensure `mockito-junit-jupiter` and the `mockito-core` agent are governed by the same version (or compatible version constraints) instead of introducing scattered version numbers.

Test the setup:

```text
Linux/macOS: ./gradlew test
Windows:     .\gradlew.bat test
```

**IDEs are a separate runner:** If the IDE delegates test execution to Gradle, the task's JVM args are normally applied. If the IDE uses its built-in JUnit runner, Gradle's `jvmArgumentProviders` may be ignored; add the VM options to the corresponding run configuration or switch to the Gradle runner.

## 5. Configuring Maven Surefire with the Mockito agent

In Maven, a clean approach is to **copy the exact resolved Mockito JAR** into the build directory, and then point Surefire's test JVM to that path. This avoids relying on differing `~/.m2/repository` locations between laptops and CI.

In `pom.xml`, add/update the sections below; do not create duplicate `<properties>`, `<dependencies>`, or `<build>` blocks if the POM already has them—merge them into the proper places. Versions are illustrative:

```xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
    <mockito.version>5.18.0</mockito.version>
    <junit.version>5.11.4</junit.version>

    <!-- Allow @{argLine} to expand even when JaCoCo is absent. -->
    <argLine></argLine>
</properties>

<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>${junit.version}</version>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.mockito</groupId>
        <artifactId>mockito-junit-jupiter</artifactId>
        <version>${mockito.version}</version>
        <scope>test</scope>
    </dependency>
</dependencies>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-dependency-plugin</artifactId>
            <version>3.6.1</version>
            <executions>
                <execution>
                    <id>copy-mockito-agent</id>
                    <phase>generate-test-resources</phase>
                    <goals><goal>copy</goal></goals>
                    <configuration>
                        <artifactItems>
                            <artifactItem>
                                <groupId>org.mockito</groupId>
                                <artifactId>mockito-core</artifactId>
                                <version>${mockito.version}</version>
                                <outputDirectory>${project.build.directory}/mockito-agent</outputDirectory>
                                <destFileName>mockito-core.jar</destFileName>
                            </artifactItem>
                        </artifactItems>
                    </configuration>
                </execution>
            </executions>
        </plugin>

        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <version>3.5.2</version>
            <configuration>
                <argLine>@{argLine} "-javaagent:${project.build.directory}/mockito-agent/mockito-core.jar"</argLine>
            </configuration>
        </plugin>
    </plugins>
</build>
```

Four important points in this snippet:

- The `maven-dependency-plugin` execution runs in `generate-test-resources`, **before** Surefire; the agent file exists when the test JVM starts.
- `"-javaagent:.../mockito-core.jar"` is enclosed in double quotes to handle paths containing spaces. Never store the agent in a developer-specific fixed directory.
- `@{argLine}` is Surefire's **late property evaluation** syntax. It combines an agent prepared by JaCoCo (if used) with the Mockito agent. Declaring an empty `<argLine></argLine>` avoids an unresolved placeholder if no other plugin populates the property.
- For modules using `maven-failsafe-plugin` to run integration tests that also require inline mocks, pass the agent to **Failsafe's JVM** as well; Surefire configuration does not automatically cover every runner.

Test the setup:

```text
Linux/macOS: ./mvnw test
Windows:     .\mvnw.cmd test
Without wrapper: mvn test
```

If the project manages plugins in a parent POM's `pluginManagement`, check that executions/configurations are inherited or activated in the module actually running tests.

## 6. When JaCoCo or multiple Java agents are present

The **Mockito agent** provides the instrumentation needed for the inline mock maker; the **JaCoCo agent** collects coverage. Both serve different purposes, and a JVM can accept multiple `-javaagent:...` arguments as long as their versions are compatible.

A common mistake is **overwriting existing JVM arguments** when adding a new agent.

| Tool | Error-prone situation | Safe configuration approach |
| --- | --- | --- |
| Maven Surefire | Writing a new `<argLine>-javaagent:mockito...</argLine>` drops the JaCoCo value set in `argLine` | Use Surefire's `@{argLine}` when appropriate and preserve other project JVM options. |
| Maven Failsafe | Configured Surefire, yet integration tests spawn a separate JVM | Configure the agent for Failsafe if integration tests genuinely use inline Mockito. |
| Gradle | Overwriting the entire `jvmArgs` list or configuring one task while tests run on another | Use `jvmArgumentProviders` and verify the `Test` tasks configured. |
| IDE | Tests run via the IDE runner without picking up Maven/Gradle args | Select the build tool's runner or set VM options on the run configuration. |
| CI | Build tool resolves different dependencies from cache/lockfiles, or uses a different Java toolchain | Use wrappers, pin versions clearly, inspect the dependency tree, and verify the runtime test JVM. |

When using Maven's JaCoCo `prepare-agent` goal, the plugin typically writes JaCoCo flags into the `argLine` property before Surefire runs. The `@{argLine} "-javaagent:..."` syntax preserves those flags via late evaluation. If the project configures a **custom property name** for JaCoCo, reference that exact property name instead of assuming every project uses the same name.

Do not add the Mockito agent to production application launch commands just because unit tests need it. Keep both the dependency and agent strictly in test scope.

## 7. Smoke test to verify the mock maker

A short smoke test can answer the question: **can the current test runtime mock a final class?**

File `src/test/java/training/mockagent/MockitoInlineSmokeTest.java`:

```java
package training.mockagent;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

final class FinalCurrencySource {
    String currency() {
        return "VND";
    }
}

class MockitoInlineSmokeTest {
    @Test
    void mocksFinalClass() {
        FinalCurrencySource source = mock(FinalCurrencySource.class);
        when(source.currency()).thenReturn("USD");

        assertEquals("USD", source.currency());
    }
}
```

Prerequisite: the project has compatible JUnit Jupiter and Mockito versions. This simple test **does not need `MockitoExtension`** because it calls `mock(...)` directly; the extension is useful when using `@Mock` annotations. With the subclass mock maker, mocking a `final` class this way is unsupported; with inline Mockito working, this simple case passes.

**Limitation of the smoke test:** a green test only proves mocking a `final` class works. It **does not prove the JVM used a startup agent**, because dynamic attach could also make it pass. To verify the mechanism, inspect the test process's JVM arguments, check for dynamic attach warnings (if any), and verify the actual agent path supplied.

### Adding a business test to avoid losing sight of the goal

After verifying the environment, test a real SUT, such as `CheckoutService` accepting `PaymentGateway`. Put these two types in `src/main/java/training/mockagent/CheckoutService.java`:

```java
package training.mockagent;

interface PaymentGateway {
    int feeInCents(String customerId);
}

final class CheckoutService {
    private final PaymentGateway gateway;

    CheckoutService(PaymentGateway gateway) {
        this.gateway = gateway;
    }

    int totalInCents(String customerId, int amountInCents) {
        if (amountInCents < 0) {
            throw new IllegalArgumentException("negative amount");
        }
        return amountInCents + gateway.feeInCents(customerId);
    }
}
```

Example JUnit Jupiter + Mockito test in `src/test/java/training/mockagent/CheckoutServiceTest.java`:

```java
package training.mockagent;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class CheckoutServiceTest {
    @Test
    void computesTotalUsingStubbedFee() {
        PaymentGateway gateway = mock(PaymentGateway.class);
        when(gateway.feeInCents("C-1")).thenReturn(1_500);
        CheckoutService sut = new CheckoutService(gateway);

        int actual = sut.totalInCents("C-1", 10_000);

        assertEquals(11_500, actual);
    }
}
```

This is a behavioral test: stub the dependency's response, and assert the calculated total. There is no need to call `verify(gateway).feeInCents("C-1")` when the requirement is simply computing the right total. `verify` makes more sense when an interaction is part of the contract, such as not sending an email when validation fails or recording an audit event.

## 8. How to diagnose when tests fail to run

Start from the **root exception** and identify where failure occurs: could the JVM not start, could Mockito not create the mock, or did the test create the mock and fail an assertion?

| Symptom | Potential cause | Diagnostic steps |
| --- | --- | --- |
| `WARNING: A Java agent has been loaded dynamically` | JVM detected a dynamically loaded agent on a newer JDK; may be Mockito or another tool | Check which JAR is named in the warning. Inspect `-javaagent` on the **actual test JVM**. |
| `Could not initialize inline Byte Buddy mock maker` | Runtime cannot provide instrumentation, dynamic attach blocked, or incompatible mock maker/agent | Check JDK, startup agent, Mockito/Byte Buddy, and root stack trace. |
| `Java ... is not supported by the current version of Byte Buddy` | Active Byte Buddy does not support the JDK/class-file version | Upgrade to a supported Mockito/Byte Buddy pair rather than adding a JVM flag. |
| `Error opening zip file or JAR manifest missing` | Wrong agent path, file missing / not yet copied, or invalid JAR | Verify the actual file and double-quoting if the path contains spaces. |
| `Failed to find Premain-Class manifest attribute` | Passed `-javaagent` to a JAR lacking a startup agent entrypoint | Verify artifact/version. Do not pass `mockito-junit-jupiter` as the agent. |
| Interface mocks work, `final`/static mocks fail | Subclass mock maker, old Mockito version, or runtime disallows inline | Check active mock maker and runtime instrumentation capabilities. |
| `NoClassDefFoundError` / `NoSuchMethodError` involving Byte Buddy | Dependency conflict or incompatible mixed versions | Inspect the dependency tree and eliminate older versions pulled onto test runtime. |
| `InaccessibleObjectException` | Java module/reflection restriction while instrumenting a class | Identify the offending class/module, upgrade libraries; only use targeted `--add-opens` when needed. |
| Passes via Gradle, fails in standalone IDE run | Runners use different JVM args or JDKs | Check the active runner and update its VM options accordingly. |
| Passes locally, fails on CI | Different runtime JDK, plugins, cache, or attach policies | Print the test process JDK, resolved dependencies, JVM args, and agent path. |
| `UnnecessaryStubbingException` | Test configured an unused stub | Remove or move the stub to the right test; **no agent change needed**. |
| `Wanted but not invoked` | SUT did not invoke the collaborator as `verify` expected, or test verified the wrong mock/args | Review requirements and execution flow; **do not assume an agent error**. |

Recommended triage order:

1. **Read the final message and deepest root cause** (`Caused by`). Distinguish JVM startup, mock initialization, stubbing/verification, and assertion errors.
2. **Verify the test-executing Java runtime**, not just `JAVA_HOME`. IDEs, CI, or build tools may fork a different JVM.
3. **Print the dependency tree** to verify the exact `mockito-core` and `byte-buddy` versions in use.
4. **Check startup flags** and JAR paths. The JAR must exist when the test JVM starts.
5. **Run the smoke test** above. If it passes while business tests fail, focus on SUT/test behavior instead of tweaking JVM flags.

An additional diagnostic on supported JDKs is inspecting startup agent settings in runner logs or the test process's JVM arguments. Do not rely on *the absence of warnings* as your sole proof: warnings can come from another agent and render differently across environments.

## 9. Can you use the subclass mock maker to avoid instrumentation?

If a project only mocks interfaces and ordinary classes while inline instrumentation is unavailable in a special runtime, you can **consider the subclass mock maker**. Using Mockito's extension mechanism, place a file at:

```text
src/test/resources/mockito-extensions/org.mockito.plugins.MockMaker
```

Contents explicitly selecting the subclass mock maker:

```text
mock-maker-subclass
```

**Changing the mock maker changes Mockito's capabilities.** The subclass mock maker does not support cases like mocking `final` classes or static mocking. Never switch to it just to hide a warning if your tests genuinely need inline.

In **Mockito 4**, enabling inline and using `mockito-inline` differs from **Mockito 5**, where inline is the default. When upgrading major versions, audit extension files and old dependencies so unintended overrides do not linger. On specialized JVM runtimes, always verify real support before following guides written for standard HotSpot Java.

## 10. Do not let expanded mocking capabilities make tests brittle

A Java agent solves technical problems, but it does not decide **what should be mocked**. In Java unit tests, distinguish:

| Concept | Purposeful usage |
| --- | --- |
| **Stub** | Have a dependency return a known value so the SUT takes the branch under test. |
| **Fake** | Replace a real system with a simple working implementation, such as an in-memory repository. |
| **Mock** | Configure responses and verify interactions with a collaborator when required by specification. |
| **Spy** | Wraps a real object and can call real methods; watch out for side effects when stubbing. |
| **Argument matcher** | Use `any()`, `eq(...)` to describe flexible yet bounded arguments; within one call, if one argument uses a matcher, all remaining arguments must also use matchers. |
| **Verify** | Check meaningful interaction behavior, e.g., “save exactly one receipt.” |
| **ArgumentCaptor** | Inspect an object the SUT constructed and handed to a collaborator when direct argument assertions are unclear. |

For instance, `verify(store).save(expectedReceipt)` can suffice if `Receipt` is a record with proper `equals`. Do not use `ArgumentCaptor` solely because you know the syntax. Similarly, calling `verifyNoMoreInteractions(...)` on every mock ties tests tightly to call structure and breaks them on refactors that preserve business behavior.

If you find yourself mocking constructors, static methods, spying internal SUT methods, and chaining deep stubs back-to-back, review the design: are dependencies instantiated inside the SUT, accessed via global state, or buried in overly deep object chains? Constructor injection, factories, adapters, and `Clock` usually create **clearer test boundaries**. Even so, static/constructor mocking can still help when writing characterization tests for legacy code that cannot be safely refactored right away.

**Separate the two problems:** Configuring `-javaagent` solves **JVM instrumentation**; good unit test design solves **protecting behavior**.

## 11. Self-practice exercises and completion criteria

### Exercise 1 — JDK 21, Mockito 5, green tests with warning

A project runs JDK 21 in CI and uses Mockito 5 to mock `final` classes. Tests pass, yet logs print a dynamic agent loading warning. Answer: which process does the warning concern, why are green tests not proof of a startup agent, and which JVM needs `-javaagent`? Describe how to verify the **exact JAR used**, not merely silencing the warning.

### Exercise 2 — Gradle vs. IDE discrepancy

Running `./gradlew test` passes, while clicking Run test in the IDE fails immediately at `mock(FinalCurrencySource.class)`. Check: is the IDE using the Gradle runner or its built-in JUnit runner? Which JDK runs tests in the IDE? Which VM options are passed? Propose a standardized fix without changing test logic.

### Exercise 3 — JaCoCo and Mockito agent in Maven

A Maven project already uses JaCoCo. After replacing `argLine` with just `-javaagent:mockito-core.jar`, tests still pass but the coverage report is empty. Identify the configuration bug and explain how using `@{argLine}` combined with the Mockito agent resolves it when JaCoCo sets the `argLine` property.

### Exercise 4 — Classifying failures

Classify the following messages as **environment/mock maker configuration**, **test/stubbing**, or **SUT behavior**:

1. `Could not initialize inline Byte Buddy mock maker`.
2. `UnnecessaryStubbingException` from an unused stub.
3. `assertEquals(12_000, sut.total())` fails because actual was `11_500`.
4. `Failed to find Premain-Class manifest attribute` at JVM startup.
5. `Wanted but not invoked` after the service changed its processing flow.

### Completion checklist

- [ ] Know clearly which JDK Maven/Gradle/IDE/CI uses to **run tests**, not only to compile.
- [ ] Confirmed `mockito-core`, Byte Buddy, and mock maker versions are runtime-compatible.
- [ ] If using a startup agent, `-javaagent` points to the **matching-version** Mockito JAR on the right test JVM.
- [ ] Setups with JaCoCo, Failsafe, and other agents preserve all required JVM arguments.
- [ ] Appropriate smoke test passes; agent loading mechanism verified separately when needed.
- [ ] Business unit tests run independently, asserting outcomes or verifying interactions for valid reasons.
- [ ] Do not treat silencing warnings as proof that the root cause was resolved.

**Remember:** Tailor agent configuration to your **actual test-executing JDK**, **Mockito/Byte Buddy versions**, and **active mock maker**. With Mockito 5 versions supporting startup agents, passing `-javaagent` to the test JVM avoids relying on dynamic attach on newer JDKs. Once the environment is stable, favor simple stubs and assertions; only verify essential interactions so tests remain valuable after refactoring.
