# Filter, HandlerInterceptor, and Responsibility Boundaries

## 1. Why Choose the Right Extension Point?

A REST API needs request IDs, latency metrics, authorization, standardized errors, and auditing. Putting everything into controllers causes duplication; stuffing everything into a Filter or Interceptor breaks on unmatched routes, security rejections, or async processing.

Two commonly confused mechanisms:

- **Servlet Filter** lives at the **Servlet container** layer, wrapping a servlet request/response even before Spring MVC knows which controller will be called.
- **HandlerInterceptor** lives inside **Spring MVC HandlerMapping**, observing the resolved handler and participating in pre/post MVC execution lifecycles.
- **Controller/service, Spring Security, Bean Validation, and ControllerAdvice** each have clear boundaries; not every concern belongs in either interceptor mechanism.

This lesson belongs to the **Spring MVC** chapter of the **INTEGRATION_API_REST** module, in the context of resources, URIs, HTTP methods/statuses, OpenAPI, security, errors, caching, idempotency, and Java/Spring. Its focus is **lifecycle and security boundaries**.

After this lesson, you can explain the filter–dispatcher–interceptor ordering, write Spring Boot 3 examples, handle exceptions and async dispatches, emit metrics without leaking PII, and build tests proving each branch behaves accurately.

## 2. Path of an HTTP Request

In Spring MVC on the Servlet stack, the synchronous flow simplifies to:

~~~mermaid
flowchart TD
    A["HTTP client"] --> B["Gateway / proxy"]
    B --> C["Servlet Filter chain"]
    C --> S["Spring Security FilterChainProxy (if present)"]
    S --> D["DispatcherServlet"]
    D --> M["HandlerMapping selects handler and interceptors"]
    M --> P["HandlerInterceptor.preHandle"]
    P --> H["HandlerAdapter: argument resolution, validation, controller"]
    H --> V["Service / domain / database"]
    V --> R["Return value handler / message converter"]
    R --> Q["HandlerInterceptor.postHandle (when applicable)"]
    Q --> X["Render / complete MVC"]
    X --> Y["HandlerInterceptor.afterCompletion"]
    Y --> Z["Filter chain unwinds to client"]
~~~

This diagram shows the **synchronous happy path**, not exception or async paths verbatim. Spring Security runs inside the servlet filter chain; exact filter ordering depends on configuration.

### 2.1. Filters Wrap the Entire Servlet Pipeline

~~~text
Filter A: before
  Filter B: before
    DispatcherServlet
  Filter B: after
Filter A: after
~~~

A Filter can short-circuit the request before invoking the rest of the chain. When it does, controllers, `HandlerInterceptor`s, and MVC exception resolvers may never run. Properly ordered filters observe Security 401s, unmatched 404s, static resources, or `ERROR` dispatches.

### 2.2. HandlerInterceptor Joins After Handler Selection

~~~text
Interceptor A.preHandle
  Interceptor B.preHandle
    Controller/handler
  Interceptor B.postHandle
Interceptor A.postHandle
Interceptor B.afterCompletion
Interceptor A.afterCompletion
~~~

This sequence requires **every `preHandle` to return `true`** and synchronous execution. Interceptors see the matched handler (usually `HandlerMethod`) and route pattern; ordinary Filters do not know this handler yet.

## 3. Extension Point Selection Matrix

| Need | Best Place | Reason |
| --- | --- | --- |
| Attach **`X-Request-ID`** to responses, including early rejections | Properly ordered **Filter** | Wraps requests before MVC. |
| MDC, trace context on request thread | Filter + **tracing infrastructure** | Cleanup must be guaranteed, and async needs dedicated propagation. |
| Measure latency by **route template** and `HandlerMethod` | **HandlerInterceptor** or framework metrics | Knows mapped handler; avoids paths containing real IDs. |
| Inspect custom controller annotations | **HandlerInterceptor** | `HandlerMethod` metadata is available. |
| JWT/OAuth2 auth, 401/403 entry points, CSRF | **Spring Security filter chain** | Provides security mechanisms, exception handlers, method security. |
| Tenant access permissions for orders | **Service/domain** and method security | Must inspect actual resources; path matching is insufficient. |
| Validate JSON/DTOs | **Argument resolver, Bean Validation, controller** | Enforces field/schema constraints. |
| Translate MVC exceptions to Problem Details | **`@RestControllerAdvice`** | Tied to MVC error handling. |
| Errors raised before `DispatcherServlet` | **Security handlers / dedicated Filter** | MVC `ControllerAdvice` may not run. |
| Idempotency and POST race conditions | **Service + atomic persistent storage** | Reading a header alone does not stop duplicate execution. |
| Distributed quotas/rate limits | **Gateway / shared-state limiter** | Local interceptors do not share state across instances. |
| Business change audit trails | **Domain/service** | Knows whether actions committed/rolled back and caller permissions. |
| Streaming response payloads | **Controller/service streaming**, log metadata in Filter | Avoids buffering large files or mutating bodies. |

**Principle:** Filters for servlet-level concerns; Interceptors when MVC handler metadata is needed; Security, services, validators, and exception handlers for their specialized domains. Never use "can read the request" as the sole reason to put business logic in an extension hook.

## 4. Servlet Filter: Safe Request ID Example

Spring provides **`OncePerRequestFilter`**, convenient for avoiding repeated runs within a single dispatch. However, it **does not automatically guarantee once-per-entire-async/error-lifecycle** execution. Dispatcher types and class hooks govern behavior.

### 4.1. Generating or Accepting Bounded X-Request-ID

~~~java
import java.io.IOException;
import java.util.UUID;
import java.util.regex.Pattern;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.slf4j.MDC;
import org.springframework.web.filter.OncePerRequestFilter;

public final class RequestIdFilter extends OncePerRequestFilter {
    private static final Pattern SAFE_ID =
            Pattern.compile("[A-Za-z0-9_-]{1,64}");

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain) throws ServletException, IOException {

        String incoming = request.getHeader("X-Request-ID");
        String requestId = incoming != null
                && SAFE_ID.matcher(incoming).matches()
                ? incoming
                : UUID.randomUUID().toString();

        response.setHeader("X-Request-ID", requestId);
        MDC.put("requestId", requestId);
        try {
            chain.doFilter(request, response);
        } finally {
            MDC.remove("requestId");
        }
    }
}
~~~

**MDC must be cleared in `finally`**, even when controllers throw exceptions, because container threads are reused. Allowlisting IDs prevents control characters and unbounded log labels. This is a correlation ID—**not an idempotency key, authentication token, or trusted client proof**. For distributed tracing, W3C Trace Context serves a distinct role.

### 4.2. Registering Filters Without Duplicates

Example using `FilterRegistrationBean`; do not simultaneously annotate `RequestIdFilter` with `@Component`:

~~~java
import org.springframework.boot.web.servlet.FilterRegistrationBean;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.Ordered;

@Configuration
class RequestFilterConfig {
    @Bean
    FilterRegistrationBean<RequestIdFilter> registerRequestIdFilter() {
        var registration = new FilterRegistrationBean<RequestIdFilter>();
        registration.setFilter(new RequestIdFilter());
        registration.addUrlPatterns("/*");
        registration.setOrder(Ordered.HIGHEST_PRECEDENCE + 10);
        return registration;
    }
}
~~~

Test ordering relative to CORS/Security. For 401/403 responses to also carry the request ID, the filter must run **before Security rejects**. Gateway-supplied IDs require explicit trust/propagation rules.

### 4.3. Never Read the Request Body in a Filter to Log It

Reading `InputStream` in a Filter can leave `@RequestBody` empty. **`ContentCachingRequestWrapper`** only caches bytes once read; enforce size limits and redaction. Response wrappers must not break streaming or `Content-Length`. **Never log raw bodies containing secrets or PII.**

## 5. HandlerInterceptor: Observing the Routed Handler

Three main callbacks:

- **`preHandle(request, response, handler)`:** runs before the handler; `true` continues, `false` stops processing the current handler.
- **`postHandle(request, response, handler, modelAndView)`:** runs after the handler on synchronous paths at the appropriate point before view rendering. With `@ResponseBody`/`ResponseEntity`, the body may already be serialized/committed, so never plan to alter JSON or required headers here.
- **`afterCompletion(request, response, handler, ex)`:** cleanup after MVC for interceptors whose `preHandle` succeeded. The `ex` argument is not a complete record of errors already handled by `HandlerExceptionResolver`.

### 5.1. Measuring Handler Duration by Route Pattern

~~~java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;
import org.springframework.web.servlet.HandlerInterceptor;
import org.springframework.web.servlet.HandlerMapping;

@Component
public final class HandlerTimingInterceptor implements HandlerInterceptor {
    private static final Logger LOG =
            LoggerFactory.getLogger(HandlerTimingInterceptor.class);
    private static final String START =
            HandlerTimingInterceptor.class.getName() + ".start";

    @Override
    public boolean preHandle(
            HttpServletRequest request,
            HttpServletResponse response,
            Object handler) {

        if (request.getAttribute(START) == null) {
            request.setAttribute(START, System.nanoTime());
        }
        return true;
    }

    @Override
    public void afterCompletion(
            HttpServletRequest request,
            HttpServletResponse response,
            Object handler,
            Exception ex) {
        Object started = request.getAttribute(START);
        if (!(started instanceof Long start)) {
            return;
        }
        request.removeAttribute(START);
        Object matched =
                request.getAttribute(HandlerMapping.BEST_MATCHING_PATTERN_ATTRIBUTE);
        String route = matched instanceof String
                ? (String) matched : "unmatched";
        long elapsedMs = (System.nanoTime() - start) / 1_000_000L;
        LOG.info("method={} route={} status={} elapsedMs={}",
                request.getMethod(), route, response.getStatus(), elapsedMs);
    }
}
~~~

Log **route templates**, never raw UUIDs. Interceptor duration excludes outer filters, gateways, and network time.

### 5.2. Registering by Route Group

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.web.servlet.config.annotation.InterceptorRegistry;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

@Configuration
class MvcObservabilityConfig implements WebMvcConfigurer {
    private final HandlerTimingInterceptor timing;
    MvcObservabilityConfig(HandlerTimingInterceptor timing) {
        this.timing = timing;
    }

    @Override
    public void addInterceptors(InterceptorRegistry registry) {
        registry.addInterceptor(timing).addPathPatterns("/api/**");
    }
}
~~~

Verify context paths, Actuator endpoints, and other handler mappings. **Path patterns are not security boundaries.**

### 5.3. Consequences of Returning `false` from `preHandle`

If `preHandle` returns `false`, the handler does not run. A rejecting interceptor must **set the status/body itself** or delegate to an error mechanism. It will not receive `afterCompletion` itself since its `preHandle` did not return `true`; earlier interceptors that already succeeded receive cleanup callbacks. Returning `false` without writing a response often produces an **empty 200**, which is hard to spot.

For business and validation errors, let controllers/services raise errors and `@RestControllerAdvice` emit Problem Details rather than writing JSON errors manually inside multiple interceptors.

## 6. Exceptions, Async, and Dispatches: How They Differ from the Happy Path

| Scenario | Filter | HandlerInterceptor | Common Pitfalls |
| --- | --- | --- | --- |
| Synchronous controller success | Runs before/after chain. | `preHandle` → handler → `postHandle` → `afterCompletion`. | Two layers measure different latencies. |
| Security returns 401/403 before MVC | Filters ordered before security can observe. | May **not run**. | Never use interceptors as auth entry points. |
| No matching handler / 404 | Filters typically run. | Controller interceptor not guaranteed. | Depends on resource mapping / error dispatch. |
| Controller throws exception | Filter `finally` still runs as stack unwinds. | `postHandle` skipped; `afterCompletion` runs for eligible interceptors. | Resolver may handle error, leaving `ex` incomplete. |
| `preHandle` returns `false` | Filter still unwinds. | Controller skipped; callbacks differ from happy path. | Must set status/body explicitly. |
| `Callable`/`DeferredResult`/async | Multiple servlet dispatches possible. | Resumed dispatch callbacks occur. | New threads lack MDC automatically. |
| `ERROR` dispatch | Depends on filter registration. | Depends on `HandlerMapping`. | Never expect one hook to catch all container errors. |

### 6.1. `OncePerRequestFilter` Is Not Once-Per-Request-Lifetime

Servlets define **`DispatcherType.REQUEST`, `ASYNC`, and `ERROR`**. `OncePerRequestFilter` exposes **`shouldNotFilterAsyncDispatch()`**, **`shouldNotFilterErrorDispatch()`**, and per-dispatch filtering markers. Actual dispatch types handled also depend on filter registration.

MDC lives only on **the current thread**. `Callable`/`@Async` requires explicit **context propagation** and cleanup; request attributes do not automatically propagate `ThreadLocal` state.

### 6.2. AsyncHandlerInterceptor

When a handler starts async work, Spring MVC can invoke **`AsyncHandlerInterceptor.afterConcurrentHandlingStarted(...)`** instead of `postHandle`/`afterCompletion` on the initial dispatch, resuming when the result dispatch occurs.

~~~java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.web.servlet.AsyncHandlerInterceptor;

public final class AsyncLifecycleInterceptor
        implements AsyncHandlerInterceptor {
    @Override
    public void afterConcurrentHandlingStarted(
            HttpServletRequest request,
            HttpServletResponse response,
            Object handler) {
        // Initial dispatch ends to transition to async.
        // Do not treat this as HTTP request completion.
    }
}
~~~

A timing interceptor preserves the start timestamp across resumed dispatches; timeouts/cancellations need dedicated handling. Prefer Spring/Micrometer/OpenTelemetry async instrumentation for end-to-end latency.

### 6.3. `postHandle` Is Not Where You Edit JSON

With `@ResponseBody`/`ResponseEntity`, the message converter may already have written or committed the body before `postHandle` runs. Never add JSON fields, alter `Content-Type`/`ETag`, or change status codes here. Use **controllers/`ResponseEntity`** for contracts, or a properly scoped, tested response advice.

### 6.4. Exceptions Outside `DispatcherServlet`

Auth errors in the security chain, HTTP parsing errors in the container, CORS preflights, and gateway rejections can occur **before the MVC exception resolver**. `@RestControllerAdvice` does not catch these automatically. For uniform Problem Details, configure security handlers and filter/gateway error writers to match the same contract.

## 7. Security Belongs to Security and Domain, Not Timing Interceptors

Never write an interceptor checking "if path starts with `/admin`, check role" as primary protection. New routes, alternate handler mappings, or requests outside MVC can bypass it, and interceptors do not handle tokens, sessions, CSRF, and object ownership properly.

### 7.1. Spring Security Route Example

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ApiSecurityConfig {
    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/public/health").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().authenticated())
            .oauth2ResourceServer(oauth -> oauth.jwt(
                    Customizer.withDefaults()))
            .build();
    }
}
~~~

This snippet assumes an OAuth2 Resource Server with JWT issuer/JWK configured. Configure **CORS and CSRF** for real clients: Bearer-header APIs differ from cookie/session apps where CSRF protection is required. Never disable CSRF globally merely because endpoints are named REST.

Security rules enforce operation-level permissions; services must still verify actor/tenant on every order:

~~~java
import java.util.UUID;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;

record OrderView(UUID id, String status, long totalMinorUnit) {}
interface OrderQueryService {
    OrderView findAuthorized(String actor, UUID orderId);
}

@RestController
@RequestMapping("/api/orders")
class OrdersController {
    private final OrderQueryService service;
    OrdersController(OrderQueryService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    ResponseEntity<OrderView> get(
            @PathVariable UUID id, Authentication auth) {
        return ResponseEntity.ok(
                service.findAuthorized(auth.getName(), id));
    }
}
~~~

**`findAuthorized`** must enforce real resource/tenant permissions. Never read tenant from arbitrary client query params. You can add `@EnableMethodSecurity` and `@PreAuthorize` where fitting, while keeping object ownership inside domain/service logic.

### 7.2. HTTP Error Classification

| Scenario | Status | Handling Layer |
| --- | --- | --- |
| Missing or invalid Bearer token | **401** with matching `WWW-Authenticate` | Security authentication entry point. |
| Authenticated but missing scope | **403** | Security access denied handler. |
| Knows ID without ownership | **403** or **404** per existence-hiding policy | Service authorization + exception mapping. |
| Resource ID does not exist | **404** | Service + MVC exception handler. |
| Invalid JSON body/validation | **400/422** per contract | MVC argument validation + handler. |
| Unexpected failure | **5xx** with safe body | Appropriate MVC/security/gateway error pipeline. |

Request IDs in responses aid log lookup without granting permissions. Never let a Filter turn 401 into 200 or log access tokens.

## 8. Error Handling: ControllerAdvice Is for MVC Errors

~~~java
import java.net.URI;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

class OrderNotFoundException extends RuntimeException {}

@RestControllerAdvice
class OrdersProblemHandler {
    @ExceptionHandler(OrderNotFoundException.class)
    ResponseEntity<ProblemDetail> notFound() {
        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.NOT_FOUND, "Order not found.");
        problem.setTitle("Order not found");
        problem.setType(URI.create(
                "https://api.example.com/problems/order-not-found"));
        return ResponseEntity.status(HttpStatus.NOT_FOUND)
                .contentType(MediaType.APPLICATION_PROBLEM_JSON)
                .body(problem);
    }
}
~~~

`@RestControllerAdvice` handles exceptions inside the MVC pipeline; pre-MVC 401/403 security errors must be handled by Spring Security handlers. Never invoke `ControllerAdvice` as a helper from a Filter, nor rely solely on `afterCompletion`'s exception parameter—it may already have been consumed by an MVC resolver. For sensitive data, error bodies need redaction, stable `type`/`code`, and zero stack traces.

## 9. Operational Observability and HTTP Contracts

### 9.1. Correlation, Tracing, and Latency Are Not Synonyms

- **`X-Request-ID`:** per-request log correlation identifier; define allowlists and trust boundaries.
- **`traceparent`/span:** W3C and OpenTelemetry/Micrometer distributed tracing, with its own context and sampling.
- **HTTP server latency:** total request duration at the server; **handler latency:** MVC scope; **DB latency:** query layer.

Never label an interceptor metric `request-total-time` claiming it includes gateways, security, network, and async queues. Under async, the initial dispatch can finish long before the actual response.

### 9.2. Labels and Personal Data

Good labels: method, **route template**, status family. Avoid UUIDs, emails, tokens, queries, or bodies. Formal audits record **committed business events** in the service with redaction/retention.

### 9.3. Behaviors Owned by Controller/Service

**ETag, `Cache-Control`, `Location`, `Content-Type`, 201/202/204, idempotency, and transactions** depend on resources and business rules. Filters may add cross-cutting technical headers, yet must not change statuses or guess whether an order was created. Timing interceptors do not know if a service committed, rolled back, or triggered side effects, so they never replace domain auditing.

## 10. Realistic Testing: Success, Failure, and Async

### 10.1. Test Matrix

| ID | Scenario | Expectation |
| --- | --- | --- |
| F01 | Valid GET | Filter sets `X-Request-ID`, interceptor logs route, status/body match. |
| F02 | GET without token | Security returns 401, pre-security Filter still sets request ID; service not called. |
| F03 | Token missing scope | 403; service not entered. |
| F04 | Valid scope, cross-tenant order | Service rejects 403/404 per policy. |
| F05 | Controller throws `OrderNotFoundException` | `ControllerAdvice` returns 404 Problem Details; MDC cleaned up. |
| F06 | Non-existent URL | 404; Filter runs while controller interceptor is not guaranteed. |
| F07 | Interceptor `preHandle` returns `false` | Handler skipped; explicit status/body and cleanup work. |
| F08 | Bad JSON/validation failure | 400/422 per contract; sensitive body not logged. |
| F09 | `Callable`/`DeferredResult` | Metrics not double-counted; async context and timeouts handled. |
| F10 | 401/5xx via gateway | Safe `X-Request-ID`, no header injection or leaked tokens. |
| F11 | Client sends ID with CR/LF or excess length | Filter issues fresh UUID. |
| F12 | Large body / streaming | Never buffers entire payload or breaks streaming. |

### 10.2. MockMvc with Security and Filters

Integration test example in a Spring Boot context with `RequestIdFilter` and `SecurityFilterChain` shown earlier:

~~~java
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
class RequestPipelineIT {
    @Autowired MockMvc mvc;
    private static final UUID ORDER_ID = UUID.fromString(
            "11111111-1111-4111-8111-111111111111");

    @Test
    void authorizedRequestHasRequestId() throws Exception {
        mvc.perform(get("/api/orders/{id}", ORDER_ID)
                .with(jwt().authorities(
                        new SimpleGrantedAuthority("SCOPE_orders.read")))
                .header("X-Request-ID", "test_req_001"))
            .andExpect(status().isOk())
            .andExpect(header().string("X-Request-ID", "test_req_001"));
    }

    @Test
    void unauthorizedRequestAlsoHasRequestId() throws Exception {
        mvc.perform(get("/api/orders/{id}", ORDER_ID))
            .andExpect(status().isUnauthorized())
            .andExpect(header().exists("X-Request-ID"));
    }
}
~~~

**Run prerequisites:** requires `spring-security-test`, a fixture/mock `OrderQueryService` returning `OrderView` when authorized, and matching security context/test JWTs. This test does not prove DB transactions or tenant isolation. Add a JWT test lacking authority to verify 403; disabling security in tests invalidates inferences about production security rules.

### 10.3. Verifying Callback Ordering

With a test interceptor recording events into a thread-safe collector:

~~~text
GET /api/orders/123 (success, sync)
expected: filter.before, interceptor.pre, controller,
          interceptor.post (if present), interceptor.after, filter.after

GET /api/orders/123 (security rejects)
expected: filter.before, security.reject, filter.after
not expected: interceptor.pre, controller
~~~

Section 5's timing interceptor does not override `postHandle`, so use another collector if testing that callback. For async, exercise MockMvc **`asyncStarted` → `asyncDispatch`**, timeouts, and context propagation, ensuring a single HTTP request does not emit duplicate metrics.

**Do not test only happy paths:** common bugs include Filters adding IDs on 200 yet missing them on 401, `afterCompletion` not running when `preHandle` returns `false`, or MDC leaking into the next request.

## 11. Common Anti-Patterns

| Anti-Pattern | Why Is It Wrong? | Better Design |
| --- | --- | --- |
| `HandlerInterceptor` instead of Spring Security | Handler mapping does not guard all entry paths. | `SecurityFilterChain` + domain auth. |
| Filter reading raw body to log | Consumes stream, leaks PII, spikes RAM. | Metadata and bounded redaction. |
| `preHandle` returning `false` without setting status | Client gets empty 200. | Return contract status/body or proper error. |
| Each filter/interceptor hand-crafting JSON errors | Inconsistent responses. | Problem Details schema, handled at the right layer. |
| Adding `ETag`/`Location` in `postHandle` | Response may already be committed. | `ResponseEntity`/controller/service. |
| URL with UUID as metric label | High cardinality, leaks data. | Route template. |
| Setting MDC without `finally` | Leaks context across pooled threads. | `finally` cleanup and async context propagation. |
| Assuming `OncePerRequestFilter` runs once across all dispatches | False across `REQUEST`/`ASYNC`/`ERROR`. | Check hooks and dispatcher types. |
| Rate limiter using local counters in an interceptor | Not synchronized across instances. | Shared-state limiter/gateway. |
| Auditing "order created" before handler finishes | Transaction may roll back. | Domain audit after commit/outbox. |

## 12. Exercise: Dividing Responsibilities for Orders API

A Spring Boot application serves **`GET /api/orders/{id}`**, **`POST /api/orders`**, **`GET /public/health`**, and **`GET /api/reports/{id}/download`**. It uses JWT Bearer tokens, a proxy, and an async endpoint. Requirements: every response carries a request ID, p95 measured per route, no secrets logged, standardized errors, tenants read only their own orders, and downloads are never buffered.

**Tasks:** (1) assign places for request ID, timing, auth, tenant checks, and error mapping. (2) Trace execution when JWT is missing and when the controller throws an exception. (3) Explain MDC/metric handling with `Callable`. (4) Propose three tests proving 401 keeps the ID, tenant isolation holds, and downloads stream. (5) Specify a matching CORS/preflight policy.

**Solution guide:** pre-security Filter creates the ID; Spring Security checks Bearer/scopes and CORS; service checks tenant; `ControllerAdvice` handles MVC errors while security handlers handle 401/403; route timing lives in an interceptor or framework observations. For async, use context propagation and proper callbacks rather than taking initial dispatch time as total latency. Test that 401 retains `X-Request-ID`, cross-tenant requests are denied, and streaming downloads are not buffered into RAM; CORS must constrain origins/credentials and resolve preflight before auth blocks it.

## 13. Implementation Checklist

- [ ] Distinguish **Servlet-layer Filter** from **MVC-layer HandlerInterceptor**.
- [ ] Verify Filter ordering, URL patterns, dispatcher types, and Spring Security chain in a real context.
- [ ] Request IDs are validated, no secrets logged; MDC cleaned up in `finally`.
- [ ] Interceptors measure by route template and understand `preHandle`/`postHandle`/`afterCompletion`.
- [ ] `preHandle` returning `false` never leaves empty 200s; prior interceptors clean up properly.
- [ ] Async, `ERROR` dispatches, timeouts, and thread context tested; never assume once-per-lifetime.
- [ ] Authentication/authorization live in Security and service/domain, never in interceptors.
- [ ] MVC errors use `ControllerAdvice`/`ProblemDetail`; security errors are handled at the security layer.
- [ ] `ETag`, `Location`, caching, idempotency, transactions, and auditing sit in the proper business layers.
- [ ] MockMvc/integration tests cover 200, 401, 403, 404, exceptions, async, and streaming.

**Conclusion:** Filters wrap Servlet requests; `HandlerInterceptor`s join the lifecycle of handlers selected by Spring MVC. They complement each other, yet **never replace Spring Security, validation, `ControllerAdvice`, or services**. When boundaries are clear and ordering/async paths are tested, REST APIs remain observable while upholding their security and data contracts.
