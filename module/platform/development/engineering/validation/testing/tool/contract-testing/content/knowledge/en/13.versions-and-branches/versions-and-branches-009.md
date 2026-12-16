# Versioning Rules When Rebuilding the Same Source Code

A pipeline can build `checkout-service` twice from the **exact same Git commit** yet produce two different JARs. Or it can build twice into the exact same image digest simply because the previous run lost connectivity to Pact Broker and needed to retry publishing. In both cases, if CI uses the commit SHA as the application version, Pact Broker may see the exact same version name—while **what that version represents** is not necessarily identical.

Conversely, another team always attaches CI run IDs as application versions. Every rerun creates a new version even when source, binary, and contract are completely unchanged. While not inherently wrong, this inflates the compatibility matrix, deployment history, and verification volume if clear rules are absent.

This lesson belongs to the **Versions and Branches** chapter in module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING` on Java/Spring contract testing with Pact, Pact Broker, and Spring Cloud Contract. Its goal is to answer with clear reasoning:

- When rebuilding the **exact same source code**, should a new application version be created?
- When is a **commit SHA** sufficient as a version, and when must you add a **build ID** or artifact digest?
- Does an unchanged pact mean provider verification is no longer needed?
- When simply rerunning a pipeline, how should pacts or verification results be published?
- When promoting the same artifact from staging to production, should you rebuild and change versions?
- How can `can-i-deploy` compare against the exact versions actually running?

**Overarching principle:** an application version must identify **one exact traceable, deployable application build**, not just an arbitrary CI run label. **Pact content** and **verification result** are separate axes and must never be conflated with application version.

## 1. Why is rebuilding the same source code a contract testing issue?

Suppose consumer `checkout-service` is built from commit `a1b2c3`:

```text
Git commit:              a1b2c3
CI run:                  1001
Application version:     a1b2c3
Artifact:                checkout.jar
Pact content:            A
Provider:                pricing-service
```

The next day, the team reruns the same commit:

```text
Git commit:              a1b2c3
CI run:                  1002
Application version:     a1b2c3
Artifact:                checkout.jar
Pact content:            A
```

If both artifacts are genuinely identical, identically configured, and share the same pact, keeping the version can represent **reusing one exact application artifact identity**. Yet if the second run uses a different JDK, different resolved dependencies, or a different build profile, the application might send different HTTP requests despite the unchanged Git SHA. Reusing the same version then loses the ability to distinguish the two artifacts.

What Pact Broker needs is not a fresh name on every CI click, but reliable links:

1. Which consumer application version uses which pact?
2. Which provider application version verified that pact?
3. Which exact version deployed to the target environment?
4. On rollback or promotion, does that version's compatibility evidence still hold?

**Failing to separate these entities yields wrong deployment decisions even when every individual step is "green."**

## 2. Five independent identifiers to understand

| Identifier | Question it answers | Example | Is it the application version in Pact Broker? |
|---|---|---|---|
| **Source revision** | Which commit did the source come from? | `a1b2c3` | Usable, if it sufficiently identifies the artifact |
| **Build execution** | Which pipeline execution ran? | `run-1002-attempt-2` | Optional; helpful for tracing |
| **Artifact identity** | Which binary/container bytes are deployed? | `sha256:9b8e...` | Can serve as version basis or metadata |
| **Application version** | Which immutable application build? | `a1b2c3-b1002` | **Yes** |
| **Pact content identity** | Which set of expectations? | `Pact A` | **No**, this is contract content |

Beyond these five identifiers lie **branch**, **environment**, **deployment event**, and **provider verification result**. Each plays a distinct role.

Example:

```text
Consumer app version: checkout@a1b2c3-b1002
Pact content:         A
Provider app version: pricing@f4e5d6-b2030
Verification:         PASS for A against pricing@f4e5d6-b2030
Environment:          production
Deployment:           checkout@a1b2c3-b1002 deployed
```

That is the data a compatibility system requires. Some Pact Broker workflows can reuse evidence for identical pact content, yet **PASS must never be assigned** to a different application version without valid Broker/process evidence.

### 2.1. Build ID is not pact version

`run-1002` denotes a pipeline execution, whereas pact A describes what the consumer needs from the provider. A new build can generate the **same pact A**, while a DSL/matcher tweak can change the pact even before production logic changes.

Keep separate:

- Application version: tied to build/artifact.
- Pact content: tied to consumer–provider contract.
- Verification result: tied to checking one pact against a provider version.
- CI run ID: tied to an execution for incident debugging.

### 2.2. Pact specification version is yet another axis

Pact specification V3/V4 describes **Pact file format and features**, not `checkout-service`'s version or HTTP API business version. Upgrading Pact JVM may alter pact file representation without necessarily altering communication meaning. Never use Pact specification version as an application version.

## 3. Four rebuild scenarios: policy cannot be one-size-fits-all

| Source code | Artifact bytes/behavior | Pact content | Sensible identification |
|---|---|---|---|
| Identical | **Identical** | Identical | Can keep old application version if version denotes immutable artifact; new CI run is just an attempt |
| Identical | **Different** | Identical | Should issue a different application version for the different artifact; verify appropriately |
| Identical | Identical | **Different** | Suspect non-deterministic pact generation/test inputs or changed test/tool; investigate before publishing |
| Identical | **Different** | **Different** | New version and new pact; identify changed build environment/config/dependencies |
| Different | Identical communication | Identical | New version for new app build; pact content may stay the same |
| Different | Different communication | Identical/Different | New version, new pact if needed, provider verification required |

"Identical behavior" is broader than **identical byte hashes**. Two JARs differing only by embedded timestamps might behave identically, yet if version policy identifies artifact bytes, do not silently merge them into one version. Conversely, **identical bytes do not guarantee identical runtime behavior** if feature flags, configuration, secrets, database schemas, or external dependencies differ.

### 3.1. The single most important rule

**Never use the same application version to refer to two artifacts whose equivalence you cannot prove under your team's identity policy.**

Two valid designs exist, and one must be chosen and applied consistently:

- **Source-revision-based versioning:** use commit SHA **only when** builds are reproducible or every artifact is promoted from one chosen build; Git SHA suffices to trace a unique artifact.
- **Build-artifact-based versioning:** use Git SHA + unique build ID or digest; every distinct artifact/build gets its own identifier even when source is unchanged.

Never use commit SHA alone out of habit if dependencies or packaging can produce two differing builds from one commit.

## 4. Two common versioning strategies

### 4.1. Strategy A — source-based immutable version

Example:

```text
APP_VERSION=a1b2c3
SOURCE_COMMIT=a1b2c3
ARTIFACT_DIGEST=sha256:9b8e...
```

Advantages:

- Easy correlation from Pact Broker back to commit.
- Build retries on identical source can reuse the version.
- Compact version count when truly one artifact comes from each commit.

Mandatory conditions for trustworthiness:

1. Dependencies are pinned/locked with no silent resolution causing differing artifacts.
2. Build environment, JDK, compiler, plugins, and code-generator inputs are controlled.
3. Artifacts are **stored, promoted, and redeployed**, rather than rebuilt ad hoc per environment.
4. Artifact digests exist and `version → artifact` mapping is stored.
5. When a different build emerges from the same commit, the pipeline **never silently replaces the artifact** tied to the old version.

If these conditions cannot be met, a bare commit SHA is not a strong enough identity.

### 4.2. Strategy B — build-based immutable version

Example:

```text
SOURCE_COMMIT=a1b2c3
BUILD_RUN=1002
APP_VERSION=a1b2c3-b1002
ARTIFACT_DIGEST=sha256:c0de...
```

Advantages:

- Every new artifact gets its own version when build inputs change.
- Easy correlation with CI runs, SBOMs, image digests, and provenance.
- Eliminates ambiguity when rebuilding the same source with a newer JDK or dependency.

Trade-offs:

- Reruns can generate many application versions if every attempt gets a new number.
- The Broker may receive many versions linked to the same pact content.
- Requires clear promote/record-deployment rules to avoid mixing up retries.

**There is no universal rule saying "Pact Broker requires a different version on every CI run."** Define the identity an application version represents. When a team versions by artifact, promoting the exact same artifact across environments **keeps one version**; never mint a new version per environment.

### 4.3. Pragmatic operational recommendation

In modern Java/Spring CI, a durable approach is:

- Use an **immutable, unique version per deployable build artifact**.
- Store `sourceSha`, `buildId`, and `artifactDigest` as build/provenance metadata.
- Use that exact version when the consumer publishes pacts, the provider publishes verifications, and deployments are recorded.
- For retries of the **exact same immutable artifact**, keep the version; only increment CI attempt ID.
- For rebuilds producing a **different artifact**, issue a new version per chosen policy.

This avoids collapsing two binaries into one identity without multiplying versions needlessly on publish retries.

## 5. Why does the same Git SHA still yield different artifacts?

In Java/Spring, `mvn package` or `gradle bootJar` can depend on far more inputs than source code:

| Source of variation | Example | Potential impact |
|---|---|---|
| Unpinned dependencies | Version ranges, shifting `SNAPSHOT` | Different client/serializer libraries |
| Build tool/plugin changes | Maven plugin/Gradle wrapper/JDK | Different bytecode or packaging |
| Build profiles | `dev` vs `prod` | Different beans/configs/feature flags packaged |
| Generated sources | OpenAPI client generator, annotation processors | DTOs and HTTP adapters shift |
| Timestamp/build metadata | Manifest `Build-Time`, archive timestamps | Digest differs even if behavior matches |
| Resource injection | Hostname, branch, env vars, secrets | Different runtime behavior or config |
| Base Docker image | Updated image tag without digest pinning | Different OS/JRE/runtime |
| Compiler/JDK | Different `javac` version/flags | Different bytecode/serialization behavior |
| Artifact packaging | Layer order, buildpacks, reproducibility flags | Different image digest |

Most dangerous for contract testing are changes **affecting communication**:

- Jackson/HTTP client dependency bump shifts JSON field types.
- OpenAPI generator changes field names or query encoding.
- Spring Boot upgrade alters validation/exception mapping.
- Packaged feature flags or default profiles change endpoint behavior.
- HTTP client interceptors add/remove headers.
- Consumer serializer changes cause pact consumer tests to diverge from production.

Therefore, when rebuilding the same SHA, at least verify **whether the artifact is actually identical**, and if different, which inputs changed.

### 5.1. What is a reproducible build?

A *reproducible build* strives to ensure identical declared inputs yield bit-for-bit identical output across runs. In Java, this can require:

- Pinning JDK distribution and version.
- Pinning Maven/Gradle wrappers and plugins.
- Using lockfiles or dependency verification.
- Fixing artifact repository sources and generated inputs.
- Normalizing timestamps, archive ordering, and metadata.
- Avoiding embedding random values into packages.
- Storing SBOM/provenance and checksums.

**Reproducibility makes source SHAs more reliable as versions**, yet does not replace Pact provider verification. The application still must be checked for compatibility against supported contracts.

## 6. Do not use application version as an environment or branch label

These strings are **unsuitable** as immutable versions:

```text
main
develop
production
latest
1.0.0-SNAPSHOT   (if reused across multiple artifacts)
checkout-dev
```

Reasons:

- `main` points to different commits over time.
- `production` is an environment, not an artifact.
- `latest` is a mutable tag.
- `SNAPSHOT` can be an artifact that changes across publications.
- A force-moved release tag breaks historical identification.

Better:

```text
application version: a1b2c3-b1002
branch: main
environment: production
artifact digest: sha256:c0de...
```

Pact Broker uses branch to **select relevant versions/pacts** and uses environment/deployment data to know which versions are running. Those metadata fields **never replace** the application version.

### 6.1. Same commit on two branches

One Git commit can exist on both `main` and `release/2.1`. If both reference the **exact same immutable artifact**, they can share one application version with branch/source metadata per policy. If each branch uses a different build configuration producing a different artifact, separate version identities are required.

Never append the branch name into the version just for uniqueness when branch already has its own field; however, if the pipeline produces two different artifacts from one commit, you need an identity distinguishing them. The artifact and operational model decide.

## 7. Consumer publishing pacts when rebuilding the same source

Pact consumer tests generate contract content from the **adapter the consumer actually uses**. Example `checkout-service` calling `pricing-service`:

```java
record QuoteRequest(String sku, int quantity) {}

record QuoteResponse(
    String quoteId,
    BigDecimal amount,
    String currency
) {}

final class PricingClient {
    private final RestClient http;

    PricingClient(String baseUrl) {
        this.http = RestClient.create(baseUrl);
    }

    QuoteResponse quote(QuoteRequest request) {
        return http.post()
            .uri("/v1/quotes")
            .contentType(MediaType.APPLICATION_JSON)
            .body(request)
            .retrieve()
            .body(QuoteResponse.class);
    }
}
```

With Spring Framework 6.1+ and Pact JVM JUnit 5, consumer Pact tests can declare the interaction:

```java
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "pricing-service")
class PricingClientPactTest {

    @Pact(consumer = "checkout-service")
    RequestResponsePact quotePact(PactDslWithProvider p) {
        return p
            .given("SKU-42 is quotable")
            .uponReceiving("checkout requests a quote")
            .path("/v1/quotes")
            .method("POST")
            .headers(Map.of(
                "Content-Type", "application/json"
            ))
            .body(new PactDslJsonBody()
                .stringValue("sku", "SKU-42")
                .integerType("quantity", 2))
            .willRespondWith()
            .status(201)
            .headers(Map.of(
                "Content-Type", "application/json"
            ))
            .body(new PactDslJsonBody()
                .stringMatcher(
                    "quoteId",
                    "^Q-[0-9]+$",
                    "Q-100"
                )
                .numberType("amount", 250000)
                .stringValue("currency", "VND"))
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "quotePact")
    void realAdapterSendsContractRequest(MockServer server) {
        PricingClient client = new PricingClient(server.getUrl());

        QuoteResponse actual = client.quote(
            new QuoteRequest("SKU-42", 2)
        );

        assertEquals("VND", actual.currency());
    }
}
```

This is a conceptual example; imports/dependencies, matcher overloads, and Pact JVM version must match your project. `integerType("quantity", 2)` guards the type, not asserting exact value 2 in every case. If an interaction needs exact `2`, use the corresponding matcher.

### 7.1. Build retry scenario, pact unchanged

When running twice from the **same artifact** with the same generated pact, preserve these links:

```text
checkout app version: a1b2c3-b1002
Pact content:         A
CI execution:         run-1002, attempt-1
CI execution retry:   run-1002, attempt-2
```

The publish step can retry per idempotent workflow mechanics, while ensuring the **same version never binds to a different pact**. Never generate a new version merely because a network request to the Broker timed out, provided the artifact already has a fixed unchanged identity.

### 7.2. Rebuild produces a different binary while pact stays identical

```text
checkout@a1b2c3-b1002 -> Pact A, image digest D1
checkout@a1b2c3-b1011 -> Pact A, image digest D2
```

Even with identical A, `b1011` is a new artifact. Two versions **can require the same pact**, yet must be recorded separately because deployment/version tracking and code provenance differ.

Pact Broker can recognize shared content; whether verification evidence is reused or rerun depends on Broker/verifier/selector policy. Never fabricate a new PASS result by copying an old build's log.

## 8. Pact content must be deterministic when code is unchanged

An especially dangerous bug is generating a different pact on every run even when consumer and API expectations are unchanged.

### 8.1. Anti-pattern: random sample values

```java
new PactDslJsonBody()
    .stringMatcher(
        "quoteId",
        "^Q-[0-9]+$",
        "Q-" + System.nanoTime()
    );
```

On every run, the `quoteId` example changes. The regex matching rule stays the same, yet **the pact file content may change**.

As a result:

- Broker may record differing pact content despite nearly identical matcher semantics.
- Pact history gets noisy.
- A CI retry of the same application version can produce non-identical pacts.
- Developers struggle to separate meaningful contract changes from test-data churn.

**Fix:** fixed examples, matchers suited to dynamic data:

```java
new PactDslJsonBody()
    .stringMatcher(
        "quoteId",
        "^Q-[0-9]+$",
        "Q-100"
    );
```

### 8.2. Sources of random pact drift

- `UUID.randomUUID()` generating expected bodies.
- `Instant.now()` embedded into examples.
- Unordered maps/sets altering serialized pact artifact output.
- Tests sensitive to CI timezone/locale/defaults.
- Leftover Pact files from a prior suite not cleaned properly.
- Unpinned Pact JVM/library version drift.
- A failing test omitting interactions from output artifacts.
- Test DSL conditionally adding interactions based on environment variables.

Always **inspect the generated pact artifact** when content differs; never rely solely on code "looking unchanged" in your IDE.

### 8.3. Contract diff vs semantic diff

Changing example `Q-100` to `Q-200` under a valid regex alters bytes without changing the set of valid provider responses. Conversely, changing `stringValue("currency", "VND")` to `stringType("currency", "VND")` relaxes the contract substantially even though the example remains `VND`.

When rebuilding the same source, compare:

1. Added/removed interactions?
2. Changed request path/method/query/header/body?
3. Changed response status/body?
4. Changed matching rules?
5. Changed examples or metadata without semantic change?
6. Different Pact specification/runtime toolchain?

If the same application version produces a different pact, **do not overwrite-publish** as routine. Determine whether build identity was misused or pact generation is non-deterministic.

## 9. How are versions and pacts published distinctly?

The consumer publishes pact test results along with a **consumer application version**.

Descriptive example (not executed here):

```bash
export PACT_BROKER_BASE_URL="https://pact-broker.example.test"
export PACT_BROKER_TOKEN="<CI_SECRET>"

export APP_VERSION="a1b2c3-b1002"
export APP_BRANCH="main"

pact-broker publish ./pacts \
  --consumer-app-version "$APP_VERSION" \
  --branch "$APP_BRANCH"
```

Notes:

- `./pacts` must come from consumer Pact tests of the **identified build**.
- `APP_VERSION` must map to a deployable artifact.
- `APP_BRANCH` is branch metadata; never use `main` as version.
- Tokens are CI secrets; never hardcode real values or print them to logs.
- CLI options and auth environment variable syntax depend on your actual Pact CLI/Broker version.

A solid workflow also records:

```text
Application version
Source commit
Build ID + attempt ID
Artifact checksum/digest
Pact artifact checksum
Pact Broker publication result
CI job URL
Timestamp / provenance
```

Use this data to verify that the **same version is never accidentally published with a mismatched pact**.

### 9.1. Publish retry vs rebuild

**Publish retry:**

```text
Artifact D1 exists, Pact A generated
-> publish request times out
-> retry sending Pact A + app version V1
```

Version V1 can be kept. This is a network operation retry, **not a new application build**.

**Rebuild:**

```text
Rerun compile/package from source a1b2c3
-> artifact digest D2 differs from D1
-> Pact A may remain unchanged
```

Consider issuing a new version V2 for D2, or enforcing re-use of D1 if the team insists on source-based version V1. Never treat both situations as equivalent just because the source SHA matches.

## 10. Provider verification must also identify the exact build

Provider `pricing-service` verifies pacts from the Broker against its own code/HTTP target. A Java/Spring skeleton:

```java
@Provider("pricing-service")
@PactBroker(
    url = "https://pact-broker.example.test"
)
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class PricingProviderPactVerificationTest {

    @LocalServerPort
    int port;

    @Autowired
    PricingContractFixtures fixtures;

    @BeforeEach
    void target(PactVerificationContext context) {
        context.setTarget(
            new HttpTestTarget("localhost", port)
        );
    }

    @State("SKU-42 is quotable")
    void quotableSku() {
        fixtures.prepareQuotableSku("SKU-42");
    }

    @TestTemplate
    @ExtendWith(
        PactVerificationInvocationContextProvider.class
    )
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

This is a directional skeleton. Real projects must add imports, test profiles, Broker authentication, selectors, fixtures, and result publishing configuration matching your pinned **Pact JVM version**.

If the provider has:

```text
Source commit:          f9e8d7
Build 201:              pricing@f9e8d7-b201, digest P1
Build 202:              pricing@f9e8d7-b202, digest P2
Pact content selected:  A
```

Then `pricing@f9e8d7-b201 PASS A` **does not automatically prove** `pricing@f9e8d7-b202 PASS A` if P2 can behave differently. Provider behavior can be altered by a newer dependency/Jackson version even when source is unchanged.

### 10.1. Must publish verification results with the provider version

Pipeline concept:

```text
Provider artifact P2
    -> start provider with controlled test configuration
    -> verify selected consumer pacts
    -> publish result with provider app version V2
    -> compatibility gate checks V2 against deployed consumers
```

With Pact JVM, configuration properties typically publish verification results and set provider version/branch, such as `pact.verifier.publishResults` and `pact.provider.version`. Exact names, setting mechanisms, and branch metadata support must be checked against your **pinned Pact JVM version**. Do not copy parameters from mismatched documentation and assume results published.

### 10.2. Rerunning verification on the same artifact

If provider verification fails due to Broker timeout, unready test database, or job cancellation before publishing, you can **rerun against the exact same artifact P2** under the same provider application version V2. Each attempt has its own log, while the artifact's identifying version stays unchanged.

Conversely, if you **rebuild the provider** producing artifact P3 distinct from P2, treat P3 as a new artifact per version policy. Never attach results run on P3 to version P2.

## 11. PASS results do not depend solely on version

A provider binary does not run in a vacuum. Test targets also depend on:

- Spring profiles and feature flags.
- Database state and schema version.
- External service test doubles.
- System clock/timezone.
- Security configuration.
- Pact selectors and fetched contracts.
- Pact verifier/runtime version.
- CI container/configuration.

Thus, if the exact same artifact verifies twice with differing outcomes, classify this as:

1. **Infrastructure error:** Broker, test database, network.
2. **Non-deterministic fixture:** provider state seeded inconsistent data.
3. **Config drift:** different test profile or feature flag.
4. **Tooling change:** different Pact JVM/serializer.
5. **Non-deterministic product behavior:** race conditions, time dependencies.

**Application version identity is necessary for traceability, not sufficient proof of all runtime variations.** Store test configuration and build provenance while stabilizing the verification environment.

### 11.1. When should a passing rerun NOT erase failure traces?

If attempt 1 genuinely failed because the provider returned `500`, and attempt 2 passed because a fixture happened to differ, that is a flakiness signal; never inspect only the final state and erase prior logs. Investigate to classify mismatch vs infrastructure issues, preserve traceable results, and ensure pipelines decide on **trustworthy verification results**.

Never alter matchers to paper over a missing-data state-setup bug.

## 12. Compatibility matrix links versions to pact content

Suppose the consumer has two builds from the same source:

| Consumer application version | Source | Artifact | Pact content |
|---|---|---|---|
| `checkout@a1b2c3-b1001` | `a1b2c3` | D1 | A |
| `checkout@a1b2c3-b1002` | `a1b2c3` | D2 | A |
| `checkout@a1b2c3-b1003` | `a1b2c3` | D3 | B |

And the provider has:

| Provider version | Artifact | Verify A | Verify B |
|---|---|---|---|
| `pricing@p201` | P1 | PASS | FAIL |
| `pricing@p202` | P2 | PASS | PASS |
| `pricing@p203` | P3 | No evidence yet | No evidence yet |

This is an **illustrative table**, not live Broker output.

- `checkout b1001` and `b1002` are two application versions that can share contract A.
- `checkout b1003` produced B despite source remaining `a1b2c3`: investigate why identical source yielded a different pact.
- `pricing p202` satisfies both A and B.
- `pricing p203` has no results yet; **do not auto-assign PASS** from `p202`, even if `p203` is merely a rebuild.

### 12.1. Do not manually multiply verification results

Pact Broker includes mechanisms managing pact content, version associations, and verification results. Optimizations like recognizing identical content or avoiding redundant verifications depend on Broker/verifier versions and policies. Never write custom scripts declaring "PASS for every consumer version sharing this SHA" out of convenience.

Rely on the **actual compatibility evidence held by the Broker**, configured selectors, and `can-i-deploy`. If the system reports missing verification, locate where data is missing instead of faking a pass.

### 12.2. Pact content changing does not necessarily break compatibility

Pact B might merely add a field the provider already returns, in which case `p202` passes immediately. Conversely, Pact A might omit a constraint the real consumer actually needs, meaning passing A does not prove system completeness. Consumer tests must guard genuine dependencies.

## 13. Branch, merge, and rebuild: which policy is right?

One source commit `a1b2c3` can be built in many contexts:

- Pull request branch `feature/checkout`.
- Post-merge into `main` (if fast-forward preserves commit).
- Release branch `release/2.5`.
- Scheduled rebuild for base image/JDK security fixes.
- Retry after CI outage.

Decision table:

| Scenario | New version? | New pact? | Action required |
|---|---|---|---|
| Rerun publish for same pact/artifact | Usually no | No | Keep version, log new attempt |
| Rerun tests on same artifact | Usually no | No if deterministic | Evaluate results, keep identity |
| Rebuild yielding identical digest | Can keep version if identity policy is artifact-based | No if same generator/inputs | Cross-check provenance and mapping |
| Rebuild yielding different digest | Usually yes | Depends | Use distinct identity, verify impact |
| Merge creating new commit and new artifact | Yes | Maybe not | Publish new app version; pact may match |
| Only updating branch metadata for same version | Not necessarily | No | Update association per supported workflow |
| Scheduled dependency/base-image rebuild | Usually yes | Maybe not | New version, test/verify exact artifact |
| Promoting exact staging artifact to production | **No** | **No** | Record deployment of same version in new environment |

**Never use branch names as versions**, because branches are pointers changing over time. A version must be immutable and linkable to a specific artifact.

### 13.1. Merge changes commit SHA while pact stays unchanged

Example:

```text
feature commit: f123
main merge commit: m456
Pact content: A in both
```

This is normal. Two application builds can have distinct versions per source/build policy while pact A stays unchanged. Do not force a "contract version 2" just because the merge commit changed.

### 13.2. What if every branch has the same app version?

If CI publishes pacts from all branches using a truncated short SHA `a1b2c3`, version name collisions can occur without sufficient uniqueness. Use a full-length or collision-resistant SHA, plus build identity if needed. Branch metadata is passed separately so the Broker selects pacts by branch.

## 14. Promotion from staging to production: build once, deploy many

A deployment model should avoid rebuilding when switching environments:

```mermaid
flowchart LR
    S[Source commit a1b2c3] --> B[Build once -> artifact D1]
    B --> V[App version V1]
    V --> T[Deploy to test]
    T --> G[Compatibility check]
    G --> U[Deploy SAME D1 to staging]
    U --> P[Deploy SAME D1 to production]
    P --> R[Record deployment V1]
```

Benefits:

- `V1` always denotes artifact `D1`.
- Pact consumer/provider verification results and security scans trace back to the same build.
- No "production artifact" is accidentally rebuilt with altered dependencies.
- Rollback redeploys an older verified artifact/version.

### 14.1. What if each environment forces a separate rebuild?

If rebuilding yields a different artifact (`D2`), that is a **different application build** under an artifact-based version policy; never claim "we tested D1 so production D2 must be equivalent."

Even when externalizing configuration around a shared binary D1, check **environment-specific behavior**: feature flags, downstream URLs, auth, schemas, etc. can alter runtime behavior. Sharing binary/digest gives a strong provenance baseline, not a substitute for per-environment smoke/integration checks.

### 14.2. Should you create a new version when redeploying the same artifact?

No. A new deployment event can redeploy the **same app version V1**. What updates is environment metadata: which deployment, when, which version. Never invent `V1-prod-2` as an "application version" just because it is the second deployment if the identified bytes/behavior remain V1.

## 15. `can-i-deploy` and `record-deployment` do not use arbitrary CI run IDs

Pact Broker CLI example:

```bash
pact-broker can-i-deploy \
  --pacticipant checkout-service \
  --version "$APP_VERSION" \
  --to-environment production
```

After successful deployment:

```bash
pact-broker record-deployment \
  --pacticipant checkout-service \
  --version "$APP_VERSION" \
  --environment production
```

Syntax is illustrative; check your CLI/Broker version and choose the right environment/deployment or release workflow. For meaningful checks, the Broker needs running version data, relevant pacts, and compatible verification results.

### 15.1. When CI retries the deploy step

Suppose the deployment step retries after an orchestration timeout:

```text
Build artifact: D1
Application version: V1
Deployment attempt: attempt-1 -> timeout
Deployment retry: attempt-2 -> success
```

Do not mint V2 for the retry. Recording deployment after confirmed success should record **V1**. If attempt-1 actually deployed while losing its acknowledgement, verify actual deployment state before double-recording or rolling back per procedure; never assume a deploy did not happen simply because an HTTP client timed out.

### 15.2. Do not reuse another version's `can-i-deploy` result

`can-i-deploy` for V1 does not prove V2 is deployable, even if V2 shares the same source SHA. If V2 is a different artifact with its own version, evaluate V2 against deployed consumers/providers and record deployment under V2.

## 16. A sample CI workflow with transparent versioning

This is a **workflow diagram**, not a script executed in this lesson:

```mermaid
flowchart TD
    A[Checkout source commit] --> B[Build immutable artifact]
    B --> C[Assign APP_VERSION and digest]
    C --> D[Run Pact consumer tests using real HTTP adapter]
    D --> E{Pact generated consistently?}
    E -->|No| F[Stop: investigate pact instability]
    E -->|Yes| G[Publish Pact + consumer app version + branch]
    G --> H[Provider verification against selected pact]
    H --> I[Publish result + provider app version]
    I --> J[can-i-deploy for target environment]
    J --> K{Compatible?}
    K -->|No / unknown| L[Hold deployment]
    K -->|Yes| M[Deploy exact artifact]
    M --> N[Record deployment same APP_VERSION]
```

Separate variables clearly:

```text
SOURCE_SHA        = a1b2c3
CI_BUILD_ID       = 1002
APP_VERSION       = a1b2c3-b1002
ARTIFACT_DIGEST   = sha256:c0de...
PACT_CONTENT_HASH = hash-of-generated-pact
BRANCH            = main
DEPLOY_ENV        = production
```

`PACT_CONTENT_HASH` here is internal metadata for diffing/tracing; it **does not replace** content identity/verification state managed by Pact Broker. When using a build ID as version, preserve the mapping back to source and artifact.

### 16.1. Pseudocode for determining version

```text
if previous immutable artifact is reused:
    use previously assigned APP_VERSION
    verify artifact digest equals recorded digest
else:
    build a new immutable artifact
    compute artifact digest
    assign a unique new APP_VERSION according to project policy
    store APP_VERSION -> source SHA, build ID, digest

run consumer Pact test from this build
validate generated pact is deterministic for the same inputs
publish pact for APP_VERSION
```

Never implement this algorithm as "if SHA matches then version matches" when source hash alone cannot prove identical artifacts. Use a registry/artifact repository or CI provenance as the source of truth.

### 16.2. Inspecting build metadata inside the application

With Spring Boot, an application can safely expose internal build info and log metadata:

```text
app.version: a1b2c3-b1002
build.sourceSha: a1b2c3
build.id: 1002
artifact.digest: sha256:c0de...
```

Not all of it needs to sit on a public endpoint. The goal is incident response: confirming whether a deployed app version matches a Pact Broker verification record. Never embed secrets in version strings.

## 17. Spring Cloud Contract: stub artifact versions must also stay consistent

Spring Cloud Contract can generate stubs and generated tests, commonly publishing stub JARs with Maven coordinates:

```text
groupId:    com.example
artifactId: pricing-service
version:    2.5.0
classifier: stubs
```

This is a **Maven/stub artifact version** in an SCC workflow, not an application version in Pact Broker. Yet the provenance principle is identical:

- Never reuse an immutable release version to publish **different JAR contents**.
- If rebuilding the same source yields a different stub, inspect generator/dependency/contract inputs.
- With `SNAPSHOT`, artifacts can shift per build; consumer tests must know which stub build they fetch.
- Avoid letting consumer CI use an unpinned "latest snapshot," causing local and CI runs to test different stubs.
- Tie generated provider tests to the exact provider application build being released.

Thus, whether using Pact Broker or Spring Cloud Contract, explicitly link **artifact**, **contract content**, and **application build**. The difference lies in storage tools and matrix mechanics; do not assume Pact Broker automatically understands Maven stub versions or vice versa.

## 18. Operational failure modes that are easy to get wrong

### 18.1. CI reruns same commit yet Pact Broker reports changed content

**Symptom:** same version `a1b2c3`, pact A on prior attempt and pact B on subsequent attempt.

**Check first:**

- Do Pact examples contain `UUID.randomUUID()`/`Instant.now()`?
- Is the test suite generating the exact same interaction set?
- Are stale Pacts left in the output directory?
- Did Pact JVM/spec version change?
- Did build/test profiles or feature flags change?
- Do both artifacts actually have identical checksums?

**Decision:** if pact generation is non-deterministic, fix tests/toolchain. If artifacts differ, assign versions per policy. Never quietly overwrite-publish B onto the same application identity.

### 18.2. Same SHA, application behavior changes due to `SNAPSHOT` dependency

**Symptom:** rebuild on same SHA; Jackson serialization turns a JSON number into a string; provider verification fails.

**Decision:** treat as a new artifact if bits/config changed; pin dependencies and investigate mismatch. Never reuse the old artifact's PASS to allow deploying the new artifact.

### 18.3. Rebuild leaves artifact unchanged, yet CI mints a new version every retry

**Symptom:** Broker holds dozens of application versions pointing to the same artifact digest and pact content.

**Decision:** confirm whether version policy is run-based or artifact-based. If artifact-based, reuse the version bound to D1 on retries/promotions; if run-based, accept multiple app identities and keep mappings intact without assuming versions are equivalent merely because run numbers incremented.

### 18.4. Provider verification PASSES locally yet Broker blocks deployment

**Symptom:** provider tests pass; `can-i-deploy` reports missing/unknown verification.

**Check:** were results published, was the provider app version accurate, were pact selectors/branches and target environment accurate, and are `record-deployment` entries present? Never tweak contract matchers to work around metadata bugs.

### 18.5. Same image digest yet production behaves differently from staging

**Symptom:** identical artifact, yet production lacks a header due to different filter config or feature flags.

**Decision:** inspect runtime configuration and per-environment smoke/integration tests. Right identity does not guarantee identical behavior across deployments with differing configurations.

### 18.6. Two CI jobs publish different pacts under the same consumer version

**Symptom:** jobs on two branches both use `APP_VERSION=main` or `APP_VERSION=1.0-SNAPSHOT` with differing source/pacts.

**Decision:** use unique immutable application versions with branch as separate metadata; control concurrency/publish ordering. Never treat whichever job finished last as "latest" of a reused version.

### 18.7. Provider rebuilds same source while consumer keeps old pact

**Symptom:** producer/provider gets a new build version even though consumers did not change.

**Decision:** verify the new provider build against the pacts of **consumers needing support**. Unchanged old pacts do not exempt new providers from compatibility checks.

### 18.8. Rollback to old image yet recording a new version

**Symptom:** production runs artifact D1 of `V1` again, while the pipeline records `V3` from the rollback CI run.

**Decision:** call `record-deployment` with the **exact version of D1**. A rollback CI run is a deployment attempt, not the identity of the running binary.

### 18.9. Pact content differs due to metadata rather than interactions

**Symptom:** tool upgrade changes Pact JSON metadata while provider still satisfies the same rules.

**Decision:** inspect matching rules/specification and effects rather than plain text diffs. Representation changes do not necessarily break the API, yet valid verification evidence is still required for the generated contract per chosen workflow.

### 18.10. Pending pact keeps build green despite verification fail

**Symptom:** CI job passes due to pending contract policy; team assumes the new provider already satisfies the pact.

**Decision:** separate "build pipeline allowed to continue" from "verification result PASS." `can-i-deploy` must still check real compatibility with versions intended for deployment.

## 19. Scenario exercise: six builds of the same commit

`checkout-service` and `pricing-service` use Pact Broker. Six events occur:

| Event | Git SHA | Binary digest | Pact content | Context |
|---|---|---|---|---|
| E1 | `abc999` | D1 | A | Initial build and publish |
| E2 | `abc999` | D1 | A | Publish retry after timeout |
| E3 | `abc999` | D1 | A | Promote from staging to production |
| E4 | `abc999` | D2 | A | Rebuild due to newer base image |
| E5 | `abc999` | D2 | B | Rerun Pact test with `Instant.now()` in example |
| E6 | `def000` | D3 | A | Logging refactor, no HTTP change |

Provider `pricing-service` currently has:

```text
pricing@p10 -> verify Pact A PASS
pricing@p11 -> verify Pact A PASS
pricing@p11 -> verify Pact B not yet run
pricing@p12 -> no verification evidence
```

Suppose production currently runs `pricing@p11`, while `pricing@p12` is queued for deployment.

### Questions

1. Under an artifact-identity version policy, do E1/E2/E3 require three consumer app versions? Why?
2. Should E4 use D1's application version or a new version?
3. Does E5 necessarily represent a new consumer requirement? What must be checked first?
4. Can E6 legitimately produce pact content A despite a new source SHA?
5. Can `p12 PASS A` be marked automatically from `p11 PASS A`?
6. If E4 is not yet deployed, does the Broker need to know whether it is compatible with `p11` before permitting E4 to deploy?
7. If redeploying D1 in production after an incident, which version is passed to `record-deployment`?
8. If Pact B differs only in a timestamp example while matchers stay identical, should a new contract version be invented to reflect "new time"?
9. If D2 differs as an artifact solely due to a build timestamp file, under what conditions could reusing the old version be acceptable?
10. If the same source SHA produces different behavior when built with `prod` vs `test` profiles, how should identity/config verification be designed?
11. If provider `p12` PASSES A while production has another consumer with Pact C, is verifying A enough to deploy `p12`?
12. If Pact Broker lacks deployment records, why can `can-i-deploy --to-environment production` not reach a complete conclusion?

### Solution guide

- **E1/E2/E3:** same artifact D1 and pact A; **one application version V1** can be kept, since E2 is only a retry and E3 is a promote/redeploy. Record CI/deployment events separately.
- **E4:** D2 differs from D1; under an artifact-based policy, issue version **V2** linked to digest D2.
- **E5:** pact B likely stems from `Instant.now()` causing non-deterministic content; fix the example/matcher rather than assuming consumer needs changed.
- **E6:** new source, artifact D3, application version **V3**, yet pact content A remains completely valid if HTTP interactions did not change.
- **Provider `p12`:** a new provider application version requires its own verification evidence against supported pacts; never borrow `p11`'s PASS manually.
- **Rollback D1:** record deployed app version **V1**, without minting a new rollback version for the same binary.
- **Question 9:** reusing identity is only defensible if policy demonstrably treats both artifacts as equivalent (e.g., proven runtime equivalence with provenance, needing no byte-level distinction) without ambiguous mapping; under a digest-based policy, **D1/D2 must be separated**.
- **Other consumers:** every pacticipant/version present in the target environment must be evaluated, not just checkout.

### Extension exercise: design a team policy

Draft a concise policy for `checkout-service`:

```text
Application version convention:
  <full-git-sha>-b<unique-build-id>

Immutable artifact:
  docker image digest and JAR checksum stored in CI metadata

Retry:
  publishing/verifying same artifact -> reuse app version
  rebuilding new artifact          -> assign new app version

Pact generation:
  examples deterministic
  content diff reviewed for semantic impact

Deployment:
  build once, promote exact digest
  can-i-deploy checked for target environment
  record-deployment uses actual deployed app version
```

This is an **example policy**, not a mandatory Pact Broker format requirement. Teams can choose commit SHA or digest as version if immutability is guaranteed by matching mechanisms.

## 20. Checklist before rebuilding and publishing Pacts

- [ ] Know whether application version identifies a source revision, build run, or artifact.
- [ ] Never attach two non-equivalent artifacts under the same version.
- [ ] Store Git SHA, build ID, artifact digest, and CI provenance.
- [ ] Distinguish whether a rerun is a **test/publish retry** or a **rebuild creating a new artifact**.
- [ ] If using commit SHA as version, enforce build reproducibility/identity safeguards.
- [ ] If rebuilds produce differing artifacts, version policy handles them clearly and consistently.
- [ ] Branches, tags, and environments are never used instead of immutable application versions.
- [ ] Pact examples/matching rules are deterministic, avoiding gratuitous random values or current timestamps.
- [ ] Consumer Pact tests use the production client adapter and generate complete interactions.
- [ ] Inspect pact content diffs rather than relying on file size or version numbers.
- [ ] Never publish differing pact content under the same app version without resolving the cause.
- [ ] Pact publish binds accurate consumer application version and branch.
- [ ] Provider verification runs against the exact provider artifact/build/version.
- [ ] Provider states, databases, test doubles, and Spring profiles are controlled.
- [ ] Verification results publish and trace back to the exact provider version.
- [ ] Never copy PASS from an old provider version to a new version.
- [ ] Account for all consumer versions needing support, not just latest on `main`.
- [ ] `can-i-deploy` uses target environment and valid deployment metadata.
- [ ] Promote/rollback preserves the application version of the actually deployed artifact.
- [ ] Call `record-deployment` only after confirmed deployment success.
- [ ] If using Spring Cloud Contract stubs, pin artifact versions and avoid floating `SNAPSHOT`s.
- [ ] Unexpected differences on reruns are investigated before concluding compatibility.

**When rebuilding the same source code, what determines the version is not Git SHA alone or how many times "Run pipeline" was clicked, but your immutable artifact identity policy and traceability.** A retry on the same artifact can keep its version; a rebuild yielding a different artifact must be distinguished; and pact content can stay identical or change independently of both. Clearly separating **source**, **artifact**, **application version**, **pact content**, **verification result**, and **deployment** makes Pact Broker reliable compatibility evidence in Java/Spring CI/CD workflows.
