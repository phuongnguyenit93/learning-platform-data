# Conditions for Evaluating Risk Based on Credential Storage and Transmission

## Learning Objectives

After this lesson in the **CSRF Mechanism** chapter, learners can:

- Evaluate **Cross-Site Request Forgery (CSRF)** risk based on **how the browser stores, sends, and uses credentials**, rather than technology labels like "JWT", "stateless", "REST", or "SPA".
- Distinguish **browser-automatically-sent credentials** (session cookies, JWT cookies, certain HTTP authentication mechanisms) from **client-explicitly-attached credentials** (such as Bearer tokens in the `Authorization` header).
- Trace the path **storage → HTTP request → authentication filter → endpoint** and identify every authentication fallback path.
- Identify CSRF surfaces across session apps, JWT-in-cookie APIs, Bearer-only APIs, BFFs, refresh cookies, login/logout, HTTP Basic, and multi-origin applications.
- Understand the limits of `SameSite`, `HttpOnly`, `Secure`, CORS, the Same-Origin Policy (SOP), HTTP methods, CSP, and CSRF tokens.
- Configure **Spring Security Servlet** and **Reactive/WebFlux** with sound justification, keeping CSRF on browser cookie routes and evaluating rigorously before exempting a Bearer-only API.
- Design real browser tests and `MockMvc`/`WebTestClient` tests proving both the **token flow** and the **actual accepted authentication paths**.

## 1. Why Does "Using JWT" Not Answer the CSRF Question?

Suppose an API updates a display name:

~~~http
POST /api/profile HTTP/1.1
Host: app.example.com
Content-Type: application/json

{"displayName":"Alice"}
~~~

If the backend uses JWTs, can we declare CSRF tokens unnecessary? **No.** JWT describes the **token format**, not how the browser puts the token into requests.

**Architecture A — JWT in a cookie:**

~~~http
POST /api/profile HTTP/1.1
Host: app.example.com
Cookie: ACCESS_TOKEN=eyJ...
Content-Type: application/x-www-form-urlencoded

displayName=Changed
~~~

If the browser automatically sends the cookie when an external page triggers a request, the backend sees a valid credential even though the attacker does not know its value. If the server executes the action without checking request origin/intent, **CSRF** risk can still exist despite signed JWTs and zero server-side sessions.

**Architecture B — JWT exclusively in an explicit client-set Bearer header:**

~~~http
POST /api/profile HTTP/1.1
Host: api.example.com
Authorization: Bearer eyJ...
Content-Type: application/json

{"displayName":"Alice"}
~~~

If the API **accepts only the Bearer header** and the browser **attaches no other automatic credentials** to the request, a simple cross-site form cannot inject the secret access token into `Authorization`. The **traditional cookie-based CSRF** path typically lacks the automatic-credential precondition. Yet the API must still guard against XSS, token theft, misconfigured scopes/roles, weak CORS, and fallback authentication paths.

> **Rule:** Do not ask "is the token a JWT?" first. Ask "does the browser automatically send a credential accepted by the server when an attacker triggers a request?".

In the **SPRING_SECURITY_HTTP_PROTECTION** module, evaluating by credential flow helps properly combine CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session management across both **Servlet** and **Reactive**.

## 2. Conditions Forming a CSRF Risk

In a session/cookie-based CSRF scenario, the following conditions are normally required:

1. **There is a sensitive or state-changing action:** money transfer, email change, order placement, permission modification, logout. Login is a special case because the request itself can create a new session.
2. **An attacker can trigger a request to the endpoint:** a form `POST`, `GET` navigation, same-site cross-origin source, or other permitted browser flow. The attacker **does not need to read the response** to cause impact.
3. **A credential can appear on the request without the attacker knowing the secret:** session cookie, token-bearing cookie, browser-cached HTTP authentication, or client certificate per browser policy.
4. **The endpoint accepts that request:** compatible method, content type, body, and authentication path; missing a CSRF token or effective anti-forgery verification.
5. **Browser conditions allow the attack path:** `SameSite` cookies may block some requests, yet do not cover all navigations, same-site subdomains, or non-cookie cases.

If the third condition is absent across **all authentication paths**, cookie-style CSRF risk is generally low. However, **login CSRF**, OAuth callbacks, and endpoints creating/altering authentication state must be evaluated separately; avoid rigid mechanical formulas.

~~~mermaid
flowchart TD
    A[Does the endpoint change state?] -->|No| B[Evaluate data access, auth, authorization, and other risks]
    A -->|Yes| C[List every credential accepted by the backend]
    C --> D{Does the browser auto-send at least one credential?}
    D -->|Yes| E[Evaluate requests an attacker can trigger]
    D -->|No| F[Prove the API is strictly bearer-only with no fallback]
    E --> G{Can the request reach the server with credentials?}
    G -->|Yes| H[Apply appropriate anti-CSRF defenses and test]
    G -->|Blocked in one context| I[Check other contexts: same-site, GET, login, other browsers]
    F --> J[May exempt CSRF per route after evaluation; still protect tokens and permissions]
~~~

**Note:** "The browser did not send cookies in a single request I just tried" does not prove an endpoint is safe across **all browsers and all contexts**.

## 3. Separating Three Layers: Storage, Wire Transport, and What the Backend Accepts

### 3.1. Where Credentials Are Stored

Credentials may be stored in:

- **Server-side session store:** Backend stores the session; browser holds only a session identifier such as `JSESSIONID`.
- **Browser cookie:** May hold a session ID, JWT access token, opaque token, or refresh token.
- **JavaScript memory:** Token lives in page state; sent only when client code adds it to a request.
- **`localStorage`, `sessionStorage`, `IndexedDB`:** Browser stores data accessible to permitted scripts; **does not automatically attach tokens to HTTP headers**.
- **Browser-managed authentication cache:** HTTP Basic, Digest, Negotiate, or similar mechanisms that browsers can apply automatically by context.
- **BFF (Backend for Frontend):** Browser holds a BFF session cookie; access tokens for calling APIs are normally managed by the BFF and attached server-to-server.

The same access token can reside in two different places; CSRF decisions depend on **how the token enters the request**, not storage location alone.

### 3.2. How Credentials Appear on the Wire

| Storage / Mechanism | Wire Signature in Request | Who Attaches the Credential? | Primary Concern |
|---|---|---|---|
| Session cookie | `Cookie: JSESSIONID=...` | **Browser auto-sends** | CSRF on unsafe requests |
| JWT access token in cookie | `Cookie: ACCESS_TOKEN=...` | **Browser auto-sends** | Signed JWTs remain vulnerable to CSRF |
| Opaque token in cookie | `Cookie: AUTH=...` | **Browser auto-sends** | Same as JWT cookie |
| Access token in memory | `Authorization: Bearer ...` if JS sets it | **Client explicitly** | XSS, token theft, authorization enforcement |
| Access token in `localStorage` | Bearer header if JS reads and sets it | **Client explicitly** | XSS / token theft; does not create cookie CSRF |
| Token in `sessionStorage`/`IndexedDB` | Bearer header if code sets it | **Client explicitly** | Different lifetime, similar to memory for transport |
| HTTP Basic cache | `Authorization: Basic ...` | **Browser may auto-send** | `Authorization` header is not always manual |
| mTLS | Client certificate at TLS handshake | Client/browser may auto-present | Evaluate credentials at TLS layer |
| BFF session cookie | `Cookie: BFF_SESSION=...` | **Browser auto-sends** to BFF | CSRF at the browser → BFF boundary |
| Refresh token in cookie | `Cookie: REFRESH_TOKEN=...` | **Browser auto-sends** to refresh endpoint | CSRF / token rotation / refresh abuse |

`HttpOnly` keeps ordinary JavaScript from reading cookies, **not browsers from sending cookies**.

### 3.3. A Server May Accept Multiple Authentication Paths Simultaneously

Example request carrying both a cookie and a Bearer header:

~~~http
POST /api/orders HTTP/1.1
Host: app.example.com
Cookie: JSESSIONID=SESSION_A
Authorization: Bearer ACCESS_TOKEN_B
~~~

When analyzing, answer:

- Without the Bearer header, is the session cookie enough for the API to treat the request as logged in?
- Without the cookie, is the Bearer header accepted?
- When both are present, is A's or B's identity/authority used?
- Do refresh, logout, upload, and admin endpoints apply different policies?
- Does a custom filter or API gateway read a cookie and inject an auth header downstream?
- Is a different security chain matched depending on path/method?

**If any fallback path uses browser-auto-sent credentials, do not label the entire API Bearer-only to skip CSRF.**

## 4. Cookies: Why Does the Browser Automatically Send Credentials?

Example login response:

~~~http
HTTP/1.1 200 OK
Set-Cookie: JSESSIONID=random-session-id; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

On subsequent requests, the browser decides to send cookies based on hostname, path, HTTPS, and site context. An attack page **does not need to know the session ID** to make the browser attempt sending a request to the target host.

### 4.1. `HttpOnly` and `Secure` Are Not Anti-CSRF Tokens

- `HttpOnly`: Prevents ordinary JavaScript from reading the cookie via `document.cookie`, yet the browser still auto-attaches it to requests.
- `Secure`: Restricts cookie transmission to appropriate secure connections, yet a forged request over **HTTPS** can still carry the cookie.
- `Domain`/host-only: Determines which **target hostnames** receive the cookie; does not prove which origin initiated the request.
- `Path`: Restricts paths receiving the cookie; not an independent security boundary across apps on the same host.
- `SameSite`: Restricts certain requests by **site** relationship, not strictly by **origin**.

### 4.2. Same-Site Differs from Same-Origin

Under schemeful same-site, two URLs:

~~~text
https://app.example.com
https://blog.example.com
~~~

can be **same-site** (matching scheme and registrable domain) yet **cross-origin** (different hostnames). A compromised `blog.example.com` page can submit a `POST` to `app.example.com`; the app's cookie can still be sent by the browser to the app under `SameSite=Strict` or `Lax` if other conditions match.

Meanwhile, the **Same-Origin Policy** normally prevents scripts on `blog` from reading the app's DOM/tokens. Thus CSRF tokens retain critical value whenever less-trusted same-site subdomains exist.

### 4.3. Common `SameSite` Table

Assume the cookie has appropriate host/path scope and `Secure`, without extra browser third-party cookie blocking:

| Context | `Strict` | `Lax` | `None; Secure` |
|---|---|---|---|
| Same-origin `POST` | Normally sent | Normally sent | Normally sent |
| Cross-origin yet same-site `POST` | Normally sent | Normally sent | Normally sent |
| Top-level `GET` from another site | Usually no | **Usually sent** | Can be sent |
| Top-level `POST` from another site | No | Usually no | Can be sent |
| Iframe or subresource from another site | No | Usually no | Can be sent |
| Cross-site `fetch` with `credentials: "include"` | No | Usually no | Can be sent if browser policy permits |

This table reflects the **typical model**, not a universal guarantee for every browser. Cookies omitting `SameSite` may receive compatibility exceptions differing from explicit `SameSite=Lax`. Nor does `SameSite=None` override third-party cookie-blocking policies.

**Consequence:** `SameSite=Lax` can send cookies on **cross-site top-level `GET`s**. Hence **`GET` must be read-only**; endpoints like `GET /delete-account` or direct-action `GET` logout are design bugs, and Spring Security defaults do not require CSRF tokens on `GET`.

## 5. What Requests Can a Browser Construct Without Knowing Credentials?

### 5.1. Form `POST` from Another Page

An HTML form can be submitted without the attack page **needing to read the response**:

~~~html
<!-- Only illustrates a forgery scenario in a test environment. -->
<form method="post" action="https://app.example.com/profile/email">
  <input type="hidden" name="email" value="unwanted@example.test">
</form>
~~~

The browser can automatically attach cookies per policy; CORS **does not have to** permit reading responses for the form to submit. If the API accepts form bodies and cookies, the action can execute unless the server enforces CSRF protection.

This is why the server requires a session-appropriate token in a hidden field or header.

### 5.2. JSON `fetch` and CORS Preflight

~~~javascript
await fetch("https://api.example.com/orders", {
  method: "POST",
  credentials: "include",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ itemId: "book-1" })
});
~~~

Cross-origin JavaScript requests using JSON typically trigger a CORS preflight. However:

- A simple HTML form can submit a `POST` **without preflight**.
- The backend might accept `application/x-www-form-urlencoded`, `text/plain`, or `multipart/form-data` in addition to JSON.
- CORS governs response reading and certain browser requests; it **does not verify CSRF tokens**.
- `credentials: "include"` never bypasses `SameSite`, `Secure`, or cookie-blocking policies.

### 5.3. Explicitly Client-Attached `Authorization`

~~~javascript
const token = getAccessTokenFromApplicationState();

await fetch("/api/orders", {
  method: "POST",
  headers: {
    Authorization: "Bearer " + token,
    "Content-Type": "application/json"
  },
  body: JSON.stringify({ itemId: "book-1" })
});
~~~

`getAccessTokenFromApplicationState()` is simply a placeholder for an application function. An off-origin HTML form **cannot automatically learn the token or insert a Bearer header**. For an API genuinely accepting only Bearer headers, traditional CSRF based on auto-sent credentials is generally lower risk.

However, **not every `Authorization` header is explicitly set by JavaScript**: browsers can automatically send cached HTTP Basic/Digest/Negotiate credentials depending on policy and context. Always verify the actual auth mechanism.

## 6. Access Token Storage Creates Trade-Offs Between CSRF and XSS

### 6.1. JWT/Opaque Access Token in an `HttpOnly` Cookie

A cookie-stored access token is an **automatically sent credential**. A signed JWT with `exp`, `aud`, or `iss` claims does not change how browsers attach cookies. A "stateless" server can still suffer CSRF if it accepts JWT cookies on state-changing requests.

`HttpOnly` helps keep JavaScript from directly reading the token yet **does not prevent cookie-bearing requests**; nor does `SameSite` fully replace CSRF tokens.

### 6.2. `localStorage`, `sessionStorage`, `IndexedDB`

These stores do not automatically populate `Authorization` headers; client code must read and attach headers. Consequently, they usually **do not create the same cookie-based CSRF vector** when APIs accept Bearer only.

However, same-origin XSS scripts can read and use any credential accessible to legitimate JavaScript. `sessionStorage` has a different lifetime than `localStorage` yet does not inherently defend against XSS. Never conclude "`localStorage` is the best choice" solely because cookie-style CSRF risk is lower.

### 6.3. Access Token in Memory

In-memory tokens are likewise not automatically attached by browsers. However:

- Same-origin XSS can still invoke APIs via the frontend or use legitimate JS capabilities.
- Page reloads or new tabs lose the token, forcing the app to re-acquire it.
- If re-acquisition relies on a **refresh token cookie**, the refresh endpoint has its own auto-sent credential path.

**A system must evaluate each endpoint individually**, not classify everything by where access tokens live.

### 6.4. HTTP Basic and Client Certificates

With browser-cached HTTP Basic or mTLS, credentials can be sent without JavaScript explicitly attaching tokens. If an attacker can trigger requests carrying those credentials, CSRF risk may exist. `SameSite` governs **cookies** only, not every browser credential mechanism.

## 7. Hybrid Models Prone to Misclassification

### 7.1. APIs Accepting Both Bearer and Session Cookies

If an SPA normally sends `Authorization: Bearer ...` yet the backend falls back to `JSESSIONID` when Bearer is absent, an attacker can send requests **carrying only the cookie**.

Test cookie-only `POST`s without Bearer directly. If the backend still authenticates and performs the mutation, the API retains a **CSRF surface**. Never look only at the SPA's happy-path requests and exempt `/api/**` from CSRF.

### 7.2. BFF: Backend Bearer Does Not Eliminate Browser-Side CSRF

~~~mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant F as BFF
    participant A as Resource API

    U->>B: Click save
    B->>F: POST + BFF_SESSION cookie + CSRF token
    F->>F: Authenticate session and verify CSRF
    F->>A: POST + Authorization Bearer access token
    A-->>F: Response
    F-->>B: Response
~~~

Here the browser **never needs to see the access token**. The BFF holds API credentials, yet the browser still automatically sends a session cookie **to the BFF**. The BFF must enforce CSRF on browser → BFF requests even if the internal downstream API is Bearer-only.

### 7.3. Refresh Token Cookie and In-Memory Access Token

An SPA might use Bearer headers for `POST /api/orders` while `POST /auth/refresh` uses a `REFRESH_TOKEN` cookie to issue fresh access tokens. Even though business APIs are free of cookie CSRF, **the refresh endpoint has a different credential flow**.

Evaluate: can an external site trigger refresh requests; what side effects do rotation or session extension cause; do SOP/CORS prevent reading the new token; are Origin/CSRF token/Fetch Metadata checks enforced; how are cookie `SameSite`, rate limits, and revocation configured?

An attacker cannot necessarily read the new access token just by triggering refresh; yet you cannot dismiss all risk merely because the response is unreadable.

### 7.4. Login and Logout Have Special Characteristics

- **Login CSRF:** `POST /login` can **establish an authenticated session**, even when no login session existed beforehand. An attacker can try forcing a victim into the attacker's account. Therefore, never exempt login from CSRF on the grounds that "there is no auth cookie yet".
- **Logout CSRF:** Direct-logout `GET /logout` is dangerous design, especially with top-level `GET`s carrying `SameSite=Lax` cookies. Use `POST` with a token per default protection flows.
- **OAuth callbacks:** `state`/PKCE/nonce suit authorization/login flows; they do not replace CSRF tokens on subsequent business `POST`s.

### 7.5. API Gateways and Reverse Proxies

A gateway might read a login cookie at the edge and attach a user/Bearer header downstream. The backend sees a header, yet **browser → gateway** still relies on an auto-sent cookie. CSRF must be enforced at the boundary actually receiving browser requests, or via appropriate end-to-end protection. Never evaluate solely by internal service-to-service HTTP headers.

## 8. HTTP Methods, Request Bodies, and Action Triggers

Spring Security normally skips CSRF tokens for `GET`, `HEAD`, `OPTIONS`, and `TRACE` as **safe methods**. Every `GET` endpoint must preserve read-only semantics.

| Endpoint | Method | Risk to Review |
|---|---|---|
| `GET /profile` | Read-only `GET` | Authentication/authorization and data exposure |
| `GET /orders/123/approve` | State-changing `GET` if handler approves | **Design bug**; `Lax` can send cookies on top-level `GET`s |
| `POST /profile/email` | State-changing `POST` | CSRF when auto-sent credentials apply |
| `PUT /profile` | Idempotent yet state-changing `PUT` | CSRF when ambient credentials apply |
| `DELETE /saved-cards/7` | State-changing `DELETE` | CSRF, authorization, and confirmation |
| `POST /login` | Session-creating `POST` | Login CSRF even without existing auth session |
| `POST /auth/refresh` | Token-issuing/rotating `POST` | Refresh cookies, token abuse, anti-forgery |

Even an endpoint "supporting JSON only" must be checked for **which content types the server actually accepts**. Cross-site forms can send `application/x-www-form-urlencoded`, `text/plain`, or `multipart/form-data`. Sending `Content-Type: application/json` from the frontend does not prove the server rejects every other content type.

`PUT` and `DELETE` can be **idempotent** yet are not **safe**, so never exempt them from CSRF due to idempotency.

## 9. Per-Request Risk Assessment Template

| Field | Specific Example to Record |
|---|---|
| Target and method | `POST /api/profile` |
| Impact | Changes user's display name/email |
| Accepted authentication paths | Session cookie, Bearer header, or both |
| Credential storage location | Cookie, memory, `localStorage`, BFF |
| Who adds credentials to HTTP request? | Browser auto-sends / JavaScript attaches / proxy translates |
| Requests an attacker can trigger | Form `POST`, top-level `GET`, same-site cross-origin |
| Content types backend actually accepts | Form, JSON, multipart, `text/plain` |
| Cookie policy | `SameSite`, `Secure`, `HttpOnly`, `Domain`, `Path` |
| Server CSRF checks | Repository, request handler, `Origin`/Fetch Metadata |
| Authentication fallback | Cookie-only, Basic auth, SSO, API gateway |
| Conclusion | Keep CSRF enabled, or exempt within proven scope |
| Regression tests | Cookie-only without token; cross-session token; Bearer-only rejects cookies |

A checklist like this keeps teams from conflating "where the token is stored" with "whether credentials automatically appear on attacker-triggered requests".

## 10. Spring Security Servlet: Session Web and Bearer-Only APIs Are Separate Boundaries

### 10.1. Cookie-Based Web: Keep Default CSRF

In Spring MVC apps, session IDs normally live in `JSESSIONID` cookies auto-attached by browsers. `CsrfFilter` must verify unsafe requests using the token repository/handler. Example web-session config:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.csrf.HttpSessionCsrfTokenRepository;

@Configuration
class WebSessionSecurityConfig {

    @Bean
    SecurityFilterChain webSecurityFilterChain(HttpSecurity http)
            throws Exception {

        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/assets/**", "/login").permitAll()
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .csrf(csrf -> csrf
                .csrfTokenRepository(new HttpSessionCsrfTokenRepository()))
            .build();
    }
}
~~~

`HttpSessionCsrfTokenRepository` stores expected tokens per session; `CsrfTokenRequestHandler` resolves submitted tokens from forms or headers. This is not a second authentication system: **the session cookie identifies the session**, while **the CSRF token validates state-changing requests**.

Sample form:

~~~html
<form action="/web/profile" method="post">
  <label for="displayName">Display name</label>
  <input id="displayName" name="displayName" required>
  <input type="hidden"
         th:name="${_csrf.parameterName}"
         th:value="${_csrf.token}">
  <button type="submit">Save</button>
</form>
~~~

Tokens are rendered from Spring Security; never use session IDs as CSRF tokens or hardcode tokens in templates. In some Thymeleaf setups, `th:action` auto-inserts hidden CSRF fields; inspect final HTML to avoid duplication.

### 10.2. Exempt CSRF Only on Verified Bearer-Only APIs

If an architecture has **two independent groups**:

- `/api/**` accepts **only** client-set Bearer access tokens in `Authorization`; accepts no sessions, JWT cookies, HTTP Basic, or proxy-cookie SSO;
- Remaining web routes use cookie sessions and form login;

then **two explicitly ordered `SecurityFilterChain` beans** can be used, as below.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class SplitServletSecurityConfig {

    @Bean
    @Order(1)
    SecurityFilterChain bearerApi(HttpSecurity http) throws Exception {
        return http
            .securityMatcher("/api/**")
            .authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated())
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .oauth2ResourceServer(oauth2 -> oauth2
                .jwt(Customizer.withDefaults()))
            // ONLY after verifying all /api/** routes are bearer-only.
            .csrf(csrf -> csrf.disable())
            .build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain browserWeb(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/assets/**", "/login").permitAll()
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .csrf(Customizer.withDefaults())
            .build();
    }
}
~~~

**Read the configuration carefully:**

- This **replaces** the single-chain example in Section 10.1; never activate both example classes simultaneously in one app.
- Requires Resource Server dependencies and proper JWT decoder/issuer/JWK config; this snippet does not create an Identity Provider.
- `SessionCreationPolicy.STATELESS` **does not prove** custom filters, gateways, or secondary auth paths refrain from reading cookies. Audit the entire auth flow.
- If `/api/auth/refresh`, `/api/logout`, or a BFF endpoint **uses cookies**, never let them fall under the shared `.csrf(...disable())` scope. Isolate them into separate chains/matchers or enforce CSRF appropriately.
- `@Order` and `securityMatcher` determine which filter chain handles each request; test overlapping URLs.
- Never copy `csrf.disable()` from a bearer-only snippet onto the whole web app.

### 10.3. When the Backend Reads JWTs from Cookies

If an authentication filter reads `Cookie: ACCESS_TOKEN=...` and validates a JWT, it creates a **browser-auto-sent authentication path**. Even with signed JWTs and no `HttpSession`, the Bearer-only exemption above must not be applied.

When SPAs send JSON, use synchronizer tokens, cookie token repositories, or another threat-model-appropriate mechanism. With `CookieCsrfTokenRepository` and SPAs, watch `X-XSRF-TOKEN`, cookie scope, XOR masking/raw tokens, and cookie injection; plain cookie repositories **do not automatically implement session-bound signed double-submit HMAC**.

## 11. Spring Security Reactive/WebFlux: Identical Risk Criteria

### 11.1. `WebSession` Is a Browser Auto-Sent Credential

Reactive apps can store session state in `WebSession`; browsers retain a session cookie matching the resolver. That cookie remains an **ambient credential**.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.csrf.WebSessionServerCsrfTokenRepository;

@Configuration
@EnableWebFluxSecurity
class WebFluxSessionSecurityConfig {

    @Bean
    SecurityWebFilterChain webSecurity(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/assets/**", "/login").permitAll()
                .anyExchange().authenticated())
            .formLogin(Customizer.withDefaults())
            .csrf(csrf -> csrf
                .csrfTokenRepository(new WebSessionServerCsrfTokenRepository()))
            .build();
    }
}
~~~

`CsrfWebFilter` checks submitted tokens on unsafe requests per config. Both reactive and MVC APIs obey the same browser cookie rules; **switching to `Mono`/`Flux` does not alter the CSRF model**.

### 11.2. A Bearer-Only Reactive API Can Have Its Own Security Chain

Under the same strict Bearer-only conditions as Servlet:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.util.matcher.PathPatternParserServerWebExchangeMatcher;

@Configuration
@EnableWebFluxSecurity
class SplitWebFluxSecurityConfig {

    @Bean
    @Order(1)
    SecurityWebFilterChain bearerApi(ServerHttpSecurity http) {
        return http
            .securityMatcher(
                new PathPatternParserServerWebExchangeMatcher("/api/**"))
            .authorizeExchange(auth -> auth
                .anyExchange().authenticated())
            .oauth2ResourceServer(oauth2 -> oauth2
                .jwt(Customizer.withDefaults()))
            // Valid only if all protected routes are bearer-only.
            .csrf(ServerHttpSecurity.CsrfSpec::disable)
            .build();
    }

    @Bean
    @Order(2)
    SecurityWebFilterChain browserWeb(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/assets/**", "/login").permitAll()
                .anyExchange().authenticated())
            .formLogin(Customizer.withDefaults())
            .csrf(Customizer.withDefaults())
            .build();
    }
}
~~~

**Do not enable both** Section 11.1's config and this dual-chain config simultaneously without explicit design. Real JWT decoders/issuers and token policies are required; most importantly, prove cookie-only requests **are rejected** on `/api/**`.

If a gateway or BFF accepts cookies and injects Bearer downstream, protect **the cookie-accepting entry point**. A Bearer-only backend does not erase browser-side risk.

## 12. Supplementary Defense Layers—Do Not Confuse Functions

### 12.1. Context-Bound CSRF Tokens

Common patterns:

- **Synchronizer token:** Server creates an unpredictable token stored in `HttpSession`/`WebSession`; forms/headers send the token to match that session's expected value.
- **Double-submit cookie:** Client reads token from CSRF cookie and submits a copy via header/form. Watch cookie injection and scope; strong variants use **session-bound HMAC signatures**.
- **Masked/XOR tokens:** HTML token representations can be masked to reduce compression side channels like BREACH. Masking **is not an HMAC signature** and does not replace a CSRF repository.

`HttpOnly` authentication cookies and SPA-readable CSRF cookies can have different JavaScript-access policies. Never make authentication cookies readable just so JS can grab a CSRF token.

### 12.2. `Origin`, `Referer`, and Fetch Metadata

Additional checks can be layered:

- `Origin`: Identifies source origin on requests carrying this header.
- `Referer`: Can supply source context yet is affected by referrer policies/browsers and missing-header cases.
- `Sec-Fetch-Site`: A Fetch Metadata header typically holding `same-origin`, `same-site`, `cross-site`, or `none`; useful for filtering unwanted cross-site requests.

These checks need **explicit policies for missing headers**, strict trusted-origin allowlists, and handling legitimate exceptions like OAuth callbacks, webhooks, or non-browser clients. Same-site **is not inherently trustworthy**, since cross-origin subdomains may be less secured.

Never rely on Fetch Metadata as an absolute substitute for CSRF tokens; it does not stop same-origin XSS and depends on browser support.

### 12.3. CORS Does Not Replace CSRF

CORS controls whether off-origin JavaScript can read responses and gates certain preflighted requests. It **does not inherently block cross-site HTML forms from sending side-effecting `POST`s** to the server.

If an API accepts cookies, a tokenless `POST` must still be rejected by the server even when external websites cannot read responses. For credentialed CORS responses, never grant wildcard `Access-Control-Allow-Origin: *`.

### 12.4. `SameSite`, CSP, HSTS, and HTTP Firewall

| Mechanism | Contribution | Limitations |
|---|---|---|
| `SameSite` | Reduces cross-site cookie sending in many situations | Same-site cross-origin, `GET`, and browser exceptions |
| `HttpOnly` | Reduces JS cookie-reading exposure | Browser still auto-sends cookies; same-origin XSS still calls APIs |
| `Secure` and HSTS | Enforces secure transport and limits HTTP downgrade | Does not prove a `POST` came from a legitimate UI |
| CSP / XSS prevention | Reduces risk of untrusted scripts running inside origin | Does not replace off-origin CSRF checks |
| HTTP firewall | Normalizes/blocks anomalous requests or URLs per policy | Does not confirm a request holds a valid CSRF token |
| Authentication / authorization | Establishes identity, scope, and business permissions | Does not distinguish legitimate UI requests when credentials auto-send |
| CSRF token | Verifies proof against trusted server session/context | Does not replace XSS defense, authentication, or authorization |

Each layer must be tested against **its own objective**, never assuming one layer compensates for gaps in another.

## 13. Credential-Based Risk Testing Matrix

| Test Case | Credential | CSRF Token | Expected Outcome Under Model |
|---|---|---|---|
| Web `POST` with session cookie | Valid session cookie | Missing | Rejected by CSRF filter |
| Web `POST` with session cookie | Valid session cookie | Valid | Passes CSRF; still needs authorization |
| Web `POST` with session cookie | Valid session cookie | Wrong or from another session | Rejected |
| `POST` from same-site subdomain | Browser may send cookie | Missing | Rejected by CSRF |
| Bearer-only API `POST` | Valid Bearer header | None | Valid only if CSRF exemption is proven for that route |
| API claimed Bearer-only | **Session cookie only** | None | **Must not authenticate via cookie** |
| Cookie-based refresh endpoint | Auto-sent refresh cookie | Missing | Must obey dedicated anti-forgery policy |
| External `POST` login | May lack session credential | Missing | Must not create unintended session |
| Read-only `GET` | With or without cookie | None | Zero business side effects |
| Direct-action `GET` delete or logout | Cookie may be sent with `Lax` | None | Design bug requiring fix |
| Hybrid Bearer/cookie API | Cookie fallback | Missing | Must not let writes pass without tokens |
| Browser-managed Basic API | Credential may auto-send | Missing | Evaluate and enforce ambient-credential anti-forgery |

**Testing scope:** Never check status codes alone. For impactful operations, verify **whether data actually changed**, which security context ran, whether sessions rotated, and whether another session's token is rejected.

## 14. `MockMvc`: Verifying the CSRF Layer in Servlet Apps

Assume the app has `POST /web/profile` returning `204 No Content` when valid and an active security filter chain. With `spring-security-test`:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class CredentialTransportServletTests {

    @Autowired MockMvc mvc;

    @Test
    void missingTokenRejectedForWebPost() throws Exception {
        mvc.perform(post("/web/profile")
                .with(user("alice"))
                .param("displayName", "Alice"))
            .andExpect(status().isForbidden());
    }

    @Test
    void invalidTokenRejectedForWebPost() throws Exception {
        mvc.perform(post("/web/profile")
                .with(user("alice"))
                .with(csrf().useInvalidToken())
                .param("displayName", "Alice"))
            .andExpect(status().isForbidden());
    }

    @Test
    void validTokenPassesCsrfLayer() throws Exception {
        mvc.perform(post("/web/profile")
                .with(user("alice"))
                .with(csrf())
                .param("displayName", "Alice"))
            .andExpect(status().isNoContent());
    }
}
~~~

**Limitations:** `with(user("alice"))` simulates authentication; `with(csrf())` supplies a valid test token. These helpers **do not prove** how browsers actually transmit cookies/CSRF tokens, or that a Bearer-only route rejects cookie-auth fallbacks.

Mandatory additional tests for Bearer-only `/api/**`:

1. Log into the web app **for real** to obtain a session cookie.
2. `POST` to the API with only the session cookie and **no `Authorization` header**.
3. Confirm the API **does not perform the operation under the web session** (status depends on entry point, yet must never succeed).
4. Send a real Bearer JWT with valid issuer/audience/scopes and verify acceptance and authorization rules.
5. Test expired Bearer tokens, wrong audience, missing scopes, and cookie-only requests.
6. Test refresh/login/logout/cookie-based API routes to ensure no bearer-only matcher accidentally exempts them from CSRF.

`with(jwt())` helps mock principals in Spring Security Test, yet **does not replace real HTTP tests** verifying token decoding and absence of cookie fallbacks.

## 15. `WebTestClient`: Verifying the CSRF Layer in Reactive/WebFlux

With `spring-security-test` and a WebFlux endpoint `POST /web/profile` returning `204`:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;

@SpringBootTest
class CredentialTransportReactiveTests {

    @Autowired ApplicationContext context;

    private WebTestClient client() {
        return WebTestClient.bindToApplicationContext(context)
            .apply(springSecurity())
            .build();
    }

    @Test
    void webPostWithoutTokenIsRejected() {
        client().mutateWith(mockUser("alice"))
            .post().uri("/web/profile")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void webPostWithTokenPassesCsrfLayer() {
        client().mutateWith(mockUser("alice"))
            .mutateWith(csrf())
            .post().uri("/web/profile")
            .exchange()
            .expectStatus().isNoContent();
    }
}
~~~

Assumes the route is implemented accordingly (requiring no body, or body provided by test) and the user is authorized. This tests **the server CSRF web filter**, not browser simulation.

If WebFlux also exposes a Bearer-only API, run the same **cookie-only E2E test** as Servlet. `mockUser()` or `mockJwt()` simulate auth state without proving how real tokens/cookies behave over the network.

## 16. Browser Testing and Conflict Diagnosis

### 16.1. Browser Observation Workflow

In an authorized test environment:

1. **Record `Set-Cookie`** on login: cookie name, `Domain`, `Path`, `Secure`, `HttpOnly`, `SameSite`.
2. **Inspect real SPA requests:** Is `Authorization` present? Are session cookies still sent with requests even if the SPA doesn't need them?
3. **Trigger requests from a cross-origin same-site host:** e.g., `https://blog.example.test` → `https://app.example.test`. Check whether browsers send cookies and servers reject tokenless `POST`s.
4. **Trigger requests from a cross-site host:** e.g., `https://attacker.other.test`. Observe top-level `GET`, form `POST`, and cookie policies; never generalize from a single browser.
5. **Probe Bearer-only APIs without Bearer:** Send only a real session cookie and verify the backend does not fall back.
6. **Test refresh/login/logout:** Omit tokens/Origins as appropriate; test rotation, stale sessions, and post-logout access.
7. **Test cross-session tokens:** Token A with session B's cookie must be rejected when tokens are session-bound.
8. **Separate browser blocks from server blocks:** Failed CORS preflight, `SameSite`-omitted cookies, CSRF `403`, and missing permissions occur at different layers.

The hostnames above are illustrative only: configure DNS/hosts and HTTPS certificates in your test setup. cURL/Postman can craft arbitrary `Cookie` headers and **do not replicate browser `SameSite` algorithms**.

### 16.2. Diagnostic Table

| Symptom | Do Not Jump to Conclusion | How to Verify |
|---|---|---|
| API uses JWT and returns `403` | "JWT doesn't need CSRF" | Is the token in a cookie or Bearer? Which chain checks CSRF? |
| SPA gets `401` calling cross-origin API | "CSRF filter blocked it" | Did the browser send cookies? Check `credentials`, `SameSite`, and CORS |
| `POST` carries cookie yet returns `403` | "Missing authorization" | Check submitted CSRF token, repository, session, and authorization |
| CORS preflight fails | "Server CSRF is working" | Did `POST` ever reach the server? Do simple forms take another path? |
| `HttpOnly` cookie hidden in JS | "Browser has no cookie" | Inspect HTTP `Cookie` header in Network tab |
| `SameSite=Strict` still sends cookie from subdomain | "Browser bug" | Both origins may be **same-site** |
| `csrf()` test passes | "No cookie fallback exists" | Test real request with no Bearer, cookie only |
| API has `SessionCreationPolicy.STATELESS` | "CSRF impossible" | Do custom cookie auth, gateways, or JWT cookies exist? |
| First `POST` after login returns `403` | "Must disable CSRF" | Old token cleared/rotated; did the SPA fetch the fresh token? |
| Refresh cookie blocked cross-site | "Broken token" | Inspect `SameSite`, third-party cookie policy, HTTPS, and `Origin`/CORS |
| `GET` mutates state | "`Lax` blocks external sites" | Move `GET` to a write method; test links/navigations |
| Valid Bearer JWT still rejected | "CSRF causes every `403`" | Check scope, audience, roles, resource policies, and CSRF chain |

Never log raw session IDs, access tokens, or CSRF tokens while debugging; log credential presence/absence, auth path, chain, method, endpoint, and error type.

## 17. Conditional CSRF Exemption Checklist

Before exempting an API from CSRF, gather evidence for all of the following:

- **Explicit route list** designated Bearer-only, without wildcards sweeping across login/logout/refresh/BFF.
- Backend authenticates exclusively with credentials **never auto-attached by browsers** on requests triggered by external sites.
- No session cookies, JWT cookies, cached HTTP Basic, auto-presented client certificates, or gateway SSO cookie fallbacks are accepted on those routes.
- **Cookie-only** tests prove operations cannot succeed even with a valid browser session.
- Real Bearer token tests verify issuer, audience, expiration, scopes/roles, and revocation where needed.
- CORS, XSS/CSP, token storage, and log sanitization remain controlled.
- **Re-evaluation triggers when architecture changes**, especially adding refresh cookies, changing token storage, or introducing SSO/gateways.

Unless all conditions above are verified, **never use "our API is stateless so disable CSRF" as a final decision**.

## 18. Self-Assessment Scenarios

**Scenario A — JWT in an `HttpOnly` cookie.** An API validates a JWT cookie and keeps no session store. Does it need CSRF evaluation?

**Answer:** Yes. Browsers can automatically send the JWT cookie, so statelessness and JWT signatures do not remove CSRF risk.

**Scenario B — Access token in `localStorage`.** An SPA attaches Bearer headers; the API accepts Bearer only. Is this traditional cookie-style CSRF?

**Answer:** Generally no, provided no ambient-credential path exists. However, tokens in `localStorage` face XSS/theft risks requiring separate defenses.

**Scenario C — BFF storing OAuth access tokens server-side.** The browser holds a BFF session cookie. Which boundary needs CSRF protection?

**Answer:** Browser → BFF. A Bearer-only downstream API does not change the fact that the BFF receives browser-auto-sent cookies.

**Scenario D — Refresh token cookie.** Business APIs accept Bearer headers only, while `POST /auth/refresh` uses an `HttpOnly` cookie.

**Answer:** Evaluate the refresh endpoint separately using CSRF/Origin/Fetch Metadata and token rotation controls. Never exempt everything solely because business endpoints use Bearer.

**Scenario E — Hybrid Bearer and cookie API.** The frontend always sends Bearer, while the backend accepts cookies if the header is omitted.

**Answer:** A cookie-fallback CSRF surface remains; remove the fallback path or protect it appropriately.

**Scenario F — `Strict` cookie between two subdomains.** A form on a compromised subdomain `POST`s to a same-site app. Is the cookie guaranteed to be blocked?

**Answer:** No. Same-site does not mean same-origin; cookies may still be sent, though SOP usually blocks reading the target origin's CSRF tokens.

**Scenario G — HTTP Basic.** The browser remembers Basic credentials and auto-sends them to the server. Can every `Authorization` header be assumed SPA-initiated?

**Answer:** No. Browser-managed Basic is an automatically sent credential requiring matching CSRF evaluation.

**Scenario H — `GET` changing passwords or logging out.** `Lax` cookies normally skip cross-site `POST`s. Is the `GET` path therefore safe?

**Answer:** No. Cross-site top-level `GET`s can still carry `Lax` cookies; `GET` must stay read-only while state-changing actions use appropriate methods and CSRF tokens.

## Summary

**CSRF risk depends on how credentials are transmitted and accepted by the server, not on token format names or frameworks.** Session IDs in cookies, JWTs in cookies, refresh token cookies, auto-sent HTTP auth, and BFF session cookies can all create attack paths when browsers attach credentials to requests not initiated from trusted flows. Bearer access tokens **exclusively** attached by client code have a different model, yet that exclusivity must be verified **per endpoint and across every authentication fallback**.

With **Spring Security Servlet** (`CsrfFilter`, `SecurityFilterChain`, `HttpSession`) and **Reactive/WebFlux** (`CsrfWebFilter`, `SecurityWebFilterChain`, `WebSession`), preserve CSRF on browser paths using auto-sent credentials; exempt only Bearer-only scopes proven by real tests. `SameSite`, CORS, CSP, HSTS, HTTP firewall, session security, and token storage add protective layers without replacing per-flow evaluation.

Once you map **storage → HTTP request → accepted credentials → business impact → CSRF policy**, the team can justify why each endpoint needs CSRF tokens, what conditions permit an exception, and which tests prove that decision remains sound.

## References

- [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Request_Forgery_Prevention_Cheat_Sheet.html): threat models, synchronizer tokens, double-submit tokens, and supporting controls.
- [OWASP — Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html): relationship to XSS and same-origin script boundaries.
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie): `SameSite`, `Secure`, `HttpOnly`, and cookie scoping.
- [Spring Security — CSRF Protection (Servlet)](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html): CSRF filters, token repositories, request handlers.
- [Spring Security — CSRF Protection (WebFlux)](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html): handling CSRF in the Reactive stack.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): definitions of safe methods and idempotency.
