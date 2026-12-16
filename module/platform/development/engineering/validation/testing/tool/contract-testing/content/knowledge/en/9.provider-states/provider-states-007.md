# Configuring Dependencies to Produce Error Responses Under Test

An API does not only return success responses. When data is invalid, a resource does not exist, inventory is zero, or a downstream service fails, the **provider** may have to return an error response with an HTTP status and body that the **consumer** relies upon. In Pact, verifying error responses takes more than declaring `status(409)` or `status(503)`: the real provider must be placed into the **precondition that triggers the corresponding error branch**.

This lesson belongs to the **Provider States** section of practical contract testing in Java/Spring with Pact, Pact Broker, and Spring Cloud Contract. It focuses on setting up **provider states**, fixtures, and downstream dependencies behind the provider to produce **reproducible error responses**, independent of external networks or test execution order. Pact provider verification then sends HTTP requests to the real Spring application, compares results against published consumer contracts, and records compatibility in CI/CD.

## 1. The problem: expecting an error response when the environment does not produce one

Suppose the system consists of:

- `checkout-app`: consumer calling the order creation API.
- `order-service`: provider receiving `POST /orders` and returning results.
- `inventory-service`: **downstream dependency of `order-service`**, providing stock information.
- `order-service` database: storing customer and order records.

Illustrative business flow:

```mermaid
flowchart TD
    A[checkout-app] -->|POST /orders| B[order-service]
    B --> C[(Order database)]
    B -->|GET /inventory/SKU-01| D[inventory-service]
    D -->|Stock level or error| B
    B -->|201, 409 or 503 depending on scenario| A
```

Request sent by the consumer:

```http
POST /orders HTTP/1.1
Content-Type: application/json

{
  "customerId": "C-101",
  "sku": "SKU-01",
  "quantity": 2
}
```

The team has agreed on two error scenarios for the **illustrative API**:

| Precondition | Dependency behavior | `order-service` response | Meaning for `checkout-app` |
|---|---|---|---|
| Valid customer; `SKU-01` has 0 units | Inventory returns available quantity 0 | `409 Conflict`, `{"code":"OUT_OF_STOCK"}` | Inform user out of stock, do not proceed with order |
| Valid customer; inventory unavailable | Inventory returns `503` error | `503 Service Unavailable`, `{"code":"INVENTORY_UNAVAILABLE"}` | Let user retry later or apply retry policy |

These status codes and error codes are **assumed design examples agreed between consumer and provider**, not mandatory Pact rules. Another project might pick `422`, `424`, or a different error mapping; contract tests must protect that project's exact agreement.

If provider verification runs while real `inventory-service` happens to hold 50 units, the provider will return `201` instead of `409`. That may be a **precondition setup failure**, not a contract-breaking API change. Therefore, both database data **and dependency responses** must be controlled before sending the verification request.

## 2. Three boundaries to distinguish

To build meaningful error-response tests, clarify what is simulated:

| Boundary | Components | Where is it simulated? |
|---|---|---|
| Consumer → provider | `checkout-app` calling `order-service` | **Consumer test:** Pact mock server plays the provider |
| Provider under verification | Controller, service, exception handler, and HTTP stack of `order-service` | **Provider verification:** must run real implementation, never mocked wholesale |
| Provider → downstream dependency | `order-service` calling `inventory-service`, payment gateway, or other services | **Provider verification:** WireMock/stubs/test doubles can control dependency behavior |

**Core point:** When verifying `order-service`'s Pact, do not use WireMock to return a canned `409` directly on `POST /orders` in place of `order-service`. Doing so merely tests a hand-written stub, not whether **the real provider** handles dependency failures and translates them into the promised response. WireMock belongs on **`order-service`'s outbound call to `inventory-service`**; meanwhile, the Pact verifier still hits `order-service`'s **real Spring HTTP server**.

Nor does the consumer Pact mock server configure inventory, databases, or internal provider conditions. Provider state handlers are responsible for setting those up when **provider verification** runs.

## 3. An error response is an independent Pact interaction

In the Pact Java DSL, the consumer describes error scenarios using `given(...)`, request, and expected response. Example out-of-stock interaction:

```java
import au.com.dius.pact.consumer.dsl.PactDslJsonBody;
import au.com.dius.pact.consumer.dsl.PactDslWithProvider;
import au.com.dius.pact.core.model.RequestResponsePact;
import au.com.dius.pact.core.model.annotations.Pact;

@Pact(consumer = "checkout-app", provider = "order-service")
RequestResponsePact outOfStockPact(PactDslWithProvider pact) {
    return pact
        .given("customer C-101 exists and SKU-01 has no stock")
        .uponReceiving("reject an order when inventory is empty")
            .method("POST")
            .path("/orders")
            .headers("Content-Type", "application/json")
            .body("""
                {"customerId":"C-101","sku":"SKU-01","quantity":2}
                """)
        .willRespondWith()
            .status(409)
            .headers("Content-Type", "application/json")
            .body(new PactDslJsonBody()
                .stringValue("code", "OUT_OF_STOCK"))
        .toPact();
}
```

In this interaction:

1. `given(...)` sets the **precondition name** for the provider side. It neither runs SQL nor configures inventory in the consumer test.
2. `uponReceiving(...)` describes the behavior under verification.
3. `method`, `path`, `headers`, and `body` describe the request the consumer client must send.
4. `status(409)` and `stringValue("code", "OUT_OF_STOCK")` are commitments the consumer relies on to take the out-of-stock branch.
5. `toPact()` completes the interaction definition for Pact JVM to use in tests.

An error response is not a "secondary assertion" tucked inside a happy-path order creation scenario. It needs its own interaction with **its own provider state**, runnable independently of `201` interactions.

### Unavailable dependency error scenario

Example of a second interaction with the same request but different provider state and expected response:

```java
@Pact(consumer = "checkout-app", provider = "order-service")
RequestResponsePact inventoryUnavailablePact(PactDslWithProvider pact) {
    return pact
        .given("customer C-101 exists and inventory service is unavailable")
        .uponReceiving("fail gracefully when inventory cannot be reached")
            .method("POST")
            .path("/orders")
            .headers("Content-Type", "application/json")
            .body("""
                {"customerId":"C-101","sku":"SKU-01","quantity":2}
                """)
        .willRespondWith()
            .status(503)
            .headers("Content-Type", "application/json")
            .body(new PactDslJsonBody()
                .stringValue("code", "INVENTORY_UNAVAILABLE"))
        .toPact();
}
```

**Why two provider states?** Out-of-stock is a business error with deterministic stock info; dependency unavailability is an infrastructure or communication failure leading to a different messaging/retry policy. Do not collapse both errors into an overly broad matcher like "any 4xx/5xx status" if the client handles them differently.

## 4. Consumer tests must exercise the real client and real error handling

Declaring `@Pact` only defines the interaction. The consumer test must also instantiate `checkout-app`'s **production HTTP client** pointed at the Pact mock server's base URL, invoke the real method, and verify how the client handles the error response.

An illustrative JUnit 5 test:

```java
@Test
@PactTestFor(pactMethod = "outOfStockPact")
void checkoutHandlesOutOfStock(MockServer mockServer) {
    OrderClient client = new OrderClient(
        RestClient.builder().baseUrl(mockServer.getUrl()).build());

    OutOfStockException error = assertThrows(
        OutOfStockException.class,
        () -> client.createOrder("C-101", "SKU-01", 2));

    assertEquals("OUT_OF_STOCK", error.code());
}
```

The example **assumes** `OrderClient.createOrder` is the production adapter and converts a `409` response with code `OUT_OF_STOCK` into `OutOfStockException`. If the real app uses a different return type, assertions must reflect the **real client API**, without creating fake classes just to pass the test. The test class requires `PactConsumerTestExt`, `@Pact` with the referenced method, imports, JUnit Jupiter, and appropriate Spring/JSON configuration.

For the `503` response, a corresponding consumer test must invoke that same client and verify handling of `INVENTORY_UNAVAILABLE`. If production code merely throws a raw HTTP exception, the test should reflect real behavior or clarify handling requirements before locking the contract.

**Do not replace it with a hand-crafted HTTP POST inside the test** or mock `OrderClient` to throw the exception directly: that may feed the Pact mock server a valid request while failing to test serialization, request headers, response mapping, and real consumer branching logic.

## 5. Provider states must configure both data and dependencies

A provider state is an **interaction's named precondition**, and `@State` on the provider is the corresponding setup callback. Here, inserting customer `C-101` alone is insufficient: `inventory-service` must also be controlled to return stock levels or report unavailability deterministically.

```text
Provider state: customer C-101 exists and SKU-01 has no stock
  1. Reset order data in the test database.
  2. Create valid customer C-101.
  3. Configure inventory stub for SKU-01: availableQuantity = 0.
  4. Only then does the verifier send POST /orders.

Provider state: customer C-101 exists and inventory service is unavailable
  1. Reset data and create valid C-101.
  2. Configure inventory stub for SKU-01: HTTP 503.
  3. Verifier sends the same POST /orders and checks standardized error.
```

Never hope another test previously called an API that drained stock to 0. Each state must independently steer the system into the target branch. Data from the out-of-stock state must not leak silently into the service-unavailable state.

### Choosing appropriate test doubles

| Dependency | Reasonable setup in provider verification | What to control |
|---|---|---|
| Order database | Repository/fixture, schema, or Testcontainers | Customers, orders, transactions, and cleanup |
| REST `inventory-service` | WireMock or HTTP stub server | Status, body, headers, path, timeouts if needed |
| Payment gateway | Sandbox or controlled stub | Declined transaction, expiry, timeout; never charge real money |
| Message broker | Test broker or isolated adapter per scope | Events/acks and failure behavior if affecting response |
| Cache | Test cache or state reset | Avoid stale entries sending provider into wrong branch |
| Clock/ID generator | Controlled clock/fixture or matchers | Avoid unnecessary dependency on timestamps and random IDs |

No single stub style is mandatory for every project. However, **provider output** (the HTTP response back to the consumer) must come from real application code; only **downstream dependencies** are controlled to simulate the target scenario.

## 6. WireMock example for `inventory-service`

WireMock is one option to simulate **downstream HTTP**. Suppose `order-service` calls:

```http
GET /inventory/SKU-01 HTTP/1.1
Accept: application/json
```

When stock is zero, the inventory stub returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "SKU-01",
  "availableQuantity": 0
}
```

When inventory is unavailable, the stub returns:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json

{
  "code": "INVENTORY_DOWN"
}
```

**Note the two error layers:** response `503 INVENTORY_DOWN` comes from the **inventory dependency**; response `503 INVENTORY_UNAVAILABLE` verified by Pact comes from **`order-service`**. Downstream error codes and public API error codes do not have to match. The provider must handle/normalize dependency errors according to its designed policy.

Illustrative Java WireMock stub code:

```java
// INVENTORY is a WireMockServer used solely in the test environment.

void inventoryHasNoStock(WireMockServer inventory) {
    inventory.resetAll();
    inventory.stubFor(
        get(urlEqualTo("/inventory/SKU-01"))
            .willReturn(aResponse()
                .withStatus(200)
                .withHeader("Content-Type", "application/json")
                .withBody("""
                    {"sku":"SKU-01","availableQuantity":0}
                    """)));
}

void inventoryIsUnavailable(WireMockServer inventory) {
    inventory.resetAll();
    inventory.stubFor(
        get(urlEqualTo("/inventory/SKU-01"))
            .willReturn(aResponse()
                .withStatus(503)
                .withHeader("Content-Type", "application/json")
                .withBody("""
                    {"code":"INVENTORY_DOWN"}
                    """)));
}
```

`get`, `urlEqualTo`, and `aResponse` come from the WireMock Java DSL. These are **illustrative helpers** requiring corresponding static imports, compatible WireMock dependencies, server lifecycle management, and application client configuration. `resetAll()` prevents stubs from an earlier scenario from affecting the next **when tests run sequentially**; for parallel runs, isolate server instances/namespaces to avoid wiping another worker's stubs.

If `order-service` actually calls `/api/v1/inventory/SKU-01` or adds query parameters, WireMock must be configured to match that real request. An unmatched stub normally causes WireMock to return a default `404`, triggering an unintended failure mode. Never look solely at the provider's status code and assume you triggered the right dependency failure.

## 7. Wiring WireMock with Spring Boot and Pact provider JUnit 5

The template below illustrates a provider verification class starting **real `order-service`** on a random port, using a dedicated WireMock server for **`inventory-service`**, and configuring the inventory HTTP client URL before Spring creates beans.

```java
import au.com.dius.pact.provider.junit5.HttpTestTarget;
import au.com.dius.pact.provider.junit5.PactVerificationContext;
import au.com.dius.pact.provider.junit5.PactVerificationInvocationContextProvider;
import au.com.dius.pact.provider.junitsupport.Provider;
import au.com.dius.pact.provider.junitsupport.State;
import au.com.dius.pact.provider.junitsupport.loader.PactFolder;
import com.github.tomakehurst.wiremock.WireMockServer;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.TestTemplate;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.wireMockConfig;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@Provider("order-service")
@PactFolder("src/test/resources/pacts")
class OrderProviderErrorPactTest {

    private static final WireMockServer INVENTORY =
        new WireMockServer(wireMockConfig().dynamicPort());

    static {
        INVENTORY.start();
    }

    @DynamicPropertySource
    static void inventoryEndpoint(DynamicPropertyRegistry registry) {
        registry.add("inventory.base-url", INVENTORY::baseUrl);
    }

    @LocalServerPort
    int providerPort;

    @Autowired
    OrderContractFixture fixture;

    @BeforeEach
    void configureTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", providerPort));
    }

    @State("customer C-101 exists and SKU-01 has no stock")
    void outOfStock() {
        fixture.resetOrders();
        fixture.insertActiveCustomer("C-101");

        INVENTORY.resetAll();
        INVENTORY.stubFor(get(urlEqualTo("/inventory/SKU-01"))
            .willReturn(aResponse()
                .withStatus(200)
                .withHeader("Content-Type", "application/json")
                .withBody("""
                    {"sku":"SKU-01","availableQuantity":0}
                    """)));
    }

    @State("customer C-101 exists and inventory service is unavailable")
    void inventoryUnavailable() {
        fixture.resetOrders();
        fixture.insertActiveCustomer("C-101");

        INVENTORY.resetAll();
        INVENTORY.stubFor(get(urlEqualTo("/inventory/SKU-01"))
            .willReturn(aResponse()
                .withStatus(503)
                .withHeader("Content-Type", "application/json")
                .withBody("""
                    {"code":"INVENTORY_DOWN"}
                    """)));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @AfterAll
    static void stopInventory() {
        INVENTORY.stop();
    }
}
```

This is a **lesson skeleton**, not yet a complete project test class: it needs Pact provider JUnit 5, WireMock, Spring Boot Test dependencies, `OrderContractFixture`, Pact source configuration, and the real `order-service` app. Imports, APIs, and lifecycle management may vary across library versions. Using `RestClient`, `WebClient`, or Feign for the inventory client all work, provided **the real client's base URL in the Spring app** reads `inventory.base-url`. That property name is an **example convention**, having no effect if your app uses another name.

**Do not confuse the two HTTP ports:**

- `HttpTestTarget("localhost", providerPort)` is where the Pact verifier calls **real `order-service`**.
- `INVENTORY.baseUrl()` is where **`order-service`** calls the inventory HTTP stub.

`@DynamicPropertySource` injects the WireMock URL into the test Spring context. Starting WireMock before the app needs the property prevents accidentally calling real inventory. Never hardcode staging/production URLs in fixtures; doing so destabilizes tests and risks unwanted side effects.

In practice, if tests run concurrently, a shared static `INVENTORY` can race between `resetAll` and `stubFor`. Restrict the suite to sequential execution or isolate stub servers per test class/worker; do not treat this static example as parallel-safe out of the box.

### The provider must handle downstream errors itself

For the `409` case to mean anything, `order-service` must read zero available quantity, reject the order, and return the public API error code. For the `503` case to mean anything, it must catch the connection or status error from inventory and map it to `INVENTORY_UNAVAILABLE`. Example Spring exception mapping:

```java
record ApiError(String code) {}

@RestControllerAdvice
class OrderErrorHandler {

    @ExceptionHandler(OutOfStockException.class)
    ResponseEntity<ApiError> outOfStock(OutOfStockException error) {
        return ResponseEntity.status(HttpStatus.CONFLICT)
            .body(new ApiError("OUT_OF_STOCK"));
    }

    @ExceptionHandler(InventoryUnavailableException.class)
    ResponseEntity<ApiError> inventoryUnavailable(
            InventoryUnavailableException error) {
        return ResponseEntity.status(HttpStatus.SERVICE_UNAVAILABLE)
            .body(new ApiError("INVENTORY_UNAVAILABLE"));
    }
}
```

This snippet illustrates **public API error mapping**; define exceptions, inventory client flows, and real controller configuration accordingly. **Never throw a fake exception directly inside `@State`** so Pact sees the response: the handler only prepares dependencies, while provider code must travel through the error branch itself to produce the response. Only then is compatibility verified.

## 8. When dependency errors are timeouts, dropped connections, or malformed data

Beyond HTTP `503`, providers can face timeouts, connection resets, downstream `500`s, or invalid JSON responses. These cases may merit separate states **if the consumer genuinely observes distinct behavior**.

| Configured downstream failure | Example agreed provider response | How to set up in test |
|---|---|---|
| Inventory returns 0 stock | `409 OUT_OF_STOCK` | Stub HTTP `200` with `availableQuantity = 0` |
| Inventory returns `503` | `503 INVENTORY_UNAVAILABLE` | Stub HTTP `503` with expected body |
| Inventory times out | `503` or `504` per API design | Stub delay exceeding client timeout, with explicit test limits |
| Inventory returns JSON missing required data | Standardized error code or internal alert per design | Stub JSON missing field, verify handling branch |
| Payment gateway declines payment | `402` or other agreed error code | Stub decline outcome, never execute real transaction |
| Customer missing in database | `404 CUSTOMER_NOT_FOUND` | Fixture ensures customer absent; inventory stub may not be needed |

**Do not default every downstream error to HTTP `500`.** Pick responses based on the agreed API contract: business error codes, transient failures, retryability, idempotency, and payloads the consumer needs to read. If the consumer does not distinguish timeouts from inventory `503`, separate Pact interactions for each infrastructure cause may be unnecessary; those variants should still be tested in provider/component tests to protect resilience.

To simulate timeouts, avoid sleeping inside `@State` callbacks: sleeping during setup does not make the production HTTP client experience a timeout. Simulate **slow dependencies or network faults** on the real outbound path, configure short deterministic timeouts, and bound test execution time. If CI load makes timing tests flaky, prefer a deterministic error state like HTTP `503` for contract verification and leave detailed timeout checks to dedicated resilience tests.

## 9. Managing states independently without leaking across interactions

When the provider verifier runs multiple interactions, **never rely on ordering** or leftover data:

1. **Each `@State` sets up its own preconditions:** valid customer, needed order data, and matching downstream stubs.
2. **Reset within the right scope:** reset mappings/requests on the test's WireMock instance; delete or roll back test DB data deterministically.
3. **Never use production databases or shared staging:** test data must be isolated, reproducible, and free of secrets.
4. **Ensure data is visible to the HTTP server:** if setup runs in a different transaction than the server, commit/cleanup must be consistent; `@Transactional` on the test does not automatically roll back requests handled on a real port.
5. **Avoid out-of-scope side effects:** `order-service` might emit messages/events or call payment even on inventory errors if the flow has a bug. Configure remaining dependencies for the test environment or verify no unintended side effects occur when relevant.
6. **Ensure repeatability:** the out-of-stock state must produce `409` on every run, not just when the environment happens to have 0 stock.
7. **Account for parallel runs:** use per-test databases/schemas/stub instances or serialize verifiers sharing resources.

A good state does not name technical steps like `run resetAll then stubFor`; it describes **the business condition**. Fixture details belong to the provider and can evolve without forcing consumer contract changes.

### Never accidentally mock the service under verification

Writing:

```java
@MockBean
OrderService orderService;

// Force controller to return a canned 409 from a service-layer mock.
```

reduces Pact verification to checking a thin controller slice while bypassing real `OrderService` logic. Unit-style controller tests may mock like that, but **do not use it to replace provider contract tests that must verify real error-handling flows**. Here, mocking/stubbing `inventory-service` is appropriate; mocking `OrderService` to return `409` removes the very behavior you intend to protect.

## 10. How failures manifest when state handlers or stubs mismatch

| Symptom | Common cause | First investigation step |
|---|---|---|
| Pact expects `409` yet gets `201` | Inventory stub unused; provider calls real inventory or stock still positive | Check inventory client URL and WireMock request log |
| Pact expects `503` yet gets `500` | Provider fails to map inventory error to public error code | Inspect HTTP client exception and `@RestControllerAdvice` |
| Pact gets `404` from `order-service` | Missing customer fixture; wrong request/route; inventory 404 mismapped | Check provider state, database, and actual request |
| WireMock sees no request | Provider uses wrong base URL, cache hit, or skips stock check | Check DI property, inventory client, data state |
| WireMock returns unexpected `404` | URL, path, query, or HTTP method does not match stub mapping | Compare request log with `urlEqualTo` |
| Test passes only after another interaction | Order-dependent fixture/state | Set up full state per interaction |
| Intermittent failures in parallel runs | Shared WireMock, database, or `resetAll` across workers | Isolate resources or serialize execution |
| Consumer mock test green, provider verification fails | Consumer test only simulates provider; provider state or code fails | Inspect state and HTTP response of real provider |
| Provider test executes zero interactions | Wrong Pact source, `@Provider`, JUnit test template, or selector | Verify executed interaction count and test discovery |

**Classify the root cause before editing the contract:** failures may stem from a request differing from DSL, misconfigured state, mismatched dependency stub, or real provider code violating its commitment. Never loosen matchers or change expected status codes merely to paper over a broken fixture.

## 11. Organizing test suites for multiple error responses

You do not need a Pact interaction for every infrastructure variant. Group by **what the consumer actually distinguishes**:

| Consumer behavior group | Typical Pact interaction | Supplementary provider tests |
|---|---|---|
| Confirm order creation | `201 Created` | Business calculations, DB writes, transactions |
| Notify out of stock | `409 OUT_OF_STOCK` | Various stock levels, concurrent updates |
| Notify customer missing | `404 CUSTOMER_NOT_FOUND` | Read permissions, data checks |
| Notify temporary service outage | `503 INVENTORY_UNAVAILABLE` | Timeouts, retries, circuit breakers, malformed downstream responses |
| Handle validation errors | `400` or `422` per agreement | Validators across all fields and boundary values |

Contract tests check **the communication surface** with consumers: status, headers, schema, and key values. Component/integration tests probe deeper into how the provider reaches those branches, database side effects, retries/circuit breakers, and idempotency. Do not stuff every resilience detail into Pact if the consumer only needs one stable error response.

A maintainable organization:

- `OrderContractFixture`: database setup/cleanup for customers and orders.
- `InventoryStubFixture`: returns scenario-based inventory responses, manages WireMock resets and mappings.
- `@State` methods: combine fixtures appropriately to put the provider into the business state.
- `OrderProviderErrorPactTest`: configures HTTP target and executes verification.

This is a **suggested separation of concerns**, not a requirement to add extra files in every project. What matters is keeping state handlers short, readable, and transparent about which environment pieces are controlled.

## 12. Combining Pact Broker, CI/CD, and contract versioning

Deployment sequence in a multi-service environment:

```text
Consumer CI
  -> runs checkout-app's real client against Pact mock server
  -> generates Pact with 409 and 503 interactions and provider states
  -> publishes Pact tagged with consumer version

Provider CI
  -> downloads relevant Pacts from local directory or Pact Broker
  -> starts real Spring order-service with test DB and inventory stub
  -> Pact invokes matching @State per interaction
  -> verifier sends POST /orders and checks status/body
  -> publishes verification result tagged with provider version

Deployment gate
  -> evaluates deployability of verified consumer/provider versions
```

Pact Broker stores versioned verification results and feeds `can-i-deploy` when environments/branches are configured properly. **The Broker does not set up inventory**, nor does it decide whether a `503` response makes business sense; that belongs to provider states and agreed contracts.

An easy breaking change to miss: `order-service` upgrades its HTTP client and starts returning raw `500` when inventory returns `503`, while `checkout-app` still expects `503 INVENTORY_UNAVAILABLE` to render a retryable error. If the provider state properly simulates inventory `503`, Pact verification catches the regression. If tests rely on a healthy real inventory instance, the error interaction goes untested and the bug ships to production.

**Relationship to Spring Cloud Contract:** SCC typically generates provider tests and stubs from a contract DSL. Database/downstream setup for error scenarios lives in a base test or project-supplied fixture instead of Pact's `@State`. The principle remains identical: **the real provider must be placed into preconditions that trigger the error response**, the consumer must test its real client against stubs/mocks, and artifacts/results must carry accurate versions. Never equate Spring Cloud Contract syntax with Pact's `@State` annotation.

## 13. Checklist before verifying error scenarios

- [ ] Identified the exact error responses **the consumer actually needs**, including HTTP status, headers, and body error codes.
- [ ] `given(...)` and `@State(...)` names match, with each error scenario having its own precondition.
- [ ] Provider verification hits the **real Spring HTTP server**, not a WireMock stub faking the provider endpoint.
- [ ] Test database holds the right customer/records, committed and readable by HTTP requests.
- [ ] HTTP dependencies target the right stub server; URL/path/query and status/body are configured accurately.
- [ ] Out-of-stock state returns **zero available stock**, not confused with dependency unavailability.
- [ ] Inventory-error state returns a **downstream error**, letting the real provider translate it into the committed public API response.
- [ ] Consumer tests invoke **the real production client** and assert error handling, not raw statuses from ad-hoc requests.
- [ ] Interactions are independent, fixtures are repeatable, and parallel runs do not leak state.
- [ ] Matchers are not loosened and statuses are not altered to hide setup bugs; distinguish fixture, dependency-wiring, and implementation failures.
- [ ] All real secrets and endpoints are isolated from test environments; never hit production payment/inventory services.
- [ ] Provider verification truly executes selected interactions and tags results with the right provider version in Pact Broker/CI.

**Remember:** contract testing error responses is not "forcing the provider to return an error at any cost". It is **establishing the exact preconditions** that cause **real provider code** to take its error branch while keeping downstream dependencies under control. Provider states, fixtures, and downstream stubs must work together to reproduce errors deterministically; only then can Pact verify that the Java/Spring provider's error responses remain compatible with what the consumer committed to handle.