# Fetching Contracts to Verify From the Broker

In Java/Spring microservice systems, a provider like `inventory-service` may serve multiple consumers and multiple active application versions simultaneously. When running Pact provider verification, the challenge is not merely "downloading a Pact JSON file" but **fetching the exact set of contracts that the provider version slated for release must satisfy**.

Pact Broker is where consumers publish contracts with identities and versions. The provider uses the Broker to select and fetch relevant Pacts, run verification against the current implementation, and optionally publish results back to the Broker. That evidence helps detect integration-breaking changes and inform deployment decisions in CI/CD.

This lesson belongs to the **Pact Broker** section of the Java/Spring contract testing curriculum. The goal is to clearly understand **how to fetch contracts requiring verification from the Broker**, design version-selection strategies, configure Pact JVM provider tests, handle contract-fetching failures, and connect Pact selection with `can-i-deploy`.

## 1. Why Is "Fetching the Right Pact" More Important Than "Fetching the Latest Pact"?

Suppose `inventory-service` provides an inventory API for two consumers:

- `order-service`: creates orders; needs `sku` and `availableQuantity`.
- `catalog-service`: displays products; needs `sku`, `availableQuantity`, and `lastUpdated`.

An older version of `order-service` is still running in production. Meanwhile, a new development branch of that service switched to reading the `remainingQuantity` field. If the provider verifies only the latest contract on the new branch, it may inadvertently break the `order-service` version serving users.

Example of two representative contracts:

**Running consumer:**

```http
GET /api/stock/SKU-42

HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "SKU-42",
  "availableQuantity": 5
}
```

**In-development consumer:**

```http
GET /api/stock/SKU-42

HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "SKU-42",
  "remainingQuantity": 5
}
```

A provider returning only `remainingQuantity` can satisfy the new contract yet fail the old consumer. Therefore, the right question is:

> Given the **provider version under test** and the **consumer versions still relevant**, which Pact contents must the Broker provide for verification?

"Latest" is a property of sorting/selection order, **not evidence that the version is running in the target environment**.

## 2. Data Concepts to Understand Before Fetching Pacts

A published Pact contains more than requests and responses. A Broker-backed workflow requires distinguishing the following concepts.

| Concept | Example | What is it used for? |
|---|---|---|
| Consumer participant | `order-service` | Identifies the party owning communication expectations |
| Provider participant | `inventory-service` | Identifies the party providing the API or messages |
| Consumer version | `c-71a2d9` | Knows which consumer build published the Pact |
| Provider version | `p-83bd10` | Links the implementation that ran verification with the result |
| Pact content | Interaction `GET /api/stock/SKU-42` | Contains what the provider must satisfy |
| Branch | `main`, `feature/stock-v2` | Selects contracts by development stream |
| Environment | `staging`, `production` | Knows which participant version is deployed in that environment |
| Verification result | PASS/FAIL per Pact and provider version | Determines whether the provider version satisfies a specific Pact |
| Consumer version selector | Selects main branch, deployed/released, matching branch, etc. | Decides **which Pacts are fetched for verification** |

### Two Version Dimensions That Must Not Be Mixed

- **Consumer version** belongs to the Pact creator. It answers: "Which client version requires communication per this contract?"
- **Provider version** belongs to the tested implementation. It answers: "Which provider build passed/failed verification?"

When **fetching Pacts**, selectors usually search **consumer versions** per policy. When **publishing results**, the provider must declare its exact **provider version**. One does not substitute for the other.

One Pact content can be republished unchanged by multiple consumer versions. The Broker may leverage duplicate content in its storage/matrix model; therefore, look at both **involved version identities** and **contract content**, not just counting downloaded JSON files.

## 3. Flow From Fetching Contracts From the Broker to Provider Verification

```mermaid
flowchart TD
    C1[order-service CI] -->|Publish Pact + consumer version| B[(Pact Broker)]
    C2[catalog-service CI] -->|Publish Pact + consumer version| B
    P[Provider CI: inventory-service] --> S[Select consumer version selectors]
    S -->|Query Broker| B
    B -->|Matching Pacts| L[Pact loader]
    L --> V[JUnit 5 provider verification]
    V --> T[Provider state + HTTP target]
    T --> A[Real inventory-service in test]
    A --> R[Actual response]
    R --> V
    V -->|Publish result + provider version| B
    B --> G[can-i-deploy by environment]
```

Separated responsibilities:

1. **Consumer CI** generates Pacts via consumer tests and publishes them to the Broker with consumer versions.
2. **Provider CI** identifies consumer versions needing support and configures matching selectors.
3. **Pact loader** queries the Broker to retrieve contracts targeting the specified provider.
4. **Verifier** runs interactions, prepares provider states, sends requests to the real implementation, and compares responses.
5. **Broker** can receive verification results by provider version when publishing is enabled.
6. **Compatibility gate** evaluates results against relevant participant versions in the target deployment environment.

**The Broker is not an HTTP mock server for provider tests**, nor is it the HTTP target to which the verifier sends business requests. The Broker supplies **contracts to verify**; the verification target is typically the provider running on `localhost` or a controlled test endpoint.

## 4. Using @PactBroker in Pact JVM With JUnit 5

For Java/Spring provider verification, declare the Pact source with `@PactBroker` instead of `@PactFolder`.

Example test structure:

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
@PactBroker(url = "https://pact-broker.example.invalid")
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class InventoryProviderBrokerTest {

    @LocalServerPort
    int port;

    @Autowired
    InventoryContractFixtures fixtures;

    @BeforeEach
    void configureTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("SKU-42 is available")
    void stockAvailable() {
        fixtures.setAvailableQuantity("SKU-42", 5);
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyPact(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

This is an **illustrative skeleton**: `https://pact-broker.example.invalid` is a dummy URL to replace with the real Broker; dependencies, authentication, consumer version selector policies, and the `InventoryContractFixtures` helper must be configured per project. The example uses common Pact JVM JUnit 5 and Spring Boot structures; exact option names may vary by library version.

### Meaning of the Annotations

- `@Provider("inventory-service")`: identifies the provider to verify; must match the provider name in published Pacts.
- `@PactBroker(...)`: declares the Pact source as the Broker rather than a local directory.
- `@SpringBootTest(RANDOM_PORT)`: starts a Spring Boot HTTP instance on a random port.
- `@LocalServerPort` and `HttpTestTarget`: tell the verifier where business requests must be sent.
- `@State`: seeds data for each precondition requested by interactions.
- `@TestTemplate` with the Pact extension: generates test invocations for loaded interactions.
- `context.verifyInteraction()`: executes verification of the current interaction.

**Two distinct addresses must not be confused:**

| Address type | Function | Example |
|---|---|---|
| Broker URL | Where Pacts are read and results published | `https://pact-broker.example.invalid` |
| Provider HTTP target | Where Pact requests are sent to verify implementation | `http://localhost:<random-port>` |

If the Broker URL is wrong, provider tests may fail to download contracts. If the HTTP target is wrong, tests may download the right Pacts yet fail to connect to the provider. These are **two distinct error classes**.

### How Do @PactFolder and @PactBroker Differ?

`@PactFolder("pacts")` reads Pacts from local files placed in the test environment. `@PactBroker` reads contracts published by consumers and enables version-selection policies, convenient for multi-team CI/CD.

You can use `@PactFolder` to reproduce an issue locally, bearing in mind copied files can become stale. For pipelines ensuring compatibility across independently deployed applications, the Broker is usually the better evidence source.

## 5. Rules for Selecting Consumer Versions Are the Heart of Fetching Pacts

A provider may see dozens of consumer versions on the Broker. There is no need to verify every version in unbounded history; nor should you arbitrarily verify only one "latest" version.

Pact Broker supports selecting **consumer versions** based on metadata such as branch and deployment/release status. In the Pact JVM ecosystem, these selectors are commonly configured through mechanisms like `consumerVersionSelectors` and `@VersionSelector`, or equivalent settings in your library version.

### Common Selection Strategies

| Strategy | Meaning | When useful? | Risk if used alone |
|---|---|---|---|
| **Main branch** | Pacts from consumer versions matching each consumer's main branch | Detecting changes preparing to merge/release on main | May miss older consumers still deployed |
| **Deployed or released** | Pacts of consumer versions currently deployed or marked released | Protecting consumers currently in use | May not check new consumer changes on main yet |
| **Matching branch** | Pacts from a consumer branch matching the provider branch under test | Coordinating API changes across feature branches | Does not replace protecting running versions |
| **A specific branch/tag** | Targets a tagged/branched group of consumer versions | Projects using branch conventions or legacy tags | "Latest tag" may not reflect environments |
| **A specific consumer version** | Pins a Pact to reproduce a bug or run controlled release testing | Debugging and reproducing mismatches | Does not cover other consumers automatically |
| **Relevant WIP Pacts** | Adds new contracts awaiting provider support per Broker mechanism | Bringing changes into verification early | May include unaccepted mismatches; do not rely solely on overall exit code |

**Common useful policy pattern:** verify Pacts from the **main branch** for fast feedback on new changes, while also verifying Pacts of **deployed/released consumer versions** to preserve backward compatibility.

The exact policy depends on release cadence and backward-compatibility requirements of the product. For providers used by many teams or slow-upgrading clients, protecting released versions is especially critical.

### Expressing Selectors by Intent

Before writing annotations/configuration, teams should express the policy in plain words:

```text
Provider: inventory-service

Fetch Pacts from:
  1. Consumer versions on main branch.
  2. Consumer versions currently recorded as deployed/released.
  3. Eligible WIP Pacts if the workflow wants early feedback.

On a coordinated feature branch:
  4. Optionally add Pacts of matching branch.
```

This is a **policy description**, not a Pact JVM config format you can copy and run directly. When translating to `@VersionSelector`, use attributes supported by your **current Pact JVM/Pact Broker versions**. Do not assume every branch/environment attribute exists in older library versions.

## 6. Selection Example With Multiple Consumers and Versions

Suppose the Broker holds:

| Consumer | Version | Branch or status | Contract with inventory |
|---|---|---|---|
| `order-service` | `o-101` | Deployed in production | Needs `availableQuantity` |
| `order-service` | `o-104` | Latest main branch | Also needs `warehouseCode` |
| `order-service` | `o-106` | Feature branch `feature/stock-v2` | Uses `remainingQuantity` |
| `catalog-service` | `c-210` | Deployed in production | Needs `sku`, `availableQuantity` |
| `catalog-service` | `c-214` | Latest main branch | Also needs `lastUpdated` |

New provider `inventory-service p-305` is slated for production deployment. If it fetches only the two latest main versions (`o-104` and `c-214`), the provider may skip checking against `o-101` and `c-210` currently serving users.

A reasonable verification set, depending on organizational policy, may be:

- `o-101` and `c-210`: to protect deployed consumers.
- `o-104` and `c-214`: to catch changes on main early.
- `o-106`: added only when coordinating that feature rollout or when WIP/branch policy requests it.

When Pacts share identical content, the system can avoid redundant verification runs for duplicate copies of the same content; even so, **compatibility evidence must remain linkable to the relevant consumer versions**. Never rely solely on a lower-than-expected interaction count as proof that contracts are missing; inspect selector evaluation and selected versions.

### From Selecting Pacts to Action on Mismatch

Suppose provider `p-305` drops `availableQuantity` and returns only `remainingQuantity`. Verification of `o-106` may pass, but verification of `o-101` and `c-210` will detect incompatible responses if contracts still require the old field.

A controlled fix is for the provider to retain both the old and new fields during a transition period. Once consumers needing the old field have upgraded and are no longer supported, the team can consider removing the old field based on actual deployment status.

**Fetching the right Pacts is a measure to detect breaking changes before rollout, not merely a test setup step.**

## 7. Branch, Tag, and Environment Are Not the Same Concept

Three concepts are frequently used interchangeably by mistake:

**Branch** represents the development stream of a participant version, e.g., `main` or `feature/stock-v2`. Main branch is useful for catching new expectations, not a record of "currently running."

**Tag** is metadata labeling a version by convention. Some legacy projects use tags like `prod` or `master` to select Pacts. Tags can serve as a release convention, but should not automatically be treated as official deployment records without a reliable update process.

**Environment** is where a participant version is actually recorded as deployed or released, e.g., `staging` and `production`. Recording deployments/releases helps the Broker answer compatibility questions for **versions relevant to the target environment**.

The differences are clear in this table:

| Question | Required information |
|---|---|
| Which contract did the consumer push to main? | Branch/version metadata |
| Which consumers are actually still running in production? | Deployment records or appropriate released info |
| Want to test coordinating two feature branches? | Matching branch or explicit selector |
| Want to ensure the new provider does not break existing consumers? | Pacts of deployed/released consumer versions |
| Want to decide if P can deploy to staging? | Verification result matrix and staging participant version state |

In CI/CD, separate two actions: **selecting Pacts for provider verification** and **evaluating deployment with `can-i-deploy`**. Both use version metadata, yet answer two different questions.

## 8. Configuring Broker Connection and Secure Authentication

To fetch Pacts over the network, the test runner needs at minimum:

- Correct Broker URL including HTTP/HTTPS scheme and base path (if any).
- Read permission for required Pacts.
- Broker-compatible authentication credentials (e.g., token when supported by Broker).
- Consumer version selectors or policy-based Pact selection settings.
- Network connectivity from CI environment, including DNS, proxy, and TLS certificate trust.
- Consistent conventions for participant names, branch names, and versions.

An illustrative set of environment variables for a pipeline:

```text
PACT_BROKER_BASE_URL=https://pact-broker.example.invalid
PACT_BROKER_TOKEN=<secret-provided-by-ci>
PROVIDER_NAME=inventory-service
PROVIDER_VERSION=p-305
PROVIDER_BRANCH=main
```

These are **illustrative conventional variable names** for pipeline design, not a claim that Pact JVM automatically reads all of them. Map them to the properties/annotations/runner configs supported by the Pact JVM version in use.

### Security Rules

1. Store real tokens in **CI secrets/secret manager**, never in source code, Pact JSON, test reports, or logs.
2. Least privilege: consumer jobs need Pact publish permission; provider jobs need Pact read permission and verification result publish permission if using a shared token compatible with Broker rules.
3. Use HTTPS and verify certificates. Do not disable TLS verification just to bypass CA configuration errors in CI.
4. Avoid printing full request headers containing tokens when enabling debug logging.
5. When the Broker is unreachable, fail the Pact-fetch step clearly instead of silently running with an unknown-version cache and marking the result as deployment evidence.
6. Avoid hardcoding a single local URL/token inside test classes if pipelines run across multiple environments. Configuration should come from the job and be logged enough for reproducibility.

An HTTP `401` or `403` from the Broker is a **Broker access error**, distinct from an HTTP `401`/`403` returned by the provider during a verified interaction.

## 9. Distinguishing Fetching Pacts, Verifying Pacts, and Publishing Results

Three stages can fail independently.

### Stage A — Fetching Pacts From the Broker

Task: identify provider and selected consumer versions, query the Broker, retrieve contracts and required metadata.

Success indicator: expected Pacts/interactions are loaded for the verifier to execute.

Common errors: wrong Broker URL, authentication failure, no matching Pacts, misconfigured version selectors, blocked network/TLS.

### Stage B — Verifying Provider Implementation

Task: put provider into provider states, send Pact requests, check HTTP status/headers/body or produced messages.

Success indicator: each interaction is verified against the defined implementation and fixtures.

Common errors: wrong endpoint/target, missing fixture data, response violating contract, mapper/serializer bugs.

### Stage C — Publishing Results to the Broker

Task: publish PASS/FAIL verification results under the exact provider version (and branch metadata if used by workflow).

Success indicator: the Broker holds verification results applicable to the verified Pact content and provider version.

Common errors: publishing not enabled, read-only token, wrong provider version passed, network drop during write.

| Stage | Is Broker needed? | What is not yet proven |
|---|---|---|
| A: Fetch Pacts | Yes | That the provider satisfies the Pacts |
| B: Verify | Uses fetched Pacts; target is provider | That results are stored on Broker |
| C: Publish | Yes | That all versions/environments can deploy |

**Do not equate "reading Pacts succeeded" with "provider verification PASSED."** Likewise, a JUnit command exiting cleanly does not prove result publishing succeeded if the pipeline does not check the Broker write step.

## 10. Zero Pacts Selected: A Scenario That Must Be Caught Explicitly

An operational risk is a provider build turning green while actually **executing zero interactions**. This can happen when:

- The name in `@Provider` does not match the provider participant name.
- The Broker has no Pacts yet for a new provider.
- Selectors only target a branch with no valid consumer versions.
- Deployed/released records have no entry for the environment.
- Consumer name filters accidentally exclude required consumers.
- Test template/extension is misconfigured and generates no invocations.

Not every "no Pacts found" case yields the same exit code across all runner versions. Therefore, **never draw conclusions from a standalone `BUILD SUCCESSFUL` status**.

A useful CI policy:

1. Define upfront at least **which consumers** must have contracts with the provider.
2. Observe the actual list of Pacts/interactions loaded.
3. Distinguish "intentionally has no consumers" from "should have consumers yet selector returned empty."
4. If the pipeline requires contract evidence before deployment, never silently pass when the interaction count is `0` outside explicitly approved cases.
5. Record tested participant/version identities in reports so reproduction does not depend on later Broker state.

Also check when provider verification fetches only a **subset** of consumers: having executed tests does not mean the policy-mandated Pact set was covered.

## 11. Pending Pacts and WIP Pacts: Fetching More Without Blocking Development

When a consumer publishes a new Pact requiring `warehouseCode`, the current provider might not support it yet. If provider CI immediately FAILS as soon as the consumer opens a feature branch, teams can become blocked from evolving independently.

Pact Broker and Pact verifiers offer **pending pacts** and **WIP pacts** mechanisms to aid collaboration:

- **Pending**: verification results of new Pacts not yet supported by the provider are reported truthfully, yet may not fail the *overall provider build result* under the active pending policy.
- **WIP**: allows pulling new Pacts not yet covered by standard selectors into verification early, per configured policy and timeframe.
- Once the provider is updated to satisfy it, a PASS result is published, moving the consumer closer to deployability.

Key point: **pending does not turn a FAIL verification into PASS**. In the Broker, evidence that the provider does not yet satisfy the contract must still be examined. Consumers depending on the new change cannot conclude "safe to deploy" merely because the overall provider pipeline is green.

Example:

| Status | Provider CI | Compatibility outcome |
|---|---|---|
| Supported Pact, verification PASS | Green | Compatibility evidence for verified combination/version |
| New pending Pact, verification FAIL | May stay green under pending mechanism | **No PASS evidence yet** for consumer needing new feature |
| Required Pact, not pending, verification FAIL | Usually fails | Provider must fix or coordinate controlled change |
| Pact unselected due to wrong selector | May show few or no tests | Must not be treated as compatible just because no errors occurred |

Pending/WIP configuration must match Pact Broker and Pact JVM versions. Do not invent policy by ignoring test failures or altering contract expectations just to go green.

## 12. How Do Provider Version Selectors Differ From can-i-deploy?

Names can cause confusion: configuring `consumerVersionSelectors` in provider verification decides **which contracts enter the test run**. Calling `can-i-deploy` asks the Broker whether **specific versions have sufficient compatibility evidence in the target deployment environment**.

Example: new provider `inventory-service p-305` preparing for staging:

**First**, provider CI uses selectors to fetch Pacts from consumer versions needing support, runs verification, and publishes results under `p-305`.

**Next**, the pipeline can query:

```bash
pact-broker can-i-deploy \
  --pacticipant inventory-service \
  --version p-305 \
  --to-environment staging
```

This illustrates Pact Broker CLI syntax; Broker URL and valid authentication are needed. `can-i-deploy` **does not fetch Pacts to rerun provider verification again**. It evaluates stored compatibility data.

After deployment succeeds, the pipeline can record the running version:

```bash
pact-broker record-deployment \
  --pacticipant inventory-service \
  --version p-305 \
  --environment staging
```

Recording a deployment is **not a deployment operation**: invoke it only once actual deployment has finished. These records help subsequent compatibility evaluations know which versions remain in use.

### Situations Where can-i-deploy Cannot Permit Deployment Yet

- Provider `p-305` verified only `order-service`'s Pact on main, while staging runs another consumer version lacking matching evidence.
- Verification ran locally without publishing results.
- Provider CI published results under `p-304` due to a wrong environment variable.
- A required Pact has a FAIL result, even if pending kept overall CI green.
- Deployment records do not accurately reflect the environment or relevant participant versions.

In those cases, the solution is to **supply/correct the evidence or environment data**, not bypass the gate just because tests looked green.

## 13. Example Java/Spring Pipeline From Contract to Deployment

A workflow can be organized as follows:

```mermaid
flowchart TD
    A[Provider commit] --> B[Unit/business/integration tests]
    B --> C[Select consumer versions to support]
    C --> D[Fetch Pacts from Broker]
    D --> E{Expected Pacts/interactions sufficient?}
    E -->|No| F[Diagnose source, selectors, version]
    E -->|Yes| G[Start Spring Boot and provider states]
    G --> H[Verify each Pact interaction]
    H --> I{Per-interaction result}
    I -->|FAIL| J[Inspect mismatch; pending/WIP if applicable]
    I -->|PASS| K[Publish verification result]
    J --> K
    K --> L{Broker received right provider version?}
    L -->|No| M[Fix publish auth/version/network]
    L -->|Yes| N[can-i-deploy by environment]
    N --> O{Sufficient compatibility evidence?}
    O -->|No| P[Resolve incompatibility / missing evidence]
    O -->|Yes| Q[Deploy]
    Q --> R[Record deployment]
```

The arrow from FAIL to publishing in the diagram emphasizes that **incompatible results are also valuable to record**; it does not mean skipping build-blocking policies or deploying anyway. Overall handling depends on pending policy, CI rules, and deployment conditions.

A checklist of responsibilities for the provider job:

| Step | What to record |
|---|---|
| Identify provider | Exact participant name, immutable provider version |
| Connect to Broker | Broker URL, authentication method, access status |
| Select Pacts | Selector set, selected consumer versions / Pact contents |
| Verify | Interaction count, provider states, target, detailed PASS/FAIL |
| Publish | Broker received results under the right provider version |
| Evaluate deploy | Participant version, environment, Matrix state |
| Record deployment | Actual deployed/released version |

Do not hardcode tokens or use `latest` as the provider version when publishing results. A good version is typically a commit SHA or immutable build artifact ID.

## 14. Handling Common Errors When Fetching Pacts From the Broker

### 14.1. Cannot Connect to Broker

**Symptoms:** timeout, DNS error, TLS handshake failure, or connection refused before interactions start.

**Check:** URL, proxy, CA trust, DNS, network policy, Broker service health. Do not edit provider endpoints or Pact matchers because the error is in the contract-fetching phase.

### 14.2. Broker Returns 401 or 403

**Symptoms:** test loader is unauthorized to access Pacts.

**Check:** token from CI secret, read permissions, token expiration, and Broker authentication configuration. Never print tokens in logs or commit tokens into source to quick-test.

### 14.3. Broker Responds, Yet Returns No Pacts for Provider

**Symptoms:** tests generate no invocations, or logs report no matching Pacts.

**Check:** `@Provider` name, provider name published by consumers, consumer version selectors, branches, deployment/release metadata. Do not assume "no Pacts" means the service has no consumers.

### 14.4. Fetching Only Latest Pact Yet Missing Old Consumers

**Symptoms:** verification green, yet after deploy old consumers fail response parsing.

**Check:** whether selectors include deployed/released consumer versions. Add backward-compatibility policy instead of verifying exclusively main/latest.

### 14.5. Fetched the Right Pact, Yet Provider Returns Mismatch

**Symptoms:** interaction starts; verifier receives wrong status, header, field name, or type.

**Check:** implementation, provider state, JSON serialization, and API evolution approach. This is a **verification** error, not a Pact-fetching error.

### 14.6. Tests Pass, Yet Broker Shows No Results

**Symptoms:** console green, Matrix lacks results for new provider version.

**Check:** is result publishing enabled, does URL/token have write permission, does passed provider version match the artifact, did the job check for publish errors.

### 14.7. Pending Pact Keeps Build Green Despite Unmet Interaction

**Symptoms:** detailed report shows FAIL while overall CI reports success.

**Check:** pending/WIP mechanism, published verification status. Do not confuse green exit code with every Pact being supported by the provider.

### Quick Triage Table

| Clue | Layer to check first | Action |
|---|---|---|
| Cannot resolve Broker host | Network/DNS | Check URL and CI connectivity |
| HTTP 401/403 from Broker | AuthN/AuthZ | Check token/permissions |
| Only 0 interactions | Source and selectors | Check provider name and version policy |
| Missing production consumer Pact | Deployed/released strategy | Fix selectors and record environment |
| HTTP 404 returned by provider during verify | Target/route/fixture | Check request and provider states |
| Body mismatch | Implementation vs Pact | Check backward compatibility |
| No result on Matrix | Publish verification | Check provider version / write permission |
| `can-i-deploy` unconfirmed compatibility | Version/environment/verification | Check missing results or FAIL |

## 15. Isolating Data When Verifying Fetched Pacts

Once the right contracts are fetched, the provider must handle each interaction under repeatable conditions.

Suppose one Pact requires `SKU-42 exists with availableQuantity = 5`, while another requires `SKU-42 is out of stock`. If both interactions share the same test database without resetting fixtures, results can depend on execution order.

Requirements:

- Define `@State` matching the exact provider state name in the Pact; state describes **preconditions**, not a replacement for matchers.
- Prepare isolated fixtures per interaction; ensure committed data is visible when tests hit an HTTP server on another thread.
- Use isolated namespaces/IDs if provider verification runs in parallel; prevent one test from mutating another test's data.
- Distinguish failures caused by provider state failing to seed data from actual responses failing the contract.
- Isolate out-of-scope external dependencies with fakes/test containers appropriate to the evidence goal.
- Never let provider verification write to or call production services.

Data isolation does not belong directly to the Pact-fetching step, yet significantly impacts result interpretation: **the right Pact + wrong state still yields a failed verification that does not reflect true incompatibility**.

## 16. HTTP Pacts and Message Pacts Are Fetched by the Same Versioning Principles

The Broker can store contracts for both HTTP request/response and asynchronous communication, e.g., `order-service` emitting `order.created` for `notification-service`.

For **HTTP Pacts**, provider verification sends requests recorded in the Pact to an HTTP target and compares actual responses.

For **message Pacts**, the provider is usually asked to **produce a real message from producer code**, after which the verifier compares payload/metadata with consumer expectations; targets and setup differ from HTTP verification.

Even so, **fetching contracts from the Broker** asks the same questions:

1. Which consumer participant published the Pact?
2. Which consumer version needs support?
3. Does the provider participant name match the Pact?
4. Do version selectors protect deployed consumers?
5. Are verified results published under the right provider version?

Do not assume a message Pact is sent as an HTTP request to a controller. The Broker only manages contracts; verification mechanics depend on interaction type.

## 17. Coordinating With Spring Cloud Contract

In the Java/Spring ecosystem, **Spring Cloud Contract** also enables describing contracts and generating provider-side tests or consumer stubs. However, Pact Broker and `@PactBroker` are mechanisms specific to the Pact flow.

A team using Spring Cloud Contract may distribute **versioned stub artifacts** via a repository/stub runner, whereas a team using Pact publishes **consumer-driven Pacts** to the Broker and uses provider version selectors with the Matrix.

Points to align regardless of tool choice:

- Consumers and providers have clear names/versions.
- Contracts are fetched from the authoritative source reproducibly.
- Real implementations are verified against contracts needing support.
- CI distinguishes test execution results, evidence publication, and deployment decisions.
- Active older consumers are not ignored when APIs evolve.
- Business/infrastructure tests continue protecting areas outside contract scope.

Do not mix `@PactBroker` into a Spring Cloud Contract test expecting it to fetch stubs by Spring Cloud Contract rules; the two toolchains have different configurations, artifacts, and verification workflows.

## 18. Practice Exercise: Designing a Pact-Fetching Policy

Consider the scenario:

- `order-service o-101` runs in production, requiring `availableQuantity`.
- `order-service o-104` on main additionally requires `warehouseCode`.
- `catalog-service c-210` runs in staging, requiring `availableQuantity`.
- `inventory-service p-305` prepares to deploy to staging and then production.

### Task 1 — Decide the Set of Pacts to Fetch

For the provider preparing to deploy, select at least Pacts of consumer versions active in relevant environments. If the team wants early feedback on new expectations on main, include Pacts of consumer versions on main.

**There is no single selector valid for every organization.** Specify target environments, still-supported versions, synchronized rollout policies, and branch rules.

### Task 2 — Predict Outcome if Provider Removes Old Field

If `p-305` returns only `remainingQuantity`, Pacts of consumers still needing `availableQuantity` must show mismatches when verification runs. The provider can maintain compatibility by keeping the old field during a transition period.

### Task 3 — Distinguish Three Check Outcomes

1. Broker fetched Pacts successfully.
2. Provider version `p-305` verified PASS against selected Pacts.
3. Broker has enough evidence for `can-i-deploy` to permit deploying to staging.

You need evidence for **all three** before concluding the contract gate is satisfied. If step 1 succeeds yet step 2 fails, do not infer provider compatibility. If step 2 passes locally yet step 3 lacks results, publish under the right version and check environment records.

### Task 4 — Investigating When CI Reports 0 Interactions

Do not tweak Pacts just to pass. Inspect participant names, contract source, selectors, deployed/released status, and test extension configuration. When `order-service` and `catalog-service` Pacts are expected, 0 interactions is a signal to investigate.

## 19. Checklist Before Concluding All Required Contracts Were Fetched

| Question | Indicator needed |
|---|---|
| Is the provider name in tests accurate? | `@Provider` matches provider participant in Pact |
| Is the Broker URL accurate? | HTTPS connection and authentication succeed |
| Does CI have read access to contracts? | Valid token, no secret leaked in logs |
| Is there a version selection policy? | Main branch, deployed/released, and other selectors chosen intentionally |
| Are deployed consumers protected? | Pacts of still-relevant consumer versions are covered |
| Are new contracts checked early? | Main/WIP/matching branches considered per strategy |
| Do loaded Pacts match expectations? | Consumer names, versions, and interaction counts observed |
| Are false-green 0-interaction runs prevented? | Pipeline detects when expected Pacts are missing |
| Does verify target the real provider? | Appropriate HTTP/message target, deterministic provider state data |
| Are results published? | Broker records verification under immutable provider version |
| Does `can-i-deploy` check the right environment? | Gate queries exact participant version and target environment |
| Are contract verification limits understood? | Business tests, DB/Kafka integration tests, and smoke tests added as needed |

**Remember:** "Fetching contracts to verify from the Broker" is not just configuring `@PactBroker` and downloading JSON. It means **selecting the exact consumer versions the provider must keep supporting**, loading the right interactions, verifying the real implementation, publishing results under the right provider version, and using that evidence in CI/CD decisions. When selection strategies reflect real development branches and deployment environments, Pact Broker fulfills its role of preventing integration-breaking changes across Java/Spring services.
