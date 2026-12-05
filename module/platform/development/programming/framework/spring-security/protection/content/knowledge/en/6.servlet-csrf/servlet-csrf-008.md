# `DeferredCsrfToken` and When Tokens Are Loaded or Generated

In Spring Security Servlet, **`DeferredCsrfToken`** is the mechanism that allows **deferring the loading or generation of a CSRF token until a request actually needs the token**. An HTTP request passing through `CsrfFilter` does not necessarily touch `HttpSession`, create a new session, or emit an `XSRF-TOKEN` cookie immediately. This difference in *timing* impacts both performance and explains many real-world bugs: a `GET` returns `200` yet the frontend never receives a token; a first `POST` returns `403` while simultaneously creating a session; or an SPA fails after login/logout because the old token was cleared and a new one was never requested.

This lesson belongs to the **CSRF on Servlet** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module. The module examines HTTP and browser defense layers—CSRF, CORS, security headers, CSP, HSTS, the HTTP firewall, and session protection—and covers configuring and testing both Servlet and Reactive stacks. The scope of this lesson is the **Servlet API** (`HttpServletRequest`, `HttpServletResponse`, `CsrfFilter`); WebFlux uses its own Reactive mechanisms and data types.

**Learning goals:** Distinguish *preparing the ability to fetch a token* from *actually reading, generating, and saving a token*; understand `get()` and `isGenerated()`; identify when `HttpSessionCsrfTokenRepository` creates a session or `CookieCsrfTokenRepository` emits `Set-Cookie`; configure proactive token issuance for MVC/SPAs; write tests proving lazy behavior; and diagnose HTTP 403 errors.

## 1. The Problem: Does Every Request Need a CSRF Token Immediately?

Suppose a single application serves:

- `GET /health`: health-check endpoint, returning status only.
- `GET /catalog`: public page containing no form or JavaScript needing a token.
- `GET /checkout`: HTML page with a `POST` form for placing an order.
- `POST /checkout`: state-changing request requiring CSRF verification.

If Spring Security **loaded a token and created a new session eagerly on every GET**, including health checks or public pages, the system could churn out unnecessary sessions/cookies. That increases session store traffic, state retention, and operational cost.

`DeferredCsrfToken` separates two actions:

1. **Preparation:** `CsrfFilter` asks the repository for *the ability to obtain a token when needed*.
2. **Execution:** when a view, controller, custom handler, or `CsrfFilter` itself needs the actual value, the deferred object reads the stored token; if missing, it generates and saves one.

```text
GET /health
  CsrfFilter: "Here is the ability to get a CSRF token if anyone needs it."
  Endpoint: never uses _csrf
  Result: no need to read the session or issue a token.

GET /checkout
  CsrfFilter: prepares ability to get the token.
  View: reads _csrf.token to render the form.
  Result: repository fetches the token; generates and saves if missing.

POST /checkout
  CsrfFilter: unsafe request must be verified.
  Result: forced to retrieve the expected token for comparison.
```

**Deferred does not mean CSRF is turned off.** Unsafe requests still go through the exact same verification rules as before. This mechanism changes *when* the token is loaded, not *which requests* require a token.

## 2. API: `DeferredCsrfToken` and `CsrfTokenRepository`

In Spring Security Servlet, the `DeferredCsrfToken` interface lives in package:

```java
org.springframework.security.web.csrf.DeferredCsrfToken
```

In its contract, two methods are noteworthy:

```java
public interface DeferredCsrfToken {
    CsrfToken get();
    boolean isGenerated();
}
```

| Method | Meaning |
| --- | --- |
| `get()` | Returns the expected `CsrfToken`, triggering repository loading if not yet loaded; may generate and save a new token if absent |
| `isGenerated()` | Indicates whether resolving that deferred token required generating a new token; querying this can also force the deferred token to be resolved |

The `CsrfToken` returned by `get()` holds **the raw token** and metadata such as `getToken()`, `getHeaderName()`, and `getParameterName()`. This is the object supplied by the repository; **it is not automatically the masked representation** that a request handler places into HTML forms.

The repository exposes the method:

```java
DeferredCsrfToken loadDeferredToken(
    HttpServletRequest request,
    HttpServletResponse response);
```

`CsrfTokenRepository` also retains its three core methods:

```java
CsrfToken generateToken(HttpServletRequest request);

void saveToken(
    CsrfToken token,
    HttpServletRequest request,
    HttpServletResponse response);

CsrfToken loadToken(HttpServletRequest request);
```

With typical default repository behavior, **resolving** a deferred token can be pictured as:

```java
// PSEUDOCODE explaining the principle, not Spring Security source code.
CsrfToken token = repository.loadToken(request);
boolean generated = false;

if (token == null) {
    token = repository.generateToken(request);
    repository.saveToken(token, request, response);
    generated = true;
}

// get() returns token; isGenerated() indicates the creation branch.
```

**Do not copy this pseudocode into every controller.** `CsrfFilter` and the repository already coordinate token loading. For custom repositories, review the `loadDeferredToken(...)` contract to preserve laziness and state consistency.

### What Is `isGenerated()` Used For?

One reason is distinguishing **a request that had no saved expected token** from **a request where a token existed yet the client sent the wrong one**. Inside `CsrfFilter`'s processing path, knowing a new token had to be generated helps differentiate missing-token errors (`MissingCsrfTokenException`) from invalid-token errors (`InvalidCsrfTokenException`).

Do not interpret `isGenerated() == true` as "the client received a new token" or "the request was accepted." It only reflects token creation state during resolution of the current deferred object; if `CsrfFilter` rejects a `POST`, the response can still carry newly created session/cookie data generated during the verification step.

### Per Request or Across the Whole Application?

A deferred object is normally scoped to **a single request execution**; once resolved, the load/generation result is cached so components within that request do not keep creating tokens repeatedly. This **does not turn the token into a global variable** and does not mean every request shares the same deferred object.

Two requests in the same session receive two different `DeferredCsrfToken` instances, yet if the repository already saved an expected token, both can retrieve **the exact same raw token value**. When the token is cleared or the session expires, a subsequent request can generate a fresh raw token.

## 3. Position of the Deferred Token in `CsrfFilter`

In Servlet, requests pass from `DelegatingFilterProxy` to `FilterChainProxy`, then enter the selected `SecurityFilterChain`. `CsrfFilter` prepares the deferred token and hands a supplier to the request handler:

```mermaid
flowchart TD
    A["HTTP request enters CsrfFilter"] --> B["CsrfTokenRepository.loadDeferredToken"]
    B --> C["DeferredCsrfToken created; actual token load not forced yet"]
    C --> D["CsrfTokenRequestHandler.handle(request, response, supplier)"]
    D --> E{"Does request require CSRF per matcher?"}
    E -- "No: GET/HEAD/OPTIONS/TRACE by default" --> F["Continue filter chain"]
    E -- "Yes: POST/PUT/PATCH/DELETE..." --> G["deferred.get(): load expected token"]
    G --> H["Handler.resolveCsrfTokenValue: read client token"]
    H --> I{"Tokens match?"}
    I -- "Yes" --> F
    I -- "No" --> J["AccessDeniedHandler: typically 403"]
    F --> K["View/controller can continue using _csrf if needed"]
    K --> L{"Does view/controller access token?"}
    L -- "Yes" --> M["Supplier resolves deferred token if not yet loaded"]
    L -- "No" --> N["No token access triggered solely for CSRF"]
```

The diagram shows the order of responsibilities, not every security filter. `CsrfTokenRequestHandler` exposes tokens to views and interprets client-sent tokens; `CsrfTokenRepository` stores the expected token; `CsrfFilter` compares them and decides whether to block the request.

With the default matcher, `GET`, `HEAD`, `OPTIONS`, and `TRACE` skip CSRF checks, whereas `POST`, `PUT`, `PATCH`, `DELETE`, and other methods usually require a token. This classification is by HTTP method: **never design `GET` to update or delete data**.

### Why Is `permitAll()` Unrelated to Lazy Tokens?

`permitAll()` is an **authorization** layer rule; it does not determine whether `CsrfFilter` requires a token. A `POST /login` with `permitAll()` can still be rejected for lacking a token. Deferred loading does not change that order; when a request is unsafe, the filter still resolves the token and checks it.

### When Does the `_csrf` Request Attribute Appear?

`CsrfTokenRequestHandler` typically exposes the `_csrf` attribute to controllers/views. In handlers supporting laziness, **the mere existence of the request attribute does not mean the repository has created a token**: calling `getToken()` on the exposed object is what triggers the supplier. If a request enters a chain with CSRF disabled, you cannot assume `_csrf` will exist.

## 4. Comparing Four Requests with Different Behavior

| Scenario | Needs Expected Token Immediately? | Can Create Session/Cookie Due to CSRF? |
| --- | --- | --- |
| `GET /assets/site.css`, not using `_csrf` | Usually no | Not required |
| `GET /form`, template renders `_csrf.token` | Yes, when the view reads the token | Yes, if no token exists yet |
| `GET /csrf`, controller returns token to SPA | Yes, when the controller calls `getToken()` | Yes, if no token exists yet |
| `POST /transfer`, unsafe request | Yes, for `CsrfFilter` to compare | Possible, even if the POST ultimately returns `403` |

**The last point is crucial:** a `POST` with no expected token yet can cause the repository to generate and save a token *during verification*, while the client still lacks a valid token proving the action was intentional. Thus an error response may carry `Set-Cookie`; never infer that `Set-Cookie` proves the request succeeded.

```mermaid
sequenceDiagram
    participant B as Browser
    participant F as CsrfFilter
    participant R as CsrfTokenRepository
    participant V as View/controller
    B->>F: GET /public
    F->>R: loadDeferredToken(...)
    R-->>F: DeferredCsrfToken
    F->>V: Continue GET
    V-->>B: 200; does not use _csrf
    Note over R,V: No need to create/save token for CSRF yet
    B->>F: GET /form
    F->>R: loadDeferredToken(...)
    F->>V: Continue GET
    V->>R: View uses _csrf.token
    R->>R: loadToken; if missing, generateToken + saveToken
    R-->>V: Exposed token value
    V-->>B: HTML form containing token
    B->>F: POST /submit + token + session cookie
    F->>R: deferred.get() to verify
    R-->>F: Expected token
    F->>F: Compare client-submitted token
    F-->>B: Allow through or 403
```

In real deployments, whether a session exists also depends on authentication, Spring MVC, other session features, cookie policies, or business logic. The table above describes **only the cost introduced by CSRF**, not claiming that `GET /public` can never create a session for any other reason.

## 5. `HttpSessionCsrfTokenRepository`: When a Session Is Created

`HttpSessionCsrfTokenRepository` stores **the expected raw token** in an `HttpSession` attribute. When loading, the repository checks for an existing session; when saving a new token, it may require creating a session if none exists.

```text
GET /health (does not use token):
  CsrfFilter -> loadDeferredToken()
  Controller never accesses _csrf
  => Can avoid calling loadToken/saveToken.

GET /checkout (view needs token):
  View -> _csrf.token
  DeferredCsrfToken.get()
  -> loadToken(): no token
  -> generateToken(): token T
  -> saveToken(T): token saved to HttpSession
  => Session may be created right here.

Subsequent GET /checkout in same session:
  DeferredCsrfToken.get()
  -> loadToken(): retrieves T again
  => No need to generate a new token.
```

**Do not confuse `generateToken()` with `saveToken()`.** `generateToken()` alone merely creates a token object; saving is the step that requires session state. `loadToken()` normally inspects an existing session and can return `null` without creating a new session.

### Why Can a Public `GET` Still Carry `JSESSIONID`?

Even with lazy CSRF loading, another part of the application might create a session: tracking visit state, flash attributes, shopping carts, Spring Security saving an authentication context, or controller logic. Never look solely at a `JSESSIONID` cookie on a response and conclude **CSRF** created the session.

To pinpoint the cause, measure in a repository-only test first, then compare against a full security-chain integration test. The two measurements target different layers.

### When a Token Already Exists, Does Lazy Loading Generate Another One?

Not merely because of deferred loading. If the session still holds an expected token, `DeferredCsrfToken.get()` retrieves that token. Another request gets a **new deferred object**, yet the repository can return the same raw token. A new token is generated only when the store lacks one—for example, session expiration or token deletion.

Two tabs sharing a session can receive two different `_csrf.token` strings when using an XOR request handler, while the raw token in the session remains identical. Do not mistake **mask rotation** for **the repository generating a new token**.

## 6. `CookieCsrfTokenRepository`: When the Server Emits `Set-Cookie`

`CookieCsrfTokenRepository` keeps the expected token in the `XSRF-TOKEN` cookie (default name). It does not need to create an `HttpSession` to store CSRF tokens. When the deferred token is resolved:

1. The repository tries reading the `XSRF-TOKEN` cookie from the request.
2. If the cookie contains a valid token per the repository's storage format, it can reuse that token.
3. If no token is present, the repository generates one and `saveToken(...)` emits `Set-Cookie` on the response.
4. The browser receives the response and saves the cookie according to `Path`, `Domain`, `Secure`, `SameSite`, `HttpOnly`, and browser policies.
5. On subsequent requests, the browser sends the cookie per scope rules; JavaScript or HTML must **explicitly supply the token in a header/form** for unsafe requests.

Example:

```http
GET /public HTTP/1.1
Host: app.example

HTTP/1.1 200 OK
Content-Type: text/html

<p>No component needs _csrf.token</p>
```

There is not necessarily a `Set-Cookie: XSRF-TOKEN` header merely because the request passed through `CsrfFilter`.

```http
GET /csrf HTTP/1.1
Host: app.example

HTTP/1.1 204 No Content
Set-Cookie: XSRF-TOKEN=<raw-token>; Path=/; ...
```

The second response illustrates **the first time a token is requested and must be saved**. Once the browser already sends the active CSRF cookie, the repository can read the token back without needing to emit a fresh `Set-Cookie`.

### A Cookie in the Response Does Not Appear Retroactively on the Current Request

When `saveToken(...)` emits `Set-Cookie`, the new cookie belongs to the **response**; it does not inject itself into `request.getCookies()` for the currently executing request. The browser only stores and sends it back on future requests. Therefore:

- Repository tests must simulate **two requests** to verify reading a token back from a cookie.
- A `POST` lacking a CSRF cookie can be rejected even while the error response emits a new cookie.
- After login/logout, when the token cookie is cleared via an expired `Set-Cookie`, the client must receive that response and obtain a new token via an appropriate request.

### CSRF Token Cookie and Session Cookie Are Two Different Things

`XSRF-TOKEN` carries the expected CSRF token in the cookie repository model. `JSESSIONID` (or another auth cookie) typically handles identity/session. Do not assume the CSRF cookie authenticates the user on its own, or that `CookieCsrfTokenRepository` automatically makes the entire system stateless.

An SPA reading `XSRF-TOKEN` to attach `X-XSRF-TOKEN` may require `CookieCsrfTokenRepository.withHttpOnlyFalse()`. This setting should make only the CSRF cookie readable by JavaScript when truly needed; **never disable `HttpOnly` on authentication cookies** alongside it.

## 7. Request Handler and Deferred Token: Must `handle()` Call `get()`?

`CsrfFilter` prepares `DeferredCsrfToken` and passes token loading capability to `CsrfTokenRequestHandler` via `Supplier<CsrfToken>`.

```java
void handle(
    HttpServletRequest request,
    HttpServletResponse response,
    Supplier<CsrfToken> csrfToken);
```

Handlers supporting deferred loading typically expose `CsrfToken` on request attribute `_csrf` without forcing the repository to load the raw token yet. When a view/controller calls `getToken()`, the supplier resolves. However, a custom handler can **explicitly call**:

```java
csrfToken.get();
```

right inside `handle(...)`. Then the token is loaded/created **before** downstream parts of the request ask for it.

| Implementation Approach | Benefit | Trade-off |
| --- | --- | --- |
| Keep supplier lazy | Avoids unnecessary token store access on static pages, health checks, public GETs | SPA cannot assume every GET issues a token |
| Call `csrfToken.get()` in handler | Can proactively create/emit CSRF cookie, convenient for some SPAs | Can trigger session reads or token creation on many unnecessary GETs |
| Dedicated `GET /csrf` endpoint reading token | Clear distinction between bootstrap and token refresh moments | Frontend must call endpoint before unsafe requests |

**Prefer the option matching actual traffic paths:** if the SPA can call an explicit bootstrap endpoint, there is no need to force every public GET to create a CSRF token just for a few subsequent state-changing requests.

### XOR Handler: When Is the Masked Token Created?

`XorCsrfTokenRequestAttributeHandler` exposes a **randomly masked token representation** to views. The repository still manages the raw token; when the view accesses `_csrf.token`, the handler needs the raw token to compute the masked representation.

```text
Repository holds raw token T
GET /form #1 -> View receives masked(T, R1)
GET /form #2 -> View receives masked(T, R2)

masked(T, R1) != masked(T, R2)   (typically)
raw token in repository is still T
```

This helps mitigate BREACH risks when tokens appear in compressed HTTP responses. Still, **masking and deferred loading are two separate mechanisms**: masking changes how the token is presented; deferred loading changes when the token is retrieved.

Specifically for SPAs: the `XSRF-TOKEN` cookie usually holds the **raw token**, whereas the XOR handler expects a **masked token** when reading headers. If an SPA sends the raw token from the cookie while the server uses only the XOR resolver, requests may return `403` even though cookie and header share the exact same string. Use a request handler aligned with how the client fetches and submits tokens—never fix it by turning off CSRF.

## 8. Servlet Configuration with Default Deferred Loading

In a Spring Security Servlet 6.x application using form login, you can explicitly configure the repository and handler, yet **no separate flag is needed to enable `DeferredCsrfToken`** in the modern default model.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.csrf.HttpSessionCsrfTokenRepository;
import org.springframework.security.web.csrf.XorCsrfTokenRequestAttributeHandler;

@Configuration
class SecurityConfig {

    @Bean
    SecurityFilterChain webSecurity(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login", "/csrf", "/css/**").permitAll()
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .csrf(csrf -> csrf
                .csrfTokenRepository(
                    new HttpSessionCsrfTokenRepository())
                .csrfTokenRequestHandler(
                    new XorCsrfTokenRequestAttributeHandler()));

        return http.build();
    }
}
```

Analysis:

1. `HttpSessionCsrfTokenRepository` manages the raw token in the session.
2. `XorCsrfTokenRequestAttributeHandler` exposes masked tokens to forms/templates.
3. `CsrfFilter` receives the deferred token and checks unsafe requests per the matcher.
4. `GET /csrf` only actually issues a token if the controller **accesses** the exposed token; `permitAll()` does not create a token itself.
5. `permitAll()` does not exempt `POST /login` from CSRF, as authorization is a separate step.

In many Spring Security 6.x setups, the session repository and XOR handler are already defaults. The configuration above clarifies each component's role; adapt to the APIs of your actual project version.

### Rendering MVC Forms So Tokens Load at the Right Time

Thymeleaf example:

```html
<form action="/account/update" method="post">
  <label for="displayName">Display name</label>
  <input id="displayName" name="displayName" required>
  <input type="hidden"
         th:name="${_csrf.parameterName}"
         th:value="${_csrf.token}">
  <button type="submit">Save</button>
</form>
```

When the view reads `${_csrf.token}`, the token is requested and may be created/saved if missing. With the XOR handler, the value placed into the hidden field is a **masked token**; when the form submits, the handler resolves it back to the raw token for `CsrfFilter` comparison.

Some Thymeleaf/Spring MVC integrations automatically add the hidden field when using `th:action`; inspect the actual rendered HTML to avoid duplicate insertion. Never put tokens in URLs; URLs can leak via browser history, logs, or analytics systems.

## 9. Session-Based SPAs: Explicitly Calling the Token Endpoint

For SPAs, "`GET` succeeded so a token must exist" is an easy assumption to get wrong when deferred loading is active. A clearer design is providing `GET /csrf` for the frontend to call **before sending unsafe requests** and after every authentication state change.

The Spring MVC snippet below returns **the token exposed by the request handler**, never reading raw tokens directly from the session:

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
    ResponseEntity<CsrfPayload> getCsrf(
            @RequestAttribute("_csrf") CsrfToken csrfToken) {

        // Access token right in endpoint so deferred token is resolved.
        CsrfPayload payload = new CsrfPayload(
            csrfToken.getHeaderName(),
            csrfToken.getParameterName(),
            csrfToken.getToken());

        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(payload);
    }

    record CsrfPayload(String header, String parameter, String token) {}
}
```

With **`XorCsrfTokenRequestAttributeHandler`**, `payload.token` may be a **masked token** and must be sent back verbatim for the handler to decode. The session repository still holds the expected raw token.

Same-origin frontend:

```javascript
async function loadCsrfForCurrentSession() {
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

async function saveProfile(displayName) {
  const csrf = await loadCsrfForCurrentSession();

  const response = await fetch("/api/profile", {
    method: "POST",
    credentials: "same-origin",
    headers: {
      "Content-Type": "application/json",
      [csrf.header]: csrf.token
    },
    body: JSON.stringify({ displayName })
  });

  if (!response.ok) {
    throw new Error(`Request failed: HTTP ${response.status}`);
  }
  return response;
}
```

This example assumes a backend `POST /api/profile` accepting JSON, an authorized user, and properly preserved session cookies. **Not every `403` after sending a token comes from CSRF**: if the token is valid yet the user lacks permissions, the authorization filter can still reject it.

When frontend and backend sit on different origins, configure CORS, credentials, and cookie policies appropriately. The token-issuing endpoint must not be exposed to untrusted origins via credentialed CORS and must avoid shared caching of user-session responses. `Cache-Control: no-store` is a supporting layer, not a substitute for origin controls.

### Why Not Call `generateToken()` in Every GET Controller?

If each controller manually creates a new token, forms already open in other tabs can become inconsistent. Most applications should use the `CsrfToken` placed on the request by Spring Security; loading/generating/saving is coordinated by `DeferredCsrfToken` and the repository.

If you truly need to rotate tokens for special lifecycle reasons, design explicit logic and test concurrent requests, multiple tabs, logout/login, and clients still holding stale tokens.

## 10. Cookie-Based SPAs: Deliberate Bootstrap While Keeping Other GETs Lazy

With `CookieCsrfTokenRepository`, many SPAs need a JavaScript-readable `XSRF-TOKEN` cookie and then send the **raw token** via `X-XSRF-TOKEN`. Instead of forcing every request through the handler to call `get()` immediately, you can:

1. Use a hybrid handler: expose masked tokens for forms, read raw tokens for SPA headers, and **do not force token loading inside `handle()`**.
2. Use a dedicated `GET /csrf` endpoint accessing `_csrf.token` to resolve the deferred token and emit the cookie if absent.
3. Call this endpoint only when the frontend needs a token—for example, before unsafe operations or after login/logout.

Illustrative Servlet handler:

```java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.util.function.Supplier;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.security.web.csrf.CsrfTokenRequestAttributeHandler;
import org.springframework.security.web.csrf.CsrfTokenRequestHandler;
import org.springframework.security.web.csrf.XorCsrfTokenRequestAttributeHandler;
import org.springframework.util.StringUtils;

final class LazySpaCsrfTokenRequestHandler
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
        // Expose masked token for forms; do not call csrfToken.get() here.
        xor.handle(request, response, csrfToken);
    }

    @Override
    public String resolveCsrfTokenValue(
            HttpServletRequest request,
            CsrfToken csrfToken) {
        String rawHeader = request.getHeader(csrfToken.getHeaderName());
        CsrfTokenRequestHandler resolver = StringUtils.hasText(rawHeader)
            ? plain
            : xor;
        return resolver.resolveCsrfTokenValue(request, csrfToken);
    }
}
```

Configuration with Spring Security Servlet 6.1+:

```java
import org.springframework.security.web.csrf.CookieCsrfTokenRepository;

CookieCsrfTokenRepository repository =
    CookieCsrfTokenRepository.withHttpOnlyFalse();

repository.setCookieCustomizer(cookie -> cookie
    .path("/")
    .sameSite("Lax")
    .secure(true));

http.csrf(csrf -> csrf
    .csrfTokenRepository(repository)
    .csrfTokenRequestHandler(new LazySpaCsrfTokenRequestHandler()));
```

This snippet belongs **inside the `SecurityFilterChain` builder method with `HttpSecurity http`**, and assumes HTTPS (due to `.secure(true)`). `setCookieCustomizer(...)` belongs to Spring Security 6.1+ APIs; verify APIs for other versions.

Bootstrap endpoint:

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

        token.getToken(); // Resolve deferred token at this endpoint.
        return ResponseEntity.noContent()
            .cacheControl(CacheControl.noStore())
            .build();
    }
}
```

With this setup, `GET /health` does not necessarily create a CSRF cookie. `GET /csrf` needs the token so it resolves it; if no token cookie exists yet, the repository can emit `Set-Cookie: XSRF-TOKEN=...`. Once a valid cookie exists, a new cookie need not be emitted.

After the bootstrap response, JavaScript can read `XSRF-TOKEN` if configured with `HttpOnly=false` within a matching origin/path scope, then send it in `X-XSRF-TOKEN` on unsafe requests. The handler above uses the plain resolver for raw headers and XOR for masked forms.

**Distinguish the two token-issuance approaches:** the JSON endpoint in section 9 returns the representation produced by the request handler (**potentially masked**); the cookie endpoint in this section serves clients reading the **raw token from the cookie**. Never send a masked token in a header to a handler configured to treat every CSRF header as raw unless you adjust the token resolution contract.

### What Happens If You Force Token Loading in Every Handler?

Many SPA examples eagerly call:

```java
@Override
public void handle(
        HttpServletRequest request,
        HttpServletResponse response,
        Supplier<CsrfToken> csrfToken) {
    xor.handle(request, response, csrfToken);
    csrfToken.get();
}
```

This **deliberately forfeits lazy-loading benefits at the handler step** for requests passing through that handler, though it does not always generate a brand-new token: if the repository finds an active token, it loads that token. This approach is simple when an SPA always expects a CSRF cookie, yet may be undesirable for high-traffic public/read-only routes. No single choice fits every application; measure and design around frontend behavior.

## 11. After Login, Logout, or Session Expiration

`DeferredCsrfToken` defers loading/generating tokens, yet **does not keep old tokens valid** across authentication context changes. In standard Spring Security setups:

- `CsrfAuthenticationStrategy` can clear the token after a successful authentication step.
- `CsrfLogoutHandler` can clear the token during logout.
- Session expiration or invalidation leaves a session-backed repository unable to find the old token.
- With a cookie repository, clearing a token typically emits an expired `Set-Cookie` on the response.

Example scenario:

```text
1. SPA fetches token T1 via GET /csrf.
2. SPA sends POST /login with T1; login succeeds.
3. Spring Security clears old token per authentication strategy.
4. Frontend still keeps T1 in memory.
5. SPA sends POST /account/update with T1 -> can receive 403.
6. SPA calls GET /csrf after login -> current token T2.
7. SPA uses T2 and matching cookie/session for the next request.
```

**Do not treat calling `GET /` as an automatic token-refresh step.** If the page does not access the token, deferred loading may neither create nor expose a new token. A dedicated `GET /csrf` endpoint explicitly calling `getToken()` provides a clearer protocol.

A `403` response should never be retried indefinitely. For side-effecting actions (placing orders, transferring funds), handle session expiration cleanly and avoid re-sending the same command repeatedly without knowing server processing state.

### Two Tabs and a New Token

Two tabs sharing a session can hold different masked tokens that resolve to the same still-valid raw token. If login/logout in one tab clears the raw token, the other tab may retain a **masked token derived from the old raw token**. Here, masking is not the culprit; fetch the current token and re-render or issue the new request accordingly.

### Server Clusters and Session Stores

If `HttpSessionCsrfTokenRepository` cannot locate a saved session because load balancing routed to a node lacking that session, `DeferredCsrfToken.get()` may treat the token as missing and create a new one. A request submitting the prior session's token will be rejected. This is a **session infrastructure** failure, not misuse of `get()`. Check session replication, sticky sessions, or a shared session store.

## 12. Unit Tests: Proving `DeferredCsrfToken` Loads Lazily with Sessions

To separate deferred CSRF effects from other components cleanly, first test **the repository directly** with JUnit 5, `spring-test`, and `spring-security-web`, without booting Spring MVC.

### Test 1: No Session Before `get()`; New Token Stored After `get()`

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.security.web.csrf.DeferredCsrfToken;
import org.springframework.security.web.csrf.HttpSessionCsrfTokenRepository;

import static org.junit.jupiter.api.Assertions.*;

class DeferredSessionCsrfTest {

    @Test
    void doesNotCreateSessionUntilTokenIsRequested() {
        var repository = new HttpSessionCsrfTokenRepository();
        var request = new MockHttpServletRequest("GET", "/form");
        var response = new MockHttpServletResponse();

        DeferredCsrfToken deferred =
            repository.loadDeferredToken(request, response);

        // Merely obtaining the deferred handle does not load the token.
        assertNull(request.getSession(false));

        CsrfToken actual = deferred.get();
        assertNotNull(actual);
        assertFalse(actual.getToken().isEmpty());
        assertTrue(deferred.isGenerated());

        // Saving the session token for the first time created a session.
        assertNotNull(request.getSession(false));
        assertEquals(
            actual.getToken(),
            repository.loadToken(request).getToken());

        // Calling again on the same deferred handle does not generate a different token.
        assertEquals(actual.getToken(), deferred.get().getToken());
    }
}
```

What this test proves is that **no session is created by CSRF before the token is requested**, not that a real web app never has a session on `GET`. When integrating authentication, controllers, frameworks, or session stores, another component may still create a session for its own reasons.

### Test 2: Another Request in the Same Session Reuses the Existing Token

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.security.web.csrf.DeferredCsrfToken;
import org.springframework.security.web.csrf.HttpSessionCsrfTokenRepository;

import static org.junit.jupiter.api.Assertions.*;

class DeferredSessionReuseTest {

    @Test
    void loadsExistingTokenWithoutGeneratingAnotherOne() {
        var repository = new HttpSessionCsrfTokenRepository();
        var first = new MockHttpServletRequest("GET", "/form");
        var response = new MockHttpServletResponse();

        CsrfToken created =
            repository.loadDeferredToken(first, response).get();

        MockHttpSession session = (MockHttpSession)
            first.getSession(false);
        assertNotNull(session);

        var second = new MockHttpServletRequest("GET", "/form");
        second.setSession(session);

        DeferredCsrfToken deferred =
            repository.loadDeferredToken(
                second, new MockHttpServletResponse());

        assertEquals(created.getToken(), deferred.get().getToken());
        assertFalse(deferred.isGenerated());
    }
}
```

Here **the second request's deferred object is a new instance**, yet it reads the expected token already stored in the same session. `isGenerated()` distinguishes a newly generated token from a reused one. If the session changes or the token was deleted, the outcome differs.

### Test 3: Calling `isGenerated()` Is Also an Information Request

Do not assume `isGenerated()` is always a zero-cost flag read. To know whether a token was newly generated, the deferred implementation needs the result of loading the token. Therefore, tests measuring lazy loading should **check session/cookie state before calling `get()` or `isGenerated()`**. Once either is called, you are no longer in the "token never requested" state.

```java
var repository = new HttpSessionCsrfTokenRepository();
var request = new MockHttpServletRequest();
var response = new MockHttpServletResponse();

DeferredCsrfToken deferred =
    repository.loadDeferredToken(request, response);

assertNull(request.getSession(false));  // Check before resolving.
assertTrue(deferred.isGenerated());      // Can trigger load/create.
assertNotNull(request.getSession(false));
```

This third snippet is **an illustrative fragment inside a test** that already has the appropriate imports/JUnit assertions. Never verify laziness by calling `isGenerated()` first and then asserting no session exists—that check itself can force token loading.

## 13. Unit Test: Cookie Token Is Not Emitted Before `get()`

With the cookie repository, observe `Set-Cookie` on `MockHttpServletResponse`:

```java
import jakarta.servlet.http.Cookie;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.web.csrf.CookieCsrfTokenRepository;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.security.web.csrf.DeferredCsrfToken;

import static org.junit.jupiter.api.Assertions.*;

class DeferredCookieCsrfTest {

    @Test
    void sendsCookieOnlyAfterTokenIsRequested() {
        var repository =
            CookieCsrfTokenRepository.withHttpOnlyFalse();
        var request = new MockHttpServletRequest("GET", "/csrf");
        var response = new MockHttpServletResponse();

        DeferredCsrfToken deferred =
            repository.loadDeferredToken(request, response);

        assertNull(response.getHeader("Set-Cookie"));

        CsrfToken token = deferred.get();
        assertNotNull(token);
        assertTrue(deferred.isGenerated());

        String setCookie = response.getHeader("Set-Cookie");
        assertNotNull(setCookie);
        assertTrue(setCookie.startsWith("XSRF-TOKEN="));

        // Browser will send the cookie on the next request, not this one.
        var nextRequest = new MockHttpServletRequest("POST", "/api/save");
        nextRequest.setCookies(
            new Cookie("XSRF-TOKEN", token.getToken()));

        DeferredCsrfToken reused =
            repository.loadDeferredToken(
                nextRequest, new MockHttpServletResponse());

        assertEquals(token.getToken(), reused.get().getToken());
        assertFalse(reused.isGenerated());
    }
}
```

This test separates two critical states:

- **Before `deferred.get()`**: the repository returned a deferred handle, yet the response has no `Set-Cookie` because no need for a token has arisen.
- **After `deferred.get()`**: if the request lacked a token cookie, the repository generates one and emits `Set-Cookie`; a subsequent request carrying that cookie reads the token back.

Real browsers also enforce `Secure`, `SameSite`, `Domain`, `Path`, `HttpOnly`, credentials, and sometimes block cookies in third-party contexts. `MockHttpServletRequest` does not reproduce all those rules; test with real browsers/HTTP clients when deploying.

### Is `saveToken(null, ...)` on Logout Like `get()`?

No. `saveToken(null, request, response)` is an **explicit token deletion**, not a request to resolve a deferred token. With a cookie repository, it can emit an expired cookie (`Max-Age=0`) so the browser deletes it from the response. If another request later needs a token, `DeferredCsrfToken.get()` can generate and store a new value.

Emitting an expired cookie on the **current response** does not make `request.getCookies()` vanish on that same turn. Token-reset tests must verify both the cookie-deleting response and **the subsequent request**.

## 14. MockMvc: Verifying a Token Is Bootstrapped and Resubmitted

Repository unit tests prove store laziness, but do not prove `CsrfFilter` and the request handler handle unsafe requests properly. To test the full Servlet flow, use the session + XOR handler configuration from section 8 and the `GET /csrf` endpoint from section 9.

Example test controller:

```java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ProfileController {

    @PostMapping("/api/profile")
    ResponseEntity<Void> update() {
        return ResponseEntity.noContent().build();
    }
}
```

Integration test with Spring Boot, `spring-security-test`, and Jackson:

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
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
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
@WithMockUser(username = "learner")
class DeferredCsrfFlowTest {

    @Autowired MockMvc mvc;
    @Autowired ObjectMapper objectMapper;

    @Test
    void getMaterializesTokenAndPostUsesSameSession()
            throws Exception {
        MvcResult bootstrap = mvc.perform(get("/csrf"))
            .andExpect(status().isOk())
            .andReturn();

        JsonNode payload = objectMapper.readTree(
            bootstrap.getResponse().getContentAsString());
        String header = payload.path("header").asText();
        String tokenForClient = payload.path("token").asText();

        assertFalse(header.isBlank());
        assertFalse(tokenForClient.isBlank());

        MockHttpSession session = (MockHttpSession)
            bootstrap.getRequest().getSession(false);
        assertNotNull(session);

        // Same session but missing client-sent token.
        mvc.perform(post("/api/profile").session(session))
            .andExpect(status().isForbidden());

        // Same session, invalid token.
        mvc.perform(post("/api/profile").session(session)
                .header(header, "wrong-value"))
            .andExpect(status().isForbidden());

        // Same session, masked representation issued by API.
        mvc.perform(post("/api/profile").session(session)
                .header(header, tokenForClient))
            .andExpect(status().isNoContent());
    }
}
```

**Preconditions:** The application has `GET /csrf` and `POST /api/profile`, the POST controller returns `204`, the security chain uses session-backed CSRF and the XOR handler, and the mock user is authorized. If the system uses different statuses or authorization, adjust assertions to match your real API.

This test proves that **GET actually issues a token the client can send back in the same session**. It does not by itself prove that a GET route not touching `_csrf` avoids creating a session—that requires a dedicated repository test as in section 12, or instrumentation ruling out session creation by other components.

### Testing Missing-Token Requests with the Helper

`spring-security-test` offers:

```java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.csrf;

// Snippet placed inside a test that already has MockMvc.
mockMvc.perform(post("/api/profile").with(csrf()));
mockMvc.perform(post("/api/profile")
    .with(csrf().useInvalidToken()));
```

The helper is suitable for testing the filter's CSRF policy, yet `.with(csrf())` conveniently synthesizes a test token; it **does not prove** the frontend bootstrapped, cookies/sessions were preserved, or a deferred token materialized at the right moment. When testing lazy loading, observe state **before and after resolving the token**.

## 15. Diagnosing Common Errors Caused by Token Loading Timing

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| `GET /health` returns 200 without a CSRF cookie | No component needed a token; deferred loading works as designed | Check whether endpoint uses `_csrf`; do not treat as a bug |
| `GET /csrf` returns 200 with no token in body | Controller never called `getToken()`, or route bypassed CSRF chain | Inspect `@RequestAttribute("_csrf")`, body, and security chain |
| `GET /csrf` returns token body yet POST has no session | Browser didn't send session cookie or session changed | DevTools: cookies, `fetch` credentials, hostname, `SameSite` |
| SPA expects `XSRF-TOKEN` yet has no cookie after GET | Token not materialized yet, cookie blocked, or using session repository | Check repository, call bootstrap endpoint, inspect `Set-Cookie` |
| First `POST` returns 403 yet response sets a new `JSESSIONID` | During verification, repository may create/save expected token even when client token is missing | Trace `deferred.get()`; do not conclude POST succeeded |
| Form submits old token after login/logout | Raw token was cleared; new request needs current token | Inspect auth response and refresh flow |
| Two `GET /form` responses return different `_csrf` strings | XOR masking applied fresh random data | Inspect session/repository; distinguish masked vs. raw tokens |
| `XSRF-TOKEN` cookie and header match yet 403 occurs | XOR handler expects masked token while SPA sends raw | Check `CsrfTokenRequestHandler` and raw/plain resolver |
| Session created immediately on GET despite not using token | Handler calls supplier eagerly or another component creates session | Inspect custom handler, MVC/auth/session logic |
| Fails only when requests switch nodes | Node cannot access session holding expected token | Check sticky sessions, replication, shared session store |
| `OPTIONS` preflight fails | CORS policy, not necessarily CSRF | Inspect allowed origins/methods/headers and credentials |
| Valid CSRF token yet `POST` still returns 403 | Authorization or another filter blocked request | Identify exception and which filter actually rejected |

### Step-by-Step Diagnostic Order

1. **Find the active chain:** which `SecurityFilterChain` handles the request, and does it include `CsrfFilter`?
2. **Find the repository:** does the expected token live in `HttpSession`, the `XSRF-TOKEN` cookie, or a custom store?
3. **Find the materialization point:** did a view, controller, request handler, or `CsrfFilter` itself call `get()`/`getToken()`?
4. **Find what the client received:** was the token in a form, JSON, or cookie? Was it raw or masked?
5. **Find what the client sent:** are the header/form parameter names right; do cookie/session match when the token was issued?
6. **Check lifecycle events:** login/logout, session timeout, session ID rotation, load balancing, or cross-origin requests.
7. **Pinpoint the rejecting layer:** CSRF, CORS, authentication, authorization, HTTP firewall, or business logic?

In development, you can temporarily enable logging:

```properties
logging.level.org.springframework.security.web.FilterChainProxy=DEBUG
logging.level.org.springframework.security.web.csrf=TRACE
```

Logs should only be used to observe the filter path, exception type, and processing timing. **Never write raw CSRF tokens, session IDs, auth cookies, or personal data into shared logs.** Never leave broad trace logging enabled long-term in production.

### Two Exception Types at the CSRF Step

An unsafe request can be classified differently upon failure:

- **`MissingCsrfTokenException`:** Spring Security determines no expected token was saved according to repository/deferred state; this does not prevent the response from emitting a new token.
- **`InvalidCsrfTokenException`:** an expected token exists, yet the client-submitted token does not match—covering many cases of missing headers, malformed formats, or stale tokens.

In a given setup, classification depends on deferred token state and filter execution; never look at one exception alone and assert which cookie or session must have been sent. Inspect the request/response and repository as well.

## 16. Designing Performance Without Weakening HTTP Defenses

Deferred loading avoids unnecessary work, yet how you leverage it must align with user behavior and the module's other defenses.

### How to Measure Performance Impact

Observe a representative set of routes:

| Route | What to Observe |
| --- | --- |
| `/health`, `/assets/**` | Does CSRF create sessions/cookies or hit the token store? |
| SSR form pages | Is the token generated in time to render the form? |
| SPA's `GET /csrf` | Are tokens/cookies issued at the designed moment? |
| Valid `POST` | Is the expected token read from the right source and session? |
| `POST` missing token | Does it return `403`, which session/cookie is emitted, and how does the client handle it? |
| Post-login/logout | Is there a token re-issuance step before the next unsafe request? |

There is no need to disable CSRF across endpoints just to reduce session counts. For safe requests not using tokens, deferred loading already avoids many lookups. If a route truly does not use session authentication, evaluate its threat model and configure chains/matchers appropriately instead of dropping protection wholesale.

### When Writing a Custom Repository or Handler

A custom repository must satisfy the create/save/load/delete token contract and account for `loadDeferredToken(...)` behavior. Never write a repository whose `loadDeferredToken(...)` eagerly queries a database/session store on every GET if your goal is preserving laziness; also handle request-scoped caching, token clearing, TTL, and concurrent requests properly.

A custom handler must decide explicitly **when** to call the supplier; avoid accidentally doing:

```java
@Override
public void handle(
        HttpServletRequest request,
        HttpServletResponse response,
        Supplier<CsrfToken> csrfToken) {
    // If called eagerly, it is no longer lazy at this point.
    CsrfToken value = csrfToken.get();
    request.setAttribute("_csrf", value);
}
```

This is **an illustrative example of eager behavior**, not a recommendation to replace the standard handler. This handler also exposes the raw token without masking, requiring separate BREACH evaluation if tokens are reflected in compressed HTML. Prefer handlers provided by Spring Security or solutions carefully accounting for masking, resolution, and token lifecycle.

### Relationship with Other HTTP Defenses

| Defense Layer | Do Not Confuse with Deferred CSRF |
| --- | --- |
| **CORS** | Governs certain cross-origin JavaScript interactions; does not generate or verify CSRF tokens |
| **CSP / XSS defenses** | Reduces risk of malicious same-origin scripts abusing tokens; lazy loading does not prevent XSS |
| **HTTPS, HSTS, `Secure` cookie** | Helps protect transport and cookies; does not replace CSRF tokens |
| **`HttpOnly` cookie** | Affects whether JS can read cookies; session cookies and CSRF cookies have different goals |
| **`SameSite` cookie** | Curbs many cross-site cookie transmissions, yet is not guaranteed to eliminate all CSRF |
| **HTTP firewall** | Filters malformed requests; does not coordinate lazy CSRF tokens |
| **Session management** | Governs timeouts/invalidation/session fixation and storing expected tokens in sessions |

A stateless application using only bearer tokens explicitly attached by the client can have a different CSRF threat model. Yet if the browser still auto-sends **any cookie used as credentials**—including a cookie carrying a JWT—CSRF risk still needs evaluation. `DeferredCsrfToken` only optimizes **when tokens load**, not whether CSRF should be enabled or disabled.

### Servlet and Reactive Do Not Share APIs

In WebFlux, Spring Security uses `CsrfWebFilter` and Reactive repositories/handlers working with `ServerWebExchange`, `Mono`, and appropriate reactive types. Never plug Servlet's `DeferredCsrfToken`, `HttpSessionCsrfTokenRepository`, or `HttpServletRequest` directly into `ServerHttpSecurity`. You can apply the "load tokens only when needed" mindset, but must use the proper Reactive APIs.

## 17. Common Misconceptions

| Misconception | More Accurate Understanding |
| --- | --- |
| "Once a request enters `CsrfFilter`, a token is created immediately" | The filter may only prepare a deferred handle |
| "`GET /health` having no session means CSRF is disabled" | Lazy tokens may need no session on GETs that don't use tokens |
| "Calling `loadDeferredToken()` is identical to `loadToken()`" | The former returns a deferred object; actual loading can happen later |
| "Calling `isGenerated()` definitely has no side effects" | To know whether a token was generated, it can trigger deferred token resolution |
| "`isGenerated() == true` means the request succeeded" | It only reports token origin during resolution, not verification outcome |
| "Every GET causes `XSRF-TOKEN` cookie to appear" | A component must access the token with an appropriate cookie repository |
| "A `POST` returning 403 cannot create a session" | The filter may create a token/session while checking and still reject the request |
| "Different `_csrf` values mean the raw token changed" | XOR masking can generate different representations for the same raw token |
| "`CookieCsrfTokenRepository` sends the XSRF header for SPAs automatically" | The repository issues the cookie; the client must send the header/form and the handler must read the right format |
| "`permitAll()` disables CSRF checks" | Authorization and CSRF are two independent mechanisms |
| "Disabling CSRF cleanly fixes session timeout errors" | That strips anti-forgery protection rather than fixing session lifecycle |

## 18. Practice Exercises and Self-Check Questions

1. Explain the difference between `CsrfTokenRepository.loadDeferredToken(...)` and `DeferredCsrfToken.get()`. When might the repository create a new token?
2. Why can `isGenerated()` itself trigger resolution of a deferred token? How do you design a test so it does not test laziness inaccurately?
3. With `HttpSessionCsrfTokenRepository`, write a test confirming no session exists before `get()` and a new token is saved in the session after `get()`.
4. With `CookieCsrfTokenRepository`, why does `Set-Cookie` appear only once a token is needed? Does the cookie apply to the current request or the next request?
5. Explain why a first `POST` can simultaneously receive HTTP 403 and cause the server to emit `JSESSIONID` or `XSRF-TOKEN`.
6. Compare `GET /health`, `GET /form` with `_csrf.token`, `GET /csrf` bootstrap, and `POST /form`: which cases require calling deferred `get()`?
7. Why are two GET requests having different masked tokens insufficient to prove the repository regenerated the raw token?
8. Design an SPA using a session repository and a `GET /csrf` endpoint returning masked tokens, then sending that token in a `POST` header within the same session.
9. Design an SPA using a cookie repository without forcing `csrfToken.get()` on every GET. What must the handler and bootstrap endpoint do?
10. After login/logout, an old token is no longer accepted. Is this a bug in `DeferredCsrfToken`? Explain how to refresh tokens properly.
11. If `POST` returns 403 on only one node in a cluster, would you inspect session storage or masking first? Why?
12. Why do CORS, CSP, SameSite, HTTPS, and deferred tokens each play distinct roles in browser defense?

**Remember:** **`DeferredCsrfToken` defers loading, generating, and saving CSRF tokens until actually needed**, without deferring or skipping verification on unsafe requests. In Servlet, `CsrfFilter` prepares the deferred token, the request handler exposes access to views/clients, and the repository decides to load/save in a session or cookie when requested. To avoid unintended `403` errors, check **when the token materializes, where it is stored, which raw/masked representation the client sends, and the login/logout lifecycle**.
