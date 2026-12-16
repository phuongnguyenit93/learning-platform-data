# Pinning Stub Versions and the Risks of Using Latest

In Java/Spring service integration testing, consumers often need to simulate providers to test HTTP clients without booting the entire system. Spring Cloud Contract Stub Runner solves this by finding and launching stub artifacts produced by providers. Consumers send requests to the stub server and verify method, URL, query, headers, body, and response handling.

Problems arise when a consumer fails to pin a clear stub version and instead uses dynamic selectors such as **+** or a "latest" rule. The exact same consumer commit can execute against different stub versions across two builds. Tests may pass today and fail tomorrow even though consumer source did not change; or worse, a newer stub makes tests pass while the provider version deployed in the target environment does not yet support the new contract.

**Pinning stub versions is integral to reproducibility and trustworthiness in contract testing.** Consumer tests must know exactly which artifact was resolved, from which repository, and from which provider build. "Latest version" is a runtime resolution choice dependent on repository metadata and state at execution time—not an immutable identifier.

This lesson belongs to the **Stub Runner** chapter within contract testing automation using Pact, Pact Broker, and Spring Cloud Contract. It focuses on Spring Cloud Contract Stub Runner: identifying stub artifacts, selecting CLASSPATH/LOCAL/REMOTE modes, pinning exact versions, understanding risks of dynamic versions, and designing CI/CD so consumers always test against the right stub. The end also distinguishes Stub Runner from Pact Broker so version-selection mechanisms are never confused between the two tools.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain what a stub artifact is and why it carries its own version tied to a provider build.
2. Read artifact coordinates containing group, artifact, version, classifier, and port.
3. Configure Stub Runner via annotations or application properties.
4. Distinguish CLASSPATH, LOCAL, and REMOTE modes.
5. Pin an exact version instead of relying on dynamic selectors.
6. Explain why **+**, snapshots, or latest selectors can shift test behavior across runs.
7. Design versioning and publishing so stub artifacts carry clear provenance.
8. Manage caches, repository metadata, and dependency locking.
9. Investigate wrong-version resolution, stale artifacts, or missing artifacts.
10. Structure CI/CD so consumer tests, provider verification, and deployment compatibility use accurate evidence.
11. Distinguish Stub Runner artifact resolution from Pact Broker version selectors.
12. Establish guardrails preventing releases based on stubs not yet verified by providers.

## 2. Where do stub artifacts sit in contract testing?

Suppose **catalog-service** provides a product lookup API and **order-service** calls it. The provider team writes Spring Cloud Contract DSL describing requests and responses. The provider's plugin generates provider tests and stub mappings. Stub artifacts are packaged for consumer tests to download and run as a simulated HTTP server.

~~~mermaid
flowchart TD
    A["Provider contract DSL"]
    B["Spring Cloud Contract plugin"]
    C["Generated provider tests"]
    D["Stub mappings"]
    E["Stub artifact: catalog-service version"]
    F["Artifact repository"]
    G["Order consumer test"]
    H["Stub Runner"]
    I["Local HTTP stub server"]

    A --> B
    B --> C
    B --> D
    D --> E
    E --> F
    F --> H
    G --> H
    H --> I
    G --> I
~~~

Two separate branches of evidence exist:

- **Provider verification:** generated tests run against the real catalog implementation in a test environment. Results show whether that provider build satisfies the selected contract.
- **Consumer stub test:** the order client calls the contract-generated stub. Results show whether the client builds requests and handles sample responses matching the stub.

Consumer tests do not by themselves prove deployed provider versions exhibit that behavior. Stub artifacts can exist and work cleanly even before the provider deploys the endpoint, or while production still runs an older provider version.

### Why does stub version matter?

A stub artifact is an input to consumer tests. If inputs change without changes to consumer source, test outcomes can change. Consequently, test reports must capture:

- Consumer build/version.
- Provider stub group/artifact/version/classifier.
- Repository or mode used for resolution.
- Contract/provider build that created the artifact.
- Corresponding provider verification result, where required by policy.

## 3. Structure of stub artifact coordinates

Stub Runner normally takes a list of stub IDs. Common coordinate format:

~~~text
groupId:artifactId:version:classifier:port
~~~

Example:

~~~text
com.example:catalog-service:2.4.1:stubs:0
~~~

Meaning:

| Component | Example | Role |
|---|---|---|
| groupId | com.example | Artifact namespace |
| artifactId | catalog-service | Provider artifact name |
| version | 2.4.1 | Specific stub artifact version |
| classifier | stubs | Distinguishes stub artifact from application JAR |
| port | 0 | Port configuration per Stub Runner syntax/behavior |

ID syntax allows optional trailing segments depending on Stub Runner version; use the format documented by your release. When classifier is omitted, Stub Runner applies plugin defaults; however, explicitly stating **stubs** clarifies to reviewers that the classified stub artifact is fetched.

Ports may be fixed or allocated from Stub Runner's configured port range. Never assume sample port numbers copy verbatim across all tests. When dynamic ports are needed, use `StubFinder`/Stub Runner APIs to retrieve actual URLs/ports rather than hardcoding endpoints.

### Version identifies an artifact, not generic "freshness"

**2.4.1** is a specific version. **+** is a dynamic selector in contexts where Stub Runner supports dynamic versions. These behave differently:

- Exact versions specify the exact artifact the consumer requests.
- Dynamic selectors delegate version choice to the resolver using metadata and repository state.
- Snapshots can be overwritten under the same logical version name depending on repository policy.
- "Newest stub" does not prove the provider deployed that new version.

## 4. Pinning exact versions in Stub Runner

Consumer test configuration via annotation:

~~~java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example:catalog-service:2.4.1:stubs",
    stubsMode = StubRunnerProperties.StubsMode.REMOTE
)
class CatalogClientContractTest {

    // Consumer HTTP client tests.
}
~~~

This is an illustrative example; package imports, Spring Boot setup, repository root, and plugin versions must match your project's dependencies. The key point is declaring **2.4.1** explicitly instead of **+**.

Equivalent configuration via properties:

~~~yaml
stubrunner:
  ids:
    - "com.example:catalog-service:2.4.1:stubs"
  stubs-mode: REMOTE
~~~

Choosing annotations or properties depends on how the project structures tests. Avoid setting one version in annotations while overriding via another property/profile without knowing precedence rules. Maintain one clear configuration source per test suite.

### When is an exact pin the right choice?

- Pull request CI requiring reproducible identical inputs.
- Regression suites comparing results across consumer commits.
- Release branches verifying against an approved contract version.
- Production-supported consumers verifying behavior matching a chosen provider version.
- Incident investigations reproducing the exact stub used in an earlier build.

Exact pinning does not mean never upgrading stubs. It means upgrading versions is a deliberate, reviewed change backed by test evidence.

## 5. Stub Runner resolution modes

Spring Cloud Contract Stub Runner supports common resolution modes:

| Mode | Stub source | Use case |
|---|---|---|
| CLASSPATH | Stub mappings already on classpath | Tests using stub artifacts added to test runtime |
| LOCAL | Local Maven repository | Developer already published/installed stubs locally |
| REMOTE | Remote artifact repository | CI or environments fetching artifacts by coordinates |

### 5.1. CLASSPATH

Use when stub artifacts already reside on the test classpath. Example consumer project adding a test dependency on stubs:

~~~kotlin
dependencies {
    testImplementation(
        "com.example:catalog-service:2.4.1:stubs"
    )
    testImplementation(
        "org.springframework.cloud:spring-cloud-starter-contract-stub-runner"
    )
}
~~~

Classifier notation in dependencies must match Gradle/Maven and project repository publishing. Stub Runner finds mappings on the classpath; no remote latest lookup runs here. Still, the dependency graph must pin versions and lock dependencies for reproducible builds.

### 5.2. LOCAL

LOCAL searches the local Maven repository, typically populated by Maven or Gradle publish-to-local tasks. Convenient during active development:

1. Provider generates stubs.
2. Provider publishes artifact to local Maven repository.
3. Consumer tests run Stub Runner in LOCAL mode.
4. Developer tests contracts without uploading to a remote repository.

Drawback: local repositories can retain old artifacts or snapshots from prior runs. If the provider forgets to republish after editing DSL, consumers test against stale stubs. Log exact coordinates and verify provenance instead of assuming local artifacts are always up to date.

### 5.3. REMOTE

REMOTE downloads stub artifacts from a configured repository, such as an internal Maven repository. Usually best for CI:

- Artifacts are published with explicit versions.
- Consumer tests resolve exact declared coordinates.
- Repositories enforce access permissions and retention.
- Build reports record downloaded artifact versions.

Remote mode does not automatically make versions immutable. If consumers specify dynamic versions, repository metadata or snapshot metadata can still shift which version resolves. Exact pins and immutable publishing remain essential.

## 6. Dynamic versions and the hazards of "latest"

A configuration such as:

~~~java
@AutoConfigureStubRunner(
    ids = "com.example:catalog-service:+:stubs",
    stubsMode = StubRunnerProperties.StubsMode.REMOTE
)
~~~

asks the resolver to pick a version matching dynamic selector **+** per Stub Runner/repository resolver capabilities. Many teams use this to grab the newest available version.

While convenient for experimentation or dev branches, it introduces risks for regression and releases:

- Provider publishes a new version, and subsequent consumer builds silently pick up the new stub.
- The exact same consumer commit can receive a different stub on the next run.
- A feature branch can publish unstable stubs and break unrelated branches.
- Caches/repository metadata can cause two machines to resolve differently or miss updates at different times.
- "Newest stub" may lack provider verification or deployment.
- When repositories hold multiple versions, resolvers pick the newest by metadata/version ordering—not necessarily the version your team intends.

**Dynamic resolution makes test inputs depend on repository state at execution time.** It saves configuration updates at the cost of reproducibility.

### Do not confuse `+` with all "latest" syntaxes

Some build systems support version ranges, `latest.release`, `latest.integration`, or custom dynamic selectors. Stub Runner's ID parser and Maven artifact resolvers differ in supported syntax. Never assume every Gradle/Maven dynamic version syntax works in **ids**.

Use only selectors supported by your project's Stub Runner version documentation. When uncertain, exact pinning is clearest.

## 7. Why does "latest" make tests non-reproducible?

Suppose `order-service` commit **a1b2c3** runs Monday morning and resolves catalog stub **2.4.1**. Monday afternoon the provider publishes **2.5.0**, renaming response field **available** to **stockAvailable**. Consumer source remains untouched.

~~~mermaid
sequenceDiagram
    participant C as Consumer build
    participant R as Artifact repository
    participant P as Provider team

    C->>R: Resolve catalog-service:+
    R-->>C: 2.4.1
    Note over C: Consumer tests PASS

    P->>R: Publish catalog-service 2.5.0
    C->>R: Resolve catalog-service:+ (rerun same commit)
    R-->>C: 2.5.0
    Note over C: Consumer tests may FAIL
~~~

Outcome:

- First run: test PASSES.
- Rerun on the exact same source commit: test FAILS.
- Consumer diff: none.
- Changed input: stub version.

This does not necessarily mean either run was buggy; the new contract may genuinely break compatibility. However, without logging the resolved version, reproducing and diagnosing the failure becomes difficult.

Worse still: the new stub describes an API the live server has not deployed yet. Consumer tests PASS against the new stub, the consumer deploys ahead of the provider, and production returns 404 or the old schema. Tests validated an **anticipated future**, not the live provider state.

## 8. Semantic versioning does not replace pinning

Teams may tag versions:

- **2.4.1**: patch release.
- **2.5.0**: minor release.
- **3.0.0**: major release.

SemVer helps when providers strictly obey compatibility rules. Still, consumers using **+** can receive any new version selected by the repository resolver. SemVer does not make dynamic selection reproducible.

Even patch versions can introduce breaking changes if release discipline slips. Conversely, a new major version may preserve legacy APIs during migration. Consumers should pin verified artifacts and bump versions deliberately via reviewed PRs.

### Artifact versions should reflect provider builds

A stub artifact should map back to:

- Provider source commit.
- Provider artifact version.
- Contract source version/commit.
- Build pipeline/run.
- Generated provider test outcome.
- Publish timestamp and repository.

If two different builds publish different bytes under the same immutable version, provenance breaks. Repositories should reject redeploying or overwriting published release artifacts.

## 9. Snapshots and mutable versions

Coordinate **2.5.0-SNAPSHOT** can resolve to different contents across publishes. Maven snapshot repositories use metadata mapping logical snapshot versions to timestamped artifacts. Consequently:

- The same **-SNAPSHOT** name does not guarantee identical bytes.
- Caches may retain an older snapshot.
- Remote metadata may update after a consumer build already resolved.
- Two concurrent CI jobs may resolve different snapshots depending on publish timing.

Snapshots aid continuous integration on development branches, yet should never serve as sole evidence for release regression or production compatibility.

### Safer strategies

- For feature branches: publish unique versions incorporating build ID or commit identity.
- For integration branches: snapshots may be used if mutability is accepted and resolved timestamps/versions are clearly reported.
- For releases: publish immutable versions without overwrites.
- For consumer regression: pin exact approved versions.
- For incident reproduction: store resolved coordinates and artifact checksums/provenance.

## 10. Configuring Stub Runner for consumer tests

A fuller example:

~~~java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example:catalog-service:2.4.1:stubs",
    stubsMode = StubRunnerProperties.StubsMode.REMOTE,
    repositoryRoot = "https://artifacts.example.test/maven"
)
class CatalogClientTest {

    @Autowired
    StubFinder stubFinder;

    @Autowired
    CatalogClient catalogClient;

    @Test
    void readsProductFromPinnedStub() {
        URL stubUrl =
            stubFinder.findStubUrl("com.example", "catalog-service");

        catalogClient.setBaseUrl(stubUrl.toString());

        Product product = catalogClient.findById("KB-42");

        assertEquals("KB-42", product.id());
    }
}
~~~

This is a conceptual example; client base URL injection, bean lifecycles, and **repositoryRoot** depend on framework version and application structure. Production code need not expose setters; URIs can be injected via Spring test properties or test-scoped client configs.

Key notes:

- **ids** pins exact provider stub version **2.4.1**.
- **stubsMode=REMOTE** selects remote repository resolution.
- **repositoryRoot** points to the artifact repository.
- **StubFinder** retrieves the launched stub's URL without assuming fixed ports.
- Tests exercise the real **CatalogClient**, never bypassing the client with test helpers.
- Never put repository credentials in source; use CI secrets or credential providers.

### Do not hardcode stub ports

When multiple stubs run concurrently, each stub receives a port per runner configuration. Retrieve URLs via `StubFinder` or supported port injection. Hardcoding **localhost:8080** risks hitting unrelated apps or stubs, especially under parallel JUnit/Gradle execution.

## 11. Configuring via application properties

Configuration can live in a test profile:

~~~yaml
stubrunner:
  ids:
    - "com.example:catalog-service:2.4.1:stubs"
  stubs-mode: REMOTE
  repository-root: "https://artifacts.example.test/maven"
~~~

Verify exact property names and binding against your Stub Runner release. Spring Boot relaxed binding typically accepts kebab-case properties, though you should never mix conflicting configuration sources.

A review-friendly pattern:

- Default test config holds exact stub versions.
- Feature branches bump versions via explicit config file diffs.
- CI injects repository credentials/URLs via environment.
- Release profiles never override versions with dynamic selectors.
- Build reports print resolved coordinates.

Avoid putting **+** in one file and an exact version in another without knowing which profile activates. That is a classic cause of local vs. CI divergence.

## 12. Pinning versions in the Gradle dependency graph

When stubs sit on the classpath as dependencies, Gradle manages them like normal dependencies:

~~~kotlin
dependencies {
    testImplementation(
        "com.example:catalog-service:2.4.1:stubs"
    )
    testImplementation(
        "org.springframework.cloud:spring-cloud-starter-contract-stub-runner"
    )
}
~~~

Here Gradle resolves the stub artifact. With Stub Runner REMOTE mode, Stub Runner resolves **ids** itself using repository configuration. Pick one clear mechanism per test setup; never add a stub artifact to the classpath while simultaneously asking Stub Runner to resolve a different version arbitrarily.

### Dependency locking

Gradle dependency locking records resolved versions for locked configurations. It helps when dependency graphs use constraints or dynamic selectors. However:

- Locking only covers configured configurations with committed lock state.
- Lock files do not freeze artifact bytes if the repository allows overwriting the same version.
- Stub Runner resolving **ids** itself may bypass Gradle's configuration graph entirely.
- Verify whether the stub artifact actually participates in the locked dependency graph.

An exact version in the Stub Runner ID is a clearer signal than trusting a lock file that may not cover Stub Runner's own resolver.

## 13. Maven dependency management and stub resolution

In Maven, managing dependency versions via parent POMs/BOMs or properties aligns Stub Runner libraries and test dependencies. Still, the **provider stub artifact** version must be specified clearly in IDs or dependency coordinates.

Conceptual example:

~~~xml
<properties>
    <catalog.stub.version>2.4.1</catalog.stub.version>
</properties>

<dependencies>
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-starter-contract-stub-runner</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

Consumer test config can then reference the property in IDs if supported by your project's binding setup; otherwise use a test profile with explicit values. Never put the provider stub version in **dependencyManagement** expecting Stub Runner annotations to read Maven properties automatically. Maven dependency management and Stub Runner **ids** are separate configuration mechanisms.

### Parent POM/BOM

BOMs manage Spring Cloud Contract toolchain dependencies/plugins along a release train. They do not decide which provider stub version consumers test against. Manage two sets independently:

- Toolchain versions (Stub Runner library/plugin).
- Provider stub artifact versions.

## 14. Publishing stub artifacts with provenance

Provider projects build stubs from contract DSL. A publishing workflow should ensure:

1. Checkout a specific provider commit.
2. Generate provider tests and stubs from contracts at that commit.
3. Run provider verification tests.
4. Collect reports, including skipped/ignored/in-progress counts.
5. Publish the stub artifact with an immutable version.
6. Record commit SHA, build URL, provider version, and contract source identity.
7. Never overwrite published release versions.
8. Announce or record artifact coordinates so consumers upgrade deliberately.

An artifact repository can store the stub classifier beside the provider artifact:

~~~text
com.example:catalog-service:2.4.1:jar
com.example:catalog-service:2.4.1:stubs
~~~

This illustrates classifier coordinates per Maven artifact conventions; actual packaging and publishing depend on plugins. Consumers need classifier **stubs**, not the application JAR.

### Never publish stubs as verified when tests did not run

Some contracts may be marked **inProgress** or ignored; plugins might generate stubs without generating or running normal provider tests. Published artifacts therefore need status/provenance:

- Were provider tests generated?
- How many tests actually ran?
- Were any tests skipped/ignored?
- Are any contracts marked in-progress?
- Did provider verification PASS for that version?

A stub artifact is a simulation package, not a deployment certificate.

## 15. Local development: avoiding stale stubs

A common mistake:

1. Developer updates contract DSL in catalog.
2. Runs consumer tests in order.
3. Stub Runner LOCAL resolves an old artifact from the local Maven repository.
4. Consumer tests fail because the stub lacks the new change.
5. Developer modifies consumer code to match the old stub or adds workarounds.
6. In reality, the provider never republished the new stub to the local repository.

How to investigate:

- Check group/artifact/version/classifier coordinates.
- Confirm mode is LOCAL, CLASSPATH, or REMOTE.
- Check timestamps and checksums of local artifacts.
- Confirm provider generation/publishing actually ran.
- Confirm consumer resolves the intended version.
- Delete cached/local artifacts only after identifying the stale artifact—do not wipe the entire repository reflexively.

### An intentional local workflow

~~~text
1. Update contract source in catalog-service.
2. Run provider generation and provider verification.
3. Publish stubs to local Maven repository with an explicit dev version.
4. Update stub version in order-service test config.
5. Run consumer Stub Runner tests.
6. Commit version/config changes once the contract is approved.
~~~

If using dynamic **+** for local exploration, mark it clearly as a shortcut; before merging, switch to an exact version or unique version specified in the PR.

## 16. CI: prevent latest from silently changing inputs

A consumer pipeline can:

1. Checkout consumer commit.
2. Read exact stub coordinates from config.
3. Resolve stub artifact from remote repository.
4. Record resolved coordinates and artifact provenance in reports.
5. Run consumer tests.
6. Upload reports and test artifacts.
7. Run compatibility gates against provider/deployed versions per policy.

~~~mermaid
flowchart TD
    A["Consumer commit"]
    B["Read pinned stub coordinates"]
    C["Resolve immutable artifact"]
    D["Record coordinate and provenance"]
    E["Run Stub Runner tests"]
    F{"Tests PASS?"}
    G["Continue compatibility/deploy gate"]
    X["Fail and investigate"]

    A --> B --> C --> D --> E --> F
    F -->|"Yes"| G
    F -->|"No"| X
~~~

In the provider pipeline:

- Generate stubs from the provider commit's contract source.
- Run generated provider tests.
- Publish provider verification evidence.
- Publish immutable stub artifact.
- Expose versions for consumer upgrades only after passing policy gates.

### Why avoid latest in release CI?

Release builds require reproducible inputs. If CI resolves **+**, the same commit can receive a new artifact simply because another team published one. That causes:

- Non-comparable regression results.
- Broken `git bisect` when tracking failures.
- Build caches holding outputs misaligned with current metadata.
- Release audits unable to identify which artifact was tested.
- Unverified new stubs slipping into consumer tests.

Dynamic selectors belong in a dedicated "compatibility against newest provider stub" job for early warnings—never replacing exact-pinned release suites.

## 17. Latest stub does not mean the newest provider is deployed

Suppose catalog publishes stub version **2.5.0** after merging new code. Consumer resolves **+** and PASSES. Meanwhile, production catalog still runs **2.4.1**.

Three versions must be distinguished:

- **Stub artifact version** resolved by consumer tests.
- **Provider application version** built and deployed.
- **Provider version running in the target environment** (deployment state).

They may share a version number, yet never assume they move in lockstep. Artifacts publish before deployment; deployments roll back; consumer tests may reuse stubs before provider rollout completes.

Therefore:

- Stub Runner tests protect clients against a contract stub.
- Provider verification protects the implementation build.
- Deployment records track which version is actually running.
- Compatibility gates must compare provider candidates with deployed/released consumer versions.

Never infer production readiness solely because Stub Runner downloaded the newest stub version.

## 18. Upgrading stub versions as a reviewed change

When upgrading from **2.4.1** to **2.5.0**, the consumer PR should clearly show:

- Old and new coordinates.
- Provider commit/build producing the new stub.
- Whether request/response contract changes affect the consumer.
- Whether consumer client code needs updates.
- Test report against the new stub.
- Provider verification result or link to evidence.
- Expected release/deployment sequence for breaking changes.

Change table:

| Component | Before | After |
|---|---|---|
| Stub coordinate | catalog-service:2.4.1:stubs | catalog-service:2.5.0:stubs |
| Provider build | old commit | new commit |
| Request contract | `GET /api/products/{id}` | unchanged |
| Response | `available: boolean` | added optional field `stockLabel` |
| Consumer behavior | reads `available` | continues ignoring new field |
| Decision | Pin `2.4.1` | Safe to upgrade after verification |

If the provider alters required fields or removes fields the consumer reads, upgrading requires consumer code changes or migration. Never use **+** to force consumers onto breaking stubs silently.

## 19. Stub version selectors and branching strategies

A monorepo or multi-branch workflow may involve:

- Provider main branch.
- Provider feature branches.
- Provider release branches.
- Provider hotfix branches.
- Multiple consumer branches.

If every consumer resolves **+** from a shared repository, a feature branch publishing a new stub can alter tests on a release branch. A better strategy:

- Use unique versions per branch build.
- Never publish provisional stubs under shared release coordinates/versions.
- Separate snapshot repositories or namespaces if needed.
- Release branches pin release stub versions.
- Main branches bump exact versions after contract review.
- Dedicated compatibility jobs test against the newest candidates.

Dynamic selectors can be useful on an integration branch, provided metadata and repositories are isolated so other branches' inputs never shift unexpectedly.

## 20. CLASSPATH mode: pin the dependency, not just the ID

In CLASSPATH mode, Stub Runner loads mappings from the classpath. If the consumer dependency graph brings in multiple stubs with the same `artifactId` and different versions, verify which artifact actually lands on the runtime classpath.

Example:

~~~kotlin
dependencies {
    testImplementation(
        "com.example:catalog-service:2.4.1:stubs"
    )
}
~~~

Risks:

- Transitive dependencies pull in a different stub artifact.
- Two versions of the same provider stub collide due to dependency conflicts.
- Classpath ordering affects resource discovery in some configurations.
- Local builds use different dependency caches than CI.
- Consumer tests fail to log which stub version actually loaded.

Use `dependencyInsight` or build dependency reports when debugging resolution; inspect actual runtime classpath resources during conflicts. Never assume the version written in a build script is always the final resolved version if conflict resolution or constraints override it.

## 21. LOCAL mode: local repositories are not a shared source of truth

A local Maven repository may contain:

- Installed release artifacts.
- Overwritten snapshot artifacts.
- Stub artifacts from old branches.
- Artifacts built from uncommitted local source under the same version.
- Multiple versions of the same provider.

This boosts local speed, yet is unsuitable as release evidence. A developer might test against an unpublished local stub missing on CI.

Rules:

- Local development may use LOCAL mode.
- Record version and artifact origin explicitly.
- Never rely on local repos to assert CI/production compatibility.
- Publish artifacts to a shared repository before consumer PRs depend on them.
- Release builds consume immutable artifacts from governed repositories.

## 22. REMOTE mode: governing repositories and caches

REMOTE mode requires clear repository governance:

- Repository URL.
- Credentials.
- Release/snapshot policies.
- Artifact retention.
- Metadata consistency.
- Proxy/network availability.
- Cache policy.

If resolving **+**, metadata caching determines when new versions appear. Even when resolving exact versions, if the repository permits overwriting existing versions, pinning cannot guarantee immutable bytes. Both conditions must hold:

1. Exact coordinates.
2. Immutable artifact publishing.

Never embed credentials in annotations or source code. Use secret stores and build/runtime credential mechanisms. Never log tokens when enabling debug resolution logging.

### Offline mode

Offline mode can make Stub Runner serve cached artifacts or fail if uncached. It never guarantees cached artifacts are current or approved. If running offline in CI, record cache keys/provenance alongside exact coordinates.

## 23. Dependency verification and checksums

For critical builds, strengthen trust with build-tool checksum/dependency verification and repository policies:

- Verify checksums of downloaded artifacts.
- Prohibit mutating bytes of published release versions.
- Store artifact digests with build evidence.
- Ensure repository mirrors/proxies do not substitute artifacts.
- Keep dependency lock/verification metadata under code review.

Remember that Stub Runner may resolve stubs through its own resolver rather than purely through Gradle's configuration graph. Confirm whether checksum/verification mechanisms cover Stub Runner-resolved artifacts. If not, add an explicit provenance/verification check rather than assuming Gradle dependency verification covers every download path.

## 24. Avoid reusing one version for different contents

Suppose the provider publishes:

- `catalog-service:2.4.1:stubs` from commit A.
- Then overwrites `2.4.1` with stubs from commit B.

Consumers pin `2.4.1`, yet two runs can receive different bytes. This violates release artifact immutability and invalidates version-based reporting.

How to prevent:

- Release repositories reject redeploys/overwrites.
- Snapshots/provisional artifacts use unique versions or isolated repositories.
- Attach commit SHA and build ID in metadata.
- Never reuse a version number after rollback.
- Whenever contents change, publish a new version.

**Pinning is meaningful only when repositories enforce version immutability.**

## 25. Multiple stub artifacts in one consumer test

A consumer may call multiple providers:

- `catalog-service`
- `inventory-service`
- `pricing-service`

Example:

~~~java
@AutoConfigureStubRunner(
    ids = {
        "com.example:catalog-service:2.4.1:stubs",
        "com.example:inventory-service:1.9.0:stubs",
        "com.example:pricing-service:3.2.2:stubs"
    },
    stubsMode = StubRunnerProperties.StubsMode.REMOTE
)
class CheckoutClientContractTest {
}
~~~

Each provider versions independently. Never apply a blanket **+** or assume all services share a release train. Consumer test reports should record every resolved coordinate.

### Ports and identity

Stub Runner can launch multiple stub servers. Retrieve ports/URLs by `groupId` and `artifactId` via `StubFinder` or your version's port-mapping mechanism. Never assume all stubs share one port or server.

## 26. Distinguishing Stub Runner from Pact Broker

These are two mechanisms with related yet distinct roles.

| Question | Spring Cloud Contract Stub Runner | Pact Broker |
|---|---|---|
| Resolved artifact/record | Stub artifact from repository/classpath/local | Pacticipant versions, Pact documents, and verification metadata |
| What consumer tests use | Starts stub server from mappings | Pact mock server normally created inside consumer tests |
| Version pinning | Stub artifact coordinates | Consumer/provider versions and selector policies |
| What does "Latest" mean? | Dynamic artifact resolution per resolver/repository | Selecting Pact versions via Broker selectors/tags/branches/WIP policy |
| Provider verification | SCC generated tests from DSL | Provider verifier replays Pact interactions |
| Deployment compatibility | Requires pipeline/release policy and version metadata | Supports `can-i-deploy` per environment |
| Stub artifact classifier | Commonly `stubs` | Not a Maven Stub Runner classifier mechanism |

When using Pact:

- Consumer tests generate Pacts from client interactions.
- Publish Pacts to Broker under consumer version.
- Provider verification records results under provider version.
- Selectors pick Pacts matching branch/deployed/released policies.
- `can-i-deploy` evaluates compatibility evidence.

Never use Stub Runner **ids** to describe Pact Broker selectors. Conversely, never apply Pact Broker latest/WIP semantics to infer how SCC Stub Runner resolves Maven artifacts.

## 27. WIP/pending Pacts are not dynamic stub versions

Pact Broker defines pending Pacts and work-in-progress (WIP) Pacts during provider verification. They govern Pact selection and new mismatch handling per policy—not Maven version selection for stub artifacts.

Selecting a Pact as WIP does not mean:

- Provider passed.
- Consumer deployed.
- Stub Runner downloaded the newest artifact.
- An SCC `inProgress` contract generated provider tests.

Similarly, Spring Cloud Contract `inProgress()` can emit stubs without emitting corresponding provider tests. That leaves a gap without provider evidence. Explicitly track which tool manages each contract and which artifact is pinned.

## 28. Diagnosing version resolution errors

| Symptom | Possible cause | Investigation |
|---|---|---|
| Stub not found | Wrong group/artifact/version/classifier | Compare coordinates with repository contents |
| Works locally, fails in CI | Artifact exists only in local Maven repo | Publish to remote repository and pin version |
| CI behaves differently from local | Dynamic selector, differing metadata/caches | Log resolved version; remove dynamic selectors |
| Rerun of same commit behaves differently | `+`, snapshot, or overwritten artifact | Inspect resolved coordinate/digest |
| Consumer test passes against undeployed provider | Stub is newer than deployed provider | Cross-check deployment records and provider verification |
| Old stub loaded despite new provider publish | Stale cache or repository metadata | Inspect cache policy and exact version |
| Wrong stub hit with multiple providers | Swapped IDs/ports/artifact mapping | Use `StubFinder` and log coordinates |
| Stub mapping missing interaction | Contract source/build output differs by version | Check artifact commit and provenance |
| Offline build fails | Artifact uncached | Warm cache or run online with exact pin |
| Test report unclear on stub version | Resolved artifact not logged | Add coordinate/provenance logging to pipeline |

### Debugging sequence

1. Record exact consumer commit.
2. Identify Stub Runner mode.
3. Gather all stub IDs from annotations/properties.
4. Inspect resolved group/artifact/version/classifier.
5. Verify repository/local/classpath source.
6. Inspect timestamp, digest, and provider commit metadata.
7. Verify the stub mapping contains the required interaction.
8. Determine whether consumer test failed on request mismatch or response handling.
9. Cross-check provider verification results and deployed versions.
10. Rerun with exact artifact for reproducibility.

Never replace **+** with an arbitrary version just to turn the build green; identify the actual version the consumer needs to support.

## 29. A safe stub version upgrade workflow

Suppose consumer currently pins **2.4.1** and provider publishes **2.5.0**.

**Step 1 — Review contract changes.** Compare interactions across provider versions; note method/path/query/headers/body/status/response schema changes.

**Step 2 — Verify provider evidence.** Confirm provider generated tests actually ran and PASSED for artifact/build 2.5.0.

**Step 3 — Assess consumer impact.** Which fields, statuses, and error behaviors does the consumer use? Are there breaking changes?

**Step 4 — Update exact pin.** Replace 2.4.1 with 2.5.0 in reviewed configuration.

**Step 5 — Run consumer tests.** Test real clients against the new stub and record resolved coordinates.

**Step 6 — Check deployed provider.** If the consumer is about to deploy, confirm the target environment's provider version already supports the new contract.

**Step 7 — Compatibility gate.** Apply system policy; Pact workflows can use `can-i-deploy`, while SCC needs provider verification evidence and matching deployment/version records.

**Step 8 — Record provenance.** Commit, stub coordinate, artifact digest, test report, and deployment decision.

Do not auto-bump stub versions on a blind schedule. Upgrade only with clear justification and evidence.

## 30. Controlled strategies for using latest

Dynamic selectors still have legitimate uses:

- Nightly jobs testing consumers against newest candidate stubs.
- Feature branches seeking early feedback while providers actively iterate on contracts.
- Local developer contract exploration during design.

Keep these jobs isolated:

- Never treat dynamic-job results as sole release evidence.
- Log the exact resolved version in reports.
- Never publish consumer releases from an unpinned build.
- Once candidates are approved, open a PR switching to exact pinned versions.
- Rerun regression with exact versions prior to merge/release.
- Never share dynamic selectors across release and main branches without partitioned repository metadata.

Two-lane strategy:

~~~mermaid
flowchart TD
    A["Consumer source"]
    B["Pinned regression lane"]
    C["Candidate latest lane"]
    D["Exact stub version"]
    E["Dynamic selector"]
    F["Release evidence"]
    G["Early compatibility signal"]

    A --> B --> D --> F
    A --> C --> E --> G
~~~

The pinned lane protects reproducibility. The candidate lane gives early notice of provider changes. They serve distinct purposes and belong in separate reports.

## 31. Versioning stubs and provider contracts across multiple branches

One possible versioning scheme:

~~~text
2.5.0-feature-reservation.184
2.5.0-main.927
2.5.0-rc.2
2.5.0
~~~

These are illustrative version labels; verify compatibility with your Maven repository and resolver version ordering. Maven applies its own version-comparison rules—never assume SemVer suffixes sort identically to npm.

Another option uses unique build-ID versions accompanied by commit/branch metadata. Final release versions publish only after contract and provider verification satisfy policy.

### Branch metadata does not replace artifact pinning

Branch metadata helps locate builds or choose candidates; final consumer tests must still record the exact resolved artifact version. Never let "branch main" act as a mutable, non-reproducible reference.

## 32. Proper cache management

Caching occurs across multiple layers:

- Gradle dependency cache.
- Maven local repository.
- Artifact proxy/cache.
- Stub Runner resolver cache.
- CI workspace cache.
- Docker/build caches if stub artifacts are baked into test images/environments.

Caches accelerate builds, yet must never obscure provenance.

Rules:

- Exact release versions should be immutable; caching is safer when repositories enforce immutability.
- Dynamic/snapshot versions need appropriate metadata refresh policies on candidate lanes.
- Never wipe all caches blindly for every resolution error.
- Record resolved artifact versions and digests.
- Scope cache keys by build tool and dependency inputs.
- Never share caches across branches where provisional artifacts could leak into local classpaths/repositories.
- Inspect Stub Runner resolver cache behavior separately rather than assuming it mirrors Gradle's dependency cache.

If tests must run offline, pre-populate exact artifacts and verify artifact identities; offline never implies "latest."

## 33. Guardrails for pull requests and releases

A straightforward policy:

| Control | Pull request | Release |
|---|---|---|
| Exact stub version | Recommended | Mandatory |
| Dynamic `+` | Dedicated candidate job only | Never sole evidence |
| Snapshot | Permitted on dev branches | Never replaces release artifacts |
| Immutable artifact | Recommended | Mandatory |
| Resolved version logging | Mandatory | Mandatory |
| Provider verification evidence | Per change scope | Mandatory per policy |
| Consumer tests | Run | Run with exact pin |
| Deployed provider compatibility | If consumer is rolling out | Check per target environment |
| Provenance/digest | Recommended | Mandatory |
| `can-i-deploy` | When using Pact workflow | Per Pact release policy |

These are governance recommendations. Organizations may add stricter gates, yet should never weaken evidence without documenting risk explicitly.

### Automated config checks

A CI check can parse test configs and reject dynamic selectors in release profiles. If using validation scripts, maintain them like production build logic rather than relying on human reviewers spotting `+` characters.

A policy might:

- Allow `+` in `candidate-latest` test tasks.
- Forbid `+` in `contractRegression` and `releaseVerification`.
- Forbid snapshots in release profiles.
- Require exact versions in consumer dependency manifests.
- Print resolved coordinates into reports.

## 34. Common anti-patterns

| Anti-pattern | Consequence | Alternative |
|---|---|---|
| Using `+` in all consumer tests | Results shift with repository state | Exact pins for regression/release |
| Treating latest stub as latest deployed provider | Consumer deploys ahead of provider | Cross-check deployment records |
| Using snapshots as release evidence | Mutable artifacts break reproducibility | Immutable release artifacts |
| Overwriting same release version | Version stops identifying unique bytes | Publish new version |
| Using LOCAL in shared CI | Depends on workspace/cache state | Remote immutable repository |
| Not logging resolved coordinates | Failures cannot be reproduced | Log ID/version/repository/digest |
| Mixing CLASSPATH and REMOTE unintentionally | Stub comes from wrong source/version | Pick one clear resolution mode |
| Upgrading all provider stubs simultaneously | Blast radius too wide | Update boundary by boundary |
| Treating consumer stub test as provider verification | False confidence | Run provider verification independently |
| Treating Pact WIP as Stub Runner latest | Confuses two resolvers | Manage Pact Broker selectors separately |
| Wiping caches before every error | Destroys evidence and wastes time | Diagnose resolved version first |
| Pinning versions while repo permits overwrites | Exact pins still fetch altered bytes | Enforce immutable publishing |

## 35. Stub Runner configuration review checklist

- [ ] Provider stub `groupId` and `artifactId` are accurate.
- [ ] Exact versions used for regression/release.
- [ ] Classifier `stubs` matches what the provider published.
- [ ] Ports/URLs obtained via Stub Runner APIs without fragile hardcoding.
- [ ] Resolution mode CLASSPATH/LOCAL/REMOTE clearly chosen.
- [ ] Repository root and credentials configured outside source.
- [ ] Dynamic `+` never used as sole release evidence.
- [ ] Snapshots never treated as immutable release artifacts.
- [ ] Provider release versions cannot be overwritten.
- [ ] Artifacts carry commit/build provenance.
- [ ] Consumer test reports log resolved coordinates.
- [ ] Tests exercise real consumer HTTP clients.
- [ ] Stub artifacts contain required interactions at the right version.
- [ ] Provider verification results tracked independently.
- [ ] Deployment records checked prior to rollout.
- [ ] Multiple provider stubs pinned independently.
- [ ] Cache/locking/verification behavior understood for the actual resolver.
- [ ] Pact Broker selectors not confused with Stub Runner IDs.
- [ ] Release gates verify consumer/provider compatibility per policy.

## 36. Case-study exercises

### Scenario A — Same commit, two runs yield different outcomes

Order commit **abc123** runs in the morning, gets catalog stub **2.4.1**, and PASSES. Re-running in the afternoon gets **2.5.0** and FAILS.

**Analysis:** consumer source never changed; dynamic inputs changed. Log resolved versions, rerun with exact 2.4.1 and 2.5.0 to compare; replace **+** with an explicit pin in regression suites. Investigate the contract change before deciding to upgrade.

### Scenario B — Consumer test PASSES, production returns 404

Stub **catalog-service:2.5.0** is published; consumer resolves **+** and PASSES. Production still runs catalog **2.4.1** lacking the new endpoint.

**Analysis:** stub artifact versions do not prove deployed provider versions. Check deployment records and provider compatibility; roll out the provider safely first or keep the consumer compatible with the older version.

### Scenario C — Passes locally, CI cannot find stub

Developer published the stub to the local Maven repository. CI runs LOCAL mode, yet the CI workspace lacks that artifact.

**Analysis:** LOCAL points to the running machine/process local repo, not a shared repository. Publish artifacts to a remote repository and use REMOTE mode in CI with exact versions.

### Scenario D — Exact version, yet contents changed

Two builds published different artifacts under **catalog-service:2.4.1:stubs**. Consumer pins 2.4.1 yet receives different responses.

**Analysis:** the repository allows overwriting release coordinates, breaking immutability. Block redeploys on existing versions, publish new versions, and record digests/provenance.

### Scenario E — Stale snapshot

Provider publishes a new **2.5.0-SNAPSHOT**, yet consumer LOCAL mode still serves an old stub.

**Analysis:** snapshot metadata/caches and local repositories may still point to an older timestamp. Inspect resolved timestamps/digests, refresh per policy, and prefer unique build versions for candidate artifacts.

### Scenario F — CLASSPATH ignores new stub

Provider published **2.5.0**, yet consumer uses CLASSPATH mode and still sees old mappings.

**Analysis:** CLASSPATH reads resources already on the test runtime classpath; it does not resolve remote latest versions automatically. Update the dependency/classpath artifact version or switch resolution modes.

### Scenario G — Multiple services all using dynamic selectors

Checkout tests use **+** for catalog, inventory, and pricing. One provider publishes a new version, breaking tests, while reports hide which stub changed.

**Analysis:** pin each provider version independently and log full coordinates. You may keep a separate dynamic candidate lane, provided reports log resolved versions per stub.

### Scenario H — Using Pact Broker as a Maven repository

A team tries pointing Stub Runner REMOTE straight at the Pact Broker URL to download stub artifacts.

**Analysis:** Pact Broker manages Pact documents and verification/deployment metadata—not Maven repositories of Spring Cloud Contract stub artifacts. Use an artifact repository for Stub Runner; use Pact Broker and provider verifiers for Pact workflows.

### Scenario I — Release pipeline uses `+` to "always test the latest"

The team assumes fetching latest guarantees the consumer is always compatible.

**Analysis:** latest only gives candidate signals and shifts over time. Keep a separate `candidate-latest` job, while release regression requires exact pins; deployed provider compatibility must be checked against environment/version evidence.

### Scenario J — New stub exists, yet provider tests never ran

Provider pipeline builds a stub artifact from an `inProgress` contract and publishes it. Consumer pins that version and PASSES.

**Analysis:** consumer tests only prove the client interacts with the stub. `inProgress` contracts do not generate provider tests. Never treat this artifact as verified; block release per policy until the provider implementation is verified.

## Conclusion

Pinning stub versions makes consumer tests **reproducible, debuggable, and tied to a specific provider contract**. With Spring Cloud Contract Stub Runner, verify group/artifact/version/classifier, choose CLASSPATH/LOCAL/REMOTE deliberately, and prefer immutable exact versions for regression and releases. Dynamic selectors like **+** help capture candidate feedback, yet make test inputs depend on repository metadata, caches, and publish timing.

Most importantly, **a stub version is not a provider deployment version**. Passing consumer tests against a new stub does not prove production providers already support that behavior. Combine consumer Stub Runner tests, provider verification, artifact provenance, and deployment compatibility gates—keeping Pact Broker selectors separate for Pact workflows. When versions are pinned, overwrites are blocked, and reports record resolved coordinates, teams can reproduce integration evidence reliably across every build.
