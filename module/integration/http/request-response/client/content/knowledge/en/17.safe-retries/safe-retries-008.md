# Distinguishing Retries Across Transport, Framework, Resilience, and Application Layers

In the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, a reliable HTTP client must send accurate URIs, methods, headers, and bodies; authenticate, read responses, handle errors, set timeouts, manage connections, and test abnormal network conditions. **Retries** are one of the easiest mechanisms to misconfigure: the exact same HTTP request can be resent by the **HTTP transport**, **HTTP framework**, **resilience library**, and **application code**, with each layer unaware of the others' attempts.

This lesson belongs to the **Safe Retries** chapter, focusing on identifying **which layer actually replays the HTTP exchange**, trigger conditions, time/attempt budgets, and business safety. What matters is not "where is it convenient to enable retries," but **who owns the total retry budget, who knows whether the operation has side effects, and how to verify how many HTTP requests reached the server**.

Examples illustrate Java 17+, JDK HttpClient, Apache HttpClient 5, OkHttp 4.x, Spring Framework 6.1+ (RestClient/WebClient), Reactor, Spring Cloud OpenFeign, and Resilience4j 2.x. APIs may differ across release trains; always check your project's actual dependency versions before applying. The URL `https://api.partner.example` is only an example.

> **Core Rule:** One business call does not equal one HTTP attempt. Multi-layer retries can **multiply transmission counts**, and a timeout after POST **does not prove the server has not processed it**. Whenever retrying, enforce an end-to-end policy covering **idempotency, body replayability, attempt budgets, and deadlines**.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish **logical operation**, **client invocation**, **HTTP attempt/exchange**, **transport reconnect**, **redirect**, and **resubscription**.
2. Explain the responsibilities and visibility boundaries of transport, framework, resilience, and application retries.
3. Explain why a single outbound call can generate `2 × 3 × 2 = 12` transmissions when retry layers stack.
4. Distinguish HTTP statuses `429`/`503` from `IOException`, codec errors, and business errors, and understand `RetryableException` is not a blanket retry license.
5. Choose a single retry owner, capping attempts and deadlines across all layers.
6. Decide retry safety for GET, PUT, DELETE, POST, and PATCH by HTTP semantics, idempotency, and replayability.
7. Deliberately configure or disable retries in Apache HC5, OkHttp, Spring RestClient/WebClient, OpenFeign, and Resilience4j.
8. Handle `Retry-After`, backoff/jitter, cancellation, and **ambiguous** outcomes after lost responses.
9. Write loopback HTTP tests asserting **actual request counts** under error statuses, nested retries, and POST lost responses.
10. Build observability separating logical call counts, per-layer attempts, and upstream request counts.

## 2. A single business operation can traverse four retry layers

Suppose the application calls an order service:

~~~mermaid
flowchart TD
    A["One business action: look up order A-42"] --> B["APPLICATION / orchestration retry"]
    B --> C["RESILIENCE retry: Resilience4j, Spring Retry"]
    C --> D["FRAMEWORK retry: Feign, WebClient pipeline / policy"]
    D --> E["TRANSPORT retry: OkHttp / Apache / Netty / JDK"]
    E --> F["DNS / TCP / TLS / HTTP exchange"]
    F --> G["Partner gateway / server"]
    G --> H["HTTP status, body, or connection error"]
    H --> E
~~~

The arrows do not assert a fixed ordering for every application. Some systems attach Resilience4j **outside** a Feign proxy, others place Spring Retry **inside** a service, while Reactor `retryWhen` is a publisher operator. Layer names here denote **policy ownership**, rather than implying each library sits strictly in a single tier.

| Retry layer | Examples | What does it know? | Typical risks |
|---|---|---|---|
| **Transport** | OkHttp `retryOnConnectionFailure`, Apache HttpClient 5 retry strategy, engine recovery | Sockets, routes, protocols, I/O, body repeatability | Replaying after an ambiguous error unknown to business logic; multiple exchanges per call |
| **Framework/client integration** | Feign `Retryer`/`ErrorDecoder`, HTTP proxies/interceptors, Reactor `retryWhen` around WebClient | Methods/headers, API-dependent exceptions/statuses, request/response mapping | Generic configs retrying POST too, misclassified 503s, hidden proxy retries |
| **Resilience** | Resilience4j Retry, Spring Retry `@Retryable`, policies combined with CB/rate limiters | Exceptions/results of wrapped call, timeouts, shared metrics | Nested layer retries, load amplification, skewed circuit-breaker metrics |
| **Application/business** | Service orchestrator, payment workflow, reconciler job | Order ID, idempotency key, server state, SLA, side effects | Writing unbounded custom loops; changing key per attempt; treating timeouts as final failures |

**Framework retry** is not a universal switch always enabled in Spring: `RestClient` primarily provides HTTP APIs and status handlers; retries are attached by application or resilience code. `WebClient` likewise does not automatically retry every 503 just for being reactive. In Spring Cloud OpenFeign, the common default Feign retry policy is `Retryer.NEVER_RETRY`, unlike Feign core.

## 3. Defining clearly what "once" means

The word "request" is overloaded across layers, causing confusion when reading metrics:

- **Logical operation:** one business intent such as "create payment for order A-42." Carries one unique operation ID.
- **API method invocation:** Java calling `paymentClient.create(...)` once.
- **Publisher subscription:** one subscription to a WebClient `Mono`/`Flux`; `retryWhen` can resubscribe.
- **HTTP attempt/exchange:** one set of request headers/body transmitted to receive one response. Redirects or auth follow-ups can spawn additional exchanges.
- **TCP/TLS connection attempt:** opening a socket/handshake, which may precede an exchange or be skipped via connection reuse.
- **Server receipt:** a request arriving at the test server/gateway. Connection attempts failing before headers are sent may produce no recorded server request.
- **Business side effect:** a committed transaction or created job/event; may happen once despite multiple HTTP attempts if server deduplication works properly.

A `connectStart` does not mean a new HTTP request reached the server. Conversely, a single HTTP/2 connection can serve many request streams.

~~~text
operationId=OP-42
  applicationAttempt=1
    resilienceAttempt=1
      frameworkAttempt=1
        transportExchange=1 -> GET -> 503
        transportExchange=2 -> GET -> connection reset
      frameworkAttempt=2
        transportExchange=3 -> GET -> 503
    resilienceAttempt=2
      frameworkAttempt=3
        transportExchange=4 -> GET -> 200
=> 1 business operation, 2 resilience attempts, 3 framework attempts,
   4 HTTP exchanges, and TCP open count may differ further.
~~~

The counter diagram is illustrative. If you only log `client.getOrder() called=1` or the final `200`, you will **fail to detect** the preceding chain of failures.

## 4. Transport retries: network recovery lacking business context

Transport focuses on **DNS/routing, TCP, TLS, proxies, connection reuse, and byte transmission**. It may try to recover from connection errors or follow HTTP follow-ups depending on the engine and configuration. Its strength is handling low-level failures; its limitation is not knowing "did this payment POST already create a transaction?"

### 4.1. Apache HttpClient 5

Apache HttpClient 5 classic has `HttpRequestRetryStrategy` configured via `HttpClients.custom()`. To let the business layer own attempts, disable automatic retries:

~~~java
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;

CloseableHttpClient apache = HttpClients.custom()
        .disableAutomaticRetries()
        .disableRedirectHandling()
        .build();

// In the application, apache is a shared client closed on shutdown.
~~~

If you want a custom transport policy, use `setRetryStrategy(...)` with a strategy compatible with your HttpClient 5 version. **Do not assume every `503` response or every IOException is retried by default**: the strategy evaluates status, method, exception type, and entity repeatability.

Some Apache APIs expose `HttpEntity.isRepeatable()` to evaluate whether an entity can be re-read. It answers **"can the bytes be replayed?"**, not **"will repeating POST create duplicate transactions?"**

| Situation | Meaning for transport |
|---|---|
| DNS failure | Usually no HTTP request reached origin, though may involve proxies/alternate routes |
| Stale socket closed by server | Engine may try a new connection if policy permits |
| POST body sent, response lost | **Cannot conclude** side effect did not occur |
| Response 503 + `Retry-After` | Requires explicit status policy and budget; do not infer defaults |
| Response body unclosed | May hold the connection and stall subsequent retries waiting on the pool |

**Do not** enable Apache automatic retries and Resilience4j retries simultaneously without knowing the combined attempt ceiling.

### 4.2. OkHttp

OkHttp supports recovering from certain connection failures via `retryOnConnectionFailure(...)`. Example configuration delegating retry orchestration to an outer layer:

~~~java
import java.util.concurrent.TimeUnit;
import okhttp3.OkHttpClient;

OkHttpClient client = new OkHttpClient.Builder()
        .retryOnConnectionFailure(false)
        .followRedirects(false)
        .followSslRedirects(false)
        .connectTimeout(1, TimeUnit.SECONDS)
        .readTimeout(3, TimeUnit.SECONDS)
        .callTimeout(4, TimeUnit.SECONDS)
        .build();
~~~

- `retryOnConnectionFailure(false)` disables a class of **network recovery retries** inside OkHttp.
- `followRedirects(false)`/`followSslRedirects(false)` are **redirect policies**, not resilience retries. Redirects can create extra HTTP exchanges with different methods/bodies.
- `callTimeout` bounds **one OkHttp Call**, not a service workflow creating multiple Calls.
- `Call` is one-shot: a new attempt managed by the application must invoke `newCall(request)` afresh.
- `RequestBody.isOneShot()`/body streaming and OkHttp version affect replayability; never assume every body can replay.

Disabling retries **does not mean** all handshakes, proxy authentication, or transport follow-ups vanish; verify against the target HTTP server and your actual OkHttp version.

### 4.3. JDK HttpClient

JDK `java.net.http.HttpClient` (Java 17+) does not provide an API equivalent to `Retryer.Default` for business policies like "retry `503` three times." Applications typically manage their own loops or use resilience libraries. JDK HttpClient has internal connection/protocol behaviors depending on implementation; do not assert every call is strictly one physical exchange.

~~~java
import java.net.http.HttpClient;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();
~~~

`connectTimeout` does not bound the **entire request**; `HttpRequest.timeout(...)` bounds a single request and does not automatically cover backoffs and new sends in an application retry loop.

### 4.4. Reactor Netty / WebClient connector

In Spring WebClient, `ReactorClientHttpConnector` usually wraps Reactor Netty `HttpClient`, managing connection pools, timeouts, redirects, and I/O behavior. Connector/version-specific network recovery logic **is not** a complete business policy for 429/503 retries.

~~~java
import java.time.Duration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;

HttpClient transport = HttpClient.create()
        .responseTimeout(Duration.ofSeconds(3))
        .followRedirect(false);

WebClient webClient = WebClient.builder()
        .baseUrl("https://api.partner.example")
        .clientConnector(new ReactorClientHttpConnector(transport))
        .build();
~~~

With reactive clients, response bodies and cancellation are part of the exchange lifecycle. Never return a raw `ClientResponse` outside `exchangeToMono/Flux` and read it after the body has been released. Retries creating new subscriptions can hold pools/buffers longer if error branches fail to clean up bodies.

When **only the status is needed** and you proactively discard the response body, release the body right inside the `exchangeToMono` callback:

~~~java
import reactor.core.publisher.Mono;

Mono<Integer> statusOnly = webClient.get()
        .uri("/v1/health")
        .exchangeToMono(response ->
                response.releaseBody()
                        .thenReturn(response.statusCode().value()));
~~~

This is a **status-only** example, not a retry policy. To emit an error for `retryWhen` on HTTP 503, map the status to an `onError` signal inside the callback or use `retrieve()` with default status handling; otherwise the retry operator sees no error to trigger on. Never decode `bodyToMono(...)` and also attempt to read the same response body after releasing it.

## 5. Framework retries: Feign, RestClient, WebClient

The framework layer usually knows more about **HTTP method, URI, status, serializer/decoder, and exceptions** than transport, yet still lacks the partner's business transaction state. Distinguish error-status mapping from **actually resending**.

### 5.1. Spring RestClient does not automatically retry error statuses

~~~java
import org.springframework.web.client.RestClient;

RestClient restClient = RestClient.builder()
        .baseUrl("https://api.partner.example")
        .build();

String result = restClient.get()
        .uri("/v1/orders/{id}", "A-42")
        .retrieve()
        .body(String.class);
~~~

By default, `retrieve()` converts 4xx/5xx responses into exceptions like `HttpClientErrorException` or `HttpServerErrorException`. **Throwing an exception does not mean retrying.** Retries only occur if an outer layer catches and recalls, a resilience library applies a policy, or the underlying transport retries.

If the application uses Apache HC5 underneath `RestClient`, inspect Apache's `HttpRequestRetryStrategy` too. A new `RestClient` bean **does not automatically create** an independent retry policy or pool if beans share the request factory/HTTP engine.

### 5.2. Spring WebClient and `retryWhen`

~~~java
import java.time.Duration;
import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

Mono<String> order = webClient.get()
        .uri("/v1/orders/{id}", "A-42")
        .retrieve()
        .bodyToMono(String.class)
        .retryWhen(Retry.backoff(2, Duration.ofMillis(200))
                .filter(error ->
                        error instanceof
                                WebClientResponseException.ServiceUnavailable))
        .timeout(Duration.ofSeconds(4));
~~~

In this example:

- `retryWhen` is a **Reactor operator**, not automatic transport retry. When the cold source publisher is resubscribed, a new HTTP request can be sent.
- `Retry.backoff(2, ...)` allows at most **two additional retries** after the initial attempt, differing from `maxAttempts` in some other libraries.
- `filter(...)` only retries **HTTP 503** mapped by `retrieve()` to `WebClientResponseException.ServiceUnavailable`. It does not retry JSON/authorization errors.
- `timeout(...)` is placed **outside** `retryWhen` to bound the whole retry/backoff chain in that pipeline.
- If `timeout(...)` is placed **before** `retryWhen`, each subscription gets its own timeout, stretching total elapsed time.

**Warning:** if using `exchangeToMono(...)` and **failing** to convert a 503 response into `Mono.error(...)`, `retryWhen` will see no 503 error to retry. Align status handling and retry filters consistently.

### 5.3. Spring Cloud OpenFeign differs from Feign core

Feign core uses `feign.Retryer`, `RetryableException`, and `ErrorDecoder`. On common Feign core versions, `Retryer.Default` retries certain retryable errors. **Spring Cloud OpenFeign in common default configurations declares `Retryer.NEVER_RETRY`** to disable automatic Feign-level retries.

~~~java
import feign.Retryer;
import org.springframework.context.annotation.Bean;

// Fragment of a specific @FeignClient configuration:
@Bean
Retryer retryer() {
    // Deliberately disable retries at the Feign layer.
    return Retryer.NEVER_RETRY;
}
~~~

If choosing Feign-level retries for a read-only client:

~~~java
@Bean
Retryer retryer() {
    // Example: max 3 attempts when Feign produces RetryableException.
    return new Retryer.Default(200, 1000, 3);
}
~~~

**Do not assume `503` always produces `RetryableException`.** `ErrorDecoder.Default` may map error status responses to a standard `FeignException`; when a valid `Retry-After` is present, some Feign versions return `RetryableException`. Only exceptions Feign deems retryable pass through `Retryer`. Outer layers like Spring Retry/Resilience4j wrapping `@FeignClient` can still resend requests even when `Retryer` is `NEVER_RETRY`.

### 5.4. Spring Retry in the service layer

`@Retryable` is declarative retrying via Spring proxy/AOP; it is **not a default of Spring RestClient**.

~~~java
import org.springframework.retry.annotation.Backoff;
import org.springframework.retry.annotation.Retryable;
import org.springframework.stereotype.Service;
import org.springframework.web.client.HttpServerErrorException;

@Service
public class OrderQueryService {
    private final RestClient client;

    public OrderQueryService(RestClient client) {
        this.client = client;
    }

    @Retryable(
            retryFor = HttpServerErrorException.ServiceUnavailable.class,
            maxAttempts = 3,
            backoff = @Backoff(delay = 200))
    public String findOrder(String id) {
        return client.get()
                .uri("/v1/orders/{id}", id)
                .retrieve()
                .body(String.class);
    }
}
~~~

Spring Retry must be enabled per project setup (typically `@EnableRetry` and matching dependency). Spring AOP proxies only intercept calls **passing through the proxy**, so **self-invocation** `this.findOrder(...)` inside the same bean will not trigger retries normally. Also ensure the status exception actually matches `retryFor`, and never slap this annotation onto side-effecting POSTs out of convenience.

**Count warning:** `maxAttempts = 3` in this Spring Retry example normally includes **the initial call**; in Reactor, `Retry.backoff(2, ...)` means **two additional retries**. Read actual semantics and never mix the two parameter conventions.

## 6. Resilience retries: Resilience4j, CircuitBreaker, RateLimiter, Bulkhead

Resilience libraries wrap a `Supplier`, `Callable`, `CompletionStage`, or reactive publisher. They see **the decorated call and its result/exception**, and provide consistent metrics and configuration; however, they have no automatic visibility into internal protocol retries or business side effects.

### 6.1. Resilience4j Retry for a synchronous GET

~~~java
import java.time.Duration;
import java.util.function.Supplier;

import io.github.resilience4j.retry.Retry;
import io.github.resilience4j.retry.RetryConfig;
import org.springframework.web.client.HttpServerErrorException;

RetryConfig config = RetryConfig.custom()
        .maxAttempts(3) // 1 initial attempt + up to 2 retries
        .waitDuration(Duration.ofMillis(200))
        .retryOnException(error ->
                error instanceof
                        HttpServerErrorException.ServiceUnavailable)
        .build();

Retry retry = Retry.of("partner-orders-get", config);

Supplier<String> oneGet = () -> restClient.get()
        .uri("/v1/orders/{id}", "A-42")
        .retrieve()
        .body(String.class);

String order = Retry.decorateSupplier(retry, oneGet).get();
~~~

In this Resilience4j 2.x example:

- `maxAttempts(3)` counts **maximum total supplier invocations**.
- Retries apply only to `HttpServerErrorException.ServiceUnavailable`, not 400/401/JSON decode errors or all exceptions.
- If the underlying Apache request factory also retries, **each supplier invocation can encompass multiple HTTP exchanges**; Resilience4j counts will not reflect total physical attempts.
- `waitDuration` here is fixed, **lacking `Retry-After`, jitter, or overall deadline**. Production can configure `IntervalFunction`/`IntervalBiFunction` per version and policy.
- `Retry.decorateSupplier` does not force the upstream server to implement idempotency.

### 6.2. CircuitBreaker and Retry cannot be arbitrarily reordered

These two compositions **are not equivalent**:

~~~java
// A: CircuitBreaker INSIDE Retry.
// Every Retry attempt calling the supplier passes through CircuitBreaker.
Supplier<String> a = Retry.decorateSupplier(
        retry,
        CircuitBreaker.decorateSupplier(circuitBreaker, oneGet));

// B: CircuitBreaker OUTSIDE Retry.
// CircuitBreaker observes the overall outcome of the retry sequence.
Supplier<String> b = CircuitBreaker.decorateSupplier(
        circuitBreaker,
        Retry.decorateSupplier(retry, oneGet));
~~~

This snippet is a **fragment**, assuming an existing `circuitBreaker` variable of type `io.github.resilience4j.circuitbreaker.CircuitBreaker`. In option A, one logical operation can contribute multiple calls to circuit-breaker metrics; in option B, the breaker may see only the aggregate outcome of the retry chain. Consequences affect circuit-opening thresholds, latency, error classification, and call behavior while the breaker is OPEN.

When CircuitBreaker is OPEN, `CallNotPermittedException` should normally **not be retried immediately**, as doing so repeats rejections and wastes CPU/logs. Retry filters must exclude it if wrapping order lets it reach the retry layer.

### 6.3. RateLimiter and Bulkhead also need proper placement

- **RateLimiter outside Retry:** one operation may acquire only one permit while generating multiple HTTP attempts inside; easy to breach upstream QPS.
- **RateLimiter inside Retry:** each attempt acquires a permit, tracking real request quotas more faithfully, at the cost of higher overall latency.
- **Bulkhead outside Retry:** holds a slot for the entire sequence including backoff, potentially reducing effective concurrency.
- **Bulkhead inside Retry:** holds a slot only per attempt, though fairness/queueing policies are needed and immediate retries should not flood an exhausted pool.
- **TimeLimiter:** future/publisher timeouts can stop waiting or send cancellation signals; **they do not prove the server stopped or rolled back**.

There is no single ordering always right for every service. **Explicitly define whether each limiter measures logical operations or physical attempts**, then test with slow failures, concurrency, and cancellation.

## 7. Application retries: where idempotency and business outcomes are understood

The application layer is usually where you clearly know:

- Is this a **lookup GET** or a **payment POST**?
- Does this request cause side effects?
- Does the partner support **`Idempotency-Key`** and reconciliation?
- Can status be queried by `operationId` or `externalTransactionId`?
- How much SLA budget remains and has the caller cancelled?
- When the outcome is unclear, should the state be `PENDING_VERIFICATION` or terminal failure?

The application layer can either retry directly or **define the policy** and delegate execution to resilience. What matters is having **one owner of the total budget**.

### 7.1. An ambiguous outcome is not a failure

~~~mermaid
sequenceDiagram
    participant A as Application
    participant C as HTTP client
    participant S as Payment server
    participant DB as Transaction store
    A->>C: POST payment(operationId=OP-42)
    C->>S: POST + Idempotency-Key=OP-42
    S->>DB: COMMIT payment P-100
    DB-->>S: Succeeded
    S--xC: Response 201 lost
    C-->>A: IOException / timeout
    Note over A: Must not conclude payment FAILED
    A->>S: GET status by OP-42
    S-->>A: SUCCEEDED, paymentId=P-100
~~~

**Client timeout does not prove the server did not process the request.** Retrying a new POST with a different key can create a duplicate payment. If the partner has a durable idempotency contract, you can resend the **same key and payload semantics** within limits; otherwise, query status/reconcile rather than retrying blindly.

### 7.2. State model for side-effecting operations

| Caller-side state | What is known | Appropriate action |
|---|---|---|
| `CREATED` | Operation prepared, not yet sent | Send when eligible |
| `IN_FLIGHT` | Transmission started | Track deadline and correlation ID |
| `SUCCEEDED` | Evidence that server confirmed success | Record outcome, do not resend |
| `FAILED_CONFIRMED` | Server/status contract confirmed final failure with no side effect | Finish or fix input per business logic |
| `OUTCOME_UNKNOWN` | Timeout/reset after request may have been sent | Query status, or idempotent retry if contract allows |
| `PENDING_VERIFICATION` | Indeterminate, requires reconciliation | Track state via business mechanism |
| `CANCEL_REQUESTED` | Caller wants to cancel workflow | Call business cancel API if available; do not treat socket cancel as rollback |

Avoid collapsing `CALL_FAILED` and `BUSINESS_FAILED`. A **client call can time out** while the **server committed**. For eventual correctness, you need durable state/transactional outbox/inbox or a suitable reconciliation process.

## 8. Retry amplification formula: why is 2 × 3 × 2 scary?

Suppose a workflow inadvertently has:

- **Application:** up to 2 invocations on failure.
- **Resilience4j:** up to 3 supplier attempts per invocation.
- **Transport:** up to 2 physical HTTP attempts per supplier attempt if the failure qualifies for recovery.

In the worst case where **every layer exhausts its limit**, maximum HTTP attempts can reach:

\[
N_{\text{HTTP}} \le N_{\text{app}} \times N_{\text{resilience}} \times N_{\text{transport}}
= 2 \times 3 \times 2 = 12
\]

**The "≤" sign matters:** not every error/engine triggers all three loops; for example, a 400 response usually causes no transport retry, and some tries fail before sending HTTP. The formula is a **theoretical upper bound**, useful for spotting accidentally multiplied budgets.

| Layer | Configured attempt count | Cumulative max invocations |
|---|---:|---:|
| Application | 2 | 2 |
| Resilience inside application | 3 each | 6 |
| Transport inside resilience | 2 each | **12** |

With 100 operations/second and all layers maxing out retries, upstream can be asked to handle up to **1,200 HTTP attempts/second** from that single source instead of 100. Add multiple instances, gateway retries, and other traffic, and a retry storm can prolong an upstream outage.

### 8.1. Retries are not redirects, yet both add exchanges

- **Retry:** resending a request/follow-up per policy after a failure or unwanted result.
- **Redirect:** sending a request to another URI per `3xx Location`; `301/302/303` may change method, while `307/308` preserve method/body semantics if followed.
- **Authentication follow-up:** attaching Authorization/credentials after a challenge.
- **Hedged request:** proactively sending a parallel duplicate before knowing whether the first attempt failed.
- **WebClient resubscription:** each subscription to a cold source can emit a new HTTP exchange, even when not named "retry."

All of these make **actual request counts diverge from logical operation counts**. Measure requests at the server/gateway and distinguish causes rather than dumping every extra exchange into a single `retry_count` metric.

### 8.2. A network attempt may not become a server request

When DNS/TCP/TLS fails before HTTP headers are sent, the transport may have "attempted" to connect while the HTTP server **records zero requests**. Thus:

\[
N_{\text{logical}} \ne N_{\text{HTTP exchanges}} \ne N_{\text{server received}}
\]

In tests, `MockWebServer.getRequestCount()` counts requests recorded by the server; it does **not** count failed TCP connects. Combining client transport metrics and server metrics is necessary to explain discrepancies.

## 9. Failure classification: retry or fix the request?

| Result/error | Retryable? | Policy considerations |
|---|---|---|
| HTTP `200–299` | No | Decode body per contract; do not resend "just to be sure" |
| HTTP `301–308` | Redirect concern, not default retry | Target/origin/method/body/credentials, hop limit |
| HTTP `400` / `415` | Usually **no** | Invalid JSON/media type; fix request |
| HTTP `401` / `403` | Do not retry as-is | Auth/permissions; token refresh needs its own policy |
| HTTP `404` | Usually no | May be a normal business outcome |
| HTTP `409` / `412` | Do not retry blindly | Conflict/optimistic concurrency; re-read state instead of overwriting newer version |
| HTTP `408` | Consider | Request may/may not be processed depending on timing/server; idempotency |
| HTTP `425` | Depends on early-data semantics | Do not treat identically to every transient status |
| HTTP `429` | Possibly | Rate limit, `Retry-After`, quota, budget |
| HTTP `500` | Not by default | Only when contract confirms transient error/safe to retry |
| HTTP `502` / `503` / `504` | Possibly | Gateway/upstream, deadline, effect state may be unknown |
| Transient DNS / ConnectException | Possibly for GET | Distinguish permanent misconfig, proxies, remaining budget |
| SSL certificate/hostname invalid | **Do not retry blindly** | Fix truststore/certificate/destination |
| Connection reset after sending body | Outcome **uncertain** | POST needs idempotency/reconciliation |
| Read timeout waiting for response | Outcome **uncertain** | Do not conclude server stopped |
| JSON decoder/schema error | Do not retry as-is | Check Content-Type, schema, API version |
| Pool acquire timeout | Usually shed load/fail fast | Immediate retries usually grow the pending queue |
| Circuit breaker OPEN | Do not retry immediately | Return controlled error; wait for recovery policy |
| User cancellation/deadline expired | **No** | Stop network workflow; decouple business reconciliation |

**Retryability is not an isolated property of a status code.** It depends on **method + error + contract + body replayability + budget + side-effect protection**. With HTTP 503 after POST, the server may still have committed before the gateway returned 503.

## 10. Idempotency and body replayability are independent conditions

| Method/situation | Typical HTTP semantics | What do retries require? |
|---|---|---|
| GET/HEAD | Safe, idempotent | Transient error, valid budget, and contract |
| PUT replacing resource | Idempotent in intended effect | Replayable body, ETag/If-Match, concurrency handling |
| DELETE | Idempotent in intended effect | Responses may differ (204 then 404); contract must be clear |
| POST creating order/transaction | Not idempotent by default | Server-side idempotency key, status query, or reconciliation |
| PATCH add/subtract | Not idempotent by default | Dedup/ETag or command with operation ID |
| PATCH setting fixed value | Potentially idempotent per semantics | Check contract and server commit point |
| Streaming upload | Method does not decide replayability | Byte source reopenable; size/boundary/checksum consistent |

### 10.1. Repeatable body answers the question about bytes

**Repeatable** means the client can supply the body content again on another attempt. Examples:

- Strings/byte arrays or stably serialized DTOs are usually easy to replay.
- `Apache HttpEntity.isRepeatable()` indicates whether an entity supports replay.
- OkHttp `RequestBody.isOneShot()` and streaming depend on version/implementation.
- Already-consumed `InputStream`s, live-emitting publishers, and non-rewindable multipart sources may **not** replay.
- A file may be reopenable yet **modified between two attempts**, so bytes are no longer equivalent.
- JSON containing timestamps, nonces, or IDs regenerated per attempt can alter semantics even though the body serializes cleanly.

**Replayable does not mean safe:** a POST can create two orders with identical bytes.

### 10.2. Server idempotency contract must genuinely exist

~~~http
POST /v1/payments HTTP/1.1
Content-Type: application/json
Idempotency-Key: payment-order-A42-v1

{"orderId":"A-42","amount":1000,"currency":"VND"}
~~~

For `Idempotency-Key` to prevent duplicates, the **server** must enforce the contract:

1. One key identifies one logical operation within the proper scope/tenant.
2. Same key and same payload semantics create no new side effect.
3. Concurrent requests with the same key are handled atomically or with explicit state.
4. Once complete, the server returns the stored status/result or allows lookup.
5. Same key with a different payload is rejected per contract.
6. TTL/retention is long enough to cover retries and reconciliation.
7. Writing idempotency records and side effects avoids crash gaps between steps.

Merely setting the header on the client **does not make POST idempotent**. When a client times out after commit, the application must retain the same key if retrying per contract, or query status before trying further.

### 10.3. Do not generate a new idempotency key per attempt

Wrong:

~~~java
for (int attempt = 1; attempt <= 3; attempt++) {
    String key = java.util.UUID.randomUUID().toString();
    // Each attempt is treated as a new business action: dangerous.
    sendPayment(command, key);
}
~~~

Right regarding logical boundaries:

~~~java
String operationKey = createStableOperationKey(command.operationId());

for (int attempt = 1; attempt <= maxAttempts; attempt++) {
    // Only loop when server supports idempotency, body is replayable,
    // retryable errors are checked, and deadline remains.
    sendPayment(command, operationKey);
}
~~~

Both snippets are **policy-illustrating pseudocode**: `sendPayment` and `createStableOperationKey` are application functions. The second snippet **lacks** all the safety guards to run standalone in production; a "retry everything" loop remains dangerous even with the same key if the server lacks proper support.

## 11. Retry-After, backoff, jitter, and deadlines

A downstream may return:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 3
~~~

Or:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: Wed, 21 Oct 2037 07:28:00 GMT
~~~

`Retry-After` can express **seconds to wait** or an **HTTP-date**. A production policy must:

- Parse both supported formats; handle invalid values with a safe fallback.
- Honor the server's `Retry-After` bound within the business budget.
- If the server requires waiting longer than the deadline/SLA, **do not retry earlier than advised just to finish attempts**; stop or transition to an appropriate state.
- Use **exponential backoff** and **jitter** on transient errors to avoid cluster-wide synchronized retries.
- Enforce **max attempts**, **max elapsed time**, **max concurrency**, and total quotas.
- Never sleep on the Reactor event loop; use non-blocking delay operators.
- Never hold open connections/response bodies while waiting out backoff.

Exponential backoff formula:

\[
d_n = \min(d_{\max},\; d_0 \times 2^{n-1})
\]

One way to add **full jitter** is uniformly sampling from `[0, d_n]` per retry. For example, `d0=200ms`, `dmax=2s` yields ceilings of 200, 400, 800, 1600, 2000 ms.

### 11.1. Total duration is not just the sum of read timeouts

If one attempt has a 5-second read timeout, three attempts plus two backoff pauses can exceed 15 seconds. Client `callTimeout`/`requestTimeout` typically bounds a single call; when a service creates multiple Calls, overall budgets must still be managed in application/resilience code.

~~~text
Business deadline: 8s
  Attempt 1: pool wait 0.2s + connect 0.5s + response 2.5s = 3.2s
  Backoff: 0.4s
  Attempt 2: response timeout 3.0s = 3.0s
  Backoff: 0.8s
  0.6s left -> should not start a new attempt needing >0.6s
~~~

Numbers are illustrative. When computing deadlines within one process, use `System.nanoTime()` or monotonic time rather than wall-clock differences that can jump due to NTP. For HTTP-date `Retry-After`, parse in UTC and account for clock skew.

### 11.2. A complete policy has two budgets

Separate:

- **Attempt budget:** at most how many times can a new request hit the network? Includes the first call.
- **Time budget:** at most how long for the entire logical operation, covering pool wait, connect, body, backoff, retries, and cancellation handling.

A policy with only `maxAttempts=3` can still hang long when each attempt is slow; a deadline alone without an attempt cap can cause rapid-fire retry storms on instant failures.

## 12. JDK HttpClient example: bounded status retries without nesting application transport retries

The example below is a **retry policy for small JSON GETs**, using JDK HttpClient and transient statuses `429`/`503`. It intentionally **does not retry `IOException`** to avoid overly broad claims without exception classification. It is not a policy for POST and does not apply to large response bodies.

### 12.1. Implementation with deadline and Retry-After

~~~java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpHeaders;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import java.time.Instant;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.util.OptionalLong;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;

public final class BoundedGetRetrier {
    private final HttpClient client;
    private final int maxAttempts;
    private final Duration totalBudget;
    private final Duration perAttemptTimeout;

    public BoundedGetRetrier(
            HttpClient client, int maxAttempts,
            Duration totalBudget, Duration perAttemptTimeout) {
        if (maxAttempts < 1 || maxAttempts > 10
                || totalBudget.isZero() || totalBudget.isNegative()
                || perAttemptTimeout.isZero()
                || perAttemptTimeout.isNegative()) {
            throw new IllegalArgumentException("Invalid retry policy");
        }
        this.client = client;
        this.maxAttempts = maxAttempts;
        this.totalBudget = totalBudget;
        this.perAttemptTimeout = perAttemptTimeout;
    }

    public HttpResponse<String> get(URI uri)
            throws IOException, InterruptedException {

        // Caller must validate scheme/host/port/allowlist before invoking.
        long deadline = System.nanoTime() + totalBudget.toNanos();

        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            long remaining = deadline - System.nanoTime();
            if (remaining <= 0L) {
                throw new HttpTimeoutException("Total retry deadline");
            }

            Duration timeout = Duration.ofNanos(
                    Math.min(remaining, perAttemptTimeout.toNanos()));
            HttpRequest request = HttpRequest.newBuilder(uri)
                    .timeout(timeout)
                    .header("Accept", "application/json")
                    .GET()
                    .build();

            // BodyHandlers.ofString() is for SMALL response bodies.
            HttpResponse<String> response = client.send(
                    request, HttpResponse.BodyHandlers.ofString());

            int status = response.statusCode();
            boolean transientStatus = status == 429 || status == 503;
            if (!transientStatus || attempt == maxAttempts) {
                return response;
            }

            long maxDelay = TimeUnit.SECONDS.toNanos(2);
            long exponential = TimeUnit.MILLISECONDS.toNanos(200)
                    << Math.min(attempt - 1, 10);
            long jitter = ThreadLocalRandom.current().nextLong(
                    Math.min(maxDelay, exponential) + 1);

            // If a valid Retry-After is present, do not retry earlier.
            OptionalLong retryAfter = retryAfterNanos(
                    response.headers());
            long delay = retryAfter.isPresent()
                    ? Math.max(jitter, retryAfter.getAsLong())
                    : jitter;

            // Do not wait and retry past the deadline.
            if (delay >= deadline - System.nanoTime()) {
                return response; // Return last status for caller handling.
            }

            TimeUnit.NANOSECONDS.sleep(delay);
        }

        throw new AssertionError("Unreachable");
    }

    private static OptionalLong retryAfterNanos(
            HttpHeaders headers) {
        var value = headers.firstValue("Retry-After");
        if (value.isEmpty()) {
            return OptionalLong.empty();
        }

        String text = value.get().trim();
        try {
            if (text.matches("[0-9]{1,9}")) {
                return OptionalLong.of(
                        Duration.ofSeconds(Long.parseLong(text))
                                .toNanos());
            }

            Instant date = ZonedDateTime.parse(
                    text, DateTimeFormatter.RFC_1123_DATE_TIME)
                    .toInstant();
            Duration duration = Duration.between(Instant.now(), date);
            return OptionalLong.of(
                    Math.max(0L, duration.toNanos()));
        } catch (DateTimeParseException
                | NumberFormatException | ArithmeticException invalid) {
            return OptionalLong.empty();
        }
    }
}
~~~

Usage:

~~~java
HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(1))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

BoundedGetRetrier retrier = new BoundedGetRetrier(
        client, 3, Duration.ofSeconds(5),
        Duration.ofSeconds(2));

HttpResponse<String> response = retrier.get(
        URI.create("https://api.partner.example/v1/orders/A-42"));

if (response.statusCode() != 200) {
    throw new IllegalStateException(
            "GET failed, HTTP " + response.statusCode());
}

String json = response.body();
~~~

**Policies demonstrated by this example:**

1. Only **GET** enters the retrier; POST cannot be replayed by reusing this code.
2. Retries are capped at **three total attempts**.
3. Only **429/503** statuses are retried; other response statuses return immediately to the caller.
4. Valid `Retry-After` acts as a **minimum wait**; if insufficient deadline remains, the last response returns rather than retrying early.
5. Backoff uses jitter with a 2-second cap, never holding response streams open because `ofString` finishes reading the body.
6. `totalBudget` spans calls and backoffs of **this loop**, though it does not block the client/transport from internal auxiliary HTTP exchanges; redirects are disabled.
7. `IOException`, TLS failures, and connection resets **propagate** for higher layers to decide; not every `IOException` is labeled transient.
8. The method can return `429/503` if attempts/deadline run out; callers **must check status** rather than treating any returned object as success.
9. `Thread.sleep` via `TimeUnit.sleep` here is blocking: suitable for synchronous worker threads, **never use on a Reactor event loop**.

**Limitations:** this is a teaching template, not a complete production library. It lacks metrics, structured logging, cancellation tokens, strict byte-size limits, rate limiters, circuit breakers, robust handling of all HTTP-date variants/clock skew, or business status queries. If `totalBudget.toNanos()` is huge, you must guard against overflow when adding to deadline; production normally normalizes reasonable time budgets and validates config inputs.

## 13. Spring RestClient + Resilience4j: a resilience-owned retry policy

When using Spring RestClient with Apache HC5, a clean, traceable design is:

1. Create a dedicated `CloseableHttpClient` per downstream.
2. Disable **automatic transport retries** and out-of-policy redirects.
3. Configure pool acquire/response timeouts on the HTTP engine.
4. Use **one Resilience4j Retry** in the service layer for idempotent GETs.
5. Emit per-attempt metrics and enforce an overall deadline for the logical operation.

~~~java
import java.time.Duration;
import java.util.function.Supplier;

import io.github.resilience4j.retry.Retry;
import io.github.resilience4j.retry.RetryConfig;

import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.HttpServerErrorException;
import org.springframework.web.client.RestClient;

var apache = HttpClients.custom()
        .disableAutomaticRetries()
        .disableRedirectHandling()
        .build();

RestClient rest = RestClient.builder()
        .baseUrl("https://api.partner.example")
        .requestFactory(
                new HttpComponentsClientHttpRequestFactory(apache))
        .build();

RetryConfig config = RetryConfig.custom()
        .maxAttempts(3)
        .waitDuration(Duration.ofMillis(200))
        .retryOnException(error ->
                error instanceof
                        HttpServerErrorException.ServiceUnavailable)
        .build();

Retry retry = Retry.of("orders-get", config);

Supplier<String> getOnce = () -> rest.get()
        .uri("/v1/orders/A-42")
        .retrieve()
        .body(String.class);

String json = Retry.decorateSupplier(retry, getOnce).get();

// apache is a shared resource, closed on application shutdown.
~~~

**There is no overall deadline in this snippet**; add one per SLA, alongside transport timeouts and rate limits. If someone copies `RetryConfig.maxAttempts(3)` while simultaneously enabling Apache automatic retries, total HTTP exchanges can exceed 3. A 503 response in `retrieve()` maps to `HttpServerErrorException.ServiceUnavailable` by default; if a custom status handler changes the exception, update the predicate accordingly.

An application having both Spring Retry `@Retryable` and Resilience4j on the same method should be reviewed to remove duplicate retry layers.

## 14. Spring WebClient: retrying a publisher does not mean safe retries for every method

With WebClient, HTTP publishers are normally **cold**. `retryWhen` re-subscribes to the source on qualifying errors, which typically issues a new HTTP request.

### 14.1. Bounded GET

~~~java
import java.time.Duration;
import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

Mono<String> result = webClient.get()
        .uri("/v1/orders/{id}", "A-42")
        .retrieve()
        .bodyToMono(String.class)
        .retryWhen(Retry.backoff(2, Duration.ofMillis(200))
                .maxBackoff(Duration.ofSeconds(1))
                .jitter(0.5)
                .filter(ex ->
                        ex instanceof
                            WebClientResponseException.ServiceUnavailable))
        .timeout(Duration.ofSeconds(4));
~~~

`maxBackoff`/`jitter` illustrate the Reactor Retry API (check your exact version). Important points:

- `timeout` outside `retryWhen` covers this entire retry publisher.
- `retryWhen` does not automatically interpret 503 if you use `exchangeToMono` and swallow the status.
- `timeout` cancels the upstream subscription on expiry, **without proving the server stopped or rolled back**.
- If the publisher has side effects inside `doOnSubscribe` or regenerates an idempotency key per subscription, retries can mutate the request.
- A streaming `Flux` cancelled early may still leave side effects on the server; close/release bodies and define policies.

### 14.2. Do not retry payment POSTs with an operator alone

~~~java
// WARNING: Anti-pattern example, do not copy to production.
webClient.post()
        .uri("/v1/payments")
        .bodyValue(payment)
        .retrieve()
        .bodyToMono(PaymentResult.class)
        .retryWhen(Retry.max(3)); // Can resend POST multiple times.
~~~

`Retry.max(3)` is Reactor's maximum of **three additional retries**; it does not enforce an idempotency key, verify body replayability, or query server status. If a 201 response is lost, the pipeline may resend POST and create duplicate transactions.

Better: the application creates a **stable operation ID** upfront, uses an idempotency contract, and transitions ambiguous failures into a pending-verification state; only retry cases permitted by the server.

### 14.3. Operator ordering also affects timeouts

~~~java
// Each attempt has a 2-second timeout; total can exceed 2 seconds.
Mono<String> perAttempt =
        source.timeout(Duration.ofSeconds(2))
              .retryWhen(retryPolicy);

// Whole source + retries chain capped at 5 seconds in this pipeline.
Mono<String> wholeOperation =
        source.retryWhen(retryPolicy)
              .timeout(Duration.ofSeconds(5));
~~~

Both snippets are **fragments** assuming `source` and `retryPolicy` already exist. A publisher source can be re-subscribed and send extra requests. Even with `timeout` outside retry, if an outer service layer calls the whole pipeline repeatedly, the total business deadline can still be exceeded; define a single shared owner.

## 15. Case study: GET failing with 503, two stacked retry layers

An operations team configures:

- Apache automatic retry or custom transport retry: 2 physical attempts per wrapper call.
- Resilience4j Retry: 3 invocations.
- Application handler also retries the whole operation 2 times.

Under conditions sufficient for every layer to retry, request count can reach **12**. However, **status 503 does not automatically trigger transport retries in all configs**. To test multiplication deterministically, you can simulate two nested loops using a client without automatic status retries.

~~~java
// Demo of SEND COUNT, not a production retry policy.
int networkAttempts = 0;

for (int app = 1; app <= 2; app++) {
    for (int resilience = 1; resilience <= 3; resilience++) {
        for (int transport = 1; transport <= 2; transport++) {
            // Each send = one physical HTTP request in this test.
            client.send(
                    request,
                    HttpResponse.BodyHandlers.discarding());
            networkAttempts++;
        }
    }
}

if (networkAttempts != 12) {
    throw new AssertionError("Calculation mismatch");
}
~~~

**Context:** `client` is a JDK HttpClient with redirects disabled; `request` is a GET to a test server and the code intentionally **does not stop on success** to demonstrate the upper bound. This is not a proper retry algorithm: real applications must stop immediately on success, classify errors, apply backoff and deadlines, and never loop unconditionally across all attempts.

With MockWebServer, you can enqueue 12 `503` responses and assert `getRequestCount() == 12`; such a test demonstrates **layered amplification**, not a claim that Apache retries 503 by default.

### 15.1. When one layer does not trigger, multiplication changes

If transport does not retry HTTP 503 while resilience allows 3 attempts and application allows 2, maximum physical HTTP requests is **6** instead of 12. If the second call returns 200, the workflow normally stops early. If connect fails before sending headers, server count can be lower than internal attempt counts. Metrics to measure include **per-layer attempts and actual exchanges**.

## 16. Testing with MockWebServer: actual HTTP request count is what matters

The examples below use Java 17+, JUnit 5, and `com.squareup.okhttp3:mockwebserver:4.12.0`. The test server runs over a **real loopback socket** and records requests rather than merely mocking a Java method. For OkHttp 5.x, MockWebServer packages/artifacts may differ; use the exact version and imports of your build.

### 16.1. Testing BoundedGetRetrier: 503 then 200 produces exactly two requests

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.net.URI;
import java.net.http.HttpClient;
import java.time.Duration;
import java.util.concurrent.TimeUnit;

import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;

class LayeredRetryTest {

    @Test
    void explicitGetRetryUsesTwoRequests() throws Exception {
        MockWebServer server = new MockWebServer();
        server.start();

        try {
            server.enqueue(new MockResponse()
                    .setResponseCode(503)
                    .addHeader("Retry-After", "0")
                    .setBody("busy"));
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .addHeader("Content-Type", "application/json")
                    .setBody("{\"id\":\"A-42\"}"));

            HttpClient raw = HttpClient.newBuilder()
                    .followRedirects(HttpClient.Redirect.NEVER)
                    .build();

            BoundedGetRetrier retrier = new BoundedGetRetrier(
                    raw, 3, Duration.ofSeconds(5),
                    Duration.ofSeconds(2));

            URI url = URI.create(
                    server.url("/v1/orders/A-42").toString());

            var response = retrier.get(url);
            assertEquals(200, response.statusCode());
            assertEquals("{\"id\":\"A-42\"}", response.body());
            assertEquals(2, server.getRequestCount());

            RecordedRequest first = server.takeRequest(
                    1, TimeUnit.SECONDS);
            RecordedRequest second = server.takeRequest(
                    1, TimeUnit.SECONDS);

            assertNotNull(first);
            assertNotNull(second);
            assertEquals("GET", first.getMethod());
            assertEquals("GET", second.getMethod());
            assertEquals("/v1/orders/A-42", first.getPath());
            assertEquals("/v1/orders/A-42", second.getPath());
        } finally {
            server.shutdown();
        }
    }
}
~~~

This tests status-based retries with **one explicit application retry layer**. It verifies both the final `200` response **and** that the server received two GETs. Checking only the final status would miss the earlier 503.

### 16.2. Test not retrying 400 responses

~~~java
// Inside a separate @Test with its own MockWebServer server:
server.enqueue(new MockResponse()
        .setResponseCode(400)
        .setBody("bad input"));

var response = retrier.get(
        URI.create(server.url("/bad").toString()));

assertEquals(400, response.statusCode());
assertEquals(1, server.getRequestCount());
~~~

This snippet is a **fragment** using already-initialized `server` and `retrier` variables, suitable for its own test. Because `BoundedGetRetrier` only retries 429/503, 400 returns immediately for caller handling; **do not** fix 400 errors by sending the same request more times.

### 16.3. Testing the 3 × 2 = 6 requests formula

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;

class RetryAmplificationTest {

    @Test
    void nestedLoopsProduceSixHttpRequests() throws Exception {
        MockWebServer server = new MockWebServer();
        server.start();

        try {
            for (int i = 0; i < 6; i++) {
                server.enqueue(new MockResponse()
                        .setResponseCode(503)
                        .setBody("unavailable"));
            }

            HttpClient raw = HttpClient.newBuilder()
                    .followRedirects(HttpClient.Redirect.NEVER)
                    .build();

            HttpRequest request = HttpRequest.newBuilder(
                    URI.create(server.url("/orders").toString()))
                    .GET()
                    .build();

            // Simulate resilience max 3 invocations,
            // and an inner policy max 2 attempts.
            for (int resilience = 0; resilience < 3; resilience++) {
                for (int inner = 0; inner < 2; inner++) {
                    var response = raw.send(
                            request,
                            HttpResponse.BodyHandlers.discarding());
                    assertEquals(503, response.statusCode());
                }
            }

            assertEquals(6, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }
}
~~~

This is a **negative demonstration**, not how to implement retries cleanly: the loops deliberately send all six times without deadlines/backoff to show the **consequence of independent attempt budgets**. In real operations, stop early on success and maintain one unified policy rather than two unbounded retry loops.

### 16.4. Testing early errors does not mean the server received anything

If a request hits connect refused or DNS failure before reaching the HTTP server, `getRequestCount()` can be 0 even though the client made a connection attempt. Therefore, add transport telemetry such as DNS/connect/timing and distinguish **network attempt** from **server-received HTTP request**.

## 17. Testing POST when side effect was recorded but response was lost

An essential test case is **payment-creating POST**, where the server receives the request and writes state before the response reaches the client.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Mock payment server
    participant L as Ledger/idempotency store
    C->>S: POST /payments, key=K
    S->>L: Record transaction T for K
    L-->>S: Commit OK
    S--xC: Delay/drop response, client times out
    Note over C: Outcome UNKNOWN
    C->>S: GET /payments/by-key/K
    S-->>C: SUCCEEDED, transaction=T
    Note over L: Only one side effect
~~~

Tests should separately record:

- `HTTP attempt count` (how many POSTs the server received).
- `sideEffectCount` (how many transactions were created).
- `Idempotency-Key` and payload hash per request.
- Server state after the client timed out.
- Status lookup/reconciliation results.
- Client behavior when retrying with a different key vs. the same key.

### 17.1. Dispatcher simulating idempotency and delayed response

The example below uses MockWebServer 4.12.x and JDK HttpClient. **This is an in-memory test-state demo**, not a durable production idempotency implementation.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

import okhttp3.mockwebserver.Dispatcher;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;

import org.junit.jupiter.api.Test;

class PaymentIdempotencyTest {

    @Test
    void lostResponseDoesNotUndoServerSideEffect() throws Exception {
        MockWebServer server = new MockWebServer();
        AtomicInteger effects = new AtomicInteger();
        AtomicInteger requests = new AtomicInteger();
        var ledger = new ConcurrentHashMap<String, String>();

        server.setDispatcher(new Dispatcher() {
            @Override
            public MockResponse dispatch(RecordedRequest request) {
                String key = request.getHeader("Idempotency-Key");
                if (key == null || key.isBlank()) {
                    return new MockResponse().setResponseCode(400);
                }

                String transactionId = ledger.computeIfAbsent(
                        key, ignored -> "TX-" + effects.incrementAndGet());

                MockResponse response = new MockResponse()
                        .setResponseCode(201)
                        .setBody(transactionId);
                if (requests.incrementAndGet() == 1) {
                    // Server updated ledger but holds the first response.
                    response.setHeadersDelay(800, TimeUnit.MILLISECONDS);
                }
                return response;
            }
        });

        server.start();
        try {
            HttpClient client = HttpClient.newBuilder()
                    .followRedirects(HttpClient.Redirect.NEVER)
                    .build();

            URI endpoint = URI.create(
                    server.url("/payments").toString());

            HttpRequest first = HttpRequest.newBuilder(endpoint)
                    .timeout(Duration.ofMillis(150))
                    .header("Idempotency-Key", "OP-A42")
                    .POST(HttpRequest.BodyPublishers.ofString(
                            "{\"orderId\":\"A-42\",\"amount\":1000}"))
                    .build();

            assertThrows(HttpTimeoutException.class,
                    () -> client.send(
                            first, HttpResponse.BodyHandlers.ofString()));

            // Server received and recorded even though client got no response.
            assertEquals(1, effects.get());

            HttpRequest second = HttpRequest.newBuilder(endpoint)
                    .timeout(Duration.ofSeconds(2))
                    .header("Idempotency-Key", "OP-A42")
                    .POST(HttpRequest.BodyPublishers.ofString(
                            "{\"orderId\":\"A-42\",\"amount\":1000}"))
                    .build();

            var result = client.send(
                    second, HttpResponse.BodyHandlers.ofString());

            assertEquals(201, result.statusCode());
            assertEquals("TX-1", result.body());
            assertEquals(2, requests.get());
            assertEquals(1, effects.get());
        } finally {
            server.shutdown();
        }
    }
}
~~~

**Assumption for test stability:** the server dispatches the first request and updates the ledger before the client's `150ms` expires, while response headers are delayed `800ms`. On very slow CI runners, timing can flake; rigorous tests should use a **CountDownLatch** signaling the server committed and holding the response until the test releases it, or use generous margins.

**Point proven:** there can be **two HTTP POST attempts** yet **only one side effect** when the server enforces idempotency keys properly. Without a dedup store, or if the client generates a **new key**, two side effects can occur. A `ConcurrentHashMap.computeIfAbsent` in a test does not replace transaction logs, durability, payload hashes, and production crash recovery.

## 18. The timeout/cancellation problem: never treat "call failed" as "business failed"

Suppose a client hits `HttpTimeoutException`/`SocketTimeoutException`/`WebClientRequestException` after sending a POST. The client knows **it did not receive confirmation on time**, not whether the server committed. Therefore:

~~~text
CALL_STATUS = TIMED_OUT
BUSINESS_STATUS = OUTCOME_UNKNOWN
next_step = query_by_operation_id / reconciliation / safe retry by contract
~~~

Do not write:

~~~java
try {
    paymentGateway.pay(order);
    markPaid(order);
} catch (Exception e) {
    markPaymentFailed(order); // Could be wrong when response is lost!
    paymentGateway.pay(order); // Blind retry is even more dangerous.
}
~~~

Model business boundaries explicitly (pseudocode):

~~~java
try {
    PaymentReceipt receipt = paymentGateway.payOnce(command, stableKey);
    recordSuccess(command.operationId(), receipt);
} catch (UncertainTransportFailure uncertain) {
    recordPendingVerification(command.operationId(), stableKey);
    // Query state through a workflow with clear ownership.
}
~~~

This is **domain-illustrating** code; the classes/methods are not built-in Spring APIs. Retrying after a lost response **must rely on server state outcomes or an idempotency contract**, not an exception class name alone.

### 18.1. Cancellation is not rollback either

- `OkHttp Call.cancel()`: cancels the client call/transport per implementation; **does not delete server transactions**.
- JDK `sendAsync` `CompletableFuture.cancel(...)`: may attempt to cancel the HTTP exchange, yet the server may have already processed it.
- `Mono.timeout`/Reactor cancellation: subscriber stops waiting or source cancels; does not automatically roll back the DB.
- HTTP/2 `RST_STREAM`: cancels a stream, not a business cancellation.
- Gateway `504` or Nginx `499`: a hop-level signal, not confirmation that the backend has not committed.

For true business cancellation, you need an API or business state `CANCEL_REQUESTED/CANCELLED` and server checks before commit; post-commit may require compensation.

## 19. Protecting retries with pools, concurrency, and rate limits

A retry that is safe for business correctness can still be **operationally unsafe** if it amplifies load while upstream is overloaded. Coordinate:

| Mechanism | Role | Limitations |
|---|---|---|
| Connection pool cap | Limits connections/sockets accordingly | HTTP/2 multiplexes multiple streams over one connection |
| Per-upstream bulkhead | Limits logical calls/in-flight operations | If retrying inside bulkhead, evaluate permit ordering |
| Bounded pending queue | Avoids holding unbounded waiting requests | Large pending queues still increase latency |
| Pool acquire timeout | Rejects early when connections are scarce | Does not know whether business logic is retryable |
| Rate limiter | Caps QPS/attempts to upstream | Placed outside retry may undercount physical attempts |
| Circuit breaker | Fails fast when downstream is unhealthy | Does not cure already-sent requests or roll back side effects |
| Retry budget | Caps attempts and elapsed time | Does not replace idempotency |
| Adaptive concurrency/load shedding | Relieves pressure when upstream slows | Requires consistent metrics and policies |

With three systems—Orders, Payments, Documents—separate connection/concurrency budgets by **logical dependency** so a Payments 503/retry storm cannot starve Orders' pool. A per-route cap inside a shared pool **is not always strict isolation** for other systems.

### 19.1. Do not retry immediately when the pool is saturated

When `pendingAcquire` climbs and `pool leased` hits max, immediate retries make overload worse. Instead:

1. Fail fast or wait in a very short bounded queue.
2. Cap concurrent attempts/requests per dependency.
3. Enable backoff/jitter and honor `Retry-After`.
4. Never hold connections/bodies/permits indefinitely during backoff.
5. Stop when the business deadline expires.
6. Isolate pools when critical upstreams have different risk profiles.

**Increasing `maxConnections` is not the first fix** if upstream is already slow or the client forgot to close response bodies.

## 20. Observability: count per layer

A dashboard showing `http_client_requests_total=1` while the server logs 6 attempts usually reflects **counting logical invocations**, not HTTP requests. Standardize naming:

| Metric/field | Meaning | Where to record |
|---|---|---|
| `logical_operations_total` | User/job business intents initiated | Application |
| `application_attempts_total` | Orchestration invocations | Service |
| `resilience_retry_attempts_total` | Resilience4j/Spring Retry attempts | Resilience metrics/events |
| `framework_attempts_total` | Retries in framework/client proxy | Feign/Retry operator instrumentation |
| `transport_exchanges_total` | HTTP exchanges sent by transport | HTTP engine events/tracing |
| `server_received_requests_total` | HTTP requests arriving at upstream | Gateway/server access logs |
| `business_side_effects_total` | Commits/transitions that occurred | Business service/transaction store |
| `retry_delay_seconds` | Actual backoff and Retry-After waits | Retry owner |
| `pool_pending`/`acquire_duration` | Connection pool congestion | Transport metrics |
| `outcome_unknown_total` | Operations indeterminate after lost response | Application/reconciliation |
| `retry_budget_exhausted_total` | Deadline or attempt cap stopped retry | Retry owner |

Identifiers to include:

- Stable **Operation ID** for the whole business action.
- **Attempt number** and **layer name** (application/resilience/framework/transport) per attempt.
- **Trace/span IDs** linking client, gateway, and server.
- **URI template** (`/v1/orders/{id}`), method, downstream name, and status class.
- **Never** use raw order IDs, emails, tokens, idempotency keys, or full URIs with secret queries as metric labels.

### 20.1. Each layer sees one slice of the truth

- Resilience4j knows how many times the supplier was called, not how many HTTP follow-ups transport sent underneath.
- OkHttp `EventListener` sees DNS/connect/request/response phases, not how many payment transactions committed.
- Feign `Retryer` sees `RetryableException` in Feign, not necessarily proxy/gateway retries.
- The gateway sees request counts, not application logical operation identity without correlation headers.
- Only the server database/outbox knows **real side effects**.

Good tracing correlates these sources instead of relying on a single counter.

### 20.2. Keep logs safe

Do not enable full HTTP body logging on traffic containing `Authorization`, cookies, payment data, access tokens, or PII. Retries can log payloads repeatedly, increasing exposure risk. When analyzing retries, log **method, URI template, status, exception class, elapsed time, attempt, layer, and correlation ID**; redact bodies and sensitive info per policy.

## 21. Common design mistakes

**"Retry is an HTTP client feature so just enable it by default."** Wrong. Transport lacks side-effect awareness and business deadlines.

**"Framework throwing HttpServerErrorException means it already retried."** Wrong. Mapping status to an exception is distinct from resending the request.

**"Feign core and Spring Cloud OpenFeign both retry by default."** Wrong. Spring Cloud OpenFeign typically configures `NEVER_RETRY` at the Feign layer.

**"Enable Apache retry, Resilience4j Retry, and @Retryable to be extra safe."** This can multiply requests, cause retry storms, or duplicate transactions.

**"`maxAttempts=3` always means three extra retries."** Wrong. Reactor `Retry.backoff(2, ...)` means two extra retries; Resilience4j `maxAttempts(3)` counts total attempts; check each API's semantics.

**"HTTP 503 is always retried by transport."** Wrong. Check retry strategy, status, method, exceptions/`Retry-After`, and body.

**"`IOException` proves the server never received the request."** Wrong. Response-read errors can occur after the server committed.

**"We can retry POST because the JSON body is replayable."** Repeatable does not mean idempotent.

**"`Idempotency-Key` in the header automatically solves duplicates."** The server must enforce a durable dedup contract; same key with different payload needs clear handling.

**"JDK `HttpRequest.timeout` is the deadline for the whole workflow."** It bounds one request, not multiple requests issued by service retries.

**"`Mono.timeout` only changes the return value, unrelated to cancellation."** Reactive timeouts cancel upstream, without rolling back the server.

**"`Retry-After=10s` with `deadline=2s` means sleep 2s and retry."** Wrong if the server mandates at least 10s: stop/defer rather than sending early.

**"Circuit breaker placement doesn't matter."** Wrong. Swapping Retry/CB changes metrics and the calls the breaker sees.

**"Rate limiter outside Retry always caps real HTTP QPS."** Not necessarily: one permit can cover multiple attempts inside.

**"A final 200 result proves the client is healthy."** Wrong. It may have cost multiple 503/timeout attempts beforehand.

**"Mocking an exception is enough to test retries."** Wrong. You need a real HTTP server and request counts/bodies/states to verify behavior.

**"Not closing response bodies is unrelated to retries."** Wrong. Leaks or prolonged body reads can exhaust the pool, stalling subsequent retries.

## 22. Pre-production policy checklist

- [ ] Correctly identify HTTP **logical operations** and side effects.
- [ ] Classify policies by GET/PUT/DELETE/POST/PATCH and real contracts.
- [ ] Designate **one layer owning overall** attempts and elapsed deadline.
- [ ] Audit transport automatic retries, redirects, and connection recovery.
- [ ] Audit Spring RestClient/WebClient, Feign Retryer/ErrorDecoder, Spring Retry, and Resilience4j.
- [ ] No stacked retries exceeding planned budgets.
- [ ] Know precisely whether `maxAttempts` means total or additional retries in each library.
- [ ] Filter statuses/exceptions; never retry 400/401/415/TLS trust failures.
- [ ] Retry 429/503/502/504 only when contract/idempotency permit.
- [ ] Parse/honor `Retry-After`, with backoff/jitter and deadlines.
- [ ] Every attempt's body is genuinely **replayable** and semantics remain unchanged.
- [ ] Side-effecting POSTs are protected server-side by idempotency or status queries.
- [ ] When outcome is unclear, record `OUTCOME_UNKNOWN/PENDING_VERIFICATION` instead of `FAILED`.
- [ ] Response bodies are consumed/closed; streaming/cancellation leaves no pool leaks.
- [ ] Bounded queues/concurrency/rate limits protect upstream during retry storms.
- [ ] Retries stop after caller cancellation or business deadline expiry.
- [ ] Separate metrics for logical operations, retry-layer attempts, and server-received requests.
- [ ] Tests cover 503 then 200 with request count; 400 no retry; 429 `Retry-After`.
- [ ] Tests cover nested policies verifying worst-case attempts.
- [ ] Tests cover POST commit then lost response and server idempotency.
- [ ] Tests cover multi-instance/concurrent retries and downstream quotas.
- [ ] Logs/traces mask credentials/bodies/PII and use URI templates.

## 23. Comprehensive hands-on lab

You are implementing two clients:

- **Orders:** `GET /v1/orders/{id}`, latency-sensitive, transient errors retryable.
- **Payments:** `POST /v1/payments`, creates transactions, outcome may be uncertain after timeouts.

Execute in order:

1. Diagram the four retry layers present in your architecture: transport, HTTP framework, resilience, application. List classes/configs for each layer.
2. With Apache HC5/Spring RestClient, disable automatic transport retries and use one Resilience4j Retry for GET 503. Measure actual attempt counts.
3. With WebClient, use `retrieve().bodyToMono(...)` + `retryWhen` for 503 only; place deadline outside retries and check the difference when swapping operator order.
4. Compare Feign core and Spring Cloud OpenFeign effective `Retryer` and 503 responses with/without `Retry-After`.
5. Write MockWebServer tests: 503 then 200, assert two requests; 400 then 200, assert one request.
6. Write a negative test with two loops 3 × 2; verify 6 physical HTTP attempts even though one logical operation was called once.
7. Add RateLimiter and CircuitBreaker, swap decorator ordering with Retry; explain how metrics/permits differ.
8. Design `Idempotency-Key` kept identical across POST attempts. Use a test server recording a ledger, delay the first attempt's response, and verify side effects still equal 1.
9. Try POST with a different key on each attempt, observe duplicates in an unprotected server; explain why this is a design flaw.
10. Trigger DNS errors, invalid TLS certificates, connection resets, read timeouts, 429/502/503/504; document which cases are retryable per contract.
11. Set an overall deadline shorter than the sum of per-attempt timeouts; prove no retry runs past the deadline.
12. Build a dashboard showing logical operation count, per-layer retry attempts, server request count, pool pending, committed business effects, and reconciliation outcomes.

### Self-check questions

**Question 1.** What is the main difference between transport retries and application retries?  
**Answer:** Transport focuses on network errors, sockets, and request replayability; the application understands operation IDs, idempotency, business outcomes, and overall deadlines.

**Question 2.** Does `RestClient.retrieve()` throwing an exception on 503 mean RestClient automatically retried?  
**Answer:** No. That is status-to-exception mapping; a retry policy in transport or an outer layer is required to resend.

**Question 3.** An application retries 2 times, resilience allows up to 3 attempts, and transport allows up to 2 attempts—what is the worst-case HTTP attempt count?  
**Answer:** Assuming all layers exhaust their budgets, up to `2 × 3 × 2 = 12` attempts. Actual counts depend on error types and failure points.

**Question 4.** How does `Retry.backoff(2, ...)` differ numerically from `Resilience4j.maxAttempts(3)`?  
**Answer:** Reactor configures two **additional retries**, whereas Resilience4j configures three **total attempts**; in matching conditions, both allow up to three subscriptions/invocations.

**Question 5.** Why shouldn't you automatically retry a POST when reading the response times out?  
**Answer:** The server may already have committed; you need server-supported idempotency or status lookup/reconciliation.

**Question 6.** Does a repeatable body guarantee an idempotent operation?  
**Answer:** No. You can replay identical bytes yet create two records if the server lacks deduplication.

**Question 7.** How does CircuitBreaker inside Retry differ from outside Retry?  
**Answer:** Inside sees each retry attempt; outside usually sees the aggregate outcome of the chain. Metrics and circuit thresholds differ.

**Question 8.** If `Retry-After` demands waiting longer than the deadline, what should the client do?  
**Answer:** Do not retry before the server-permitted time; stop/defer per contract and report an appropriate state.

**Question 9.** Does MockWebServer's request count count every connect attempt?  
**Answer:** No. It records HTTP requests reaching the server; TCP/DNS failures before sending HTTP may not appear in server counts.

**Question 10.** Does a logical operation eventually returning 200 mean upstream never failed?  
**Answer:** No. You must measure HTTP attempts and intermediate responses to detect prior 503s/timeouts before success.

> **Remember:** Retries must be distinguished by **owning layer**, not just library name. **Transport** understands the network, **framework** understands HTTP mapping, **resilience** manages policies and fault tolerance, and the **application** understands side effects and business state. Only enable retries when the failure is worth retrying, the body is replayable, the operation is safe/idempotent per contract, and all attempts stay within **one combined budget** measured by **actual HTTP request counts**.
