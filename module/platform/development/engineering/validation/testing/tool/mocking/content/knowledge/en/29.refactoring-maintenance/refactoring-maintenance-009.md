# Running Tests in CI with Reproducible Dependency and Agent Configurations

## 1. The Problem: Tests Pass Locally Yet Fail in CI

A Java unit test using **JUnit Jupiter and Mockito** can succeed on a developer's laptop yet fail in CI even when source code did not change:

~~~text
DEVELOPER MACHINE                     CI
-------------------------------      --------------------------------
JDK 17 + Maven from PATH             JDK 21 + different Maven version
Dependencies loaded from old cache   Dependencies freshly resolved
Mockito self-attaches agent cleanly  JVM restricts dynamic agent attach
Single test run inside IDE           Surefire runs full suite / forks JVM
Machine-local clock, locale, zone    Different container/runner settings
Result: PASS                         Result: FAIL or warnings
~~~

The fault does not necessarily lie in stubbing or `verify(...)`. **The execution environment is also an input to the test**: Java version, build tool, JUnit Platform, Mockito, Byte Buddy, JVM agents, OS, test runner, and fixture construction all influence results.

A test suite is **reproducible** when the team controls enough critical factors so the same source revision can be built and tested under a defined configuration. The goal is not guaranteeing "every machine always passes"; the goal is **reducing uncontrolled variables and recording enough information to reproduce any failure**.

In the **Refactoring and Maintenance** chapter of the module practicing **test doubles, Mockito, argument matchers, `verify`, and `ArgumentCaptor`**, this lesson focuses on steps to run Java unit tests in CI:

- Pinning **JDK, Maven Wrapper, dependencies, and plugins**.
- Proactively configuring the **Java agent** for Mockito inline mocking where instrumentation is needed.
- Ensuring **JUnit Jupiter is discovered and executed by Maven Surefire**.
- Distinguishing **dependency caching** from version pinning.
- Controlling **JVM forks, parallelism, time zones, async code, and mock resources**.
- Designing a CI pipeline reproducible with the same command locally.
- Diagnosing "CI-only" failures layer by layer rather than masking symptoms with `Thread.sleep(...)` or disabling strictness.

## 2. What Levels Does "Reproducible" Have?

Declaring a dependency version must not be equated with full test reproducibility.

| Level | Must Be Pinned or Recorded | Risk If Omitted |
| --- | --- | --- |
| **Source code** | Reviewed commit, branch, build configuration. | Running two different revisions and comparing results. |
| **JDK** | Vendor/distribution, major and patch versions when strict. | Differing JVM mechanics, modules, agent attach, charsets. |
| **Build tool** | Maven version from Wrapper; trusted Wrapper config source. | Laptop runs Maven 3.9.x, CI runs a different version. |
| **Libraries** | Direct versions and transitive dependency resolution. | Incompatible Mockito, Byte Buddy, JUnit Platform. |
| **Build plugins** | Compiler, Surefire, dependency plugin, JaCoCo if used. | Tests skipped or JVM `argLine` overwritten. |
| **Agent/instrumentation** | Exact agent JAR, path, and config when forking JVMs. | Static/final/constructor mocking fails on other JDKs/runners. |
| **Invocation** | Command, module, profile, fork count, parallelism. | IDE runs one test; CI runs full suite with shared state. |
| **Data, time, and infra** | Fixtures, `Clock`, locale, timezone, DB/files/ports, or container images. | Outcomes depend on wall-clock time, order, or leftover resources. |

**Practical definition:** for a given commit, another engineer can run the same command with the same toolchain and dependency set, and failures contain enough detail to reproduce locally.

A green pipeline is not automatically well-controlled: for instance, CI might pull `LATEST` dependencies over the network or skip tests because the runner failed to discover JUnit. Therefore, beyond "pass/fail", inspect **test counts, dependency resolution, and JVM info**.

## 3. Picking a Consistent Reference Stack

In this lesson, examples use an **illustrative** stack:

| Component | Version in Example | Role |
| --- | --- | --- |
| Java | **JDK 21** (Temurin in CI) | Compiles and runs tests. |
| Maven | **Maven 3.9.x**, via repository-configured Maven Wrapper | Runs consistent builds. |
| JUnit Jupiter | **5.11.4** | Assertions, `@Test`, `@BeforeEach`, `@ExtendWith`. |
| Mockito | **5.15.2** | Mocks, spies, stubbing, verification, static/final mocking. |
| Maven Compiler Plugin | **3.13.0** | Compiles with `release=21`. |
| Maven Surefire Plugin | **3.5.2** | Discovers and executes unit tests via JUnit Platform. |
| Maven Dependency Plugin | **3.6.1** | Copies exact Mockito JAR as Java agent into build directory. |

This is an **intentionally illustrative version set**, not a claim that these are the newest versions or mandatory for every project. In real projects, pick a team-verified set, update under control, and consult each version's compatibility docs.

### Why Choose JDK 21 for the Agent Part?

In JDK 21, **JEP 451** adds warnings about **dynamic loading of Java agents** in certain scenarios. Mockito's inline mock maker relies on instrumentation; depending on initialization and environment, automatic agent attach may emit warnings or fail. Configuring the **agent at test JVM startup** via `-javaagent` reduces reliance on dynamic attach.

**Distinguish three statements:**

1. "JDK 21 warns on dynamic attach" **does not mean every Mockito 5 test fails on JDK 21**.
2. "Mockito 5 enables inline mocking by default" **does not mean every JVM allows automatic agent attach**.
3. "Configuring `-javaagent`" **does not prove tests are business-correct**; it only ensures instrumentation is supplied on time.

If you only mock interfaces, some projects may select a different mock maker; yet when mocking **final classes, static methods, or constructors**, understand your tool's inline instrumentation requirements and configure the environment accordingly.

## 4. Pinning Dependencies and Plugins in Maven

### 4.1. Declarations That Cause Drift

Avoid dynamic versions or unverified sources:

~~~xml
<!-- ANTI-PATTERN illustration only; do not use in standard POMs: -->
<version>LATEST</version>
<version>RELEASE</version>
<version>[5.0,)</version>
<version>5.0-SNAPSHOT</version>
~~~

Dynamic versions, ranges, or snapshots can give **two builds of the same commit** different artifacts. Snapshots have valid use cases in library development, yet require controlled repositories and update policies.

Also avoid pinning only Mockito while forgetting Surefire's version: JUnit 5 discovery relies on test providers and test runners. Maven can select different default plugins depending on lifecycle, parent POM, and Maven version.

### 4.2. Managing Transitive Dependencies

Mockito brings runtime dependencies such as **Byte Buddy** and mock-maker/instrumentation components. Do not force an older Byte Buddy version without checking compatibility against your pinned Mockito version.

To inspect the versions Maven actually resolved:

~~~powershell
.\mvnw.cmd -B -ntp dependency:tree

.\mvnw.cmd -B -ntp dependency:tree "-Dincludes=org.mockito,net.bytebuddy,org.junit.jupiter,org.junit.platform"
~~~

On Linux/macOS, use `./mvnw` instead of `.\mvnw.cmd`. These are **diagnostic commands**, not files created or outputs run inside this article.

If a project uses a parent POM or BOM, inspect the **effective dependency graph**, not only direct `<dependency>` entries. A version pinned in one module may be managed by the parent or overridden at another module level.

### Cache Is Not a Lockfile

Maven's cache, such as `~/.m2/repository`, reduces artifact download time. Yet **a cache does not pin dependency versions**. If a build uses version ranges or snapshots, caches and repository metadata can yield different results between laptop and CI.

Keep two concerns separate:

- **Pinning version selection:** POM, BOM, parent POM, wrapper, and repository policies.
- **Speeding up downloads:** caching keyed by dependency metadata (e.g. `pom.xml`), never treating cache as truth.

Under strict supply-chain requirements, also verify repository/mirror sources, checksums, and artifact provenance. Maven Wrapper can verify distribution checksums when configured with appropriate checksum properties; do not assume every existing wrapper already enables this check.

## 5. Maven Wrapper: Running the Exact Same Maven Version

Maven Wrapper stores runner commands inside the repository:

~~~text
project/
├── pom.xml
├── mvnw
├── mvnw.cmd
└── .mvn/
    └── wrapper/
        └── maven-wrapper.properties
~~~

An example `.mvn/wrapper/maven-wrapper.properties` might specify:

~~~properties
distributionUrl=https://repo.maven.apache.org/maven2/org/apache/maven/apache-maven/3.9.9/apache-maven-3.9.9-bin.zip
~~~

Maven 3.9.9 is merely a **concrete pinning example**, not the only valid version. In real projects, use the team-agreed Wrapper and verify distribution checksums/integrity. Never tweak the wrapper casually inside a PR just to patch a failing test.

Commands on both operating systems:

~~~powershell
# Windows
.\mvnw.cmd -version
.\mvnw.cmd -B -ntp clean verify
~~~

~~~bash
# Linux / macOS / most GitHub-hosted Ubuntu runners
./mvnw -version
./mvnw -B -ntp clean verify
~~~

`-B` enables batch mode; `-ntp` disables noisy download progress logs so CI output stays readable. `clean verify` is the standard Maven pipeline running through test phases, yet does not guarantee tests ran if profiles, skip flags, or plugin settings bypass them. Inspect Surefire reports.

### Maven Wrapper Does Not Pin the JDK

The Wrapper controls the Maven distribution, **not the JDK version**. You still need to manage `JAVA_HOME`/toolchains on developer machines and CI. If using Maven Toolchains Plugin, toolchains must be configured on the runner; an environment-specific toolchains file does not appear automatically just from the POM plugin.

When errors involve compilers or agents, record:

~~~powershell
java -version
.\mvnw.cmd -version
~~~

`mvnw -version` shows which JVM Maven actually runs on. That is vital evidence because `java -version` on `PATH` can differ from the JVM Maven uses if `JAVA_HOME` points elsewhere.

## 6. Mockito Inline and Why the Agent Needs Explicit Configuration

### 6.1. Interface Mocks vs. Final/Static Mocks Have Different Constraints

Mockito can mock a regular interface cleanly:

~~~java
PaymentGateway gateway = mock(PaymentGateway.class);
~~~

With modern Mockito, you can also mock many **final** types and scoped static methods:

~~~java
FinalClient client = mock(FinalClient.class);

try (MockedStatic<LegacyClock> clock =
         mockStatic(LegacyClock.class)) {
    clock.when(LegacyClock::todayUtc)
        .thenReturn("2031-03-04");
    assertEquals(
        "2031-03-04",
        LegacyClock.todayUtc());
}
~~~

`FinalClient` and `LegacyClock` appear in the self-contained example in section 10. Final/static mocking in Mockito relies on the inline mock maker's ability to **instrument classes**. Instrumentation uses a Java agent / Byte Buddy according to tool design and version.

### 6.2. Two Ways an Agent Enters the JVM

| Approach | Timing | Characteristics |
| --- | --- | --- |
| **Dynamic attach** | While JVM runs, Mockito/Byte Buddy attempts to attach instrumentation. | Can emit JDK 21+ warnings or be blocked by restricted environments. |
| **Startup agent** | JVM receives `-javaagent:<path-to-jar>` at launch. | Proactively supplies instrumentation before tests start; easy to codify in CI. |

In supported environments, Mockito 5 can use the `mockito-core` JAR as a startup Java agent. Use the exact JAR matching the **project's Mockito version**, rather than an absolute path from a laptop.

**Do not solve this by:**

- Setting `-XX:+EnableDynamicAgentLoading` just to hide warnings without understanding JVM policy. That flag is not equivalent to a startup agent.
- Copying `C:\Users\...\mockito-core-...jar` paths into POMs or CI workflows.
- Disabling static/final mocking tests with `-DskipTests`.
- Arbitrarily downgrading CI's JDK while compiling with a different JDK.
- Attaching unknown agents or duplicating multiple agents "for luck".

### 6.3. Agent Errors Are Usually Not Stubbing Errors

If the JVM blocks agent attachment, failure can happen right when creating a Mockito mock, before `when(...)` or `verify(...)` runs. Error messages typically mention:

- Unable to initialize inline Byte Buddy mock maker.
- JVM does not support attach in the current environment.
- Agent JAR not found or unquoted path containing spaces.
- Older Byte Buddy/Mockito unable to support the running JDK.
- Security policy, container runtime, or runner blocking instrumentation.

Never try to fix an instrumentation initialization error with `lenient()`, `any()`, or removing assertions: those operate at a completely different layer.

## 7. Illustrative POM: Pinned Dependencies and Stable Agent Path

The example `pom.xml` below intentionally:

1. Pins Java, JUnit, Mockito, and Maven plugin versions.
2. Uses `maven-dependency-plugin` to copy the **exact-version Mockito JAR** into `target/agents/mockito-core.jar` during `process-test-resources`.
3. Passes that JAR to the **Surefire-forked JVM** via `-javaagent`.
4. Runs JUnit Platform/Jupiter via Surefire without skipping tests.
5. Sets `-Duser.timezone=UTC` and `-Dfile.encoding=UTF-8` to reduce environment drift in the illustration.

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="
           http://maven.apache.org/POM/4.0.0
           https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>demo</groupId>
    <artifactId>reproducible-mockito-tests</artifactId>
    <version>1.0.0</version>

    <properties>
        <maven.compiler.release>21</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <junit.version>5.11.4</junit.version>
        <mockito.version>5.15.2</mockito.version>
        <compiler.version>3.13.0</compiler.version>
        <surefire.version>3.5.2</surefire.version>
        <dependency.plugin.version>3.6.1</dependency.plugin.version>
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
                <artifactId>maven-compiler-plugin</artifactId>
                <version>${compiler.version}</version>
                <configuration>
                    <release>${maven.compiler.release}</release>
                </configuration>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-dependency-plugin</artifactId>
                <version>${dependency.plugin.version}</version>
                <executions>
                    <execution>
                        <id>copy-mockito-agent</id>
                        <phase>process-test-resources</phase>
                        <goals>
                            <goal>copy</goal>
                        </goals>
                        <configuration>
                            <artifactItems>
                                <artifactItem>
                                    <groupId>org.mockito</groupId>
                                    <artifactId>mockito-core</artifactId>
                                    <version>${mockito.version}</version>
                                    <type>jar</type>
                                    <outputDirectory>${project.build.directory}/agents</outputDirectory>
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
                <version>${surefire.version}</version>
                <configuration>
                    <!-- Fork JVM so JVM options/agent take effect. -->
                    <forkCount>1</forkCount>
                    <reuseForks>true</reuseForks>
                    <!-- Quote path because working directories may contain spaces. -->
                    <argLine>
                        -javaagent:"${project.build.directory}/agents/mockito-core.jar"
                        -Dfile.encoding=UTF-8
                        -Duser.timezone=UTC
                    </argLine>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
~~~

**Notes when applying this POM:**

- `process-test-resources` runs before `test` in the standard Maven lifecycle, so the JAR is copied before Surefire launches.
- The POM uses `mockito-junit-jupiter` for `MockitoExtension` and picks the exact same `mockito.version` for the `mockito-core` agent.
- Copying the artifact builds a path relative to the target directory, independent of username or `.m2` cache paths.
- `<forkCount>1</forkCount>` tells Surefire to launch a forked JVM with these options. If a project sets `forkCount=0` or swaps runners, review how JVM arguments are passed.
- `<reuseForks>true</reuseForks>` reuses forks across test classes to reduce overhead; **it does not guarantee test isolation**. Leaking static state must still be fixed.
- If Windows/project paths contain spaces, keep the agent path quoted as shown.
- Depending on JVM vendor and plugins, verify startup Mockito agent support in practice. Never assume one POM works verbatim across every vendor/JDK.

### Signs the Intended Agent Config Took Effect

After building, check **observable outputs**:

~~~text
target/
├── agents/
│   └── mockito-core.jar
└── surefire-reports/
    ├── TEST-demo.ReproducibleMockingCiTest.xml
    └── demo.ReproducibleMockingCiTest.txt
~~~

This illustrates **expected artifact locations**, not a claim that files exist in the current workspace. If `target/agents/mockito-core.jar` is missing, check whether Maven reached `process-test-resources` and whether the copy goal executed.

### A Failure Worth Distinguishing

If running a test file directly in an IDE **passes** yet CI **fails** on a static mock, the cause may be **IDE JVM arguments differing from Surefire's**. Conversely, CI passing via Surefire's `-javaagent` does not guarantee the IDE receives it automatically. Align your run configuration or run via Maven Wrapper when reproducing CI failures.

## 8. Combining Mockito's Java Agent with JaCoCo or Other Agents

A CI pipeline may run **JaCoCo** for coverage. JaCoCo also configures a Java agent on the test JVM, so **keep both configurations intact**, avoiding one plugin overwriting the other's `argLine`.

A common Maven setup:

~~~xml
<properties>
    <!-- Placeholder so late argLine resolves cleanly if JaCoCo does not run. -->
    <argLine></argLine>
</properties>

<build>
    <plugins>
        <plugin>
            <groupId>org.jacoco</groupId>
            <artifactId>jacoco-maven-plugin</artifactId>
            <version>0.8.12</version>
            <executions>
                <execution>
                    <goals>
                        <goal>prepare-agent</goal>
                    </goals>
                </execution>
            </executions>
        </plugin>

        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <version>${surefire.version}</version>
            <configuration>
                <forkCount>1</forkCount>
                <argLine>
                    @{argLine}
                    -javaagent:"${project.build.directory}/agents/mockito-core.jar"
                </argLine>
            </configuration>
        </plugin>
    </plugins>
</build>
~~~

This is an **incremental configuration snippet**, not a complete POM replacing section 7. It assumes `maven-dependency-plugin` from section 7 copies Mockito's JAR and JaCoCo `prepare-agent` populates Maven property `argLine`. Surefire's `@{argLine}` syntax is **late property evaluation**: it reads the property after earlier plugins update it, instead of evaluating upfront.

**Never paste a second Surefire plugin into a POM that already declares Surefire:** **merge** `<argLine>` into the existing Surefire plugin configuration.

### Caution on Ordering, Paths, and Other Agents

- All agents load before tests start; still verify compatibility among JaCoCo, Mockito, and the JDK.
- An older JaCoCo may fail on class bytecode compiled by a newer JDK. Upgrade controllably instead of turning off coverage.
- If Surefire is set not to fork JVMs, agent JVM arguments may not apply as expected.
- If logs show literal `@{argLine}`, verify the Surefire version and that the placeholder property is defined.
- If CI injects observability/security agents, record every `-javaagent` flag, not just Mockito's.

**Never pass `-DskipTests` to "fix" an agent conflict:** that merely stops testing the code.

## 9. CI Configuration: One Single Source of Run Commands

Example GitHub Actions workflow `.github/workflows/ci.yml` for the project in section 7:

~~~yaml
name: Java unit tests

on:
  push:
  pull_request:

permissions:
  contents: read

jobs:
  test:
    runs-on: ubuntu-latest
    timeout-minutes: 20
    steps:
      - name: Checkout source
        uses: actions/checkout@v4

      - name: Set up JDK 21
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"
          cache: maven

      - name: Show toolchain
        run: |
          java -version
          ./mvnw -version

      - name: Run unit tests
        run: ./mvnw -B -ntp clean verify

      - name: Upload Surefire reports on failure
        if: failure()
        uses: actions/upload-artifact@v4
        with:
          name: surefire-reports
          path: "**/target/surefire-reports/**"
          if-no-files-found: warn
~~~

This workflow is a **reference template**, not a file already added to a repository. Projects must commit the Maven Wrapper and matching `pom.xml`, and ensure `mvnw` has executable permissions on Linux runners.

**Reproducibility limits of the example:** `ubuntu-latest` and action tags like `@v4` can drift as runners/actions update over time. `java-version: "21"` picks the JDK 21 line rather than pinning an exact patch build. For strict reproducibility/supply-chain pipelines:

- Choose pinned runner images/versions instead of continuously moving defaults.
- Pin GitHub Actions by **verified commit SHA** rather than major tags alone.
- Control exact JDK patch versions or image digests when bit-level reproducibility is needed.
- Pin the Maven Wrapper distribution and checksum.
- Manage artifact repository sources, avoiding uncontrolled snapshots/ranges.

**Maven caching is not deterministic dependency locking.** `cache: maven` improves speed; reproducible resolution still depends on how artifacts are pinned.

### Windows and Linux Use Different Wrappers, Same Config

| Environment | Command |
| --- | --- |
| Windows PowerShell | `.\mvnw.cmd -B -ntp clean verify` |
| Linux/macOS/Ubuntu runner | `./mvnw -B -ntp clean verify` |
| Run one class on Windows | `.\mvnw.cmd -B -ntp "-Dtest=ReproducibleMockingCiTest" test` |
| Run one class on Linux | `./mvnw -B -ntp "-Dtest=ReproducibleMockingCiTest" test` |

**Cross-OS equivalence is not guaranteed** if tests depend on filesystem case sensitivity, path separators, file locking, locales, or environment variables. Matching JDK and build config is step one; data and side effects must also be environment-independent.

## 10. JUnit Jupiter/Mockito Example to Verify the Pipeline Actually Runs Tests

We build a **real** payment service, isolate the gateway with Mockito, and add targeted tests demonstrating the agent is active: mocking a **final class** and a scoped **static method**.

Scenarios:

- Valid input → calls gateway and returns receipt.
- Missing/invalid input → throws, never contacts gateway.
- Gateway declines → service preserves declined state per illustrative contract.
- Gateway throws → service propagates error.
- Mock final class → confirms inline mocking works.
- Scoped static mocking → confirms scope closes cleanly after test.
- Async test using executor → awaits completion before `verify`; never uses `Thread.sleep`.

### 10.1. Self-Contained Java File

Create `src/test/java/demo/ReproducibleMockingCiTest.java`:

~~~java
package demo;

import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.MockedStatic;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class ReproducibleMockingCiTest {

    record PaymentReceipt(
        String orderId, boolean accepted) {}

    interface PaymentGateway {
        PaymentReceipt charge(
            String orderId, long amountCents);
    }

    static final class PaymentService {
        private final PaymentGateway gateway;

        PaymentService(PaymentGateway gateway) {
            this.gateway = gateway;
        }

        PaymentReceipt pay(
                String orderId, long amountCents) {
            if (orderId == null || orderId.isBlank()
                    || amountCents <= 0L) {
                throw new IllegalArgumentException(
                    "Invalid payment");
            }
            return gateway.charge(orderId, amountCents);
        }
    }

    // Final class: suitable as an inline mocking "smoke test".
    static final class FinalClient {
        String fetchStatus() {
            return "REAL";
        }
    }

    static final class LegacyClock {
        static String todayUtc() {
            return "REAL-DATE";
        }
    }

    @Mock
    PaymentGateway gateway;

    PaymentService service;

    @BeforeEach
    void setUp() {
        // Every test gets fresh mocks via MockitoExtension.
        // Instantiate only the real service; no shared stubbing.
        service = new PaymentService(gateway);
    }

    @Test
    void pay_whenInputIsValid_returnsGatewayReceipt() {
        PaymentReceipt expected =
            new PaymentReceipt("ORD-1", true);
        when(gateway.charge("ORD-1", 150_000L))
            .thenReturn(expected);

        PaymentReceipt actual =
            service.pay("ORD-1", 150_000L);

        assertEquals(expected, actual);
        verify(gateway).charge("ORD-1", 150_000L);
    }

    @Test
    void pay_whenOrderIdIsBlank_throwsWithoutCallingGateway() {
        assertThrows(
            IllegalArgumentException.class,
            () -> service.pay(" ", 150_000L));
        verifyNoInteractions(gateway);
    }

    @Test
    void pay_whenGatewayDeclines_returnsDeclinedReceipt() {
        when(gateway.charge("ORD-2", 50_000L))
            .thenReturn(new PaymentReceipt("ORD-2", false));

        assertEquals(
            new PaymentReceipt("ORD-2", false),
            service.pay("ORD-2", 50_000L));
        verify(gateway).charge("ORD-2", 50_000L);
    }

    @Test
    void pay_whenGatewayThrows_propagatesFailure() {
        IllegalStateException failure =
            new IllegalStateException("offline");
        when(gateway.charge("ORD-3", 80_000L))
            .thenThrow(failure);

        IllegalStateException actual = assertThrows(
            IllegalStateException.class,
            () -> service.pay("ORD-3", 80_000L));

        assertSame(failure, actual);
        verify(gateway).charge("ORD-3", 80_000L);
    }

    @Test
    void finalClient_whenMocked_returnsStubbedValue() {
        FinalClient client = mock(FinalClient.class);
        when(client.fetchStatus()).thenReturn("STUB");

        assertEquals("STUB", client.fetchStatus());
        verify(client).fetchStatus();
    }

    @Test
    void staticMock_whenScopeCloses_restoresRealMethod() {
        try (MockedStatic<LegacyClock> clock =
                 mockStatic(LegacyClock.class)) {
            clock.when(LegacyClock::todayUtc)
                .thenReturn("2031-03-04");

            assertEquals(
                "2031-03-04",
                LegacyClock.todayUtc());
            clock.verify(LegacyClock::todayUtc);
        }

        // Static mock no longer applies outside scope.
        assertEquals("REAL-DATE", LegacyClock.todayUtc());
    }

    @Test
    void payAsync_whenGatewayCompletes_returnsBeforeVerification()
            throws Exception {
        ExecutorService executor =
            Executors.newSingleThreadExecutor();
        CountDownLatch enteredGateway = new CountDownLatch(1);
        CompletableFuture<PaymentReceipt> pending =
            new CompletableFuture<>();

        try {
            when(gateway.charge("ORD-4", 100_000L))
                .thenAnswer(invocation -> {
                    enteredGateway.countDown();
                    return pending.join();
                });

            CompletableFuture<PaymentReceipt> result =
                CompletableFuture.supplyAsync(
                    () -> service.pay("ORD-4", 100_000L),
                    executor);

            assertTrue(enteredGateway.await(
                5, TimeUnit.SECONDS));
            assertFalse(result.isDone());

            PaymentReceipt expected =
                new PaymentReceipt("ORD-4", true);
            assertTrue(pending.complete(expected));

            assertEquals(
                expected,
                result.get(5, TimeUnit.SECONDS));
            verify(gateway).charge("ORD-4", 100_000L);
        } finally {
            // Unblock worker even if an earlier assertion fails.
            pending.completeExceptionally(
                new IllegalStateException("Test cleanup"));
            executor.shutdownNow();
            assertTrue(
                executor.awaitTermination(
                    5, TimeUnit.SECONDS));
        }
    }
}
~~~

The file contains **seven tests**. With JDK 21 and the POM in section 7, they test:

1. Real `PaymentService` logic with a `@Mock` dependency.
2. Per-test initialization via `MockitoExtension`.
3. Inline mocking via a final class and static method.
4. Properly closed scoped mocking.
5. Explicit async synchronization before verification and executor cleanup.

When using a compatible JUnit Platform / Surefire setup:

~~~bash
./mvnw -B -ntp -Dtest=ReproducibleMockingCiTest test
~~~

**Expected outcome:** `7 tests, 0 failures, 0 errors`. This is an expectation derived from the illustrative code and configuration, **not a Maven run executed inside the workspace**.

**Note on the async example:** the test intentionally waits for the worker to enter `gateway.charge`, confirms the pipeline is still pending, completes `pending`, and only then awaits the result and calls `verify`. The latch is not used as proof the task finished; `result.get(timeout)` is what confirms completion. `finally` proactively completes the future if needed and shuts down the executor even when assertions fail.

## 11. Detecting Skipped Tests in CI

An exit code of 0 from `mvn test` is not enough if Surefire is configured not to discover test classes or the project has skip flags enabled.

### Class Naming and JUnit Platform

Maven Surefire has default test-discovery patterns, typically recognizing `*Test.java`, `Test*.java`, or `*Tests.java`. `ReproducibleMockingCiTest` matches the `Test` suffix.

JUnit Jupiter requires `org.junit.jupiter.api.Test` and the JUnit Platform engine on the classpath. The `junit-jupiter` dependency in the sample configuration pulls in related components at the chosen version.

Code like this may compile yet fail to be picked up by the test runner as the author intended if runner/config does not match:

~~~java
import org.junit.jupiter.api.Test;

class HiddenScenario {
    @Test
    void shouldRun() {}
}
~~~

If the class does not follow default naming patterns and lacks custom includes, Surefire may skip it. Do not look only at the exit code; inspect:

~~~text
Tests run: 7, Failures: 0, Errors: 0, Skipped: 0
~~~

This is an **illustration of expected reporting** for the class in section 10. Real projects have more test classes, so total counts will differ.

### Configurations That Can Prevent Tests from Running

| Setting | Meaning to Check |
| --- | --- |
| `-DskipTests` | Skips running tests while usually still compiling test sources. |
| `-Dmaven.test.skip=true` | Can skip both compiling and running tests. |
| `<skipTests>true</skipTests>` | Surefire/Failsafe skips tests depending on config placement. |
| `<excludes>...` | Certain test classes excluded from discovery. |
| `-Dtest=...` | Runs only a filtered subset; does not represent the whole suite. |
| `<failIfNoTests>...` | Controls whether finding no tests fails the build; check exact config and version. |

If the project uses **Failsafe** for integration tests, distinguish `test`/`verify`, `*IT` or `IT*` naming, and which phase the plugin runs in. A pipeline running only `test` may not execute later-phase integration tests.

**Verify both exit code and executed test count**, not just "BUILD SUCCESS".

## 12. CI Failure Causes Not Directly Tied to the Agent

### 12.1. Mocks, Spies, and Fakes with Shared State

~~~java
// Never share a mutable mock across independent tests:
static final PaymentGateway SHARED_GATEWAY =
    mock(PaymentGateway.class);
~~~

Test A can stub/reset the shared mock; Test B mistakenly verifies history from A. Under JUnit Jupiter parallel execution, two tests can mutate stubbing or history concurrently.

**More stable style:** use `@ExtendWith(MockitoExtension.class)` and fresh mocks per test; construct only the real service in `@BeforeEach`. For `Map`-backed fakes, instantiate a fresh fake per test rather than a `static` singleton.

### 12.2. Unclosed Static/Constructor Mocking Scopes

~~~java
try (MockedStatic<LegacyClock> clock =
         mockStatic(LegacyClock.class)) {
    // Stubbing, Act, Assert, verify.
}
~~~

Static/constructor mocking scopes must close within the proper lifecycle and are thread-bounded in common mechanisms. A test passing alone might simply benefit from a clean thread; failing in the full suite happens when an earlier scope on that same thread stayed open.

Never use `reset` to fix a scope leak; close the resource via `try-with-resources`.

### 12.3. Unfinished Async Work

~~~java
// Anti-pattern: verify may run before the worker:
service.payAsync(orderId);
verify(gateway).charge(orderId, amountCents);
~~~

If a service exposes an async API, await the future **spanning all side effects under verification** or an appropriate completion signal. `Thread.sleep(100)` never guarantees the worker reached the desired step and produces flaky tests under heavy CI load.

### 12.4. Time Zone, Locale, and `Clock`

CI may default to UTC while a laptop runs another timezone. Even with `-Duser.timezone=UTC` in the POM, code should not depend on wall-clock time when tests need deterministic outcomes.

~~~java
Clock fixed = Clock.fixed(
    Instant.parse("2031-03-04T08:15:00Z"),
    ZoneOffset.UTC);

LocalDate date = LocalDate.now(fixed);
assertEquals(
    LocalDate.of(2031, 3, 4), date);
~~~

This condensed snippet requires `java.time` imports. For domains formatting currency/dates, inject `Locale` and `ZoneId` instead of reading process defaults when machine-independent behavior is required.

### 12.5. External Resources and Forks

Two JVM forks can hit the same database, message broker, or filesystem. Even with isolated unit mocks, another integration test can leave rows or files behind and break the suite. Use `@TempDir`, distinct keys/data, proper transaction/cleanup, and clear container/resource lifecycles.

**Real transaction rollbacks cannot be proven with a Mockito repository mock.** Unit tests verify orchestration across mocks, while real transactions, persistence, and infrastructure require integration tests against their contracts.

## 13. Diagnostic Matrix: From Error Message to Configuration Layer

| CI Symptom | First Check | What Not to Do Immediately |
| --- | --- | --- |
| "Could not initialize inline Byte Buddy mock maker" | JDK, Mockito/Byte Buddy versions, startup agent, instrumentation capability. | Add `lenient()`, delete static tests. |
| Dynamic agent loading warning on JDK 21+ | Does test JVM have `-javaagent`? Is Mockito self-attaching? | Ignore forever or hide warning with unrelated flags. |
| "Error opening zip file" on `-javaagent` | Does JAR exist, is path quoted, is artifact valid? | Copy personal `.m2` path into POM. |
| "Unrecognized option: -javaagent..." | `argLine` syntax, quotes, escapes, and actual JVM. | Remove agent and let suite pass falsely. |
| "No tests were executed" | Surefire version, class names, JUnit Platform, skips/includes. | Treat green build as sufficient. |
| Tests run in IDE yet Maven skips them | `@Test` import and test provider, class pattern, project profile. | Run only via IDE in workflow. |
| `UnnecessaryStubbingException` in suite | Shared stubs in `@BeforeEach`, branch skipped them, strictness. | Enable class-wide lenient. |
| Intermittent `WantedButNotInvoked` | Verified too early, wrong mock instance, task unfinished. | Bump `timeout(...)` arbitrarily. |
| `NotAMockException` / `NullInsteadOfMockException` | Verified wrong object, `@Mock` uninitialized by extension/openMocks. | Change matchers. |
| JaCoCo report vanishes after adding Mockito agent | JaCoCo `argLine` overwritten, plugin order, and late evaluation. | Disable coverage. |
| Fails only when parallel enabled | Shared `static`/singleton/fake state, external resources, races. | Disable parallelism forever without checking cause. |
| Fails depending on date/timezone | Real `Clock`, default zone/locale, environment. | Relax assertion to "around today". |
| CI artifacts differ from laptop | Wrapper/JDK patch, Maven mirrors, transitive graph, cache. | Wipe cache blindly without comparing dependency tree. |

**Note:** exception wording shifts across versions and sometimes nests inside stack traces. Identify the **first component throwing**: JVM, Maven, Surefire, Mockito initialization, or business assertion.

## 14. Evidence-Based Process for Reproducing and Fixing CI Failures

### Step 1: Capture Exact Configuration

Record commit, workflow revision, JDK/Maven runtime, runner, command, and relevant dependencies and plugins.

~~~bash
java -version
./mvnw -version
./mvnw -B -ntp dependency:tree
~~~

Never put tokens or credentials into logs. If debugging Maven repositories, mask internal URLs and secrets per project policy.

### Step 2: Compare Local and CI Commands

If CI runs `./mvnw -B -ntp clean verify`, run that exact command locally or inside a container/VM with the matching JDK. Never compare CI commands against running a single method in an IDE and assume the two environments are equivalent.

### Step 3: Separate Build Config from Test Logic

Try one basic JUnit class, then an interface-mock class, then final/static and async tests. If final/static fails immediately inside `mock(...)` or `mockStatic(...)`, focus on agents/instrumentation. If mocks instantiate normally yet assertions fail, inspect fixtures and business logic.

This is a **root-cause narrowing technique**, not advice to delete/edit unrelated production tests.

### Step 4: Verify Agent JAR and Surefire Fork

Check:

1. Was `target/agents/mockito-core.jar` copied from the right version?
2. Did the artifact copy phase run before Surefire?
3. Did Surefire fork a JVM and receive `argLine`?
4. Did JaCoCo or another plugin overwrite `argLine`?
5. Does the forked JVM match the JDK Maven reports?

If the agent JAR has the wrong version or missing path, fix build config—not stubbing.

### Step 5: Reproduce Failure by Scope

~~~bash
# Run one test class.
./mvnw -B -ntp -Dtest=ReproducibleMockingCiTest test

# Run full tests in the build lifecycle.
./mvnw -B -ntp clean verify
~~~

If a test passes alone yet fails in the suite, suspect shared state, resource scopes, and async timing. If it fails only in CI, also inspect forks/runners/JDK, locales, caches, filesystems, and dependency resolution.

### Step 6: Fix One Cause Group and Regress-Test

Fix at the right layer:

- **Agent:** align agent path/version and Surefire `argLine`.
- **Dependencies:** pin and align versions, remove bad overrides.
- **Fixtures:** create mocks/spies/fakes per test.
- **Async:** await completion, clean up thread pools and resources.
- **Environment:** inject `Clock`/Locale/config and isolate data.

After fixing, compare **test counts, error types, runtimes, and dependency graphs** between local and CI. Never run once and assume a race vanished permanently.

## 15. Safe Upgrade Strategy for JDK, Mockito, and CI

An older project may use a Mockito version predating default inline mock makers, a standalone `mockito-inline` artifact, or PowerMock/JUnit 4. When upgrading to newer versions, avoid swapping everything at once without failure isolation.

A sensible sequence:

1. **Record baseline:** on one commit, capture JDK/Maven info, test counts, suite failures, runtimes, and test reports.
2. **Pin JDK and Maven Wrapper** first to reduce environmental drift.
3. **Align dependency versions** for JUnit Jupiter/Platform, Mockito, and plugins; inspect the dependency tree.
4. **Add startup agent config** if the project uses inline instrumentation and the environment requires it.
5. **Check JaCoCo/coverage instrumentation** if another agent is active.
6. **Re-verify static/final/constructor mocking tests** and close scopes.
7. **Run individual tests + full suite**, especially async or Spring context tests.
8. **Review changes with evidence:** preserve failure logs, compare test counts and dependency graphs.

### Do Not Add `mockito-inline` Out of Habit

With Mockito 5 using inline by default, **there is no default need to add a separate `mockito-inline` dependency** just to mock final/static types. Pulling in an older artifact with a mismatched version can tangle the dependency graph.

If a project deliberately selects another mock maker or faces platform restrictions, treat that as an **explicit compatibility decision**; evaluate static/final tests against the actual active mock maker.

### Do Not Treat Startup Agents as a Guarantee for Arbitrary Legacy Bytecode

JVM instrumentation has limits tied to runtimes, environments, and Byte Buddy/Mockito versions. Even a syntactically valid plugin or agent configuration can clash with a specific class, module policy, or third-party tool. When upgrading JDKs, **run static/final smoke tests early** to catch issues before the whole suite is impacted.

## 16. Mistakes to Avoid

| Mistake | Harm | Better Approach |
| --- | --- | --- |
| Running `mvn test` with arbitrary `PATH` Maven | Local and CI run different plugins/tools. | Use the pinned Maven Wrapper. |
| Recording only JDK "21" without vendor/patch | JVM patch/policy quirks become hard to reproduce. | Record distribution and patch; pin when strict. |
| Treating dependency cache as a lockfile | Version ranges/snapshots still drift. | Pin direct versions and manage transitive graphs. |
| Leaving Surefire version unpinned | JUnit Jupiter may fail discovery. | Manage plugin versions explicitly. |
| Passing `-DskipTests` for a green build | Behavior goes untested. | Run tests and check real counts. |
| Copying agent JAR paths from a laptop | CI lacks those paths. | Copy artifact into `target/agents` via plugin. |
| Using an agent JAR version differing from Mockito | Incompatibility errors. | Match the exact `mockito.version`. |
| Letting Mockito self-attach everywhere unassessed | Warnings/JVM errors on newer CI. | Startup `-javaagent` where required. |
| Overwriting `argLine` when adding JaCoCo | Drops one of the Java agents. | Merge JVM args with late evaluation. |
| Mocking static without closing scope | Affects other tests on the same thread. | `try-with-resources`. |
| Sharing `static` Mockito mocks across tests | Leaks history/stubbing, especially in parallel. | `MockitoExtension` and per-test fixtures. |
| Adding `Thread.sleep` for flaky CI async tests | Race remains and suite slows down. | Synchronize at completion via futures/latches. |
| Forcing global test ordering | Masks shared state and business bugs. | Independent tests, resource cleanup. |
| Treating `BUILD SUCCESS` as proof all tests ran | Could be 0 tests or skipped. | Check Surefire reports and test counts. |
| Upgrading JDK, Mockito, JaCoCo, Surefire together without baseline | Hard to isolate failures. | Upgrade by group and verify smoke/suite per step. |

## 17. Practice Exercises and Checklist

### Practice Exercises

1. **Capture toolchain:** use Maven Wrapper to print `java -version` and `mvnw -version`, recording JDK vendor and Maven version. Check whether `JAVA_HOME` matches Maven's JDK.
2. **Pin dependencies:** take a trial POM using version ranges and replace them with concrete versions. Explain whether Maven's cache still controls dependency versions.
3. **Read dependency graph:** run `dependency:tree`, locate Mockito, Byte Buddy, and JUnit Platform. Check for overrides or project-policy incompatibilities.
4. **Produce agent JAR:** configure `maven-dependency-plugin` to copy `mockito-core` at `mockito.version` into `target/agents/mockito-core.jar`. Verify the file appears after `process-test-resources`.
5. **Configure Surefire:** add `-javaagent` to `argLine`, quoting paths with spaces; check whether the test JVM forks as configured.
6. **Mockito smoke tests:** run `finalClient_whenMocked_returnsStubbedValue` and `staticMock_whenScopeCloses_restoresRealMethod` to detect inline instrumentation issues.
7. **JaCoCo:** assuming `prepare-agent` sets `argLine`, configure `@{argLine}` alongside Mockito's Java agent instead of overwriting it.
8. **JUnit discovery:** rename a test class to break default patterns and observe Surefire's report; configure intentional includes or restore `*Test`.
9. **Skip flags:** compare `-DskipTests` against a normal test run. Why is exit code 0 insufficient proof that tests ran?
10. **Independent fixtures:** rewrite a test sharing a `static` mock into per-test `@Mock` with `MockitoExtension`. Check for unused strict stubbing in `@BeforeEach`.
11. **Async:** make a gateway `Answer` await a `CompletableFuture`, complete it explicitly, and await `result.get(timeout)` before `verify`—no `sleep`.
12. **Environment:** write a test depending on `LocalDate.now()` and refactor it to inject `Clock.fixed(...)`. Compare reproducibility across machines in different timezones.
13. **CI workflow:** from the sample YAML in section 9, identify which items are **pinned** and which remain "moving" such as `ubuntu-latest`, action tags, and JDK patches.
14. **Layered diagnosis:** distinguish failures in Maven dependency resolution, Surefire discovery, Mockito agent initialization, and business assertions. For each, note where to gather evidence.
15. **Regression:** after fixing agent config, run an interface-mock test, a final/static-mock test, and the full suite; compare test counts and Surefire reports before/after.

### Pre-Merge Checklist for CI Changes

- Are **source commit** and test-run commands explicitly recorded?
- Do local and CI **JDK vendors/versions** align with project policy?
- Is the **Maven Wrapper** used with a pinned distribution and appropriate integrity verification?
- Do key dependencies like JUnit/Mockito/Byte Buddy resolve to a **consistent version set**?
- Are compiler, Surefire, dependency plugin, and JaCoCo versions managed?
- Do tests using the inline mock maker receive a **startup Java agent** as required by the environment?
- Is `mockito-core.jar` as an agent at the **exact matching version** and created before Surefire runs?
- Does `argLine` preserve other agents such as JaCoCo?
- Does Surefire execute the **expected test count** and generate reports?
- Do mocks, spies, fakes, and scoped static/construction mocks have independent lifecycles?
- Do async tests await completion and clean up executors properly?
- Are there unintended dependencies on wall-clock time, locales, static state, files, ports, DBs, or message brokers?
- Can the pipeline be reproduced with the **same Maven Wrapper command** locally or in a matching container?
- Is root cause documented rather than turning off strictness, deleting tests, or adding sleep?

**Completion criterion:** the learner can configure a JUnit 5 / Mockito test suite with explicit JDK/Maven/dependency/plugin versions; explain why inline mocking needs instrumentation; generate the exact Mockito agent JAR and pass it via Surefire `-javaagent`; run and inspect CI test reports; and diagnose environment-independent bugs such as shared state, timezones, and async timing.

**Takeaway:** Reproducible tests require more than valid Mockito stubbing—they require **the same code, same toolchain, same dependency graph, same test JVM launch config, and isolated fixtures**. Pin variable factors, use the Maven Wrapper and explicit Java agent config where needed, verify actual executed test counts, and diagnose issues at the right layer instead of masking them with `lenient()`, `Thread.sleep(...)`, or `-DskipTests`.
