# Spring WebFlux with Reactor Netty and Customization Boundaries

Spring WebFlux provides an asynchronous HTTP programming model for Spring applications. Reactor Netty handles the underlying network server and client, while Netty provides the I/O components such as `EventLoop`, `Channel`, `ChannelPipeline`, and buffers. When combining these three layers, applications can handle high concurrency, stream data, and leverage the Spring ecosystem without implementing the HTTP protocol from scratch.

The key is choosing the right boundary for customization. Most HTTP behavior should be implemented at the WebFlux layer. Connection settings, timeouts, TLS, and connection pools typically belong to Reactor Netty. Drop down to `ChannelPipeline` or direct Netty APIs only when requirements genuinely involve bytes, protocols, or transport-level handlers.

## Learning Objectives

After this lesson, you will be able to:

- Explain the path of a request from Netty through Reactor Netty to Spring WebFlux and back.
- Distinguish the responsibilities of Spring WebFlux, Reactor Netty, and Netty.
- Choose the appropriate place to configure server settings, WebClient, TLS, timeouts, codecs, and handlers.
- Identify common pitfalls when introducing blocking code, `ByteBuf` operations, or backpressure logic into reactive applications.
- Test behavior at both WebFlux's HTTP layer and Netty's `ChannelHandler` layer.

## 1. Three Layers in a WebFlux Application

### Spring WebFlux: The Application's HTTP Processing Model

WebFlux is Spring's reactive web framework. It provides familiar components such as annotated controllers, functional endpoints, `WebFilter`, error handling, content negotiation, and message readers/writers. Developers describe which requests the application accepts, what conditions it checks, and what responses it returns.

Common data types are `Mono<T>` for zero or one element and `Flux<T>` for a sequence of elements. They implement Reactive Streams via Reactor Core. Data streams execute upon subscription and can propagate demand signals upstream to throttle data emission.

WebFlux does not automatically turn a blocking call into a non-blocking one. If a controller invokes synchronous JDBC, synchronous file reads, or a thread-blocking library, the executing thread remains held until that operation finishes. The reactive model only pays off when I/O operations on the hot path also have asynchronous APIs or are isolated on an appropriate scheduler.

### Reactor Netty: The Reactive HTTP Bridge to Netty

Reactor Netty provides HTTP client and server APIs built on Netty, integrated with Reactor. In a Spring Boot application using WebFlux, Reactor Netty is usually the default server when the corresponding dependency is on the classpath. Spring Boot manages the server lifecycle and connects it to WebFlux's HTTP handler.

Reactor Netty also provides `HttpClient` for WebClient to send outbound requests. Thus, an application can use Reactor Netty for both inbound and outbound traffic, though the two directions have separate configurations and resources: the server accepts user requests; the client manages connections to downstream dependencies.

### Netty: The I/O and Pipeline Foundation

Netty provides network-level primitives: `EventLoopGroup`, `EventLoop`, `Channel`, `ChannelPipeline`, codecs, and buffers. A `Channel` represents a connection or I/O channel; handlers in the pipeline process events in order. An `EventLoop` performs I/O and runs callbacks associated with the channels assigned to it.

Reactor Netty uses those primitives to build its reactive API. WebFlux applications typically do not need to know which internal handlers live inside the pipeline. When accessing Netty directly, the application gains more control but also assumes responsibility for handler ordering, thread affinity, buffer ownership, and connection lifecycles.

| Layer | Question That Layer Solves | Example Components |
|---|---|---|
| Spring WebFlux | What does this HTTP request mean and how is the response produced? | `@RestController`, router functions, `WebFilter`, codecs |
| Reactor Netty | How should the reactive HTTP server/client connect and transfer data? | `HttpServer`, `HttpClient`, connection provider, TLS, timeouts |
| Netty | How are bytes and I/O events processed inside a channel? | `EventLoop`, `Channel`, `ChannelPipeline`, `ByteBuf` |

## 2. Request and Response Path

On the inbound path, sockets are managed by Netty. Reactor Netty translates network events and data into reactive HTTP activity. Spring's adapter connects that HTTP handler to WebFlux's processing chain. The request passes through filters, gets routed to a controller or handler function, and then the `Mono`/`Flux` result is encoded into a response and sent back via Reactor Netty.

```mermaid
flowchart TD
    A[Client and TCP socket] --> B[Netty Channel and EventLoop]
    B --> C[Reactor Netty HTTP server]
    C --> D[Spring WebFlux HttpHandler]
    D --> E[WebFilter chain]
    E --> F[DispatcherHandler or RouterFunction]
    F --> G[Controller / Handler]
    G --> H[Mono or Flux]
    H --> I[HttpMessageWriter and codecs]
    I --> C
    C --> B
    B --> J[Response to client]
```

The diagram depicts responsibility boundaries. Internal handler details and component ordering inside the pipeline can change across Spring Boot and Reactor Netty versions; do not rely on internal handler names or positions without a public API contract.

A request can be processed without dedicating a separate thread to it. The event loop reads data, triggers callbacks, and propagates reactive signals. While an async I/O operation is pending, the event loop can continue serving other channels. When the result is ready, the processing chain resumes via Reactor's callback and scheduler mechanisms.

This characteristic imposes an important operational rule: never hold the event loop in a long-running or blocking operation. Blocking code inside a handler can stall every channel sharing that event loop, including unrelated requests.

## 3. Integrating WebFlux with Reactor Netty

### Dependencies and Server Choice

With Spring Boot, the standard dependency is the WebFlux starter. The starter brings in the required components for WebFlux and Reactor Netty using the Spring Boot ecosystem defaults.

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-webflux</artifactId>
</dependency>
```

Let Spring Boot dependency management select compatible versions of Spring Framework, Reactor, and Netty. Upgrading individual `io.netty` artifacts independently can create mismatched versions, leading to linkage errors or hard-to-diagnose behavior.

Reactor Netty is the common default, but WebFlux does not strictly require using Reactor Netty exclusively. Spring provides adapters for other reactive runtimes. If the application needs another runtime, check the compatible adapters and dependencies for your exact Spring Boot version.

### Controllers Returning Reactive Types

Controllers should return `Mono` or `Flux` when results can be produced asynchronously or need to be streamed. The example below preserves reactive types from the service to the HTTP layer:

```java
@RestController
@RequestMapping("/api/orders")
public class OrderController {

    private final OrderService orderService;

    public OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @GetMapping("/{id}")
    public Mono<OrderDto> findById(@PathVariable String id) {
        return orderService.findById(id);
    }

    @GetMapping(produces = MediaType.APPLICATION_NDJSON_VALUE)
    public Flux<OrderDto> findAll() {
        return orderService.findAll();
    }
}
```

`OrderService` in this example must return a genuine reactive publisher. If it merely wraps a blocking call via `Mono.just(orderRepository.findById(id))`, the repository call has already executed before the `Mono` is created. Writing it that way does not make a blocking operation asynchronous.

For streaming data, choose an appropriate response format and flush policy. `text/event-stream` is commonly used for Server-Sent Events; NDJSON fits when clients process JSON objects line by line. Returning a `Flux` does not automatically mean responses are flushed incrementally across every format and configuration; codecs, content types, and how the client reads the response all influence streaming behavior.

### WebClient Using Reactor Netty for Outbound Calls

WebClient is Spring's reactive HTTP client API. When Reactor Netty is present, WebClient normally uses Reactor Netty as its default connector. You can explicitly configure the client connector when you need control over pools, timeouts, or TLS.

```java
ConnectionProvider provider = ConnectionProvider.builder("inventory-api")
        .maxConnections(100)
        .pendingAcquireTimeout(Duration.ofSeconds(5))
        .maxIdleTime(Duration.ofSeconds(20))
        .build();

HttpClient httpClient = HttpClient.create(provider)
        .responseTimeout(Duration.ofSeconds(3));

WebClient inventoryClient = WebClient.builder()
        .baseUrl("https://inventory.internal")
        .clientConnector(new ReactorClientHttpConnector(httpClient))
        .build();
```

The values in this example are illustrative starting points. Connection limits must be chosen based on traffic, downstream latency, application instance count, and resource budgets. `pendingAcquireTimeout` limits how long a caller waits to acquire a connection from the pool; `responseTimeout` limits the response wait duration as configured in Reactor Netty. Client-level timeouts do not replace business timeouts or end-to-end deadlines spanning multiple calls.

When calling downstream services, keep results reactive:

```java
public Mono<InventoryDto> getInventory(String sku) {
    return inventoryClient.get()
            .uri("/api/items/{sku}", sku)
            .retrieve()
            .bodyToMono(InventoryDto.class);
}
```

In production applications, handle error status codes, timeouts, bounded retries, and correlation IDs according to business policy. Do not blindly retry all errors: retrying non-idempotent requests can cause duplicate side effects, and retrying too aggressively can worsen load on an already overloaded service.

## 4. Choosing the Right Customization Boundary

When a new requirement arises, determine whether it describes HTTP semantics, client/server behavior, or transport operations. Place logic at the highest layer that can satisfy the requirement to keep the application testable and minimally coupled to internal details.

| Need | Boundary to Use First | When to Go Deeper |
|---|---|---|
| Authentication, authorization, common headers, request correlation | `WebFilter` or reactive Spring Security | Only when data needs processing before/after WebFlux's HTTP layer |
| Routing and business logic | Controllers or functional endpoints | When a custom protocol or non-HTTP semantics are required |
| JSON, NDJSON, streaming bodies | WebFlux codecs and `HttpMessageReader`/`HttpMessageWriter` | When custom byte formats or framing cannot be expressed with existing codecs |
| Server timeouts, compression, connection limits, TLS | Spring Boot properties and server factory customizers | When Reactor Netty-specific APIs are not yet exposed at the Boot level |
| HTTP client pools, timeouts, proxies, TLS | `WebClient` and `ReactorClientHttpConnector` | When fine-grained control over `HttpClient` is needed |
| `Channel` manipulation, binary protocols, or transport handlers | Reactor Netty hooks or direct Netty | When actually needing to read/write bytes or integrate low-level handlers |

### Customizing the Server via Spring Boot

If you only need to adjust idle timeouts or enable compression, use Spring Boot's supported configuration properties first. When a Reactor Netty option lacks a corresponding property, register a customizer for `NettyReactiveWebServerFactory`.

```java
@Configuration
public class NettyServerConfiguration {

    @Bean
    WebServerFactoryCustomizer<NettyReactiveWebServerFactory> nettyServerCustomizer() {
        return factory -> factory.addServerCustomizers(httpServer ->
                httpServer
                        .idleTimeout(Duration.ofSeconds(30))
                        .compress(true)
        );
    }
}
```

The customizer configures the `HttpServer` that Spring Boot uses to create the server. This keeps server lifecycle management under Spring Boot and avoids accidentally starting a second independent server. Specific APIs may vary across Spring Boot/Reactor Netty versions; compile against your project's dependency management and check the exact version's documentation before using a new option.

Do not call `HttpServer.create().bindNow()` inside a bean just to add another route alongside WebFlux. Doing so launches a standalone server with its own port, lifecycle, metrics, and TLS policies. If the goal is adding an endpoint to the Spring app, add a controller or router function. If the goal is a standalone Netty server, explicitly manage its startup, shutdown, health checks, and resources.

### Customizing the HTTP Client

For outbound requests, keep Reactor Netty client configuration in a shared bean or factory. Do not create a new `ConnectionProvider` per request, because a fresh pool forfeits connection reuse and can rapidly exhaust sockets.

A client configuration should clearly define:

- Maximum concurrent connections and connection acquire wait time.
- Connection max-lifetime/idle time tailored to target service behavior.
- Connect timeout, response timeout, and business deadline.
- TLS trust material, proxy, and authentication when needed.
- Metrics keyed by client name or target service, while avoiding high-cardinality tags such as URLs containing user IDs.

Pool sizing must align with the reactive flow's concurrency limit. If `flatMap` permits thousands of concurrent calls while the pool holds only a few connections, many publishers will queue up waiting. If the pool is too large, the application can overwhelm target services and the OS. Measure pool wait times, active connections, and actual latency to tune appropriately.

### When Is Accessing `ChannelPipeline` Necessary?

Some specialized integrations need to observe or process data at the Netty layer. Reactor Netty provides hooks to configure a channel when it is initialized. The conceptual example below illustrates a handler observing events and forwarding messages onward:

```java
HttpServer server = HttpServer.create()
        .doOnChannelInit((observer, channel, remoteAddress) ->
                channel.pipeline().addLast("request-observer",
                        new ChannelInboundHandlerAdapter() {
                            @Override
                            public void channelRead(ChannelHandlerContext ctx, Object msg)
                                    throws Exception {
                                // Observe metadata only; do not retain or consume msg.
                                ctx.fireChannelRead(msg);
                            }
                        }));
```

This illustrates an integration hook, not a universal pipeline position for all HTTP processing. The handler is added at channel initialization; the message types it sees depend on handler ordering and codec stages. Before implementing, verify whether the handler sits before or after decoders/encoders, whether messages are `ByteBuf`, `HttpObject`, or other types, and who is responsible for releasing messages.

If a handler only observes, it must forward the event exactly once and must not silently hold a reference to the message. If a handler consumes a message, it must follow ownership and reference-counting rules. Avoid modifying Reactor Netty's internal pipeline based on undocumented internal handler names; version upgrades can change that structure.

## 5. EventLoop, Blocking, and Schedulers

Reactor Netty uses event loops for I/O. Callbacks executing on the event loop must be short and non-blocking. Never call `.block()`, `Thread.sleep()`, synchronous JDBC queries, or blocking file operations directly inside controllers, filters, or callbacks running on an event loop.

If an irreplaceable blocking API must be integrated, isolate the blocking portion on `Schedulers.boundedElastic()`:

```java
public Mono<Customer> findCustomer(String id) {
    return Mono.fromCallable(() -> legacyCustomerDao.findById(id))
            .subscribeOn(Schedulers.boundedElastic());
}
```

`fromCallable` defers invoking the DAO until subscription; `subscribeOn` shifts source execution onto a scheduler suited for blocking tasks. Do not mechanically apply `publishOn` to fix everything: it switches downstream signals after the operator's placement, whereas `subscribeOn` controls where subscription and source execution begin.

`boundedElastic` has bounded resources and fits isolating a controlled amount of blocking work. If blocking load grows large, queues and threads can still saturate. The long-term solution is using asynchronous drivers or clients, bounding concurrency, and setting timeouts on downstream dependencies.

Notes when investigating event loops:

- Thread dumps showing many event-loop threads parked waiting for I/O are normal; look for threads stuck for long periods inside stack traces.
- A single slow request can delay other requests if a blocking callback runs on the same event loop.
- Do not instantiate `EventLoopGroup` or `LoopResources` per request or per bean without clear justification.
- If creating custom Reactor Netty resources, manage their lifecycle and shut them down when the application stops.
- Place timeouts at network wait points and business operations so publishers do not hang indefinitely.

## 6. Backpressure and Streaming

Reactive Streams provides demand signaling: subscribers request the number of elements they are ready to receive, and publishers can throttle emission to match that demand. Within a WebFlux chain, backpressure coordinates rates between the data source, application processing, and the response writer.

However, backpressure does not automatically protect every layer. It does not replace request size limits, connection limits, timeouts, rate limits, or buffer controls. An operator that buffers all data in memory or an unbounded queue can still exhaust heap.

Example bounding concurrent downstream service calls:

```java
public Flux<EnrichedOrder> enrich(Flux<Order> orders) {
    return orders.flatMap(
            order -> inventoryClient.get()
                    .uri("/api/items/{sku}", order.sku())
                    .retrieve()
                    .bodyToMono(InventoryDto.class)
                    .map(inventory -> new EnrichedOrder(order, inventory)),
            32
    );
}
```

The argument `32` limits how many inner publishers are subscribed to concurrently in this `flatMap`. The right number must be determined from the downstream service's capacity and the connection pool size. If output order must be preserved, consider `concatMap` or another strategy, because `flatMap` may emit results in completion order rather than input order.

Do not add `onBackpressureBuffer()` without specifying bounds and an overflow policy. If buffering is unavoidable, define maximum capacity, lifetime, overflow behavior, and monitoring metrics. For HTTP streaming, test slow-reading or disconnecting clients to verify that upstream sources are canceled and resources are released.

## 7. `ByteBuf`, `DataBuffer`, and Memory Ownership

Netty uses reference-counted `ByteBuf` instances to reuse memory efficiently. A buffer can be returned to its pool when its reference count drops to 0. Therefore, handlers holding or transferring `ByteBuf` must follow Netty's retain/release and ownership rules.

At the WebFlux layer, applications typically work with `DataBuffer`. With Reactor Netty, `DataBuffer` may be backed by a reference-counted buffer. When using only controllers, WebClient, and standard codecs, let the framework manage buffer lifecycles. Do not manually call `release()` on buffers your application does not own.

When writing low-level `DataBuffer` processing code, determine whether your code is reading, forwarding, retaining, or discarding the buffer. `DataBufferUtils` provides helpers such as `release` and `retain`; use them consistently with stream ownership. For operators that may drop elements upon cancellation or filtering, consider `doOnDiscard` to release discarded resources.

The following example illustrates releasing a buffer after manually processing joined content:

```java
Mono<DataBuffer> aggregated = DataBufferUtils.join(request.getBody());

return aggregated.map(buffer -> {
    try {
        // Read content from the buffer within current ownership scope.
        return decodePayload(buffer);
    } finally {
        DataBufferUtils.release(buffer);
    }
});
```

`DataBufferUtils.join` aggregates buffers into a single combined buffer, so avoid this pattern for large or unbounded bodies. Set appropriate size limits in codec configuration and stream payloads when sizes can be large. The snippet also assumes this code is responsible for releasing the returned buffer; if the buffer is forwarded to another component, ownership must be transferred rather than released immediately.

When writing a `ChannelHandler`, follow the handler contract: if forwarding a message via `ctx.fireChannelRead(msg)`, do not release it as if it were consumed. If keeping a message after the callback returns, retain and release it properly. Missing releases cause direct memory leaks; double releases can cause reference count errors or corrupt processing flows.

## 8. TLS and Connection Security

In WebFlux applications running on Spring Boot, prefer configuring TLS via Spring Boot's supported server SSL properties. This keeps certificate, key, and server lifecycle configuration inside the application's standard configuration mechanism. For advanced requirements not covered by properties, use a Reactor Netty customizer to configure the SSL context.

On the outbound side, configure trust stores or SSL contexts on the shared HTTP client. Never disable certificate verification in production as a quick fix for handshake errors. Verify the certificate chain, hostname verification, certificate expiration, trust anchors, and TLS protocol compatibility between both endpoints.

TLS termination at a load balancer or ingress is also an architectural option. In that setup, define which hop encrypts data, how trusted scheme/client address info is passed, and encryption policies between proxies and the application. Never trust headers like `X-Forwarded-Proto` from arbitrary sources; only accept them from trusted proxies.

## 9. Testing at the Right Layer

Not every test needs to open real sockets. Choose tools matching the boundary being verified:

| Scope | Appropriate Tool | What to Verify |
|---|---|---|
| Service reactive logic | `StepVerifier` | Emitted values, ordering, completion, error, cancellation, and timeouts |
| WebFlux controllers/filters/codecs | `WebTestClient` bound to application context | Status, headers, body, validation, filters, and encoding |
| Real server integration | `WebTestClient` or HTTP client against server on random port | TLS, connections, timeouts, streaming, and runtime configuration |
| Custom Netty `ChannelHandler` | `EmbeddedChannel` | Inbound/outbound events, handler ordering, exceptions, and buffer release |

Example testing an endpoint with `WebTestClient`:

```java
webTestClient.get()
        .uri("/api/orders")
        .exchange()
        .expectStatus().isOk()
        .expectHeader().contentTypeCompatibleWith(MediaType.APPLICATION_NDJSON)
        .expectBodyList(OrderDto.class)
        .hasSize(2);
```

Example testing a publisher standalone:

```java
StepVerifier.create(orderService.findById("order-42"))
        .expectNextMatches(order -> order.id().equals("order-42"))
        .verifyComplete();
```

With `EmbeddedChannel`, check both the message flow and ownership. After testing, call `finishAndReleaseAll()` to clean up any messages left in the channel. A test that verifies output correctness while ignoring leftover buffers can hide resource leaks.

Additional scenarios worth testing include client disconnection mid-stream, slow downstream readers, upstream errors, pool exhaustion, connection acquire timeouts, TLS handshake failures, and server shutdown with in-flight requests.

## 10. Diagnosing Common Failures

| Symptom | Possible Cause | Where to Check |
|---|---|---|
| Many requests slow down simultaneously despite low CPU | Blocking call on event loop or held thread pool | Capture thread dump; look for JDBC, `block()`, sleep, or synchronous I/O in stack traces |
| Outbound requests wait long before sending | Connection pool exhausted or pending acquire timeout too high | Measure active/idle/pending connections and `flatMap` concurrency limit |
| Heap/direct memory grows during high-load streaming | Unreleased buffers, unbounded body aggregation, or oversized queues | Monitor direct memory, verify ownership, and bound bodies/buffers |
| Client receives responses in large batches instead of chunks | Codec, buffering, proxy, or how client reads the response | Check content type, flush behavior, proxy buffering, and test direct stream reading |
| Failures after upgrading Netty version | Mismatched Netty artifacts or code relying on internal pipeline | Use unified dependency management and audit custom handlers |
| TLS handshake failures | Trust chain, hostname, expired certificate, or protocol/cipher settings | Check certificates on both sides and enable controlled handshake logging |
| Server opens unexpected multiple ports | Application manually binds an `HttpServer` alongside Boot's managed server | Audit calls to `bind`/`bindNow` and lifecycle setup |

When enabling wiretap or network byte logging, enable it only temporarily in controlled environments. Payload logs may expose tokens, personal information, or business data. Prefer metrics and sanitized metadata logs.

## 11. Solution Selection Process

When integrating a new feature, follow this sequence:

1. Determine whether the feature belongs to HTTP semantics, client/server transport, or byte-level protocol.
2. Check existing Spring Boot properties and WebFlux APIs before writing custom code.
3. If Reactor Netty configuration is needed, create a shared customizer or client bean and manage its lifecycle explicitly.
4. Only add a `ChannelHandler` when a low-level hook is needed; document pipeline position, message types, and ownership rules.
5. Test at the corresponding layer, then add an integration test covering the real path.
6. Measure latency, throughput, pool, event loop, and memory under representative load before locking configuration values.

### Quick Decision Table

| Scenario | Appropriate Choice |
|---|---|
| Standard Spring API, with streaming or reactive I/O | WebFlux with default Reactor Netty |
| Need custom auth, filters, routes, or codecs | Keep at the WebFlux layer |
| Need specific timeouts, compression, pooling, or TLS | Customize Reactor Netty via properties/customizer |
| Need to observe or handle channel frames/bytes | Reactor Netty hooks or Netty `ChannelHandler` |
| Custom TCP/UDP protocol, no need for Spring's HTTP model | Build a direct Netty server/client with its own lifecycle |
| Most business libraries are blocking and reactive streaming is unneeded | Evaluate Spring MVC or gradually replace blocking dependencies before choosing WebFlux |

## Conclusion

Spring WebFlux organizes HTTP logic around the reactive model; Reactor Netty bridges that model to HTTP servers and clients; Netty provides the I/O and pipeline foundation. Keeping boundaries intact lets applications leverage Spring at the business layer, Reactor Netty at the connection layer, and drop down to direct Netty only for requirements genuinely needing channel or byte control.

The quality of the integration depends on keeping the event loop unblocked, bounding concurrency and buffers, properly managing `ByteBuf`/`DataBuffer` ownership, configuring explicit timeouts/TLS, and testing at the right layer. These principles preserve both WebFlux's developer ergonomics and the operational control needed for a Netty-backed system.
