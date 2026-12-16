# Tagging Provider Versions and Publishing Verification Results

A Pact provider test can pass on a developer's machine and still leave CI/CD's core question unanswered: **is the `catalog-service` version about to be deployed compatible with active consumer versions?** Answering requires knowing precisely which provider build was verified, which contracts were used, and whether results were recorded in Pact Broker with the right version identifier.

In the Java/Spring ecosystem, Pact JVM can read consumer-generated contracts, send requests to a real Spring Boot provider, and publish verification results to Pact Broker. Those results become data for release pipelines using `can-i-deploy` to check compatibility prior to deployment.

This lesson focuses on **tagging provider versions** and **publishing provider verification results**: choosing immutable version identifiers, configuring JUnit Jupiter/Pact JVM, passing info from CI into the test JVM, using Pact Broker to manage evidence, and preventing incompatible version combinations from reaching environments. The running example is `order-service` making HTTP calls to `catalog-service`.

## 1. Why Is a Green JUnit Result Not Enough?

Suppose `catalog-service` has two builds:

- Build `a73d9e0` still returns responses with field `price`.
- Build `b9182ca` supports both `price` and `priceMinor`.

An older `order-service` version only needs `price`, while a newer version requires `priceMinor`. Recording merely "provider verification passed" gives release owners no clue which build satisfies the new order version's contract.

A trustworthy evidence chain must connect:

```mermaid
flowchart LR
    C["Consumer version"]
    P["Pact content"]
    B["Provider build/version"]
    R["Verification PASS/FAIL"]
    E["Target environment"]
    C --> P
    P --> R
    B --> R
    R --> E
```

**Missing information at any link weakens deployment decisions.** For instance, JUnit passes without publishing leaves the Broker without evidence. Publishing successfully under the wrong version makes the Broker report on a different build. Having accurate verify data without deployment records can still misjudge the actual versions running in the target environment.

## 2. Distinguishing Pact Broker Identifiers

In Pact Broker, these concepts are related yet non-interchangeable:

| Concept | Example | Meaning |
|---|---|---|
| Pacticipant | `catalog-service` | Name of an application or service participating in a contract |
| Consumer version | `c28f4b1` | Consumer version that published the Pact |
| Provider version | `a73d9e0` | Provider implementation version that was tested |
| Pact content | Requests/responses consumers need | Contract content to match against |
| Verification result | PASS or FAIL | Whether the provider version satisfies the corresponding Pact content |
| Branch | `main`, `feature/price-v2` | Development branch of the version |
| Environment | `staging`, `production` | Where the version is deployed |
| Deployment record | `catalog-service@a73d9e0` in production | Event recording a deployed version |

Example:

```text
Consumer pacticipant: order-service
Consumer version:     c28f4b1
Provider pacticipant: catalog-service
Provider version:     b9182ca
Pact:                 GET /api/products/KB-42
Result:               PASS
```

This is a concrete result: `catalog-service@b9182ca` verified the contract published by `order-service@c28f4b1`. It **does not claim** catalog satisfies all future contracts or all existing consumer versions.

One provider version can PASS an old Pact and FAIL a new Pact. This is normal:

| Consumer Pact | Provider `a73d9e0` | Provider `b9182ca` |
|---|---|---|
| Old order version, using `price` | PASS | PASS |
| New order version, using `priceMinor` | FAIL | PASS |

Compatibility is a relationship between versions and contract contents, not a property of "provider is always right" or "consumer is always right."

## 3. Choosing a Provider Version Traceable to the Real Build

### 3.1. Criteria for a Trustworthy Version

A good provider version should be:

1. **Immutable:** never changes across the lifecycle of the same artifact.
2. **Build-distinguishing:** two potentially different artifacts must never share the same version.
3. **Traceable:** identifies the commit, build ID, and tested artifact.
4. **Used consistently:** verification, release gate, and deployment records reference the exact same version.
5. **Environment-independent:** promoting the same artifact from staging to production preserves its version.

You can use a commit SHA if your build environment guarantees deterministic artifacts from that commit. If dependencies, base images, or build parameters can change while the commit stays identical, use a build ID/digest or composite version to avoid conflating two distinct artifacts.

Example:

```text
Git commit:         a73d9e0a7f2
CI build ID:        1042
Provider version:   a73d9e0a7f2-ci1042
Container digest:   sha256:<built image digest>
Branch:             main
Target environment: staging
```

`Branch` and `environment` are separate metadata; they must not be used instead of provider version.

### 3.2. Unsuitable Versions

Avoid publishing verification results with:

- `latest`, because this tag shifts whenever a new build arrives;
- `main` or `develop`, because many commits share one branch;
- `local`, `unknown`, empty strings, or fallback defaults from missing CI variables;
- `1.0-SNAPSHOT` if different artifacts share the same value;
- build IDs from a repository other than the provider under test;
- release versions reused for a different artifact.

A classic bad config:

```properties
pact.provider.version=latest
pact.verifier.publishResults=true
```

Repeatedly verifying the same `latest` version means results no longer accurately describe the build about to deploy. You may use Docker tag `latest` for certain workflows, yet Pact records need an immutable provider version identifier.

### 3.3. Build Once, Deploy the Same Artifact

A reliable workflow builds the artifact once, verifies that artifact, and promotes **that exact artifact** to target environments. If tests run on commit A while deployment rebuilds an image from the same commit with shifted dependencies, verification evidence may no longer represent what gets deployed.

Version identifiers should appear consistently across build metadata, immutable image names/tags, deployment manifests, and Pact Broker results. If CI uses digests as artifact proof, keep a mapping from `pact.provider.version` to that digest.

## 4. Pact Provider Verification Example with JUnit Jupiter

`order-service` has a Pact requiring `catalog-service` to return a response when calling:

```http
GET /api/products/KB-42 HTTP/1.1
Accept: application/json
```

Under provider state `product KB-42 exists`, the response must match:

```json
{
  "sku": "KB-42",
  "priceMinor": 129000,
  "currency": "VND"
}
```

A provider JUnit Jupiter test can be structured as:

```java
package com.example.catalog.contract;

import au.com.dius.pact.provider.junit5.HttpTestTarget;
import au.com.dius.pact.provider.junit5.PactVerificationContext;
import au.com.dius.pact.provider.junit5.PactVerificationInvocationContextProvider;
import au.com.dius.pact.provider.junitsupport.Provider;
import au.com.dius.pact.provider.junitsupport.State;
import au.com.dius.pact.provider.junitsupport.loader.PactBroker;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.TestTemplate;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

@Provider("catalog-service")
@PactBroker
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class CatalogProviderPactTest {

    @LocalServerPort
    int port;

    @Autowired
    ProductFixture fixture;

    @BeforeEach
    void setTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @State("product KB-42 exists")
    void existingProduct() {
        fixture.reset();
        fixture.addProduct("KB-42", 129000, "VND");
    }

    @State("product KB-99 does not exist")
    void missingProduct() {
        fixture.reset();
    }
}
```

This is an illustrative example on Spring Boot 3.x, assuming a project-authored `ProductFixture`. Pact provider JUnit Jupiter, Spring Boot Test, and JUnit Platform dependencies must be configured in the application. On other Spring versions, the package for `LocalServerPort` or HTTP server startup may differ.

Role of each component:

- `@Provider("catalog-service")` must match the provider name in the Pact. **This annotation is not the provider version.**
- `@PactBroker` declares the Pact source as Broker; URL, tokens, and selectors are configured appropriately in the runtime environment.
- `@SpringBootTest(RANDOM_PORT)` starts the provider with a real HTTP layer; `@LocalServerPort` retrieves the live port.
- `@BeforeEach` attaches `HttpTestTarget` so Pact dispatches requests to the server.
- `@TestTemplate` and `PactVerificationInvocationContextProvider` generate verification runs for each interaction; `context.verifyInteraction()` executes matching.
- `@State` prepares required data for Pact interactions, such as creating a product with a given SKU.

Provider state must create isolated data readable by HTTP requests. When JUnit and HTTP requests run in different transactions/threads, uncommitted fixtures can cause APIs to return `404`. If multiple jobs share the same DB/test fixtures, avoid race conditions and interaction-order dependencies.

## 5. How Pact Source Affects Result Publishing

During local experimentation, you may use Pact files generated by consumer tests:

```java
@Provider("catalog-service")
@PactFolder("src/test/resources/pacts")
class CatalogProviderPactTest {
    // JUnit target, template, and states as above.
}
```

This helps catch mismatches early, yet lacks provenance for deployed consumer versions. When the goal is publishing verification results tied to exact contracts on Pact Broker, provider CI typically selects Pacts directly from the Broker with `@PactBroker` and appropriate selectors.

Two concepts to separate:

1. **Where Pacts come from:** local folder or Broker.
2. **Where results are written:** Broker receives verification results when Pact JVM is configured to publish with proper metadata, connectivity, and permissions.

Do not assume `@PactBroker` automatically enables publishing. Conversely, merely turning on the publish flag while reading local Pact files does not ensure results link accurately to Broker-managed Pacts.

## 6. Configuring the Two Core Properties

In common Pact JVM provider 4.x releases, configuring result publishing typically uses:

```properties
pact.provider.version=<immutable-provider-version>
pact.verifier.publishResults=true
```

Where:

- `pact.provider.version` identifies the provider build that executed verification.
- `pact.verifier.publishResults` enables sending verification results to the Broker.
- Broker URL and credentials allow the verifier to fetch Pacts and upload results to the right place.
- Branch/tag metadata and consumer version selectors are added when workflows manage branches, deployed versions, or in-progress changes.

Property names and advanced config options must be verified against **the exact Pact JVM version used**. Keeping a single compatible dependency version across the project is essential for repeatable test configuration.

### Do Not Publish Without a Version

On a developer's machine, you can run Pact verification to observe errors without publishing official results. A local run lacking build identifiers should never write results with fake versions into the Broker.

Conversely, in CI, if provider version is missing or cannot be authenticated from the build source, the workflow should **fail explicitly** during metadata preparation rather than silently publishing as `unknown`.

## 7. Passing Configuration into the Gradle Test JVM

An illustrative Gradle Groovy DSL setup:

```groovy
plugins {
    id 'java'
}

dependencies {
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    // Replace YOUR_PACT_VERSION with your pinned Pact JVM version.
    testImplementation 'au.com.dius.pact.provider:junit5:YOUR_PACT_VERSION'
}

tasks.named('test', Test) {
    useJUnitPlatform()

    def brokerUrl = System.getenv('PACT_BROKER_URL')
    def brokerToken = System.getenv('PACT_BROKER_TOKEN')
    def providerVersion = System.getenv('PROVIDER_VERSION')
    def ciRun = System.getenv('CI') == 'true'

    if (brokerUrl) {
        systemProperty 'pactbroker.url', brokerUrl
    }
    if (brokerToken) {
        systemProperty 'pactbroker.auth.token', brokerToken
    }
    if (providerVersion) {
        systemProperty 'pact.provider.version', providerVersion
    }

    // Example: publish only on CI with complete metadata.
    def publish = ciRun && providerVersion && brokerUrl && brokerToken
    systemProperty 'pact.verifier.publishResults', publish.toString()
}
```

`YOUR_PACT_VERSION` is a placeholder to replace with a Pact JVM version compatible with your project's JDK, JUnit, and Spring Boot. If CI uses a non-token Broker auth scheme, adjust the publish condition accordingly; do not treat the example condition as mandatory policy for every environment.

**Why configure inside the `test` task?** Gradle runs its own JVM and may fork a separate JVM to run tests. Passing `-D...` to the Gradle launcher does not automatically forward every system property into the `Test` worker JVM. `systemProperty` on the `Test` task routes settings directly to where the Pact verifier executes.

Example CI environment:

```text
PACT_BROKER_URL=https://broker.example.internal
PACT_BROKER_TOKEN=<secret from CI>
PROVIDER_VERSION=a73d9e0a7f2-ci1042
CI=true
```

Never commit tokens into Gradle files, pipeline YAML, or source code. CI's secret manager should provide least-privilege tokens; avoid printing credentials in logs.

With Maven, use Maven Surefire/JUnit Platform and pass equivalent JVM system properties. The key principle is **the Pact verifier must receive the exact provider version at test runtime**, independent of Gradle or Maven.

## 8. Confirming Results Were Actually Published

Each provider verification run generally flows through:

```mermaid
sequenceDiagram
    participant CI as Provider CI
    participant B as Pact Broker
    participant S as Provider state
    participant API as Spring Boot provider
    CI->>B: Fetch selected consumer Pact(s)
    B-->>CI: Interactions to verify
    CI->>S: Set up provider state
    CI->>API: HTTP request per Pact
    API-->>CI: Actual response
    CI->>CI: Verify matching rules
    CI->>B: Publish PASS/FAIL + provider version
    B-->>CI: Confirm result stored
```

Verify **both result types**:

- **Test result:** JUnit invocations ran and Pact matched actual responses.
- **Publication result:** Broker recorded the verification result for the right provider version and Pact.

Possible outcomes:

| JUnit verification | Broker publish | Meaning |
|---|---|---|
| PASS | Succeeded | Compatibility evidence recorded for corresponding version/Pact |
| FAIL | Failure result published | Incompatibility evidence recorded; requires resolution |
| PASS | Publish failed | Local-style test succeeded yet Broker lacks trustworthy records |
| Zero interactions ran | No result | No verification evidence even if pipeline accidentally turned green |
| PASS | Published under wrong version | Broker holds a record, yet it does not represent the build about to deploy |

In Pact, depending on version and config, the verifier can publish failed verifications too so the Broker knows a contract is incompatible. A FAIL verification **does not turn into PASS** merely because uploading succeeded.

When publishing fails due to unreachable Broker, insufficient permissions, or wrong URL, do not proceed with deployment reasoning "JUnit was green." Release gates need a clear policy: require the Broker to have received results for the deployable combination.

### Avoiding Tests Running Zero Interactions

JUnit may skip running verification due to a wrong provider name, Pact Broker selectors returning no Pacts, skipped test classes, or misconfigured JUnit Platform.

Inspect executed interaction counts in JUnit reports/verifier output and confirm expected Pacts appeared. A job exiting with code 0 after running zero interactions **does not prove compatibility**.

## 9. Which Pacts to Select: Not Only Contracts on the Latest Branch

Suppose:

- `order-service@c28f4b1` runs in production and requires `price`.
- `order-service@e35a901` is in release progression and requires `priceMinor`.
- `catalog-service@a73d9e0` only provides `price`.

If the provider pipeline selects only Pacts from the latest `main` branch, it may miss consumers running with older contracts. If it selects only deployed consumers, it may miss new requirements needed by an upcoming consumer release.

Pact Broker supports selecting consumer versions/Pacts by branch, deployed/released status, or rules fitting your Broker/Pact JVM capabilities. A sound policy clarifies:

1. Which consumer versions are running in the target environment?
2. Which consumer versions are about to be eligible for deployment?
3. Are there older consumer versions that must remain supported during migration?
4. Are in-development Pacts included in verification via WIP/pending policies?
5. If no Pacts are selected, should the job fail or are there valid exceptions?

No single default selector solves every scenario. What matters is **understanding and controlling the set of verified interactions**, rather than staring solely at pipeline greenness.

## 10. Meaning of PASS, FAIL, and UNKNOWN

Pact Broker provides evidence per Pact and provider version combination. When assessing deployability, distinguish:

| Status | What does it mean? | Appropriate response |
|---|---|---|
| PASS | Provider version successfully verified the queried Pact | Can serve as part of release evidence |
| FAIL | Verified, yet mismatches or errors were detected | Fix behavior/fixture/contract per workflow and re-verify |
| UNKNOWN / missing result | No verification data yet for the queried combination | Never infer PASS; identify why it is missing and verify if needed |

**UNKNOWN does not equal FAIL**, yet if release policy requires compatibility evidence, UNKNOWN is equally valid grounds to block deployment until a real result exists.

A new Pact published by a consumer after the provider verified an older Pact may require a new verification. There is no "provider passed once, so all future Pacts automatically pass."

## 11. From Result to Deployment Decision

The ultimate goal is using Broker data to evaluate a candidate version against its target environment. With Pact Broker CLI supporting environments, e.g., checking a provider version:

```bash
pact-broker can-i-deploy \
  --pacticipant catalog-service \
  --version a73d9e0a7f2-ci1042 \
  --to-environment production
```

Arguments are illustrative; `catalog-service`, version, and environment must match real data in the Broker. Pipelines use the exit code to decide whether deployment proceeds. On FAIL or missing compatibility evidence under active policy, block the release and surface the reason.

Once the exact artifact deploys **successfully** to production, record the deployment:

```bash
pact-broker record-deployment \
  --pacticipant catalog-service \
  --version a73d9e0a7f2-ci1042 \
  --environment production
```

`record-deployment` tells the Broker which version is actually running in an environment. It does not replace provider verification: a deployed version without matching verification results still lacks test evidence.

### Recording Deployments at the Right Moment

Sequence:

1. Publish Pact on the consumer side.
2. Verify provider and publish results with the right provider version.
3. Run `can-i-deploy` for the deployable version and target environment.
4. Deploy **the verified artifact**.
5. Only after deployment genuinely succeeds, call `record-deployment`.
6. On rollback, update deployment records per your Broker's mechanism and policy.

Do not call `record-deployment` right after building, when tests pass, or while waiting for approval. None of those prove an instance of that version was successfully deployed.

### Why Are Deployment Records Part of Contract Testing?

If a new consumer deployed to production without the Broker knowing, a subsequent `can-i-deploy` for the provider may evaluate against the wrong set of running consumer versions. For gates to be meaningful, keep deployed versions updated for **both consumers and providers**.

## 12. Pending and WIP Pacts Can Make Green Status Misleading

Pact Broker includes pending/WIP mechanisms used in some workflows to let consumers propose new contracts without immediately blocking every provider build.

Key concepts:

- **Pending Pact:** depending on policy and compatibility history, an unsuccessful verification against a new Pact may not immediately fail the provider pipeline.
- **WIP Pact:** allows adding in-development Pacts into the verification set under appropriate selection rules.
- **Verification result:** must still reflect accurate interaction pass/fail, never turning into pass just because a pending policy applies.

For example, new order-service needs `priceMinor`, while catalog currently returns only `price`. The provider pipeline might be allowed to continue under an appropriate pending mode; **that does not prove new order-service can deploy**. The consumer release gate must still verify compatibility against running provider versions.

Therefore, never use the provider pipeline's overall success status alone to conclude **all Pacts in the Broker passed**. Inspect actual per-Pact results and `can-i-deploy` decisions for the exact versions to deploy.

Exact syntax for enabling pending/WIP and selector choices depends on Pact JVM/Broker versions; when adopting, pin them in CI config and document them clearly for report readers.

## 13. Breaking Change Example Across Two Provider Versions

Suppose a new consumer switches to field `priceMinor`, while the old provider returns:

```json
{
  "sku": "KB-42",
  "price": 129000,
  "currency": "VND"
}
```

The consumer's new Pact requires:

```json
{
  "sku": "KB-42",
  "priceMinor": 129000,
  "currency": "VND"
}
```

When verified:

- `catalog-service@a73d9e0` returns the old body, resulting in FAIL against the new Pact.
- `catalog-service@b9182ca` adds `priceMinor` while keeping `price`, potentially PASSing against both old and new consumers if respective matching rules are satisfied.

```mermaid
flowchart TD
    A["Provider a73d9e0"]
    B["Provider b9182ca"]
    C["Old Consumer Pact: price"]
    D["New Consumer Pact: priceMinor"]
    E["PASS"]
    F["FAIL"]
    G["PASS for both"]
    A --> C --> E
    A --> D --> F
    B --> G
```

When results for both provider versions are published accurately, the Broker helps release gates pick safe builds. If every publish uses version `latest`, results overwrite identities and can no longer drive accurate decisions.

Handling breaking changes does not mean hand-editing the consumer's Pact to mirror the provider's new response before the consumer can use it. Keep responses compatible during migration, update consumers in a controlled sequence, and verify the version combinations that will actually be deployed.

## 14. Common Result-Publishing Errors

| Symptom | Common cause | Check and resolution |
|---|---|---|
| JUnit green yet Broker has no results | Publishing disabled, not using Broker source, auth error | Check `pact.verifier.publishResults`, URL/token, verifier logs |
| Results appear under `unknown` | CI variable not forwarded to test JVM | Check `PROVIDER_VERSION` and `systemProperty` config |
| Result has version A while deployed image is B | Wrong commit, rebuild, or wrong manifest | Cross-check artifact digest, commit, build ID |
| Tests verify zero interactions | Wrong provider name, empty selector, JUnit did not discover class | Read report and actual executed interaction count |
| PASS result for old Pact, new consumer fails | Provider has not verified new Pact, selector misses new branch/version | Check consumer publication and selectors |
| `401/403` when publishing | Wrong/expired/under-privileged Broker token | Reissue secret and scope permissions |
| Timeout connecting to Broker | URL/proxy/TLS or Broker unavailable | Check network, truststore, controlled retries |
| `can-i-deploy` returns UNKNOWN | Missing verification result or deployment record | Trace exact version/environment pair |
| CI green despite pending mismatch | Pending policy allows provider pipeline to stay green | Check per-Pact results and consumer release gate |
| Provider verification fails intermittently | Unisolated provider state or uncommitted data | Fix fixtures, transactions, and parallelism |

The two most helpful diagnostic questions are: **which Pacts did the test run against?** and **under which provider version were results published?** Answers separate behavior bugs, contract-selection errors, and metadata errors.

## 15. Keeping the Workflow Secure and Reliable

### Metadata Must Come from Trusted CI

Derive commit/build versions from actual checkouts and build pipelines; avoid letting jobs accept arbitrary manual input for an existing provider version that could overwrite another artifact's evidence.

### Tokens Must Never Appear in Logs

Broker secrets come from the CI secret store. Never commit tokens into properties files or scripts, never enable logging that dumps URLs with embedded credentials, and never print entire environments. Runners should have least-privilege access to read needed Pacts and write results.

### Fail Loudly on Zero Pacts

If the provider is expected to support active consumers yet selectors return 0 interactions, pipelines must report that clearly. "Zero tests executed, exit code 0" is not trustworthy compatibility evidence.

### Keep Provider State Stable

Provider verification only has value if responses reflect real behavior of the tested build. State must prepare data readable from HTTP requests, avoid production DBs, stay independent of interaction order, and avoid mocking away entire endpoints.

### Same Version When Promoting Across Environments

Evidence from staging still applies to the same promoted artifact; new environments are reflected via deployment records. If the artifact changes, create a new version and corresponding verification.

## 16. Comparing with Spring Cloud Contract

Both Pact and Spring Cloud Contract can support boundary testing in Java/Spring, yet artifact and result mechanisms differ.

| Aspect | Pact JVM provider + Pact Broker | Spring Cloud Contract |
|---|---|---|
| Contract source | Consumer generates Pact; provider loads from file/Broker | Contract DSL typically maintained on the provider side |
| Provider test | Pact verifier reads and replays interactions | Build plugin typically generates provider tests |
| Consumer-side test | Pact mock server and consumer tests | Generated stubs, publishable and runnable with Stub Runner |
| Versioned evidence | Provider verification result tied to provider version/Pact in Broker | Artifact/stub versions and test results per CI policy |
| Release gate | Can use `can-i-deploy` and deployment records | Needs gates tailored to team-managed artifacts/tests |

Successfully generating stubs with Spring Cloud Contract does not automatically create Pact verification results. Publishing results to Pact Broker does not automatically generate Spring Cloud Contract stubs. If a team uses both tools, establish the primary source of truth and prevent out-of-sync artifacts.

## 17. Operational Checklist Before Enabling Automated Releases

- [ ] `@Provider` name matches the exact pacticipant published by consumers.
- [ ] Pact provider verification runs over a real HTTP layer with stable provider state.
- [ ] JUnit Jupiter executed required interactions; actual test counts verified.
- [ ] Pact source is the right-environment Broker with selectors covering relevant consumer versions.
- [ ] CI generates an immutable `PROVIDER_VERSION` from the build/commit/artifact under verification.
- [ ] Gradle/Maven forwards `pact.provider.version` into the verifier JVM.
- [ ] `pact.verifier.publishResults` is enabled only with valid version and Broker permissions.
- [ ] Broker token/URL come from trusted secrets/environment.
- [ ] PASS/FAIL results appear in the Broker under the exact provider version and Pact.
- [ ] Pipeline distinguishes PASS, FAIL, and missing evidence; never treats UNKNOWN as PASS.
- [ ] Before deployment, `can-i-deploy` runs for the exact version and environment.
- [ ] Only verified artifacts are deployed; deployments are recorded only after succeeding.
- [ ] If pending/WIP is used, operators understand the difference between pipeline green and verification PASS.
- [ ] Verification results trace back to commit, build ID, and artifact digest.

## 18. Reasoning Exercises

### A. Provider Publishes Results with `latest`

Two different provider commits were verified yet both used `pact.provider.version=latest`. Why is this dangerous?

**Explanation:** The Broker cannot reliably distinguish which result belongs to which build; when deploying a specific artifact, there is no trustworthy mapping back to verification of that exact artifact. Replace it with an immutable version identifier and ensure the same version appears across testing and deployment.

### B. 20 Provider Tests Pass Yet `can-i-deploy` Returns UNKNOWN

Should you bypass the gate since all tests are green?

**Explanation:** No. Inspect which Pacts ran, whether results published successfully under the right provider version, and whether the Broker knows which consumer versions are deployed in the target environment. Green tests are only one piece of the evidence chain.

### C. Consumer Creates a New Pact While Provider Uses Pending Policy

The provider pipeline is green, yet verification against the new `priceMinor` requirement still FAILS. Can the new consumer deploy yet?

**Explanation:** Not safe to deploy yet. Pending reduces disruption of new Pacts on the provider pipeline, yet does not manufacture compatibility evidence. The consumer release gate must verify that a provider version capable of satisfying the new Pact is available.

### D. Results Published Successfully Yet Artifact Was Rebuilt

Provider verification tested image A. The deploy step rebuilt image B from the same commit with slightly changed dependencies. Can A's result be used for B?

**Explanation:** Do not assume so. Results apply to build A's behavior; deploy the exact verified artifact or re-verify and issue a matching version/verification if the build changed.

### E. Deployment Succeeded Yet `record-deployment` Was Forgotten

What can happen on the next release?

**Explanation:** The Broker may not know which provider version is actually running in the environment; `can-i-deploy` for an upcoming consumer release may evaluate incomplete or stale data. Synchronize deployment records on time and handle rollbacks properly.

## Conclusion

**Tagging provider versions** turns green Pact verification runs into evidence traceable to **a specific build**. **Publishing verification results** uploads that evidence to Pact Broker so other services and pipelines can assess compatibility across versions that truly matter.

The practice chain to remember is: consumer publishes Pact → provider verifies real implementation → publish verification result with immutable `pact.provider.version` → run `can-i-deploy` before releasing → deploy the verified artifact → record successful deployment. Missing versions, missing results, or missing deployment records can leave a green pipeline unable to protect the system against breaking changes.
