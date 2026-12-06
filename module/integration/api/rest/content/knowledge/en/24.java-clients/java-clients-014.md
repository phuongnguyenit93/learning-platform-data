# Testing Clients with Mock Servers and Actual HTTP Messages

## 1. Do not confuse mocking a Java method with testing a REST call

Suppose `OrderService` uses a Java HTTP client to call Inventory API for stock lookup. A unit test like:

```java
when(inventoryGateway.available("sku-7")).thenReturn(3);
assertEquals(3, orderService.checkStock("sku-7"));
```

tests **the logic of the service calling the client**, yet **does not verify** that `InventoryGateway` builds the right URI, HTTP method, query, media type, bearer token, JSON body, or handles `404`/`429`. A bug such as sending `GET /items/sku-7?limit=0` instead of `GET /items/sku-7` will never surface, because the gateway was mocked away entirely.

With a **mock HTTP server**, the real client still runs serialization, URI building, filters/interceptors, HTTP codecs, and transport; only the remote service is replaced by a test server returning predictable responses. This lets you inspect the requests the client **actually produces**.

```mermaid
flowchart LR
    T[JUnit test] --> C[Real Java HTTP client]
    C --> H[Real HTTP request or request adapter]
    H --> M[Mock server / stub]
    M -->|HTTP status + headers + body| C
    C --> A[Assert results and errors]
    T --> A
```

This lesson belongs to the **Java Clients** chapter of module **INTEGRATION_API_REST**: learning REST design by resource/URI, HTTP methods/statuses, data contracts, pagination, caching, idempotency, OpenAPI, authentication/authorization, error handling, and Java/Spring testing. **Objectives:** choose the right testing layer; assert HTTP requests and responses against contracts; inject faults deterministically; safeguard credentials and idempotency; and build reliable tests for `RestClient`, `WebClient`, or JDK `HttpClient`.

### 1.1. Four testing levels and scope of evidence

| Level | Real components | Replaced component | What it can prove |
| --- | --- | --- | --- |
| Service unit test | Business logic calling gateway | Mocked gateway interface | Caller's business decisions; **does not** verify HTTP |
| `MockRestServiceServer` | Spring `RestClient`/message converters/mocked request factory | Transport mocked, no network sockets | Method/URI/headers/body, status mapping, DTOs |
| Mock **HTTP server on loopback** | Client, encoders, network stack, and HTTP request/response | External upstream server | Wire-level HTTP interaction, timeouts, streams, redirects, retries |
| Provider contract / integration environment | Real client and API or provider verification | Controlled data/conditions | Two-party compatibility, environment auth/proxy/TLS |

Mock servers reproduce rare failures deterministically, yet cannot prove the production provider actually honors the schema, TLS, or network policies; integration tests supply that proof.

### 1.2. Running example contract

Inventory API of the sample application:

```http
GET /api/inventory/sku-7?warehouse=hn-1 HTTP/1.1
Host: inventory.example.test
Accept: application/json
Authorization: Bearer <synthetic-token>
X-Request-Id: trace-demo-42
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "inventory-sku-7-v3"
Cache-Control: private, max-age=30

{"sku":"sku-7","warehouse":"hn-1","available":3}
```

Not-found case:

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/item-not-found",
  "title": "Inventory item not found",
  "status": 404,
  "code": "ITEM_NOT_FOUND"
}
```

The client must preserve HTTP semantics: `404` **differs** from a connection timeout; `401` **differs** from out of stock; `503` may retry conditionally; `ETag` and `If-None-Match` apply strictly per representation validator. Good tests cover happy paths, structured errors, and malformed responses.

## 2. Assert request semantics, not unguaranteed details

A valuable HTTP test places assertions in the right spots:

| Message region | Should assert | Should not over-constrain |
| --- | --- | --- |
| Method and target | `GET`, path `/api/inventory/sku-7`, query `warehouse=hn-1` | Query parameter order unless API requires it |
| Headers | `Accept`, per-request `Authorization`, `Idempotency-Key` when needed | Header ordering or casing (HTTP names are case-insensitive) |
| Request body | `Content-Type`, valid JSON containing required fields | Whitespace or JSON property order unless part of contract |
| Response | Status, media type, body/DTO, error code | Exact raw HTTP byte framing |
| Transport | Timeouts, reconnect/retry, stream/connection release | `Content-Length` vs. chunked when client chooses and server accepts both |
| Security | No token forwarding to foreign hosts, no secret logging, SSRF blocked | Real tokens or hardcoded credentials in tests |

HTTP/2 uses pseudo-headers and binary framing distinct from HTTP/1.1; ordinary tests should verify **method, target, headers, and body semantics** rather than comparing raw byte strings verbatim.

### 2.1. URI encoding and untrusted data

When SKUs contain spaces or special characters, the client must use a proper URI builder rather than string concatenation:

```java
client.get()
      .uri("/api/inventory/{sku}?warehouse={warehouse}", sku, warehouse)
      .retrieve()
      .body(InventoryItem.class);
```

Test values like `sku-7`, `sku/A`, `sku 7`, Vietnamese diacritics, and `?`, `&`, `#` per URI policy; verify variables are encoded properly rather than turning into extra path segments or query parameters. URI encoding **does not replace input validation** or SSRF defense: base URLs must come from trusted configuration, never free-form URLs sent by end clients.

## 3. Spring RestClient and MockRestServiceServer: testing contracts without sockets

Example using **Java 17, Spring Framework 6.1+ / Spring Boot 3.2+, JUnit 5, and spring-test**. One `RestClient` is built once, with separate tokens per call. The client handles `200` JSON and distinguishes `404` from connection errors; it never auto-retries uncertain outcomes.

### 3.1. Real client under test

```java
package example.inventory.client;

import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;

record InventorySnapshot(String sku, String warehouse, int available) {}

class InventoryNotFoundException extends RuntimeException {
    InventoryNotFoundException(String sku, Throwable cause) {
        super("Inventory item not found: " + sku, cause);
    }
}

public class InventoryRestGateway {
    private final RestClient client;

    public InventoryRestGateway(RestClient client) {
        this.client = client;
    }

    public InventorySnapshot get(
            String sku, String warehouse, String accessToken) {
        try {
            InventorySnapshot snapshot = client.get()
                .uri(builder -> builder.path("/api/inventory/{sku}")
                    .queryParam("warehouse", warehouse)
                    .build(sku))
                .accept(MediaType.APPLICATION_JSON)
                .headers(h -> h.setBearerAuth(accessToken))
                .retrieve()
                .body(InventorySnapshot.class);

            if (snapshot == null) {
                throw new IllegalStateException("Missing response body");
            }
            return snapshot;
        } catch (RestClientResponseException e) {
            if (e.getStatusCode().value() == 404) {
                throw new InventoryNotFoundException(sku, e);
            }
            throw e; // Caller decides policy for other statuses.
        }
    }
}
```

`RestClient.Builder.baseUrl(...)` is configured at the composition root (Spring bean or test); the gateway never accepts arbitrary URLs from users. DTOs needing deeper business validation must check invariants explicitly; negative `available`, invalid currencies, or off-schema JSON must not pass as valid merely because they parsed.

### 3.2. Mock server proving URI, headers, JSON, and 404 handling

```java
package example.inventory.client;

import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;

class InventoryRestGatewayTest {

    @Test
    void sendsGetAndParsesInventory() {
        RestClient.Builder builder = RestClient.builder()
            .baseUrl("https://inventory.example.test");
        MockRestServiceServer server =
            MockRestServiceServer.bindTo(builder).build();
        InventoryRestGateway gateway =
            new InventoryRestGateway(builder.build());

        server.expect(requestTo(
                "https://inventory.example.test/api/inventory/sku-7?warehouse=hn-1"))
            .andExpect(method(HttpMethod.GET))
            .andExpect(header(HttpHeaders.ACCEPT, "application/json"))
            .andExpect(header(HttpHeaders.AUTHORIZATION,
                "Bearer synthetic-token-A"))
            .andRespond(withSuccess("""
                {"sku":"sku-7","warehouse":"hn-1","available":3}
                """, MediaType.APPLICATION_JSON));

        InventorySnapshot result =
            gateway.get("sku-7", "hn-1", "synthetic-token-A");

        assertEquals(3, result.available());
        assertEquals("sku-7", result.sku());
        server.verify();
    }

    @Test
    void maps404WithoutPretendingItWasAConnectionFailure() {
        RestClient.Builder builder = RestClient.builder()
            .baseUrl("https://inventory.example.test");
        MockRestServiceServer server =
            MockRestServiceServer.bindTo(builder).build();
        InventoryRestGateway gateway =
            new InventoryRestGateway(builder.build());

        server.expect(requestTo(
                "https://inventory.example.test/api/inventory/missing?warehouse=hn-1"))
            .andRespond(withStatus(HttpStatus.NOT_FOUND)
                .contentType(MediaType.valueOf("application/problem+json"))
                .body("""
                    {"type":"about:blank","title":"Not Found",
                     "status":404,"code":"ITEM_NOT_FOUND"}
                    """));

        assertThrows(InventoryNotFoundException.class,
            () -> gateway.get("missing", "hn-1", "synthetic-token-B"));
        server.verify();
    }
}
```

`server.verify()` ensures declared expectations were actually executed; calling a stub Java method without sending a request will fail verification. Create a **fresh builder per test** to avoid shared state. `MockRestServiceServer` intercepts requests before transport, so it does not prove TLS, DNS, connection pooling, real redirects, or HTTP/1.1 vs. HTTP/2 behavior.

### 3.3. Checking mutating request bodies

When the client sends `POST /api/reservations`, assert **method, content type, idempotency header, and JSON fields**:

```java
server.expect(requestTo("https://inventory.example.test/api/reservations"))
    .andExpect(method(HttpMethod.POST))
    .andExpect(header(HttpHeaders.CONTENT_TYPE,
        org.hamcrest.Matchers.startsWith("application/json")))
    .andExpect(header("Idempotency-Key", "intent-789"))
    .andExpect(content().json("""
        {"sku":"sku-7","quantity":2}
        """))
    .andRespond(withSuccess(
        "{\"id\":\"res-789\",\"status\":\"RESERVED\"}",
        MediaType.APPLICATION_JSON));
```

This is an **illustrative expectation**, used in a test after creating the builder, server, and gateway method issuing the POST. `content().json(...)` compares JSON structure without enforcing whitespace or property order. If the contract requires `quantity` as an integer, add tests for invalid types, missing required fields, and `400/422` mapping per the actual API. Never test `POST` merely by asserting it returned `200`.

## 4. JDK HttpClient: mock server running real HTTP on loopback

`java.net.http.HttpClient` does not integrate with Spring's `MockRestServiceServer`. Use **WireMock, OkHttp MockWebServer**, or the JDK's **`com.sun.net.httpserver.HttpServer`** to spin up a real in-process HTTP endpoint during tests. Unlike mock response adapters, this exercises sockets, HTTP parsers/encoders, and client transport.

### 4.1. Testing real HTTP with JDK 17 `HttpServer`

JUnit 5 example running a server on an **ephemeral loopback port**; makes no external calls. This is a small integration test, not a production server.

```java
package example.inventory.client;

import static org.junit.jupiter.api.Assertions.*;

import com.sun.net.httpserver.HttpServer;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class JdkHttpClientWireTest {
    private HttpServer server;
    private final AtomicReference<Captured> observed =
        new AtomicReference<>();

    record Captured(
        String method, String path, String query,
        String authorization, String accept) {}

    @BeforeEach
    void start() throws Exception {
        server = HttpServer.create(
            new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/api/inventory/", exchange -> {
            observed.set(new Captured(
                exchange.getRequestMethod(),
                exchange.getRequestURI().getRawPath(),
                exchange.getRequestURI().getRawQuery(),
                exchange.getRequestHeaders().getFirst("Authorization"),
                exchange.getRequestHeaders().getFirst("Accept")));
            byte[] json = """
                {"sku":"sku-7","warehouse":"hn-1","available":3}
                """.getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders()
                .set("Content-Type", "application/json");
            exchange.sendResponseHeaders(200, json.length);
            try (OutputStream body = exchange.getResponseBody()) {
                body.write(json);
            }
        });
        server.start();
    }

    @AfterEach
    void stop() {
        if (server != null) server.stop(0);
    }

    @Test
    void sendsRealHttpAndReceivesRealResponse() throws Exception {
        String url = "http://127.0.0.1:" + server.getAddress().getPort()
            + "/api/inventory/sku-7?warehouse=hn-1";
        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();
        HttpRequest request = HttpRequest.newBuilder(URI.create(url))
            .timeout(Duration.ofSeconds(3))
            .header("Accept", "application/json")
            .header("Authorization", "Bearer synthetic-wire-token")
            .GET().build();

        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString());

        assertEquals(200, response.statusCode());
        assertEquals("application/json",
            response.headers().firstValue("Content-Type").orElseThrow());
        assertTrue(response.body().contains("\"available\":3"));
        assertNotNull(observed.get());
        assertEquals("GET", observed.get().method());
        assertEquals("/api/inventory/sku-7", observed.get().path());
        assertEquals("warehouse=hn-1", observed.get().query());
        assertEquals("Bearer synthetic-wire-token",
            observed.get().authorization());
        assertEquals("application/json", observed.get().accept());
    }
}
```

`HttpServer` speaks **real HTTP** over loopback. Port `0` avoids CI port conflicts; `@AfterEach` closes the socket. JDK 17 lacks newer JDKs' `HttpClient` close API; custom executors must still be shut down by their owner.

Loopback HTTP does not prove TLS, HTTP/2, proxies, or DNS; HTTPS tests must use an explicit test trust store, **never** trust-all. Projects using the Java module system must require module `jdk.httpserver`.

### 4.2. Verifying the actual request body sent

For `POST`, the mock server reads `exchange.getRequestBody()` **with a byte limit**, parses JSON, and asserts the actual fields sent; upload tests must check multipart boundaries, part names, and bytes rather than length alone.

For streaming, have the server send chunks; the client uses `BodyHandlers.ofInputStream()` and closes the stream even on errors. Monitor pool gauges to catch connection leaks.

## 5. Spring WebClient and mock HTTP servers

`WebClient` is a reactive HTTP client; `WebTestClient` is primarily for testing **WebFlux server endpoints**. To test **outbound requests from WebClient**, use a loopback mock HTTP server or an appropriate client-side adapter. The example below uses **OkHttp MockWebServer 4.x** as a test-only dependency; check packages/APIs for other versions.

### 5.1. WebClient + MockWebServer + StepVerifier

```java
package example.inventory.client;

import static org.junit.jupiter.api.Assertions.*;

import java.io.IOException;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpHeaders;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class InventoryWebClientContractTest {
    private MockWebServer server;
    private WebClient client;

    @BeforeEach
    void start() throws IOException {
        server = new MockWebServer();
        server.start();
        client = WebClient.builder()
            .baseUrl(server.url("/").toString()).build();
    }

    @AfterEach
    void stop() throws IOException {
        server.shutdown();
    }

    @Test
    void verifiesOutgoingGetAndJsonResponse() throws Exception {
        server.enqueue(new MockResponse()
            .setResponseCode(200)
            .setHeader("Content-Type", "application/json")
            .setBody("""
                {"sku":"sku-7","warehouse":"hn-1","available":3}
                """));

        Mono<InventorySnapshot> result = client.get()
            .uri("/api/inventory/{sku}?warehouse={wh}", "sku-7", "hn-1")
            .header(HttpHeaders.AUTHORIZATION, "Bearer synthetic-web-token")
            .header(HttpHeaders.ACCEPT, "application/json")
            .retrieve()
            .bodyToMono(InventorySnapshot.class);

        StepVerifier.create(result)
            .assertNext(item -> assertEquals(3, item.available()))
            .expectComplete()
            .verify(java.time.Duration.ofSeconds(3));

        RecordedRequest request =
            server.takeRequest(2, TimeUnit.SECONDS);
        assertNotNull(request);
        assertEquals("GET", request.getMethod());
        assertEquals("/api/inventory/sku-7?warehouse=hn-1",
            request.getPath());
        assertEquals("Bearer synthetic-web-token",
            request.getHeader("Authorization"));
    }
}
```

`enqueue` only queues responses; you must **assert `RecordedRequest`** for target, method, headers, and body. `StepVerifier` verifies signals, not HTTP assertions; never call `.block()` on the event loop.

### 5.2. Response errors must be tested as HTTP signals

When the mock server returns:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 2
Content-Type: application/problem+json

{"status":503,"code":"UPSTREAM_UNAVAILABLE"}
```

`WebClient.retrieve()` converts `4xx/5xx` into `WebClientResponseException` errors by default; clients can map them via `onStatus`/`exchangeToMono`. Tests should assert **exception type, HTTP code, retry policy, and sent request count**, rather than a vague `expectError()`. For instance, `503` retries only when permitted by contract/method, bounded by attempts and overall deadline; `401`/`403` must not retry like network glitches.

## 6. Security testing: tokens, target hosts, and sensitive data

Mock HTTP servers must demonstrate that the **right credential goes onto the right request**, without turning tests into secret stores.

### 6.1. One client, two distinct identities

A critical test does not send just a single token. It uses the **same `RestClient`/gateway** for consecutive calls and inspects each header:

```java
RestClient.Builder builder = RestClient.builder()
    .baseUrl("https://inventory.example.test");
MockRestServiceServer server =
    MockRestServiceServer.bindTo(builder).build();
InventoryRestGateway gateway =
    new InventoryRestGateway(builder.build());

for (String token : new String[]{"token-user-A", "token-user-B"}) {
    server.expect(requestTo(
            "https://inventory.example.test/api/inventory/sku-7?warehouse=hn-1"))
        .andExpect(header(HttpHeaders.AUTHORIZATION, "Bearer " + token))
        .andRespond(withSuccess(
            "{\"sku\":\"sku-7\",\"warehouse\":\"hn-1\",\"available\":3}",
            MediaType.APPLICATION_JSON));
}
gateway.get("sku-7", "hn-1", "token-user-A");
gateway.get("sku-7", "hn-1", "token-user-B");
server.verify();
```

This snippet reuses the static imports/JUnit fixture from section 3 and is an **addition to the test class**, not a standalone Java file. Multi-tenant apps must also test **two concurrent calls**, because a `defaultHeader` or mutable singleton field can cause race conditions missed by sequential tests.

### 6.2. Testing redirects and SSRF

- Configure target hosts from a trusted allowlist; test inputs like `http://127.0.0.1/`, internal metadata addresses, paths containing `..`, or URLs with `@` to ensure they cannot select a new target.
- If upstream returns `302 Location: https://other.example.test/collect`, test the client policy: **never** forward bearer tokens/API keys to another host. For APIs needing no redirects, use `Redirect.NEVER` or equivalent.
- Production HTTPS must verify certificates/hostnames. Test with an HTTPS server and controlled test trust store—**never** use trust-all TLS or disable hostname verification.
- When testing `401/403`, never log raw `Authorization`, cookies, JWT claims, PII bodies, signed URLs, or error bodies containing secrets. Tests can assert **synthetic** tokens, while logs/traces record only route template, status, and correlation ID.

A mock HTTP server **cannot make authorization decisions** on behalf of a real server. It proves the client sends tokens properly, yet cannot prove a token carries valid audience/scope or that a tenant owns the resource. Run dedicated tests against real security/provider contracts where possible.

## 7. Fault injection: network and HTTP errors require deterministic tests

### 7.1. Failure test matrix

| Mock scenario | What to assert |
| --- | --- |
| `200` + valid JSON | URI, headers, DTO, business values |
| `200` + schema-invalid JSON / wrong Content-Type | Client reports parse/contract error, never returns empty data as success |
| `204 No Content` | Does not read JSON body when contract permits bodyless response |
| `400`/`422` | Validation error mapped; no retry |
| `401`/`403` | Authentication vs. authorization distinguished; no infinite retry |
| `404` + Problem Details | Not confused with socket timeout or zero inventory |
| `409`/`412` | Does not auto-retry business conflicts or stale ETags |
| `429`/`503` + `Retry-After` | Finite retry if contract allows; assert exact request count |
| Server slower than deadline | Expires within budget, releases request/response |
| Socket closes mid-body or truncated JSON | Parse/download fails, no partial success returned |
| Redirect to another host | Does not leak tokens or auto-visit off-policy hosts |
| Oversized response body | Blocked by byte/buffer cap, no heap exhaustion |
| Two parallel requests | Headers/tokens/idempotency keys never mix between calls |

Tests must separate **connect, pool-acquire, read, and total timeouts**. With JDK `BodyHandlers.ofInputStream`, receiving headers/stream does not prove the body finishes reading within the deadline.

### 7.2. Avoiding flaky tests when simulating delays

Prefer **barriers/latches, configurable delays, or socket policies** instead of `Thread.sleep(100)`, which easily flakes. Pick timeout margins safe for CI.

When clients use Reactor `retryWhen`, assert the **actual request count received by the mock server**, not merely `StepVerifier`'s final output. Use virtual time to test **pure backoff operators** where appropriate, without replacing real network testing: a virtual clock does not drive DNS, TCP, or socket servers.

### 7.3. Retrying after timeout is a business question

Example request reserving inventory:

```http
POST /api/reservations HTTP/1.1
Content-Type: application/json
Idempotency-Key: intent-789

{"sku":"sku-7","quantity":2}
```

A mock server can **record the command, drop the connection before responding**, and then receive the retry. Tests must prove the client preserves the **exact `Idempotency-Key`, payload, and scope**; if retries are allowed, one intent never spawns two commands. However, **a mock server only proves the client sends the right retry**—it alone cannot prove the real provider deduplicates and commits once. Add provider contract/integration tests covering unique constraints, replay, status queries, and uncertain outcomes.

Never treat a socket error as proof the server did not process a request. Neither does `504` prove the operation failed. For side-effecting commands, query status or retry per the published **idempotency contract**.

## 8. Connecting mock tests to OpenAPI and provider contracts

A mock server returning whatever body you `enqueue` can keep client tests "green" even after the real provider renames `totalMinor` to `amount`. Three layers of evidence are needed:

1. **OpenAPI specification**: client expectations and response fixtures are grounded in approved statuses, request/response schemas, required fields, media types, auth requirements, and error codes.
2. **Consumer/provider contract verification**: use Pact, Spring Cloud Contract, or equivalents so the provider verifies it can emit the responses expected by still-supported consumers.
3. **Integration/staging tests**: verify TLS, DNS, gateway headers, auth policies, connection pooling, and behaviors not fully captured by mocks.

When a breaking change occurs, never quietly edit client test fixtures to match the new server. First check which clients still depend on the old field/status; plan versioning or migration, then update fixtures and assertions once impact is handled.

In CI, use **loopback and dynamic ports**, fresh fixtures/servers per test, finite timeouts, and `@AfterEach` shutdown; never depend on the Internet or real credentials. Use JSON matchers rather than whitespace comparisons, and check pool metrics after timeout tests. Version fixtures against **currently supported** consumer baselines.

## 9. Exercise: a client that "passes unit tests" yet breaks HTTP

**Context:** `ReservationGateway` uses `WebClient` to send:

```http
POST /api/reservations HTTP/1.1
Content-Type: application/json
Authorization: Bearer <synthetic-user-token>
Idempotency-Key: intent-42

{"sku":"sku-7","quantity":2}
```

The current client regenerates its idempotency key after every timeout, puts the first user's token in `defaultHeader`, and treats every `404` as stock quantity `0`.

**Tasks:**

1. Design mock server assertions for **method, URL, content type, auth, key, and JSON body**.
2. Write a `201 Created` case with `Location: /api/reservations/res-42` and a valid JSON response.
3. Simulate `404 application/problem+json`, `503 Retry-After: 2`, and a dropped response after the server accepts `POST`. How should the client react?
4. Have two users call the same singleton client; prove tokens do not mix. Name one real-provider auth/scope test that client mocks cannot replace.
5. Explain why `StepVerifier.expectNextCount(1)` without inspecting `RecordedRequest` is **insufficient** to prove the HTTP client is right.

**Solution guide:** responses/mocks are queued per request; assertions verify `POST`, path, JSON fields, `Authorization`, and a **stable `Idempotency-Key`**. On `201`, check `Location` and DTO; `404` must map to a resource error rather than out-of-stock. On `503`, retry only if allowed by contract within attempt and deadline limits, honoring `Retry-After`. Dropped response after commit is **UNKNOWN**: reuse key/payload and query operation/replay. Tokens attach per call; mocks only check sent headers, whereas providers must verify signatures/audience/scope/tenant.

## 10. Checklist and conclusion

- [ ] Do not mock only the gateway: include tests where the **real client sends HTTP requests** or exercises the Spring request adapter.
- [ ] Assert target URI, method, query, required headers, media type, and JSON structure.
- [ ] Cover `200/201/204`, `4xx/5xx` groups, `Problem Details`, timeouts, and truncated responses.
- [ ] Scope tokens/keys per request; never leak credentials via redirects, logs, or mutable singleton state.
- [ ] Bound retries, preserve idempotency key/payload after timeouts, and recognize mock server limits.
- [ ] Close response streams and test servers, bound ports/connections/timers, and keep CI deterministic.
- [ ] Add provider contract verification and integration tests for TLS/auth/gateways where needed.

**Remember:** mocking a Java method only tests the client's **caller**; a mock HTTP server lets you test the **messages the client actually sends and receives**. `MockRestServiceServer` is great for fast Spring contract checks; loopback servers like `MockWebServer` or JDK `HttpServer` test real transport. Pair them with provider verification to avoid a green test suite built entirely on fake data.
