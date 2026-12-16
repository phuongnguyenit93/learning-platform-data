# Checking Compatibility Across Java, Spring Boot, Spring Cloud, and JUnit

A contract testing suite (*contract testing*) in Java/Spring can be completely accurate in its scenarios yet fail to run because environment components are incompatible. For example, the project compiles with a newer JDK yet runs tests with an older JDK; Spring Cloud is selected for a different Spring Boot branch; or tests are written with JUnit Jupiter while the build tool does not launch JUnit Platform. In such cases, errors appear even before checking whether the consumer is compatible with the provider.

This lesson belongs to the **Tools and Environments** section of the module practicing contract testing with **Pact, Pact Broker, and Spring Cloud Contract**. The goal is to know how to verify and record a working version combination for Java/Spring, resolve dependency errors, run consumer tests and provider verification with the right engine, and keep the CI/CD environment consistent. **There is no fixed set of version numbers valid for every project at every point in time**: each release's compatibility matrix must be checked before locking dependencies.

## 1. Understanding the Four Compatibility Layers

Before declaring dependencies, separate four questions that are often lumped into one:

1. **Java:** does the JDK version used to run Maven/Gradle, compile, run tests, and run the application meet the framework's requirements?
2. **Spring Boot:** which Boot version manages Spring Framework and numerous foundational libraries? What minimum Java and build tool versions does it require?
3. **Spring Cloud:** which *release train* is officially published as compatible with **that specific Spring Boot version**? Which version ecosystem does Spring Cloud Contract belong to?
4. **JUnit:** do the test classes use JUnit 4 or JUnit Jupiter, which JUnit Platform/test engine version is managed, and can Maven Surefire or Gradle discover and execute the tests?

When adding Pact and Spring Cloud Contract, two more layers must be checked separately: **the Pact JVM library version** must match the Java/JUnit versions in use; **the Spring Cloud Contract test or stub generation plugin** must be compatible with the current libraries and build workflow.

| Component | Must Match With | Example Symptom When Mismatched |
|---|---|---|
| JDK running build/tests | Requirements of Spring Boot, Gradle/Maven, plugins, and bytecode | Build fails to start or `UnsupportedClassVersionError` |
| Java bytecode level | JVM actually running tests/application | Compiles successfully but classes fail to load |
| Spring Boot | Spring Framework and Boot-managed dependencies | `NoSuchMethodError` or Spring context creation errors |
| Spring Cloud release train | Supported Boot branch and version | Compatibility verifier warns or app fails to start |
| Spring Cloud Contract | Spring Cloud/Boot, test-generation plugin, stubs, and test runtime | Generated tests fail to compile or fail to run |
| JUnit Jupiter/Platform | Test engine, Spring Test, Pact JUnit 5, and test runner | "No tests found", tests skipped, or discovery errors |
| Pact JVM | Java/JUnit, consumer/provider modules on the same version line | Class loading error, extension fails to run, or verifier error |

**Distinguish two meanings of "compatibility":** dependency compatibility means the set of libraries can build and run together; contract compatibility means **consumer and provider versions** satisfy agreed API interactions. The Pact Broker helps track the second kind, but does not replace checking the JDK, frameworks, and test engine.

## 2. Selecting Versions in Dependency Order

A controllable way to choose is to start from the target Spring Boot version and Java versions Boot supports, then pick the matching Spring Cloud release train, and only then add contract testing tools:

```text
Operational requirements and supported JDK
                  |
                  v
       Specific Spring Boot version
                  |
                  v
  Compatible Spring Cloud release train
                  |
                  v
Spring Cloud Contract + test/stub generation plugin
                  |
                  v
JUnit Platform/Jupiter per managed dependency set
                  |
                  v
Compatible Pact JVM consumer/provider modules
                  |
                  v
 Maven/Gradle + CI running and verifying contracts
```

When selecting a new combination, prioritize checking **official release documentation**:

| Reference Source | What to Confirm |
|---|---|
| *Spring Boot System Requirements* for the target Boot version | Minimum/maximum supported Java, compatible Maven/Gradle |
| *Spring Cloud Supported Versions* and release train notes | Exact Spring Boot branches supported by the release train |
| Spring Cloud Contract docs for the chosen release train | Contract verifier, generated tests, Stub Runner, and plugin versions |
| JUnit User Guide and Spring Boot Test docs | JUnit Platform/Jupiter, engine, and build tool requirements |
| Pact JVM docs for the target version | Minimum Java, JUnit 5 modules, and APIs used in consumer/provider tests |
| Release notes of Maven Surefire/Failsafe or Gradle wrapper | How Jupiter tests are discovered and supported JDK levels |

A helpful historical example to recognize boundaries: **Spring Boot 3 requires Java 17 or higher and uses the Spring Framework 6/Jakarta generation**. Thus, you cannot keep JDK 11 for a Spring Boot 3 application merely by adding a JUnit 5 dependency. However, **do not deduce** that every Boot version, every Cloud release train, or every Pact JVM version is compatible with each other simply because they all run on Java 17.

Do not treat a Spring Boot–Spring Cloud mapping table as an eternal truth in documentation or pipelines. When updating even a minor Spring Boot version, **re-check the supported release train**, even if existing source code still compiles.

### Project Version Decision Table

Before implementing, the team can fill out the table below with **exact versions**, taken from documentation and real dependencies:

| Item to Lock | Value to Record | Acceptance Condition |
|---|---|---|
| Java compile target | E.g. `17` | Not higher than production/test JVM capability |
| Build/CI JDK | A specific JDK release | Supported by Boot, build tool, and plugins |
| Spring Boot | `BOOT_VERSION` | JDK-compatible, aligned with support lifecycle |
| Spring Cloud | `CLOUD_RELEASE_TRAIN` | Official compatibility matrix supports chosen Boot |
| Spring Cloud Contract | Version managed by Cloud train or separately verified | Verifier, generated tests, stub/plugin on matching line |
| JUnit Platform/Jupiter | Version resolved by dependency management | Test runner and extensions recognize tests |
| Pact JVM | `PACT_VERSION` | Consumer/provider modules aligned, supports current Java/JUnit |
| Maven/Gradle | Specific wrapper and plugin versions | Runs on CI JDK and discovers JUnit tests |

Values `BOOT_VERSION`, `CLOUD_RELEASE_TRAIN`, and `PACT_VERSION` are **placeholders**, not real versions. Fill in actual numbers and verify compatibility before copying configuration into a project.

## 3. Distinguishing Java in Terminal, Build Tool, and Application

A developer machine may have multiple JDKs installed. The command `java -version` shows Java on `PATH` in the current terminal; it **does not guarantee** the Gradle daemon, Maven, IDE, test worker, or container is using that same JDK.

In a Java/Spring project, there are at least four checkpoints:

- **JDK launching the build tool:** reported by `mvnw -version` or `gradlew --version`, including the actual Java home.
- **JDK used for compilation:** determined by Maven Toolchains, Gradle Java Toolchains, or compiler configuration.
- **Emitted bytecode level:** `--release` (or equivalent config) determines the target Java API/bytecode level.
- **JDK running tests and the application:** JUnit test worker, server used for provider verification, Docker image, and deployment environment.

Example: code is compiled to **class file version 65 (Java 21)** while the test JVM only supports up to **version 61 (Java 17)**. The test JVM may throw `UnsupportedClassVersionError` even though the earlier compile step succeeded. Increasing `maven.compiler.release` does not make an old JVM magically understand new bytecode; either align the target and runtime or use a sufficiently new runtime.

In Maven, the compile target can be declared as:

```xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
</properties>
```

In Gradle Kotlin DSL, a toolchain can be selected for Java builds:

```kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
```

These are illustrative configuration snippets; you must still choose compiler plugin, Gradle wrapper, and Spring Boot versions that support this JDK. A Java toolchain helps pick the right JDK for compilation/test tasks supported by plugins, yet you must separately check the actual JVM of the server started for provider verification. A test sending HTTP requests to an app in an older Java container can still fail even if the test worker uses newer Java.

The commands below are for **learners to self-check inside a project**, not output from a run in this document:

```powershell
java -version
.\mvnw.cmd -version
.\gradlew.bat --version
```

Use only the command matching the build tool the project actually uses. Compare the output against `JAVA_HOME`, toolchains, IDE settings, and CI images rather than guessing from a single `java -version` call.

## 4. Aligning Spring Boot and Spring Cloud with BOMs

A **BOM (Bill of Materials)** manages a set of dependency versions released and tested together. Spring Boot provides a BOM for many foundational libraries, while Spring Cloud provides a BOM for Cloud components per release train. Common practice:

1. Select a specific **Spring Boot version**.
2. Cross-reference to select the exact supported **Spring Cloud release train**.
3. Use Boot and Cloud dependency management instead of manually assigning arbitrary versions to individual starters.
4. Add explicit versions for libraries outside the BOM (such as Pact JVM, if not BOM-managed) only after checking compatibility.
5. Inspect **actually resolved** dependencies because direct dependencies, BOMs, and transitive libraries can produce unexpected versions.

Partial Maven configuration example illustrating dependency management order:

```xml
<properties>
    <spring-boot.version>BOOT_VERSION</spring-boot.version>
    <spring-cloud.version>CLOUD_RELEASE_TRAIN</spring-cloud.version>
    <pact-jvm.version>PACT_VERSION</pact-jvm.version>
    <maven.compiler.release>17</maven.compiler.release>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-dependencies</artifactId>
            <version>${spring-boot.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
        <dependency>
            <groupId>org.springframework.cloud</groupId>
            <artifactId>spring-cloud-dependencies</artifactId>
            <version>${spring-cloud.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-starter-contract-verifier</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>au.com.dius.pact.provider</groupId>
        <artifactId>junit5</artifactId>
        <version>${pact-jvm.version}</version>
        <scope>test</scope>
    </dependency>
</dependencies>
```

**Note:** this is an **illustrative POM snippet, not a complete buildable POM**. Placeholders must be replaced with verified real version numbers. The project also needs suitable Maven compiler/test plugins, build declarations, and application configuration. If the project uses `spring-boot-starter-parent`, the parent usually already provides Boot's dependency/plugin management; avoid unnecessary overlapping configuration.

In Gradle, you also need to manage the Spring Cloud BOM for the right release train, lock the Spring Boot Gradle plugin and Gradle wrapper versions, and declare required test dependencies. Do not assume a dependency BOM automatically pins **Maven/Gradle plugin versions**: a BOM manages dependencies, while contract-generation plugins such as `spring-cloud-contract-maven-plugin` or the Gradle equivalent have their own version declarations. Plugin versions must align with the Spring Cloud Contract runtime and how generated tests are produced.

### What Happens When the Wrong Release Train Is Chosen?

An application may compile yet fail on Spring context startup with a **Spring Cloud compatibility verifier** error because the release train does not support the Boot version in use. Disabling the check via `spring.cloud.compatibility-verifier.enabled=false` only hides the symptom; it **does not make the library combination compatible**. The proper fix is to check the official support matrix and switch to a matching Boot–Cloud pair.

Errors like `NoSuchMethodError` or `ClassNotFoundException` can also stem from a dependency being forced to a different version, causing runtime calls to nonexistent methods or classes. In that situation, inspect the dependency tree and effective dependency management rather than only editing Java imports to silence compile errors.

## 5. JUnit 4, JUnit Jupiter, and JUnit Platform

These three concepts are easily confused:

- **JUnit 4** uses `org.junit.Test` and runner mechanisms like `@RunWith`.
- **JUnit Jupiter** is the API and engine for writing JUnit 5-style tests (e.g., `org.junit.jupiter.api.Test`, `@BeforeEach`, `@ExtendWith`).
- **JUnit Platform** is the foundation for discovering and executing test engines, invoked by Maven Surefire/Failsafe or the Gradle test task when properly configured.

A test can **compile** thanks to the Jupiter API being on the classpath yet fail to **run** if the test engine is missing or conflicting, or if the build tool does not invoke JUnit Platform. Conversely, having Platform does not automatically turn JUnit 4 tests into Jupiter tests. If a project needs to run JUnit 4 tests during migration, JUnit Vintage can be considered per supported versions; do not add Vintage by default if all tests already use Jupiter.

Pact JVM tests with JUnit 5 commonly use `@TestTemplate` and the interaction-verifying extension:

```java
import org.junit.jupiter.api.TestTemplate;
import org.junit.jupiter.api.extension.ExtendWith;

@TestTemplate
@ExtendWith(PactVerificationInvocationContextProvider.class)
void verifyPact(PactVerificationContext context) {
    context.verifyInteraction();
}
```

This is only a method snippet inside a provider verification class, omitting Pact imports, `@Provider`, Pact source, HTTP target, and provider states. The point to note is that **JUnit Jupiter** recognizes `@TestTemplate` and `@ExtendWith`; using `org.junit.Test` or applying a JUnit 4 runner to this method will not behave as expected. The chosen Pact module must also be one supporting **JUnit 5**, such as `au.com.dius.pact.provider:junit5` with a verified Pact JVM version.

With Gradle, basic configuration typically looks like:

```kotlin
dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("au.com.dius.pact.provider:junit5:PACT_VERSION")
}

tasks.test {
    useJUnitPlatform()
}
```

Replace `PACT_VERSION` with a compatible version. With Maven, ensure the **Maven Surefire/Failsafe** version supports JUnit Platform; projects using an appropriate Spring Boot parent usually include the needed plugin management. For integration tests or provider verification running in the `integration-test` phase, check **the plugin executing that phase** (e.g., Failsafe), not just Surefire for the `test` phase.

### Signs of a Wrong JUnit Runtime

| Symptom | What to Check First |
|---|---|
| `Tests run: 0` despite test classes existing | `@Test` import, test name matching pattern, test engine, and Surefire/Gradle config |
| `No tests found` / `No matching tests found` | `--tests` filter, JUnit Platform, engine, and class discovery |
| `TestEngine with ID 'junit-jupiter' failed to discover tests` | Jupiter API, engine, and Platform versions on the test runtime classpath |
| `@ExtendWith` is never invoked | Whether tests run on Jupiter; whether Pact extension has the right module/version |
| Tests run in IDE but fail to run in CI | Whether JDK, build wrapper, test task, and dependencies match between IDE and CI |

Avoid fixing issues by manually pinning numerous JUnit component versions. `spring-boot-starter-test` and the Spring Boot BOM usually manage the JUnit suite; overriding `junit-jupiter-api`, `junit-jupiter-engine`, or `junit-platform-commons` individually can introduce further skew.

## 6. Spring Cloud Contract and Pact JVM Have Different Requirements

Both tools serve contract testing yet involve different build/test components:

| Tool | When Running Consumer Tests | When Running Provider Tests | Compatibility Links to Check |
|---|---|---|---|
| **Pact JVM** | Consumer uses Pact mock server and tests its HTTP client; produces Pact | Provider verification reads Pact, prepares states, and sends requests to provider | Pact JVM modules on the same version line; Java, JUnit extension, and HTTP target support |
| **Pact Broker** | Stores Pact with consumer version | Stores verification result with provider version | Compatible client/Broker API, accurate version info, and authentication |
| **Spring Cloud Contract** | Consumer runs against generated stubs | Provider runs generated tests from contract DSL | Compatible Spring Cloud/Boot train, verifier, test-gen plugin, JUnit, and stub artifacts |

**The Pact Broker cannot fix dependency errors.** It stores contracts and API compatibility results across service versions; it does not confirm that `spring-boot-starter-test` and `pact-jvm` are aligned on the test runtime classpath.

With Pact JVM, avoid declaring consumer and provider modules from different version lines without verified justification. For example, consumer tests using a newer Pact JVM JUnit 5 API while provider plugins or verifier modules use an older line can make Pact writing/reading and verification behavior inconsistent. When combining Pact and Spring Cloud Contract in one repository, inspect which dependencies each test suite uses and avoid unnecessary library collisions.

With Spring Cloud Contract, **generated provider tests** may differ in structure from handwritten tests; using an incompatible verifier/plugin version can generate code importing annotations or APIs missing from the available JUnit/Spring Test versions. In that event, compare **the generator plugin**, **the verifier library**, **the template/base test**, and **the test engine** before manually editing generated test files (which will be regenerated on the next build).

## 7. Practical Verification Flow Before Writing Contract Tests

Instead of adding dependencies and guessing randomly, proceed in a traceable order:

**Step 1 — Lock down environment info.** Record the JDK running the build, compilation JDK, test/application runtime JDK, Maven/Gradle wrapper version, and Spring Boot version. Check the Java baseline in that Spring Boot release's documentation.

**Step 2 — Select the Spring Cloud release train.** Check the official support matrix against **the exact Boot version**; do not pick by year number alone or grab the latest branch on instinct. If using Spring Cloud Contract, confirm verifier and generator versions belong to a supported combination.

**Step 3 — Inspect resolved dependencies.** View the effective POM or Gradle dependency graph to see which versions test classes actually receive. Pay special attention to `spring-core`, `spring-test`, `junit-jupiter-*`, `junit-platform-*`, `pact-*`, and `spring-cloud-contract-*`.

**Step 4 — Verify the JUnit runner.** First run a simple Jupiter test to confirm tests are actually discovered. Only then run consumer Pact tests and provider verification. If Spring Cloud Contract generated tests use JUnit/Jupiter, confirm the test engine executes them as well.

**Step 5 — Run contract tests against the real provider.** Prepare isolated provider states in a test database or appropriate Testcontainers; verify requests from the verifier actually hit the running Spring application and responses meet expectations.

**Step 6 — Replicate in CI.** Use the same JDK version, Maven/Gradle wrapper, dependency lock/BOM, and test configuration. Only publish Pacts, verification results, or stubs after the corresponding test steps succeed.

### Some Inspection Commands with Maven

```powershell
# Check the JDK Maven is using.
.\mvnw.cmd -version

# Inspect effective dependencies and transitive dependencies.
.\mvnw.cmd dependency:tree

# Inspect Maven configuration after parent and dependency management apply.
.\mvnw.cmd help:effective-pom

# Run the provider verification test class with Surefire.
.\mvnw.cmd -Dtest=OrderProviderPactTest test
```

If the project configures provider verification in the integration-test phase via Failsafe or another task, use the command and naming conventions for that phase. These commands are **guidance for learners to run themselves** in a project with a Maven wrapper and corresponding plugins.

### Some Inspection Commands with Gradle

```powershell
# Check JDK, Gradle wrapper, and build info.
.\gradlew.bat --version

# Inspect dependencies on the test runtime classpath.
.\gradlew.bat dependencies --configuration testRuntimeClasspath

# Run only the provider verification test class with Gradle Test.
.\gradlew.bat test --tests "com.example.contract.OrderProviderPactTest"
```

Replace the class name with the real class. If Spring Cloud Contract generates tests into a different task/source set, inspect the plugin-managed task name and classpath; do not assume all generated tests belong to the `test` task.

## 8. How to Reason When a Version Set Fails to Run

Suppose a team develops `order-service` with Spring Boot on Java, while `checkout-service` writes consumer tests with Pact. Three scenarios require distinct handling:

### Scenario A: Compiles, Yet Test Run Throws `UnsupportedClassVersionError`

Most likely, classes were compiled at a higher bytecode level than the test worker or provider server JVM. Compare build/test/runtime Java versions and compiler `--release`, then adjust the JDK or target. There is no reason to edit Pact DSL because the verifier has not even reached reading the contract.

### Scenario B: Spring Context Fails to Start Due to Spring Cloud Compatibility Verifier

Check the **Spring Boot version – Spring Cloud release train** pair and dependency graph. If unsupported, choose the right release train or upgrade/downgrade Boot along a verified upgrade path. Do not treat disabling the verifier as proof of compatibility.

### Scenario C: Consumer Tests Run, Yet Provider Verification Reports No Tests

Check JUnit Platform/Jupiter, `@TestTemplate`, `@ExtendWith`, Pact source, Maven Surefire/Failsafe, or the Gradle execution task. A test with correct Pact annotations that the runner fails to discover produces zero verification evidence. Only after confirming tests genuinely execute should you analyze failures from Pact interactions or provider states.

Failure routing table:

| Observed Error | Priority Cause Category | Appropriate Action |
|---|---|---|
| `UnsupportedClassVersionError` | Runtime JDK lower than bytecode | Check Java target and test/server JVM |
| `NoSuchMethodError`, `ClassNotFoundException` after library upgrade | Transitive version conflict, Spring/JUnit/Pact APIs | Inspect resolved dependency tree and BOM |
| Spring Cloud compatibility verifier fails | Cloud train does not support Boot | Check official Boot–Cloud matrix |
| JUnit tests not discovered | Engine, runner, plugin/test filter | Check Jupiter/Platform and build task |
| Generated contract tests fail to compile | Generator/plugin, Contract verifier, JUnit/Spring Test mismatch | Align Contract versions and test environment |
| Pact verification runs yet gets wrong response | API/provider state or contract wrong | Once environment runs, inspect interactions |
| Passes locally, fails in CI | Different JDK, wrapper, test task, container image, or dependency cache | Compare environment details and resolved dependencies |

## 9. Maintaining Compatibility During Upgrades and CI/CD

A safe upgrade plan should **separate platform upgrades from API behavior changes**. For instance, moving from one Spring Boot version to a newer one:

1. Record the currently working version set: JDK, Boot, Cloud, Contract, JUnit, Pact JVM, and wrapper.
2. Pick a JDK supported by the target Boot version, adjusting namespaces and APIs when major shifts occur (such as the transition from `javax.*` to `jakarta.*` in the Spring Boot 3 generation).
3. Select a Spring Cloud release train confirmed compatible with the target Boot; update Spring Cloud Contract and the plugin/test generator per that combination.
4. Keep JUnit libraries under consistent dependency management and confirm the runner discovers consumer/provider tests.
5. Re-run consumer Pact tests, provider verification, and Spring Cloud Contract generated tests with **isolated data state**.
6. Publish contracts and verification results with exact versions to the Pact Broker; check deployability using verified data (e.g., `can-i-deploy` when Broker is properly configured), or publish properly versioned stubs if using Spring Cloud Contract.

If switching from an older Boot/JUnit stack to a newer one while the HTTP API remains unchanged, the contract between consumer and provider **may still be compatible**. Even so, contract tests must be re-run in the new environment to produce valid compatibility evidence. Conversely, a completely compatible dependency set can still break a consumer if the provider changes response fields or HTTP statuses outside the agreement.

### Template Info to Record in CI Reports

```text
Service: order-service
Commit/Build: <COMMIT_OR_BUILD_ID>
Build JDK: <EXACT_JDK_VERSION>
Test JVM: <EXACT_JDK_VERSION>
Spring Boot: <EXACT_VERSION>
Spring Cloud train: <EXACT_RELEASE_TRAIN>
Spring Cloud Contract: <EXACT_VERSION>
JUnit Platform/Jupiter: <RESOLVED_VERSIONS>
Pact JVM: <EXACT_VERSION>
Build wrapper: <MAVEN_OR_GRADLE_VERSION>
Consumer contract tests: PASS/FAIL
Provider verification: PASS/FAIL
Generated Contract tests: PASS/FAIL
Pact Broker publish / Stub artifact: VERSION + RESULT
```

This summary helps teams trace root causes when local tests pass yet pipelines fail, or when contract verification ran against a different provider version than the one scheduled for deployment.

## 10. Checklist Before Starting a Pact or Spring Cloud Contract Task

| Check Question | Readiness Sign |
|---|---|
| Are build/test/runtime JDKs verified independently? | Exact JDK used by each step is known; bytecode target is compatible |
| Do Boot and Cloud match per official releases? | Supported version pair chosen; no need to disable compatibility verifier |
| Are dependency and plugin versions managed consistently? | Appropriate BOM/parent in place, generator plugin aligned, no arbitrary overrides |
| Does the JUnit test engine actually run? | A sample Jupiter test is discovered and passes |
| Does Pact JVM have the matching JUnit module? | Consumer/provider modules aligned and JUnit extension is the right kind |
| Can Spring Cloud Contract generate and run tests/stubs? | Generated tests work with real base test, engine, and fixtures |
| Are provider states independent? | Each interaction prepares its own data without depending on prior tests |
| Can CI reproduce the environment? | JDK, wrapper, resolved dependencies, and profiles are explicitly recorded |
| Are compatibility results tied to exact versions? | Broker verification/stub artifacts reflect the exact build that ran |

**Core principle:** first prove **the Java/Spring/JUnit environment can reliably execute tests**, and only then use Pact or Spring Cloud Contract to prove **consumer and provider have a compatible communication contract**. Separating these two verification layers prevents misdiagnosing dependency errors as API errors, reduces flaky tests, and produces trustworthy CI/CD results for independent service releases.
