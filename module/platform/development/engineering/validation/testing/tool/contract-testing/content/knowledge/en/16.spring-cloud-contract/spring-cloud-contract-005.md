# Configuring the Spring Cloud Contract Gradle Plugin

In a Spring Boot project, writing the contract DSL is only half the work. Teams also need to convert those contracts into **provider verification tests**, run them within the proper Spring test context, produce a **stub artifact** for consumers, and integrate artifacts into the build/release pipeline. The Spring Cloud Contract (SCC) Gradle plugin connects these steps with Gradle so teams can manage contracts as part of the build lifecycle.

This lesson belongs to the **Spring Cloud Contract** chapter of the practical contract testing module in Java/Spring using Pact, Pact Broker, and Spring Cloud Contract. The focus is on provider-side plugin configuration: declaring the plugin and dependencies, placing the contracts directory, choosing JUnit/test mode, configuring the base test class, generating tests, building stub JARs, and integrating publication. The final part explains how consumers consume stubs and what must be controlled in CI/CD.

The objective is to understand clearly **which contracts the plugin reads, where tests are generated, which Spring application context tests run against, and under what coordinates stub artifacts are published**. When those connections are right, API changes can be checked before provider release and consumers can test against stubs derived from the same contracts.

## 1. What does the Spring Cloud Contract Gradle plugin do?

Spring Cloud Contract supports describing contracts using a DSL (Groovy or YAML depending on configuration/version), then uses those contracts to generate artifacts for integration testing.

On the **provider** side, the Gradle plugin typically orchestrates these steps:

1. Read contract definitions from the source directory.
2. Convert contracts into provider verification tests.
3. Add generated test sources to the Gradle test source set.
4. Run tests with Spring Test/MockMvc/WebTestClient or the configured mode.
5. Generate stub mappings and package them into a stub JAR.
6. Attach the stub artifact to a publication so consumers or Stub Runner can download it.

```mermaid
flowchart TD
    A["Contract DSL in src/test/resources/contracts"] --> B["Spring Cloud Contract Gradle plugin"]
    B --> C["generateContractTests"]
    C --> D["Generated provider tests"]
    D --> E["JUnit + Spring test context"]
    E --> F["Provider verification PASS/FAIL"]
    B --> G["verifierStubsJar"]
    G --> H["Stub mappings in stubs JAR"]
    H --> I["Maven/Ivy artifact repository"]
    I --> J["Consumer test using Stub Runner"]
```

| Component | Responsibility |
|---|---|
| Contract DSL | Declares request/response or message interactions |
| Gradle plugin | Reads contracts, configures generators, and creates tasks |
| Generated tests | Verifies provider implementation satisfies contracts |
| Base test class | Provides Spring context, target, and fixtures for generated tests |
| Stub JAR | Contains mappings for consumer tests to call a simulated service |
| Artifact repository | Distributes stubs by group/artifact/version |
| Stub Runner | Downloads and runs stubs in consumer tests |

The plugin **does not write business logic**, create production data, or automatically ensure a database/Kafka test environment is ready. Those belong to the test base class, fixtures, Spring configuration, and CI infrastructure.

## 2. Distinguishing provider and consumer roles

An application can be a provider for one API and a consumer of another. In SCC, the two roles use plugins differently.

| Role | Primary work | Related artifacts/tests |
|---|---|---|
| **Provider** | Owns contracts, verifies implementation, and supplies stubs | Contract DSL, generated provider tests, stub JAR |
| **Consumer** | Uses stubs to verify clients/business flows | Stub Runner, stub dependency, consumer tests |

For instance, `catalog-api` provides `GET /products/{sku}`. The catalog team owns contracts and uses the Gradle plugin to generate provider tests. The `checkout-service` team uses stubs published by catalog to verify its client.

A typical workflow:

- Catalog adds or edits a contract.
- The Gradle plugin generates provider tests.
- Catalog runs tests with a Spring Boot context and verifies the endpoint.
- The build creates a stub JAR and publishes it to an artifact repository.
- Checkout declares the stub dependency and runs consumer tests via Stub Runner.

**Do not confuse an SCC stub JAR with Pact JSON/Pact Broker.** SCC typically distributes stubs via artifact repositories by Maven coordinates; Pact Broker stores consumer Pacts and provider verification records by participant/version. Both models can complement each other, yet their artifacts do not automatically replace one another.

## 3. Adding the plugin to a Gradle build

For a Gradle project using Groovy DSL, declare the plugin in `build.gradle`:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '<spring-boot-version>'
    id 'io.spring.dependency-management' version '<dependency-management-version>'
    id 'org.springframework.cloud.contract' version '<spring-cloud-contract-version>'
}
```

Values in angle brackets are placeholders. Choose compatible Spring Boot, Spring Cloud Contract, Java, and Gradle versions matching your project's release train. Do not copy a version combination from another project without checking your application baseline.

With Gradle Kotlin DSL, the equivalent form is:

```kotlin
plugins {
    java
    id("org.springframework.boot") version "<spring-boot-version>"
    id("io.spring.dependency-management") version "<dependency-management-version>"
    id("org.springframework.cloud.contract") version "<spring-cloud-contract-version>"
}
```

Plugin ID `org.springframework.cloud.contract` is the primary identifier for the Gradle plugin. The plugin version is declared in the plugins block; Spring Cloud Contract runtime/test dependencies must be managed consistently with the same version line.

### 3.1. Managing dependencies via Spring Cloud BOM

A Groovy DSL example:

```groovy
ext {
    set('springCloudVersion', '<compatible-spring-cloud-release-train>')
}

dependencyManagement {
    imports {
        mavenBom "org.springframework.cloud:spring-cloud-dependencies:${springCloudVersion}"
    }
}

dependencies {
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.cloud:spring-cloud-starter-contract-verifier'
}
```

The BOM manages Spring Cloud library versions by release train. However, **the Gradle plugin version and the dependency BOM version are related settings, not the exact same field**. Check the guide for your selected SCC version so the plugin does not generate tests targeting an API different from the verifier dependency on the classpath.

### 3.2. Which dependencies are needed?

| Dependency | When needed |
|---|---|
| `spring-boot-starter-test` | JUnit/Spring Test and Boot test utilities |
| `spring-cloud-starter-contract-verifier` | Provider verification support provided by SCC |
| `spring-boot-starter-web` | Provider uses Spring MVC/Servlet |
| `spring-boot-starter-webflux` | Provider uses reactive WebFlux |
| `spring-cloud-starter-contract-stub-runner` | Consumer tests need to run/download stubs via Stub Runner |
| Database/Testcontainers dependencies | Contract tests need persistence or dependent services |
| Messaging test dependencies | Contracts describe messages and tests need corresponding adapters |

Do not add Stub Runner to a provider simply because the provider uses the SCC plugin; Stub Runner is primarily for **consumer tests**. Also do not add both MVC and WebFlux dependencies if the application uses only one web stack.

## 4. Configuring the contracts block

The plugin exposes the `contracts` configuration block in the Gradle build. Illustrative configuration:

```groovy
contracts {
    testFramework = 'JUNIT5'
    testMode = 'MOCKMVC'
    baseClassForTests = 'com.example.catalog.contract.BaseContractTest'
    contractsDslDir = file('src/test/resources/contracts')
}
```

Common properties:

| Property | Meaning | Notes |
|---|---|---|
| `testFramework` | Generated test framework | E.g., `JUNIT5`; choose per test stack |
| `testMode` | How generated tests call the application | E.g., `MOCKMVC` or `WEBTESTCLIENT` |
| `baseClassForTests` | Fully qualified class name of the base class | Base class must exist in the test source set |
| `contractsDslDir` | Directory containing contract definitions | Must match actual file locations |
| `generatedTestSourcesDir` | Directory for generated test sources, if customized | Keep under build output |
| `packageWithBaseClasses` | Package holding base classes when using mappings | Helps plugin map by contract package |
| `baseClassMappings` | Rules mapping contract groups to different base classes | Useful when multiple API/message groups need separate setup |

Property names, enum values, and exact DSL syntax can differ across SCC major versions. Use reference documentation for your pinned plugin version. In particular, do not assume every property in an example is supported on every version; start with minimal configuration and add mappings as real needs arise.

### 4.1. Choosing the test framework

`testFramework = 'JUNIT5'` suits projects using JUnit Jupiter. When selecting JUnit 5:

- The Gradle test task must use JUnit Platform.
- Base classes and extensions/assertions must be Jupiter-compatible.
- Do not mix generated JUnit 4 runners with JUnit 5 annotations in the same source set.
- Surefire/Gradle Test must actually discover generated tests.

Example:

```groovy
tasks.withType(Test).configureEach {
    useJUnitPlatform()
}
```

If a project still uses JUnit 4 for legacy suites, separate tasks/source sets or a migration plan may be needed. What matters is that tests generated by SCC execute on the right engine.

### 4.2. Choosing test mode per web stack

Common modes in SCC:

| Test mode | Model | When suitable |
|---|---|---|
| `MOCKMVC` | Spring MVC MockMvc | Provider uses Spring MVC and tests run via MockMvc |
| `WEBTESTCLIENT` | Spring WebFlux/WebTestClient | Reactive provider or test setup using WebTestClient |
| `EXPLICIT` | Test base class controls invocation/assertions itself | Project has custom testing needs requiring explicit control |

Exact names and support for each mode must be checked against the plugin version. Do not choose `MOCKMVC` for a WebFlux app just because a tutorial uses it; nor choose `WEBTESTCLIENT` if the test context does not configure WebTestClient properly.

## 5. Placing contract DSL in the source tree

A typical provider project layout:

```text
catalog-api/
├── build.gradle
└── src/
    └── test/
        ├── java/
        │   └── com/example/catalog/contract/
        │       └── BaseContractTest.java
        └── resources/
            └── contracts/
                └── products/
                    └── shouldReturnProduct.groovy
```

`contractsDslDir` points to `src/test/resources/contracts`. Each contract file describes one or more interactions in SCC-supported syntax. Folders can group domains or apply base class mappings.

Simple Groovy contract example:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "should return a product by sku"

    request {
        method GET()
        urlPath("/products/sku-42")
        headers {
            accept(applicationJson())
        }
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            sku: "sku-42",
            price: [
                amount: 89.90,
                currency: "VND"
            ]
        )
    }
}
```

This example describes an HTTP interaction with a JSON response. When the contract is processed, the plugin generates a provider test that calls the endpoint and checks status, headers, and body per the DSL.

### 5.1. Contracts are expectations, not implementation

Contracts should not call repositories directly or depend on internal class structures. They describe externally observable interfaces:

- Method and path.
- Query parameters or request headers/body.
- Response status, headers, and body.
- Matchers for dynamic data.
- Provider state to prepare test data.

If a controller switches from one service class to another without altering HTTP behavior, the contract generally needs no change. If a response field is renamed or its JSON type changes, the contract must reflect the change because consumers may be affected.

### 5.2. Matchers for variable data

A response with a dynamically generated ID can use matchers rather than locking equality. Groovy DSL illustrative example:

```groovy
Contract.make {
    request {
        method GET()
        urlPath("/products/sku-42")
    }

    response {
        status OK()
        body(
            sku: $(consumer(regex('[A-Z0-9-]+')), producer('SKU-42')),
            price: [
                amount: 89.90,
                currency: 'VND'
            ]
        )
    }
}
```

Consumer/producer syntax and matchers must be verified against your exact DSL version. The intent is that consumer tests receive a value matching the matcher, while provider tests use the sample/generated value per the contract. Do not use overly broad regexes that accept invalid formats; do not lock random UUIDs/timestamps with equality if consumers do not depend on specific values.

## 6. Writing the base test class for Spring MVC

With `testMode = 'MOCKMVC'`, generated tests need a base class providing Spring MVC test infrastructure and provider state setup.

Example:

```java
package com.example.catalog.contract;

import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
public abstract class BaseContractTest {

    @Autowired
    protected MockMvc mockMvc;

    @BeforeEach
    void prepareTestData() {
        // Seed fixtures into an isolated test database.
        // Never access the production database.
    }
}
```

Generated test classes can extend the base class per `baseClassForTests`. Annotations and injections must fit the project's Spring Boot/Test version. For generated tests using a MockMvc target, the base class must ensure the endpoints/controllers and security/filters under test are actually loaded.

### 6.1. Why the base class matters

The base class provides dependencies that contract tests need yet contract DSL should not know about:

- Spring application context.
- MockMvc/WebTestClient.
- Test database or repository fixtures.
- Provider state data.
- Fixed Clock/UUID generator when needed.
- Stubs for out-of-scope external services.
- Test authentication principal or security context if required by contracts.

If the base class mocks every service/repository, tests may only verify a controller slice without protecting critical logic. Conversely, using a full database and many external services can make contract suites slow and flaky. The boundary of real vs mocked dependencies should reflect the goal of provider verification.

### 6.2. Provider state and fixtures

A contract may require `given("product sku-42 exists")`. The base class or generated test setup must prepare that state. Specific state callback/fixture mechanisms vary by SCC version and base test organization. Key principles:

1. Fixtures are deterministic and repeatable.
2. Each contract can run independently.
3. Data is isolated from real environments.
4. Cleanup does not interfere with parallel tests.
5. Prepared state is actually used by the endpoint.

Never write contract tests relying on leftover data on a developer's laptop; clean CI may return 404 and fail.

## 7. Configuring for Spring WebFlux

If the provider uses WebFlux, select the matching test mode and base class. Illustrative base class:

```java
package com.example.catalog.contract;

import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.reactive.server.WebTestClient;
import org.springframework.beans.factory.annotation.Autowired;

@SpringBootTest
@AutoConfigureWebTestClient
public abstract class BaseReactiveContractTest {

    @Autowired
    protected WebTestClient webTestClient;
}
```

In Gradle:

```groovy
contracts {
    testFramework = 'JUNIT5'
    testMode = 'WEBTESTCLIENT'
    baseClassForTests = 'com.example.catalog.contract.BaseReactiveContractTest'
    contractsDslDir = file('src/test/resources/contracts')
}
```

This example only applies when your SCC version supports the corresponding mode and the Spring test context configures WebTestClient as expected. If the provider must be verified over a real HTTP server rather than bound to the context, consider integration options supported by your SCC version and add dedicated integration tests. Do not assume WebTestClient in a mock context proves all production network/runtime behaviors.

## 8. Running Gradle tasks provided by the plugin

The plugin creates tasks for generating tests and stub artifacts. Common tasks in an SCC workflow include:

| Task | Purpose |
|---|---|
| `generateContractTests` | Generates provider verification tests from contract DSL |
| `verifierStubsJar` | Packages stub mappings into a JAR |
| `test` | Runs generated tests alongside tests in the configured source set |
| `build` | Runs the build lifecycle, usually including tests per Gradle task graph |
| `publishToMavenLocal` | Publishes configured publications to Maven Local |
| `publish` | Publishes publications per repository/publishing configuration |

Task availability and dependency graphs can vary by plugin version and build setup. Check actual project tasks before putting them into CI; do not assume `build` always produces a stub JAR or publishes artifacts unless the task graph is wired accordingly.

Example sequence on a developer workstation:

```bash
./gradlew generateContractTests
./gradlew test
./gradlew verifierStubsJar
```

Once configuration is confirmed, it can be combined into an invocation matching the build:

```bash
./gradlew clean test verifierStubsJar
```

These are illustrative commands for readers to apply, not commands executed while authoring this lesson. If a project has a separate `contractTest` task, ensure generated sources are wired to that task and test results are collected by CI.

### 8.1. Observe outputs rather than guessing

After running generation, verify:

- Which directory holds generated test sources.
- Package/class names of generated tests.
- Which base class is extended.
- Which contract produced which test.
- Where stub mappings are created.
- Which mappings `verifierStubsJar` contains.
- Whether the build actually executes generated tests rather than merely compiling them.

Generated sources are **build output** and should not be edited directly to fix failures. Edit the contract DSL or base class and regenerate. Even if generated sources are committed under a special policy, keep the DSL/base class as the reproducible source.

## 9. Building and publishing the stub JAR

Consumers typically need stubs to test clients without starting a real provider. The SCC plugin can create a stub artifact from contract definitions, commonly via `verifierStubsJar`.

A stub JAR contains mappings describing requests/responses (or messaging content per supported integrations). Consumer tests use Stub Runner to download the artifact and start a stub server.

Flow:

```mermaid
sequenceDiagram
    participant P as Provider Gradle build
    participant R as Artifact repository
    participant C as Consumer Gradle test
    participant S as Stub Runner

    P->>P: Contract DSL -> generated tests
    P->>P: Verify provider
    P->>P: verifierStubsJar
    P->>R: Publish stubs artifact
    C->>S: Request stub coordinates
    S->>R: Download stub JAR
    R-->>S: Stub mappings
    S-->>C: Local stub endpoint
    C->>S: HTTP request
    S-->>C: Contract response
```

This is the **stub workflow**, not provider verification. Provider verification tests the real application; consumer tests with stubs test the consumer client and logic. Both share the contract as a foundation yet answer different questions.

### 9.1. Artifact coordinates

A stub artifact is typically identified by Maven coordinates:

```text
groupId    = com.example
artifactId = catalog-api
version    = 1.4.0
classifier = stubs
```

Exact coordinates depend on Gradle publications and organizational conventions. Stub versions should align with the corresponding contract/provider release version; never use `latest` or overwrite a published artifact version with different content.

### 9.2. Configuring publication

The project needs an artifact repository (Nexus, Artifactory, or Maven-compatible repository) and a publication configuration to send the created stub JAR to the right coordinates. The SCC plugin/task builds the stub artifact; Gradle's `maven-publish` or the project's publishing mechanism determines how the artifact reaches the repository.

Do not assume running `verifierStubsJar` automatically uploads stubs to a repository. They are two separate steps:

1. **Generate/package:** builds the JAR in the local build.
2. **Publish:** uploads the JAR along with POM/metadata per repository policy.

Before writing specific publication rules, inspect the artifact classifier/task output produced by your actual plugin version; avoid accidentally attaching the main application JAR instead of the stub JAR.

### 9.3. Do not publish stubs from failing tests

If generated provider tests fail, stub artifacts might still technically be produced depending on the task graph. Release policies should enforce **provider verification PASS before publication**. Never publish new stubs as contracts satisfied by the provider if tests have not run or failed.

## 10. Consumers using stubs with Stub Runner

Consumer projects typically add the dependency:

```groovy
dependencies {
    testImplementation 'org.springframework.cloud:spring-cloud-starter-contract-stub-runner'
}
```

Consumer tests can use an annotation to start stubs:

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example:catalog-api:+:stubs:8080",
    stubsMode = StubRunnerProperties.StubsMode.LOCAL
)
class CheckoutCatalogClientTest {

    @Test
    void readsProductFromCatalogStub() {
        // Call CatalogClient against the stub server started by Stub Runner.
    }
}
```

This illustration assumes stub coordinates and port match project configuration. `+` in the version selector chooses versions per Stub Runner rules; in release CI, pin a specific version or use a controlled version strategy to prevent non-reproducible results when newer versions reach the repository.

Stub source modes are chosen by environment:

- **LOCAL:** uses artifacts available in the local Maven repository/cache.
- **REMOTE:** downloads from a configured artifact repository.
- **CLASSPATH:** reads stub mappings already on the classpath (if packaged accordingly).

Exact enum/option names and credential configuration must match your SCC version. Never let tests accidentally call a real production provider simply because Stub Runner failed to download an artifact.

## 11. Separating contract generation from application build concerns

A provider repository may contain multiple contract groups or test suites. Plugin configuration should support:

- Clear, version-controlled **contract DSL directory**.
- **Generated source output** under the build directory.
- **Base classes** per API type or contract group.
- Isolated **provider state** and test fixtures.
- **Stub artifacts** with consistent coordinates.
- **Publication** running only after verification succeeds.
- **Test reports** retained by CI.

A project structure might look like:

```text
src/test/resources/contracts/
  catalog/
    getProduct.groovy
    getAvailability.groovy
  pricing/
    calculatePrice.groovy

src/test/java/
  com/example/catalog/contract/
    CatalogBaseContractTest.java
  com/example/pricing/contract/
    PricingBaseContractTest.java

build/
  generated-test-sources/contracts/
  stubs/
  libs/
```

If contract groups need different setups, use base class mappings as supported by the plugin. For example, contracts under `pricing` need dedicated clock/price fixtures, while `catalog` needs repository fixtures. Each base class should still supply only test infrastructure; never put important business logic inside test setup to replace provider implementation.

## 12. Base class mapping for multiple contract types

When one provider has both HTTP endpoints and messaging contracts, a single base class may not suffice. Mapping by contract package/path can be configured if supported by your plugin version.

Conceptual example:

```groovy
contracts {
    testFramework = 'JUNIT5'
    baseClassForTests = 'com.example.contract.BaseHttpContractTest'

    baseClassMappings {
        baseClassMapping(
            '.*messaging.*',
            'com.example.contract.BaseMessagingContractTest'
        )
    }
}
```

Confirm exact mapping DSL syntax for your plugin version. The idea:

- HTTP contracts use MockMvc/WebTestClient and HTTP fixtures.
- Messaging contracts use message verifiers/producer factories and corresponding fixtures.
- Security contract groups can use a base class setting up test principals/tokens.
- Do not use a WebMvc base class for message tests merely because both reside in the same module.

Wrong base class mappings can let generated tests compile yet hit the wrong target or fail to prepare state. When debugging, check **which base class the generated class extends** before editing contract DSLs.

## 13. Configuring the Gradle plugin in multi-module projects

A project might contain:

```text
platform/
  catalog-api/
  checkout-service/
  pricing-api/
  contract-test-support/
```

Only the **provider module owning contract DSLs and generating provider tests/stubs** needs to apply the SCC Gradle plugin in that workflow. Consumer modules can use the Stub Runner dependency. Shared base classes can live in a test support library module.

### 13.1. Plugin at root or subproject?

Two common approaches:

- Declare the plugin version at the root with `apply false`, then apply it in provider modules.
- Declare directly in the provider module if only one module uses SCC.

Root Groovy DSL example:

```groovy
plugins {
    id 'org.springframework.cloud.contract' version '<scc-version>' apply false
}
```

Provider module:

```groovy
plugins {
    id 'java'
    id 'org.springframework.cloud.contract'
}
```

Do not apply the plugin to every module just because they share a repository; that can create unnecessary tasks/dependencies or misconfigured artifact publications. Plugin versions must be managed consistently across provider modules.

### 13.2. Sharing a convention plugin

If many provider modules share the same testing style, an internal convention plugin can configure:

- Test framework.
- Test mode.
- Contracts DSL directory convention.
- Generated test source directory.
- Common base class.
- Verifier/stub task conventions.
- Publication policy.

Convention plugins should standardize only shared defaults. Modules with WebFlux or message contracts still need explicit overrides. Never hide choices that deeply affect test scope inside conventions invisible to maintainers.

## 14. Remote configurations and contract dependencies

In some organizations, contract DSLs do not live directly in the provider repository but are distributed as dependencies/artifacts. SCC has mechanisms to fetch contracts from dependencies/repositories per supported version configurations.

Before choosing remote contracts, answer:

1. Who owns the contract source?
2. **Which version** of contracts must the provider build verify?
3. What retention and authentication policies does the artifact repository have?
4. Do contract dependencies use immutable versions or dynamic selectors?
5. Will the build remain reproducible when re-run weeks later?

Whether contracts are read from a local source tree or a dependency, generated provider tests must still execute against the real provider implementation. Do not use dynamic dependency versions in release pipelines if content can change without changing the provider build identity.

If a project uses Pact Broker as the source of consumer contracts, do not assume the SCC Gradle plugin can read Pact JSON directly and turn it into SCC DSL. **Pact contracts and SCC contracts are two different formats**; an intentional adapter/migration workflow is needed if conversion is desired.

## 15. Integrating into CI/CD

An SCC Gradle provider pipeline can include:

```mermaid
flowchart TD
    A["Checkout provider commit"] --> B["Resolve Gradle + SCC plugin versions"]
    B --> C["Compile application/test sources"]
    C --> D["Generate contract tests"]
    D --> E["Run JUnit provider verification"]
    E --> F{"All generated tests PASS?"}
    F -->|No| X["Fail build; inspect contract/base class/provider"]
    F -->|Yes| G["Create verifier stub JAR"]
    G --> H["Publish stub artifact with immutable version"]
    H --> I["Consumer CI resolves pinned stub"]
    I --> J["Run consumer tests"]
    J --> K["Release gate and deployment policy"]
```

Critical gates:

- **Generation gate:** plugin reads all contracts and creates generated sources.
- **Compile gate:** base classes, imports, and test framework are compatible.
- **Verification gate:** generated tests run and pass against the provider candidate.
- **Artifact gate:** stub JAR is built from the exact contract/build.
- **Publication gate:** artifact is published under exact coordinates/version.
- **Consumer gate:** consumer uses the selected stub version and tests its client.
- **Deployment gate:** release policy evaluates active dependencies; SCC stub publication does not replace Pact Broker `can-i-deploy`.

### 15.1. Do not publish when generated tests are skipped

A pipeline can exit with code 0 if test tasks are skipped or source sets are disconnected. Verify:

- Generated test count is greater than 0 as expected.
- JUnit reports include tests from SCC generated sources.
- Generation tasks run before test tasks.
- The provider test target is actually invoked.
- The stub JAR contains mappings matching contract definitions.
- Publication steps run only when the verification gate passes.

A green build with **0 generated tests** does not prove the provider implements contracts.

### 15.2. Artifact versioning

Stub artifacts should align with concrete provider/contract release versions. Example:

```text
com.example:catalog-api:1.4.0:stubs
com.example:catalog-api:1.4.1:stubs
```

Never overwrite `1.4.0` with different stub mappings once consumers use that artifact. Consumers need to know which stub version they test against; `+` can be convenient in development yet easily makes CI non-reproducible when newer versions enter the repository.

## 16. Gradle plugin vs Spring Cloud Contract Maven plugin

SCC provides both Maven and Gradle integrations. Choosing the Gradle plugin makes sense when the provider repository already uses Gradle and wants task graphs integrated with the existing build.

| Criterion | Gradle plugin | Maven plugin |
|---|---|---|
| Build definition | `build.gradle`/`build.gradle.kts` | `pom.xml` |
| Plugin ID/config | `org.springframework.cloud.contract` and `contracts {}` | Maven plugin coordinates/configuration |
| Task/goal execution | Gradle tasks such as generate tests/stubs | Maven goals bound to lifecycle |
| Version management | Plugin DSL + dependency management/BOM | Plugin version + dependency management/BOM |
| Multi-module | Root/subproject/convention plugin | Parent POM/module plugin management |
| Stub publication | Gradle publication/artifact repository | Maven deploy/publication lifecycle |
| Consumer Stub Runner | Dependency + test configuration | Dependency + test configuration |

Do not switch build tools merely to use SCC. Choose the plugin matching your current build, pin versions, and keep contract artifacts/versioning consistent.

## 17. Distinguishing Spring Cloud Contract Gradle plugin from Pact JVM

Both generate tests and stubs, yet their workflows differ:

| Aspect | SCC Gradle plugin | Pact JVM |
|---|---|---|
| Common contract source | Groovy/YAML contract DSL owned by provider/team | Consumer tests generate Pact interactions |
| Provider verification | Generated tests from SCC contracts | Pact verifier executes interactions from Pact files |
| Stubs | Stub mappings/JAR from SCC contracts | Pact mock server in consumer tests; different provider/consumer workflow |
| Distribution | Artifact repository/Maven coordinates | Pact Broker for Pacts/versions/verifications |
| Consumer testing | Stub Runner uses stub artifact | Consumer Pact test calls mock server and publishes Pact |
| Release evidence | Build/test/artifact workflow must be organized | Broker verification records and deployment metadata support `can-i-deploy` |

If teams use both, define **which APIs SCC manages and which use Pact**. Never publish an SCC stub JAR expecting it to appear in Pact Broker as a consumer Pact. Never treat passing generated SCC provider tests as Pact provider verification results.

## 18. Common Gradle plugin configuration errors

| Symptom | Common cause | Resolution |
|---|---|---|
| Plugin ID fails to resolve | Wrong plugin portal/repository or version | Check `pluginManagement`/repositories and version |
| `contracts {}` rejects property | DSL property absent in plugin version | Check reference docs for exact version |
| Generated tests do not appear | Wrong `contractsDslDir` or contract files unrecognized | Check folder and contract format |
| Generated tests fail to compile | Mismatched base class/package/framework | Check `baseClassForTests` and test dependencies |
| Tests run yet do not call provider | Wrong test mode/target setup or generated tests skipped | Inspect reports and generated sources |
| MockMvc bean missing | Selected MOCKMVC without AutoConfigureMockMvc/test context | Fix base class and Spring test config |
| WebTestClient not injected | Incompatible reactive test mode/context | Configure WebFlux test target properly |
| Provider state missing data | Fixture did not seed or commit | Isolate and prepare state deterministically |
| Contract test fails with 404 | Wrong route/base path/state | Compare request and provider state |
| JSON matcher too tight | Locked dynamic data with equality | Choose matchers based on consumer needs |
| JSON matcher too loose | Used type matcher for enums/business values | Preserve exact values for business conditions |
| Stub JAR empty/missing mappings | Stub generation task did not read right contract sources | Inspect task outputs and artifact contents |
| Consumer cannot download stub | Wrong coordinates/classifier/version/repository | Inspect published artifact |
| Consumer fetches unstable stub version | Used unpinned dynamic version | Pin version or control selector |
| Build green despite 0 tests | Test task not wired to generated sources or skipped | Inspect task graph/JUnit report |
| Artifact published before verification | Publication task lacks verification gate dependency | Adjust CI/task dependencies |
| Dependency conflict | Incompatible SCC plugin/starter/Boot versions | Align release train and plugin |
| Passes in local CI yet fails remotely | Different Java/Gradle/JDK or repository credentials | Standardize toolchain and secret configs |

### 18.1. Investigating in order

```text
Does the plugin resolve?
  |
  +-- No -> check plugin ID/version/repository
  |
  +-- Yes -> does contractsDslDir contain contracts?
              |
              +-- No -> fix source directory/format
              |
              +-- Yes -> does generateContractTests produce sources?
                           |
                           +-- No -> check DSL/parser/tasks
                           |
                           +-- Yes -> do generated tests compile?
                                        |
                                        +-- No -> base class/dependencies
                                        |
                                        +-- Yes -> does provider verification PASS?
                                                     |
                                                     +-- No -> fixtures/target/API behavior
                                                     |
                                                     +-- Yes -> is verifierStubsJar valid?
                                                                  |
                                                                  +-- No -> stub generation
                                                                  |
                                                                  +-- Yes -> publication/consumer resolution
```

Do not edit contract DSL to fix plugin repository resolution failures. Do not loosen matchers to fix unexecuted test tasks. Separating generation, compilation, verification, stub packaging, and publication locates root causes cleanly.

## 19. Minimal configuration example for an MVC provider

The example below combines plugin, dependencies, contract directory, and base class. Versions are placeholders for the project to select from the compatibility matrix:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '<spring-boot-version>'
    id 'io.spring.dependency-management' version '<dependency-management-version>'
    id 'org.springframework.cloud.contract' version '<scc-version>'
}

ext {
    set('springCloudVersion', '<spring-cloud-release-train>')
}

dependencyManagement {
    imports {
        mavenBom "org.springframework.cloud:spring-cloud-dependencies:${springCloudVersion}"
    }
}

dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.cloud:spring-cloud-starter-contract-verifier'
}

contracts {
    testFramework = 'JUNIT5'
    testMode = 'MOCKMVC'
    baseClassForTests = 'com.example.catalog.contract.BaseContractTest'
    contractsDslDir = file('src/test/resources/contracts')
}

tasks.withType(Test).configureEach {
    useJUnitPlatform()
}
```

Base class:

```java
package com.example.catalog.contract;

import org.junit.jupiter.api.BeforeEach;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.beans.factory.annotation.Autowired;

@SpringBootTest
@AutoConfigureMockMvc
public abstract class BaseContractTest {

    @Autowired
    protected MockMvc mockMvc;

    @BeforeEach
    void setUpContractState() {
        // Prepare isolated test fixtures for provider state.
    }
}
```

Contract file `src/test/resources/contracts/products/shouldReturnProduct.groovy`:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "should return a product by sku"

    request {
        method GET()
        urlPath("/products/sku-42")
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            sku: "sku-42",
            price: [
                amount: 89.90,
                currency: "VND"
            ]
        )
    }
}
```

This is a starter example for an HTTP MVC provider. Real projects must complete provider state fixtures, repository setup, base URL/context paths if applicable, and test assertions. Do not assume adding these three snippets suffices for an API with authentication, database migrations, message events, or complex external dependencies.

## 20. Plugin configuration checklist before CI

- [ ] Plugin ID `org.springframework.cloud.contract` and version are pinned.
- [ ] Spring Boot, Spring Cloud Contract, Java, and Gradle versions form a compatible set.
- [ ] Verifier dependency is managed under the same selected SCC line.
- [ ] Identified which provider modules actually need the plugin.
- [ ] `contractsDslDir` points to the right contract definitions directory.
- [ ] Contract DSL is version-controlled and independent of production data.
- [ ] `testFramework` matches the actual JUnit engine.
- [ ] `testMode` matches Spring MVC/WebFlux or explicit test setup.
- [ ] `baseClassForTests` points to an existing class in the test source set.
- [ ] Base class properly initializes the application context and target.
- [ ] Provider states/fixtures are isolated, deterministic, and run independently.
- [ ] Generated tests appear under build output and run in the Gradle test task.
- [ ] CI checks generated test count, rejecting 0 tests as PASS.
- [ ] Provider verification passes before creating/publishing stubs per release policy.
- [ ] `verifierStubsJar` creates the right stub artifact/mappings.
- [ ] Publication attaches the right group/artifact/version/classifier.
- [ ] Stub artifact versions are never overwritten after consumers use them.
- [ ] Consumers use Stub Runner or an equivalent stub mechanism matching published coordinates.
- [ ] Artifact repository credentials reside in the CI secret store.
- [ ] Multi-module/convention plugins apply only to necessary modules.
- [ ] Do not confuse SCC stub artifacts with Pact JSON/Pact Broker verification records.
- [ ] Generated sources are never hand-edited to change behavior.
- [ ] Test reports and artifacts are retained for build traceability.
- [ ] Database, messaging, security, migration, and deployment checks keep their own test scopes.

## Conclusion

Configuring the Spring Cloud Contract Gradle plugin connects **contract DSL → generated provider tests → Spring test context → stub JAR → artifact publication** into a reproducible build lifecycle. Plugin ID and version must align with Spring Boot/Gradle; the `contracts` block must point to the right contracts directory, pick the JUnit/test mode and base class matching the web stack; provider verification must genuinely execute; and stub JARs must be published under stable coordinates/versions for consumer use.

By separating generation, verification, stub packaging, and publication, teams can determine precisely what a green build proves. Passing provider tests prove the implementation satisfies executed contracts; stub JARs let consumers verify clients independently; artifact repositories distribute stubs by version. The SCC Gradle plugin does not replace Pact Broker or operational checks, yet serves as a solid foundation for managing contracts and provider verification directly within Java/Spring Gradle workflows.
