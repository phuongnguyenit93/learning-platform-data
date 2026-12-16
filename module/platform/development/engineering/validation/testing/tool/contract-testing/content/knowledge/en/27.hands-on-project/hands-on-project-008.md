# Packaging and Consuming Stubs from a Repository Artifact

In Java/Spring systems with multiple independently released services, consumers often need to test HTTP clients without starting the real provider. Spring Cloud Contract (SCC) supports generating **stub mappings** from Groovy/YAML contracts, packaging them into a distributable artifact, and letting consumers fetch and run them via **Stub Runner**.

This workflow turns stubs from local fixture files into versioned deliverables with clear provenance. The provider team builds the stub artifact from contract sources, verifies the provider implementation, packages it, and publishes it to a Maven-compatible repository. The consumer team selects the exact artifact version, configures Stub Runner to download it, and calls the real HTTP client against the stub server.

Distinguish three activities:

- **Generate/package:** create stub mappings and the JAR from contract sources.
- **Verify provider:** run generated provider tests against the real implementation to confirm the provider satisfies the contract.
- **Publish/consume:** distribute the artifact to a repository and fetch a specific version inside consumer tests.

A stub JAR can be produced even if provider verification did not run or failed, depending on the build lifecycle. Therefore, the publication pipeline must enforce a quality gate requiring provider verification to PASS before publishing the artifact as a verified stub.

This lesson belongs to the **Hands-on Project** chapter of the Java/Spring contract testing module using Pact, Pact Broker, and Spring Cloud Contract. We move from contract sources to the stub JAR, repository, consumer tests using Stub Runner, CI/CD, credential security, and common troubleshooting.

## 1. Overall Architecture

Consider Inventory Service as the provider and Order Service as the consumer. Inventory Service exposes a reservation creation API. Order Service needs to test its HTTP client without starting the provider in every consumer build.

```mermaid
flowchart TD
    A[Provider source + SCC contracts] --> B[Generate provider tests]
    A --> C[Generate stub mappings]
    B --> D[Run tests against real provider]
    D --> E{Verification PASS?}
    E -->|No| X[Block release]
    E -->|Yes| F[Package stub JAR]
    C --> F
    F --> G[Scan + provenance + version]
    G --> H[Publish Maven artifact]
    H --> I[Consumer CI / Stub Runner]
    I --> J[Start versioned stub server]
    J --> K[Real consumer HTTP client]
    K --> L[Consumer assertions]
```

SCC uses the same contract source to produce two outputs with distinct roles:

| Output | Who uses it | Purpose |
|---|---|---|
| Generated provider tests | Provider CI | Calls provider implementation and compares responses to the contract |
| Stub mappings/JAR | Consumer CI | Simulates the provider boundary to test consumer clients |

Stub Runner resolves artifacts via Maven coordinates, starts the stub server, and manages its lifecycle during tests. For HTTP stubs, the runtime is typically backed by WireMock. Consumers do not need to manually copy mapping JSON files into every repository.

## 2. Selecting Contracts as the Source for Stubs

Example Groovy contract for the reservation creation API:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description 'Create a reservation for an order'

    request {
        method POST()
        url '/api/reservations'

        headers {
            contentType(applicationJson())
            accept(applicationJson())
        }

        body(
            orderId: 'ord-test-801',
            sku: 'SKU-TEST-801',
            quantity: 2
        )
    }

    response {
        status CREATED()

        headers {
            contentType(applicationJson())
            header(
                'Location',
                '/api/reservations/res-test-801'
            )
        }

        body(
            reservationId: 'res-test-801',
            status: 'RESERVED',
            quantity: 2
        )
    }
}
```

The contract describes an interaction needed by the consumer: a `POST` request with a JSON body, HTTP `201` response, `Content-Type`, `Location`, and JSON body. SCC uses this contract to generate a stub mapping. When the consumer sends a matching request, the stub returns the defined response.

The data in this example is synthetic. Contract/stub artifacts can be stored in repositories and shared across multiple teams, so never include access tokens, passwords, customer emails, or real production payloads.

### 2.1. Contracts Must Be Specific Enough for Consumers

Before publishing, examine what the consumer actually depends on:

- Method and path.
- Query parameters if any.
- `Content-Type` and `Accept`.
- Request body fields/types.
- Response status.
- Headers such as `Location`, `ETag`, or `Retry-After` if used by the client.
- Response body fields/types.
- Important error scenarios.
- Matching rules for dynamic IDs/timestamps.

Do not cram the entire API schema into every stub if the consumer needs only a subset. Contracts must protect essential interactions while avoiding unnecessary coupling.

## 3. Provider Project Structure

A common layout:

```text
inventory-service/
  src/
    main/
      java/
        com/example/inventory/
    test/
      java/
        com/example/inventory/contracts/
          ContractTestBase.java
      resources/
        contracts/
          reservations/
            createReservation.groovy
            reservationNotFound.groovy
  build.gradle
```

The SCC plugin is typically configured to read contracts from the provider's test resources. Exact paths can be customized; do not treat this convention as mandatory for every build.

The provider project should maintain:

- Contract sources and review history.
- Base class / provider state setup.
- Generated provider test sources in build output.
- Plugin/dependency versions pinned or managed via BOM.
- Stub artifact packaging configuration.
- Artifact repository publication configuration.

Generated Java sources and stub mappings are build outputs. Never edit generated files by hand; alter behavior via contract sources, plugin config, or the provider test base.

## 4. Provider Verification Before Releasing Stubs

A contract can generate stubs without proving the provider implementation satisfies the contract. Therefore, provider CI must execute generated tests against the real provider boundary.

Base class example for Spring MVC/`MockMvc`:

```java
package com.example.inventory.contracts;

import io.restassured.module.mockmvc.RestAssuredMockMvc;
import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
public abstract class ContractTestBase {

    @Autowired
    private MockMvc mockMvc;

    @BeforeEach
    void configureMockMvc() {
        RestAssuredMockMvc.mockMvc(mockMvc);
    }
}
```

Generated tests must call the real controller/HTTP boundary inside the Spring test context. The base class may prepare database fixtures or provider states using synthetic data, but must not mock the entire controller/service to blindly return the contract's JSON.

Publication policy should distinguish:

1. Contracts parsed.
2. Generated tests produced.
3. Generated tests compile.
4. Generated tests actually execute.
5. All required scenarios PASS.
6. Stub JAR packaged.
7. Artifact scanned and published.

**Never use "stub JAR exists" as proof that provider verification PASSED.**

## 5. Gradle: Generating and Packaging the Stub JAR

With Gradle, the SCC plugin supplies tasks to generate provider tests and package stubs. In many Gradle plugin setups, the packaging task is named `verifierStubsJar`; exact task names and wiring can vary by SCC version.

Illustrative configuration skeleton:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot'
    id 'org.springframework.cloud.contract'
    id 'maven-publish'
}

dependencies {
    testImplementation(
        'org.springframework.cloud:spring-cloud-starter-contract-verifier'
    )
}

contracts {
    baseClassForTests =
        'com.example.inventory.contracts.ContractTestBase'
}
```

This example illustrates structure only. A real project must declare plugin versions, Spring Cloud dependency management, JDK/toolchain, and compatible test frameworks.

You can declare publication for the stub artifact if the plugin/build configuration does not automatically register publications as your project requires. Conceptual structure:

```groovy
publishing {
    publications {
        stubs(MavenPublication) {
            artifact(
                tasks.named('verifierStubsJar')
            ) {
                classifier = 'stubs'
            }
        }
    }

    repositories {
        maven {
            name = 'contracts'
            url = uri(
                'https://artifacts.example.test/repository/contracts'
            )
            credentials {
                username = providers
                    .environmentVariable('ARTIFACT_REPO_USER')
                    .orNull
                password = providers
                    .environmentVariable('ARTIFACT_REPO_TOKEN')
                    .orNull
            }
        }
    }
}
```

This illustrates the publication model; check whether your SCC plugin version already creates a `MavenPublication`, classifier, or stub artifact task to avoid duplicate registration. Also confirm that the published artifact is the stub JAR with classifier `stubs`, not the regular application JAR.

### 5.1. Inspecting Artifacts Before Publishing

Before uploading, verify:

- Artifact extension is JAR.
- Classifier is accurately `stubs`.
- Coordinates have the exact `groupId`/`artifactId`/`version`.
- JAR contains stub mappings generated from contract sources.
- No unexpected files are included.
- Artifact came from the right provider commit/contract revision.
- Provider verification report ties to the same build inputs.

Build output paths and task names change across plugin versions. Use your current build output/logs as the authoritative source rather than hard-coding a path copied from another project.

## 6. Maven: Building the Stub Artifact Alongside the Provider Version

With Maven, the SCC Maven plugin can generate provider tests and stub mappings. Plugin goals/executions attach to lifecycles based on version and configuration. A skeleton configuration:

```xml
<build>
  <plugins>
    <plugin>
      <groupId>org.springframework.cloud</groupId>
      <artifactId>spring-cloud-contract-maven-plugin</artifactId>
      <extensions>true</extensions>
      <configuration>
        <baseClassForTests>
          com.example.inventory.contracts.ContractTestBase
        </baseClassForTests>
      </configuration>
    </plugin>
  </plugins>
</build>
```

Verifier dependency in `test` scope:

```xml
<dependency>
  <groupId>org.springframework.cloud</groupId>
  <artifactId>spring-cloud-starter-contract-verifier</artifactId>
  <scope>test</scope>
</dependency>
```

Plugin and dependency versions must align with the Spring Boot/Spring Cloud release train. Packaging typically attaches a stub artifact with classifier `stubs`, though exact attachment behavior and stub generation goals must be verified for your plugin version.

A Maven release pipeline can run the lifecycle from `clean` through `verify` first, then deploy verified artifacts. Ensure the deploy job uses the exact source/build outputs and never skips tests via flags such as `skipTests` or `maven.test.skip`.

### 6.1. Distinguishing the Application JAR from the Stub JAR

A provider project can emit:

- Application JAR: runs Inventory Service.
- Test reports / generated tests: provider verification evidence.
- Stub JAR: contains mappings used by consumers.

These three outputs may share a version without sharing contents or purpose. Consumer Stub Runner needs the appropriate artifact classifier, typically `stubs`, rather than the application JAR.

## 7. Maven Coordinates of a Stub Artifact

A Maven artifact is identified by:

- `groupId`
- `artifactId`
- `version`
- `classifier` (if present)
- `extension`

Example:

```text
groupId:    com.example
artifactId: inventory-service
version:    4.2.0
classifier: stubs
extension:  jar
```

Consumers reference the artifact as:

```text
com.example:inventory-service:4.2.0:stubs
```

These coordinates are illustrative. Group/artifact/version names must follow organizational naming policy. The version must identify the exact provider/contract revision that produced the stub.

### 7.1. Never Use Floating Versions in Reproducible Builds

Version forms such as `+`, `latest`, or mutable snapshots can cause the same consumer commit to download different stubs across runs.

In releases and CI gates, prefer pinned immutable versions:

```text
com.example:inventory-service:4.2.0:stubs
```

If the team uses commit SHAs as versions, keep valid Maven formatting and consistent conventions. Never overwrite the same version with new contents. When contracts change, publish a new version.

## 8. Publishing to a Maven-Compatible Repository

Stub artifacts can be stored in:

- An internal Maven repository.
- Nexus/Artifactory or an equivalent service.
- GitHub Packages / GitLab Package Registry when Maven format is supported.
- Local Maven repository for development.
- Organization-managed proxy/cache repositories.

In provider CI, publication typically follows provider verification and artifact inspection. A published artifact must trace back to provider version, contract revision, build ID, and digest.

Example release metadata:

```text
Provider: InventoryService
Provider commit: 82d9b17c...
Contract revision: 4f2c301a...
SCC version: pinned-compatible-version
Provider verification: PASSED
Generated tests executed: 8
Generated tests failed: 0
Stub coordinates: com.example:inventory-service:4.2.0:stubs
Artifact digest: sha256:<computed-digest>
```

These values are illustrative. Never include credentials or personal data in metadata.

### 8.1. Local Repository vs. Remote Repository

During development, the provider can install the artifact into the local Maven repository for consumers to test:

- Gradle: local Maven publication or `publishToMavenLocal` if configured.
- Maven: `mvn install` with configured lifecycle/plugins.

The consumer runs Stub Runner in `LOCAL` mode to look up the artifact in the local Maven cache/repository.

In CI and team integration, use a remote repository with exact versions, separated read/write permissions, and retention policies. The local repository serves only a single machine/build environment; it is not a reliable artifact-sharing channel across developers.

## 9. Configuring Stub Runner in the Consumer Project

The consumer needs the Stub Runner dependency matching the Spring Cloud Contract version. Example Maven test dependency:

```xml
<dependency>
  <groupId>org.springframework.cloud</groupId>
  <artifactId>spring-cloud-starter-contract-stub-runner</artifactId>
  <scope>test</scope>
</dependency>
```

Gradle:

```groovy
dependencies {
    testImplementation(
        'org.springframework.cloud:spring-cloud-starter-contract-stub-runner'
    )
}
```

Versions should be managed via the Spring Cloud BOM/dependency management compatible with both the provider artifact and the consumer stack. Do not mix a newer Stub Runner version arbitrarily with stub artifacts produced by an incompatible SCC line.

### 9.1. Annotation-Based Configuration

Consumer test example:

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example:inventory-service:4.2.0:stubs",
    stubsMode = StubRunnerProperties.StubsMode.LOCAL
)
class InventoryClientStubTest {
    // Consumer test calls InventoryHttpClient.
}
```

`LOCAL` requires the artifact to exist in the local Maven repository/cache used by Stub Runner. To fetch from a remote Maven repository, use `REMOTE` mode and configure the repository root and appropriate credentials.

Exact coordinates and enum/APIs must match your SCC Stub Runner version. Do not use `+` in release tests when reproducibility is required.

## 10. Calling the HTTP Stub via the Stub Runner-Assigned Port

Stub Runner starts a server for the resolved artifact. The consumer client needs that port.

You can inject the port with `@StubRunnerPort`:

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example:inventory-service:4.2.0:stubs",
    stubsMode = StubRunnerProperties.StubsMode.LOCAL
)
class InventoryClientStubTest {

    @StubRunnerPort("inventory-service")
    int inventoryPort;

    @Test
    void createsReservationAgainstVersionedStub() {
        RestClient restClient = RestClient.builder()
            .baseUrl("http://localhost:" + inventoryPort)
            .build();

        InventoryHttpClient client =
            new InventoryHttpClient(restClient);

        ReservationResponse response = client.reserve(
            new ReservationRequest(
                "ord-test-801",
                "SKU-TEST-801",
                2
            )
        );

        assertThat(response.status()).isEqualTo("RESERVED");
        assertThat(response.reservationId())
            .isEqualTo("res-test-801");
    }
}
```

This example illustrates an HTTP stub. The identifier in `@StubRunnerPort` must match the service/artifact ID managed by Runner per your version. You can configure port ranges to prevent collisions. In real projects, keep `InventoryHttpClient` as the production implementation and replace only the base URL with the stub endpoint.

### 10.1. Verify Both Request and Response

Do not assert only the response object. Ensure:

- The client sends the exact method/path.
- `Content-Type`/`Accept` headers match.
- Request body data types match.
- The stub mapping matched the interaction.
- The client deserializes status/headers/body accurately.
- The result flows into consumer business logic.

If the stub returns `201` yet the client sent a bad body ignored by an overly broad mapping matcher, the test can still pass falsely. Matching rules should be strict enough for fields the consumer actually commits to.

## 11. Using Stub Runner REMOTE in CI

In CI, artifacts are typically fetched from a remote repository. The annotation can be configured as:

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example:inventory-service:4.2.0:stubs",
    stubsMode = StubRunnerProperties.StubsMode.REMOTE,
    repositoryRoot =
        "https://artifacts.example.test/repository/contracts"
)
class InventoryClientRemoteStubTest {
}
```

Property names and how repository root is supplied can vary by SCC version; they can also be configured via properties instead of annotations. What matters is that Stub Runner accesses the right Maven repository and fetches the right classifier/version.

Common properties used in Stub Runner configuration include:

```properties
stubrunner.ids=com.example:inventory-service:4.2.0:stubs
stubrunner.stubs-mode=REMOTE
stubrunner.repository-root=https://artifacts.example.test/repository/contracts
```

If the repository requires authentication, supply credentials through a secret store / CI environment using mechanisms supported by your Stub Runner version. Never hard-code usernames or passwords into source code, annotations, or test reports.

### 11.1. Repository Root and Maven Repository Configuration

Consumer build tools may have repository configurations for resolving normal dependencies, while Stub Runner separately needs to know where to fetch stub artifacts. Verify both layers:

1. Can the build tool resolve the Stub Runner dependency?
2. Can Stub Runner access the repository containing the provider stub artifact?

A successful project build does not automatically prove Stub Runner fetched the right stub. Inspect resolution logs, coordinates, and selected versions.

## 12. Configuring Credentials Securely

Never put tokens in:

- `build.gradle` or `pom.xml`.
- Groovy/YAML contracts.
- `@AutoConfigureStubRunner` annotations.
- Committed properties files.
- Shell command lines echoed to logs.
- Stub JARs or generated metadata.

Gradle publications can read credentials from environment variables:

```groovy
credentials {
    username = providers
        .environmentVariable('ARTIFACT_REPO_USER')
        .orNull
    password = providers
        .environmentVariable('ARTIFACT_REPO_TOKEN')
        .orNull
}
```

Maven can use a `settings.xml` generated or injected by CI at runtime with a server ID matching the repository ID. Never commit settings files containing real tokens.

Permissions should be separated:

| Identity | Permissions |
|---|---|
| Provider verification job | Read dependencies/contracts; no publish rights when stages are split |
| Stub publisher | Write only to the required repository/namespace |
| Consumer CI | Read-only access to stub artifacts |
| Local developer | Read-only or publish snapshots to an isolated namespace |
| Repository administrator | Administer repository via dedicated workflow |

Prefer short-lived credentials or workload identity when supported by the platform. When static tokens are used, restrict scope and lifetime and maintain rotation/revocation processes.

## 13. Verify-Before-Publish: Placing the Gate Properly

A provider pipeline can split stages:

```text
1. Checkout provider commit and contract revision.
2. Resolve pinned JDK/Spring/SCC toolchain.
3. Discover and parse contracts.
4. Generate provider verification tests.
5. Compile generated tests and base class.
6. Execute all required tests against provider implementation.
7. Fail on missing/zero expected tests or unexpected skips.
8. Package stub mappings/JAR from the same revision.
9. Scan artifact and calculate digest.
10. Publish immutable stub version using trusted identity.
11. Record provenance and publication result.
```

Some plugins may package stubs before provider tests finish. That is harmless while the artifact remains in the local build workspace; the publication stage must depend on a `PASS` verification outcome.

Do not rely merely on task ordering like "run A before B if both happen to execute." Publish requires a **hard dependency/gate** so it cannot execute when verification is skipped or fails.

### 13.1. How Can the Gate Be Bypassed?

- CI passes `-DskipTests` or `-Dmaven.test.skip=true`.
- Gradle `check` task excludes generated provider tests.
- Test framework fails to discover generated classes.
- Contract discovery yields `0` yet the pipeline stays green.
- Publish job runs independently without requiring the verification job.
- Publish job checks out a newer branch rather than the exact verified commit.
- Artifact is packaged from cache or build outputs of another commit.
- Test failures are ignored via `continue-on-error`.
- Stub artifact overwrites the same version.

The gate must verify that tests actually ran on the exact provider commit and contract revision.

## 14. Versioning and Immutability of Stub Artifacts

A stub artifact is a dependency of consumer tests. Treat it like any versioned dependency:

- Every version maps to one provider build and contract revision.
- Artifacts sharing a version never change contents.
- Consumers pin explicit versions.
- CI reports record coordinates and digests.
- Source commits and contract revisions are traceable.
- When contracts change, create a new artifact version.

Example version schemes:

```text
4.2.0
4.2.1
4.3.0
82d9b17c (commit-derived build version)
```

Semantic versioning fits teams with release discipline. Commit-derived versions fit continuous builds when repository-compatible and traceable. Snapshots may be used during development, but should not be pinned as release-gate dependencies.

### 14.1. Never Republish Different Content Under the Same Version

Once `4.2.0:stubs` has been consumed, never overwrite the artifact with new mappings. If the contract needs fixes, publish a new version and update consumer dependencies with review. Repository policy should forbid redeploying release versions.

## 15. Provenance: Consumers Need to Know Where Stubs Came From

A stub JAR can be downloaded from a repository, yet consumers need to know which build produced it.

Useful metadata:

| Field | Example |
|---|---|
| Provider | `InventoryService` |
| Provider commit | `82d9b17c...` |
| Contract revision | `4f2c301a...` |
| SCC plugin version | Pinned version |
| JDK/build tool | Toolchain versions |
| Verification status | `PASSED` |
| Generated tests | `8` executed, `0` failed |
| Coordinates | `com.example:inventory-service:4.2.0:stubs` |
| Artifact digest | `SHA-256` |
| Publisher | CI identity |
| Build ID/time | Pipeline identifier |

You do not need to embed everything inside the JAR. You can store build metadata, attestations, or CI reports linked to the artifact digest. Never store secrets or PII.

Signatures and digests verify origin and integrity, yet do not replace test evidence. A signed artifact can still be built from contracts that never underwent provider verification.

## 16. Consumer Tests Must Invoke the Real Client

A test can load Stub Runner successfully yet never hit the stub if the client bean is mocked or its base URL is misconfigured.

Consumer tests must:

1. Have Stub Runner resolve the artifact version.
2. Start the stub server.
3. Obtain the right port/base URL.
4. Inject or instantiate the production HTTP client.
5. Send requests from the client to the stub server.
6. Have stub mappings match requests.
7. Deserialize responses in the client.
8. Assert business outcomes.

Never mock the HTTP client itself in tests intended to prove the client contract. Service unit tests with mocked clients remain valuable, yet belong to a different test layer.

### 16.1. Base URL Configuration for Spring Beans

In Spring Boot, the client can be configured via properties:

```java
@ConfigurationProperties(prefix = "inventory")
public record InventoryProperties(URI baseUrl) {}
```

And a bean factory:

```java
@Bean
InventoryHttpClient inventoryHttpClient(
        InventoryProperties properties) {

    RestClient restClient = RestClient.builder()
        .baseUrl(properties.baseUrl().toString())
        .build();

    return new InventoryHttpClient(restClient);
}
```

In tests, inject the dynamic base URL from Stub Runner into the context via test property sources, context initializers, or dedicated test configuration before the bean is instantiated. Do not create the client bean first and mutate properties afterward; an already-created singleton will not change its endpoint automatically.

## 17. Using Stub Runner for Multiple Providers

One consumer may call several providers. For instance, Order Service calls Inventory Service and Payment Service. You can declare multiple stub artifacts:

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = {
        "com.example:inventory-service:4.2.0:stubs",
        "com.example:payment-service:2.8.1:stubs"
    },
    stubsMode = StubRunnerProperties.StubsMode.LOCAL
)
class OrderServiceContractTest {
}
```

Configure separate port/service mappings for each provider. Never let two stub servers share a port or let a client point to the wrong endpoint.

With multiple stubs, independent version management may cause consumer tests to combine provider contracts from different release windows. That is normal when test cases simulate such combinations, provided CI reports record each exact artifact version.

## 18. Triggering Message Stubs for Messaging Contracts

SCC Stub Runner is not limited to HTTP. For messaging contracts, stub artifacts can carry message stubs/labels so consumer tests can trigger contract messages.

Conceptual example:

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example:inventory-service:4.2.0:stubs",
    stubsMode = StubRunnerProperties.StubsMode.LOCAL
)
class ReservationEventConsumerTest {

    @Autowired
    StubTrigger stubTrigger;

    @Test
    void consumesReservationCreated() {
        boolean triggered =
            stubTrigger.trigger("reservation-created");

        assertThat(triggered).isTrue();

        // Verify consumer updated order state.
    }
}
```

Trigger APIs and messaging verifiers/binders depend on your SCC version and messaging integration. Tests must ensure listeners/bindings are ready before triggering messages, then wait for asynchronous processing to complete.

A stub trigger is not a real Kafka or RabbitMQ broker. It delivers sample messages from the contract artifact to the consumer, without proving partitioning, exchange routing, acknowledgments, offsets, retries, DLQs, or broker persistence.

## 19. Local Workflow: Provider Publishes Locally, Consumer Resolves Locally

A local iteration loop can look like:

1. Provider updates contract source.
2. Provider runs generator and provider verification per build lifecycle.
3. Provider packages stub JAR.
4. Provider installs/publishes artifact to the local Maven repository.
5. Consumer configures Stub Runner `LOCAL` with exact coordinates.
6. Consumer runs client contract tests.
7. Consumer notes the artifact version used.

Benefits are speed and independence from a remote repository. Limitations are that local Maven caches are not shared across developer machines, stale artifacts linger easily, and reliable release provenance is absent.

If the consumer still receives an old stub right after the provider builds, inspect version numbers and local repository paths before suspecting contract mappings.

## 20. Remote Workflow in CI

In CI, provider and consumer typically run separate pipelines:

```mermaid
sequenceDiagram
    participant P as Provider CI
    participant R as Maven Artifact Repository
    participant C as Consumer CI
    P->>P: Generate and run provider tests
    P->>P: Package and scan stub JAR
    P->>R: Publish immutable stub version
    C->>R: Resolve exact stub coordinates
    R-->>C: Stub JAR
    C->>C: Stub Runner starts server
    C->>C: Real HTTP client tests
    C->>C: Publish consumer test report
```

Consumer pipelines should pin stub versions per release/build policy. When consumers need to test unreleased contracts early, use preview/snapshot versions in a separate repository/namespace and never mistake them for release artifacts.

## 21. Distinguishing an Artifact Repository from Pact Broker

SCC stub JARs are usually stored in a Maven-compatible artifact repository. Pact Broker stores Pact content alongside metadata on consumer/provider versions, verification results, and deployment/release records.

| Component | Artifact repository | Pact Broker |
|---|---|---|
| Primary contents | JAR, POM, checksums, metadata | Pact JSON and compatibility metadata |
| Resolution | Maven coordinates/classifiers | Pacticipant/version selectors |
| Consumer stub | SCC Stub Runner downloads stub JAR | Pact mock server typically used in consumer tests |
| Provider verification | CI test reports/provenance can be stored alongside | Verifier publishes results by version |
| Deployment compatibility | Requires pipeline/policy integration | Can use `can-i-deploy` with full metadata |

Pact Broker does not automatically serve as a Maven repository for SCC stub JARs simply because both share contract-related artifacts. If an organization uses both, link versions and evidence explicitly without conflating the two result types.

## 22. Troubleshooting: Stub Runner Cannot Find the Artifact

Common symptoms:

- Coordinates fail to resolve.
- Classifier `stubs` not found.
- Version does not exist.
- Wrong repository root.
- Credentials rejected.
- Artifact is local while Stub Runner runs in `REMOTE` mode.
- Consumer uses wrong `artifactId`/`groupId`.
- Repository proxy has not synced the artifact yet.

How to investigate:

1. Copy exact coordinates from consumer config.
2. Confirm `groupId`/`artifactId`/`version`/`classifier`/`extension`.
3. Check whether the artifact was published to the expected repository.
4. Verify the repository root used by Stub Runner.
5. Check `LOCAL`/`REMOTE` mode.
6. Check credentials and read permissions.
7. Read Stub Runner resolution logs.
8. Confirm the version was not altered or purged by retention policies.

Do not switch to `+` or `latest` to mask a broken version reference. That undermines reproducibility and risks pulling the wrong contract.

## 23. Troubleshooting: Artifact Downloads Yet Lacks Matching Mappings

If Stub Runner resolves the JAR successfully yet fails to match requests, inspect:

- Does the artifact have the `stubs` classifier?
- Does the JAR contain mapping files?
- Were mappings generated from the exact contract revision?
- Do URL/method/query match?
- Are header/body matchers overly strict or wrong-typed?
- Does the consumer send the expected `Content-Type`/`Accept`?
- Are stub server port and service mapping accurate?
- Does the consumer call the right host/port?
- Did the test accidentally use a mocked client, fallback, or cache?

The existence of a JAR artifact does not prove its mappings fit the interaction the consumer needs. You can inspect JAR/mapping contents as build diagnostics, but never edit generated mappings manually; fix contract sources and publish a new version.

## 24. Troubleshooting: Stub Runner Starts Yet Client Never Calls Stub

Signs:

- Stub Runner logs report server started.
- Test method PASSES.
- No requests appear in the stub server journal, or interactions go unmatched.
- Results come from a Mockito mock, cache, or fallback.

Check:

- Was the HTTP client bean replaced with `@MockBean`/`@MockitoBean`?
- Does the test execute a use case that actually reaches the client?
- Does the base URL use the port assigned by Stub Runner?
- Was the client bean instantiated before the port/property was ready?
- Are reactive `Mono`/`Flux` streams subscribed to?
- Are futures/callbacks awaited?
- Did the test finish before the request completed?

A passing consumer test must prove the real client sent a request to the stub and consumed the response. Merely confirming Runner started is insufficient.

## 25. Troubleshooting: Provider Verification Fails Yet Stubs Still Publish

This happens when package/publish tasks do not depend on provider verification. An artifact can then exist even though the provider returns invalid responses.

Remediation:

- Split verify and publish stages.
- Require the publish job to depend on verification `PASS`.
- Validate expected contract/test counts.
- Block unexpected skipped tests.
- Tie provider commit and contract revision to evidence.
- Never reuse test reports from another build.
- Never publish from caches or workspaces of another source revision.
- Use immutable artifact versions and forbid overwriting releases.

If a bad stub was published by mistake, handle it via artifact governance: deprecate/quarantine the version per policy, notify consumer owners, and release a new version after verification. Never silently swap contents under the same coordinates.

## 26. Version Mismatch and Consumer Compatibility

A consumer might load stub version `4.2.0` while production runs provider `4.1.3`. Passing against `4.2.0` proves only client compatibility with that stub version; it does not prove all current deployments are compatible.

Determine:

- Which provider version is the consumer test targeting?
- Which provider versions are deployed in each environment?
- Does the new contract version introduce breaking changes?
- Are older consumer versions still supported?
- Must older Pact interactions or contract revisions still be checked?
- Does the stub artifact match the exact provider build scheduled for deployment?

An SCC artifact repository does not provide full deployment metadata like Pact Broker does. You may need dedicated pipeline compatibility policies or integration with your organization's registry/deployment system.

## 27. Anti-Patterns When Packaging and Using Stub Artifacts

**Publishing stubs without verifying the provider.** Consumers turn green against stubs while the real provider fails to comply.

**Using dynamic versions in release CI.** The same consumer commit can pull different mappings over time.

**Overwriting the same version.** Reproducible builds and incident investigations break down.

**Using the application JAR instead of the stub JAR.** Stub Runner cannot find mappings under the right classifier.

**Copying mappings manually into consumer repositories.** Multiple sources of truth cause drift.

**Mocking the HTTP client itself in consumer contract tests.** Stub server starts yet requests never arrive.

**Hard-coding ports.** Tests collide or hit wrong services during parallel runs.

**Putting credentials in build files.** Tokens leak via source, logs, or artifacts.

**Sharing one repository write token across all jobs.** Untrusted PRs could publish forged artifacts or abuse permissions.

**Omitting provenance.** Impossible to trace which provider commit or contract revision produced a stub.

**Confusing Stub Runner with Pact Broker.** The two tools manage distinct artifact and evidence models.

## 28. End-to-End Hands-on Exercise

Goal: Inventory Service publishes a versioned stub JAR; Order Service fetches and uses the stub to test its real client.

### Step 1 — Write Contracts on the Provider

Create `createReservation.groovy` describing `POST /api/reservations`, request fields `orderId`, `sku`, `quantity`, `201` response, `Location`, and reservation JSON.

Use synthetic data. Add a `409` error contract if consumers need to handle insufficient stock.

### Step 2 — Configure Provider Verification

- Apply the SCC plugin to the Inventory Service module.
- Add the verifier dependency.
- Configure `baseClassForTests`.
- Prepare isolated test databases/states.
- Ensure generated tests hit the real controller/provider boundary.

### Step 3 — Generate and Run Tests

- Confirm contracts are discovered.
- Confirm generated test sources are produced.
- Compile base class and generated sources.
- Execute all required interactions.
- Inspect test reports: executed, failed, skipped.

### Step 4 — Package the Stub JAR

- Run the stub packaging task/goal for your SCC version.
- Verify the `stubs` classifier.
- Confirm the JAR contains mappings.
- Do not edit generated mappings.
- Compute digest and record provider/contract revisions.

### Step 5 — Publish the Artifact

- Run only from trusted provider builds.
- Use an exact version, e.g., `4.2.0`.
- Inject credentials from the CI secret store.
- Restrict repository write permissions to the exact namespace.
- Never overwrite existing versions.

### Step 6 — Configure the Consumer

- Add the Stub Runner test dependency.
- Declare exact coordinates `com.example:inventory-service:4.2.0:stubs`.
- Use `LOCAL` when installed in the local Maven repository; use `REMOTE` in CI.
- Configure repository root and read credentials.
- Retrieve the port from `@StubRunnerPort` or the equivalent mechanism.

### Step 7 — Invoke the Real Client

- Do not mock `InventoryHttpClient`.
- Point the client base URL to the Stub Runner port.
- Invoke the real reservation-creation use case.
- Assert reservation ID/status are deserialized and used in business logic.
- Verify critical error responses if applicable.

### Step 8 — Inspect CI Evidence

The provider pipeline stores provider verification results, artifact digest, and publication coordinates. The consumer pipeline stores the exact stub version, test report, and consumer commit.

### Completion Criteria

- Generated provider tests execute and PASS.
- Stub JAR comes from the exact verified contract revision.
- Artifact has accurate coordinates/classifier/version.
- Repository stores an immutable, resolvable artifact.
- Consumer Stub Runner loads the exact version.
- Real consumer HTTP client calls the stub endpoint.
- Requests/responses are verified per contract.
- Credentials do not appear in source code or artifacts.
- CI traces provider commit, contract revision, and stub digest.
- Provider verification failures block publication.

## 29. Stub Publishing and Consumption Checklist

### Provider Side

- [ ] Contract sources are reviewed and versioned.
- [ ] SCC plugin/dependencies are compatible and pinned.
- [ ] Contract discovery does not silently yield `0`.
- [ ] Generated provider tests compile and execute.
- [ ] Real provider boundary is exercised.
- [ ] Test data/fixtures are isolated.
- [ ] All required scenarios PASS.
- [ ] Publish gate depends on verification results.
- [ ] Stub JAR has accurate classifier/coordinates.
- [ ] Artifact scan finds no secrets or PII.
- [ ] Provider commit and contract revision are recorded.
- [ ] Artifact digest/provenance are stored.
- [ ] Release versions are immutable.
- [ ] Publisher identity holds least privilege.

### Consumer Side

- [ ] Stub Runner version is compatible with the SCC artifact.
- [ ] Exact coordinates/classifier are pinned.
- [ ] Correct `LOCAL`/`REMOTE` mode is selected.
- [ ] Repository root is accurate.
- [ ] Read credentials come from a secret store.
- [ ] Stub Runner resolves the exact artifact version.
- [ ] Client uses the right port/base URL.
- [ ] Real client implementation is called.
- [ ] Request matchers are sufficiently strict.
- [ ] Responses deserialize and feed into business logic.
- [ ] Reactive/async calls are awaited to completion.
- [ ] Test reports record stub version and consumer commit.

### CI/CD Governance

- [ ] Publish job runs only from trusted sources.
- [ ] No skip or `continue-on-error` flags bypass gates.
- [ ] Test counts and interaction inventories are checked.
- [ ] Verify and publish share the same provider commit/contract revision.
- [ ] Released artifacts are never overwritten.
- [ ] Consumers pin explicit versions instead of `latest`.
- [ ] Repository outages are distinguished from provider test failures.
- [ ] Rollback and deprecation have defined workflows and owners.

## 30. Conclusion

Packaging stubs as artifacts lets multiple consumers share a single versioned set of mappings instead of copying WireMock JSON into every repository. Spring Cloud Contract generates provider tests and stub mappings from the same contract source; provider CI verifies the implementation, packages the stub JAR, and publishes it to a Maven-compatible repository. Consumers use Stub Runner to resolve artifacts by coordinates, launch a stub server, and exercise their real HTTP clients.

To make the workflow trustworthy, enforce that publication depends on provider verification `PASS`, link artifacts to provider commits and contract revisions, keep versions immutable, protect repository credentials, and confirm consumers actually invoke the stub. Stub Runner starting successfully does not prove the client sent a request; a published stub JAR does not prove provider compatibility if verification never ran.

**Expected outcome:** providers publish traceable stub artifacts; consumers pin and consume exact artifacts in CI; and both teams know precisely what evidence was produced. This catches contract drift early, supports independent development, and reduces integration risk when Java/Spring services release on independent cadences.
