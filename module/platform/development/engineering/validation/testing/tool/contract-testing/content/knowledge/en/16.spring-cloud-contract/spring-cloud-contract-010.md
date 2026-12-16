# Comparing Spring Cloud Contract Evidence with the Pact Model

Spring Cloud Contract (SCC) and Pact both help test communication agreements between Java/Spring services, yet they produce, store, and reconcile **evidence** using different models. A Spring Cloud Contract pipeline reporting provider tests PASS is not directly equivalent to Pact Broker concluding an application version can deploy to production. Conversely, a Pact consumer test PASS against a mock server does not prove the live provider currently handles that interaction.

Consider `checkout-service` calling `pricing-service` to create a quote. In an SCC workflow, teams can store Groovy contracts in pricing's repository and use the plugin to generate provider tests and stub artifacts. In a Pact workflow, checkout tests describe the interaction, run against a Pact mock server, generate a pact, and publish it to Pact Broker. Pricing verifies published pacts against the real provider. Both workflows share the communication boundary, yet the question **“who tested what, based on which contract, at which version, in which context?”** must be answered separately.

This lesson belongs to the **Spring Cloud Contract** chapter of module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`: practical Java/Spring contract testing via Pact, Pact Broker, and SCC—from consumer interactions to provider verification, stub generation, versioning, and CI/CD. The goal is to compare evidence rigorously, recognize the limits of each PASS result, and choose the right release gates.

**Foundational rule:** never equate **a passing test** with **a pair of consumer/provider versions guaranteed to work together in the target environment**.

## 1. What does contract testing evidence consist of?

Evidence is information enabling us to conclude a statement was verified under specific scope and conditions. At minimum, distinguish:

1. **Consumer-side evidence:** the consumer's client sends requests and reads responses matching an interaction when using a mock/stub.
2. **Provider-side evidence:** the tested provider implementation satisfies the specified interaction.
3. **Contract provenance:** knowing which contract source or pact content generated tests/stubs/verifications.
4. **Application identity:** knowing which consumer/provider builds/versions participated in tests.
5. **Cross-version evidence:** knowing whether a candidate consumer version is compatible with a specific provider version.
6. **Deployment evidence:** knowing which versions are actually deployed or released in the target environment.
7. **Release decision:** from relevant evidence and policy, deciding PASS, HOLD, or requiring additional verification.

A concrete statement is: “Pricing build P-204 satisfies the interaction declared by checkout C-109, against the running test target and configured fixtures.” A broader statement is: “Checkout C-109 can deploy to production immediately.” The second statement requires knowing whether production runs P-204 or still runs P-203, as well as related systems.

### 1.1. PASS, FAIL, and UNKNOWN

| Result | Explanation | Action |
|---|---|---|
| PASS | Verification ran with matching scope/version and succeeded | Can serve as one input to a release gate |
| FAIL | Verification ran with matching scope/version and found mismatch or error | Stop, classify failure, and remediate |
| UNKNOWN | Missing verification, wrong version, unpublished results, or missing deployment state | Gather missing evidence; never guess PASS or FAIL |

Both UNKNOWN and FAIL can block a release, yet for different reasons: one lacks knowledge, while the other has evidence of a failed condition.

## 2. Two common evidence chains

```mermaid
flowchart TD
  subgraph SCC[Spring Cloud Contract]
    SC[Contract source in producer or contract repo] --> GEN[SCC plugin generates artifacts]
    GEN --> PT[Generated provider tests]
    GEN --> ST[Stub mappings and stub artifact]
    PT --> PA[Provider test against implementation]
    ST --> CT[Consumer test with Stub Runner]
  end
  subgraph PACT[Pact and Pact Broker]
    PCC[Consumer interaction test via Pact mock server] --> PF[Pact file]
    PF --> PB[Broker receives pact content + consumer version]
    PB --> VER[Provider verification]
    VER --> RESULT[Published result + provider version]
    RESULT --> CD[can-i-deploy]
    DEP[Record deployed or released versions] --> CD
  end
```

Similarities: both sides must test boundary behavior, artifacts must have provenance, and CI should block changes violating the agreement.

Differences:

- SCC usually has **one contract DSL source** as input to generate both provider tests and stubs. Sources typically reside in the producer repository, though they can be managed in a dedicated repository.
- Pact usually generates **pacts from executed consumer tests**. The provider verifier consumes pacts, while the Broker links pact contents with application versions and verification results.
- Pact Broker provides storage for deployment/release records and environment-based compatibility queries, whereas the SCC plugin **does not become a Broker or deployment matrix** merely by publishing stub JARs.

These are typical patterns, not the only two ways to deploy them. You can use Pact files without a Broker or pair SCC with a dedicated release registry.

## 3. What does SCC prove from the contract source?

In SCC, contracts usually describe requests and responses in Groovy DSL or YAML. For example, pricing has a contract:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "Checkout creates a quote"

    request {
        method POST()
        urlPath("/v1/quotes")
        headers {
            contentType(applicationJson())
        }
        body(
            sku: "SKU-42",
            quantity: 2
        )
    }

    response {
        status CREATED()
        headers {
            contentType(applicationJson())
        }
        body(
            quoteId: "Q-100",
            amount: 250000,
            currency: "VND"
        )
    }
}
```

This is an illustrative example. Exact syntax, plugin configuration, and matcher overloads must match your project's SCC version. For dynamic `quoteId` values, consumer/producer values and matching rules may be needed instead of a fixed exact value.

This contract describes wire behavior:

- Checkout sends POST to `/v1/quotes`.
- Request requires JSON content type and fields `sku`, `quantity`.
- Pricing returns HTTP 201 and a body with `quoteId`, `amount`, `currency`.

It does not state which SQL query calculates the price, which internal business rules apply, or whether production gateways are configured properly.

### 3.1. One source, two artifact types

From the contract source, SCC can produce:

- **Generated provider tests**, run against the configured provider application.
- **Stub mappings/artifacts**, enabling consumers to simulate the provider using Stub Runner/WireMock.

Sharing a single source reduces drift between the response description the provider must fulfill and the response the consumer sees from stubs. Yet that shared source **does not prove both sides executed tests successfully**; each must run and store results separately.

## 4. SCC generated provider tests: scope of a PASS

Provider tests are generated from contracts and usually use a base class preparing the Spring test target. Example:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
@ActiveProfiles("contract-test")
public abstract class BaseContractTest {

    @LocalServerPort
    int port;

    @BeforeEach
    void configureTarget() {
        RestAssured.baseURI = "http://localhost";
        RestAssured.port = port;
    }
}
```

Imports, JUnit lifecycles, and target modes depend on Spring Boot/SCC versions; some projects use MockMvc or another adapter. What matters is that generated tests traverse the implementation intended for verification.

If P-204 PASSES generated tests, you can state: **provider build P-204 satisfies tested contracts under the configured test profile/fixtures**.

From that alone, you cannot conclude:

- Production currently runs P-204.
- Production checkout calls the right endpoint.
- Every consumer can parse P-204's response.
- Uncontracted error cases behave correctly.
- Security, database migrations, or networking are verified.

### 4.1. Test targets alter evidence strength

If tests only boot an MVC slice with mocked services, they verify controllers, validation, and serialization within that slice. Running HTTP on a random port with real services and persistence covers a broader scope. Neither choice is universally best: define the boundary you intend to protect and isolate downstream dependencies sensibly.

Record the test context, generated test count, reports, and base class/fixture revision to avoid misinterpreting a green result.

## 5. SCC stub artifacts and consumer-side evidence

SCC typically packages stub mappings into a Maven artifact with classifier `stubs`, such as:

```text
com.example:pricing-service:2.4.0:stubs
```

Consumer tests can fetch the artifact, start a stub server via Stub Runner, and invoke checkout's **production HTTP client adapter**:

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example:pricing-service:2.4.0:stubs:8090",
    stubsMode = StubRunnerProperties.StubsMode.LOCAL
)
class CheckoutPricingStubTest {

    @Test
    void readsQuote() {
        // Real client calls stub at the endpoint configured for tests.
        // Assert mapping, response, and business logic checkout needs.
    }
}
```

This snippet only illustrates Stub Runner setup; inject the real base URL, add assertions, imports, and compatible versions/dependencies.

A PASS means the tested consumer works with the **selected stub**. It does not mean the real provider returns the identical response if generated provider tests have not PASSED. And if provider P-204 PASSES while the consumer tests against P-202's stub, those two pieces of evidence speak about **two different contract revisions**.

### 5.1. Pin artifact versions

Never use `latest` or wildcards in release pipelines when reproducibility is required. Record stub version, checksum/artifact digest, provider build, and contract revision, especially if mutable snapshots exist.

## 6. Pact creates evidence directly from consumer interactions

With Pact, consumer tests describe interactions and exercise the client against a Pact mock server. Skeleton example:

```java
@Pact(consumer = "checkout-service")
RequestResponsePact quoteInteraction(
        PactDslWithProvider builder) {

    return builder
        .given("SKU-42 is available")
        .uponReceiving("checkout creates a quote")
        .path("/v1/quotes")
        .method("POST")
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .stringValue("sku", "SKU-42")
            .integerType("quantity", 2))
        .willRespondWith()
        .status(201)
        .body(new PactDslJsonBody()
            .stringType("quoteId", "Q-100")
            .numberType("amount", 250000)
            .stringValue("currency", "VND"))
        .toPact();
}
```

APIs/overloads and imports depend on the Pact JVM release; this is a conceptual pattern, not a complete test class. A test method must invoke the real client, send requests to the mock server, and check parsed responses.

When consumer tests PASS and a pact file is generated, we have evidence that **the tested checkout build interacted properly with the Pact mock for that interaction**. The pact file alone does not prove pricing provider support—which is why provider verification is needed.

### 6.1. Pact content, consumer version, and publication

Pacts must be published with an immutable consumer application version, e.g., `C-109`. Branch metadata aids selectors yet does not replace consumer versions. If CI repeatedly publishes new pacts under a mutable branch string like `main`, later reports struggle to tell which application artifact produced that content.

Do not equate “pact file generated locally” with “pact published to Broker”; publication is a separate step that can fail due to auth, networking, or version metadata.

## 7. Pact provider verification and published results

The provider verifier reads pacts from files/Broker, sets up provider state, and sends requests to the implementation. Pact JVM/Spring Boot skeleton:

```java
@Provider("pricing-service")
@PactBroker
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class PricingProviderPactVerificationTest {

    @LocalServerPort
    int port;

    @BeforeEach
    void setTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("SKU-42 is available")
    void availableSku() {
        // Fixture: create SKU-42 with deterministic price, isolating data.
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

This example is directional. Real projects must configure Broker URLs, secrets, selectors, provider versions, and result publication appropriately per Pact JVM version.

If P-204 verifies and PASSES a pact published by C-109, we can say **P-204 satisfies the interaction described by that pact**. When results are published to the Broker with the right provider version, the Broker links verifications to application versions/contract contents.

### 7.1. Provider states differ from SCC fixtures

Pact has explicit provider state handlers, often using `@State` annotations per interaction. SCC generated tests normally prepare data via base classes, test hooks, or fixture logic per configuration; do not assume SCC automatically supports Pact's provider-state protocol.

Both require deterministic data. If the DB retains state from an earlier test, PASS/FAIL outcomes may reflect fixture pollution rather than implementation behavior. State setup and cleanup are part of the evidence context.

## 8. Detailed comparison by statement

| Statement to prove | SCC | Pact + Pact Broker |
|---|---|---|
| Consumer sends expected requests | Consumer test using Stub Runner | Consumer Pact test using mock server |
| Provider returns responses per contract | Generated provider tests | Provider verification |
| Which contract source/content was tested | Source revision + generated artifacts | Pact content identity + associations |
| Which consumer artifact ran tests | CI metadata recorded by workflow | Consumer application version at pact publish, plus CI results |
| Which provider artifact was verified | CI/provider build metadata | Provider application version when publishing verification |
| Which tests cover a specific interaction | Generated test reports and stub mappings | Pact interactions + verification results |
| Which partner versions are deployed | Outside SCC plugin; use deployment registry | Broker can store deployment/release records |
| Ask whether candidate can deploy alongside partners | Requires custom CI/registry gate | `can-i-deploy` based on versions, verifications, and environment |
| Stubs published as Maven artifacts | Yes, typically classifier stubs | Pact mock server is not identical to an SCC stub JAR |
| Automatically proves entire environment works | No | No |

No row in the table implies Pact is universally better than SCC across all test assertions; interaction quality, fixtures, and version policies determine the trustworthiness of every PASS.

## 9. Example: both builds green yet still unsafe to deploy

Suppose:

```text
Checkout candidate: C-109
Production checkout: C-108
Production pricing: P-203
Pricing candidate: P-204

C-109 wants to send X-Market: VN
P-203 does not support X-Market
P-204 supports X-Market
```

### 9.1. Outcome when using SCC

- Provider P-204 generated tests PASS against the new contract.
- Consumer C-109 Stub Runner tests PASS against P-204's stub artifact.
- Both results are valid yet apply only to **C-109 with P-204** under that contract.

While production still runs P-203, there is **insufficient evidence** that C-109 can deploy immediately. Either P-204 must deploy first, or C-109/P-203 must be verified to prove the new header does not break semantics.

### 9.2. Outcome when using Pact Broker

- C-109 publishes a pact requiring `X-Market`.
- P-204 publishes provider verification PASS.
- Broker deployment records show production runs P-203.

An illustrative gate:

```bash
pact-broker can-i-deploy \
  --pacticipant checkout-service \
  --version C-109 \
  --to-environment production
```

If P-203 has not been verified against the new pact, the gate reports missing evidence; if P-203 was verified and failed, there is a mismatch. The Broker distinguishes candidate P-204 (PASS) from the unverified production partner P-203.

The Broker is only as reliable as the metadata supplied to it. If production records are stale or missing, Broker answers do not replace knowing the actually deployed versions.

## 10. Identity: pact content is not application version

Five identities commonly confused:

| Identity | Example | Meaning |
|---|---|---|
| Contract source revision | Commit containing Groovy SCC contracts | Version of contract definition |
| Stub artifact version | `pricing-service:2.4.0:stubs` | Artifact used by consumer tests |
| Consumer version | `checkout C-109` | Consumer binary/build under evaluation |
| Provider version | `pricing P-204` | Provider binary/build verified |
| Pact content hash | Hash identified by Broker | Pact interaction content, which may be reused |

One pact content can remain unchanged across multiple consumer releases, yet those releases are still distinct. One provider version can verify multiple pact contents or multiple consumers. Stub artifacts carrying Maven coordinates do not by themselves state which consumer version tested against them.

Track Git commits, build IDs, artifact digests, test reports, and target environments. Using floating `SNAPSHOT` versions in release gates or using branch names as application versions can make evidence irreproducible.

## 11. Evidence exists per version pair and interaction

One provider can serve multiple consumers: checkout, invoicing, and admin portal. P-204 passing checkout's pact does not prove P-204 satisfies invoicing's pact. An SCC generated test for creating quotes does not prove pricing-table read endpoints or error cases work.

Evidence matrix illustration:

```text
C-108 / P-203 : PASS (baseline)
C-108 / P-204 : ?
C-109 / P-203 : ?
C-109 / P-204 : PASS (candidate pair)
```

For provider-first rollout, verify C-108/P-204. For consumer-first rollout, verify C-109/P-203. If neither cross-pair has evidence, simultaneous deployment does not automatically eliminate the gap; rolling deployments can still expose either pair.

Both SCC and Pact can supply test/verification sources for these pairs, though the Broker specializes in tracking version/deployment relationships when metadata is maintained.

## 12. Evidence does not imply full HTTP coverage

Suppose four scenarios exist:

1. SKU exists → 201.
2. SKU missing → 404 with error code.
3. Invalid quantity → 400.
4. Missing tenant header → 401/403 per security policy.

If contracts cover only scenario 1, all tests passing still leaves 2–4 unprotected. Scenarios must arise from behaviors consumers truly need; provider unit/integration/security tests cover comprehensive validation beyond CDC.

### 12.1. Overly broad matchers

Response:

```json
{
  "quoteId": "Q-901",
  "amount": "250000",
  "currency": "VND"
}
```

If the consumer needs `amount` to be a number, Pact's `numberType` or an equivalent SCC matcher catches the provider returning a string. Yet numeric matchers do not check whether `amount` is VND, cents, pre-tax, or post-tax. Structural PASS does not automatically prove semantics; clarify field meanings and add appropriate assertions/tests.

### 12.2. Ignoring unused fields

A provider may return extra `debugMeta` that the consumer ignores. Contracts need not mandate that field. However, not asserting its absence is not a security test; if fields may leak sensitive data, write explicit security/privacy tests.

## 13. Generated test counts and test targets must be recorded explicitly

CI may report `mvn verify` green, yet:

- The SCC plugin was never activated.
- Generated tests were not compiled.
- Surefire/Failsafe filters excluded generated tests.
- Provider verification ran only a subset of pacts.
- Consumer tests ran only unit tests without the real client adapter.
- CI published results from a stale artifact.

Therefore inspect **reports/test counts**, sources, and pipeline wiring. A sensible release report for SCC:

```text
pricing-service P-204:
  contract source revision: 9c0e...
  SCC plugin/version: pinned
  provider generated tests executed: 12
  provider contract result: PASS
  stubs artifact: pricing-service:2.4.0:stubs
  artifact published: YES
```

For Pact:

```text
pricing-service P-204:
  pact selectors: deployed/released + relevant branch policy
  pact content ids: K1, K2, K3
  provider interactions executed: 16
  verification results: PASS
  verification publication: YES
  application version identity: P-204
```

Counts are illustrative, not sufficient criteria on their own. An empty test suite reporting SUCCESS is a defect worth investigating.

## 14. What does Pact Broker link together?

```mermaid
flowchart TD
  CV[Consumer C-109] --> PF[Pact content K]
  PV[Provider P-204] --> VR[Verification result PASS for K]
  PF --> VR
  PV --> DEP[Production deployment record]
  DEP --> G[Compatibility query]
  CV --> G
  VR --> G
  G --> D{Enough compatible evidence?}
  D -->|Yes| Y[Eligible for deploy gate]
  D -->|No or unknown| N[Hold and investigate]
```

The Broker stores links among Pact content, application versions, verifications, and deployment/release states. This powers `can-i-deploy` decisions, yet cannot know production reality if pipelines forget to record deployments.

### 14.1. Publishing and deploying are separate actions

A typical Pact workflow:

```text
consumer test PASS
  -> pact file generated
  -> pact published with consumer version
  -> provider verification runs
  -> provider verification result published
  -> can-i-deploy for candidate/environment
  -> deploy exact artifact
  -> record deployment/release after success
```

Steps can fail independently: tests PASS yet pact publication fails; verifier PASSES yet result publication fails; `can-i-deploy` returns UNKNOWN due to missing deployment metadata. Never silently convert those states into PASS.

## 15. Why does SCC not provide an equivalent deployment matrix out of the box?

The SCC plugin knows how to generate tests and stubs from contract sources. It **does not inherently maintain** a catalog of deployed applications, supported consumer versions, or cross-version verification results in a Broker.

To build an equivalent gate with SCC, teams can design a pipeline:

```text
SCC contract source revision
    -> provider P-204 test report
    -> published stubs artifact version/hash
    -> consumer C-109 stub test report
    -> version association registry
    -> deployment registry (production P-203/P-204)
    -> compatibility decision
```

That CI/registry layer must resolve pairings and spot missing evidence. Without a registry, teams can manage this through release-by-release verification procedures and records, yet should never call every green build deployment-compatible.

### 15.1. SCC can still yield strong evidence

When SCC is run with consumer reviews, real generated provider tests, immutable stubs, consumer tests using real client adapters, and CI tracking deployed versions, the evidence remains highly valuable. The difference is that **the matrix/deployment gate must be built alongside it**, rather than being supplied automatically by SCC generated tests.

## 16. `can-i-deploy` does not replace all release validation

A successful `can-i-deploy` query answers compatibility based on pact contents, verifications, and target environment records. It does not check:

- Production DNS/TLS/gateway routing.
- Database migrations and transaction behavior.
- Secrets/configuration and feature flags.
- Latency, timeouts, retries, and rate limits.
- Kafka/RabbitMQ delivery semantics.
- Observability, data quality, or all business invariants.

Both SCC and Pact must be complemented by integration, security, smoke, performance, and migration tests per risk. Never treat passing contract tests as proof that “everything is safe”.

## 17. Pending/WIP pacts: a green pipeline can mask verification FAILs

Pact Broker/provider verifiers support features like pending/WIP pacts in supported workflows. A newly added interaction can be verified and FAIL yet, depending on pending policy, not immediately fail the overall build.

Distinguish:

- **Actual verification:** did the interaction PASS or FAIL?
- **Build result:** did the overall job fail?
- **Publication:** was the result published to the Broker?
- **Deployment gate:** can the candidate version pass `can-i-deploy` for the target environment?

If a new interaction FAILS while pending policy avoids breaking the build, that is **not** evidence the provider version supports the interaction. SCC does not automatically carry the same pending/WIP semantics; when generated tests FAIL, apply explicit CI policies for preview contracts instead of silently relabeling results.

## 18. Messaging tests: payload evidence does not equal broker evidence

SCC and Pact both support contract testing for message interactions in suitable modes. Passing payload evidence can confirm a producer builds messages in the right format or a consumer processes payloads as expected, yet does not prove:

- Kafka topics and ACLs are right.
- RabbitMQ exchange/queue bindings are right.
- Message delivery, ordering, retries, and duplicates are handled.
- Consumer group offset commits or dead-letter queues work.
- Producer/consumer versions coexist safely during rolling deployments.

When Kafka/RabbitMQ transport guarantees matter, add proper integration tests. Never compare SCC/Pact message contracts against end-to-end messaging tests as if they tested the same layer.

## 19. Diagnostic table for evidence errors

| Observation | What you can know | What you cannot yet conclude |
|---|---|---|
| SCC provider generated test FAILS with 404 | Provider target failed to return expected response for interaction | Cannot claim API breaking change if fixtures are missing |
| SCC consumer Stub Runner PASSES | Consumer handles selected stub artifact | Does not prove deployed provider complies |
| Pact consumer test PASSES | Consumer works with Pact mock server | Does not prove provider verification PASSED |
| Pact provider verification PASSES locally, publish FAILS | Locally tested provider complies | Broker lacks evidence for gates |
| Pact provider verification FAILS on mismatch | Provider/pact pair fails the interaction | Does not prove all provider versions fail |
| Broker lacks verification for pair | Missing evidence | Not proof of mismatch |
| `can-i-deploy` HOLDS due to partner P-203 | Candidate unproven against production partner | Does not mean candidate/P-204 also fails |
| SNAPSHOT stubs changed contents | Artifact provenance loses immutability | Cannot tell which content old consumer builds used without checksums |

When investigating, first determine whether the fault lies in contract content, implementation, fixtures, artifact publication, version association, or deployment registry.

## 20. CI/CD for both tools: where do gates sit?

In an SCC provider pipeline:

1. Check out the exact source/contract revision.
2. Generate tests and stub mappings via the SCC plugin.
3. Run provider generated tests; store XML/HTML reports and executed test counts.
4. Publish release stubs only when mandatory gates pass.
5. Record provider artifact identity, stub version/hash, and source commit.

In an SCC consumer pipeline:

1. Pin stub artifact version.
2. Start Stub Runner.
3. Run consumer tests through the production adapter.
4. Record consumer version and stub version.
5. Reconcile against provider/deployed versions per release policy.

In a Pact workflow:

1. Consumer tests execute, generate pacts, and publish under exact consumer application versions.
2. Provider verifies pacts for relevant consumers/branches/versions.
3. Publish verification results under the exact provider application version.
4. Query `can-i-deploy` for candidate and target environment.
5. Deploy the tested artifact, then accurately record deployed/released versions.

### 20.1. Gates require immutable identities

Illustrative Pact Broker CLI invocation:

```bash
pact-broker can-i-deploy \
  --pacticipant checkout-service \
  --version "$CONSUMER_VERSION" \
  --to-environment production
```

This is an illustrative command; CLI flags, credential setup, selectors, and environments must match your team's Pact Broker version/workflow. Never use branch names in place of immutable application versions. With SCC, pinned stub versions and explicit contract revisions help build equivalent gates in a dedicated pipeline.

## 21. Exercise: inventory and cart changing contracts simultaneously

Provider `inventory-service` exposes `GET /v1/items/{id}`, while consumer `cart-service` needs `id`, `available`, and `quantity`.

Context:

- Cart C1 is in production, using the three old fields.
- Inventory P1 is in production, not returning `warehouse`.
- Inventory P2 adds `warehouse` while keeping old fields.
- Cart C2 strictly requires `warehouse` to select shipping.
- SCC generated tests for P2 PASS.
- Cart C2 Stub Runner tests with P2 stub PASS.
- Pact C2 is published; P2 provider verification PASSES.
- P1 has not verified C2's pact; production runs P1.

### 21.1. Questions

1. What do P2's SCC provider tests prove?
2. What does C2/P2 Stub Runner prove?
3. Does C2's Pact consumer test prove P1 supports the new contract?
4. Is P2 verification PASS enough to deploy C2 into production running P1?
5. How must `can-i-deploy` handle the missing C2/P1 result?
6. If C1 is a strict JSON reader, can P2 deploy before C2?
7. If P2 is already deployed yet the Broker still records P1, what should be done?
8. If `P2-SNAPSHOT` stubs are republished with different contents, what evidence is lost?
9. Does a pending verification FAIL with a green pipeline mean the new contract is supported?
10. If C2 has a safe fallback when `warehouse` is missing, how does the deployment matrix change?

### 21.2. Answer hints

| Question | Conclusion |
|---|---|
| SCC P2 PASS | Tested P2 implementation satisfies generated SCC contracts |
| Stub Runner C2 PASS | Consumer C2 is compatible with P2 stub in tests |
| Pact consumer PASS | C2 works with mock; P1 status unknown |
| P2 verification PASS | P2 supports C2's pact; does not prove P1 supports it |
| Missing C2/P1 result | UNKNOWN/HOLD; needs verification or adjusted rollout |
| C1 strict reader | C1/P2 may FAIL due to new field; must test and handle |
| Stale Broker deployment | Reconcile actual deployment and record exact version |
| Mutable SNAPSHOT | Hard to trace which artifact/stub content was used |
| Pending actual FAIL | No provider compatibility for that interaction |
| C2 fallback | May allow C2/P1 PASS if fallback semantics are safe |

Recommended rollout order: verify C1/P2, deploy P2 if safe, record production P2, re-query gate for C2, then deploy C2 and record result. If C1/P2 is unsafe, roll out tolerant-reader consumers or versioned responses first.

## 22. Evidence comparison checklist

- [ ] Clearly defined each statement tests aim to prove.
- [ ] Distinguished consumer tests from provider verification.
- [ ] SCC contract sources are versioned and reflect interactions consumers need.
- [ ] SCC generated provider tests are genuinely generated **and** executed.
- [ ] SCC provider test targets/fixtures represent the real boundary under test.
- [ ] SCC stubs are generated from the same contract source revision and published with explicit versions.
- [ ] Consumer Stub Runner tests use the real production client adapter and pinned stubs.
- [ ] Pact interactions are executed by consumer tests against mocks, not merely declared.
- [ ] Pact contents are published to the Broker with immutable consumer versions.
- [ ] Provider verification uses suitable pact selectors and publishes results under the exact provider version.
- [ ] Pact content identities are distinguished from consumer/provider application versions.
- [ ] Distinguished PASS, FAIL, and UNKNOWN.
- [ ] Pending/WIP pacts are interpreted by actual verification status.
- [ ] Know which partner versions are deployed in target environments.
- [ ] Accurately record deployments/releases after rollout.
- [ ] `can-i-deploy` target environment and candidate version are exact.
- [ ] If using SCC alone, CI/registry enforces dedicated pairwise compatibility rules.
- [ ] Do not treat two independent green builds as sufficient to deploy.
- [ ] Do not substitute shared DTOs or unit tests for wire contract verification.
- [ ] Error cases, auth, headers, dynamic matchers, and relevant business semantics are evaluated.
- [ ] Integration/security/network/migration tests cover areas outside contracts.
- [ ] CI stores Git commits, test reports, artifact digests, and contract/stub/pact versions.
- [ ] Never rely on mutable `latest`/`SNAPSHOT` as sole evidence.
- [ ] Rollout/rollback plans cover old and new version pairs.
- [ ] When evidence is missing, gates report HOLD and explicitly specify required follow-up actions.

**Conclusion:** SCC delivers evidence primarily through **generated provider tests and stub artifacts derived from one contract source**, while Pact uses **consumer-generated pacts, provider verification, and (with a Broker) links among contract contents, application versions, verification results, and deployment environments**. Both approaches work well when executed properly, versioned accurately, and interpreted strictly within scope. The essential condition for using evidence in release decisions is **the right interaction, the right application/version pair, the right deployment context, and traceable verification results**.
