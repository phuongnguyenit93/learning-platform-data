# Organizing Contract Modules and Applications in a Maven Reactor

A Java/Spring system can consist of multiple independent applications developed together in a single repository: `pricing-service` exposes a quoting API, `checkout-service` calls that API, and contract tests protect the requests and responses between them. With Maven multi-module builds, a team can place these projects inside a **Maven reactor** to manage versions, plugins, dependencies, and builds through a unified workflow.

What must be distinguished is that **the Maven reactor orchestrates building projects in a single run**, whereas **contract testing verifies whether applications communicate according to an agreement**. Putting two applications into the same reactor does not by itself prove they are compatible; putting a contract file into a shared module does not by itself verify the provider and consumer.

This lesson belongs to the **Multi-Project Integration** chapter of the `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING` module. Its practical scope covers organizing contract testing in Java/Spring with Pact, Pact Broker, and Spring Cloud Contract (SCC), from consumer interactions to provider verification, stub generation, versioning, and CI/CD integration.

**Goal:** design a Maven reactor with a clear parent/aggregator structure; decide whether contract sources live in the producer or a dedicated module; declare dependencies and plugins according to role; understand reactor ordering; build modules selectively; and construct a pipeline so consumer tests, provider verification, and stub artifacts always align with the right application version.

## 1. Why use a Maven reactor?

The Maven reactor is the mechanism by which Maven collects projects in a build, orders them by dependency relationships, and executes lifecycles/goals for each project in the proper sequence.

Suppose a repository contains:

- `pricing-service`: Spring Boot provider handling pricing quotes.
- `checkout-service`: Spring Boot consumer calling the pricing API.
- `platform-parent`: manages dependency/plugin versions and shared settings.
- `contract-test-support`: shared test support library if genuinely stable fixtures or helpers exist.
- Optionally a `pricing-contracts` module if the organization intentionally separates contract artifacts as standalone deliverables.

A single build at the root can compile, test, package, and verify the relevant modules. The reactor avoids manually installing each module into the local Maven repository whenever an intra-reactor dependency changes.

However, the Maven reactor **is not** a contract registry, does not generate a compatibility matrix, does not know which applications are running in production, and does not replace a Pact Broker. It solely provides build orchestration for projects included in the reactor.

## 2. Distinguishing aggregator POM, parent POM, and module

Three concepts frequently appear together in multi-module builds yet serve distinct roles:

| Component | Role | Example |
|---|---|---|
| **Aggregator POM** | Declares subprojects via `<modules>` so Maven includes them in the reactor | Root `pom.xml` |
| **Parent POM** | Provides inherited configuration: properties, dependency management, plugin management, build defaults | `platform-parent` |
| **Child module** | Project with its own POM; may inherit a parent and be included in the reactor by an aggregator | `pricing-service` |

A single POM can act as both aggregator and parent, though these are two independent functions. An aggregator does not have to be the parent of every module, and a parent POM does not have to list child modules.

A common monorepo pattern has the root POM act as both aggregator and parent:

```text
contract-platform/
  pom.xml
  pricing-service/
    pom.xml
  checkout-service/
    pom.xml
  contract-test-support/
    pom.xml
```

The root POM uses `packaging=pom`. Child POMs declare the root as their parent and are listed under `modules` in the root.

### 2.1. `pom` packaging does not produce an application JAR

`pom` packaging aggregates or manages projects. The root aggregator typically does not produce a Spring Boot executable JAR. Each application module uses `jar` packaging by default or a configuration suited to that project.

Do not place the source code of two applications inside one module merely because they share a parent. Each service still requires its own artifact, version, test lifecycle, and deployment identity.

## 3. Reference reactor architecture for contract testing

A pragmatic layout:

```text
contract-platform/
  pom.xml                         # aggregator + parent
  contract-test-support/
    pom.xml                       # shared helpers/fixtures if needed
    src/main/java/...
  pricing-service/
    pom.xml                       # provider application
    src/main/java/...
    src/test/java/...
    src/test/resources/contracts/
      checkout/
        create-quote.groovy
        missing-sku.groovy
  checkout-service/
    pom.xml                       # consumer application
    src/main/java/...
    src/test/java/...
```

In this model:

- SCC contract sources can reside in `pricing-service/src/test/resources/contracts` because the provider module generates provider tests and stub artifacts.
- `checkout-service` contains Pact consumer tests or Stub Runner tests, depending on strategy.
- `contract-test-support` holds only shared test support code and should not become a dumping ground for API DTOs just to avoid writing contracts.
- The root POM manages versions and build defaults.

When using Pact, consumer tests typically generate pact files and publish them to the Pact Broker. Provider verification can run inside `pricing-service`, fetch pacts from the Broker, and publish results. These operations may also run from dedicated steps in the reactor; the essential rule is that the version passed to the Broker identifies the actual application build.

### 3.1. Relationship diagram

```mermaid
flowchart TD
    R[Root aggregator / parent POM] --> H[Contract test support]
    R --> P[pricing-service provider]
    R --> C[checkout-service consumer]
    P --> S[SCC contract source]
    S --> G[Generated provider tests]
    S --> ST[Generated stub artifact]
    C --> PC[Pact consumer tests]
    C --> SR[Stub Runner tests]
    PC --> B[Pact Broker]
    B --> PV[Provider verification in pricing-service]
    G --> PV
    PV --> Q[Provider artifact + verification evidence]
    ST --> SR
```

The diagram depicts components and evidence flows. Actual Maven dependencies must be declared intentionally; not every arrow in the diagram represents a compile dependency between modules.

## 4. Root POM: aggregator and parent

A minimal root POM:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.platform</groupId>
    <artifactId>contract-platform</artifactId>
    <version>1.0.0-SNAPSHOT</version>
    <packaging>pom</packaging>

    <modules>
        <module>contract-test-support</module>
        <module>pricing-service</module>
        <module>checkout-service</module>
    </modules>

    <properties>
        <java.version>21</java.version>
        <maven.compiler.release>21</maven.compiler.release>
        <spring-boot.version>3.x.y</spring-boot.version>
        <spring-cloud-contract.version>4.x.y</spring-cloud-contract.version>
        <pact.version>4.x.y</pact.version>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>
</project>
```

Versions with an `x.y` suffix are placeholders; replace them with compatible versions chosen by your team. Spring Boot, Spring Cloud Contract, Pact JVM, Maven plugins, and Java versions must be managed according to the project's compatibility matrix rather than copied directly from examples.

### 4.1. Child module inheriting from parent

Provider POM example:

```xml
<parent>
    <groupId>com.example.platform</groupId>
    <artifactId>contract-platform</artifactId>
    <version>1.0.0-SNAPSHOT</version>
    <relativePath>../pom.xml</relativePath>
</parent>

<artifactId>pricing-service</artifactId>
<packaging>jar</packaging>
```

The consumer module declares the same parent with its own `artifactId`. The parent allows both applications to share properties and plugin versions while keeping independent lifecycles and artifacts.

## 5. `dependencyManagement` and `pluginManagement` do not automatically add dependencies or plugins

A parent POM typically manages versions in two places:

- `dependencyManagement`: manages default versions/scopes for dependencies when a child declares them.
- `pluginManagement`: manages versions/configurations for plugins when a child activates them.

Example:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-test</artifactId>
            <version>${spring-boot.version}</version>
            <scope>test</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<build>
    <pluginManagement>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
            </plugin>
        </plugins>
    </pluginManagement>
</build>
```

Placing a plugin in `pluginManagement` does not mean every module automatically runs that plugin as if directly declared. The child or parent must activate it under `build/plugins`, or the plugin must be bound via an appropriate extension/lifecycle mechanism.

Likewise, a dependency in `dependencyManagement` only governs how it is declared; a child must still list the dependency in `dependencies` if it actually uses it.

### 5.1. Why centralize version management?

If checkout uses Pact JVM version A, pricing uses an incompatible version B, or the SCC plugin changes unexpectedly, contract test results become hard to reproduce. A parent POM helps:

- Pin Java/compiler and plugin versions.
- Align Spring Boot/Spring Cloud dependencies.
- Prevent dependency drift across modules.
- Review and test version upgrades centrally.
- Keep CI and local builds on identical configuration.

Do not force all modules to share every dependency if their roles differ; centrally manage only what genuinely needs alignment.

## 6. Maven reactor orders modules by dependency graph

The Maven reactor does not simply run in directory order or the line order of `<modules>`. It builds an execution order from project relationships recognized by Maven, such as:

- Dependencies between projects in the reactor.
- Plugin declarations/dependencies in certain cases.
- Build extensions.
- Module declaration order when no priority relationship exists.

For instance, if `checkout-service` declares a dependency on a stub artifact produced by `pricing-service`, the reactor needs appropriate dependency information to order the provider before the consumer when that artifact is built in the same reactor. However, attached artifacts with classifiers and separate lifecycles can complicate intra-reactor resolution; verify your actual plugin and packaging strategy rather than assuming every classifier is always available when the consumer needs it.

**Do not use `<modules>` order as a contract orchestration mechanism.** If provider verification needs a Pact published to the Broker by the consumer first, that is a relationship between CI steps and external side effects, not necessarily a Maven project dependency.

### 6.1. Illustrative dependency graph

```mermaid
flowchart LR
    F[contract-test-support] --> P[pricing-service]
    F --> C[checkout-service]
    P -. "stub artifact if resolved in reactor" .-> C
```

If two applications have no direct compile/runtime dependency, do not invent a fake dependency merely to force ordering. Orchestrate via CI stages, an artifact repository, or a properly designed lifecycle/verification module.

## 7. Deciding where contract sources live

There are two common models with different trade-offs.

| Model | Canonical contract source | Where provider tests/stubs are generated | When it fits |
|---|---|---|---|
| SCC producer-owned | Inside provider module | Provider build | Producer owns contract artifacts; consumers co-review requirements |
| Dedicated contract module | Specialized module or contract artifact | Provider module consumes contract artifact then generates/verifies | Multiple apps share a contract package or independent versioning is desired |
| Pact consumer-generated | Consumer tests generate pacts, publish to Broker | Consumer generates/publishes; provider verifies pacts from Broker | Consumer interactions are the direct source of pacts and compatibility is managed via Broker |

Do not create a `contracts` module solely to hold shared DTOs and conclude you have contract testing. A Java DTO dependency lets consumer and provider compile against one model while masking wire format differences. Contract testing must verify serialization, HTTP/message behavior, and the expectations the consumer actually relies on.

### 7.1. Producer-owned SCC in a Maven reactor

Structure:

```text
pricing-service/
  pom.xml
  src/main/java/...
  src/test/resources/contracts/
    checkout/create-quote.groovy
```

The provider module configures the Spring Cloud Contract Maven plugin to generate provider tests and stubs. The consumer module consumes the published stub artifact or resolves it according to organizational workflow.

Benefits: contracts sit near the provider implementation; generated tests run right inside the provider build; stubs are released with version provenance.

Risk: if the producer changes a contract unilaterally, consumers may be forced onto a new interface. Governance requires consumer review/approval, and contracts should contain only what consumers genuinely need.

### 7.2. Dedicated contract module

A separate module can help if contract sources are consumed by multiple providers/applications or if the organization needs independent contract artifact versioning. Still, you must define:

- Who owns the canonical source?
- Does the artifact contain sources, schemas, generated stubs, or test fixtures?
- Which provider is responsible for verifying the implementation?
- Which contract/stub version does the consumer fetch?
- Under which version are breaking changes released?
- Are dependency cycles between the contract module and applications avoided?

A contract module should hold **public interfaces or contract artifacts**, not become a domain model library forcing applications to share internal classes.

## 8. Declaring Spring Cloud Contract in the provider module

Illustrative configuration in `pricing-service/pom.xml`:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.springframework.cloud</groupId>
            <artifactId>spring-cloud-contract-maven-plugin</artifactId>
            <version>${spring-cloud-contract.version}</version>
            <extensions>true</extensions>
            <configuration>
                <baseClassForTests>
                    com.example.pricing.BaseContractTest
                </baseClassForTests>
            </configuration>
        </plugin>
    </plugins>
</build>
```

This is a skeleton; source directory configuration, test framework, test mode, stub publication, and lifecycle goals depend on the SCC version and project conventions. Use a plugin version managed in the parent or `pluginManagement`; do not let individual modules resolve unintended versions.

Contract sources are usually placed in test resources per plugin configuration. The plugin can:

1. Read the contract DSL.
2. Generate provider-side tests.
3. Generate stub mappings.
4. Wire generated tests into the test compile/test lifecycle as configured.
5. Package/publish stubs per plugin goals and build setup.

### 8.1. The base class prepares the provider test target

Example:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
@ActiveProfiles("contract-test")
public abstract class BaseContractTest {

    @LocalServerPort
    int port;

    @BeforeEach
    void configureTarget() {
        RestAssured.baseURI = "http://localhost";
        RestAssured.port = port;
    }
}
```

The base class can configure a random port, test profile, fixtures, and security test setup. Ensure generated tests call the provider application across the HTTP boundary described by the contract. If the base class mocks the very controller or serializer under verification, the tests may no longer verify real provider behavior.

### 8.2. Fixtures and database belong to the provider module

Provider tests may need deterministic data for scenarios such as an existing SKU, a missing SKU, or an expired price. Keep fixtures close to provider tests so consumers do not have to know the internal database schema.

If fixtures use a shared test support module, that module should hold only independent, stable helpers. Avoid placing pricing repositories or entities into a library that checkout must depend on.

## 9. Consumer module uses the stub artifact without depending on provider implementation

`checkout-service` needs to test its client against `pricing-service` stubs. With SCC, the provider build can package a stub artifact with classifier `stubs`. The consumer can resolve the artifact from a Maven repository or local repository via Stub Runner configuration.

Illustrative dependency:

```xml
<dependency>
    <groupId>com.example.platform</groupId>
    <artifactId>pricing-service</artifactId>
    <version>${pricing-stubs.version}</version>
    <classifier>stubs</classifier>
    <scope>test</scope>
</dependency>
```

Exact declaration depends on how the plugin publishes the stub artifact, `groupId`/`artifactId`/`version`, and Stub Runner mode. Some projects configure Stub Runner using coordinates instead of declaring a direct dependency. The crucial principle is that the consumer uses only the **stub artifact in test scope**, never depending on provider executable classes or internal domain classes.

### 9.1. Do not confuse a provider JAR dependency with a stub JAR dependency

If checkout compiles against `pricing-service.jar`, the two applications become coupled at the Java implementation level. The consumer could invoke classes directly without crossing the HTTP contract, defeating independent communication testing.

The stub artifact plays a different role: it provides HTTP stub mappings so the client sends requests across a network-like boundary in tests.

### 9.2. Pin stub versions

In releases and CI, avoid floating `LATEST` or `SNAPSHOT` versions whose contents can change between runs. Record the exact stub version used and link it to the provider build and contract source revision. Consumer tests must be reproducible using that exact artifact.

## 10. Pact in multi-module Maven: Broker is the contract exchange

The Pact workflow does not require consumers and providers to depend on each other's Maven artifacts.

Typical flow:

1. `checkout-service` runs Pact consumer tests.
2. Pact files are generated in the consumer build.
3. The consumer publishes pacts to the Pact Broker with an immutable consumer application version and branch metadata.
4. `pricing-service` runs provider verification, fetching appropriate pacts from the Broker.
5. The provider publishes verification results with an immutable provider application version.
6. CI uses a compatibility gate such as `can-i-deploy` for the target environment.
7. After successful deployment, record the exact deployed application version.

In a Maven reactor, both modules can sit under the same root while staying independent. Consumer pact publishing is a side effect of the consumer pipeline; provider verification is a separate step. Do not rely solely on module ordering to guarantee consumer publish completes before provider verification.

### 10.1. Versions must identify the application artifact

Example:

```text
checkout-service version: c-a1b2c3-build-104
pricing-service version:  p-d4e5f6-build-209
consumer branch: main
provider branch: main
```

Names are illustrative. Versions should follow team policy and map to artifact/image digests. Branch is separate metadata, not a substitute for application version. Retrying publication for the same artifact may keep the version; rebuilding a different artifact must be identified per policy.

### 10.2. Provider verification should not verify just any pact

Provider selectors must cover supported consumer versions/branches as well as new pacts needing checks. A provider build passing checkout's Pact does not prove compatibility with invoicing or other consumers.

Maven modules are only build units; the compatibility matrix still rests on consumer/provider versions and pact content in the Broker.

## 11. Maven lifecycle: compile, test, verify, and publish

Maven's lifecycle includes standard phases such as:

- `validate`: checks project/build configuration.
- `compile`: compiles application sources.
- `test`: runs unit tests via Surefire.
- `package`: packages the artifact.
- `integration-test`: runs integration test setups via the appropriate plugin.
- `verify`: checks results/additional gates before install/deploy.
- `install`: installs the artifact into the local repository.
- `deploy`: publishes the artifact to a remote repository.

The SCC plugin can bind goals to the lifecycle or be invoked via explicit execution/configuration. Pact integration can likewise use JUnit provider/consumer extensions, a Maven plugin, or CI steps. Do not assume all contract tests run by default in the `test` phase; verify the lifecycle binding of your plugin/version.

### 11.1. Surefire and Failsafe

A common convention:

| Plugin | Role |
|---|---|
| Maven Surefire | Unit tests and test classes run during the `test` phase |
| Maven Failsafe | Integration tests typically wired to `integration-test` and `verify` |

Provider verification needing a Spring application, database, or external test resources may fit the `integration-test` lifecycle. However, if the SCC plugin already binds generated tests to Surefire's `test` lifecycle, do not blindly add Failsafe configuration that causes tests to run twice.

### 11.2. Profiles do not replace gates

You might define a profile such as `contract-tests` to enable resource-intensive tests. For example:

```bash
mvn -Pcontract-tests -pl pricing-service -am verify
```

Profiles help select build configurations, but if a release pipeline forgets to activate the profile, the suite will not run. Specify the profile explicitly in the CI stage and verify test reports and test counts.

## 12. Selective module execution with Maven reactor flags

Common commands executed from the root aggregator:

```bash
# Build provider and modules the provider depends on
mvn -pl pricing-service -am verify

# Build consumer and modules the consumer depends on
mvn -pl checkout-service -am verify

# Build a module along with modules that depend on it
mvn -pl contract-test-support -amd verify

# Build the entire reactor
mvn verify
```

Meaning of flags:

- `-pl` selects project(s)/module(s).
- `-am` (also make) includes projects that the selected module depends on.
- `-amd` (also make dependents) includes projects that depend on the selected module.
- `-rf` resumes the reactor from a specific project after fixing a failure, though you must understand whether prior modules were already built.

Module paths can also be passed to `-pl` when appropriate for your Maven version and project layout. ArtifactIds and paths must be exact.

### 12.1. `-am` does not automatically run every related consumer

`mvn -pl pricing-service -am verify` builds the provider and its prerequisites. It does not automatically include checkout just because checkout calls pricing over HTTP. To build dependents, `-amd` can help when Maven recognizes the dependency relationship. When contract interactions are not modeled as Maven dependencies, invoke the consumer stage explicitly in CI.

### 12.2. Do not create fake dependencies just to make `-amd` work

Adding a compile dependency from checkout to the pricing application JAR merely to force the reactor to build the consumer compromises architecture. Use real stub/test dependencies where meaningful; otherwise, orchestrate CI stages using artifact/version references and explicit jobs.

## 13. Version management across parent, applications, and contract artifacts

A reactor can use a single shared version or independent versions per module. The choice depends on your release model:

- **Single-version monorepo:** modules release with a shared version, simplifying dependency alignment.
- **Independent application versions:** pricing and checkout carry separate versions, suited to independently deployed services.
- **Separate contract/stub artifact versions:** stub artifacts may follow the provider version or a dedicated versioning policy, with clear provenance.

Maven CI-friendly versions can use properties such as `revision` or `changelist` in the POM where supported by Maven configuration. Illustrative example:

```xml
<version>${revision}${changelist}</version>

<properties>
    <revision>1.4.0</revision>
    <changelist>-SNAPSHOT</changelist>
</properties>
```

This is an example of version interpolation; check your Maven version and how POMs are published/flattened so consumers resolve versions accurately. Do not reuse the same mutable version for differing artifact contents without rules.

### 13.1. Dependency management for Spring Boot and Spring Cloud

The Spring Cloud Contract version must be compatible with the project's Spring Boot and Spring Cloud release train. You can import the appropriate BOM or manage plugin/dependency versions in the parent. Pact JVM modules should likewise be pinned to a matching version family.

Do not upgrade the plugin alone while overlooking generated test runtime dependencies; doing so can generate code or test APIs incompatible with the runtime.

### 13.2. Parent version and application version are not necessarily deployment identity

The root parent POM can share a build version while each application module maintains its own version and deployment identity. If the organization releases independently, ensure the Broker receives the actual application version rather than mechanically passing the parent version as the consumer/provider version.

## 14. Avoiding dependency cycles between contract and application modules

An anti-pattern:

```mermaid
flowchart LR
    C[checkout-service] --> K[contracts]
    K --> P[pricing-service]
    P --> C
```

A cycle prevents the reactor from sorting a valid dependency graph and typically signals that the contract module depends on provider implementation while the consumer depends on the contract.

Better design:

```mermaid
flowchart TD
    K[contract API/schema artifact] --> P[pricing-service provider]
    K --> C[checkout-service consumer]
    P -. "verify contract" .-> V[Provider verification]
    C -. "publish/consume pact" .-> B[Pact Broker]
```

If a contract artifact exists, it must be independent of implementations. With producer-owned SCC, a separate contracts module may not even be needed: the provider holds sources and publishes stubs; consumers consume only the stub artifact. With Pact, the Broker exchanges pacts and evidence; consumers do not need a compile dependency on the provider module.

### 14.1. Shared DTOs are not contract tests

If both applications import the same `QuoteResponse` class, compilation can succeed even if Jackson settings, field naming, null handling, or HTTP statuses differ from expectations. A shared DTO may be a deliberate API design choice, but it does not replace verifying serialized requests and responses across the HTTP boundary.

### 14.2. Keep the contract test support module small

A shared helper module may contain:

- Fixture builders not tied to consumer internal schemas.
- Test utilities for WireMock/Testcontainers used across modules.
- Stable shared test configuration.
- Assertions or test data factories.

Do not put provider repositories/entities, consumer production clients, or application services into the support module merely for reuse.

## 15. Integrating test suites by module

One strategy divides suites as follows:

| Module | Suite | Role |
|---|---|---|
| `checkout-service` | Unit/Surefire | Consumer logic |
| `checkout-service` | Pact consumer tests | Generate pacts from client interactions |
| `checkout-service` | SCC Stub Runner tests | Test HTTP client against stub artifact |
| `pricing-service` | Unit/Surefire | Provider logic |
| `pricing-service` | SCC generated provider tests | Verify contract source |
| `pricing-service` | Pact provider verification | Verify published pacts |
| Root/CI | Compatibility gate | Cross-check versions and environments |

Not every module must run every suite type. A consumer module does not need to run another provider's provider verification if it does not own that implementation. Each test should live close to the code and responsibility it owns.

### 15.1. Separating unit and integration tests

Unit tests can live in `src/test/java` while integration/contract tests are separated by naming convention, plugin configuration, or separate source sets if classpath isolation is needed. Surefire/Failsafe includes and excludes must be clear so tests neither run twice nor get skipped.

When using SCC generated tests, verify that generated test sources compile and execute in the right phase for your plugin version. Never edit generated sources directly.

### 15.2. Per-module reporting

Maven Surefire and Failsafe write reports per module under `target/surefire-reports` or `target/failsafe-reports` depending on plugin. CI must collect reports from all modules, not only the root. When a build fails in the provider, reports distinguish a contract mismatch from a Spring context or database startup failure.

## 16. CI/CD: reactor builds do not replace deployment orchestration

A multi-module pipeline can be structured into stages:

```mermaid
flowchart TD
    A[Checkout monorepo] --> B[Build shared parent/support]
    B --> C[Consumer tests + publish Pact]
    B --> D[Provider SCC generated tests]
    C --> E[Provider Pact verification]
    D --> F[Publish verified stub artifact]
    E --> G[Compatibility gate]
    F --> H[Consumer Stub Runner tests]
    G --> I[Build/package candidate applications]
    H --> I
    I --> J[Deploy exact artifacts]
    J --> K[Record deployment versions]
```

This diagram illustrates one possible arrangement. In practice, consumer tests and SCC provider tests can run in parallel when independent. Pact provider verification usually needs published pacts, so it waits for the consumer publication stage. The compatibility gate requires valid version and deployment metadata.

### 16.1. Artifact promotion

Build an application once and promote the exact same artifact across environments. Do not rebuild separately for staging and production if doing so produces a different binary under the same application version. Record:

- Git commit.
- Module/application version.
- Artifact checksum/image digest.
- Pact content/version association.
- SCC stub artifact version.
- Provider verification result.
- Deployment environment and timestamp.

### 16.2. Per-module CI matrix

When changes touch only `checkout-service`, checkout unit/consumer tests can run first; when changes touch pricing controllers, DTOs, or serialization, provider contract tests are needed. Still, release gates must evaluate all relevant consumer/provider versions.

Maven reactor flags select the module dependency graph; CI change detection should add file-path-to-contract-suite mappings. Do not use path filtering to skip contract tests when changes to a shared parent, dependency BOM, or serializer could affect multiple modules.

## 17. Parallel builds and resource isolation

The Maven reactor supports parallel builds, such as `-T 1C` or an appropriate thread count. However, contract tests may share:

- Test databases/schemas.
- Fixed ports.
- Pact Broker test accounts.
- Stub Runner ports.
- Testcontainers resources.
- Shared fixture records.

If two modules run in parallel and touch the same resource, tests can flake. Use random ports, dedicated databases/schemas per module/build, namespaced test data, and isolated tokens/namespaces.

Do not enable parallel builds solely for theoretical speedups. Measure timings and confirm test isolation first. Likewise, do not disable parallelism across the whole reactor if only one suite has shared state; adjust plugin/test forking for that specific suite.

## 18. Common pitfalls in Maven multi-module contract testing

**Root POM lists `<modules>` yet children do not inherit the expected parent.** Aggregation and inheritance are separate mechanisms; verify parent coordinates and `relativePath`.

**Reordering modules in the POM to force contract sequencing.** The reactor follows dependency sorting rules; Broker publishing and deployment are side effects requiring CI orchestration.

**Consumer depends on the provider executable JAR.** Creates implementation coupling; use test-scope stub/contract artifacts or the Broker.

**Treating `mvn package` as sufficient.** Packaging does not guarantee verify/integration/contract gates ran; choose appropriate phases or dedicated pipeline stages.

**Expecting `mvn -pl pricing-service -am verify` to run checkout tests.** Checkout is not a prerequisite dependency of pricing; invoke the consumer stage or use `-amd` where a valid dependency graph exists.

**Expecting `dependencyManagement` to add dependencies automatically.** It only manages versions/scopes; children must declare actual dependencies.

**Expecting `pluginManagement` to activate plugins automatically.** Children must activate plugins or configure appropriate extensions/lifecycle bindings.

**SCC plugin version drifting from generated test runtime.** Pin plugin and dependencies to the same release train and inspect generated output.

**Consumer trying to resolve a stub artifact before it is published.** Design reactor/repository stages properly; do not assume a classifier artifact is available before the lifecycle goal that creates it.

**Pact provider verification running before consumer publish.** Configure dependencies between CI stages; Maven module ordering does not replace Broker workflows.

**Attaching the wrong application version to Pact results.** Take the immutable version from the artifact build being verified, not an arbitrary branch or parent version.

**Contract module introducing a dependency cycle.** Keep contract/schema artifacts independent of implementations; avoid reverse dependencies.

**Shared DTOs making tests pass falsely.** Verify actual wire payloads across the HTTP boundary and client/provider serializers.

**SCC generated tests not running.** Verify plugin generation, compile/test source wiring, and reports.

**Collecting reports only at the root.** Reports live in each child module; configure recursive CI artifact collection.

## 19. Exercise: organizing pricing and checkout in one reactor

An organization has one repository:

- `pricing-service`: provider, uses SCC to manage contract sources and generate stubs.
- `checkout-service`: consumer, uses Pact consumer tests for some interactions and SCC Stub Runner for stub artifacts.
- `contract-test-support`: small fixture/test utilities module.
- All three modules share Java/Spring dependency versions.
- CI needs selective module builds while releases must verify compatibility.

### 19.1. Design questions

1. Should the root POM be an aggregator, parent, or both?
2. Which modules should have a compile dependency on `contract-test-support`?
3. Should checkout have a compile dependency on `pricing-service`?
4. Where should SCC contract sources live if pricing is the producer?
5. How should the consumer obtain stub artifacts?
6. Where should Pact consumer publishing and provider verification be orchestrated?
7. When running `mvn -pl pricing-service -am verify`, does the checkout module run automatically?
8. When `contract-test-support` changes, when should `-amd` be used?
9. Where should the parent manage Pact/SCC/Surefire versions?
10. What metadata must the release pipeline store to trace deployments?

### 19.2. Solution guide

| Question | Recommended answer |
|---|---|
| Root POM | Can be both aggregator and parent, `pom` packaging |
| Test support | Only modules actually using helpers declare a test-scope dependency |
| Checkout → pricing | No compile dependency on provider implementation; use stub/contract boundaries |
| SCC contracts | Inside the pricing provider module under a producer-owned workflow |
| Stub artifact | Published from the pricing build; consumer resolves/pins classifier/version per plugin setup |
| Pact | Consumer stage publishes pact; provider stage verifies and publishes result; explicit CI dependency |
| `-pl ... -am` | Builds the selected module and its prerequisites; does not automatically add consumers |
| `-amd` | Useful when the changed module has genuine dependents in the reactor |
| Version management | Parent `dependencyManagement`, `pluginManagement`, and properties/BOM |
| Provenance | Git SHA, module version, artifact digest, pact/stub versions, verification, deployment records |

Illustrative command for full build verification:

```bash
mvn -B -ntp verify
```

And when focusing on the provider and its prerequisites:

```bash
mvn -B -ntp -pl pricing-service -am verify
```

The consumer contract stage must still be invoked explicitly if it is not in pricing's dependency graph. Do not create fake dependencies merely to make every module appear in a single Maven command.

## 20. Checklist before adopting a Maven reactor in a contract workflow

- [ ] Root aggregator uses `pom` packaging and lists the right modules.
- [ ] Aggregator and parent roles are distinct; children inherit parent by exact coordinates.
- [ ] `dependencyManagement` manages versions while children declare actual dependencies.
- [ ] `pluginManagement` manages plugin configurations; plugins are activated where needed.
- [ ] Java, Spring Boot, Spring Cloud Contract, and Pact versions are pinned compatibly.
- [ ] Each application has an independent artifact/module identity.
- [ ] Contract source ownership is clear: producer-owned, dedicated module, or Pact Broker workflow.
- [ ] Consumers participate in contract review when using producer-owned SCC.
- [ ] Shared DTOs are not treated as proof of contract compatibility.
- [ ] The SCC plugin runs in the provider module and generated tests compile/execute in the proper lifecycle.
- [ ] Stub artifacts are published after required gates with clear versions and provenance.
- [ ] Consumers use stub artifacts in test scope without depending on provider implementations.
- [ ] Pact consumer publish and provider verification have explicit CI ordering.
- [ ] Pact application versions are immutable and map to exact artifacts.
- [ ] The Maven reactor dependency graph has no cycles.
- [ ] `<modules>` order is not used instead of Broker/deployment orchestration.
- [ ] `-pl`, `-am`, `-amd`, and `-rf` are understood and used properly.
- [ ] Change detection does not skip suites when parent, BOM, or shared serializers change.
- [ ] Surefire/Failsafe and the SCC plugin neither double-run nor skip generated tests.
- [ ] Test reports are collected from every module.
- [ ] Parallel execution has database, port, and fixture isolation.
- [ ] Releases run full verify/contract/compatibility gates rather than stopping at `package`.
- [ ] Artifacts are promoted consistently across environments.
- [ ] Deployment records accurately reflect running application versions.

**A Maven reactor organizes and builds multiple Java/Spring modules according to a dependency graph; contract testing proves independent applications still communicate as agreed.** When the parent/aggregator, module boundaries, contract ownership, plugin lifecycles, and CI stages are clearly defined, a single repository can host multiple applications while maintaining independent versions and compatibility evidence. Do not turn Maven dependencies into implementation links between consumers and providers; use a Pact Broker or SCC stub/contract artifacts at the proper boundaries, and orchestrate verification and deployment using traceable versions.
