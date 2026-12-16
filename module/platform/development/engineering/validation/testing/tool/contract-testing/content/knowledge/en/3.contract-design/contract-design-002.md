# Designing Interactions Around Independent Scenarios

In *contract testing*, a contract typically consists of multiple **interactions** between a consumer and a provider. Each interaction represents a scenario meaningful to the consumer: what request is sent, under what business condition, and what response is expected. Designing **independent** interactions keeps tests stable when execution order changes, when re-run, or when verified against another provider version.

This lesson belongs to the **Contract Design** part of practicing contract testing in Java/Spring with Pact, Pact Broker, and Spring Cloud Contract. The focus is on splitting scenarios, isolating data, and describing expectations at integration boundaries; these rules also help pinpoint breaking changes when integrating contract tests into CI/CD.

## 1. What Makes an Interaction Independent?

For an HTTP API, an interaction can be pictured as follows:

```text
GIVEN   The provider state required before receiving the request
WHEN    The consumer sends a specific request
THEN    The provider must return the response the consumer relies on
```

In Pact, these three parts correspond to `given` (provider state), `uponReceiving` (interaction description and request), and `willRespondWith` (expected response). For inputs that do not depend on stored data, such as malformed request errors, an interaction may not require a separate provider state.

**Independent** means every condition required for an interaction is defined or prepared specifically for it. Interaction B must not assume that interaction A has already run, created data, logged in, or mutated state so that B can succeed. During provider verification, each scenario must be runnable from a known initial state.

Independence does not mean starting a separate server for every test, nor does it mean fixture code cannot be reused. Multiple interactions can share the test application and data-setup helpers, provided each interaction can restore its own preconditions and does not rely on side effects from other interactions.

### Why Split Scenarios?

- **Order independence:** tests remain valid even if the framework reorders verification or re-runs a single interaction after a failure.
- **Easy diagnosis:** a change that breaks `404` for a missing customer only fails the corresponding scenario instead of cascading across an entire test chain.
- **Accurately reflects consumer needs:** consumers use individual API capabilities and do not necessarily follow a fixed sequence of operations.
- **Reduces flaky tests:** data from other scenarios, random outcomes, or ambient environment state does not dictate the current result.
- **Increases CI/CD value:** providers can verify contracts from multiple consumers and versions without replaying a complete user journey.

## 2. Running Example: Checkout Creating an Order

Suppose the `checkout-app` application (consumer) calls `order-service` (provider) using the following API:

```http
POST /orders
Content-Type: application/json

{
  "customerId": "C-101",
  "items": [
    { "sku": "SKU-01", "quantity": 2 }
  ]
}
```

The business conventions of the **illustrative API in this lesson** are:

- If the customer is active and stock is sufficient, the provider returns `201 Created`, including `orderId` and `status: CREATED`.
- If `customerId` does not exist, the provider returns `404 Not Found` with `code: CUSTOMER_NOT_FOUND`.
- If the product does not have enough stock, the provider returns `409 Conflict` with `code: OUT_OF_STOCK`.
- If `quantity` is invalid, the provider returns `400 Bad Request` with `code: INVALID_QUANTITY`.

These are design decisions of the example API, not mandatory status codes imposed by Pact or Spring Cloud Contract. In real projects, use the exact status codes and error structures agreed upon by both parties.

From these conventions, we split into **four separate interactions**:

| Scenario | Precondition | Distinguishing request | Response needed by consumer |
|---|---|---|---|
| Order created successfully | `C-101` is active; `SKU-01` has stock of at least 2 | `customerId=C-101`, `quantity=2` | `201`, `orderId` is a string, `status=CREATED` |
| Customer does not exist | `C-404` does not exist | `customerId=C-404` | `404`, `code=CUSTOMER_NOT_FOUND` |
| Out of stock | `C-101` is valid; `SKU-01` stock equals 0 | `customerId=C-101`, `quantity=2` | `409`, `code=OUT_OF_STOCK` |
| Invalid quantity | No special data required | `quantity=0` | `400`, `code=INVALID_QUANTITY` |

Each row in the table can be executed and verified separately. For instance, the out-of-stock scenario is **not** a follow-up step after the successful order creation scenario; the out-of-stock state is prepared independently before sending the request.

### What Should a Scenario Contain?

A good description should answer five questions:

1. **Who consumes the result?** For example, `checkout-app` needs `orderId` to display the confirmation page.
2. **What is the business condition?** Customer exists, account is active, or product is out of stock.
3. **Which request triggers the scenario?** Method, path, headers, relevant path/query parameters, and JSON body.
4. **Which part of the response does the consumer rely on?** HTTP code, specific headers, fields, and values to handle.
5. **What data must be prepared or isolated?** Customer records, inventory, idempotency records, or mocks of downstream dependencies.

Scenario names should describe **observable behavior**, such as `create order when customer does not exist`, rather than `test 2` or `step after creating customer`. Provider state names should describe **conditions**, such as `customer C-404 does not exist`, rather than implying that another test step has already run.

## 3. Expressing Each Scenario in Pact

Pact lets the consumer describe the requests and responses it relies on, generates Pact files from consumer tests, and uses those files to verify the provider. The interaction for the success scenario can be written using Pact JVM in Java as follows:

```java
@Pact(consumer = "checkout-app", provider = "order-service")
RequestResponsePact createOrderSuccessfully(PactDslWithProvider pact) {
    String request = """
        {
          "customerId": "C-101",
          "items": [{"sku": "SKU-01", "quantity": 2}]
        }
        """;

    return pact
        .given("customer C-101 active and SKU-01 has stock")
        .uponReceiving("create order for active customer with stock")
            .method("POST")
            .path("/orders")
            .headers("Content-Type", "application/json")
            .body(request)
        .willRespondWith()
            .status(201)
            .headers("Content-Type", "application/json")
            .body(new PactDslJsonBody()
                .stringType("orderId", "O-501")
                .stringValue("status", "CREATED"))
        .toPact();
}
```

In this example:

- `given(...)` declares the state that must be prepared when **provider verification** runs. In the consumer test, the Pact mock server does not execute inventory business logic; it responds according to the declared interaction.
- `uponReceiving(...)`, `method(...)`, `path(...)`, and `body(...)` describe the request the consumer needs to send.
- `willRespondWith(...)` defines what the consumer expects to receive. `stringType("orderId", "O-501")` uses `O-501` as a sample value while accepting other strings during provider verification; `stringValue("status", "CREATED")` requires the exact value `CREATED`.

Consumer tests must **actually invoke the application's HTTP client** against the Pact mock server and assert the result received by consumer code. Merely writing a `@Pact` method and generating a JSON file without invoking consumer code will not prove the consumer sends the right request.

The missing-customer scenario is **another interaction**, with a different state and expectation:

```java
@Pact(consumer = "checkout-app", provider = "order-service")
RequestResponsePact customerNotFound(PactDslWithProvider pact) {
    String request = """
        {
          "customerId": "C-404",
          "items": [{"sku": "SKU-01", "quantity": 2}]
        }
        """;

    return pact
        .given("customer C-404 does not exist")
        .uponReceiving("create order for missing customer")
            .method("POST")
            .path("/orders")
            .headers("Content-Type", "application/json")
            .body(request)
        .willRespondWith()
            .status(404)
            .headers("Content-Type", "application/json")
            .body(new PactDslJsonBody()
                .stringValue("code", "CUSTOMER_NOT_FOUND"))
        .toPact();
}
```

Both snippets are illustrative interaction definitions; a real Pact JVM test class also requires imports, JUnit 5 configuration, tests invoking the HTTP client, Pact dependencies, and environment setup. There is no need to run the success interaction before the error interaction. The corresponding provider states will be prepared during provider verification.

### Do Not Over-Constrain to Sample Data

Contracts should be exact where the consumer genuinely depends on exact values, while remaining flexible for valid data that may vary:

- For a provider-generated `orderId`, usually check **the required data type and structure**, rather than forcing every run to return `O-501`.
- For the error code `CUSTOMER_NOT_FOUND`, the consumer uses this code to choose a message; therefore keep the **exact value**.
- For `status: CREATED`, if the consumer branches on status, also check the corresponding value.
- Do not include the entire internal response in the contract if the consumer does not read those fields. Avoid forcing the provider to preserve timestamps, request IDs, or metadata unimportant to the consumer.

Matchers cannot replace business preconditions: `orderId` being a string does not prove the order was persisted properly in the database. Contract testing checks the communication boundary; domain and data-integration tests cover the rest.

## 4. Isolating Provider State per Interaction

During Pact verification, the real provider receives the request and must return a response matching the contract. Therefore, the `given` state must be turned into real data or configuration in the provider's test environment.

For example, in a Spring Boot project, handlers can prepare data as follows:

```java
// Sketch inside the provider verification test class.
// contractFixture is a helper operating on a dedicated test datastore.

@State("customer C-101 active and SKU-01 has stock")
void activeCustomerWithStock() {
    contractFixture.reset();
    contractFixture.insertActiveCustomer("C-101");
    contractFixture.setStock("SKU-01", 10);
}

@State("customer C-404 does not exist")
void missingCustomer() {
    contractFixture.reset();
    contractFixture.setStock("SKU-01", 10);
    // C-404 must not exist in the data for this scenario.
}

@State("SKU-01 is out of stock for active customer C-101")
void itemOutOfStock() {
    contractFixture.reset();
    contractFixture.insertActiveCustomer("C-101");
    contractFixture.setStock("SKU-01", 0);
}
```

These methods are sketch code: `contractFixture` is a project-implemented helper; it is not a built-in Pact API. Provider verification requires additional configuration pointing to the running Spring application and the appropriate Pact source. For the out-of-stock scenario to be verified, the corresponding Pact definition must also use the **exact state name** `SKU-01 is out of stock for active customer C-101`.

A reliable fixture design must ensure:

1. **Each state sets up sufficient data on its own.** Do not depend on customers or stock created by another state.
2. **Data has predictable values.** Use dedicated test IDs, clear data, and fixed clocks if results depend on time.
3. **There is a mechanism to clean up and reset state.** Initialize a dedicated database, use appropriate transactions, or reset the dataset before each interaction; repeated runs leave no side effects.
4. **No uncontrolled shared resources.** Parallel tests need isolated databases/schemas/containers, or proper locking and state cleanup.
5. **Control downstream dependencies.** If `order-service` must call an external payment gateway or inventory service, use test doubles or a managed dependency environment so responses do not fluctuate with third-party systems.

**Note on `@Transactional` in Spring:** annotating a test method with a transaction does not automatically cause HTTP requests sent by the provider verifier to the server to run in the same transaction. If the server handles requests in another thread or transaction, the data may not be visible or changes may not roll back as expected. Design setup/cleanup around the application's actual data boundaries rather than relying on test rollback by default.

Some scenarios like `quantity=0` only need an invalid request and a `400` response; if no background data is needed, do not create a dummy provider state. Still, other conditions affecting the response, such as authentication or validation policies, must be controlled.

## 5. Avoid Turning Contracts into a Dependent Chain of Operations

A poorly isolated design often describes the following journey as **a mandatory chain**:

```text
Test A: POST /orders                  -> receives orderId=O-501
Test B: GET  /orders/O-501            -> depends on A having created the order
Test C: DELETE /orders/O-501          -> depends on B and A
```

If A fails, B and C fail along with it even though the GET and DELETE APIs may still be correct. When the runner changes order or runs only B, B lacks data. This is characteristic of a multi-step workflow test, better suited to certain integration or end-to-end tests, not a good way to organize independent contract interactions.

Redesign it instead:

| Interaction | Separately prepared provider state | Expectation |
|---|---|---|
| `POST /orders` | Valid customer, sufficient stock | `201` with `orderId` |
| `GET /orders/O-501` | Order `O-501` already exists in fixture | `200` with order fields the consumer uses |
| `DELETE /orders/O-501` | Order `O-501` exists and is deletable | Deletion contract response, e.g., `204` |

This way, `GET` does not need to rely on a preceding `POST`; `DELETE` does not need to rely on `GET`. Reusing the sample ID `O-501` does not create a dependency if each state creates its own matching record.

An independent interaction may need multiple preconditions, but it should test **one clear communication scenario**. Do not bundle multiple business branches with different responses into a single test using `if/else` based on environment data; that makes the contract hard to read and makes it hard to tell which change caused a failure.

## 6. Applying the Same Principles with Spring Cloud Contract

Spring Cloud Contract typically uses contract definitions to generate provider-side tests and produce stubs for consumers. Each definition should describe a separately verifiable request/response, just like the scenario-splitting principle in Pact.

Example of a Groovy DSL contract for the missing-customer scenario:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description 'Create order when customer does not exist'

    request {
        method 'POST'
        url '/orders'
        headers {
            contentType(applicationJson())
        }
        body([
            customerId: 'C-404',
            items: [[sku: 'SKU-01', quantity: 2]]
        ])
    }

    response {
        status 404
        headers {
            contentType(applicationJson())
        }
        body([code: 'CUSTOMER_NOT_FOUND'])
    }
}
```

In a real project, definitions like `create-order-success.groovy`, `create-order-customer-missing.groovy`, and `create-order-out-of-stock.groovy` can be placed as separate contracts. The filenames only clarify the example and do not require creating extra files in this exercise.

Unlike Pact's `@State`, the Spring Cloud Contract definition above does not automatically create or delete customers in the database. The provider still needs appropriate setup/fixtures so generated tests always observe the agreed initial state. A common pattern is configuring a base class for generated tests, preparing data before each test, or isolating the test database. The consumer uses stubs generated from the contract and should select the stub version matching the provider version it intends to be compatible with.

| Aspect | Pact | Spring Cloud Contract |
|---|---|---|
| Where scenarios are described | Consumer-driven interactions with `given`/request/response | A contract DSL definition with request/response |
| Preparing provider data | `@State` handlers or equivalent setup mechanism | Setup for generated provider tests, usually via configuration/base class and fixtures |
| What does the consumer check? | Real HTTP client sends requests to the Pact mock server | Consumer code communicates with stubs generated from the contract |
| What does the provider check? | Verification replays Pact interactions against the provider | Contract-generated tests check the provider's responses |
| Version management | Pacts and verification results tied to consumer/provider versions, optionally using Pact Broker | Contract versions and stub/test artifacts tied to build and release processes |

Both approaches fail if a test implicitly depends on data left behind by a previous test. Independence comes from scenario design and the verification environment; it does not appear automatically simply from using a contract testing tool.

## 7. Designing Valuable Yet Non-Redundant Scenarios

Not every combination of data needs a separate interaction. Choose scenarios based on **potential behavioral changes the consumer must handle**:

- **Success flow:** valid data and the response required for the consumer to proceed with business logic.
- **Important business errors:** customer not found, out of stock, duplicate request, or state disallowing the operation, if the consumer actually handles these error codes.
- **Boundary values that alter the response:** quantity equal to 0 versus greater than 0, missing required field, missing required header.
- **Compatibility as APIs evolve:** response field changes type, field removed, new enum value unhandled by consumer, or header/HTTP status code changes.

Conversely, avoid creating dozens of interactions just to change `customerId` from `C-101` to `C-102` when both lead to the same behavior and the consumer has no special logic per ID. Exhaustive testing of calculation combinations, domain constraints, and performance belongs in other appropriate test layers.

### Criteria for Identifying a Non-Independent Interaction

| Sign | Risk | Fix |
|---|---|---|
| Name contains `after previous test`, `step 2` | Depends on ordering | Rename to business condition and create dedicated state |
| Response uses an ID just created by another test | Data is absent when run standalone | Seed a record with a known ID before verification |
| Test only passes when the database already has ambient data | Results vary across machines/CI | Use fixtures and an isolated test database |
| Relies on wall clock, random numbers, or external APIs | Hard to reproduce | Fix time source, use matchers, mock dependencies appropriately |
| One test checks multiple outcomes across unrelated contexts | Failures hard to isolate | Split into interactions by responses handled by consumer |
| Asserts every response field even when unused by consumer | Harmless changes break contract | Keep guarantees the consumer needs; use matchers purposefully |

## 8. Bringing Independent Interactions into CI/CD

With Pact and Pact Broker, the workflow generally follows these steps:

1. **Consumer CI:** runs each consumer test against the Pact mock server; publishes Pacts tagged with the consumer version or commit.
2. **Provider CI:** fetches relevant Pacts from the Broker, prepares provider states for each interaction, runs provider verification against the Spring application, and publishes results under the provider version.
3. **Before deployment:** uses version compatibility data, such as Pact Broker's `can-i-deploy` when configured appropriately, to block deploying an unverified pair of versions to an environment.

With Spring Cloud Contract, provider CI typically runs generated tests and publishes versioned stubs; consumer CI selects the corresponding stub to run communication tests. In both workflows, independent scenarios allow providers to re-run or verify selectively without rebuilding an entire business journey.

For example: a new version of `order-service` changes the customer-not-found error from `404` to `200` with `success: false`. If `checkout-app` relies on `404`, the `create order for missing customer` interaction will fail during provider verification. The success scenario can still pass; the team knows precisely where the contract-breaking change occurred. Detecting incompatibility is meaningful only for versions actually tested and recorded, so version metadata in the Broker or stub artifacts must stay consistent with the pipeline.

## 9. Process for Designing a New Interaction Yourself

When adding a contract testing scenario for Java/Spring, proceed step by step:

1. **Start from consumer behavior.** Identify the path in consumer code that uses the response, and the fields and values it actually needs.
2. **Name the scenario as a condition and outcome.** For example: "When customer does not exist, create order returns `404` with `CUSTOMER_NOT_FOUND`".
3. **Pick the minimal request that distinguishes the scenario.** Specify method, path, body, and meaningful headers.
4. **Define an independent state.** List the records or mocks needed and the reset mechanism before execution.
5. **Declare the response purposefully.** Keep fixed values when the consumer depends on them; use matchers when specific values are allowed to vary.
6. **Check standalone runnability at design time.** Ask: "If only this interaction runs on a fresh test database, does it have everything required to succeed?"
7. **Tie the interaction to versions and verification.** Consumer tests must exercise the real client, provider tests must exercise the real implementation, and CI must record compatibility results accurately.

A well-designed contract describes **an independently verifiable communication commitment**. When each scenario is self-contained with its required request, response, and state, Pact or Spring Cloud Contract fulfills its intended role: catching integration-breaking changes early between consumer and provider across independent development, verification, and deployment.
