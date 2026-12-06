# MockMvc for Spring MVC and WebTestClient for Reactive APIs

## 1. Testing the HTTP Contract, Not Just Calling Java Methods

A REST API can return the right object when calling a service directly and still fail at the HTTP boundary: GET on the wrong URI, POST failing to trigger Bean Validation, status 200 instead of 201, missing Location, wrong Content-Type, dropped cache headers, or security filters exposing another tenant's orders.

In the **INTEGRATION_API_REST** module, learners must test the combination of resources/URIs, methods, HTTP status codes, pagination, caching, idempotency, OpenAPI, authentication, authorization, and error handling. For Java/Spring, two key tools are:

- **MockMvc**: simulates HTTP requests through the **Spring MVC DispatcherServlet** in the Servlet stack without opening a network port.
- **WebTestClient**: an HTTP-style test client, especially useful for **Spring WebFlux** and **Mono/Flux** responses, able to bind directly to a WebFlux application or call a real server over HTTP.

**Do not equate the test client name with the application type:** WebTestClient can also test Spring MVC via adapters such as **MockMvcWebTestClient** in Spring Test. The core distinction in this lesson is that **MVC processes Servlet requests** while **WebFlux uses reactive request processing**; each stack must have its own filters, validation, error handling, and asynchronous behavior tested properly.

> **Completion criterion:** An HTTP test must have an *explicitly declared request*, *observable HTTP outcomes*, *negative cases*, and *business/security invariants verified at the appropriate layer*. A test returning 200 is not enough to conclude an endpoint is safe or its API contract is valid.

### 1.1. Running Contract Example

The OmniOrder application exposes two private endpoints:

~~~http
GET /api/orders/ord-17 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
~~~

When the caller is permitted to view the order:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-v3"
Cache-Control: no-store

{"id":"ord-17","status":"CONFIRMED","totalAmount":350000}
~~~

For POST order creation:

~~~http
POST /api/orders HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: checkout-17

{"customerId":"cus-17","items":[{"sku":"BOOK-01","quantity":2}]}
~~~

A successful outcome is designed as **201 Created + Location**; the body contains the ID, status, and server-calculated total amount. If the DTO is invalid, return **400**; if the ID is missing or hidden by authorization, return **404**; missing token **401**; missing scope **403**; same idempotency key with a different payload **409**. These rules form the **contract of the sample API**, and must stay consistent across documentation, code, and tests.

## 2. Choose the Test Layer Before Choosing Annotations

| Layer | Tool / Runner | Proves | Does Not Prove |
|---|---|---|---|
| **Unit test** | JUnit, Mockito, StepVerifier | Domain logic, mappers, reactive signals | URL mapping, JSON codecs, HTTP filters |
| **MVC slice** | @WebMvcTest + MockMvc | Mapping, validation, advice, JSON, loaded filters | Real repository/DB/gateway |
| **MVC application** | @SpringBootTest + @AutoConfigureMockMvc | Spring context and Servlet filter chain configuration | Real TCP/TLS/proxy/network port |
| **WebFlux slice** | @WebFluxTest + WebTestClient | Reactive controllers, codecs, advice, loaded WebFilters | Real infrastructure/DB/downstream |
| **WebFlux server** | @SpringBootTest(RANDOM_PORT) + WebTestClient.bindToServer | HTTP over server port, serialization/response commit | CDN, WAF, gateway if bypassed |
| **End-to-end** | HTTP/browser client via deployment path | Routing, gateway, security, CORS, live responses | All races/failures without fault injection |

**Slice tests are fast but intentionally omit beans.** They catch controller bugs easily but cannot replace tests for transactions, uniqueness, tenant SQL predicates, or idempotency under concurrency. If real JWT authentication needs verification, you must test decoder/issuer/audience configuration rather than merely creating synthetic principals.

### 2.1. Statuses to Assert

| Outcome | What Tests Should Inspect |
|---|---|
| **200 OK** | JSON fields/types, Content-Type, cache/ETag when published |
| **201 Created** | Status, Location, body, single business effect only |
| **204 No Content** | Empty body; do not assume a null body |
| **400 Bad Request** | Invalid DTO/JSON, Problem Details, service not invoked |
| **401/403** | Authentication/scope; do not leak resources or tokens |
| **404 Not Found** | Missing or hidden by policy |
| **409/412** | Conflict/idempotency, optimistic version/If-Match |
| **429/503** | Retry-After and retry policy when advertised by API |
| **304 Not Modified** | ETag match after authorization check, no body |

Do not assert full translated error details or library messages as machine-readable interfaces; prefer **status, stable type/code, and invalid field paths**.

## 3. DTO and Service Contract Used in Examples

To make code snippets easy to compare, we use Java record DTOs with Jakarta Bean Validation:

~~~java
import jakarta.validation.Valid;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotNull;
import java.util.List;

record ItemInput(
        @NotBlank String sku,
        @NotNull @Min(1) Integer quantity) {}

record CreateOrderRequest(
        @NotBlank String customerId,
        @NotEmpty List<@Valid ItemInput> items) {}

record OrderView(String id, String status, long totalAmount) {}

class OrderNotVisible extends RuntimeException {}
class OrderConflict extends RuntimeException {}
~~~

Code snippets in this lesson are **fragments placed in separate applications/test classes**—do not combine all controllers sharing the same URI into one Spring context. In real Java code, place top-level classes, visibility, and imports properly and configure persistence/security. **Integer + @NotNull** helps detect omitted quantity fields; **@Valid on List elements** activates nested constraint validation.

In the examples, tenant ID is extracted from the security stack's **verified JWT principal**, never from arbitrary request bodies or headers. Repositories/services must scope by tenant/owner; MockMvc and WebTestClient only prove this if fixtures actually include multiple tenants or matching mock expectations.

## 4. MockMvc: Testing Spring MVC Requests to Responses

### 4.1. Sample MVC Controller

~~~java
import java.net.URI;
import java.util.Optional;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;
import jakarta.validation.Valid;

interface MvcOrdersService {
    Optional<OrderView> findVisible(String id, String tenant);
    OrderView create(CreateOrderRequest request, String tenant, String key);
}

@RestController
@RequestMapping("/api/orders")
class OrdersMvcController {
    private final MvcOrdersService orders;

    OrdersMvcController(MvcOrdersService orders) {
        this.orders = orders;
    }

    @GetMapping("/{id}")
    ResponseEntity<OrderView> get(
            @PathVariable String id,
            @AuthenticationPrincipal Jwt jwt) {
        OrderView view = orders.findVisible(id, requiredTenant(jwt))
            .orElseThrow(OrderNotVisible::new);
        return ResponseEntity.ok()
            .eTag("\"order-v3\"") // Illustrative only; real ETag derives from version
            .cacheControl(CacheControl.noStore())
            .body(view);
    }

    @PostMapping(consumes = "application/json")
    ResponseEntity<OrderView> create(
            @Valid @RequestBody CreateOrderRequest request,
            @RequestHeader("Idempotency-Key") String key,
            @AuthenticationPrincipal Jwt jwt) {
        OrderView view = orders.create(
            request, requiredTenant(jwt), key);
        return ResponseEntity.created(
                URI.create("/api/orders/" + view.id()))
            .cacheControl(CacheControl.noStore())
            .body(view);
    }

    private String requiredTenant(Jwt jwt) {
        if (jwt == null || jwt.getClaimAsString("tenant_id") == null) {
            throw new org.springframework.security.access.AccessDeniedException(
                "Tenant context missing");
        }
        return jwt.getClaimAsString("tenant_id");
    }
}
~~~

The controller only illustrates the **HTTP boundary**: ETag must come from the real version/representation; **@Valid does not protect resource ownership**; the service must implement durable idempotency. The ETag + **Cache-Control: no-store** pair in the example is purely to illustrate header assertions: no-store is unsuitable if browsers are meant to store representations for revalidation. When designing real conditional caching, consider **private, no-cache** alongside ETag/If-None-Match, check authorization before returning 304, and ensure caches are never shared across tenants. Without a JWT resource-server configuration, @AuthenticationPrincipal does not verify tokens by itself; missing-tenant errors must be handled as authorization failures without leaking claim details.

### 4.2. Handling Errors with Problem Details

~~~java
import java.net.URI;
import org.springframework.http.*;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.bind.MethodArgumentNotValidException;

@RestControllerAdvice
class MvcOrdersAdvice {
    @ExceptionHandler(OrderNotVisible.class)
    ResponseEntity<ProblemDetail> notFound() {
        ProblemDetail p = ProblemDetail.forStatus(HttpStatus.NOT_FOUND);
        p.setType(URI.create(
            "https://api.example.test/problems/order-not-found"));
        p.setTitle("Order not found");
        p.setProperty("code", "ORDER_NOT_FOUND");
        return ResponseEntity.status(HttpStatus.NOT_FOUND)
            .contentType(MediaType.APPLICATION_PROBLEM_JSON)
            .body(p);
    }

    @ExceptionHandler(MethodArgumentNotValidException.class)
    ResponseEntity<ProblemDetail> invalid(
            MethodArgumentNotValidException ex) {
        ProblemDetail p = ProblemDetail.forStatus(HttpStatus.BAD_REQUEST);
        p.setTitle("Invalid request");
        p.setProperty("code", "VALIDATION_FAILED");
        p.setProperty("invalidParams", ex.getFieldErrors().stream()
            .limit(20)
            .map(e -> e.getField())
            .toList());
        return ResponseEntity.badRequest()
            .contentType(MediaType.APPLICATION_PROBLEM_JSON)
            .body(p);
    }
}
~~~

**invalidParams** is an extension defined by the sample API; the example stores **field paths**, avoiding serializing rejectedValue which might contain PII. Unparseable JSON errors may throw **HttpMessageNotReadableException** with 400; add a dedicated handler/test if the contract requires a MALFORMED_JSON code. Security filters can emit 401/403 **outside controller advice**; they require separate configuration and testing.

### 4.3. Spring MVC Test Configuration

Two common approaches:

~~~java
// Fast, focused on controller/MVC. Intentionally loads advice and security:
@WebMvcTest(OrdersMvcController.class)
@Import({MvcOrdersAdvice.class, ApiSecurityConfig.class})
class OrdersMvcSliceTest { /* @Autowired MockMvc, mocked service... */ }

// Broader application context; uses Spring's real filter chain:
@SpringBootTest
@AutoConfigureMockMvc
class OrdersMvcApplicationTest { /* @Autowired MockMvc... */ }
~~~

Here **ApiSecurityConfig** is the project's configuration enforcing JWT validation and scopes. In slice tests, a **JwtDecoder** bean may need mocking or explicit configuration if SecurityFilterChain requires it. With Spring Framework **6.2+ / Spring Boot 3.4+**, use **@MockitoBean** in tests to override dependencies; older Boot projects can use @MockBean depending on version capabilities/support. Do not add extra dependencies or alter the project solely for this lesson.

MockMvc also supports two manual builders: **MockMvcBuilders.standaloneSetup(controller)** and **webAppContextSetup(context)**. Standalone setup does not automatically include all production filters/advice/mappings: you must register them explicitly; it suits quick controller tests, **not concluding Spring Security protects an endpoint** merely from a 200 result.

### 4.4. Testing GET 200, JSON, Headers, and Tenant

Fragment inside a test class with MockMvc and Mockito:

~~~java
@Autowired MockMvc mvc;
@MockitoBean MvcOrdersService orders;

@Test
void readsVisibleOrder() throws Exception {
    given(orders.findVisible("ord-17", "tenant-A"))
        .willReturn(Optional.of(
            new OrderView("ord-17", "CONFIRMED", 350000)));

    mvc.perform(get("/api/orders/{id}", "ord-17")
            .with(jwt()
                .jwt(j -> j.subject("buyer-17")
                    .claim("tenant_id", "tenant-A"))
                .authorities(new SimpleGrantedAuthority(
                    "SCOPE_orders.read")))
            .accept(MediaType.APPLICATION_JSON))
        .andExpect(status().isOk())
        .andExpect(header().string("ETag", "\"order-v3\""))
        .andExpect(header().string("Cache-Control", "no-store"))
        .andExpect(jsonPath("$.id").value("ord-17"))
        .andExpect(jsonPath("$.totalAmount").value(350000));

    verify(orders).findVisible("ord-17", "tenant-A");
}
~~~

Required imports come from JUnit 5, MockMvcRequestBuilders/ResultMatchers, Mockito BDD/verify, Spring Security Test, and Spring HTTP. **jwt() creates a synthetic principal for HTTP security tests**; it does not check signature, issuer, audience, expiration, or public keys of a real token. Those checks require a **real JwtDecoder or integration tests**.

### 4.5. Testing POST 201 and Ensuring Invalid DTOs Bypass Business Logic

~~~java
@Test
void createsOrder() throws Exception {
    given(orders.create(any(CreateOrderRequest.class),
            eq("tenant-A"), eq("checkout-17")))
        .willReturn(new OrderView("ord-17", "CREATED", 350000));

    mvc.perform(post("/api/orders")
            .with(jwt()
                .jwt(j -> j.claim("tenant_id", "tenant-A"))
                .authorities(new SimpleGrantedAuthority(
                    "SCOPE_orders.create")))
            .contentType(MediaType.APPLICATION_JSON)
            .header("Idempotency-Key", "checkout-17")
            .content("""
                {"customerId":"cus-17",
                 "items":[{"sku":"BOOK-01","quantity":2}]}
                """))
        .andExpect(status().isCreated())
        .andExpect(header().string(
            "Location", "/api/orders/ord-17"))
        .andExpect(jsonPath("$.status").value("CREATED"));
}

@Test
void rejectsInvalidNestedQuantity() throws Exception {
    mvc.perform(post("/api/orders")
            .with(jwt()
                .jwt(j -> j.claim("tenant_id", "tenant-A"))
                .authorities(new SimpleGrantedAuthority(
                    "SCOPE_orders.create")))
            .header("Idempotency-Key", "checkout-bad")
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {"customerId":"cus-17",
                 "items":[{"sku":"BOOK-01","quantity":0}]}
                """))
        .andExpect(status().isBadRequest())
        .andExpect(content().contentTypeCompatibleWith(
            MediaType.APPLICATION_PROBLEM_JSON))
        .andExpect(jsonPath("$.code").value("VALIDATION_FAILED"))
        .andExpect(jsonPath("$.invalidParams").isArray());

    verifyNoInteractions(orders);
}
~~~

In REST APIs using **cookie/session authentication**, POST requests may need **.with(csrf())** per Spring Security Test; for stateless bearer-only APIs, whether CSRF is disabled depends on the real security configuration. Do not add csrf() just to force a test green while production remains vulnerable, nor disable CSRF unconditionally for browser-based apps.

Note: a **201 + Location** test does not prove idempotency. You must send the same key/payload twice in a **database-backed integration test** and assert only one order exists; reusing the same key with a different payload must return a conflict per contract.

### 4.6. Testing 401, 403, 404, and Preventing Data Leaks

~~~java
@Test
void rejectsUnauthorizedAndWrongScope() throws Exception {
    mvc.perform(get("/api/orders/ord-17"))
        .andExpect(status().isUnauthorized());

    mvc.perform(get("/api/orders/ord-17")
            .with(jwt().authorities(
                new SimpleGrantedAuthority("SCOPE_other"))))
        .andExpect(status().isForbidden());

    verifyNoInteractions(orders);
}

@Test
void hidesOrderOutsideTenant() throws Exception {
    given(orders.findVisible("ord-secret", "tenant-A"))
        .willReturn(Optional.empty());

    mvc.perform(get("/api/orders/ord-secret")
            .with(jwt()
                .jwt(j -> j.claim("tenant_id", "tenant-A"))
                .authorities(new SimpleGrantedAuthority(
                    "SCOPE_orders.read"))))
        .andExpect(status().isNotFound())
        .andExpect(jsonPath("$.code").value("ORDER_NOT_FOUND"));
}
~~~

**Limitation of mocks:** returning Optional.empty() from Mockito only proves the controller maps empty → 404; **it does not prove the SQL query filters by tenant correctly**. Add an integration test with two tenants having real records and verify responses/side effects. To test 401/403, ensure the **Spring Security filter chain is loaded**; standaloneSetup alone may lack filters.

### 4.7. Async MVC Controllers: Using asyncDispatch

MockMvc simulates the Servlet API, so controllers returning **Callable**, **DeferredResult**, or Servlet async types may require a two-step flow:

~~~java
MvcResult started = mvc.perform(get("/api/async-report")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_reports.read"))))
    .andExpect(request().asyncStarted())
    .andReturn();

mvc.perform(asyncDispatch(started))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.state").value("DONE"));
~~~

This is a test fragment for an async MVC endpoint **already defined in the application**. MockMvc does not automatically prove real socket timeout or connection disconnect behavior; test those separately. **Do not confuse async MVC with WebFlux**: a Servlet controller using DeferredResult does not turn the request stack into a reactive runtime.

## 5. WebTestClient: HTTP Assertions on Spring WebFlux

**WebTestClient** offers a request builder and expectation API similar to MockMvc, but is built for the **reactive web stack** and also supports testing publishers that emit data over time. WebTestClient does not require production clients to use WebClient; it provides a testing HTTP interface.

### 5.1. Choosing the Right Binding Target

~~~java
// Controller/handler only, explicitly wiring collaborators:
WebTestClient client = WebTestClient
    .bindToController(controller)
    .controllerAdvice(problemAdvice)
    .build();

// Bind to a reactive ApplicationContext with codecs/WebFilters already present:
WebTestClient client2 = WebTestClient
    .bindToApplicationContext(applicationContext)
    .build();

// Call a real HTTP server (server must be running on the target port):
WebTestClient client3 = WebTestClient
    .bindToServer()
    .baseUrl("http://localhost:8080")
    .build();
~~~

These examples **are three alternative setups**—do not reuse the same variable name across all three in a single test. You can use **bindToRouterFunction(routerFunction)** when the API uses functional endpoints. Bind-to-controller/context uses a **mock server exchange** without opening sockets; bind-to-server sends real HTTP, making it better for headers, encoding, and network behavior, though it requires test fixtures/ports.

A common pattern with Spring Boot:

~~~java
// Slice: loads only WebFlux controller and explicitly imported beans.
@WebFluxTest(controllers = OrdersReactiveController.class)
class OrdersReactiveSliceTest {
    @Autowired WebTestClient client;
    @MockitoBean ReactiveOrdersService orders;
}

// Full reactive server on a random port, tested over real HTTP.
@SpringBootTest(webEnvironment =
    SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrdersReactiveServerTest {
    @LocalServerPort int port;

    WebTestClient client() {
        return WebTestClient.bindToServer()
            .baseUrl("http://localhost:" + port)
            .build();
    }
}
~~~

**Precondition:** the application must genuinely use the reactive WebFlux server rather than accidentally prioritizing the Servlet MVC starter; imports, advice, security, and test dependencies must match your version. If testing SecurityWebFilterChain with a mock-bound client, load the corresponding security config/filter; **@WebFluxTest does not automatically load all repositories, HTTP clients, or arbitrary @Components**.

### 5.2. Sample Reactive Controller

This is a **separate illustrative application** from OrdersMvcController in Section 4, sharing the same JSON/HTTP contract but with a service returning Mono:

~~~java
import jakarta.validation.Valid;
import java.net.URI;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;
import reactor.core.publisher.Mono;

interface ReactiveOrdersService {
    // Mono.empty() means no readable order was found.
    // Database errors must emit onError, NOT return empty.
    Mono<OrderView> findVisible(String id, String tenant);
    Mono<OrderView> create(
        CreateOrderRequest request, String tenant, String key);
}

@RestController
@RequestMapping("/api/orders")
class OrdersReactiveController {
    private final ReactiveOrdersService orders;
    OrdersReactiveController(ReactiveOrdersService orders) {
        this.orders = orders;
    }

    @GetMapping("/{id}")
    Mono<ResponseEntity<OrderView>> get(
            @PathVariable String id,
            @AuthenticationPrincipal Jwt jwt) {
        String tenant = requiredTenant(jwt);
        return orders.findVisible(id, tenant)
            .switchIfEmpty(Mono.error(new OrderNotVisible()))
            .map(view -> ResponseEntity.ok()
                .cacheControl(CacheControl.noStore())
                .body(view));
    }

    @PostMapping(consumes = "application/json")
    Mono<ResponseEntity<OrderView>> create(
            @Valid @RequestBody Mono<CreateOrderRequest> request,
            @RequestHeader("Idempotency-Key") String key,
            @AuthenticationPrincipal Jwt jwt) {
        String tenant = requiredTenant(jwt);
        return request
            .flatMap(dto -> orders.create(dto, tenant, key))
            .map(view -> ResponseEntity.created(
                URI.create("/api/orders/" + view.id()))
                .body(view));
    }

    private String requiredTenant(Jwt jwt) {
        if (jwt == null || jwt.getClaimAsString("tenant_id") == null) {
            throw new org.springframework.security.access.AccessDeniedException(
                "Tenant context missing");
        }
        return jwt.getClaimAsString("tenant_id");
    }
}
~~~

**Never call block() or subscribe() manually inside a controller.** WebFlux manages subscriptions; **onError** flows through the error-handling pipeline as long as the response has not been committed. If the service returns Mono.empty() on GET, switchIfEmpty turns it into 404 per contract; if the database fails, **do not use onErrorResume(error -> Mono.empty())** to turn an outage into a 404.

### 5.3. WebFlux Advice Uses Different Exception Types Than MVC

~~~java
import java.net.URI;
import org.springframework.http.*;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.bind.support.WebExchangeBindException;

@RestControllerAdvice
class ReactiveOrdersAdvice {
    @ExceptionHandler(OrderNotVisible.class)
    ResponseEntity<ProblemDetail> missing() {
        ProblemDetail p = ProblemDetail.forStatus(HttpStatus.NOT_FOUND);
        p.setType(URI.create(
            "https://api.example.test/problems/order-not-found"));
        p.setTitle("Order not found");
        p.setProperty("code", "ORDER_NOT_FOUND");
        return ResponseEntity.status(HttpStatus.NOT_FOUND)
            .contentType(MediaType.APPLICATION_PROBLEM_JSON)
            .body(p);
    }

    @ExceptionHandler(WebExchangeBindException.class)
    ResponseEntity<ProblemDetail> invalid(
            WebExchangeBindException ex) {
        ProblemDetail p = ProblemDetail.forStatus(HttpStatus.BAD_REQUEST);
        p.setProperty("code", "VALIDATION_FAILED");
        p.setProperty("invalidParams", ex.getFieldErrors().stream()
            .limit(20).map(e -> e.getField()).toList());
        return ResponseEntity.badRequest()
            .contentType(MediaType.APPLICATION_PROBLEM_JSON)
            .body(p);
    }
}
~~~

In Spring MVC, input validation typically raises **MethodArgumentNotValidException**. In WebFlux, request body validation typically raises **WebExchangeBindException**; method-level validation or JSON decoding may raise different exceptions depending on Spring version. **Do not write advice catching all Throwables → 400**: server bugs, bad response values, timeouts, or serialization failures must map to appropriate 5xx/4xx statuses.

### 5.4. WebTestClient Verifying Mono and HTTP

Fragment inside a @WebFluxTest with a mocked service configured:

~~~java
@Test
void reactiveGetReturnsOrder() {
    given(orders.findVisible("ord-17", "tenant-A"))
        .willReturn(Mono.just(
            new OrderView("ord-17", "CONFIRMED", 350000)));

    client.mutateWith(mockJwt()
            .jwt(j -> j.subject("buyer-17")
                .claim("tenant_id", "tenant-A"))
            .authorities(new SimpleGrantedAuthority(
                "SCOPE_orders.read")))
        .get().uri("/api/orders/{id}", "ord-17")
        .accept(MediaType.APPLICATION_JSON)
        .exchange()
        .expectStatus().isOk()
        .expectHeader().contentTypeCompatibleWith(
            MediaType.APPLICATION_JSON)
        .expectBody()
        .jsonPath("$.id").isEqualTo("ord-17")
        .jsonPath("$.totalAmount").isEqualTo(350000);
}

@Test
void reactiveEmptyBecomes404() {
    given(orders.findVisible("ord-secret", "tenant-A"))
        .willReturn(Mono.empty());

    client.mutateWith(mockJwt()
            .jwt(j -> j.claim("tenant_id", "tenant-A"))
            .authorities(new SimpleGrantedAuthority(
                "SCOPE_orders.read")))
        .get().uri("/api/orders/ord-secret")
        .exchange()
        .expectStatus().isNotFound()
        .expectHeader().contentTypeCompatibleWith(
            MediaType.APPLICATION_PROBLEM_JSON)
        .expectBody()
        .jsonPath("$.code").isEqualTo("ORDER_NOT_FOUND");
}
~~~

**mockJwt()** here is **SecurityMockServerConfigurers.mockJwt()** for a **mock-bound WebTestClient**, not MockMvc's **SecurityMockMvcRequestPostProcessors.jwt()**. It requires **spring-security-test** and a real WebFlux SecurityWebFilterChain installed in the test exchange; a WebTestClient created directly from a controller without applying security configurers/filters cannot verify 401/403.

### 5.5. Successful POST, Validation, and Service Side Effects

~~~java
@Test
void reactiveInvalidInputDoesNotReachService() {
    client.mutateWith(mockJwt()
            .jwt(j -> j.claim("tenant_id", "tenant-A"))
            .authorities(new SimpleGrantedAuthority(
                "SCOPE_orders.create")))
        .post().uri("/api/orders")
        .header("Idempotency-Key", "checkout-bad")
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue("""
            {"customerId":"cus-17",
             "items":[{"sku":"BOOK-01","quantity":0}]}
            """)
        .exchange()
        .expectStatus().isBadRequest()
        .expectBody()
        .jsonPath("$.code").isEqualTo("VALIDATION_FAILED");

    verifyNoInteractions(orders);
}

@Test
void reactivePostReturns201AndLocation() {
    given(orders.create(any(CreateOrderRequest.class),
            eq("tenant-A"), eq("checkout-17")))
        .willReturn(Mono.just(
            new OrderView("ord-17", "CREATED", 350000)));

    client.mutateWith(mockJwt()
            .jwt(j -> j.claim("tenant_id", "tenant-A"))
            .authorities(new SimpleGrantedAuthority(
                "SCOPE_orders.create")))
        .post().uri("/api/orders")
        .header("Idempotency-Key", "checkout-17")
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue("""
            {"customerId":"cus-17",
             "items":[{"sku":"BOOK-01","quantity":2}]}
            """)
        .exchange()
        .expectStatus().isCreated()
        .expectHeader().valueEquals(
            "Location", "/api/orders/ord-17")
        .expectBody()
        .jsonPath("$.id").isEqualTo("ord-17");
}
~~~

**@Valid @RequestBody Mono<CreateOrderRequest>** can emit a validation error inside the publisher after decoding the body. The tests above exercise the full HTTP pipeline rather than merely invoking Validator. Also test malformed JSON, missing required headers, wrong Content-Type (415), null items, and oversized lists if the DTO defines size limits.

When testing **method-level security** in reactive services, Spring Security may require **@EnableReactiveMethodSecurity** and a valid Reactor Context. Do not assume Servlet-stack @EnableMethodSecurity checks all reactive publishers identically.

## 6. Flux Streams, SSE, and StepVerifier: More Than Checking One JSON Body

A Mono emits at most one item; a Flux can emit multiple items, be cancelled, or error after data has already been sent. If the HTTP response **has already committed headers/status**, the server cannot change 200 to 500 and write a new Problem Details JSON body.

### 6.1. Server-Sent Events (SSE) Example

~~~java
import java.time.Duration;
import org.springframework.http.MediaType;
import org.springframework.http.codec.ServerSentEvent;
import org.springframework.web.bind.annotation.*;
import reactor.core.publisher.Flux;

@GetMapping(path = "/events",
            produces = MediaType.TEXT_EVENT_STREAM_VALUE)
Flux<ServerSentEvent<String>> orderEvents() {
    return Flux.interval(Duration.ofMillis(50))
        .map(n -> ServerSentEvent.<String>builder()
            .id(Long.toString(n))
            .event("heartbeat")
            .data("alive")
            .build());
}
~~~

This fragment belongs inside a reactive controller. It creates an infinite stream to illustrate **cancellation**, not a pattern to emit unbounded streams in production: you must consider connection limits, heartbeats, authorization lifetimes, backpressure/resource cleanup, and client reconnection.

### 6.2. Combining WebTestClient with StepVerifier

~~~java
var result = client.get()
    .uri("/api/orders/events")
    .accept(MediaType.TEXT_EVENT_STREAM)
    .exchange()
    .expectStatus().isOk()
    .expectHeader().contentTypeCompatibleWith(
        MediaType.TEXT_EVENT_STREAM)
    .returnResult(
        new ParameterizedTypeReference<ServerSentEvent<String>>() {});

StepVerifier.create(result.getResponseBody())
    .assertNext(event -> {
        assertEquals("heartbeat", event.event());
        assertEquals("alive", event.data());
    })
    .thenCancel()
    .verify(Duration.ofSeconds(5));
~~~

**Important:** WebTestClient verifies **HTTP status + Content-Type**; StepVerifier checks the **item stream and cancellation** of the response Flux. Do not call **expectBody(String.class)** to wait for an infinite stream to complete. Streaming tests should use short execution timeouts, deterministic schedulers when testing timing logic, and explicit fixture cleanup.

If the service returns **Flux.error(ex)** before response commit, the error-handling mechanism can produce 5xx Problem Details. If an SSE event has already been emitted before the error occurs, **the 200 status/headers cannot be changed**; test for proper stream termination or an error event in the defined SSE protocol rather than asserting a 500 body as in a normal request.

### 6.3. StepVerifier Is Also Useful at the Service Layer

~~~java
StepVerifier.create(
        reactiveOrders.findVisible("ord-secret", "tenant-A"))
    .verifyComplete(); // Service contract: not found -> Mono.empty()

StepVerifier.create(
        Mono.error(new IllegalStateException("downstream")))
    .expectError(IllegalStateException.class)
    .verify();
~~~

Here, a mocked service only illustrates signals; **it does not prove** a DB outage will emit the exact exception without repository tests. For **retryWhen/backoff/delay**, use **StepVerifier.withVirtualTime** and an appropriate scheduler to avoid slow or flaky tests relying on Thread.sleep. Testing timeouts after headers have been sent requires a real HTTP server or network-level fault injection.

## 7. Security: Testing 401/403, Tenant Isolation, and CSRF on the Right Stack

For APIs using **OAuth2 bearer JWT**, verify at least three layers: whether the token is valid, whether the scope permits the operation, and whether the principal is authorized on the **specific order**.

| Scenario | MockMvc Servlet | WebTestClient WebFlux |
|---|---|---|
| Testing a simulated valid principal | **with(jwt())** | **mutateWith(mockJwt())** on mock-bound server |
| Missing bearer token | GET without jwt() → **401** | GET without mutateWith() → **401** |
| JWT with wrong scope | authorities lacking SCOPE_orders.read → **403** | mockJwt with wrong authority → **403** |
| Different tenant, valid scope | Service query/DB fixtures must reject | Reactive service/repository must reject |
| JWT with bad signature/issuer/audience | Real decoder / real server test | Real decoder / real server test |
| Cookie/session POST | May need **with(csrf())** | May need mock CSRF token/dedicated config |
| Method security | @EnableMethodSecurity + proper proxy | @EnableReactiveMethodSecurity + reactive context |

To verify filter ordering, an HTTP test should prove **401/403 does not invoke the service** when the user lacks authorization. Asserting HTTP 403 alone is insufficient if the implementation called the database and leaked data via logs or side effects before rejecting.

**Be careful with 404 resource hiding:** testing a controller with an ID from another tenant and receiving empty/404 is the expected surface symptom, but **does not prove** the DB predicate enforces isolation. Use Testcontainers/DB with A/B records; caller A must only see A. For paginated lists, apply ACL filtering **before LIMIT/cursor**—never fetch a page across all tenants and filter in Java.

### 7.1. Testing CORS Differs from Testing Authentication

With a browser frontend on another origin, the REST server may need to handle OPTIONS preflight **before** bearer authentication:

~~~http
OPTIONS /api/orders HTTP/1.1
Origin: https://app.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization,content-type,idempotency-key
~~~

Verify the response carries the corresponding **Access-Control-Allow-Origin/Methods/Headers**; the actual POST/401/403 responses should also include CORS headers for allowlisted origins when required by contract. **CORS neither authenticates tokens nor prevents CSRF.** MockMvc can inspect server headers, but proving JavaScript can actually read the response requires a browser integration test; native WebTestClient/curl do not enforce SOP.

## 8. A Shared HTTP Contract Test Matrix for Both MVC and WebFlux

MockMvc and WebTestClient are initialized differently, yet APIs with the same public contract can **share a common test matrix**:

| Request | Required Outcome | Reason |
|---|---|---|
| GET existing order in same tenant | 200 + JSON id/status/amount | Read representation |
| GET nonexistent order | 404 Problem Details | Empty ≠ server error |
| GET order in another tenant | 404/403 per policy | Prevents BOLA |
| POST valid JSON | 201 + Location + body | Create semantics |
| POST quantity=0 | 400 + invalid field path | Cascading Bean Validation |
| POST wrong Content-Type | 415 | HTTP media type contract |
| POST missing required Idempotency-Key | 400 | Header binding/contract |
| Retry POST with same key/payload | Single order/outcome | Prevents duplicate side effects |
| Existing key + different payload | 409 | Fingerprint conflict |
| GET with matching If-None-Match while still authorized | 304 without body | Conditional request |
| PATCH with stale If-Match | 412, no update | Optimistic concurrency |
| GET empty list | 200, items=[] | Collection semantics |
| GET list with invalid limit/cursor | 400 | Pagination contract |
| Quota exhausted | 429 + Retry-After if advertised | Rate-limit behavior |
| Dependency outage | 5xx, no stack trace leaked | Resilience/error contract |

### 8.1. Running the Same Scenarios Over Real HTTP

**WebTestClient.bindToServer()** can call **any HTTP server**, including a Spring MVC application. Thus, a suite of black-box tests can run against both an **MVC server base URL** and a **WebFlux server base URL**, even though unit/slice tests differ per stack.

~~~java
void verifyOrderReadable(String baseUrl, String realTestToken) {
    WebTestClient remote = WebTestClient.bindToServer()
        .baseUrl(baseUrl)
        .responseTimeout(Duration.ofSeconds(5))
        .build();

    remote.get()
        .uri("/api/orders/ord-17")
        .headers(h -> h.setBearerAuth(realTestToken))
        .exchange()
        .expectStatus().isOk()
        .expectHeader().contentTypeCompatibleWith(
            MediaType.APPLICATION_JSON)
        .expectBody()
        .jsonPath("$.id").isEqualTo("ord-17");
}
~~~

The method above needs the corresponding Java/Spring type imports; **realTestToken** is a valid fixture token issued by a test identity provider, not produced by **mockJwt()**. With **bindToServer**, do not use mockJwt() as the authentication mechanism: it only works via mock server bindings/security test configurers. Tests must initialize **equivalent data/expectations** independently on each server, though natural order IDs need not match if fixtures generate them differently—in that case, pass the actual ID into the test.

Contract tests should compare **status, headers, JSON schema, stable errors, and business effects**, without forcing two JSON implementations to share identical field ordering, Date headers, or server-specific error text. Generating OpenAPI from annotations does not replace testing: gateways/proxies can alter statuses/headers unseen by controller tests.

## 9. Failure Cases Where Controller Mocks Are Not Enough

### 9.1. WebClient/RestClient Calling Downstream: Simulate a Real HTTP Server

When a service calls a payment/inventory API, mocking the Java interface directly does not prove the HTTP client handles **timeouts, 429/503, Retry-After, headers, malformed JSON**, or connection resets properly.

You can use **WireMock, OkHttp MockWebServer**, or an equivalent HTTP test server. Example fragment with MockWebServer:

~~~java
mockServer.enqueue(new MockResponse()
    .setResponseCode(503)
    .addHeader("Retry-After", "2")
    .addHeader("Content-Type", "application/problem+json")
    .setBody("""
        {"type":"about:blank","title":"Unavailable","status":503}
        """));

// Send via RestClient/WebClient with baseUrl configured to mockServer.
// Assert the response is mapped to an appropriate dependency error,
// not masked as 404 or retried endlessly on POST.
RecordedRequest received = mockServer.takeRequest();
assertEquals("/inventory/BOOK-01", received.getPath());
~~~

This is a **test fragment**, requiring client fixtures, method invocations, imports, and shutting down the server after the test; **takeRequest()** should have a timeout so it does not hang forever if code fails to send a request. If the API has side effects, simulate response loss **after commit**: retrying with the same Idempotency-Key must not create an extra order/charge.

### 9.2. Transactions, Repositories, and Concurrency

For GET on tenant A/B orders, use a real DB or Testcontainers to confirm the query has a **tenant/owner predicate**. For POST, send two concurrent requests with the same key and payload, checking the **unique claim** and that only one business effect occurs. Do not conclude idempotency safety just because two Mockito stubs returned the same OrderView.

For PATCH with **If-Match**, run two concurrent updates on the same version; only one update succeeds, and the other receives **412** or a conflict per contract. When the database fails or the pool is exhausted, verify **5xx/timeout**, never allowing a handler to return empty/404 as if the resource did not exist.

### 9.3. OpenAPI Contract and Response Errors

Example OpenAPI 3.1 fragment declaring a GET response, including Problem Details:

~~~yaml
paths:
  /api/orders/{id}:
    get:
      operationId: getOrder
      parameters:
        - name: id
          in: path
          required: true
          schema: {type: string}
      responses:
        '200':
          description: Visible order
          content:
            application/json:
              schema: {$ref: '#/components/schemas/OrderView'}
        '401': {description: Authentication required}
        '403': {description: Forbidden}
        '404':
          description: Not found or hidden
          content:
            application/problem+json:
              schema: {$ref: '#/components/schemas/ApiProblem'}
components:
  schemas:
    OrderView:
      type: object
      required: [id, status, totalAmount]
      properties:
        id: {type: string}
        status: {type: string}
        totalAmount: {type: integer, format: int64}
    ApiProblem:
      type: object
      properties:
        type: {type: string, format: uri-reference}
        title: {type: string}
        status: {type: integer}
        code: {type: string}
~~~

This is a **fragment**, omitting openapi/info/securitySchemes, POST schemas, cache/ETag, pagination, and remaining errors. You can run an OpenAPI schema validator/contract test on actual responses, but you must **distinguish schema compatibility from business security**: schema-valid JSON does not prove an order belongs to the right tenant. For 401/403 responses emitted by a gateway, tests must pass through that gateway path to claim OpenAPI describes end-to-end responses.

## 10. Interpreting Test Results Accurately and Avoiding Overclaiming

| Test Design Mistake | Why It Is Dangerous | How to Fix |
|---|---|---|
| Standalone MockMvc returns 200 → claim security works | Filter chain may not be installed | Use springSecurity()/full context; negative tests |
| Mock JWT → claim bad-signature tokens are rejected | mockJwt/jwt bypasses real decoder | Test decoder issuer/audience/signature/expiry separately |
| Mockito returns empty for tenant B → claim DB enforces ACL | No real SQL executed | Integration DB test with A/B data |
| Mock service creates one order → claim POST is idempotent | No unique key/transaction tested | Concurrent calls + ledger/DB assertions |
| WebTestClient.expectBody() on infinite SSE | Publisher never completes | returnResult + StepVerifier + cancel |
| All errors mapped to 400 | Masks server bugs, violates contract | Classify binding/domain/dependency/auth errors |
| Asserting only status 200 | Misses JSON/ETag/Location/cache/PII bugs | Assert headers/schema/business effects |
| Multi-second fixed Thread.sleep in tests | Slow, flaky, race-prone | Fake Clock, virtual time, bounded timeouts |
| Running slice test → claim reverse proxy/CORS works | Never crosses gateway/socket | Real-server/browser/E2E tests |
| Running MVC and WebFlux controllers on the same route | Conflicting mappings, unpredictable results | Separate application/test contexts and share the contract |

**Test data rules:** never use production access tokens or customer data; clean up DB/Redis/queues per test, use distinct IDs or appropriate transaction rollbacks. For async tests, rolling back on the test thread **does not necessarily** roll back server transactions running on another thread over real HTTP; perform explicit cleanup.

## 11. Practice Exercises

**Exercise 1 — Tool Selection.** An API uses Spring MVC Servlet and needs fast validation and advice tests without opening network ports. **Answer:** MockMvc with @WebMvcTest, importing required advice/security; if the full context/filter chain is needed, use @SpringBootTest + @AutoConfigureMockMvc.

**Exercise 2 — Reactive Stream.** A Flux returns infinite SSE, and a WebTestClient.expectBody(String.class) test times out. **Answer:** Use **returnResult(ParameterizedTypeReference<ServerSentEvent<...>>)**, StepVerifier to check a few events, and thenCancel; do not wait for the stream to finish.

**Exercise 3 — Simulated JWT.** MockMvc with with(jwt()) has the right scope and returns 200. Does this prove invalid-signature JWTs are rejected? **Answer:** No. Simulated principal tests only verify loaded authorization rules; a security integration test with a real JwtDecoder is needed.

**Exercise 4 — Distinguishing Mono Signals.** A reactive repository returns Mono.empty() when an order does not exist, and Mono.error(...) when the database is down. Is applying onErrorResume(... -> Mono.empty()) for all errors correct? **Answer:** Incorrect. Empty can map to 404; outages require 5xx and must never fake a nonexistent resource.

**Exercise 5 — Missing HTTP Headers.** A POST create-order test only asserts that returned JSON has an id; the actual response is 200 with no Location. **Answer:** The test must assert **201 Created + Location**, schema, and side effects; a valid body alone does not prove the HTTP contract.

**Exercise 6 — Cross-Tenant.** A mocked service returns empty for a tenant B order; the 404 test passes. Does this prove IDOR/BOLA protection? **Answer:** No; test the real repository with A/B records and valid scopes to ensure cross-tenant access returns no data.

**Exercise 7 — Committed Response.** WebFlux emits one SSE event successfully and then upstream errors. A test expects 500 Problem Details. **Answer:** Status cannot change after commit. Assert stream termination or a protocol-defined error event if specified by the contract.

**Exercise 8 — Retry.** A client times out after POST; a mocked service test ensures retries return the same order ID. Is that enough to prove no duplicate order is created? **Answer:** No. You must verify the **idempotency ledger + unique claim + transaction** under concurrency, including commit-before-response-loss.

## 12. Pre-Merge Checklist

- [ ] Chose MockMvc for Servlet MVC or WebTestClient for WebFlux/real HTTP appropriately?
- [ ] Slice tests load all needed controllers, advice, security, and codecs; no mistaken assumptions of filters from standalone?
- [ ] GET/POST/PATCH tests verify method, URI, Content-Type, status, Location, ETag, and Cache-Control?
- [ ] Invalid DTO/JSON validation returns 400/415 with stable Problem Details/code and does not invoke business logic?
- [ ] JWT tests include negative cases for missing token, wrong scope, wrong issuer/audience, and cross-tenant resources?
- [ ] 401/403 tested at the **security filter**, and 404/409 at the **domain handler** within the right scope?
- [ ] WebFlux tests cover Mono.empty/onError, streaming Flux, cancellation, and post-commit errors?
- [ ] Database/quota/idempotency/concurrency tested at the integration layer rather than with mocks alone?
- [ ] CORS, gateway, and real-server connections/timeouts tested in an appropriate environment?
- [ ] OpenAPI contract/schema and fixtures are stable, with tests free of wall-clock/arbitrary sleep dependencies?

**Conclusion:** **MockMvc** enables thorough testing of **Spring MVC's** HTTP boundary without opening a socket; **WebTestClient** does the same for **Spring WebFlux** while also supporting reactive/streaming responses. Both deliver value only when asserting **HTTP contracts, access control, error cases, and side effects**, paired with real-server, DB, and security integration tests for boundaries that mock requests cannot prove.
