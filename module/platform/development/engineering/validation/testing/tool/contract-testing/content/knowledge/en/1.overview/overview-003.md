# Consumer and Provider

In a multi-service system, one service frequently calls an API or sends messages to another service. Both sides must agree on how they exchange data: what format the caller must send, what result the receiver returns, which status codes indicate success, and which preconditions must hold before an interaction executes. **Contract testing** automatically checks these agreements at the communication boundary.

In this lesson, the *consumer* is the side that uses an interface provided by another service; the *provider* is the side that supplies that interface. These are two roles within a specific interaction, not permanent labels for an application or a development team. When practicing with Java/Spring, you can use Pact to express consumer expectations, Pact Broker to share contracts and verification results, or Spring Cloud Contract to manage contracts and generate tests and stubs for the parties involved.

## 1. Identifying consumer and provider in an interaction

Suppose an e-commerce system has three services:

- **Order Service** receives orders and calls Inventory Service to reserve stock.
- **Inventory Service** provides an API to check and reserve stock quantities.
- **Catalog Service** provides product information to Inventory Service.

In the call `Order Service → Inventory Service`, Order Service is the consumer because it sends the request and uses the response; Inventory Service is the provider because it receives the request and implements the API. In the call `Inventory Service → Catalog Service`, the roles switch according to the interaction: Inventory Service is the consumer, and Catalog Service is the provider.

| Aspect | Consumer | Provider |
|---|---|---|
| Role | Calls an API or sends a message, consumes the result | Receives a request or message, supplies the result |
| Concern | The fields, statuses, and behaviors that the calling code actually depends on | Ability to fulfill valid requests and maintain published behavior |
| Testing responsibility | Describe and verify expectations during communication | Prove that the real application satisfies those expectations |
| Example | Order Service calls `POST /api/inventory/reservations` | Inventory Service handles the endpoint above |

One service can hold both roles simultaneously. This is very common in microservices architectures: a service provides an API to upstream services while consuming APIs from downstream services. Therefore, when designing contract tests, determine roles per communication link rather than classifying an entire system as either consumer or provider.

## 2. What does a contract test describe?

A contract is a machine-verifiable agreement about one or more interactions between two parties. For HTTP/REST, an interaction usually has two parts:

1. **Request:** HTTP method, path, query parameters, headers, and body sent by the consumer.
2. **Response:** status code, headers, and body returned by the provider.

For example, Order Service sends a request to reserve one product:

```http
POST /api/inventory/reservations
Content-Type: application/json

{
  "sku": "SKU-123",
  "quantity": 1
}
```

The provider might return:

```http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "reservationId": "res-8f31",
  "status": "RESERVED"
}
```

Contract tests verify that the request is constructed according to the agreement and that the response has the structure, status, and values the consumer needs. A contract can specify exact values or matching rules. For instance, `status` might need to equal `RESERVED`, while `reservationId` only needs to be a non-empty string in an accepted format.

A good contract focuses on **the boundary the consumer depends on**. It typically describes:

- Required fields and their data types.
- Headers affecting how data is sent or read, such as `Content-Type` and authentication credentials.
- Status codes and response fields used by the consumer.
- Values that may vary, along with appropriate matching rules.
- Data state required for the interaction to be tested, such as a SKU being in stock.

A contract does not need to describe database table schemas, internal algorithms, Java classes, or every field the consumer does not use. Those details can change independently as long as behavior at the communication boundary still satisfies the contract.

For message-driven systems, both sides can also agree on channel names or message types, headers, payloads, and acknowledgment or processing rules. The principle remains the same as HTTP: define the data crossing the boundary and how the receiving side must respond.

## 3. Consumer responsibilities

The consumer knows best what its calling code needs from the provider. Therefore, the consumer should express expectations derived from how the application actually uses the API, rather than copying the provider's entire internal data model.

Key consumer responsibilities include:

1. **Identify real interactions.** Start from the HTTP client, adapter, or integration component actually used by the application. Record the requests that code must send and the responses it needs to read.
2. **Write tests alongside the calling code.** Have the client send requests to a mock server built from the contract. Verify that the result is converted and used properly inside the application.
3. **Set sufficient expectations.** Require only the fields, headers, and behaviors the consumer actually needs. Use matchers for variable data such as IDs, timestamps, or quantities when fixed values are unnecessary.
4. **Publish version-tagged contracts.** Tie the contract to the consumer's version or commit so the provider and pipeline can identify the exact code that produced those expectations.
5. **Update contracts when integration needs change.** If the consumer starts depending on a new field or behavior, the contract tests must reflect that new dependency.

With Pact, consumer tests typically generate a contract from interactions declared in the test. The abbreviated example below uses Pact JVM and JUnit 5; imports and client setup are omitted to focus on contract structure:

```java
@ExtendWith(PactConsumerTestExt.class)
class InventoryClientPactTest {

    @Pact(consumer = "Order Service", provider = "Inventory Service")
    RequestResponsePact reserveItem(PactDslWithProvider builder) {
        return builder
            .given("SKU-123 is available")
            .uponReceiving("a request to reserve one unit")
            .path("/api/inventory/reservations")
            .method("POST")
            .headers(Map.of("Content-Type", "application/json"))
            .body(new PactDslJsonBody()
                .stringValue("sku", "SKU-123")
                .integerValue("quantity", 1))
            .willRespondWith()
            .status(201)
            .headers(Map.of("Content-Type", "application/json"))
            .body(new PactDslJsonBody()
                .stringType("reservationId")
                .stringValue("status", "RESERVED"))
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "reserveItem")
    void sends_reservation_request_and_reads_response(MockServer mockServer) {
        InventoryClient client = new InventoryClient(mockServer.getUrl());

        Reservation result = client.reserve("SKU-123", 1);

        assertEquals("RESERVED", result.status());
        assertNotNull(result.reservationId());
    }
}
```

`given("SKU-123 is available")` describes the state the provider needs for the interaction to be valid. It is not the response the consumer expects. `uponReceiving(...)` names the interaction; the remainder describes the request and response. In the example, the consumer requires `status` to equal `RESERVED`, while `reservationId` only needs to be a string. This matching avoids tying the consumer to a specific provider-generated identifier.

Tests must execute through the real `InventoryClient` or adapter. If you only construct an arbitrary mock and test that mock, tests can miss bugs in URL construction, JSON serialization, header setting, or response deserialization inside real integration code.

## 4. Provider responsibilities

The provider owns the API implementation and must verify that the running application can fulfill the interactions published by consumers. With Pact, provider verification fetches published contracts, replays each request against the provider application, and compares the actual response with contract expectations.

The provider has the following responsibilities:

- Maintain endpoints, data formats, status codes, and behaviors compatible with supported consumers.
- Set up the exact data state for each interaction before replaying the request.
- Run verification against the real Spring application in a test environment, rather than testing only a provider mock.
- Investigate discrepancies and decide whether to fix the implementation, adjust the contract after coordinating with the consumer, or plan a versioned change.
- Publish verification results tagged with the exact provider version so pipelines can use those results when evaluating deployments.

For example, the provider needs to handle the state `SKU-123 is available`. A state handler can create test inventory data before Pact sends the request:

```java
@Provider("Inventory Service")
@PactBroker
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class InventoryProviderPactTest {

    @LocalServerPort
    int port;

    @Autowired
    InventoryRepository inventoryRepository;

    @BeforeEach
    void configureTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyPact(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @State("SKU-123 is available")
    void skuIsAvailable() {
        inventoryRepository.save(new InventoryItem("SKU-123", 10));
    }
}
```

This is an illustrative skeleton for Pact JUnit 5 provider verification; Broker configuration, dependencies, and application bootstrap must be adapted to the project's Pact JVM version and Spring Boot structure. The name inside `@State` must match the `given(...)` state in the consumer contract. State handlers should be safely repeatable, create deterministic data, and clean up data after tests according to the project's strategy.

Do not let verification runs depend on mutable shared data. If a test requires an in-stock SKU, create the SKU in a dedicated test database or use a controlled fixture. Use test-specific identifiers, reset state after each interaction, and avoid calling external systems with unstable data or state. This ensures test results reflect the contract rather than run timing or leftover data from a previous run.

## 5. How does Pact Broker connect the two sides?

Consumers and providers often reside in separate repositories, pipelines, and release schedules. Pact Broker stores published Pact contracts alongside provider verification results. It helps both sides find the right contracts, related versions, and compatibility status before deployment.

Typical flow:

```mermaid
flowchart TD
    A[Consumer CI runs Pact tests] --> B[Generate Pact contract]
    B --> C[Publish contract with consumer version]
    C --> D[(Pact Broker)]
    E[Provider CI fetches relevant contracts] --> D
    E --> F[Run provider verification on application]
    F --> G[Publish verification results with provider version]
    G --> D
    D --> H[can-i-deploy checks compatibility]
    H --> I[Deploy verified version]
```

The workflow typically includes these steps:

1. Consumer CI runs contract tests. When tests pass, the pipeline publishes the Pact to the Broker tagged with the consumer's build or commit version.
2. Provider CI fetches the contracts applicable to the provider, runs verification on the current build's application, and publishes results to the Broker.
3. Before deploying, the pipeline uses `can-i-deploy` to ask the Broker whether the consumer or provider version scheduled for deployment is compatible with versions currently recorded in the target environment.
4. After a successful deployment, the pipeline can record the deployed version in the corresponding environment. This metadata ensures subsequent checks reflect actual live state.

The Broker is a registry for contracts and verification results; it does not run tests on behalf of CI and does not sit between production requests like an API gateway. Generating contracts, running consumer tests, and running provider verification remain the responsibility of pipelines or test environments.

Version identification is critical. The consumer must publish contracts tagged with a version traceable back to the build; the provider must publish verification results for the exact deployed version. If a pipeline reuses a version label that does not reflect the source code, or omits branch and deployment environment metadata, the Broker may evaluate a different version combination than the one about to be released. Standardize naming for services, versions, branches, and environments across pipelines.

## 6. Roles of consumer and provider in Spring Cloud Contract

Spring Cloud Contract (SCC) also automates contract testing for Spring applications, though its typical organization differs from Pact. In the common SCC model, **the provider declares contracts** inside its repository. The Spring Cloud Contract Verifier plugin uses those contracts to generate provider-side tests; the build executes those tests against the application. SCC can also generate stub artifacts for the consumer to use during integration testing.

Abbreviated Groovy contract example for the reservation API:

```groovy
Contract.make {
    description "Reserve one unit of an available item"

    request {
        method POST()
        url "/api/inventory/reservations"
        headers {
            contentType(applicationJson())
        }
        body(
            sku: "SKU-123",
            quantity: 1
        )
    }

    response {
        status CREATED()
        headers {
            contentType(applicationJson())
        }
        body(
            reservationId: "res-8f31",
            status: "RESERVED"
        )
    }
}
```

In real projects, contracts should use matchers for dynamically generated values such as reservation IDs, timestamps, or fields with stable formats but varying values. SCC supports describing values from both consumer and producer perspectives so provider tests can validate rules while stubs return suitable sample data to the consumer. Choose matchers strict enough to catch type and format bugs, yet flexible enough not to lock the contract to random data.

With SCC, the workflow generally proceeds as follows:

1. The provider stores contracts in source control alongside application code or in a clearly managed contract repository.
2. The provider build runs the Verifier plugin to generate and execute verification tests against the Spring application.
3. The build creates a stub artifact from the contracts and publishes that artifact to the Maven or artifact repository used by the team.
4. The consumer uses Spring Cloud Contract Stub Runner to fetch the right stub version and run client tests or integration flows against contract-structured simulated responses.

Example consumer test configuration using a published stub artifact (Maven coordinates below are illustrative):

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example:inventory-service:1.4.0:stubs:8080",
    stubsMode = StubRunnerProperties.StubsMode.LOCAL
)
class InventoryClientStubTest {
    // Test InventoryClient as when calling a simulated Inventory Service.
}
```

`Stub Runner` locates the stub by artifact coordinates and starts a simulated endpoint for the test. The consumer can test how its client constructs requests and handles responses without starting the entire provider or relying on a shared environment. In CI, teams can configure remote mode to retrieve stubs from an artifact repository rather than looking only on the local machine.

## 7. Comparing how the two roles collaborate in Pact and Spring Cloud Contract

| Aspect | Pact | Spring Cloud Contract |
|---|---|---|
| Common approach | Consumer-driven: consumer tests describe the interactions they need | Provider-driven: provider manages contracts and publishes stubs for consumers |
| Starting point | Consumer-side client or adapter tests | Contract files in the provider project or contract repository |
| Consumer-side testing | Consumer tests run against a mock server built by Pact | Consumer tests run against stubs generated by SCC and supplied by Stub Runner |
| Provider-side testing | Provider verification replays interactions in the Pact | Verifier generates tests from contracts and runs them on the provider application |
| Sharing results | Pact Broker stores contracts and verification results, supporting `can-i-deploy` | Stub artifacts are typically shared via an artifact repository; pipelines manage building and consuming versions |

Both tools address incompatibility risks at service boundaries, but organize contract sources and artifact lifecycles differently. Choose a tool based on how teams collaborate and existing build mechanisms. If both are used within the same system, clearly define which contract is the source of truth for each integration; avoid maintaining two independent contracts describing the same interaction that gradually drift apart.

## 8. Recognizing compatible changes versus contract-breaking changes

Not every API change carries the same level of impact. Evaluate changes from the perspective of consumers using the interaction:

| Change in provider | Common impact | How to evaluate |
|---|---|---|
| Adding an optional response field | Usually compatible if consumers ignore unknown fields | Check deserialization settings; some clients may reject unknown fields |
| Removing or renaming a response field the consumer reads | Contract-breaking | Provider verification or consumer tests will detect the missing field |
| Changing a data type, e.g., number to string | Contract-breaking | Check type matchers and deserialization capability |
| Adding a required request field | May break older consumers not yet sending that field | Verify against all still-supported consumers |
| Adding a new endpoint without altering old endpoints | Usually does not affect existing interactions | Create a separate contract test for the new interaction |
| Changing status codes or enum values checked exactly by the consumer | May break the contract | Check the actual expectations of each consumer |

A change is only considered safe when supported consumers can still communicate properly. For instance, adding a JSON field may be compatible with clients that ignore unknown fields, but unsafe if a client is configured to fail on unknown properties. Therefore, do not judge solely on schemas or general conventions; run contract verification and understand how real clients decode data.

When a change risks breaking compatibility, it can be rolled out in phases: the provider adds the new behavior compatibly, consumers migrate to the new behavior, upgraded consumers are tracked, and only then is the old behavior removed. For changes that cannot coexist simultaneously, consider API versioning or a coordinated release plan with clear conditions.

## 9. Bringing contract testing into CI/CD

Contract tests are most valuable when run automatically on every change affecting service communication. A typical pipeline should ensure the following:

- **On the consumer:** run client tests against mocks or stubs; publish contracts only when tests pass; tag artifacts with traceable build versions and branches.
- **On the provider:** fetch the relevant contracts; start the application with test data; run verification; store results alongside the provider version.
- **Before deployment:** verify compatibility of the exact version to be released against the target environment. With Pact, `can-i-deploy` can serve as a deployment gate.
- **After deployment:** record the actual version in the environment so subsequent compatibility checks use accurate data.
- **On failure:** retain logs of the request, response, interaction name, and provider state used. Classify the failure as an incorrect consumer request, incorrect provider behavior, improperly set up test data, or pipeline configuration error.

Do not treat green consumer tests against a mock as proof that the provider is compatible. The conclusion is complete only when provider verification also passes on the corresponding provider version. Similarly, a passing provider verification only proves that the tested interactions in the contract met expectations; it does not prove that all business logic or every path in the system is correct.

## 10. Common design mistakes

**Putting too many internal details into contracts.** If a contract checks every field of an entity or every response attribute, harmless internal changes will break many consumer tests. Keep only what the consumer actually depends on.

**Overly loose contracts.** If every field is accepted via generic matchers, tests can miss data type changes, missing fields, or wrong business values. Matchers must express what the consumer truly needs—for example, `status` must belong to a supported set of values.

**Testing only mocks.** Consumer tests must run through the real HTTP client or adapter. Provider verification must invoke the real provider application in a test environment. If both sides verify only separate mocks, they have not proven they can communicate with each other.

**Using shared, mutable test data.** Tests that depend on SKUs, accounts, or records created by someone else can flake between green and red. Use reproducible provider states, isolated data, and explicit cleanup mechanisms.

**Failing to version contracts.** If contracts or verification results are not tagged with the right application version, pipelines cannot reliably answer whether an upcoming build is compatible for deployment.

**Confusing contract tests with integration tests or end-to-end tests.** Contract tests check the agreement at a service boundary. They do not replace business logic testing, load testing, comprehensive security testing, or multi-service user flows. These test types complement each other.

## 11. Checklist when designing an integration

Before adding a contract test to the pipeline, confirm:

- [ ] Consumer, provider, and the specific interaction are clearly identified.
- [ ] Request contains the required method, path, headers, and body.
- [ ] Response contains the status code, headers, and fields used by the consumer.
- [ ] Dynamic values are matched with appropriate matchers; critical business values are checked tightly enough.
- [ ] Consumer tests execute through the real client or adapter.
- [ ] Provider states can be set up repeatably and data is isolated.
- [ ] Provider verification runs against the real application using the right contracts.
- [ ] Contracts and verification results are tagged with traceable versions.
- [ ] Pipelines verify compatibility before deploying new versions.

When consumer and provider clearly understand their responsibilities, contracts become executable agreements rather than read-only documentation. The consumer describes what it needs; the provider proves its application satisfies those expectations; Pact Broker or Spring Cloud Contract's stub repository helps share evidence across pipelines. As a result, changes in one service can be evaluated early before causing integration failures in shared environments or production.
