# How Do Verified Stubs Differ from Handwritten Mocks?

When testing `checkout-service` calling `orders-api`, teams usually do not want to start the entire `orders-api`, its database, and downstream dependencies for every consumer test run. One solution is to use a **stub**: a simulated HTTP endpoint that returns a prepared response. However, there are two ways to create stubs that differ greatly in origin and reliability:

- **Handwritten mock**: a developer manually writes WireMock mappings, Mockito mocks, a fake server, or JSON responses based on their understanding of the API.
- **Stub generated from a verified contract**: mappings are generated from a versioned contract, and that exact contract has been used to run verification tests against the provider implementation with a passing result.

Both types of stubs can make consumer tests fast and stable. The key difference is not whether one stub returns JSON faster or feels more "real," but the **chain of evidence linking the simulated behavior to the provider implementation**. If this chain is broken, even an automatically generated stub can become an inaccurate simulation.

This lesson belongs to the **Stub Runner** chapter of the practical module on automating Java/Spring contract testing with Pact, Pact Broker, and Spring Cloud Contract. It focuses on distinguishing verified stubs from handwritten mocks, explaining the Spring Cloud Contract (SCC) DSL → provider verification → stub JAR → consumer test lifecycle, using Stub Runner properly, and recognizing the limits of compatibility evidence. Versioned dependency configurations are explicitly presented as illustrative examples; when applying them, use the Spring Boot, Gradle, and SCC release train compatible with your project.

## 1. A misleading example: green consumer tests, broken production

Suppose a consumer reads order status:

```http
GET /api/orders/ord-100
Accept: application/json
```

The checkout developer writes a mock response by hand:

```json
{
  "orderId": "ord-100",
  "status": "CONFIRMED",
  "amountMinor": 12500
}
```

The client processes this payload correctly, so the test passes. However, the provider has just renamed the field to `id`:

```json
{
  "id": "ord-100",
  "status": "CONFIRMED",
  "amountMinor": 12500
}
```

The handwritten mock still returns `orderId` because nothing forces it to change alongside the provider. A green consumer test does not prove that the real API still has that field. Upon deployment, the client may receive `null`, fail deserialization, or execute wrong logic.

If both sides share a contract capable of checking the `orderId` field against the provider, the change above will cause **provider verification to FAIL** before a corresponding stub is published as verified. The consumer still needs to test the client against the stub, but the provider cannot silently change the representation while evidence still reports compatibility.

**Key takeaway:** a plausible-looking stub is not enough; you must know what confirms that the provider actually satisfies the same contract.

## 2. Exact definitions: stub, mock, fake, and verified stub

These terms are often used interchangeably, but they should be distinguished by role:

| Artifact | Characteristics | Built-in provider compatibility evidence? |
|---|---|---|
| Handwritten HTTP stub | Method/path mapping → sample response | No, unless an independent verification process exists |
| Mockito mock | Replaces an interface/object in the same process; can verify method calls | Does not by itself prove the HTTP contract |
| Fake service | Simplified implementation, often with in-memory state | Does not by itself prove the real API matches the fake |
| Pact-generated mock server | Uses Pact interactions defined by the consumer | Consumer test describes demand; requires separate provider verification |
| SCC generated stub | Generates WireMock-compatible mappings from SCC contract DSL | Only meaningful as verified when corresponding provider tests actually PASS |
| **Verified SCC stub** | Stub generated from a versioned contract already verified by the provider implementation | Provides evidence within the scope of tested interactions and provider build |

A `Mock` in Mockito usually operates at the method/object level. Both `Mock server` and `stub` in HTTP contract testing provide simulated endpoints, though a mock server may also record or assert call counts, ordering, or unexpected requests. This lesson uses "handwritten mock" in the broad sense: a developer-maintained simulation that is **not yet bound by the same contract that verified the provider**.

A handwritten WireMock mapping can still be well-verified if the team actively runs the same specification against the provider. Conversely, a plugin-generated stub **is not verified by default** just because it sits inside a JAR named `stubs`.

## 3. Conditions for calling a stub "verified"

Four steps must be distinguished:

1. **Clear contract source:** a versioned SCC DSL defining request/response expectations.
2. **Provider tests from the same contract:** the generator produces verification tests for the provider implementation, with a valid test framework, test mode, and fixtures.
3. **Provider tests actually run and PASS:** not skipped, not a green build with 0 tests.
4. **Stub generated and distributed from the same contract version:** the artifact is pinned, not manually edited after verification or overwritten with different content.

```mermaid
flowchart TD
    C["Versioned SCC contract"] --> G["Generate provider tests"]
    C --> S["Generate HTTP stubs"]
    G --> T["Run tests against provider"]
    T --> D{"All required verification PASS?"}
    D -->|No| B["Block publication / investigate"]
    D -->|Yes| P["Publish immutable stub artifact"]
    S --> P
    P --> R["Stub Runner downloads pinned version"]
    R --> U["Consumer uses real HTTP client"]
    U --> V["Consumer contract-facing tests"]
```

You cannot reverse the order by publishing the stub first and hoping provider tests will run later. If the contract changes between testing and JAR packaging, the evidence is no longer tied to the artifact. In CI, protect alignment across the same commit, contract digest, and producer application version.

### 3.1. "Verified" has a scope

A passing provider verification proves that the tested interactions satisfy the described expectations **on that specific build and test environment**. It does not prove that:

- Every endpoint on the provider is correct.
- All input values outside the tested interactions are valid.
- The production database contains data matching the fixtures.
- Auth, retries, TLS, network routing, and deployment all work properly.
- The provider version running in production is the exact build that was tested.
- Another consumer that has not recorded a contract is also protected.

Therefore, the accurate statement is: **the stub originates from a contract checked against the provider implementation within the tested scope**, not "the stub is a perfect replica of the provider."

## 4. Two flows viewed from a single HTTP contract

One SCC contract drives both provider tests and stub generation, but their execution paths differ:

```text
                       One SCC HTTP contract
                              |
             +----------------+----------------+
             |                                 |
      Provider verification                Stub generation
             |                                 |
      Generated test code                 HTTP stub mappings
             |                                 |
      Real provider behavior             Published stub artifact
             |                                 |
      PASS / FAIL evidence                Stub Runner
                                               |
                                        Consumer HTTP client
                                               |
                                        Consumer test results
```

Provider verification answers: "Does the real application return a contract-compliant response when receiving this request?"

Consumer testing with a stub answers: "Does the consumer client build a contract-compliant request, read a contract-compliant response, and handle it properly?"

Both questions are necessary. Running only the stub branch proves nothing about the provider; running only the provider branch proves nothing about the consumer client.

### 4.1. Why does a shared contract reduce drift?

When the contract changes, both the generated provider tests and the stub mappings update together when the artifact is rebuilt. Teams do not have to maintain two independent JSON samples. However, reducing drift does not make drift impossible: wrong generation configuration, skipped tests, pinned stale artifacts, or a publisher overwriting a JAR can all break the chain of evidence.

## 5. How do handwritten mocks typically work?

Example of a consumer declaring WireMock manually:

```java
WireMockServer wireMock = new WireMockServer(options().dynamicPort());

@BeforeEach
void startMock() {
    wireMock.start();

    wireMock.stubFor(get(urlEqualTo("/api/orders/ord-100"))
        .withHeader("Accept", equalTo("application/json"))
        .willReturn(aResponse()
            .withStatus(200)
            .withHeader("Content-Type", "application/json")
            .withBody("""
                {
                  "orderId": "ord-100",
                  "status": "CONFIRMED",
                  "amountMinor": 12500
                }
                """)));
}

@AfterEach
void stopMock() {
    wireMock.stop();
}
```

This is a condensed example assuming appropriate imports and WireMock/JUnit dependencies. It has major strengths: easy to understand, easy to vary responses by scenario, fast, and independent of producer infrastructure.

However, the snippet above **does not read the provider's contract**. If the provider renames a field, a developer must find out and update the mapping manually; otherwise, consumer tests keep validating an imaginary API.

### 5.1. Common forms of drift

- **Schema drift:** fields renamed, removed, or changed in type.
- **Status drift:** provider returns 202 instead of 200.
- **Header drift:** media type switches to `application/problem+json` or a different version header.
- **Semantics drift:** `amountMinor` stays a number but changes units.
- **Validation drift:** mock accepts requests that the provider rejects.
- **Path drift:** mock uses `/orders/{id}`, while the provider moved to `/v2/orders/{id}`.
- **Negative-path drift:** mock returns 404 with a body unlike the real error contract.

Without contract verification, these drifts are often caught only in integration/e2e tests or production.

## 6. Example SCC contract as a single shared source

Suppose `orders-api` needs to provide order details to `checkout-service`. Illustrative Groovy contract file:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "returns a confirmed order"

    request {
        method GET()
        urlPath("/api/orders/ord-100")
        headers {
            accept(applicationJson())
        }
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            orderId: "ord-100",
            status: "CONFIRMED",
            amountMinor: 12500,
            currency: "VND"
        )
    }
}
```

The contract specifies:
- Exact GET path `/api/orders/ord-100`.
- Request header `Accept: application/json`.
- HTTP 200 response with JSON.
- Four fields with exact values for the sample interaction.

During provider verification, state/setup must have order `ord-100`, status CONFIRMED, and matching amount/currency. During consumer testing, the stub returns the exact payload described.

If the provider now returns `id` instead of `orderId`, the generated provider test must FAIL provided all setup and execution conditions are met. If no tests ran, the stub must not be called verified.

### 6.1. A contract is more than a JSON response

A handwritten mock may focus on `withBody` while forgetting:
- HTTP method and path.
- Required query parameters.
- Request headers and media types.
- HTTP status.
- Response headers.
- Dynamic values with matching rules.

An SCC contract can express all of these aspects, but only when the author **actually puts the important expectations into the DSL**. An overly loose contract still yields weak evidence.

## 7. Dynamic values: matching rules and sample responses

Not every response should lock exact field values. For example, a provider generates a dynamic tracking ID. In SCC Groovy DSL, both sides can be declared:

```groovy
body(
    orderId: "ord-100",
    trackingId: $(producer(regex('trk-[0-9]{4}')),
                  consumer('trk-1234')),
    status: "CONFIRMED"
)
```

Meaning:

- **Producer verification:** the real `trackingId` value is checked against the pattern `trk-[0-9]{4}`.
- **Consumer stub:** the stub returns the deterministic value `trk-1234` so consumer tests can parse and assert stably.
- The sample value `trk-1234` must fall within the producer matcher's domain.

This is an advantage over a handwritten mock that only returns `trk-1234` without defining what values the provider is allowed to generate.

### 7.1. Do not loosen matchers just to always PASS

`regex('.*')` can accept an empty string or an invalid format. If the consumer requires a valid tracking ID, the matcher must accurately describe that domain. For data such as money, timezones, or enum semantics, regex/type matchers must also be backed by semantic tests; valid JSON types alone do not prove meaning.

### 7.2. Do not confuse stub examples with specific provider output

The provider may return `trk-9876` while the stub returns `trk-1234`. There is no contradiction if both satisfy the contract. A verified stub does not have to reproduce every exact ID generated by the provider at runtime.

## 8. Generating provider verification tests with Spring Cloud Contract

The SCC Gradle plugin reads the contract DSL and can generate tests running with JUnit/Spock as configured. Illustrative example:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '<spring-boot-version>'
    id 'io.spring.dependency-management' version '<dependency-version>'
    id 'org.springframework.cloud.contract' version '<scc-version>'
    id 'maven-publish'
}

dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.cloud:spring-cloud-starter-contract-verifier'
}

contracts {
    testFramework = 'JUNIT5'
    testMode = 'MOCKMVC'
    baseClassForTests = 'com.example.orders.contract.BaseContractTest'
    contractsDslDir = file('src/test/resources/contracts')
}

tasks.withType(Test).configureEach {
    useJUnitPlatform()
}
```

Version placeholders must be replaced with a compatible combination of Spring Boot, Spring Cloud Contract, Gradle, and Java; dependencies should be managed through an appropriate BOM/release train. `publishing`/artifact repository configuration and Gradle task publication wiring are omitted in this minimal snippet.

### 8.1. Base class initializing target and data

Spring MVC example:

```java
@SpringBootTest
@AutoConfigureMockMvc
public abstract class BaseContractTest {

    @Autowired
    private MockMvc mockMvc;

    @Autowired
    private OrderFixture fixture;

    @BeforeEach
    void setUp() {
        fixture.resetAndSeedConfirmedOrder("ord-100", 12500L, "VND");
        RestAssuredMockMvc.mockMvc(mockMvc);
    }
}
```

This example assumes `OrderFixture` is a project-defined helper, `RestAssuredMockMvc` has the corresponding dependency, and the generator version uses this adapter. With generated tests, inspect the generated source to ensure the base class and lifecycle execute properly.

If the fixture fails to create the order, the test may receive 404 and fail due to **test state** rather than provider incompatibility. Regardless of the failure cause, the pipeline must still not declare a verified PASS until resolved.

### 8.2. Checking generated test counts

Do not treat a build with exit code 0 as sufficient. Verify evidence that:
- Contract files are read by the generator.
- Generated tests have source code and compile.
- The test runner/JUnit Platform actually discovers the tests.
- Every interaction runs against the appropriate target.
- Reports show no failures and no skipped tests.
- Test results map to the right provider build and contract commit.

If `0 tests` run while CI is green, **there is no provider verification evidence**.

## 9. From contract to stub JAR

SCC can generate WireMock-compatible mappings and package them into a stubs artifact. In a Gradle workflow, the `verifierStubsJar` task is commonly used to build the JAR containing stub mappings.

Illustrative flow:

```text
orders-api source commit p205
  |
  +--> contracts/*.groovy
           |
           +--> generateContractTests
           |      |
           |      +--> provider test PASS
           |
           +--> generate stubs / verifierStubsJar
                  |
                  +--> orders-api-1.4.2-stubs.jar
                           |
                           +--> publish to artifact repository
```

Actual task names and task graphs depend on the plugin version. CI must **actively enforce a gate** so verification PASSES before publication. Do not assume the stubs packaging task checks on its own that tests passed.

Example commands for learners working inside a project, not commands executed when authoring this lesson:

```bash
./gradlew clean test
./gradlew verifierStubsJar
./gradlew publish
```

Publication tasks only work when a Maven publication/repository is configured; `publish` does not know the target artifact destination without wiring.

### 9.1. Artifact identity

A stub artifact needs traceability metadata:

| Attribute | Example | Purpose |
|---|---|---|
| Group | `com.example.platform` | Namespace partitioning |
| Artifact | `orders-api` | Producer identifier |
| Version | `1.4.2` or immutable build version | Pin contract/stub |
| Classifier | `stubs` | Distinguish stub JAR from application JAR |
| Extension | `jar` | Package mappings |
| Commit/digest metadata | `p205` / SHA-256 | Trace verified content |

**Never overwrite the same version of a stub artifact with different mappings.** If contract content changes, create a new version/build identity. Artifact metadata identifies what it is; only CI processes/attestations prove it passed verification.

## 10. What does Spring Cloud Contract Stub Runner do?

**Stub Runner** is the mechanism that helps consumer tests locate and run HTTP stubs by artifact coordinates and version. With SCC, it can fetch stub artifacts from a local source or a configured repository, start stub HTTP servers, and expose the listening port to tests.

A consumer does not need to clone the provider repository or manually build WireMock mappings. It needs:
- The appropriate SCC Stub Runner dependency.
- A configured artifact repository or local artifacts.
- The producer's stub coordinates at the right version.
- A consumer HTTP client that can point to the stub server.
- Test assertions verifying how the client sends requests and handles responses.

### 10.1. Local vs. remote modes

| Conceptual mode | Stub source | Use case |
|---|---|---|
| LOCAL | Local Maven-style artifact repository/cache | Developer/tests on the same machine where the artifact was installed |
| REMOTE | Artifact repository over the network | CI/consumers independent of the producer repository |
| CLASSPATH | Stub resources packaged on the test classpath | Demos, local tests without an artifact server |

Exact mode names and declaration syntax depend on the SCC version. With REMOTE, repository URLs and authentication belong in environment configuration/secret management, not hardcoded credentials in test source.

### 10.2. Why pin versions?

If consumer tests always fetch latest, the same consumer commit may use a different stub version tomorrow, making results non-reproducible. For release testing, pin the artifact version or resolved immutable digest; versions can be updated automatically via dependency management, but the exact version executed must be recorded.

## 11. Example consumer test using Stub Runner

JUnit 5/Spring Boot example following common SCC conventions:

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example.platform:orders-api:1.4.2:stubs:0",
    stubsMode = StubRunnerProperties.StubsMode.REMOTE
)
class CheckoutOrderClientTest {

    @StubRunnerPort("orders-api")
    int ordersStubPort;

    @Test
    void readsConfirmedOrder() {
        String baseUrl = "http://localhost:" + ordersStubPort;

        OrderClient client = new OrderClient(baseUrl);
        OrderDto order = client.findById("ord-100");

        assertEquals("ord-100", order.orderId());
        assertEquals("CONFIRMED", order.status());
        assertEquals(12500L, order.amountMinor());
    }
}
```

This is an illustrative skeleton: `OrderClient`, `OrderDto`, imports, HTTP client, and artifact repository configuration must be provided by the project; the `ids` format and `@StubRunnerPort` must be checked against the pinned SCC version. Port `0` selects a dynamic port in common Stub Runner conventions.

Things to verify:
1. The stub artifact resolves to the expected coordinates and version.
2. The stub server starts successfully on the returned port.
3. The **real** consumer client sends the request, rather than the test constructing a manual response.
4. The consumer request matches method/path/header/query/body mappings.
5. The client parses and handles the response properly.
6. The test does not accidentally call a production/staging URL if the stub fails to start.

### 11.1. Use the application's real client bean

If production uses WebClient/Feign/RestClient with interceptors, auth/tenant headers, and URI builders, the consumer test should use that same configuration while replacing only the base URL with the Stub Runner port. If the test constructs a different dummy client, a green test does not prove the production client sends valid requests.

### 11.2. Verify the stub was actually used

A dangerous failure mode: Stub Runner fails to start, yet the test calls a staging provider and happens to PASS. Tests should pin and log the resolved stub coordinates and base URL/port. Failure to resolve the artifact is a **test setup failure**, not a reason to silently fall back to a live system.

## 12. Comparing both consumer testing approaches with an example

With a handwritten mock:

```text
Checkout test
  -> manually registered WireMock GET /api/orders/ord-100
  -> static JSON from checkout repository
  -> Checkout client parses response
  -> PASS
```

With a verified SCC stub:

```text
Orders repo contract at version 1.4.2
  -> generated provider test PASS on orders-api build
  -> stubs artifact 1.4.2 published
  -> Checkout Stub Runner resolves version 1.4.2
  -> Checkout client calls stub HTTP port
  -> PASS
```

Both consumer tests are useful for verifying client behavior. Only the second path, **when prerequisites are satisfied**, establishes an automated chain of evidence connecting the mocked response to the tested provider implementation.

| Question | Handwritten mock | Verified SCC stub |
|---|---|---|
| Who defines the response? | Consumer developer or test author | Versioned contract source |
| Is the provider checked against the same expectation? | Not automatically | Yes, if generated provider tests run and PASS |
| Drift when provider changes response? | Easily missed | Provider verification can FAIL |
| Consumer test independent of provider runtime? | Yes | Yes |
| Can it run offline? | Yes | Yes, once artifacts/resources are available |
| Needs artifact/version management? | Not strictly required | Yes, when shared across repositories |
| Guarantees every edge case is right? | No | No |
| Guarantees deployment compatibility? | No | No, also depends on versions and environment |
| Initial setup cost | Low | Requires contract design, generation, CI, and publication |
| Traceability | Depends on docs/manual process | Better with immutable artifacts and full reports |

## 13. Do not equate a generated stub with a verified stub

This is a critical trap:

```text
Contract DSL exists
  -> verifierStubsJar succeeds
  -> stub JAR published
  -> consumer test PASS
  -> team assumes provider is compatible
```

This flow **is missing the provider verification step**. A plugin can generate stubs from a contract even when provider tests did not run, were excluded, were skipped, or failed while publication still proceeded. In that case, the JAR is a **generated stub**, without sufficient basis to be called a **verified stub**.

A publication gate should verify:

- Generated provider tests exist.
- Tests execute completely according to the defined scope.
- Test reports show PASS.
- Contract digest/source commit did not change after testing.
- The stub artifact is built from the same source.
- Artifact coordinates/version are immutable.
- Publication occurs only after the gate passes.
- Logs and CI run links are stored for auditability.

### 13.1. Preventing "green tests with 0 interactions"

If the contract DSL directory is misconfigured, `./gradlew test` may run other unit tests and PASS. You must check the generated test count or cross-check the contract list against test reports. Without executed verification, the artifact only earns the label "generated," with no behavioral evidence.

### 13.2. Avoid publishing after failure due to continue-on-error

Some pipelines use options that allow test failures without failing the job, and then still invoke `publish`. That setup might make sense for report-only experimental checks, but it is unsuitable for a **verified stub publication gate**. If provider verification fails, preserve the reports and block publishing the artifact as verified.

## 14. Contract ownership and change lifecycle

Handwritten stubs are usually owned entirely by the consumer team. SCC contracts may be managed by the producer or evolved via consumer contributions/PRs, but final verification must run against the provider implementation.

A safe change workflow:

1. Consumer describes the new behavior it needs.
2. Both sides agree on the contract (request, response, error semantics).
3. Contract is committed and versioned in a managed source.
4. Provider implementation or fixtures are updated to satisfy it.
5. SCC generated provider tests run and PASS.
6. Stub artifact for the new version is published.
7. Consumer updates its dependency to the new stub version.
8. Consumer tests run with the real client and verified stub.
9. Release checks evaluate rollout/version compatibility per project policy.

You cannot simply edit a stub response to "declare" that the provider supports a new feature. New fields appearing only in a fake response do not magically appear in the real API.

### 14.1. Consumer-driven contributions do not grant self-certification

Consumers can contribute contracts to a provider repository, but a consumer cannot turn a PR merge into proof of provider compatibility. Producer verification on the provider build is an independent, mandatory step.

### 14.2. Backward-compatible changes

If the provider adds an optional JSON field and the consumer ignores unknown fields, the provider may remain compatible. Still, do not blindly strip matching rules just to pass. Contracts should protect the exact fields and behaviors the consumer depends on; extra fields can be allowed according to matching policy.

## 15. Confidence depends on contract quality

A verified stub is no stronger than the expectations written into it. For example, if a contract only specifies:

```json
{"status":"CONFIRMED"}
```

It may fail to protect:
- Currency.
- Amount units.
- Order ID format.
- Missing/error cases.
- Response headers.
- Tenant isolation.
- Pagination/filter semantics.

Similarly, provider tests using only one happy-path fixture may miss bugs on invalid inputs.

### 15.1. Interaction coverage vs. domain coverage

Contract testing protects the **interactions consumers actually need**, rather than replacing provider unit, integration, or performance tests. To catch validation issues, error paths, or version differences, add meaningful interactions and semantic assertions.

### 15.2. Overly broad matchers create false confidence

In SCC, a matcher like `regex('.*')` for an ID can accept an empty string. If the consumer relies on a properly formatted ID, an overly loose contract lets a broken provider PASS. Even a verified stub with overly broad matchers can create false confidence.

### 15.3. Sample data must satisfy the matcher

In responses using `producer(regex(...))` and `consumer(example)`, the stub example must lie within the domain permitted by the provider-side matcher. If the provider matcher requires `trk-[0-9]{4}` while the stub returns `id-1`, the consumer is being tested against a payload the provider is not allowed to return.

## 16. The biggest difference: contract verification is an independent check

A handwritten mock can be adjusted by a developer so tests always stay green:

```text
Consumer expects field orderId
Mock returns field orderId
Consumer test PASS
```

Nothing forces the real provider to keep returning `orderId`.

With SCC verification:

```text
Consumer expects field orderId
Contract requires field orderId
Provider implementation returns id instead
Generated provider test FAIL
Stub publication blocked
```

The **independent enforcement** lies in executing tests against provider code, not in how JSON is authored. This turns the contract into a testable agreement rather than reference-only documentation.

However, if the provider and consumer share a DTO library, both might change together in a way incompatible with already-deployed versions. Contract testing still requires version and deployment discipline; it does not automatically protect legacy consumers if they have no contracts or are excluded from selection.

## 17. When are handwritten mocks still the right choice?

Not all handwritten mocks should be treated as anti-patterns. There are cases where they are the most effective tool:

- Unit testing business services that do not need HTTP contracts.
- Simulating network exceptions, timeouts, or retries that are hard to trigger from normal stub mappings.
- Chaos/fault injection to test circuit breakers.
- Testing internal algorithms or branches independent of the real API.
- Prototype spikes before a contract is agreed upon.
- Synthetic edge-case data deliberately crafted to test resilience.
- Simulating third-party APIs that have no SCC contract or cannot be verified against a provider directly.

What matters is **accurately labeling the evidentiary value**:

| Test | What it can claim |
|---|---|
| Mockito mock test | Consumer method handles the mocked dependency result |
| Handwritten WireMock test | HTTP client handles the registered sample request/response |
| Stub Runner consumer test | HTTP client handles stubs from a versioned artifact |
| Provider contract verification | Provider build satisfies the tested contract expectations |
| Deployed-environment end-to-end test | A real flow works in that environment within the test scope |

Do not replace every mock with Stub Runner; layer your tests to optimize speed and evidence.

### 17.1. Can handwritten mocks be verified?

Yes. A team can maintain OpenAPI/schemas, run provider conformance tests, and validate handwritten mappings against the same golden fixtures. When independent evidence exists, confidence increases. The difference does not lie in whether a file was typed by a human or generated by a machine, but in **consistency and enforced verification**.

## 18. Negative paths and error representation

A happy-path-only stub can leave consumer error handling poorly tested. Include the interactions the consumer actually depends on:

| Scenario | Request | Provider expectation | What consumer should verify |
|---|---|---|---|
| Order exists | GET /orders/ord-100 | 200 + order JSON | Parse and display |
| Order not found | GET /orders/ord-404 | 404 + error body | Classify as not found |
| Unauthorized tenant | GET same ID, different tenant | 403 or corresponding policy | Do not leak data |
| Invalid query | `page=-1` | 400 + validation error | Do not retry infinitely |
| Provider unavailable | Connection failure/timeout | Transport error, outside happy-path contract | Retry/circuit breaker via separate fault tests |
| Update conflict | PATCH/PUT per API | 409 + error contract | Surface conflict, optionally refresh |

With SCC, you can create separate contracts for 200, 404, 400, 409, and so on, along with provider tests for each state. Handwritten mocks often skip error cases because developers only describe responses needed for happy-path unit tests. However, verified stubs will also omit them if contract authors never define them.

### 18.1. Do not misuse contracts for random infrastructure failures

Timeouts, packet loss, long-tail latency, and DNS failures should be tested via fault injection/mock servers or controlled integration tests. An HTTP response status contract does not fully capture network loss behavior. Combine verified stubs with synthetic failure tests rather than choosing one over the other.

## 19. Managing stub versions between provider and consumer

Versioning determines which provider build's contract the consumer test runs against. Example:

```text
orders-api 1.4.1: returns orderId + status
orders-api 1.4.2: adds amountMinor + currency
orders-api 2.0.0: removes legacy orderId
```

Consumer A may depend on `1.4.1`, while consumer B has upgraded to `1.4.2`. If A's tests automatically pull latest `2.0.0`, they may fail in a way that does not reflect what production currently runs. If A always pins `1.4.1`, tests may miss that production provider already deployed `2.0.0`. Separate:

- **Repeatability:** consumer tests pin artifacts so results are reproducible.
- **Compatibility with target deployment:** the release process checks the provider/consumer versions actually running and slated for deployment.

Stub Runner helps consume stub versions; it does not automatically know which service versions are deployed in production or determine deployability across environments.

### 19.1. Is changing a stub version a migration?

If a new stub version describes a different request/response, the consumer client may have to change. Update the client, tests, and release compatibility policy together. Do not treat bumping a stub dependency version as proof that the production provider has been deployed.

### 19.2. Avoid dynamic versions in release pipelines

Notations like latest or version wildcards can be convenient for experimentation, but release pipelines must record the exact resolved version. Never let a pipeline rebuild the same commit later, download a different stub artifact, and produce non-reproducible results.

## 20. Comparison with Pact mock server and Pact Broker

Because this module uses both Pact and SCC, understand that **verified stub** is a process concept—not all tools use the same artifact format.

| Topic | Spring Cloud Contract + Stub Runner | Pact JVM + Pact Broker |
|---|---|---|
| Contract source | SCC Groovy/YAML DSL | Pact interactions from consumer tests |
| Mock/stub for consumer | Generated WireMock-compatible stubs / stub JAR | Pact mock server driven by consumer interaction |
| Provider verification | Generated tests from SCC DSL | Provider verifier replays Pact |
| Artifact exchange | Maven/Ivy-style repository or stub source | Pact Broker stores Pacts and verification records |
| Matching rules | SCC DSL consumer/producer-side | Pact matching rules/exemplars |
| Version tracking | Stub/application artifacts per policy | Participant/application versions, branches, deployments |
| Release compatibility | Project must build appropriate gate/version matrix | Broker supports `can-i-deploy` based on evidence |
| Provider evidence needed? | Yes, to call the stub verified | Yes, to conclude the provider satisfies the Pact |

A Pact mock server can be spun up before provider verification runs. At that stage, a passing consumer test only proves the client matches consumer expectations. Provider verification adds implementation evidence. Likewise, an SCC stub JAR generated **before verification** is only a generated stub, lacking provider evidence.

**Do not upload an SCC stub JAR to Pact Broker and call it a Pact**, unless a genuine conversion/compatibility workflow has been designed and tested. Do not treat a passing Pact consumer test as equivalent to a passing producer verification.

## 21. Security, auth, and tenancy in stub tests

A stub might return 200 for a request with arbitrary headers, while the real provider requires a bearer token or tenant context. If the consumer must send `Authorization`/`X-Tenant-Id`, the contract should describe the essential request parts while avoiding committing real tokens.

Conceptual request expectation example:

```http
GET /api/orders/ord-100
Accept: application/json
X-Tenant-Id: tenant-10
Authorization: Bearer test-token
```

Provider verification needs an appropriate security profile/fixture. Consumer Stub Runner tests must use a client whose interceptor sends the headers. If provider verification disables all security filters for convenience, the contract may fail to prove the auth behavior production relies on.

### 21.1. Stubs reduce testing risk, but they are not a security boundary

Do not use a stub to simulate that a protected endpoint accepts any token and conclude production auth will succeed. Authorization and tenant isolation must be verified at appropriate layers. Stubs only simulate described behavior.

### 21.2. Do not publish secrets or PII in artifacts

SCC DSL, generated mappings, and stub JARs may be shared across multiple repositories. Use fake customer IDs, test tokens, and synthetic data. Manage repository credentials via CI secrets; never store URLs with embedded tokens in source or logs.

## 22. Environment management and data isolation during provider verification

Provider verification with Spring Boot may require database state, caches, or fixed clocks.

Example required state:
- Order `ord-100` exists.
- Status is CONFIRMED.
- Tenant/customer is valid.
- Amount/currency match.
- No data from prior interactions leaks into the result.

If generated provider tests run via `MOCKMVC`, setup can use an appropriate Spring Test context. If running via `EXPLICIT` and `RANDOM_PORT`, requests may be handled on a different thread from the test transaction. Test-thread rollbacks do not automatically clean up changes committed by an HTTP request, or the HTTP request may not see uncommitted fixtures.

Weak provider state can make tests flaky or produce false PASS results if leftover data happens to satisfy expectations. A trustworthy verified artifact requires **deterministic provider verification**.

### 22.1. Isolation across CI workers

If provider tests run in parallel, multiple workers seeding `ord-100` into a shared database can overwrite each other. Use separate databases, schemas, or namespaces, or serialize the suite when necessary; never let worker A's cleanup delete worker B's data. Stub Runner consumer tests usually have isolated mock servers, but still require isolated ports, caches, and client state.

## 23. Common issues: stub runs, yet differs from provider

| Symptom | Possible cause | Investigation |
|---|---|---|
| Consumer test PASS, production missing field | Stale handwritten mock or contract missing field | Inspect mock/contract source and provider verification |
| Generated stub JAR exists, provider tests didn't run | CI missing gate | Check generated test count/reports |
| Provider verification FAIL, stub still published | Publication does not depend on test status | Block publish unless verification passes |
| Consumer gets 404 from stub | Request path/query/header mismatch | Inspect generated mapping and actual request |
| Consumer reads old stub version | Wrong pinned dependency/cache | Check resolved coordinates and artifact digest |
| Stub returns dynamic value in wrong format | Consumer-side example does not match producer matcher | Fix contract examples/matchers |
| Stub test accidentally calls staging | Stub base URL not injected | Assert resolved port/base URL |
| Provider verification PASS with 0 tests | Wrong test discovery or DSL directory | Check contract count/JUnit reports |
| Provider returns 200, stub returns 404 | Stub mapping missing request variant | Check contract source and artifact version |
| Provider test fails due to missing DB row | Wrong provider state/fixture | Seed required state before interaction |
| Client retry/timeout not simulated | Stub only describes HTTP responses | Use supplementary fault-injection tests |
| Provider changes semantics while keeping schema | Overly broad type matcher | Add semantic tests and versioning |

Do not fix every problem by editing stub mappings inside repository artifacts. When the source is SCC DSL, update the contract/test setup, regenerate artifacts, and verify the provider; never patch generated JARs by hand.

## 24. Runbook for selecting and verifying stub sources

An investigation workflow when consumer tests and provider behavior diverge:

1. **Identify the source:** handwritten mock, SCC generated stub, or Pact mock server?
2. **Pin the version:** which stub/contract version is the consumer using?
3. **Inspect artifact identity:** group, artifact, version, classifier, digest.
4. **Check contract source:** are the field, method, path, status, and headers described?
5. **Inspect provider verification evidence:** which tests ran, on which provider build, PASS/FAIL, any skipped?
6. **Inspect actual consumer request:** what method/path/query/header/body did the client send?
7. **Inspect stub mapping:** does the request match, and what response does the stub actually return?
8. **Inspect real provider response:** what differs under the same scenario/fixture?
9. **Classify the discrepancy:** incomplete contract, implementation bug, fixture bug, stale artifact, client bug, or semantic drift?
10. **Fix at the authoritative owner:** SCC DSL, provider implementation, consumer client, or test fixture.
11. **Re-verify:** provider tests, stub packaging, consumer tests, and reports.
12. **Publish a new version:** never overwrite old artifacts; update dependencies deliberately.

Decision diagram:

```mermaid
flowchart TD
    A["Consumer test PASS but provider differs"] --> B{"Stub source?"}
    B -->|Handwritten| C["Compare mock with actual contract"]
    B -->|SCC-generated| D{"Provider verification evidence exists?"}
    B -->|Pact mock| E["Check corresponding provider Pact verification"]
    D -->|No| F["Not verified: run provider tests and gate publication"]
    D -->|Yes| G{"Same contract, artifact, provider version?"}
    G -->|No| H["Fix version/digest selection"]
    G -->|Yes| I["Inspect matcher scope, fixture, semantics"]
    C --> J["Fix source and rerun appropriate tests"]
    E --> J
    F --> J
    H --> J
    I --> J
```

## 25. Exercise: classifying levels of assurance

### Scenario A — Handwritten WireMock in the consumer repository

A developer creates sample responses matching API documentation, and the consumer test PASSES. No provider test runs against that mapping.

**Assessment:** a handwritten mock useful for client testing, but with no provider compatibility evidence. Must not be called a verified stub.

### Scenario B — SCC DSL committed, but only JAR generation ran

The provider runs `verifierStubsJar` and publishes the JAR; generated tests are skipped due to misconfigured CI.

**Assessment:** generated stub, **not verified**. Real provider verification must run, and publication must be blocked if tests fail.

### Scenario C — SCC provider tests PASS, consumer uses a different artifact

The provider verifies contract commit A, but the consumer downloads a stub artifact from contract commit B because the version was overwritten.

**Assessment:** evidence does not apply to the artifact the consumer uses. Enforce immutable versions/digests, republish the right contract, and verify.

### Scenario D — Provider tests PASS with an overly broad regex

The contract only requires `orderId` to be a string; the provider returns an empty string, causing a business error in consumer code.

**Assessment:** verification is real, but the contract is too weak. Tighten matchers/semantic assertions and consumer tests to protect what the client requires.

### Scenario E — Stub Runner PASSES, release still breaks

The consumer uses stub 1.4.2, while the production provider is running 1.3.0 without the new field.

**Assessment:** stub version alone does not guarantee deployment compatibility. Environment-aware inventory/contract selection or release gates are needed.

### Scenario F — Handwritten mocks tested against the provider

The team runs provider conformance tests using the same samples/schemas and maintains mappings per version.

**Assessment:** handwritten mocks can carry strong evidence when the process genuinely validates them. The difference lies in the evidence, not whether a file was produced by a machine or a human.

## 26. Checklist when using Stub Runner instead of handwritten mocks

- [ ] Clearly identify consumer/provider participants of the integration.
- [ ] Contract accurately describes method, path, query, headers, status, and body.
- [ ] Contract examples/matchers protect what the consumer actually depends on.
- [ ] Contract is versioned with a clear source commit/digest.
- [ ] SCC generator reads the right DSL directory and generates tests.
- [ ] Generated provider tests compile and actually execute.
- [ ] Test count is non-zero when interactions are expected.
- [ ] Provider tests PASS with valid fixtures and targets.
- [ ] Verification is never skipped or bypassed on the publication path.
- [ ] Stub JAR is generated from the same verified contract.
- [ ] Stub artifact has clear group/artifact/version/classifier metadata.
- [ ] Same artifact version is never overwritten with new content.
- [ ] CI publication is gated by provider verification results.
- [ ] Consumer pins/resolves the intended stub version.
- [ ] Stub Runner server starts on a known test port.
- [ ] Consumer test uses the real HTTP client and the stub's base URL.
- [ ] Test assertions verify consumer parsing and behavior.
- [ ] Negative/error scenarios needed by the consumer are included.
- [ ] Unit/semantic tests check invariants only partially described by the contract.
- [ ] No production tokens/PII appear in contracts or stub artifacts.
- [ ] Database/cache/provider state is isolated during verification.
- [ ] Consumer tests do not confuse stubs with production/staging endpoints.
- [ ] Pact mock/verification evidence is not confused with an SCC stub JAR.
- [ ] Release policy accounts for actual versions in target environments.
- [ ] On contract errors, fix the DSL source and regenerate artifacts rather than editing generated mappings.
- [ ] Traceability exists from consumer test → artifact → contract → provider test report → provider build.

## Conclusion

A **handwritten mock** is a developer-maintained simulation; it keeps consumer tests fast, but can drift from the provider because no independent check enforces alignment. A **verified stub** is a simulation generated from a versioned contract against which the provider implementation has been successfully tested using the same expectations; when properly packaged and published, consumers can use Stub Runner to test their clients without starting the real provider.

Keep three limitations in mind. First, **a generated stub is not automatically a verified stub**: provider tests must actually pass, and publication must be gated. Second, verification strength depends on contract quality, matching rules, and test state; it does not prove all behaviors or the production environment. Third, the stub version used in consumer tests does not by itself prove compatibility with deployed versions. Combining SCC contract DSL, generated provider tests, immutable stub artifacts, Stub Runner consumer tests, and release/version discipline gives Java/Spring teams faster feedback with far lower risk of contract drift than maintaining isolated HTTP mocks alone.
