# Testing Real Client Code, Serializers, and Deserializers

When writing a **Pact consumer test**, a common mistake is declaring a clean interaction and then sending the request using ad-hoc test code rather than calling the **HTTP client that the application actually uses**. The Pact mock server confirms that the ad-hoc request matches the contract, yet production code may still send the wrong field name, omit a header, or deserialize JSON into the wrong type. The test is green while the real integration breaks.

In a **Java/Spring** system, a consumer typically flows through multiple layers: business service → HTTP client → request serializer → HTTP transport → response deserializer → DTO → handling logic. The goal of this lesson is to test **that exact path** at the consumer boundary while using Pact to publish expectations that the provider will later verify via Pact Broker.

**Key principle:** *The Pact DSL describes the interaction; the real client code must construct the request and process the response used in that interaction.* Checking sample JSON alone or calling the mock server with a different test client is insufficient to protect the integration.

## 1. Why Is Checking Sample JSON Not Enough?

Suppose `checkout-service` calls `order-service` to create an order:

```http
POST /v1/orders
Content-Type: application/json
Accept: application/json

{
  "product_code": "BOOK-01",
  "quantity": 2
}
```

The provider is expected to return:

```http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "order_id": "ORD-42",
  "status": "ACCEPTED"
}
```

The consumer needs to send the field name `product_code`, receive `order_id`, and translate the `ACCEPTED` status into an object used by checkout logic. Bugs can occur at every step:

- The Java DTO defines field `productCode`, so the mapper sends `"productCode"` instead of `"product_code"`.
- The client builds the right body but mistakenly calls `/v1/order` or uses HTTP `PUT`.
- The `Content-Type` header is `text/plain`, causing the provider not to parse the body as JSON.
- The response mapper expects `orderId`, whereas the server returns `order_id`; the read value becomes `null` or fails.
- The response `status` has a value unrecognized by the Java enum.
- The client silently turns `125000` from a number into a string or loses monetary precision.
- The production application has a custom `ObjectMapper`, while the test uses a fresh mapper with a different configuration.

If the test calls `mockServer` using a custom `HttpClient` written inside the test file, bugs in the production `OrderApiClient` go unobserved. Therefore, the scope of a good consumer contract test includes **the request produced by the real client** and **the response decoded and handled by the real client**.

## 2. The Boundary Protected by Pact Consumer Tests

```mermaid
flowchart LR
    A["Consumer logic"] --> B["Real OrderApiClient"]
    B --> C["Real serializer / HTTP request"]
    C --> D["Pact mock server"]
    D --> E["Response per pact"]
    E --> F["Real deserializer"]
    F --> A
    D -. generates .-> G["Pact JSON"]
    G -. published .-> H["Pact Broker"]
    H -. used to verify .-> I["Provider verification"]
```

The Pact mock server acts as the provider during the **consumer test**. It checks whether the received request matches the described interaction, and sends the sample response with the declared matchers. The consumer test must observe how the application handles that response. The provider side later runs verification against the **real provider code** to know whether the interaction is satisfied.

| Component | What to use in the consumer test? | What must be proven |
|---|---|---|
| API calling logic | Real application client/adapter method | Right method, path, query, headers, body |
| Serializer | Application's DTO → JSON converter | Field names, types, nulls, enums, dates/times, encoding |
| HTTP transport | Same library and configuration required for real requests | Request is actually emitted to the mock server |
| Deserializer | Application's JSON → DTO converter | Expected provider JSON is read accurately |
| Error mapping | Client's 4xx/5xx handling branches | Client translates errors into appropriate results/exceptions |
| Pact DSL | Consumer expectations | Pact is generated from a meaningful interaction |
| Provider verification | Runs separately on provider side | Provider satisfies the published pact |

A unit test calling `ObjectMapper.readValue()` directly is still useful for testing a specific JSON rule, but it does not by itself prove the HTTP client calls the right URL, uses the right headers, or runs with the same production mapper. Conversely, a consumer Pact test can detect both bad requests and response-reading bugs **if the test genuinely traverses those layers**.

## 3. Designing a Java/Spring Example Using Real Client Code

The illustrative example uses Java 17+, Jackson, and `java.net.http.HttpClient` so each step is visible. In a Spring Boot application, `ObjectMapper` is obtained from the application's configuration/beans. If your project uses `RestClient`, `WebClient`, OpenFeign, or Retrofit, keep the same idea: the test must call the **adapter actually used in production** and use that adapter's exact codecs/converters.

### 3.1. DTOs describing the data the consumer actually uses

```java
import com.fasterxml.jackson.annotation.JsonProperty;

record CreateOrderRequest(
    @JsonProperty("product_code") String productCode,
    int quantity
) {}

record CreatedOrder(
    @JsonProperty("order_id") String orderId,
    String status
) {}
```

Both `@JsonProperty` annotations matter because the external JSON field names differ from the Java property names. If the annotations are omitted when the mapper lacks a matching snake_case naming strategy, the body may become `"productCode"` and `"orderId"` may fail to populate `orderId`.

There is no need to pull JPA entities, repositories, or internal classes from `order-service` into the consumer. The DTOs above belong to the client code and reflect **the fields the consumer depends on**.

### 3.2. Real HTTP client using Jackson in both directions

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;

final class OrderApiClient {
    private final URI baseUri;
    private final HttpClient http;
    private final ObjectMapper mapper;

    OrderApiClient(URI baseUri, HttpClient http, ObjectMapper mapper) {
        this.baseUri = baseUri;
        this.http = http;
        this.mapper = mapper;
    }

    CreatedOrder createOrder(CreateOrderRequest input)
            throws IOException, InterruptedException {

        // Use the exact ObjectMapper configured by the application.
        String requestJson = mapper.writeValueAsString(input);

        HttpRequest request = HttpRequest.newBuilder(
                    baseUri.resolve("/v1/orders"))
            .header("Content-Type", "application/json")
            .header("Accept", "application/json")
            .POST(HttpRequest.BodyPublishers.ofString(
                requestJson, StandardCharsets.UTF_8))
            .build();

        HttpResponse<String> response = http.send(
            request,
            HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
        );

        if (response.statusCode() != 201) {
            throw new IOException(
                "Unexpected order HTTP status: " + response.statusCode());
        }

        // Same mapper performs deserialization into the real DTO.
        return mapper.readValue(response.body(), CreatedOrder.class);
    }
}
```

The example intentionally keeps the error branch simple to focus on the happy path. In a real application, `400`, `404`, `409`, `500`, and timeout responses can be mapped to structured errors suited to the consumer; they should have their own interactions/tests if the consumer relies on that behavior.

The key rule when porting this example to a project is **dependency injection**: `OrderApiClient` accepts the `ObjectMapper` configured for the production HTTP client. In Spring Boot, the bean provided by the framework or application configuration may include `java.time` modules, field naming strategies, custom serializers, null handling, and enum handling. A test using its own `new ObjectMapper()` that production does not use only proves the test's own configuration.

## 4. Writing a Pact Consumer Test That Calls the Real Client Directly

Pact JVM can use a JUnit 5 extension to start a mock server for each interaction. The sample below illustrates the basic structure; Pact JVM imports, Spring context setup, and API names may need adjustment for your project's library version.

```java
@ExtendWith(PactConsumerTestExt.class)
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.NONE)
class OrderApiClientPactTest {

    // Obtained from the application context, same mapper config as production.
    @Autowired
    ObjectMapper objectMapper;

    @Pact(consumer = "checkout-service", provider = "order-service")
    RequestResponsePact createOrderInteraction(
            PactDslWithProvider builder) {

        PactDslJsonBody requestBody = new PactDslJsonBody()
            .stringValue("product_code", "BOOK-01")
            .integerType("quantity", 2);

        PactDslJsonBody responseBody = new PactDslJsonBody()
            .stringValue("order_id", "ORD-42")
            .stringValue("status", "ACCEPTED");

        return builder
            .uponReceiving("checkout creates an order")
            .path("/v1/orders")
            .method("POST")
            .headers(Map.of(
                "Content-Type", "application/json",
                "Accept", "application/json"))
            .body(requestBody)
            .willRespondWith()
            .status(201)
            .headers(Map.of("Content-Type", "application/json"))
            .body(responseBody)
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "createOrderInteraction")
    void createsOrderThroughRealClient(MockServer mockServer)
            throws Exception {

        OrderApiClient client = new OrderApiClient(
            URI.create(mockServer.getUrl()),
            HttpClient.newHttpClient(),
            objectMapper
        );

        CreatedOrder order = client.createOrder(
            new CreateOrderRequest("BOOK-01", 2)
        );

        assertThat(order.orderId()).isEqualTo("ORD-42");
        assertThat(order.status()).isEqualTo("ACCEPTED");
    }
}
```

In this illustration, `@SpringBootTest` supplies `ObjectMapper` from the application. In large systems, you can replace it with a leaner Spring test context that loads only **the same mapper and HTTP client configuration** to avoid booting unrelated dependencies. If the project uses a `RestClient.Builder` customized with filters, interceptors, or message converters, provide that exact builder/factory to the client under test. Creating a separate stripped-down HTTP client just to send requests for Pact leaves production configuration untested.

Sequence of events when the test runs:

1. Pact starts the mock server and uses `createOrderInteraction` as the expectation.
2. The test constructs the real `OrderApiClient`, changing only `baseUri` to the mock server URL.
3. `OrderApiClient` calls `ObjectMapper.writeValueAsString()` on `CreateOrderRequest`, builds the body, and emits a real HTTP request.
4. Pact matches the received method, URL, headers, and body against the contract.
5. The mock server sends HTTP 201 with the declared `order_id` and `status` JSON.
6. `OrderApiClient` calls `ObjectMapper.readValue()` into `CreatedOrder`.
7. Assertions verify the result that the consumer actually receives and uses.

If the serializer turns `product_code` into `productCode`, step 4 can fail. If the deserializer fails to map `order_id` to `orderId`, assertions at step 7 fail or the mapper throws an error. Only such a test covers both directions of consumer communication.

**Scope of assurance:** the test confirms the client code sends the right request and reads the right response **simulated by Pact**. It does not yet prove that the real `order-service` returns this data. The provider must run verification using the published pact to obtain two-sided compatibility evidence.

## 5. Ways Tests Easily Produce "False Greens"

### 5.1. Crafting the HTTP request in the test, bypassing the application client

A problematic test pattern:

```java
@Test
void onlyTestsHandCraftedRequest(MockServer mockServer) throws Exception {
    // This body is hand-written by the test, not serialized by OrderApiClient.
    String body = """
        {"product_code":"BOOK-01","quantity":2}
        """;

    HttpRequest request = HttpRequest.newBuilder(
            URI.create(mockServer.getUrl() + "/v1/orders"))
        .header("Content-Type", "application/json")
        .header("Accept", "application/json")
        .POST(HttpRequest.BodyPublishers.ofString(body))
        .build();

    HttpResponse<String> response = HttpClient.newHttpClient().send(
        request, HttpResponse.BodyHandlers.ofString());

    assertThat(response.statusCode()).isEqualTo(201);
}
```

This snippet proves Pact returns HTTP 201 for a request **hand-written by the test**. It does not test `CreateOrderRequest`'s serializer, how `OrderApiClient` builds URLs or headers, or `CreatedOrder`'s deserializer. If production changes the DTO or Jackson configuration, this test can remain green.

Fix this by **calling the business method on the real client**. The Pact DSL remains responsible for declaring desired requests/responses; the test code is responsible for triggering behavior from production code.

### 5.2. Parsing the response with a separate JSON parser in the test

Another anti-pattern is:

```java
// Does not test the application's response-reading path:
JsonNode json = new ObjectMapper().readTree(response.body());
assertThat(json.get("order_id").asText()).isEqualTo("ORD-42");
```

This result only proves that a newly instantiated `ObjectMapper` can read the JSON. If the real application client uses `CreatedOrder` with a wrong annotation on `orderId`, the bug still slips through. Instead, assert on the DTO or business result **returned by the real client**.

### 5.3. Mocking the serializer itself or the HTTP client itself

If a test mocks `OrderApiClient.createOrder()` to return `CreatedOrder("ORD-42", "ACCEPTED")`, there is no HTTP call left for Pact to observe. If it mocks `ObjectMapper.writeValueAsString()` to return a canned JSON string, serialization errors in production are no longer tested.

Only mock dependencies outside the scope under verification. **The Pact mock server is already the provider substitute**, so the consumer HTTP client and codecs should generally run for real.

## 6. Testing Request Serialization Intentionally

A typical request from Java/Spring has more details than a sample JSON payload. Select the factors the consumer actually depends on:

| Risk | Possible change in Java | Evidence from consumer Pact test |
|---|---|---|
| Wrong field name | `product_code` serialized as `productCode` | Pact request body mismatch |
| Missing required field | Ignore-null option drops `customerId` | Pact detects it if interaction requires that field |
| Wrong data type | `quantity` sent as `"2"` | Number type matcher mismatch |
| Wrong enum | `PAID` changed to `paid` | Value/format mismatch if constrained by contract |
| Wrong date format | `LocalDate` serialized as timestamp instead of `yyyy-MM-dd` | Contract matcher/value mismatch |
| Wrong currency unit | `amountCents` sends amount in major units | Meaningful unit/value assertions needed; type matcher alone is insufficient |
| Wrong Content-Type | Sending `text/plain` instead of `application/json` | Pact checks header |
| Wrong query/path | Incorrect URL encoding or query param name | Pact inspects actual request |

For example, a client sending a delivery date:

```json
{
  "product_code": "BOOK-01",
  "quantity": 2,
  "delivery_date": "2026-12-25"
}
```

If the consumer declares a `deliveryDate` field of type `LocalDate`, Jackson configuration must include the appropriate module (typically `jackson-datatype-jsr310`) and formatting settings if the API requires them. The Pact test should exercise the `OrderApiClient` path sending a real date to catch renamed or misformatted fields. Testing with hardcoded JSON does not prove the Jackson module works.

For monetary amounts, use `BigDecimal` when decimal precision is required and agree explicitly on currency units; a matcher that only checks for a number is not enough to prove whether `1250` is cents or major currency units. Conversion, rounding, or tax calculation rules need corresponding business tests outside the contract.

### Matchers must reflect needs, not every fixture value

If `orderId` is a dynamic string that the consumer only displays, `stringType` may be more appropriate than an exact value. If `status` determines branching logic, verify the values the consumer must support. If the API requires a field on every request, the Pact should express that rather than allowing an arbitrary body.

An overly loose matcher can make a test pass when the provider returns a field that no longer makes sense to the consumer; an overly tight matcher causes adding an unused field to the response to break the test. Choose based on actual behavior.

## 7. Testing Response Deserialization and Tricky Edge Cases

A pact can have a syntactically valid response that the Java client still reads incorrectly. Those are precisely the bugs a **consumer test running the real client** should catch.

### 7.1. Field names and nested structures

Provider returns:

```json
{
  "order_id": "ORD-42",
  "payment": {
    "state": "PAID",
    "amount_cents": 125000
  }
}
```

If the consumer uses `record PaymentInfo(String state, long amountCents)` without `@JsonProperty("amount_cents")` or an appropriate naming strategy, it might receive `0` instead of the real amount (depending on primitive mapping and configuration), or deserialization may fail.

Assert **the values read through the client**, such as `order.payment().amountCents() == 125000`. Asserting only HTTP 200 misses bugs in nested DTOs.

### 7.2. Absent fields, null, and default values

The following three responses are not equivalent for every application:

```json
{}
```

```json
{"payment_id": null}
```

```json
{"payment_id": ""}
```

If the consumer calls `paymentId.isBlank()`, an absent field can become `null` and throw a `NullPointerException`. If logic has a valid fallback, tests should pick the cases to support and verify the fallback. Use `String`/wrapper types for fields that may be absent, and declare appropriate validation or constructor invariants; do not let primitive types hide missing data behind default values.

### 7.3. New enums not yet supported by the consumer

Suppose the client defines an enum:

```java
enum OrderStatus {
    PENDING, ACCEPTED, REJECTED
}
```

The provider emitting `"MANUAL_REVIEW"` may cause Jackson to throw an exception if the client does not support the new value, depending on deserialization settings. A pact checking only that “status is a string” does not guarantee the Java enum can decode all values. The consumer needs to decide its strategy:

- Support only the agreed statuses and treat new enums as changes requiring coordination.
- Use a fallback value like `UNKNOWN` if business behavior is safe when encountering an unknown value.
- Declare a corresponding interaction for the special status if the consumer must handle it.

A Pact test can supply a response with `MANUAL_REVIEW` via a separate interaction to see what the **real client** does. Tests should reflect business policy, rather than configuring the mapper to silently turn every unknown enum into null.

### 7.4. Time, timezones, and precision

An API may return `"created_at": "2026-12-12T10:30:00Z"`. Clients using `Instant`, `OffsetDateTime`, `LocalDateTime`, or `Date` have different parsing rules. If the UI displays times by timezone or the system computes timeouts from timestamps, parser failures matter even if the JSON field is a properly named string.

Verify that the real client reads UTC/offset timestamps and preserves semantics. A “string” matcher is insufficient if the format is an integration requirement. However, do not lock timestamps to a single fixed value when the provider emits dynamic times; check a meaningful format and assert the mock server's example value using the real parser.

### 7.5. New provider fields

The provider adds `internal_tracking_id`, which the consumer does not use. Compatibility-wise, adding a field usually does not break the consumer **if** the deserializer is configured to ignore unknown fields. If the client enables `FAIL_ON_UNKNOWN_PROPERTIES` and the DTO does not accept the new field, it can fail.

Therefore, a contract test whose response includes only used fields does not by itself prove the client tolerates new fields. When response extensibility is required, separately test a response containing an extra field through the real deserializer/client, or verify the active mapper policy. Ignoring unknown properties is an intentional decision; do not blindly disable all checks and overlook required data.

### 7.6. Error responses and error mappers

Consumers often read error responses in a different structure from success responses:

```http
HTTP/1.1 409 Conflict
Content-Type: application/json

{
  "code": "ORDER_ALREADY_EXISTS",
  "message": "Order already exists",
  "request_id": "trace-42"
}
```

If `OrderApiClient` turns `409` into `DuplicateOrderException`, the contract test should trigger that exact branch and assert the exception/result received by the caller. Do not merely describe the `409` response in the Pact without exercising the client's error-handling path. The `code` field may need exact comparison if logic branches on it; `message` and `request_id` typically do not need character-by-character locking if only used for display/logging.

## 8. When Are Multiple Interactions Needed?

A single consumer may use multiple behaviors of the same provider. Choose interactions reflecting the distinct cases the consumer handles, rather than building one giant pact containing every possible field and payload.

Example for `OrderApiClient`:

| Interaction | Provider state | Response to check | Consumer assertion |
|---|---|---|---|
| Order created successfully | Product is orderable | HTTP 201, `order_id`, `status` | Client parses DTO, caller receives ID and status |
| Invalid input | Dedicated state not mandatory | HTTP 400, appropriate error code | Client maps validation error |
| Order already exists | Order already exists per API rules | HTTP 409, `code` | Client maps conflict |
| Look up missing order | Order ID does not exist | HTTP 404 | Client returns not-found error |
| Order with creation timestamp | Order exists, has timestamp | HTTP 200, properly formatted timestamp | Client parses `Instant`/actual time type used |

`Provider state` is the concept Pact uses to put the provider into the right precondition during **provider verification**. Consumer tests only declare the necessary name and meaning; how data is created in the provider's database belongs to the provider. Consumer tests should not access the provider's internal repositories to build fixtures.

If a branch only involves client logic, such as fallback behavior when parsing an optional field, it can also be covered by unit tests or consumer tests with representative responses. The goal remains protecting the expectations the **consumer actually uses**.

## 9. Testing the Right Serialized Objects: Avoiding Test vs. Production Config Drift

A subtle bug occurs when a test calls the real client but injects **dependencies that differ from production**. For instance, production uses Spring Boot's `ObjectMapper` configured with `PropertyNamingStrategies.SNAKE_CASE`, `JavaTimeModule`, custom enum serializers, or a timezone, while the test creates `new ObjectMapper()`. Both paths execute the same `OrderApiClient` code, yet the JSON representation still differs.

These principles help prevent that:

1. **Inject the mapper instead of instantiating it inside the client.** This lets production and tests share configuration defined in one place.
2. **Use the same HTTP adapter.** If production uses Spring `RestClient`, tests should build that client with the same builder configuration, swapping only the base URL to the mock server; if using `WebClient`, preserve necessary codecs/filters.
3. **Test real interceptors/headers.** If tokens, tenant IDs, or API versions are added by an interceptor, activate that interceptor in tests so Pact observes the post-processed request.
4. **Do not mock what needs to be tested.** Serializers, deserializers, and URL-building code are the subjects under test; mocking them hides bugs.
5. **Isolate out-of-scope parts.** Pact replaces the provider; tests do not need real networks, provider databases, or provider deployments.
6. **Keep the same execution mode.** Do not let tests activate profiles that alter JSON structure relative to production unless that specific difference is what is being tested.

For libraries with retries, connection pools, load balancing, or service discovery, separate contract-level tests from resilience and infrastructure tests. Contract tests verify requests/responses at the boundary; retry counts, timeouts, backoff, and circuit breakers should be covered separately with controlled fault and timing tests.

## 10. What Does a Consumer Test Prove When Requests/Responses Change?

Consider these changes in the application:

| Change | Consumer Pact test calling real code | Test sending hardcoded JSON only |
|---|---|---|
| DTO renames `productCode`, loses `@JsonProperty` | Can fail due to wrong request body | Can still pass |
| HTTP client calls wrong path | Pact does not match request | Can still pass |
| Client fails to send contracted `Accept` | Pact does not match header if declared | Can still pass |
| Response DTO drops `@JsonProperty("order_id")` | Parsing/assertions can fail | Can still pass |
| Client fails to handle `409` | Error branch test can fail | Status-only test still passes |
| Real provider changes response, pact not yet verified | Consumer test does not detect it alone | Also does not detect it |
| Provider adds a field client does not read | Depends on deserializer policy and interaction | Hardcoded test gives no evidence |
| Gateway drops connections in production | Insufficient guarantee | Insufficient guarantee |

An important condition must be stressed: a consumer Pact test only catches bugs when the corresponding interaction is described and the test activates the relevant real code. Testing one happy-path order creation does not guarantee every error branch, data type, or provider version is covered.

## 11. Connecting Pact Tests to Provider Verification and Pact Broker

When consumer tests pass, Pact can write a JSON artifact describing the tested interactions. A typical CI/CD flow:

```mermaid
flowchart TD
    A["Build checkout-service"] --> B["Run consumer Pact tests<br/>real client + codecs"]
    B --> C["Generate Pact JSON"]
    C --> D["Publish to Pact Broker<br/>consumer version"]
    D --> E["order-service fetches matching pact"]
    E --> F["Provider verification<br/>isolated provider state"]
    F --> G["Publish result<br/>provider version"]
    G --> H["can-i-deploy per environment"]
```

- The consumer publishes the pact tagged with the commit/build version of the exact code that ran the tests.
- The provider selects the relevant consumer pacts, runs verification against the provider build under test, and publishes results.
- Pact Broker helps view compatibility evidence across recorded versions; with proper deployment info, pipelines can use `can-i-deploy` as a release gate.
- If the consumer changes how it sends requests or what responses it needs, the pact is regenerated from consumer code; the provider must verify the new expectations.
- If the provider changes a response and breaks an old pact, provider verification must flag the incompatibility before deployment.

Do not conclude the provider is compatible simply because a Pact file was generated. And if provider verification passes while the consumer test ran a dummy client instead of the production client, consumer-side evidence still lacks value.

### Comparison with Spring Cloud Contract

With Spring Cloud Contract, contracts can be written in a DSL that generates provider tests and stubs. The consumer can use **Stub Runner** to start the stub, yet it still needs to call the **real HTTP client code** and let production serializers/deserializers run against the stub. If a test merely queries what JSON the stub returns using a separate HTTP client, it suffers from the exact same fake-testing flaw as in Pact.

The difference lies in how contracts are created, stored, and shared: Pact typically generates from consumer tests and publishes to a Broker; Spring Cloud Contract typically manages a DSL and generates stubs/provider tests. The principle of testing the consumer's real execution path remains identical.

## 12. Practice Exercise: Intentionally Injecting Faults to Understand Test Value

On a sample Java/Spring project with `OrderApiClient`, establish the following conditions:

1. There is a consumer Pact test for `POST /v1/orders`, using the real production DTOs, mapper, and HTTP client.
2. The Pact describes request `product_code` (string), `quantity` (integer), and a 201 response containing `order_id` and `status = ACCEPTED`.
3. The test calls `OrderApiClient.createOrder()` and asserts on the returned DTO.
4. The provider state (for provider verification) describes the condition under which the provider accepts the sample product.

Then reason through each hypothetical change in turn:

**Case A — rename request field:** remove `@JsonProperty("product_code")` while keeping the Pact unchanged. Pact must catch the request body mismatch if the mapper does not automatically apply snake_case.

**Case B — rename response field:** remove the `order_id` mapping on the DTO and make sure the test asserts `orderId`. The real response-reading path must report an error or fail the assertion when the field is ignored.

**Case C — change only dynamic data:** the mock returns `order_id = ORD-99` instead of `ORD-42`. If the client only needs a string ID, a type matcher and fixture-aligned assertions can be used rather than forcing production IDs to always be `ORD-42`.

**Case D — new status:** the provider returns a status the consumer does not yet handle. Decide whether the consumer should parse successfully, use a fallback, or reject; then pick an interaction to protect that policy.

**Case E — add response field:** the provider adds `internal_note`. Determine whether `ObjectMapper` ignores unknown fields per application policy and whether that fits API evolution compatibility requirements.

These are thought exercises to design test scope; this lesson does not require modifying real project code or running tools. What matters is being able to explain **which test will fail, due to which component, and how that relates to integration**.

## 13. Checklist for Evaluating a Consumer Pact Test

Before publishing a pact or relying on test results to block integration-breaking changes, check:

- The test calls the **application's client/adapter method**, rather than constructing an independent HTTP request with hardcoded data.
- Requests are generated from the **real DTOs and serializer** used at runtime.
- Mapper configuration, message converters, codecs, JSON annotations, and relevant interceptors match production.
- Base URL is a dependency replaceable with the Pact mock server without changing path/query/header/body building logic.
- The test asserts on the **DTO/business result after deserialization**, not just HTTP status or reading raw JSON with another parser.
- The Pact describes fields and values the consumer actually needs, without needlessly locking dynamic data.
- Interactions exist for error responses, nulls/optionals, or enums that the consumer must handle.
- Consumer tests do not access the provider's internal implementation, database, or fixtures.
- Provider verification runs separately against the real provider using independent, reproducible provider states.
- Pacts, verification results, and service versions are published consistently if using Pact Broker in CI/CD.

**Conclusion:** A Pact consumer test is meaningful when it tests the exact code that will run in production: from outgoing DTOs, serializers, and HTTP client to deserializers and how the consumer uses the received data. The Pact mock server isolates the provider; Pact Broker and provider verification connect that evidence to the service provider. Getting this boundary right catches integration drift early without depending on shared environments, while providing a reliable basis for Java/Spring services to deploy independently.