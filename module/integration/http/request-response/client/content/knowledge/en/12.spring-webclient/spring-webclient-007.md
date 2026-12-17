# ExchangeFilterFunction and Cross-Cutting Call Handling

When an application calls multiple HTTP APIs with **Spring WebClient**, several tasks repeat across almost every call: attaching correlation IDs, adding authentication credentials, observing statuses and execution times, redacting sensitive data in logs, handling network errors, and enforcing retry policies. Placing all of that logic inside every GET/POST method makes code inconsistent and hard to test.

**ExchangeFilterFunction** is the extension point for *cross-cutting concerns* in the WebClient pipeline. A filter can inspect the request, build a new request with added headers or attributes, invoke the next layer, and observe or transform the response. This lesson belongs to the **Spring WebClient** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, placing filter techniques within the goal of reliable HTTP client design: accurate URI semantics, headers, authentication, timeouts, retries, connection management, and testing network failures.

After this lesson, you will be able to:

1. Explain the exact signature, scope, and execution timing of `ExchangeFilterFunction`.
2. Create, register, and order filters, and separate filter concerns from body decoding or business logic.
3. Implement filters that attach correlation IDs, bearer tokens, and status/latency logs without blocking the event loop.
4. Distinguish when response headers arrive from when the response body finishes reading.
5. Use Reactor `Context` instead of `ThreadLocal` when carrying metadata across reactive operations.
6. Handle HTTP statuses, network errors, retries, and cancellation at the proper layer, avoiding double body consumption.
7. Test filters with a mocked `ExchangeFunction` plus integration cases for abnormal network conditions.

## 1. Where does a filter sit in a call's lifecycle?

WebClient is built atop an **ExchangeFunction** that performs the HTTP exchange. `ExchangeFilterFunction` receives the request and an `ExchangeFunction` representing the remainder of the chain:

~~~java
@FunctionalInterface
public interface ExchangeFilterFunction {
    Mono<ClientResponse> filter(
            ClientRequest request,
            ExchangeFunction next);
}
~~~

This is the core API shape, omitting default/static helper methods for readability. The types come from `org.springframework.web.reactive.function.client` and Reactor `Mono`.

A filter can perform three actions:

- **Before calling next:** read method/URI/headers; construct a new `ClientRequest` carrying added metadata, tokens, or correlation IDs.
- **Forward:** call `next.exchange(request)` to continue through remaining filters to the HTTP connector.
- **After receiving the result:** use Reactor operators to observe `ClientResponse` or handle errors emitted from lower layers.

~~~text
Caller: webClient.get().retrieve().bodyToMono(Product.class)
                            |
                            v
                   Filter A: correlation ID
                            |
                            v
                   Filter B: authentication
                            |
                            v
                   Filter C: request/response metadata
                            |
                            v
                      ExchangeFunction
                            |
                            v
                    HTTP connector / server
                            |
                    ClientResponse (status,
                         headers, body stream)
                            |
                 C -> B -> A: response returns
                            |
                            v
                 retrieve() handles status
                            |
                            v
                   bodyToMono(Product.class)
                            |
                            v
                         Subscriber
~~~

**Note on lazy execution:** building a `WebClient` or a `Mono<Product>` does not send a request. The actual HTTP call occurs when the publisher is subscribed to, typically by the Spring WebFlux framework or caller. On each independent subscription, the filter chain may execute again; never treat a filter as a function running once when WebClient is constructed.

## 2. ClientRequest, ClientResponse, and ExchangeFunction

| Object | Role | Usage inside a filter |
| --- | --- | --- |
| **ClientRequest** | Request describing method, URL, headers, cookies, attributes, and body inserter | Read metadata; construct a modified copy via `ClientRequest.from(request)` |
| **ClientResponse** | Response containing status, headers, and body consumed downstream | Inspect status/headers; leave body untouched unless genuinely owning decoding |
| **ExchangeFunction** | Function exchanging a `ClientRequest` for `Mono<ClientResponse>` | Invoke `next.exchange(...)` once per normal attempt |
| **ExchangeFilterFunction** | Wrapper function around an `ExchangeFunction` | Reusable for logging, authentication, correlation, metrics |
| **WebClient.Builder** | Registration point for filters | `filter(...)`, `filters(...)`, `exchangeFunction(...)` in tests |

`ClientRequest` follows an immutable model: do not call `request.headers().set(...)` as if it were a mutable request. Instead:

~~~java
ClientRequest updated = ClientRequest.from(request)
        .headers(headers -> headers.set("X-Request-ID", requestId))
        .build();

return next.exchange(updated);
~~~

`ClientRequest.from(request)` copies existing fields such as method, URL, body inserter, and metadata for modification. Use `headers(...)` when updating multiple headers or `header(...)` when appending values. For single-valued logical headers, `headers(h -> h.set(...))` makes replacement intent clear.

A filter only observes what lies underneath it. An error generated by `retrieve()` when checking status **after** the filter has already returned `ClientResponse` does not automatically become an error signal on `next.exchange(...)`. This distinction is crucial when placing logging and retries.

### Factory methods on ExchangeFilterFunction

Besides writing a two-argument lambda directly, the API offers convenience factories:

~~~java
ExchangeFilterFunction addClientHeader =
        ExchangeFilterFunction.ofRequestProcessor(request ->
                Mono.just(ClientRequest.from(request)
                        .headers(headers ->
                                headers.set("X-Client", "catalog-service"))
                        .build()));

ExchangeFilterFunction observeStatus =
        ExchangeFilterFunction.ofResponseProcessor(response -> {
            // Read metadata only; do not consume the response body.
            System.out.println("HTTP status: "
                    + response.statusCode().value());
            return Mono.just(response);
        });

ExchangeFilterFunction combined =
        addClientHeader.andThen(observeStatus);
~~~

- **ofRequestProcessor(...)** fits when you only need to transform the request before sending.
- **ofResponseProcessor(...)** fits for observing or adjusting the response after lower layers, while preserving body ownership.
- **andThen(...)** chains two filters in order, handy when composing shared filter packs.

These factories do not require manual subscription. Processors still return `Mono<ClientRequest>` or `Mono<ClientResponse>` as required by the API.

## 3. Registering multiple filters and understanding execution order

~~~java
import org.springframework.web.reactive.function.client.WebClient;

WebClient webClient = WebClient.builder()
        .baseUrl("https://api.example.com")
        .filter(correlationIdFilter())
        .filter(bearerAuthenticationFilter(tokenProvider))
        .filter(metadataFilter())
        .build();
~~~

The three functions above are application-defined factories; detailed examples follow below. Filters execute in registration order. Outbound, the order is **correlation -> authentication -> metadata -> HTTP**; inbound, the response returns via **metadata -> authentication -> correlation**.

When modifying an existing filter list:

~~~java
WebClient configured = WebClient.builder()
        .baseUrl("https://api.example.com")
        .filter(correlationIdFilter())
        .filters(filters -> filters.add(metadataFilter()))
        .build();
~~~

`filters(...)` grants access to the builder's filter list; reordering or removing filters here can change business behavior and observability. Once `build()` is called, the resulting `WebClient` has a fixed configuration. To derive a variant, call `webClient.mutate()` to obtain a fresh builder and build another client.

### What order makes sense?

A common ordering:

1. **Correlation/trace filter:** generates or extracts an ID so downstream filters can include it in logs.
2. **Authentication filter:** attaches credentials scoped to the intended target.
3. **Metadata/observation filter:** records method, route, status, and duration per policy.
4. **Connector:** executes network I/O.

This is not an absolute rule. If the observation filter must measure asynchronous token acquisition time too, it must wrap the auth filter. If you want to log metadata after auth headers are set, put the metadata filter inside the auth filter—yet **never log the token**. Verify actual ordering with tests, because swapping order changes runtime behavior while still compiling cleanly.

## 4. Example filter attaching correlation ID via Reactor Context

In a reactive pipeline, a request may traverse multiple threads. Do not rely on `ThreadLocal` or plain MDC to carry a request ID end-to-end, because async operators are not guaranteed to stay on the same thread. **Reactor Context** propagates metadata per subscription.

~~~java
import java.util.UUID;

import org.springframework.web.reactive.function.client.ClientRequest;
import org.springframework.web.reactive.function.client.ExchangeFilterFunction;

import reactor.core.publisher.Mono;

static ExchangeFilterFunction correlationIdFilter() {
    return (request, next) -> Mono.deferContextual(context -> {
        String id = context.getOrDefault(
                "correlationId",
                UUID.randomUUID().toString());

        ClientRequest updated = ClientRequest.from(request)
                .headers(headers ->
                        headers.set("X-Correlation-ID", id))
                .build();

        return next.exchange(updated);
    });
}
~~~

When calling the API, the orchestration layer writes the ID into Context:

~~~java
Mono<String> result = webClient.get()
        .uri("/v1/products/{id}", 42)
        .retrieve()
        .bodyToMono(String.class)
        .contextWrite(context ->
                context.put("correlationId", "req-42"));
~~~

`Mono.deferContextual(...)` reads Context **at subscription time**, so data never mixes across concurrent requests. This snippet generates a UUID if Context lacks a value. In production systems, accept correlation IDs only from trusted sources or validate format and length before placing them into headers and logs.

**Distinguishing metadata mechanisms:**

| Mechanism | Scope | When to use |
| --- | --- | --- |
| Reactor **Context** | Per subscriber/pipeline | Trace ID, security context, request ID across async hops |
| **ClientRequest.attributes()** | Metadata attached to one `ClientRequest` | Per-call settings read by filters in the same chain |
| HTTP **header** | Data sent over the wire | Correlation ID, `traceparent`, `Authorization` |
| **MDC/ThreadLocal** | Per thread | Traditional logging; requires proper automatic bridging in reactive apps |

Attributes are strictly internal data shared among components in the same pipeline; they are **not automatically sent over HTTP**. Context does not automatically turn into headers either: a filter must read Context and copy allowed values onto the request. On systems using Micrometer Tracing / OpenTelemetry, prefer standard propagation over custom incompatible trace header conventions.

## 5. Authentication filter: attaching tokens without blocking the event loop

An auth filter typically retrieves the current token and sets the `Authorization` header. When the token comes from an async provider, never call `block()` inside the filter:

~~~java
import org.springframework.web.reactive.function.client.ClientRequest;
import org.springframework.web.reactive.function.client.ExchangeFilterFunction;
import reactor.core.publisher.Mono;

// tokenProvider.accessToken() returns Mono<String> with a valid token.
static ExchangeFilterFunction bearerAuthenticationFilter(
        TokenProvider tokenProvider) {
    return (request, next) ->
            tokenProvider.accessToken()
                    .flatMap(token -> {
                        ClientRequest updated = ClientRequest.from(request)
                                .headers(headers ->
                                        headers.setBearerAuth(token))
                                .build();
                        return next.exchange(updated);
                    });
}
~~~

`TokenProvider` is an application abstraction; its implementation must handle caching, token refresh, expiration, and auth failures per contract. If the provider errors, the filter emits the error and **the HTTP request is not sent**. Never call `subscribe` inside the filter; use `flatMap` to chain token retrieval into the HTTP exchange.

### Host scope and sensitive information

A filter applies to every request made by that `WebClient`. If a `WebClient` can target multiple hosts or follow redirects to another authority, enforce which hosts are allowed to receive tokens. A clean design is dedicating one `WebClient` per API with a fixed `baseUrl`, validated inbound request URIs, and strict redirect policies.

Never log `Authorization`, `Cookie`, `Proxy-Authorization`, tokens, or bodies containing personal data. When using Spring Security OAuth2 Client, prefer official OAuth2 filters/integrations that manage authorized clients and refreshes rather than reimplementing token lifecycles inside ad-hoc filters.

### Basic authentication

To attach Basic credentials provided securely:

~~~java
ExchangeFilterFunction basicAuth = (request, next) -> {
    ClientRequest updated = ClientRequest.from(request)
            .headers(headers ->
                    headers.setBasicAuth(username, password))
            .build();
    return next.exchange(updated);
};
~~~

Basic auth merely Base64-encodes credentials; it does not encrypt secrets. Use it only over HTTPS with verified certificates and hostnames. Never hardcode usernames or passwords in source code.

Spring also provides `ExchangeFilterFunctions.basicAuthentication(username, password)` for straightforward Basic auth. Prefer library-provided mechanisms when they fit your requirements instead of duplicating credential handling.

## 6. Filter observing method, URI, status, and network errors

A useful metadata filter can record non-sensitive fields without touching the body. The example below measures elapsed time from subscription until **`ClientResponse` arrives** or the exchange fails:

~~~java
import java.util.concurrent.TimeUnit;

import org.springframework.web.reactive.function.client.ExchangeFilterFunction;
import reactor.core.publisher.Mono;

static ExchangeFilterFunction metadataFilter() {
    return (request, next) -> Mono.defer(() -> {
        long start = System.nanoTime();

        return next.exchange(request)
                .doOnNext(response -> {
                    long millis = TimeUnit.NANOSECONDS.toMillis(
                            System.nanoTime() - start);
                    // Replace with structured logger / metrics in your app.
                    System.out.printf("HTTP method=%s status=%d elapsedMs=%d%n",
                            request.method(),
                            response.statusCode().value(),
                            millis);
                })
                .doOnError(error -> {
                    // Never log raw URI/query, sensitive headers, or bodies.
                    System.err.println("HTTP exchange failed: "
                            + error.getClass().getSimpleName());
                })
                .doFinally(signal -> {
                    // Covers COMPLETE, ERROR, or CANCEL of the exchange Mono.
                    // Do not treat this as body consumption completion.
                });
    });
}
~~~

**Common pitfall:** `next.exchange(request)` emits `ClientResponse` as soon as response metadata is available. **The body has not necessarily been consumed yet.** Thus, the latency measured in the filter above approximates **time to response headers**, not full file download, JSON decoding, or disk write duration. `doFinally` on `Mono<ClientResponse>` also reflects only that Mono's lifecycle; it does not know when a downstream body publisher completes.

If you need **end-to-end** latency of a business call, measure on the publisher **after body decoding**:

~~~java
Mono<Product> call = Mono.defer(() -> {
    long start = System.nanoTime();
    return webClient.get()
            .uri("/v1/products/{id}", 42)
            .retrieve()
            .bodyToMono(Product.class)
            .doFinally(signal -> {
                long elapsedMs = TimeUnit.NANOSECONDS.toMillis(
                        System.nanoTime() - start);
                recordCallDuration(elapsedMs, signal);
            });
});
~~~

`recordCallDuration(...)` is an application instrumentation helper. For long-lived streaming `Flux` calls, separately track time-to-headers, time-to-first-item, byte count, and time-to-terminal-signal. A single overall timer for an unbounded stream is hard to interpret.

### Using official observation and tracing

Spring Framework integrates WebClient observability with **Micrometer Observation**. Configure a registry on the builder:

~~~java
WebClient client = WebClient.builder()
        .baseUrl("https://api.example.com")
        .observationRegistry(observationRegistry)
        .build();
~~~

`observationRegistry` is an `io.micrometer.observation.ObservationRegistry` supplied by the application. In Spring Boot, auto-configuration can wire observation/tracing onto container-managed `WebClient.Builder` beans. Leverage that built-in integration before writing custom filters just to emit standard HTTP metrics.

When recording metric tags, use URI templates or normalized route names. Never put dynamic IDs, queries containing user input, bearer tokens, or raw error bodies into tags, as they explode cardinality and leak data.

## 7. Why not read and log the entire body inside a filter?

Requests and responses can be single-use streams. A filter that reads the body to log it and then forwards the same `ClientResponse` to `bodyToMono(Product.class)` leaves downstream with an empty body, decode errors, or buffer leaks. On the request side, `ClientRequest.body()` is a `BodyInserter`, not an arbitrarily repeatable string.

**Avoid this buggy pattern:**

~~~java
// Wrong body lifecycle if downstream also needs to read:
ExchangeFilterFunction unsafe = (request, next) ->
        next.exchange(request)
                .flatMap(response ->
                        response.bodyToMono(String.class)
                                .doOnNext(System.out::println)
                                .thenReturn(response));
~~~

This filter consumes the body first and then passes the drained `ClientResponse` to the downstream decoder. Beyond losing data, printing raw bodies to stdout risks exposing tokens or PII.

The safe default is **logging metadata only**: method, normalized route, status, request ID, exception type, and latency. If debugging requires payload sampling, use a layer with explicit body ownership, enforce byte caps, redact sensitive fields, and reconstruct a valid response if supported. Better yet, log validated DTO data at the business layer instead of intercepting raw wire bodies.

### If a filter must consume the body

Specifically on error branches, if a filter intentionally consumes the body to construct an exception, it must return an **error signal** or build a fresh response per API rules. For example:

~~~java
ExchangeFilterFunction failOnServerError = (request, next) ->
        next.exchange(request)
                .flatMap(response -> {
                    if (response.statusCode().is5xxServerError()) {
                        return response.createException()
                                .flatMap(Mono::error);
                    }
                    return Mono.just(response);
                });
~~~

`response.createException()` consumes the error body to build `WebClientResponseException` instead of letting downstream read it again. This is an explicit choice: the filter turns 5xx responses into errors right at the exchange layer. Never apply this blindly to APIs where 5xx carries specialized semantics or when upper layers inspect status codes directly.

When you only inspect status for metrics, **pass `ClientResponse` through unchanged**. When intentionally discarding an unused body in custom-managed paths, call an appropriate release API such as `response.releaseBody()` and ensure cancellation propagates.

## 8. Where to handle HTTP statuses: filter, retrieve, or exchangeToMono?

WebClient offers multiple places to interpret responses; choose based on how widely the policy applies.

| Handling point | When appropriate | Caveats / warnings |
| --- | --- | --- |
| **Filter** | Policy shared across many endpoints, e.g., adding headers, status metrics, standardized error interception | Easily affects endpoints with different contracts; must manage body ownership |
| **retrieve().onStatus(...)** | Mapping HTTP statuses per endpoint contract | Tied to body decoding; easy to tailor per API |
| **exchangeToMono()/exchangeToFlux()** | Logic needing status/headers before deciding how to decode | Callback is responsible for specifying body handling |
| **onErrorResume/onErrorMap** | Reactive error handling after status or transport fails | Must distinguish `WebClientResponseException` from `WebClientRequestException` |

Per-endpoint status example:

~~~java
Mono<Product> product = webClient.get()
        .uri("/v1/products/{id}", 42)
        .retrieve()
        .onStatus(status -> status.value() == 404,
                response -> response.createException()
                        .map(error -> new ProductNotFoundException(
                                "Product not found", error)))
        .bodyToMono(Product.class);
~~~

`ProductNotFoundException` is an application error type. `createException()` consumes the error body per WebClient policy and preserves status and headers. When a status does not match the predicate, `retrieve()` falls back to default handling for remaining 4xx/5xx codes.

Another option is branching on status before picking a body decoder:

~~~java
Mono<Product> product = webClient.get()
        .uri("/v1/products/{id}", 42)
        .exchangeToMono(response -> {
            if (response.statusCode().value() == 404) {
                return response.releaseBody()
                        .then(Mono.<Product>empty());
            }
            if (response.statusCode().is2xxSuccessful()) {
                return response.bodyToMono(Product.class);
            }
            return response.createException().flatMap(Mono::error);
        });
~~~

In `exchangeToMono`, unconsumed body content is released according to the lifecycle of the publisher returned by the callback. The example explicitly calls `releaseBody()` when 404 maps to empty. Never leak `ClientResponse` outside the callback to read arbitrarily after the exchange lifecycle ends.

**Remember:** `retrieve()` normally turns HTTP 4xx/5xx into `WebClientResponseException`. Connection failures or TLS handshake errors become **`WebClientRequestException`** with no HTTP status. A filter using `next.exchange(request).doOnError(...)` sees transport errors, yet will not automatically see exceptions created later by `retrieve()`.

## 9. Retries and timeouts: which layer should own them?

An `ExchangeFilterFunction` can apply Reactor retry operators, yet think carefully before adding blanket retries to all requests.

**Two common misconceptions:**

1. `next.exchange(request).retryWhen(...)` retries only when the exchange Mono emits **`onError`**. A normal HTTP 503 response still arrives as **`onNext(ClientResponse)`**, so that operator will not retry 503 automatically.
2. Automatically retrying every POST/PATCH on timeout can duplicate transactions because the server may have received and processed the request before the client lost the response.

Example GET retrying only two transient statuses after `retrieve()` turns them into exceptions:

~~~java
import java.time.Duration;

import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.util.retry.Retry;

Mono<Product> product = webClient.get()
        .uri("/v1/products/{id}", 42)
        .retrieve()
        .bodyToMono(Product.class)
        .retryWhen(Retry.backoff(2, Duration.ofMillis(200))
                .maxBackoff(Duration.ofSeconds(2))
                .jitter(0.5)
                .filter(error ->
                        error instanceof WebClientResponseException responseError
                                && (responseError.getStatusCode().value() == 429
                                    || responseError.getStatusCode().value() == 503)));
~~~

This is an **illustrative policy for GET**, retrying only HTTP 429 or 503. Production systems must also account for `Retry-After` (seconds or HTTP-date), overall deadline limits, concurrent request caps, retry budgets, and clearly transient transport faults. Never retry every `WebClientRequestException`: TLS certificate errors or misconfigured proxies rarely resolve on immediate retry.

### HTTP transport timeouts and logical operation deadlines

With Reactor Netty, timeouts can be set on the connector:

~~~java
import java.time.Duration;
import io.netty.channel.ChannelOption;
import reactor.netty.http.client.HttpClient;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;

HttpClient netty = HttpClient.create()
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 3000)
        .responseTimeout(Duration.ofSeconds(5));

WebClient timedClient = WebClient.builder()
        .clientConnector(new ReactorClientHttpConnector(netty))
        .build();
~~~

For a Mono returning a DTO, the orchestration layer can enforce an overall deadline with `timeout(Duration)`; when retrying multiple times, pay attention to **`timeout` placement**:

~~~java
Mono<Product> bounded = timedClient.get()
        .uri("https://api.example.com/v1/products/42")
        .retrieve()
        .bodyToMono(Product.class)
        .retryWhen(Retry.backoff(2, Duration.ofMillis(200))
                .filter(error -> isTransient(error)))
        .timeout(Duration.ofSeconds(8)); // Covers all attempts and backoff.
~~~

`isTransient(error)` is an application-defined policy excluding permanent errors. Placing `timeout()` **outside** retry bounds the entire chain until the Mono emits; placing it **before** retry bounds only each individual attempt, stretching total elapsed time. Streaming operations require dedicated idle timeouts, lifetimes, and cancellation policies.

## 10. Cancellation, backpressure, and body release

In a reactive pipeline, downstream can cancel due to client disconnect, deadline expiration, page navigation, or an operator no longer needing items. A filter must never call `subscribe()` in a way that detaches HTTP work from the caller's lifecycle.

In standard filters, return the publisher produced by `next.exchange(...)` composed with `flatMap`, `doOnNext`, `doOnError`, `doFinally`, or equivalent operators. When the subscriber cancels, cancellation propagates back to the connector so it stops reading and frees resources.

### Body reminders

- `ClientResponse` can arrive before the response body finishes reading.
- Use `bodyToMono(Dto.class)` or `bodyToFlux(Dto.class)` so standard decoders manage typed parsing.
- Never call `collectList()` on infinite or huge `Flux` streams; it destroys streaming benefits and risks heap exhaustion.
- When touching raw `DataBuffer` instances directly, honor ownership and release on completion, error, and cancellation. Otherwise, rely on standard framework decoders.
- Never retain responses or `DataBuffer`s in a global cache to re-read after the exchange ends.
- When retrying, ensure the prior attempt's response is properly consumed, released, or cancelled before issuing the next attempt.

Filters inspecting request bodies require even greater care: **`BodyInserter`** may wrap a non-replayable publisher. Reading a request body for logging or request signing requires a dedicated body-encoding layer with bounded buffers or streaming signing; never subscribe to the body publisher manually inside a filter.

## 11. Scoping filters by responsibility and limiting sharing

A shared `WebClient` should carry configuration applicable uniformly to one service:

~~~text
CatalogApiClient
  |
  +-- WebClient (baseUrl catalog.example)
        |
        +-- correlationIdFilter
        +-- catalogAuthenticationFilter
        +-- metadataFilter
        +-- Reactor Netty connector

PaymentApiClient
  |
  +-- WebClient (baseUrl payment.example)
        |
        +-- correlationIdFilter
        +-- paymentAuthenticationFilter
        +-- metadataFilter
        +-- Reactor Netty connector
~~~

You can reuse **stateless filter factories** across services, yet never blindly share credential providers, cookie stores, or per-tenant tokens. Filters should be near-pure functions relying on injected dependencies, never storing current-request state in shared mutable fields. Avoid creating a new `WebClient` per request when the connector is designed to reuse a connection pool.

Separate responsibilities clearly:

- **Shared filters:** correlation, tracing, safe metadata logging, host-scoped auth policies.
- **Client methods:** URI, method, DTOs, 404/409/422 mapping, idempotency, and endpoint business errors.
- **Connector/transport:** DNS, pooling, TLS, proxy, connect timeout, response timeout.
- **Orchestration layer:** overall deadlines, retry budgets, circuit breakers, concurrency caps, and reconciliation for undetermined outcomes.

Misplacing layers causes stacked behaviors: a retry filter retries 503, the client method retries `WebClientResponseException`, and a circuit breaker retries again—multiplying requests exponentially. Verify actual request counts using mock servers or metrics.

## 12. Testing filters with a mocked ExchangeFunction

You do not need a real HTTP server just to verify whether a filter sets headers properly or whether the chain executes. `WebClient.Builder.exchangeFunction(...)` replaces the connector with a fake `ExchangeFunction`.

Example using JUnit 5 and Reactor Test to test correlation ID propagation:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.ClientRequest;
import org.springframework.web.reactive.function.client.ClientResponse;
import org.springframework.web.reactive.function.client.ExchangeFilterFunction;
import org.springframework.web.reactive.function.client.ExchangeFunction;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;
import reactor.util.context.Context;

class CorrelationIdFilterTest {
    @Test
    void forwardsCorrelationIdFromReactorContext() {
        ExchangeFunction fakeExchange = request -> {
            assertEquals("req-42",
                    request.headers().getFirst("X-Correlation-ID"));

            return Mono.just(ClientResponse.create(HttpStatus.OK)
                    .header(HttpHeaders.CONTENT_TYPE, MediaType.TEXT_PLAIN_VALUE)
                    .body("ok")
                    .build());
        };

        WebClient client = WebClient.builder()
                .exchangeFunction(fakeExchange)
                .filter(correlationIdFilter())
                .build();

        Mono<String> call = client.get()
                .uri("https://api.example.test/health")
                .retrieve()
                .bodyToMono(String.class)
                .contextWrite(Context.of("correlationId", "req-42"));

        StepVerifier.create(call)
                .expectNext("ok")
                .verifyComplete();
    }

    private static ExchangeFilterFunction correlationIdFilter() {
        return (request, next) -> Mono.deferContextual(context -> {
            String id = context.getOrDefault(
                    "correlationId", UUID.randomUUID().toString());
            ClientRequest updated = ClientRequest.from(request)
                    .headers(headers ->
                            headers.set("X-Correlation-ID", id))
                    .build();
            return next.exchange(updated);
        });
    }
}
~~~

This example runs in any project declaring Spring WebFlux, JUnit 5, and `reactor-test`. It verifies that the header reaches the `ExchangeFunction`, without simulating real network behavior.

### What to test at filter level vs. integration level?

| Scenario | Appropriate test level | Expectation |
| --- | --- | --- |
| Correlation ID from Context | Unit with fake `ExchangeFunction` | Correct header, no cross-subscription leakage |
| Filter ordering | Unit with recording filters | Exact outbound request and inbound response order |
| Valid token and token provider error | Unit, mocked publisher | Token placed in header; provider failure stops HTTP send |
| No `Authorization` or cookie logging | Unit with inspected logger/metrics | Sensitive values never appear |
| Metadata-only logging filter | Unit with mock response body | Downstream still reads body exactly once |
| GET 404/503 | Unit or mock HTTP server | `retrieve`/handler classifies HTTP statuses accurately |
| DNS, timeout, TLS, or proxy | Integration with controlled server/proxy | `WebClientRequestException` / cancellation handled |
| 429 with `Retry-After` | Integration + virtual time where suitable | Retries stay within deadline and attempt budget |
| POST processed then response lost | Business integration test | Retries do not duplicate transactions |
| Large or truncated body | Integration test | No buffer/connection leaks or unbounded buffering |
| Subscriber cancels mid-stream | Reactive/transport test | Upstream cancelled and resources released |

For time-based retries, `StepVerifier.withVirtualTime` can test Reactor operators you control without real-time waiting. Kernel-level TCP/TLS timeouts and reconnects still require integration tests against real connectors, because a fake `ExchangeFunction` does not simulate sockets.

## 13. Common mistakes and fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Calling `subscribe()` inside a filter | Breaks cancellation/error propagation; can send duplicate requests | Return the publisher from `next.exchange(...)` |
| Calling `block()` to fetch a token | Blocks the event loop and can raise runtime errors | Return `Mono` from token provider and compose via `flatMap` |
| Using `ThreadLocal` for request IDs | Context is lost across thread switches | Use Reactor Context or an official tracing bridge |
| Reading the body in a filter just to log | Downstream receives an empty/consumed body | Log metadata, or use bounded buffers and proper body reconstruction |
| Measuring `doFinally` on the exchange Mono as end-to-end latency | Body may still be unread | Measure after `bodyToMono`/`Flux` or use standard observation |
| Filter retrying all 5xx statuses | Can duplicate POSTs and amplify overload | Retry by method, status, idempotency, and deadline |
| Expecting `retryWhen` on `next.exchange` to retry HTTP 503 | HTTP 503 is normally an `onNext` `ClientResponse` | Convert status to error at the proper layer before retrying |
| Sharing an authenticated WebClient across arbitrary hosts | Tokens can leak to unintended targets | Scope client/credentials per service; restrict redirects |
| Storing per-request state in a singleton filter field | Race conditions and cross-user context leaks | Use local variables, `ClientRequest` attributes, or Reactor Context |
| Putting full URIs into metric tags | Cardinality explosion and query exposure | Use route templates or normalized operation names |
| Reimplementing built-in observation/metrics | Duplicate counts and inconsistent metrics | Use Micrometer Observation where supported |

## 14. Production filter design checklist

1. **Scope:** Which endpoints does this filter cover—one service or multiple?
2. **Order:** Have request/response ordering been tested with multiple stacked filters?
3. **Laziness:** Do dynamic operations (tokens, IDs, timing start) happen at subscription time rather than assembly time?
4. **Asynchrony:** Does the filter avoid `block()`/`subscribe()` and compose via `flatMap`/`defer`?
5. **Context:** Does per-request state live in Reactor Context/attributes instead of mutable fields or raw `ThreadLocal`?
6. **Authentication:** Are tokens, cookies, and sensitive headers restricted to valid authorities and redacted from logs?
7. **Body:** Does the filter let downstream consume the body once and release resources on error/cancellation?
8. **Errors:** Are 4xx/5xx statuses distinguished from network and decode errors, with clear exception-creation boundaries?
9. **Retries:** Are operations idempotent, capped by attempt count/deadline, and aware of `Retry-After`?
10. **Observability:** Are time-to-headers and full body completion separated?
11. **Timeouts:** Are connect, response, and overall deadline budgets set at the right layers?
12. **Tests:** Do tests cover token failures, error responses, redirects, cancellation, and body streaming?

### Self-check questions

1. What return type must `ExchangeFilterFunction.filter(request, next)` produce, and which method continues the pipeline?
2. If filters A, B, and C are registered in order, in what order do requests go out and responses return?
3. Why is `Mono.deferContextual` preferable to `ThreadLocal` when attaching correlation IDs?
4. When `next.exchange(...)` emits a `ClientResponse`, has the response body already been decoded into a DTO?
5. Why can a filter calling `response.bodyToMono(String.class)` and returning the same `ClientResponse` break downstream?
6. A GET receives HTTP 503. Does `next.exchange(request).retryWhen(...)` automatically retry 503? Why or why not?
7. How do `retrieve().bodyToMono(Product.class)` and `exchangeToMono(...)` differ in status/body handling responsibility?
8. If a filter uses `doFinally` to measure latency, which stage does that measurement represent?
9. Why should you never call `subscribe()` inside an authentication filter?
10. When a payment POST loses connection after sending its body, what must a retry mechanism rely on to resend safely?

**Suggested answers:** (1) `Mono<ClientResponse>` and `next.exchange(request)`. (2) Outbound A -> B -> C; inbound C -> B -> A. (3) Reactor Context travels with the subscriber independently of threads. (4) Not necessarily; `ClientResponse` initially exposes status and headers. (5) The body is a single-consumption stream. (6) No; 503 is `onNext(ClientResponse)` unless explicitly turned into `onError`. (7) `retrieve` applies default status handlers, whereas `exchangeToMono` lets the callback pick decoding paths by status. (8) The exchange Mono's lifecycle—roughly until response metadata arrives, not necessarily body completion. (9) Manual subscription detaches the request from the caller's pipeline, breaking error/cancellation propagation. (10) Only on server-guaranteed idempotency or transaction reconciliation.

## References

- [Spring Framework — WebClient Filters](https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-filter.html): `ExchangeFilterFunction`, filter registration, and response handling.
- [Spring Framework — WebClient retrieve()](https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-retrieve.html): status handlers, body conversion, and HTTP errors.
- [Spring Framework — WebClient exchange()](https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-exchange.html): `exchangeToMono`, `exchangeToFlux`, and `ClientResponse` lifecycle.
- [Spring Framework — WebClient Configuration](https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-builder.html): client builder, connector, codecs, observation.
- [Reactor — Context](https://projectreactor.io/docs/core/release/reference/advancedFeatures/context.html): subscriber-bound context propagation.
- [Reactor — Handling Errors](https://projectreactor.io/docs/core/release/reference/coreFeatures/error-handling.html): `onErrorMap`, `onErrorResume`, and error signal rules.

**Key takeaway:** `ExchangeFilterFunction` is well suited for injecting and observing metadata across WebClient calls. Because it operates inside a lazy reactive pipeline, preserve body ownership, context propagation, and cancellation semantics. Using filters for shared cross-cutting policies while letting per-endpoint clients govern business errors makes HTTP clients far easier to test, observe, and operate reliably.
