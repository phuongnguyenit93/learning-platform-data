# Distinguishing CLASSPATH, LOCAL, and REMOTE Modes

Spring Cloud Contract Stub Runner lets consumer tests call a simulated service generated from a provider's contracts. Instead of writing WireMock mappings by hand or starting a mock server in every test, Stub Runner locates the stub artifact by coordinates and version, downloads or reads the mappings, and starts a stub server so the consumer can call it like the real provider.

Stub Runner has three commonly used modes for locating stubs:

- **CLASSPATH**: reads stubs already present on the test runtime classpath.
- **LOCAL**: looks up the stub artifact in the machine/runner's local Maven repository.
- **REMOTE**: downloads the stub artifact from a configured remote repository.

The three modes differ in **where Stub Runner looks for the artifact**, not in HTTP contract contents or response logic. The exact same stub artifact can be used across modes if it exists at the corresponding source and the coordinates/version match. Choosing the wrong mode commonly causes missing stubs, wrong versions, or tests that pass on a personal machine yet fail in CI.

This lesson belongs to the **Stub Runner** chapter of the practical module on Java/Spring contract testing using Pact, Pact Broker, and Spring Cloud Contract. It focuses on distinguishing classpath, local repository, and remote repository sources; configuring stub coordinates; managing version/classifier/port; selecting modes by development lifecycle; and resolving lookup, credential, and network errors in CI/CD.

## 1. Where do stub artifacts come from?

In Spring Cloud Contract, the provider project holds the contract DSL. The build plugin can generate:

1. Generated provider tests to verify the provider implementation.
2. Stub mappings (such as WireMock mappings) for consumers to use in tests.
3. A stub artifact/JAR with a classifier, typically `stubs`, for publishing or placing on the classpath.

High-level flow:

```mermaid
flowchart TD
    A[Provider contract DSL]
    B[SCC plugin generates tests and stubs]
    C[Stub artifact with classifier stubs]
    D[Consumer test runtime]
    E[CLASSPATH]
    F[LOCAL Maven repository]
    G[REMOTE artifact repository]
    H[Stub Runner starts stub server]
    I[Consumer HTTP client calls stub]
    A --> B --> C
    C --> E --> H
    C --> F --> H
    C --> G --> H
    H --> I
```

Stub artifacts are commonly identified by Maven coordinates:

```text
groupId : artifactId : version : classifier : port
com.acme : inventory-service : 1.4.2 : stubs : 18081
```

In this example:

- `groupId`: artifact group.
- `artifactId`: provider/stub artifact name.
- `version`: published contract/stub version.
- `classifier`: typically `stubs` for the mappings artifact.
- `port`: HTTP port Stub Runner uses for the stub server per configuration.

Coordinate string syntax and part interpretation depend on the Stub Runner API/version; use the format supported by your project's SCC version. Never confuse classifier `stubs` with the version or provider name.

## 2. CLASSPATH: stubs already on the test runtime classpath

`CLASSPATH` mode requires the stub artifact to be available on the classpath visible to the test runtime. Stub Runner discovers mappings from dependencies or resources already placed on the classpath. It does not look in the local Maven repository or download directly from a remote repository the way the other two modes do.

### When to use?

- The consumer project declares the stub artifact as a test dependency.
- You want tests independent of repository lookups at runtime.
- The stub version is explicitly fixed in build dependencies.
- Tests need to run offline after dependencies are resolved/cached.

### Maven dependency example

Once the provider has published/installed the stub artifact, the consumer project can declare:

```xml
<dependency>
    <groupId>com.acme</groupId>
    <artifactId>inventory-service</artifactId>
    <version>1.4.2</version>
    <classifier>stubs</classifier>
    <scope>test</scope>
</dependency>
```

Then configure Stub Runner to look on the classpath:

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.acme:inventory-service:1.4.2:stubs:18081",
    stubsMode = StubRunnerProperties.StubsMode.CLASSPATH
)
class CheckoutInventoryClientTest {
    // Consumer HTTP client will call the stub server on the configured port.
}
```

This is an illustrative configuration example. Imports and annotations must match your Spring Cloud Contract version. If the classified dependency is not on the test runtime classpath, CLASSPATH mode cannot automatically find the artifact simply because it sits in `~/.m2/repository`.

### Pros and cons

**Pros**

- Build dependencies explicitly show which stub version tests use.
- Test runtime does not have to fetch artifacts from a remote repository.
- Suits small test modules or suites requiring fixed dependency sources.

**Cons**

- Changing the stub version normally requires updating the build dependency and re-resolving.
- If a test module includes many stub artifacts, the classpath can bloat.
- Less convenient when dynamically selecting versions per pipeline/environment.
- Easy to mistakenly assume having the artifact in local Maven cache suffices; CLASSPATH mode actually needs the resource on the classpath.

## 3. LOCAL: loading stubs from the local Maven repository

`LOCAL` mode instructs Stub Runner to locate the artifact in the execution environment's local Maven repository, usually `~/.m2/repository` or a configured Maven local repository path. This is convenient for local development right after a provider project builds and installs its stub artifact locally.

### Typical workflow

```text
Provider project:
  generate contract tests and stubs
  build and install stub artifact into local Maven repository

Consumer project:
  configure Stub Runner mode LOCAL
  request the provider stub coordinates/version
  Stub Runner resolves artifact from local repository
  consumer test calls the started stub server
```

In a provider Maven project, the build normally needs to run through the phase that installs artifacts into the local repository, such as `mvn install` per configured lifecycle/plugins. Running only `mvn package` may build files in `target` without installing them into the local repository. In that case, a consumer using LOCAL mode still cannot find the stub unless another repository path is configured.

### Consumer test example

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.acme:inventory-service:1.4.2:stubs:18081",
    stubsMode = StubRunnerProperties.StubsMode.LOCAL
)
class CheckoutInventoryClientTest {
}
```

In this configuration:

- Stub Runner searches for `com.acme:inventory-service:1.4.2` with classifier `stubs` in the local Maven repository.
- It reads stub mappings from the resolved artifact.
- The stub server starts on the configured port.
- The consumer client calls the stub server URL instead of a live inventory provider.

### Pros and cons

**Pros**

- No need to publish stubs to a remote repository on every local iteration.
- Works well when a developer works on provider and consumer in the same workspace.
- Allows quick verification of the consumer against the latest locally installed stub.

**Cons**

- The local repository is machine-specific state; teammates or CI may lack the same artifact.
- Risk of accidentally picking up a stale stub left in `~/.m2`.
- Clean pipelines or ephemeral containers typically lack manually installed artifacts.
- Results depend on the local repository path and the actual resolved version.

**LOCAL does not mean picking arbitrary files from `target/stubs`.** The artifact must be installed into the repository Stub Runner queries, or another version-supported configuration must be used.

## 4. REMOTE: downloading stubs from a remote artifact repository

`REMOTE` mode directs Stub Runner to resolve stub artifacts from a configured remote repository, usually a Maven-compatible repository such as Nexus Repository or Artifactory. The provider pipeline publishes the stub artifact after generating and verifying it; the consumer pipeline downloads the matching artifact by coordinates/version.

### When to use?

- Multiple developers or CI agents need to share stub artifacts.
- Consumer and provider live in independent repositories/build pipelines.
- You want published artifacts rather than relying on a local workspace.
- Consumers must test against release/snapshot stub versions managed through artifact governance.

### Spring Boot configuration

Example in `application-test.yml`:

```yaml
stubrunner:
  stubs-mode: REMOTE
  repository-root: https://repo.example.com/repository/maven-releases
  ids:
    - com.acme:inventory-service:1.4.2:stubs:18081
```

`repository-root` points to the Maven repository hosting stub artifacts. The URL is an example; replace it with your project's repository endpoint. Exact property names and binding must match your Spring Cloud Contract version.

If the repository requires authentication, supply credentials via secrets/CI variables supported by Stub Runner and the repository. Placeholder example using environment variables, not real credentials:

```yaml
stubrunner:
  stubs-mode: REMOTE
  repository-root: ${STUB_REPOSITORY_URL}
  ids:
    - com.acme:inventory-service:1.4.2:stubs:18081
  username: ${STUB_REPOSITORY_USER}
  password: ${STUB_REPOSITORY_PASSWORD}
```

Username/password fields can be configured depending on version/transport and repository auth scheme; if your environment uses Maven settings/server credentials or custom token headers, use the supported mechanism. **Never commit credentials into source, print secrets in CI logs, or use personal developer accounts in pipelines.**

### Pros and cons

**Pros**

- Teams and CI agents share a single artifact source.
- Stub versions can be pinned, traced, and reused.
- No manual local installation needed on each agent.
- Suits independent pipelines between provider and consumer.

**Cons**

- Tests depend on network, DNS, TLS, credentials, and repository availability.
- Dynamic version resolution may pull a newer artifact than expected.
- Snapshot metadata/caching can make version selection hard to reproduce if unmanaged.
- Misconfigured repository permissions or proxies break tests before consumer code even runs.

REMOTE is the right fit for shared CI, though it does not guarantee reproducibility by itself. **Pin specific versions** when stable builds are needed; if using dynamic versions, understand metadata, caching, and resolution timing rules.

## 5. Quick comparison table of the three modes

| Criterion | CLASSPATH | LOCAL | REMOTE |
|---|---|---|---|
| Where Stub Runner looks for mappings | Test runtime classpath | Local Maven repository | Remote Maven-compatible repository |
| Requires test dependency on stub | Yes | Not necessarily | Not necessarily |
| Requires installing stub locally first | No, if already on classpath | Yes, if source is local Maven repo | No |
| Requires network access at Stub Runner resolution | No | Usually no | Yes |
| Best suited for | Test modules with pinned dependencies | Local provider/consumer iteration | CI and cross-team artifact sharing |
| Common risks | Artifact missing from classpath | Missing/stale local repo | Credentials/network/version metadata |
| Reproducibility | Good when dependency version is pinned | Depends on local repo state | Good when version pinned and repo stable |

**How to remember:** CLASSPATH reads from the classpath; LOCAL reads from the local artifact repository; REMOTE downloads from a remote repository. They are not three types of contracts or three types of responses.

## 6. Choosing a mode by development lifecycle

A common workflow:

```mermaid
flowchart TD
    A[Developer changes provider contract]
    B[Build and package stub artifact]
    C{Where do consumer tests run?}
    D[CLASSPATH: pinned dependency]
    E[LOCAL: provider just installed stub]
    F[REMOTE: published artifact]
    G[Stub Runner resolves mappings]
    H[Start stub server]
    I[Consumer client test]
    A --> B --> C
    C -->|Module already has dependency| D --> G
    C -->|Same dev machine| E --> G
    C -->|Shared CI/teams| F --> G
    G --> H --> I
```

Example choices:

- A developer updating a provider wants to test the consumer quickly with a freshly built stub: LOCAL is convenient after installing the artifact.
- A consumer module requires a stub version locked in the build without Stub Runner downloading at test time: CLASSPATH fits.
- Consumer CI runs on clean agents and fetches published artifacts from the provider pipeline: REMOTE fits.

A project does not have to restrict itself to one mode for every task. Separate test profiles may be used as long as each profile declares its stub source clearly and CI enforces the intended profile for release gates.

## 7. Configuring mode in annotations vs. application properties

You can configure via annotation on the test:

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.acme:inventory-service:1.4.2:stubs:18081",
    stubsMode = StubRunnerProperties.StubsMode.REMOTE,
    repositoryRoot = "https://repo.example.com/repository/maven-releases"
)
class CheckoutInventoryClientTest {
}
```

Or place it in test properties:

```yaml
stubrunner:
  stubs-mode: LOCAL
  ids:
    - com.acme:inventory-service:1.4.2:stubs:18081
```

Avoid configuring all attributes simultaneously in both the annotation and YAML if doing so creates ambiguity. Choose one clear source of configuration; if test profiles override values, verify which profile is actually active in CI.

### Reading the stub server port from tests

If you prefer not to hardcode ports or need multiple stub servers, use the Stub Runner API for looking up the started artifact's port/URL, such as `StubFinder` or port-binding annotations in your version. Usage concept:

```java
@Autowired
StubFinder stubFinder;

@Test
void consumerCanCallInventoryStub() {
    URI stubUrl = stubFinder.findStubUrl("inventory-service");
    // Configure the test InventoryClient target using stubUrl.
}
```

Check exact method overloads and return types against your Stub Runner version API. Some setups assign fixed ports directly in coordinates; others assign ports dynamically at startup. Never assume default ports match across machines or test runs.

## 8. Version, classifier, and port: three things not to confuse

Illustrative ID:

```text
com.acme:inventory-service:1.4.2:stubs:18081
```

| Part | Question | Decision |
|---|---|---|
| Version `1.4.2` | Which contract/stub revision to use? | Pin published version |
| Classifier `stubs` | Which artifact contains mappings? | Use classifier published by producer |
| Port `18081` | Where does the stub server accept requests? | Choose non-conflicting port or dynamic port mechanism |

Port is runtime server information, not part of the API contract. The real provider may listen on 8080 in production while the stub server uses 18081 in consumer tests. Consumer tests must point the client base URL to the stub, never accidentally calling the live provider.

### Dynamic versions and reproducibility

Some configurations accept selectors like `+` to pick the latest matching version per repository metadata. This is handy for experimentation, though results change when new artifacts are published. In CI/release gates, prefer explicit versions so the same commit never silently tests different stub revisions across two runs.

If intentionally testing against the latest compatible snapshot, separate that job from reproducible release gates, log the exact resolved version in build metadata, and govern cache/metadata according to repository policy.

## 9. Producer must publish the right stub artifact

Consumers can only resolve artifacts if the provider build produced and published the right classifier/version. Typical producer steps:

1. Author/update contract DSL.
2. Run generated provider tests to verify the implementation.
3. Generate stub mappings from the same contract revision.
4. Package the stub artifact with the classifier consumers expect.
5. Install into local repository for LOCAL iteration or publish to remote repository for REMOTE.
6. Keep application/stub versions bound to immutable commits/builds.

If the consumer uses LOCAL while the provider only wrote artifacts into its build output without installing, Stub Runner may fail to resolve. If the consumer uses REMOTE while the producer only installed into `~/.m2`, the remote repository lacks the artifact.

**The stub artifact must come from a provider-verified contract revision.** Never edit generated WireMock mappings and publish them as a new contract source. When contracts change, regenerate tests/stubs and publish a new version.

## 10. Using multiple provider stubs in one consumer test

A consumer may call multiple providers. Stub Runner can accept multiple stub IDs, provided artifacts resolve from the chosen mode and servers avoid port/identity collisions:

```yaml
stubrunner:
  stubs-mode: REMOTE
  repository-root: https://repo.example.com/repository/maven-releases
  ids:
    - com.acme:customer-service:2.1.0:stubs:18081
    - com.acme:inventory-service:1.4.2:stubs:18082
    - com.acme:payment-service:5.0.1:stubs:18083
```

In this example, each provider stub resolves independently by coordinates. Consumer HTTP clients must point to the corresponding base URLs:

| Client | Stub server | Base URL in test |
|---|---|---|
| `CustomerClient` | customer-service | `http://localhost:18081` |
| `InventoryClient` | inventory-service | `http://localhost:18082` |
| `PaymentClient` | payment-service | `http://localhost:18083` |

Ports must be unique within the same test process and avoid conflicts with other services. When using dynamic ports, retrieve actual URLs/ports from the Stub Runner API instead of guessing. If multiple test classes launch Stub Runner, watch Spring context caching and lifecycle so the same port is not bound twice.

### Multiple stubs do not equal a complete workflow integration

Three stub servers can return valid responses per contract, yet they do not coordinate shared state like three real providers. For instance, an inventory stub returning reservation ID `R-700` and a payment stub returning authorization `A-700` do not make an order stub reject creations unless those IDs match.

Consumer orchestration tests still must verify how the consumer combines responses and handles errors. Integration tests against real services/containers or dedicated environments are still needed to test cross-provider consistency and side effects.

## 11. Using profiles to separate CLASSPATH, LOCAL, and REMOTE

Spring profiles can clarify which mode each environment uses. Example:

```yaml
# application-contract-local.yml
stubrunner:
  stubs-mode: LOCAL
  ids:
    - com.acme:inventory-service:1.4.2:stubs:18081
```

```yaml
# application-contract-ci.yml
stubrunner:
  stubs-mode: REMOTE
  repository-root: https://repo.example.com/repository/maven-releases
  ids:
    - com.acme:inventory-service:1.4.2:stubs:18081
```

With a CLASSPATH profile, stub dependencies must appear on the test runtime classpath; choose matching dependency profiles/build configurations. Do not enable CLASSPATH in clean CI unless stub artifacts are declared as dependencies.

When running tests, verify the right profile is active. If YAML config sits in `application-contract-ci.yml` while CI runs only the default profile, Stub Runner may fall back to another mode or find no stub IDs. Avoid conflicting `stubs-mode` settings between annotations and properties without knowing your version's precedence rules.

## 12. Version selectors and snapshot/release repositories

Stub Runner can support version selectors according to SCC/Aether or the configured resolver's rules. Example:

```text
com.acme:inventory-service:1.4.2:stubs:18081
com.acme:inventory-service:+:stubs:18081
```

Exact version `1.4.2` states the consumer test requires a specific stub revision. Selector `+` tells the resolver to choose the latest matching version from repository metadata. Snapshot, range, and cache resolution depend on the resolver/SCC version and repository metadata.

### When should you pin versions?

- Release pipelines requiring reproducible results.
- Reproducing a consumer bug with the exact stub revision.
- Consumers needing control over when to upgrade contract artifacts.
- Multiple CI agents requiring identical inputs.

### When are dynamic selectors helpful?

- Developers wanting quick checks against the provider's newest stub.
- A dedicated job testing the consumer against the newest published contracts.
- Discovery pipelines providing early warnings when provider contracts evolve.

Keep exploratory/latest jobs separate from version-pinned release gates. Using dynamic selectors in release gates lets two runs on the same commit resolve different stubs, making results hard to compare.

## 13. REMOTE repositories: releases, snapshots, and credentials

Maven repositories often separate releases and snapshots. Point Stub Runner to the repository hosting the right artifact type:

- Release artifacts are normally immutable versions, e.g. `1.4.2`.
- Snapshot artifacts typically have repository-managed metadata and timestamp/build suffixes.
- A version absent from the configured repository cannot resolve even if it exists in another repository.

If consumers need snapshots, the repository root and policy must allow snapshot resolution. Never assume a releases endpoint serves snapshots or vice versa. With multiple repositories, prefer an organization-managed repository manager/group endpoint rather than hardcoding unstable URLs in tests.

### Credentials and least privilege

REMOTE mode generally only needs artifact read access. Consumer CI tokens should have read-only scope for required repositories; provider publish pipelines use separate write credentials. Never reuse write credentials across all consumer test jobs.

If repositories use internal TLS certificates, proxies, or custom trust stores, configure Java trust and network runners appropriately. TLS/DNS/401/403 failures are artifact resolution/infrastructure failures, not provider contract mismatches.

## 14. Diagnosing errors by mode

| Symptom | Commonly related mode | What to check |
|---|---|---|
| `No stubs found on classpath` | CLASSPATH | Does test dependency have right classifier? Is artifact on runtime classpath? |
| Artifact not found in local repository | LOCAL | Did provider install right GAV/classifier? Does Maven local repo path match? |
| Cannot resolve version | LOCAL/REMOTE | Does version/metadata/repository contain artifact? |
| HTTP 401/403 on download | REMOTE | Token, read permissions, repository endpoint |
| Connection timeout/TLS error | REMOTE | DNS, proxy, certificate, network egress |
| Stub server fails to bind port | Any mode | Port already in use? Two tests starting duplicate servers? |
| Consumer receives connection refused | Any mode | Did stub server start? Does base URL target right port? |
| Consumer calls real provider unintentionally | Any mode | Does client URL config/profile override stub URL? |
| Old response returned despite producer contract edit | LOCAL/REMOTE/CLASSPATH | Artifact version, cache, classpath dependency, publish/install step |
| CI fails while local machine passes | Usually LOCAL | Does CI lack manually installed local artifact? Switch to REMOTE or CLASSPATH dependency |

### Investigation sequence

1. Confirm tests run with the intended mode and profile.
2. Inspect coordinates requested by Stub Runner: group, artifact, version, classifier, port.
3. Verify the artifact exists in that mode's source.
4. Check the actual resolved version and loaded stub mappings.
5. Confirm the stub server starts cleanly without port collisions.
6. Check that the consumer client base URL points to the stub server.
7. Only then investigate response mismatches against the contract.

Never modify response matchers when the root cause is an unresolved artifact or a consumer still calling the live provider.

## 15. Comparing Stub Runner modes with Pact Broker steps

Stub Runner and Pact Broker serve different purposes:

| Component | Role |
|---|---|
| Spring Cloud Contract Stub Runner | Resolves and runs stub mappings for consumer tests |
| Stub modes CLASSPATH/LOCAL/REMOTE | Select artifact resolution source for Stub Runner |
| Spring Cloud Contract producer plugin | Generates provider tests and stub artifacts from contract DSL |
| Pact Broker | Stores Pacts, verification results, and deployment/release metadata; supports compatibility gates |
| Pact provider verification | Replays Pact interactions against the provider implementation to verify it |

**CLASSPATH/LOCAL/REMOTE are not Pact Broker modes.** They are how Stub Runner resolves stub artifacts in the Spring Cloud Contract ecosystem. An organization may use SCC Stub Runner for consumer tests and Pact Broker for Pact lifecycles on other services, but must keep artifact types and evidence sources distinct.

Never publish an SCC stub JAR as if it were Pact JSON. Never treat Stub Runner downloading an artifact as proof that provider verification PASSED. Artifact availability only proves consumer tests can run the stub; provider verification must happen separately.

## 16. Common anti-patterns

| Anti-pattern | Consequence | Remedy |
|---|---|---|
| Using LOCAL in clean CI without installing stubs | Build depends on host state | REMOTE or version-pinned CLASSPATH dependency |
| Using CLASSPATH without declaring stub dependency | Stubs not found | Add classified artifact to test runtime classpath |
| Using REMOTE with dynamic version in release gates | Same commit may test different stubs | Pin version or isolate latest-check job |
| Using `latest`/dynamic selectors without logging resolved version | Hard to reproduce failures | Log actual resolved metadata/version and pin for gates |
| Producer runs `package` only while consumer uses LOCAL | Artifact never installed to local repo | Install artifact or publish to remote |
| Provider publishes artifact yet consumer points to wrong repo | Resolution fails | Align repository root and repository policy |
| Hardcoding shared port across parallel tests | Bind conflicts or calling wrong server | Dedicated ports or dynamic port discovery |
| Stub server running while consumer still calls live URL | Tests bypass stub entirely | Check Spring profile/base URL injection |
| Concluding real provider works based on stub responses | Zero provider verification evidence | Run generated provider tests |
| Hand-editing generated mappings | Contract source and stub drift apart | Edit DSL, then regenerate/publish |
| Using write credentials in consumer tests | Excessive privileges | Read-only token for REMOTE consumers |

## 17. Example decision matrix across three environments

A consumer development team might define:

| Environment | Mode | Version | Reason |
|---|---|---|---|
| Developer laptop, provider freshly built | LOCAL | Specific freshly installed snapshot version | Fast local loop across two projects |
| Consumer unit/contract test module | CLASSPATH | Pinned dependency version | Build explicitly declares stub input |
| CI integration job | REMOTE | Pinned release version | Clean agents fetch from shared artifact source |
| CI exploratory job | REMOTE | Dynamic selector per policy | Detect new stub changes early; not used as primary release gate |

This is an illustrative policy, not a universal rule. Some teams use REMOTE for both CI and developers; others bundle stubs into test dependencies for offline runs. What matters is that mode, version, and artifact source are explicit, reproducible, and aligned with job goals.

## 18. Checklist before running consumer tests with Stub Runner

- [ ] Mode identified: CLASSPATH, LOCAL, or REMOTE.
- [ ] Coordinates contain exact groupId, artifactId, version, classifier, and port matching SCC version format.
- [ ] Stub artifact comes from a provider-verified contract revision.
- [ ] For CLASSPATH, stub dependency is on the test runtime classpath.
- [ ] For LOCAL, artifact is installed into the right local Maven repository.
- [ ] For REMOTE, repository root points to the release/snapshot repo holding the artifact.
- [ ] REMOTE credentials have least-privilege read access injected via secret store.
- [ ] Version pinned for release gates; dynamic selectors used only per policy.
- [ ] Stub server starts cleanly without port conflicts.
- [ ] Consumer client base URL points to the stub server rather than live provider.
- [ ] Multiple provider stubs have clearly separated IDs/ports.
- [ ] Clean CI agents do not rely on manually installed artifacts on dev machines.
- [ ] On failure, resolution/network/port/config errors are separated from body mismatches.
- [ ] Stub Runner success is never treated as provider verification PASS.
- [ ] SCC stub artifacts are not confused with Pact Broker Pacts/verification records.

**Remember:** CLASSPATH loads stubs from dependencies/resources on the classpath; LOCAL resolves stub artifacts from the local Maven repository; REMOTE downloads artifacts from a remote repository. Pick the mode matching where artifacts are managed: pinned build dependencies, local loops, or shared pipelines. Regardless of mode, pin versions for release gates, ensure consumers actually call the stub server, and keep provider verification as an independent step. Clearly separating stub origins from compatibility evidence keeps consumer tests stable without creating false confidence in the real provider.
