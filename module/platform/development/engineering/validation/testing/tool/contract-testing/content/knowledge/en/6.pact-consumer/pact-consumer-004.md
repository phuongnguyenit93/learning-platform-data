# Describing HTTP Interactions with the Java DSL

In **Pact consumer-driven contract testing**, the consumer expresses the requests it actually sends and the responses it needs to receive as a set of **interactions**. For Java/Spring applications, the **Pact JVM Java DSL** can be used to describe those HTTP interactions directly in test code. When the consumer test runs against the Pact mock server, the library checks how the consumer makes HTTP calls and generates a contract (*Pact file*) for the provider to verify later.

This lesson belongs to the **Pact consumer** section of contract testing practice in Java/Spring. The focus is on writing and understanding every line of the Java DSL, from provider states, method/path/query/header/body to status, matchers, and error responses; while also connecting consumer tests to Pact Broker, provider verification, and CI/CD. Examples use Pact JVM in the style of `RequestResponsePact` and `PactDslWithProvider`. APIs and artifact names can vary across version lines, so projects must consult the documentation of the **actual Pact JVM version in use**.

## 1. What Does an HTTP Interaction in Pact Consist Of?

Consider consumer `checkout-app` calling provider `order-service` to create an order. A typical interaction can be read as:

```text
GIVEN  Customer C-101 is valid; product SKU-01 is in stock
WHEN   Consumer sends POST /orders with order JSON
THEN   Provider returns 201 and JSON with orderId, status=CREATED
```

In Pact Java DSL, the semantics map to:

| Component | Common DSL | Role |
|---|---|---|
| Consumer/provider identity | `@Pact(consumer = ..., provider = ...)` | Binds the interaction to both sides of the contract |
| Provider state | `given("...")` | Name of the data precondition needed when the provider is verified |
| Interaction description | `uponReceiving("...")` | Behavior name for easier report reading |
| Request | `method`, `path`, `query`, `headers`, `body` | What the consumer must send to the mock server |
| Response | `willRespondWith()`, `status`, `headers`, `body` | What the consumer expects from the provider |
| Matcher | `stringType`, `integerType`, `stringValue`, ... | Distinguishes data types, fixed values, or valid patterns |
| Finish definition | `toPact()` | Terminates the builder and produces the Pact model |

**Important:** a `@Pact` definition method is **not yet a complete consumer test**. To test the consumer, the test must instantiate the **application's real HTTP client code**, point it to the Pact mock server, invoke a business behavior, and assert the result. Merely constructing Pact JSON without calling the client will fail to detect serialization, header, or path bugs in the consumer.

## 2. Defining the HTTP Contract Before Writing Java

Suppose the illustrative API of `order-service` accepts:

```http
POST /orders HTTP/1.1
Content-Type: application/json

{
  "customerId": "C-101",
  "sku": "SKU-01",
  "quantity": 2
}
```

When the customer is valid and stock is sufficient, the provider commits to returning:

```http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "orderId": "O-9001",
  "status": "CREATED"
}
```

In this example, the consumer needs to know: `201` means success, `orderId` is a string used to navigate to the confirmation page, and `status` must equal `CREATED` to update the UI. `orderId` may vary across requests; do not force every provider run to always return `O-9001`.

The contract scope is chosen based on **what the consumer actually depends on**. If the provider also returns `createdAt`, `internalTraceId`, or other metadata that checkout does not use, there is no need to constrain those fields just to copy the entire current response. Conversely, if the consumer specifically processes the `Location` header or error codes, those must be reflected in appropriate interactions.

### Distinguishing example data from rules that must hold

| Data in interaction | Appropriate expression | Reason |
|---|---|---|
| Request `customerId = C-101` | Fixed value if provider state is prepared for `C-101` | Request must match test data |
| Request `quantity = 2` | Fixed value for the scenario of buying two items | Avoids sending a different quantity and verifying the wrong scenario |
| Response `status = CREATED` | Exact value matcher | Consumer often branches on status |
| Response `orderId = O-9001` | String type matcher or ID pattern per need | Identifier can vary |
| HTTP status `201` | Exact value | Changing status can break consumer logic |

## 3. Declaring Dependencies and Test Environment

With Pact JVM JUnit 5, a Maven project can declare the consumer test module:

```xml
<dependency>
    <groupId>au.com.dius.pact.consumer</groupId>
    <artifactId>junit5</artifactId>
    <version>${pact.version}</version>
    <scope>test</scope>
</dependency>
```

The `pact.version` value must be managed and chosen according to the project's JDK/JUnit. If tests use Spring `RestClient` as in the examples below, a Spring Framework version supporting `RestClient` (Spring Framework 6.1 or later) and the necessary JSON components are required; older Boot projects may use another real HTTP client. `spring-boot-starter-test` typically provides JUnit Jupiter in matching Spring Boot lines. Ensure Maven Surefire or the Gradle test task actually runs on **JUnit Platform**, avoiding cases where tests compile but are never discovered.

With Gradle Kotlin DSL, the dependency section for the same idea is:

```kotlin
dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("au.com.dius.pact.consumer:junit5:PACT_VERSION")
}

tasks.test {
    useJUnitPlatform()
}
```

`PACT_VERSION` is a placeholder for the version, not a downloadable artifact version. If the project already manages Pact via a version catalog or corresponding BOM, use that management mechanism to avoid mixing Pact JVM versions in the same test runtime.

## 4. Writing an HTTP Interaction Using Pact Java DSL

The following example defines a Pact for the order creation scenario:

```java
import au.com.dius.pact.consumer.dsl.PactDslJsonBody;
import au.com.dius.pact.consumer.dsl.PactDslWithProvider;
import au.com.dius.pact.core.model.RequestResponsePact;
import au.com.dius.pact.core.model.annotations.Pact;

@Pact(consumer = "checkout-app", provider = "order-service")
RequestResponsePact createOrderContract(PactDslWithProvider builder) {
    String requestJson = """
        {
          "customerId": "C-101",
          "sku": "SKU-01",
          "quantity": 2
        }
        """;

    return builder
        .given("customer C-101 exists and SKU-01 has stock")
        .uponReceiving("create order for active customer")
            .method("POST")
            .path("/orders")
            .headers("Content-Type", "application/json")
            .body(requestJson)
        .willRespondWith()
            .status(201)
            .headers("Content-Type", "application/json")
            .body(new PactDslJsonBody()
                .stringType("orderId", "O-9001")
                .stringValue("status", "CREATED"))
        .toPact();
}
```

This is a **contract definition method**, which must be placed in a consumer test class using the Pact JUnit 5 extension. Understand each part:

1. **`@Pact`:** specifies the consumer and provider names that the contract links together. Identifiers must be consistent with the names used when publishing the Pact and verifying on the provider side.
2. **`given(...)`:** records the provider state. When the *consumer test* runs, the Pact mock server does not initialize real customers or stock. When *provider verification* runs, the provider must prepare this exact state itself.
3. **`uponReceiving(...)`:** sets the scenario description. Use a name that clearly states the behavior; avoid `test1` or `caseA`.
4. **`method` and `path`:** specify the HTTP method and path. `/orders` differs from `/orders/`; if the client unintentionally adds a base path or switches to `PUT`, the Pact mock server may report a request mismatch.
5. **`headers`:** describes headers that the consumer sends or expects to receive. `Content-Type` is meaningful for JSON bodies, but avoid asserting unrelated headers such as framework-generated request IDs.
6. **`body(requestJson)`:** describes the request JSON for the scenario. For requests with varying data, DSL matchers can be used instead of fixing all values.
7. **`willRespondWith` and `status(201)`:** switches to response expectations. The status must match the behavior the consumer handles.
8. **`PactDslJsonBody`:** defines JSON structure and matching rules rather than comparing response strings inflexibly.
9. **`toPact()`:** finalizes the interaction for use by the test extension.

### Matchers in the response: data type and exact value

In the snippet:

```java
.body(new PactDslJsonBody()
    .stringType("orderId", "O-9001")
    .stringValue("status", "CREATED"))
```

`stringType("orderId", "O-9001")` supplies an example value for the mock server, while during provider verification it requires `orderId` to be a **string**, without forcing it to equal `O-9001`. `stringValue("status", "CREATED")` expresses a **fixed value** that the consumer depends on. If the consumer truly requires an ID following a specific pattern, an appropriate regex matcher can be used; do not just use `stringType` and implicitly assume Pact verified the ID format.

Matcher families such as `integerType`, `decimalType`, `stringMatcher`, and list/object matchers help specify structures more flexibly. Choose matchers based on *domain meaning*: “any string” is a weaker condition than “string belonging to a supported enum list”; an overly broad match can cause Pact to miss changes the consumer cannot handle.

## 5. Using the Pact Mock Server to Test the Real Client

The goal of the consumer test is to prove `checkout-app` produces requests conforming to the DSL and handles the promised responses. The following example combines the contract in section 4 with a simple Spring client. Assume Java 17+ and Spring `RestClient`:

```java
// Appropriate Pact/JUnit/Spring imports must be present in the test class.
@ExtendWith(PactConsumerTestExt.class)
class CheckoutOrderContractTest {

    @Pact(consumer = "checkout-app", provider = "order-service")
    RequestResponsePact createOrderContract(PactDslWithProvider builder) {
        return builder
            .given("customer C-101 exists and SKU-01 has stock")
            .uponReceiving("create order for active customer")
                .method("POST")
                .path("/orders")
                .headers("Content-Type", "application/json")
                .body("""
                    {"customerId":"C-101","sku":"SKU-01","quantity":2}
                    """)
            .willRespondWith()
                .status(201)
                .headers("Content-Type", "application/json")
                .body(new PactDslJsonBody()
                    .stringType("orderId", "O-9001")
                    .stringValue("status", "CREATED"))
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "createOrderContract")
    void consumerCreatesOrder(MockServer mockServer) {
        OrderClient client = new OrderClient(
            RestClient.builder().baseUrl(mockServer.getUrl()).build());

        OrderResponse response = client.createOrder(
            new OrderRequest("C-101", "SKU-01", 2));

        assertNotNull(response.orderId());
        assertEquals("CREATED", response.status());
    }
}

record OrderRequest(String customerId, String sku, int quantity) {}
record OrderResponse(String orderId, String status) {}

final class OrderClient {
    private final RestClient http;

    OrderClient(RestClient http) {
        this.http = http;
    }

    OrderResponse createOrder(OrderRequest request) {
        return http.post()
            .uri("/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .body(request)
            .retrieve()
            .body(OrderResponse.class);
    }
}
```

The snippet above illustrates the **test and client structure**; missing imports (`PactConsumerTestExt`, `PactTestFor`, `MockServer`, Jupiter assertions, `RestClient`, `MediaType`, etc.), dependencies, and project JSON configuration must be added. The two ways of writing the definition in section 4 and section 5 are **the same interaction presented at two levels of detail**, not two interactions required in the same class.

Execution sequence when running the test:

```mermaid
flowchart TD
    A[JUnit Jupiter runs consumer test] --> B[Pact extension starts mock server]
    B --> C[OrderClient sends HTTP to mock server]
    C --> D{Does request match Pact?}
    D -->|Yes| E[Mock server returns sample response]
    D -->|No| F[Test fails due to contract request mismatch]
    E --> G[Consumer decodes and asserts result]
    G --> H[Create or update Pact file per configuration]
```

`mockServer.getUrl()` provides the current mock server address; do not hardcode `localhost:8080` or a fixed port because it may collide with other applications in CI. The `assertNotNull` and `assertEquals` checks verify **client response handling**; in addition, the Pact mock server verifies the request sent by the client against the declared interaction. If the client fails to send the right body, method, path, or required headers, the test should fail.

In large applications, use the **consumer's real HTTP adapter** rather than a small client created only for testing, with the base URL configurable via dependency injection. The goal is to catch changes in consumer code; testing a dummy client rewritten just to match the Pact provides no useful evidence.

### Why doesn't `given` create data on the consumer side?

The Pact mock server returns the declared response rather than running `order-service`'s database or business logic. `given("customer C-101 exists and SKU-01 has stock")` only **names a condition for the provider to prepare later**. The consumer test does not need to boot the real provider. When provider verification runs, the provider must have a handler or fixture that puts the system into that exact state before the corresponding request.

## 6. Describing Query Parameters, Paths, and Headers

Not every interaction is a JSON POST. For an order-reading API:

```http
GET /orders/O-9001?includeHistory=true HTTP/1.1
Accept: application/json
```

An illustrative interaction could use:

```java
@Pact(consumer = "checkout-app", provider = "order-service")
RequestResponsePact readOrderWithHistory(PactDslWithProvider builder) {
    return builder
        .given("order O-9001 exists with history")
        .uponReceiving("read order including history")
            .method("GET")
            .path("/orders/O-9001")
            .query("includeHistory=true")
            .headers("Accept", "application/json")
        .willRespondWith()
            .status(200)
            .headers("Content-Type", "application/json")
            .body(new PactDslJsonBody()
                .stringValue("orderId", "O-9001")
                .stringValue("status", "CREATED"))
        .toPact();
}
```

The snippet intentionally includes only the response fields the consumer uses; in practice, if order history is data the consumer needs to read, **you must add matchers for that history structure itself**. Declaring `includeHistory=true` in the request without checking the history data will not sufficiently protect that behavior.

A few notes:

- **Path and query are two distinct parts:** `.path("/orders/O-9001")` does not include `?includeHistory=true`. Separate the query using the appropriate DSL method.
- **Query parameter order usually carries no business meaning**, though encoding, repeated values, and presence/absence can matter. Do not rely on incidental string ordering when the consumer sends multiple parameters.
- **Headers may be auto-generated by the HTTP library:** assert the headers the consumer actually needs to control, such as `Accept`, `Content-Type`, or feature-identifying headers, and avoid locking unstable headers.
- **Varying path parameters:** if the consumer calls multiple different IDs, use a path matcher supported by your Pact version along with a valid example; however, provider states and test data must remain clear—do not pick an overly broad regex that passes any path.

## 7. Separating Success, Business Error, and Bodyless Response Scenarios

Each interaction should reflect **one scenario the consumer handles**, independent of previous interactions. For example, when creating an order for a non-existent customer:

```java
@Pact(consumer = "checkout-app", provider = "order-service")
RequestResponsePact missingCustomer(PactDslWithProvider builder) {
    return builder
        .given("customer C-404 does not exist")
        .uponReceiving("create order with unknown customer")
            .method("POST")
            .path("/orders")
            .headers("Content-Type", "application/json")
            .body("""
                {"customerId":"C-404","sku":"SKU-01","quantity":2}
                """)
        .willRespondWith()
            .status(404)
            .headers("Content-Type", "application/json")
            .body(new PactDslJsonBody()
                .stringValue("code", "CUSTOMER_NOT_FOUND"))
        .toPact();
}
```

The corresponding consumer test must call the client and check **how the client converts the error response into a meaningful result or exception**. For example, `RestClient.retrieve()` normally throws an exception for 4xx/5xx statuses unless custom handling is configured; the test must reflect the client's real handling logic rather than assuming it always returns a success DTO. The provider state `customer C-404 does not exist` is prepared independently when the provider verifies, instead of expecting another test to delete the customer beforehand.

If there is a delete-order endpoint that succeeds by returning `204 No Content`, declare only the status when no body is expected:

```java
return builder
    .given("order O-9001 exists and can be deleted")
    .uponReceiving("delete an existing order")
        .method("DELETE")
        .path("/orders/O-9001")
    .willRespondWith()
        .status(204)
    .toPact();
```

Do not add `body("{}")` or `body("null")` just to have JSON. In some Pact versions, **not declaring a body** may mean “no body matching condition” rather than strictly verifying zero bytes; if strict HTTP compliance verification is needed, add real tests on the provider. With HTTP `204`, the provider must not send response content per protocol semantics.

### Choosing how many interactions

| Scenario | Provider state | Response code | Consumer expectation |
|---|---|---|---|
| Create order when eligible | Valid customer, sufficient stock | `201` | Receive ID and created status |
| Customer does not exist | Customer does not exist | `404` | Receive error code to display message |
| Product out of stock | Valid customer, stock equals 0 | `409` | Report out of stock and prevent confirmation |
| Delete order successfully | Order exists, allowed to delete | `204` | Do not attempt to decode JSON response |

There is no need to create a new interaction just because `customerId` changes from `C-101` to `C-102` if consumer behavior and needs are identical. Conversely, when the consumer handles different status codes or error types, separate interactions should exist. Complex pricing, inventory, or security logic needs separate business tests; contract tests cover only the described interactions.

## 8. Avoiding Common Mistakes When Writing Java DSL

| Mistake | Symptom | Remediation |
|---|---|---|
| Only `@Pact`, never calling client | Pact is described, but HTTP sending logic is untested | Add consumer test calling real adapter via mock server |
| Hardcoding real provider URL/port | Test depends on environment, causes side effects | Use `mockServer.getUrl()` to configure client |
| `given` mistaken for consumer fixture | Expecting Pact to auto-generate customers/stock | Prepare state during provider verification |
| Unnecessarily pinning `orderId` | Test fails as soon as provider generates a new ID | Use type/regex matchers per need |
| Overly broad matchers for enums/error codes | Behavior-breaking changes slip through | Lock `CREATED` value and error codes used by client |
| Putting query inside `path` or wrong method | Mock server rejects request | Separate `path`, `query`, and `method` |
| Constraining all internal headers/fields | Harmless provider changes break Pact | Only declare parts the consumer needs |
| Combining success and error POST into one interaction | Unclear which response should match | Split provider states and interactions per scenario |
| Consumer test calls mock fine, provider unverified | Only proves consumer understands mock response | Run provider verification for two-sided evidence |
| JUnit 5 tests not discovered | No Pact generated or empty result | Check `PactConsumerTestExt`, Jupiter engine, and build tasks |

When encountering “request did not match any expected interaction”, inspect the **actual request sent by the client** and compare method, path, query, headers, and body against the DSL. When encountering response decoding errors, check JSON shape, fields, status codes, and the HTTP client before loosening matchers to make it pass. Avoid loosening matchers just to turn tests green, as it can mask integration bugs.

## 9. From Consumer Test to Pact Broker and Provider Verification

The Pact Java DSL protects the **consumer end** first: tests show that consumer code sends appropriate requests and handles mocked responses per contract. To know whether the real provider meets the contract, subsequent steps are needed:

```mermaid
flowchart TD
    A[Consumer test using Java DSL] --> B[Pact mock server verifies request]
    B --> C[Pact file tagged with consumer version]
    C --> D[Pact Broker]
    D --> E[Provider verification against real Spring app]
    E --> F[Prepare provider state and test HTTP]
    F --> G[Publish verification result with provider version]
    G --> H[CI checks compatibility before deploy]
```

1. **In consumer CI:** run JUnit consumer tests, generate the Pact, and publish it with the actual **consumer version**. Do not publish a Pact file from a failed test run as verified evidence.
2. **In provider CI:** fetch Pacts from the Broker, configure the HTTP target to the running Spring application, install provider state handlers matching `given(...)`, and verify each interaction.
3. **Publish verification results:** record results with the verified **provider version** so the Broker knows which provider version is compatible with which consumer version.
4. **Before deployment:** the pipeline can use Pact Broker's `can-i-deploy` for the configured environment and versions, rather than assuming a consumer test passing against a mock means the new provider is compatible.

Illustrative skeleton on the provider side with Pact JUnit 5:

```java
@Provider("order-service")
@PactBroker
class OrderProviderPactTest {

    @BeforeEach
    void setUpTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", 8080));
    }

    @State("customer C-101 exists and SKU-01 has stock")
    void readyToCreateOrder() {
        fixture.resetOrders();
        fixture.insertActiveCustomer("C-101");
        fixture.setStock("SKU-01", 5);
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyInteraction(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

This is an **illustrative skeleton** on the provider side, requiring Broker configuration, imports, and booting the application under test. `fixture` is an internal project-written utility. If the consumer has a `customer C-404 does not exist` scenario, the provider must prepare that scenario separately without depending on the state that just ran. Test data must be reset or isolated so verification is repeatable and stable in CI.

**Pact and Spring Cloud Contract** both protect the consumer–provider boundary, though contract authoring typically differs: Pact lets the consumer describe interactions via Java DSL and publish them for the provider to verify; Spring Cloud Contract typically uses a contract DSL to generate provider tests and stubs for the consumer. In a Spring ecosystem, the two tools can serve different contract-ownership strategies. There is no need to convert a Pact interaction to Spring Cloud Contract just to run consumer tests, and Spring Cloud Contract stubs do not replace provider verification unless the corresponding generated tests have run.

## 10. Checklist When Completing a Pact Java DSL Interaction

Before considering an HTTP interaction ready, verify:

1. **Consumer and provider are named accurately and consistently** across Java DSL, contract, and Broker.
2. **Scenario names are meaningful:** `given` expresses the background precondition, `uponReceiving` expresses the consumer behavior.
3. **Actual request is adequately described:** right method, path, query, headers, and relevant body.
4. **Response matches consumer needs:** status, required headers, and body/matchers express the commitment accurately.
5. **Matchers are neither too tight nor too loose:** variable IDs use appropriate type/pattern matchers; enums and error codes are locked when the consumer relies on them.
6. **JUnit runs the right test:** Pact extension starts the mock server and the test calls the consumer's **real HTTP adapter**.
7. **Each scenario is independent:** do not use the outcome of a previous interaction to establish preconditions for the next.
8. **Provider state has an execution place:** during verification, the Spring provider has handlers/fixtures for each `given` and data does not leak between tests.
9. **Contracts are versioned:** Pacts are published with the consumer version, and provider results are published with the provider version.
10. **CI/CD uses real verification evidence:** check compatibility of the exact version pair before deploying.

**Conclusion:** Pact's Java DSL is not just a way to generate contract JSON. It is a concrete way to express the requests a consumer sends and the responses it depends on, and then verify HTTP client behavior with a mock server. When each interaction is clearly named, specifies sufficient request/response details, uses the right matchers, and has independent provider states, the Pact file becomes useful input for the provider to verify compatibility and for CI/CD to detect integration-breaking changes.