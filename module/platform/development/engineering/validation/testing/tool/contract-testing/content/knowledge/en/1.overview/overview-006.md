# Distinguishing Contract Testing, Integration Testing, and End-to-End Testing

In a multi-service Java/Spring system, an API change can break a consumer even while the provider still starts and unit tests remain green. Conversely, a business flow can fail due to database, message broker, authentication, or deployment configuration even when individual APIs still satisfy their contracts. Contract testing, integration testing, and end-to-end testing help uncover different classes of failures.

The most important distinction is **what the test commits to proving**:

- Contract testing proves that both sides of a communication boundary agree on requests, responses, or messages.
- Integration testing proves that connected components collaborate properly within a defined integration scope.
- End-to-end testing proves that a complete business journey works across the system as observed by a user or external caller.

These test types complement each other. A strong contract test suite does not prove the entire system can be deployed and run successfully; a passing end-to-end test does not provide fast, granular feedback for individual API compatibility changes.

## 1. Contract testing

Contract testing verifies the communication agreement between a consumer and a provider. The consumer is the component sending requests or receiving messages; the provider is the component supplying the API or publishing messages. A contract describes the interactions the consumer relies on, such as:

- HTTP method, path, query, headers, and request structure.
- HTTP status, headers, and response fields used by the consumer.
- Name, structure, data types, and rules for messages or events.
- Business preconditions required for an interaction to be valid, expressed through data-preparation states.

A contract is an executable set of expectations. It does not necessarily describe the provider's entire API. In the consumer-driven contract model, the consumer declares the interactions it actually needs; the provider then verifies that the version being built satisfies those interactions.

### Typical contract testing workflow

Suppose `checkout-service` calls `catalog-service` to retrieve product details. Checkout only needs the product ID and stock availability status.

An interaction can be described conceptually as follows:

```http
GET /api/products/42
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": 42,
  "available": true
}
```

With Pact, consumer tests start a mock provider according to the declared interaction. The test calls `checkout-service`'s real client against the mock server and verifies the request the client sends. When the test passes, Pact generates a contract file that can be published to Pact Broker.

On the provider side, `catalog-service` runs provider verification. This process replays the interactions in the contract against the provider under test and verifies the actual response. A provider state prepares the necessary data—for example, creating a product with ID `42` and available status. Verification results are published alongside the provider's version so the team knows which provider version satisfied which contract.

With Spring Cloud Contract, teams usually describe contracts on the provider side using a Groovy or YAML DSL. From the contract, the tool can generate provider-side tests and generate stubs for the consumer to use in tests. The consumer calls the stub instead of needing to start the real provider. This organization also verifies the communication agreement, though the contract management flow usually starts on the provider side.

### What does contract testing catch?

If the consumer requires the boolean field `available`, the following changes can break the contract:

| Provider change | Impact on consumer |
|---|---|
| Removing the `available` field | The consumer no longer receives the data it depends on. |
| Changing `available` from boolean to string | The consumer may fail when decoding or handling the data type. |
| Changing the path or HTTP method | The consumer's request no longer matches the endpoint. |
| Returning a different status than expected | The consumer's error-handling or success branch may change. |
| Adding an optional `description` field | Usually remains compatible if matching rules and the consumer allow extra fields. |

A good contract constrains only what the consumer truly needs. If contract tests require every internal provider field to be present, changes that do not affect the consumer can still break tests and make contracts hard to maintain.

Contract testing is especially useful when services are developed, tested, and deployed independently. Consumer and provider do not need to be deployed together in a full environment to test each interaction. Even so, contract tests do not prove that the entire business flow is correct, that the production database has proper data, that network configuration is accurate, or that every dependency works.

## 2. Integration testing

Integration testing verifies that multiple components work properly when wired together within a chosen scope. The scope can sit inside a single application or span several services. For example:

- Spring controller, service, and repository collaborate properly with a database.
- An application writes messages to Kafka or RabbitMQ, and a consumer receives, decodes, and processes messages correctly.
- Two services call each other over HTTP with realistic serialization, authentication, and timeout configuration.
- A transaction updates multiple tables and preserves data constraints.

Integration tests often use real dependencies in the test environment, such as PostgreSQL or Kafka running via Testcontainers. Some external dependencies may still be replaced with stubs or mocks to isolate scope. Thus, test classification does not depend solely on whether containers or mocks are used; look at which components are being integrated and what is being verified.

For instance, an integration test for `checkout-service` might start the Spring context, connect to a test database, call the checkout endpoint, and verify that the order and related records are persisted. This test can catch JPA mapping bugs, transaction issues, bean configuration mistakes, serialization errors, or SQL query bugs. If `catalog-service` is stubbed, the test does not prove that real communication between the two services complies with the current contract; contract tests can answer that question.

Integration tests provide broader scope and higher confidence than unit tests regarding wiring and real dependencies, but are typically slower, require test environments and test data, and make failures harder to localize when multiple components participate.

## 3. End-to-end testing

End-to-end testing verifies a business journey from its starting point to the outcome observed by a user or external system. Tests usually traverse multiple layers and multiple services in a deployment-like environment.

For example, an E2E test for a shopping journey might:

1. Sign in with a test account.
2. Search for a product and add it to the cart.
3. Submit an order request.
4. Flow through checkout, catalog, inventory, and a payment sandbox.
5. Verify that the order is created and the status displayed to the user is accurate.

E2E tests check many issues that standalone contract tests do not cover: gateway configuration, routing, authentication, coordination across services, environment settings, and the overall business flow. In return, these tests are typically time-consuming, require substantial data and services, and are sensitive to environment state or external dependencies. When they fail, the root cause can reside in any of several layers, making diagnosis take longer.

Not every test making an HTTP call is E2E. A test calling one endpoint on a single service to verify its controller and database is typically an integration test. A test coordinating multiple services while focusing on a single communication boundary may be an integration test. Classify by system scope and verification goal rather than solely by protocol or framework.

## 4. Comparing the three test types

| Criterion | Contract testing | Integration testing | End-to-end testing |
|---|---|---|---|
| Primary question | Do both sides adhere to the communication agreement? | Do connected components collaborate properly? | Does the complete business journey execute properly? |
| Typical scope | One consumer-provider pair or one message type | One application with its dependencies, or a group of components | Multiple layers/services from input to business outcome |
| Dependencies | Mock provider, provider under verification, or stubs generated from contract | Usually real dependencies inside test scope; out-of-scope parts may be stubbed | Deployment-like environment with multiple services and dependencies |
| What is verified | Requests, responses, messages, and compatibility rules | Wiring, serialization, persistence, transactions, broker, connection config | Behavior and outcome of the entire business flow |
| Failures typically caught | Incompatible API changes, type mismatches, or message structure errors | Misconfiguration, mapping bugs, query errors, dependency integration bugs | Multi-service coordination errors, authentication, routing, environment config, business flow bugs |
| Feedback speed | Usually fast and focused | Moderate; depends on dependency count and startup approach | Usually slowest |
| Root-cause localization | Relatively clear at a specific interaction | Requires inspecting components within the integration scope | Can be difficult because many layers participate |
| Key value | Enables safer independent service development and deployment | Verifies real connections and collaborative behavior | Verifies end-to-end business experience |

Observations on speed and cost are common tendencies, not absolute rules. An integration test spinning up many containers may run slower than a small E2E test; a contract test with complex provider states can also take noticeable time.

## 5. One change, three testing perspectives

Continuing with the `checkout-service` calling `catalog-service` example:

**Contract perspective:** The consumer needs `id` and `available`. The Pact consumer test verifies the client sends `GET /api/products/42` properly; provider verification verifies `catalog-service` returns a response satisfying the contract. If the provider deletes `available`, provider-side tests catch it before the new version is deployed alongside the current consumer.

**Integration perspective:** Start `checkout-service`, `catalog-service`, and required dependencies in a test environment. Send a checkout request and verify data is read, computed, and persisted properly. The test can uncover HTTP client configuration bugs, token issues, serialization problems, or data query errors that a mock provider cannot disprove.

**End-to-end perspective:** Execute the ordering journey through the UI or public API in a production-like environment. Verify the user sees the order with the correct status after services coordinate. This test catches issues in the gateway, sign-in, routing, deployment configuration, and system-wide coordination.

All three tests may exercise part of the same behavior, yet each supplies a different kind of evidence. When an API changes, contract tests usually pinpoint early which exact consumer is affected. When errors occur in database connections or message brokers, integration tests usually provide more helpful diagnostics. When a flow only breaks after traversing multiple services, E2E tests reproduce the problem at the business level.

## 6. Roles of Pact, Pact Broker, and Spring Cloud Contract

### Pact and Pact Broker

Pact supports consumer-driven contract testing. A typical workflow comprises these steps:

1. The consumer writes client tests using a mock provider and declares required interactions.
2. The test generates a Pact file describing expected requests and responses.
3. CI publishes the contract to Pact Broker with consumer identifier and version.
4. The provider runs verification against relevant contracts, preparing provider state for each interaction.
5. The provider publishes verification results to the Broker with the provider version.
6. Before deployment, the pipeline checks via `can-i-deploy` whether the intended version has compatibility evidence against versions running in the target environment.

Pact Broker stores contracts, participant versions, verification results, and deployment environment metadata. It helps teams answer: "Which provider version has verified this consumer version?" and "Is it safe to deploy this version into the current environment?". The Broker does not replace a test runner, automatically fix APIs, or guarantee the whole system works; decision quality depends on complete, accurately versioned contracts and verifications.

### Spring Cloud Contract

Spring Cloud Contract integrates with the Spring ecosystem and supports defining contracts, generating provider-side tests, and generating stubs. A common workflow is:

1. The provider describes supported interactions using the contract DSL.
2. The build generates tests verifying that the provider implementation satisfies the contract.
3. The build creates stub artifacts from the same contract.
4. Consumers use stubs—for example, via Spring Cloud Contract Stub Runner—to test clients and processing flows without starting the real provider.
5. Stub artifacts are versioned so consumers select the matching contract.

Abbreviated Groovy DSL example illustrating an HTTP response:

```groovy
Contract.make {
    request {
        method GET()
        urlPath('/api/products/42')
    }
    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body([
            id: 42,
            available: true
        ])
    }
}
```

This example illustrates the request/response section; real projects need to configure a base test, dependencies, provider state setup, and matcher rules appropriate for the Spring Cloud Contract version in use.

Pact is commonly organized around consumers publishing expectations; Spring Cloud Contract is commonly organized around providers defining contracts and releasing stubs. These are common organizational patterns, not strict boundaries of capability. When choosing a tool, consider the current ecosystem, how teams manage contract ownership, HTTP/message support, version storage, and CI/CD integration.

## 7. Bringing the three test types into CI/CD

A pipeline for a service-based system can be organized along the following flow:

```mermaid
flowchart TD
    A[Commit change] --> B[Unit tests]
    B --> C[Consumer contract tests]
    C --> D[Publish contract and version]
    D --> E[Provider verification]
    E --> F[Publish verification result]
    F --> G[Integration tests]
    G --> H[Selective E2E tests]
    F --> I[Compatibility gate: can-i-deploy]
    H --> J[Release evaluation]
    I --> J
```

In practice, some steps can run in parallel. For example, a service's integration tests can run alongside provider verification if they do not contend for the same environment. The compatibility gate must run with the exact participant version, provider version, and target environment. Do not judge deployability solely from a single green contract test if the Broker lacks all relevant versions and verification results.

A sensible distribution is:

- Run unit tests frequently to check small pieces of logic and get fast feedback.
- Run consumer contract tests when changing clients or interactions used by the consumer.
- Run provider verification when changing endpoints, messages, or provider behavior.
- Run integration tests for critical dependencies and connections such as databases, caches, brokers, HTTP clients, and transactions.
- Run a small E2E suite for critical business journeys before releasing or after deploying into an appropriate environment.
- Use version-bound contract and verification results to check compatible deployability across services.

You do not need to run every E2E test on every minor change if environment costs are too high. Conversely, do not drop all E2E tests just because contract and integration tests are green: those test layers do not fully cover system-level configuration and journeys.

## 8. Choosing the right test type for the question to answer

| Question or failure symptom | Suitable test type to start with |
|---|---|
| Does the consumer send the right method, path, headers, and body? | Consumer-side contract test |
| Does the provider still fulfill interactions published by consumers? | Provider contract verification |
| Do generated stubs enable independent consumer testing? | Contract/stub test |
| Does the repository persist and query properly against a real database? | Integration test |
| Does the application publish and consume messages properly via the broker? | Integration test; add contract tests for message structure between producer and consumer |
| Do the gateway, authentication, and multiple services coordinate to complete an order? | E2E test |
| Is the new version compatible with currently running service versions? | Contract verification combined with a compatibility gate in CI/CD |

When a test fails, read its assertions and the boundary it verifies before relabeling it. A test named `OrderIntegrationTest` that only runs a client against a mock server may actually be checking a consumer contract. A test named `ContractTest` that starts multiple services and verifies an entire ordering flow may actually be performing integration or E2E testing. A class name does not determine the nature of the evidence.

## 9. Common misconceptions

**"Contract testing is a miniature integration test."** Both types may make HTTP calls or inspect requests/responses, but their goals differ. Contract testing checks the agreement between two sides and participant compatibility. Integration testing checks behavior when components and dependencies are wired together within a specific scope.

**"Green contract tests mean deployment is completely safe."** A green result only proves the interactions that were described and verified. Missing interactions, overly loose matchers, unrepresentative provider states, or mis-versioned results all diminish evidence value. Performance, load, networking, secret configuration, and overall business flows still require appropriate testing.

**"Having stubs eliminates the need for integration tests."** Stubs help consumers develop independently and verify response handling. They do not prove the database, broker, network, or real provider is properly configured. Critical dependencies still need verification in an appropriate integration scope.

**"E2E tests cover everything so contract tests can be skipped."** E2E tests usually run only a few representative journeys. When a provider changes a response field, E2E tests may not traverse the branch using that field or may only catch the bug after environments are deployed. Contract tests provide focused feedback for API compatibility changes.

**"Contracts must describe every field the provider returns."** Contracts should describe the fields and rules the consumer depends on. Over-constraining turns internal changes or compatible additions into false failures. Under-constraining lets breaking changes slip through. Choose matchers based on how the consumer actually uses the data.

## 10. Principles for adoption

- Clearly identify consumer, provider, and communication boundaries before writing contracts.
- Author contracts from actual consumer needs or provider-published agreements; avoid copying entire internal models.
- Use provider states to produce deterministic, isolated, and repeatable data during contract verification.
- Tie contracts and verification results to participant versions so CI/CD evaluates exact version combinations.
- Use integration tests to verify high-risk real connections and dependencies.
- Use E2E tests for critical business journeys with managed data and environments.
- When one test layer catches a bug, fix it at the offending boundary and add assertions at the appropriate layer so similar bugs are caught earlier.

Choose the test type according to the risk to control: contract tests for communication compatibility, integration tests for component collaboration, and E2E tests for business-journey outcomes. When all three layers are combined appropriately, teams can develop and deploy Java/Spring services independently with clear feedback at every boundary.
