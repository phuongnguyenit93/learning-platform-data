# Error Handling, Timeouts, and Observability via the Underlying Client in HTTP Interface

In Spring, **HTTP Interface** lets you define an HTTP partner via a Java interface: declaring **@HttpExchange**, **@GetExchange**, **@PostExchange**, and URL, header, and body parameters instead of repeating HTTP-sending boilerplate. However, the interface only describes the **service invocation contract**, not a new HTTP transport. If upstream returns **429**, a connection times out, or the connection pool is exhausted, the outcome still depends on the **underlying client**: **RestClient**, **WebClient**, and the transport layer they use.

This lesson belongs to the **HTTP Interface** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. Within the module scope, we design reliable HTTP clients for service integration—from URIs, headers, methods, and responses to authentication, timeouts, retries, connections, observability, and testing abnormal network scenarios. Here, the focus is **placing error, timeout, and observability policies at the right layer** when using declarative HTTP clients.

After this lesson, you should be able to:

1. Trace the path from **interface proxy → HttpServiceProxyFactory → adapter → RestClient/WebClient → HTTP transport**.
2. Distinguish HTTP error statuses, transport exceptions, deserialization errors, and errors raised by business logic itself.
3. Configure **RestClient.defaultStatusHandler**, **WebClient.defaultStatusHandler**, or equivalent policies on the underlying client so the proxy receives consistent errors.
4. Choose timeouts in the right scope: pool wait, connect, TLS, response/read, and overall deadline covering retries.
5. Understand how **synchronous return types** and **Mono/Flux** affect where errors are caught and when requests actually execute.
6. Enable and use observations/metrics/tracing properly without leaking tokens or creating excessive metric cardinality.
7. Design bounded retries, idempotency, Retry-After handling, and resource cleanup when using interface proxies.
8. Test proxies and underlying client policies with Spring tests while knowing when testing over real sockets is necessary.

> **Technology Scope:** Examples illustrate Java 17+ and Spring Framework **6.1+**, using **HttpServiceProxyFactory**, **RestClientAdapter**, **WebClientAdapter**, and Micrometer Observation when configured. Specific method names, testing packages, or transport timeouts may vary across versions of Spring Boot/Framework, Reactor Netty, or Apache HttpClient; use compatible dependency sets. The domain **api.example.com** is illustrative only.

## 1. HTTP Interface Does Not Replace the Underlying HTTP Client

An interface declares a contract:

~~~java
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.service.annotation.GetExchange;
import org.springframework.web.service.annotation.HttpExchange;

@HttpExchange(url = "/v1")
public interface CatalogHttpApi {

    @GetExchange("/products/{id}")
    ProductDto getProduct(
            @PathVariable("id") String productId,
            @RequestHeader("X-Request-Id") String requestId);
}

record ProductDto(String id, String name, long stock) {}
~~~

**CatalogHttpApi** contains no socket-management code. **@HttpExchange** sets a URI prefix, **@GetExchange** declares the HTTP method and path, and **@PathVariable** and **@RequestHeader** turn Java arguments into request data. For the interface to work, the application must create a proxy with a suitable adapter.

~~~mermaid
flowchart TD
    A["Business service calls CatalogHttpApi"] --> B["HTTP Interface proxy"]
    B --> C["HttpServiceProxyFactory"]
    C --> D{"Adapter"}
    D -->|"Synchronous"| E["RestClientAdapter"]
    D -->|"Reactive"| F["WebClientAdapter"]
    E --> G["RestClient"]
    F --> H["WebClient"]
    G --> I["ClientHttpRequestFactory"]
    H --> J["ClientHttpConnector"]
    I --> K["Apache HttpClient / JDK transport"]
    J --> L["Reactor Netty / other transport"]
    K --> M["API gateway / HTTP upstream"]
    L --> M
~~~

**HttpServiceProxyFactory** uses an adapter to turn a Java interface invocation into a request. The adapter calls the underlying client, and the underlying client uses the request factory/connector for HTTP communication. When the proxy receives an error, it has traveled through multiple layers; you need to know which layer produced the error rather than handling everything in one generic catch block.

| Layer | What Should Be Configured Here? | What Should Not Be Expected? |
| --- | --- | --- |
| **HTTP Interface** | HTTP method, path, path/query variables, headers, body, return type. | Does not automatically create connections, retry policies, or metrics registries. |
| **HttpServiceProxyFactory/adapter** | Translating interface calls into HTTP interactions on the underlying client. | Does not make an unstable upstream reliable just because the API is declarative. |
| **RestClient/WebClient** | Status handlers, interceptors/filters, base URI, observation, codecs. | Does not solve POST idempotency or multi-retry deadlines by itself. |
| **Request factory/connector** | Connect, read/response timeouts, proxy, TLS, pooling, redirects. | Does not know what a 409 error means in business terms. |
| **Gateway/business service** | Final error mapping, retry budget, idempotency, fallback, rate limiting. | Should not scatter transport details across every controller/service calling the gateway. |

### 1.1. One proxy call can create multiple network exchanges

A single call to **getProduct(...)** does not necessarily correspond to one socket or exactly one network request:

- The HTTP client may reuse an already-open connection or use HTTP/2 multiplexing.
- The transport may follow redirects or handle auth challenges per configuration.
- Some clients perform internal retries under permitted scenarios.
- The application may retry by calling the proxy method again, generating more attempts.
- With suitable caching/transport, some paths may not require a new network request.

Measure and distinguish **logical business operation**, **proxy invocation**, **HTTP attempt**, and **network exchange**. If a proxy uses **WebClient/Mono** and the publisher is subscribed to multiple times, HTTP requests can multiply even though the Java method was called once to obtain the Mono.

## 2. Creating a Synchronous Proxy with RestClientAdapter

Example synchronous proxy for an imperative application:

~~~java
import org.springframework.web.client.RestClient;
import org.springframework.web.client.support.RestClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

RestClient restClient = RestClient.builder()
        .baseUrl("https://api.example.com")
        .build();

HttpServiceProxyFactory proxyFactory = HttpServiceProxyFactory
        .builderFor(RestClientAdapter.create(restClient))
        .build();

CatalogHttpApi catalog = proxyFactory.createClient(CatalogHttpApi.class);

ProductDto product = catalog.getProduct(
        "SKU-42", "req-6c41");
~~~

Along the **RestClientAdapter** path, a method returning **ProductDto** executes synchronously: the calling thread waits until a result or exception arrives. Critical customizations such as **defaultStatusHandler**, **observationRegistry**, request factory, timeouts, interceptors, and authentication must be configured **on RestClient before creating the adapter**.

### 2.1. The proxy does not automatically validate business data

If upstream returns **200** with syntactically valid JSON missing key fields, the client may deserialize it into a DTO containing nulls. No annotation on an HTTP Interface guarantees:

- The product ID exists or belongs to the right tenant.
- The response has a valid business schema/fields and values.
- The Bearer token was issued with the right scopes.
- A 2xx HTTP status means a payment transaction has completed.

The application still needs to validate domain outputs and define policies for **201**, **202**, **204**, **206**, **304**, as well as 4xx/5xx errors.

### 2.2. Reactive proxies have different return types

With WebClient, an appropriate interface typically returns Mono/Flux:

~~~java
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.service.annotation.GetExchange;
import org.springframework.web.service.annotation.HttpExchange;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

@HttpExchange(url = "/v1")
public interface ReactiveCatalogHttpApi {

    @GetExchange("/products/{id}")
    Mono<ProductDto> getProduct(
            @PathVariable("id") String id);

    @GetExchange("/events")
    Flux<EventDto> streamEvents();
}

record EventDto(String id, String type) {}
~~~

Do not switch a synchronous method returning `ProductDto` to return `Mono` while keeping **RestClientAdapter** and expect reactive networking. **Return types** must be compatible with the adapter; **WebClientAdapter** is the right choice for Mono/Flux, whereas **RestClientAdapter** fits synchronous calls.

## 3. HTTP Status Errors Differ from Transport Errors and Codec Errors

A call can fail at several points:

~~~mermaid
flowchart TD
    A["Invocation via HTTP Interface"] --> B["Build URI / headers / body"]
    B --> C["DNS / pool wait / TCP / TLS"]
    C -->|"Fails"| N["Transport exception: possibly no HTTP response yet"]
    C -->|"Succeeds"| D["Send HTTP request"]
    D -->|"Connection drop / timeout"| N
    D -->|"HTTP response received"| E{"Status"}
    E -->|"2xx"| F["Decode body"]
    E -->|"4xx/5xx"| G["Underlying client status handler"]
    G --> H["HTTP exception with status/headers"]
    F -->|"JSON, schema, body I/O error"| I["Decode / body consumption error"]
    F -->|"Valid"| J["DTO / Mono / ResponseEntity"]
~~~

| Example | Real Status from Upstream? | How to Classify |
| --- | --- | --- |
| **404 Not Found** | Yes | HTTP response and business not-found depending on API. |
| **409 Conflict / 412** | Yes | State conflict or version precondition error. |
| **429 Too Many Requests** | Yes | Quota error; usually requires Retry-After and load shedding. |
| **502/503/504** | Yes | Gateway/server unavailable; consider safe retries. |
| **ConnectTimeoutException / DNS failure** | Usually no | Transport/network failure, no guaranteed HTTP status. |
| **Pool acquire timeout** | Usually no | Local resource contention; request may not have been sent. |
| **200 + malformed JSON** | Has status 200 | Decode or data contract error. |
| **200 then truncated body** | Headers received | I/O error consuming body; must not report success. |

Point to remember: **do not map connect timeout errors to HTTP 408/504**. **408** and **504** are statuses actually returned by an HTTP peer; a client-side timeout does not prove the server ignored the request. For an order-creating POST, the request may already have been processed even though the response was lost.

### 3.1. RestClient defaults

When a proxy uses `RestClientAdapter`, normal HTTP call execution relies on **RestClient** and its response-reading mechanism. Under default status handling, **4xx/5xx** responses are typically surfaced via **RestClientResponseException**, including subclasses like **HttpClientErrorException** and **HttpServerErrorException**.

~~~java
import org.springframework.web.client.RestClientResponseException;
import org.springframework.web.client.ResourceAccessException;

try {
    ProductDto product = catalog.getProduct("SKU-42", "req-6c41");
    // Validate and use product.
} catch (RestClientResponseException ex) {
    int upstreamStatus = ex.getStatusCode().value();
    String requestId = ex.getResponseHeaders() == null
            ? null
            : ex.getResponseHeaders().getFirst("X-Request-Id");
    // HTTP error response: status/headers can be used to classify.
} catch (ResourceAccessException ex) {
    // Transport I/O: connect/read timeout, DNS, TLS...
    // Do not fabricate a nonexistent HTTP status.
}
~~~

**ResourceAccessException** is an example of a resource-access/transport error; real systems also have specific wrappers and causes depending on the request factory. Do not rely solely on the top-level class name to conclude whether a request was sent or not.

### 3.2. WebClient defaults

With a proxy backed by `WebClientAdapter`, many 4xx/5xx responses on the **retrieve** path are represented as **WebClientResponseException**; failures sending the request without a response are usually **WebClientRequestException** or exceptions emitted by the transport. Decode errors have their own exception group.

~~~java
import org.springframework.web.reactive.function.client.WebClientResponseException;
import org.springframework.web.reactive.function.client.WebClientRequestException;
import reactor.core.publisher.Mono;

Mono<ProductDto> result = reactiveCatalog.getProduct("SKU-42")
        .doOnError(WebClientResponseException.class, ex -> {
            int status = ex.getStatusCode().value();
            // Record metrics by status; do not log sensitive body/token.
        })
        .doOnError(WebClientRequestException.class, ex -> {
            // Classify request/network error.
        });
~~~

**doOnError** is a side effect for logging/observability; it does not "catch and swallow" the exception. The caller still receives the error signal unless a recovery step like **onErrorResume** is present. Be cautious with `onErrorResume`: an empty fallback for every exception can mask 401/403, 429, or payment failures.

### 3.3. HTTP Interface annotations are not status policies

**@GetExchange**, **@PostExchange**, and **@HttpExchange** declare method/path/headers, **not** where to declare full retry policies, 429 mappers, circuit breakers, or network timeouts. To apply a shared policy across proxy methods, place it on the **underlying client** or a **gateway wrapper** with business context.

## 4. Configuring Status Handlers on RestClient Before Creating the Proxy

An upstream returning **429** with `Retry-After` or **503** needs to be mapped into an exception preserving metadata. Define an integration-layer exception:

~~~java
public final class PartnerHttpException extends RuntimeException {
    private final int status;
    private final String retryAfter;
    private final String upstreamRequestId;

    public PartnerHttpException(
            int status, String retryAfter, String upstreamRequestId) {
        super("Partner HTTP status " + status);
        this.status = status;
        this.retryAfter = retryAfter;
        this.upstreamRequestId = upstreamRequestId;
    }

    public int status() {
        return status;
    }

    public String retryAfter() {
        return retryAfter;
    }

    public String upstreamRequestId() {
        return upstreamRequestId;
    }
}
~~~

**Never embed raw error bodies, Authorization, Cookie, signed URLs, or PII into an exception message.** Exceptions may be written to logs, traces, or error-tracking systems.

### 4.1. RestClient.Builder.defaultStatusHandler

~~~java
import org.springframework.web.client.RestClient;
import org.springframework.web.client.support.RestClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

RestClient configured = RestClient.builder()
        .baseUrl("https://api.example.com")
        .defaultStatusHandler(
                status -> status.value() == 429,
                (request, response) -> {
                    throw new PartnerHttpException(
                            429,
                            response.getHeaders().getFirst("Retry-After"),
                            response.getHeaders().getFirst("X-Request-Id"));
                })
        .defaultStatusHandler(
                status -> status.value() == 502
                        || status.value() == 503
                        || status.value() == 504,
                (request, response) -> {
                    throw new PartnerHttpException(
                            response.getStatusCode().value(),
                            response.getHeaders().getFirst("Retry-After"),
                            response.getHeaders().getFirst("X-Request-Id"));
                })
        .build();

HttpServiceProxyFactory factory = HttpServiceProxyFactory
        .builderFor(RestClientAdapter.create(configured))
        .build();

CatalogHttpApi catalog = factory.createClient(CatalogHttpApi.class);
~~~

**The client is configured before creating the proxy**, because HTTP Interface relies on the supplied adapter and `RestClient`. Interface methods using this client typically inherit the same status classification on response-reading paths supported by the adapter.

When upstream returns 429, the caller receives **PartnerHttpException(429, Retry-After, requestId)**. When returning 502/503/504, the caller receives the same exception type with the accurate status code. Unmatched statuses continue through remaining handlers or `RestClient`'s defaults, depending on configuration.

### 4.2. Order of default handlers matters

If you write:

~~~java
RestClient client = RestClient.builder()
        .defaultStatusHandler(
                code -> code.is4xxClientError(),
                (request, response) -> {
                    throw new IllegalStateException("Any 4xx");
                })
        .defaultStatusHandler(
                code -> code.value() == 429,
                (request, response) -> {
                    throw new IllegalStateException("Rate limited");
                })
        .build();
~~~

The **broad** 4xx handler matches 429 first, so the subsequent 429 handler never runs. With **defaultStatusHandler**, register **specific handlers first, general handlers last**. If one endpoint needs to classify 404 differently from others, handle it in a gateway wrapper, create a separate client/adapter, or choose a dedicated call path with separate status handling when required by the contract.

### 4.3. Proxies do not expose per-call onStatus directly

With regular `RestClient`, **retrieve().onStatus(...)** can attach a handler to one request. With **HTTP Interface**, callers invoke the declared method; the proxy method does not directly expose `ResponseSpec` to inject **onStatus** mid-execution.

Therefore, clear options are typically:

1. **Shared upstream policy** configured on `RestClient.Builder.defaultStatusHandler`.
2. **Per-endpoint rules** placed in a gateway wrapper that calls the proxy method and catches exceptions by status.
3. If 404 is normal data that conflicts with the shared policy, intentionally design the return type/status or use `RestClient` directly via **exchange(...)** for that case.
4. Never mutate the shared policy of a client serving concurrent requests just to accommodate one special request.

Example where 404 is normal not-found with `RestClient`'s default handler:

~~~java
import java.util.Optional;
import org.springframework.web.client.HttpClientErrorException;

public final class CatalogGateway {
    private final CatalogHttpApi api;

    public CatalogGateway(CatalogHttpApi api) {
        this.api = api;
    }

    public Optional<ProductDto> findProduct(String id, String requestId) {
        try {
            return Optional.ofNullable(api.getProduct(id, requestId));
        } catch (HttpClientErrorException.NotFound ex) {
            return Optional.empty();
        }
    }
}
~~~

**This example only holds if 404 has not already been mapped by a shared defaultStatusHandler to a different exception.** If you registered a default handler **catching all 4xx**, the `NotFound` branch will no longer match; catch the custom type and inspect its status, or adjust the policy design. Do not catch all exceptions and return `Optional.empty()`, as that hides 401/429/503 and network errors.

## 5. Configuring Status Handlers on WebClient Before Creating the Proxy

For reactive interfaces, attach default handlers through **WebClient.Builder.defaultStatusHandler**:

~~~java
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.support.WebClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;
import reactor.core.publisher.Mono;

WebClient webClient = WebClient.builder()
        .baseUrl("https://api.example.com")
        .defaultStatusHandler(
                status -> status.value() == 429
                        || status.value() == 503,
                response -> Mono.just(new PartnerHttpException(
                        response.statusCode().value(),
                        response.headers().asHttpHeaders()
                                .getFirst("Retry-After"),
                        response.headers().asHttpHeaders()
                                .getFirst("X-Request-Id"))))
        .build();

HttpServiceProxyFactory proxyFactory = HttpServiceProxyFactory
        .builderFor(WebClientAdapter.create(webClient))
        .build();

ReactiveCatalogHttpApi reactiveCatalog = proxyFactory
        .createClient(ReactiveCatalogHttpApi.class);
~~~

With `WebClient`, this style of status handler **returns a Mono containing a Throwable** so `WebClient` emits an error signal, rather than using a **void callback that throws** like `RestClient`. That is an important difference when migrating from synchronous to reactive clients.

When a proxy method returns **Mono&lt;ProductDto&gt;**, it normally does not send the request until the publisher is subscribed to. HTTP 429/503 statuses turn into **onError** inside the pipeline; you cannot simply wrap the Mono-creating call in a `try/catch` and expect to catch responses arriving later:

~~~java
Mono<ProductDto> result = reactiveCatalog.getProduct("SKU-42")
        .onErrorMap(PartnerHttpException.class, ex ->
                new CatalogUpstreamException(
                        ex.status(), ex.retryAfter(), ex));
~~~

**CatalogUpstreamException** is an application-defined business exception; the snippet illustrates where reactive error mapping belongs. **onErrorMap** does not retry or recover automatically.

### 5.1. Do not mix status handlers between the two clients

| Concern | `RestClient` | `WebClient` |
| --- | --- | --- |
| Execution model | Synchronous, blocks calling thread. | Reactive publisher, non-blocking I/O per connector. |
| Global status handling | **RestClient.Builder.defaultStatusHandler** | **WebClient.Builder.defaultStatusHandler** |
| Handler return | Callback processing response, usually throws exception. | Function producing **Mono&lt;? extends Throwable&gt;**. |
| Default HTTP exceptions | **RestClientResponseException** and subclasses. | **WebClientResponseException** and subclasses. |
| Common I/O errors | **ResourceAccessException**/transport causes. | **WebClientRequestException**/transport causes. |
| Where errors are caught | `try/catch` around synchronous invocation. | **onErrorMap/onErrorResume/retryWhen**, subscriber, or framework. |
| Pipeline-level timeout | Usually managed via client/transport + caller deadline. | Can use **Mono.timeout** in pipeline alongside transport timeouts. |

Keep shared business policies in a plain Java **ErrorPolicy/RetryPolicy** object if needed, while keeping `RestClient`/`WebClient` adapters aligned with each client's error model and error emission timing. **Do not assign the same transport exception class to both** if the runtime does not actually throw that class.

## 6. Choosing Return Types Without Losing Status and Headers

A proxy method returning **ProductDto** is convenient, yet if you must read **ETag**, **Retry-After**, **Location**, or distinguish **201/202/204**, a return type providing metadata may be needed.

Synchronous example:

~~~java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.service.annotation.GetExchange;
import org.springframework.web.service.annotation.HttpExchange;

@HttpExchange(url = "/v1")
public interface ProductMetadataApi {

    @GetExchange("/products/{id}")
    ResponseEntity<ProductDto> getProductResponse(
            @PathVariable("id") String id);
}
~~~

Equivalent reactive example:

~~~java
import org.springframework.http.ResponseEntity;
import reactor.core.publisher.Mono;
import org.springframework.web.service.annotation.GetExchange;
import org.springframework.web.service.annotation.HttpExchange;
import org.springframework.web.bind.annotation.PathVariable;

@HttpExchange(url = "/v1")
public interface ReactiveProductMetadataApi {

    @GetExchange("/products/{id}")
    Mono<ResponseEntity<ProductDto>> getProductResponse(
            @PathVariable("id") String id);
}
~~~

**ResponseEntity** can carry status, headers, and body when response reading succeeds. However, **returning ResponseEntity does not disable default 4xx/5xx status handling**. If the underlying client throws an exception for 404, the caller does not automatically receive **ResponseEntity(status=404)**.

Cases requiring reading every status as data—for example **404 as a normal search outcome** or **202 requiring status polling**—should be designed deliberately:

- Handle underlying client exceptions in the gateway and translate them into domain values.
- Optionally configure dedicated status handlers per client/endpoint without compromising shared security rules.
- For specialized response logic, use **RestClient.exchange** or **WebClient.exchangeToMono/Flux** directly, since those are the right APIs for inspecting statuses manually; do not try to force every variant through a single interface return type.

## 7. Timeouts Must Be Configured at the Right Layer

**@HttpExchange does not set connect timeouts or connection pool limits.** Timeouts must be configured on the underlying client/transport, and the **overall deadline** usually belongs to the gateway or request workflow.

~~~text
Proxy invocation / subscription
    |
    +-- Wait for connection in pool ---> pool/acquire timeout
    |
    +-- DNS / TCP connect -------------> connect timeout
    |
    +-- TLS handshake -----------------> TLS-specific timeout
    |
    +-- Send headers/body -------------> write/upload timeout
    |
    +-- Wait for response headers/body > response/read timeout
    |
    +-- Deserialize / process ---------> codec/application budget
    |
    +-- Retry + backoff across attempts > overall deadline
~~~

| Limit Type | Typical Owner? | Which Errors Must Be Distinguished? |
| --- | --- | --- |
| **Pool acquire timeout** | Apache HttpClient / Reactor Netty connection provider. | Local connection exhaustion; upstream may not have received the request. |
| **Connect timeout** | Transport/connector. | Slow TCP connection, not HTTP 408. |
| **TLS handshake timeout** | SSL/TLS configuration. | Do not fabricate status 503. |
| **Read/response timeout** | Transport/connector. | Slow/dropped body; server may already have processed write operation. |
| **Overall deadline** | Caller/gateway/pipeline. | Total elapsed time including retries/backoff exceeded. |
| **HTTP 408/504** | Status from HTTP peer. | Real HTTP response present; handle via status policy. |

### 7.1. RestClient via SimpleClientHttpRequestFactory

Minimal example for GET/POST in demo environments:

~~~java
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

SimpleClientHttpRequestFactory requestFactory =
        new SimpleClientHttpRequestFactory();
requestFactory.setConnectTimeout(2_000);
requestFactory.setReadTimeout(5_000);

RestClient restClient = RestClient.builder()
        .baseUrl("https://api.example.com")
        .requestFactory(requestFactory)
        .build();
~~~

**setConnectTimeout** and **setReadTimeout** take milliseconds on this request factory. They **are not an overall deadline across all attempts**. The factory backed by the traditional JDK HTTP stack has limitations supporting HTTP methods like PATCH; if the application needs PATCH, deep pooling, or fine-grained TLS/timeout configuration, consider **HttpComponentsClientHttpRequestFactory** with a Spring-compatible Apache HttpClient version.

In production, also control:

- Per-route/total connection limits and **time waiting to acquire a connection from the pool**.
- Transport-level response timeouts and write/upload timeouts.
- TLS truststore/hostname verification and proxy policies.
- Redirect policies, especially ensuring bearer tokens are never forwarded to new hosts.
- Pool lifecycle: never create a new connection manager per proxy invocation.

### 7.2. WebClient via Reactor Netty HttpClient

Example configuring connection pool and timeouts:

~~~java
import java.time.Duration;
import io.netty.channel.ChannelOption;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

ConnectionProvider provider = ConnectionProvider.builder("partner-api")
        .maxConnections(32)
        .pendingAcquireMaxCount(64)
        .pendingAcquireTimeout(Duration.ofSeconds(1))
        .maxIdleTime(Duration.ofSeconds(30))
        .build();

HttpClient transport = HttpClient.create(provider)
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 2_000)
        .responseTimeout(Duration.ofSeconds(5));

WebClient webClient = WebClient.builder()
        .baseUrl("https://api.example.com")
        .clientConnector(new ReactorClientHttpConnector(transport))
        .build();
~~~

**32 connections / 64 pending / 1 second acquire** are illustrative values only; measure traffic, P95/P99 latency, and upstream quotas before tuning. **pendingAcquireTimeout** is not the same as connect timeout; and **responseTimeout** does not cover total business processing time.

**ConnectionProvider** must follow the application lifecycle, such as a Spring bean with **destroyMethod = "dispose"**, rather than disposing after each request. Creating a provider per proxy call destroys connection reuse, increases memory/socket usage, and causes unbounded pool proliferation.

### 7.3. Setting an overall deadline in a reactive gateway

~~~java
import java.time.Duration;
import reactor.core.publisher.Mono;

Mono<ProductDto> bounded = reactiveCatalog.getProduct("SKU-42")
        .timeout(Duration.ofSeconds(8));
~~~

The **timeout** operator bounds the publisher from subscription and emits a timeout error if exceeded. If the pipeline includes retries, timeout placement matters:

~~~java
Mono<ProductDto> result = reactiveCatalog.getProduct("SKU-42")
        .retryWhen(retryPolicy)
        .timeout(Duration.ofSeconds(8)); // Covers attempts and backoff.
~~~

**retryPolicy** here is a **Retry** specification already defined by status and budget. Placing timeout only *before* `retryWhen` allows each attempt to receive a fresh timeout budget, letting total duration across attempts exceed the caller's deadline.

For synchronous proxy methods via `RestClient`, enforce transport timeouts and **manage the overall deadline separately** if an outer retry loop exists. A synchronous HTTP request interrupted by the caller does not guarantee the server rolled back a POST.

## 8. Retries Do Not Belong to HTTP Interface Annotations

**Retrying is a decision per logical operation**, not just per status code:

| Scenario | Retryable? | Conditions |
| --- | --- | --- |
| **GET + HTTP 502/503/504** | Potentially | Transient, budget/deadline remains, backoff+jitter and bounded attempts. |
| **GET + HTTP 429** | Potentially | Honor Retry-After and quota; do not resend immediately. |
| **GET + HTTP 401/403/404** | Usually no | Fix token/permissions/input; 404 may be a normal outcome. |
| **HTTP 501/505** | Usually no | Waiting will not make the server support the method/protocol. |
| **PUT/DELETE** | Conditionally | HTTP idempotency and real behavior; watch for concurrent updates. |
| **Order/payment creation POST** | Not automatically | Requires an idempotency key and clear reconciliation mechanism. |
| **Client timeout after sending request** | Very cautiously | Unknown whether the server committed. |
| **Local pool acquire timeout** | Not by default | Investigate client overload before multiplying requests. |

### 8.1. Bounded retry example on a WebClient proxy

~~~java
import java.time.Duration;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

Retry policy = Retry.backoff(2, Duration.ofMillis(200))
        .maxBackoff(Duration.ofSeconds(2))
        .jitter(0.5)
        .filter(error ->
                error instanceof PartnerHttpException ex
                        && (ex.status() == 502
                        || ex.status() == 503
                        || ex.status() == 504));

Mono<ProductDto> result = reactiveCatalog.getProduct("SKU-42")
        .retryWhen(policy)
        .timeout(Duration.ofSeconds(8));
~~~

Here **Retry.backoff(2, ...)** permits at most **two retries after the initial attempt**, i.e., at most three attempts total. Filtering ensures **400/401/404 or decode errors** are not retried as transient errors. However, the example does not yet handle **Retry-After**, lacks a rate limiter, and should only be applied to GET operations confirmed safe.

### 8.2. Retry-After and deadlines

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
~~~

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: Tue, 15 Nov 1994 08:12:31 GMT
~~~

**Retry-After** can be **delay-seconds** (a non-negative integer number of seconds) or an **HTTP-date**. The status handler layer should preserve the header; the retry layer parses/validates it and decides:

\[
\text{delay}=\max(\text{local backoff with jitter},\ \text{valid Retry-After})
\]

If `Retry-After` asks to wait **30 seconds** while only **5 seconds** remain in the deadline, do not shorten it to 1 second to retry early. Stop the logical call and return a meaningful error, or enqueue the work into a deferred job with persistent state tracking if supported by business rules. Invalid values like **-1, 1.5, never**, or huge integers must be handled safely without overflowing into a 0 delay.

### 8.3. Retrying a proxy invocation can replay write operations

With interface:

~~~java
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.service.annotation.PostExchange;

@PostExchange("/v1/orders")
OrderDto createOrder(
        @RequestHeader("Idempotency-Key") String key,
        @RequestBody CreateOrderRequest payload);
~~~

This is an **illustrative method signature** meant for an appropriate HTTP interface. If a POST receives HTTP 504 or loses the response, the caller **cannot be certain** whether the server created the order. When retrying, use the **same Idempotency-Key for the same logical order** if supported by upstream—never generate a new key per attempt and never reuse a key across two distinct orders.

**Having an Idempotency-Key header does not guarantee deduplication automatically**: the server must implement and document key scope/TTL, handling of differing bodies, replay responses, and state reconciliation mechanisms.

### 8.4. Reactive publishers can replay requests upon subscription

~~~java
Mono<OrderDto> create = reactiveOrderApi.createOrder(key, payload);

// Two independent subscriptions can trigger two POSTs
// if the publisher is a standard cold HTTP publisher.
~~~

Do not arbitrarily use **share/cache/retry** to paper over idempotency problems. **cache()** alters publisher lifecycle and retains results per caching policy, not a server-side transaction deduplication mechanism. For write operations, clearly design **when requests are created**, **who owns the subscription**, and **whether replay is allowed**.

## 9. Observability: Attaching Instrumentation on the Underlying Client

HTTP Interface only represents endpoints as Java methods. To observe API latencies, statuses, errors, and trace correlation, instrument **RestClient/WebClient and the transport** using Micrometer/Spring Observation or an equivalent observability stack.

~~~mermaid
flowchart TD
    A["Business operation / span"] --> B["HTTP Interface proxy"]
    B --> C["RestClient / WebClient observations"]
    C --> D["Connector / transport metrics"]
    D --> E["DNS/TCP/TLS/pool/HTTP exchange"]
    C --> F["HTTP status + elapsed + error tags"]
    D --> G["Pool active/idle/pending + connect latency"]
    A --> H["Overall retry/deadline metrics"]
~~~

A dashboard measuring only **logical proxy method calls** cannot explain connection pool exhaustion; a dashboard measuring only **sockets** cannot tell whether business operations succeeded. Multiple complementary telemetry layers are required.

### 9.1. ObservationRegistry on RestClient

~~~java
import io.micrometer.observation.ObservationRegistry;
import org.springframework.web.client.RestClient;

RestClient restClient = RestClient.builder()
        .baseUrl("https://api.example.com")
        .observationRegistry(observationRegistry)
        .build();
~~~

**observationRegistry** here is an **ObservationRegistry** bean provided by the application or configured Micrometer setup. Attaching the registry lets observations emit through registered handlers; **it does not mean full tracing/metric export works automatically** without observation handlers, tracing bridges, or a suitable registry backend.

Spring Boot provides observability autoconfiguration depending on starters/versions; if constructing `RestClient` outside Spring, check that you attached the same registry and handlers. Do not create a detached registry with no listeners and expect dashboards to show data.

### 9.2. ObservationRegistry on WebClient

~~~java
import io.micrometer.observation.ObservationRegistry;
import org.springframework.web.reactive.function.client.WebClient;

WebClient webClient = WebClient.builder()
        .baseUrl("https://api.example.com")
        .observationRegistry(observationRegistry)
        .build();
~~~

When building a proxy via **WebClientAdapter.create(webClient)**, interface requests use the instrumented WebClient. With reactive pipelines, observations must run on the actual subscription path, not merely when the Java method returns a `Mono`.

### 9.3. Metric labels must be low-cardinality

Group telemetry by:

- **Upstream name**: catalog, payment, identity.
- **HTTP method**: GET/POST/PUT/DELETE.
- **Route template**: e.g. **/v1/products/{id}**, not the URL with real IDs.
- **Status group or specific status**: 2xx, 404, 429, 503.
- **Failure kind**: http_status, connect_timeout, pool_acquire_timeout, decode_error.
- **Retry attempt** and **deadline_exhausted** as gateway-specific metrics.

Never use **product IDs, emails, API keys, raw query strings, or full URLs containing signed tokens** as high-cardinality labels. When route templates are available from annotations/interfaces, use them instead of recording expanded URLs with variable IDs.

### 9.4. Recording timings with and without HTTP responses

| Metric | What It Helps Detect |
| --- | --- |
| **Logical operation duration** | Total time the app waits for an operation including retries/backoff. |
| **HTTP attempt duration** | Duration of one specific request; not necessarily the whole operation. |
| **Time to response headers** | Whether upstream responds with status slowly or quickly. |
| **Response body completion time** | Prolonged streaming/deserialization, dropped bodies. |
| **Connection pool active/idle/pending** | Whether the pool is saturated or reusing connections. |
| **Acquire time / connect latency / TLS time** | Local capacity, DNS/TCP/TLS bottlenecks. |
| **HTTP 429/503 rate** | Upstream quota limits or service outages. |
| **Transport/decode error rate** | Network failures or invalid payload contracts. |
| **Retry count / exhausted budget** | Detecting retry storms and prolonged failures. |

Distinguish a **true server 503 status** from a **client pool acquisition timeout**. Both can fail the caller, yet the fixes differ greatly: 503 may require load shedding per `Retry-After`; pool timeouts may require fixing concurrency, releasing response bodies, or reviewing pool sizing.

## 10. Tracing and Correlation IDs

An HTTP Interface method can take a **request ID** as a header parameter:

~~~java
@GetExchange("/v1/products/{id}")
ProductDto getProduct(
        @PathVariable("id") String productId,
        @RequestHeader("X-Request-Id") String requestId);
~~~

**requestId** must be generated/propagated by the application with clear rules; never use a fixed value for all requests. If distributed tracing is enabled with Micrometer Tracing/OpenTelemetry bridge, trace context can be injected into outbound requests via instrumentation; **do not assume the X-Request-Id header is automatically equivalent to traceparent**.

Recommended handling:

1. Keep one **logical operation ID** across all attempts.
2. Generate/propagate **trace/span IDs** via the observability framework rather than inventing custom formats unnecessarily.
3. If upstream returns **X-Request-Id** or a custom correlation header, capture it from responses/exceptions for reconciliation.
4. Never record access tokens, session cookies, or full signed URLs in tracing attributes.
5. If retries occur, distinguish the **logical operation span** from each **HTTP attempt span**; do not count retries as separate business operations.

### 10.1. Do not log request/response bodies by default

Bodies may contain customer data, transactions, or credentials. Logging filters and wiretaps generally have broader scope than status handlers, so exercise extra caution.

| Data | Should Log? | Notes |
| --- | --- | --- |
| Upstream name, route template | Yes | Without dynamic IDs/sensitive queries. |
| Method, status, latency | Yes | Can attach to metrics. |
| Retry count, timeout kind | Yes | Helps distinguish error sources. |
| Sanitized upstream request ID | Conditionally | Cap length and escape unusual characters. |
| Authorization/Cookie/API key | No | Redact/omit from logs and traces. |
| Full request/response body | Usually no | For special debugging, enforce size caps and data policies. |
| Full URL with signed query | No | Risks exposing access credentials. |

## 11. Interceptors, Filters, and Business Observability

Beyond `observationRegistry`, underlying clients allow adding request/response processing layers.

### 11.1. RestClient request interceptor

~~~java
import org.springframework.http.client.ClientHttpRequestInterceptor;
import org.springframework.web.client.RestClient;

ClientHttpRequestInterceptor clientTag = (request, body, execution) -> {
    request.getHeaders().set("X-Client-Id", "integration-catalog");
    return execution.execute(request, body);
};

RestClient client = RestClient.builder()
        .requestInterceptor(clientTag)
        .build();
~~~

An interceptor can attach stable headers or record technical milestones, yet **should not read the entire response body just to log it**. For large error responses, buffering destroys streaming and holds connections open longer. If an interceptor invokes transport multiple times, clearly understand idempotency and response cleanup.

### 11.2. WebClient filter

~~~java
import org.springframework.web.reactive.function.client.ExchangeFilterFunction;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

ExchangeFilterFunction traceTag =
        (request, next) -> next.exchange(request)
                .doOnNext(response -> {
                    int status = response.statusCode().value();
                    // Record status statistics; do not consume body here.
                    recordHttpStatus(status);
                });

WebClient client = WebClient.builder()
        .filter(traceTag)
        .build();
~~~

**recordHttpStatus** is an application-defined function. A filter reading only the status need not retain `DataBuffer` or touch the body. If a filter reads the body itself, ensure the body is consumed/released cleanly per lifecycle while callers still receive valid data when needed.

**ObservationRegistry** fits uniform metrics/spans; interceptors/filters fit controlled header attachment, policies, or custom tags. Avoid writing multiple duplicate logging layers that cause request/response bodies to be read repeatedly.

### 11.3. Errors should be normalized in the gateway, not scattered across controllers

If 10 services directly catch **WebClientResponseException** and log differently, policies fragment rapidly. Structure it as:

~~~text
Business service
    -> CatalogGateway
       -> HTTP Interface proxy
          -> RestClient / WebClient
             -> Transport
    <- ProductDto / DomainNotFound / PartnerHttpException
~~~

The gateway translates meaningful HTTP statuses into domain errors while keeping minimal metadata. On the underlying client, shared policies handle clear statuses; in the gateway, method/idempotency-aware rules decide fallbacks and retries. Controllers need not know Apache HttpClient or Reactor Netty internals.

## 12. Error Bodies, Empty Bodies, and Data Limits

An error response might look like:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Retry-After: 30
X-Request-Id: req-94c2

{"type":"https://api.example.com/problems/maintenance",
 "title":"Temporarily unavailable"}
~~~

Do not assume error bodies can be parsed into the 200 response DTO. A proxy method returning `ProductDto` does not mean a 503 body is also `ProductDto`. A response might:

- Return HTML from a reverse proxy.
- Have no body.
- Return malformed JSON or a different content type.
- Return an oversized body or compressed payload with a high expansion ratio.
- Arrive slowly or drop mid-stream after headers are received.

Prioritize classifying from **status, Retry-After, X-Request-Id**. When capturing an error summary, enforce byte limits, explicit charset/schema checks, and omit sensitive data.

### 12.1. Streaming holds resources longer than status arrival

With a WebClient proxy returning **Flux&lt;EventDto&gt;**, an HTTP request can stay active for minutes. **Receiving status 200** is only the initial stage. Until the `Flux` completes, cancels, or errors, the HTTP stream/connection can keep holding resources.

Never call **collectList()** on an unbounded stream and call it streaming; it can accumulate unboundedly. Never hand off `DataBuffer` across threads without managing ownership/release. If downstream is slow, enforce backpressure, bounded queues, and cancellation propagation to the source.

On a `RestClient` proxy returning DTOs/`byte[]`, most body conversions buffer data. For large file downloads, consider appropriate streaming APIs (e.g., `RestClient.exchange` or WebClient `bodyToFlux`/`DataBuffer`) rather than holding huge byte arrays in memory.

## 13. Authentication, Redirects, and Target Paths

Interfaces help inject data into URIs, yet do not guarantee every destination is safe.

~~~java
@GetExchange("/v1/products/{id}")
ProductDto findById(@PathVariable("id") String id);
~~~

**id** is business data, not an arbitrary full URL. When building the base URL, resolve scheme/host/port from trusted configuration; use URI template/encoding matching path-segment semantics per version. For IDs with slashes, percents, or Unicode, test the actual URI sent upstream.

Defensive rules:

1. Never accept a full URL from users when business logic only requires an ID.
2. Never put bearer tokens/API keys in URL query strings.
3. Credentials belonging to one upstream must not be automatically forwarded to another origin.
4. If the transport auto-follows redirects, enforce policies **re-validating scheme/host/port and IP before every hop** on endpoints with SSRF risk.
5. Never treat the final URL after a request finishes as proof of safety, because the request was already sent.
6. Keep TLS hostname verification and truststores properly enforced; never enable trust-all to bypass certificate errors.
7. Never treat **onStatus/defaultStatusHandler** as protection against redirects to untrusted hosts: handlers run after responses arrive, which may already be too late.

If the application calls multiple upstreams with different tokens/TLS policies, maintain **separate configured clients/proxies** aligned with trust boundaries.

## 14. Testing HTTP Interfaces and Underlying Clients

Maintain two layers of testing:

1. **Mock-level Spring tests** to verify annotation → URI/method/headers mapping, status handlers, and DTOs.
2. **Transport integration tests** running over real sockets to verify timeouts, TLS, proxies, pooling, redirects, truncated bodies, and cancellation.

**MockRestServiceServer** suits proxies built with `RestClientAdapter`, because it binds to `RestClient.Builder`. However, mock request factories do not open TCP sockets, so they **do not prove connect timeouts or pool acquisition timeouts**.

### 14.1. Testing a RestClient-backed HTTP Interface with MockRestServiceServer

JUnit 5 example for Spring 6.1+:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.support.RestClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

class CatalogHttpInterfaceTest {

    @Test
    void maps503AndPreservesRetryAfter() {
        RestClient.Builder builder = RestClient.builder()
                .baseUrl("https://api.example.com")
                .defaultStatusHandler(
                        status -> status.value() == 503,
                        (request, response) -> {
                            throw new PartnerHttpException(
                                    503,
                                    response.getHeaders().getFirst(
                                            "Retry-After"),
                                    response.getHeaders().getFirst(
                                            "X-Request-Id"));
                        });

        MockRestServiceServer server =
                MockRestServiceServer.bindTo(builder).build();
        RestClient restClient = builder.build();

        CatalogHttpApi proxy = HttpServiceProxyFactory
                .builderFor(RestClientAdapter.create(restClient))
                .build()
                .createClient(CatalogHttpApi.class);

        server.expect(requestTo(
                    "https://api.example.com/v1/products/SKU-42"))
                .andExpect(method(HttpMethod.GET))
                .andExpect(header("X-Request-Id", "logical-42"))
                .andRespond(withStatus(HttpStatus.SERVICE_UNAVAILABLE)
                        .header("Retry-After", "5")
                        .header("X-Request-Id", "partner-81"));

        PartnerHttpException error = assertThrows(
                PartnerHttpException.class,
                () -> proxy.getProduct("SKU-42", "logical-42"));

        assertEquals(503, error.status());
        assertEquals("5", error.retryAfter());
        assertEquals("partner-81", error.upstreamRequestId());
        server.verify();
    }
}
~~~

This test verifies everything from **interface annotations** to URL/headers and **`defaultStatusHandler`** executing through the proxy. It does not prove how Spring/Apache/Reactor Netty handle HTTP/2, DNS, connection pools, or real network timeouts.

### 14.2. Testing success and body validation

A 200 test should verify:

- URI path variables **expand accurately**, including contract-allowed special characters.
- Method, Accept, Content-Type, Authorization/Idempotency-Key are sent properly.
- Valid HTTP 200 JSON decodes into `ProductDto` accurately.
- Bodyless 204 is not parsed as a JSON object.
- 201 with Location/ETag is read accurately when the proxy method returns `ResponseEntity`.
- JSON bodies violating schema/types trigger conversion or validation errors, **and are not retried like 503**.

### 14.3. Testing WebClient proxies via a real server

With **WebClientAdapter**, use **MockWebServer**, **WireMock**, or **Reactor Netty HttpServer** to run a local server, then:

1. Configure `WebClient` with the local base URL and a production-like client connector.
2. Create the proxy via **HttpServiceProxyFactory.builderFor(WebClientAdapter.create(webClient))**.
3. Have the server return 503 with `Retry-After` and a request ID.
4. Assert **Mono** emits an error with the expected type/status/headers.
5. Have the server return 200 then intentionally drop the body to prove it surfaces as a body-consumption error.
6. For cancellation, verify no unintended requests/streams continue running.

Using `StepVerifier`, you can verify `onNext`/`onError` signals and timeouts without calling **block()** on a Netty event-loop thread. Pure Java logic like **`RetryAfterParser`** or policies does not need real networking to unit test, while socket tests remain necessary to verify transport.

### 14.4. Mandatory Test Matrix

| Scenario | What to Verify |
| --- | --- |
| **GET 200 + valid JSON** | Proxy invokes expected URL/method/headers; DTO valid. |
| **GET 404** | Domain not-found or exception per policy, not converted to 503. |
| **POST 409/412** | Conflict, no unconditional retry. |
| **HTTP 429 + Retry-After** | Preserves status/header; retry never fires earlier than permitted. |
| **HTTP 502/503/504** | Maps codes accurately; retries only safe methods/operations. |
| **HTTP 501** | Not auto-retried merely for being 5xx. |
| **HTTP 200 + malformed JSON** | Separate decode error, not turned into HTTP 5xx. |
| **200 then truncated body** | Does not report success merely because status arrived. |
| **Connect timeout** | Produces transport exception, no fake HTTP status. |
| **Pool acquire timeout** | Detects local contention, no retry storm. |
| **Response timeout** | Stops request/cleans up per deadline, no infinite resource retention. |
| **Reactive Mono subscribed twice** | HTTP attempts match subscriptions and policy; POST avoids duplicates. |
| **Retry + overall deadline** | Stops at max attempts / overall deadline. |
| **Redirect to disallowed host** | No request/credentials sent to forbidden host. |
| **Metrics/traces** | Low-cardinality route template labels, no leaked tokens. |
| **Proxy sharing underlying client** | Status/timeout/observability configs inherited consistently. |

### 14.5. Why checking only the exception is insufficient

A test returning a 503 exception of the right type can still miss:

- The HTTP client already followed a dangerous redirect before getting the error.
- Automatic retries sent an order-creation POST multiple times.
- An error body was read and buffered excessively large.
- A request kept running after the caller cancelled.
- Pool connections leaked because response bodies were never consumed.
- Metrics logged expanded routes containing IDs or tokens.

Therefore, in integration tests, **count actual requests received by upstream**, measure elapsed durations, and inspect resource states; asserting the exception message alone is not enough.

## 15. Design Scenario: One Proxy for Catalog and One Proxy for Payments

Suppose the application integrates two APIs:

~~~text
Catalog:
  GET /v1/products/{id}      -> 404 may mean not found.
  GET /v1/inventory/{sku}    -> 429 when quota exceeded.

Payments:
  POST /v1/payments          -> side-effecting, requires idempotency.
  GET  /v1/payments/{id}     -> reconciliation when outcome is unknown.
~~~

Never share one **RestClient/WebClient with a single default Authorization** across both origins. Instead:

| Component | Catalog | Payments |
| --- | --- | --- |
| HTTP Interface | `CatalogHttpApi` | `PaymentHttpApi` |
| Underlying client | Catalog RestClient/WebClient | Payment RestClient/WebClient |
| Base URL and credentials | Catalog host/token | Dedicated Payment host/token |
| Status policy | 404 domain, 429 quota, 503 transient | 409 conflict, 5xx/timeout may be unknown outcome |
| Retry | Conditional GETs, rate limits | POST only when server-supported idempotency exists |
| Timeouts | Small JSON reads, short SLA | Aligned with transaction/reconciliation deadlines |
| Observability | Product lookups, quota | Logical payment ID, idempotency attempts, reconciliation |
| Resource boundary | Pool/bulkhead sized for catalog | Isolated pool/bulkhead if isolation required |

When catalog returns 429, the gateway honors `Retry-After` and sheds load; do not let a small service's retry loop exhaust quota across the system. When payment returns 504, do not blindly resend POST because **the server may already have created the transaction**. Keep the same logical key and reconcile via payment ID or partner idempotency APIs.

### 15.1. One way to structure application layers

~~~mermaid
flowchart TD
    A["OrderService"] --> B["PaymentGateway / CatalogGateway"]
    B --> C["Strongly typed HTTP Interface proxy"]
    C --> D["Dedicated underlying client per upstream"]
    D --> E["Status handler, observation, timeout"]
    E --> F["Transport: TLS, connection pool, redirect"]
    B --> G["Domain error + idempotency + retry budget"]
    G --> H["Caller receives semantic outcome"]
~~~

The gateway bridges **HTTP semantics** with the **business contract**. Annotations keep methods/paths/bodies clean, the underlying client enforces I/O rules, and the gateway owns critical decisions such as not-found, conflict, retries, and reconciliation.

## 16. Production Deployment Checklist

1. **Know the active adapter**: synchronous `RestClientAdapter` or reactive `WebClientAdapter`; do not mix error-catching styles.
2. **Configure the underlying client before creating proxies**: base URL, credentials, status handlers, observation, transport.
3. **Distinguish status from transport**: server 408/429/5xx differ from no-HTTP-response timeouts.
4. **Preserve important statuses/headers** in the error model, especially `Retry-After` and upstream request IDs.
5. **Avoid overly broad default handlers** that shadow specific 404/429 rules; verify ordering and exception types.
6. **Pick sensible return types**: DTO when only body is needed, `ResponseEntity` when metadata is needed, `Mono/Flux` for reactive adapters.
7. **Do not treat `ResponseEntity` as bypassing 4xx/5xx**; error handlers can still throw exceptions.
8. **Layer timeouts**: pool acquire, connect, TLS, response, and overall deadline.
9. **Bound retries and load**: idempotency, replayable bodies, `Retry-After`, backoff+jitter, max attempts, circuit breakers/rate limiters.
10. **Never block Netty event loops**; use appropriate reactive operators and run blocking work only on bounded executors/schedulers.
11. **Release response bodies/streams** and propagate cancellation so connections return to the pool when possible.
12. **Observe via `ObservationRegistry` and transport metrics**, distinguishing logical calls from network attempts.
13. **Use route templates / low-cardinality tags**; never record dynamic IDs, Authorization, Cookie, signed URLs, or sensitive payloads.
14. **Verify URIs/redirects/TLS**, avoid sending credentials to new origins, and guard against SSRF on dynamic URLs.
15. **Test proxies alongside the real underlying client**, then add socket tests for timeouts, pools, redirects, TLS, and truncated bodies.
16. **Separate clients by upstream/business bulkhead** whenever quotas, credentials, timeouts, or error policies differ.

### Self-Check Questions

1. If you declare **@GetExchange** without configuring a connect timeout on the underlying client, does the annotation bound connection time automatically?
2. Why does **toEntity/ResponseEntity** not guarantee receiving status 404 as a return value?
3. How do RestClient-backed and WebClient-backed proxies differ in exceptions and execution timing?
4. If the server returns 429 with `Retry-After` 30 seconds while only 5 seconds remain in the caller's deadline, what should the retry policy decide?
5. What can subscribing twice to a **Mono&lt;OrderDto&gt;** cause for a POST?
6. When seeing many pool acquire timeouts with zero HTTP 503s, which layer should you investigate?
7. Why can attaching raw product IDs as a metric label cause operational issues?
8. Which parts of a proxy does `MockRestServiceServer` test, and why are socket-level tests still required?

**Conclusion:** **HTTP Interface only declares the HTTP call contract**, while the **underlying client governs status handling, timeouts, connection pooling, metrics, and tracing**. For reliable integrations, configure `RestClient`/`WebClient` at the right boundaries, normalize errors while preserving real statuses, manage deadlines/retries by business semantics, and observe both logical operations and network attempts. Proxies reduce boilerplate, yet **never replace network safety and idempotency principles**.

### References

- [Spring Framework — REST Clients and HTTP Interface](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html#rest-http-interface) — annotations, proxies, adapters, and client models.
- [Spring Framework — HTTP Service Client](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html#rest-http-interface) — using `@HttpExchange` and building proxies.
- [Spring Framework — HttpServiceProxyFactory](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/service/invoker/HttpServiceProxyFactory.html) — building proxies from HTTP exchange adapters.
- [Spring Framework — RestClient](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/client/RestClient.html) — status handling, observation, request factories.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html) — reactive HTTP client, status, body, observation.
- [Spring Framework — WebClient Configuration](https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-builder.html) — connectors, codecs, timeouts, and Reactor Netty resources.
- [Spring Framework — MockRestServiceServer](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/test/web/client/MockRestServiceServer.html) — testing clients/proxies without sockets.
- [Micrometer — Observation Concepts](https://docs.micrometer.io/micrometer/reference/observation/introduction.html) — ObservationRegistry, handlers, tracing, and metrics.
- [Reactor Netty — HTTP Client](https://projectreactor.io/docs/netty/release/reference/http-client.html) — connection pools, connect/response timeouts, and telemetry.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — statuses, Retry-After, methods, redirects, and idempotency.
