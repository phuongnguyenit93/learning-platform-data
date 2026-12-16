# Storing Contracts with the Provider or in a Separate Repository

With Spring Cloud Contract (SCC), contracts are usually written in Groovy DSL or YAML and used to generate **provider verification tests** along with **stub artifacts** for consumers. An important architectural decision is where to place contract files: **in the same repository as the provider** or **in a separate contract repository**.

Both models can work well. Placing contracts with the provider enables code and API commitments to be reviewed, versioned, and released in the same change. Placing contracts in a separate repository establishes an independent governance location, useful when multiple teams contribute, a central contract team manages them, or contract lifecycles must be coordinated separately from provider release schedules. In exchange, the separate model requires strict management of versions, branches, access permissions, and build reproducibility.

This lesson focuses on choosing and operating both storage models in the Java/Spring ecosystem. Three things must be distinguished: **the repository containing contract sources**, **stub artifacts generated from contracts**, and **compatibility evidence systems** like Pact Broker. They are related yet do not replace one another.

## 1. Where are contract sources used in Spring Cloud Contract?

A contract describes an interaction that a producer/provider commits to delivering. For example, Inventory Service has an endpoint to create a reservation:

```http
POST /api/reservations
Content-Type: application/json

{"sku":"SKU-1601","quantity":2}
```

The consumer needs to receive a response:

```http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "reservationId": "res-1601",
  "status": "RESERVED"
}
```

In SCC, a contract source is typically a Groovy DSL or YAML file. From the contract, the plugin can:

1. Generate tests on the provider side to call the real implementation and compare requests/responses against the contract.
2. Generate stub mappings so consumer tests can call a simulated provider.
3. Package stub mappings into an artifact for sharing via a Maven repository or equivalent distribution mechanism.

Overall flow:

```mermaid
flowchart TD
    A[Contract source: Groovy/YAML] --> B[SCC plugin]
    B --> C[Generated provider tests]
    B --> D[Stub mappings]
    C --> E[Run against provider implementation]
    D --> F[Package stub artifact]
    F --> G[Consumer tests with Stub Runner]
```

The contract source is a deterministic input for the outputs. If a build uses the wrong contract revision, provider tests and stub artifacts may no longer reflect the same commitment.

### 1.1. Example of a Groovy contract

An illustrative contract for the stock-reservation API:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "Create a reservation for available stock"

    request {
        method POST()
        url "/api/reservations"
        headers {
            contentType(applicationJson())
            accept(applicationJson())
        }
        body(
            sku: "SKU-1601",
            quantity: 2
        )
    }

    response {
        status CREATED()
        headers {
            contentType(applicationJson())
        }
        body(
            reservationId: "res-1601",
            status: "RESERVED"
        )
    }
}
```

This is a contract source, not a test class and not a stub artifact. Sample values and matchers in the contract must reflect commitments consumers actually use. If IDs are generated dynamically, teams can use appropriate SCC matchers rather than hardcoding an ID just to make tests pass easily.

### 1.2. What do generated provider tests do?

The SCC plugin reads contracts and generates tests. Generated tests use a base class provided by the provider project to start the application, configure the request target or MockMvc/WebTestClient, and prepare required state.

Example base class for a Spring Boot provider:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
abstract class InventoryContractBase {

    @LocalServerPort
    int port;

    @BeforeEach
    void configureTarget() {
        RestAssured.baseURI = "http://localhost";
        RestAssured.port = port;
    }

    @BeforeEach
    void prepareContractState() {
        inventoryTestFixture.resetForContractTests();
    }
}
```

`inventoryTestFixture` is a test utility built by the project. Real base classes may require imports, dependency injection, and specific provider state. The goal is for generated tests to run against the real provider implementation in an isolated test environment, not merely compare the contract against a hardcoded response.

## 2. Two models for storing contract sources

| Criterion | With provider repository | Separate contract repository |
|---|---|---|
| File location | Usually in `src/test/resources/contracts` | A dedicated Git repository or contract source |
| Ownership | Usually managed by the provider team | Can be managed by a contract/platform team or multiple teams |
| Code + contract review | Within the same pull request | May require pull requests or version references in another repo |
| Synchronization | Code and contract commits travel together | Requires pinning contract revisions and coordinating releases |
| Reuse across multiple providers | Difficult without dedicated shared structures | Easier when proper governance exists |
| Build independence | Simpler, fewer external dependencies | Requires fetching, authentication, and revision locking |
| Change history | One repository history | Contracts have their own history independent of provider code |
| Version drift risk | Lower when in the same commit | Higher if builds pull a floating branch |

No single choice fits every organization. The questions to answer are **who is accountable for the commitment**, **who is allowed to change it**, and **which exact contract revision the provider build must reproduce**.

```mermaid
flowchart LR
    A[Provider repository] -->|local contracts| C[SCC plugin]
    B[Contract repository] -->|pinned revision| C
    C --> D[Generated provider tests]
    C --> E[Stub mappings]
```

## 3. Model A: storing contracts with the provider

This is the common layout when the provider team owns the API and uses SCC to generate provider tests/stubs.

Illustrative layout:

```text
inventory-service/
  src/
    main/
      java/
        com/example/inventory/
    test/
      java/
        com/example/inventory/contracts/
          InventoryContractBase.java
      resources/
        contracts/
          reservation/
            createReservation.groovy
            cancelReservation.groovy
          stock/
            getAvailability.groovy
  build.gradle
  settings.gradle
```

Contracts reside in the provider repository's test resources. The SCC plugin is configured to read this directory and generate tests/artifacts during the build.

### 3.1. Advantages

**One pull request for one API change.** When changing a response field, the provider developer can update the contract and implementation in the same PR. Reviewers see both the commitment and the code fulfilling it.

**The commit is a clear provenance source.** Contract sources and implementation are checked out from the same commit. When building provider version I-160, you can trace which contracts generated tests/stubs.

**Provider verification is easy to reproduce.** CI does not need to fetch a separate contract branch. Just check out the exact provider commit and run the plugin with locked configuration.

**Clear ownership.** The team owning Inventory Service controls reviews, versioning, and compatibility rules for its API.

**Refactors are caught immediately.** If DTOs/serializers change without intentionally updating contracts, generated provider tests can catch the mismatch.

### 3.2. Limitations

- Consumer teams may lack permissions to review or propose contract changes in the provider repository.
- When multiple consumers need to co-define commitments, cross-team review workflows may depend on repository permissions.
- Contract sources are harder to govern as an independent product if their lifecycle differs from provider code.
- Monorepos or very large provider repositories can couple reviews and releases to unrelated changes.
- Multiple providers must not accidentally share a contract file out of copy/paste convenience; every contract must have an explicit provider owner.

Storing with the provider fits when **the provider owns the contract source** and contract changes are usually released alongside provider changes.

### 3.3. Basic Gradle configuration

Example project using the SCC Gradle plugin:

```groovy
plugins {
    id "java"
    id "org.springframework.boot" version "3.x.y"
    id "org.springframework.cloud.contract" version "4.x.y"
}

dependencies {
    testImplementation "org.springframework.boot:spring-boot-starter-test"
    testImplementation "org.springframework.cloud:spring-cloud-starter-contract-verifier"
}

contracts {
    contractsDslDir = file("src/test/resources/contracts")
    baseClassForTests =
        "com.example.inventory.contracts.InventoryContractBase"
}
```

`3.x.y` and `4.x.y` are placeholders, not literal versions, so copying them directly into a build will not run. Choose a Spring Cloud Contract plugin version compatible with your project's Spring Boot, Spring Cloud release train, JDK, and Gradle. `contractsDslDir`/`baseClassForTests` illustrate common configuration properties; exact extension names and syntax must match your plugin version.

Some Maven projects configure the same idea using `spring-cloud-contract-maven-plugin` in `pom.xml`, specifying the contracts directory and base test class. Whether using Gradle or Maven, local contract sources are still managed within the provider source tree.

### 3.4. Base class and provider state

Generated tests must know how to put the provider into the state described by the contract. For example, a contract needing an in-stock SKU:

```groovy
Contract.make {
    description "Reserve available stock"

    request {
        method POST()
        url "/api/reservations"
        body(sku: "SKU-1601", quantity: 2)
    }

    response {
        status CREATED()
        body(status: "RESERVED")
    }
}
```

In provider tests, the base class or integrated setup mechanism seeds fixtures for that scenario. How states map depends on project conventions and SCC configuration. Data must be isolated, repeatable, and never touch a production database.

Do not turn the base class into a place that mocks the entire controller/service to always return the sample response. When the goal is provider contract verification, tests must go through the real implementation belonging to the provider boundary being protected.

## 4. Model B: storing contracts in a separate repository

A team can create a dedicated repository, such as `inventory-contracts`, containing contracts reviewed jointly by provider and consumer stakeholders.

Illustrative layout:

```text
inventory-contracts/
  inventory-service/
    reservation/
      createReservation.groovy
      cancelReservation.groovy
    stock/
      getAvailability.groovy
  README.md
  ownership.yml
```

The provider repository still holds the implementation and base class, while the build fetches contract sources from the separate repository at a specified branch, tag, commit, or revision.

Flow:

```mermaid
flowchart LR
    A[Contract repository] -->|pinned revision| B[Inventory Service build]
    B --> C[SCC plugin]
    C --> D[Generated provider tests]
    C --> E[Stub mappings]
    D --> F[Run against provider implementation]
    E --> G[Publish stub artifact]
```

### 4.1. When is a separate repository useful?

- An API/architecture governance group is responsible for shared contracts.
- Multiple consumer teams need to review commitments before provider implementation finishes.
- Contracts have a release lifecycle independent of provider code.
- Several providers/consumers need to collaborate on changing a shared contract suite.
- Audits, approvals, or write permissions differ from permissions in the provider repository.
- Multiple providers are managed by a platform group wanting to enforce shared conventions.

A separate repository does not make contracts "provider-independent" in ownership. You must clearly designate which provider is responsible for enforcing each contract, who approves breaking changes, and who publishes revisions used in builds.

### 4.2. Costs that must be accepted

**One change requires coordinating two repositories.** If contracts change before the provider implements them, provider builds may fail; if the implementation changes first without updating the contract repository, generated tests may reflect stale commitments.

**Revisions must be pinned.** If provider builds always clone the latest branch, two builds of the same provider commit can generate different tests.

**Access control is more complex.** CI needs credentials to read the contract repository, manage rotation, and keep tokens out of logs.

**Harder accountability on mismatches.** One side may think the bug belongs in the contract repository while another blames the provider. Clear owners and review policies are required.

**Compatibility across consumers must be managed.** A contract change can break older consumers even when the provider build is green against the latest contract.

A separate repository fits when governance/reuse benefits outweigh coordination costs and teams can guarantee revision provenance.

## 5. Configuring a remote contract repository in SCC

SCC can fetch contracts from a repository outside the provider project in supported workflows. With the Maven plugin, configuration typically revolves around remote contract mode and the contract repository URL/revision. Exact property names can vary across releases; check documentation for **your exact plugin version** before adding it to a build.

Illustrative Maven configuration example:

```xml
<plugin>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-contract-maven-plugin</artifactId>
    <version>4.x.y</version>
    <extensions>true</extensions>
    <configuration>
        <contractsMode>REMOTE</contractsMode>
        <contractsRepositoryUrl>
            https://git.example.test/platform/inventory-contracts.git
        </contractsRepositoryUrl>
        <contractsRepositoryBranch>release/2.x</contractsRepositoryBranch>
        <contractsRepositoryPath>inventory-service</contractsRepositoryPath>
        <baseClassForTests>
            com.example.inventory.contracts.InventoryContractBase
        </baseClassForTests>
    </configuration>
</plugin>
```

This is a directional configuration example, with no guarantee every plugin version uses the exact same element names or interpretation. In a real project:

- Use an approved repository URL.
- Choose branch/tag/commit per the contract release policy.
- Specify the path corresponding to the provider's contracts.
- Configure authentication via a secret store or CI credential mechanism.
- Ensure the plugin checks out the exact revision and feeds contracts into the generation phase.
- Record the used revision as build provenance.

If your project's plugin version uses different properties or supports remote repositories via another mechanism, translate these same concepts to the real configuration; never copy examples blindly without checking.

### 5.1. Floating branches vs commit pinning

Configuring:

```xml
<contractsRepositoryBranch>main</contractsRepositoryBranch>
```

can be convenient during active development, yet `main` changes over time. Building provider commit P-100 today might fetch contract revision C-20; rebuilding P-100 next week fetches C-24. Results are no longer reproducible.

Three common options:

| Reference method | Advantages | Risks/costs |
|---|---|---|
| Development branch | Always receives newest contracts | Mutable; rebuilds can change inputs |
| Tag/release | Easy to understand by release cycle | Requires creating and governing tags |
| Commit SHA | Immutable and precisely traceable | Requires updating references when accepting new revisions |

For release/production builds, pinning an immutable tag or commit SHA is usually easier to audit. On development branches, tracking a branch may be acceptable if the resolved commit SHA is recorded in build metadata/logs.

### 5.2. Do not commit credentials into XML

Never put real usernames/passwords directly in `pom.xml` or Gradle build files. CI should inject credentials from a secret store through an environment/configuration mechanism compatible with Maven/Gradle and the plugin version. Illustrative example of environment-supplied values:

```xml
<contractsRepositoryUsername>CI_SECRET_INJECTED_USER</contractsRepositoryUsername>
<contractsRepositoryPassword>CI_SECRET_INJECTED_TOKEN</contractsRepositoryPassword>
```

These are placeholders, not real usernames/tokens. Exact property names and interpolation depend on plugin/Maven configuration. Secrets must have read-only scope to the right repository, expiration/rotation, and log redaction. Even if an internal repository allows read-only access, still evaluate permissions and network boundaries.

## 6. A separate contract repository is not a Stub Repository

A common point of confusion is that SCC can use **a repository holding contract sources** and **an artifact repository holding generated stubs**. These are two different stages:

```mermaid
flowchart TD
    A[Git: Groovy/YAML contract source] --> B[SCC plugin]
    B --> C[Generated provider tests]
    B --> D[Stub mappings]
    D --> E[Stub JAR]
    E --> F[Maven/Artifact repository]
    F --> G[Consumer Stub Runner]
```

**Contract source repository** stores editable/reviewable contract definition files.

**Stub artifact repository** stores build outputs (typically stub JARs) for consumer tests to download and run.

A separate Git repository holding `createReservation.groovy` is not automatically where consumers point Stub Runner to download stubs. Consumers typically need the stub artifact built, packaged, and published by the provider under proper artifact coordinates and versions.

Example consumer test with Stub Runner:

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example:inventory-service:4.2.0:stubs",
    stubsMode = StubRunnerProperties.StubsMode.REMOTE
)
class OrderServiceInventoryIntegrationTest {
    // Test calls the stub server started from the stub artifact.
}
```

Consumer tests use the stub server started by Stub Runner, then invoke the real Order Service client. Example artifact coordinates are illustrative; group/artifact/version/classifier must match how the provider publishes stubs. For reproducible builds, pin a specific version or use controlled version resolution.

Do not confuse:

- SCC remote contracts mode: the provider build fetches **contract sources** from elsewhere.
- Stub Runner remote mode: consumer tests fetch **stub artifacts** from an artifact repository.
- Pact Broker: stores Pact contracts and provider verification/deployment metadata under the Pact model.

These three mechanisms solve related problems yet differ in data and lifecycle.

## 7. Comparing the two models by ownership

Storing contracts with the provider typically expresses a **provider-owned contract**: the provider team defines and publishes commitments while consumer teams use stubs for testing. A separate repository can establish a **shared governance model**: contracts are reviewed independently, yet the provider remains responsible for implementing and verifying them.

| Governance question | Same provider repo | Separate contract repo |
|---|---|---|
| Who creates contracts? | Provider team or contributors per PR policy | Contract owner/group or authorized contributors |
| Who approves changes? | Provider CODEOWNERS/reviewers | Contract owners plus provider/consumer representatives |
| Who owns failing generated tests? | Provider team with contract reviewers | Provider owner, contract owner, and affected consumers |
| Who versions contracts? | Along with provider commits/releases | Contract repository release/revision policy |
| How do consumers propose breaking changes? | Coordinated PR to the provider repo | PR to the contract repo, then coordinated implementation |
| Who controls access? | Provider repository maintainers | Contract repository maintainers |
| Who publishes stub artifacts? | Provider build | Provider build after fetching the exact revision |
| Who confirms compatibility? | Generated provider tests + consumer tests | Same; source storage location does not alter verification requirements |

**A separate repository does not remove provider accountability.** Regardless of where contracts are written, generated tests must still run against the provider implementation and results must tie to real builds/versions.

### 7.1. Avoiding ownerless contracts

If a contract repository is shared without per-provider owners, files can linger unmaintained. Each contract group should have at minimum:

- A provider/pacticipant owning the implementation.
- A team/group responsible for contract sources.
- Consumer or domain owners to consult.
- Approvers for breaking changes.
- Version/revision used by the provider build.
- A deprecation/removal policy.

CODEOWNERS or equivalent review rules can ensure changes are reviewed by accountable parties.

## 8. Change workflow when contracts live with the provider

Suppose Inventory Service needs to change its reservation response:

1. Developer creates a branch in the provider repository.
2. Updates the contract source and implementation in the same change.
3. Runs generated provider tests.
4. Runs appropriate unit/integration tests.
5. Reviews the contract diff: status, headers, body, matchers, and business meaning.
6. Verifies consumer compatibility or coordinates with consumer owners if breaking.
7. Merges and builds the provider artifact.
8. Publishes the stub artifact from the exact merged commit.
9. Consumers download the corresponding stub version and run tests.
10. Deploys according to the organization's compatibility gates.

The benefit is that one PR holds both the contract and implementation. Reviewers see both the commitment and the executing code. Contract diffs should be treated as API changes, not an internal test file to tweak casually.

## 9. Change workflow when contracts live in a separate repository

With a separate contract repo, two flows must be coordinated:

```mermaid
sequenceDiagram
    participant C as Contract repository
    participant P as Provider repository/CI
    participant A as Artifact repository
    participant U as Consumer CI
    C->>C: Review and merge contract revision
    P->>C: Fetch pinned revision
    P->>P: Generate provider tests
    P->>P: Verify implementation
    P->>A: Publish provider/stub artifacts
    A->>U: Consumer downloads stub version
    U->>U: Run consumer integration tests
```

A safe sequence:

1. Consumer/provider stakeholders agree on the contract change.
2. The contract PR is reviewed under ownership policy.
3. Merge and create an approved revision/tag or commit SHA.
4. The provider build updates its reference to that revision.
5. Provider CI fetches the contract, generates tests, and runs against the real implementation.
6. If verification fails, do not publish stub artifacts as if the implementation complied.
7. If it passes, publish the stub artifact with version/provenance.
8. Consumer CI downloads the exact stub version and runs tests.
9. On deployment, apply appropriate compatibility evidence and rollout policies.

In some organizations, the contract repository merges first and provider implementation follows. In others, provider implementation and contract PRs are coordinated via release trains. Regardless of sequence, governance needs clear states such as **proposed**, **accepted**, **implemented/verified**, and **released**; never leave a commit dangling where each side assumes the other handled it.

## 10. Reproducibility of the provider build

With contracts in the provider repo, checking out the provider commit usually suffices to fetch the exact contracts. With a separate repo, the resolved contract revision must be recorded.

Example build provenance:

```text
Provider: InventoryService
Provider commit: 4f2c301a...
Contract repository: platform/inventory-contracts
Contract revision: 82d9b17c...
SCC plugin version: 4.x.y
JDK: 21
Generated provider tests: completed
Stub artifact version: 4f2c301a...
```

This is an illustrative report. Real build logs/provenance should store used versions without printing credentials.

A reproducible build requires:

- Fixed provider source commit.
- Fixed contract source revision.
- Fixed SCC plugin/dependency versions.
- Controlled Java/Gradle/Maven toolchain.
- Consistent test configuration and base class.
- Stub artifacts built from the exact contract revision and provider build.
- No silent fetching of the newest contract mid-build.

If the contract source repo changes while the provider build is fetching, check out a specific commit rather than using a mutable working tree.

## 11. Branch strategy for a separate contract repository

If contract sources are stored separately, branch policies must align with provider/consumer workflows.

Example:

```text
inventory-contracts:
  main
  release/2.x
  feature/reservation-expiry

inventory-service:
  main
  release/2.x
  feature/reservation-expiry
```

Matching branch names can be used for parallel development, though repositories are not required to have identical branch layouts. What matters is that the provider build knows precisely which contract revision is used.

| Strategy | When suitable | Risks |
|---|---|---|
| Single main contract branch | Contracts evolve along one mainline | Old provider releases may pull newer contracts if unpinned |
| Release branches | Maintain contracts across multiple provider release lines | Requires controlled merging/cherry-picking and branch retirement |
| Feature branches | Develop contracts in parallel with providers/consumers | Many branches are easily forgotten |
| Tag/commit pinning | Reproducible builds and audits | Requires a process to bump references |
| Independent contract versioning | Contracts have a truly separate lifecycle | Mapping to provider artifacts must stay clear |

Never use a branch name as an artifact version. Branches change contents; only immutable commits/tags identify the exact built source.

## 12. Where do consumers get stubs?

Whether contract sources live with the provider or in a separate repository, consumers should generally not clone the entire provider repository just to test their client. The provider build generates stub artifacts and publishes them to a Maven-compatible repository or SCC-supported distribution mechanism.

Example consumer test:

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example:inventory-service:4.2.0:stubs",
    stubsMode = StubRunnerProperties.StubsMode.REMOTE
)
class OrderServiceContractConsumerTest {
}
```

The consumer test uses the stub server started by Stub Runner, then invokes Order Service's real client. Example artifact coordinates are illustrative; group/artifact/version/classifier must match how the provider publishes stubs.

Benefits:

- Consumers do not depend on the provider's source layout.
- Consumers use the exact built/published stub version.
- Providers can reorganize contract sources without forcing consumers to clone new repositories.
- Artifact repositories provide version history and reliable re-downloads.

However, green stub tests **do not prove the running provider runtime is working properly**. Generated provider tests must still run in provider CI. Consumer integration tests must also verify that the real adapter uses the right stub version.

## 13. Stub artifact versions differ from contract source revisions

One contract revision can generate a stub artifact in a specific provider build. For example:

```text
Contract source revision: C-82d9b17
Provider build: I-4f2c301
Stub artifact:
  com.example:inventory-service:4f2c301:stubs
```

Stub artifact versions usually link to provider application versions/builds so consumers know which stub they are testing. Yet the contract repository revision is a separate input. A provider build might keep code unchanged while bumping the contract revision, yielding a different verification/stub outcome; therefore record provenance.

Never use the same version string ambiguously for:

- Git contract revision.
- Provider application version.
- Maven stub artifact version.
- Business API version.
- Spring Cloud Contract plugin version.

These values can be mapped to one another, yet are not automatically synonymous.

## 14. A separate repository can be Git, not Pact Broker

A separate Git repository can hold contract DSLs and be checked out by the provider plugin. It is a **file source**.

Pact Broker is an application storing Pact interactions, application versions, verification results, branch/environment metadata, and compatibility relationships. It is not simply a Git server holding Groovy files.

| Component | Primary data | Role |
|---|---|---|
| Provider Git repo | Java/Spring implementation, base classes | Builds the provider application |
| Contract Git repo | Groovy/YAML contract sources | Versions and reviews contract sources |
| Maven/Artifact repository | Stub JARs, application artifacts | Distributes build outputs |
| Pact Broker | Pact contents, verifications, versions, deployments | Coordinates consumer-driven compatibility evidence |
| CI system | Build/test/publish/deploy workflows | Connects steps and enforces gates |

Do not configure SCC's remote contract repository with a Pact Broker URL unless a specific integration is explicitly designed for it. SCC's contract DSL retrieval mechanism and the Pact Broker API are two different protocols/models.

## 15. Storing with the provider repository in a monorepo

A monorepo may contain multiple services:

```text
platform/
  services/
    inventory-service/
      src/main/
      src/test/resources/contracts/
    order-service/
      src/main/
      src/test/
    shipping-service/
      src/main/
      src/test/
```

If each service can build and deploy independently, placing contracts with each provider subproject can be very clean. Each SCC plugin points to its own contracts directory and generates tests for the right provider.

Avoid:

- Sharing one contracts folder across multiple providers without clear ownership.
- OrderService's build accidentally generating tests from InventoryService's contracts.
- Publishing stub artifacts from a source revision not matching the corresponding service commit.
- Path filters skipping contract tests when contract or provider code changes.
- Using a shared base test class that seeds data for or targets the wrong provider.

A monorepo does not force a separate contract repository. Base the decision on ownership and lifecycle, not merely because services share a Git repository.

## 16. Shared contract repositories and multi-consumer ownership

One contract can interest multiple consumers. For instance, Inventory Service returns reservation responses to OrderService and ShippingService. A separate repository can help teams review together, yet **does not mean every consumer needs the exact same stub mapping**.

Split contracts cleanly by provider and interaction:

```text
inventory-contracts/
  inventory-service/
    reservation/
      createReservation.groovy
      getReservation.groovy
    stock/
      getAvailability.groovy
```

Each file should clarify:

- Provider owner.
- Business purpose/consumer need.
- Request/response or message interaction.
- Required provider state.
- Clear matching rules.
- Version/deprecation policy if applicable.
- Reviewers representing affected teams.

When consumers have different needs, do not force one giant contract containing every field of every consumer. Contracts must protect published interactions while staying clear enough for the provider to know which commitment is being verified.

## 17. Contract repositories and API governance

Separate repositories usually entail more governance. Define:

**Who may author contracts?** Consumer teams may propose changes, yet the provider owner must participate.

**Who may approve?** Breaking or semantic changes require review by API/domain owners.

**When is a contract considered accepted?** A merged pull request may only mean an accepted proposal, not yet proof that the provider implementation passes.

**When is it released?** When provider generated tests pass and stub artifacts are built/published per version policy.

**When is it retired?** When consumers no longer use the old interaction and deprecation is complete.

Workflows can track states in PR/issue/project-management systems rather than adding arbitrary custom fields to SCC DSL. Keep the contract format focused on describing interactions while governance states live in appropriate metadata/review systems.

### 17.1. Breaking changes require a migration plan

For example, deleting response field `reservationId` and replacing it with `id`. Before merging:

1. Identify which consumers use `reservationId`.
2. Keep the old field during a compatibility period if possible.
3. Add the new field and let consumers migrate.
4. Test stubs/generated tests against affected consumer versions.
5. Track adoption/deployment.
6. Remove the old field only once dependent consumers have upgraded.

A separate contract repo does not automatically make breaking changes safe. It only helps review and versioning; rollout decisions still require compatibility evidence and deployment plans.

## 18. Security and supply chain for remote contracts

When a provider build downloads contracts from another Git repository, the build depends on an input external to the provider source. Protect against risks:

- Grant read-only access only to necessary repositories, never write tokens if the build only fetches.
- Use credentials from the CI secret store.
- Pin revisions and validate branch/tag sources per policy.
- Protect branches/tags from force pushes or unreviewed modifications.
- Never execute arbitrary scripts fetched from the contract repository during builds.
- Review contract DSL like code because Groovy DSL can execute code during builds depending on plugin evaluation.
- Restrict build runner privileges and separate production secrets from test jobs.
- Store resolved commit SHAs and artifact provenance.
- Review dependency/plugin version changes independently of contract changes.

Groovy DSL is a code-like contract definition; do not treat that repository as harmless plain data. Anyone able to modify contract sources can influence provider tests/stub generation. Apply code review, protected branches, and proper CI permissions.

### 18.1. Do not expose Git secrets in build output

If Maven/Gradle prints debug logs or exceptions containing URLs with embedded tokens, credentials can leak. Use proper credential helpers/CI integrations, enable redaction, never put tokens directly in committed URLs, and rotate immediately if leakage is suspected.

## 19. Consistency between provider tests and stub artifacts

A sound build must ensure provider tests and stub artifacts are generated from the **same contract revision**. If provider tests use contract C-10 while stub packaging uses C-11, consumers may test against stubs for which the provider has not proven compatibility.

Desired workflow:

```mermaid
flowchart TD
    A[Resolve contract revision C-10] --> B[Generate provider tests from C-10]
    A --> C[Generate stub mappings from C-10]
    B --> D[Run tests against provider]
    D --> E{Provider verification PASS?}
    E -->|No| F[Do not publish as verified release]
    E -->|Yes| G[Package stub artifact from C-10]
    G --> H[Publish artifact with provider build provenance]
    H --> I[Consumer downloads exact stub version]
```

This is a provenance principle; actual tasks/goals may have different plugin phases, yet you must verify the same contract input is used. Never let a job fetch a remote branch a second time after the branch moves to another revision.

### 19.1. Generated tests pass yet stubs do not match?

Possible causes:

- Two build phases fetched two different contract revisions.
- A plugin configuration overrode the contracts directory.
- An old stub artifact remained in cache or the Maven repository.
- An artifact version was overwritten with different contents.
- Consumers downloaded the wrong version.
- Generated tests or stubs were customized inconsistently.

Store the contract revision, provider build version, and stub artifact version for investigation. Avoid reusing the same Maven version for modified stub contents; artifact versions must be immutable.

## 20. Choosing a model by scenario

| Scenario | Usually sensible choice | Why |
|---|---|---|
| One provider team owns the API, contracts change with code | Same provider repository | Review and version in one commit |
| Contracts serve a single provider without central governance | Same provider repository | Fewer coordination steps |
| Multiple teams review contracts before implementation | Separate repository | Separates review permissions and lifecycle |
| Contracts are a shared product of a platform/API team | Separate repository | Independent ownership and policies |
| Multiple independently deployed providers in a monorepo | Contracts per provider subproject or separate repo per ownership | Avoids blurring boundaries |
| Need to audit contract revisions separately from provider releases | Separate repository or separate artifact version | Clear provenance |
| Team lacks CI revision pinning and credential management | Same provider repository first | Avoids fragile external dependencies |
| Provider and contracts clearly have independent release lifecycles | Separate repository | Supports separate release lines |

Do not move contracts to a separate repo merely to "keep test files tidy". Without real ownership, reuse, or audit requirements, coordination costs can outweigh the benefits.

## 21. A migration path from same-repo to separate repo

If a provider currently stores contracts under `src/test/resources/contracts` and wants to split them out:

1. **Inventory current contracts.** Identify provider ownership, interactions, base classes, matchers, and generated outputs.
2. **Finalize the new repository structure.** Keep layouts organized by provider and domain for easy mapping.
3. **Migrate content unchanged first.** Avoid changing contract semantics during the split.
4. **Configure access permissions.** Provider CI gets read access; contract maintainers get write/review access.
5. **Pin the revision in the provider build.** Start with a specific commit/tag for reproducibility.
6. **Run generated provider tests from the new repo.** Compare results against pre-migration runs.
7. **Generate stub artifacts and check consumers.** Confirm mappings did not change unexpectedly.
8. **Update ownership/review policies.** Clarify who approves contract changes.
9. **Switch CI to the new source.** Optionally keep a reconciliation period comparing old and new inputs.
10. **Delete old contracts after confirmation.** Avoid parallel edits across two sources.

During transition, strictly avoid letting the provider plugin read some contracts from a local directory and others from remote without explicit rules. Two sources could contain the same interaction with different contents.

### 21.1. Avoiding dual sources of truth

If a contract exists in both the provider repository and a separate contract repository, designate one authoritative source. The other copy should only be a generated snapshot or synchronized mirror. If both remain editable, they will inevitably diverge.

## 22. Anti-patterns to avoid

**Fetching the latest branch without pinning revisions in release builds.** Rebuilding the same commit can generate different tests/stubs.

**Using the contract repository as an unorganized dumping ground.** Files must be grouped by provider, domain, and owner to avoid boundary confusion.

**Letting consumers edit contract sources without provider review.** Consumers can propose needs, yet providers must co-approve commitments their implementation must satisfy.

**Creating stub artifacts before provider verification passes and calling them verified.** Stubs are contract outputs; passing provider tests is implementation evidence.

**Treating green consumer stub tests as production provider compatibility.** Consumer tests only prove clients handle stubs; generated provider tests must run against the implementation.

**Using a separate repository without a release policy.** Contract revisions keep shifting while provider builds cannot pin cleanly.

**Keeping stub artifact versions mutable.** Consumers can download different content under the same coordinates/version.

**Confusing a remote contract repository with Pact Broker.** SCC contract sources and Pact Broker have distinct storage and verification models.

**Mocking the entire provider in generated tests.** Tests can turn green without verifying the controller/serializer/business paths that need protection.

**Putting credentials in build files.** Easily leaks tokens through Git history and logs.

## 23. Diagnosing when the provider build cannot find contracts

| Symptom | Possible cause | What to check |
|---|---|---|
| Contract files not found | Wrong contracts directory/path | Verify plugin source path or remote repository path |
| Remote checkout fails | URL, network, credentials, or permissions | Check read access and secret injection |
| Branch checked out yet new contracts missing | Wrong branch/revision or unmerged | Inspect resolved commit and branch policy |
| Zero generated tests | Empty contracts path or plugin config not applied | Inspect plugin execution/contract count |
| Generated tests fail to compile | Base class/package/import or DSL mismatch | Inspect generated sources and base class config |
| Tests fail after splitting repos | Different content/revision or wrong state setup | Compare contract revisions, matchers, and provider fixtures |
| Consumer stub fails to download | Stub artifact unpublished or wrong coordinates | Check group/artifact/version/classifier |
| Consumer gets stale stub | Cache/mutable version or dependency resolution | Pin version, refresh intentionally, inspect artifact provenance |
| Provider tests pass yet consumer fails | Different stub revision or consumer uses different adapter | Compare contract revision, generated mappings, and client |
| Build passes locally yet fails in CI | Different credentials, network, branch, or plugin version | Compare environments and resolved inputs |

Do not merely increase checkout retries if the root cause is permission denied or a nonexistent branch. Failing fast with the contract repository URL (redacted), revision, path, and plugin version speeds investigation.

## 24. Checklist for choosing and operating contract storage

- [ ] Each contract has an explicit provider owner and interaction purpose.
- [ ] Decided between provider repository and separate repository based on ownership/lifecycle.
- [ ] If in the provider repo, the plugin points to `src/test/resources/contracts` or the configured path.
- [ ] If in a separate repo, the provider build has minimal read access and pinned revisions.
- [ ] Floating branches are not used as the sole source for reproducible release builds.
- [ ] Contract revisions are recorded in build provenance.
- [ ] SCC plugin/dependency versions are locked and compatible with Java/Spring/Gradle/Maven.
- [ ] Groovy/YAML contracts are reviewed like code affecting generated tests/stubs.
- [ ] Generated provider tests run on the real implementation with isolated provider states.
- [ ] Provider builds publish stub artifacts only after the appropriate verification process.
- [ ] Stub artifacts are immutably versioned and traceable to provider builds/contract revisions.
- [ ] Consumers use Stub Runner to load the right stub artifact/version.
- [ ] Do not confuse contract source repos, stub artifact repositories, and Pact Broker.
- [ ] No two authoritative sources edit the same contract concurrently.
- [ ] Breaking changes have consumer/provider review and migration plans.
- [ ] Remote repository credentials stay in secret stores, never committed or logged.
- [ ] CI clearly reports resolved contract revisions, generated test counts, and produced stub artifacts.
- [ ] Builds do not silently pass when zero contracts/tests are found.
- [ ] Monorepos isolate contracts by independent provider without blurring ownership.
- [ ] When migrating repositories, compare generated tests and stub outputs before dropping old sources.

**Conclusion:** storing contracts with the provider keeps **contracts, implementation, and build history together**, making it usually the simplest and most reproducible option when the provider team owns the API. A separate repository helps when **independent governance, review, reuse, or contract lifecycles** are required, yet demands explicit rules for ownership, revision pinning, credentials, and provenance. Whichever model you choose, SCC still needs to generate provider tests from the right contract source, execute them against the real implementation, and publish stub artifacts from the same revision. Distinguish contract source repositories from stub artifact repositories and Pact Broker so each component supplies the exact evidence needed by provider and consumer CI.
