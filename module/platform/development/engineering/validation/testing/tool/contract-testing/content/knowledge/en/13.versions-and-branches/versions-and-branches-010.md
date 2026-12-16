# Managing Legacy Deployed or Supported Consumers

## Lesson Objectives

A common mistake in **consumer-driven contract testing** is verifying a provider solely against the latest consumer version's Pact. An API provider may pass every Pact on the `main` branch yet still break an older consumer build **running in production** or a released application **still under support**. This risk is especially acute for mobile apps, desktop software, kiosks, embedded SDKs, partner integrations, and staged rollouts.

In the **Versions and Branches** chapter of the Java/Spring contract testing module using **Pact, Pact Broker, and Spring Cloud Contract**, this lesson focuses on protecting the exact consumers that still carry compatibility obligations—rather than preserving every historical version forever or testing only the single newest version.

After this lesson, you can:

- Distinguish **consumer version**, **branch**, **deployed version**, **released/supported version**, and **Pact content**.
- Explain why **legacy deployed consumers** and **legacy supported consumers** create two distinct compatibility obligations.
- Reason with Pact Broker's **deployment/release records**, **consumer version selectors**, and **verification matrix** to select which Pacts must be verified.
- Design an **expand → migrate → contract** workflow to evolve responses/APIs without breaking older clients.
- Understand the roles of `record-deployment`, `record-release`, `record-support-ended`, and `can-i-deploy` in the consumer lifecycle.
- Handle coexisting versions, non-auto-updating apps, rolling deployments, and end-of-support policies.
- Design testing, CI/CD, and audit workflows for retiring legacy compatibility.

## 1. Scenario: how does a new provider break an old consumer?

Suppose **Pricing** is a Spring Boot provider returning product prices. Two consumers use Pricing:

- **Checkout Web** deploys centrally and upgrades quickly.
- **Checkout Mobile** is installed on user devices; some users remain on older versions for months.

Older application versions expect:

~~~http
GET /api/v1/prices/sku-42 HTTP/1.1
Accept: application/json
~~~

~~~json
{
  "sku": "sku-42",
  "priceMinor": 199000,
  "currency": "VND"
}
~~~

Newer versions use a clearer field name:

~~~json
{
  "sku": "sku-42",
  "unitPriceMinor": 199000,
  "currency": "VND"
}
~~~

If a Pricing developer renames `priceMinor` to `unitPriceMinor` and deletes the old field:

- The new Checkout Web continues working.
- Legacy Checkout Mobile can no longer find `priceMinor`; it may display zero price, throw a parse error, or block checkout.
- New Checkout Web's Pact still PASSES because it only asks for `unitPriceMinor`.
- If CI does not select legacy Mobile Pacts, an **integration-breaking change** passes the deployment gate.

The issue is not that Pact failed to detect the break. The issue is that the pipeline **failed to test the right set of consumer versions still needing service**.

**Foundational principle:**

> Being compatible with the latest consumer version is not enough. A provider must remain compatible with **every consumer version still within the deployed or committed support scope of the organization**, for the right environment and release timing.

## 2. Five concepts to keep separate

| Concept | Meaning in this problem | Example |
| --- | --- | --- |
| **Consumer version** | An immutable build of the consumer application | `mobile-checkout build M117` |
| **Branch** | Development stream / version lineage in VCS or CI | `main`, `release/2.7` |
| **Currently deployed** | Version actually running in an environment | `checkout-web C220` in `production` |
| **Released and supported** | Version distributed to users/partners and still within support policy | `mobile-checkout M117` still supported |
| **Pact content** | Interactions, matchers, and states required by the consumer | Pact requiring field `priceMinor` |

A **branch** is not a **deployment**. The name `main` only describes a code line; it does not confirm its latest build reached production.

A **consumer version** does not mean **unique Pact content**. Two builds of the same consumer can emit identical Pact content if only UI changed without affecting APIs. Conversely, a new build can add interactions and change Pact content.

A **release** is also not a **deployment**:

- Web or backend services on team-controlled infrastructure: you can usually identify which build runs in which environment via **deployment records**.
- Mobile or desktop apps installed by end users: **many released versions can coexist**, and teams cannot force every client onto the newest build immediately. You must track **releases and end-of-support milestones**.

### 2.1. "Old" relative to what?

There are at least three senses of "old":

1. Older than the current `main` branch.
2. Older than the latest released build.
3. Older than the build running in production.

None of those three alone answers **whether compatibility is still required**. An old released build may still serve valid customers. Conversely, a newer build deployed once to staging but never sent to production may not require compatibility protection in production.

## 3. Two obligation tiers: deployed and supported

### 3.1. Legacy consumers still deployed

Example:

~~~text
Environment production:

checkout-web C218: still running on some instances
checkout-web C220: rolling out gradually, serving the rest
pricing P310: candidate provider headed to production
~~~

During a **rolling deployment** or canary rollout, multiple consumer versions send requests concurrently. If Pricing P310 only supports C220 and drops C218 support, legacy instances immediately fail during cutover.

What must be protected:

- Consumer versions **actually still running**, not just the final version after rollout completes.
- Every interaction each version uses.
- Corresponding environments: production, staging, or dedicated customer environments.

If your project/Broker deployment recording does not model coexisting instances well, never treat C218 as gone after a single deployment record update. You need an appropriate environment/instance model and a reliable **deployment inventory source**.

### 3.2. Legacy consumers released and still supported

Example:

~~~text
Mobile app release history:

M116: end-of-support per policy
M117: still supported
M118: still supported
M119: latest, still supported
~~~

There is no way to guarantee every mobile user updates immediately. Even after M119 ships, M117 may keep calling the Pricing API for months.

What must be protected:

- **Every still-supported release** per product policy, SLA, or partner contract.
- Pacts of those releases, even if the Git branches that produced them are long gone.
- Environments those releases may hit, such as production or regional backends.

**Released** does not automatically mean **supported indefinitely**. There must be a formal process deciding when a release reaches end-of-support and recording that transition.

### 3.3. "Still has users" and "still supported" are not identical

Telemetry may show some devices still running M116 past its end-of-support date. For compatibility policy, teams must distinguish:

- **Supported:** an obligation the organization actively commits to honor.
- **Actually in use:** observed via client versions, traffic, revenue, or partner usage.
- **Unsupported yet active:** requires product decisions on user messaging, risk acceptance, and deprecation enforcement.

Pact Broker helps **record and check compatibility from version/release data**, yet cannot discover every installed device app itself or decide support policy on behalf of product teams.

## 4. Sketching the version matrix to protect

Suppose during the price field rename:

| Consumer | Version | State | Contract to protect | Action |
| --- | --- | --- | --- | --- |
| Checkout Web | `C220` | Production | `unitPriceMinor` | Must verify |
| Checkout Web | `C218` | Active in rolling rollout | `priceMinor` | Must verify until zero instances remain |
| Checkout Mobile | `M117` | Released, supported | `priceMinor` | Must verify |
| Checkout Mobile | `M118` | Released, supported | `priceMinor` | Must verify |
| Checkout Mobile | `M119` | Released, supported | `unitPriceMinor` | Must verify |
| Checkout Mobile | `M116` | Support ended | `priceMinor` | No longer mandatory per current policy |
| Checkout Web | `C221` | Undeployed feature branch | Adds `discountMinor` | Early check per branch/WIP policy; not yet needed for production |

If candidate **Pricing P310** returns only `unitPriceMinor`, it risks breaking C218, M117, and M118. If Pricing P310 returns **both fields**, it preserves compatibility for obligated versions while newer consumers migrate gradually.

### 4.1. Count by contract or by build?

Two consumer versions M117 and M118 may generate identical Pact content. Technically, verifying **identical contract content against the same provider build** once yields the same technical evidence. However, **version and release relationships** must still stay accurate so Pact Broker evaluates every deployed/supported version properly.

Do not omit M118 from inventory just because its Pact matches M117. The Broker can reuse equivalent evidence via its supported content/verification matching mechanisms, while CI must respect official results and matrices rather than guessing version links.

## 5. What data does Pact Broker store to decide?

Pact Broker manages **Pact publications**, **pacticipant versions**, branches, verification results, and deployment/release records. Those links let it answer compatibility queries per version pair.

A conceptual matrix:

~~~text
Provider candidate: pricing P310

Consumer versions to serve:
  checkout-web C218 (deployed)
  checkout-web C220 (deployed)
  checkout-mobile M117 (released, supported)
  checkout-mobile M118 (released, supported)
  checkout-mobile M119 (released, supported)

Verification:
  P310 vs Pact(C218): PASS/FAIL/missing
  P310 vs Pact(C220): PASS/FAIL/missing
  P310 vs Pact(M117): PASS/FAIL/missing
  P310 vs Pact(M118): PASS/FAIL/missing
  P310 vs Pact(M119): PASS/FAIL/missing

Decision:
  Permit deployment only when compatibility evidence meets policy.
~~~

Distinguish:

- **FAIL:** verification ran and detected incompatibility.
- **Missing/unknown:** no corresponding result yet. Never assume "no error" means PASS.
- **PASS:** verification evidence exists for the selected content/version pair per Broker mechanics.

### 5.1. Recording actual deployments

**Illustrative** Pact Broker CLI syntax:

~~~bash
pact-broker record-deployment \
  --pacticipant checkout-web \
  --version C220 \
  --environment production
~~~

Meaning: records Checkout Web C220 deployed to `production`. In a real pipeline, run only after **deployment genuinely succeeds**, using the immutable version matching the running build artifact.

Never call `record-deployment` during the build step and pretend the code reached production.

### 5.2. Recording releases still under support

For Mobile app build M117:

~~~bash
pact-broker record-release \
  --pacticipant checkout-mobile \
  --version M117 \
  --environment production
~~~

Meaning: records M117 as **released** within the managed environment scope—not meaning every device runs M117. M117 remains in the active supported releases set until the organization records support-ended.

### 5.3. Recording end-of-support at the right time

Once M116's support obligation ends and sunset conditions are met, workflows can record:

~~~bash
pact-broker record-support-ended \
  --pacticipant checkout-mobile \
  --version M116 \
  --environment production
~~~

Meaning: updates support status per Pact Broker's mechanism for released versions. This is **not** a command deleting an old Pact, nor does it uninstall the app from user devices.

Commands follow Pact Broker CLI style; check exact option names/behavior against your project's CLI and Broker versions before applying. Some organizations track support policies outside the Broker and sync events via API/CI.

**Warning:** ending support merely to force `can-i-deploy` to PASS violates proper process. First obtain a support-policy decision, notify stakeholders, and execute customer transition plans.

## 6. Selectors: finding the right Pacts, not just `main`

Provider verification fetches Pacts via **consumer version selectors**. Choosing only Checkout's latest `main` branch can miss supported Mobile release M117 or production Web build C218.

A common policy combines:

1. Consumer versions **currently deployed or released-and-supported** in relevant environments.
2. Consumer **main branch** to catch evolving changes early.
3. New consumer Pacts reviewed through **WIP/pending policy** if used by the organization.

### 6.1. Selector configuration model

**Conceptual** JSON example, not a config file guaranteed compatible with every Pact JVM version:

~~~json
{
  "consumerVersionSelectors": [
    {
      "deployedOrReleased": true,
      "environment": "production"
    },
    {
      "mainBranch": true
    }
  ],
  "includeWipPactsSince": "2026-01-01",
  "enablePending": true
}
~~~

Meaning of each element:

- `deployedOrReleased` selects Pacts tied to consumer versions currently deployed or within the supported release set for the specified environment, per Broker capabilities.
- `mainBranch` adds Pacts from the main development stream for early feedback.
- WIP pulls newly introduced contracts into discovery and verification per project policy.
- Pending governs **build failure policy** when a new consumer Pact has not yet been accepted by the provider; **never turns verification FAIL into PASS**.

**Note:** selecting only `main` clearly risks missing older consumers. Selecting only `deployedOrReleased` means developers learn late about upcoming branch changes. Both usually complement each other.

### 6.2. Choosing `production` or `staging`?

Start from the **test objective**:

- Provider candidate bound for **production**: needs full compatibility evidence against **production**-relevant consumer versions.
- Provider running in **staging**: may need staging consumer Pacts and versions used in integration testing.
- Provider serving **multiple regions/tenants with independent release schedules**: needs per-region environment models and inventories, never arbitrarily assuming all regions share one version state.

If multiple versions coexist in one environment, verify whether your deployment model and recording preserve all active versions. Maintain an independent inventory if the Broker lacks full rolling/canary granularity.

## 7. Role of `can-i-deploy`

`can-i-deploy` asks: **"Can this build safely enter the target environment given the relevant counterpart versions present there?"**

Example for provider candidate Pricing:

~~~bash
pact-broker can-i-deploy \
  --pacticipant pricing \
  --version P310 \
  --to-environment production
~~~

Given accurate deployment, release, and verification records, Pact Broker evaluates the compatibility matrix against the target environment.

### 7.1. Passing conditions require more than "green Pact provider tests"

All of these must hold simultaneously:

- Exact provider version P310 slated for deployment.
- Exact Pacts of relevant consumer versions.
- Matching verification results for those version/contract pairs.
- Deployment/release/support status reflecting live environment state.
- Zero mandatory pairs FAILING or missing evidence per policy.

**If deployment/support data is missing**, never interpret a favorable outcome as covering all legacy consumers. The Broker cannot guess which Mobile builds remain supported without data telling it so.

### 7.2. Two-way evaluation during coordinated rollouts

Two distinct questions can arise:

- **Can Pricing P310 enter production?** Must fit all Checkout versions currently calling Pricing.
- **Can Checkout Mobile M119 be released?** Must fit the Pricing version running in the environment Mobile will call.

Ideally, **both provider and consumer CI** check deployability/releasability against the exact environment. Never use "Pricing is safe" to conclude every new Checkout build is also safe.

### 7.3. Never turn "no verification result" into PASS

In practice there are three paths:

~~~mermaid
flowchart TD
    A["Provider candidate P310 ready to deploy"] --> B["Select deployed/released consumer versions"]
    B --> C{"Does each required pair have verification?"}
    C -- "Missing" --> M["Block or supply verification per policy"]
    C -- "Yes" --> D{"All mandatory pairs compatible?"}
    D -- "No" --> F["Halt rollout / fix compatibility"]
    D -- "Yes" --> E["Proceed to release gate and deploy"]
~~~

Never equate "no Pact found" with "no consumers exist." Distinguish genuinely having zero relevant consumers from broken selectors, Broker credentials, or missing deployment records.

## 8. Safe API evolution: expand → migrate → contract

Example: migrating field `priceMinor` to `unitPriceMinor`. A safe strategy typically has three phases.

### 8.1. Expand: provider supports both old and new

Pricing updates its response to **add the new field while keeping the old field**:

~~~json
{
  "sku": "sku-42",
  "priceMinor": 199000,
  "unitPriceMinor": 199000,
  "currency": "VND"
}
~~~

In standard JSON Pact consumer tests, responses may include **extra fields** not requested by the consumer; adding fields is a compatible expansion unless consumers explicitly forbid unknown fields via other rules.

Illustrative Spring Boot provider DTO:

~~~java
public record PriceResponse(
    String sku,
    long priceMinor,
    long unitPriceMinor,
    String currency
) {}

@RestController
@RequestMapping("/api/v1/prices")
class PriceController {

    private final PriceService service;

    PriceController(PriceService service) {
        this.service = service;
    }

    @GetMapping("/{sku}")
    PriceResponse getPrice(@PathVariable String sku) {
        Price price = service.getPrice(sku);
        long minor = price.unitPriceMinor();

        return new PriceResponse(
            sku,
            minor,  // old field retains accurate value
            minor,  // new field
            price.currency()
        );
    }
}
~~~

This is **illustrative code**; verify against real controllers/services and monetary types in your project. For systems with complex discounting rules, ensure both fields share **agreed semantics**, not just matching values in a fixture.

### 8.2. Migrate: transition consumers gradually

Roadmap:

1. Publish/enable new Pricing carrying both fields.
2. Checkout Web updates its client to read `unitPriceMinor` and publishes a new Pact.
3. Checkout Mobile M119 updates similarly and publishes its Pact under the binary's real version.
4. Roll out clients according to each channel's update pace.
5. Continue verifying Pricing against **Pacts of legacy consumers still deployed/supported**.

Older consumer Pact example:

~~~java
new PactDslJsonBody()
    .stringValue("sku", "sku-42")
    .numberType("priceMinor", 199000)
    .stringValue("currency", "VND");
~~~

Newer Pact example:

~~~java
new PactDslJsonBody()
    .stringValue("sku", "sku-42")
    .numberType("unitPriceMinor", 199000)
    .stringValue("currency", "VND");
~~~

Numeric type matchers protect **field presence and data type**, without proving pricing calculations are right. To catch business bugs like wrong discounts or rounding errors, use consumer-appropriate matchers/expectations and additional pricing logic tests.

### 8.3. Contract: remove the old field only when conditions are met

Removing `priceMinor` is justified only when:

- Checkout Web C218 has genuinely stopped running across relevant environments.
- Mobile M117/M118 have reached end-of-support **and** sunset policy execution is complete.
- Other consumers such as partner APIs, kiosks, or internal services no longer rely on the old field.
- Pact Broker deployment/release/support records reflect that transition.
- Candidate Pricing removing the field has been verified against all remaining supported Pacts.
- `can-i-deploy` for the target environment passes against complete version data.

**Never count calendar days since code changed** to decide when to drop a field—for example, "after 30 days no old consumers remain." Require concrete events or evidenced data before concluding support obligations ended.

## 9. Mobile app release and support lifecycle example

A mobile app distributed via app stores can persist long after release day. The flow is illustrated below:

~~~mermaid
sequenceDiagram
    participant M as Mobile CI
    participant B as Pact Broker
    participant S as App Store / Release
    participant P as Pricing CI
    participant G as Deployment Gate
    M->>M: Build M119 + run Pact consumer tests
    M->>B: Publish Pact with version M119, exact branch
    M->>G: Check M119 compatibility before release
    G->>B: can-i-deploy for relevant environment
    S->>S: Release M119 binary to users
    M->>B: Record record-release M119 post actual release
    P->>B: Select Pacts from deployed/released consumers
    P->>P: Verify Pricing candidate against M117, M118, M119
    P->>B: Publish provider verification results
    P->>G: can-i-deploy Pricing candidate
    G->>B: Evaluate obligated consumer versions
~~~

In practice, "record-release post actual release" can be triggered by release pipelines, approval events, or store confirmation. Never mark a build as released upon uploading an undistributed binary if the business does not yet consider it released.

### 9.1. Ending support is a product decision

A workflow to retire support for M117 can include:

1. Reviewing support policy: minimum support window, customer commitments, and regulatory obligations.
2. Checking active users, traffic, and version distribution (to assess impact; telemetry alone does not replace policy).
3. Communicating sunset plans and upgrade paths.
4. Ensuring a viable upgrade path without stranding users on unsupported devices without a mitigation plan.
5. Obtaining sign-off from consumer/product owners and API provider owners when required.
6. Recording **support ended** in policy systems and Pact Broker accordingly.
7. Allowing subsequent release gates to drop compatibility obligations for M117 per policy, while monitoring traffic for operational risk.

**Never delete Pacts** just to make the matrix look "clean." Pacts form part of the historical audit trail of past obligations.

## 10. External partners, SDKs, and unmanaged consumers

The problem deepens when APIs are called by:

- Payment partners with independent deployment cadences.
- Java SDKs embedded into customer products.
- Kiosks or POS terminals updated infrequently.
- Desktop clients with multiple Long-Term Support (LTS) lines.
- Enterprise customers running isolated environments.

For these consumers:

**A new version existing does not mean all older deployments were replaced.** When providers lack visibility into partner runtimes, establish clear operational agreements:

- Partners supply consumer Pacts for the builds they actively support.
- Conventions for tagging Pacts with versions/branches/releases.
- Advance notice obligations before dropping compatibility.
- Processes to confirm a version is no longer deployed or supported.
- API deprecation windows and migration policies.

If external consumers cannot publish Pacts because they sit outside your team's control, add **compatibility fixtures** or an equivalent API/SDK test suite; clearly label them as **not consumer-verified Pacts**. Never fabricate a Pact and claim consumer-driven evidence if the consumer never tested against their real client.

## 11. Versions and Pact publications must have immutable provenance

Common mistake:

~~~text
CI publishes Pact with consumerVersion = "latest"
Provider publishes verification with providerVersion = "main"
~~~

These labels do not point to **an immutable artifact**. A week later, `latest` has shifted while old verification results risk misinterpretation.

Good practices:

- **Consumer version** binds to commit SHA, build ID, or release binary identifier traceable to build contents.
- **Provider version** binds to the exact commit/build artifact verified.
- **Branch name** is supplemental metadata, never substituting for an immutable version.
- **Deployment records** are written after actual deployment succeeds, using the exact version running in that environment.
- **Release records** are written for the exact distributed binary/package.
- **Support-ended** never alters Pact content or reassigns versions.
- **Verification results** bind to exact Pact content and provider version, rather than just reporting "pipeline green."

Example version scheme:

~~~text
checkout-web:    git SHA C220 (build 2026.12.12.3)
checkout-mobile: app 2.7.4+build119 (commit M119)
pricing:         git SHA P310 (image digest sha256:...)
~~~

Strings C220/M119/P310 are illustrative codes. Real projects require versions cross-referenced against stored/deployed artifacts and source code.

## 12. Pending and WIP: protecting `main` without forgetting legacy consumers

When Checkout Mobile's feature branch introduces a new field, Pricing `main` may not have implemented it yet. Having every new Pact immediately fail the provider `main` build hinders cross-team velocity.

Pact Broker supports concepts like **pending pacts** and **WIP pacts**, configured per version:

- **Pending** adjusts how a **newly introduced Pact not yet accepted by the provider** affects provider verification exit codes; actual verification results are still recorded accurately.
- **WIP** pulls eligible new Pacts into the verification set for early awareness of unmet needs.
- **Deployed/released consumer Pacts** reflect versions carrying live obligations in target environments/support tiers.

Never use pending to mask failures for **legacy deployed or currently supported consumers**. A FAIL on a production consumer cannot be ignored simply to keep a provider branch CI green.

Key distinctions:

| Case | Meaning |
| --- | --- |
| New consumer feature Pact FAILS on Pricing `main` | Coordination signal; pending/WIP policy may apply |
| Supported Mobile M117 Pact FAILS on Pricing candidate | Risk of breaking active compatibility; must fix before deploy |
| End-of-support consumer Pact FAILS | Not necessarily blocking under current policy; preserve clear history |
| Missing verification result for supported M118 | Insufficient evidence; cannot conclude safety |
| Build exit code 0 while pending verification FAILED | Never interpret as all consumers being compatible |

## 13. CI/CD: running checks at the right moments

A multi-trigger strategy:

| Event | CI/CD action | Goal |
| --- | --- | --- |
| Consumer push/PR | Consumer Pact tests, publish Pact with version/branch | Capture new expectations |
| Consumer publishes Pact needing check | Broker webhook triggers provider verification if configured | Detect unmet provider requirements |
| Provider push/PR | Verify Pact selectors tailored to provider candidate | Catch provider changes breaking consumers |
| Consumer deploy/release | Call `record-deployment` or `record-release` post actual event | Update obligated version set |
| Consumer end-of-support | Approve policy then record support ended | End compatibility obligations cleanly |
| Before provider deploy | `can-i-deploy` toward target environment | Block on FAIL or missing relevant evidence |
| After provider deploy | Record exact deployment; run smoke tests | Update live environment state |

### 13.1. Illustrative Spring Boot provider pipeline

Suppose Pricing build P310 runs Pact JVM provider verification:

~~~java
@Provider("pricing")
@PactBroker
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class PricingProviderPactTest {

    @LocalServerPort
    int port;

    @Autowired
    PriceRepository prices;

    @BeforeEach
    void target(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @State("sku-42 has price 199000 VND")
    void availablePrice() {
        prices.deleteBySku("sku-42");
        prices.save(new PriceEntity(
            "sku-42", 199000L, "VND"
        ));
    }

    @AfterEach
    void cleanup() {
        prices.deleteBySku("sku-42");
    }
}
~~~

This is an **illustrative skeleton**, not a standalone compilable Java file. Projects must add imports, Pact JVM/JUnit 5 dependencies, Broker/selector configuration, test datasources, and Spring Boot classes.

What matters in this lesson is **not `@State` syntax**, but **which Pacts are fetched**:

- If configuration only selects Checkout Web `main`, tests may skip Mobile M117 completely.
- When selecting deployed/released versions appropriately, the same Pricing build must confront legacy expectations like `priceMinor`.
- If the provider only mocks controllers returning canned JSON, passing verification does not prove the real service satisfies Pacts; exercise the real response path under test.
- If CI workers share a database, fixtures can overwrite one another causing false failures; use isolated test databases/schemas.

### 13.2. Release job checklist

A release job can follow this sequence:

~~~text
1. Build Pricing from commit P310.
2. Run unit/integration tests and database migration tests.
3. Run Pact provider verification:
   - deployed/released consumer versions in production,
   - main branch or WIP per policy.
4. Publish provider verification results tied to P310.
5. Run can-i-deploy for Pricing P310 to production.
6. Deploy P310 only if evidence suffices.
7. Upon actual deployment completion, record-deployment P310.
8. Continue smoke tests/monitoring, keeping rollback readiness.
~~~

**Note:** rolling back a provider to an older version must also check the current consumer set. A Pricing P307 once safe with older Checkouts **is not guaranteed** compatible with newer Checkouts released afterward.

## 14. Subtle failure modes

| Symptom | Likely cause | Remediation |
| --- | --- | --- |
| Provider CI green yet legacy Mobile crashes | Only selected latest `mainBranch` Pacts | Add deployed/released selectors |
| Legacy Checkout Web errors during 10-minute rollout | Deployment inventory marked old version gone too early | Record coexisting state or gate until rollout finishes |
| Mobile M117 missing from matrix | Forgot `record-release` or wrong environment | Sync release records and environment policies |
| Broker still enforces ended M116 | Forgot `record-support-ended` or wrong release record | Check approval process and sync metadata |
| Provider P310 PASSES new Pact, FAILS old Pact | API dropped legacy field before consumers migrated | Apply expand/migrate/contract |
| `can-i-deploy` reports insufficient evidence | Missing verification or deployment/release records | Supply jobs/records; do not bypass gate |
| CI green via pending while production consumer breaks | Confused build pass with contract pass or misapplied pending | Inspect real verification results and gate policy |
| Two Mobile builds share Pact yet one version vanishes from audit | Manually merged version history due to identical content | Keep version/release records immutable |
| Cannot identify which partner SDK version is running | Missing inventory and reporting agreements | Establish support policy and partner confirmation data |
| Deleted legacy code yet service cannot roll back | New code and rollback path not evaluated via matrix | Check bidirectional rollback compatibility |
| Adding new field still breaks old client | Consumer uses strict deserializer or strict schema | Rely on real consumer Pact tests and extra checks; never assume extra fields are always safe |
| Old branch deleted while app still runs | Conflated branch lifecycle with release lifecycle | Track support by binary/release, not branch existence |

## 15. End-to-end scenario: from risk detection to safe compatibility removal

### Phase 1 — Risk detection

Pricing P310 drops `priceMinor` to return only `unitPriceMinor`. The provider pipeline selects Checkout Web C220's Pact (PASS), missing Mobile M117/M118.

Inspecting release inventory shows M117 and M118 remain supported. This signals **insufficient evidence**. Pricing P310 cannot be cleared for production merely because the newest Pact PASSED.

### Phase 2 — Supplying truth to the Broker

Ensure Checkout Mobile published Pacts under exact versions M117/M118 with release records for the right environment. Add deployed/released selectors to Pricing CI.

Upon rerun, Pacts M117 and M118 require `priceMinor`, which Pricing P310 lacks. Provider verification FAILS—**a real bug caught prior to production**.

### Phase 3 — Fixing the provider compatibly

Pricing P311 returns both `priceMinor` and `unitPriceMinor`. CI runs the same Pact suite:

~~~text
P311 / Web C220 : PASS
P311 / Web C218 : PASS
P311 / Mobile M117 : PASS
P311 / Mobile M118 : PASS
P311 / Mobile M119 : PASS
~~~

Then `can-i-deploy` for production has a complete basis to evaluate, provided deployment/release metadata is accurate and zero mandatory pairs lack evidence.

### Phase 4 — Migration

Checkout Web finishes rollout and C218 exits service; Mobile releases M120 using the new field and encourages upgrades. Even so, M117/M118 remain supported, so Pricing **must not delete** `priceMinor` yet.

### Phase 5 — Ending support

Once policy windows, customer notices, and operational conditions complete, product confirms M117 and M118 reached end-of-support. Release records update via the Broker's support-ended mechanism.

Only now does Pricing test candidate P312 removing the old field. P312 verifies against remaining deployed/supported consumers and passes the deploy gate. If a valid partner consumer still requires `priceMinor`, contract removal must remain deferred.

**Desired outcome:** the system evolves its API surface without forcing all users to upgrade clients on the same day, while establishing a clear endpoint for maintaining legacy fields.

## 16. Practice exercise

### Prompt

You own the Pricing Spring Boot provider and two consumers:

- **Checkout Web:** C218 still in rolling deployment, C220 is the newer version.
- **Checkout Mobile:** M117/M118 remain supported, M119 is latest.
- Provider candidate P310 plans to remove `priceMinor`, keeping only `unitPriceMinor`.

Legacy Pacts require `priceMinor`; new Pacts require `unitPriceMinor`.

### Part A — List compatibility obligations

1. Tabulate each consumer version, branch, environment, deployed/released/supported status, Pact content, and reason it must or must not be verified.
2. Identify which versions **cannot be dropped from verification** simply because a newer version exists.
3. Separate the ended-support M116 case and explain why lingering telemetry from M116 does not automatically change support status.

### Part B — Pact Broker and verification

4. Write illustrative commands recording C220 deployment, M119 release, and M116 support-ended; explain real-world preconditions before running each.
5. Design selectors prioritizing production deployed/released builds alongside `main` branch, avoiding `latest`-only selection.
6. Run or simulate provider verification for P310 (new field only), noting which Pacts PASS/FAIL/missing.
7. Replace P310 with P311 (dual fields) and update the result matrix.
8. Explain how `can-i-deploy` applies to the Pricing candidate for production and when missing verification must block.
9. Explain why pending Pacts must never treat a FAIL against supported Mobile M117 as PASS.

### Part C — API evolution plan

10. Draft an expand → migrate → contract plan covering Web rolling deployment and Mobile long-lived releases.
11. Define required evidence before removing `priceMinor`: inventory, owner sign-off, support-ended records, Pact verification, and release gate.
12. Propose an approach if an enterprise customer still embeds a very old Java SDK without a published Pact.
13. Simulate rolling back Pricing to P307 after Mobile M120 has shipped; identify compatibility checks required prior to rollback.
14. Propose a tracking dashboard: supported release count, deployed version count, pairs missing verification, failing pairs, and migration progress.

**Completion criteria:** you accurately identify the legacy consumers still carrying obligations, catch the breaking change before deploy via Pact verification, record release/support lifecycles properly, and never drop backward compatibility merely because a consumer `main` branch upgraded.

## 17. Checklist before deleting a legacy API field or endpoint

- [ ] Identified all consumers calling the API, including Mobile, desktop, partners, embedded SDKs, and kiosks.
- [ ] Pacts or alternative contract evidence exist for consumers within support scope.
- [ ] Consumer versions bind to immutable builds, never using `latest` as a version.
- [ ] Branch metadata is never confused with deployed status.
- [ ] Deployment/release records for relevant environments are recorded and reconciled.
- [ ] Rolling/canary deployments preserve visibility of coexisting active versions.
- [ ] Legacy supported Mobile/desktop releases remain included in selectors.
- [ ] Evaluated partners unable to publish Pacts.
- [ ] Pending/WIP are used properly, never masking actual FAIL results.
- [ ] Provider verification executes against real implementations with isolated provider state.
- [ ] Zero mandatory version pairs are FAILING or missing evidence.
- [ ] Deprecation plan, user communication, and formal end-of-support criteria are met.
- [ ] Call `record-support-ended` only after a valid support decision.
- [ ] Checked `can-i-deploy` for the provider candidate against the target environment.
- [ ] Evaluated provider rollback and compatibility with newer consumers.
- [ ] Monitoring exists for legacy client errors alongside ability to restore the legacy field during rollout.

## Summary

**Managing legacy deployed or supported consumers** is a matter of **version lifecycles, product obligations, and compatibility evidence**, not merely retaining Git history or checking the latest Pact. In Pact Broker, distinguish infrastructure deployments of hosted services from long-lived releases of Mobile/desktop apps, and record end-of-support through clear governance. Provider verification must select Pacts genuinely relevant to environments and support policies; results bind to exact consumer/provider versions and are gated via `can-i-deploy` prior to release. For breaking API changes, the **expand → migrate → contract** strategy preserves compatibility while legacy consumers remain active, removing legacy behavior only when **evidence and approvals exist**—not because the consumer's newest build turned green.
