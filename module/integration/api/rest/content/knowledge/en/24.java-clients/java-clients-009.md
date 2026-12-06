# HTTP Service Interfaces with @HttpExchange

## 1. Why write an HTTP client as an interface?

A Java application calls the Orders API:

```http
GET /api/orders/o-42 HTTP/1.1
Host: orders.example.test
Accept: application/json
Authorization: Bearer <access-token>
```

If every service manually builds URLs, adds headers, serializes JSON, and inspects statuses, calls quickly become inconsistent. Spring's **HTTP Service Interface** lets you declare outbound HTTP calls using an **annotated Java interface** and generate a proxy backed by a configured HTTP client. Spring Framework 6+ supports this mechanism; `RestClient` examples in this lesson assume Spring Framework **6.1+**.

- `@HttpExchange` sets a URI prefix and shared attributes.
- `@GetExchange`, `@PostExchange`, `@PutExchange`, `@PatchExchange`, and `@DeleteExchange` express HTTP methods.
- `HttpServiceProxyFactory` creates a dynamic implementation of the interface.
- `RestClientAdapter` uses the synchronous client; `WebClientAdapter` uses WebClient for reactive calls.

This lesson belongs to the **Java Clients** chapter of module **INTEGRATION_API_REST**: designing REST with resources/URIs, HTTP methods/statuses, data contracts, pagination, caching, idempotency, OpenAPI, authentication/authorization, error handling, and Java/Spring testing. The focus here is **declarative HTTP clients and wire-level request accuracy**, not replacing REST fundamentals.

**After this lesson:** you will be able to declare requests via interfaces, create blocking/reactive proxies, read response headers/statuses, handle 4xx/5xx and safe retries, configure tokens/timeouts, and test URIs, queries, bodies, headers, and compatibility.

## 2. From Java method to network request

```mermaid
sequenceDiagram
  participant S as Application service
  participant P as Service proxy
  participant A as HTTP client adapter
  participant N as Orders API
  S->>P: orders.find("o-42")
  P->>A: GET /api/orders/o-42
  A->>N: Request + Accept + credentials
  N-->>A: 200 + JSON
  A-->>P: Decode OrderView
  P-->>S: OrderView or Mono<OrderView>
```

| Component | Responsibility |
|---|---|
| **HTTP interface** | Method, URI template, query/header/body, return type |
| **Proxy/adapter** | Encode request, send HTTP, receive/decode response, report errors |
| **Domain service** | Decide when to call, retry budget, business invariants |
| **Server API** | Real authentication and authorization, returning the published HTTP contract |

`@HttpExchange` **does not generate a server controller**, configure JWTs, enforce domain validation, or guarantee OpenAPI matches implementation. Java methods look like local calls, yet in reality involve latency, timeouts, dropped connections, off-schema responses, and authorization failures.

## 3. HTTP contract used throughout

We design a client for these operations:

| Request | Success response | Key rules |
|---|---|---|
| `GET /api/orders/{id}` | 200 + JSON `OrderView` | May return 404 if not found |
| `GET /api/orders?status=PAID&page=0&size=20` | 200 + JSON `OrderPage` | Encode query, explicit pagination |
| `POST /api/orders` | 201 + Location + JSON | Request body and `Idempotency-Key` |
| `DELETE /api/orders/{id}` | 204 No Content | No body expected |

Client-side DTOs:

```java
import java.util.List;

record OrderLine(String sku, int quantity) {}
record CreateOrderRequest(String customerId, List<OrderLine> items) {}
record OrderView(String id, String status, long totalMinor, String currency) {}
record OrderPage(List<OrderView> items, int page, int size, boolean hasNext) {}
```

These are **HTTP transport DTOs**, not JPA entities. In a real project, schemas must publish validation, nullability, date-time/enums, `400/401/403/404/409/429/503` errors, and authorization contracts. The client has no right to treat any successfully parsed body as guaranteed business truth.

## 4. Declaring a synchronous interface

```java
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.service.annotation.*;

@HttpExchange(url = "/api/orders", accept = MediaType.APPLICATION_JSON_VALUE)
interface OrdersBlockingApi {

    @GetExchange("/{id}")
    OrderView find(@PathVariable("id") String id);

    @GetExchange
    OrderPage list(@RequestParam("status") String status,
                   @RequestParam("page") int page,
                   @RequestParam("size") int size);

    @PostExchange(contentType = MediaType.APPLICATION_JSON_VALUE)
    ResponseEntity<OrderView> create(
            @RequestBody CreateOrderRequest body,
            @RequestHeader("Idempotency-Key") String key);

    @DeleteExchange("/{id}")
    void delete(@PathVariable("id") String id);
}
```

Interface-level `@HttpExchange` sets the URI prefix; `@GetExchange("/{id}")` appends to `/api/orders/{id}`. Avoid placing multiple exchange annotations on the same method. **Declare path/query names explicitly**, e.g., `@PathVariable("id")`, to avoid relying on Java compiler parameter metadata.

| Annotation | Outbound meaning |
|---|---|
| `@PathVariable` | Substitutes variables in the URI template |
| `@RequestParam` | Appends query parameters |
| `@RequestHeader` | Adds an HTTP header |
| `@RequestBody` | Serializes DTO per content type |
| `@Get/Post/Put/Patch/DeleteExchange` | Selects HTTP method |
| `@HttpExchange` | Configures shared method/URL/media types/headers |

Declaring GET on a client interface does not mean the backend implements GET properly. Verify against the **published OpenAPI contract and real responses**, including errors. Never mistake a client interface for a server implementation.

## 5. Creating a blocking proxy with RestClientAdapter

Spring Framework **6.1+**:

```java
import org.springframework.web.client.RestClient;
import org.springframework.web.client.support.RestClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

RestClient restClient = RestClient.builder()
    .baseUrl("https://orders.example.test")
    .build();

OrdersBlockingApi orders = HttpServiceProxyFactory
    .builderFor(RestClientAdapter.create(restClient))
    .build()
    .createClient(OrdersBlockingApi.class);

OrderView order = orders.find("o-42");
```

`find` above is a **synchronous/blocking** call. The proxy sends GET, the client waits for the HTTP response, and deserializes into `OrderView`. Do not rebuild `RestClient` and the proxy per request: reuse the client, connection pool, configuration, and observability.

Spring Boot configuration example:

```java
@Configuration
class OrdersClientConfig {

    @Bean
    OrdersBlockingApi ordersBlockingApi(RestClient.Builder builder) {
        RestClient client = builder
            .baseUrl("https://orders.example.test")
            .build();

        return HttpServiceProxyFactory
            .builderFor(RestClientAdapter.create(client))
            .build().createClient(OrdersBlockingApi.class);
    }
}
```

The fragment requires Spring `@Configuration` and `@Bean` imports. In production, **base URL comes from trusted configuration** and timeouts/credentials are configured explicitly. Never accept arbitrary base URLs from user requests: that risks **SSRF**.

## 6. Reactive proxy with WebClientAdapter

An interface returning reactive types:

```java
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.service.annotation.*;
import reactor.core.publisher.Mono;

@HttpExchange(url = "/api/orders", accept = MediaType.APPLICATION_JSON_VALUE)
interface OrdersReactiveApi {

    @GetExchange("/{id}")
    Mono<OrderView> find(@PathVariable("id") String id);

    @PostExchange(contentType = MediaType.APPLICATION_JSON_VALUE)
    Mono<ResponseEntity<OrderView>> create(
            @RequestBody CreateOrderRequest body,
            @RequestHeader("Idempotency-Key") String key);
}
```

Configuring the proxy:

```java
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.support.WebClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

WebClient webClient = WebClient.builder()
    .baseUrl("https://orders.example.test")
    .build();

OrdersReactiveApi orders = HttpServiceProxyFactory
    .builderFor(WebClientAdapter.create(webClient))
    .build().createClient(OrdersReactiveApi.class);

Mono<OrderView> result = orders.find("o-42");
```

Creating a `Mono` **does not guarantee a request was sent**: I/O normally starts upon subscription. In WebFlux, compose and **return the publisher** to the framework; never call `subscribe()` manually inside a controller or `block()` on the event loop.

`RestClientAdapter` fits blocking APIs; `WebClientAdapter` supports reactive return types. **Never move `Mono<T>` onto a synchronous adapter expecting identical behavior.** Reactive also does not turn underlying JDBC or blocking code into non-blocking I/O.

## 7. Return types: body or full HTTP response?

| Return type | Purpose |
|---|---|
| `OrderView` | Need only success body, blocking |
| `ResponseEntity<OrderView>` | Need status/Location/ETag, blocking |
| `void` | Bodyless success response |
| `Mono<OrderView>` | Single reactive body or empty |
| `Mono<ResponseEntity<OrderView>>` | Reactive and need headers/status |
| `Flux<T>` | Multi-item stream when server actually streams |

Use `ResponseEntity` when the client needs to inspect `201 Created` and `Location`, or `ETag` and cache headers. **A 204 response has no body; 304 also has no body.** Never assume `Mono.empty()` always means 404: 4xx/5xx responses normally raise exceptions under default adapter settings.

Java types alone cannot express business error protocols. If a server switches POST from `201 + OrderView` to `202 + job status URI`, **the old client may still compile yet execute the wrong workflow**. Treat status, headers, and body shape as one unified contract.

## 8. Arguments, encoding, and optional parameters

Method:

```java
OrderPage list(@RequestParam("status") String status,
               @RequestParam("page") int page,
               @RequestParam("size") int size);
```

Calling `orders.list("PAID", 0, 20)` should produce:

```http
GET /api/orders?status=PAID&page=0&size=20 HTTP/1.1
Accept: application/json
```

Never build queries/paths by string concatenation to avoid broken **percent encoding** and path manipulation. Null/missing `@RequestParam`, multi-value queries, or collection encoding can vary by contract/version: **test the wire request**, never guess whether null becomes `status=` or is omitted.

`@RequestPart` and multipart/streaming requests are supported depending on adapter and version: verify format, converters, size limits, and test separately. Cookies/tokens/`X-Tenant-ID` must not be concatenated into URLs; keep credentials in proper authentication/header mechanisms.

## 9. Classifying HTTP errors and Problem Details

Example of a server rejecting a POST:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{"type":"https://api.example.test/problems/order-conflict",
 "title":"Order conflict","status":409,"code":"ORDER_CONFLICT"}
```

With default adapters, 4xx/5xx usually become `RestClientResponseException` (blocking) or `WebClientResponseException` (reactive), **not an empty OrderView**. Never use `onErrorResume(e -> Mono.empty())` for all errors: a 503 server error would be misread as a non-existent order.

Example mapping only 404:

```java
Mono<OrderView> findForUi(String id) {
    return orders.find(id)
        .onErrorMap(
            org.springframework.web.reactive.function.client
                .WebClientResponseException.NotFound.class,
            ex -> new OrderNotVisibleException(id));
}
```

`OrderNotVisibleException` is an application-defined domain exception. Handle error groups per contract:

| HTTP status | Reaction |
|---|---|
| `400/422` | Fix request; do not retry blindly |
| `401` | Login/token refresh policy |
| `403` | Insufficient permissions; do not swap identities to retry |
| `404` | Resource not found per contract |
| `409` | Business/idempotency conflict |
| `429` | Quota exceeded, respect `Retry-After` |
| `503`/timeout | Possibly transient; evaluate retry and idempotency |

The `detail` field of Problem Details may be localized or contain sensitive data. Clients should branch on **status and stable error codes**, not message strings; never log tokens, raw bodies, or headers containing PII.

## 10. Timeouts, pooling, and business deadlines

An HTTP proxy makes **network calls**, which can hang without limits:

- **Connect timeout:** time to open a connection.
- **Response/read timeout:** limit for waiting/reading a response.
- **Pool wait:** time waiting for an available connection.
- **Business deadline:** total time for the operation including retries.
- **Cancellation:** the client stops waiting, which does not mean the server rolls back side effects.

WebClient + Reactor Netty example:

```java
import java.time.Duration;
import reactor.netty.http.client.HttpClient;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;

HttpClient transport = HttpClient.create()
    .responseTimeout(Duration.ofSeconds(4));

WebClient client = WebClient.builder()
    .baseUrl("https://orders.example.test")
    .clientConnector(new ReactorClientHttpConnector(transport))
    .build();
```

`responseTimeout` **does not equal the overall deadline**: connect timeout, pool wait, and retries need separate configuration. `Mono.timeout(Duration)` can bound a reactive pipeline, yet when a POST times out, the server **may already have created the order**. With RestClient, use the blocking client's request factory/timeouts, not Reactor Netty options.

## 11. Retries and idempotency: two distinct layers

`retryWhen` in Reactor **resubscribes** to the publisher, usually sending another HTTP request. Example GET with bounded 503 retry:

```java
Mono<OrderView> findWithRetry(String id) {
    return orders.find(id)
        .retryWhen(reactor.util.retry.Retry
            .backoff(2, Duration.ofMillis(200))
            .filter(ex -> ex instanceof
                org.springframework.web.reactive.function.client
                    .WebClientResponseException.ServiceUnavailable))
        .timeout(Duration.ofSeconds(3));
}
```

This is only an illustrative policy. Production requires `Retry-After`, jitter, an overall budget, circuit breakers, and concurrency/rate limits. Multiple layers retrying independently can cause a **retry storm**.

**Never retry POST arbitrarily:** the key must stay stable for the same logical operation and payload; the server must store the idempotency outcome within a retention window/transaction and reject key reuse with a different payload. A timeout does not prove a POST failed to commit. An HTTP interface only **sends** `Idempotency-Key`; it does not prevent duplicate writes in the database by itself.

## 12. Authentication and identity-scoped tokens

`@HttpExchange` does not issue JWTs, verify audience/scope, or enforce ownership. There are two use cases:

- **Service-to-service:** machine identity or OAuth2 client credentials with securely stored secrets.
- **On behalf of user:** delegation/token exchange per policy; never send a token to an upstream with the wrong audience.

Prefer OAuth2 Client integration and appropriate filters/interceptors on `WebClient`/`RestClient` to attach credentials **per request**. Never hard-code:

```java
// Anti-pattern: static credential exposed in code and misused across tenants.
RestClient.builder()
    .defaultHeader("Authorization", "Bearer hardcoded-token")
    .build();
```

Likewise, never pass tokens in `@RequestParam`, URLs, or mutable singleton fields. If using `@RequestHeader("Authorization")`, the caller must obtain the right credential from a trusted security context. **The server must still enforce resource/tenant permissions**; test 401, 403/404, expired tokens, and cross-tenant calls. CORS is not authorization.

## 13. TLS, redirects, and SSRF

An outbound client can send credentials/data to the wrong server if destinations are unchecked:

| Risk | Rule |
|---|---|
| Base URL taken from arbitrary input | Allowlist/configuration, block SSRF |
| Disabling TLS hostname verification | Enforce CA trust and hostname validation |
| Redirect to external host | Control redirects; never forward tokens outside policy |
| String-concatenating URLs with special chars | URI templates + percent-encoding |
| Token shared across users | Request-scoped authentication |
| Logging full URLs/headers/bodies | Redact tokens, PII, sensitive queries |
| Unexpected responses, off-contract enums | Schema/semantic validation and size limits |

`@HttpExchange` solves **request mapping**, not SSRF protection. Test cross-host redirects and proxy/DNS behavior in an appropriate environment; never assume an HTTP library always drops Authorization when the origin changes.

## 14. ETag, Location, and response headers

When status/headers are needed rather than just the body, use `ResponseEntity`:

```java
@HttpExchange(url = "/api/orders")
interface OrdersWithHeadersApi {
    @GetExchange("/{id}")
    org.springframework.http.ResponseEntity<OrderView> get(
        @PathVariable("id") String id);
}
```

The client can read `get(...).getHeaders().getETag()` or `getHeaders().getLocation()` on matching responses. `ETag`/`Last-Modified` enable conditional requests, yet `304 Not Modified` **has no body**; reusing a stored entry requires a valid cache with verified permissions. Never combine `Cache-Control: no-store` with reliance on a stale cached body.

`ResponseEntity` is also needed for `201 + Location` and when reading `Retry-After` from specific successful responses. For 429/503 errors that raise exceptions by default, read error headers from the exception or status handler if the retry policy needs them.

## 15. Pagination, filters, and optional parameters

`orders.list("PAID", 0, 20)` must produce the right query; the server must publish page base (0 or 1), max size, default sort, `hasNext`, or cursor. For optional filters, distinguish **null, absent, and empty**; never guess whether the adapter sends `status=null`, `status=`, or omits the parameter. Test wire requests against your exact Spring version.

Query collections may encode as repeated keys or comma-separated strings depending on contract. Cursors are **opaque tokens** and must be URL-encoded as ordinary values without client-side parsing. Even if `OrderPage` JSON deserializes cleanly, the client must follow server-returned ordering and cursor/next-page rules.

## 16. Do not confuse the client interface with OpenAPI/server

| Source | What it describes |
|---|---|
| `@GetExchange` on client | Outbound request the proxy will send |
| Published OpenAPI | Contract consumers expect |
| Spring MVC/Jakarta REST server | Actual behavior, errors, and security |

If the server changes POST from `201 + Location + OrderView` to `202 + JobView`, the Java client **still compiles yet runs the wrong workflow**. Adding a new response enum can also break old decoders. Evaluate every change with **OpenAPI diff + wire-level client tests + server contract tests**, including error behavior and business semantics.

Do not share JPA/domain entities as client DTOs merely to "reuse one class": doing so couples the implementation and evolution of two services. The client package should describe the **HTTP contract**, not own server-side business rules.

## 17. Testing blocking clients with MockRestServiceServer

**Do not only mock `OrdersBlockingApi` with Mockito:** such tests do not prove the request builds the right URL, method, headers, or content type. With Spring Test + RestClient (6.1+), bind `MockRestServiceServer` to the builder **before building**:

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;

import org.junit.jupiter.api.Test;
import org.springframework.http.*;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.support.RestClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

class OrdersBlockingApiTest {
    @Test
    void findBuildsGetWithPathAndAccept() {
        RestClient.Builder builder = RestClient.builder()
            .baseUrl("https://orders.example.test");

        MockRestServiceServer server =
            MockRestServiceServer.bindTo(builder).build();

        OrdersBlockingApi api = HttpServiceProxyFactory
            .builderFor(RestClientAdapter.create(builder.build()))
            .build().createClient(OrdersBlockingApi.class);

        server.expect(requestTo("https://orders.example.test/api/orders/o-42"))
            .andExpect(method(HttpMethod.GET))
            .andExpect(header(HttpHeaders.ACCEPT, "application/json"))
            .andRespond(withSuccess(
                "{\"id\":\"o-42\",\"status\":\"PAID\"," +
                "\"totalMinor\":12500,\"currency\":\"VND\"}",
                MediaType.APPLICATION_JSON));

        OrderView order = api.find("o-42");
        assertEquals("o-42", order.id());
        assertEquals("PAID", order.status());
        server.verify();
    }
}
```

This test proves the proxy's **method, URI, headers, and JSON decoding**. It requires JUnit/Spring Test/Jackson dependencies matching your Spring version. Add POST tests for `Content-Type: application/json`, `Idempotency-Key`, JSON body, `201 + Location`; and query tests for `page=0&size=20`.

Failures that occur only **through a gateway** (prefixes, auth, TLS) require fuller integration tests; mock transport tests only verify client-side request formation.

## 18. Testing reactive clients with an HTTP stub and StepVerifier

Reactive proxies return `Mono`, so verify both **Reactor signals** and the request sent to a mock HTTP server. Example using **OkHttp MockWebServer** (separate test-only dependency, matching version):

```java
try (MockWebServer upstream = new MockWebServer()) {
    upstream.start();
    upstream.enqueue(new MockResponse()
        .setResponseCode(200)
        .addHeader("Content-Type", "application/json")
        .setBody("""
          {"id":"o-42","status":"PAID",
           "totalMinor":12500,"currency":"VND"}
          """));

    WebClient webClient = WebClient.builder()
        .baseUrl(upstream.url("/").toString())
        .build();

    OrdersReactiveApi api = HttpServiceProxyFactory
        .builderFor(WebClientAdapter.create(webClient))
        .build().createClient(OrdersReactiveApi.class);

    StepVerifier.create(api.find("o-42"))
        .expectNextMatches(o -> "o-42".equals(o.id()))
        .verifyComplete();

    RecordedRequest req = upstream.takeRequest();
    assertEquals("GET", req.getMethod());
    assertEquals("/api/orders/o-42", req.getPath());
}
```

This is a JUnit fragment requiring imports for `MockWebServer`, `MockResponse`, `RecordedRequest`, `WebClient`, `WebClientAdapter`, `StepVerifier`, and assertions. MockWebServer packages/APIs can vary across versions, so pick a compatible dependency. **Never use production tokens** in fixtures.

`StepVerifier` verifies the Publisher emits exactly one value and completes; `RecordedRequest` verifies method/path **on the wire**. If testing that a cold Publisher sends two requests when subscribed twice, enqueue **two responses** and count requests; avoid accidentally hanging tests due to missing stubs.

## 19. Error, permission, and HTTP contract test matrix

| Scenario | Key assertion |
|---|---|
| GET 200 | Correct method/URI/Accept, DTO matches schema |
| GET query params | Properly encodes `status`, `page`, `size`, cursor |
| POST 201 | Correct body/Content-Type/key, `Location` present |
| GET 404 | Clear domain error/mapping, no fake empty 200 |
| POST 400/409 | No auto-retry, preserves business error code |
| 401/expired token | Auth policy enforced properly, token not logged |
| 403 / cross-tenant user | Cannot read another tenant's data |
| 429 | `Retry-After` and quota respected |
| 503/network timeout | Deadline, bounded retries, and exact call count |
| Query with `&`, space, `/` | Proper URI encoding, no path injection |
| 204/304 | Does not try to parse non-existent JSON body |
| Response missing required field | Reports contract violation safely |
| Cross-origin redirect | Does not forward credentials outside policy |
| Concurrent calls | Tokens, tenants, and idempotency keys never mix |

**Client tests do not replace server authorization tests:** an HTTP stub can simulate 403, yet only integration tests against real security/backend logic prove tenant A cannot view tenant B's orders. For client libraries with multiple consumers, maintain consumer contract fixtures from OpenAPI and verify backward compatibility on server upgrades.

## 20. Observability and resource control

HTTP calls need telemetry like any external dependency:

- **Metrics:** RPS per operation, status groups, p95/p99 latency, errors, timeouts, retry counts.
- **Pool:** active/pending connections, connect errors, saturation, and queue wait.
- **Tracing:** propagate correlation/trace IDs per policy; never use raw queries/tokens as metric labels.
- **Circuit breaker/bulkhead:** prevent a slow downstream from exhausting threads/pools system-wide.
- **Payload size:** decoder buffer caps and response limits; large exports need streaming/jobs rather than unbounded `List<OrderView>` deserialization.
- **Deploy:** per-environment base URL, TLS trust, credentials, quotas, and timeouts, verified by integration/gateway tests.
- **Fallback:** return stale cache only when the domain permits; never use default fallbacks for payments/permissions.

A proxy looks like a local Java call, yet network failures must always be treated as **expected outcomes**. HTTP client logs should keep only diagnostic details; exclude `Authorization`, PII, raw bodies, and URLs with sensitive data.

## 21. Anti-patterns to avoid

| Anti-pattern | Fix with |
|---|---|
| Using `@HttpExchange` and assuming the server already has the endpoint | Test backend routes/OpenAPI |
| Building a new client/proxy per request | Reuse beans/connection pools |
| Calling `block()` inside WebFlux event loop | Compose reactive Publishers |
| Hard-coding bearer tokens | OAuth2 Client/per-caller credential manager |
| Taking base URL from user input | Endpoint allowlist, block SSRF |
| Concatenating URLs as strings | URI templates and encoding |
| Retrying POST unconditionally | Idempotency key + server policy |
| Turning every 404/503 into empty | Error mapping by status |
| Omitting timeouts/deadlines | Connect/read/pool/business timeouts |
| Mocking only the interface with Mockito | HTTP stub/MockRestServiceServer |
| Ignoring `Location`/`ETag` | `ResponseEntity` when metadata is needed |
| Sending tokens in query params | Authorization header/filter |
| Sharing cache/tokens across tenants | Request/tenant-scoped policy |
| Not testing 204/304 responses | Handle empty bodies per contract |

## 22. Exercise: building a secure Orders API client

### Requirements

The team is making HTTP calls via string concatenation and ignoring response statuses:

```java
String json = restClient.get()
    .uri("/api/orders/" + orderId)
    .retrieve().body(String.class);
```

Convert this into an HTTP Service Interface supporting order lookup, pagination, order creation with `Idempotency-Key`, and reading `Location`. The backend can return 404, 409, 429, 503, and is protected by bearer authentication and tenant authorization.

**Tasks:**

1. Declare a blocking interface `OrdersBlockingApi` with interface-level `@HttpExchange` and `@GetExchange`/`@PostExchange`.
2. Create a proxy with `HttpServiceProxyFactory` + `RestClientAdapter`; load the base URL from trusted config.
3. Write a reactive interface `OrdersReactiveApi` returning `Mono<OrderView>` and `Mono<ResponseEntity<OrderView>>`, creating a `WebClientAdapter` proxy.
4. Distinguish 200/201/204/404 and explain when `ResponseEntity` is needed.
5. Design authentication without hard-coding tokens; state how to prevent cross-tenant and redirect credential leaks.
6. Set connect/response/business timeouts; define a retry policy for GET and POST with idempotency.
7. Write `MockRestServiceServer` tests verifying method/URI/query/headers/body and 201 Location.
8. Write `StepVerifier` + HTTP stub tests for 200, 404, 503, asserting HTTP request counts after retries.
9. Compare against the published OpenAPI contract and identify breaking changes if the server alters enums/statuses/schemas.
10. List log redaction, metrics, size limits, and pre-release checks.

**Hints:** The interface describes the **client HTTP contract**; the adapter configures transport, TLS, and codecs; security components supply credentials; domain services decide retries/validation. Test both **Java method outputs** and actual requests on the wire.

## 23. Release checklist

- [ ] URI prefix, HTTP methods, and query/path/header/body annotations are accurate.
- [ ] Return types match blocking `RestClientAdapter` or reactive `WebClientAdapter`.
- [ ] HTTP client/proxy is reused; base URL is allowlisted; TLS and redirects are secure.
- [ ] Tokens/audience/scope match the caller; no credentials leak in URLs/logs.
- [ ] Timeouts, pool limits, deadlines, and retry budgets are configured.
- [ ] 201/Location, 204/304, and 400/401/403/404/409/429/503 are tested.
- [ ] POST retries use idempotency keys/transaction policies; GET retries are bounded.
- [ ] DTOs and JSON serialization/enums match OpenAPI without exposing JPA entities.
- [ ] URI encoding and optional/multi-value queries are verified on the wire.
- [ ] `MockRestServiceServer`/HTTP stub tests verify method, URL, headers, and body.
- [ ] Integration tests verify real server security and tenant isolation.
- [ ] Observability, redaction, payload limits, connection pooling, and version compatibility pass.

## 24. Conclusion

**`@HttpExchange` turns a Java interface into a declarative specification of outbound HTTP requests.** `HttpServiceProxyFactory` with `RestClientAdapter`/`WebClientAdapter` executes calls, yet does not automatically bring authentication, authorization, idempotency, business retries, or backend compatibility.

To keep HTTP Service Interfaces maintainable, align **URI/method/headers/body/status** closely with the published contract, configure endpoints and tokens securely, treat timeouts/network failures as normal occurrences, and verify with **wire-level tests** rather than merely mocking Java methods. Client code becomes cleaner while preserving the correctness and security of the REST API.
