# Distinguishing session cookies, CSRF cookies, and application cookies

> **Chapter:** Sessions and cookies  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — applying Spring Security's HTTP/browser defense layers, from CSRF, CORS, security headers, CSP, and HSTS to HTTP firewall and session protection.  
> **Scope:** Spring Security **Servlet** and **Reactive WebFlux**, Spring Boot/Spring Session, browsers, SPAs, and server-rendered applications.  
> **Objective:** Distinguish **session cookies**, **CSRF cookies**, and **application cookies** by function, contained value, how Spring manages them, flags, lifecycle, and impact if leaked/tampered; configure, test, and diagnose each type independently.

A single response can carry all three simultaneously:

```http
HTTP/1.1 200 OK
Set-Cookie: __Host-SESSION=opaque-session-id; Path=/; Secure; HttpOnly; SameSite=Lax
Set-Cookie: XSRF-TOKEN=opaque-csrf-token; Path=/; Secure; SameSite=Lax
Set-Cookie: UI_THEME=dark; Path=/; Secure; SameSite=Lax; Max-Age=2592000
Cache-Control: no-store
```

These three cookies **serve completely different roles**. Never confuse a **session ID** (credential for the server to locate authentication state), a **CSRF token** (anti-forgery proof managed by the repository/request handler), and **application data** (such as a UI preference).

In particular, the header block above is just **one sample configuration**. Under Spring Security's default configuration, CSRF tokens are normally stored **inside the session**, so the browser **does not necessarily** receive an `XSRF-TOKEN` cookie. That cookie appears only when you select a cookie-backed repository or another cookie-based CSRF mechanism.

## 1. Three cookie types: quick comparison table

| Criterion | **Session cookie** | **CSRF cookie** | **Application cookie** |
| --- | --- | --- | --- |
| Purpose | Enables server session lookup, including `SecurityContext`/`Authentication` once logged in. | Helps prove an unsafe request carries a valid CSRF token. | Stores UI preferences, consent notices, guest cart markers, etc. per business rules. |
| Common names | `JSESSIONID` (Servlet container), `SESSION` (Spring Session/WebFlux), custom `__Host-SESSION`. | `XSRF-TOKEN` when using a CSRF cookie; **no separate cookie** when stored in session. | `UI_THEME`, `LOCALE`, `CONSENT_CHOICE`, or app-defined names. |
| Typical value | **Opaque, unguessable** session identifier; never a plaintext password, role, or user record. | Random token issued by the CSRF repository; not the session ID. | Allowlisted value (e.g., `dark`/`light`) or safe reference; avoid PII/secrets. |
| Managing system | Servlet container/Spring Session/`WebSessionIdResolver` + session store. | `CsrfTokenRepository` or `ServerCsrfTokenRepository` + request handler/filter. | Controllers/domain services and dedicated cookie writers per business logic. |
| Proves login on its own? | **No**: server must still load the session and valid `Authentication`. | **No**: token is not a user credential. | **No**: app preferences/cookies grant zero privileges. |
| `Secure` on HTTPS | **Mandatory in production policy**. | Enable if emitting a CSRF cookie. | Recommended on, especially if affecting security/consent. |
| `HttpOnly` | **On**: JavaScript does not need to read the ID. | On if JS need not read it; **turn off solely for the CSRF cookie** when an SPA pattern requires it. | Depends on whether JS needs to read it; never put sensitive data in a JS-readable cookie. |
| `SameSite` | `Lax`/`Strict` per login UX; `None; Secure` only when cross-site is required. | Must fit the token/cookie flow; never replaces CSRF checking. | Choose per scope and browser needs; never widen system-wide needlessly. |
| Lifecycle | Can rotate on login, expire/invalidate on logout, time out on server. | May clear/regenerate on login/logout and session changes; client must refresh. | Follows business/consent lifetime; overwritten/deleted independently. |
| Impact if leaked | **Session hijacking risk** if server still recognizes the ID. | Can weaken CSRF protection under certain conditions, especially paired with XSS/cookie injection. | Leaks preferences or personal data; can alter logic if backend trusts the value. |

**Important rule:** a cookie's name does not grant its role. A cookie named `SESSION` is not recognized by Spring Security if the system uses `JSESSIONID`; a cookie named `XSRF-TOKEN` does not protect POSTs unless **the CSRF filter/repository/handler is wired**; a cookie `ROLE=ADMIN` is just client-supplied input and **can never** be treated as user privileges.

## 2. Browsers store cookies; the server decides their meaning

The server emits the **`Set-Cookie` response header**; the browser decides when to attach cookies to requests based on `Domain`/`Path`, `Secure`, `SameSite`, expiry, partitioning, and browser policy:

```mermaid
flowchart TD
    A["Server sends Set-Cookie: SESSION, XSRF-TOKEN, UI_THEME"] --> B["Browser stores by name/domain/path/flags/expiry"]
    B --> C["Browser calls POST /profile"]
    C --> D["Cookie header may carry matching name=value pairs"]
    D --> E["Spring Security loads session ID and Authentication"]
    D --> F["CSRF filter loads expected token from repository"]
    C --> G["CSRF token is sent SEPARATELY in header/form"]
    F --> H{"Does expected token match actual token in header/form?"}
    G --> H
    H -- "No" --> I["403 CSRF denied"]
    H -- "Yes" --> J["Authorization + domain service"]
    E --> J
    D --> K["App reads UI_THEME yet revalidates it"]
```

On requests, browsers typically send only:

```http
POST /profile HTTP/1.1
Host: app.example.test
Cookie: __Host-SESSION=opaque-session-id; XSRF-TOKEN=opaque-csrf-token; UI_THEME=dark
X-XSRF-TOKEN: opaque-csrf-token
Content-Type: application/json

{"displayName":"An"}
```

**The `Cookie` section and `X-XSRF-TOKEN` header are two separate places** even if in a double-submit pattern they hold matching values. The browser **automatically** attaches cookies per policy, yet **never generates the CSRF header** from a cookie. SPA JavaScript or an HTML form must supply the token explicitly. That is the basis for distinguishing CSRF tokens from session credentials.

Never log raw requests in environments with real data: both `Cookie` and `X-XSRF-TOKEN` can contain sensitive information. Values in examples are placeholders.

### 2.1. `Set-Cookie` is not readable by ordinary JavaScript

`Set-Cookie` is a **forbidden response header** for normal frontend JavaScript: `fetch(...).headers.get("Set-Cookie")` cannot be used to extract session cookies. `document.cookie` also **cannot see `HttpOnly` cookies**, yet the browser **still sends** `HttpOnly` cookies automatically on eligible requests.

Never disable `HttpOnly` on the session cookie just so React/Vue/Angular "stays logged in": the right approach is configuring cookie scope, CSRF tokens, `credentials` on `fetch`, and CORS when cross-origin.

### 2.2. Same-site does not mean same-origin

`https://app.example.test` and `https://api.example.test` are **cross-origin** yet normally **same-site**. A host-only cookie set by `app.example.test` is **not** sent to sibling `api.example.test`; the API can issue its own host-only session cookie. `Domain=example.test` exposes credentials to subdomains and does not automatically create SSO.

`SameSite=Lax` curbs many cross-site requests, yet **never** replaces CSRF tokens; cookies with `SameSite=None; Secure` can still be blocked by third-party policies. CORS and `Domain`/`Path` remain separate conditions. This applies to **all three cookie types**.

## 3. Session cookies: a lookup key, not a user profile

In stateful Spring Security apps, the session cookie typically carries **an opaque ID**. The server uses the ID to look up the session in container memory, Redis/JDBC, or a `WebSession` store; `SecurityContext` can be saved and restored from it per the security chain.

```mermaid
sequenceDiagram
    participant B as Browser
    participant S as Spring Security
    participant Store as Session Store
    B->>S: GET /login
    S->>Store: Create anonymous session A if needed for CSRF/request cache
    S-->>B: Set-Cookie SESSION=A
    B->>S: POST /login + SESSION=A + CSRF + credentials
    S->>S: Authenticate
    S->>Store: Rotate session ID A -> B and save SecurityContext
    S-->>B: Set-Cookie SESSION=B
    B->>S: GET /account + SESSION=B
    S->>Store: Look up session B and restore Authentication
    S-->>B: 200 with user privileges
```

If the initial GET needs no session and a deferred CSRF token has not been consumed, **A may not exist yet**, so seeing no cookie before login is not automatically wrong. Do not assume every GET creates a session.

### 3.1. Servlet: `JSESSIONID`, `SESSION`, and Spring Session

- **Default Servlet containers** typically use `JSESSIONID` in Spring MVC/Servlet.
- When **Spring Session** replaces container session management (Redis/JDBC), `DefaultCookieSerializer` defaults to `SESSION` unless reconfigured.
- The cookie writer is normally the **Servlet container or Spring Session writer**, not `CsrfFilter`.
- `HttpSession` holds application attributes alongside internal state; the session ID is just a lookup key governed by verification checks.
- Spring Security's `ChangeSessionIdAuthenticationStrategy`/session fixation strategy protects the ID on login per the authentication mechanism. Never disable it just because the app needs to keep a guest cart.

**Do not assume Spring Security enables Spring Session automatically.** If Spring Session is not installed, declaring a standalone `DefaultCookieSerializer` bean will not necessarily affect how `JSESSIONID` is emitted.

### 3.2. Reactive: `WebSession` and the `SESSION` cookie

In WebFlux, `WebSession` replaces `HttpSession`. `CookieWebSessionIdResolver` defaults to the cookie name `SESSION`; configuring a `WebSessionIdResolver` can change its name and flags.

With `WebSessionServerSecurityContextRepository`, saving `SecurityContext` rotates the `WebSession` ID to mitigate fixation; never replace that mechanism with blocking operations or assume identical Servlet APIs. `WebSession.changeSessionId()` rotates the ID of the same session **without deleting application attributes**.

A `Mono<WebSession>` executes only when subscribed inside the **reactive pipeline**; never call `block()` on the Reactor Netty event loop or manually call `subscribe()` in a controller.

### 3.3. A session ID is neither a JWT nor a user ID

```text
SESSION=3f...         -> merely an opaque key; the server must look it up.
userId=alice          -> business identifier; never use as a session ID.
JWT=eyJ...            -> structured token verified via signature/claims.
```

A session cookie **could** carry another token in custom architectures, yet these three constructs do not swap roles automatically. In the **standard stateful Spring Security pattern**, the session ID is not a role-bearing JWT. Never store passwords, `ROLE_ADMIN` flags, third-party access tokens, or plaintext customer data in session cookies.

### 3.4. Four indispensable safeguards

1. **`Secure` + HTTPS/HSTS**: session cookies must never travel over plain HTTP. With reverse-proxy TLS termination, verify actual `Set-Cookie` headers at the edge.
2. **`HttpOnly`**: blocks JavaScript from reading the session ID via ordinary APIs; XSS remains dangerous because scripts can still **issue requests with the active session**.
3. **`SameSite` and narrow scope**: pick `Lax`/`Strict` per login UX; host-only `Domain` whenever possible; consistent `Path`. `__Host-SESSION` requires HTTPS, `Secure`, `Path=/`, and **no `Domain`**.
4. **Server lifecycle**: rotate session ID on login, bound idle/absolute timeouts, destroy state on logout, and deny privileges to old IDs.

`Max-Age` on the browser cookie is not the server session timeout. Browsers can hold an old cookie after a Redis session expires by TTL: the server must treat that ID as **unauthenticated**.

## 4. CSRF tokens can live in the session without any CSRF cookie

**CSRF protection is enabled by default** for unsafe HTTP methods in Spring Security Servlet and Reactive. However, where the **expected CSRF token** is stored depends on the repository:

| Stack | Default repository | Where is expected token stored? | Must the browser have an `XSRF-TOKEN` cookie? |
| --- | --- | --- | --- |
| **Servlet** | `HttpSessionCsrfTokenRepository` | `HttpSession` (same session state, distinct token from the ID). | **No** |
| **Reactive WebFlux** | `WebSessionServerCsrfTokenRepository` | `WebSession`. | **No** |
| Optional Servlet | `CookieCsrfTokenRepository` | `XSRF-TOKEN` cookie. | **Yes**, once token is loaded/generated/saved |
| Optional Reactive | `CookieServerCsrfTokenRepository` | `XSRF-TOKEN` cookie. | **Yes**, once token is loaded/generated/saved |
| Custom | Custom `CsrfTokenRepository`/`ServerCsrfTokenRepository` | Implementation-dependent; requires threat modeling. | Cannot be inferred from config name alone |

**Default** example:

```mermaid
flowchart LR
    B["Browser: Cookie SESSION=A"] --> R["Request POST /settings"]
    R --> S["Spring Security"]
    S --> H["Expected CSRF token in HttpSession/WebSession A"]
    R --> T["Submitted token from form or X-CSRF-TOKEN"]
    H --> C{"Tokens match?"}
    T --> C
    C -- "No" --> D["403"]
    C -- "Yes" --> E["Check authorization then process"]
```

In this model, **the browser only needs the session cookie for the server to locate the expected token**, while the client must obtain and submit the CSRF token via a form field or header. There is no reason to expect an independent `XSRF-TOKEN` cookie.

### 4.1. Expected token vs. actual/submitted token

Spring Security's CSRF filter validates an unsafe request by:

1. Generating/loading the **expected token** via the repository.
2. Reading the **submitted token** from a header or form parameter via `CsrfTokenRequestHandler`/`ServerCsrfTokenRequestHandler`.
3. Comparing per the handler's mechanism (which may decode an XOR-masked token).
4. Missing or invalid token → returns an error (typically `403 Forbidden`).

**Merely having the browser send an `XSRF-TOKEN` cookie is not enough.** A CSRF attack also relies on the browser **automatically sending cookies**. The goal is forcing the client to supply a token **in another location** that forged cross-site requests cannot arbitrarily supply or read under the same-origin policy.

### 4.2. Two patterns for issuing and submitting tokens

**Pattern A — Synchronizer token, stored in the session:**

```text
Server: expected token T inside HttpSession/WebSession A.
Browser: sends SESSION=A to backend.
Server-rendered page or GET /csrf: gives client token to submit.
POST /profile: Cookie SESSION=A + header X-CSRF-TOKEN:T.
Server: compares against expected T in session A.
```

**Pattern B — CSRF cookie (double-submit style supported by repository):**

```text
Server: Set-Cookie XSRF-TOKEN=T (distinct from session cookie).
Browser: sends XSRF-TOKEN=T per scope; SPA reads it if cookie allows JS reading.
SPA: explicitly attaches header X-XSRF-TOKEN:T on unsafe requests.
Server: repository reads expected T from cookie and handler reads actual T from header.
Server: validates match via Spring Security CSRF filter.
```

Pattern B requires evaluating **subdomain cookie injection, XSS, origin scope, and binding tokens to the session**. For homegrown double-submit implementations, OWASP recommends **signed double-submit tokens bound to the session** rather than naive string comparison; never roll your own repository without threat modeling. `CookieCsrfTokenRepository`/`CookieServerCsrfTokenRepository` must be used according to your Spring version's exact API behavior and constraints.

## 5. A CSRF token is not an authentication cookie

A valid CSRF token **does not mean** the sender is logged in or authorized. For example:

```http
POST /admin/delete-user HTTP/1.1
Cookie: XSRF-TOKEN=opaque-csrf-token
X-XSRF-TOKEN: opaque-csrf-token

id=42
```

This request **does not gain admin access** simply because the CSRF token matches. Spring Security still enforces **Authentication** and **Authorization** on the endpoint. CSRF prevents *request forgery*; it never replaces verifying identity or roles.

Conversely, a valid admin session **does not exempt CSRF checking** when requests rely on cookies that browsers can automatically attach in a forgery scenario.

### 5.1. Login CSRF example

An attacker can try to force a victim's browser to **log into an attacker-controlled account**, confusing purchase history or leaking data the victim subsequently enters. This is **login CSRF**, even though the victim held no authenticated session before the POST.

That is why `POST /login` remains CSRF-protected by default even when `GET /login` has `permitAll()`. **`permitAll()` does not bypass `CsrfFilter` or `CsrfWebFilter`.**

### 5.2. CSRF token lifetime

CSRF tokens can:

- Be created **lazily/deferred** when a view/endpoint first reads the token; not every GET emits a cookie or initializes a session.
- Be **cleared/rotated** on certain authentication/login/logout events (especially Servlet `CsrfAuthenticationStrategy`/`CsrfLogoutHandler`).
- Be lost when the session store expires if the repository stores tokens in `HttpSession`/`WebSession`.
- Produce a different rendered string per request due to **XOR masking/BREACH protection** even when the raw expected token has not changed.

If an SPA holds an old pre-login token and immediately POSTs after login, it may get `403`. **Never disable CSRF to solve it**; provide a way to refresh the token matching your application version's repository/request handler.

## 6. Application cookies: convenience data, not a security source of truth

Application cookies may store:

| Hypothetical cookie | Example value | Should it decide privileges or financial values? | Guidance |
| --- | --- | --- | --- |
| `UI_THEME` | `dark` or `light` | **No** | Allowlist; JS may read when UI needs it. |
| `UI_LOCALE` | `vi`, `en` | **No** | Allowlist and bound length. |
| `COOKIE_CONSENT` | Consent version/choices code | **Never rely on as sole legal audit proof** | Verify consent requirements and policy versioning. |
| `EXPERIMENT_GROUP` | `A`/`B` | **No** | Never use to bypass authorization; watch tracking/privacy impact. |
| `LAST_VIEWED_CATEGORY` | `books` | **No** | Keep free of sensitive PII; apply retention limits. |
| `GUEST_CART_ID` | Opaque reference | **Never treat input as proof of ownership** | If bearer-capable, guard like a credential or hold in server-side session. |
| `DISCOUNT_PERCENT` | `90` | **Absolutely not** | Compute pricing/discounts from the database and business rules. |
| `ROLE` / `IS_ADMIN` | `true` | **Absolutely not** | Server reads privileges from Authentication/authorization stores. |

**Browsers/clients can modify application cookies** via DevTools, extensions, or crafted HTTP requests. Even for `HttpOnly` cookies, users controlling an HTTP client or a subdomain within scope can send arbitrary values. Therefore: **data arriving from cookies is untrusted input**.

### 6.1. Application cookies are not a database

Never use cookies to store:

- Passwords, API keys, provider refresh tokens, OTPs, recovery codes, readable OAuth `state`, or sensitive identifiers.
- Addresses, payment details, health records, or private content exposed to JavaScript/browser storage.
- Access permissions, discounts, or prices that the server fails to recompute.
- Unbounded object serialization, unvalidated JSON, or indefinite state.

Cookies have bounded size (typically only a few KiB each) and are sent repeatedly on **every matching request**, inflating headers/bandwidth and risking proxy/server header-size limits. Store large data in backend storage, never "compressed JSON" stuffed into session cookies.

### 6.2. Validating application cookies

A simple policy:

```text
UI_THEME:
  allowed = {"light", "dark", "system"}
  default = "system"
  max-age = 30 days
  Secure = true on HTTPS production
  SameSite = Lax
  HttpOnly = false only if JavaScript genuinely needs to read it
  Domain = omitted (host-only)
  Path = /
```

If a cookie carries **a security decision or tamper-sensitive data**, store that decision **server-side** or use a token **signed/integrity-protected** per a threat model with key rotation; **signing a cookie does not replace authorization**, nor does it encrypt data (an HMAC signature prevents tampering, not reading plaintext).

## 7. Choosing `Secure`, `HttpOnly`, `SameSite`, `Domain`, `Path` per type

Cookie policies must match **purpose and usage**, not a blind "set every cookie identically" rule:

| Attribute | Session cookie | CSRF cookie | Application cookie |
| --- | --- | --- | --- |
| `Secure` | **On** over HTTPS; HSTS complements it. | **On** if emitted as a cookie. | Recommended on over HTTPS; mandatory if data needs protection. |
| `HttpOnly` | **On**. | **On** when JS need not read it; **off solely** when an SPA must read `XSRF-TOKEN` to send headers. | On unless UI genuinely needs JS access; never store secrets/roles. |
| `SameSite` | `Lax` generally balances form login/OIDC GETs; `Strict`/`None` per real flow. | `Lax`/`Strict` or `None; Secure` per SPA/cross-site needs; still requires token validation. | `Lax` usually suffices; `None` only for tested embedded/cross-site cases. |
| `Domain` | Prefer **omitted → host-only**. | Scoped sufficiently for frontend fetch/submit; avoid broad Domain without threat review. | Host-only; do not leak preferences/consent across subdomains needlessly. |
| `Path` | Covers login, protected APIs, logout, callbacks; usually `/` on a dedicated app host. | Covers JS token retrieval and POST endpoints; deletion must match scope. | Narrow per feature or `/` for site-wide UI. |
| `Max-Age`/`Expires` | Distinguish browser cookie lifetime from server session TTL; session cookies usually short-lived. | Follows token lifecycle, often tied to session/login/logout; never pin longer than policy. | Follows user choice/consent with revocation and retention. |
| Prefix | `__Host-SESSION` when root path/host-only/HTTPS fit. | Use `__Host-` only when ensuring `Path=/` and no `Domain`; default `XSRF-TOKEN` has no prefix. | Use unique names; prefixes can help where applicable without replacing validation. |

### 7.1. `__Host-` cookies cannot be used for arbitrary Paths

`__Host-` requires **HTTPS, `Secure`, `Path=/`, and no `Domain`** in supporting browsers. An application cookie scoped only to `Path=/admin` **cannot** carry the `__Host-` prefix while keeping `Path=/admin`. Never break prefix rules for context-path convenience; pick names and scopes that fit the architecture.

### 7.2. CORS is not cookie scope

An SPA at `https://app.example.test` calling `https://api.example.test`:

- CORS governs **JavaScript reading cross-origin responses**.
- Browser cookie scope decides **whether cookies are sent to the API hostname/path**.
- `fetch(..., {credentials: "include"})` permits sending eligible credentials on cross-origin fetches; it **does not** bypass `SameSite`/third-party blocking.
- CSRF tokens from the repository must still be valid on unsafe requests.
- Host-only UI cookies set by `app` do not automatically travel to `api`; sometimes that is **exactly what you want**.

Never set `Domain=example.test` on session cookies merely to "fix CORS." Widening `Domain` means other subdomains can also receive credentials on matching requests.

## 8. Choosing architecture by application type

| Architecture | Session cookie | CSRF token | Application cookie | Guidance |
| --- | --- | --- | --- | --- |
| Spring MVC server-rendered forms | `JSESSIONID`/`SESSION` with `HttpOnly`. | Stored by default in `HttpSession`; forms submit `_csrf`. | App-managed theme/locale. | Keep defaults; avoid adding extra XSRF cookies unnecessarily. |
| Same-origin SPA, session auth | `HttpOnly` session cookie. | Obtain via `GET /csrf` or `XSRF-TOKEN` cookie if matching repo/handler configured. | JS-readable UI cookie if needed. | Refresh token on login/logout. |
| Same-site cross-origin SPA | API-issued `HttpOnly` cookie for API host. | Token/endpoint via allowlisted credentialed CORS. | App and API cookies have independent scopes. | No need to share session cookies across all subdomains. |
| BFF with OAuth2/OIDC | Browser holds only **first-party BFF session cookie**. | BFF verifies CSRF tokens on unsafe requests. | Preference cookies for UI. | Backend holds downstream OAuth tokens; never put refresh tokens in UI cookies. |
| Cross-site/iframe widget | May need `SameSite=None; Secure` or `Partitioned` depending on browsers. | CSRF tied to widget's cookie auth. | Widget cookies may be partitioned per site. | Do not assume third-party cookies are always sent. |
| Pure token API without cookie auth | No session cookie required. | Decide CSRF from threat model/credential transmission, not just the label "REST." | Never derive privileges from UI cookies. | Verify whether clients automatically attach any other credentials. |

**Note:** a JSON API still faces CSRF risk if the browser **automatically sends an authenticated session cookie**. "Not using HTML forms" is not a reason to disable CSRF. Conversely, for APIs accepting only bearer tokens explicitly placed by clients into `Authorization` and **using no cookies or auto-sent credentials**, the CSRF threat model differs; XSS, replay, authorization, and token-handling defenses still apply.

## 9. Spring Boot Servlet: configuring session cookies at the right layer

For Spring MVC/Servlet containers, Spring Boot supports `server.servlet.session.cookie.*`:

```yaml
# application.yml — production HTTPS, one host owns the whole app.
server:
  servlet:
    session:
      cookie:
        name: __Host-SESSION
        path: /
        secure: true
        http-only: true
        same-site: lax
      timeout: 30m
```

Meaning:

1. Session cookie `__Host-SESSION` has `Secure; HttpOnly`; no `Domain`; `Path=/`.
2. `SameSite=Lax` supports standard form login and top-level OAuth2 GET callbacks, yet does not replace CSRF.
3. `timeout: 30m` is **server session timeout**, **not `Max-Age=1800`** on the cookie. Browsers may still hold the ID after server state expires.
4. If using Spring Session, a custom `CookieSerializer` may be the actual cookie writer. Inspect `Set-Cookie` behind reverse proxies.

If a container/version does not yet support a desired flag, choose a compatible writer and test the **real headers** instead of assuming YAML suffices. On plain HTTP localhost, `Secure` cookies may not be sent; use an HTTPS test host rather than disabling `Secure` in production for a demo.

### 9.1. SecurityFilterChain keeping default session and CSRF

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ServletSessionAndCsrfSecurity {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login", "/csrf", "/public/**")
                    .permitAll()
                .requestMatchers("/admin/**").hasRole("ADMIN")
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .csrf(Customizer.withDefaults())
            .sessionManagement(session -> session
                .sessionFixation(fixation -> fixation.changeSessionId()))
            .build();
    }
}
```

**Important:** This example **does not** declare `CookieCsrfTokenRepository`. With Servlet defaults, the expected CSRF token lives **in `HttpSession`**. `CsrfFilter` protects POST/PUT/PATCH/DELETE and unsafe methods per matcher; no separate `XSRF-TOKEN` cookie exists unless the app emits one.

`permitAll` on `"/csrf"` simply lets the frontend fetch a token before logging in; it **does not** exempt `POST /login` or `POST /logout` from CSRF protection. `changeSessionId()` is session fixation protection, not a CSRF setting.

### 9.2. Controller returning a CSRF token to JavaScript (Servlet)

With the default `HttpSessionCsrfTokenRepository`, an app can expose a **GET** endpoint issuing tokens:

```java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

record CsrfView(String headerName, String parameterName, String token) {}

@RestController
class ServletCsrfViewController {

    @GetMapping("/csrf")
    ResponseEntity<CsrfView> csrf(HttpServletRequest request) {
        CsrfToken token = (CsrfToken) request.getAttribute(
            CsrfToken.class.getName());
        if (token == null) {
            throw new IllegalStateException(
                "CSRF token has not been exposed by the filter");
        }
        // Call getToken() to consume the lazily/deferred provided token.
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(new CsrfView(token.getHeaderName(),
                token.getParameterName(), token.getToken()));
    }
}
```

This endpoint emits only the **CSRF token**, **never** the session ID. Serve it over HTTPS, disable token caching, configure CORS if an SPA sits on another origin, and ensure the token aligns with the active repository. If the frontend sits on another site, **never configure wildcard CORS with credentials** allowing any origin to read tokens.

In Spring Security versions using XOR masking, `token.getToken()` supplied by the request handler is **the value to submit in forms/headers**, while the raw repository token may differ. Clients should neither "un-XOR" it manually nor store it indefinitely; submit the exact token provided by the handler and refresh when authentication/session lifecycle changes.

### 9.3. Server-rendered forms do not need a separate CSRF cookie

A form using the Spring Security CSRF token exposed on the request:

```html
<!-- JSP/Thymeleaf-like pseudo-template example, depending on view engine. -->
<form action="/profile" method="post">
  <input type="hidden"
         name="${_csrf.parameterName}"
         value="${_csrf.token}">
  <button type="submit">Save profile</button>
</form>
```

**This illustrates template variables**, not static HTML runnable without rendering: use real view-engine syntax (e.g., JSP EL `${...}`, Thymeleaf `th:action` with Spring integration) to populate the token and escape properly. The browser sends the session cookie automatically, while the `_csrf` field carries the **submitted token**. With SSR, `CookieCsrfTokenRepository` is usually unnecessary just to "have a token."

### 9.4. Why must GET /csrf return `no-store`?

If a token/response bound to a user's session is stored in a shared cache, it can leak the token or serve another user's token to the frontend. Token responses should:

- Include `Cache-Control: no-store`.
- Contain no session IDs or other credentials in the body.
- Never be fetchable from untrusted origins via wildcard CORS.
- Never be shared-cached by service workers or CDNs across users.
- Expire conceptually when session/token lifecycle changes so the frontend fetches a fresh one.

## 10. Servlet SPA: when using `CookieCsrfTokenRepository`

Spring Security provides `CookieCsrfTokenRepository` for SPA-style clients:

```java
import org.springframework.security.web.csrf.CookieCsrfTokenRepository;

// CSRF CONFIGURATION SNIPPET, integrated inside HttpSecurity:
.csrf(csrf -> csrf
    .csrfTokenRepository(CookieCsrfTokenRepository.withHttpOnlyFalse()))
```

By default, the repository emits `XSRF-TOKEN` and reads the actual token from `X-XSRF-TOKEN` or form parameter `_csrf`. `withHttpOnlyFalse()` turns only the **CSRF cookie** JS-readable for the Angular/SPA pattern; the session cookie **stays `HttpOnly`**.

### 10.1. Deliberately configuring CSRF cookie flags/scope

In Spring Security Servlet versions supporting `setCookieCustomizer(...)`:

```java
import org.springframework.security.web.csrf.CookieCsrfTokenRepository;

CookieCsrfTokenRepository csrfRepo =
    CookieCsrfTokenRepository.withHttpOnlyFalse();

csrfRepo.setCookieCustomizer(builder -> builder
    .path("/")
    .secure(true)
    .sameSite("Lax"));

// Wire csrfRepo into HttpSecurity:
// .csrf(csrf -> csrf.csrfTokenRepository(csrfRepo))
```

**Never set `HttpOnly=false` on `__Host-SESSION`.** Needing JS to read `XSRF-TOKEN` never justifies exposing the session ID to JavaScript. If a same-origin frontend does not need to read a cookie, keep the CSRF cookie `HttpOnly` and deliver tokens via HTML/endpoints.

### 10.2. Spring Security 6+ warning: raw cookies and the XOR handler

Since Spring Security 6, the default CSRF request handler includes **XOR/BREACH protection**, and tokens are **deferred** until accessed. If an SPA reads the **raw token from the `XSRF-TOKEN` cookie** and sends it in a header while the default handler expects a **masked token** there, requests can fail with `403`.

**Do not assume `withHttpOnlyFalse()` alone makes every SPA work automatically.** Configure a `CsrfTokenRequestHandler` supporting raw headers + masked forms, and ensure fresh tokens are materialized after authentication/logout. Newer Spring Security releases support specialized `csrf.spa()` configuration where available; on older lines, follow the official `SpaCsrfTokenRequestHandler` pattern rather than unconditionally disabling CSRF or BREACH protection.

```java
// Snippet ONLY when your project's SPRING SECURITY VERSION
// provides the CsrfConfigurer.spa() API; check Javadoc first:
// http.csrf(csrf -> csrf.spa());

// Never blindly combine two conflicting repository/handler snippets.
```

**Common login/logout issue:** `CsrfAuthenticationStrategy` and `CsrfLogoutHandler` can clear the old CSRF token; due to deferred loading, a new cookie **does not appear immediately** until the token is accessed. The SPA must refresh the token and attach the right header on the next unsafe request.

### 10.3. Sample JavaScript reading only the CSRF cookie, not the session

```javascript
function readCookie(name) {
  const prefix = name + "=";
  const part = document.cookie.split("; ")
    .find(value => value.startsWith(prefix));
  return part ? decodeURIComponent(part.slice(prefix.length)) : null;
}

async function saveProfile(profile) {
  // Works only if JS can see XSRF-TOKEN per domain/path,
  // HttpOnly=false, and the Spring request handler accepts raw headers.
  const csrf = readCookie("XSRF-TOKEN");
  if (!csrf) throw new Error("Missing CSRF token; fetch a fresh token");

  const response = await fetch("/profile", {
    method: "POST",
    credentials: "same-origin",
    headers: {
      "Content-Type": "application/json",
      "X-XSRF-TOKEN": csrf
    },
    body: JSON.stringify(profile)
  });
  if (!response.ok) throw new Error("Request failed");
}
```

**Prerequisite:** this code illustrates a **cookie-based CSRF repository with a raw-header-compatible handler**; do not copy it verbatim against the default `HttpSessionCsrfTokenRepository` where no `XSRF-TOKEN` cookie exists. Never write CSRF cookies manually via `document.cookie = ...`: tokens must be issued and verified by the server repository. JavaScript on an XSS-compromised origin can also read JS-readable CSRF cookies, so XSS/CSP defenses remain essential.

## 11. Application cookies on Servlet: create and validate with an allowlist

Example `UI_THEME` stores only a display preference. Use Spring Framework's `ResponseCookie`, and **never** turn cookies into a source of roles or pricing:

```java
import java.time.Duration;
import java.util.Set;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseCookie;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.CookieValue;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ThemePreferenceController {
    private static final Set<String> ALLOWED =
        Set.of("light", "dark", "system");

    @PostMapping("/preferences/theme")
    ResponseEntity<Void> saveTheme(@RequestParam String theme) {
        if (!ALLOWED.contains(theme)) {
            return ResponseEntity.badRequest().build();
        }
        var cookie = ResponseCookie.from("UI_THEME", theme)
            .path("/")
            .secure(true)
            .httpOnly(false) // Only if frontend JS must read the theme.
            .sameSite("Lax")
            .maxAge(Duration.ofDays(30))
            .build();

        return ResponseEntity.noContent()
            .header(HttpHeaders.SET_COOKIE, cookie.toString())
            .build();
    }

    @GetMapping("/preferences/theme")
    ResponseEntity<String> readTheme(
            @CookieValue(name = "UI_THEME", required = false)
            String candidate) {
        String theme = candidate != null && ALLOWED.contains(candidate)
            ? candidate : "system";
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(theme);
    }
}
```

`POST /preferences/theme` **still passes through the CSRF filter** if the application uses session cookie authentication; `permitAll` (if guests can change theme) does not skip CSRF. To run over plain HTTP localhost without HTTPS, use a separate test profile; production must keep cookies `Secure`.

In the code above, `CacheControl` keeps preference responses out of shared caches; zero `Authorization` relies on `UI_THEME`. When switching users/accounts, preference cookies may remain if domain policy permits, yet must never serve as data-ownership tokens.

### 11.1. If an application cookie must be readable by JavaScript

An `HttpOnly=false` cookie can be read by JS via `document.cookie`, yet is also more exposed under XSS. Restrict it to **low-sensitivity UI state** and always bound values. Consent carries separate legal/audit requirements rather than being an arbitrary client boolean.

### 11.2. Deleting application cookies with matching scope

```java
ResponseCookie expired = ResponseCookie.from("UI_THEME", "")
    .path("/")
    .secure(true)
    .sameSite("Lax")
    .maxAge(Duration.ZERO)
    .build();

// Add expired.toString() to the Set-Cookie response header.
```

Deletion must match **name, `Domain`/host-only, and `Path`**; deleting `Path=/` does not delete an older cookie at `Path=/app`. Never treat deleting a preference cookie as logging out a session.

## 12. Spring Session Servlet: one cookie writer for sessions, not CSRF/app

When Spring Session replaces container `HttpSession` (e.g., via Redis), `DefaultCookieSerializer` controls how the **session cookie** is emitted:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.web.http.CookieSerializer;
import org.springframework.session.web.http.DefaultCookieSerializer;

@Configuration
class SpringSessionCookieConfig {

    @Bean
    CookieSerializer cookieSerializer() {
        var serializer = new DefaultCookieSerializer();
        serializer.setCookieName("__Host-SESSION");
        serializer.setCookiePath("/");
        serializer.setUseSecureCookie(true);
        serializer.setUseHttpOnlyCookie(true);
        serializer.setSameSite("Lax");
        // Do not call setDomainName if the name has the __Host- prefix.
        return serializer;
    }
}
```

This bean configures **only** Spring Session's session cookie. It does not alter `XSRF-TOKEN` emitted by `CookieCsrfTokenRepository`, nor `UI_THEME` emitted by a controller. If an application combines a Spring Session serializer, Spring Boot Servlet session properties, and a cookie-rewriting proxy, identify the **final writer** via actual `Set-Cookie` headers to avoid same-named cookies with conflicting flags/Paths.

**Never call `setDomainNamePattern("(.+)")`** to reflect untrusted hosts into `Domain`: Spring Session warns to restrict patterns to valid domain characters to prevent HTTP response splitting/header injection. Sharing a broad `Domain` for session cookies requires explicit subdomain and SSO threat modeling.

## 13. Reactive WebFlux: `WebSession` and CSRF tokens are two separate layers

In WebFlux, session cookies are emitted via `CookieWebSessionIdResolver`/`WebSessionManager`. By default, CSRF is enforced by `CsrfWebFilter` with expected tokens stored in `WebSessionServerCsrfTokenRepository`. These are two **distinct** components:

```mermaid
flowchart LR
    Browser["Browser sends cookie SESSION=A"] --> Resolver["CookieWebSessionIdResolver"]
    Resolver --> WS["WebSession A"]
    WS --> Auth["WebSessionServerSecurityContextRepository"]
    WS --> Csrf["WebSessionServerCsrfTokenRepository"]
    CSRFHeader["X-CSRF-TOKEN header from client"] --> Filter["CsrfWebFilter"]
    Csrf --> Filter
    Auth --> Sec["Authenticated principal / authorization"]
    Filter --> Sec
```

The application uses `ServerHttpSecurity`, not Servlet `HttpSecurity`. Never import Servlet's `CookieCsrfTokenRepository` into WebFlux configuration; the counterpart is `CookieServerCsrfTokenRepository`.

### 13.1. Spring Boot Reactive session cookies

```yaml
# application.yml — production HTTPS for Reactive WebFlux.
server:
  reactive:
    session:
      cookie:
        name: __Host-SESSION
        path: /
        secure: true
        http-only: true
        same-site: lax
      timeout: 30m
```

`server.reactive.session.cookie.*` applies when your Spring Boot version supports it and the app actually runs the Reactive stack. Do not put `server.servlet.session.cookie.*` into WebFlux expecting it to take effect; if both Spring MVC and WebFlux sit on the classpath, verify the active web application type.

### 13.2. Configuring with `CookieWebSessionIdResolver`

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.server.session.CookieWebSessionIdResolver;
import org.springframework.web.server.session.WebSessionIdResolver;

@Configuration
class ReactiveSessionCookieConfig {

    @Bean
    WebSessionIdResolver webSessionIdResolver() {
        var resolver = new CookieWebSessionIdResolver();
        resolver.setCookieName("__Host-SESSION");
        resolver.addCookieInitializer(cookie -> cookie
            .path("/")
            .secure(true)
            .httpOnly(true)
            .sameSite("Lax"));
        return resolver;
    }
}
```

This is an **alternative** to Boot properties when customization is needed. Do not define two competing `WebSessionIdResolver` beans; verify the active writer via `Set-Cookie`. It **manages only the session cookie** — it does not change flags on CSRF cookies or `UI_THEME`.

### 13.3. SecurityWebFilterChain with default WebSession CSRF

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
class ReactiveSessionAndCsrfSecurity {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/login", "/csrf", "/public/**")
                    .permitAll()
                .pathMatchers("/admin/**").hasRole("ADMIN")
                .anyExchange().authenticated())
            .formLogin(Customizer.withDefaults())
            .csrf(Customizer.withDefaults())
            .build();
    }
}
```

**Default:** `WebSessionServerCsrfTokenRepository`; no separate `XSRF-TOKEN` cookie. `permitAll` on `"/csrf"` allows frontends to read tokens even before logging in, while unsafe requests still require a token. `formLogin` handles authentication, and the default `WebSessionServerSecurityContextRepository` saves context/rotates the session ID upon authentication. With a custom security context repository, test fixation protection separately.

### 13.4. Reactive `GET /csrf` endpoint must consume `Mono<CsrfToken>`

In WebFlux, `CsrfWebFilter` places **`Mono<CsrfToken>`** into `ServerWebExchange` attributes under `CsrfToken.class.getName()`. Return the publisher in the HTTP pipeline:

```java
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

record ReactiveCsrfView(
    String headerName, String parameterName, String token) {}

@RestController
class ReactiveCsrfViewController {

    @GetMapping("/csrf")
    Mono<ResponseEntity<ReactiveCsrfView>> csrf(
            ServerWebExchange exchange) {

        Mono<CsrfToken> tokenPublisher =
            exchange.getAttribute(CsrfToken.class.getName());

        if (tokenPublisher == null) {
            return Mono.error(new IllegalStateException(
                "CSRF publisher has not been exposed by the filter"));
        }

        return tokenPublisher.map(token -> ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(new ReactiveCsrfView(
                token.getHeaderName(),
                token.getParameterName(),
                token.getToken())));
    }
}
```

**Do not `block()`, do not manually `subscribe()`.** Consuming the publisher ensures the token/repository executes within the reactive pipeline; if you obtain the `Mono` and discard it, the code may neither load/save the expected token nor emit a session cookie.

With `XorServerCsrfTokenRequestAttributeHandler` from Spring Security 6+, rendered tokens may use XOR masking against BREACH. The frontend uses the token provided by the handler; never assume another cookie token is identical.

## 14. Reactive SPA choosing `CookieServerCsrfTokenRepository` when needed

WebFlux supports a repository writing expected CSRF tokens into `XSRF-TOKEN`:

```java
import org.springframework.security.web.server.csrf.CookieServerCsrfTokenRepository;

// Snippet inside ServerHttpSecurity, NOT Servlet HttpSecurity:
.csrf(csrf -> csrf.csrfTokenRepository(
    CookieServerCsrfTokenRepository.withHttpOnlyFalse()))
```

As in Servlet, `withHttpOnlyFalse()` lets JavaScript read the **CSRF cookie**, giving **no** reason to disable `HttpOnly` on the **WebSession cookie**.

### 14.1. Setting Reactive CSRF cookie flags

In Spring Security versions supporting `setCookieCustomizer(...)` (Reactive since 6.1 per Javadoc):

```java
import org.springframework.security.web.server.csrf.CookieServerCsrfTokenRepository;

var repository = CookieServerCsrfTokenRepository.withHttpOnlyFalse();
repository.setCookieCustomizer(builder -> builder
    .secure(true)
    .sameSite("Lax")
    .path("/"));

// Inside ServerHttpSecurity:
// .csrf(csrf -> csrf.csrfTokenRepository(repository))
```

**Never assume a raw token sent by an SPA in a header automatically matches the default XOR request handler in every version.** Spring Security 6+ includes `XorServerCsrfTokenRequestAttributeHandler`, so raw-cookie-to-header flows must pair with a compatible `ServerCsrfTokenRequestHandler` and token-refresh lifecycle. Check official SPA guidance for your exact version/BOM before deploying; never disable CSRF or BREACH protection just to make tests pass.

### 14.2. Storing in `WebSession` vs. cookie: two different paths

| Characteristic | `WebSessionServerCsrfTokenRepository` | `CookieServerCsrfTokenRepository` |
| --- | --- | --- |
| Expected token | Stored in `WebSession`. | Stored in `XSRF-TOKEN` cookie. |
| Separate CSRF cookie | **No** by default. | **Yes** once token is loaded/generated/saved. |
| Token deliverable via `GET /csrf` | **Yes**, consume `Mono<CsrfToken>`. | **Yes** when handler/repository are configured appropriately. |
| JS must read CSRF cookie | **No**, if fetching token from endpoint/view. | **Yes** in the `withHttpOnlyFalse()` pattern. |
| Needs authenticated session cookie | **Yes** in stateful/session-auth architectures. | May still be **present**, independent of CSRF cookie. |
| When `WebSession` expires | Expected token in session disappears; new token needed. | CSRF cookie has its own lifecycle; authentication session can still expire. |
| Impact of XOR masking | Must send view/header token matching handler. | Must reconcile raw cookie token vs. masked token where needed. |

Never treat an unexpired `XSRF-TOKEN` as a sign that the user is still logged in. When a session expires, the browser may still retain the CSRF cookie while the server has lost `Authentication`.

## 15. Application cookies on Reactive: never turn preferences into user identity

A WebFlux controller can also emit `UI_THEME` via `ResponseCookie` without touching `WebSession` or CSRF repositories:

```java
import java.time.Duration;
import java.util.Set;
import org.springframework.http.ResponseCookie;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.CookieValue;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@RestController
class ReactiveThemePreferenceController {
    private static final Set<String> ALLOWED =
        Set.of("light", "dark", "system");

    @PostMapping("/preferences/theme")
    Mono<ResponseEntity<Void>> saveTheme(
            @RequestParam String theme,
            ServerWebExchange exchange) {

        if (!ALLOWED.contains(theme)) {
            return Mono.just(ResponseEntity.badRequest().build());
        }
        ResponseCookie cookie = ResponseCookie.from("UI_THEME", theme)
            .path("/")
            .secure(true)
            .httpOnly(false)
            .sameSite("Lax")
            .maxAge(Duration.ofDays(30))
            .build();

        exchange.getResponse().addCookie(cookie);
        return Mono.just(ResponseEntity.noContent().build());
    }

    @GetMapping("/preferences/theme")
    Mono<String> readTheme(
            @CookieValue(name = "UI_THEME", required = false)
            String candidate) {
        String theme = candidate != null && ALLOWED.contains(candidate)
            ? candidate : "system";
        return Mono.just(theme);
    }
}
```

**The security chain still enforces CSRF on preference POSTs.** `@CookieValue` merely reads client input; `ALLOWED` rejects unapproved values. App cookies must never grant `ROLE_USER`/`ROLE_ADMIN` or order values. If JavaScript does not need to read the preference, keep `HttpOnly` enabled on that cookie.

## 16. Lifecycle management: login, logout, timeout, account switching

The three cookie types should not blindly "live and die" by a single rule. For example:

| Event | Session cookie | CSRF cookie | Application cookie |
| --- | --- | --- | --- |
| GET public page while logged out | May not create a session; no cookie yet. | Deferred token may not generate yet; repo acts only if view reads token. | Theme/locale may already exist. |
| GET login page with CSRF form | May create anonymous session A and `Set-Cookie`. | Expected token generated/loaded; with session repo **no XSRF cookie**. | May keep UI theme. |
| POST /login succeeds | Rotate A→B if session A existed; new `Authentication` saved. | Servlet normally clears old token on auth success; SPA needs a new token. | UI preferences may stay, yet owned data must be revalidated. |
| Valid POST /logout | Invalidate/clear `SecurityContext` per policy; expire cookie with matching scope. | Servlet normally clears old token; session repo may drop token with session. | Theme/locale may remain; **do not keep** app cookies holding old user data. |
| Redis/container/`WebSession` idle timeout | Browser ID may remain while server state disappears. | Session-stored token disappears; cookie repo has independent lifecycle. | Preferences may persist per `Max-Age`. |
| Changing `Domain`/`Path`/cookie name | Old cookie may remain in another scope. | Old CSRF cookie may persist separately; requires migration. | App cookies need cleanup per old scope. |
| User A logs out, then user B logs in | Never let old session grant privileges to B. | Client fetches token matching the new session. | Never carry A's cart/draft/transaction into B unverified. |

### 16.1. Why does "the cookie is still present" not prove the session is alive?

There are **two clocks**:

- Cookie `Max-Age`/`Expires` managed by the browser.
- Session idle timeout/absolute lifetime/invalidation managed by the server/session store.

When the cookie outlives the session TTL, the browser keeps sending `SESSION` yet Spring Security does not restore `Authentication`. If `XSRF-TOKEN` remains, it grants zero privileges either. If `UI_THEME` remains, it can still style the UI without logging anyone in.

### 16.2. Logout must clean the right things, not "delete every cookie"

Logout's goal is **revoking server-side `Authentication` and session state**, then expiring the session cookie matching the right name/`Domain`/`Path`. For CSRF, the token is cleared per framework/repository; the frontend refreshes when starting a new session. Benign app cookies like theme may stay depending on product and privacy policy.

If using `Clear-Site-Data: "cookies"`, understand its blast radius can extend beyond a single app/domain in supporting browsers; it does not replace logout handlers. **Never wipe all cookies** just to work around a CSRF error, as that can break SSO or consent state in related applications.

### 16.3. Never carry app cookies from user A to user B

Retaining `UI_THEME` is acceptable; carrying `CART_OWNER_ID`, `PENDING_PAYMENT_ID`, or a bearer guest cart ID into account B **must never** happen merely because the browser still held the cookie. Guest → authenticated transitions require a service verifying ownership/TTL, idempotent claims, and post-commit marker cleanup — never treating a cookie string as proof of ownership.

## 17. Threat model: substituting one cookie type for another

### 17.1. Session hijacking: leaking the session cookie

**Scenario:** XSS, a compromised user machine, unredacted HTTP logs, or proxies leak `SESSION`. An attacker replays that ID in an HTTP client to impersonate the session if the session store has not revoked it.

**Defenses:**

- HTTPS/TLS with `Secure` and `HttpOnly`; HSTS where deployment conditions allow.
- XSS defenses via encoding, CSP, and restricting third-party scripts.
- Random/opaque session IDs, rotated on authentication or privilege changes per policy.
- Idle/absolute timeouts, logout invalidation, anomaly detection/rate limiting as appropriate.
- Never log `Cookie`/`Set-Cookie` or capture raw IDs in CI.

**A CSRF token cannot save a compromised session:** an attacker holding a valid session can simply fetch a token endpoint or read state with an HTTP client. Never equate CSRF protection with session hijacking defense.

### 17.2. CSRF: browser automatically sends the session cookie

**Scenario:** User is logged into `bank.example.test` and visits another website that triggers `POST /transfer`. If the browser attaches the session cookie, the backend can be abused unless it verifies tokens/Origins.

**Defenses:** keep CSRF on unsafe methods; deliver tokens via views/endpoints or an appropriate cookie repo; require header/form parameters; keep GETs side-effect-free; use SameSite/Fetch Metadata as defense in depth.

With CSRF cookie patterns, the backend compares the token submitted in the **header/form** against the expected token from the repository. **Merely carrying the `XSRF-TOKEN` cookie in a request provides zero CSRF proof.**

### 17.3. Tampering: modifying application cookies to escalate privileges

**Scenario:**

```http
GET /admin/reports HTTP/1.1
Cookie: UI_THEME=dark; IS_ADMIN=true; DISCOUNT_PERCENT=99
```

**Expected outcome:** Spring Security enforces `Authentication` and roles from server configuration. Browser-sent `IS_ADMIN` or `DISCOUNT_PERCENT` **cannot** make a user an admin or alter prices. Business logic must always recompute prices/permissions from trusted databases/services.

To prevent tampering on an app cookie whose integrity the business must trust, use HMAC/AEAD per design; yet never use signed tokens to bypass authorization. If data must stay confidential, signing alone **does not hide plaintext**.

### 17.4. Subdomain cookie tossing and CSRF cookie injection

When a cookie has `Domain=example.test`, a compromised subdomain can emit cookies for the parent domain within browser rules. If the backend sees **two same-named cookies** or runs a custom double-submit check lacking validation, an attacker can cause cookie shadowing or manipulate the expected token.

**Defenses:** host-only cookies, `__Host-` prefix where suitable, avoiding duplicate cookie names, controlling subdomains, and signed/session-bound CSRF tokens per threat model. Never assume `SameSite=Strict` alone eliminates all same-site subdomain risks.

### 17.5. XSS affects each cookie type differently

| XSS action | Session with `HttpOnly` | JS-readable CSRF cookie | JS-readable UI cookie |
| --- | --- | --- | --- |
| `document.cookie` reads raw value | Cannot read session ID via standard API. | Can read token. | Can read and modify value. |
| Same-origin `fetch("/account")` | Browser **automatically sends** session cookie. | Browser may also send cookie; JS can set CSRF header. | May send preference cookie. |
| Reading allowed same-origin API responses | **Still possible.** `HttpOnly` does not stop XSS from acting within the session. | Grants no new roles, yet token can aid forged requests. | Can distort UI. |

Therefore, **enabling `HttpOnly` does not replace CSP, escaping, and XSS prevention**. It blocks one credential-exfiltration vector; it does not make a script-injected page trustworthy.

### 17.6. Cookies from crafted HTTP clients

An HTTP client like `curl` can freely send `Cookie: ROLE=ADMIN` regardless of browser `Domain`/`Path`/`HttpOnly`/`SameSite` policies. Servers must never trust app cookies merely because "the browser shouldn't have sent that." Cookie flags are primarily **browser constraints**, whereas the server needs independent validation and authorization.

## 18. Servlet unit tests and MockMvc: each cookie has its own responsibility

These tests assume Spring Security Test, an MVC app with `ServletSessionAndCsrfSecurity` and `ThemePreferenceController` from earlier sections, and test user `alice` with `USER` role.

### 18.1. Requiring a CSRF token for application-cookie POSTs

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.servlet.MockMvc;

import static org.hamcrest.Matchers.containsString;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class CookieResponsibilityMvcTest {

    @Autowired MockMvc mvc;

    @Test
    void preferencePostWithoutCsrfIsDenied() throws Exception {
        mvc.perform(post("/preferences/theme")
                .with(user("alice").roles("USER"))
                .param("theme", "dark"))
            .andExpect(status().isForbidden());
    }

    @Test
    void preferencePostWithCsrfSetsUiCookie() throws Exception {
        mvc.perform(post("/preferences/theme")
                .with(user("alice").roles("USER"))
                .with(csrf())
                .param("theme", "dark"))
            .andExpect(status().isNoContent())
            .andExpect(header().string(HttpHeaders.SET_COOKIE,
                containsString("UI_THEME=dark")))
            .andExpect(header().string(HttpHeaders.SET_COOKIE,
                containsString("SameSite=Lax")));
    }

    @Test
    void invalidThemeIsNotStored() throws Exception {
        mvc.perform(post("/preferences/theme")
                .with(user("alice").roles("USER"))
                .with(csrf())
                .param("theme", "super-admin"))
            .andExpect(status().isBadRequest());
    }
}
```

`with(user(...))` is used **only to simplify authentication in controller/CSRF tests**. It **does not** run real form login, so it proves neither session ID rotation nor cookie login/logout lifecycles. Dedicated integration tests are required for those goals.

### 18.2. `IS_ADMIN=true` cookie cannot grant a role

In the example security chain, `/admin/**` requires `ROLE_ADMIN`. A request from `alice` (`ROLE_USER`) cannot bypass that rule by forging cookies:

```java
import jakarta.servlet.http.Cookie;
import org.junit.jupiter.api.Test;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

// Test body inside CookieResponsibilityMvcTest, with MockMvc mvc.
@Test
void tamperedApplicationCookieCannotGrantAdminRole() throws Exception {
    mvc.perform(get("/admin/reports")
            .with(user("alice").roles("USER"))
            .cookie(new Cookie("IS_ADMIN", "true"),
                new Cookie("ROLE", "ADMIN")))
        .andExpect(status().isForbidden());
}
```

**This test does not need a real admin endpoint**, because Spring Security blocks the request before reaching the controller when `Authentication` exists without the required role. If custom filters read cookies to grant roles on `Authentication`, that is a **severe bug**; this test catches broken architecture.

### 18.3. GET /csrf reads token from session repository

```java
import org.junit.jupiter.api.Test;

import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

// Test body inside CookieResponsibilityMvcTest.
@Test
void csrfEndpointReturnsTokenWithoutSessionId() throws Exception {
    mvc.perform(get("/csrf"))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.token").isNotEmpty())
        .andExpect(jsonPath("$.headerName").isNotEmpty())
        .andExpect(header().string("Cache-Control",
            containsString("no-store")));
}
```

The JSON token is a **CSRF token**, not a session cookie. To ensure no ID leaks in the body, verify DTO `CsrfView` has only those three fields. Never log the raw response body of this endpoint in CI; tokens remain security-sensitive.

### 18.4. Testing cookie flags emitted by app writers

Standalone `ResponseCookie` test example:

```java
import java.time.Duration;
import org.junit.jupiter.api.Test;
import org.springframework.http.ResponseCookie;

import static org.junit.jupiter.api.Assertions.*;

class DistinctCookieFlagsTest {

    @Test
    void sessionAndPreferenceHaveDifferentHttpOnlyPolicy() {
        var session = ResponseCookie.from(
                "__Host-SESSION", "opaque-test-id")
            .secure(true).httpOnly(true).path("/")
            .sameSite("Lax").build();

        var preference = ResponseCookie.from("UI_THEME", "dark")
            .secure(true).httpOnly(false).path("/")
            .sameSite("Lax").maxAge(Duration.ofDays(30)).build();

        assertTrue(session.isHttpOnly());
        assertFalse(preference.isHttpOnly());
        assertNull(session.getDomain());
        assertEquals("/", session.getPath());
        assertTrue(session.isSecure() && preference.isSecure());
    }
}
```

**Limitation:** this test does not prove `JSESSIONID`/`__Host-SESSION` was emitted by the Servlet container or Spring Session. Verifying **real session cookies** requires running an embedded container/HTTP server and inspecting `Set-Cookie` on session-creating/rotating requests.

## 19. Reactive tests: StepVerifier, MockServerWebExchange, WebTestClient

### 19.1. Default repository stores tokens in WebSession without creating a CSRF cookie

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.security.web.server.csrf.WebSessionServerCsrfTokenRepository;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.*;

class ReactiveCsrfRepositoryDistinctionTest {

    @Test
    void webSessionRepositoryPersistsTokenInWebSession() {
        var repository = new WebSessionServerCsrfTokenRepository();
        var exchange = MockServerWebExchange.from(
            MockServerHttpRequest.get("https://app.example.test/csrf"));

        Mono<Boolean> verify = repository.generateToken(exchange)
            .flatMap(original ->
                repository.saveToken(exchange, original)
                    .then(repository.loadToken(exchange))
                    .map(loaded ->
                        loaded.getToken().equals(original.getToken())));

        StepVerifier.create(verify)
            .expectNext(true)
            .verifyComplete();

        // WebSession repo is not CookieServerCsrfTokenRepository.
        assertNull(exchange.getResponse().getCookies()
            .getFirst("XSRF-TOKEN"));
    }
}
```

This tests the repository directly, not the entire `CsrfWebFilter`; it confirms tokens are saved/loaded in the same exchange/session without emitting a separate CSRF cookie. It does not test XOR request handlers or whether the browser sends the session cookie on subsequent HTTP calls.

### 19.2. Cookie CSRF repository emits a separate `XSRF-TOKEN`

```java
import org.junit.jupiter.api.Test;
import org.springframework.http.ResponseCookie;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.security.web.server.csrf.CookieServerCsrfTokenRepository;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.*;

class ReactiveCookieCsrfRepositoryTest {

    @Test
    void cookieRepositoryCanPublishReadableCsrfCookie() {
        var repository =
            CookieServerCsrfTokenRepository.withHttpOnlyFalse();
        repository.setCookieCustomizer(builder -> builder
            .path("/")
            .secure(true)
            .sameSite("Lax"));

        var exchange = MockServerWebExchange.from(
            MockServerHttpRequest.get("https://app.example.test/csrf"));

        StepVerifier.create(repository.generateToken(exchange)
                .flatMap(token -> repository.saveToken(exchange, token)))
            .verifyComplete();

        ResponseCookie cookie = exchange.getResponse().getCookies()
            .getFirst("XSRF-TOKEN");

        assertNotNull(cookie);
        assertTrue(cookie.isSecure());
        assertFalse(cookie.isHttpOnly());
        assertEquals("Lax", cookie.getSameSite());
        assertEquals("/", cookie.getPath());
    }
}
```

This tests the **CSRF cookie writer** in Spring Security Reactive with `setCookieCustomizer`. It **does not** prove the request handler accepts raw tokens sent by an SPA, nor is it a session cookie test. Add real `WebTestClient` GET/POST tests and browser CSRF header checks.

### 19.3. WebTestClient: CSRF token required on POST

With an application context containing `ReactiveSessionAndCsrfSecurity` and `ReactiveThemePreferenceController`:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;

@SpringBootTest
@AutoConfigureWebTestClient
class ReactiveCookieResponsibilityTest {
    @Autowired WebTestClient client;

    @Test
    void preferencePostRequiresCsrfAndValidInput() {
        client.mutateWith(mockUser("alice"))
            .post().uri("/preferences/theme?theme=dark")
            .exchange()
            .expectStatus().isForbidden();

        client.mutateWith(mockUser("alice"))
            .mutateWith(csrf())
            .post().uri("/preferences/theme?theme=dark")
            .exchange()
            .expectStatus().isNoContent()
            .expectHeader().valueMatches("Set-Cookie",
                ".*UI_THEME=dark.*");

        client.mutateWith(mockUser("alice"))
            .mutateWith(csrf())
            .post().uri("/preferences/theme?theme=admin")
            .exchange()
            .expectStatus().isBadRequest();
    }
}
```

In Spring Security Test, `mutateWith(mockUser(...))` mocks `Authentication`, while `mutateWith(csrf())` supplies a test CSRF token. Manual client binding may require applying `springSecurity()`; with Boot auto-configuration, verify `WebFilterChainProxy` is active. **`mockUser` does not run form login**, so it does not verify session rotation or production cookie names.

### 19.4. Never use `WebTestClient` to prove browser cookie policy

`WebTestClient`/`MockMvc` can attach `Cookie` headers directly from test code without enforcing `SameSite`/third-party blocking like browsers. Separate tests into:

1. Unit/repository tests: does Spring write/read tokens in the right place?
2. HTTP integration: does `Set-Cookie` contain the right name/flags/path/`Domain`?
3. Browser E2E: is the session cookie sent, is `HttpOnly` hidden from JavaScript, and is CSRF submitted properly?
4. Security tests: requests with valid CSRF must **still** be rejected when missing `Authentication` or roles.

## 20. HTTP end-to-end and browser E2E: go beyond checking Set-Cookie strings

### 20.1. Observing real responses over HTTPS/proxies

With Servlet running embedded Tomcat/Jetty or WebFlux running a live server, step through:

```text
1. GET /login or GET /csrf:
   - May create session A and provide a CSRF token.
   - Do not expect XSRF-TOKEN when using the default session repository.

2. POST /login with cookie A + valid credentials + CSRF token:
   - Receive session B if session A existed before login.
   - Never print IDs A/B to CI.

3. GET /csrf with B:
   - Fetch fresh CSRF token for subsequent requests when needed.

4. POST /preferences/theme?theme=dark with B + CSRF:
   - 204, Set-Cookie UI_THEME=dark, does not alter session credential.

5. GET /admin/reports as ROLE_USER with cookie IS_ADMIN=true:
   - 403 or policy denial; grants zero privileges.

6. POST /logout with B + valid CSRF:
   - Revokes session/context B.
   - Replaying old B from an independent client holds no authenticated privileges.

7. GET /preferences/theme:
   - May still return dark, because UI cookies require no Authentication.
```

**Point to affirm:** the session cookie **does not have to appear on every response**. In Servlet it may emit when a session is created/rotated; in WebFlux `WebSession` must be started or store state. Never conclude "the browser blocked the cookie" if the response **never sent `Set-Cookie`**.

### 20.2. Verifying HTTP headers without leaking values

An HTTP test can parse `Set-Cookie` headers while **asserting only metadata**:

| Cookie | Minimum assertions |
| --- | --- |
| `__Host-SESSION` | `Secure`, `HttpOnly`, `SameSite=Lax`, `Path=/`, **no `Domain`**. |
| `XSRF-TOKEN` (only if cookie repository configured) | Name, `Secure`, `Path`, and `SameSite`; `HttpOnly=false` **only when JS must read it**. |
| `UI_THEME` | Allowlisted value, `Secure`, `SameSite`, `Path`, proper `Max-Age`. |
| Deletion cookie on logout | Matching name/`Domain`/`Path`, `Max-Age=0` or past `Expires`; server-side session state revoked. |

Never rely on checking **cookie name strings** on requests to conclude CSRF/authorization passed. Spring Security must process the repository token, `Authentication`, and per-route privileges.

### 20.3. Playwright E2E: JavaScript cannot see the session cookie yet still saves theme

TypeScript example for a **test app over HTTPS** having a login form with `Username`/`Password` labels, a `Sign in` button, and a post-login page:

```typescript
import { test, expect } from "@playwright/test";

test("session is HttpOnly, CSRF is submitted, UI cookie stays separate",
  async ({ browser }) => {
    const context = await browser.newContext();
    const page = await context.newPage();

    await page.goto("https://app.example.test/login");
    await page.getByLabel("Username").fill("alice");
    await page.getByLabel("Password").fill("test-password");
    await page.getByRole("button", { name: "Sign in" }).click();
    await expect(page).toHaveURL(/.*account.*/);

    // Do not leak document.cookie contents into test reports.
    const sessionReadable = await page.evaluate(() =>
      document.cookie.includes("__Host-SESSION="));
    expect(sessionReadable).toBe(false);

    // Inspect session cookie flags via the browser test API only;
    // never print cookie.value to logs.
    const sessionFlags = (await context.cookies(
      "https://app.example.test")).filter(c => c.name === "__Host-SESSION")
        .map(c => ({ httpOnly: c.httpOnly, secure: c.secure }));
    expect(sessionFlags).toEqual([{ httpOnly: true, secure: true }]);

    const csrf = await page.evaluate(async () => {
      const result = await fetch("/csrf", {
        credentials: "same-origin", cache: "no-store"
      });
      if (!result.ok) throw new Error("CSRF token unavailable");
      return await result.json();
    });

    // Token is sensitive; keep strictly inside test memory.
    const status = await page.evaluate(async (token) => {
      const response = await fetch("/preferences/theme?theme=dark", {
        method: "POST",
        credentials: "same-origin",
        headers: { [token.headerName]: token.token }
      });
      return response.status;
    }, csrf);
    expect(status).toBe(204);

    const themeVisible = await page.evaluate(() =>
      document.cookie.includes("UI_THEME=dark"));
    expect(themeVisible).toBe(true);

    await context.close();
  }
);
```

**This pattern assumes specific markup/redirects** and requires the test user, `/csrf`, and `/preferences/theme` from prior examples. Never use real customer credentials. If `@AutoConfigureWebTestClient`/`MockMvc` pass while Playwright fails, inspect browser cookie policies, HTTPS, login forms, session stores, CSRF token rendering/caching, and redirects.

Playwright's `context.cookies()` uses test-runner privileges to inspect `HttpOnly` cookie flags; **page JavaScript still cannot read that value**. Never log the whole cookie jar or dump tokens into assertion text, because test runners may print credentials on failure.

### 20.4. Testing that old session A lacks B's privileges

A complete session fixation scenario:

1. From client A, create an anonymous session and CSRF token.
2. Perform a real POST login; after authentication, capture new session ID B.
3. Send `GET /account` with B: valid `Authentication`.
4. From an **independent** client/cookie jar, send old ID A: **must not** carry B's `Authentication`.
5. Log out with B; retry old B: must not access private resources.

Tests may compare A/B **in memory**, without putting values into reports. If Servlet `changeSessionId()` or `WebSession` rotates the ID, remember **the same session object may keep application attributes**; never let that leak an old user's data into a new account.

### 20.5. Browser E2E differs from HTTP clients manually setting cookies

`curl -H "Cookie: ... "` and `MockMvc` can attach cookies manually without enforcing `SameSite`, `Secure`, `Domain`/`Path`, or partitioning like a browser. To test `SameSite=None` inside iframes or host-only cookies across subdomains, use real browsers (Chromium, Firefox, WebKit) and HTTPS test hosts. Running tests on `localhost` does not fully represent production cookie policies.

## 21. Regression test matrix: session, CSRF, and application cookies

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| C01 | Default Servlet opens GET /login with CSRF form | Expected token lives in `HttpSession`; no `XSRF-TOKEN` cookie emitted. |
| C02 | Default Reactive consumes `Mono<CsrfToken>` from `GET /csrf` | Expected token lives in `WebSession`; no `XSRF-TOKEN` emitted. |
| C03 | GET /csrf does not consume token/publisher | Token may not yet be generated/saved due to deferred behavior. |
| C04 | SPA GET /csrf and POST with valid header | CSRF filter accepts request if authentication/authorization also pass. |
| C05 | POST has session cookie without CSRF token | Spring Security blocks the unsafe request. |
| C06 | POST has XSRF cookie yet lacks header/form token | Auto-sent cookie is not treated as CSRF proof. |
| C07 | POST has CSRF token yet lacks `Authentication` | Cannot access protected resources. |
| C08 | POST has valid CSRF token yet insufficient role | Authorization denies it. |
| C09 | Unauthenticated POST /login with bad CSRF | Blocked by CSRF; no login occurs. |
| C10 | Valid POST /login with anonymous session A | Authentication succeeds; ID B differs from A when protection runs. |
| C11 | Request with old ID A after login | No longer carries B's `Authentication`. |
| C12 | Logout B then replay old cookie B | No longer authenticated; server invalidated it. |
| C13 | Servlet configured with `CookieCsrfTokenRepository` | Emits `XSRF-TOKEN` when token is accessed/saved. |
| C14 | Reactive configured with `CookieServerCsrfTokenRepository` | Emits `XSRF-TOKEN` when token is accessed/saved. |
| C15 | `withHttpOnlyFalse()` applied to CSRF cookie | `XSRF-TOKEN` cookie is JS-readable; session cookie stays `HttpOnly`. |
| C16 | SPA sends raw CSRF cookie on Spring Security 6+ | Handler supports raw headers/XOR masking; no format-mismatch 403. |
| C17 | Login succeeds then SPA uses old token | Client refreshes token if repository cleared/rotated it. |
| C18 | Session store expires while `XSRF-TOKEN` cookie remains | Never restores `Authentication` from the CSRF cookie. |
| C19 | Session store expires while browser session cookie remains | Server treats old ID as anonymous. |
| C20 | `UI_THEME=dark` cookie with allowlist | UI shows dark; does not replace Authentication/CSRF. |
| C21 | `UI_THEME=unknown`/missing cookie | App uses default without crashing. |
| C22 | `IS_ADMIN=true` or `ROLE=ADMIN` cookie | Does not grant `ROLE_ADMIN`. |
| C23 | `DISCOUNT_PERCENT=99` cookie | Final price recomputed by trusted domain service. |
| C24 | `__Host-SESSION` session cookie | HTTPS, `Secure`, `Path=/`, no `Domain`, `HttpOnly`. |
| C25 | `__Host-SESSION` cookie emitted with `Domain` | Prefix-supporting browsers reject it. |
| C26 | UI cookie `Path=/app`, logout deletes `Path=/` | Old cookie may linger; deletion needs matching scope. |
| C27 | Same-site cross-origin CORS with `credentials: "include"` | Cookie scope and CORS must align; POST still requires CSRF. |
| C28 | Browser blocks third-party cookies despite `SameSite=None` | Never weaken CSRF/authorization to compensate; choose alternative architecture. |
| C29 | Custom Spring Session serializer | Session `Set-Cookie` has right name/flags; does not alter CSRF/app cookies. |
| C30 | Custom WebFlux resolver | `WebSession` cookie has right name/flags; does not replace CSRF cookie repository. |
| C31 | Browser `document.cookie` after login | Cannot read `HttpOnly` session; can read JS-readable UI cookies. |
| C32 | Same-origin XSS calls API | `HttpOnly` does not stop the browser from sending cookies; requires XSS/CSP defense. |
| C33 | Delete `UI_THEME` while keeping `Authentication` | Preference cleared; session stays usable. |
| C34 | Account A logs out then B logs in in same browser | Never carry A's private data via app cookies or unverified guest markers. |
| C35 | Cross-site OAuth2 code GET callback | `Lax` session cookie can be sent on top-level GET if scope matches; verify `state`. |
| C36 | Cross-site OAuth2 `form_post` POST | Do not extrapolate from CSRF/app cookies; evaluate `SameSite=None; Secure` and protocol/CSRF integration separately. |

**No single test proves everything.** Split tests across: cookie writer flags → CSRF repository/request handler → Authentication/authorization → browser cookie-sending policy → session store/concurrency/logout.

## 22. Troubleshooting by cookie type

| Symptom | Signals to inspect | Resolution |
| --- | --- | --- |
| No `XSRF-TOKEN` visible yet CSRF is on | Is repository `HttpSessionCsrfTokenRepository`/`WebSessionServerCsrfTokenRepository`? | This can be the **correct default**; get tokens via forms or `GET /csrf`. |
| `SESSION` present yet POST gets 403 | Missing/stale CSRF token, XOR mismatch, or insufficient role | Distinguish CSRF `AccessDeniedHandler` from authorization; never disable CSRF. |
| `XSRF-TOKEN` present yet GET /me returns 401 | No session/authentication, expired session, wrong cookie scope | CSRF token is not a login credential; inspect session store. |
| `HttpOnly` cookie missing from `document.cookie` | Browser is protecting it properly | Keep `HttpOnly` enabled on session cookies. |
| Session cookie sent yet server stays unauthenticated | Session TTL expired, logged out, wrong context repository, ID rotation | Inspect server-side session/`SecurityContext`. |
| SPA reads raw CSRF cookie yet always gets 403 | XOR/BREACH handler lacks raw-header support, or token unrefreshed | Configure per Spring Security version; refresh token after login/logout. |
| New CSRF token does not appear right after login | Deferred loading; authentication strategy cleared token | Consume token via view/endpoint or version-appropriate SPA integration. |
| Modifying UI cookie to `ROLE_ADMIN` grants privileges | Backend trusted an unverified cookie | Critical bug: read privileges strictly from trusted `Authentication`/authorization stores. |
| Empty `UI_THEME` causes 500 | Missing null/allowlist validation | Apply default, bound values/length, test tampering. |
| Login loop behind reverse proxy | `Secure`/Path/Domain/SameSite mismatch with public URL, or session store error | Inspect `Set-Cookie` at browser and real request `Cookie`; trust forwarded headers. |
| Browser holds two same-named `SESSION` cookies | Differing cookie scopes, uncleaned migration | Use distinct names/scopes; expire exact `Domain`/`Path` to stop shadowing. |
| Renamed session cookie yet logout still deletes `JSESSIONID` | Logout deletion still references old name | Invalidate session server-side and expire actual cookie with matching scope. |
| `POST /preferences/theme` does not save cookie | Rejected with CSRF 403, unauthenticated request, or controller skipped | Check CSRF first, then `Set-Cookie` header and browser acceptance. |
| WebFlux `GET /csrf` has `Mono` yet returns empty response | Publisher discarded or unsubscribed in pipeline | Use `flatMap`/`map` and return the publisher; never `block()`. |
| Using `CookieCsrfTokenRepository` yet session still disappears on login | CSRF cookie and session cookie collided on name/flags, or bad session store | Separate repositories/writers; CSRF repos do not hold `Authentication`. |
| UI cookie set yet browser does not store it | Bad Domain/Path, `Secure` over HTTP, prefix, third-party policy | Inspect DevTools blocked reason; never alter CSRF filters blindly. |
| Browser sends cookie cross-site and server runs unintended POST | Missing CSRF/authorization or side-effecting GET | Keep CSRF, allowlist origins, fix unsafe methods; SameSite is only supplemental. |
| UI theme persists after logout | App cookies have an independent lifecycle | May be intentional; decide by UX/privacy, not a session leak. |

### 22.1. Short debugging decision tree

```mermaid
flowchart TD
    A["Request failed"] --> B{"Does request carry session cookie?"}
    B -- "No" --> C["Check Set-Cookie, Domain/Path/Secure/SameSite/browser policy"]
    B -- "Yes" --> D{"Did server load Authentication?"}
    D -- "No" --> E["Check session TTL/ID/context repository/logout"]
    D -- "Yes" --> F{"Unsafe request?"}
    F -- "No" --> G["Check authorization/domain rules"]
    F -- "Yes" --> H{"Submitted CSRF token matches repository/handler?"}
    H -- "No" --> I["403: token/header/form, XOR, lifecycle"]
    H -- "Yes" --> G
    A --> J["If only UI is wrong: validate application cookie separately"]
```

**Diagnostic order:** cookie transport → session/authentication → CSRF → authorization → domain/application state. A `403` can be CSRF or missing authority; a weird UI cookie is never a reason to disable security layers first.

## 23. Hands-on exercises: from cookies to a complete login flow

Build two learning apps: one Spring Boot **Servlet** and one Spring Boot **WebFlux**. Each app exposes:

```text
GET  /login                     (login form)
POST /login                     (Spring Security form login)
GET  /csrf                      (returns token, no-store)
GET  /account                   (requires authenticated)
GET  /admin/reports             (requires ROLE_ADMIN)
POST /preferences/theme         (saves allowlisted UI_THEME + CSRF)
GET  /preferences/theme         (reads theme, defaults to system)
POST /logout                    (valid CSRF + revokes session)
```

**Exercise 1 — Observe all three cookies.** Start with Spring Security's default CSRF repo; use DevTools to inspect `Set-Cookie` after loading the login form/`GET /csrf`. Confirm **there is no default `XSRF-TOKEN`**; the token resides in the session. Next, enable the cookie CSRF repository in **a separate test profile** and inspect `XSRF-TOKEN` and submitted `X-XSRF-TOKEN`.

**Exercise 2 — Clearly separate `HttpOnly`.** Session cookie uses `Secure; HttpOnly; SameSite=Lax`. `XSRF-TOKEN` uses `HttpOnly=false` only if an SPA must read the raw token with a compatible request handler. `UI_THEME` is JS-readable when the UI needs it. Assert `document.cookie` contains no session ID while same-origin `fetch` stays logged in.

**Exercise 3 — SSR CSRF.** Render a form with the `_csrf` hidden input supplied by Spring Security; submit POST with the token (succeeds) and without it (`403`). Never use the session cookie value as the hidden CSRF token.

**Exercise 4 — SPA CSRF.** Use `GET /csrf` returning `headerName`, `parameterName`, and a valid token; ensure `Cache-Control: no-store`. Post-login POSTs must fetch a fresh token if the old one was cleared/rotated. If switching to a cookie repository, test the difference between **raw cookies** and **XOR-masked tokens** for your version.

**Exercise 5 — Tamper with app cookies.** Set `UI_THEME=super-admin`, `IS_ADMIN=true`, and `DISCOUNT_PERCENT=99` in browser/HTTP tests. The server must fall back on UI theme and grant zero roles or discounts. If a cart exists, ownership/pricing must be verified in a domain service.

**Exercise 6 — Session lifecycle.** Create pre-login session A (e.g., load CSRF form), perform a real POST login, capture cookie B, and confirm old A lacks B's privileges. POST logout with valid CSRF and retry old B → unauthenticated. After logout, `UI_THEME` may remain if the product intends to keep it.

**Exercise 7 — Spring Session.** Switch the session writer to `DefaultCookieSerializer` in a Servlet app backed by Redis/JDBC. Verify `Set-Cookie` has the right name, `Secure`, `HttpOnly`, `SameSite`, and `Path` without altering CSRF/app cookies. Test old sessions across multiple nodes after logout.

**Exercise 8 — Reactive.** Use `CookieWebSessionIdResolver`, `WebSessionServerCsrfTokenRepository`, and a `GET /csrf` controller returning `Mono<ResponseEntity<...>>`. Write `StepVerifier` tests for token generate/save/load; test preference POST with and without CSRF via `WebTestClient`.

**Exercise 9 — CORS and host scope.** Host the SPA at `https://app.example.test` and API at `https://api.example.test`. Keep the API session cookie host-only; test `credentials: "include"`, CORS allowlist, preflight, and CSRF tokens. Never widen `Domain=example.test` just to resolve a CORS error.

**Exercise 10 — Cookie flags and logout migration.** Rename the session cookie from `JSESSIONID`/`SESSION` to `__Host-SESSION`. Clean up legacy cookie names/Paths/Domains accurately without emitting duplicate session cookies. Test in real browsers over HTTPS behind a proxy without printing raw IDs.

### Self-assessment questions

1. Why is CSRF enabled by default on Servlet/WebFlux without producing an **`XSRF-TOKEN` cookie**?
2. How do `HttpSessionCsrfTokenRepository` and `CookieCsrfTokenRepository` differ in where they store the expected token?
3. Why can a request carrying the `XSRF-TOKEN` cookie yet lacking a header/form token still fail with `403`?
4. Why is a valid CSRF token insufficient for a user to view `/admin/reports`?
5. Why should `SESSION`/`JSESSIONID` be `HttpOnly`, whereas a CSRF cookie might need `HttpOnly=false`?
6. Does `CookieCsrfTokenRepository.withHttpOnlyFalse()` automatically ensure a Spring Security 6+ SPA sends a raw token and passes the XOR handler?
7. Why can a CSRF token's rendered string change every render while the raw expected token stays the same?
8. Why must modifying `IS_ADMIN=true` or `DISCOUNT_PERCENT=99` never alter roles or prices?
9. Why is deleting `UI_THEME` not equivalent to logging out? And why might logging out by deleting only browser cookies fail to revoke the session?
10. How does a session cookie hitting `Max-Age` differ from a server session hitting idle timeout?
11. Why doesn't `curl -H "Cookie: ... "` prove browsers will send cookies per `SameSite`?
12. In Reactive, why must you **return/consume `Mono<CsrfToken>`** rather than calling `block()` or manual `subscribe()`?
13. If an SPA sees no `XSRF-TOKEN` while using the default repository, should you weigh changing frontend code or changing the repository?
14. If user A logs out and B logs in, which cookie types can continue for UX, and which require re-verifying ownership?

## 24. Summary

- **Session cookies** carry an opaque ID for the server to locate the session and potentially restore `Authentication`. They require **`Secure`, `HttpOnly`, narrow scope, HTTPS/HSTS, rotation, and server-side invalidation**. A cookie remaining in the browser does not guarantee the server session is still alive.
- **CSRF cookies** are an option of `CsrfTokenRepository`/`ServerCsrfTokenRepository`, **not a mandatory default**. Servlet defaults expected tokens to `HttpSession`; WebFlux defaults them to `WebSession`. Only cookie-backed repositories emit `XSRF-TOKEN` when tokens are generated/saved.
- **A CSRF token is not `Authentication`.** A request needs a valid token (where CSRF applies), valid session/credentials, and server-verified permissions. Browser-sent `XSRF-TOKEN` cookies are **not enough**; a submitted token in a header/form is still required.
- **Application cookies** serve UI/consent/personalization; they are **untrusted client input**, requiring allowlists and bounds, and must never decide roles, prices, owners, or transactions.
- **Choose `HttpOnly` by role**: session cookies must keep it on; CSRF cookies disable it only when JS truly needs to read them; UI cookies can be readable when non-sensitive and validated.
- **Manage token lifecycles separately:** login/logout can clear CSRF tokens, XOR masking varies rendered tokens, and SPAs must refresh tokens matching their repository/handler; never disable CSRF to fix `403`.
- **Spring Security, Spring Session, and cookie writers have distinct responsibilities:** Servlet containers/`DefaultCookieSerializer`/`CookieWebSessionIdResolver` emit session cookies; CSRF repos emit or store expected tokens; controllers/domain services emit application cookies.
- **Layered testing**: MockMvc/WebTestClient verify CSRF/authorization, repository unit tests verify token storage, HTTP integration verifies `Set-Cookie`, and browser E2E verifies cookie transmission, JavaScript isolation, and real session lifecycles.
- **Coordinate all `SPRING_SECURITY_HTTP_PROTECTION` layers**: CSRF, CORS, CSP/XSS prevention, HSTS/HTTPS, HTTP firewall, cookie scope/SameSite, session fixation, timeouts, and authorization. No single cookie or flag replaces the rest.

## Official references

- [Spring Security — Servlet CSRF Protection: repositories, deferred tokens, XOR, SPA](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html)
- [Spring Security — Reactive WebFlux CSRF Protection](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html)
- [Spring Security API — CookieCsrfTokenRepository](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/csrf/CookieCsrfTokenRepository.html)
- [Spring Security API — HttpSessionCsrfTokenRepository](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/csrf/HttpSessionCsrfTokenRepository.html)
- [Spring Security API — CsrfTokenRepository](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/csrf/CsrfTokenRepository.html)
- [Spring Security API — CookieServerCsrfTokenRepository](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/csrf/CookieServerCsrfTokenRepository.html)
- [Spring Security API — WebSessionServerCsrfTokenRepository](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/csrf/WebSessionServerCsrfTokenRepository.html)
- [Spring Security API — ServerCsrfTokenRepository](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/csrf/ServerCsrfTokenRepository.html)
- [Spring Security — Servlet Session Management / Session Fixation Protection](https://docs.spring.io/spring-security/reference/servlet/authentication/session-management.html)
- [Spring Security — Reactive WebFlux Configuration](https://docs.spring.io/spring-security/reference/reactive/configuration/webflux.html)
- [Spring Session — Common Configurations: DefaultCookieSerializer, WebSessionIdResolver](https://docs.spring.io/spring-session/reference/configuration/common.html)
- [Spring Framework — CookieWebSessionIdResolver API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/server/session/CookieWebSessionIdResolver.html)
- [Spring Framework — ResponseCookie.ResponseCookieBuilder API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/ResponseCookie.ResponseCookieBuilder.html)
- [Spring Boot — Common Application Properties: Servlet and Reactive Session Cookies](https://docs.spring.io/spring-boot/appendix/application-properties/index.html)
- [MDN — Set-Cookie: Secure, HttpOnly, SameSite, Domain, Path](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie)
- [MDN — Using HTTP Cookies](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Cookies)
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
- [OWASP — CSRF Prevention Cheat Sheet: synchronizer tokens and signed double-submit](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html)
- [OWASP — Cross-Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Scripting_Prevention_Cheat_Sheet.html)
