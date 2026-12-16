# The relationship between pending, WIP, and provider branch

A Java/Spring team using Pact Broker may run into a confusing situation: Inventory Service receives a new Pact from Order Service, **provider verification reports an interaction mismatch**, yet the provider CI job stays green. In another run, a different mismatched Pact turns the build red. At the same time, a contract from a feature branch that the provider **never declared in consumer version selectors** still appears in the verification list.

All three phenomena can be intentional behaviors of **pending pacts**, **WIP pacts**, and **provider branch**. They are not three different names for the same feature:

- **Consumer version selectors** determine which Pacts are explicitly selected.
- **WIP pacts** allow the Broker to include certain new/unsupported Pacts in the verification scope beyond the explicit selection set.
- **Pending status** determines whether an **actual verification failure** of a Pact is allowed not to turn the provider build red while the contract has not yet been accepted.
- **Provider branch** supplies context so the Broker knows whether a Pact has previously been successfully verified on that provider development line.

The goal is not to weaken testing, but to **let consumers publish new requirements early, let providers see them and adapt gradually, while still protecting contracts the provider already supports**. This lesson belongs to the **Contract Selection** chapter, closely following Java/Spring workflows with Pact JVM, Pact Broker, provider states, and CI/CD. Example application names, versions, outcomes, and configurations only illustrate mechanisms; when applying them, match your active Pact Broker, Pact specification, and Pact JVM versions.

## 1. The problem of coordinating independent development

Suppose Order Service calls Inventory Service:

```http
POST /api/reservations HTTP/1.1
Content-Type: application/json

{"sku":"SKU-1407","quantity":2}
```

In the current consumer version, the response expects:

```json
{
  "reservationId": "res-1407",
  "status": "RESERVED"
}
```

Order Service is building an auto-expiration reservation feature, so the new Pact requires an additional `expiresAt` field:

```json
{
  "reservationId": "res-1407",
  "status": "RESERVED",
  "expiresAt": "2026-12-12T11:15:30Z"
}
```

The consumer team wants to publish the Pact early so Inventory Service sees the requirement. However, Inventory Service on `main` has not implemented `expiresAt` yet.

If every new Pact immediately turns provider main CI red, the producer can be blocked by demands it has not had time to implement. If all new Pacts are ignored, the provider gets no signal of change. Pending and WIP solve two distinct sides of this problem.

| Question | Mechanism primarily answering it |
|---|---|
| Which Pacts must the provider verify? | Consumer version selectors |
| Should new Pacts outside selectors be surfaced automatically? | WIP pacts |
| If a Pact unsupported by the provider branch fails, does it turn the build red? | Pending pacts |
| In which development context is “already supported” evaluated? | Provider branch and verification history |
| Can this version be deployed alongside running applications? | Pact Broker compatibility matrix and `can-i-deploy` |

**Key takeaway:** a green provider CI does not mean every attempted Pact PASSED. Pending Pacts may have failed, been reported and published as **FAILED**, yet not affected the provider build's exit status under pending policy.

## 2. Identities and versions must be defined upfront

The Pact Broker records **pacticipants** (applications participating in contracts), such as `OrderService` and `InventoryService`. Each pacticipant has multiple application versions, and versions belong to branches.

```text
Pacticipant: OrderService
  main branch: main
  version O-101, branch main, Pact content P1
  version O-102, branch feature/reservation-expiry, Pact content P2

Pacticipant: InventoryService
  main branch: main
  version I-201, branch main
  version I-202, branch feature/reservation-expiry
```

Distinguish:

| Entity | Example | What does it identify? |
|---|---|---|
| Consumer pacticipant | `OrderService` | Who owns the expectation? |
| Consumer application version | `O-102` | Which specific consumer build published the Pact? |
| Consumer version branch | `feature/reservation-expiry` | Which development line does that consumer version belong to? |
| Pact content | `P2` | Which interactions/matching rules are required? |
| Provider pacticipant | `InventoryService` | Who must satisfy the expectation? |
| Provider application version | `I-201` | Which provider build is under verification? |
| **Provider version branch** | `main` or `feature/reservation-expiry` | In which branch context is Pact support history evaluated? |
| Provider main branch | `main` | Primary development line of the provider pacticipant |
| Deployment environment | `production` | Which application versions are actually running? |

**Consumer's main branch** is used to select certain consumer Pacts. **Provider version branch** is used to give verification/pending history context for the provider. Even if both happen to be named `main`, they remain attributes of **two distinct applications**.

Never use `main`, `latest`, or `production` as an application version. Versions should be immutable commit SHAs/build IDs, while branch and environment are separate metadata.

## 3. Consumer version selectors: the explicitly requested Pact set

A provider usually declares criteria for selecting Pacts to verify, such as:

- Latest from **each consumer pacticipant's main branch**.
- Pacts of consumer versions **currently deployed or released**.
- Pacts on a **matching branch** when provider and consumer jointly develop a feature.
- A specific consumer branch/version when actively pre-checking.

Conceptual representation in JSON:

```json
{
  "consumerVersionSelectors": [
    {"mainBranch": true},
    {"deployedOrReleased": true},
    {"matchingBranch": true}
  ]
}
```

This is a **conceptual model**, not a configuration file guaranteed to drop verbatim into every Pact JVM/JUnit 5 release. Actual property syntax, annotations, or system properties depend on version. The three selectors carry distinct meanings:

| Selector | Target selected | Note |
|---|---|---|
| `mainBranch: true` | Pacts from each **consumer's** declared main branch | Does not mean every consumer uses the string `main` |
| `deployedOrReleased: true` | Contracts of consumer versions still in use | Requires Broker to hold deployment/release data |
| `matchingBranch: true` | Pacts on consumer branch matching provider version branch when present | Must pass accurate provider branch; does not auto-match every feature |

None of these mechanisms generates a provider verification result on its own. Selectors merely **choose input data to run tests**.

### 3.1. Why is selecting only main branch insufficient?

OrderService is running version O-100 in production, while main already has O-101 with a new contract. When InventoryService deploys, it must still serve **active O-100**, even if O-101 is the latest Pact on main. Therefore, many workflows combine main-branch with deployed/released selectors.

Conversely, selecting only deployed versions prevents the provider from seeing new consumer expectations until close to deployment time. Balance forward visibility with protecting the current system.

## 4. What is a Pending Pact?

**Pending** is a status indicating that within the relevant provider branch context, a Pact **does not yet have a history of successful verification under Broker pending criteria**. When pending is enabled in provider verification, a pending Pact **still undergoes real verification**.

If verification **FAILS**:

- The matcher still reports a mismatch.
- The actual provider verification result remains **failure**, and should be published truthfully if configured in the pipeline.
- Under pending policy, that failure may **not turn the provider build red**.
- It **does not** create compatibility evidence usable as PASS in `can-i-deploy`.

If verification **PASSES**:

- The provider version has proven it satisfies that Pact content.
- Publishing the successful result can change how the Broker evaluates pending on subsequent runs in that provider branch context.
- Once a Pact is regarded as supported by the provider branch, a later regression causing that same Pact to fail becomes a **non-pending** failure and blocks the build.

Pending is therefore a **mechanism managing how failures impact the provider build**, not a new matcher, a Pact selection filter, or a promise to support a contract.

### 4.1. Pending is not equivalent to “test skipped”

A pending Pact still must execute so developers know whether the current implementation supports it. The difference lies in **how a failure affects the build outcome**, not skipping calls to the provider.

Example:

```text
Provider branch: main
Pact P2: pending = true

Actual verification of P2: FAILED
  Expected response field: $.expiresAt
  Actual response: missing field

Reported verification outcome: FAILED
Provider CI status: may remain GREEN because P2 is pending
```

This is an illustrative report, not verbatim Pact JVM output. In practice, check settings and published results to distinguish a pending-mitigated failure from a test that never ran.

### 4.2. Pending does not mean “unimportant”

A new pending Pact may be the exact requirement the consumer needs when deploying to production. The fact that provider main CI did not immediately turn red **does not** mean the new consumer can deploy safely. The deployment gate must evaluate compatibility of **specific application versions**.

## 5. Why does pending depend on the provider branch?

Two provider branches can support the same Pact to different extents:

```text
InventoryService/main
  Has not implemented expiresAt yet

InventoryService/feature/reservation-expiry
  Has already implemented expiresAt
```

Suppose Pact P2 requires `expiresAt`:

- On provider branch `main`, P2 has never passed verification: it can be evaluated as pending.
- On provider branch `feature/reservation-expiry`, P2 has already passed verification: P2 may no longer be pending on the feature branch.
- A verification failure after support evidence exists on the feature branch is a regression worth catching, not to be treated as a brand-new requirement.

```mermaid
flowchart TD
    A[Pact content P2] --> B{Provider branch?}
    B -->|main| C[No successful verification on main yet]
    B -->|feature/expiry| D[P2 verified successfully on feature]
    C --> E[P2 can be pending on main]
    D --> F[P2 can be non-pending on feature]
    E --> G[Actual FAIL reported, build may stay green]
    F --> H[Later FAIL is a regression that should fail build]
```

**This is a historical illustration**, not a complete algorithm replacing Broker rules. Pact Broker versions may differ in details of determining pending from content lineage, provider branch, and verification history. What must be preserved is: **the provider version branch must be supplied accurately** if the team expects branch-scoped pending to be meaningful.

### 5.1. Provider version and provider branch are different

Two runs:

```text
InventoryService I-201  branch main
InventoryService I-202  branch main
```

are two different provider versions belonging to the same provider branch. Pending does not mean “every new commit gets to ignore all Pacts as if never supported.” Once required success history exists on main, a new commit breaking that Pact must be caught as a regression.

Conversely:

```text
InventoryService I-203  branch feature/reservation-expiry
```

has a different branch context. Never accidentally publish I-203 with provider branch `main` just to reuse pending states or turn a build green.

## 6. What is a WIP Pact?

**WIP (Work In Progress) pacts** are a Pact selection mechanism allowing the provider verifier to see new, relevant contracts not yet supported on the provider branch, **even when they are not explicitly selected by consumer version selectors**.

Common concept:

```text
Explicit consumer selectors:
  OrderService latest main Pact P1
  ShippingService deployed Pact S1

Consumer feature branch publishes:
  OrderService feature/expiry Pact P2

When WIP selection is enabled:
  Broker may additionally include P2 if P2 qualifies as WIP
  for this provider branch and WIP selection policy
```

Never interpret WIP as “fetch every Pact from every commit, every branch, from all time.” The Broker decides which Pacts **qualify as WIP** using logic over consumer branch/latest content, verification history, provider branch, and configured date threshold. The actual Pact set must be inspected per pipeline.

**WIP primarily affects Pact selection scope.** It is not a “turn all failures into PASS” button. Added WIP Pacts are verified alongside pending so failures on new requirements are recorded without immediately blocking the provider main build.

### 6.1. Relationship to pending

| Concept | Primary role | Question |
|---|---|---|
| **Selectors** | Explicitly select Pacts | Which contracts do we intentionally want to verify? |
| **WIP** | Add new unsupported Pacts outside selectors | Are there new requirements we should see early? |
| **Pending** | Temper impact of verification failures | Should a new failure break the provider build? |
| **Provider branch** | Support history context | On which provider branch are pending/WIP conditions evaluated? |

A Pact **selected by a selector can still be pending** without being WIP. And a Pact **selected because of WIP** still runs full matchers; whether CI fails on a mismatch depends on pending mechanics and configuration.

Never say “WIP is pending.” They solve two different parts of the compatibility problem.

## 7. A combined example distinguishing selected, WIP, pending, and non-pending

Suppose the Broker holds illustrative data:

| Pact | Consumer/source | Selected by explicit selector? | History on InventoryService/main |
|---|---|---|---|
| `P1` | OrderService latest main | Yes | Previously verified successfully |
| `P2` | OrderService latest feature/expiry | No | Never verified successfully |
| `S1` | ShippingService deployed | Yes | Previously verified successfully |
| `S2` | ShippingService feature/label | No | Never verified successfully, possibly outside WIP cutoff |
| `B1` | BillingService latest main | Yes, if relevant to provider | Never verified successfully |

Suppose provider CI enables **pending**, **WIP since a specific policy date**, and all listed Pacts belong to InventoryService.

A possible outcome:

| Pact | Why was it run? | Pending on main? | Actual verify | Possible impact on build |
|---|---|---|---|---|
| `P1` | Main branch selector | No | PASS | Green |
| `P2` | WIP (if eligible) | Yes | FAIL | Reported red at interaction, may not fail build |
| `S1` | Deployed selector | No | PASS | Green |
| `S2` | Not selected, not WIP-eligible | N/A | Not run | No evidence |
| `B1` | Main branch selector | Yes | FAIL | May be mitigated due to pending |

The table is **conditional**, not guaranteed to match every Broker deployment identically. It clarifies three levels:

1. Whether the Pact is **selected or not**.
2. Whether the Pact is flagged **pending or not** on the provider branch.
3. Whether actual verification **PASSES or FAILS**.

Never collapse all three into a single flag “provider compatible=true.”

### 7.1. A Pact can be both WIP and pending

P2 was added by WIP because it lay outside selectors and was not yet supported by the provider branch. When verification fails, pending prevents the failure from forcing the provider main build red immediately. Yet the verification result must still be published as FAIL; when OrderService O-feature prepares to deploy, the Broker must show the running provider does not satisfy P2.

### 7.2. A Pact can be pending without being WIP

B1 was **explicitly** selected via BillingService's latest main branch. If InventoryService/main has no prior successful verification under pending conditions, B1 can be marked pending. It is not necessarily WIP because it was not added outside selectors.

## 8. Evaluation workflow in Broker and verifier

```mermaid
flowchart TD
    A[Provider CI determines provider/version/branch] --> B[Broker processes consumer version selectors]
    B --> C{WIP selection enabled?}
    C -->|Yes| D[Add eligible WIP Pacts]
    C -->|No| E[Explicitly selected Pact set]
    D --> F[Final Pact set]
    E --> F
    F --> G[Broker supplies pending metadata for provider branch context]
    G --> H[Verifier runs each interaction on real provider]
    H --> I{Actual result?}
    I -->|PASS| J[Publish PASS]
    I -->|FAIL| K[Publish FAIL]
    K --> L{Pending enabled and Pact pending?}
    L -->|Yes| M[Failure may not turn provider build red]
    L -->|No| N[Provider build FAILS]
    J --> O[Compatibility matrix updated]
    M --> O
    N --> O
    O --> P[can-i-deploy evaluates target versions]
```

The diagram outlines responsibilities, not internal HTTP calls of a specific Broker version. How the verifier encodes pending metadata and aggregates exit status varies by toolchain.

The key point is that the **actual result is determined before deciding its impact on the build**. If the real provider returns `200` instead of `201`, the matcher must still conclude FAIL, even when the Pact is pending.

## 9. Prerequisites for enabling pending

Before enabling, teams must ensure:

1. Use a Pact Broker/Pact JVM provider verifier that supports pending for your installed version.
2. Pacts are published to the Broker with accurate consumer version/branch links.
3. Provider verification fetches Pacts and required metadata from the Broker, not merely reading a local JSON file with no Broker history.
4. Provider version is identified by an immutable build/commit.
5. **Provider version branch** is accurately supplied to verification when the workflow evaluates by branch.
6. Provider verification results are published so the Broker knows which Pacts are supported.
7. CI clearly displays actual mismatches, pending status, and executed interaction counts.
8. Deployment gates rely on compatibility evidence, not solely the provider job's exit code.

Without prerequisite 6, a Pact may forever appear to lack success evidence and the pending workflow will not advance as expected.

### 9.1. Enabling pending is not disabling assertions

These are two different situations:

```text
A. Pact P2 pending=true
   Provider actual: missing $.expiresAt
   Matcher result: FAIL
   Provider CI status: GREEN under pending policy
   Broker verification: FAIL

B. Test skipped
   Provider not called, $.expiresAt not checked
   Provider CI status: GREEN
   Broker verification: no new result
```

Only A is proper pending behavior. B produces no evidence and must be clearly flagged as “not verified.”

## 10. Declaring provider branch: metadata cannot be inferred from consumer name

In CI, the provider build should supply both:

```text
Provider pacticipant: InventoryService
Provider application version: 5c14e9a... (immutable)
Provider branch: main
```

When running on a feature branch:

```text
Provider pacticipant: InventoryService
Provider application version: 7a2d118... (immutable)
Provider branch: feature/reservation-expiry
```

**Provider branch is not consumer branch.** If the provider pipeline is running `main`, do not pass `feature/reservation-expiry` merely because a new Pact arrived from the consumer feature branch. The branch name must reflect **the provider code being built and verified**.

A sound CI process:

- Derives commit/build identity from source checkout or artifact provenance.
- Derives the real branch from trusted CI context, watching out for detached HEAD, pull request refs, and merge commits.
- Passes version and branch through the Pact JVM provider verification configuration supported by your toolchain.
- Publishes verification results attached to the exact provider version.
- Ensures pacticipant name matches `@Provider("InventoryService")`.

### 10.1. Wrong provider branch can create false confidence

Suppose provider code actually builds from `feature/expiry`, yet the pipeline reports `main`. The Broker could treat a feature PASS as a main-line success, affecting pending classification of other Pacts on main.

Conversely, if main CI reports a different branch name per job name or timestamp on every run, support history fragments, causing Pacts already supported on main to still look new/pending.

Version/branch metadata must be **stable with provenance**, never fabricated from environments or arbitrary labels.

## 11. Illustrating Pact JVM provider verification configuration

In Spring Boot, JUnit Jupiter can run Pact provider verification via a test template:

```java
import au.com.dius.pact.provider.junit5.HttpTestTarget;
import au.com.dius.pact.provider.junit5.PactVerificationContext;
import au.com.dius.pact.provider.junit5.PactVerificationInvocationContextProvider;
import au.com.dius.pact.provider.junitsupport.Provider;
import au.com.dius.pact.provider.junitsupport.State;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.TestTemplate;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

@Provider("InventoryService")
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class InventoryPactProviderTest {

    @LocalServerPort
    int port;

    @BeforeEach
    void setTarget(PactVerificationContext context) {
        if (context != null) {
            context.setTarget(new HttpTestTarget("localhost", port));
        }
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @State("SKU-1407 has at least two units available")
    void available() {
        inventoryTestFixture.replaceAvailable("SKU-1407", 5);
    }
}
```

`inventoryTestFixture` is a project-authored test utility, not a built-in Pact class. The code requires beans/imports and a real provider implementation to run. Pact Broker source and consumer selectors are separated from the class above because exact annotation/overload/system property syntax can differ across Pact JVM versions.

A configuration **illustrating intent**, not for direct copy-paste into any Pact JVM version:

```yaml
pactProviderVerificationConcept:
  provider: InventoryService
  providerVersion: "<immutable-commit-or-build-id>"
  providerVersionBranch: "main"
  pactSource: "Pact Broker"
  consumerVersionSelectors:
    - mainBranch: true
    - deployedOrReleased: true
    - matchingBranch: true
  enablePendingPacts: true
  includeWipPactsSince: "2026-01-01"
  publishVerificationResults: true
```

**Note:** this is an illustrative schema explaining parameters, **not** a valid Spring Boot or Pact JVM configuration file. In real usage, translate this intent into configuration recognized by your Pact JVM/provider plugin version, such as corresponding attributes on `@PactBroker`, `@VersionSelector`, system properties, or Gradle/Maven settings. Never create this YAML file and expect the library to read it automatically.

Principles to preserve regardless of syntax:

- Provider name is the pacticipant name of the application under verification.
- Provider version and branch come from the real build.
- Selectors specify the consumer Pact set to check.
- Pending and WIP are explicitly enabled, with a reviewed date threshold.
- Verification results are published per actual outcome.

## 12. Why does WIP need a time cutoff?

When adopting WIP in a Broker with years of history, automatically pulling every unverified Pact from old branches can create unnecessary test load and CI noise. An option like **include WIP pacts since** lets teams bound the scope by a policy date.

Example:

```text
Provider branch: InventoryService/main
WIP selection enabled
WIP since: 2026-01-01
```

Accurate understanding:

- The cutoff controls the **WIP candidate pool** evaluated by the Broker.
- It **does not** remove older Pacts from explicit selectors like deployed/released.
- It **does not** alter Pact contents or provider verification history.
- It **does not** mean every Pact published after that date automatically becomes WIP.
- Detailed criteria around creation/branch dates and selection behavior vary by Broker version; inspect the actual contract list.

Choose the cutoff based on feature rollout dates and team readiness, never shifting it arbitrarily each day to “keep CI green.” Moving the cutoff forward can make tracked Pacts vanish from WIP scope without anyone addressing them.

### 12.1. WIP does not mean every feature contract must run

A consumer might push hundreds of commits on an experimental branch. The Broker is generally not meant to pull every historical commit into one provider verification run. WIP is designed to bring **currently relevant contents** into scope; teams must inspect the selected Pact list rather than assuming “every feature branch is covered.”

## 13. Pending and WIP across a development timeline

Consider these illustrative milestones:

**T0 — Stable contract:** OrderService main version O-10 publishes Pact P1. InventoryService main I-10 verifies P1 PASS and publishes the result.

**T1 — Consumer develops new requirement:** OrderService feature branch O-11 publishes Pact P2 needing `expiresAt`. P2 is not yet in InventoryService's main-branch/deployed selectors.

**T2 — WIP selection:** InventoryService main CI may receive P2 as WIP if P2 qualifies. P2 FAILS because the provider lacks `expiresAt` yet.

**T3 — Pending policy:** Because P2 has no support history in InventoryService/main context, the failure may avoid turning provider main CI red. Yet the Broker records P2 FAIL for the tested provider build.

**T4 — Provider feature implementation:** InventoryService feature branch I-11 implements `expiresAt`, verifies P2 PASS, and publishes results with provider branch `feature/reservation-expiry`.

**T5 — Regression control:** Within the feature branch context that now supports P2, if a subsequent commit causes P2 to FAIL, it is no longer a “brand-new unsupported” failure on that line of development.

**T6 — Merge and deployment:** Once the implementation merges into main, InventoryService main version I-12 verifies P2 PASS and publishes with exact provider version/branch. OrderService O-11 should deploy only when `can-i-deploy` shows relevant provider versions in the target environment satisfy P2.

```mermaid
sequenceDiagram
    participant OC as OrderService CI
    participant B as Pact Broker
    participant PM as InventoryService/main CI
    participant PF as InventoryService/feature CI
    OC->>B: Publish P2 from consumer feature version
    PM->>B: Select main/deployed plus WIP
    B-->>PM: P1 + P2 if P2 qualifies as WIP
    PM->>PM: P1 PASS, P2 FAIL (pending)
    PM->>B: Publish P1 PASS, P2 FAIL
    PF->>B: Select P2 via matching branch/appropriate selector
    PF->>PF: New implementation satisfies P2
    PF->>B: Publish P2 PASS on feature provider version
    PM->>PM: After merge, re-verify P2 on main
    PM->>B: Publish P2 PASS on main provider version
    OC->>B: can-i-deploy consumer version to target environment
```

**T4 does not automatically equal T6.** A feature provider verifying successfully does not mean the version running in production or on main already contains that implementation. To deploy the consumer safely, evidence tied to the versions actually involved is required.

## 14. Illustrative matrix: pending varies by provider branch

Suppose the same Pact P2 faces two provider branches with different histories:

| Provider branch | New provider version verifying | Prior matching PASS for P2 on branch? | P2 pending (illustrative) |
|---|---|---|---|
| `main` | `I-210` | No | Can be pending |
| `feature/expiry` | `I-211` | Yes | Can be non-pending |
| `hotfix/stock` | `I-212` | No | Can be pending |

In this example, the same **Pact content P2** can carry different pending statuses depending on **provider branch**. Teams must avoid a false assumption: “P2 PASSED on feature, so every provider branch supports it.”

However, how the Broker actually determines pending can also depend on success history, content identity, and version lineages; this table illustrates only the per-branch intuition. Do not compute pending yourself by searching for a version string in Git and applying it across all Pacts. Rely on metadata returned by the Broker to the verifier.

### 14.1. Merging code does not automatically complete metadata

Merging code from `feature/expiry` into `main` does not automatically publish verification results for the new provider version on `main`. You must run the provider verifier on the main build (or an approved verification step) and publish results. Otherwise, the Broker may lack evidence for the version about to be deployed, even though developers know the merge contains the right code.

## 15. Does pending on a provider branch keep main CI green forever?

**No.** A sound strategy protects contracts the provider branch already supports:

```text
Pact P1:
  Previously verified successfully on InventoryService/main.
  New provider main build fails P1.
  => Regression: non-pending failure should break provider CI.

Pact P2:
  Newly published requirement, not yet supported on main.
  New provider main build fails P2.
  => Pending failure may be visible but not break provider CI.

Pact P3:
  New requirement, provider main build passes.
  => Publish success; future regressions should be treated seriously.
```

That is precisely the point of pending: **not locking the provider against every new demand immediately, while never hiding regressions against accepted contracts**. If CI unconditionally ignores every verification failure with `ignoreFailures` or catches all exceptions to exit 0, that is not proper pending Pact usage.

### 15.1. Why must PASS results be published?

The Broker needs reliable verification history to know a Pact has been accepted by a provider branch. If a job PASSES without publishing, the Broker may continue treating the Pact as lacking evidence on future runs and classification will not progress as expected.

Configure provider app version, branch, and publish verification results accurately. Never manually post a PASS result without actually running the verifier.

## 16. When must a verification failure still block CI?

Not every failure should pass through because of pending. Organizations need at least these boundaries:

| Case | Expected handling |
|---|---|
| Pact already supported by provider branch now fails | Block provider build as a regression |
| New, pending Pact with actual mismatch | Publish FAIL; may avoid blocking provider build |
| Cannot download Pacts due to Broker/token/network error | Report infrastructure error, do not call it “pending pass” |
| Zero interactions executed | Explicitly report “not verified”; enforce via CI policy |
| Provider state setup fails | Investigate fixture/permissions, do not silently ignore |
| Wrong provider version/branch metadata | Fix provenance, do not publish dubious results |
| Verifier or Pact specification incompatible | Fix toolchain/config, do not hide behind pending |
| About-to-deploy consumer requires new Pact provider hasn't PASSED | `can-i-deploy` must rely on real evidence, never green provider CI |

Depending on how Pact JVM handles failures at setup, test invocation, or Broker loading levels, CI may need a **separate gate** for non-matcher-mismatch errors. Never rely solely on an aggregated exit code when pending is enabled.

## 17. can-i-deploy is completely different from pending

This is the most crucial operational distinction to master.

**Pending** answers in the provider build context: “Must a failure on a new contract turn this provider job red right now?”

**can-i-deploy** answers in the environment and version context: “Is there sufficient evidence that the application version about to be deployed is compatible with relevant versions already at the target?”

Example:

```text
Consumer: OrderService O-102
Pact: P2 requires expiresAt

Provider: InventoryService I-201, deployed in production
Actual verification of I-201 against P2: FAILED
Pending in provider main job: true
Provider job exit code: 0 under pending policy
```

Conclusion:

- Provider CI can stay green so the InventoryService team can keep progressing.
- Yet **O-102 cannot be treated as compatible with I-201 merely because provider CI is green**.
- The Broker still needs actual verification result P2=FAIL or to flag missing evidence if unpublished.
- `can-i-deploy` evaluates compatibility by Pact contents and application versions, never converting failures into PASS just because of pending.

Illustrative command when using the Pact Broker CLI:

```bash
pact-broker can-i-deploy \
  --pacticipant "OrderService" \
  --version "<immutable-consumer-version>" \
  --to-environment "production"
```

CLI flags, authentication, and configuration must match your installed version. The question targets the consumer version about to enter an environment where InventoryService runs a specific provider version. No `pending=false` flag is needed in the command to “enforce compatibility”; actual verification evidence decides it.

### 17.1. Unverified does not mean code failure, yet is still not PASS

If InventoryService I-201 has not verified P2, the Broker lacks evidence. If it verified and mismatched, there is evidence of incompatibility. Both situations have different causes, yet neither allows inferring O-102 is safe.

Pipelines should report “incompatible,” “unknown/missing evidence,” or the corresponding Broker status explicitly, rather than collapsing everything into “tests passed” simply because the provider job exited 0.

## 18. Relationship to provider main branch and consumer main branch

Two names are easily confused:

```text
OrderService main branch: main
InventoryService main branch: master

OrderService version O-105:
  branch main
  Pact P3

InventoryService version I-225:
  branch feature/expiry
  verifying P3
```

When provider CI uses `mainBranch: true` to select consumer versions, it asks for **OrderService's main branch** (`main` in the example). When computing pending for I-225's verification, the system needs **provider version branch** `feature/expiry`, neither `master` nor consumer's `main`.

Therefore:

- `mainBranch: true` in selectors is a **consumer Pact selection condition**.
- `providerVersionBranch` is the **version branch context of the provider under test**.
- Provider's pacticipant main branch is an **application identity setting**, not a value to pass for every build when a build runs on a feature branch.

An InventoryService provider version running on `feature/expiry` that reports branch `master` can corrupt pending history. An OrderService version on a feature branch is not selected simply because an InventoryService feature branch shares the same name, unless the pipeline enables matching-branch selection or an equivalent selector.

## 19. Analyzing three easily confused cases

### Case A — Pact selected by mainBranch, yet still pending

```text
Selectors: latest consumer main branch
Chosen: P3 from OrderService/main
InventoryService/main has never passed P3
Result: P3 FAIL
```

P3 was selected **explicitly**. It can still be pending because provider main does not support it yet. Thus pending **does not** apply solely to WIP.

### Case B — Pact selected via WIP even though feature branch is not in selectors

```text
Selectors: latest main + deployed versions
OrderService/feature/expiry publishes P4
WIP enabled and P4 qualifies
Chosen: P4 additionally
Result on InventoryService/main: FAIL
```

P4 gets tested early without adding a specific feature branch to selector configuration. It can be pending if qualifying conditions are met. However, P4 has not passed verification yet, so the consumer version requiring P4 still cannot be considered safe-to-deploy.

### Case C — PASSED on feature, fails on main

```text
InventoryService/feature/expiry:
  P4 PASS published

InventoryService/main:
  P4 FAIL
```

Do not infer that PASS on feature means main is compatible. Know which provider version verified it, which branch it belongs to, and which version is deployed or will deploy. If main does not contain the feature code yet, P4 failing on main still reflects reality. The goal is merging/deploying the right main/provider version and verifying/PASSING, not altering metadata to “borrow” feature's success.

## 20. Common configuration pitfalls

| Pitfall | Consequence | Fix |
|---|---|---|
| Equating WIP with pending | Unknown why a Pact was selected | Report selection reason and pending separately |
| Treating pending FAIL as PASS | False confidence at deployment | Publish actual FAIL; can-i-deploy uses matrix |
| Not passing provider version branch | Pending/WIP lacks branch context | Supply actual branch of provider build |
| Every provider CI reports branch `main` | Mixes feature results into main history | Use CI source branch with provenance |
| Using consumer branch as provider branch | Wrong classification | Separate metadata of the two pacticipants |
| Using `mainBranch:true` without declaring consumer main branch | Missing Pacts in selection | Declare main branch for each consumer pacticipant |
| Using WIP with too recent a cutoff | Misses Pacts needing tracking | Review rollout date and WIP list |
| Using an uncontrolled ancient cutoff | Noise from many historical Pacts | Scope by policy and reporting |
| Provider CI skips publishing results | Broker never learns success/failure | Publish per provider version, check outcome |
| Removing a Pact from selectors to stop red builds | Loses evidence for deployed consumer | Use proper selectors, fix real incompatibility |
| Selecting only latest main | Misses older consumer in production | Combine deployed/released selectors |
| Selecting only matching branch | May select zero interactions | Include baseline selectors and check test counts |
| Swallowing all test failures | Hides regressions and setup errors | Let pending handle the right failure category |
| Treating WIP as every feature Pact | Misjudges coverage | Inspect actual Pact set and eligibility criteria |
| Manually publishing PASS for pending Pact | Forged compatibility data | Publish only genuine verifier results |
| Treating green provider main as consumer feature deployable | Deploying without sufficient evidence | Run can-i-deploy by version/environment |

### 20.1. Not all green pipelines are equally trustworthy

There are at least four possibilities:

1. All selected Pacts PASSED.
2. Some pending Pacts FAILED, yet build policy permitted green.
3. Zero Pacts were selected or executed.
4. CI improperly ignored failures/skipped tests.

Only case 1 proves all executed interactions are compatible. Case 2 is an intentional development coordination mechanism that must be displayed transparently; cases 3 and 4 are pipeline quality defects that must be fixed.

## 21. Designing a CI report that does not hide pending/WIP

A helpful summary for the InventoryService team:

```text
Provider pacticipant: InventoryService
Provider app version: I-225
Provider version branch: main

Pact selection:
  P1 - OrderService/main       - explicit selector
  S1 - ShippingService/deploy  - explicit selector
  P2 - OrderService/feature    - WIP selection

Pact verification:
  P1 - PASS  - non-pending
  S1 - PASS  - non-pending
  P2 - FAIL  - pending
       Mismatch: missing response field $.expiresAt

Actual compatibility with P2: NO
Provider build outcome: GREEN under pending policy
Deploy gate for consumer requiring P2: NOT SATISFIED
```

This is an **illustrative** report structure teams can build, not Pact JVM's default format. A good report lets readers see:

- Which Pacts were selected and why.
- Actual provider application version and branch.
- Whether each Pact is pending, and actual verification PASS/FAIL.
- Key mismatches if any.
- Total interactions executed.
- The distinction between provider build outcome and `can-i-deploy`.

Never reduce CI reporting to “success” simply because the test command returned exit code 0.

## 22. Combining Spring Cloud Contract without confusing meanings

Within the same Java/Spring system, teams might use Spring Cloud Contract (SCC) to generate provider tests and stubs from Groovy/YAML DSLs. Those tests can catch contract violations on the provider side and allow consumers to run against stubs.

However:

- **Pending/WIP/provider branch** in this lesson are Pact Broker and Pact provider verification governance semantics, not attributes automatically present in every SCC generated test.
- Successfully downloading an SCC stub does not prove the current provider has an actual PASS verification against a new Pact.
- Pact Broker `can-i-deploy` relies on Pact contents and verification evidence published to the Broker, and does not automatically aggregate SCC results without custom-built integration.
- If a system uses both Pact and SCC, separate contract sources, application versions, build artifacts, and gates to avoid “both tools green” while still missing a vital piece of evidence.

The common ground is the principle: **contracts must reflect consumer needs, providers must verify real implementations, test data must be isolated, and results must be traceable by version**.

## 23. Practice exercise: predicting results before running

Given hypothetical data:

```text
Provider: InventoryService
Branch: main
Version: I-300

Selectors:
  latest consumer main branch
  deployed or released versions

WIP enabled: yes
Pending enabled: yes
WIP since: 2026-01-01

Pacts:
  P1: latest OrderService/main; previously PASS on provider main
  P2: OrderService/feature/expiry; new and WIP-eligible
  S1: deployed ShippingService; previously PASS on provider main
  B1: latest BillingService/main; never PASS on provider main

Actual:
  P1 PASS
  P2 FAIL
  S1 FAIL
  B1 FAIL
```

Analyze on your own:

**Question 1 — Which Pacts are explicitly selected?** P1 and B1 by the main-branch selector; S1 by the deployed/released selector.

**Question 2 — Which Pact can be added by WIP?** P2 if it satisfies the active Broker's WIP criteria and configured date threshold.

**Question 3 — Must P2 FAIL turn the provider build red?** If P2 is evaluated as pending and pending is properly enabled, the failure is recorded yet may avoid turning the build red.

**Question 4 — Should S1 FAIL turn the build red?** Yes; S1 is already supported by provider main by assumption, so this is a non-pending regression.

**Question 5 — Can B1 FAIL be pending despite not being WIP?** Yes. B1 was explicitly selected by the main-branch selector yet has not been supported by provider main.

**Question 6 — What is the final build outcome?** Because non-pending S1 FAILS, the provider build **must fail** under standard mechanics, regardless of P2/B1 being pending.

**Question 7 — If S1 is fixed to PASS, can a consumer requiring P2 deploy?** Do not conclude so. P2 still FAILS, so compatibility for the consumer version requiring P2 is unproven.

**Question 8 — If the provider switches to branch `feature/expiry`, is P2's pending status unchanged?** Do not assume so. The Broker evaluates based on the corresponding provider branch's history; pass the actual branch and inspect the returned pending metadata.

The exercise is complete when you no longer confuse “selected,” “marked pending,” “verifier outcome,” and “safe to deploy.”

## 24. Workflow for handling a failing new Pact without creating bottlenecks

When provider CI encounters a pending/WIP failure:

1. **Confirm the Pact is genuinely new:** check consumer pacticipant, version, branch, and Pact content identity.
2. **Read the interaction/mismatch:** identify the exact missing field, status, header, or message shape.
3. **Check provider state:** verify the mismatch does not stem from a broken test fixture.
4. **Notify consumer owner:** align on requirements, rollout timing, and backward compatibility options.
5. **Implement provider change on appropriate branch:** use a feature branch or additive deployment without breaking old clients.
6. **Verify new Pact on feature:** publish actual results with exact provider version and branch.
7. **Keep main regression tests:** supported Pacts and Pacts of deployed consumers must continue to be verified.
8. **Merge and verify provider main:** do not rely solely on feature success.
9. **Evaluate can-i-deploy:** new consumer deploys only once relevant provider versions have evidence.
10. **Record deployment/release:** update environment metadata so future checks do not miss running versions.

Pending policy makes coordination **more flexible**, not permission to release a contract the provider does not actually satisfy.

## 25. Operational checklist for pending, WIP, and provider branch

- [ ] Consumer/provider pacticipant names are stable and identical across Pact JSON, Broker, and JUnit tests.
- [ ] Consumer versions are published with immutable version, branch, and accurate Pact content.
- [ ] Main branch is declared individually for each consumer pacticipant.
- [ ] Provider version is an immutable build/commit.
- [ ] **Provider version branch** accurately reflects the branch of code under verification.
- [ ] Consumer branch is never used as provider branch.
- [ ] Main/deployed/matching selectors are configured per verification goal.
- [ ] Main-branch selector is clearly understood as distinct from provider version branch.
- [ ] WIP selection is enabled intentionally and bounded by a reviewed date cutoff.
- [ ] Actual WIP Pacts added by Broker are confirmed, not guessed from branch names.
- [ ] Pending is enabled in supporting tooling and actual failures remain reported.
- [ ] Provider verification results are published by provider version/branch.
- [ ] Pending Pact FAIL is never recorded as verification PASS.
- [ ] Previously supported Pact now failing is treated as a regression, not hidden with ignore-failures.
- [ ] CI never stays green on 0 Pacts/0 interactions without an explicit reason.
- [ ] Broker load, auth, state setup, environment, and runtime errors are never mislabeled as pending PASS.
- [ ] Provider verification runs against the real implementation, not just mocks/stubs.
- [ ] Fixture data is isolated, repeatable, and never touches production.
- [ ] CI reports show selection reason, pending flag, actual PASS/FAIL, and provider branch.
- [ ] Feature branch PASS is never inferred as main/production provider PASS.
- [ ] can-i-deploy uses exact pacticipant, app version, and target environment.
- [ ] Deployed/released consumer versions remain checked even when no longer latest on main.
- [ ] Pending/WIP never substitute for security, stateful, broker integration, or business tests.
- [ ] Broker tokens, Pact artifacts, and logs contain no production secrets/PII.
- [ ] Any policy/cutoff/branch change is reviewed since it can alter the checked Pact set.

**Conclusion:** **WIP** answers “should eligible new Pacts be pulled into this verification run?”, **pending** answers “must a failure on an unsupported Pact turn the provider build red?”, and **provider branch** defines the historical context for evaluating Pact support. All three mechanisms must operate alongside consumer version selectors, immutable application versions, and real verification results. A failed pending/WIP Pact remains **incompatible** for the relevant version pair; only a PASS provider verification record and a `can-i-deploy` gate evaluating the right environment make deployment decisions trustworthy.
