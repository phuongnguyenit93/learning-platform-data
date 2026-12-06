# Synchronous RestClient and Low-Level Exchange Operations

## 1. When a Java application must call another REST API

An **Order Service** needs to call an **Inventory API** to check stock before confirming an order. Inventory API returns regular JSON, yet also supports **ETag/If-None-Match**, returning **304 Not Modified** when data is unchanged and **429 Too Many Requests** when overloaded. Occasionally Order Service must download a large CSV file from Inventory.

If the client is written merely as "GET URL then parse JSON", several scenarios break down: 304 has no body, 404 may represent a missing business item, 429 requires pacing requests, and large responses cannot safely be loaded entirely into RAM.

**Spring Framework RestClient** provides a **synchronous, fluent** HTTP API introduced in Spring Framework **6.1** (commonly used with Spring Boot 3.2+). There are two primary execution paths:

- **retrieve()**: the standard path to obtain Java objects or ResponseEntity via message converters and HTTP error status handling.
- **exchange()**: the low-level path providing a callback directly receiving **ClientHttpRequest** and **ClientHttpResponse**, giving explicit control over reading status, headers, bytes, and errors.

This lesson in the **INTEGRATION_API_REST** module connects Java clients to resource/URI contracts, HTTP methods and statuses, conditional requests, idempotency, authentication, security, errors, and testing. The focus is **choosing the right abstraction layer** and understanding exactly what happens when leaving the convenience of retrieve().

### After this lesson, you will be able to

1. Configure RestClient with a base URL, request factory, connect/read timeouts, and per-request headers.
2. Use **retrieve()** to read JSON, create resources, and map errors for straightforward responses.
3. Use **exchange()** for **200/304/404/429**, byte-bounded bodies, header inspection, and streaming downloads.
4. Distinguish **HTTP error statuses**, body-reading errors, transport failures, and timeouts; avoid arbitrary retries.
5. Test with **MockRestServiceServer** and real HTTP mock servers, covering auth, ETags, errors, and streaming.

## 2. RestClient is a synchronous HTTP client, not an HTTP server

~~~mermaid
sequenceDiagram
    participant O as Order Service
    participant C as RestClient
    participant I as Inventory API
    O->>C: get stock(sku)
    C->>I: GET /stocks/{sku}
    I-->>C: 200 JSON + ETag
    C-->>O: StockView or ResponseEntity
~~~

**Synchronous**: the calling thread waits for the response, error, or timeout. RestClient does not automatically turn blocking requests into reactive ones; if the application needs async/non-blocking composition, consider **WebClient**. **RestTemplate** may still exist in legacy codebases; **JDK HttpClient** is the pure Java option when Spring integration is unnecessary.

| Tool | Key difference |
|---|---|
| **RestClient** | Fluent, synchronous, **retrieve()/exchange()**, Spring converters |
| **WebClient** | Reactive, supports non-blocking composition |
| **RestTemplate** | Spring's template-style API, common in legacy code |
| **java.net.http.HttpClient** | JDK HTTP client, requires manual DTO/serialization integration |

**HTTP status still decides the outcome:** 200 carries a representation; 201 creates a resource (Location per contract); 202 only accepts a job; 204 and 304 **have no response body**; 400/422 report input issues; 404 may mean "SKU not found"; 409 is a business conflict; 412 means If-Match failed; 429/503 may require backoff. **200 does not mean "in stock"**: the actual quantity lives inside the DTO. RestClient lives on the **API-calling side**, not inside a Spring MVC controller.

## 3. Initializing RestClient once and configuring transport explicitly

Spring Boot 3.2+ example using **Java 17+**, **JdkClientHttpRequestFactory**, illustrative timeouts, and a controlled Inventory host:

~~~java
import java.net.http.HttpClient;
import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.MediaType;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Configuration
class InventoryClientConfig {
    @Bean
    RestClient inventoryRestClient(RestClient.Builder builder) {
        HttpClient jdk = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        JdkClientHttpRequestFactory factory =
            new JdkClientHttpRequestFactory(jdk);
        factory.setReadTimeout(Duration.ofSeconds(5));

        return builder
            .baseUrl("https://inventory.internal.example")
            .requestFactory(factory)
            .defaultHeader("Accept",
                MediaType.APPLICATION_JSON_VALUE)
            .build();
    }
}
~~~

**Configuration meaning:** reuse RestClient instead of creating one per request; **connect timeout** bounds establishing connections and **read/request timeout** bounds waiting for responses, alongside an overall workflow deadline. `JdkClientHttpRequestFactory` supports PATCH; request factory selection must account for TLS/proxy/pooling. **Redirect.NEVER** prevents forwarding credentials to unfamiliar locations. In production, load hosts/timeouts from validated config rather than hardcoded examples.

**Timeouts do not guarantee the server did not execute the request.** If a POST wrote data and the response arrived late, the client can time out even though the transaction succeeded. Retries must therefore consider **idempotency and business state**, not just network exceptions.

### 3.1. Who holds tokens and headers?

Never set a fixed personal access token via **defaultHeader("Authorization", ...)** on a singleton client. Obtain tokens from a valid credential source per request/use case:

~~~java
StockView stock = client.get()
    .uri("/stocks/{sku}", sku)
    .headers(headers -> headers.setBearerAuth(accessToken))
    .accept(MediaType.APPLICATION_JSON)
    .retrieve()
    .body(StockView.class);
~~~

**accessToken** must come from a trusted OAuth2/token provider with matching audience/scope; never forward tokens to other hosts or write Authorization to logs.

### 3.2. URI templates and user data

~~~java
client.get()
    .uri(uriBuilder -> uriBuilder
        .path("/stocks/{sku}")
        .queryParam("warehouse", warehouseCode)
        .build(sku))
    .retrieve()
    .body(StockView.class);
~~~

Use URI templates/builders, validate, and encode paths/queries. Never allow users to choose the full target URL of a client carrying bearer tokens: risk of **SSRF and token leakage**.

## 4. The standard path: retrieve() converts representations automatically

If Inventory API returns:

~~~http
GET /stocks/SKU-101 HTTP/1.1
Accept: application/json

HTTP/1.1 200 OK
ETag: "stock-SKU-101-v12"
Content-Type: application/json

{"sku":"SKU-101","availableQuantity":18}
~~~

Java DTO:

~~~java
record StockView(String sku, long availableQuantity) {}
~~~

When only the body is needed:

~~~java
StockView stock = client.get()
    .uri("/stocks/{sku}", "SKU-101")
    .accept(MediaType.APPLICATION_JSON)
    .retrieve()
    .body(StockView.class);
~~~

When status, ETag, or other headers are also needed:

~~~java
ResponseEntity<StockView> response = client.get()
    .uri("/stocks/{sku}", "SKU-101")
    .retrieve()
    .toEntity(StockView.class);

String etag = response.getHeaders().getETag();
StockView body = response.getBody();
~~~

**HTTP message converters** (usually Jackson with Spring Boot JSON auto-configuration) convert the body to **StockView**. If the provider or type is incompatible, deserialization fails; **that is not evidence the server returned 404 or 409**. If the response body is empty, **body()** may return null; check per contract instead of blindly unboxing or dereferencing.

### 4.1. POST, Content-Type, and Location

~~~java
record CreateReservation(String sku, long quantity) {}
record ReservationView(String id, String status) {}

ResponseEntity<ReservationView> created = client.post()
    .uri("/reservations")
    .contentType(MediaType.APPLICATION_JSON)
    .accept(MediaType.APPLICATION_JSON)
    .headers(h -> h.setBearerAuth(accessToken))
    .header("Idempotency-Key", operationKey)
    .body(new CreateReservation("SKU-101", 2))
    .retrieve()
    .toEntity(ReservationView.class);

if (created.getStatusCode().value() != 201 ||
        created.getHeaders().getLocation() == null) {
    throw new UpstreamProtocolException("Expected 201 + Location");
}
~~~

This illustrates an API **promising 201 + Location**. Not every POST creates a resource or returns a body. **Idempotency-Key** here relies on an **upstream contract feature**, not an automatic header causing every REST API to deduplicate. If the response is **202**, monitor the job per contract rather than assuming the reservation is already finalized.

### 4.2. Conditional PATCH to prevent lost updates

~~~java
ResponseEntity<StockView> updated = client.patch()
    .uri("/stocks/{sku}", "SKU-101")
    .contentType(MediaType.valueOf("application/merge-patch+json"))
    .header("If-Match", strongEtagFromEarlierGet)
    .body(java.util.Map.of("displayName", "Bút mới"))
    .retrieve()
    .toEntity(StockView.class);
~~~

**If-Match** is a precondition: **412** means the ETag no longer matches; **428** may mean the server requires the missing header. The client must not silently GET a fresh ETag and replay the stale PATCH without merge rules or user intent. With **application/merge-patch+json**, the body carries Merge Patch semantics (including missing/null fields) per contract; if only custom operations are supported, publish the exact media type and semantics.

## 5. retrieve(): status handlers and three distinct error kinds

With **retrieve()**, HTTP **4xx/5xx** responses are treated as errors by default, typically via **RestClientResponseException**. Statuses can be mapped to domain exceptions using **onStatus**:

~~~java
StockView loadStock(RestClient client, String sku) {
    return client.get()
        .uri("/stocks/{sku}", sku)
        .retrieve()
        .onStatus(s -> s.value() == 404, (request, response) -> {
            throw new StockNotFoundException(sku);
        })
        .onStatus(HttpStatusCode::is5xxServerError,
            (request, response) -> {
                throw new InventoryUnavailableException(
                    "Inventory API unavailable");
            })
        .body(StockView.class);
}
~~~

Custom exceptions must be defined by the application; **HttpStatusCode** is a Spring type. Never log entire error bodies that may contain PII or secrets. **400/409/412/429** must be mapped by use case if callers explicitly handle them.

| Issue type | Interpretation |
|---|---|
| **404/409/412/429/503** | Received an **HTTP response** from upstream; status/headers can be inspected |
| **ResourceAccessException**, timeout/DNS/connection reset | **Transport** failure; a response may never have arrived |
| 200 with malformed JSON, wrong schema, or oversized body | **Decode/protocol** error; never turn into 404/409 |

Never catch all **RestClientException** and declare "upstream returned 500". Use **retrieve()** for **200 JSON**, **201 ResponseEntity**, and **204 toBodilessEntity()**. When handling **304, 404 as a normal outcome, multiple body types, or streams**, switch to **exchange()** and handle statuses explicitly.

## 6. exchange(): full control comes with full responsibility

Per Spring's API, **exchange()** accepts a callback receiving low-level **request** and **response** objects. It is an alternative to retrieve(), not a follow-up step chained after retrieve().

~~~java
String decision = client.get()
    .uri("/stocks/{sku}", "SKU-101")
    .exchange((request, response) -> {
        int status = response.getStatusCode().value();
        if (status == 304) return "NOT_MODIFIED";
        if (status == 200) return "FRESH";
        if (status == 404) return "MISSING";
        throw new UpstreamProtocolException(
            "Unexpected upstream HTTP status: " + status);
    });
~~~

**Three critical differences:**

1. **None of retrieve()'s status handlers apply, including builder defaultStatusHandler.** The callback must handle **4xx, 5xx, redirects, 304, bodies, and headers** per contract.
2. The response inside **exchange() is closed by Spring once the callback returns** (for standard overloads). Never return **response.getBody()** or an InputStream/response object out of the callback to read later.
3. Handling the response entity at a low level does **not invoke converters automatically to deserialize DTOs**: use an explicit ObjectMapper/decoder, bounded stream reading, or appropriate operations.

### 6.1. Complete example: returning conditional GET outcomes

Inventory API supports **GET /stocks/{sku}** with **If-None-Match**. Instead of returning 304 as a "null stock", define distinct outcomes:

~~~java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

sealed interface StockLookup permits FreshStock, UnchangedStock,
                                      MissingStock {}
record FreshStock(StockView stock, String etag)
        implements StockLookup {}
record UnchangedStock(String etag) implements StockLookup {}
record MissingStock() implements StockLookup {}

final class InventoryGateway {
    private static final int MAX_JSON_BYTES = 256 * 1024;
    private final RestClient client;
    private final ObjectMapper mapper;

    InventoryGateway(RestClient client, ObjectMapper mapper) {
        this.client = client;
        this.mapper = mapper;
    }

    StockLookup getStock(String sku, String cachedEtag) {
        return client.get()
            .uri("/stocks/{sku}", sku)
            .accept(MediaType.APPLICATION_JSON)
            .headers(h -> {
                if (cachedEtag != null) {
                    h.set(HttpHeaders.IF_NONE_MATCH, cachedEtag);
                }
            })
            .exchange((request, response) -> {
                int status = response.getStatusCode().value();
                String etag = response.getHeaders().getETag();

                if (status == 304) {
                    return new UnchangedStock(etag);
                }
                if (status == 404) {
                    return new MissingStock();
                }
                if (status == 200) {
                    MediaType actual =
                        response.getHeaders().getContentType();
                    if (actual == null ||
                            !MediaType.APPLICATION_JSON
                                .isCompatibleWith(actual)) {
                        throw new UpstreamProtocolException(
                            "Expected application/json");
                    }
                    byte[] bytes = readAtMost(
                        response.getBody(), MAX_JSON_BYTES);
                    StockView stock =
                        mapper.readValue(bytes, StockView.class);
                    return new FreshStock(stock, etag);
                }

                // Never treat 429/503/3xx or error bodies as StockView.
                throw new UpstreamStatusException(status,
                    response.getHeaders().getFirst(
                        HttpHeaders.RETRY_AFTER));
            });
    }

    private static byte[] readAtMost(InputStream in, int max)
            throws IOException {
        ByteArrayOutputStream out =
            new ByteArrayOutputStream(Math.min(max, 8192));
        byte[] chunk = new byte[8192];
        int total = 0;
        int n;
        while ((n = in.read(chunk)) != -1) {
            if (n > max - total) {
                throw new UpstreamPayloadTooLargeException();
            }
            out.write(chunk, 0, n);
            total += n;
        }
        return out.toByteArray();
    }
}
~~~

**The exceptions** in this snippet are application-defined types. The code assumes **StockView** from section 4 and **Jackson ObjectMapper**. In a real Java file, place records/classes with appropriate visibility and add necessary dependencies and imports. This is an intentional implementation for a small API; JSON schema validation and stock rules may need to be added.

**Why does readAtMost matter?** **Content-Length** may be missing or untrustworthy; relying solely on that header and calling **readAllBytes()** risks exhausting RAM. For small/bounded bodies, buffering up to **256 KiB** is reasonable; large files must **stream to storage**. JSON parse errors or oversized payloads should never be translated into 404.

### 6.2. 304 does not guarantee a cached body exists

If **UnchangedStock** is returned, the caller may only reuse a cached entry **that is still valid for the ETag, permissions scope, variant, and cache policy**. Receiving 304 without a local cache cannot construct StockView from an empty response: either perform an unconditional query or treat it as a protocol inconsistency per contract. **ETag is a validator**, not an authorization mechanism or user identifier.

### 6.3. 429, 503, and Retry-After

For **429** or **503**, the callback can preserve **status + Retry-After** in a typed exception/result; never return "availableQuantity=0" when upstream is temporarily overloaded. `Retry-After` can be **delay-seconds or an HTTP-date**, and must be parsed properly with an upper cap and deadline. Avoid turning every non-200 response into a generic error that hides the cause.

## 7. Large downloads: reading and closing responses with the right lifecycle

For **GET /exports/{id}** returning CSV, do not do this:

~~~java
// Anti-pattern: loads the entire large file into RAM.
byte[] csv = client.get()
    .uri("/exports/{id}", id)
    .retrieve()
    .body(byte[].class);
~~~

When a file can be large, use **exchange() to read the InputStream inside the callback** and write to a controlled destination. A simplified version:

~~~java
long copyWithLimit(InputStream in, OutputStream out, long limit)
        throws IOException {
    byte[] buffer = new byte[16 * 1024];
    long total = 0;
    int n;
    while ((n = in.read(buffer)) != -1) {
        if (n > limit - total) {
            throw new UpstreamPayloadTooLargeException();
        }
        out.write(buffer, 0, n);
        total += n;
    }
    return total;
}

void downloadExport(RestClient client, String id,
                    OutputStream trustedDestination) {
    client.get()
        .uri("/exports/{id}", id)
        .accept(MediaType.valueOf("text/csv"))
        .exchange((request, response) -> {
            if (response.getStatusCode().value() != 200) {
                throw new UpstreamStatusException(
                    response.getStatusCode().value(), null);
            }
            MediaType type = response.getHeaders().getContentType();
            if (type == null ||
                    !MediaType.valueOf("text/csv").isCompatibleWith(type)) {
                throw new UpstreamProtocolException("Expected text/csv");
            }
            copyWithLimit(response.getBody(), trustedDestination,
                50L * 1024 * 1024);
            return null;
        });
}
~~~

**OutputStream** and the exceptions are application-provided; add appropriate Java/Spring imports. In production, **the download target should be a private temporary file**, with quotas and error cleanup; only after download completes, verify checksum/format and **atomically move** it to publish the finished file. Never overwrite files using names from upstream **Content-Disposition**. If the callback fails after partial writes, **never let the temporary file stand as completed data**.

**Never return the response InputStream out of exchange()**: the response closes after the callback, leaving callers with an unusable stream. Never read XML/CSV/binary from an untrusted source and execute its contents under service privileges. For high concurrency downloads, enforce limits on concurrency, connection pool, deadlines, and storage capacity.

## 8. Conditional requests, retries, and safety

**GET with If-None-Match** revalidates cache:

~~~http
GET /stocks/SKU-101 HTTP/1.1
If-None-Match: "stock-SKU-101-v12"

HTTP/1.1 304 Not Modified
ETag: "stock-SKU-101-v12"
~~~

**304 carries no body**; the client reuses StockView only when the cache remains valid by ETag, principal/tenant, Vary, and Cache-Control. Receiving 304 without a cached copy requires an unconditional query or handling the mismatch. **412** on PATCH means precondition failed; never automatically fetch a new ETag to overwrite. **409** is a business conflict requiring a different resolution.

| Scenario | Recommended action |
|---|---|
| GET timeout | May retry finitely if deadline and policy allow |
| 429/503 with Retry-After | Parse delay-seconds/HTTP-date, backoff + jitter, capped |
| POST timeout after sending | **Unknown if committed**; retry safely only if upstream has an idempotency contract |
| Stale PATCH receives 412 | GET and resolve conflict before sending new changes |
| 400/401/403 from bad request/permissions | Never loop identically |
| Redirect 301/302/307/308 | Follow host/method/credentials only per trusted policy |

Enforce a **retry budget, total deadline, and concurrency limit**; infinite retries when upstream is overloaded trigger a retry storm. **Retry-After** does not override deciding whether an operation is actually retry-safe.

## 9. Security, observability, and trust boundaries

| Risk | Control |
|---|---|
| **SSRF/redirect/token leak** | Call only approved HTTPS hosts, block redirects outside allowlist, never disable TLS verification |
| Wrong-audience or logged credentials | Obtain tokens from trusted sources, minimal scopes, never put tokens in URLs/queries/logs |
| String-concatenated user URI/paths | Validate inputs, use URI templates/builders with encoding |
| Oversized JSON/CSV or wrong Content-Type | Check type, byte cap, parser limits, cleanup on failure |
| Cross-tenant cache/ETag reuse | Scope by principal, permissions, variant, and cache policy |
| Mass hanging synchronous HTTP calls | Timeouts, connection/concurrency limits, deadlines, and circuit breakers where appropriate |
| Logs/metrics leaking PII | Use route templates/status classes/latency/retry counts; never include tokens or raw SKU/tenant IDs |

**HTTP 200 does not prove content is trustworthy** or authorized for another caller. When your service exposes its own REST API, map upstream failures into **safe Problem Details** matching your contract—never return raw upstream HTML/SQL/stack traces verbatim. Forward status codes only when semantics genuinely align; for instance, an upstream 404 SKU might map to a domain conflict during order reservation.

## 10. Testing RestClient via MockRestServiceServer and real HTTP

**MockRestServiceServer** integrates with Spring RestClient to intercept requests and return mock responses without opening network ports. Bind the mock server **to the builder before calling build() on the client**:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;

class InventoryGatewayTest {
    @Test
    void returnsFreshStockFor200() {
        RestClient.Builder builder = RestClient.builder()
            .baseUrl("https://inventory.example.test");
        MockRestServiceServer server =
            MockRestServiceServer.bindTo(builder).build();
        InventoryGateway gateway = new InventoryGateway(
            builder.build(), new ObjectMapper());

        server.expect(requestTo(
                "https://inventory.example.test/stocks/SKU-101"))
            .andExpect(method(HttpMethod.GET))
            .andRespond(withSuccess(
                "{\"sku\":\"SKU-101\",\"availableQuantity\":18}",
                MediaType.APPLICATION_JSON));

        StockLookup result = gateway.getStock("SKU-101", null);
        assertInstanceOf(FreshStock.class, result);
        assertEquals(18L,
            ((FreshStock) result).stock().availableQuantity());
        server.verify();
    }

    @Test
    void preservesNotModifiedWithoutParsingBody() {
        RestClient.Builder builder = RestClient.builder()
            .baseUrl("https://inventory.example.test");
        MockRestServiceServer server =
            MockRestServiceServer.bindTo(builder).build();
        InventoryGateway gateway = new InventoryGateway(
            builder.build(), new ObjectMapper());

        server.expect(requestTo(
                "https://inventory.example.test/stocks/SKU-101"))
            .andExpect(header("If-None-Match",
                "\"stock-SKU-101-v12\""))
            .andRespond(withStatus(HttpStatus.NOT_MODIFIED));

        StockLookup result = gateway.getStock(
            "SKU-101", "\"stock-SKU-101-v12\"");
        assertInstanceOf(UnchangedStock.class, result);
        server.verify();
    }
}
~~~

**InventoryGateway, StockLookup, FreshStock, and UnchangedStock** come from section 6. Unit tests must also cover **404 → MissingStock**, **503/429 → UpstreamStatusException**, malformed 200 JSON, wrong Content-Type, and bodies exceeding 256 KiB.

### 10.1. Proving exchange() bypasses status handlers

A valuable test: configure the builder's **defaultStatusHandler** to throw a marker exception on 5xx responses. Call the same 503 upstream stub:

- Via **retrieve()**, the custom handler must trigger.
- Via **exchange()**, the callback **does not** run that handler; the test must receive the **UpstreamStatusException** thrown directly by the callback.

This test prevents regressions when refactoring "retrieve → exchange to read ETag" and accidentally dropping error handling. Similarly, **204/304** tests must confirm no JSON deserialization runs on empty bodies.

### 10.2. Testing transport with a mock web server

MockRestServiceServer **does not fully simulate TCP/TLS, redirects, streaming timing, or network failures**. With **WireMock, OkHttp MockWebServer, or a real local HTTP test server**, use the same request factory/timeouts as production to test:

| Scenario | Expectation |
|---|---|
| Connection refused / read timeout | Transport error distinguished from HTTP status |
| Returns 429/503 with Retry-After | Backoff per contract, no retry storm |
| 200 response with wrong Content-Length or large stream | Byte cap holds; partial data never published on failure |
| Redirect to host outside allowlist | Does not forward token / does not auto-follow |
| 200 with wrong media type or bad JSON | Protocol/decoding error, no fake stock returned |
| POST timeout after upstream commits | Retry only per Idempotency-Key; no duplicate reservation |

For tests passing through a proxy/API gateway, check **TLS, base path, Authorization redaction, tracing headers, and 304/429 behavior** end-to-end. Mocks verify local logic; integration tests catch discrepancies between the real HTTP client and runtime.

## 11. Practical exercise: reservation client with caching and error bounds

Build a synchronous **ReservationGateway** for this API:

~~~text
GET  /stocks/{sku}       -> 200 JSON + ETag | 304 | 404
POST /reservations       -> 201 + Location | 409 | 429 | 503
GET  /exports/{id}       -> 200 text/csv, max 50 MiB
~~~

**Tasks:** (1) configure RestClient with HTTPS host, connect/read timeouts, and no arbitrary redirect following; (2) use **retrieve()** for JSON POST, adding **Idempotency-Key** from a valid operation ID; (3) use **exchange()** for GET stock to handle 304/404 without deserializing empty bodies; (4) stream CSV to a temporary file, enforce actual byte cap, and clean up on error; (5) write tests for **304 + ETag**, **429 Retry-After**, **timeout after POST**, **wrong Content-Type**, and **oversized response**.

**Hints:** Use result types **Fresh/Unchanged/Missing** for stock. Use cache only when principal/variant match. **201** requires Location per contract; **409** requires business handling, **429/503** apply bounded backoff, and POST timeout does not prove a reservation was not created. Only atomically move the temporary file to the target file once export succeeds. Assert statuses/headers as well as final data, not just DTOs.

## 12. Pre-production checklist for the client

- [ ] RestClient is configured for reuse; has **base URL, TLS, timeouts, redirect policy**, and proper concurrency limits.
- [ ] Use **retrieve()** when status/body are simple; use **exchange()** when low-level status/headers/streams are needed and **handle every status**.
- [ ] **Never return InputStream from exchange()** out of the callback; process/close streams within the response lifecycle.
- [ ] Do not rely on Content-Length as the sole limit; enforce byte caps, parser validation, and partial download cleanup.
- [ ] Distinguish **HTTP 4xx/5xx, network/timeout errors, and decode errors**; never collapse into a generic status.
- [ ] Conditional GET **304** uses properly scoped cache; **412** never auto-retries with a fresh ETag.
- [ ] POST retries require an **idempotency contract**; 429/503 retries obey Retry-After, backoff, jitter, and deadlines.
- [ ] Credentials never leak via redirect hosts, URLs/queries/logs; enforce auth scopes and SSRF checks.
- [ ] Cover **MockRestServiceServer** tests for mapping, **mock HTTP server** tests for transport, and contract tests against real APIs.
- [ ] Monitoring tracks errors by route/status class, retry budget, timeouts, and latency without exposing PII.

References: [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html); [Spring — Testing Client Applications](https://docs.spring.io/spring-framework/reference/testing/spring-mvc-test-client.html); [Spring 6.1 — JdkClientHttpRequestFactory API](https://docs.spring.io/spring-framework/docs/6.1.8/javadoc-api/org/springframework/http/client/JdkClientHttpRequestFactory.html); [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110); [RFC 9457 — Problem Details](https://www.rfc-editor.org/rfc/rfc9457); [OpenAPI Specification](https://spec.openapis.org/oas/latest.html).

**Remember:** **RestClient** enables fluent synchronous REST calls in Java. **retrieve()** optimizes typical body conversion; **exchange()** grants low-level control over status, headers, and bytes, while requiring manual error handling, data bounds, and response lifecycle management. A reliable HTTP client must obey API semantics **and** be verified across both mocks and real transport.
