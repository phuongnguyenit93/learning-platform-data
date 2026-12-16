# What is Contract Testing?

Contract testing is a way to verify whether two communicating systems adhere to the same agreement on how data is sent and received. Tests focus on the boundary between components: one side sends a request with an agreed structure and semantics, and the other responds in a format and according to rules that the sender can handle.

In a microservices architecture, services are typically developed, tested, and deployed independently. A service calling an API may still pass its unit tests, while the service providing the API also passes its own tests. Yet the two services can still be incompatible when connected: a JSON field name is changed, a data type changes, a status code differs, or a required parameter is removed. Contract testing directly verifies the agreement at the integration point to detect these discrepancies earlier.

Within the scope of this module, contract testing is practiced with Java and Spring, using Pact, Pact Broker, and Spring Cloud Contract. Learners progress from describing the interactions a consumer needs, verifying that the provider fulfills those interactions, to managing contracts, generating stubs, and integrating test results into CI/CD.

## 1. The problem contract testing solves

Consider two services:

- `order-service` is the **consumer**: the service that calls an API to retrieve product information before creating an order.
- `inventory-service` is the **provider**: the service that exposes an API to look up products and stock quantities.

The consumer calls `GET /api/products/SKU-42` and expects to receive the following response:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "SKU-42",
  "available": true,
  "quantity": 5
}
```

The logic of `order-service` reads the `available` field to decide whether order processing can continue. After a refactoring, the `inventory-service` development team renames this field to `inStock`. Unit tests for each service may still pass: the provider tests its own new logic, and the consumer tests its logic against fake data using the old structure. When both versions are deployed together, the consumer cannot find `available` and may behave incorrectly or raise an error.

The problem lies in **incompatibility between the two sides**, not necessarily in the internal logic of either side alone. Contract testing creates an executable test for the agreement at this boundary. If the provider changes in a way that breaks an interaction the consumer depends on, contract verification reports a failure before the change reaches a deployment environment.

## 2. What does a contract contain?

A contract describes the interactions that two parties agree to support. For HTTP APIs, an interaction typically includes:

| Component | Agreed content | Example |
|---|---|---|
| Method and path | Which endpoint the consumer calls | `GET /api/products/SKU-42` |
| Parameters and headers | Accompanying data, format, or required authentication details | `Accept: application/json` |
| Status code | Which status the provider returns under the stated condition | `200 OK` |
| Response headers | Metadata the consumer needs to read | `Content-Type: application/json` |
| Response body | Data fields, data types, and meaningful values | `sku`, `available`, `quantity` |
| Pre-interaction condition | Data state required for the interaction to be tested | Product `SKU-42` exists and is in stock |

A contract does not need to hardcode every value. It can require a field to be an integer without requiring the value to always equal `5`. Conversely, if the consumer needs to check a specific value—for example, `available` must be `true` in a given scenario—the contract must express that exact condition. *Matchers* help distinguish example values from rules that must be guaranteed.

A contract should describe only what the consumer actually uses. If the consumer only needs `sku` and `available`, constraining unrelated fields can make it harder for the provider to evolve without providing commensurate benefit. However, if the contract omits a field, data type, or state that the consumer depends on, the test may fail to catch breaking changes. Therefore, contract quality depends on clearly understanding the needs at the integration boundary.

### Consumer and provider

The two roles are defined by the direction of the interaction:

- **Consumer** is the component that initiates the call or uses the interface of another component. In the example, `order-service` is the consumer of the inventory API.
- **Provider** is the component that provides the interface being called. In the example, `inventory-service` is the provider.

A service can be both a consumer of another service and a provider for a third service. Roles are not fixed labels for an entire system; they depend on each integration relationship.

With *consumer-driven contracts*, the consumer defines the interactions and data it needs. The provider then verifies that its actual implementation meets those requirements. This approach is useful when multiple independent consumers share one provider, because each consumer can publish its own needs rather than forcing the provider to guess every use case.

A contract can also be defined or managed from the provider side, where the provider publishes the interactions its interface supports. Spring Cloud Contract is commonly used in a model where the provider maintains contract files, from which provider tests and consumer stubs are generated. Regardless of which side initiates the contract, both sides still need to agree on its content and verify compatibility.

## 3. How does contract testing work?

A typical workflow consists of the following steps:

1. **Describe the required interaction.** The consumer specifies the request, response, and relevant data state. The contract records what the consumer needs from the provider.
2. **Test the consumer against a simulated provider.** The consumer sends requests to a mock server or stub generated from the contract. The test confirms that the client sends the right request and handles the response as expected.
3. **Store and share the contract.** The contract is published or stored in a place accessible to the provider's pipeline. Version and branch metadata help identify the exact build a contract belongs to.
4. **Verify the real provider.** The provider runs in a test environment. The verifier replays each interaction in the contract and compares the actual response with expectations.
5. **Evaluate deployability.** Verification results are combined with information about currently deployed versions to decide whether a new version is compatible with active consumers/providers.

```mermaid
flowchart TD
    A[Consumer describes interaction] --> B[Test consumer against mock or stub]
    B --> C[Publish contract and version info]
    C --> D[Provider fetches contract]
    D --> E[Prepare data state]
    E --> F[Replay request on real provider]
    F --> G{Does response satisfy contract?}
    G -->|Yes| H[Record successful verification]
    G -->|No| I[Report compatibility failure]
    H --> J[Check can-i-deploy in CI/CD]
    I --> K[Investigate and adjust contract or provider]
```

The key point is that consumer tests and provider verification answer two different questions. The consumer test confirms that consumer code can produce and handle the interaction according to the contract. Provider verification confirms that the provider application actually fulfills that contract. Running only the consumer test against a mock server does not prove the real provider is compatible; testing the provider only against a self-authored example does not prove that example reflects consumer needs.

## 4. Consumer-driven contract example with Pact

Pact is a popular contract testing framework for the consumer-driven model. The consumer defines the required interactions and runs tests against a mock provider supplied by Pact. The result is a contract file that can be verified independently by the provider.

The following example illustrates how to describe a product lookup interaction using Pact JVM. This is the contract definition part; the body of the test calls the real HTTP client of `order-service` against the mock server started by Pact.

```java
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "inventory-service")
class InventoryContractTest {

    @Pact(consumer = "order-service")
    RequestResponsePact productAvailable(PactDslWithProvider builder) {
        return builder
            .given("product SKU-42 exists")
            .uponReceiving("a request for product SKU-42")
            .path("/api/products/SKU-42")
            .method("GET")
            .willRespondWith()
            .status(200)
            .headers(Map.of("Content-Type", "application/json"))
            .body(new PactDslJsonBody()
                .stringType("sku", "SKU-42")
                .booleanType("available", true)
                .integerType("quantity", 5))
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "productAvailable")
    void clientCanReadAvailableProduct(MockServer mockServer) {
        // Call the real HTTP client of order-service using mockServer.getUrl().
        // Verify the result that ordering logic needs to use.
    }
}
```

Specific annotation names and APIs may differ slightly across Pact JVM versions; use dependencies and documentation consistently matching the project's version. The meaning of the example is:

- `@Pact` binds the interaction to a consumer and provider.
- `given(...)` declares the state the provider must be in before testing the interaction.
- `uponReceiving(...)` names the interaction so verification results are easy to read.
- `path(...)`, `method(...)`, `status(...)`, and `headers(...)` describe the HTTP-level request/response.
- `PactDslJsonBody` describes the JSON structure and expected data types.
- `@PactTestFor` links the test method to the interaction and provides the mock server address.

In the example, `stringType`, `booleanType`, and `integerType` illustrate fields with their corresponding types. If consumer logic needs to guarantee a specific value—such as `available` always being `true` in this interaction—use the exact-value matcher appropriate for the DSL version in use. Do not check only the data type when what the consumer truly needs is a value condition.

After the consumer test passes, Pact generates a contract representing the tested request and response. The contract can be published to a Pact Broker so other pipelines can retrieve, verify, and track compatibility relationships between versions.

### Provider verification of a Pact contract

Provider verification runs the published interactions against the actual provider application. With Pact JVM and JUnit 5, a test class can declare the provider, contract source, and provider state handlers. The example below shows a common structure; broker configuration, application port, and how Spring Boot is started must be adjusted per project.

```java
@Provider("inventory-service")
@PactBroker
class InventoryProviderVerificationTest {

    @State("product SKU-42 exists")
    void productExists() {
        // Create SKU-42 test data in the test environment's data store.
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyPact(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @BeforeEach
    void configureTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", 8080));
    }
}
```

`@State` maps the state name in the contract to the provider's data-preparation code. During verification, Pact prepares the corresponding state and then sends the request to the provider. If the provider returns a status code, header, or body that does not match the contract, that interaction fails. In Spring projects, this test is commonly combined with configuring the application to start on a random port, loading broker settings from the environment, and managing test data via repositories or dedicated fixtures.

## 5. Spring Cloud Contract and stub generation

Spring Cloud Contract provides another approach that integrates with the Spring ecosystem. Development teams typically store contract files in the provider's repository. The Spring Cloud Contract plugin can generate provider verification tests from those contracts and generate stubs for the consumer to use in tests.

A common usage flow consists of:

1. The provider team writes contracts describing the supported requests and responses.
2. During the build, the plugin generates provider tests from the contracts.
3. The tests are executed against the provider application to confirm the implementation matches the contracts.
4. The plugin packages stubs from the defined contracts.
5. The consumer uses the stubs, typically via Stub Runner, to test integration without starting the entire real provider.

Stubs allow the consumer to develop and run stable tests when the provider is not yet deployed or is inconvenient to run in the consumer's pipeline. A stub reflects the behavior described in the contract; it is not a full replica of the provider and does not verify the real service's internal logic, database, or performance.

Pact and Spring Cloud Contract both solve compatibility problems at service boundaries, but they have different workflows and contract management approaches. Pact is often a good fit when consumers proactively publish integration needs, multiple consumers need to share contracts, and teams want to use a Broker to track versions and deployability. Spring Cloud Contract fits teams that want to manage a contract DSL inside the Spring build process and automatically generate provider tests and stubs from those contracts. Tool selection should be based on organizational structure, ecosystem, service languages, and how teams want to own contracts.

## 6. Managing data state for reliable testing

A contract can only be verified accurately when the provider is in the data state required by the interaction. For example, the interaction "product `SKU-42` exists" is meaningless if this record intermittently appears and disappears in a shared database.

With Pact, `given(...)` in the contract describes the provider state; provider verification maps that state to a data-preparation method. With Spring Cloud Contract, contracts and base class / test setup configuration can work together to establish the state needed for generated tests. Regardless of the tool, data should be managed according to the following principles:

- **Repeatable:** every interaction can be rerun with the same input conditions and expected outcome.
- **Isolated:** one test does not depend on data created or left behind by another test.
- **Cleanable:** test data is deleted or reset after verification if the environment requires it.
- **Parallel-safe:** use distinct identifiers or isolated namespaces so concurrent test runs do not overwrite each other's data.
- **Explicit preconditions:** the provider state name describes the required business state, while the data-preparation code is responsible for creating that state.

Do not use a shared database with arbitrarily changing data and assume all provider verifications will run in a fixed order. When tests run in parallel or are retried after a CI failure, this assumption easily causes *flaky tests*. You can use a dedicated test database, Testcontainers, reproducible fixtures, or a dedicated test-environment management API, depending on the application architecture.

## 7. Contract versioning and CI/CD integration

A contract must be tied to the consumer version that produced it. If an old contract is overwritten without keeping version information, the team cannot easily know which provider version was verified against which consumer version. With Pact Broker, contracts should be published with a stable version identifier—usually based on the commit SHA—along with the appropriate branch or deployment environment information. Do not reuse the same version identifier for two builds with different contents.

The Broker stores contracts and verification results, thereby helping answer the question: is the provider version about to be deployed compatible with the consumer versions currently in use? A deployability check command such as `can-i-deploy` uses recorded compatibility data and deployment status to support pipeline decisions. Its meaning differs from simply asking whether an isolated test passed.

A common pipeline organization is:

| Pipeline | Tasks | Acceptance criteria |
|---|---|---|
| Consumer CI | Run unit tests and Pact consumer tests; publish contract tagged with build version | Consumer tests pass and contract is published |
| Provider CI | Fetch relevant contracts from Broker; start provider; prepare provider states; run verification | All applicable interactions are verified |
| Pre-deployment | Check compatibility against currently deployed versions | Check result permits deploying the intended version |
| Post-deployment | Record the deployed version in the corresponding environment | Broker has updated deployment state to evaluate subsequent releases |

If provider verification fails, the pipeline should stop at the compatibility check step and display the failing interaction. The team can determine whether the cause is an incompatible provider change, an outdated contract, improperly prepared provider state data, or test configuration pointing to the wrong application. If a contract needs to change, consumer and provider teams should coordinate to update, verify, and release in the proper order.

Do not treat a newly verified contract as proof that every running version is compatible. A system may have multiple consumer versions and provider versions coexisting during rolling deployments. Tagging the exact build with its version, branch, environment, and deployment status enables tools to evaluate the actual compatibility matrix.

## 8. Contract testing does not replace other test types

Contract testing has a clear scope: checking whether interactions between components conform to the declared contract. It complements other types of testing:

| Test type | Primary question | Typical scope |
|---|---|---|
| Unit test | Does a function or class handle logic correctly? | Small component, usually with isolated dependencies |
| Component/integration test | Do components inside a service collaborate properly? | Application, database, or controlled dependencies |
| Contract test | Do consumer and provider agree on the interaction at the boundary? | Requests, responses, states, and behavior described by the contract |
| End-to-end test | Does a business flow across the system work? | Multiple connected services and infrastructure |
| Performance/security test | Does the system meet load and security requirements? | Load, latency, access permissions, vulnerabilities, and non-functional attributes |

A passing contract test does not prove that the entire ordering process works properly, that the database is well designed, that the system handles high load, or that the API is secure against all attack types. Nor can it guarantee that the contract captures every business requirement. If both sides implement the same wrong assumption and the contract records that assumption, the test can still pass.

Therefore, combine contract testing with unit tests, component/integration tests, and a small number of end-to-end tests representing critical business flows. Contracts reduce the need to spin up the entire system for every compatibility check, while the remaining test types verify aspects outside the contract's scope.

## 9. When should contract testing be used?

Contract testing is especially useful when:

- Multiple services are developed and deployed independently but depend on each other's APIs.
- A provider has multiple consumers and interface changes can affect other teams.
- Teams need early detection of compatibility-breaking changes before integration or deployment.
- A consumer needs to run tests when the provider is not ready yet, is hard to start, or should not be called over the network on every build.
- CI/CD needs a mechanism to automatically verify compatibility between versions and gate deployments.

For a simple application whose components are released together and have few independent service boundaries, the cost of maintaining contracts may outweigh the benefits. In that case, unit tests and integration tests may suffice. Before adding contract testing, identify which consumer/provider relationships carry interface-change risk and which interactions truly matter.

## 10. Key concepts to remember

- **Contract:** a testable description of the requests, responses, and conditions of an interaction between components.
- **Consumer:** the side that uses the API or interface of another component.
- **Provider:** the side that provides the API or interface being used.
- **Consumer-driven contract:** a contract originating from the consumer's interaction needs and verified by the provider.
- **Provider verification:** running the interactions in a contract against the provider application to confirm compliance.
- **Provider state:** the data or business state that must be prepared before executing an interaction.
- **Stub/mock provider:** a component simulating behavior according to the contract so the consumer can test independently.
- **Pact Broker:** a repository storing Pact contracts, verification results, and version/deployment metadata to coordinate across pipelines.
- **Spring Cloud Contract:** a tool in the Spring ecosystem for defining contracts, generating provider tests, and creating stubs for consumers.
- **Compatibility check:** evaluating whether a version can be safely deployed alongside versions already recorded in an environment.

When starting to build contract tests, choose one critical API interaction, clearly state what the consumer needs, create reproducible test data, and verify both consumer and provider. Only then expand version management, a Broker, or stubs into the pipeline. This approach keeps contracts aligned with real integration needs and makes them a useful part of Java/Spring service development.
