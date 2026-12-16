# Testing Error Code Handling and Empty-Data Responses

## 1. Objective and Context

In contract testing, a consumer may work fine when the provider returns **200 OK with full JSON**, yet fail upon receiving **404 Not Found**, **409 Conflict**, **503 Service Unavailable**, or a success response **with no body**. These branches are often just as important as the happy path: checkout-service needs to know whether to report that a product does not exist, notify of out-of-stock, retry in a controlled way, or proceed when deletion succeeds.

This lesson belongs to the **Pact consumer** chapter of the **ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING** module. Within the scope of Java/Spring, Pact JVM, Pact Broker, and Spring Cloud Contract, we focus on how the **consumer defines error/empty-data interactions, calls the real client through the Pact mock server, and verifies handling behavior**. Afterward, the pact is verified by the provider on the real service, versioned, and integrated into CI/CD.

End-to-end scenario: **checkout-service** calls **inventory-service**. The consumer has three distinct needs:

- Look up a specific SKU: if it does not exist, display “Product not found”.
- List SKUs by warehouse: if there are no items, display a valid empty list.
- Cancel a reservation: if it succeeds with no returned content, finish the operation without attempting to parse JSON.

These cases may all leave the application with “no data to display”, yet they **do not share the same HTTP semantics**.

After this lesson, you will be able to:

1. Distinguish 404, 200 with an empty list, 204, and empty/missing/null body variations.
2. Select status codes and error bodies matching what the consumer actually handles.
3. Write Pact consumer interactions and JUnit 5 tests for both error paths and no-content paths.
4. Test how the Spring HTTP client classifies errors rather than just checking that the mock returned the right status.
5. Identify provider states, matchers, and how to hand pacts over to provider verification and Pact Broker.

## 2. HTTP Statuses and Business Meanings Are Not the Same

When an API does not return the expected record, ask **whether the request aims to fetch a specific resource or a collection**, and what API behavior has been agreed upon.

| Scenario | Sample response | Meaning for consumer |
| --- | --- | --- |
| GET a non-existent SKU | **404 Not Found** and possibly an error body | The queried resource does not exist per the API; can display a semantic error. |
| GET list of SKUs by warehouse with no items | **200 OK** with **[]** | Query succeeded; result is an empty list. |
| GET envelope-wrapped list with no items | **200 OK** with **{"items":[]}** | Query succeeded; envelope structure is preserved. |
| DELETE reservation succeeds, returns no data | **204 No Content** | Operation completed, no response body to deserialize. |
| GET returns JSON literal **null** | **200 OK**, body **null** | JSON body exists with null value; consumer must know how to handle it. |
| GET returns 200 with zero-byte body | **200 OK**, empty body | Differs from JSON null or []; if API promises a JSON object, this is an anomaly. |
| Syntactically invalid request | **400 Bad Request** | Client sent an invalid request at syntax or protocol layer, depending on contract. |
| Syntactically valid request violating business rules | **409 Conflict** or **422 Unprocessable Content** per API | Consumer must read agreed error type; do not assume one universal code for all APIs. |
| Dependency temporarily unable to serve | **503 Service Unavailable** | May need to show temporary status or safely retry per policy. |

**There is no rule stating “when data is not found, always return 204 or 404”.** For instance, `GET /api/stocks?warehouse=HCM-01` returning `200` and `[]` when a warehouse has no SKUs is a consistent design for a list API. Meanwhile, `GET /api/stocks/SKU-MISSING` may return `404` because the single resource does not exist. What must be tested is the **specific contract the consumer depends on**.

### Three distinct things commonly conflated

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

[]
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

null
~~~

~~~http
HTTP/1.1 204 No Content
~~~

The first response has an **empty JSON array** body, the second has a **JSON null** body, and the third has **no body**. A Java DTO of type `List`, `Optional`, or a regular object can handle these three cases in three different ways. Pact consumer tests must express that distinction, because a mock returning empty data of the wrong kind can produce a false green test or cause the client to fail at runtime.

## 3. Choosing Error Code Groups Matching Consumer Behavior

An HTTP error code should only become an interaction in a pact when **the consumer has behavior depending on it**. The list below provides guidance and does not replace each API's specific contract.

| Status | Typical case | Consumer behavior to test |
| --- | --- | --- |
| **400 Bad Request** | Malformed payload, missing data per API rules | Show input error or record client programming error; do not retry blindly. |
| **401 Unauthorized** | No valid authentication credentials | Transition to auth flow or refresh token if mechanism permits; watch `WWW-Authenticate` header. |
| **403 Forbidden** | Authenticated identity but unauthorized to access | Report lack of permission; do not treat as “resource not found” by default. |
| **404 Not Found** | Queried SKU or reservation does not exist | Return “not found” result or appropriate business error message. |
| **409 Conflict** | Reservation conflicts with current inventory state | Allow user to adjust order or re-check stock. |
| **422 Unprocessable Content** | Syntactically valid payload whose content violates API rules | Display validation issues per the API's error schema. |
| **429 Too Many Requests** | Rate limit exceeded | Respect `Retry-After` when present and apply bounded retry/backoff. |
| **500 Internal Server Error** | Provider encountered an unexpected error | Do not turn into “no data”; display or log system error. |
| **503 Service Unavailable** | Provider unavailable, possibly temporary | Retry or fall back if operation is safe and policy exists. |

Do not force every provider to use the same status code for the same business rule; e.g., “insufficient stock” can be designed as 409 or 422. **Consumer tests use the exact published code** and must be updated intentionally when both sides agree to change the contract.

Distinguish **HTTP errors with a response** from **network failures receiving no response**. Timeouts, DNS failures, and connection refused are not HTTP 503. A Pact HTTP interaction can describe a 503 response; simulating timeouts, connection resets, or backoff typically needs separate resilience tests, which can use WireMock or an appropriate tool.

## 4. Designing an Error Body Stable Enough for the Consumer

Example GET for a non-existent SKU:

~~~http
GET /api/stocks/SKU-MISSING HTTP/1.1
Accept: application/json, application/problem+json
~~~

A structured error response:

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/stock-not-found",
  "title": "Stock not found",
  "status": 404,
  "code": "STOCK_NOT_FOUND",
  "detail": "Product with code SKU-MISSING was not found"
}
~~~

This is an example using the **Problem Details** style; `type`, `title`, `status`, and `detail` are defined in the Problem Details standard (RFC 9457), while **code** is an extension field agreed upon by the example API. Not every API uses `application/problem+json`; if the provider uses a custom error schema, test according to the agreed schema.

### Choosing matchers based on what the consumer depends on

| Element | Suggested rule | Why |
| --- | --- | --- |
| HTTP status 404 | Equality | Client needs to distinguish the “not found” error. |
| Content-Type | Agreed content type | Client needs to decode error body. |
| type | Committed URI value or format | Can serve as a stable problem-type identifier. |
| code | Equality `STOCK_NOT_FOUND` | Client branches on this business code. |
| title/detail | String; do not lock exact phrasing unless needed | Messages may change wording/language or add info. |
| status inside body | 404 if API commits to it and consumer uses it | Prevents error body from contradicting HTTP status. |

If the consumer only displays `detail`, knowing it is a string may suffice; do not force the provider to preserve every character of a translated message. If the consumer branches on `code`, a matcher checking only “`code` is a string” is **too loose** and can let bugs slip through.

Avoid putting stack traces, SQL queries, bearer tokens, personal information, or infrastructure details into fixtures and error bodies published as pact artifacts.

### Errors do not always have a body

Not every 404/403/500 response has to contain JSON. HTTP permits multiple error representations under status semantics; what decides is **whether the API commits to an error body**. If the contract specifies 404 without a body, the consumer must handle the status without attempting to deserialize JSON. If the contract specifies a standard error body, a 404 response missing a body can be an integration violation.

## 5. Identifying Provider State Before Writing the Pact

On the consumer side, the Pact mock server needs neither inventory-service nor a real database. However, **provider state** declares the precondition so provider verification later can set up reproducible fixtures.

| Interaction | Provider state | Expectation |
| --- | --- | --- |
| GET /api/stocks/SKU-MISSING | “SKU-MISSING does not exist” | 404 + error body per contract. |
| GET /api/stocks?warehouse=HCM-EMPTY | “Warehouse HCM-EMPTY has no SKUs” | 200 + empty JSON array. |
| DELETE /api/reservations/RSV-701 | “RSV-701 exists and can be canceled” | 204, no body. |
| GET /api/stocks/SKU-TEMP | “Inventory temporarily cannot serve requests” or suitable test condition | 503 + temporary error if API defines this contract. |

State names must describe the condition **before the request**, not repeat “provider returns 404”. When the provider verifier runs, the state handler is responsible for preparing records, deleting target data from the test database, or configuring simulated errors in the test system. Never delete shared real-environment data to construct scenarios.

With DELETE, avoid having a first interaction delete a reservation and leave a subsequent interaction without a valid state. Rebuild data or isolate transactions/fixtures for each interaction.

## 6. Pact Consumer Interaction for 404 Not Found

Example using Pact JVM JUnit 5 in a Java/Spring project. Dependency coordinates, imports, and specific APIs must match your project's Pact JVM version; the snippets below illustrate test organization.

~~~java
import au.com.dius.pact.consumer.dsl.PactDslJsonBody;
import au.com.dius.pact.consumer.dsl.PactDslWithProvider;
import au.com.dius.pact.consumer.Pact;
import au.com.dius.pact.core.model.RequestResponsePact;
import java.util.Map;

@Pact(consumer = "checkout-service", provider = "inventory-service")
RequestResponsePact missingStockPact(PactDslWithProvider builder) {
    return builder
        .given("SKU-MISSING does not exist")
        .uponReceiving("GET a non-existent SKU")
        .path("/api/stocks/SKU-MISSING")
        .method("GET")
        .willRespondWith()
        .status(404)
        .headers(Map.of("Content-Type", "application/problem+json"))
        .body(new PactDslJsonBody()
            .stringValue(
                "type",
                "https://api.example.test/problems/stock-not-found")
            .stringType("title", "Stock not found")
            .integerValue("status", 404)
            .stringValue("code", "STOCK_NOT_FOUND")
            .stringType(
                "detail",
                "Product with code SKU-MISSING was not found"))
        .toPact();
}
~~~

This interaction protects **status 404**, the JSON error format, and **code `STOCK_NOT_FOUND`**. In the consumer test, the mock server returns a concrete detail for the client to process. During provider verification, the type matchers on `title`/`detail` allow the provider to change wording without accidentally breaking the contract.

**What is commonly overlooked:** the interaction above **only describes the response**. To generate a trustworthy pact, a JUnit test must use **checkout-service's real HTTP client**, send the request to the Pact mock server, and verify the 404 handling behavior. Having only a `@Pact` method does not prove the consumer handles the error correctly.

## 7. Handling 404 as a Business Outcome in Spring RestClient

For the lookup API in the example, one application choice is returning **Optional.empty()** when the error code confirms the SKU does not exist. For 500/503 or unexpected errors, the client **must not return Optional.empty()**, because doing so would mask a provider outage as “data not found”.

DTOs for this scenario:

~~~java
public record StockResponse(String sku, int available, boolean backorder) {}

public record ApiProblem(
    String type,
    String title,
    int status,
    String code,
    String detail
) {}
~~~

An HTTP client can use **RestClient.exchange(...)** to inspect the status before decoding the body. This works well when 404 is a valid business outcome while 503 must enter the error flow:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.Optional;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

public final class InventoryClient {
    private final RestClient rest;
    private final ObjectMapper mapper;

    public InventoryClient(String baseUrl, ObjectMapper mapper) {
        this.rest = RestClient.builder().baseUrl(baseUrl).build();
        this.mapper = mapper;
    }

    public Optional<StockResponse> findStock(String sku) {
        return rest.get()
            .uri("/api/stocks/{sku}", sku)
            .accept(
                MediaType.APPLICATION_JSON,
                MediaType.parseMediaType("application/problem+json"))
            .exchange((request, response) -> {
                int status = response.getStatusCode().value();

                if (status == 200) {
                    StockResponse stock = mapper.readValue(
                        response.getBody(), StockResponse.class);
                    return Optional.of(stock);
                }

                if (status == 404) {
                    ApiProblem problem = mapper.readValue(
                        response.getBody(), ApiProblem.class);
                    if (!"STOCK_NOT_FOUND".equals(problem.code())) {
                        throw new IllegalStateException(
                            "Unexpected 404 problem code: " + problem.code());
                    }
                    return Optional.empty();
                }

                if (status == 503) {
                    throw new IllegalStateException(
                        "Inventory temporarily unavailable");
                }

                throw new IllegalStateException(
                    "Unexpected inventory HTTP status: " + status);
            });
    }
}
~~~

In a real application, you can replace `IllegalStateException` with a clear domain exception type (e.g., `InventoryUnavailableException`), or use a result type to pass error details up to the use-case layer. The snippet is intentionally short to highlight **404 → not-found result; 503 → system error**, along with how to read the error body.

If the application uses `RestClient` with **retrieve()**, remember that default behavior typically throws an exception on 4xx/5xx. In that case, use status handlers or catch the appropriate exception to handle errors. Using **exchange(...)** clarifies inspecting status and reading body at one point, avoiding 404 turning into an unexpected exception automatically.

**Important boundary:** the client here converts 404 to `Optional.empty` only when the 404 carries **code `STOCK_NOT_FOUND`** per contract. A 404 due to a wrong route, wrong gateway, or missing endpoint is a different error and should not silently be treated as a non-existent SKU.

## 8. JUnit 5: Testing the 404 Branch via Pact Mock Server

Place the `@Pact missingStockPact(...)` method above into the test class. JUnit 5 example:

~~~java
import au.com.dius.pact.consumer.MockServer;
import au.com.dius.pact.consumer.junit5.PactConsumerTestExt;
import au.com.dius.pact.consumer.junit5.PactTestFor;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;

import java.util.Optional;

import static org.junit.jupiter.api.Assertions.*;

@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "inventory-service")
class InventoryErrorPactTest {

    // Declare @Pact missingStockPact(...) here.

    @Test
    @PactTestFor(pactMethod = "missingStockPact")
    void missingSkuIsHandledProperly(MockServer mockServer) {
        InventoryClient client =
            new InventoryClient(mockServer.getUrl(), new ObjectMapper());

        Optional<StockResponse> result = client.findStock("SKU-MISSING");

        assertTrue(result.isEmpty());
    }
}
~~~

The Pact extension starts the mock server, the client sends a real HTTP request, the server verifies the request matches the interaction, and then returns 404 with the example error body. Asserting **isEmpty()** tests how the client converts the published error type into a “not found” outcome.

In practice, also write tests for the 200 case returning `StockResponse` and other errors so a buggy client implementation **always returning `Optional.empty()`** regardless of status does not slip through. A single error test only verifies the described branch.

Beyond asserting `Optional.empty`, a consumer may need to verify higher-layer use cases, such as ensuring the UI does not add a non-existent product to the cart. Contract tests typically focus on **the HTTP boundary and application mapping**, while UI/business flows can be tested at the appropriate layer.

## 9. Empty List Response: 200 OK with []

A list API may return:

~~~http
GET /api/stocks?warehouse=HCM-EMPTY HTTP/1.1
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

[]
~~~

This is **success with empty data**: do not treat it like 404 if the list contract specifies an empty result is valid. If the consumer displays a list, the expected outcome is an **empty `List`**, not an “API not found” exception.

The Pact DSL can describe the interaction:

~~~java
@Pact(consumer = "checkout-service", provider = "inventory-service")
RequestResponsePact emptyWarehousePact(PactDslWithProvider builder) {
    return builder
        .given("Warehouse HCM-EMPTY has no SKUs")
        .uponReceiving("GET stock list of an empty warehouse")
        .path("/api/stocks")
        .query("warehouse=HCM-EMPTY")
        .method("GET")
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body("[]")
        .toPact();
}
~~~

`body("[]")` provides an empty JSON array response specifically for the empty-warehouse scenario. In list interactions that contain items, matchers for element structure (e.g., `code` and `available` with proper types) are needed. Do not rely solely on a single empty interaction to claim the consumer handles all list cases.

### Consumer tests must not mistake empty for error

If the client uses `ObjectMapper` with a Java `List`, proper handling for the 200 response could look like:

~~~java
// Pseudocode for reading body after checking status == 200:
List<StockResponse> stocks = mapper.readValue(
    response.getBody(),
    new com.fasterxml.jackson.core.type.TypeReference<List<StockResponse>>() {});

assertTrue(stocks.isEmpty());
~~~

To hook this into a Pact test, use a real `InventoryClient` method such as **listStocks("HCM-EMPTY")** calling the endpoint via `mockServer.getUrl()`, then assert the returned list is empty. Do not read the body directly in the Pact test instead of calling the client if the goal is testing how the consumer deserializes.

If the API uses an envelope:

~~~json
{
  "items": [],
  "totalElements": 0,
  "hasNext": false
}
~~~

then switching to **[]** is a structural change, not two equivalent ways of returning empty. The Pact must describe the exact JSON shape the consumer reads.

## 10. 204 No Content: Success Without a Body

After canceling a reservation, the API may commit to:

~~~http
DELETE /api/reservations/RSV-701 HTTP/1.1
~~~

~~~http
HTTP/1.1 204 No Content
~~~

By HTTP semantics, **204 has no response content**. Returning 204 along with **{}**, **[]**, or **null** in the body is inconsistent with the status's meaning, even though those values are valid JSON.

Pact interaction:

~~~java
@Pact(consumer = "checkout-service", provider = "inventory-service")
RequestResponsePact cancelReservationPact(PactDslWithProvider builder) {
    return builder
        .given("RSV-701 exists and can be canceled")
        .uponReceiving("DELETE reservation succeeds with no body")
        .path("/api/reservations/RSV-701")
        .method("DELETE")
        .willRespondWith()
        .status(204)
        .toPact();
}
~~~

**Do not declare a JSON body or require `Content-Type: application/json`** for a 204 interaction. The consumer test should call the real delete method and assert it finishes cleanly upon receiving 204; never force the client to parse a non-existent object.

Handling example in Spring `RestClient`:

~~~java
public void cancelReservation(String id) {
    rest.delete()
        .uri("/api/reservations/{id}", id)
        .exchange((request, response) -> {
            int status = response.getStatusCode().value();
            if (status == 204) {
                return null; // Do not read body.
            }
            throw new IllegalStateException(
                "Cannot cancel reservation; HTTP " + status);
        });
}
~~~

This method illustrates an extension to `InventoryClient` above. Consumer test:

~~~java
@Test
@PactTestFor(pactMethod = "cancelReservationPact")
void cancelReservationNeedsNoBody(MockServer mockServer) {
    InventoryClient client =
        new InventoryClient(mockServer.getUrl(), new ObjectMapper());

    assertDoesNotThrow(() -> client.cancelReservation("RSV-701"));
}
~~~

In Java/Spring, real cancel APIs might return 200 with a body, 202 if processed asynchronously, or 404 when the reservation does not exist. **Do not assume every DELETE returns 204**; what gets tested is the agreed contract. With 204, the client may still read the status and relevant headers, but should not deserialize a JSON body.

### Limitations of testing body emptiness

A Pact interaction declaring only status 204 and omitting a body expresses a contract-level expectation. If the team needs strict checks ensuring the provider emits zero content bytes or avoids headers violating HTTP semantics, add direct HTTP tests on the provider. Rely on the matching behavior of your Pact version; do not assume every library treats an omitted body field identically.

## 11. 503, 429 Errors and Retry Policies: Do Not Turn into “Not Found”

Suppose inventory-service returns:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Retry-After: 3

{
  "type": "https://api.example.test/problems/unavailable",
  "title": "Inventory temporarily unavailable",
  "status": 503,
  "code": "INVENTORY_UNAVAILABLE"
}
~~~

A Pact interaction can check **503**, the error code, and `Retry-After` if the consumer depends on that information. The consumer must translate this response into a temporary error or controlled retry mechanism; **do not return `Optional.empty()`** like `404 STOCK_NOT_FOUND`.

Whether to retry depends on the HTTP method, idempotency, idempotency key on POST, retry limits, backoff, and request time budget. Never automatically retry every operation simply because a 5xx arrived. For 429, `Retry-After` may also be used by the API to indicate wait duration; the consumer must handle it per the defined policy.

Example testing the error classification branch:

~~~java
@Test
@PactTestFor(pactMethod = "temporarilyUnavailablePact")
void provider503IsNotTreatedAsMissingSku(MockServer mockServer) {
    InventoryClient client =
        new InventoryClient(mockServer.getUrl(), new ObjectMapper());

    assertThrows(
        IllegalStateException.class,
        () -> client.findStock("SKU-TEMP"));
}
~~~

This test needs an **`@Pact temporarilyUnavailablePact(...)`** method describing the `GET /api/stocks/SKU-TEMP` request and `503` response, with API-accurate status/headers/body. In a real project, assert a **specialized exception type** to distinguish “temporarily unavailable” from JSON parse errors or programming bugs. The example above only illustrates the contrast with `Optional.empty()`.

**Scope of Pact:** verifies HTTP error responses and consumer status/body handling. Properties like waiting exactly 3 seconds, jitter, multiple retries, timeouts, circuit breakers, or connection faults generally need supplementary tests using appropriate time/network simulation tools.

## 12. Null, Missing Fields, and Empty Bodies: Deserialization Traps

Consider three ways a list endpoint might respond:

~~~json
{"items":[]}
~~~

~~~json
{"items":null}
~~~

~~~json
{}
~~~

All three responses may leave the UI showing zero items, yet they **differ structurally**:

- **`items = []`**: field is present, an empty array; iteration is generally safe.
- **`items = null`**: field is present with null value; loops can throw `NullPointerException` if the consumer does not check.
- **`items` absent**: field does not exist; mapper may assign null or use defaults depending on configuration.

Similarly, **HTTP 200 with an empty body** differs from **HTTP 200 with JSON literal `null`**. A parser like `ObjectMapper.readValue` should not be invoked on an empty body if the client needs to guard against that case. If the contract specifies 200 always has a JSON body, an empty 200 response is an anomaly that must be caught.

For numbers and booleans:

~~~json
{"available":0,"backorder":false}
~~~

differs from:

~~~json
{"available":"0","backorder":"false"}
~~~

A client might accidentally rely on Jackson's type coercion. Contract testing should assert the agreed JSON types rather than leaving it up to random serializer/deserializer coercion.

### Handling Optional does not mean nullable

**`Optional.empty()` in Java is a consumer representation choice**, not a JSON data type sent by the provider. One API may choose 404 to represent not found, and the client maps 404 to `Optional.empty()`. Another API may return 200 with a different schema, and the client must follow that API's contract.

Do not write a blanket rule “every response without data becomes `Optional.empty()`”, because doing so merges 500/503 errors and schema violations into normal outcomes.

## 13. Keeping Contracts Strict Enough Without Locking Dynamic Data

Common mistakes when selecting matchers:

| Way of writing | Problem | Better choice |
| --- | --- | --- |
| Every error code just needs to be a string | Consumer may not understand a new code. | Equality or the set of codes consumer supports in the scenario. |
| Detail must equal exact sample sentence | Valid rewording breaks the test. | Type matcher for detail if consumer only displays it. |
| 404 treated as generic success for all GETs | Can mask calls to wrong endpoints. | Distinguish 404 by resource type, error code, and specific request. |
| 200 [] and 204 treated as one response | Loses difference between JSON array and absent body. | Create interactions matching each endpoint's exact semantics. |
| 503 mapped to an empty list | Masks outage as “out of stock”. | Retry/fallback or report a separate controlled error. |
| Provider tests always share one database state | Tests may skip missing/empty-data scenarios. | Build dedicated provider states per interaction. |
| Copying full error body into equality checks | Overly strict on timestamps, trace IDs, dynamic detail. | Lock critical code/status, use type/format for dynamic fields. |

An error response may contain **requestId** or **traceId** for observability. If the consumer only logs it, check type/format rather than forcing the provider to always emit the same ID. If the consumer uses a field for business branching, describe that dependency explicitly.

## 14. Provider Verification for Error Interactions

After the consumer test creates the pact, provider verification must verify the **real inventory-service** in each state:

~~~text
Consumer:
checkout-service --> Pact mock server
         |               |
         |               +--> 404 problem JSON
         |               +--> 200 []
         |               +--> 204 no content
         |
         +--> pact file

Provider:
Pact verifier --> real inventory-service --> real response
      |
      +--> setup state missing SKU / empty warehouse / existing reservation
      +--> match response per interaction
~~~

In a Spring Boot application, provider states can be set up using repositories, fixtures, transactions, or a dedicated test database. Key principles:

1. **Independence:** the 404 interaction's state does not depend on a 200 interaction running before it.
2. **Reproducibility:** the same state yields the described behavior, not relying on mutating data in a shared environment.
3. **Boundedness:** resetting fixtures never deletes production data or shared databases.
4. **Appropriate status:** do not treat a 500 response as a valid contract result if the provider failed to boot or a test dependency crashed.
5. **Testing the real artifact:** the Pact verifier calls inventory-service's endpoint, never a stub mocking the provider itself.

If the provider returns 404 because **no route exists** or **the gateway cannot find the endpoint** while Pact requires `404 STOCK_NOT_FOUND` with a defined body, that response fails to satisfy the defined error schema. That is why checking error code/body as well is more useful than checking status 404 alone.

## 15. Spring Cloud Contract and WireMock on the Same Topic

With **Spring Cloud Contract (SCC)**, teams can describe an error interaction in the contract DSL, then generate provider tests and consumer stubs. Illustrative example:

~~~groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    name 'stock_not_found'
    request {
        method 'GET'
        url '/api/stocks/SKU-MISSING'
    }
    response {
        status 404
        headers {
            contentType('application/problem+json')
        }
        body(
            type: 'https://api.example.test/problems/stock-not-found',
            title: 'Stock not found',
            status: 404,
            code: 'STOCK_NOT_FOUND',
            detail: 'Product with code SKU-MISSING was not found'
        )
        bodyMatchers {
            jsonPath('$.code', byEquality())
            jsonPath('$.status', byEquality())
            jsonPath('$.detail', byType())
        }
    }
}
~~~

SCC can generate stubs that **WireMock/Stub Runner** serves for consumer tests. Provider-side generated tests check real responses against the published contract. In the **Pact** approach, the consumer runs the **Pact mock server** to produce a pact file, and then provider verification reads the pact. Both tools have different artifact and DSL mechanisms; do not assume a hand-written WireMock stub automatically generates a pact file or creates verification results in Pact Broker.

For a 204 response in SCC, the contract should specify status 204 and **declare no JSON body**. For a 200 empty list response, the body must be an empty JSON array or envelope matching the API. The SCC examples illustrate equivalent reasoning; in practice, check your project's DSL version and test generator.

## 16. Bringing Error Paths into CI/CD and Pact Broker

Workflow with Pact:

1. **Consumer CI:** run tests for 200, 404, 204, and the errors the consumer actually handles; generate the pact artifact, tag with consumer version/commit and branch, and publish to **Pact Broker**.
2. **Provider CI:** fetch pacts to verify, set up independent provider states, verify the real inventory-service, and publish results by provider version.
3. **Deployment gate:** check with **can-i-deploy** whether versions planned for deployment have sufficient compatibility evidence for the target environment.
4. **Monitoring changes:** when changing status, error code, content type, body shape, or no-content policies, update contracts and re-run affected sides.

Example: checkout-service version A understands 404 with code `STOCK_NOT_FOUND`. Provider version B changes the response to 200 with a null body. Even though the final screen might still display “not found”, **the HTTP interaction changed**. Consumer version A may still expect 404 and fail parsing null, requiring verification and explicit alignment before deploying.

A green consumer test against the Pact mock server **does not prove provider B is compatible**. The Broker manages contracts and verification results; it does not automatically verify every provider build if the provider pipeline has not run.

**Versions matter:** a verification result on provider B does not implicitly guarantee provider C or the version running in production behaves like B. Specific version data is needed for every artifact and deployment.

## 17. Diagnosing Failing and False-Green Tests

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Pact mock server does not match 404 interaction | Wrong method/path/query/header or client not called. | Inspect actual request, match contract request. |
| Client throws unexpected exception on 404 | Using `retrieve()` with default handler, or failing to parse error body per schema. | Design status handler or use `exchange` to handle error types properly. |
| 204 test fails JSON parsing | Client calls deserializer despite no body. | Check status first; 204 branch skips reading JSON body. |
| 200 [] test returns null instead of empty list | Wrong DTO/mapping or fallback logic. | Protect shape in contract and assert list is genuinely empty. |
| 503 test returns `Optional.empty` | Client collapses all errors into “not found”. | Classify temporary errors into a distinct exception/result. |
| Provider verification 404 fails | Provider state didn't delete SKU, different route, mismatched code/body. | Inspect fixtures and specific status/header/body mismatches. |
| Consumer Pact test green yet integration fails | Pact doesn't cover error branch, or provider hasn't verified new pact. | Add meaningful interactions; inspect CI/Broker/versions. |
| Suite passes or fails flakily when run together | Provider state, test data, or mock leaks across runs. | Isolate data and avoid execution-order dependencies. |

When spotting a mismatch, never loosen matchers to “any 4xx status” or “error code any string” just to turn the test green. Ask how the consumer **actually handles errors differently**, and keep the corresponding conditions in the contract.

## 18. Practice Exercise

Suppose checkout-service calls the reservation creation API:

~~~http
POST /api/reservations HTTP/1.1
Content-Type: application/json

{"sku":"SKU-123","quantity":2}
~~~

Valid states per the example API design:

| State | Response | checkout-service behavior |
| --- | --- | --- |
| SKU-123 has sufficient stock | **201 Created** and reservation body | Proceed with checkout flow. |
| SKU-123 lacks stock | **409 Conflict**, code `OUT_OF_STOCK` | Let user adjust quantity. |
| SKU-123 does not exist | **404 Not Found**, code `STOCK_NOT_FOUND` | Report invalid SKU, do not proceed with checkout. |
| Inventory temporarily unavailable | **503 Service Unavailable** | Return temporary error or safe retry per policy. |

Answer for yourself:

1. For the 409 case, which request, status, header, and body elements must the consumer protect with Pact?
2. If the error `detail` changes from “Insufficient stock” to “Product out of stock”, should the test fail?
3. If `code` changes from `OUT_OF_STOCK` to `STOCK_NOT_FOUND`, which branch could the consumer mishandle?
4. If the client turns 503 into “product does not exist”, what is the business risk?
5. If `DELETE /api/reservations/RSV-701` succeeds with 204, should the client expect JSON `{"ok":true}`?
6. If `GET /api/reservations?owner=U-1` returns **200 with []**, should the consumer interpret it as a system error or a valid empty list?

**Reference answers:** (1) Describe POST and appropriate body, 409 with error code `OUT_OF_STOCK`. (2) No, if the consumer only needs `detail` as a string. (3) The consumer could report the wrong reason or skip the quantity-adjustment action. (4) Masks an outage, makes wrong business decisions, and skips retries when appropriate. (5) No, 204 has no body. (6) An empty list is a success if it matches that endpoint's contract.

### Advanced exercise: spotting an overly loose contract

A test asserts only that the status code is in the 400–599 range and the body has a `message` string field. Try passing **404 STOCK_NOT_FOUND**, **409 OUT_OF_STOCK**, and **503 INVENTORY_UNAVAILABLE** through that same matcher. All three pass, yet checkout handles those three scenarios differently. Write **three separate interactions** or sufficiently precise matchers to properly protect each branch the consumer uses.

## 19. Checklist Before Finishing a Consumer Error Contract

- [ ] Clearly distinguished between resource not found, empty list, and bodyless operations.
- [ ] Each interaction has a concrete, constructible, isolated provider state for provider verification.
- [ ] Tests use the real Java/Spring HTTP client pointed at the Pact mock server URL.
- [ ] Status and `Content-Type` are described according to consumer needs.
- [ ] Error codes used for branching are matched strictly; dynamic details have appropriate matchers.
- [ ] Client does not attempt to deserialize JSON when the response commits to no body.
- [ ] Distinguished JSON `[]`, `{}`, `null`, missing fields, and empty bodies.
- [ ] Business 404 is distinguished from 404 caused by wrong routes/gateways.
- [ ] 500/503 are never silently converted into “no data”.
- [ ] 429/503 branches have separate, safe, bounded retry policies when needed.
- [ ] Tests exist for every error branch the consumer actually handles, beyond the happy path.
- [ ] Pact artifact is generated from passing tests and published with consumer version/branch.
- [ ] Provider verification runs against the real provider and records results by provider version.

## 20. Key Takeaways

**Error codes and empty-data responses must be tested as interactions with distinct semantics.** A 404 for a non-existent SKU, 200 with an empty list, 204 with no response content, and 503 temporarily unavailable lead to **different consumer behaviors**. Never collapse them all into null, `Optional.empty`, or one generic error.

With Pact JVM, the consumer defines **request, provider state, status, headers, body, and matching rules**, calls the real HTTP client via the Pact mock server, and asserts the handling branch. Pact files are generated from tested interactions; provider verification proves whether the real provider satisfies them. Combine Pact Broker version management and CI/CD gates to catch integration-breaking changes before deployment.