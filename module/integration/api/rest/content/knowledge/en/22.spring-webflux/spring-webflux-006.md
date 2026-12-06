# Error Handling and Problem Details in the Reactive Stack

## 1. Problem: HTTP Errors Do Not Disappear When Switching to WebFlux

In **Spring WebFlux**, controllers and services return **Mono<T>** or **Flux<T>**. Errors arise while reading the body, checking permissions, querying the DB or downstream services, or streaming data; the API must preserve proper **HTTP semantics** and the **reactive lifecycle**.

Example client reading an order:

~~~http
GET /api/orders/ord-42 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
~~~

If the order does not exist or is hidden by policy, the API can return:

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/order-not-found",
  "title": "Order not found",
  "status": 404,
  "detail": "No accessible order found",
  "instance": "/api/orders/ord-42",
  "code": "ORDER_NOT_FOUND"
}
~~~

Within the **INTEGRATION_API_REST** module, this lesson combines resources/HTTP, OpenAPI, authorization, and idempotency with WebFlux/Reactor. Verify exact behavior on your specific Spring version.

**Objectives:** distinguish empty and error signals, map errors by layer, use RFC 9457 safely, handle retries/timeouts, and test with `WebTestClient`.

> **Principle:** Reactive programming changes how **errors flow through the pipeline**, not the meaning of 400, 401, 403, 404, 409, 412, 429, or 5xx. An error must be translated into an HTTP response **before the response is committed** if you want to send a complete Problem Details JSON payload.

## 2. Reactor Mindset: Value, Empty, and Error Are Three Distinct Cases

A `Mono` emits at most one item and completes, completes empty, or terminates with an error signal. A `Flux` can emit multiple items before completing or erroring. Under Reactive Streams, **error is a terminal signal**.

~~~text
Mono.just(order)        -> onNext(order), onComplete
Mono.empty()            -> onComplete (no value)
Mono.error(exception)   -> onError(exception)

Flux: onNext(A), onNext(B), onError(failure)
      (no onComplete after onError)
~~~

| Mechanism | When to Use? | Common Mistake |
|---|---|---|
| **switchIfEmpty** | No value/resource in a `Mono` | Treating every `Mono.empty` as a server error |
| **onErrorMap** | Convert a technical error into a defined domain error | Collapsing all `Throwable`s into the same 400 error |
| **onErrorResume** | Intentional recovery with another publisher | Swallowing DB errors and returning empty data as success |
| **doOnError** | Observation/logging/metrics without changing the signal | Assuming logging handles the error |
| **retryWhen** | Re-subscribing under safe retry conditions | Retrying a payment POST and duplicating side effects |

### 2.1. Resource Absence Differs from a Database Failure

~~~java
Mono<OrderView> findOrder(String id, String tenantId) {
    return repository.findVisibleByIdAndTenant(id, tenantId)
        .map(mapper::toView)
        .switchIfEmpty(Mono.error(new OrderNotFoundException()));
}
~~~

The repository contract here: **Mono.empty()** means no order *accessible to the caller* exists, whereas connection/database failures go to **onError**. The pipeline above preserves infrastructure errors so a shared handler maps them to 5xx instead of a misleading 404.

**Do not do this:**

~~~java
return repository.findVisibleByIdAndTenant(id, tenantId)
    .onErrorResume(error -> Mono.empty()); // Masks an outage as 404
~~~

On database errors, an empty fallback can mislead clients into thinking "the order was deleted". For financial or order data, fallbacks must follow a consistent policy and reliable data sources—not be used to hide stack traces.

### 2.2. Errors Raised Upon Subscription

Most reactive work executes **when subscribed**. A `try/catch` around a statement returning a `Mono` does not catch error signals emitted later by a DB or `WebClient`. Use operators or let WebFlux handle them. If synchronous setup code can throw while building a publisher, use:

~~~java
return Mono.defer(() -> buildOperation(id))
    .onErrorMap(KnownInfrastructureException.class,
        ex -> new DownstreamUnavailableException(ex));
~~~

Never call **manual subscribe()** and return 200 before work finishes. Background processing belongs behind **202 + an operation resource** with durable intent.

## 3. Classifying Errors by HTTP Semantics and Access Control

| Identified Situation | Typical Status | Notes |
|---|---|---|
| Malformed JSON or DTO binding failure | **400 Bad Request** | Never 500 |
| DTO fails input validation constraints | **400** by common default; or **422** if chosen by contract | Keep advice, OpenAPI, and tests aligned |
| Missing or invalid token | **401 Unauthorized** | Include appropriate `WWW-Authenticate` challenge |
| Authenticated but lacking permission | **403 Forbidden** | May choose 404 to hide resource existence per policy |
| ID does not exist / not permitted to view | **404 Not Found** | Never infer 404 from a DB error |
| Conflicting business state | **409 Conflict** | E.g., order already cancelled, idempotency key misused |
| `If-Match` mismatch on update | **412 Precondition Failed** | Prevent overwriting newer data |
| Request rate exceeded | **429 Too Many Requests** | `Retry-After` if a retry policy applies |
| Dependency temporarily unavailable | **503 Service Unavailable** | May include `Retry-After` |
| Gateway timed out waiting on upstream | **504 Gateway Timeout** | Does not mean upstream rolled back |
| Internal bug or unclassified failure | **500 Internal Server Error** | Never return stack traces to clients |

**A timeout is a network observation, not proof of business failure**. For `POST`s with side effects, retries are only safe with proper idempotency/operation-status contracts. Neither Spring nor `WebClient` knows whether a payment provider already charged the card before timing out.

### 3.1. Errors Should Be Caught at the Right Layer

**Codecs/binding** handle JSON/media/size; **Spring Security** handles 401/403; **DTOs** validate structure; **service/domain** checks tenant/state; **repositories/WebClient** report dependency failures; **response writers** handle serialization/disconnects. Never map every exception to 400 or leak internal messages in responses.

## 4. RFC 9457 Problem Details in WebFlux

**Problem Details** defines a structured error representation using **application/problem+json**:

**type** is a URI identifying the problem type (defaults to `about:blank` when omitted); **title** is a summary; **status** is the HTTP status code; **detail** describes this occurrence; **instance** is a URI referencing the specific occurrence. **code, invalidParams, and correlationId** are application extensions, not mandatory standard members.

Modern Spring Framework provides **org.springframework.http.ProblemDetail**. Extensions added via `setProperty` can be serialized as top-level JSON members.

Never expose exception messages containing SQL, tokens, PII, or stack traces; give clients a stable **code** rather than having them parse `detail` strings.

### 4.1. A Validation Response with Field Errors

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/invalid-request",
  "title": "Invalid request",
  "status": 400,
  "detail": "Request data is invalid",
  "code": "VALIDATION_FAILED",
  "invalidParams": [
    {"name":"items[0].quantity","reason":"must be greater than 0"}
  ]
}
~~~

**invalidParams** is a custom extension that must be documented. Cap the number of errors and reason lengths; you may localize `title`/`detail`, while keeping `code` and field paths stable.

## 5. Annotated Controllers: Errors from Mono Flow into @RestControllerAdvice

### 5.1. DTOs and Reactive Service

Assume `OrdersService` uses a **non-blocking repository/driver** such as R2DBC and already enforces tenant checks, order state, and idempotency. Do not call blocking JPA/JDBC directly on the WebFlux event loop.

~~~java
import jakarta.validation.Valid;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;
import java.util.List;
import reactor.core.publisher.Mono;

record ItemInput(
        @NotBlank String sku,
        @Min(1) int quantity) {}

record CreateOrderRequest(
        @NotBlank String customerId,
        @NotEmpty List<@Valid ItemInput> items) {}

record OrderView(String id, String status, long totalAmount) {}

interface OrdersService {
    // Mono.empty() when no order visible to the caller exists;
    // infrastructure failures must propagate via onError.
    Mono<OrderView> findVisible(
            String orderId, String tenantId, String subject);

    // Must ensure the same idempotency key/payload never creates two orders.
    Mono<OrderView> create(
            CreateOrderRequest input, String key,
            String tenantId, String subject);
}

class OrderNotFoundException extends RuntimeException {}
class OrderConflictException extends RuntimeException {}
~~~

### 5.2. GET and POST per Contract

~~~java
import jakarta.validation.Valid;
import java.net.URI;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;
import reactor.core.publisher.Mono;

@RestController
@RequestMapping("/api/orders")
class OrdersController {
    private final OrdersService orders;

    OrdersController(OrdersService orders) {
        this.orders = orders;
    }

    @GetMapping("/{id}")
    Mono<ResponseEntity<OrderView>> get(
            @PathVariable String id,
            @AuthenticationPrincipal Jwt jwt) {

        String tenant = requireTenant(jwt);
        return orders.findVisible(id, tenant, jwt.getSubject())
            .switchIfEmpty(Mono.error(new OrderNotFoundException()))
            .map(view -> ResponseEntity.ok()
                .cacheControl(CacheControl.noStore())
                .body(view));
    }

    @PostMapping(consumes = "application/json")
    Mono<ResponseEntity<OrderView>> create(
            @Valid @RequestBody Mono<CreateOrderRequest> body,
            @RequestHeader("Idempotency-Key") String key,
            @AuthenticationPrincipal Jwt jwt) {

        String tenant = requireTenant(jwt);
        return body.flatMap(dto ->
                orders.create(dto, key, tenant, jwt.getSubject()))
            .map(view -> ResponseEntity
                .created(URI.create("/api/orders/" + view.id()))
                .cacheControl(CacheControl.noStore())
                .body(view));
    }

    private String requireTenant(Jwt jwt) {
        if (jwt == null) {
            throw new org.springframework.web.server.ResponseStatusException(
                org.springframework.http.HttpStatus.UNAUTHORIZED);
        }
        String tenant = jwt.getClaimAsString("tenant_id");
        if (tenant == null || tenant.isBlank()) {
            throw new org.springframework.web.server.ResponseStatusException(
                org.springframework.http.HttpStatus.FORBIDDEN);
        }
        return tenant;
    }
}
~~~

This is a **fragment** needing JWT/security, repository, error mapping, and tests. With **@Valid @RequestBody Mono<CreateOrderRequest>**, validation may emit an error after the body is decoded inside the publisher. Test actual WebFlux behavior; direct DTO parameters are also supported, though execution timing can differ.

Never call **block()/get()** or blocking JDBC on the event loop. For legacy drivers, use bounded thread scheduling and evaluate Spring MVC as an alternative.

### 5.3. Advice for Domain Errors

~~~java
import java.net.URI;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
class OrderProblemAdvice {

    @ExceptionHandler(OrderNotFoundException.class)
    ResponseEntity<ProblemDetail> missing() {
        ProblemDetail p = ProblemDetail.forStatus(HttpStatus.NOT_FOUND);
        p.setType(URI.create(
            "https://api.example.test/problems/order-not-found"));
        p.setTitle("Order not found");
        p.setProperty("code", "ORDER_NOT_FOUND");
        return ResponseEntity.status(HttpStatus.NOT_FOUND)
            .contentType(MediaType.APPLICATION_PROBLEM_JSON)
            .cacheControl(CacheControl.noStore())
            .body(p);
    }
}
~~~

Map **OrderConflictException -> 409** similarly with its own type/code. WebFlux locates matching `@ExceptionHandler`s for error signals from annotated controllers before commit. **Never catch all Throwable** in advice and return 400; keep infrastructure errors at 5xx and log safely.

### 5.4. Advice for Bean Validation

When an input object is rejected by `@Valid`, WebFlux typically raises **WebExchangeBindException**. You can add to the advice:

~~~java
import java.net.URI;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.support.WebExchangeBindException;

@ExceptionHandler(WebExchangeBindException.class)
ResponseEntity<ProblemDetail> invalid(WebExchangeBindException ex) {
    List<Map<String, String>> invalidParams =
        ex.getFieldErrors().stream()
            .limit(20)
            .map(error -> Map.of(
                "name", error.getField(),
                "reason", Objects.toString(
                    error.getDefaultMessage(), "Invalid value")))
            .toList();

    ProblemDetail p = ProblemDetail.forStatus(
        HttpStatus.BAD_REQUEST);
    p.setType(URI.create(
        "https://api.example.test/problems/invalid-request"));
    p.setTitle("Invalid request");
    p.setProperty("code", "VALIDATION_FAILED");
    p.setProperty("invalidParams", invalidParams);
    return ResponseEntity.badRequest()
        .contentType(MediaType.APPLICATION_PROBLEM_JSON)
        .body(p);
}
~~~

This is a **method fragment to place inside @RestControllerAdvice**, not a top-level Java method. You should also handle object/global errors and cap response size. **JSON parsing/binding errors** such as invalid enums or mismatched types may go through **ServerWebInputException** and a different handler—do not assume every input error is a `WebExchangeBindException`.

In Spring Framework versions supporting **method validation**, constraints placed directly on parameters or return values may raise **HandlerMethodValidationException**. Distinguish **client parameter** violations from **server return value** violations; never turn a server bug into a 400. Advice/handler signatures and APIs for retrieving validation results can vary across framework releases, so test on your project's actual version.

## 6. Annotated Controllers, Functional Endpoints, and Global Handlers

WebFlux has two common server styles:

- **Annotated controllers**: `@RestController`, `@GetMapping`, `@RestControllerAdvice`; suits traditional controller/DTO applications.
- **Functional endpoints**: `RouterFunction`/`HandlerFunction` with **ServerRequest -> Mono<ServerResponse>**; errors are handled in the pipeline, router filters, or a WebFlux-level error handler.

### 6.1. Functional Endpoint Returning Problem Details

~~~java
// Fragment in @Configuration, using static imports route() and GET():
@Bean
RouterFunction<ServerResponse> routes(OrdersHandler handler) {
    return route(GET("/api/orders/{id}"), handler::get);
}

// Fragment in OrdersHandler, with OrdersService and caller context available:
Mono<ServerResponse> get(ServerRequest req) {
    return caller.authorized(req)
        .flatMap(c -> orders.findVisible(
            req.pathVariable("id"), c.tenant(), c.subject()))
        .flatMap(view -> ServerResponse.ok().bodyValue(view))
        .switchIfEmpty(Mono.defer(() ->
            ServerResponse.status(404)
                .contentType(MediaType.APPLICATION_PROBLEM_JSON)
                .bodyValue(notFoundProblem())));
}
~~~

These are **fragments**: they require `OrdersHandler`, `caller.authorized`, `notFoundProblem` returning a `ProblemDetail`, and appropriate imports. **Never register the same path alongside an annotated controller** because routes will collide. `caller.authorized` must use a trusted security context and emit 401/403 properly; if it returned `Mono.empty` on an invalid token, `switchIfEmpty` would mistakenly return 404.

Across multiple routes, reuse a helper that builds Problem Details. **@RestControllerAdvice does not cover all functional handlers, WebFilters, or codec failures**.

### 6.2. Global WebFlux Error Handling

WebFlux provides **WebExceptionHandler / ErrorWebExceptionHandler**, and Spring Boot supplies default error handling. When customizing a global handler, account for already-committed responses, content negotiation, message writers, and filter ordering; test binding, security, domain, and streaming errors.

| Layer | Appropriate Scope |
|---|---|
| **onErrorResume in service/handler** | Intentional recovery or translating specific errors |
| **@RestControllerAdvice** | Domain/binding errors from annotated controllers |
| **Functional handler/filter** | Errors raised by functional routes and their pipelines |
| **Spring Security WebFilter/entry point** | 401/403 on authentication/authorization failures |
| **Global WebFlux error handler** | Errors outside defined handlers; 5xx fallback |

Avoid global handlers competing on precedence; use a **shared error taxonomy/JSON schema** across layers.

## 7. Spring Security in the Reactive Stack: Do Not Lose 401/403

WebFlux uses **SecurityWebFilterChain** and **ServerHttpSecurity**, not Spring MVC's Servlet `SecurityFilterChain`/`HttpSecurity`:

~~~java
// @Bean fragment, using ServerHttpSecurity and SecurityWebFilterChain.
SecurityWebFilterChain security(ServerHttpSecurity http) {
    return http
        // Only appropriate for stateless bearer APIs, not cookie login.
        .csrf(csrf -> csrf.disable())
        .authorizeExchange(ex -> ex
            .pathMatchers("/actuator/health").permitAll()
            .pathMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .pathMatchers(HttpMethod.POST, "/api/orders")
                .hasAuthority("SCOPE_orders.write")
            .anyExchange().denyAll())
        .oauth2ResourceServer(oauth2 -> oauth2.jwt(jwt -> {}))
        .build();
}
~~~

Configure **ReactiveJwtDecoder** to validate issuer, signature, expiration, and audience; map scopes per contract. **ServerAuthenticationEntryPoint** handles 401 and **ServerAccessDeniedHandler** handles 403; controller advice does not replace these handlers.

When customizing both security handlers to return Problem Details, preserve a valid **WWW-Authenticate** bearer challenge and the proper 401/403 status. Exceptions thrown inside the `WebFilter` chain may bypass `@RestControllerAdvice`. Auth failures must be tested at the HTTP layer, not solely via service unit tests.

**Resource-level authorization:** Passing `SCOPE_orders.read` is not enough to read every order. Services/repositories must scope queries by tenant/owner from the **verified** principal. If policy deliberately returns 404 for out-of-scope resources, enforce consistent hiding without leaking existence via error details, timing, or shared caches.

## 8. WebClient: Distinguish Downstream HTTP Errors, Network Errors, and Timeouts

A reactive service often calls other APIs via **WebClient**. By default, `WebClient.retrieve()` converts HTTP 4xx/5xx responses into `WebClientResponseException` when extracting the body; connection, TLS, or timeout failures produce other exceptions. Never treat every downstream failure as "your API's resource does not exist".

~~~java
// Fragment using imported WebClient, HttpStatusCode, and Mono.
record InventoryView(String sku, boolean available) {}
class InventoryUnavailableException extends RuntimeException {
    InventoryUnavailableException(String message) { super(message); }
}

Mono<InventoryView> findInventory(WebClient client, String sku) {
    return client.get()
        .uri("/internal/inventory/{sku}", sku)
        .retrieve()
        .onStatus(HttpStatusCode::is5xxServerError, response ->
            response.releaseBody().then(Mono.error(
                new InventoryUnavailableException(
                    "Inventory service unavailable"))))
        .bodyToMono(InventoryView.class);
}
~~~

This fragment maps only **5xx from the inventory service**. Define explicit policies for 4xx, network timeouts, and decoding failures; configure `baseUrl`, service authentication, timeouts, pools, response size limits, and tracing. **Never expose tokens, PII, or internal upstream details**.

### 8.1. Timeouts and Conditional Retries

~~~java
// Fragment using Duration, Retry, and findInventory(client, sku).
Mono<InventoryView> safeRead =
    findInventory(client, "BOOK-01")
        .timeout(Duration.ofSeconds(2))
        .retryWhen(Retry.backoff(2, Duration.ofMillis(200))
            .filter(error -> error instanceof InventoryUnavailableException))
        .onErrorMap(InventoryUnavailableException.class,
            error -> new ServiceUnavailableException(error));
~~~

This is an **illustrative fragment**, retrying only classified errors. `ServiceUnavailableException` is an application exception that maps to 503. Reactor `timeout` can emit its own `TimeoutException`; the snippet above **does not retry TimeoutException**, nor should all timeouts be retried by default. Account for SLAs, overall deadlines, and the **retry budget across the call chain**, preventing every hop from retrying and causing a request storm.

For a **payment or order-creation POST**, a timeout can occur **after downstream has already committed**: never retry automatically with a new idempotency key. You need durable keys, operation status lookups, and reconciliation; reactive calls do not grant exactly-once guarantees.

### 8.2. Translate Only Errors You Truly Understand

A downstream 404 does not necessarily mean your order API should return 404: a missing SKU might be bad input or stale catalog sync. Translate errors at the integration boundary into **domain semantics**, without exposing upstream hostnames, `Authorization` headers, or stack traces.

## 9. Committed Responses, Streaming, and Post-Send Errors

Before response headers/body are flushed, WebFlux can convert an error into Problem Details. For a long-lived `Flux` stream, however, the server may have already sent part of the response:

~~~text
GET /api/events
HTTP/1.1 200 OK
Content-Type: text/event-stream

event: order-update
data: {"id":"ord-42","status":"CONFIRMED"}

... upstream emits onError after data has been sent ...
~~~

**You cannot change an already-sent 200 status into 500 and replace the body with application/problem+json.** Once a response is committed, errors typically terminate the stream/connection or emit an error notification **within the stream protocol** if defined upfront.

With **Server-Sent Events**, you can define an error event carrying a machine-readable code and a reconnect policy, but **do not send stack traces or treat it as a new HTTP Problem Details response**. Clients must understand what error events and connection drops mean; avoid blind infinite retries on streams that failed due to revoked permissions or completed operations.

For large downloads, a mid-stream error can yield a truncated file despite the initial 200 status; provide size/checksum metadata and advertise HTTP Range only when storage and proxies genuinely support it.

### 9.1. Do Not Fix Reactive Errors with block()

Avoid **block() on the event loop**, **manual subscribe()**, swallowing all errors via `onErrorResume(...Mono.empty())`, uncontrolled `onErrorContinue`, and unbounded retries on `POST`s with side effects. `doOnError` only observes—it does not recover. Every retry policy must specify **which errors are safe, the time/attempt budget, and how failures are monitored**.

## 10. WebTestClient and StepVerifier: Test Both HTTP and Error Signals

**WebTestClient** sends requests through WebFlux and verifies statuses, headers, and bodies. For reactive service unit tests, use **StepVerifier** to assert whether a publisher completes, is empty, or errors.

### 10.1. HTTP Contract Tests

Fragment in a test configured with `WebTestClient`, mocked `OrdersService`, and Spring Security Test:

~~~java
client.mutateWith(mockJwt()
        .authorities(new SimpleGrantedAuthority("SCOPE_orders.read")))
    .get().uri("/api/orders/ord-missing")
    .exchange()
    .expectStatus().isNotFound()
    .expectHeader().contentTypeCompatibleWith(
        MediaType.APPLICATION_PROBLEM_JSON)
    .expectBody()
    .jsonPath("$.status").isEqualTo(404)
    .jsonPath("$.code").isEqualTo("ORDER_NOT_FOUND");
~~~

`mockJwt()`, `SimpleGrantedAuthority`, `MediaType`, and `client` require proper imports and fixtures. **mockJwt()** injects a simulated authentication to test filters/authorities; it **does not prove that tokens with invalid signatures, wrong issuer/audience, or expired timestamps are rejected by the real decoder**. Add integration tests for `ReactiveJwtDecoder` and tenant extraction from verified claims.

### 10.2. Testing Reactive Services with StepVerifier

~~~java
StepVerifier.create(orderService.findVisible(
        "ord-missing", "tenant-A", "user-17"))
    .expectError(OrderNotFoundException.class)
    .verify();
~~~

If the service contract returns `Mono.empty()` when not found, `StepVerifier` must use **verifyComplete()** and the empty-to-404 mapping is tested at the controller; do not alter service semantics just to simplify a test. For timeouts/backoff, use **virtual time** where appropriate, avoiding long `Thread.sleep` calls or flaky tests.

### 10.3. Error Matrix to Automate

| Test | Expectation |
|---|---|
| Malformed JSON or `quantity = 0` | 400, error response matches schema |
| Missing/corrupted bearer token | 401 with appropriate challenge |
| Insufficient scope or cross-tenant resource | 403/404 per policy; no data leak |
| `Mono.empty()` from visible-order query | 404; never `200 null` |
| DB down or unclassified exception | 5xx with safe detail, logged/traced |
| Business state conflict, `If-Match` mismatch | 409, 412 per contract |
| Downstream 503/timeout | Bounded mapping/retry, no fake 404 |
| Client disconnects mid-SSE | Stream ends/cleans up resources, does not try writing Problem JSON |
| POST timeout after commit | Retry with same key creates no duplicate order |

In multi-layered tests, verify errors **before and after response commit**; do not assert bodies only on happy paths. Test `WebFilter`/Security separately since `@RestControllerAdvice` may not intercept those errors.

## 11. OpenAPI and Operational Observability

Document error responses explicitly in OpenAPI rather than relying solely on `@ExceptionHandler` in code:

~~~yaml
paths:
  /api/orders/{id}:
    get:
      responses:
        '200':
          description: Order representation
        '400':
          description: Invalid request
        '401':
          description: Authentication required
        '403':
          description: Forbidden
        '404':
          description: Order absent or hidden
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/ApiProblem'
components:
  schemas:
    ApiProblem:
      type: object
      properties:
        type: {type: string, format: uri-reference}
        title: {type: string}
        status: {type: integer}
        code: {type: string}
~~~

This is a **fragment**, not a complete OpenAPI document; add `securitySchemes`, the `id` path parameter, the 200 schema, and other error responses. **A valid OAS document does not enforce handlers at runtime**, and OAS generators can miss errors originating from `WebFilter`s, gateways, or reactive dependencies.

Operational observability should track **4xx/5xx rates by route/code**, downstream timeouts, retry counts, p95/p99 latency, memory/buffer limits, and dropped streams. Attach correlation/trace IDs safely without putting raw tokens, customer IDs, or order IDs into high-cardinality metric labels; restrict access to internal logs. Public error responses must never expose database or upstream hostnames.

## 12. Exercises and Suggested Solutions

**Exercise 1 — Empty or error?** A repository returns `Mono.empty()` when an order does not exist; a design adds `onErrorResume(e -> Mono.empty())` for all database errors. **Answer:** Wrong because outages are masked as 404; use `switchIfEmpty` for missing resources and preserve DB errors to return 5xx.

**Exercise 2 — Choosing the handling layer.** An invalid-signature JWT, an `OrderNotFoundException` from a controller, and an error inside a functional route. **Answer:** Tokens are handled by `SecurityWebFilterChain`/entry point; annotated-controller domain exceptions by advice; functional route errors by handler/filter/global error handlers.

**Exercise 3 — 200 already sent.** A `Flux` emitted 10 SSE events and then hits a downstream timeout. Can the response be changed to HTTP 503 `application/problem+json`? **Answer:** No, status/headers are already committed; close the stream or emit a defined protocol error event and support controlled reconnection.

**Exercise 4 — Retrying POST.** A payment provider processed a charge, then `WebClient` timed out; a developer adds `retryWhen` for all exceptions. **Answer:** Risk of double charging. Keep the idempotency key, query the operation/provider status, and retry only when the contract proves it is safe.

**Exercise 5 — Security.** `GET /orders/42` has `orders.read` scope yet returns another tenant's order. **Answer:** Enforce resource-level authorization in the service/query and add negative integration tests; a scope does not authorize access to all resources.

## 13. Checklist and Conclusion

- [ ] Are `Mono.empty()`, `onError`, and recovered errors clearly distinguished?
- [ ] Are infrastructure exceptions never swallowed into fake 404/200/204 responses?
- [ ] Does every HTTP code accurately reflect validation, auth, domain, or dependency failures?
- [ ] Does `ProblemDetail` carry safe `type`/`title`/`status`/`code` without leaking PII/stack traces?
- [ ] Are `@RestControllerAdvice`, functional/global handlers, and security filters clearly scoped?
- [ ] Are request validation, 401/403, and tenant authorization tested?
- [ ] Does `WebClient` have timeouts, bounded retries, and no un-idempotent side-effect repetition?
- [ ] Are post-commit streaming error behavior and cleanup defined for SSE/file downloads?
- [ ] Do `WebTestClient`, `StepVerifier`, OpenAPI, and observability cover error paths?

**Conclusion:** In Spring WebFlux, errors are signals on `Mono`/`Flux` and can only be turned into full HTTP error responses before the response is committed. Classify errors at the right layer, return **RFC 9457 Problem Details**, preserve security and retry semantics, and verify everything with **WebTestClient/StepVerifier**. Being reactive never exempts an API from HTTP contracts, transactions, or data access control.
