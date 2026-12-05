# Same-Origin SPA Behind a Reverse Proxy

## Learning Objectives

After completing this lesson in the **Application Integration** chapter, learners can:

- Explain how a **Single-Page Application (SPA)** and a Spring backend are deployed behind a **reverse proxy**, while the browser only sees **a single origin**.
- Distinguish the **origin seen by the browser** from the internal network between the proxy and the backend; understand why same-origin `/api/**` requests typically **do not require CORS**, yet may still require a **CSRF token**.
- Design `/`, `/assets/**`, and `/api/**` routing for the SPA, CSRF token issuance endpoint, login/logout, and state-changing requests without letting SPA fallback mistakenly return `index.html` for API calls.
- Integrate an `HttpOnly; Secure; SameSite` session cookie with a CSRF token actively sent by the SPA in an HTTP header; handle **deferred**, **XOR-masked** tokens, token invalidation after login/logout, and expired-session errors.
- Configure illustrative **Nginx**, **Spring Security Servlet**, and **Reactive/WebFlux** setups, clearly defining the roles of the proxy, security filters, and frontend application.
- Diagnose deployment issues involving `Host`/`X-Forwarded-*`, TLS termination, `Cookie Path`/`Domain`, caching, URL rewrites, CORS, CSP, HSTS, and multi-node application deployments.
- Design **MockMvc**, **WebTestClient**, integration, and **browser E2E** test suites to prove requests with/without valid tokens and credentials are handled properly.
- Identify the security limits of being "same-origin": **XSS, same-site subdomains, clickjacking, side-effecting GET endpoints, and cookie-authenticated APIs with CSRF disabled** still require explicit controls.

## 1. The Problem: Frontend SPA and Backend Are Two Services — How Many Origins Does the Browser See?

An application can be developed as two independent components:

- **Frontend SPA:** React, Vue, Angular, or an equivalent JavaScript application; the build output consists of `index.html`, JS/CSS, and static assets.
- **Backend Spring Security:** An API with authentication, authorization, and HTTP protection layers; it can use **Servlet/Spring MVC** or **Reactive/WebFlux**.

During development, the frontend often runs on `http://localhost:5173` while the backend runs on `http://localhost:8080`. **Those are two different origins** because the ports differ. In production, however, both can sit behind a **reverse proxy**:

~~~text
Internet / Browser
    |
    | https://app.example.com/
    v
Reverse proxy (TLS termination, routing)
    |-- GET /, /assets/** --> SPA static files
    |
    |-- /api/** ----------> Spring backend on internal network
                              http://spring-service:8080
~~~

From the browser's perspective:

~~~http
GET https://app.example.com/
GET https://app.example.com/assets/app.abc123.js
GET https://app.example.com/api/csrf
POST https://app.example.com/api/profile
~~~

All of these use the **same scheme, hostname, and effective port**: `https://app.example.com:443`. Under the browser model, this is **same-origin**.

Meanwhile, `http://spring-service:8080` is an **upstream address on the server network**. The fact that the proxy communicates with the upstream over a different host/port **does not make browser requests cross-origin**. The browser never calls that upstream directly.

### 1.1. Distinguishing Origin from Site

**Origin** is derived from scheme, host, and port; **site** in schemeful same-site is based on scheme and registrable domain according to browser rules.

| Browser URL pair | Same origin? | Same site? | Configuration implication |
|---|---|---|---|
| `https://app.example.com/` → `https://app.example.com/api/orders` | **Yes** | Yes | Target architecture of this lesson |
| `https://app.example.com/` → `https://api.example.com/orders` | No | Potentially yes | Requires CORS and fetch credentials evaluation |
| `https://app.example.com:443/` → `https://app.example.com:8443/api` | No | Usually yes | Different port makes it a different origin |
| `https://app.example.com/` → `http://app.example.com/api` | No | Cross-site under schemeful same-site | HTTPS downgrade, risks mixed content |
| `https://app.example.com/` → `https://other.test/api` | No | No | Both cross-origin and cross-site |

**Core insight:** A project structure where "frontend and backend run in separate processes" **does not determine** whether the browser encounters CORS; the browser only sees the final URLs it sends requests to.

### 1.2. Read and Write Flow Diagram

~~~mermaid
sequenceDiagram
    actor U as User
    participant B as Browser SPA
    participant P as Reverse proxy
    participant S as Spring Security API
    participant D as Service / Database

    U->>B: Open https://app.example.com
    B->>P: GET /
    P-->>B: index.html
    B->>P: GET /assets/app.js
    P-->>B: JS bundle
    B->>P: GET /api/csrf
    P->>S: GET /api/csrf + cookies if any
    S-->>P: CSRF token + session Set-Cookie if created
    P-->>B: Token JSON + cookie
    U->>B: Submit SPA form
    B->>P: POST /api/profile + cookie + X-CSRF-TOKEN
    P->>S: Forward POST with header and cookie
    S->>S: Validate CSRF, authentication, authorization
    S->>D: Validate and update
    D-->>S: Result
    S-->>P: 204 No Content
    P-->>B: 204 No Content
    B-->>U: Update UI
~~~

The proxy must **preserve the HTTP method, body, required headers, and cookies** when forwarding. If a CSRF header is stripped by the proxy/gateway, the server can return `403` even though the SPA sent a valid request.

## 2. Why Does Same-Origin Reduce CORS Needs Without Eliminating CSRF?

### 2.1. Same-Origin Simplifies JavaScript Requests

An SPA calls the API using relative paths:

~~~javascript
const result = await fetch("/api/profile", {
  method: "GET",
  credentials: "same-origin"
});
~~~

Because the browser sees the API on the same origin as the SPA page, this call **does not need CORS permission like a cross-origin fetch**. In `fetch`, `credentials: "same-origin"` is the common default; writing it explicitly clarifies the session-cookie model.

Architectural advantages:

- Eliminates much of `Access-Control-Allow-Origin`/`Access-Control-Allow-Credentials` complexity.
- Frontend does not need to know internal backend hostnames or service ports.
- Avoids many mixed-content and cross-site cookie domain issues.
- API, login/logout, and CSRF token endpoints share one stable public host.
- Proxy can centralize TLS, URL routing rules, and safe logging.

**However:** Requests to third parties (CDNs, OAuth providers, or APIs outside `app.example.com`) are still subject to CORS and browser policies. "Same-origin SPA" does not make **every resource on the Internet** same-origin.

### 2.2. Session Cookies Remain Ambient Credentials

After login, the backend may issue:

~~~http
Set-Cookie: JSESSIONID=opaque-session-id; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

The browser automatically sends that cookie on matching requests:

~~~http
POST /api/profile HTTP/1.1
Host: app.example.com
Cookie: JSESSIONID=SESSION_A
Content-Type: application/json

{"displayName":"Alice"}
~~~

An external website can trigger **certain types of requests to the app** without ever reading the cookie or response. The browser decides whether to send cookies based on `SameSite`/`Domain`/`Path`, request type, and site context. If the backend accepts a state-changing request with a cookie while **skipping token checks or equivalent defenses**, CSRF preconditions can still exist.

Therefore, for a same-origin SPA **using session cookies**, keep `CsrfFilter` (Servlet) or `CsrfWebFilter` (Reactive) enabled and attach the CSRF token on write requests.

> **Same-origin governs frontend–API communication permissions under browser policy; CSRF tokens verify the legitimacy of state-changing requests when credentials are sent automatically by the browser.**

### 2.3. Do Not Confuse SameSite with Same-Origin

An attacker-controlled page at `https://blog.example.com` has a different origin from `https://app.example.com` yet is still same-site. With `SameSite=Lax` or `Strict` cookies, the browser can send the app's cookie **to the app** when a request is triggered from the blog.

The blog page normally cannot read the CSRF token from the app's own DOM/response due to the **Same-Origin Policy**, so a CSRF token remains valuable for blocking forged requests.

### 2.4. XSS Remains a Critical Boundary

Untrusted JavaScript executing **inside the `app.example.com` origin** can use the exact same `GET /api/csrf` and `fetch("/api/...")` channels as legitimate JavaScript. An `HttpOnly` cookie prevents reading the raw session ID value, **but does not stop** the browser from attaching the cookie to same-origin requests.

Consequently, you must defend against XSS using output encoding, safe DOM APIs, third-party script governance, an appropriate CSP, and authorization checks. **CSRF tokens do not replace XSS defenses.**

## 3. Choosing Public URLs and Routing Rules Before Writing Code

### 3.1. An Intentional URL Contract

This lesson standardizes on:

| Public URL | Handler | Purpose |
|---|---|---|
| `GET /` | Static server / reverse proxy | Serves `index.html` to bootstrap the SPA |
| `GET /assets/**` | Static server / reverse proxy | Serves built JS/CSS/fonts |
| `GET /dashboard`, `GET /settings` | SPA fallback | Serves `index.html` for client-side routing |
| `GET /api/csrf` | Spring backend | Issues CSRF token/metadata for same-origin client |
| `POST /api/login` | Spring Security backend | Form login protected by CSRF token |
| `POST /api/logout` | Spring Security backend | Logout protected by CSRF token |
| `GET /api/me` | Spring backend | Returns authenticated user identity |
| `POST /api/profile` | Spring backend | Data update requiring authentication and CSRF |
| Other `/api/**` | Spring backend | APIs returning real HTTP status codes, never SPA fallback |

**Crucial rule:** `/api/**` must never fall back to `index.html` when the backend returns `401`, `403`, or `404`. Returning HTTP 200 HTML to an API call causes confusing JSON parse errors on the frontend, distorts monitoring error rates, and can mask unapplied security chains.

### 3.2. Routing for SPA Deep Links

A user may navigate directly to `https://app.example.com/settings`. Nginx finds no physical file named `settings`, so it returns `index.html` so the client router can handle the path.

Conversely, `GET /api/orders/unknown` must be **forwarded to the backend** so the API returns a proper `404`. Do not serve `index.html` for it.

### 3.3. Never Hardcode Internal Backend URLs in the Bundle

**Do not** let production JS call:

~~~javascript
// Wrong when the browser cannot or should not reach internal upstreams.
fetch("http://spring-service:8080/api/profile");
~~~

**Instead**, use same-origin relative paths:

~~~javascript
fetch("/api/profile", { credentials: "same-origin" });
~~~

This path relies on the **public path contract**, not backend node IPs or service ports. If deploying the SPA under a `/portal` prefix, intentionally redefine the base path and API routing (such as `/portal/api/**` or `/api/**`) rather than concatenating relative strings arbitrarily.

## 4. Nginx Reverse Proxy: Static Routing and API Forwarding

An illustrative configuration for an **HTTPS public edge**:

~~~nginx
upstream spring_backend {
    server 127.0.0.1:8080;  # Example: replace with internal upstream address
    keepalive 16;
}

server {
    listen 443 ssl;
    server_name app.example.com;

    # Example placeholders: use real system-managed certificate and private key.
    ssl_certificate     /etc/ssl/example/app.crt;
    ssl_certificate_key /etc/ssl/example/app.key;

    root /srv/my-spa/dist;
    index index.html;

    # API, login, logout, and CSRF endpoints all route through Spring.
    location /api/ {
        proxy_pass http://spring_backend;
        # No trailing URI after upstream: preserves the /api/... path
        proxy_http_version 1.1;

        proxy_set_header Host              $host;
        proxy_set_header X-Forwarded-Host  $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-Port  $server_port;
        proxy_set_header X-Forwarded-For   $proxy_add_x_forwarded_for;

        # Do not cache API responses using sessions/tokens.
        proxy_cache off;
    }

    # Fingerprinted assets can be cached long-term when builds guarantee immutable names.
    location /assets/ {
        try_files $uri =404;
        add_header Cache-Control "public, max-age=31536000, immutable";
    }

    # index.html should be revalidated to pick up new deployments.
    location = /index.html {
        add_header Cache-Control "no-cache";
    }

    # Fallback for client-side routes; DO NOT apply to /api/**.
    location / {
        try_files $uri $uri/ /index.html;
    }
}
~~~

This is a **structural example**, not a complete production configuration: you still need proper HTTP→HTTPS redirects, TLS versions/ciphers, timeouts, upload limits, logging, host validation, observability, and infrastructure-appropriate edge firewall policies.

**Common pitfall:** In Nginx, `proxy_pass http://spring_backend;` **without a trailing URI** typically preserves the `/api/...` path. Writing `proxy_pass http://spring_backend/;` **with a trailing slash** causes Nginx to replace the matched prefix, turning `/api/profile` into `/profile` at the backend. Choose intentionally and verify the path received by the backend.

### 4.1. Who Is Allowed to Set Forwarded Headers?

Headers such as `X-Forwarded-Proto` and `X-Forwarded-Host` tell the backend the **public scheme/host** when the proxy terminates TLS. However, if the backend **trusts headers sent directly by clients**, an attacker can corrupt redirect targets, absolute URLs, origin checks, or logs.

Requirements:

- Block browsers from reaching the backend port directly; only trusted proxies may connect.
- The edge proxy must overwrite or sanitize forwarding headers per policy rather than trusting client-supplied values.
- The backend must process forwarded headers only from the trusted proxy chain.
- Restrict/validate public hostnames and avoid uncontrolled wildcard hosts.

### 4.2. Do Not Let the Proxy Strip or Alter CSRF Headers

When the SPA sends:

~~~http
POST /api/profile HTTP/1.1
Host: app.example.com
Cookie: JSESSIONID=SESSION_A
X-CSRF-TOKEN: MASKED_TOKEN_FROM_SERVER
Content-Type: application/json

{"displayName":"Alice"}
~~~

The proxy must forward **`X-CSRF-TOKEN`**, cookies, and the request body intact. Inspect custom gateway/WAF rules if valid requests return `403`. Never write a blanket rule to "strip unknown `X-*` headers" that accidentally removes the token.

### 4.3. Separate Cache Policies by Response Type

| Response | Recommended cache policy | Why |
|---|---|---|
| `/assets/app.hash.js` | Long-term/immutable cache when filenames are fingerprinted | Reduces load and speeds up loading |
| `/index.html` | `no-cache`/must revalidate or equivalent policy | Ensures users receive new SPA releases |
| `/api/csrf` | **`Cache-Control: no-store`** | Token is bound to session context; never share via cache |
| `/api/me` | Usually `no-store` when returning personal data | Prevents leaking data across users/sessions |
| `/api/login`, `/api/logout` | No caching | Responses alter authentication state |
| Public GET APIs | May use controlled caching | Depends on data and authorization |

For `/api/csrf`, do not rely solely on `proxy_cache off`; emit appropriate response headers so browsers and intermediate proxies do not store the token. Never send CSRF tokens in URLs, analytics, or access logs.

## 5. Session Cookies for a Same-Origin SPA

### 5.1. Authentication Cookies Can Remain HttpOnly

The session cookie should carry appropriate attributes:

~~~http
Set-Cookie: JSESSIONID=opaque; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

The SPA **does not need JavaScript to read the session ID string**. `fetch("/api/me", { credentials: "same-origin" })` allows the browser to attach the cookie according to policy, and the backend uses the session to identify the user.

Avoid doing this:

~~~javascript
const sid = document.cookie; // Do not read and copy the session ID into a custom header.
~~~

`HttpOnly` hides the session cookie from `document.cookie`, while still allowing the browser to attach it automatically to eligible requests.

### 5.2. Cookie Path, Domain, and Context Path

If the session cookie has `Path=/api`, it is only sent on requests matching that path, such as `/api/profile`. That can be **completely valid** if all authenticated endpoints live under `/api/**`.

If the cookie instead has `Path=/legacy` while the SPA calls `/api/login`/`/api/profile`, the browser will not send the cookie, causing login loops or `401` responses. Always compare `Set-Cookie` **against** the actual `Cookie` header on subsequent requests.

A host-only cookie (omitting `Domain`) is usually appropriate when frontend and API share one public host. Do not add `Domain=.example.com` just to "help the SPA get the cookie": there is no reason to share cookies across subdomains when all requests go to `app.example.com`.

### 5.3. SameSite Does Not Exempt You from CSRF

`SameSite=Lax` blocks cookies on many cross-site POSTs, yet:

- Cross-site top-level GETs can still carry `Lax` cookies; **GET must remain strictly read-only**.
- Same-site cross-origin requests from less-trusted subdomains can still carry cookies even with `Strict` or `Lax`.
- Login CSRF can establish a new session without relying on an already-authenticated cookie.
- Browser implementations and third-party cookie policies are not uniform in every edge case.

Therefore, **a session-cookie SPA still requires CSRF tokens** on state-changing requests per Spring Security policy.

## 6. Two CSRF Token Distribution Models for SPAs

| Model | Token issuance channel | Client submits via | Characteristics |
|---|---|---|---|
| **Session-backed synchronizer token** | `GET /api/csrf` returns JSON token for the session | `X-CSRF-TOKEN` header or server-advertised header name | Keeps expected token on server; makes session binding explicit |
| **Cookie CSRF repository** | Separate cookie such as `XSRF-TOKEN`; JS reads when allowed by config | `X-XSRF-TOKEN` header | Requires managing cookie scope, raw/masked handling, and cookie injection; not inherently a signed HMAC |

In this lesson, **the primary flow uses a session-backed synchronizer token** to cleanly separate the authentication cookie from the CSRF token. The cookie-based variant is examined separately.

### 6.1. Expected Token, Submitted Token, and XOR Masking

Spring Security Servlet typically uses `HttpSessionCsrfTokenRepository` to store the expected token per session. The token emitted to the client can be **XOR-masked** by the request handler to mitigate BREACH-style leaks. Two GET requests can return two **different masked strings** that both correspond to the same stored raw token.

~~~text
Expected raw token in session A: R

GET /api/csrf #1 -> token to client: M1 = mask(R, nonce1)
GET /api/csrf #2 -> token to client: M2 = mask(R, nonce2)

M1 may differ from M2.
POST with M1/M2 valid per handler -> matches expected R.
POST with forged string or another session -> rejected.
~~~

**Never assume the JSON token equals the raw internal token.** Send back the exact value issued by the endpoint using the header name reported by `CsrfToken`. Whenever customizing the request handler or CSRF repository, run real round-trip tests.

### 6.2. Deferred Tokens and Cookie Issuance Timing

Modern Spring Security can defer loading/creating the CSRF token until the application **actually accesses the token**. In an SPA where `index.html` is served statically by the proxy, simply opening `/` may **not yet create a CSRF token** on the backend.

Hence, before the first POST, the SPA should call `GET /api/csrf` or use an explicit token-issuance channel. That endpoint must **read/subscribe to the token** so the repository generates the proper value.

After login or logout, the old token can be invalidated. The SPA should **fetch a fresh token through the valid channel** whenever authentication state changes; do not cache one stale token for the lifetime of the JS runtime and mistake `403` for a CORS failure.

## 7. Standard Frontend Flow Before Wiring the Backend

An SPA using session cookies and a JSON token can follow this sequence:

~~~mermaid
flowchart TD
    A[SPA loads index.html and JS] --> B[GET /api/csrf, store token in memory]
    B --> C{Authenticated?}
    C -->|No| D[POST /api/login with token]
    D --> E{Login succeeded?}
    E -->|No| F[Show login error; do not assume new session]
    E -->|Yes| G[GET /api/csrf to obtain post-login session token]
    C -->|Yes| H[GET /api/me]
    G --> H
    H --> I[POST /api/profile with current token]
    I --> J{HTTP response}
    J -->|2xx| K[Update UI]
    J -->|401| L[Re-authenticate via safe flow]
    J -->|403| M[Distinguish CSRF, authorization, and expired token]
    H --> N[POST /api/logout with token]
    N --> O[Clear UI state and prepare anonymous session if needed]
~~~

**Ordering note:** `GET /api/csrf` normally needs to be callable before login if `POST /api/login` is CSRF-protected. Marking the token endpoint `permitAll` **does not turn it into an endpoint readable by arbitrary origins**; keep the same-origin policy intact and never enable broad credentialed CORS.

## 8. Spring Security Servlet: A Session-Cookie API Application

### 8.1. Illustrative Components

Assume a Spring Boot + Spring MVC project with:

~~~text
spring-boot-starter-web
spring-boot-starter-security
spring-security-test              (test scope)
spring-boot-starter-test          (test scope)
~~~

Add an appropriate user authentication mechanism: `UserDetailsService`, authentication provider, SSO, or application-managed authentication. **Never use hardcoded usernames/passwords in production.**

Architecture here:

- Nginx serves SPA assets and forwards `/api/**`;
- Spring handles `/api/csrf`, `/api/login`, `/api/logout`, and business APIs;
- Authentication relies on `HttpSession` / `JSESSIONID` cookie;
- POSTs require a **session-bound CSRF token**;
- Browsers connect exclusively to `https://app.example.com`.

### 8.2. SecurityFilterChain for a Session-Based API

~~~java
import jakarta.servlet.http.HttpServletResponse;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpStatus;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.authentication.HttpStatusEntryPoint;
import org.springframework.security.web.csrf.HttpSessionCsrfTokenRepository;
import org.springframework.security.web.util.matcher.AntPathRequestMatcher;

@Configuration
class SpaServletSecurityConfig {

    @Bean
    SecurityFilterChain spaApiSecurity(HttpSecurity http)
            throws Exception {

        return http
            .authorizeHttpRequests(auth -> auth
                // Endpoint issuing a token for the login form before authentication.
                .requestMatchers(HttpMethod.GET, "/api/csrf").permitAll()
                // Spring Security still enforces CSRF on POST login.
                .requestMatchers(HttpMethod.POST, "/api/login").permitAll()
                .anyRequest().authenticated()
            )
            .formLogin(form -> form
                .loginProcessingUrl("/api/login")
                // SPA receives status codes rather than parsing login HTML/redirects.
                .successHandler((request, response, authentication) ->
                    response.setStatus(HttpServletResponse.SC_NO_CONTENT))
                .failureHandler((request, response, exception) ->
                    response.sendError(HttpServletResponse.SC_UNAUTHORIZED))
            )
            .logout(logout -> logout
                .logoutUrl("/api/logout")
                .logoutSuccessHandler((request, response, authentication) ->
                    response.setStatus(HttpServletResponse.SC_NO_CONTENT))
            )
            .exceptionHandling(errors -> errors
                .defaultAuthenticationEntryPointFor(
                    new HttpStatusEntryPoint(HttpStatus.UNAUTHORIZED),
                    new AntPathRequestMatcher("/api/**"))
            )
            // Session-backed expected token; keep CSRF on all unsafe APIs.
            .csrf(csrf -> csrf.csrfTokenRepository(
                new HttpSessionCsrfTokenRepository()
            ))
            .build();
    }
}
~~~

**Key details to understand when using this pattern:**

- `.permitAll()` on `POST /api/login` **only waives the requirement to already be logged in**; it does not bypass CSRF. The login request still needs a valid token unless CSRF policy is altered elsewhere.
- `loginProcessingUrl("/api/login")` lets Spring Security's form-login filter process the request. Do not create your own `@PostMapping("/api/login")` on the same URL unless implementing a custom authentication design.
- The form-login filter expects a **form-encoded body** with `username` and `password` fields by default; JSON login requires a custom converter/filter and dedicated tests.
- `204 No Content` lets the SPA detect success without handling an HTML redirect. If the application uses OAuth2/OIDC or another login provider, authentication flows and handlers must follow that protocol.
- `logoutUrl("/api/logout")` is typically CSRF-protected when invoked via POST; ensure you never expose a GET logout that mutates session state.
- `.anyRequest().authenticated()` protects other endpoints if requests reach the backend outside `/api/**`. The proxy should still forward only intended routes.
- `HttpSessionCsrfTokenRepository` is an explicit choice here for clarity; Spring Security normally enables CSRF by default in web session setups, though you should never rely on implicit defaults across multiple security chains.
- Spring Security can rotate the session ID after login for session fixation protection. The SPA does not read or copy the session cookie; the browser manages it automatically.

**With custom login success handlers**, application logic must ensure the HTTP response has the exact status code, no implicit HTML body, and no caching. If the frontend needs user info after login, call `GET /api/me` rather than reading cookies hidden from JavaScript.

### 8.3. Endpoint GET /api/csrf: Issuing the Token to the SPA

~~~java
import java.util.Map;

import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class CsrfApiController {

    @GetMapping("/api/csrf")
    ResponseEntity<Map<String, String>> getCsrfToken(CsrfToken token) {
        // Accessing getToken() forces a deferred token to be generated/loaded if needed.
        String submittedValue = token.getToken();

        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(Map.of(
                "headerName", token.getHeaderName(),
                "parameterName", token.getParameterName(),
                "token", submittedValue
            ));
    }
}
~~~

This is an **application-defined endpoint**, not a URL automatically exposed by Spring Security by default. It delivers a **submitted token compatible with the request handler** to the frontend.

Example response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Set-Cookie: JSESSIONID=...; Path=/; Secure; HttpOnly; SameSite=Lax

{
  "headerName": "X-CSRF-TOKEN",
  "parameterName": "_csrf",
  "token": "MASKED_TOKEN_FROM_THIS_RESPONSE"
}
~~~

`Set-Cookie` may appear only when a new session/token is created or the cookie changes; responses **do not always repeat `Set-Cookie`**.

**Token endpoint controls:**

- Do not allow JavaScript on arbitrary origins to read the response via credentialed CORS.
- Never embed the token in URLs, query strings, or redirects.
- Never cache responses carrying session-specific tokens or place them in CDNs/public caches.
- Never log raw tokens or session IDs.
- If the backend never accesses the token, deferred loading can prevent issuance; this sample controller explicitly calls `getToken()`.
- Same-origin XSS can still call this endpoint and read the token; dedicated XSS defenses remain mandatory.

### 8.4. Read and Write API Endpoints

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
class ProfileApiController {

    private final ProfileService profiles;

    ProfileApiController(ProfileService profiles) {
        this.profiles = profiles;
    }

    @GetMapping("/api/me")
    Map<String, String> me(Principal principal) {
        return Map.of("username", principal.getName());
    }

    record RenameRequest(String displayName) {}

    @PostMapping("/api/profile")
    ResponseEntity<Void> rename(
            Principal principal,
            @RequestBody RenameRequest input) {

        String name = input.displayName();

        if (name == null || name.isBlank() || name.length() > 80) {
            throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST, "Invalid display name");
        }

        // Service must verify permissions, persist data, and manage transactions.
        profiles.renameIfAuthorized(principal.getName(), name);

        return ResponseEntity.noContent().build();
    }
}
~~~

`ProfileService` is a **hypothetical application service**, not a built-in Spring Security class. A real system needs database persistence, validation, per-resource authorization, auditing, error handling, and proper transactions.

`GET /api/me` only reads the current authentication state; `POST /api/profile` is a write operation passing through the CSRF filter. **Never use GET to modify a profile** because Spring Security skips CSRF checks on GET by default.

### 8.5. Spring Boot Configuration for Cookies and Forwarded Headers

~~~yaml
# application.yml, for Servlet deployment behind a trusted HTTPS reverse proxy
server:
  servlet:
    session:
      cookie:
        secure: true
        http-only: true
        same-site: lax
  forward-headers-strategy: framework
~~~

**Conditions for use:**

- Public browsers connect over HTTPS; the proxy sends accurate `X-Forwarded-Proto: https` and trusted headers.
- The backend is never exposed directly to the Internet and does not trust forwarding headers from arbitrary clients.
- `server.forward-headers-strategy: framework` is one Spring Boot option behind a proxy; specialized containers or proxies may require a different strategy and configuration.
- If using Spring Session or a custom session cookie serializer, configure attributes on the **component that actually issues the cookie**. Always inspect the final `Set-Cookie` in the browser.
- Do not enable `Secure` cookies, test over plain HTTP directly, and conclude the server "isn't saving sessions" simply because the browser refuses to send the cookie.
- An `HttpOnly` session cookie does not prevent the SPA from fetching the **token via JSON `/api/csrf`**; JavaScript never needs to read the session ID.

## 9. SPA JavaScript: Fetching Tokens, Logging In, and Updating Data

### 9.1. Keep the CSRF Token in Runtime State, Not in URLs

A minimal client module:

~~~javascript
// csrf-client.js — only for APIs on the SAME current origin.
let csrfState = null;

async function loadCsrfToken() {
  const response = await fetch("/api/csrf", {
    method: "GET",
    credentials: "same-origin",
    cache: "no-store"
  });

  if (!response.ok) {
    throw new Error("Failed to fetch CSRF token: " + response.status);
  }

  const data = await response.json();

  if (!data.headerName || !data.token) {
    throw new Error("CSRF response missing headerName or token");
  }

  csrfState = {
    headerName: data.headerName,
    token: data.token
  };

  return csrfState;
}

async function apiFetch(path, options = {}) {
  // Never accidentally send the CSRF token to an external origin.
  if (typeof path !== "string" || !path.startsWith("/api/")) {
    throw new Error("API path must start with /api/");
  }

  const method = (options.method ?? "GET").toUpperCase();
  const headers = new Headers(options.headers ?? {});

  // Classify method per standard HTTP/CSRF semantics.
  const safeMethods = new Set(["GET", "HEAD", "OPTIONS", "TRACE"]);
  const unsafe = !safeMethods.has(method);

  if (unsafe) {
    if (!csrfState) {
      await loadCsrfToken();
    }
    headers.set(csrfState.headerName, csrfState.token);
  }

  return fetch(path, {
    ...options,
    method,
    headers,
    // JSESSIONID cookie is sent automatically by the browser; never read by JS.
    credentials: "same-origin"
  });
}

function clearCsrfState() {
  csrfState = null;
}
~~~

**Why doesn't this helper solve everything by itself?**

- It only validates that the path starts with `/api/`; in production, also guard against path normalization/URL-encoding quirks if untrusted inputs construct paths so tokens are never sent to unexpected targets.
- It does not replace server-side CSRF validation. Direct requests from an attacker bypassing this helper must still be blocked by the filter.
- Never automatically **retry a POST** on `403`: the rejection could be authorization denial, an expired token, session rotation, or another policy. For financial or non-idempotent actions, blind retries can cause duplicate operations.
- Never store session IDs, CSRF tokens, or access tokens in URLs, query strings, or logs.
- An in-memory token can still be used by same-origin XSS scripts; XSS prevention and CSP remain mandatory.
- If using a custom header name, always use the name supplied by the backend and allowlist valid headers at trusted layers.

### 9.2. Logging In via Form-Urlencoded from an SPA UI

~~~javascript
async function login(username, password) {
  // GET /api/csrf can also be called before the user authenticates.
  await loadCsrfToken();

  const form = new URLSearchParams({
    username,
    password
  });

  const response = await apiFetch("/api/login", {
    method: "POST",
    body: form
    // URLSearchParams instructs fetch to set the proper form-urlencoded Content-Type.
  });

  if (response.status !== 204) {
    throw new Error("Login failed: " + response.status);
  }

  // Pre-login tokens can be invalidated when authentication changes.
  clearCsrfState();
  await loadCsrfToken();

  return apiFetch("/api/me");
}
~~~

This flow assumes the **success handler returns `204`** as in the Servlet configuration in Section 8. If using default `formLogin` redirects or OAuth2 login, the API contract and client handling **differ**—never try to parse an HTML redirect as JSON.

`POST /api/login` still requires a CSRF token. If the backend returns `403` on the initial login attempt, check:

- Did `GET /api/csrf` create a token and pre-authentication session?
- Did the POST request carry the **same session cookie**?
- Does the CSRF header match the expected name, value, and format?
- Did the proxy preserve both `Cookie` and `X-CSRF-TOKEN`?
- Did the browser send the session cookie given its `Secure`/`Path`/`SameSite` attributes?

### 9.3. Reading Data and Updating the Profile

~~~javascript
async function getCurrentUser() {
  const response = await apiFetch("/api/me");

  if (response.status === 401) {
    return null;
  }

  if (!response.ok) {
    throw new Error("Failed to read user info: " + response.status);
  }

  return response.json();
}

async function changeDisplayName(displayName) {
  const response = await apiFetch("/api/profile", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ displayName })
  });

  if (response.status === 401) {
    throw new Error("Session has expired");
  }

  if (response.status === 403) {
    // Could be CSRF or missing permission; do not guess blindly.
    throw new Error("Request rejected: check session, token, and permissions");
  }

  if (!response.ok) {
    throw new Error("Update failed: " + response.status);
  }

  // Sample endpoint returns 204, so response.json() is not needed.
}
~~~

If a `403` occurs right after login, the frontend should ensure a **fresh post-authentication token** is fetched, without blindly replaying non-idempotent mutations. For sensitive actions, explain the error and ask the user to confirm again after safely refreshing state.

### 9.4. Logging Out via POST with Token

~~~javascript
async function logout() {
  const response = await apiFetch("/api/logout", {
    method: "POST"
  });

  if (!response.ok) {
    throw new Error("Logout failed: " + response.status);
  }

  // Clear displayed data and frontend CSRF state.
  clearCsrfState();

  // If a fresh login form will be shown, fetch a token for the post-logout context.
  await loadCsrfToken();
}
~~~

The backend normally clears the session and security context on logout. If the system uses SSO, remember-me, or refresh tokens, clarify the scope of logout; **`204`** is only the HTTP response contract and does not by itself guarantee all external credentials were revoked.

### 9.5. Handling Initial Page Startup State

Recommended SPA startup sequence:

1. Render a shell/loading state without assuming the user is logged in just because `localStorage` contains `isLoggedIn=true`.
2. Call `GET /api/csrf` to obtain a token for login or POSTs.
3. Call `GET /api/me` to retrieve the current principal.
4. On `200`, render content matching the user and authorities; on `401`, show the login screen.
5. Upon successful login, fetch a fresh CSRF token; after logout, clear state and fetch a fresh token for the anonymous session if needed.
6. On `403`, distinguish token issues from authorization denials instead of treating it like a network failure.
7. Enforce authorization checks on the backend for every write request; hiding UI buttons on the frontend is not an authorization control.

## 10. Alternative Approach: SPA Reading the Token from an XSRF-TOKEN Cookie

Instead of a JSON endpoint returning a session-backed token, some frontends use an `XSRF-TOKEN` cookie:

~~~http
Set-Cookie: XSRF-TOKEN=raw-csrf-token; Path=/; Secure; SameSite=Lax
~~~

The SPA reads the CSRF cookie (when permitted) and sends it back in a header:

~~~http
POST /api/profile HTTP/1.1
Host: app.example.com
Cookie: JSESSIONID=SESSION_A; XSRF-TOKEN=raw-csrf-token
X-XSRF-TOKEN: raw-csrf-token
Content-Type: application/json

{"displayName":"Alice"}
~~~

**Do not confuse the two cookies:**

- `JSESSIONID`: authentication/session identifier cookie; **should be `HttpOnly`**.
- `XSRF-TOKEN`: cookie delivering the token for the frontend to read and echo back; may need **non-`HttpOnly`** when designed to be read by JS.

### 10.1. CookieCsrfTokenRepository Does Not Automatically Provide Signed HMAC Session Binding

Spring Security Servlet provides `CookieCsrfTokenRepository`, for example:

~~~java
import org.springframework.security.web.csrf.CookieCsrfTokenRepository;

CookieCsrfTokenRepository repository =
    CookieCsrfTokenRepository.withHttpOnlyFalse();
~~~

It can be plugged into `http.csrf(csrf -> csrf.csrfTokenRepository(repository))` when choosing the cookie model. However, it is not automatically a **session-bound signed double-submit HMAC**. You must consider:

- Cookie injection from less-trusted subdomains if `Domain` is overly broad;
- Cookie name collisions across paths or domains;
- Cookie scope, `Secure`, `SameSite`, and JavaScript readability policy;
- Request handler behavior for **raw token headers** versus **masked tokens** in HTML;
- Re-issuing a fresh cookie after login/logout once the previous token has been cleared.

### 10.2. The XOR-Masked Token Issue on Servlet

In recent Spring Security versions, the default request handler applies XOR masking to rendered tokens. Yet an SPA reading the **raw token from a cookie** sends it in `X-XSRF-TOKEN`. If the handler expects masked input in the header, requests can fail with `403` even when cookie and header hold the same raw token.

That is why Spring Security's documentation provides an **SPA-specific CSRF token request handler** pattern: keep masking rendered tokens while accepting the **raw token** from the appropriate header, and ensure deferred tokens are loaded/emitted when needed.

Never resolve this with `csrf.disable()`. When choosing `CookieCsrfTokenRepository`, configure a frontend-compatible request handler and **explicitly test** form POSTs/headers, login/logout, and raw/masked tokens on your framework version. In this lesson, the **session-backed JSON synchronizer token in Sections 8–9** is the primary flow; do not mix two different repositories simultaneously without clear intent.

### 10.3. Never Expose Session Cookies to JS to Fix the Wrong Error

If the SPA fetches its token via `GET /api/csrf`, **there is no reason to set `HttpOnly=false` on the session cookie**. A `403` error is never a justification for letting JavaScript read `JSESSIONID`; doing so increases session theft risk via XSS.

## 11. Security Headers for an SPA Behind a Proxy

### 11.1. CSP Must Protect the SPA Document, Not Just API Responses

If `index.html` is served by **Nginx** while Spring only handles `/api/**`, CSP headers added by Spring Security to **backend responses** **will not automatically appear on `index.html`**.

Therefore, header ownership must be assigned per response producer:

| Response | Producer | Headers to verify |
|---|---|---|
| `/index.html`, `/settings` fallback | Nginx/static server | CSP, `frame-ancestors`, MIME/nosniff, and caching |
| `/assets/app.js` | Nginx/static server | Proper `Content-Type`, caching, and `nosniff` |
| `/api/**` | Spring backend, via proxy | Private caching, needed security headers, no token leakage |
| Backend redirects | Spring, possibly via proxy | Public HTTPS scheme, `Location`, caching |
| Proxy error pages | Nginx | No upstream topology leakage, accurate status, proper headers |

An initial CSP for an SPA loading scripts only from the same origin:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'
~~~

This is strictly a **reference baseline**. `script-src 'self'` may not be strong enough if the origin can serve untrusted scripts. Complex apps should consider nonce/hash CSPs, `strict-dynamic` where appropriate, Trusted Types, and removing unnecessary inline JavaScript.

**Crucial point:** For CSP to protect the SPA, the header must be present on the **HTML document response** loaded by the browser, not merely on API JSON responses.

### 11.2. HSTS, X-Content-Type-Options, and Frame Protection

- `Strict-Transport-Security` (HSTS) instructs browsers to enforce HTTPS for the host within the policy window; enable it only once HTTPS is stable and you understand the impact of `includeSubDomains`/preload.
- `X-Content-Type-Options: nosniff` prevents MIME-sniffing misinterpretation of scripts and styles.
- `Content-Security-Policy: frame-ancestors ...` restricts framing by other websites, helping prevent clickjacking.
- `Referrer-Policy` and related policies should match your data sensitivity, product requirements, and compatibility needs.

When the proxy serves HTML and terminates TLS, agree explicitly on **which layer sets which header** to avoid conflicting duplicate CSPs or gaps on specific routes.

### 11.3. CSRF Does Not Mitigate XSS Inside an SPA

Malicious script running on `https://app.example.com` can call `GET /api/csrf` and send same-origin requests. `HttpOnly` stops it from reading the session ID directly, yet the browser still attaches the cookie automatically.

Avoid `innerHTML` with unsanitized data, use safe DOM APIs like `textContent`, manage third-party dependencies carefully, and enforce a strict CSP. A CSRF token issued to legitimate scripts **cannot distinguish** legitimate scripts from same-origin XSS.

## 12. Reactive/WebFlux: Same-Origin SPA with WebSession

### 12.1. Same Architecture, Different Security APIs

When the backend uses **Spring WebFlux/Reactive**, Nginx can still serve the SPA at `/` and forward `/api/**` to a WebFlux upstream. The browser does not care whether the upstream uses Servlet or Reactor Netty.

However, the Java security APIs differ:

| Responsibility | Spring MVC / Servlet | Spring WebFlux / Reactive |
|---|---|---|
| Security builder | `HttpSecurity` | `ServerHttpSecurity` |
| Security chain | `SecurityFilterChain` | `SecurityWebFilterChain` |
| CSRF filter | `CsrfFilter` | `CsrfWebFilter` |
| Session token repository | `HttpSessionCsrfTokenRepository` | `WebSessionServerCsrfTokenRepository` |
| Server session | `HttpSession` | `WebSession` |
| Common session cookie | `JSESSIONID` | Determined by `WebSessionIdResolver`, typically `SESSION` |
| HTTP context | `HttpServletRequest` | `ServerWebExchange` |
| Token in request | `CsrfToken` | Typically `Mono<CsrfToken>` on an exchange attribute |
| Testing | `MockMvc` | `WebTestClient` |

**Do not** drop `HttpSessionCsrfTokenRepository` into a WebFlux configuration; use the reactive-stack counterparts.

### 12.2. SecurityWebFilterChain: Preserving WebSession-Backed CSRF

An illustrative WebFlux configuration serving `/api/**` with session cookies:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.csrf.WebSessionServerCsrfTokenRepository;
import org.springframework.security.web.server.util.matcher.PathPatternParserServerWebExchangeMatcher;

import reactor.core.publisher.Mono;

@Configuration
@EnableWebFluxSecurity
class SpaReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain spaApiSecurity(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers(HttpMethod.GET, "/api/csrf").permitAll()
                .pathMatchers(HttpMethod.POST, "/api/login").permitAll()
                .anyExchange().authenticated()
            )
            .formLogin(form -> form
                .requiresAuthenticationMatcher(
                    new PathPatternParserServerWebExchangeMatcher(
                        "/api/login", HttpMethod.POST))
                .authenticationSuccessHandler((exchange, authentication) -> {
                    exchange.getExchange().getResponse()
                        .setStatusCode(HttpStatus.NO_CONTENT);
                    return Mono.empty();
                })
                .authenticationFailureHandler((exchange, exception) -> {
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
            .csrf(csrf -> csrf.csrfTokenRepository(
                new WebSessionServerCsrfTokenRepository()
            ))
            .build();
    }
}
~~~

**Scope and conditions of this snippet:**

- This is an **alternative** to Servlet, not a configuration to mix into a Servlet application.
- Matcher/login/logout configuration APIs can vary slightly across Spring Security versions; verify method signatures against your target version.
- When using form login, the POST endpoint expects **form-urlencoded credentials**, unless you implement a custom authentication converter.
- No user provider, JWT decoder, or Identity Provider is shown here because the lesson focuses on **SPA + session cookies**.
- `.pathMatchers("/api/login").permitAll()` does not disable CSRF on the POST.
- Reactive's default logout handler may differ from Servlet in how it clears security context vs. `WebSession`; if policy requires **invalidating the entire WebSession**, add `WebSessionServerLogoutHandler` or an appropriate handler and test post-logout access.
- To make unauthenticated API calls return JSON `401` instead of redirecting to an HTML login form, configure an authentication entry point/response policy and test it. Do not assume default `formLogin()` handles AJAX failures under the same contract as this custom handler.

### 12.3. Reactive CSRF Endpoint

In WebFlux, the CSRF token is typically exposed by `CsrfWebFilter` as a publisher on the exchange. This endpoint actively subscribes and returns the token as JSON:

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
class ReactiveCsrfApiController {

    @GetMapping("/api/csrf")
    Mono<ResponseEntity<Map<String, String>>> csrf(
            ServerWebExchange exchange) {

        Mono<CsrfToken> token =
            exchange.getAttribute(CsrfToken.class.getName());

        return token.map(csrf -> ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(Map.of(
                "headerName", csrf.getHeaderName(),
                "parameterName", csrf.getParameterName(),
                "token", csrf.getToken()
            )));
    }
}
~~~

This example assumes the request passed through `CsrfWebFilter` and the exchange attribute is populated per active configuration/version. If a custom request handler omits that attribute or uses a different integration pattern, adapt the endpoint accordingly.

**Never call `block()` inside a controller** just to unwrap the token. Return the publisher so the reactive runtime subscribes to it.

### 12.4. Reactive API Controller

~~~java
import java.util.Map;

import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Controller;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.web.server.ServerWebExchange;

import reactor.core.publisher.Mono;

@Controller
class ReactiveProfileApiController {

    private final ReactiveProfileService profiles;

    ReactiveProfileApiController(ReactiveProfileService profiles) {
        this.profiles = profiles;
    }

    @GetMapping("/api/me")
    @org.springframework.web.bind.annotation.ResponseBody
    Mono<Map<String, String>> me(ServerWebExchange exchange) {
        return exchange.getPrincipal()
            .map(p -> Map.of("username", p.getName()));
    }

    record RenameRequest(String displayName) {}

    @PostMapping("/api/profile")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    @org.springframework.web.bind.annotation.ResponseBody
    Mono<Void> rename(
            ServerWebExchange exchange,
            @RequestBody Mono<RenameRequest> request) {

        return Mono.zip(exchange.getPrincipal(), request)
            .flatMap(tuple -> {
                String name = tuple.getT2().displayName();

                if (name == null || name.isBlank()
                        || name.length() > 80) {
                    return Mono.error(new ResponseStatusException(
                        HttpStatus.BAD_REQUEST, "Invalid name"));
                }

                return profiles.renameIfAuthorized(
                    tuple.getT1().getName(), name);
            });
    }
}
~~~

`ReactiveProfileService` is a **hypothetical service** returning `Mono<Void>` that must enforce authorization, validation, and persistence/transactions. In a reactive runtime, never run blocking JDBC calls directly on the event loop. The SPA HTTP/CSRF rules remain the same as Servlet: GET is read-only; POSTs carrying a session cookie must include a valid token.

### 12.5. WebSession Cookies and Reverse Proxy

If the application manages cookies with `CookieWebSessionIdResolver` on a Spring Framework version supporting `addCookieInitializer`:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.server.session.CookieWebSessionIdResolver;
import org.springframework.web.server.session.WebSessionIdResolver;

@Configuration
class SpaWebSessionCookieConfig {

    @Bean
    WebSessionIdResolver webSessionIdResolver() {
        CookieWebSessionIdResolver resolver =
            new CookieWebSessionIdResolver();

        resolver.setCookieName("SESSION");
        resolver.addCookieInitializer(cookie -> cookie
            .path("/")
            .secure(true)
            .httpOnly(true)
            .sameSite("Lax"));

        return resolver;
    }
}
~~~

The same deployment conditions apply as in Servlet: public HTTPS, trusted forwarding headers, inspecting the real `Set-Cookie` header, and checking whether Spring Session or a custom resolver overrides cookie issuance.

## 13. Sessions Across Multiple Instances

A real deployment often looks like:

~~~text
                         +--> Spring node A --+
Browser → Nginx /api/ --|                     |--> Shared session store
                         +--> Spring node B --+
~~~

If the CSRF repository stores tokens in the session while each node keeps an isolated in-memory session store:

~~~text
GET /api/csrf  -> Node A issues token bound to session A
POST /api/...  -> Node B cannot find expected token for session A
=> 403 or lost authentication
~~~

There are two common strategies:

- **Sticky sessions:** The load balancer pins a user to the same node; evaluate behavior during node failover, scaling, and LB cookie handling.
- **Shared session store:** Use Spring Session or stack-appropriate `WebSession` sharing with consistent TTLs, serializers, and session invalidation across nodes.

Never fix multi-node failures by **disabling CSRF**. Inspect node IDs, session resolution, token repository, store TTL, and cookie `Path`/`Domain`.

### 13.1. Session Fixation and Token Lifecycle

After login, the session ID may be rotated under session fixation protection, and any pre-login CSRF token may be invalidated. The SPA should fetch a fresh token **after successful authentication**.

After logout, the previous session and token may be cleared. A POST running concurrently with logout in another tab must be handled according to transaction/authorization policy—never trust a stale token to bypass authentication.

### 13.2. Page Reloads and Multiple Tabs

- Reloading the SPA clears in-memory CSRF state → call `GET /api/csrf` again.
- Multiple tabs share session cookies **without necessarily sharing JS memory**; each tab can hold its own masked token that remains valid under the same repository.
- When tab A logs out while tab B retains stale UI → subsequent requests from tab B can get `401`/`403`; prompt the user to log in again rather than reusing stale sessions/tokens.
- If using a cookie CSRF repository read by JS, account for cookie scope, raw/masked handling, session changes, and post-logout cookie cleanup.

## 14. Testing Servlet with MockMvc

### 14.1. Session + CSRF API Test Matrix

| ID | Scenario | Request | Expected outcome |
|---|---|---|---|
| **SPA-01** | Pre-login CSRF fetch | `GET /api/csrf` | Returns JSON `headerName`/`token` with no caching |
| **SPA-02** | Protected API without login | `GET /api/me` without session | `401` per configured entry point |
| **SPA-03** | POST with session and valid token | `POST /api/profile` with token header | Passes CSRF, updates if authorized |
| **SPA-04** | POST with session, missing token | `POST /api/profile` without CSRF header | `403` per policy, no update |
| **SPA-05** | POST with session and wrong token | `POST /api/profile` with forged header | `403`, no update |
| **SPA-06** | Login without token | `POST /api/login` with credentials | Does not create an authenticated session |
| **SPA-07** | Login with token | Pre-auth session + valid token | Passes CSRF; succeeds/fails per credentials |
| **SPA-08** | Post-login request | GET fresh token then POST | Fresh session-bound token succeeds |
| **SPA-09** | Logout without token | `POST /api/logout` | Blocked; user stays logged in |
| **SPA-10** | Logout with valid token | `POST /api/logout` | Clears auth per policy |
| **SPA-11** | GET with mutating query params | `GET /api/profile?displayName=...` | Does not mutate data |
| **SPA-12** | Token from session B | Cookie A + token B | Blocked with session-bound synchronizer token |
| **SPA-13** | Proxy strips CSRF header | POST through proxy, header missing | Blocked; fix proxy instead of disabling CSRF |
| **SPA-14** | Non-existent API route | `GET /api/not-found` | Backend returns API error, not `200 index.html` |
| **SPA-15** | Browser + HTTPS proxy | GET/POST via public URL | Cookie, `Location`, forwarded scheme/host accurate |

### 14.2. MockMvc: Valid, Missing, and Invalid Tokens

Assuming the app exposes `POST /api/profile` as in Section 8 and includes `spring-security-test`:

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
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class SpaServletCsrfTests {

    @Autowired MockMvc mvc;

    @Test
    void validTokenInHeaderPassesCsrf() throws Exception {
        mvc.perform(post("/api/profile")
                .with(user("alice"))
                .with(csrf().asHeader())
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"displayName\":\"Alice New\"}"))
            .andExpect(status().isNoContent());
    }

    @Test
    void missingTokenIsRejected() throws Exception {
        mvc.perform(post("/api/profile")
                .with(user("alice"))
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"displayName\":\"Wrong\"}"))
            .andExpect(status().isForbidden());
    }

    @Test
    void invalidTokenIsRejected() throws Exception {
        mvc.perform(post("/api/profile")
                .with(user("alice"))
                .with(csrf().asHeader().useInvalidToken())
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"displayName\":\"Wrong\"}"))
            .andExpect(status().isForbidden());
    }
}
~~~

These tests use **mock authentication** and a token helper. They do not prove a **real** browser received the cookie, the proxy preserved the header, or the JS endpoint's masked token works end-to-end. Add round-trip tests as well.

### 14.3. MockMvc: GET Token, Preserve Session, POST Using Real Token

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
class SpaServletRoundTripTests {

    @Autowired MockMvc mvc;
    @Autowired ObjectMapper mapper;

    @Test
    void issuedTokenInSameSessionPasses() throws Exception {
        MvcResult issue = mvc.perform(
                get("/api/csrf").with(user("alice")))
            .andExpect(status().isOk())
            .andReturn();

        JsonNode csrfJson = mapper.readTree(
            issue.getResponse().getContentAsString());

        String header = csrfJson.get("headerName").asText();
        String token = csrfJson.get("token").asText();
        MockHttpSession session = (MockHttpSession)
            issue.getRequest().getSession(false);

        mvc.perform(post("/api/profile")
                .session(session)
                .with(user("alice"))
                .header(header, token)
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"displayName\":\"Alice New\"}"))
            .andExpect(status().isNoContent());

        mvc.perform(post("/api/profile")
                .session(session)
                .with(user("alice"))
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"displayName\":\"Should Not Save\"}"))
            .andExpect(status().isForbidden());
    }
}
~~~

Conditions:

- `GET /api/csrf` must genuinely access the token and store it in the session; tests should assert the session is non-null rather than silently creating a new session on POST.
- With a session-backed repository and XOR handler, submit the **token returned by the response**, never an internal raw token.
- Mock principals still differ from browser login; for production-like coverage, establish a real authenticated session and use the server-issued session cookie.
- After negative cases, **verify `ProfileService`/database recorded no unintended changes**.

### 14.4. Testing Login and Logout Paths

You can sequence:

~~~text
1. GET /api/csrf -> receive pre-login token + session cookie
2. POST /api/login (form-urlencoded, valid token) -> 204 and authenticated session
3. GET /api/csrf after login -> current session token
4. GET /api/me -> expected user
5. POST /api/logout without token -> rejected; still authenticated
6. POST /api/logout with token -> 204
7. GET /api/me with old cookie -> no longer authenticated
~~~

Using `with(user())` across every request **does not verify** real login/logout; `with(user())` injects a principal even after the session has logged out. For the flow above, run real form login with a test user fixture, a cookie jar/session API, and verify post-logout access **without injecting mock authentication**.

## 15. Testing Reactive with WebTestClient

Example for WebFlux where `POST /api/profile` returns `204` on valid input:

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
class SpaReactiveCsrfTests {

    @Autowired ApplicationContext context;

    WebTestClient client() {
        return WebTestClient.bindToApplicationContext(context)
            .apply(springSecurity())
            .build();
    }

    @Test
    void validTokenAllowsUpdate() {
        client().mutateWith(mockUser("alice"))
            .mutateWith(csrf())
            .post().uri("/api/profile")
            .contentType(MediaType.APPLICATION_JSON)
            .bodyValue("{\"displayName\":\"Alice New\"}")
            .exchange()
            .expectStatus().isNoContent();
    }

    @Test
    void missingTokenIsRejected() {
        client().mutateWith(mockUser("alice"))
            .post().uri("/api/profile")
            .contentType(MediaType.APPLICATION_JSON)
            .bodyValue("{\"displayName\":\"Wrong\"}")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void wrongTokenIsRejected() {
        client().mutateWith(mockUser("alice"))
            .post().uri("/api/profile")
            .header("X-CSRF-TOKEN", "invalid-token")
            .contentType(MediaType.APPLICATION_JSON)
            .bodyValue("{\"displayName\":\"Wrong\"}")
            .exchange()
            .expectStatus().isForbidden();
    }
}
~~~

`mutateWith(csrf())` simulates a valid token in reactive security tests. To verify the real flow:

- Call `GET /api/csrf` to subscribe to the token and capture the `WebSession` cookie;
- Call `POST /api/profile` with the **same `WebSession` cookie** and token header;
- Test missing, wrong, and cross-session tokens;
- Assert database/state after each request;
- Verify response headers through the real proxy via browser E2E.

A `WebTestClient` bound to the application context is not a browser and does not enforce SameSite/CORS or full browser cookie storage. Tests tracking cookies must **explicitly manage a cookie jar/session** or run against a live server.

## 16. Browser E2E: Test the Public Origin Directly, Not Just the Backend

An application may work flawlessly against `http://localhost:8080/api/profile` yet fail through `https://app.example.com/api/profile` because of proxy path/header rewriting, `Secure`/`SameSite` cookies, caching, or redirects.

Always test **through the public URL** in supported browsers.

### 16.1. "Single Real Origin" Scenario

Using an authorized test environment such as `https://app.example.test` with valid DNS/hosts and HTTPS certificates:

1. **Load SPA:** Visit `https://app.example.test/`. Network shows `index.html` and assets loading from the same origin without CSP/MIME blocks.
2. **Deep link:** Navigate directly to `/settings` or reload the page. Reverse proxy returns `index.html`, and the SPA router renders the right view.
3. **API 404 check:** Call `GET /api/unknown-path`. Backend returns an API error, **not** 200 SPA HTML.
4. **Pre-login CSRF fetch:** Call `GET /api/csrf`. Check JSON `headerName`/`token`, `Cache-Control: no-store`, and session cookie if issued.
5. **Login via POST:** Send form-urlencoded test username/password with the CSRF token. Confirm POST reaches `/api/login` instead of being rewritten to `/login` or returning `index.html`.
6. **Inspect cookies:** Check `Set-Cookie` after login and `Cookie` on subsequent requests; confirm `Secure`, `HttpOnly`, `SameSite`, `Path`, and `Domain` make sense.
7. **Post-login token fetch:** GET `/api/csrf` in the same browser context; never reuse an old token if authentication invalidated it.
8. **GET current user:** `GET /api/me` returns the logged-in user. Never infer authentication solely from cookie presence.
9. **Valid POST:** `POST /api/profile` with current token header/value and valid JSON; verify a single update and `204` response.
10. **POST missing token:** Send with the same session cookie but omit the CSRF header. Confirm rejection and **unchanged data**.
11. **POST wrong token:** Send a forged token or a token from session B. Confirm rejection and zero side effects.
12. **Logout via POST:** Send `POST /api/logout` with token; afterward, `GET /api/me` must no longer be authenticated.
13. **Stale tab check:** Confirm old tokens/sessions are rejected for write actions.
14. **Assets/headers check:** Inspect CSP on `index.html`, HTTPS/HSTS per policy, `Content-Type`, and cache headers per response type.

**Never use production data or real accounts for mutating test cases.** Use test fixtures, resettable state, and secret-free HTTP evidence logs.

### 16.2. Testing Two Browser Contexts and Two Tokens

For a session-backed synchronizer token:

~~~text
Browser Context A (cookie jar A):
    GET /api/csrf -> token A
    POST /api/profile with cookie A + token A -> allowed if authenticated

Browser Context B (cookie jar B):
    GET /api/csrf -> token B

Browser Context A:
    POST /api/profile with cookie A + token B -> rejected

After negative case:
    database/profile and business events remain unchanged.
~~~

Never use **two tabs in the same browser context** to simulate two sessions: they share cookies. For session-backed repositories, isolate cookie jars genuinely.

### 16.3. Testing Cross-Site and Same-Site Subdomains

Alongside same-origin tests, maintain separate test origins:

~~~text
https://app.example.test          Same-origin SPA and API
https://blog.example.test         Cross-origin, potentially same-site
https://attacker.other.test       Cross-site
~~~

- From `blog`, submit a form POST to `app.example.test/api/profile`: `SameSite=Lax` or `Strict` cookies may be sent because it is **same-site**. **Without a valid token**, the CSRF filter must reject it.
- From `attacker` on another site, trigger a **top-level GET** to the app: a `Lax` cookie may be sent; GET must perform no write actions.
- From `attacker`, submit a cross-site form POST: the browser may withhold the cookie via SameSite, yet that is only the **cookie layer**—it does not prove the CSRF filter is sound if credentials arrive via another context.
- From another origin using JS `fetch`: distinguish CORS preflight/response blocks from a server POST returning `403`.

**Important note:** cURL/Postman can send arbitrary `Cookie` headers even when real browsers would withhold them; use those tools to test **server enforcement**, not as proof of browser SameSite behavior.

### 16.4. Two Independent Verification Groups

| Group | Question | Appropriate tools |
|---|---|---|
| **Server security** | Are missing/wrong CSRF tokens rejected? | `MockMvc`, `WebTestClient`, integration tests |
| **Browser + reverse proxy** | Do cookies/headers/methods/paths reach the backend accurately over the public origin? | Browser DevTools, Playwright/Cypress, or authorized browser automation |
| **Business state** | Do rejected requests truly persist zero changes? | Database assertions, fake services, event recorders |
| **Session lifecycle** | Do login/logout/timeout/scaling maintain accurate user/token state? | Multi-request end-to-end runs, cookie jars, and session stores |
| **Header/document policy** | Are CSP/HSTS present on the **actual HTML**? | Network response headers on `index.html` and deep links |
| **CORS/Fetch Metadata** | How does the browser classify same-origin/same-site/cross-site requests? | Browser Network tab, `Origin`, and `Sec-Fetch-*` headers when sent |

Tests that hit the backend directly skip half of this lesson's critical path: **TLS edge → proxy → cookie → security chain → API**.

## 17. Troubleshooting Table for SPAs Behind a Reverse Proxy

| Symptom | Likely cause | How to check |
|---|---|---|
| SPA loads, yet `/api/me` returns HTML instead of JSON | Proxy falls back to `index.html` or default login redirect | Inspect Network response body/Content-Type; exclude `/api/**` from fallback and configure API entry point |
| API returns `404` only behind the proxy | `proxy_pass` rewrites away `/api` prefix or backend mapping differs | Compare public request URI with backend-received URI; check trailing slash on `proxy_pass` |
| `GET /api/csrf` works, yet POST always returns `403` | Cookie/session not preserved, CSRF header stripped, or token format mismatch | Compare GET/POST cookies, `headerName`/token, session ID scope, and request handler |
| Login returns `204`, yet `/api/me` returns `401` | Cookie not stored/sent, session/auth context not persisted, or wrong node | Check `Set-Cookie`/`Cookie`, `Domain`/`Path`, session store, and LB |
| Browser reports CORS despite same-origin design | JS is calling `api.example.com` or `localhost:8080` directly | Check Request URL in Network tab and change base URL to `/api/**` |
| SPA `fetch` does not send cookie | Cookie `Path`/`Domain`/`Secure`, expired session, credentials mode, or third-party policy | Inspect HTTP `Cookie` header, public scheme, and host |
| Login/redirect points to `http://...` or internal hostname | Wrong forwarded proto/host or backend trusting headers improperly | Check proxy trust, `X-Forwarded-*`, URL builders, and redirects |
| Proxy returns `502 Bad Gateway` | Upstream unreachable, wrong port, or internal timeout/TLS failure | Check upstream health and sanitized proxy logs |
| JSON POST returns `415` or `400` | Body, `Content-Type`, or controller contract mismatch | Inspect `Content-Type`, converters, validation, and payload |
| `GET /settings` works, reloading `/settings` returns `404` | Missing SPA deep-link fallback | Use `try_files ... /index.html` for frontend routes, never for APIs |
| JS asset MIME error, browser refuses to execute | Fallback returned HTML for a missing JS file | Return `404` for missing `/assets/**`; enforce accurate `Content-Type` and `nosniff` |
| CSP header appears on API responses, not on SPA | Spring only serves `/api/**`, while Nginx serves `index.html` | Emit CSP from the layer serving the HTML and test deep links |
| Cookie with `SameSite=None` is blocked | Missing `Secure`/HTTPS or browser blocks third-party cookies | Inspect browser cookie warnings and re-evaluate whether `None` is needed |
| Login/logout works on node A, fails on node B | Session store not shared, LB not sticky, or mismatched TTLs | Inspect session affinity/store and expected CSRF token |
| Intermittent CSRF failures after login/logout | Token invalidated while SPA retains old token | Fetch `GET /api/csrf` after auth changes; never retry POSTs blindly |
| GET request mutates data | Backend uses GET as a write method; CSRF ignores GET by default | Move mutation to POST/PUT/PATCH/DELETE and verify zero side effects |
| Browser gets `403`, yet `MockMvc` `with(csrf())` passes | Test helper skips real token rendering, proxy, and real cookies | Test GET token → preserve session → POST via public URL |
| `X-CSRF-TOKEN` header never reaches Spring | WAF/proxy rule strips or alters the header | Compare browser-sent headers with backend-received headers; fix allowlist/forwarding |
| Session cookies appear in logs | Overly verbose proxy or application logging | Mask `Cookie`, `Set-Cookie`, `Authorization`, CSRF headers, and sensitive fields |
| API `POST /api/logout` gets `302` to HTML | Logout success handler/entry point mismatches SPA contract | Standardize JSON/status contract and test post-logout access |
| SPA still runs old JS after deployment | `index.html` cached too aggressively or bundle fingerprints mismatched | Verify `no-cache` on `index.html` and immutable versioned assets |

### 17.1. Distinguishing 401, 403, and 404

- **`401 Unauthorized`:** For APIs, typically means unauthenticated or rejected credentials. If the security chain uses a form-login entry point, the backend may return an **HTML redirect** instead of 401.
- **`403 Forbidden`:** Can mean a missing/invalid CSRF token **or** missing user permissions. Never assume every 403 is CSRF.
- **`404 Not Found`:** Can stem from wrong backend mapping or reverse proxy rewriting; if the response body is `index.html` with status 200, it is a routing/fallback misconfiguration.
- **`405 Method Not Allowed`:** Wrong HTTP method; `GET /api/login` may violate the contract if only POST login exists.
- **`502/504`:** Typically proxy/upstream/network/timeout failures, not the CSRF filter.
- **CORS error:** Browser may prevent JS from reading the response; check whether the request actually reached the backend.

For debugging, record the HTTP method, public/upstream request URI, matched security chain, status, **cookie presence (boolean)**, CSRF header/field name, and exception class. **Never log raw session IDs, access tokens, refresh tokens, or CSRF tokens.**

## 18. Architectural Choices to Weigh

### 18.1. Session Cookie or Bearer Token?

This lesson uses **session cookies**. An SPA can alternatively attach Bearer access tokens explicitly via JavaScript.

| Architecture | Browser → Spring credential | How should CSRF be evaluated? |
|---|---|---|
| Same-origin SPA + `HttpSession` cookie | Browser sends `JSESSIONID` automatically | **Keep CSRF** on write requests |
| Same-origin SPA + JWT in cookie | Browser sends JWT cookie automatically | **Still evaluate CSRF**, even if backend is stateless |
| Same-origin SPA + Bearer-only API | JS explicitly attaches `Authorization: Bearer`, no cookie fallback | Cookie-style CSRF is typically not central once **proven bearer-only** |
| SPA → same-origin BFF | Browser sends BFF cookie | **Keep CSRF at the BFF** |
| SPA Bearer access token + refresh cookie | API: explicit header; refresh: ambient cookie | **Evaluate refresh/login/logout separately** |

Never drop CSRF merely because an app is labeled "SPA", "REST", or "JWT". Evaluate the **actual credentials accepted by the backend** and how the browser transmits them.

### 18.2. Should Frontend and Backend Be Split onto Subdomains?

Using `https://app.example.com` and `https://api.example.com` is another viable option for certain infrastructures. However, it requires addressing **cross-origin fetches**, CORS, credentials mode, cookie scope, and CSRF token transport.

**Same-origin behind a proxy** usually simplifies browser/API interactions when everything can live under one public domain. It is an integration choice, not automatically "absolute security" if the proxy, SPA, or backend is misconfigured.

### 18.3. Should the SPA Load the Token from a Cookie Instead of JSON?

- **Session-backed JSON endpoint:** Keeps the session cookie `HttpOnly` and serves server-generated tokens for headers; requires one token GET in the lifecycle.
- **Cookie token repository:** Convenient for some client frameworks that automatically read `XSRF-TOKEN`, yet requires careful cookie scope and raw/masked handler configuration.
- **Server-rendered HTML embedding token:** Works when the backend actually renders the HTML shell; if Nginx serves static files, Spring cannot inject tokens into that shell by default.

Pick **one consistent model** and run round-trip tests; never mix repositories/handlers haphazardly.

## 19. Production-Readiness Checklist

| Check | Success criterion |
|---|---|
| **Public origin** | SPA and `/api/**` share the same scheme/host/port in Network DevTools |
| **HTTPS** | Browsers use HTTPS exclusively; HSTS verified per policy |
| **Proxy routing** | `/assets/**` serves real assets; `/api/**` reaches backend; SPA deep links fall back |
| **No API fallback** | Backend 401/403/404 responses never turn into `200 index.html` |
| **Forwarded headers** | Public host/scheme/port detected accurately; only trusted proxies accepted |
| **Cookies** | `HttpOnly`, `Secure`, `SameSite`, host/path properly set and actually sent by browsers |
| **CSRF endpoint** | `GET /api/csrf` uses the configured repository/handler with `no-store` |
| **CSRF unsafe methods** | Cookie-authenticated POST/PUT/PATCH/DELETE enforce token validation |
| **Login** | `POST /api/login` validates pre-auth CSRF and returns an SPA-friendly success response |
| **Post-login** | SPA fetches a fresh token if invalidated; `/api/me` confirms identity |
| **Logout** | POST with token; old session is no longer authenticated |
| **Authentication/authorization** | Every write endpoint enforces server-side permission checks |
| **XSS/CSP** | Safe DOM sinks, CSP on real SPA HTML, script governance |
| **Cache** | `index.html` revalidates; fingerprinted assets cached; API tokens/auth uncached |
| **Multi-node** | Session/CSRF store stays consistent across LB node switches |
| **Observability** | Logs redact `Cookie`/`Authorization`/CSRF/PII |
| **Testing** | Valid/missing/invalid token; cross-session; login/logout; proxy E2E; zero side effects |
| **Browser support** | Verified SameSite/third-party cookie behavior for any cross-site integrations |

## 20. Self-Assessment Questions

**Question 1.** The SPA runs at `https://app.example.com`, and Nginx forwards `/api/**` to `http://spring-service:8080`. Does the browser treat `fetch("/api/me")` as cross-origin?

**Answer:** No. The browser calls `https://app.example.com/api/me` on the same origin as the page; the proxy-to-upstream hop is not a cross-origin browser request.

**Question 2.** Same-origin SPA and API avoid CORS—can you therefore disable CSRF for `JSESSIONID`-based POSTs?

**Answer:** No. The browser automatically attaches session cookies whenever cookie policy permits; external sites can still trigger certain requests. CSRF tokens are an independent protection layer from CORS.

**Question 3.** Why call `GET /api/csrf` when `index.html` is served statically by Nginx?

**Answer:** Nginx serving a static HTML file does not access Spring's CSRF repository. Tokens can be deferred and not yet generated, so the SPA needs an explicit channel to obtain a token before POST login or write actions.

**Question 4.** A pre-login GET token works, yet the first POST after login returns `403`. What should you inspect?

**Answer:** Authentication may have rotated the session and invalidated the pre-login token. The SPA should fetch a fresh token after login; also inspect cookies, raw/masked handler alignment, proxy paths, and the CSRF header.

**Question 5.** Why does `proxy_pass http://spring_backend/;` behave differently from `proxy_pass http://spring_backend;` inside `location /api/`?

**Answer:** Adding the trailing `/` URI can strip/replace the `/api/` prefix, changing the path the backend receives. Align the URL contract and verify the actual backend request URI.

**Question 6.** Nginx returns `index.html` with CSP, so `/settings` has CSP while `/api/me` does not. What should you verify?

**Answer:** CSP protecting the HTML page must be present on the SPA document response loaded by the browser; backend API responses follow their own security-header policy. Verify headers by response producer rather than assuming Spring adds headers to Nginx static files.

**Question 7.** `JSESSIONID` is `HttpOnly`. Does JavaScript need it changed to `HttpOnly=false` to call the API?

**Answer:** No. The browser automatically attaches the cookie to eligible same-origin `fetch` calls; the SPA obtains its CSRF token via a JSON endpoint or dedicated channel without reading the session ID.

**Question 8.** `MockMvc` `with(csrf().asHeader())` passes, yet SPA requests behind the proxy fail with `403`. Why?

**Answer:** The test helper injects a valid token at the server layer, whereas E2E requests may lose cookies, have headers stripped by the proxy, mismatch masked/raw formats, or submit stale tokens. Trace each hop from browser through proxy to backend.

**Question 9.** Two tabs in the same browser have the SPA open; tab A logs out, and tab B submits an old form and gets rejected. Should you disable CSRF for older forms?

**Answer:** No. Old sessions/tokens are no longer valid; prompt tab B to refresh state and re-authenticate if needed rather than allowing stale-session requests through.

**Question 10.** An API uses no session cookies and accepts only a Bearer header explicitly set by JS. Might CSRF evaluation differ?

**Answer:** Yes, if you verify the API strictly accepts credentials never sent automatically by browsers and has no cookie/Basic/BFF fallback. Even then, that decision rests on the authentication mechanism—not merely on "same-origin" or "SPA".

## Conclusion

**A same-origin SPA behind a reverse proxy** is a deployment architecture where the browser sees one public origin for **HTML/assets and APIs**, while the reverse proxy routes `/`, `/assets/**` to SPA static files and `/api/**` to the Spring backend. As a result, same-origin `fetch("/api/...")` calls **avoid complex CORS setups**, yet same-origin **does not replace CSRF protection** when browsers automatically attach session cookies.

A sound integration aligns: **`Secure; HttpOnly; SameSite` session cookies**, a `GET /api/csrf` token endpoint, the `X-CSRF-TOKEN` header on unsafe requests, token refresh after login/logout, SPA-friendly API entry points, accurate public URLs behind the proxy, distinct cache policies for tokens/HTML/assets, and CSP/HSTS/security headers applied at **the layer that actually produces each response**.

In **Spring Security Servlet**, the primary pieces are `HttpSecurity`, `SecurityFilterChain`, `CsrfFilter`, and `HttpSessionCsrfTokenRepository`. In **Reactive/WebFlux**, they are `ServerHttpSecurity`, `SecurityWebFilterChain`, `CsrfWebFilter`, and `WebSessionServerCsrfTokenRepository`. Regardless of stack, test **valid/missing/invalid tokens, cookies/sessions, login/logout, zero side effects, and proxy behavior on the public origin**.

This is a flagship integration exercise for the **SPRING_SECURITY_HTTP_PROTECTION** module, demonstrating how CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session protection reinforce one another rather than acting in isolation.

## References

- [Spring Security — CSRF Protection (Servlet)](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html): token repositories, deferred tokens, XOR masking, and SPAs.
- [Spring Security — CSRF Protection (WebFlux)](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html): CSRF web filter and WebSession tokens.
- [Spring Security — Servlet Form Login](https://docs.spring.io/spring-security/reference/servlet/authentication/passwords/form.html): form login and authentication flow.
- [Spring Security — Reactive Form Login](https://docs.spring.io/spring-security/reference/reactive/authentication/passwords/form.html): form authentication in WebFlux.
- [Spring Security — HTTP Security Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html): CSP, HSTS, and default headers.
- [Spring Framework — CookieWebSessionIdResolver](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/server/session/CookieWebSessionIdResolver.html): session cookies for WebFlux.
- [MDN — Same-origin policy](https://developer.mozilla.org/en-US/docs/Web/Security/Same-origin_policy): origins, response-read rules, and cross-page boundaries.
- [MDN — Request credentials](https://developer.mozilla.org/en-US/docs/Web/API/Request/credentials): `fetch` credentials modes.
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie): `Secure`/`HttpOnly`/`SameSite`/`Domain`/`Path` cookies.
- [NGINX — ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): `proxy_pass`, URI handling, and forwarding headers.
- [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): threat model and layered CSRF defenses.
