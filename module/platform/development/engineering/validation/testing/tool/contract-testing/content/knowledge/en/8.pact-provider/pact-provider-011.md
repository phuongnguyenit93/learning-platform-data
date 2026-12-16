# Distinguishing Local Verification Success from Broker-Stored Evidence

In Java/Spring microservices using Pact, a **provider verification** run returning `BUILD SUCCESSFUL` is good news, yet insufficient to conclude that a new provider version can safely deploy alongside active consumers. That run might only have verified contracts sitting on a developer's machine, might not have published results to Pact Broker, might lack the right provider version, or might have missed consumer versions requiring compatibility.

The core lesson is distinguishing three questions:

1. **Did verification run and pass in the current environment?** This is the test runner's execution result.
2. **Does Pact Broker store evidence that a specific provider version verified a specific Pact version?** This is a published verification result linked to identity/version.
3. **Is there sufficient evidence to deploy a service version into a target environment?** This is a compatibility decision evaluated alongside actual version states in the environment, e.g., via `can-i-deploy`.

These three questions are related yet **not equivalent**. This lesson belongs to the **Pact provider** section of automating contract testing with Pact, Pact Broker, and Spring Cloud Contract: from provider verification and contract versioning to breaking-change detection and CI/CD gates.

## 1. Context: Consumer, Provider, and Verified Contract

Suppose:

- `order-service` is the **consumer**: needs to read stock levels before accepting orders.
- `inventory-service` is the **provider**: exposes HTTP API `GET /api/stock/{sku}`.
- The consumer creates a Pact containing interactions it actually uses, then publishes the Pact to the Broker.

A representative request/response:

```http
GET /api/stock/SKU-42 HTTP/1.1
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "SKU-42",
  "availableQuantity": 5
}
```

Provider verification checks whether `inventory-service`'s implementation satisfies that interaction. In Java/Spring, the verifier can use JUnit 5, `@Provider`, `@TestTemplate`, and `PactVerificationContext` to send requests to the API and compare responses against Pact matchers.

Data flow to visualize:

```mermaid
flowchart TB
    CT[Consumer contract tests] -->|Generate contract| P[Pact contract]
    P -->|Publish consumer version| B[(Pact Broker)]
    B -->|Supply selected Pacts| PV[Provider verification in CI]
    PV -->|Send HTTP request| I[inventory-service build under test]
    I -->|Actual response| PV
    PV -->|Local PASS/FAIL| CI[CI test report]
    PV -->|Publish result + provider version| B
    B -->|Matrix: evidence by versions| G[can-i-deploy]
    G --> D[Deployment decision]
```

**Results in the CI report** and **results recorded by the Broker** reside in two separate places. Without the "publish result" branch, CI can turn green while the Broker lacks required verification records.

## 2. What Does Local Verification Success Actually Prove?

A local provider verification test can read Pacts from a folder:

```java
@Provider("inventory-service")
@PactFolder("pacts")
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class InventoryProviderPactTest {
    // @State, @BeforeEach, and @TestTemplate go here.
}
```

When the provider test runs, Pact conceptually performs:

1. Loads interactions belonging to Pacts selected for that run.
2. Prepares data for each **provider state** if required by the interaction.
3. Sends interaction requests to the provider under test.
4. Compares actual responses against expected responses per matching rules.
5. Writes pass/fail outcomes to the test runner report.

If tests pass, you can conclude **the interactions actually executed** matched the implementation, configuration, data, and Pacts used at that moment.

### Limits of Local Results

Local results **do not automatically prove**:

- Pacts used match the latest Pacts or Pacts of currently deployed consumers.
- Tests ran all interactions requiring verification; selectors or filters might narrow scope.
- The provider version in the run matches the exact commit/artifact about to deploy.
- The Broker received verification results or stored complete records.
- Other services running in staging/production are compatible with the deployable artifact.
- Databases, message brokers, networking, access control, deployment configs, and full business journeys are all sound.

For example, a developer copies an older Pact file into `pacts/`. `inventory-service` tests pass against that file, while `order-service` just published a new Pact requiring an added `reservationStatus` field. Local results remain accurate for **the old Pact**, yet offer zero evidence of compatibility with new expectations.

**Rule for reading results:** "Pass" must always pair with "pass against which contracts, with which provider build, under which configuration and data?"

## 3. What Is Evidence Stored on Pact Broker?

Pact Broker is not merely a repository for fetching Pact JSON files. The Broker links compatibility data across **participants** (consumer/provider), **versions**, and **provider verification results**.

| Data | Meaning | Example |
|---|---|---|
| Consumer participant | Service publishing communication needs | `order-service` |
| Consumer version | Build/commit version that generated the Pact | `c-7e42a1` |
| Provider participant | Service being verified | `inventory-service` |
| Provider version | Implementation version that actually ran verification | `p-19d6b3` |
| Pact content | Set of interactions and matching rules consumer expects | `GET /api/stock/SKU-42` needs numeric `availableQuantity` |
| Verification result | Provider version passed/failed against specific Pact content | `p-19d6b3` verified `c-7e42a1`'s Pact: PASS |
| Branch/version metadata | Context for selecting versions and tracking development | `main` or feature branch |
| Deployment/release record | Participant version recorded as deployed/released in an environment | `order-service c-7e42a1` in `staging` |

The Broker uses these links to build the **compatibility Matrix**. The Matrix is far more valuable than a single "tests passed" line because it reveals **which versions the evidence applies to**.

### Distinguishing Three Broker Operations

**1. Publish Pact:** consumer publishes contract content with a consumer version. This stores **expectations**.

**2. Publish provider verification result:** provider publishes execution results against the contract with a provider version. This stores **evidence of whether the implementation satisfies expectations**.

**3. Check can-i-deploy:** the system queries evidence for **the version to deploy** and **the target environment**. This performs **evidence-based compatibility evaluation**, rather than re-running provider verification itself.

A published Pact does not mean the provider verified it. Provider verification passing locally does not automatically publish itself; explicit publishing configuration must succeed.

## 4. Direct Comparison: Local PASS vs. Broker Evidence

| Criterion | Local verification PASS | Verification recorded on Broker |
|---|---|---|
| Where observed | Console, JUnit report, CI log, or IDE | Pact Broker, Matrix, and versioned query results |
| Core meaning | Test runner verified loaded interactions and passed | Broker linked verification outcome to Pact content and provider version |
| Pact source | Can be local files or Broker | Results tied to Broker-managed Pacts/versions |
| Provider identity | Configured in the running test | Exact participant/provider version recorded |
| Value for developer feedback | Very useful and usually fast | Useful for sharing evidence across pipelines/teams |
| Value for multi-service deploy decisions | Insufficient without version/environment data | Critical input for `can-i-deploy` |
| Notable risks | Stale Pact files, bad filters, zero interactions run, local env differs from CI | Wrong version published, stale results, missing Pact selectors, missing deployment records |
| Broker availability dependency | Not necessarily, if using local Pact files | Required when publishing or querying results |
| Guarantees beyond contract scope | No | No |

Broker evidence remains **contract verification evidence within the scope of executed interactions**. Storing results on the Broker does not elevate them into business-logic, performance, security, or end-to-end tests.

## 5. Provider Verification Example in Spring Boot/JUnit 5

The snippet below illustrates running verification with Pact JVM. `InventoryFixtures` is an application helper you implement against your project's repository/database; Pact source config and dependencies must align with your Pact JVM/Spring Boot versions.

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
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

@Provider("inventory-service")
@PactBroker
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class InventoryProviderVerificationTest {

    @LocalServerPort
    int port;

    @Autowired
    InventoryFixtures fixtures;

    @BeforeEach
    void setTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("SKU-42 has available stock")
    void stockAvailable() {
        fixtures.replaceStock("SKU-42", 5);
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyPact(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

Role of each component:

- `@Provider("inventory-service")` identifies the provider participant. It does not declare the provider version.
- `@PactBroker` selects fetching contracts from the Broker; you still must configure Broker URL, authentication, and selectors/version policies.
- `@SpringBootTest(RANDOM_PORT)` starts the server to test the real implementation.
- `@State` creates data conditions for interactions.
- `@TestTemplate` and the Pact extension create test runs corresponding to interactions.
- `PactVerificationContext.setTarget(...)` chooses the HTTP address the verifier calls.
- `context.verifyInteraction()` runs verification for a single interaction.

**Important:** Having `@PactBroker` and `verifyInteraction()` **does not mean results will be published successfully**. You must configure result publishing, supply the provider version, and have proper write permissions.

### Example CI Publishing Configuration

A common approach with Pact JVM is supplying system properties to the test runner:

```properties
pact.verifier.publishResults=true
pact.provider.version=p-19d6b3
pact.provider.branch=main
```

These are **example configuration properties**, not defaults to commit into source control. Version `p-19d6b3` illustrates an immutable build/commit. Real CI must derive the provider version from the artifact under test and pass that exact identity into the test run.

For results to genuinely appear on the Broker, ensure:

1. Tests load the right Pacts from the Broker per configured selectors/branch/version policy.
2. Broker URL and credentials are valid; tokens hold required permissions.
3. Provider verification finishes and produces interaction outcomes.
4. Publishing results encounters no network, HTTP, or authorization errors.
5. Declared provider version reflects **the exact verified artifact**, not a reused `"latest"` build label.

Depending on Pact JVM version and Gradle/Maven setup, exact property names, config paths, and selectors vary. Standardize a single mechanism from CI so different environments do not tag versions inconsistently.

## 6. Timeline Example: Why Local Green Is Not Enough

Suppose there are two consumer versions and two provider versions:

- `C1` = `order-service` version running in `staging`; requires field `availableQuantity`.
- `C2` = newly developed consumer version; requires `warehouseCode` in addition to `availableQuantity`.
- `P1` = old `inventory-service`; returns only `availableQuantity`.
- `P2` = new provider; returns both `availableQuantity` and `warehouseCode`.

Timeline:

| Step | Event | Conclusion you can draw |
|---|---|---|
| T1 | C1 publishes Pact to Broker | Broker knows C1's expectations; does not yet know which provider satisfies them |
| T2 | P1 verifies C1's Pact successfully, publishes PASS | Broker holds evidence P1 is compatible with C1's Pact content |
| T3 | C2 publishes new Pact adding `warehouseCode` | New expectations exist; P1 is unverified against them |
| T4 | Developer runs P2 locally with C1's Pact and gets PASS | P2 satisfies C1's Pact **in that local run** |
| T5 | Developer has not published P2's result, or has not verified C2's Pact | Broker **lacks evidence P2 satisfies C2** |
| T6 | P2's CI verifies required Pacts and publishes result with exact version | Broker starts holding compatibility evidence for P2 against verified Pacts |
| T7 | Pipeline queries `can-i-deploy` for P2 into `staging` | Broker checks P2 against consumer versions recorded in staging |

Practical takeaways:

- At T4, **P2 green locally with C1** does not prove P2 satisfies **C2**.
- If staging still runs C1, compatibility for P2 → staging must evaluate against versions in the **target environment**, not blindly assume the latest Pact across all branches.
- If C2 is about to deploy alongside P2, evaluate the corresponding version plan in your chosen rollout order.
- A stored PASS for P1 does not apply to P2; provider versions must match.
- If P2's published result covers only C1 interactions, the Broker still lacks evidence for C2's Pact.

The difference is not that local tests are "less real" than Broker tests. The difference lies in **the ability to identify, share, and cross-reference exact evidence with versions requiring decisions**.

## 7. can-i-deploy: Reading Evidence Against the Target Environment

`can-i-deploy` uses compatibility data inside Pact Broker to help answer: **"Does this participant version have enough compatibility evidence against related participant versions in the queried environment?"**

Illustrative Pact Broker CLI syntax:

```bash
pact-broker can-i-deploy \
  --pacticipant inventory-service \
  --version p-19d6b3 \
  --to-environment staging
```

This example is illustrative; real usage requires Broker URL, authentication, and accurate versions/environments. This command **does not re-run** JUnit tests or generate new evidence. It queries results already known to the Broker.

Three cases to distinguish:

1. **Matching PASS evidence exists:** queried versions have compatible verification outcomes in the Matrix; the contract gate may permit deployment, assuming no conflicting constraints from related participants.
2. **FAIL evidence exists:** an interaction was not met by the provider, so the deployment decision must treat it as an incompatibility signal.
3. **Missing evidence or unreliable environment data:** the Broker cannot infer PASS merely because a developer saw a green terminal; the outcome may be unknown/ineligible depending on data and gate policy.

**Missing evidence does not mean the provider is broken**. It means there is insufficient trustworthy data to confirm compatibility with the queried versions. The safe strategy is adding verification and publishing under the right version, rather than bypassing the gate.

### Why Record Deployments?

Without knowing which consumer version runs in staging, the Broker cannot accurately answer whether `P2` is compatible with **versions actually in staging**. After deployment succeeds, the pipeline can record the deployment:

```bash
pact-broker record-deployment \
  --pacticipant inventory-service \
  --version p-19d6b3 \
  --environment staging
```

This command demonstrates **recording that deployment occurred**. Record only after deployment actually finishes per workflow; it **does not deploy artifacts itself**. Release tracking may also be needed for participants not deployed as continuously running services.

Proper workflows keep deployment records updated for **all relevant participants**, not only the inventory provider, so `can-i-deploy` evaluates meaningfully.

## 8. Separating Three Gates in CI/CD

Pipelines can organize three distinct gates:

```mermaid
flowchart TD
    A[Provider commit] --> B[Build + unit/business tests]
    B --> C[Provider verification]
    C --> D{Selected interactions<br/>verified successfully?}
    D -->|No| F[Check mismatch / state / target]
    D -->|Yes| E[Publish verification result<br/>provider version]
    E --> H{Broker recorded<br/>exact version?}
    H -->|No| J[Fix auth/URL/version/CI]
    H -->|Yes| K[can-i-deploy for staging]
    K --> L{Compatibility evidence<br/>meets criteria?}
    L -->|No| M[Run missing verification or fix contract]
    L -->|Yes| N[Deploy]
    N --> O[Record deployment]
```

Gate A — **Execution:** the test runner genuinely runs required interactions; outcomes appear in test reports.

Gate B — **Publication:** the Broker receives results with exact Pact content and provider version; check for connection or write-permission failures.

Gate C — **Deployment compatibility:** `can-i-deploy` relies on the Matrix and current environment state. Final decisions may also depend on integration tests, security, infrastructure checks, and release approvals.

Never use "provider test passed" as an umbrella label for all three gates. When something fails, know precisely whether it occurred during **verification**, **publishing**, or **compatibility evaluation**.

## 9. Misleading States

### 9.1. Local PASS, Publishing Disabled

CI runs JUnit successfully against Pacts fetched from the Broker, yet `pact.verifier.publishResults` is disabled. Results appear in the test report, while **the Broker does not receive verification results**.

Fix: enable publishing on the proper CI job with write permissions, attach the provider version, and confirm the Broker recorded the result.

### 9.2. PASS Tagged with Wrong Provider Version

CI for commit `p-19d6b3` publishes results under `main-latest` or an old version `p-a41b77`. The Broker holds a PASS record, yet it fails to prove the new artifact is compatible.

Fix: use an immutable version matching the tested artifact, such as commit SHA or unique build ID, and pass **that exact identifier** to `can-i-deploy` and deployment recording.

### 9.3. PASS Against an Unsuitable Pact Set

Provider CI verifies only Pacts from the latest `main` branch, missing an older consumer in production or a new consumer about to deploy. Evidence exists, yet **covers the wrong version combinations**.

Fix: configure consumer version selectors aligned with version support and environments; monitor actual verified interaction counts and inspect the Matrix for remaining relevant versions.

### 9.4. PASS When Zero Interactions Executed

A misconfigured loader/filter can cause zero interactions to be loaded or executed. Some test setups display a green build simply because zero test failures occurred.

Fix: treat **verified interaction count and identity** as critical operational telemetry. Configure pipelines to fail when expected interactions are missing. Never equate "no errors" to "verified."

### 9.5. Pending/WIP Pacts Keep CI Green

In Pact Broker workflows, **pending pacts** and **WIP pacts** allow introducing new/unsupported contracts into verification without blocking provider pipelines over uncoordinated consumer changes.

You can encounter:

- The verifier runs the new interaction and detects **FAIL**.
- Because the Pact is pending under active rules, **the overall provider build status may stay successful**.
- Published verification results still record that the interaction **has not passed**.
- The consumer version needing the new feature **cannot be deemed compatible** merely because provider CI is green.

Inspect **individual Pact/interaction results and pending status**, not just the job exit code. Pending is a change-coordination mechanism, not a stamp saying an incompatibility is fixed.

### 9.6. Published Provider Verification FAIL

A FAIL record on the Broker remains useful evidence: it shows a specific provider version **does not satisfy** a specific Pact. Publishing failures gives teams visibility into compatibility risks and gives `can-i-deploy` data to reject incompatible combinations.

Never "erase" failure records by publishing a green result from an older build. Fix implementation/contracts through coordinated workflows, re-run, and publish results for the right new version.

## 10. Controlling Versions and Contract Sources

A clear versioning strategy is a prerequisite for meaningful Broker evidence.

### Consumer Version

- Every consumer build creating or confirming contracts must have a consistent version identifier.
- When Pacts change, publish under the matching consumer version; avoid accidentally overwriting an immutable version with different content.
- Branch metadata helps select contracts for verification, yet **branches do not replace versions**.
- Record deployed or released consumer versions so combinations compare accurately.

### Provider Version

- Provider version ties to **the implementation running tests**, not to Pact JSON or local environments.
- When releasing an artifact, reference the exact identifier verified and published.
- Shifting tags like `latest` are poor references for durable evidence.
- If a job verifies one build yet deploys another, even on the same branch, contract evidence does not cover the deployed artifact.

### Pact Sources and Selectors

Pact provider tests can read from `@PactFolder` locally or `@PactBroker` in pipelines. Each serves different needs.

- **Local files:** handy for development, debugging, and Broker-free runs. Evidence is not stored in the Matrix on its own.
- **Broker:** enables selecting published Pacts and sharing verification results across teams/pipelines.
- **Selectors:** govern which Pact versions require verification (main branch, deployed versions, WIP contracts, or others per team strategy). Wrong selectors degrade verification value even when matchers work properly.

Do not frame "local" and "Broker" as two accuracy levels of matcher logic: the same implementation and Pact yield the same match outcomes. The real difference lies in **data management, version scope, and shared evidence**.

## 11. How Does Broker Evidence Relate to Breaking Changes?

Suppose `inventory-service` changes:

```json
{
  "sku": "SKU-42",
  "availableQuantity": 5
}
```

to:

```json
{
  "sku": "SKU-42",
  "stock": 5
}
```

Current consumers still read `availableQuantity`. If provider verification actually executes that Pact, the verifier must detect the missing expected field. Two outcomes follow:

1. **Results not published:** the provider team sees a CI/local FAIL, yet consumer teams and deployment gates lack new records showing which provider version failed which Pact.
2. **Versioned results published:** the Broker records FAIL for the Pact/provider version pair. Deployment evaluation rejects incompatible combinations; teams can fix the provider or schedule consumer migration.

A safe rollout approach lets the provider keep both old and new fields during transition, consumers update readers and publish new Pacts, and the old field is dropped only after consumer versions needing it are retired. Broker evidence helps coordinate **independent release ordering** by version.

However, a PASS record does not prove stock counts are business-accurate or PostgreSQL runs cleanly in production. Contract tests must pair with business tests, database/message integration tests, and E2E/smoke tests on critical journeys.

## 12. Workflow from Developer Machine to Staging

### Step 1 — Developer Gets Local Feedback

The developer runs provider verification with a reproducible Pact, prepares provider state, and reads clear mismatches. The goal is fast endpoint fixes and immediate feedback while coding.

Details to track: which Pact was used, which interactions ran, and which provider version is under test.

### Step 2 — Consumer Publishes Expectations

Consumer CI runs Pact consumer tests, then publishes Pacts with consumer versions. When API dependencies change, updated contract versions are published to the Broker for provider verification.

### Step 3 — Provider CI Selects Relevant Pacts

Provider CI downloads Pacts per selectors covering supported consumer versions. The job starts the provider in a test environment with stable fixtures and runs verification.

Useful operational telemetry: Pact count, interaction count, selected Pact contents/consumer versions, PASS/FAIL statuses, and provider build identity.

### Step 4 — Provider CI Publishes Results

After verification, the job publishes results with provider version and branch metadata. If Broker connectivity fails or permissions are lacking, treat it as an **evidence-publishing failure**, not as sufficient just because the test runner exited green.

### Step 5 — Pre-Deployment Compatibility Gate

The pipeline runs `can-i-deploy` with the provider version slated for deployment and target environment. If compatibility data is missing, add missing verifications or fix version-selection policy; never project local PASS onto the whole system.

### Step 6 — Deploy and Record

After deployment actually completes, update deployed version state on the Broker. This ensures future `can-i-deploy` queries compare against actual running participant versions.

### Step 7 — Post-Deployment System Checks

Run necessary smoke/E2E or infrastructure checks: gateway routes, credentials, databases, Kafka, health checks, and key business flows. This provides supplemental evidence outside the Matrix.

## 13. Diagnosing Differences Between Local, CI, and Broker

| Symptom | Questions to ask | Resolution |
|---|---|---|
| Local PASS, CI FAIL | Are Pacts, provider states, target configs, and implementation versions identical? | Compare verification inputs, fixtures, and versions; fix environment drift |
| CI PASS, Broker has no results | Is publishing enabled, provider version supplied, token permitted, and network healthy? | Inspect publish logs and Broker config |
| Broker shows PASS yet can-i-deploy blocks | Which version holds that PASS? What else runs in target env? Are interactions unverified? | Inspect Matrix, versions, selectors, and deployment records |
| Provider build green while new Pact FAILS | Is a pending/WIP policy active? | Read per-verification results; resolve interaction before deploying dependent consumer |
| PASS on old Pact, FAIL on new Pact | Has provider not yet met consumer change, or is selection wrong? | Coordinate provider/consumer upgrades and re-test |
| Broker results appear under old version | Did CI pass the wrong version or reuse a version? | Synchronize artifact IDs across verify/publish/deploy |
| Provider PASS in CI yet production fails | Is this a contract, business-logic, or config/infra bug? | Run integration/smoke/E2E tests, inspect logs and environments |
| Zero test invocations seen | Did the Pact loader/selector return any interactions? | Add checks verifying verified contract/interaction counts |
| Broker rejects publish | Issue with token, TLS, URL, permissions, or outage? | Fix connection config; keep secrets out of source/test reports |

### Concrete Investigation Example

Scenario: A merge request for `inventory-service` shows green, yet `can-i-deploy` reports insufficient evidence for `staging`.

Step-by-step troubleshooting:

1. Open the provider verification report and confirm which interactions actually executed.
2. Check whether the job uses `@PactFolder` or `@PactBroker`, and which source selectors fetch from.
3. Verify the provider version uploaded by the job matches the exact artifact about to deploy.
4. Check that result publishing is enabled and the Broker received and stored results for exact Pact content.
5. Check which consumer versions staging is recorded as currently running.
6. If Pacts remain unverified or results failed, run verification against the exact missing version.
7. Re-run the compatibility gate once the Broker holds complete data; never bypass the gate solely because local tests passed.

This traces the **evidence pipeline**: test runner, storage system, then deployment decision gate.

## 14. Common Misconceptions

**"Pact Broker stores Pacts, so it automatically knows the provider passed."** False. Publishing a Pact only stores consumer-published expectations. The Broker needs verification results to know which provider version satisfied which contract content.

**"Using `@PactBroker` automatically publishes results."** False. The annotation only configures the contract source; publishing results requires publishing options, version metadata, and write permissions.

**"Green local tests are enough to run `can-i-deploy`."** Insufficient if the Broker lacks corresponding verifications. Deployment gates must rely on stored evidence tied to the queried versions.

**"One PASS on the Broker means every provider build is compatible."** False. Results apply strictly to the verified Pact content and provider version; you cannot extrapolate from P1 to P2 merely because participant names match.

**"Verifying only the latest Pact is always enough."** Not necessarily. Older running consumers may still rely on old structures. Selector policies must cover relevant versions in environments.

**"Green provider CI means every interaction PASSED."** Not always true. Selectors may fail to load expected interactions, or pending/WIP pacts may prevent build failure from reflecting detailed interaction results.

**"Broker evidence replaces integration tests and E2E."** False. It focuses on contract compatibility; databases, Kafka, gateways, authorization, performance, and business rules still need dedicated tests.

## 15. Acceptance Checklist for Provider Verification Evidence

Before trusting a "verified" outcome for release, answer every question below:

| Question | Acceptance signal |
|---|---|
| Who is the provider under verification? | `@Provider` matches the provider participant in Pacts |
| Where do Pacts come from? | Pact source clearly configured; selectors pick supported consumer versions |
| Were interactions actually verified? | Report displays executed interactions, not just build status |
| Which provider implementation ran? | Specific version/artifact; HTTP target matches the started server |
| Is test data trustworthy? | Provider states prepared and isolated per interaction |
| Did the Broker receive results? | Result publishing completed; Broker holds records under exact provider version |
| Are there FAIL or pending results to address? | Detailed per-Pact reports reviewed; not looking solely at exit codes |
| Which environment is receiving deployment? | Target environment and relevant participant versions known to Broker |
| Did the compatibility gate evaluate? | `can-i-deploy` queried with exact version and environment |
| Was state updated post-deployment? | Deployment/release recorded accurately once rollout completed |
| Are non-contract risks tested? | Business/infrastructure/smoke/E2E tests in place |

**Closing takeaway:** local verification PASS is **evidence that a single run matched loaded Pacts**. Verification results stored on Pact Broker are **evidence queryable by contract content and provider version**. Only by combining that evidence with relevant consumer versions and the target environment does `can-i-deploy` gain a sound compatibility basis for deployment decisions. All three layers of information must remain intact throughout Java/Spring pipelines to catch breaking changes before they cause integration failures.
