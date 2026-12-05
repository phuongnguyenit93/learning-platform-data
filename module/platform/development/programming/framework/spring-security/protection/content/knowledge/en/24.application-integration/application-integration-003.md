# Cross-Origin SPA with CORS and Cookies

## Learning Objectives

After completing this lesson in the **Application Integration** chapter, learners can:

- Distinguish **cross-origin**, **cross-site**, and **same-site yet cross-origin** when an SPA and a Spring Security API run on different hostnames, schemes, or ports.
- Explain why browsers require **CORS** for frontend JavaScript to read responses from a cross-origin API, while CORS **does not replace** CSRF tokens or authorization.
- Understand how `fetch(..., { credentials: "include" })` interacts with `Secure`, `HttpOnly`, `SameSite`, `Domain`, and `Path` cookies; determine when a browser **actually sends cookies**.
- Analyze **OPTIONS preflight** requests and headers including `Origin`, `Access-Control-Request-Method`, `Access-Control-Request-Headers`, `Access-Control-Allow-Origin`, `Access-Control-Allow-Credentials`, `Access-Control-Allow-Methods`, and `Access-Control-Allow-Headers`.
- Design a **JSON CSRF token endpoint** for an allowlisted frontend origin, using an `HttpOnly` session cookie on the API host and submitting the token in an HTTP header on POST/PUT/PATCH/DELETE.
- Configure CORS **before authentication** in Spring Security **Servlet** and **Reactive/WebFlux** without accidentally allowing arbitrary websites to read credentialed responses.
- Handle form login, logout, post-authentication token invalidation, session expiration, and browser third-party cookie blocking.
- Write `MockMvc`/`WebTestClient` tests for CORS + CSRF and end-to-end browser tests to distinguish preflight, cookie, token, authentication, authorization, CSP, and reverse proxy failures.
- Evaluate when to switch to a **same-origin SPA behind a reverse proxy** or a **Backend for Frontend (BFF)** instead of relying on cross-site cookies across browsers.

## 1. The Scenario: SPA and API on Different Origins

Suppose an SPA is served at:

~~~text
Frontend: https://spa.example.com
Backend:  https://api.example.com
~~~

After loading its JavaScript, the frontend calls:

~~~javascript
const response = await fetch("https://api.example.com/api/me");
~~~

The browser compares the **origin of the current page** against the **origin of the request URL**:

~~~text
origin = scheme + hostname + port
~~~

These two URLs are **cross-origin** because their hostnames differ. When the frontend needs to read API responses, **CORS (Cross-Origin Resource Sharing)** is a browser policy that must be configured properly on the backend. Sharing a company, using HTTPS, and sharing a login **do not make them same-origin**.

If the backend uses session cookies for authentication, an independent policy also applies: will the browser **send the API's cookie** on cross-origin requests? And if cookies are sent, does the server **validate a CSRF token** on state-changing requests?

Three separate questions:

1. **Cookies / credentials:** Will the browser attach the relevant cookie to `api.example.com`?
2. **CORS / reading responses:** Will the browser allow JavaScript on `spa.example.com` to read the response returned by `api.example.com`?
3. **CSRF / state changes:** Does the server accept write operations only when the request includes a token issued and verified for the active session/context?

> **Rule:** CORS is a browser-enforced control over *cross-origin* interactions; `SameSite` governs *cookies* by site relationship; CSRF tokens are a *server-side* check on requests carrying ambient credentials. None of these automatically replaces the other two.

Within the **SPRING_SECURITY_HTTP_PROTECTION** module, this coordination forms part of HTTP and browser defense alongside CSP, HSTS, security headers, HTTP firewall, and session protection; the principles apply to both Spring Security **Servlet** and **Reactive**.

### 1.1. Architecture Diagram

~~~mermaid
sequenceDiagram
    actor U as User
    participant B as Browser on spa.example.com
    participant A as Spring API on api.example.com
    participant S as Session store / Service

    U->>B: Open SPA over HTTPS
    B->>A: GET /api/csrf, Origin: spa.example.com
    A->>A: Check origin against CORS allowlist
    A->>S: Create or load session and CSRF token
    A-->>B: Token JSON + Set-Cookie + CORS headers
    Note over B: JS reads JSON if CORS allows; cannot read HttpOnly cookie
    U->>B: Save profile
    B->>A: OPTIONS /api/profile (CORS preflight)
    A-->>B: Allow origin, method, headers
    B->>A: POST + session cookie + X-CSRF-TOKEN
    A->>A: CSRF + Authentication + Authorization
    A->>S: Update if valid
    A-->>B: 204 No Content + CORS headers
~~~

This diagram illustrates **the case where the browser actually permits cookies**. When the SPA and API live on **two different sites**, third-party cookie blocking can prevent the session cookie from being sent even if CORS is configured accurately.

## 2. Distinguishing Origin and Site Before Choosing SameSite

### 2.1. Origin: Scheme, Hostname, and Port

Sample URL pairs:

| SPA origin | API URL | Origin relationship |
|---|---|---|
| `https://spa.example.com` | `https://api.example.com` | **Cross-origin** due to different hostname |
| `https://app.example.com:443` | `https://app.example.com:8443` | **Cross-origin** due to different port |
| `http://localhost:5173` | `http://localhost:8080` | **Cross-origin** due to different port |
| `https://app.example.com` | `http://app.example.com` | **Cross-origin** due to different scheme |
| `https://app.example.com` | `https://app.example.com/api/profile` | **Same-origin** |

CORS primarily governs scenarios where **JavaScript calls and reads responses from another origin**. The browser sets the `Origin` header automatically on applicable requests; JavaScript code cannot arbitrarily override it like a normal application header.

### 2.2. Site: Scheme and Registrable Domain

In modern browsers implementing **schemeful same-site**, a site is generally derived from:

~~~text
site = scheme + registrable domain
~~~

The registrable domain is determined by the **Public Suffix List**; never compute a site by naively taking the last two hostname labels. Ports normally **do not** make two URLs cross-site, whereas differing HTTP/HTTPS schemes can make them cross-site.

| SPA | API | Origin | Site |
|---|---|---|---|
| `https://spa.example.com` | `https://api.example.com` | Different | **Same-site** |
| `https://app.example.com:8443` | `https://api.example.com` | Different | **Same-site** |
| `http://spa.example.com` | `https://api.example.com` | Different | **Cross-site** under schemeful same-site |
| `https://frontend.other.test` | `https://api.example.com` | Different | **Cross-site** |
| `http://localhost:5173` | `http://localhost:8080` | Different | Often treated by browsers as same-site in localhost contexts |

**Crucial distinction:**

- `https://spa.example.com` → `https://api.example.com` **requires CORS**, because it is cross-origin.
- Those two hosts can still be **same-site**, so a `SameSite=Lax` cookie on `api.example.com` **is not blocked merely because the request comes from an SPA on another hostname**.
- `https://frontend.other.test` → `https://api.example.com` is both **cross-origin and cross-site**; normal `Lax`/`Strict` cookies **will not accompany** cross-site fetches. `SameSite=None; Secure` may be needed, yet remains subject to third-party cookie blocking.

### 2.3. Cross-Origin Does Not Automatically Mean Third-Party Cookie

A cookie belonging to `api.example.com` is sent **to `api.example.com` itself** according to cookie scope. When the SPA is on same-site `spa.example.com`, many browsers treat the request as first-party/same-site for `SameSite` purposes even though it is cross-origin. When the SPA is on `frontend.other.test`, the API cookie falls under **third-party cookie** rules.

"First-party/third-party" terminology and storage/partitioning policies vary across browsers; never assume every browser behaves identically. Always test on the browsers your product supports.

### 2.4. A Same-Site Subdomain Is Not Automatically Trusted

If `blog.example.com` hosts untrusted content or is compromised, it can still be **same-site** with `api.example.com`. `SameSite=Lax` or `Strict` cookies could be sent to the API on requests triggered from the blog.

However, the **Same-Origin Policy** normally prevents the blog from reading the API's JSON CSRF token if CORS **does not** allow the blog's origin. Thus, a tight CORS allowlist and context-bound CSRF tokens are vital layers. **Never use `allowedOriginPatterns("*")` or blindly reflect `Origin`** so that any subdomain can read credentialed responses.

## 3. What Does CORS Actually Do?

### 3.1. The Browser Checks Headers on the API Response

The SPA sends a request:

~~~http
GET /api/me HTTP/1.1
Host: api.example.com
Origin: https://spa.example.com
Cookie: JSESSIONID=SESSION_A
~~~

The backend may respond:

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://spa.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
Content-Type: application/json

{"username":"alice"}
~~~

The browser allows SPA JavaScript to **read the response** only if CORS headers and credential mode match. The `Vary: Origin` header helps intermediate caches distinguish responses by `Origin`, especially when the server selects allowed origins dynamically per request.

**CORS is not user authentication.** Being on a CORS allowlist does not grant a website access to resources without a valid session/token and authorization. Conversely, overly permissive credentialed CORS allows external websites to read private user data when the browser sends the API's cookies.

### 3.2. Simple Requests vs. Preflight Requests

Some requests **are permitted by browsers without a preflight**, such as traditional HTML forms using matching methods and content types.

When JavaScript makes a cross-origin call with a **custom header** like `X-CSRF-TOKEN` or `Content-Type: application/json`, the browser typically sends a **CORS preflight** `OPTIONS` request first:

~~~http
OPTIONS /api/profile HTTP/1.1
Host: api.example.com
Origin: https://spa.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token
~~~

The preflight response returns the allowed policy:

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://spa.example.com
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: GET,POST,PUT,PATCH,DELETE,OPTIONS
Access-Control-Allow-Headers: Content-Type,X-CSRF-TOKEN
Access-Control-Max-Age: 1800
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
~~~

If the preflight passes, the browser then sends the actual request:

~~~http
POST /api/profile HTTP/1.1
Host: api.example.com
Origin: https://spa.example.com
Cookie: JSESSIONID=SESSION_A
Content-Type: application/json
X-CSRF-TOKEN: TOKEN_FOR_SESSION_A

{"displayName":"Alice New"}
~~~

**Do not treat OPTIONS as a business action requiring a logged-in user.** CORS preflight requests typically **do not carry the actual request's cookies/session credentials**, so if Spring Security enforces authentication before handling CORS, preflight returns `401`/redirect and the browser never sends the POST.

Spring Security must integrate **CORS before security session/authorization checks** for preflight requests.

### 3.3. A Passing Preflight Does Not Prove a Valid CSRF Token

CORS preflight only asks: *Is this Origin allowed to send a POST request with these headers?*

It **does not** send or validate the actual CSRF token value. After preflight succeeds, the actual POST still passes through `CsrfFilter`/`CsrfWebFilter`; a missing or invalid token is still rejected.

### 3.4. CORS Does Not Prevent Every State-Changing Request

Another origin can construct an HTML form:

~~~html
<!-- Risk model illustration in a test environment. -->
<form method="post" action="https://api.example.com/api/profile">
  <input type="hidden" name="displayName" value="Unwanted">
</form>
~~~

A form POST can be **dispatched** by the browser without needing CORS permission to read the response. If an authentication cookie is sent and the backend accepts the method/body, the server may already mutate state before the browser hides the response.

**Therefore:** Never use "CORS only allows our SPA" as a reason to disable CSRF on an API that accepts ambient cookies.

### 3.5. Whether Cookies Are Sent Also Depends on Fetch Credentials

The standard `fetch` default is `credentials: "same-origin"`. On **cross-origin** calls, the browser will not send cookies under this default—even if the cookie is `SameSite=Lax` and same-site.

The SPA must explicitly specify:

~~~javascript
const response = await fetch("https://api.example.com/api/me", {
  method: "GET",
  credentials: "include"
});
~~~

`credentials: "include"` only **tells the browser to consider sending cookies** and handling credentials on the response; it does not override `SameSite`, `Secure`, `Domain`, `Path`, third-party cookie blocking, or other storage policies.

**Never** use `mode: "no-cors"` as a "CORS fix." It typically makes responses **opaque** to JavaScript so you cannot read JSON/API statuses, nor does it provide CSRF protection.

## 4. CORS Rules When Using Cookies

### 4.1. Allowlist Only Controlled Origins

For a frontend at `https://spa.example.com`, the API should allow only **genuinely required and trusted** origins, such as the SPA itself:

~~~http
Access-Control-Allow-Origin: https://spa.example.com
Access-Control-Allow-Credentials: true
~~~

**Do not use**:

~~~http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
~~~

Browsers reject wildcard `*` as the allowed origin on **credentialed CORS responses**. Even if a server framework were forced to emit that header, it is a broken security design.

**Also never do this:**

~~~text
Request Origin: https://random-attacker.test
Access-Control-Allow-Origin: https://random-attacker.test
Access-Control-Allow-Credentials: true
~~~

when the server **blindly reflects any `Origin` without verifying an allowlist**. Whenever the browser sends an eligible cookie, the attacker origin can read private user data via misconfigured CORS.

### 4.2. Allow Only Needed Methods and Headers

An SPA using JSON REST calls and a CSRF header might require:

~~~text
Allowed origins:  https://spa.example.com
Allowed methods:  GET, POST, PUT, PATCH, DELETE, OPTIONS
Allowed headers:  Content-Type, X-CSRF-TOKEN
Allow credentials: true
Max age:          1800 seconds (example)
~~~

If the frontend sends `X-XSRF-TOKEN` with a cookie CSRF repository, permit that header name instead. If `Authorization` is present, review Bearer-token flows and include it only when the API genuinely uses it.

**Boundary:** CORS allowed methods/headers are not business authorization rules. The backend must still validate HTTP methods, permissions, CSRF tokens, and payloads.

### 4.3. Vary: Origin to Prevent Cache Poisoning

When an API serves multiple allowed origins and CORS headers vary by `Origin`, ensure responses include `Vary: Origin`. Preflights may also need to vary on `Access-Control-Request-Method` and `Access-Control-Request-Headers`.

For responses containing personal data or CSRF tokens, set `Cache-Control: no-store` or an appropriate non-shared cache policy; **`Vary` alone does not make private responses safe for public caches**.

### 4.4. Origins Must Match Scheme, Host, and Port Exactly

An allowlist entry for `https://spa.example.com` does not automatically allow:

- `http://spa.example.com` (different scheme);
- `https://spa.example.com:8443` (different port);
- `https://preview.spa.example.com` (different host);
- `https://evilspa.example.com` (untrusted domain);
- `https://another.example.com` (even if same-site).

You can list multiple **specific** origins if the product has multiple frontends. For dynamic preview deployments, use `allowedOriginPatterns` only when the pattern is **strictly constrained to domains you own/control**; never allow arbitrary origins or ports just to silence temporary dev errors.

## 5. API Cookies in a Cross-Origin SPA

### 5.1. HttpOnly Session Cookies Should Belong to the API Host

For example, the API issues:

~~~http
Set-Cookie: JSESSIONID=random-session-id; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Omitting `Domain` makes the cookie **host-only** for `api.example.com`, assuming the response comes from that API host. When the SPA at `spa.example.com` calls `https://api.example.com/api/me` with `credentials: "include"`, the browser can send that cookie **to `api.example.com`** if cookie policy allows.

The SPA **does not need** to read `JSESSIONID` via `document.cookie`. Never set `HttpOnly=false` on a session cookie merely because the frontend lives on a different hostname. The backend authenticates via the browser-attached cookie, while JavaScript calls `/api/me` to inspect authentication status.

### 5.2. Why Can't the Frontend Read the API's Host-Only Cookie?

JavaScript running on `spa.example.com` cannot read a **host-only** cookie of `api.example.com` via `document.cookie`. That is an expected boundary, not a misconfiguration.

The browser can still send the API's cookie **to the API host** when the request uses `credentials: "include"` and satisfies cookie policies. Keep these distinct:

- **JS reading cookies on the SPA origin:** Generally impossible for an API host-only cookie.
- **Browser attaching cookies on requests to the API origin:** Possible, depending on credentials mode and cookie policy.
- **Reading JSON responses from the API:** Requires the API to emit CORS headers for the right `Origin` and credentials.
- **CSRF token:** Can be issued separately in a JSON response over CORS to a trusted frontend; no need to read the session ID.

### 5.3. Cookie SameSite Across Architectures

| Model | Example | SameSite for API cookie | Notes |
|---|---|---|---|
| **Cross-origin, same-site** | `https://spa.example.com` → `https://api.example.com` | `Lax` or `Strict` can allow cookies on same-site requests | Still requires `credentials: "include"` and credentialed CORS |
| **Cross-origin, cross-site** | `https://frontend.other.test` → `https://api.example.com` | `Lax`/`Strict` normally withheld on cross-site fetch; `None; Secure` may be needed | Third-party cookie restrictions may still block even with `None` |
| **Same-origin via proxy** | `https://app.example.com` → `https://app.example.com/api` | `Lax` fits most web flows | Usually avoids CORS for same-origin fetches |
| **Local dev on different ports** | `http://localhost:5173` → `http://localhost:8080` | Typically same-site by hostname/scheme, yet cross-origin | `Secure`/localhost exceptions differ across browsers; never substitutes for HTTPS prod testing |

In modern browsers, `SameSite=None` requires `Secure`, yet **does not guarantee** third-party cookies will be accepted. Verify target browser support and product constraints.

### 5.4. Broad Cookie Domains Increase Risk

Never set `Domain=example.com` just so the SPA can read an API cookie. Broadening the domain exposes the cookie to many subdomains and can increase risks of **cookie injection**, cookie collisions, or blurred trust boundaries.

For session cookies, prefer host-only when architecture permits; consider the `__Host-` prefix (requiring `Secure`, `Path=/`, and no `Domain` in supporting browsers). If the SPA needs a CSRF token, serve it through a **tightly controlled CORS JSON API** rather than widening session cookie visibility.

### 5.5. Third-Party Cookie Blocking and Newer Mechanisms

When the SPA and API are **cross-site**, browsers may block or partition third-party cookies, with behavior varying across browser versions, user settings, and enterprise environments.

Mechanisms like **partitioned cookies (CHIPS)** or the **Storage Access API** can help specific scenarios, but are not drop-in universal replacements for classic cross-site sessions. Cookies partitioned by top-level site have **different session semantics** than unpartitioned cookies and require dedicated design and testing.

If an application needs broad cross-browser compatibility, consider a **same-origin reverse proxy** or a **BFF** to avoid depending on third-party cookie acceptance. Never "fix" it by disabling CSRF or opening credentialed CORS to every origin.

## 6. Integrating CSRF When an SPA Calls a Cross-Origin API

### 6.1. Why Does a Session-Cookie App Still Need CSRF?

Suppose the backend authenticates users via an ambient `JSESSIONID` cookie. Even if the API restricts response reading to `https://spa.example.com` via CORS, external sites can still fire certain requests via HTML forms or navigations without reading the response.

A **CSRF token** forces write requests to carry a value retrieved from a source that a cross-origin attacker **normally cannot read**, and actively submitted in a form field or header. In a cross-origin SPA flow:

1. The browser sends `GET https://api.example.com/api/csrf` with `credentials: "include"`.
2. The API returns JSON containing the header name and token issued for the **current session**, with CORS headers permitting only `https://spa.example.com`.
3. After the browser enforces CORS, the SPA reads the JSON and stores the token in memory.
4. On POST/PUT/PATCH/DELETE, the SPA sends the **CSRF header** while the browser attaches the session cookie automatically.
5. `CsrfFilter` or `CsrfWebFilter` compares the submitted token against the expected token per repository/request handler.
6. If missing or invalid, the server rejects the request **before any business write commits**.

~~~mermaid
flowchart TD
    A[SPA loads on spa.example.com] --> B[GET api.example.com/api/csrf, credentials include]
    B --> C{Did browser send/receive session cookie?}
    C -->|Yes and CORS valid| D[SPA reads issued JSON token]
    C -->|Cookie blocked| E[Address cookie/session policy or change architecture]
    D --> F[POST /api/profile with X-CSRF-TOKEN]
    F --> G{CORS preflight allowed?}
    G -->|No| H[Browser does not send actual request]
    G -->|Yes| I[POST reaches Spring API with cookie per policy]
    I --> J{Cookie/auth and CSRF token valid?}
    J -->|No| K[401, 403, or other policy; no data written]
    J -->|Yes| L[Authorization + business validation]
    L --> M[Execute update and return response]
~~~

This diagram simplifies cookies and preflights; **CORS, authentication, authorization, and CSRF each have distinct failure causes**, so never equate every `403` status with CSRF.

### 6.2. The Token Endpoint Must Not Open Credentialed CORS to All Websites

`GET /api/csrf` may need to be reachable before login to obtain a token for `POST /api/login`. Making the endpoint **`permitAll`** does not mean arbitrary origins should be allowed to read a session's token.

A safer design:

- Allow only the **trusted SPA origin(s)** to read the token via CORS.
- Emit `Cache-Control: no-store`; never let CDNs cache user-specific tokens.
- Never put tokens or session IDs into URLs, logs, or analytics.
- Generate tokens using the real Spring Security repository/request handler, **never hardcoded**.
- On login, logout, or session timeout, refresh the frontend token for the new session.
- Defend against **XSS on the SPA origin**: if an attacker runs JavaScript inside a CORS-allowlisted origin, they can read valid tokens and invoke the API just like legitimate frontend code.

### 6.3. Why Issue the Token via JSON Instead of Reading an API Cookie?

When the SPA is at `spa.example.com` and the API is at `api.example.com`:

- The API's **host-only session cookie** should stay `HttpOnly` and **unreadable by SPA JS**.
- With `CookieCsrfTokenRepository.withHttpOnlyFalse()`, an `XSRF-TOKEN` cookie scoped only to the API host **cannot be read by JS on the SPA origin**.
- Sharing a CSRF cookie across `Domain=example.com` lets JS read it, yet expands cookie scope and introduces risks of sibling-subdomain attacks, cookie injection, and duplicate cookies; **never expose the session ID to frontend JS**.
- A **JSON token endpoint behind a strict CORS allowlist** delivers the token to the SPA without relaxing session or CSRF cookie scope.

Consequently, the primary flow here uses a **synchronizer token in `HttpSession`/`WebSession`**, exposed via JSON to allowlisted origins. Cookie-based CSRF remains useful in other architectures when evaluated independently.

### 6.4. Masked, Deferred, and Raw Tokens

Modern Spring Security Servlet often uses `XorCsrfTokenRequestAttributeHandler`, returning an **XOR-masked** representation when accessed for responses to mitigate compression side-channel leaks like BREACH.

~~~text
Raw expected token in session A: R
GET /api/csrf #1 -> submitted token M1 = mask(R, random1)
GET /api/csrf #2 -> submitted token M2 = mask(R, random2)

M1 may differ from M2.
Handler decodes submitted M1/M2 and compares against R.
~~~

Tests should submit the **value actually returned by the endpoint** with its corresponding `headerName`, rather than expecting the JSON token to equal the raw session token.

With deferred tokens, merely loading static SPA files does not create a token; `GET /api/csrf` must **access the token** to trigger generation/loading when needed. In WebFlux, the `Mono<CsrfToken>` publisher must be subscribed to in the reactive pipeline.

If you choose a cookie CSRF model where the SPA reads a **raw token** and sends `X-XSRF-TOKEN`, a handler expecting only XOR-masked tokens may reject it. Configure a request handler matching your framework version's raw/masked flow instead of disabling CSRF.

## 7. Servlet: Configuring Spring Security CORS and Sessions in Order

### 7.1. CORS Configuration Source with an Explicit Allowlist

The example below uses **Spring MVC/Servlet**, not WebFlux's `org.springframework.web.cors.reactive.*` classes.

~~~java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
class ServletCorsConfig {

    @Bean
    UrlBasedCorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cors = new CorsConfiguration();

        // Exact scheme + hostname + port of the production SPA.
        cors.setAllowedOrigins(List.of("https://spa.example.com"));

        cors.setAllowedMethods(List.of(
            "GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"));

        // Only headers the SPA actually needs to send.
        cors.setAllowedHeaders(List.of(
            "Content-Type", "X-CSRF-TOKEN"));

        // Allow browser to include cookies in cross-origin fetches.
        cors.setAllowCredentials(true);

        // Browser preflight cache duration per browser policy.
        cors.setMaxAge(1800L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();

        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }
}
~~~

Wiring `CorsConfigurationSource` into Spring Security ensures CORS runs before credential-requiring protections when the right chain matches.

**Never** configure `allowedOrigins("*")` with `allowCredentials(true)`, or use `allowedOriginPatterns("*")` to "fix errors" without restricting origins. `setMaxAge` only caches **preflight permissions**, not session cookie or CSRF token lifetimes.

If production has multiple organization-owned SPA origins, list each explicitly. Dynamic preview origins should only be permitted if the **domain pattern guarantees ownership/trust** and XSS/CORS token-leakage risks are reviewed.

### 7.2. SecurityFilterChain Preserving CSRF on POST

This example is for an API **using `HttpSession` cookies**, Spring Security form login, and a frontend expecting JSON/status codes rather than HTML redirects.

~~~java
import jakarta.servlet.http.HttpServletResponse;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.authentication.HttpStatusEntryPoint;
import org.springframework.security.web.csrf.HttpSessionCsrfTokenRepository;

@Configuration
class ServletApiSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {

        return http
            // Handles CORS including preflights without session cookies.
            .cors(Customizer.withDefaults())

            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers(HttpMethod.GET, "/api/csrf").permitAll()
                .requestMatchers(HttpMethod.POST, "/api/login").permitAll()
                .anyRequest().authenticated()
            )

            .formLogin(form -> form
                .loginProcessingUrl("/api/login")
                .successHandler((request, response, authentication) ->
                    response.setStatus(
                        HttpServletResponse.SC_NO_CONTENT))
                .failureHandler((request, response, exception) ->
                    response.sendError(
                        HttpServletResponse.SC_UNAUTHORIZED))
            )

            .logout(logout -> logout
                .logoutUrl("/api/logout")
                .logoutSuccessHandler((request, response, authentication) ->
                    response.setStatus(
                        HttpServletResponse.SC_NO_CONTENT))
            )

            .exceptionHandling(errors -> errors
                .authenticationEntryPoint(
                    new HttpStatusEntryPoint(HttpStatus.UNAUTHORIZED))
            )

            // Keep CSRF for cookie-authenticated POST/PUT/PATCH/DELETE.
            .csrf(csrf -> csrf.csrfTokenRepository(
                new HttpSessionCsrfTokenRepository()
            ))

            .build();
    }
}
~~~

**Conditions for this example:**

- `ServletCorsConfig` in Section 7.1 and `ServletApiSecurityConfig` belong to **one Servlet configuration**, without accidentally creating competing `SecurityFilterChain` beans.
- The project needs Spring Security Web/Servlet, a real authentication provider/user store, and business controllers.
- `.cors(Customizer.withDefaults())` looks up the matching `CorsConfigurationSource`. With multiple CORS sources or custom setups, **wire the source explicitly** to the chain instead of relying on auto-selection.
- `/api/login` **`permitAll` does not skip CSRF**. Spring Security's form-login filter expects **form-urlencoded** `username`/`password` by default; JSON login requires a custom converter/filter.
- When logout is CSRF-protected, `POST /api/logout` must include a token.
- `204 No Content` is the frontend response contract here. OAuth2/OIDC or redirect-based flows use their own contracts rather than blindly returning 204.
- `HttpStatusEntryPoint(401)` gives unauthenticated API callers a cleaner response than a login redirect; `403` may indicate either CSRF or missing permissions. If the app serves both MVC HTML and APIs, separate entry points with matchers instead of applying one globally.
- Never call `csrf.disable()` simply because the API exchanges JSON or because CORS is configured.

### 7.3. Spring Boot Cookie Settings on the Servlet API

A production app called directly by browsers over an HTTPS public API hostname:

~~~yaml
# application.yml (Servlet)
server:
  servlet:
    session:
      cookie:
        secure: true
        http-only: true
        same-site: lax
~~~

`same-site: lax` fits the **same-site cross-origin** case `spa.example.com` → `api.example.com` over HTTPS when cookie policy allows. When frontend and API are cross-site, `lax` is generally withheld on cross-site fetches, so `none` with `secure: true` may be required:

~~~yaml
# Consider only in architectures genuinely requiring cross-site cookies.
server:
  servlet:
    session:
      cookie:
        secure: true
        http-only: true
        same-site: none
~~~

**Do not treat this as a guaranteed fix** when browsers block third-party cookies. If using Spring Session or a custom cookie serializer, actual cookies may be emitted by that component; inspect real `Set-Cookie` headers in Network DevTools rather than relying solely on YAML.

Here **`Domain=example.com` is intentionally omitted**: a host-only API cookie is sufficient for the browser to send to the API host. If running behind an HTTPS reverse proxy, configure trusted forwarded headers/host at the edge; never trust arbitrary `X-Forwarded-*` headers from the Internet.

### 7.4. Servlet GET /api/csrf Returning Uncached JSON

~~~java
import java.util.Map;

import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ServletCsrfApi {

    @GetMapping("/api/csrf")
    ResponseEntity<Map<String, String>> csrf(CsrfToken csrfToken) {
        // Access token to resolve deferred loading.
        String submittedToken = csrfToken.getToken();

        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(Map.of(
                "headerName", csrfToken.getHeaderName(),
                "parameterName", csrfToken.getParameterName(),
                "token", submittedToken
            ));
    }
}
~~~

This GET can be called **before login**. It issues a token in the anonymous session context to protect `POST /api/login`. After successful authentication, that token may be invalidated, so the frontend must fetch a new token.

Sample response when the browser permits cookies:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Access-Control-Allow-Origin: https://spa.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
Set-Cookie: JSESSIONID=...; Path=/; Secure; HttpOnly; SameSite=Lax

{"headerName":"X-CSRF-TOKEN","parameterName":"_csrf","token":"SUBMITTED_VALUE"}
~~~

`Set-Cookie` appears only when a cookie is created or rotated; browsers do not require it on every response. `SUBMITTED_VALUE` illustrates the handler-emitted token representation, **never a hardcoded secret**. Never enable public caching on this endpoint.

### 7.5. Servlet /api/me and POST /api/profile APIs

~~~java
import java.security.Principal;
import java.util.Map;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
class ServletProfileApi {

    private final ProfileService profiles;

    ServletProfileApi(ProfileService profiles) {
        this.profiles = profiles;
    }

    @GetMapping("/api/me")
    Map<String, String> me(Principal principal) {
        return Map.of("username", principal.getName());
    }

    record UpdateProfile(String displayName) {}

    @PostMapping("/api/profile")
    ResponseEntity<Void> update(
            Principal principal,
            @RequestBody UpdateProfile input) {

        String name = input.displayName();

        if (name == null || name.isBlank() || name.length() > 80) {
            throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST, "Invalid name");
        }

        // Service must enforce user/resource authorization.
        profiles.renameIfAuthorized(principal.getName(), name);
        return ResponseEntity.noContent().build();
    }
}
~~~

`ProfileService` is a **hypothetical service you must implement**, not a built-in Spring API. Real applications must add persistence/transactions, input validation, per-resource authorization, and auditing. The POST request passes through the CSRF filter **before** reaching the controller.

### 7.6. Do Not Use JWT-in-Cookie as an Excuse to Disable CSRF

If a team switches from `JSESSIONID` to a JWT access token stored in a cookie:

~~~http
Set-Cookie: ACCESS_TOKEN=jwt; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

the browser still **attaches the cookie automatically** on eligible requests. Signed JWTs and a stateless backend **do not eliminate CSRF risk**. Write requests authenticated via cookies still need token/defense evaluation.

This differs from an API that **accepts only an explicit JS-attached Bearer header** with zero cookie, HTTP Basic, or BFF session fallback. Never assume "we use an SPA and JWT" is sufficient grounds to turn off CSRF.

## 8. SPA JavaScript: credentials: "include" and the CSRF Header

### 8.1. A Cross-Origin Helper That Validates the Target Origin

For same-site cross-origin setups:

~~~javascript
// api-client.js — SPA running on https://spa.example.com.
const API_ORIGIN = "https://api.example.com";

// Token issued by the API for the current session; never log or put in URLs.
let csrfState = null;

function apiUrl(path) {
  if (typeof path !== "string" || !path.startsWith("/api/")) {
    throw new Error("API path must start with /api/");
  }

  const url = new URL(path, API_ORIGIN);

  // Prevent accidentally sending cookies/tokens outside the chosen API origin.
  if (url.origin !== API_ORIGIN
      || !url.pathname.startsWith("/api/")) {
    throw new Error("Disallowed API URL");
  }

  return url.toString();
}

async function loadCsrfToken() {
  const response = await fetch(apiUrl("/api/csrf"), {
    method: "GET",
    mode: "cors",
    credentials: "include",
    cache: "no-store"
  });

  if (!response.ok) {
    throw new Error("GET CSRF token failed: " + response.status);
  }

  const result = await response.json();

  if (!result.token || result.headerName !== "X-CSRF-TOKEN") {
    throw new Error("CSRF response does not match SPA config");
  }

  csrfState = {
    token: result.token,
    headerName: result.headerName
  };

  return csrfState;
}

async function apiFetch(path, options = {}) {
  const method = (options.method ?? "GET").toUpperCase();
  const safeMethods = new Set(["GET", "HEAD", "OPTIONS", "TRACE"]);
  const headers = new Headers(options.headers ?? {});

  if (!safeMethods.has(method)) {
    if (!csrfState) {
      await loadCsrfToken();
    }

    headers.set(csrfState.headerName, csrfState.token);
  }

  return fetch(apiUrl(path), {
    ...options,
    method,
    mode: "cors",
    credentials: "include",
    headers
  });
}

function clearCsrfState() {
  csrfState = null;
}
~~~

**Limitations of this helper:**

- It describes a session-cookie API. Bearer-only APIs follow a different credential flow.
- Sending POST with `X-CSRF-TOKEN` triggers a browser preflight because it is not a CORS-safelisted header; the server must permit the method, header, and origin.
- Never store session IDs in JS; the `HttpOnly` cookie is managed by the browser.
- Never use `mode: "no-cors"` to hide errors; the client needs to read JSON and status codes.
- Never blindly retry arbitrary POSTs on `403`, especially non-idempotent operations; the failure may be CSRF or authorization.
- Paths are pinned to the configured API origin; never pass untrusted user-supplied URLs unchecked.
- An XSS script running on the **CORS-allowlisted SPA origin** can read the token and invoke the API. Combine XSS prevention, CSP, and strict script governance.

### 8.2. Logging In via Form POST from an SPA UI

When the server uses Spring Security `formLogin` as in Section 7.2, the browser sends a form-urlencoded body:

~~~javascript
async function login(username, password) {
  // Token issued for the pre-login context.
  await loadCsrfToken();

  const form = new URLSearchParams({ username, password });

  const response = await apiFetch("/api/login", {
    method: "POST",
    body: form
  });

  if (response.status !== 204) {
    throw new Error("Login failed: HTTP " + response.status);
  }

  // Authentication may invalidate the pre-login token.
  clearCsrfState();
  await loadCsrfToken();

  return readCurrentUser();
}

async function readCurrentUser() {
  const response = await apiFetch("/api/me", { method: "GET" });

  if (response.status === 401) {
    return null;
  }

  if (!response.ok) {
    throw new Error("Failed to load user: HTTP " + response.status);
  }

  return response.json();
}
~~~

Passing `URLSearchParams` as the `fetch` body automatically sets `Content-Type: application/x-www-form-urlencoded;charset=UTF-8`, matching `formLogin`.

Note a **cross-origin** subtlety: even though `application/x-www-form-urlencoded` is normally a simple content type, adding the **custom CSRF header** causes the browser to send an **OPTIONS preflight before POST**. The preflight **carries no session cookie**, so CORS must still allow the header and method.

If login returns `204` yet `GET /api/me` immediately returns `401`, investigate whether the browser accepted and returned the login cookie, whether the session store works, and whether frontend and backend are truly same-site. Never disable CSRF to "fix" `401`.

### 8.3. JSON POST to Update Profile

~~~javascript
async function renameProfile(displayName) {
  const response = await apiFetch("/api/profile", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ displayName })
  });

  if (response.status === 401) {
    throw new Error("Unauthenticated or session expired");
  }

  if (response.status === 403) {
    throw new Error("Rejected: check CSRF token and permissions");
  }

  if (!response.ok) {
    throw new Error("Update failed: HTTP " + response.status);
  }
}
~~~

A JSON body and `X-CSRF-TOKEN` require a preflight in cross-origin contexts. Within an authenticated session, the server must still return `403` when a protected POST has a missing or invalid CSRF token, even when CORS headers are valid.

### 8.4. Logout via POST with CSRF Token

~~~javascript
async function logout() {
  const response = await apiFetch("/api/logout", {
    method: "POST"
  });

  if (!response.ok) {
    throw new Error("Logout failed: HTTP " + response.status);
  }

  clearCsrfState();

  // Fetch a fresh token if the SPA stays on a login view needing post-logout POSTs.
  await loadCsrfToken();
}
~~~

Never design `GET /api/logout` to log users out immediately: a cross-site top-level GET can carry a `SameSite=Lax` cookie, exposing the app to logout CSRF.

### 8.5. SPA Lifecycle: Loading, 401, 403, and Expired Sessions

Typical startup flow:

~~~text
SPA load
  -> GET /api/csrf (credentials include, CORS)
  -> GET /api/me
      -> 200: display user
      -> 401: show login form
  -> POST /api/login with pre-login CSRF
      -> success: fetch fresh CSRF token then GET /api/me
  -> POST /api/profile with active CSRF
  -> POST /api/logout with active CSRF
      -> success: clear UI state and fetch anonymous token if needed
~~~

In browsers, a **CORS error** can surface before JavaScript ever sees an HTTP status code; that usually signals a preflight/header/policy failure, unlike an HTTP `401`/`403` response that the browser allowed JS to read.

### 8.6. Never Assume Cookies Are Sent Just Because Fetch Succeeded

Even with `fetch(..., {credentials:"include"})` and valid CORS, cookies are **not guaranteed** to travel. With cross-site cookies, browsers may block third-party cookies:

- `GET /api/csrf` creates session A, yet the cookie is dropped;
- `POST /api/login` arrives as a separate session or without the pre-auth session cookie;
- The CSRF token bound to session A is rejected because the server sees session B or no session;
- `GET /api/me` keeps returning 401 even though an earlier login step appeared to succeed.

**Correct response:** Inspect `Cookie`/`Set-Cookie` and browser policies, then reconsider the architecture. Never merely loosen CORS or turn off CSRF.

## 9. Login, Logout, and Session Lifecycle in a Cross-Origin Architecture

### 9.1. Protect POST Login Before Authentication

Login CSRF can force a victim's browser to log into an attacker-controlled account or manipulate session state unexpectedly. Therefore, `POST /api/login` **should not be exempted from CSRF merely because the user is unauthenticated**.

When the frontend needs a token prior to login, `GET /api/csrf` can establish a pre-authentication session. Because the browser must preserve that cookie from GET to POST, CORS credentials and cookie policies must already work **before the user logs in**.

### 9.2. Session Fixation and Token Rotation After Login

Upon successful authentication, Spring Security applies session fixation protection, which may rotate the session ID. Some mechanisms also clear/refresh expected CSRF tokens at login/logout boundaries.

As a result, a pre-login token **may become invalid** after login. The SPA should call the token endpoint again and update its state for the new session.

Never pass the session ID in URLs, hidden fields, or `localStorage` to "sync" with the frontend. The browser handles cookies automatically; the server manages sessions and tokens in its repository.

### 9.3. Post-Logout and Open Tabs

Logging out in one tab invalidates the old session cookie/token, while another tab still displays pre-logout UI. Subsequent requests from the stale tab can return `401`/`403`.

The proper UX is to clear client state, inform the user the session ended, and prompt re-login—never accept stale tokens or disable CSRF for lingering tabs.

### 9.4. OAuth2/OIDC, SSO, and Callbacks

An SPA may authenticate through an external Identity Provider. Distinguish carefully among:

- **CORS** for API calls made by JavaScript;
- **Session `SameSite` cookies** storing authorization request/state across browser redirects;
- **OAuth `state`, PKCE, and `nonce`** (depending on flow) protecting the sign-in handshake;
- **CSRF tokens** protecting post-login business POSTs using session cookies.

If using a cross-site **`form_post`** callback, `SameSite=Lax` cookies may be omitted on the POST callback. Do not switch all cookies to `None` or turn off CSRF without analyzing the flow; consider dedicated state storage or an architecture tailored to that flow.

## 10. Notes on CookieCsrfTokenRepository in a Cross-Origin SPA

Some SPA frameworks expect this pattern:

~~~http
Set-Cookie: XSRF-TOKEN=raw-token; Path=/; Secure; SameSite=Lax
~~~

The client reads `XSRF-TOKEN` via `document.cookie` and sends `X-XSRF-TOKEN`. This **does not work automatically** across two host-only hostnames:

~~~text
SPA JavaScript on spa.example.com
Host-only XSRF-TOKEN cookie on api.example.com
=> JS on spa.example.com cannot read api.example.com's cookie
~~~

Options:

1. **Prefer the JSON flow:** GET `https://api.example.com/api/csrf` with CORS credentials, receive the token in JSON, and send it in a header; keep the session cookie host-only/`HttpOnly`.
2. **Intentionally share the CSRF cookie across the registrable domain:** requires analyzing sibling-subdomain risks, cookie injection, duplicate cookies, and raw/masked request handlers; **never share the session ID** with frontend JS.
3. **Move to same-origin via proxy:** frontend and API share one host, simplifying cookie and token transport.
4. **BFF:** the browser talks to a same-origin BFF using session cookies; the BFF calls resource APIs server-side with credentials, while enforcing CSRF between browser and BFF.

**Never assume** default `CookieCsrfTokenRepository` implements a session-bound signed double-submit HMAC. If signed double-submit is required, explicitly design and verify signatures, session binding, and cookie scope.

## 11. CSP, HSTS, and Dual-Origin Security

### 11.1. CSP Must Declare connect-src for the API Origin

CSP is served on the **SPA's HTML** at `https://spa.example.com`, for example:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self'; connect-src 'self' https://api.example.com; object-src 'none'; base-uri 'self'; frame-ancestors 'none'
~~~

`connect-src` restricts the network endpoints SPA JavaScript is allowed to contact. However, **CSP does not replace CORS**: the API still needs to permit the SPA origin via CORS if the frontend reads responses.

Real frontends may use analytics, WebSockets, fonts, CDNs, or inline scripts, so production CSP must reflect actual resources. This sample policy is not optimal for every build. Evaluate nonces/hashes, Trusted Types, and removing unsafe DOM sinks to reduce XSS risk.

### 11.2. HSTS and HTTPS on Both SPA and API

Because the SPA and API run on **two hosts**, ensure valid HTTPS and certificates on both. HSTS is cached per host and policy; evaluate `includeSubDomains` and preload very carefully.

If the SPA runs on HTTPS while the API URL uses HTTP, browsers can block mixed content and `Secure` cookies will not work as expected. Never "fix" this by disabling `Secure` in production.

### 11.3. Reverse Proxy, Forwarded Headers, and Cookie Scope

If the API sits behind an HTTPS gateway:

~~~text
Browser --HTTPS--> api.example.com (proxy)
                            |
                            +--Internal HTTP--> Spring API
~~~

The backend may need trusted `Forwarded`/`X-Forwarded-Proto`/`X-Forwarded-Host` headers to generate accurate redirects and cookies for the public scheme/host. Never expose the upstream directly to Internet clients or accept spoofed forwarded headers.

When the CORS allowlist specifies `https://spa.example.com`, verify the API receives the browser's `Origin` and emits `Access-Control-Allow-Origin` on the **final proxied response**. A proxy stripping CORS or CSRF headers will break integration.

### 11.4. Response Headers Must Match Each Response Producer

| Response | Headers/policies to verify |
|---|---|
| SPA HTML from `spa.example.com` | CSP (including `connect-src`), `frame-ancestors`, `index.html` caching, HSTS |
| SPA JS/CSS assets | MIME/`nosniff`, fingerprinted caching, never return HTML for missing assets |
| API `/api/csrf` | Trusted-origin CORS + credentials, `Cache-Control: no-store`, session-isolated token |
| API `/api/me` | CORS, authentication/authorization, private/`no-store` cache policy |
| API POST login/logout/profile | CORS preflight and actual responses, CSRF filter, session cookie, `no-store` |
| API redirects/errors | No unexpected HTML login pages; CORS headers present so frontend can read errors |
| Proxy error pages | Accurate status codes without exposing internal topology |

**A strong CSP on API JSON does not protect SPA HTML on another origin.** Likewise, CORS headers on SPA HTML do not satisfy CORS for API resources.

## 12. Reactive/WebFlux: CORS, WebSession, and CSRF Tokens

### 12.1. Similarities and Differences from Servlet

The browser model **does not change** when switching the backend from Spring MVC to Spring WebFlux: `spa.example.com` still sends cross-origin requests to `api.example.com`; JavaScript still uses `credentials: "include"`, the API still sets CORS for the allowed origin, and session cookies still follow browser policy.

The backend classes differ:

| Role | Servlet / Spring MVC | Reactive / Spring WebFlux |
|---|---|---|
| Security builder | `HttpSecurity` | `ServerHttpSecurity` |
| Security chain | `SecurityFilterChain` | `SecurityWebFilterChain` |
| CSRF filter | `CsrfFilter` | `CsrfWebFilter` |
| Session-based CSRF repository | `HttpSessionCsrfTokenRepository` | `WebSessionServerCsrfTokenRepository` |
| Session | `HttpSession` | `WebSession` |
| CORS configuration source | `org.springframework.web.cors.UrlBasedCorsConfigurationSource` | `org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource` |
| CORS integration | `http.cors(...)` | `http.cors(...)` with Reactive source |
| Request context | Servlet request/response | `ServerWebExchange` |
| Token publisher | `CsrfToken` request attribute/argument | Typically `Mono<CsrfToken>` on an exchange attribute |
| Testing | `MockMvc` | `WebTestClient` |

Never import the **Servlet CORS source** into a WebFlux app or vice versa; the class names are nearly identical across different packages.

### 12.2. Reactive CORS Source

~~~java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.reactive.CorsConfigurationSource;
import org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource;

@Configuration
class ReactiveCorsConfig {

    @Bean
    CorsConfigurationSource reactiveCorsSource() {
        CorsConfiguration cors = new CorsConfiguration();

        cors.setAllowedOrigins(List.of("https://spa.example.com"));
        cors.setAllowedMethods(List.of(
            "GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"));
        cors.setAllowedHeaders(List.of(
            "Content-Type", "X-CSRF-TOKEN"));
        cors.setAllowCredentials(true);
        cors.setMaxAge(1800L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();

        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }
}
~~~

This CORS source only takes effect when wired into the WebFlux handler/security chain. Avoid registering a redundant `CorsWebFilter` **alongside** Spring Security CORS integration without checking filter ordering and duplicate headers. Below, **Spring Security CORS integration** directly uses this source.

### 12.3. SecurityWebFilterChain: Preflight Before Authentication

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.csrf.WebSessionServerCsrfTokenRepository;
import org.springframework.security.web.server.util.matcher.PathPatternParserServerWebExchangeMatcher;
import org.springframework.web.cors.reactive.CorsConfigurationSource;
import reactor.core.publisher.Mono;

@Configuration
@EnableWebFluxSecurity
class ReactiveApiSecurityConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(
            ServerHttpSecurity http,
            CorsConfigurationSource corsSource) {

        return http
            // Reactive CORS handles preflight before auth session checks.
            .cors(cors -> cors.configurationSource(corsSource))

            .authorizeExchange(auth -> auth
                .pathMatchers(HttpMethod.GET, "/api/csrf").permitAll()
                .pathMatchers(HttpMethod.POST, "/api/login").permitAll()
                .anyExchange().authenticated()
            )

            .formLogin(form -> form
                .requiresAuthenticationMatcher(
                    new PathPatternParserServerWebExchangeMatcher(
                        "/api/login", HttpMethod.POST))
                .authenticationSuccessHandler(
                    (exchange, authentication) -> {
                        exchange.getExchange().getResponse()
                            .setStatusCode(HttpStatus.NO_CONTENT);
                        return Mono.empty();
                    })
                .authenticationFailureHandler(
                    (exchange, exception) -> {
                        exchange.getExchange().getResponse()
                            .setStatusCode(HttpStatus.UNAUTHORIZED);
                        return Mono.empty();
                    })
            )

            .logout(logout -> logout
                .requiresLogout(
                    new PathPatternParserServerWebExchangeMatcher(
                        "/api/logout", HttpMethod.POST))
                .logoutSuccessHandler((exchange, authentication) -> {
                    exchange.getExchange().getResponse()
                        .setStatusCode(HttpStatus.NO_CONTENT);
                    return Mono.empty();
                })
            )

            .exceptionHandling(errors -> errors
                .authenticationEntryPoint((exchange, exception) -> {
                    exchange.getResponse()
                        .setStatusCode(HttpStatus.UNAUTHORIZED);
                    return exchange.getResponse().setComplete();
                })
            )

            // WebSession cookie is an ambient credential: never disable CSRF.
            .csrf(csrf -> csrf.csrfTokenRepository(
                new WebSessionServerCsrfTokenRepository()
            ))

            .build();
    }
}
~~~

**Conditions and limits:**

- This is a **Reactive example**; never drop it into a Servlet app alongside `HttpSecurity`.
- Handler/matcher method details can vary slightly across Spring Security versions; verify signatures against your target version.
- Application user store/service and reactive dependencies must be configured.
- Traditional form login expects `application/x-www-form-urlencoded`; JSON login requires a custom authentication converter.
- Cookieless `OPTIONS` preflights must still be handled by CORS policy; the subsequent actual POST is subject to CSRF and authorization.
- `401`/`204` responses are an illustrative SPA contract; if the app uses default redirects or OAuth2 flows, align responses accordingly.
- For Reactive logout, clearing `SecurityContext` vs. **invalidating the entire `WebSession`** may differ from Servlet defaults. If full `WebSession` invalidation is required, add the appropriate handler (e.g., `WebSessionServerLogoutHandler`) and verify post-logout state.
- Ensure `/api/**` matchers do not accidentally leave cookie-based endpoints uncovered if more security chains are added later.

### 12.4. Reactive CSRF Endpoint Subscribing to the Publisher

~~~java
import java.util.Map;

import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;

import reactor.core.publisher.Mono;

@RestController
class ReactiveCsrfApi {

    @GetMapping("/api/csrf")
    Mono<ResponseEntity<Map<String, String>>> csrf(
            ServerWebExchange exchange) {

        Mono<CsrfToken> csrf =
            exchange.getAttribute(CsrfToken.class.getName());

        return csrf.map(token -> ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(Map.of(
                "headerName", token.getHeaderName(),
                "parameterName", token.getParameterName(),
                "token", token.getToken()
            )));
    }
}
~~~

This example assumes `CsrfWebFilter` placed `Mono<CsrfToken>` on `ServerWebExchange`. Returning the publisher in the pipeline resolves deferred tokens; never call `block()` inside a controller.

If the application uses a custom request handler or token provider, verify how tokens are exposed on the exchange. The JSON response must be readable only by trusted frontend origins via CORS and carry a `no-store` cache policy.

### 12.5. Reactive API Reading User and Updating Profile

~~~java
import java.util.Map;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.web.server.ServerWebExchange;

import reactor.core.publisher.Mono;

@RestController
class ReactiveProfileApi {

    private final ReactiveProfileService profiles;

    ReactiveProfileApi(ReactiveProfileService profiles) {
        this.profiles = profiles;
    }

    @GetMapping("/api/me")
    Mono<Map<String, String>> me(ServerWebExchange exchange) {
        return exchange.getPrincipal()
            .map(p -> Map.of("username", p.getName()));
    }

    record UpdateProfile(String displayName) {}

    @PostMapping("/api/profile")
    Mono<ResponseEntity<Void>> update(
            ServerWebExchange exchange,
            @RequestBody Mono<UpdateProfile> input) {

        return Mono.zip(exchange.getPrincipal(), input)
            .flatMap(pair -> {
                String displayName = pair.getT2().displayName();

                if (displayName == null || displayName.isBlank()
                        || displayName.length() > 80) {
                    return Mono.error(new ResponseStatusException(
                        HttpStatus.BAD_REQUEST, "Invalid name"));
                }

                return profiles.renameIfAuthorized(
                        pair.getT1().getName(), displayName)
                    .thenReturn(ResponseEntity.noContent().build());
            });
    }
}
~~~

`ReactiveProfileService` is a **hypothetical service** returning `Mono<Void>`; real apps must enforce authorization, validation, and non-blocking storage or properly isolated blocking calls.

### 12.6. WebSession Cookies Over HTTPS

With `CookieWebSessionIdResolver` on a Spring Framework version supporting `addCookieInitializer`:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.server.session.CookieWebSessionIdResolver;
import org.springframework.web.server.session.WebSessionIdResolver;

@Configuration
class ReactiveCookieConfig {

    @Bean
    WebSessionIdResolver webSessionIdResolver() {
        CookieWebSessionIdResolver resolver =
            new CookieWebSessionIdResolver();

        resolver.setCookieName("SESSION");
        resolver.addCookieInitializer(cookie -> cookie
            .path("/")
            .httpOnly(true)
            .secure(true)
            .sameSite("Lax"));

        return resolver;
    }
}
~~~

In the **same-site cross-origin** scenario, `SameSite=Lax` cookies can be sent by browsers when `credentials: "include"`, HTTPS, and other policies align. When SPA and API are cross-site, re-evaluate `None`/`Secure` and third-party cookie blocking.

If using **Spring Session**, a custom serializer, or a separate `WebSessionIdResolver`, cookie issuance may happen there instead. Inspect the actual `Set-Cookie` header rather than assuming this bean is always authoritative.

## 13. Testing CORS/CSRF on Servlet with MockMvc

### 13.1. Test Suites Must Separate Two Question Groups

**Group A — CORS:** Origin `https://spa.example.com` is allowed to preflight and read actual responses per policy; untrusted origins must never receive credentialed CORS permissions.

**Group B — CSRF:** With the same principal, payload, and session, a write request with a **valid token** passes CSRF, whereas **missing/invalid tokens** are rejected with zero side effects.

A passing CORS test does not prove CSRF tokens work; `with(csrf())` does not simulate browser `SameSite` cookie rules or CORS response visibility.

### 13.2. MockMvc: Allowed vs. Blocked Preflight

Assuming `CorsConfigurationSource` from Section 7.1 is wired into Spring Security:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.options;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class CorsServletPreflightTests {

    @Autowired MockMvc mvc;

    @Test
    void allowedSpaPreflightDoesNotRequireLoginCookie()
            throws Exception {

        mvc.perform(options("/api/profile")
                .header(HttpHeaders.ORIGIN, "https://spa.example.com")
                .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD, "POST")
                .header(HttpHeaders.ACCESS_CONTROL_REQUEST_HEADERS,
                    "content-type,x-csrf-token"))
            .andExpect(status().isOk())
            .andExpect(header().string(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN,
                "https://spa.example.com"))
            .andExpect(header().string(
                HttpHeaders.ACCESS_CONTROL_ALLOW_CREDENTIALS, "true"));
    }

    @Test
    void untrustedOriginIsNotAllowed() throws Exception {
        mvc.perform(options("/api/profile")
                .header(HttpHeaders.ORIGIN, "https://attacker.other.test")
                .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD, "POST")
                .header(HttpHeaders.ACCESS_CONTROL_REQUEST_HEADERS,
                    "content-type,x-csrf-token"))
            .andExpect(status().isForbidden());
    }
}
~~~

Returning `403` on a disallowed preflight is standard for Spring's CORS processor under this configuration; if a custom handler uses another status, match the assertion to actual policy. What matters is that **an untrusted `Origin` receives no CORS permission to read credentialed responses**.

**Why is `with(user("alice"))` omitted from preflight?** Preflight must not depend on an authenticated session: browsers omit actual-request cookies on preflights. If Spring Security blocks `OPTIONS` as unauthenticated, CORS is misordered relative to authentication.

### 13.3. MockMvc: Valid, Missing, and Invalid Tokens with Trusted Origin

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class CorsAndCsrfServletTests {

    @Autowired MockMvc mvc;

    @Test
    void validCsrfHeaderPasses() throws Exception {
        mvc.perform(post("/api/profile")
                .header("Origin", "https://spa.example.com")
                .with(user("alice"))
                .with(csrf().asHeader())
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"displayName\":\"Alice New\"}"))
            .andExpect(status().isNoContent())
            .andExpect(header().string(
                "Access-Control-Allow-Origin",
                "https://spa.example.com"));
    }

    @Test
    void missingCsrfHeaderIsRejected() throws Exception {
        mvc.perform(post("/api/profile")
                .header("Origin", "https://spa.example.com")
                .with(user("alice"))
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"displayName\":\"Do Not Save\"}"))
            .andExpect(status().isForbidden());
    }

    @Test
    void invalidCsrfHeaderIsRejected() throws Exception {
        mvc.perform(post("/api/profile")
                .header("Origin", "https://spa.example.com")
                .with(user("alice"))
                .with(csrf().asHeader().useInvalidToken())
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"displayName\":\"Do Not Save\"}"))
            .andExpect(status().isForbidden());
    }
}
~~~

This test assumes the POST endpoint returns `204` when valid, Alice is authorized in the test service, and validation succeeds. `with(user("alice"))` supplies mock authentication; `with(csrf())` supplies a test token and **does not prove** real session cookies, browser credentials mode, or raw/masked SPA request-handler compatibility.

For negative cases, add database/service assertions confirming **no data changed**. A CSRF header never grants authorization.

### 13.4. Testing Real Session-Bound GET CSRF Token Round-Trip

Deeper integration level:

1. GET `/api/csrf` with `Origin: https://spa.example.com`.
2. Extract JSON `headerName`, `token`, and the `MockHttpSession` issued by the repository.
3. POST `/api/profile` with the **same session** and the advertised token header.
4. POST with the same session yet **no token**; must return `403`.
5. Create a separate session B and fetch token B; POST with session A + token B must be rejected when tokens are bound to `HttpSession`.
6. After negative cases, confirm the database is unchanged.

Core code example:

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class CorsCsrfRoundTripServletTests {

    @Autowired MockMvc mvc;
    @Autowired ObjectMapper json;

    @Test
    void clientUsesIssuedTokenWithSameSession() throws Exception {
        MvcResult issue = mvc.perform(get("/api/csrf")
                .header("Origin", "https://spa.example.com")
                .with(user("alice")))
            .andExpect(status().isOk())
            .andReturn();

        JsonNode data = json.readTree(
            issue.getResponse().getContentAsString());
        String token = data.get("token").asText();
        String headerName = data.get("headerName").asText();

        MockHttpSession session = (MockHttpSession)
            issue.getRequest().getSession(false);

        mvc.perform(post("/api/profile")
                .session(session)
                .with(user("alice"))
                .header("Origin", "https://spa.example.com")
                .header(headerName, token)
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"displayName\":\"Alice New\"}"))
            .andExpect(status().isNoContent());

        mvc.perform(post("/api/profile")
                .session(session)
                .with(user("alice"))
                .header("Origin", "https://spa.example.com")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"displayName\":\"Must Not Change\"}"))
            .andExpect(status().isForbidden());
    }
}
~~~

This tests token/`HttpSession` round-tripping in `MockMvc`. Because `MockMvc` **does not run a real browser**, it never evaluates `SameSite`, third-party cookie blocking, or `fetch(credentials)`. Browser E2E testing remains mandatory for cross-origin architectures.

## 14. Testing CORS/CSRF on Reactive with WebTestClient

### 14.1. Creating a Test Client with Spring Security WebFlux Filters

Assuming the WebFlux project already has `ReactiveCorsConfig`, `ReactiveApiSecurityConfig`, and matching API endpoints:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.http.MediaType;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;

@SpringBootTest
class CorsAndCsrfReactiveTests {

    @Autowired ApplicationContext context;

    private WebTestClient client() {
        return WebTestClient.bindToApplicationContext(context)
            .apply(springSecurity())
            .build();
    }

    @Test
    void allowedPreflightDoesNotNeedCookie() {
        client().options().uri("/api/profile")
            .header("Origin", "https://spa.example.com")
            .header("Access-Control-Request-Method", "POST")
            .header("Access-Control-Request-Headers",
                "content-type,x-csrf-token")
            .exchange()
            .expectStatus().isOk()
            .expectHeader().valueEquals(
                "Access-Control-Allow-Origin",
                "https://spa.example.com")
            .expectHeader().valueEquals(
                "Access-Control-Allow-Credentials", "true");
    }

    @Test
    void wrongOriginPreflightIsRejected() {
        client().options().uri("/api/profile")
            .header("Origin", "https://attacker.other.test")
            .header("Access-Control-Request-Method", "POST")
            .header("Access-Control-Request-Headers", "x-csrf-token")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void validCsrfTokenPasses() {
        client().mutateWith(mockUser("alice"))
            .mutateWith(csrf())
            .post().uri("/api/profile")
            .header("Origin", "https://spa.example.com")
            .contentType(MediaType.APPLICATION_JSON)
            .bodyValue("{\"displayName\":\"Alice New\"}")
            .exchange()
            .expectStatus().isNoContent();
    }

    @Test
    void missingCsrfTokenIsRejected() {
        client().mutateWith(mockUser("alice"))
            .post().uri("/api/profile")
            .header("Origin", "https://spa.example.com")
            .contentType(MediaType.APPLICATION_JSON)
            .bodyValue("{\"displayName\":\"Must Not Save\"}")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void wrongCsrfTokenIsRejected() {
        client().mutateWith(mockUser("alice"))
            .post().uri("/api/profile")
            .header("Origin", "https://spa.example.com")
            .header("X-CSRF-TOKEN", "invalid-token")
            .contentType(MediaType.APPLICATION_JSON)
            .bodyValue("{\"displayName\":\"Must Not Save\"}")
            .exchange()
            .expectStatus().isForbidden();
    }
}
~~~

**Limitations:**

- `mockUser()` injects a mock principal so missing login does not obscure CSRF checks.
- `csrf()` is a test helper; it does not prove the frontend retrieved the token over CORS, sent real cookies, or round-tripped the handler properly.
- `WebTestClient` does not execute browser `SameSite`/CORS algorithms; it exercises the test app through the web filter chain.
- Exact preflight status codes depend on the CORS processor/policy, but the invariant to assert is: **trusted origins are permitted, untrusted origins are not**.
- The `POST /api/profile` test assumes the endpoint accepts valid JSON and returns `204`. Add data-state assertions after negative tests.

### 14.2. HTTP Integration for Reactive/WebSession

Test sequential requests across **two isolated cookie jars**:

~~~text
Client A:
    GET /api/csrf + SPA Origin
       -> receives Set-Cookie: SESSION=A, token A
    POST /api/profile + Cookie: SESSION=A + token A header
       -> passes CSRF if authenticated and authorized
    POST /api/profile + Cookie: SESSION=A, no token
       -> rejected, zero side effects

Client B:
    GET /api/csrf
       -> Set-Cookie: SESSION=B, token B

Client A:
    POST /api/profile + Cookie: SESSION=A + token B header
       -> rejected with WebSession-backed token
~~~

In the reactive stack, `CsrfWebFilter` attaches the token publisher to the exchange when needed; `/api/csrf` must subscribe and emit the real value. When using `WebTestClient.bindToApplicationContext`, explicitly preserve and send cookies across calls or run a real HTTP client with a cookie jar against a live server; never assume the test client simulates full browser behavior.

## 15. Browser E2E: Decisive Proof of Cross-Origin Integration

The server tests above only show how Spring CORS/CSRF filters react to incoming requests. They **do not prove the browser actually sent cookies or allowed JavaScript to read responses**. For cross-origin SPA architectures, real browser testing is essential.

### 15.1. Two Separate Test Environments: Same-Site and Cross-Site

Use test domains configured with valid DNS/hosts and HTTPS:

~~~text
Environment A — Cross-origin yet same-site:
  SPA: https://spa.example.test
  API: https://api.example.test

Environment B — Cross-origin and cross-site:
  SPA: https://frontend.other.test
  API: https://api.example.test
~~~

These hostnames are **models** and will not automatically resolve on the public Internet; they require valid certificates and local/test environment configuration.

In Environment A, `SameSite=Lax` API cookies can typically be sent on same-site requests with `credentials: "include"`. In Environment B, `Lax` cookies are normally **withheld** on cross-site fetches; `None; Secure` only works if the browser permits third-party cookies in that context.

**Never conflate results from the two environments.** A setup passing on `spa.example.com`/`api.example.com` does not prove it will work when the frontend is hosted on a different site.

### 15.2. Recommended E2E Scenario

1. **Open the SPA:** Visit the frontend origin over HTTPS, verifying bundles load and CSP `connect-src` allows the API origin.
2. **Pre-login GET:** `fetch("https://api.../api/csrf", {credentials: "include"})`. Inspect `Origin`, CORS headers, and `Set-Cookie` on the response.
3. **Confirm cookie storage:** In DevTools Storage/Cookies and Network, verify the **API host's** cookie exists with proper `Secure`, `HttpOnly`, `SameSite`, `Domain`, and `Path`. An `HttpOnly` cookie **not appearing in `document.cookie`** is normal, not a bug.
4. **Perform login:** POST `/api/login` with form-urlencoded body and `X-CSRF-TOKEN`. Observe the `OPTIONS` request before POST; preflight needs no session cookie, yet must return valid `Access-Control-Allow-Origin`/methods/headers.
5. **Verify post-login session:** Call `GET /api/me`. The API must return the current user, proving the browser saved and sent the cookie. Never rely on a frontend `isLoggedIn` flag to claim the server authenticated the session.
6. **Fetch post-login token:** Call `GET /api/csrf` again if login rotated the session/token.
7. **Valid POST:** Send JSON with the CSRF header, verify `204`, and confirm data updated.
8. **POST missing token:** With the same session cookie, omit the CSRF header and send a valid test payload. The server must reject it with **no data written**.
9. **POST invalid token:** Tamper with the token or use a token from an independent session B. The server must reject it when the repository enforces session binding.
10. **Disallowed origin:** From a page on `https://untrusted.other.test`, attempt to fetch the API. The browser must prevent reading credentialed responses; if a request reaches the server another way, CSRF must still protect write operations.
11. **Logout with token:** Valid POST `/api/logout`; subsequent `GET /api/me` must no longer be authenticated.
12. **Expired session test:** Keep the SPA open, log out in another tab or let the session expire, then submit a POST; the UI must handle `401`/`403` cleanly without disabling CSRF.
13. **Cross-browser verification:** Test target browsers, including third-party cookie blocking modes if cross-site frontend/API is supported.
14. **Behind a real reverse proxy:** Enable production-like routing; verify forwarded headers, `Cookie`, `Location`, caching, and CORS headers on both success **and error responses**.

### 15.3. Two Browser Contexts for Session A/B

~~~text
Context A:
  GET API /api/csrf      -> cookie/session A, token A
  POST API /api/login    -> authenticated session A'
  GET API /api/csrf      -> active token A'
  POST API /api/profile  -> cookie A' + valid token A'

Context B:
  GET API /api/csrf      -> cookie/session B, token B

Context A:
  POST API /api/profile  -> cookie A' + token B
  => rejected under session-bound synchronizer token
~~~

Each context must have its **own cookie jar**. Two tabs within the same browser profile share cookies, so they are **not equivalent to two sessions**.

Also verify in this test that an attacker origin **is never granted CORS permission to read context A's token**, even if the attacker can trigger requests toward the API.

### 15.4. Should You Use Playwright/Cypress?

Browser automation helps catch real-environment defects. When writing tests:

- Use **two real origins** rather than spoofing `Origin` headers and assuming browser policy was tested.
- Add network instrumentation that records metadata only, **never logging full session IDs or CSRF tokens**.
- Verify whether the **actual request ran** after preflight, rather than treating a browser CORS error as equivalent to a server CSRF rejection.
- Use test users and resettable data; assert data/events before and after negative cases.
- For cross-site cookies, test across target browser versions and settings rather than a single default Chrome instance.
- After login/logout, confirm CORS headers appear on `204`, `401`, and `403` responses so the frontend can inspect real errors.

## 16. Common Deployment Errors and How to Distinguish Them

| Symptom | Likely cause | Diagnostic direction |
|---|---|---|
| `TypeError: Failed to fetch` and console reports CORS | API omits ACAO, wrong allowed origin, preflight denied, or network error | Open Network tab: check `OPTIONS`, actual request, status, and response headers |
| `OPTIONS` preflight returns `401`/login redirect | Security authentication runs before CORS handling | Place CORS before auth in Spring Security chain; preflight requires no cookie |
| `OPTIONS` preflight returns `403` | Origin, method, or header not in allowlist | Check `Origin`, `Access-Control-Request-Method`, `Access-Control-Request-Headers` |
| Response has `Access-Control-Allow-Origin: *` and `Allow-Credentials: true` | Wildcard invalid for credentialed CORS | Return exact trusted SPA origin plus `Vary: Origin` |
| Browser blocks JS from reading response even when API returns `200` | Missing `Access-Control-Allow-Credentials: true` or wrong ACAO | Inspect the **actual** response; passing preflight alone is insufficient |
| `GET /api/csrf` returns token, yet POST returns `403` | Pre-auth/session cookie missing on POST, stale token, or wrong header | Compare `Cookie` on GET vs. POST, request handler, raw/masked format, login lifecycle |
| Login returns `204`, yet `GET /api/me` stays `401` | Browser did not store/send cookie, bad session persistence, or third-party cookie blocked | Check DevTools Storage/Network, cookie `Path`/`Domain`/`SameSite`, and `Set-Cookie` warnings |
| SPA on `spa.example.com` cannot read `XSRF-TOKEN` from `api.example.com` | Host-only API cookie unreadable from sibling hostname JS | Deliver CSRF via JSON or design a controlled transport mechanism |
| Browser sends cookie on same-site cross-origin despite `SameSite=Strict` | `SameSite` evaluates site, not origin | Check schemeful same-site rules and keep CSRF enabled |
| `SameSite=Lax` cookie omitted by frontend on another site | Cross-site fetches do not receive `Lax` cookies | Evaluate `None; Secure`, third-party blocking, and architecture alternatives |
| `None; Secure` cookie still not sent | Third-party cookie blocking or storage partitioning | Test target browser support; consider same-origin proxy or BFF |
| CORS passes, yet forged POST still executes | Server skips CSRF or endpoint accepts simple form bodies | Enable token/filter on the right chain and verify zero side effects |
| POST with wrong token shows up in frontend as "CORS error" | 403 error response lacks CORS headers due to custom handler/proxy | Inspect ACAO/credentials headers on **error responses** |
| Status `403` despite valid CSRF token | Missing user permission, expired token, wrong session, or mismatched handler format | Separate `AccessDeniedException`, CSRF exceptions, principal, and authorities |
| CORS allows `https://spa.example.com`, yet local `http://localhost:5173` fails | Dev origin missing from production allowlist | Use a dedicated dev profile allowlist instead of wildcarding production |
| CORS headers exist in Spring, yet never reach the browser | Reverse proxy/WAF alters/strips headers or caches response | Compare upstream vs. browser responses; check caching and `Vary` |
| `OPTIONS` passes, then POST returns `404` | Proxy path rewrite or wrong backend mapping | Compare public `/api/...` against backend-received path |
| SPA runs on HTTPS while API URL is HTTP | Mixed content blocked; `Secure` cookies fail | Serve the API over HTTPS and align CSP `connect-src` |
| OAuth login callback loses state | `Strict`/`Lax` cookie omitted on cross-site callback POST or broken session store | Check response mode, state storage, and `SameSite`; keep business CSRF |
| Stale tab POST gets `403` after logout | Token/session already invalidated | Reload token and re-authenticate rather than disabling CSRF |
| Post-login token differs from pre-login token | Login/session rotation and CSRF token invalidation | Expected security behavior; fetch fresh token before next POST |
| Fails only across multiple nodes | Session/token lives only on node A; next request hits node B | Check shared session store/affinity, TTL, cookies, and node mapping |
| CSRF token leaked in CDN or logs | Cached token GET or overly verbose header/body logging | Set `Cache-Control: no-store`, scrub tokens/cookies from logs, check edge |

### 16.1. Distinguishing Browser Blocks from Server Rejections

~~~text
Case A — Preflight blocked:
  Browser → OPTIONS
  API/proxy → denies CORS
  Browser DOES NOT send the actual POST
  JS usually sees a CORS/network error

Case B — Browser sends POST, server blocks CSRF:
  Browser → OPTIONS (if required)
  API → permits preflight
  Browser → POST with cookie but missing/wrong token
  Spring Security → 403
  JS sees HTTP 403 IF the error response also carries valid CORS headers

Case C — POST arrives without cookie:
  Browser → POST with credentials include, yet cookie blocked by policy
  Spring Security → sees anonymous or missing session
  JS sees 401/403/redirect per authentication entry point
~~~

These three cases have completely different fixes. Never use `csrf.disable()` to fix a preflight error, or open `Access-Control-Allow-Origin` to all websites to fix a missing session cookie.

### 16.2. Reading Network DevTools in Order

In DevTools, inspect step-by-step:

1. **Request URL:** Exact public API scheme, host, and port?
2. **Request Origin:** Exact origin where the frontend is loaded?
3. **OPTIONS preflight:** Was it sent, what status did it return, and do requested method/headers match the allowlist?
4. **Preflight response:** Are `Access-Control-Allow-Origin` and `Allow-Credentials` valid?
5. **Actual request:** Was it actually dispatched after preflight?
6. **Cookie header:** Did the browser attach the session cookie? Never use `document.cookie` as evidence for `HttpOnly` cookies.
7. **CSRF header:** Are header name and value present (without logging raw token values)?
8. **Actual response:** Are CORS headers present on `2xx`/`401`/`403` responses, and did any redirect cross origins?
9. **Server side:** Which filter chain matched, and was the exception CSRF, authentication, or authorization?
10. **Data state:** On negative cases, did any unintended business mutation happen?

## 17. Multi-Node Deployments, Caching, and Reverse Proxies

### 17.1. Session Stores Must Be Consistent

~~~mermaid
flowchart LR
    SPA[Browser SPA] --> API[api.example.com TLS Gateway]
    API --> A[Spring node A]
    API --> B[Spring node B]
    A --> STORE[(Shared Session Store)]
    B --> STORE
~~~

If `GET /api/csrf` hits node A while POST lands on node B, both nodes must resolve the **same expected token** for that session. Use sticky sessions or a shared session store (such as Spring Session with a supported backing store) with aligned TTLs and serialization.

Never resolve intermittent cross-node `403` errors by turning off CSRF or accepting arbitrary tokens.

### 17.2. CORS Headers and Proxy Caching

When returning credentialed CORS responses, intermediate caches must respect `Vary: Origin`; however, personal responses and CSRF tokens normally require **`no-store`** because `Vary` alone does not prevent caches from sharing sensitive user data.

Proxy guidelines:

- Never cache `/api/csrf`, login, logout, or private user responses.
- Never strip `Set-Cookie` from API responses when session cookies are required.
- Never drop `Origin`/`X-CSRF-TOKEN`/`Cookie` on actual requests; protect credentials and scrub sensitive values from logs.
- Ensure `401`/`403` responses include accurate CORS headers for the trusted SPA so the frontend can inspect errors properly.
- Trust forwarded headers only from managed proxies to prevent host/scheme spoofing on redirects or absolute URLs.
- Never mix cached preflight responses with user data responses.

### 17.3. Cookie Scope When Backend Deploys Under a Context Path

If the public API URL has `/api/**` while the backend servlet context path differs, the cookie `Path` might match only the internal prefix instead of the public path. The browser will then withhold the cookie on subsequent requests even though it was issued.

Verify `Set-Cookie: Path=...` against the **public browser URL**, not just internal configuration. Fix it cleanly in the session cookie resolver or controlled proxy cookie-path rewriting without creating multiple cookies sharing the same name across overlapping paths.

## 18. Architectural Decision: CORS + Cookies, Same-Origin Proxy, or BFF?

| Approach | When it fits | Strengths | Challenges to address |
|---|---|---|---|
| **Cross-origin same-site SPA** | Frontend/API on two HTTPS subdomains sharing a registrable domain | Independent deploys, `Lax` cookies often work, standalone API | CORS allowlist, `credentials: include`, CSRF header, host-only cookies |
| **Cross-site SPA + cookies** | Multi-site integrations strictly needing API cookies in browsers | Keeps session cookies on API | `SameSite=None; Secure`, third-party cookie blocking, browser compatibility, CSRF/CORS |
| **Same-origin SPA + reverse proxy** | Control over one public host for both UI and API | Simplifies fetch/CORS, reduces cross-site cookie friction | Proxy routing, TLS, caching, sessions, CSRF still required |
| **Same-origin BFF for SPA** | Need to keep access/refresh tokens out of JS; frontend calls API indirectly | Browser→BFF uses session cookies; BFF→API uses server-side Bearer tokens | CSRF at BFF, session store, backend authorization, logout scope |
| **Bearer-only API with explicit JS headers** | API strictly rejects ambient cookies and HTTP auth fallbacks | Cookie-style CSRF is less central | XSS/token theft, token lifecycle, CORS, authorization |

**Design recommendation:** Unless cross-site cookies are strictly required and target browsers are known to permit them, a **same-origin reverse proxy or BFF** generally reduces complexity compared to relying on `SameSite=None` and third-party cookie workarounds. Every architecture, however, must preserve authorization and appropriate XSS/CSRF layers.

## 19. Testing and Deployment Checklist

| Check | Acceptance criterion |
|---|---|
| Origin | Frontend and API scheme/hostname/port explicitly documented |
| Site classification | Clearly identified as same-site cross-origin vs. cross-site |
| CORS allowlist | Trusted origins only; never reflect arbitrary origins |
| Credentialed CORS | Specific origin in ACAO and `Access-Control-Allow-Credentials: true` |
| Preflight | `OPTIONS` succeeds **without a session cookie** and validates method/headers |
| Actual response | CORS headers emitted on both success and error responses per policy |
| Fetch | `credentials: "include"` on every request needing cookies |
| Auth cookies | Host-only where possible, `HttpOnly; Secure`, and appropriate `SameSite` |
| Third-party cookies | Tested in target browsers whenever frontend/API are cross-site |
| Token API | `GET /api/csrf` readable by trusted SPA only, `Cache-Control: no-store` |
| CSRF POST | Accurate `headerName`/token; missing/wrong gets `403` with zero side effects |
| Session lifecycle | Fresh tokens after login/logout/timeout as needed; stale tokens rejected |
| Authorization | Every route and resource enforces server-side permission checks |
| XSS/CSP | SPA mitigates XSS and includes API origin in CSP `connect-src` |
| HTTPS/HSTS | Both frontend and API run over HTTPS; HSTS applied per policy |
| Proxy | Preserves `Origin`, `Cookie`, CSRF headers, public paths, and redirects |
| Cache/Vary | Private responses uncached publicly; `Vary` includes `Origin` where needed |
| Servlet tests | `MockMvc` covers CORS preflight and valid/missing/invalid tokens |
| Reactive tests | `WebTestClient` covers preflight + `CsrfWebFilter` |
| Browser E2E | Real cookies, network preflights, `401`/`403`, two sessions, cross-site policy |
| Observability | Never log session IDs, CSRF tokens, or sensitive PII |

## 20. Self-Assessment Questions

**Question 1.** An SPA at `https://spa.example.com` calls `https://api.example.com`. Both share a registrable domain; is CORS still required?

**Answer:** Yes. Different hostnames make them **cross-origin**, and CORS is evaluated by origin rather than site. Because they may be **same-site**, `Lax` cookies can still qualify to be sent when `credentials: "include"` and cookie policies permit.

**Question 2.** The frontend calls `fetch("https://api.example.com/api/me")` with no options, and the server returns valid ACAO/credentials headers. Why does the backend still see no session cookie?

**Answer:** `fetch` defaults to `credentials: "same-origin"`, so cookies are omitted on cross-origin requests. The frontend needs `credentials: "include"`, while the browser still enforces `SameSite`, `Secure`, and cookie policies.

**Question 3.** A cross-origin SPA uses `X-CSRF-TOKEN`. The browser sends a cookieless `OPTIONS` preflight, and the server demands an authenticated session and returns `401`. What should be fixed?

**Answer:** Integrate CORS before Spring Security authentication for preflight requests; browsers omit actual-request cookies on preflights. Do not disable CSRF on POST; the actual POST still enforces token checks.

**Question 4.** The API returns `Access-Control-Allow-Origin: *` and `Access-Control-Allow-Credentials: true`. Is this valid for a cookie-using SPA?

**Answer:** No. Credentialed CORS responses cannot use a wildcard origin. Allowlist and return specific origins, paired with `Vary: Origin` when responses differ by `Origin`.

**Question 5.** The API's `JSESSIONID` cookie is `HttpOnly`, so the SPA cannot see it in `document.cookie`. Should you change it to `HttpOnly=false`?

**Answer:** No. The browser automatically sends the cookie to the API when `credentials: "include"` and cookie policy permit. The SPA simply reads `/api/me` and fetches its CSRF token through a dedicated channel; JavaScript should never read the session ID.

**Question 6.** An SPA at `https://frontend.other.test` calls `https://api.example.com`. Because `SameSite=Lax` cookies are omitted, someone suggests `None; Secure`. Does that completely solve the problem?

**Answer:** Not completely. `None; Secure` permits cross-site cookies only where browsers allow them; third-party cookie blocking/partitioning can still block them. CORS and CSRF must also be configured accurately, or a proxy/BFF architecture considered.

**Question 7.** CORS allows only `spa.example.com` to read responses. Can you turn off CSRF because external sites cannot read responses?

**Answer:** No. A cross-origin HTML form can submit a POST without reading the response; if cookies are attached and the server accepts the body, the action can still execute. CSRF tokens remain necessary to protect state-changing requests.

**Question 8.** An SPA at `spa.example.com` tries to read the host-only `XSRF-TOKEN` cookie issued by `api.example.com` and gets `undefined`. Why?

**Answer:** JS on the SPA hostname cannot read host-only cookies belonging to the API host. Deliver the CSRF token in a JSON response over credentialed CORS to the trusted SPA, or design an explicitly risk-assessed cookie-scope strategy; **never expose an `HttpOnly` session cookie**.

**Question 9.** A POST with an invalid token returns HTTP `403` from the server, yet JavaScript reports only a CORS error. Why?

**Answer:** The `403` error response likely lacked CORS headers, preventing JavaScript from inspecting the status/body. Fix CORS on error paths separately without weakening server rejection of invalid tokens.

**Question 10.** Both `MockMvc.with(csrf())` and `WebTestClient.mutateWith(csrf())` pass. Does that prove third-party cookies work in Safari, Firefox, and Chrome?

**Answer:** No. Server test helpers verify server-side security filters, not browser cookie policy algorithms. Real browser E2E testing across cross-origin/cross-site setups and verifying `Cookie`/`Set-Cookie` in Network DevTools is required.

## Conclusion

**A cross-origin SPA with CORS and cookies** requires aligning **three independent security boundaries**: browser cookie controls over **ambient credentials** (`Secure`, `SameSite`, scope, and third-party cookie policy); **CORS** governing whether SPA JavaScript can send cross-origin requests and read responses; and **CSRF tokens** validated by Spring Security before any cookie-authenticated write action proceeds.

When two subdomains share a scheme and registrable domain, SPA and API are **cross-origin yet same-site**: CORS and `credentials: "include"` are still required, while `SameSite=Lax` cookies can still qualify. When frontend and API are **cross-site**, `SameSite=None; Secure` may be needed yet cannot override browser third-party cookie blocking—making browser testing and evaluating a reverse proxy/BFF essential.

On **Spring Security Servlet**, combine `HttpSecurity.cors(...)` with `UrlBasedCorsConfigurationSource` while keeping `CsrfFilter`/`HttpSessionCsrfTokenRepository` for session-cookie POSTs. On **Reactive/WebFlux**, use `ServerHttpSecurity.cors(...)` with a Reactive CORS source while keeping `CsrfWebFilter`/`WebSessionServerCsrfTokenRepository`. The frontend retrieves tokens via a CORS-allowlisted `GET /api/csrf`, sends the header on unsafe requests, and refreshes tokens across authentication lifecycle changes.

Testing must cover **`OPTIONS` preflight**, CORS headers on both success and error responses, real browser cookies, valid/missing/invalid tokens, login/logout, two-session binding, and **zero business side effects when rejected**. CSP, HSTS, security headers, HTTP firewall, and session protection in **SPRING_SECURITY_HTTP_PROTECTION** complement each other rather than substituting for one another.

## References

- [Spring Security — Servlet CORS](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html): integrating CORS before authentication and configuring CORS sources.
- [Spring Security — Reactive CORS](https://docs.spring.io/spring-security/reference/reactive/integrations/cors.html): CORS integration in WebFlux/Spring Security.
- [Spring Security — CSRF Protection (Servlet)](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html): session tokens, request handlers, masking, and SPAs.
- [Spring Security — CSRF Protection (WebFlux)](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html): `CsrfWebFilter` and token repositories.
- [MDN — Cross-Origin Resource Sharing (CORS)](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS): browser CORS, simple requests, preflight, credentials, and response headers.
- [MDN — Request.credentials](https://developer.mozilla.org/en-US/docs/Web/API/Request/credentials): `same-origin` and `include`.
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie): `SameSite`, `Secure`, `HttpOnly`, `Domain`, `Path`.
- [MDN — Same-origin policy](https://developer.mozilla.org/en-US/docs/Web/Security/Same-origin_policy): browser origin boundaries.
- [web.dev — SameSite cookies explained](https://web.dev/articles/samesite-cookies-explained): same-site, cross-site, and cookie options.
- [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): tokens and defense in depth.
- [OWASP — Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html): preventing XSS on CORS-allowlisted SPA origins.
