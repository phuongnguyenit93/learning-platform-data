# Distinguishing Compatible, Incompatible, and Insufficient Evidence Results

A Java/Spring pipeline runs `pact-broker can-i-deploy` and returns a result disallowing deployment. The development team sees the red signal and immediately concludes: “The consumer changed the contract; the provider is no longer compatible.” That conclusion, however, can be wrong. There are at least three very different possibilities:

1. The provider was verified against **the right contract content** and **the right version**; all required interactions passed: **compatibility evidence exists**.
2. The provider was verified against the right contract and has an **actual mismatch**: **incompatibility evidence exists**.
3. No appropriate verification result exists yet, deployed versions are unknown, or the pipeline did not supply sufficient data: **insufficient evidence to conclude**.

Both cases 2 and 3 can stop a deployment gate, yet **the next action is not the same**. Case 2 requires fixing the interaction or coordinating versions; case 3 requires adding verification, metadata, or checking infrastructure. Modifying application code to “fix” case 3 can introduce new bugs without addressing the root cause.

This lesson belongs to the **Compatible Deployment** chapter of the `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING` module. The practical context is consumer-driven contract testing using Pact JVM on Java/Spring, publishing Pacts to Pact Broker, verifying providers, managing versions/branches/environments, comparing with Spring Cloud Contract, and integrating results with CI/CD.

**Objectives after this lesson:** read compatibility evidence by consumer/provider version pair; distinguish a **verified FAIL** from **UNKNOWN due to missing data**; and decide accurately when deployment is allowed, when the product must be fixed, and when pipeline evidence must be completed.

## 1. Three States Are Three Conclusions About Evidence

First, distinguish the **technical compatibility conclusion** from the **deployment orchestration decision**.

| Conclusion | What evidence exists? | Should it deploy automatically? | Next step |
|---|---|---|---|
| **Compatible** | Verification succeeded for relevant contracts and versions | May pass the **compatibility gate**; still must pass other gates | Deploy exact artifact/version, record deployment |
| **Incompatible** | Verification ran and confirmed a mismatch on a relevant contract | **No** | Analyze mismatch, fix provider/consumer, or coordinate rollout |
| **Insufficient evidence** | Missing verification result, wrong version, missing deployment record, or unable to evaluate | **No** under fail-closed policy | Complete evidence; do not arbitrarily alter contracts |

These three labels are **a mental model for reading results**, not a promise that every Pact Broker CLI version prints the exact three words `COMPATIBLE`, `INCOMPATIBLE`, `UNKNOWN`. The tool may display “yes/no” answers, query errors, or reasons for missing results depending on version, API, and configuration. When analyzing, always read **verification details and the matrix** instead of guessing from an exit status code alone.

### 1.1. “Cannot Deploy” Does Not Mean “Incompatible”

A gate command returning an unfavorable result may be caused by:

- Pact B genuinely failing when provider P2 handles the request.
- Pact B never having been verified by P2.
- The provider verifying yet forgetting to publish results back to the Broker.
- The publish job recording results under the wrong provider version P1.
- The Broker not knowing which consumer/provider versions are running in production.
- The CLI failing to reach the Broker or the token lacking permissions.
- Provider CI selecting `main` pacts while omitting pacts of deployed consumers.

These situations lead to **different remediations**. Never lump all of them into “breaking change”.

## 2. The Unit of Evaluation Is a Relationship Between Versions

A feature is not “compatible” in an absolute sense. Compatibility must be tied to:

- **Consumer application version**: which consumer build is requesting communication.
- **Pact content**: interactions, requests/responses, metadata, and matching rules declared by that consumer.
- **Provider application version**: which provider build is tested.
- **Verification result**: evidence that the provider version satisfies the relevant pact.
- **Target environment**: which application versions will coexist after deployment.

Illustrative example:

```text
Consumer: checkout-service
Consumer app version: c200
Pact content: B
Provider: pricing-service
Provider app version: p310
Verification for B against p310: ?
Target environment: production
```

You cannot answer “can c200 deploy?” without knowing **the pricing version in production** or lacking verification evidence for the required version pair.

### 2.1. One Pact May Be Linked to Multiple Consumer Versions

`checkout@c199` and `checkout@c200` may produce the same pact content A, even though c200 has new UI/logging code. Two consumer builds sharing identical communication needs do not allow replacing **consumer application version** with an arbitrary string. You must still record which pact c200 uses and which version was built/deployed.

### 2.2. A Provider Version Does Not Have a “Global Pass”

`pricing@p310` may pass `checkout@c200`'s pact yet fail `invoicing@i80`'s pact. If both checkout and invoicing are running in production, **you cannot conclude p310 is safe to deploy just because one consumer passes**.

The conclusion scope must cover **the set of relationships actually relevant to the target environment**.

## 3. How Does Pact Broker Gather Evidence?

Fundamental flow:

```mermaid
flowchart LR
    C[Consumer Pact tests] -->|Publish pact + consumer version| B[Pact Broker]
    B -->|Select relevant pact versions| P[Provider verification]
    P -->|Publish result + provider version| B
    B -->|Compatibility matrix| G[can-i-deploy gate]
    D[Recorded deployments / releases] --> B
    G --> R{Proceed to target environment?}
```

**Consumer step:** `checkout-service` runs Pact tests with the real client adapter, generates a pact, and publishes it under the exact consumer build version.

**Provider step:** `pricing-service` fetches relevant pacts (via selectors), starts the provider with deterministic test state, calls the real HTTP target, and publishes results under **the exact provider build version**.

**Deployment step:** the pipeline asks the Broker whether the application version intended for deployment is compatible with relevant application versions **present or to be present** in the target environment. To answer, the Broker needs sufficient verification and deployment/release metadata matching the workflow.

No step can be replaced by writing a “Pact passed” line into a CI log and expecting the Broker to know automatically.

### 3.1. Pact Content Differs from Application Version

Example table:

| Consumer version | Pact content | Provider version | Verification |
|---|---|---|---|
| `checkout@c199` | A | `pricing@p309` | PASS |
| `checkout@c200` | A | `pricing@p309` | PASS per valid evidence/association |
| `checkout@c201` | B | `pricing@p309` | FAIL |
| `checkout@c201` | B | `pricing@p310` | No result yet |
| `checkout@c201` | B | `pricing@p311` | PASS |

Rows only illustrate relationships; do not speculate on how the Broker reused results internally. What matters is that **the pair c201/p310 is currently UNKNOWN**, even though p310 may have passed A or had no tests run at all.

## 4. COMPATIBLE Result: When Is Evidence Sufficient?

A “compatible” conclusion is well-founded when:

1. The consumer version is identified and linked to the exact pact content generated by consumer tests.
2. The provider version identifies the exact artifact/build fed into verification.
3. The provider actually verified **the relevant interactions** using an appropriate Pact verifier.
4. A **PASS** result is recorded and traceable in the Broker or an equivalent supported compatibility workflow.
5. The selected pact set covers the consumer versions that must be supported in the target environment.
6. Deployment metadata is sufficient to identify partners that will run alongside the candidate version.

Example:

```text
checkout@c201 needs Pact B
production currently runs pricing@p311
pricing@p311 verified Pact B: PASS
Broker knows deployed pricing@p311 in production
can-i-deploy checkout@c201 to production: compatible
```

The conclusion is bounded: **the application pair satisfies the interactions described by pact B**, based on recorded evidence. It must not be interpreted as:

- All checkout/pricing business logic is bug-free.
- Production Kafka brokers, Redis, or databases definitely work.
- Performance, availability, security, or data migrations are guaranteed.
- Every API endpoint not in the pact is compatible.
- Every consumer without a pact has been accounted for.

**Contract compatibility is an important condition, not an absolute proof of whole-system correctness.**

### 4.1. Must Provider Verification Run Every Time a Consumer Has a New Version?

If `c202` uses **the same pact B** as `c201`, some Broker workflows can recognize identical content to avoid redundant verification or link equivalent evidence. Still, never manually assign PASS to a version by guessing “same commit probably means identical”. Rely on the result the Broker and CLI actually report for the target version pair.

Conversely, **a new provider build** needs its own compatibility basis: a serialization bug in `pricing@p312` can break pact B even though `p311` previously passed.

## 5. INCOMPATIBLE Result: Verification Showed a Mismatch

When the provider verifier runs the exact pact and receives an actual response that **fails to satisfy** matching rules, we have evidence of incompatibility **for that interaction**.

Example consumer expectation:

```http
POST /v1/quotes
Content-Type: application/json

{"sku":"SKU-42","quantity":2}
```

And expected response:

```http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "quoteId": "Q-100",
  "currency": "VND"
}
```

New provider returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "Q-100",
  "currency": "USD"
}
```

If the pact requires exact `status=201`, field `quoteId`, and `currency="VND"`, the provider response has three mismatches: wrong status, missing field, and wrong currency value. **This is a concrete contract error**, not “no data to evaluate”.

### 5.1. Mismatches Must Be Diagnosed Before Concluding Root Cause

A verification failure can be produced by:

- The real provider making an incompatible behavior change.
- The consumer pact expecting something wrong compared to actual needs.
- Incorrect provider state setup causing the response to take a different branch.
- Authentication, tenant, clock, or fixtures not properly prepared.
- Test target pointing to the wrong port/service.
- Test schema/serializer config differing from production.

**Categorization by result nature:** the verifier recording fail is an unsuccessful result. **Root-cause analysis:** determine whether it is a genuine breaking change or a faulty test harness. Never alter expected pacts arbitrarily just to turn FAIL into PASS.

### 5.2. Remediation When a Genuine Breaking Change Is Confirmed

If an old consumer still requires `quoteId`, the provider cannot simply delete the field and deploy immediately. Options:

1. **Preserve backward compatibility:** continue returning `quoteId` during the transition period.
2. **Release a new API version:** add `/v2/quotes` while keeping `/v1/quotes` for old consumers.
3. **Coordinate consumer rollout:** upgrade consumers to read the new schema, verify relevant pacts, and only then drop the old behavior.
4. **Negotiate the contract:** if the consumer genuinely no longer needs the field, update consumer code/tests and publish a new pact under a new version.
5. **Enforce a compatibility gate:** block the failing provider version from entering environments with un-upgraded old consumers.

You cannot turn a mismatch into “compatible” merely by setting `pending=true`, ignoring test failures, or forcing CI exit code 0.

## 6. INSUFFICIENT EVIDENCE Result: Unable to Evaluate Is Neither PASS Nor FAIL

The insufficient-evidence state arises when **no applicable verification result exists for the current decision**.

Example:

```text
checkout@c201 uses Pact B
production runs pricing@p310
pricing@p310 has verified Pact A: PASS
pricing@p310 has never verified Pact B
```

You cannot conclude pricing@p310 fails to satisfy B. It might have supported the new field all along. Yet you cannot assume it will satisfy B either. **The right conclusion is unknown** for this pair; running provider verification against B resolves it.

### 6.1. Common Sources of Missing Evidence

| Symptom | Missing or wrong data | Appropriate remediation |
|---|---|---|
| New pact published yet provider has not run | Verification result for new content | Run provider verification |
| Provider test PASSes locally, unseen by Broker | Result not published | Enable publishResults, check token/version |
| Provider result recorded under different version | Wrong build/version mapping | Fix pipeline metadata, re-verify/publish exact version |
| Consumer publishes with `version=main` repeatedly | Non-immutable application version | Use exact commit/build identity |
| Target environment lacks deployment records | Running partners unknown | Record deployment/release under exact version |
| Provider selects wrong pact selector | Deployed or matching branch pacts skipped | Fix selector policy |
| Broker CLI fails authentication | Cannot query compatibility | Restore connectivity/auth; never infer compatibility |
| Verification times out when test DB is unready | Test did not complete reliably | Fix infrastructure and rerun |
| Provider verifies only latest consumer | Old consumer still in production omitted | Select appropriate deployed/released pacts |
| Pact build contains random examples | Contract content changes non-deterministically | Stabilize test data and republish exact identity |

Avoid claiming that **every tool error appears as “unknown” in the Broker**. A network error may cause the CLI to fail before returning a compatibility status. As far as the team's decision goes, it remains **insufficient evidence to deploy**, not a verification mismatch.

### 6.2. Thinking Pattern When Result Is Missing

```text
No PASS/FAIL seen for exact version pair and pact
                |
                v
Can currently running / candidate versions be identified?
    +-----------+------------+
    |                        |
   No                       Yes
    |                        |
Fix deployment          Has provider verified that pact?
metadata                   +----------+----------+
                           |                     |
                          No                    Yes
                           |                     |
                      Run verifier        Check publish result,
                                          version, Broker URL/selectors
```

The “run verifier” step must use the corresponding provider build. Never take a differently named artifact and publish results under the desired version.

## 7. Same Red Signal, Three Different Investigations

Suppose the checkout pipeline is ready to deploy `c201`. The gate disallows proceeding. The team must ask:

**Question A: Is there an applicable FAIL verification result?**

If yes, read the interaction mismatch, provider logs, and provider state. This is the **contract investigation** track.

**Question B: Is there an applicable PASS verification result, yet environment metadata is missing?**

If yes, read deployment history, version mappings, and deployment/release records. This is the **metadata investigation** track.

**Question C: Could data not be retrieved due to Broker network/auth errors?**

If yes, inspect pipeline infrastructure, credentials, and bounded retries. This is the **evaluation system operations** track, not a breaking change.

A brief triage table:

| Observation | Initial classification | Should the pact be edited? |
|---|---|---|
| `quoteId` missing in actual body, exact pact under evaluation | Genuine mismatch | Only edit pact if consumer requirement is validly adjusted |
| No verification for new provider version | Insufficient evidence | No |
| New pact not yet pulled by provider | Insufficient evidence | No |
| Provider state failed to create SKU, HTTP returned 404 | Verification failed due to potentially faulty fixture | Fix setup first |
| CLI cannot reach Broker | Unable to evaluate | No |
| PASS with version pair in production | Compatibility evidence exists for that pair | No need to edit for compatibility reasons |

## 8. Distinguishing Test Execution Results from Deployment Compatibility Results

Three output types are easily conflated:

1. **Consumer Pact test PASS:** the consumer can talk to the Pact mock server per declared interactions. It **does not prove** the real provider satisfies them.
2. **Provider verification PASS:** the tested provider build/version satisfies the selected pact interactions. It **does not automatically know** deployed partners in any environment.
3. **`can-i-deploy` YES for target environment:** the Broker has sufficient info to conclude the candidate version is compatible with the application versions that must be evaluated in that environment, per policy/workflow.

A pipeline can have:

```text
Consumer Pact tests: PASS
Provider verification of Pact B by p310: PASS
can-i-deploy checkout@c201 to production: cannot determine
Reason: production provider deployment not recorded / wrong version mapping
```

This is not a contradiction. The first two layers answer “did the tests run?”, whereas the deployment layer needs to know **which coexisting version pair those tests apply to**.

### 8.1. “Green Provider Build” Does Not Mean Every Pact PASSed

Provider CI may also include unit tests, integration tests, pending pacts, and special rules. A successful build status does not guarantee:

- All pacts were selected.
- All interactions PASSed.
- All results were published back to the Broker.
- All deployed consumers were evaluated.

Distinguish **the overall CI job status** from **each contract's verification result**.

## 9. Pending Pacts: Build Allowed to Proceed, Yet Mismatch Remains a Mismatch

Pact Broker/provider verifiers support a pending pacts mechanism in certain workflows. The idea: a consumer newly publishes an expectation that the provider is not yet obligated to satisfy immediately; the provider pipeline can record verification failure without blocking all provider development.

**Key warnings:**

- Pending is a **responsibility-coordination and build-failure policy mechanism**, not a matcher that turns a failing result into PASS.
- A verification mismatch against a pending pact is still a real failure.
- Never use `pending` as evidence for `can-i-deploy` on an incompatible application version pair.
- When the consumer version needs to enter production, the compatibility gate must still be satisfied by relevant evidence.

Example:

```text
checkout@c202 publishes new Pact C
pricing@p311 currently does not satisfy C
Provider verification C: FAIL
Pact C considered pending for provider build workflow
Provider build may continue according to policy
can-i-deploy checkout@c202 with pricing@p311: NOT compatible
```

Do not say “CI is green so C is compatible”; you can only say CI **is not yet forced** to block the provider build for a pending failure during coordination.

### 9.1. WIP Pacts and Selectors Do Not Create Evidence by Themselves

Some Broker configurations can select WIP pacts for early detection of new requirements. That expands the set of verified pacts—it **does not give unexecuted pacts automatic results**. More selectors or complex policies do not substitute for publishing the exact provider version.

## 10. Branch, Environment, and Deployed Versions Determine the Evaluation Set

Never ask “did the latest Pact on `main` PASS?” and use that to decide every deployment.

Consider:

```text
checkout@c100 deployed production -> Pact A
checkout@c110 on main (not deployed) -> Pact B
pricing@p220 deployed production
pricing@p230 candidate for production
```

When considering deploying **pricing@p230** to production, what matters is whether p230 satisfies **the consumer versions supported in production**, such as c100/Pact A and other consumers. Pact B on main may be verified to catch changes early, yet does not automatically replace A.

When considering deploying **checkout@c110**, you must know which provider version is actually running in production and whether it satisfies Pact B.

### 10.1. Illustrative Matrix

| Consumer and pact | pricing@p220 | pricing@p230 |
|---|---|---|
| checkout@c100 / A | PASS | PASS |
| checkout@c110 / B | FAIL | PASS |
| invoicing@i50 / D | PASS | UNKNOWN |

Suppose production currently has checkout c100 + invoicing i50 + pricing p220.

- **Deploy checkout c110 while pricing remains p220:** incompatible if verification B/p220 FAILs.
- **Deploy pricing p230 while invoicing i50 still runs:** **insufficient evidence** because D/p230 is UNKNOWN.
- **After verifying D/p230 PASS:** evidence for the running consumers is finally sufficient per this table.
- **Deploy checkout c110 after pricing p230 is deployed:** B/p230 PASS evidence exists; continue checking the right target environment and other gates.

### 10.2. Rollout Order Can Make a Migration Safe

A migration often requires an intermediate step:

1. The new provider supports **both old and new contracts**.
2. Verify the new provider against pacts of running consumers and relevant future pacts.
3. Deploy the new provider, record deployment.
4. Let the new consumer run `can-i-deploy` against the current environment.
5. Deploy the new consumer, record deployment.
6. Once no old consumers need support, consider dropping the old behavior in a subsequent release.

If the order is reversed and the consumer deploys before the provider supports the new contract, the compatibility gate must block.

## 11. Application Versions Must Be Immutable to Avoid False Results

`checkout-service` may be built multiple times from a single Git commit, as may `pricing-service`. If Pact Broker receives version `main` or `latest` for every CI run, evidence ceases to be trustworthy.

Example:

```text
Build consumer c101 -> Pact A -> publish under version "main"
Build consumer c102 -> Pact B -> publish under version "main"
```

Version `main` does not identify an immutable artifact. If the Broker or pipeline sees A and B attached to the same version string, asking “is version main in production compatible?” becomes ambiguous.

Use an immutable identity like a sufficiently long commit SHA combined with a build ID if needed:

```text
checkout-service@sha-a1b2c3-b1002 -> Pact B
pricing-service@sha-d4e5f6-b2030 -> verified Pact B PASS
```

Pact **content identity** remains separate. Two different consumer application versions can use the same Pact B. Do not change the application version merely because publishing had to be retried on **the exact same artifact**; likewise, never keep an old version when rebuilding produces a different artifact per version policy.

### 11.1. Identical Pact Content Does Not Prove a New Provider Build Is Compatible

If `pricing@p230` PASSed Pact A, and then the provider rebuilds into `pricing@p231` from similar code, never assume p231 automatically PASSes. Test profiles, dependencies, serializers, or code behavior can change. Rely on verification evidence and valid Broker recognition/inheritance mechanisms—never copy PASS into the matrix manually.

## 12. Java/Spring Example: Consumer Pact Expresses Real Requirements

Suppose `checkout-service` calls `pricing-service` to create a quote. A simple production adapter:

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

    QuoteResponse requestQuote(QuoteRequest request) {
        return http.post()
            .uri("/v1/quotes")
            .contentType(MediaType.APPLICATION_JSON)
            .accept(MediaType.APPLICATION_JSON)
            .body(request)
            .retrieve()
            .body(QuoteResponse.class);
    }
}
```

The Pact consumer test must actually invoke `PricingClient` against the Pact mock server; do not merely describe JSON while bypassing the client.

An illustrative Pact DSL:

```java
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "pricing-service")
class PricingClientPactTest {

    @Pact(consumer = "checkout-service")
    RequestResponsePact quotePact(PactDslWithProvider p) {
        return p
            .given("SKU-42 can be quoted")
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
                    "quoteId", "^Q-[0-9]+$", "Q-100"
                )
                .numberType("amount", 250000)
                .stringValue("currency", "VND"))
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "quotePact")
    void callsRealAdapter(MockServer server) {
        PricingClient client = new PricingClient(server.getUrl());

        QuoteResponse result = client.requestQuote(
            new QuoteRequest("SKU-42", 2)
        );

        assertEquals("VND", result.currency());
    }
}
```

Illustrative example: imports, Pact DSL overloads, Pact specification, Spring `RestClient` (Spring Framework 6.1+), and JUnit 5 extensions must match library versions in the project. `integerType("quantity", 2)` checks integer type, not necessarily exact quantity 2 in every matcher; if the consumer requires exact 2, use an appropriate matcher.

If the consumer ran PASS against Pact mock server, **you cannot yet conclude** any pricing provider satisfies it. Provider verification is required.

## 13. Java/Spring Example: Only Provider Verification Creates Compatibility Evidence

A provider verification can start Spring Boot on a random HTTP port:

```java
@Provider("pricing-service")
@PactBroker(
    url = "https://pact-broker.example.test"
)
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
@ActiveProfiles("contract-test")
class PricingProviderPactVerificationTest {

    @LocalServerPort
    int port;

    @Autowired
    PricingContractFixtures fixtures;

    @BeforeEach
    void configureTarget(PactVerificationContext context) {
        context.setTarget(
            new HttpTestTarget("localhost", port)
        );
    }

    @State("SKU-42 can be quoted")
    void skuCanBeQuoted() {
        fixtures.upsertQuotableSku(
            "tenant-test", "SKU-42", 10
        );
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

In a real project, imports, Pact Broker credentials, selectors, provider state fixtures aligned with JWT/tenant handling, and result publishing settings are needed. `PricingContractFixtures` here is an illustrative component, not a built-in Pact class.

**Pitfall to avoid:** mocking the very service/serializer producing the HTTP response and claiming the real provider is compatible. When controllers/services must validate quote processing, fixtures should let them run for real against a database or clearly bounded outbound fakes.

### 13.1. Four Outcomes When Running the Same Test

| Observation in provider verification | Reasonable conclusion |
|---|---|
| Returns `201` with expected fields, PASSes and publishes for exact version | Compatibility evidence exists for the verified pact |
| Returns `200`, misses `quoteId`, recorded FAIL by verifier | Fails this contract; investigate mismatch |
| Test fails to start due to datasource error | Incomplete verification evidence; fix test infrastructure |
| Test PASSes yet result only exists in local logs, absent from Broker | Provider has local PASS, yet **Broker deployment gate may still lack evidence** |

### 13.2. Faulty Fixtures Can Produce a Misleading FAIL

If state `SKU-42 can be quoted` fails to create data or the transaction has not committed, the HTTP request returns `404` while the pact expects `201`. The verifier sees a mismatch and fails, yet the cause may belong to **test setup**. Fix the fixture, verify DB/tenant/cache, and rerun before treating it as product incompatibility.

Conversely, never use the excuse “fixture might be wrong” to ignore a mismatch without proving it.

## 14. Pact Broker CLI: Read Step by Step Instead of Looking Only at Exit Code

An illustrative workflow with properly managed environments:

### 14.1. Consumer Publishes Pact

```bash
export PACT_BROKER_BASE_URL="https://pact-broker.example.test"
export PACT_BROKER_TOKEN="<CI_SECRET>"
export CONSUMER_VERSION="c201-8fd0a1"

pact-broker publish ./pacts \
  --consumer-app-version "$CONSUMER_VERSION" \
  --branch main
```

Publish only **the Pact artifact just generated successfully by consumer tests**. Keep tokens in a CI secret manager; never commit credentials or print tokens to logs.

### 14.2. Provider Verification and Publishing Results

Provider CI uses Pact JVM to fetch pacts from the Broker, verify, and publish results under the provider application version being built. Common properties belong to the `pact.verifier.publishResults` and `pact.provider.version` group; verify exact property names/configurations against your actual Pact JVM version instead of copying from documentation for a different version.

What to verify after this step: the Broker knows whether **provider version p311** verified **pact content B** with PASS or FAIL. If the result does not appear, never infer compatibility from CI logs.

### 14.3. Pre-Deploy Compatibility Check

```bash
pact-broker can-i-deploy \
  --pacticipant checkout-service \
  --version "$CONSUMER_VERSION" \
  --to-environment production
```

Meaning: ask about the compatibility of **a specific application version** with relevant partner versions in production.

Read the full output to distinguish:

- Is there a verification FAIL for the pair under evaluation?
- Is any verification missing?
- Does the Broker know deployed versions?
- Was there an authentication/network error preventing the query from completing?

**Never rely on exit code alone to state specifically whether it is “incompatible” or “unknown”**, because result and error encoding depends on CLI/runtime version. However, for a deployment gate, any case that has not proven compatibility must stop under fail-closed policy.

### 14.4. Record Deployment After Successful Rollout

```bash
pact-broker record-deployment \
  --pacticipant checkout-service \
  --version "$CONSUMER_VERSION" \
  --environment production
```

Record **the exact version actually deployed**, not the latest commit in Git or another build on the same branch.

Example syntax relies on common Pact Broker CLI usage; command capabilities, environment choices, and record-deployment/release must be checked on your pinned tool version. **Never record a deployment before deployment actually succeeds** just to “populate the matrix with data”.

## 15. Selecting Appropriate Pacts: The Most Overlooked Cause of UNKNOWN

Provider CI might successfully verify the “latest on main” pact, while production runs an older consumer version on a release branch. Skipping the old pact can leave deployment compatibility evidence missing.

Pact groups commonly worth considering:

- Consumer versions **deployed/released** in environments requiring support.
- Consumer pact **latest on main** to catch new changes early.
- Pacts of **matching branch** when two teams develop in parallel.
- WIP/pending pacts when the workflow is configured appropriately.

Selectors are **policies for finding contracts to verify**, not results themselves. If selectors omit invoicing@i50's Pact D from provider verification, you cannot claim p230 supports invoicing merely because “provider Pact tests ran”.

### 15.1. Avoid Inferring from “Latest” Alone

`latest on main` answers what the current development branch requires, **not necessarily** what deployed consumer versions require. Different environments and rollout strategies demand separate metadata.

### 15.2. Deployed/Released Data Must Be Updated

If a pipeline deploys provider p311 successfully yet fails to record the deployment, the Broker may still see p310 in production. A subsequent `can-i-deploy checkout@c201` may check the wrong pair. Fix **deployment recording**, not matchers or APIs.

## 16. When One Provider Serves Multiple Consumers

Suppose `pricing-service` is used by two applications:

- `checkout-service@c201` needs Pact B, where `POST /v1/quotes` returns `201`.
- `invoicing-service@i50` needs Pact D, where `GET /v1/tax-rates` returns `200` and `currency="VND"`.

Provider candidate `pricing@p312` yields:

```text
Pact B with checkout@c201: PASS
Pact D with invoicing@i50: FAIL
```

Conclusions:

- Compatibility evidence exists with **checkout/c201**.
- Incompatibility evidence exists with **invoicing/i50**.
- If both must be supported in the target environment, **provider p312 is not yet safe to deploy there**.

If D **has not been verified yet**, the status with invoicing is **UNKNOWN**, not FAIL. Still, the deployment decision stops because full compatibility has not been proven.

### 16.1. Distinguishing Aggregated Three States

For a candidate application version V and required set of partner versions:

```text
If ALL required pairs have valid PASS evidence
    -> COMPATIBLE per contract checks

If THERE EXISTS a required pair with FAIL evidence
    -> INCOMPATIBLE for that pair
       (while other pairs may simultaneously be UNKNOWN)

If NO FAIL is seen yet, but one or more pairs lack appropriate evidence
    -> INSUFFICIENT EVIDENCE / UNKNOWN
```

This is a **conceptual business-analysis rule**, not the internal algorithm or official output format of Pact Broker. When both FAIL and UNKNOWN occur, **report both causes** so nothing needing work is missed; deployment remains blocked.

## 17. Do Not Confuse Failure Axes: Mismatch, Fixture, Broker, and Environment

A pragmatic troubleshooting table:

| Signal | First check | Expected diagnosis | Immediate decision |
|---|---|---|---|
| HTTP status mismatch | Actual response, controller, exception handler | Contract incompatibility or wrong test config | Stop deploy; investigate |
| JSON field type mismatch | Jackson/DTO and matching rules | Producer changed wire format | Stop; fix code/contract validly |
| Missing provider state | `@State` name, fixture, DB commit | Test setup failure | Stop; fix fixture |
| Pact not found | Consumer publish results and selectors | Missing contract artifact | Stop; publish/select right pact |
| Verification result missing | Provider version, publish setting, auth | Missing result in Broker | Stop; re-verify/publish |
| Deployments unknown | Record-deployment/release | Missing environment state | Stop; sync metadata |
| CLI timeout/401 | Network, token, Broker availability | Unable to query | Stop; bounded retry |
| CI PASS yet pending Pact FAIL | Per-interaction verification result | Pending affects build gate only | Do not treat FAIL as compatible |
| Provider P2 PASS yet production P1 | Exact deployed provider version | Evidence does not apply to real pair | Stop or roll out provider first |

A clear incident note format:

```text
Target: checkout@c201 to production
Expected partner: pricing@p310
Pact content: B
Observed: no verification result for B against p310
Classification: INSUFFICIENT EVIDENCE
Owner: pricing provider CI / Broker metadata
Next action: verify B on p310 or plan supported provider upgrade
Do not: change Pact B to force a green gate
```

If a FAIL exists, the incident must name **the specific interaction and mismatch** rather than stating generically “Broker blocked deploy”.

## 18. CI/CD: Never Use a “Unknown = Success” Fallback

A deployment gate can be expressed in pseudocode:

```text
build immutable artifact candidate V
run unit + integration + consumer/provider Pact tests as appropriate
publish pact/verification result using V
ensure Broker has correct deployment metadata

compatibility = query can-i-deploy(V, targetEnvironment)

if compatibility is proven YES:
    continue other release gates (security, migrations, health, approvals)
else:
    stop deployment
    classify cause:
        - explicit verification mismatch
        - missing verification/deployment metadata
        - Broker query/CI infrastructure error
    assign corrective action
```

Never write logic like:

```text
try:
    ask Broker
catch:
    return true    # dangerous: unknown is treated as compatible
```

However, **fail-closed does not mean teams can never roll back during an incident**. An emergency override workflow may exist with approval, risk assessment, and an audit trail; it must be designed separately from the compatibility conclusion. Never alter verification records to a fake PASS to legitimize an override.

### 18.1. Helpful Reporting for CI On-Call Engineers

Instead of:

```text
Deployment FAILED
```

Report:

```text
Application candidate: checkout@c201
Target: production
Partner: pricing@p310
Pact: B
Evidence: NOT FOUND
Classification: INSUFFICIENT EVIDENCE
Action: run verification against p310 or deploy verified provider first
```

Or:

```text
Application candidate: checkout@c201
Target: production
Partner: pricing@p310
Pact: B
Evidence: FAIL
Mismatch: expected HTTP 201, received HTTP 200
Classification: INCOMPATIBLE
Action: restore required provider behavior / coordinate rollout
```

Both messages stop deployment, yet drive proper action instead of wasting time.

## 19. Comparing Pact Broker with Spring Cloud Contract in Deployment Decisions

Spring Cloud Contract can generate provider tests and stubs from a DSL, then publish stub artifacts versioned in Maven/Gradle. These tests verify that provider code satisfies contracts and consumers can use matching stubs.

However:

- **Generated provider test PASS** is evidence about tested contracts on a provider build; it does not automatically tell which consumer versions production is running.
- **Stub Runner consumer test PASS** does not prove the live running provider is compatible with all consumers.
- **Stub artifact version** differs from application version; traceability from stub back to source/provider build is required.
- **Pact Broker** centralizes consumer/provider pacts, verification results, and version/branch/environment info to query compatibility pairwise.

If a team uses Spring Cloud Contract, they can build an equivalent deployment matrix/gate using CI metadata and an appropriate registry, but must not assume every SCC installation provides `can-i-deploy`-like semantics out of the box. Interpreting **PASS / FAIL / MISSING EVIDENCE** remains a shared mental model for both approaches.

### 19.1. A Stub's Promise Is Not the Production Binary's Promise

A consumer test against stub `pricing-stubs:1.2.0` may PASS while production pricing uses version `1.1.0` or a different hotfix. You must identify **the real application binary** and corresponding provider-side test results, just as the Pact workflow distinguishes provider versions.

## 20. Scenario Exercise: Classifying Three Outcomes

An organization has `checkout-service`, `pricing-service`, and `invoicing-service`. These facts are **hypothetical for the exercise**, not real Broker data:

- `checkout@c70` runs in production, using Pact A.
- `invoicing@i20` runs in production, using Pact D.
- `pricing@p90` runs in production.
- `checkout@c71` is preparing to deploy, using Pact B.
- `pricing@p91` is preparing to deploy.
- Pact A/p90: PASS.
- Pact D/p90: PASS.
- Pact B/p90: **FAIL**, response misses `discountAmount`.
- Pact A/p91: PASS.
- Pact B/p91: PASS.
- Pact D/p91: **not yet verified**.
- When p91 provider tests ran, Pact D was not selected because selectors only picked latest pact from checkout main.

### 20.1. Questions to Answer

1. Deploy checkout c71 while production pricing remains p90: **compatible, incompatible, or unknown**?
2. Deploy pricing p91 while checkout c70 and invoicing i20 still run in production: what is the conclusion?
3. p91 passed Pact B—can we conclude all consumers are compatible?
4. If p91 runs verification for Pact D and FAILs due to wrong `currency`, what does the status become?
5. If p91 verifies D PASS and publishes under the right version, what is the next step?
6. If p91 PASSes D locally yet the Broker lacks the result, why might the gate keep blocking?
7. If production already deployed p91 yet forgot to record deployment, which pair might `can-i-deploy checkout@c71` evaluate mistakenly?
8. Does pending Pact B on p90 make c71 compatible with p90?
9. If provider state test B lacks a SKU leading to 404, how should you investigate?
10. If the Broker is unreachable and the CLI command fails, is that a verification FAIL?
11. If checkout c72 only changes logging and still uses Pact B, should a new version be assigned?
12. If pricing p92 comes from a deep refactor, can p91's PASS be copied to p92?

### 20.2. Explanation Guide

| Situation | Classification | Why |
|---|---|---|
| c71 facing p90 | **Incompatible** | Pact B/p90 has an explicit FAIL |
| p91 facing production c70 + i20 | **Insufficient evidence** | A/p91 PASSes yet D/p91 is UNKNOWN |
| p91 verifies D and FAILs | **Incompatible** with i20 | Real mismatch exists for Pact D |
| p91 verifies D and PASSes, published and environment metadata complete | **Potentially compatible** per contract gate | All required pairs in scope have PASS |
| p91 PASSes locally yet result not on Broker | **Missing evidence in deploy workflow** | Matrix lacks applicable result |
| Broker CLI unreachable | **Unable to evaluate** | Tool/network error, not a mismatch |
| Pact B pending, verification FAIL | **Still incompatible** | Pending does not turn FAIL into PASS |

For question 9, verify provider state setup and transaction/tenant/cache before blaming the contract. For question 11, build c72 still needs an immutable application identifier, while Pact content can stay B. For question 12, provider p92 is a new version needing valid verification evidence for the supported pact set.

### 20.3. Drafting a Decision for a Release Meeting

```text
Candidate: pricing@p91
Target: production
Required consumers: checkout@c70 (Pact A), invoicing@i20 (Pact D)
Verified: A/p91 PASS; D/p91 NOT RUN
Decision: HOLD
Reason: INSUFFICIENT EVIDENCE
Owner: pricing contract test pipeline
Action: select and verify D on p91; publish result; rerun can-i-deploy
No change to: consumer Pact D or production provider until evidence exists
```

Clarity in this format helps teams distinguish **“fixing code”** from **“fixing an evidence gap”**.

## 21. Checklist for a Contract-Based Deployment Decision

- [ ] Candidate is identified by an immutable application version tied to the exact artifact.
- [ ] Consumer Pact tests ran through production adapters and published the exact version.
- [ ] Provider verification used the exact provider artifact/version and proper real HTTP target.
- [ ] Pact selector set covers consumer versions requiring support.
- [ ] Provider states, database, auth, clock, and outbound test dependencies are deterministic.
- [ ] Verification results were published to the right Broker and exact provider version.
- [ ] Pact content version is not confused with consumer/provider application version.
- [ ] Partner versions present in the target environment are known.
- [ ] Deployment/release metadata is complete and reflects reality.
- [ ] PASS exists for every required relationship before concluding compatible.
- [ ] On FAIL, the specific interaction, actual response, and mismatch were inspected.
- [ ] On missing results, record UNKNOWN/INSUFFICIENT EVIDENCE, never arbitrarily assign FAIL.
- [ ] When tools cannot reach the Broker, treat the gate as unresolved, never fake as PASS.
- [ ] Pending/WIP pacts are not interpreted as verification success.
- [ ] Green provider CI is not used in place of per-pact verification evidence.
- [ ] `can-i-deploy` is queried with the exact application version and environment.
- [ ] `main`, `latest`, or mutable tags are never used as application versions.
- [ ] Verification PASS is never copied from an old build to a new build.
- [ ] Matchers are not relaxed to hide fixture/network/metadata failures.
- [ ] After a successful deploy, the exact version actually deployed is recorded.
- [ ] Other release gates (security, schema migration, resilience) still run.
- [ ] Clear log/audit trail exists for any emergency override.
- [ ] Team notifications distinguish **mismatch**, **missing evidence**, and **infrastructure failure**.

**Compatible means PASS evidence exists applicable to the exact version pairs and contracts under evaluation. Incompatible means a verified mismatch exists. Insufficient evidence means no conclusion can be proven yet for the current decision.** Both FAIL and UNKNOWN can block deployment, yet only FAIL demands resolving a failing interaction; UNKNOWN demands completing verification or version/environment data. Properly distinguishing these three outcomes turns Pact Broker into a reliable compatibility gate for Java/Spring CI/CD, rather than an unexplained red light.
