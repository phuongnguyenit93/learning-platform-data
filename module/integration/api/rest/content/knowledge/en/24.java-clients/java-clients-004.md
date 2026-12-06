# Setting Accept, Content-Type, Authorization, and Metadata in Java HTTP Clients

## 1. Why is header configuration part of the API contract?

A Java service calls **POST /orders** over HTTPS. The JSON payload is completely valid, yet the server returns **415 Unsupported Media Type** because the client forgot **Content-Type**. Another application sends **Accept: application/xml** even though the API only supports JSON, receiving **406 Not Acceptable**. Worse still: an HTTP client automatically follows a redirect to an external host and keeps attaching **Authorization: Bearer ...**, leaking credentials.

A REST client must send the right headers, read response status/metadata, and protect credentials; serializing a DTO alone is not enough.

This lesson belongs to the **Java Clients** chapter of the **INTEGRATION_API_REST** module, connecting resources/URIs, HTTP methods/statuses, data, pagination, caching, idempotency, OpenAPI, security, and Java/Spring testing. The focus is **headers and metadata in the HTTP client**.

**Objectives:** distinguish the three core headers, read response metadata, implement them with JDK HttpClient/RestClient/WebClient, and test errors, redirects, credentials, and retries.

## 2. Three foundational headers, three different questions

| Header | Who sends it? | Question answered | Example |
| --- | --- | --- | --- |
| **Accept** | Primarily request | *Which representations does the client want to receive?* | **Accept: application/json** |
| **Content-Type** | Request **and** response with content | *What format is the body of this specific message?* | **Content-Type: application/json** |
| **Authorization** | Request | *Which credential does the client send for authentication/authorization?* | **Authorization: Bearer token-value** |

There is no rule that "every REST request must set all three headers":

- A typical bodyless **GET** **does not need Content-Type**; it can still send **Accept** and Authorization.
- **POST/PUT/PATCH** with a JSON body usually require **Content-Type: application/json** and **Accept** for the desired response type.
- A public resource may not require **Authorization**. A private resource still needs valid credentials even on a bodyless GET.
- A **response** carries its own **Content-Type** if the server sends a representation. The client must inspect the **actual media type returned**, never assuming Accept guarantees JSON.

### 2.1. Illustrative HTTP exchange

~~~http
POST /orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Accept: application/json, application/problem+json
Content-Type: application/json
Idempotency-Key: order-req-8bf3
X-Request-ID: 8b982e08-9211-4699-9dc2-c9f945a4a34b

{
  "customerId": "22222222-2222-4222-8222-222222222222",
  "totalMinorUnit": 125000
}

HTTP/1.1 201 Created
Location: /orders/11111111-1111-4111-8111-111111111111
Content-Type: application/json
Cache-Control: no-store
X-Request-ID: 8b982e08-9211-4699-9dc2-c9f945a4a34b

{
  "id": "11111111-1111-4111-8111-111111111111",
  "status": "CREATED",
  "totalMinorUnit": 125000
}
~~~

These are **two HTTP messages placed consecutively for readability**, not one request containing a response. **Idempotency-Key** and **X-Request-ID** are distinct kinds of metadata: the key prevents duplicates per **application contract**, while the request ID helps correlate logs; a request ID **does not** prevent double submission.

## 3. Accept: negotiating the desired representation

The **Accept** header tells the server which media types the client can process:

~~~http
GET /orders/11111111-1111-4111-8111-111111111111 HTTP/1.1
Accept: application/json
Authorization: Bearer <access-token>
~~~

When handling errors per **RFC 9457 Problem Details**, the contract may use:

~~~http
Accept: application/json, application/problem+json
~~~

This signals that the client understands business JSON **and** Problem Details. The server still checks supported representations and content negotiation rules; sending Accept alone does not guarantee the server returns the preferred type.

### 3.1. Multiple media types and quality factor q

~~~http
Accept: application/json;q=1.0, application/xml;q=0.5
~~~

**q** is a *relative quality weight* in the range **0 to 1**; higher values indicate preference when multiple options match. Do not interpret q as a probability or API version number. When an API only supports JSON, declare JSON explicitly rather than using an unintended wildcard.

Sending **application/xml** when the server only supports JSON can trigger **406 Not Acceptable**. Wildcards or omitting Accept allow greater server flexibility; you must still read the response Content-Type. **406 refers to the response representation**, not malformed request JSON; some servers may fall back to a default format.

### 3.2. Accept differs from Accept-Encoding and Accept-Language

- **Accept**: media types such as application/json, text/csv.
- **Accept-Encoding**: content codings such as gzip, br, identity; alters transmitted bytes, critical when downloading files with Range.
- **Accept-Language**: preferred languages such as vi-VN, en-US; does not alter JSON structure or status on its own.

Use them only when both API and client share a corresponding contract. If a response varies by language/encoding, the server may send **Vary**; caches must respect variants. Never concatenate gzip and identity bytes from two different responses.

## 4. Content-Type: describing the body being sent or received

For a JSON POST:

~~~http
POST /orders HTTP/1.1
Content-Type: application/json
Accept: application/json

{"customerId":"22222222-2222-4222-8222-222222222222","totalMinorUnit":125000}
~~~

If the body is JSON but the header says **text/plain**, the server may return **415 Unsupported Media Type**. If the header is right but the JSON **has syntax errors**, you typically get **400 Bad Request**. If the JSON parses cleanly but violates rules, the server may return **400 or 422** per contract.

**Classification:** 415 for unsupported request media type, 400 for malformed JSON, 400/422 for rule-violating input, 406 for non-negotiable response; 401/403 relate to authentication/authorization, not JSON formatting.

**Request Content-Type does not force the response to share the same Content-Type.** A JSON POST can return 201 JSON, 202 with a job metadata body, 204 with no body, or an **application/problem+json** error. The client reads response status and Content-Type before choosing a decoder.

### 4.1. Charset and the actual body

When encoding JSON, use **UTF-8** and an appropriate JSON serializer. The registered media type **application/json** does not define a standardized charset parameter like text/plain; prefer **Content-Type: application/json**, send UTF-8 bytes, and do not append arbitrary charset parameters.

When using **multipart/form-data** for uploads, include a **boundary** matching the body; let the HTTP library generate Content-Type with the boundary rather than forcing a bare header and sending a mismatched body. With **application/octet-stream**, the media type only indicates binary data and does not imply a safe filename.

**Bodyless GETs do not need Content-Type**; setting one by default on all GETs muddies the contract and can cause unexpected proxy/CORS behavior.

## 5. Authorization: Bearer tokens and security boundaries

With an OAuth2 access token, the client usually sends:

~~~http
Authorization: Bearer eyJ...<redacted>
~~~

**Bearer** means whoever holds the token can use it within its valid permissions. **Never** put tokens in query strings, logs, redirect URLs, exception messages, or telemetry. Always use **HTTPS with active TLS validation**, and never disable certificate/hostname verification.

Key rules:

1. Obtain access tokens from a **credential provider** or proper OAuth client; never hard-code tokens in source code or Git.
2. Use tokens matching the target API's **audience, issuer, and scope**. A token for service A does not automatically work for service B.
3. Set Authorization **per request or per client scoped to a single explicit origin/identity**; never reuse tenant A's default token for tenant B.
4. When the server returns **401** with **WWW-Authenticate**, the client can inspect the challenge, refresh the token via an allowed OAuth flow, and retry **with bounds**. Never refresh infinitely, and never retry a 403 missing-scope error as an expired token.
5. For Basic authentication if required by a legacy API, use it only over TLS and avoid logging passwords; prefer OAuth2/OIDC or official mechanisms where available.

### 5.1. 401 and 403 are different

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Content-Type: application/problem+json
~~~

**401** indicates missing/invalid authentication; WWW-Authenticate describes the challenge. **403** means the request is denied even though the identity is recognized—such as lacking the orders.write scope or lacking access to the order. Clients must not assume "logging in again will solve 403".

**The HTTP client only sends credentials**; it does not grant business permissions. The server must check tenant/resource permissions on every request.

### 5.2. Careful with redirects and credential forwarding

Do not assume Java libraries handle redirects like browsers. If following **Location**, check **scheme, host, port, method, body, and Authorization policy**; avoid sending bearer tokens to unfamiliar hosts or downgrading to HTTP.

With credentials, the safe default is **do not auto-follow redirects**, or follow only destinations verified on an allowlist within the same trust boundary. **303** normally switches POST to GET; **307/308** preserve method/body and can dangerously replay a POST. Redirects do not replace idempotency or authorization.

## 6. Intentional request and response metadata

Metadata is **protocol information that executes the contract**, not a place to hide secrets.

| Metadata | Common sender | What must the client do? |
| --- | --- | --- |
| **X-Request-ID / traceparent** | Request, sometimes response | Attach standard correlation/trace headers, bound length, and redact. |
| **Idempotency-Key** | Mutating requests with side effects | Retry with same key/payload per contract; server stores key atomically. |
| **If-Match / If-None-Match** | Conditional requests | Prevent lost updates, cache revalidation; handle 412/304. |
| **Location** | 201/3xx and some 202 responses | New URI, redirect, or monitor; read **according to status**. |
| **ETag / Last-Modified** | Response | Store validator per representation, distinguish strong/weak. |
| **Retry-After** | 429/503 responses and some cases | Wait using proper format and retry only when safe. |
| **Cache-Control / Vary** | Response | Never cache private data against policy; respect variants. |
| **WWW-Authenticate** | 401 response | Understand challenge, never log credentials. |
| **Link** | Response | May hold next page, docs, deprecation; follow only trusted relations. |
| **Content-Disposition** | File response | Sanitize filename when saving. |

**Note:** traceparent follows the W3C standard; Idempotency-Key needs scope/retention; X-Request-ID does not guarantee exactly-once execution or authorization.

### 6.1. Conditional GET and ETag

~~~http
GET /orders/11111111-1111-4111-8111-111111111111 HTTP/1.1
Accept: application/json
Authorization: Bearer <access-token>

HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-v7"
Cache-Control: private, no-cache

{"id":"11111111-1111-4111-8111-111111111111","status":"CREATED"}
~~~

Next time:

~~~http
GET /orders/11111111-1111-4111-8111-111111111111 HTTP/1.1
If-None-Match: "order-v7"
Authorization: Bearer <access-token>

HTTP/1.1 304 Not Modified
ETag: "order-v7"
Cache-Control: private, no-cache
~~~

**304 has no JSON body.** Use it only when a valid cache exists. PATCH/PUT preventing overwrites uses strong **If-Match**, typically returning **412** on mismatch.

### 6.2. Rate limits and Retry-After

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 5
Content-Type: application/problem+json

{
  "type":"https://api.example.com/problems/rate-limited",
  "title":"Rate limited",
  "status":429
}
~~~

**Retry-After** can be a number of seconds or an HTTP-date; never interpret **5** as a timestamp. Clients need deadlines, backoff, jitter, and retry limits. Do not retry side-effecting POSTs solely upon seeing 429/503 without proper idempotency.

### 6.3. Never blindly trust received metadata

**Location, Link, Content-Disposition, filename, and correlation headers** may come from external components or be attacker-controlled. Validate scheme/host/port, sanitize filenames, bound logs, and prevent redirects from leading to SSRF or bearer token leaks.

## 7. JDK HttpClient: per-request headers

**java.net.http.HttpClient** (JDK 11+) supports HTTPS, HTTP/1.1 or HTTP/2, redirect policies, timeouts, sync and async execution. It **does not automatically serialize Java JSON objects**; you need a serializer (Jackson or equivalent) and an appropriate BodyPublisher.

### 7.1. A client reading and creating Orders

~~~java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.UUID;

public final class OrdersJdkClient {
    private static final String ACCEPT =
            "application/json, application/problem+json";
    private final URI base = URI.create("https://api.example.com/");
    private final HttpClient http = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .followRedirects(HttpClient.Redirect.NEVER)
            .version(HttpClient.Version.HTTP_2)
            .build();

    public HttpResponse<String> getOrder(
            UUID id, String accessToken)
            throws IOException, InterruptedException {
        HttpRequest request = HttpRequest.newBuilder(
                base.resolve("orders/" + id))
                .timeout(Duration.ofSeconds(10))
                .header("Accept", ACCEPT)
                .header("Authorization", "Bearer " + accessToken)
                .header("X-Request-ID", UUID.randomUUID().toString())
                .GET()
                .build();
        return http.send(request,
                HttpResponse.BodyHandlers.ofString(
                        StandardCharsets.UTF_8));
    }

    public HttpResponse<String> createOrder(
            String jsonBody, String accessToken, String idempotencyKey)
            throws IOException, InterruptedException {
        HttpRequest request = HttpRequest.newBuilder(
                base.resolve("orders"))
                .timeout(Duration.ofSeconds(10))
                .header("Accept", ACCEPT)
                .header("Content-Type", "application/json")
                .header("Authorization", "Bearer " + accessToken)
                .header("Idempotency-Key", idempotencyKey)
                .header("X-Request-ID", UUID.randomUUID().toString())
                .POST(HttpRequest.BodyPublishers.ofString(
                        jsonBody, StandardCharsets.UTF_8))
                .build();
        return http.send(request,
                HttpResponse.BodyHandlers.ofString(
                        StandardCharsets.UTF_8));
    }
}
~~~

**Constraints:** tokens/keys are supplied by trusted providers; base URI is fixed HTTPS, and ID is a UUID. **jsonBody is produced by a serializer**, never raw user string concatenation. `BodyHandlers.ofString` **reads the entire body into RAM**, suitable only for small JSON; large files must use `ofFile/ofInputStream` with quotas and cleanup.

**Redirect.NEVER** lets the client inspect Location itself; HTTP_2 can fall back to HTTP/1.1. **Never disable TLS validation.**

### 7.2. Reading status and media type before parsing

~~~java
import java.net.http.HttpResponse;
import java.util.Locale;
import java.util.Optional;

static String mediaType(HttpResponse<?> response) {
    return response.headers().firstValue("Content-Type")
            .map(value -> value.split(";", 2)[0]
                    .trim().toLowerCase(Locale.ROOT))
            .orElse("");
}

static void inspect(HttpResponse<String> response) {
    int status = response.statusCode();
    String type = mediaType(response);
    Optional<String> requestId =
            response.headers().firstValue("X-Request-ID");

    if (status == 204 || status == 304) {
        // Do not parse JSON body.
        return;
    }
    if (status >= 200 && status < 300
            && type.equals("application/json")) {
        // Use ObjectMapper/Jackson to parse Order DTO,
        // validate schema, and enforce size limits.
        return;
    }
    if (status >= 400
            && type.equals("application/problem+json")) {
        // Parse Problem Details per HTTP status and problem type.
        return;
    }
    if (status >= 300 && status < 400) {
        // Read Location, verify target before following.
        return;
    }
    // Unexpected status or media type: report protocol error.
}
~~~

This is illustrative logic, not a complete error handler. **401/403** may have an empty body or another media type; the client must still react based on **status** and challenge. Never log full response bodies containing private data. HTTP header names are **case-insensitive**.

**Async calls:** `HttpClient.sendAsync(request, bodyHandler)` returns `CompletableFuture`, but canceling the future does not roll back server side effects. `connectTimeout` differs from per-request timeout; enforce a retry budget and concurrency limit.

## 8. Spring RestClient: fluent API with explicit headers

**RestClient** (Spring Framework 6.1+, e.g., Spring Boot 3.2+) is a synchronous HTTP client. It uses **HttpMessageConverter** to serialize/deserialize DTOs when an appropriate JSON converter is present.

### 8.1. JSON POST, Bearer token, Location

~~~java
import java.util.UUID;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.client.RestClient;

record CreateOrder(UUID customerId, long totalMinorUnit) {}
record OrderView(UUID id, String status, long totalMinorUnit) {}

class OrdersRestClient {
    private final RestClient client;

    OrdersRestClient(RestClient.Builder builder) {
        this.client = builder
                .baseUrl("https://api.example.com")
                .build();
    }

    ResponseEntity<OrderView> create(
            CreateOrder dto, String accessToken, String key) {
        return client.post()
                .uri("/orders")
                .accept(
                        MediaType.APPLICATION_JSON,
                        MediaType.parseMediaType(
                                "application/problem+json"))
                .contentType(MediaType.APPLICATION_JSON)
                .headers(h -> h.setBearerAuth(accessToken))
                .header("Idempotency-Key", key)
                .header("X-Request-ID", UUID.randomUUID().toString())
                .body(dto)
                .retrieve()
                .toEntity(OrderView.class);
    }
}
~~~

**toEntity** retains status, headers, and DTO; check for 201/Location and never treat 202/204/3xx as a newly created Order.

**retrieve()** throws an exception by default on 4xx/5xx. Use **onStatus** or RestClientResponseException to read status/headers/Problem Details; do not retry blindly.

### 8.2. Which headers should be set as defaults?

`RestClient.Builder` can configure defaults, but **never bind a specific Bearer token on a client shared across tenants**:

~~~java
import org.springframework.http.HttpHeaders;

RestClient client = RestClient.builder()
        .baseUrl("https://api.example.com")
        .defaultHeader(
                HttpHeaders.ACCEPT, MediaType.APPLICATION_JSON_VALUE)
        .build();
~~~

**Default Accept** makes sense if every endpoint returns JSON; **default Content-Type on GET/file uploads** can violate contracts. **Authorization should be set per request**, using the right identity and audience. A shared builder must not hold tenant A's credentials when calling on behalf of tenant B.

**RestTemplate** is the legacy synchronous client; RestClient is also synchronous but uses a fluent API. Use WebClient if non-blocking I/O is required.

## 9. Spring WebClient: headers in a reactive pipeline

**WebClient** suits WebFlux or non-blocking flows. It follows the exact same contract:

~~~java
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

WebClient webClient = WebClient.builder()
        .baseUrl("https://api.example.com")
        .build();

Mono<ResponseEntity<OrderView>> created = webClient.post()
        .uri("/orders")
        .accept(
                MediaType.APPLICATION_JSON,
                MediaType.parseMediaType("application/problem+json"))
        .contentType(MediaType.APPLICATION_JSON)
        .headers(h -> h.setBearerAuth(accessToken))
        .header("Idempotency-Key", key)
        .bodyValue(dto)
        .retrieve()
        .toEntity(OrderView.class);
~~~

The example assumes **dto**, **accessToken**, **key**, and **OrderView** are defined. **Never call block()/subscribe() manually in a WebFlux handler**; return the Mono so the framework manages it. `retrieve()` emits an error signal on 4xx/5xx by default. Use **onStatus** or **exchangeToMono** when classifying errors/statuses and reading metadata; ensure the body is properly consumed/released. `ResponseEntity` preserves Location/ETag on successful responses.

### 9.1. Filters and multi-tenant metadata

- **JDK HttpClient:** construct HttpRequest per call, token provider per audience.
- **RestClient:** request interceptors for tracing/timeouts; tokens scoped by identity and target.
- **WebClient:** ExchangeFilterFunction can attach trace/request IDs from context; never send the current request's token to every upstream.

Never log tokens via wiretap, proxy diagnostics, or tracing attributes. **Reactor Context does not automatically become ThreadLocal/MDC.** Redirect policies of underlying clients may vary: test actual behavior rather than copying assumptions across libraries.

## 10. Error handling and retrying by status, not "if JSON exists"

| Status | Strategy |
| --- | --- |
| **200/201/202** | Check media type, Location; 202 means work is not yet complete. |
| **204/304** | Do not parse body; 304 requires a valid cache validator. |
| **3xx** | Check Location, origin, method, and token policy before following. |
| **400/406/415/422** | Fix request/media type/data; retrying identically is usually pointless. |
| **401/403** | On 401 evaluate challenge/bounded refresh; 403 is usually permissions/scope. |
| **404/410/409/412** | Missing/gone/conflict/precondition; handle per contract. |
| **429/503** | Respect Retry-After and retry budget. |
| **5xx/network timeout** | Retry reads with bounds; writes only with duplicate protection. |

### 10.1. Problem Details is not business data JSON

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/invalid-order",
  "title": "Invalid order",
  "status": 422,
  "detail": "totalMinorUnit không hợp lệ",
  "code": "INVALID_AMOUNT"
}
~~~

Parse **application/problem+json** into a dedicated error type with type/status/detail/code (and extensions if present), using the actual HTTP status as the ground truth rather than blindly trusting a `status` field inside the body. Limit exposing raw `detail` if it may contain sensitive data or inappropriate phrasing.

### 10.2. Retry and idempotency

A POST may have committed even if the client times out before receiving the response. Resending **without idempotency** can create two orders. When `Idempotency-Key` is supported, the server must bind key + payload + actor/operation per contract and prevent duplicate writes via atomic state storage.

Retries need **max attempts, total deadline, exponential backoff, jitter, and cancellation**. Never retry solely because Retry-After is present if the operation has unsafe side effects. Clients normally **cannot know for certain** whether the server committed when a connection drops.

## 11. Testing headers and responses with Java/Spring

**Tests must inspect requests at the HTTP boundary**, not merely Java DTOs or internal logs.

### 11.1. MockRestServiceServer testing RestClient

Spring Test example using **RestClient.Builder** with a mock server bound to the builder **before building**:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;
import java.net.URI;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;

class OrdersRestClientTest {
  @Test
  void createSendsContractHeaders() {
    RestClient.Builder builder = RestClient.builder()
            .baseUrl("https://api.example.com");
    MockRestServiceServer server =
            MockRestServiceServer.bindTo(builder).build();
    RestClient client = builder.build();

    server.expect(requestTo("https://api.example.com/orders"))
            .andExpect(method(HttpMethod.POST))
            .andExpect(header(HttpHeaders.ACCEPT,
                    "application/json, application/problem+json"))
            .andExpect(header(HttpHeaders.CONTENT_TYPE,
                    "application/json"))
            .andExpect(header(HttpHeaders.AUTHORIZATION,
                    "Bearer test-token"))
            .andExpect(header("Idempotency-Key", "req-001"))
            .andRespond(withStatus(HttpStatus.CREATED)
                    .header(HttpHeaders.LOCATION, "/orders/1")
                    .contentType(MediaType.APPLICATION_JSON)
                    .body("{\"id\":\"11111111-1111-4111-8111-111111111111\","
                            + "\"status\":\"CREATED\","
                            + "\"totalMinorUnit\":125000}"));

    ResponseEntity<OrderView> result = client.post()
            .uri("/orders")
            .accept(MediaType.APPLICATION_JSON,
                    MediaType.parseMediaType("application/problem+json"))
            .contentType(MediaType.APPLICATION_JSON)
            .headers(h -> h.setBearerAuth("test-token"))
            .header("Idempotency-Key", "req-001")
            .body(new CreateOrder(
                    UUID.fromString("22222222-2222-4222-8222-222222222222"),
                    125000))
            .retrieve().toEntity(OrderView.class);

    assertEquals(201, result.getStatusCode().value());
    assertEquals(URI.create("/orders/1"),
            result.getHeaders().getLocation());
    server.verify();
  }
}
~~~

This snippet uses **records CreateOrder/OrderView from section 8** and configured Spring Test/JUnit/Jackson. The token is a **synthetic test-token**; never put real access tokens in fixtures. This test verifies the client's request/response contract, **not** TLS, redirects, scopes, or server authorization. Run wire-level tests through an HTTP test server and real gateway to verify those.

### 11.2. Required test matrix

| ID | Case | Expectation |
| --- | --- | --- |
| H01 | GET JSON | Correct **Accept**; no forced Content-Type without a body. |
| H02 | POST JSON | Correct Content-Type, UTF-8 body, Bearer, Idempotency-Key. |
| H03 | API returns 201 | Reads **Location** and DTO. |
| H04 | API returns 204/304 | Does not attempt to deserialize empty JSON; handles validator/cache properly. |
| H05 | 406/415 | Reports negotiation/representation error clearly, no blind retry. |
| H06 | 401/403 | Bounded refresh per policy; 403 does not trigger a token loop. |
| H07 | 429 with Retry-After or POST timeout | Bounded backoff with deadline; key prevents duplicate job/order. |
| H08 | 302/303/307 to foreign host | Does not replay bearer token or POST body to untrusted target. |
| H09 | Problem Details, unexpected Content-Type, invalid JSON | Parsed by status/media type, controlled failure. |
| H10 | User-controlled header containing CR/LF/URL | No header injection, no SSRF, no secret logging. |

## 12. Exercise: Java client calling a report export service

An API has **POST /exports** accepting JSON and returning **202 Location: /jobs/{id}**, **GET /jobs/{id}** returning status JSON; when done it may return **303 Location: /reports/{id}**. GET report returns CSV. The API uses OAuth2 Bearer, supports ETag on status, and may return 429.

Determine: (1) Accept/Content-Type/Authorization for POST and GET job; (2) which header goes only on POST; (3) how to distinguish **202** and **303** Location headers; (4) how to download CSV without sending the token to a foreign origin; (5) handling 304, 401, 429, and POST timeout; (6) tests needed for headers and redirects.

**Solution guide:** POST carries Accept JSON/Problem, Content-Type JSON, Bearer, and Idempotency-Key. GET job carries Accept JSON, Bearer, **no Content-Type needed**; it can send `If-None-Match` when a cached representation exists. **202 Location** is a monitor URL per contract, not forcing automatic redirect; **303 Location** instructs retrieving the result via GET, subject to target and credential policy checks. CSV needs `Accept: text/csv` and bounded streaming download. 304 uses a valid cache; 401 handles challenge/bounded refresh; 429 respects Retry-After/backoff. If POST times out, retry only with server-supported idempotency policy.

## 13. Pre-release checklist for Java HTTP clients

- [ ] **Accept** states the desired response representation; **Content-Type** describes the sent body and is not blindly attached to GET.
- [ ] Read **response Content-Type and status** before deserializing; separate business JSON from Problem Details.
- [ ] Obtain Authorization from a credential provider with matching audience/scope, using verified TLS; never log tokens.
- [ ] Clients shared across tenants do not carry a default bearer token of a single tenant.
- [ ] Redirects check scheme/host/port/method and never leak tokens/bodies to untrusted sources.
- [ ] Location, ETag, Retry-After, WWW-Authenticate, Cache-Control, and other metadata are interpreted per status/contract.
- [ ] GET 304/204 never parse a body; POST 201 checks Location, POST 202 follows the monitor.
- [ ] Retries have budgets/backoff and idempotency where needed; request ID does not replace Idempotency-Key.
- [ ] Test both happy paths and 401/403/406/415/429, cross-origin redirects, malformed header inputs, and timeouts.

**Conclusion:** A REST-compliant Java HTTP client does more than call a method and parse JSON. It must **explicitly declare the expected representation (Accept), describe the outgoing body (Content-Type), transmit credentials safely (Authorization), interpret metadata per status, and test error/redirect/retry paths**. Keeping these decisions consistent across JDK HttpClient, Spring RestClient, and WebClient makes integrations predictable, prevents leaks, and eliminates hard-to-reproduce production bugs.
