# Controllers and Handlers Returning Mono or Flux

In a Spring WebFlux application, controllers or handlers typically return `Mono<T>` or `Flux<T>` instead of waiting for an object and returning it immediately. The Publisher becomes the core of HTTP processing: the framework registers the subscription, receives data signals, writes the response, and manages cancellation when the client disconnects. This design keeps a request flowing through a unified reactive pipeline from the web layer to services and repositories.

`Mono` fits responses with at most one result or representing completion only. `Flux` fits multiple elements, especially when streaming data. However, the return type only describes element cardinality; it does not automatically decide the HTTP status, content type, body encoding, or whether the response is streamed. The controller must explicitly combine the publisher with the HTTP contract.

## 1. Controllers Returning Mono for a Single Result

An endpoint reading by ID typically returns at most one object:

```java
@RestController
@RequestMapping("/orders")
class OrderController {
    private final OrderService orderService;

    OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @GetMapping("/{id}")
    Mono<ResponseEntity<OrderView>> findById(@PathVariable String id) {
        return orderService.findById(id)
            .map(OrderView::from)
            .map(ResponseEntity::ok)
            .defaultIfEmpty(ResponseEntity.notFound().build());
    }
}
```

The service returns `Mono<Order>`. The controller transforms the payload into `OrderView`, wraps it in HTTP 200, and maps an empty completion to HTTP 404. The framework subscribes to the publisher when handling the request; the controller does not need to call `subscribe()`.

A resource creation endpoint can return `Mono<ResponseEntity<OrderView>>` to determine the status and headers after obtaining the result:

```java
@PostMapping
Mono<ResponseEntity<OrderView>> create(@RequestBody Mono<CreateOrder> body) {
    return body
        .flatMap(orderService::create)
        .map(OrderView::from)
        .map(view -> ResponseEntity
            .created(URI.create("/orders/" + view.id()))
            .body(view));
}
```

The request body is also a publisher. Use `flatMap` to connect the request data to the order creation operation; the entire workflow executes only within the subscription managed by the framework. If the request body is invalid or the service emits an error, the error is routed to WebFlux's error-handling mechanism.

## 2. When to Use Mono, Flux, and Mono<Void>?

Choose the publisher type based on the endpoint's data contract:

| Return Type | Common Meaning | HTTP Example |
| --- | --- | --- |
| `Mono<T>` | At most one payload | Fetching a single order or profile |
| `Mono<Void>` | Signals completion or error only, no payload | Deleting a resource or recording an action |
| `Flux<T>` | Zero, one, or many payloads | Lists, feeds, or event streams |
| `Mono<ResponseEntity<T>>` | One payload with status/headers decided asynchronously | 200, 201, or 404 depending on the result |
| `ResponseEntity<Flux<T>>` | Status/headers known upfront, body is a multi-element stream | Streaming endpoint with fixed metadata |

Example of deleting a resource:

```java
@DeleteMapping("/{id}")
@ResponseStatus(HttpStatus.NO_CONTENT)
Mono<Void> delete(@PathVariable String id) {
    return orderService.delete(id);
}
```

When `Mono<Void>` completes normally, WebFlux returns HTTP 204 per `@ResponseStatus`; if the publisher emits an error, the error-handling mechanism decides the appropriate response. Do not use `map` to create a body from `Mono<Void>` because the source emits no `onNext`. If an acknowledgment payload is needed, use `thenReturn` or return a concrete result type.

## 3. Distinguishing Empty Completion from HTTP Errors

`Mono.empty()` is a normal completion with no payload. It does not automatically mean 404. The controller or handler must decide what empty represents in the HTTP contract:

```java
@GetMapping("/{id}/summary")
Mono<ResponseEntity<SummaryView>> summary(@PathVariable String id) {
    return summaryService.find(id)
        .map(SummaryView::from)
        .map(ResponseEntity::ok)
        .defaultIfEmpty(ResponseEntity.notFound().build());
}
```

If empty means the resource does not exist, mapping to 404 makes sense. If empty means the query succeeded with no content, the endpoint may use 204 or an empty response per contract. If the source emits `onError`, translate the error into an appropriate status via `@ExceptionHandler`, `@RestControllerAdvice`, or `onErrorMap` in the business layer.

Do not use `onErrorResume(error -> Mono.empty())` broadly to turn errors into 404. Doing so hides system failures such as timeouts or database unavailability and misleads the client into thinking the resource does not exist. Only convert a specific error type when the business domain clearly defines that mapping.

## 4. Controllers Returning Flux for Multiple Elements

A list endpoint can return `Flux<T>` directly:

```java
@GetMapping
Flux<OrderView> findRecent() {
    return orderService.findRecent()
        .map(OrderView::from);
}
```

The framework consumes the `Flux` elements and writes the response according to content negotiation and the selected codec. For finite sources, the response may be encoded as a JSON array. For long-lived sources or when sending elements as soon as data arrives, choose a streaming media type such as NDJSON or Server-Sent Events.

Do not call `collectList()` just to turn every `Flux` into a list before returning the response. Collecting forces the application to retain all elements until the source completes, increasing memory usage and delaying the first byte. Only collect when the endpoint genuinely contracts to return a finite collection with a reasonably bounded size.

## 5. Streaming with NDJSON or Server-Sent Events

NDJSON sends each JSON object on its own line. This is a suitable choice for unidirectional data feeds:

```java
@GetMapping(value = "/events", produces = MediaType.APPLICATION_NDJSON_VALUE)
Flux<EventView> events() {
    return eventService.stream()
        .map(EventView::from);
}
```

Server-Sent Events (SSE) push events in SSE format over HTTP. You can return `Flux<ServerSentEvent<T>>`:

```java
@GetMapping(value = "/notifications", produces = MediaType.TEXT_EVENT_STREAM_VALUE)
Flux<ServerSentEvent<NotificationView>> notifications() {
    return notificationService.streamForCurrentUser()
        .map(notification -> ServerSentEvent.builder(
                NotificationView.from(notification))
            .id(notification.id())
            .event("notification")
            .build());
}
```

`text/event-stream` informs the client that the response is an event stream. You can add `id`, `event`, `retry`, or heartbeat comments as needed. With non-terminating sources like a notification stream, the HTTP connection may stay open for a long time; define timeouts, heartbeats, authentication, connection limits, and client reconnection behavior.

`Flux<T>` does not by itself guarantee that data is sent incrementally right away. Encoding and flushing depend on the media type, codec, and server adapter. Use NDJSON or SSE when you want an explicit streaming contract; test with a real client to verify that individual elements arrive before the source completes.

## 6. ResponseEntity and Response Commit Timing

There are two common ways to structure responses:

```java
// Wait for the publisher to produce metadata and body before building ResponseEntity.
Mono<ResponseEntity<OrderView>> oneOrder(String id) {
    return service.findById(id)
        .map(order -> ResponseEntity.ok(OrderView.from(order)))
        .defaultIfEmpty(ResponseEntity.notFound().build());
}

// Metadata is known upfront; the body continues emitting multiple elements.
ResponseEntity<Flux<EventView>> eventFeed() {
    Flux<EventView> body = eventService.stream().map(EventView::from);
    return ResponseEntity.ok()
        .contentType(MediaType.APPLICATION_NDJSON)
        .body(body);
}
```

With `Mono<ResponseEntity<T>>`, the status and headers can depend on the publisher result before the response is created. With `ResponseEntity<Flux<T>>`, metadata is determined immediately while the body is subscribed to and written afterward.

Once the body has started being sent and the response is committed, an error occurring mid-stream usually cannot change the HTTP status to 500 or send a new JSON error response. The connection may be closed or the stream terminated as supported by the transport. Therefore, validate and perform steps that can fail before committing the response if a standard HTTP error must be returned; for long-lived streams, define a protocol to represent errors within the stream itself or require the client to reconnect.

## 7. Functional Endpoints Also Return Publishers

Spring WebFlux supports functional routing with `RouterFunction` and `HandlerFunction`. Handlers return `Mono<ServerResponse>`; the body can be `Mono<T>` or `Flux<T>`:

```java
@Bean
RouterFunction<ServerResponse> orderRoutes(OrderHandler handler) {
    return RouterFunctions.route()
        .GET("/functional/orders/{id}", handler::findById)
        .GET("/functional/events", handler::events)
        .build();
}

class OrderHandler {
    private final OrderService service;

    OrderHandler(OrderService service) {
        this.service = service;
    }

    Mono<ServerResponse> findById(ServerRequest request) {
        String id = request.pathVariable("id");
        return service.findById(id)
            .flatMap(order -> ServerResponse.ok()
                .contentType(MediaType.APPLICATION_JSON)
                .bodyValue(OrderView.from(order)))
            .switchIfEmpty(ServerResponse.notFound().build());
    }

    Mono<ServerResponse> events(ServerRequest request) {
        Flux<EventView> body = service.streamEvents()
            .map(EventView::from);
        return ServerResponse.ok()
            .contentType(MediaType.APPLICATION_NDJSON)
            .body(body, EventView.class);
    }
}
```

Functional endpoints follow the same principle: the handler returns a publisher to the framework and does not subscribe itself. `ServerResponse` describes status, headers, and body. `bodyValue` fits an already-materialized value; `body(publisher, elementClass)` fits a reactive body.

## 8. Keep Controllers Thin and Compose in the Service Layer

Controllers should focus on HTTP: reading path/query/header/body inputs, calling services, mapping DTOs, and choosing status/content types. Business rules, multi-source coordination, and domain error handling belong in the service layer so they can be reused and tested independently.

```java
@GetMapping("/{id}/details")
Mono<ResponseEntity<OrderDetailsView>> details(@PathVariable String id) {
    return orderService.loadDetails(id)
        .map(OrderDetailsView::from)
        .map(ResponseEntity::ok)
        .defaultIfEmpty(ResponseEntity.notFound().build());
}
```

Services can use `Mono.zip`, `flatMap`, timeouts, or fallbacks to aggregate data. The controller does not need to know about those internal steps. If a service returns `Mono<Void>`, the controller can annotate with `@ResponseStatus` or convert it to `ResponseEntity<Void>` if status/headers depend on the outcome.

Do not create a new subscription inside a controller via `subscribe()`. When a controller subscribes on its own, the framework cannot await the result, manage errors, tie the response to the publisher's lifecycle, or propagate cancellation when the client disconnects. Always return the publisher to the framework.

## 9. Centralized Error Handling

Domain business errors can be mapped to responses with `@RestControllerAdvice`:

```java
@RestControllerAdvice
class ApiErrorHandler {
    @ExceptionHandler(OrderNotFoundException.class)
    ResponseEntity<ApiError> notFound(OrderNotFoundException error) {
        return ResponseEntity.status(HttpStatus.NOT_FOUND)
            .body(new ApiError("ORDER_NOT_FOUND", error.getMessage()));
    }

    @ExceptionHandler(IllegalArgumentException.class)
    ResponseEntity<ApiError> badRequest(IllegalArgumentException error) {
        return ResponseEntity.badRequest()
            .body(new ApiError("INVALID_REQUEST", error.getMessage()));
    }
}
```

WebFlux supports both synchronous and reactive exception handlers. If additional reactive work is needed to build the error response, the handler can return `Mono<ResponseEntity<ApiError>>`. Map specific error types and avoid exposing internal details such as SQL, tokens, or stack traces in public responses.

Errors occurring before the response is committed can be mapped to status and body through exception handling. Errors arising while streaming the body require separate handling because headers/status may already have been sent. With SSE, some applications represent a domain error as a typed event before ending the stream; transport or unrecoverable errors may still close the connection.

## 10. Validation and Reactive Request Bodies

A request body can be received as a plain object or a publisher. When using `Mono<CreateOrder>`, validation and service invocation can be chained via `flatMap`:

```java
@PostMapping
Mono<ResponseEntity<OrderView>> create(
        @Valid @RequestBody Mono<CreateOrder> command) {
    return command
        .flatMap(orderService::create)
        .map(OrderView::from)
        .map(view -> ResponseEntity
            .created(URI.create("/orders/" + view.id()))
            .body(view));
}
```

The codec decodes the body into an object, and decoding/validation errors are turned into error signals according to WebFlux configuration. For large or streaming request bodies, you can accept `Flux<T>` if the format and codec support it; define size limits, how invalid elements are handled, and whether partial processing is acceptable before the entire body is validated.

Do not call `collectList()` on a large streaming body merely for convenience if the business logic does not require the entire collection at once. Buffering the full body increases memory usage and can create bottlenecks. If the entire payload must be validated before producing side effects, use explicit size limits or an appropriate staging mechanism.

## 11. Cancellation Tied to the HTTP Request Lifecycle

When the client disconnects or the framework no longer needs the body, the response subscription can be cancelled. Cancellation propagates through the pipeline to the source publisher and inner publishers according to their capabilities. This is why controllers should return publishers instead of subscribing themselves: the framework can bind processing lifecycles to the request.

Cancellation does not guarantee that all underlying work stops instantaneously. A blocking API that does not support interruption may keep running on a worker thread; an external service may have already received the request before cancellation arrives. For streaming, release listeners, cursors, or broker subscriptions when downstream cancels. For blocking tasks, configure timeouts on the client itself and isolate them on an appropriate scheduler.

`doFinally` can be used to record subscription termination:

```java
@GetMapping(value = "/events", produces = MediaType.APPLICATION_NDJSON_VALUE)
Flux<EventView> events() {
    return eventService.stream()
        .map(EventView::from)
        .doFinally(signal -> metrics.recordStreamTermination(signal));
}
```

This hook is suitable for complete, error, or cancel metrics and logging. If resources need to be released, ensure the source or service uses cleanup mechanisms such as `using`/`usingWhen`; do not rely on observation hooks in place of asynchronous cleanup.

## 12. Do Not Block the Event Loop

WebFlux controllers should keep processing steps non-blocking. Do not call `.block()`, synchronous JDBC, or blocking libraries directly on an event-loop thread:

```java
// Avoid calling directly inside a WebFlux controller.
Order order = blockingJdbcRepository.findById(id);
```

If a blocking library cannot yet be replaced, wrap the call in `Mono.fromCallable` and offload the source to `boundedElastic` in the adapter layer:

```java
Mono<Order> findBlocking(String id) {
    return Mono.fromCallable(() -> blockingJdbcRepository.findById(id))
        .subscribeOn(Schedulers.boundedElastic());
}
```

The controller calls the reactive service as usual. Limit concurrency and configure timeouts for blocking libraries; `boundedElastic` isolates blocked threads rather than making synchronous APIs non-blocking.

## 13. Testing Controllers with WebTestClient

`WebTestClient` tests WebFlux's HTTP contract without manually subscribing to the controller's publisher:

```java
@WebFluxTest(OrderController.class)
class OrderControllerTest {
    @Autowired
    WebTestClient client;

    @MockBean
    OrderService orderService;

    @Test
    void returnsOrderWhenFound() {
        given(orderService.findById("42"))
            .willReturn(Mono.just(new Order("42", "PAID")));

        client.get()
            .uri("/orders/42")
            .exchange()
            .expectStatus().isOk()
            .expectBody(OrderView.class)
            .value(view -> assertEquals("42", view.id()));
    }

    @Test
    void returnsNotFoundWhenPublisherIsEmpty() {
        given(orderService.findById("missing"))
            .willReturn(Mono.empty());

        client.get()
            .uri("/orders/missing")
            .exchange()
            .expectStatus().isNotFound();
    }
}
```

For streaming endpoints, verify the content type and multiple body elements. If you need to verify that data is sent incrementally before the source completes, use a test source whose emission timing you control and consume the response via `WebTestClient`'s streaming API; checking only a final JSON array does not prove the response actually streams.

At the service layer, use `StepVerifier` to test `Mono`/`Flux` values, errors, completion, and cancellation. Combining service tests with HTTP tests helps distinguish bugs in the business pipeline from bugs in status, header, or codec mapping.

## 14. Choosing the Return Type by HTTP Contract

| Endpoint Requirement | Suggested Return Type | Decisions to Make |
| --- | --- | --- |
| Look up a single resource | `Mono<T>` or `Mono<ResponseEntity<T>>` | Is empty 404, 204, or another response? |
| Create a resource | `Mono<ResponseEntity<T>>` | Status 201, `Location`, and body |
| Delete or payload-less action | `Mono<Void>` | Success status and error mapping |
| Return a finite list | `Flux<T>` or `Mono<List<T>>` | Stream elements or intentionally collect into a collection? |
| Continuous event feed | `Flux<T>` with NDJSON/SSE | Reconnect, timeout, heartbeat, and cancellation |
| Functional endpoint | `Mono<ServerResponse>` | Status, headers, and body publisher |

Let the controller or handler describe the HTTP contract and return the publisher so the framework owns the subscription. Use `Mono` for a single result or completion-only, `Flux` for multiple elements; choose media types and codecs to define how the body is sent; map empty and error signals according to business semantics; and keep blocking operations in adapters with appropriate schedulers. When the response, subscription, and request lifecycle are properly connected, a WebFlux application can handle asynchronous I/O while keeping statuses, errors, cancellation, and backpressure in one consistent pipeline.
