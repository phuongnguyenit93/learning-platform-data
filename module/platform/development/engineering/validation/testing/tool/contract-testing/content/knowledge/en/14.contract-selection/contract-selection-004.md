# Verifying feature branches without masking main-branch compatibility

In *contract testing* with Pact, teams often develop consumers and providers on **feature branches** to test an API change before merging. The Pact Broker can help the two corresponding branches discover each other's contracts, yet a major risk emerges when the pipeline verifies only **the feature-branch Pact**: the new provider may satisfy the new interface while accidentally breaking consumers still relying on the **main branch** contract or running in production.

Therefore, a PASS on a feature branch verification must be understood within its true scope. It can prove **the provider version on the feature branch matches the expectations of the consumer version on the feature branch**; it **does not automatically prove backward compatibility** with consumer versions on main or in deployed environments.

This lesson belongs to the **Contract Selection** chapter in the Pact, Pact Broker, and Spring Cloud Contract practice track with Java/Spring. The focus is on designing *consumer version selectors* that support parallel development **without masking main-branch compatibility**, spotting missing evidence, and placing compatibility gates properly in CI/CD.

## 1. Running scenario: renaming a response field

Suppose the ordering platform has:

- `order-service`: consumer calling the stock API before confirming orders.
- `inventory-service`: provider exposing `GET /api/stock/{sku}`.

The consumer running on main and production expects:

```http
GET /api/stock/SKU-42 HTTP/1.1
Accept: application/json
```

```json
{
  "sku": "SKU-42",
  "availableQuantity": 5
}
```

The development team wants to rename the field to `remainingQuantity`. On `order-service`'s `feature/stock-v2` branch, the consumer already uses:

```json
{
  "sku": "SKU-42",
  "remainingQuantity": 5
}
```

At the same time, `inventory-service`'s `feature/stock-v2` branch updates the DTO to return only:

```java
// Change that risks breaking older consumers.
record StockResponse(String sku, int remainingQuantity) {}
```

If the provider feature branch verifies only the consumer feature branch's new Pact, tests may PASS. Yet `order-service` on main/production still reads `availableQuantity` and can fail once the provider changes its response.

A more compatible transition is for the provider to temporarily return both fields:

```json
{
  "sku": "SKU-42",
  "availableQuantity": 5,
  "remainingQuantity": 5
}
```

Once both old and new consumers are verified, teams can deploy in a safe order and later plan to remove the old field once versions depending on it reach end of support.

**The core problem is not “making the feature Pact green,” but “making the feature Pact green while still respecting all remaining relevant contracts.”**

## 2. Branch, participant version, and environment: three distinct layers of information

In the Pact Broker, distinguish:

| Concept | Example | What it tells you |
|---|---|---|
| Consumer participant | `order-service` | Service publishing the contract |
| Consumer version | `o-main-4f13` | Specific build/commit that generated the Pact |
| Consumer branch | `main` or `feature/stock-v2` | Development line of the consumer version |
| Provider participant | `inventory-service` | Service being verified |
| Provider version | `i-feature-b72a` | Specific build/commit running verification |
| Provider branch | `feature/stock-v2` | Development line of the provider build |
| Environment | `staging`, `production` | Where participant versions are recorded as deployed/released |
| Verification result | PASS or FAIL per Pact content and provider version | Evidence that an implementation satisfies a specific contract |

**Branch is not version.** `main` has many commits over time. A PASS result for `inventory-service i-main-a100` does not automatically apply to `i-feature-b72a`, even if both builds ran through the same CI system.

**Nor is branch environment.** The latest consumer version on `main` may not be deployed to production yet; the version running in production may be older. To protect real users, the provider must check contracts of **still-active consumer versions**, not just the latest on main.

### What does matching branch names mean?

For example, both repositories have a `feature/stock-v2` branch. A *matching branch* selector lets a provider build on this branch locate Pacts of consumer versions recorded under the corresponding branch name, depending on Pact Broker/JVM configuration.

However, sharing a branch name is only a **coordination convention**. It does not guarantee teams aligned release schedules, does not pull in main Pacts unless configured separately, and does not prove the version running in production is supported.

## 3. How can selecting only matching branch create “false confidence”?

Consider this illustrative compatibility matrix:

| Provider under verification | Selected consumer Pact | Result | True conclusion |
|---|---|---|---|
| `i-main-a100` | `o-main-4f13` needs `availableQuantity` | PASS | Current provider main satisfies consumer main Pact |
| `i-feature-b72a` | `o-feature-e205` needs `remainingQuantity` | PASS | Provider feature satisfies consumer feature |
| `i-feature-b72a` | `o-main-4f13` needs `availableQuantity` | **FAIL** | Feature provider broke consumer main expectations |
| `i-feature-b72a` | `o-prod-901c` also needs `availableQuantity` | **FAIL** | Unsafe to replace provider serving production consumer |

If the pipeline runs **only the second row**, the green log is genuine yet answers only part of the question. Information about the two FAIL rows is **masked by the contract selection itself**, not because the Pact matcher is inaccurate.

```mermaid
flowchart TD
    PF[Provider feature build] --> S{Which Pacts to select?}
    S -->|Matching branch only| F[Consumer feature Pact]
    F --> FP[Feature PASS]
    FP --> R[Misconception: compatible with all consumers]
    S -->|Matching + main + deployed/released| A[Feature Pact + baseline contracts]
    A --> V[Verify each expectation]
    V --> OK[Feature capability proven]
    V --> BC[Backward compatibility checked]
```

Keep in mind that **no matcher can automatically compensate for failing to load a required contract**. If the consumer main Pact is not selected, the verifier cannot detect a removed response field that consumer main still needs.

## 4. Three contract groups to consider for a provider feature branch

A common strategy combines selector groups with **distinct purposes**:

| Group | Pact source | Goal |
|---|---|---|
| **Matching feature branch** | Consumer versions on the branch matching provider's branch | Fast feedback for a jointly developed change |
| **Main branch** | Consumer versions matching each consumer's main branch | Verify feature provider does not break merged expectations |
| **Deployed/released** | Consumer versions recorded by Broker as deployed/released | Protect consumers still actively operating |

All three groups may overlap in Pact content or versions. Overlap does not always generate extra independent interactions; inspect **consumer version identities and covered contract contents**, rather than merely counting Pact files.

### 4.1. Matching branch — checking coordinated changes in progress

If `order-service` and `inventory-service` both build changes on `feature/stock-v2`, fetching Pacts by matching branch gives the provider new expectations without merging the consumer into main.

Benefit: early detection of mismatched field names, statuses, data types, and response formats on the feature branch.

Limitation: if the pipeline selects only this branch, consumers not participating in the change can be missed.

### 4.2. Main branch — protecting canonical merged contracts

Consumer Pacts on main reflect expectations the consumer team treats as its main development path. A provider feature branch should continue verifying these Pacts when aiming for a compatible change.

However, main **does not mean production**. A new consumer on main may not be deployed yet; conversely, a consumer in production may come from an older commit. Thus, the third group is essential.

### 4.3. Deployed/released — protecting active users

Selectors for deployed/released versions bring still-active consumers into verification scope. In systems with slow-releasing clients or multiple coexisting versions, this is an especially important safeguard.

The reliability of this group depends on pipelines **recording actual deployments/releases** to the Broker. If environment metadata is wrong or stale, Pact selection can also be wrong.

### 4.4. Selecting main and deployed/released does not replace breaking-change analysis

A provider intentionally introducing `/v2` alongside `/v1` can protect both. To remove `/v1`, the team needs a consumer upgrade plan, evidence that versions depending on the old API are no longer active, and a controlled release decision.

Never “fix” a FAILing test by deleting the old Pact from the selector set while old consumers remain supported.

## 5. Describe the Pact selection policy before writing configuration

Define the policy in an inspectable way:

```yaml
# PSEUDOCODE — expresses intent, NOT a directly runnable Pact JVM config.
provider: inventory-service
provider_branch: feature/stock-v2

consumer_version_selectors:
  - matching_branch: true
  - main_branch: true
  - deployed_or_released: true

verification_policy:
  require_expected_consumers: [order-service, catalog-service]
  inspect_each_interaction_result: true
  publish_with_immutable_provider_version: true
```

Reasoning:

1. **Matching**: check whether the new API matches what the consumer feature expects.
2. **Main**: maintain compatibility with the developed and merged interface.
3. **Deployed/released**: maintain compatibility with operating consumers.
4. **Expected consumers**: avoid false greens when selectors fetch 0 Pacts or miss an entire consumer.
5. **Immutable provider version**: ensure PASS/FAIL results are tied to a specific artifact.

`matching_branch`, `main_branch`, and `deployed_or_released` in the example are descriptive snake_case names for readability; **do not copy this block verbatim into an annotation**. Exact syntax, `@VersionSelector` attributes, Pact Broker selectors, and branch passing depend on the project's Pact JVM/Pact Broker versions.

Actual configuration may live in Java annotations, system properties, or test runner/CI settings. What matters is that **test logs or reports prove the selectors actually fetched the contracts required by policy**.

## 6. Putting @PactBroker and JUnit 5 into provider feature verification

A Spring Boot provider example can use Pact JVM with JUnit 5 and a real HTTP server:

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
class InventoryProviderBranchVerificationTest {

    @LocalServerPort
    int port;

    @BeforeEach
    void setTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("SKU-42 has available stock")
    void stockAvailable() {
        // Prepare fixture via application helper/repository.
        // Ensure data is committed before the HTTP request is sent.
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifySelectedInteraction(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

This is a **test class skeleton**; running it requires the Pact JUnit 5 dependency, Broker URL/token configuration, selectors, provider state fixtures, and a real Spring Boot application. The snippet intentionally **does not assume** a single selector API format across every Pact JVM version.

### Each component has its own responsibility

- `@Provider("inventory-service")` identifies the provider participant name, not the branch name.
- `@PactBroker` specifies the contract source; selectors govern which **consumer versions are downloaded**.
- `@SpringBootTest(RANDOM_PORT)` boots the Java/Spring provider over real HTTP.
- `@LocalServerPort` and `HttpTestTarget` define the HTTP target for the Pact verifier.
- `@State` places the provider into the interaction's precondition; fixtures must be isolated.
- `@TestTemplate` with `PactVerificationInvocationContextProvider` generates verification invocations.
- `PactVerificationContext.verifyInteraction()` sends the Pact request and compares the actual response.

A well-annotated test class that **produces zero invocations** has not proven compatibility. You must observe which Pacts/consumer versions were loaded and which interactions actually executed.

## 7. How is the branch name passed to the Broker?

Matching branch relies on **branch metadata of the participant version**, not on Git branch names automatically scanned from repositories by the Broker.

Example:

```text
Consumer CI:
  participant = order-service
  version = o-feature-e205
  branch = feature/stock-v2
  publish Pact = PASS

Provider CI:
  participant = inventory-service
  version = i-feature-b72a
  branch = feature/stock-v2
  verify selected Pacts
  publish verification results
```

Names like `o-feature-e205` and `i-feature-b72a` illustrate **distinct versions**. Identical branch names merely help selectors link development lines when policy permits.

### Conditions to check

1. Consumer CI **publishes the Pact** and attaches branch metadata to the exact consumer version.
2. Provider CI identifies the exact branch being built and passes the metadata/configuration required for the matcher to select the matching branch.
3. If repositories do not share identical branch names, matching branch may miss the new Pact; actively select the corresponding version/branch or standardize naming conventions.
4. If the consumer feature branch has not published a Pact yet, the provider cannot select a contract that does not exist.
5. Once the feature branch merges, the new consumer build on main must publish its Pact/main metadata appropriately; do not “reuse” an old version's verification result as if it applied to the new build.

**Never assign `branch=production` to represent deployment.** Production is an environment. Which version is actually running there must be recorded via deployment/release records.

## 8. Two verification gates model: feature and baseline

An easily observable approach is splitting verification into two **evidence groups** in provider CI, whether inside one job or separate jobs.

### Gate A — Feature interoperability

Goal: provider feature branch satisfies the Pact just published by the consumer feature branch.

Example: `i-feature-b72a` satisfies `o-feature-e205` with `remainingQuantity`.

If it fails, both teams adjust consumer expectations, provider implementation, matchers, or provider state. This provides fast feedback for the feature branch.

### Gate B — Do not break the baseline

Goal: that same `i-feature-b72a` version must satisfy consumer main Pacts **and relevant deployed/released consumer versions**.

Example: `i-feature-b72a` continues returning `availableQuantity` for `o-main-4f13` and `o-prod-901c`.

If it fails, the feature is not yet safe to merge/deploy in place of the provider still used by older consumers. Backward compatibility or a coordinated upgrade plan is needed.

### Why separate the naming and reporting of both gates?

If all interactions are lumped under a single line “Pact tests passed,” readers cannot tell whether PASS applies to **feature** or **baseline**. If some Pacts are pending/WIP, the test runner may exit cleanly even while new interactions are unsupported by the provider.

Reports should clearly show **consumer versions per group**, interaction counts, actual results, and the distinction between “PASS” and “pending mismatch allowed for feedback without breaking the build.”

```mermaid
flowchart LR
    P[Provider feature build] --> A[Feature Pact verification]
    P --> B[Baseline Pact verification]
    A --> AF{Feature interaction PASS?}
    B --> BF{Main + deployed/released PASS?}
    AF -->|Yes| N[Coordinated branch works]
    BF -->|Yes| C[Does not break checked baseline contracts]
    AF -->|No| FA[Adjust coordinated change]
    BF -->|No| FB[Keep old API or coordinate upgrade]
    N --> M[Evaluate merge]
    C --> M
```

If only one gate is green, you cannot conclude both goals have been achieved.

## 9. Pending and WIP Pacts: avoiding misreading green statuses

Teams working independently often need producers/providers notified of new Pacts **before** implementation support lands. Pact Broker and Pact verifier offer **pending pacts** and **WIP pacts** to reduce cases where a feature consumer blocks provider CI.

### What does Pending Pact mean?

A new Pact can be treated as pending for a provider according to Broker mechanisms and configuration. If verification of that new Pact **FAILS**, pending policy may allow the **provider job not to fail overall**, even though the detailed verification result reflects a mismatch.

Points to remember:

- **FAIL is still FAIL for the verified interaction/contract.**
- Pending can affect whether a verification failure blocks the provider build; **it does not turn an incompatible contract into compatible**.
- The consumer feature branch cannot assume a provider version supports its Pact merely because the provider job is green.
- A baseline Pact that was already supported and then broken must not be “hidden” under the same unintended exemption.

### What does WIP Pact mean?

WIP Pacts help surface new contracts into verification for early provider feedback, even when they are not in the primary selector set under the current strategy. WIP selection is governed by configuration and date/version policy.

WIP **does not replace** baseline selectors. Having only WIP without selecting deployed/released can still cause the provider to miss an active older consumer.

### How to read the results table

| Checked Pact | Interaction result | Visible job status | Conclusion |
|---|---|---|---|
| New feature Pact, pending | FAIL | May remain green | Provider does not satisfy feature contract yet |
| New feature Pact | PASS | Green | Feature branch has compatibility evidence for the verified combination |
| Already-supported main Pact | FAIL | Usually fails job per policy | Feature provider caused a regression that must be fixed |
| Production consumer Pact | FAIL | Must not be treated as safe to deploy | Provider broke compatibility with a running consumer |
| Zero interactions due to wrong selector | No real PASS/FAIL | May show green depending on runner | **Missing evidence**, inspect source/selectors |

Inspect individual verification results on the Broker and test logs; **a successful exit code does not mean every Pact PASSED**.

## 10. Example regression error from renaming a field

Suppose the Spring Boot controller originally returns:

```java
record StockResponse(
    String sku,
    int availableQuantity
) {}
```

The feature branch changes it to:

```java
record StockResponse(
    String sku,
    int remainingQuantity
) {}
```

This change pair can be a breaking change because the JSON field used by the main consumer disappeared.

### Verification behavior for each contract

**Feature Pact:** expects `remainingQuantity`. Provider feature returns this field; result PASS.

**Main Pact:** expects `availableQuantity`. Provider feature no longer returns it; result FAIL.

**Deployed/released Pact:** a production consumer also reads `availableQuantity`; result FAIL.

If tests select only the feature Pact, neither FAIL result gets a chance to surface.

### Fix using expand-first, remove-later

Keep both fields during the transition period:

```java
record StockResponse(
    String sku,
    int availableQuantity,
    int remainingQuantity
) {}
```

In a real API, avoid computing the two quantities from different sources; controller/service should derive the same business value. Contracts reflect **JSON consumption compatibility**, while stock quantity accuracy still needs business/integration tests.

When a public API supports additive fields, Pact response matching typically permits extra response fields unused by older consumers, depending on placement and matchers. Never infer from this that removing a required field is also compatible.

### When may the old field be removed?

Only once consumers still reading that field have been upgraded or follow an explicit migration plan, and Broker/deployment records show supported versions no longer depend on the old field. This is a **deployment-lifecycle** change, not something you can infer from a feature-branch Pact PASS.

## 11. Latest main branch can still differ from production

One commonly proposed “regression guard” is selecting `mainBranch = true`. It is helpful, yet insufficient to guarantee production safety.

Suppose:

| Consumer version | Branch | Where it runs | Contract requirement |
|---|---|---|---|
| `o-prod-901c` | `main` when built | Production | `availableQuantity` |
| `o-main-4f13` | `main` | Staging | `availableQuantity`, `warehouseCode` |
| `o-feature-e205` | `feature/stock-v2` | Undeployed | `remainingQuantity` |

A provider feature branch may satisfy the latest main Pact while dropping behavior an older production consumer still relies on. If production records exist and are accurate, the **deployed/released** selector supplies the required versions.

The safeguard is **never equating “main branch” with “versions currently in use.”**

The reverse also matters: sometimes a provider feature checks only the production consumer without checking main Pacts, causing a merge to main to break a newly merged but undeployed consumer. Both contract sources guard against different risks.

## 12. can-i-deploy: deployment compatibility is more than green tests

Once the provider feature branch has been verified and results published under an immutable provider version, the pipeline can run Pact Broker's `can-i-deploy` to evaluate a specific environment.

Example preparing to release `inventory-service i-feature-b72a` to staging:

```bash
pact-broker can-i-deploy \
  --pacticipant inventory-service \
  --version i-feature-b72a \
  --to-environment staging
```

This is a Pact Broker CLI syntax example; configure Broker URL/token accordingly. The command **does not re-run JUnit verification**, but queries evidence already stored by the Broker alongside relevant version/environment records.

### Three outcomes to distinguish

1. **Compatible with evidence:** relevant Pacts/versions have matching verification results in the Matrix; the contract gate can allow proceeding toward deployment.
2. **Incompatible with evidence:** at least one verification result for a required combination shows a breaking change; must be fixed.
3. **Missing evidence:** the provider version has not verified a critical Pact, published results under the wrong version, or the environment lacks reliable records; never infer this as PASS.

`can-i-deploy` evaluates **participant versions and target environment**, not merely whether `feature/stock-v2` is green. If the candidate has not been deployed yet, `can-i-deploy` succeeding does not automatically create a deployment record.

After actual deployment:

```bash
pact-broker record-deployment \
  --pacticipant inventory-service \
  --version i-feature-b72a \
  --environment staging
```

This operation **records the deployment**; it does not deploy the service. In projects using released versions rather than service deployments, `record-release` may fit better.

### Why use the exact same provider version end-to-end?

If provider feature-branch CI verifies commit `i-feature-b72a`, publishes the result as `latest`, and then deploys artifact `i-feature-c331`, the Broker has no solid basis to conclude the actually deployed build was verified.

A good version maps stably to a commit SHA/build artifact ID. Carry the same identity across **build → provider verification → publish result → can-i-deploy → deploy → record deployment**.

## 13. CI/CD example with two control tracks

Jobs for a feature branch can be structured as:

```mermaid
flowchart TD
    C[Commit provider feature] --> UT[Unit + business tests]
    UT --> V1[Verify feature Pact]
    UT --> V2[Verify main + deployed/released Pacts]
    V1 --> A{Feature PASS?}
    V2 --> B{Baseline PASS?}
    A -->|No| F[Coordinate feature fix]
    B -->|No| R[Fix regression / keep backward compatibility]
    A -->|Yes| P[Publish verification results with exact version]
    B -->|Yes| P
    P --> G[can-i-deploy for staging]
    G --> H{Sufficient evidence?}
    H -->|No| M[Check Matrix / missing Pact]
    H -->|Yes| D[Deploy]
    D --> E[Record deployment]
```

The diagram shows ideal conditions to **permit deployment**. In practice, FAIL verifications—including pending ones—should still be published when workflow supports it so teams have visibility. Overall status handling follows the organization's pending/WIP policy.

### Consumer feature CI

- Run consumer contract tests against real client code.
- Generate `order-service`'s Pact for provider `inventory-service`.
- Publish the Pact with an **immutable consumer version** and **branch `feature/stock-v2`**.
- If the consumer feature has not been deployed yet, never fabricate environment records just to make the provider select the Pact.

### Provider feature CI

- Build the provider artifact with an immutable version.
- Configure Broker selectors: matching branch **and** main branch **and** deployed/released.
- Verify each interaction against the provider implementation and reproducible provider states.
- Inspect the selected consumer versions list; alert if expected contracts are missing.
- Publish verification results under the exact provider version/branch.
- Evaluate feature and baseline results separately; never treat a pending failure as compatibility PASS.

### Merge gate

Before merging a provider feature into main, confirm:

- Feature requirements are verified with evidence for the proposed version.
- Baseline contracts were properly selected and no unplanned breaking changes appeared.
- If a breaking change is intentional, the team has an API versioning strategy or phased rollout plan; never simply disable baseline tests.

### Deploy gate

Before deploying a new provider to `staging`/`production`, run `can-i-deploy` for the **specific artifact** and target environment. Results are judged by Matrix data and actual versions in the environment, not by Git branch alone.

## 14. When the consumer feature branch appears before the provider feature

Both teams do not always commit simultaneously. A consumer may publish a new Pact before the provider adds the field.

Example:

1. `order-service` on `feature/stock-v2` publishes a Pact requiring `remainingQuantity`.
2. `inventory-service` on `main` currently returns only `availableQuantity`.
3. Provider CI can test the new Pact as a pending/WIP contract for feedback.
4. Verification against the feature Pact may FAIL (accurately reflecting implementation status).
5. A provider feature branch is created to add `remainingQuantity` while retaining `availableQuantity`.
6. Provider feature verification PASSES the new Pact and still PASSES the baseline.
7. Consumer/provider merge and deploy in order once compatibility gates allow.

A new Pact FAILing mid-development is no reason to delete the contract or force provider main to break old consumers immediately. Pending/WIP **exposes unsupported interactions**, while merge/deploy gates decide **when support becomes mandatory**.

### Warning: matching branch behavior when branch names diverge

If the consumer uses `feature/order-stock` while the provider uses `feat/inventory-v2`, a matching-branch selector based on branch name will not automatically know they represent the same feature. Standardize naming conventions or explicitly configure the desired consumer branch/version selector.

Never “fix” this by faking branch metadata that does not reflect the build source; that breaks traceability later.

## 15. When the provider feature branch appears before the consumer feature

The provider may prepare changes before the consumer publishes a new Pact. In that case, the matching-branch selector may fetch zero feature Pacts.

This is **not necessarily an error** if the feature has no consumer Pact yet, yet you must never infer “feature functionality has been verified.”

One way to handle it:

- Continue verifying main and deployed/released Pacts to safeguard backward compatibility.
- Clearly note **no feature Pact yet**; do not mark the feature contract PASS.
- Once the consumer publishes its Pact, re-run verification against the exact consumer version.
- If the feature must be proven before merging, add a merge gate blocking merge until the expected feature Pact exists and is verified.
- Use supplementary business/integration tests for the feature implementation prior to having a consumer Pact, without replacing subsequent consumer-driven contract evidence.

**No Pacts selected** is a status that must be transparently reported, not evidence of “zero breaking changes.”

## 16. Avoiding missed Pacts across multiple consumers

Sometimes a provider serves more than just the one consumer coordinating a feature:

- `order-service` has a Pact on `feature/stock-v2`.
- `catalog-service` still has only main/production Pacts.
- `report-service` releases infrequently and still uses an older stable schema.

A **matching-branch-only** selector may pick up `order-service`'s Pact while completely omitting `catalog-service` and `report-service`. Feature tests remain green because endpoints needed by the other two consumers were never checked.

Therefore, alongside configuring selectors, maintain an **expected consumers list** or contract inventory policy:

| Consumer | Feature Pact? | Main Pact? | Deployed/released Pact? | Must protect? |
|---|---|---|---|---|
| `order-service` | Yes | Yes | Yes | Yes, both feature and baseline |
| `catalog-service` | No | Yes | Yes | Yes, baseline |
| `report-service` | No | Possibly older | Yes | Yes, still-used version |

This list is not a reason to retain every historical version forever. It helps the team answer: **which versions remain under the support policy and why a Pact was or was not selected**.

If the test runner reports `0` interactions or an unusually low Pact count, inspect selectors and participant metadata instead of just trusting the green job status.

## 17. Avoid confusing latest Pact with Pacts that must be supported

Several contract selection habits cause misconceptions:

| Policy | Misconception it can create |
|---|---|
| `latest` on feature only | Misses main and older production consumers |
| `main` only | Misses new feature Pact needing verification |
| Deployed/released only | Misses new contracts about to be merged |
| Selecting only by self-managed `prod` tag | Tag may not reflect real deployment state |
| Selecting only one consumer | Misses other consumers sharing the provider |
| Reading local Pact files only | Files may be stale or mismatch versions published to Broker |
| Reading only `BUILD SUCCESSFUL` | Misses pending mismatches or 0 interactions |
| Calling `can-i-deploy` without updating deployment records | Broker may evaluate against stale environment versions |

**The best selector set is not necessarily the largest one, but the exact set of consumer versions requiring support.** For feature branches, balancing early feedback with baseline protection is the primary objective.

## 18. Isolating provider state to compare feature and main fairly

If main Pacts and feature Pacts test the same API under different provider states, a fixture error can make results hard to interpret.

Example:

- Main interaction: `"SKU-42 has 5 available units"`.
- Feature interaction: `"SKU-42 supports new stock projection"`.
- Another state: `"SKU-42 is out of stock"`.

Tests can share a test database yet must prepare deterministic data before each interaction, ensuring transactions commit if the verifier sends HTTP calls to the Spring server on another thread. Clearly separate state-preparation errors from contract mismatches.

Useful principles:

1. Name provider states after business preconditions, not Pact filenames or branch names.
2. Prepare independent fixtures so results never depend on interaction order.
3. If running in parallel, isolate data/namespaces or control concurrency.
4. Do not mock the controller/serializer under verification when targeting the real HTTP boundary.
5. Keep unrelated external dependencies behind controlled fakes/test containers.
6. When using transactions on the test thread, do not assume HTTP requests on the server thread see uncommitted data.
7. Document test configuration differences if feature and main are verified in different environments.

In particular, **never tweak provider state to make the main Pact PASS while altering the response away from the old consumer's use case**. State is a precondition to make a request reproducible; it is not a mechanism to bypass an API-breaking change.

## 19. Distinguishing Pact Broker verification from Spring Cloud Contract and other tests

In Java/Spring, Pact Broker manages consumer-driven contracts, participant versions, selectors, and Matrix results. **Spring Cloud Contract** typically uses DSL contracts, generated tests, and versioned stubs; artifact selection and repository mechanics can differ from Pact Broker.

Nevertheless, the underlying lessons apply across integration strategies:

- Feature branches must verify the new interface.
- Backward compatibility checks for older consumers must not be lost.
- Tested artifact versions must be accurately identified.
- Contracts must come from trusted sources and versions.
- Local test results must connect to evidence used for deployment decisions.
- Never let stub/contract tests replace business tests or database/Kafka/gateway integration tests.

**Contract verification is not E2E.** It can detect when a provider removes a field a consumer needs, yet does not prove stock deduction business logic is accurate, Kafka retries work, or production network policies are right.

Hence, alongside Pact provider verification, maintain unit/business tests for stock handling, integration tests for repositories and transactions, Kafka/message contract tests for asynchronous communication, and smoke/E2E tests for critical business journeys.

## 20. Investigation workflow when a feature Pact PASSES yet production remains at risk

Scenario: `inventory-service` feature CI reports green, yet the `order-service` team flags that production will break if the provider renames the field.

Concrete investigation sequence:

1. **Identify build:** Which provider artifact and immutable version ran verification?
2. **Inspect selectors:** Does the job use matching branch, main branch, deployed/released, or just one group?
3. **Inspect loaded Pacts:** Are Pacts for `order-service` main and the production version present?
4. **Inspect interaction counts:** Were interactions relying on `availableQuantity` actually verified?
5. **Inspect actual response:** Does the feature provider still return the old field or did it switch completely to the new field?
6. **Inspect detailed results:** Was a pending/WIP mismatch hidden behind a green build status?
7. **Inspect publishing:** Are verification results tied to the exact provider version and Pact contents?
8. **Inspect Matrix/deployments:** Does the Broker know which consumer version is running in production?
9. **Fix:** Restore/add the old field, introduce API versioning, or coordinate consumer upgrades with an explicit compatibility gate.
10. **Re-run:** Verify feature, main, and deployed/released Pacts, then run `can-i-deploy` for the target environment.

Never “fix” this by dropping main from selectors or loosening response matchers so the consumer's required field becomes optional. Doing so merely disguises missing evidence as “no errors.”

## 21. Practice exercise: designing gates for feature/stock-v2

Given hypothetical Broker data:

| Participant | Version | Branch | Environment | Pact requirement |
|---|---|---|---|---|
| `order-service` | `o-prod-901c` | `main` | Production | `availableQuantity` |
| `order-service` | `o-main-4f13` | `main` | Staging | `availableQuantity` + `warehouseCode` |
| `order-service` | `o-feature-e205` | `feature/stock-v2` | Undeployed | `remainingQuantity` |
| `catalog-service` | `c-main-41d0` | `main` | Production | `availableQuantity` |
| `inventory-service` | `i-feature-b72a` | `feature/stock-v2` | Undeployed | Provider under review |

The new provider returns only `remainingQuantity` and `warehouseCode`, omitting `availableQuantity`.

### Question 1: Is a matching-branch-only PASS enough to merge and deploy?

**No.** It only shows the provider satisfies Pact `o-feature-e205`. Production and main Pacts still require `availableQuantity` and will break if the old field disappears.

### Question 2: Which additional Pact set must be included?

Select main and deployed/released Pacts per support policy, at minimum ensuring `o-prod-901c`, `o-main-4f13`, and `c-main-41d0` are not missed. The actual set may deduplicate identical Pact contents while preserving traceability to relevant versions.

### Question 3: Must the new feature be deleted to preserve backward compatibility?

**Not necessarily.** The provider can return both `availableQuantity` and `remainingQuantity`, or introduce a versioned endpoint, then verify both old and new consumers prior to deployment.

### Question 4: If `o-feature-e205`'s Pact FAILS while pending, keeping provider CI green, may `o-feature-e205` be deployed?

Do not draw that conclusion. Pending only allows parallel development coordination; when the consumer requiring the new feature prepares to deploy, there must be evidence that the target provider version satisfies its Pact.

### Question 5: Once `availableQuantity` is restored and all interactions PASS, what else is required?

Publish results under the exact `i-feature-b72a`, ensure the Broker holds reliable version/environment metadata, run `can-i-deploy` for the intended target environment, and record deployment only after actual rollout succeeds.

## 22. Checklist before merging a provider feature

| Question | Acceptance signal |
|---|---|
| Was a consumer feature Pact published with accurate version/branch? | Broker identifies the Pact on `feature/stock-v2` |
| Did the provider select matching branch? | Feature Pact was loaded and verified |
| Was main branch selected? | Canonical merged contracts remain checked |
| Were deployed/released versions selected? | Still-active consumer versions are not missed |
| Was any consumer completely omitted? | Reconciled against expected consumer/interaction list |
| Was the right provider build verified? | Results tied to an immutable provider version |
| Is any mismatch masked by pending/WIP under a green build? | Detailed PASS/FAIL inspected, not just exit code |
| Are provider states reproducible? | Isolated fixtures, independent of order and production data |
| Did main/production Pacts genuinely PASS? | No unplanned regressions |
| Is evidence in the Broker? | Verification result published successfully for exact Pact and version |
| Does can-i-deploy query the right environment? | Based on participant versions in the target environment |
| Is there a breaking-change rollout plan if needed? | Old API retained/versioned/phased upgrade coordinated |
| Are checks outside contract scope covered? | Appropriate unit, business, integration, message, and smoke/E2E tests |

## 23. Summary

**Feature branch verification** lets consumer and provider teams test new interfaces early together, yet **must never mask compatibility with the main branch and versions currently in use**. The *matching branch* selector answers “do the new features work together yet?”, while *main branch* and *deployed/released* answer “does the change break consumers that must continue to be supported?”

A trustworthy Pact Broker workflow must:

1. Publish Pacts with accurate participant version and branch metadata.
2. Select **feature + main + deployed/released** according to the version support strategy.
3. Run provider verification against the exact artifact proposed for merge/deployment.
4. Read per-Pact results, including pending/WIP mismatches, and avoid false greens caused by zero interactions.
5. Publish verification results tied to an immutable provider version.
6. Evaluate `can-i-deploy` against the target environment, then record actual deployments.

When these steps are followed, feature branches remain a place to iterate freely and get fast feedback, while the main branch and running consumers stay protected from unintended breaking changes.
