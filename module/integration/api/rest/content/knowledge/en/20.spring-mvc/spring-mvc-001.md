# Request Flow Through Servlet Filters, DispatcherServlet, and Controllers

A client calls `POST /api/v1/orders` with a Bearer token and JSON. Why is one request rejected with `401` without controller code ever running, another receives `400` right at the step converting JSON to a DTO, while a valid request returns `201 Created` with `Location`? To design and handle REST API errors properly, you need to understand the **entire path of an HTTP request**, not just `@RestController`.

In Spring MVC running on the Servlet stack, an HTTP request passes through **Servlet container → servlet filters (including Spring Security) → `DispatcherServlet` → handler mapping/adapter → controller → service**. The result returns through response conversion, exception handling, interceptors, and filters. Each layer has a distinct responsibility: authentication, authorization, routing, JSON reading/writing, validation, business logic, HTTP status, and observability.

This lesson belongs to the **Spring MVC** chapter of the **INTEGRATION_API_REST** module. The goal is to apply resource/URI architecture, HTTP methods/statuses, data contracts, OpenAPI, authentication/authorization, and testing with **Java 17, Spring Boot 3, Spring MVC/Spring Security 6**, or equivalent technologies. The examples use a multi-tenant ordering REST API, clearly noting which parts are illustrative code that need to be completed for a real application.

## 1. End-to-End Diagram: From Socket to REST Response

```mermaid
sequenceDiagram
    participant C as HTTP Client
    participant S as Servlet container
    participant F as Servlet filter chain
    participant SEC as Spring Security
    participant D as DispatcherServlet
    participant HM as HandlerMapping / Adapter
    participant CTRL as Controller
    participant B as Service / Repository
    C->>S: POST /api/v1/orders + Bearer + JSON
    S->>F: HttpServletRequest / Response
    F->>SEC: Security filter chain
    SEC->>SEC: Validate JWT + check scope
    alt Missing/invalid token or insufficient permissions
        SEC-->>F: 401/403, controller does not run
        F-->>S: HTTP response
    else Passed security
        SEC->>D: filterChain.doFilter(...)
        D->>HM: Look up handler by path/method/media type
        HM->>CTRL: Binding JSON, validation, invoke
        CTRL->>B: Check tenant + execute business logic
        B-->>CTRL: Created Order
        CTRL-->>HM: ResponseEntity 201 + Location
        HM-->>D: HttpMessageConverter writes JSON
        D-->>SEC: MVC completes
        SEC-->>F: Security completes
        F-->>S: Response headers/body
    end
    S-->>C: HTTP response
```

**The happy path** illustrates the relative order, not an exhaustive list of every internal filter. Spring Security is actually integrated into the Servlet filter chain via `DelegatingFilterProxy` pointing to `FilterChainProxy`, in which a `SecurityFilterChain` is selected per request. Application-registered filters may run before or after Spring Security depending on configuration order.

**`DispatcherServlet` is a Servlet**, not a Filter. It acts as the *front controller*: finding the handler, preparing arguments, invoking the controller, and handling responses/exceptions within MVC scope. A request can be rejected by a filter or external proxy **before DispatcherServlet is called**.

## 2. Checkpoints Inside MVC

| Component | Responsibility and Behavior |
|---|---|
| Servlet container | Parses HTTP, creates request/response, manages threads/dispatch; may reject oversized requests before MVC |
| Servlet filters | Correlation ID, tracing, security filters, CORS; may return a response immediately |
| `DispatcherServlet` | Front controller receiving requests that passed filters and coordinating MVC |
| `HandlerMapping` | Selects handler by URL, HTTP method, `consumes`/`produces`; may emit 404/405/415/406 |
| `HandlerInterceptor.preHandle` | Hook after handler resolution, before the controller method |
| `HandlerAdapter` | Invokes handler via argument resolvers, message converters, and validation |
| Controller/service | HTTP contract; transactions, business rules, and resource/tenant-level permissions |
| Return value handler/converter | `ResponseEntity` → status/headers; DTO → JSON |
| `HandlerExceptionResolver` | Converts MVC errors into response/Problem Details when mapped |
| Interceptor/filter unwind | Completion hooks, metrics, and cleanup; response returns to container |

**`HandlerMapping` finds who handles it; `HandlerAdapter` knows how to invoke it.** `RequestMappingHandlerMapping`/`RequestMappingHandlerAdapter` typically handle `@GetMapping`/`@PostMapping` methods, though Spring can have multiple other mappings/adapters. There is no guarantee a request always reaches a controller: an invalid token is blocked before MVC, malformed JSON is blocked at the argument resolver, and a URL matching no handler can return 404.

## 3. Choosing Correctly Among Filter, Security, Interceptor, and Advice

| Mechanism | Position | Used For |
|---|---|---|
| Servlet `Filter` | Before/after servlet, no controller needed | Request ID, tracing, wrapping, global policies |
| Spring Security filter chain | Ordered Servlet filters | JWT/credentials, security context, coarse authorization, CSRF when needed |
| `HandlerInterceptor` | Inside MVC after handler mapping | Per-handler metrics, pre/post hooks |
| `@RestControllerAdvice` | Spring MVC exception handling | Standardizing parse/validation/business errors |
| `@RestController` + service | HTTP operation and domain | Binding, status, transactions, per-resource permissions |

**Do not use an interceptor instead of Spring Security.** Filters/security can reject requests before mapping; meanwhile, permission to read order `ord-901` must be checked by the service per actor/tenant, not based solely on URL matchers.

**Mind the exception boundary:** errors from controllers, binding, or services typically pass through `HandlerExceptionResolver` and `@RestControllerAdvice`; errors from filters **outside DispatcherServlet** do not automatically reach Advice. Spring Security uses `AuthenticationEntryPoint` and `AccessDeniedHandler` for 401/403, while proxy/container errors require separate handling. A global `@ExceptionHandler(Exception.class)` does not replace every layer's mechanism.

## 4. End-to-End HTTP Example: Creating an Order

A client with `orders:write` permission sends valid JSON:

```http
POST /api/v1/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <access_token>
Content-Type: application/json
Accept: application/json

{"sku":"sku-42","quantity":2}
```

Upon successful creation:

```http
HTTP/1.1 201 Created
Location: /api/v1/orders/ord-901
Content-Type: application/json
Cache-Control: no-store
X-Request-ID: e2fcd227-6a09-46b9-94c7-9e02924c48ad

{"id":"ord-901","sku":"sku-42","quantity":2,"status":"PENDING"}
```

Different details originate at different layers: `X-Request-ID` may come from a filter; token validation comes from Spring Security; `sku`/`quantity` are bound from JSON; the order is persisted in the service/repository; `201` and `Location` are decided by the controller; Jackson serializes the DTO to JSON.

Error variants for the same endpoint:

| Input/State | Potential Rejection Point | HTTP Status |
|---|---|---|
| Missing or invalid token | Spring Security, before controller | **401 Unauthorized** + Bearer challenge |
| Valid token lacking order creation scope | Spring Security | **403 Forbidden** |
| `quantity: 0` violating `@Positive` | Bean Validation in MVC | **400 Bad Request** per sample contract |
| Malformed JSON body or wrong field type | Jackson/argument resolver | **400** |
| `Content-Type: text/plain` when controller only `consumes=application/json` | Handler mapping/negotiation | **415 Unsupported Media Type** |
| `Accept` only accepts media types the API cannot produce | Content negotiation | **406 Not Acceptable** |
| Resource does not exist or outside tenant permissions | Service/authorization | **404** or **403** per policy |
| Duplicate order with current state per business rules | Service | **409 Conflict** if contract applies |
| Unexpected infrastructure error | Servlet/MVC/error handling | Appropriate **5xx**; no stack trace leaked |

Check order matters: a malformed JSON request that is **unauthenticated** can still receive 401 before MVC parses the body. Do not write tests assuming body errors always take precedence over auth errors.

## 5. Servlet Filter: Correlation ID with OncePerRequestFilter

Spring's `OncePerRequestFilter` helps write filters per matching dispatch without manually managing every `Filter` detail. Example filter attaching a request ID; **do not read, log, or buffer the entire request body**:

```java
import java.io.IOException;
import java.util.UUID;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.slf4j.MDC;
import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

@Component
@Order(Ordered.HIGHEST_PRECEDENCE)
public class RequestIdFilter extends OncePerRequestFilter {
    public static final String REQUEST_ID = "requestId";

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain) throws ServletException, IOException {
        String supplied = request.getHeader("X-Request-ID");
        String id = supplied != null
                && supplied.matches("[A-Za-z0-9._-]{1,64}")
            ? supplied
            : UUID.randomUUID().toString();

        request.setAttribute(REQUEST_ID, id);
        response.setHeader("X-Request-ID", id);
        MDC.put(REQUEST_ID, id);
        try {
            chain.doFilter(request, response);
        } finally {
            MDC.remove(REQUEST_ID);
        }
    }
}
```

**Why is `finally` needed?** Servlet containers reuse threads. If `MDC` or `ThreadLocal` is not cleaned up, logs of a subsequent request can inherit the ID/tenant of a previous request. Client-supplied request IDs must be constrained in length and character set to prevent log injection and excessive cardinality.

**Filter ordering:** `@Order` and `FilterRegistrationBean` affect container registration order; verify the position relative to Spring Security and the actual proxy.

**Async/error dispatch:** `OncePerRequestFilter` has policies for `REQUEST`/`ASYNC`/`ERROR`; "once" does not mean once across every dispatch type. MDC does not automatically propagate to other threads: it must be propagated and cleaned up when needed.

## 6. Spring Security Processes Before the Controller

Spring Security typically registers a `DelegatingFilterProxy` with the container, forwarding to the `springSecurityFilterChain` bean (a `FilterChainProxy`). The proxy selects the `SecurityFilterChain` matching the URL; inside are filters that build/read the security context, handle authentication, and enforce authorization. **Do not manually attach a custom JWT filter alongside Resource Server** without a clear reason, as it easily leads to two authentication sources and wrong ordering.

Example securing a Bearer JWT REST API with Spring Boot 3 / Spring Security 6:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class ApiSecurityConfiguration {
    @Bean
    SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
        return http
            .securityMatcher("/api/**")
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(s -> s
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/v1/public/**").permitAll()
                .requestMatchers(HttpMethod.POST, "/api/v1/orders")
                    .hasAuthority("SCOPE_orders:write")
                .requestMatchers(HttpMethod.GET, "/api/v1/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .anyRequest().authenticated())
            .oauth2ResourceServer(o -> o.jwt(Customizer.withDefaults()))
            .build();
    }
}
```

The Resource Server example requires appropriate dependencies and a trusted JWT issuer:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://issuer.example.invalid/realms/shop
```

The client sends `Authorization: Bearer <token>`. When the token is validated, the principal and authorities are populated according to the system's claim/scope conversion configuration; for example, `SCOPE_orders:write`. Do not assume every issuer puts permissions in the same claim; if tokens use custom claims, configure `JwtAuthenticationConverter` and test the mapping.

**Security boundary:** disabling CSRF in the snippet above **is only appropriate for stateless APIs using pure Bearer tokens sent in the Authorization header, not relying on automatic browser cookies**. If using session cookies/BFF, you must evaluate CSRF protection, `SameSite`, CORS, and separate session policies. For cross-origin SPAs, configure `cors(Customizer.withDefaults())` with a `CorsConfigurationSource` allowing only permitted origins/methods/headers; ensure `OPTIONS` preflight requests are handled **before blocking auth logic**. CORS does not replace authentication or authorization.

### 6.1. 401 and 403 Are Not the Same Error

If a client is not validly authenticated, a Bearer API typically returns:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer
Cache-Control: no-store
```

If the principal is valid but lacks permission:

```http
HTTP/1.1 403 Forbidden
Cache-Control: no-store
```

Spring Security uses components like `AuthenticationEntryPoint` and `AccessDeniedHandler` for these responses. Actual status, challenge, and body depend on configuration, so **do not assert that every default response always has `Cache-Control: no-store` or `application/problem+json`** without checking. If customizing Problem Details for 401, do not drop the required `WWW-Authenticate` header where appropriate.

## 7. DispatcherServlet: Handler Selection, Binding, and JSON Output

Spring MVC relies on URI, method, `consumes`/`produces` to select a controller. Order API example with Java 17:

```java
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Positive;
import java.net.URI;
import org.springframework.http.CacheControl;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;

record CreateOrderRequest(@NotBlank String sku, @Positive int quantity) {}
record OrderView(String id, String sku, int quantity, String status) {}

@RestController
@RequestMapping("/api/v1/orders")
public class OrderController {
    private final OrderService orders;
    public OrderController(OrderService orders) { this.orders = orders; }

    @PostMapping(
        consumes = MediaType.APPLICATION_JSON_VALUE,
        produces = MediaType.APPLICATION_JSON_VALUE)
    public ResponseEntity<OrderView> create(
            @Valid @RequestBody CreateOrderRequest request,
            @AuthenticationPrincipal Jwt jwt) {
        OrderView created = orders.createAuthorized(jwt.getSubject(), request);
        return ResponseEntity
            .created(URI.create("/api/v1/orders/" + created.id()))
            .cacheControl(CacheControl.noStore()).body(created);
    }

    @GetMapping(path = "/{orderId}", produces = MediaType.APPLICATION_JSON_VALUE)
    public OrderView get(@PathVariable String orderId,
            @AuthenticationPrincipal Jwt jwt) {
        return orders.findVisibleTo(jwt.getSubject(), orderId);
    }
}
```

`OrderService` is an **unimplemented** abstraction. The service must resolve the tenant from the authenticated actor, check per-order permissions, and enforce business constraints; never trust a `tenantId` supplied by the client. Controllers are typically **singletons**: do not store per-actor/request temporary state in instance fields.

- `@RequestMapping`/`@PostMapping` define the route, HTTP method, and media types; `@PathVariable` extracts the ID from the URI.
- `@RequestBody` uses an `HttpMessageConverter` (typically Jackson) to parse JSON into a DTO; `@Valid` runs Bean Validation, requiring the validation dependency.
- `@AuthenticationPrincipal Jwt` retrieves the principal verified by security filters; `Jwt` fits when the Resource Server uses JWT.
- `ResponseEntity.created(...)` produces 201 + Location; the converter writes JSON according to `Accept`/`produces`. Do not return a body for 204.

Wrongly typed/malformed JSON or `@Positive` violations can be rejected **before the controller method** with 400. `@RequestParam`, `@RequestHeader`, and `@ModelAttribute` have different binding mechanisms; do not read the body in a filter in a way that consumes the input stream before MVC.

## 8. Distinguishing Routing and Content Errors

| Code | Common Origin |
|---|---|
| **404** | No mapping for URI, or service intentionally hides unauthorized resources |
| **405** | URI has a mapping but HTTP method is unsupported; usually includes `Allow` |
| **406** | `Accept` has no representation the API provides |
| **415** | Request `Content-Type` does not match `consumes`/converter |
| **400** | Malformed JSON, wrong type, or DTO fails `@Valid` |
| **409** | Conflict with business state in service |

Test mapping/body errors with a **valid principal**: Security can return 401/403 before MVC checks the URI or parses JSON. Responses generated at the gateway/container can also differ from `@RestControllerAdvice` format.

## 9. @RestControllerAdvice and Problem Details

RFC 9457 proposes `application/problem+json` for HTTP errors. In Spring MVC, `@RestControllerAdvice` standardizes **exceptions handled by MVC**, not filter/security errors by default.

```java
import java.net.URI;
import org.springframework.http.*;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.*;

@RestControllerAdvice
public class ApiErrorHandler {
    @ExceptionHandler(MethodArgumentNotValidException.class)
    public ResponseEntity<ProblemDetail> invalid(
            MethodArgumentNotValidException ignored) {
        ProblemDetail p = ProblemDetail.forStatus(HttpStatus.BAD_REQUEST);
        p.setType(URI.create("https://api.example.com/problems/validation"));
        p.setTitle("Invalid request");
        p.setDetail("Check the submitted order fields.");
        p.setProperty("code", "INVALID_ORDER_INPUT");
        return ResponseEntity.badRequest().body(p);
    }

    @ExceptionHandler(OrderStateConflictException.class)
    public ResponseEntity<ProblemDetail> conflict(
            OrderStateConflictException ignored) {
        ProblemDetail p = ProblemDetail.forStatus(HttpStatus.CONFLICT);
        p.setType(URI.create(
            "https://api.example.com/problems/order-state-conflict"));
        p.setTitle("Order state conflict");
        p.setProperty("code", "ORDER_STATE_CONFLICT");
        return ResponseEntity.status(HttpStatus.CONFLICT).body(p);
    }
}
```

`OrderStateConflictException` is a custom business exception and must actually be thrown by the service. Do not turn every SQL exception into 409 or expose `Exception.getMessage()` to clients. If the same Problem Details format is needed for 401/403, configure `AuthenticationEntryPoint`/`AccessDeniedHandler` in Spring Security and preserve `WWW-Authenticate` when required. Errors occurring after the response has started streaming/committed may no longer be able to change status/body.

```mermaid
flowchart TD
  A[HTTP request] --> S{Allowed by Security?}
  S -- No --> E1[401/403 by Security]
  S -- Yes --> D[DispatcherServlet]
  D --> M{Mapping, binding, service}
  M -- Exception in MVC --> E2[HandlerExceptionResolver / Advice]
  M -- OK --> R[ResponseEntity + JSON converter]
  E1 --> F[Filter unwind / HTTP response]
  E2 --> F
  R --> F
```

## 10. Interceptors and Asynchronous Processing

`HandlerInterceptor` operates **after handler selection**: `preHandle` before the controller, `postHandle` after the handler on the synchronous path, `afterCompletion` after dispatch. With `@ResponseBody`, the converter may have already written the response before `postHandle`; do not use this hook to modify JSON. Example measuring handler latency:

```java
import jakarta.servlet.http.*;
import org.springframework.stereotype.Component;
import org.springframework.web.servlet.HandlerInterceptor;
import org.springframework.web.servlet.config.annotation.*;
import org.springframework.context.annotation.Configuration;

@Component
class HandlerTimingInterceptor implements HandlerInterceptor {
    private static final String START = "handlerStartNanos";

    @Override
    public boolean preHandle(HttpServletRequest req,
            HttpServletResponse res, Object handler) {
        req.setAttribute(START, System.nanoTime());
        return true;
    }

    @Override
    public void afterCompletion(HttpServletRequest req,
            HttpServletResponse res, Object handler, Exception error) {
        Object value = req.getAttribute(START);
        if (value instanceof Long start) {
            long elapsed = System.nanoTime() - start;
            // Emit metric by route template/status; do not use raw user ID.
        }
    }
}

@Configuration
class MvcConfiguration implements WebMvcConfigurer {
    private final HandlerTimingInterceptor timing;
    MvcConfiguration(HandlerTimingInterceptor timing) {
        this.timing = timing;
    }
    @Override
    public void addInterceptors(InterceptorRegistry registry) {
        registry.addInterceptor(timing).addPathPatterns("/api/**");
    }
}
```

This is illustrative: real metric instrumentation is needed, while `elapsed` is only the computed value. Requests blocked in Security **do not reach interceptors**; use outer filters/observability to measure full HTTP latency.

With `Callable`/`DeferredResult`, Servlet async processing can resume on another thread and dispatch; `AsyncHandlerInterceptor.afterConcurrentHandlingStarted` has its own lifecycle. Do not assume MDC, `SecurityContext`, or transactions are automatically propagated across thread pools; explicit propagation and cleanup are required. **Spring MVC async is still the Servlet stack**, not WebFlux.

## 11. Pitfalls Before the Controller

- **CORS:** browsers may send an `OPTIONS` preflight before a POST with `Authorization`/JSON. Configure allowed origins/methods/headers and integrate CORS **before security blocks preflight**. Do not use wildcard origins with credentials; CORS does not replace authorization, and curl/server-to-server calls are not governed by browser CORS.
- **Session/CSRF:** stateless Bearer header APIs differ from BFFs using automatic cookies. With cookies, evaluate CSRF protection and `SameSite`; do not copy `csrf.disable()` just to make POST work.
- **Multipart:** limits exist at the gateway/container and Spring; oversized files can be rejected **before `@Valid`**. Do not call `MultipartFile.getBytes()` on multi-GB files; stream or use direct upload with quarantine.
- **Body logging:** request bodies are typically read-once streams. A filter consuming the input stream causes `@RequestBody` to see an empty body without a proper wrapper; avoid unbounded buffering or logging tokens, cookies, and PII.
- **Committed response:** a filter or streaming response may already have flushed headers or body before an exception occurs; do not rely on Advice always being able to switch to a 500 JSON response.

## 12. Debugging by Layer

| Symptom | Check |
|---|---|
| Gateway returns 413/502 before app logs | Gateway, servlet limits, timeouts |
| 401/403 before controller | Security chain, JWT decoder, scope mapping, CSRF, route matcher |
| 404/405/415/406 | HandlerMapping, context path, method, `consumes`/`produces`, Accept |
| 400 when token is present | JSON binding, Jackson, DTO/`@Valid` |
| 409 after controller | Domain conflict in service |
| 500 returning JSON | Converter/serialization, repository, exception mapping |
| Missing `X-Request-ID` or broken trace on async | Filter order/dispatch types, MDC cleanup, proxy rewriting |

Tag request IDs and metrics by **route template** instead of user ID/order ID. Enable Spring Security/mapping debug logs in a controlled manner; never emit `Authorization` headers or sensitive payloads into production logs.

## 13. MockMvc: Testing Security → MVC → Controller

`MockMvc` with properly configured Spring Security filters tests routing, binding, validation, and responses; it does not replace real container/gateway tests. Example using `spring-security-test`, valid SKU/tenant fixtures, and corresponding service/repository:

```java
import static org.hamcrest.Matchers.startsWith;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.*;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrderFlowTest {
    @Autowired MockMvc mvc;

    @Test
    void missingTokenReturns401() throws Exception {
        mvc.perform(post("/api/v1/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"sku\":\"sku-42\",\"quantity\":2}"))
            .andExpect(status().isUnauthorized())
            .andExpect(header().string(
                HttpHeaders.WWW_AUTHENTICATE, startsWith("Bearer")));
    }

    @Test
    void invalidBodyReturns400AfterAuthentication() throws Exception {
        mvc.perform(post("/api/v1/orders")
                .with(jwt().authorities(
                    new SimpleGrantedAuthority("SCOPE_orders:write")))
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"sku\":\"sku-42\",\"quantity\":0}"))
            .andExpect(status().isBadRequest());
    }

    @Test
    void validPostReturns201AndLocation() throws Exception {
        mvc.perform(post("/api/v1/orders")
                .with(jwt().authorities(
                    new SimpleGrantedAuthority("SCOPE_orders:write")))
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"sku\":\"sku-42\",\"quantity\":2}"))
            .andExpect(status().isCreated())
            .andExpect(header().string(
                HttpHeaders.LOCATION, startsWith("/api/v1/orders/")))
            .andExpect(jsonPath("$.status").value("PENDING"));
    }
}
```

`jwt()` only constructs a test principal; it **does not verify production signatures, issuers, audiences, or JWKS**. Resource Server tests with a real JWT/decoder and DB tests for tenant isolation are required.

| Additional Cases Needed | Expectation |
|---|---|
| Valid token lacking `orders:write` | 403, no order created |
| Malformed JSON, wrong Content-Type, unsupported Accept, wrong method | 400 / 415 / 406 / 405 per contract |
| Service conflict; tenant A actor reading tenant B order | Standardized 409 / 403 or 404 without data leakage |
| CORS preflight, CSRF cookie | Correct origins, headers, and security policy |
| Filter + error/async dispatch | Consistent `X-Request-ID`, no MDC bleed from other requests |
| Oversized multipart, proxy/container timeout | Error at right layer, no info leak or side effects |

Assert more than status: check DB state, `Content-Type`, `Location`, `WWW-Authenticate`, Problem Details, and headers. Test with a real servlet container for filter registration, CORS, request size limits, and async/error dispatches.

## 14. Exercise: Tracing HTTP to the Database

An API exposes `POST /api/v1/orders` (JWT scope `orders:write`, JSON `sku` and `quantity > 0`, returning 201 + Location), `GET /api/v1/orders/{id}` (scope `orders:read`, tenant check), a request ID filter, Advice standardizing Problem Details, and a cross-origin SPA client.

**Tasks:** (1) trace a request through Filter/Security/DispatcherServlet/Mapping/Adapter/controller/service/converter; (2) identify the layer producing 401/403/400/405/406/415/409; (3) write `SecurityFilterChain` and explain CSRF/CORS; (4) write `@Valid` DTOs/controller/Advice; (5) demonstrate that interceptors do not observe requests blocked by Security; (6) write at least 10 tests covering tenant A/B, invalid JWT, validation, media types, preflight, and headers.

**Acceptance criteria:** token/tenant are always verified, invalid requests create no orders, filter errors are not assumed to be handled by Advice, responses leak no internal details, MDC is cleaned up in `finally`, and real container tests complement MockMvc.

## 15. Checklist and References

- [ ] Filters/security run before DispatcherServlet; Mapping selects handler, Adapter binds/validates/invokes, converter writes response.
- [ ] Request ID/metrics have proper order and cleanup; filters do not swallow the body or log sensitive data.
- [ ] JWT/scopes live in Security; resource/tenant permissions live in service; CSRF/CORS are configured appropriately for Bearer vs. cookies.
- [ ] Controllers declare method/URI/media types/DTOs clearly and return 201+Location/204/4xx semantically.
- [ ] Advice handles MVC errors; 401/403 are handled by security handlers; container/gateway errors have dedicated policies.
- [ ] MockMvc verifies security/validation/headers; integration tests verify JWT/DB/container, CORS, multipart, and async.

**References:** Spring Framework Reference (*Web MVC*, *DispatcherServlet*, *Annotated Controllers*, *Interceptors*); Spring Security Reference (*Servlet Architecture*, *JWT Resource Server*, *CSRF/CORS*); Jakarta Servlet; RFC 9110 (HTTP Semantics), RFC 9457 (Problem Details). Examples target Spring Boot 3/Spring Security 6; verify actual configuration and versions when applying.

**Key takeaway:** `@RestController` does not stand alone. **Servlet filters/Spring Security** can stop a request before MVC; **DispatcherServlet** coordinates mapping, argument binding, validation, converters, and exception resolvers; **services** enforce business rules and per-resource permissions. Knowing where a request stops helps choose accurate statuses, handle errors consistently, and test reliably.
