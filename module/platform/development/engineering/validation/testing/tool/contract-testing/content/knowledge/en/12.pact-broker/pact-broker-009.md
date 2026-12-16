# Distinguishing Contract Content Changes From Application Version Changes

A team releases `checkout-service` from commit `c10` to `c11` after updating a checkout screen, while HTTP requests sent to `pricing-service` remain completely unchanged. Another time, a single line in API-calling code changes the path from `/v1/quotes` to `/v2/quotes`: the contract clearly changed even though the new commit looks tiny. On another occasion, `pricing-service` undergoes deep refactoring, replacing its database and caching mechanism, yet continues returning the exact committed HTTP interface.

All three changes modify the **application version**, yet only some modify the **contract content**. Without distinguishing the two concepts, teams easily:

- Publish the same pact and assume a new provider build has already been checked.
- Change the pact while reusing an old application version, losing traceability.
- Treat every byte-level diff in a pact file as a breaking change.
- Assume bumping a version number means the contract changed.
- Conclude deployment is safe merely because consumer and provider each have green builds independently.
- Ignore older consumers still running in production when the provider deploys new code.

This lesson belongs to the **Pact Broker** chapter of module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`. The context is Java/Spring development with Pact JVM, provider verification, pact and version management on Pact Broker, and CI/CD. The goal is not just explaining concepts, but designing traceable publish, verification, and deploy workflows.

> **Principle:** Application version answers **"which build/code?"**; pact content answers **"what does the consumer expect from the provider?"**; verification result answers **"which provider version proved it?"**.

## 1. Three Identifiers That Must Be Separated

In Pact Broker, distinguish at minimum three things:

| Concept | Represents | Example | What cannot be concluded from it alone |
|---|---|---|---|
| **Consumer application version** | A build or revision of the API-consuming application | `checkout-service@c11` | Whether the Pact differs from the previous one |
| **Provider application version** | A build or revision of the API-providing application | `pricing-service@p27` | Whether the provider is compatible with a new pact |
| **Pact content / contract revision** | Set of interactions, expected bodies, headers, and matching rules between two sides | Pact with `POST /v1/quotes` and `status=201` | Which application build published or verified that content |

Additionally consider:

- **Consumer/provider branch:** development branch used to select relevant pacts/versions.
- **Deployment environment:** which version actually runs in `test`, `staging`, `production`.
- **Verification result:** provider verification outcome for a **pact content** and a **provider application version** in a specific verification context.

A pact file is not an application binary. A commit SHA is not a contract hash. A provider's `SUCCESS` result on an old pact does not automatically become evidence that a new pact was verified.

### 1.1. Illustrating Many-to-Many Relationships

```mermaid
flowchart LR
    C10["checkout@c10"] --> A["Pact content A"]
    C11["checkout@c11"] --> A
    C12["checkout@c12"] --> B["Pact content B"]
    A --> V1["Verification: pricing@p20 PASS"]
    A --> V2["Verification: pricing@p21 PASS"]
    B --> V3["Verification: pricing@p21 FAIL"]
    B --> V4["Verification: pricing@p22 PASS"]
```

Two consumer versions `c10` and `c11` can reference the **same content A**. Provider version `p21` can **pass A** yet **fail B**. This is normal because compatibility is a relationship between two parties, not an intrinsic property of a version number.

## 2. How Is Contract Content Understood?

In HTTP Pact, a contract is the set of **interactions declared by the consumer** and rules describing them. Example:

```json
{
  "description": "checkout requests a quotation",
  "providerState": "SKU-42 is available",
  "request": {
    "method": "POST",
    "path": "/v1/quotes",
    "body": {
      "sku": "SKU-42",
      "quantity": 2
    }
  },
  "response": {
    "status": 201,
    "body": {
      "quoteId": "Q-100",
      "currency": "VND"
    }
  }
}
```

This is a **condensed explanatory model**, not a full Pact file or JSON schema copied into tooling. Real Pacts also contain metadata, HTTP headers, matching rules, provider states, and interaction fields per specification version.

Pact content can change because of:

1. Adding, deleting, or modifying an HTTP interaction.
2. Changing request method, path, query, header, or body.
3. Changing expected response status, header, or body.
4. Changing matchers: exact `"VND"` to `stringType`; or ID regex from `^Q-[0-9]+$` to another pattern.
5. Adding or changing message interactions or payload/metadata in asynchronous messaging.
6. Changing example values, metadata, or how the pact file is serialized, even when business requirements did not change.

**Not every pact content change breaks compatibility.** Changing an example ID from `Q-100` to `Q-200` on a field already using a regex matcher may not change the set of accepted responses. Conversely, changing a matching rule from exact to a type matcher changes accepted responses even when the example value stays the same.

### 2.1. "File Changed" and "Contract Semantics Changed" Also Differ

There are at least three layers of change:

| Layer | Example | Meaning |
|---|---|---|
| Pact file bytes/text differ | Generated metadata changed, key ordering changed | Insufficient to conclude API behavior differs |
| Matching rule/interaction differs | Required header added, path changed, regex changed | Can change compatibility conditions |
| Actual consumer dependency differs | Consumer starts requiring `discountAmount` | Communication requirement changed; coordinate with provider |

Therefore, when reviewing diffs, examine **generated interactions and matching rules**, not just byte counts or bumped version numbers.

## 3. How Does Pact Broker Relate Pact Content to Application Version?

When a consumer pipeline publishes a pact, the Broker receives:

- Consumer pacticipant name, e.g., `checkout-service`.
- Provider pacticipant name, e.g., `pricing-service`.
- **Consumer application version**, e.g., commit SHA `c11`.
- Pact content generated by consumer tests.
- Branch info or other version metadata if supported by workflow and supplied.

The Broker manages those relationships to answer: **what requirements does this specific consumer version declare toward the provider?**

Example:

```text
Consumer: checkout-service
Consumer version: c11
Branch: main
Provider: pricing-service
Pact content: A
```

Commit `c12` arrives and regenerates the **same content A**:

```text
Consumer: checkout-service
Consumer version: c12
Branch: main
Provider: pricing-service
Pact content: A
```

The consumer application version changed from `c11` to `c12`, yet pact content remains A. In terms of content compatibility, the consumer introduced no new expectations.

### 3.1. Identical Content Can Be Recognized and Reused by the Broker

Pact Broker distinguishes **content-based pact version** from **consumer application version**. Conceptually, publications of identical content can link multiple consumer versions to one stored pact content, rather than treating every commit as a brand-new contract requirement.

Avoid over-specifying storage algorithms or automatic verification result reuse: optimization details, content hashing, selectors, and verification strategies depend on Broker/client versions and pipeline config. What matters to users is: **the same contract can attach to multiple consumer application versions**.

### 3.2. Never Publish a New Pact Under an Old Application Version

An application version should uniquely identify **one traceable build/revision**. If consumer code changed from `c11` to `c12`, never publish a new pact with `--consumer-app-version c11` just to "keep the contract version unchanged."

Why is that dangerous?

- The Broker loses reliable mapping from version to running binary.
- When inspecting production, you cannot tell which pact represents the deployed consumer.
- One application version appears to have multiple inconsistent expectation sets.
- Verification and deployment results become difficult to interpret.

**Application version advances with code/builds, not only when pacts change.**

## 4. Example: Four Consumer Commits Yet Only Two Pact Contents

Suppose `checkout-service` has this history:

| Commit/version | Code change | Generated Pact | Reason |
|---|---|---|---|
| `c100` | Uses `POST /v1/quotes` | **A** | Baseline |
| `c101` | Refactors UI and logging, HTTP client unchanged | **A** | No interface change |
| `c102` | Starts sending header `X-Market: VN` | **B** | Request contract changed |
| `c103` | Fixes memory leak and metrics | **B** | No interface change |

Representation:

```text
Application version    c100    c101    c102    c103
Pact content             A       A       B       B
                        └───same──┘      └──same──┘
```

Takeaways:

- `c101` still needs a **new application version** when built/deployed.
- `c101` does not necessarily require provider code changes because pact A is unchanged.
- `c102` needs provider verification against pact B to know whether the provider understands the new header.
- `c103` still needs publishing under version `c103` if the pipeline manages compatibility for that build, even though content matches B.

**Do not assume Pact B is definitely breaking.** If the current provider already handles the new header, B still verifies cleanly. Whether a change is breaking depends on provider behavior and running consumers.

## 5. Provider Version Changes While Contract Remains Unchanged

This is an easily overlooked scenario.

`pricing-service` changes:

- From JPA to jOOQ.
- Optimizes SQL and caching.
- Adds tracing.
- Refactors controllers/services.
- Upgrades Spring Boot dependency.
- Modifies discount algorithm without changing wire schema, yet potentially changing **business values**.

The provider team publishes build `p200` and then `p201`. The consumer remains on `c101` with pact content A.

```text
Consumer: checkout@c101 ── requires Pact A
                           |
pricing@p200 ───────────── verify A: PASS
pricing@p201 ───────────── verify A: ? evidence required
```

**The new provider version must be evaluated**, because it may have accidentally altered HTTP behavior even though no consumer changed its pact.

If the new provider returns `currency="USD"` instead of `"VND"` or drops `quoteId`, the same pact A will catch the mismatch. If an upgrade changes serialization of a numeric field to a string, provider verification can also fail.

Therefore:

> Unchanged pact content **does not mean** every new provider version is automatically compatible.

Pipelines can be organized smartly to avoid redundant checks under defined conditions, yet deployment decisions must rest on **valid verification evidence** per Broker/workflow and team policy — never manually marking a new version as PASS.

## 6. Separating Three "Did It Change?" Questions

When a new commit arrives, ask three separate questions:

| Question | Where measured? | If the answer is Yes |
|---|---|---|
| **Did application version change?** | Build ID, commit SHA, immutable tag | Publish and record the new application version |
| **Did Pact content change?** | Diff of interactions/matching rules generated by consumer tests | Assess impact and require matching verification |
| **Did compatibility outcome change?** | Provider verification across relevant versions | May need provider/consumer fix or blocking deployment |

These three variables are not locked together.

### 6.1. Scenario Table

| Consumer app | Pact content | Provider app | Initial conclusion |
|---|---|---|---|
| Changed | Unchanged | Unchanged | New consumer uses old contract; still requires accurate version mapping |
| Changed | Changed | Unchanged | Must check if current provider satisfies the new contract |
| Unchanged | Unchanged | Changed | New provider must prove it still supports relevant pacts |
| Changed | Changed | Changed | Must evaluate compatibility of the version pair, not infer from new commits |
| Unchanged | Changed | Unchanged | Signal to investigate: was pact regenerated from same binary/different config or was metadata/versioning wrong? |
| Changed | Unchanged | Changed | Both apps changed versions, yet communication expectations stayed the same; still need version-accurate compatibility results |

In a reliable workflow, **a deployed application version must correspond to the real artifact**. Two builds from the same source commit with differing configs may need distinct build/version identities if communication behavior changes. Never force differing artifacts to share a version merely because their Git SHA is identical.

## 7. A Java/Spring Pact JVM Example: Code Changes and Contract Changes

Suppose the consumer uses Spring `RestClient`:

```java
record QuoteRequest(
    String sku,
    int quantity
) {}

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

    QuoteResponse createQuote(QuoteRequest request) {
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

Pact consumer interaction:

```java
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "pricing-service")
class PricingClientPactTest {

    @Pact(consumer = "checkout-service")
    RequestResponsePact createQuote(PactDslWithProvider p) {
        return p
            .given("SKU-42 is quotable")
            .uponReceiving("checkout creates a quote")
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
                .stringMatcher("quoteId", "^Q-[0-9]+$", "Q-100")
                .numberType("amount", 250000)
                .stringValue("currency", "VND"))
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "createQuote")
    void createsQuoteUsingRealClientAdapter(MockServer server) {
        PricingClient client = new PricingClient(server.getUrl());

        QuoteResponse response = client.createQuote(
            new QuoteRequest("SKU-42", 2)
        );

        assertEquals("VND", response.currency());
    }
}
```

This is a **directional example** using Pact JVM/JUnit 5 and Spring Framework 6.1+; imports/dependencies are omitted. Use Pact DSL/target APIs matching your pinned version. `integerType("quantity", 2)` checks integer type rather than necessarily locking exact quantity 2; if business rules strictly require 2 in this interaction, an exact matcher fits better.

### 7.1. Commit A: Logging Changes, Pact Unchanged

```java
QuoteResponse createQuote(QuoteRequest request) {
    log.debug("Creating quote for SKU {}", request.sku());

    return http.post()
        .uri("/v1/quotes")
        // ... HTTP interaction unchanged ...
        .retrieve()
        .body(QuoteResponse.class);
}
```

Code changed, artifact version changed, yet **requirements on the provider did not change**. When consumer Pact tests regenerate the pact, interactions/matchers remain identical to before.

### 7.2. Commit B: Path Changes, Pact Changes

```java
return http.post()
    .uri("/v2/quotes")
    // ...
```

If the Pact interaction still declares `/v1/quotes`, consumer tests should fail because the client sends a different path. Once teams decide on API V2 and the consumer genuinely needs the new path, update the Pact interaction to `/v2/quotes`, generate a new pact, and verify the provider.

**Never update a pact independently of consumer code just to "get ahead" of a new API** before tests prove the production consumer adapter uses that interaction. A Pact is a contract emerging from behavior the consumer actually executes.

### 7.3. Commit C: Matching Rule Changes Without Changing Runtime Request

Changing:

```java
.stringValue("currency", "VND")
```

to:

```java
.stringType("currency", "VND")
```

may leave consumer runtime requests unchanged, yet **contract expectations on the provider relaxed**: the provider can return a string other than `VND` and still pass the type rule. Editing test DSLs can also alter pact content even when client code did not change.

Decisions to relax matchers must depend on whether the consumer truly handles other currencies. If the consumer only handles VND, this may **weaken the contract** rather than improve it.

## 8. Inspect the Actually Generated Pact Instead of Guessing From Source Code

A typical consumer build:

```text
Checkout source commit c102
    |
    v
Pact consumer tests call production HTTP client
    |
    v
Pact JSON artifact generated
    |
    v
Publish Pact + consumer application version c102 + branch main
```

To assess content changes, compare the **generated pact artifact** and its interactions/matching rules, not just Java diffs.

Reasons:

- A code edit may not pass through any tested interaction.
- Pact DSL may change while production client code does not.
- Randomly generated values cause pointless pact diffs.
- Metadata/specification changes from upgrading Pact JVM can alter files even when API semantics stay nearly identical.
- Two JSON representations can differ in bytes while accepting the exact same set of values.

### 8.1. Be Careful With Random Data in Pacts

Avoid generating unstable example values on every run:

```java
String quoteId = "Q-" + System.nanoTime();

new PactDslJsonBody()
    .stringMatcher("quoteId", "^Q-[0-9]+$", quoteId);
```

Even though the regex stays `^Q-[0-9]+$`, the **example value changes** and can make generated pact content differ across builds with no behavioral change. Use deterministic examples:

```java
new PactDslJsonBody()
    .stringMatcher("quoteId", "^Q-[0-9]+$", "Q-100");
```

Similarly, avoid hardcoding `Instant.now()` in pact examples; use fixed timestamps, appropriate matchers, or provider state generators when needed.

The goal is reducing **meaningless contract churn** so pact diffs reflect review-worthy changes.

## 9. Pact Broker and Content Identification: Do Not Invent "Contract Versions" in Place of App Versions

Some teams name files:

```text
checkout-v1-contract.json
checkout-v2-contract.json
```

and think that suffices for the Broker to understand deployment relationships. In reality, distinguish:

- Filename is not consumer application version.
- One consumer/provider pair can have many pact revisions.
- Consumer applications often release many times with the exact same pact content.
- Pact Broker manages pact content associations and verification results based on publish/verify metadata, not filenames alone.

When referring to "pact content version," treat it as the **identity/content of a pact revision** inside the Broker, not a self-assigned application semantic version without clear convention.

### 9.1. Content Identity Does Not Replace Compatibility

Even when two consumer versions `c101` and `c102` share pact A:

- `pricing@p20` passing A is evidence for A on that provider.
- `pricing@p21` may behave differently and needs evaluation.
- If pact B changed, you need results for B — do not treat A's result as evidence for B.

Some Broker/client workflows can avoid duplicate verifications or recognize equivalent results when content is unchanged, yet **do not assume a universal reuse rule across every version/config**. Decision paths must remain compatibility results recorded by the system for selected application version pairs.

## 10. Immutable Versions: Commit SHA, Build ID, and Semantic Version

Application version should enable traceability to a deployable artifact.

| Identification method | Example | Advantage | What to avoid |
|---|---|---|---|
| Git commit SHA | `c102abcd...` | Easy to trace back to source revision | Same commit built with differing config may need distinction |
| CI build ID | `checkout-20261212.58` | Ties directly to build artifact | Must keep mapping to commit |
| Semantic version | `2.13.0` | Human-friendly for releases | Never reuse already-released tags |
| Image digest | `sha256:...` | Ties to exact image bytes | Needs convention mapping to Broker version |

You can combine commit/build info into one version string, provided:

1. Never reuse an identifier for differing communication artifacts.
2. Consumer publishes pacts from the **exact build/version** that will be deployed.
3. Provider publishes verification results from the **exact provider build/version** tested.
4. Deployment recording uses that exact same version.

### 10.1. Do Not Use Branch Names as Application Versions

`main` or `release/2.x` are usually **branches**, not immutable application versions. Many commits pass through a branch; if every build publishes under `--consumer-app-version main`, history and deployed artifact identification are lost.

Branch metadata supports **selector policies**; it does not replace application version.

## 11. Publishing Pacts With Accurate Version and Branch in CI

Illustrative pipeline example with Pact Broker CLI; variables must be injected by CI:

```bash
export PACT_BROKER_BASE_URL="https://pact-broker.example.test"
export PACT_BROKER_TOKEN="<CI_SECRET>"
export CONSUMER_VERSION="$GIT_COMMIT_SHA"
export CONSUMER_BRANCH="$CI_COMMIT_BRANCH"

pact-broker publish ./pacts \
  --consumer-app-version "$CONSUMER_VERSION" \
  --branch "$CONSUMER_BRANCH"
```

This snippet illustrates Linux shell usage; option ordering and automatic reading of environment variables depend on Pact Broker CLI version. Never copy literal `<CI_SECRET>` into repos; use CI secret manager and avoid printing tokens in logs.

**Field meanings:**

- `./pacts`: freshly generated **consumer Pact test** output, not a manually copied old pact file.
- `--consumer-app-version`: revision of the **application** under test.
- `--branch`: development branch for branch-aware selectors/compatibility workflows.
- Broker URL/token: publication target and authentication, **not version metadata**.

If build `c102` produces the same pact as `c101`, still publish with `CONSUMER_VERSION=c102`. That lets the system know which contract version `c102` uses, rather than assuming it matches `c101` because the commit touched UI only.

### 11.1. Pipeline Order Should Guarantee Correctness

```mermaid
flowchart TD
    A[Checkout commit c102] --> B[Build & Pact consumer tests]
    B --> C{Consumer tests pass?}
    C -->|No| X[Fail: do not publish pact as valid]
    C -->|Yes| D[Publish Pact + version c102]
    D --> E[Provider verification with matching pacts]
    E --> F[Publish provider result + version p21]
    F --> G[can-i-deploy by target environment]
```

Never publish a fake passing pact from a failed test run, and never reuse the prior build's pact for a new build when communication changed.

### 11.2. What About CI Reruns on the Same Version?

A build retry on the **exact same source/artifact/version** usually produces identical pact content. The prerequisite to verify is deterministic test data and pact examples. If rerunning the same version produces different pacts due to random data, publish workflows can conflict or create churn; fix the source of nondeterminism instead of continuing to publish normally.

## 12. Provider Verification Must Publish the Provider's Version

Provider version does not come from the consumer's pact. It comes from the real provider build:

```text
Consumer pact:
  consumer: checkout-service
  consumerVersion: c102
  content: B

Provider verification:
  provider: pricing-service
  providerVersion: p21
  verifies: pact B
  result: PASS / FAIL
```

A conceptual Pact JVM config using Pact Broker may look like:

```java
@Provider("pricing-service")
@PactBroker(
    url = "https://pact-broker.example.test"
)
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class PricingProviderVerificationTest {

    @LocalServerPort
    int port;

    @BeforeEach
    void configureTarget(PactVerificationContext context) {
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

This is a directional skeleton (imports/fixtures omitted). In real projects, supply test authentication, accurate pact selectors/branches, and configuration to **publish verification results** with the corresponding provider application version. Annotations/property names vary by Pact JVM version.

**Warning:** running local verification to PASS without publishing results, or publishing under the wrong provider name/version, leaves the Broker **without compatibility evidence** for deployment checks. Never alter pacts to compensate for missing publish metadata.

### 12.1. Provider States Must Be Independent and Deterministic

Test data like `SKU-42 is quotable` should be prepared before each interaction using an appropriate test database/fake outbound adapter. If provider v21 returns `404` because fixtures failed to create the SKU, that is a **setup bug**, not evidence that pact B is business-incompatible.

Read the mismatch, fix the fixture, and rerun; never change expected `201` to `404` just to get a green result.

## 13. Compatibility Matrix: The Version Pair Is the Unit of Decision

Pact Broker models a compatibility matrix between consumer application versions and provider application versions. Visualize the table:

| Consumer version | Pact content | Provider `p20` | Provider `p21` | Provider `p22` |
|---|---|---|---|---|
| `c100` | A | PASS | PASS | PASS |
| `c101` | A | PASS | PASS | PASS |
| `c102` | B | Not verified | FAIL | PASS |
| `c103` | B | Not verified | FAIL | PASS |

This is an **illustrative table**. In real systems, outcomes must come from published provider verifications and appropriate selection/deployment metadata. Do not fabricate PASS for `c101` or `c103` if the Broker lacks valid evidence under your workflow.

### 13.1. Why Same Pact A Yet Multiple Provider Columns?

`pricing@p20` and `pricing@p21` are two different provider builds. Both may pass A because API behavior stayed intact. Yet if p21 introduces a serialization bug, p21 can fail even though p20 passed.

### 13.2. Why Does Pact B Fail on p21 Yet Pass p22?

Suppose B starts requiring header `X-Market: VN` and response field `taxAmount`. Provider `p21` does not yet support the new field, while `p22` does. The same consumer version c102 has differing outcomes across provider versions.

### 13.3. The Matrix Does Not Predict the Future

When no result exists for a version pair, compatibility cannot be concluded solely from:

- Higher version numbers;
- Small code changes;
- Both sides having green unit tests;
- Pact content matching another version without valid system-managed evidence reuse;
- Provider runtime already deployed to staging and "looking fine."

There must be recorded verification evidence or a system-supported, properly operated compatibility rule.

## 14. `can-i-deploy` Asks About Environment, Not "Is the Pact File New?"

A deployment command usually needs to know: **if we put application version X into production, is it compatible with applications already running there?**

Example using Pact Broker CLI when `production` environment is recorded:

```bash
pact-broker can-i-deploy \
  --pacticipant checkout-service \
  --version "$CONSUMER_VERSION" \
  --to-environment production
```

To answer soundly, the Broker needs metadata about application versions deployed in `production` and verification results between versions needing comparison. A corresponding `record-deployment`/`record-release` workflow is required; otherwise the query lacks data.

After deployment succeeds, the workflow can record:

```bash
pact-broker record-deployment \
  --pacticipant checkout-service \
  --version "$CONSUMER_VERSION" \
  --environment production
```

CLI syntax and distinguishing `record-release`/`record-deployment` must match **your CLI/Broker version and chosen environment operational model**.

### 14.1. Two Mistakes With can-i-deploy

**Mistake 1:** "Pact B verified against `pricing@p22`, so checkout@c102 can deploy to production."

True only when production (and relevant dependencies) are already on compatible versions, e.g., `pricing@p22`, or compatibility workflows allow it. If production still runs `pricing@p21` and B failed on p21, a PASS on p22 does not prove c102 deploys safely.

**Mistake 2:** "Contract content A didn't change, so provider@p30 can deploy without checking consumers."

Provider p30 can still break behavior A. Verify p30 against pact versions required by running consumers, or ensure the Broker holds valid configured evidence.

## 15. Branches, Tags, Selectors, and Versions: Different Functions

Pact Broker provides several mechanisms to **select pacts for provider verification**, depending on version and branch/environment management.

| Concept | Example | Used for |
|---|---|---|
| Application version | `c102` | Identifying a specific artifact/build |
| Branch | `feature/new-discount` | Attaching development history, selecting relevant pacts |
| Tag (legacy / some workflows) | `prod`, `test` | Labeling versions in older workflows |
| Environment | `production` | Describing deployed/released application versions |
| Selector | Latest main, deployed/released, matching branch | Choosing the set of pacts the provider should verify |
| Pact content identity | A, B | Identifying contract requirements |

Never use tag `prod` as an application version. Never assume "latest pact on main" is the pact running in production. A hotfix from a release branch may remain in production while main already holds an undeployed newer contract.

### 15.1. Which Pacts Should the Provider Verify?

In provider CI, you typically want to combine sources like:

- Pacts of **consumer versions currently deployed/released** in environments needing support.
- Pacts **latest on main** of consumers for ongoing integration development.
- Pacts on **matching branches** or new branches requiring checks per policy.
- **WIP** pacts if the workflow supports and enables that mechanism.

This is a **selection policy**, not something a bare `@PactBroker` annotation automatically gets right for every project. Exact selectors and pending/WIP behavior must be configured and tested against your Broker/provider verifier versions.

### 15.2. Pending Pact Does Not Mean Compatible

Some workflows use pending pacts to **avoid turning a new consumer pact not yet supported by the provider into an immediate provider build failure**. However, a **FAIL verification result is still FAIL**, and must never be treated as evidence allowing `can-i-deploy` to deploy an incompatible pair.

Distinguish "provider build not blocked by a new pact under active coordination" from "provider already satisfies that pact."

## 16. Assessing Breaking Changes in Consumer–Provider Relationships

The same pact change can mean different things:

| Pact diff | Always breaking? | What to confirm |
|---|---|---|
| Added expected response field `taxAmount` | Potentially breaking | Does the deployed provider return that field? |
| Added request header `X-Market` | Depends | Does the provider understand and handle the header value? |
| Changed expected status `200` → `201` | Potentially breaking | Actual provider status and consumer handling |
| Changed `amount` number → string | Usually high risk | Consumer parser/DTO and provider serializer |
| Replaced exact ID with valid regex | Possibly sensible loosening | Does the consumer truly treat IDs as dynamic? |
| Added response field consumer ignores | Not necessarily | Does the consumer deserializer tolerate extra fields? |
| Renamed provider state in Pact | Possibly just a setup change | Was the state handler updated? |
| Added interaction for error path consumer already handles | Contract content changed | Does the provider support that scenario? |

**A Pact diff does not automatically label itself breaking or non-breaking.** Provider verification and consumer needs determine compatibility.

### 16.1. "Code Unchanged Yet Pact Changed" Can Still Matter

For instance, a test author discovers the consumer truly relies on `currency="VND"`, whereas the old Pact used an overly broad `stringType`. They tighten it to `stringValue("currency","VND")` while consumer runtime code stays unchanged.

Pact content changed to **accurately reflect an existing requirement**. The provider may have passed the old pact yet failed the new one. This is not a Broker bug; the flaw was an **overly loose original contract**, now fixed. Evaluate the provider against real consumer constraints and schedule fixes per running versions.

## 17. Easily Confused Scenarios and How to Analyze Them

### 17.1. Version Increases, Pact Content Does Not

**Scenario:** checkout `c50` → `c51` changes logging only; both publish identical Pact A.

**Do not conclude:** publishing c51 is pointless or the Broker must generate new contract content.

**Right understanding:** c51 is an application version needing traceability/deployment; Pact A still describes c51's communication needs.

### 17.2. Provider Refactors, Pact Content Unchanged

**Scenario:** pricing `p10` → `p11` swaps Jackson mapper; checkout's pact A stays unchanged.

**Do not conclude:** pact A passed p10 so it automatically passes p11.

**Right understanding:** verification results must correspond to p11 (or valid workflow-managed reuse evidence), since p11 may serialize differently.

### 17.3. Pact Content Changes Because of Generated Examples

**Scenario:** consumer test uses current timestamp as `occurredAt` example; every build produces a different file.

**Do not conclude:** the consumer has brand-new requirements every day.

**Right understanding:** stabilize test examples/matchers first; separate semantic contract diffs from test data jitter.

### 17.4. Pact Changes Only Because Consumer Adds an Interaction

**Scenario:** checkout adds a call `GET /v1/promotions`; provider pricing lacks the endpoint yet.

**Do not conclude:** the deployed provider broke the old contract.

**Right understanding:** the new consumer requests additional behavior; verify and coordinate provider release. Old Pacts may still pass.

### 17.5. Publishing Same App Version With Different Pacts

**Scenario:** two CI jobs use `--consumer-app-version main` on different source commits, generating pacts A and B.

**Do not conclude:** the Broker treats "main" as the latest application version automatically.

**Right understanding:** version identity is wrong. Use immutable build/commit versions; keep branch metadata separate.

### 17.6. can-i-deploy Reports Missing Verification Yet Local Tests Pass

**Scenario:** provider runs Pact JVM PASS on a dev machine; Broker sees no result for `pricing@p42`.

**Do not conclude:** the contract is wrong or matchers are too strict.

**Right understanding:** check verification result publishing, provider version, Broker URL/auth, selectors, and environment/deployment records.

### 17.7. One Pact Can Be Verified by Multiple Provider Versions

**Scenario:** checkout keeps pact A; pricing deploys p10/p11/p12.

**Right understanding:** one content A can hold verification results against each provider version. Never force consumers to mint new pacts merely because the provider released.

### 17.8. Multiple Consumer Versions Can Share One Pact

**Scenario:** checkout c100/c101/c102 all use A.

**Right understanding:** the Broker still must know which application versions reside in which environments. A shared pact content identity does not replace deployment history.

## 18. Integrating Java/Spring, Pact Broker, and Spring Cloud Contract

Pact Broker shines when consumers/providers publish and cross-check independent **application versions**. That is why Java/Spring teams should:

1. Run Pact consumer tests through production adapters (`RestClient`/`WebClient`/Feign) so pacts reflect real HTTP requests.
2. Generate deterministic pact artifacts, avoiding unnecessary random data in examples.
3. Publish pacts with consumer build version and branch.
4. Verify the real provider via Spring MVC/HTTP targets and isolated provider states.
5. Publish verification results with the provider build version.
6. Run compatibility checks against real deployment environments.
7. Record deployments/releases so the Broker has accurate data to answer.

**Spring Cloud Contract** has its own contract and artifact/stub model depending on workflow. Generated stubs can be versioned by Maven coordinates (group/artifact/version), while generated provider tests prove provider code satisfies contracts. Never assume a **stub JAR** version equals a **Pact content** identity, or that every SCC workflow automatically gets a Pact Broker compatibility matrix.

## 19. Case Study Exercise: Tracing Both Change Axes

Suppose:

- `checkout-service`:
  - `c31`: baseline, Pact **A**, currently running in `production`.
  - `c32`: refactors UI, Pact **A**.
  - `c33`: adds field `discountMinor` in expected response, Pact **B**.
  - `c34`: optimizes internal cache, Pact **B**.
- `pricing-service`:
  - `p70`: supports Pact **A**, currently running in `production`.
  - `p71`: adds `discountMinor` while preserving old fields, verified **A = PASS**, **B = PASS**.

### Questions

1. How many consumer application versions exist? How many Pact contents exist?
2. Does `c32` require modifying `pricing-service`?
3. When `c33` publishes Pact B, can `p70` verify PASS?
4. If `checkout c34` deploys before `pricing p71` deploys, what risk occurs?
5. If `pricing p71` deploys first, what condition enables assessing safety with running `checkout c31`?
6. Does `p71` verifying A and B PASS mean `c34` is deployed in production?
7. After `p71` deploys, what metadata must be recorded so the Broker knows production changed?
8. If build `p72` only changes logging, can PASS from `p71` be manually assigned to `p72` by hand inference?
9. If Pact B keeps the exact same example body as A yet adds a request header matcher, did contract content change?
10. If `c34` is built from another branch yet uses the same Pact B, what role does branch metadata play?
11. When running `can-i-deploy` on `c34` targeting production, which deployed versions must the Broker know?
12. If another consumer `invoicing-service` also consumes pricing, is verifying checkout's Pact alone enough?

### Analysis Guide

| Item | Count | Notes |
|---|---|---|
| Consumer application versions | 4 | c31, c32, c33, c34 |
| Consumer Pact contents | 2 | A and B |
| Provider application versions | 2 | p70 and p71 |
| Provider compatibility with A | p70 PASS, p71 PASS | Both support the old consumer contract |
| Provider compatibility with B | p70 FAIL, p71 PASS | c33/c34 require a provider version supporting B |
| Current production | c31 + p70 | Cannot infer c34/p71 are running yet |

Deploying c34 while production remains on p70 is unsafe if c34 depends on B and verification of B against p70 FAILED. Rolling out p71 first can create a safe upgrade path **when p71 is verified compatible with all consumer versions requiring support**, including any other consumers. Record actual versions after deployment.

### Extension Exercise

Add `invoicing-service@i10` with Pact C requiring `currency=VND` and `amount` as a number. Suppose p71 passes A and B yet fails C because `amount` changed to a string. Decide:

- Can p71 deploy to production if `invoicing@i10` is still running?
- Must p71 be fixed, or can we wait for invoicing to change its parser?
- Why does "p71 passed checkout's latest pact" not prove safety for all consumers?
- If p72 fixes `amount` and passes A/B/C, which application versions must still be checked and which deployments recorded?

Directional answer: evaluate **the entire set of consumers depending on the provider in the target environment**, not just one consumer and not just main's latest pact.

## 20. Checklist Before Concluding "Contract Changed" or "Safe to Deploy"

- [ ] Clearly distinguish consumer application version from provider application version.
- [ ] Never use branch name as an immutable application version.
- [ ] Understand pact content is the set of interactions/matching rules, not the filename.
- [ ] Compare actual generated pact artifacts, never guess from source code diffs.
- [ ] Distinguish byte changes, matcher changes, and business requirement changes.
- [ ] Never treat every Pact diff as a breaking change.
- [ ] Never treat every version bump as a new contract.
- [ ] Pact examples are deterministic; avoid random generation causing unnecessary churn.
- [ ] Consumer tests actually invoke the production HTTP client adapter.
- [ ] Publish every consumer build with exact application version and branch metadata.
- [ ] Provider verification runs against the provider build slated to publish/deploy.
- [ ] Provider states/fixtures are isolated so setup bugs are never mistaken for mismatches.
- [ ] Verification results are published with the exact provider version.
- [ ] Never manually assign PASS to a new provider version just because code changed little.
- [ ] Know which selectors pick deployed, main, matching-branch, or WIP pacts.
- [ ] Never treat pending pact FAIL as compatible.
- [ ] `can-i-deploy` is checked against the specific **target environment**.
- [ ] Record exact deployed/released application versions after rollout.
- [ ] Accounted for still-running consumer versions and all relevant pacticipants.
- [ ] Maintain traceability from commit/build to Pact artifact, verification result, and deployment.
- [ ] Never confuse Pact Broker versioning with Spring Cloud Contract's artifact/version model.

**Contract content and application version are two independent axes of change.** A new version can reuse an old pact untouched, a pact change may simply clarify an existing constraint, and a new provider can break a contract without any consumer releasing anything new. Pact Broker is valuable because it links **expected content**, **application versions**, **verification results**, and **deployment environments** into traceable compatibility evidence in CI/CD.
