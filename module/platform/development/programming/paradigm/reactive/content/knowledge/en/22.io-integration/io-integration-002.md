# Reactive HTTP Clients and Connection Resource Management

In **REACTIVE_PROGRAMMING**, `Mono` and `Flux` pipelines connect asynchronous processing steps via the `Publisher–Subscriber` contract, demand, and cancellation. When an application calls an HTTP service, a reactive HTTP client allows the request, response body, and errors to participate directly in the pipeline. In the Spring WebFlux ecosystem, `WebClient` typically pairs with Reactor Netty to perform non-blocking I/O and manage the connection pool.

A reactive HTTP client must be configured and used with the proper lifecycle: reuse the client and pool, bound the number of connections and pending requests, set timeouts at the right layers, consume or release the response body, and handle cancellation when downstream no longer needs the data. These decisions directly affect application throughput, latency, and resilience.

## 1. An HTTP request is part of the reactive pipeline

`WebClient` provides a fluent API to describe a request. Methods such as `retrieve()` and `exchangeToMono()` return a Publisher; the request is typically executed upon subscription.

```java
Mono<User> user = webClient.get()
    .uri("/users/{id}", userId)
    .retrieve()
    .bodyToMono(User.class);
```

`bodyToMono(User.class)` decodes the response body into at most one `User`. For responses with multiple elements or streaming content, `bodyToFlux` can be used:

```java
Flux<PriceUpdate> updates = webClient.get()
    .uri("/prices/stream")
    .accept(MediaType.TEXT_EVENT_STREAM)
    .retrieve()
    .bodyToFlux(PriceUpdate.class);
```

In the second example, downstream consumes each `PriceUpdate` as elements are emitted. If the subscriber cancels or lowers demand, cancellation and backpressure can propagate through the pipeline to the client according to the capabilities of the transport and response source.

There is no need to call `.subscribe()` inside a controller or service just to trigger a request. Return the `Mono` or `Flux` to the caller so subscription, errors, and cancellation are managed within the same processing flow.

## 2. Creating and reusing WebClient

`WebClient` is designed to be reused. Do not create a new client per request unless there is a specific configuration reason, as doing so can defeat connection pooling and allocate excessive network resources.

```java
@Configuration
class HttpClientConfiguration {

    @Bean
    WebClient partnerWebClient() {
        return WebClient.builder()
            .baseUrl("https://partner.example")
            .defaultHeader(HttpHeaders.ACCEPT, MediaType.APPLICATION_JSON_VALUE)
            .build();
    }
}
```

When using Spring WebFlux's default connector, the application can let the framework manage client resources. If you need fine-grained configuration of Reactor Netty's connection pool and timeouts, create a dedicated `ConnectionProvider` and attach it to `HttpClient`.

## 3. Configuring a bounded connection pool

Opening a new TCP connection for every HTTP request is usually costly in time and resources. A connection pool allows reusing valid connections. However, the pool needs explicit bounds so the number of connections and waiting requests cannot grow unboundedly.

```java
ConnectionProvider connectionProvider = ConnectionProvider.builder("partner-pool")
    .maxConnections(100)
    .pendingAcquireMaxCount(200)
    .pendingAcquireTimeout(Duration.ofSeconds(2))
    .maxIdleTime(Duration.ofSeconds(30))
    .maxLifeTime(Duration.ofMinutes(5))
    .evictInBackground(Duration.ofSeconds(30))
    .build();

HttpClient httpClient = HttpClient.create(connectionProvider)
    .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 3_000)
    .responseTimeout(Duration.ofSeconds(5));

WebClient partnerClient = WebClient.builder()
    .baseUrl("https://partner.example")
    .clientConnector(new ReactorClientHttpConnector(httpClient))
    .build();
```

Key settings:

| Property | Meaning | Considerations |
|---|---|---|
| `maxConnections` | Maximum number of connections in the pool | Match the quota and capacity of the target service |
| `pendingAcquireMaxCount` | Maximum number of requests queued waiting for a connection | Bounds in-memory waiting requests |
| `pendingAcquireTimeout` | Maximum time to wait for a connection from the pool | Prevents requests from waiting indefinitely when the pool is busy |
| `maxIdleTime` | Time a connection is allowed to remain idle | Coordinate with server/proxy idle timeouts |
| `maxLifeTime` | Maximum lifetime of a connection | Helps rotate long-lived connections |
| `evictInBackground` | Interval for scanning connections to evict | Avoids keeping idle or expired connections longer than necessary |

`maxConnections` is not an overall request limit for the entire application. A single HTTP/2 connection can multiplex multiple streams; concurrent request limits also depend on the protocol, server, client, and pool. With HTTP/1.1, concurrent requests are more tightly bound to available connections.

When the pool reaches its limit, new requests may wait in the pending queue. If the queue is full or waits too long, the acquire operation terminates with an error. This is a resource protection mechanism; the application should translate that error into an overload response or handle it according to an appropriate policy.

## 4. Distinguishing different types of timeouts

An HTTP request has multiple phases, so a single timeout is not always sufficient for diagnostics:

1. **Pending acquire timeout:** time spent waiting to acquire a connection from the pool.
2. **Connect timeout:** time spent establishing a TCP connection to the server.
3. **Response timeout:** time limit between network read operations as configured in Reactor Netty.
4. **Operation timeout:** application-level overall deadline on the Publisher, which may cover pool waiting, connecting, sending the request, and reading the body.

Example:

```java
Mono<User> user = partnerClient.get()
    .uri("/users/{id}", userId)
    .retrieve()
    .bodyToMono(User.class)
    .timeout(Duration.ofSeconds(8));
```

`timeout` on the Publisher places an overall limit on the enclosed operation. If time expires before the Publisher emits a completion signal, it emits a timeout error and cancels the upstream subscription.

Reactor Netty's `responseTimeout` applies at the response-reading layer; it does not replace an overall deadline. A streaming response may keep running as long as data keeps arriving within the inter-read gap, even if total stream duration is much longer. If business requirements demand bounding the entire stream session, set a separate deadline or stopping condition.

Do not set every timeout to the same value without considering the time budget. For example, if pending acquire already consumes nearly the entire overall deadline, the request has little time left to connect and read the response. Allocate timeouts according to target latency and measure high percentiles in production.

## 5. Handling HTTP status codes and response bodies

With `retrieve()`, 4xx and 5xx statuses are converted by default into `WebClientResponseException`. You can customize error mapping with `onStatus`:

```java
Mono<User> user = partnerClient.get()
    .uri("/users/{id}", userId)
    .retrieve()
    .onStatus(HttpStatusCode::is4xxClientError, response ->
        response.bodyToMono(PartnerError.class)
            .defaultIfEmpty(new PartnerError("Client request rejected"))
            .map(body -> new PartnerClientException(
                response.statusCode(), body.message()
            ))
    )
    .onStatus(HttpStatusCode::is5xxServerError, response ->
        response.bodyToMono(PartnerError.class)
            .defaultIfEmpty(new PartnerError("Partner service failed"))
            .map(body -> new PartnerServerException(
                response.statusCode(), body.message()
            ))
    )
    .bodyToMono(User.class);
```

`PartnerError`, `PartnerClientException`, and `PartnerServerException` are application data/exception types. Reading the error body inside the callback lets you decode error details before turning them into an appropriate exception.

If you need complex decisions based on status, headers, or body, `exchangeToMono()` lets you inspect `ClientResponse` directly:

```java
Mono<User> user = partnerClient.get()
    .uri("/users/{id}", userId)
    .exchangeToMono(response -> {
        if (response.statusCode().is2xxSuccessful()) {
            return response.bodyToMono(User.class);
        }

        return response.bodyToMono(PartnerError.class)
            .defaultIfEmpty(new PartnerError("Unknown partner error"))
            .flatMap(body -> Mono.error(
                new PartnerException(response.statusCode(), body.message())
            ));
    });
```

When using `exchangeToMono` or `exchangeToFlux`, process the body inside the callback and return a Publisher representing the result. Do not retain `ClientResponse` for arbitrary use after the callback finishes. If the body is not needed, release/consume it via the appropriate API; an unhandled body can prevent connection reuse or retain resources longer than necessary.

## 6. Consuming the response body to release the connection

A connection can only be safely reused once the response body has been consumed or released according to client and transport rules. With `retrieve().bodyToMono(...)` and `bodyToFlux(...)`, Spring WebClient manages reading the body within the returned Publisher.

Avoid obtaining `ClientResponse`, reading headers, and discarding the body without a cleanup policy. For example, if you only need the status and not the content:

```java
Mono<HttpStatusCode> status = partnerClient.get()
    .uri("/health")
    .exchangeToMono(response ->
        response.releaseBody()
            .thenReturn(response.statusCode())
    );
```

`releaseBody()` requests releasing the unneeded body before passing the status downstream. When the body is needed, convert it to a data type with `bodyToMono` or `bodyToFlux`.

### DataBuffer and managed memory

In most cases, let WebClient decode the body into a DTO, string, or domain type. When working directly with `DataBuffer`, especially pooled buffers, adhere to ownership and release rules:

```java
Flux<byte[]> chunks = partnerClient.get()
    .uri("/download")
    .retrieve()
    .bodyToFlux(DataBuffer.class)
    .map(buffer -> {
        try {
            byte[] bytes = new byte[buffer.readableByteCount()];
            buffer.read(bytes);
            return bytes;
        } finally {
            DataBufferUtils.release(buffer);
        }
    })
    .doOnDiscard(DataBuffer.class, DataBufferUtils::release);
```

The mapper copies data into an independent `byte[]` and then releases the `DataBuffer`. `doOnDiscard` handles buffers dropped by upstream operators that support discard, such as upon cancellation or when elements are dropped from the pipeline. Only attach the hook when buffer ownership belongs to this pipeline and ensure the same buffer is not released twice.

If forwarding a `DataBuffer` downstream or holding a view referencing the underlying memory, do not release it immediately upon emission. Instead, transfer ownership or retain/release according to the contract of the API in use.

## 7. Streaming responses and backpressure

For large payloads or continuous streams, avoid collecting the entire response into a `Mono<List<T>>` unless necessary. `bodyToFlux` enables processing each element as it arrives:

```java
Flux<ServerSentEvent<PriceUpdate>> updates = partnerClient.get()
    .uri("/prices/events")
    .accept(MediaType.TEXT_EVENT_STREAM)
    .retrieve()
    .bodyToFlux(new ParameterizedTypeReference<ServerSentEvent<PriceUpdate>>() {});
```

Downstream can apply `map`, `filter`, `take`, `timeout`, or `onBackpressureBuffer` depending on semantics. When the subscriber lowers demand or cancels, further reading of the response can be throttled or stopped according to the protocol and transport.

Backpressure does not automatically guarantee that the server stops producing data. With HTTP streaming, the client can slow socket reads or cancel the request; the server and proxies may have their own buffers. If the external source cannot slow down, bound buffers, choose drop/latest if business rules allow, or persist data to durable storage.

## 8. Cancellation and connection lifecycle

Cancellation happens when downstream no longer needs results—for example, when the client closes the connection, the user cancels the operation, or `take(n)` has received enough elements. With WebClient, cancellation propagates through the body Publisher to the connector. Reactor Netty manages the response and connection according to protocol state; the connection can be returned to the pool if it is in a safe reusable state, or closed/evicted from the pool if it cannot be safely reused.

Do not manually close connections managed by WebClient. The application interacts with the body Publisher and lets the connector manage transport lifecycle. If the application manages external resources such as a target file, temporary file, or transaction, tie cleanup to `usingWhen`, `doFinally`, or an appropriate lifecycle mechanism.

Example stopping a stream after the required number of items:

```java
Flux<PriceUpdate> firstHundred = updates.take(100);
```

After 100 items, `take(100)` completes downstream and cancels upstream. This is one way to bound a read session; ensure business logic accepts stopping the response at that point.

## 9. Safe HTTP retries

HTTP requests can fail due to connection errors, timeouts, or service statuses. Retries are only appropriate when the failure is likely transient and resending the request is safe.

```java
Mono<Inventory> inventory = Mono.defer(() ->
        partnerClient.get()
            .uri("/inventory/{sku}", sku)
            .retrieve()
            .bodyToMono(Inventory.class)
    )
    .retryWhen(
        Retry.backoff(2, Duration.ofMillis(200))
            .maxBackoff(Duration.ofSeconds(2))
            .jitter(0.5)
            .filter(this::isTransientPartnerFailure)
    );
```

`Mono.defer` creates a fresh request Publisher for each subscription, while `Retry.backoff` limits the number of retries and spaces them out. `isTransientPartnerFailure` must distinguish transient errors from business errors such as 400 or 404.

For `POST`, `PATCH`, or write operations, a timeout does not prove the server did not execute the change. If the response is lost after the server succeeded in writing, retrying can create duplicate transactions. Use an idempotency key, request ID, or an API with idempotent semantics before automatically retrying.

Retries should also not exceed the overall request deadline. If the pool is saturated or the dependency is continuously failing, aggressive retries increase load. Combine backoff, jitter, retry limits, and an overall timeout; consider a circuit breaker or returning an overload error when the service can no longer serve requests.

## 10. Do not block on reactive processing threads

`WebClient` performs non-blocking I/O. Keep results as `Mono` or `Flux` instead of calling `.block()` inside a controller or in callbacks running on the event loop:

```java
// Reactive: return the Publisher for the framework to subscribe to.
@GetMapping("/users/{id}")
Mono<User> getUser(@PathVariable String id) {
    return partnerClient.get()
        .uri("/users/{id}", id)
        .retrieve()
        .bodyToMono(User.class);
}
```

If you need to integrate a legacy blocking library after receiving the response, wrap that specific call with `fromCallable` and shift it to `Schedulers.boundedElastic()`. Do not move the entire WebClient onto bounded elastic; doing so defeats non-blocking benefits and can unnecessarily increase thread counts.

## 11. Managing ConnectionProvider lifecycle

A custom-created `ConnectionProvider` is an application-level resource, not a per-request resource. Create it once, share it with the corresponding `HttpClient`/`WebClient`, and dispose of it on application shutdown.

```java
@Configuration
class PartnerHttpConfiguration {

    @Bean(destroyMethod = "dispose")
    ConnectionProvider partnerConnectionProvider() {
        return ConnectionProvider.builder("partner-pool")
            .maxConnections(100)
            .pendingAcquireMaxCount(200)
            .pendingAcquireTimeout(Duration.ofSeconds(2))
            .build();
    }

    @Bean
    WebClient partnerClient(ConnectionProvider partnerConnectionProvider) {
        HttpClient httpClient = HttpClient.create(partnerConnectionProvider)
            .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 3_000)
            .responseTimeout(Duration.ofSeconds(5));

        return WebClient.builder()
            .baseUrl("https://partner.example")
            .clientConnector(new ReactorClientHttpConnector(httpClient))
            .build();
    }
}
```

Spring calls `dispose()` when the bean is destroyed during shutdown. If using Reactor Netty global resources or Spring Boot's resource management, let the framework manage lifecycle according to its configuration. Avoid having both the framework dispose global resources and disposing them manually from multiple places.

Do not call `dispose()` after each request. Doing so closes the pool currently in use by other requests and breaks connection reuse.

## 12. Testing reactive HTTP clients

Test with a mock HTTP server such as MockWebServer or WireMock to control responses, statuses, delays, and connection closures. A basic test with MockWebServer:

```java
MockWebServer server = new MockWebServer();
server.enqueue(new MockResponse()
    .addHeader("Content-Type", "application/json")
    .setBody("{\"id\":\"u-42\",\"name\":\"An\"}"));
server.start();

try {
    WebClient client = WebClient.builder()
        .baseUrl(server.url("/").toString())
        .build();

    Mono<User> result = client.get()
        .uri("/users/u-42")
        .retrieve()
        .bodyToMono(User.class);

    StepVerifier.create(result)
        .expectNextMatches(user ->
            user.id().equals("u-42") && user.name().equals("An")
        )
        .verifyComplete();

    RecordedRequest request = server.takeRequest();
    assertEquals("GET", request.getMethod());
    assertEquals("/users/u-42", request.getPath());
} finally {
    server.shutdown();
}
```

`User` is an application DTO; MockWebServer is a test dependency. `StepVerifier` verifies reactive signals, while `RecordedRequest` verifies that the HTTP request was actually sent with the expected method and path.

Important scenarios that should have dedicated tests:

- 4xx/5xx statuses and error body content mapped properly.
- Empty or malformed response bodies.
- Connect timeout, response timeout, and overall deadline.
- Pool exhaustion, full pending queue, or acquire timeout.
- Retries occur the right number of times, only for allowed errors, and not for business errors.
- Cancellation while reading a streaming body.
- `DataBuffer` released on successful decode, error, or discard.
- Connection reused after the response body has been consumed.
- `ConnectionProvider` disposed on application shutdown.

For time-related tests, `StepVerifier.withVirtualTime` can be used for Reactor operators like `timeout` or application-added delays. Virtual time does not replace real socket, connection pool, or network timeout tests; those require a mock server and short, controlled timeouts.

## 13. Monitoring performance and connection issues

A reactive HTTP client needs metrics at both the pool layer and the request layer:

| Metric | Helps detect |
|---|---|
| Active connections | Number of connections currently in use |
| Idle connections | Pool reuse effectiveness and idle connections |
| Pending acquire count | Requests waiting to acquire a connection |
| Acquire latency/timeout | Pool saturation or connections held too long |
| Connect latency and connect errors | Network issues or server refusing connections |
| Response latency/status | Slow target service or error responses |
| Response body duration/bytes | Long-lived streams, large bodies, or slow consumers |
| Retry count | Unstable dependency or overly broad retry policy |
| Cancellation count | Caller cancellation, timeouts, or downstream no longer needing data |

If active connections stay at max and pending acquires grow, inspect concurrency, how long response bodies are held, and server capacity. If active connections are low while connect errors rise, the cause may lie in DNS, networking, or the server. If headers complete quickly yet reading the body takes a long time, observe body consumption time separately.

Do not increase `maxConnections` based solely on pending queue growth. Expanding the pool can overload the target server or exhaust client-side sockets. Tune based on throughput, latency, dependency limits, and system-wide resource budgets.

## 14. Common integration mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Creating WebClient/ConnectionProvider per request | Loses pooling, increases sockets and resource usage | Reuse application-level beans or clients |
| Reading status and discarding the response body | Connection hard to reuse, body resources retained | Use `releaseBody()` or consume the body |
| Calling `.block()` on the event loop | Blocks reactive processing threads and lowers throughput | Return `Mono`/`Flux`; isolate legacy blocking only on bounded elastic |
| Setting only response timeout | Pool acquire or connect can wait too long | Configure separate timeouts for acquire, connect, and overall deadline |
| Retrying all HTTP errors | Repeats 4xx errors or unsafe write operations | Filter transient errors, limit retries, and use idempotency keys |
| Growing the connection pool unboundedly | Puts pressure on both client and server | Set max connections, pending limits, and timeouts |
| Forgetting to release pooled DataBuffers | Native memory leaks | Use decoding APIs or release per ownership and discard paths |
| Disposing the pool after every request | Disrupts other requests and loses connection reuse | Dispose according to application lifecycle |

## 15. Production readiness checklist for HTTP clients

1. Are `WebClient` and `ConnectionProvider` reused rather than created per request?
2. Does the pool bound connections and pending acquires?
3. Are pending acquire, connect, response, and operation timeouts distinguished?
4. Is the response body always consumed or released?
5. Do `DataBuffer` or pooled payloads have clear ownership and cleanup?
6. Are streaming bodies consumed on demand with cancellation conditions?
7. Do retries filter errors, cap attempts, apply backoff/jitter, and preserve idempotency?
8. Are there no `.block()` calls on the event loop or inside the main reactive pipeline?
9. Does a custom `ConnectionProvider` have an explicit dispose lifecycle?
10. Do tests cover status mapping, timeouts, pool saturation, cancellation, and connection reuse?

A reactive HTTP client brings requests, response bodies, errors, and cancellation into the same `Mono`/`Flux` pipeline. To use it safely, reuse the client and a bounded connection pool, configure timeouts at the right layers, consume or release bodies, manage pooled buffers by ownership, and dispose resources at application lifecycle boundaries. Combining mock HTTP testing with pool and request metrics helps catch connection waiting, resource leaks, and dependency overload early.
