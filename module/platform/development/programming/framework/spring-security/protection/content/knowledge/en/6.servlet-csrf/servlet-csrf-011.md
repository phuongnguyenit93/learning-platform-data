# `MissingCsrfTokenException`, `InvalidCsrfTokenException`, and Responses

In **Spring Security Servlet**, a request that fails CSRF verification is typically rejected before the controller runs. Two key exceptions for understanding the root cause are **`MissingCsrfTokenException`** and **`InvalidCsrfTokenException`**. Their names are easily misunderstood: *"missing" does not simply mean the request lacked a header*, and *"invalid" does not only mean the header held a wrong string*. In modern `CsrfFilter` flows, classification also depends on **whether the repository loaded an already-stored expected token or had to generate a new one**.

This lesson belongs to the **CSRF on Servlet** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module. The module covers HTTP/browser defense layers—CSRF, CORS, security headers, CSP, HSTS, the HTTP firewall, and session protection—across Servlet and Reactive stacks, attack testing, and deployment conflict diagnosis. The content below uses **Spring Security Servlet 6.x APIs**; WebFlux has separate Reactive classes and pipelines.

**After this lesson, you will be able to:** explain both exceptions, pinpoint which filter step detects the failure, distinguish stored-token state from client-submitted values, understand why the status is typically HTTP 403, design safe JSON error responses, test with `MockMvc` and `CsrfFilter`, and resolve cookie–header, raw/masked token, session, or CORS conflicts without disabling CSRF protection.

## 1. Real-World Scenario: Both Errors Can Return `403`

Suppose a browser uses a profile management app with this endpoint:

```http
POST /api/profile HTTP/1.1
Host: app.example
Cookie: JSESSIONID=...
Content-Type: application/json

{"displayName":"Learner"}
```

This request can be rejected for lacking a client-sent CSRF token, even with a valid login cookie. Another request sending a header such as:

```http
POST /api/profile HTTP/1.1
Host: app.example
Cookie: JSESSIONID=...
X-CSRF-TOKEN: stale-or-wrong-token
Content-Type: application/json

{"displayName":"Learner"}
```

can receive the exact same status:

```http
HTTP/1.1 403 Forbidden
```

Yet the exception name **is not decided solely by whether the request had or lacked a header**. Ask: **"Did the repository already hold a previously saved expected token?"** When `CsrfFilter` loads the expected token via `DeferredCsrfToken`, Spring Security distinguishes a newly generated token from one loaded out of storage.

| Expected Token State | Client-Submitted Token | Typical Outcome |
| --- | --- | --- |
| Repository **had no token**, had to generate a new one | No header/form token | `MissingCsrfTokenException`, HTTP 403 |
| Repository **had no token**, had to generate a new one | Old or wrong value sent | Can still be `MissingCsrfTokenException`, HTTP 403 |
| Repository **already had a token** | No header/form token | `InvalidCsrfTokenException`, HTTP 403 |
| Repository **already had a token** | Present yet value mismatches | `InvalidCsrfTokenException`, HTTP 403 |
| Repository **already had a token** | Value resolves properly and matches | Passes CSRF; may still be blocked by authorization |

In this table, "already had a token" means **an expected token the repository can read from the current request**—not "JavaScript saw some token value somewhere earlier." A cleared token, missing cookie, or new session can cause the repository to treat the expected token as absent.

## 2. Where Do These Exceptions Sit in Spring Security?

Servlet classes to recognize:

```java
import org.springframework.security.web.csrf.CsrfException;
import org.springframework.security.web.csrf.MissingCsrfTokenException;
import org.springframework.security.web.csrf.InvalidCsrfTokenException;
import org.springframework.security.access.AccessDeniedException;
```

Type hierarchy:

```text
AccessDeniedException
  └── CsrfException
        ├── MissingCsrfTokenException
        └── InvalidCsrfTokenException
```

They are **CSRF verification** errors, not JavaScript errors, JSON parser errors, or `AuthenticationException`. In standard Servlet configs, `CsrfFilter` handles token mismatches via an `AccessDeniedHandler`, typically setting status `403 Forbidden`.

### `MissingCsrfTokenException`

This exception represents **no saved expected token** according to the filter's check. In Spring Security 6.x, when the deferred token resolves and had to be newly generated (`isGenerated()`), if the client-supplied value does not match the expected token, the filter can raise `MissingCsrfTokenException`.

**Surprising case:** a client can actually have sent an `X-CSRF-TOKEN` header, yet the repository could not read an expected token for the current session/cookie. The failure still falls under "missing expected token," rather than "client omitted header."

### `InvalidCsrfTokenException`

This exception usually indicates **the repository loaded an existing expected token**, yet the value resolved by the request handler from the request **did not match**. This covers:

- Right header name, wrong or expired token.
- No header/parameter sent at all even though the repository still holds a token.
- Wrong header name, so the request handler found no token.
- Header carries a raw token while the handler expects a masked token, or vice versa.
- Token from a different session/cookie than the current request's expected token.

Seeing `InvalidCsrfTokenException` is not automatic proof that an attacker forged a request. It can equally be an **integration bug**, a browser failing to send a cookie, or a client holding a stale token.

## 3. How Does `CsrfFilter` Detect and Classify Failures?

In Servlet, `FilterChainProxy` picks the `SecurityFilterChain` matching the request. If the chain enables CSRF, `CsrfFilter` coordinates with the repository and request handler:

```mermaid
flowchart TD
    A["HTTP request enters CsrfFilter"] --> B["Repository.loadDeferredToken(...)"]
    B --> C["CsrfTokenRequestHandler.handle(..., Supplier<CsrfToken>)"]
    C --> D{"Does request require CSRF check?"}
    D -- "No (GET/HEAD/OPTIONS/TRACE by default)" --> Z["Continue filter chain"]
    D -- "Yes (POST/PUT/PATCH/DELETE...)" --> E["DeferredCsrfToken.get(): expected token"]
    E --> F["resolveCsrfTokenValue(): client-submitted value"]
    F --> G{"Resolved value matches expected token?"}
    G -- "Yes" --> Z
    G -- "No" --> H{"Did deferred token have to be generated?"}
    H -- "Yes" --> I["MissingCsrfTokenException"]
    H -- "No" --> J["InvalidCsrfTokenException"]
    I --> K["AccessDeniedHandler, typically 403 by default"]
    J --> K
    Z --> L["Next filters / controller if authorized"]
```

This is the high-level flow for Spring Security Servlet 6.x. The default matcher skips CSRF on safe methods `GET`, `HEAD`, `OPTIONS`, and `TRACE`, and enforces it on the rest. Even when exempted, **never design `GET` to mutate data**.

A condensed **pseudocode** sketch explaining the decision—not source code to copy into an application:

```java
DeferredCsrfToken deferred =
    repository.loadDeferredToken(request, response);

requestHandler.handle(request, response, deferred::get);

if (requiresCsrfProtection(request)) {
    CsrfToken expected = deferred.get();
    String actual =
        requestHandler.resolveCsrfTokenValue(request, expected);

    if (!constantTimeEquals(expected.getToken(), actual)) {
        AccessDeniedException error = deferred.isGenerated()
            ? new MissingCsrfTokenException(actual)
            : new InvalidCsrfTokenException(expected, actual);

        accessDeniedHandler.handle(request, response, error);
        return;
    }
}

chain.doFilter(request, response);
```

Note four things:

1. **Comparison runs after the handler resolves the token representation.** The filter does not inspect whether raw/masked strings happen to equal a cookie directly.
2. **`deferred.isGenerated()` describes the expected token**; it is not an `actual == null` check.
3. **On mismatch, the request is blocked before controller execution.** It does not "continue and then report an error."
4. **Never use pseudocode as a replacement for `CsrfFilter`.** Spring Security already handles constant-time comparison and exception management; use this model strictly for diagnosis.

### Why Can a Deferred Token Generate a Token Right When a POST Is Rejected?

When the repository has no token yet, the filter needs an expected value to verify against. Calling `deferred.get()` can cause the repository to create and save a new token—for example, creating a session or issuing an `XSRF-TOKEN` cookie. Yet the incoming POST **lacks** that valid client token, so the filter still returns `403`.

```text
POST /api/profile, no expected CSRF session/token
  -> DeferredCsrfToken.get()
  -> Repository loadToken() finds nothing
  -> generateToken() and saveToken() may run
  -> isGenerated() == true
  -> Client request does not match newly generated token
  -> MissingCsrfTokenException + HTTP 403
```

Seeing `Set-Cookie` on a `403` response therefore **does not prove the request succeeded**, nor does it mean the frontend could have used the new token in **that** already-sent request. The browser must receive the response and perform the proper fetch/submit sequence on a later request.

## 4. Distinguishing "Missing Client Token" from "Missing Expected Token"

These two phrases mean different things:

| Concept | Meaning | Where Observed? |
| --- | --- | --- |
| **Client-submitted token** (*actual*) | Header or form parameter read by the request handler | Request Headers / Form Data |
| **Expected token** (*expected*) | Token loaded by the repository from the current session/cookie or newly generated | Server/repository side, tests, and session state |
| **Masked token** | Representation received by client from XOR handler; must resolve back to raw | HTML forms, bootstrap API |
| **Raw token** | Value used by the repository for verification | `CsrfTokenRepository`, `CsrfFilter` |

Example:

```http
POST /change-email HTTP/1.1
Cookie: JSESSIONID=<session-still-holding-token>
Content-Type: application/json

{"email":"learner@example.com"}
```

The repository still holds an expected token, yet the client request contains no matching header or parameter. In the classification flow above, this is typically **`InvalidCsrfTokenException`**, not `MissingCsrfTokenException`.

Conversely:

```http
POST /change-email HTTP/1.1
X-CSRF-TOKEN: <token-from-expired-session>
Content-Type: application/json

{"email":"learner@example.com"}
```

If the repository can no longer find an expected session/token, the filter may generate a new token and classify it as **`MissingCsrfTokenException`** even though the client header was present.

**Diagnostic rule:** always check **both expected and actual** along with session/cookie context; never classify solely by whether the request included a header.

## 5. Where Is HTTP 403 Generated, and How Does It Differ from HTTP 401?

CSRF protects actions using browser-auto-sent credentials; it is not a fresh login procedure. In standard Spring Security Servlet configs, when a token is missing or wrong, `CsrfFilter` passes the exception to `AccessDeniedHandler`. The default handler usually sends:

```http
HTTP/1.1 403 Forbidden
```

The response body may be a container error page, a custom error page, or an infrastructure message. **Never promise the response is always JSON** unless the application explicitly configures a JSON handler for CSRF failures.

Distinguishing HTTP statuses:

| Status | Usually Indicates | Note |
| --- | --- | --- |
| `401 Unauthorized` | Client omitted or sent invalid credentials under an authentication scheme | May include `WWW-Authenticate`; typically tied to an authentication entry point |
| `403 Forbidden` | Server rejected the request; in this lesson usually CSRF, or possibly missing permissions | Status code alone cannot distinguish CSRF from authorization |
| `302` to login | Some web flows redirect when unauthenticated | Not the guaranteed default response for CSRF failures |
| `400 Bad Request` | Malformed request syntax or validation error, depending on app | Never convert CSRF failures into `400` merely because a header was missing |

**For `CsrfFilter`, the default is typically `403` even when the user is unauthenticated**, because the filter handles missing/wrong tokens via its own handler. A `403` from `AuthorizationFilter` or an endpoint shares the status code, yet has a different cause and fix.

### Never Enable `permitAll()` to "Fix 403"

`permitAll()` belongs to the authorization layer. It does not remove the earlier CSRF check. A publicly permitted `POST /login` or `POST /register` still requires a CSRF token under the default matcher.

```java
http.authorizeHttpRequests(auth -> auth
    .requestMatchers("/login", "/register").permitAll()
    .anyRequest().authenticated());
```

This snippet governs **access control** only; it does not alter `CsrfFilter` verifying `POST`. If your login form gets `403`, inspect the form's token and session lifecycle instead of widening `permitAll()` matchers.

## 6. `AccessDeniedHandler`: Generic Public Response While Keeping Root Cause Server-Side

HTML-rendering web apps may want an error page, while SPAs calling JSON APIs usually want a **stable error code**. Both CSRF exceptions extend `AccessDeniedException`, so both can be handled by `CsrfFilter`'s `AccessDeniedHandler`.

Avoid returning raw exception messages to clients. Security exception messages may leak details about the submitted or expected token, or expose internal mechanics unnecessarily. **Return a generic public message** and record safe diagnostic details strictly server-side.

Suggested JSON response:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/json;charset=UTF-8
Cache-Control: no-store

{"code":"CSRF_VALIDATION_FAILED","message":"CSRF token is missing or invalid"}
```

This is an **illustrative API contract**, not Spring Security's default body. Do not publicly distinguish `MISSING` from `INVALID` unless clients genuinely need it: exposing that distinction reveals repository/session state and couples frontends to filter internals.

### Example `AccessDeniedHandler` for JSON APIs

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

public final class JsonCsrfAccessDeniedHandler
        implements AccessDeniedHandler {

    @Override
    public void handle(
            HttpServletRequest request,
            HttpServletResponse response,
            AccessDeniedException exception)
            throws IOException, ServletException {

        response.setStatus(HttpServletResponse.SC_FORBIDDEN);
        response.setContentType(MediaType.APPLICATION_JSON_VALUE);
        response.setCharacterEncoding(StandardCharsets.UTF_8.name());
        response.setHeader(HttpHeaders.CACHE_CONTROL, "no-store");
        response.getWriter().write(
            "{\"code\":\"CSRF_VALIDATION_FAILED\","
          + "\"message\":\"CSRF token is missing or invalid\"}");
    }
}
```

The code intentionally **omits** `exception.getMessage()`, raw tokens, masked tokens, session IDs, and cookie names. Every error entering this handler from `CsrfFilter` renders the same clean payload, preventing sensitive leakage.

If the same app serves both HTML forms and JSON APIs, the handler can pick HTML vs. JSON based on **explicitly managed routes**. Avoid relying solely on the `Accept` header when enforcing API boundaries, since headers are client-controlled.

### Attaching the Handler to `CsrfFilter` Itself

`CsrfFilter` exposes `setAccessDeniedHandler(...)`. In Servlet configuration, you can use an object post-processor to customize the filter created by Spring Security, as in Spring Security 6.x DSL:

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
                .requestMatchers("/csrf", "/login").permitAll()
                .anyRequest().authenticated())
            .csrf(csrf -> csrf
                .withObjectPostProcessor(
                    new ObjectPostProcessor<CsrfFilter>() {
                        @Override
                        public <O extends CsrfFilter> O postProcess(O filter) {
                            filter.setAccessDeniedHandler(
                                new JsonCsrfAccessDeniedHandler());
                            return filter;
                        }
                    }));

        return http.build();
    }
}
```

This snippet illustrates attaching it to **the CSRF filter**, assuming `JsonCsrfAccessDeniedHandler` above is declared. When a project defines multiple `SecurityFilterChain` beans, attach the configuration to the matching chain rather than assuming one config affects all chains.

**Note:** Configuring `exceptionHandling(...)` for authorization errors **does not guarantee replacing `CsrfFilter`'s response** across every version/setup. `CsrfFilter` holds its own `AccessDeniedHandler` for CSRF failures. If you customize Spring Security's global error responses, write a test proving requests with missing/wrong tokens hit your expected handler.

### Does `@RestControllerAdvice` Catch This Exception?

Usually **no**. `@RestControllerAdvice` handles exceptions inside Spring MVC controller execution, whereas `CsrfFilter` rejects requests **before the controller is ever invoked**. JSON responses for CSRF errors belong at the appropriate Servlet filter layer; never rely on `@ExceptionHandler(CsrfException.class)` in controller advice to catch every case.

## 7. CSRF Errors and Authorization Errors Can Share the Same HTTP Status

`403 Forbidden` only states the HTTP outcome, not its exact origin:

```text
POST /api/profile
      |
      v
CsrfFilter
  |-- Missing/wrong CSRF token -> handle 403 here
  |
  +-- Valid CSRF
         |
         v
Authentication/Authorization filters
  |-- Unauthenticated or insufficient permissions -> 401/403/redirect per mechanism
  |
  +-- Permitted
         |
         v
Controller / business logic
  |-- May have own business errors
  +-- Completes operation
```

Never code frontends with logic like "on any `403`, call `GET /csrf` and retry." If the user truly lacks permissions, fetching a token will not help; and if a write request might already have succeeded in another layer before a dropped connection, blind retries can cause duplicate side effects.

With an API returning a stable error contract, the frontend can check the **application code** `CSRF_VALIDATION_FAILED`, display a clear message, bootstrap a token when appropriate, and retry only under explicit safety/idempotency rules.

### Should Exception Types Be Distinguished in Messages Sent to the Browser?

Usually no. A CSRF error can come from session expiration, a stale tab, blocked cookies, raw/masked mismatch, or an attack. Details like exception class, expected token, or repository state belong in **protected internal telemetry**. Clients only need to know the request was rejected and how to reload the form or recover the session.

## 8. MVC Forms: Missing Hidden Fields and Tokens After Session Changes

In HTML forms rendered with Spring MVC/Thymeleaf, tokens usually appear in a hidden field:

```html
<form method="post" action="/account/email">
  <label for="email">New email</label>
  <input name="email" id="email" type="email" required>

  <input type="hidden"
         th:name="${_csrf.parameterName}"
         th:value="${_csrf.token}">

  <button type="submit">Save</button>
</form>
```

With Spring Security 6.x defaults, `XorCsrfTokenRequestAttributeHandler` usually exposes a **masked token** to curb BREACH risks in compressed HTML responses. The form submits that masked string via `_csrf`, the handler resolves it back to the raw token, and the filter compares them.

Two confusing cases:

**Form missing `_csrf` field:** the repository still holds the expected raw token in `HttpSession`, yet the request has no client-submitted value for the handler to resolve. This usually lands in the `InvalidCsrfTokenException` branch.

**Form opened before session expired:** the HTML still holds a masked token tied to the old session's raw token. When the user clicks submit, the browser may no longer have the old session, forcing the repository to generate a new expected token; the failure may fall under `MissingCsrfTokenException` even though the form submitted a syntactically valid field.

Never hack around this by calling `repository.generateToken()` manually on every render without controlling session lifecycle. Use the `_csrf` object exposed by the request handler; when a token expires, guide users to reload the form or re-issue the token.

### If Thymeleaf Adds the Hidden Field Automatically

Some Spring MVC/Thymeleaf integrations automatically inject the CSRF hidden input when a form uses `th:action`. When debugging, **inspect the rendered HTML and actual form payload**. Do not insert two different `_csrf` fields merely because you didn't see one in the source template.

## 9. SPAs: Raw Cookies, Masked Tokens, and Exceptions

For SPAs, two token-issuance patterns are common:

| Issuance Pattern | Token Client Receives | Client Usually Sends | Compatible Handler |
| --- | --- | --- | --- |
| `HttpSessionCsrfTokenRepository` + JSON endpoint reading `_csrf.token` from XOR handler | **Masked token** | `X-CSRF-TOKEN` header containing masked token | XOR resolver |
| `CookieCsrfTokenRepository` + `withHttpOnlyFalse()` | **Raw token** in `XSRF-TOKEN` | `X-XSRF-TOKEN` header containing raw token | Plain resolver or hybrid handler |
| HTML form using XOR handler | Masked token in hidden field | `_csrf` parameter | XOR resolver |

Suppose an SPA uses cookie–header:

```http
Cookie: XSRF-TOKEN=RAW_T
X-XSRF-TOKEN: RAW_T
```

If `XorCsrfTokenRequestAttributeHandler` tries to decode `RAW_T` as a masked token, the resolved value will not match the expected raw token. Because the repository **did** read `RAW_T` from the cookie, `CsrfFilter` classifies the failure as **`InvalidCsrfTokenException`**. That does not prove the cookie was bad; rather, **the request handler expected a different format**.

Conversely, a `POST` carrying a raw header **without the `XSRF-TOKEN` cookie reaching the backend** leaves the repository with no expected token. The filter may generate a new token and classify it as **`MissingCsrfTokenException`**.

### Renamed Header or Cookie

By default, `CookieCsrfTokenRepository` uses cookie `XSRF-TOKEN` and header `X-XSRF-TOKEN`. If the server renames them to `APP-XSRF`/`X-APP-CSRF` while the frontend keeps using old names:

- The old cookie may still sit in the browser, yet the repository looks for **the new cookie name**.
- The old header may appear in the Network panel, yet the request handler reads **the new header name**.
- The exception depends on whether the repository could read an expected token, not merely whether some header existed on the request.

When failures happen, verify both paths: **cookie/session for expected** and **header/form for actual**, before investigating raw vs. masked formats.

## 10. Login, Logout, Session Timeout, and the Two Exception Types

Expected token state does not stay fixed across authentication transitions. In common Spring Security setups:

- `CsrfAuthenticationStrategy` may clear the CSRF token upon successful authentication.
- `CsrfLogoutHandler` may clear the token on logout.
- Session expiration or invalidation prevents `HttpSessionCsrfTokenRepository` from reading the saved token.
- `CookieCsrfTokenRepository` may emit an expired `Set-Cookie` when clearing tokens.
- A client holding a token in a JavaScript variable or older HTML form **does not immediately know** the server cleared it.

Scenario:

```mermaid
sequenceDiagram
    participant App as Frontend SPA
    participant Security as Spring Security
    participant Browser as Browser/cookie jar
    App->>Security: GET /csrf
    Security-->>App: Token T1 for current session
    App->>Security: POST /login + T1
    Security->>Security: Login succeeds; may clear T1
    Security-->>Browser: Login response, updating session/cookie
    App->>Security: POST /api/profile + old T1
    Security->>Security: Repository no longer holds T1
    Security-->>App: HTTP 403 (exception type depends on token state)
    App->>Security: GET /csrf to obtain current token T2
    Security-->>App: Token T2
    App->>Security: POST /api/profile + T2, matching cookie/session
    Security-->>App: Proceed if authentication and authorization succeed
```

Crucially, **never deduce the exception type solely from a recent login/logout**:

| Post-Event State | What May Be Observed |
| --- | --- |
| Repository no longer holds an expected token and must regenerate | `MissingCsrfTokenException` on the first failing request |
| Repository already bootstrapped new token `T2`, yet client still sends `T1` | `InvalidCsrfTokenException` |
| Client fetches `T2` and uses matching session/cookie | Passes CSRF; authorization layers still apply |
| Session/auth cookie expired while CSRF token cookie still matches | May pass CSRF yet fail at the authentication layer |

A sensible frontend pattern is **re-fetching the token after authentication state changes**. Never persist a raw/masked token as an immutable value in `localStorage` across sessions. For side-effecting actions, retry only under explicit rules; if you cannot tell how far the initial request got, never blindly replay sensitive mutations.

### Two Tabs and Session Rotation

Two tabs sharing a session can hold different masked representations of the same raw token. That is normal. Yet when one tab logs out or re-authenticates and clears the raw token, the token rendered in the other tab expires. Guide users to reload the form or refresh the token after verifying session state rather than showing "you are under attack."

### Multiple Nodes and Unsynchronized Sessions

If a token-issuing GET hit node A and the follow-up POST hits node B lacking that session, the repository treats the expected token as missing. In some cases the exception is `MissingCsrfTokenException` even though the frontend sent the exact token issued by node A. Inspect session sharing, sticky sessions, reverse proxies, and cookie paths before altering the request handler.

## 11. Testing `CsrfFilter` Directly: Classifying Missing vs. Invalid

You do not need all of Spring Boot to demonstrate the classification logic. You can instantiate `CsrfFilter` with `HttpSessionCsrfTokenRepository` and a test `AccessDeniedHandler` capturing **the exception type**. The test prints no real tokens and alters no filter logic.

```java
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockFilterChain;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.web.csrf.CsrfFilter;
import org.springframework.security.web.csrf.HttpSessionCsrfTokenRepository;
import org.springframework.security.web.csrf.InvalidCsrfTokenException;
import org.springframework.security.web.csrf.MissingCsrfTokenException;
import org.springframework.security.web.csrf.DeferredCsrfToken;

import static org.junit.jupiter.api.Assertions.*;

class CsrfFailureClassificationTest {

    private final HttpSessionCsrfTokenRepository repository =
        new HttpSessionCsrfTokenRepository();

    private final CsrfFilter filter = new CsrfFilter(repository);
    private final AtomicReference<AccessDeniedException> captured =
        new AtomicReference<>();

    @BeforeEach
    void setUp() {
        captured.set(null);
        filter.setAccessDeniedHandler((req, res, ex) -> {
            captured.set(ex);
            res.setStatus(403);
        });
    }

    @Test
    void postWithoutStoredTokenIsClassifiedAsMissing() throws Exception {
        var request = new MockHttpServletRequest("POST", "/api/profile");
        var response = new MockHttpServletResponse();
        var chain = new MockFilterChain();

        filter.doFilter(request, response, chain);

        assertEquals(403, response.getStatus());
        assertInstanceOf(MissingCsrfTokenException.class, captured.get());
        assertNull(chain.getRequest()); // Controller/chain was not invoked.

        // Repository may have created a token during verification.
        assertNotNull(request.getSession(false));
    }

    @Test
    void postWithoutHeaderButWithStoredTokenIsInvalid() throws Exception {
        var bootstrap = new MockHttpServletRequest("GET", "/csrf");
        DeferredCsrfToken issued = repository.loadDeferredToken(
            bootstrap, new MockHttpServletResponse());
        issued.get(); // Generate and save expected token in session.

        MockHttpSession session =
            (MockHttpSession) bootstrap.getSession(false);
        assertNotNull(session);

        var request = new MockHttpServletRequest("POST", "/api/profile");
        request.setSession(session);
        var response = new MockHttpServletResponse();
        var chain = new MockFilterChain();

        // Request has NO CSRF header/parameter even though session holds a token.
        filter.doFilter(request, response, chain);

        assertEquals(403, response.getStatus());
        assertInstanceOf(InvalidCsrfTokenException.class, captured.get());
        assertNull(chain.getRequest());
    }
}
```

The first test shows the **repository had no expected token** branch. The second test shows the **repository had an expected token yet the actual token was absent** branch. This proves empirically that exception names do not depend solely on header presence.

Key points when reading this test:

- `HttpSessionCsrfTokenRepository` creates a session when saving a new token, though other components in a real app can create sessions too.
- `MockFilterChain.getRequest()` indicates whether the request continued past the filter; when blocked, the chain never received the request.
- This unit test isolates the filter and **does not** test custom JSON responses or the full authorization chain. We test those next.
- `setAccessDeniedHandler(...)` in the test observes the exception without parsing token-bearing messages or relying on container error pages.

### Third Test: Wrong Header When Expected Token Already Exists

Add to the same test class:

```java
@Test
void wrongHeaderWithExistingTokenIsInvalid() throws Exception {
    var first = new MockHttpServletRequest("GET", "/form");
    repository.loadDeferredToken(
        first, new MockHttpServletResponse()).get();

    var session = (MockHttpSession) first.getSession(false);
    var post = new MockHttpServletRequest("POST", "/api/profile");
    post.setSession(session);
    post.addHeader("X-CSRF-TOKEN", "incorrect-client-value");

    var response = new MockHttpServletResponse();
    filter.doFilter(post, response, new MockFilterChain());

    assertEquals(403, response.getStatus());
    assertInstanceOf(InvalidCsrfTokenException.class, captured.get());
}
```

This is **an additional method for the test class above**, reusing `repository`, `filter`, `captured`, and existing imports. It tests when an actual token is present yet invalid while the repository already stores an expected token.

## 12. Testing a Valid Request: Ensuring Handler and Filter Let It Through

The tests above check only failures. You must also prove **a valid token passes `CsrfFilter`**, preventing misconfigurations that block every POST.

With the session repository and default XOR handler, this test can be added to section 11's test class:

```java
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.security.web.csrf.XorCsrfTokenRequestAttributeHandler;

@Test
void correctMaskedTokenReachesNextFilter() throws Exception {
    filter.setRequestHandler(new XorCsrfTokenRequestAttributeHandler());

    // Step 1: GET renders form, retrieve masked representation from request attribute.
    var form = new MockHttpServletRequest("GET", "/form");
    var formResponse = new MockHttpServletResponse();
    filter.doFilter(form, formResponse, new MockFilterChain());

    CsrfToken exposed =
        (CsrfToken) form.getAttribute("_csrf");
    assertNotNull(exposed);
    String masked = exposed.getToken();

    MockHttpSession session =
        (MockHttpSession) form.getSession(false);
    assertNotNull(session);

    // Step 2: POST in same session, send the received masked token.
    var post = new MockHttpServletRequest("POST", "/api/profile");
    post.setSession(session);
    post.addHeader(exposed.getHeaderName(), masked);
    var response = new MockHttpServletResponse();
    var chain = new MockFilterChain();

    captured.set(null);
    filter.doFilter(post, response, chain);

    assertNull(captured.get());
    assertNotNull(chain.getRequest());
    assertEquals(200, response.getStatus()); // Default mock response.
}
```

This is **an additional test method** with the new imports placed at the top of the Java file—never paste imports between methods. `MockFilterChain` has no real controller returning `204` or `201`; `200` here merely reflects the default mock response and that the filter allowed the request through. For real controller integration tests, assert status per your API.

Never pull a raw token straight out of `HttpSessionCsrfTokenRepository`, put it in a header toward an XOR handler, and expect it to pass. When the handler expects a masked representation, fetch **the exposed value** via `_csrf.token` as demonstrated here.

## 13. MockMvc: Testing the API JSON Response Contract

A real system needs to verify **both the filter-layer exception type and the HTTP response returned to clients**. Section 11's unit tests verify classification. `MockMvc` verifies `status`, `Content-Type`, cache headers, and JSON body after the security chain processes a request.

Assume `SecurityConfiguration` with `JsonCsrfAccessDeniedHandler` from section 6 is active, and define two sample endpoints:

```java
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestAttribute;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ProfileController {

    @GetMapping("/csrf")
    ResponseEntity<CsrfPayload> csrf(
            @RequestAttribute("_csrf") CsrfToken csrfToken) {
        CsrfPayload payload = new CsrfPayload(
            csrfToken.getHeaderName(), csrfToken.getToken());
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(payload);
    }

    @PostMapping("/api/profile")
    ResponseEntity<Void> updateProfile() {
        return ResponseEntity.noContent().build();
    }

    record CsrfPayload(String headerName, String token) {}
}
```

The controller uses `_csrf.token` exposed by the request handler. With the default XOR handler, the token in JSON may be a **masked token**. When sending it back in a request header, the client sends the representation that the matching request handler decodes.

Spring Boot test with `spring-boot-starter-test` and `spring-security-test`:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
@WithMockUser(username = "learner")
class CsrfJsonResponseTest {

    @Autowired
    MockMvc mvc;

    @Test
    void postWithoutStoredCsrfTokenReturnsSafeJsonError()
            throws Exception {

        mvc.perform(post("/api/profile"))
            .andExpect(status().isForbidden())
            .andExpect(header().string("Cache-Control", "no-store"))
            .andExpect(content().contentTypeCompatibleWith(
                "application/json"))
            .andExpect(jsonPath("$.code")
                .value("CSRF_VALIDATION_FAILED"))
            .andExpect(jsonPath("$.message")
                .value("CSRF token is missing or invalid"));
    }

    @Test
    void postWithStoredTokenButMissingHeaderHasSamePublicError()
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
}
```

**Preconditions:** the application has the exact illustrative controller and security chain; the JSON handler is attached to `CsrfFilter`; `/api/profile` requires authentication; and a mock user is supplied. In other projects, adjust paths, statuses, and permissions to match your real configuration.

Both tests intentionally assert **the same public error code** for two distinct internal states. To verify the exact exception class created, use unit tests capturing the exception as in section 11; do not force `MockMvc` to depend on internal error message details.

### A Positive Test to Ensure Configuration Doesn't Block Every POST

When `/csrf` returns a masked token, parse the response with Jackson and submit the token back in the same session:

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

// Addition to class CsrfJsonResponseTest:
@Autowired
ObjectMapper objectMapper;

@Test
void validTokenCanReachController() throws Exception {
    MvcResult issued = mvc.perform(get("/csrf"))
        .andExpect(status().isOk())
        .andReturn();

    JsonNode payload = objectMapper.readTree(
        issued.getResponse().getContentAsString());
    String headerName = payload.path("headerName").asText();
    String token = payload.path("token").asText();

    MockHttpSession session = (MockHttpSession)
        issued.getRequest().getSession(false);
    assertNotNull(session);
    assertFalse(token.isBlank());

    mvc.perform(post("/api/profile")
            .session(session)
            .header(headerName, token))
        .andExpect(status().isNoContent());
}
```

This is **an addition** to the same test class, with imports placed at the top of the Java file. It assumes the active request handler resolves the token representation issued by `/csrf`. If the server customized its handler to treat all headers as **raw**, you cannot send a **masked** token in a header with the same expectations; keep server and client contracts aligned.

### Why Not Rely Solely on `.with(csrf())`?

The `spring-security-test` helper:

```java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.csrf;

// In a test that already has MockMvc:
mockMvc.perform(post("/api/profile").with(csrf()));
mockMvc.perform(post("/api/profile")
    .with(csrf().useInvalidToken()));
```

makes testing valid or invalid token requests fast. However, it **is not enough** to prove the browser receives cookies/sessions, which endpoint issues tokens, and whether the exact raw/masked token is returned as in production. When diagnosing `MissingCsrfTokenException`/`InvalidCsrfTokenException`, test **expected token state before POST** and actual HTTP responses.

## 14. Designing Frontend Responses: Safe and Helpful for Users

For SPAs, you can establish a contract:

```json
{
  "code": "CSRF_VALIDATION_FAILED",
  "message": "CSRF token is missing or invalid"
}
```

The frontend should distinguish this failure from other errors **via the server-returned `code` field**, not solely by HTTP status `403`. A handling flow can be:

1. Halt the current operation; never treat the response as success.
2. Check whether the page/session went stale or a login/logout just occurred.
3. If an appropriate login context still applies, call `GET /csrf` to obtain a fresh token; ensure cookies/sessions are sent properly.
4. Let the user retry through the UI, or use a **safely designed** retry only for idempotent operations without duplicate side effects.
5. If it still fails, display session recovery guidance and surface a safe correlation ID for troubleshooting.

JavaScript example showing a clear prompt **without auto-retrying a data-writing POST**:

```javascript
async function saveProfile(displayName, csrf) {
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
    return { success: true };
  }

  if (response.status === 403) {
    const problem = await response.json().catch(() => null);
    if (problem?.code === "CSRF_VALIDATION_FAILED") {
      return {
        success: false,
        action: "refresh-csrf",
        message: "Form session changed. Please fetch a new token."
      };
    }
  }

  return {
    success: false,
    action: "show-error",
    message: `Could not save data (HTTP ${response.status}).`
  };
}
```

The function assumes the client already fetched `csrf.headerName` and `csrf.token` from a valid endpoint. Never call `response.json()` unconditionally on **every** `403`, as an HTML form or proxy may return an HTML error page instead of JSON. In production, check `Content-Type` or handle parse failures safely as shown.

### HTML Form Case

For server-rendered forms, a friendly error page might say "The form or session has expired; please reload the page." Never display the expected token, submitted token, or session ID. Preserve non-sensitive user input where feasible, yet **never replay the action automatically** by bypassing CSRF.

### Server-Side Monitoring

Internal telemetry should capture fields such as:

| Field to Log | Benefit |
| --- | --- |
| Error timestamp, route/method | Identifies which flows fail most |
| Selected security chain | Distinguishes web chain vs. API chain |
| Exception type (`Missing`/`Invalid`) | Distinguishes token-store state |
| Expected header/parameter name | Detects clients using old conventions |
| Whether header/parameter was present (**never log value**) | Pinpoints client omissions |
| Frontend / deployment version (when available and permitted) | Spots post-rollout regressions |
| Non-sensitive random correlation ID | Traces logs across layers |

Never log raw tokens, masked tokens, auth cookie values, `Authorization` headers, or raw `exception.getMessage()` if it could contain tokens. Likewise, never turn a token into an error code or embed it in query strings for "easier debugging."

## 15. Diagnostic Table When Encountering `403` in Spring Security Servlet

| Symptom | Hypothesis to Test | How to Distinguish |
| --- | --- | --- |
| First `POST`, no prior session/token | Repository had to generate a new expected token | Likely `MissingCsrfTokenException`; don't assume just from missing header |
| Session has raw token yet `POST` lacks header/form | Request handler found no actual token | Typically `InvalidCsrfTokenException` |
| Session active yet `POST` sent wrong token | Actual token mismatches expected token | `InvalidCsrfTokenException` |
| `POST` carries token from an expired session | Repository cannot find old expected token | May generate a new one and raise `MissingCsrfTokenException` |
| `XSRF-TOKEN` cookie and `X-XSRF-TOKEN` header match yet `403` | SPA sent raw token to XOR resolver | Inspect request handler and raw/masked format |
| CSRF cookie present yet browser omits header | Frontend did not read/attach header | Auto-sent cookie does not replace actual token |
| Client sends `X-CSRF-TOKEN`, server expects `X-XSRF-TOKEN` | Wrong header name for repository | `csrfToken.getHeaderName()` and Network panel |
| HTML has `_csrf` yet server expects `csrf_value` | Form parameter was customized while template kept old name | `getParameterName()` and actual form data |
| `POST /login` returns 403 despite `permitAll()` | `CsrfFilter` rejected before authorization | Does login form have the right token? |
| `POST` fails right after login/logout | Old token cleared or session changed | Bootstrap/refresh token |
| Fails only across multiple nodes | Session token not shared or cookie routed wrongly | Sticky sessions, session store, reverse proxy |
| `OPTIONS` fails before POST | CORS preflight blocked | Allowed headers/methods/origins/credentials |
| CSRF valid yet status is still 403 | Authorization or another filter rejected | Identify actual exception/filter |
| API returns HTML error page instead of JSON | JSON handler not attached to the right chain, or error came from another layer | Response headers/body and `CsrfFilter` config |

### Layer-by-Layer Investigation Procedure

1. **Identify URL, method, and `SecurityFilterChain`.** With multiple chains, each can have different matchers, repositories, or handlers.
2. **Identify the current request's expected token.** Does the session still exist? Did the CSRF cookie reach the backend? Did the repository have to create a new token?
3. **Identify the client-submitted token.** HTTP header, form parameter, or absent; names must match `CsrfToken` metadata.
4. **Identify the token representation.** Raw header from cookie, or masked from form/JSON endpoint? Does the current request handler decode that format?
5. **Identify lifecycle events.** Was the token just cleared on login/logout? Did the session expire? Did the request hit another node? Is the frontend serving cached assets?
6. **Identify the filter producing 403.** CSRF, authorization, firewall, CORS, or business logic can all return the same status.
7. **Verify with tests.** Test missing expected token and existing expected token with wrong actual separately, then test a valid request passing the filter.

In development, you can enable temporary logging:

```properties
logging.level.org.springframework.security.web.FilterChainProxy=DEBUG
logging.level.org.springframework.security.web.csrf=TRACE
```

Enable verbose levels only during active investigation. Different Spring Security versions log slightly different messages; never match solely on one hardcoded log phrase as the sole criterion. Avoid sharing logs containing tokens or session IDs, even in support tickets.

## 16. CSRF Errors in Relation to Other HTTP Defense Layers

The two exceptions in this lesson only describe **CSRF token verification**. A secure system also requires the module's other mechanisms:

| Mechanism | Relationship to CSRF Error Responses |
| --- | --- |
| **CORS** | Governs certain cross-origin JavaScript interactions, including preflight for CSRF headers; CORS does not replace CSRF |
| **Cookie `SameSite`** | Reduces some cross-site browser cookie transmissions; not every forgery scenario is blocked by SameSite alone |
| **CSP and XSS defenses** | Restricts untrusted same-origin scripts; XSS can read or use tokens accessible to the legitimate page |
| **Security headers** | Controls browser behavior; does not decide `Missing` vs. `Invalid` tokens |
| **HTTPS/HSTS/Secure cookies** | Protects transport and cookies when deployed properly; cannot fix wrong header names |
| **HTTP firewall** | May reject malformed requests at an earlier stage, sometimes before CSRF checking |
| **Session management** | Governs timeouts/invalidation and whether the repository still holds an expected token |
| **Authentication/Authorization** | Enforces identity and access permissions after preliminary protections; can also return 401/403 |

### Why Can CORS Cause Confusion?

A cross-origin SPA sending an `X-XSRF-TOKEN` header can trigger a **CORS preflight**. If preflight is blocked, the browser never sends the actual POST request and the frontend sees a network/CORS error rather than a CSRF exception. Under the default matcher, `OPTIONS` is usually exempt from CSRF checks, yet CORS filters and policies can still reject it.

Overly permissive CORS neither fixes bad tokens nor improves safety, and can increase risk. Allow only required origins, methods, headers, and credentials while keeping CSRF protection active when browsers auto-send auth cookies.

### Why Can XSS Undermine CSRF Assumptions?

CSRF defends against forged requests from external origins using browser-auto-sent credentials. If an attacker executes script on **the same origin** (XSS), that script can read any token accessible to the page or issue requests directly in the user's context. Thus JSON CSRF error responses **never replace** proper output encoding, CSP, or XSS defenses.

### Cookie–Header Does Not Guarantee Identity Binding

`HttpSessionCsrfTokenRepository` stores expected tokens per session; `CookieCsrfTokenRepository` stores expected tokens in cookies under the double-submit pattern. Cookie models must evaluate `Domain` scope, untrusted subdomains, and cookie injection risks. A raw token in a cookie echoed in a header **does not cryptographically bind to a user session on its own**.

Never strip CSRF from an entire API simply because it uses JSON or claims to be "stateless." If the browser still auto-sends credentials in cookies (including cookies holding JWTs), CSRF risk still requires evaluation. APIs using solely client-attached `Authorization` bearer tokens have a different threat model that must be assessed separately.

### Servlet Differs from Reactive

`CsrfFilter`, `HttpServletRequest`, `HttpSessionCsrfTokenRepository`, `MissingCsrfTokenException`, and `InvalidCsrfTokenException` in this lesson describe **Servlet**. WebFlux uses `CsrfWebFilter`, repositories/handlers over `ServerWebExchange`, and Reactive pipeline error handling. Never copy Servlet `HttpSecurity` configs or Servlet `AccessDeniedHandler` implementations into `ServerHttpSecurity`; use APIs suited to the Reactive stack.

## 17. Hands-On Exercises

**Exercise A — Missing expected token:** Send a new `POST /api/profile` request with no prior CSRF session/token. Capture the exception using a test-only `AccessDeniedHandler`. Observe that a new session or `Set-Cookie` may appear on the 403 response. Explain why generating a new expected token does not make the old POST valid.

**Exercise B — Existing expected token but missing header:** Call a GET endpoint that explicitly accesses `_csrf.token`, preserve the session, then POST without sending a CSRF form parameter or header. Check the exception class and explain why this case is not called "missing expected token."

**Exercise C — Raw/masked mismatch:** Use `CookieCsrfTokenRepository` and the default XOR handler; send the raw token read from the cookie in a header. Trace why the request fails CSRF. Then configure a handler resolving raw headers while keeping masked tokens for HTML forms.

**Exercise D — Safe JSON API:** Attach `JsonCsrfAccessDeniedHandler` to `CsrfFilter`. Write a MockMvc test proving all CSRF failures return `403`, `Cache-Control: no-store`, and the generic `CSRF_VALIDATION_FAILED` code. Verify the body **does not contain** the expected token or cookie value.

**Exercise E — Non-CSRF failure:** Keep a valid CSRF token while switching the mock user to one lacking permissions. Identify the status and rejecting filter; prove the frontend cannot fix an authorization error by fetching a fresh CSRF token.

**Exercise F — Frontend migration:** Rename `XSRF-TOKEN`/`X-XSRF-TOKEN` to custom names while one browser tab still runs an older JavaScript bundle. Design how to detect clients sending the old header name, handle token refresh safely, and roll out without disabling CSRF.

## 18. Self-Check Questions

1. Why does `MissingCsrfTokenException` not simply mean "the client forgot to send a header"?
2. How is a case where the repository holds an expected token yet the actual token is absent typically classified?
3. What role does `DeferredCsrfToken.isGenerated()` play in choosing the exception?
4. Why can a POST request returning 403 still cause the server to create an `HttpSession` or emit a CSRF cookie?
5. What is `CsrfTokenRequestHandler.resolveCsrfTokenValue(...)` responsible for before `CsrfFilter` compares tokens?
6. Distinguish sending a raw token to an XOR resolver from an expected raw token having changed after login/logout.
7. Why must CSRF error responses never return `exception.getMessage()` or the expected token?
8. If an API returns `403`, how do you confirm it is a CSRF failure rather than authorization?
9. Why is `@RestControllerAdvice` not guaranteed to catch all exceptions raised inside `CsrfFilter`?
10. Write a JUnit test triggering `MissingCsrfTokenException` when no expected token exists, and another test triggering `InvalidCsrfTokenException` when the session holds a token yet the request lacks the header.
11. Write a positive test sending a masked token exposed in a form/JSON and confirming the request passes `CsrfFilter`.
12. Why are CORS preflight failures not necessarily related to `MissingCsrfTokenException`?
13. After logout or session timeout, what should the frontend do before issuing a new write operation?
14. Why might a stateless API using cookies as credentials still need CSRF protection?
15. Which details should and should not appear in logs used to diagnose CSRF failures?

**Remember:** **`MissingCsrfTokenException` usually occurs when the repository had no expected token and `DeferredCsrfToken` had to generate a new one; `InvalidCsrfTokenException` usually occurs when an expected token existed yet the client-submitted value mismatched**, even when the header was completely absent. `CsrfFilter` determines the failure, `AccessDeniedHandler` builds the response (usually HTTP 403), and the frontend must handle failures safely while respecting token lifecycles. Always inspect **expected token → actual token → raw/masked resolver → session/cookie → rejecting filter** before changing security policies.
