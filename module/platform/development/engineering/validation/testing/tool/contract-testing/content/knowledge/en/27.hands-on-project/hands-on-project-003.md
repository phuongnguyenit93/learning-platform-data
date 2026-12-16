# Verifying a Provider with Both Existing and Non-Existent Data

A provider truly satisfies its contract only when it returns the right outcome for both existing and non-existent data. Testing the happy path alone misses common defects: an endpoint always returning `200` with an empty object, returning `500` when the repository finds no record, or returning `404` with a body and `Content-Type` that do not match what the consumer needs. This exercise builds two interactions for the same endpoint, prepares provider data deterministically, and verifies both using **Pact provider verification** and **Spring Cloud Contract (SCC)**.

The context is a Java/Spring system where **order-service** exposes an order-reading API to **checkout-service**. For an existing order, the provider returns `200` with order data. For a non-existent order ID, the provider returns `404` with a structured error. The consumer needs to distinguish both outcomes to display the order or handle the not-found case.

This lesson belongs to the **Hands-on Project** chapter in the Java/Spring contract testing module using **Pact, Pact Broker, and Spring Cloud Contract**. The objective is executing the end-to-end flow from interaction definition, provider state preparation, running verification against the real Spring application, reading mismatches, and isolating data, to feeding results into CI/CD.

After this lesson, you will be able to:

- Build two contracts for `GET` order: one ID with data and one ID without data.
- Represent both states using Pact provider states and `@State` callbacks.
- Prepare fixtures for provider tests so each interaction runs independently.
- Use Spring Cloud Contract generated tests to verify the same two responses.
- Distinguish a business `404` error from a `500` error caused by exception mapping or infrastructure.
- Verify status, headers, body, JSON types, and error schema.
- Re-run verification reliably in CI without accessing staging/production data.

## 1. Scenario and Acceptance Criteria

The provider exposes the endpoint:

~~~http
GET /v1/orders/{orderId}
Accept: application/json
~~~

Two cases to protect:

| Case | Provider data | HTTP status | Response body |
|---|---|---:|---|
| Order exists | `ORD-42` present in test database | `200` | Order JSON |
| Order does not exist | `ORD-404` absent from test database | `404` | Problem Details JSON |

Success response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
~~~

~~~json
{
  "orderId": "ORD-42",
  "status": "PAID",
  "totalCents": 125000
}
~~~

Not-found response:

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
~~~

~~~json
{
  "type": "about:blank",
  "title": "Not Found",
  "status": 404,
  "detail": "Order ORD-404 was not found"
}
~~~

The values above are synthetic fixtures for this exercise. In real APIs, the error format may use RFC 9457 Problem Details or a custom schema agreed with consumers.

**Acceptance criteria go beyond status codes.** The provider must return the right status, media type, fields the consumer uses, and JSON type for each field. For example, `totalCents` must be a JSON number; the string `"125000"` is not equivalent to the number `125000`.

## 2. Distinguishing Three Layers: Contract, Provider State, and Provider Behavior

These three concepts work together to produce meaningful verification:

| Component | Role | Example in this lesson |
|---|---|---|
| Contract interaction | Describes the request and expected response | `GET ORD-42` → `200`; `GET ORD-404` → `404` |
| Provider state | Prepares preconditions before each interaction | Order `ORD-42` exists or order `ORD-404` does not exist |
| Provider behavior | Real Spring code handling the request | Controller, service, repository, and exception handler |

~~~mermaid
flowchart TD
  A["Provider verifier receives interaction"] --> B["Apply provider state"]
  B --> C["Prepare test data"]
  C --> D["Send HTTP request to Spring provider"]
  D --> E["Controller + service + repository"]
  E --> F["Actual HTTP response"]
  F --> G["Compare status, headers, body"]
  G --> H{"Matches contract?"}
  H -->|Yes| I["Verification PASS"]
  H -->|No| J["Mismatch report"]
~~~

The contract does not insert data into the database by itself. Provider state does not prove the response is right by itself. The verifier must invoke the running provider inside the test context and compare the actual response against the interaction.

### 2.1. Why Are Two States Needed?

If you only check `ORD-42`, the provider might work when the repository finds a record yet misbehave on `Optional.empty()`.

If you only check `ORD-404`, the provider might return `404` properly yet return `404` for every ID, even existing orders.

The two interactions complement each other:

- Existing data: proves the read path and entity-to-response mapping work.
- Missing data: proves the provider translates a not-found state into an HTTP `404` matching the contract.

## 3. Designing Deterministic Fixtures

Use a small, clear, reproducible dataset:

~~~text
Test database: contract_test
  ORD-42
    status: PAID
    totalCents: 125000

  ORD-404
    does not exist
~~~

Conventions:

1. `ORD-42` is always created in the provider state of the success interaction.
2. `ORD-404` is guaranteed absent before the `404` interaction.
3. Each interaction prepares its own state; never rely on a previously executed test.
4. Tests never read staging or production databases.
5. Fixtures contain no real customer details, tokens, or real payment data.
6. The test database is reset or isolated by namespace between verification runs.

You can use H2, Testcontainers, or a dedicated test database. Choose a database type that reflects important provider behavior sufficiently. If production uses PostgreSQL and logic depends on specific data types, constraints, or SQL, Testcontainers PostgreSQL usually provides evidence closer to production than H2.

### 3.1. Data Must Be Committed Before the Request

If the provider test starts the HTTP server on another thread, the transaction creating fixtures must commit before the request reaches the repository. A test transaction rolled back at the end of a test can prevent the server thread from seeing uncommitted data.

Therefore:

- Do not wrap the entire provider verification in a test transaction and expect the HTTP server thread to read uncommitted data.
- Prepare fixtures via repository/service in the state callback with a transaction that completes before the request.
- If using SQL setup, verify execution order and transaction boundaries.
- Clean up data inside the isolated test database.

## 4. Provider Implementation Must Have Both Outcome Branches

A simple service can use a repository returning `Optional`:

~~~java
@Service
public class OrderQueryService {

    private final OrderRepository repository;

    public OrderQueryService(OrderRepository repository) {
        this.repository = repository;
    }

    public OrderView getOrder(String orderId) {
        OrderEntity order = repository.findById(orderId)
            .orElseThrow(() -> new OrderNotFoundException(orderId));

        return new OrderView(
            order.getId(),
            order.getStatus().name(),
            order.getTotalCents()
        );
    }
}
~~~

Controller:

~~~java
@RestController
@RequestMapping("/v1/orders")
public class OrderController {

    private final OrderQueryService service;

    public OrderController(OrderQueryService service) {
        this.service = service;
    }

    @GetMapping("/{orderId}")
    public OrderView getOrder(@PathVariable String orderId) {
        return service.getOrder(orderId);
    }
}
~~~

Exception handler:

~~~java
@RestControllerAdvice
public class OrderExceptionHandler {

    @ExceptionHandler(OrderNotFoundException.class)
    ResponseEntity<ProblemDetail> orderNotFound(
            OrderNotFoundException exception) {

        ProblemDetail problem = ProblemDetail.forStatus(404);
        problem.setTitle("Not Found");
        problem.setDetail(exception.getMessage());

        return ResponseEntity.status(404)
            .contentType(MediaType.APPLICATION_PROBLEM_JSON)
            .body(problem);
    }
}
~~~

These classes illustrate the boundary under verification. DTO names, constructors, and exceptions may differ in your application. What matters is that the not-found exception maps to `404` with the contract's media type and body, rather than falling through to a generic handler and becoming `500`.

### 4.1. Do Not Turn Every Exception into 404

Never catch `Exception` broadly and return `404`. Database connection failures, mapping errors, or service bugs do not mean the order does not exist. Only the exception representing the business not-found state should map to `404`.

If a provider returns `404` on database errors, a contract test covering only missing data could mask a severe defect. Keep error mapping properly classified.

## 5. Defining the Two Pact Consumer Interactions

Pact consumer contracts record the requests the consumer actually sends and the responses it needs to handle.

First interaction:

- Provider state: `an order exists`.
- Request: `GET /v1/orders/ORD-42`.
- Response: `200`, `application/json`, order JSON.

Second interaction:

- Provider state: `no order exists`.
- Request: `GET /v1/orders/ORD-404`.
- Response: `404`, `application/problem+json`, Problem Details.

Pact JVM DSL example:

~~~java
@Pact(consumer = "checkout-service", provider = "order-service")
public RequestResponsePact existingOrder(PactDslWithProvider builder) {
    return builder
        .given("an order exists", Map.of("orderId", "ORD-42"))
        .uponReceiving("a request for an existing order")
            .path("/v1/orders/ORD-42")
            .method("GET")
            .headers("Accept", "application/json")
        .willRespondWith()
            .status(200)
            .headers("Content-Type", "application/json")
            .body(new PactDslJsonBody()
                .stringValue("orderId", "ORD-42")
                .stringValue("status", "PAID")
                .integerType("totalCents", 125000))
        .toPact();
}

@Pact(consumer = "checkout-service", provider = "order-service")
public RequestResponsePact missingOrder(PactDslWithProvider builder) {
    return builder
        .given("no order exists", Map.of("orderId", "ORD-404"))
        .uponReceiving("a request for an unknown order")
            .path("/v1/orders/ORD-404")
            .method("GET")
            .headers("Accept", "application/json")
        .willRespondWith()
            .status(404)
            .headers("Content-Type", "application/problem+json")
            .body(new PactDslJsonBody()
                .stringValue("type", "about:blank")
                .stringValue("title", "Not Found")
                .integerType("status", 404)
                .stringValue("detail", "Order ORD-404 was not found"))
        .toPact();
}
~~~

This is an illustrative Pact JVM example; imports, JUnit integration, and API overloads must match your project version.

### 5.1. Why Does Provider State Live in given?

`given` states the precondition the provider must establish before replaying the interaction. It is not part of the HTTP request. The provider verifier reads the state description and invokes the matching state handler to prepare fixtures.

Both states should describe business preconditions:

- `an order exists`
- `no order exists`

Do not name states `return 200` or `return 404`. Status codes are the outcome under test, not the input data state. If a state callback merely configures a mocked response instead of preparing provider data, verification loses its value.

### 5.2. State Parameters Enable Reuse

Pact can pass parameters to provider states, such as `orderId`. A callback can then reuse one handler across multiple IDs. Keep parameters simple, validate them before use, and never allow Pact payloads to drive arbitrary queries outside the test environment.

## 6. Writing Provider State Handlers in Pact JVM

Provider verification requires callbacks that prepare state matching the names recorded in the Pact. Example:

~~~java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@Provider("order-service")
@PactBroker
@ExtendWith(PactVerificationInvocationContextProvider.class)
class OrderProviderPactVerificationTest {

    @LocalServerPort
    int port;

    @Autowired
    OrderRepository repository;

    @BeforeEach
    void configureTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyPact(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @State("an order exists")
    void orderExists(Map<String, Object> parameters) {
        String orderId = (String) parameters.get("orderId");

        repository.deleteById(orderId);
        repository.save(new OrderEntity(
            orderId,
            OrderStatus.PAID,
            125000L
        ));
    }

    @State("no order exists")
    void orderDoesNotExist(Map<String, Object> parameters) {
        String orderId = (String) parameters.get("orderId");
        repository.deleteById(orderId);
    }
}
~~~

This code is a skeleton for Pact JVM JUnit 5; `HttpTestTarget` instantiation, annotation imports, and method signatures may vary by version. If a state does not use parameters, the callback does not need a parameter argument. Check the API of your pinned Pact JVM version.

### 6.1. State Callbacks Must Prepare Data, Not Stub Responses

In `orderExists`, the repository saves a real entity into the test database. Then the Pact verifier sends an HTTP request to the Spring application; the controller and service query that entity.

In `orderDoesNotExist`, the callback deletes that exact ID from the test database. The verifier sends a request to the same endpoint; the repository returns empty, and the exception handler must produce `404`.

If a callback uses a mock web server to return canned JSON, the real provider implementation is bypassed. That would be a consumer mock test, not provider verification.

### 6.2. Cleaning State and Avoiding Cross-Interaction Interference

A state handler should be repeatable. `deleteById` may throw an exception if a record does not exist depending on the repository; check existence first or use an appropriate delete-if-present API.

You can add state teardown if your test framework/version supports it. Still, the most reliable approach is having each state callback prepare all required preconditions independently rather than relying on prior cleanup.

### 6.3. Do Not Run Provider Verification in Parallel on Shared Data

If two interactions share an ID or database schema and run concurrently, state callbacks may write or delete records while another request is reading. That causes flaky tests.

Solutions:

- Use distinct IDs per interaction.
- Use separate databases/schemas/containers per test worker if running in parallel.
- If isolation is not in place, run verification sequentially.
- Never use a shared staging database as a provider state store.

## 7. Configuring Pact Provider Verification

Provider verification must resolve the appropriate Pact artifact from Pact Broker, start the provider, and publish results tied to the exact version.

Example configuration:

~~~text
pact.provider.version=<immutable-provider-commit>
pact.provider.branch=<provider-branch>
pactbroker.url=<broker-url>
pactbroker.auth.token=<secret-from-ci>
~~~

Never commit tokens into source code or test resources. CI injects secrets via a secret store. The provider version should be a commit SHA or immutable build identifier; branch is passed separately.

When using branch/deployment selectors, verify that Pact Broker returns both interactions. For this exercise, the report must show:

- `checkout-service`'s Pact was resolved.
- Interaction `a request for an existing order` was verified.
- Interaction `a request for an unknown order` was verified.
- The corresponding provider state handlers were invoked.
- The verification result was published for the right provider version.

### 7.1. Configuring the Target per Application Type

With Spring Boot random port, the target must point to the actual port bound by the test application. Never hard-code port `8080` when the test server is configured for a random port.

If using a `MockMvc` target, provider tests run inside the Spring test context without opening a TCP port. Pick a target consistent with your test goal:

- `MockMvc` fits testing controllers/filters/serialization inside the servlet test context.
- HTTP target with random port tests the application over a real HTTP listener.
- `WebTestClient` target fits WebFlux/reactive applications.

Whichever target you choose, the provider's service/repository and exception mapping must execute for real within the boundary to protect.

## 8. Expected Mismatches for Existing Data

For `ORD-42`, the response must match:

| Part | Expectation |
|---|---|
| HTTP status | `200` |
| `Content-Type` | `application/json` |
| `orderId` | String `ORD-42` |
| `status` | String `PAID` |
| `totalCents` | JSON integer/number `125000` |

Typical failures:

- Provider returns `404`: fixture was not saved, transaction did not commit, or service queried the wrong ID.
- Provider returns `500`: mapper or repository threw an unhandled error.
- `totalCents` is a string: DTO or serializer declared the wrong type.
- Missing `status`: response mapper omitted the field or serialization config differed from expectations.
- `Content-Type` is `text/plain`: wrong message converter or controller response configuration.

Do not adjust Pact expectations to match an incorrect response that the consumer cannot use. First verify what type OpenAPI/the public API and consumer requirements agree upon.

## 9. Expected Mismatches for Non-Existent Data

For `ORD-404`, the response must match:

| Part | Expectation |
|---|---|
| HTTP status | `404` |
| `Content-Type` | `application/problem+json` |
| `type` | `about:blank` |
| `title` | `Not Found` |
| `status` | JSON number `404` |
| `detail` | `Order ORD-404 was not found` |

Typical failures:

- `200` with empty body: provider did not translate empty result into not found.
- `500`: `NoSuchElementException` or another exception fell through to the generic handler.
- `404` with `application/json`: `Content-Type` does not match the consumer error decoder.
- `404` with plain string body: wrong error schema.
- `status` field is string `"404"`: wrong JSON type.
- `detail` contains a stack trace: leaks internal details.
- Body mentions `ORD-42`: state/fixture or exception message used the wrong ID.

A `404` response with the right status but wrong body can still break a consumer that parses `ProblemDetail` or relies on `detail` to classify errors.

## 10. Verifying Both Cases with Spring Cloud Contract

Spring Cloud Contract can describe the same two HTTP interactions using the Groovy DSL. Success contract example:

~~~groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description 'Return an existing paid order'

    request {
        method GET()
        url('/v1/orders/ORD-42')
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
            orderId: 'ORD-42',
            status: 'PAID',
            totalCents: 125000
        )
    }
}
~~~

Not-found contract:

~~~groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description 'Return not found for an unknown order'

    request {
        method GET()
        url('/v1/orders/ORD-404')
        headers {
            accept(applicationJson())
        }
    }

    response {
        status NOT_FOUND()
        headers {
            contentType('application/problem+json')
        }
        body(
            type: 'about:blank',
            title: 'Not Found',
            status: 404,
            detail: 'Order ORD-404 was not found'
        )
    }
}
~~~

The SCC plugin generates provider tests and WireMock mappings from the two contracts. Exact DSL syntax and generated test conventions depend on the Spring Cloud Contract version.

### 10.1. Preparing Provider Data for Generated Tests

A JUnit 5 base class can prepare baseline data used by both interactions:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
public abstract class OrderContractBase {

    @Autowired
    private OrderRepository repository;

    @BeforeEach
    void prepareContractData() {
        repository.deleteAll();

        repository.save(new OrderEntity(
            "ORD-42",
            OrderStatus.PAID,
            125000L
        ));
    }
}
~~~

Configure the SCC Maven plugin to point `baseClassForTests` to this class and select the appropriate test framework. The generated test for `ORD-42` finds the record; the generated test for `ORD-404` does not find it because the baseline does not create that ID.

Because this approach uses one shared baseline for both contracts, it is simple and deterministic. If the project has multiple provider states or more complex data, use the per-generated-test/contract setup mechanism supported by your SCC version. Do not assume Pact `@State` callbacks are automatically invoked by SCC; the two frameworks have separate state setup mechanisms.

### 10.2. When Using an HTTP Target Instead of MockMvc

If provider tests run against a real server on a dynamic port, fixture setup must commit before requests are sent. Configure the target and base class according to the chosen SCC mode. Never allow an outer test transaction to roll back fixtures before the server thread reads them.

## 11. Comparing Pact and Spring Cloud Contract in This Exercise

| Criterion | Pact | Spring Cloud Contract |
|---|---|---|
| Where interactions are described | Consumer Pact test | Groovy/YAML contract source |
| Representing data states | `given(...)` in Pact interaction | Fixtures/setup in provider generated test base or version-appropriate state mechanism |
| Provider setup | Provider state callback such as `@State` | Generated tests run with configured test base/setup |
| Verification | Pact provider verifier | SCC generated provider tests |
| Consumer stub | Pact mock server | WireMock mappings / Stub Runner |
| Artifact | Pact JSON in Broker | Stubs JAR or contract artifact per workflow |
| Compatibility workflow | Broker matrix and `can-i-deploy` | Organization's CI/build/repository policy |

Do not use Pact `given` inside SCC DSL or vice versa. Both tools can protect responses with and without data, while keeping each framework's lifecycle and state-preparation mechanisms distinct.

## 12. Consumers Must Also Test Handling 200 and 404

Provider verification proves the provider returns the expected responses. Consumer tests must prove the application invokes its client and handles both outcomes.

Example consumer logic:

~~~java
public OrderSummary loadOrder(String orderId) {
    try {
        Order order = orderClient.getOrder(orderId);
        return OrderSummary.found(order);
    } catch (OrderNotFoundException exception) {
        return OrderSummary.missing(orderId);
    }
}
~~~

Consumer tests should verify:

- On `200`, the generated/production client deserializes the DTO properly and the business flow can use the data.
- On `404`, the error decoder reads the status and Problem Details accurately.
- The consumer distinguishes not-found from `401`, `403`, `409`, and `5xx`.
- Not every exception is turned into "order does not exist".
- `404` is not retried as a transient error unless policy requires it.
- Sensitive body data is not logged.

Pact consumer tests typically call the production client through the Pact mock server. SCC Stub Runner can start a WireMock stub generated from contracts so the consumer can test its client. These are consumer-side tests; they do not replace provider verification.

## 13. Minimum Test Matrix

The two core interactions can expand into a matrix:

| ID | Provider state | Request | Expected | Purpose |
|---|---|---|---|---|
| A | Order `ORD-42` exists | `GET ORD-42` | `200` + Order | Happy path |
| B | Order `ORD-404` does not exist | `GET ORD-404` | `404` + Problem | Not found |
| C | Order exists but is cancelled | `GET ORD-42` | `200` + `CANCELLED` | Verify business status if consumer depends on it |
| D | Malformed order ID | `GET` invalid ID | `400` + Problem | Validation path |
| E | Database unavailable | `GET ORD-42` | `5xx` per policy | Distinguish infrastructure error from not found |

The core exercise requires A and B. C, D, and E are extensions you can add when real consumers depend on those behaviors. Never put a database outage into a "does not exist" provider state; the two situations carry different meanings.

## 14. Checking Status, Headers, and Body as One Unit

Contract verification should inspect the complete response:

1. **Status:** Does `200` or `404` match the state?
2. **`Content-Type`:** Is success JSON and error Problem JSON?
3. **Body shape:** Are required fields present?
4. **JSON types:** Are numbers, strings, booleans, and nulls accurate?
5. **Values:** Do order ID/status/detail match the fixture?
6. **Other headers:** Cache, correlation, or API version headers if the consumer depends on them.

Do not assert only `status == 404`. A consumer may receive `404` yet fail to parse the body due to the wrong media type; in that case, the contract has not protected the interaction adequately.

### 14.1. Avoid Exact-Matching Unnecessary Dynamic Values

If the response contains `timestamp`, `traceId`, or `requestId`, use type/format matchers when the consumer only needs the field to exist in the right format. Exact-matching those values makes tests sensitive to time or run IDs.

Conversely, `orderId`, `status`, and `totalCents` in this example are critical business data; keep matchers strict enough to catch a provider returning the wrong order or wrong amount.

## 15. Data Isolation and Repeatability

A sound provider state must run independently multiple times:

- `orderExists(ORD-42)` deletes/rewrites the fixture by ID to avoid stale data.
- `orderDoesNotExist(ORD-404)` ensures the ID is absent before the request.
- The test database is reset per test suite or namespace.
- Do not depend on interaction order.
- Do not use random IDs when the contract specifies an exact path.
- If running in parallel, each worker has its own database/schema or isolated data.
- Cleanup never deletes data belonging to other tests.

### 15.1. Why Calling deleteAll Only Once at Suite Start Is Risky

If tests retry, re-run a single interaction, or run a single method in isolation, state may no longer match the initial state. One-time setup makes results depend on test order and history.

Prefer idempotent state callbacks or per-interaction fixture setup. If sharing a database container, namespace by test run/worker.

### 15.2. Do Not Use a Shared Production-Like Environment as a State Store

Staging data can be altered or cleaned up by other people. Contract verification requires controlled data that does not depend on another team's schedule. Testcontainers or ephemeral databases keep results reproducible.

## 16. Diagnosing Failures by Interaction

| Symptom | Possible cause | Where to check |
|---|---|---|
| Pact state is not invoked | State description in Pact differs from `@State` name | Match state strings and provider verifier logs |
| `200` interaction returns `404` | Fixture not saved/committed or wrong ID | State callback, transaction, repository query |
| `404` interaction returns `200` | Stale record remains or state callback failed to delete ID | Test database and cleanup |
| `404` interaction returns `500` | Not-found exception not mapped | `ControllerAdvice` and exception type |
| Status matches but verification fails | Header/body/schema mismatch | Field-by-field mismatch report |
| Wrong `Content-Type` | Controller/exception handler missing media type | Actual response headers |
| JSON number serialized as string | DTO/serializer declares wrong type | Raw response and Jackson config |
| Passes alone, fails in suite | Shared state, order dependency, or parallel race | Fixture reset and database isolation |
| Provider test does not call real app | Target points to a mock or test double | Pact target / SCC test configuration |
| Consumer mock test passes, provider verify fails | Client interaction is valid, provider behavior is wrong | Provider verification report |
| Pact not found in Broker | Wrong publish/selector/participant metadata | Pact version, branch, and selectors |
| Verification result missing | Result publish failed or wrong provider version | Broker credentials and provider version |
| SCC generated tests run `0` tests | Plugin did not discover contracts or wrong lifecycle | Contract directory, generated sources, test report |

### 16.1. Troubleshooting Flow When a 404 Contract Fails

1. Confirm which ID the Pact/SCC interaction requests.
2. Check whether state setup ran.
3. Query the test database to confirm the ID is actually absent.
4. Send a request directly through the provider test target and record status/body.
5. Check whether the exception handler intercepts `OrderNotFoundException`.
6. Inspect `Content-Type` and Problem Details fields.
7. Compare JSON types against the contract.
8. Re-run the interaction after resetting fixtures.
9. Modify the contract only when API requirements or consumer expectations genuinely change.

## 17. Evidence in CI/CD

Provider verification should produce a report traceable enough for auditing:

~~~text
provider: order-service
providerVersion: <provider-commit-sha>
providerBranch: main
consumer: checkout-service
consumerVersion: <consumer-commit-sha>
interactions:
  - description: a request for an existing order
    providerState: an order exists
    result: PASS
  - description: a request for an unknown order
    providerState: no order exists
    result: PASS
providerTarget: Spring Boot random-port test server
testDatabase: isolated contract-test database
verificationPublished: true
~~~

The pipeline should:

1. Initialize an isolated test database.
2. Start the provider test context.
3. Resolve Pact versions to verify or generate SCC tests.
4. Prepare provider state for each interaction.
5. Send requests to the provider implementation.
6. Verify status, headers, and body.
7. Archive mismatch reports on failure.
8. Publish Pact verification results or store SCC test reports.
9. Tie results to the immutable provider version.
10. Apply an appropriate compatibility gate before deployment.

### 17.1. Do Not Treat Zero Interactions as Pass

If a Pact Broker selector returns `0` Pacts, the provider test may execute zero interactions. The pipeline must verify the resolved Pact/interaction count against policy. With SCC, also verify the generated test count is greater than `0` when the module is expected to have contracts.

### 17.2. Deployment Gate and Provider Verification Are Two Separate Steps

Provider verification answers whether the provider satisfies selected Pacts. Pact Broker's `can-i-deploy` answers whether a version is compatible with participant versions relevant to the target environment based on verification and deployment records. A passing verification job does not replace the deployment gate.

## 18. Hands-on Exercises

### Exercise A — Complete Provider State Setup

Given `OrderRepository` and the `GET` order endpoint.

Requirements:

1. Create fixture `ORD-42`, status `PAID`, `totalCents` `125000`.
2. Write state handler `an order exists`.
3. Write state handler `no order exists`.
4. Ensure handlers are repeatable and independent of previous tests.
5. Verify state callbacks finish writes/deletes before HTTP requests run.
6. Never connect to production or staging databases.

### Exercise B — Define Two Pact Interactions

Requirements:

1. Existing-order interaction with provider state, request path, and `200` response.
2. Missing-order interaction with provider state, request path, and `404` response.
3. Verify distinct `Content-Type` values between success and error responses.
4. Use type-accurate JSON body matchers.
5. Publish the Pact under an immutable consumer version.

### Exercise C — Run Provider Verification

Requirements:

1. Start the Spring Boot provider on a random port.
2. Configure the Pact verifier target.
3. Resolve Pacts from the Broker.
4. Execute both state handlers.
5. Confirm generated/replayed requests genuinely invoke controller, service, and repository.
6. Read the report and publish verification results.
7. Verify both interactions pass.

### Exercise D — Use Spring Cloud Contract

Requirements:

1. Create a Groovy contract for `ORD-42` → `200`.
2. Create a Groovy contract for `ORD-404` → `404`.
3. Configure the SCC plugin to generate provider tests.
4. Prepare base fixtures before each generated test.
5. Run tests in the chosen `MockMvc` or HTTP mode.
6. Inspect the generated test count and report.
7. Use generated WireMock stubs in consumer tests where appropriate.

### Exercise E — Intentionally Introduce Failures to Read Mismatches

Try one by one:

- Change response `totalCents` from number to string.
- Have state `no order exists` skip deleting the record.
- Change the `404` `Content-Type` to `application/json`.
- Let the not-found exception fall through to a generic handler returning `500`.
- Remove the `detail` field from the Problem response.

For each failure, record the failing interaction, expected value, actual value, and the code layer to fix. Then restore contract-compliant behavior.

## 19. Exercise Acceptance Checklist

### Contract
- [ ] Interaction exists for present data.
- [ ] Interaction exists for missing data.
- [ ] Request method/path/`Accept` are explicit.
- [ ] Success status/body schema are accurate.
- [ ] Not-found status/error schema are accurate.
- [ ] JSON types are checked, not merely string comparison.

### Provider State and Data
- [ ] Pact `given` matches provider `@State` verbatim.
- [ ] States either create required data or guarantee its absence.
- [ ] Fixtures use synthetic IDs.
- [ ] Setup is repeatable and independent.
- [ ] Transactions commit before requests if target uses an HTTP server.
- [ ] Test database is isolated.
- [ ] No production/staging data is used.
- [ ] Parallel tests do not share mutable state that can overwrite one another.

### Provider Behavior
- [ ] Requests pass through real controller/service/repository within the test boundary.
- [ ] Existing order returns `200`.
- [ ] Non-existent order returns `404`.
- [ ] `404` is not turned into `500`.
- [ ] `5xx` is not masked as `404`.
- [ ] `Content-Type` and error body are accurate.
- [ ] No stack traces or sensitive data leak.

### CI/CD
- [ ] Provider version/branch are published accurately.
- [ ] Pact selectors fetch the right consumer Pact versions.
- [ ] Verified interaction count is non-zero except when intentionally expected.
- [ ] Verification result is published or report is archived.
- [ ] SCC generated test count is confirmed if using SCC.
- [ ] Logs/reports are sufficient to diagnose mismatches.
- [ ] Deployment compatibility gate runs per policy.

## 20. Version-Specific Reference Documentation

- [Pact JVM — Provider verification](https://docs.pact.io/implementation_guides/jvm/provider)
- [Pact JVM — JUnit 5](https://docs.pact.io/implementation_guides/jvm/provider/junit5)
- [Pact — Provider states](https://docs.pact.io/getting_started/provider_states)
- [Pact Broker — Consumer version selectors](https://docs.pact.io/pact_broker/advanced_topics/consumer_version_selectors)
- [Pact Broker — Can I deploy?](https://docs.pact.io/pact_broker/can_i_deploy)
- [Spring Cloud Contract — Producer side](https://docs.spring.io/spring-cloud-contract/reference/producer.html)
- [Spring Cloud Contract — Contract DSL](https://docs.spring.io/spring-cloud-contract/reference/project-features-contract.html)
- [Spring Cloud Contract — Maven plugin](https://docs.spring.io/spring-cloud-contract/reference/project-features-maven.html)
- [Spring Framework — Problem Details](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-ann-rest-exceptions.html)
- [Testcontainers for Java](https://java.testcontainers.org/)

Pact JVM APIs, provider targets, the Spring Cloud Contract plugin, and generated test conventions depend on your pinned versions. Check your exact release and inspect provider verification logs and generated test sources before applying templates verbatim.

---

**Conclusion:** Verifying a provider with both existing and non-existent data proves two critical branches of the same API: returning the resource when found and returning a structured not-found error when absent. Contracts describe both interactions; provider states prepare fixtures; the verifier calls the real Spring application and compares the full status, headers, and body. When data is isolated, state callbacks are repeatable, and results are tied to immutable versions, a Java/Spring team can catch repository, exception-mapping, serialization, and API compatibility issues before release.
