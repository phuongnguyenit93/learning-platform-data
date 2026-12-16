# Status, Headers, Content Type, and Response Body

> **Chapter:** HTTP and Spring MVC  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — learn to design integration tests to verify real interactions across APIs, services, databases, messaging, and external dependencies. Lessons use JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to keep test suites stable in CI.

## Learning Objectives

After this lesson, you will be able to:

1. Identify **status, headers, content type, and response body** as four facets of the same HTTP contract.
2. Select and assert specific status codes by business meaning without lumping all 2xx or 4xx codes together.
3. Verify headers such as `Location`, `Cache-Control`, `ETag`, `WWW-Authenticate`, `Retry-After`, and correlation IDs when part of the API contract.
4. Distinguish request `Content-Type` from `Accept`, and know when to assert `application/json` vs. `application/problem+json`.
5. Assert JSON bodies by schema, data types, values, lists, and relationships between fields; avoid relying on JSON key order or dynamically generated IDs.
6. Write Spring MVC/JUnit tests via `MockMvc` and real HTTP tests with `@SpringBootTest(RANDOM_PORT)`, reconciling against committed data on PostgreSQL Testcontainers.
7. Design error cases, fixtures, and cleanup that stay reliable when CI reruns or executes in parallel.

## 1. An HTTP response makes multiple promises to the client

Suppose a retail system exposes the endpoint:

```http
POST /orders HTTP/1.1
Host: localhost
Content-Type: application/json
Accept: application/json
Idempotency-Key: 4e4ca4dc-a679-42de-a8ab-a76a91c6c8f6
X-Correlation-Id: it-order-001

{"sku":"BOOK-1","quantity":2}
```

The application creates an order and returns:

```http
HTTP/1.1 201 Created
Location: /orders/64a36d4a-b701-47cd-9021-c922ecddfd25
Content-Type: application/json
Cache-Control: no-store
X-Correlation-Id: it-order-001

{
  "orderId": "64a36d4a-b701-47cd-9021-c922ecddfd25",
  "sku": "BOOK-1",
  "quantity": 2,
  "status": "CREATED"
}
```

This is the **illustrative contract** for the application in this lesson, not a default format returned by every Spring MVC controller. There are four check groups:

| Part | Question the test must answer | Example |
| --- | --- | --- |
| **Status** | How is the outcome classified at the HTTP layer? | `201 Created` |
| **Headers** | What metadata does the client need for tracing, caching, or resource access? | `Location`, `Cache-Control`, `X-Correlation-Id` |
| **Content type** | Which media type represents the body? | `application/json` |
| **Body** | Are the business fields and values accurate? | `orderId`, `sku`, `quantity`, `status` |

A response with HTTP 201 whose `Location` points to the wrong ID still violates the contract. A response with valid JSON that returns status 202 instead of 201 can mislead the client into thinking the operation is incomplete. A response satisfying all four parts while the database fails to commit the order still **fails to prove integration behavior**.

**Rule:** Assert all four facets of the HTTP contract, then check state beyond DB, broker, or provider boundaries when the scenario requires it.

## 2. Status codes: more precise than "success or failure"

### 2.1. Common status matrix

| Status | Common meaning | What to verify |
| --- | --- | --- |
| `200 OK` | Request succeeded; may return a representation | `GET` returns JSON with accurate data |
| `201 Created` | Resource created | `Location` matches ID; data is actually persisted |
| `202 Accepted` | Work accepted, may not be finished yet | Tracking/operation ID; state converges per contract |
| `204 No Content` | Succeeded, no body | Empty body; do not expect JSON |
| `304 Not Modified` | Representation unchanged relative to validator | `ETag`/`If-None-Match`; empty body |
| `400 Bad Request` | Malformed request or invalid input per contract | Safe error response; no side effects |
| `401 Unauthorized` | Missing valid authentication | Security chain; `WWW-Authenticate` when applicable |
| `403 Forbidden` | Permission denied | Response matches policy; no data leaked |
| `404 Not Found` | Resource not found or existence undisclosed | Does not leak other users' information |
| `409 Conflict` | Conflicts with current state | Version, business uniqueness, or idempotency conflict |
| `415 Unsupported Media Type` | Request media type unsupported | `text/plain` payload sent to JSON-only API |
| `422 Unprocessable Content` | Content understood but unprocessable per rules | Use only when contract picks 422 |
| `429 Too Many Requests` | Rate limit exceeded | `Retry-After` if policy publishes it |
| `500 Internal Server Error` | Server error without specialized representation | No stack trace/secrets leaked |
| `503 Service Unavailable` | Service temporarily unable to serve | Safe response, retry policy if applicable |

Codes 400, 409, and 422 are easily mixed up. For instance, an ordering API might choose:

- `400` when `quantity=0` violates validation.
- `409` when ordering exceeds stock or an idempotency key is reused with a different payload.
- `422` when JSON syntax is valid but business rules disallow processing, if that is the published contract.

There is no universal mandate that **every** out-of-stock error must be 409. What must stay consistent is the mapping from **business scenario** to **published response**.

### 2.2. `201` vs. `202`

`201 Created` should only be used once a resource has been created under the API's semantics. Conversely, `202 Accepted` does not claim the asynchronous work is finished:

```http
HTTP/1.1 202 Accepted
Location: /operations/op-8f1a
Content-Type: application/json

{"operationId":"op-8f1a","state":"PENDING"}
```

With 202, tests should:

1. Assert 202 and tracking details, if provided by the API.
2. Then verify operation state or downstream side effects using bounded polling.
3. Distinguish a valid PENDING state from a terminal FAILED state.

HTTP 202 **does not prove** the Kafka consumer finished processing or the payment provider confirmed. Likewise, receiving 201 does not exempt you from checking transaction/DB state when that is the test goal.

### 2.3. Statuses without a body

For 204 and 304, do not write assertions expecting `{}` or a JSON DTO. Example:

```java
mvc.perform(delete("/orders/{id}", orderId))
    .andExpect(status().isNoContent())
    .andExpect(content().string(""));
```

This snippet is only valid when the `DELETE` contract returns 204 and the test prepared auth/fixtures. Do not require `Content-Type: application/json` for a response with no representation body.

## 3. Headers: metadata can be a required part of the contract

HTTP header names are **case-insensitive**. Tests should use `HttpHeaders`, `MockMvcResultMatchers.header()`, or response objects rather than raw HTTP string matching with fixed line order.

### 3.1. Which headers are worth asserting?

| Header | Role | Suitable assertion |
| --- | --- | --- |
| `Location` | URI of new resource or job status | Matches actual ID in body and resource |
| `Content-Type` | Media type of body | Matches contract |
| `Cache-Control` | Caching directive | `no-store` when sensitive responses require it |
| `ETag` | Representation validator | Conditional request yields 304 when appropriate |
| `Retry-After` | Retry guidance, common on 429/503 | Valid format and policy-compliant value |
| `WWW-Authenticate` | HTTP auth challenge | Scheme/challenge matches policy on 401 |
| `Vary` | Indicates request headers affecting representation | `Accept` when content negotiation/caching needs it |
| `X-Correlation-Id` / `traceparent` | Request tracing across services | Value/format follows convention |

Do not assert exact `Date`, `Server`, `Connection`, or `Content-Length` just because they show up locally. They can change across web servers, proxies, compression, streaming, and CI. Constrain only headers that **clients or policies** actually rely on.

### 3.2. `Location` must agree with the body

A test should not hardcode a server-generated UUID. From `MvcResult`, parse JSON and compare the header:

```java
MvcResult result = mvc.perform(post("/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .content(requestJson))
    .andExpect(status().isCreated())
    .andExpect(header().exists("Location"))
    .andReturn();

String orderId = objectMapper.readTree(
        result.getResponse().getContentAsString())
        .path("orderId").asText();

assertThat(result.getResponse().getHeader("Location"))
        .isEqualTo("/orders/" + orderId);
```

This snippet assumes the controller returns a **relative Location**. Absolute URIs can also be valid. If the API returns an absolute URI, parse it with `URI` and compare path/host per contract rather than using an invalid relative comparison.

### 3.3. Multi-valued headers

`Set-Cookie` or other headers can carry multiple values. `getFirst("Set-Cookie")` reads only the first value, which is insufficient if the test must verify two cookies. Use list-reading APIs or appropriate cookie matchers; do not assume header ordering is always stable.

### 3.4. Do not expose internal information

On 4xx/5xx errors, never echo `Authorization`, private keys, passwords, or stack traces into headers or bodies. When debugging tests, log only correlation IDs, dependency types, statuses, and redacted details.

## 4. Content-Type and Accept: two opposite directions

- **`Content-Type` on request:** media type of the content the client **sends** to the server.
- **`Accept` on request:** media type the client wants to **receive** back.
- **`Content-Type` on response:** media type of the content the server actually **returns**.

```http
POST /orders HTTP/1.1
Content-Type: application/json
Accept: application/json

{"sku":"BOOK-1","quantity":2}
```

If an endpoint only accepts JSON and the client sends plain text, Spring MVC may return 415:

```java
mvc.perform(post("/orders")
        .contentType(MediaType.TEXT_PLAIN)
        .content("sku=BOOK-1&quantity=2"))
    .andExpect(status().isUnsupportedMediaType());
```

This assumes the controller has a `consumes` mapping or corresponding converter; security and required headers must be prepared so the request actually reaches media-type evaluation.

If an endpoint only produces JSON, an `Accept: application/xml` request can result in 406:

```java
mvc.perform(get("/orders/{id}", orderId)
        .accept(MediaType.APPLICATION_XML))
    .andExpect(status().isNotAcceptable());
```

This is **not** a guaranteed outcome for every Spring MVC endpoint. It depends on `produces`, message converters, and negotiation policy. If the API supports XML, the expected result differs.

### 4.1. `application/json` or `application/problem+json`?

A successful response may be `application/json`. An error response following Problem Details may be `application/problem+json`. Both contain JSON data, yet their **media types differ**.

```java
// When only a JSON-compatible media type is needed:
.andExpect(content().contentTypeCompatibleWith(
        MediaType.APPLICATION_JSON))

// When the error contract explicitly requires Problem Details:
.andExpect(content().contentType(
        MediaType.APPLICATION_PROBLEM_JSON))
```

`contentTypeCompatibleWith` often avoids brittle failures caused by charset or media-type parameters when permitted. However, if the contract requires an exact versioned media type, vendor subtype, or Problem JSON, assert it strictly instead of relaxing the check.

### 4.2. Do not infer media type from the URL suffix

An endpoint `/orders/123` is not implicitly JSON. Spring uses `produces`, converters, and `Accept`. A valid JSON body served with `text/html` can still break clients; tests should verify both `Content-Type` and body structure together.

## 5. Response body: assert meaning, do not compare verbatim JSON strings

A JSON body may include:

- **Required fields:** `orderId`, `status`.
- **Conditional fields:** `trackingUrl` when order is PENDING.
- **Optional fields:** `description`, `metadata`.
- **Collections:** whether `items` is ordered or unordered.
- **Numbers:** integer quantities, decimal currency, aggregate version.
- **Timestamps:** ISO-8601, timezone, and precision per contract.
- **Null/missing:** `"trackingUrl":null` is not the same as omitting `trackingUrl`.

### 5.1. JsonPath for key fields

```java
mvc.perform(get("/orders/{id}", orderId)
        .accept(MediaType.APPLICATION_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(
            MediaType.APPLICATION_JSON))
    .andExpect(jsonPath("$.orderId").value(orderId.toString()))
    .andExpect(jsonPath("$.status").value("CREATED"))
    .andExpect(jsonPath("$.quantity").value(2))
    .andExpect(jsonPath("$.items").isArray());
```

This is a pattern for an endpoint containing an `items` array. If the contract omits that field, real tests must drop that assertion. Do not invent fake requirements in tests just to reuse a matcher.

### 5.2. Null vs. absent fields

```json
{"status":"CREATED"}
```

differs from:

```json
{"status":"CREATED","trackingUrl":null}
```

If the contract requires the field **not to appear**, `jsonPath("$.trackingUrl").doesNotExist()` is one option where appropriate. If it requires the field **to be present with a null value**, read a `JsonNode` to check precisely:

```java
JsonNode json = objectMapper.readTree(responseJson);
assertThat(json.has("trackingUrl")).isTrue();
assertThat(json.get("trackingUrl").isNull()).isTrue();
```

Do not assume an `exists()` matcher always distinguishes null from missing across all semantics and versions.

### 5.3. Dynamically generated IDs and timestamps

Do not compare `orderId` against a fixed UUID if the server generates new IDs. Instead:

```java
UUID id = UUID.fromString(body.path("orderId").asText());
assertThat(location).isEqualTo("/orders/" + id);
// Then read DB state by id/requestKey.
```

For timestamps, verify format and business-relevant time relationships; avoid nanosecond-exact comparisons or relying on the CI machine's timezone. For currency, prefer `BigDecimal` and published rounding rules over direct `double` comparisons.

### 5.4. Arrays and ordering

If `items` are sorted by `position`, assert the order. If a tag set defines no ordering, assert contents as a set rather than relying on natural database order. Response body tests must verify **the contract**, not accidental serialization behavior of a library version.

## 6. Turning a contract into a test matrix

Suppose the Order API specifies:

- `POST /orders` with `Idempotency-Key`; success returns 201, Location, and JSON.
- Invalid input returns 400 with `application/problem+json`.
- Reusing a key with a different payload returns 409.
- `GET /orders/{id}` returns 200 if found, 404 if not found.
- Successful `DELETE` returns 204.
- Background workflows may return 202 if not yet complete.

| Case | Input | Status | Headers and type | Body, side effects |
| --- | --- | --- | --- | --- |
| H01 | Valid POST, new key | 201 | Location matches ID, JSON | CREATED, exactly one order row |
| H02 | POST quantity equals 0 | 400 | Problem JSON per config | Field error, no row created |
| H03 | Replay same key and identical payload | E.g. 200 per contract | JSON | Existing ID, no duplicate write |
| H04 | Old key with different payload | 409 | Problem JSON | Existing order unchanged |
| H05 | GET existing ID | 200 | JSON | Representation matches database |
| H06 | GET nonexistent ID | 404 | Error format per contract | No internal details leaked |
| H07 | Successful DELETE | 204 | Does not require JSON type | Empty body; DB per contract |
| H08 | POST text/plain to JSON-only API | 415 | Error format per config | No data written |
| H09 | GET unsupported Accept | Possibly 406 | Negotiation policy | Does not return unacceptable type |
| H10 | Payment service temporarily fails | Per contract, e.g. 503 | Retry-After if any | Does not pretend payment succeeded |
| H11 | Accepted for async processing | 202 | Tracking URI if any | operationId, eventually converges |

The statuses in H03 and H09 **are assumptions of the example**, not defaults for every API. Tests should derive from the agreed contract.

## 7. JUnit + MockMvc + PostgreSQL Testcontainers: checking all four parts and DB

### 7.1. Assumptions for the example to be meaningful

A Spring Boot 3.1+/Spring MVC application has:

- `POST /orders` accepting JSON `sku` and `quantity`, plus headers `Idempotency-Key` and `X-Correlation-Id`.
- On success, returns 201, `Location: /orders/{orderId}`, `Content-Type: application/json`, echoes correlation header, body `orderId/sku/quantity/status`.
- PostgreSQL stores `orders(id UUID, request_key UUID, sku VARCHAR, quantity INT, status VARCHAR)`.
- Schema has been migrated; real controller/service/repository; no mandatory external dependencies in this scenario.
- If security is enabled, the test supplies authentication/CSRF per policy.

This is an **illustrative assumed schema/contract**, not code you can paste into any repository and run immediately.

### 7.2. Test class verifying response and post-processing state

```java
import java.util.UUID;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@Testcontainers
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.MOCK)
@AutoConfigureMockMvc
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class OrderHttpContractIT {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;
    @Autowired ObjectMapper objectMapper;

    @Test
    void createOrderReturnsConsistentStatusHeadersAndBody()
            throws Exception {
        UUID requestKey = UUID.randomUUID();
        String correlationId = "it-" + UUID.randomUUID();
        String sku = "SKU-" + UUID.randomUUID();

        try {
            MvcResult result = mvc.perform(post("/orders")
                    .contentType(MediaType.APPLICATION_JSON)
                    .accept(MediaType.APPLICATION_JSON)
                    .header("Idempotency-Key", requestKey.toString())
                    .header("X-Correlation-Id", correlationId)
                    .content("""
                            {"sku":"%s","quantity":2}
                            """.formatted(sku)))
                .andExpect(status().isCreated())
                .andExpect(header().exists("Location"))
                .andExpect(header().string(
                        "X-Correlation-Id", correlationId))
                .andExpect(content().contentTypeCompatibleWith(
                        MediaType.APPLICATION_JSON))
                .andExpect(jsonPath("$.sku").value(sku))
                .andExpect(jsonPath("$.quantity").value(2))
                .andExpect(jsonPath("$.status").value("CREATED"))
                .andExpect(jsonPath("$.orderId").isString())
                .andReturn();

            JsonNode body = objectMapper.readTree(
                    result.getResponse().getContentAsString());
            UUID orderId = UUID.fromString(
                    body.path("orderId").asText());

            assertThat(result.getResponse().getHeader("Location"))
                    .isEqualTo("/orders/" + orderId);

            Integer rows = jdbc.queryForObject("""
                    SELECT COUNT(*) FROM orders
                    WHERE id = ? AND request_key = ?
                      AND sku = ? AND quantity = 2
                      AND status = 'CREATED'
                    """, Integer.class, orderId, requestKey, sku);
            assertThat(rows).isEqualTo(1);
        } finally {
            // Clean up data for this request; expand if schema has FKs/outbox.
            jdbc.update(
                    "DELETE FROM orders WHERE request_key = ?",
                    requestKey);
        }
    }
}
```

### 7.3. What did the test above prove?

1. The request passed through Spring MVC handler mapping, JSON binding, the controller, and the real loaded beans.
2. Response status, Location, correlation header, Content-Type, and body match the contract.
3. Location points to the exact ID in the body, not a hardcoded ID.
4. PostgreSQL Testcontainers holds the row matching the returned ID/request key/SKU.

**Unverified boundaries:** MockMvc does not open an HTTP listening socket. This test also does not prove Kafka received an event, an external payment provider processed anything, TLS/gateway behavior, or browser CORS enforcement.

### 7.4. Be careful with transactions

The snippet intentionally **omits** `@Transactional` on the JUnit method. In synchronous MockMvc, a test transaction can wrap service operations and roll back at the end of the method, causing the test to read uncommitted data. While useful for some goals, it does not prove post-commit behavior. When real HTTP/commit boundaries are needed, add a `RANDOM_PORT` test with explicit cleanup.

## 8. Verifying the same contract over a real HTTP server

`@SpringBootTest(webEnvironment = RANDOM_PORT)` boots the server on a random port. `TestRestTemplate` sends a real HTTP request; the code below is the **body of a test method**, assuming the class declares a PostgreSQL container via `@ServiceConnection` and injects `http`/`jdbc`:

```java
String sku = "SKU-" + UUID.randomUUID();
UUID requestKey = UUID.randomUUID();
String correlationId = "it-" + UUID.randomUUID();

HttpHeaders headers = new HttpHeaders();
headers.setContentType(MediaType.APPLICATION_JSON);
headers.setAccept(java.util.List.of(MediaType.APPLICATION_JSON));
headers.set("Idempotency-Key", requestKey.toString());
headers.set("X-Correlation-Id", correlationId);

HttpEntity<Map<String, Object>> request = new HttpEntity<>(
        Map.of("sku", sku, "quantity", 2), headers);

try {
    ResponseEntity<Map> response = http.postForEntity(
            "/orders", request, Map.class);

    assertThat(response.getStatusCode())
            .isEqualTo(HttpStatus.CREATED);
    assertThat(response.getHeaders().getContentType())
            .isNotNull();
    assertThat(response.getHeaders().getContentType()
            .isCompatibleWith(MediaType.APPLICATION_JSON)).isTrue();
    assertThat(response.getHeaders().getFirst("X-Correlation-Id"))
            .isEqualTo(correlationId);

    assertThat(response.getBody()).isNotNull();
    UUID id = UUID.fromString(
            (String) response.getBody().get("orderId"));

    URI location = response.getHeaders().getLocation();
    assertThat(location).isNotNull();
    assertThat(location.getPath()).isEqualTo("/orders/" + id);

    Integer rows = jdbc.queryForObject("""
            SELECT COUNT(*) FROM orders
            WHERE id = ? AND request_key = ? AND sku = ?
            """, Integer.class, id, requestKey, sku);
    assertThat(rows).isEqualTo(1);
} finally {
    jdbc.update("DELETE FROM orders WHERE request_key = ?",
            requestKey);
}
```

Required imports in the class: `Map`, `UUID`, `URI`, `HttpHeaders`, `MediaType`, `HttpEntity`, `HttpStatus`, `ResponseEntity`, and AssertJ. Data, endpoints, schema, and security contract must match the application.

### 8.1. How do MockMvc and RANDOM_PORT differ?

| Criterion | MockMvc | RANDOM_PORT with HTTP client |
| --- | --- | --- |
| Spring MVC binding/validation | Yes | Yes |
| Real controller/service/repository | Yes, when context has real beans | Yes, when context has real beans |
| Checking status/headers/type/body | Yes | Yes |
| HTTP socket/server connector | No | **Yes** |
| Test transaction can wrap synchronous request | Possible | Does not automatically wrap server thread |
| PostgreSQL Testcontainers | Yes | Yes |
| Browser, gateway, production TLS | Not automatically proved | Not automatically proved |

### 8.2. Cleanup after real HTTP

With `RANDOM_PORT`, the server's transaction runs on a different thread. `@Transactional` on the JUnit method **does not roll back** data committed by the HTTP request. Seed fixtures must be committed before the real request reads them; after the response, reconcile the DB and clean up by created keys. With async outbox/workers, wait for workers to complete or isolate resources to avoid cleanup races.

## 9. Error responses: ProblemDetail and data security

A useful error contract ensures all of the following:

- Accurate, stable status code.
- Published media type, e.g., `application/problem+json`.
- Error structure such as `type`, `title`, `status`, `detail`, `instance` when using Problem Details.
- Correlation ID or error code that clients can look up.
- No stack traces, SQL queries, tokens, passwords, or other users' data.
- No successful side effects produced after validation/auth failures.

Illustrative example:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
X-Correlation-Id: it-invalid-001

{
  "type": "https://errors.example.test/invalid-order",
  "title": "Invalid order",
  "status": 400,
  "detail": "quantity must be positive",
  "instance": "/orders"
}
```

Spring Framework provides `ProblemDetail`, while each project's controller advice and configuration decide the exact fields and media type. Do not assume every Spring Boot exception automatically returns the JSON above by default.

Illustrative test when the application **intentionally** returns Problem Details for validation:

```java
mvc.perform(post("/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .accept(MediaType.APPLICATION_PROBLEM_JSON)
        .header("Idempotency-Key", UUID.randomUUID().toString())
        .content("""
                {"sku":"BOOK-1","quantity":0}
                """))
    .andExpect(status().isBadRequest())
    .andExpect(content().contentType(
            MediaType.APPLICATION_PROBLEM_JSON))
    .andExpect(jsonPath("$.status").value(400))
    .andExpect(jsonPath("$.title").isString())
    .andExpect(jsonPath("$.detail").isString());
```

If the app uses Spring Security/CSRF, supply proper authentication/CSRF so the request reaches validation instead of being blocked with `403` earlier. In full integration tests, also verify no new rows were saved to the DB.

### 9.1. Do not blindly mirror an external dependency's status

A payment provider returning HTTP 503 does not obligate the Order API to also return 503. Depending on the contract, the application may:

- Return 503 because the request cannot be served and retrying is safe.
- Return 202 if the request was accepted and the workflow continues later.
- Return business state PENDING/UNKNOWN for reconciliation.

Tests must assert **what the application promises its client**, while verifying DB/compensation/idempotency based on risk. HTTP stubs can force provider errors; separate sandbox tests prove real contracts when needed.

## 10. Conditional HTTP, caching, and derived headers

### 10.1. ETag and 304

If the API supports `ETag`:

1. Call GET the first time, assert 200 and ETag.
2. Resend `If-None-Match` with the received ETag value.
3. If the representation has not changed, assert 304 and an empty body.
4. Mutate the order and call GET again, asserting the representation/ETag per versioning rules.

Do not demand ETag on every endpoint. When present, tests should verify **the relationship between two requests**, not just header presence.

### 10.2. Cache-Control for sensitive data

If a response contains sensitive information and the contract requires `Cache-Control: no-store`, assert that header directly. Do not turn "every JSON API must be no-store" into a blanket rule; public data can legitimately be cached.

### 10.3. Retry-After

`Retry-After` may hold delay seconds or an HTTP-date per header rules. If the service emits 429/503 with retry guidance, tests should parse the supported format and avoid hardcoding an absolute timestamp that fails when CI clocks drift.

### 10.4. Date/Content-Length and transport details

Do not assert a fixed byte length when servers use compression, chunked transfer, or proxies. Do not assert header ordering since it is not a stable contract for most APIs. For actual wire payload behavior such as compression/TLS/connectors, design a dedicated `RANDOM_PORT` test configured at that boundary.

## 11. From response to post-commit data and messaging

An integration scenario can follow this flow:

```mermaid
flowchart LR
    Client["JUnit HTTP client / MockMvc"] --> API["Order API"]
    API --> Service["OrderService"]
    Service --> DB[("PostgreSQL Testcontainers")]
    Service --> Outbox["Outbox writer"]
    Outbox --> DB
    DB --> Relay["Outbox relay"]
    Relay --> Kafka["Kafka"]
    Kafka --> Consumer["Consumer"]
    Consumer --> Projection[("Read model")]
    API --> Response["Status / headers / type / body"]
    Response --> HTTPAssert["HTTP assertions"]
    DB --> DBAssert["Post-commit assertions"]
    Projection --> AsyncAssert["Eventually-consistent assertions"]
```

Three levels of evidence must be distinguished:

1. **Correct response:** client receives the right status/headers/type/body.
2. **Correct transaction:** real database holds the right data/relationships after commit.
3. **Correct asynchronous flow:** broker/consumer and read model exhibit the right side effects once the system converges.

An outbox row **does not** prove Kafka received the event. HTTP 201 **does not** prove the consumer finished processing. If a test truly covers an asynchronous projection, use bounded polling:

```java
// Illustrative when Awaitility, jdbc, and orderId exist in the test.
await().atMost(Duration.ofSeconds(15)).untilAsserted(() -> {
    String state = jdbc.queryForObject("""
            SELECT status FROM order_read_model
            WHERE order_id = ?
            """, String.class, orderId);
    assertThat(state).isEqualTo("CREATED");
});
```

If the read model row may not exist yet, design the query to return an empty Optional/list and assert inside polling to distinguish "not converged yet" from a query error. Do not substitute a fixed `Thread.sleep(...)`.

## 12. CI stability and assertion pitfalls

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Asserting only `is2xxSuccessful()` | 200, 201, 202, and 204 are conflated | Assert the specific status code |
| Not asserting Content-Type | Could accidentally return HTML/text | Assert media type per contract |
| Hardcoding ID in Location | Flaky or misses ID mismatch | Parse body ID and compare with header |
| Comparing raw JSON strings | Fails on whitespace/field ordering | Use `jsonPath` or Jackson |
| Expecting `{}` body on 204 | Violates HTTP contract | Assert empty body |
| Checking null field same as absent field | Misses serialization bugs | Distinguish using `JsonNode` |
| Mapping all errors to 500 | Client cannot distinguish validation/auth/retry | Map each error group explicitly |
| Returning stack traces/secrets in body | Information disclosure | Safe error responses |
| Asserting 201 and concluding DB committed | Persistence bug goes unnoticed | Query real PostgreSQL |
| Treating outbox row as Kafka delivery | Skips relay/consumer | Separate broker/consumer tests |
| Using JUnit rollback for live HTTP | Server DB already committed | Explicit cleanup or isolated DB |
| Omitting security/CSRF setup | 400 test may receive 403 | Configure test security properly |
| Comparing fixed Date/Content-Length | Flaky across servers/proxies | Assert only contract properties |
| Using sleep for async waits | Random failures | Bounded polling |

### 12.1. Isolated fixtures and identifiers

Generate unique `Idempotency-Key`, `requestId`, `sku`, or `eventId` per test. If multiple runners share PostgreSQL/Redis/Kafka, isolate namespaces/keys/correlation IDs instead of reusing a single fixed identifier across invocations.

### 12.2. Ownership-based cleanup

Clean up test data by request key and foreign-key order; never `TRUNCATE` shared tables. With a real HTTP server, server transactions commit independently of the test method. If asynchronous workers may still write data, coordinate completion/cleanup or isolate databases/schemas.

### 12.3. Diagnosing wrong responses

When expecting 400 and receiving 403, check security filters and CSRF before concluding controller validation is broken. When expecting Problem JSON and receiving HTML, check endpoint mapping, error handlers, or proxies. CI reports should show the actual status, media type, correlation ID, and **redacted** body excerpts.

## 13. Exercise: designing an Enrollment API contract

Suppose `POST /enrollments` creates an enrollment and an outbox row in PostgreSQL. On success, the API returns `201`, `Location: /enrollments/{id}`, `Content-Type: application/json`, and body:

```json
{
  "enrollmentId": "e1c9222c-214f-4a84-80e7-68049b09805d",
  "courseId": "course-42",
  "state": "ENROLLED"
}
```

Branches to test: missing `courseId`, duplicate enrollment, unauthenticated, insufficient permissions, and an API accepting async work with 202.

| Case | Status | Headers / type | Body | Evidence outside response |
| --- | --- | --- | --- | --- |
| Success | 201 | Location matches ID, JSON | enrollmentId, courseId, ENROLLED | 1 enrollment and 1 outbox row |
| Missing courseId | 400 | Problem JSON per contract | Error code for field courseId | No DB write |
| Duplicate enrollment | 409 | Problem JSON | Conflict code | No second row created |
| Unauthenticated | 401 | WWW-Authenticate if scheme requires | Safe body | No DB write |
| Insufficient permissions | 403 | Per security policy | No other data leaked | No DB write |
| Accepted for async processing | 202 | Tracking/Location if present | operationId and PENDING | Verify convergence when in scope |

**Practice:**

1. Write MockMvc tests for validation and 409, ensuring security configuration does not mask the error branch under test.
2. Write a `RANDOM_PORT` + PostgreSQL Testcontainers test for the creation happy path; parse `enrollmentId`, compare with Location, and query the DB post-commit.
3. For the 202 case, determine what evidence proves the operation completed; use bounded polling instead of inferring from the HTTP status.
4. Verify error responses contain no tokens, passwords, or stack traces.
5. Isolate data using `requestId`/UUID and clean up only rows owned by the test.

### Self-assessment questions

1. **Does HTTP 201 automatically prove the DB committed?** No; evidence from real persistence state is required.
2. **Why must Location match the ID in the body?** Because clients use Location to access the newly created resource.
3. **Why is `text/html` a bug if the contract requires Problem JSON?** Because the media type is part of the response contract and clients parse based on it.
4. **Why not return a JSON body in 204?** Because 204 is a status with no representation body.
5. **Does HTTP 202 guarantee the Kafka consumer processed the message?** No; separate workflow verification is required.
6. **Why avoid asserting exact millisecond-level absolute timestamps?** Because latency, clocks, and precision vary; assert contract format/bounds instead.

## 14. Checklist before finalizing an HTTP integration test

- [ ] Specific statuses are known for every outcome rather than lumping all 2xx/4xx together.
- [ ] Location, correlation ID, caching, ETag, and Retry-After headers are asserted only when part of the contract.
- [ ] Request sets proper Content-Type/Accept; response media type is verified.
- [ ] JSON body is verified by schema/types/values without relying on field order.
- [ ] Null vs. missing, array ordering, and dynamic IDs are verified per published semantics.
- [ ] 204/304 cases are not forced to carry a JSON body.
- [ ] Error responses match status/type/body without leaking sensitive content.
- [ ] MockMvc (no socket) and HTTP client to a `RANDOM_PORT` server (with socket) are clearly distinguished.
- [ ] When persistence must be proved, real PostgreSQL is queried after commit.
- [ ] When messaging must be proved, dedicated broker/consumer tests and polling are used.
- [ ] Fixtures, request keys, and correlation IDs are isolated; cleanup deletes only test-owned data.
- [ ] Security/CSRF, Spring context, and Testcontainers lifecycles are configured properly.
- [ ] CI failure output includes actual status, content type, and relevant headers/body without printing secrets.

## Key Takeaways

An HTTP response consists of **four distinct parts that together form a contract**: **status** classifies the outcome; **headers** carry client metadata; **Content-Type** specifies the representation; and **response body** carries data or errors. In Spring MVC, JUnit with MockMvc enables fast verification of each part, while `@SpringBootTest(RANDOM_PORT)` adds the real HTTP boundary. Combined with PostgreSQL Testcontainers, fixtures, and post-commit assertions, integration tests also verify what the system actually did behind the response—the foundation for accurate, reproducible test suites in CI.
