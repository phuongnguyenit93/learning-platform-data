# Verifying URL, Method, Headers, Query, and Request Body

## 1. Why Must We Verify the HTTP Request Actually Sent?

In the **HTTP Clients and External Services** chapter of module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, we learn to design integration tests that verify real interactions across APIs, services, databases, messaging, and external dependencies. JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation help build a test suite that runs reliably in CI. At the boundary between the application and an external service, what must be verified is not merely that "the service called the client," but that **the client emitted an HTTP request matching the contract**.

For example, an ordering system calls a partner API:

```http
GET /v1/orders?customer=CUST%2042%20%26%20VIP&tag=new&tag=priority%2Bvip&page=2 HTTP/1.1
Host: api.partner.example
Accept: application/json
X-Api-Key: <secret>
X-Correlation-Id: trace-get-001
```

The partner returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"ids":["EXT-101","EXT-102"]}
```

A unit test such as:

```java
verify(partnerOrdersClient).findOrders(...);
```

only confirms the mocked Java method was invoked. It **does not** prove:

- The URL has the right scheme, host, port, path, and API version.
- The client uses `GET`, `POST`, `PUT`, or `PATCH` according to contract.
- Query values containing `&`, `+`, `%`, spaces, or Vietnamese characters are encoded properly.
- `Accept`, `Content-Type`, authentication, and correlation headers have the right names/values.
- The request body is actually serialized into JSON with the right fields, data types, and units.
- The HTTP client calls the CI mock server rather than a production endpoint.
- During retries, the request does not accidentally alter the idempotency key or body.

**Lesson goal:** capture the request sent over the transport to an HTTP mock server running on localhost; assert the exact URL, method, headers, query, and body; analyze failure modes; and integrate with Spring TestContext without confusing stubbing the provider with mocking the client adapter itself.

> **Rule:** outbound HTTP testing must observe the request **at the receiving partner boundary**, rather than inferring the request from Java method names or input DTOs.

## 2. Integration Boundary: Real Client, Mocked Provider

```mermaid
flowchart LR
    T["JUnit test"] --> S["Real order service or HTTP adapter"]
    S --> C["Real RestClient / WebClient"]
    C --> J["URI builder, headers, JSON codec"]
    J --> H["HTTP transport over localhost socket"]
    H --> M["MockWebServer / WireMock"]
    M --> R["RecordedRequest: URL, method, headers, body"]
    M --> P["Response fixture: 200 / 422 / 503 / delay"]
    P --> C
    R --> A["JUnit contract assertions"]
```

With this design, we keep the **request-building code and HTTP transport** real, replacing only the **partner system** with a controlled HTTP mock server. The test sends an HTTP request over a localhost socket, requires no production credentials, and does not depend on a real provider's data or rate limits.

| Verification approach | Replaced component | Can conclude | Cannot conclude |
| --- | --- | --- | --- |
| Mockito mock `PartnerOrdersClient` | The HTTP adapter itself | Service calls adapter with expected parameters | Unknown method, URL, headers, JSON wire body. |
| Mock request factory/transport | Part of transport | Client builds request per framework configuration | Does not prove a real socket was used. |
| Localhost HTTP stub server | External provider | Real client sends HTTP request, stub records parts | Live production provider/TLS/proxy accepts the request. |
| Provider contract verification | Contract checked at provider | Contract verified by provider at a specific version | Does not guarantee production environment won't change later. |
| Sandbox/provider integration test | Minimal or no provider replacement | Real service accepts request with test account/environment | Does not guarantee every future request/failure succeeds. |

Not every test needs to call a sandbox. Typically you want many deterministic mock-server tests on PRs, contract verification at an appropriate cadence/gate, and a controlled set of sandbox smoke tests.

### 2.1. What Does "Real HTTP" Mean Here?

MockWebServer/WireMock opens a socket on localhost; the client performs an HTTP request to that socket. Thus the test can inspect the method, path, query, headers, and body **actually sent**, not just Java objects. However, it does not pass through production DNS/TLS/reverse proxies, does not verify OAuth tokens issued by a provider, and does not prove the partner processes the business operation.

When stating conclusions, say: **"The adapter sends requests matching the defined contract to the stub server over HTTP,"** not: **"Full production provider integration has been verified."**

## 3. Reading the Five Parts That Must Be Verified

A request can be described by a contract:

| Part | Example | Key assertion |
| --- | --- | --- |
| URL | `https://api.partner.example/v1/orders` | Environment host/scheme, versioned path, base URL prefix, and test port. |
| Method | `GET` to search, `POST` to create | Exact method verb, not inferred from operation name. |
| Headers | `Accept`, `Content-Type`, `X-Api-Key`, `X-Correlation-Id` | Name/value/cardinality; no token leakage. |
| Query | `customer`, repeated `tag`, `page` | Keys, decoded values, cardinality, and null/empty policy. |
| Body | JSON with `amountMinor`, `currency`, `itemCodes` | Fields, types, values, units, and fields that must not be sent. |

Beyond those five parts, response status/body and actual request count are essential supplementary evidence when testing client behavior, retries, or error mapping.

### 3.1. Path and Query Are Not Interchangeable

```text
https://partner.example:443/v1/customers/C-17/orders?status=PAID&page=2
|scheme|       host   |port|----------- path --------|----- query ----|
```

Path variables identify a resource; query parameters typically express filtering/sorting/paging. A value `C-17` in a path is not necessarily encoded identically to a value in a query. Fragments `#...` are not sent as part of a standard HTTP request target.

Choose the assertion level according to the contract: for normal APIs, compare query values **after decoding**; for APIs signing HMAC over canonical URLs, verify encoded queries, ordering, and byte representation against the actual specification.

## 4. Tools: MockWebServer and WireMock

| Tool | Approach | Strengths |
| --- | --- | --- |
| **OkHttp MockWebServer** | `enqueue(MockResponse)`, `takeRequest()` | Records full HTTP requests; easy to inspect URL, method, headers, body, and attempt order. |
| **WireMock** | Stub mappings, request matchers, and verification journal | Flexible URL/query/headers/JSON matching, scenarios, and delays/faults. |

This lesson chooses **MockWebServer with the OkHttp 4.x API** for self-contained examples. With OkHttp 5 or WireMock versions, packages/dependencies may differ: when applying, use versions matching your project's dependency management.

### 4.1. Why Use a Dynamic Port?

Hardcoding `localhost:8089` can collide with services on a developer machine or other test classes running in parallel. Calling `server.start()` on a new `MockWebServer` uses an API-assigned dynamic port, and `server.url("/")` returns the exact URL. Tests must pass that URL into the adapter **before the adapter is created**.

Do not rely on another test to clean up a queue/server before running; each test should have its own fixture or explicit reset mechanism to avoid order dependencies.

## 5. Illustrative API Contract

Suppose the partner exposes two operations:

```text
GET /v1/orders
  Query: customer=<string>, page=<integer>, tag=<string> repeated 0..N times
  Headers: X-Api-Key, X-Correlation-Id, Accept: application/json
  200 JSON: {"ids":["EXT-101","EXT-102"]}

POST /v1/orders
  Headers: X-Api-Key, X-Correlation-Id, Idempotency-Key,
           Accept: application/json, Content-Type: application/json
  Body: {"customerId":"CUST-42","amountMinor":1999,
         "currency":"USD","itemCodes":["SKU-1","SKU-2"]}
  201 JSON: {"orderId":"EXT-303","status":"ACCEPTED"}
```

This is a **hypothetical contract for practice**, not a specific provider's endpoint. `amountMinor = 1999` represents 1,999 minor units, not 1,999 USD; for USD, that corresponds to 19.99 USD. Currency/rounding rules in a real system must be defined more precisely.

### 5.1. DTOs Using Java Records

```java
import java.util.List;

public record PartnerOrdersPage(List<String> ids) {}

public record CreatePartnerOrderRequest(
        String customerId,
        long amountMinor,
        String currency,
        List<String> itemCodes) {}

public record CreatedPartnerOrder(
        String orderId,
        String status) {}
```

In real code, place the records in files/visibility matching Java rules, such as three separate public files or nested types. Examples assume Java 17+ and a Jackson converter able to deserialize records. If the provider uses `snake_case`, `@JsonProperty`/naming strategy must be configured properly and raw JSON bodies tested against **wire field names**.

### 5.2. Real Client Using Spring `RestClient`

`RestClient` was introduced in Spring Framework 6.1+; projects need Spring Web and a JSON converter (typically via the appropriate Spring Boot starter). The client below uses URI template variables rather than manual query string concatenation.

```java
import java.net.URI;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

public final class PartnerOrdersClient {

    private final RestClient http;

    public PartnerOrdersClient(
            RestClient.Builder builder,
            URI baseUrl,
            String apiKey) {

        Objects.requireNonNull(builder);
        Objects.requireNonNull(baseUrl);
        if (apiKey == null || apiKey.isBlank()) {
            throw new IllegalArgumentException("API key required");
        }

        this.http = builder
                .baseUrl(baseUrl.toString())
                .defaultHeader("X-Api-Key", apiKey)
                .defaultHeader(
                        HttpHeaders.ACCEPT,
                        MediaType.APPLICATION_JSON_VALUE)
                .build();
    }

    public PartnerOrdersPage findOrders(
            String customerCode,
            List<String> tags,
            int page,
            String correlationId) {

        Objects.requireNonNull(customerCode);
        Objects.requireNonNull(tags);
        if (page < 0) {
            throw new IllegalArgumentException("page must be >= 0");
        }

        return http.get()
                .uri(builder -> {
                    var uri = builder.path("/v1/orders")
                            .queryParam("customer", "{customer}")
                            .queryParam("page", "{page}");

                    Map<String, Object> variables = new HashMap<>();
                    variables.put("customer", customerCode);
                    variables.put("page", page);

                    for (int i = 0; i < tags.size(); i++) {
                        String name = "tag" + i;
                        uri.queryParam("tag", "{" + name + "}");
                        variables.put(name, tags.get(i));
                    }
                    return uri.build(variables);
                })
                .header("X-Correlation-Id", correlationId)
                .retrieve()
                .body(PartnerOrdersPage.class);
    }

    public CreatedPartnerOrder createOrder(
            CreatePartnerOrderRequest request,
            String correlationId,
            String idempotencyKey) {

        Objects.requireNonNull(request);
        return http.post()
                .uri("/v1/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .header("X-Correlation-Id", correlationId)
                .header("Idempotency-Key", idempotencyKey)
                .body(request)
                .retrieve()
                .body(CreatedPartnerOrder.class);
    }
}
```

This illustrates the adapter's responsibilities:

1. Selecting `GET` or `POST` for each operation.
2. Using `path("/v1/orders")` instead of concatenating path and query into one string.
3. Binding query values via **URI template variables**, encoding special characters like spaces, `&`, and `+` instead of treating them as URL syntax.
4. Sending `Accept` for responses, and `Content-Type` separately when a JSON request body exists.
5. Attaching `X-Correlation-Id` and `Idempotency-Key` with proper operation lifecycles.
6. Serializing DTOs through the real HTTP message converter and parsing response JSON.

**Example scope:** does not yet include retry policies, timeouts, redirects, auth token refresh, full field validation, or custom domain error handling. Do not infer from `RestClient` alone that the application already provides those guarantees. Production API keys must come from approved secret storage/configuration, never hardcoded in source.

### 5.3. Why Bind Queries via Template Variables?

If you write:

```java
String url = "/v1/orders?customer=" + customerCode
        + "&page=" + page;
```

with `customerCode = "CUST 42 & VIP"`, `&` may be interpreted as a query separator. A `+` may be decoded into a space in form-style decoding. String concatenation also risks double encoding when code calls `URLEncoder` and the builder encodes again.

Designate **one place responsible for encoding**, then inspect the actual request in MockWebServer using both decoded values and the encoded representation if required by the contract.

## 6. JUnit 5 + MockWebServer: Recording the Sent HTTP Request

The example below uses OkHttp MockWebServer 4.x, JUnit Jupiter, AssertJ, Jackson, and Spring RestClient. The stub **does not mock** `PartnerOrdersClient`; the adapter is built for real and sends HTTP to localhost.

### 6.1. Independent Server Lifecycle

```java
import java.io.IOException;
import java.net.URI;
import java.util.List;
import java.util.concurrent.TimeUnit;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import okhttp3.HttpUrl;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

class PartnerOrdersClientIT {

    private MockWebServer server;
    private PartnerOrdersClient client;
    private final ObjectMapper mapper = new ObjectMapper();

    @BeforeEach
    void startServer() throws IOException {
        server = new MockWebServer();
        server.start();

        URI baseUrl = server.url("/").uri();
        client = new PartnerOrdersClient(
                RestClient.builder(),
                baseUrl,
                "local-test-key-not-a-real-secret"
        );
    }

    @AfterEach
    void stopServer() throws IOException {
        if (server != null) {
            server.shutdown();
        }
    }

    // @Test methods below belong inside this class.
}
```

Each test method gets its own mock server and response queue, so one test cannot accidentally consume a response enqueued by an earlier test. `server.url("/")` provides dynamic scheme/port without depending on fixed port numbers.

### 6.2. GET: Exact Method, Path, Query, and Headers

```java
@Test
void sendsCorrectGetUrlQueryAndHeaders() throws Exception {
    server.enqueue(new MockResponse()
            .setResponseCode(200)
            .addHeader("Content-Type", "application/json")
            .setBody("""
                    {"ids":["EXT-101","EXT-102"]}
                    """));

    PartnerOrdersPage result = client.findOrders(
            "CUST 42 & VIP",
            List.of("new", "priority+vip"),
            2,
            "trace-get-001"
    );

    assertThat(result.ids())
            .containsExactly("EXT-101", "EXT-102");

    RecordedRequest request =
            server.takeRequest(3, TimeUnit.SECONDS);
    assertThat(request).isNotNull();
    assertThat(request.getMethod()).isEqualTo("GET");

    HttpUrl url = request.getRequestUrl();
    assertThat(url).isNotNull();
    assertThat(url.encodedPath()).isEqualTo("/v1/orders");
    assertThat(url.port()).isEqualTo(server.getPort());

    // URL decoder returns original data per contract:
    assertThat(url.queryParameter("customer"))
            .isEqualTo("CUST 42 & VIP");
    assertThat(url.queryParameter("page"))
            .isEqualTo("2");
    assertThat(url.queryParameterValues("tag"))
            .containsExactly("new", "priority+vip");
    assertThat(url.queryParameterNames())
            .containsExactlyInAnyOrder("customer", "page", "tag");

    assertThat(request.getHeader("Accept"))
            .contains("application/json");
    assertThat(request.getHeader("X-Api-Key"))
            .isEqualTo("local-test-key-not-a-real-secret");
    assertThat(request.getHeader("X-Correlation-Id"))
            .isEqualTo("trace-get-001");

    assertThat(request.getBody().size()).isZero();
    assertThat(server.getRequestCount()).isEqualTo(1);
}
```

This test proves the adapter sends the exact GET to the localhost stub, preserves query values containing spaces, `&`, and `+`, sends required headers, and has an empty body. If you only assert status 200, a broad stub could return 200 despite wrong path/query. If you only assert `queryParameter("tag")`, the test could miss the second tag; use `queryParameterValues` to verify repetition.

### 6.3. POST: Verifying the Sent JSON Body, Not Just the In-JVM DTO

```java
@Test
void sendsCorrectPostJsonBodyAndIdempotencyHeader()
        throws Exception {

    server.enqueue(new MockResponse()
            .setResponseCode(201)
            .addHeader("Content-Type", "application/json")
            .setBody("""
                    {"orderId":"EXT-303","status":"ACCEPTED"}
                    """));

    CreatePartnerOrderRequest payload =
            new CreatePartnerOrderRequest(
                    "CUST-42",
                    1999L,
                    "USD",
                    List.of("SKU-1", "SKU-2")
            );

    CreatedPartnerOrder response = client.createOrder(
            payload, "trace-post-001", "idem-order-42"
    );

    assertThat(response.orderId()).isEqualTo("EXT-303");
    assertThat(response.status()).isEqualTo("ACCEPTED");

    RecordedRequest request =
            server.takeRequest(3, TimeUnit.SECONDS);
    assertThat(request).isNotNull();

    assertThat(request.getMethod()).isEqualTo("POST");
    assertThat(request.getRequestUrl().encodedPath())
            .isEqualTo("/v1/orders");
    assertThat(request.getRequestUrl().query())
            .isNull();

    assertThat(request.getHeader("Content-Type"))
            .startsWith("application/json");
    assertThat(request.getHeader("Accept"))
            .contains("application/json");
    assertThat(request.getHeader("Idempotency-Key"))
            .isEqualTo("idem-order-42");
    assertThat(request.getHeader("X-Correlation-Id"))
            .isEqualTo("trace-post-001");
    assertThat(request.getHeader("X-Api-Key"))
            .isEqualTo("local-test-key-not-a-real-secret");

    JsonNode actualJson = mapper.readTree(
            request.getBody().readUtf8()
    );
    assertThat(actualJson.path("customerId").asText())
            .isEqualTo("CUST-42");
    assertThat(actualJson.path("amountMinor").isIntegralNumber())
            .isTrue();
    assertThat(actualJson.path("amountMinor").asLong())
            .isEqualTo(1999L);
    assertThat(actualJson.path("currency").asText())
            .isEqualTo("USD");
    assertThat(actualJson.path("itemCodes").isArray())
            .isTrue();
    assertThat(actualJson.path("itemCodes").size())
            .isEqualTo(2);
    assertThat(actualJson.path("itemCodes").get(0).asText())
            .isEqualTo("SKU-1");
    assertThat(actualJson.path("itemCodes").get(1).asText())
            .isEqualTo("SKU-2");

    assertThat(server.getRequestCount()).isEqualTo(1);
}
```

**Takeaway:** JSON objects do not guarantee field ordering in most API contracts. `JsonNode` lets you verify field names/types/values without making tests brittle over whitespace or key order. When a provider requires **a signature over the raw body**, exact bytes and canonicalization become part of the contract, so test raw bytes/signatures rather than just the parsed JSON tree.

### 6.4. Negative Assertion: Fields That Must Not Be Sent

A client could accidentally serialize an internal object containing cost or secrets. Add assertions:

```java
// Reuse the JsonNode actualJson parsed above:
assertThat(actualJson.has("internalCost")).isFalse();
assertThat(actualJson.has("password")).isFalse();
assertThat(actualJson.has("debugMetadata")).isFalse();
assertThat(actualJson.size()).isEqualTo(4);
```

Do not call `request.getBody().readUtf8()` a second time because reading the buffer can consume the bytes; parse once and reuse `JsonNode`. If the provider allows extension fields, you need not always assert total key count equals four; choose strictness matching the contract, especially for sensitive data.

## 7. URL: Prefix, Path Variables, Encoding, and SSRF

### 7.1. A Base URL Is Not a Complete Endpoint

```text
baseUrl = https://api.partner.example
path    = /v1/orders
=> target: https://api.partner.example/v1/orders

baseUrl = https://api.partner.example/partner-api
path    = /v1/orders
=> target: https://api.partner.example/partner-api/v1/orders
```

What needs testing is not just `host`: path prefixes, trailing slashes, and URI builders can route requests differently than expected. How base URLs are joined can depend on framework/client configuration; **capturing the actual request** under representative base URL configurations is the best evidence.

### 7.2. Path Variables

```java
http.get()
    .uri("/v1/orders/{orderId}", orderId)
    .retrieve()
    .body(CreatedPartnerOrder.class);
```

Avoid `"/v1/orders/" + rawUserInput` when an ID might contain `/`, `?`, `%`, or reserved characters. URI templates and input validation confine input values to **data**, rather than splicing URL structure. If a path ID can contain slashes as literal data, define encoding and route behavior per contract; never assume every proxy/server treats encoded slashes identically.

### 7.3. Query Values Requiring Fixtures

| Input | Risk | Assertion |
| --- | --- | --- |
| `CUST 42` | Space unencoded or stripped | Decoded query equals original value. |
| `A&B` | `&` splits into another key | Only valid keys present, value `A&B`. |
| `a+b` | `+` decoded into space | Decoded value equals `a+b`. |
| `50%` | Bad percent escape / double encoding | Decoded value `50%`. |
| `Hà Nội` | Corrupt Unicode encoding | Decoded value preserves diacritics. |
| `tag=new&tag=urgent` | Keeps only one tag or comma-joins | Repeated query values list matches. |
| `tag=` or no `tag` | Empty value differs from absent key | Policy defined and verified. |

**Do not concatenate input into query strings** or call `URLEncoder` manually before feeding into an encoding builder without distinguishing form encoding from URI encoding. A single point responsible for encoding prevents `%26` from becoming `%2526`.

### 7.4. Raw Encoded URLs and Canonical Signatures

For standard APIs, `a=1&b=2` and `b=2&a=1` are usually semantically equivalent. With request signing, a provider may mandate canonical queries in a fixed order and percent-encoding style. In that case:

1. Construct the canonical representation per provider documentation.
2. Test sorting, repeated keys, `+`/`%`/Unicode characters, and whitespace.
3. Compare raw request target/signature against published test vectors.
4. Never use correctly decoded query values as **sole proof** for signatures.

### 7.5. Base URLs Must Come from Trusted Sources

Do not let user-controlled URLs freely become the host the adapter calls unless business requirements explicitly demand it. **SSRF** risk arises when an application can be steered into calling localhost, metadata IPs, or private resources. If dynamic URLs are needed, design a host/scheme/port allowlist and control redirects per your threat model.

API keys in `Authorization` or `X-Api-Key` must never leak to an unfamiliar host after a redirect. A mock server can help test some redirect behaviors, though it does not replace production egress/proxy/TLS policies.

## 8. HTTP Methods and Business Semantics

| Method | Common semantics | Defects to catch |
| --- | --- | --- |
| `GET` | Read list/resource | Wrong method, path/query, or accidentally sending a body. |
| `POST` | Create resource/trigger action | Missing body/idempotency key, unsafe retries. |
| `PUT` | Create or replace resource state per contract | Confusing with `PATCH`, sending partial representation missing fields. |
| `PATCH` | Partial update per patch format | Wrong `Content-Type` such as JSON Patch vs. Merge Patch. |
| `DELETE` | Delete resource per contract | Wrong ID/path, missing `If-Match` when API uses optimistic concurrency. |

A Java method named `createOrder` does not prove the wire method is POST. Tests must assert:

```java
assertThat(request.getMethod()).isEqualTo("POST");
```

**Idempotency** is critical during retries. `PUT` is typically described as idempotent in HTTP semantics, yet real provider behavior still requires verification. With POST, a provider may support `Idempotency-Key`; the same business operation must keep the key stable across retries to avoid creating two orders on response timeout.

```text
Attempt 1: POST /v1/orders, Idempotency-Key: order-42
Attempt 2: POST /v1/orders, Idempotency-Key: order-42
```

A retry test must capture **both requests**, checking that method, path, body, and key stay unchanged. However, the illustrative adapter in section 5 has no retry configured, so do not assume it sends two requests in normal tests.

## 9. Headers: Distinguishing Request Representation from Response Preference

```http
Accept: application/json
Content-Type: application/json
X-Correlation-Id: trace-post-001
Idempotency-Key: order-42
Authorization: Bearer <token>
```

- `Accept` tells the server which media type the client wants in the **response**.
- `Content-Type` describes the media type of the **request body**.
- `Authorization`/`X-Api-Key` carry authentication credentials; use **fake secrets** in tests and mask values in CI logs.
- `X-Correlation-Id` links inbound API, services, and outbound requests.
- `Idempotency-Key` protects an operation against replays per provider protocol.

A GET request without a body normally does not need `Content-Type`; a JSON POST normally needs `application/json` and cannot substitute `Accept` alone.

### 9.1. Header Names Are Case-Insensitive

HTTP header names are case-insensitive. Tests can use:

```java
assertThat(request.getHeader("X-Correlation-Id"))
        .isEqualTo("trace-post-001");

assertThat(request.getHeaders().values("X-Correlation-Id"))
        .containsExactly("trace-post-001");
```

Checking the `values` list helps detect a header added twice by two interceptors. Do not enforce exact letter casing of header names unless the protocol demands it.

### 9.2. Authentication and Log Security

Never print raw `Authorization`, JWTs, `X-Api-Key`, cookies, or request bodies containing customer data into public CI artifacts. When debugging, log "header present" or masked values. Use fake tokens in fixtures:

```java
assertThat(request.getRequestUrl().queryParameterNames())
        .doesNotContain(
                "password", "api_key", "access_token");
```

Localhost tests do not need real provider accounts. Passing a production API key to a mock server merely puts sensitive material into the request journal without adding evidence.

## 10. Query Parameters: Repeated Keys, Absent Keys, Pagination, and Sorting

The following forms can mean different things to a provider:

```text
GET /v1/orders
GET /v1/orders?tag
GET /v1/orders?tag=
GET /v1/orders?tag=new
GET /v1/orders?tag=new&tag=urgent
```

A provider might interpret "no tag" as unfiltered, while `tag=` is an invalid empty value. Do not rely on a URI builder's default behavior for `null` or empty collections without defining a policy.

### 10.1. Repeated Query Keys

```java
HttpUrl url = request.getRequestUrl();

assertThat(url.queryParameterValues("tag"))
        .containsExactly("new", "urgent");
```

`queryParameter("tag")` only returns one value and cannot prove both tags were sent. If the provider ignores order, compare the value set per policy; if order matters, keep `containsExactly`.

### 10.2. Pagination

`page=0` and `page=1` can each mean the first page across two different APIs. The client must follow the provider's convention. A validation test can verify negative input is rejected **before any HTTP call**:

```java
assertThatThrownBy(() -> client.findOrders(
        "CUST-42", List.of(), -1, "trace-invalid"
)).isInstanceOf(IllegalArgumentException.class);

assertThat(server.getRequestCount()).isZero();
```

The snippet above must run in a fresh test with a fresh server so the initial request count is 0. If the API also has `size`, `sort`, cursor, or offset, test boundaries and limits to prevent pulling excessive data from the provider.

### 10.3. Null/Empty Filters

An explicit policy is better than an unverified default:

```java
if (status != null) {
    uriBuilder.queryParam("status", "{status}");
    variables.put("status", status);
}
```

If null means **omit filter**, the query has no `status`. If the provider specifies `status=` means "all statuses," send that form explicitly and assert the request. Likewise, when `tags` is empty in the illustrative adapter, no `tag` parameter is added.

### 10.4. Safe Query Values Do Not Replace URL Structure Controls

Never let user input dictate query key names, hostnames, or arbitrary raw URL fragments. `sortBy`/`direction` choices should be validated against an allowlist. URI encoding resolves character ambiguity; it **does not replace authorization** or SSRF defenses.

## 11. Request Body: Syntactically Valid JSON May Still Violate Business Rules

An HTTP body can parse cleanly yet violate the contract:

```json
{"amountMinor":1999,"currency":"USD"}
```

differs from:

```json
{"amountMinor":"19.99","currency":"USD"}
```

The first body has **integer minor units**, while the second contains a decimal major-unit string. If the provider requires an integer, assert both type and value, not just field presence. For money, avoid arbitrary `double` when exactness is needed; use integer minor units or `BigDecimal` with explicit scale/rounding rules.

| Attribute | Common bug | What to assert |
| --- | --- | --- |
| Field name | `amountMinor` instead of `amount_minor` | Wire field name per provider contract. |
| Number type | `"1999"` (string) instead of `1999` (number) | `JsonNode.isIntegralNumber()` and value. |
| Enum | `"paid"` instead of `"PAID"` | Exact case/value of the wire enum. |
| Null/absent | `"note": null` instead of omitting `note` | `has` and `isNull` per policy. |
| Collection | Omitting `itemCodes` instead of `[]` | Field presence, array type, and item count. |
| Timestamp | Local time instead of ISO-8601 UTC | Timezone/format/precision. |
| Unicode | Garbled Vietnamese strings | Compare Unicode values after deserialization. |
| Extra fields | Leaking `internalCost`, `password` | Negative assertions on JSON body. |

### 11.1. Parse the Request Body Once and Inspect Intentionally

```java
String rawBody = request.getBody().readUtf8();
JsonNode json = mapper.readTree(rawBody);

assertThat(json.path("amountMinor").isIntegralNumber())
        .isTrue();
assertThat(json.path("amountMinor").asLong())
        .isEqualTo(1999L);
assertThat(json.path("currency").asText())
        .isEqualTo("USD");
assertThat(json.has("internalCost")).isFalse();
```

`readUtf8()` can consume the `RecordedRequest` buffer; do not read it twice and wonder why the body is empty the second time. For JSON objects, do not enforce whitespace or key ordering unless required by the provider; for JSON arrays, ordering **can** be part of the contract. With request signing over raw bodies, tests must compare bytes/signatures/canonical JSON per protocol, not just the JSON tree.

### 11.2. Pre-HTTP Validation and Provider Rejection Are Two Distinct Tests

If the application forbids non-positive amounts, it can reject early:

```java
if (request.amountMinor() <= 0) {
    throw new IllegalArgumentException(
            "amountMinor must be positive");
}
```

A validation test must assert the error and **request count = 0**; a separate test can have the mock provider return HTTP 400/422 to verify how the client handles real rejection. Do not replace both scenarios with a single test asserting only that the service throws an exception.

## 12. HTTP Errors: Requests Must Still Be Valid When the Provider Returns Non-2xx

In default configuration, `RestClient.retrieve()` throws `RestClientResponseException` for 4xx/5xx; tests should verify both the outgoing request and the error-response policy:

```java
@Test
void on503PreservesRequestAndSurfacesError()
        throws Exception {

    server.enqueue(new MockResponse()
            .setResponseCode(503)
            .addHeader("Content-Type", "application/json")
            .setBody("{\"code\":\"UPSTREAM_UNAVAILABLE\"}"));

    assertThatThrownBy(() -> client.findOrders(
            "CUST-42", List.of("new"), 0, "trace-error-001"
    ))
            .isInstanceOf(RestClientResponseException.class)
            .satisfies(error -> {
                RestClientResponseException exception =
                        (RestClientResponseException) error;
                assertThat(exception.getStatusCode().value())
                        .isEqualTo(503);
            });

    RecordedRequest request =
            server.takeRequest(3, TimeUnit.SECONDS);
    assertThat(request).isNotNull();
    assertThat(request.getMethod()).isEqualTo("GET");
    assertThat(request.getRequestUrl().encodedPath())
            .isEqualTo("/v1/orders");
    assertThat(request.getHeader("X-Correlation-Id"))
            .isEqualTo("trace-error-001");

    // Sample client has no automatic retry configured.
    assertThat(server.getRequestCount()).isEqualTo(1);
}
```

This test proves the request was sent properly and a 503 response was not converted into a fake success. It **does not prove retries, circuit breakers, or fallbacks**, because the sample adapter does not implement those policies yet.

### 12.1. Matrix of Statuses and Transport Errors

| Error | What to test | Notes |
| --- | --- | --- |
| `400 Bad Request` | Provider rejects request; client preserves error context per policy | Do not unconditionally retry permanent validation errors. |
| `401 Unauthorized` | Authentication failure/refresh policy | Do not log raw tokens. |
| `403 Forbidden` | Permission/scope per provider | Do not assume permission errors are transient. |
| `404 Not Found` | Returns domain not-found or route error per contract | Resource 404 differs from wrong-path 404. |
| `409 Conflict` | Idempotency/business conflict mapping | Do not generate a new key when retrying the same operation. |
| `422 Unprocessable Entity` | Valid syntax, business rule failure | Check code/field mapping. |
| `429 Too Many Requests` | Backoff/`Retry-After` if policy allows | Avoid fixed sleeps in every test. |
| `500`/`503` | Transient error, bounded retry if safe | POST retries require idempotency design. |
| Connection refused/reset | No HTTP response status | Distinguish network errors from 503. |
| Read timeout | Provider outcome may be unknown | Requires reconciliation/idempotency when creating resources. |

**Test timeout is not client timeout.** `server.takeRequest(3, TimeUnit.SECONDS)` only bounds how long JUnit waits for a request to appear; it does not configure connect/read timeouts on `RestClient`. Deadlines must be set on the request factory/transport client per deployment policy. Likewise, `StepVerifier.verify(5s)` bounds the reactive test, not all network timeouts.

## 13. Spring TestContext: Dynamic Base URL Before Bean Creation

Earlier examples constructed `PartnerOrdersClient` directly. In a Spring Boot app, the client is normally a bean receiving URL/API key from configuration:

```java
import java.net.URI;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;
import org.springframework.web.client.RestClient;

@Configuration(proxyBeanMethods = false)
public class PartnerHttpClientConfiguration {

    @Bean
    PartnerOrdersClient partnerOrdersClient(
            RestClient.Builder builder,
            Environment environment) {

        URI baseUrl = URI.create(
                environment.getRequiredProperty("partner.base-url")
        );
        String apiKey = environment.getRequiredProperty(
                "partner.api-key"
        );
        return new PartnerOrdersClient(
                builder, baseUrl, apiKey
        );
    }
}
```

This example uses `Environment` to read effective properties at bean creation time. In production, the base URL comes from trusted configuration and the key from a secret manager. In tests, we supply the mock server's dynamic URL and a **fake** key rather than replacing the HTTP adapter with Mockito.

### 13.1. Using `@DynamicPropertySource` with MockWebServer

```java
import java.io.IOException;
import java.util.List;
import java.util.concurrent.TimeUnit;

import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class PartnerClientSpringWiringIT {

    private static final MockWebServer server =
            new MockWebServer();

    @BeforeAll
    static void start() throws IOException {
        server.start();
    }

    @AfterAll
    static void stop() throws IOException {
        server.shutdown();
    }

    @DynamicPropertySource
    static void partnerProperties(DynamicPropertyRegistry registry) {
        registry.add(
                "partner.base-url",
                () -> server.url("/").toString()
        );
        registry.add("partner.api-key", () -> "fake-it-key");
    }

    @Autowired PartnerOrdersClient client;

    @Test
    void clientBeanCallsConfiguredStubEndpoint()
            throws Exception {

        server.enqueue(new MockResponse()
                .setResponseCode(200)
                .addHeader("Content-Type", "application/json")
                .setBody("{\"ids\":[]}"));

        PartnerOrdersPage result = client.findOrders(
                "CUSTOMER-1", List.of(), 0, "trace-spring"
        );
        assertThat(result.ids()).isEmpty();

        var request = server.takeRequest(3, TimeUnit.SECONDS);
        assertThat(request).isNotNull();
        assertThat(request.getRequestUrl().port())
                .isEqualTo(server.getPort());
        assertThat(request.getHeader("X-Api-Key"))
                .isEqualTo("fake-it-key");
    }
}
```

**Assumptions:** a Spring Boot application is discovered, `PartnerHttpClientConfiguration` is scanned/imported, and any dependencies required by the application context are provided. If the application requires PostgreSQL/Kafka at startup, `@SpringBootTest` may need Testcontainers/additional stubs; never mock the client adapter itself just to turn the context green.

Ensure `server.start()` occurs before Spring resolves `partner.base-url` to instantiate the bean. Under default JUnit Jupiter lifecycle, `@BeforeAll` can prepare the server before the context is built for test methods. If you change lifecycles or use another test framework, verify actual ordering rather than guessing.

### 13.2. Watch Out for the Spring TestContext Cache

Spring caches `ApplicationContext` to speed up suites. If classes A and B share similar context metadata but spin up mock servers on different ports, a cached client bean could retain the URL of server A **after A has shut down**. `@DirtiesContext(AFTER_CLASS)` in the example avoids reusing the context afterward; use it intentionally since context recreation is costly. Another option is a shared server with a matching lifecycle or creating distinct context keys per configuration.

### 13.3. Client Wiring and Full Use-Case Flows Are Two Distinct Proofs

Direct constructor tests prove the adapter assembles the request; `@SpringBootTest` tests prove Spring creates/injects the bean with the right properties. A broader test can call the API/service, write to real PostgreSQL, then call the partner client against the mock server and assert state/outbox. **Only bring in Testcontainers when a test needs a real DB/broker**; do not start Docker just to verify query encoding.

## 14. WebClient/Reactive: Without Subscribing, No HTTP Request May Be Sent

Spring `WebClient` typically returns a lazy `Mono<T>`/`Flux<T>`. Merely possessing a publisher object does not prove a request was sent.

```java
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public final class ReactivePartnerOrdersClient {

    private final WebClient client;

    public ReactivePartnerOrdersClient(String baseUrl) {
        this.client = WebClient.builder()
                .baseUrl(baseUrl)
                .build();
    }

    public Mono<PartnerOrdersPage> findOrders(String customerId) {
        return client.get()
                .uri(builder -> builder
                        .path("/v1/orders")
                        .queryParam("customer", "{customer}")
                        .build(customerId))
                .accept(MediaType.APPLICATION_JSON)
                .retrieve()
                .bodyToMono(PartnerOrdersPage.class);
    }
}
```

Test with MockWebServer:

```java
server.enqueue(new MockResponse()
        .setResponseCode(200)
        .addHeader("Content-Type", "application/json")
        .setBody("{\"ids\":[]}"));

var reactive = new ReactivePartnerOrdersClient(
        server.url("/").toString()
);

reactor.test.StepVerifier
        .create(reactive.findOrders("CUST-42"))
        .assertNext(page ->
                assertThat(page.ids()).isEmpty())
        .expectComplete()
        .verify(java.time.Duration.ofSeconds(5));

RecordedRequest request =
        server.takeRequest(3, TimeUnit.SECONDS);
assertThat(request).isNotNull();
assertThat(request.getMethod()).isEqualTo("GET");
assertThat(request.getRequestUrl().queryParameter("customer"))
        .isEqualTo("CUST-42");
```

This example assumes the project has Spring WebFlux, reactor-test, and a started mock server. `StepVerifier` subscribes and sets a deadline. Never use `Thread.sleep` to guess when a request fires. When a pipeline uses `retry` or multiple subscriptions, **creating one publisher can yield multiple HTTP requests**: assert request counts and attempts per contract.

## 15. WireMock: Using Request Matching to Protect the Contract

If the project already uses WireMock, you can write matchers instead of inspecting `RecordedRequest` directly:

```java
wireMockServer.stubFor(
        get(urlPathEqualTo("/v1/orders"))
                .withQueryParam(
                        "customer", equalTo("CUST-42"))
                .withQueryParam("page", equalTo("0"))
                .withHeader(
                        "X-Correlation-Id",
                        equalTo("trace-wiremock"))
                .willReturn(
                        aResponse()
                                .withStatus(200)
                                .withHeader(
                                        "Content-Type",
                                        "application/json")
                                .withBody("{\"ids\":[]}"))
);

// Call real client pointing to wireMockServer.baseUrl().

wireMockServer.verify(
        1,
        getRequestedFor(urlPathEqualTo("/v1/orders"))
                .withQueryParam(
                        "customer", equalTo("CUST-42"))
                .withHeader(
                        "X-Correlation-Id",
                        equalTo("trace-wiremock"))
);
```

This snippet assumes a `WireMockServer` created on a dynamic port and static DSL imports matching the installed WireMock version. For JSON bodies, use `equalToJson`/`matchingJsonPath` per API version. Never create a catch-all stub returning 200 for any method/path and treat a passing test as valid; explicitly verify all contractual elements, request counts, and negative cases.

## 16. Retries, Timeouts, and Provider Uncertainty

```mermaid
sequenceDiagram
    participant S as Order service
    participant C as HTTP client
    participant P as Partner
    S->>C: createOrder()
    C->>P: POST + Idempotency-Key K42
    P->>P: Order created successfully
    Note over C,P: Response lost / read timeout
    C-->>S: Unknown outcome
    S->>C: Retry per policy
    C->>P: POST + same K42
    P-->>C: Previous operation result if idempotency supported
```

**An HTTP timeout does not mean the provider did not process the request.** If a request creates a resource, retrying with a new key can create duplicates. A retry test suite must capture every request and confirm body/path/method/key stability, though proving the provider actually deduplicates still requires contract/sandbox verification.

A retry test (once the client has a retry policy) should specify:

```text
Given: Stub attempt 1 -> 503, attempt 2 -> 201.
When:  createOrder(order42, idempotencyKey=K42) once.
Then:  exactly 2 POST /v1/orders;
       both have Idempotency-Key = K42;
       both have equivalent request body;
       client returns result of HTTP 201.
```

This is a **test specification to implement**, not the behavior of the non-retrying adapter in section 5. Test attempt limits, backoff, and no-retry error policies separately, avoiding multi-second sleeps in functional CI when controllable scheduler/clock tests can be used.

## 17. Provider Contract/Sandbox Checks Cannot Be Replaced by a Mock Server

A mock server checks how the client builds requests, but hand-written stubs can go stale. If the provider renames `orderId` to `externalOrderId` while the stub keeps returning the old JSON, tests keep passing even though real integration is broken.

Additional layers of evidence:

1. **Schema/OpenAPI validation** against managed versioned artifacts.
2. **Consumer-driven contracts** verified by the provider when both teams support the workflow.
3. **Sandbox smoke tests** using safe test accounts/data while respecting rate limits.
4. **Post-deployment monitoring** for 4xx/5xx rates, timeouts, API version drift, and client errors.

Do not hit a real sandbox for every test case on every pull request if the sandbox is unstable, shares data, or requires special credentials. Fast mock HTTP tests guard request formation; contract verification and sandbox checks verify provider compatibility on a risk-appropriate schedule or gate.

## 18. Fixture Isolation and Keeping CI Non-Flaky

| Risk | Consequence | Mitigation |
| --- | --- | --- |
| Hardcoded port | Parallel CI port collisions | Dynamic-port mock server. |
| Shared response queue | Tests consume the wrong response | Fresh server per test or explicit reset. |
| HTTP bean initialized before server | Client holds wrong URL | Start server before dynamic properties/bean initialization. |
| Context cache uses old server | Connection refused to stopped port | Manage lifecycle/`@DirtiesContext` properly. |
| Waiting for async requests via sleep | Scheduling flakiness | Await/StepVerifier/takeRequest with deadline. |
| Not asserting request count | Duplicate sends go unnoticed | `getRequestCount`/journal verification. |
| Overly broad stub matching | Wrong method/path/header gets 200 | Strict matchers and negative assertions. |
| Concurrent requests | Non-deterministic arrival order | Distinct correlation IDs, match request sets. |
| Fixtures using only plain ASCII | Encoding bugs missed | Spaces, `&`, `+`, `%`, Unicode. |
| Printing raw request logs | Token/PII leaks | Fake credentials and redaction. |

Do not assert order A-then-B if business logic only requires both requests to appear, since concurrency varies arrival order. Collect the expected number of requests within a timeout, then group by path/correlation ID to assert. Test ordering only when the contract actually mandates it.

When a use case also persists to PostgreSQL or publishes to Kafka, assert at **those exact boundaries** with Testcontainers/appropriate fixtures; an HTTP mock server does not prove DB commits or broker delivery. Conversely, do not spin up Docker solely to check an HTTP header.

### 18.1. Evidence to Preserve When CI Fails

```text
Test:          PartnerOrdersClientIT.sendsCorrectGetUrlQueryAndHeaders
Client:        Real RestClient adapter
Stub server:   MockWebServer localhost:<dynamic-port>
Expected:      GET /v1/orders, customer/tag/page, headers
Observed:      Decoded query value differed from expectation
Request count: 1
Fixture:       HTTP 200 + JSON body
Environment:   Java/Spring/OkHttp versions, CI run/commit
```

This is a log template, not an actual CI run. Only store enough request metadata to triage failures; mask Authorization/API keys, cookies, and sensitive payloads, and never print full production URLs containing secrets.

## 19. Error Matrix and Investigation Points

| Symptom | Likely cause | Evidence |
| --- | --- | --- |
| Stub receives no request | Client not invoked/subscribed or wrong URL | Client exception, lifecycle, request count. |
| POST instead of GET | Wrong operation/method mapping | `getMethod()`. |
| Path missing `/v1` | Incorrect base URL prefix/path join | `encodedPath()`, config properties. |
| Customer containing `&` splits query | Raw query concatenation | `queryParameterNames()`, decoded value. |
| `a+b` becomes `a b` | Incorrect encoding | Encoded query + decoded value. |
| Only one `tag` present | Repeated query params overwritten | `queryParameterValues()`. |
| Auth missing or duplicated | Broken default header/interceptor | `getHeaders().values()`. |
| Provider returns 415 | Wrong Content-Type | Captured headers and body. |
| JSON wrong field/type | Misconfigured Jackson/DTO | `JsonNode` or schema validator. |
| HTTP 200 but DTO fails to parse | Wrong response DTO/converter | Stub response and exception. |
| Two POSTs use different keys | Fresh key per attempt | Capture all attempts. |
| Local green, sandbox 422 | Stub and provider contract drifted | Provider schema/contract validation. |
| CI fails when running multiple tests | Shared server/context cache | Dynamic port, lifecycle, isolation. |
| Requests hit production | Property override failed | Assert mock server port, egress policy. |

## 20. Anti-Patterns to Avoid

1. Mocking the outbound adapter itself and claiming wire URL/headers/body were tested.
2. Asserting only a 200 response from a catch-all stub.
3. Concatenating unencoded input into query strings or double-encoding across two libraries.
4. Comparing raw URLs when query ordering is not contractual, while failing to check decoded values.
5. Checking only header presence without validating value, format, or cardinality.
6. Confusing `Accept` and `Content-Type`.
7. Comparing JSON strings by whitespace/key order while ignoring field types and currency units.
8. Using real API keys in mock server fixtures/logs.
9. Retrying POST with a new idempotency key and assuming a timeout means the provider did not process it.
10. Hardcoding ports, sharing response queues, or waiting on async work with `Thread.sleep`.
11. Disabling production TLS certificate validation just to run localhost tests.
12. Treating mock HTTP tests as end-to-end provider verification.
13. Ignoring request counts so duplicate client sends still pass.
14. Failing to notice a CI job actually ran 0 outbound integration tests.

## 21. Scenario Exercises

### Scenario A — Query Containing Special Characters

An adapter concatenates `"/v1/orders?customer=" + customerCode` with `customerCode = "A&B"`, causing the provider to receive an extra query key. **Fix:** URI builder and template variables. **Test:** decoded `customer` equals `A&B` and query key set matches.

### Scenario B — POST Missing Content-Type

The body has valid JSON but the server returns 415. The adapter sent only `Accept: application/json`. **Fix:** `contentType(APPLICATION_JSON)` for requests with a body. **Test:** assert both headers and the actual body.

### Scenario C — One of Two Tags Dropped

Contract requires `tag=new&tag=urgent`. Test only called `queryParameter("tag")`. **Fix test:** `queryParameterValues("tag")` checking both values and cardinality.

### Scenario D — Valid JSON Body with Wrong Currency Unit

The adapter sends `"amountMinor":"19.99"`. **Fix:** DTO/wire mapping uses long minor units per contract; parse body with `JsonNode`, assert number type and value 1999.

### Scenario E — Retry Creates Duplicates

The first POST succeeded on the provider side, but the response timed out; retry used a different key. **Fix:** manage the idempotency key per business operation and test two attempts with identical key/body. Verify real provider idempotency support via a separate contract check.

### Scenario F — Spring Context Uses Production URL

MockWebServer started, yet the client bean was created before test properties took effect. **Fix:** inject the dynamic URL into the Spring environment before bean initialization; handle context caching. **Test:** request arrives at stub and port equals `server.getPort()`.

### Scenario G — WebClient Has Not Sent the Request

The test only obtained a `Mono` without subscribing, so request count is 0. **Fix:** `StepVerifier.create(publisher)...verify(timeout)` and then assert the recorded request.

### Comprehensive Exercise

Design a hands-on test suite for the Partner Orders API:

1. **GET:** customer with spaces/`&`/Unicode, two tags, and page 0; assert URL/method/query/Accept/API key/correlation ID.
2. **POST:** amount minor units, currency, item list; assert Content-Type, headers/idempotency, parsed JSON fields/types, and absence of secret fields.
3. **Validation:** negative page or invalid amount rejected before transport, request count 0.
4. **Errors:** stub returns 422 and 503; verify error mapping and unchanged request.
5. **Retry:** after adding a policy, queue 503 then 201; assert attempt count and stable key/body.
6. **Spring wiring:** create the real client bean, inject the dynamic URL, and verify mock server port.
7. **Provider supplement:** design one contract verification case and one sandbox smoke case to check what the mock server cannot prove.

For each case, specify **Given – When – Then**, fixtures, real/mocked dependencies, deadlines, request counts, evidence, and conclusion boundaries. Do not run all cases against an unisolated shared queue/server.

## 22. Pre-CI Checklist for HTTP Client Integration Tests

- [ ] Client adapter is the **real bean/code**; only the provider is replaced per test scope.
- [ ] URL host/port/path/version match the dynamic mock server and endpoint contract.
- [ ] HTTP method is exact for each operation.
- [ ] Path variables, query encoding, repeated keys, null/empty, and pagination are verified.
- [ ] `Accept` and `Content-Type` are clearly distinguished with contract media types.
- [ ] Authentication/correlation/idempotency headers have exact values and cardinality.
- [ ] Secrets do not appear in URLs/queries/logs; fixtures use only fake credentials.
- [ ] Request JSON asserts field names, types, values, units, and disallowed fields.
- [ ] Success and key 4xx/5xx error cases are tested per policy.
- [ ] If retries exist, attempt count, stable idempotency key, and request body are verified.
- [ ] If using WebClient, publishers are actually subscribed with finite deadlines.
- [ ] Mock server has a dynamic port, independent lifecycle, and isolated fixtures/request journal.
- [ ] Spring TestContext receives dynamic URLs before creating client beans; caches do not retain stale ports.
- [ ] Mock-server tests are not confused with provider contract/sandbox verification.
- [ ] When PostgreSQL/Kafka are needed, Testcontainers and assertions exist at the DB/broker boundaries.
- [ ] CI reports executed test counts, useful redacted logs, and avoids fixed sleeps.
- [ ] Tests produce equivalent results whether run standalone or within the suite under the same environment.

## Conclusion

Outbound HTTP integration testing does not stop at checking whether a service called the right Java method. You must observe the **actual HTTP request emitted**: URL, HTTP method, headers, query parameters, and request body. Keeping `RestClient` or `WebClient`, JSON converters, and real transport while replacing the provider with MockWebServer/WireMock lets JUnit verify these components accurately in a deterministic environment. Tests must cover fields that should not be sent, error handling, call counts, and idempotency across retries. Combining Spring TestContext dynamic properties, fixture isolation, secret protection, provider contract/sandbox checks, and Testcontainers when database/messaging are involved provides trustworthy CI evidence without mistaking a mock server for the entire production system.
