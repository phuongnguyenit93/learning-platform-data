# Checking Protection Scope for ERROR, FORWARD, and ASYNC Dispatches

> **Chapter:** Applied Security Architecture  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — applying HTTP and browser defenses in Spring Security, from CSRF, CORS, security headers, CSP, and HSTS to HTTP firewall and session protection. Learners configure Servlet and Reactive, test web attack scenarios, and diagnose deployment conflicts.  
> **Problem:** On Servlet, a single HTTP request can traverse `REQUEST`, `ERROR`, `FORWARD`, or `ASYNC` dispatches. If Spring Security is registered or its matchers are configured poorly, an error page can turn a 404 into a 302; a forward to an admin controller can bypass authorization; and an async response can lose `SecurityContext`.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish `jakarta.servlet.DispatcherType` values: `REQUEST`, `ERROR`, `FORWARD`, `ASYNC`, and `INCLUDE`.
2. Describe **two independent gates**: whether the Servlet container invokes security filters for that dispatcher type, and which security chain/authorization rule is selected when it does.
3. Explain why an original 404/500 error can turn into a 302 redirect or 403 when an error dispatches to `/error`.
4. Explain why an overly broad `dispatcherTypeMatchers(FORWARD).permitAll()` can bypass authorization boundaries.
5. Design exceptions scoped by both dispatcher type **and target URL**, instead of permitting all `ERROR`/`FORWARD`/`ASYNC`.
6. Understand Servlet async redispatch, `Callable`, `DeferredResult`, `SecurityContextHolder`, and context propagation across executors.
7. Distinguish `OncePerRequestFilter` dispatch skipping from Servlet filter registration.
8. Connect CSRF, CORS, HTTP firewall, security headers, CSP/HSTS, and sessions with dispatch phases.
9. Write MockMvc and live HTTP integration tests for dispatches and responses; distinguish what a mock test does not prove.
10. Understand that WebFlux uses Reactor Context and WebFilters, and **has no Servlet `DispatcherType`**.

## 2. What Does `DispatcherType` Describe?

The Servlet API lets the server transfer requests across internal components without the browser sending a new HTTP request. `HttpServletRequest.getDispatcherType()` reports the current processing phase.

| Value | When it occurs | Example |
|---|---|---|
| `REQUEST` | Servlet container receives the initial HTTP request | `GET /account`, `POST /api/orders` |
| `ERROR` | Container dispatches to a configured error page/handler | Handler produces 404/500 then dispatches to `/error` |
| `FORWARD` | Servlet or MVC internally forwards to another resource | `RequestDispatcher.forward(...)`, `forward:/admin/report`, or forwarding to a JSP |
| `ASYNC` | Servlet async processing triggers a redispatch | `Callable`/`DeferredResult` completes and returns to MVC |
| `INCLUDE` | Container includes output of another Servlet/JSP | JSP or Servlet `RequestDispatcher.include(...)` |

Core notes:

- **`FORWARD` is not an HTTP reverse proxy forward.** Headers like `Forwarded` or `X-Forwarded-Proto` do not turn a request into `DispatcherType.FORWARD`.
- **`ASYNC` is not every asynchronous operation.** An `@Async` service or a `CompletableFuture` running on another thread does not automatically turn an HTTP request into a Servlet ASYNC redispatch.
- **`ERROR` does not happen on every 404/500.** A controller can return `ResponseEntity.notFound()` or `@ControllerAdvice` can handle errors directly without a container error dispatch.
- **`INCLUDE` has its own semantics.** Do not blindly grant it the same authorization exceptions as `FORWARD`.

### 2.1. Sample Flows

```mermaid
flowchart TD
    A["HTTP request from client"] --> B["Servlet REQUEST"]
    B --> C{"How does handler respond?"}
    C -- "Returns response" --> D["Complete"]
    C -- "Internal forward" --> E["Servlet FORWARD"]
    E --> D
    C -- "Servlet async" --> F["Callable / DeferredResult / AsyncContext"]
    F --> G["ASYNC redispatch (when present)"]
    G --> D
    C -- "Error dispatched by container" --> H["Servlet ERROR → /error"]
    H --> D
```

This diagram is illustrative and does not claim every request visits these branches or triggers exactly one redispatch. Containers, MVC exception resolvers, framework versions, and response commits affect the real path.

## 3. Two Independent Gates Decide Whether Security Protects a Dispatch

**First gate: Filter registration in the Servlet container.** `DelegatingFilterProxy` must be mapped to the current dispatcher type. If the container does not invoke the filter for `FORWARD`, Spring Security DSL `FORWARD` rules never execute during that phase.

**Second gate: Spring Security chain/rule matching.** When the proxy is invoked, `FilterChainProxy` uses matchers to select the first matching `SecurityFilterChain`. Filters inside that chain and `AuthorizationFilter` then enforce policies on the request.

```mermaid
flowchart TD
    A["REQUEST / ERROR / FORWARD / ASYNC"] --> B{"Does container invoke security filter for this dispatch?"}
    B -- "No" --> N["Skips Spring Security chain during this dispatch"]
    B -- "Yes" --> P["DelegatingFilterProxy → FilterChainProxy"]
    P --> FW{"Permitted by HttpFirewall?"}
    FW -- "No" --> R["Request rejected before chain"]
    FW -- "Yes" --> CH{"First matching SecurityFilterChain?"}
    CH -- "No" --> N2["No chain security filters"]
    CH -- "Yes" --> F["Chain filters: headers, CORS, CSRF, auth..."]
    F --> AU{"Reaches AuthorizationFilter?"}
    AU -- "Yes" --> RULE["dispatcherTypeMatchers / requestMatchers / anyRequest"]
    AU -- "Blocked by earlier filter" --> STOP["Early response"]
    RULE --> OUT["Allow / access denied / entry point"]
```

Adding `dispatcherTypeMatchers(DispatcherType.ERROR).permitAll()` affects **only the second gate**; it does not register the filter at the first gate.

### 3.1. Three Ordering Layers That Cannot Substitute for Each Other

| Layer | API / configuration | Purpose |
|---|---|---|
| Container filter mapping | Security proxy dispatcher types | Should the proxy run during the current dispatch phase? |
| Security chain selection | `@Order` + `securityMatcher` | Which chain runs once the proxy is invoked? |
| Authorization | `dispatcherTypeMatchers`, `requestMatchers`, `anyRequest` | What permissions apply if the request reaches `AuthorizationFilter`? |

The order of **security filters** inside a chain is yet another dimension. CORS, CSRF, or authentication can block requests before `AuthorizationFilter`; thus `permitAll()` never skips those layers.

## 4. Registering Dispatcher Types for Spring Security Servlet

In Spring Boot Servlet apps using auto-registration, you can configure:

```properties
# Illustrative when Spring Security also needs to see FORWARD.
spring.security.filter.dispatcher-types=REQUEST,ASYNC,ERROR,FORWARD
```

Notes:

- This is **Servlet filter registration config**, not the `authorizeHttpRequests` DSL.
- Check defaults and binding against your Spring Boot version and actual filter registration mechanism. If your app uses `web.xml`, `FilterRegistrationBean`, or a custom Servlet initializer, that mechanism's dispatcher mapping governs execution.
- Adding `FORWARD` can cause security filters to run in phases they previously skipped, affecting view rendering and authorization.
- Adding `ASYNC` to registration does not automatically make custom filters propagate `SecurityContext`.
- If the app already auto-registers `DelegatingFilterProxy`, never add another filter registration just to experiment: duplicate registration can run security filters twice.

Never read `dispatcherTypeMatchers(...)` and assume container registration matches. Inspect container mappings and observe actual dispatches.

### 4.1. Checklist by Dispatch Type

| Type | What to verify | Representative test |
|---|---|---|
| REQUEST | Does the security proxy guard HTTP entry points? | Anonymous cannot access private routes |
| ERROR | Does the error page suffer auth redirect/403 or lose headers? | 404/500 is not unintentionally masked |
| FORWARD | Is the forward target authorized properly? | Public forward does not leak admin data |
| ASYNC | Are context and authorities intact on redispatch? | `Callable` completes without a 302 login redirect |
| INCLUDE | Does an include target need its own protection? | Embedded content does not expose sensitive resources |

## 5. ERROR Dispatches Can Alter the Original Error Response

Suppose anonymous `GET /missing-page` is permitted by the app yet has no handler:

1. The `REQUEST` phase passes through the matching security chain.
2. The controller/handler/container concludes 404.
3. The container dispatches to `/error` with `DispatcherType.ERROR`.
4. If the proxy is mapped to `ERROR`, matchers inspect the **error dispatch target URL**.
5. If `/error` hits the browser fallback's `anyRequest().authenticated()`, an anonymous caller receives a 302 login redirect instead of 404.

```mermaid
sequenceDiagram
    actor Client
    participant Container
    participant Security as Spring Security
    participant Handler
    participant Error as /error
    Client->>Container: GET /missing-page
    Container->>Security: REQUEST /missing-page
    Security->>Handler: Allow processing
    Handler-->>Container: Not found → 404
    Container->>Security: ERROR /error (if registered)
    alt Scoped ERROR permit present
      Security->>Error: Allow error rendering
      Error-->>Client: 404 + error response
    else Caught by login-requiring fallback
      Security-->>Client: 302 Location /login
    end
```

**Not every error triggers an ERROR dispatch.** MVC can return 404, 400, or 500 directly; an already-committed response prevents error handlers from altering headers/status normally. Log each phase and verify container behavior.

### 5.1. Attributes That Aid Diagnosis

The Servlet API typically exposes:

```java
Object originalUri = request.getAttribute(
    RequestDispatcher.ERROR_REQUEST_URI);
Object originalStatus = request.getAttribute(
    RequestDispatcher.ERROR_STATUS_CODE);
Object error = request.getAttribute(
    RequestDispatcher.ERROR_EXCEPTION);
```

Imports: `jakarta.servlet.RequestDispatcher` and `jakarta.servlet.http.HttpServletRequest`.

Use these attributes to inspect the original request, never to return stack traces or filesystem paths to clients. Error pages should emit minimal information and a correlation ID. Never treat an error attribute as proof of authorization to another resource.

### 5.2. Overly Broad ERROR Exemptions

A common configuration:

```java
.authorizeHttpRequests(auth -> auth
    .dispatcherTypeMatchers(DispatcherType.ERROR).permitAll()
    .anyRequest().authenticated())
```

This can be acceptable if **every ERROR dispatch target has been audited as safe**. However, if an error dispatch can target a sensitive controller, permitting all `ERROR` dispatches globally is overly broad.

A tighter design: permit **only `ERROR` dispatches targeting a controlled error endpoint** such as `/error`, leaving sensitive URLs protected by role rules.

## 6. FORWARD Dispatches Can Bypass Authorization Boundaries

Suppose a public controller forwards to an admin handler:

```java
@Controller
class PreviewController {
    @GetMapping("/preview")
    String preview() {
        return "forward:/admin/report";
    }
}
```

If `/preview` is public while `/admin/report` requires ADMIN, two risks arise:

- The container **does not map** security filters to `FORWARD`, so the target is not re-checked by the HTTP security chain during that phase.
- Filters are mapped to `FORWARD`, yet authorization places `dispatcherTypeMatchers(FORWARD).permitAll()` **ahead of** the `/admin/**` rule. The target is permitted simply because it arrived via forward.

```mermaid
flowchart TD
    A["REQUEST GET /preview, public"] --> B["forward:/admin/report"]
    B --> C{"Filter registration includes FORWARD?"}
    C -- "No" --> X["No HTTP chain check on target dispatch"]
    C -- "Yes" --> D{"Authorization rule for FORWARD?"}
    D -- "Global permitAll" --> Y["Risk of bypassing /admin/** role"]
    D -- "Target /admin/** requires ADMIN" --> Z["Correct: denies USER or anonymous"]
```

**Internal `FORWARD` does not mean safe `FORWARD`.** Clients cannot directly choose `DispatcherType`, yet a public endpoint, library, or app bug can forward to a higher-privilege resource.

### 6.1. JSP Views Differ from Sensitive Controllers

An authorized controller may forward to `/WEB-INF/views/profile.jsp` to render a view. When security filters are mapped to `FORWARD`, authorization may need an exception **scoped strictly to view paths** so view rendering isn't blocked unnecessarily.

By contrast, forwarding to `/admin/report` hits **a business endpoint**; it must never be allowed simply because the dispatcher type is `FORWARD`. Enforce rules on the target URL and reinforce with method/service authorization where resource permissions apply.

### 6.2. FORWARD and the Original URL

The Servlet API may expose `RequestDispatcher.FORWARD_REQUEST_URI` to inspect the original request. In the forward phase, the request path normally reflects **the target**, so matchers evaluate the target path. Headers like `X-Forwarded-For` or `X-Original-URL` from proxies are not Servlet forward attributes and must never be trusted merely because their name includes "forwarded."

## 7. ASYNC Dispatches, Callable, and SecurityContext

Servlet async allows a request to wait for results off the initial request thread. MVC example:

```java
@RestController
class SlowReportController {
    @GetMapping("/reports/slow")
    Callable<ResponseEntity<String>> slow() {
        return () -> ResponseEntity.ok("report-ready");
    }
}
```

Imports:

```java
import java.util.concurrent.Callable;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
```

A typical flow:

1. The `REQUEST` phase passes Spring Security and authorization.
2. MVC initiates Servlet async processing for the `Callable`.
3. Logic executes on an executor thread; context must propagate properly.
4. Once ready, the container can trigger an `ASYNC` dispatch so MVC completes the response.
5. Depending on filter registration and filter behavior, security filters may re-run or skip during this phase.

**Never assume a fixed filter invocation count.** Container, Spring Security version, and `OncePerRequestFilter` all influence execution.

### 7.1. Does Context Automatically Propagate Across Every Thread?

No. Servlet `SecurityContextHolder` is typically thread-bound; the framework provides MVC async integration such as `WebAsyncManagerIntegrationFilter` for MVC-managed `Callable` instances. That **does not** guarantee context propagates into:

- `CompletableFuture.supplyAsync(...)` on custom executors.
- Application-managed `DeferredResult` producers.
- `new Thread(...)` and scheduled jobs.
- Background work continuing after the request/session ends.

When needed, use controlled propagation such as `DelegatingSecurityContextExecutor` or equivalent wrappers, and test cleanup to prevent user context leakage across tasks.

### 7.2. Avoid Blanket `ASYNC permitAll`

A system may want to avoid re-authorizing when an async redispatch returns to **the same** target already authorized on `REQUEST`. Yet if an app uses `AsyncContext.dispatch("/admin/report")` to jump to a higher-privilege URL, an overly broad `dispatcherTypeMatchers(ASYNC).permitAll()` rule can skip target authorization.

Analyze target URIs, `SecurityContext` lifecycles, and trust boundaries. Never use `ASYNC permitAll` as a blanket fix for lost-context bugs.

### 7.3. Do Not Confuse Spring `@Async` with Servlet `ASYNC`

`@Async` only controls method execution on an executor; it does not establish an HTTP Servlet async lifecycle. Using `Callable`, `DeferredResult`, or `AsyncContext` can produce `DispatcherType.ASYNC`; verify with `request().asyncStarted()` and real container logs.

## 8. `OncePerRequestFilter` Does Not Guarantee Running Once Across Every Dispatch

Several Servlet security filters and custom filters extend `OncePerRequestFilter`. It implements request-marking, dispatch skipping, and nested-error handling; the class name does not mean it runs strictly once across the entire request lifecycle.

Example overrides in a **custom filter**:

```java
@Override
protected boolean shouldNotFilterAsyncDispatch() {
    return false;  // Gets a chance to handle ASYNC dispatch.
}

@Override
protected boolean shouldNotFilterErrorDispatch() {
    return false;  // Gets a chance to handle ERROR dispatch.
}
```

Additional conditions must also hold:

1. Servlet container filter mapping includes that dispatcher type.
2. The custom filter does not skip that phase in its own logic.
3. The active security proxy/chain contains the custom filter, and no earlier filter terminates the request.

Some containers perform a **nested ERROR dispatch** rather than an isolated ERROR dispatch; `OncePerRequestFilter` provides `doFilterNestedErrorDispatch(...)` for related cases. Never assume identical behavior across all containers.

**Warning:** When a custom `Filter` is both auto-registered globally and added via `HttpSecurity.addFilterBefore(...)`, it can run twice. Pick one registration scope and verify actual filter ordering.

## 9. Difference Between `securityMatcher` and `dispatcherTypeMatchers`

Suppose:

```text
@Order(1) API chain       : securityMatcher("/api/**")
@Order(2) Browser fallback: no securityMatcher restriction
```

A `REQUEST` to `/api/orders` enters the API chain. If a Servlet `ERROR` dispatch to `/error` occurs, that dispatch can enter the **browser fallback** because the current path is `/error`.

Consequences can include:

- A Bearer API error gets turned into a 302 by the browser form-login entry point.
- JSON error responses are handled by browser error policies.
- API CORS headers disappear from the final response; browsers report a CORS error despite an underlying 404/500.
- The browser chain's header writer adds CSP to the error response, which proves nothing about API authorization.
- An `ERROR` rule placed inside the API chain never triggers when the `ERROR` target no longer matches the API chain.

**Rule:** Inspect the path *at each dispatch phase*, not only the URL typed into the browser. `@Order` selects a chain by matcher; authorization rules run only inside the selected chain.

## 10. Configuring an Exception by Both Dispatcher Type and Path

For a Servlet app using `DispatcherServlet` at the default mapping, you can build constrained matchers:

```java
RequestMatcher errorPageDispatch = request ->
    request.getDispatcherType() == DispatcherType.ERROR
    && "/error".equals(request.getServletPath());

RequestMatcher internalJspForward = request ->
    request.getDispatcherType() == DispatcherType.FORWARD
    && request.getServletPath().startsWith("/WEB-INF/views/");
```

Meaning:

- Permits `ERROR` **only to `/error`**, without opening direct browser `REQUEST /error`.
- Exempts authorization only for `FORWARD` into internal JSP views; does not exempt `FORWARD /admin/report`.
- With a custom servlet path like `/mvc/*` or multiple `DispatcherServlet`s, adapt `getServletPath()`/matchers to the **actual path** provided by your container.

Never trust a client-supplied header like `X-Dispatch-Type: ERROR` as proof of dispatcher type: only the Servlet container owns `getDispatcherType()`.

### 10.1. When Is `dispatcherTypeMatchers(ERROR).permitAll()` Still Reasonable?

If the application strictly controls all error targets, they return only sanitized error responses, and all of them are intended to be public, a broad rule can be simple and appropriate. Re-evaluate whenever adding custom error mappings/handlers or forwards.

For `FORWARD` and `ASYNC` targeting business handlers, global exemptions require much greater caution because they can touch privileged resources.

## 11. Complete Scoped Spring Security Servlet Configuration

Example application with a Bearer `/api/**` API and browser form login. The browser chain handles `/error` error pages and internal JSP forwards; admin URLs still require ADMIN.

```java
package example.security;

import jakarta.servlet.DispatcherType;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.util.matcher.RequestMatcher;

@Configuration
@EnableWebSecurity
public class ServletDispatcherSecurityConfig {

    @Bean
    @Order(1)
    SecurityFilterChain api(HttpSecurity http) throws Exception {
        return http
            .securityMatcher("/api/**")
            // Appropriate only when the API trusts Bearer headers only,
            // not browser cookie authentication.
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/public/**")
                    .permitAll()
                .anyRequest().authenticated())
            .oauth2ResourceServer(oauth2 -> oauth2
                .jwt(Customizer.withDefaults()))
            .build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain browser(HttpSecurity http) throws Exception {

        RequestMatcher errorPageDispatch = request ->
            request.getDispatcherType() == DispatcherType.ERROR
            && "/error".equals(request.getServletPath());

        RequestMatcher internalJspForward = request ->
            request.getDispatcherType() == DispatcherType.FORWARD
            && request.getServletPath()
                .startsWith("/WEB-INF/views/");

        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(errorPageDispatch).permitAll()
                .requestMatchers(internalJspForward).permitAll()
                .requestMatchers("/login", "/assets/**").permitAll()
                .requestMatchers("/admin/**").hasRole("ADMIN")
                .anyRequest().authenticated())
            .csrf(Customizer.withDefaults())
            .formLogin(Customizer.withDefaults())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp.policyDirectives(
                    "default-src 'self'; object-src 'none'; " +
                    "base-uri 'self'; frame-ancestors 'none'")))
            .build();
    }
}
```

Explanation:

1. The specialized API chain runs first; initial `/api/**` HTTP requests apply JWT policies.
2. The browser fallback protects all remaining URLs, including the `/error` target.
3. `ERROR` is permitted **only** when the target path is `/error`.
4. `FORWARD` is permitted **only** when the target is internal JSP views; forwarding to `/admin/**` still enforces ADMIN.
5. CSRF continues protecting unsafe browser requests. `permitAll` does not make the CSRF filter skip tokens.
6. CSP is written per chain whenever the header writer runs before response commit.

**Prerequisites:** Requires Spring Security, JWT Resource Server/decoder, user store/browser login, controllers, real error endpoint/JSP views, and matching filter-registration dispatcher types. The snippet does not provide those components automatically.

### 11.1. Authorization-Level Matchers Alone Are Not Enough

If container filter registration omits `FORWARD`, `internalJspForward` is never evaluated during `FORWARD`. If the container uses an error target other than `/error`, the `ERROR` matcher will not match either. Test **both URLs and dispatcher mappings** in the real runtime.

### 11.2. Prevent Public Requests from Forwarding to ADMIN

Under the sample config, a `permitAll()` `REQUEST /preview` forwarding to `/admin/report` **is not** treated as authorized for admin access. The target still faces the ADMIN rule whenever the `FORWARD` security filter runs. Reinforce admin logic with method/service authorization when multiple entry points exist.

Never leave a public-to-admin forward route in production expecting a second authorization check to save you; remove the flawed route whenever possible.

## 12. CSRF by Dispatcher Type: 403 Can Happen Before ERROR Rules

In a browser session chain, `CsrfFilter` typically validates tokens on POST/PUT/PATCH/DELETE per matcher. A POST missing CSRF can return 403 **before Authentication and `AuthorizationFilter`**.

This means:

- `dispatcherTypeMatchers(ERROR).permitAll()` in authorization does not guarantee fixing a CSRF 403.
- The CSRF failure handler can complete the response directly without necessarily triggering a Servlet `ERROR` dispatch.
- If an `ERROR` dispatch does occur, how the CSRF filter participates depends on registration, skip behavior, method, and handlers.
- Never disable CSRF across the browser app to "make error pages render"; identify which filter emitted 403 and in which phase.

### 12.1. Are CORS Preflights ASYNC or FORWARD?

Browser preflights are `OPTIONS` **HTTP `REQUEST`s** carrying `Origin` and `Access-Control-Request-Method`. They need the CORS filter to handle them early, not `DispatcherType.ASYNC` or `FORWARD`.

A 401 preflight caused by wrong API chain or CORS ordering must not be "fixed" with blanket `FORWARD`/`ERROR` permits. After a successful preflight, the actual request still needs authentication/authorization and may need a CSRF token if using cookie authentication.

## 13. Security Headers, CSP, and HSTS in ERROR and ASYNC Phases

Servlet `HeaderWriterFilter` writes security headers whenever a request enters a chain containing the writer and the response is still mutable. Cases:

| Response | Can Spring Security's header writer run? |
|---|---|
| 200 from handler through `REQUEST` chain | Yes, if the chain includes the writer |
| 403 from CSRF after header filter | Can be written before response commit |
| 302 from form login entry point | Can include chain security headers |
| `ERROR` dispatch to `/error` with filter mapping | Can run chain for `ERROR` and add headers |
| Firewall rejection before security chain | Cannot assume chain headers are present |
| Gateway/CDN error before backend | No Spring Security app header writer runs for that request |
| `ASYNC` streaming response already committed | Cannot add headers after commit |

**CSP:** especially important on HTML documents like login or error pages; it does not replace authorization and does not make a JSON 403 safe if secrets leaked.

**HSTS:** browsers record it only over valid HTTPS. TLS termination at proxies requires trusted forwarded headers or edge-managed HSTS; MockMvc `secure(true)` does not prove live HTTPS works.

**Response commit:** `sendRedirect`, `sendError`, flushing the body, or starting to stream can commit status/headers. Error handlers or custom filters registering headers too late cannot alter the response as expected.

## 14. Sessions and SecurityContext Across ERROR/FORWARD/ASYNC

A single HTTP exchange does not guarantee `SecurityContextHolder.getContext()` holds the same principal on every thread. Distinguish:

- Initial `REQUEST` uses the matching authentication filter and security context repository.
- `ERROR`/`FORWARD` may re-run security proxy/filters or skip them depending on registration.
- `ASYNC` `Callable` integrates with Spring MVC/Spring Security for context; custom executors require explicit propagation.
- Browser `HttpSession` and stateless Bearer APIs have different context persistence/restoration policies.
- Changing paths from `/api/**` to `/error` can select a different chain within the same HTTP request.

An error handler normally needs only a sanitized status/message, not the principal. If an error page must render user-specific content, document the threat model and verify the context is genuinely trustworthy in that phase.

## 15. Testing ERROR and FORWARD Matchers with MockMvc

MockMvc can simulate `DispatcherType` on `MockHttpServletRequest` via a request post-processor. The example requires a test app with section 11's Servlet config and matching error handler fixtures.

```java
@SpringBootTest
@AutoConfigureMockMvc
class ServletDispatchMatcherTest {

    @Autowired
    MockMvc mvc;

    @Test
    void directAdminRequestRequiresLogin() throws Exception {
        mvc.perform(get("/admin/report"))
            .andExpect(status().is3xxRedirection());
    }

    @Test
    void forwardedAdminTargetStillRequiresLogin()
            throws Exception {
        mvc.perform(get("/admin/report")
                .with(request -> {
                    request.setDispatcherType(DispatcherType.FORWARD);
                    return request;
                }))
            .andExpect(status().is3xxRedirection());
    }

    @Test
    void errorDispatchCanUseNarrowPermission()
            throws Exception {
        mvc.perform(get("/error")
                .with(request -> {
                    request.setDispatcherType(DispatcherType.ERROR);
                    request.setAttribute(
                        RequestDispatcher.ERROR_REQUEST_URI,
                        "/missing-page");
                    request.setAttribute(
                        RequestDispatcher.ERROR_STATUS_CODE, 404);
                    return request;
                }))
            // Final code depends on app's error handler;
            // must not turn into a login redirect.
            .andExpect(result -> assertNotEquals(
                302, result.getResponse().getStatus()))
            .andExpect(header().exists("X-Content-Type-Options"));
    }

    @Test
    void directErrorUrlDoesNotInheritErrorPrivilege()
            throws Exception {
        mvc.perform(get("/error"))
            .andExpect(status().is3xxRedirection());
    }
}
```

Imports:

```java
import jakarta.servlet.DispatcherType;
import jakarta.servlet.RequestDispatcher;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.test.web.servlet.MockMvc;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
```

**Limitations not to overlook:** `setDispatcherType(...)` only mocks the request's dispatcher type; it **does not prove the Servlet container registered security filters for that dispatcher type**. Without error controller/JSP fixtures, tests may return 404/500. What matters is that policy does not mis-redirect or over-permit; live HTTP integration tests are needed to prove the full dispatch sequence.

### 15.1. Testing Real Forwards

In a test-only controller, you can define:

```java
@Controller
class ForwardProbeController {
    @GetMapping("/preview")
    String preview() {
        return "forward:/admin/report";
    }
}
```

To prove there is no bypass, run inside an embedded Servlet container with `FORWARD` filter registration active, send an anonymous `GET /preview`, and assert no admin content is returned. Do not assert only 403/302 because custom error handlers can alter statuses; verify the protected handler did not execute unauthorized.

This is a test fixture intentionally modeling a risky path—**never ship a public-to-admin forward route to production**.

## 16. Testing ASYNC with MockMvc

Using the `Callable<ResponseEntity<String>>` controller from section 7, Spring Security Test, and `asyncDispatch`:

```java
@SpringBootTest
@AutoConfigureMockMvc
class ServletAsyncSecurityTest {

    @Autowired
    MockMvc mvc;

    @Test
    void authenticatedCallableCompletes() throws Exception {
        MvcResult started = mvc.perform(get("/reports/slow")
                .with(user("lan").roles("USER")))
            .andExpect(request().asyncStarted())
            .andReturn();

        mvc.perform(asyncDispatch(started))
            .andExpect(status().isOk())
            .andExpect(content().string("report-ready"))
            .andExpect(header().string(
                "X-Content-Type-Options", "nosniff"));
    }

    @Test
    void anonymousDoesNotStartPrivateCallable()
            throws Exception {
        mvc.perform(get("/reports/slow"))
            .andExpect(status().is3xxRedirection());
    }
}
```

Imports:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
```

These tests verify Spring MVC async/security logic inside a mock application context, **not** dispatcher mappings or `asyncSupported` in a real Servlet container. To prove an `ASYNC` target change still enforces permissions, test `AsyncContext.dispatch("/admin/report")` against a live HTTP server.

## 17. Testing Containers and Reverse Proxies: Not Just MockMvc

When auditing dispatcher types, test with a real embedded server (such as `@SpringBootTest(webEnvironment = RANDOM_PORT)`) or staging behind a gateway. Recommended matrix:

| Scenario | Expectation to prove |
|---|---|
| Anonymous `GET /missing` triggers `ERROR` 404 | Browser fallback does not turn it into 302 login |
| Error from Bearer API `/api/missing` | Error response preserves API contract; verify dispatch path |
| Handler throws 500 | No error-dispatch loop or mis-masked status |
| Public route forwards to admin | Never returns admin data |
| Authorized controller forwards to JSP | View renders under scoped JSP exception |
| Authenticated `Callable` `/reports/slow` | Completes without 401/302 on `ASYNC` redispatch |
| Async redispatch to protected target | Does not bypass target authorization |
| Browser POST missing CSRF | 403 from CSRF per policy; do not assume an `ERROR` dispatch occurs |
| HTTPS error behind proxy | CSP/HSTS/headers right on final response |
| Gateway rejects abnormally encoded path | Do not assume Spring Security `ERROR` rules handled the error |

On a real Servlet container, verify:

1. Runtime filter registration dispatcher types.
2. Current dispatcher type and servlet path at each phase.
3. Selected security chain, authentication context, and authorization.
4. Final response status/headers, redirect `Location`, and commit timing.
5. JSP servlet/handler mappings, gateway URL rewrites, and TLS forwarding.

### 17.1. Using curl Without Auto-Following Redirects

```bash
# Observe error directly, without -L:
curl -i https://app.example.com/missing

# Distinguish API error from form login redirect:
curl -i https://app.example.com/api/missing

# Check FORWARD probe in staging:
curl -i https://app.example.com/preview

# Check HSTS/CSP on final HTTPS response:
curl -sS -D - -o /dev/null \
  https://app.example.com/missing
```

URLs are examples; never print real cookies/JWTs into shared output. `curl` sees only HTTP responses; container/app logs are required to observe dispatcher types.

## 18. WebFlux Has No Servlet DispatcherType

**Reactive WebFlux uses `ServerWebExchange` and `WebFilter`, not Servlet `DispatcherType.ERROR`, `FORWARD`, or `ASYNC`** to model Servlet-style lifecycles. Never copy `HttpSecurity`'s `dispatcherTypeMatchers(...)` onto `ServerHttpSecurity`.

In WebFlux:

- `WebFilterChainProxy` picks `SecurityWebFilterChain` via `ServerWebExchangeMatcher`.
- Authentication context is accessed via Reactor Context/`ReactiveSecurityContextHolder`.
- `WebExceptionHandler` and reactive exception handling produce error responses **without a Servlet `ERROR` redispatch**.
- Non-blocking async and `Flux` streaming belong to the reactive pipeline, not Servlet `ASYNC`.
- Functional routes and annotated controllers sit behind security WebFilters; handler delegation does not synthesize a Servlet `FORWARD`.

Reactive protection example:

```java
@Configuration
@EnableWebFluxSecurity
class ReactiveHttpProtection {

    @Bean
    SecurityWebFilterChain chain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/public/**").permitAll()
                .pathMatchers("/admin/**").hasRole("ADMIN")
                .anyExchange().authenticated())
            .csrf(Customizer.withDefaults())
            .headers(Customizer.withDefaults())
            .build();
    }
}
```

If a WebFlux app defines an `/error` route or custom error handler, design permissions and responses using **WebFlux** mechanisms rather than Servlet dispatcher registrations.

### 18.1. WebTestClient Testing Reactive Error Flow

```java
@SpringBootTest
class ReactiveErrorPolicyTest {

    @Autowired
    ApplicationContext context;

    WebTestClient client;

    @BeforeEach
    void setup() {
        client = WebTestClient.bindToApplicationContext(context)
            .apply(springSecurity())
            .configureClient()
            .build();
    }

    @Test
    void publicMissingRouteReturns404WithHeaders() {
        client.get().uri("/public/missing")
            .exchange()
            .expectStatus().isNotFound()
            .expectHeader().exists("X-Content-Type-Options");
    }
}
```

Requires WebFlux Test, Spring Security Test, and matching handler/error behavior in the application context. This test does not verify Servlet dispatcher types because WebFlux **has no such concept**, nor does context-bound `WebTestClient` test real TLS or gateways.

## 19. Symptom and Diagnostic Matrix

| Symptom | Causes to check | Discriminating test |
|---|---|---|
| 404 turns into 302 login | `ERROR` to `/error` hit auth fallback | Log both `REQUEST`/`ERROR` and selected chains |
| 500 turns into 403 | Error target hit CSRF/authz or custom filter | Log error attributes and deciding filter |
| JSP view gets 403 after config upgrade | `FORWARD` filtered, view rule missing | Scoped permit only for view path |
| Anonymous sees admin via forward | `FORWARD` unmapped or blanket permit | Public→admin negative test on real container |
| Final `ASYNC` response returns 401 | Context lost or redispatch hit auth | Compare `Callable` vs. custom executor and log phases |
| `@Async` service lacks principal | Context did not propagate | Use context-aware executor where needed |
| API error lacks CORS headers | `ERROR` path hit another chain or edge handled | Compare preflight, actual, `ERROR` path, and headers |
| CSRF POST returns 403 | Likely unrelated to `ERROR` | Supply valid token, inspect CSRF filter logs |
| HSTS absent on errors | Edge/proxy scheme or writer skipped | Test live HTTPS and check response owner |
| `ERROR` rule has no effect | Filter mapping omits `ERROR` or wrong chain | Check registrations and selected chain |
| `FORWARD` rule has no effect | Filter mapping omits `FORWARD` | Test in real container, not just MockMvc |
| Header written twice | Custom filter registered both globally and in chain | Inspect filter registration/`OncePerRequestFilter` |
| WebFlux ignores `DispatcherType` | Two completely different HTTP stacks | Inspect `WebFilter`, `WebExceptionHandler`, Reactor Context |

### 19.1. Log by Phase, Never Log Secrets

In a controlled diagnostic environment:

```properties
logging.level.org.springframework.security.web.FilterChainProxy=TRACE
logging.level.org.springframework.security.web.access=DEBUG
logging.level.org.springframework.web.servlet=DEBUG
logging.level.org.springframework.security.web.server=TRACE
```

A safe observability filter can log `dispatcherType`, `servletPath`, request ID, and status, provided it is registered for the dispatcher types being observed. Never store Bearer tokens, passwords, session cookies, CSRF tokens, or sensitive queries.

### 19.2. Six-Step Investigation Routine

1. Record the initial request: method, public URI, backend URI post-gateway rewrite, Origin, credential type.
2. Trace the actual sequence of dispatcher types and original/target URIs per phase.
3. Check Servlet filter mappings: is the proxy invoked on `ERROR`/`FORWARD`/`ASYNC`?
4. For each proxy invocation, identify the first matching chain and the exact authorization rule evaluated.
5. Identify the response owner: CORS, CSRF, auth, authz, firewall, error handler, container, or gateway.
6. Write positive/negative tests using MockMvc **and** a real container for the boundary, verifying security headers, redirects, and final responses.

Illustrative log sequence:

```text
requestId=abc123 phase=REQUEST GET /api/missing chain=api status=404
requestId=abc123 phase=ERROR   GET /error       chain=browser
final=302 Location=/login
```

This sequence—not the 302 status alone—reveals how an error dispatch fell into browser login and masked the original error.

## 20. Practice Exercises

### Exercise A — Two Gates of ERROR

Using a Servlet app with a browser fallback:

1. Map the security filter to `REQUEST` only.
2. Add `ERROR` to the mapping without permitting `/error`.
3. Map `ERROR` and permit `ERROR` strictly to `/error`.

Send an anonymous `GET /missing`. Record chains/dispatcher types, statuses, and final headers; explain why setup 1 can display the error page without running Spring Security filters during the `ERROR` phase.

### Exercise B — FORWARD Bypass

Create a public `/preview` endpoint forwarding to `/admin/report`. Compare three configurations: unmapped `FORWARD`, blanket permit `FORWARD`, and mapped `FORWARD` permitting only internal view paths. Write a test proving anonymous callers cannot read admin content in the right configuration.

### Exercise C — FORWARD to JSP View

An authenticated controller returns `profile.jsp` under `/WEB-INF/views/`. With `FORWARD` mapped in the filter, test whether the view renders or returns 403. Add a scoped matcher for JSP view forwards without weakening `/admin/**`.

### Exercise D — Callable and Context

Create a `Callable<ResponseEntity<String>>`; verify `asyncStarted()` and `asyncDispatch(...)`. Inspect the principal inside the `Callable`; compare with a `CompletableFuture` on a custom executor and design safe propagation.

### Exercise E — ASYNC Changing Targets

Try `AsyncContext.dispatch("/admin/report")` from a low-privilege flow. Prove how an overly broad `dispatcherTypeMatchers(ASYNC).permitAll()` is dangerous and design proper target authorization.

### Exercise F — API 404 Turning into Login

The API chain matches `/api/**`, and the browser fallback matches everything else. Trigger an API 404 that dispatches to `ERROR /error`. Fix the policy to preserve 404/API error contracts without login redirects—and without blindly permitting arbitrary `ERROR` targets.

### Exercise G — Error Response Headers

Compare CSRF 403, HTML `ERROR` pages, gateway errors, and already-streaming async responses. Inspect CSP/HSTS/nosniff on final responses and identify when Spring Security's header writer never gets to run.

### Exercise H — Servlet and WebFlux

Build a mapping table:

```text
Servlet ERROR dispatch   → WebFlux WebExceptionHandler (not a 1:1 equivalent)
Servlet FORWARD dispatch → WebFlux handler delegation (different lifecycle)
Servlet ASYNC dispatch   → WebFlux non-blocking (different model)
SecurityContextHolder    → ReactiveSecurityContextHolder
SecurityFilterChain      → SecurityWebFilterChain
```

Explain why Servlet `DispatcherType` and `dispatcherTypeMatchers` must not be carried into WebFlux.

## 21. Self-Check Questions

**1. Does `dispatcherTypeMatchers(ERROR).permitAll()` automatically map the filter to `ERROR`?**  
No. Container filter registration determines whether the security proxy is invoked.

**2. Why can an API 404 turn into a 302?**  
An `ERROR` dispatch to `/error` can enter the browser fallback and trigger form login.

**3. Why avoid blanket permitting `FORWARD`?**  
Because a forward target can be a high-privilege endpoint, not only a JSP view.

**4. Is `FORWARD` the same as `X-Forwarded-Proto`?**  
No. One is a Servlet dispatch type; the other is a proxy header.

**5. Can a Spring MVC `Callable` run on a different thread?**  
Yes; the framework provides context propagation integration, yet custom executors must be checked separately.

**6. Does `OncePerRequestFilter` run strictly once across every phase?**  
Not by default; registration, skip hooks, and nested error dispatches govern execution.

**7. Does MockMvc `setDispatcherType` test real container filter registration?**  
No. Add HTTP integration tests through a real Servlet container.

**8. Does a scoped `ERROR /error` permit make `REQUEST /error` public?**  
No, when the matcher requires both `DispatcherType.ERROR` and the target path.

**9. Does a CSRF 403 always trigger a Servlet `ERROR` dispatch?**  
No. The filter can write the response directly.

**10. Does WebFlux have `DispatcherType.ASYNC`?**  
No. WebFlux uses reactive WebFilters and Reactor Context rather than Servlet dispatch types.

## 22. Architectural Takeaways

- **Servlet `DispatcherType` identifies internal processing phases, not additional HTTP requests from the browser.**
- **There are two gates:** container filter registration by dispatcher type and Spring Security chain/rule matching.
- **`ERROR` can change the path to `/error` and select another chain**, masking 404/500 as 302/403 when authorization mismatches.
- **`FORWARD` must protect its target**, never granting access simply because it is an internal dispatch; permit only audited internal view forwards.
- **`ASYNC` requires checking context propagation and target redispatches**; never blanket-permit it to work around lost-context bugs.
- **CSRF, CORS, firewall, CSP/HSTS, sessions, and security headers remain critical** along every HTTP path; none are replaced by a `permitAll` rule.
- **WebFlux has no Servlet `DispatcherType`** and must be evaluated using reactive error/async semantics.
- **MockMvc alone cannot prove container registration**; combine real containers, gateways/HTTPS, and negative tests to verify true protection scope.
