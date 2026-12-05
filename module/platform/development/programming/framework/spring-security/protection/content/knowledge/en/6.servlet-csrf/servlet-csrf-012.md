# `AccessDeniedHandler` for CSRF Failures

When an HTTP request fails **Cross-Site Request Forgery (CSRF)** verification, Spring Security Servlet normally returns **`403 Forbidden`** before the controller executes. For HTML pages, the default response may be an error page; for SPAs or JSON APIs, the frontend usually expects a stable JSON body. **`AccessDeniedHandler`** is the extension point that controls *how a CSRF error response is produced*, yet it must be wired in the right place: **`CsrfFilter` maintains its own dedicated error handler**.

This lesson belongs to the **CSRF on Servlet** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module. The entire module applies HTTP and browser defenses in Spring Security—CSRF, CORS, security headers, CSP, HSTS, the HTTP firewall, and session protection—where learners configure both Servlet and Reactive stacks, test attack scenarios, and diagnose deployment conflicts. The scope here is **Spring Security Servlet 6.x** with `CsrfFilter`, `HttpSecurity`, `HttpServletRequest`, and `AccessDeniedHandler`. In WebFlux, use the corresponding reactive APIs.

**Learning goals:** understand the exact path of both CSRF exceptions to the handler; distinguish `CsrfFilter`'s handler from authorization exception handling; design JSON and HTML responses that never leak tokens; configure the handler inside `SecurityFilterChain`; write unit and MockMvc tests; and diagnose `403` errors without disabling CSRF.

## 1. How Should CSRF Failures Respond?

Suppose an application has a password-change form and a JSON endpoint for updating profile info:

```http
POST /api/profile HTTP/1.1
Host: app.example
Cookie: JSESSIONID=...
Content-Type: application/json

{"displayName":"Learner"}
```

The browser may auto-send the auth cookie, yet the request **carries no client-supplied CSRF token**. If `CsrfFilter` requires a token on `POST` and the request is invalid, it must stop at the defense layer without invoking the controller to perform updates.

An SPA typically expects a structured message:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/json;charset=UTF-8
Cache-Control: no-store

{"code":"CSRF_VALIDATION_FAILED","message":"Invalid request or the form session has changed."}
```

This is a **custom-designed response**, not a default JSON body guaranteed by Spring Security. By default, `CsrfFilter` uses a handler sending `403`, with the body determined by the handler, container, or error configuration.

A high-quality error response must simultaneously guarantee:

1. **Invalid-token requests never proceed** to controllers or business logic.
2. **Appropriate HTTP status is preserved**, typically `403` for CSRF failures.
3. **Client stability**, such as an application error code independent of exception text.
4. **No token leakage**—never expose expected tokens, client-sent tokens, auth cookies, or session IDs in responses.
5. **Never instruct frontends to retry infinitely** on data-writing operations.
6. **Accurate attribution of error source**, avoiding labeling every `403` response a CSRF failure.

## 2. `CsrfFilter`, Exceptions, and `AccessDeniedHandler`

In Servlet, Spring Security uses `FilterChainProxy` to pick the matching `SecurityFilterChain` for a request. When the chain enables CSRF, `CsrfFilter` manages verifying the expected token.

```mermaid
flowchart TD
    A["Request enters CsrfFilter"] --> B["Repository.loadDeferredToken"]
    B --> C["Request handler.handle(...): expose token on request"]
    C --> D{"Does method/request require CSRF?"}
    D -- "No: GET/HEAD/OPTIONS/TRACE by default" --> X["Continue filter chain"]
    D -- "Yes: POST/PUT/PATCH/DELETE..." --> E["Fetch expected token and resolve actual token"]
    E --> F{"Do expected and actual match?"}
    F -- "Yes" --> X
    F -- "No" --> G["MissingCsrfTokenException or InvalidCsrfTokenException"]
    G --> H["CsrfFilter calls AccessDeniedHandler"]
    H --> I["Error response: typically 403"]
    X --> J["Authentication/Authorization/Controller when valid"]
```

`CsrfFilter` uses `CsrfTokenRepository` as **the source of the expected token** and `CsrfTokenRequestHandler` to **resolve the client-submitted value** (raw or masked), then compares them. On mismatch, the filter calls `AccessDeniedHandler` and **stops short of** the controller.

Two common exceptions:

```java
import org.springframework.security.web.csrf.CsrfException;
import org.springframework.security.web.csrf.MissingCsrfTokenException;
import org.springframework.security.web.csrf.InvalidCsrfTokenException;
import org.springframework.security.access.AccessDeniedException;
```

```text
AccessDeniedException
  └── CsrfException
        ├── MissingCsrfTokenException
        └── InvalidCsrfTokenException
```

With the `DeferredCsrfToken` flow in Spring Security Servlet 6.x:

- **`MissingCsrfTokenException`** is typically chosen when the repository **held no prior expected token** and had to generate a new token while checking the request.
- **`InvalidCsrfTokenException`** is typically chosen when the repository **already held an expected token**, yet the client token was missing, wrong, expired, or failed representation resolution.

Accordingly, **a request missing a CSRF header does not automatically imply `MissingCsrfTokenException`**. If the repository already holds an expected token, omitting the header yields `InvalidCsrfTokenException`. Conversely, if the frontend sends an old token while the session lacks an expected token, you can get `MissingCsrfTokenException`.

In standard applications, both can route into **the same public error response handler**. Clients do not need internal details of whether the repository lacked or held a token, unless the system has an explicitly designed and tested recovery protocol.

## 3. `CsrfFilter`'s Handler Is Distinct from the General Authorization Handler

Spring Security has several places that handle access denied; confusing them often makes a config look valid while CSRF failures still return an unexpected body.

| Handling Location | Typical Object | Primary Error Kind |
| --- | --- | --- |
| **Inside `CsrfFilter`** | `CsrfFilter.setAccessDeniedHandler(...)` | Missing or invalid CSRF token |
| **Inside `ExceptionTranslationFilter`** | Handler configured via `http.exceptionHandling(...)` | `AccessDeniedException` from downstream filters, typically authorization |
| **Inside Spring MVC** | `@RestControllerAdvice` / `@ExceptionHandler` | Exceptions raised inside controller/MVC execution |
| **Inside container/proxy** | Servlet error pages, reverse proxy/WAF | Errors handled by container or infrastructure |

A configuration like:

```java
http.exceptionHandling(exceptions -> exceptions
    .accessDeniedHandler(myHandler));
```

handles many access failures at the general exception-translation layer, yet **never assume it replaces `CsrfFilter`'s internal handler**. The CSRF filter invokes its own `AccessDeniedHandler` directly the moment token verification fails.

Similarly, `@RestControllerAdvice` **is not a reliable place to catch CSRF errors**: requests are blocked before reaching `DispatcherServlet` or controllers. An `@ExceptionHandler(CsrfException.class)` in controller advice cannot substitute for filter-layer configuration.

### Why Must You Still Know Which Filter Rejected Even When Both Return `403`?

```text
POST /api/profile
   |
   v
CsrfFilter
   |-- Invalid CSRF -> 403 via CsrfFilter's handler
   |
   +-- Valid CSRF
         |
         v
Authentication / Authorization
   |-- Insufficient permissions -> may be 403, via another handler
   |
   +-- Permitted -> Controller
```

If the frontend treats **every** `403` as a CSRF error and fetches a fresh token, a user lacking permissions will still fail. Unchecked retries can also confuse users or trigger duplicate side effects in mutating systems.

## 4. The `AccessDeniedHandler` Contract in Servlet

The interface lives in package:

```java
org.springframework.security.web.access.AccessDeniedHandler
```

Primary method:

```java
void handle(
    HttpServletRequest request,
    HttpServletResponse response,
    AccessDeniedException accessDeniedException)
    throws IOException, ServletException;
```

The handler receives **the rejected request**, **the writable response**, and **the exception**. It can set status, content type, headers, body, or forward/redirect depending on design. For CSRF, the filter has already decided verification failed: the handler's job is **producing the response**, not patching the token to let the request continue.

Common response options:

| Approach | Best Fit | Considerations |
| --- | --- | --- |
| Send `403` with minimal body | APIs or apps needing no extra description | Simple, minimal leakage risk |
| Return JSON with `code` and generic message | SPAs / REST APIs | Must protect body, cache headers, and client contract |
| Render HTML error page with HTTP `403` | Server-rendered MVC | HTML must escape properly and never leak tokens |
| `sendError(403)` for container handling | Apps using standard error pages | Final body depends on container |
| Forward to an error view | MVC needing unified layout | Avoid security-loop forwards or writing response twice |
| Redirect to login page | Normally an authentication behavior, not CSRF | Loses error context and risks redirect loops; avoid as default |

**Never use `response.setStatus(200)` for CSRF failures.** Returning HTTP success misleads clients, caches, and monitoring tools about security outcomes. Also never mutate account state or trigger side effects inside an error handler.

## 5. What Should and Should Not Appear in JSON Error Responses?

For APIs, you can choose a body like:

```json
{
  "code": "CSRF_VALIDATION_FAILED",
  "message": "Invalid request or the form session has changed."
}
```

Externally, **there is no need to expose** exception names like `MissingCsrfTokenException` or `InvalidCsrfTokenException`. Both states can be handled identically: reject the operation and guide the client to bootstrap a fresh token when appropriate.

| Data Item | Include in Error Response? | Reason |
| --- | --- | --- |
| HTTP status `403` | **Yes** | Reflects request rejection |
| Secret-free application error code | **Yes** | Lets frontends distinguish from authorization errors |
| Generic, safe message | **Yes** | Supports UI display |
| `Cache-Control: no-store` | **Recommended** | Prevents accidental caching of session-scoped error responses |
| Expected raw token | **No** | Sensitive security secret |
| Submitted masked token | **No** | Unnecessary; risks misuse or logging |
| `JSESSIONID`/auth cookies | **No** | Never expose session credentials |
| Verbatim `exception.getMessage()` | **No** | May contain token values or internal details |
| Stack trace | **No** | Exposes internal application structure |
| Non-sensitive correlation ID | **Optional** | Supports log lookup without leaking secrets |

A key principle: **never use a CSRF error response to issue a new expected raw token**. Clients should obtain tokens through a dedicated bootstrap endpoint or form with proper caching, authentication, CORS, and lifecycle policies—never mix token issuance into arbitrary failure responses.

## 6. Implementing a Dedicated Handler for CSRF Failures

Let's design an `AccessDeniedHandler` with two response paths:

- For API requests under `/api/**`: return uniform JSON, HTTP `403`, no-store caching.
- For all other MVC requests: send a `403` error so the container or active error-page setup renders an error page.

In projects using multiple chains or reverse proxies, identify API paths via **a trusted routing contract** (such as a dedicated chain for `/api/**`) rather than trusting an arbitrary client-supplied `Accept` header.

### `CsrfFailureAccessDeniedHandler.java`

```java
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.web.access.AccessDeniedHandler;
import org.springframework.security.web.access.AccessDeniedHandlerImpl;
import org.springframework.security.web.csrf.CsrfException;

public final class CsrfFailureAccessDeniedHandler
        implements AccessDeniedHandler {

    private static final String ERROR_JSON =
        "{\"code\":\"CSRF_VALIDATION_FAILED\","
      + "\"message\":\"Invalid request or the form session has changed.\"}";

    private final AccessDeniedHandler fallback =
        new AccessDeniedHandlerImpl();

    @Override
    public void handle(
            HttpServletRequest request,
            HttpServletResponse response,
            AccessDeniedException exception)
            throws IOException, ServletException {

        // Separate CSRF failures from another kind of AccessDeniedException
        // if the handler is reused elsewhere.
        if (!(exception instanceof CsrfException)) {
            fallback.handle(request, response, exception);
            return;
        }

        response.setHeader(HttpHeaders.CACHE_CONTROL, "no-store");

        if (isApiRequest(request)) {
            response.setStatus(HttpServletResponse.SC_FORBIDDEN);
            response.setContentType(MediaType.APPLICATION_JSON_VALUE);
            response.setCharacterEncoding(
                StandardCharsets.UTF_8.name());
            response.getWriter().write(ERROR_JSON);
            return;
        }

        // For MVC, let the container/error page render the 403 error.
        response.sendError(HttpServletResponse.SC_FORBIDDEN);
    }

    private boolean isApiRequest(HttpServletRequest request) {
        String servletPath = request.getServletPath();
        return "/api".equals(servletPath)
            || servletPath.startsWith("/api/");
    }
}
```

This example assumes APIs are mapped under servlet path `/api/**` via standard routing. In systems with custom servlet mappings, context paths, gateways, or path rewrites, **test `getServletPath()` in practice**. If APIs are partitioned into their own `SecurityFilterChain`, you can attach a JSON-only handler directly on the API chain, avoiding path branching inside the handler.

**Core guarantees of this implementation:**

1. Never returns tokens or `exception.getMessage()` to clients.
2. Preserves HTTP `403` when the CSRF token is invalid.
3. Sets `Cache-Control: no-store` on error responses.
4. Explicitly sets `Content-Type` and UTF-8 when returning JSON.
5. Never forwards to controllers, generates tokens, or mutates business state.
6. Keeps a fallback path if the handler instance is reused for a non-CSRF `AccessDeniedException`.

`sendError(403)` can cause the container to perform an **error dispatch** or render a configured error page. Never assume the final MVC response is always HTML, and never reflect raw user-submitted content into error pages. If using a custom error template, configure it at the right layer and verify that error dispatches do not hit security loops.

### Why Not `response.sendRedirect("/login")`?

A missing/invalid CSRF token **does not always mean the user is unauthenticated**. Redirecting loses failure context and causes APIs to receive `302`/HTML instead of `403` JSON. It can also trigger redirect loops if the login form itself lacks a CSRF token. If you need to direct users back to a form, display clear instructions or a link in the UI while keeping the proper error status on the rejected request.

### How Should Already-Committed Responses Be Handled?

In the standard filter order, CSRF errors are caught before controllers write anything. If a custom filter commits or writes a body **before** `CsrfFilter`, the handler can no longer safely change the status/body to a valid `403`. Check filter ordering and avoid premature response writes; never append JSON onto an already-committed response.

## 7. Wiring the Handler into `CsrfFilter` in `SecurityFilterChain`

Do not instantiate a second `CsrfFilter` outside the security chain just to customize error responses. Keep Spring Security's `HttpSecurity` configuration and customize the framework-managed `CsrfFilter` instance.

### Example with `ObjectPostProcessor<CsrfFilter>`

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.ObjectPostProcessor;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.csrf.CsrfFilter;

@Configuration
class SecurityConfiguration {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {

        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login", "/csrf", "/assets/**")
                    .permitAll()
                .anyRequest().authenticated())
            .csrf(csrf -> csrf
                .withObjectPostProcessor(
                    new ObjectPostProcessor<CsrfFilter>() {
                        @Override
                        public <O extends CsrfFilter> O postProcess(
                                O filter) {
                            filter.setAccessDeniedHandler(
                                new CsrfFailureAccessDeniedHandler());
                            return filter;
                        }
                    }));

        return http.build();
    }
}
```

This illustrates Spring Security Servlet 6.x APIs, assuming `CsrfFailureAccessDeniedHandler` from section 6 is in the project. `ObjectPostProcessor` customizes the chain's own `CsrfFilter` instance. The method returns the customized filter, **with no need to add a second `CsrfFilter`**.

In Spring Boot projects with multiple `SecurityFilterChain` beans, the first chain matching the URL handles the request. Configuration placed on a web chain **does not automatically apply to a separate API chain**. If the API chain also needs JSON CSRF errors, wire the handler onto that chain too and test it.

### Do Not Confuse with `exceptionHandling(...)`

These two snippets target different spots:

```java
// Location A: handler for access denied from exception translation layer
http.exceptionHandling(ex -> ex
    .accessDeniedHandler(applicationAccessDeniedHandler));

// Location B: handler attached directly to CsrfFilter
http.csrf(csrf -> csrf.withObjectPostProcessor(
    new ObjectPostProcessor<CsrfFilter>() {
        @Override
        public <O extends CsrfFilter> O postProcess(O filter) {
            filter.setAccessDeniedHandler(
                new CsrfFailureAccessDeniedHandler());
            return filter;
        }
    }));
```

These are **two illustrative configuration fragments** inside a method taking `HttpSecurity http`, with appropriate imports and handler variables—not a standalone runnable file. Understand filter ordering and each handler's scope instead of assuming one global handler catches every `403`.

In real-world systems, you can configure a general access denied handler for authorization and a dedicated handler for CSRF using **two distinct public error codes**. That prevents the frontend from trying to refresh tokens when the user actually lacks permissions.

## 8. Should One Handler Serve Both APIs and Forms?

It depends on application structure:

| Architecture | Recommended Organization | Checkpoints |
| --- | --- | --- |
| Single `SecurityFilterChain`, both `/api/**` and HTML MVC | Handler branches by verified route | `servletPath`, context path, and error dispatch |
| Multiple chains separating API and web | Attach JSON handler on API chain, HTML handler on web chain | Which chain matches routes first |
| Pure JSON API | Uniform JSON handler | Clients receive `403`, JSON, and `no-store` |
| Pure HTML MVC | `sendError(403)` or custom 403 error page | No token leakage, clear form error UX |
| API behind gateway/WAF | Verify browser-facing response isn't rewritten by gateway | Headers, status, and body after proxy |

**Never rely on `Accept: application/json` as the sole signal** to pick a response format: `Accept` is client-controlled and may not reflect which routes are API endpoints. Relying on route/chain boundaries or an explicit API contract is far more reliable.

Requests rejected by `CsrfFilter` have not entered MVC, so **never call business services or databases from a CSRF error handler**. To record security events, emit logs/metrics configured never to leak tokens and with zero user-affecting side effects.

## 9. Unit Testing `AccessDeniedHandler` Directly

Before booting the web app, test the handler in isolation to prove **body/status** do not depend on exception internals and never leak raw tokens into responses. Use JUnit 5 and `MockHttpServletRequest`/`MockHttpServletResponse` from `spring-test`.

### JSON Test for `MissingCsrfTokenException`

```java
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.web.csrf.MissingCsrfTokenException;

import static org.junit.jupiter.api.Assertions.*;

class CsrfFailureAccessDeniedHandlerTest {

    private final CsrfFailureAccessDeniedHandler handler =
        new CsrfFailureAccessDeniedHandler();

    @Test
    void missingTokenReturnsSafeJsonForApi() throws Exception {
        var request = new MockHttpServletRequest("POST", "/api/save");
        request.setServletPath("/api/save");
        var response = new MockHttpServletResponse();

        handler.handle(
            request, response,
            new MissingCsrfTokenException("client-supplied-secret"));

        assertEquals(403, response.getStatus());
        assertEquals("no-store",
            response.getHeader("Cache-Control"));
        assertTrue(response.getContentType()
            .startsWith("application/json"));

        String body = response.getContentAsString(
            StandardCharsets.UTF_8);

        assertTrue(body.contains("CSRF_VALIDATION_FAILED"));
        assertFalse(body.contains("client-supplied-secret"));
        assertFalse(body.contains("MissingCsrfTokenException"));
    }
}
```

`"client-supplied-secret"` is solely for unit testing to prove client-submitted data is not echoed back. The test needs no production tokens at all.

### JSON Test for `InvalidCsrfTokenException`

Add a test to the same class (with imports placed at the top of the Java file):

```java
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.security.web.csrf.DefaultCsrfToken;
import org.springframework.security.web.csrf.InvalidCsrfTokenException;

@Test
void invalidTokenGetsSamePublicError() throws Exception {
    CsrfToken expected = new DefaultCsrfToken(
        "X-CSRF-TOKEN", "_csrf", "server-only-test-secret");

    var request = new MockHttpServletRequest("POST", "/api/profile");
    request.setServletPath("/api/profile");
    var response = new MockHttpServletResponse();

    handler.handle(request, response,
        new InvalidCsrfTokenException(
            expected, "different-client-secret"));

    String body = response.getContentAsString(
        StandardCharsets.UTF_8);
    assertEquals(403, response.getStatus());
    assertTrue(body.contains("CSRF_VALIDATION_FAILED"));
    assertFalse(body.contains("server-only-test-secret"));
    assertFalse(body.contains("different-client-secret"));
    assertFalse(body.contains("InvalidCsrfTokenException"));
}
```

**Test value:** even though the exception holds both the expected token and the client-submitted token, the handler never writes them to the response. It also avoids returning two distinct messages, minimizing exposure of session/token state via error bodies.

### Testing HTML Routes and Path Boundaries

```java
@Test
void htmlRouteReturnsForbiddenWithoutApiJson() throws Exception {
    var request = new MockHttpServletRequest("POST", "/account/email");
    request.setServletPath("/account/email");
    var response = new MockHttpServletResponse();

    handler.handle(
        request, response, new MissingCsrfTokenException(null));

    assertEquals(403, response.getStatus());
    assertFalse(response.getContentAsString()
        .contains("CSRF_VALIDATION_FAILED"));
}

@Test
void apiLikePrefixIsNotNecessarilyAnApiRoute() throws Exception {
    var request = new MockHttpServletRequest("POST", "/apiary/save");
    request.setServletPath("/apiary/save");
    var response = new MockHttpServletResponse();

    handler.handle(
        request, response, new MissingCsrfTokenException(null));

    assertEquals(403, response.getStatus());
    assertFalse(response.getContentAsString()
        .contains("CSRF_VALIDATION_FAILED"));
}
```

These two methods are also **additions to the test class above**. `MockHttpServletResponse.sendError(403)` only simulates Servlet behavior and does not verify the container's final HTML error page. The `/apiary/save` test guards against routing bugs from using `startsWith("/api")` without checking the `/` boundary.

## 10. Testing `CsrfFilter` Directly: Handler Called Only When CSRF Fails

Unit testing the handler alone does not verify whether requests flowing through the filter actually invoke your configured handler. To verify, instantiate `CsrfFilter` with a session repository and custom handler. This is a pure Servlet test needing no Spring Boot.

### Request Lacking Expected Token: Blocked and Exception Recorded

```java
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockFilterChain;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.web.csrf.CsrfFilter;
import org.springframework.security.web.csrf.HttpSessionCsrfTokenRepository;
import org.springframework.security.web.csrf.MissingCsrfTokenException;

import static org.junit.jupiter.api.Assertions.*;

class CsrfFilterAndErrorHandlerTest {

    @Test
    void missingExpectedTokenCallsHandlerAndStopsChain()
            throws Exception {
        var repository = new HttpSessionCsrfTokenRepository();
        var filter = new CsrfFilter(repository);
        var captured = new AtomicReference<AccessDeniedException>();
        var jsonHandler = new CsrfFailureAccessDeniedHandler();

        filter.setAccessDeniedHandler((request, response, ex) -> {
            captured.set(ex);
            jsonHandler.handle(request, response, ex);
        });

        var request =
            new MockHttpServletRequest("POST", "/api/profile");
        request.setServletPath("/api/profile");
        var response = new MockHttpServletResponse();
        var chain = new MockFilterChain();

        filter.doFilter(request, response, chain);

        assertInstanceOf(
            MissingCsrfTokenException.class, captured.get());
        assertEquals(403, response.getStatus());
        assertTrue(response.getContentAsString()
            .contains("CSRF_VALIDATION_FAILED"));
        assertNull(chain.getRequest());
    }
}
```

In this test, `HttpSessionCsrfTokenRepository` has no expected token yet. When the filter must verify the POST request, the deferred token may generate/save a new token, yet the request still lacks a valid client token. The filter invokes the handler and stops, **never running the downstream `MockFilterChain`**.

### Expected Token Exists Yet Client Sends Wrong Value: `InvalidCsrfTokenException`

```java
import org.springframework.mock.web.MockHttpSession;
import org.springframework.security.web.csrf.InvalidCsrfTokenException;

@Test
void existingExpectedTokenAndWrongHeaderIsInvalid()
        throws Exception {
    var repository = new HttpSessionCsrfTokenRepository();

    var initial = new MockHttpServletRequest("GET", "/csrf");
    repository.loadDeferredToken(
        initial, new MockHttpServletResponse()).get();
    MockHttpSession session =
        (MockHttpSession) initial.getSession(false);
    assertNotNull(session);

    var filter = new CsrfFilter(repository);
    var captured = new AtomicReference<AccessDeniedException>();
    filter.setAccessDeniedHandler((req, res, ex) -> {
        captured.set(ex);
        new CsrfFailureAccessDeniedHandler()
            .handle(req, res, ex);
    });

    var post = new MockHttpServletRequest("POST", "/api/profile");
    post.setServletPath("/api/profile");
    post.setSession(session);
    post.addHeader("X-CSRF-TOKEN", "wrong-token");
    var response = new MockHttpServletResponse();
    var chain = new MockFilterChain();

    filter.doFilter(post, response, chain);

    assertInstanceOf(
        InvalidCsrfTokenException.class, captured.get());
    assertEquals(403, response.getStatus());
    assertTrue(response.getContentAsString()
        .contains("CSRF_VALIDATION_FAILED"));
    assertNull(chain.getRequest());
}
```

This is **an additional test inside `CsrfFilterAndErrorHandlerTest`**, reusing appropriate imports at the top of the file. It proves the **expected token already existed** branch while the client sent the wrong value. To the frontend, both failures still return the same public code, while server-side unit tests can distinguish exception classes.

### Valid Requests Must Proceed Without Calling the Error Handler

To avoid testing only the rejection path, add a positive test using **the plain request handler** with a raw token; this separates testing error-handler wiring from XOR masking details:

```java
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.security.web.csrf.CsrfTokenRequestAttributeHandler;

@Test
void validTokenContinuesWithoutCallingErrorHandler()
        throws Exception {
    var repository = new HttpSessionCsrfTokenRepository();
    var get = new MockHttpServletRequest("GET", "/form");
    CsrfToken token = repository.loadDeferredToken(
        get, new MockHttpServletResponse()).get();
    MockHttpSession session =
        (MockHttpSession) get.getSession(false);

    var filter = new CsrfFilter(repository);
    filter.setRequestHandler(
        new CsrfTokenRequestAttributeHandler());
    filter.setAccessDeniedHandler((req, res, ex) ->
        fail("Error handler must not be called when token is valid"));

    var post = new MockHttpServletRequest("POST", "/api/profile");
    post.setSession(session);
    post.addHeader(token.getHeaderName(), token.getToken());
    var response = new MockHttpServletResponse();
    var chain = new MockFilterChain();

    filter.doFilter(post, response, chain);

    assertSame(post, chain.getRequest());
    assertEquals(200, response.getStatus()); // Default mock response.
}
```

This positive test uses the plain handler **deliberately** for a unit scenario, not as a recommendation to switch production to the plain handler. For compressed HTML forms, Spring Security typically uses the XOR handler to mitigate BREACH. To test XOR, retrieve the masked representation from GET's `_csrf` request attribute and submit that exact value on POST in the same session.

**Test boundaries:** `MockFilterChain` confirms whether the filter forwards the request. It does not invoke a real REST controller, prove business-logic status codes, or fully simulate browser cookie policies.

## 11. MockMvc: Verifying JSON Responses in the Real Security Chain

Unit tests verify a handler works when **called**, yet cannot prove beans/configurers attached the handler to the right `CsrfFilter`. `MockMvc` with the Spring Security filter chain catches miswired configurations.

### Sample Endpoints for a Servlet App

Example controller receiving the token exposed by the request handler, plus a state-changing POST endpoint:

```java
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestAttribute;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ExampleProfileController {

    @GetMapping("/csrf")
    ResponseEntity<CsrfInfo> csrf(
            @RequestAttribute("_csrf") CsrfToken token) {

        CsrfInfo body = new CsrfInfo(
            token.getHeaderName(),
            token.getToken());

        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(body);
    }

    @PostMapping("/api/profile")
    ResponseEntity<Void> saveProfile() {
        // Only runs after the request passes security filters.
        return ResponseEntity.noContent().build();
    }

    record CsrfInfo(String headerName, String token) {}
}
```

`GET /csrf` calls `token.getToken()` to **resolve the deferred token on demand**. In Spring Security Servlet 6.x with the XOR handler, `token` returned to the client may be a **masked token**. When a subsequent request sends this token under the right header name, the XOR handler resolves it back to the raw token for `CsrfFilter` comparison.

**Scope note:** if `CsrfFailureAccessDeniedHandler` from section 7 is attached and the default session repository is active, the test needs no custom repository. `@WithMockUser` isolates authentication when testing CSRF behavior; controller rules must permit the test user.

### Testing Response When No Expected Token Exists Yet

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
@WithMockUser(username = "learner")
class CsrfApiResponseIntegrationTest {

    @Autowired
    MockMvc mvc;

    @Test
    void missingCsrfOnApiReturnsJson403() throws Exception {
        mvc.perform(post("/api/profile"))
            .andExpect(status().isForbidden())
            .andExpect(header().string("Cache-Control", "no-store"))
            .andExpect(content().contentTypeCompatibleWith(
                "application/json"))
            .andExpect(jsonPath("$.code")
                .value("CSRF_VALIDATION_FAILED"));
    }
}
```

If the test receives a container HTML error page instead of JSON, the handler may have been attached to `exceptionHandling(...)` by mistake, the request entered a different chain, or the API branch missed `getServletPath()`. When using MockMvc with special servlet mappings, verify the exact servlet path matched by the handler.

### Testing Existing Expected Token with Missing Actual Token

Add this method to the test class above, placing `MockHttpSession` and `MvcResult` imports at the top of the file:

```java
import org.springframework.mock.web.MockHttpSession;
import org.springframework.test.web.servlet.MvcResult;
import static org.junit.jupiter.api.Assertions.assertNotNull;

@Test
void existingSessionStillGetsSameSafeJsonForMissingHeader()
        throws Exception {

    MvcResult issued = mvc.perform(get("/csrf"))
        .andExpect(status().isOk())
        .andReturn();

    MockHttpSession session = (MockHttpSession)
        issued.getRequest().getSession(false);
    assertNotNull(session);

    mvc.perform(post("/api/profile").session(session))
        .andExpect(status().isForbidden())
        .andExpect(jsonPath("$.code")
            .value("CSRF_VALIDATION_FAILED"));
}
```

At this step, the repository already holds an expected token in the session, while the client omitted the CSRF header/parameter. Server-side exception type can differ from the initial missing-token test, yet **the public body stays identical**. To verify the exact exception class, use section 10's direct `CsrfFilter` tests.

### Positive Test: Valid Tokens Still Reach the Controller

The next example uses Jackson to capture the server-issued token, preserves **the same session**, and sends it back in a header:

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import static org.junit.jupiter.api.Assertions.*;

// Addition to class CsrfApiResponseIntegrationTest:
@Autowired
ObjectMapper mapper;

@Test
void validCsrfTokenCanReachEndpoint() throws Exception {
    MvcResult issued = mvc.perform(get("/csrf"))
        .andExpect(status().isOk())
        .andReturn();

    JsonNode tokenInfo = mapper.readTree(
        issued.getResponse().getContentAsString());
    String headerName = tokenInfo.path("headerName").asText();
    String tokenValue = tokenInfo.path("token").asText();
    assertFalse(headerName.isBlank());
    assertFalse(tokenValue.isBlank());

    MockHttpSession session = (MockHttpSession)
        issued.getRequest().getSession(false);
    assertNotNull(session);

    mvc.perform(post("/api/profile")
            .session(session)
            .header(headerName, tokenValue))
        .andExpect(status().isNoContent());
}
```

Assumptions of the snippet:

- All test `import` statements sit at **the top of the file**, not between methods.
- The repository is the session-backed `HttpSessionCsrfTokenRepository`.
- `CsrfFilter`'s request handler decodes the token representation exposed by `/csrf` (typically masked/XOR by default).
- `POST /api/profile` exists, returns `204`, and the test user is authorized.

If the application uses `CookieCsrfTokenRepository`, preserve the expected token via **cookies** instead of just session state; if an SPA handler reads raw cookies from headers, submit a **raw token** matching the contract rather than assuming JSON masked tokens fit every handler.

### A Test with a Wrong Token

```java
@Test
void wrongTokenDoesNotBecomeAnAuthorizationError()
        throws Exception {
    MvcResult issued = mvc.perform(get("/csrf"))
        .andExpect(status().isOk())
        .andReturn();

    MockHttpSession session = (MockHttpSession)
        issued.getRequest().getSession(false);

    mvc.perform(post("/api/profile")
            .session(session)
            .header("X-CSRF-TOKEN", "invalid-client-token"))
        .andExpect(status().isForbidden())
        .andExpect(jsonPath("$.code")
            .value("CSRF_VALIDATION_FAILED"));
}
```

This adds to the test class above. If the repository/handler renamed the header, replace `X-CSRF-TOKEN` with metadata from the token; the goal is testing **a wrong value**, not header-naming errors.

## 12. Testing Authorization Errors Without Confusing Them with CSRF Failures

A genuinely useful test case is **a request with a valid CSRF token yet insufficient user permissions**. It must not return `CSRF_VALIDATION_FAILED` from `CsrfFilter`.

For example, in an app where `/api/admin/reports` requires `ROLE_ADMIN`:

```java
http.authorizeHttpRequests(auth -> auth
    .requestMatchers("/csrf").permitAll()
    .requestMatchers("/api/admin/**").hasRole("ADMIN")
    .anyRequest().authenticated());
```

Test using a regular user, **sending a valid token**, and verify the response follows the application's authorization rules:

```text
1. GET /csrf and preserve session; token is exposed.
2. POST /api/admin/reports with valid token.
3. CsrfFilter lets the request through.
4. AuthorizationFilter rejects for lacking ROLE_ADMIN.
5. Frontend must not blindly treat this error as CSRF.
```

The status may still be `403`, yet the response from the authorization handler can differ from the JSON configured on our CSRF handler. For a strict API contract, configure `exceptionHandling(...)` for authorization **with a different error code** such as `ACCESS_DENIED`, then test directly to prove frontends distinguish them.

**Never use this test to prove missing CSRF**, because without a valid CSRF token the request is blocked before admin permissions are even evaluated.

## 13. When Using `spring-security-test`'s `.with(csrf())` Helper

Controller tests often write:

```java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.csrf;

// Illustrative inside a test with MockMvc:
mockMvc.perform(post("/api/profile").with(csrf()));
mockMvc.perform(post("/api/profile")
    .with(csrf().useInvalidToken()));
```

This helper is convenient for checking endpoints requiring CSRF, yet **does not prove** the browser flow of fetching a token from `GET /csrf`, keeping cookies/sessions, and submitting raw/masked tokens via the right channel. For this lesson on `AccessDeniedHandler`, tests should also verify **status, `Content-Type`, JSON error code, and that the handler was invoked on the right security chain**.

A `.with(csrf().useInvalidToken())` test checks that the request is rejected, yet does not prove by itself that the failure entered `CsrfFilter`'s handler rather than another filter. Assert on `code` and/or capture the exception with a test handler at the filter layer.

## 14. What Should the Frontend Do on Receiving `CSRF_VALIDATION_FAILED`?

Even with a stable API error code, the frontend **must not automatically replay every POST** upon seeing `403`. Side-effecting requests like placing orders, payments, or account updates need explicit retry policies to avoid duplicate actions when the client cannot tell whether the prior request succeeded.

For an SPA using tokens issued by `GET /csrf`:

```mermaid
flowchart TD
    A["SPA sends POST with CSRF token"] --> B{"Response succeeded?"}
    B -- "Yes" --> C["Update UI"]
    B -- "No" --> D{"403 with code CSRF_VALIDATION_FAILED?"}
    D -- "No" --> E["Handle according to other error type"]
    D -- "Yes" --> F["Mark current token/form as potentially stale"]
    F --> G["Verify user still has a session and can bootstrap token"]
    G --> H["GET /csrf per designed protocol"]
    H --> I["Present safe resubmit option"]
    I --> J["Resubmit only if permitted and user confirms"]
```

JavaScript example using an error-parsing helper without assuming every `403` is JSON:

```javascript
async function readApplicationError(response) {
  const type = response.headers.get("Content-Type") ?? "";
  if (!type.includes("application/json")) {
    return null;
  }
  return response.json().catch(() => null);
}

async function submitProfile(displayName, csrf) {
  const response = await fetch("/api/profile", {
    method: "POST",
    credentials: "same-origin",
    headers: {
      "Content-Type": "application/json",
      [csrf.headerName]: csrf.token
    },
    body: JSON.stringify({ displayName })
  });

  if (response.ok) {
    return { ok: true };
  }

  if (response.status === 403) {
    const error = await readApplicationError(response);
    if (error?.code === "CSRF_VALIDATION_FAILED") {
      return {
        ok: false,
        reason: "csrf",
        nextAction: "request-new-csrf-and-confirm-resubmit"
      };
    }
  }

  return {
    ok: false,
    reason: "other",
    status: response.status
  };
}
```

`csrf.headerName` and `csrf.token` in this example must come from the token source designed by the server. With `HttpSessionCsrfTokenRepository` + XOR handler, JSON tokens may be **masked**. With `CookieCsrfTokenRepository` and a raw-header SPA, tokens may be read from cookies. **Never convert raw/masked representations in the browser** unless your protocol explicitly calls for it.

When a user logs in or out, the CSRF strategy may clear old tokens. Design an explicit `GET /csrf` step to obtain the current token before the next unsafe request. Do not expect every public GET to issue a token, since `DeferredCsrfToken` can load lazily.

### How Should HTML Forms Report It?

For server-rendered MVC forms, instead of returning tokens or stack traces, an error page can explain:

> Your form or session may have expired. Please reload the page and try submitting again.

Never state "your account is under attack" solely from a single bad-token request: causes include session timeouts, stale tabs, blocked cookies, renamed headers, or raw/masked integration bugs.

## 15. Diagnosing When CSRF Failures Bypass the Expected Handler

| Symptom | Hypothesis to Check | Action |
| --- | --- | --- |
| API returns `403` with HTML body instead of JSON | Handler not attached to the right `CsrfFilter`, route not recognized as API, or proxy rewrote body | Inspect chain, `servletPath`, MockMvc test, and gateway |
| Body contains `ACCESS_DENIED` instead of `CSRF_VALIDATION_FAILED` | Error came from authorization or general handler | Inspect actual filter and exception |
| Controller still runs after POST missing token | CSRF disabled, URL ignored, matcher skipped, or hit a different chain | Check first matching `SecurityFilterChain` and `CsrfFilter` |
| POST missing token gets `302` | Authentication entry point or custom redirect | Inspect `Location`, chain, and filter ordering |
| Tokenless GET receives JSON CSRF error | Custom method matcher or request rewritten to unsafe method | Inspect actual method and CSRF matcher |
| POST with valid token still returns `403` | Authorization or another filter rejected | Send valid request in test and compare error codes |
| `OPTIONS` preflight fails | CORS rejected before actual POST | Check allowed origins, methods, headers, credentials |
| JSON error leaks token or exception name | Handler used `exception.getMessage()` or serialized exception | Return fixed body and write secret-leak tests |
| Error response is cached | Misconfigured caching in handler/container/proxy | Verify `Cache-Control: no-store` and gateway |
| HTML form fails after session expires | Expected token in session was lost | Reload form, check cookies/session and login/logout |
| Matching `XSRF-TOKEN` cookie and header still fail | Handler expects masked while SPA sends raw | Inspect request handler and token contract |
| Fails only after deploy / load balancing | Unshared session state, stale client still using old header name | Check session store, sticky sessions, frontend assets |

### Useful Debugging Sequence

1. **URL, method, and security chain:** which `SecurityFilterChain` handles the request? Which `CsrfFilter` was created?
2. **Expected token:** does the repository read from `HttpSession`, `XSRF-TOKEN` cookie, or another store? Was it found for this request?
3. **Actual token:** is there a header or form parameter matching `CsrfToken.getHeaderName()`/`getParameterName()`?
4. **Token representation:** did the client send raw or masked? Does the active `CsrfTokenRequestHandler` use the plain or XOR resolver?
5. **Originating exception and filter:** was it `MissingCsrfTokenException`, `InvalidCsrfTokenException`, authorization, or another failure?
6. **Handler and response:** was the handler attached to `CsrfFilter`, did the API route match, was the response already committed, or did a gateway rewrite it?
7. **Lifecycle:** login/logout, cleared tokens, session timeout, cookie scope, CORS, reverse proxies, and multiple nodes.

Controlled logging can be enabled in development:

```properties
logging.level.org.springframework.security.web.FilterChainProxy=DEBUG
logging.level.org.springframework.security.web.csrf=TRACE
```

Inspect logs for which filter processed the request and the exception class; **never copy token values, session cookies, or `Authorization` headers into support tickets**. Some library exception messages can contain token values or client-supplied strings; avoid printing raw messages and stack traces to broadly accessible places.

### Safe Telemetry

A CSRF telemetry event might record:

```text
event=csrf_rejected
route=/api/profile
method=POST
reason_class=InvalidCsrfTokenException
has_csrf_header=false
chain=api
correlation_id=<random-non-secret-id>
```

This is illustrative data **containing no real tokens**. In production, cap cardinality and normalize routes—never place full client-controlled URIs or query strings into metric labels or logs to avoid data leakage and log injection. If using a correlation ID, make sure it is never a session ID or auth token.

## 16. Implementation Pitfalls to Avoid

| Pitfall | Why It Is Problematic | Better Approach |
| --- | --- | --- |
| Returning `exception.getMessage()` in JSON | Can leak raw/actual tokens and internal details | Use a generic error code and message |
| Catching `CsrfException` in `@RestControllerAdvice` and thinking it's enough | CSRF usually blocks requests before MVC | Configure the handler on `CsrfFilter` |
| Setting only `http.exceptionHandling(...)` | Does not guarantee replacing CSRF filter's dedicated handler | Attach and test `CsrfFilter.setAccessDeniedHandler(...)` |
| Redirecting all CSRF failures to `/login` | Hides root cause, causes loops, breaks API contracts | Return HTTP 403 and guide token/form refresh |
| Disabling `.csrf(...)` to stop `403` on APIs | Strips defense for auto-sent credential requests | Fix cookies, headers, and request handler |
| Returning a new expected token inside error responses | May let untrusted clients/actors grab secrets out of context | Issue tokens via controlled bootstrap flows |
| Returning status `200` with `success=false` | Breaks HTTP semantics and telemetry | Keep `403` |
| Auto-retrying every POST after `403` | Risks duplicate side effects and hides permission errors | Inspect error code; retry only under safe design |
| Sharing one handler across chains without testing | APIs and MVC may receive the wrong response body | Test every route and chain |
| Logging full exception messages or request bodies | Can capture tokens and sensitive data | Log class, presence flags, normalized route, correlation ID |
| Parsing tokens out of JSON bodies in handlers without review | Reading bodies in filters can disrupt controllers | Stick to headers/forms per standard contracts |

**Crucially:** never allow a bad-token request to continue inside an error handler. The purpose of `AccessDeniedHandler` is writing a **rejection response**, not "retrying processing" through a controller.

## 17. Relationship with CORS, CSP, HSTS, Sessions, and Other Defenses

A CSRF `AccessDeniedHandler` does not replace the module's other barriers:

| Defense Layer | Relationship with CSRF Failures |
| --- | --- |
| **CORS** | Browsers can block preflight before POST; that is not necessarily a `CsrfFilter` error |
| **CSP and XSS defenses** | Malicious same-origin scripts can steal and use tokens; error handlers do not stop XSS |
| **Security headers** | Help browsers enforce protective policies; error handlers must not strip configured headers |
| **HTTPS/HSTS** | Protects transport and reduces token/cookie leakage; cannot fix wrong header names |
| **`Secure`/`HttpOnly`/`SameSite` cookies** | Affect retention, sending, and JS visibility; treat CSRF and auth cookies separately |
| **HTTP firewall** | May reject unusual requests before or outside CSRF checks; status/body can differ |
| **Session management** | Timeouts, logout, and token invalidation can expire old client tokens |
| **Authentication and authorization** | Can also return `401`/`403`, requiring distinct error codes if clients must differentiate |

### Why Shouldn't `OPTIONS` Failures Be Blamed on CSRF Immediately?

Under the default matcher, `CsrfFilter` exempts `GET`, `HEAD`, `OPTIONS`, and `TRACE`. An `OPTIONS` request carrying `Access-Control-Request-Headers: X-XSRF-TOKEN` can be rejected by **CORS** because the origin or header is disallowed. When preflight fails, the browser **never sends the actual POST**, so the CSRF error handler is never invoked.

### Must You Disable `HttpOnly` on the Session Cookie to Handle 403?

No. An SPA may need JavaScript to read the **CSRF** cookie (`XSRF-TOKEN`) when using `CookieCsrfTokenRepository.withHttpOnlyFalse()`. Authentication cookies like `JSESSIONID` must stay protected independently; JavaScript never needs to read the session ID to send a CSRF header.

### Do Not Strip Security Headers from Error Responses

When a handler writes JSON or calls `sendError`, never accidentally wipe out security headers added by filters or proxies—such as `X-Content-Type-Options`, CSP, or HSTS over HTTPS. Which headers appear depends on routes, schemes, chains, proxies, and project policies. **Test over real HTTP/HTTPS** before assuming error responses retain all required headers.

### Servlet Differs from Reactive

Code in this lesson targets Servlet: `HttpServletRequest`, `CsrfFilter`, `HttpSecurity`, and `org.springframework.security.web.access.AccessDeniedHandler`. In WebFlux, use `ServerHttpSecurity`, `CsrfWebFilter`, reactive types, and reactive error handling. You cannot plug a Servlet `CsrfFilter` or Servlet `AccessDeniedHandler` into `ServerHttpSecurity`.

## 18. Scenario-Based Practice Exercises

### Exercise A — Stable JSON 403

Create a Spring Boot Servlet app with `POST /api/profile`, enable CSRF, and attach `CsrfFailureAccessDeniedHandler` to `CsrfFilter`. Send three requests:

1. POST without a token when the repository has not stored a token yet.
2. POST in a session that already has an expected token, omitting the actual token.
3. POST in a session that already has an expected token, sending an invalid actual token.

**Requirements:** all three return HTTP `403` with the same `code = CSRF_VALIDATION_FAILED`; responses contain no raw tokens, masked tokens, session IDs, or exception messages. Use unit tests capturing the exception type to observe that the three cases **do not necessarily produce the same exception class**.

### Exercise B — Distinguishing CSRF from Authorization

Add a `POST /api/admin/report` endpoint requiring an admin role. Fetch a valid token, then send the request as an account lacking `ROLE_ADMIN`. Identify which filter rejects it and configure authorization's public error code to be **distinct** from `CSRF_VALIDATION_FAILED`. Never modify CSRF tokens trying to "fix permissions."

### Exercise C — Shared Chain for MVC Forms and APIs

Create a `POST /account/email` form and a `POST /api/profile` JSON endpoint, both missing CSRF tokens:

- The API must receive `403` with the agreed JSON payload.
- The form must receive `403` and an appropriate error page, without turning into `200` or an arbitrary login redirect.
- Prove neither controller executes side effects.
- Verify `getServletPath()` and how the app partitions `/api/**`.

### Exercise D — Valid Tokens Keep Working

Create `GET /csrf` explicitly accessing `_csrf.token`, preserve the session, then POST with the issued token. Verify valid requests **reach the controller** without triggering the error handler. Repeat with an invalid token to ensure the handler still fires on bad requests.

### Exercise E — Legacy Clients After Cookie/Header Rename

Switch `XSRF-TOKEN`/`X-XSRF-TOKEN` to custom names in an SPA. Simulate one tab with old JavaScript still sending the old header and one updated tab. Design:

- Telemetry logging only **the expected header name and header presence**, never tokens.
- A generic `403` error response leaking neither cookies nor tokens.
- UI prompting a reload and proper token bootstrap.
- A rollout plan minimizing disruption without turning off CSRF.

### Exercise F — CORS Preflight vs. CSRF Errors

From a cross-origin frontend, send a POST carrying a custom CSRF header. Intentionally omit that header from CORS config to observe preflight failure. Then allow the header for the specific origin. Prove the initial failure **is not** `InvalidCsrfTokenException` because the actual POST was never sent.

## 19. Self-Check Questions

1. What is `AccessDeniedHandler`'s job once `CsrfFilter` detects an invalid token?
2. Why is sharing the `403` status insufficient to conclude a request failed due to CSRF?
3. How do `MissingCsrfTokenException` and `InvalidCsrfTokenException` differ in terms of **expected token** state?
4. Why can a missing CSRF HTTP header still yield `InvalidCsrfTokenException`?
5. Why does `http.exceptionHandling(...).accessDeniedHandler(...)` not guarantee overriding `CsrfFilter`'s response?
6. Why is `@RestControllerAdvice` not a reliable place to handle errors raised by `CsrfFilter`?
7. In the JSON handler example, why must `exception.getMessage()` never be emitted?
8. Why should APIs return `code = CSRF_VALIDATION_FAILED` instead of asking frontends to parse error message prose?
9. Why should a CSRF error handler never generate or return a fresh raw token in a JSON error response?
10. When sharing one chain between MVC forms and JSON APIs, what criteria should determine differing responses?
11. How do you write a unit test proving the handler never leaks tokens in responses? How should you test both missing and invalid cases?
12. How do you use `MockFilterChain` to prove invalid-token requests never continue?
13. When should you write a MockMvc test instead of testing `AccessDeniedHandler` directly alone?
14. If a valid `POST` test still receives `CSRF_VALIDATION_FAILED`, in what order do you inspect repository, request handler, and session?
15. Why must frontends not automatically retry every POST upon encountering a CSRF error?
16. After login/logout or session timeout, how should CSRF token re-issuance behave?
17. Does an `OPTIONS` request rejected by CORS necessarily enter `CsrfFilter`'s `AccessDeniedHandler`?
18. How do you verify CSRF error responses do not drop essential security headers over HTTPS/reverse proxies?

## 20. Pre-Handover Checklist

| Item | Must Confirm |
| --- | --- |
| Handler placement | Attached to the `CsrfFilter` actually handling protected routes |
| Security chain | Both APIs and MVC use the right chains/configs |
| HTTP status | Failed CSRF requests return `403`, never `200` |
| API body | Stable error code, generic message, `Content-Type: application/json` |
| Data leakage | No tokens, session IDs, stack traces, or exception messages |
| Cache | Error responses carry `Cache-Control: no-store` |
| MVC error page | No token leakage; no improper login redirects |
| Token rules | Raw/masked tokens and cookies/headers/form parameters align |
| Negative tests | Missing expected token, missing/wrong actual token, stale token |
| Positive tests | Valid tokens proceed to the controller |
| Authorization distinction | `403` from authorization is never tagged with CSRF error codes |
| CORS and cookies | Real browsers send cookies/CSRF headers; preflight works |
| Login/logout | Clients have a flow to fetch fresh tokens after auth state changes |
| Production logging | No secret values logged; correlation ID and normalized routes present |
| Servlet/Reactive | Handlers/filters from the two stacks are never mixed |

**Remember:** **A CSRF `AccessDeniedHandler` is the component that builds the response after `CsrfFilter` determines a request lacks or sent an invalid token.** It must return a safe status and body, **blocking the request from proceeding and never leaking tokens**. To configure this properly in Spring Security Servlet, attach the handler to **`CsrfFilter` itself**, verify with unit tests and MockMvc, distinguish CSRF from authorization failures, and preserve CORS, CSP, HTTPS, security headers, and session defenses.
