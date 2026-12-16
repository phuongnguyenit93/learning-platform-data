# Distributing Stubs and Contracts Across Independent Repositories

In a multi-repository architecture, consumers and providers are usually developed, built, and released by separate pipelines. A consumer needs to know the exact API or message a provider commits to supporting; a provider needs to receive new contracts to verify before release; and consumer integration tests sometimes need a downloadable stub without checking out the provider's source code.

If two teams share contracts by sending files over chat, copying JSON into another repository, or overwriting a fixed-name artifact, compatibility evidence quickly becomes unreliable. A consumer may test against an old stub while the provider has changed the contract; a provider may verify a new Pact while the consumer uses a stub from a different build; and CI has no way of knowing which repository must rerun when a contract changes.

This lesson belongs to the **Multi-Project Integration** chapter of the practical module on Java/Spring contract testing with Pact, Pact Broker, and Spring Cloud Contract. It focuses on organizing contract storage, distributing stubs across independent repositories, identifying versions, triggering cross-project pipelines, and ensuring consumers and providers rely on the same source of evidence.

## 1. Why is a shared distribution mechanism needed?

Suppose there are three repositories:

- `order-service`: consumer calling inventory APIs.
- `inventory-service`: provider owning stock endpoints.
- `order-acceptance-tests`: repository running integration tests for ordering flows.

Each repository has its own lifecycle:

| Repository | Primary owner | Contract-related work |
|---|---|---|
| `order-service` | Order team | Writes consumer Pacts, publishes Pacts, and runs consumer tests |
| `inventory-service` | Inventory team | Manages the API, verifies Pacts, and generates stubs if using Spring Cloud Contract |
| `order-acceptance-tests` | Quality/Platform team | Downloads suitable stubs and runs integration tests against selected versions |

Repositories should not need direct access to one another's working trees for everyday builds. Instead, contracts and stubs are exchanged through a version-identified system:

- **Pact Broker** stores consumer-published Pacts, verification results, and version/branch/deployment data to assess compatibility.
- **Artifact repository** such as a Maven repository or container/package registry distributes versioned stub artifacts.
- **Git repository** stores contract sources and test code managed by the owning team.
- **CI/CD** orchestrates builds, publishing, verification, notifications, and deployment gates.

Each tool plays a distinct role. The Pact Broker manages Pacts and verification evidence; a Maven repository distributes stub JARs; Git hosts contract sources for review. They should not be treated as interchangeable stores.

## 2. Choosing the distribution model by tool

Pact and Spring Cloud Contract follow different distribution workflows.

| Aspect | Pact + Pact Broker | Spring Cloud Contract |
|---|---|---|
| Contract source | Consumer generates Pacts from interactions it truly needs | Contract DSL is typically managed in the provider's repository |
| Contract distribution | Consumer publishes Pacts to the Broker | Contract sources build with the provider or come from a configured SCM source |
| Provider verification | Provider fetches Pacts using selectors and runs verification | Plugin generates provider tests from contracts and runs them against the provider app |
| Stub distribution | Pact mock server serves consumer tests; Pact files can be fetched from the Broker to spin up mocks when needed | Provider build generates stubs and publishes them as an artifact, typically a `stubs` JAR |
| Compatibility evidence | Verification results and Matrix in the Broker | Generated test results, artifact/version, and pipeline policy |
| Deployment decision | `can-i-deploy` based on the Broker Matrix | CI/CD gates based on tests/artifacts/versions or integrated with Pact Broker if both are used |

**Do not force both tools into the same repository model.** If a project uses Pact, let consumers publish Pacts and providers verify them. If a project uses Spring Cloud Contract, manage contract sources, generated tests, and stubs by SCC artifact/version. An organization can use both across different boundaries, provided the source of truth is explicitly documented for each interface.

## 3. Pact distribution model across repositories

In Pact, the consumer authors contracts driven by its needs. Consumer CI runs tests against the Pact mock server, generates a Pact file, and publishes it to the Pact Broker with an immutable consumer version.

Provider CI downloads the Pacts it needs to support using consumer version selectors, runs verification against the provider implementation, and publishes results under a specific provider version.

```mermaid
flowchart LR
    subgraph C["Repository: order-service"]
      CT[Consumer tests] --> PF[Generate Pact]
      PF --> PUB[Publish Pact]
    end
    PUB --> B[(Pact Broker)]
    B --> SEL[Provider selectors]
    subgraph P["Repository: inventory-service"]
      SEL --> PV[Provider verification]
      PV --> RES[Publish verification result]
    end
    RES --> B
    B --> G[Compatibility Matrix]
    G --> D[can-i-deploy]
```

This flow does not require the provider to check out the consumer repository. The provider only downloads published Pacts along with the metadata needed to identify the consumer version and branch.

Consumer CI is responsible for checking out an exact commit, running tests, generating Pacts, publishing with an immutable consumer version, attaching branch metadata, and saving build/report links. Provider CI is responsible for building the implementation, fetching Pacts via selectors, preparing provider states, running verification against a real target, publishing results with the provider version, and archiving reports.

The Pact Broker serves as the contract exchange point between the two repositories; consumer and provider retain ownership of their own code and pipelines.

## 4. Pact Broker is not a Maven repository hosting stub JARs

A common misconception is thinking that publishing a Pact to the Broker automatically publishes a stub artifact that every repository can pull as a Maven dependency.

The Pact Broker stores Pact documents and verification/deployment metadata. It powers consumer-driven contract testing workflows and the compatibility Matrix. It does not automatically convert each Pact into a Maven dependency with `groupId:artifactId:version` coordinates.

When consumer tests use the Pact mock server, the mock server is built from the Pact during consumer tests. If a separate integration repository needs to simulate the provider, it can retrieve the appropriate Pact file and launch a mock server or use an equivalent mechanism from Pact tooling. Pin the Pact version/URL rather than pulling an arbitrary latest Pact.

For Spring Cloud Contract, a `stubs` JAR can be published as an artifact for consumer tests to load via Stub Runner. That follows a separate artifact repository model.

## 5. Spring Cloud Contract distribution model across repositories

With Spring Cloud Contract, contract sources normally live in the provider's repository because the provider maintains the contracts and generated tests verifying its implementation.

For example, `inventory-service` holds the contract DSL under `src/test/resources/contracts`. The SCC plugin generates provider tests and stubs from those contracts; the provider build runs the generated tests, packages a `stubs` JAR, and publishes it under the same version. `order-service` or `order-acceptance-tests` declares the stub dependency and uses Stub Runner to download the artifact.

```mermaid
flowchart TD
    subgraph P["Repository: inventory-service"]
      DSL[Contract DSL] --> GEN[Generate provider tests and stubs]
      GEN --> TEST[Run generated provider tests]
      TEST --> JAR[Build stubs JAR]
      JAR --> PUB[Publish versioned artifact]
    end
    PUB --> R[(Maven artifact repository)]
    subgraph C["Repository: order-service / acceptance tests"]
      DEP[Declare stub coordinate] --> SR[Stub Runner]
      SR --> R
      SR --> MOCK[Start stub server]
      MOCK --> CT[Run consumer/integration tests]
    end
```

The provider build checks the contract source against the implementation. The consumer build simply downloads the chosen stub version and runs tests. The consumer team does not need to copy the contract DSL from the provider.

An illustrative repository layout:

```text
inventory-service/
  src/
    main/java/
    test/java/
    test/resources/
      contracts/
        stock/
          get-stock.groovy
          reserve-stock.groovy
  build.gradle
```

The contract DSL is reviewed like code: it has owners, change history, pull requests, and CI checks. Never edit generated provider tests or stubs manually. Update the contract source or implementation, then rerun generation so artifacts reflect the source faithfully.

## 6. Publishing stub JARs to an artifact repository

The Spring Cloud Contract plugin can produce a stub artifact from contract sources. How publishing works depends on Maven/Gradle, plugin version, and your repository setup. Artifact coordinates typically follow:

```text
groupId    = com.example.inventory
artifactId = inventory-service
version    = 2.8.0
classifier = stubs
extension  = jar
```

These coordinates allow the consumer repository to specify exactly which stub to download:

```text
com.example.inventory:inventory-service:2.8.0:stubs
```

This illustrates Maven coordinates; exact classifier declaration and repository URLs must match the artifact actually published by the SCC plugin.

A project can use Maven Publish to publish the artifact created by the SCC plugin. Repository and credential configuration can take this form:

```kotlin
publishing {
    repositories {
        maven {
            name = "internalReleases"
            url = uri(
                providers.gradleProperty("releasesRepositoryUrl").get()
            )
            credentials {
                username = providers.gradleProperty("repoUser").orNull
                password = providers.gradleProperty("repoPassword").orNull
            }
        }
    }
}
```

The snippet above illustrates only repository and credential setup; it does not itself create the stubs JAR. You must declare a publication pointing to the `stubs` classifier artifact generated by the SCC plugin. Never commit real usernames or passwords to source control; CI injects credentials from a secret store.

A consumer can declare the dependency:

```kotlin
dependencies {
    testImplementation(
        "com.example.inventory:inventory-service:2.8.0:stubs"
    )
}
```

The consumer needs the corresponding internal repository configured for dependency resolution. When using Stub Runner remote mode, declaring the stubs JAR as a compile-time dependency is not strictly necessary; Stub Runner can fetch the artifact from the configured coordinates.

## 7. Loading stubs with Spring Cloud Contract Stub Runner

Stub Runner lets consumer tests start a stub server from a published artifact. A test can declare:

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example.inventory:inventory-service:2.8.0:stubs:0",
    stubsMode = StubRunnerProperties.StubsMode.REMOTE
)
class OrderInventoryIntegrationTest {
    // Consumer calls the stub server started by Stub Runner.
}
```

The `ids` string in the example illustrates group, artifact, version, classifier, and port. Exact syntax and port mapping must match your Spring Cloud Contract version. `REMOTE` instructs Stub Runner to fetch the artifact from the configured repository; `LOCAL` uses an artifact already in the local repository, while `CLASSPATH` uses stubs present on the classpath in matching setups.

Consumer tests can inject the URL/port supplied by Stub Runner and point the consumer's HTTP client at the stub. Never hardcode the production provider URL.

Use explicit versions in CI release and reproducible test runs. Only use a dynamic version such as `+` if a workflow intentionally wants the newest build and accepts non-reproducibility. Record the downloaded stub version in test reports; do not let local caches hide the fact that a remote repository artifact was updated.

## 8. Contract sources and stub artifacts must be traceable

A stub JAR should trace back to the repository holding the contract source, commit SHA, provider version, build run, SCC plugin version, artifact coordinate/checksum, and generated provider test results.

Example provenance manifest:

```json
{
  "provider": "inventory-service",
  "providerVersion": "2.8.0",
  "sourceRepository": "https://git.example.com/platform/inventory-service",
  "sourceCommit": "8f3a1c9d4b2e7a6f",
  "contractPath": "src/test/resources/contracts",
  "buildRun": "run-842",
  "plugin": "spring-cloud-contract",
  "stubArtifact": {
    "coordinate": "com.example.inventory:inventory-service:2.8.0:stubs",
    "sha256": "4c91..."
  }
}
```

This is an illustrative manifest generated by CI, not a default SCC format. Store it alongside the artifact or in build metadata so when a consumer test fails, the team knows precisely which contract revision produced the stub.

## 9. Version management to prevent overwriting stubs

A stub is an artifact consumers use to simulate a provider. If the same version coordinate is republished with different content, test results become non-reproducible.

Never publish different contents under a release version such as `2.8.0`. Use immutable release versions for released contracts/stubs; snapshot or build versions with clear rules for development branches; commit SHAs or CI build IDs in metadata; artifact digests; and repository policies forbidding release artifact overwrites.

| Artifact | Used for | Rule |
|---|---|---|
| `2.8.0` | Consumer release regression | Immutable |
| `2.9.0-rc.1` | Release candidate testing | Immutable once published |
| `2.9.0-SNAPSHOT` | Continuous development integration | Mutable per repository policy; never use as release evidence |
| `2.9.0-build.842` | Specific build | Immutable, tied to run ID |
| `8f3a1c9d` | Version by source commit | Reuse only if the corresponding artifact is genuinely identical |

Dynamic versions make automatic stub updates convenient but reduce reproducibility. For pull request CI, branch/build versions can be used. For releases, pin exact versions or digests.

## 10. Branches and environments when distributing stubs

Independent repositories can have multiple parallel development branches. Consumer `order-service` has a feature branch testing a new API; provider `inventory-service` has a feature branch changing a response; `main` must still remain compatible with production consumers.

Do not let a consumer feature branch arbitrarily pull the newest stub from provider `main` and conclude two feature branches are compatible. Define the relationship between branches explicitly:

| Consumer branch | Stub/provider branch | Purpose |
|---|---|---|
| `main` | `main` or release stub | Protects primary development integration |
| `feature/order-v2` | Published stub from `feature/stock-v2` | Verifies coordinated changes |
| `release/2.8` | Stub version `2.8.x` | Regression on the release line |
| Consumer production version | Deployed provider version | Protects running compatibility |

With Pact, branch metadata and selectors help pick the right Pacts. With SCC, artifact version, repository path, or snapshot channels must represent branches and builds cleanly. Do not treat a branch name as proof of compatibility; provider verification or test results provide that evidence.

An artifact built from branch `feature/stock-v2` is not necessarily deployed to staging. Branch, version, and environment are three separate attributes. Deployment records must reflect the actual state of each environment.

## 11. Provider pipeline: generate, verify, and publish stubs

A provider pipeline can execute:

1. Check out a specific source commit.
2. Compile and run unit tests.
3. Generate provider tests and stubs from contract sources.
4. Run generated provider tests against Spring Boot.
5. Build the provider JAR/container.
6. Package the `stubs` JAR.
7. Publish both the provider artifact and stub artifact with immutable versions.
8. Generate the provenance manifest.
9. Publish test reports and build links.
10. Notify consumer repositories or emit an event when a new stub version is ready.

Never publish a release stub if generated provider tests fail. If an artifact is published prior to test completion as a pipeline optimization, place it in a staging/quarantine repository and do not mark it release-ready until all gates pass.

You can split jobs into `contract-check`, `package`, `publish`, and `announce`. The `publish` job must depend on test results and the exact artifact from the build. Never rebuild inside the `publish` job if doing so could produce different bytes.

## 12. Consumer pipeline: fetch the right stub and run tests

A consumer repository can check out the consumer commit, select the stub version per release/branch configuration, download the artifact, verify its checksum/metadata, start Stub Runner, configure the consumer's base URL to point to the stub, run integration/consumer tests, and record the stub version used in the report.

If consumer tests run against the Pact mock server, there is no need to download an SCC stub for the same interaction. Choose one consistent mocking mechanism so two data sources do not return conflicting responses.

A version can be passed via a Gradle property:

```kotlin
val inventoryStubVersion =
    providers.gradleProperty("inventoryStubVersion")
        .orElse("2.8.0")

dependencies {
    testImplementation(
        "com.example.inventory:inventory-service:" +
            inventoryStubVersion.get() + ":stubs"
    )
}
```

This illustrates passing a version via a Gradle property. CI can pin the value in the pipeline or version catalog; avoid letting local developers and release pipelines accidentally use different values without recording them.

## 13. Distributing contract sources via Git submodules or direct checkout

Some teams consider having the consumer check out the provider repository and read contract sources directly. This can work for tooling or within a monorepo, but has drawbacks across independent repositories:

- The consumer build becomes coupled to the availability and Git permissions of the provider repository.
- Provider branch/revision must be pinned separately.
- The consumer might read unpublished or provider-untested contract sources.
- Source checkout does not provide prebuilt stub artifacts.
- CI must manage multiple credentials and checkout strategies.

Git submodules or multi-repo checkouts may help during coordinated development workflows, yet should not be the sole runtime stub distribution mechanism for release pipelines.

If Git is used to share contract sources, pin exact commits and record them in provenance. With SCC, `stubs` JAR artifacts are usually more convenient for consumer tests because stubs are packaged and fetchable through a Maven repository.

## 14. Do not send Pact files or stubs manually over chat

Copying a Pact JSON file from a developer's machine into the provider repository can be handy for quick investigation, yet it does not form a reliable distribution workflow:

- It is unclear which consumer commit produced the file.
- It could be modified after generation.
- Consumer version and branch metadata are missing.
- It does not automatically trigger provider verification.
- No verification result is attached to a provider version.
- It is easy to pick up a stale file by mistake.

Publish Pacts from consumer CI to the Broker. When exchanging a copy for debugging, preserve the original Pact file and metadata, label it explicitly as an investigative copy, and never treat it as the official contract source.

Similarly, never attach a stub JAR to email or chat as a release mechanism. Publish artifacts to a repository with versions and digests so consumers fetch them by coordinates.

## 15. Triggering cross-repository pipelines

When a consumer publishes a new Pact or a provider publishes a new stub, related repositories need to know so they can run appropriate tests. Common mechanisms include Pact Broker webhooks, cross-project pipeline triggers, repository dispatch/event buses, scheduled compatibility checks, consumer pipelines proactively pulling pinned stub versions, and release orchestration driven by a dependency graph.

### With Pact

The consumer publishes a new Pact to the Broker. A Broker webhook can trigger the provider verification pipeline. Provider CI fetches Pacts by selectors, verifies them, and publishes results. Consumer/provider deployment pipelines then use `can-i-deploy` to evaluate candidate versions.

A webhook is only a signal to start work, not proof that verification finished. Consumer/provider pipelines must observe actual status and keep deployment gates closed until the Broker holds results.

### With Spring Cloud Contract

The provider publishes a new `stubs` JAR version. CI can trigger consumer repositories that need to test against the new stub. Consumers download the exact artifact version, run tests, and report outcomes back to pipeline orchestration or a status dashboard.

Do not trigger every consumer on every change when a dependency graph identifies which consumers actually use that provider. For shared API changes, however, maintain a consumer owner list and clear test coverage policy.

## 16. Webhooks and events must be idempotent

An event can be redelivered due to timeouts, retries, or broker delivery semantics. Pipeline triggers must handle duplicate events:

- Use an event ID or a combination of Pact version and build ID as an idempotency key.
- If a provider verification job is already running for the same event, avoid spawning duplicate jobs.
- If a prior job failed due to infrastructure issues, allow controlled retries.
- Persist the received event payload and created job ID.
- Do not mark an event complete before verification results or artifacts are successfully published.

For stub publication, if the same artifact version already exists with a different digest, fail and report a version collision. Never overwrite to patch over an earlier event.

## 17. Structuring artifact repositories and access permissions

A repository hosting stubs needs policies similar to production artifacts: separate release and snapshot/development repositories; disallow overwriting release versions; grant read-only credentials to consumer CI; grant publish rights for provider/stub artifacts solely to the provider release pipeline; enforce TLS and CI secret managers; store checksums and metadata; set appropriate retention; and audit who publishes or deletes artifacts.

| Actor | Minimum permission |
|---|---|
| Provider build | Read dependencies, publish provider/stub artifacts |
| Consumer build | Read stub artifacts; publish Pacts to Broker if using Pact |
| Provider verification | Read Pact Broker, publish verification results |
| Deployment pipeline | Read compatibility data; write deployment records upon successful deploy |
| Local developer | Read suitable artifacts; no permission to overwrite releases |

If the Pact Broker uses a dedicated token, never reuse Maven repository credentials. Separate secrets per service so access can be revoked independently. Consumer CI should never have permission to overwrite provider stubs.

## 18. Versioning and retention when multiple consumers share a stub

One provider may serve multiple consumers on different release cycles. Old stubs cannot be deleted as soon as a new stub is published if older consumers still run regression suites or maintain support release lines.

Establish retention policies based on still-deployed consumer versions, supported release branches, audit/build reproducibility windows, artifact promotion/rollback requirements, and storage cost.

An older version may no longer be the default choice yet still be needed to reproduce an incident or run release branch tests.

With Pact Broker, apply retention policies for Pact versions and verification results carefully so data required by active selectors or deployment records is not purged. Broker cleanup and Maven artifact cleanup are separate processes.

## 19. Contract changes: publish first, consume after

When a provider changes a contract, the workflow must prevent consumers from pulling a new stub before the provider implementation and generated tests are ready.

A typical sequence for compatible additive changes:

1. Provider updates the contract source.
2. Provider generated tests and implementation are updated.
3. Provider CI runs tests.
4. Provider publishes the new stub/artifact version.
5. Consumer CI is triggered or proactively bumps the stub version.
6. Consumer tests run and confirm code handles the updated request/response.
7. Provider and consumer release in a compatible order.

With Pact, the order differs because the consumer authors the Pact first: consumer publishes Pact; provider verification checks Pact; Broker stores results; deployment gates assess compatibility.

If a provider wants to remove a field or alter semantics, identify running consumer versions, provide a transition period supporting both old and new behavior where feasible, migrate consumers, verify required versions, and drop legacy behavior only once old consumers have retired or a new API version rolls out on schedule.

A new stub helps consumers detect changes, yet does not replace compatibility decisions in the Pact Broker or release orchestration.

## 20. Consumers must know which stub is in use

A test report stating only "integration tests passed" is insufficient if it does not record which stub version was tested.

Record the stub group/artifact/version/classifier, artifact URI and digest, provider source commit, build URL that created the stub, download timestamp, consumer commit/build URL, test report URL, and test profile/environment.

Example report:

```text
consumer=order-service
consumerCommit=c71d2e...
consumerBuild=run-901
provider=inventory-service
stubCoordinate=com.example.inventory:inventory-service:2.8.0:stubs
stubDigest=sha256:4c91...
stubSourceCommit=8f3a1c9d...
testResult=PASS
```

When a consumer test fails, the team can see which stub version ran and compare it against the provider contract source. When a test passes yet production fails, the report reveals if the stub was older than the running provider.

## 21. Distinguishing stub tests from provider verification

Stub tests and provider verification answer two different questions:

- **Consumer test with stub:** does the consumer send requests and read responses matching the selected stub/contract?
- **Provider verification:** does the real provider implementation satisfy the contract?

A consumer test passing against a stub does not prove the real provider returns that response. A passing provider verification does not prove consumer code integrates the stub properly or handles responses correctly across business flows.

```mermaid
flowchart LR
    A[Contract source or Pact] --> B[Stub]
    B --> C[Consumer test]
    A --> D[Provider verification]
    D --> E[Provider implementation]
    C --> F[Consumer compatibility evidence]
    D --> G[Provider compatibility evidence]
```

With Pact, consumer tests generate Pacts via a mock server while provider verification runs against the real provider. With SCC, the same contract source generates both provider tests and stubs. Regardless of tool, run both consumer and provider sides according to the role of each piece of evidence.

## 22. Controlling caches to avoid stale stubs

Maven/Gradle caches and Stub Runner caches can cause a consumer to keep using an older artifact even after a new version is published.

Countermeasures:

- Use immutable versions and bump versions whenever contracts change.
- Never reuse a release version for different content.
- For snapshots, understand metadata/update policies and cache TTLs.
- Log actual coordinates, versions, and digests in reports.
- When investigating, confirm whether an artifact came from local cache or the remote repository.
- Do not wipe the entire cache on every build unnecessarily; instead pin versions and verify metadata.

If an artifact with the same version has different digests locally and remotely, treat it as a repository immutability/provenance failure. Never accept a green test from an artifact of untraceable origin.

## 23. Coordinating multiple consumer repositories

When one provider serves multiple consumers, catalog the dependency relationships:

| Provider | Consumer | Distribution mechanism | Owners |
|---|---|---|---|
| `inventory-service` | `order-service` | Pact Broker or SCC stubs | Inventory + Order |
| `inventory-service` | `warehouse-dashboard` | Pact Broker or SCC stubs | Inventory + Warehouse |
| `pricing-service` | `inventory-service` | Dedicated contract per boundary | Pricing + Inventory |

The catalog can be maintained in a service registry, Backstage catalog, or architecture documentation. The takeaway is knowing who consumes a contract in order to trigger tests, announce breaking changes, and retain needed artifacts.

Do not infer consumers solely from repository names. One service may use several providers; one provider may have external consumers. Ownership and dependency mappings must be actively maintained.

## 24. Handling consumer stub download failures

A stub download failure is not a contract mismatch.

| Symptom | Common cause | Resolution |
|---|---|---|
| 401/403 | Credentials or permissions | Check read-only token and repository ACL |
| 404 | Wrong coordinates/version/classifier or artifact not yet published | Check provider build and coordinates |
| Timeout | Repository/network unavailable | Bounded retries, keep test blocked |
| Checksum mismatch | Artifact altered or corrupt cache | Stop and verify digest/provenance |
| Stub Runner cannot find port | Incorrect `ids`/port configuration | Check classifier and port mapping |
| Consumer calls wrong provider URL | Base URL does not point to stub | Check test profile and client configuration |
| Stub returns stale response | Wrong version or cache | Log actual version, pin the new version |
| Stub does not match request | Contract/stub mismatch or consumer sends wrong request | Inspect mapping report and test request |

Never turn an artifact download failure into a `PASS` by falling back to the production provider. If the repository is unavailable, consumer tests must report an infrastructure error and preserve the missing evidence state.

## 25. Handling provider verification not receiving a new Pact

With Pact, a consumer publishes a Pact yet provider CI may fail to pick up the new Pact because the webhook did not fire, selectors exclude the feature branch, consumer version/branch metadata is missing, the provider job uses a stale cache/Pact URL, the Broker token lacks read permissions, or verification results were published against another provider version.

Troubleshooting steps:

1. Confirm consumer CI published the Pact successfully.
2. Open the Pact Broker to inspect the consumer version/branch and Pact revision.
3. Verify whether provider selectors match that version.
4. Confirm the provider job downloads the exact Pact content.
5. Run verification and archive the report.
6. Publish results under the right provider version.
7. Confirm the Broker Matrix updates.
8. Rerun `can-i-deploy` as needed.

Do not assume a provider verified a new Pact simply because the provider pipeline recently went green. Always cross-check the exact consumer version and provider version in the Broker.

## 26. Illustrative pipelines for two independent repositories

An SCC flow expressed as pseudocode:

```yaml
# Repository: inventory-service
jobs:
  verify-and-publish-stubs:
    steps:
      - checkout:
          revision: exact-commit
      - generate_contract_tests_and_stubs: true
      - run_provider_contract_tests: true
      - package_stubs:
          classifier: stubs
      - publish_immutable_artifact:
          coordinate: com.example.inventory:inventory-service
          version: build-version
      - publish_provenance:
          source_commit: exact-commit
          build_url: current-run-url
          artifact_digest: calculated-digest
      - notify_consumers:
          event: inventory-stub-published
```

Consumer repository:

```yaml
# Repository: order-service
jobs:
  test-with-inventory-stub:
    steps:
      - checkout:
          revision: exact-commit
      - resolve_stub:
          coordinate: com.example.inventory:inventory-service
          version: pinned-version
          classifier: stubs
      - verify_artifact_digest: true
      - start_stub_runner: true
      - run_consumer_integration_tests: true
      - record_stub_version_in_report: true
```

This is pseudocode describing job dependencies, not a YAML file ready to run verbatim on a specific CI vendor. Task names, variables, and syntax must be adapted to your actual CI platform.

With Pact, replace the stub publishing step with consumer Pact publishing to the Broker; the provider pipeline is triggered to verify new Pacts and publish results. Both models can coexist provided artifact and evidence types are clearly distinguished.

## 27. Releases and promotion across environments

Stub artifacts generally do not need rebuilding for every environment. A single `stubs` JAR generated from a specific contract version can serve local, CI, and acceptance tests as long as test profiles do not depend on environment-specific data.

Provider artifacts should likewise be built once and promoted across environments. Never rebuild a stub or provider artifact in staging and reuse that version for production if its contents changed.

With Pact Broker, verification results attach to provider versions; deployment records attach versions to environments. After a successful deployment, record the deployment so selectors know which version is actually running. Never record prior to deployment.

With SCC stubs, consumer tests can pin stub versions from released providers. If a candidate provider is not yet released, use a dedicated build version in a snapshot/staging repository and do not confuse it with deployed versions.

## 28. Security and contract ownership

Contracts and stubs may contain sample data, internal endpoints, or metadata. Even though test payloads are not production data, controls are still required:

- Never put real PII or live tokens inside fixtures.
- Never embed credentials in Pact metadata, stub mappings, or repository URLs.
- Restrict permissions to publish Pacts and verification results.
- Consumers need only read access to stub artifacts.
- Providers own publish permissions for their own stubs.
- Retain audit logs for artifact publication and deletion.
- Do not use production data to seed provider state.
- Do not expose the Broker or Maven repository publicly if organizational policy requires internal access.

One repository should never have permission to modify another service's contracts or stubs without owner review. Artifact read permissions can be broader than contract source write permissions.

## 29. Design mistakes to avoid

**1. Copying contracts manually between repositories.** Causes revision drift and loses metadata. Use a Broker or artifact repository suited to your tool.

**2. Using `latest` for release tests.** Impossible to know which stub/Pact was actually used. Pin immutable versions.

**3. Overwriting a released stub version.** Makes past test results non-reproducible. Forbid overwrites and check digests.

**4. Letting consumers edit provider stubs.** Creates two sources of truth. Consumers request changes via contract sources or consumer Pacts and review with provider owners.

**5. Confusing Pact Broker with a Maven repository.** Pact files and `stubs` JARs have different lifecycles and distribution mechanisms. Use the right store.

**6. Testing only the consumer against stubs.** Does not prove the real provider implementation satisfies the contract. Run provider verification / generated tests.

**7. Testing only provider-generated contracts.** Does not prove the consumer handles the stub/response properly. Run consumer tests.

**8. Omitting stub versions from reports.** When failures occur, you cannot tell which artifact consumer tests pulled. Log coordinates, version, and digest.

**9. Non-idempotent webhooks.** One Pact publication can spawn duplicate provider jobs. Store event/job IDs and deduplicate.

**10. Purging old artifacts too soon.** Release branches or older production consumers lose reproducibility. Apply retention aligned with support policies.

**11. Publishing stubs before generated tests pass.** Consumers pull unverified artifacts. Promote only after provider gates succeed.

**12. Falling back to a real provider when stub download fails.** Changes the test target and risks side effects. Report a dependency error and keep the test blocked.

## 30. Checklist before onboarding a new repository

| Question | Acceptance criterion |
|---|---|
| Who owns the contract source? | Clear provider/consumer owner |
| Pact or Spring Cloud Contract? | Source-of-truth model defined |
| Where are Pacts published? | Broker URL and participant/version clear |
| Where are SCC stubs published? | Maven repository and coordinates clear |
| Are versions immutable? | Release versions cannot be overwritten |
| Does the consumer know which version to pull? | Pinned version or intentional selector |
| Do provider tests run before publish? | Pipeline enforces a gate |
| Do consumer tests run with the right stub? | Report records version and digest |
| Does provider verification carry a version? | Result tied to the exact provider artifact |
| Is the branch/feature workflow clear? | Selectors or snapshot channels specified |
| Are webhooks idempotent? | Event key and deduplication implemented |
| Are credentials scoped by role? | Least-privilege read/write permissions |
| How long are old artifacts retained? | Retention meets release and audit needs |
| Are traceability links recorded? | Source commit, build URL, and reports |
| When are deployment records updated? | After successful deployment |

## 31. Key takeaways

Across independent repositories, contracts and stubs must be distributed as **artifacts with clear ownership, versioning, and provenance**:

- With Pact, consumers publish Pacts to the Pact Broker; providers fetch them via selectors, verify implementations, and publish results.
- With Spring Cloud Contract, providers manage contract sources, generate provider tests and `stubs` JARs; consumers fetch stubs through an artifact repository and Stub Runner.
- Pact Broker stores contracts and compatibility evidence; Maven repositories distribute `stubs` JARs. The two stores serve different purposes.
- Consumer tests against stubs and provider verification are complementary evidence, never substitutes for one another.
- Immutable versions, digests, provenance, and reporting keep tests reproducible across repositories.
- Webhooks and pipeline triggers should be idempotent; missing artifacts or missing verification evidence must keep gates closed.
- Breaking changes require migration across supported consumer versions rather than publishing a new stub and assuming all consumers upgraded.

In Java/Spring, structure provider builds to verify contracts before publishing `stubs` JARs, configure Stub Runner so consumers fetch exact artifacts, and record versions/digests in test reports. When using Pact, maintain the consumer publish → provider verify → Broker Matrix → `can-i-deploy` flow. This allows teams to develop independently while knowing precisely which contract a consumer tested, which version a provider verified, and which artifacts are eligible to advance through the pipeline.
