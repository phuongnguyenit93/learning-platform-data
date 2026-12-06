# RouterFunction, HandlerFunction, ServerRequest, and ServerResponse

## 1. Why Does Spring WebFlux Have Functional Endpoints?

In addition to **@RestController**, Spring WebFlux provides **functional endpoints** to separate **route matching** from **request handling**. The API still adheres to ordinary REST contracts: resources/URIs, HTTP methods/statuses, JSON, caching, authorization, and error handling.

This lesson belongs to the **Spring WebFlux** chapter of the **INTEGRATION_API_REST** module. The focus is on **ServerRequest, ServerResponse, and functional routing**, combined with reactive services, validation, security, OpenAPI, and testing using Java 17+/Spring Framework 6/Boot 3.x.

Objectives: build a **RouterFunction<ServerResponse>** for GET/POST, use **RequestPredicate** to select routes, read body/query/headers from **ServerRequest**, return **Mono<ServerResponse>** with statuses/`Location`/Problem Details, avoid blocking the event loop, and test with **WebTestClient**.

**Functional routing does not automatically make code non-blocking**: JDBC, `Thread.sleep`, or `block()` inside a handler can still stall request threads.

## 2. Five Core Components and the Reactive Pipeline

~~~java
HandlerFunction<ServerResponse> hello =
    request -> ServerResponse.ok().bodyValue("hello");
~~~

| Component | Role |
| --- | --- |
| **ServerRequest** | HTTP method, path, query, headers, principal, and reading the body via **bodyToMono/bodyToFlux**. |
| **ServerResponse** | Builds status, headers, and body using **ok/created/noContent/status/bodyValue/body**. |
| **HandlerFunction<ServerResponse>** | A function **ServerRequest -> Mono<ServerResponse>**. |
| **RouterFunction<ServerResponse>** | Selects a handler using `RequestPredicate`s. |
| **RequestPredicate** | Matches method/path/header/media type; composable with `and`/`or`. |

**Mono** represents 0 or 1 result; **Flux** represents 0..N results. Reactor Publishers allow WebFlux to coordinate subscriptions, errors, cancellation, and backpressure, though they do not guarantee that all dependencies are non-blocking.

~~~mermaid
flowchart LR
    A[HTTP client] --> B[WebFilter / Security]
    B --> C[RouterFunction]
    C --> D[HandlerFunction]
    D --> E[Validation + Reactive service]
    E --> F[Mono ServerResponse]
    F --> A
~~~

The router only locates a handler; the service must decide business rules and permissions. If no route matches, WebFlux handles it per routing/HTTP semantics—**it does not mean a handler gets invoked with an empty body**.

## 3. Sample HTTP Contract: Orders Resource

URIs:

- **GET /api/v1/orders/{id}**: fetches an order within the caller's authorized scope.
- **POST /api/v1/orders**: creates an order, returning 201 and **Location**.
- **GET /api/v1/orders?status=PENDING&limit=20**: bounded list (extension).

Create request:

~~~http
POST /api/v1/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json

{
  "productId": "prod-42",
  "quantity": 2
}
~~~

Successful response:

~~~http
HTTP/1.1 201 Created
Location: /api/v1/orders/ord-501
Content-Type: application/json
Cache-Control: no-store

{
  "id": "ord-501",
  "productId": "prod-42",
  "quantity": 2,
  "status": "PENDING"
}
~~~

GET:

~~~http
GET /api/v1/orders/ord-501 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "id": "ord-501",
  "productId": "prod-42",
  "quantity": 2,
  "status": "PENDING"
}
~~~

Not found (or not allowed to reveal the resource's existence, per API policy):

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/order-not-found",
  "title": "Order not found",
  "status": 404,
  "detail": "Order not found.",
  "code": "ORDER_NOT_FOUND"
}
~~~

**HTTP status, Location, media types, and JSON schema** remain standard REST contracts. Choosing functional endpoints does not change HTTP status semantics or access control.

## 4. DTOs, Repositories, and Services: Decoupled from Routing

Use records for the JSON contract and Bean Validation:

~~~java
public record CreateOrderRequest(
    @NotBlank String productId,
    @NotNull @Min(1) Integer quantity
) {}

public record OrderView(
    String id,
    String productId,
    int quantity,
    String status
) {}
~~~

A reactive service interface is defined as:

~~~java
public interface OrderService {
    Mono<OrderView> findVisible(String tenantId, String orderId);

    Mono<OrderView> create(
        String tenantId, CreateOrderRequest request);

    Flux<OrderView> listVisible(
        String tenantId, String status, int limit);
}
~~~

- **findVisible** returns **Mono.empty()** if the ID does not exist or is hidden by policy; the handler chooses 404.
- **create** returns an `OrderView` once creation succeeds; it may emit domain errors such as **OrderReferenceConflict**.
- **listVisible** returns a stream of items belonging to the tenant, with defined ordering and bounds.

This is an **application-defined interface**, not a built-in Spring Data interface. Its implementation may use **Spring Data R2DBC** or an appropriate reactive client; never call synchronous **JpaRepository** directly on the event loop assuming returning **Mono.just(...)** makes the call non-blocking.

**Tenant ID must be derived from the authenticated principal/token**, never read from a client-supplied **tenantId** query parameter. The service enforces access control both on detail queries and on counting/pagination.

## 5. RouterFunction: Explicit Route Registration

Configure functional routing using a **@Bean**:

~~~java
@Configuration
public class OrderRoutes {

    @Bean
    RouterFunction<ServerResponse> orders(OrderHandler handler) {
        return RouterFunctions.route()
            .GET("/api/v1/orders", handler::list)
            .GET("/api/v1/orders/{id}", handler::get)
            .POST("/api/v1/orders", handler::create)
            .build();
    }
}
~~~

Spring injects the handler and its dependencies from the container. In a real project, import **RouterFunction**, **RouterFunctions**, **ServerResponse**, and the handler bean. **RouterFunction** here belongs to WebFlux functional endpoints; do not confuse it with **RouterFunction** from Spring MVC.fn (which shares a similar class name in a different package).

### Predicates Differ from Route Handlers

Routes can match on conditions:

~~~java
RouterFunction<ServerResponse> jsonGet =
    RouterFunctions.route(
        RequestPredicates.GET("/api/v1/orders/{id}")
            .and(RequestPredicates.accept(MediaType.APPLICATION_JSON)),
        handler::get);
~~~

This route only matches requests with a compatible `Accept` header. However, **a predicate mismatch usually leads to checking other routes or returning 404**, rather than accurately producing **406 Not Acceptable**. Similarly, adding **contentType(application/json)** to a POST route when a request sends `text/plain` may produce **404** instead of **415 Unsupported Media Type**.

**Rule for public APIs:** if the contract requires 406/415, do not rely solely on route predicates to infer status codes. You can route by **method + path** and then validate `Content-Type`/`Accept` inside the handler, or use a consistent media-type error strategy. Write tests for both cases.

### Multiple Routes, Ordering, and Grouping

- Distinguish **GET /orders/search** from **GET /orders/{id}**; register static/specific routes before parameterized ones so **search** is not interpreted as an ID.
- Use **andRoute(...)**, **nest(path("/api/v1"), ...)**, or **RouterFunctions.route().path(..., builder -> ...)** to group shared routes; avoid duplicating prefixes manually where they can drift.
- **GET**, **HEAD**, and **OPTIONS** have distinct HTTP semantics; do not assume registering `GET` covers the full `HEAD`/`OPTIONS` contract in every configuration. Test explicitly when your API relies on those methods.
- If versioned URIs are needed, publish **/api/v1/...** explicitly. Versioning in the URL is no substitute for OpenAPI and compatibility management.

`RouterFunction` and annotated controllers can coexist in one application, provided you avoid overlapping routes or unintended handler precedence.

## 6. ServerRequest: Reading HTTP Data per Contract

**ServerRequest** provides these operations:

~~~java
String id = request.pathVariable("id");
String status = request.queryParam("status").orElse("PENDING");

List<MediaType> accepts = request.headers().accept();
Optional<MediaType> contentType = request.headers().contentType();

Mono<CreateOrderRequest> input =
    request.bodyToMono(CreateOrderRequest.class);

Mono<? extends Principal> principal =
    request.principal();
~~~

**Path variables** and query strings are untrusted input: validate length, ID format, **limit** bounds, allowed sort fields, and tenant scope; never concatenate them into SQL.

**bodyToMono(CreateOrderRequest.class)** reads a single JSON object; the request body is decoded when the reactive chain is subscribed. For uploads/streaming, use **bodyToFlux(...)**, multipart APIs, or `DataBuffer` per policy; never load large files entirely into memory for convenience.

Unlike annotated controllers, **@Valid on a HandlerFunction parameter does not trigger automatically like @Valid @RequestBody**. Functional handlers must invoke **jakarta.validation.Validator** or a suitable validation component explicitly after deserialization.

### Checking Empty Bodies

For **POST /orders** expecting a JSON object, **Mono.empty()** from `bodyToMono` (empty request body) must become an error such as **400**, rather than silently creating an empty order:

~~~java
request.bodyToMono(CreateOrderRequest.class)
    .switchIfEmpty(Mono.error(
        new InvalidOrder("Request body is required")));
~~~

For `PUT`/`PATCH`, distinguish missing body, JSON `null`, and absent fields according to the contract. Do not assume `bodyToMono` turns every schema violation into the same domain exception.

## 7. ServerResponse: Status, Headers, and Body

Commonly used builders:

~~~java
// JSON for a single resource.
Mono<ServerResponse> ok =
    ServerResponse.ok()
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue(orderView);

// Resource creation: URI-reference to the new resource.
Mono<ServerResponse> created =
    ServerResponse.created(URI.create("/api/v1/orders/ord-501"))
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue(orderView);

// Successful deletion, no body.
Mono<ServerResponse> deleted =
    ServerResponse.noContent().build();

// Bodyless response with a known status.
Mono<ServerResponse> accepted =
    ServerResponse.accepted().build();
~~~

**bodyValue(...)** is for a plain value (POJO/DTO). Never pass a **Mono** or **Flux** to `bodyValue` as if embedding a Publisher as an object; use **body(publisher, ElementClass.class)** or **BodyInserters.fromPublisher** so the framework subscribes and encodes properly:

~~~java
Flux<OrderView> rows = service.listVisible(tenant, "PENDING", 20);

Mono<ServerResponse> response =
    ServerResponse.ok()
        .contentType(MediaType.APPLICATION_NDJSON)
        .body(rows, OrderView.class);
~~~

**application/x-ndjson** or **application/ndjson** depends on codec/contract support; the example uses the constant **MediaType.APPLICATION_NDJSON** where supported by the project. For clients expecting a **JSON array**, you cannot simply swap the media type while keeping semantics. When streaming JSON/NDJSON, document status, ordering, termination, and how errors are handled if the producer fails after headers are sent.

**ServerResponse.created(...)** sets status 201 + `Location`; a body is optional in HTTP, though this API commits to returning one. **ServerResponse.noContent()** returns 204 without a representation body.

## 8. HandlerFunction: GET and POST with Mono<ServerResponse>

Assume **TenantAccess** reads the authenticated tenant from **Authentication** and verifies permissions. A handler can use constructor injection:

~~~java
@Component
public class OrderHandler {
    private final OrderService service;
    private final Validator validator;
    private final TenantAccess tenantAccess;

    public OrderHandler(
            OrderService service,
            Validator validator,
            TenantAccess tenantAccess) {
        this.service = service;
        this.validator = validator;
        this.tenantAccess = tenantAccess;
    }

    private Mono<String> tenant(ServerRequest request) {
        return request.principal()
            .cast(Authentication.class)
            .switchIfEmpty(Mono.error(
                new AuthenticationRequired()))
            .map(tenantAccess::authorizedTenantId);
    }

    public Mono<ServerResponse> get(ServerRequest request) {
        String orderId = request.pathVariable("id");

        return tenant(request)
            .flatMap(tenantId ->
                service.findVisible(tenantId, orderId))
            .switchIfEmpty(Mono.error(new OrderNotFound()))
            .flatMap(order -> ServerResponse.ok()
                .contentType(MediaType.APPLICATION_JSON)
                .cacheControl(CacheControl.noStore())
                .bodyValue(order));
    }

    public Mono<ServerResponse> create(ServerRequest request) {
        return tenant(request)
            .flatMap(tenantId ->
                request.bodyToMono(CreateOrderRequest.class)
                    .switchIfEmpty(Mono.error(
                        new InvalidOrder("Body is required")))
                    .flatMap(dto -> {
                        Set<ConstraintViolation<CreateOrderRequest>>
                            problems = validator.validate(dto);
                        if (!problems.isEmpty()) {
                            return Mono.<OrderView>error(
                                new InvalidOrder("Invalid order fields"));
                        }
                        return service.create(tenantId, dto);
                    }))
            .flatMap(order -> ServerResponse
                .created(URI.create(
                    "/api/v1/orders/" + order.id()))
                .contentType(MediaType.APPLICATION_JSON)
                .cacheControl(CacheControl.noStore())
                .bodyValue(order));
    }
}
~~~

**OrderNotFound**, **InvalidOrder**, **AuthenticationRequired**, **TenantAccess**, and **OrderService** are application types for this illustration; they must be defined alongside error mapping and security. **AuthenticationRequired** in the handler does not replace `SecurityWebFilterChain` configuration and 401 challenges.

**Note on Publishers:** never call **subscribe()** manually in a handler. Always **return Mono** so WebFlux manages subscription, cancellation, context, and errors. Never use **block()** or **blockOptional()** on the request path. A **Mono.empty()** when a resource lookup yields nothing must be handled before building a 200—for example, using **switchIfEmpty** to produce a 404 error.

In some designs, validation is extracted into a reusable component that accepts a DTO and returns **Mono<CreateOrderRequest>** while providing field violation details. Here the example focuses on the pipeline and HTTP status handling.

## 9. GET Collection: Validating Query Params and Bounding Flux

The **GET /api/v1/orders** route from Section 5 needs a **list** method in `OrderHandler`. Only allow **limit between 1 and 100** and valid status values:

~~~java
public Mono<ServerResponse> list(ServerRequest request) {
    return Mono.defer(() -> {
        int limit;
        try {
            limit = Integer.parseInt(
                request.queryParam("limit").orElse("20"));
        } catch (NumberFormatException ex) {
            return Mono.error(new InvalidOrder("Invalid limit"));
        }
        String status = request.queryParam("status")
            .orElse("PENDING");
        if (limit < 1 || limit > 100 ||
                !Set.of("PENDING", "CONFIRMED", "CANCELLED")
                    .contains(status)) {
            return Mono.error(new InvalidOrder("Invalid query"));
        }
        return tenant(request)
            .flatMap(t -> service.listVisible(t, status, limit)
                .collectList())
            .flatMap(rows -> ServerResponse.ok()
                .contentType(MediaType.APPLICATION_JSON)
                .bodyValue(rows));
    });
}
~~~

**collectList()** keeps items in memory; it is safe here only because `limit` is capped at 100. A production paginated API also needs deterministic sorting, cursor/offset pagination, next links, and tenant authorization. To stream large datasets, use **ServerResponse.body(flux, ElementType.class)** with a media type like NDJSON/SSE and a mid-stream error contract; once headers are sent, you cannot retroactively switch to a 500 error body.

## 10. Content-Type, Accept, and 400/406/415

**RequestPredicate.contentType/accept does not guarantee 415/406 on mismatch**: the route may simply return 404. To preserve the HTTP contract, route POST by **path + method** and then check the input:

~~~java
if (!request.headers().contentType()
        .map(m -> m.isCompatibleWith(MediaType.APPLICATION_JSON))
        .orElse(false)) {
    return Problems.reply(HttpStatus.UNSUPPORTED_MEDIA_TYPE,
        "unsupported-media-type", "UNSUPPORTED_MEDIA_TYPE",
        "Endpoint only accepts application/json.");
}
// Then bodyToMono + validator + service from Section 8.
~~~

JSON-only GET/POST endpoints must return **406** if **Accept** does not permit JSON:

~~~http
GET /api/v1/orders/ord-501 HTTP/1.1
Accept: application/xml
~~~

~~~http
HTTP/1.1 406 Not Acceptable
Content-Type: application/problem+json

{"type":"https://api.example.com/problems/not-acceptable",
 "status":406,"code":"NOT_ACCEPTABLE"}
~~~

When performing format negotiation manually, handle **wildcards, q-values, q=0, specificity**, and media type parameters; never compare `Accept` strings with `equals` or `contains`. Wrong `Content-Type` returns **415**, invalid JSON syntax/types usually return **400**, and DTOs failing Bean Validation require the handler to **invoke Validator explicitly**. Write `WebTestClient` tests to verify actual branches rather than guessing from route predicates.

## 11. Error Handling in a Functional Router

Attach error handlers for errors raised during routing/handling via **RouterFunctions.Builder.onError**:

~~~java
@Bean
RouterFunction<ServerResponse> routes(OrderHandler h) {
    return RouterFunctions.route()
        .GET("/api/v1/orders", h::list)
        .GET("/api/v1/orders/{id}", h::get)
        .POST("/api/v1/orders", h::create)
        .onError(InvalidOrder.class,
            (ex, r) -> Problems.reply(HttpStatus.BAD_REQUEST,
                "invalid-order", "INVALID_ORDER", "Invalid input"))
        .onError(OrderNotFound.class,
            (ex, r) -> Problems.reply(HttpStatus.NOT_FOUND,
                "order-not-found", "ORDER_NOT_FOUND", "Order not found"))
        .onError(OrderReferenceConflict.class,
            (ex, r) -> Problems.reply(HttpStatus.CONFLICT,
                "order-conflict", "ORDER_CONFLICT", "Conflict"))
        .onError(ServerWebInputException.class,
            (ex, r) -> Problems.reply(HttpStatus.BAD_REQUEST,
                "invalid-json", "INVALID_JSON", "Invalid JSON"))
        .build();
}
~~~

Helper for **RFC 9457 Problem Details**:

~~~java
final class Problems {
    static Mono<ServerResponse> reply(
            HttpStatus status, String slug,
            String code, String detail) {
        ProblemDetail pd =
            ProblemDetail.forStatusAndDetail(status, detail);
        pd.setType(URI.create(
            "https://api.example.com/problems/" + slug));
        pd.setProperty("code", code);
        return ServerResponse.status(status)
            .contentType(MediaType.parseMediaType(
                "application/problem+json"))
            .cacheControl(CacheControl.noStore())
            .bodyValue(pd);
    }
}
~~~

**InvalidOrder/OrderNotFound/OrderReferenceConflict** are application exceptions. Never include SQL, tokens, stack traces, or unauthorized data in `detail`. Router **onError** does not replace handling for Security `WebFilter`, proxy errors, or unmatched routes. Specifically, test **UnsupportedMediaTypeStatusException** and codec errors so **415 is not collapsed into 400**; for errors outside the router, use an appropriate **WebExceptionHandler**.

## 12. HandlerFilterFunction and WebFilter

A functional filter can record metrics around a handler:

~~~java
RouterFunctions.route()
    .GET("/api/v1/orders", handler::list)
    .filter((req, next) ->
        next.handle(req).doOnError(error ->
            metrics.recordError(req.method().name(), error)))
    .build();
~~~

**HandlerFilterFunction** wraps handlers belonging to a `RouterFunction`. **WebFilter** operates at the reactive web filter chain; **SecurityWebFilterChain** handles authn/authz/CSRF. Never use logging filters to replace security or read a tenant from client-supplied headers. Metrics should use **route template/status/code**, not raw paths with personal IDs or `requestId` as high-cardinality labels. Client-supplied correlation IDs must be validated or regenerated by trusted infrastructure.

## 13. Non-Blocking I/O, Backpressure, and Timeouts

Never call **block()**, **subscribe()**, **Thread.sleep**, or **blocking JDBC/JPA** directly on WebFlux's event loop:

~~~java
// Wrong: blocks on the request thread.
OrderView order = service.findVisible(tenant, id).block();

// Right: compose publishers.
return service.findVisible(tenant, id)
    .switchIfEmpty(Mono.error(new OrderNotFound()))
    .flatMap(order -> ServerResponse.ok().bodyValue(order));
~~~

If a blocking library must be used during migration:

~~~java
Mono<OrderView> result = Mono.fromCallable(
        () -> blockingRepository.findVisible(tenant, id))
    .subscribeOn(Schedulers.boundedElastic());
~~~

This is a **temporary isolation measure**—it does not make JDBC non-blocking; bound concurrency, apply timeouts, and monitor pools. End-to-end reactive works better with R2DBC/reactive HTTP clients. **Flux** does not save RAM if unbounded `collectList`/`buffer` is used: enforce limits/page sizes, codec `max-in-memory-size`, and cancellation. A POST timeout **does not prove the DB has not committed**; use idempotency or business references on retries.

## 14. Security with SecurityWebFilterChain

Example **Bearer-only stateless API** protecting functional routes:

~~~java
@Bean
SecurityWebFilterChain security(ServerHttpSecurity http) {
    return http
        .authorizeExchange(ex -> ex
            .pathMatchers(HttpMethod.GET,
                "/api/v1/orders", "/api/v1/orders/**")
            .hasAuthority("SCOPE_orders.read")
            .pathMatchers(HttpMethod.POST, "/api/v1/orders")
            .hasAuthority("SCOPE_orders.write")
            .anyExchange().denyAll())
        .oauth2ResourceServer(oauth ->
            oauth.jwt(Customizer.withDefaults()))
        .csrf(ServerHttpSecurity.CsrfSpec::disable)
        .build();
}
~~~

**Disable CSRF only when the API genuinely does not use cookie/session authentication**. Browser apps using cookies require proper CSRF protection. **TenantAccess** must read the tenant from verified principal/claims, never trusting query/headers/body. The service must filter by tenant in queries. 401 preserves **WWW-Authenticate** per scheme; 403 must not leak cross-tenant resources. Security filters can respond **before the router**, so do not rely solely on `onError` to format 401/403. Enforce body size limits, rate limits, CORS origins, and avoid tokens in URLs/logs; private data should use `no-store`/`private`.

## 15. WebTestClient: Testing Routes and the HTTP Contract

**WebTestClient** verifies a WebFlux HTTP API from status/headers to JSON body. There are two testing levels:

- **bindToRouterFunction(router)** tests an isolated `RouterFunction` quickly, suitable for checking paths/predicates/handlers with mock dependencies.
- **bindToApplicationContext(context)** or a real test server executes **SecurityWebFilterChain**, codecs, error mapping, and actual beans. Isolated router binding **does not attach the full security filter chain**, so it cannot serve as proof of production authentication/authorization.

Isolated route example:

~~~java
@Test
void healthRouterReturnsJson() {
    RouterFunction<ServerResponse> router =
        RouterFunctions.route(
            RequestPredicates.GET("/health"),
            request -> ServerResponse.ok()
                .contentType(MediaType.APPLICATION_JSON)
                .bodyValue(Map.of("status", "UP")));

    WebTestClient.bindToRouterFunction(router)
        .build().get().uri("/health").exchange()
        .expectStatus().isOk()
        .expectBody()
        .jsonPath("$.status").isEqualTo("UP");
}
~~~

For APIs with Bearer authentication, use a test context integrated with Spring Security and mock a JWT **with tenant claim + granted scope**. The example below assumes `WebTestClient` is configured with `SecurityWebFilterChain`:

~~~java
@Test
void postCreatesOrderForAuthorizedTenant() {
    client.mutateWith(mockJwt()
            .jwt(jwt -> jwt.claim("tenant_id", "t-1"))
            .authorities(new SimpleGrantedAuthority(
                "SCOPE_orders.write")))
        .post().uri("/api/v1/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .accept(MediaType.APPLICATION_JSON)
        .bodyValue(Map.of("productId", "prod-42", "quantity", 2))
        .exchange()
        .expectStatus().isCreated()
        .expectHeader().valueMatches(
            "Location", "/api/v1/orders/[^/]+")
        .expectHeader().contentTypeCompatibleWith(
            MediaType.APPLICATION_JSON)
        .expectBody().jsonPath("$.quantity").isEqualTo(2);
}
~~~

This test requires service/repository fixtures and Spring Security test **mockJwt** imports. For environments using real tokens, add full signature verification tests or HTTP API tests, because `mockJwt` does not verify JWT signatures.

| Scenario | Assertion |
| --- | --- |
| GET valid ID and tenant | 200 + JSON DTO, `no-store` |
| GET missing ID or other tenant | 404, no resource leak |
| Valid POST | 201, `Location`, exactly one order |
| Missing/invalid JSON or `quantity=0` | 400 with Problem Details |
| POST `Content-Type: text/plain` | 415, no order created |
| GET `Accept: application/xml` | 406 per negotiation contract |
| Missing token/scope | 401 + `WWW-Authenticate` or appropriate 403 |
| GET `/orders/search` vs `/orders/{id}` | Static path not confused with ID |
| Negative/oversized `limit` | 400, no unbounded `Flux` fetched |
| Service throws conflict | 409 with stable code |
| Client cancels stream | Publisher/DB operation cancelled/cleaned up per contract |
| Concurrent POSTs with same business key | Unique constraint prevents duplicates; retries use idempotency policy |

**StepVerifier** is suited for testing service publishers, including timeouts/retries via virtual time when needed; it does not replace `WebTestClient` for **status, Content-Type, Location, and security**. Never call **block()** inside handlers just to simplify tests.

## 16. Implementation-Independent OpenAPI 3.1

Even when endpoints are written with `RouterFunction`, the HTTP contract must be documented clearly:

~~~yaml
openapi: 3.1.0
info: { title: Orders API, version: 1.0.0 }
paths:
  /api/v1/orders/{id}:
    get:
      parameters:
        - in: path
          name: id
          required: true
          schema: { type: string }
      responses:
        '200':
          description: Order within authorized scope
          content:
            application/json:
              schema: { $ref: '#/components/schemas/Order' }
        '404': { description: Not found or hidden }
  /api/v1/orders:
    post:
      requestBody:
        required: true
        content:
          application/json:
            schema: { $ref: '#/components/schemas/CreateOrder' }
      responses:
        '201':
          description: Order created
          headers:
            Location:
              required: true
              schema: { type: string, format: uri-reference }
          content:
            application/json:
              schema: { $ref: '#/components/schemas/Order' }
        '400': { description: Invalid input }
        '401': { description: Unauthenticated }
        '403': { description: Forbidden }
        '406': { description: Unsupported Accept header }
        '409': { description: Conflict }
        '415': { description: Unsupported Content-Type }
components:
  schemas:
    CreateOrder:
      type: object
      required: [productId, quantity]
      properties:
        productId: { type: string }
        quantity: { type: integer, minimum: 1 }
    Order:
      type: object
      properties:
        id: { type: string }
        productId: { type: string }
        quantity: { type: integer }
        status: { type: string }
~~~

Production specs must add **securitySchemes**, JSON Problem Details, GET collection, 429/5xx, and detailed schemas. Do not assume every OpenAPI generator automatically discovers all functional routes; test spec-vs-runtime parity.

## 17. Exercise and Checklist

Design a multi-tenant REST API:

~~~text
GET  /api/v1/carts/{id}
GET  /api/v1/carts?limit=20
POST /api/v1/carts
~~~

JSON, Bearer authentication, 201 + `Location` for POST, 404 when the resource is absent/hidden; 400 for invalid data, 406/415 for incompatible media types, `limit` capped at 100.

1. Create DTOs, a three-route **RouterFunction**, and a **HandlerFunction** using `ServerRequest`/`ServerResponse`.
2. Write `CartService` returning **Mono/Flux**, validating input explicitly and filtering by tenant.
3. Use **ProblemDetail** with `type`/`code`, keeping authn/authz in `SecurityWebFilterChain`.
4. Write OpenAPI 3.1; create at least **8 WebTestClient tests** covering 200/201/400/401/403/404/406/415, `Location`, and tenant isolation.
5. Test concurrent POSTs/retries after timeout: only one creation intent when an `Idempotency-Key` is provided.
6. Review blocking calls, cancellation, backpressure, timeouts, and resource limits.

**Checklist:** Are method/path/predicates right? Do 406/415 accidentally become 404? Does the handler return `Mono` and avoid `block`/`subscribe`? Is JSON validated? Is tenant derived from the principal? Are 201/204/404/`Location` accurate? Are errors safe? Does `WebTestClient` run Security filters? Does OpenAPI match runtime?

**Conclusion:** Functional endpoints use **RouterFunction -> HandlerFunction(ServerRequest) -> Mono<ServerResponse>**. Explicit routes, a non-blocking pipeline, authorization checks, and tested HTTP contracts are the prerequisites for functional WebFlux to work properly for REST.
