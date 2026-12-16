# Writing a Pact Consumer Test from Real Client Code

A consumer test is valuable when it runs **the HTTP client code that the application actually uses**. If a test only mocks `InventoryClient`, constructs a response object manually, or calls the Pact mock server directly with a hand-crafted request written in the test, it fails to verify whether the production adapter produces the right method, path, query, headers, body, and response handling.

A Pact consumer test solves this problem by spinning up a mock provider based on the declared interaction and letting the real client code send an HTTP request to that mock server. Pact records the request and response into a contract that the provider can verify in a later step.

This lesson belongs to the **Hands-on Project** chapter in the Java/Spring contract testing module using Pact, Pact Broker, and Spring Cloud Contract. The exercise uses a real `InventoryClient` from the `order-service` application, tests how the client calls `inventory-service` and processes the response, and produces a Pact artifact to share via Pact Broker.

## 1. Objectives of the Exercise

After this lesson, you will be able to:

- Identify the boundary between consumer and provider in application code.
- Decouple the real HTTP adapter from base URL configuration so it can point to the Pact mock server.
- Declare a Pact interaction that accurately describes the request the consumer needs and the response it relies on.
- Run the real client code with the Pact JUnit 5 extension.
- Use matchers to describe the types and formats of dynamic data.
- Verify requests and responses over HTTP without mocking the adapter under test.
- Distinguish consumer tests from provider verification.
- Generate, version, and publish Pacts from CI to Pact Broker.

The running example is `order-service` reading inventory stock from `inventory-service` before deciding whether it can proceed with processing an order.

## 2. Test Flow Diagram

```mermaid
flowchart LR
    A[Real consumer client] -->|HTTP request| B[Pact mock server]
    B -->|Contract response| A
    A --> C[Consumer assertions]
    B --> D[Record interaction]
    D --> E[Pact file]
    E --> F[Pact Broker]
    F --> G[Provider verification]
```

During the test:

1. The Pact JUnit extension reads the interaction declared by the consumer.
2. The extension starts a mock server on a port allocated for the test.
3. The test instantiates the real HTTP client with its base URL pointed at the mock server.
4. The client executes the exact production code to send the request.
5. The mock server checks whether the request matches the interaction.
6. The mock server returns the response defined in the Pact.
7. The test asserts the result received by the consumer.
8. A Pact file is generated so the provider can verify it later.

The mock server is a simulated provider inside the consumer test. It does not start the production provider and does not prove that the provider's implementation complies with the contract.

## 3. Choosing the Right Boundary to Test

Suppose `order-service` has the following layers:

```text
order-service
  OrderController
      |
  OrderApplicationService
      |
  InventoryClient
      |
  HTTP client
      |
  inventory-service
```

If the goal is to test HTTP communication with inventory, the boundary to execute is `InventoryClient` and the HTTP client it uses.

You can additionally test `OrderApplicationService` to verify how consumer business logic handles the stock result. However, do not mock `InventoryClient` in the very test intended to verify its HTTP requests.

| Component | In this Pact consumer test |
|---|---|
| `InventoryClient` | Runs real code |
| HTTP serialization/deserialization | Runs for real |
| Pact mock server | Simulated server per contract |
| `OrderApplicationService` | Can be included to verify consumer business logic |
| Production `inventory-service` | Not started in consumer test |
| Provider database | Not needed for consumer test |

One test can focus on the HTTP adapter first, and another test can invoke the consumer's business service through that adapter.

## 4. Identifying the Interaction the Consumer Actually Needs

Before writing the Pact, read the consumer code and identify the request and response it depends on.

For example, when checking stock, the consumer only needs to:

- Call `GET /api/stock/{sku}`.
- Send `Accept: application/json`.
- Read `sku` and `availableQuantity`.
- Know that a `404` response means the SKU does not exist.

The consumer does not necessarily need to describe every field returned by the provider. If the provider includes `warehouseName`, `lastUpdatedAt`, or internal metadata that the consumer does not use, avoid locking those fields down in the consumer contract.

A good contract expresses **the consumer's needs at the boundary**—strict enough to protect the request and response the consumer relies on, without constraining unnecessary details.

## 5. Setting Up Pact JUnit 5 Dependencies

With Gradle, consumer test dependencies typically include the Pact JUnit 5 extension and the DSL matching your chosen contract style. For example:

```kotlin
dependencies {
    testImplementation("au.com.dius.pact.consumer:junit5:4.6.17")
    testImplementation("au.com.dius.pact.consumer:java8:4.6.17")
}
```

Use the same Pact JVM version across related Pact modules. If your project uses dependency management/BOM or another standardized version, keep the artifacts compatible with one another.

With Maven, declare the corresponding test dependencies:

```xml
<dependency>
    <groupId>au.com.dius.pact.consumer</groupId>
    <artifactId>junit5</artifactId>
    <version>4.6.17</version>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>au.com.dius.pact.consumer</groupId>
    <artifactId>java8</artifactId>
    <version>4.6.17</version>
    <scope>test</scope>
</dependency>
```

The examples use Pact JVM 4.6.x and JUnit 5. When upgrading versions, check annotation APIs, DSLs, and the test engine against your actual version. The Spring Boot project also needs the HTTP client and JSON mapper dependencies used in production code.

## 6. Writing the Consumer's Real HTTP Client

Assume the consumer uses Spring Framework `RestClient` (available in Spring Framework 6.1 and later). Response DTO:

```java
public record Stock(
    String sku,
    int availableQuantity
) {}
```

HTTP adapter:

```java
public final class InventoryClient {

    private final RestClient http;

    public InventoryClient(RestClient http) {
        this.http = http;
    }

    public Stock getStock(String sku) {
        return http.get()
            .uri("/api/stock/{sku}", sku)
            .accept(MediaType.APPLICATION_JSON)
            .retrieve()
            .body(Stock.class);
    }
}
```

This is the production code that the consumer test needs to execute. It determines that the method is `GET`, the path is constructed from the SKU, the `Accept` header is sent, and the response body is deserialized into `Stock`.

If the adapter builds the wrong path, omits a header, or deserializes the wrong type, the Pact consumer test can catch the issue.

In Spring Boot, production configuration can construct the adapter from `RestClient.Builder` and a base URL property:

```java
@Configuration
public class InventoryClientConfiguration {

    @Bean
    InventoryClient inventoryClient(
        RestClient.Builder builder,
        InventoryProperties properties
    ) {
        RestClient http = builder
            .baseUrl(properties.baseUrl())
            .build();

        return new InventoryClient(http);
    }
}
```

`InventoryProperties` is a configuration defined by the project. The production profile points to the real inventory address; the test instantiates the same `InventoryClient` while passing the Pact mock server's base URL.

If the project uses an older Spring Boot version before Spring Framework 6.1, you can keep the same adapter structure using `RestTemplate` or `WebClient`. The goal does not depend on a specific HTTP library: the test must invoke the exact client implementation used by the application.

## 7. Declaring the Pact Interaction

A Pact interaction has three main parts:

1. The provider state describing the precondition the provider must set up during verification.
2. The request describing what the consumer will send.
3. The response describing what the consumer expects to receive.

Example interaction:

```text
Consumer: order-service
Provider: inventory-service

Given: SKU-42 exists with available quantity
Upon receiving: a request for stock of SKU-42
Request:
  GET /api/stock/SKU-42
  Accept: application/json
Response:
  200 OK
  Content-Type: application/json
  {
    "sku": "SKU-42",
    "availableQuantity": 5
  }
```

In the consumer test, the Pact mock server uses the request/response section to check the client. The provider state is stored alongside the interaction so the provider verifier knows which state to prepare when running against the real provider.

## 8. Writing the Pact Using the Java DSL

Example JUnit 5 consumer test:

```java
import au.com.dius.pact.consumer.MockServer;
import au.com.dius.pact.consumer.dsl.PactDslJsonBody;
import au.com.dius.pact.consumer.dsl.PactDslWithProvider;
import au.com.dius.pact.consumer.junit5.Pact;
import au.com.dius.pact.consumer.junit5.PactConsumerTestExt;
import au.com.dius.pact.consumer.junit5.PactTestFor;
import au.com.dius.pact.model.RequestResponsePact;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;

@ExtendWith(PactConsumerTestExt.class)
class InventoryClientPactTest {

    @Pact(
        consumer = "order-service",
        provider = "inventory-service"
    )
    RequestResponsePact stockIsAvailable(
        PactDslWithProvider builder
    ) {
        return builder
            .given("SKU-42 exists with available stock")
            .uponReceiving("a request for stock of SKU-42")
            .path("/api/stock/SKU-42")
            .method("GET")
            .headers(Map.of(
                "Accept", "application/json"
            ))
            .willRespondWith()
            .status(200)
            .headers(Map.of(
                "Content-Type", "application/json"
            ))
            .body(new PactDslJsonBody()
                .stringType("sku", "SKU-42")
                .integerType("availableQuantity", 5)
            )
            .toPact();
    }

    @Test
    @PactTestFor(
        providerName = "inventory-service",
        pactMethod = "stockIsAvailable"
    )
    void getStock_usesTheRealHttpClient(MockServer mockServer) {
        RestClient http = RestClient.builder()
            .baseUrl(mockServer.getUrl())
            .build();

        InventoryClient client = new InventoryClient(http);

        Stock stock = client.getStock("SKU-42");

        assertThat(stock.sku()).isEqualTo("SKU-42");
        assertThat(stock.availableQuantity()).isEqualTo(5);
    }
}
```

The imports, annotations, and DSL illustrate Pact JVM JUnit 5. Adjust them to your pinned Pact JVM version if package APIs or overloads differ.

Key points in the example:

- `@ExtendWith(PactConsumerTestExt.class)` enables the extension for the consumer test.
- `@Pact` defines the interaction and the consumer/provider names.
- `@PactTestFor` selects the interaction used for the test method.
- `MockServer` is the mock server started by the extension.
- `RestClient` is configured with the URL provided by the mock server.
- `InventoryClient` is the production adapter, not a mock.
- Assertions verify the data actually received by the client.

## 9. Why Must the Test Use the Real Client Code?

Suppose instead of calling `InventoryClient`, the test writes:

```java
Stock stock = new Stock("SKU-42", 5);
```

Assertions on this object will always pass without any HTTP request being sent. It tests neither the method, path, headers, serialization, nor response mapping.

Another variation is mocking the adapter:

```java
when(inventoryClient.getStock("SKU-42"))
    .thenReturn(new Stock("SKU-42", 5));
```

This may be a valid unit test for a business service, but it is not a Pact consumer test of the HTTP client.

In a Pact consumer test:

- Do not mock `InventoryClient`.
- Do not mock `RestClient` or the HTTP transport at the layer under test.
- Do not construct response objects in place of HTTP responses.
- Do not call the production provider.
- Let the Pact mock server serve as the simulated HTTP boundary, and call the real adapter over loopback networking.

The Pact mock server is a test double with contract matching. Using the mock server is the purpose of Pact; what you must avoid is mocking the consumer code itself that you intend to test.

## 10. Matchers Keep the Contract Appropriately Flexible

In the example, the response uses:

```java
new PactDslJsonBody()
    .stringType("sku", "SKU-42")
    .integerType("availableQuantity", 5)
```

`stringType` indicates the field must be a string; `integerType` indicates the field must be an integer. The accompanying values are examples returned by the mock server.

If literal values are used without matchers, Pact may require exact equality. That is appropriate for fixed fields, but overly strict for UUIDs, timestamps, variable quantities, or auto-generated data.

| Data | What the contract should check |
|---|---|
| `sku` | Can check string type or SKU pattern |
| `availableQuantity` | Integer, not necessarily always 5 if the consumer only needs a numeric type |
| `requestId` | UUID format if the consumer depends on the format |
| `createdAt` | Date-time format if the consumer parses the timestamp |
| `status` | Enum values that the consumer actually handles |

Do not relax every field to any arbitrary value. Matchers must reflect what the consumer needs. If business logic depends on a non-negative quantity, apply an appropriate constraint/matcher or add a supplementary business logic test.

## 11. Matching Request Method, Path, and Query

Pact verifies whether the request sent by the real client matches the interaction.

For a request:

```text
GET /api/stock/SKU-42?warehouse=HN
Accept: application/json
```

The contract can describe the path and query explicitly. If the client accidentally sends `/api/stocks/SKU-42`, the plural/singular path mismatch will cause the interaction not to match.

When the path contains dynamic values, you can use a path matcher instead of locking a single specific ID, if the DSL/version supports it and the consumer genuinely calls multiple values. Conceptual example:

```text
Path pattern: /api/stock/[A-Z0-9-]+
Example path: /api/stock/SKU-42
```

Do not broaden path matchers beyond what is needed. An overly permissive pattern may allow a client calling the wrong endpoint to still be accepted.

Query parameters must also describe the exact names, values, and semantics. If the consumer needs to pass `warehouse`, let the production client generate that query parameter and let Pact confirm it is sent. Do not construct the request manually in the test just to satisfy the interaction.

## 12. Checking the Request Body with Pact

For a `POST` reservation, the real client code might be:

```java
public Reservation reserve(String sku, int quantity) {
    ReservationRequest request =
        new ReservationRequest(sku, quantity);

    return http.post()
        .uri("/api/reservations")
        .contentType(MediaType.APPLICATION_JSON)
        .body(request)
        .retrieve()
        .body(Reservation.class);
}
```

The Pact interaction describes:

```java
.body(new PactDslJsonBody()
    .stringType("sku", "SKU-42")
    .integerType("quantity", 2)
)
```

Pact checks the request body serialized by the HTTP client. If the serializer turns `quantity` into a string or the client sends the wrong property name, the request will not match the contract.

Pay attention to property names, number/string/boolean types, optional fields, `null`, `Content-Type`, and date-time formats. The contract should only lock down details the consumer depends on. If the provider accepts multiple valid representations and the consumer does not need to distinguish them, use an appropriate matcher.

## 13. Checking Headers and Authentication

Headers are part of the HTTP contract. The consumer may need to send `Accept`, `Content-Type`, `Authorization`, `X-Tenant-Id`, `X-Correlation-Id`, or `Idempotency-Key`.

For example, Pact may require `Accept: application/json`. If the adapter omits the `Accept` header, the interaction may mismatch.

For dynamic headers such as a correlation ID, avoid locking a literal if the consumer generates a new value per request. Use a format matcher or require header presence only, depending on the DSL and consumer needs.

Never put real access tokens in a Pact file. If authentication is part of the interaction, use a dummy test token or an appropriate matcher; real secrets must never be stored in contract source or the Broker.

A consumer test can verify that the adapter sends an authorization header, without necessarily verifying JWT signatures. Identity provider and security policy verification belong to separate tests or appropriate provider verification.

## 14. Verifying Response Deserialization

The Pact mock server returns the response body according to the contract. The real client must deserialize the response into the DTO used by the consumer.

Example response:

```json
{
  "sku": "SKU-42",
  "availableQuantity": 5
}
```

DTO:

```java
public record Stock(
    String sku,
    int availableQuantity
) {}
```

If a response field is renamed, its data type becomes incompatible, or the content type is unsupported, `RestClient`/the JSON converter may throw an exception or produce an incorrect result.

This is a primary reason to execute the real HTTP client and serializer. If a test only parses JSON manually or instantiates the DTO directly, it bypasses the integration boundary the consumer uses.

### Do Not Include Unused Provider Fields in the Contract

If the provider response also includes `internalWarehouseCode` but the consumer does not read that field, do not force the consumer contract to require it. Keeping the contract focused on what the consumer actually needs allows the provider to extend responses without unnecessarily breaking consumers.

## 15. Adding Interactions for Error Responses

Consumers often need to handle `404` or `409` errors. You can declare another Pact for the same provider.

Example adapter mapping `404` to a domain exception:

```java
public Stock getStock(String sku) {
    try {
        return http.get()
            .uri("/api/stock/{sku}", sku)
            .accept(MediaType.APPLICATION_JSON)
            .retrieve()
            .body(Stock.class);
    } catch (HttpClientErrorException.NotFound ex) {
        throw new UnknownSkuException(sku);
    }
}
```

The corresponding Pact interaction can return:

```java
.willRespondWith()
.status(404)
.headers(Map.of("Content-Type", "application/json"))
.body(Map.of(
    "code", "SKU_NOT_FOUND",
    "message", "SKU was not found"
))
```

The test calls `client.getStock("SKU-404")` and asserts `UnknownSkuException`. When using `RestClient.retrieve()`, `4xx` responses are converted into client error exceptions by default; the adapter can map that exception to an error type understood by the consumer domain.

Do not declare a `404` interaction if the consumer has no `404` handling behavior to test. However, if production code has an error-handling branch, write a dedicated test rather than testing only the happy path.

## 16. What Does Provider State Mean in a Pact Consumer Test?

In the Pact DSL:

```java
.given("SKU-42 exists with available stock")
```

Provider state describes a precondition that must exist on the provider side when provider verification runs. The consumer mock server does not start an inventory database and does not invoke callbacks to create `SKU-42`.

When the provider fetches the Pact from the Broker, provider verification reads the state description and invokes the matching state handler to prepare data before executing the interaction. For instance, the handler might seed `SKU-42` into the test database.

Therefore:

- Consumer tests use the interaction to simulate the response.
- Provider verification uses provider state to prepare the real provider implementation.
- Do not treat `given` as fixture setup for the consumer test.
- State names must be clear and implementable by the provider team.

If a state description changes, the consumer and provider teams must coordinate so the provider verifier still prepares the correct state.

## 17. Verifying That the Interaction Was Actually Exercised

A Pact test must send the exact request declared. If the test fails to call the client or the code branches away without making the request, the Pact extension may report that the interaction was not executed or the test may fail to verify the contract as intended.

Common mistakes:

- The test instantiates the client without calling the method.
- The client calls a different endpoint.
- The request is intercepted before reaching the mock server.
- The test points to the wrong base URL.
- The client sends two requests while the Pact describes only one.
- The test runs against a mock server different from the selected interaction.

When a test fails, read the Pact mismatch diagnostics to see which request was sent, which request was expected, and which interactions were not exercised. Do not modify the contract to match a wrong request before determining whether that behavior is intentional on the consumer side.

## 18. Isolating Tests and Avoiding Shared Mock Servers

The Pact JUnit 5 extension manages the mock server according to the test lifecycle. Let the extension allocate the server and inject `MockServer` into the test method.

Do not pick a single fixed port for all tests. Do not share one Pact mock server across multiple test classes if they have different interactions and mutate shared state.

Each test should use a mock server managed by the extension, create the client with the current mock server URL, avoid storing the base URL or port in a static field, avoid reusing clients from another test context, avoid running concurrent tests over mutable global HTTP config, and use independent fixtures/test values.

If a test involves multiple providers, declare each provider interaction/target per the appropriate Pact structure and keep clear which client calls which mock server.

## 19. Integrating the Real Client in a Spring Context

The previous example instantiated `InventoryClient` directly to highlight the HTTP boundary. In a Spring Boot application, you can wire the same bean into the test context.

One approach is using a test configuration that creates `InventoryClient` with a `RestClient` pointing to the mock server:

```java
@TestConfiguration
class PactClientTestConfiguration {

    @Bean
    InventoryClient inventoryClient(MockServer mockServer) {
        RestClient http = RestClient.builder()
            .baseUrl(mockServer.getUrl())
            .build();

        return new InventoryClient(http);
    }
}
```

This illustrates the configuration idea; `MockServer` managed by the Pact JUnit extension is not automatically a Spring bean across every version or integration. You may need to register the URL via a property/dynamic property or instantiate the adapter inside the test method depending on the lifecycle your project uses.

What must be preserved is that the exact production `InventoryClient` class is executed while the base URL is replaced with the mock server. Do not copy HTTP logic into a separate test-only class, because the two implementations can drift over time.

## 20. Testing Consumer Business Services Through the Real Client

If you want to test not only the adapter but also consumer business logic, the service can depend on `InventoryClient`:

```java
public class OrderFulfillmentService {

    private final InventoryClient inventoryClient;

    public OrderFulfillmentService(InventoryClient inventoryClient) {
        this.inventoryClient = inventoryClient;
    }

    public boolean canFulfill(String sku, int requestedQuantity) {
        Stock stock = inventoryClient.getStock(sku);
        return stock.availableQuantity() >= requestedQuantity;
    }
}
```

In the Pact test, instantiate the service with the `InventoryClient` pointed at the Pact mock server:

```java
OrderFulfillmentService service =
    new OrderFulfillmentService(client);

boolean canFulfill = service.canFulfill("SKU-42", 3);

assertThat(canFulfill).isTrue();
```

In this way, the test verifies both the consumer service and the HTTP adapter together. If you only want to verify serialization/path/headers, testing the client directly is smaller and easier to diagnose. You can maintain both test layers for different purposes.

## 21. Avoid Making Contracts Too Tight or Too Loose

An overly tight contract marks provider changes that do not affect the consumer as breaking. An overly loose contract fails to protect what the consumer needs.

| Field | Inappropriate contract | Better contract |
|---|---|---|
| `availableQuantity` | Value must always equal `5` when the consumer only needs an integer | Integer matcher, e.g., `5` |
| `sku` | Any JSON value | String or SKU pattern |
| `status` | Any string when the consumer only handles `PAID`/`CANCELLED` | Enum/allowed values the consumer actually handles |
| `requestId` | A fixed literal UUID | UUID format matcher |
| Unused `internalNote` | Required to be present | Omit from the consumer interaction if unused |

Do not add all fields from the provider DTO into the Pact simply because they exist in the response. A consumer-driven contract represents the consumer's needs, not a full copy of the provider's internal model.

## 22. Pact Files Generated from Consumer Tests

When the consumer test runs and the Pact extension processes the interaction, a Pact document is written to the output directory determined by your Pact/build configuration. Participant names in the Pact are:

- Consumer: `order-service`.
- Provider: `inventory-service`.

The Pact file contains metadata, interactions, requests/responses, and matching rules. Do not manually edit generated Pact JSON to make a test pass. If an interaction is wrong, fix the DSL/test or the client code and re-run.

The Pact file is an artifact of the consumer build. Store it with build outputs and tie it to the source commit. If the test fails, do not publish that Pact as a successfully verified consumer contract.

## 23. Consumer Versions Must Be Traceable

When publishing a Pact to the Broker, the consumer version should be an immutable source/build identifier, typically the commit SHA or a designated build version.

Example pipeline metadata:

```text
consumer=order-service
consumerVersion=c71d2e8f4a...
consumerBranch=feature/order-stock-check
buildUrl=https://ci.example.test/order-service/run-901
pactFile=order-service-inventory-service.json
```

Do not use a static version such as `latest` for every build. If two different commits publish under the same consumer version, the Broker cannot distinguish which contract revision corresponds to which code.

Branch metadata helps provider selectors choose the right Pacts for active branches. Branch names must be consistent between CI and the Broker; do not infer compatibility from branch names alone.

## 24. Publishing Pacts to Pact Broker

After consumer tests PASS, CI can publish the Pact file to Pact Broker. How this runs depends on the Pact Gradle/Maven plugin, CLI, or your organization's pipeline integration.

General flow:

1. Run consumer Pact tests.
2. Confirm all required interactions were exercised.
3. Determine the immutable consumer version.
4. Attach branch metadata.
5. Publish the Pact with participant/version details.
6. Record the Broker URL, build URL, and publish result.
7. Trigger or wait for provider verification.

Pact Broker manages Pact documents, verification results, branch/version metadata, and the compatibility matrix. It does not replace a Maven artifact repository used to distribute a Spring Cloud Contract stubs JAR.

Broker credentials must be supplied via a CI secret store. Never commit tokens or passwords into Gradle/Maven files, Pact metadata, or test sources.

## 25. Provider Verification Follows the Consumer Test

The consumer test only verifies that the client sends requests matching the Pact and handles the defined simulated responses. Once the Pact is published, the provider team must verify that Pact against the real provider implementation.

Provider flow:

1. Provider CI fetches relevant Pacts from the Broker.
2. Select consumer versions/branches according to selectors.
3. Prepare the corresponding provider state.
4. Send interaction requests to the running provider.
5. Compare actual responses against Pact expectations.
6. Publish the verification result linked to the provider version.
7. The Broker updates the compatibility matrix.

If the provider response differs in status, headers, or body matchers, verification fails. A passing consumer test cannot substitute for this step.

## 26. Pact Consumer Tests vs. Spring Cloud Contract Stub Runner Tests

Both workflows may use a stub server, but their contract sources and artifact goals differ.

| Aspect | Pact consumer test | Spring Cloud Contract Stub Runner |
|---|---|---|
| Contract source | Consumer test generates the Pact | SCC contract DSL / contract source |
| Mock server | Pact mock server per test interaction | Stub server from mappings in the stubs JAR |
| Consumer test | Runs real client code against Pact mock server | Runs real client code against Stub Runner server |
| Provider verification | Provider verifier fetches Pact and verifies | SCC generated provider tests run against the provider |
| Artifact sharing | Pact file via Pact Broker | Stubs JAR via Maven-compatible repository |

There is no need to use both for the same interaction without a reason. If an organization uses both, define the source of truth and corresponding evidence type so Pact and SCC contracts do not drift apart.

## 27. Common Errors and How to Handle Them

| Symptom | Possible cause | How to investigate |
|---|---|---|
| Pact mock server returns error/mismatch | Wrong method, path, query, or header | Read mismatch diagnostics and request logs |
| Test does not exercise interaction | Client was not called or called wrong URL | Trace code path and mock server URL |
| Response body deserialization fails | Incompatible DTO or JSON converter | Inspect body, content type, and DTO |
| Test passes when mocking client but Pact fails | Mock bypassed the real HTTP adapter | Call the production client via the mock server |
| Pact file does not appear | Wrong extension/build output configuration | Check JUnit extension and Pact output config |
| Provider does not see new Pact | Publish failed, wrong version/branch metadata | Check Broker and consumer version |
| Pact published under duplicate version | Version is not immutable | Use commit/build identity |
| Pact test fails intermittently | Shared global config or port/state collision | Isolate mock server/client and test lifecycle |
| Provider verification fails | Provider behavior differs from Pact | Read verification diff and provider state |
| Consumer test green but production fails | Missing provider verification or runtime issue | Verify provider version and deployment evidence |

Do not modify the Pact to match a wrong request before confirming whether the client code is behaving as designed. If the adapter produces the wrong path, fix the adapter; if the contract records the consumer's needs incorrectly, update the contract with review.

## 28. Debugging in Order

When a test fails, investigate in sequence:

1. **Pact interaction:** Are provider/consumer names and `pactMethod` correct?
2. **Mock server:** Did the test receive the `MockServer` created by the extension?
3. **Base URL:** Is `InventoryClient` using `mockServer.getUrl()`?
4. **HTTP request:** What are the actual method/path/query/headers/body?
5. **Matching:** Do matchers reflect the data the consumer needs?
6. **Response:** What status/headers/body did the mock server return?
7. **Deserialization:** Did the HTTP client read the body into the DTO properly?
8. **Assertions:** Does the test verify consumer behavior or only sample response fields?
9. **Pact output:** Was the Pact file created per build configuration?
10. **Broker publish:** Are version/branch/credentials correct?

Distinguish connection failures to the mock server from request mismatches. On connection refused, inspect server lifecycle/base URL/port. If the mock server receives the request but does not match, inspect the interaction. If the response returns but the client errors, inspect deserialization/error mapping.

## 29. Quality Principles for Pact Consumer Tests

- Use the production HTTP client code.
- Use the Pact mock server managed by the extension.
- Give each interaction a name that clearly describes the consumer's need.
- Describe only fields and headers the consumer actually depends on.
- Use matchers for dynamic data while keeping meaningful constraints.
- Never include secrets or production data in Pacts.
- Never call the production provider from consumer contract tests.
- Never mock the adapter under test itself.
- Record consumer version and branch metadata clearly.
- Publish Pacts only after tests succeed.
- Provider verification must run separately against the real implementation.
- Keep Pact files and reports traceable to a commit/build.

## 30. Completion Checklist for the Exercise

| Question | Passing condition |
|---|---|
| Are consumer/provider participants clearly identified? | Stable names in the Pact |
| Was the right HTTP adapter identified? | Test calls production code |
| Does the base URL point to the Pact mock server? | Uses the runtime URL provided by the extension |
| Does the interaction describe the request accurately? | Required method, path, query, headers/body |
| Does the response have appropriate status/headers/body? | Clear schema/example |
| Do matchers have the right flexibility? | Do not needlessly lock dynamic data |
| Did the test actually send the request? | Interaction was exercised |
| Did the response go through the real deserializer? | Production DTO/HTTP mapping ran |
| Do assertions verify consumer behavior? | Not merely constructing fake objects |
| Is provider state properly understood? | Intended for provider verification |
| Was the Pact artifact generated? | Output exists per build configuration |
| Is the version immutable? | Commit/build identity |
| Is Broker publishing conditional? | Only publishes when consumer tests PASS |
| Is provider verification tracked? | Result attached to provider version |

## 31. Key Takeaways

Writing a Pact consumer test from real client code means **letting the production HTTP adapter send requests through the Pact mock server and receive responses per the declared interaction**. As a result, the test verifies method, path, query, headers, serialization, deserialization, and how the consumer uses the returned data.

In Java/Spring, use the Pact JUnit 5 extension, `@Pact` to define the interaction, `@PactTestFor` to select the interaction, and `MockServer` to obtain the runtime URL. Create a `RestClient` pointing to the mock server and pass it into the same `InventoryClient` used in production. Use matchers for dynamic fields and keep the contract focused on actual consumer needs.

When the consumer test PASSES, the Pact file is versioned and published to Pact Broker. Provider verification must then run against the real implementation and publish its result separately. **Consumer tests verify how the consumer communicates; provider verification verifies that the provider satisfies the interaction.** Only when both kinds of evidence exist for the exact versions does the team have a sound basis to evaluate compatibility between the two services.
