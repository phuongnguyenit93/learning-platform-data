# Declaring Test Dependencies with Maven or Gradle

When starting contract testing in Java/Spring, one of the most common mistakes is **declaring libraries on the wrong side or in the wrong scope**. The consumer needs libraries to create interactions and mock the provider; the provider needs libraries to verify contracts against the real application; Spring Cloud Contract additionally requires a plugin to generate tests/stubs. Putting everything into `implementation`, mixing incompatible versions, or declaring only the plugin while forgetting the test dependency can cause compilation errors, undiscovered tests, or stubs that run without ever verifying the provider.

This lesson belongs to the **Tools and Environments** chapter in the practical contract testing module using **Pact, Pact Broker, and Spring Cloud Contract**. The goal is to select the right dependencies, configure Maven or Gradle, distinguish consumer/provider roles, identify contract/stub generation and distribution steps, and organize them in CI/CD. The `pom.xml` and `build.gradle.kts` snippets below are **configuration templates with version placeholders**; choose versions compatible with your project's Java, Spring Boot, Spring Cloud, and artifact repositories before use. This lesson does not hardcode a "latest" version number because versions evolve over time.

## 1. Identify Roles Before Adding Libraries

Suppose a system has two Spring Boot applications:

```text
customer-web  (consumer)
      |
      | GET /customers/CUS-42
      v
customer-service (provider)
```

`customer-web` needs to know the response contains `id` and `displayName`. `customer-service` needs to prove the real application returns those fields. Dependency choices differ across the two tool ecosystems:

| Scenario | Primary Purpose | Components Needed |
|---|---|---|
| Pact, consumer side | Run client code against mock server, generate Pact file | Pact JVM **consumer JUnit 5** |
| Pact, provider side | Read relevant Pacts, call real provider, and check response | Pact JVM **provider JUnit 5**; Spring integration if needed |
| Pact Broker | Store contracts, verification results, and version relationships | External Broker outside the build; configure connection and publish via appropriate tool/method |
| Spring Cloud Contract, provider side | Generate verification tests and stubs from DSL | **SCC verifier** plus Maven/Gradle plugin |
| Spring Cloud Contract, consumer side | Consume stubs published by provider | **SCC Stub Runner** in tests |
| Both ecosystems | Execute tests | JUnit 5 and Maven/Gradle test runner |

**Every application does not have to install both Pact and Spring Cloud Contract simultaneously.** The two toolsets represent different strategies/workflows, even if an organization uses both at different boundaries.

## 2. Dependency Scope: Keep Tests Out of the Production Application

Maven and Gradle name scopes/configurations differently, yet both require clear separation:

| Role | Maven | Gradle Java |
|---|---|---|
| Code needed at application runtime | Default/`compile` scope or `runtime` when appropriate | `implementation` or `runtimeOnly` |
| Code solely for testing | `<scope>test</scope>` | `testImplementation` |
| Libraries needed only at test runtime | `<scope>test</scope>` or lifecycle-appropriate declaration | `testRuntimeOnly` |
| Build-time test/stub generation tools | Plugin under `<build><plugins>` | Plugin inside `plugins { ... }` |
| Aligning module versions in the same ecosystem | `<dependencyManagement>` / BOM | BOM via `platform(...)` or dependency management plugin |
| Runner and test lifecycle config | Maven Surefire/Failsafe | Gradle `Test` task, source set/test suite |

For example, `au.com.dius.pact.consumer:junit5` is used to write consumer contract tests and belongs in `test`. There is no reason to bundle Pact consumer test APIs into a production JAR if application code does not need them. The SCC plugin is a separate build tool; it is **not** equivalent to a source-code dependency.

A common misconfiguration:

```kotlin
// DO NOT use by default for libraries meant only for contract tests:
implementation("au.com.dius.pact.consumer:junit5:...")
```

A more appropriate approach:

```kotlin
testImplementation("au.com.dius.pact.consumer:junit5:<PACT_VERSION>")
```

`<PACT_VERSION>` is merely an illustrative placeholder, **not a version downloadable from Maven Central**. When copying into a real build, replace it with a chosen version without keeping angle brackets.

## 3. Choosing Versions: Java, Spring Boot, Pact, and Spring Cloud

Before adding dependencies, confirm four details:

1. **JDK/toolchain:** which Java version does the project use, and do tests run on that same Java?
2. **Spring Boot:** the framework version governs many libraries in the dependency graph, JUnit, and build plugins.
3. **Spring Cloud release train:** SCC belongs to the Spring Cloud ecosystem, so pick a release train compatible with the project's Spring Boot version.
4. **Pact JVM:** `consumer` and `provider` artifacts should use **the same Pact JVM version** within a build or uniformly managed project group.

A sound management approach:

- With Spring Boot, leverage `spring-boot-starter-parent` or the Spring Boot dependency BOM rather than manually pinning every Spring/JUnit library.
- With Spring Cloud Contract, use the **Spring Cloud BOM** chosen for Spring Boot compatibility, or specify a matching SCC version when not using a BOM.
- With Pact JVM, manage a shared `pact.version`/`pactVersion` variable across related Pact modules.
- Keep SCC/Pact **plugin** versions aligned with the libraries they use.
- In CI, record the actually resolved versions; do not rely on uncontrolled dynamic selectors.

**Note:** A Spring Cloud release train version number does not necessarily equal the Spring Cloud Contract version number. Do not copy an arbitrary number into both variables simply because names look similar. If the project uses a newer Spring Boot generation than these examples, consult the compatibility matrix for that exact Spring Boot/Spring Cloud/SCC line.

### Rules for Placeholders in Examples

Values like `REPLACE_WITH_PACT_VERSION`, `REPLACE_WITH_SPRING_BOOT_VERSION`, `REPLACE_WITH_SPRING_CLOUD_TRAIN`, and `REPLACE_WITH_SCC_PLUGIN_VERSION` are **placeholders** that must be replaced before running a build. The goal of these examples is to show where declarations live and how roles split, not to claim dummy versions are valid.

## 4. Maven: Consumer Pact with JUnit 5

The consumer creates Pacts via tests and runs its HTTP client against a mock server. In a Spring Boot app with `pom.xml`, you can declare:

```xml
<properties>
    <java.version>17</java.version>
    <pact.version>REPLACE_WITH_PACT_VERSION</pact.version>
</properties>

<dependencies>
    <!-- Spring Boot parent/BOM manages the test starter version -->
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>

    <!-- Consumer contract tests with JUnit Jupiter -->
    <dependency>
        <groupId>au.com.dius.pact.consumer</groupId>
        <artifactId>junit5</artifactId>
        <version>${pact.version}</version>
        <scope>test</scope>
    </dependency>
</dependencies>
```

This is an **excerpt** of `pom.xml`: the project still needs a valid Spring Boot parent/BOM, production dependencies, and appropriate Maven plugin versions. `spring-boot-starter-test` normally brings JUnit Jupiter and Spring test components. If the project does not use Spring Boot, declare a suitable test framework and JUnit version explicitly.

Consumer Pact JUnit 5 tests typically use elements like:

```java
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "customer-service")
class CustomerContractTest {
    // @Pact creates interactions; @Test invokes client code via MockServer.
}
```

**Dependencies only allow compiling and running tests**; they do not automatically generate contracts. You need actual test methods creating interactions and exercising consumer code. Publishing Pacts to the Broker is a separate workflow step.

### Maven Surefire So JUnit 5 Runs

Maven Surefire runs unit tests and contract tests matching class-name/path conventions. In a project already using a Spring Boot parent, Surefire usually has suitable defaults; however, verify:

- Does the current Surefire version support JUnit Platform/Jupiter?
- Do `*Test` class names or project include rules pick up contract tests?
- Are tests located in `src/test/java` and compiled in `test` scope?
- Does the pipeline accidentally pass `-DskipTests` or skip the module containing tests?

If the project chooses to run contract tests in the `integration-test/verify` phase via Maven Failsafe, configure Failsafe and corresponding `*IT` naming conventions. Do not assume `mvn test` will run tests configured exclusively for Failsafe.

## 5. Maven: Provider Pact and Spring Boot

On the provider, libraries must support verifying a real application against Pact interactions. Example:

```xml
<properties>
    <pact.version>REPLACE_WITH_PACT_VERSION</pact.version>
</properties>

<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>

    <dependency>
        <groupId>au.com.dius.pact.provider</groupId>
        <artifactId>junit5spring</artifactId>
        <version>${pact.version}</version>
        <scope>test</scope>
    </dependency>
</dependencies>
```

Artifact `au.com.dius.pact.provider:junit5spring` provides JUnit 5 integration with Spring in Pact JVM releases supporting that artifact; if the project does not use that Spring integration, consider `au.com.dius.pact.provider:junit5` suited to your test architecture. Choose artifacts based on actual test style rather than adding both just because both have "provider" in their names.

Skeleton provider test example:

```java
@Provider("customer-service")
@PactBroker
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class CustomerProviderContractTest {
    // @BeforeEach configures HttpTestTarget.
    // @State prepares fixtures.
    // @TestTemplate calls PactVerificationContext.verifyInteraction().
}
```

For the test to actually run, add imports, target port, state handlers, Broker configuration, and the test template rather than copying annotations alone.

The provider must verify:

- `@Provider` name exactly matches the provider name in the Pact file.
- Provider states are declared to match `given(...)` on the consumer.
- Tests run against the proper application context and URL, avoiding accidentally calling a stub.
- With multiple consumers, the provider fetches the right Pacts for active versions.
- Verification results are published under a specific provider version if CI relies on the Broker for deployment decisions.

## 6. Gradle Kotlin DSL: Consumer Pact

In the consumer's `build.gradle.kts`, apply the Java or Spring Boot plugin used by the project. The example below shows only the essential parts and assumes `pactVersion` is configured via a stable property.

```kotlin
plugins {
    java
    // Add the Spring Boot plugin if this is a Spring Boot application.
}

val pactVersion: String by project

repositories {
    mavenCentral()
}

dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter")
    testImplementation(
        "au.com.dius.pact.consumer:junit5:$pactVersion"
    )
}

tasks.test {
    useJUnitPlatform()
}
```

Declare `pactVersion` in `gradle.properties` or the project's version catalog mechanism, conceptually:

```properties
pactVersion=REPLACE_WITH_PACT_VERSION
```

When using the Spring Boot plugin/BOM, JUnit Jupiter can inherit its version from that BOM. In a plain Gradle Java project **without a BOM**, supply a valid JUnit Jupiter version and, if needed, a matching JUnit Platform launcher/runtime. Therefore, this excerpt **is not a standalone build for every Java project**.

### A More Self-Contained Version with the JUnit BOM

Without a Spring Boot BOM, you can declare a project-selected JUnit BOM:

```kotlin
val junitVersion: String by project
val pactVersion: String by project

dependencies {
    testImplementation(platform("org.junit:junit-bom:$junitVersion"))
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
    testImplementation("au.com.dius.pact.consumer:junit5:$pactVersion")
}

tasks.test {
    useJUnitPlatform()
}
```

The BOM keeps JUnit modules compatible with each other. Both `junitVersion` and `pactVersion` must be assigned concrete, verified values.

## 7. Gradle Kotlin DSL: Provider Pact

If the provider uses Spring Boot and tests use Pact JVM's Spring integration, dependencies typically look like:

```kotlin
val pactVersion: String by project

dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation(
        "au.com.dius.pact.provider:junit5spring:$pactVersion"
    )
}

tasks.test {
    useJUnitPlatform()
}
```

This template assumes the project already applies Spring Boot plugins/repositories/BOM. When using JUnit 5 `@TestTemplate`, the test task must run via JUnit Platform; otherwise, the provider verification class may never be discovered.

### Where Should Tests Live?

Most simply, place them in `src/test/java`. For larger projects, you can create a separate source set or Gradle JVM test suite for contract tests. When splitting source sets, **the default test suite's `testImplementation` does not automatically supply dependencies to the new source set**; configure inheritance or dependencies on the dedicated configuration and wire that task into the `check` lifecycle.

If CI only runs `./gradlew test` while contract tests live in a `contractTest` task, the pipeline must call the right task or configure `check` to depend on `contractTest`. Separating tasks only helps if the build system actually runs them.

## 8. Maven: Spring Cloud Contract Verifier on the Provider

With Spring Cloud Contract, the provider typically stores contract files under test resources per plugin conventions. The build has two distinct parts:

1. **Verifier dependency** for generating and executing tests.
2. **Maven plugin** to process contract files, generate tests/stubs, and hook them into the build lifecycle.

Condensed Maven configuration example:

```xml
<properties>
    <spring-cloud.version>REPLACE_WITH_SPRING_CLOUD_TRAIN</spring-cloud.version>
    <spring-cloud-contract.version>REPLACE_WITH_SCC_VERSION</spring-cloud-contract.version>
</properties>

<dependencyManagement>
    <dependencies>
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
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-starter-contract-verifier</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>

<build>
    <plugins>
        <plugin>
            <groupId>org.springframework.cloud</groupId>
            <artifactId>spring-cloud-contract-maven-plugin</artifactId>
            <version>${spring-cloud-contract.version}</version>
            <extensions>true</extensions>
            <configuration>
                <testFramework>JUNIT5</testFramework>
                <testMode>MOCKMVC</testMode>
                <baseClassForTests>
                    com.example.contract.ContractVerifierBase
                </baseClassForTests>
            </configuration>
        </plugin>
    </plugins>
</build>
```

This template assumes the project already has a matching Spring Boot parent/BOM. `spring-cloud-dependencies` manages the Contract starter version within the chosen Spring Cloud train; `spring-cloud-contract-maven-plugin` needs a separately configured compatible version if no BOM manages plugins. Choose **a compatible set of versions**, instead of setting `spring-cloud.version` equal to `spring-cloud-contract.version` out of convenience.

`ContractVerifierBase` is a class authored by the provider team, typically configuring Spring tests, MockMvc/RestAssured or HTTP target, and test data. It must exist in test sources under the exact declared name. If the plugin generates tests yet the base class is missing or in the wrong package, test compilation will fail.

### Maven Lifecycle with SCC

Typically:

- The plugin discovers contract files and generates tests.
- Generated tests are compiled and run with the appropriate test framework.
- The provider must return responses fulfilling the contracts.
- The build can create and package stubs for consumers to use.

Inspect which lifecycle phases the plugin actually binds goals to; this can depend on version, `extensions`, and project config. **A successful `mvn package` does not mean all contracts were verified** if the test phase was skipped or the test-generation plugin was never activated.

## 9. Gradle Kotlin DSL: Spring Cloud Contract Verifier

On a provider using Gradle Kotlin DSL, SCC requires **a build plugin** and **a test dependency**. Conceptual template:

```kotlin
plugins {
    java
    id("org.springframework.cloud.contract") version "REPLACE_WITH_SCC_PLUGIN_VERSION"
}

repositories {
    mavenCentral()
}

val sccVersion: String by project

dependencies {
    testImplementation(
        "org.springframework.cloud:spring-cloud-starter-contract-verifier:$sccVersion"
    )
}

tasks.test {
    useJUnitPlatform()
}
```

In a real Spring Boot application, you also need the Boot plugin, application dependencies, JUnit, and compatible Spring Cloud versions. If the project uses `io.spring.dependency-management` or a BOM via `platform`, let the BOM manage the starter's version. Do not declare conflicting version management mechanisms simultaneously.

The SCC plugin creates tasks and configuration blocks for generated tests. Task names, `contracts { ... }` block syntax, test framework, and test modes can vary across plugin versions. Before expanding configuration, agree on:

- Directory storing contracts (per plugin convention or configured `contractsDslDir`).
- Base class for generated tests.
- Test mode: MockMvc or another HTTP target depending on architecture.
- Compatible plugin and verifier starter versions.
- How test generation, test execution, and stub packaging integrate into `check`/pipelines.

**Declaring `testImplementation` alone does not replace applying the SCC Gradle plugin** if the goal is to automatically generate tests and stubs from the contract DSL.

## 10. Consumer Using Spring Cloud Contract Stub Runner

Once the provider has created and published stubs, the consumer can use **Stub Runner** in tests to run a simulated server per the provider's contracts. Maven:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-contract-stub-runner</artifactId>
    <scope>test</scope>
</dependency>
```

Gradle Kotlin DSL:

```kotlin
dependencies {
    testImplementation(
        "org.springframework.cloud:spring-cloud-starter-contract-stub-runner"
    )
}
```

Both templates assume the **Spring Cloud BOM** or an equivalent mechanism manages the artifact version. Otherwise, declare a compatible SCC version explicitly.

The consumer can configure `@AutoConfigureStubRunner` or matching properties to fetch stubs from an internal repository/specific version, then point its HTTP client code at the stub port during tests.

Points to distinguish:

- Stub Runner runs **a simulation** packaged from contracts, helping consumers develop and test sending requests/reading responses.
- Consumer tests with stubs **do not test the real provider**.
- The provider must run tests generated from contracts against the real application.
- The consumer must fetch the right **stub version** per agreement; pulling a dynamic latest version uncontrolled easily makes tests non-reproducible.

For example, a stub artifact in a system using a Maven repository may carry `classifier = stubs`. Versioning, group/artifact naming, classifier, and repository URLs must be consistent across provider, consumer, and the organization's artifact publishing mechanism.

## 11. Separating Plugins from Libraries and Avoiding Overlapping Responsibilities

Some teams see "`pact` plugin", "`pact` JUnit dependency", or "`spring-cloud-contract` plugin" and assume all of them must be added to every module. Distinguish them:

| Component | What It Does | Needed in Every Module? |
|---|---|---|
| Pact consumer JUnit 5 library | Defines/runs consumer contract tests | Only consumer modules writing Pact tests |
| Pact provider JUnit 5/Spring library | Verifies provider with Pact | Only provider modules verifying Pacts |
| Pact Gradle/Maven/CLI publishing capability | Publishes, verifies, or supports contract operations depending on tool | Depends on pipeline organization |
| Pact Broker server | Stores and links contracts/verifications across versions | Shared service, not an application dependency |
| SCC verifier starter | Supports generating/running provider contract tests | Providers running SCC verification |
| SCC Maven/Gradle plugin | Reads contract DSL, generates tests/stubs | Providers needing the generator |
| SCC Stub Runner | Runs stubs in consumer tests | Consumers using SCC stubs |

There is no "single dependency" that automatically handles all contract testing, Broker publishing, environment-based contract selection, and deployment safety. It is a **multi-step connected workflow**, in which build configuration is the first prerequisite.

## 12. Managing Versions with BOMs and Version Catalogs

### Maven BOM

A BOM imported in `dependencyManagement` can manage versions for artifacts within that ecosystem. For example, the Spring Boot BOM manages many Spring libraries, and the Spring Cloud BOM manages certain Spring Cloud artifacts.

However, a BOM does not necessarily manage **all Maven plugin versions** or external dependencies like Pact. For plugins requiring versions, declare them in `<build><plugins>` or the corresponding plugin management mechanism.

### Gradle Version Catalog

With Gradle, a version catalog (typically `gradle/libs.versions.toml`) centralizes coordinates and versions. Illustrative example only, not a file to create in this lesson:

```toml
[versions]
pact = "REPLACE_WITH_PACT_VERSION"
scc = "REPLACE_WITH_SCC_VERSION"

[libraries]
pact-consumer-junit5 = {
  module = "au.com.dius.pact.consumer:junit5",
  version.ref = "pact"
}
pact-provider-junit5spring = {
  module = "au.com.dius.pact.provider:junit5spring",
  version.ref = "pact"
}
scc-verifier = {
  module = "org.springframework.cloud:spring-cloud-starter-contract-verifier",
  version.ref = "scc"
}

[plugins]
spring-cloud-contract = {
  id = "org.springframework.cloud.contract",
  version.ref = "scc"
}
```

When using the catalog in `build.gradle.kts`:

```kotlin
dependencies {
    testImplementation(libs.pact.consumer.junit5)
}
```

Accessor names are generated by Gradle from catalog aliases; projects using different separators or groupings may get different accessors. Version catalogs centralize declaring **desired versions**, yet you still must inspect the actual resolved dependency graph and framework compatibility.

### Dynamic Versions and Snapshots

`1.+`, `latest.release`, or continuously changing snapshots can cause non-reproducible builds: today tests pass, tomorrow the same commit resolves a different build. In CI used for deployment decisions, prefer:

- Pinned versions or reviewed version catalogs.
- Locking dependency/verification metadata when the process demands reproducibility.
- Upgrading versions via tested pull requests, not "silent drift" in production builds.
- If snapshots are unavoidable on development branches, never confuse those results with official release evidence.

## 13. Configuring Repositories and Protecting Credentials

Public libraries are usually downloaded from Maven Central. However, projects may use **internal repositories/proxies** or private artifact repositories for stubs. In Maven, `settings.xml`, mirrors, and credentials are usually configured in the build environment. In Gradle, repositories can be declared in `repositories` or centralized configuration.

Gradle Kotlin DSL example for a repository using credentials from environment variables (illustrative only):

```kotlin
repositories {
    mavenCentral()
    maven {
        url = uri("https://repo.example.org/maven")
        credentials {
            username = providers.environmentVariable("REPO_USER").orNull
            password = providers.environmentVariable("REPO_TOKEN").orNull
        }
    }
}
```

Never place tokens into `build.gradle.kts`, `pom.xml`, or committed contract files. Use CI secret stores or existing credential management mechanisms. Repository configuration for fetching dependencies is **different** from Pact Broker configuration for publishing/verifying contract results.

| Connection Source | What It Holds | Security Point |
|---|---|---|
| Maven Central/proxy | JARs, POMs, plugins | Control repository and artifact origin |
| Internal artifact repository | SCC stubs and internal artifacts | Separate read/write credentials |
| Pact Broker | Pact files, pacticipant versions, verification results | Broker URL, token, publish/verify permissions |
| CI secrets | Tokens and deployment keys | Never expose secrets in code, logs, or artifacts |

## 14. Running Tests in Maven/Gradle: Understanding Each Phase

Illustrative commands for **learners running inside a fully configured project**, not procedures executed while authoring this lesson:

```bash
# Maven: run unit tests and contract tests selected by Surefire
./mvnw test

# Maven: run phases through verify, potentially including Failsafe
./mvnw verify

# Gradle: run the test task
./gradlew test

# Gradle: run checks in the check lifecycle
./gradlew check
```

Ask the right questions after running:

- Did the command exit `0` because **tests passed**, or because zero tests were found?
- How many consumer interactions were written into the Pact file?
- Did provider verification actually run against the real provider?
- Did SCC generate tests from the DSL, and were those generated tests actually executed?
- Did Pact, verification, or stub publishing occur? Publish steps may sit outside `test`/`check`.
- Is CI running the intended profiles, tasks, and monorepo modules?

More trustworthy evidence than a "BUILD SUCCESS" log is execution output showing test counts, test names, application versions, related contracts, and publish statuses when required.

## 15. Mini Example: Same Consumer, Two Tooling Approaches

Scenario: `customer-web` calls `customer-service`:

```http
GET /customers/CUS-42 HTTP/1.1
Accept: application/json
```

Response:

```json
{
  "id": "CUS-42",
  "displayName": "An Nguyen"
}
```

### If Using Pact

- `customer-web` declares Pact consumer tests, mock server, and matching rules.
- Consumer build needs `au.com.dius.pact.consumer:junit5` in test scope/configuration.
- Tests run and generate the Pact file; the pipeline publishes it to the Pact Broker with consumer version.
- `customer-service` needs `au.com.dius.pact.provider:junit5spring` (if using Spring JUnit 5) to verify the real application.
- Provider state prepares `CUS-42`, and the pipeline publishes verification tagged with the provider version.
- Both sides check deployment readiness of the version combination via the Broker workflow.

### If Using Spring Cloud Contract

- Both sides agree on a contract DSL (which may reside in the provider repository).
- `customer-service` uses the SCC verifier and plugin to generate tests and stubs.
- The provider runs generated tests against the real Spring application, then packages and publishes stubs.
- `customer-web` uses the SCC Stub Runner test dependency to fetch the matching stub version and run client tests.
- Pipelines must explicitly track contract/stub versions and provider test evidence, since consuming stubs does not by itself prove the provider implementation is correct.

Both paths require data isolation and compatibility verification. Choosing the right dependencies **only opens the door for testing**; test code, state setup, and pipelines produce the actual evidence.

## 16. Common Configuration Errors

| Symptom | Common Cause | How to Check and Fix |
|---|---|---|
| `@Pact` annotation unrecognized | Missing Pact consumer JUnit 5 dependency or wrong scope | Check dependencies and test imports |
| `@Provider`/`@PactBroker` unrecognized | Missing Pact provider dependency | Use provider artifact matching JUnit 5/Spring |
| JUnit tests do not run | Test runner not using JUnit Platform, wrong test/task name | Check Surefire/Gradle `useJUnitPlatform()` |
| Build passes but no Pact file generated | No Pact tests actually executed, wrong config/output path | Check test report and output Pact artifacts |
| Provider verification calls a stub by mistake | Wrong target URL/port | Check `HttpTestTarget` and runtime environment |
| Provider state is never invoked | `given` and `@State` names mismatch, or state handler unregistered | Compare interaction/state names |
| Cannot connect to Pact Broker | Wrong URL, token, or permissions | Check CI secrets and Broker config |
| Published Pact/verification missing in Broker | Added test library without configuring publish step | Add explicit versioned publish step |
| SCC DSL exists yet no tests generated | Plugin not applied/executed, wrong contracts directory | Check plugin, tasks, and inputs |
| Generated SCC test fails missing base class | Wrong `baseClassForTests` name/package | Create matching test base and configure properly |
| Consumer fails to download SCC stub | Wrong artifact coordinates, classifier, repository, or version | Check publishing metadata and Stub Runner |
| `NoSuchMethodError`/`ClassNotFoundException` | Version conflict across JUnit, Spring, Pact, or transitive libraries | Inspect dependency graph, BOM, and dependency constraints |
| CI build resolves different version than local | Dynamic versions/caches/repositories differ | Pin versions and standardize build environments |
| Contract tests live in separate task yet CI skips them | `contractTest` task not wired into `check`/pipeline | Connect lifecycle or add explicit CI step |

### Why You Should Not "Fix" by Randomly Excluding Dependencies

When conflicts arise, it can be tempting to apply `exclude` to multiple transitive dependencies until the build turns green. That often triggers runtime failures inside tests. Identify **the exact dependency path causing the conflict**, pick versions aligned with the BOM/plugins, and only exclude with verified justification.

In Maven, the dependency tree inspects selected versions. In Gradle, dependency insight and dependency reports reveal the dependency graph. Run these tools only inside an active project with proper permissions; this lesson file itself requires running no build.

## 17. Sample CI/CD Model with Clear Step Responsibilities

```mermaid
flowchart TD
    A["Consumer commit"] --> B["Build + consumer contract test"]
    B --> C["Publish Pact + consumer version"]
    C --> D["Pact Broker"]
    E["Provider commit"] --> F["Build + provider verification"]
    D --> F
    F --> G["Publish verification + provider version"]
    G --> D
    D --> H["Evaluate deployability"]
    H --> I{"Version combination compatible?"}
    I -->|Yes| J["Proceed with release workflow"]
    I -->|No or missing evidence| K["Fix and re-verify"]
```

In an SCC workflow, the typical flow is:

```text
Provider DSL contract
        |
        v
SCC plugin generates provider tests + stubs
        |
        +--> Provider tests run against real app
        |
        +--> Publish versioned stub artifact
                    |
                    v
            Consumer Stub Runner tests
```

Several principles:

- Never mark a deployment safe when **verification is missing** for the version to be deployed.
- Never substitute consumer mock/stub tests for provider verification.
- Never commit Broker or repository tokens.
- Never assume adding a dependency automatically triggers publishing.
- Never trust a dynamic version over a verified commit/version.
- When splitting a pipeline across multiple jobs, preserve build identifiers and artifacts across jobs.

## 18. Practice Exercise: Picking the Right Dependencies

A project has three modules:

- `web-client` calls the customer API and wants to use Pact.
- `customer-service` is a Spring Boot provider that will verify `web-client`'s Pacts.
- `payment-service` is another Spring Boot provider using Spring Cloud Contract and publishing stubs for `checkout-service`.

Choose what should be declared for each module before checking the answers.

| Module | Suggested Dependency / Plugin | Reason |
|---|---|---|
| `web-client` | `au.com.dius.pact.consumer:junit5` in test scope | Generates interactions and runs consumer Pact tests |
| `customer-service` | `au.com.dius.pact.provider:junit5spring` in test scope | Provider verification in Spring/JUnit 5 |
| `payment-service` | SCC verifier test dependency + SCC build plugin | Generates/runs provider tests and packages stubs |
| `checkout-service` | SCC Stub Runner in test scope | Runs tests against `payment-service` stubs |
| Pact Pipeline | Pact & verification publish tooling + Broker config | Links evidence to versions |
| SCC Pipeline | Build/publish stub artifacts with aligned versioning | Lets consumers fetch exact stubs |

Extension questions:

1. If `web-client` adds the Pact JUnit 5 library yet forgets `useJUnitPlatform()` in Gradle, what is the risk? **Tests may not be discovered/run**, depending on runner setup.
2. If `payment-service` has the SCC verifier yet does not apply the generator plugin, what may be missing? **Generated tests/stubs** from the DSL may not be created.
3. If the consumer always downloads the latest stub version, are tests reliably reproducible? **Unlikely**, because the artifact can change between two builds.
4. If Pact provider verification passes yet results are not published with the provider version, can the Broker fully evaluate version combinations? **No**; verification lacks its link to a specific version.
5. When changing a JSON field without editing `pom.xml`, will contract testing automatically detect it? **Only if tests and matching rules cover that field and actually execute.** Right dependencies do not replace right contract design.

## 19. Checklist Before Opening a Maven/Gradle Config PR

- [ ] Clearly identified whether each module acts as **consumer**, **provider**, or both per interaction.
- [ ] Chose Pact or SCC per project workflow; added only needed modules.
- [ ] Contract test libraries reside in `test` scope/`testImplementation` rather than production runtime unless runtime usage exists.
- [ ] SCC build plugin is declared separately from the SCC verifier starter.
- [ ] When using Spring, JDK, Spring Boot, Spring Cloud, and SCC versions are compatible.
- [ ] Related Pact JVM modules share consistently managed versions.
- [ ] JUnit Platform/Surefire/Failsafe/Gradle test tasks actually discover and run contracts.
- [ ] Base class, provider states, and target URL/port for provider tests are properly configured.
- [ ] Plan exists to publish Pacts + verifications or SCC stubs under **explicit versions**.
- [ ] Repository and Pact Broker credentials come from secure environment sources.
- [ ] Pipeline checks test counts and verification evidence instead of relying solely on "BUILD SUCCESS."
- [ ] Release decisions rely on verified version combinations; avoid uncontrolled dynamic versions.

**Takeaway:** In Java/Spring contract testing, **Maven/Gradle determine which libraries and test generation/execution steps run**, not the meaning or correctness of contracts themselves. The Pact consumer dependency helps build interactions, the Pact provider dependency helps verify implementations, and the Pact Broker links contracts and results to versions. Spring Cloud Contract requires coordination across the verifier, test/stub generation plugin, and Stub Runner. When scopes are properly declared, versions are managed consistently, and tests are wired into CI/CD, teams gain a dependable foundation for catching integration-breaking changes.
