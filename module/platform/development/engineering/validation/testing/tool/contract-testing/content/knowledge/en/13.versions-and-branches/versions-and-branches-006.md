# Distinguishing Branch, Tag, and Environment in Pact Broker

In a Java/Spring system using Pact for contract testing, a **PASS** provider verification result does not automatically mean every consumer version works with that provider. To make sound deployment decisions, Pact Broker must know not only **which version** generated or verified a contract, but also which **development stream** that version belongs to and **which environment** it is currently running in.

Three commonly confused concepts are:

- **Branch**: a development branch associated with one or more participant versions, such as `main` or `feature/new-stock-api`.
- **Tag**: a label attached to a **participant version** for classification or convention-based lookup, such as `release-candidate` or the `prod` label in legacy workflows.
- **Environment**: an environment tracked by the Broker with **deployment/release records** reflecting participant versions actually deployed or released there, such as `staging` and `production`.

The same version can appear on `main`, carry one or more tags, and be deployed to multiple environments. Those three pieces of metadata **do not replace each other**.

This lesson belongs to the **Versions and Branches** group in the Java/Spring contract testing track using Pact, Pact Broker, and Spring Cloud Contract. We will use a running scenario to distinguish these concepts, select contracts to verify, catch breaking changes, and configure CI/CD deployment gates.

## 1. Real-world scenario: one provider, multiple consumers

An ordering platform has:

- `order-service` — consumer calling the inventory API before placing an order.
- `catalog-service` — consumer displaying remaining stock counts.
- `inventory-service` — provider serving data from `GET /api/stock/{sku}`.

The `order-service` version running in production requires the response:

```http
GET /api/stock/SKU-42
Accept: application/json
```

```json
{
  "sku": "SKU-42",
  "availableQuantity": 5
}
```

The team developing a new version of `order-service` wants to switch to:

```json
{
  "sku": "SKU-42",
  "remainingQuantity": 5
}
```

If `inventory-service` drops `availableQuantity` immediately upon deployment, the production consumer can fail even though the provider just successfully verified the new consumer's Pact on `main`.

To catch the issue before deployment, the Broker must answer:

1. Which consumers are in use in `production`, and **which versions**?
2. Which consumer version is the latest on `main`?
3. Which Pacts has the provider version about to be deployed verified?
4. Does compatibility evidence exist between the candidate provider version and **the consumer versions in the target environment**?

Branch helps locate expectations from a **development line**. Environment helps locate builds **actually in use**. Tags can aid convention-based lookup, but are not reliable deployment records if managed merely as labels.

## 2. Four concepts to distinguish: version, branch, tag, environment

Before comparing the three concepts, separate **participant version**—the foundation of evidence in Pact Broker.

| Concept | Nature | Example | Question answered |
|---|---|---|---|
| **Participant version** | Identity of a consumer or provider build/release | `order-service@o-8f31a2` | "Which exact build?" |
| **Branch** | Metadata indicating the development branch a version relates to | `main`, `feature/stock-v2` | "Which development stream did this build come from?" |
| **Tag** | Label attached to a participant version | `rc`, `legacy-prod` | "By what convention is this version marked?" |
| **Environment** | Object representing a target environment; tied to deployed/released version records | `staging`, `production` | "Which versions are actually recorded in this environment?" |

**Never name a version simply `latest` or `main`.** A branch name gets reused across hundreds of commits, whereas a version should pinpoint a specific artifact, such as a commit SHA or immutable build ID. A branch holds many versions; a version can appear in multiple environments over time.

### Relationship diagram

```mermaid
flowchart TD
    P[Participant: order-service] --> V1[Version o-101]
    P --> V2[Version o-102]
    P --> V3[Version o-103]
    V1 --> B1[Branch main]
    V2 --> B1
    V3 --> B2[Branch feature/stock-v2]
    V2 --> T[Tag release-candidate]
    V1 --> E1[Deployment: production]
    V2 --> E2[Deployment: staging]
    V3 --> X[Not yet deployed]
```

This diagram is a point-in-time snapshot. When `o-102` deploys to production, the environment record must be updated. A branch does not "move" a version across environments; a tag does not deploy an artifact.

## 3. Branch: development stream and selecting new Pacts

A **Branch in Pact Broker** is metadata attached to participant versions, typically taken from the Git branch name of the build that published a Pact or verification result.

Example commits and versions:

| Git ref building artifact | Participant version | Branch metadata sent to Broker |
|---|---|---|
| Commit `o-101` on `main` | `o-101` | `main` |
| Commit `o-102` on `main` | `o-102` | `main` |
| Commit `o-103` on `feature/stock-v2` | `o-103` | `feature/stock-v2` |

A branch is a **development stream name**, not a single version. With new commits, `main` gets a newer version while older versions' Pacts retain historical value and may still apply to production.

### What is branch used for?

1. **Selecting contracts on the consumer's main branch** during provider verification to detect upcoming API requirements early.
2. **Checking matching branches** while two teams coordinate a breaking change on the same feature branch name.
3. **Tracking independent development** between consumer and provider without requiring lockstep deployment.
4. **Integrating pending/WIP Pacts** so new expectations enter verification early.

For instance, consumer `order-service` on `feature/stock-v2` needs `remainingQuantity`. A provider on the matching branch can verify the feature branch Pact for fast feedback. Yet when preparing to deploy that provider to production, you must still consider **consumer versions running in production**, not just matching branches.

### Distinguishing Pact branch from Git branch

Pact Broker does not automatically read your Git repository to learn branches. The publisher/test runner must **send branch metadata** with the exact participant version. If CI omits the branch or sends the wrong branch name, branch-based selectors may pick the wrong Pact or find none.

After merging a feature into `main`, the new commit/build creates a new participant version that can publish its Pact under branch `main`. Never mistake changing branch metadata for automatically building or releasing a new artifact.

**Git branch is the development origin; Broker branch metadata is published information about a version.** Pipelines must keep both synchronized.

## 4. Tag: a version label, not a deployment record

In Pact Broker, a **tag** is a label applied to a participant version. Tags were historically used to select Pacts by conventions like `master`, `prod`, or `test`, particularly in older workflows before full branch and environment tracking existed.

Example team tagging:

```text
order-service version o-101:
  tags: prod, stable

order-service version o-102:
  tags: staging, release-candidate
```

These tags **only state that a version was labeled**. They do not prove `o-101` is still in production or that `o-102` actually deployed to staging.

### Broker tags are not Git tags

A Git tag like `v1.4.0` is a Git ref pointing to a commit. A Pact Broker tag is metadata on a **participant version** in the Broker. Both may share the same conventional name, yet creating one does not create the other.

For example:

- CI building from Git tag `v1.4.0` can publish participant version `o-102`.
- The pipeline can optionally add Broker tag `v1.4.0` to that version.
- Without publishing the tag to the Broker, creating a Git tag alone **does not inform the Broker of the tag**.
- Even if tagged `prod`, an artifact is not deployed unless deployment actually occurred.

### Limitations of tags for representing environments

| Practice | Risk |
|---|---|
| Tagging `prod` right after build completes | Broker sees the label before the version has even deployed |
| Adding `prod` tag to new versions without cleaning old ones | Multiple versions carry the same tag; querying "latest tagged" may not reflect the live system |
| Inferring production build from `main` or `release` tags | Branches/tags do not record actual deployment events |
| Reusing one tag across staging and production | Impossible to reliably separate per-environment states |
| Tagging provider without tagging right consumer versions | Provider may select the wrong set of contracts to verify |

For new projects using modern Pact Broker capabilities, **prefer branch metadata for development lines and environment records for deployment state**. Tags remain useful for custom conventions or legacy pipeline compatibility, provided their limits are understood.

## 5. Environment: environments and deployment/release events

An **Environment** in Pact Broker represents a target environment where participant versions can be deployed or released, such as `development`, `staging`, and `production`.

What distinguishes an environment from a tag is the system's ability to record **deployment/release events** tied to a specific version:

- **Deployment:** an application/service version actually deployed to an environment.
- **Release:** a version released for use in an applicable context, such as a non-server-deployed component depending on the participant model.
- **Target environment:** information allowing the Broker to evaluate compatibility against relevant participant versions when querying `can-i-deploy`.

### Example environment state

| Environment | Participant | Recorded version |
|---|---|---|
| `staging` | `order-service` | `o-102` |
| `staging` | `inventory-service` | `i-205` |
| `production` | `order-service` | `o-101` |
| `production` | `inventory-service` | `i-203` |
| `production` | `catalog-service` | `c-80` |

Later, the team wants to deploy `inventory-service i-206` to production. The Broker needs to use relevant consumer versions **recorded in production**, rather than defaulting to the latest consumer version on `main`.

### Key lifecycle points

- A successful build **does not create a deployment record**.
- Publishing a Pact/verification **does not create a deployment record**.
- A compatible `can-i-deploy` answer **does not deploy the application**.
- Only after a pipeline genuinely deploys successfully should it **record deployment** with the exact participant version and environment.
- When a version stops running, update state via the corresponding deployment/release mechanism so the Broker does not rely on stale environment data.

In blue–green, canary, or multi-instance scenarios running different versions concurrently, use a deployment recording strategy that accurately reflects coexisting versions. Never assume an environment always holds only one version of each participant.

## 6. Comparing the three concepts across CI/CD actions

| Scenario | Branch | Tag | Environment |
|---|---|---|---|
| Developer pushes new commit to `main` | New version belongs to `main` once published | Not required to change | Does not change automatically |
| Creating Git tag `v2.0.0` | May still belong to `main` or another branch | Broker tag exists only if explicitly published | Does not change automatically |
| Consumer publishes Pact | Can pass consumer version's branch | Can attach tags if needed | Does not mean consumer is deployed |
| Provider verifies Pact and publishes result | Can pass provider version's branch | Can attach tags if policy requires | Does not mean provider is deployed |
| Deploying `i-206` to `staging` | No branch change needed | No tag change needed | Record deployment `inventory-service@i-206` in `staging` |
| Deploying `i-206` to `production` | Code/version of built artifact unchanged | No need to attach `prod` tag as a "proxy" | Record deployment of that version in `production` |
| Asking whether `i-207` can deploy to production | Branch helps pick Pacts to verify beforehand | Tag only helps if policy uses tags | **Production records** select the exact active versions requiring compatibility |

**A version can be verified on branch `main`, tagged `release-candidate`, and running in `staging`, while never having run in `production`.** Those three facts are simultaneously true and non-contradictory.

## 7. How these concepts affect contract selection

Before the verifier checks `inventory-service`, CI must decide **which consumer versions'** Pacts to fetch from the Broker.

Three common selection groups:

1. **Main branch versions**: help the provider proactively detect new expectations on consumers' main branches.
2. **Deployed/released consumer versions**: protect consumer versions actively deployed or released per Broker records.
3. **Matching/feature branch versions**: support coordinated development of unmerged changes.

Tag-based selectors also exist in backward-compatible workflows. However, a self-managed `prod` tag can drift away from actual `production` records.

### Sample Pact selection policy

```yaml
# PSEUDOCODE - illustrates policy, not runnable Pact JVM configuration
provider: inventory-service
consumer_version_selectors:
  - main_branch: true
  - deployed_or_released: true
  - matching_branch: true  # enable only when coordinating changes on a feature branch
```

The reasoning is:

- **Main** for early feedback on new changes.
- **Deployed/released** to avoid breaking consumers still in use.
- **Matching branch** when teams develop features in parallel.
- WIP Pacts can be added to include contracts outside the main selector set, if your Broker/JVM version and pending policy allow.

Field names above are **descriptive pseudocode**, not property names guaranteed to match a specific annotation version. For real configs, use consumer version selectors supported by your project's Pact JVM/Pact Broker version.

### Mistake of "only picking latest main"

Suppose `order-service o-102` is on `main`, while `production` still runs `o-101`. If `o-102` renamed a JSON field while `o-101` has not upgraded:

- Verifying `o-102`'s Pact only proves the provider meets `o-102`'s expectations.
- Dropping the old field breaks `o-101`.
- **Deployed/released** selectors or target-environment checks reveal `o-101`'s requirement.
- When both Pacts are verified, the provider may need to retain both old and new fields during transition.

## 8. Java/Spring Pact provider verification example

In Pact JVM JUnit 5, contracts can be fetched from the Broker via `@PactBroker` while testing the real Spring Boot HTTP implementation.

```java
import au.com.dius.pact.provider.junit5.HttpTestTarget;
import au.com.dius.pact.provider.junit5.PactVerificationContext;
import au.com.dius.pact.provider.junit5.PactVerificationInvocationContextProvider;
import au.com.dius.pact.provider.junitsupport.Provider;
import au.com.dius.pact.provider.junitsupport.State;
import au.com.dius.pact.provider.junitsupport.loader.PactBroker;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.TestTemplate;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

@Provider("inventory-service")
@PactBroker
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class InventoryPactProviderTest {

    @LocalServerPort
    int port;

    @BeforeEach
    void configureTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("SKU-42 has available stock")
    void stockAvailable() {
        // Write fixtures through application helper/repository, ensuring commit
        // before the verifier sends HTTP requests to the server thread.
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyContract(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

This is an **illustrative skeleton**, not a complete test suite: you need Pact JVM/JUnit 5 dependencies, Broker URL/token config, consumer version selectors, fixtures in `@State`, and required Spring components. Real projects must ensure interactions actually load for verification; a `@TestTemplate` executing zero interactions is not compatibility evidence.

Roles of each component:

- `@Provider`: provider participant name **fixed by service identity**.
- `@PactBroker`: contract source to verify; selectors decide **which consumer versions** are fetched.
- `@SpringBootTest(RANDOM_PORT)`, `@LocalServerPort`, and `HttpTestTarget`: real HTTP target verifying the implementation.
- `@State`: prepares preconditions for interactions.
- `@TestTemplate` and `PactVerificationContext.verifyInteraction()`: drives verification runs and performs matching.

**Branch/tag/environment are not three ways to specify an HTTP target**; they are metadata about participant versions in the Broker. The verifier still sends requests to the Spring Boot test server, not business requests to the Broker URL.

### Version configuration in provider CI

Example of Pact JVM system properties commonly used to publish results:

```properties
pact.provider.version=i-206
pact.provider.branch=main
pact.verifier.publishResults=true
```

These values are illustrative. Version `i-206` must map to an **immutable commit/build artifact** under test. Depending on Pact JVM, CI can pass them via Gradle/Maven system properties rather than hardcoding in a file. Broker URL/token and consumer version selectors must be configured separately per plugin/library version.

**Do not use `pact.provider.branch=production` to replace `record-deployment`.** Production is an environment, whereas the branch property must be the actual development line name, such as `main` or `release/2.x`.

## 9. Publishing Pacts and verifications: who owns version/branch?

The consumer/provider workflow has two sides:

```mermaid
flowchart TD
    C[order-service commit o-102 on main] --> CT[Consumer Pact tests]
    CT --> CP[Publish Pact: consumerVersion=o-102, branch=main]
    CP --> B[(Pact Broker)]
    P[inventory-service commit i-206 on main] --> PV[Provider verification]
    B -->|Pacts of selected consumer versions| PV
    PV --> VR[Publish verification result: providerVersion=i-206, branch=main]
    VR --> B
    B --> CD[can-i-deploy i-206 to production]
    CD --> D[Deploy if sufficient evidence exists]
    D --> RD[Record deployment i-206 @ production]
    RD --> B
```

Distinguish:

- **Consumer version and consumer branch** are published when publishing a Pact.
- **Provider version and provider branch** are published when publishing verification results.
- **Environment** is updated when deployment/release actually finishes; it does not arise automatically from `main` or a PASS verification result.

### Why are immutable versions necessary?

Suppose today `inventory-service` builds an artifact from commit `i-206`, and tomorrow a new commit arrives yet CI still publishes results under `"latest"`. The Broker can no longer clearly tell which code owns the PASS; `can-i-deploy` also struggles to tie back to the real artifact.

Use one consistent version identifier across the chain **build → verification → publish result → can-i-deploy → deploy → record deployment**.

If an artifact differs from the previously verified artifact (even on the same branch), generate fresh evidence for the new artifact; never transfer an old version's PASS result to a new version by shifting a tag.

## 10. How does `can-i-deploy` with environments differ from branch selectors?

These two activities often appear back-to-back yet serve **different purposes**.

**Provider verification selectors** answer: "Which consumer versions' Pacts should be fetched and verified?" For example, main branch and deployed/released versions.

**`can-i-deploy` by environment** answers: "Does the candidate provider version have sufficient compatibility evidence with relevant participant versions in the target environment?"

Example after verifying and publishing results for `inventory-service i-206`:

```bash
pact-broker can-i-deploy \
  --pacticipant inventory-service \
  --version i-206 \
  --to-environment production
```

Command illustrates Pact Broker CLI syntax; Broker URL and access credentials come from CLI/CI configuration. It **does not re-run provider verification**; it queries the Matrix and environment metadata.

After actually deploying successfully:

```bash
pact-broker record-deployment \
  --pacticipant inventory-service \
  --version i-206 \
  --environment production
```

This is a **deployment-recording** operation, not a deploy command. If a participant is a released component rather than a deployed service, the workflow can use **record-release** per appropriate semantics and CLI/Broker capabilities.

### Three states to distinguish

| Situation | Meaning | Appropriate action |
|---|---|---|
| Verification PASSES locally without publishing results | Tests ran against selected Pacts; Broker may lack evidence | Publish results under the exact provider version |
| Broker has PASS result but misses production consumer version | Insufficient evidence for target environment | Select additional relevant Pacts and verify, or fix wrong environment data |
| `can-i-deploy` has sufficient compatibility evidence | Basis exists for the version/environment contract gate | Proceed to other gates, deploy, and record deployment when finished |

Also watch **pending/WIP Pacts**: provider CI can stay green even when a new pending Pact still FAILS. The FAIL outcome must be read honestly; a consumer relying on that Pact cannot infer compatibility solely from build status.

## 11. Illustrative timeline: branch does not promote to production

Examine this sequence of events:

| Time | Event | Broker data state |
|---|---|---|
| T1 | `order-service o-101` publishes Pact on `main` | Consumer version and branch `main` exist |
| T2 | `o-101` deploys to production; pipeline records deployment | Environment `production` records `o-101` |
| T3 | `order-service o-102` publishes new Pact on `main` | `main` has new version; **production is still o-101** |
| T4 | `o-102` receives tag `release-candidate` | Tag label exists; **production is still o-101** |
| T5 | `inventory-service i-206` verifies `o-102`'s Pact and PASSES | Evidence exists for the new Pact |
| T6 | `i-206` queries `can-i-deploy` to production | Must check Pact of `o-101` running in production |
| T7 | Provider also verifies `o-101`'s Pact and PASSES | Evidence exists supporting the old consumer |
| T8 | `i-206` deploys to production, deployment recorded | Production environment updates provider version |
| T9 | `o-102` deploys to production, deployment recorded | Production environment updates consumer version |

Critical point at T3: **the latest version on `main` changed, yet production did not automatically change**. Critical point at T4: **tag `release-candidate` appeared, yet still did not create a deployment event**.

At T6, if the system reports "insufficient evidence" rather than "FAIL," it may be because `o-101`'s Pact has not been verified by `i-206`. **Missing evidence does not mean the two versions are definitely incompatible**; verify the right version rather than bypassing the gate.

## 12. Migrating from tag-based workflows to branches and environments

An older Pact Broker setup might use:

```text
Pact consumer versions:
  order-service o-101  tag=prod
  order-service o-102  tag=master

Provider selector:
  latest tag=prod
  latest tag=master
```

This is a *tag-based* convention: `prod` and `master` were used to approximate "running" and "main branch." It can work when pipelines manage tags tightly, yet easily drifts on failed releases, rollbacks, or coexisting versions.

A clearer modern organization:

```text
Branch metadata:
  o-101 on main
  o-102 on main

Environment records:
  production -> o-101
  staging    -> o-102

Provider selectors:
  consumer versions from main branch
  consumer versions deployed or released
```

### Transition steps

1. **Standardize participant versions**: determine each build from commit/artifact, avoiding mutable tags as versions.
2. **Publish branch metadata**: CI passes actual branches when publishing Pacts and verification results.
3. **Define environments in Broker**: e.g., `staging` and `production` matching real operational topology.
4. **Record actual deployments/releases**: when pipelines deploy/rollback/release, update state accordingly; historical data may need review during migration.
5. **Switch selectors intentionally**: select `main` + deployed/released rather than relying entirely on `master`/`prod` tags.
6. **Adjust `can-i-deploy`**: query the actual target environment with the exact candidate participant version.
7. **Keep old tags during transition if needed**: do not immediately delete labels still used by legacy pipelines/tools; avoid treating tag maintenance as long-term environment tracking.

Do not migrate configuration merely by renaming selector `prod` to `production`. **Tags and environments are two different data types**; real deployment records must be created and updated.

## 13. Common configuration mistakes

| Symptom | Likely cause | Remediation |
|---|---|---|
| Provider CI only verifies new Pacts on `main` | Deployed/released consumers not selected | Add policy protecting active consumer versions |
| Production consumer breaks despite green provider CI | Provider dropped field required by old consumer Pact | Inspect Matrix, production versions, and verified Pacts |
| `can-i-deploy` reports missing evidence | Verification not published for exact version or missing environment records | Inspect both verification results and environment data |
| Broker shows `prod` tag on undeployed version | Pipeline tagged before deployment | Switch to `record-deployment` upon successful deploy |
| `main` branch lacks new Pact | CI omitted branch or published wrong version | Sync branch metadata with source CI |
| `master` tag and `main` branch collide/confuse | Old and new pipelines use labels with different semantics | Document policy, migrate selectors cleanly |
| Verification result belongs to version `latest` | Build used reusable non-immutable version | Use commit SHA/build artifact ID |
| App rolled back yet Broker still shows new version | Deployment record not updated after rollback | Record exact live version after rollback |
| Blue–green runs two versions yet only one is recorded | Deployment tracking omits multi-instance coexistence | Configure recording matching rollout topology |
| Pending Pact FAILS while build stays green | Pending/WIP policy active | Read interaction results; never treat exit code as PASS evidence |
| Provider test executes zero interactions | Wrong selector, no Pacts, or extension error | Inspect actual consumer versions/Pact contents loaded |
| Consumer released rather than deployed | Participant does not operate as a hosted service | Record release appropriately; select `deployedOrReleased` when applicable |

### Example: rollback leaves environment data stale

`inventory-service i-206` deployed to production, then hit a non-contract bug and rolled back to `i-203`. If the Broker still records production running `i-206`, `can-i-deploy` for a new consumer may compare against the wrong counterpart.

The rollback process must record the **version actually serving** using the Broker's supported deployment model. This is operational state and cannot be fixed merely by moving a `prod` tag onto a version.

### Example: tags fail to separate impacts across two environments

Suppose the team tags `o-102` as `stable`. That version runs in staging but not yet in production. The `stable` tag does not express that distinction. Environment records clearly show **staging has o-102** while **production still has o-101**.

## 14. Branch, tag, and environment in message Pact communication

The same distinctions hold for Kafka or asynchronous messaging contracts.

For instance, `order-service` emits `order.created`, and `notification-service` is the consumer. If `notification-service` in production uses `n-10` requiring `orderId` in the message while `n-11` on `main` moves to a differently structured envelope:

- Branch `main` can hold `n-11`'s new Pact.
- Tag `rc` can be placed on `n-11`, without proving release.
- Environment `production` still shows `n-10` is active.
- Provider `order-service` must verify the Pact tied to `n-10` before deploying producer changes to production.

In message Pact, provider verification typically **generates messages from real producer code** and compares contents/metadata against the Pact, without necessarily sending HTTP requests to a controller. Branch/tag/environment remain metadata on **participant versions**, independent of whether contracts are HTTP or messaging.

Kafka integration tests continue verifying topics, serializers, headers, retries, DLQs, and offsets; the Broker does not replace that infrastructure evidence.

## 15. Structuring CI/CD so Broker data reflects truth

Responsibilities can be split across three pipelines or stages:

```mermaid
flowchart TD
    C[Consumer build] --> CP[Publish Pact + immutable consumer version + branch]
    CP --> B[(Pact Broker)]
    P[Provider build] --> SEL[Select main + deployed/released Pacts]
    B --> SEL
    SEL --> VER[Verify provider implementation]
    VER --> PUB[Publish result + immutable provider version + branch]
    PUB --> B
    B --> G[can-i-deploy --to-environment staging/production]
    G --> D{Sufficient compatibility evidence?}
    D -->|No| FIX[Verify more or resolve mismatch]
    D -->|Yes| DEPLOY[Deploy verified artifact]
    DEPLOY --> REC[Record actual deployment/release]
    REC --> B
```

**Consumer build:** runs consumer Pact tests and publishes Pacts with accurate participant/version/branch. Never attaches an environment simply because the build passed.

**Provider build:** selects Pacts under policies covering branches and active versions, verifies with Pact JVM against Spring Boot, and publishes results under the tested provider version.

**Deployment pipeline:** queries `can-i-deploy` with exact version/environment; after deployment or rollback, records accurate environment state.

### Metadata quality controls

- Participant identity stays consistent across Pact consumer and provider: `inventory-service` does not auto-match `inventory` if named differently.
- Every version maps clearly to an artifact/commit.
- Branches are published from the built ref, never from an environment name.
- Tags are used only by explicit convention, never assumed to be deployments.
- Environment records update only after real deploy/release events, including rollbacks.
- CI logs record versions, selectors, interaction counts, and publishing results for mismatch traceability.
- Broker secrets come from a secret manager/CI secret, never written into Pacts or source code.

## 16. Deployment decision example using a compatibility matrix

Suppose the Broker records:

| Consumer version | Development line | Environment state | Expectation |
|---|---|---|---|
| `order-service o-101` | `main` | Production | `availableQuantity` |
| `order-service o-102` | `main` | Staging | `remainingQuantity` |
| `catalog-service c-80` | `main` | Production | `availableQuantity` |
| `catalog-service c-82` | `main` | Not yet deployed | `lastUpdated` |

Provider `inventory-service i-206` returns **both `availableQuantity` and `remainingQuantity`**, without `lastUpdated` yet.

Hypothetical verification outcomes:

| Verified combination | Result | Meaning |
|---|---|---|
| `i-206` against `o-101` Pact | PASS | Supports production order consumer |
| `i-206` against `o-102` Pact | PASS | Supports staging order consumer |
| `i-206` against `c-80` Pact | PASS | Supports production catalog consumer |
| `i-206` against `c-82` Pact | FAIL | Does not yet meet new catalog expectation on `main` |

How to read this:

- Because `c-82` is not yet deployed/released, a FAIL on that new Pact should be handled via pending/WIP strategy and release planning; **do not infer every environment is incompatible** just because this Pact FAILED.
- To promote `i-206` to **production**, evaluate compatibility with `o-101`, `c-80`, and any other relevant participant versions in that environment. Those PASS results provide solid evidence.
- To release `c-82`, implement `lastUpdated` and publish fresh verification for a supporting provider version.
- Simply because `o-102` is latest on `main` does not mean `o-101` has vanished from production.

The biggest takeaway is that **deployment decisions are constrained by the set of versions in the target environment**, not by branch or tag independently.

## 17. Checklist for choosing the right concept

| Question | Which concept to use? |
|---|---|
| "Which code build is this specific artifact?" | **Participant version** |
| "Which development branch was this build created from?" | **Branch** |
| "Want to track new changes on a consumer's main branch?" | **Branch selector** |
| "Want to coordinate contracts across matching feature branches?" | **Matching branch selector** |
| "Want to mark a version as a release candidate by convention?" | **Tag** (if your org uses it) |
| "Want to know which version deployed to staging?" | **Environment + deployment record** |
| "Want to know which application version was released to users?" | **Environment + release record** per applicable model |
| "Want to stop a new provider from breaking production consumers?" | **Deployed/released versions + verification evidence** |
| "Want to determine if a specific provider version can deploy?" | **`can-i-deploy` with target environment** |
| "Want to inform the Broker a deployment succeeded?" | **Record deployment**, not adding a `prod` tag |
| "Want to know which provider build a passing test applies to?" | **Provider version** in the verification result |

## 18. Reasoning exercise

Given the following system:

- `order-service o-101` in production, `o-102` in staging, both built from `main`.
- `inventory-service i-203` in production, `i-206` in staging.
- `i-206` carries tag `release-candidate`.
- `o-103` on branch `feature/stock-v2` is not deployed anywhere.
- `o-103` requires a new API with field `remainingQuantity`; `o-101` still needs `availableQuantity`.

**Question 1:** Which `order-service` build is latest on `main` in this hypothetical data?

**Answer:** `o-102`. Yet latest on `main` **does not mean the production build**; production still records `o-101`.

**Question 2:** Does `inventory-service i-206` carrying tag `release-candidate` mean it is in production?

**Answer:** No. The given data only records `i-206` in staging. A tag does not turn into a deployment record by itself.

**Question 3:** Which Pacts must be verified to deploy `i-206` to production?

**Answer:** At minimum, Pacts tied to consumer versions active in production, including `o-101` and any other consumers present. New Pacts on `main`/matching branches can be added for early feedback, without arbitrarily replacing production versions with the latest build.

**Question 4:** If `i-206` only returns `remainingQuantity`, should production switch to `i-206` immediately because `o-103`'s Pact PASSED?

**Answer:** No. `o-101` still requires `availableQuantity` and risks breaking. Maintain backward compatibility or upgrade consumers under an evidenced plan.

**Question 5:** Once `i-206` deploys successfully to production, what must happen in Pact Broker?

**Answer:** Record deployment of `inventory-service i-206` in production, ensuring records reflect actual serving versions. Do not merely add a `prod` tag.

## 19. Summary

You can remember the distinction with three statements:

- **Branch = development stream.** Used to identify and select Pacts of versions on branches like `main` or `feature/stock-v2`.
- **Tag = label on a version.** Useful for version selection conventions, especially in legacy pipelines, yet by itself proves nothing about which environment runs a build.
- **Environment = recorded deployment/release state.** Used alongside participant versions and Matrix verification results to gate deployability.

In Pact Broker, an **immutable participant version is the bridge** connecting these three concepts. A trustworthy Java/Spring pipeline publishes Pacts and verification results with accurate versions/branches, selects Pacts protecting both main branches and active consumer versions, checks `can-i-deploy` per target environment, and records deployments/releases after real events.

When branch, tag, and environment are each used in their proper sense, Pact Broker protects services from breaking changes while letting consumers and providers develop, verify, and deploy independently.
