# Bridging HTTP Requests to RSocket Calls and Managing Cancellation

An API gateway can receive HTTP requests from browsers or mobile apps and invoke internal services over RSocket. The gateway translates the path, query, body, and selected headers into an RSocket route, data, and metadata. Results from RSocket are turned into an HTTP response.

When an HTTP endpoint returns a `Mono` or `Flux` directly, WebFlux manages the response subscription. If the HTTP client disconnects or cancels reading the stream, the cancellation signal can propagate back through Reactor to the RSocket call. The RSocket client then sends a `CANCEL` frame for the corresponding interaction; the responder receives the frame and cancels the stream subscription.

For this mechanism to work, the gateway must keep the call within the same reactive pipeline. If you manually call `subscribe()`, `block()`, cache the stream, or detach work into a background task, the lifecycle of the RSocket call may no longer be tied to the HTTP request.

## 1. HTTP-to-RSocket Gateway Architecture

The gateway has two responsibilities:

- Translating the HTTP contract into the RSocket route and payload contract.
- Managing the downstream call lifetime according to the HTTP request, including timeouts, cancellation, and cleanup.

Consider a system with an HTTP API for orders and a backing Order service:

~~~text
HTTP Client
    |
    | GET /api/orders/42/events
    v
Spring WebFlux Gateway
    |
    | route("orders.events")
    | data(OrderEventsQuery)
    v
RSocketRequester
    |
    | REQUEST_STREAM
    v
Order Service
    |
    | Flux<OrderEvent>
    v
RSocketRequester
    |
    | Flux<OrderEvent>
    v
WebFlux HTTP response (NDJSON)
    |
    v
HTTP Client
~~~

One HTTP request typically corresponds to one RSocket interaction over a shared connection. An RSocket connection can serve many concurrent HTTP requests; each interaction has its own stream ID.

## 2. Choosing the Interaction Model Matching HTTP

Spring `RSocketRequester` determines the interaction based on input cardinality and result type. Choosing the right cardinality helps the gateway preserve HTTP semantics:

| HTTP API | RSocket interaction | Spring API | Purpose |
| --- | --- | --- | --- |
| GET a single resource | Request-Response | `retrieveMono(Type.class)` | One request, at most one response. |
| GET an event feed or continuous results | Request-Stream | `retrieveFlux(Type.class)` | One request, many responses. |
| POST a stream of data and receive incremental results | Request-Channel | `data(inputFlux, Item.class).retrieveFlux(...)` | Bidirectional request and response streams. |
| Send a notification without confirmation | Fire-and-Forget | `send()` | One-way best-effort send. |

Do not use Fire-and-Forget for endpoints needing business confirmation. `send()` completes when the message is sent per the API; it does not prove the responder processed or committed the data. If HTTP must return a stronger guarantee, use Request-Response with an application-defined acknowledgement response.

Example endpoint that only emits a best-effort notification:

Suppose the controller has been injected with a requester to Notification Service:

~~~java
public record Notification(String recipient, String message) {}

@PostMapping("/api/notifications")
Mono<ResponseEntity<Void>> notify(
        @RequestBody Notification notification) {

    return notificationRequester
        .route("notifications.publish")
        .data(notification)
        .send()
        .thenReturn(ResponseEntity.accepted().<Void>build());
}
~~~

HTTP 202 here only indicates that the gateway completed the send operation per the RSocket API. It is not an acknowledgement that the receiving service stored or processed the notification.

## 3. Configuring a Shared RSocketRequester

The gateway needs WebFlux and RSocket dependencies. When using Spring Boot dependency management, let the BOM manage Spring and Reactor versions:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-webflux</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-rsocket</artifactId>
    </dependency>
</dependencies>
~~~

Create `RSocketStrategies` with codecs for DTOs and a requester to the Order service:

~~~java
@Configuration
public class RSocketClientConfiguration {

    @Bean
    RSocketStrategies rsocketStrategies() {
        return RSocketStrategies.builder()
            .encoders(encoders ->
                encoders.add(new Jackson2JsonEncoder()))
            .decoders(decoders ->
                decoders.add(new Jackson2JsonDecoder()))
            .build();
    }

    @Bean
    RSocketRequester orderRequester(
            RSocketStrategies strategies,
            Environment environment) {

        String host = environment.getRequiredProperty(
            "services.order.rsocket.host"
        );
        int port = environment.getRequiredProperty(
            "services.order.rsocket.port",
            Integer.class
        );

        return RSocketRequester.builder()
            .rsocketStrategies(strategies)
            .tcp(host, port);
    }
}
~~~

The example uses TCP. You can use `webSocket(URI)` if the target service exposes RSocket over WebSocket. `RSocketRequester` is configured once and can be injected into multiple controllers; the connection is established on the first request and reused thereafter.

Properties:

~~~yaml
services:
  order:
    rsocket:
      host: order-service
      port: 7000
~~~

If the application needs CBOR, metadata codecs, tracing, or authentication encoders, add them to the same `RSocketStrategies`. Client and server must agree on payload MIME types and schemas.

## 4. Translating HTTP GET into Request-Response

Suppose the HTTP API is:

~~~http
GET /api/orders/42
Accept: application/json
~~~

The gateway extracts the order ID from the path, builds the request DTO, and calls the `orders.get` route:

~~~java
public record GetOrder(UUID orderId) {}

public record OrderView(
    UUID id,
    String status,
    BigDecimal total
) {}

@RestController
@RequestMapping("/api/orders")
public class OrderGatewayController {

    private final RSocketRequester orderRequester;

    public OrderGatewayController(RSocketRequester orderRequester) {
        this.orderRequester = orderRequester;
    }

    @GetMapping("/{id}")
    Mono<ResponseEntity<OrderView>> getOrder(
            @PathVariable UUID id) {

        return orderRequester
            .route("orders.get")
            .data(new GetOrder(id))
            .retrieveMono(OrderView.class)
            .timeout(Duration.ofSeconds(3))
            .map(ResponseEntity::ok)
            .onErrorMap(
                TimeoutException.class,
                error -> new ResponseStatusException(
                    HttpStatus.GATEWAY_TIMEOUT,
                    "Order service timed out",
                    error
                )
            );
    }
}
~~~

In the Order service, the route can be handled with `@MessageMapping`:

~~~java
@Controller
public class OrderRSocketController {

    private final OrderService orderService;

    public OrderRSocketController(OrderService orderService) {
        this.orderService = orderService;
    }

    @MessageMapping("orders.get")
    Mono<OrderView> getOrder(GetOrder request) {
        return orderService.findById(request.orderId());
    }
}
~~~

`retrieveMono` keeps the call reactive. If the HTTP request is cancelled while the RSocket response has not arrived, cancellation can propagate down to the pending interaction. If downstream times out, Reactor cancels the upstream subscription and emits `TimeoutException` for the gateway to map to HTTP 504.

## 5. Translating HTTP GET Stream into Request-Stream

For event feeds, HTTP clients need each event as soon as data is available. Use NDJSON or Server-Sent Events instead of waiting for the entire list:

~~~http
GET /api/orders/42/events
Accept: application/x-ndjson
~~~

The gateway returns the `Flux` from RSocket directly:

~~~java
public record OrderEventsQuery(UUID orderId) {}

public record OrderEvent(
    UUID eventId,
    UUID orderId,
    String type,
    Instant occurredAt
) {}

@GetMapping(
    value = "/{id}/events",
    produces = MediaType.APPLICATION_NDJSON_VALUE
)
Flux<OrderEvent> orderEvents(@PathVariable UUID id) {
    return orderRequester
        .route("orders.events")
        .data(new OrderEventsQuery(id))
        .retrieveFlux(OrderEvent.class)
        .doOnCancel(() ->
            log.info("HTTP consumer cancelled order event stream: {}", id))
        .doFinally(signal ->
            log.debug("Order event stream ended: orderId={}, signal={}",
                id, signal));
}
~~~

Responder:

~~~java
@MessageMapping("orders.events")
Flux<OrderEvent> orderEvents(OrderEventsQuery query) {
    return orderService.watchEvents(query.orderId());
}
~~~

Because the input request is a single object and the result is a `Flux`, Spring selects Request-Stream. WebFlux writes elements as they arrive instead of requiring the gateway to buffer the entire stream in memory.

With `text/event-stream`, you can return `Flux<ServerSentEvent<OrderEvent>>` to include event IDs, event names, and comment heartbeats. With NDJSON, each event is encoded as a single JSON object per line.

## 6. Translating HTTP Body Stream into Request-Channel

Some APIs accept large data streams, such as chunked file uploads or sensor data ingestion. WebFlux can decode the request body into `Flux<UploadChunk>`, and the gateway sends this stream to RSocket:

~~~http
POST /api/uploads
Content-Type: application/x-ndjson
Accept: application/x-ndjson

{"uploadId":"u-42","sequence":0,"content":"..."}
{"uploadId":"u-42","sequence":1,"content":"..."}
{"uploadId":"u-42","sequence":2,"content":"..."}
~~~

Gateway:

~~~java
public record UploadChunk(
    UUID uploadId,
    long sequence,
    byte[] content
) {}

public record UploadAck(
    UUID uploadId,
    long sequence,
    String status
) {}

@PostMapping(
    value = "/api/uploads",
    consumes = MediaType.APPLICATION_NDJSON_VALUE,
    produces = MediaType.APPLICATION_NDJSON_VALUE
)
Flux<UploadAck> upload(
        @RequestBody Flux<UploadChunk> chunks) {

    return orderRequester
        .route("files.upload")
        .data(chunks, UploadChunk.class)
        .retrieveFlux(UploadAck.class)
        .doOnCancel(() -> log.info("Upload HTTP stream cancelled"))
        .doFinally(signal ->
            log.debug("Upload channel terminated: {}", signal));
}
~~~

Responder:

~~~java
@MessageMapping("files.upload")
Flux<UploadAck> upload(Flux<UploadChunk> chunks) {
    return chunks.concatMap(fileService::acceptChunk);
}
~~~

Both input and output are streams, so this is Request-Channel. `concatMap` processes each chunk sequentially and waits for the previous chunk's result before moving to the next. If parallel processing is required, `flatMap` with bounded concurrency can be used, and chunk ordering/acknowledgement guarantees must be defined.

For the HTTP body to actually be read as a stream, the client must send a streaming format such as NDJSON, and the server must keep it as a `Flux` instead of turning the body into a `List` or calling `collectList()`. Limit chunk size, total upload size, duration, and concurrent uploads at both the gateway and the target service.

## 7. How Cancellation Travels from HTTP to RSocket

When the HTTP client closes the connection or cancels reading the response subscription, WebFlux detects that writing the response can no longer continue and cancels the subscription of the publisher returned by the controller. If that publisher directly wraps `RSocketRequester`, Reactor propagates cancellation upstream to the RSocket client.

~~~text
HTTP Client          WebFlux Gateway       RSocket Client       RSocket Server
    |                       |                     |                    |
    | GET /events           |                     |                    |
    |---------------------->|                     |                    |
    |                       | retrieveFlux()      |                    |
    |                       |-------------------->| REQUEST_STREAM     |
    |                       |                     |------------------->|
    |                       |                     |                    |
    |<----------------------|<--------------------|<----- PAYLOAD ------|
    |<----------------------|<--------------------|<----- PAYLOAD ------|
    |                       |                     |                    |
    X client disconnect     |                     |                    |
    |                       | cancel subscription |                    |
    |                       |-------------------->| CANCEL             |
    |                       |                     |------------------->|
    |                       |                     |   cancel publisher |
    |                       |                     |                    |
~~~

RSocket uses the `CANCEL` frame (type `0x09`) to cancel an active stream. For Request-Stream, once the responder receives CANCEL, that stream terminates. For Request-Response, the requester can also send CANCEL if the response has not arrived yet. For Request-Channel, cancellation terminates the bidirectional interaction.

Key points to remember:

- CANCEL is scoped to the stream ID of one interaction; it does not close the entire RSocket connection.
- Multiple HTTP requests can share one RSocket connection; cancelling one HTTP request should cancel only its corresponding RSocket stream.
- Cancellation is a cooperative signal. It asks the publisher to stop emitting data and release resources; it does not undo side effects that already occurred.
- If an HTTP proxy or gateway buffers responses, the server may detect client disconnect later.
- If downstream has already completed before the HTTP client disconnects, there is no longer a stream to cancel.

## 8. Handling Cancellation on the RSocket Responder Side

Reactive publishers should honor cancellation and release subscriptions or per-request resources. You can use `doOnCancel` to observe cancellation and `doFinally` to record any termination type:

~~~java
@MessageMapping("orders.events")
Flux<OrderEvent> orderEvents(OrderEventsQuery query) {
    return orderService.watchEvents(query.orderId())
        .doOnCancel(() ->
            log.info("RSocket stream cancelled: {}", query.orderId()))
        .doFinally(signal ->
            metrics.recordStreamTermination(signal.name()));
}
~~~

`doOnCancel` runs only when the subscription is cancelled. `doFinally` runs when the stream completes, errors, or is cancelled and receives the corresponding `SignalType`. Cleanup callbacks must be fast, safe if called repeatedly, and never perform blocking operations on the event loop.

If a stream opens a dedicated asynchronous resource such as a broker subscription, cursor, or watcher, manage the resource using `usingWhen`:

~~~java
Flux<OrderEvent> watch(UUID orderId) {
    return Flux.usingWhen(
        watcherRegistry.open(orderId),
        WatchHandle::events,
        WatchHandle::close,
        (handle, error) -> handle.close(),
        WatchHandle::close
    );
}
~~~

`WatchHandle` is an application-defined abstraction; `close()` returns `Publisher<Void>`. `usingWhen` invokes cleanup on completion, error, or cancellation. This is preferable to opening a resource manually and merely logging inside `doOnCancel`.

Do not launch an independent `subscribe()` inside the responder to keep processing the stream after the handler returns. A detached subscription is no longer managed by RSocket; CANCEL may stop the response stream without stopping that background task.

## 9. Protocol Stream Cancellation vs. Business Task Cancellation

RSocket CANCEL stops an active interaction on the connection. It is not a command to cancel a durable job already queued or saved in a database.

For example:

- A client listening to an upload progress stream closes the browser tab: cancelling the progress stream makes sense.
- A client submitted a report-generation request, the server queued the job, and then the HTTP request ended: CANCEL on the initial request does not automatically delete the persisted job.
- A user wants to stop a running job after receiving HTTP 202: a dedicated business API is needed to cancel the job.

You can design an endpoint:

~~~http
DELETE /api/jobs/9f2a
~~~

The gateway sends a command to a dedicated route:

~~~java
public record CancelJob(UUID jobId) {}

public record CancelJobResult(
    UUID jobId,
    boolean accepted
) {}

@DeleteMapping("/api/jobs/{id}")
Mono<ResponseEntity<CancelJobResult>> cancelJob(
        @PathVariable UUID id) {

    return orderRequester
        .route("jobs.cancel")
        .data(new CancelJob(id))
        .retrieveMono(CancelJobResult.class)
        .map(result -> ResponseEntity.accepted().body(result));
}
~~~

This is a business request with a job identifier and a confirmation result. It differs from the automatic CANCEL frame tied to a stream subscription. The service must verify cancellation authorization, current state, and command idempotency.

## 10. Timeouts Can Also Trigger Cancellation

Gateway timeouts should be distinguished by scope:

| Timeout type | Example | Effect |
| --- | --- | --- |
| RSocket connection | Cannot establish transport or SETUP | No business request streams can be maintained. |
| Request-Response deadline | Waiting for `orders.get` over 3 seconds | `Mono.timeout` cancels the pending call and emits TimeoutException. |
| Stream idle timeout | No new events for 30 seconds | `Flux.timeout` cancels the interaction if the gap between signals exceeds the threshold. |
| HTTP client timeout | Client no longer wants to wait | Client cancels the response subscription; cancellation can propagate to RSocket. |
| Business job deadline | Job must finish within 10 minutes | Requires a deadline and job-stopping mechanism at the business layer. |

Request-Response example:

~~~java
Mono<OrderView> getOrder(UUID id) {
    return orderRequester
        .route("orders.get")
        .data(new GetOrder(id))
        .retrieveMono(OrderView.class)
        .timeout(Duration.ofSeconds(3));
}
~~~

For `Flux`, `timeout(Duration)` is typically used as a wait limit between signals, including waiting for the first element. It is not the maximum total duration of the stream. If an API needs to bound the entire stream duration, design a separate deadline and clearly define how the stream terminates upon expiration.

Do not automatically retry simply because the HTTP client cancelled. Retrying after cancellation generates extra work that the user is no longer waiting for. For timeouts on requests with side effects, you also cannot conclude that the server has not processed the request; use an idempotency key if the client or gateway might resend the command.

## 11. Backpressure When Connecting an HTTP Stream to RSocket

Both WebFlux and RSocket use Reactive Streams. When an HTTP response consumer reads slowly, demand can propagate back through the publisher to the RSocket requester; RSocket uses `REQUEST_N` to throttle how many payloads the responder is allowed to send.

~~~text
Slow HTTP Client
        |
        v
WebFlux response subscriber reduces demand
        |
        v
Flux from RSocketRequester reduces request
        |
        v
RSocket sends appropriate REQUEST_N
        |
        v
RSocket responder slows emission rate
~~~

Backpressure helps avoid unbounded buffering, but it does not mean the entire path has zero buffers. Codecs, transports, proxies, kernels, and operators can hold some in-flight data. Make sure to:

- Keep the response as a `Flux` instead of `collectList()` for large or long-lived streams.
- Avoid unbounded `onBackpressureBuffer()`.
- Limit concurrency when using `flatMap`.
- Set quotas for concurrent streams and payload sizes.
- Use `limitRate` when tuning demand on a pipeline segment after measuring real load.
- Test both slow-reading clients and clients that stop reading entirely.

For Request-Channel, backpressure applies to both request and response streams. If the HTTP client stops sending the body, the gateway must stop emitting chunks to RSocket; if the HTTP client stops reading the response, the gateway must cancel the channel interaction according to policy.

## 12. Selective Header and Metadata Mapping

HTTP headers can carry tracing, correlation, tenant, or authentication data. The gateway should map allowed values into RSocket metadata using agreed MIME types.

Example propagating a correlation ID:

~~~java
private static final MimeType TRACE_MIME =
    MimeType.valueOf("message/x.example-trace.v1");

Flux<OrderEvent> orderEvents(
        UUID id,
        @RequestHeader("X-Correlation-Id") String correlationId) {

    return orderRequester
        .route("orders.events")
        .metadata(correlationId, TRACE_MIME)
        .data(new OrderEventsQuery(id))
        .retrieveFlux(OrderEvent.class);
}
~~~

This is an example application-defined MIME type; matching encoders/decoders or metadata extractors must be registered on both sides. Do not automatically forward all HTTP headers as metadata.

For authentication:

- Verify the HTTP principal at the gateway before calling internal services.
- Select tokens or credentials permitted for forwarding; this may be a service credential or a delegated access token depending on architecture.
- Use the standard authentication metadata extension and corresponding encoder.
- Do not forward cookies, arbitrary headers, or unverified tokens to the target service.
- If the requester shares a connection authenticated at SETUP, understand that the principal is tied to the connection. When multiple HTTP users share one connection, authenticate per request or use separate requesters/connections per principal.
- Use TLS for TCP or WSS for WebSocket on the wire.

## 13. Mapping RSocket Errors to HTTP Statuses

The gateway sits at the boundary between two protocols. It must translate downstream errors into meaningful HTTP statuses and response bodies for the caller:

| Scenario | Suggested HTTP response | Notes |
| --- | --- | --- |
| Missing or invalid HTTP request data | 400 Bad Request | Validate before calling RSocket. |
| Resource not found | 404 Not Found | Based on clearly mapped domain errors. |
| Business conflict | 409 Conflict | For example, order state does not allow the operation. |
| RSocket service unavailable | 502 or 503 | Choose based on gateway contract and root cause. |
| Downstream timeout | 504 Gateway Timeout | Use bounded deadlines. |
| Caller unauthorized/forbidden | 401 or 403 | Preserve authentication/authorization semantics. |
| HTTP client disconnects | No response left to send | Record cancellation; do not treat as a business error. |

You can use `@RestControllerAdvice` to map RSocket/domain errors into `ProblemDetail`. Never expose raw exception messages or stack traces from internal services to HTTP clients.

For NDJSON/SSE streams, if an error occurs after the response is committed and partial data has already been sent, the server cannot change the status code to 5xx. The stream may terminate midway. If the client needs to distinguish business errors inside a stream, define an application-level error event such as `StreamError`, or use a dedicated SSE event name.

## 14. Anti-Patterns That Break Cancellation

| Anti-pattern | Effect | Fix |
| --- | --- | --- |
| Calling `block()` in a WebFlux controller | Blocks the event loop and detaches the call from reactive flow. | Return `Mono` or `Flux` directly. |
| Calling `subscribe()` in a controller and returning a separate HTTP response | The RSocket subscription runs independently; HTTP cancel no longer controls it. | Compose publishers with `map`, `flatMap`, `then` and return the publisher. |
| Calling `collectList()` on a long stream | Buffers all data, breaks streaming, and increases memory usage. | Return `Flux` or write bounded batches. |
| Using `cache()` for a stream that must cancel per HTTP client | Cache may keep upstream running and share results beyond one request lifecycle. | Use a per-request publisher or design multicasting with explicit lifecycle management. |
| Using unbounded `onBackpressureBuffer()` | Slow clients cause unbounded memory growth. | Bound buffers, concurrency, and quotas. |
| Catching errors and returning `Flux.empty()` for everything | Caller assumes the stream ended normally even when downstream failed. | Map errors per HTTP contract or emit an in-stream error event. |
| Cancelling a subscription expecting side-effect rollback | CANCEL does not undo committed transactions. | Use compensating commands or a business job cancellation API. |
| Automatically retrying after client disconnect | Creates work with no remaining consumer. | Do not retry cancellations; retry only transient errors under an explicit policy. |

## 15. Testing Cancellation Across HTTP and RSocket

Test each layer individually as well as at least one end-to-end scenario:

| Test case | How to execute | Expected verification |
| --- | --- | --- |
| Successful HTTP Request-Response | Call GET resource | Gateway maps route, DTO, and response correctly. |
| Successful HTTP Request-Stream | Read NDJSON or SSE | Events are emitted incrementally without buffering all at once. |
| HTTP Request-Channel | POST NDJSON body | Input chunks and output acknowledgements flow bidirectionally. |
| HTTP caller cancels stream | Read a few elements then cancel subscription | Gateway receives cancellation and the RSocket interaction is cancelled. |
| RSocket responder receives CANCEL | Attach `doOnCancel` or resource cleanup on responder | Source subscription is cancelled and resources are closed. |
| Downstream timeout | Prevent responder from returning in time | Gateway returns 504 if response is uncommitted and subscription is cancelled. |
| Slow client | Reduce HTTP body consumption rate | Demand is throttled with no unbounded buffer growth. |
| One HTTP request cancelled | Run multiple HTTP requests on the same RSocket connection | Only the corresponding interaction is cancelled; other requests continue. |
| Detached business job | Disconnect HTTP after job creation | Job continues per policy; only DELETE cancel command stops the job. |

Unit-test publisher cancellation with StepVerifier:

~~~java
AtomicBoolean cancelled = new AtomicBoolean();

Flux<Long> source = Flux.interval(Duration.ofMillis(100))
    .doOnCancel(() -> cancelled.set(true));

StepVerifier.create(source)
    .expectNext(0L)
    .thenCancel()
    .verify();

assertThat(cancelled).isTrue();
~~~

In integration tests, use an RSocket responder with `doOnCancel` to observe the CANCEL frame. Then open an HTTP stream via WebClient and cancel the subscription after a few elements. Verify that the responder received cancellation, resources were cleaned up, and another request on the same connection continues normally.

To test real connection loss, use an HTTP client/transport integration test capable of closing the response connection. `StepVerifier.thenCancel()` tests cancellation at the Publisher layer; it does not fully replace testing disconnect detection across real HTTP servers and proxies.

## 16. Implementation Checklist

- [ ] Map HTTP path/query/body to RSocket route and data with a clear contract.
- [ ] Choose Request-Response, Request-Stream, Request-Channel, or FNF by cardinality.
- [ ] Use a Spring-managed `RSocketRequester` and reuse connections appropriately.
- [ ] Return `Mono`/`Flux` directly from WebFlux controllers.
- [ ] Use NDJSON or SSE for response streams.
- [ ] Convert request bodies to `Flux` when Request-Channel is needed.
- [ ] Observe cancellation with `doOnCancel` and `doFinally`.
- [ ] Close resources using reactive cleanup mechanisms such as `usingWhen`.
- [ ] Distinguish RSocket CANCEL from business job cancellation commands.
- [ ] Set bounded timeouts, quotas, concurrency, and buffers.
- [ ] Never call `block()` or detached `subscribe()` inside controllers.
- [ ] Map downstream errors to appropriate HTTP statuses and response bodies.
- [ ] Forward only permitted metadata/headers.
- [ ] Test client disconnect, timeouts, cancellation, backpressure, and multiple streams on one connection.

## 17. Key Takeaways

- An HTTP gateway can translate a request into an RSocket interaction using `route`, `data`, `retrieveMono`, or `retrieveFlux`.
- One input and one output is Request-Response; one input and many outputs is Request-Stream; Flux input and output is Request-Channel.
- WebFlux supports returning `Mono` and `Flux`; returning the publisher directly keeps cancellation and backpressure within the same pipeline.
- When the HTTP response is cancelled, Reactor propagates cancellation upstream; the RSocket client can send a `CANCEL` frame for the corresponding stream.
- CANCEL cancels only the interaction on that stream ID, without closing the shared RSocket connection.
- `doOnCancel` observes cancellation; `doFinally` observes complete, error, and cancel.
- Cancellation does not roll back side effects and does not automatically stop jobs detached as background tasks.
- Use a dedicated business endpoint to cancel durable jobs; use RSocket CANCEL to stop active interactions.
- Timeouts, buffering, caching, manual subscriptions, and blocking can alter or break cancellation behavior.
- Test both HTTP disconnect and the RSocket responder to confirm cleanup actually occurs.

## References

- [Spring Framework — RSocketRequester and Requests](https://docs.spring.io/spring-framework/reference/rsocket.html)
- [Spring Framework — WebFlux Controller Return Values](https://docs.spring.io/spring-framework/reference/web/webflux/controller/ann-methods/return-types.html)
- [RSocket Protocol — CANCEL Frame and Stream Sequences](https://rsocket.io/about/protocol/)
- [Reactor Core — Mono doOnCancel and doFinally API](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Mono.html)
- [Reactor Core — Error Handling, Resource Cleanup, and doFinally](https://projectreactor.io/docs/core/release/reference/coreFeatures/error-handling.html)