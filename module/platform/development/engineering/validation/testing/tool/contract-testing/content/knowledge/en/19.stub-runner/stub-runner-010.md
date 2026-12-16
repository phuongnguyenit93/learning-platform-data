# Distinguishing Standalone WireMock Mocks from a Complete Contract Workflow

WireMock is a tool for creating HTTP mock servers and stubs: a test or application sends requests to a simulated endpoint, WireMock matches configured criteria, and it returns predefined responses. This is great for testing HTTP clients, simulating network errors, producing deterministic responses, or isolating external dependencies.

However, **a standalone WireMock stub does not automatically become a consumer-driven contract, nor does it prove the real provider satisfies a contract**. If a developer manually writes a mapping returning HTTP 201 with sample JSON, that mapping describes only the mock server's behavior. It does not generate a Pact, run provider verification, store compatible versions in Pact Broker, or determine which consumer/provider versions are safe to deploy.

In the Java/Spring ecosystem, distinguish three levels of usage:

1. **Standalone WireMock:** tests manually define request matchers and response mappings; commonly used in consumer unit/component/integration tests.
2. **Contract-generated stubs:** Spring Cloud Contract (SCC) builds mappings/artifacts from contract sources; Stub Runner downloads and starts stubs for consumers.
3. **Complete contract testing workflow:** consumers capture expectations, contracts are versioned, provider implementations are verified, results are stored, and CI/CD gates compatibility before deployment.

This lesson explains how to distinguish those three levels, use WireMock in its proper role within Java/Spring, combine it cleanly with Pact, Pact Broker, and Spring Cloud Contract, and spot signs that mocks are being mistaken for compatibility evidence.

## 1. What is standalone WireMock?

WireMock provides an HTTP server configurable via Java code or mapping files. Tests define:

- Which requests match: method, URL/path, query, headers, cookies, body, or JSONPath.
- Which responses to return: status, headers, body, delay, chunked responses, or faults.
- Verification of which requests hit the mock server.
- Scenarios/state to simulate sequences of behavior.

Example: Order Service acts as consumer calling Inventory Service. In tests, WireMock simulates Inventory Service:

```java
WireMockServer inventoryMock =
    new WireMockServer(options().dynamicPort());

inventoryMock.start();

inventoryMock.stubFor(
    post(urlEqualTo("/api/reservations"))
        .withHeader("Content-Type", containing("application/json"))
        .withRequestBody(
            matchingJsonPath("$.sku", equalTo("SKU-TEST-801"))
        )
        .willReturn(
            aResponse()
                .withStatus(201)
                .withHeader("Content-Type", "application/json")
                .withHeader(
                    "Location",
                    "/api/reservations/res-test-801"
                )
                .withBody("""
                    {
                      "reservationId": "res-test-801",
                      "status": "RESERVED"
                    }
                    """)
        )
);
```

The test points its client to the mock server, sends a request, and checks that the client parses the reservation ID. Here WireMock acts as a **fake dependency**.

It returns the expected response because the test told it to. No live Inventory Service needs to run for this mapping to succeed.

### 1.1. What can WireMock do?

| Capability | Meaning in tests |
|---|---|
| Request/response stubbing | Simulates APIs called by the client |
| Request matching | Responds only when method/path/headers/body match |
| Request verification | Confirms the client sent expected requests |
| Scenarios/state | Simulates flows like `pending` → `completed` |
| Faults/delays | Simulates timeouts, connection resets, or slow responses |
| Mapping files | Persists stub configs as reusable JSON |
| Dynamic ports | Runs test servers on dynamically allocated ports |
| Admin API | Registers/removes mappings and resets request journals |

WireMock enables deep client testing, yet these features alone do not create a contract lifecycle across multiple consumers and providers.

## 2. A standalone mock is not provider evidence

Suppose a test contains the mapping:

```java
stubFor(
    get(urlEqualTo("/api/stock/SKU-TEST-801"))
        .willReturn(
            okJson("""
                {
                  "sku": "SKU-TEST-801",
                  "availableQuantity": 5
                }
                """)
        )
);
```

The consumer calls the endpoint and receives valid JSON. A passing test proves:

- The client can send a GET request to the mock endpoint.
- The WireMock mapping matched the request and returned the response.
- The client parses the response and executes the logic under test.

The test **does not prove**:

- The real Inventory Service exposes that endpoint.
- The real provider returns HTTP 200.
- The real provider sets the expected `Content-Type`.
- The real provider returns the same fields and data types as the mapping.
- Provider authentication, authorization, database, and serializers work.
- The provider version slated for deployment is compatible with this consumer.

Therefore, report accurately: "consumer client test passed against WireMock stub." Never write "Inventory Service provider verification passed" when no tests ran against the provider implementation.

## 3. Three commonly confused layers

| Approach | Who defines the response? | Runs real provider? | Versions contracts? |
|---|---|---|---|
| Standalone WireMock | Test/mapping author | No | Not built-in |
| SCC contract-generated stub | Contract source and generator | Not when consumer runs stub | Possible via source control and artifact repos |
| Pact consumer test | Consumer Pact DSL/test creates interactions | Not during consumer test | Pact file publishable to Broker |
| Pact provider verification | Published Pact and provider verifier | Yes, against provider boundary | Broker stores verification results by version |
| SCC provider verification | SCC Groovy/YAML and generated tests | Yes, against provider boundary | Managed via contract source and CI/artifact workflows |
| E2E/integration test | System test scenario | May involve multiple real services | Does not replace a contract registry |

Mock servers are still highly valuable—they simply answer a narrower question. A consumer may rely on WireMock for scenarios hard to reproduce against real providers, while contract workflows verify shared interaction boundaries accepted by both sides.

## 4. What comprises a complete contract testing workflow?

A consumer-driven contract testing workflow typically includes:

1. Consumer defines interactions the client genuinely needs.
2. Consumer test runs real client code against a mock server/contract test harness.
3. Contract artifact is generated from interactions and tied to the consumer application version.
4. Contract is published to a registry/Broker or managed via source/artifact workflows.
5. Provider selects contracts to verify.
6. Provider verifier replays interactions against the real provider implementation under matching provider states.
7. Verification results are recorded against both provider version and contract version.
8. Deployment pipeline verifies compatibility with supported consumer/provider versions.
9. After deployment, systems record which version is actually running.

Mock servers appear at step 2. Versioning, provider verification, evidence tracking, and deployment compatibility do not materialize automatically simply because WireMock appears in a test.

```mermaid
flowchart TD
    A[Consumer defines required interaction] --> B[Consumer test uses mock server]
    B --> C[Create contract artifact]
    C --> D[Publish versioned contract]
    D --> E[Provider selects contract]
    E --> F[Verify against real provider boundary]
    F --> G[Publish verification result]
    G --> H[Compatibility gate]
    H --> I[Deploy compatible application version]
    I --> J[Record actual deployment]
```

This workflow creates evidence on both consumer and provider sides. Without provider verification, teams know only what the consumer expects—not whether the provider implementation satisfies it.

## 5. Standalone WireMock in a Spring Boot consumer test

Suppose Order Service has an HTTP client:

```java
public class InventoryClient {

    private final RestClient restClient;

    public InventoryClient(RestClient restClient) {
        this.restClient = restClient;
    }

    public ReservationResponse reserve(
            ReservationRequest request) {

        return restClient.post()
            .uri("/api/reservations")
            .body(request)
            .retrieve()
            .body(ReservationResponse.class);
    }
}
```

Tests can launch a WireMock server and point `RestClient`'s base URL to its dynamic port. The snippet below illustrates the idea; property injection depends on Spring Boot and WireMock versions:

```java
@SpringBootTest
class InventoryClientTest {

    static WireMockServer inventory;

    @BeforeAll
    static void startMock() {
        inventory = new WireMockServer(
            WireMockConfiguration.options().dynamicPort()
        );
        inventory.start();
    }

    @AfterAll
    static void stopMock() {
        inventory.stop();
    }

    @Test
    void mapsReservationResponse() {
        inventory.stubFor(
            post(urlEqualTo("/api/reservations"))
                .willReturn(
                    aResponse()
                        .withStatus(201)
                        .withHeader(
                            "Content-Type",
                            "application/json"
                        )
                        .withBody("""
                            {
                              "reservationId": "res-test-801",
                              "status": "RESERVED"
                            }
                            """)
                )
        );

        // Configure InventoryClient with inventory.baseUrl()
        // then invoke the client and assert domain results.
    }
}
```

Crucially, the test calls the real `InventoryClient`, not the mapping directly. WireMock controls external dependencies while the client performs real application serialization/deserialization and mapping.

### 5.1. Verifying requests sent to WireMock

You can verify that the client sends the expected method/path/headers/body:

```java
inventory.verify(
    postRequestedFor(urlEqualTo("/api/reservations"))
        .withHeader(
            "Content-Type",
            containing("application/json")
        )
        .withRequestBody(
            matchingJsonPath(
                "$.quantity",
                equalTo("2")
            )
        )
);
```

This is request verification against a mock server. It shows requests reached WireMock and matched criteria. It is not provider verification, because requests never hit the real Inventory Service.

## 6. Standalone mappings can drift from the real API

A team writes a manual WireMock mapping in tests:

```json
{
  "request": {
    "method": "POST",
    "url": "/api/reservations"
  },
  "response": {
    "status": 201,
    "headers": {
      "Content-Type": "application/json"
    },
    "jsonBody": {
      "reservationId": "res-test-801",
      "status": "RESERVED"
    }
  }
}
```

Later the real provider changes its API to return:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "res-test-801",
  "state": "RESERVED"
}
```

The WireMock mapping does not update automatically. Consumer tests stay green because they keep receiving the old mocked response. This is **contract drift**: mocks and providers no longer describe the same interaction.

Drift happens easily when consumers and providers sit in separate repositories, mappings are copy-pasted, no owner maintains them, provider releases skip consumer contracts, or stub artifacts lack versions and provenance.

To curb drift, generate stubs from an owned, versioned contract source and run provider verification before publishing artifacts to consumers.

## 7. When should you use standalone WireMock?

Standalone WireMock excels when isolating a dependency or checking client behavior without needing a shared contract lifecycle.

Examples:

- Testing client retries on HTTP 503.
- Testing timeouts or connection resets.
- Simulating HTTP 429 rate limits and `Retry-After`.
- Testing multi-page pagination.
- Simulating malformed responses to verify error handling.
- Checking whether clients send correlation or idempotency headers.
- Testing fallbacks when dependencies are unavailable.
- Creating deterministic tests for rare execution branches.

These cases often require fine-grained test-level mock control. Not every mapping needs publishing to Pact Broker or an artifact repository.

### 7.1. Simulating errors and latency

Example returning 503:

```java
stubFor(
    get(urlEqualTo("/api/stock/SKU-TEST-801"))
        .willReturn(
            aResponse()
                .withStatus(503)
                .withHeader("Retry-After", "3")
                .withBody("""
                    {"code":"INVENTORY_UNAVAILABLE"}
                    """)
        )
);
```

Or simulating delay:

```java
stubFor(
    get(urlEqualTo("/api/stock/SKU-TEST-801"))
        .willReturn(
            aResponse()
                .withStatus(200)
                .withFixedDelay(1500)
                .withHeader("Content-Type", "application/json")
                .withBody("""
                    {"sku":"SKU-TEST-801","availableQuantity":5}
                    """)
        )
);
```

This validates consumer timeout/retry behavior cleanly. Avoid dumping every fault-injection mapping into public contracts if consumer and provider do not formally commit to those scenarios as shared interactions.

## 8. When is WireMock not enough?

Standalone WireMock is insufficient when answering questions such as:

- Does the provider version about to release satisfy consumer expectations?
- Are currently deployed consumer versions still compatible with the new provider?
- Which consumers depend on a field, header, or status about to be removed?
- Which verification result corresponds to which provider commit and contract revision?
- Can deployment proceed safely into a specific environment?
- Was a stub artifact generated from a verified contract?

These questions require contract lifecycles, versioning, provider verification, and compatibility policies. WireMock can act as a test server, but cannot supply the entire workflow alone.

## 9. Pact consumer tests: mock server generates a Pact, not manual mappings

In Pact, consumer tests define interactions via the Pact DSL. Pact JVM provides a mock server for the test; consumer code sends requests to that server. Once interactions execute and assertions pass, a Pact JSON file is generated as the contract.

Illustrative Pact JVM example:

```java
@Pact(consumer = "OrderService", provider = "InventoryService")
RequestResponsePact reserveStock(
        PactDslWithProvider builder) {

    return builder
        .given("stock is available")
        .uponReceiving("a reservation request")
        .path("/api/reservations")
        .method("POST")
        .headers(Map.of(
            "Content-Type", "application/json"
        ))
        .body(new PactDslJsonBody()
            .stringValue("orderId", "ord-test-801")
            .stringValue("sku", "SKU-TEST-801")
            .integerType("quantity", 2))
        .willRespondWith()
        .status(201)
        .headers(Map.of(
            "Content-Type", "application/json"
        ))
        .body(new PactDslJsonBody()
            .stringType("reservationId", "res-test-801")
            .stringValue("status", "RESERVED"))
        .toPact();
}
```

This illustrates the DSL; imports, annotations, and test runners must match your Pact JVM version. In real tests, invoke Order Service's HTTP client against the Pact mock server and assert client outputs. Declaring a `@Pact` method without executing consumer code provides incomplete consumer integration evidence.

Pact's mock server is not a manual WireMock mapping. It is built from interaction DSL and produces Pact artifacts publishable to a Broker.

## 10. Pact Broker adds lifecycle and version evidence

Pact Broker stores Pacts and metadata across application versions. A typical workflow:

1. Consumer CI runs Pact consumer tests.
2. Pact JSON is published under the consumer application version.
3. Provider CI selects Pacts to verify per selectors/policies.
4. Provider verifier replays interactions against the real provider.
5. Provider CI publishes verification results.
6. Deployment pipeline checks compatibility using `can-i-deploy` for the target environment.
7. Post-deploy, systems record which application version is live.

Example version metadata:

```text
Consumer pacticipant: OrderService
Consumer version: 4f2c301a
Provider pacticipant: InventoryService
Provider version: 82d9b17c
Target environment: production
```

Pact Broker is more than file upload storage. It links contract contents, consumer/provider versions, verification results, and deployment/release metadata.

A handwritten WireMock mapping lacks all of this metadata by default. To use mappings inside a versioned workflow, teams must manually build storage, ownership, versioning, provenance, and provider checks.

## 11. Pact provider verification does not test against a mock server

Provider verification must run the verifier against the provider implementation. The verifier reads published Pacts and sends interactions to the provider endpoint/test harness.

High-level flow:

```mermaid
sequenceDiagram
    participant C as Consumer CI
    participant B as Pact Broker
    participant V as Provider verifier
    participant P as Provider implementation
    C->>B: Publish Pact with consumer version
    V->>B: Select Pact versions
    B-->>V: Pact content
    V->>P: Send interaction request
    P-->>V: Actual response
    V->>V: Compare with Pact expectations
    V->>B: Publish verification result
```

If the verifier hits a WireMock mapping built from the Pact itself, tests only prove the mock server matches the Pact—not the real Inventory Service.

Provider states must seed preconditions in the provider test environment—for example, stock available for the test SKU. Never use a test double to simulate the exact response boundary under verification.

## 12. Spring Cloud Contract: one contract source, two outputs

Spring Cloud Contract uses Groovy/YAML DSL as its contract source. From that source, SCC can:

- Generate provider-side tests invoking the provider implementation and asserting responses.
- Generate stub mappings for consumers.
- Package stub mappings into a JAR.
- Let consumers fetch and launch stubs via Stub Runner.

Example contract:

```groovy
Contract.make {
    description 'Create a stock reservation'

    request {
        method POST()
        url '/api/reservations'
        headers {
            contentType(applicationJson())
        }
        body(
            orderId: 'ord-test-801',
            sku: 'SKU-TEST-801',
            quantity: 2
        )
    }

    response {
        status CREATED()
        headers {
            contentType(applicationJson())
            header(
                'Location',
                '/api/reservations/res-test-801'
            )
        }
        body(
            reservationId: 'res-test-801',
            status: 'RESERVED'
        )
    }
}
```

From the same contract, two branches emerge:

```mermaid
flowchart TD
    A[SCC Groovy/YAML contract] --> B[Generated provider test]
    A --> C[Generated WireMock mapping]
    B --> D[Run against real Spring provider]
    D --> E[Provider verification result]
    C --> F[Package stub JAR]
    F --> G[Stub Runner]
    G --> H[Consumer client test]
```

Generated WireMock mappings in the stub branch execute on a WireMock runtime, yet originate from SCC contracts. That differs fundamentally from developers hand-writing mappings with zero provider verification.

**Stub Runner is not a provider verifier.** It launches stubs for consumer tests; provider verification is the separate branch running against the provider implementation.

## 13. What does Spring Cloud Contract Stub Runner do?

Stub Runner helps consumer projects download and run stubs by artifact coordinates, typically from a local or remote Maven repository. A consumer test can configure:

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example:inventory-service:4.2.0:stubs",
    stubsMode = StubRunnerProperties.StubsMode.REMOTE
)
class InventoryClientContractTest {
    // Inventory client calls the endpoint started by Stub Runner.
}
```

Coordinates are illustrative. Consumers configure repositories, dependencies, ports, or service discovery so the HTTP client points to the stub server.

Stub Runner launches stub mappings for declared services; in common HTTP setups, the underlying runtime is WireMock. However, **Stub Runner adds artifact resolution, coordinates, version selection, and lifecycle management for contract-generated stubs**. It is not merely an ad-hoc WireMock instance inside one test.

### 13.1. Benefits over isolated handwritten mappings

| Handwritten WireMock mapping | SCC Stub Runner |
|---|---|
| Mapping lives inside test or test resources | Stub comes from versioned artifact coordinates |
| Team manually maintains and syncs mappings | Mappings generated from contract source |
| No built-in provider verification | Pairs with separate generated provider tests |
| No built-in repository provenance | Artifact repository can store version/digest/provenance |
| Tests manually start/configure servers | Runner manages stub servers from configuration |
| No built-in compatibility gate | Can integrate with provider test/release pipelines |

Standalone WireMock remains more flexible; Stub Runner shines when multiple consumers need a shared, governed stub artifact.

## 14. Comparing three ways to author stubs

### 14.1. WireMock Java API

```java
stubFor(
    get(urlEqualTo("/api/stock/SKU-TEST-801"))
        .willReturn(
            okJson("""
                {"sku":"SKU-TEST-801","availableQuantity":5}
                """)
        )
);
```

The test author defines responses directly. Ideal for local tests, fault injection, and client-specific behaviors.

### 14.2. WireMock JSON mapping

```json
{
  "request": {
    "method": "GET",
    "url": "/api/stock/SKU-TEST-801"
  },
  "response": {
    "status": 200,
    "headers": {
      "Content-Type": "application/json"
    },
    "jsonBody": {
      "sku": "SKU-TEST-801",
      "availableQuantity": 5
    }
  }
}
```

Mappings can live in resources and be reused. Still, JSON files alone neither verify providers nor generate version compatibility evidence.

### 14.3. Spring Cloud Contract DSL

```groovy
Contract.make {
    request {
        method GET()
        url '/api/stock/SKU-TEST-801'
    }
    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            sku: 'SKU-TEST-801',
            availableQuantity: 5
        )
    }
}
```

SCC uses the contract source to generate provider tests and stub mappings. Running generated provider tests against the implementation yields provider-side evidence for that interaction.

The difference is not that all three can return JSON. The difference lies in **source of truth, ownership, artifact generation, and verification process**.

## 15. WireMock scenarios are not provider states

WireMock supports scenarios that shift responses across a sequence of requests. For example, a mock returns `PENDING` first and `COMPLETED` next:

```java
stubFor(
    get(urlEqualTo("/api/operations/op-test-801"))
        .inScenario("operation lifecycle")
        .whenScenarioStateIs(Scenario.STARTED)
        .willReturn(okJson("""
            {"operationId":"op-test-801","status":"PENDING"}
            """))
        .willSetStateTo("completed")
);

stubFor(
    get(urlEqualTo("/api/operations/op-test-801"))
        .inScenario("operation lifecycle")
        .whenScenarioStateIs("completed")
        .willReturn(okJson("""
            {"operationId":"op-test-801","status":"COMPLETED"}
            """))
);
```

This is **mock server state**. It changes mapping behavior based on request history.

Provider states in Pact/SCC serve a different purpose: preparing the provider implementation's state so an interaction can be verified. For example, the provider database needs operation `op-test-801` in `PENDING` state. Mock scenarios never create real records or state in the provider database.

| Concept | Where state lives | Purpose |
|---|---|---|
| WireMock scenario | Mock server | Transitions simulated responses |
| Pact provider state | Provider test environment | Prepares preconditions for provider verification |
| SCC test setup/state | Provider test environment/base class | Prepares data for generated tests |
| Business workflow state | Live system | Runtime domain state |

Never label WireMock scenario state as "provider state" if doing so tricks readers into thinking the real provider was seeded.

## 16. What are the limits of WireMock request verification?

WireMock can assert that requests arrived:

```java
verify(
    1,
    postRequestedFor(urlPathEqualTo("/api/reservations"))
        .withHeader("Accept", containing("application/json"))
        .withRequestBody(
            matchingJsonPath("$.quantity", equalTo("2"))
        )
);
```

This proves consumer code sent the matching request to the mock server during the test. It does not prove the provider accepted the request, because no provider ran on that path.

To avoid confusion, reports should say:

- "OrderService client sent POST with expected path/body to WireMock."
- Never say "InventoryService received valid POST" when requests never hit the real provider.
- Never say "provider contract verification PASSED" without running a verifier against the provider.

## 17. Using WireMock alongside Pact or SCC without two sources of truth

Standalone WireMock and contract workflows can coexist in one project:

- Manual WireMock for timeouts, network faults, and edge cases.
- Pact consumer tests for interactions consumers wish to share with providers.
- Pact provider verification to test provider implementations.
- SCC contracts/stub artifacts where provider teams own contract sources.
- Stub Runner for consumer tests running versioned stubs.

Avoid defining the exact same interaction separately in multiple places. For instance, Pact DSL returning 201 with `reservationId`, WireMock JSON returning 200 with `id`, and SCC Groovy returning 201 with `reservationId`. Without synchronization rules, each suite can stay green against a different contract.

A solid rule: **every shared interaction between consumer and provider must have one designated authoritative contract source**. Standalone WireMock can still cover supplementary test-specific cases; whenever a mapping models the shared official interaction, generate or validate it from the authoritative source instead of copying by hand.

## 18. Controlling drift between WireMock and providers

Ways to curb drift:

- Use Pact/SCC for cross-team shared interactions.
- Keep contract sources in version control with clear owners and reviews.
- Run provider verification in provider CI.
- Publish stub artifacts strictly from contract revisions verified per policy.
- Tie artifact coordinates to provider versions and contract revisions.
- Consumers pin stub versions instead of using latest.
- Enforce deprecation processes when fields, statuses, or headers change.
- Track deployed consumer versions before breaking changes.
- Reserve WireMock-only mappings for test-specific behavior with documented owners/reasons.
- Periodically prune stale mappings no longer matching client code.

Not every WireMock mapping belongs in a Pact. A mapping simulating a 10-second timeout is purely a test fixture. Turning every fault injection into a public contract bloats contracts and hampers maintenance.

## 19. CI/CD for standalone WireMock vs. contract workflows

A WireMock-only pipeline looks like:

```text
Consumer CI
  → compile
  → run unit tests
  → start WireMock
  → run HTTP client tests
  → verify request journal
  → stop WireMock
```

This verifies consumer code against mock behavior. It performs zero provider verification.

An SCC provider pipeline looks like:

```text
Provider CI
  → checkout provider + contract revision
  → generate provider tests
  → compile generated tests
  → run tests on real Spring provider boundary
  → package stub mappings/JAR
  → scan artifact and record provenance
  → publish immutable stub version
```

A Pact pipeline looks like:

```text
Consumer CI
  → run Pact consumer test
  → publish Pact with consumer version

Provider CI
  → select Pact from Broker
  → verify against provider implementation
  → publish verification result

Deployment CI
  → can-i-deploy for target environment
  → deploy approved application version
  → record actual deployment
```

All three pipelines can coexist. They produce distinct kinds of evidence and should be named accurately in build reports.

## 20. Decision matrix: which approach fits?

| Need | Standalone WireMock | Pact | SCC + Stub Runner |
|---|---|---|---|
| Simulate timeouts/connection resets | Great fit | Not primary goal | Not primary goal |
| Test client mapping with specific responses | Good fit | Great fit for shared interactions | Good fit |
| Generate consumer-driven contract artifacts | Not built-in | Yes | Not consumer-generated Pact model |
| Provider verification | Not built-in | Has verifier | Generated provider tests |
| Versioned stub artifacts for many consumers | Build yourself | Pact workflow per architecture | Stub JAR / Stub Runner |
| Pact Broker compatibility/deployment gate | Not built-in | Yes | Not automatic from SCC stub JARs |
| Test rare edge cases | Great fit | Only if shared interaction | Possible, not always needed |
| Provider-owned contract source | Not built-in | Not default ownership | Supported by SCC |
| Request journal verification | Yes | Mock server has interaction verification | Stub Runner has server-level behavior |

Choose tools by the question you need answered, not merely whether a test needs a fake HTTP response.

## 21. Common misconceptions confusing mocks with contracts

### 21.1. "WireMock returned the right JSON, so the provider works"

False—the mock server returned JSON configured by the test itself. The provider never ran.

### 21.2. "The mapping is in Git, so it's an official contract"

False without consumer/provider ownership, versioning, verification, and lifecycle. The file may just be a test fixture.

### 21.3. "Stub Runner runs WireMock, so it's identical to standalone WireMock"

Not quite. Stub Runner adds artifact resolution, coordinates, version selection, and lifecycle management for contract-generated stubs. WireMock is simply the runtime engine/implementation detail in many HTTP stub setups.

### 21.4. "Pact mock server is the provider verifier"

False. Pact's mock server normally serves consumer tests; the provider verifier replays interactions against the provider implementation.

### 21.5. "Pact Broker is just JSON file storage"

Incomplete. Broker stores version/verification/deployment metadata and powers compatibility selection/gates when fully configured.

### 21.6. "An SCC generated stub already verified the provider"

False if generated provider tests never ran or were skipped. Stub generation and provider verification are separate branches.

### 21.7. "One mock for every consumer is enough"

Not when consumers hold different expectations. Contract workflows must track per-consumer interactions and versions.

### 21.8. "Mocks should contain the entire API response"

Unnecessary. Model only the parts the client uses in that test; overly broad mappings create coupling and brittle fixtures.

## 22. Migrating from WireMock-only to a contract workflow

You do not need to delete all WireMock tests to adopt Pact or SCC. Migrate incrementally:

**Step 1 — Inventory mappings.** Identify which mappings serve fault injection vs. core interactions shared across consumers and providers.

**Step 2 — Pick shared interactions.** Prioritize critical endpoints with multiple consumers, past breaking changes, or incident history.

**Step 3 — Establish ownership.** Consumer teams own Pact expectations; provider teams may own SCC contracts; agree on the authoritative source.

**Step 4 — Author contract sources.** Write Pact DSL or SCC Groovy/YAML with synthetic examples and appropriate matching rules.

**Step 5 — Keep real client tests.** Consumer tests keep calling real HTTP clients; swap manual mappings for Pact mock server or SCC Stub Runner on migrated interactions.

**Step 6 — Add provider verification.** Run Pact verifier or SCC generated tests against the provider implementation/test environment.

**Step 7 — Manage versions.** Publish Pacts to Broker or SCC stub JARs to artifact repositories tied to exact commits/versions.

**Step 8 — Set compatibility gates.** Check evidence before deployment, accounting for deployed consumer versions.

**Step 9 — Retain WireMock for test-specific cases.** Keep timeouts, malformed payloads, network faults, and custom scenarios that are not shared API commitments.

**Step 10 — Prune duplicate mappings.** Delete manual mappings only after consumer tests migrate and no tests still rely on them.

## 23. Managing versions and provenance for stubs

A WireMock mapping inside test resources can be versioned by the consumer project's Git commit, yet lacks provider versions or verification evidence.

With an SCC stub artifact, example coordinates:

```text
com.example:inventory-service:4.2.0:stubs
```

Artifacts should trace back to:

- Provider application version/commit.
- Contract source revision.
- SCC plugin version.
- Build ID.
- Generated tests executed/failed/skipped.
- Provider verification outcome.
- Artifact digest.
- Publisher identity.
- Publication timestamp.

Never overwrite an existing version with altered mapping contents. Consumers should pin exact versions for reproducible builds.

With Pact, Broker tracks Pact contents per consumer version and verification result. Never expect a manual WireMock mapping to register consumer expectations in Broker.

## 24. Protecting data and secrets in mock mappings

Mock responses often live in repositories, CI artifacts, or test reports. Never include in mappings:

- API keys, OAuth access/refresh tokens.
- Passwords, private keys, session cookies.
- Real PII or customer transaction records.
- Production `Authorization` headers.
- Unsanitized response bodies copied straight from production.

Use synthetic identifiers such as `ord-test-801`, `res-test-801`, and harmless placeholder tokens. When verifying an `Authorization` header, use properly formatted fake values or presence/shape matchers, never real credentials.

Mock servers rarely enforce authentication/authorization like real providers. Sending a matching header to WireMock does not prove the provider validates signatures, scopes, or permissions. Dedicated security tests must cover auth boundaries.

## 25. WireMock in messaging and asynchronous flow tests

WireMock primarily simulates HTTP. When systems exchange Kafka/AMQP messages, an HTTP mock does not prove producer/consumer message contracts.

WireMock can simulate HTTP callbacks or webhook receivers in tests, yet message contracts require separate testing via Pact messaging, SCC messaging contracts, or appropriate schema registries/validators.

Examples:

- Payment provider sends HTTP webhooks to Order Service: WireMock can simulate the webhook sender, though request/response contracts and signature validation need explicit tests.
- Inventory producer emits Kafka events: WireMock does not replace Kafka broker tests or message payload verification.
- Consumer polls an endpoint: WireMock can simulate 202 then 200, yet cannot prove the real asynchronous worker completes properly.

Select test harnesses matching the protocol at each boundary.

## 26. Checklist for choosing WireMock vs. a contract workflow

- [ ] Is the goal solely isolating an HTTP dependency within one test?
- [ ] Do response mappings have an owner updated alongside client/provider changes?
- [ ] Is the interaction shared across multiple consumer/provider teams?
- [ ] Do we need to know whether the provider implementation satisfies expectations?
- [ ] Must contracts be stored by application version?
- [ ] Must deployed consumer/provider versions be tracked?
- [ ] Is a pre-deploy compatibility gate required?
- [ ] Must stubs be distributed through an artifact repository?
- [ ] Are dedicated timeout, malformed body, and network fault tests needed?
- [ ] Are any tests hitting mock servers yet reporting "provider verified"?
- [ ] Do manual mappings duplicate Pact/SCC contracts?
- [ ] Do stub artifacts have versions, provenance, and digests?
- [ ] Are synthetic data and secret scanning enforced on mappings/artifacts?
- [ ] Does provider verification actually run without being skipped?
- [ ] Are WireMock scenarios kept distinct from provider states?
- [ ] Do consumers pin explicit stub versions instead of using latest?

If the question is purely "how does my client handle this response?", standalone WireMock usually suffices. If the question is "do consumer and provider agree on this interaction, and which versions are compatible?", you need a contract lifecycle and provider verification.

## 27. Practical exercise: same response, two levels of testing

Suppose Order Service calls Inventory Service to create a reservation.

### Part A — Standalone WireMock

1. Start WireMock on a dynamic port.
2. Stub `POST /api/reservations`.
3. When the request carries a synthetic SKU and valid quantity, return 201, JSON `Content-Type`, `Location`, and a reservation ID.
4. Point `InventoryClient` to the mock base URL.
5. Invoke `reserve()` and assert the client receives `reservationId`.
6. Use WireMock `verify()` to assert request method/path/body.

Allowed report claim: "consumer client test passed against WireMock."

### Part B — Contract workflow

1. Move the shared interaction to Pact consumer DSL or SCC Groovy/YAML.
2. Consumer tests invoke the real client against Pact mock server or SCC stub.
3. Publish the versioned Pact contract or stub artifact.
4. Provider CI runs Pact verifier or SCC generated provider tests against real Inventory Service.
5. Seed provider state: SKU in stock.
6. Verify status 201, `Location`, and body.
7. Store verification evidence tied to provider version/contract revision.
8. Enforce Broker compatibility gates or release policy before deployment.
9. With SCC, publish stub artifacts only after passing verification gates per policy.

Allowed report claims: "consumer contract test passed" and "provider verification passed" once both pipelines genuinely succeed.

### Part C — Comparison

| Question | Part A | Part B |
|---|---|---|
| Did the client send the right request? | Yes, to mock | Yes, to contract mock/stub |
| Does the real provider comply? | Unknown | Proven if verifier ran against real provider |
| Is the contract versioned/owned? | Only if built manually | Managed by Pact/SCC workflow |
| Is consumer compatibility tracked? | Not built-in | Supported via Broker/policy |
| Easy to test timeouts/faults? | Very suitable | Can be supplemented separately |

## 28. Conclusion

Standalone WireMock is a powerful tool for simulating HTTP dependencies and testing consumer clients: validating outbound requests, response parsing, and retry logic on timeouts or server errors. Yet a handwritten mapping proves only that tests interacted with a **mock server configured by the test itself**.

The broader contract testing workflow has consumers record versioned expectations, providers run verification against real implementations, results persist against application versions, and deployment pipelines check compatibility. In Spring Cloud Contract, one contract source generates both provider tests and stub mappings; Stub Runner lets consumers download and launch versioned stub artifacts. In Pact, consumer tests generate Pacts, Pact Broker stores contract/verification/deployment evidence, and provider verifiers validate providers.

**Use WireMock for controllable test-level mock behavior; use Pact or Spring Cloud Contract when commitments between consumers and providers must be shared, versioned, and verified.** The two approaches complement each other—just never rename a mock test into provider verification.
