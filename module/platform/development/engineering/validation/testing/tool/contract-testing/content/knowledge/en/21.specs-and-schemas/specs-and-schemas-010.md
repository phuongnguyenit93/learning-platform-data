# Bi-Directional Workflow with Provider Specifications and Separate Verification Evidence

## 1. Three Perspectives to Combine

In a microservices architecture, `order-service` calls `inventory-service` to read inventory. The consumer team writes Pact tests describing requests the client sends and responses it needs to read. Meanwhile, the provider team maintains a broader API specification, such as OpenAPI, describing endpoints published by `inventory-service`.

These two artifacts answer different questions:

- **Consumer contract (Pact):** which interactions does this consumer actually need the provider to satisfy?
- **Provider contract (e.g., OpenAPI):** which interface does the provider publish, including paths, methods, parameters, statuses, headers, and schemas?

The **bi-directional contract testing** workflow combines both directions of information. The contract management platform compares consumer expectations against the provider specification to assess compatibility. At the same time, the provider team supplies **separate verification evidence** showing that the implementation actually conforms to the specification it publishes.

Distinguish three activities:

1. Consumer tests produce expectations from how the client uses the API.
2. The provider contract describes the interface the provider claims to support.
3. Provider-side tests verify that the running implementation actually fulfills the provider contract.

**A specification matching a Pact does not by itself prove provider code is right.** If OpenAPI declares `quantity` as an integer yet the real controller returns a string, the spec and consumer contract may appear compatible while the application still violates the spec. Separate verification evidence catches that gap.

In the `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING` module, learners practice Pact JVM, Pact Broker, and Spring Cloud Contract from consumer interactions and provider verification to version management and CI/CD. This lesson belongs to the **Specs and Schemas** chapter, focusing on the bi-directional flow connecting consumer Pacts, provider specifications, and provider-side test evidence.

## 2. Overall Model

Suppose `order-service` calls:

~~~http
GET /v1/inventory/SKU-42 HTTP/1.1
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "SKU-42",
  "available": true,
  "quantity": 5
}
~~~

The consumer Pact can require that exact interaction. The provider OpenAPI describes `GET /v1/inventory/{sku}`, the `200` response, and the inventory object schema. Provider verification evidence comes from the `inventory-service` pipeline proving the implementation was tested against that provider contract.

~~~mermaid
flowchart TD
    A["Consumer code + Pact test"] --> B["Consumer contract: Pact"]
    C["Provider API design"] --> D["Provider contract: OpenAPI"]
    E["Provider implementation + test suite"] --> F["Provider verification evidence"]
    B --> G["Contract management platform"]
    D --> G
    F --> G
    G --> H["Compare consumer expectations against provider contract"]
    G --> I["Evaluate evidence for provider version"]
    H --> J{"Compatible and valid evidence?"}
    I --> J
    J -->|Pass| K["Basis for release/deploy decision"]
    J -->|Fail or missing| L["Investigate contract, implementation, or evidence"]
~~~

This diagram is a conceptual model. Exact APIs, metadata field names, evidence publishing methods, and deployment decision conditions depend on the platform and tool versions in use.

## 3. How Does Bi-Directional Differ from Consumer-Driven Contract Testing?

In **consumer-driven contract testing (CDC)** with Pact:

1. Consumer tests generate a Pact.
2. Consumer publishes the Pact to the Broker.
3. Provider fetches relevant Pacts.
4. Provider runs the verifier against the real implementation for each selected interaction.
5. Provider publishes verification results.

CDC provider verification tests Pact interactions directly. This fits well when provider and consumer want per-interaction verification and the provider can execute the Pact verifier.

In **bi-directional contract testing**:

1. Consumers still produce Pacts from client tests.
2. The provider publishes a provider contract, such as OpenAPI.
3. The platform compares consumer Pacts against the provider contract.
4. The provider runs its own test suite to prove its implementation conforms to the provider contract.
5. The provider publishes that result/evidence tied to the provider version.

| Aspect | CDC with provider Pact verification | Bi-directional |
|---|---|---|
| Consumer artifact | Pact from consumer tests | Pact from consumer tests |
| Provider artifact | Provider implementation invoked by verifier per Pact interactions | Provider contract, such as OpenAPI |
| Consumer expectation check | Verifier compares real responses against Pact | Platform compares Pact against provider contract |
| Implementation evidence | Pact provider verification result | Separate test result verifying implementation conforms to provider contract |
| Must provider run Pact verifier for every consumer Pact? | Yes, in standard CDC workflows | Not necessarily; provider may use its own test tooling |
| Key focus areas | State setup, per-interaction request/response and matchers | Provider spec quality, test coverage, and evidence trustworthiness |

Bi-directional **does not mean** consumer tests and provider tests exchange requests with each other twice. "Bi-directional" refers to combining **consumer-observed expectations** with **the provider-published contract**, alongside evidence that the provider implementation satisfies its own contract.

The two approaches can coexist. Some services continue with CDC; others with established OpenAPI specs and independent conformance suites can adopt the bi-directional flow where supported by the platform.

## 4. Consumer Pacts Describe What the Consumer Actually Uses

A consumer Pact does not need to copy the entire OpenAPI file. It describes the interactions the consumer code depends on.

For example, consumer `order-service` uses a client:

~~~java
public InventoryView getInventory(String sku) {
    return restClient.get()
        .uri("/v1/inventory/{sku}", sku)
        .accept(MediaType.APPLICATION_JSON)
        .retrieve()
        .body(InventoryView.class);
}
~~~

Pact JVM can describe the corresponding interaction:

~~~java
@Pact(consumer = "order-service", provider = "inventory-service")
RequestResponsePact availableInventory(PactDslWithProvider builder) {
    return builder
        .given("SKU-42 exists with five units")
        .uponReceiving("a request for SKU-42 inventory")
        .method("GET")
        .path("/v1/inventory/SKU-42")
        .headers(Map.of("Accept", "application/json"))
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .stringValue("sku", "SKU-42")
            .booleanValue("available", true)
            .integerType("quantity", 5))
        .toPact();
}
~~~

This is an illustrative DSL snippet, not a complete test class. A real project requires Pact JVM/JUnit 5 dependencies, the appropriate extension, consumer tests invoking the real client against the Pact Mock Server, and assertions on the data read by the client.

Components:

- `@Pact` identifies the consumer and provider pacticipants.
- `given(...)` describes the provider condition needed in CDC; in the bi-directional flow, it remains Pact metadata without automatically seeding provider data.
- `uponReceiving(...)` names the interaction.
- `method`, `path`, and `headers` describe the request the consumer sends.
- `willRespondWith()` plus status/body describe the response the client must handle.
- `integerType("quantity", 5)` expresses a Pact integer-type expectation, not a requirement that every response equal `5`.

A Pact is trustworthy when produced by tests that genuinely run the client. Hand-writing JSON or declaring interactions without asserting client behavior can yield contracts that fail to reflect how the consumer uses the API.

## 5. Provider Contracts Describe the API Surface

The provider can maintain an OpenAPI specification:

~~~yaml
openapi: 3.0.3
info:
  title: Inventory API
  version: 1.0.0
paths:
  /v1/inventory/{sku}:
    get:
      operationId: getInventory
      parameters:
        - name: sku
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Inventory information
          content:
            application/json:
              schema:
                type: object
                required:
                  - sku
                  - available
                  - quantity
                properties:
                  sku:
                    type: string
                  available:
                    type: boolean
                  quantity:
                    type: integer
                    format: int32
        "404":
          description: SKU not found
~~~

This is an illustrative OpenAPI fragment. A real specification must fully describe headers, security requirements, error schemas, response codes, formats, and relevant constraints.

The provider contract serves to:

1. Describe operations published by the provider.
2. Define request parameters and data types.
3. Describe status codes, response headers, and body schemas.
4. Express constraints representable in the specification format.
5. Supply a versioned artifact to compare against consumer contracts and link to test evidence.

A provider contract is typically broader than any single consumer Pact. OpenAPI can describe many endpoints, responses, and client profiles; a Pact focuses solely on one consumer's interactions.

### OpenAPI Does Not Describe All Business Rules

Stating `quantity` is an integer in a schema is not enough to express:

- If `quantity=0`, `available` must be `false`.
- Locked SKUs cannot be ordered.
- A tenant can only read inventory belonging to that tenant.
- When a warehouse is out of sync, the API must return a retryable error.

Some constraints can be partially expressed in OpenAPI, yet not all business behaviors can be represented or fully compared by compatibility tooling. Those rules require supplemental business/integration tests.

## 6. Why Is Separate Provider Verification Evidence Necessary?

| Provider contract | Real implementation | Observation |
|---|---|---|
| `quantity` is integer | Controller returns `quantity` as integer | Potentially conformant; test must confirm |
| `quantity` is integer | Controller serializes `quantity` as string | Implementation violates contract |
| Missing `404` response description | Controller has valid `404` business branch | Contract under-specifies this behavior |

If the platform only compares consumer Pacts against OpenAPI, the second case can look compatible on paper: both the provider spec and consumer expectations say `quantity` is an integer, yet the real code returns a string.

**Provider verification evidence** answers another question: for a specific provider version, which checks did the provider team execute to prove the implementation conforms to the provider contract?

Evidence can come from:

- HTTP integration tests running against a real Spring Boot server.
- Conformance tests using OpenAPI-aware tooling comparing actual requests/responses against schemas.
- Test suites covering operations, status codes, headers, and body schemas.
- Additional checks for authentication, authorization, error handling, and business rules that OpenAPI cannot fully express.

No single tool automatically proves every property of a provider. The provider team must define **test scope, data, endpoints, versions, and success criteria**, then publish evidence per platform-supported workflows.

## 7. Example Spring Boot Provider and Separate Tests

Illustrative controller:

~~~java
@RestController
@RequestMapping("/v1/inventory")
class InventoryController {

    private final InventoryService inventoryService;

    InventoryController(InventoryService inventoryService) {
        this.inventoryService = inventoryService;
    }

    @GetMapping("/{sku}")
    InventoryResponse getInventory(@PathVariable String sku) {
        return inventoryService.findBySku(sku)
            .map(item -> new InventoryResponse(
                item.sku(),
                item.quantity() > 0,
                item.quantity()
            ))
            .orElseThrow(() -> new ResponseStatusException(
                HttpStatus.NOT_FOUND,
                "Inventory item not found"
            ));
    }
}

record InventoryResponse(
    String sku,
    boolean available,
    int quantity
) {}
~~~

This is illustrative code, not an executed provider. Suppose the provider contract requires a `200` response containing string `sku`, boolean `available`, and integer `quantity`.

An HTTP integration test can check the response:

~~~java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class InventoryApiContractTest {

    @LocalServerPort
    int port;

    @Autowired
    InventoryFixture fixture;

    @BeforeEach
    void setUp() {
        fixture.replaceSku("SKU-42", 5);
    }

    @Test
    void returnsInventoryWithContractedTypes() {
        RestClient client = RestClient.create(
            "http://localhost:" + port
        );

        ResponseEntity<InventoryResponse> response = client.get()
            .uri("/v1/inventory/SKU-42")
            .retrieve()
            .toEntity(InventoryResponse.class);

        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.OK);
        assertThat(response.getBody()).isNotNull();
        assertThat(response.getBody().sku()).isEqualTo("SKU-42");
        assertThat(response.getBody().available()).isTrue();
        assertThat(response.getBody().quantity()).isEqualTo(5);
    }
}
~~~

This is also a structural example. `InventoryFixture` must be a test helper provided by the project; tests require proper imports, dependencies, test databases, and configuration. Deserializing responses into typed DTOs checks part of the shape, yet **is not automatically a full OpenAPI conformance test**.

To produce stronger evidence, provider CI can:

1. Run integration tests against the real server.
2. Use a suitable validator to compare HTTP responses against the published OpenAPI document.
3. Cover operations and response variants within the provider contract's scope.
4. Export results tagged with exact provider and contract versions.

With only one test for `GET /SKU-42`, never claim the entire provider contract is verified if the specification contains many untested operations.

## 8. Bi-Directional Flow Per Pipeline

### Consumer Pipeline

~~~text
1. Checkout order-service commit C120.
2. Run unit tests and Pact JVM consumer tests.
3. Consumer test invokes real client through Pact Mock Server.
4. Generate Pact artifact for inventory-service.
5. Publish Pact with consumer version C120 and corresponding branch.
~~~

The consumer does not need to download OpenAPI and write provider implementation tests. The consumer describes its **API consumption needs**.

### Provider Pipeline

~~~text
1. Checkout inventory-service commit P41.
2. Resolve OpenAPI provider contract tied to P41.
3. Start Spring Boot provider and test dependencies.
4. Run provider-side contract/conformance tests.
5. Verify implementation satisfies the provider contract.
6. Publish provider contract under provider version P41.
7. Publish verification evidence for P41 per platform-supported workflow.
~~~

The provider team owns **the specification and implementation evidence**. Never attach an old OpenAPI file from `main` to new provider code if the API changed.

### Comparison Platform

The contract management platform receives:

- Consumer Pact `C120`.
- Provider contract for `inventory` `P41`.
- Provider test evidence for `P41`.

The bi-directional workflow then compares consumer expectations against the provider contract and checks evidence status by version. Compatibility results are meaningful only when artifacts and evidence are linked to exact provider/consumer versions, branches, and contents.

## 9. Step-by-Step Through Contract Comparison

Consumer Pact expects:

~~~json
{
  "sku": "SKU-42",
  "available": true,
  "quantity": 5
}
~~~

Provider OpenAPI declares:

~~~yaml
type: object
required:
  - sku
  - available
  - quantity
properties:
  sku:
    type: string
  available:
    type: boolean
  quantity:
    type: integer
~~~

| Consumer expectation | Provider contract | Compatibility question |
|---|---|---|
| Response has `sku` | Has `sku` as string | Does the provider contract supply the field the consumer needs? |
| `available` is boolean | Has `available` as boolean | Are data types compatible? |
| `quantity` is integer | Has `quantity` as integer | Do type and format satisfy expectations? |
| HTTP status `200` | OpenAPI declares `200` response | Is the status the consumer needs described? |
| Request path has SKU | OpenAPI path has `{sku}` | Is the path parameter declared properly? |

This is the mental model for reading results; exact matching algorithms depend on the platform, OpenAPI version, Pact specification, and matchers/generators. Never assume every JSON Schema constraint or semantic rule translates completely between the two formats.

### Provider Contract Missing a Field

If OpenAPI drops `available` while the consumer Pact requires it, incompatibility will likely be flagged during comparison. Read report details to see whether the issue is a missing property, data type, response status, or path.

### Provider Contract Has the Field Yet Implementation Omits It

OpenAPI and Pact can match on paper. If provider test evidence exercises the endpoint and discovers `available` is absent, evidence must reflect the implementation failure. If the test suite fails to cover that endpoint or field, "test suite passed" is insufficient to claim the provider contract is fully implemented.

## 10. Versions and Branches Must Link Properly

| Artifact | Owner | Version to attach |
|---|---|---|
| Consumer Pact | Consumer | Consumer commit/build version |
| Provider contract | Provider | Provider commit/build version |
| Provider test evidence | Provider | Same provider version that was tested |

Example:

~~~text
order-service:
  version = C120
  branch  = feature/new-inventory-view
  artifact = Pact(C120, inventory-service)

inventory-service:
  version = P41
  branch  = main
  artifact = OpenAPI(P41)
  evidence = ProviderContractTests(P41)
~~~

Never attach provider contract `P40` with evidence `P41` and claim `P41` verified `P40` without clear contract/version linkage. Never use a branch name as a version; the same branch can contain many commits and many provider contracts.

### When Contract Changes While Code Has Not

If the provider updates OpenAPI while the implementation remains at `P41`, determine whether the new specification actually describes `P41` or is a proposal for the next version. Never publish a new contract as implemented by `P41` without matching test evidence.

### When Code Changes While Contract Has Not

New provider version `P42` may retain the exact same OpenAPI contract content. Even so, evidence must be tied to **`P42`**, because actual code changed and must be re-verified per workflow. Reusing the same spec content does not mean reusing `P41`'s test results.

## 11. Bi-Directional Does Not Replace Provider Implementation Tests

A common misconception:

> "PactFlow compared Pact against OpenAPI and reported compatible, so we no longer need provider tests."

This conclusion skips a step. Comparison can show that **consumer expectations fall within the described provider contract**, yet it does not prove the real implementation conforms to that specification.

| Evidence | What it proves | What it does not prove |
|---|---|---|
| Consumer Pact test PASS | Client behaves per described interactions | Real provider satisfies the interactions |
| OpenAPI parse/validation PASS | Specification file is structurally valid | Implementation conforms to the file |
| Pact/OpenAPI compatibility PASS | The two artifacts are compatible per supported matching | Provider runtime definitely returns right responses |
| Provider contract test PASS | Tested behaviors satisfy checked assertions/contracts | Untested endpoints or branches |
| Provider evidence published with right version | Test results exist linked to specific provider build | Every business, security, or runtime risk is covered |

A reliable release decision examines **both compatibility results and provider evidence**, while ensuring test suites cover appropriate scope.

## 12. Limits of OpenAPI in the Bi-Directional Flow

OpenAPI is useful for describing HTTP APIs, yet is not a complete simulation of all application behavior.

### Schemas and Matchers Are Not Identical

Pact uses matching rules to state when consumers need exact values, data types, patterns, or repeating structures. OpenAPI/JSON Schema has its own ways to express types, formats, required properties, enums, constraints, and composition.

When comparing, pay attention to:

- Is the field listed in `required` of the response object?
- How are `nullable` or union types expressed in the OpenAPI version?
- Does `format: int32`/`int64` match the range accepted by the consumer?
- Does `additionalProperties` allow fields outside the schema?
- Does the enum include every value the consumer accepts?
- Do arrays enforce suitable bounds and item types?

Never translate a Pact matcher into JSON Schema via string substitution. Rely on the platform's conversion/compatibility capabilities and understand their limits.

### Error Responses and Status Codes

A consumer may need to handle `404` or `409`. A provider contract describing only `200` will not express those error branches adequately. Conversely, OpenAPI may describe many responses a consumer does not use; Pact does not need to test every provider response.

### Authentication and Authorization

OpenAPI can declare security schemes and scopes. Yet it does not by itself prove JWT signatures, issuers, tenant policies, or Spring Security filter chains work properly. Those require dedicated provider-side security and integration tests.

### Business Rules

OpenAPI can describe types and structural constraints, yet invariants like `available` matching `quantity` require business logic tests. Schema-level compatibility does not guarantee these rules.

## 13. Designing High-Quality Provider Evidence

Provider evidence is useful only when it clearly answers:

1. **Which artifact?** Provider version, branch, contract revision.
2. **What was tested?** Operations, methods, status variants, request/response schemas.
3. **What was tested against?** Real Spring Boot app, test database, mocked external dependencies, or specific environment.
4. **What were the results?** PASS/FAIL, specific failures, test suite, and timestamp.
5. **What scope remains untested?** Which endpoints, responses, or policies sit outside coverage?

### Illustrative Coverage Matrix

| OpenAPI operation/response | Required provider test | Evidence |
|---|---|---|
| `GET /v1/inventory/{sku}` — `200` | SKU exists, response shape/type | PASS/FAIL |
| `GET /v1/inventory/{sku}` — `404` | SKU does not exist, error response | PASS/FAIL |
| `GET /v1/inventory/{sku}` — `401` | Missing/invalid credentials | PASS/FAIL |
| `GET /v1/inventory/{sku}` — `403` | Authenticated identity lacking permission | PASS/FAIL |

This is an illustrative scope; real APIs may have other statuses and security policies. A single test calling a success endpoint is insufficient to prove every response described in OpenAPI is properly implemented.

### Avoiding Tautological Tests

A test that merely reads an OpenAPI file and verifies it parses does not prove the Spring implementation returns conforming responses. Similarly, generating a DTO from OpenAPI and serializing it in a unit test does not prove controllers, filters, serialization configuration, and runtime endpoints work properly.

Good evidence involves **HTTP requests to the provider implementation** and comparing actual responses against specifications or independent assertions.

## 14. Provider Contract Verification Workflow with Spring

~~~mermaid
flowchart TD
    A["Checkout inventory-service P41"] --> B["Resolve OpenAPI contract linked to P41"]
    B --> C["Build Spring Boot application"]
    C --> D["Start server + test dependencies"]
    D --> E["Seed isolated fixtures"]
    E --> F["Run HTTP contract/conformance tests"]
    F --> G{"Implementation satisfies provider contract?"}
    G -->|No| H["Fail provider pipeline"]
    G -->|Yes| I["Publish provider contract P41"]
    I --> J["Publish provider verification evidence P41"]
    J --> K["Compatibility workflow with consumer Pacts"]
~~~

In practice, publishing the provider contract may occur before or after running tests depending on tooling. What matters is that contract content, provider version, and evidence are accurately linked, and the pipeline does not publish success before tests finish.

With Spring Boot, provider tests typically use:

- `@SpringBootTest(webEnvironment = RANDOM_PORT)` to test the real HTTP server.
- Test databases or Testcontainers to isolate data.
- Fixture builders to establish deterministic business state.
- `RestClient`/`WebTestClient` or an appropriate HTTP client to send requests.
- Validators/OpenAPI tooling to validate responses against selected schemas.

Never use production data or production credentials for provider evidence. Pin clocks, external service responses, and test identities whenever they influence responses.

## 15. Roles of Pact Broker, PactFlow, and Specification Tools

Open-source Pact Broker focuses on consumer-driven Pact workflows: storing Pacts, versions, provider verification results, and deployment/compatibility data within its version capabilities. Do not assume an OSS Broker automatically includes every bi-directional feature of commercial platforms.

PactFlow is a commercial platform in the Pact ecosystem supporting extended workflows, including bi-directional contract testing with provider contracts and separate provider evidence per product/plan capabilities. During real implementation, verify supported provider contract formats, evidence publishing mechanisms, metadata, and features in your licensed edition/plan.

OpenAPI validators or test frameworks run inside provider CI. They perform implementation checks; the contract management platform receives artifacts and evidence via supported integrations.

| Component | Primary responsibility |
|---|---|
| Pact JVM consumer test | Creates consumer expectations and tests the client |
| OpenAPI/provider contract | Describes the interface published by the provider |
| Spring provider tests | Verifies the real implementation |
| OpenAPI conformance/validator | Checks HTTP behavior against provider specification within supported scope |
| Pact Broker/PactFlow | Stores, links, compares artifacts and results per workflow |
| CI/CD | Runs tests, publishes exact versions, enforces release gates, and deploys |

## 16. How Can Spring Cloud Contract Fit?

Spring Cloud Contract (SCC) has its own DSL and workflow for describing contracts, generating provider tests, and producing consumer stubs. In an architecture using both SCC and Pact:

- Consumers can use Pact to describe interactions they actually need.
- Providers can manage OpenAPI as the provider contract.
- SCC can continue generating tests/stubs for boundaries already using SCC.
- Provider-side conformance evidence can come from SCC test suites or other tools **if** the platform workflow accepts and links evidence to the exact provider contract/version.

Never assume an SCC DSL file automatically equals OpenAPI or is automatically understood by a bi-directional platform as a provider contract. Verify supported formats, any conversion steps, and the authoritative contract source.

If the provider uses SCC-generated tests, understand what those tests verify: requests/responses generated from contract DSL, whether the real implementation satisfies them, and what format evidence is exported in. Passing tests alone does not mean the platform has received provider verification evidence.

## 17. Failure Scenarios in the Bi-Directional Flow

| Symptom | Possible cause | Remediation |
|---|---|---|
| Consumer Pact mismatches OpenAPI | Missing path, method, response, property, or type | Read compatibility report; inspect consumer expectations and provider contract |
| OpenAPI matches Pact yet provider returns wrong type | Implementation violates spec; evidence missing or incomplete | Run HTTP conformance tests on provider version |
| Provider evidence attached to wrong version | Pipeline mismatched SHA/branch/artifact | Fix publish metadata; re-run tests for exact artifact |
| New provider contract with stale evidence | Code/spec published out of sync | Re-link contract revision with tested provider version |
| Consumer Pact passes yet compatibility fails | Mock Server tests only client; provider spec may lack coverage | Inspect provider contract and matching rules |
| Compatibility passes yet release gate lacks evidence | Provider-side tests unpublished or invalid evidence | Complete test/publish steps per supported workflow |
| Only schema parsing tests exist | HTTP implementation never tested | Add integration/conformance tests |
| OpenAPI omits `401`/`403` | Spec fails to reflect security behavior | Add response/security docs and security tests |
| SCC tests pass yet platform sees no evidence | Unsupported integration/export missing | Configure appropriate evidence publishing |
| Spec changes while consumer Pact stays unchanged | Provider contract may be broader or changed outside consumer usage | Review consumer expectations and affected consumers |

### Example: Spec Declares `quantity` as Integer While Provider Returns String

Provider OpenAPI:

~~~yaml
quantity:
  type: integer
~~~

Actual response:

~~~json
{
  "sku": "SKU-42",
  "available": true,
  "quantity": "5"
}
~~~

The consumer Pact may require `quantity` to be an integer. Provider contract and Pact appear aligned on integer, yet the runtime response returns a string. Document compatibility checks do not replace provider evidence. An HTTP conformance test hitting the endpoint must catch this mismatch.

## 18. Selecting Provider Test Scope

You do not need an independent test for every possible data value, yet you must cover aspects of the provider contract that consumers and release workflows rely on:

1. Every significant operation and method.
2. Path/query/header parameters with meaningful constraints.
3. Response status codes used by consumers.
4. Required properties, types, formats, and enums.
5. Authentication/authorization if published in the provider contract.
6. Error responses and content types.
7. Business rules not fully expressible in schemas.

A test matrix can be grouped by operation and response, yet **coverage must track the actual provider contract version**. When OpenAPI changes, the pipeline should recognize the new contract revision and re-evaluate corresponding evidence.

A consumer does not need to test the entire provider API. If OpenAPI defines 30 endpoints while `order-service` calls only 2, the consumer Pact need only express `order-service`'s interactions. Provider evidence is responsible for checking the provider contract across the scope designed for the provider's test suite; other consumers maintain their own Pacts expressing their needs.

This is why the two artifacts complement each other:

- Pact avoids forcing consumers to know the provider's entire API.
- OpenAPI avoids forcing providers to maintain a separate spec per consumer.
- Provider tests verify that the implementation conforms to the published contract.

## 19. Managing Provider Contract Changes

Suppose OpenAPI adds:

~~~yaml
properties:
  sku:
    type: string
  available:
    type: boolean
  quantity:
    type: integer
  reservable:
    type: boolean
~~~

Adding an optional property leaves many consumers compatible. Changing `quantity` from integer to string or removing `available` can impact consumers relying on those fields.

The workflow should include:

1. Edit OpenAPI in provider source control.
2. Create a new provider version/build.
3. Run lint/schema validation on the specification.
4. Run provider-side tests against the new implementation.
5. Publish provider contract and evidence under the same version.
6. Compare against published consumer Pacts.
7. Review compatibility results and deployed consumers.
8. Deploy only per policy after sufficient evidence exists.

Never edit a provider contract directly inside the platform while bypassing source control if your organization requires auditability and reproducibility. Contract artifacts must trace back to the commit/build that produced them.

### Additive Changes Are Not Always Safe

Adding an optional field is usually low-risk for tolerant consumers, yet can impact clients with strict deserializers or closed schemas. Conversely, adding a newly required field can deprive older consumers of data they expect. Evaluate matchers and actual consumer behavior rather than relying solely on "additive" or "breaking" labels.

## 20. Evidence Must Be Attached to the Exact Provider Version

~~~text
Provider version P41:
  OpenAPI hash: abc123
  Provider contract tests: PASS

Provider version P42:
  OpenAPI hash: def456
  Provider contract tests: NOT RUN
~~~

Never use `P41`'s evidence to claim `P42` conforms to OpenAPI `def456`. Even if code changed by a single line or the contract only added one field, the new provider version must produce fresh evidence per the defined workflow.

If `P42` publishes two different provider contracts because a pipeline pulled the wrong branch file, compatibility data becomes ambiguous. Use:

- Immutable provider versions (commit SHA/build ID).
- Provider branch metadata.
- Contract artifact/revision or digest.
- Evidence linked to the exact provider version and contract content.

Exact metadata fields vary by platform, yet **the relationship between artifact and evidence must remain traceable**.

## 21. Release Gates in the Bi-Directional Workflow

Before deploying consumer `C120`, the organization needs to know:

- Has consumer Pact `C120` been published?
- Which provider contract version is being compared?
- Does the provider contract satisfy consumer expectations?
- Which provider implementation version will run in the environment?
- Does provider evidence for that version PASS and match the exact contract?
- Do other deployed consumers remain compatible with any provider changes?

~~~mermaid
flowchart TD
    A["Consumer C120 Pact published"] --> D["Compatibility workflow"]
    B["Provider P41 OpenAPI published"] --> D
    C["Provider P41 conformance evidence published"] --> D
    D --> E{"Consumer contract compatible?"}
    E -->|No| F["Investigate contract mismatch"]
    E -->|Yes| G{"Provider evidence valid for P41?"}
    G -->|No / missing| H["Run/fix provider tests and publish evidence"]
    G -->|Yes| I["Evaluate deployment compatibility"]
    I --> J{"Target environment safe?"}
    J -->|No / unknown| K["Block or investigate release"]
    J -->|Yes| L["Deploy the exact tested artifact"]
~~~

This is general workflow logic, not exact CLI syntax for a specific PactFlow version. Release gates should evaluate both compatibility and evidence per platform rules. If either part is missing, never automatically treat it as PASS.

## 22. What Happens If a Provider Contract Lacks Evidence?

~~~text
Consumer Pact C120: published
Provider OpenAPI P41: published
Compatibility: PASS
Provider implementation evidence: missing
~~~

This means consumer expectations align with the provider contract under supported comparison rules, yet no published evidence demonstrates that implementation `P41` actually implements that contract.

A workflow may classify this state as **ineligible** under release policy. Never treat compatibility PASS as final approval if policy requires provider evidence.

The opposite case:

~~~text
Provider OpenAPI P41: published
Provider evidence: PASS
Consumer Pact C120: published
Compatibility: FAIL
~~~

The provider may conform to its own OpenAPI, yet that contract fails to meet consumer needs. Passing provider tests does not make consumer expectations disappear. Both evidence streams must be read independently.

## 23. Relationship to Traditional Provider Verification

| Project condition | Approach to consider |
|---|---|
| Both provider and consumer use Pact; provider can fetch and verify all relevant Pacts | CDC provider verification |
| Provider already maintains OpenAPI and an independent conformance suite; platform supports bi-directional | Provider contract + separate evidence |
| Some consumers/providers use Pact, others use OpenAPI workflows | Combine per boundary, keeping rules clear |
| API has rich semantic/business rules outside schemas | Add provider integration/business tests under either workflow |

Do not migrate an entire organization solely for a new workflow. Pilot on one boundary with a trustworthy provider spec, maintained consumer Pacts, and a provider CI capable of emitting evidence.

## 24. Hands-On Exercise: Inventory API

**Context:** `order-service` reads inventory from `inventory-service`. The consumer uses Java/Spring with Pact JVM tests. The provider publishes OpenAPI and runs Spring Boot.

Consumer interaction:

~~~http
GET /v1/inventory/SKU-42
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "SKU-42",
  "available": true,
  "quantity": 5
}
~~~

The provider contract declares `sku` as string, `available` as boolean, and `quantity` as integer. The provider team has an independent test suite.

### Requirements

1. Write Pact DSL for the consumer interaction and explain which test invokes the real client.
2. Write the OpenAPI fragment describing path parameter `sku` and response `200`.
3. Write a Spring Boot provider integration test calling the endpoint over HTTP and validating the body.
4. List additional tests needed for `404`, `401`, and `403` if the API supports these responses.
5. Explain why verifying that OpenAPI YAML parses cleanly does not prove the implementation is correct.
6. Suppose both OpenAPI and Pact state `quantity` is an integer, yet the provider returns `"5"` as a string. Which step must catch this?
7. Suppose compatibility passes yet provider evidence is unpublished. How should the release gate react?
8. Provider renames `available` to `inStock`. Identify which consumer expectations are affected and which evidence must update.
9. Provider `P42` uses the same OpenAPI as `P41` while code changed. Why must evidence attach to `P42`?
10. Describe the metadata linking Pact `C120`, OpenAPI `P42`, and provider test evidence `P42`.
11. Compare this workflow against a provider running the Pact verifier interaction by interaction from the Broker.
12. Identify two inventory business rules that cannot be inferred from schema alone and propose supplemental tests.

### Suggested Provider Test Design

~~~java
@Test
void inventoryResponseConformsToProviderContract() {
    // Arrange: seed SKU-42 using an isolated test fixture.
    // Act: send HTTP GET to the Spring Boot provider.
    // Assert: status, Content-Type and JSON body.
    // Additional: validate response against the exact versioned OpenAPI document.
}
~~~

This is illustrative pseudocode, not an executed test. Learners must determine how to integrate an actual OpenAPI validator into the project's Java/Spring build.

## 25. Checklist Before Adopting the Bi-Directional Workflow

- [ ] Consumer Pacts are generated by tests invoking real clients, not hand-written artifacts.
- [ ] Provider contracts use a format/version supported by the platform.
- [ ] OpenAPI accurately describes paths, methods, parameters, statuses, headers, schemas, and security.
- [ ] Provider contracts tie to the exact provider version and branch.
- [ ] Provider CI executes tests against the real implementation, not just spec parsing.
- [ ] Provider evidence defines clear scope: operations, responses, environment, and test suite.
- [ ] Evidence publishes linked to the exact provider version and contract revision.
- [ ] Compatibility results are read separately from provider verification evidence.
- [ ] Consumer expectations and provider schemas are compared under actual matching/compatibility rules.
- [ ] Business rules inexpressible in OpenAPI have dedicated tests.
- [ ] Missing evidence or missing deployment metadata never counts as PASS.
- [ ] CI/CD deploys the exact artifact that was verified.
- [ ] Spring Cloud Contract/Pact/OpenAPI integrate via supported formats rather than assumed equivalence.
- [ ] Secrets and real data never appear in Pacts, OpenAPI examples, or logs.

## 26. Summary

**The bi-directional workflow with provider specifications and separate verification evidence** combines three perspectives: consumer Pacts describe actual client needs; provider contracts such as OpenAPI describe the interface published by the provider; and provider-side tests supply implementation evidence against the provider contract.

A contract management platform can compare the two artifacts to assess compatibility, yet **spec comparison does not replace testing provider code**. With Java/Spring, consumers continue using Pact JVM to test clients; providers maintain OpenAPI, run HTTP conformance/integration tests against real Spring Boot instances, and publish evidence linked to exact versions. Business rules, security, and behaviors beyond schema expressiveness still require specialized tests.

When consumer Pacts, provider specifications, and provider evidence are versioned and accurately linked in CI/CD, teams can release independently with clear visibility into **what consumers need, what providers promise, and how thoroughly implementations have been verified**.
