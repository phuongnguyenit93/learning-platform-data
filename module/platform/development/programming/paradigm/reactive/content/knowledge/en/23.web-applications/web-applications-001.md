# Spring WebFlux: Its Place in the Reactive Programming Ecosystem

In the `REACTIVE_PROGRAMMING` module, we learn how to build asynchronous event streams following the Publisher–Subscriber contract and Reactive Streams backpressure mechanism, while practicing `Mono`, `Flux`, operators, schedulers, error handling, and pipeline testing in the Java ecosystem. **Spring WebFlux** is the reactive web layer of the Spring Framework: it connects the HTTP protocol with Publishers, allowing applications to receive requests, invoke asynchronous services, and write responses along a reactive pipeline.

WebFlux does not replace the role of Reactor or Reactive Streams. Reactive Streams defines the contract for exchanging signals and demand; Reactor provides implementation types such as `Mono` and `Flux` along with a suite of operators; WebFlux integrates those types into the HTTP layer, routing, controllers, codecs, and clients. Understanding the role of each layer helps you design web applications capable of handling asynchronous I/O without mistakenly assuming that simply returning `Mono` or `Flux` makes the entire system non-blocking.

## 1. Where Does WebFlux Sit in the Ecosystem?

A reactive web application typically has the following layers of responsibility:

| Layer | Role | Example in Spring |
|---|---|---|
| Protocol and contract | Specifies Publisher, Subscriber, Subscription, and demand | Reactive Streams |
| Reactive library | Provides data types, operators, schedulers, and error handling | Project Reactor: `Mono`, `Flux` |
| Web layer | Maps HTTP requests/responses to a reactive pipeline | Spring WebFlux |
| Server runtime | Accepts connections, reads requests, and writes responses | Reactor Netty, or a Servlet container compatible with non-blocking I/O |
| Service/data access layer | Calls services and data stores via asynchronous APIs | `WebClient`, R2DBC, reactive Redis/MongoDB drivers |

```mermaid
flowchart TD
    C[HTTP Client] --> R[Server Runtime<br/>Reactor Netty or Servlet container]
    R --> W[Spring WebFlux<br/>Router / Controller / Codec]
    W --> P[Reactor<br/>Mono / Flux]
    P --> D[Reactive service and data access]
    D --> P
    P --> W
    W --> R
    R --> C
```

Reactive Streams is the communication contract between components; Reactor is a common implementation of that contract; WebFlux is the web framework that uses reactive abstractions to handle HTTP. A WebFlux application usually uses Reactor as its primary reactive library, though Spring also has an adapter mechanism for other reactive types via `ReactiveAdapterRegistry`.

## 2. Lifecycle of an HTTP Request in WebFlux

When a client sends a request, the server runtime receives data from the socket and passes the request into Spring's HTTP infrastructure. WebFlux finds the matching handler, decodes the body if needed, invokes the controller or handler function, and then writes the returned result as the response.

For a controller returning `Mono<Order>`, the processing flow can be pictured as follows:

1. The runtime receives the request and passes it into WebFlux.
2. WebFlux selects a handler based on the route or controller mapping.
3. Request parameters are decoded and converted into Java types.
4. The controller calls the service and returns a Publisher, typically `Mono` or `Flux`.
5. WebFlux subscribes to the Publisher to process the result.
6. As the Publisher emits data, the codec converts the data into bytes and the runtime writes them to the response.
7. When the Publisher completes or errors, WebFlux terminates the response according to the corresponding status and error-handling rules.

The key point is that the controller typically returns a description of reactive work. Subscribing and writing the response are the framework's responsibility. You should not call `.block()` inside a controller to obtain a result synchronously, because that operation blocks the thread handling the request and defeats the benefits of an asynchronous pipeline.

## 3. Using `Mono` and `Flux` in Annotated Controllers

WebFlux supports the annotation-based controller model similar to Spring MVC. The important difference is that methods can return a Publisher instead of waiting to obtain a value before returning a response.

```java
@RestController
@RequestMapping("/api/orders")
class OrderController {
    private final OrderService orderService;

    OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @GetMapping("/{id}")
    Mono<OrderView> findById(@PathVariable String id) {
        return orderService.findById(id)
            .map(OrderView::from);
    }

    @GetMapping
    Flux<OrderView> findAll() {
        return orderService.findAll()
            .map(OrderView::from);
    }
}
```

`Mono<OrderView>` fits a result that may not exist or has at most one value. `Flux<OrderView>` fits a sequence of results. WebFlux manages subscribing and translating signals into HTTP responses.

A resource creation endpoint can also return `Mono<ResponseEntity<OrderView>>` to decide the status and headers based on the asynchronous result:

```java
@PostMapping
Mono<ResponseEntity<OrderView>> create(@RequestBody Mono<CreateOrder> body) {
    return body
        .flatMap(orderService::create)
        .map(OrderView::from)
        .map(view -> ResponseEntity.created(
                URI.create("/api/orders/" + view.id())
            ).body(view));
}
```

The request body is represented by `Mono<CreateOrder>`, so WebFlux can decode the body along the pipeline. If the body is invalid or the service emits an error, the error can be handled in the service, a controller advice, or the application's shared error-handling mechanism.

## 4. Streaming Data over HTTP

Returning `Flux<T>` does not mean every media type is transmitted to the client in the same way. How the response is encoded determines whether data is written as a single aggregate document or element by element.

For event data that needs to be emitted incrementally, Server-Sent Events (SSE) can be used:

```java
@GetMapping(value = "/events", produces = MediaType.TEXT_EVENT_STREAM_VALUE)
Flux<ServerSentEvent<OrderEvent>> events() {
    return orderEventService.events()
        .map(event -> ServerSentEvent.builder(event)
            .event("order-update")
            .id(event.id())
            .build());
}
```

SSE uses `text/event-stream`, which suits a unidirectional event stream from server to client. For JSON Lines data, the `application/x-ndjson` media type can be used to write each JSON object line by line:

```java
@GetMapping(value = "/export", produces = "application/x-ndjson")
Flux<OrderView> exportOrders() {
    return orderService.findAll().map(OrderView::from);
}
```

With `application/json`, clients typically receive a complete JSON document, such as an array. Do not assume the client will observe each element as soon as the Publisher emits it. If the requirement is per-record streaming, choose a media type with streaming semantics and test with actual clients, proxies, and gateways in the deployment environment.

## 5. Functional Endpoints: RouterFunction and HandlerFunction

Beyond annotated controllers, WebFlux provides the functional endpoint model. A route describes the request-matching criteria, while a handler processes the request and returns `Mono<ServerResponse>`.

```java
@Configuration
class OrderRoutes {
    @Bean
    RouterFunction<ServerResponse> orderRoutes(OrderHandler handler) {
        return RouterFunctions.route()
            .GET("/functional/orders/{id}", handler::findById)
            .POST("/functional/orders", handler::create)
            .build();
    }
}

@Component
class OrderHandler {
    private final OrderService orderService;

    OrderHandler(OrderService orderService) {
        this.orderService = orderService;
    }

    Mono<ServerResponse> findById(ServerRequest request) {
        String id = request.pathVariable("id");
        return orderService.findById(id)
            .flatMap(order -> ServerResponse.ok().bodyValue(OrderView.from(order)))
            .switchIfEmpty(ServerResponse.notFound().build());
    }

    Mono<ServerResponse> create(ServerRequest request) {
        return request.bodyToMono(CreateOrder.class)
            .flatMap(orderService::create)
            .flatMap(order -> ServerResponse.accepted()
                .bodyValue(OrderView.from(order)));
    }
}
```

Functional endpoints are useful when you want to describe routing in code and group handlers by module. Annotated controllers are often familiar for CRUD applications and binding annotations; functional endpoints provide an explicit way to organize routes and handlers. Both use the same reactive foundation of WebFlux and can return `Mono`/`Flux`.

## 6. WebClient Connects WebFlux to External Services

`WebClient` is Spring's reactive HTTP client. It lets you send requests and receive responses as `Mono` or `Flux`, making it suitable for composing multiple services in the same pipeline without waiting with `block()`.

```java
@Component
class InventoryClient {
    private final WebClient webClient;

    InventoryClient(WebClient.Builder builder) {
        this.webClient = builder
            .baseUrl("http://inventory-service")
            .build();
    }

    Mono<Inventory> findBySku(String sku) {
        return webClient.get()
            .uri("/api/inventory/{sku}", sku)
            .retrieve()
            .bodyToMono(Inventory.class);
    }
}
```

A service can combine results from multiple clients:

```java
Mono<OrderSummary> loadSummary(String orderId) {
    return orderClient.findById(orderId)
        .flatMap(order -> Mono.zip(
            inventoryClient.findBySku(order.sku()),
            customerClient.findById(order.customerId())
        ).map(tuple -> OrderSummary.from(
            order, tuple.getT1(), tuple.getT2()
        )));
}
```

`Mono.zip` combines two independent calls once they emit values. If one source completes empty, `zip` cannot construct a tuple and the result may complete empty; if one source emits an error, the error propagates downstream according to the operator's semantics. Clearly define the policy when a downstream service has no data or fails, for example using `switchIfEmpty`, `onErrorResume`, or an appropriate domain error.

## 7. How Do WebFlux and Spring MVC Differ?

Spring MVC and Spring WebFlux both belong to the Spring Framework, but they are designed around different web execution models.

| Criterion | Spring MVC | Spring WebFlux |
|---|---|---|
| Web model | Traditional Servlet stack | Reactive stack |
| Common processing model | A request is handled on a servlet thread; async support can be used | Asynchronous pipeline, non-blocking I/O with an event loop or compatible runtime |
| Return types | Objects, `Callable`, `DeferredResult`, reactive types... | `Mono`, `Flux`, reactive types, and adapter-supported types |
| Data ecosystem | Fits JDBC and blocking libraries | Fits R2DBC and reactive drivers |
| Server | Servlet container | Reactor Netty as a common default; can also run on compatible Servlet containers |
| Suitable use cases | Applications heavily using blocking APIs, traditional request/response model | Asynchronous I/O, streaming, high concurrent connections, and end-to-end reactive stack |

Spring MVC can also accept reactive return types and supports asynchronous processing on the Servlet stack. Therefore, the difference is not simply "MVC does not support reactive." WebFlux provides a web stack designed around non-blocking I/O and Reactive Streams; MVC retains the Servlet model and integrates reactive types at appropriate points.

WebFlux is not automatically faster than MVC under every workload. If most of the work is CPU-bound or the application depends on JDBC and blocking SDKs, the benefits of the event loop may not offset the overhead of switching and isolating blocking work. When the entire path is predominantly asynchronous I/O and many requests are waiting on network or data, WebFlux can use thread resources more efficiently.

## 8. Backpressure at the HTTP Boundary

Inside the pipeline, `Flux` and Reactive Streams-compliant Publishers exchange demand via `Subscription.request(n)`. WebFlux coordinates reading and writing the body with the reactive mechanism to avoid forcing the application to hold all data in memory in every case.

However, backpressure does not always propagate intact across every network component. Browsers, reverse proxies, API gateways, load balancers, or HTTP clients may buffer data, read at their own pace, or apply limits. A standard HTTP client also does not necessarily allow the end application to control demand over the same Reactive Streams protocol.

Therefore:

- Use `Flux` for multi-element data and process element by element on the server.
- Choose a streaming media type when clients need to receive individual elements early.
- Bound buffers and concurrency at processing stages that can accumulate data.
- Set appropriate timeouts and request/response size limits.
- Test behavior through actual proxies and clients, not just Publisher tests inside the JVM.

Backpressure coordinates pacing between reactive components that follow the protocol. It does not replace resource limits, quotas, rate limits, or overload-protection policies at the HTTP edge.

## 9. Avoiding Blocking on the Event Loop

A server runtime like Reactor Netty typically uses a relatively small number of event-loop threads to serve many connections. If a callback on the event loop invokes synchronous JDBC, `Thread.sleep`, blocking file I/O, or a synchronous SDK, that thread is held while waiting. Other requests sharing the event loop may be delayed as a result.

Do not write:

```java
@GetMapping("/legacy/{id}")
Mono<LegacyRecord> findLegacy(@PathVariable String id) {
    return Mono.just(legacyJdbcRepository.findById(id));
}
```

`findById` is called immediately when Java evaluates the argument to `Mono.just`, and it can block the thread calling the controller. If a blocking library cannot yet be replaced, isolate the operation using `fromCallable` and `boundedElastic`:

```java
@GetMapping("/legacy/{id}")
Mono<LegacyRecord> findLegacy(@PathVariable String id) {
    return Mono.fromCallable(() -> legacyJdbcRepository.findById(id))
        .subscribeOn(Schedulers.boundedElastic());
}
```

This is a workaround that offloads blocking tasks onto a suitable scheduler; it does not turn JDBC into non-blocking I/O. In the long run, if the application needs an end-to-end reactive stack, consider reactive drivers such as R2DBC for relational databases and corresponding reactive clients. Do not call `.block()` in a controller or service running on the event loop.

## 10. Error Handling and Cancellation Along the Request Lifecycle

In WebFlux, errors from a Publisher can be mapped to HTTP responses using `@ExceptionHandler`, `@ControllerAdvice`, or the application's error-handling mechanism. Do not turn every error into HTTP 200 with an error body, as that breaks HTTP semantics and causes difficulties for clients.

For example, a service emits `Mono.empty()` when data is not found; the controller can map that to 404:

```java
@GetMapping("/{id}")
Mono<ResponseEntity<OrderView>> find(@PathVariable String id) {
    return orderService.findById(id)
        .map(OrderView::from)
        .map(ResponseEntity::ok)
        .defaultIfEmpty(ResponseEntity.notFound().build());
}
```

If the client disconnects or stops reading the response, WebFlux can cancel the associated subscription. Cancellation propagates backward through the pipeline according to the reactive contract, but the underlying task actually stops only if the driver or API supports cancellation. An in-flight JDBC call or a side effect already sent to an external service may not stop immediately when the subscriber cancels.

For write operations, define the behavior when a client loses connection after the server has already performed a side effect. Do not treat cancellation as a rollback. Use transactions, idempotency keys, or reconciliation mechanisms suited to the business domain.

## 11. Testing Endpoints with WebTestClient

`WebTestClient` is the HTTP testing tool for Spring WebFlux. It can test controllers/handlers directly or send requests to a started application.

Example of testing a controller:

```java
WebTestClient client = WebTestClient
    .bindToController(new OrderController(orderService))
    .build();

client.get()
    .uri("/api/orders/order-100")
    .exchange()
    .expectStatus().isOk()
    .expectBody(OrderView.class)
    .value(view -> assertEquals("order-100", view.id()));
```

To test a streaming response, you can obtain the body as a `Flux` from the result:

```java
FluxExchangeResult<OrderEvent> result = client.get()
    .uri("/api/orders/events")
    .accept(MediaType.TEXT_EVENT_STREAM)
    .exchange()
    .expectStatus().isOk()
    .returnResult(OrderEvent.class);

StepVerifier.create(result.getResponseBody())
    .expectNextMatches(event -> event.type().equals("ORDER_CREATED"))
    .thenCancel()
    .verify();
```

In real tests, the service should use a controllable source such as `Sinks` or `TestPublisher` to emit events on demand. `thenCancel()` simulates the consumer stopping reads; you can add checks verifying that the upstream subscription is cancelled and related resources are released as designed.

`WebTestClient` verifies HTTP status, headers, codecs, and body. `StepVerifier` verifies reactive signals, demand, and cancellation in the pipeline. The two tools complement each other: one checks the web boundary, and the other checks Publisher behavior.

## 12. When Should You Choose WebFlux?

WebFlux fits when an application performs extensive asynchronous I/O, needs streaming responses, needs to compose multiple reactive services, or needs to serve many concurrent connections where requests spend most of their time waiting on I/O. It delivers greater effectiveness when the service, HTTP client, and data access layers also expose non-blocking APIs.

Spring MVC may be the simpler choice if the application primarily uses JDBC, synchronous libraries, and a traditional request-handling model. Choosing WebFlux solely to use `Mono` or `Flux` is usually insufficient justification; you need to evaluate the entire request path and the capabilities of its dependencies.

| Scenario | Initial Direction |
|---|---|
| API calling multiple reactive HTTP services and R2DBC | WebFlux |
| SSE endpoints or continuous data streaming | WebFlux is usually a natural choice |
| CRUD application mainly based on JDBC and blocking SDKs | Spring MVC is usually simpler |
| Existing MVC application needing only a few APIs returning reactive types | Reactive types can be integrated in MVC without migrating the whole stack |
| Primarily CPU-bound workload | Benchmark and design concurrency; WebFlux does not inherently make computations faster |

## 13. Design Workflow for a WebFlux Application

When starting a reactive web application, determine the following in order:

1. **Choose the web model:** annotated controllers or functional endpoints according to the preferred organization.
2. **Choose the result type:** use `Mono` for at most one result, `Flux` for a sequence of elements.
3. **Audit dependencies:** prefer `WebClient`, R2DBC, and reactive drivers; identify every blocking call.
4. **Choose the runtime:** use Reactor Netty or a compatible Servlet container according to deployment requirements.
5. **Define HTTP semantics:** status codes, headers, codecs, and media types, especially for SSE/NDJSON.
6. **Design for overload:** bound concurrency, buffers, payloads, timeouts, and rate limits.
7. **Design error handling and cancellation:** define HTTP mappings, resources to release, and side effects that may have already occurred.
8. **Test at both layers:** use `WebTestClient` for HTTP and `StepVerifier` for the reactive pipeline.

Spring WebFlux is the bridge between HTTP and the Publisher–Subscriber model. It provides routing, controllers, codecs, clients, and runtime integration so applications can use `Mono`/`Flux` in request/response handling. WebFlux's effectiveness depends on keeping the I/O path non-blocking, understanding backpressure limits at the network edge, managing cancellation, and choosing the right place for blocking tasks. Viewing WebFlux as one layer in an ecosystem alongside Reactive Streams, Reactor, the server runtime, and data drivers allows you to design reactive web applications with accurate semantics and better testability.
