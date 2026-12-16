# Consumer-Driven Contracts

In a microservices architecture, one service often calls APIs or receives messages from many other services. Even a small change on the provider side can break the consumer's business flow: changing a data type, removing a field, changing a status code, or changing how errors are represented. Consumer-driven contract testing (CDC) helps detect such changes before they reach integration or production environments.

In the `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING` module, CDC is a way to automate verifying the interactions actually required by the consuming service. For Java/Spring, Pact provides a DSL for consumers to describe interactions, Pact Broker stores and distributes contracts along with verification results, and Spring Cloud Contract provides another approach to defining contracts and generating tests or stubs. This lesson focuses on CDC principles, the consumer-to-provider workflow, and integrating results into CI/CD.

## 1. What problem does CDC solve?

Suppose `checkout-service` calls `catalog-service` to retrieve product information before calculating an order's price. Checkout only needs the product SKU, name, and price:

```http
GET /api/products/SKU-42
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "SKU-42",
  "name": "Coffee",
  "price": 12.50
}
```

If catalog changes `price` from a number to a string, removes the `id` field, or returns `404` in a case that previously returned `200`, checkout may fail to read the response. Catalog's own unit tests can still be green; checkout's own unit tests can also be green because each side is testing its own internal logic. The failure only appears when the two services meet.

CDC captures the consumer's expectations for each interaction and requires the provider to verify that it satisfies those expectations. As a result, changes that affect the consumer are detected directly in the provider's pipeline.

CDC is suitable when:

- Multiple services are developed and deployed independently.
- A consumer uses only a small subset of a provider's API.
- Teams need fast feedback on compatibility without spinning up the entire integrated system for every run.
- An API or message has multiple consumers with different needs.

CDC does not replace unit tests, integration tests, performance testing, or end-to-end testing. It verifies the interaction boundary between two components; it does not prove that the entire business logic of the system is correct.

## 2. Roles and contents of a contract

In CDC, two roles are defined by the direction of data:

- **Consumer** is the component that calls an API or receives a message from another component. For example: `checkout-service` calling catalog.
- **Provider** is the component that provides an API or emits a message. For example: `catalog-service` returning product information.

A contract typically describes one or more **interactions**. For HTTP, an interaction can include:

| Component | Example | Meaning |
|---|---|---|
| Provider state | Product SKU-42 is active | Data precondition required before verification |
| Request | `GET /api/products/SKU-42` | What the consumer sends |
| Response | `200` and product JSON | What the consumer expects to receive |
| Matching rules | `price` is a decimal number | Rules for matching values |
| Metadata | Consumer, provider, version | Origin and lifecycle of the contract |

A contract describes observable behavior at the communication boundary, not how the provider is implemented internally. The consumer does not need to know whether the provider uses JPA, JDBC, caching, or which internal services it calls. The provider can change those details as long as the interaction still satisfies the contract.

### What is provider state?

Provider state describes the data state or precondition required to execute an interaction. For example, the "get active product" interaction requires a product with code SKU-42 in the test database.

Provider state is not a business API that the consumer calls in production. It is a hook for the contract verification environment to prepare data before each interaction. Each state should have a name expressing the business condition, such as:

- `product SKU-42 is available`
- `customer has an active subscription`
- `order has been cancelled`

State names should be stable and meaningful to both consumer and provider teams. Implementing the state is the provider's responsibility because the provider controls its own data and environment.

### Matching rules keep contracts resilient

Not every field needs to match a fixed value. If the contract only cares that `price` is a number, locking the example value to exactly `12.50` can cause tests to fail when valid data changes to `15.00`. Matching rules allow checking data types or patterns suited to the consumer's needs.

Choose the level of assertion based on the meaning of the field:

- Use exact values when the value is meaningful to the interaction, such as the SKU requested in the URL and returned in the response.
- Use data types or appropriate expressions when the consumer only depends on structure, such as `price` being a number.
- Assert required fields if the consumer needs them for processing.
- Only assert optional fields when the consumer actually has logic that depends on them.

Do not put every field from the provider's response into the contract. Overly broad contracts make the provider hard to evolve and create false failures when parts the consumer does not use change.

## 3. The CDC workflow from consumer to provider

A typical CDC workflow consists of the following steps:

1. The consumer identifies the interactions the application actually uses.
2. The consumer writes tests running its application or adapter against a mock server. The test both verifies consumer behavior and generates the contract.
3. The consumer publishes the contract to the Pact Broker along with the application version.
4. The provider fetches the relevant contracts and runs provider verification against the real application in a test environment.
5. The provider publishes verification results to the Broker.
6. The pipeline uses version information and verification results to decide whether a version can be deployed alongside currently running versions.

```mermaid
flowchart TD
    C[Consumer: checkout-service] --> T[Consumer test with Pact mock server]
    T -->|Generate and publish pact| B[Pact Broker]
    B -->|Provide pacts to verify| V[Provider verification]
    V --> P[Provider: catalog-service]
    V -->|Publish results| B
    B --> D[CI/CD: compatibility check]
    D -->|Eligible| R[Deploy version]
```

The key point is that consumer tests and provider verification have different purposes. The consumer test confirms that the consumer sends the request and handles the response as expected. Provider verification confirms that the running provider application can fulfill that request. Both sides participate in one contract, but each side verifies its own responsibility.

## 4. Writing consumer-side contracts with Pact

Pact allows declaring interactions using a Java DSL. The example below describes `checkout-service`'s expectations when retrieving product SKU-42 from `catalog-service`. Imports and dependency configuration are omitted to focus on the testing flow; exact APIs may vary slightly depending on the Pact JVM version in use.

```java
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "catalog-service")
class CatalogConsumerPactTest {

    @Pact(consumer = "checkout-service")
    RequestResponsePact productIsAvailable(
            PactDslWithProvider builder) {

        return builder
            .given("product SKU-42 is available")
            .uponReceiving("a request for product SKU-42")
            .path("/api/products/SKU-42")
            .method("GET")
            .willRespondWith()
            .status(200)
            .headers(Map.of(
                "Content-Type", "application/json"))
            .body(new PactDslJsonBody()
                .stringValue("id", "SKU-42")
                .stringType("name", "Coffee")
                .decimalType("price", 12.50))
            .toPact();
    }

    @Test
    void checkoutCanReadProduct(MockServer server)
            throws Exception {

        var request = HttpRequest.newBuilder(
                URI.create(
                    server.getUrl() + "/api/products/SKU-42"))
            .header("Accept", "application/json")
            .GET()
            .build();

        var response = HttpClient.newHttpClient().send(
            request,
            HttpResponse.BodyHandlers.ofString());

        assertEquals(200, response.statusCode());
        assertTrue(response.body().contains("SKU-42"));
    }
}
```

In a real project, the test should invoke the actual HTTP client, adapter, or service used by the consumer's production code. Doing so lets the test catch bugs both in how the consumer constructs requests and in how it reads responses. The example above uses JDK `HttpClient` to illustrate calling the mock server; it does not replace testing the application's actual adapter.

A good consumer test has the following characteristics:

- Interactions have clear names describing the business action rather than internal function names.
- Requests accurately reflect the method, path, query, headers, and body sent by the consumer.
- Responses contain only the fields the consumer needs, with appropriate matching rules.
- The test calls the consumer's production code and checks the output the consumer needs.
- Provider states are clearly named so the provider can prepare the corresponding data.

When the test runs, Pact generates a contract file (pact file). This file is an artifact that can be stored and published; it is not merely API documentation. Whenever the consumer changes how it interacts, the test updates the contract to match the new expectations.

## 5. Verifying contracts on the provider side with Spring Boot

Provider verification executes the interactions in the contract against a running provider application. With Spring Boot, you can start the application on a random port and configure Pact to send requests to that port.

Illustrative example with Pact JVM and JUnit 5:

```java
@Provider("catalog-service")
@PactBroker
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class CatalogProviderPactTest {

    @LocalServerPort
    int port;

    @BeforeEach
    void configureTarget(PactVerificationContext context) {
        context.setTarget(
            new HttpTestTarget("localhost", port));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyPact(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @State("product SKU-42 is available")
    void productIsAvailable() {
        productRepository.save(
            new Product(
                "SKU-42",
                "Coffee",
                new BigDecimal("12.50")));
    }
}
```

Imports, repository bean, Broker configuration, and library versions are omitted. In a real project, `productRepository` needs to be injected; the provider state must prepare data in the actual database or data source used by the application. Data should be cleaned up after interactions or created in isolation so each verification run can execute independently.

When verification runs, Pact reads the interactions, invokes the corresponding state handler, sends the request to the provider, and compares the actual response with the expectations in the contract. If the provider returns the wrong status, misses a field the consumer needs, uses the wrong data type, or fails to match a matching rule, the interaction fails.

Principles when implementing provider verification:

- Run against the real provider application in a test configuration; do not mock the controller or service being verified.
- Each provider state must prepare its own required data; do not depend on interaction execution order.
- Use dedicated test data and clean up after runs to prevent tests from affecting each other.
- Do not call real external systems if they can be replaced with controlled test dependencies.
- Keep Broker configuration and tokens in environment variables or CI secret stores; do not commit credentials to the repository.
- Read failed interaction logs to distinguish state data errors, connection errors, application bugs, and contract incompatibility errors.

## 6. Managing contracts with Pact Broker

When there is only one consumer and one provider, teams can store pact files as pipeline artifacts. When there are many services and multiple deployed versions, exchanging files manually becomes hard to manage. Pact Broker solves centralized storage and lookup of contracts.

The Broker stores key information:

- Contracts published by consumers.
- Consumer name, provider name, and the application version that produced the contract.
- Branch or build information identifying the origin of the version.
- Provider verification results for each consumer-provider version pair.
- Deployment environment information to evaluate compatibility between running versions and versions about to be deployed.

Versioning practices must be consistent. Each build should publish contracts with a version identifier traceable back to a commit or build, such as a commit SHA. Provider verification must also associate results with the corresponding provider version. If you only publish a generic contract without version information, teams will struggle to know which build a verification result applies to.

### Pre-deployment checks

Pact Broker supports the `can-i-deploy` query. Pipelines use this query to ask whether a consumer or provider version planned for deployment is compatible with the remaining versions in the target environment.

A pipeline is typically organized as follows:

1. Build and run unit tests.
2. Run consumer contract tests, generate pacts, and publish to the Broker.
3. Run provider verification against the pacts that need to be supported and publish results.
4. Before the deploy step, run a `can-i-deploy` check for the version and target environment.
5. Proceed with deployment only when the Broker has sufficient compatibility evidence according to the team's policy.
6. After a successful deployment, record the deployed version in the corresponding environment so subsequent checks have accurate data.

Do not treat passing consumer tests as proof that the provider is compatible. Consumer tests only prove that the consumer produces and consumes interactions as described in the contract. Provider verification and deployment data in the Broker provide evidence on the provider side and across versions.

## 7. Pact and Spring Cloud Contract

Pact and Spring Cloud Contract both support automating contract testing in the Java ecosystem, but their contract organization and workflows differ.

| Aspect | Pact | Spring Cloud Contract |
|---|---|---|
| Common approach | Consumer defines the interactions it needs | Contracts are usually defined and managed on the provider side |
| Consumer testing | Consumer tests run with a mock server and generate pacts | Consumers can use stubs generated from contracts |
| Provider testing | Provider verification verifies pacts published by consumers | Plugin generates provider verification tests from contracts |
| Contract sharing | Pact Broker manages pacts, verifications, and deployment state | Stubs can be published as artifacts and fetched via Stub Runner |
| Strengths | Clearly expresses individual consumer needs and version compatibility matrix | Integrates smoothly with contract-first/provider-side workflows and stub/test generation |

With Spring Cloud Contract, a Groovy contract can describe an HTTP interaction and be used by the plugin to generate both provider tests and stubs:

```groovy
Contract.make {
    description "Get product by SKU"

    request {
        method 'GET'
        urlPath('/api/products/SKU-42')
    }

    response {
        status 200
        headers {
            contentType(applicationJson())
        }
        body([
            id: 'SKU-42',
            name: 'Coffee'
        ])
    }
}
```

In this common usage, the contract lives on the provider side and the provider build generates tests along with a stub artifact. Consumers can use that stub to test integration without starting the real provider. If a team wants to follow the consumer-driven spirit, both sides still need a process for consumers to state and agree on interaction needs; tools do not automatically decide who owns business requirements.

Choose a tool based on how teams collaborate, the build system, and versioning requirements. Avoid mixing both models without clearly defining the contract's source of truth, where artifacts are published, and who is responsible for updating them when interactions change.

## 8. Identifying compatible vs. breaking contract changes

A change may be valid for the provider yet still break a specific consumer. For example:

| Provider change | Risk to consumer | How CDC detects it |
|---|---|---|
| Removing the `id` field | Consumer uses `id` to link products | Provider verification fails because the response lacks a required field |
| Changing `price` from number to string | Consumer parses price as a numeric type | Data type matching rule fails to match |
| Changing `GET` to require a new mandatory header | Older consumer does not send the header | Request in the pact can no longer be satisfied by the provider |
| Changing status from `200` to `204` | Consumer reads the response body | Status or body does not match the contract |
| Adding an optional field | Consumer is usually unaffected | Contract still passes if the consumer does not require the new field |

Not every change breaks a contract. Adding a response field is usually compatible if the consumer ignores unknown fields and the contract does not lock down the entire response too strictly. However, whether a change is compatible also depends on how the consumer deserializes JSON, serializer settings, and matching rules in the contract. Therefore, contracts should reflect the consumer's actual behavior rather than assuming all clients handle data the same way.

When verification fails, teams should determine:

1. Does the consumer actually depend on the part that just changed?
2. Is the contract asserting too strictly on an unimportant value?
3. Does the provider state create the right data and preconditions?
4. Did the provider make an unintended change, or does the consumer need to update to an agreed change?
5. If a breaking change is needed, can it be rolled out in phases so consumers migrate before removing the old behavior?

Do not modify a contract just to make the pipeline green without confirming that the consumer has accepted the new behavior. A contract is evidence of an agreement between services; updating it should accompany actual changes in the consumer or provider.

## 9. Common design mistakes

**Putting the entire response into the contract.** This causes any internal provider change to easily break tests even when the consumer is unaffected. Describe only the parts the consumer uses.

**Using fixed values for variable data.** If the consumer only needs a numeric field, do not force the provider to always return one exact sample number. Use matching rules to check the appropriate type or value domain.

**Order-dependent provider states.** One interaction creating data for another interaction to use makes tests hard to run in parallel and hard to reproduce failures. Each state should prepare the preconditions for its own interaction.

**Testing contracts only with mocks on the consumer side.** The mock server helps generate contracts and test the consumer, but it does not prove the real provider satisfies the contract. Provider verification is required.

**Not tying contracts to build versions.** Old verification results can be mistaken as applying to new builds. Publish pacts and verifications with traceable version metadata.

**Treating contract tests as end-to-end tests.** CDC does not verify full flows across all services, overall business correctness, resilience under high load, or real deployment behavior. Other appropriate testing layers are still required.

**Ignoring environment configuration errors.** Wrong Broker URL, token, provider port, or test data can cause verification to fail before the contract is even checked. Separate infrastructure errors from contract mismatch errors to address the true root cause.

## 10. Integrating CDC into CI/CD and team workflows

CDC works best when automated on both sides and tied to the deployment lifecycle. A practical setup is:

- **Consumer pipeline:** run tests on changes; publish pacts tagged with build version and branch.
- **Provider pipeline:** fetch pacts to verify from the Broker; start the Spring Boot application with test data; run provider verification; publish results.
- **Deploy pipeline:** check compatibility of the candidate version against versions currently deployed in the target environment.
- **API change process:** notify affected consumers, maintain old behavior during a transition period when needed, and only remove old interactions after having evidence that consumers have updated.

Agree on consumer/provider naming conventions, how versions and branches are created, deployment environments, where secrets are stored, and how stale pacts are handled. When there are multiple consumers, the provider must verify all contracts still within support scope, not just the contract of a consumer being developed by the team at the same time.

For asynchronous or message-based APIs, the principle remains similar: the consumer defines the structure and content of the message it needs to receive, and the provider verifies that emitted messages satisfy the contract. Clearly distinguish message contracts from HTTP contracts because trigger mechanisms, metadata, and verification methods may differ.

## 11. Checklist for completing a CDC contract

Before bringing a contract into the pipeline, verify:

- [ ] The consumer, provider, and interactions to protect are properly identified.
- [ ] Requests accurately reflect the real method, path, query, headers, and body.
- [ ] Responses include only fields the consumer needs and have appropriate matching rules.
- [ ] Provider states describe clear data preconditions that can be prepared independently.
- [ ] Consumer tests call real integration code and pass against the mock server.
- [ ] Provider verification runs against the provider application with isolated test data.
- [ ] Pacts and verifications are published with traceable version metadata.
- [ ] The pipeline checks compatibility before deploying to the target environment.
- [ ] The team knows how to handle breaking changes and has a consumer migration plan.

CDC creates a concrete feedback loop between consuming and providing teams. Consumers express their needs through executable tests; providers prove their ability to satisfy them through verification; the Broker connects that evidence to versions and deployment environments. When designed with just enough detail and wired into CI/CD, contracts allow teams to develop independently while keeping integration risk under control.
