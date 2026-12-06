# Asynchronous WebClient, Call Cancellation, and Error Handling

A REST API needs to read prices and inventory from two services with different latencies. When many requests wait on the network, synchronous calls put pressure on thread pools. **Spring WebClient** provides reactive HTTP to compose non-blocking I/O, enforce deadlines, handle errors, and cancel subscriptions.

**Canceling a Mono does not guarantee the target server stopped**, and **a timeout does not prove the operation failed**. Especially when creating orders or refunds, idempotency and reconciliation are essential. This lesson belongs to the **Java Clients** chapter of **INTEGRATION_API_REST**, connecting HTTP, Java/Spring, security, and testing.

## 1. Learning objectives

After this lesson, you will be able to:

1. Use **WebClient**, **Mono**, and **Flux** to send asynchronous HTTP without calling **block()** inside reactive pipelines.
2. Distinguish **subscription**, **cancellation**, **timeout**, **error HTTP statuses**, and **connection errors**; understand the limits of canceling work across the network.
3. Design error mapping for **4xx/5xx**, Problem Details response bodies, **429 Retry-After**, decode errors, and downstream failures.
4. Configure **connect timeout, response timeout, total deadline, connection pool, and concurrency limits** per SLOs.
5. Retry selectively with backoff/jitter and protect **POST/PUT** via idempotency, preconditions, or status reconciliation.
6. Prevent token leaks, SSRF, and cross-tenant data mixing; propagate security and trace context through pipelines.
7. Test requests/responses, timeouts, cancellation, retries, and uncertain outcomes with **StepVerifier**, HTTP mock servers, and fault injection.

**WebClient handles HTTP; business logic decides retries, permissions, and commit outcomes.**

## 2. Asynchronous model: from Publisher to HTTP

**WebClient** creates reactive publishers: **Mono<T>** emits 0–1 items, **Flux<T>** emits multiple items. For a "cold" publisher, assembling the pipeline **does not yet send HTTP**; subscription triggers execution.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Spring API
    participant W as WebClient
    participant P as Remote pricing API
    C->>W: Build Mono<Price>
    Note over W: No I/O sent when merely building pipeline
    C->>W: HTTP framework subscribes
    W->>P: GET /v1/prices/{id}
    P-->>W: 200 + JSON
    W-->>C: onNext(Price), onComplete()
~~~

In **WebFlux**, controllers return Mono/Flux so the framework manages subscription and cancellation. **MVC** can also use WebClient via **CompletableFuture/DeferredResult/Mono** or an intentional blocking boundary. Never call **block()** on the event loop.

~~~java
// WebFlux: framework subscribes to Mono to produce the HTTP response.
@GetMapping("/v1/products/{id}/price")
public Mono<PriceView> price(@PathVariable String id) {
    return pricingClient.findPrice(id);
}
~~~

A cold publisher **subscribed twice** normally sends **two requests**. Do not call `subscribe()` inside a controller and return a response immediately; return the publisher or manage a durable job.

### 2.1. Async does not mean every step is non-blocking

| Component | Characteristic | Note |
|---|---|---|
| WebClient + Reactor Netty | Non-blocking HTTP send/receive | Connection pools and network timeouts still bound it |
| Reactor operator map | Synchronous execution on signal | Never run JDBC, Thread.sleep, or long CPU work |
| Synchronous RestTemplate/RestClient | Blocking for caller | Suits MVC, never place on event loop |
| JDBC/JPA, sync-only SDKs | Blocking | Use an appropriate scheduler or keep an imperative model |
| R2DBC, true reactive drivers | Non-blocking at driver level | Does not automatically guarantee optimal queries or transactions |

When calling a blocking API is unavoidable, use **Mono.fromCallable(...).subscribeOn(Schedulers.boundedElastic())** with load limits. That is a bridge; **it does not turn JDBC into non-blocking I/O**.

## 3. HTTP contract of a Java client

Example price-reading client:

~~~http
GET /v1/prices/p-17 HTTP/1.1
Host: pricing.internal.example
Accept: application/json
Authorization: Bearer <service-token>
X-Request-Id: req-31
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=15
ETag: "price-p17-v8"

{"productId":"p-17","amountMinor":3590000,"currency":"VND"}
~~~

Distinguish **200/204**, **401/403**, **404**, **409/412**, and **429/503** per contract; do not map every non-2xx into a single error and retry endlessly.

| Response/condition | Client classification | Typical action |
|---|---|---|
| 2xx + valid JSON | Success | Parse DTO, validate business data |
| 204 when contract allows | Bodyless success | Return Mono.empty or appropriate state |
| 400/422 | Bad request or unprocessable | Fix payload, do not auto-retry |
| 401/403 | Authentication/authorization | Verify credentials/permissions; no blind retry |
| 404 | Not found/unpublished | Convert to empty only if contract allows |
| 409/412 | Conflict/precondition | Re-read state, resolve conflict |
| 429 | Rate limited | Respect Retry-After and retry budget |
| 500/502/503/504 | Server/gateway/dependency error | Selective retry if operation is safe |
| TCP/TLS/DNS timeout or connection reset | Transport error, **no HTTP status** | Separate unsent/unreceived from uncertain commit |

**202 Accepted** only confirms acceptance; with a **Location to a job**, the client GETs status rather than resending POST with a new key.

## 4. Configuring WebClient with explicit timeouts and trusted sources

Example in **Spring Boot 3 / Java 17** using **Reactor Netty**. Values are illustrative assumptions and must be tuned to SLOs and measured against real downstream systems:

~~~java
import io.netty.channel.ChannelOption;
import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

@Configuration
class PricingClientConfig {
    @Bean(destroyMethod = "dispose")
    ConnectionProvider pricingPool() {
        return ConnectionProvider.builder("pricing-pool")
                .maxConnections(100)
                .pendingAcquireMaxCount(200)
                .pendingAcquireTimeout(Duration.ofSeconds(1))
                .build();
    }

    @Bean
    WebClient pricingWebClient(
            ConnectionProvider pricingPool, Environment env) {
        String baseUrl = env.getRequiredProperty("pricing.base-url");
        HttpClient http = HttpClient.create(pricingPool)
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 1000)
                .responseTimeout(Duration.ofSeconds(2));
        return WebClient.builder()
                .baseUrl(baseUrl)
                .clientConnector(new ReactorClientHttpConnector(http))
                .defaultHeader(HttpHeaders.ACCEPT,
                        MediaType.APPLICATION_JSON_VALUE)
                .build();
    }
}
~~~

**pricing.base-url** must be HTTPS/host from trusted configuration, never taken from query/body (**SSRF**). Monitor pool active/idle/pending counts. Connect, response, and pending-acquire timeouts protect distinct steps—**they do not replace a full workflow deadline**.

### 4.1. Service client creating and returning Mono

~~~java
import java.util.Objects;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Component;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

record PriceView(String productId, long amountMinor, String currency) {}

@Component
class PricingClient {
    private final WebClient webClient;

    PricingClient(@Qualifier("pricingWebClient") WebClient webClient) {
        this.webClient = webClient;
    }

    Mono<PriceView> findPrice(String productId) {
        Objects.requireNonNull(productId);
        return webClient.get()
                .uri(uri -> uri.path("/v1/prices/{id}").build(productId))
                .retrieve()
                .bodyToMono(PriceView.class);
    }
}
~~~

The sample assumes auth is configured separately. Production code must attach proper tokens, validate IDs, and **never put JWTs in URIs/logs**.

By default, **retrieve()** emits an error signal for **HTTP 4xx/5xx**, usually as **WebClientResponseException**. Transport failures without a response typically yield **WebClientRequestException** or an underlying connector error. **Never treat Mono.empty from a pricing API as "price is 0"** if the contract does not allow it.

## 5. Canceling calls: cancellation is a local signal

Reactive Streams allow a **Subscriber** to cancel a **Subscription**. In Reactor, when **Disposable.dispose()**, **take(n)**, client disconnection, or **timeout()** occurs, the cancel signal can propagate upstream to WebClient's publisher. Reactor Netty may stop reading, release the connection, or close the request depending on protocol state.

**There is no guarantee the target server stops processing.** Different timing leads to different consequences:

| When canceled | What may have happened | What the client knows for sure |
|---|---|---|
| Before subscription | Cold publisher not yet triggered | No call was made by that publisher |
| Waiting for connection | Pending acquisition may cancel | No HTTP status received |
| After sending GET | Remote may still be processing | No longer waiting; remote progress unknown |
| After sending POST | Remote may have committed | Cannot conclude POST failed |
| Remote responded, client not yet decoded | Response may be discarded | Server may have succeeded |
| Publisher already completed | Late cancel does not undo results | Cancellation causes no rollback |

### 5.1. Manual cancellation at an imperative boundary

~~~java
import reactor.core.Disposable;
import reactor.core.publisher.SignalType;

// Illustrative only for a task whose lifecycle is owned by imperative code.
Disposable running = pricingClient.findPrice("p-17")
        .doOnCancel(() -> metrics.incrementCancel())
        .doFinally(signal -> metrics.recordTermination(signal))
        .subscribe(
                price -> handlePrice(price),
                error -> handleError(error));

// Only the subscription owner decides when to cancel.
running.dispose();
~~~

The example assumes **metrics, handlePrice, handleError** have implementations. **Never call subscribe() manually in a WebFlux controller**: doing so detaches the task from the request lifecycle, drops error propagation, and risks "orphaned" side effects. Returning the Mono lets the framework manage subscription.

**doOnCancel** only observes cancellation; it does not confirm the server stopped. **doFinally** distinguishes complete/error/cancel; cancellation normally **does not emit onError** to the canceled subscriber.

### 5.2. timeout() differs from active cancellation

~~~java
import java.time.Duration;
import java.util.concurrent.TimeoutException;
import reactor.core.publisher.Mono;

Mono<PriceView> withDeadline = pricingClient.findPrice("p-17")
        .timeout(Duration.ofSeconds(3))
        .onErrorMap(TimeoutException.class,
                ex -> new PricingDeadlineExceededException(ex));

class PricingDeadlineExceededException extends RuntimeException {
    PricingDeadlineExceededException(Throwable cause) {
        super("pricing deadline exceeded", cause);
    }
}
~~~

**timeout** emits onError downstream and cancels upstream, yet the request may already have reached the server. Connect/Netty response timeouts may manifest as connector exceptions distinct from Reactor's **java.util.concurrent.TimeoutException**.

Deadlines must follow the **whole-request** budget; two sequential 2-second hops can exceed a 3-second budget. Never let retries extend indefinitely.

### 5.3. Streaming and canceling after enough items arrive

~~~java
import org.springframework.http.MediaType;
import org.springframework.http.codec.ServerSentEvent;
import org.springframework.core.ParameterizedTypeReference;
import reactor.core.publisher.Flux;

record StockEvent(String productId, long available) {}

Flux<ServerSentEvent<StockEvent>> firstTen =
        inventoryWebClient.get()
            .uri("/v1/stock-events")
            .accept(MediaType.TEXT_EVENT_STREAM)
            .retrieve()
            .bodyToFlux(new ParameterizedTypeReference<
                    ServerSentEvent<StockEvent>>() {})
            .take(10);
~~~

**take(10)** cancels upstream after 10 events; the SSE server may emit more before noticing. Bound buffers/slow consumers; support **Last-Event-ID** if required by contract.

## 6. Distinguishing HTTP, transport, decode, and cancel errors

WebClient offers two common API levels:

- **retrieve()** is convenient when success responses have a simple schema and error statuses map via **onStatus**.
- **exchangeToMono()/exchangeToFlux()** fits when explicit control over each status, headers, and body consumption is needed. Always **consume or release the response body**, and never hold onto **ClientResponse** outside the API-managed lifecycle.

### 6.1. retrieve() with intentional mapping

~~~java
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatusCode;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

class PriceNotPublished extends RuntimeException {}
class RemoteRateLimited extends RuntimeException {
    final String retryAfter;
    RemoteRateLimited(String retryAfter) {
        this.retryAfter = retryAfter;
    }
}
class RemotePricingFailure extends RuntimeException {
    final int upstreamStatus;
    RemotePricingFailure(int status) {
        this.upstreamStatus = status;
    }
}

Mono<PriceView> query(WebClient webClient, String id) {
    return webClient.get()
            .uri("/v1/prices/{id}", id)
            .retrieve()
            .onStatus(s -> s.value() == 404,
                    response -> Mono.just(new PriceNotPublished()))
            .onStatus(s -> s.value() == 429,
                    response -> Mono.just(new RemoteRateLimited(
                            response.headers().asHttpHeaders()
                                    .getFirst(HttpHeaders.RETRY_AFTER))))
            .onStatus(HttpStatusCode::is5xxServerError,
                    response -> Mono.just(new RemotePricingFailure(
                            response.statusCode().value())))
            .bodyToMono(PriceView.class)
            .switchIfEmpty(Mono.error(
                    new IllegalStateException("empty price response")));
}
~~~

This example avoids reflecting entire **error bodies**. The `onStatus` branches simply map exceptions; **retrieve** handles releasing unused bodies per its lifecycle. When reading **application/problem+json** errors, enforce size/charset limits, parse through a **whitelisted** DTO, and never expose raw upstream `detail` publicly. A 404 from a pricing service may mean **the price is not yet published**, which **does not automatically mean the aggregator API's product must return 404**.

**WebClientResponseException** carries HTTP status and possibly response body/headers; **WebClientRequestException** typically describes connection errors or requests receiving no HTTP response. Also distinguish **DecodingException**, schema errors, off-contract data, and cancellation. Never log full exceptions or requests when they may contain tokens, emails, or internal pricing data.

### 6.2. exchangeToMono() when branching on status and headers

~~~java
import org.springframework.http.HttpHeaders;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

Mono<PriceView> loadExplicit(WebClient client, String id) {
    return client.get().uri("/v1/prices/{id}", id)
            .exchangeToMono(response -> {
                int code = response.statusCode().value();
                if (code == 200) {
                    return response.bodyToMono(PriceView.class)
                            .switchIfEmpty(Mono.error(
                                    new IllegalStateException(
                                            "200 without required body")));
                }
                if (code == 404) {
                    return response.releaseBody()
                            .then(Mono.error(new PriceNotPublished()));
                }
                if (code == 429) {
                    String retryAfter = response.headers()
                            .asHttpHeaders()
                            .getFirst(HttpHeaders.RETRY_AFTER);
                    return response.releaseBody()
                            .then(Mono.error(
                                    new RemoteRateLimited(retryAfter)));
                }
                // Obtain WebClientResponseException with status/headers/body
                // bounded by codec/client buffer limits.
                return response.createException().flatMap(Mono::error);
            });
}
~~~

This example **does not auto-follow 3xx redirects**; if upstream returns 302, the default branch emits an error per this policy. On **204**, the price-lookup contract requires a body, so it is also treated as a protocol violation. In practice, map other 2xx/redirects explicitly per contract; never treat 3xx as JSON success. **Never return ClientResponse to decode later** after `exchangeToMono` exits: the body may already have been released.

### 6.3. Local errors must not be turned into fake data

~~~java
// Anti-pattern: hides the difference between timeout and real zero stock.
Mono<Long> stock = inventoryClient.loadStock(id)
        .onErrorReturn(0L);
~~~

This can trick the system into concluding "out of stock" instead of "failed to read stock", corrupting business decisions and metrics. If a fallback is an approved requirement (such as a valid cached value), return it flagged as **stale/degraded** per contract, bounded by age and instrumented with metrics; never silently erase errors.

## 7. Retries, deadlines, and correctness of business side effects

**retryWhen** in Reactor normally **resubscribes to the source**. With a WebClient cold publisher, each retry can send **a new HTTP request**. If the previous attempt was already processed by the server but the response was lost, the retry is a fresh call whose side effects must be controlled.

### 7.1. GET being safe to retry does not mean infinite retries

~~~java
import java.time.Duration;
import org.springframework.web.reactive.function.client.WebClientRequestException;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

boolean retryableGet(Throwable failure) {
    if (failure instanceof WebClientRequestException) {
        return true; // Filter out permanent TLS/config errors in production.
    }
    if (failure instanceof RemotePricingFailure remote) {
        return remote.upstreamStatus == 502
                || remote.upstreamStatus == 503
                || remote.upstreamStatus == 504;
    }
    return false;
}

Mono<PriceView> findPriceReliably(String id) {
    return pricingClient.findPrice(id)
            .retryWhen(Retry.backoff(2, Duration.ofMillis(200))
                    .maxBackoff(Duration.ofSeconds(2))
                    .jitter(0.5)
                    .filter(this::retryableGet))
            .timeout(Duration.ofSeconds(3));
}
~~~

This is an **illustrative snippet inside a service class**, not a standalone Java file. **2 retries** means at most two additional attempts after the initial call. The outer timeout bounds the entire retry chain, while Netty's connect/response timeouts remain configured separately. Production code must distinguish transient transport glitches from permanent TLS/bad-host errors, enforce a retry budget, and apply circuit breakers/admission control when upstream is overloaded.

### 7.2. Retry-After is more than sleeping a number of seconds

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 5
Content-Type: application/problem+json

{"type":"about:blank","title":"Rate limit exceeded","status":429}
~~~

Per HTTP, **Retry-After** can be a **non-negative number of seconds** or an **HTTP-date**. Clients must parse both forms; clamp against deadlines and clock skew; apply jitter, rate/concurrency limits; and stop retrying once the time budget runs out. **Default Retry.backoff does not automatically read Retry-After.** If waiting safely is infeasible, fail back to the caller or schedule durable workflow work; never keep thousands of subscriptions sleeping. Retry-After can also accompany **503**.

### 7.3. Side-effecting POSTs: use Idempotency-Key

~~~http
POST /v1/payments/refunds HTTP/1.1
Host: payments.internal.example
Authorization: Bearer <service-token>
Content-Type: application/json
Idempotency-Key: refund-order-918-001

{"paymentId":"pay-918","amountMinor":359000}
~~~

Suppose downstream **commits the refund** but the connection drops before the client receives the response. The client sees a connection reset/timeout and **cannot tell whether the refund executed**. Canceling the request, retryWhen, or Netty closing the socket **does not undo** committed effects.

A sound contract needs an **Idempotency-Key with scope/TTL**, payload fingerprinting, durable logical-operation outcome storage, and distinguishing key reuse with a different payload. Retry with the **same key and payload**, never generating a new key. Provide **GET operation/refund status** or reconciliation when state is unclear; for PUT/PATCH, evaluate semantics and **If-Match** to prevent lost updates. WebClient **cannot achieve exactly-once side effects** via operators alone. For long jobs, design **202 + Location**, durable operations, and scanners.

### 7.4. Limiting fan-out and total duration

~~~java
import reactor.core.publisher.Flux;

Flux<PriceView> prices = Flux.fromIterable(productIds)
        .flatMap(id -> findPriceReliably(id), 8);
~~~

**8** bounds concurrent inner publishers at this operator; it does not replace service-wide connection pools or rate limiters. For large `productIds` sets, bound inputs and use chunking/pagination; never call **collectList()** on unbounded streams. Manage deadlines for the **entire workflow**, rather than merely summing per-hop timeouts.

## 8. Security and observability for Java HTTP clients

### 8.1. Tokens, tenants, and target destinations

~~~java
// Anti-pattern: SSRF if URL comes from an untrusted caller.
webClient.get().uri(requestUrl).retrieve().bodyToMono(String.class);
~~~

Use an **allowlisted baseUrl from trusted configuration** and **URI templates** for paths/queries; validate tenant/owner in the service. Use service-to-service OAuth2 with the right **audience/scope** and TLS/mTLS per architecture; never forward inbound JWTs to another host by default. Example obtaining tokens from a trusted source:

~~~java
interface ServiceTokenSource {
    Mono<String> tokenForPricing();
}

Mono<PriceView> authenticatedPrice(
        WebClient client, ServiceTokenSource tokens, String id) {
    return tokens.tokenForPricing()
            .flatMap(token -> client.get()
                    .uri("/v1/prices/{id}", id)
                    .headers(headers -> headers.setBearerAuth(token))
                    .retrieve().bodyToMono(PriceView.class));
}
~~~

Never log tokens, URLs containing sensitive queries, or full **WebClientResponseException.getResponseBodyAsString()**. If using an auth filter, never refresh tokens infinitely on 401: separate refreshable expired tokens from missing permissions/wrong audience. In multi-tenant systems, downstream must still verify scope/ownership; the client only sends tenant info derived from trusted identity.

### 8.2. Context and metrics in reactive pipelines

Reactive pipelines can resume on different threads; **manual ThreadLocal/MDC** does not follow signals by default. Use **Reactor Context**, Spring Security reactive context, and supported tracing/context propagation libraries; never hold principals in shared mutable fields.

Metrics should capture **method, route template, upstream service, status family, retry reason, timeout, cancel, pool pending, p95/p99**. Never put raw URLs containing IDs/secrets or userIds into metric tags. Use **doOnError** for telemetry, not business side effects that could run repeatedly on resubscription.

### 8.3. Response body bounds and streaming

WebClient codecs provide **maxInMemorySize** to prevent oversized buffering. For large files/NDJSON/SSE, stream incrementally rather than holding entire responses in unbounded byte arrays or `collectList`. If handling **DataBuffer** directly, release/discard via proper APIs to avoid leaking pooled buffers.

**Content-Type**, Content-Length, and JSON bodies from upstream are all inputs requiring validation. Never reflect unfiltered error details to end users; in your own API, emit **Problem Details** with stable codes, accurate HTTP statuses, and safe trace IDs.

## 9. Testing: responses, errors, and call cancellation

| Scenario | Technique | What must be proven |
|---|---|---|
| GET 200 with JSON | HTTP mock server | Correct method/path, parses PriceView |
| 404 or 429 | Fake ClientResponse/HTTP stub | Distinct error code, Retry-After preserved |
| 503 with error body | HTTP stub | Not treated as success, raw detail not leaked |
| Server closes connection mid-way | Socket fault injection | Transport error distinct from HTTP status |
| Oversized response/malformed JSON | Stub body and codec limit | No OOM or fabricated data |
| Mono subscribed twice | Count requests at mock server | Demonstrates cold publisher and repeated calls |
| Cancel before response | StepVerifier + ExchangeFunction | Upstream receives cancel signal |
| Timeout after committed POST | Mock server commits then drops socket | Reconciled by operation ID, no duplicate refund |
| Repeated 503/429 | Retry test + virtual time | Bounded max attempts and reasonable jitter/budget |
| Cross-tenant or tampered URL | Security/integration test | No token leak, no arbitrary host called |

**StepVerifier** tests Reactor signals without starting a real HTTP server. Example using a fake **ExchangeFunction**:

~~~java
import java.util.concurrent.atomic.AtomicBoolean;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;
import org.springframework.web.reactive.function.client.ClientResponse;
import org.springframework.web.reactive.function.client.ExchangeFunction;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;
import static org.junit.jupiter.api.Assertions.assertTrue;

class WebClientSignalTest {
    @Test
    void upstream503IsHttpError() {
        ExchangeFunction fake = request -> Mono.just(
                ClientResponse.create(HttpStatus.SERVICE_UNAVAILABLE)
                        .body("unavailable").build());
        WebClient client = WebClient.builder()
                .exchangeFunction(fake).build();

        StepVerifier.create(client.get()
                .uri("https://pricing.example.test/v1/prices/p-17")
                .retrieve().bodyToMono(PriceView.class))
                .expectErrorMatches(error ->
                        error instanceof WebClientResponseException ex
                        && ex.getStatusCode().value() == 503)
                .verify();
    }

    @Test
    void cancellationReachesExchangePublisher() {
        AtomicBoolean cancelled = new AtomicBoolean(false);
        ExchangeFunction neverResponds = request ->
                Mono.<ClientResponse>never()
                        .doOnCancel(() -> cancelled.set(true));
        WebClient client = WebClient.builder()
                .exchangeFunction(neverResponds).build();

        StepVerifier.create(client.get()
                .uri("https://pricing.example.test/v1/prices/p-17")
                .retrieve().bodyToMono(String.class))
                .thenCancel().verify();
        assertTrue(cancelled.get());
    }
}
~~~

This snippet needs **reactor-test**, JUnit 5, and spring-webflux; **PriceView** comes from section 4. The second test **only confirms the cancel signal reaches the fake ExchangeFunction**, **not that a real server stopped processing**. For real I/O, use MockWebServer/WireMock or a test server to inject delayed responses, connection resets, HTTP 429, and 503. Use **StepVerifier.withVirtualTime** for pure Reactor delays/backoff; virtual time does not replace real Netty network timeouts.

## 10. Exercise: payment and inventory client

A checkout API must call **GET inventory**, **POST reserve**, then **POST payment**. Inventory has a p99 of 800 ms, and payment can time out after commit. The gateway enforces a **4-second** overall deadline, and inventory may return **429 Retry-After: 3**.

Design: **(1)** WebClient Mono chain and deadline; **(2)** which errors are retried; **(3)** when upstream is canceled; **(4)** idempotency keys and querying payment status after timeout; **(5)** tests for client disconnect, 429, 503, and commit-lost-response; **(6)** token/tenant protection.

**Hints:** Inventory GET can retry finitely, though 429 must check whether the 4-second budget fits a 3-second wait. Reserve/payment POSTs must use stable operation IDs/keys and status-query endpoints; cancellation **never undoes committed transactions**. Emit a business error or 202/job per contract rather than assuming timeout means "unpaid".

## 11. Checklist and references

- [ ] Reactive controllers **return Mono/Flux**, never subscribing or blocking manually.
- [ ] Distinguish HTTP status, transport failure, decode error, timeout, and cancel.
- [ ] Enforce connect/response timeouts, overall deadline, pool, and concurrency limits.
- [ ] Retries have max attempts/budgets; 429/Retry-After is handled intentionally.
- [ ] Side-effecting POSTs have idempotency and reconciliation when responses drop.
- [ ] Tokens, URIs, tenants, error bodies, and telemetry are protected.
- [ ] Test Reactor signals and fault injection against real HTTP servers.

References: **Spring WebClient**, https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html; **Project Reactor Reference**, https://projectreactor.io/docs/core/release/reference/; **Reactor Netty HTTP Client**, https://projectreactor.io/docs/netty/release/reference/http-client.html; **RFC 9110 HTTP Semantics**, https://www.rfc-editor.org/rfc/rfc9110.html; **RFC 9457 Problem Details**, https://www.rfc-editor.org/rfc/rfc9457.html.

**Conclusion:** WebClient enables composing **asynchronous** HTTP I/O, yet correctness comes from **status/error contracts, resource limits, properly understood cancellation, and idempotent business effects**. Canceling a subscription stops the client from waiting; **it is not a server-side rollback transaction**.
