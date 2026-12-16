# Managing Version Compatibility Across Java, Mockito, JUnit, and Spring

## 1. The real-world problem: valid tests that fail to run in the environment

When writing Java unit tests, failures do not always live inside assertions, stubbing, or `verify`. The exact same test using Mockito and JUnit may pass on a developer's machine yet fail on CI because the JDK, test engine, Mockito, or Spring versions are incompatible. Conversely, upgrading `spring-boot-starter-test` once can change multiple transitive libraries without a single line of test code being modified.

Within the **Tools and Environment** chapter of the **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING** module, this lesson helps you select and maintain a compatible version matrix so you can reliably practice test doubles, stubbing, argument matchers, `verify`, and `ArgumentCaptor`. The goal is knowing how to **read minimum requirements, use a single version-management source, inspect actual resolved versions, and diagnose errors**, instead of guessing or bumping dependencies one by one until the build turns green.

After this lesson, you will be able to:

- Explain the relationship between the JDK running builds/tests, Java compile level, JUnit Platform/Jupiter, Mockito, Spring Framework, and Spring Boot.
- Choose a viable combination for a plain Java or Spring Boot project and recognize when upgrading the JDK is a prerequisite.
- Let the Spring Boot BOM or JUnit BOM keep library versions consistent; minimize manual version pinning.
- Inspect the dependency tree, test runtime classpath, and Maven/Gradle Wrapper configuration.
- Handle errors such as `UnsupportedClassVersionError`, `NoSuchMethodError`, zero tests discovered, or mock maker initialization failures.
- Distinguish Mockito in plain Java unit tests from replacing Spring beans with `@MockitoBean` in context tests.

> **Scope:** the version milestones below reflect conditions cross-checked against official documentation in December 2026. They illustrate how to make version choices, not an exhaustive list of every tested version pair. When setting up a project, always check the documentation for the **exact branch and patch version** you are using.

## 2. Multiple layers of versions must be compatible

A test runs through a chain of tools:

~~~text
JDK running Maven/Gradle/IDE/CI
    |
    v
Maven or Gradle + compiler plugin + test runner plugin
    |
    v
Compiled test classes -- JUnit Platform (launcher/engine)
    |                           |
    |                           v
    |                       JUnit Jupiter
    |                           |
    v                           v
Mockito core / MockitoExtension -- transitive dependencies
    |
    v
Class under test / real collaborators, fakes, stubs, mocks
    |
    +--> If using a Spring context: Spring Framework / Spring Boot
~~~

Each layer has a specific responsibility:

| Component | What does it determine? | What to check |
| --- | --- | --- |
| **JDK running tests** | The JVM that loads classes and executes libraries | `java -version` locally and on CI; the JDK actually used by the build tool |
| **Java source/target/release** | Syntax and output bytecode level | `maven.compiler.release` or Gradle Java toolchain |
| **Maven/Gradle and test plugin** | Compiling, discovering, and running tests | Wrapper, Surefire/Failsafe, `useJUnitPlatform()` |
| **JUnit Platform** | Mechanism for discovering/launching test engines | Compatible launcher present on the test runtime classpath |
| **JUnit Jupiter** | `@Test`, assertions, extensions, and the Jupiter engine | JUnit module versions are synchronized |
| **Mockito** | Mock/spy creation, stubbing, verification | Minimum Java version, bytecode/agent compatibility, `mockito-junit-jupiter` when using the extension |
| **Spring Framework/Boot** | Context, bean injection, and dependency management | Spring branch supporting the JDK, BOM, and managed test libraries |

**Distinguishing the compile JDK from the execution JDK:** depending on configuration, compiling with `--release 17` does not automatically guarantee tests run on JDK 17. If Maven/Gradle, the IDE, or CI uses a different JVM, errors still occur. Check both the Java version **of the build tool** and the configured toolchain/test launcher.

**Distinguishing Spring Framework from Spring Boot:** Spring Framework provides the application core and Spring Test support; Spring Boot provides dependency version management, starters, and integration testing utilities. A plain Spring Framework application does not automatically include the BOM and test configuration provided by Spring Boot.

## 3. Baseline compatibility milestones to know

Based on each project's official documentation, you can use the table below as a starting point:

| Technology line | Minimum Java required | Implications when choosing |
| --- | ---: | --- |
| **JUnit 5.x** | Java 8 | Suits many legacy projects on Java 8/11; JUnit Platform belongs to the 1.x line |
| **JUnit 6.x** | Java 17 | Cannot be used to run tests on Java 8/11; Platform/Jupiter share the 6.x version line |
| **Mockito 4.x** | Java 8 | An option for projects constrained to Java 8; now an older line |
| **Mockito 5.x** | Java 11 | Runs on Java 11+, uses the inline mock maker by default |
| **Spring Boot 3.5.x** | Java 17 | Uses Spring Framework 6.2.x; test dependencies are managed by the Boot 3.5 BOM |
| **Spring Boot 4.2.x** | Java 17 | Uses Spring Framework 7.1.x; review integrations compatible with the 4.2 branch |

Verification sources: [Mockito README](https://github.com/mockito/mockito/blob/main/README.md), [JUnit 5 User Guide](https://docs.junit.org/5.13.2/user-guide/index.html), [JUnit 6 release notes](https://docs.junit.org/6.0.0/release-notes.html), [Spring Boot 3.5 requirements](https://docs.spring.io/spring-boot/3.5/system-requirements.html), [Spring Boot 4 requirements](https://docs.spring.io/spring-boot/system-requirements.html).

Watch out for several common misconceptions:

- **Minimum Java does not mean every newer Java version automatically works with every library patch.** Newer JDKs sometimes require a newer Byte Buddy/Mockito release to support newer class-file versions; verify the actual resolved versions in the dependency tree.
- **JUnit 5 and JUnit 6 share familiar API names** like `org.junit.jupiter.api.Test`, yet still differ in minimum Java requirements and Platform changes. Do not upgrade `junit-jupiter-api` alone while leaving behind the engine/launcher.
- **Mockito 5 requires Java 11**, while Spring Boot 3.x/4.x requires Java 17, so modern Boot projects are constrained first by Boot's requirement.
- **JUnit 6 is not mandatory just because the JDK is 17 or 21.** If an application currently uses a stable BOM-managed JUnit 5 combination, you can keep it until there is a planned upgrade.
- **Spring Boot is not synonymous with Spring Framework:** stay on the Framework branch selected by your Boot version; do not force Framework onto a newer branch just to "keep up with the latest release."

### Three decision scenarios

**Java 8 project:** Can use JUnit 5 and a Mockito line that still supports Java 8, such as Mockito 4. Do not use Mockito 5 or JUnit 6. Spring Boot 3.5/4.2 also do not fit this Java level.

**Plain Java 11 project:** Can use Mockito 5 with JUnit 5. Do not use JUnit 6 if the test execution JDK is still 11. To move to Spring Boot 3.x/4.x, you must upgrade the minimum runtime to Java 17.

**Java 17/21/25 project with Spring Boot:** Pick an appropriate Boot branch and let Boot manage JUnit/Mockito first. Then check the Java runtime and toolchain, external starters, and build plugins. For instance, Spring Boot 4.2 documentation lists Java 17 minimum and supports Gradle 8.14+ from the 8.x line or Gradle 9.x; other Boot branches have their own build plugin requirements.

## 4. Version management rule: have a single source of truth

A **BOM (Bill of Materials)** is a set of rules managing the versions of related dependencies. When the same BOM governs JUnit modules, they are not pulled onto random patches by transitive dependencies.

Distinguish two contexts:

| Context | Preferred version source | How to declare test dependencies |
| --- | --- | --- |
| **Spring Boot** project | Spring Boot parent/BOM matching the Boot version | Usually only `spring-boot-starter-test` in test scope is needed |
| **Plain Java** project | JUnit BOM for JUnit modules; declare the same Mockito version for both required Mockito artifacts | `junit-jupiter`, `junit-platform-launcher`, `mockito-core`/`mockito-junit-jupiter` |

With Spring Boot, `spring-boot-starter-test` provides JUnit Jupiter, Mockito, and many common testing tools. Avoid adding a separate version of `junit-jupiter-api` or `mockito-core` just because an online example does so, unless you have a concrete reason to override versions already tested and managed by Boot.

**A critical rule:** the version written in `pom.xml`/`build.gradle` **is not guaranteed to be the version actually loaded at test runtime**. Maven and Gradle also apply dependency management rules, constraints, conflict resolution, and transitive dependencies. Always inspect the actual dependency tree after configuration.

## 5. Maven example: Spring Boot project using the test starter

The example below illustrates a Maven configuration for **Spring Boot 4.2.0 + Java 17**. In real applications, use the Boot version chosen by your project and aligned with its support policy; this snippet does not mandate every project to upgrade to 4.2.0.

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>4.2.0</version>
        <relativePath/>
    </parent>

    <groupId>example</groupId>
    <artifactId>mocking-training</artifactId>
    <version>1.0.0-SNAPSHOT</version>

    <properties>
        <java.version>17</java.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter</artifactId>
        </dependency>

        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-test</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>
~~~

Points to observe:

1. **The Boot parent** configures version management and plugin settings tailored to the chosen Boot line.
2. `java.version` describes the project's Java target; the machine running Maven/CI must still use a compatible JDK.
3. `spring-boot-starter-test` has `test` scope, avoiding pulling test tools into the application's runtime dependencies.
4. **Do not manually specify JUnit/Mockito version numbers** in those two dependencies. The Spring Boot BOM resolves them.
5. If the application uses **Spring Boot 3.5.x**, apply the same principle using the 3.5.x parent/BOM; do not mix a Boot 3 parent with Boot 4 core modules.

Documentation listing Boot's test libraries: [Spring Boot 4.2 test scope dependencies](https://docs.spring.io/spring-boot/4.2/reference/testing/test-scope-dependencies.html) and [Spring Boot 3.5 testing](https://docs.spring.io/spring-boot/3.5/reference/testing/index.html).

**Be careful with BOMs in multi-module projects:** if submodules do not inherit the same parent/BOM or some modules override versions locally, each module can end up running with a different classpath. Inspect `effective-pom` and the dependency tree on the **exact failing module**, not only at the root.

## 6. Gradle example: plain Java project with the JUnit BOM

For projects not using Spring Boot, we can manage a cohesive version set ourselves. The following `build.gradle.kts` (Gradle Kotlin DSL) example uses **Java 17, JUnit 6.1.3, and Mockito 5.25.0**, all of which are released versions:

~~~kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

dependencies {
    testImplementation(platform("org.junit:junit-bom:6.1.3"))

    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")

    testImplementation("org.mockito:mockito-core:5.25.0")
    testImplementation("org.mockito:mockito-junit-jupiter:5.25.0")
}

tasks.test {
    useJUnitPlatform()
}
~~~

In this example:

- `platform("org.junit:junit-bom:6.1.3")` synchronizes JUnit artifact versions; you do not repeat `:6.1.3` on `junit-jupiter` and `junit-platform-launcher`.
- `mockito-core` provides the mock/stub/verify API; `mockito-junit-jupiter` provides `MockitoExtension` for JUnit Jupiter.
- Both Mockito dependencies are declared at the **same version**, avoiding a situation where a newer artifact expects an API missing from the other.
- `testRuntimeOnly("org.junit.platform:junit-platform-launcher")` supplies the launcher when Gradle runs tests under this configuration.
- `useJUnitPlatform()` tells Gradle to execute tests on the JUnit Platform.
- The Java 17 toolchain directs which JDK compiles and runs Java tests; you must still ensure your Gradle version is compatible with the environment.

If using **Java 11**, switch back to **JUnit 5** and an appropriate BOM, while Mockito 5 can still be used. If the application uses Spring Boot, **do not simultaneously apply** this arbitrary JUnit BOM on top of a Boot BOM without evaluating compatibility.

In plain Java Maven, the equivalent idea is importing `org.junit:junit-bom` inside `dependencyManagement`, declaring test dependencies without repeating JUnit versions, picking one consistent Mockito version, and using a compatible Maven Surefire version. For JUnit 6, JUnit documentation requires Maven Surefire/Failsafe at least 3.0.0. See [JUnit build support](https://docs.junit.org/6.1.1/running-tests/build-support) and [Gradle test support](https://docs.gradle.org/current/userguide/java_testing.html).

## 7. Mockito and JUnit unit test example without a Spring context

To understand version boundaries, start with a plain Java test. With the test dependency setup above, Mockito can integrate with JUnit Jupiter via `@ExtendWith(MockitoExtension.class)`.

Suppose a booking fee service uses a payment gateway:

~~~java
package example.booking;

interface PaymentGateway {
    boolean charge(String bookingId, long amountCents);
}

final class BookingService {
    private final PaymentGateway gateway;

    BookingService(PaymentGateway gateway) {
        this.gateway = gateway;
    }

    String confirm(String bookingId, long amountCents) {
        return gateway.charge(bookingId, amountCents)
            ? "CONFIRMED"
            : "DECLINED";
    }
}
~~~

JUnit Jupiter test with Mockito:

~~~java
package example.booking;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class BookingServiceTest {
    @Mock
    PaymentGateway gateway;

    @Test
    void confirmsWhenGatewayApproves() {
        when(gateway.charge("B-1", 5_000L)).thenReturn(true);
        var service = new BookingService(gateway);

        String status = service.confirm("B-1", 5_000L);

        assertEquals("CONFIRMED", status);
        verify(gateway).charge("B-1", 5_000L);
    }
}
~~~

This test only needs JUnit Jupiter and Mockito, **not** `@SpringBootTest`. For unit testing with isolated dependencies, directly instantiating the object under test via its constructor is faster and easier to control than booting an entire `ApplicationContext`.

In the example, `when(...).thenReturn(true)` stubs the response, `assertEquals` checks the result, and `verify` verifies the charge call. Only keep the verification if the charge interaction is an essential part of the contract, such as sending a request with the exact amount. Do not verify every getter or internal helper just because the test uses Mockito.

### When the application uses Spring: the difference is test scope

Two types of tests must be kept separate:

| Test target | How objects are constructed | Mocking mechanism |
| --- | --- | --- |
| Logic of `BookingService` | `new BookingService(mockGateway)` | `@Mock` + `MockitoExtension` or `Mockito.mock` |
| Wiring/configuration/integration inside a Spring context | `@SpringBootTest` or an appropriate Spring Test context | `@MockitoBean` to replace a bean in the context when needed |

Illustrative Spring test example, **assuming** `BookingService` is registered as a Spring bean in the application and `PaymentGateway` is a bean dependency of the service:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@SpringBootTest
class BookingServiceSpringTest {
    @Autowired
    BookingService bookingService;

    @MockitoBean
    PaymentGateway gateway;

    @Test
    void confirmsUsingTheSpringWiring() {
        when(gateway.charge("B-2", 5_000L)).thenReturn(true);

        assertEquals(
            "CONFIRMED",
            bookingService.confirm("B-2", 5_000L)
        );
    }
}
~~~

`@MockitoBean` replaces or creates the corresponding bean inside the test `ApplicationContext`. It differs from plain Mockito's `@Mock`: `@Mock` only creates a mock on the test instance and **does not automatically replace beans already injected into Spring services**.

In **Spring Boot 3.4/3.5**, Boot's `@MockBean` was deprecated, scheduled for removal in Boot 4, and replaced by `@MockitoBean` from Spring Framework Test (Framework 6.2+). When upgrading to Boot 4, re-check imports and migrate away from `org.springframework.boot.test.mock.mockito.MockBean`. See [Spring Framework: @MockitoBean](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-mockitobean.html) and [Spring Boot 3.5 @MockBean API](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/test/mock/mockito/MockBean.html).

There is no need to run a Spring context just to test `when`, `verify`, or `ArgumentCaptor`; choose a Spring context when configuration or bean wiring itself is what needs to be proven.

## 8. Inspecting the versions actually selected

When a build fails, do not start by changing test code. First record the **execution environment** and **actual dependencies**.

### Step 1 — Check JDK and build tool

~~~shell
java -version
javac -version

# If the project uses Maven Wrapper:
./mvnw -version

# If the project uses Gradle Wrapper:
./gradlew --version
~~~

On Windows PowerShell you can use `.\mvnw.cmd` and `.\gradlew.bat` respectively. These commands are diagnostic tools to run in a real project, not commands you need to execute while reading this lesson.

Compare the Java version reported by `mvnw -version` or `gradlew --version` with `java -version`, the toolchain, and the IDE/CI JDK. In CI, check the JDK setup step and logs before test execution, because environment variables or build tools can point to a different JDK.

### Step 2 — Read the Maven dependency tree

~~~shell
./mvnw dependency:tree "-Dincludes=org.junit:*,org.junit.jupiter:*,org.junit.platform:*,org.mockito:*,org.springframework:*"
~~~

On Windows, replace `./mvnw` with `.\mvnw.cmd` if using PowerShell. The command filters by relevant groups; if you do not see the suspected dependency, drop the filter to inspect the whole tree.

Points to inspect: whether multiple versions of Mockito or JUnit are pulled in via different starters/plugins; which artifact wins; which dependencies are omitted via conflict resolution; and whether a submodule inherits the BOM.

For multi-module Maven projects, run the command inside the exact module or target it with `-pl`. When you need to inspect the effective configuration rather than just `pom.xml` text, run `./mvnw help:effective-pom` (which can be very long) and check the parent and `dependencyManagement`.

### Step 3 — Read the Gradle test runtime classpath

~~~shell
./gradlew dependencies --configuration testRuntimeClasspath

./gradlew dependencyInsight --dependency junit-jupiter \
    --configuration testRuntimeClasspath

./gradlew dependencyInsight --dependency mockito-core \
    --configuration testRuntimeClasspath
~~~

The trailing `\` characters above are just for splitting multi-line commands in Unix shells. On Windows PowerShell, write each command on **a single line**, for example:

~~~powershell
.\gradlew.bat dependencyInsight --dependency mockito-core --configuration testRuntimeClasspath
~~~

`dependencies` shows the libraries present at runtime; `dependencyInsight` explains why a version was selected or upgraded via conflict resolution. Inspect the `testRuntimeClasspath` configuration specifically, not just `implementation`.

### Step 4 — Run a reproducible test

~~~shell
./mvnw -Dtest=BookingServiceTest test
./gradlew test --tests example.booking.BookingServiceTest
~~~

On Windows use the corresponding wrapper. A test that passes in the IDE yet fails via the Wrapper usually points to differences in JDK, test launcher, dependencies/classpath, or the IDE runner. Start by making the Wrapper command run reliably, then align IDE and CI configurations.

## 9. Identifying compatibility errors by symptom

| Symptom | First suspicion | What to do |
| --- | --- | --- |
| `UnsupportedClassVersionError` | The JVM running tests is too old for the class/library bytecode | Check the class file version in the message; verify runtime JDK and `--release`; pick libraries supporting your Java version |
| `NoSuchMethodError` or `NoClassDefFoundError` in JUnit/Spring | Binary/classpath mismatch; API exists at compile time but is missing at runtime | Inspect dependency tree / effective BOM; remove overrides and duplicate versions |
| Maven/Gradle reports **0 tests** despite `@Test` | Missing test engine, launcher, or runner configuration | Check `junit-jupiter`, launcher, Surefire, or `useJUnitPlatform()` |
| `TestEngine with ID 'junit-jupiter' failed to discover tests` | Incompatible Platform/Jupiter or transitive dependencies | Read the **caused by** below and re-check the JUnit BOM and test runtime classpath |
| Mockito reports it cannot create mocks / initialize `MockMaker` | Incompatible Mockito/Byte Buddy/JDK version or agent instrumentation policy | Check resolved dependencies, Mockito JDK support, and javaagent guidance for the version in use |
| `@Mock` has no effect on a bean inside the context | Test instance mock differs from the Spring bean injected into the service | Use `@MockitoBean` in a context test, or drop the context and instantiate the service directly |
| `ClassNotFoundException` for `@MockBean` after upgrading Boot | Old Boot test API was removed/replaced | Use `org.springframework.test.context.bean.override.mockito.MockitoBean` and update imports |
| Passes in IDE, fails in CI | Different JDK, toolchain, Wrapper, profiles, or runner | Print versions, inspect dependency tree, and run the exact Wrapper command in both environments |

**Do not only fix the first error message.** For example, `NoSuchMethodError` is usually the consequence of an inconsistent classpath; changing a method call in a test only hides the symptom. Identify which class contains the method, which versions are present at compile time and runtime, and fix the dependency policy.

### Notes on mock makers and newer Java versions

Mockito 5 uses the inline mock maker by default. On some modern JDKs, dynamic agent attachment can emit a warning; JVM policies may disallow self-attachment in the future. When encountering warnings or instrumentation failures:

1. Check the **official guidance for your exact Mockito version** on configuring Mockito as a Java agent during test runs.
2. Identify the actual Mockito/Byte Buddy versions on the test classpath.
3. Inspect the JVM and startup flags in Maven Surefire/Gradle/IDE.
4. Avoid suppressing warnings or adding random JVM flags as a permanent fix before understanding the cause.

Mock makers belong to test runtime; you cannot fix a class-file version mismatch by changing `when` or `verify`.

## 10. Controlled upgrades instead of upgrading everything at once

A sound upgrade roadmap for projects using Mockito/JUnit/Spring includes these steps:

1. **Snapshot the starting state:** record JDK version, Wrapper, Spring Boot parent/plugin, dependency tree, and test results.
2. **Define the goal:** e.g., run on Java 21, upgrade Boot 3 to 4, or move JUnit 5 to 6. Do not treat all three as one single change.
3. **Read the Java and build tool requirements of the target branch.** If you are on Java 11 and want Boot 4, upgrading the JDK first is mandatory.
4. **Upgrade the version management source:** in Boot projects, update the parent/Boot plugin and use the dependency set governed by the new BOM. Avoid pinning JUnit/Mockito separately.
5. **Evaluate API changes:** JUnit 5 to 6 requires checking runners/extensions; Boot 3 to 4 requires checking Spring bean overrides, starters, and compatible third-party libraries.
6. **Run plain unit tests first:** verify Mockito stubbing, matchers, `ArgumentCaptor`, and `verify`, then run Spring context/integration tests.
7. **Compare the dependency tree and CI:** ensure no old versions leak in through a submodule or transitive library.
8. **Document the outcome:** record the new combination, upgrade rationale, and rollback path if unexpected issues arise.

Upgrade examples:

| Before | Target | Checks to perform |
| --- | --- | --- |
| Java 8 + JUnit 5 + Mockito 4 | Java 11 + JUnit 5 + Mockito 5 | Confirm CI/IDE JDK; check mock maker and transitive dependencies |
| Java 11 + JUnit 5 + Mockito 5 | Java 17 + JUnit 6 + Mockito 5 | JUnit BOM, launcher, Maven Surefire/Gradle, test extensions |
| Spring Boot 3.5 + Java 17 | Spring Boot 4.2 + Java 17/21 | BOM, Spring Framework 7.1, third-party libraries, `@MockitoBean`, toolchain, and build plugins |

**Note:** "Java 17/21" in the last Boot row represents two example runtime choices, not a claim that every JDK in existence is supported by every Boot release. Check upper bounds, especially when adopting a very recent JDK.

## 11. Difficult cases: multi-module projects, Spring Cloud, and overridden test dependencies

In multi-module projects or projects adding Spring Cloud, Spring Security, Data, or external starters, dependencies can come from multiple BOMs. In such cases, identify **who manages which artifact** and the order in which dependency management applies, instead of merely seeing the word "Spring" everywhere.

Several principles apply:

- **Unify the Java toolchain and Wrapper** at the root; in multi-module projects, avoid having each module run on a different JDK without a reason.
- **Stay on the matching release train** of supplementary Spring projects according to the compatibility matrix for your chosen Boot branch. Do not force Spring Cloud or external starters onto an arbitrary line.
- **Do not keep JUnit/Mockito overrides from an old workaround** if the new Boot BOM already manages them properly; inspect and remove overrides once no longer needed.
- **Separate test dependencies from production dependencies** using `test`/`testImplementation` scope so Mockito and JUnit are not packaged into the application.
- **Do not rely on accidental transitive dependencies** when tests directly import an API; declare them explicitly in the build—for example, if using `MockitoExtension`, ensure `mockito-junit-jupiter` is present.

In Maven, inspect the parent, `dependencyManagement`, and dependencies of the failing module. In Gradle, use `dependencyInsight` to see which constraint or platform determines the version.

## 12. Practice: choosing a compatibility matrix yourself

**Exercise A — Java 8 project.** A team uses JDK 8, JUnit 5, and Mockito 4. Someone proposes upgrading only Mockito to 5 to use newer APIs. Explain why this proposal is not immediately compatible, and give two conditional solutions.

**Exercise B — Mixed JUnit versions.** A Java 17 Gradle project declares `junit-jupiter-api:6.x` while runtime contains an older Jupiter engine from another line. Tests fail during discovery. State three inspection steps and how to use a BOM to synchronize modules.

**Exercise C — Overridden Spring Boot.** A Boot 4.2 project declares `spring-boot-starter-test`, yet a submodule still pins `junit-platform-launcher` from JUnit 5. Find the symptom in the dependency tree and explain how to fix it from the version management source.

**Exercise D — Plain tests vs. Spring tests.** `BookingService` only needs to mock `PaymentGateway` to check the total amount. When should you use `@Mock` with `MockitoExtension`, and when do you genuinely need `@MockitoBean` with `@SpringBootTest`?

**Exercise E — CI differs from IDE.** The IDE uses Java 21, CI uses Java 11, and the project just upgraded to JUnit 6. Identify the conflict, state the commands to check the JDK, and explain why changing assertions will not fix the failure.

**Guiding answers:** A: Mockito 5 requires Java 11; keep Mockito 4 or upgrade Java appropriately. B: check JDK, launcher/engine, runtime classpath, and BOM. C: remove the old override and let the Boot BOM re-select it. D: plain unit tests do not need a Spring context; only use `@MockitoBean` to replace a bean inside a Spring test. E: JUnit 6 requires Java 17, so CI must upgrade its JDK or the project must stay on a compatible JUnit line.

## 13. Checklist before locking in the environment

- [ ] Document the exact JDK version running tests in the IDE, local build, and CI.
- [ ] Java `release`/toolchain matches the selected JDK and libraries.
- [ ] Maven/Gradle Wrapper and test plugins are compatible with the JDK/JUnit.
- [ ] Use a single JUnit version management source: Spring Boot BOM or the appropriate JUnit BOM.
- [ ] Mockito core and Mockito Jupiter integration versions are not misaligned.
- [ ] `junit-jupiter` and the launcher/engine are present on the right test runtime classpath.
- [ ] `spring-boot-starter-test` uses test scope; do not manually pin JUnit/Mockito without reason.
- [ ] Use `@Mock` for unit tests and `@MockitoBean` only when truly replacing a bean in a Spring context.
- [ ] Inspect the dependency tree inside the module where errors occur.
- [ ] A single Wrapper test command passes reliably both locally and on CI.
- [ ] Record version documentation sources and upgrade decisions.

## 14. Official documentation to cross-check when versions change

- [Mockito README and Java requirements](https://github.com/mockito/mockito/blob/main/README.md)
- [Mockito release notes](https://github.com/mockito/mockito/releases)
- [JUnit 5 User Guide](https://docs.junit.org/5.13.2/user-guide/index.html)
- [JUnit 6 User Guide: Build Support](https://docs.junit.org/6.1.1/running-tests/build-support)
- [Spring Boot 3.5 System Requirements](https://docs.spring.io/spring-boot/3.5/system-requirements.html)
- [Spring Boot 4 System Requirements](https://docs.spring.io/spring-boot/system-requirements.html)
- [Spring Boot 4 Managed Dependency Coordinates](https://docs.spring.io/spring-boot/appendix/dependency-versions/coordinates.html)
- [Spring Framework: `@MockitoBean` and `@MockitoSpyBean`](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-mockitobean.html)
- [Gradle: Testing in Java & JVM projects](https://docs.gradle.org/current/userguide/java_testing.html)

---

**Remember:** Good version management starts by identifying the JDK and dependency management source. With Spring Boot, prefer the version set governed by the Boot BOM; with plain Java, use the JUnit BOM and a consistent Mockito version. When errors occur, inspect the dependency tree and test-executing JVM before editing code, so unit tests using stubbing, matchers, `verify`, and `ArgumentCaptor` stay reliable across every upgrade.
