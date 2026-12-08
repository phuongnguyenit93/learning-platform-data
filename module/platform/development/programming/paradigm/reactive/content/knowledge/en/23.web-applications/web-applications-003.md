# Web Applications

## The Event Loop and Lifecycle of an HTTP Request

In a reactive web application, the server can accept many HTTP connections without dedicating a separate thread to each request for the entire duration of I/O waiting. Instead, event-loop threads process readiness events such as a socket becoming readable, a socket becoming writable, or a task completing. When a request needs to wait for a database, another service, or a timer, the reactive pipeline can pause emitting signals and resume once the result is ready.

With Spring WebFlux running on Reactor Netty, the event loop is the foundation of the non-blocking I/O model. An HTTP request travels through the server adapter, filter chain, handler dispatcher, controller, and response-writing components. These steps coordinate through types like **Mono** and **Flux**. Understanding the request flow and the role of the event loop helps avoid blocking critical threads, manage cancellation, and leverage backpressure when reading or writing data.

### 1. The Event Loop Handles Many Connections via Readiness Events

An event loop is a continuous loop waiting for and processing I/O events. Instead of blocking one thread per socket waiting for data, the event loop monitors multiple connections and processes only the connections that have events ready to be served.

Conceptual model:

~~~text
Multiple HTTP connections
       |
       v
 I/O event monitor
       |
       v
  Event-loop thread
       |
       +---- read request A
       |
       +---- write response B
       |
       +---- continue request C
       |
       +---- handle socket D events
~~~

A single event-loop thread can interleave work across many connections. While one request waits on non-blocking I/O, the thread can return to handling events for other requests. This allows efficient thread utilization when the application has many concurrent connections and spends most of its time waiting on I/O.

The event loop does not make all work asynchronous. A long-running CPU-bound calculation or a blocking JDBC call still occupies the thread while executing. If that work runs on an event-loop thread, other connections assigned to the same event loop may be delayed as well.

### 2. Thread-per-Request Model vs. Event-Loop Model

In the traditional thread-per-request model, the server typically binds a worker thread to each active request. When the thread calls a blocking API, it waits for the result and cannot perform other work during that interval.

In the event-loop model, a small number of threads handle many connections. When encountering a non-blocking I/O operation, the pipeline registers a continuation for when the result is ready instead of holding the event-loop thread waiting for the response.

| Characteristic | Thread-per-Request with Blocking I/O | Event Loop with Non-Blocking I/O |
| --- | --- | --- |
| Thread allocation | Typically one processing thread per active request | A pool of event-loop threads serving many connections |
| While waiting on I/O | Request thread is held in a waiting state | Event loop can process events for other connections |
| Blocking tasks | Can block the request's thread | If run on the event loop, can slow down many requests |
| Result coordination | Resumes after the blocking call returns | Callbacks/signals resume the pipeline when I/O is ready |
| Best suited for | Synchronous applications and blocking libraries | Applications with non-blocking APIs and reactive pipelines |

Both models can serve HTTP. Reactive is not automatically faster in every scenario; its benefit depends on the I/O wait ratio, thread usage, processing overhead, and scalability of downstream dependencies.

### 3. Lifecycle of an HTTP Request in Spring WebFlux

When using Reactor Netty as the server, a request typically moves through the following stages:

~~~text
Client sends HTTP request
          |
          v
Reactor Netty reads bytes from socket
          |
          v
Converted into ServerHttpRequest / ServerHttpResponse
          |
          v
HttpHandler and WebFilter chain
          |
          v
DispatcherHandler
          |
          +--> HandlerMapping locates handler
          |
          +--> HandlerAdapter invokes handler/controller
          |
          +--> HandlerResultHandler handles the result
          |
          v
Encode body and write response non-blockingly
          |
          v
HTTP response completes or terminates with error
~~~

Key components:

- **Reactor Netty server:** receives and sends data over sockets using a non-blocking I/O model.
- **HttpHandler:** the entry point of Spring WebFlux for handling requests/responses.
- **WebFilter:** a component wrapping request processing, commonly used for authentication, CORS, logging, or correlation IDs.
- **DispatcherHandler:** dispatches the request to the appropriate handler.
- **HandlerMapping:** locates the controller or handler based on route and request conditions.
- **HandlerAdapter:** invokes the resolved handler, such as a controller method.
- **HandlerResultHandler:** processes the return value and writes the response, including reactive types.

Implementation details may vary when WebFlux runs on a different server adapter. However, the processing lifecycle at the Spring layer still revolves around locating the handler, invoking the handler, handling the result, and writing the response.

### 4. From Controller to Publisher

In WebFlux, a controller typically returns a Publisher instead of waiting for a result and returning a synchronous object. **Mono** fits responses with zero or one element; **Flux** fits responses with many elements or data streams.

~~~java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

@RestController
class OrderController {
    private final OrderService orderService;

    OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @GetMapping("/orders/{id}")
    Mono<OrderView> findOne(@PathVariable String id) {
        return orderService.findById(id);
    }

    @GetMapping("/orders")
    Flux<OrderView> findAll() {
        return orderService.findAll();
    }
}
~~~

When the framework processes the return value, it subscribes to the Publisher and connects signals to the HTTP response creation process. The controller does not need to call **subscribe()** itself. The framework owns the subscription at the HTTP boundary and can coordinate the response lifecycle.

If a controller calls **subscribe()** internally and then returns a different response, that work becomes a detached subscription. The framework no longer has full control over errors, cancellation, and completion timing of that side work. Return the Publisher from the controller and compose steps using reactive operators.

### 5. When Is a Request Considered Complete?

A reactive HTTP request is not complete merely because the controller method has returned a **Mono** or **Flux**. The Publisher may not have emitted data yet, may be waiting on I/O, or may be streaming many elements. The response can only end after body writing completes, or when terminated by an error or cancellation.

For a **Mono**, the lifecycle typically looks like this:

~~~text
HTTP request
    |
    v
Controller returns Mono<Response>
    |
    v
Framework subscribes
    |
    +---- onNext(response) ---> encode and write body
    |
    +---- onComplete ---------> complete response
    |
    +---- onError ------------> handle HTTP error
~~~

With **Mono.empty()**, there is no response element to write. The application needs to define appropriate semantics, such as returning 404 by mapping to a domain error or using an empty response with an explicit status. Do not assume an empty Mono automatically means HTTP 404.

With **Flux**, the framework can write multiple elements. If the response is standard JSON, the codec may serialize the elements according to the corresponding format. If the response is a long-lived stream like Server-Sent Events, the connection may stay open until the source completes, errors, or the client disconnects.

### 6. Reading the Request Body Reactively

WebFlux can represent the request body as a **Mono** or **Flux**. For a single JSON body, controllers typically receive an object decoded by a codec:

~~~java
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

@PostMapping("/orders")
Mono<OrderView> create(@RequestBody Mono<CreateOrder> request) {
    return request.flatMap(orderService::create);
}
~~~

The body is decoded and delivered as a Mono. **flatMap** chains the decoded result into the order creation operation, preserving the asynchronous pipeline. The controller does not need to block to obtain the request object.

For large data or multi-element streams, the body can be accepted as a Flux:

~~~java
@PostMapping("/events/import")
Mono<ImportSummary> importEvents(
    @RequestBody Flux<IncomingEvent> events
) {
    return importService.process(events);
}
~~~

When the service consumes the Flux by demand, reading the body can be regulated according to downstream capacity. Avoid collecting the entire stream into an in-memory list if the data is large and can be processed element by element.

### 7. Writing the Response and Backpressure

When the response body is a Flux, the rate of data production may differ from the rate at which the client receives data. Backpressure allows Reactive Streams-compliant Publishers to coordinate demand from downstream. When the response-writing layer is not yet ready, demand propagates backward through the pipeline to regulate emission of the next element.

Example of an event-streaming endpoint:

~~~java
import org.springframework.http.MediaType;
import org.springframework.http.codec.ServerSentEvent;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Flux;

@RestController
class EventController {
    private final EventService eventService;

    EventController(EventService eventService) {
        this.eventService = eventService;
    }

    @GetMapping(
        value = "/events",
        produces = MediaType.TEXT_EVENT_STREAM_VALUE
    )
    Flux<ServerSentEvent<EventView>> events() {
        return eventService.stream()
            .map(event -> ServerSentEvent.builder(event).build());
    }
}
~~~

In an SSE endpoint, each Flux element can become an event sent to the client. Connections generally stay open longer than for a typical JSON response. The source needs queue-bounding policies and handling for slow clients; if a source adapter does not support demand, choose an appropriate buffer, drop, or latest strategy.

Backpressure does not guarantee that the client always reads data quickly. It helps reactive components coordinate demand, but non-compliant sources or application-created queues still require bounds. For long-lived streams, consider heartbeats, timeouts, reconnection, and replay policies according to product requirements.

### 8. Where Does WebFilter Sit in the Request Lifecycle?

**WebFilter** wraps request processing. Filters can inspect metadata, authenticate, log, or add information to the Reactor Context. A reactive filter returns **Mono<Void>** representing downstream processing and completes when the response chain finishes.

~~~java
import org.springframework.stereotype.Component;
import org.springframework.web.server.ServerWebExchange;
import org.springframework.web.server.WebFilter;
import org.springframework.web.server.WebFilterChain;
import reactor.core.publisher.Mono;

@Component
class RequestTraceFilter implements WebFilter {
    @Override
    public Mono<Void> filter(
        ServerWebExchange exchange,
        WebFilterChain chain
    ) {
        String requestId =
            exchange.getRequest().getId();

        return chain.filter(exchange)
            .contextWrite(context ->
                context.put("requestId", requestId)
            );
    }
}
~~~

Filters should not block to authenticate or query metadata. If a reactive authentication service must be called, compose that Publisher with **flatMap** before invoking the chain. If a blocking library is used, defer the call and schedule it on an appropriate scheduler.

Filter ordering determines the wrapping order around the request. A filter can perform work before calling the chain, then observe chain completion or error using operators such as **doOnSuccess**, **doOnError**, or **doFinally**. Do not treat the completion callback as the moment the client has fully processed the data; it reflects the server-side processing lifecycle.

### 9. Error Handling and Mapping to HTTP Responses

Errors in the pipeline can arise when calling services, accessing data, decoding requests, or executing business logic. WebFlux allows handling errors inline using **onErrorResume**, or centralized error mapping via **WebExceptionHandler** and **@ExceptionHandler** inside **@ControllerAdvice**.

Example of translating a domain error to an HTTP status:

~~~java
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
class ApiExceptionHandler {
    @ExceptionHandler(OrderNotFoundException.class)
    @ResponseStatus(HttpStatus.NOT_FOUND)
    ErrorBody handleNotFound(OrderNotFoundException error) {
        return new ErrorBody("ORDER_NOT_FOUND", error.getMessage());
    }
}
~~~

With centralized handling, controllers keep business pipelines clean while exception handlers map known error types to appropriate responses. Unhandled errors still flow to the framework/server default error-handling mechanism.

Do not catch all errors and return HTTP 200 with an empty body. Preserve distinctions among authentication failures, not-found errors, conflicts, rate-limit errors, and system errors. Also avoid exposing stack traces or sensitive information in public responses.

### 10. Blocking on the Event Loop Affects Many Requests

A WebFlux application may use event-loop threads to handle requests. If a controller or service calls a blocking API directly, the processing thread can be held:

~~~java
// Unsuitable on an event-loop thread:
Order order = jdbcRepository.findById(orderId);
return Mono.just(toView(order));
~~~

The snippet above executes the JDBC query before creating the Mono. Even though the result is subsequently wrapped in **Mono.just**, the blocking call has already happened. When run on an event loop, it can slow down other requests processed on the same thread group.

If JDBC cannot yet be replaced with R2DBC or a non-blocking client, defer the call and shift it to an appropriate scheduler:

~~~java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<OrderView> findOrder(String orderId) {
    return Mono.fromCallable(() ->
            jdbcRepository.findById(orderId)
        )
        .subscribeOn(Schedulers.boundedElastic())
        .map(this::toView);
}
~~~

**fromCallable** defers the call until subscription and turns exceptions into **onError**. **subscribeOn(boundedElastic())** schedules subscription to the blocking source on an appropriate scheduler. This is a transitional integration measure; whenever possible, use a true reactive driver to avoid holding threads while waiting on I/O.

Do not place **publishOn** after a blocking call has already occurred expecting to move that call to another scheduler. The scheduler must be placed around the lazy source so the blocking operation runs in the right place.

### 11. Cancellation When the Client Disconnects

A client can cancel a request by closing the connection, cancelling a client-side subscription, or stopping consumption of a stream. When the server detects the response is no longer being consumed, cancellation can propagate backward through the reactive pipeline.

This allows active Publishers to stop, release resources, and avoid continuing computation for a response that no longer has a recipient. However, cancellation is not a rollback: a database write already committed or a notification already sent externally may not be retractable.

Resource-holding operations should tie cleanup to the Publisher's lifecycle, for example using **usingWhen** for reactive resources. For blocking calls that do not support interruption or cancellation, a cancel request does not necessarily stop in-progress work immediately. Therefore, configure timeouts at the client/driver layer and set appropriate execution bounds.

With SSE or WebSocket, clients may maintain long-lived connections. Define policies for when a client loses connection, whether reconnection is allowed, and where a new consumer can replay data from. For critical events, a durable source or broker is usually more appropriate than keeping full history in server memory.

### 12. Reactor Context in the HTTP Lifecycle

Reactor Context is attached to a subscription and can carry metadata across the pipeline regardless of the current thread. In web applications, the context typically holds a correlation ID, tenant ID, or request observability metadata. A WebFilter is an appropriate place to populate metadata extracted from the request.

~~~java
import reactor.core.publisher.Mono;

Mono<String> currentRequestId =
    Mono.deferContextual(context ->
        Mono.just(context.get("requestId"))
    );
~~~

Because the Context travels with the subscription, it remains readable after the pipeline switches schedulers. This differs from relying on **ThreadLocal**, which is bound to a thread and does not automatically follow signals across thread boundaries. Do not store mutable request objects or sensitive data arbitrarily in Context; include only necessary metadata and manage its lifecycle properly.

### 13. Testing the HTTP Lifecycle

**WebTestClient** allows testing WebFlux endpoints without starting a real server in many cases. It can verify response status, headers, and body:

~~~java
import org.springframework.test.web.reactive.server.WebTestClient;

WebTestClient client =
    WebTestClient.bindToController(new OrderController(orderService))
        .build();

client.get()
    .uri("/orders/42")
    .exchange()
    .expectStatus().isOk()
    .expectBody()
    .jsonPath("$.id").isEqualTo("42");
~~~

For service pipelines, **StepVerifier** tests signals independently of the HTTP layer:

~~~java
import reactor.test.StepVerifier;

StepVerifier.create(orderService.findById("42"))
    .expectNextMatches(order -> order.id().equals("42"))
    .verifyComplete();
~~~

Important scenarios should be tested individually:

- Valid requests return the expected status, headers, and body.
- Invalid requests are mapped to appropriate HTTP errors.
- Empty Publishers have well-defined HTTP behavior.
- Errors from downstream dependencies do not leak internal information.
- When a client cancels a stream, the source receives cancellation and cleans up properly.
- Stream endpoints do not maintain unbounded queues when clients consume slowly.

Testing controllers with WebTestClient verifies the HTTP contract; testing services with StepVerifier verifies the Publisher contract. Combining both levels helps separate HTTP mapping bugs from bugs in the reactive pipeline.

### 14. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| Using WebFlux automatically makes all code non-blocking | Only non-blocking APIs avoid holding threads while waiting; JDBC or **Thread.sleep** still blocks |
| Returning a Mono means the request is already done | The framework still has to subscribe, receive signals, and write the response |
| One event-loop thread handles only one request | Event loops can interleave processing across many connections |
| **Mono.just(blockingCall())** makes the call lazy | The call already ran before the Mono was created |
| Cancellation rolls back work already done | Cancellation stops active work if the source supports it; committed side effects still remain |
| Backpressure protects every queue | External sources or unbounded buffers can still grow memory usage |
| **ThreadLocal** always follows the request across threads | Context bound to the subscription is more suitable for reactive metadata |

### 15. How to Read and Design a Request Lifecycle

When analyzing a WebFlux endpoint, trace the following questions:

1. Which server adapter receives the request, and which thread handles I/O?
2. Which filters run before the handler, and what metadata is added to Context?
3. Does the handler/controller return Mono or Flux, and when does the Publisher start its work?
4. Is the data source non-blocking, or is it calling a blocking library?
5. Which scheduler is used for blocking sources and CPU-bound steps?
6. How does the framework/codec write the response, and how is demand propagated to the source?
7. Which HTTP status codes are errors mapped to?
8. When the client disconnects, which components do cancellation and cleanup flow through?

In the REACTIVE_PROGRAMMING module, the event loop and HTTP lifecycle demonstrate how Publisher–Subscriber concepts operate in a real web application. The event loop processes I/O events across many connections; WebFlux connects requests to `Mono`/`Flux` pipelines; the framework manages subscriptions and response writing; and backpressure, cancellation, and schedulers coordinate to keep resource usage under control. Good design requires keeping the event loop unblocked and tying the lifecycle of data sources to the true lifecycle of the HTTP request.
