# Testing Proxies and Limitations Compared to OpenAPI-Generated Clients

> **Chapter:** HTTP Interface  
> **Module:** `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` — Designing reliable HTTP clients for service integration applications, from URIs, headers, methods, and responses to authentication, timeouts, retries, connection management, observability, and testing abnormal network scenarios.  
> **Scope:** Java 17+, Spring Framework 6.1+ with `@HttpExchange`, `HttpServiceProxyFactory`, `RestClientAdapter`, or `WebClientAdapter`. Contrasted against clients generated from OpenAPI via code-generation tools, without tying to a single generator or template.

## 1. The Problem: An Interface That Looks Right May Not Send the Right Request

Suppose an application has an HTTP Interface:

```java
@HttpExchange(url = "/v1/items", accept = "application/json")
interface InventoryApi {
    @GetExchange("/{sku}")
    ItemDto find(@PathVariable("sku") String sku);
}
```

Looking solely at the signature above, we **have not verified**:

- Whether the Java proxy created from the interface actually issues `GET /v1/items/{sku}`.
- Whether the URI template encodes properly when `sku` contains spaces, `+`, `/`, or Unicode.
- Whether the base URL targets the right partner server, right environment, and HTTPS scheme.
- Whether Bearer tokens, correlation IDs, and tenant headers are sent with the right scope.
- How HTTP `404`, `429`, `503`, empty `204` bodies, and TCP/TLS errors are handled.
- Whether `ItemDto` matches the actual JSON, required fields, and schema version published by the provider.
- Whether retries, redirects, network proxies, timeouts, and connection pools behave as expected.

Conversely, suppose a team uses a **Java client generated from OpenAPI**. Even though a code generator can produce methods, DTOs, enums, paths, and serialization code, you must still verify the generated code **matches the running server and network environment**. OpenAPI specs can be incomplete, lag behind implementations, or contain edge cases the generator does not handle accurately.

**Core message:** Both HTTP Interface proxies and OpenAPI-generated clients are ways to build the **client layer**; neither replaces real HTTP contract testing, security, resilience, or resource lifecycle management.

### Learning Objectives

After this lesson you can:

1. Distinguish **HTTP Interface Java dynamic proxies** from **network forward proxies**; test both levels properly.
2. Create proxies using `HttpServiceProxyFactory`; avoid confusing Java interface mocking with HTTP mapping tests.
3. Write contract tests for methods, raw URI/query, headers, JSON, statuses, authentication, and response types.
4. Test both `RestClientAdapter` (blocking) and `WebClientAdapter` (reactive/subscription) proxies.
5. Analyze differences in contract sources, DTO generation, schema validation, nullable/polymorphism, and error handling between manual HTTP Interfaces and OpenAPI codegen.
6. Organize parity tests, control drift, and pin generator/versions in CI.
7. Decide between HTTP Interface, an OpenAPI-generated client, or a hybrid approach based on provider stability and contract quality.

## 2. Two Meanings of "Proxy" to Separate Clearly

In the HTTP client module, the word **proxy** can refer to two completely different components:

| Component | What Does It Do? | Example | Testing Required |
| --- | --- | --- | --- |
| **Java proxy / HTTP service proxy** | Translates interface method calls into HTTP exchanges | `HttpServiceProxyFactory.createClient(InventoryApi.class)` | Mapping of method, URL, headers, body, return types, and errors |
| **Forward proxy / egress proxy** | Network intermediary server between client and origin | `proxy.corp.example:3128`, HTTP CONNECT | Routing, `407` authentication, TLS tunnels, timeouts, bypass, and credential boundaries |

HTTP Interface does not implement a forward proxy itself. It only builds a Java object executing calls via `RestClient` or `WebClient`, and the **underlying HTTP transport** decides whether traffic goes directly or through a network proxy.

```mermaid
flowchart LR
    S["InventoryService"] --> I["InventoryApi interface<br/>@HttpExchange"]
    I --> P["Java HTTP service proxy<br/>HttpServiceProxyFactory"]
    P --> A["RestClientAdapter<br/>or WebClientAdapter"]
    A --> T["HTTP transport<br/>TLS, timeout, pooling"]
    T --> N{"Network route"}
    N -- "Direct" --> O["Origin API"]
    N -- "Forward proxy" --> F["Egress proxy<br/>may return 407"]
    F --> O
```

A test that only mocks `inventoryApi.find("P-42")` **bypasses the Java HTTP proxy** and **bypasses the network**. It can check that a service calls the interface, yet cannot check whether annotations work.

## 3. HTTP Interface Proxies and OpenAPI-Generated Clients Are Not Mutually Exclusive

### 3.1. Two contract-authoring sources

**Hand-written HTTP Interface:** developers write Java interfaces and annotations like `@GetExchange`, `@RequestParam`, and `@RequestBody`. Spring reads metadata at runtime and creates an HTTP-calling proxy.

**OpenAPI-generated client:** an OpenAPI description (YAML/JSON) is fed into a generator to produce code: API classes/interfaces, DTO models, serializers, auth setup, and/or client wrappers, depending on language, generator, library option, and templates.

```mermaid
flowchart TD
    H["Approach A: HTTP Interface"] --> J["Java interface<br/>@HttpExchange + manual DTOs"]
    J --> K["HttpServiceProxyFactory"]
    K --> T["HTTP transport"]

    O["Approach B: OpenAPI codegen"] --> Y["OpenAPI YAML/JSON<br/>paths + schemas + security"]
    Y --> G["Generator + version + templates"]
    G --> C["Generated client + models"]
    C --> T
    T --> U["Actual upstream HTTP API"]
    U --> V["Contract + integration tests"]
```

**Note:** some generators/templates can output **Spring HTTP Interfaces** or code backed by popular HTTP libraries. Thus, separate two questions: "**Where does the contract come from?**" and "**What executes the HTTP call?**" Do not assume OpenAPI-generated clients automatically use a different transport from hand-written HTTP Interfaces.

### 3.2. Comparison of Responsibilities

| Criterion | Hand-Written Spring HTTP Interface | OpenAPI-Generated Client |
| --- | --- | --- |
| Initial contract source | Java source + provider docs/contracts | OpenAPI specification |
| Method and path declaration | Annotations in interface | From `paths` + HTTP operations |
| DTOs/schemas | Hand-authored or separate DTO library | Often generates models/enums from `components.schemas` |
| Required/nullable/formats | Primarily via DTOs, converters, manual validation | May reflect in schema and affect generated code, though enforcement varies by generator |
| Status/headers | Manually choose return types and error mapping | May generate typed responses or exception wrappers, varying by template |
| Security schemes | Manually configure interceptors/filters/token providers | May generate config from OpenAPI security; still must supply secrets and manage refresh |
| Ease of Java contract customization | Easy for moderate endpoint counts | Customize templates/customizers rather than editing generated source directly |
| Drift when upstream changes | Usually caught via contract tests / reviews | Can be spotted via spec diffs, regeneration, compile/tests |
| Updating hundreds of endpoints | Labor-intensive manually | Automation advantage when the spec is high quality |
| Timeout/proxy/TLS/retry | Still must be configured | Still must be configured; not guaranteed out of the box |
| Risks | Wrong annotations, missing DTO fields, encoding bugs, adapter inconsistencies | Inaccurate spec, template bugs, generator upgrades, breaking code changes |

**Do not equate generated code with runtime verification.** A generator may produce Java types closely matching `required` or enums, yet cannot guarantee the real server returns schema-compliant data, never drops mid-response, or implements documented idempotency accurately.

## 4. Using a Reference API to Design Tests

Suppose a provider defines this contract:

```http
GET /v1/items/P-42?warehouse=HCM HTTP/1.1
Host: inventory.example.test
Accept: application/json
X-Correlation-ID: req-42
Authorization: Bearer <access-token>
```

Possible responses:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "item-v7"

{"sku":"P-42","warehouse":"HCM","available":12}
```

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json

{
  "type": "https://inventory.example.test/problems/item-missing",
  "title": "Item not found",
  "status": 404,
  "detail": "No stock record for P-42"
}
```

And a reservation creation endpoint:

```http
POST /v1/reservations HTTP/1.1
Host: inventory.example.test
Content-Type: application/json
Accept: application/json
Idempotency-Key: reserve-op-42

{"sku":"P-42","quantity":2}
```

A `201 Created` response may include `Location`, or `202 Accepted` with an operation ID, depending on business semantics. HTTP `429` may carry `Retry-After`. Transport failures (DNS, TLS, TCP reset) **are not HTTP responses**.

### 4.1. Minimal OpenAPI specification for reference

This is an illustrative excerpt of **part** of an OpenAPI 3.0.3 contract, not a partner's complete spec file:

```yaml
openapi: 3.0.3
info:
  title: Inventory API
  version: 1.0.0
servers:
  - url: https://inventory.example.test
paths:
  /v1/items/{sku}:
    get:
      operationId: getItem
      parameters:
        - name: sku
          in: path
          required: true
          schema: { type: string }
        - name: warehouse
          in: query
          required: true
          schema: { type: string }
      responses:
        "200":
          description: Inventory item
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Item"
        "404":
          description: Item missing
          content:
            application/problem+json:
              schema:
                type: object
                properties:
                  type: { type: string, format: uri }
                  title: { type: string }
                  status: { type: integer }
  /v1/reservations:
    post:
      operationId: reserveItem
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          schema: { type: string }
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: "#/components/schemas/ReserveRequest"
      responses:
        "201":
          description: Reservation created
        "202":
          description: Reservation accepted for processing
components:
  schemas:
    Item:
      type: object
      required: [sku, warehouse, available]
      properties:
        sku: { type: string }
        warehouse: { type: string }
        available: { type: integer, format: int32 }
    ReserveRequest:
      type: object
      required: [sku, quantity]
      properties:
        sku: { type: string }
        quantity: { type: integer, minimum: 1 }
```

The spec above helps describe paths, queries, data types, and response codes; however, it omits many details around auth rules, timeouts, idempotency retention, retries, redirects, and unknown-outcome workflows. **OpenAPI itself is not a test proving the server obeys the spec.**

## 5. Declaring an HTTP Interface for the Sample API

### 5.1. Interface and DTOs

```java
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.service.annotation.GetExchange;
import org.springframework.web.service.annotation.HttpExchange;
import org.springframework.web.service.annotation.PostExchange;

@HttpExchange(
        url = "/v1",
        accept = MediaType.APPLICATION_JSON_VALUE)
public interface InventoryHttpApi {

    @GetExchange("/items/{sku}")
    ResponseEntity<ItemDto> getItem(
            @PathVariable("sku") String sku,
            @RequestParam("warehouse") String warehouse,
            @RequestHeader("X-Correlation-ID") String correlationId);

    @PostExchange(
            url = "/reservations",
            contentType = MediaType.APPLICATION_JSON_VALUE)
    ResponseEntity<ReservationDto> reserve(
            @RequestBody ReserveRequest input,
            @RequestHeader("Idempotency-Key") String key);
}
```

Illustrative DTOs:

```java
// Place each public top-level record in its own Java file.
public record ItemDto(
        String sku,
        String warehouse,
        int available) {}

public record ReserveRequest(String sku, int quantity) {}

public record ReservationDto(
        String reservationId,
        String state) {}
```

**Note:** `record` is convenient for Java 17+ examples, yet **does not automatically guarantee** the body satisfies every OpenAPI constraint. Primitive `int` cannot distinguish a missing `available` field in JSON from `0` in certain deserialization configurations; `quantity >= 1` is not enforced simply because the type is `int`. Validation/schema checks per contract remain necessary.

### 5.2. Creating a proxy from RestClientAdapter

```java
import org.springframework.web.client.RestClient;
import org.springframework.web.client.support.RestClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

RestClient restClient = RestClient.builder()
        .baseUrl("https://inventory.example.test")
        .build();

InventoryHttpApi api = HttpServiceProxyFactory
        .builderFor(RestClientAdapter.create(restClient))
        .build()
        .createClient(InventoryHttpApi.class);
```

Calling `api.getItem(...)` performs synchronous HTTP via `RestClient`. URI, request factory, timeouts, retries, and credentials must be configured on the client/adapter; annotations do not install them automatically.

### 5.3. Distinguish testing the proxy from testing a Java service

```java
// This tests business logic, NOT the HTTP Interface:
InventoryHttpApi api = org.mockito.Mockito.mock(InventoryHttpApi.class);
// when(api.getItem(...)).thenReturn(...);
```

A Mockito mock completely **bypasses `HttpServiceProxyFactory`**. It helps verify that a service calls the right gateway contract, yet fails to catch a typo in `@GetExchange("/item/{sku}")` (missing the `s`) or an omitted `@RequestHeader`.

To test the HTTP Interface, tests must create a **real** proxy and have it invoke an HTTP client wired to a mock request factory or HTTP server.

## 6. Testing Pyramid: From Proxy to Real Network Path

| Test Layer | Tool Examples | Evidence Obtained | Not Yet Proven |
| --- | --- | --- | --- |
| **Domain unit test** | Mockito on `InventoryHttpApi`/gateway | Service handles results/errors properly | Annotations, serialization, and network path |
| **HTTP proxy mapping test** | `HttpServiceProxyFactory` + `MockRestServiceServer` | Method, URI, headers, body, converter, status | DNS, proxy, TLS, pool, socket errors |
| **HTTP wire integration test** | JDK `HttpServer`, MockWebServer, WireMock | Real request sent and responded over TCP loopback | Full production infrastructure |
| **Reactive subscription test** | `WebClientAdapter` + `StepVerifier` + server | Request emitted upon subscribe; attempt counts/side effects | QoS under real load |
| **Network/proxy/fault test** | Forward proxy test, TLS server, fault injection | CONNECT, 407, timeouts, resets, redirects | Every random Internet failure |
| **Provider contract/environment test** | Partner sandbox, staging, production canary | Compatibility with real provider deployment | All future edge cases |

**A test is valuable when you know precisely what it proves and what it does not prove.** Proxy mapping tests running via Spring's mock request factory can pass while production still fails due to egress proxies, certificates, pool lease waits, or HTTP versions.

### 6.1. Evidence-based testing flow

```mermaid
flowchart TD
    A["Java Interface + DTO / OpenAPI spec"] --> B["Proxy mapping tests<br/>method, URL, headers, body"]
    B --> C["HTTP server tests<br/>actual requests on the wire"]
    C --> D["Fault / security tests<br/>timeout, TLS, proxy 407, redirect"]
    D --> E["Provider sandbox<br/>real schemas and behavior"]
    E --> F["Production canary<br/>metrics + rollback"]
```

You do not need to run slow tests on every file save. However, before shipping or handling live transactions, cover all layers commensurate with the integration's risk.

## 7. Testing RestClientAdapter: Method, Path, Query, Header, and JSON Body

### 7.1. Testing with MockRestServiceServer

JUnit Jupiter example with `spring-test` and Spring Framework 6.1+; create `RestClient` from the **same builder bound to the mock server**, then build the **real proxy**:

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.client.match
        .MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response
        .MockRestResponseCreators.*;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.support.RestClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

class InventoryHttpProxyContractTest {

    @Test
    void getMapsMethodPathQueryHeaderAndResponse() {
        RestClient.Builder builder = RestClient.builder()
                .baseUrl("https://inventory.example.test");
        MockRestServiceServer server =
                MockRestServiceServer.bindTo(builder).build();

        RestClient client = builder.build();
        InventoryHttpApi proxy = HttpServiceProxyFactory
                .builderFor(RestClientAdapter.create(client))
                .build()
                .createClient(InventoryHttpApi.class);

        server.expect(requestTo(
                    "https://inventory.example.test"
                    + "/v1/items/P-42?warehouse=HCM"))
                .andExpect(method(HttpMethod.GET))
                .andExpect(header(
                        "X-Correlation-ID", "req-42"))
                .andExpect(header(
                        HttpHeaders.ACCEPT, "application/json"))
                .andRespond(withSuccess(
                        "{\"sku\":\"P-42\","
                        + "\"warehouse\":\"HCM\","
                        + "\"available\":12}",
                        MediaType.APPLICATION_JSON)
                        .header(HttpHeaders.ETAG, "\"item-v7\""));

        ResponseEntity<ItemDto> response =
                proxy.getItem("P-42", "HCM", "req-42");

        assertEquals(200, response.getStatusCode().value());
        assertNotNull(response.getBody());
        assertEquals("P-42", response.getBody().sku());
        assertEquals(12, response.getBody().available());
        assertEquals("\"item-v7\"",
                response.getHeaders().getETag());
        server.verify();
    }
}
```

**What this test catches:** accidentally switching GET to POST, missing `/v1/items`, binding `{sku}` wrong, forgetting `warehouse`, missing the correlation header, wrong `Accept`, or invalid body decoding.

**What this test misses:** DNS, TLS certificates, CONNECT through a proxy, max connections, socket reuse, and real provider behavior. `MockRestServiceServer` intercepts at Spring's request factory layer instead of sending over the network.

### 7.2. POST and Idempotency-Key

A POST test should verify at least:

```java
// Sample assertions for MockRestServiceServer
// (placed inside a test that already built builder, server, and proxy as above).
server.expect(requestTo(
        "https://inventory.example.test/v1/reservations"))
    .andExpect(method(HttpMethod.POST))
    .andExpect(header("Idempotency-Key", "reserve-op-42"))
    .andExpect(content().contentTypeCompatibleWith(
            MediaType.APPLICATION_JSON))
    .andExpect(jsonPath("$.sku").value("P-42"))
    .andExpect(jsonPath("$.quantity").value(2))
    .andRespond(withStatus(org.springframework.http.HttpStatus.CREATED)
            .contentType(MediaType.APPLICATION_JSON)
            .header("Location",
                    "https://inventory.example.test/v1/reservations/R-42")
            .body("{\"reservationId\":\"R-42\","
                    + "\"state\":\"CONFIRMED\"}"));

ResponseEntity<ReservationDto> created =
        proxy.reserve(new ReserveRequest("P-42", 2),
                "reserve-op-42");
assertEquals(201, created.getStatusCode().value());
assertNotNull(created.getHeaders().getLocation());
server.verify();
```

This is a **continuation snippet** relying on the `server` and `proxy` variables created in the test, not a standalone Java class. It validates the **JSON wire contract**, rather than merely comparing DTOs passed to a mock method.

`Idempotency-Key` only helps if the upstream publishes key storage/matching rules. Testing that the header is present does not prove the server avoids duplicate transactions after a timeout.

### 7.3. Avoid writing tests tightly coupled to the implementation

If a test builds a proxy with the **same annotations** and only asserts "no exception thrown," it can miss contract drift. For tests to be genuinely useful:

- Expected URLs must come from the **agreed contract**, not constructed by the implementation's URL-building code.
- For responses, supply concrete JSON/headers rather than returning a mock object bypassing converters.
- For dynamic endpoints, verify raw method/path/query/content type, not only the decoded DTO.
- For multi-operation APIs, each HTTP method needs at least one representative test.
- Required fields in DTOs must be tested both when missing and when mistyped.

## 8. Testing Raw URIs and Encoding: When One Character Breaks the Contract

A frequent bug in hand-written HTTP Interfaces is routes and queries looking fine for `"P-42"` yet failing on:

```text
sku = "team/a"
search = "c++ & java"
customer = "Nguyễn Văn A"
```

When encoded:

- In a **path segment**, `/` acts as a delimiter; `%2F` is byte encoding that proxies/servers may decode or reject.
- In a **query**, `&` separates parameters, `=` splits key/value, and `+` is sometimes decoded as a space by form-style decoders.
- Spaces may appear as `%20` or `+` depending on encoding mode/contract.
- Unicode requires consistent UTF-8 percent-encoding.
- If inputs are already encoded, encoding again turns `%2B` into `%252B`.

### 8.1. URI Test Matrix

| Test Value | Risk | Must Confirm on Server Side |
| --- | --- | --- |
| `P-42` | Baseline | Route and query are exact |
| `team/a` | Slash in ID | Whether it splits into two path segments |
| `c++ & java` | Plus, space, ampersand | Raw query and decoded value match contract |
| `Nguyễn Văn A` | Unicode/spaces | Valid UTF-8 percent-encoded bytes |
| `50%off` | `%` sign | No double encoding or malformed percent sequence |
| `tag=a&tag=b` | Repeated query | Parameter count and ordering if required by upstream |
| `?x=1#frag` | Reserved characters | Does not become unintended query/fragment |
| Unusually long string | URI length | Bounded/rejected per contract without logging sensitive data |

### 8.2. Inspecting raw requests with HttpServer

Java 17+ example using `com.sun.net.httpserver.HttpServer` on loopback to observe the real request without relying on the Internet:

```java
import static org.junit.jupiter.api.Assertions.*;

import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.support.RestClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

class WireUriContractTest {

    @Test
    void capturesRealPathAndQueryOnWire() throws Exception {
        AtomicReference<String> rawPath = new AtomicReference<>();
        AtomicReference<String> rawQuery = new AtomicReference<>();
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);

        server.createContext("/v1/items", exchange -> {
            rawPath.set(exchange.getRequestURI().getRawPath());
            rawQuery.set(exchange.getRequestURI().getRawQuery());
            byte[] payload =
                    "{\"sku\":\"P-42\",\"warehouse\":\"HCM\","
                    + "\"available\":12}"
                    .getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders().set(
                    "Content-Type", "application/json");
            exchange.sendResponseHeaders(200, payload.length);
            try (var out = exchange.getResponseBody()) {
                out.write(payload);
            }
        });
        server.start();

        try {
            String base = "http://127.0.0.1:"
                    + server.getAddress().getPort();
            RestClient rest = RestClient.builder()
                    .baseUrl(base)
                    .build();
            InventoryHttpApi proxy = HttpServiceProxyFactory
                    .builderFor(RestClientAdapter.create(rest))
                    .build()
                    .createClient(InventoryHttpApi.class);

            var result = proxy.getItem("P-42", "HCM", "req-42");
            assertEquals(200, result.getStatusCode().value());
            assertEquals("/v1/items/P-42", rawPath.get());
            assertEquals("warehouse=HCM", rawQuery.get());
        } finally {
            server.stop(0);
        }
    }
}
```

This simple test uses safe characters just to demonstrate how to **capture raw path/query**. Expand fixtures with `c++ & java`, Unicode, and `/` using **expected raw URIs confirmed against the API spec/provider**. Never write tests expecting `%20` merely out of habit with one library if the server explicitly specifies another style.

Plaintext HTTP tests on `127.0.0.1` are **strictly for local integration testing**, not guidance for running production without TLS.

## 9. Testing Response Semantics: 200, 201, 202, 204, and HTTP Errors

If an interface returns `ItemDto`, it generally discards status/headers the caller might need. For APIs with `Location`, `ETag`, `Retry-After`, or asynchronous operations, consider `ResponseEntity<T>` or an explicit domain result.

### 9.1. Why testing only 200 is insufficient

| Scenario | HTTP Response | What to Prove |
| --- | --- | --- |
| Successful GET | `200` + JSON + `ETag` | DTO and ETag are accurate |
| Resource-creating POST | `201` + `Location` | Accurate status/Location; resource URI not lost |
| Task-accepting POST | `202` + operation ID | Business job not marked as completed |
| Successful DELETE | `204 No Content` | Does not parse JSON body; returns valid empty result |
| Conditional cache | `304 Not Modified` | Reads validator/cache contract, does not treat 304 like a 200 body |
| Not found | `404` + Problem Details | Maps cleanly to domain, no unexpected null DTO |
| Invalid token | `401` | Does not refresh infinitely or send wrong-audience tokens |
| Insufficient permissions | `403` | Does not retry 403 like 503 |
| Conflict | `409` or `412` | Returns meaningful conflict/precondition error |
| Rate limit | `429` + `Retry-After` | Bounded backoff; no blind POST retries |
| Gateway error | `502`/`503`/`504` | Real status preserved, distinct from transport exceptions |

### 9.2. Testing 404 with RestClientAdapter

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.springframework.test.web.client.match
        .MockRestRequestMatchers.requestTo;
import static org.springframework.test.web.client.response
        .MockRestResponseCreators.withStatus;

import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.web.client.HttpClientErrorException;

// Placed in a test that configured server + proxy as in Section 7.
server.expect(requestTo(
        "https://inventory.example.test/v1/items/missing"
        + "?warehouse=HCM"))
    .andRespond(withStatus(HttpStatus.NOT_FOUND)
        .contentType(MediaType.valueOf("application/problem+json"))
        .body("{\"type\":\"about:blank\","
                + "\"title\":\"Not Found\","
                + "\"status\":404}"));

assertThrows(HttpClientErrorException.NotFound.class,
        () -> proxy.getItem("missing", "HCM", "req-42"));
server.verify();
```

This continuation snippet assumes no custom status handler alters `RestClient`'s default behavior. With `RestClientAdapter`, HTTP errors are mapped by the underlying client, **not because `@GetExchange` generates domain exceptions on its own**. If the application wants 404 → `Optional.empty()`, map it in the adapter/domain gateway and write tests for that exact contract.

### 9.3. The actual HTTP status is the source of truth

Problem Details includes a `status` body field, yet if the actual HTTP response is 503 while the body says 400, the client must treat the **HTTP status on the response** as the authoritative source for transport/HTTP classification. Never turn the `type` URL in the body into an address to fetch automatically: that risks SSRF and data leakage.

Vendors may return error JSON deviating from RFC 9457; both generated clients and hand-written HTTP Interfaces should classify using **media type, status, and stable error codes**, rather than matching natural-language `message` strings.

### 9.4. Handling oversized error bodies and wrong Content-Type

A gateway sometimes returns:

```http
HTTP/1.1 502 Bad Gateway
Content-Type: text/html

<html><body>Bad gateway</body></html>
```

If code tries to parse every error body as a JSON DTO, the parse failure can mask the real HTTP 502. Cap error body sizes, inspect media type before deserializing, have safe fallbacks, and never log unvalidated HTML/JSON.

## 10. Testing Reactive Proxies: WebClientAdapter Sends Requests Only Upon Subscription

With `RestClientAdapter`, calling a synchronous method generally runs the HTTP exchange immediately. With interfaces returning `Mono<T>` or `Flux<T>` via `WebClientAdapter`, **creating the publisher does not send the request**.

### 10.1. Separate reactive interface

```java
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.service.annotation.GetExchange;
import org.springframework.web.service.annotation.HttpExchange;
import reactor.core.publisher.Mono;

@HttpExchange(url = "/v1/items", accept = "application/json")
public interface ReactiveInventoryApi {
    @GetExchange("/{sku}")
    Mono<ItemDto> find(@PathVariable("sku") String sku);
}
```

### 10.2. Testing subscriptions with a real server and StepVerifier

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.support.WebClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class ReactiveProxySubscriptionTest {
    @Test
    void twoSubscriptionsCanProduceTwoHttpRequests() throws Exception {
        AtomicInteger received = new AtomicInteger();
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);

        server.createContext("/v1/items/P-42", exchange -> {
            received.incrementAndGet();
            byte[] body =
                    "{\"sku\":\"P-42\",\"warehouse\":\"HCM\","
                    + "\"available\":12}"
                    .getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders().set(
                    "Content-Type", "application/json");
            exchange.sendResponseHeaders(200, body.length);
            try (var stream = exchange.getResponseBody()) {
                stream.write(body);
            }
        });

        server.start();
        try {
            WebClient web = WebClient.builder()
                    .baseUrl("http://127.0.0.1:"
                            + server.getAddress().getPort())
                    .build();
            ReactiveInventoryApi proxy = HttpServiceProxyFactory
                    .builderFor(WebClientAdapter.create(web))
                    .build()
                    .createClient(ReactiveInventoryApi.class);

            Mono<ItemDto> cold = proxy.find("P-42");
            assertEquals(0, received.get());

            StepVerifier.create(cold)
                    .assertNext(item ->
                            assertEquals("P-42", item.sku()))
                    .verifyComplete();
            assertEquals(1, received.get());

            StepVerifier.create(cold)
                    .assertNext(item ->
                            assertEquals(12, item.available()))
                    .verifyComplete();
            assertEquals(2, received.get());
        } finally {
            server.stop(0);
        }
    }
}
```

A Java interface looks "like a getter method," yet the `Mono` returned can still be a **cold publisher**. For transaction-creating POSTs, two subscriptions or `retry` can produce multiple side effects. Never call `subscribe()` in a service and also return that same `Mono` to a WebFlux controller, because the framework will subscribe a second time.

### 10.3. Additional reactive behaviors to test

1. No subscription → **0 HTTP requests** in standard scenarios.
2. One subscription → **1 request** without retries/redirects/auth follow-ups.
3. `retryWhen` → attempt count matches policy; never infinitely retry 400/401/403.
4. `Mono.defer` or token publisher → bearer token is fetched at subscription time, avoiding stale tokens.
5. `Flux` streaming → cancellation releases client-side resources; do not assume cancel rolls back server side effects.
6. Multi-item `flatMap` → cap concurrent HTTP exchanges.
7. `WebClientResponseException` vs. `WebClientRequestException` or timeout operators → classify HTTP responses and transport failures accurately.

## 11. Testing Forward Proxies, 407, and HTTPS CONNECT

Java HTTP service proxies operate through Spring adapters; whether the application routes through a **network forward proxy** depends on the HTTP connector/request factory.

### 11.1. Three tests to distinguish

| Test | Network Fixture | Expectation |
| --- | --- | --- |
| HTTP via forward proxy | Mock HTTP proxy listening on loopback, fake origin URL | Proxy sees the proper request-target, right method/headers |
| HTTPS via HTTP proxy | Proxy supporting CONNECT, TLS test server | Client sends CONNECT to the exact host:port, followed by TLS per trust policy |
| Proxy requiring auth | Mock proxy returning `407 Proxy Authentication Required` | Uses **proxy** credentials; never sends origin bearer token as proxy secret |

For HTTPS, reading a single HTTP request on the proxy socket is insufficient. CONNECT can return 200 and then tunnel TLS; the real request is encrypted inside the tunnel. Full testing requires a TLS server with a test certificate and a controlled proxy/tunnel. **Never disable certificate/hostname verification in production** to make tests pass.

### 11.2. Proxy configuration belongs to transport, not @GetExchange

An HTTP Interface:

```java
@GetExchange("/v1/items/{sku}")
ItemDto get(@PathVariable("sku") String sku);
```

...has no default annotation ensuring traffic uses forward proxy `proxy.corp.example:3128`. Configure proxies at the transport layer:

- With `RestClient` using Apache HttpClient 5: configure HTTP route planner/proxy, pool, TLS, and request factory.
- With `RestClient` using JDK HttpClient request factory: configure `java.net.http.HttpClient` and `ProxySelector`.
- With `WebClient` using Reactor Netty: configure connector/reactor-netty HTTP client with proxy and version-appropriate timeouts.

Then test from an **environment matching the same egress policy**, since requests succeeding from a proxy-free laptop do not prove staging/production will succeed.

### 11.3. Boundary between origin credentials and proxy credentials

| HTTP Response | Challenge Header | Corresponding Auth Header |
| --- | --- | --- |
| `401 Unauthorized` from origin | `WWW-Authenticate` | `Authorization` for the origin |
| `407 Proxy Authentication Required` from forward proxy | `Proxy-Authenticate` | `Proxy-Authorization` for the proxy |

Do not swap the API's OAuth bearer token to address a 407 error. A proxy server and an origin API can have completely separate credential lifecycles, realms, auth policies, and logging.

### 11.4. Proxy bypass is not an arbitrary shortcut

If localhost needs direct routing in tests while production mandates an egress proxy, publish an explicit selector/route policy. Never configure an arbitrary "bypass all internal hosts" rule; it can disable SSRF controls and network auditing. Test hostnames, loopback IPs, IPv6, and DNS resolution per infrastructure requirements.

## 12. Transport and Resource Testing: Required for Both Client Styles

Both HTTP Interface proxies and OpenAPI-generated clients can share Apache HC5, JDK HttpClient, OkHttp, or Reactor Netty. Network behavior depends on transport and configuration, **not whether source code was hand-written or code-generated**.

### 12.1. Timeouts and pooling

| Setting | Questions to Ask |
| --- | --- |
| Pool lease timeout | When the pool runs out of connections, how long do callers wait and what error is thrown? |
| Connect timeout | When proxy/origin refuses/ignores TCP connect, is there a deadline? |
| TLS/CONNECT handshake | Are truststore, hostname verification, and deadlines properly configured? |
| Response/read timeout | When upstream accepts the request but delays headers/body, how is it handled? |
| Workflow deadline | Including retries, token refresh, and polling, what is the maximum total duration? |
| Idle/expired eviction | How are idle connections closed by gateways/LBs handled? |
| Shutdown | Who closes the client, connection manager, and event-loop resources? |

A `RestClientAdapter` does not create an optimally tuned connection pool on its own; a generated client likewise does not guarantee pooling if the generator defaults to another HTTP client or the project instantiates a new client per request.

### 12.2. Fault Injection Matrix

| Simulated Fault | How to Test | Expectation |
| --- | --- | --- |
| Unresolvable DNS | Controlled test host | Transport error, do not fabricate `500` |
| Connect timeout | Unresponsive endpoint within test budget | Time-bounded exception |
| Slow server before headers | Delayed response | Response/deadline timeout per policy |
| Slow body | Send body chunks at fixed intervals | Does not hang forever, enforces read bounds |
| Reset mid-body | Close socket after a few bytes | Transport/incomplete-body error, never returns success DTO |
| `429` + `Retry-After` | Rate-limit stub | Clear backoff/rate limit, no retry amplification |
| `503` with Problem Details | Error JSON stub | Status not masked by body parse errors |
| Repeated `401` | Chained challenges | Bounded token refresh; no infinite loop |
| `407` from forward proxy | Mock proxy | Distinguishes proxy auth from origin auth |
| Cross-origin redirect | `302`/`307` cross-origin | Never leaks Bearer/Cookie/custom secrets |
| POST processed then response lost | Server records request, resets socket | Outcome unknown, no blind retry |
| Hundreds-of-MB body | Large stream or content-length | Bounds buffer/disk/memory; releases resources |
| Exhausted pool | Many concurrent calls, few connections | Bounded pending/lease timeout, no leaks |

### 12.3. Crucial rule for POST

If the server creates a reservation successfully and the socket resets **before the response reaches the client**, both HTTP Interface and generated clients may throw transport exceptions. **You cannot conclude the reservation was not created.** Safe retries require server-supported idempotency keys, operation-reference lookups, or reconciliation. Never slap `retry(3)` onto every method just because generated code looks like ordinary Java methods.

## 13. Limitations of HTTP Interface Compared to OpenAPI Schemas

A Java interface can describe **how to invoke**, yet often cannot capture the entire **schema and semantic contract**.

### 13.1. What annotations express well

`@HttpExchange` together with method and argument annotations clearly express:

- HTTP method and URI template.
- Headers and parameters sent in the request.
- Request `Accept` and `Content-Type` media types.
- Request body from a Java object.
- Desired Java result type.

These suffice for many small and medium APIs, especially when contracts are stable and teams maintain good tests.

### 13.2. What annotations do not automatically prove

| Contract Detail | Known Just by Reading @HttpExchange? | What Must Be Added |
| --- | --- | --- |
| JSON `required` fields | No | DTO validation + schema/contract tests |
| `nullable`, absent fields, defaults | Insufficient | Jackson mapping rules and schema-specific tests |
| Allowed enum values | Insufficient | Enum/schema validators, unknown-enum strategy |
| `oneOf`/`anyOf`, discriminator | No | Polymorphic models and per-subtype tests |
| Query serialization `style`/`explode` | Not always clear | Wire tests with list/map/object params |
| Response codes 201/202/204/409/422 | Incomplete | Status matrix and typed domain results |
| Error schemas and Problem Details | No | Error decoder by content type and status |
| Auth schemes, scopes, audience | No | Security contract and token provider |
| Rate limits/Retry-After | No | Bounded resilience policy |
| Pagination/link/cursor semantics | No | Business adapter and multi-page tests |
| `ETag`/`If-Match` headers | Only if declared | Conflict/precondition contract |
| Idempotency retention | No | Provider documentation and integration tests |

An OpenAPI-generated client **can** produce models and serialization closer to the schema in some cases, yet carries its own risks: different generators handle `nullable`/`required`, date/times, large numbers, and polymorphism differently. Always inspect the **actual generated artifacts** rather than assuming codegen is always right.

### 13.3. Example: required and nullable

OpenAPI 3.0 might specify:

```yaml
type: object
required: [id, state]
properties:
  id:
    type: string
  state:
    type: string
    enum: [NEW, CONFIRMED, CANCELLED]
  note:
    type: string
    nullable: true
```

Cases to test:

1. JSON missing `id`: does the client throw an error or produce a DTO with `id == null`?
2. JSON containing `"id": null`: does it behave differently from an **absent field**?
3. `state` equal to `ARCHIVED` (new enum): does the client fail completely?
4. Absent `note` vs. `note: null`: same or different in business semantics?
5. Response adds a new field: does the converter ignore it, keep it, or error?

Simply declaring `String id` in a Java record does not mean `id` is validated non-null across all deserialization paths. Both manual code and generated clients require tests with realistic payloads.

### 13.4. Large numbers, date/times, and formats

OpenAPI has `integer` with `format: int64`, `number` with `double`, and `string` with `date-time`. When generating Java, generators may pick `Long`, `BigDecimal`, `OffsetDateTime`, `Instant`, `LocalDateTime`, etc., depending on schema and options. Hand-written HTTP Interfaces may choose different types.

Notable pitfalls:

- Monetary values should not default to `double` when decimal precision is required.
- `date-time` with an offset differs from local date/time strings without timezones.
- JSON numbers exceeding `int` range can overflow or fail decoding.
- UTC offsets, micro/nanoseconds, and null timestamps need contract tests.

Do not let the generator implicitly dictate all domain rules; use appropriate models/adapters at the business boundary.

### 13.5. oneOf, anyOf, and discriminator

An API returning:

```json
{"kind":"PHYSICAL","weightGrams":500}
```

or:

```json
{"kind":"DIGITAL","downloadUrl":"https://files.example.test/f/42"}
```

...can be described with `oneOf` and `discriminator` in OpenAPI. A Java interface simply returning `ItemDto` does not indicate which subtype to decode into. Generated clients may produce a class hierarchy/visitor/variant model depending on the generator, or generate awkward types requiring custom deserializers.

**Test every variant**, unrecognized subtypes, and newly added fields to verify whether the client is forward-compatible.

## 14. Limitations and Risks Specific to OpenAPI Code Generation

### 14.1. Which generator, which library option?

Saying "the client is generated from OpenAPI" is **not enough** to know runtime behavior. Record:

| Parameter | Example Details to Pin |
| --- | --- |
| Tool | OpenAPI Generator or another codegen tool |
| Version | Exact generator version; never float on `latest` |
| Input | Path and checksum/commit of the OpenAPI spec |
| Language | Java/Kotlin/... |
| Library option | RestClient, WebClient, OkHttp, Apache, Feign, or variant supported by that generator version |
| Templates | Default templates or customized templates |
| Naming/config | Packages, enum naming, date library, nullable options, API suffixes |
| Serialization | Jackson, Gson, JSON-B, or another codec |
| Generation mode | Generated sources committed to repo or generated at build time |
| Post-processing | Adapters/wrappers, formatters, patches/transforms on generated code |

**Never assume** a given generator/version supports a certain library option without verifying the specific configuration. Supported options can change across releases and differ by generator target.

### 14.2. A syntactically valid spec does not guarantee an accurate spec

An OpenAPI file may lint cleanly while the provider:

- Returns `application/json` in practice even though the spec says `application/problem+json`.
- Returns `null` in a field marked required non-null in the spec.
- Uses `202` for a flow where the spec only documents `201`.
- Has undocumented auth headers, or a proxy/gateway returns HTML error pages.
- Changes enum values or date formatting without updating the spec.

Generated code compiles cleanly yet fails on real calls. That is why **provider contract testing** is required, not just YAML validation.

### 14.3. Regeneration alters the Java API

When updating the spec or upgrading the generator:

- Method names may change based on `operationId`.
- Package/class/model names may shift due to collision handling or reserved keywords.
- Optional/null representations may change.
- Headers/default params and codecs may change.
- Exception mappings or return wrappers may differ.
- Dependencies and HTTP transport versions may be bumped by the generated artifact.

**Never edit generated source directly as a permanent fix**, because regeneration overwrites it. When customization is needed, use version-controlled templates/configs/adapters backed by regression tests.

### 14.4. Generated clients can force coupling to the provider

If business services call generated methods directly and pass generated DTOs through all layers, every upstream model change ripples into domain, persistence, and internal public APIs.

One isolation approach:

```text
Business Service
    |
    v
InventoryGateway (domain interface)
    |
    v
InventoryAdapter
    |
    +---- Spring HTTP Interface proxy
    |
    +---- OpenAPI-generated client
```

Only **one implementation** is selected at runtime for normal calls. The adapter maps upstream responses and errors to the domain. This lets you swap client strategies without exposing `RestClientResponseException` or generated `ApiException` types to business code.

## 15. Parity Test Suite: One Contract for Two Implementations

If a team is evaluating or migrating between an HTTP Interface proxy and a generated client, define an **implementation-independent test suite**:

| Case | HTTP Interface Proxy | Generated Client | What to Compare |
| --- | --- | --- | --- |
| GET one item | Tested | Tested | Method, path, query, Accept, DTO |
| Special search queries | Tested | Tested | Raw URI and encoding |
| POST JSON | Tested | Tested | Content-Type, body, Idempotency-Key |
| POST 201 | Tested | Tested | Status, Location, DTO |
| POST 202 | Tested | Tested | Operation ID, accepted vs. completed |
| DELETE 204 | Tested | Tested | No body parsed |
| 400/422 Problem Details | Tested | Tested | Error code, status, error body limit |
| 401/403 | Tested | Tested | Auth, credential scope, retry budget |
| 409/412 | Tested | Tested | Conflict/precondition semantics |
| 429/503 | Tested | Tested | Retry-After, backoff, idempotency |
| Timeout/TLS/reset | Tested | Tested | Transport vs. HTTP error |
| Forward proxy 407 | Tested | Tested | Proxy auth, CONNECT, and route |
| Cross-origin redirect | Tested | Tested | No leaked Authorization |
| Large response/stream | Tested | Tested | Memory, close/cancellation |
| 50 concurrent calls | Tested | Tested | Pool saturation, latency, connection reuse |
| Shutdown | Tested | Tested | Owner closes resources cleanly |

### 15.1. Compare domain outcomes rather than library exception names

An HTTP Interface using `RestClient` may throw `RestClientResponseException`; a generated client backed by OkHttp may throw its own `ApiException`. Do not force both to throw the **exact same Java exception class**. Verify:

```text
HTTP 404 -> DomainItemNotFound(sku)
HTTP 409 -> DomainConflict(resource, code)
HTTP 429 -> DomainRateLimited(retryAfter)
HTTP 503 -> DomainUpstreamUnavailable(retryable = ...)
Transport timeout -> DomainTransportFailure(cause)
POST outcome unknown -> DomainOutcomeUnknown(operationKey)
```

The adapter layer owns mapping; shared tests can assert **semantics**, while transport-specific tests assert technical error classes when needed for debugging.

### 15.2. Do not "shadow" side-effecting requests

When evaluating two clients, never send **two real POSTs** to the same order-creation endpoint just to compare results. Doing so can create duplicate transactions. Compare via:

- HTTP mocks/sandboxes supporting test data replay.
- Safe GET/HEAD calls within allowed permissions and rate limits.
- Captured request fixtures in test environments.
- Canary traffic routed to one implementation at a time, with rollback.

`Idempotency-Key` is also not a license for unbounded duplicate sends; it only works within the provider's contract.

## 16. CI: Preventing Contract Drift Rather Than Testing After Failures

### 16.1. For hand-written HTTP Interfaces

Recommended workflow:

1. Identify the provider's official approved spec/API guide.
2. Write contract tests covering method/path/query/headers/body/status and security.
3. Whenever code edits annotations or DTOs, run proxy mapping + HTTP wire tests.
4. When the provider bumps API versions, assess breaking changes and update interface/DTO/tests together.
5. Maintain fault-injection tests for critical endpoints, especially side-effecting POSTs.

If an OpenAPI spec exists even when you prefer not to use a generated client, you can still use the spec to **detect drift** or generate contract fixtures instead of relying solely on manual reviews.

### 16.2. For OpenAPI-generated clients

A pipeline can include:

```text
Checkout spec + generator config (pin versions)
  -> Validate/lint OpenAPI
  -> Generate Java sources
  -> Check generated diff is expected
  -> Compile with locked dependencies
  -> Unit tests for DTO/date/nullable/oneOf
  -> HTTP wire contract tests
  -> Network/auth/fault tests where necessary
  -> Package / publish versioned client artifact
```

Two common ways to manage generated code:

| Approach | Pros | Risks |
| --- | --- | --- |
| Commit generated source | Easy diff review, build does not depend on generator at build runtime | Bloated repo, accidental manual edits, must check clean regeneration |
| Generate at build time | Repo stays small; spec is the explicit input | Must pin generator/version/templates; builds can drift if dependencies are unpinned |

If using codegen in CI, enforce **reproducibility**: identical spec, generator, and options/templates must yield predictable artifacts. Never patch generated code with unversioned, untested post-processing scripts, as pinpointing failures becomes difficult.

### 16.3. Contract tests must be independent of generated code

An anti-pattern is treating the generated schemas/classes themselves as the expected oracle for all tests, finding them self-consistent, and declaring "provider compatibility verified." Tests require expected samples/behaviors from an approved spec, documentation, or independent server contract, alongside real tests against the provider sandbox.

**A good source-of-truth still requires checking the quality of that source-of-truth.** If the provider spec omits a `202` response, both codegen and generated tests will miss the accepted → polling flow.

## 17. Security and Observability in Both Strategies

### 17.1. Credential scope and redirects

An API client carrying a Bearer token for `inventory.example.test` must never automatically send that credential to `other.example.test` merely because the server returned:

```http
HTTP/1.1 302 Found
Location: https://other.example.test/collect
```

Restrict HTTPS scheme, host/port, allowed redirects, token audience, and custom header propagation at the client/transport. If callers can supply dynamic URIs, check for SSRF, internal IP addresses, and redirects; neither `@GetExchange` nor a generated method acts as an SSRF filter.

### 17.2. Never log secrets in generated code or proxy filters

Common secret leak locations:

- Generated `ApiClient` debug logging.
- `RestClient` `ClientHttpRequestInterceptor`.
- `WebClient` `ExchangeFilterFunction`.
- Reactor Netty wiretap or raw HTTP loggers.
- Proxy access logs, tracing spans, exception messages.

Redact `Authorization`, `Proxy-Authorization`, `Cookie`, refresh tokens, client secrets, and sensitive body/query data. Never use user IDs, raw URLs with queries, or tokens as high-cardinality metric labels.

### 17.3. Signals worth observing

| Metric / Event | Purpose |
| --- | --- |
| HTTP statuses 2xx/3xx/4xx/5xx | Analyze contract/API failures |
| Request latency p50/p95/p99 | Track total latency and performance degradation |
| Connect/TLS/proxy failures | Separate network errors from 4xx/5xx |
| Pool leased/available/pending | Detect pool saturation and response leaks |
| Retry attempts and backoff | Detect amplification |
| Redirect count | Investigate routing and credential scope |
| Authentication refresh attempts | Identify 401 loops or refresh storms |
| Correlation/trace ID | Link logs across application, proxy, and upstream |
| Final business outcome | Distinguish HTTP `202` from completed jobs |

Do not claim "generated client is faster than HTTP Interface" based solely on an object-instantiation microbenchmark. Measure **using the identical HTTP transport, pool, timeouts, endpoints, payloads, and concurrency** if comparing proxy vs. codegen API overhead.

## 18. Choosing an Implementation Strategy Based on Project Traits

### 18.1. When HTTP Interface is a strong choice

- Small or medium APIs with manageable endpoint counts.
- Clear Java contracts where DTOs belong to your system and evolve flexibly.
- Application already uses Spring `RestClient`/`WebClient` and wants shared transport/configuration.
- Provider lacks a reliable OpenAPI spec, or the spec omits critical details.
- Team is capable of writing and maintaining contract tests for annotations.

### 18.2. When a generated client is worth considering

- Provider's OpenAPI spec is high quality and strictly versioned.
- Many endpoints/complex models where manual DTO/URI mapping would be tedious.
- Multiple services or languages consume the same API.
- Automated detection of operation/schema changes via spec diff and regeneration is desired.
- Team accepts the overhead of managing generators, templates, nullable/polymorphism, and generated artifacts.

### 18.3. When to combine both

A practical strategy uses **OpenAPI as the contract source**, while keeping Spring HTTP Interface for Java HTTP calls and using generators to output **models/schema tests** where tools/versions permit. Alternatively, use a generated client at the integration layer wrapped behind a **domain gateway interface** to keep the business model stable.

Avoid maintaining two separate client stacks with differing retry/auth policies for the same upstream without coordination; doing so easily causes double retries, lost tokens, or oversized pools.

### 18.4. Short Decision Matrix

| Question | If "Yes" | Recommendation |
| --- | --- | --- |
| Is there a standardized OpenAPI spec updated every release? | Yes | Evaluate codegen and automated contract drift checks |
| Does the API have many endpoints/polymorphic DTOs? | Yes | Codegen reduces boilerplate, yet requires `oneOf`/nullable tests |
| Is there already a well-operated Spring `RestClient`/`WebClient` setup? | Yes | HTTP Interface easily leverages existing adapters/transport |
| Does the API evolve fast without updating the spec? | Yes | Do not place blind trust in generated clients |
| Are there multiple tenants or auth scopes? | Yes | Isolate credentials/clients per security boundary regardless of approach |
| Are there critical payment/order POSTs? | Yes | Prioritize idempotency/timeout/retry and fault tests before switching API styles |
| Are large streams or custom transports required? | Yes | Verify streaming/resource capabilities of the concrete client |

**Decisions must be driven by risk and measurable goals**, not merely preferences like "fewer annotations" or "avoiding committed generated sources."

## 19. Practical Exercises with Guided Answers

### Exercise A — Proxy was mocked, yet production returns 404

The team has a test:

```java
InventoryHttpApi api = Mockito.mock(InventoryHttpApi.class);
when(api.getItem("P-42", "HCM", "req-42"))
        .thenReturn(ResponseEntity.ok(
                new ItemDto("P-42", "HCM", 12)));
```

Yet production sends `/v1/item/P-42` (missing `s`), and upstream returns 404.

**Question:** Which test layer is missing?

**Guided Answer:** The test only mocked the interface; it never created a real Java HTTP proxy. Use `HttpServiceProxyFactory` + `MockRestServiceServer` or a local HTTP server to assert method/path/query/headers. The expected path must come from the provider contract, not from the annotation under test.

### Exercise B — Generated client compiles, server returns a new enum

OpenAPI lists `state` as `NEW|DONE`. The provider adds `PAUSED` without updating the spec. The generated model uses a closed enum; a `PAUSED` response causes a decode failure.

**Question:** Is codegen broken? How should this be handled?

**Guided Answer:** Not necessarily a generator bug; the spec **drifted** from the provider. Check the strategy for unknown enums, update the spec/model, add contract tests, and align versioning with the provider. If the field must be forward-compatible, design a compatible representation/adapter without swallowing all decode errors.

### Exercise C — URL containing special characters

Item ID is `team/a`; the API requires treating the whole string as a single path segment. The HTTP Interface and generated client send two different URIs.

**Question:** What should be compared?

**Guided Answer:** Raw path/query, percent-encoding of `/`, URI template expansion, and gateway/server behavior upon receiving `%2F`. Do not compare only decoded URIs in Java. If the proxy/server does not support encoded slashes per contract, align on endpoint design or how the ID is passed.

### Exercise D — Forward proxy returns 407

The client runs fine on a laptop, yet staging mandates an egress proxy. Staging returns `407`, and the team tries swapping `Authorization: Bearer ...` for a different token.

**Question:** Where does the real fix belong?

**Guided Answer:** `407` is proxy auth; inspect `Proxy-Authenticate`, proxy route, and `Proxy-Authorization` per infrastructure. Configuration lives in the transport/request factory, **not in `@GetExchange` or the origin Bearer token**. Test with a mock forward proxy, CONNECT, and TLS.

### Exercise E — Two clients show divergent p99 benchmarks

HTTP Interface uses an Apache HC5 pool of 50 connections; the generated client creates a new `OkHttpClient` per request. The team concludes "OpenAPI codegen is slow."

**Question:** Is the conclusion trustworthy?

**Guided Answer:** No. The benchmark changed **transport, pooling, and lifecycle**, not just codegen vs. proxy. Normalize transport/pool/concurrency/timeouts/payloads before measuring API overhead between the two approaches. Observe new sockets created, TLS handshakes, and pool pending counts.

### Exercise F — POST 202 treated as complete success

A generated method or HTTP Interface returns a DTO without preserving status. A newly updated API returns `202 Accepted` with an operation ID; the service immediately reports "reservation confirmed."

**Question:** How must the contract change?

**Guided Answer:** Preserve status/headers/body or return a domain result distinguishing `Created` from `Accepted(operationId)`, then poll/track operation state. A `202` response only means the task was accepted.

### Exercise G — Migrating clients and creating two reservations

An application sends POSTs through both an HTTP Interface and a generated client simultaneously to compare migration behavior. Each client uses a different idempotency key.

**Question:** Is this test safe?

**Guided Answer:** No. Two POSTs are two distinct logical operations to the server if keys differ, potentially creating duplicate reservations. Compare via mocks/sandbox fixtures or route live traffic through only one implementation at a time; never shadow side-effecting calls without a safe test mechanism.

### Exercise H — Nullable/constraint schema mismatch with Java record

OpenAPI marks `quantity` required with minimum 1. HTTP Interface uses `record ReserveRequest(String sku, int quantity)`, yet callers pass 0 and the request still goes out.

**Question:** Why didn't the annotation block it? Would a generated client definitely block it?

**Guided Answer:** `@RequestBody` only binds the body; it does not enforce all schema constraints automatically. Validation and tests are required. Generated clients may emit validation annotations or argument checks depending on tool/options, yet **you should never assume** every constraint is enforced at runtime. The provider must also validate server-side.

## 20. Checklist for Testing Proxies and Evaluating OpenAPI Codegen

### Before writing or generating a client

- [ ] Know the exact Spring Framework/Boot version, JDK, and adapter in use.
- [ ] Distinguish Java HTTP service proxies from network forward proxies.
- [ ] Possess a reliable provider contract source, API version, and environment base URLs.
- [ ] If using OpenAPI codegen: pin generator/version/options/templates/spec and dependencies.
- [ ] If writing HTTP Interface: review path/method/headers/body/return-type annotations and DTOs.
- [ ] Introduce a domain gateway/adapter when isolating business logic from HTTP implementation.

### Testing request and response accuracy

- [ ] Test creating a **real proxy** via `HttpServiceProxyFactory`; never rely solely on mocking Java interfaces.
- [ ] Test GET/POST/PUT/PATCH/DELETE per contract, covering method/path/query/header/body.
- [ ] Test raw URIs with spaces, `+`, `/`, `%`, Unicode, repeated queries, and avoid double encoding.
- [ ] Test JSON, multipart, form bodies, Content-Type/Accept, charsets, and real serializers.
- [ ] Test 200/201/202/204, `Location`, `ETag`, absent bodies, and unexpected statuses.
- [ ] Test 400/401/403/404/409/412/422/429/503 and Problem Details/vendor error bodies.
- [ ] Test required/nullable/enum/unknown fields/date-time/oneOf if used by the schema.
- [ ] With `WebClientAdapter`, use `StepVerifier` to prove subscription behavior and network attempt counts.
- [ ] If maintaining two implementations, run the **same independent contract suite**; compare domain semantics.

### Testing operations and security

- [ ] Test direct connections and connections via forward proxies, 407, CONNECT/TLS if required by environment.
- [ ] Test certificates/trust, cross-origin redirects, and zero credential leaks.
- [ ] Test connect/read/response/pool lease timeouts, DNS/TCP resets, slow bodies, and large bodies.
- [ ] Ensure response entities/streams are released; pools do not leak leases after failed calls.
- [ ] Never retry side-effecting POST/PUT/PATCH/DELETE without idempotency/reconciliation.
- [ ] Enforce bounded retries/backoff/deadlines; count attempts across app/gateway/mesh.
- [ ] Never log Authorization, Cookie, Proxy-Authorization, tokens, or PII.
- [ ] Observe status, latency, network errors, pool metrics, retries, and 202 accepted vs. business completion.
- [ ] Clarify client/connection manager/connector lifecycles; never recreate per request.

### CI and change governance

- [ ] Lint and version-control OpenAPI specs; detect breaking changes.
- [ ] Ensure generated sources are reproducible; regeneration yields no unexplained diffs.
- [ ] Never patch generated code directly without matching template/config/tests.
- [ ] Verify contract fixtures independently from the code under test.
- [ ] Run provider sandbox/canary tests commensurate with risk and maintain rollback paths.
- [ ] Never shadow two side-effecting transactions to compare old and new clients.
- [ ] Verify generator/client upgrades do not silently alter proxy, pool, TLS, timeout, auth, or URI encoding behavior.

**Conclusion:** Spring HTTP Interface provides a way to **declare HTTP calls with Java annotations and generate runtime proxies**; OpenAPI codegen uses a **machine-readable API specification to generate clients and often models**. HTTP Interface is concise and flexible for moderate APIs; codegen excels when specs are high-quality and endpoint/schema counts are large. Yet both can produce wrong URIs, leak credentials, mishandle 202/204/4xx responses, or cause duplicate side effects on retries. **Only testing real proxies against wire/contract expectations—combined with fault injection, version pinning, and production observability—proves a client is reliable.**
