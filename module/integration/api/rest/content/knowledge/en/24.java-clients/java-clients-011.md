# Connect Timeout, Response Timeout, and Connection Pools

## 1. Problem: a slow HTTP client can stall the entire API

In module **INTEGRATION_API_REST**, Java clients call REST APIs using published URIs, HTTP methods, statuses, and data contracts. Beyond request/response design, clients need **time budgets**, **connection pools**, and network error handling so threads/sockets are not held indefinitely when an upstream degrades.

Scenario: **Order API**, built with Spring Boot, calls **Inventory API** to check and reserve stock. If Inventory slows down:

- **Connect timeout** prevents waiting forever when a new connection cannot be established.
- **Response timeout** bounds how long to wait for a response per transport semantics.
- **Pool acquisition timeout** stops requests from waiting indefinitely when every pooled connection is busy.
- **Read/socket timeout** bounds periods of inactivity while reading a response.
- **Overall deadline** bounds the total time of one logical operation, including retries.

Without these bounds, Order API's thread pool can exhaust before Inventory fails completely. Conversely, timeouts set too short trigger false failures, retry storms, and wasted connections.

After this lesson, you will be able to distinguish each timeout kind, configure **Java 17+ HttpClient**, **Apache HttpClient 5**, **Spring RestClient**, and **Spring WebClient/Reactor Netty**, manage connection lifecycles, observe pools, test faults, and design safe retries.

## 2. What stages does an HTTP request go through?

~~~mermaid
sequenceDiagram
    participant C as Order API
    participant P as Connection Pool
    participant N as TCP/TLS
    participant U as Inventory API
    C->>P: Acquire connection
    Note over C,P: Pool acquisition timeout
    P->>N: Connect if needed
    Note over P,N: Connect timeout
    N->>U: Send HTTP request
    U-->>N: Response headers/body
    Note over N,U: Response and read timeout
    N-->>C: Status + body
    C->>P: Consume/close response
    Note over C,U: Overall deadline
~~~

| Bound | Starts/ends on | Why is it needed? |
| --- | --- | --- |
| **Connection acquisition** | Waiting for a connection or slot from the pool | Avoid unbounded queuing when the pool saturates |
| **Connect timeout** | Establishing a new connection | Target refuses or drops connection attempts |
| **Response timeout** | Receiving a response per library definition | Upstream accepts the request but processes/responds slowly |
| **Socket/read timeout** | Waiting for data on an established connection | Body streams partway then stalls |
| **Total/deadline** | Entire logical call including queue, network, body, retries | Stay within the parent request's latency budget |

**Timeout names are not standardized identically across Java clients.** Response timeout may apply to waiting for response start or inactivity between reads; **never assume it acts as a hard deadline for the entire body**. Connect timeout usually affects only **new connections**, and does not reliably cover **DNS, TLS handshakes, proxy CONNECT, redirects, and retries**.

### 2.1. A timeout is not an HTTP status

If Inventory fails to return an HTTP response, the Java client usually receives an **exception**, not a 504 status from Inventory. **504 Gateway Timeout** is a status a **gateway/proxy** may return after waiting too long on an upstream; **408 Request Timeout** is a status a server may return while waiting for a request. When Order API serves callers, map network errors to statuses and **Problem Details** per your gateway role and API contract—never equate a connect timeout with HTTP 408.

### 2.2. Connection reuse changes the picture

HTTP/1.1 typically dedicates one connection per active request; **HTTP/2** can multiplex multiple streams over one connection when both ends support it. Pool size **does not automatically equal concurrent requests** across every transport. On a reused connection, no new TCP connect occurs, so connect timeout will not guard against an upstream stalling a response.

## 3. Time budgets, pool sizing, and picking values

Suppose Order API aims to complete its synchronous path within **1.5 seconds**. These illustrative values are for testing, **not production presets**:

| Component | Trial value |
| --- | ---: |
| Wait for connection from pool | **150 ms** |
| New connect | **300 ms** |
| Client response/read | **700 ms** |
| Overall Inventory call | **1,000 ms** |
| Retry reservation POST lacking idempotency guarantee | **0 times** |
| Apache HTTP/1.1 pool | **40 connections total, 20/route** |

Do not simply sum numbers and conclude an operation stays within budget: timeouts can overlap, read timeouts may reset per chunk, and backoff/retries extend total time. Propagate an **overall deadline** into orchestration and child requests that still have remaining budget.

By Little's Law approximately, **concurrency = throughput × average latency**. At 100 calls/s and 200 ms average latency, average concurrency is ~20; if upstream slows to 1 second, ~100 concurrent calls are needed. Too few pool slots cause queuing; opening the pool unboundedly can crush upstream. Combine pools with **bulkheads, queue caps, rate limits, and backpressure**.

### 3.1. Timeout does not cancel server-side work

If a POST reached Inventory and committed yet the response dropped, a client timeout does not prove the action never happened. Retrying a POST requires a real **idempotency contract** upstream—such as an **Idempotency-Key** scoped by tenant/operation/fingerprint/TTL. Retry only when semantically safe after assessing method, connection state, outcome ambiguity, and deadline.

## 4. Java 17+: java.net.http.HttpClient

Java provides **HttpClient** with connect timeout on the client and request timeout on `HttpRequest`:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class InventoryJdkClient {
    private final HttpClient http = HttpClient.newBuilder()
        .connectTimeout(Duration.ofMillis(300))
        .followRedirects(HttpClient.Redirect.NEVER)
        .version(HttpClient.Version.HTTP_2)
        .build();

    public String getStock(String sku) throws Exception {
        // Production: validate/encode sku as a path segment.
        URI uri = URI.create(
            "https://inventory.example.test/api/v1/stocks/" + sku);

        HttpRequest request = HttpRequest.newBuilder(uri)
            .GET()
            .header("Accept", "application/json")
            .timeout(Duration.ofMillis(900))
            .build();

        HttpResponse<String> response = http.send(
            request, HttpResponse.BodyHandlers.ofString());

        if (response.statusCode() != 200) {
            throw new InventoryHttpException(response.statusCode());
        }
        return response.body();
    }
}
~~~

**InventoryHttpException** is an application-specific exception, not a JDK class. Real implementations must parse/validate JSON, check content-type, bound response size, and handle `InterruptedException` properly.

- **connectTimeout** applies to **establishing a new connection**; it does not bound reads on reused connections.
- **HttpRequest.timeout** defines the JDK request timeout. Exceeding it can throw **HttpTimeoutException**; during connection setup it can throw **HttpConnectTimeoutException**. These are client exceptions, not upstream statuses.
- JDK HttpClient reuses/pools connections internally, yet **does not directly expose max-per-route/pool-acquire timeout on its standard builder** like Apache HttpClient.
- **HTTP_2 is a preference**, not a guarantee of server negotiation; inspect **response.version()**.
- **BodyHandlers.ofString** materializes responses into memory; never use it for unbounded bodies or large files without caps. With streaming subscribers, close/cancel and release resources.
- Reuse `HttpClient` rather than instantiating per request, as recreating it breaks connection reuse and raises TLS cost.

### 4.1. Asynchronous timeout and cancellation

~~~java
CompletableFuture<HttpResponse<String>> future =
    http.sendAsync(request, HttpResponse.BodyHandlers.ofString());

future.orTimeout(1, TimeUnit.SECONDS)
    .whenComplete((result, failure) -> {
        if (failure != null) {
            // Classify timeout/transport/cancellation.
            return;
        }
        // Inspect status, headers, body.
    });
~~~

**orTimeout** fails the future on expiration; it does not prove upstream canceled processing, rolled back transactions, or immediately closed sockets. Test cancellation and timeout behavior for your chosen `BodyHandler`; never retry a POST merely because the future failed.

## 5. Apache HttpClient 5: pool, acquire, and response timeout

For synchronous workloads requiring **pool size, per-route caps, pool wait, and eviction**, use **Apache HttpClient 5 Classic**. Imports belong to **org.apache.hc.client5**/**org.apache.hc.core5**; never mix HttpClient 4 APIs.

| Setting | Apache HttpClient 5 mechanism |
| --- | --- |
| Max connections total/per route | PoolingHttpClientConnectionManagerBuilder |
| Wait timeout for connection from pool | RequestConfig.setConnectionRequestTimeout |
| TCP connect timeout | ConnectionConfig.setConnectTimeout |
| Response timeout | RequestConfig.setResponseTimeout |
| Socket read/inactivity | ConnectionConfig.setSocketTimeout where supported |
| TTL and idle cleanup | ConnectionConfig.setTimeToLive, HttpClientBuilder eviction |

~~~java
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.util.TimeValue;
import org.apache.hc.core5.util.Timeout;

public final class InventoryApacheFactory {
    public static CloseableHttpClient create() {
        ConnectionConfig conn = ConnectionConfig.custom()
            .setConnectTimeout(Timeout.ofMilliseconds(300))
            .setSocketTimeout(Timeout.ofMilliseconds(700))
            .setTimeToLive(TimeValue.ofMinutes(5))
            .build();

        PoolingHttpClientConnectionManager pool =
            PoolingHttpClientConnectionManagerBuilder.create()
                .setMaxConnTotal(40)
                .setMaxConnPerRoute(20)
                .setDefaultConnectionConfig(conn)
                .build();

        RequestConfig request = RequestConfig.custom()
            .setConnectionRequestTimeout(Timeout.ofMilliseconds(150))
            .setResponseTimeout(Timeout.ofMilliseconds(700))
            .build();

        return HttpClients.custom()
            .setConnectionManager(pool)
            .setDefaultRequestConfig(request)
            .evictExpiredConnections()
            .evictIdleConnections(TimeValue.ofSeconds(30))
            .build();
    }
}
~~~

**Builders depend on the library version branch**; compile and test against one consistent Apache 5 version. Apache Classic's response timeout does not replace a full logical-operation deadline. When using async/HTTP2, pool/stream semantics differ and must be tested separately.

**Create the HttpClient and pool once** per application lifecycle and close on shutdown. Eviction may use background threads; instantiating per request wastes sockets/TLS and makes resource limits unenforceable.

### 5.1. Close responses, don't leak the pool

Assume **http** is a singleton:

~~~java
HttpGet get = new HttpGet(
    "https://inventory.example.test/api/v1/stocks/SKU-001");

try (CloseableHttpResponse response = http.execute(get)) {
    if (response.getCode() != 200) {
        throw new InventoryHttpException(response.getCode());
    }
    HttpEntity entity = response.getEntity();
    String json = EntityUtils.toString(entity);
    // Check body size and parse into proper DTO in real implementation.
}
~~~

**Never close the singleton http client after each call**; close each response only, and shut down the client at lifecycle end. **EntityUtils.toString** can load huge bodies onto the heap; avoid it unless payload size is capped. Closing a partially read response may discard rather than reuse the socket; however, forgetting to close the response is far worse because **leased** climbs and **pending** piles up.

## 6. Spring RestClient and RestTemplate: configuring the request factory

**RestClient** (Spring Framework 6.1+) is a fluent synchronous client; **RestTemplate** exists in legacy codebases. Their timeouts and pooling usually come from **ClientHttpRequestFactory**, so changing transports changes semantics.

Integrating the Apache HttpClient configured in section 5 into Spring:

~~~java
@Configuration
public class InventoryClientConfig {
    @Bean(destroyMethod = "close")
    CloseableHttpClient inventoryApacheClient() {
        return InventoryApacheFactory.create();
    }

    @Bean
    RestClient inventoryRestClient(CloseableHttpClient inventoryApacheClient) {
        var requestFactory =
            new HttpComponentsClientHttpRequestFactory(
                inventoryApacheClient);
        return RestClient.builder()
            .baseUrl("https://inventory.example.test")
            .requestFactory(requestFactory)
            .build();
    }
}
~~~

~~~java
public InventoryStockDto findStock(String sku) {
    return inventoryRestClient.get()
        .uri("/api/v1/stocks/{sku}", sku)
        .accept(MediaType.APPLICATION_JSON)
        .retrieve()
        .body(InventoryStockDto.class);
}
~~~

**InventoryStockDto** is an application DTO. URI templates encode path variables, yet you must still validate SKUs and check destinations. **retrieve()** handles 4xx/5xx via errors; explicitly handle **404, 409, 429, 503** and timeouts rather than catching Exception and returning stock=0.

With **RestTemplate**, use **new RestTemplate(requestFactory)** as a singleton similarly. Other transports like JDK HttpClient or Simple request factory have different pool/timeout constraints and require re-testing after swapping. Never create RestClient/RestTemplate/pools inside per-request handlers.

## 7. Spring WebClient and Reactor Netty

With **WebClient** backed by **Reactor Netty**, pooling is governed by **ConnectionProvider**, not Apache HttpClient configuration.

~~~java
import io.netty.channel.ChannelOption;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;

@Configuration
public class InventoryReactiveConfig {
    @Bean(destroyMethod = "dispose")
    ConnectionProvider inventoryConnections() {
        return ConnectionProvider.builder("inventory")
            .maxConnections(40)
            .pendingAcquireTimeout(Duration.ofMillis(150))
            .maxIdleTime(Duration.ofSeconds(30))
            .build();
    }

    @Bean
    WebClient inventoryWebClient(ConnectionProvider provider) {
        HttpClient netty = HttpClient.create(provider)
            .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 300)
            .responseTimeout(Duration.ofMillis(700));

        return WebClient.builder()
            .baseUrl("https://inventory.example.test")
            .clientConnector(new ReactorClientHttpConnector(netty))
            .build();
    }
}
~~~

- **maxConnections** sets the pool limit; for HTTP/2 also account for **concurrent streams**.
- **pendingAcquireTimeout** bounds waiting when pool slots are exhausted.
- **CONNECT_TIMEOUT_MILLIS** is Netty's connect timeout.
- **responseTimeout** covers network response/read; **it is not a total deadline** including backoff and retries.
- **maxIdleTime** prevents reusing connections idle for too long; verify eviction support/configuration for your version.
- **Mono.timeout** sets a deadline for the reactive sequence.

~~~java
Mono<InventoryStockDto> getStock(String sku) {
    return inventoryWebClient.get()
        .uri("/api/v1/stocks/{sku}", sku)
        .retrieve()
        .bodyToMono(InventoryStockDto.class)
        .retryWhen(Retry.backoff(1, Duration.ofMillis(100))
            .filter(this::isSafeTransientFailure))
        .timeout(Duration.ofSeconds(1));
}
~~~

**isSafeTransientFailure** is application-defined logic: never retry 401/403/404 or POSTs solely on timeout. Placing **timeout after retry** covers the sequence's backoff duration under the deadline. On timeout/cancellation, **never assume upstream rolled back**. Configure codec/body-size limits to avoid holding huge JSON in memory.

Never call **block()** inside a Reactor event loop. In Spring MVC servlets, WebClient can be integrated, but blocking boundaries and thread budgets must be explicit. Dispose pools and event-loop resources at shutdown according to ownership; never create new WebClients/providers per request.

## 8. Pool sizing, keep-alive, and lifecycle management

| Parameter | Purpose |
| --- | --- |
| Max total, max per route | Avoid opening unbounded sockets or letting one upstream starve the pool |
| Pending acquire timeout/queue | Fail fast on saturation instead of queuing forever |
| Idle timeout, TTL, eviction | Avoid reusing dead sockets from NAT/proxy/LB/pod restarts |
| Connection validation | Detect stale/closed connections within client capabilities |
| Bulkhead per dependency | Bound operations, including HTTP/2 streams |
| Close response | Return connection to pool or free socket |

**A huge pool will not rescue an overloaded upstream.** For example, if latency rises from 200 ms to 1 second at 100 requests/s, average concurrency jumps from ~20 to 100. Blindly enlarging the pool can collapse Inventory faster. Enforce concurrency limits, backpressure, quotas, and measure p95.

HTTP/1.1 usually handles one active request per connection; **HTTP/2 multiplexes** streams and enforces flow control. TCP connection counts therefore do not always equal concurrency. **HTTP keep-alive** cuts TCP/TLS handshake cost, yet servers may close idle connections before clients do; handle stale sockets and bounded reuse.

**Avoid two lifecycle bugs:** creating a client/pool per request; or keeping a singleton without **closing response bodies**. With leaked responses, pools stick at **leased=max**, **idle=0**, and **pending growing** even when upstream is healthy. For streams, ensure release/cancellation when callers stop consuming data.

## 9. Retries, timeouts, and idempotency

Retries must consider **whether the failure is transient**, **whether the method is safe to repeat**, and **how much deadline remains**.

| Operation type | Retry guidance |
| --- | --- |
| **GET/HEAD** | May retry a few times within time and quota limits |
| **PUT/DELETE** | HTTP-idempotent, yet check If-Match/concurrent edits and outcomes |
| **PATCH** | Depends on semantics and preconditions |
| **POST creating orders/reservations** | Not by default; requires server Idempotency-Key/operation ID |

Never retry infinitely on **429/503**. Read **Retry-After** where applicable, use backoff with jitter, cap attempts, and skip retries if the overall deadline is nearly exhausted. If SDK, gateway, and app all retry, one request multiplies across layers, triggering a **retry storm**. Use a **circuit breaker** when upstream suffers prolonged failures and a **bulkhead** to cap load; these complement rather than replace timeouts.

### 9.1. POST timeout after commit: uncertain outcome

~~~http
POST /api/v1/reservations HTTP/1.1
Authorization: Bearer <token>
Idempotency-Key: order-555-reservation
Content-Type: application/json

{"orderId":"555","sku":"SKU-001","quantity":2}
~~~

Inventory may commit the reservation while the response drops before reaching the client. Resending with a new key can reserve stock **twice**. Upstream must deduplicate by **tenant, operation, key, payload fingerprint, TTL** and store the outcome; the client reuses the same key or queries the business operation ID. **A timeout does not prove the transaction rolled back.**

## 10. Security and reporting dependency failures

| Risk | Defense |
| --- | --- |
| **SSRF** from arbitrary URLs | Fixed base URL, scheme/host/IP allowlists; address DNS rebinding and proxy egress |
| Redirects carrying Authorization to foreign hosts | Disable auto-redirects or inspect destinations |
| Disabled TLS verification | Never use trust-all or disable hostname verification |
| Logs leaking credentials/PII | Redact bearer tokens, cookies, signed URLs, bodies |
| Oversized JSON responses | Cap bytes, codec memory, depth, collection sizes |
| Tenant A token misused for tenant B | Per-request auth headers, never mutable shared state |
| Treating pool as authorization | Server must still verify authn/authz/tenant per request |

Client URIs should use a **fixed base origin** with validated/encoded parameters, never accepting raw full URLs to call directly. **Connect timeout does not prevent SSRF.** CORS likewise does not protect server-side Java clients.

When Order API acts as a gateway for Inventory, **504 Gateway Timeout** can fit upstream timeout; **503 Service Unavailable** can fit local pool/admission saturation; **502 Bad Gateway** fits malformed upstream responses. Never return 504 for every application error: public statuses must reflect role and contract.

~~~http
HTTP/1.1 504 Gateway Timeout
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type":"https://api.example.test/problems/dependency-timeout",
  "title":"Inventory timeout",
  "status":504,
  "code":"INVENTORY_TIMEOUT",
  "detail":"Chưa xác nhận được tồn kho trong thời gian cho phép."
}
~~~

Never expose internal IPs, hostnames, raw requests with secrets, tokens, or stack traces via Problem Details. Include a safe trace ID for investigation.

## 11. Observing connections and timeouts

Measuring only total latency makes it hard to tell whether requests stalled in the **pool** or waiting on **upstream**. Collect metrics per dependency and route template:

| Metric | Interpretation |
| --- | --- |
| **Leased/active, idle/available** | Busy vs. reusable connections |
| **Pending acquire, pool wait time** | Requests waiting for slots; detects pool saturation |
| **Connect timeout count** | Failed to establish new connections in time |
| **Response/read timeout count** | Slow upstream or stalled body |
| **Latency p50/p95/p99** | Actual latency experienced by callers |
| **Retry attempts/successes** | Whether retries help or create a retry storm |
| **HTTP statuses / transport errors** | Server errors distinct from network exceptions |
| **Socket, thread, heap usage** | Leaks and resource pressure |

**Leased=max, idle=0, high pending** commonly indicates response leaks, undersized pools, or long-running requests. **High connect timeouts with an idle pool** calls for inspecting network/DNS/TLS/proxies before growing the pool. With HTTP/2, add a **concurrent streams** metric.

Log method, route template, dependency, attempt, status/error class, duration, and correlation ID. Never use raw URLs containing secrets, tokens, or userIds as metric labels.

## 12. OpenAPI does not automatically set Java client timeouts

OpenAPI specifies the HTTP contract, **lacking a universal standard property** that synchronizes connect/response/pool timeouts across all Java SDKs. Example Order API declaring errors when depending on Inventory:

~~~yaml
openapi: 3.1.0
info:
  title: Order API
  version: 1.0.0
paths:
  /api/v1/orders/{id}/availability:
    get:
      operationId: checkAvailability
      security: [{ bearerAuth: [] }]
      parameters:
        - in: path
          name: id
          required: true
          schema: { type: string, format: uuid }
      responses:
        '200':
          description: Availability information
          content:
            application/json:
              schema:
                type: object
                required: [available]
                properties:
                  available: { type: boolean }
        '401': { description: Authentication required }
        '403': { description: Forbidden }
        '503': { description: Dependency overloaded }
        '504':
          description: Gateway timed out waiting for upstream
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
components:
  securitySchemes:
    bearerAuth: { type: http, scheme: bearer }
  schemas:
    Problem:
      type: object
      required: [type, title, status]
      properties:
        type: { type: string }
        title: { type: string }
        status: { type: integer }
        code: { type: string }
~~~

Timeout/pool/retry settings belong to the SDK and deployment and require separate testing. When POST supports `Idempotency-Key`, document scope, repeat-response semantics, and TTL in the contract.

## 13. Testing network failures and connection pools

Unit tests mocking a service to throw `TimeoutException` only test the error mapper—**they do not prove the HTTP client actually bounds time**. Use **MockWebServer/WireMock** to delay headers/bodies, emit 429/503, and stall streams; use fault proxies to test TCP connect stalls.

### 13.1. Testing request timeout on delayed headers

~~~java
@Test
void lateHeadersTriggerTimeout() throws Exception {
    MockWebServer server = new MockWebServer();
    server.enqueue(new MockResponse()
        .setHeadersDelay(1, TimeUnit.SECONDS)
        .setBody("{\"available\":true}"));
    server.start();

    try {
        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofMillis(300))
            .build();
        HttpRequest request = HttpRequest.newBuilder(
                URI.create(server.url("/stock").toString()))
            .timeout(Duration.ofMillis(150))
            .GET()
            .build();

        assertThrows(HttpTimeoutException.class,
            () -> client.send(request,
                HttpResponse.BodyHandlers.ofString()));
    } finally {
        server.shutdown();
    }
}
~~~

Requires JUnit, MockWebServer dependency, and appropriate imports. The local server **accepted the connection yet delayed headers**; this tests request/response timeout, **not connect timeout**. To test connect timeout, use controlled network fault injection rather than random public IPs that make CI flaky.

### 13.2. Pool exhaustion and recovery

Apache HttpClient 5: set **maxConnPerRoute=1**, **connectionRequestTimeout=100 ms**. Request A holds its response stream open; B arrives for the same route before A closes → **acquire timeout**. Close/cancel A; C must succeed, and **leased/pending drop**. Use latches/barriers instead of arbitrary sleeps. For HTTP/2, test against actual concurrent streams.

| Test | Expectation |
| --- | --- |
| Fast 200 | Valid DTO, client reused |
| Connect stall | Proper connect timeout exception |
| Delayed headers | Response/request timeout |
| Body stalls mid-stream | Read/deadline enforced |
| Exhausted pool | Acquisition timeout, no infinite wait |
| Close response after error | Pool recovers |
| GET 503/429 | Reasonable retry budget and Retry-After |
| POST commits, response lost | No duplicate reservation |
| Redirect to foreign host | Authorization never leaks |
| Bad TLS certificate | No trust-all bypass |
| Huge JSON body | Body/codec size cap enforced |
| 401/403/404 | No infinite retries |
| WebClient pending acquire | Timeout takes effect |
| HTTP/2 multiplexing | Stream counts accurate |
| Cancellation/shutdown | No socket/thread leaks |

Check **DB/business outcomes** after POST timeouts, not just Java exceptions. A client timeout does not guarantee the server skipped execution.

## 14. Diagnosing symptoms

| Symptom | Likely cause | Investigation |
| --- | --- | --- |
| Connect timeouts, pool idle | DNS/proxy/firewall/TLS/route | Network trace, fault tests |
| Pool acquire timeout | Undersized pool, response leak, long requests | Leased, idle, pending metrics |
| Response timeout | Slow Inventory, stalled body | Server latency, time-to-first-byte |
| Growing pool reduces throughput | Upstream overload | Bulkhead, lower concurrency |
| Errors appear after hours | Stale idle sockets, LB/NAT, leaks | TTL/eviction, response closing |
| Retries drive 503s higher | Multi-layer retries | Budgets, backoff, circuit breaker |
| Heap grows with responses | Materializing large bodies | Byte caps, streaming |
| Proxy 504 differs from client timeout | Hop time budgets misaligned | Trace proxy/app/upstream |

**Do not fix every timeout by raising the timeout.** Separate queue wait, connect, upstream processing, body download, and retries.

## 15. Practical exercise: Inventory client with a 1-second budget

**Context:** Order API calls **GET /api/v1/stocks/{sku}** and **POST /api/v1/reservations**. The Inventory call must obey a **1-second** deadline, bound concurrent load, and never create duplicate reservations.

**Tasks (100 points):**

1. **Design (20):** distinguish connect/acquire/response/read/deadline; size pools for HTTP/1.1 and HTTP/2.
2. **Spring/Java (30):** build a singleton RestClient + Apache 5 or WebClient + Reactor Netty with configured timeouts/pool/cleanup.
3. **Security (25):** fix the host, block SSRF and token-leaking redirects, cap bodies, enforce POST `Idempotency-Key`.
4. **Testing (25):** eight cases covering slow headers, stalled body, exhausted pool, close/recovery, 429/503, POST lost response, and TLS/redirects.

**Solution guide:** the overall deadline spans phase timeouts and retries; use bounded bulkheads/pools. GET retries at most once if transient and budget remains; POST never retries without an idempotency contract. Verify via MockWebServer/WireMock, fault proxies, and metrics proving pool recovery.

## 16. Checklist and references

- [ ] Distinguish **connect, acquire, response, read timeouts, and overall deadline**.
- [ ] Never equate Java timeouts automatically with HTTP 408/504.
- [ ] Reuse clients/pools, configure total/per-route, idle/TTL, and close responses.
- [ ] RestClient/RestTemplate uses an explicit, suitable request factory.
- [ ] WebClient/Reactor Netty configures `pendingAcquireTimeout` and lifecycle disposal.
- [ ] Retries obey method, deadline, idempotency, and bulkheads.
- [ ] Reject untrusted URLs, token-leaking redirects, and unbounded bodies.
- [ ] Collect leased/idle/pending metrics and test network failures/recovery.

**Key takeaway:** timeouts control **how long to wait**, pools control **how many calls share resources concurrently**, and retry/idempotency decide **whether repeating is safe**. All three must respect the parent request's time budget.

**Sources:** RFC 9110, RFC 9457; Java SE HttpClient API; Apache HttpComponents Client 5; Spring RestClient/WebClient; Reactor Netty Reference; OpenAPI 3.1; MockWebServer, WireMock, Toxiproxy.
