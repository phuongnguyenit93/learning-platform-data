# Why Do Services Still Fail Integration Even When Isolated Tests Pass?

A system made up of multiple services can have all of its individual test pipelines green, yet still fail the moment those services call one another. For example, `order-service` passes tests using a fake response from `catalog-service`, and `catalog-service` also passes its own test suite. At runtime, however, orders fail to read the product price because the two sides use different JSON structures.

There is no contradiction in this situation. Each test suite only proves that a component works properly within the scope and assumptions established by that suite. It does not prove that the assumptions on both sides of a service boundary match.

Contract testing verifies that exact communication layer. In Java/Spring, Pact and Spring Cloud Contract provide ways to describe interactions, verify the provider, and generate stubs so consumers can develop independently while preserving the agreement between both sides.

After this lesson, learners can distinguish what isolated tests prove from what contract testing must verify, identify common causes of integration failures, and explain how to incorporate contract testing into a CI/CD workflow.

## 1. Isolated tests verify each component within a limited scope

A service typically has multiple layers of testing. Each layer has its own goal, but does not automatically cover all communication with other services.

| Test type | What it can prove | What it does not automatically prove |
|---|---|---|
| Unit test | A function or class behaves correctly with controlled inputs and dependencies | Actual HTTP requests, JSON returned by another service, or network configuration |
| Component/service test | A service behaves correctly inside its own test environment | Whether another consumer sends the right request and understands the response |
| Consumer test using self-written mocks | The consumer correctly processes the sample response expected by the consumer team | Whether the real provider returns that exact sample response |
| Provider test | The provider implements the behavior described by the provider's tests | Whether all current consumers are compatible with the provider's changes |
| Integration/E2E test | Several flows pass through multiple components in an integration environment | All version combinations, data variants, network failures, and edge cases |

The easily overlooked gap lies in mocks. When `order-service` mocks `catalog-service`, the development team usually writes sample responses directly in the test. If that sample diverges from the real API, the test can still pass because the consumer and the mock agree with each other. A mock confirms the test's own assumption; it is not independent evidence of the provider's behavior.

Similarly, tests for `catalog-service` may verify controllers, repositories, and responses against the provider's internal expectations. If nothing compares those expectations against the consumer's actual needs, both test suites can remain green even though the contract between the two sides has drifted apart.

This boundary can be visualized as follows:

```mermaid
flowchart LR
    C["Consumer service"]
    M["Consumer-authored mock"]
    P["Provider service"]
    D[("Provider database")]
    C -->|"Unit/service test"| M
    P -->|"Provider test"| D
    C -. "Real communication at integration" .-> P
    style C fill:#e8f1ff,stroke:#4776a8,color:#17365d
    style P fill:#e8f1ff,stroke:#4776a8,color:#17365d
    style M fill:#fff4dc,stroke:#b88728,color:#59400b
```

The two separate test branches produce no evidence for the dashed communication line. Contract testing adds evidence right at that boundary.

## 2. Common reasons why integration fails

### 2.1. The two sides disagree on request and response structure

A consumer can call the right hostname and endpoint yet still fail to read the response. Small differences are enough to break integration:

- Different path or HTTP method—for example, the consumer calls `GET /api/products/{sku}` while the provider only exposes `GET /api/v2/products/{sku}`.
- Different field names: the consumer reads `name`, while the provider returns `displayName`.
- Different data types: the consumer expects `price` to be a number, while the provider returns an object with `amount` and `currency`.
- Missing required field, or a nullable field assumed by the consumer to always have a value.
- Status code or headers do not match what the consumer handles.

For example, the consumer is written against the following response:

```json
{
  "sku": "KB-42",
  "name": "Mechanical keyboard",
  "price": 129000,
  "currency": "VND"
}
```

Meanwhile, the actual provider returns:

```json
{
  "sku": "KB-42",
  "displayName": "Mechanical keyboard",
  "price": {
    "amount": 129000,
    "currency": "VND"
  }
}
```

Both payloads can be valid for their respective services. However, the consumer cannot read `name` or treat `price` as a number as originally assumed. The consumer's unit tests still pass if the mock continues returning the first payload; the provider's tests still pass if they only verify the second payload.

### 2.2. Same data type but different business meaning

This category of failure is harder to spot because the JSON can satisfy the schema.

For example:

- Is `price = 129000` equal to 129,000 VND or 129,000 minor currency units?
- Is the `createdAt` timestamp in UTC or local time?
- Does `status = CLOSED` mean the order is completed or the store has temporarily stopped accepting orders?
- Does `quantity = 0` mean out of stock, undetermined, or invalid data?
- Does an empty list mean no results or that the consumer has not been granted permission to view data?

Checking `number`, `string`, or `array` types is not enough to ensure both sides understand the same concept. The contract needs to express the values and conditions the consumer actually relies on; critical business semantics still need to be agreed upon and clearly documented in specifications, field names, or processing rules.

### 2.3. Differences in serialization and framework configuration

In Java/Spring applications, Java objects do not travel directly over the network. They are converted into HTTP requests and payloads by serializers, converters, and runtime configuration. The following differences can break communication:

- Jackson renames fields due to a naming strategy or annotation.
- `LocalDate`, `LocalDateTime`, and `Instant` are formatted or interpreted differently.
- An `Enum` is serialized as its name, ordinal, or a custom value.
- `BigDecimal` is converted or rounded unexpectedly.
- `Content-Type`, `Accept`, charset, or null-handling behavior differs.
- The consumer is incompatible with new fields or new enum values due to overly strict deserialization.

Tests that directly invoke a service method can bypass the entire HTTP serialization layer. Therefore, if the contract lives at the REST API or message payload boundary, the interaction must be verified at that exact communication boundary.

### 2.4. Differences in protocol and error handling

A request can fail even when the success response has the right structure. Consumer and provider must also agree on:

- How tokens, API keys, tenant IDs, or correlation IDs are passed.
- Rules for pagination, sorting, filtering, and query parameter encoding.
- Status codes for not-found, unauthorized, or invalid-input cases.
- Error response structure and error codes used by the consumer to decide whether to retry or display a message.
- Behavior when headers are missing or an invalid request is sent.

If the consumer only tests the `200 OK` case, handling branches for `401`, `403`, `404`, `409`, or `422` may remain unverified.

### 2.5. Distributed characteristics that only appear when services run together

Testing within a single process usually does not fully reproduce a distributed environment. Once deployed, the system is also affected by:

- Timeouts, latency, and connections dropping mid-flight.
- Retries causing the same request to be sent multiple times.
- Messages processed late, duplicated, or out of expected order.
- Data updates following eventual consistency.
- DNS, service discovery, TLS, proxies, firewalls, and environment configuration.
- Rate limits, circuit breakers, and overload conditions.

An HTTP contract can verify method, path, headers, status, and body. It does not by itself prove that the system meets SLAs, withstands load, handles retries safely, or always has network connectivity. These properties require appropriate test types and monitoring.

### 2.6. Services are deployed at incompatible versions

In a multi-service system, consumers and providers are often built, released, and deployed independently. A change may be safe for a new consumer version yet break an older consumer that is still running.

For example, the provider removes the `name` field immediately after renaming it to `displayName`. The new consumer has already been updated, but an older worker still reads `name`. Tests on the new branch may pass, while production still runs both versions.

Several changes commonly carry the risk of breaking compatibility:

- Removing or renaming a field the consumer uses.
- Changing a field's data type or format.
- Adding a required field to the request that older consumers do not send yet.
- Changing the path, method, status code, or authentication rules.
- Narrowing the set of accepted values or changing the meaning of an existing value.

Adding an optional response field is generally lower risk, but can still cause failures if the consumer deserializes strictly or rejects unknown enums. Therefore, compatibility should not be judged solely on whether a change looks like an "addition" or a "removal"; you need to look at how consumers actually use the API.

## 3. What does contract testing check?

Contract testing verifies a communication agreement between two components. For HTTP, a contract usually describes an interaction consisting of:

1. Context or data state required before the call.
2. The request the consumer sends: method, path, query, headers, and body.
3. The response the consumer needs: status, headers, and the body parts that are used.
4. Matching rules for fixed values, data types, or data patterns.

For message-based services, a contract can describe message structure, metadata, keys, headers, and how the provider publishes or the consumer processes messages.

The goal is to test both sides of the agreement: the consumer actually sends requests matching its expectations, and the provider actually fulfills the published interactions. This can be done without starting the entire system at the same time.

### 3.1. Consumer-driven contracts with Pact

In the consumer-driven contract model, the consumer defines the interactions it needs from the provider. This approach is helpful when one provider serves multiple consumers, each using only part of the API.

Basic flow:

```mermaid
sequenceDiagram
    participant C as Consumer
    participant P as Pact test server
    participant B as Pact Broker
    participant V as Provider
    C->>P: Send request via real client
    P-->>C: Return expected response
    P->>B: Consumer publishes pact
    V->>B: Fetch pacts to verify
    V->>V: Run provider verification
    V->>B: Publish verification results
    B-->>V: Compatibility results by version
```

On the consumer side, the test runs the application's real HTTP client against a mock server managed by Pact. The mock server only responds to declared interactions. If the client changes the method, path, headers, or body, the test can fail. Pact records those interactions into a contract file.

Abbreviated example with Pact JVM:

```java
@Pact(consumer = "order-service", provider = "catalog-service")
public RequestResponsePact productExists(PactDslWithProvider builder) {
    return builder
        .given("product KB-42 exists")
        .uponReceiving("a request for product KB-42")
        .path("/api/products/KB-42")
        .method("GET")
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .stringType("sku", "KB-42")
            .stringType("name", "Mechanical keyboard")
            .decimalType("price", 129000.0)
            .stringValue("currency", "VND"))
        .toPact();
}
```

This is an illustrative interaction declaration; an actual test also needs to configure the Pact JUnit extension and invoke the application client with the mock server URL. Matchers such as `stringType` and `decimalType` allow verifying data types along with sample values rather than forcing every dynamic value to match a fixture identically.

On the provider side, provider verification retrieves interactions from a pact file or Pact Broker and replays requests against the provider application running in a test environment. Before each interaction, the test sets up the corresponding provider state—for example, creating product `KB-42` in the test data. The provider must return a response that satisfies the contract. If the endpoint changed, a field was removed, or the status is no longer right, verification fails.

A provider state is a precondition prepared for an interaction, not part of the data sent by the consumer. Each state must be created deterministically and in isolation so results do not depend on test execution order or leftover data from previous runs.

### 3.2. Pact Broker manages contracts by version

Pact Broker is where published pacts and provider verification results are stored. It helps teams know which consumer version published which contract, which provider version verified those contracts, and whether a version combination is eligible for deployment.

A pipeline typically performs these steps:

1. The consumer runs contract tests and publishes the pact along with its build or commit version.
2. The provider pipeline fetches the relevant pacts for consumers currently in use.
3. The provider runs verification and publishes results tagged with the provider version.
4. Before deploying, the pipeline uses recorded version and environment data to check compatibility, typically via the `can-i-deploy` command.
5. After deploying, the pipeline records the deployed version in the corresponding environment.

Simply publishing a pact is not enough. If the provider does not run verification, the Broker has no evidence that the provider fulfills the contract. Likewise, having verification results alone is not enough to evaluate a release combination if the pipeline does not accurately track versions and deployment records.

### 3.3. Provider-driven contracts and stubs with Spring Cloud Contract

Spring Cloud Contract is commonly used in a model where the provider defines contracts inside the provider's repository. From those definitions, the tool can generate tests to verify the provider and generate stubs so the consumer can test independently.

Abbreviated Groovy contract example:

```groovy
Contract.make {
    description "Catalog returns a product by SKU"

    request {
        method GET()
        urlPath("/api/products/KB-42")
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            sku: "KB-42",
            name: "Mechanical keyboard",
            price: 129000.00,
            currency: "VND"
        )
    }
}
```

When building the provider, the Spring Cloud Contract plugin can generate tests verifying that the real endpoint satisfies this definition. Stubs generated from the contract can be published as artifacts for the consumer to fetch via Stub Runner or a corresponding mechanism in the project.

The key point is that the consumer tests against a stub generated from the shared contract, instead of each team writing an independent mock unrelated to the provider. When the provider changes behavior without updating the contract appropriately, the generated provider tests detect the discrepancy.

Pact and Spring Cloud Contract solve compatibility issues at service boundaries, but organize workflows differently. Pact usually starts from consumer needs and uses a Broker to manage contracts and verification results. Spring Cloud Contract usually starts from provider-managed contracts, then generates provider tests and consumer stubs. Tool choice depends on how teams assign API ownership, release workflows, and the existing ecosystem.

## 4. Where does contract testing fit in a testing strategy?

Contract testing adds a layer of evidence between component testing and integration testing. Each layer still has its own role:

| Test layer | Primary question | Example |
|---|---|---|
| Unit test | Is internal logic correct? | Calculating order total |
| Component/provider test | Does the service implement its internal behavior and endpoints properly? | Controller returns responses according to rules |
| Contract test | Do consumer and provider agree on the needed interactions? | `order-service` calls `catalog-service` and reads the response |
| Integration test | Do components work together in a near-real environment? | Order flow calls catalog, inventory, and payment |
| End-to-end test | Does a business flow across the system complete? | Customer places an order and receives confirmation |

Contract tests generally run faster and have fewer environment dependencies than E2E tests because they do not require standing up the entire system. They can detect API drift early in each service's pipeline. However, they do not verify entire business processes, infrastructure availability, or performance under load.

For example, a contract test can prove that `order-service` receives a product response with the expected `sku`, `name`, and `price`. It does not prove that the inventory system successfully reserved stock before payment was captured. That flow still requires integration or E2E tests.

## 5. Designing contracts for valuable tests

A good contract reflects how the consumer truly uses the provider. If a contract is too broad or too strict, it can create significant noise while still missing critical bugs.

### Describe only what the consumer depends on

If the consumer only reads `sku`, `name`, and `price`, there is no need to lock down every internal field in the response. Constraining unused fields causes changes that do not affect the consumer to break tests, increasing cross-team coordination overhead.

Conversely, fields that the consumer uses to calculate prices, enforce authorization, or transition states must be explicitly checked. Do not omit an important field just because the overall response looks fine.

### Use matchers for dynamic data

IDs, timestamps, UUIDs, or values generated per run should generally not be compared against a fixed fixture value. Use matchers to verify the appropriate type, format, or pattern. Lock down an exact value only when that value is a genuine part of the agreement, such as the currency code `VND` or a specific status.

### Cover meaningful interactions

Beyond the happy path, include cases where the consumer has distinct handling logic:

- Resource not found.
- Request missing fields or containing invalid data.
- Unauthenticated or unauthorized access.
- Conflicts or business states that disallow an operation.
- Empty responses, empty lists, or missing optional fields, if the consumer needs to handle them.

You do not need a contract for every data combination. Prioritize the communication branches that the consumer actually depends on.

### Prepare independent and repeatable provider states

Each interaction needs deterministic input data. Tests must set up their own state and clean up or isolate data so they can run standalone, in parallel, and repeatedly. Avoid relying on test ordering or data pre-existing on a developer's machine.

### Manage versions and verify before deployment

Bind pacts and verification results to specific build or commit versions. Pipelines need to verify the consumer/provider versions actually used in the target environment. Once deployed, record the actual version so compatibility decisions in the next release have reliable data.

### Keep stubs synchronized with contracts

Stubs are only useful when generated from the exact contract the provider verifies. If the consumer uses a hand-written stub or a stale stub that was not updated, tests may stay green while recreating the very problem of mocks failing to reflect the real provider.

## 6. Common misconceptions

**"Having a stub proves the provider works properly."** Stubs help the consumer develop and test independently. They only reflect the contract definition. The provider must still run verification against its real implementation.

**"Passing provider tests means every consumer is compatible."** Provider tests only apply to the contracts included in verification. A consumer that has not published a pact or an older version that was not checked can still fail.

**"Adding a field is always backward compatible."** This depends on whether the consumer tolerates unknown fields, whether the field changes response semantics, and how the serializer is configured. A new enum value or a new required request field can cause failures even if the change looks minor.

**"Contract tests replace integration tests."** Contract tests verify the agreement at the boundary. They do not prove that services collaborate properly across an end-to-end business flow, nor do they thoroughly test infrastructure and distributed properties.

**"Simply publishing contracts to the Broker is enough."** A contract only becomes compatibility evidence once the provider has verified it and the pipeline evaluates the right version combination prior to deployment.

## 7. Limitations to understand when adopting

Contract testing focuses on the interactions that have been described. If the consumer has no test for a field or handling branch, the contract will not automatically detect that the consumer depends on it. If provider verification does not run against the real implementation or uses unrepresentative provider states, results are likewise unreliable.

Failures involving timeouts, throughput, deadlocks, infrastructure permissions, TLS configuration, retries, message ordering, or eventual consistency are only caught if modeled into appropriate test conditions; most require additional integration tests, resilience tests, performance tests, and operational testing.

For asynchronous communication, contracts must accurately describe publishing/consuming direction, payloads, metadata, and processing rules. Checking only the JSON body while ignoring message keys, headers, schema versions, or duplicate message handling can still let integration bugs slip through.

Therefore, contract testing is most valuable when used as a continuous compatibility-checking layer: consumers express real needs, providers verify implementations, and CI/CD uses version-bound results to prevent incompatible combinations from reaching environments.

## 8. Self-check before concluding two services are compatible

When isolated test suites pass but integration fails, ask the following questions in order:

1. Is the consumer calling the exact method, path, query, and headers supported by the provider?
2. Is the consumer using a hand-written mock? Has that mock been checked against the provider's contract?
3. Do fields, data types, null values, enums, date/time formats, and business meanings match?
4. Are the status codes and error responses handled by the consumer verified?
5. Has provider verification run against the real implementation with deterministic provider states?
6. Do the pact or stub versions in use match the consumer/provider versions and target deployment environment?
7. Are there timeout, retry, message ordering, data, or infrastructure configuration issues not covered by contract tests?

Without evidence answering these boundary questions, two passing isolated test suites are not enough to conclude that services are compatible. Contract testing supplies that evidence by testing the interactions the consumer needs and verifying that the provider fulfills the agreement before versions are deployed together.
