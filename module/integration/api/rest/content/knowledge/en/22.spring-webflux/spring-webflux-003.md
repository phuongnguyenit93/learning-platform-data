# Annotated Controllers and Functional Endpoints in Spring WebFlux

## 1. Two Ways to Declare the Same REST API

In Spring WebFlux, the same **GET /api/orders/{id}** endpoint can be written with **@RestController + @GetMapping** or **RouterFunction + HandlerFunction**. Both handle HTTP and can call the same reactive service. The differences lie in **routing, parameter binding, validation, error organization, and extension points**.

Switching to functional endpoints **does not automatically improve performance** or fix blocking JDBC, authorization flaws, or duplicate creation on retries.

This lesson belongs to the **Spring WebFlux** chapter, module **INTEGRATION_API_REST**, connecting resources/URIs, HTTP methods/statuses, data contracts, pagination, caching, idempotency, OpenAPI, security, and Java/Spring.

**Objective:** implement an Orders API in both styles; understand Reactor and the HTTP lifecycle; return proper 200/201/400/401/403/404/422 statuses; handle validation, security, and cancellation; and test with WebTestClient.

## 2. Request Lifecycle and the Reactive Model

A Spring Boot 3 application with WebFlux on **Reactor Netty** typically follows:

~~~mermaid
flowchart TD
    A["HTTP client"] --> B["Reactor Netty / HTTP server"]
    B --> C["WebFilter chain / Spring Security"]
    C --> D["DispatcherHandler"]
    D --> E{"Select HandlerMapping"}
    E --> F["@RequestMapping annotated controller"]
    E --> G["RouterFunction request predicates"]
    F --> H["Argument resolver + controller"]
    G --> I["HandlerFunction ServerRequest"]
    H --> J["Mono / Flux from service"]
    I --> J
    J --> K["Encoder / HTTP response"]
    K --> A
~~~

WebFlux also runs on async Servlet containers—**Netty is not mandatory**. When both **starter-web** and **starter-webflux** are on the classpath, verify the application type; adding a dependency does not automatically turn MVC into WebFlux.

### 2.1. Mono and Flux

| Reactor Type | Meaning | Examples |
| --- | --- | --- |
| **Mono<T>** | 0 or 1 result, complete or error. | GET a single order, create an order, HTTP response. |
| **Flux<T>** | Multiple results that can be emitted incrementally. | Collections, SSE events. |
| **Mono<Void>** | Completion or error, no value. | A command requiring no response body. |
| **Mono<ServerResponse>** | Functional-style status/headers/body response. | HandlerFunction for GET/POST. |

**Do not call subscribe() directly inside a controller/handler**. WebFlux subscribes to the returned publisher to manage the HTTP lifecycle. Manual subscription can cause side effects to run outside the response lifecycle and lose cancellation, error handling, security context, and transactions.

Reactive **is not automatically parallel**; performance depends on I/O and schedulers. JDBC on the event loop still blocks threads.

### 2.2. Reactive Chain and Errors

~~~text
request
  -> Security / routing
  -> read JSON, validate input
  -> service returns Mono/Flux
  -> map / flatMap to build response
  -> encode HTTP body
  -> complete, error, or cancel
~~~

**map** performs synchronous transformations, **flatMap** chains publishers, **switchIfEmpty** handles emptiness, and **onErrorResume** performs intentional error recovery; never turn every DB error into 200/404.

## 3. One HTTP Contract for Both Endpoint Styles

| Operation | Request | Response |
| --- | --- | --- |
| Read order | **GET /api/orders/{id}** with Bearer having read permission | 200 JSON; 401/403 if unauthorized; 404 if not found. |
| Create order | **POST /api/orders**, JSON `CreateOrder`, Bearer having write permission | 201 Created + `Location` + JSON; 400/422 for invalid input. |
| List orders | **GET /api/orders?limit=20&cursor=...** | 200 paged data, opaque cursor; no unbounded stream. |

Example:

~~~http
POST /api/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json

{"customerId":"22222222-2222-4222-8222-222222222222","totalMinorUnit":125000}

HTTP/1.1 201 Created
Location: /api/orders/11111111-1111-4111-8111-111111111111
Content-Type: application/json

{
  "id": "11111111-1111-4111-8111-111111111111",
  "status": "CREATED",
  "totalMinorUnit": 125000,
  "note": null
}
~~~

The request and response above are **two consecutive messages**, placed together for readability. The two code implementations that follow are **alternative approaches** for the same URIs. **Do not register both GET/POST mappings simultaneously** in the same application; select one via configuration/profiles to avoid conflicts or unintended route precedence.

## 4. Shared DTOs and Service

~~~java
import java.util.UUID;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.PositiveOrZero;
import reactor.core.publisher.Mono;

record CreateOrder(
        @NotNull UUID customerId,
        @NotNull @PositiveOrZero Long totalMinorUnit,
        String note) {}

record OrderView(
        UUID id, String status, long totalMinorUnit, String note) {}

interface OrderService {
    Mono<OrderView> findAuthorized(String actor, UUID orderId);
    Mono<OrderView> createAuthorized(String actor, CreateOrder command);
}

class OrderNotFoundException extends RuntimeException {}
~~~

The service must enforce **tenant isolation, amounts, idempotency, and commits**. DTO annotations do not replace business validation. **Long** distinguishes a missing JSON field from `0`; keep JavaScript's safe integer range in mind.

The service can use **Spring Data R2DBC** or a reactive HTTP client. Changing the return type to `Mono` **does not make underlying JDBC/JPA non-blocking**.

## 5. Style 1 — Annotated Controller

WebFlux supports **@RestController, @GetMapping, @PostMapping, @PathVariable, @RequestBody, and @Valid** just like familiar Spring applications, except methods can return publishers:

~~~java
import java.net.URI;
import java.security.Principal;
import java.util.UUID;
import jakarta.validation.Valid;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import reactor.core.publisher.Mono;

@RestController
@RequestMapping("/api/orders")
class OrdersAnnotatedController {
    private final OrderService service;

    OrdersAnnotatedController(OrderService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    Mono<ResponseEntity<OrderView>> get(
            @PathVariable UUID id, Principal principal) {
        return service.findAuthorized(principal.getName(), id)
                .map(ResponseEntity::ok)
                .switchIfEmpty(Mono.error(
                        new OrderNotFoundException()));
    }

    @PostMapping(consumes = MediaType.APPLICATION_JSON_VALUE)
    Mono<ResponseEntity<OrderView>> create(
            @Valid @RequestBody Mono<CreateOrder> input,
            Principal principal) {
        return input
                .flatMap(command -> service.createAuthorized(
                        principal.getName(), command))
                .map(order -> ResponseEntity
                        .created(URI.create(
                                "/api/orders/" + order.id()))
                        .body(order));
    }
}
~~~

**Notes:** `@Valid` on a reactive body requires a Bean Validation provider and 400/422 error mapping; `Principal` assumes the route requires authentication. `Mono.empty()` on GET becomes a not-found error; `201/Location` is returned only after successful creation. Large collections should be paginated rather than calling `collectList()` unboundedly.

**Annotated style works well** for DTO binding, validation, `ControllerAdvice`, and familiar OpenAPI tooling. Returning `Mono` does not prove I/O is non-blocking.

## 6. Style 2 — Functional Endpoint

WebFlux.fn uses **RouterFunction** to pair a **request predicate** with a **HandlerFunction**. The handler receives **ServerRequest** and returns **Mono<ServerResponse>**; your code explicitly reads the request, validates, calls the service, and builds the response.

### 6.1. Registering RouterFunction

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.reactive.function.server.RouterFunction;
import org.springframework.web.reactive.function.server.RouterFunctions;
import org.springframework.web.reactive.function.server.ServerResponse;

@Configuration
class OrdersFunctionalRoutes {
    @Bean
    RouterFunction<ServerResponse> ordersRouter(
            OrdersHandler handler) {
        return RouterFunctions.route()
                .GET("/api/orders/{id}", handler::get)
                .POST("/api/orders", handler::create)
                .build();
    }
}
~~~

`RequestPredicate` evaluates method/path/header/media type. A mismatched predicate can result in **404 instead of 415** when `Content-Type` is wrong; this example checks it inside the handler.

### 6.2. Handler Reading Input and Building Explicit Statuses

~~~java
import java.net.URI;
import java.util.UUID;
import jakarta.validation.ConstraintViolationException;
import jakarta.validation.Validator;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Component;
import org.springframework.web.reactive.function.server.ServerRequest;
import org.springframework.web.reactive.function.server.ServerResponse;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.web.server.ServerWebInputException;
import reactor.core.publisher.Mono;

@Component
class OrdersHandler {
    private final OrderService service;
    private final Validator validator;

    OrdersHandler(OrderService service, Validator validator) {
        this.service = service;
        this.validator = validator;
    }

    Mono<ServerResponse> get(ServerRequest request) {
        UUID id;
        try {
            id = UUID.fromString(request.pathVariable("id"));
        } catch (IllegalArgumentException ex) {
            return ServerResponse.badRequest().build();
        }

        return request.principal()
                .switchIfEmpty(Mono.error(
                        new ResponseStatusException(
                                HttpStatus.UNAUTHORIZED)))
                .flatMap(principal -> service.findAuthorized(
                        principal.getName(), id))
                .flatMap(order -> ServerResponse.ok()
                        .contentType(MediaType.APPLICATION_JSON)
                        .bodyValue(order))
                .switchIfEmpty(ServerResponse.notFound().build());
    }

    Mono<ServerResponse> create(ServerRequest request) {
        boolean isJson = request.headers().contentType()
                .map(MediaType.APPLICATION_JSON::isCompatibleWith)
                .orElse(false);
        if (!isJson) {
            return ServerResponse
                    .status(HttpStatus.UNSUPPORTED_MEDIA_TYPE)
                    .build();
        }

        return request.principal()
                .switchIfEmpty(Mono.error(
                        new ResponseStatusException(
                                HttpStatus.UNAUTHORIZED)))
                .flatMap(principal -> request
                        .bodyToMono(CreateOrder.class)
                        .switchIfEmpty(Mono.error(
                                new ServerWebInputException(
                                        "Request body required")))
                        .flatMap(command -> {
                            var violations = validator.validate(command);
                            if (!violations.isEmpty()) {
                                return Mono.error(
                                        new ConstraintViolationException(
                                                violations));
                            }
                            return service.createAuthorized(
                                    principal.getName(), command);
                        }))
                .flatMap(order -> ServerResponse
                        .created(URI.create(
                                "/api/orders/" + order.id()))
                        .contentType(MediaType.APPLICATION_JSON)
                        .bodyValue(order));
    }
}
~~~

**Differences from annotated:** The handler manually parses the UUID (400), checks `Content-Type` (415), reads the body, and builds `ServerResponse`. Jakarta Validation does not run automatically on functional DTOs, so `Validator` is invoked manually. **Do not call block()/subscribe()**; the empty-principal branch does not replace the Security entry point.

**Functional style fits** explicit routing/per-route filters; validation, error mapping, and OpenAPI must be declared explicitly.

### 6.3. Sharing the Same HTTP Contract

Annotated uses argument resolvers, while functional parses explicitly in steps; **both must match in status codes, Content-Type, Location, validation, and permissions**, not just JSON schemas.

## 7. Comparing the Two Styles in Design Decisions

| Aspect | Annotated | Functional |
| --- | --- | --- |
| Routing/input | `@GetMapping`, `@PathVariable`, `@RequestBody`. | `RouterFunction`, `ServerRequest`. |
| Response | `ResponseEntity` / publisher. | `Mono<ServerResponse>`. |
| Validation/errors | `@Valid`, `ControllerAdvice`. | `Validator`, `HandlerFilterFunction`/`WebExceptionHandler`. |
| Tooling/testing | Annotation-based OpenAPI, `bindToController`. | Explicitly declared contract, `bindToRouterFunction`. |
| I/O | Same risk of blocking on the event loop. | Same risk of blocking on the event loop. |

Consistent coding style and testability matter more than syntax; neither style is inherently more non-blocking.

### 7.1. Route Ordering and Fallbacks

Functional routes are evaluated by order/nesting; place specific routes before wildcards. Annotated mappings follow specificity rules and can report ambiguous mappings. **Never register duplicate GET URIs**.

### 7.2. Do Not Turn Empty Responses into Wrong HTTP Statuses

**Mono.empty()** on a single-resource GET should become **404** per policy; a `POST` creation must return ID/Location on success. `DELETE` can return **204 with no body**; an empty collection can still return **200 with an empty list**. Distinguish `Mono<ResponseEntity<T>>` from `ResponseEntity<Flux<T>>`: once streaming headers are committed, a mid-body error cannot be replaced with a fresh JSON 500 response.

## 8. WebFilter, HandlerFilterFunction, and Spring Security

| Component | Scope | Best For |
| --- | --- | --- |
| **WebFilter** | WebFlux exchange before and around routing. | Correlation ID, tracing, technical headers, HTTP-layer cross-cutting concerns. |
| **HandlerFilterFunction** | Handlers of the `RouterFunction` where the filter is attached. | Timing/logic per functional route group, mapping domain errors emitted by handlers. |
| **SecurityWebFilterChain** | Spring Security WebFlux layer, before endpoints. | Bearer JWT, scopes, CSRF/CORS policy, request authentication/authorization. |
| **Service/domain authorization** | Resources and business rules. | Whether the actor is allowed to view/modify a specific order. |

**WebFilter is not a Servlet Filter or Spring MVC HandlerInterceptor**. WebFlux functional filters do not automatically apply to annotated controllers, and an annotated controller's `ControllerAdvice` does not automatically handle all errors from functional handlers in a unified way.

### 8.1. Security for Both Annotated and Functional Endpoints

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
class OrdersWebFluxSecurity {
    @Bean
    SecurityWebFilterChain apiSecurity(ServerHttpSecurity http) {
        return http
                .csrf(ServerHttpSecurity.CsrfSpec::disable)
                .authorizeExchange(ex -> ex
                        .pathMatchers("/public/health").permitAll()
                        .pathMatchers(HttpMethod.GET, "/api/orders/**")
                        .hasAuthority("SCOPE_orders.read")
                        .pathMatchers(HttpMethod.POST, "/api/orders")
                        .hasAuthority("SCOPE_orders.write")
                        .anyExchange().authenticated())
                .oauth2ResourceServer(oauth -> oauth.jwt(
                        Customizer.withDefaults()))
                .build();
    }
}
~~~

**Security assumption of this sample:** The API uses **only Bearer tokens from the Authorization header**, without browser cookie/session authentication. Hence CSRF is disabled for that client model; **do not copy this rule to applications using cookies/sessions**. Configure JWT issuer/JWK, CORS, and origin/header limits per environment.

Security route matchers check **endpoint-level read/write permissions**. The service must still verify **owner/tenant** against a trusted identity; an unguessable UUID or knowing a URL does not grant access. **401** is for unauthenticated callers, **403** for authenticated callers lacking permission; for cross-tenant resources, policy may return 403 or 404 to avoid leaking existence.

### 8.2. Correlation ID in a WebFilter

~~~java
import java.util.UUID;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;
import org.springframework.web.server.WebFilter;

@Configuration
class CorrelationConfig {
    @Bean
    @Order(Ordered.HIGHEST_PRECEDENCE + 10)
    WebFilter correlationIdWebFilter() {
        return (exchange, chain) -> {
            String supplied = exchange.getRequest()
                    .getHeaders().getFirst("X-Request-ID");
            String id = supplied != null
                    && supplied.matches("[A-Za-z0-9_-]{1,64}")
                    ? supplied : UUID.randomUUID().toString();

            exchange.getResponse().getHeaders()
                    .set("X-Request-ID", id);
            return chain.filter(exchange)
                    .contextWrite(context ->
                            context.put("requestId", id));
        };
    }
}
~~~

The filter sets the header **before** passing down the chain and rejects unsafe input IDs. **Reactor Context is not automatically SLF4J MDC**: log correlation across threads requires proper context propagation/tracing integration. Test filter ordering alongside real Security so even 401/403 responses carry the request ID.

### 8.3. Error Filter Only for Functional Routers

A `RouterFunction` can use a `HandlerFilterFunction` to map domain errors:

~~~java
RouterFunctions.route()
    .GET("/api/orders/{id}", handler::get)
    .POST("/api/orders", handler::create)
    .filter((request, next) -> next.handle(request)
        .onErrorResume(OrderNotFoundException.class, ex -> {
            var problem = org.springframework.http.ProblemDetail
                .forStatusAndDetail(
                    org.springframework.http.HttpStatus.NOT_FOUND,
                    "Order not found.");
            return ServerResponse
                .status(org.springframework.http.HttpStatus.NOT_FOUND)
                .contentType(org.springframework.http.MediaType
                    .APPLICATION_PROBLEM_JSON)
                .bodyValue(problem);
        }))
    .build();
~~~

This is an **illustrative snippet replacing the RouterFunction bean in Section 6**—do not register a second duplicate router. This filter catches only **errors emitted from the handler after a route matches**; 401 from Security, 404 from unmatched routes, or pre-handler errors have separate pipelines. Functional validation errors such as `ConstraintViolationException` also require a **400/422** handler per contract instead of defaulting to 500.

## 9. Validation and Consistent HTTP Errors

### 9.1. Annotated ControllerAdvice

~~~java
import java.net.URI;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
class OrderProblems {
    @ExceptionHandler(OrderNotFoundException.class)
    ResponseEntity<ProblemDetail> notFound() {
        ProblemDetail detail = ProblemDetail.forStatusAndDetail(
                HttpStatus.NOT_FOUND, "Order not found.");
        detail.setType(URI.create(
                "https://api.example.com/problems/order-not-found"));
        detail.setTitle("Order not found");
        return ResponseEntity.status(HttpStatus.NOT_FOUND)
                .contentType(MediaType.APPLICATION_PROBLEM_JSON)
                .body(detail);
    }
}
~~~

In the annotated pipeline, `ControllerAdvice` handles errors from controllers and argument resolution using WebFlux's MVC-like mechanism. In the functional pipeline, use **HandlerFilterFunction** or **WebExceptionHandler/ErrorWebExceptionHandler** as appropriate. For Security, configure authentication entry points and access denied handlers if you need **Problem Details** instead of default responses.

### 9.2. Map Errors by Cause, Not by Coding Style

| Situation | Status |
| --- | --- |
| Unauthenticated / missing scope | **401** (`WWW-Authenticate` when appropriate) / **403**. |
| Invalid UUID, malformed JSON / wrong media type | **400** / **415**. |
| Business validation violation | **400/422** per contract. |
| Missing or hidden resource | **404**. |
| Created successfully | **201 + Location**. |
| DB/downstream timeout failure | Appropriate **5xx**, never turn into 404. |

**Problem Details per RFC 9457** standardizes `type/title/status/detail`, but framework defaults and custom handlers can emit different JSON. Verify the actual **Content-Type: application/problem+json**, status codes, schemas, and gateway security behavior.

## 10. Non-Blocking I/O, Backpressure, and Side Effects

### 10.1. Do Not Block the Event Loop

Avoid in both annotated and functional handlers:

~~~java
// Wrong on event-loop: blocks a thread waiting for a reactive result.
OrderView order = service.findAuthorized(actor, id).block();

// Wrong: calling JDBC/JPA or Thread.sleep directly inside map.
Mono.just(id).map(x -> legacyRepository.findById(x));
~~~

Keep stages non-blocking from HTTP down to storage:

~~~java
Mono<OrderView> result = reactiveRepository.findById(id)
        .flatMap(entity -> authorization.checkAndMap(actor, entity));
~~~

This is **pseudocode depending on an unprovided repository/service**. When integrating a legacy blocking library, you can temporarily isolate it using **Mono.fromCallable(...).subscribeOn(Schedulers.boundedElastic())** with timeouts/quotas; this does not make JDBC reactive, nor does it solve connection pooling, transactions, or infinite scalability. Never use thread-switching schedulers to mask performance issues.

### 10.2. Backpressure Does Not Replace Pagination and Limits

`Flux` supports demand, yet a JSON array response may serialize/buffer differently from NDJSON or **text/event-stream**. If clients open long-lived SSE streams, enforce heartbeat policies, max concurrent streams, cancellation, buffer bounds, and per-connection authentication/authorization.

Standard collection GETs should expose **limit/cursor**, maximum page size, and data-change semantics; do not use an unbounded `Flux` to bypass pagination contracts. For file downloads, enforce DataBuffer/codec limits, streaming, request size limits, and source backpressure.

### 10.3. Cancellation, Timeouts, and Retries

Client disconnects can cause subscriptions to be **cancelled**. Cancellation does not guarantee that a transaction or external side effect has rolled back. For order/payment creation `POST`s:

- Use **Idempotency-Key** and atomic data constraints to prevent double submission when clients retry after timeouts.
- Do not blindly call **retry()** on every write Mono, especially after network errors where commit state is unknown.
- Timeouts must reflect both request and downstream budgets—do not simply add a `timeout` operator while forgetting transaction handling, error mapping, and resource cleanup.
- Reactive transactions use **Reactor Context**; do not call `subscribe()` detached from the pipeline or assume JPA's ThreadLocal transactions apply as-is.

Example downstream call with `WebClient`:

~~~java
import java.time.Duration;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

Mono<OrderView> getRemote(
        WebClient client, String orderId) {
    return client.get()
            .uri("/internal/orders/{id}", orderId)
            .retrieve()
            .bodyToMono(OrderView.class)
            .timeout(Duration.ofSeconds(3));
}
~~~

WebClient **retrieve()** emits an error signal for 4xx/5xx by default; to convert 404 into a domain error, configure `onStatus`/`onErrorMap` intentionally. Configure base URL, TLS, connect timeouts, pools, auth propagation, and retry limits in production settings. Never forward user tokens to untrusted hosts.

## 11. Testing the Contract with WebTestClient

| ID | Scenario | Expectation |
| --- | --- | --- |
| T01 | GET valid ID with permission | **200**, accurate Order JSON, no cross-tenant leak. |
| T02 | GET malformed UUID | **400**; never 500. |
| T03 | GET missing order | **404** per policy. |
| T04 | POST valid JSON | **201**, proper `Location`, one order committed. |
| T05 | POST missing field / negative `totalMinorUnit` | **400/422** per contract, no side effects. |
| T06 | POST unsupported `Content-Type` | **415** consistently in both styles. |
| T07 | Missing token / missing scope / other tenant | **401/403/404** per policy, no data leak. |
| T08 | Service emits DB/timeout error | Not swallowed into 200 or misleading 404. |
| T09 | Concurrent retries with same `Idempotency-Key` | No duplicate orders created; tested against real storage. |
| T10 | Client cancels stream / backpressure | Source cancelled, resources cleaned up; no buffer leak. |

### 11.1. WebTestClient on a Functional Router

Example testing the invalid-UUID branch without DB or security:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.web.reactive.server.WebTestClient;
import org.springframework.web.reactive.function.server.RouterFunction;
import org.springframework.web.reactive.function.server.ServerResponse;

@Test
void invalidPathVariableIsBadRequest(
        @Autowired RouterFunction<ServerResponse> routes) {
    WebTestClient client =
            WebTestClient.bindToRouterFunction(routes).build();
    client.get()
            .uri("/api/orders/not-a-uuid")
            .exchange()
            .expectStatus().isBadRequest();
}
~~~

This is an **illustrative test snippet**, requiring a JUnit fixture providing routes/handler/service/validator. A `bindToRouterFunction` test **does not verify SecurityWebFilterChain**, because it does not run the full application filter pipeline.

### 11.2. WebTestClient with WebFlux Security

With **@SpringBootTest**, a test using the application context can do:

~~~java
WebTestClient client = WebTestClient
        .bindToApplicationContext(context)
        .apply(org.springframework.security.test.web.reactive.server
                .SecurityMockServerConfigurers.springSecurity())
        .configureClient()
        .build();

client.get().uri("/api/orders/{id}", orderId)
        .mutateWith(org.springframework.security.test.web.reactive.server
                .SecurityMockServerConfigurers.mockJwt()
                .authorities(new org.springframework.security.core.authority
                        .SimpleGrantedAuthority("SCOPE_orders.read")))
        .exchange()
        .expectStatus().isOk()
        .expectBody()
        .jsonPath("$.id").isEqualTo(orderId.toString());
~~~

This snippet requires **spring-security-test**, a context registering **only one** endpoint style, and a service fixture providing an order accessible to the test identity. Add tests where a missing token returns 401 and a missing scope returns 403; cross-tenant tests should run against a **real service/database** or controlled repository fixture.

### 11.3. Testing Publishers and Final Outcomes

**StepVerifier** verifies that a publisher succeeds, errors, or cancels; **WebTestClient** verifies HTTP. A standalone test showing a `Mono` succeeding **does not prove a transaction committed**, so follow `POST` with integration tests that query the resource, verify `Location`, permissions, and idempotency. For streaming, test cancellation and timeouts against a real server when possible.

## 12. Exercise: Migrating the Orders API from MVC to WebFlux

A system uses **GET/POST /api/orders** with Spring MVC/JPA. The team wants WebFlux to handle many concurrent status-reading connections, while keeping JDBC, JWT, caching, and old DTOs.

**Requirements:** (1) Write both GET mappings using annotated and `RouterFunction` styles. (2) Identify where 404, 201/`Location`, validation, and 415 are produced. (3) State the risks of keeping JDBC on the event loop. (4) Design tenant-based order authorization and 401/403 handling. (5) Propose tests proving both styles return equivalent HTTP responses and do not create duplicates on POST retries.

**Solution Outline:** Both call **OrderService** returning `Mono`, but require appropriate non-blocking I/O drivers/adapters; do not simply wrap JDBC with `Mono.just`. Annotated controllers use `@PathVariable`/`@RequestBody`; functional endpoints use `ServerRequest`/`bodyToMono` and validate explicitly. Spring Security filters protect routes while the service enforces tenant isolation; the error pipeline maps proper Problem Details. Use `WebTestClient` for statuses/schemas and integration tests for persistence, timeouts, cancellation, and idempotency.

## 13. Checklist and Conclusion

- [ ] Choose **annotated or functional** per URI; never register two competing handlers.
- [ ] Both preserve the same HTTP contract: 200/201/400/401/403/404/415/422, `Location`, JSON, and errors.
- [ ] No `block()`/`subscribe()` in request handlers; audit blocking I/O and schedulers.
- [ ] Functional routes handle predicate fallbacks, input validation, and exception mapping explicitly.
- [ ] Spring Security `WebFilterChain` checks JWT/scopes; service enforces tenant/order authorization.
- [ ] `WebFilter` and `HandlerFilterFunction` have clear scopes; Reactor Context is not automatically MDC.
- [ ] `Mono.empty()`, errors, cancellation, and streaming bodies follow proper HTTP semantics.
- [ ] `WebTestClient` verifies routing, security, and Problem Details; integration tests verify DB/side effects.
- [ ] Collection/stream limits, timeouts, retries, memory bounds, and idempotency are in place.

**Conclusion:** **Annotated controllers** and **functional endpoints** are two ways to express REST APIs on the same Spring WebFlux foundation. The choice rests on routing clarity, validation/tooling, and code organization; correctness comes from a **consistent HTTP contract, non-blocking services, real security, and testing error/cancellation paths**, not from annotation or `RouterFunction` syntax.
