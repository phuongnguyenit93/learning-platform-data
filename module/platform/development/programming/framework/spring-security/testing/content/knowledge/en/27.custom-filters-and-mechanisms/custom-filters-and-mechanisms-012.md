# Separating filter failures from controller or protected service failures

An API request returning **401 Unauthorized**, **403 Forbidden**, **400 Bad Request**, or **409 Conflict** is not enough by itself to conclude which component rejected the request. An authentication error may be handled directly inside a custom filter; an authorization failure may occur in Spring Security authorization; malformed JSON is handled by Spring MVC; and a business exception may only arise **after the service has executed**.

This lesson belongs to the **Custom Filters and Mechanisms** chapter of the **SPRING_SECURITY_TESTING** module, serving the goal of verifying authentication, authorization, and HTTP protection using `spring-security-test` on Servlet and Reactive. You use MockMvc, WebTestClient, `@WithMockUser`, SecurityContext, mocked JWT/OAuth2/OIDC, and allowed or denied test cases. Here the focus is **pinpointing where an error originated** and **proving through tests that the business layer was invoked or blocked at the right moment**.

## 1. Four failure boundaries in a request

A Servlet request typically passes through servlet filters, the security filter chain, Spring MVC dispatchers, and only then the controller/service:

```mermaid
flowchart TD
    A[HTTP Request] --> B[FilterChainProxy and custom filters]
    B --> C{Authentication valid?}
    C -- No --> D[401 - AuthenticationEntryPoint]
    C -- Yes --> E{Has matching authority?}
    E -- No --> F[403 - AccessDeniedHandler]
    E -- Yes --> G[DispatcherServlet]
    G --> H{Request parsed successfully?}
    H -- No --> I[400 - MVC error handling]
    H -- Yes --> J[Controller]
    J --> K[Service]
    K --> L{Business logic succeeded?}
    L -- No --> M[4xx/5xx per business exception]
    L -- Yes --> N[2xx]
```

The diagram illustrates the general order. Exact status codes depend on `AuthenticationEntryPoint`, `AccessDeniedHandler`, CSRF, `HandlerExceptionResolver`, and application configuration.

| Error source | Example | Common handling location | Was the service called? |
| --- | --- | --- | --- |
| **Authentication filter** | Missing/wrong API key; invalid bearer token | `AuthenticationEntryPoint`, failure handler | **No**, when the filter chain stops cleanly |
| **Authorization filter** | Authenticated yet lacking `SCOPE_orders.write` | `ExceptionTranslationFilter` → `AccessDeniedHandler` | **No**, when blocked before the controller |
| **Spring MVC** | Malformed JSON, missing required payload fields | `HandlerExceptionResolver` / MVC exception handling | Usually **not yet**, if handler method has not run |
| **Controller/service** | Out of stock, business conflict | `@RestControllerAdvice`, `@ExceptionHandler` | **Possibly yes**, verify interactions |
| **System error** | Unhandled NullPointerException | Server/application global error handling | Depends on when failure occurred |

Key takeaway: the same status code does not prove the same cause. For instance, `403` can come from missing CSRF, missing authority, or a controller explicitly returning `ResponseEntity.status(403)`.

## 2. Who catches the exception: ExceptionTranslationFilter or ControllerAdvice?

In Spring Security Servlet, `ExceptionTranslationFilter` handles `AuthenticationException` and `AccessDeniedException` thrown by **the filter chain segment running after it**.

- When unauthenticated, Spring Security typically invokes `AuthenticationEntryPoint` to initiate authentication or return an appropriate error.
- When authenticated yet lacking permission, Spring Security typically invokes `AccessDeniedHandler` to return `403`.
- Built-in authentication filters may handle authentication failures directly inside the filter via their own failure handlers.

Conversely, `@RestControllerAdvice` belongs to **Spring MVC exception resolution**. It handles exceptions thrown along the MVC call path, not as a default catch-all for servlet filters running before `DispatcherServlet`.

A custom filter registered before `ExceptionTranslationFilter` that throws `BadCredentialsException` **before calling** `chain.doFilter(...)` will not automatically be caught by the downstream `ExceptionTranslationFilter`. The filter must handle authentication failures itself or be wired into a mechanism designed to translate exceptions.

**Dangerous bug to avoid:**

```java
try {
    filterChain.doFilter(request, response);
} catch (Exception error) {
    response.setStatus(401); // WRONG: swallows MVC and business errors too.
}
```

This snippet can turn `StockUnavailableException`, database failures, or programming bugs after the service ran into `401`. Externally, clients think credentials failed while the system hides the real error source.

## 3. Sample application and expectations matrix

Suppose `POST /api/orders` uses a custom `X-API-Key` header for clients authorized to create orders. This is a **test-mocked mechanism**, not a recommendation to secure production API keys with hardcoded strings.

| Input | Expected HTTP | `OrderService.create(...)` |
| --- | --- | --- |
| Missing API key | 401 | Not called |
| Wrong API key | 401 | Not called |
| API key with read scope only | 403 | Not called |
| Key with write scope but malformed JSON | 400 | Not called |
| Key with write scope, service reports out of stock | 409 | **Called once** |
| Key with write scope, service succeeds | 201 | **Called once** |

Two test keys:

- `test-write-key` → `SCOPE_orders.write`.
- `test-read-key` → `SCOPE_orders.read`.

In production, use secure API key verification, secret storage, revocation, rotation, and accurate authority mapping. Never use test keys in real systems.

### Controller and business contract

```java
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

record CreateOrderRequest(String sku, int quantity) {}
record OrderReceipt(String id) {}

interface OrderService {
    OrderReceipt create(String sku, int quantity);
}

@RestController
@RequestMapping("/api/orders")
class OrderController {
    private final OrderService orders;

    OrderController(OrderService orders) {
        this.orders = orders;
    }

    @PostMapping
    ResponseEntity<OrderReceipt> create(@RequestBody CreateOrderRequest input) {
        OrderReceipt receipt = orders.create(input.sku(), input.quantity());
        return ResponseEntity.status(HttpStatus.CREATED).body(receipt);
    }
}
```

A request invokes `OrderService.create` only after passing the security chain and Spring MVC body parsing. We mock the service in integration tests to verify that boundary.

## 4. Separating business exceptions with @RestControllerAdvice

An out-of-stock case is a **business** error, not an authentication error:

```java
final class StockUnavailableException extends RuntimeException {
    StockUnavailableException(String message) {
        super(message);
    }
}
```

```java
import java.util.Map;
import org.springframework.http.*;
import org.springframework.web.bind.annotation.*;

@RestControllerAdvice
class OrderApiAdvice {

    @ExceptionHandler(StockUnavailableException.class)
    ResponseEntity<Map<String, String>> handleStockUnavailable(
            StockUnavailableException error) {
        return ResponseEntity.status(HttpStatus.CONFLICT)
            .body(Map.of(
                "code", "STOCK_UNAVAILABLE",
                "message", "Requested item is unavailable"
            ));
    }
}
```

In the `409` case, the service was already invoked and threw `StockUnavailableException`. MVC then catches the exception and converts it via the advice. Thus the right test condition is **HTTP 409 + expected error code + service called once**.

Never write an overly broad `@ExceptionHandler(Exception.class)` turning every error into `401` or `200`. A catch-all handler can mask `AccessDeniedException`, `AuthenticationException`, and programming errors unless carefully designed.

## 5. Custom filter authenticating or stopping the chain

A custom authentication filter must cleanly separate two branches:

1. **Invalid header**: call `AuthenticationEntryPoint`, return the error response, and **return**—never invoke `FilterChain.doFilter`.
2. **Valid header**: create an authenticated `Authentication` with authorities, place it into `SecurityContext`, and let the request proceed to authorization and MVC.

Example `OncePerRequestFilter` for studying testing techniques:

```java
import java.io.IOException;
import java.util.List;
import jakarta.servlet.*;
import jakarta.servlet.http.*;

import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.*;
import org.springframework.security.web.AuthenticationEntryPoint;
import org.springframework.web.filter.OncePerRequestFilter;

final class DemoApiKeyFilter extends OncePerRequestFilter {
    private final AuthenticationEntryPoint entryPoint;

    DemoApiKeyFilter(AuthenticationEntryPoint entryPoint) {
        this.entryPoint = entryPoint;
    }

    @Override
    protected boolean shouldNotFilter(HttpServletRequest request) {
        return !("POST".equals(request.getMethod())
            && "/api/orders".equals(request.getServletPath()));
    }

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain) throws ServletException, IOException {

        String supplied = request.getHeader("X-API-Key");
        String authority = switch (supplied == null ? "" : supplied) {
            case "test-write-key" -> "SCOPE_orders.write";
            case "test-read-key"  -> "SCOPE_orders.read";
            default -> null;
        };

        if (authority == null) {
            SecurityContextHolder.clearContext();
            entryPoint.commence(request, response,
                new BadCredentialsException("Invalid or missing API key"));
            return; // IMPORTANT: controller has not been called.
        }

        Authentication authentication =
            UsernamePasswordAuthenticationToken.authenticated(
                "demo-client", null,
                List.of(new SimpleGrantedAuthority(authority)));

        SecurityContext context = SecurityContextHolder.createEmptyContext();
        context.setAuthentication(authentication);
        SecurityContextHolder.setContext(context);

        try {
            chain.doFilter(request, response);
        } finally {
            SecurityContextHolder.clearContext();
        }
    }
}
```

**Reading piece by piece:**

- `shouldNotFilter` scopes the filter strictly to `POST /api/orders`. If an app has a servlet context path or special routing, use a matcher reflecting actual paths.
- When the key is invalid, the filter invokes the entry point **before** entering the controller and immediately `return`s.
- When valid, `Authentication` carries the corresponding authority for `AuthorizationFilter` to check. Headers are never accepted unverified.
- `SecurityContextHolder.createEmptyContext()` builds a fresh context; do not mutate a context object that could be shared across requests.
- `finally` clears the Servlet request's ThreadLocal context.
- **Do not catch all exceptions after `chain.doFilter`**. Business errors must preserve their true origin.

In production, replace the `switch` branch with a proper credential verification store (such as secure hashing/lookup) with clear grant and revocation policies. This code only illustrates testing authentication vs. business boundaries, not a complete production API-key guide.

## 6. Configuring the filter in Spring Security

Place the custom filter in the Spring Security chain before the username/password filter, using a consistent entry point for missing/invalid API keys:

```java
import org.springframework.context.annotation.*;
import org.springframework.http.*;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.*;
import org.springframework.security.web.authentication.*;

@Configuration
class DemoApiSecurity {

    @Bean
    SecurityFilterChain apiFilterChain(HttpSecurity http) throws Exception {
        AuthenticationEntryPoint unauthorized =
            new HttpStatusEntryPoint(HttpStatus.UNAUTHORIZED);

        return http
            .securityMatcher("/api/**")
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.POST, "/api/orders")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().denyAll())
            .exceptionHandling(errors ->
                errors.authenticationEntryPoint(unauthorized))
            .addFilterBefore(
                new DemoApiKeyFilter(unauthorized),
                UsernamePasswordAuthenticationFilter.class)
            .build();
    }
}
```

Note the imports: `AuthenticationEntryPoint` is in `org.springframework.security.web`, while `HttpStatusEntryPoint` and `UsernamePasswordAuthenticationFilter` are in `org.springframework.security.web.authentication`.

Primary execution path:

```text
POST /api/orders
  -> Spring Security FilterChainProxy
       -> DemoApiKeyFilter
            missing/wrong key -> EntryPoint -> 401 -> return
            valid key -> SecurityContext -> continue
       -> ExceptionTranslationFilter / AuthorizationFilter
            missing SCOPE_orders.write -> 403
            sufficient scope -> DispatcherServlet
  -> MVC JSON binding
       malformed JSON -> 400
       valid JSON -> OrderController -> OrderService
            StockUnavailableException -> OrderApiAdvice -> 409
            success -> 201
```

In Spring Security 6, `AuthorizationFilter` typically runs after `ExceptionTranslationFilter`; authorization exceptions thrown downstream can be caught by the translation filter. However, `DemoApiKeyFilter` placed **before** `UsernamePasswordAuthenticationFilter` also sits before `ExceptionTranslationFilter`, so it explicitly invokes the entry point when keys are invalid.

In this example, CSRF is disabled **strictly for a pure header-based stateless API that does not rely on browser auto-sent cookies/sessions**. If an application uses cookie logins or faces CSRF risks, never disable CSRF globally just to pass POST tests. When CSRF is enabled, a `403` can appear **before** authorization due to a missing CSRF token.

**Avoid double filter registration:** never combine `@Component` (causing container auto-registration of a `Filter`) with `addFilterBefore` adding it to Spring Security's chain. Double registration can cause duplicate execution or alter the order you are trying to test.

## 7. MockMvc: separating filter, authorization, MVC, and service errors

Use `@SpringBootTest` with `@AutoConfigureMockMvc` so the application context's real security filters run, mocking only the `OrderService` collaborator. The example below assumes the preceding classes are within the test application's component scan.

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

import static org.mockito.Mockito.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
class FilterVsBusinessFailureTest {

    private static final String VALID_JSON =
        "{\"sku\":\"BOOK-1\",\"quantity\":2}";

    @Autowired MockMvc mvc;
    @MockitoBean OrderService orderService;

    @Test
    void missingApiKey_returns401_andDoesNotCallBusiness() throws Exception {
        mvc.perform(post("/api/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content(VALID_JSON))
            .andExpect(status().isUnauthorized());

        verifyNoInteractions(orderService);
    }

    @Test
    void incorrectApiKey_returns401_andDoesNotCallBusiness() throws Exception {
        mvc.perform(post("/api/orders")
                .header("X-API-Key", "unknown-key")
                .contentType(MediaType.APPLICATION_JSON)
                .content(VALID_JSON))
            .andExpect(status().isUnauthorized());

        verifyNoInteractions(orderService);
    }

    @Test
    void readOnlyKey_returns403_andDoesNotCallBusiness() throws Exception {
        mvc.perform(post("/api/orders")
                .header("X-API-Key", "test-read-key")
                .contentType(MediaType.APPLICATION_JSON)
                .content(VALID_JSON))
            .andExpect(status().isForbidden());

        verifyNoInteractions(orderService);
    }

    @Test
    void malformedJson_returns400_beforeService() throws Exception {
        mvc.perform(post("/api/orders")
                .header("X-API-Key", "test-write-key")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{not-valid-json"))
            .andExpect(status().isBadRequest());

        verifyNoInteractions(orderService);
    }

    @Test
    void businessException_returns409_afterServiceCall() throws Exception {
        when(orderService.create("BOOK-1", 2))
            .thenThrow(new StockUnavailableException("No stock"));

        mvc.perform(post("/api/orders")
                .header("X-API-Key", "test-write-key")
                .contentType(MediaType.APPLICATION_JSON)
                .content(VALID_JSON))
            .andExpect(status().isConflict())
            .andExpect(jsonPath("$.code").value("STOCK_UNAVAILABLE"));

        verify(orderService, times(1)).create("BOOK-1", 2);
        verifyNoMoreInteractions(orderService);
    }

    @Test
    void successfulOrder_returns201_andCallsServiceOnce() throws Exception {
        when(orderService.create("BOOK-1", 2))
            .thenReturn(new OrderReceipt("order-100"));

        mvc.perform(post("/api/orders")
                .header("X-API-Key", "test-write-key")
                .contentType(MediaType.APPLICATION_JSON)
                .content(VALID_JSON))
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.id").value("order-100"));

        verify(orderService, times(1)).create("BOOK-1", 2);
        verifyNoMoreInteractions(orderService);
    }
}
```

`@MockitoBean` is available from Spring Framework 6.2+ / Spring Boot 3.4+. If using an older Spring Boot version, choose the matching mock-bean annotation for that version. Mocks in Spring Test are typically reset between test methods; if you customize reset behavior, ensure prior interactions do not pollute `verifyNoInteractions`.

## 8. Explaining the matrix: 401/403 is not the same as 400/409

| Test | Authentication | Authorization | MVC binding | Service | Expected |
| --- | --- | --- | --- | --- | --- |
| Missing key | Blocks | Not reached | Not run | Not called | 401 |
| Wrong key | Blocks | Not reached | Not run | Not called | 401 |
| Read-only key | Allows | Blocks | Not run | Not called | 403 |
| Write key + bad JSON | Allows | Allows | Parse error | Not called | 400 |
| Write key + out of stock | Allows | Allows | Valid | **Called then throws** | 409 |
| Write key + success | Allows | Allows | Valid | **Called and succeeds** | 201 |

Independent checkpoints:

- **HTTP status**: proves the client receives responses matching the API contract.
- **Service interaction**: proves whether the request was blocked before business logic or entered it.
- **Error code/body**: distinguishes specific business failures from other errors sharing the same status.
- **Authentication/authority**: verifies the filter and security chain routed the request into the right branch.

The `malformedJson_returns400_beforeService` test can still pass even if authorization were broken while MVC kept returning 400 for bad JSON. Therefore, `400` tests **cannot substitute** for authentication/authorization tests.

## 9. Why verifyNoInteractions is stronger than a status assertion

An error code returned at the end of a request does not rule out that the service already ran earlier:

```java
mvc.perform(/* request that should be blocked */)
    .andExpect(status().isForbidden());

verifyNoInteractions(orderService);
```

This checks both **HTTP output** and **request blocking depth**. If a controller accidentally calls `orderService.create(...)` before returning `403`, Mockito fails the test.

If only **one write operation** must be prevented while reads are allowed, you can use:

```java
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

verify(orderService, never()).create(anyString(), anyInt());
```

Avoid overly narrow checks like `verify(orderService, never()).create("BOOK-1", 2)` when the service could be called with other arguments. When the requirement is creating **zero orders**, `verifyNoInteractions` or matchers covering all inputs are better.

Do not claim a mock at the service layer proves every other database or message broker stayed untouched. If the app has other write paths bypassing the mock, verify the appropriate repository or downstream publisher too.

## 10. Filter unit tests: did the chain actually stop?

Alongside MockMvc integration tests, test `FilterChain.doFilter` directly with a mock. This confirms **the filter itself stops** rather than some downstream component accidentally returning 401:

```java
import jakarta.servlet.FilterChain;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;
import org.springframework.mock.web.*;
import org.springframework.security.web.authentication.HttpStatusEntryPoint;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.*;

class DemoApiKeyFilterUnitTest {

    @Test
    void missingKeyDoesNotInvokeDownstreamChain() throws Exception {
        DemoApiKeyFilter filter = new DemoApiKeyFilter(
            new HttpStatusEntryPoint(HttpStatus.UNAUTHORIZED));

        MockHttpServletRequest request =
            new MockHttpServletRequest("POST", "/api/orders");
        request.setServletPath("/api/orders");
        MockHttpServletResponse response = new MockHttpServletResponse();
        FilterChain chain = mock(FilterChain.class);

        filter.doFilter(request, response, chain);

        assertEquals(401, response.getStatus());
        verifyNoInteractions(chain);
    }

    @Test
    void validKeyCallsDownstreamOnce() throws Exception {
        DemoApiKeyFilter filter = new DemoApiKeyFilter(
            new HttpStatusEntryPoint(HttpStatus.UNAUTHORIZED));

        MockHttpServletRequest request =
            new MockHttpServletRequest("POST", "/api/orders");
        request.setServletPath("/api/orders");
        request.addHeader("X-API-Key", "test-write-key");
        MockHttpServletResponse response = new MockHttpServletResponse();
        FilterChain chain = mock(FilterChain.class);

        filter.doFilter(request, response, chain);

        verify(chain, times(1)).doFilter(request, response);
    }
}
```

These two low-level tests verify the filter **stops properly** and **forwards properly**. Yet they do not execute `AuthorizationFilter`, controllers, or services, so they **must not** replace the full MockMvc test suite.

## 11. MVC input errors differ from filter authentication errors

Example testing both **wrong key and malformed JSON** simultaneously:

```java
@Test
void badKeyWinsOverMalformedBodyBecauseFilterRunsFirst()
        throws Exception {
    mvc.perform(post("/api/orders")
            .header("X-API-Key", "wrong-key")
            .contentType(MediaType.APPLICATION_JSON)
            .content("{invalid-json"))
        .andExpect(status().isUnauthorized());

    verifyNoInteractions(orderService);
}
```

With the sample chain, the filter halts the request **before** `DispatcherServlet` parses JSON. Thus the outcome is 401 rather than 400. Substituting `test-write-key` lets the request pass the filter and fail at MVC binding, producing 400.

Testing this pair checks **execution order**, not just final status values.

A default MVC exception like `HttpMessageNotReadableException` is typically converted to 400 by Spring MVC. By contrast, a custom exception thrown inside a filter **before `DispatcherServlet`** does not automatically flow through `@ControllerAdvice`.

## 12. Watch out for 500s and exceptions unhandled by MVC

When a service throws a `NullPointerException` or unexpected exception without a matching `@ExceptionHandler`, a real HTTP server typically returns 5xx via global error handling.

However, under some `MockMvc` configurations, an exception unresolved by `HandlerExceptionResolver` may be **thrown straight out of `mvc.perform(...)`** instead of turning into a 500 response that tests can assert with `status().isInternalServerError()`.

Therefore:

- For business errors handled by `OrderApiAdvice`, explicitly assert 409 and the error code.
- For unhandled system errors, do not assume MockMvc always returns 500; inspect real behavior or configure an explicit error handler.
- For filter errors, assert 401/403 only when the filter, entry point, or access-denied handler is configured to translate errors into those statuses.
- Never write a blanket handler converting every exception into credential errors.

Spring Security's authentication filters can handle failures themselves (for example via `AuthenticationFailureHandler`); verify the exact mechanism rather than assuming every `AuthenticationException` is caught by `ExceptionTranslationFilter`.

## 13. Servlet container filters vs. Spring Security filters

There are two places a filter can be registered:

1. **Servlet container:** `@WebFilter`, `FilterRegistrationBean`, or an auto-registered `Filter` bean. Such a filter can run outside your intended position in Spring Security.
2. **Spring Security:** `HttpSecurity.addFilterBefore`, `addFilterAfter`, or `addFilterAt`, residing inside the `FilterChainProxy` selected by `SecurityFilterChain`.

If a filter is both registered by the container and added to the security chain, it can run twice or make exception-handling order unpredictable.

To test the real security chain, use `@SpringBootTest + @AutoConfigureMockMvc` with filters enabled. Two setups can invalidate tests:

- `MockMvcBuilders.standaloneSetup(controller)` without adding security filters or `springSecurity()`.
- `@AutoConfigureMockMvc(addFilters = false)`, which skips filters so authentication/authorization tests never traverse what they need to verify.

If an application has **multiple `SecurityFilterChain` beans**, check `securityMatcher` and `@Order`. A request routed to a different chain may return 401/403 from elsewhere rather than the filter under test.

## 14. Method security is a separate boundary from web authorization

An application may use `@PreAuthorize` on a service:

```java
@PreAuthorize("hasAuthority('SCOPE_orders.write')")
public OrderReceipt create(String sku, int quantity) {
    return repository.save(...);
}
```

In this case, the controller may **have already invoked the service proxy** before `@PreAuthorize` blocks the method body. If `verifyNoInteractions` is placed on the wrong layer's mock or proxy, assertions may misrepresent whether "write business logic ran or not".

Verify the side-effect collaborator **inside** the protected method, such as `OrderRepository.save(...)` or an event publisher. That proves the method body did not write data when lacking permission.

A complete test model covers two groups:

- **HTTP security:** does the filter let the request reach the controller? Assert 401/403 and zero service calls when blocked before the controller.
- **Method security:** is the proxy call blocked before the method body runs? Assert security exceptions and zero calls to collaborators inside the method.

In Reactive, methods returning `Mono`/`Flux` must keep side effects inside the pipeline so they execute only on subscription; direct method security is usually tested via `StepVerifier` and `AccessDeniedException`, not HTTP status codes.

## 15. WebFlux comparison: WebFilter and WebTestClient

Reactive apps use `WebFilter` and `SecurityWebFilterChain` instead of Servlet `OncePerRequestFilter` and `HttpSecurity`.

Example standalone `WebFilter` validating a **request data** header, returning 400 when missing:

```java
import org.springframework.http.HttpStatus;
import org.springframework.web.server.*;
import reactor.core.publisher.Mono;

final class RequestTraceWebFilter implements WebFilter {
    @Override
    public Mono<Void> filter(
            ServerWebExchange exchange, WebFilterChain chain) {
        String trace = exchange.getRequest()
            .getHeaders().getFirst("X-Request-Trace");

        if (trace == null || trace.isBlank()) {
            exchange.getResponse().setStatusCode(HttpStatus.BAD_REQUEST);
            return exchange.getResponse().setComplete();
        }
        return chain.filter(exchange);
    }
}
```

This is **not** an authentication filter; it only validates request data. For custom Reactive authentication, use `ReactiveAuthenticationManager`, `AuthenticationWebFilter`, `ServerAuthenticationEntryPoint`, or equivalent mechanisms, storing identity in Reactor's security context instead of arbitrary ThreadLocals.

Example test skeleton when this filter is attached to a mock WebFlux application context:

```java
// webTestClient is bound to the app containing RequestTraceWebFilter.
// orderService is a mock at the exact business boundary.
webTestClient.post()
    .uri("/api/orders")
    .bodyValue(new CreateOrderRequest("BOOK-1", 2))
    .exchange()
    .expectStatus().isBadRequest();

verifyNoInteractions(orderService);
```

To prove a `403` authorization failure in WebFlux, let the request **pass the header-checking filter first**, then mock the principal via `mockUser()` / `mockJwt()` or send real credentials. If the request lacks the header and gets 400 first, that is not an authorization test.

## 16. Mutation testing matrix: do your tests actually catch bugs?

On a temporary practice branch (reverting after each trial), introduce these mutations:

| Intentional mutation | Which test must fail? | Reason |
| --- | --- | --- |
| Omit `return` after entry point sends 401 | Filter unit test and/or service interaction | Request could slip through despite being rejected |
| Grant write scope to `test-read-key` | Read-only 403 case | Under-privileged caller was allowed |
| Remove `hasAuthority("SCOPE_orders.write")` rule | 403 case | Authorization check missing |
| Turn `StockUnavailableException` into 401 | 409 case | Service error misclassified as credential failure |
| Controller returns 201 without calling service | Success case with `verify(..., times(1))` | Status alone does not prove business execution |
| Remove custom filter from chain | Missing-key 401 case | Assigned authentication mechanism no longer checks |
| Send wrong key with malformed JSON | Filter-precedence 401 case | Proves filter runs before MVC |
| Enable CSRF and omit CSRF token on POST | 403 case may be CSRF | Avoid mistaking CSRF for missing authority |

The goal is verifying **cause** and **effect**, not merely maximizing assertion counts. A `403` test still passing after removing an authorization rule might be getting blocked by CSRF or another chain; investigate rather than assuming security is intact.

## 17. Practice exercise and completion criteria

Extend the example to `POST /api/refunds`, requiring `SCOPE_refunds.write`. Service `RefundService.issueRefund(orderId)` may throw `RefundAlreadyProcessedException` when a refund was already processed. Build the following cases:

1. Missing credentials → 401; custom filter does not call chain and `RefundService` has zero interactions.
2. Wrong credentials → 401; response leaks no key values or secrets.
3. Valid credentials lacking write scope → 403; service is not called.
4. Authorized credentials with malformed JSON body → 400; service is not called.
5. Authorized credentials and already-processed refund → 409; service called **once**; advice returns business error code.
6. Authorized credentials and successful refund → response matches contract, service called once.
7. Throw an exception directly in the custom filter; explain why `@RestControllerAdvice` is not the default error handler here.
8. With WebFlux, try `WebFilter`, `WebTestClient`, `SecurityWebFilterChain`, and a mock collaborator, then contrast the meanings of 400/401/403 statuses.

**Completion criteria:** clearly pinpoint whether a request stopped at the **authentication filter**, **authorization filter**, **MVC binding**, or **business service**; choose `AuthenticationEntryPoint`, `AccessDeniedHandler`, `ExceptionTranslationFilter`, or `@RestControllerAdvice` appropriately; combine HTTP assertions with Mockito interaction checks; and never turn business exceptions into authentication errors.

### References

- [Spring Security — Servlet Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html): `FilterChainProxy`, filter ordering, and `ExceptionTranslationFilter`.
- [Spring Security — Servlet Authentication Architecture](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html): `Authentication`, `SecurityContext`, entry points, and authentication filters.
- [Spring Security — Servlet MockMvc Testing](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/index.html): integrating security filters and request post-processors.
- [Spring Framework — Exception Handling in Spring MVC](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-exceptionhandler.html): `@ExceptionHandler` and `@ControllerAdvice`.
- [Spring Security — Reactive WebFlux Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/index.html): `WebTestClient` and Reactive security testing tools.
