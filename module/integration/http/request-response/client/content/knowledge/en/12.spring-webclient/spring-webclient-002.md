# Mono, Flux, and When Subscription Triggers a Request

> **Chapter:** Spring WebClient  
> **Module:** `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` — Designing reliable HTTP clients for service-integration applications, from URIs, headers, methods, and responses to authentication, timeouts, retries, connection management, observability, and testing abnormal network scenarios.  
> **Scope:** Spring `WebClient`, Project Reactor `Mono`/`Flux`, and HTTP exchanges using Reactor Netty or an appropriate connector. Java examples target Spring Framework 6.x, Reactor 3.x, and JDK 17+; verify API signatures if your project runs a different library line.

## 1. Does a line of WebClient code already send an HTTP request?

Look at these two snippets:

```java
Mono<String> result = webClient.get()
        .uri("/v1/products/42")
        .retrieve()
        .bodyToMono(String.class);

System.out.println("Mono created");
```

And:

```java
String body = result.block();
System.out.println("Body received: " + body);
```

In typical WebClient usage, **the first snippet mostly describes an asynchronous computation; no network request has been sent yet**. Only at `block()` in the second snippet is a **subscription** created, causing the computation to run and WebClient to execute the HTTP exchange. This differs from reading synchronous `RestTemplate.getForObject(...)` or `RestClient.retrieve().body(...)` code.

A common mistake is writing:

```java
public void sendNotification(Notification dto) {
    webClient.post()
            .uri("/notifications")
            .bodyValue(dto)
            .retrieve()
            .bodyToMono(Void.class);
    // Nobody subscribes -> the HTTP call normally never executes.
}
```

Even though `sendNotification` finishes without throwing an exception, that **does not prove** the notification was sent. Conversely, if you subscribe twice to the same cold pipeline, **two HTTP requests** may be emitted.

That is the core theme of this lesson: **`Mono` and `Flux` are not data already in hand; they are publishers with a contract defining when and how execution occurs.**

After this lesson, you will be able to:

1. Distinguish **assembly time**, **subscription time**, and **signal time** in WebClient.
2. Explain `Mono` (0–1 value) and `Flux` (0–N values), including empty bodies and streaming data.
3. Know when `subscribe()`, `block()`, `StepVerifier`, or Spring WebFlux triggers an HTTP request.
4. Avoid duplicate requests caused by multiple subscriptions, `retry`, `repeat`, `zip`, or improper code structure.
5. Combine WebClient properly with HTTP errors, timeouts, cancellation, backpressure, auth, and idempotency.
6. Write tests verifying **that requests actually appear on the wire**, not merely that a `Mono` object was created.

## 2. Three foundational concepts: Publisher, Subscriber, Subscription

Project Reactor implements Reactive Streams:

| Concept | Meaning | WebClient example |
| --- | --- | --- |
| `Publisher<T>` | Source capable of emitting signals when subscribed to | `Mono<ProductDto>` or `Flux<ItemDto>` |
| `Subscriber<T>` | Consumer registering to receive signals and controlling demand | WebFlux framework, `StepVerifier`, callback via `subscribe` |
| `Subscription` | Link allowing data requests and cancellation | Created on `subscribe()` or by the framework |
| `onNext(T)` | Signal carrying a data item | A DTO, an event line |
| `onComplete()` | Normal completion | Body fully processed; may have emitted zero values |
| `onError(Throwable)` | Termination due to failure | HTTP 503 mapped to an exception by WebClient, or TCP/TLS error |

In Reactive Streams, `onError` and `onComplete` are **terminal signals**; no `onNext` follows them within the same subscription.

### 2.1. Mono: zero or one result

A `Mono<T>` can:

- Emit **one** `onNext(value)` followed by `onComplete`.
- Emit only `onComplete`, meaning **no value**.
- Emit `onError(error)`.
- Emit nothing yet if the source stalls, unless appropriate timeout/cancellation applies.

Examples:

```java
Mono<String> one = Mono.just("ready");
Mono<String> empty = Mono.empty();
Mono<String> failed = Mono.error(
        new IllegalStateException("not ready"));
```

An HTTP `204 No Content` response decoded with `bodyToMono(ProductDto.class)` typically produces an **empty-completing Mono**. That differs from `Mono.just(new ProductDto(...))` and from `Mono.error(...)`. Never assume "Mono emits no DTO means HTTP 404", since the response could be 204 or a bodyless 200 by contract.

### 2.2. Flux: multiple results, potentially long-lived

`Flux<T>` emits 0, 1, or many `onNext` signals before completion or error. It fits:

- Lists of multiple elements created from local data.
- HTTP bodies representing a stream of elements supported by a decoder, such as NDJSON.
- Server-Sent Events (SSE) when endpoint and media type match.
- Sequences of multiple requests (when code uses operators such as `concatMap`/`flatMap`).

`Flux` **does not by itself prove the server is streaming item by item**. If the upstream returns a large JSON array, the decoder or transport may read and buffer according to codec mechanics. True streaming requires an appropriate **media type, framing, decoder, and memory limit** contract.

### 2.3. Mono or Flux does not dictate the number of HTTP calls

The number of data signals **does not equal** the number of HTTP requests:

| Publisher | How many HTTP exchanges per subscription typically? | Why |
| --- | --- | --- |
| `bodyToMono(Product.class)` from a GET | One exchange | Receives one response, decodes at most one DTO |
| `bodyToFlux(Event.class)` from an SSE endpoint | One long-lived exchange | One response stream emits many events |
| `Flux.fromIterable(ids).flatMap(id -> fetch(id))` | Multiple exchanges | Each id triggers a separate HTTP call |
| `Mono.zip(callA, callB)` | Two exchanges | Subscribes to two independent sources |
| `oneCall.retry(2)` | Up to three attempts | Retry **resubscribes** to the source on error |
| `oneCall.cache()` | Typically one upstream subscription for multiple subscribers during cache lifetime | Shares/caches signals per operator semantics |

These numbers describe **typical pipelines**. Redirects, authentication challenges, internal transport retries, or gateway policies can cause **multiple network attempts** within one logical HTTP call. Measure against a real server or proxy.

## 3. Three phases: assembly, subscription, signal

### 3.1. Assembly time: building the work description

```java
Mono<ProductDto> publisher = webClient.get()
        .uri("/v1/products/{id}", "42")
        .retrieve()
        .bodyToMono(ProductDto.class);
```

At **assembly time**, Java constructs the pipeline and may run synchronous work such as building the URI, validating arguments, or evaluating caller expressions while building the request spec. **It does not mean every expression here is deferred until subscription.** For instance, calling `tokenStore.currentToken()` directly while constructing a header runs immediately.

### 3.2. Subscription time: someone actually wants the result

```java
publisher.subscribe(
        item -> System.out.println(item.id()),
        error -> System.err.println(error.getClass().getSimpleName()),
        () -> System.out.println("Completed"));
```

When `subscribe` is called, the cold pipeline begins executing and WebClient initiates sending the HTTP request through the connector. Sending **need not finish on that calling line**: DNS, TCP/TLS, proxy, request body, response body, and schedulers may proceed asynchronously.

### 3.3. Signal time: receiving data, error, or completion

After subscription, the caller receives one of the following signal sequences:

```text
Mono returning a DTO:
  subscribe -> HTTP exchange -> onNext(ProductDto) -> onComplete

Empty Mono (e.g., 204):
  subscribe -> HTTP exchange -> onComplete

Error Mono (e.g., 503 via retrieve):
  subscribe -> HTTP exchange -> onError(WebClientResponseException)

SSE Flux:
  subscribe -> HTTP exchange -> onNext(event1) -> onNext(event2) ...
  (may remain open for a long time until cancelled or errored)
```

**Do not conclude "the server finished processing" merely because a status-GET `onComplete` fired**: an HTTP GET can complete with body `{"state":"RUNNING"}` while the business job is still running. Likewise, a `Mono` completing after a `202 Accepted` response only proves the **job submission** step was acknowledged.

### 3.4. Timeline diagram

```mermaid
sequenceDiagram
    autonumber
    participant App as Application
    participant M as Mono / Flux pipeline
    participant W as WebClient connector
    participant API as Target API
    App->>M: Build publisher: get().retrieve().bodyToMono(...)
    Note over M,API: Usually no network request at assembly time
    App->>M: subscribe() / block() / framework subscribe
    M->>W: Execute on subscription
    W->>API: HTTP GET /products/42
    API-->>W: 200 + JSON
    W-->>M: Decode ProductDto
    M-->>App: onNext(ProductDto)
    M-->>App: onComplete()
```

## 4. "Cold Publisher": each subscription can send a new request

A conventionally constructed WebClient pipeline is **cold**: work is performed when a subscriber registers, and **each independent subscription can execute a new HTTP exchange**.

```java
Mono<String> product = webClient.get()
        .uri("/v1/products/42")
        .retrieve()
        .bodyToMono(String.class);

String first = product.block();  // Subscription #1: sends HTTP GET
String second = product.block(); // Subscription #2: sends HTTP GET again
```

Do not assume `product` "holds the first response" after the first `block()`. A `Mono` represents a pipeline. To store results, use appropriate state or caching with a well-understood lifecycle.

### 4.1. One publisher, multiple subscribers

```java
Mono<String> pipeline = webClient.get()
        .uri("/v1/config")
        .retrieve()
        .bodyToMono(String.class);

pipeline.subscribe(System.out::println);
pipeline.subscribe(System.out::println);
```

In normal usage, this creates **two subscriptions** and can trigger **two GETs**. They may run nearly concurrently. If the endpoint requires auth, each request needs a valid token; if the server meters quota per request, quota is consumed twice.

A more dangerous case:

```java
Mono<Void> createOrder = webClient.post()
        .uri("/v1/orders")
        .bodyValue(order)
        .retrieve()
        .bodyToMono(Void.class);

createOrder.subscribe();
createOrder.subscribe();
```

If the order-creation API lacks idempotency, two subscriptions can create **two orders**. Coldness is useful for composition, but must be accounted for whenever a pipeline has **side effects**.

### 4.2. Cold vs. hot

| Source type | Start timing | What each subscriber sees | Example |
| --- | --- | --- | --- |
| **Cold** | When a subscriber registers | Typically runs the source from the start | `WebClient...bodyToMono`, `Flux.defer(...)` |
| **Hot** | May emit signals independently of subscribers | Late subscribers may miss earlier data | Event source using `Sinks` or external hot source |
| **Cached/replayed** | Driven by operator and first subscription | May share prior results | `Mono.cache()` |

These are **publisher semantics**, not automatic properties of HTTP requests. The same WebClient endpoint can become a cached/shared source via operators, provided you understand cache invalidation, security scope, and lifetime.

## 5. When does subscription actually happen?

### 5.1. Calling subscribe directly

```java
Disposable handle = publisher.subscribe(
        value -> logResult(value),
        error -> handleError(error));

// handle.dispose() can cancel the subscription if still active.
```

`Disposable` belongs to Reactor; `logResult` and `handleError` are application callbacks. Calling `subscribe` directly is typically reserved for **boundaries that actively own the work** (such as a component with a lifecycle and completion/cancellation handling). Do not scatter `subscribe()` calls inside services and abandon errors and results.

### 5.2. Calling block

```java
ProductDto product = publisher.block();
```

`block()` **creates a subscription** and waits for the terminal signal synchronously. It is only appropriate at imperative boundaries allowed to block threads, such as a CLI tool or a synchronous adapter with an explicit timeout budget. **Never call `block()` on a Reactor Netty event-loop or thread marked non-blocking**: it can throw an error or stall the entire reactive runtime.

Each `block()` call creates a new subscription. `block(Duration)` bounds the wait time, but does not make a multi-call workflow atomic or handle retries by itself.

### 5.3. The WebFlux framework is the final subscriber

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
public class ProductController {
    private final CatalogGateway gateway;

    public ProductController(CatalogGateway gateway) {
        this.gateway = gateway;
    }

    @GetMapping("/products/{id}")
    public Mono<ProductDto> product(@PathVariable String id) {
        return gateway.findById(id);
    }
}
```

In a **Spring WebFlux** application, the framework subscribes to the returned publisher to write the HTTP response to the caller. The controller **does not need** and **must not** call `subscribe()` itself just to "make sure the API is called".

Anti-pattern:

```java
@GetMapping("/unsafe/{id}")
public Mono<ProductDto> unsafe(@PathVariable String id) {
    Mono<ProductDto> pending = gateway.findById(id);
    pending.subscribe(); // HTTP call A, result/errors discarded.
    return pending;      // Framework subscribes next -> HTTP call B.
}
```

The result can be **two upstream requests** for a single browser request to the controller. This is a common coordination bug when transitioning from imperative to reactive style.

### 5.4. StepVerifier also subscribes

```java
StepVerifier.create(gateway.findById("42"))
        .assertNext(p -> assertEquals("42", p.id()))
        .verifyComplete();
```

`StepVerifier` from `reactor-test` creates a subscription during testing. Merely writing `StepVerifier.create(mono)` does not run the test; terminal `verify...` methods trigger the actual verification.

## 6. WebClient: where is the exchange defined versus sent?

```java
WebClient api = WebClient.builder()
        .baseUrl("https://catalog.example.test")
        .build();

Mono<ProductDto> result = api.get()
        .uri("/v1/products/{id}", "42")
        .accept(MediaType.APPLICATION_JSON)
        .retrieve()
        .bodyToMono(ProductDto.class);
```

Components:

| API | Role | Effect at call time |
| --- | --- | --- |
| `WebClient.builder()` / `build()` | Creates client and connector configuration | May initialize resources, does not mean sending an API request |
| `get()` / `post()` | Selects HTTP method | Builds request spec |
| `uri(...)` | Selects URI/template variables | May resolve/encode URI when creating spec |
| `header(...)` / `headers(...)` | Sets request headers | Expressions computing header values may run **immediately at assembly** |
| `retrieve()` | Prepares response handling, including default status handling | Does not turn the exchange into a network call by itself |
| `bodyToMono(...)` | Creates publisher to decode body | HTTP exchange executes when publisher is subscribed |
| `bodyToFlux(...)` | Creates publisher for multiple items | Reads according to media type and codec streaming/framing |
| `exchangeToMono(...)` / `exchangeToFlux(...)` | Chooses response handling based on status/headers | Callback is invoked when response arrives during subscribed exchange |

In particular, **do not confuse "no HTTP request has been sent yet" with "no code has run"**. Java expressions placed outside lazy operators like `Mono.defer` execute when assembling the pipeline.

## 7. Traps around when access tokens and correlation IDs are read

### 7.1. Token "frozen" at assembly time

```java
String token = tokenProvider.currentToken(); // Runs IMMEDIATELY.

Mono<ProductDto> pending = webClient.get()
        .uri("/v1/products/42")
        .header("Authorization", "Bearer " + token)
        .retrieve()
        .bodyToMono(ProductDto.class);

// Subscribed minutes later; the token may already be expired.
```

The issue is not WebClient sending early; the issue is **the application reading credentials too early**. The token may refresh during the wait while the publisher still holds the old value passed into the request spec.

### 7.2. Mono.defer to build the request at subscription time

```java
public Mono<ProductDto> getProduct(String id) {
    return Mono.defer(() -> webClient.get()
            .uri("/v1/products/{id}", id)
            .headers(h -> h.setBearerAuth(tokenProvider.currentToken()))
            .retrieve()
            .bodyToMono(ProductDto.class));
}
```

`tokenProvider.currentToken()` is now read **on each subscription**, not when `getProduct` is called. This reduces stale tokens, though it does not by itself solve:

- The token provider needing a network call to refresh.
- Multiple concurrent subscriptions triggering simultaneous refreshes.
- Restricting the header to the right host, audience, and tenant.
- Not blocking the event loop inside `currentToken()`.

If obtaining a token is asynchronous, **compose** instead of calling a blocking function inside `defer`:

```java
public Mono<ProductDto> getProductWithAsyncToken(String id) {
    return tokenProvider.tokenMono()
            .flatMap(token -> webClient.get()
                    .uri("/v1/products/{id}", id)
                    .headers(h -> h.setBearerAuth(token))
                    .retrieve()
                    .bodyToMono(ProductDto.class));
}
```

In this example, `tokenProvider.tokenMono()` is a hypothetical application API that must share token-management and principal-scoped refresh logic. `flatMap` chains token retrieval to the request without manual `subscribe` calls.

### 7.3. Reactor Context and per-invocation data

In a reactive pipeline, `ThreadLocal` does not automatically preserve correlation or tenant context across thread switches. Reactor provides **`Context`**, attached to a subscription.

```java
public Mono<String> fetchWithCorrelation(String id) {
    return Mono.deferContextual(context -> {
        String correlationId =
                context.getOrDefault("correlationId", "generated-if-absent");
        return webClient.get()
                .uri("/v1/products/{id}", id)
                .header("X-Correlation-ID", correlationId)
                .retrieve()
                .bodyToMono(String.class);
    });
}

Mono<String> operation = fetchWithCorrelation("42")
        .contextWrite(ctx -> ctx.put("correlationId", "req-42"));
```

This example illustrates **subscription-scoped** data. In production, validate/bound correlation IDs and use standard tracing propagation (such as W3C Trace Context via configured observability tools). Do **not** use a correlation ID as a substitute for authentication, nor trust a caller-supplied tenant header as an authorization source.

## 8. bodyToMono: one HTTP response, at most one object

### 8.1. JSON GET

```java
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public record ProductDto(String id, String name) {}

public final class CatalogGateway {
    private final WebClient api;

    public CatalogGateway(WebClient.Builder builder) {
        this.api = builder
                .baseUrl("https://catalog.example.test")
                .build();
    }

    public Mono<ProductDto> findById(String id) {
        return api.get()
                .uri("/v1/products/{id}", id)
                .accept(MediaType.APPLICATION_JSON)
                .retrieve()
                .bodyToMono(ProductDto.class);
    }
}
```

`findById` simply returns the publisher to the caller. In a Spring WebFlux controller, **return the Mono** instead of subscribing and blocking with `block()`.

### 8.2. Empty results: 204 and Mono.empty

```http
HTTP/1.1 204 No Content
Cache-Control: no-store
```

For endpoints returning an empty body, `bodyToMono(ProductDto.class)` normally completes **without emitting a DTO**. If API design wants "resource not found" translated into a domain error, classify based on **HTTP status and contract**, not by guessing from any arbitrary `Mono.empty()`.

Transparent 204 handling example:

```java
public Mono<Void> deleteSession(String id) {
    return api.delete()
            .uri("/v1/sessions/{id}", id)
            .retrieve()
            .bodyToMono(Void.class);
}
```

A `Mono<Void>` completing successfully indicates **an appropriate HTTP exchange finished** with no `onNext` value. On a side-effecting DELETE endpoint, an intermediate timeout or cancellation does not prove the server failed to delete.

### 8.3. switchIfEmpty and defaultIfEmpty

```java
Mono<ProductDto> fallback = api.get()
        .uri("/v1/products/42")
        .retrieve()
        .bodyToMono(ProductDto.class)
        .switchIfEmpty(Mono.error(
                new IllegalStateException("No response body")));
```

This pattern is appropriate **only when the contract requires a body**. If the endpoint can legitimately return `204`, turning empty into an error violates the contract. Furthermore, constructing a complex fallback publisher directly as an argument to `switchIfEmpty(...)` can trigger **assembly** logic eagerly; if fallback creation has side effects, wrap it in `Mono.defer(...)`.

`defaultIfEmpty(value)` only substitutes a value when the publisher is empty; it does not convert an `onError` into success. `onErrorResume` is a separate operator for conditional error handling.

## 9. bodyToFlux: from multi-element bodies to true streaming

`bodyToFlux(EventDto.class)` is typically used when a response carries a sequence of items supported by the codec and media type.

### 9.1. NDJSON example

```http
GET /v1/events HTTP/1.1
Host: events.example.test
Accept: application/x-ndjson
```

```http
HTTP/1.1 200 OK
Content-Type: application/x-ndjson

{"id":"e1","kind":"CREATED"}
{"id":"e2","kind":"UPDATED"}
{"id":"e3","kind":"DELETED"}
```

Each line is an independent JSON value. Java example:

```java
import org.springframework.http.MediaType;
import reactor.core.publisher.Flux;

public record EventDto(String id, String kind) {}

public Flux<EventDto> streamEvents() {
    return webClient.get()
            .uri("/v1/events")
            .accept(MediaType.parseMediaType("application/x-ndjson"))
            .retrieve()
            .bodyToFlux(EventDto.class);
}
```

One subscription to `streamEvents()` typically creates **one HTTP GET**, which can emit multiple `EventDto` items. If the subscriber cancels after three events, the client may cancel/close the exchange before the server emits the remainder. **Cancellation does not mean the server rolled back any work.**

### 9.2. Server-Sent Events

With SSE, the server sends `text/event-stream` and events are delimited per the SSE standard, for example:

```http
HTTP/1.1 200 OK
Content-Type: text/event-stream

id: e1
event: stock
data: {"sku":"P-42","qty":10}

id: e2
event: stock
data: {"sku":"P-42","qty":9}

```

Spring can decode into `ServerSentEvent<T>`:

```java
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.MediaType;
import org.springframework.http.codec.ServerSentEvent;
import reactor.core.publisher.Flux;

public Flux<ServerSentEvent<StockDto>> watchStock() {
    return webClient.get()
            .uri("/v1/stock/stream")
            .accept(MediaType.TEXT_EVENT_STREAM)
            .retrieve()
            .bodyToFlux(new ParameterizedTypeReference<
                    ServerSentEvent<StockDto>>() {});
}
```

`StockDto` is an application DTO. In practice, define policies for heartbeats, idle timeouts, reconnects, resume cursor/`Last-Event-ID`, and idempotent event processing according to the server contract.

### 9.3. A Flux from multiple HTTP requests vs. a Flux from one response

```java
Flux<ProductDto> manyRequests = Flux.fromIterable(
        java.util.List.of("P-1", "P-2", "P-3"))
        .flatMap(id -> gateway.findById(id));
```

This example generates **three HTTP GETs** upon subscription, not one HTTP response containing three objects. `flatMap` can run concurrently and **does not preserve input order**; if ordering matters, consider `concatMap` or `flatMapSequential`. For large lists, always cap concurrency to avoid saturating the HTTP connection pool or upstream.

### 9.4. A JSON array is not automatically useful streaming

`bodyToFlux(ProductDto.class)` with `application/json` can work for a JSON array if the codec supports element-by-element decoding, but **do not assume** the server flushes record by record or that proxies will not buffer. When per-event latency matters, use a streaming framing contract (NDJSON/SSE) and test with a server that intentionally delays individual chunks.

## 10. Operators that can change the number of HTTP requests

### 10.1. map does not subscribe

```java
Mono<String> name = gateway.findById("42")
        .map(ProductDto::name)
        .map(String::toUpperCase);
```

The two `map` operators do not send any request; they merely transform signals when a subscription exists.

### 10.2. flatMap chains two asynchronous steps

```java
Mono<OrderDto> orderWithCustomer = customerClient.getCustomer("C-42")
        .flatMap(customer ->
                orderClient.findLatestOrder(customer.id()));
```

The second publisher is subscribed to only after the first emits a customer. There is no need to call `customerClient.getCustomer(...).subscribe(...)` inside a callback.

### 10.3. zip runs independent sources

```java
Mono<Tuple2<ProductDto, PriceDto>> combined = Mono.zip(
        catalogClient.findById("P-42"),
        priceClient.findPrice("P-42"));
```

One subscription to `combined` subscribes to both sources, typically causing **two HTTP requests**. If either source completes empty, `zip` can complete without emitting a tuple and cancellation may affect the remaining source; business logic must handle missing data rather than assuming both values are always present.

### 10.4. retry performs resubscription

```java
Mono<ProductDto> fetched = gateway.findById("42")
        .retry(2);
```

`retry(2)` can execute **two retries after the initial attempt**, i.e., up to three subscriptions/HTTP attempts in a simple pipeline. It retries on **any `onError`**, including HTTP 400/401/403 when unfiltered; therefore this pattern is **unsuitable for production configuration**.

Example restricting retries to **GET** and HTTP 429/503:

```java
import java.time.Duration;
import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.util.retry.Retry;

Mono<ProductDto> safeRead = gateway.findById("42")
        .retryWhen(Retry.backoff(2, Duration.ofMillis(250))
                .filter(error -> {
                    if (error instanceof WebClientResponseException ex) {
                        int status = ex.getStatusCode().value();
                        return status == 429 || status == 503;
                    }
                    return false;
                }));
```

This example has a **status filter**, yet still lacks `Retry-After` handling, an overall deadline, full jitter policy, and coordination with gateway/mesh retries. **Do not copy this GET policy verbatim onto a side-effecting POST.**

### 10.5. repeat can replay the request on completion

```java
Mono<ProductDto> once = gateway.findById("42");
Flux<ProductDto> repeated = once.repeat(2);
```

`repeat(2)` replays the source when it **completes**, not on error. With a cold WebClient source, this can produce **up to three HTTP requests**. Do not use `repeat` to "re-read an existing DTO" when you just want to reuse the same result.

### 10.6. cache() and share() are not free

```java
Mono<ProductDto> cached = gateway.findById("42").cache();

Mono<ProductDto> firstUser = cached;
Mono<ProductDto> secondUser = cached;
```

When `cached` is subscribed to the first time, it fetches from upstream and retains the signal so subsequent subscribers can reuse it. Be clear on the consequences:

- `cache()` can retain **values, empty completions, and error signals**. Caching a 503 error indefinitely is a major risk without a TTL or invalidation policy.
- Cached values must never be shared across different tenants or users if the response contains principal-specific data.
- Results can become stale; in particular, do not cache balances, tokens, or job statuses when the contract forbids it.
- Caching a side-effecting POST **is not** server-side idempotency.
- `share()` and replay variants have different subscriber/lifecycle semantics from `cache()`; test single vs. multiple subscriptions and cancellation explicitly.

Cache only when data requirements and retention lifetime are well defined. Never use `cache()` as a blanket patch to hide duplicate-subscription bugs in application architecture.

## 11. Preventing side effects from running twice

### 11.1. Wrong: subscribing inside a service and returning the same Mono

```java
public Mono<OrderDto> placeOrder(OrderRequest input) {
    Mono<OrderDto> creation = orderApi.create(input);
    creation.subscribe(); // Side effect A.
    return creation;      // Caller subscribes next -> Side effect B.
}
```

This is a **serious anti-pattern** for an order-creation POST. The proper service-layer approach:

```java
public Mono<OrderDto> placeOrder(OrderRequest input) {
    return orderApi.create(input)
            .doOnNext(order ->
                    auditLogger.recordResult(order.id()));
}
```

However, `doOnNext` also runs on every subscription and can re-run on retries. If writing an audit log has side effects requiring exactly-once semantics, design data-layer idempotency or deduplication; **`doOnNext` does not guarantee exactly-once execution**.

### 11.2. Retrying POST due to 401, 503, or timeout

Resource-creating HTTP request:

```http
POST /v1/orders HTTP/1.1
Content-Type: application/json
Idempotency-Key: order-operation-42

{"sku":"P-42","quantity":2}
```

If the response is lost after the server processed the request, the client **does not know** whether the order was created. `retryWhen` can resubscribe and resend the POST. This is safe only when the API contract guarantees idempotency under a stable key or provides a reconciliation mechanism.

For `202 Accepted`, the body typically carries an operation ID or status URL. The HTTP Mono completing does not mean the job finished: do not retry the POST just to "wait for 200". Build a pipeline that **tracks the operation** via GET requests under a dedicated policy with a deadline and polling cap.

### 11.3. An illustrative 202 + polling pipeline

```java
public Mono<ReportResult> generateReport(ReportRequest request) {
    return reportsClient.submit(request)          // Mono<Operation>
            .flatMap(operation -> pollUntilDone(
                    operation.id()))              // Mono<ReportResult>
            .timeout(Duration.ofMinutes(2));
}
```

`submit`, `pollUntilDone`, and the DTOs are application-defined APIs and types. The example shows **composing a single workflow Mono** for the caller to subscribe to once; it does not yet implement polling/backoff, FAILED/CANCELLED states, 429 handling, or deduplication. `timeout` on the composite Mono acts as a deadline for the overall publisher, not a substitute for per-call HTTP connect/response timeouts.

## 12. Reading and classifying HTTP errors at the right time

### 12.1. retrieve() and 4xx/5xx errors

```java
Mono<ProductDto> result = webClient.get()
        .uri("/v1/products/42")
        .retrieve()
        .bodyToMono(ProductDto.class);
```

With `retrieve()`, by default HTTP `4xx`/`5xx` responses are turned into corresponding **error signals**, usually `WebClientResponseException`, once the publisher is subscribed to. Unlike JDK `HttpClient.send` (which returns an `HttpResponse` for 4xx/5xx), WebClient provides a higher-level status-handler policy.

```java
Mono<ProductDto> handled = result
        .onErrorResume(WebClientResponseException.NotFound.class,
                ex -> Mono.empty());
```

Use this only when **404 means resource absence by contract**. Never turn every error into `Mono.empty()`, as that hides `401`, `429`, `503`, or DTO mapping failures.

### 12.2. exchangeToMono: inspect status before decoding

```java
import org.springframework.http.HttpStatusCode;
import reactor.core.publisher.Mono;

public Mono<ProductDto> findProduct(String id) {
    return webClient.get()
            .uri("/v1/products/{id}", id)
            .exchangeToMono(response -> {
                HttpStatusCode status = response.statusCode();
                if (status.is2xxSuccessful()) {
                    return response.bodyToMono(ProductDto.class);
                }
                if (status.value() == 404) {
                    return Mono.empty();
                }
                return response.createException()
                        .flatMap(Mono::error);
            });
}
```

`exchangeToMono` lets the application branch based on the **actual status** and body. WebClient manages body release when the returned publisher completes; still, you must **consume/decode within the valid scope** rather than holding onto `ClientResponse` or data buffers for arbitrary later reading.

If the body is `application/problem+json` Problem Details or vendor JSON, read according to **`Content-Type` and contract**, not by matching substrings in `detail` to decide retries. For 204 responses, `bodyToMono(ProductDto.class)` turning empty may be valid; contracts requiring a body must raise an error explicitly.

### 12.3. Missing HTTP response is not an HTTP status error

`WebClientResponseException` carries the status/headers/body of a received error response. `WebClientRequestException` generally represents request/transport errors such as DNS/TCP/TLS. Timeouts may surface differently depending on Reactor Netty, the timeout operator, or the connector.

| Observation | Definitive HTTP response? | Decision |
| --- | --- | --- |
| `401` | Yes | Check token/challenge; do not retry indefinitely |
| `403` | Yes | Check permissions, scope/tenant |
| `429` + `Retry-After` | Yes | Shed load, back off per policy |
| `503` + Problem Details | Yes | Conditional retry if safe; bound by deadline |
| Connect timeout before sending request | No response | Classify as transport; investigate DNS/proxy/TLS |
| Reset after sending POST | Business outcome uncertain | **Outcome unknown**; use idempotency/reconciliation |
| Client `timeout(Duration)` | Publisher did not finish in time | Cancel subscription; do not conclude server aborted work |

## 13. Timeouts: subscription, request, and overall deadline

At least three budget layers should be separated:

1. **Transport connection/response timeout:** connector configuration, e.g., Reactor Netty `HttpClient`; bounds network phases per transport API.
2. **Reactor timeout operator:** `Mono.timeout(Duration)` or `Flux.timeout(Duration)`; triggers an error and cancels the subscription if signals do not arrive per operator semantics.
3. **Workflow deadline:** total duration of a business operation, encompassing token refresh, POST/GET, retry/backoff, and polling.

Reactor Netty example:

```java
import java.time.Duration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;

HttpClient netty = HttpClient.create()
        .responseTimeout(Duration.ofSeconds(5));

WebClient api = WebClient.builder()
        .clientConnector(new ReactorClientHttpConnector(netty))
        .baseUrl("https://api.example.test")
        .build();

Mono<String> call = api.get()
        .uri("/v1/status")
        .retrieve()
        .bodyToMono(String.class)
        .timeout(Duration.ofSeconds(8));
```

Reactor Netty's `responseTimeout` and `Mono.timeout` are not the same concept. `Mono.timeout` in the example bounds waiting for a signal from the Mono pipeline and cancels the subscription if exceeded per Reactor semantics. For long-lived streaming `Flux` pipelines, the plain `timeout(Duration)` overload bounds **idle gaps between signals**, not necessarily the **total lifetime** of the stream; define a separate deadline if an SSE stream must stop after one hour.

### 13.1. Reactor timeout does not prove the server did not process

```mermaid
sequenceDiagram
    participant C as Caller
    participant W as WebClient
    participant S as Upstream
    C->>W: Subscribe POST /orders
    W->>S: Send order creation body
    S->>S: Save order-8431
    Note over C,W: Mono.timeout expires
    W-->>C: onError(TimeoutException)
    Note over C,S: Cannot infer order was not saved
    S--xW: Late 201 response / connection closed
```

Cancelling a subscription is a **caller/transport-side** action, not a guaranteed server-side transaction rollback. If a POST has side effects, retry only with upstream-supported idempotency keys or lookup/reconciliation mechanisms.

## 14. Cancellation and backpressure in Flux HTTP streaming

### 14.1. take(n) cancels the remainder

```java
Flux<EventDto> firstThree = webClient.get()
        .uri("/v1/events")
        .retrieve()
        .bodyToFlux(EventDto.class)
        .take(3);
```

Once the subscriber receives three elements and `take(3)` completes, the pipeline can **cancel the upstream subscription**. Depending on the transport and body state, the connection may be closed or released according to transport mechanics. Do not assume the socket is always returned to the pool for reuse, nor assume the server stops immediately.

### 14.2. Backpressure communicates downstream demand

In Reactive Streams, a subscriber can request `n` items via `Subscription.request(n)`. Reactor operators propagate demand upstream according to their own rules; some operators perform **prefetching/buffering**. The HTTP transport, TCP, codecs, and the server also have buffers.

Consequently:

- `request(1)` **does not guarantee** the server sends only one line over the wire before waiting.
- With `Flux.fromIterable(ids).flatMap(fetch)`, HTTP request volume depends on operator concurrency and prefetch.
- Cap concurrent requests, body/codec buffer sizes, queue depths, and stream lifetimes.
- `onBackpressureBuffer` can accumulate data in memory; **never use unbounded buffering** to mask a slow consumer.
- When handling `DataBuffer` directly, applications must honor ownership and `DataBufferUtils.release(...)` per framework contract; Netty memory leaks can be severe.

### 14.3. Limiting concurrency across multiple HTTP calls

```java
Flux<ProductDto> products = Flux.fromIterable(productIds)
        .flatMap(id -> catalogClient.findById(id), 8);
```

The `8` argument bounds the number of inner publishers subscribed to concurrently under this operator's contract, reducing the risk of firing hundreds of HTTP calls simultaneously. Still, true total concurrency depends on overall system request volume, connection pools, retries, and other operators. Add service-level bulkheads and rate limits where appropriate.

### 14.4. One large response vs. many small requests

An NDJSON `Flux<EventDto>` over **one long-lived connection** risks holding resources open for a long time. A `Flux.fromIterable(...).flatMap(...)` containing hundreds of `Mono<ProductDto>` calls risks **exploding HTTP connections/requests**. The two cases require different limits and metrics; a single `flatMap` concurrency number cannot solve every workload pattern.

## 15. Schedulers and blocking: WebClient does not magically make all code non-blocking

Reactor's `subscribeOn(...)` and `publishOn(...)` control where parts of a publisher chain run; they do not turn blocking I/O inside an arbitrary library into non-blocking I/O. Reactor Netty uses event loops to handle network I/O; running heavy blocking functions on an event loop can degrade throughput across many unrelated requests.

### 15.1. Do not block inside a WebFlux processing path

Anti-pattern:

```java
public Mono<ProductDto> unsafe(String id) {
    ProductDto product = webClient.get()
            .uri("/v1/products/{id}", id)
            .retrieve()
            .bodyToMono(ProductDto.class)
            .block(); // Blocking directly inside the reactive path.

    return Mono.just(product);
}
```

This code both blocks the thread and can execute the HTTP exchange **before the caller subscribes to the returned Mono**, breaking expected laziness. Calling `block()` on a non-blocking thread can cause Reactor to throw an exception.

Better:

```java
public Mono<ProductDto> safe(String id) {
    return webClient.get()
            .uri("/v1/products/{id}", id)
            .retrieve()
            .bodyToMono(ProductDto.class);
}
```

### 15.2. When you must invoke a blocking API inside a pipeline

For example, a legacy library performing blocking I/O:

```java
import reactor.core.scheduler.Schedulers;

Mono<String> legacyResult = Mono.fromCallable(() ->
        legacyBlockingClient.fetchValue())
        .subscribeOn(Schedulers.boundedElastic());
```

`boundedElastic` is appropriate for isolating **necessary blocking work** with bounded threads and queues—not a license to spawn unbounded blocking tasks. The goal is *wrapping a blocking API*, not slapping `subscribeOn(boundedElastic())` onto every WebClient call—WebClient with a non-blocking connector does not require offloading the whole pipeline to blocking workers.

## 16. Observing subscription timing and HTTP exchanges

Reactor hooks help observe when a pipeline is subscribed to or terminates:

```java
Mono<ProductDto> traced = gateway.findById("42")
        .doOnSubscribe(s -> metrics.increment("product_lookup_subscribed"))
        .doOnNext(p -> metrics.increment("product_lookup_value"))
        .doOnError(e -> metrics.increment("product_lookup_error"))
        .doFinally(signalType ->
                metrics.increment("product_lookup_terminated"));
```

`metrics` is a hypothetical application component. The `doOnSubscribe` hook runs **per subscription**, so the counter can increment even if the transport fails to establish a connection; do not label it "requests actually sent" without verification.

### 16.1. Distinguishing logical requests, subscriptions, and network attempts

| Measure | What is counted? | Why can they differ? |
| --- | --- | --- |
| Logical operation | One business action, e.g., creating an order | May involve token refresh, POST, polling |
| Reactor subscriptions | Each subscriber registration on a publisher | Can exceed logical operations due to duplicate subscriptions |
| HTTP exchanges/attempts | Actual requests passing through connector/proxy | Retries, redirects, auth challenges create extra attempts |
| HTTP responses | Received responses | Connect timeouts produce no HTTP response |
| Final business completion | Order created, job completed | `202` is not final job completion |

When investigating "user clicked once, but origin saw three requests", check in order:

1. Did a controller or service call `subscribe()` and **also return the same Mono** for the framework to subscribe to?
2. Was `block()` called multiple times on a cold publisher?
3. Is there `retry`/`repeat`/`repeatWhen`, or an operator triggering resubscription?
4. Did redirects or 401 challenges happen in the WebClient connector, gateway, or mesh?
5. Did multiple callers subscribe to a publisher shared at the wrong scope?
6. Are there reconciliation/idempotency protections if those requests carry side effects?

To correlate logs across hops, use standard tracing/correlation context propagation; avoid logging Authorization headers, cookies, or sensitive payloads, and avoid putting per-request IDs into **high-cardinality metric labels**.

### 16.2. Instrumentation must distinguish empty from error

A `Mono<Void>` completing without `onNext` is not an error. Mono's `doOnSuccess` can be invoked with a `null` value when the Mono completes empty; do not dereference `null` in the callback. Use `doOnError`/`doFinally` and status metrics to tell accurately whether an HTTP 204 succeeded, instead of counting `onNext` events as a success rate.

## 17. Testing when requests appear on the wire

A unit test checking only that `findById` returns a non-null `Mono` **does not test the HTTP call**. You need a test server counting received requests alongside `StepVerifier` creating subscriptions.

In the examples below, OkHttp 4.x `MockWebServer` is used as a local server with package `okhttp3.mockwebserver`. Compatible `reactor-test` and `mockwebserver` test dependencies are required; in some OkHttp 5 lines the package differs (e.g., `mockwebserver3`). These snippets do not connect to the Internet.

### 17.1. Test: creating a Mono does not send a request yet

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class WebClientSubscriptionTest {
    record ItemDto(String id) {}

    @Test
    void webClientRequestIsDeferredUntilSubscription() throws Exception {
        MockWebServer server = new MockWebServer();
        server.enqueue(new MockResponse()
                .addHeader("Content-Type", "application/json")
                .setBody("{\"id\":\"42\"}"));
        server.start();
        try {
            WebClient api = WebClient.builder()
                    .baseUrl(server.url("/").toString())
                    .build();

            Mono<ItemDto> publisher = api.get()
                    .uri("/items/42")
                    .retrieve()
                    .bodyToMono(ItemDto.class);

            // Pipeline created, but not subscribed yet.
            assertEquals(0, server.getRequestCount());

            StepVerifier.create(publisher)
                    .assertNext(item -> assertEquals("42", item.id()))
                    .verifyComplete();

            // StepVerifier subscribed and produced exactly one HTTP GET.
            assertEquals(1, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }
}
```

### 17.2. Test: two subscriptions produce two requests

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class WebClientColdPublisherTest {
    @Test
    void twoSubscriptionsProduceTwoHttpCalls() throws Exception {
        MockWebServer server = new MockWebServer();
        server.enqueue(new MockResponse().setBody("first"));
        server.enqueue(new MockResponse().setBody("second"));
        server.start();
        try {
            WebClient api = WebClient.create(
                    server.url("/").toString());

            Mono<String> cold = api.get()
                    .uri("/value")
                    .retrieve()
                    .bodyToMono(String.class);

            StepVerifier.create(cold)
                    .expectNext("first")
                    .verifyComplete();
            StepVerifier.create(cold)
                    .expectNext("second")
                    .verifyComplete();

            assertEquals(2, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }
}
```

If the server returns dynamic data, two subscribers can receive **two different results**. On side-effecting endpoints, the difference is not just in the data, but in how many times the business operation executes.

### 17.3. Test: GET 503 retries once, while 400 does not retry

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Duration;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.test.StepVerifier;
import reactor.util.retry.Retry;

class WebClientRetrySubscriptionTest {
    @Test
    void retryResubscribesOnlyForChosenStatus() throws Exception {
        MockWebServer server = new MockWebServer();
        server.enqueue(new MockResponse().setResponseCode(503)
                .setBody("unavailable"));
        server.enqueue(new MockResponse().setResponseCode(200)
                .setBody("healthy"));
        server.start();
        try {
            WebClient api = WebClient.create(
                    server.url("/").toString());

            var source = api.get().uri("/health")
                    .retrieve().bodyToMono(String.class)
                    .retryWhen(Retry.fixedDelay(1,
                            Duration.ofMillis(10))
                            .filter(error ->
                                    error instanceof WebClientResponseException ex
                                    && ex.getStatusCode().value() == 503));

            StepVerifier.create(source)
                    .expectNext("healthy")
                    .verifyComplete();
            assertEquals(2, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }
}
```

This test **proves resubscription** and counts two HTTP attempts. It is not a complete production policy: `Retry-After`, jitter, overall deadlines, and multi-layer limits are not yet integrated.

### 17.4. Test matrix for Mono, Flux, and subscription

| Scenario | Input/fixture | Expectation |
| --- | --- | --- |
| No subscription | Create Mono without terminal operation | Server receives **0 requests** |
| Single subscription | `StepVerifier.verifyComplete()` or framework subscribe | Server receives **1 request** normally |
| Two subscriptions | Same cold Mono, two `verify` runs | Server receives **2 requests** |
| Cached Mono | `cache()` with two subscribers | Upstream subscriptions match cache semantics without uncontrolled growth |
| `Mono.defer` | Token store changes value between two subscriptions | Header reads current token at subscription, not frozen |
| `retry(2)` | Server returns 503 then 200 | Request/attempt counts match policy |
| `repeat(2)` | Server returns 200 three times | Replays source on completion, not re-reading cached value |
| 204 No Content | Bodyless response | `Mono<Void>` completes without parse error |
| 401/403 | Response with error body | Error classified; no infinite retry |
| 429 + Retry-After | Valid header | Backoff per contract and deadline |
| SSE stream | Slow or non-completing events | Subscriber receives events; cancellation releases resources |
| NDJSON | Multiple JSON lines | `Flux<EventDto>` emits item by item per codec |
| 200 large body | Multi-MB / chunked | Codec/buffer limits enforced; no OOM |
| High-volume Flux flatMap | 1,000 IDs | Concurrent HTTP requests capped |
| Timeout before headers | Server delay | Classified as timeout; no fabricated HTTP status |
| Timeout after POST side effect | Origin processes then drops response | Outcome unknown; no blind retry |
| Cross-origin redirect | 302/307 to different host | No token/cookie leakage; no improper method/body rewrite |
| Context propagation | Two subscribers with different correlation IDs | Header matches each subscription |
| Missing error callback | Failing Mono subscribed manually | Test catches unhandled errors; avoid fire-and-forget |

## 18. Common design mistakes

### 18.1. "I called bodyToMono, why didn't the server see a request?"

**Cause:** the code only built a publisher; there is no subscriber. **Fix:** return the Mono to the WebFlux boundary or compose it into a publisher subscribed to by the caller; do not scatter `subscribe()` calls inside services.

### 18.2. "Same Mono, yet upstream received two requests"

**Possible causes:** calling `block()` twice, calling `subscribe()` and also returning the same Mono, or `retry`/`repeat`. **Fix:** identify the single subscription owner, inspect operators that resubscribe, and cache/share only when safe with respect to data, principal, and TTL.

### 18.3. "Token is near expiration even though I only send when needed"

**Cause:** the token was read at assembly time or cached too long. **Fix:** use `Mono.defer` or compose a token Mono so credentials are read at subscription time, paired with bounded refresh and scope/audience checks.

### 18.4. "Flux has backpressure, yet memory keeps growing"

**Causes:** JSON decoder or gateway buffering, `collectList()` on an unbounded stream, unbounded `onBackpressureBuffer`, or unreleased `DataBuffer` instances. **Fix:** inspect memory and Netty buffer metrics, use streaming media types, bound codec buffers and concurrency, and enforce `DataBuffer` ownership.

### 18.5. "timeout() fired, yet the server still created the transaction"

**Cause:** client-side cancellation does not roll back server-side work that already started. **Fix:** use idempotency keys and lookup/reconciliation endpoints; never retry a POST solely because of `TimeoutException`.

### 18.6. "WebClient is using a huge number of threads"

**Possible causes:** calling `block()`, wrapping many blocking calls on arbitrary schedulers, or creating new `WebClient`/`HttpClient` or event-loop resources per request. **Fix:** reuse clients/connectors, avoid blocking event loops, manage lifecycle, and measure connections, queues, and threads.

### 18.7. "I subscribed, why didn't the exception reach the controller?"

**Cause:** the service started a subscription **detached from the returned publisher**. The error went to a separate error callback or went unhandled rather than flowing through the caller's response stream. **Fix:** return and compose publishers so errors propagate along the same subscription; map errors at the adapter and expose an appropriate API contract.

## 19. Case-study exercises

### Exercise 1 — Why is there no HTTP request?

```java
public Mono<Void> notifyUser(String id) {
    webClient.post().uri("/notify/{id}", id)
            .retrieve().bodyToMono(Void.class);
    return Mono.empty();
}
```

**Question:** If the controller returns `notifyUser("42")`, does the upstream receive a POST?

**Solution:** No, because the POST publisher is created and **discarded**. The controller only returns `Mono.empty()`, so only the empty publisher is subscribed to. Fix by **returning** the WebClient Mono directly or composing it:

```java
public Mono<Void> notifyUser(String id) {
    return webClient.post()
            .uri("/notify/{id}", id)
            .retrieve()
            .bodyToMono(Void.class);
}
```

### Exercise 2 — How many HTTP GETs occur?

```java
Mono<String> one = client.get().uri("/value")
        .retrieve().bodyToMono(String.class);

Mono<String> two = Mono.zip(one, one)
        .map(pair -> pair.getT1() + pair.getT2());
```

**Question:** How many GETs does a single subscription to `two` normally trigger?

**Solution:** `zip` subscribes **twice** to the same cold source `one`, normally producing **two GETs**. If you actually want the same single fetched value used twice, map once:

```java
Mono<String> combined = one.map(value -> value + value);
```

Do not blindly add `cache()` to user- or tenant-specific data.

### Exercise 3 — A POST resent after timeout

A user pays once, the WebClient POST hits a timeout. The app has `retry(3)`, and the upstream records four transactions.

**Solution:** `retry` can resubscribe to the cold source and **resend the POST**. A timeout does not prove the server never processed it. Cap attempts, retry only per idempotency contract, preserve a stable `Idempotency-Key`, and reconcile when the outcome is unknown.

### Exercise 4 — Why was the token service called before subscription?

```java
public Mono<ProductDto> get(String id) {
    String token = remoteBlockingTokenService.fetch();
    return webClient.get()
            .uri("/products/{id}", id)
            .header("Authorization", "Bearer " + token)
            .retrieve().bodyToMono(ProductDto.class);
}
```

**Solution:** The token fetch is **Java code running at assembly time**, not automatically deferred by WebClient. Switch to a token Mono with `flatMap`, or `Mono.defer` if the lookup is genuinely non-blocking; never call a blocking token service on the event loop.

### Exercise 5 — Polling a job that keeps returning 200

`POST /reports` returns `202 Accepted` with an `operationId`. `GET /operations/{id}` returns `200 OK {"state":"RUNNING"}` for 50 seconds.

**Solution:** Each successful GET only confirms *status polling* succeeded. Do not treat `onComplete` of the GET as final job completion. Design a polling Mono/Flux with backoff, deadline, and terminal states `SUCCEEDED`/`FAILED`/`CANCELLED` per contract; cap concurrency and stop polling if the client cancels.

### Exercise 6 — Streaming Flux where the consumer only wants three events

The client uses `take(3)`, yet after three events the upstream continues processing a batch of work.

**Solution:** `take(3)` cancels the client-side publisher; it is not a business-job cancellation command on the origin. If work must be cancelled, expose an explicit cancellation API and contract for in-flight execution.

## 20. Production readiness checklist for WebClient publishers

- [ ] Understand that `Mono` can complete empty, emit one value, or error; `Flux` can emit many values or remain open long-term.
- [ ] Distinguish assembly time, subscription time, and signal time.
- [ ] Never assume `retrieve().bodyToMono(...)` has already sent a request before subscription.
- [ ] Every HTTP side effect has a clear **subscription owner**; services do not call `subscribe()` and also return the same publisher to the framework.
- [ ] Never call `block()` on a Reactor Netty event loop; block only at controlled imperative boundaries.
- [ ] Know that each `block()` or `subscribe()` on a cold publisher can trigger a new HTTP request.
- [ ] Audit `retry`, `repeat`, `zip`, `flatMap`, `cache`, and `share` operators for the number of upstream subscriptions created.
- [ ] For side-effecting POST/PUT/DELETE, design idempotency and reconciliation; never retry blindly after timeout or reset.
- [ ] Use `Mono.defer` or compose a token publisher when credentials must be read at subscription time.
- [ ] Keep auth, correlation/trace context, and security principal isolated per subscriber; never share caches or tokens across tenants.
- [ ] Classify 2xx/202/204, 4xx/5xx, Problem Details, and transport exceptions according to contract.
- [ ] Set connector timeouts and workflow deadlines; understand that cancellation does not roll back server transactions.
- [ ] Streaming `Flux` uses proper framing/media types, limits body/buffers/concurrency, and manages `DataBuffer` ownership.
- [ ] Reuse WebClient/connectors and configure proxy/TLS/pools rather than creating new network resources per request.
- [ ] Measure logical operations, subscriptions, HTTP attempts, retries, and final business outcomes separately.
- [ ] Never write bearer tokens, cookies, refresh tokens, or PII to logs, traces, or metrics.
- [ ] Include `StepVerifier` and HTTP mock server tests proving 0 requests before subscribe, 1 request after subscribe, and 2 requests after two subscriptions.
- [ ] Test retry/cancellation, 401/429/503, empty 204, SSE/NDJSON, timeouts, resets after POST, cross-origin redirects, and load.

**Conclusion:** In Spring WebClient, `Mono` and `Flux` are first and foremost **descriptions of a reactive pipeline**; an HTTP exchange normally begins only when the publisher is **subscribed to**. Because cold publishers can re-execute on every subscription, calling `subscribe`, `block`, `retry`, or `repeat` is not merely manipulating in-memory data—it can **generate additional network requests and side effects**. Building a reliable HTTP client requires clear subscription ownership, non-blocking composition, disciplined control of auth, timeouts, retries, and cancellation, and tests that count **actual requests** on the upstream.
