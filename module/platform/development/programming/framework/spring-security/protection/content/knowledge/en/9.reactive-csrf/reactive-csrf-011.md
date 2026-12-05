# ServerAccessDeniedHandler and CSRF Error Handling

> **Chapter:** Reactive CSRF  
> **Scope:** Spring Security **WebFlux**, `CsrfWebFilter`, `ServerAccessDeniedHandler`, and `ServerHttpSecurity.CsrfSpec.accessDeniedHandler(...)`.  
> **Goal:** Distinguish CSRF `403` from authentication/authorization failures; return helpful JSON or HTML responses without leaking tokens; test the rejection path right at the security filter.

In the `SPRING_SECURITY_HTTP_PROTECTION` module, learners apply Spring Security's HTTP and browser defense layers, from CSRF, CORS, security headers, CSP, and HSTS to HTTP firewall and session protection. Learners configure both Servlet and Reactive, test attack scenarios, and diagnose deployment security conflicts. This article focuses on a practical question in **Reactive/WebFlux**: why does a `POST` request return `403 Forbidden` before reaching the controller, and how can you return a consistent message to the frontend **without weakening CSRF protection**?

## 1. The CSRF Rejection Flow in WebFlux

Browsers can automatically send authentication cookies on a request triggered by a malicious website. CSRF protection requires legitimate frontends to **explicitly send a token** in a header or form parameter alongside the relevant cookie/session. `CsrfWebFilter` verifies the token before allowing an unsafe request to proceed.

```mermaid
flowchart TD
    A["HTTP request reaches SecurityWebFilterChain"] --> B["CsrfWebFilter checks matcher"]
    B --> C{"Does request require CSRF?"}
    C -- "No: default GET/HEAD/OPTIONS/TRACE" --> D["Continue security chain"]
    C -- "Yes: POST/PUT/PATCH/DELETE..." --> E["Repository loads expected token"]
    E --> F["Request handler reads actual token from header/form"]
    F --> G{"Is actual valid and matching expected?"}
    G -- "Yes" --> D
    G -- "No: missing/wrong/expired" --> H["CsrfException (AccessDeniedException)"]
    H --> I["CSRF ServerAccessDeniedHandler"]
    I --> J["HTTP 403 or custom response"]
    D --> K["Authentication / Authorization / Controller"]
```

By default, when a CSRF token is invalid, `CsrfWebFilter`'s handler returns **HTTP 403 Forbidden**. This response does not necessarily mean the user is logged in and lacks permissions; an unauthenticated request missing a CSRF token can also be rejected at the CSRF step before other authentication/authorization processing runs.

Common causes:

| Scenario | Failure Path |
| --- | --- |
| `POST /profile` lacks header/form token | `CsrfWebFilter` finds no valid actual token → CSRF denied. |
| `POST /profile` has wrong token | Token mismatches expected token in repository → CSRF denied. |
| Token from an old session after session expiration | Current session's repository has no matching expected token → CSRF denied. |
| SPA sends raw cookie token to default XOR handler | Token format mismatches decoding mechanism → may trigger CSRF denied. |
| Authenticated user lacks `ADMIN` role | **Authorization denied**, not a CSRF error if the token was valid. |
| Cross-origin browser fails `OPTIONS` preflight | Usually **CORS**; the actual POST request may never have been sent. |

**Never treat every `403` as CSRF.** Accurate diagnosis requires knowing the security chain, the rejecting filter, the HTTP method, and the token path.

## 2. The `ServerAccessDeniedHandler` Contract

The WebFlux interface resides in package:

```java
org.springframework.security.web.server.authorization.ServerAccessDeniedHandler
```

Signature:

```java
public interface ServerAccessDeniedHandler {
    Mono<Void> handle(
        ServerWebExchange exchange,
        AccessDeniedException denied);
}
```

Significance of the two parameters:

- `ServerWebExchange exchange`: the current request and response; used to inspect method/path, set HTTP status and response headers, and write the response body.
- `AccessDeniedException denied`: the security exception denying access. In the Reactive CSRF flow, Spring Security provides `org.springframework.security.web.server.csrf.CsrfException` **extending `AccessDeniedException`**.

The `Mono<Void>` return value represents **completing the HTTP response operation**, not a body DTO object. If the handler wants to write JSON/HTML, it must return the `Mono<Void>` from `ServerHttpResponse.writeWith(...)` for WebFlux to subscribe. Never call `block()` on the event loop or `subscribe()` manually and return `Mono.empty()`: that risks writing a body after the response is already committed.

Spring Security includes `HttpStatusServerAccessDeniedHandler`, which takes an `HttpStatus` in its constructor and sets that status. The default CSRF handler is equivalent to returning `403`; if you only need the status code without a custom body, **keeping the default** is the simplest, lowest-risk option.

### Notes on Exceptions in Reactive vs. Servlet

| WebFlux | Servlet |
| --- | --- |
| `org.springframework.security.web.server.csrf.CsrfException` | `org.springframework.security.web.csrf.CsrfException` |
| `ServerAccessDeniedHandler` | `AccessDeniedHandler` |
| `ServerWebExchange` | `HttpServletRequest`/`HttpServletResponse` |
| `ServerHttpSecurity.CsrfSpec` | `HttpSecurity`/`CsrfConfigurer` |
| `Mono<Void>` | Synchronous Servlet handler operation |

**Do not import `InvalidCsrfTokenException` or `MissingCsrfTokenException` from the Servlet package** expecting WebFlux to emit those subtypes. In WebFlux, stick to the Reactive `CsrfException`/`AccessDeniedException` contract and the API of your deployed version. In particular, **never return `denied.getMessage()` to the client**, as internal messages may expose sensitive details or vary across versions.

## 3. Two Handler Configuration Points with Similar Names but Different Purposes

Spring Security WebFlux exposes two easily confused hooks:

| Configuration Point | Which Case Does It Handle? | Meaning |
| --- | --- | --- |
| `http.csrf(csrf -> csrf.accessDeniedHandler(...))` | **Invalid CSRF token** inside `CsrfWebFilter` | Registers the handler for the CSRF rejection path. |
| `http.exceptionHandling(errors -> errors.accessDeniedHandler(...))` | **Access denied at the security exception translation layer**, such as authenticated user lacking permissions | Formats standard authorization-denied responses. |
| `http.exceptionHandling(errors -> errors.authenticationEntryPoint(...))` | **Authentication required**, such as request lacking valid credentials | Can return `401` for APIs or redirect to login for forms. |

The first two handlers **both implement `ServerAccessDeniedHandler`**, yet sit at **different positions in the filter chain**. To customize CSRF errors accurately, **register the handler inside `csrf(...)`**, rather than only changing `exceptionHandling(...)` and assuming it covers every case.

Conceptual configuration code:

```java
http
    .csrf(csrf -> csrf
        .accessDeniedHandler(csrfDeniedHandler))
    .exceptionHandling(errors -> errors
        .accessDeniedHandler(generalAccessDeniedHandler));
```

Here `csrfDeniedHandler` only handles CSRF rejections driven by `CsrfWebFilter`, whereas `generalAccessDeniedHandler` handles authorization failures at the exception translation step. **Never indiscriminately return `401` for all CSRF errors**, or use a single generic `403` handler that assumes the account lacks roles.

### Can `@RestControllerAdvice` Catch All CSRF Errors?

Do not rely on `@ExceptionHandler(CsrfException.class)` in a controller advice as the primary mechanism for CSRF errors. `CsrfWebFilter` handles requests **before controllers** and has its **own access denied handler**; errors can be converted directly into an HTTP response within the security chain instead of flowing through controller advice.

If you want consistent CSRF error messages, configure `csrf(...).accessDeniedHandler(...)`. Controller advice remains useful for validation or business errors thrown inside controllers, not as a replacement for security handlers.

## 4. Minimal Configuration: Keeping the Default `403`

Applications may not need custom error-handling code at all. The configuration below allows access to token endpoints, protects write requests, and uses Spring Security's default behavior:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers("/csrf", "/login", "/assets/**").permitAll()
                .anyExchange().authenticated())
            .formLogin(Customizer.withDefaults())
            .csrf(Customizer.withDefaults())
            .build();
    }
}
```

`csrf(Customizer.withDefaults())` merely states intent: CSRF is enabled by default in WebFlux. Under the default matcher, `GET`, `HEAD`, `OPTIONS`, and `TRACE` need no token; `POST`, `PUT`, `PATCH`, and `DELETE` require a token. `permitAll()` on `/login` **does not disable CSRF** for `POST /login`.

To preserve `403` while specifying the handler explicitly:

```java
import org.springframework.http.HttpStatus;
import org.springframework.security.web.server.authorization.HttpStatusServerAccessDeniedHandler;

// Replace .csrf(Customizer.withDefaults()) in the builder:
.csrf(csrf -> csrf.accessDeniedHandler(
    new HttpStatusServerAccessDeniedHandler(HttpStatus.FORBIDDEN)))
```

Never return `200 OK` to mask token errors: clients, gateways, telemetry, and tests must distinguish successful requests from rejected ones.

## 5. Customizing JSON `403` Responses for APIs/SPAs

An API may want frontends to receive a stable error code such as `CSRF_REJECTED`, rather than an empty response or default HTML. This helps the UI display a useful message **without leaking tokens**.

Example response:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/json
Cache-Control: no-store

{"code":"CSRF_REJECTED","message":"Unable to verify request. Please reload the page and try again."}
```

The body is a **static message containing no client-controlled data**. Applications can choose localized text, while this illustration uses a clean static string without complex escaping or localization logic.

### 5.1. Implementing `JsonCsrfAccessDeniedHandler`

```java
import java.nio.charset.StandardCharsets;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.web.server.authorization.ServerAccessDeniedHandler;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

public final class JsonCsrfAccessDeniedHandler
        implements ServerAccessDeniedHandler {

    private static final String BODY =
        "{\"code\":\"CSRF_REJECTED\","
        + "\"message\":\"Unable to verify request. Please reload the page and try again.\"}";

    @Override
    public Mono<Void> handle(
            ServerWebExchange exchange, AccessDeniedException denied) {

        var response = exchange.getResponse();
        response.setStatusCode(HttpStatus.FORBIDDEN);
        response.getHeaders().setContentType(MediaType.APPLICATION_JSON);
        response.getHeaders().setCacheControl(CacheControl.noStore());

        // Create a fresh DataBuffer for the current response on each call.
        byte[] bytes = BODY.getBytes(StandardCharsets.UTF_8);
        var dataBuffer = response.bufferFactory().wrap(bytes);
        return response.writeWith(Mono.just(dataBuffer));
    }
}
```

**Why is this implementation correct?**

1. `response.setStatusCode(HttpStatus.FORBIDDEN)` preserves proper HTTP semantics.
2. `Content-Type: application/json` tells clients the response structure.
3. `Cache-Control: no-store` avoids caching error responses tied to a user's security state.
4. `response.writeWith(Mono.just(dataBuffer))` returns the **body-writing publisher** to WebFlux without blocking the event loop.
5. The body **omits `denied.getMessage()`**, expected tokens, actual tokens, cookies, session IDs, and user details.

The handler does not need to call `exchange.getResponse().setComplete()` **after** returning `writeWith(...)`; writing the response already represents completion. Avoid writing the body twice or creating parallel response-writing publishers.

### 5.2. Registering the Handler Properly in `CsrfSpec`

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.authorization.ServerAccessDeniedHandler;

@Configuration
@EnableWebFluxSecurity
class ApiCsrfSecurityConfig {

    @Bean
    ServerAccessDeniedHandler jsonCsrfDeniedHandler() {
        return new JsonCsrfAccessDeniedHandler();
    }

    @Bean
    SecurityWebFilterChain securityWebFilterChain(
            ServerHttpSecurity http,
            ServerAccessDeniedHandler jsonCsrfDeniedHandler) {

        return http
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers("/csrf", "/login").permitAll()
                .anyExchange().authenticated())
            .csrf(csrf -> csrf
                .accessDeniedHandler(jsonCsrfDeniedHandler))
            .build();
    }
}
```

This is an **alternative** to the configuration in Section 4; do not register two `SecurityWebFilterChain` beans matching the same requests without designing matchers/ordering. The handler bean is reusable because it holds no per-request mutable state.

**Do not put the JSON error handler only in `http.exceptionHandling(...)` and forget `csrf(...)`.** CSRF errors have their own handler hook; if you want authorization errors to return JSON too, configure a separate general access denied handler with a distinct error `code` instead of conflating both causes.

## 6. Forms/HTML: Displaying Errors Safely Without Losing `403` Semantics

For server-rendered pages, you can display a message such as **"The form is no longer valid. Please reload the page and try again."** Never expose raw/masked tokens or session IDs, and never turn a rejected request into a successful action.

A simple handler returning a static HTML page:

```java
import java.nio.charset.StandardCharsets;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.web.server.authorization.ServerAccessDeniedHandler;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

final class HtmlCsrfAccessDeniedHandler
        implements ServerAccessDeniedHandler {

    private static final String PAGE = """
        <!doctype html>
        <html lang="en">
          <head><meta charset="utf-8"><title>Invalid Request</title></head>
          <body>
            <h1>Unable to verify form</h1>
            <p>Please reload the page to get a fresh form and try again.</p>
          </body>
        </html>
        """;

    @Override
    public Mono<Void> handle(
            ServerWebExchange exchange, AccessDeniedException denied) {

        var response = exchange.getResponse();
        response.setStatusCode(HttpStatus.FORBIDDEN);
        response.getHeaders().setContentType(MediaType.TEXT_HTML);
        response.getHeaders().setCacheControl(CacheControl.noStore());

        return response.writeWith(Mono.just(
            response.bufferFactory().wrap(PAGE.getBytes(StandardCharsets.UTF_8))));
    }
}
```

The example uses a **Java text block (Java 15+)**; for older Java versions, convert to standard concatenated strings. The HTML content is **static**; if you include a request ID or path, escape it appropriately for the context to avoid reflected XSS.

You can dispatch HTML vs. JSON handlers by route or `Accept` header. However, **never trust `Accept: text/html` as an authentication signal**, and never let clients choose a flow that bypasses CSRF. That only selects **the error response format**, never altering matcher or token-validation outcomes.

For a rejected HTML form, **do not automatically replay the POST action** after fetching a new token. Let the user review the form and submit explicitly, especially for transactions with side effects.

## 7. Distinguishing CSRF `403`, Authorization `403`, and Unauthenticated `401`

The status code alone is insufficient to determine the root cause. Look at **when rejection occurs** and which handler was invoked:

| Example | Mechanism Likely Handling It | Typical Result |
| --- | --- | --- |
| `POST /api/profile` missing CSRF token | `CsrfWebFilter` → **CSRF denied handler** | `403`, body `CSRF_REJECTED` if customized. |
| `POST /api/profile` with wrong token | `CsrfWebFilter` → **CSRF denied handler** | `403`. |
| `GET /admin` unauthenticated | Security chain's authentication entry point | `401` for APIs or login redirect for form login. |
| `GET /admin` authenticated, missing `ADMIN` role | Exception handling access denied handler | Typically `403`, **not CSRF**. |
| `POST /admin` missing role **and** missing token | May be blocked early by CSRF | Cannot infer authorization failure from `403` alone. |
| `OPTIONS` preflight with disallowed origin/header | CORS layer | Browser may block before sending actual POST. |
| API request with failed `Authentication` | Authentication mechanism/entry point | `401`/redirect or configured custom response. |

To also format **authorization** errors, for example in a separate configuration:

```java
import org.springframework.http.HttpStatus;
import org.springframework.security.web.server.authorization.HttpStatusServerAccessDeniedHandler;

// Applied inside the http builder, independently of .csrf(...):
.exceptionHandling(errors -> errors
    .accessDeniedHandler(
        new HttpStatusServerAccessDeniedHandler(HttpStatus.FORBIDDEN)))
```

The snippet above only customizes permission-denied errors and **does not replace** `csrf(...).accessDeniedHandler(...)`. `ServerAuthenticationEntryPoint` is yet another separate contract for requests needing authentication. Never force every failure into a single `CSRF_REJECTED` code, as that misleads the frontend and hides authorization bugs.

## 8. How Frontends Handle `CSRF_REJECTED`

For an SPA, receiving `403` with error code `CSRF_REJECTED` is a signal to **re-establish the token**, not a signal to bypass protection. A simple example:

```javascript
async function requestCsrfToken() {
  const response = await fetch("/csrf", {
    credentials: "same-origin",
    cache: "no-store"
  });
  if (!response.ok) throw new Error("Failed to fetch CSRF token");
  return response.json(); // {headerName, parameterName, token}
}

async function updateProfile(payload) {
  const csrf = await requestCsrfToken();
  const response = await fetch("/api/profile", {
    method: "POST",
    credentials: "same-origin",
    headers: {
      "Content-Type": "application/json",
      [csrf.headerName]: csrf.token
    },
    body: JSON.stringify(payload)
  });

  if (response.status === 403) {
    const type = response.headers.get("Content-Type") || "";
    const error = type.includes("application/json")
      ? await response.json().catch(() => null)
      : null;
    if (error?.code === "CSRF_REJECTED") {
      throw new Error("Form session needs to be refreshed before retrying");
    }
    throw new Error("Request rejected for security reasons");
  }
  if (!response.ok) throw new Error("Failed to update profile");
  return response;
}
```

Fetching the token via `GET /csrf` here is an **application contract**: it requires an endpoint publishing `Mono<CsrfToken>` from `ServerWebExchange`, sending the header name and token expected by the request handler, and preserving cookies/sessions. With `WebSessionServerCsrfTokenRepository`, the token depends on the session; after logout or session timeout, you must fetch a fresh token for the current session.

**Never implement an infinite auto-retry loop on `403`.** When a token just expired, the frontend can reload the form or guide the user to fetch a new token and resubmit intentionally. For payments or deletions, protect against unintended duplicate side effects; CSRF errors normally block before the controller, yet retry logic should still respect idempotency and business contracts.

### Why Not Automatically Convert to a `302` Redirect?

With `fetch`, redirects may be followed silently by the browser; JavaScript then receives a login HTML page instead of the expected JSON, making diagnosis harder. If you want the UI to prompt token refresh, **return a consistent `403`** and let the client decide the UX action. For browser forms, return a `403` HTML error page rather than an ambiguous redirect that makes users think their transaction succeeded.

## 9. Testing the Handler Directly with `StepVerifier`

Testing the handler directly verifies HTTP status, headers, and body without starting the full server. JUnit 5 example with `spring-test`, `reactor-test`, and Spring Security:

```java
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.security.web.server.csrf.CsrfException;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.*;

class JsonCsrfAccessDeniedHandlerTest {

    @Test
    void sends403JsonWithoutLeakingExceptionDetails() {
        var exchange = MockServerWebExchange.from(
            MockServerHttpRequest.post("/api/profile"));

        var handler = new JsonCsrfAccessDeniedHandler();
        // Simulated message containing sensitive data that must not leak.
        var denied = new CsrfException("INTERNAL-SENSITIVE-TOKEN");

        StepVerifier.create(handler.handle(exchange, denied))
            .verifyComplete();

        assertEquals(
            HttpStatus.FORBIDDEN, exchange.getResponse().getStatusCode());
        assertEquals(
            MediaType.APPLICATION_JSON,
            exchange.getResponse().getHeaders().getContentType());
        assertEquals(
            "no-store",
            exchange.getResponse().getHeaders().getCacheControl());

        StepVerifier.create(exchange.getResponse().getBodyAsString())
            .assertNext(body -> {
                assertTrue(body.contains("\"code\":\"CSRF_REJECTED\""));
                assertFalse(body.contains("INTERNAL-SENSITIVE-TOKEN"));
            })
            .verifyComplete();
    }
}
```

This is a **response-handler unit test**. It does not prove `CsrfWebFilter` invokes this handler, because the test calls `handle(...)` directly. Add HTTP integration tests to verify the security chain wiring.

## 10. Integration Testing CSRF with `WebTestClient`

Example test controller returning `204 No Content` when business execution is reached:

```java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
class DemoProfileController {

    @PostMapping("/api/profile")
    Mono<ResponseEntity<Void>> update() {
        return Mono.just(ResponseEntity.noContent().build());
    }
}
```

With `spring-security-test`, a `WebTestClient` bound to the application context with `springSecurity()` can verify these scenarios:

```java
// Excerpted test bodies. Static imports:
// SecurityMockServerConfigurers.mockUser and csrf.
// Spring Security config uses .csrf(csrf -> csrf
//     .accessDeniedHandler(new JsonCsrfAccessDeniedHandler())).

// 1. Authenticated user, but request lacks token.
client.mutateWith(mockUser())
    .post().uri("/api/profile")
    .exchange()
    .expectStatus().isForbidden()
    .expectHeader().contentTypeCompatibleWith(MediaType.APPLICATION_JSON)
    .expectBody()
    .jsonPath("$.code").isEqualTo("CSRF_REJECTED");

// 2. Test mutator supplies valid CSRF token.
client.mutateWith(mockUser()).mutateWith(csrf())
    .post().uri("/api/profile")
    .exchange()
    .expectStatus().isNoContent();
```

`mockUser()` ensures the first result is not confused with missing authentication. `csrf()` is a **test mutator**, not how production frontends generate tokens. For the remaining cases, add real HTTP tests using a cookie jar and tokens from `GET /csrf` or forms:

| Scenario | Primary Expectation |
| --- | --- |
| `POST /api/profile` without token | `403` with `CSRF_REJECTED` code; controller is not invoked. |
| `POST` with wrong token while session/cookie is present | `403` CSRF. |
| `POST` with valid token and matching session/cookie | Passes CSRF step; controller can return `204`. |
| `GET /admin` logged in without required role | `403` authorization, **without** `CSRF_REJECTED` from the CSRF handler. |
| `GET /admin` unauthenticated | Authentication entry point: `401` or redirect depending on config. |
| `POST` keeping old token after session timeout | Rejected; client must fetch a fresh token for the current session. |
| Cross-origin frontend with invalid preflight | CORS error; do not infer from CSRF handler codes. |

**Important:** When mocking authorization tests, keep the same security chain and watch filter ordering. For end-to-end tests, use the publisher from the GET request to obtain the token and matching cookies, then submit POST over HTTP; test mutators can miss real browser cookie/XOR/CORS bugs.

## 11. Diagnosing Why `403` Appears

| Symptom | Causes to Check | Resolution |
| --- | --- | --- |
| POST always returns `403` and controller is never reached | Missing or invalid CSRF token | Inspect `CsrfWebFilter`, request headers/forms, and repository. |
| Configured `exceptionHandling(...).accessDeniedHandler(...)`, yet CSRF response did not change | Registered handler at authorization hook instead of CSRF | Use **`csrf(...).accessDeniedHandler(...)`**. |
| `@RestControllerAdvice` does not catch CSRF errors | Security filter runs before controllers | Configure `ServerAccessDeniedHandler` on `CsrfSpec`. |
| SPA has `XSRF-TOKEN` cookie, yet still returns `403` | `X-XSRF-TOKEN` not sent, cookie scope mismatch, or XOR handler rejects raw token | Check cookies/headers and raw vs. masked strategy. |
| Token from `GET /csrf` differs from string in session | Default XOR masking since Spring Security 6 | Send the exact token exposed by the handler; never compare masked strings directly against raw. |
| Fails only after login/logout or session expiration | Old token no longer matches new expected token | Refresh token via GET/view, retaining current cookie/session. |
| JSON body has `_csrf` field, yet still returns `403` | Standard WebFlux handlers read headers or forms, not JSON bodies | Place token in the repository's expected header. |
| Multipart upload with hidden token is rejected | Reading tokens from multipart bodies is disabled by default | Prefer sending a header; enable multipart parsing only when needed. |
| `GET /admin` returns `403` without `CSRF_REJECTED` | Authorization denied | Check roles/permissions and `exceptionHandling`. |
| Browser never sends POST after OPTIONS | CORS preflight failed | Check allowed origins, headers, and credentials. |
| `403` after writing custom response handler returns empty/wrong body | Body-writing publisher not returned, response committed early, or manual `subscribe()` | Return `Mono<Void>` from `writeWith(...)`; never call `subscribe()` manually. |

Review sequence: **HTTP method → security chain → CSRF matcher → repository → actual token from header/form → raw/XOR request handler → CSRF handler vs. authorization handler → returned status/body**. Enable controlled security logging during diagnosis, and avoid saving token values, cookies, session IDs, or full `AccessDeniedException.getMessage()` text in logs or telemetry.

### Non-Leaking Logging and Metrics

In operational environments, record **error category**, HTTP method, normalized route template, request ID, and rejection counts; **never log full URL queries, raw tokens, masked tokens, `Cookie` headers, or `Authorization` headers**. Do not put `denied.getMessage()` into default structured logs because it can contain sensitive strings depending on context/version.

Example event convention:

```text
security_event=csrf_rejected
method=POST
route=/api/profile
status=403
error_code=CSRF_REJECTED
```

If you need to distinguish "session expired" from "wrong token," rely on trustworthy session/repository signals and application-specific tests. **Never conclude with certainty from a `CsrfException` alone** that the user's session expired; it could equally be an attack request or a client sending the wrong token.

## 12. Hands-on Practice and Takeaways

**Exercise:** Build a WebFlux app with `GET /csrf`, `POST /api/profile`, and `GET /admin`. Enable `JsonCsrfAccessDeniedHandler` on `CsrfSpec` while keeping the authorization handler independent. Using `WebTestClient` or a browser, test:

1. POST missing token → **403 `CSRF_REJECTED`**; POST with valid token → reaches controller.
2. POST with wrong token, another session's cookie, or stale token → CSRF error with response leaking no tokens.
3. GET admin with an under-privileged user → authorization error, not masquerading as `CSRF_REJECTED`.
4. On the SPA frontend, after receiving a CSRF error, fetch a new token for the current session and display clear guidance; never retry indefinitely or automatically re-execute sensitive transactions.
5. Verify CORS preflight, session timeout, cookie policies, and XOR masking if the system uses cross-origin frontends or the cookie repository.

**Remember:**

- `ServerAccessDeniedHandler.handle(exchange, denied)` returns **`Mono<Void>`** and can set status, headers, and body before the request finishes.
- **`csrf(...).accessDeniedHandler(...)`** handles CSRF token errors; **`exceptionHandling(...).accessDeniedHandler(...)`** handles permission errors in exception translation. They are not interchangeable.
- **Keep `403` when CSRF is invalid**; return a clear error code to the frontend **without leaking tokens, cookies, or internal exception messages**.
- Controller advice is not a reliable substitute for CSRF error handling in the security filter.
- CSRF must work alongside authentication, authorization, session protection, CORS, CSP, HTTPS, and security headers in `SPRING_SECURITY_HTTP_PROTECTION`.

## Official Documentation

- [Spring Security — CSRF in WebFlux](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html)
- [Spring Security API — ServerHttpSecurity.CsrfSpec](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/config/web/server/ServerHttpSecurity.CsrfSpec.html)
- [Spring Security API — ServerAccessDeniedHandler](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/authorization/ServerAccessDeniedHandler.html)
- [Spring Security API — HttpStatusServerAccessDeniedHandler](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/authorization/HttpStatusServerAccessDeniedHandler.html)
- [Spring Security API — ServerHttpSecurity.ExceptionHandlingSpec](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/config/web/server/ServerHttpSecurity.ExceptionHandlingSpec.html)
- [Spring Security API — CsrfWebFilter](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/csrf/CsrfWebFilter.html)
- [Spring Security API — CsrfException (WebFlux)](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/csrf/CsrfException.html)
- [Spring Security — Reactive CSRF Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/csrf.html)
