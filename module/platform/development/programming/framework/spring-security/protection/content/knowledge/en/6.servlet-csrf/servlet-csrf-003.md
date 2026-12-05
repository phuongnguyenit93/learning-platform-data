# `HttpSessionCsrfTokenRepository`

In a **Spring Security Servlet** application that uses sessions, `HttpSessionCsrfTokenRepository` manages Cross-Site Request Forgery (CSRF) tokens **server-side inside `HttpSession`**. When the client submits a token back, Spring Security reads the expected token from the corresponding session and verifies the request. Understanding this mechanism explains a common error: a form containing `_csrf` still receives `403 Forbidden` when the login session has expired or changed.

This lesson belongs to the **CSRF on Servlet** chapter in the **SPRING_SECURITY_HTTP_PROTECTION** module. The module covers HTTP and browser defense layers in Spring Security—CSRF, CORS, security headers, CSP, HSTS, the HTTP firewall, and session protection—while distinguishing Servlet and Reactive implementations. This lesson focuses **specifically on Servlet's `HttpSessionCsrfTokenRepository`**, how it interacts with `CsrfFilter`, `CsrfTokenRequestHandler`, form login, and the session lifecycle. The Reactive stack has its own interface and implementation: `ServerCsrfTokenRepository` and `WebSessionServerCsrfTokenRepository`.

## 1. Why Store CSRF Tokens in the Session?

Suppose a user has logged into `https://shop.example`. The browser can automatically send the authentication cookie when making HTTP requests to that website. A malicious site could trick the browser into issuing a state-changing request; hence the mere presence of a login cookie **does not prove the user intentionally triggered the action**.

The *synchronizer token* defense pattern adds an unpredictable string: the application issues a token to an authorized page, the client explicitly sends the token via a **form parameter or HTTP header**, and the server keeps an expected copy bound to the session. A CSRF-protected request proceeds only when both values are valid and match.

`HttpSessionCsrfTokenRepository` is responsible for **the expected token copy**, not for directly checking the client-submitted token. Verification belongs to `CsrfFilter`.

```text
Browser A: Cookie JSESSIONID=SESSION_A
    └── HttpSession A stores raw token "random-A"
    └── POST + valid token from A => passes CSRF check

Browser B: Cookie JSESSIONID=SESSION_B
    └── HttpSession B stores raw token "random-B"
    └── POST + A's token => token does not match session B
```

These are illustrative values, not how real tokens are structured. A CSRF token is not an access token and **carries no permissions**; passing the CSRF check does not mean the request is authenticated, authorized, or succeeds in business logic.

## 2. API and Responsibilities of `HttpSessionCsrfTokenRepository`

The class resides in package:

```java
org.springframework.security.web.csrf.HttpSessionCsrfTokenRepository
```

It implements `CsrfTokenRepository`, with three primary methods:

```java
CsrfToken generateToken(HttpServletRequest request);

void saveToken(
    CsrfToken token,
    HttpServletRequest request,
    HttpServletResponse response);

CsrfToken loadToken(HttpServletRequest request);
```

| Method | Responsibility in the Session Model | Notes |
| --- | --- | --- |
| `generateToken(request)` | Generates a `CsrfToken` containing a random token | **Does not yet save** the token to the session |
| `saveToken(token, request, response)` | Saves the token into a session attribute | Writing a non-`null` token may create a new session |
| `loadToken(request)` | Retrieves the saved token from the current session | May return `null`; does not need to create a new session |
| `saveToken(null, request, response)` | Clears the saved token in the existing session | Does not automatically invalidate the whole session |

`CsrfToken` exposes these methods:

```java
csrfToken.getToken();          // Token value
csrfToken.getParameterName();  // Default "_csrf"
csrfToken.getHeaderName();     // Default "X-CSRF-TOKEN"
```

The repository stores a token object inside an **attribute within `HttpSession`**. The `JSESSIONID` cookie typically just helps the Servlet container identify the corresponding session; this cookie does not hold the CSRF token itself stored by the repository.

When you need to customize parameter/header names for the frontend:

```java
HttpSessionCsrfTokenRepository repository =
    new HttpSessionCsrfTokenRepository();

repository.setParameterName("_csrf");
repository.setHeaderName("X-CSRF-TOKEN");
```

The class can also customize the internal session attribute name via `setSessionAttributeName(...)`. Do not change this name arbitrarily: tokens saved under the old name will not be found under the new name. Header/parameter names and the session attribute name solve **two different concerns**.

### Why Doesn't `generateToken()` Mean `saveToken()`?

Generating a token once is not enough for the next request to verify it. Consider a simple sequence:

```text
No token in session yet:
    loadToken(request)                       -> null
    generateToken(request)                   -> token A
    loadToken(request)                       -> still null
    saveToken(token A, request, response)    -> saves A

Another request in the same session:
    loadToken(request)                       -> token A

When invalidating the token:
    saveToken(null, request, response)       -> clears A
    loadToken(request)                       -> null
```

Do not arbitrarily call `generateToken()` in every controller on each incoming request, because generating a new token without coordinating persistence and rendering causes previously rendered forms to fail. Spring Security already coordinates the repository and filter across the request lifecycle.

## 3. Where Does the Repository Sit in the Servlet Security Filter Chain?

`DelegatingFilterProxy` hands the request into Spring Security; `FilterChainProxy` selects the `SecurityFilterChain` matching the request. When CSRF is enabled, `CsrfFilter` uses the repository to obtain the expected token. `CsrfTokenRequestHandler` exposes the token to views and resolves the client-submitted token; it is not the token store.

```mermaid
flowchart TD
    A["HTTP request reaches SecurityFilterChain"] --> B["CsrfFilter prepares DeferredCsrfToken"]
    B --> C["CsrfTokenRequestHandler exposes token to request/view"]
    C --> D{"Does request require CSRF check?"}
    D -- "No" --> E["Continue to next filter"]
    D -- "Yes" --> F["Repository loads expected raw token for session"]
    F --> G["RequestHandler reads client token from header/form"]
    G --> H{"Is token value valid and matching?"}
    H -- "Yes" --> E
    H -- "No" --> I["CsrfFilter returns HTTP 403"]
    E --> J["Authentication/authorization/controller depending on chain"]
```

With the default matcher, `GET`, `HEAD`, `TRACE`, and `OPTIONS` do not require a token; `POST`, `PUT`, `PATCH`, `DELETE`, and other methods typically require one. This rule is **by HTTP method**, not by whether a controller writes to the database. Consequently, `GET` endpoints must not mutate state.

| Component | Role |
| --- | --- |
| `HttpSessionCsrfTokenRepository` | Generates, saves, loads, and clears the expected token in the session |
| `CsrfTokenRequestHandler` | Provides a token representation to views; reads client token from form/header |
| `CsrfFilter` | Selects requests requiring tokens, compares them, and blocks invalid requests |
| `AuthorizationFilter` | Checks permissions at a later step; does not decide whether a CSRF token is required |

Because `CsrfFilter` typically runs before many authentication and authorization filters, **`POST /login` can receive `403` even when `/login` has `permitAll()`**. Changing access rules will not fix a missing token error.

## 4. Token Lifecycle from GET Form to POST

Consider a user opening a profile edit page:

```mermaid
sequenceDiagram
    participant Browser as Browser
    participant Filter as CsrfFilter
    participant Repository as HttpSessionCsrfTokenRepository
    participant View as MVC View
    Browser->>Filter: GET /profile/edit
    Filter->>Repository: loadDeferredToken(request, response)
    Repository-->>Filter: DeferredCsrfToken
    Filter->>View: Continue GET request
    View->>Repository: View accesses _csrf.token
    Repository->>Repository: loadToken(); if missing then generateToken() + saveToken()
    Repository-->>View: CsrfToken
    View-->>Browser: Render HTML with hidden _csrf; session cookie if needed
    Browser->>Filter: POST /profile/email + same session cookie + _csrf
    Filter->>Repository: Load expected token from session
    Repository-->>Filter: Session's raw token
    Filter->>Filter: RequestHandler reads token from form, then verifies
    alt Valid
        Filter-->>Browser: Request continues to controller if permitted
    else Missing/Invalid token
        Filter-->>Browser: 403 Forbidden
    end
```

If a session already exists from a prior login, saving the token only adds an attribute to the session. If no session exists yet, saving the token can create a new session. **Generating a token**, **reading a token**, and **creating a session** are not three operations that always occur simultaneously.

### When the Client Sends a Valid Token from a Different Session

`HttpSessionCsrfTokenRepository` reads the raw token from **the current request's** session. If the client omits the session cookie, the cookie changed, or the session was invalidated or expired, the repository can return `null` instead of the token used to render the form. A `_csrf` value copied from a previous session cannot rescue the request then.

Specific common causes:

- `fetch` does not send cookies when credentials are required.
- The user loaded the page and kept the form open past the session timeout.
- Login/logout cleared the old token, and the client has not fetched the new token yet.
- Another node in a cluster cannot access the same session.
- The frontend uses a token from another tab/browser with a mismatched session.

When encountering `403`, compare **the cookie/session from when the token was obtained** against **the cookie/session from when the request was submitted**, rather than only checking whether a header is present.

## 5. `DeferredCsrfToken`: When Is a Session Actually Created?

Modern versions of Spring Security Servlet support **on-demand token loading**. `CsrfFilter` can obtain a `DeferredCsrfToken` from the repository without touching the session yet. The token is only loaded/generated/saved when some component actually needs it.

| Scenario | When Might the Token Be Loaded? |
| --- | --- |
| `GET /health` not using `_csrf` | Can traverse the entire chain without loading a token or creating a session |
| `GET /profile/edit` rendering `_csrf.token` | When the view accesses the token property |
| `GET /csrf` exposing the token to JavaScript | When the endpoint calls `getToken()` |
| `POST /profile/email` requiring CSRF verification | When `CsrfFilter` loads the expected token |
| An SPA only calling `GET` and expecting a token to appear | The token may not be created yet if nothing accesses the token |

This matters for performance: a read-only endpoint or static asset request does not have to create a session merely by passing through the CSRF filter. However, **lazy loading does not mean the token lives forever**; the token still depends on the session and invalidation policy.

### Endpoint Explicitly Providing a CSRF Token to JavaScript

An application using session cookies and JavaScript can expose a `GET /csrf` endpoint to return the current token representation:

```java
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestAttribute;
import org.springframework.web.bind.annotation.RestController;

@RestController
class CsrfEndpoint {

    @GetMapping("/csrf")
    CsrfResponse getToken(@RequestAttribute("_csrf") CsrfToken csrfToken) {
        return new CsrfResponse(
            csrfToken.getHeaderName(),
            csrfToken.getParameterName(),
            csrfToken.getToken());
    }

    record CsrfResponse(
        String headerName,
        String parameterName,
        String token) {}
}
```

Calling `csrfToken.getToken()` triggers token retrieval on demand. In configurations with a masking request handler, the value exposed to the client can be a **masked representation**; the client must send back a value compatible with the handler rather than trying to dig out the raw token from the session.

Same-origin JavaScript sends the token back via the header name provided by the server:

```javascript
const tokenResponse = await fetch("/csrf", {
  credentials: "same-origin",
  cache: "no-store"
});
if (!tokenResponse.ok) {
  throw new Error("Could not fetch CSRF token");
}

const csrf = await tokenResponse.json();

const result = await fetch("/profile/email", {
  method: "POST",
  credentials: "same-origin",
  headers: {
    "Content-Type": "application/json",
    [csrf.headerName]: csrf.token
  },
  body: JSON.stringify({ email: "user@example.com" })
});
```

This example assumes an endpoint accepting JSON at `/profile/email`, sufficient user permissions, and an active session cookie. If the frontend is on a different origin, appropriate CORS and credentials configuration is also required. `HttpSessionCsrfTokenRepository` does not replace those configuration steps.

## 6. Server-Rendered Forms: The Hidden `_csrf` Input

In HTML forms, the token usually travels in a request parameter. A Thymeleaf template might look like:

```html
<form action="/profile/email" method="post">
  <label for="email">New email</label>
  <input id="email" name="email" type="email" required>
  <input type="hidden"
         th:name="${_csrf.parameterName}"
         th:value="${_csrf.token}">
  <button type="submit">Save</button>
</form>
```

`_csrf` is provided to the view by the request handler. Some Thymeleaf/Spring MVC integrations automatically inject the hidden CSRF field when using `th:action`; in that case, do not add an unnecessary duplicate manual field. The core requirement is that the form submits a token value **issued by the application for the right session and the right handler**.

Illustrative HTTP flow (values are illustrative only):

```http
GET /profile/edit HTTP/1.1
Host: app.example

HTTP/1.1 200 OK
Set-Cookie: JSESSIONID=...
Content-Type: text/html

<input type="hidden" name="_csrf" value="<exposed-token>">
```

```http
POST /profile/email HTTP/1.1
Host: app.example
Cookie: JSESSIONID=<same-session>
Content-Type: application/x-www-form-urlencoded

email=user@example.com&_csrf=<exposed-token>
```

The `Set-Cookie` header appears only if a session needs to be created or updated; actual cookie attributes depend on the container and application config. Never pass the token in a URL, as URLs can leak into browser history, logs, or `Referer` headers.

## 7. Configuring the Repository in `SecurityFilterChain`

In Spring Security Servlet applications using form login and sessions, `HttpSessionCsrfTokenRepository` is typically the **default repository** when CSRF protection is enabled. Explicit configuration makes it easy to observe the repository participating in the chain:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.csrf.HttpSessionCsrfTokenRepository;

@Configuration
public class SecurityConfiguration {

    @Bean
    SecurityFilterChain webSecurity(HttpSecurity http) throws Exception {
        HttpSessionCsrfTokenRepository repository =
            new HttpSessionCsrfTokenRepository();

        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login", "/csrf", "/css/**").permitAll()
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .csrf(csrf -> csrf.csrfTokenRepository(repository));

        return http.build();
    }
}
```

Configuration breakdown:

1. `.csrf(csrf -> csrf.csrfTokenRepository(repository))` chooses how expected tokens are stored.
2. `permitAll()` allows access to certain URLs at the authorization step; **it does not exempt `POST /login` from CSRF**.
3. `GET /csrf` is permitted to issue tokens if the application provides that controller; the client must preserve its session when using that token.
4. `formLogin()` relies on session cookies; the CSRF token is an additional guard for requests needing anti-forgery protection.
5. If the application has multiple `SecurityFilterChain` beans, the repository applies only to requests entering **the chain actually selected**.

There is no need to declare a separate repository bean when configuring a single chain. When configuring multiple chains, use `securityMatcher(...)` and `@Order` carefully, as `FilterChainProxy` uses the first matching chain.

### Custom Names for the Frontend

```java
HttpSessionCsrfTokenRepository repository =
    new HttpSessionCsrfTokenRepository();

repository.setHeaderName("X-APP-CSRF");
repository.setParameterName("csrf_value");

http.csrf(csrf -> csrf.csrfTokenRepository(repository));
```

This configuration lives inside the `SecurityFilterChain` builder block where `HttpSecurity http` is available. The client must use the exact new header/parameter names. If views reference `_csrf.headerName` or `_csrf.parameterName`, that metadata reflects the repository config and avoids hardcoding.

### Exemptions for Endpoints Not Using User-Session Tokens

A webhook invoked by an external system normally cannot send a web app session CSRF token. When genuinely needed, you can narrow an exemption to specific endpoints:

```java
http.csrf(csrf -> csrf
    .csrfTokenRepository(new HttpSessionCsrfTokenRepository())
    .ignoringRequestMatchers("/webhooks/provider-a"));
```

The webhook still needs an appropriate verification mechanism such as a signature, timestamp, or replay protection. Do not apply a blanket exemption to `/api/**` just because a test tool or SPA is currently missing a token. For APIs using login cookies, omitting CSRF can introduce a vulnerability.

## 8. Login, Logout, Session Timeout, and Token Invalidation

Because tokens live in `HttpSession`, their lifecycle is affected when the session changes. Furthermore, Spring Security can actively clear tokens during authentication and logout processing.

| Event | Effect on Token | What the Client Should Do |
| --- | --- | --- |
| Session active and token not cleared | Repository reads the same raw token again | Use the session's still-valid token |
| Session does not exist yet | `loadToken()` returns `null` | Obtain token via form or endpoint when needed |
| Session expired | Old raw token is not found in the current session | Reload the form / fetch a new token |
| Successful login | Security strategy may clear pre-login token | Refresh token before the next unsafe request |
| Logout | Logout handler may clear the token | If further requests are made, fetch a new token |
| Multiple tabs sharing a session | Can share the raw token while valid | Refresh token in older tabs after session state changes |
| Changing the token session attribute name | Previously stored value is no longer found under the new name | Align configuration and account for old-token failures |

In standard Spring Security configurations, `CsrfAuthenticationStrategy` and `CsrfLogoutHandler` clear the token—conceptually equivalent to `saveToken(null, request, response)`. A fresh token is then generated when needed next. This prevents a token from surviving across authentication context transitions.

**Do not equate changing the session ID with rotating the CSRF token.** *Session fixation* protection can change the session ID, whereas clearing or regenerating the CSRF token belongs to a separate mechanism. To explain a specific failure, inspect both the session strategy and the token invalidation step.

### Session Timeout While a User Is Filling Out a Form

A user might open `GET /checkout`, spend 30 minutes filling out the form, and then submit. Meanwhile, the session can expire; the `POST` request submits a token belonging to the old session. `HttpSessionCsrfTokenRepository` cannot find an expected token, so `CsrfFilter` may return `403` even though the HTML contained a `_csrf` field.

The product-level fix is to let the user reload the form or restore their session gracefully with a clear message that the session expired. Do not work around this by disabling CSRF globally; that merely hides the root cause.

### Multi-Instance Clusters

This repository does not synchronize sessions across application nodes on its own. It relies on how the Servlet container or session manager provides `HttpSession`. Behind a load balancer, you must design **sticky sessions**, **session replication**, or a shared session store such as an appropriate Spring Session setup.

A failure pattern:

```text
GET /profile/edit  --> Node A  --> Session S holds CSRF token T
POST /profile/edit --> Node B  --> No data for Session S
                               --> loadToken() returns null
                               --> CsrfFilter rejects with 403
```

Investigate session infrastructure if errors only appear when switching nodes, after rollouts, or when a load balancer changes routing. Renaming the CSRF header will not solve a lost session.

## 9. Raw Tokens, Masked Tokens, and Request Handlers

In modern Spring Security, `XorCsrfTokenRequestAttributeHandler` can use a **randomly masked** token representation to mitigate BREACH risks when tokens appear in compressed response bodies.

- `HttpSessionCsrfTokenRepository` stores the **raw token** in the session.
- Views accessing the token through the request handler may receive a **masked representation**, so the string in HTML can differ across renders.
- When a client sends a masked token, the request handler decodes that representation before the filter compares it with the raw token.
- An SPA returning the raw token in a header must ensure the request handler is configured to resolve that raw format properly.

Accordingly, seeing two tabs in the same session display different `_csrf` values is **not sufficient proof** that the repository generated two different raw tokens. Check the active request handler and Spring Security version.

Never extract the token directly from the session attribute to send to JavaScript: doing so bypasses the token-exposure layer that may apply masking. If you need a token-issuing endpoint, use the `CsrfToken` exposed by the request handler as shown in section 5.

## 10. Testing Generate, Save, Load, and Delete with Spring Test

The examples below use JUnit 5, `spring-test`, and `spring-security-web`. The goal is to directly test **session-backed repository state** before additionally testing paths through `CsrfFilter`.

### Test A: Generating a Token Does Not Put It into the Session Yet

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.security.web.csrf.HttpSessionCsrfTokenRepository;

import static org.junit.jupiter.api.Assertions.*;

class HttpSessionCsrfTokenRepositoryTest {

    @Test
    void generateDoesNotStoreUntilSave() {
        var repository = new HttpSessionCsrfTokenRepository();
        var request = new MockHttpServletRequest();
        var response = new MockHttpServletResponse();

        assertNull(repository.loadToken(request));
        assertNull(request.getSession(false)); // No session yet

        CsrfToken generated = repository.generateToken(request);
        assertNotNull(generated.getToken());
        assertFalse(generated.getToken().isEmpty());
        assertNull(repository.loadToken(request));
        assertNull(request.getSession(false)); // Generate alone does not create session

        repository.saveToken(generated, request, response);
        assertNotNull(request.getSession(false));
        assertEquals(
            generated.getToken(),
            repository.loadToken(request).getToken());
    }
}
```

This test demonstrates that **`generateToken()` and `saveToken()` are two distinct operations**. The test does not replace HTTP integration testing; it verifies storage behavior in `MockHttpSession` when `saveToken` is called.

### Test B: The Token Belongs to the Session and Can Be Loaded on Another Request

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.security.web.csrf.HttpSessionCsrfTokenRepository;

import static org.junit.jupiter.api.Assertions.*;

class SessionTokenRoundTripTest {

    @Test
    void tokenIsAvailableInTheSameSession() {
        var repository = new HttpSessionCsrfTokenRepository();
        var first = new MockHttpServletRequest();
        var response = new MockHttpServletResponse();

        CsrfToken token = repository.generateToken(first);
        repository.saveToken(token, first, response);

        MockHttpSession session = (MockHttpSession) first.getSession(false);
        var second = new MockHttpServletRequest();
        second.setSession(session);

        assertEquals(
            token.getToken(),
            repository.loadToken(second).getToken());

        var unrelated = new MockHttpServletRequest();
        assertNull(repository.loadToken(unrelated));
    }
}
```

This simulates two requests sharing **the same `MockHttpSession`**. In a real browser, sharing the same session depends on cookies, path, domain, and container session settings.

### Test C: Clearing the Token Does Not Invalidate the Session

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.web.csrf.HttpSessionCsrfTokenRepository;

import static org.junit.jupiter.api.Assertions.*;

class SessionTokenClearTest {

    @Test
    void clearingTokenDoesNotInvalidateSession() {
        var repository = new HttpSessionCsrfTokenRepository();
        var request = new MockHttpServletRequest();
        var response = new MockHttpServletResponse();

        var token = repository.generateToken(request);
        repository.saveToken(token, request, response);
        assertNotNull(repository.loadToken(request));

        repository.saveToken(null, request, response);

        assertNull(repository.loadToken(request));
        assertNotNull(request.getSession(false));
    }
}
```

Because `saveToken(null, ...)` does not automatically invalidate the entire `HttpSession`, the application can still have an active session **without the old CSRF token**. A subsequent request needing a new token must go through an appropriate token-issuing flow.

### Test D: Testing the Filter with MockMvc

To directly verify that `POST` requests are blocked or allowed by `CsrfFilter`, use `spring-security-test`:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
@WithMockUser(username = "learner")
class CsrfFilterIntegrationTest {

    @Autowired
    MockMvc mvc;

    @Test
    void postNeedsValidCsrfToken() throws Exception {
        mvc.perform(post("/settings"))
            .andExpect(status().isForbidden());

        mvc.perform(post("/settings").with(csrf().useInvalidToken()))
            .andExpect(status().isForbidden());

        mvc.perform(post("/settings").with(csrf()))
            .andExpect(status().isOk());
    }
}
```

This example assumes the project has a `POST /settings` endpoint returning HTTP `200` on success, an authorized test user, and CSRF enabled on the chain. If the controller returns another status, update the expectations accordingly. `.with(csrf())` tests the filter path, but **does not prove** `HttpSessionCsrfTokenRepository` preserves the token across two real HTTP requests. Add tests that keep the same session and use the token actually issued by `GET /csrf`.

### Integration Testing with Exact Session Continuity

An end-to-end scenario should follow these steps:

1. Call `GET /csrf` or `GET /form` and capture the token the client actually receives.
2. Preserve the session across requests, e.g. using a cookie jar in an HTTP client or `MockHttpSession` in MockMvc.
3. Send `POST` with the matching cookie/session and token in the header or form parameter; expect the request to pass CSRF.
4. Send that same token from a **different session**; expect the token to be invalid for that session.
5. Clear the token or simulate session timeout, then verify whether the client retrieves a fresh token.

Do not just pass `.with(csrf())` on every request and conclude that the repository lifecycle is proven: that helper primarily sets up a valid token for testing the filter.

## 11. Diagnosing Session-Related CSRF Errors

| Symptom | Possible Cause | Check First |
| --- | --- | --- |
| `GET /form` works, `POST /form` returns `403` | Missing form field/header or missing session cookie | Rendered HTML, HTTP request body, cookies |
| `_csrf` is present yet `403` happens after a while | Session timeout or stale token | Session between GET and POST |
| Right after logging in, next request gets `403` | Pre-login token was cleared | Post-authentication token refresh flow |
| Fails only when load balancer switches nodes | Other node lacks the same session | Session sharing, sticky sessions |
| HTML renders different tokens across responses | Request handler may generate masked tokens | Active handler and raw token in session |
| `GET /csrf` did not issue a token as expected | Token not accessed due to deferred loading | Does the endpoint call `getToken()`? |
| `POST /login` has `permitAll()` yet returns `403` | CSRF check runs before authorization | Form login and chain containing `CsrfFilter` |
| Valid token yet still `403` | Authorization or another filter rejected it | Exception logs and which filter actually blocked |

Root-cause checklist:

1. **Identify the security chain.** With multiple chains, inspect the first matching chain, its repository, and its CSRF policy.
2. **Identify where the token is issued.** Did the view or API actually read `_csrf.token`?
3. **Inspect the session.** Is the `JSESSIONID` cookie valid, and do the token-fetching request and token-submitting request share the same session?
4. **Inspect the client token.** Do the header/form parameter name and masked/raw format match the request handler?
5. **Check lifecycle events.** Did login/logout, timeout, node switching, or session invalidation just happen?
6. **Identify the blocking filter.** Look for signs of `MissingCsrfTokenException`, `InvalidCsrfTokenException`, or another authorization error.

You can temporarily enable logging in development:

```properties
logging.level.org.springframework.security.web.FilterChainProxy=DEBUG
logging.level.org.springframework.security.web.csrf=TRACE
```

Never print real CSRF tokens or session IDs into shared logs, and do not keep verbose debug logging enabled unnecessarily in production. Merely seeing `403` and turning off CSRF can strip an important defense layer from cookie-authenticated applications.

## 12. Relationship with CORS, SameSite, CSP, and Other HTTP Protections

`HttpSessionCsrfTokenRepository` only solves **storing the expected token**. It works alongside other mechanisms in this module:

| Mechanism | Role |
| --- | --- |
| `CsrfFilter` | Decides which requests undergo CSRF checks, verifies tokens, and blocks invalid ones |
| `HttpSessionCsrfTokenRepository` | Binds the expected token to the server-side session |
| CORS | Governs cross-origin JavaScript access and preflight; does not replace CSRF tokens |
| Cookie `SameSite` | Limits some cases of cross-site cookie transmission |
| Cookie `HttpOnly` | Restricts JavaScript from reading cookies; does not stop browsers from attaching them |
| Cookie `Secure`, HTTPS, HSTS | Help protect the transport channel and cookies |
| CSP and XSS defenses | Restrict malicious scripts that could abuse tokens and page privileges |
| HTTP firewall | Inspects/rejects certain malformed requests before deeper application processing |
| Session management | Manages timeouts, invalidation, session fixation, and session availability |

A stateless model using only bearer tokens **explicitly** placed by the client in the `Authorization` header can have a different CSRF threat model. However, if an application stores a JWT in a cookie that the browser sends automatically, CSRF risk still applies even if the backend stores no session. Evaluate based on how credentials are transmitted, not on labels like "REST" or "stateless".

Do not pass `HttpSessionCsrfTokenRepository` into WebFlux's `ServerHttpSecurity`. Reactive uses `ServerCsrfTokenRepository` operating on `ServerWebExchange` and corresponding reactive types.

## 13. Common Pitfalls and Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "Calling `generateToken()` puts the token into the session" | You need `saveToken()` or to let Spring Security coordinate the lifecycle |
| "Passing through `CsrfFilter` means GET created a session" | `DeferredCsrfToken` can defer loading and saving |
| "Having the session cookie makes POST safe" | Unsafe requests also need a valid token via form/header |
| "`permitAll()` disables CSRF" | `permitAll()` is an authorization rule |
| "Different `_csrf` strings always mean different raw tokens" | The request handler can mask the token per response |
| "`saveToken(null, ...)` destroys all session data" | The repository clears the token, not the whole session by default |
| "Testing with `.with(csrf())` proves sessions work across browsers" | You need a round trip with the actual session and issued token |
| "If you get 403, open CORS or disable CSRF" | Identify the specific filter and root cause first |

## 14. Practice Questions

1. Why can a token belonging to session A generally not validate for session B?
2. Distinguish `generateToken()`, `saveToken()`, and `loadToken()`. In which operation might the repository create an `HttpSession`?
3. Why might `GET /health` not create a session even though the request passes through `CsrfFilter`?
4. Why can `POST /login` still receive `403` even when `/login` has `permitAll()`?
5. Two tabs display different `_csrf` values: what should you check to tell a masked token apart from a distinct raw token?
6. If `POST` failures occur only when a load balancer switches nodes, which infrastructure layer should you inspect?
7. How does testing the `generate → save → load → delete` lifecycle differ from testing `CsrfFilter` with MockMvc?

**Remember:** `HttpSessionCsrfTokenRepository` manages **the expected raw token inside `HttpSession`**. `CsrfTokenRequestHandler` exposes and interprets client-submitted tokens; `CsrfFilter` enforces the check and rejects invalid requests. When encountering `403` in a Servlet app using session cookies, trace the chain **fetch token → preserve same session → submit token → filter verification**, especially after login/logout, on session expiration, and in multi-instance deployments.
