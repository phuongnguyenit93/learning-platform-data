# Detecting empty selection sets or omitted active consumers

In **Pact provider verification**, a test is only trustworthy if it **actually receives the Pacts that must be verified**. Configuring `@PactBroker`, running JUnit 5, and seeing the pipeline report `BUILD SUCCESS` is not enough: if the version filter selects **zero Pacts**, or selects **only a subset of active consumers**, a provider can be released without ever checking its most critical contracts.

This issue is especially dangerous in Java/Spring systems where multiple applications consume the same API, across multiple branches, production/staging environments, mobile clients running older versions, and independently operating Pact Broker pipelines. A change breaking `checkout-service` can go undetected if the provider verifier accidentally downloads only `mobile-app`'s Pact. A verification run returning **0 interactions** can also look “green” depending on how the test runner and CI interpret status, even though no new compatibility evidence was produced.

This lesson belongs to the **Contract Selection** chapter in the **ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING** module: practicing Pact, Pact Broker, and Spring Cloud Contract with Java/Spring, data isolation, version management, breaking-change detection, and CI/CD.

**Goal:** Identify empty contract selection sets, detect omission of consumers that genuinely require support, build pre-/post-provider verification guards, distinguish selection errors from compatibility errors, and maintain trustworthy deployment evidence in the Pact Broker.

> **Core principle:** Never conclude “compatible” simply because the **selected** Pacts PASSED. First prove that **the selected Pact set covers the consumer scope needing protection**. `0 Pacts` or `0 interactions` must be handled explicitly; `MISSING` is not `PASS`.

## 1. Scenario: provider CI is green while checkout breaks

Suppose `order-service` serves two applications:

- `checkout-service` calls `GET /orders/{id}` and requires the `totalAmount` field.
- `mobile-app` also calls that API yet uses only `id` and `status`.

In production:

| Application | Active version | Pact consumer → provider |
|---|---|---|
| `checkout-service` | `c101` | checkout → order, requires `totalAmount` |
| `mobile-app` | `m205` | mobile → order, does not require `totalAmount` |
| `order-service` | `p310` | Current provider |

New build `order-service p311` changes the response from:

```json
{
  "id": "ORD-42",
  "status": "PAID",
  "totalAmount": 125000
}
```

to:

```json
{
  "id": "ORD-42",
  "status": "PAID",
  "amount": 125000
}
```

Provider CI selects only `mobile-app m205`'s Pact; verification against mobile **PASSES** because mobile does not use the renamed field. The summary reads “1 Pact, all passed,” yet `checkout-service c101` **was never selected**. If `p311` deploys, checkout can break.

**This is a contract selection scope error, not a matcher error**: checkout's matchers never ran, so they had no chance to catch the breaking change.

### Three distinct states

1. **Selected = 0:** Zero contracts were fetched for provider verification.
2. **Selected > 0 yet missing active consumer:** Some contracts were checked, yet protection coverage is incomplete.
3. **Complete selection yet verification FAIL/MISSING:** Scope was identified properly; address mismatches or missing evidence.

Each state calls for a different investigation path.

## 2. Concepts to define before writing selectors

| Concept | Example | Meaning |
|---|---|---|
| **Pacticipant** | `checkout-service`, `order-service` | Application identity in Pact Broker |
| **Consumer** | `checkout-service` | Side describing interactions needed from provider |
| **Provider** | `order-service` | Side that must satisfy those interactions |
| **Consumer version** | `c101` | Consumer version that published the Pact |
| **Provider version** | `p311` | Provider version actually verified |
| **Pact content** | Body, request, matching rules | Contract content; can overlap across consumer versions |
| **Selector** | Select deployed/released, main branch, specific version | Rules querying Pacts from the Broker |
| **Selected Pact set** | Result downloaded by resolver | Contracts chosen for a verification run |
| **Expected active consumers** | checkout c101, mobile m205 | Applications/versions requiring support in target environment |
| **Verification result** | PASS/FAIL/MISSING | Evidence for a Pact content/provider version pair |
| **Environment** | `production` | Context where versions currently or will coexist |

**A selected Pact is not a verified Pact.** Reading the file/contract is only input. Provider verification must still execute interactions and publish corresponding results.

**A consumer having a Pact in the Broker is not automatically active.** Conversely, an active consumer might **never have published a Pact**—a situation even more dangerous than selecting the wrong existing Pact.

## 3. Data flow from consumer to deploy gate

```mermaid
flowchart TD
    C["Consumer test generates Pact"] --> P["Publish Pact with consumer version"]
    P --> B["Pact Broker"]
    D["Deployment/release records"] --> A["List of consumers needing support"]
    B --> S["Provider selectors"]
    A --> G{"Selection scope sufficient?"}
    S --> G
    G -->|"Empty or incomplete"| X["BLOCK: investigate selector and inventory"]
    G -->|"Sufficient"| V["Provider verification"]
    V --> R{"Interactions ran with results?"}
    R -->|"0 or missing"| Y["BLOCK: investigate wiring/coverage"]
    R -->|"Sufficient"| U["Publish verification with exact provider version"]
    U --> B
    B --> Q["can-i-deploy for target environment"]
```

There are at least **three independent gates**:

- **Selection gate:** Are all relevant Pacts included?
- **Execution gate:** Did the verifier execute real interactions?
- **Deployment gate:** Do consumer/provider version pairs needing to coexist have compatibility evidence?

Looking solely at the exit code of `mvn test` or `gradle test` does not substitute for these three questions.

## 4. An empty set does not mean everything is compatible

Suppose the test report shows:

```text
Provider verification: SUCCESS
Pacts resolved:        0
Interactions executed: 0
Failures:              0
```

There are zero errors because **nothing was tested**. In mathematical logic, “every element of the empty set satisfies the predicate” is vacuously true, yet in **deployment verification** it is no evidence that `order-service` satisfies checkout and mobile contracts.

Distinguish:

- **Zero test failures:** the verifier recorded no mismatches.
- **Verification evidence present:** required tests ran for specific Pacts.
- **Sufficient evidence to deploy:** all version combinations needing support were checked in the target environment.

These three statements are **not equivalent**.

Some runner/plugin versions fail when zero Pacts are found, while others report success or skip tests; therefore CI policies should enforce **explicit assertions** rather than relying solely on default tool behaviors that vary by version.

## 5. When can an empty set be valid?

Do not enforce a rigid rule “every provider must have at least one consumer” without considering context.

Valid examples may include:

- A brand-new service with no consumers yet, currently introducing its API.
- A job running on a feature branch where no matching Pact has been published yet.
- A provider serving only an interface not yet using Pact, while contract verification is enabled upfront in preparation.
- A test environment where no application has been recorded as deployed/released yet.

However, **a valid empty set must be an explicitly confirmed exception**, not the default path of “ignore if zero Pacts.”

Example policy:

```text
IF expected active contract consumers > 0
   AND selected Pact coverage = 0
THEN BLOCK

IF expected active contract consumers = 0
   AND service is explicitly approved as greenfield
THEN allow "no contract to verify"
     but do NOT report "all consumers verified"
ELSE investigate missing inventory/selection
```

Distinguish “genuinely no consumers” from “consumer list lost due to deployment sync error or Broker permission issues.”

## 6. Incomplete selection differs from empty selection: an easier bug to miss

A job loads only mobile's Pact:

```text
expected active:
  checkout-service c101
  mobile-app m205

selected:
  mobile-app m205

verification:
  mobile-app m205 -> PASS
```

Here the **selected set is non-empty**, so a guard like `selectedCount > 0` **will fail to catch the error**.

Compare the **set of consumer/versions requiring support** against the **set actually selected or proven compatible**. If checkout c101 is absent, the job lacks sufficient evidence even though mobile passes.

### An illustrative matrix

| Consumer in production | order p310 (running) | order p311 (candidate) |
|---|---|---|
| checkout c101 | PASS | **NOT SELECTED / UNKNOWN** |
| mobile m205 | PASS | PASS |

The table contains **hypothetical data**, not the exact status every Broker screen displays. `NOT SELECTED` is an observation error **of the run**; `UNKNOWN/MISSING` is a state of **missing evidence** for the queried combination.

You cannot infer “PASS for mobile” as “PASS for checkout.”

## 7. Which sources identify the active consumer set?

The set needing protection must not be built by simply taking “every consumer that ever published a Pact.” An organization may have retired clients, feature branches, and old Pacts retained for audit.

Reasonable reference sources:

1. **Pact Broker deployment records:** versions recorded as deployed in the target environment.
2. **Release records:** distributed apps like libraries, desktop/mobile clients may retain multiple supported versions; release tracking must reflect that policy.
3. **Deployment platforms:** Kubernetes, CD systems, release registries, and inventories tracking actually running artifacts.
4. **Client support policy:** mobile/mobile SDK or partner integrations cannot be upgraded simultaneously; multiple versions may need support.
5. **Runtime observability:** telemetry on active client versions when reliable recording exists.

**Never substitute “latest main” for “active production”**, because the latest consumer main may not be deployed yet. Conversely, an older client may remain active even though code development moved far ahead.

Which source serves as authoritative must be agreed upon by the team. The Pact Broker evaluates accurately only when deployment/release records are kept complete and tagged with accurate versions.

## 8. Defining active requires both version and relationship

Suppose `checkout-service c101` is deployed in production, yet that version **no longer calls** `order-service` because it switched to another provider. A check comparing **every running app** against order's Pacts would report a false missing consumer.

The expected set should describe **contract relationships genuinely needing protection**:

```text
environment: production
provider: order-service
required consumer relations:
  - checkout-service c101 -> order-service
  - mobile-app m205       -> order-service
```

Each entry carries at least:

- Consumer pacticipant name.
- Version/version group requiring support.
- Provider being consumed.
- Evidence source confirming the relationship remains active.
- When needed, corresponding **Pact content identity**.

**Active consumer** differs from **active Pact relationship**. A still-running app that no longer consumes the provider need not remain in that provider's check scope; confirm with evidence rather than arbitrarily deleting it from lists.

## 9. Why is the latest version on a branch usually insufficient?

Suppose:

```text
checkout c101  deployed production, uses totalAmount
checkout c102  latest main, uses amount
checkout f777  feature branch, tests discountAmount
```

If the provider selects checkout's “latest main” Pact, it receives `c102`. Yet production runs `c101`, so a change removing `totalAmount` can slip past.

If the selector chooses “latest overall,” it might receive Pact `f777`, which is not a production consumer needing protection.

**Branch metadata** tells which development line a version belongs to; **deployment/release metadata** tells which versions require compatibility in real environments.

When building selection sets, identify two distinct objectives:

- **Protecting the current environment:** Pacts of relevant deployed/released consumers.
- **Early feedback on changes:** latest Pacts on main or active development branches.

Both are valuable, yet the second must never **replace** the first.

## 10. Understanding selectors: selection rules, not evidence

Pact Broker selectors can express ideas such as:

- Select **currently deployed or released** consumer versions.
- Select latest consumer version on **main branch**.
- Select a **specific branch**.
- Select **matching branch** between consumer/provider in coordinated development.
- Select a **specific version** when coordinating a release.
- Select versions in an **environment** per API/selector supported by tool version.

An illustrative structure commonly seen in APIs supporting consumer version selectors:

```json
[
  {
    "deployedOrReleased": true
  },
  {
    "mainBranch": true
  }
]
```

The configuration above expresses **two Pact groups to evaluate**: versions recorded as deployed/released and the latest Pact on main for each relevant consumer. This is an **example of selector content**, not a standalone runnable Java/Gradle configuration file. Config paths, fields/annotations, and exact behavior depend on Pact Broker, Pact JVM/plugin, and version.

Points to self-check:

1. Does `deployedOrReleased` rely on **genuinely recorded** data?
2. Does `mainBranch` align with the main branch configured for each pacticipant?
3. What union/set-selection semantics does your API use to combine selectors?
4. Is the selector scoped to the right provider pacticipant?
5. Does the returned result include **consumer versions needed for the target environment**?

**Never mechanically copy JSON selectors into `@PactBroker`.** A Pact JVM project must configure selectors via the exact annotations/properties/API supported.

## 11. Misconfiguration patterns that yield an empty selected set

| Scenario | Why might it return 0 Pacts? | How to verify |
|---|---|---|
| Wrong provider name | Pact published for `order-service`, verifier queries `orders-service` | Compare pacticipant name in Pact vs. `@Provider` |
| Wrong Broker URL | Pipeline points to an empty Broker environment | Verify expected endpoint/account |
| Consumer hasn't published Pact | No Pact exists for the queried provider | Check consumer test/publish step |
| Wrong branch selector | Uses `master` while Pact is on `main` | Compare actual main branch and branch metadata |
| Selecting only deployed/released | Deployment or release never recorded | Inspect records and recording steps |
| Filtering by old tag | New Pact versions have branch metadata, not the searched tag | Standardize selectors on active mechanism |
| Wrong environment scope | Production and staging swapped | Confirm environment name/config |
| Missing read permission for resource | Token lacks scope or wrong service account | Separate auth errors from empty sets |
| Pact published under different consumer/provider names | Inconsistent naming conventions | Reconcile pacticipant names against service registry |
| Feature job selects matching branch | No matching consumer branch exists | Add main/active selectors when appropriate |
| Provider renamed | Consumer Pacts still point to old name | Plan pacticipant migration; never rename arbitrarily |
| Resolver/download error swallowed | Integration step turns network error into “no Pacts” | Catch errors and fail when query does not succeed |

**Not every case in the table manifests as “0 Pacts.”** Some configurations/runtimes return 401/403, 404, or throw exceptions. The key is **distinguishing a successful query returning empty** from **an incomplete query**; neither may be interpreted as provider compatibility.

## 12. Inspecting selection info before running verification

A good inspection report must spell out:

```text
Provider under test:
  order-service @ p311

Pact Broker:
  broker instance/environment = expected broker

Selection policy:
  production active consumers
  + main-branch early feedback

Resolved contract coverage:
  checkout-service c101 -> order-service, Pact C-A
  mobile-app m205       -> order-service, Pact C-B
  checkout-service c102 -> order-service, Pact C-C (early feedback)

Unique Pact contents fetched: 3
Consumer relations covered:    3
```

The data above is an **illustrative manifest a pipeline can record**, not default output of Pact Broker CLI or JUnit.

Information to record:

- Candidate provider pacticipant/version.
- Broker endpoint without secrets.
- Active selector policy.
- Names of selected consumers, versions, and Pact content identities when available.
- List of required active relationships.
- List of gaps against expected set.
- Expected and actually executed interaction counts (when supplied by tooling).
- PASS/FAIL/MISSING outcomes and provider version used when publishing.

If logs say only “Pact verification passed” without knowing **who was verified against**, release reviewers cannot judge protection scope.

## 13. Gate 1 — Checking required set before verifying

Model an expected set:

```text
EXPECTED_ACTIVE_RELATIONS = {
  (checkout-service, c101, order-service),
  (mobile-app, m205, order-service)
}
```

Selected set:

```text
SELECTED_RELATIONS = {
  (mobile-app, m205, order-service)
}
```

Evaluating directly on these triples:

```text
MISSING = EXPECTED_ACTIVE_RELATIONS - SELECTED_RELATIONS

MISSING = {
  (checkout-service, c101, order-service)
}
```

Result: **BLOCK** before calling this a properly scoped provider verification run.

However, in a real Pact Broker, **multiple consumer versions can share identical Pact content**, and resolvers can avoid downloading/verifying duplicate content. Thus the set subtraction above is an **expected-relationship model**, not a rigid instruction “must download one separate file per version.”

An accurate guard must examine **which Pact content represents which version** and **which verification evidence applies** per Broker rules, rather than treating downloaded file count as an absolute proxy.

## 14. Gate 2 — Checking not just Pact count but executed interaction count

Even when the resolver fetches Pacts, the verifier may fail to run interactions because:

- Test template is not discovered by JUnit 5.
- Wrong `@Provider` or Pact source on the test class.
- Filters/annotations exclude required interactions.
- `@TestTemplate` lacks `PactVerificationInvocationContextProvider`.
- `context.verifyInteraction()` is never called.
- Gradle/Maven include patterns run only other tests.
- Message provider verification cannot locate `@PactVerifyProvider` method.
- HTTP provider target is wrong/unregistered, failing before matching.

Therefore, check **what actually verified**:

| Metric | Example | Sufficient to conclude? |
|---|---|---|
| Pacts resolved | `2` | Not yet; verify source and scope |
| Interactions discovered | `7` | Not yet; may remain unexecuted |
| Interactions executed | `7` | Not yet; inspect results |
| Verification failures | `0` | Conditionally; still check coverage and missing items |
| Results published | `yes` | Confirm exact provider version |
| Required active relations covered | `2/2` | Crucial part of scope |
| can-i-deploy | PASS in target environment | Sufficient evidence per Broker data; does not replace non-Pact tests |

A build with **0 failures and 0 interactions** must never be treated like a build with **0 failures and 7 interactions**.

## 15. Gate 3 — Reconciling against the Matrix and deployability

After verification, the Pact Broker may contain:

| Version pair needing support | Verification evidence |
|---|---|
| checkout c101 ↔ order p311 | MISSING |
| mobile m205 ↔ order p311 | PASS |

If the provider job ran only mobile's Pact, the Matrix still lacks checkout—or shows an unproven compatibility status as reported by Broker/CLI. `can-i-deploy` for **order p311 → production** must be used to query counterpart versions required by production, provided deployment/release metadata is maintained accurately.

Illustrative command:

```bash
pact-broker can-i-deploy \
  --pacticipant order-service \
  --version "$PROVIDER_VERSION" \
  --to-environment production
```

**`can-i-deploy` does not re-run Pact verification**. It evaluates recorded Pact, verification, version, and deployment/release data; missing appropriate evidence must be flagged rather than turning into PASS.

If the Broker lacks info about running checkout c101, a `can-i-deploy` answer may fail to protect that version. That is why the **inventory/deployment gate** and **Broker gate** must reinforce each other.

## 16. Beware of file counts: Pact content can be reused

Suppose:

```text
checkout c101 -> Pact content HASH-A
checkout c102 -> Pact content HASH-A
mobile m205   -> Pact content HASH-B
```

Three consumer **versions** yet only **two distinct Pact contents**.

An implementation/Broker can apply verification results by **Pact content** to cut redundant checks across versions sharing identical expectations, under Broker-supported rules. Thus:

- `3 active consumer versions` need not equal `3 downloaded Pact files`.
- `2 selected Pact contents` does not automatically mean a version was missed if shared-content versions are tracked properly.
- Yet `2 Pact files` also **does not prove** both checkout and mobile are covered if both files actually belong to checkout.
- The `consumer version ↔ Pact content ↔ provider version verification` relationship is what must be reconciled.

**Conclusion:** Count-based guards are a first alert layer. Full confirmation requires tracking **version/contract relationships**, especially when the Broker deduplicates identical Pact contents.

## 17. A flawed example: guarding only on `Pact count > 0`

```text
if (selectedPactFiles > 0) {
    markVerificationScopeAsComplete();
}
```

That logic fails because:

1. A Pact might belong to an inactive consumer.
2. Another critical consumer might be missing.
3. A file might contain zero interactions or be filtered out elsewhere.
4. Tests might not execute the Pact despite the file existing.
5. Evidence might be published under the wrong provider version.

Guards should check distinct predicates:

```text
BROKER_QUERY_SUCCEEDED
AND REQUIRED_ACTIVE_RELATIONS_IDENTIFIED
AND NO_REQUIRED_RELATION_OMITTED_FROM_SELECTION
AND REQUIRED_INTERACTIONS_WERE_VERIFIED
AND RESULTS_WERE_PUBLISHED_FOR_CANDIDATE
AND DEPLOY_COMPATIBILITY_CHECK_PASSED
```

This is **policy logic**, not a built-in Pact API/script. Predicates can be evaluated by various CI steps.

## 18. A human-readable inspection manifest

Example report a provider pipeline should emit:

```json
{
  "provider": {
    "name": "order-service",
    "version": "p311"
  },
  "targetEnvironment": "production",
  "selection": {
    "querySucceeded": true,
    "selectedUniquePactContents": 1,
    "selectedConsumerNames": [
      "mobile-app"
    ]
  },
  "requiredRelations": [
    {
      "consumer": "checkout-service",
      "version": "c101"
    },
    {
      "consumer": "mobile-app",
      "version": "m205"
    }
  ],
  "coverage": {
    "covered": [
      "mobile-app@m205"
    ],
    "missing": [
      "checkout-service@c101"
    ]
  },
  "decision": "BLOCK_INCOMPLETE_CONTRACT_SELECTION"
}
```

This is a **team-defined report schema**, not standard Pact Broker JSON output. Its value lies in surfacing the **exact block reason** instead of an opaque red mark.

Never log Broker tokens, credentials, requests holding PII, or secrets into manifest/log artifacts. Audit metadata logging must still obey security policies.

## 19. Java example illustrating an input guard by consumer/version

Suppose the pipeline already holds **reliable expected and covered lists** from deployment inventory and Pact selection. A small function can detect missing relationships:

```java
import java.util.Set;

record ConsumerVersion(String consumer, String version) {}

final class ContractSelectionGuard {

    static void requireCovered(
            Set<ConsumerVersion> required,
            Set<ConsumerVersion> covered) {

        if (required == null || covered == null) {
            throw new IllegalStateException(
                "Contract coverage inventory is unavailable"
            );
        }

        if (required.isEmpty()) {
            throw new IllegalStateException(
                "No active consumer inventory: confirm exception policy"
            );
        }

        Set<ConsumerVersion> missing =
            new java.util.HashSet<>(required);
        missing.removeAll(covered);

        if (!missing.isEmpty()) {
            throw new IllegalStateException(
                "Required consumer versions not covered: " + missing
            );
        }
    }
}
```

This is **conceptual guard illustration code**, not a Pact JVM helper and does not query the Broker on its own. The `covered` set **must not be built by treating each Pact file as one version**: first resolve content/version relationships and how the Broker maps verifications to versions sharing identical contract content.

In a real project, handle the `required.isEmpty()` exception policy for greenfield services and define exact scope when a production consumer runs multiple versions.

### Example caught by the guard

```java
Set<ConsumerVersion> required = Set.of(
    new ConsumerVersion("checkout-service", "c101"),
    new ConsumerVersion("mobile-app", "m205")
);

Set<ConsumerVersion> covered = Set.of(
    new ConsumerVersion("mobile-app", "m205")
);

// requireCovered(required, covered) must report checkout c101 missing.
```

Running such a guard does not replace provider verification; it **prevents the job from claiming full scope before executing/evaluating verification**.

## 20. Pre- and post-verify guards are not the same check

A rigorous workflow separates:

**Pre-verification:** Check whether **selection** covers all Pacts needing checking. If selection is empty or omits an active consumer, stop or raise an explicit scope error.

**Post-verification:** Check **execution and results**:

- Were selected Pacts actually processed?
- Was any interaction skipped?
- Which mismatches are breaking changes?
- Did any verification fail due to provider state/test wiring?
- Were results published under the exact provider version?
- Do any active versions still lack compatibility evidence?

Separating both gates prevents a common mistake: **Pacts were selected accurately yet the test runner skipped running them**, or conversely **tests ran accurately on the supplied Pacts yet the input Pact set was incomplete**.

## 21. Integrating guard requirements into Pact JVM JUnit 5

A Spring Boot provider test using Broker can follow this outline:

```java
@Provider("order-service")
@PactBroker
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class OrderProviderPactTest {

    @LocalServerPort
    int port;

    @BeforeEach
    void setUp(PactVerificationContext context) {
        context.setTarget(
            new HttpTestTarget("localhost", port, "/")
        );
    }

    @State("order ORD-42 is paid")
    void paidOrderExists() {
        fixture.preparePaidOrder("ORD-42");
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

`fixture` is an **application-defined helper**. This snippet illustrates Pact provider verification only; imports, dependencies, Broker config, and version selectors matching your project's Pact JVM/JUnit 5/Spring Boot versions are needed.

**Easily missed detail:** If Broker selectors return zero Pacts, `@TestTemplate` may receive zero invocations and show zero mismatches. Thus, a **CI selection preflight** and **post-run test report inspection** are usually more reliable than expecting the annotation alone to reject empty sets across all framework versions.

### Where to place guards

- A dedicated step **before JUnit** fetching/recording the manifest of Pacts to verify.
- Inspecting JUnit/Pact test reports **after JUnit** to detect 0 interactions or unexpected skips.
- A `can-i-deploy` gate **before release** checking evidence for exact candidate/environment.
- Periodic monitoring detecting drift in inventory/deployment records.

Do not place the guard solely inside `@BeforeEach`: if there are zero test invocations, the provider test's `@BeforeEach` may not run at all, and the guard will **never execute**.

## 22. Why fail-fast inside `@BeforeEach` may miss empty sets

An assumed design:

```java
@BeforeEach
void ensurePactsPresent() {
    assertTrue(selectedPactCount > 0);
}
```

When zero Pacts exist, some test template mechanisms create zero invocations. **The `@BeforeEach` method may never be called**, leaving `assertTrue(selectedPactCount > 0)` completely unexecuted.

That is a **guard placement bug**. Guards need an independent step that does not depend on Pact-generated invocation counts; for instance:

- A normal JUnit test checking deterministic manifest/source data.
- A dedicated CI preflight step configured to fail on empty selection.
- A policy gate comparing Broker query results against the active consumer list.
- A post-run check requiring non-zero interaction counts or expected evidence.

Never simply count `@TestTemplate` methods in source code: **a single method** can generate many invocations or zero invocations.

## 23. When WIP and pending exist, read both scope and outcomes

Some Pact Broker workflows support:

- **WIP pacts:** Adds new contracts needing early provider attention per selector policy.
- **Pending pacts:** Under certain conditions, a failure on a new Pact may avoid failing the provider build, yet **verification still fails compatibility** for that pair.

Example:

```text
Required production:
  checkout c101 -> PASS
  mobile m205   -> PASS

Early feedback:
  checkout feature f777 -> FAIL (pending)

Provider CI:
  may be green under pending policy
```

This can be an **intentional state**: the provider supports running consumers, while the consumer feature asks for an unimplemented change. Still check:

1. Were both production consumers genuinely selected/covered?
2. Which version owns the pending failure, and is it deploying?
3. Were actual PASS/FAIL outcomes published?
4. Does `can-i-deploy` for the target environment check the right active versions?

**Pending does not make an omitted production consumer valid.** **WIP does not replace selectors for deployed/released consumers.**

## 24. Pact selection policy matching each CI goal

| Pipeline/goal | Preferred contract set | Notes |
|---|---|---|
| Provider main CI | Active deployed/released + relevant latest main | Protects present and surfaces new changes |
| Provider feature CI | Matching branch and/or main/active per policy | Never let feature Pact replace all active consumers |
| Provider release candidate | Consumer versions needing support in target environment | Evidence for exact candidate pair |
| Consumer CI | Pact generated and published by consumer version itself | Never infers provider compatibility on its own |
| Integration staging | Versions deployed in staging | Never equate staging with production |
| Production deploy gate | Candidate + counterparts needing support in production | `can-i-deploy` with exact version/environment |
| Mobile/SDK release | Provider versions used by still-supported client versions | Multiple concurrent releases may coexist |

No single “global latest” selector fits every row of the table. **Define selection policy by goal and environment** before configuring Pact JVM.

## 25. Versions must be unique to diagnose under-selection

Even a solid selector can be fooled by bad version identity.

Example:

```text
checkout commit c101 -> consumerVersion = "latest"
checkout commit c102 -> consumerVersion = "latest"

order commit p310 -> providerVersion = "main"
order commit p311 -> providerVersion = "main"
```

Then:

- Hard to tell which commit owns the selected Pact.
- Verifications of `p310` and `p311` collide under the same identifier.
- Deployment records cannot identify the running artifact.
- `can-i-deploy` lacks an immutable candidate identity.
- Reconciling expected vs. selected by version ID also loses reliability.

**Never use `latest`, `main`, reused `SNAPSHOT`, or environment names as application version identities.** Use Git commit SHAs, immutable release versions, or traceable build IDs consistently across every step.

Accurate selection cannot rescue evidence if versions joining the Matrix no longer identify real artifacts.

## 26. Wrong deployment records also mislead guards

Suppose checkout `c101` runs in production, yet the pipeline forgot `record-deployment`. The Pact Broker does not know that version is active.

Selectors choosing deployed/released may see only `mobile m205`. Provider verification turns green, and `can-i-deploy` may evaluate against **environment data missing checkout**, reaching a conclusion that misses production reality.

Hence two reconciliations are needed:

1. **Inside Broker:** Read deployment/release records consumed by selectors and `can-i-deploy`.
2. **Outside Broker:** Reconcile against trustworthy operational sources—release registries, CD systems, service inventories, or client support policies.

If both sources conflict, **never pick whichever source looks greener**. Resolve the drift or secure an approved operational exception.

### Recording after deployment

Illustrative Pact Broker CLI command:

```bash
pact-broker record-deployment \
  --pacticipant checkout-service \
  --version "$CHECKOUT_VERSION" \
  --environment production
```

Record only after deployment succeeds, with the **exact artifact version deployed**. With rolling/blue-green rollouts, reflect coexisting versions per workflows supported by the Broker and CD tooling.

Never use `record-deployment` as a “quick fix” for the Matrix when the real application has not actually deployed.

## 27. Mobile and SDK: active is not necessarily a single version

A mobile app releases `2.5.0`, yet users may still run `2.4.0`. If both versions depend on different Pacts, selecting only **latest released** is incomplete.

```text
mobile 2.4.0 -> still supported, uses totalAmount field
mobile 2.5.0 -> newly released, uses amount field
order p311  -> supports only amount
```

Provider `p311` can PASS mobile 2.5.0's Pact yet FAIL 2.4.0's. If product policy still supports 2.4.0, that is a risk requiring attention.

Active definitions for mobile/SDK can come from:

- Still-supported releases.
- Active client version telemetry and support policies.
- Corresponding released contract versions.
- Partner integration lists with active access.

**Never infer “latest” = “only version needing protection”** for software that cannot force simultaneous upgrades on all users.

## 28. Consumer without a Pact: check inventory, not just selectors

A real consumer calls `order-service`, yet its team has not written a Pact yet. Then:

```text
Active inventory:
  checkout c101
  mobile m205
  partner-portal x400

Pact Broker:
  checkout c101 -> Pact C-A
  mobile m205   -> Pact C-B
  partner-portal x400 -> no Pact published
```

Even with perfectly configured selectors, they **cannot select a contract that does not exist**. Classify this as an **organizational coverage gap**, not merely a query bug.

Remediation steps:

1. Identify the owner of `partner-portal` and the interface it uses.
2. Add a consumer Pact or an approved interim compatibility test measure.
3. Log the missing contract in the risk register/release policy.
4. Never list the consumer as “verified” simply because it has no Pact.
5. Track remediation deadlines and avoid treating exceptions as permanent defaults.

The Pact Broker knows only **published relationships**. The Pact graph does not replace API gateway logs or service inventories for discovering unmanaged callers.

## 29. Dependency graph: spotting abnormally disappearing edges

A provider initially has this Pact graph:

```mermaid
flowchart LR
    C["checkout-service c101"]
    M["mobile-app m205"]
    P["partner-portal x400"]
    O["order-service p310"]
    C -->|"HTTP Pact"| O
    M -->|"HTTP Pact"| O
    P -->|"HTTP client, no Pact yet"| O
```

On a new provider run, selectors load only mobile's Pact. Looking at the “run's graph”:

```mermaid
flowchart LR
    M["mobile-app m205"] -->|"Selected Pact"| O["order-service p311"]
```

Looking solely at this graph, a reader might assume checkout no longer depends on order. In reality, it is an **unselected edge**, not a **removed edge**.

Compare against the **environment's expected graph** and **inventory sources**. Any disappearing edge demands an explanation:

- Did the consumer retire properly and leave the target environment?
- Did the consumer switch to another provider?
- Did a Pact rename a provider/pacticipant?
- Did selectors stop selecting that branch/deployed version?
- Was a deployment record lost?
- Did the consumer test/Pact publish job break?
- Did the client support policy change?

Never infer architectural changes from an incomplete selection result.

## 30. Adding drift alerts when selected consumer counts drop sharply

Example provider CI history:

| Run | Selected consumer names | Interactions | Notes |
|---|---:|---:|---|
| `p308` | 4 | 18 | Full evidence |
| `p309` | 4 | 18 | Full evidence |
| `p310` | 4 | 19 | One new interaction |
| `p311` | 1 | 3 | **Anomaly requiring investigation** |

Dropping from 4 consumers to 1 is not automatically an error—some consumers may have decommissioned—yet it is a strong signal to inspect **deployment metadata, selectors, or publishing**.

A monitoring check should:

- Track unique **consumer pacticipants**.
- Track **required active relations** vs. covered relations.
- Track **unique Pact contents** and interaction counts.
- Compare changes over time against **actual deprecations**.
- Alert whenever an active consumer stops being selected.
- Never equate a drop in file count with a drop in coverage when multiple versions share identical Pact content.

**Delta-based** alerts catch anomalies early, while block decisions should rely on **explicitly defined coverage policies**.

## 31. Both HTTP Pacts and message Pacts risk under-selection

With HTTP, a Pact from `checkout-service` may hold a `GET /orders` request/response. The provider verifier uses `HttpTestTarget` or `MockMvcTestTarget` to verify responses.

With message Pacts, `notification-service` may expect a `PaymentCaptured` event from `payment-service`. The producer verifies via message-generation hooks such as `MessageTestTarget`/`@PactVerifyProvider` depending on Pact JVM version.

Though interaction types differ:

- Consumers still must **publish Pacts** with the exact provider name.
- Providers still must **select Pacts matching version/branch/environment**.
- Provider verification still must **execute real interactions**.
- The Broker still needs **verification results for the provider version**.
- An active consumer with an omitted message Pact creates a compatibility gap as well.

Never monitor only HTTP interaction counts if the provider also acts as an event producer depended upon by other consumers.

## 32. Diagnosing under-selection from mismatched Pacticipant names

Example of inconsistent naming across teams:

```text
Consumer Pact:
  provider = "order-service"

Provider test:
  @Provider("orders-service")

Broker service inventory:
  "order-service"
```

One extra `s` creates a different name. The provider verifier queries Pacts for `orders-service` and receives an empty set or a different set.

Investigation sequence:

1. Confirm the provider name inside **Pacts published by consumers**.
2. Compare with `@Provider` annotation/config in provider tests.
3. Compare with pacticipant names in the Broker.
4. Compare with names used in `can-i-deploy`/deployment records.
5. Check whether an intentional rename/migration requires a transition plan.

Never “fix” this by loading Pacts across all providers and assuming it suffices. Pacticipant identities must stay consistent across creation, publishing, verification, and deployment.

## 33. Diagnosing Broker queries: empty result vs. access error?

Suppose CI prints:

```text
Resolved pacts: 0
```

That alone does not tell you whether the **Broker genuinely returned an empty set** or a wrapper swallowed an error.

A diagnostic step should classify:

| Scenario | Signal | Appropriate response |
|---|---|---|
| Broker responds validly yet no Pact matches selector | Query succeeded, result empty | Investigate selectors, publishing, deployment records |
| HTTP 401/403 | Bad credentials/authorization | Fail infrastructure/auth; do not report “no contracts” |
| DNS/timeout/5xx | Broker unreachable | Fail infrastructure or perform controlled retry |
| Wrong Broker environment URL | Technically valid endpoint, wrong Broker instance | Fail configuration/identity |
| Invalid Pact JSON | Parse/spec error | Fail clearly with artifact/version |
| Consumer didn't publish | Active in inventory yet Pact absent | Coverage gap; add Pact or approved exception |
| Wrong provider name | Empty result or wrong Pacts | Align pacticipant identity |

**Fail closed:** When uncertain that the query succeeded and retrieved valid data, never return compatibility `PASS`. Never silently fall back to an empty set.

## 34. Separating selection failure from provider verification mismatch

Once an interaction is selected and executed, FAIL causes can include:

- Provider state `given` lacks a matching `@State` handler.
- Spring Boot/MockMvc target points to the wrong app or path.
- Fixture failed to commit data, causing the API to return `404`.
- Response body misses a field, wrong type, or wrong status/header.
- Message producer factory serializes a different schema.
- Metadata/routing expectations mismatch for the Pact version.

These belong to investigation **after confirming selection scope is right**.

Conversely, if checkout's Pact was never selected, editing `@State` or order's controller will not expose the problem. A sound pipeline emits **meaningful failure codes**:

```text
CONTRACT_SELECTION_EMPTY
ACTIVE_CONSUMER_NOT_SELECTED
BROKER_QUERY_FAILED
PROVIDER_VERIFICATION_FAILED
VERIFICATION_RESULTS_NOT_PUBLISHED
DEPLOYMENT_COMPATIBILITY_MISSING
```

These codes are **suggested reporting conventions**, not default Pact Broker error codes.

## 35. Do not loosen matchers to make selection “less red”

Once an omitted checkout Pact is added, provider p311 may FAIL due to dropping `totalAmount`. That is the exact reason to **include the Pact**.

Do not handle it by:

- Removing checkout's interaction from the selection set.
- Changing selectors to avoid consumer c101.
- Deleting `totalAmount` from the Pact of a still-running c101 binary.
- Switching exact matchers to overly broad type/regex rules the consumer does not support.
- Marking missing verifications as “approved” without an explicit decision.

Instead, choose a compatible strategy:

1. Provider **retains `totalAmount`** during transition.
2. New consumer versions learn to read `amount`.
3. Both sides publish and verify relevant Pact versions.
4. Once no active consumer requires the old field, remove it per policy.
5. Check `can-i-deploy` and update deployment tracking in proper order.

Accurate selection exposes breaking changes; that is the **desired effect**, not a bug to dodge.

## 36. Sample CI/CD workflow with non-negotiable gates

```mermaid
flowchart TD
    A["Receive immutable provider build identity"] --> B["Identify target environment"]
    B --> C["Fetch active consumers/relations list"]
    C --> D["Resolve Pacts via selectors"]
    D --> E{"Query succeeded?"}
    E -->|No| Z["STOP: Broker/config error"]
    E -->|Yes| F{"Required set sufficiently covered?"}
    F -->|No| X["STOP: empty or missing consumer"]
    F -->|Yes| G["Run Pact provider verification"]
    G --> H{"Interactions executed?"}
    H -->|No| Y["STOP: zero verification"]
    H -->|Yes| I{"Verification result acceptable?"}
    I -->|No| W["Investigate breaking change or setup"]
    I -->|Yes| J["Publish results with provider version"]
    J --> K["can-i-deploy for exact environment"]
    K --> L{"Sufficient evidence?"}
    L -->|No| Q["STOP: missing/failure"]
    L -->|Yes| M["Deploy tested artifact"]
    M --> N["record-deployment upon success"]
```

The diagram represents **recommended policy**. Not every CI setup runs all steps in one job. Some teams separate PR/main/release pipelines; what matters is a **deployment gate** that cannot be bypassed by a job receiving 0 Pacts.

### Four log checkpoints to keep for audit

1. **Expected set:** active consumer relations, source, and data timestamp.
2. **Selected set:** selectors, Pact contents, and selected consumer versions.
3. **Execution result:** executed interactions, provider verification results, target.
4. **Release decision:** candidate provider version, environment, `can-i-deploy` result, and deployed artifact digest.

## 37. Exercise 1: detecting an empty selected set

Input:

```text
provider candidate: order p311
target environment: production

active:
  checkout c101
  mobile m205

selector:
  matchingBranch = true

selected pacts:
  []
```

**Question 1.** Can the build be considered green if JUnit reports zero mismatches?

**Answer:** No. The selected set is empty while two active relationships require protection.

**Question 2.** Why might `matchingBranch` return empty?

**Answer:** No consumer branch matches the provider branch, branch metadata was not published, or policy selected only matching branch while active consumers run on other branches.

**Question 3.** Reasonable remediation?

**Answer:** Also select Pacts of deployed/released consumer versions matching production, verify provider name and deployment/branch metadata, then run real provider verification.

**Question 4.** What if the Broker is unreachable due to a bad token?

**Answer:** That is a Broker access error. Never log it as “0 valid Pacts,” and never treat it as successful verification.

## 38. Exercise 2: under-selection with a PASS

Hypothetical input:

| Production consumer | Pact content | Selected? | Result with provider p311 |
|---|---|---|---|
| checkout c101 | C-A | No | MISSING |
| mobile m205 | C-B | Yes | PASS |
| admin a110 | C-C | Yes | PASS |

**Question 1.** `selectedCount = 2` and every selected interaction PASSED. Can `p311` deploy?

**Answer:** Insufficient evidence for checkout c101; must include/reconcile C-A and corresponding verification.

**Question 2.** Does selected count 2/3 strictly reflect absolute coverage?

**Answer:** Only in this example where each version maps to a distinct Pact content. In a real Broker, contents can overlap across versions, so version/content relationships must be reconciled.

**Question 3.** Why doesn't checking `selectedCount > 0` catch the bug?

**Answer:** Because it only rejects empty sets, without comparing against the **required active set**.

**Question 4.** What if checkout c101 is retired and no longer in the target environment?

**Answer:** Confirm retirement via deployment/release inventory, update the Broker accurately; then the required relations policy can update. Never silently drop checkout from selectors just for a green result.

## 39. Exercise 3: Pact content deduplication

Data:

```text
checkout c101 -> Pact HASH-A
checkout c102 -> Pact HASH-A
mobile m205   -> Pact HASH-B

selected unique Pact contents = 2
required active consumer versions = 3
```

**Question 1.** Can we conclude a version was missed because `2 < 3`?

**Answer:** No. Both checkout versions share identical Pact content. Check that the Broker properly tracks content/version links and holds valid verification for the provider candidate.

**Question 2.** Can we conclude coverage is definitely sufficient simply because selected=2?

**Answer:** No. The two downloaded contents might not be HASH-A and HASH-B, or active versions might not map correctly.

**Question 3.** What should an accurate guard check?

**Answer:** Required relations set, corresponding Pact contents, verification evidence applicable to the candidate provider version, and target environment metadata.

**Question 4.** What if checkout c102 is published yet undeployed?

**Answer:** It may belong to the early-feedback set rather than production-active. Protecting checkout c101 under Pact HASH-A remains an obligation to check.

## 40. Exercise 4: JUnit 5 “0 interactions, 0 failures”

A job reports:

```text
Provider: payment-service
Junit result: SUCCESS
Test templates present in source: 1
Pacts from Broker: 0
Verified interactions: 0
Verification result published: no
```

**Question 1.** Is there evidence `payment-service` is compatible with `notification-service`?

**Answer:** No. Zero Pacts were selected and zero interactions were verified.

**Question 2.** Is putting `assertTrue(selectedCount > 0)` in `@BeforeEach` sufficient?

**Answer:** Not reliably; when there are zero test template invocations, the callback may not run. Guards must be independent of invocations.

**Question 3.** What if the message Pact was published under provider name `payments-service` instead of `payment-service`?

**Answer:** That is an empty-selection cause due to mismatched pacticipant identity; align names across consumer Pact, provider test, and Broker.

**Question 4.** If we only want to protect JSON payload, should all message metadata be ignored?

**Answer:** Only when that is the **agreed scope**. If the consumer relies on event type, schema version, or headers, appropriate Pact metadata matchers or adapter/broker tests are needed—yet first the Pact must be selected.

## 41. Common pitfalls and consequences

| Pitfall | Consequence | Fix |
|---|---|---|
| Treating 0 Pacts as PASS | Zero verification evidence | Independent guard reporting `CONTRACT_SELECTION_EMPTY` |
| Checking only `selected > 0` | Misses active consumers | Diff expected vs. selected relations |
| Equating file count == consumer version count | False alarm when Pact content overlaps | Read relations and content identities |
| Selecting only latest main | Drops older production consumers | Select deployed/released by environment |
| Selecting only matching branch | May miss every active consumer | Combine with production-protecting selectors |
| Forgetting record-deployment | Broker active inventory incomplete | Sync deployment after release |
| Trusting Broker as entire runtime graph | Misses consumers without Pacts | Cross-check service inventory/telemetry |
| Wrong `@Provider` name | Verifier finds no Pacts | Standardize pacticipant identity |
| Swallowing 401/timeout as empty | Hides infrastructure failure | Fail broker query and log cause |
| Placing guard in `@BeforeEach` of 0-invocation template | Guard never executes | Move preflight to an independent step |
| Using build status instead of verification results | Pending/0 tests mislead | Check evidence/matrix, not just CI color |
| Using version `latest` for every build | Broken provenance | Use immutable version identity |
| Publishing result under old provider version | Candidate MISSING in Matrix | Sync build/test/publish/deploy identity |
| Ignoring message Pacts | Misses event-driven consumers | Cover both HTTP and messaging |
| Deleting selector for FAILing Pact | False green pipeline | Fix breaking change and verify properly |
| Can-i-deploy with wrong environment name | Queries wrong counterparts | Reconcile release/deployment records |

## 42. Checklist protecting provider CI from empty or incomplete Pact sets

- [ ] Know which **provider pacticipant** is verified and exact artifact version.
- [ ] Maintain an **active consumer relationships** list per target environment or release policy.
- [ ] Reconcile active list between Broker and trusted deployment/release systems.
- [ ] Broker query succeeds; auth/network errors are never treated as empty sets.
- [ ] Selectors have clear intent: deployed/released, main, feature, matching branch, or specific version.
- [ ] Never use “latest” as the sole representative of all production consumers.
- [ ] When required active set is non-empty, **0 selected Pacts** must be a scope error.
- [ ] When selected set is non-empty, verify no **consumer/version/contract relationship was omitted**.
- [ ] Do not enforce a 1-to-1 Pact-file-to-active-version rule when multiple versions share identical Pact content.
- [ ] If an active consumer has not published a Pact yet, log a **coverage gap** and assign an owner.
- [ ] Keep a manifest recording selector policy, versions, and actual selected contents.
- [ ] Verify **interactions actually executed**, not test method count or BUILD SUCCESS.
- [ ] Place 0-invocation detection guards in a step **independent of those invocations**.
- [ ] Read pending/WIP accurately; never mistake a new Pact's failure for PASS.
- [ ] `@State`, HTTP/message test targets, and matching rules actually run against selected Pacts.
- [ ] Verification results are published under the **exact provider build identity**.
- [ ] `can-i-deploy` uses accurate candidate version and target environment.
- [ ] Deployment/release records are updated accurately **after** release.
- [ ] Accounted for active mobile/SDK/partner client versions still using older contracts.
- [ ] Alerts trigger when selected Pact/consumer relation counts drop unexpectedly.
- [ ] Separate selection errors, execution errors, broker infrastructure errors, and contract errors.
- [ ] “0 active consumers” exceptions are approved and documented, never generating fake PASSES.
- [ ] CI never auto-edits selectors/drops failing Pacts to legitimize a breaking change.
- [ ] Scope of Pact verification and supplemental tests for Kafka/RabbitMQ, database, TLS, and security are explicitly documented.

**Remember:** **Selecting Pacts does not mean selecting enough Pacts; running JUnit does not mean verifying interactions.** To avoid “false greens,” the provider pipeline must know **who genuinely depends on it**, reconcile selection against active relationships, catch both empty sets and omissions, and verify results on the **exact provider version**. Only by combining intentional selectors, deployment/release tracking, real verification, Pact Matrix, and `can-i-deploy` do Java/Spring teams gain a solid basis to catch breaking changes prior to deployment without relying on an under-scoped CI run.
