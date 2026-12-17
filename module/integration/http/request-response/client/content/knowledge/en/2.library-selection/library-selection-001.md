# Distinguishing Between the Convenience API and the Underlying Transport Library

In the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, the goal is not merely to call a URL, but to design a reliable HTTP client: constructing valid URIs, headers, and bodies; reading responses; handling authentication, timeouts, retries, and connections; as well as observing and testing abnormal network conditions. Therefore, before choosing a library, you must clearly separate the **API used by application code** from the **component that actually performs the HTTP transport**.

This lesson belongs to the **Library Selection** chapter and focuses on the question: *When calling `RestClient`, `WebClient`, or `HttpClient`, which component makes it convenient for developers to write requests, and which component opens sockets, establishes TLS, sends bytes, and manages connections?*

## 1. Learning Outcomes

After this lesson, you will be able to:

- Distinguish between a convenience API (application-layer API), a connection adapter, and an HTTP transport (transport engine).
- Identify the component responsible for URIs, headers, serialization, HTTP status codes, DNS, TLS, HTTP/2, and connection pools.
- Explain the relationship between JDK `HttpClient`, Spring `RestClient`, Spring `WebClient`, and transports such as JDK HttpClient, Apache HttpClient, and Reactor Netty.
- Choose the right layer for configuring timeouts, retries, proxies, TLS, and error observability.
- Swap the transport while keeping the high-level API call style intact, while knowing which behaviors must be re-tested.

## 2. Three Layers of an HTTP Call

Consider a familiar call:

```java
String json = restClient.get()
        .uri("/orders/{id}", 42)
        .retrieve()
        .body(String.class);
```

This code looks simple, but it does not tell you which library opens the socket, whether connections are reused, how proxies behave, or where the connection timeout is calculated. You need to look at it in three layers:

| Layer | Primary Role | Examples in Java/Spring | Questions When Configuring |
| --- | --- | --- | --- |
| **Convenience API / Application-facing API** | Expresses the method, URI, headers, body, JSON conversion, response reading, and status-handling rules; provides a synchronous or reactive API. | `RestClient`, `WebClient`; part of the public API of JDK `HttpClient`. | How will business code call it? How are 404 or 503 handled? |
| **Adapter / Bridge** | Translates calls from the high-level API to the interface of a specific HTTP engine. | Spring `ClientHttpRequestFactory` (for `RestClient`), `ClientHttpConnector` (for `WebClient`). | Which backend is plugged in? Where do we swap the backend? |
| **Transport / HTTP engine** | Executes network exchange: TCP connections, TLS, proxies, HTTP protocol, reading/writing data, and connection reuse depending on the implementation. | JDK `java.net.http.HttpClient`, Apache HttpClient 5, Reactor Netty, Jetty HttpClient. | Is there a pool? How are timeouts, TLS, HTTP/2, redirects, and DNS handled? |

Layering is a **separation of responsibilities**, not necessarily three independent libraries. For example, JDK's `java.net.http.HttpClient` both provides a direct API to build/send requests and uses the JDK HTTP engine. When used via Spring `RestClient`, a `JdkClientHttpRequestFactory` acts as the bridge.

```mermaid
flowchart TD
    A["Business code: fetch order"] --> B["Convenience API: RestClient or WebClient"]
    B --> C["Adapter: RequestFactory or ClientHttpConnector"]
    C --> D["HTTP transport: JDK, Apache, Reactor Netty, Jetty..."]
    D --> E["DNS / TCP / TLS / HTTP / connection"]
    E --> F["Remote service"]
    F --> E
    E --> D
    D --> C
    C --> B
    B --> A
```

Some responsibilities sit at the **boundary**: redirects, cookies, compression, authentication, or observability may be supported at both the high-level API and the transport. You cannot deduce the final configuration solely from the name `RestClient` or `WebClient`; you must inspect the adapter, the engine, and the configured policies.

## 3. Comparing Common Choices

| Choice Used in Application | Nature | Path to the Network | Processing Style |
| --- | --- | --- | --- |
| **JDK `HttpClient`** (`java.net.http`) | Direct HTTP-sending API that also uses the JDK implementation. | `HttpClient.send(...)` or `sendAsync(...)` → JDK HTTP engine. | Synchronous with `send`; asynchronous with `CompletableFuture` via `sendAsync`. |
| **Spring `RestClient`** | Fluent, synchronous HTTP API; convenient for Spring code and data conversion. | `RestClient` → `ClientHttpRequestFactory` → JDK/Apache/Jetty or a compatible implementation. | Caller waits for the result; `retrieve()` has a default HTTP error-handling policy. |
| **Spring `WebClient`** | Reactive HTTP API built on Reactor, supporting asynchronous pipelines and streaming. | `WebClient` → `ClientHttpConnector` → Reactor Netty/JDK/Jetty/Apache depending on configuration and libraries. | Returns `Mono`/`Flux`; HTTP work typically occurs upon subscription. |

**Key takeaway:** `WebClient` is not synonymous with Reactor Netty. Reactor Netty is a common transport for `WebClient`; another transport can be plugged in via a connector. Similarly, `RestClient` is not synonymous with Apache HttpClient or JDK HttpClient. The default backend may depend on the Spring version, libraries on the classpath, and application configuration; when operational requirements matter, **specify it explicitly** instead of guessing defaults.

You should not conclude that merely switching the API to reactive makes connections faster. Throughput also depends on resource usage, connection pools, downstream systems, the processing model, and whether `.block()` is called inside a reactive thread. `RestClient` can use a modern transport yet remain a synchronous API; `WebClient` returns reactive types yet can still be used in a thread-blocking manner.

## 4. Three Examples with the Same Goal, Different Layering

The following URLs are **illustrative addresses**, not assuming any real service exists there. The examples fit JDK 17+ and the corresponding Spring Framework 6.1+ APIs; snippets are placed in an application method/configuration context with imports omitted to focus on library boundaries.

### 4.1. Using JDK `HttpClient` Directly

```java
HttpClient httpClient = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://api.example.com/orders/42"))
        .timeout(Duration.ofSeconds(5))
        .header("Accept", "application/json")
        .GET()
        .build();

HttpResponse<String> response = httpClient.send(
        request, HttpResponse.BodyHandlers.ofString());

if (response.statusCode() >= 400) {
    throw new IllegalStateException(
            "HTTP " + response.statusCode() + ": " + response.body());
}

String json = response.body();
```

Here, the JDK provides both the request-building API and the transport implementation. `.connectTimeout(...)` belongs to the client configuration; `.timeout(...)` is the request timeout according to JDK semantics. These two values are **not implicitly an overall deadline** for the entire business operation, including retries and body processing.

Specifically, a `404` or `503` response **is still a normal HTTP response for `send(...)`**: the JDK returns an `HttpResponse` so the application can decide how to handle the status. I/O exceptions, timeouts, TLS failures, or thread interruptions are a separate group of errors. The client should be reused across multiple requests to have the opportunity to reuse connections.

### 4.2. Using Spring `RestClient` with the JDK Transport

```java
HttpClient jdkEngine = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

RestClient restClient = RestClient.builder()
        .baseUrl("https://api.example.com")
        .requestFactory(new JdkClientHttpRequestFactory(jdkEngine))
        .build();

String json = restClient.get()
        .uri("/orders/{id}", 42)
        .accept(MediaType.APPLICATION_JSON)
        .retrieve()
        .body(String.class);
```

Responsibility split in this example:

1. `RestClient` builds the URI from the base URL and the `{id}` variable, and manages the calling API and body reading.
2. `JdkClientHttpRequestFactory` translates Spring requests to JDK HttpClient.
3. `jdkEngine` handles connection transport and HTTP execution.

With `RestClient.retrieve()`, 4xx/5xx HTTP statuses are **by default converted into Spring exceptions** (such as `RestClientResponseException`); this can be customized with `onStatus(...)`. This is high-level API behavior, unlike the JDK `send(...)` example that returns an `HttpResponse` even on 4xx/5xx statuses.

To use Apache HttpClient 5, you can choose `HttpComponentsClientHttpRequestFactory` with a separately configured Apache client. **The `restClient.get().uri(...)` calling syntax can stay the same**, but the pool, proxy, TLS, redirects, and transport characteristics must be re-evaluated for the new backend. Some timeouts and observability mechanisms are also configured separately on the factory or engine and do not appear automatically from `RestClient`.

### 4.3. Using Spring `WebClient` with Reactor Netty

```java
ConnectionProvider pool = ConnectionProvider.builder("partner-api")
        .maxConnections(50)
        .pendingAcquireTimeout(Duration.ofSeconds(1))
        .build();

reactor.netty.http.client.HttpClient nettyEngine =
        reactor.netty.http.client.HttpClient.create(pool)
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 2_000)
                .responseTimeout(Duration.ofSeconds(5));

WebClient webClient = WebClient.builder()
        .baseUrl("https://api.example.com")
        .clientConnector(new ReactorClientHttpConnector(nettyEngine))
        .build();

Mono<String> result = webClient.get()
        .uri("/orders/{id}", 42)
        .retrieve()
        .bodyToMono(String.class);
```

Here:

- `WebClient` assembles the HTTP request and converts the response into a `Mono<String>`.
- `ReactorClientHttpConnector` connects the Spring API to Reactor Netty.
- `ConnectionProvider` manages pool resources, while `nettyEngine` handles connections, protocol, and timeouts at its layer.

`Mono` describes a sequence of operations: without a subscription or appropriate terminal operation, the request is usually not executed yet. Do not call `.block()` on an event loop serving reactive requests. In long-running applications, manage the lifecycle and dispose of `ConnectionProvider` when the application shuts down; do not create a new pool per request.

Reactor Netty's `responseTimeout(...)` controls response waiting time at the transport layer according to Reactor Netty's own semantics; it **does not fully replace** a deadline for the entire business flow, especially when pool wait time, retries, reading/transforming data, and other operations are involved. `WebClient.retrieve()` also maps 4xx/5xx to errors (`WebClientResponseException`) by default, which can be customized via `onStatus(...)` or replaced by `exchangeToMono(...)` to handle the response manually.

## 5. Placing Responsibilities in the Right Layer

When designing a reliable HTTP client, each requirement should be attached to the appropriate configuration or testing layer:

| Concern | Reasonable Starting Point | What Needs Verification |
| --- | --- | --- |
| URI, path/query, headers, `Content-Type`, `Accept`, JSON | Convenience API, codecs, and request configuration | Special character encoding, payload structure, schema compatibility. |
| Reading body, classifying 2xx/4xx/5xx, business exception mapping | Convenience API and service layer | 404 may be a valid "not found"; 401/403 should not be retried blindly. |
| DNS, TCP connect, TLS, certificates, proxy, HTTP/1.1/HTTP/2 | Transport and network configuration | TLS handshake failures, proxies, endpoint changes, version negotiation. |
| Connection pool, reuse, connection limits, connection wait queue | Transport and shared resources | Pool saturation, connection leaks, keep-alive, backend closing idle connections. |
| Connect timeout, response/read timeout, pool wait time | Transport / factory / connector depending on the library | Measure and simulate each phase separately; identical setting names do not guarantee identical semantics. |
| Overall operation deadline including retries | Application orchestration layer / reactive pipeline | Total duration does not exceed latency budget; proper cancellation upon expiration. |
| Retry, backoff, jitter, circuit breaker | Policy at application layer or resilience component, coordinating with transport | Retry only transient errors and safe/idempotent operations; cap attempts and duration. |
| Metrics, traces, logs | Instrumentation at API/facade, interceptor/filter, and transport | Ability to correlate status, latency, pool metrics, trace IDs; no leaking of tokens or sensitive data. |
| Authentication | API/headers, credential provider; TLS at transport | Bearer tokens, token refresh, mTLS, and proxy auth are distinct mechanisms. |

### 5.1. Timeout Is Not a Single Knob

A call to `GET /orders/42` may go through: waiting for a pool slot → DNS → TCP connect → TLS handshake → sending the request → waiting for/reading the response → decoding the body. Setting only `connectTimeout = 2s` does not bound the other phases. Setting only `responseTimeout = 5s` does not necessarily constrain every phase and every retry either.

For example, the business budget is 8 seconds, each attempt has a 5-second transport timeout, and it is retried twice. Without an overall deadline, the actual elapsed time can exceed 8 seconds due to added pool wait and backoff. A reliable design needs both an **overall time budget** and appropriate limits per phase, while verifying the exact semantics of the chosen transport.

### 5.2. Retries Are Not Automatically Safe

A `SocketTimeoutException` or a closed connection does not prove the server has not processed the request. With `POST /payments`, the client might lose the response **after** the server has already recorded the payment. Retrying without an idempotency key risks creating duplicate transactions.

Distinguish between:

- **HTTP response received:** `429` and `503` may be transient errors; check `Retry-After`, retry limits, backoff with jitter, and operation idempotency.
- **Network exception/timeout:** does not confirm the server has not processed the request; design safely for operations with side effects.
- **HTTP 400/401/403:** usually requires fixing the request, credentials, or permissions; retrying verbatim is usually futile.

The transport may have low-level automatic recovery mechanisms for certain errors; **do not rely on assumptions about default retries** when switching libraries. The business retry policy must be explicit and independently tested.

### 5.3. Observability on Both Sides of the Adapter

Logs at the high-level API show: method, URI template, status, correlation ID, and the translated exception. Metrics at the transport show: active connections, requests waiting on the pool, connect/TLS errors, per-phase timing, or reused connection counts (depending on the engine and configuration).

If the application reports a timeout while the server sees no request, first check whether the request was waiting on the pool, DNS, TCP connect, or TLS. If the server returned `503`, that is an HTTP response with a status, not a TCP establishment failure. Propagate trace/correlation IDs end-to-end to connect both perspectives; mask tokens, cookies, and sensitive payloads in logs.

## 6. When Changing Libraries, What Stays the Same and What Changes?

Suppose a project currently uses `RestClient` over JDK HttpClient and needs to switch to Apache HttpClient 5 due to specific pool/proxy management requirements.

**Usually stays the same:** business code calling `get()`, `uri()`, `header()`, `retrieve()`, DTOs, most JSON converters, and Spring status conventions.

**Must be re-examined:** how timeouts, redirects, cookies, proxies, TLS/truststores, pool sizing and lifecycle, HTTP version, network-layer instrumentation, I/O exception types, and broken-connection behavior are configured. Even if the high-level API is unchanged, behavior under abnormal network conditions can change.

Controlled backend replacement process:

1. Record the actual backend currently in use along with JDK/Spring/transport versions and active configurations.
2. Create the new engine with explicit configuration; wire it into the appropriate `ClientHttpRequestFactory` or `ClientHttpConnector`.
3. Verify the application contract: URI encoding, headers, JSON, 2xx/4xx/5xx, empty responses, and streaming (if applicable).
4. Test against a mock HTTP server running over a real network for scenarios: connection refused, slow response, server closing connection, incomplete response, redirects, and pool saturation; add TLS/proxy if the system uses them.
5. Observe latency, error rates, connection counts, and request cancellation; tune timeouts, pools, and retries to meet system targets.

`MockRestServiceServer` or mocking `ExchangeFunction` is useful for verifying how the application builds and interprets requests. However, mocks bypass sockets and TLS and are therefore **not sufficient** to validate connect timeouts, connection pools, proxies, or behavior when the server drops connections. Those issues require tests using the real transport against a controllable server (such as WireMock or MockWebServer).

## 7. Guidance for Choosing by Scenario

| Context | Starting Direction | Rationale and Notes |
| --- | --- | --- |
| Small Java app, minimal dependencies, calling a few APIs synchronously/asynchronously in a simple way | JDK `HttpClient` directly | Built into JDK since JDK 11; the application actively handles status codes, serialization, retries, and policies. |
| Spring MVC app or synchronous service wanting a fluent API and JSON conversion integration | Spring `RestClient` with an explicitly chosen `ClientHttpRequestFactory` | Clean application API; the transport can be swapped based on pool, proxy, TLS, and operational requirements. |
| Reactive application needing streaming, composition, and backpressure | Spring `WebClient` with an appropriate connector, typically Reactor Netty | Keep the reactive chain from blocking the event loop; manage pool and timeouts at the transport. |
| Specific requirements for pooling, proxies, TLS, or HTTP protocol | Choose the engine that meets the requirements and wire it into the appropriate API | Read the documentation and test the **actual implementation**, do not choose by facade name alone. |

When evaluating libraries, draft a requirements table first: sync/async/reactive API; Java/Spring version; HTTP/2; proxy/mTLS; pool; deadlines; retries; metrics/tracing; lifecycle; and fault-testing capability. Syntax familiarity is only one criterion.

## 8. Common Pitfalls

**"Using WebClient definitely means running Reactor Netty."** Incorrect: the connector can be configured differently. Inspect the `WebClient` bean, dependencies, and chosen connector.

**"RestClient manages all timeouts and pools by itself."** `RestClient` provides an application-layer API; effective timeouts and pooling depend on the request factory and transport. Each engine has its own characteristics and configuration API.

**"Receiving HTTP 500 always throws an IOException."** False across many APIs: HTTP 500 is a received response; JDK `send()` returns the status, whereas `RestClient.retrieve()` or `WebClient.retrieve()` typically maps error statuses to API-layer exceptions.

**"Switching from JDK to Apache is just changing imports."** You must verify connection behavior, TLS, redirects, timeouts, pools, and exceptions, even if the business calling signatures stay the same.

**"Creating a new HTTP client per request is safer."** This incurs resource-creation overhead and reduces connection reuse. Manage the client/engine and pool as shared resources with a clear lifecycle suited to the application scope.

## 9. Self-Check and Practice Exercise

**Question 1.** In the chain `WebClient → ReactorClientHttpConnector → Reactor Netty → TCP/TLS`, which component provides `.bodyToMono(...)`, and which component configures the pool?  
**Answer:** `WebClient` provides `.bodyToMono(...)`; Reactor Netty uses `ConnectionProvider` to manage the pool. The connector bridges the two.

**Question 2.** For the same endpoint returning 404, do `HttpClient.send()` and `RestClient.retrieve().body(...)` behave the same by default?  
**Answer:** No. JDK `send()` returns an `HttpResponse` containing status 404; Spring `RestClient.retrieve()` maps 4xx to an exception by default. The application can customize this handling.

**Question 3.** With `connectTimeout = 2s` and `responseTimeout = 5s`, a task still takes 15s when downstream is overloaded. Why might this happen?  
**Hint:** Check pool wait time, DNS/TLS, time across retries, backoff, and the lack of an overall deadline; also verify what `responseTimeout` specifically means for the engine in use.

**Practice Exercise:** In a Spring application, write a `RestClient` using `JdkClientHttpRequestFactory`. Observe `200`, `404`, `503` responses and mid-stream server connection drops. Then switch to `HttpComponentsClientHttpRequestFactory` with Apache HttpClient 5 while keeping the `restClient.get().uri(...).retrieve()` calling code unchanged. Compare status mapping, exceptions, timeouts, connection reuse, and network logs; explain which aspects belong to the facade, adapter, or transport.

> **Remember:** The convenience API determines *how application code expresses an HTTP call*; the adapter determines *which engine receives the call*; the transport determines *how the HTTP call is executed over the network*. A reliable HTTP client must configure and test all three layers.
