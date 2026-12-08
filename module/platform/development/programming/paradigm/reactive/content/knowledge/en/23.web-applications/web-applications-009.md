# Error Handling, Timeouts, and Request Security Context

A WebFlux request typically passes through multiple asynchronous steps: authenticating the user, checking permissions, calling services or databases, transforming results, and writing the response. Any step can fail or wait too long. Meanwhile, metadata such as principal, tenant ID, and request ID must remain attached to the right request even as the pipeline hops across multiple threads. Good design handles errors at the HTTP boundary, enforces appropriate deadlines, and preserves the security context per subscription.

This lesson belongs to the **Web Applications** chapter of the `REACTIVE_PROGRAMMING` module. The module teaches reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure; learners practice `Mono`, `Flux`, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem. The focus here is coordinating error handling, timeouts, and security context in a Spring WebFlux application.

After this lesson, you will be able to:

- Distinguish business errors, infrastructure errors, timeouts, and cancellation in reactive requests.
- Translate internal errors into structured HTTP responses using `@RestControllerAdvice`.
- Place timeouts at the right boundaries and understand the difference between a `Mono` deadline, a `Flux` idle timeout, and an HTTP client timeout.
- Retrieve the principal from Reactor Context via reactive Spring Security.
- Preserve security metadata across `publishOn` without relying on `ThreadLocal`.
- Avoid retries or fallbacks that weaken authentication and authorization policies.
- Test status codes, timeouts, security context, and cancellation using `WebTestClient` and `StepVerifier`.

## 1. Lifecycle of a WebFlux Request

In Spring WebFlux, requests are processed by a chain of reactive filters and handlers. Handlers typically return `Mono` for a single response or `Flux` for a streaming response. Steps inside the pipeline do not necessarily execute on the same thread.

```text
HTTP request
    |
    v
WebFilter chain
    |
    +--> Authentication / Authorization
    |
    v
Controller / Handler
    |
    v
Service Publisher (Mono / Flux)
    |
    +--> database / WebClient / business rules
    |
    v
HTTP response
```

Three categories of information must be managed end to end:

- **Results and errors:** data, empty completions, or exceptions from processing steps.
- **Timing:** connection time, service wait time, request deadline, and silence duration on streams.
- **Security context:** authentication, principal, authorities, and metadata attached to the request.

These categories interact yet play distinct roles. A timeout can cause a subscription to be cancelled; cancellation must propagate to the source to release resources. The security context must remain accurate for the active subscription even when threads change. Errors must map to HTTP responses without leaking internal details.

## 2. Classify Errors Before Mapping to HTTP Statuses

Do not convert every exception into the same status or return raw exception messages to clients. Classify errors according to request semantics:

| Error Type | Example | Common HTTP Response |
|---|---|---|
| Invalid input | Missing required field, bad format | `400 Bad Request` or `422 Unprocessable Content` per API contract. |
| Resource not found | ID does not exist or hidden by policy | `404 Not Found`. |
| State conflict | Updating stale version, duplicate business key | `409 Conflict`. |
| Unauthenticated | Missing or invalid credentials | `401 Unauthorized`. |
| Insufficient permissions | Authenticated but not permitted to act | `403 Forbidden`. |
| Upstream service timeout | WebClient waiting on another service past deadline | `504 Gateway Timeout` when the API acts as a gateway to upstream. |
| Service temporarily unavailable | Exhausted pool, dependency under maintenance | `503 Service Unavailable` when the server temporarily cannot serve. |
| Unexpected error | Bug or unknown system state | `500 Internal Server Error`. |

Exact status codes are part of the API contract. For example, a timeout due to server overload might be specified as `503`, whereas waiting on an upstream service typically fits `504`. Align classification across controllers, gateways, and clients.

### Empty Does Not Equal Error

A `Mono` that completes without emitting a value is an empty completion. When a lookup finds no resource, the application can convert empty into a domain exception mapped to `404`, or return `ResponseEntity.notFound()` directly in the controller.

```java
Mono<Order> order = orderRepository.findById(orderId)
    .switchIfEmpty(Mono.error(new OrderNotFoundException(orderId)));
```

`switchIfEmpty` handles completion with no value. `onErrorResume` handles `onError`. Do not use `onErrorResume` to catch empty cases.

## 3. Translating Internal Errors into HTTP Responses

Services should emit exceptions meaningful to the business domain or infrastructure rather than constructing HTTP responses at every layer. Controller advice can translate exceptions into consistent responses.

```java
@RestControllerAdvice
class ApiExceptionHandler {

    @ExceptionHandler(OrderNotFoundException.class)
    Mono<ResponseEntity<Map<String, String>>> notFound(
            OrderNotFoundException error) {
        return Mono.just(ResponseEntity.status(HttpStatus.NOT_FOUND)
            .body(Map.of(
                "code", "ORDER_NOT_FOUND",
                "message", "Order not found"
            )));
    }

    @ExceptionHandler(RequestDeadlineExceededException.class)
    Mono<ResponseEntity<Map<String, String>>> gatewayTimeout(
            RequestDeadlineExceededException error) {
        return Mono.just(ResponseEntity.status(HttpStatus.GATEWAY_TIMEOUT)
            .body(Map.of(
                "code", "UPSTREAM_TIMEOUT",
                "message", "Request processing service responded past deadline"
            )));
    }
}
```

The example uses `Map` to keep the illustration brief. Real APIs should use a stable error DTO or `ProblemDetail` if supported by the Spring version and used by the application contract. Never include stack traces, SQL queries, internal addresses, tokens, or credentials in responses.

Controllers simply assemble the pipeline and let errors reach the HTTP handling boundary:

```java
@RestController
@RequestMapping("/api/orders")
class OrderController {
    private final OrderService orderService;

    @GetMapping("/{orderId}")
    Mono<OrderDto> getOrder(@PathVariable String orderId) {
        return orderService.findById(orderId)
            .switchIfEmpty(Mono.error(
                new OrderNotFoundException(orderId)
            ));
    }
}
```

Errors not handled inside the controller proceed to WebFlux's exception-handling mechanism. `@RestControllerAdvice` fits controller-layer errors; `WebExceptionHandler` is a lower-level WebFlux extension point when errors across web filters and handlers must be handled more broadly.

### Use `onErrorMap` and `onErrorResume` at the Right Layer

`onErrorMap` converts a technical exception into an application-meaningful exception:

```java
Mono<OrderDto> order = orderClient.fetch(orderId)
    .onErrorMap(WebClientRequestException.class,
        error -> new OrderDependencyException(orderId, error));
```

`onErrorResume` switches the error branch to another Publisher, such as a cache for an identified transient failure:

```java
Mono<OrderDto> order = orderClient.fetch(orderId)
    .onErrorResume(TemporaryDependencyException.class,
        error -> orderCache.find(orderId));
```

Use fallbacks only when cached data satisfies the API's consistency requirements. Never turn authentication errors, authorization errors, or programming bugs into a default value. When a fallback succeeds, the primary source error no longer reaches downstream, so record metrics or logs before recovering.

```java
Mono<OrderDto> order = orderClient.fetch(orderId)
    .doOnError(error -> metrics.increment("order.upstream.failure"))
    .onErrorResume(TemporaryDependencyException.class,
        error -> orderCache.find(orderId));
```

Do not catch `Throwable` and return `200 OK` for all cases. Doing so hides system failures and misleads clients into thinking the request succeeded.

## 4. Timeouts Have Multiple Layers

A web request can wait at several points: opening a connection, sending a request, waiting for response headers, reading the body, or waiting on an internal Publisher. A single timeout at the controller does not replace every infrastructure timeout.

| Timeout | Scope | Example Purpose |
|---|---|---|
| Connect timeout | Establishing connection to upstream | Avoid waiting too long for TCP connect. |
| Response/read timeout | Waiting for response or data from upstream | Prevent dependent requests from hanging. |
| Publisher timeout | Waiting for reactive signals in a pipeline | Limit wait time for a result or silence period. |
| Request deadline | Total time the API is allowed to consume | Ensure requests stay within the system's time budget. |

Allocate budgets from the overall deadline. For example, if an API has a 2-second deadline, do not give each sequential dependency a 2-second timeout; total time could exceed the deadline. Reserve portions for authentication, dependencies, and response serialization.

### `timeout` with `Mono`

For `Mono`, `timeout(Duration)` emits an error if the Publisher does not emit a signal within the specified limit. Timeout errors can be mapped to application exceptions:

```java
Mono<OrderDto> findOrder(String orderId) {
    return orderClient.fetch(orderId)
        .timeout(Duration.ofSeconds(2))
        .onErrorMap(TimeoutException.class,
            error -> new RequestDeadlineExceededException(orderId, error));
}
```

Here, timeout wraps the `orderClient.fetch` Publisher. If the source emits no result within two seconds, Reactor emits `TimeoutException`; `onErrorMap` translates it into an exception recognized by controller advice.

Another overload accepts a fallback Publisher upon timeout:

```java
Mono<OrderDto> findOrder(String orderId) {
    return orderClient.fetch(orderId)
        .timeout(
            Duration.ofSeconds(2),
            Mono.error(new RequestDeadlineExceededException(orderId))
        );
}
```

The fallback Publisher is subscribed when the timeout occurs. It can be a backup source, but consider the remaining time budget. If the fallback can also be slow, place an overall deadline around the entire chain instead of letting each branch consume unbounded time.

### `timeout` with `Flux`: Inter-Signal Timeout

For `Flux`, `timeout(Duration)` normally bounds the wait time for the next signal. Each `onNext` can restart the timer for the subsequent signal. Thus, it fits an idle timeout for a stream, rather than inherently capping the total duration of the entire stream.

```java
Flux<PriceUpdate> prices = priceFeed.stream()
    .timeout(Duration.ofSeconds(15));
```

If the price feed emits no update for 15 seconds, the pipeline signals a timeout. If the feed emits steadily every 10 seconds, the stream can continue for more than 15 seconds in total.

If business rules require bounding total stream duration, enforce an overall deadline at the request or subscription layer. `take(Duration)` has different semantics: it completes the stream after the duration instead of emitting a timeout error. Choose according to the API contract; a normally completed stream is not the same as a timed-out stream.

### WebClient Timeouts

`timeout` on a `Mono` wrapping `WebClient` is a Publisher-level bound. HTTP client configuration also has separate connection and response timeouts. Example with Reactor Netty:

```java
HttpClient httpClient = HttpClient.create()
    .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 1_000)
    .responseTimeout(Duration.ofSeconds(2));

WebClient webClient = WebClient.builder()
    .clientConnector(new ReactorClientHttpConnector(httpClient))
    .build();
```

This is an illustrative configuration example; choose values aligned with the API deadline and your Reactor Netty version. Connect timeout bounds connection establishment; `responseTimeout` controls waiting for response/data per client semantics. To bound total operation duration, add `timeout` on the outermost Publisher.

Do not set every timeout to the exact same number without considering ordering. Connect timeout must be shorter than the overall deadline; dependency timeouts must also leave room for fallbacks, error mapping, and response writing.

## 5. Retries and Timeouts Must Have Clear Ordering

Where `retryWhen` sits relative to `timeout` changes the time budget:

```java
// Each attempt has its own timeout.
Mono<Response> perAttemptTimeout = client.call()
    .timeout(Duration.ofSeconds(1))
    .retryWhen(Retry.max(2)
        .filter(TransientNetworkException.class::isInstance));

// A single deadline wraps the entire retry sequence.
Mono<Response> overallDeadline = client.call()
    .retryWhen(Retry.max(2)
        .filter(TransientNetworkException.class::isInstance))
    .timeout(Duration.ofSeconds(3));
```

In the first example, each resubscription gets a one-second timeout. Total duration can exceed one second due to multiple attempts and backoff delays. In the second example, the outer timeout covers the whole retry sequence; once three seconds pass, the entire chain is cancelled.

Retries should apply only to transient errors and operations safe to repeat. Never retry `401`, `403`, validation errors, or business errors that will not resolve on their own. For write commands, require idempotency keys or status verification to prevent duplicate execution when the request reached upstream but the response was lost.

## 6. Cancellation When the Client Disconnects

In WebFlux, when the client closes the connection or stops receiving the response, the response body subscription can be cancelled. Cancellation should propagate to upstream Publishers to stop any stoppable work.

```text
Client disconnect / request timeout
              |
              v
       cancel response stream
              |
              v
        controller Publisher
              |
              v
       service / WebClient
              |
              v
       resource cleanup
```

Cancellation is not `onError`. Therefore, `onErrorResume` does not run to produce a fallback response when the client has disconnected. Avoid continuing service calls just to build a response that no client is left to receive.

If the pipeline holds resources, bind cleanup to the lifecycle with `using` or `usingWhen`. For async resources such as reactive connections, `usingWhen` lets you specify separate cleanup for complete, error, and cancel.

`doFinally` can observe `SignalType.CANCEL` to record metrics:

```java
return orderService.streamOrders(customerId)
    .doFinally(signal -> {
        if (signal == SignalType.CANCEL) {
            metrics.increment("orders.stream.cancelled");
        }
    });
```

This is a synchronous observation hook. Do not use `doFinally` as the sole place for asynchronous cleanup that must be awaited.

## 7. Security Context in WebFlux Applications

Reactive Spring Security stores `SecurityContext` in the subscription's Reactor Context. This allows the principal to remain available when the pipeline switches to another scheduler, rather than relying on a single thread's `ThreadLocal`.

In a WebFlux setup, `SecurityWebFilterChain` authenticates the request and populates the security context into the reactive context. Services can read the context via `ReactiveSecurityContextHolder`:

```java
Mono<OrderDto> findForCurrentUser(String orderId) {
    return ReactiveSecurityContextHolder.getContext()
        .map(SecurityContext::getAuthentication)
        .flatMap(authentication ->
            orderRepository.findVisibleTo(
                orderId,
                authentication.getName()
            )
        );
}
```

`getContext()` returns `Mono<SecurityContext>`. If the request lacks a security context, the Publisher may complete empty. In real applications, route security should require authentication before the handler is invoked; do not treat the absence of context as a default user.

### Authentication Differs from Authorization

- **Authentication** answers who the caller is.
- **Authorization** answers whether the caller is permitted to perform this action on the specific resource.

Having a security context does not mean the user may read every order. Enforce permissions at the route, method, or data-access layer. For example, reactive method security can protect a service:

```java
@PreAuthorize("hasAuthority('order:read')")
public Mono<OrderDto> findOrder(String orderId) {
    return ReactiveSecurityContextHolder.getContext()
        .map(SecurityContext::getAuthentication)
        .flatMap(authentication ->
            orderRepository.findVisibleTo(orderId, authentication.getName())
        );
}
```

The application must enable reactive method security in its configuration, such as `@EnableReactiveMethodSecurity`. Permission expressions must match the application's authority model. Resource-ownership checks still need enforcement; a broad authority does not automatically grant access to every record.

### Do Not Use ThreadLocal to Hold the Principal

The following code is unsafe in a reactive pipeline:

```java
// Avoid: ThreadLocal is not tied to the subscription.
String username = SecurityContextHolder.getContext()
    .getAuthentication()
    .getName();
```

`SecurityContextHolder` defaults to ThreadLocal in the servlet model. Called directly in WebFlux, the current thread may lack the request's context or hold data from another task. Use `ReactiveSecurityContextHolder` in reactive code.

Do not manually write a principal taken from an arbitrary header into Reactor Context. The security context must be established by Spring Security's trusted authentication mechanism. Context merely transports verified identity; it does not replace authentication or authorization checks.

## 8. Security Context Across `publishOn` and `flatMap`

Reactor Context belongs to the subscription and is not bound to a specific thread. Once Spring Security establishes the context, reactive operators can read it after switching schedulers:

```java
Mono<String> auditMessage = ReactiveSecurityContextHolder.getContext()
    .map(SecurityContext::getAuthentication)
    .map(authentication -> authentication.getName())
    .publishOn(Schedulers.parallel())
    .map(username -> "request by " + username);
```

`publishOn` shifts where downstream signals run. It does not erase the subscription's Reactor Context. Similarly, inner Publishers created inside `flatMap` can read the current subscription's context:

```java
Mono<OrderDto> loadOrder(String orderId) {
    return Mono.deferContextual(context -> {
        String requestId = context.get("requestId");
        return orderRepository.findById(orderId)
            .doOnNext(order -> log.info(
                "requestId={} orderId={}", requestId, order.id()
            ));
    });
}

Mono<OrderDto> request = loadOrder(orderId)
    .contextWrite(context -> context.put("requestId", requestId));
```

In a Spring Security application, you do not need to write the principal into Context manually via `contextWrite` if the security filter chain already sets it. Context can additionally carry request IDs or tenant metadata. Avoid overwriting internal keys used by the framework.

### Context Is Not Payload

Security context fits providing principal and authentication metadata to steps that need them. Business data such as `Order`, `Customer`, or computed results should still flow through `onNext`. Do not store large payloads or shared mutable state in Reactor Context.

## 9. Keep Security Errors Separate from Data Fallbacks

An authentication or authorization error must not be treated like a temporary network error. For instance, if a service throws `AccessDeniedException`, do not fall back to a cache and return data as if the request succeeded.

```java
Mono<OrderDto> loadOrder(String orderId) {
    return orderClient.fetch(orderId)
        .onErrorResume(TemporaryDependencyException.class,
            error -> orderCache.find(orderId));
}
```

Only identified dependency errors trigger the cache. Security errors continue propagating to the application's security-handling mechanism. Spring Security has dedicated handlers for authentication entry points and access denied; configure them in `SecurityWebFilterChain` to return appropriate statuses.

Principles to maintain:

- Never retry authentication or authorization failures.
- Never use fallbacks to bypass permission checks.
- Never return cached data unless the same tenant/ownership policy as the primary source is enforced.
- Never log tokens, cookies, passwords, or sensitive principal details.
- Never disclose a resource's existence if security policy requires hiding it; some APIs return `404` instead of `403` per contract.

## 10. Testing Timeouts and Error Mapping

`StepVerifier` lets you test timeouts at the Publisher layer without waiting in real time:

```java
StepVerifier.withVirtualTime(() ->
        Mono.<OrderDto>never()
            .timeout(Duration.ofSeconds(2))
            .onErrorMap(TimeoutException.class,
                error -> new RequestDeadlineExceededException("order-7", error))
    )
    .thenAwait(Duration.ofSeconds(2))
    .expectError(RequestDeadlineExceededException.class)
    .verify();
```

The pipeline is constructed inside `withVirtualTime`'s supplier so Reactor applies the virtual scheduler. The test verifies that the timeout is converted into the application exception.

For `Flux`, test idle timeout semantics:

```java
StepVerifier.withVirtualTime(() ->
        Flux.concat(
            Mono.delay(Duration.ofSeconds(1)).thenReturn("first"),
            Mono.delay(Duration.ofSeconds(5)).thenReturn("second")
        ).timeout(Duration.ofSeconds(2))
    )
    .thenAwait(Duration.ofSeconds(1))
    .expectNext("first")
    .thenAwait(Duration.ofSeconds(2))
    .expectError(TimeoutException.class)
    .verify();
```

After the first element, the next signal fails to arrive within two seconds, so the stream times out. This test does not measure the total deadline of the entire Flux; it tests the silent gap between signals.

## 11. Testing HTTP Responses with WebTestClient

`WebTestClient` tests WebFlux handlers over the HTTP protocol without starting a real server in every case.

```java
webTestClient.get()
    .uri("/api/orders/missing")
    .exchange()
    .expectStatus().isNotFound()
    .expectBody()
    .jsonPath("$.code").isEqualTo("ORDER_NOT_FOUND");
```

The test verifies that the business exception maps to `404` and the response carries a stable error code.

For timeouts, mock the service to return `Mono.never()` or a Publisher slower than the deadline:

```java
webTestClient.get()
    .uri("/api/orders/slow")
    .exchange()
    .expectStatus().isEqualTo(HttpStatus.GATEWAY_TIMEOUT)
    .expectBody()
    .jsonPath("$.code").isEqualTo("UPSTREAM_TIMEOUT");
```

To test security, Spring Security Test provides request post-processors for WebFlux. Example for a route requiring an authority:

```java
webTestClient.mutateWith(mockUser().authorities(
        new SimpleGrantedAuthority("order:read")
    ))
    .get()
    .uri("/api/orders/order-7")
    .exchange()
    .expectStatus().isOk();
```

Add cases with no authentication and with authentication lacking the required authority. Expected results are typically `401` for unauthenticated requests and `403` for authenticated requests with insufficient permissions, unless the API hides resources with `404` by policy.

### Testing a Service That Reads Security Context

When testing a service in isolation, authentication can be supplied via Reactor Context:

```java
Authentication authentication =
    new UsernamePasswordAuthenticationToken("alice", "n/a", authorities);

StepVerifier.create(
        service.findForCurrentUser("order-7")
            .contextWrite(
                ReactiveSecurityContextHolder.withAuthentication(authentication)
            )
    )
    .expectNextMatches(order -> order.owner().equals("alice"))
    .verifyComplete();
```

In integration tests, prefer Spring Security's request post-processors to verify the full filter chain. Direct service tests with `withAuthentication` fit when you only need to confirm the service reads the principal properly from Reactor Context.

## 12. Common Pitfalls

| Wrong Practice | Consequence | Remedy |
|---|---|---|
| Converting all exceptions to `500` | Clients cannot distinguish bad input, not found, and dependency timeouts. | Classify exceptions and map statuses per API contract. |
| Using `onErrorResume` to handle empty | Empty does not emit `onError`, so the fallback never runs. | Use `switchIfEmpty` or `defaultIfEmpty`. |
| Placing `timeout` in the controller and assuming all I/O has a deadline | Upstream connect or response body reads may have separate timeouts. | Configure HTTP client timeouts and Publisher deadlines per layer. |
| Treating `Flux.timeout` as total stream duration | A stream emitting steadily can run longer than the duration. | Understand it as waiting for the next signal; enforce an overall deadline separately. |
| Retrying `401` or `403` | Repeats requests that cannot succeed and adds unnecessary load. | Retry only transient errors, never security errors. |
| Using `ThreadLocal` to read principal in WebFlux | Context can be lost on thread switches or read the wrong data. | Use `ReactiveSecurityContextHolder`. |
| Assuming having a security context grants resource access | Authentication does not replace resource-level authorization. | Check authority, tenant, and ownership at the right layers. |
| Writing tokens or sensitive principals into logs | Leaks credentials or personal data. | Log only correlation IDs and minimal approved metadata. |
| Ignoring cancellation on client disconnect | Work and resources may remain held. | Propagate cancellation, use `usingWhen`, and measure cancellations. |
| Cache fallback skips permission checks of the primary source | Can return cross-tenant or unauthorized data. | Protect cached sources with the same security policy. |

## 13. Pre-Production Checklist for WebFlux Requests

- Do business errors, infrastructure errors, and security errors have distinct types?
- Do `404`, `409`, `401`, `403`, `503`, `504`, and `500` map consistently with the API contract?
- Do error responses have a stable structure without exposing stack traces or secrets?
- Are connect, response, and Publisher deadline timeouts layered properly?
- For `Flux`, is idle timeout distinguished from total deadline?
- Do retries apply only to transient errors and operations safe to repeat?
- Does client disconnect propagate cancellation to the source and clean up resources?
- Is security context retrieved via reactive APIs and preserved across scheduler boundaries?
- Are authentication and authorization checked separately, including tenant/ownership?
- Do cache fallbacks enforce the same authorization policies as the primary source?
- Do tests cover status codes, timeouts, missing permissions, principals, and cancellation?

A safe WebFlux request upholds three contracts: errors translate into meaningful responses, wait times are bounded by per-layer budgets, and the security context travels with the subscription rather than depending on threads. When exception mapping, timeouts, cancellation, and `ReactiveSecurityContextHolder` are combined in their proper places, `Mono`/`Flux` pipelines can handle requests asynchronously while preserving observability, data protection, and resource release.
