# Choosing Java HttpClient, RestClient, or WebClient Based on Requirements

## 1. Problem: choosing an HTTP client based on processing flow

An order service needs to call the Catalog API to read products, the Payment API to process payments, and the shipping system to receive continuous updates. All three use HTTP, but they differ in response time, number of concurrent requests, retry capability, and execution model.

Java has **HttpClient** in the JDK; Spring provides **RestClient** for synchronous HTTP and **WebClient** for the reactive model. All three can send GET/POST, but choosing a client solely for its syntax can easily lead to **blocking the event loop, missing timeouts, connection exhaustion, or mishandling HTTP statuses**.

This lesson belongs to the **Java Clients** chapter of the **INTEGRATION_API_REST** module: integrating REST APIs by resources, URIs, HTTP methods/statuses, data contracts, caching, idempotency, OpenAPI, authentication/authorization, and testing. Examples use **Java 17+**, **Spring Framework 6.1+/Spring Boot 3.2+** for RestClient, and Spring WebFlux/Reactor for WebClient.

After this lesson, you will be able to:

1. Distinguish **synchronous**, **asynchronous**, and **reactive** execution flows.
2. Choose HttpClient, RestClient, or WebClient based on actual requirements.
3. Write a client with DTOs, timeouts, status handling, security, and bounded retries.
4. Decide when streaming/SSE is needed and when blocking is appropriate.
5. Test HTTP contracts with a mock server and integration tests.

## 2. Initial decision table

| Criterion | Java HttpClient (JDK) | Spring RestClient | Spring WebClient |
| --- | --- | --- | --- |
| Dependency | JDK, package **java.net.http** | **spring-web** | **spring-webflux** and Reactor |
| API style | Request builder; send/sendAsync | Fluent **synchronous** | Fluent, returns **Mono/Flux** |
| Synchronous | **send** blocks thread | **retrieve().body** blocks thread | Only blocks if caller forces **block()** |
| Asynchronous | **CompletableFuture** from sendAsync | Coordinate executor manually if needed | Reactive streams/non-blocking I/O with appropriate connector |
| JSON binding | Use Jackson/Gson manually | Spring HttpMessageConverters | Spring codecs |
| HTTP error | Check status manually | Raises by default on 4xx/5xx with retrieve | Signals error by default on 4xx/5xx with retrieve |
| Streaming | Has BodyHandlers/InputStream/Publisher, managed manually | Can read streams synchronously | Convenient for Flux/SSE/NDJSON |
| Suitable context | Standalone SDK, CLI, non-Spring apps | **Spring MVC** calling APIs synchronously | **Spring WebFlux**, high I/O or long-lived streams |

**Quick selection rule:** For a Spring MVC backend mostly doing JSON request/response, start with **RestClient**. For a WebFlux pipeline or streaming data flows, consider **WebClient**. For Java libraries without Spring dependencies, use **JDK HttpClient**.

**WebClient is not automatically faster than RestClient.** Latency depends on the target system, pool, timeouts, serialization, threads, and load. Adding Reactor to a blocking application just to do a simple GET may only increase complexity.

### Questions to ask before choosing

- Is the called endpoint a **single short request**, many parallel requests, or a long-lived stream?
- Does the current service run **Spring MVC/servlet**, **WebFlux**, or plain Java?
- How many concurrent calls will there be; how many connections/threads are allowed to be held?
- Must the client handle **200/201/202/204**, **ETag/Location/Retry-After**, and Problem Details?
- Does the HTTP call have side effects like payment, requiring **Idempotency-Key**?
- Are there requirements for proxy, mTLS, OAuth2, audit, monitoring, and shared infrastructure testing?

## 3. One REST contract used across all three clients

Fetching product information:

~~~http
GET /api/v1/products/prod-42 HTTP/1.1
Host: catalog.example.internal
Authorization: Bearer <access-token>
Accept: application/json
X-Request-Id: req-781
~~~

Successful response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "product-42-v7"
Cache-Control: private, max-age=30

{
  "id": "prod-42",
  "name": "Java API Handbook",
  "priceVnd": 180000
}
~~~

When not found:

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json

{
  "type": "https://api.example.internal/problems/not-found",
  "title": "Product not found",
  "status": 404,
  "code": "PRODUCT_NOT_FOUND"
}
~~~

Java DTO:

~~~java
public record ProductView(String id, String name, long priceVnd) {}
~~~

**Do not use a success DTO to parse an error body.** The HTTP status, response headers, Content-Type, and JSON schema together form the contract. A 404 response from Catalog can be mapped to a domain error in the calling service; it is not necessarily passed through as a 404 to the aggregator API's client.

Types such as **ProductNotFoundException**, **UpstreamHttpException**, and **CatalogProperties** below are application-defined components; the examples focus on client mechanics.

## 4. Java HttpClient: no Spring dependency

JDK **java.net.http.HttpClient** provides HTTP/1.1 and HTTP/2 if negotiated, supporting synchronous **send** and asynchronous **sendAsync**. You manage JSON mapping yourself.

~~~java
public final class JdkCatalogClient {
    private final HttpClient http;
    private final ObjectMapper mapper;
    private final URI baseUri;

    public JdkCatalogClient(URI baseUri, ObjectMapper mapper) {
        this.baseUri = baseUri;
        this.mapper = mapper;
        this.http = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();
    }

    public ProductView find(String productId, String token)
            throws IOException, InterruptedException {

        // Only accept IDs validated against an allowlist.
        URI uri = baseUri.resolve(
            "/api/v1/products/" + productId);

        HttpRequest req = HttpRequest.newBuilder(uri)
            .timeout(Duration.ofSeconds(6))
            .header("Authorization", "Bearer " + token)
            .header("Accept", "application/json")
            .GET()
            .build();

        HttpResponse<String> response = http.send(
            req, HttpResponse.BodyHandlers.ofString(
                StandardCharsets.UTF_8));

        int status = response.statusCode();
        if (status == 404) {
            throw new ProductNotFoundException(productId);
        }
        if (status < 200 || status >= 300) {
            throw new UpstreamHttpException(status);
        }
        return mapper.readValue(response.body(), ProductView.class);
    }
}
~~~

**URI warning:** concatenating an ID into the path as shown above is only safe when the ID is verified to be a simple path segment (e.g., letters, digits, hyphens, underscores). If the ID contains slashes, question marks, or special characters, you must **encode the path segment**, and never let the client control the endpoint URL. **baseUri** must come from trusted configuration, not directly from the user.

**connectTimeout** bounds connection establishment; **HttpRequest.timeout** bounds request duration per the JDK API. These are two timeouts with different meanings. **send** blocks the current thread; if InterruptedException is received, the caller must handle the interrupt according to policy.

### Asynchronous with sendAsync

~~~java
public CompletableFuture<ProductView> findAsync(
        String productId, String token) {

    URI uri = baseUri.resolve(
        "/api/v1/products/" + productId);
    HttpRequest req = HttpRequest.newBuilder(uri)
        .timeout(Duration.ofSeconds(6))
        .header("Authorization", "Bearer " + token)
        .header("Accept", "application/json")
        .GET().build();

    return http.sendAsync(
            req, HttpResponse.BodyHandlers.ofString(
                StandardCharsets.UTF_8))
        .thenApply(response -> {
            int code = response.statusCode();
            if (code == 404) {
                throw new ProductNotFoundException(productId);
            }
            if (code < 200 || code >= 300) {
                throw new UpstreamHttpException(code);
            }
            try {
                return mapper.readValue(
                    response.body(), ProductView.class);
            } catch (JsonProcessingException ex) {
                throw new CompletionException(ex);
            }
        });
}
~~~

**CompletableFuture is not a Reactive Streams Publisher.** Using sendAsync keeps the caller from waiting synchronously, but it does not automatically provide backpressure, a circuit breaker, or a limit on concurrent requests. For many calls, use a semaphore/bulkhead or an appropriate executor. Reuse **a single HttpClient** instead of creating new ones repeatedly to avoid unnecessary resource management.

## 5. Spring RestClient: fluent and synchronous

**RestClient**, available since Spring Framework 6.1, fits **Spring MVC** services using normal request flows.

~~~java
@Configuration
public class CatalogHttpConfiguration {
    @Bean
    RestClient catalogRestClient(
            RestClient.Builder builder,
            CatalogProperties cfg) {
        return builder
            .baseUrl(cfg.baseUrl())
            .defaultHeader(HttpHeaders.ACCEPT,
                MediaType.APPLICATION_JSON_VALUE)
            .build();
    }
}

@Service
public class RestCatalogClient {
    private final RestClient client;

    public RestCatalogClient(RestClient catalogRestClient) {
        this.client = catalogRestClient;
    }

    public ProductView find(String id, String token) {
        return client.get()
            .uri("/api/v1/products/{id}", id)
            .headers(h -> h.setBearerAuth(token))
            .retrieve()
            .onStatus(status -> status.value() == 404,
                (request, response) -> {
                    throw new ProductNotFoundException(id);
                })
            .body(ProductView.class);
    }
}
~~~

Spring **HttpMessageConverters** map JSON to DTOs. With **retrieve**, 4xx/5xx responses normally raise an exception by default when not handled by a custom handler. **RestClient is still blocking:** calling **body(...)** waits for HTTP and deserialization before returning.

If headers are needed:

~~~java
ResponseEntity<ProductView> response = client.get()
    .uri("/api/v1/products/{id}", id)
    .retrieve()
    .toEntity(ProductView.class);

String etag = response.getHeaders().getETag();
ProductView product = response.getBody();
~~~

Downstream ETag/Cache-Control headers do not automatically become valid metadata for the aggregated resource in the current service. They must be recomputed based on your API's representation, permissions, and business state.

## 6. Spring WebClient: non-blocking and reactive

**WebClient** belongs to WebFlux and returns **Mono** (at most one value) or **Flux** (multiple values). With a non-blocking I/O connector like Reactor Netty, it manages many pending requests without holding one platform thread per request.

~~~java
@Configuration
public class ReactiveCatalogConfiguration {
    @Bean
    WebClient catalogWebClient(
            WebClient.Builder builder,
            CatalogProperties cfg) {
        return builder
            .baseUrl(cfg.baseUrl())
            .defaultHeader(HttpHeaders.ACCEPT,
                MediaType.APPLICATION_JSON_VALUE)
            .build();
    }
}

@Service
public class ReactiveCatalogClient {
    private final WebClient client;

    public ReactiveCatalogClient(WebClient catalogWebClient) {
        this.client = catalogWebClient;
    }

    public Mono<ProductView> find(String id, String token) {
        return client.get()
            .uri("/api/v1/products/{id}", id)
            .headers(h -> h.setBearerAuth(token))
            .retrieve()
            .onStatus(status -> status.value() == 404,
                response -> Mono.error(
                    new ProductNotFoundException(id)))
            .bodyToMono(ProductView.class);
    }
}
~~~

**A Mono only initiates HTTP upon subscription.** Re-subscribing to the same cold Mono can resend the request, which is especially dangerous for POSTs with side effects. Do not call **.block()** inside a Reactor event loop: doing so can stall it or cause runtime errors. If an MVC service uses .block() at an imperative boundary, that operation is still **blocking** and needs an explicit timeout.

Two independent I/O calls can be combined:

~~~java
Mono<Tuple2<ProductView, InventoryView>> together = Mono.zip(
    catalogClient.find(productId, token),
    inventoryClient.read(productId, token));
~~~

Mono.zip usually lets both sources run concurrently on subscription. You must decide the behavior if one source errors or completes empty. Do not hide errors or turn an empty result into valid data if the contract forbids it.

## 7. Streaming, SSE, and large payloads

For short JSON, all three clients work well. However, large files, NDJSON, or SSE need to be processed **incrementally**, without always loading the entire body into a single String/byte[].

| Need | JDK HttpClient | RestClient | WebClient |
| --- | --- | --- | --- |
| Short JSON | ofString + ObjectMapper | body(DTO.class) | bodyToMono(DTO.class) |
| Large file download | BodyHandlers.ofFile/ofInputStream | Stream via request factory | Flux/DataBuffer |
| NDJSON | Parse stream manually | Synchronous stream | bodyToFlux(DTO.class) |
| SSE with id/event/data | Parse manually or use helper library | Possible but less convenient | Flux of ServerSentEvent |

WebClient reading SSE while preserving metadata:

~~~java
Flux<ServerSentEvent<ProductEvent>> stream = client.get()
    .uri("/api/v1/products/events")
    .accept(MediaType.TEXT_EVENT_STREAM)
    .retrieve()
    .bodyToFlux(new ParameterizedTypeReference<
        ServerSentEvent<ProductEvent>>() {});
~~~

**SSE does not guarantee the client receives every event.** On network drop, you need reconnect, Last-Event-ID if the server supports durable replay, and a **state GET** as fallback. When id/cursor is not needed, you can read bodyToFlux(ProductEvent.class); however, that loses the frame metadata needed for resume.

**Avoid collectList on an unbounded Flux**: it waits for the stream to end and accumulates data in RAM. Use per-event processing, size/time bounds, checkpoints, or bounded batch persistence. Reactor backpressure helps coordinate within the pipeline; it does not guarantee a remote HTTP server will slow down emission.

For large files, check Content-Length when available, limit actual bytes received, close the stream/cancel the subscription, and do not trust external filenames from Content-Disposition. For CSV/PDF, use the appropriate schema/media type; do not mistakenly deserialize a Problem Details error file into a success DTO.

## 8. Timeouts, pools, concurrency, and connections

Distinguish **connect timeout** (creating a connection), **response/read timeout** (reading), **overall deadline** (budget for the entire workflow), **pool acquire timeout** (waiting for a connection), and **idle timeout** (inactive connection). A 2-second connect timeout does **not** prevent downstream from holding a connection too long after the connection succeeds.

### JDK HttpClient

~~~java
HttpClient http = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(2))
    .followRedirects(HttpClient.Redirect.NEVER)
    .build();

HttpRequest req = HttpRequest.newBuilder(uri)
    .timeout(Duration.ofSeconds(6))
    .GET().build();
~~~

The JDK request timeout does not replace the total deadline of a retry chain. Do not create a new HttpClient per request; reuse it to leverage connection management.

### RestClient using JDK request factory

~~~java
HttpClient transport = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(2))
    .followRedirects(HttpClient.Redirect.NEVER)
    .build();

JdkClientHttpRequestFactory factory =
    new JdkClientHttpRequestFactory(transport);
factory.setReadTimeout(Duration.ofSeconds(5));

RestClient rest = RestClient.builder()
    .baseUrl("https://catalog.example.internal")
    .requestFactory(factory)
    .build();
~~~

Spring has multiple ClientHttpRequestFactory implementations; timeouts, TLS, proxy, and connection pooling **depend on the actual transport**. Do not assume one RestClient setting applies automatically to all factories. Under high load, review connection limits and pool acquire time.

### WebClient using Reactor Netty

~~~java
reactor.netty.http.client.HttpClient netty =
    reactor.netty.http.client.HttpClient.create()
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 2000)
        .responseTimeout(Duration.ofSeconds(5));

WebClient web = WebClient.builder()
    .baseUrl("https://catalog.example.internal")
    .clientConnector(new ReactorClientHttpConnector(netty))
    .build();
~~~

The example requires Reactor Netty, **ChannelOption**, and **ReactorClientHttpConnector**. With another connector, timeout configuration differs. Transport **responseTimeout** and **Mono.timeout(Duration)** based on signal emission time are not completely identical. SSE with infrequent heartbeats can be falsely disconnected if read/response timeout is set too short.

**Concurrency limits are as important as timeouts:** if downstream can only handle 30 concurrent requests, letting 5,000 requests pile into the pool will cause queuing/delays. Use a semaphore/bulkhead or concurrency limit, bounded queue, appropriate connection pool, and metrics. Reactive does not eliminate CPU, socket, or downstream quota limits.

## 9. HTTP status, Problem Details, and network errors

The three clients differ in exceptions, but **the HTTP contract is the same**:

| Outcome | Interpretation |
| --- | --- |
| 200/201 | Read success DTO and metadata according to schema |
| 202 | Task accepted; poll operation status, do not treat as complete |
| 204/304 | No body; do not try to parse JSON |
| 400/404/409/422 | Read contract error, normally do not auto-retry |
| 401/403 | Needs authentication/authorization handling, do not retry blindly |
| 429/503 | May retry with bounds, respecting Retry-After if valid |
| Timeout/connection reset | **Unclear** whether side effects occurred, especially for POST |
| 200 body with wrong schema | Upstream protocol error, do not silently use an empty DTO |

**JDK HttpClient does not automatically throw an exception for 404/500 statuses**; you must read statusCode yourself. With **RestClient.retrieve**, 4xx/5xx normally become **RestClientResponseException** by default; with **WebClient.retrieve**, they become **WebClientResponseException** or an error signal. Do not catch a broad exception and return a default success.

WebClient example converting 404 and 429 into domain errors:

~~~java
Mono<ProductView> product = web.get()
    .uri("/api/v1/products/{id}", id)
    .retrieve()
    .onStatus(s -> s.value() == 404,
        resp -> Mono.error(new ProductNotFoundException(id)))
    .onStatus(s -> s.value() == 429,
        resp -> Mono.error(new RateLimitedException(
            resp.headers().asHttpHeaders()
                .getFirst(HttpHeaders.RETRY_AFTER))))
    .bodyToMono(ProductView.class);
~~~

If downstream returns **application/problem+json**, map by **type/code** instead of matching **detail/title** strings. You can decode ProblemDetail inside **onStatus**, but must cap the body size and provide a fallback if upstream sends HTML/malformed JSON. Do not log raw error bodies when they may contain PII.

In particular, **HTTP 5xx after a POST does not prove the DB did not commit**. The server may have committed and then lost the connection while returning the response. This must be paired with idempotency/reconciliation mechanisms.

## 10. Retry and idempotency: client-independent rules

A retry policy must specify **conditions**, **maximum attempts**, **backoff + jitter**, **overall deadline**, and **idempotency**.

- **GET/HEAD** have safe semantics; retry transient failures when budget and load limits allow.
- **PUT/DELETE** are idempotent by HTTP, but implementation/downstream side effects still need checking; a repeated response need not match the first.
- **POST** is not idempotent by default; automatic retries require an **Idempotency-Key** contract or business reference.
- **400/401/403/409/422** must not be retried blindly. **429/503** may be retried with Retry-After and bounds.
- **Retry-After** can be **seconds** or an **HTTP-date**; parse it properly and do not exceed the deadline.
- Do not retry infinitely across multiple layers: overlapping SDK + gateway + service retries can amplify load.

Payment example:

~~~http
POST /api/v1/payment-intents HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: order-501-charge-v1

{"orderId":"ord-501","amountMinor":180000,"currency":"VND"}
~~~

On timeout, retry with the **same key and same payload** within the server's published window. **Do not generate a new key on each retry**, which can create multiple transactions. If the key TTL has expired, use the business reference or query status to reconcile.

An algorithm:

~~~text
deadline = now + 8s
attempts <= 3
success 200/201/202 -> handle according to exact status
429/503 -> backoff with jitter, consider Retry-After
network timeout -> retry only if request is safe/idempotent
400/401/403/409 -> stop and classify
before each retry -> check deadline and cancellation
~~~

With WebClient, **retryWhen** must filter retryable error types rather than catching every Throwable. With JDK/RestClient, place the retry policy in a separate testable layer. For payments, when the outcome is unclear, prefer querying operation/payment status before performing another action with side effects.

## 11. Security: the client is a data and credential boundary

Key risks:

1. **SSRF and dynamic URLs:** base URLs must come from trusted config/allowlist. If dynamic endpoints are unavoidable, validate HTTPS scheme, host, port, DNS rebinding, redirects, and private/loopback/link-local/metadata IPs; enforce an egress policy.
2. **Redirects leaking tokens:** do not automatically forward Authorization to another origin. The JDK example uses Redirect.NEVER; Spring transports must have a corresponding redirect policy.
3. **Bearer tokens:** never hard-code, log, or put in query strings. Tokens must match the audience/scope/tenant; never use tenant T1's token for T2.
4. **Connections/TLS:** verify certificates/hostnames, configure trust stores and mTLS if applicable; never disable TLS verification to "fix errors".
5. **Forged/malicious responses:** set limits on body size, JSON nesting, time, connections, and redirects. Never use upstream data directly to construct URLs/callbacks/file paths.
6. **Tenant isolation:** client beans can be shared, but Authorization and correlation context must be **per-request**; never store tokens in mutable singleton fields.
7. **Logs/observability:** log only endpoint templates, status, latency, and safe requestIds; redact Authorization, cookies, and sensitive payloads.

If Spring uses OAuth2 client credentials, service-to-service tokens and user tokens **are not implicitly interchangeable**. Do not forward a user token to a downstream with a different audience. Interceptors/ExchangeFilterFunctions must be safe under concurrent requests and never leak tokens through retries or tracing.

## 12. Deciding based on the running architecture

| Context | Suitable starting point | Why |
| --- | --- | --- |
| Spring MVC reading JSON and processing immediately | **RestClient** | Clear synchronous flow, Spring Jackson/HTTP integration |
| Java CLI/SDK without Spring | **JDK HttpClient** | Minimal dependencies, supports sync and CompletableFuture |
| Spring WebFlux calling 3 APIs in parallel | **WebClient** | Mono/Flux and non-blocking I/O |
| Receiving long SSE/NDJSON | **WebClient** or JDK stream | Incremental processing without buffering full body |
| Spring MVC on Java 21 virtual threads | **RestClient/HttpClient** | Blocking stays easy to understand and scales I/O-waiting threads |
| Payment POST with retry | **Any choice** | The core is idempotency, timeouts, and retry contract |

**Virtual threads (Java 21)** make it easier for blocking code to manage many I/O-waiting threads, but they do not increase connection limits, downstream throughput, or replace rate limits. Do not rewrite an entire MVC application to reactive just because WebClient has Mono. A WebFlux handler calling JDBC or blocking libraries directly on the event loop can still stall the system.

## 13. Testing the client: don't just mock service methods

HTTP client tests must prove **URI, method, headers, JSON schema, status, timeout, and retry**. Service unit tests using a mocked client cannot catch real bugs when serializing requests or reading responses.

### 13.1. RestClient with MockRestServiceServer

Spring Test can bind **MockRestServiceServer** to **RestClient.Builder** without making real network calls. Example:

~~~java
@Test
void restClientSendsExpectedRequestAndReadsJson() {
    RestClient.Builder builder = RestClient.builder()
        .baseUrl("https://catalog.example.internal");

    MockRestServiceServer server =
        MockRestServiceServer.bindTo(builder).build();

    RestClient rest = builder.build();

    server.expect(requestTo(
            "https://catalog.example.internal/api/v1/products/prod-42"))
        .andExpect(method(HttpMethod.GET))
        .andExpect(header(HttpHeaders.ACCEPT,
            MediaType.APPLICATION_JSON_VALUE))
        .andRespond(withSuccess("""
            {"id":"prod-42","name":"Java API Handbook",
             "priceVnd":180000}
            """, MediaType.APPLICATION_JSON));

    ProductView product = rest.get()
        .uri("/api/v1/products/{id}", "prod-42")
        .accept(MediaType.APPLICATION_JSON)
        .retrieve()
        .body(ProductView.class);

    assertThat(product.id()).isEqualTo("prod-42");
    assertThat(product.priceVnd()).isEqualTo(180000);
    server.verify();
}
~~~

The example requires importing JUnit, AssertJ, and Spring Test MockRestServiceServer, along with request matchers/response creators. **Do not put real bearer tokens in assertions/logs**; use fake tokens in tests or verify header presence without exposing secrets.

A separate test must return **404 application/problem+json** and verify **onStatus** produces ProductNotFoundException; another test returns 503 and checks that the retry policy (if configured) executes the **exact number of times**, rather than just swallowing exceptions.

### 13.2. HttpClient and WebClient with a local mock HTTP server

For **JDK HttpClient** or **WebClient**, use a mock HTTP server like **OkHttp MockWebServer**, WireMock, or an internal test server. Choose a dynamic port, return controlled statuses/headers/bodies, and inspect the actual sent request.

Illustrative example with MockWebServer:

~~~java
@Test
void jdkClientHandlesNotFound() throws Exception {
    try (MockWebServer server = new MockWebServer()) {
        server.start();
        server.enqueue(new MockResponse()
            .setResponseCode(404)
            .addHeader("Content-Type", "application/problem+json")
            .setBody("""
                {"type":"about:blank","title":"Not found",
                 "status":404}
                """));

        JdkCatalogClient client = new JdkCatalogClient(
            URI.create(server.url("/").toString()), objectMapper);

        assertThrows(ProductNotFoundException.class,
            () -> client.find("prod-missing", "test-token"));

        RecordedRequest sent = server.takeRequest(
            1, TimeUnit.SECONDS);
        assertNotNull(sent);
        assertEquals("GET",
            sent.getMethod());
        assertEquals("/api/v1/products/prod-missing",
            sent.getPath());
    }
}
~~~

The mock server dependency is test-only; use loopback URIs **only in tests**, never allow arbitrary URLs in production. For WebClient, test with **StepVerifier**:

~~~java
StepVerifier.create(
    reactiveCatalogClient.find("prod-42", "test-token"))
    .assertNext(p -> assertEquals("prod-42", p.id()))
    .verifyComplete();
~~~

Before the test, configure the mock server to return matching JSON. **StepVerifier** must subscribe to the Mono/Flux, because without subscribing no HTTP request may be sent. For SSE, have the mock server emit multiple **id/event/data** frames and disconnect mid-stream to test reconnect/cursor or fallback.

### 13.3. Common testing matrix

| Scenario | Evidence |
| --- | --- |
| 200 JSON / 404 Problem Details | Reads expected DTO or error, verifies Content-Type |
| 204/304 | Does not read a fake body |
| Timeout / reset | Classifies error, does not use default DTO |
| 429/503 + Retry-After | Bounded backoff and attempts/deadline |
| POST retry | Preserves Idempotency-Key and payload |
| Tokens T1/T2, foreign host redirect | No credential leak across tenants/origins |
| Oversized body, interrupted stream | Memory limit, cancellation, and reconnect |
| Many concurrent requests | Concurrency, connection, and thread limits |
| Metrics/logs | No tokens or PII emitted |

When measuring performance, compare **p95/p99 latency, socket count, threads, memory, queue wait, and throughput** under the same workload; do not draw conclusions from microbenchmarks measuring only HTTP call syntax.

## 14. Exercise: choosing clients for three integrations

You are building a Java ordering system:

- **Catalog:** Spring MVC reading Catalog GET, expecting low latency.
- **Payment:** POST creating a payment intent; may lose response **after commit**, needs duplicate prevention.
- **Delivery:** dashboard tracking SSE, may lose connection.

Requirements:

1. Choose **HttpClient/RestClient/WebClient** for each item based on stack, blocking, concurrency, streaming, and operational cost.
2. Write HTTP transcripts for Catalog GET 200/404 and Payment POST using **Idempotency-Key**.
3. Implement one client with URI template, per-request bearer token, DTO, timeout, and 404/429/503 handling.
4. Design **retry with deadline, backoff+jitter**, preserving key/payload; state how to reconcile on payment timeout.
5. Process SSE using Flux and **Last-Event-ID + GET fallback**, without unbounded collectList.
6. Write at least **8 HTTP tests**: success, error status, timeout, retry, tenant, redirect, interrupted stream, and load limit.

**Deliverables:** decision table, Java/Spring code, HTTP contract, timeout/retry/security policy, test results, and performance notes.

## 15. Pre-production checklist

- Client fits the **existing thread model**, never blocking the event loop.
- Has **connect, read/response timeout**, and overall deadline; sets connection/concurrency limits.
- Base URL and path **are validated/encoded**, never accepting arbitrary endpoints from clients.
- TLS, OAuth2/Bearer, audience/scope, tenant, and redirect policies have been verified.
- Relies on **status + Content-Type + schema**, never parsing errors into success DTOs.
- **404/409/429/503/timeout** have explicit mappings and retry rules.
- **POST retry** only with idempotency/business reference and reconciliation mechanism.
- **SSE/large files** do not accumulate unboundedly, with cancellation/fallback.
- Mock HTTP tests, HTTP integration tests, and security tests are in place.
- Metrics exist per endpoint, status, and latency; logs contain no secrets.

**Conclusion:** **Java HttpClient** fits where a standard JDK HTTP client independent of Spring is needed; **RestClient** is the pragmatic choice for most synchronous Spring MVC apps; **WebClient** pays off when the system is already reactive or needs multi-I/O pipelines and streaming. Still, any client must obey the **HTTP contract, timeouts, security, idempotency, and resource limits**. The right tool is the one that keeps the system correct, testable, and operable under real load.
