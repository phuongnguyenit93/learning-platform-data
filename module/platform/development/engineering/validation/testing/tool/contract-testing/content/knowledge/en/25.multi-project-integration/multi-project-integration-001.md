# Organizing Consumers and Providers in a Gradle Multi-Project Build

A microservice system often has multiple applications that both provide APIs and consume one another's APIs. When applications live in the same Gradle multi-project repository, the team can share build configuration, run related tests in a single command, and review contract changes together. However, repository structure must not blur the boundary between consumer and provider.

For example, `order-service` calls an HTTP API of `catalog-service`. Order is the consumer of the contract; catalog is the provider. In a Gradle multi-project build, each service should be a project with its own source sets, dependency graph, test tasks, version, and release process. Consumer tests produce evidence of the requests/responses that order needs. Provider verification runs against catalog's implementation to prove it satisfies those contracts.

**The goal of multi-project organization is to share build mechanics while preserving independence in contracts, testing, and releases.** A consumer should not compile directly against a provider's controllers, internal DTOs, or repositories simply because both projects live in the same build. Communication between them must be verified across the HTTP/message boundary and contract artifacts.

This lesson explains how to organize Gradle settings, module layout, dependency scopes, convention plugins, Pact, and Spring Cloud Contract within the same build; how to orchestrate tasks and artifacts; and how to avoid coupling that makes contract tests pass falsely.

## 1. The consumer/provider model in a single repository

Suppose an e-commerce platform has two services:

- **order-service** receives order creation requests and calls catalog to read product information.
- **catalog-service** provides APIs to look up products and prices.

Both services can live in the same Git repository:

```mermaid
flowchart TD
    R["commerce-platform repository"]
    O["order-service project"]
    C["catalog-service project"]
    B["build-logic project"]
    T["contract-checks task"]

    R --> O
    R --> C
    R --> B
    R --> T
    O -->|"HTTP client / Pact consumer test"| C
    T --> O
    T --> C
```

The arrow between services represents a runtime communication relationship, not a Gradle compile dependency. Order calls catalog over HTTP or a message broker; at build time, the order project does not need to import implementation classes from the catalog project.

In contract testing roles:

| Component | Responsibility |
|---|---|
| Consumer application | Builds requests and handles responses/messages |
| Consumer contract test | Calls the real client against a mock server and describes the interactions needed |
| Pact artifact | Stores the tested consumer interactions |
| Provider application | Executes the real endpoint or message producer |
| Provider verification | Replays interactions against the provider and matches the results |
| Pact Broker | Stores Pacts, verification results, and version/environment metadata |
| Spring Cloud Contract DSL | Describes provider-managed contracts, generates provider tests and stubs |
| Gradle multi-project | Organizes sources, dependencies, tasks, and artifacts across projects |

The same service can be a provider to one service and a consumer of another. Roles are determined per contract relationship, not as a fixed label for the entire application.

## 2. Recommended directory structure

A Gradle multi-project structure might look like this:

```text
commerce-platform/
  settings.gradle.kts
  build.gradle.kts
  gradle/
    libs.versions.toml
  build-logic/
    convention/
      build.gradle.kts
      src/main/kotlin/
        commerce.java-service.gradle.kts
        commerce.consumer-contract.gradle.kts
        commerce.provider-contract.gradle.kts
  order-service/
    build.gradle.kts
    src/main/java/
    src/test/java/
      .../client/
      .../contract/
    src/test/resources/
  catalog-service/
    build.gradle.kts
    src/main/java/
    src/test/java/
      .../contract/
    src/test/resources/
      contracts/
        get-product.groovy
        list-products.groovy
  contract-test-support/
    build.gradle.kts
    src/main/java/
      .../testsupport/
```

The projects serve clear purposes:

- **order-service** contains the consumer application, HTTP client, and consumer-side Pact tests.
- **catalog-service** contains the provider implementation, provider states, Pact verification, or Spring Cloud Contract contracts.
- **build-logic** contains convention plugins to standardize Gradle configuration.
- **contract-test-support** should contain only genuinely shared test utilities, such as neutral fixture builders or test resource startup helpers.

A separate project for contract support is not mandatory. If a helper is used in only one service, place it directly in that service's test source set. Avoid creating a shared project solely to share internal DTOs between consumer and provider.

Pact JSON and Spring Cloud Contract stub artifacts are versioned test data generated or published per release/build. They are not a reason for a consumer to compile against provider sources. Contract artifacts should flow through a Pact Broker or an explicitly versioned repository/artifact channel.

## 3. Declaring a Gradle multi-project build in settings

The `settings.gradle.kts` file defines the projects included in the build:

```kotlin
pluginManagement {
    repositories {
        gradlePluginPortal()
        mavenCentral()
    }
}

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        mavenCentral()
    }
}

rootProject.name = "commerce-platform"

include(
    ":order-service",
    ":catalog-service",
    ":contract-test-support"
)
```

Project paths are derived from the names in `include`. For example, `:catalog-service` is the provider's Gradle project path. This path does not dictate the runtime URL, DNS, deployment name, or service discovery address.

Convention plugins can live in the `build-logic` project as an included build. This separates build logic from service code and applies it consistently. You can declare it in `settings.gradle.kts`:

```kotlin
pluginManagement {
    includeBuild("build-logic")
    repositories {
        gradlePluginPortal()
        mavenCentral()
    }
}
```

Exact plugin resolution configuration depends on how build logic is structured. The main point is that service projects apply convention plugins by ID instead of copying dozens of identical configuration lines.

## 4. Dependency boundaries: consumers must not compile against providers

A direct dependency like the following is usually a sign of flawed design:

```kotlin
// order-service/build.gradle.kts
dependencies {
    implementation(project(":catalog-service"))
}
```

If order imports catalog's controllers, entities, or response classes, the consumer is no longer tested as an independent application. Changes to internal provider classes can break consumer compilation even when the HTTP contract has not changed; conversely, both sides might share the same DTO so tests remain green even when the actual wire format has drifted.

Dependencies should point toward shared libraries with clear boundaries, not from a consumer into a provider application. A more reasonable example, if a truly independent technical library exists, is:

```kotlin
dependencies {
    implementation(project(":shared-observability"))
}
```

However, do not put provider business DTOs or JPA entities into a shared module just to save a few lines of mapping.

### When can a shared schema be used?

A public schema such as JSON Schema or an Avro schema can be managed as a versioned artifact and referenced by both sides. Even then, consumer and provider still need contract verification over the wire representation. Compiling against the same model does not prove the provider serializes correctly or the consumer sends the right request.

Distinguish between:
- Shared technical library: logging, tracing, test utilities.
- Public schema artifact: a versioned format definition.
- Provider implementation model: entities, services, repositories, and internal DTOs.
- Consumer model: data types the client uses for deserialization and decision-making.

The last three groups should not be collapsed into a single shared Java module merely for convenience.

## 5. Consumer project: placing Pact consumer tests alongside the consuming application

In `order-service`, consumer contract tests should live close to the HTTP client they protect. The test must invoke the real client while the Pact mock server provides responses according to the interaction.

Abbreviated build file example:

```kotlin
plugins {
    id("commerce.java-service")
    id("commerce.consumer-contract")
}

dependencies {
    implementation(libs.spring.boot.starter.web)

    testImplementation(libs.spring.boot.starter.test)
    testImplementation(libs.pact.consumer.junit5)
}
```

The `commerce.consumer-contract` convention plugin can configure the Pact JVM test task, Pact output directory, and build metadata. The plugin name is a repository-internal example; the project must implement the corresponding plugin in `build-logic`.

An illustrative consumer test:

```java
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "catalog-service")
class CatalogClientPactTest {

    @Pact(consumer = "order-service")
    RequestResponsePact productLookup(PactDslWithProvider builder) {
        return builder
            .given("product KB-42 exists")
            .uponReceiving("a product lookup")
            .path("/api/products/KB-42")
            .method("GET")
            .willRespondWith()
            .status(200)
            .body(new PactDslJsonBody()
                .stringType("id", "KB-42")
                .stringType("name", "Keyboard"))
            .toPact();
    }

    @Test
    void clientReadsProduct(MockServer mockServer) {
        CatalogClient client = clientFor(mockServer.getUrl());

        Product product = client.findById("KB-42");

        assertEquals("KB-42", product.id());
    }
}
```

This is a conceptual example for Pact JVM JUnit 5; APIs and imports must match the chosen version. The key requirement is that the test calls the real `CatalogClient` and configures its base URL to point to the Pact mock server. Do not directly invoke a response-building helper inside a test and claim the consumer contract has been verified.

The consumer project is responsible for:
- Choosing the interactions the consumer actually needs.
- Verifying request path, query, headers, and body.
- Checking that the client deserializes and handles responses.
- Writing Pact files under the consumer/provider names.
- Tagging Pacts with the consumer version and branch/build metadata.
- Publishing Pacts to the Broker or exporting versioned artifacts.

Consumers should not hand-edit Pact JSON to make provider verification pass. Fix the consumer test so it accurately reflects consumer needs.

## 6. Provider project: verifying the implementation independently

`catalog-service` contains the real endpoints and logic. Provider contract tests must run against the provider application in a test context or an HTTP server started for testing.

Dependency example:

```kotlin
plugins {
    id("commerce.java-service")
    id("commerce.provider-contract")
}

dependencies {
    implementation(libs.spring.boot.starter.web)

    testImplementation(libs.spring.boot.starter.test)
    testImplementation(libs.pact.provider.junit5)
}
```

The provider convention plugin can configure:
- The Pact provider verification task.
- Provider state handlers.
- Provider version derived from commit/build identity.
- Pact Broker connection and credentials from CI secrets.
- Test reporting and verification result publishing.

Provider verification must run against the real catalog implementation. Out-of-boundary dependencies such as a payment sandbox or email service may be stubbed, but do not mock the controller itself or return canned responses in place of the endpoint under verification.

### Provider states must be isolated

Example state handler creating a product fixture:

```java
@State("product KB-42 exists")
void productExists() {
    productFixture.resetNamespace(currentTestRun());
    productFixture.insert(
        currentTestRun(),
        "KB-42",
        "Keyboard"
    );
}
```

This is pseudocode; how state and test runs are linked depends on the Pact JVM provider API. Fixtures must be isolated and cleaned up according to ownership, especially when provider tests run in parallel.

## 7. Spring Cloud Contract: contract DSL belongs to the provider project

When using Spring Cloud Contract, the contract DSL is typically managed in the provider project, for example:

```text
catalog-service/
  src/test/resources/
    contracts/
      product/
        get-product.groovy
      category/
        list-categories.groovy
```

The plugin reads these contracts and generates provider verification tests and stubs according to configuration. The provider project needs a plugin and verifier dependency compatible with the Spring Boot, Spring Cloud release train, JDK, and Gradle versions.

Illustrative build file example:

```kotlin
plugins {
    id("commerce.java-service")
    id("org.springframework.cloud.contract")
}

dependencies {
    testImplementation(libs.spring.boot.starter.test)
    testImplementation(libs.spring.cloud.contract.verifier)
}

contracts {
    testFramework = "JUNIT5"
    baseClassForTests =
        "com.example.catalog.contract.ContractVerifierBase"
}
```

Extension syntax, plugin version, and dependency coordinates must match the release in use. Do not treat the snippet above as copy-paste configuration for every Spring Cloud Contract version.

The consumer project can use Stub Runner to download stub artifacts and test its HTTP client. It does not need a dependency on catalog's source code:

```kotlin
dependencies {
    testImplementation(libs.spring.cloud.contract.stub.runner)
}
```

In a monorepo build, stub artifacts can be published to a local artifact repository or exchanged via versioned task outputs. For CI and multi-repository environments, an artifact repository is the cleaner channel. Ensure the consumer uses the exact stub version rather than automatically pulling an unspecified mutable artifact.

## 8. Dependency scopes within each project

Gradle configurations determine which code sees each dependency:

| Configuration | Used for | Example |
|---|---|---|
| `implementation` | Production code of the service | Spring MVC, HTTP client |
| `api` | Public dependencies exposed for consumer compilation | Only when a library truly provides a public API |
| `runtimeOnly` | Libraries needed only at runtime | JDBC driver in certain setups |
| `testImplementation` | Test sources and test runtime | JUnit, Pact, Spring Boot Test |
| `testRuntimeOnly` | Needed only during test execution | JUnit engine if declared separately |
| `testFixturesImplementation` | Dependencies for a module's test fixtures | Fixture library |

Do not place Pact consumer/provider test libraries in production `implementation`. They exist solely for testing. Likewise, do not let Contract Verifier leak into the service's runtime artifact.

### Use test fixtures selectively

The Gradle Java Test Fixtures plugin can share fixtures across projects. It is useful for neutral data, such as a timestamp builder or a test database startup helper. However, if shared fixtures contain provider entities or consumer DTOs, projects can become coupled.

Share only:
- Domain-neutral test container lifecycle helpers.
- Factories for neutral test data.
- Assertion helpers or test resource utilities.
- Versioned schema samples if they are public contract artifacts.

Do not share implementation classes so that consumer tests call the provider directly.

## 9. Standardizing with convention plugins and a version catalog

Multiple services often share identical settings: Java toolchain, JUnit Platform, test logging, compiler options, dependency constraints, and quality settings. Repeating all of these in every build file leads to drift.

Convention plugins standardize shared rules:

```kotlin
plugins {
    id("java-library")
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
    }
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
    testLogging {
        events("failed", "skipped")
    }
}
```

This is an example of convention logic; production plugins should live in `build-logic` with properly managed plugin dependencies. You can have separate conventions: one for Java services, one for consumer contract tests, and one for provider verification.

A version catalog in `gradle/libs.versions.toml` centralizes dependency names and versions:

```toml
[versions]
springBoot = "4.x.y"
pact = "4.x.y"
springCloudContract = "4.x.y"

[libraries]
spring-boot-starter-web = { module = "org.springframework.boot:spring-boot-starter-web", version.ref = "springBoot" }
spring-boot-starter-test = { module = "org.springframework.boot:spring-boot-starter-test", version.ref = "springBoot" }
pact-consumer-junit5 = { module = "au.com.dius.pact.consumer:junit5", version.ref = "pact" }
pact-provider-junit5 = { module = "au.com.dius.pact.provider:junit5", version.ref = "pact" }
spring-cloud-contract-verifier = { module = "org.springframework.cloud:spring-cloud-starter-contract-verifier", version.ref = "springCloudContract" }
```

The versions in the example are version-line placeholders, not release versions to copy verbatim into a build. In a real project, choose compatible Spring Boot and Spring Cloud release trains, then keep Pact JVM and verifier dependencies consistent. Plugin versions may need to be managed separately in plugin management or convention plugins; version catalog libraries do not automatically manage all plugins.

Do not define a single generic version catalog alias named `contractTest` and mix Pact consumer, Pact provider, and Spring Cloud Contract verifier under it. Alias names should reflect roles clearly so reviewers know which side owns each dependency.

## 10. Do not turn the root project into a home for every service's logic

The root build should orchestrate and set common rules where needed. It should not hold business sources or test fixtures for all services.

A simple root build file:

```kotlin
plugins {
    base
}

tasks.register("contractChecks") {
    group = "verification"
    description = "Runs consumer and provider contract checks."
    dependsOn(
        ":order-service:test",
        ":catalog-service:contractTest"
    )
}
```

The `contractTest` task name is illustrative; the actual task depends on the plugin configured in the provider project. An aggregate task only helps invoke checks in a single command. It does not merge consumer and provider into a single application.

If there is a separate Pact publish task, include it in the graph and configure proper ordering before provider verification when the provider needs to read the newly generated Pact. Merely declaring two tasks as dependencies of a root aggregate does not guarantee ordering between them; Gradle can execute them in parallel if there is no dependency relationship or ordering constraint.

## 11. Orchestrating consumer publish and provider verification

There are two common models.

### Model A — Pact Broker as the exchange channel

The pipeline runs these steps:
1. Run consumer tests in `order-service`.
2. Publish Pacts with consumer version/branch metadata.
3. Run provider verification in `catalog-service`, selecting Pacts according to branch/version/environment policy.
4. Publish the provider verification result.
5. Run a compatibility gate such as `can-i-deploy` before deployment.

If both steps run within the same Gradle build, provider verification must wait for consumer publish to complete when it needs the newly published Pact. You can attach a task dependency to the provider verification task or orchestrate sequential CI stages. If the two services build independently, the CI pipeline uses dependencies between stages/jobs instead of project task paths.

### Model B — Artifact files within the same build

Consumer tests generate Pact JSON into an output directory qualified by version/run ID. Provider verification consumes that artifact as an input. Requirements:
- The output path is an explicit task output.
- The provider task declares the corresponding input dependency.
- The consumer task completes before the provider task.
- Do not share a single mutable file path across multiple builds.
- Record the artifact version and origin.

The file model is useful for local feedback or quick monorepo tests. Pact Broker is better suited for managing version history, branches, verification results, and deployment records across services.

### Do not rely ambiguously on `latest`

If provider verification always fetches the latest Pact regardless of branch, another consumer branch can alter the inputs of the current build. Select Pacts by branch, consumer version, tag, or deployment/release selector according to your organization's policy. Results must be reproducible from build metadata.

## 12. Gradle task graph and release boundaries

A Gradle multi-project build lets you run tasks by project path. For example:

```text
:order-service:test
:catalog-service:contractTest
:contract-test-support:test
:contractChecks
```

The task graph is only a build mechanism. It does not determine:
- Which service gets deployed.
- Whether two services share the same version.
- Whether a consumer change requires releasing the provider.
- Whether a verified Pact means the provider is already deployed.
- Which service owns a contract.

A single build can run tests for both projects while still producing two independent artifacts:
- `order-service:1.8.0`.
- `catalog-service:3.4.2`.

There is no need to bump the catalog service version when modifying only consumer logic if the provider contract remains compatible. Likewise, a provider change does not necessarily require releasing the consumer if the provider still satisfies the contracts in use.

### Avoid version coupling

Do not use a single root version for all services if they release independently. Manage versions per project or derive versions from separate release metadata. A pacticipant version must map to the specific build of each service, not a shared number that fails to distinguish artifacts.

## 13. CI/CD for a monorepo: build the right projects while checking all affected contracts

A pipeline can optimize based on changed paths, but contract verification must account for dependency impact. For example:

- Change in order client code: run order unit tests and consumer Pact tests.
- Change in catalog controller: run catalog unit tests and provider verification.
- Change in contract test support: run consumer/provider tests that use that support module.
- Change in build logic/version catalog: run validation/build tests for affected projects.
- Change in contract DSL: generate and run provider tests, and publish stub artifacts according to policy.

Pipeline diagram:

```mermaid
flowchart TD
    A["Detect changed projects"]
    B["Order consumer tests"]
    C["Publish consumer Pact"]
    D["Catalog provider verification"]
    E["Publish verification result"]
    F["Compatibility gate"]
    G["Build service artifacts"]
    H["Deploy selected service"]

    A --> B --> C --> D --> E --> F --> G --> H
```

This is the conceptual order when provider verification uses the new Pact just published by the consumer. In practice, a provider may verify existing Pacts from the Broker before consumer publish if the goal is to check deployed/released consumers. The pipeline should distinguish two goals:

- **Verify new consumer change:** check newly generated Pacts to see whether the provider satisfies the consumer candidate.
- **Verify provider release:** check the provider candidate against all consumer versions that must be supported.

Do not use a single generic build command without being clear about which case it protects.

## 14. Gradle configuration cache, task isolation, and build performance

A Gradle multi-project build can contain many services; poor build configuration causes every small change to initialize heavy plugins and tasks across the board.

Several principles:
- Use convention plugins to reduce repetitive configuration.
- Declare task inputs and outputs so Gradle up-to-date checks and build cache work properly.
- Do not arbitrarily read environment variables or mutate project state inside task actions.
- Separate contract test generation tasks from test execution tasks.
- Enable parallel project execution only when plugins and tasks have no shared mutable state.
- Avoid having two tasks write to the same output directory.
- Do not contact the Pact Broker or start containers during the configuration phase.
- Put network calls inside task execution with explicit inputs and outputs.

Contract verification may require a network, database, or broker; do not mark a task cacheable if its outcome depends on undeclared external mutable state. If cached incorrectly, the build can skip verification even when the Pact Broker has a new Pact or the provider environment has changed.

### Parallel project execution differs from parallel test execution

Gradle can be configured to execute project tasks in parallel; JUnit can also run test methods in parallel. These are two distinct concurrency layers. One service project may run test methods in parallel while another project is running its verifier. Ports, databases, broker topics, and Pact outputs must be isolated at both layers.

## 15. When to split projects vs. when to split repositories?

Gradle multi-project builds fit well when:
- Services are developed together in a monorepo.
- Teams want to share build logic and a version catalog.
- Cross-service compatibility checks need to run in the same CI.
- Teams retain independent ownership and release cadences.
- Artifacts can be built and published independently.

Splitting repositories may fit better when:
- Source ownership and access permissions differ.
- Services have completely separate lifecycles and release cadences.
- The monorepo build becomes too large or does not need a shared dependency graph.
- Teams do not want to share CI or workspaces.
- Security policies require source separation.

Whether in the same repository or separate ones, the contract boundary does not change: the consumer describes its needs; the provider proves its implementation satisfies them; and the Broker or artifact repository stores versioned evidence.

## 16. Anti-patterns in multi-project contract testing

| Anti-pattern | Why it is dangerous | Better organization |
|---|---|---|
| Consumer compiles against provider project | Implementation coupling; tests no longer cross the boundary | Call the HTTP/message client and verify the contract |
| Sharing provider DTOs/entities in consumer | Internal model changes distort tests | Separate models per service; independent wire contract |
| Putting all contracts in the root project | Loses provider/consumer ownership | Put Pact tests near the consumer, SCC DSL near the provider |
| One root task publishes all Pacts under one version | Version does not reflect each service build | Separate version per pacticipant |
| Provider verifies only `main` branch Pacts | Misses deployed consumers | Select by branch/released/deployed policy |
| Root build forces synchronized releases | One small change drags every service into deployment | Independent artifacts, versions, and deployments |
| Sharing one test database across the whole suite | State leaks and race conditions | Dedicated namespaces, schemas, or containers |
| Using unpinned `latest` stubs | Non-reproducible builds | Pin stub versions or explicit metadata |
| Ignoring generated test count | Green build even when no contract tests ran | Guardrails checking that tests are generated and executed |
| Convention plugin hides dependencies | Reviewers cannot tell which module uses what | Role-clear convention names, documented plugin contracts |

## 17. Examples of right and wrong project dependencies

Suppose there is a neutral test utility module:

```kotlin
// order-service/build.gradle.kts
dependencies {
    testImplementation(project(":contract-test-support"))
}
```

If catalog also uses that helper:

```kotlin
// catalog-service/build.gradle.kts
dependencies {
    testImplementation(project(":contract-test-support"))
}
```

This is a test-only dependency; it does not cause order to compile against catalog or vice versa.

Conversely, do not declare:

```kotlin
// Consumer depends on provider implementation: avoid this.
dependencies {
    implementation(project(":catalog-service"))
}
```

If the goal is to share a contract schema, publish the schema as a separate versioned artifact or use contract files as test inputs. Do not turn a provider application project into a shared model library.

## 18. Managing secrets, credentials, and test environments

Consumer Pact tests generally do not need production credentials to run against a mock server. Provider verification may need credentials to read from the Pact Broker or connect to test dependencies. Grant permissions by role:

- Consumer tests: generate local Pacts; publisher has permission to publish Pacts.
- Provider verifier: read Pacts and publish verification results.
- Release gate: read compatibility/deployment metadata.
- Deployment job: permission to deploy and record deployments per environment.

Do not place Broker tokens in version control or the version catalog. Use a CI secret store and pass them into the task execution environment. Never let task configuration write secrets into build scans, command-line logs, or generated files.

Local developers can run tests against Pact files or a Broker sandbox. CI uses dedicated service identities with least privilege. Services should not share a broad admin token merely because they live in the same repository.

## 19. Interpreting contract test results by project

When a root task fails, you need to know which project and which type of evidence failed.

| Outcome | Interpretation |
|---|---|
| `:order-service:test` fails | Order's unit, integration, or consumer tests failed |
| Consumer Pact generation fails | Consumer interaction or Pact setup error |
| Pact publish fails | Broker credentials, version metadata, or network issue |
| `:catalog-service:contractTest` fails | Provider verifier or Spring Cloud Contract test failed |
| Provider verification finds no Pact | Selector, branch, version, or publish ordering is wrong |
| Provider verification passes but gate fails | Another consumer version may still be incompatible |
| Root aggregate passes with no contract tests | Task graph omits the actual verification task |

CI reports should record:
- Project path.
- Task path.
- Consumer/provider names.
- Consumer/provider versions.
- Branch/environment selector.
- Contract source or Broker reference.
- Test count and outcome.
- Generated artifact/stub version.

Do not conclude contract checks passed solely from the root task exit code if the aggregate task does not include real consumer and provider verification.

## 20. Gradle multi-project review checklist

Before merging build structure changes:

- [ ] Each service has its own Gradle project path and build file.
- [ ] Consumer tests reside in the consumer project.
- [ ] Provider verification resides in the provider project.
- [ ] Spring Cloud Contract DSL belongs to the provider project owning the contract.
- [ ] Consumer does not compile against provider implementation.
- [ ] Pact consumer/provider dependencies are in test scope.
- [ ] Stub Runner is declared only in consumer tests that need it.
- [ ] Contract test support contains only neutral helpers.
- [ ] Plugins/versions are centrally managed while dependency roles remain clear.
- [ ] Each service/pacticipant version is managed independently.
- [ ] Pact artifacts carry immutable version/branch metadata.
- [ ] Provider verification selects Pacts by policy rather than ambiguously pulling `latest`.
- [ ] Task dependencies/ordering ensure consumer publish completes before provider verify when needed.
- [ ] Root aggregate invokes the right tasks and does not skip plugin-generated tests.
- [ ] Task output directories are not written to concurrently by multiple projects.
- [ ] Gradle parallel execution does not create shared mutable resource races.
- [ ] CI changed-project logic still executes relevant contract checks.
- [ ] Broker credentials and deployment permissions are separated by job.
- [ ] Service artifacts/deployments can be released independently.
- [ ] Green builds are backed by corresponding test reports and verification evidence.

## 21. Scenario exercises

### Scenario A — Consumer compiles directly against provider

A developer adds a project dependency from order to catalog in order to use `ProductResponse`. The build passes and unit tests are green.

**Analysis:** The consumer now depends on an internal provider model. Class changes can break compilation even when the HTTP contract remains compatible, or shared classes can prevent tests from catching wire format mismatches. Create a separate consumer model and verify HTTP interactions with Pact.

### Scenario B — Root aggregate runs two tasks in parallel

A root task depends on both consumer Pact publish and provider verification. Provider verification intermittently fails to see the newly created Pact.

**Analysis:** Two aggregate dependencies can run in parallel if there is no ordering edge. Establish an explicit dependency/order between the publish task and provider verification, or split them into sequential CI stages.

### Scenario C — Two services share a single version

Order and catalog both inherit root version `1.4.0`. Only order is modified, yet Pact metadata shows the provider version changed too.

**Analysis:** A shared version blurs artifact identity. Manage versions per service/pacticipant or build identity so the Broker knows exactly which implementation was verified.

### Scenario D — Spring Cloud Contract DSL placed in the consumer project

The team puts Groovy contracts in the order project because the consumer calls catalog endpoints. The plugin generates stubs from that project.

**Analysis:** This blurs ownership and prevents the provider source from owning the contract DSL. If using the Spring Cloud Contract provider-managed model, place the DSL and verifier in the catalog provider project. If using the Pact consumer-driven model, consumer tests generate Pacts and publish them for the provider to verify.

### Scenario E — Shared DTO module causes tests to always pass

Both projects import the same `ProductResponse` class from a `shared-api` module. The provider changes JSON property naming, yet tests only deserialize using the same class and fail to detect it.

**Analysis:** Shared Java types do not prove wire contracts. Assert actual requests and responses across the HTTP boundary and keep internal models independent; if there is a public schema, version it separately.

### Scenario F — Provider verification reads only the latest Pact

A Pact from a feature branch is published after the `main` Pact. Provider CI automatically pulls `latest` and fails intermittently.

**Analysis:** Non-deterministic selectors cause build inputs to shift over time. Select branch, version, tag, or environment explicitly and log the selector in the report.

### Scenario G — Root build passes yet provider verifier does not run

A plugin renames its task after a version upgrade. The root aggregate still depends on the old task or a placeholder task no longer wired to test generation.

**Analysis:** Verify the task graph and test reports rather than looking solely at exit codes. Convention plugins need clear contracts for task names/outputs and guardrails to detect zero generated tests.

## Conclusion

A Gradle multi-project setup helps organize consumers and providers in the same repository, share build logic, and orchestrate contract checks. Still, every service needs its own project boundary, dependency graph, pacticipant version, test sources, and release lifecycle.

Place Pact consumer tests next to the client in the consumer project; place Pact provider verification or Spring Cloud Contract Verifier next to the provider implementation; and exchange contracts via a Pact Broker or versioned artifacts. Use convention plugins and a version catalog to standardize builds, while avoiding compile dependencies from consumers into providers. When the task graph, artifact selectors, and CI ordering are explicitly declared, a monorepo can verify cross-service compatibility while retaining independent releasability.
