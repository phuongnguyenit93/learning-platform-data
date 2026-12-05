# Testing When Tokens Are Cleared or Rotated After Authentication

In **Spring Security Servlet**, a CSRF token used to submit a login form **does not necessarily stay valid right after login succeeds**. In standard authentication and CSRF configurations, `CsrfAuthenticationStrategy` clears the old token upon authentication, and `CsrfLogoutHandler` clears the token upon logout. A new token may **not even be generated yet at the moment of clearing**: the `DeferredCsrfToken` mechanism usually defers reading or creating a token until a request actually asks for it. Understanding both moments—*clearing* and *re-issuing*—explains why an SPA's very first request after login/logout can receive HTTP `403`, even though the login form's token moments earlier was valid.

This lesson belongs to the **CSRF on Servlet** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module. The module's scope covers Spring Security's HTTP and browser defenses—CSRF, CORS, security headers, CSP, HSTS, the HTTP firewall, and session protection—configuring both Servlet and Reactive stacks and testing web attack scenarios. This lesson focuses on **Servlet** (`HttpSecurity`, `CsrfFilter`, `CsrfTokenRepository`, session authentication strategies, and logout handlers); in WebFlux, switch to the corresponding reactive APIs.

**After this lesson, you will be able to:** pinpoint when old CSRF tokens are cleared in the authentication lifecycle; distinguish token invalidation from new token generation; verify behavior in both `HttpSessionCsrfTokenRepository` and `CookieCsrfTokenRepository`; design pre/post-login and logout token flows for MVC/SPAs; write JUnit/MockMvc tests; and diagnose errors caused by stale tokens, session fixation, cookies, or raw/masked tokens without disabling CSRF.

## 1. One Login Cycle Can Involve Two Different Tokens

Suppose an application uses sessions and form login. Before login, the server issued raw token `T0` so the form could submit `POST /login`. This token proves the browser received content from the application in the right context; it is **not an identity authentication token**.

Once login succeeds, the authentication strategy can **clear `T0` from the repository**. On a subsequent request, if a controller, view, or `CsrfFilter` needs a CSRF token, the repository can generate a fresh raw token `T1`. Afterward, data-writing requests must use the token matching the current state.

```text
GET /login
    Repository has no token yet -> generates/saves T0 when form needs it
    Form receives masked(T0) or T0 depending on request handler

POST /login + form token
    CsrfFilter verifies against T0 -> valid
    Authentication checks credentials -> succeeds
    CsrfAuthenticationStrategy -> clears T0
    Login response finishes; T1 does not have to exist yet

GET /csrf or GET /form after login
    Repository no longer holds T0
    A component needs token -> generates/saves T1

POST /api/profile
    Token T1 -> passes CSRF
    Token T0 -> no longer valid for current repository
```

Here `T0` and `T1` are symbolic labels, not real values. Tokens are generated from an appropriate random source; **never derive a new token by incrementing numbers, mutating strings, or inventing one on the frontend**.

### Three Moments Not to Collapse Into One

| Moment | What Happens? | Is a New Raw Token Guaranteed to Be Issued to the Client? |
| --- | --- | --- |
| `CsrfFilter` checks `POST /login` | Compares client token with expected token before login processing | **No**; this checks the existing token |
| Authentication strategy clears token | Repository is told to delete the old token | **No**; clearing does not automatically issue a new token |
| A later request actually accesses a token | Deferred token resolves; if absent, repository can generate/save a new token | **Yes**, once the client-facing exposure step completes |

Accordingly, an SPA keeping the same CSRF header in memory after receiving a successful login response may send **an invalidated token** on its next request. Never work around this by putting `permitAll()` on data-writing endpoints or disabling `csrf()`.

## 2. Raw Tokens, Masked Tokens, and Repository State

Separate at least four conceptual entities:

| Concept | Example | Role |
| --- | --- | --- |
| **Expected raw token** | `T0`, then `T1` | Stored by `CsrfTokenRepository` for `CsrfFilter` to compare |
| **Masked token** | `mask(T0, R)` | `XorCsrfTokenRequestAttributeHandler` may expose to forms to mitigate BREACH |
| **Client-submitted token** | CSRF header or form parameter | Request handler resolves this value back to raw token |
| **Token-holding session/cookie** | `HttpSession` or `XSRF-TOKEN` | State source where repository looks up current token |

**A change in a masked token does not prove the raw token was cleared or rotated.** If `XorCsrfTokenRequestAttributeHandler` re-exposes the same raw token with a different random mask, two GETs can produce two different masked strings while the expected token remains untouched. Conversely, after the authentication strategy clears the raw token, an old masked token still decodes cleanly to `T0`, yet the filter rejects it because the repository no longer expects `T0`.

```mermaid
flowchart LR
    A["Repository: raw T0"] --> B["GET #1: masked(T0, R1)"]
    A --> C["GET #2: masked(T0, R2)"]
    B --> D["Resolve -> T0"]
    C --> D
    A --> E["Auth succeeds: clear T0"]
    E --> F["Next token access: raw T1"]
    D --> G{"Compare against post-auth T1?"}
    F --> G
    G --> H["T0 != T1 -> CSRF rejected"]
```

**Never compare two `${_csrf.token}` values in HTML to conclude rotation occurred.** To verify clearing/rotation, observe the raw value stored in the repository, that the repository reports a missing token right after the strategy runs, and the moment a new token materializes.

## 3. Components Governing Token Lifecycle

In Servlet, these classes collaborate:

| Component | Responsibility and Impact on Token Timing |
| --- | --- |
| `CsrfFilter` | Enforces CSRF verification on protected requests, including `POST /login` per default matcher |
| `CsrfTokenRepository` | `loadToken`, `generateToken`, `saveToken`; governs where expected tokens are stored/cleared |
| `DeferredCsrfToken` | Defers fetching/generating tokens until needed; `get()` and `isGenerated()` |
| `CsrfTokenRequestHandler` | Exposes tokens on requests and resolves raw/masked tokens sent by clients |
| **`CsrfAuthenticationStrategy`** | In auth flows using session-authentication strategies, asks repository to clear old token upon authentication |
| **`CsrfLogoutHandler`** | Clears old token in logout flows including this handler |
| Other `SessionAuthenticationStrategy` | Can rotate session ID or session state against session fixation; does not automatically rotate CSRF tokens |
| Frontend/forms | Fetches tokens before unsafe requests, refreshes on login/logout state changes, and sends via right channel |

**Important scope note:** never assert that every custom authentication flow, HTTP Basic, or bearer-token API invokes `CsrfAuthenticationStrategy`. In Spring Security-managed authentication flows with standard CSRF/session configurations, the strategy is wired in to clear tokens. If an app writes custom filters or calls `AuthenticationManager` and saves `SecurityContext` manually, verify whether the strategy is actually invoked rather than assuming rotation happens automatically.

### Distinguishing CSRF and Session Fixation

`SessionAuthenticationStrategy` can bundle several session-related strategies: session fixation protection, concurrent session limits, session persistence, and CSRF token clearing. For example, **changing the session ID** (`changeSessionId()`) can preserve session attributes depending on implementation. **Clearing the CSRF token is a distinct action** handled by the CSRF strategy; never conclude the token changed merely because `JSESSIONID` changed.

In a session-based app, **verify both**: that post-login session ID/instance follows your fixation policy, and that the old CSRF token was evicted by the strategy. Also never use CSRF token deletion as a substitute for session fixation protection.

## 4. Overall Sequence: CSRF Is Checked Before Authentication Completes

A typical Spring Security Servlet form-login flow follows this order:

```mermaid
sequenceDiagram
    participant B as Browser
    participant F as CsrfFilter
    participant A as Authentication Filter
    participant S as CsrfAuthenticationStrategy
    participant R as CsrfTokenRepository
    B->>F: POST /login + token T0 + session cookie
    F->>R: loadDeferredToken().get()
    R-->>F: Expected token T0
    F->>F: Compare resolved token with T0
    alt Invalid token
        F-->>B: 403; login not processed
    else Valid token
        F->>A: Request proceeds
        A->>A: Authenticate username/password
        alt Invalid credentials
            A-->>B: Handle login failure
        else Valid credentials, strategy integrated
            A->>S: onAuthentication(...)
            S->>R: saveToken(null, request, response)
            R-->>S: T0 cleared from store
            A-->>B: Login succeeds / redirect
        end
    end
```

The diagram depicts primary responsibilities, not a guaranteed exact ordering across *every* session strategy, success handler, and response header in every Spring Security version or custom app. What to verify is: **the login request must pass CSRF first**, and **clearing the old token occurs on the successful authentication branch when `CsrfAuthenticationStrategy` is invoked**.

Failed logins **do not by default** invoke the authentication-success strategy to clear CSRF tokens. However, an app with custom failure handlers or session logic might still alter sessions/tokens; test your application's actual failure path.

### Does Form Login with `permitAll()` Still Require CSRF?

Yes, under standard CSRF matchers:

```java
http
    .authorizeHttpRequests(auth -> auth
        .requestMatchers("/login", "/csrf").permitAll()
        .anyRequest().authenticated())
    .formLogin(form -> form.permitAll());
```

`permitAll()` is an **authorization** rule; it does not exempt `POST /login` from `CsrfFilter`. If login lacks a token, it is rejected before password verification ever runs. Never fix this by allowing unsafe requests without CSRF tokens.

## 5. `CsrfAuthenticationStrategy`: Clears Tokens Without Guaranteeing Immediate Re-Issuance

API path:

```java
org.springframework.security.web.csrf.CsrfAuthenticationStrategy
```

The class implements `SessionAuthenticationStrategy` and can be constructed with a repository:

```java
import org.springframework.security.web.csrf.CsrfAuthenticationStrategy;
import org.springframework.security.web.csrf.CsrfTokenRepository;

CsrfAuthenticationStrategy strategy =
    new CsrfAuthenticationStrategy(csrfTokenRepository);
```

When invoked on the successful authentication branch, `onAuthentication(...)` instructs the repository to remove the old token from storage (essentially `saveToken(null, ...)` behavior). Thus after the strategy runs, `repository.loadToken(...)` can return `null`, depending on storage and the current request.

Contrast that with calling:

```java
// Separate illustrative code, not inside the strategy implementation:
CsrfToken newToken = csrfTokenRepository.generateToken(request);
csrfTokenRepository.saveToken(newToken, request, response);
```

The second snippet **manually generates/saves a token** and should only be used when an application has an explicit reason; never drop it casually into a login handler. In the deferred model, the next request that needs a token will trigger the repository to load/generate/save via the standard flow.

**Useful terminology:** refer to the step after successful auth as **invalidation/clearing** (removing the old token). Refer to the follow-up `GET /csrf` request as **generation/issuing** (issuing a new token). When those two actions happen on separate requests, they are **two distinct events**.

## 6. `CsrfLogoutHandler`: Clearing Tokens on Logout

Class:

```java
org.springframework.security.web.csrf.CsrfLogoutHandler
```

implements `LogoutHandler`. When a logout flow actually executes this handler, it tells the repository to clear the active token:

```java
import org.springframework.security.web.csrf.CsrfLogoutHandler;
import org.springframework.security.web.csrf.CsrfTokenRepository;

CsrfLogoutHandler logoutHandler =
    new CsrfLogoutHandler(csrfTokenRepository);
```

`CsrfLogoutHandler.logout(request, response, authentication)` runs inside an active logout chain; it is not a controller endpoint itself. **A successful logout does not necessarily return a new CSRF token.** Only a post-logout GET to a login page or token bootstrap endpoint creates/issues the next token.

```text
Before logout: repository holds T1 (logged in)
POST /logout + valid token T1
    CsrfFilter checks T1
    LogoutFilter executes logout
    CsrfLogoutHandler clears T1
    Logout session may be invalidated
After logout: repository no longer holds old token
GET /login or GET /csrf (if rendering/issuing token)
    Repository generates token T2 for anonymous context when needed
```

In default Servlet configs with CSRF, logout normally uses **POST** instead of GET so another website cannot trigger logout via a simple navigation request. Never add `GET /logout` just for frontend convenience without evaluating CSRF impact.

### Do Not Conflate Clearing the CSRF Token with Destroying the Session

Logout can perform several actions: clearing `SecurityContext`, invalidating `HttpSession`, deleting login cookies, and clearing the CSRF token. Each has a different scope:

- When tokens live in the session, invalidating the session removes old token state, yet `CsrfLogoutHandler` still expresses the **intent to invalidate CSRF tokens** at the strategy level.
- When tokens live in a separate `XSRF-TOKEN` cookie, invalidating the session **does not automatically delete the CSRF cookie**. The repository must emit a cookie-clearing response if the browser should discard it.
- A system using custom logout handlers might skip default handlers; test the real logout chain rather than assuming behavior from the endpoint name.

### Failed Logins and Logout Requests with Bad Tokens

If `POST /login` fails CSRF, the authentication filter never processes credentials; the old token was not necessarily cleared by "failed login." Likewise, a `POST /logout` missing a CSRF token is blocked by `CsrfFilter` **before** `LogoutFilter` runs, so logout has not happened. A `403` response **is not** proof the session was logged out.

## 7. `DeferredCsrfToken` and the Gap Between Clearing and Regeneration

Once a token is cleared from the repository, the application usually needs no fresh token until a view or controller asks for one. `CsrfTokenRepository.loadDeferredToken(request, response)` provides on-demand loading; `DeferredCsrfToken.get()` triggers loading the expected token, and if none is found, can generate/save a fresh value.

```java
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.security.web.csrf.CsrfTokenRepository;
import org.springframework.security.web.csrf.DeferredCsrfToken;

DeferredCsrfToken deferred =
    csrfTokenRepository.loadDeferredToken(request, response);

// loadToken/generateToken/saveToken have not necessarily been called yet.
CsrfToken current = deferred.get(); // Loads/creates/saves when needed.
boolean generated = deferred.isGenerated();
```

This illustrates usage inside a method that already has `request`, `response`, and `csrfTokenRepository`; it is not guidance to replace `CsrfFilter`. Note that **`isGenerated()` can also trigger resolution** to determine whether a token had to be created. When measuring laziness, inspect state before calling `get()` or `isGenerated()`.

| Event | Session-Backed Repository | Cookie-Backed Repository |
| --- | --- | --- |
| Before authentication | Raw token `T0` in session | Raw token `T0` in `XSRF-TOKEN` cookie |
| Auth succeeds, CSRF strategy runs | Deletes session attribute holding `T0` | Emits expired `Set-Cookie` to delete `XSRF-TOKEN` |
| Auth response completes | `T1` does not have to exist yet | Browser must apply cookie deletion |
| GET not touching `_csrf` | May create no new token | May emit no new cookie |
| GET `/csrf` calls `getToken()` | If missing, generates and saves `T1` in session | If missing, generates and emits new token cookie |
| Unsafe request using `T0` afterward | Old token rejected | Old token rejected if no longer expected token |

**If the client sends the old token right after the repository was cleared**, `CsrfFilter` may have to generate a new expected token while checking the unsafe request and still return HTTP `403`. The error response may include a new cookie/session, yet that **does not turn the rejected request into a successful one**.

### Why Might `GET /home` Not Issue a New Token?

`CsrfFilter` can expose the `_csrf` request attribute via the handler without touching the raw token yet. If the `/home` template never reads `${_csrf.token}`, or the controller never calls `CsrfToken.getToken()`, deferred loading may **create no new token**. For SPAs, provide an **explicit token-issuing step** instead of assuming every GET emits a token.

## 8. The Two Repositories Clear Tokens Differently

### 8.1. `HttpSessionCsrfTokenRepository`

This repository stores raw CSRF tokens in a server-side `HttpSession` attribute. When the authentication strategy calls `saveToken(null, request, response)`, the repository removes that attribute. If a follow-up request still uses the same session, `loadToken()` returns `null` until a token is generated again.

```text
Session S, before login:
    [CSRF attribute] = T0

CsrfAuthenticationStrategy.onAuthentication(...):
    repository.saveToken(null, ...)

Session S or post-fixation session:
    [CSRF attribute] = absent

GET /csrf:
    repository.loadDeferredToken(...).get()
    [CSRF attribute] = T1
```

Not every login keeps the exact same `HttpSession` object: session fixation protection can rotate IDs or allocate a new session. What matters is measuring **whether the repository still returns the old raw token**, not merely comparing session IDs or masked form strings.

### 8.2. `CookieCsrfTokenRepository`

The cookie repository stores the raw token in a cookie, defaulting to `XSRF-TOKEN`. When clearing the token, the repository usually writes **`Set-Cookie` with `Max-Age=0`** and the configured cookie scope.

```http
HTTP/1.1 302 Found
Location: /
Set-Cookie: XSRF-TOKEN=; Path=/; Max-Age=0; ...
```

This is an **illustrative** response; attribute order and status vary by application. Key facts:

1. The cookie-deleting `Set-Cookie` lives on the **response**; it does not erase cookies from `request.getCookies()` mid-request.
2. The browser applies the deletion upon receiving the response; subsequent requests reflect the cleared cookie.
3. The deletion cookie must match the name, `Path`, and `Domain` used originally. If names/scopes changed during deployment, browsers can retain stale cookies.
4. If the repository creates a fresh token on a post-logout/login GET, that response emits **a new `Set-Cookie`** with token `T1`.

Therefore **never compare the in-flight request's cookies against the state right after `saveToken(null)`** to conclude deletion failed. Tests should simulate at least two requests and inspect `Set-Cookie`/cookie jars.

### CSRF Cookie vs. Authentication Cookie

The `XSRF-TOKEN` cookie does not prove a user is logged in. `JSESSIONID` or another auth cookie manages identity/session. `CookieCsrfTokenRepository.withHttpOnlyFalse()` may be needed if an SPA reads raw tokens via JavaScript, which is **never** a reason to disable `HttpOnly` on authentication cookies.

## 9. Basic Servlet Setup for Observing the Authentication Flow

An illustrative Spring Security Servlet 6.x setup using form login, a session repository, and the XOR handler:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.csrf.HttpSessionCsrfTokenRepository;
import org.springframework.security.web.csrf.XorCsrfTokenRequestAttributeHandler;

@Configuration
class SecurityConfiguration {

    @Bean
    HttpSessionCsrfTokenRepository csrfRepository() {
        return new HttpSessionCsrfTokenRepository();
    }

    @Bean
    SecurityFilterChain webSecurity(
            HttpSecurity http,
            HttpSessionCsrfTokenRepository csrfRepository)
            throws Exception {

        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login", "/csrf", "/css/**")
                    .permitAll()
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .logout(Customizer.withDefaults())
            .csrf(csrf -> csrf
                .csrfTokenRepository(csrfRepository)
                .csrfTokenRequestHandler(
                    new XorCsrfTokenRequestAttributeHandler()));

        return http.build();
    }
}
```

The example exposes a single repository bean so tests can inspect `loadToken()`. In standard Spring Security Servlet configs, `CsrfAuthenticationStrategy` and `CsrfLogoutHandler` are automatically integrated into framework-managed login/logout paths when CSRF is enabled. **There is no need to register a second token-clearing handler** just to follow this lesson; what matters is verifying the real integration path.

In particular, if an application replaces the entire session authentication strategy, writes a custom `UsernamePasswordAuthenticationFilter`, `AuthenticationSuccessHandler`, or implements custom logout, verify whether token-clearing hooks still fire. Default behavior can be lost if you bypass Spring Security's wiring.

### Token-Issuing Endpoint After Login/Logout

Add an endpoint the frontend can call **when it needs a token**:

```java
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestAttribute;
import org.springframework.web.bind.annotation.RestController;

@RestController
class CsrfBootstrapController {

    @GetMapping("/csrf")
    ResponseEntity<CsrfPayload> csrf(
            @RequestAttribute("_csrf") CsrfToken token) {

        CsrfPayload payload = new CsrfPayload(
            token.getHeaderName(),
            token.getParameterName(),
            token.getToken());

        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(payload);
    }

    record CsrfPayload(
        String headerName, String parameterName, String token) {}
}
```

`token.getToken()` materializes the token; with the XOR handler, the value returned by the endpoint is typically a **masked token**. With a session repository, the raw token is saved to the session; the session cookie must accompany follow-up requests. Whether the endpoint is public or authenticated depends on whether tokens are needed pre-login; the snippet above permits `/csrf` so pre-login bootstrapping works too.

**Never log or put CSRF tokens in URLs**, and never share cached token responses across users. `no-store` curbs caching, though it does not replace origin controls, CORS, authentication, and cookie scoping.

## 10. MVC Forms: Tokens Before and After Login

In a login form rendered by Spring MVC/Thymeleaf, the CSRF token sits in a hidden field:

```html
<form action="/login" method="post">
  <label for="username">Username</label>
  <input id="username" name="username" autocomplete="username">

  <label for="password">Password</label>
  <input id="password" type="password" name="password"
         autocomplete="current-password">

  <input type="hidden"
         th:name="${_csrf.parameterName}"
         th:value="${_csrf.token}">

  <button type="submit">Log in</button>
</form>
```

With `XorCsrfTokenRequestAttributeHandler`, `${_csrf.token}` is a masked representation of raw token `T0`. The server decodes it back to `T0` and verifies before checking credentials. When authentication succeeds, `CsrfAuthenticationStrategy` clears token `T0`.

After the browser follows the login redirect, another form page like `/account/settings` reads `_csrf.token`, prompting the repository to create/save a fresh raw token `T1` if needed. That form uses the value **rendered for the post-login state**, never reusing the hidden field from the earlier login page.

**Thymeleaf integration note:** Spring MVC can automatically insert the CSRF hidden field under certain `th:action` setups. Check rendered HTML and actual request payloads to avoid injecting two `_csrf` fields with conflicting values.

## 11. SPAs: Bootstrap Before Login, Refresh After Login, Refresh After Logout

In SPAs, tokens held in JavaScript state can outlive cookies/sessions and easily get reused across auth transitions. Explicitly design **three moments**:

1. **Before login:** fetch token `T0` matching the session/CSRF repository to submit the login request.
2. **After the server confirms login succeeded:** discard the old token from state and fetch current token `T1` before the next unsafe request.
3. **After logout completes:** discard `T1`; if another login or anonymous form is needed, bootstrap fresh token `T2`.

```mermaid
sequenceDiagram
    participant SPA as SPA
    participant API as Spring Security Servlet
    participant Repo as CSRF Repository
    SPA->>API: GET /csrf (anonymous)
    API->>Repo: Load/generate token T0
    API-->>SPA: headerName, tokenForClient(T0), session cookie if needed
    SPA->>API: POST /login + tokenForClient(T0)
    API->>API: Valid CSRF, valid credentials
    API->>Repo: Clear raw token T0
    API-->>SPA: Confirm login succeeded
    SPA->>API: GET /csrf (authenticated)
    API->>Repo: Load/generate token T1
    API-->>SPA: tokenForClient(T1)
    SPA->>API: POST /api/profile + tokenForClient(T1)
    API-->>SPA: 2xx if CSRF and permissions valid
    SPA->>API: POST /logout + tokenForClient(T1)
    API->>Repo: Clear raw token T1
    API-->>SPA: Confirm logout completed
    SPA->>API: GET /csrf (anonymous) when needed
    API-->>SPA: tokenForClient(T2)
```

**Note:** login and logout confirmation responses in the diagram are **application contracts**. With default `formLogin()`, Spring Security usually redirects and `fetch` follows redirects automatically; checking `response.ok` after `fetch("/login")` **is not enough** to tell whether login succeeded or failed, because both branches can end on a `200` HTML page. An SPA performing login via `fetch` should configure success/failure handlers returning clear statuses/JSON, or use normal form navigation and bootstrap tokens on app reload.

### Sample Client for a Designed JSON/SPA Auth Contract

Assume the server exposes `/csrf` returning `{headerName, parameterName, token}` per section 9, and login/logout APIs have explicit success confirmation **not relying on HTML redirects**:

```javascript
async function fetchCsrf() {
  const response = await fetch("/csrf", {
    method: "GET",
    credentials: "same-origin",
    cache: "no-store"
  });
  if (!response.ok) {
    throw new Error("Could not fetch CSRF token");
  }
  return response.json();
}

async function doLogin(username, password) {
  const before = await fetchCsrf();
  const body = new URLSearchParams({ username, password });

  const login = await fetch("/login", {
    method: "POST",
    credentials: "same-origin",
    headers: {
      "Content-Type": "application/x-www-form-urlencoded",
      [before.headerName]: before.token
    },
    body
  });

  // Only use this condition if backend has a clear success/failure contract
  // (e.g., 204 success, 401 failure, no redirect).
  if (login.status !== 204) {
    throw new Error("Login was not confirmed successful");
  }

  // Do not reuse token obtained prior to authentication.
  return fetchCsrf();
}

async function saveProfile(csrf, displayName) {
  return fetch("/api/profile", {
    method: "POST",
    credentials: "same-origin",
    headers: {
      "Content-Type": "application/json",
      [csrf.headerName]: csrf.token
    },
    body: JSON.stringify({ displayName })
  });
}

async function doLogout(csrf) {
  const response = await fetch("/logout", {
    method: "POST",
    credentials: "same-origin",
    headers: {
      [csrf.headerName]: csrf.token
    }
  });

  // Assumes server configured logout success to return 204.
  if (response.status !== 204) {
    throw new Error("Logout was not confirmed completed");
  }

  // Clear client-side state then re-issue anonymous token if needed.
  return fetchCsrf();
}
```

This is a **conditional client-side example**. When using default redirect-based `formLogin()` and logout, either configure success/failure/logout handlers or change the browser flow; **never** treat `204` as Spring Security's default response. Never store passwords or CSRF tokens in URLs/logs, and never use `localStorage` as a "forever token store" across sessions.

### Errors from Concurrent Requests Right After Login

An SPA might fire `POST /login` and simultaneously fire `POST /api/profile` with `T0`. If the update arrives after the server cleared `T0`, it can return `403`. **Gate auth-dependent unsafe requests** until login completes and the fresh token bootstrap finishes; never rescue unauthenticated races by disabling CSRF checks.

## 12. SPAs Using `CookieCsrfTokenRepository` Must Handle Cleared Cookies

With the cookie repository, an SPA typically reads the raw `XSRF-TOKEN` cookie (when `HttpOnly=false`) and sends that value in the `X-XSRF-TOKEN` header. The handler must accept **raw headers**, while HTML forms can keep using **masked tokens**.

Configure the repository:

```java
import org.springframework.security.web.csrf.CookieCsrfTokenRepository;

CookieCsrfTokenRepository repository =
    CookieCsrfTokenRepository.withHttpOnlyFalse();

repository.setCookieCustomizer(cookie -> cookie
    .path("/")
    .sameSite("Lax")
    .secure(true));
```

`setCookieCustomizer(...)` is a Spring Security 6.1+ API; `secure(true)` assumes HTTPS. Cookie scopes must match your real host, path, and deployment.

A Servlet handler exposing masked tokens for HTML while accepting raw headers from SPAs:

```java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.util.function.Supplier;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.security.web.csrf.CsrfTokenRequestAttributeHandler;
import org.springframework.security.web.csrf.CsrfTokenRequestHandler;
import org.springframework.security.web.csrf.XorCsrfTokenRequestAttributeHandler;
import org.springframework.util.StringUtils;

final class SpaCsrfTokenRequestHandler
        implements CsrfTokenRequestHandler {

    private final CsrfTokenRequestHandler plain =
        new CsrfTokenRequestAttributeHandler();

    private final CsrfTokenRequestHandler xor =
        new XorCsrfTokenRequestAttributeHandler();

    @Override
    public void handle(
            HttpServletRequest request,
            HttpServletResponse response,
            Supplier<CsrfToken> csrfToken) {
        xor.handle(request, response, csrfToken);
    }

    @Override
    public String resolveCsrfTokenValue(
            HttpServletRequest request,
            CsrfToken csrfToken) {
        String rawHeader = request.getHeader(csrfToken.getHeaderName());
        CsrfTokenRequestHandler resolver =
            StringUtils.hasText(rawHeader) ? plain : xor;
        return resolver.resolveCsrfTokenValue(request, csrfToken);
    }
}
```

Use in `SecurityFilterChain`:

```java
http.csrf(csrf -> csrf
    .csrfTokenRepository(repository)
    .csrfTokenRequestHandler(new SpaCsrfTokenRequestHandler()));
```

Here the handler **does not call `csrfToken.get()` on every GET**. A bootstrap endpoint explicitly accesses the token so the CSRF cookie is generated when missing:

```java
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestAttribute;
import org.springframework.web.bind.annotation.RestController;

@RestController
class CookieCsrfBootstrapController {

    @GetMapping("/csrf")
    ResponseEntity<Void> bootstrap(
            @RequestAttribute("_csrf") CsrfToken token) {
        token.getToken(); // Resolve deferred token.
        return ResponseEntity.noContent()
            .cacheControl(CacheControl.noStore())
            .build();
    }
}
```

When login succeeds, `CsrfAuthenticationStrategy` can emit a response deleting `XSRF-TOKEN`. After the browser applies the cookie deletion, `GET /csrf` generates/emits a fresh raw-token cookie when needed. The SPA reads the new cookie and sends the raw header.

**Do not assume a new cookie exists the instant the login response arrives.** Deleting the cookie and issuing a new cookie are two steps that can happen across two separate requests. If the frontend reads the cookie too early, the token can be `null`; call bootstrap at the right time, await the response, and verify the browser accepted the cookie.

### Important Limitation of the Hybrid Handler

In the example above, **CSRF header present → plain resolver**, and no header → XOR resolver for forms. A client sending a **masked token in a header** would be treated as raw and fail. This is an **application contract**, not automatic detection of arbitrary token types. When using a JSON endpoint returning masked tokens, use a matching XOR resolver instead of mixing two protocols.

## 13. Logout: Pre-Logout Tokens Must Not Be Reused for the Next Login

In a form page, `POST /logout` passes through `CsrfFilter` to verify the active token `T1`; then `CsrfLogoutHandler` removes `T1`. A new login form after logout needs a fresh token:

```html
<form action="/logout" method="post">
  <input type="hidden"
         th:name="${_csrf.parameterName}"
         th:value="${_csrf.token}">
  <button type="submit">Log out</button>
</form>
```

**Never carry the hidden field from a logout form over into a new login form.** A sound design re-renders the login form after logout, or calls the CSRF bootstrap endpoint in the anonymous context to fetch a new token.

For SPAs, if `POST /logout` returns the default redirect and the browser follows it, never inspect `response.ok` alone to assume logout finished. Use a logout success handler with an explicit HTTP contract when calling via `fetch`, or let the browser navigate to the login page and obtain tokens the MVC way.

### What If an Old Token Still "Works" After Logout?

First verify **whether the request actually passed through the right `CsrfFilter` and repository/chain**. If a cookie-repository token is still sent by the browser under the same cookie after a custom logout flow skipped `CsrfLogoutHandler`, the old raw token may remain the expected token. That is an integration-path bug to investigate, not a reason to claim Spring Security "doesn't rotate tokens."

Systems using JWTs in cookies or custom bearer auth can have different lifecycles because default authentication/logout strategies do not automatically run. To enforce invalidation on demand, integrate and test at the exact authentication/logout hook.

## 14. Timing Mistakes: Conclusions Easy to Get Wrong

| Observation | Do Not Jump to This Conclusion | How to Verify |
| --- | --- | --- |
| `JSESSIONID` changed after login | CSRF token definitely rotated | Read raw token in repository or test invalidation |
| Two HTML masked tokens differ | Raw token was cleared | Compare expected raw tokens; XOR masking creates random strings |
| `POST /login` returned `302` | New token was definitely already generated | Inspect `loadToken()` after strategy and bootstrap GET |
| Login response had `Set-Cookie` clearing XSRF token | JavaScript is already reading the new cookie | Wait for browser to process response, then call GET `/csrf` |
| `GET /home` succeeded | SPA now has a fresh token | Did the view/controller actually call `getToken()`? |
| First `POST` after login returned `403` | Login definitely failed | Check login success/session and token refresh |
| `POST /logout` got `403` | User is now logged out | Check whether LogoutFilter ran; did CSRF block it first? |
| Token invalid after login | All kinds of tokens must expire too | Distinguish CSRF tokens from access tokens / remember-me tokens |
| Old token still matches after custom login | All Spring Security configs are broken | Verify whether custom auth flow invokes `CsrfAuthenticationStrategy` |
| `MissingCsrfTokenException` | Client definitely omitted the header | Repository may lack an expected token even when an old header exists |

A more practical diagnostic question is: **"On which request can raw token `T0` still be read? Which request clears it? Which request first materializes `T1`?"** Those are facts to measure in tests, never inferred from masked strings or single status codes.

## 15. JUnit: Proving `CsrfAuthenticationStrategy` Clears Session Tokens

To measure **the exact clearing moment** without noise from login forms, browser cookies, or controllers, start by unit testing `CsrfAuthenticationStrategy` directly with `HttpSessionCsrfTokenRepository`.

The snippet uses JUnit 5, `spring-test`, and `spring-security-web`:

```java
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.web.csrf.CsrfAuthenticationStrategy;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.security.web.csrf.DeferredCsrfToken;
import org.springframework.security.web.csrf.HttpSessionCsrfTokenRepository;

import static org.junit.jupiter.api.Assertions.*;

class AuthenticationCsrfResetTest {

    @Test
    void clearsStoredTokenAtAuthenticationThenCreatesOnlyWhenNeeded()
            throws Exception {
        var repository = new HttpSessionCsrfTokenRepository();
        var request = new MockHttpServletRequest("POST", "/login");
        var response = new MockHttpServletResponse();

        // Prepare saved token prior to authentication.
        CsrfToken before =
            repository.loadDeferredToken(request, response).get();
        assertEquals(before.getToken(),
            repository.loadToken(request).getToken());

        Authentication authentication =
            UsernamePasswordAuthenticationToken.authenticated(
                "learner",
                null,
                List.of(new SimpleGrantedAuthority("ROLE_USER")));

        new CsrfAuthenticationStrategy(repository)
            .onAuthentication(authentication, request, response);

        // Check immediately AFTER strategy, BEFORE requesting a new token.
        assertNull(repository.loadToken(request));

        DeferredCsrfToken deferred =
            repository.loadDeferredToken(request, response);
        assertNull(repository.loadToken(request));

        // Only at this get() call is the next token generated/saved.
        CsrfToken after = deferred.get();
        assertTrue(deferred.isGenerated());
        assertNotEquals(before.getToken(), after.getToken());
        assertEquals(after.getToken(),
            repository.loadToken(request).getToken());
    }
}
```

The test pins down **the state transition point**:

```text
Initial loadDeferredToken(...).get() -> T0 saved
CsrfAuthenticationStrategy.onAuthentication(...) -> T0 gone
Next loadDeferredToken(...) -> T1 does not have to exist yet
deferred.get() -> T1 generated and saved
```

The test reuses the same `MockHttpServletRequest` to isolate the CSRF strategy's effect from **session fixation**. It does not prove a complete form login calls the strategy at the right time; that requires real integration testing.

### Never Test Laziness by Calling `isGenerated()` First

In deferred implementations, `isGenerated()` can force the token to resolve in order to report whether one had to be created. If your goal is proving *no new token exists yet after clearing*, call `repository.loadToken(request)` **before** touching `deferred.get()` or `deferred.isGenerated()`.

### How Should Failed-Authentication Tests Be Designed?

`CsrfAuthenticationStrategy` runs on the **successful authentication** contract. In a unit test, simply **not calling `onAuthentication(...)`** keeps the active token in the repository; yet that doesn't prove every authentication failure handler in a real app leaves tokens intact. Test the wrong-password branch via MockMvc to catch custom failure handlers that invalidate sessions or tokens.

## 16. JUnit: `CsrfLogoutHandler` Clears Session Tokens Without Logging Out the User Alone

`CsrfLogoutHandler` handles only the CSRF token. It is **not** a complete logout replacement (never treat it as the sole step needed to clear `SecurityContext` or invalidate sessions).

```java
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.web.csrf.CsrfLogoutHandler;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.security.web.csrf.HttpSessionCsrfTokenRepository;

import static org.junit.jupiter.api.Assertions.*;

class LogoutCsrfResetTest {

    @Test
    void logoutHandlerRemovesSessionToken() {
        var repository = new HttpSessionCsrfTokenRepository();
        var request = new MockHttpServletRequest("POST", "/logout");
        var response = new MockHttpServletResponse();
        CsrfToken old =
            repository.loadDeferredToken(request, response).get();

        Authentication authentication =
            UsernamePasswordAuthenticationToken.authenticated(
                "learner",
                null,
                List.of(new SimpleGrantedAuthority("ROLE_USER")));

        new CsrfLogoutHandler(repository)
            .logout(request, response, authentication);

        assertNull(repository.loadToken(request));

        // Calling CsrfLogoutHandler alone does NOT mean the session was invalidated.
        assertNotNull(request.getSession(false));

        CsrfToken current =
            repository.loadDeferredToken(request, response).get();
        assertNotEquals(old.getToken(), current.getToken());
    }
}
```

In a real logout flow, multiple `LogoutHandler` instances run sequentially: the CSRF handler, the context-clearing handler, and session/cookie handlers. This unit test deliberately isolates **the CSRF token** to prove the clearing mechanism, without concluding the entire authentication state was wiped.

## 17. JUnit: Cookie Cleared on Response, New Token on Next Request

With `CookieCsrfTokenRepository`, a test calling `repository.loadToken()` on **the same request after clearing** can mislead: the original request still carries the old cookie. Inspect the cookie-deleting response and build a new request simulating the browser after applying `Set-Cookie`.

```java
import jakarta.servlet.http.Cookie;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.web.csrf.CookieCsrfTokenRepository;
import org.springframework.security.web.csrf.CsrfAuthenticationStrategy;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.security.web.csrf.DeferredCsrfToken;

import static org.junit.jupiter.api.Assertions.*;

class CookieAuthenticationCsrfResetTest {

    @Test
    void authenticationDeletesCookieAndNextBootstrapIssuesNewToken()
            throws Exception {
        var repository =
            CookieCsrfTokenRepository.withHttpOnlyFalse();
        repository.setCookieCustomizer(cookie -> cookie.path("/"));

        // Pre-authentication value already present in browser cookie.
        var initial = new MockHttpServletRequest("GET", "/csrf");
        CsrfToken before = repository.generateToken(initial);

        var login = new MockHttpServletRequest("POST", "/login");
        login.setCookies(
            new Cookie("XSRF-TOKEN", before.getToken()));
        var loginResponse = new MockHttpServletResponse();

        Authentication authentication =
            UsernamePasswordAuthenticationToken.authenticated(
                "learner",
                null,
                List.of(new SimpleGrantedAuthority("ROLE_USER")));

        new CsrfAuthenticationStrategy(repository)
            .onAuthentication(authentication, login, loginResponse);

        String deletion = loginResponse.getHeaders("Set-Cookie")
            .stream()
            .filter(value -> value.startsWith("XSRF-TOKEN="))
            .findFirst()
            .orElseThrow();
        assertTrue(deletion.contains("Max-Age=0"));
        assertTrue(deletion.contains("Path=/"));

        // Login request still carries old cookie: cookie jar doesn't mutate mid-request.
        assertEquals(before.getToken(),
            repository.loadToken(login).getToken());

        // Simulate the NEXT request after browser applied the deletion.
        var next = new MockHttpServletRequest("GET", "/csrf");
        var nextResponse = new MockHttpServletResponse();
        assertNull(repository.loadToken(next));

        DeferredCsrfToken pending =
            repository.loadDeferredToken(next, nextResponse);
        assertNull(nextResponse.getHeader("Set-Cookie"));

        CsrfToken after = pending.get();
        assertTrue(pending.isGenerated());
        assertNotEquals(before.getToken(), after.getToken());
        assertTrue(nextResponse.getHeaders("Set-Cookie")
            .stream()
            .anyMatch(value -> value.startsWith("XSRF-TOKEN=")));
    }
}
```

This test proves **clearing a cookie on the response does not delete cookies already present on the incoming request**. When analyzing login/logout, trace the chain **cookie-deleting response → browser updates cookie jar → bootstrap GET request → cookie-issuing response**.

A similar test for logout simply invokes:

```java
// Illustrative snippet inside a test with repository, request, response initialized:
new org.springframework.security.web.csrf.CsrfLogoutHandler(repository)
    .logout(request, response, authentication);
```

and verifies the response carries an expired `Set-Cookie`. When using custom cookie names like `APP-XSRF`, assert on **the new name** and exact cookie scope. `MockHttpServletRequest` does not fully simulate real browser cookie rules, so still test against HTTPS and real clients.

## 18. MockMvc: Testing a Real Login Cycle and Post-Authentication Tokens

Unit tests calling `CsrfAuthenticationStrategy` directly prove the **strategy's** behavior, yet do not guarantee real form login in `SecurityFilterChain` invokes it. To test that integration point, send a **real login request** via `MockMvc`—without using `@WithMockUser` for the login step because that annotation bypasses credential-based authentication.

The example below assumes:

- `SecurityConfiguration` and the `HttpSessionCsrfTokenRepository` bean from section 9 are present.
- `GET /csrf` returns `{headerName, parameterName, token}` per section 9's controller.
- A test controller `POST /api/profile` returns `204` when authorized.
- `formLogin()` accepts `username`/`password` via `POST /login` and uses default redirect on login success.

Sample POST controller:

```java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ProfileController {

    @PostMapping("/api/profile")
    ResponseEntity<Void> updateProfile() {
        return ResponseEntity.noContent().build();
    }
}
```

The test uses a **test-environment-only** account, never production password configuration:

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.provisioning.InMemoryUserDetailsManager;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.security.web.csrf.HttpSessionCsrfTokenRepository;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
@Import(LoginCsrfLifecycleTest.TestUsers.class)
class LoginCsrfLifecycleTest {

    @Autowired MockMvc mvc;
    @Autowired ObjectMapper json;
    @Autowired HttpSessionCsrfTokenRepository repository;

    @TestConfiguration
    static class TestUsers {
        @Bean
        UserDetailsService testUserDetailsService() {
            return new InMemoryUserDetailsManager(
                User.withUsername("learner")
                    .password("{noop}test-password-only")
                    .roles("USER")
                    .build());
        }
    }

    @Test
    void loginClearsOldTokenAndNextGetIssuesFreshOne()
            throws Exception {
        // Step A: bootstrap token T0 for anonymous session.
        MvcResult before = mvc.perform(get("/csrf"))
            .andExpect(status().isOk())
            .andReturn();

        JsonNode issued = json.readTree(
            before.getResponse().getContentAsString());
        String header = issued.path("headerName").asText();
        String maskedBefore = issued.path("token").asText();
        MockHttpSession anonymousSession = (MockHttpSession)
            before.getRequest().getSession(false);

        assertNotNull(anonymousSession);
        assertFalse(maskedBefore.isBlank());

        CsrfToken expectedBefore =
            repository.loadToken(before.getRequest());
        assertNotNull(expectedBefore);
        String rawBefore = expectedBefore.getToken();

        // Step B: POST login using pre-authentication token.
        MvcResult login = mvc.perform(post("/login")
                .session(anonymousSession)
                .header(header, maskedBefore)
                .param("username", "learner")
                .param("password", "test-password-only"))
            .andExpect(status().is3xxRedirection())
            .andReturn();

        assertNotEquals("/login?error",
            login.getResponse().getRedirectedUrl());

        // Step C: after login, BEFORE fetching new token, raw T0 is already cleared.
        assertNull(repository.loadToken(login.getRequest()));

        MockHttpSession signedInSession = (MockHttpSession)
            login.getRequest().getSession(false);
        assertNotNull(signedInSession);

        // Step D: post-login GET requests current token T1.
        MvcResult after = mvc.perform(
                get("/csrf").session(signedInSession))
            .andExpect(status().isOk())
            .andReturn();

        JsonNode newPayload = json.readTree(
            after.getResponse().getContentAsString());
        String maskedAfter = newPayload.path("token").asText();
        String rawAfter =
            repository.loadToken(after.getRequest()).getToken();

        assertNotEquals(rawBefore, rawAfter);
        assertFalse(maskedAfter.isBlank());

        // Step E: old token T0 is no longer valid.
        mvc.perform(post("/api/profile")
                .session(signedInSession)
                .header(header, maskedBefore))
            .andExpect(status().isForbidden());

        // Step F: new token T1 passes CsrfFilter.
        mvc.perform(post("/api/profile")
                .session(signedInSession)
                .header(header, maskedAfter))
            .andExpect(status().isNoContent());
    }
}
```

In this test, `"{noop}"` merely allows storing a non-hashed dummy password to **demonstrate the test setup**; never put such accounts or configs into production. If the project already defines another `UserDetailsService` or security beans, adjust the test config to avoid bean conflicts, and verify the matching login route/status.

**The strength of this test** is observing **raw token in repository before login → no raw token immediately after login → new raw token upon GET `/csrf` → POST with old token fails, new token succeeds**. The mere difference between two HTML masked tokens **is not enough** to prove the raw token was cleared; this test deliberately uses `repository.loadToken()` to prove it.

### Case of Login Using a Custom Authentication Flow

If your login route is `/api/auth/login` authenticating JSON manually, the test above cannot be applied verbatim. Verify:

1. The request is checked for CSRF under an appropriate matcher.
2. The authentication success path invokes a `SessionAuthenticationStrategy` containing `CsrfAuthenticationStrategy` or an equivalent invalidation mechanism.
3. After authentication succeeds, the repository no longer retains the old token.
4. After bootstrapping, a fresh token is actually issued to the right browser/session.

If a custom flow saves `SecurityContext` directly while skipping auth strategies, leaving the old CSRF token in the repository is an integration bug **in the custom flow**, not intended behavior simply because the framework is Spring Security.

## 19. Multi-Tab Scenarios, Concurrent Requests, and Session Expiration

Timing bugs frequently surface when a user opens multiple tabs or fires asynchronous requests. Distinguish:

| Scenario | What Can Happen | How to Handle |
| --- | --- | --- |
| Tab A logs in, Tab B keeps an old form | Tab B still sends a masked token of the pre-login raw token | Reload form / GET CSRF after session state changes |
| Tab A logs out, Tab B still submits POST | Old token was cleared; session may be invalidated | Block action and redirect appropriately; never auto-retry |
| SPA POSTs the instant login succeeds | Token in memory is still `T0` | Await `T1` bootstrap before sending unsafe requests |
| SPA fires concurrent requests during login | Some arrive before and some after token clearing | Gate auth-transition state to prevent races |
| Session times out before submit | Repository cannot read the old session's token | Detect expired session, obtain fresh form/token |
| Session fixation protection rotates ID | Session cookie changes; token may be cleared via strategy | Check raw token, not just session ID |
| Load balancer switches nodes | New node cannot locate expected session/token | Inspect shared sessions, routing, cookies |
| `XSRF-TOKEN` cookie deleted while frontend caches token string | JS header still carries `T0`, expected token is gone | Read new cookie after bootstrap; clear cached state |

### An Old Token That "Still Decodes" Remains Invalid

With `XorCsrfTokenRequestAttributeHandler`, an old masked token still decodes cleanly to raw `T0`. Yet if the repository now expects `T1`, `T0 != T1` fails. This is a **lifecycle** error, not an XOR encoding bug.

Conversely, when the raw token has not changed yet two renders show different masked strings, that is **not** a rotation failure. Tests should clearly distinguish three states: *raw token still stored*, *raw token cleared*, and *new raw token issued*.

### Never Use an Infinite Retry Loop on `403`

A sound client protocol is:

```text
Unsafe request returns 403 with app-specific CSRF error code
    -> Pause action
    -> Verify session state and inform user
    -> GET /csrf to obtain current token if appropriate
    -> Retry only per idempotency rules and required consent
```

Do not classify every HTTP `403` as CSRF: authorization can return the same status. Never automatically replay sensitive actions like money transfers, purchases, or deletions merely upon receiving a fresh token, especially if the client cannot verify what the server already processed before the network failure.

## 20. Diagnosing CSRF Errors Appearing Right After Login/Logout

| Symptom | Hypothesis to Check | How to Confirm |
| --- | --- | --- |
| `POST /login` returns `403` | **Pre-login** token missing, wrong name, or wrong raw/masked format | Inspect `CsrfFilter` on login POST, form/headers, and session cookie |
| Login succeeds, first `POST /api/profile` returns `403` | `CsrfAuthenticationStrategy` cleared `T0`, SPA still sent `T0` | Measure `loadToken()` after login and token bootstrap |
| Post-login response lacks new `XSRF-TOKEN` cookie | Login only cleared the token; no request triggered creation yet | Check clearing `Set-Cookie`, then GET `/csrf` |
| Opening GET after login still gives no token | GET page didn't access `_csrf.token` due to deferred loading | Use bootstrap endpoint explicitly calling `getToken()` |
| `POST /logout` returns `403` and user stays logged in | Logout request token missing/wrong; `LogoutFilter` never ran | Check login state and `CsrfFilter` exception |
| Logout succeeds yet old CSRF cookie stays in browser | Deletion cookie used wrong name/Path/Domain, or custom logout omitted `CsrfLogoutHandler` | Response `Set-Cookie` and cookie scope |
| Token `T0` remains in session after custom login | Auth success path didn't invoke CSRF strategy | Test `SessionAuthenticationStrategy` invocation |
| `JSESSIONID` changed after login yet token did not | Session fixation rotation and CSRF invalidation are separate mechanisms | Inspect expected raw token and strategy |
| Two masked tokens differ even before login | XOR masking on each exposure | Check raw token stored in repository |
| Right after GET `/csrf`, POST still returns `403` | Client lacks cookie/session, wrong header name, or raw/masked mismatch | Compare request headers/cookies and request handler |
| Fails on only one node | Session not shared or LB routing mismatch | Sticky sessions, shared session store, session cookies |
| HTTP `403` after POST with valid token | Likely authorization error, not CSRF | Identify filter/exception generating the response |

### Safe Verification Sequence

1. **Start at the login/logout request:** inspect method, URL, and selected `SecurityFilterChain`; confirm whether auth/logout actually completed or was blocked by CSRF beforehand.
2. **Observe raw token before the event:** in tests, call `repository.loadToken(request)` to see whether `T0` was saved; never print this value into production logs.
3. **Confirm the strategy ran:** use isolated unit tests for `CsrfAuthenticationStrategy`/`CsrfLogoutHandler`, then integration tests for form login/logout under `SecurityFilterChain`.
4. **Observe state right after the event:** for session repositories, was the expected token cleared? For cookie repositories, did the response carry an appropriately scoped expired `Set-Cookie`?
5. **Isolate the re-issuance step:** identify which request first actively accesses a token (`GET /csrf`, HTML form render); does the repository hold a new token afterward?
6. **Inspect the follow-up request:** does the frontend send the fresh token or a cached old one? Do cookies/sessions match the token-issuing request?
7. **Pinpoint the true cause of `403`:** CSRF, authorization, session expiration, CORS, the HTTP firewall, or the controller could all be involved.

### Measuring Without Altering Token Loading Timing

When testing laziness, an observation call itself can **create a token**:

```java
DeferredCsrfToken deferred =
    repository.loadDeferredToken(request, response);

// Do not call deferred.get()/isGenerated() before the point you want to measure.
// You can inspect loadToken() separately in repository unit tests
// to observe stored state before materialization.
```

If you call `deferred.get()` right after token deletion and see a new token, **you cannot conclude the login handler automatically generated it**. That `get()` call itself may have created the token. Mark **before** and **after** materialization cleanly when writing tests.

### Logging and System Observability

In development, you can temporarily enable:

```properties
logging.level.org.springframework.security.web.FilterChainProxy=DEBUG
logging.level.org.springframework.security.web.csrf=TRACE
```

Never log raw/masked tokens, `JSESSIONID`, login cookies, `Authorization` headers, or exception messages that could contain tokens. Useful telemetry fields are **route/method, chain, exception class, header/parameter presence flags, login/logout phase, and a non-sensitive correlation ID**.

Example normalized event:

```text
event=csrf_rejected
route=/api/profile
method=POST
phase=after_login
expected_token_present=true
client_token_present=true
reason=InvalidCsrfTokenException
correlation_id=<random-non-secret-id>
```

This illustrates a log schema, not real logs. Never put tokens or session IDs in correlation IDs, and never put raw query strings containing personal data into metric labels.

## 21. CSRF Lifecycle Within HTTP and Browser Defenses

Clearing CSRF tokens after authentication is **one defense layer** in Spring Security HTTP Protection, not the entire security strategy.

| Mechanism | Relationship to Clearing/Re-Issuing CSRF Tokens |
| --- | --- |
| **CSRF tokens and `CsrfFilter`** | Checks that unsafe requests carry a client token matching the active token |
| **`CsrfAuthenticationStrategy`** | Clears old token when successful auth path invokes the strategy |
| **`CsrfLogoutHandler`** | Clears old token in logout flows wiring the handler |
| **Session fixation protection** | Rotates session ID/session state per policy; does not mean the CSRF token changed |
| **CORS** | Governs cross-origin JS interactions and custom CSRF headers; preflight failures aren't necessarily CSRF |
| **CSP and XSS defenses** | Curbs same-origin scripts from reading/using tokens; clearing CSRF tokens doesn't stop XSS |
| **Security headers** | Protects browsers under complementary policies; does not replace token updates |
| **HTTPS/HSTS/`Secure` cookies** | Protects connections and cookies in proper deployments |
| **`SameSite`/`HttpOnly`** | Governs browser cookie sending and JS visibility of CSRF cookies; doesn't replace token checks |
| **HTTP firewall** | Rejects malformed requests; not the component rotating CSRF tokens after login |

### Does CORS Preflight Relate to the Token-Clearing Strategy?

A cross-origin SPA sending a custom CSRF header can trigger an `OPTIONS` preflight request. Under the default matcher, `OPTIONS` skips CSRF checking; if preflight fails, the browser never sends the actual `POST`. Do not blame `CsrfAuthenticationStrategy` or `CsrfLogoutHandler` then—they may never have executed. Inspect CORS allowed origins, headers, methods, and credentials separately.

### How Can XSS Bypass CSRF Protections?

When malicious script runs on **the same origin**, it can read tokens exposed on the page or issue requests like any legitimate script. Clearing and re-issuing CSRF tokens does not replace output encoding, CSP, and XSS defenses. XOR masking reduces BREACH risk when tokens appear in compressed HTML, **not** hiding tokens from malicious same-origin scripts.

### What If Using OAuth2/OIDC, HTTP Basic, or Custom Token Auth?

Never infer from an authentication method's name that `CsrfAuthenticationStrategy` ran. OAuth2 login, remember-me, HTTP Basic, bearer token auth, or custom filters manage sessions and security contexts differently. For any specific auth flow, verify whether it invokes a session-authentication strategy containing CSRF invalidation.

For APIs accepting only bearer tokens **explicitly placed in headers by clients**, the CSRF threat model differs from auto-sent cookie apps. Yet if a JWT or credential sits in a **browser-auto-sent cookie**, CSRF risk remains; never declare an app "stateless" to skip CSRF blindly.

### WebFlux Does Not Use Servlet Classes Directly

In Reactive apps, Spring Security uses `CsrfWebFilter`, `ServerCsrfTokenRepository`, `ServerCsrfTokenRequestHandler`, and auth/logout mechanisms built for `ServerWebExchange`. This lesson uses Servlet APIs like `HttpServletRequest`, `HttpSecurity`, `CsrfAuthenticationStrategy`, and `CsrfLogoutHandler`; never paste Servlet code into `ServerHttpSecurity`. The concepts of **clearing expected tokens and re-issuing when needed** carry over, yet you must verify the lifecycle within the Reactive stack itself.

## 22. Practice Exercises

**Exercise A — Measure the exact clearing moment after login.** Using `HttpSessionCsrfTokenRepository`, issue `T0`, run `CsrfAuthenticationStrategy.onAuthentication(...)`, verify `loadToken()` returns `null` **before** calling `DeferredCsrfToken.get()`. Then issue `T1` and prove `T1` differs from `T0`.

**Exercise B — Verify via MockMvc.** Perform `GET /csrf` → `POST /login` with a valid masked token → verify the raw token was cleared → new `GET /csrf` → `POST /api/profile` with the new token succeeds. Submit the old token in the post-login state and confirm it is blocked.

**Exercise C — Logout and post-logout requests.** Log in, obtain a token for the authenticated session, `POST /logout` with the valid token, and verify `CsrfLogoutHandler` clears the token. Attempt requests before and after an anonymous bootstrap GET; never equate logout status with CSRF status.

**Exercise D — Cookie repository.** Using the `XSRF-TOKEN` cookie, verify the clearing response has `Max-Age=0`, then simulate the browser sending a request **without the old cookie** to create a fresh token. Explain why you cannot reuse `request.getCookies()` from the login turn when testing deletion.

**Exercise E — Two-tab page.** Tab A logs in/out while Tab B holds an older form. Explain why Tab B can receive HTTP 403, and design UI behavior that refreshes the form/token without infinitely replaying sensitive mutations.

**Exercise F — Custom authentication.** Write a test comparing Spring Security-managed form login with a custom auth endpoint. Verify whether the custom auth path calls the CSRF token clearing mechanism; if not, fix the integration rather than weakening CSRF matchers.

**Exercise G — Session fixation.** Enable appropriate session fixation protection and inspect session IDs before/after login. Separate asserting **the session ID changed** from asserting **the raw CSRF token was cleared** and **a new token was issued on GET**.

## 23. Self-Check Questions

1. Why does a login form still need a CSRF token before authentication completes?
2. On which branch of authentication is `CsrfAuthenticationStrategy` typically called? Does it directly create a new token or primarily clear the old token?
3. How does `CsrfLogoutHandler` differ from handlers that clear `SecurityContext` or invalidate `HttpSession`?
4. After `saveToken(null, ...)`, why does `GET /home` not necessarily issue a new token?
5. How do `DeferredCsrfToken.get()` and `isGenerated()` affect tests measuring when tokens are created?
6. Why is `JSESSIONID` changing after login insufficient to prove the CSRF token rotated?
7. Can two different masked tokens both resolve to the same raw token? How does this relate to BREACH?
8. With `CookieCsrfTokenRepository`, why does `Set-Cookie: XSRF-TOKEN=...; Max-Age=0` on the response not immediately erase the cookie on the current request?
9. Why does an SPA need a fresh token bootstrap step after the server confirms login succeeded?
10. When using `fetch` with default redirect-based form login, why might `response.ok` fail to confirm whether login succeeded?
11. Which error type might the first post-login request using an old token receive when the repository has no expected token yet?
12. If the repository already created new token `T1` while the client sends `T0`, how does the failure differ from when the repository completely lacked an expected token?
13. In a cluster, why can a post-login request routed to a node lacking the session look like a rotation bug?
14. Why might a custom authentication filter bypass the CSRF invalidation behavior of standard form login?
15. Does a `POST /logout` rejected by `CsrfFilter` prove the user was logged out?
16. Which defense layers remain necessary alongside CSRF token invalidation to protect against XSS, cookie theft, and cross-origin abuse?

## 24. Pre-Handover Checklist

| Check | PASS Criteria |
| --- | --- |
| Pre-login CSRF | Form/SPA has a valid token before `POST /login` |
| Successful login | Auth flow actually invokes the CSRF token-clearing strategy when designed to do so |
| Clearing moment | Repository no longer holds the old raw token **before** eagerly materializing a new one |
| Re-issuance moment | GET form or `/csrf` accesses the token and issues raw/masked tokens per contract |
| Session fixation | Session ID/state and CSRF invalidation verified separately |
| Cookie repository | Response clears cookie with right name/Path/Domain; browser stops sending old cookie on follow-up requests |
| Logout | `POST /logout` is CSRF-checked; logout handler clears token and other logout steps run properly |
| API/SPA | JS state token refreshes after login/logout; no old raw/masked tokens carried across sessions |
| Negative tests | Old tokens rejected after invalidation |
| Positive tests | Fresh tokens pass `CsrfFilter` with matching session/cookie and permissions |
| Multi-tab/concurrency | UX recovers token/form cleanly without infinite mutation retries |
| Production observability | Logs status/error types without printing tokens, cookies, or session IDs |
| Security layers | Preserves CORS, CSP, HTTPS/HSTS, cookie policies, and authorization |
| Custom authentication | Verified custom auth paths perform CSRF invalidation if required |

**Remember:** **Upon successful authentication, `CsrfAuthenticationStrategy` can clear the old CSRF token; `CsrfLogoutHandler` clears tokens on logout. Clearing the old token and generating a new token are two separate moments.** With deferred loading, a new token usually appears only when a view, controller, or `CsrfFilter` actually needs one. Inspect sequentially **pre-authentication → right after clearing strategy → token-issuing request → next unsafe request**, comparing expected raw tokens in the repository rather than looking solely at two masked token strings or session IDs.
