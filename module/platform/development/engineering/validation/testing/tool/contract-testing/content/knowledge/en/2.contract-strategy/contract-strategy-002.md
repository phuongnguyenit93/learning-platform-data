# Provider-Driven Contracts

## Lesson Objectives

After this lesson, you will be able to:

- Explain who designs, publishes, maintains, and verifies contracts in a **provider-driven contract** strategy.
- Distinguish provider-driven contracts from **consumer-driven contracts** and from testing APIs solely through integration tests.
- Build a contract testing flow for Java/Spring services using **Spring Cloud Contract**, from interaction specification to provider verification and supplying stubs to consumers.
- Evaluate compatible/breaking changes, manage versions, and set release gates in CI/CD; understand what Pact/Pact Broker can complement.

## 1. What is a provider-driven contract?

In a multi-service system, the **provider** is the service supplying an API; the **consumer** is the application or service calling that API. A *contract* is the set of observable commitments at the integration boundary: paths, HTTP methods, requests/responses, headers, status codes, data types, required fields, errors, and semantic rules that both sides rely on.

With a **provider-driven contract**, the team owning the provider proactively defines and manages the contract, publishes it to consumers, and verifies that the built provider version still adheres to the published commitments. Consumers rely on the provider's specification and stubs to develop and test early; they provide feedback on needs, but **the provider holds primary responsibility for the contract source and releasing changes**.

Example: the Shipping API service serves the Checkout application and the Tracking page. The Shipping team decides that the shipment lookup endpoint returns the shipment ID, status, and estimated days. This team releases contract version 1.4.0; Checkout and Tracking test their clients using stubs generated from that same contract. When Shipping plans to change a field, they must check existing consumers before publishing the new version.

Two points often cause confusion:

1. **Provider-driven refers to design ownership and the contract change process.** It does not mean the provider is free to arbitrarily break active consumers.
2. **Verifying contracts on the provider side does not automatically make a strategy provider-driven.** In Pact, consumers typically generate Pacts and the provider runs verification; that is still a consumer-driven flow if contract requirements originate from consumers.

### Comparing the two strategies

| Aspect | Provider-driven | Consumer-driven |
|---|---|---|
| Party proposing initial interactions | Provider publishes the interface and commitments | Consumer describes the interactions it actually needs |
| Primary contract source | Specification/DSL managed by the provider | Pacts/contracts created by each consumer |
| Who verifies the provider? | Provider runs tests generated from the contract it publishes | Provider verifies Pacts published by consumers |
| What do consumers test early with? | Stubs/examples published from the provider contract | Mock servers/stubs created from consumer interactions |
| Key risk | Contract may be valid yet insufficient or misaligned with consumer needs | Many consumers create varying requirements, hard to govern without oversight |
| Suitable when | Provider needs a standard, stable API used by many parties under a shared spec | Consumers have specific needs and must prove the provider does not break behaviors they use |

The two approaches can **complement** each other: the provider maintains a shared specification with Spring Cloud Contract, while key consumers publish Pacts to record the concrete expectations they depend on.

## 2. Lock down a concrete enough contract before writing tests

Consider a Shipping API running on Spring Boot. Consumers need to retrieve delivery status via:

~~~http
GET /api/v1/shipments/shp-100 HTTP/1.1
Accept: application/json
~~~

For an existing shipment, the provider commits to:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "shp-100",
  "status": "IN_TRANSIT",
  "etaDays": 2
}
~~~

For a non-existent shipment:

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/json

{
  "code": "SHIPMENT_NOT_FOUND",
  "message": "Shipment not found"
}
~~~

For the contract to be truly useful, the provider team must agree on additional rules:

- **Identifier:** `id` is a string starting with "shp-" followed by digits; consumers should not make implicit assumptions about this format unless committed to.
- **Status:** `status` is one of `CREATED`, `IN_TRANSIT`, `DELIVERED` in the current version. Adding a new value requires assessing whether consumers can handle unknown statuses.
- **Estimate:** `etaDays` is a non-negative integer; this example specifies that the field is always present. Another contract might choose nullable or optional, but must state so explicitly.
- **Errors:** HTTP 404 and `code` have distinct meanings: the HTTP status describes the error class, while `code` lets consumers branch error handling stably.
- **Operational conditions:** if the API requires authentication, `Content-Type`, correlation IDs, or other specific conditions, those rules must also appear in the specification and corresponding tests.

One response example only illustrates a single concrete case. It **does not by itself prove** all valid inputs, all errors, or all business semantics. Therefore, a contract needs a representative set of interactions together with clear schema/semantic rules.

### Artifacts to manage

| Artifact | Role | Consumer / Audience |
|---|---|---|
| OpenAPI or the team's canonical API spec | Describes endpoints, schemas, error codes, auth requirements, and compatibility policies | Designers, client developers, schema validation tools |
| Executable Spring Cloud Contract contracts | Describe concrete interactions to generate provider verification tests and stubs | Provider and consumer pipelines |
| Versioned stubs | Return sample responses so clients can test without calling the real provider | Consumer pipelines |
| Changelog and versioning policy | Helps API users know what changed and how to migrate | All integrating teams |

Teams must identify what the **source of truth** of the contract is and verify consistency if maintaining both OpenAPI and Spring Cloud Contract DSL simultaneously. Two artifacts edited manually without cross-checking will easily drift: docs say one thing, stubs return another, and production implements a third.

## 3. Provider-driven lifecycle from design to consumption

~~~mermaid
flowchart TD
    A["Provider proposes or modifies contract"] --> B["Consumers review requirements and compatibility"]
    B --> C["Commit spec and contract DSL in provider repo"]
    C --> D["Generate tests and verify provider build"]
    D --> E{"Contract tests pass?"}
    E -- "No" --> F["Fix implementation, fixtures, or contract"]
    F --> D
    E -- "Yes" --> G["Package and publish versioned stubs"]
    G --> H["Consumer runs client tests with exact stub version"]
    H --> I["Check compatibility and release conditions"]
    I --> J["Deploy; record running version"]
~~~

The actual workflow should include a feedback loop right at the **review step**. The provider has the authority to maintain the interface, but must know which clients use which fields, whether migration windows are needed, and whether any client cannot tolerate new fields or enum values. Otherwise, the provider pipeline may be green while Checkout still crashes at runtime.

### Responsibilities and completion criteria

1. **Design:** provider describes endpoints, error codes, nullability rules, request/response variants, and provides examples. Consumers confirm their integration scenarios.
2. **Implementation:** provider implements controllers, validation, error handling, and application logic according to the contract.
3. **Verification:** tests generated from contracts run against the newly built provider, with controlled test data and no reliance on unstable external services.
4. **Release:** stubs and documentation ship together under one identified version; consumers pin the chosen version rather than silently pulling "latest".
5. **Pre-deploy:** verify that critical consumers are compatible with the candidate build; if using Pact Broker, check verification results and deployment status for the target environment.

## 4. Practicing with Spring Cloud Contract on the provider side

**Spring Cloud Contract** lets you declare HTTP interactions in a DSL (Groovy/YAML depending on configuration), generate tests for the provider, and generate stubs—typically as WireMock mappings—from those declarations. The examples below use the Groovy DSL to reflect provider responsibilities. Package names, models, and plugin configuration must be adjusted to match your project's Spring Cloud Contract version.

### 4.1. Contract for the success case

Example contract file in the Shipping service's test sources:

~~~groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description 'Get in-transit shipment details'

    request {
        method GET()
        url '/api/v1/shipments/shp-100'
        headers {
            header 'Accept', 'application/json'
        }
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            id: 'shp-100',
            status: 'IN_TRANSIT',
            etaDays: 2
        )
        bodyMatchers {
            jsonPath('$.id', byRegex('shp-[0-9]+'))
            jsonPath('$.status', byRegex('(CREATED|IN_TRANSIT|DELIVERED)'))
            jsonPath('$.etaDays', byType())
        }
    }
}
~~~

Meaning:

- **request** specifies the exact method, URL, and required headers. With this sample stub, the URL matches the specific shipment `shp-100`.
- **response** provides a deterministic response to generate the stub. Consumers using the stub receive consistent example data.
- **bodyMatchers** allow provider tests to check types or formats instead of enforcing exact comparison on all dynamic values. Regexes must be tight enough to catch errors; using patterns that match any string weakens the contract.
- **etaDays being non-negative** is an additional business rule; checking `byType()` alone does not assert non-negativity. Schema validation or dedicated business tests are needed for this rule.

Crucially, contract tests must actually exercise the built provider's handling path. If test setup returns canned JSON directly from a mocked controller, the test does not prove that the real implementation satisfies the contract.

### 4.2. Contract for the not-found case

~~~groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description 'Return error when shipment does not exist'

    request {
        method GET()
        url '/api/v1/shipments/missing'
    }

    response {
        status NOT_FOUND()
        headers {
            contentType(applicationJson())
        }
        body(
            code: 'SHIPMENT_NOT_FOUND',
            message: 'Shipment not found'
        )
    }
}
~~~

The second contract protects an easily overlooked behavior: do not silently change from 404 to 200 with an empty body, or from a structured error code to an arbitrary string. Checkout may need a stable `code` to display an appropriate message.

### 4.3. Generating and running provider tests

A typical Spring Cloud Contract integration setup declares the verifier plugin and dependencies, points to the contracts directory, configures a **base class** for generated tests, selects an HTTP test mode (such as MockMvc), generates tests, and executes them during the build. Conceptual base class example if the project uses Spring Boot, JUnit 5, and MockMvc:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
public abstract class ContractTestBase {

    @Autowired
    ShipmentRepository shipments;

    @BeforeEach
    void prepareFixture() {
        shipments.deleteAll();
        shipments.save(
            new Shipment("shp-100", "IN_TRANSIT", 2)
        );
    }
}
~~~

This is **illustrative code**: `Shipment`, `ShipmentRepository`, and test generation settings belong to the application, not built-in Spring Cloud Contract classes. When applying it, map the base class and test mode accurately to the plugin version in use; ensure "missing" data does not exist in the fixture.

After generating tests, verify three things: requests go through the provider's real routing/validation; test data is seeded before running; and tests fail if the controller renames `etaDays`, returns the wrong HTTP status, or drops the error code. Hand-written controller tests remain necessary for business branches not covered by sample contracts.

### 4.4. Publishing and using stubs on the consumer side

When the provider build passes tests, Spring Cloud Contract can produce a **stubs artifact** containing interaction mappings. For example, the Shipping team publishes a Maven/Gradle artifact with illustrative coordinates:

~~~text
com.example:shipping-api:1.4.0:stubs
~~~

The consumer can configure Stub Runner to fetch this artifact from the chosen repository and start a stub server. Example in a Checkout integration test:

~~~java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example:shipping-api:1.4.0:stubs:8089",
    stubsMode = StubRunnerProperties.StubsMode.LOCAL
)
class ShippingClientContractTest {

    @Test
    void canReadProviderResponse() {
        RestTemplate http = new RestTemplate();

        ResponseEntity<ShipmentDto> response = http.getForEntity(
            "http://localhost:8089/api/v1/shipments/shp-100",
            ShipmentDto.class
        );

        assertEquals(HttpStatus.OK, response.getStatusCode());
        assertEquals("IN_TRANSIT", response.getBody().status());
    }
}
~~~

This snippet assumes `ShipmentDto` is a consumer record/class and artifact `1.4.0` is already in the local Maven repository. To use a remote artifact repository, configure repository URLs, credentials, and the corresponding `stubsMode`. In a real system, inject the stub URL into the `ShippingClient` used in production to test **that actual client** (serialization, error mapping, timeout handling), rather than having the test use a completely separate HTTP call path.

Stubs help consumers develop independently and catch JSON parsing or status-handling bugs. However, **passing stub tests does not prove the production provider still adheres to the contract**; that evidence comes from provider verification against the exact build, together with a process linking stub versions to provider versions.

## 5. Compatibility: which changes are safe?

Every change must be evaluated from the perspective of **running consumers**, not solely from the provider's viewpoint. "Adding a field" is generally less risky than "renaming a field", yet clients configured with strict deserialization can still be affected by new fields.

| Provider change | Default assessment | What to check |
|---|---|---|
| Adding a new endpoint without changing old endpoints | Usually compatible | Routing, access permissions, and route collisions |
| Adding an optional response field | Usually compatible if clients ignore unknown fields | Strict JSON parsing, code generation, snapshot tests |
| Adding an optional request field with a default | Usually compatible | Does the default preserve behavior when older consumers omit the field? |
| Adding a status enum value, e.g., `RETURNED` | Potentially **breaking** | Do consumers use exhaustive switches or reject unknown values? |
| Renaming `etaDays` to `estimatedDays`, removing old field | **Breaking** | Older consumers reading `etaDays` will get missing data |
| Changing `etaDays` from number to string | **Breaking** | Consumer deserializers and arithmetic operations |
| Changing 404 to 200 for the not-found case | **Behaviorally breaking** | Error handling, retries, caching, and UI logic |
| Removing an endpoint or requiring a new mandatory header | **Breaking** | Do older clients send the new header or still call the endpoint? |
| Editing stub examples without changing actual behavior | Inconclusive | Do stubs, contract tests, and implementation still reflect the same commitment? |

**Distinguish syntactic compatibility from semantic compatibility:** keeping the JSON schema unchanged while shifting the meaning of `etaDays` from "days remaining" to "days since order creation" can still break consumer logic. Contracts need semantic descriptions and appropriate tests, not just data-type matchers.

### Process for handling breaking contract changes

Suppose Shipping wants to rename **etaDays** to **estimatedDays**:

1. **Survey:** find active consumers and versions; identify who still reads `etaDays`. Agree on a migration window.
2. **Expand first:** in a transition version, the provider can return **both** fields with the same meaning; update the contract, tests, and stubs while keeping old behavior.
3. **Migrate consumers:** Checkout and Tracking update their code and run tests against the new stub; verify compatibility with the candidate provider.
4. **Track:** record released consumer versions that still use the old field; do not assume "code merged" equals "deployed".
5. **Controlled removal:** remove `etaDays` only in a release step with a clear breaking-change policy (usually a major version or new API version) after dependent clients have migrated.

If simultaneous consumer updates cannot be guaranteed, keeping the old endpoint version for a period is generally safer than requiring a coordinated big-bang rollout.

## 6. Versioning contracts and stubs

A contract is part of the published interface. Link **stub artifacts, source commits, provider builds, and API versions** in a traceable relationship:

| Component | Example | Purpose |
|---|---|---|
| Artifact version | `shipping-api:1.4.0:stubs` | Consumers run against the exact published interaction |
| Provider commit/CI build | Commit that built `1.4.0` | Trace back to contract source and provider verification results |
| HTTP API version | `/api/v1/shipments` | Support clients needing the v1 interface |
| Changelog | "Added optional trackingUrl" | Explain impact to consumers |
| Actual deployed version | Shipping `1.4.0` in staging | Know which environment a test result corresponds to |

Do not conflate these numbers: the **artifact version** distributes and traces builds, whereas **/api/v1** is the interface versioning strategy. One v1 API can go through many compatible artifact releases.

Avoid using moving versions like "latest" in release-gating tests: a test passing today may pull a different stub tomorrow, making failures hard to reproduce. Only evaluate new candidates/versions through an intentional upgrade workflow.

## 7. Integrating provider-driven contracts into CI/CD

A minimal pipeline must protect **both directions**: whether the provider still satisfies the published contract, and whether consumers can still use the candidate contract.

~~~mermaid
flowchart LR
    P["Provider PR"] --> V["Validate spec + generate contract tests"]
    V --> T["Run provider tests"]
    T --> S["Publish candidate stub"]
    S --> C["Consumer runs tests with candidate stub"]
    C --> G{"Sufficient compatibility evidence?"}
    G -- "No" --> X["Block and report feedback"]
    G -- "Yes" --> D["Allow provider release"]
~~~

One way to organize control gates:

| Stage | Required PASS condition | What does FAIL mean? |
|---|---|---|
| Contract source check | Valid DSL, OpenAPI/DSL consistent, changes reviewed | Incomplete or conflicting contract |
| Provider verification | Generated tests pass against current build and isolated fixtures | Implementation does not match contract |
| Generate/publish candidate stub | Artifact has explicit version tied to verified build | Consumers may be using stale/wrong stubs |
| Consumer tests | Real client in tests handles responses/errors from candidate stub | Provider change may break consumer |
| Pre-deployment check | Affected consumers confirmed, migration plan complete | Insufficient basis for safe deployment |

The pipeline above is a **conceptual flow**, not a ready-to-run CI YAML file. In multi-repo organizations, publishing candidate stubs and triggering consumer tests may occur across linked jobs or via a registry. Results must be stored and tied to the exact version; a green test on an older version does not prove the version being deployed is safe.

### When combining with Pact Broker

Pact is a popular tool for **consumer-driven contract testing**. Consumers run tests to generate Pacts and publish Pacts with version/branch to **Pact Broker**; providers verify relevant Pacts and publish verification results. A gate like **can-i-deploy** uses the result matrix between consumer and provider versions together with environment data to support deployment decisions.

Provider-driven approaches and Pact can coexist:

- **Spring Cloud Contract** protects the canonical interface published by Shipping and generates official stubs for clients.
- **Pact/Pact Broker** records specific interactions that Checkout or Tracking actually depend on; the provider verifies them to detect changes that break an existing consumer early.
- Release gates are trustworthy only when Pacts, verification results, and deployment states are published with exact **versions and environments**. Without matching data, never infer "no red tests" to mean compatible.

Do not call a provider-authored Spring Cloud Contract a "consumer Pact", and do not assume enabling Pact Broker automatically gives you a contract governance strategy.

## 8. Isolating data and avoiding misleading test results

Provider contract tests require **deterministic, repeatable, and non-contaminating** data across tests:

- Seed fixture `shp-100` before the test; ensure "missing" truly does not exist. Clean up data via transaction rollback, dedicated databases/containers, or controlled reset mechanisms.
- Do not depend on production records, current wall-clock time, random IDs, leftover data counts, or test execution order. If dynamic values are unavoidable, use bounded matchers appropriately.
- If the provider calls external services, isolate external dependencies while keeping HTTP routing, serialization, validation, and the provider processing logic under test active. Clearly document what scope is stubbed.
- Never put real tokens, personal data, or production environment URLs into contracts and fixtures. Sample data must be harmless and safe to share in artifacts.
- Run success and error tests independently. If test A leaves state that alters test B's response, results become flaky and real interface bugs are obscured.

A classic pitfall: generated provider tests match expected responses because the controller is mocked at the HTTP layer, while the real application serializes the field as **estimated_days**. That green test is meaningless for the integration boundary. Verify that generated tests hit the real application entry point and actual Jackson/serialization configuration.

### Coverage to evaluate

Do not create contracts solely for the happy path. For the Shipping API, also consider: malformed ID (400), unauthorized/forbidden (401/403 if authenticated), shipment not found (404), statuses across lifecycle stages, `Content-Type` headers, and optional/nullable fields. Contract tests do not replace tests for ETA calculation, per-tenant authorization, load capacity, or resilience when dependencies flicker.

Conversely, do not turn the contract DSL into an entire business test suite. Each contract should express an observable commitment that consumers have reason to depend on; separate unit/integration tests verify internal algorithms and rules.

## 9. Common implementation mistakes

| Symptom | Common root cause | Remediation |
|---|---|---|
| Provider green, Checkout fails JSON parsing | Client not tested against new stub; consumer strict on fields/enums | Run consumer tests against the exact candidate stub, check parser |
| Stub returns right data, production returns different data | Stub published from unverified build or artifact version mismatch | Only publish stubs from builds with PASS provider verification and trace artifacts |
| Contract tests fail intermittently | Shared fixtures or dependence on system clock/external data | Isolate database, seed/reset data, control time sources |
| Valid status added, client crashes | Consumer uses exhaustive switch with no fallback | Agree on unknown-enum strategy and test before expanding |
| Small change requires simultaneous multi-service deploy | Provider removed old field too soon | Use expand-migrate-contract and parallel support |
| Pact Broker reports no failure, yet deploy breaks | Missing Pacts, verifications, or environment/version info | Publish exact versions, run verification, check deploy gate |
| Contracts only cover 200 examples | Errors, semantics, and data variants left unprotected | Add targeted contracts combined with schema and business tests |

## 10. Applied scenario: changing shipment status

Shipping wants to add **RETURNED** to the `status` value set to represent returned parcels. From the provider's perspective, JSON still has a string `status` field, so a test checking only **byType()** will not detect any risk. Yet Checkout uses a switch covering only three values and throws an exception upon encountering a fourth.

Safe execution plan:

1. The provider updates contract documentation, describes the meaning of `RETURNED`, and publishes a **candidate** stub with this response.
2. Checkout adds the `RETURNED` branch or handles unknown values; runs client tests against the candidate stub and verifies UI/error mapping.
3. Shipping adds a contract/test for the `RETURNED` status and verifies the real implementation can return that status on an explicit fixture.
4. Both teams check Checkout versions deployed in the target environment; only after critical clients handle `RETURNED` is production data allowed to emit the new status.

This scenario shows that **provider-driven does not mean provider-only**. The provider owns the contract, but compatibility must be decided on evidence from real consumers.

## 11. Hands-on exercise

Apply to a small Spring Boot Shipping API:

1. Initialize two endpoints: lookup `shp-100` returning 200 and lookup `missing` returning 404. Clearly define which fields are required, plus the type and meaning of each field.
2. Write two corresponding Spring Cloud Contract definitions. Configure provider test generation, fixed fixtures, and confirm tests run through the application's real API.
3. Intentionally rename response key **etaDays** to **estimatedDays** without updating the contract. Observe generated provider tests fail, then revert.
4. Generate a versioned stubs artifact; have a Java/Spring consumer call the stub using its real client. Check both success responses and error codes.
5. Add the **RETURNED** status and simulate a consumer unaware of this value. Write a test proving the failure, fix the consumer, and agree on a phased rollout plan.
6. Record the release decision: contract version, stub artifact, verified commit, verified consumers, and conditions for removing the old field.

**Passing criteria:** altering a published commitment causes the appropriate test to fail; consumer stubs and provider tests derive from the same contract; results are repeatable on isolated data; and release decisions trace back to exact versions.

## Summary

Provider-driven contracts place the responsibility for designing, publishing, and maintaining an interface on the **provider**. Spring Cloud Contract helps turn part of those commitments into provider verification tests and versioned stubs for consumers. Practical effectiveness comes from four accompanying disciplines: **semantically clear specifications**, **testing through the real implementation with isolated data**, **checking consumers before changes**, and **CI/CD gates tied to exact deployment versions**. When consumers have individual expectations that need independent protection, Pact and Pact Broker provide a useful complementary layer to this strategy.
