# `CookieCsrfTokenRepository` and the Cookie–Header Convention

In a **Spring Security Servlet** application, `CookieCsrfTokenRepository` stores the Cross-Site Request Forgery (CSRF) token in an **HTTP cookie**. The common convention is for the server to issue an `XSRF-TOKEN` cookie, while the application's JavaScript reads its value and explicitly sends it back in an `X-XSRF-TOKEN` header on state-changing requests. On the server side, `CsrfFilter` compares the client-submitted token against the expected token that the repository reads from the cookie.

This lesson belongs to the **CSRF on Servlet** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module, where learners apply HTTP and browser defense layers—CSRF, CORS, security headers, CSP, HSTS, the HTTP firewall, and session protection—across both Servlet and Reactive stacks. This lesson focuses on **Servlet's `CookieCsrfTokenRepository`**: the cookie–header convention, token lifecycle, impact of cookie attributes, SPA/form configuration, testing, and troubleshooting in deployment. Spring Security WebFlux has its own Reactive repositories and filters and does not use this Servlet class directly.

## 1. Why Are Both a Cookie and a Header Involved?

Suppose an account management app at `https://account.example` uses a login cookie for authentication. The browser can automatically attach this cookie when sending requests to the site. An attacker might try to trick the browser into sending an unwanted request, such as `POST /profile/change-email`, while the user still has an active login session.

If the server only checks the login cookie, the browser's **automatic credential sending** can allow the forged request to succeed. A CSRF token adds a condition: a protected request must include **a token explicitly provided by the client** via a form parameter or header, and that value must match the token expected by the server.

With `CookieCsrfTokenRepository`, the server stores the expected token in a cookie; legitimate application JavaScript can read the cookie when permitted and send the value back in a header. JavaScript on another origin normally cannot read the application origin's cookies under the same-origin policy. Thus, the browser automatically attaching cookies **does not satisfy** the requirement of having a valid header/form token.

```text
Response when client fetches CSRF token:
    Set-Cookie: XSRF-TOKEN=abc123; Path=/; ...

Valid state-changing request:
    Cookie: XSRF-TOKEN=abc123; SESSION=...
    X-XSRF-TOKEN: abc123

Request with cookie only:
    Cookie: XSRF-TOKEN=abc123; SESSION=...
    (missing X-XSRF-TOKEN / matching form parameter)
    => insufficient to pass the CSRF check
```

`abc123` is purely illustrative; real tokens must be randomly generated with high unpredictability. Cookie and header names can be customized, but **both sides must follow the exact convention** configured in Spring Security.

### What Defense Pattern Is Cookie–Header?

This model is commonly called **double-submit cookie**: the token appears once in a cookie serving as the expected value and once in a client-supplied header/form. It differs from the synchronizer token pattern, which stores the expected copy in `HttpSession`.

Do not conclude that because the cookie holds a token and the client sends a matching header, the server has authenticated the user. `CookieCsrfTokenRepository` **does not bind the token to a user identity or login session on its own**. Requests must still pass authentication, authorization, and business validation. The double-submit cookie pattern also requires evaluating threats like cookie injection via untrusted subdomains and overly permissive CORS; see the security sections below.

## 2. Default Convention: `XSRF-TOKEN` ↔ `X-XSRF-TOKEN`

`CookieCsrfTokenRepository` resides in package:

```java
org.springframework.security.web.csrf.CookieCsrfTokenRepository
```

The familiar default names of this class:

| Component | Default Value | Usage in Request/Response |
| --- | --- | --- |
| Cookie name | `XSRF-TOKEN` | Server issues via `Set-Cookie`; browser sends via `Cookie` |
| HTTP header name | `X-XSRF-TOKEN` | Client explicitly sends token back on CSRF-protected requests |
| Form parameter name | `_csrf` | Used with HTML forms when not sending a custom header |
| Token value | Randomly generated string | Stored/read by repository and compared by filter |

This convention is widespread in the JavaScript frontend ecosystem, especially in applications following Angular conventions. Even though a framework may automatically read and attach the header in some setups, **verify it in the Network panel**: having the cookie does not guarantee the request carries the header.

Example HTTP request:

```http
POST /api/profile HTTP/1.1
Host: app.example
Cookie: XSRF-TOKEN=ab12-cd34; JSESSIONID=your-session-id
X-XSRF-TOKEN: ab12-cd34
Content-Type: application/json

{"displayName":"Learner"}
```

The repository **reads the expected token from the `XSRF-TOKEN` cookie**. `CsrfTokenRequestHandler` resolves the value sent via `X-XSRF-TOKEN` or `_csrf`; `CsrfFilter` decides whether to block the request. The values in the example are for illustration, not real tokens or sessions.

### Three Roles to Distinguish

| Component | Responsibility |
| --- | --- |
| `CookieCsrfTokenRepository` | Generates tokens, writes cookie, reads cookie, emits expired cookie on deletion |
| `CsrfTokenRequestHandler` | Exposes token to views/endpoints and reads client-sent token; may handle masked tokens |
| `CsrfFilter` | Determines requests needing CSRF, compares expected vs. client-submitted token, rejects if invalid |

`GET`, `HEAD`, `OPTIONS`, and `TRACE` requests are generally exempted from CSRF checks by the default matcher. `POST`, `PUT`, `PATCH`, and `DELETE` normally must pass token verification. Even though `GET` is exempt, **never use GET to mutate state**.

## 3. Token Lifecycle from Response to Next Request

```mermaid
sequenceDiagram
    participant JS as Frontend JS
    participant Browser as Browser/cookie jar
    participant Filter as CsrfFilter
    participant Repo as CookieCsrfTokenRepository
    participant Handler as CsrfTokenRequestHandler
    participant API as Controller

    JS->>Filter: GET /csrf
    Filter->>Repo: loadDeferredToken(request, response)
    Repo-->>Filter: DeferredCsrfToken
    Filter->>Handler: handle(..., Supplier<CsrfToken>)
    Handler->>Repo: Token needed so load/generate/save
    Repo-->>Browser: Set-Cookie: XSRF-TOKEN=<raw-token>
    Filter->>API: GET /csrf continues
    API-->>JS: Success response
    JS->>Browser: Read XSRF-TOKEN if HttpOnly is false
    Browser-->>JS: Raw token
    JS->>Filter: POST /api/profile + X-XSRF-TOKEN
    Browser->>Filter: Send XSRF-TOKEN cookie per cookie policy
    Filter->>Repo: Read expected token from request cookie
    Filter->>Handler: resolveCsrfTokenValue(...)
    Handler-->>Filter: Client-sent token
    Filter->>Filter: Verify expected and submitted tokens
    alt Matching and valid
        Filter->>API: Allow request through
    else Missing or invalid
        Filter-->>JS: 403 Forbidden
    end
```

The diagram shows **a token-issuing endpoint that actively triggers token loading**. In modern Spring Security, tokens can be loaded on demand (`DeferredCsrfToken`): merely calling `GET` does not guarantee the response includes `Set-Cookie: XSRF-TOKEN=...`. The SPA configuration in section 6 addresses this explicitly.

Timeline lifecycle:

1. The client calls a valid endpoint needing a token or renders a page using the token.
2. The repository reads the `XSRF-TOKEN` cookie from the current request; if missing and a token is needed, Spring Security creates a new token.
3. The repository emits `Set-Cookie` containing the token so the browser keeps it for subsequent requests.
4. The browser sends cookies based on domain, path, `Secure`, `SameSite`, and credentials rules.
5. The client explicitly sends the token in the `X-XSRF-TOKEN` header or `_csrf` parameter.
6. `CsrfFilter` compares the cookie token against the header/form token; if invalid, it typically returns `403` by default.
7. When the token is cleared, the repository emits an expired cookie; the client must fetch a new token before the next unsafe request.

The key point is that **the cookie holds the expected token** and **the header carries the value explicitly supplied by the client**. Cookies attached automatically by the browser do not substitute for the header.

### Cookie-Only Case

If a `POST` request arrives at the server with:

```http
Cookie: XSRF-TOKEN=token-1; JSESSIONID=...
```

but without an `X-XSRF-TOKEN` header or `_csrf` form parameter, `CsrfFilter` has no client-supplied token value to compare against. The request fails whenever it falls within CSRF check scope, regardless of the cookie's presence.

### Mismatched Header and Cookie Case

```http
Cookie: XSRF-TOKEN=token-1
X-XSRF-TOKEN: token-2
```

If the request handler uses the raw header value, the two values do not match. Do not work around this by turning off CSRF: check whether the client recently logged in/out, kept an old cookie, read the wrong cookie, or hit a different origin/path.

## 4. How the Repository Generates, Saves, Reads, and Deletes Cookies

`CookieCsrfTokenRepository` implements the Servlet `CsrfTokenRepository` contract:

```java
CsrfToken generateToken(HttpServletRequest request);

void saveToken(
    CsrfToken token,
    HttpServletRequest request,
    HttpServletResponse response);

CsrfToken loadToken(HttpServletRequest request);
```

| Call | Typical Behavior |
| --- | --- |
| `generateToken(request)` | Generates a `CsrfToken` with a new value; **does not emit a cookie yet** |
| `saveToken(token, request, response)` | Sends `Set-Cookie` so the client stores the token |
| `loadToken(request)` | Looks up the `XSRF-TOKEN` cookie in the request and restores the expected value |
| `saveToken(null, request, response)` | Sends an expired `Set-Cookie` so the browser deletes the cookie |
| `loadDeferredToken(request, response)` | Defers load/generate/save until the request actually needs the token (in modern setups) |

Do not confuse `loadToken(request)` with reading the `X-XSRF-TOKEN` header: the repository reads the cookie; the header is handled by the request handler.

A consequence of the cookie model is **not having to create an `HttpSession` just to hold the expected token**. However, the application may still create and use sessions for login, shopping carts, or other needs. `CookieCsrfTokenRepository` does not automatically make the entire application stateless.

### Deleting a Token Cannot Remove a Cookie Already on the Current Request

When the application calls:

```java
repository.saveToken(null, request, response);
```

the repository emits a header such as:

```http
Set-Cookie: XSRF-TOKEN=; Max-Age=0; Path=/; ...
```

The browser receives the response and **deletes the cookie for subsequent requests**. The request already sent to the server still carries the old cookie because the incoming request data has already been transmitted. When writing tests, assert on the cookie-deleting `Set-Cookie` header rather than expecting `request.getCookies()` to change immediately.

## 5. Cookie Attributes That Govern Behavior

Beyond the cookie name and token value, how cookie attributes are set can prevent clients from reading or returning the token, or unintentionally broaden the trust boundary.

| Attribute | Meaning | Impact on CSRF |
| --- | --- | --- |
| `HttpOnly` | Prevents JavaScript from reading the cookie when enabled | An SPA reading the cookie to set a header needs this disabled for the **CSRF cookie** |
| `Secure` | Sends cookie only over HTTPS (with browser-specific localhost exceptions) | Production should run over HTTPS with `Secure` enabled |
| `SameSite` | Restricts when browsers send cookies in cross-site contexts | Helps mitigate CSRF as defense-in-depth, but does not replace token verification |
| `Path` | Sends cookie only to URLs matching the path | A cookie path not covering API routes can cause POSTs to lack the expected token |
| `Domain` | Defines which hostnames/subdomains receive the cookie | Overly broad settings increase exposure to untrusted subdomains |
| `Max-Age` | Lifetime of the cookie | An expired cookie can leave the next request without an expected token |

### `HttpOnly`: Why Does `withHttpOnlyFalse()` Exist?

By default, the CSRF cookie is created with JavaScript access blocked (`HttpOnly=true`). If the frontend needs to read the token directly from `document.cookie` to attach it as a header, Spring Security provides:

```java
CookieCsrfTokenRepository repository =
    CookieCsrfTokenRepository.withHttpOnlyFalse();
```

This **only disables `HttpOnly` on the CSRF cookie** issued by this repository; there is no reason to automatically disable `HttpOnly` on login or session cookies. Authentication cookies must remain protected according to their own policy.

If the frontend receives the token via a JSON endpoint or server-rendered HTML, JavaScript may not need to read the CSRF cookie directly. In that case, design an appropriate client submission flow and keep `HttpOnly` as needed. Either way, **XSS can undermine CSRF protection** because malicious scripts running in the same origin can issue requests with the page's privileges.

### `SameSite`: Helpful, Not a Replacement for Tokens

Three common modes:

- `Strict`: strongly restricts sending cookies in cross-site contexts; can affect legitimate navigation or integrations.
- `Lax`: permits certain safe top-level navigations; blocks many cross-site unsafe request scenarios.
- `None`: allows cookies to be sent in cross-site contexts when accepted by the browser; typically requires `Secure`.

`SameSite` is based on the concept of a **site**, whereas CORS and the same-origin policy are based on **origin**. Two subdomains can be same-site yet cross-origin; thus you cannot assume `SameSite=Lax` eliminates all attack scenarios. `CookieCsrfTokenRepository` still needs token verification and appropriate origin restrictions.

### `Domain` and Cookie Injection

Prefer scoping the cookie to the **exact hostname** (host-only cookie, omitting `Domain`) whenever the architecture permits. If you set `Domain=.example.com`, multiple subdomains under the root domain may be able to affect cookies within that scope. A compromised or untrusted subdomain can pose a **cookie tossing/injection** risk. For double-submit patterns not cryptographically bound to a session, this is a significant threat.

Do not treat matching cookie and header values as complete proof of origin integrity; also secure subdomains, HTTPS, CSP, CORS, and cookie scope. If the system includes untrusted subdomains or high security requirements, consider a session-bound token design or a CSRF strategy suited to the threat model.

### `Path` and `Secure`

Suppose an SPA at `/app/` calls an API at `/api/`: a cookie with `Path=/app/` will not be sent to `/api/profile`, preventing the repository from reading the expected token. When the SPA and API share a host across multiple paths, `Path=/` is usually needed, while avoiding widening `Domain` unnecessarily.

In production, `Secure` and HTTPS must align with TLS termination and proxy setup. If the application runs behind a reverse proxy, check forwarded headers configuration so the backend detects the scheme accurately; a cookie misconfigured with `Secure` in a plain HTTP development environment may not be sent back by the client.

## 6. Servlet Configuration for SPAs: Cookie, Header, and Masked Tokens

An important detail in Spring Security 6.x: the **raw token** in the `XSRF-TOKEN` cookie and the **masked token representation** exposed to views may differ. By default, `XorCsrfTokenRequestAttributeHandler` protects tokens reflected in responses to mitigate BREACH risk. Meanwhile, an SPA reading the cookie typically sends the **raw token** in the `X-XSRF-TOKEN` header.

If you only add:

```java
http.csrf(csrf -> csrf.csrfTokenRepository(
    CookieCsrfTokenRepository.withHttpOnlyFalse()));
```

while leaving a request handler that only resolves masked tokens, the application can return `403` even when the header matches the cookie. You must align **how tokens are issued** with **how tokens are resolved on incoming requests**.

### Sample Configuration Supporting Both SPAs and Forms

The snippet below illustrates Spring Security Servlet 6.1+ on Java 17 and Spring Boot 3.x. `CookieCsrfTokenRepository` writes the token to a cookie; the request handler uses XOR for masked forms and reads the raw token from SPA headers. `secure(true)` assumes the application runs over **HTTPS**.

```java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.util.function.Supplier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.csrf.CookieCsrfTokenRepository;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.security.web.csrf.CsrfTokenRequestAttributeHandler;
import org.springframework.security.web.csrf.CsrfTokenRequestHandler;
import org.springframework.security.web.csrf.XorCsrfTokenRequestAttributeHandler;
import org.springframework.util.StringUtils;

@Configuration
class SecurityConfiguration {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        CookieCsrfTokenRepository repository =
            CookieCsrfTokenRepository.withHttpOnlyFalse();

        repository.setCookieCustomizer(cookie -> cookie
            .path("/")
            .sameSite("Lax")
            .secure(true));

        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/csrf", "/login", "/assets/**").permitAll()
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .csrf(csrf -> csrf
                .csrfTokenRepository(repository)
                .csrfTokenRequestHandler(new SpaCsrfTokenRequestHandler()));

        return http.build();
    }

    static final class SpaCsrfTokenRequestHandler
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
            csrfToken.get(); // Force loading token so cookie is issued when needed.
        }

        @Override
        public String resolveCsrfTokenValue(
                HttpServletRequest request,
                CsrfToken csrfToken) {
            String header = request.getHeader(csrfToken.getHeaderName());
            CsrfTokenRequestHandler resolver =
                StringUtils.hasText(header) ? plain : xor;
            return resolver.resolveCsrfTokenValue(request, csrfToken);
        }
    }
}
```

In the handler above:

1. `xor.handle(...)` preserves masked token exposure for forms using the `_csrf` request attribute.
2. `csrfToken.get()` forces the expected token to load. If the request lacks a cookie and needs a new token, the repository can generate and emit the cookie instead of deferring indefinitely.
3. If the client sends the `X-XSRF-TOKEN` header, `plain` resolves the **raw token** from the header.
4. If the request lacks the header and submits `_csrf` from a form, `xor` resolves the **masked representation**.
5. `CsrfFilter` compares the value resolved by the handler against the expected token read by the repository.

Do not treat calling `csrfToken.get()` as "rotating the token on every request." It only **materializes the requested token**; the repository normally reads back the existing valid cookie if present. Invalidating tokens and issuing fresh cookies is a separate lifecycle concern.

For older Spring Security versions lacking `setCookieCustomizer(...)` or the corresponding request handler API, adapt the configuration to your exact version. Never copy 6.x configuration code into older systems without checking API compatibility.

### Token Bootstrap Endpoint

The frontend should have an explicit endpoint to obtain a token before sending state-changing requests, for example:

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
    ResponseEntity<Void> csrf(@RequestAttribute("_csrf") CsrfToken token) {
        token.getToken();
        return ResponseEntity.noContent()
            .cacheControl(CacheControl.noStore())
            .build();
    }
}
```

This example uses **the same chain and request handler shown above**. When `GET /csrf` is hit, the token is loaded and the current cookie can be emitted if missing. The endpoint returns `204 No Content`, needing no token in the body when JavaScript reads the cookie. Still, `Set-Cookie` **only needs to be sent when a new token is created or cookie state needs updating**, not necessarily on every single endpoint call.

If `http.cors(...)` is needed, allowed origins must be configured explicitly. CORS does not automatically enable or alter the behavior of `CookieCsrfTokenRepository`.

## 7. JavaScript Reading the Cookie and Sending the Expected Header

Assume the frontend runs on the **same origin** as the backend and the CSRF cookie has `HttpOnly=false`, `Path=/`. Plain JavaScript can do:

```javascript
function getCookie(name) {
  const prefix = encodeURIComponent(name) + "=";
  const entry = document.cookie
    .split("; ")
    .find((part) => part.startsWith(prefix));

  if (!entry) {
    return null;
  }

  return decodeURIComponent(entry.slice(prefix.length));
}

async function getCsrfToken() {
  const bootstrap = await fetch("/csrf", {
    method: "GET",
    credentials: "same-origin",
    cache: "no-store"
  });

  if (!bootstrap.ok) {
    throw new Error("Could not fetch CSRF token");
  }

  const token = getCookie("XSRF-TOKEN");
  if (!token) {
    throw new Error("Missing XSRF-TOKEN cookie");
  }

  return token;
}

async function updateProfile(displayName) {
  const token = await getCsrfToken();

  const response = await fetch("/api/profile", {
    method: "POST",
    credentials: "same-origin",
    headers: {
      "Content-Type": "application/json",
      "X-XSRF-TOKEN": token
    },
    body: JSON.stringify({ displayName })
  });

  if (!response.ok) {
    throw new Error(`Update failed: HTTP ${response.status}`);
  }

  return response;
}
```

This code requires a `POST /api/profile` endpoint and a user authorized to call it. The token from the cookie only passes the CSRF check; it does not grant access permissions. `credentials: "same-origin"` ensures same-origin cookies are sent per browser policy, where the login cookie may be completely distinct from `XSRF-TOKEN`.

`document.cookie` only sees cookies matching the **origin, domain, path**, and without `HttpOnly`. If the value is null, do not immediately assume "Spring Security is broken": check the bootstrap response, `Set-Cookie`, HTTPS, path, hostname, and browser policies.

### Never Populate the Header with a Different Cookie

Never mix them up:

```http
Cookie: JSESSIONID=...
X-XSRF-TOKEN: <JSESSIONID>
```

The `X-XSRF-TOKEN` header must contain the **CSRF token** issued by the application—not a session ID, access token, JWT, or random string invented by the frontend. Login cookies should be protected separately, typically with `HttpOnly`, `Secure`, and an appropriate `SameSite` policy.

### When a Frontend Framework Automatically Attaches the Header

Some frontend libraries provide interceptors that read `XSRF-TOKEN` and send `X-XSRF-TOKEN` by convention. Behavior can vary with library version, configuration, and whether requests are same-origin or cross-origin. Do not assume safety from the framework's name alone; verify in the Network panel that unsafe requests carry **both the expected cookie and the header/form token**.

## 8. HTML Forms and SPA Headers Can Coexist

Not every application is purely JavaScript-driven. A system may serve server-rendered forms alongside an SPA calling JSON APIs.

An HTML form can submit the token via a hidden field:

```html
<form action="/orders" method="post">
  <input name="productId" value="42">
  <input type="hidden"
         th:name="${_csrf.parameterName}"
         th:value="${_csrf.token}">
  <button type="submit">Place order</button>
</form>
```

With the SPA request handler from section 6, the view receives a **masked** token and submits that representation via `_csrf`. The handler uses `XorCsrfTokenRequestAttributeHandler` to decode the value. For JavaScript, the client sends the **raw** token read from the cookie via `X-XSRF-TOKEN`, and the handler uses the plain resolver.

Not every architecture needs this exact request handler. For example, a purely server-rendered form app can keep the default handler. An SPA-only app using raw headers can use a simpler suitable handler. What matters is that **the repository, handler, and client submission mechanism stay consistent**.

In some Thymeleaf/Spring MVC integrations, forms with `th:action` automatically receive a hidden CSRF field. When using that feature, do not add a duplicate manual hidden input. When troubleshooting CSRF failures, inspect the **actual rendered HTML in the browser** and the final outgoing request rather than guessing from the source template.

## 9. Cross-Origin Frontend and Backend: An Extra Layer of Complexity

For example, suppose the frontend runs on `https://app.example.com` and the API runs on `https://api.example.com`. They are two different **origins**, even though they may belong to the same **site**. This affects both CORS and JavaScript's ability to read cookies.

| Question | What to Verify |
| --- | --- |
| Does the browser send the cookie to the API? | `fetch` credentials, `SameSite`, `Secure`, `Path`, hostname, browser policies |
| Can JavaScript read the API's cookie? | A host-only cookie for `api.example.com` will not appear in `document.cookie` on `app.example.com` |
| Does the browser allow sending the custom header? | CORS preflight, `Access-Control-Allow-Headers` including `X-XSRF-TOKEN` |
| Can the frontend read the bootstrap token response? | Valid CORS origin and credentials when required |
| Does the API authenticate with auto-sent cookies? | If yes, keep CSRF protection active even when the API is called via AJAX |

**Do not blindly fix this by widening `Domain=.example.com`** so JavaScript on every subdomain can read the token. That expands the trust boundary and increases cookie injection risk.

An alternative is having the `GET /csrf` endpoint return **a valid token representation** in JSON to a CORS-allowed frontend, while the browser still stores the API's CSRF cookie and sends it automatically under credentials rules. If the client receives the token via JSON, configure the request handler consistently with the returned representation (raw or masked).

Example of origin-restricted Servlet CORS when the frontend is on another origin:

```java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Bean
CorsConfigurationSource corsConfigurationSource() {
    CorsConfiguration config = new CorsConfiguration();
    config.setAllowedOrigins(List.of("https://app.example.com"));
    config.setAllowedMethods(List.of("GET", "POST", "PUT", "PATCH", "DELETE"));
    config.setAllowedHeaders(List.of("Content-Type", "X-XSRF-TOKEN"));
    config.setAllowCredentials(true);

    UrlBasedCorsConfigurationSource source =
        new UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/**", config);
    return source;
}
```

Then configure `http.cors(Customizer.withDefaults())` inside `SecurityFilterChain` if the application integrates Spring Security CORS. The snippet assumes `CorsConfigurationSource` is placed in an appropriate configuration class and imported. Only trusted origins should be permitted to send credentialed requests and read token responses.

**CORS does not replace CSRF.** CORS controls certain cross-origin JavaScript interactions and preflight requests; things like cross-origin HTML forms can still be submitted by browsers in many situations. `OPTIONS` preflight requests normally do not require a CSRF token under the default matcher, though they can fail due to mismatched CORS rules.

## 10. Login, Logout, Stale Tokens, and Cleared Cookies

A common surprise: a user logs in successfully, yet the very next `POST` returns `403` because the frontend kept an old CSRF token value.

In standard Spring Security setups, `CsrfAuthenticationStrategy` and `CsrfLogoutHandler` can trigger token deletion upon successful authentication or logout. With `CookieCsrfTokenRepository`, deleting the token corresponds to emitting an **expired cookie** on the response, rather than removing a session attribute.

```mermaid
sequenceDiagram
    participant App as Frontend
    participant Security as Spring Security
    participant Browser as Browser
    App->>Security: GET /csrf
    Security-->>Browser: Set-Cookie: XSRF-TOKEN=T1
    App->>Security: POST /login + token T1
    Security->>Security: Login succeeds; clear old token
    Security-->>Browser: Set-Cookie: XSRF-TOKEN=; Max-Age=0
    App->>Security: GET /csrf after login
    Security-->>Browser: Set-Cookie: XSRF-TOKEN=T2
    App->>Security: POST /api/profile + header T2 + cookie T2
    Security-->>App: Allow request if authorized
```

The diagram shows a typical flow; exact behavior depends on the authentication/logout strategy and when the token is loaded. Avoid caching a token in a long-lived JavaScript variable across login/logout. An SPA should perform an **explicit token refresh step** after authentication state changes.

### Distinguishing Post-Login Errors from Session Expiration Errors

`CookieCsrfTokenRepository` **does not store the expected token in `HttpSession` itself**, yet the application may still use `HttpSession` for authentication. Therefore:

- Login session expired: requests may fail at the **authentication/authorization** layer, even if the CSRF cookie and header still match.
- CSRF token cleared/rotated: unsafe requests may get `403` from `CsrfFilter`, even if the current login session is valid.
- Both failures can occur close together, so never diagnose the root cause from the status code alone.

Do not store the CSRF token in `localStorage` as a "permanent value" reused across multiple logins. When needed, call the bootstrap endpoint and use the fresh token issued by the application; avoid infinite retries of state-changing operations while cookies or sessions are unstable.

## 11. Testing `CookieCsrfTokenRepository` Directly

`spring-test` provides `MockHttpServletRequest` and `MockHttpServletResponse` to test repository methods without starting a server. Pay special attention to **two distinct moments**: `Set-Cookie` appears in the current response, while the cookie value appears only in the next request when the client sends it back.

### Test: Generating, Saving, and Reading the Cookie on the Next Request

```java
import jakarta.servlet.http.Cookie;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.web.csrf.CookieCsrfTokenRepository;
import org.springframework.security.web.csrf.CsrfToken;

import static org.junit.jupiter.api.Assertions.*;

class CookieCsrfTokenRepositoryTest {

    @Test
    void generateSaveAndLoadAcrossRequests() {
        CookieCsrfTokenRepository repository =
            CookieCsrfTokenRepository.withHttpOnlyFalse();

        var firstRequest = new MockHttpServletRequest();
        var firstResponse = new MockHttpServletResponse();

        assertNull(repository.loadToken(firstRequest));

        CsrfToken generated = repository.generateToken(firstRequest);
        assertNotNull(generated.getToken());
        assertNull(repository.loadToken(firstRequest)); // Not saved yet

        repository.saveToken(
            generated, firstRequest, firstResponse);

        String setCookie = firstResponse.getHeader("Set-Cookie");
        assertNotNull(setCookie);
        assertTrue(setCookie.startsWith("XSRF-TOKEN="));

        var nextRequest = new MockHttpServletRequest();
        nextRequest.setCookies(
            new Cookie("XSRF-TOKEN", generated.getToken()));

        CsrfToken loaded = repository.loadToken(nextRequest);
        assertNotNull(loaded);
        assertEquals(generated.getToken(), loaded.getToken());
        assertEquals("X-XSRF-TOKEN", loaded.getHeaderName());
        assertEquals("_csrf", loaded.getParameterName());
    }
}
```

This example checks the value saved/loaded by the repository. In real browsers, cookie values may be subject to HTTP cookie encoding/decoding rules; the test intentionally uses the exact string generated by the repository to focus on the storage contract.

### Test: Deleting the Token Emits an Expired Cookie

```java
import jakarta.servlet.http.Cookie;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.web.csrf.CookieCsrfTokenRepository;

import static org.junit.jupiter.api.Assertions.*;

class CookieCsrfDeleteTest {

    @Test
    void deletingTokenWritesExpiredCookie() {
        var repository =
            CookieCsrfTokenRepository.withHttpOnlyFalse();
        var request = new MockHttpServletRequest();
        request.setCookies(new Cookie("XSRF-TOKEN", "old-token"));
        var response = new MockHttpServletResponse();

        repository.saveToken(null, request, response);

        String deletion = response.getHeader("Set-Cookie");
        assertNotNull(deletion);
        assertTrue(deletion.startsWith("XSRF-TOKEN="));
        assertTrue(deletion.contains("Max-Age=0"));
    }
}
```

The repository issues the cookie deletion instruction **via the response**. Do not expect `request.getCookies()` in the same turn to change immediately; the browser applies the instruction once it receives the response. If you customize `Path` or `Domain` via a cookie customizer, the deletion cookie must match the scope of the issued cookie.

### Test Verifying `HttpOnly` and Cookie Attributes

You can extend the unit test to verify the `Set-Cookie` header value:

```java
repository.setCookieCustomizer(cookie -> cookie
    .path("/")
    .sameSite("Lax")
    .secure(true));

repository.saveToken(
    repository.generateToken(request), request, response);

String cookie = response.getHeader("Set-Cookie");
assertNotNull(cookie);
assertTrue(cookie.contains("Path=/"));
assertTrue(cookie.contains("Secure"));
assertTrue(cookie.contains("SameSite=Lax"));
```

This is an **addition to a test** that already declares the `repository`, `request`, and `response` variables, not a standalone Java file. With `withHttpOnlyFalse()`, the CSRF cookie must omit the `HttpOnly` flag if the frontend reads it via JavaScript; meanwhile, the login session cookie should be verified independently. Also verify in a real browser, where cookie rules can be stricter than simulated mocks.

## 12. Testing Cookie–Header Flow with `MockMvc`

The repository unit tests above do not yet prove that `CsrfFilter` reads the header and compares tokens. To verify the **end-to-end flow**, use `spring-security-test` with the request handler configuration from section 6.

Suppose we have a sample endpoint:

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

In a Spring Boot 3.x application containing `SecurityConfiguration`, `CsrfBootstrapController`, and the endpoint above, you can test three cases: cookie only, cookie plus wrong header, and cookie plus valid header.

```java
import jakarta.servlet.http.Cookie;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
@WithMockUser(username = "learner")
class CookieHeaderCsrfFlowTest {

    @Autowired
    MockMvc mvc;

    @Test
    void postNeedsCookieAndMatchingRawHeader() throws Exception {
        MvcResult bootstrap = mvc.perform(get("/csrf"))
            .andExpect(status().isNoContent())
            .andReturn();

        String setCookie =
            bootstrap.getResponse().getHeader("Set-Cookie");
        assertNotNull(setCookie);
        assertTrue(setCookie.startsWith("XSRF-TOKEN="));

        String rawToken = setCookie
            .split(";", 2)[0]
            .substring("XSRF-TOKEN=".length());
        Cookie xsrfCookie = new Cookie("XSRF-TOKEN", rawToken);

        mvc.perform(post("/api/profile").cookie(xsrfCookie))
            .andExpect(status().isForbidden());

        mvc.perform(post("/api/profile")
                .cookie(xsrfCookie)
                .header("X-XSRF-TOKEN", "incorrect-token"))
            .andExpect(status().isForbidden());

        mvc.perform(post("/api/profile")
                .cookie(xsrfCookie)
                .header("X-XSRF-TOKEN", rawToken))
            .andExpect(status().isNoContent());
    }
}
```

This test assumes the repository generates a token value compatible with placing it directly back into a simulated cookie, as with the default random token; if a cookie customizer or encoding strategy alters it, extract and decode according to the actual cookie format. The test also assumes `SecurityFilterChain` has CSRF enabled, the request handler reads the **raw header**, the test user is authorized, and the controller returns `204`.

`MockMvc` tests against simulated Servlet requests and responses. To confirm a real browser retains the cookie, sends credentials, and enforces `SameSite` and `Secure`, add integration tests over HTTP/HTTPS in an appropriate runtime environment. Never infer browser behavior solely from `MockMvc`.

### Why Is `.with(csrf())` Not Enough to Prove Cookie–Header Behavior?

The `spring-security-test` helper:

```java
mockMvc.perform(post("/api/profile").with(csrf()));
```

sets up a valid token for testing `CsrfFilter`. It is convenient for testing endpoints that require a token, but it **does not prove** that the `XSRF-TOKEN` cookie was emitted via a response and sent back by the client as `X-XSRF-TOKEN`. When your goal is to test the cookie–header convention, use a round-trip test like the one above.

## 13. Diagnosing `403` and Cookie Issues in Real Deployments

| Symptom | Possible Cause | Where to Check |
| --- | --- | --- |
| `GET /csrf` succeeds but no `XSRF-TOKEN` is present | Token still deferred, endpoint/handler didn't access token, or cookie blocked | Network → `Set-Cookie`, request handler, browser |
| `XSRF-TOKEN` exists in browser yet JavaScript reads `null` | Cookie has `HttpOnly`, wrong hostname/path, or different origin | Cookie attributes and frontend origin |
| Browser sends cookie yet `POST` still returns `403` | Missing `X-XSRF-TOKEN` header or `_csrf` | Request headers/form data |
| Cookie and header look identical yet `403` occurs | Raw token resolved as masked token | `CsrfTokenRequestHandler`, Security version |
| First `POST` after login/logout returns `403` | CSRF cookie was cleared, client kept stale token | Login/logout response and token refresh step |
| Fails only behind HTTPS/proxy | `Secure`, scheme, forwarded headers, or cookie path | Reverse proxy, `Set-Cookie` response header |
| Cross-origin frontend cannot send header | CORS preflight or allowed headers/origins | `OPTIONS`, `Access-Control-Allow-Headers`, credentials |
| Cookie is not sent to `/api` | `Path` does not cover `/api`, different hostname | Cookie `Path`/`Domain` and request URL |
| `POST` with valid token still returns `403` | Authorization error or another filter after CSRF | Exception logs and active `SecurityFilterChain` |
| Tests pass but browser fails | MockMvc does not simulate all browser cookie rules | DevTools and real browser HTTP testing |

### Investigation Procedure for a Real Request

1. **Inspect URL and HTTP method.** Determine whether the request falls under the CSRF-requiring matcher.
2. **Identify the actually selected `SecurityFilterChain`.** With multiple chains, API routes may have a different CSRF config from web routes.
3. **Inspect the token-issuing response.** Check `Set-Cookie: XSRF-TOKEN=...`, `Path`, `Domain`, `Secure`, `HttpOnly`, `SameSite`, and browser cookie state.
4. **Inspect the follow-up request.** Is `Cookie: XSRF-TOKEN=...` sent? Is `X-XSRF-TOKEN` or the `_csrf` form parameter present?
5. **Inspect the request handler.** Does the SPA header carry a raw token or masked token? Does the handler read the expected format and header name?
6. **Check login/logout and proxies.** Was the token just cleared, was the cookie lost, or did requests cross hostnames?
7. **Pinpoint where `403` originates.** If the token passed CSRF, inspect authentication, authorization, or downstream filters.

Temporary logging can be enabled in development:

```properties
logging.level.org.springframework.security.web.FilterChainProxy=DEBUG
logging.level.org.springframework.security.web.csrf=TRACE
```

Never copy real tokens or session cookies into shared logs, public tickets, or screenshots. When investigating, usually noting **whether cookies/headers are present or missing, session state, and which filter rejected** is sufficient. Avoid leaving verbose diagnostic logging enabled in production.

## 14. Security Mistakes to Avoid

| Pitfall | Issue | Better Approach |
| --- | --- | --- |
| Checking only that the `XSRF-TOKEN` cookie is present | Browser sends cookies automatically; does not prove intentional action | Require the token in header/form and let `CsrfFilter` verify it |
| Sending `JSESSIONID` in `X-XSRF-TOKEN` | Confuses session ID with CSRF token | Obtain the token from the repository's proper source |
| Disabling CSRF on seeing `403` | Drops protection for requests using auto-sent credentials | Inspect cookie, header, handler, and chain first |
| Always setting `Domain=.example.com` | Expands cookie manipulation surface across subdomains | Prefer host-only cookies and secure subdomains |
| Setting CORS `*` with credentials | Invalid under credentialed CORS rules; widens trust if misconfigured | Explicitly list trusted origins |
| Exposing all cookies to JavaScript | Leaks authentication cookies under XSS | Consider `HttpOnly=false` only for the needed CSRF cookie |
| Reusing an old raw token after login/logout | Token may have been cleared or rotated | Bootstrap/refresh token along the authentication lifecycle |
| Treating `SameSite` as sufficient to eliminate CSRF | Same-site/cross-origin scenarios and cookie injection remain | Combine tokens, cookie scoping, and other defense layers |
| Assuming `CookieCsrfTokenRepository` binds to the session itself | Double-submit cookie does not prove session identity by itself | Evaluate threat model; consider session-bound patterns when needed |
| Testing `.with(csrf())` and concluding cookies work | Helper does not simulate full browser cookie cycle | Test `Set-Cookie` → request cookie → header and real browsers |

### Integration with Other HTTP Defense Layers

`CookieCsrfTokenRepository` **does not replace** session management, authentication, or authorization. CORS controls which JavaScript origins may interact cross-origin; CSP and XSS defenses restrict malicious scripts that could abuse tokens; HSTS, HTTPS, and `Secure` protect the transport channel; the HTTP firewall rejects certain malformed requests. Cookie `SameSite` helps curb some cross-site cookie transmissions. These layers work together to protect the application, each addressing a specific threat.

When implementing **Reactive/WebFlux**, do not use Servlet's `CookieCsrfTokenRepository`; use `ServerCsrfTokenRepository` and the APIs designed for `ServerWebExchange`. The cookie–header concepts and threat model still apply, but the API signatures and token coordination differ.

## 15. Knowledge Self-Check

1. Why is the browser automatically sending the `XSRF-TOKEN` cookie insufficient for a `POST` request to pass the CSRF check?
2. Which cookie, header, and form parameter names does `CookieCsrfTokenRepository` use by default? Which component reads the header sent by the client?
3. How do `generateToken()`, `saveToken()`, and `loadToken()` differ? When calling `saveToken(null, ...)`, does the server affect the incoming request or the response?
4. In modern Spring Security, why can an SPA that reads a token from a cookie and sends a matching header value still get `403`?
5. When should you use `withHttpOnlyFalse()`? Should you also disable `HttpOnly` on the login cookie?
6. An SPA running on `app.example.com` calls an API at `api.example.com`. Why might JavaScript be unable to read the cookie issued by the API?
7. Why can setting a broad `Domain` on the token cookie increase cookie injection risk?
8. After login/logout, how should tokens be checked and refreshed so unsafe requests do not use stale tokens?
9. How do repository unit tests and MockMvc cookie–header tests verify two different aspects?
10. If a `POST` returns `403`, how do you distinguish a missing token error, a raw/masked mismatch, a CORS error, and an authorization error?

**Remember:** In Spring Security Servlet, **`CookieCsrfTokenRepository` issues and reads the token from the `XSRF-TOKEN` cookie, while the client explicitly returns the token via `X-XSRF-TOKEN` or `_csrf`**. The repository manages the expected token, the request handler resolves the token representation, and `CsrfFilter` verifies the request. Proper configuration must simultaneously account for cookie attributes, raw/masked tokens, CORS, login/logout lifecycle, and double-submit cookie risks.
