# SameSite Cookies, CSRF Tokens, and Origin Checks by Application Model

A browser-facing REST API can authenticate sessions accurately and authorize resources properly yet still be tricked into mutating data if a logged-in user visits a malicious site. Browsers can **automatically attach cookies** to requests sent to the API; if the server relies solely on cookies to accept an action, an external page can cause the browser to perform unintended actions on the user's behalf. This is the **Cross-Site Request Forgery (CSRF)** vulnerability class.

In the **INTEGRATION_API_REST** module, we design REST APIs around resources, URIs, HTTP methods, and status codes with clear data contracts. For the **Browser APIs** chapter, the contract must additionally specify **how browsers send credentials, which origins may call the API, and which anti-CSRF mechanism protects state-changing operations**. The right configuration depends on the application model; no single cookie or CORS rule fits all.

## 1. Understand the Attack Path Before Configuring

Suppose a user logs in to `https://api.example.test` with a session cookie. The API exposes an email update endpoint:

~~~http
POST /api/v1/profile/email HTTP/1.1
Host: api.example.test
Cookie: __Host-session=<session-id>
Content-Type: application/x-www-form-urlencoded

email=new-address@example.test
~~~

If the backend allows changing the email on this request without verifying **user intent**, a page at `https://attacker.test` can submit a form targeting the endpoint:

~~~html
<form method="POST" action="https://api.example.test/api/v1/profile/email">
  <input type="hidden" name="email" value="attacker@example.test">
</form>
<script>document.forms[0].submit();</script>
~~~

The browser decides whether to attach cookies based on cookie attributes and request context. In configurations where cookies accompany cross-site requests, the server sees a valid session even though the user never asked to change their email. The attacking page **does not need to read the response** to trigger side effects; therefore, blocking cross-origin JavaScript reads via CORS is insufficient to stop CSRF.

The example assumes the endpoint accepts `application/x-www-form-urlencoded`. If the endpoint accepts only `application/json` and requires a custom header, a plain HTML form cannot issue the expected format; that provides useful risk reduction, yet an explicit CSRF policy is still required because legacy endpoints, alternative content types, or overly broad CORS policies can exist.

**Key takeaway:** CSRF exploits credentials **sent automatically by the browser**, typically session cookies, JWT-bearing cookies, or other auth cookies. APIs accepting only Bearer tokens explicitly placed in the `Authorization` header by JavaScript/application code do not share the same traditional CSRF vector; they must still address XSS, token leakage, CORS, and authorization.

### Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **same-origin** from **same-site**, and explain the behavior of `SameSite=Strict`, `Lax`, and `None`.
2. Design CSRF tokens using either synchronizer tokens or signed double-submit cookies, and state the security requirements of each.
3. Combine `Origin`, `Referer`, Fetch Metadata, and CORS checks in layered defense.
4. Select policies for server-rendered web apps, same-origin SPAs, cross-subdomain SPAs, cross-site SPAs, BFFs, and Bearer-token REST APIs.
5. Configure Spring Security and test valid requests, missing/invalid tokens, disallowed origins, and blocked side effects.

## 2. Same-Origin Differs from Same-Site

**Origin** is defined by the tuple `scheme + host + port`. Two URLs are same-origin only when all three match. **Site** in modern cookie rules typically evaluates **scheme + registrable domain** (schemeful same-site); subdomains and ports do not change the site the way they change the origin.

| URL A | URL B | Same-Origin? | Same-Site? | Reason |
| --- | --- | --- | --- | --- |
| `https://app.example.test` | `https://app.example.test/profile` | Yes | Yes | Same scheme, host, and default port |
| `https://app.example.test` | `https://api.example.test` | No | Yes | Different subdomain, same scheme and registrable domain |
| `https://app.example.test` | `https://app.example.test:8443` | No | Yes | Different port, still same site |
| `http://app.example.test` | `https://app.example.test` | No | No under schemeful same-site | Different scheme |
| `https://app.example.test` | `https://attacker.test` | No | No | Different registrable domain |

In practice, browsers consult the **Public Suffix List** to determine the registrable domain; you cannot always guess it by taking the last two hostname labels. For `localhost`, IP addresses, and special domains, test in the actual target browsers and deployment environment.

~~~mermaid
flowchart LR
    A["app.example.test<br/>Frontend SPA"] -->|"Cross-origin, same-site"| B["api.example.test<br/>REST API"]
    C["attacker.test<br/>External page"] -->|"Cross-site"| B
    B -->|"Cookie for api.example.test"| D["Server session"]
~~~

This distinction matters: `SameSite=Lax` may allow the browser to send cookies to `api.example.test` when JavaScript runs at `app.example.test`, because the two hosts are **same-site**; yet the JavaScript call is still **cross-origin** and needs CORS for the frontend to read the response. Conversely, a compromised subdomain can also be same-site with the API. Hence **`SameSite` does not stop all scenarios originating from a less-trusted origin within the same site**.

## 3. Choosing Cookie Attributes by Real Boundaries

Example session cookie scoped strictly to the issuing host:

~~~http
Set-Cookie: __Host-session=<opaque-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

- `Secure` requires cookies to be sent over secure connections per browser rules; in production, still enforce HTTPS and proper certificate verification.
- `HttpOnly` stops JavaScript from reading cookies directly via `document.cookie`; it does not stop XSS from issuing requests on the logged-in user's behalf.
- `Path=/` scopes the cookie across all paths on the host. `Path` is not an authorization boundary and does not isolate apps sharing an origin.
- The `__Host-` prefix on supporting browsers mandates `Secure`, `Path=/`, and **no `Domain` attribute**, keeping the cookie **host-only** so it cannot be set across the parent domain.
- `SameSite` governs which **cross-site** contexts attach the cookie; it does not replace CSRF tokens or `Origin` checks.

### 3.1. Strict, Lax, and None

| Attribute | Primary Behavior | When to Consider |
| --- | --- | --- |
| `SameSite=Strict` | Omits cookies on requests treated as cross-site, including link navigations arriving from another site | High-sensitivity actions or apps that can accept impacted inbound-link UX |
| `SameSite=Lax` | Sends cookies in same-site contexts and certain cross-site top-level navigations using safe methods, typically `GET` | Common default starting point for web sessions |
| `SameSite=None; Secure` | Permits cookies in cross-site contexts when browser policies allow | Only when cross-site/third-party cookies are genuinely required, paired with strict CSRF tokens and `Origin` checks |

Never build apps assuming cookies omitting `SameSite` behave identically to `Lax` across every browser. Browsers differ in default behavior, and some apply temporary compatibility exceptions for **newly created** cookies in top-level `POST` navigations. Set attributes explicitly and test supported browsers.

Keep all `GET`, `HEAD`, and HTTP-defined safe methods **free of business state changes**. `Lax` still sends cookies on certain cross-site top-level `GET` navigations. If `GET /api/v1/accounts/42/close` locks an account, `Lax` will not save that flawed design. State-changing operations must use appropriate methods such as `POST`, `PUT`, `PATCH`, or `DELETE` and carry CSRF protection when relying on cookies.

`SameSite=None` does not guarantee third-party cookies will always work: browsers, privacy settings, incognito modes, or cookie partitioning can restrict or block them. When an SPA and API occupy separate registrable domains, evaluate a **Backend for Frontend (BFF) same-origin with the frontend** before choosing a third-party cookie architecture.

### 3.2. Session Cookie Lifecycle

Issue cookies over HTTPS with reasonable lifetimes, rotate sessions on login/privilege elevation, and invalidate them on logout or detected risk. When replacing a cookie, match name/path/domain carefully so stale cookies do not linger. A `__Host-` cookie omits `Domain`; thus sibling subdomains cannot overwrite cookies for that exact host under prefix rules in supporting browsers.

Never put JWTs or session IDs in URLs, logs, error responses, or pages running third-party scripts. A JWT inside a cookie remains an **automatically attached** browser credential and still requires CSRF evaluation; a JWT in `Authorization: Bearer ...` set explicitly by the app has a different threat model, yet storing it in `localStorage` exposes it to XSS.

## 4. CSRF Tokens: Proving Request Intent

A CSRF token is an unpredictable value that an attacker on another site cannot forge or retrieve through normal web mechanisms. The server requires the token on state-changing requests, verifies it before running business logic, and rejects missing/invalid tokens.

### 4.1. Synchronizer Token Pattern for Server-Side Sessions

This fits backends maintaining server-side sessions:

1. Upon creating a session, the server binds a sufficiently random CSRF token to it; the token can be exposed via HTML forms, a dedicated JSON endpoint, or same-origin page metadata.
2. The frontend submits the token in the form body or a custom header such as `X-CSRF-TOKEN` on `POST`/`PUT`/`PATCH`/`DELETE`.
3. The server compares the submitted token against the value bound to **the exact current session** before invoking business services. Missing, wrong, or cross-session tokens must return `403 Forbidden`.
4. When the login session changes or expires, handle CSRF token refresh consistently with the session lifecycle, especially across login/logout. The frontend may need to re-fetch the token.

Example exchange, assuming frontend `https://app.example.test` is allowed to call `https://api.example.test`:

~~~http
GET /api/v1/csrf HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Cookie: __Host-session=<session-id>

HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin

{"headerName":"X-CSRF-TOKEN","token":"<opaque-token>"}
~~~

Next:

~~~http
POST /api/v1/profile/email HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Cookie: __Host-session=<session-id>
Content-Type: application/json
X-CSRF-TOKEN: <opaque-token>

{"email":"new-address@example.test"}

HTTP/1.1 204 No Content
~~~

Here, `<session-id>` and `<opaque-token>` are placeholders, not real secrets. `204` indicates the update succeeded with no response body. Fetching the token via `GET` is appropriate when the endpoint only reads/creates the session-protecting token without running sensitive business mutations; avoid caching token responses or allowing untrusted origins to read them.

**Never send CSRF tokens in URLs/query strings**: URLs leak into history, `Referer`, proxies, and logs. Never write tokens to audit logs or error bodies. Tokens must be unpredictable and verified without leaking details via comparisons or error messages; they never replace authentication, authorization, or object/tenant checks.

### 4.2. Double-Submit Cookies When Not Storing CSRF Tokens Server-Side

Another pattern sends the CSRF token in a JavaScript-readable cookie and asks the client to **echo the token** in a header, which the server compares. However, **naive double-submit**—merely comparing cookie to header—can be defeated when an attacker controls a subdomain capable of injecting cookies, or when tokens are not bound to a session identity.

If using stateless double-submit, prefer **signed double-submit**: the token contains a random nonce plus a server-secret MAC **bound to an authenticated session identifier**. The server validates the signature/MAC, session binding, and header-to-cookie match; never accept client-minted tokens solely because two strings match. Protect signing keys, support key rotation, and never send keys to clients. Avoid substituting PII or a public session ID string for the secret signing key.

Example readable token cookie:

~~~http
Set-Cookie: XSRF-TOKEN=<signed-token>; Path=/; Secure; SameSite=Lax
~~~

This cookie typically **omits `HttpOnly`** if the SPA reads it to populate a header. This is a **CSRF token cookie**, not the login cookie: the session cookie must remain `HttpOnly`. Reading the token cookie from JS works only if cookie domain/path permit; an SPA at `app.example.test` **cannot read** a host-only cookie set by `api.example.test`. When frontend and API are cross-origin, serve the token from a CORS-restricted JSON endpoint or use a BFF/same-origin setup. Never widen the session cookie's `Domain` just so the frontend can read it.

In Spring Security, `CookieCsrfTokenRepository.withHttpOnlyFalse()` supports client-side token cookies. It is one **building block**, not a complete guarantee of signed double-submit or session binding. To achieve true signed double-submit, implement/verify an appropriate repository and validator or use a security-reviewed mechanism. In Spring Security 6, when using token cookies with SPAs, understand **deferred tokens**, **BREACH/XOR token masking**, and reading raw tokens from headers; do not copy configuration from older versions/frameworks without testing login, logout, and post-login requests.

### 4.3. Which Requests Must Be Protected?

CSRF protection should cover every **unsafe** operation under HTTP semantics: typically `POST`, `PUT`, `PATCH`, `DELETE`, plus any custom methods causing side effects. Keep safe methods like `GET`/`HEAD` free of business state changes. For `OPTIONS` preflights, the frontend is not yet performing business work, so do not require CSRF tokens on preflights; actual requests must still pass token and permission checks.

Commonly overlooked targets include login CSRF (forcing a browser into an attacker-controlled account), logout CSRF, email changes, transaction approvals, uploads/imports, cookie-based token refreshes, job creation, GraphQL `POST` mutations, and cookie-authenticated WebSocket handshakes. For WebSockets, evaluate the **handshake `Origin`** and per-message permissions independently; HTTP `SameSite`/CSRF tokens do not authorize subsequent frames after connection.

## 5. Origin, Referer, Fetch Metadata, and CORS: Clear Separation of Roles

### 5.1. Checking Origin on Side-Effecting Operations

Browsers normally send an `Origin` header on `POST`/Fetch/CORS requests, indicating the **request-initiating origin**. For cookie-session endpoints, match it against an **exact allowlist**, such as:

~~~text
https://app.example.test
https://api.example.test
~~~

Never match using prefixes like `startsWith("https://app.example.test")`, which lets `https://app.example.test.attacker.test` slip through. Compare scheme, hostname, and port; never equate `http://` with `https://`, and never trust `Origin: null` by default. Source allowed origins from trusted configuration, never from unvalidated `Host` or `X-Forwarded-Host` headers.

When **`Origin` is present and wrong**, return `403` before mutating data. When **`Origin` is missing**, `Referer` may be inspected if policy allows, though `Referer` can also be stripped by privacy settings or proxies. Define a strict rule: either require `Origin` on sensitive browser endpoints, or accept requests missing `Origin` **only when a valid CSRF token and all other security checks pass**. Never treat "no `Origin`" as implicitly trusted.

`Origin` checking is a **supporting browser anti-CSRF layer**; it does not prove user identity or stop non-browser callers, since HTTP clients like cURL can set arbitrary headers. Authentication and authorization remain mandatory.

### 5.2. Fetch Metadata as an Additional Defense Layer

Supporting browsers attach headers such as:

~~~http
Sec-Fetch-Site: cross-site
Sec-Fetch-Mode: navigate
Sec-Fetch-Dest: document
~~~

Backends can reject state-changing requests carrying `Sec-Fetch-Site: cross-site` outside explicitly defined exceptions. Still, `same-site` **does not mean every subdomain is trustworthy**, and some browsers/callers omit Fetch Metadata. Therefore, Fetch Metadata only supplements CSRF tokens and `Origin` policies. Be careful not to break legitimate OAuth callbacks, payment redirects, or webhooks before analyzing their call paths; those require their own authentication/anti-forgery controls.

### 5.3. CORS Governs Cross-Origin **Read** Access in Browsers

CORS lets servers declare which origins may read responses or send preflighted requests. It differs from CSRF:

- A plain HTML form can issue a cross-origin request **without server permission to read the response**.
- Certain Fetch requests with non-simple headers/MIME types force a browser preflight; if CORS denies it, the browser generally does not send the actual request. Never rely on this as your sole CSRF policy.
- `Access-Control-Allow-Origin` does not grant access to server resources; the backend must still authenticate sessions/Bearer tokens and check permissions.
- With cross-origin cookies, the client needs `credentials: "include"` and the backend needs `Access-Control-Allow-Credentials: true` alongside one **specific origin** in `Access-Control-Allow-Origin`. Never combine wildcard `*` with credentials.

CORS example for an SPA at `https://app.example.test`:

~~~http
OPTIONS /api/v1/profile/email HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token

HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: GET, POST, PUT, PATCH, DELETE
Access-Control-Allow-Headers: content-type,x-csrf-token
Vary: Origin
~~~

`OPTIONS` is a preflight request; browsers omit session credentials on preflights per the CORS protocol. Handle preflights **before demanding authentication or CSRF tokens for the business request**. Whenever responses depend on `Origin`, configure `Vary: Origin`; frameworks may also include `Vary: Access-Control-Request-Method` and `Vary: Access-Control-Request-Headers`. Never echo arbitrary request origins; restrict CORS with an allowlist and test unknown origins, `Origin: null`, and wrong schemes/ports.

## 6. Choosing a Solution by Application Model

| Model | Browser-Sent Credentials | Preferred Configuration | CSRF Protection |
| --- | --- | --- | --- |
| Server-rendered HTML pages, session cookies | Cookie auto-attached same-origin | `Secure`, `HttpOnly`, `SameSite=Lax` or `Strict` per UX | Synchronizer token in forms + `Origin` check on sensitive actions |
| **Same-origin** SPA and API | Session cookie auto-attached | Host-only cookie, HTTPS; no CORS needed for same-origin calls | Token via JSON endpoint/header + `Origin`/Fetch Metadata where helpful |
| SPA `app.example.test` → API `api.example.test` | API cookie under `credentials: include`; cross-origin yet same-site | API host-only cookie + `SameSite=Lax`; credentialed CORS allowlist | CSRF token via JSON endpoint, exact `Origin` check; do not rely solely on `SameSite` across subdomains |
| SPA on a completely different site from API | Cross-site cookie needs `SameSite=None; Secure`, may be blocked by browsers | Consider BFF/same-origin; if cross-site cookies are unavoidable, test browser support | CSRF token + `Origin` allowlist, and test third-party cookie restrictions |
| BFF same-origin with frontend | Browser sends session cookie only to BFF; BFF holds tokens to call downstream APIs | Host-only cookie on BFF, HTTPS, server-side sessions and secrets | BFF checks CSRF; internal APIs verify service tokens and permissions |
| Public REST API / Java client / mobile using Bearer in `Authorization` | No cookies auto-attached if client does not use cookies | HTTPS, audience/scope-validated tokens, CORS if browsers call the API | Traditional CSRF typically not needed for Bearer-only; still maintain XSS/token hygiene and authorization |

In hybrid applications, **classify by endpoint and actual credential mechanism**, not simply by calling it a "REST API." For example, `/api/v1/me` using session cookies needs CSRF on updates, whereas `/api/v1/jobs/callback` receiving HMAC-signed webhooks has a different threat model. If an endpoint accepts **both cookies and Bearer tokens**, ensure there is no bypass omitting CSRF when a browser can still authenticate via cookies. In OAuth/OIDC redirect logins, `state` and PKCE solve authorization-flow threats; they **do not replace** CSRF tokens for post-login application actions.

### 6.1. Frontend Fetch for a Cookie-Based SPA

Example JavaScript running at `https://app.example.test`, calling an API on the same site yet different origin:

~~~javascript
const API = "https://api.example.test";

// Obtain CSRF token; session cookie is sent by browser to API host.
const tokenResponse = await fetch(API + "/api/v1/csrf", {
  credentials: "include",
  cache: "no-store"
});
if (!tokenResponse.ok) throw new Error("Failed to obtain CSRF token");
const { headerName, token } = await tokenResponse.json();

const updateResponse = await fetch(API + "/api/v1/profile/email", {
  method: "POST",
  credentials: "include",
  headers: {
    "Content-Type": "application/json",
    [headerName]: token
  },
  body: JSON.stringify({ email: "new-address@example.test" })
});
if (!updateResponse.ok) throw new Error("Update failed");
~~~

In production, handle `401`/`403`, expired sessions, and rotated tokens; after login/logout, the frontend may need to fetch a fresh token. Never put tokens in URLs or logs, and never allow untrusted origins to read the token endpoint. `credentials: "include"` only asks the browser to attach credentials **when cookie policies permit**; it cannot override `SameSite` or third-party cookie blocking.

## 7. Sample Configuration with Spring Security 6 / Spring Boot 3

The following illustrates an API using **server-side HTTP sessions**, not Bearer JWTs on browser endpoints. Spring Security provides synchronizer CSRF tokens out of the box via `HttpSessionCsrfTokenRepository`. We keep CSRF enabled, expose the token via a JSON endpoint, allow one specific SPA origin, and add an `Origin` check for state-changing requests. Business service types represent application abstractions.

### 7.1. Production Session Cookie Settings

~~~yaml
server:
  servlet:
    session:
      cookie:
        name: __Host-session
        secure: true
        http-only: true
        same-site: lax
        path: /
~~~

This assumes the app/ingress ensures HTTPS and **omits `Domain`** on the session cookie. Behind a TLS terminator, configure trusted forwarded headers and network boundaries properly so secure requests are recognized. When SPA and API sit on different subdomains, the API's host-only cookie is still sent to the API when `SameSite` and `credentials: "include"` are satisfied; the SPA never needs to read the session cookie value.

### 7.2. Filter Chain for Session Cookies, CSRF, and CORS

~~~java
@Configuration
@EnableWebSecurity
public class BrowserSecurityConfig {

    @Bean
    SecurityFilterChain browserChain(HttpSecurity http) throws Exception {
        return http
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.IF_REQUIRED))
            .csrf(Customizer.withDefaults()) // Do not disable CSRF when using cookies.
            .cors(Customizer.withDefaults())
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/v1/csrf").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/v1/public/**").permitAll()
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .addFilterBefore(new UnsafeOriginFilter(), CsrfFilter.class)
            .build();
    }

    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of("https://app.example.test"));
        cors.setAllowedMethods(List.of("GET", "POST", "PUT", "PATCH", "DELETE"));
        cors.setAllowedHeaders(List.of("Content-Type", "X-CSRF-TOKEN"));
        cors.setAllowCredentials(true);
        cors.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/**", cors);
        return source;
    }
}
~~~

In the Java file, import the corresponding Spring Security, Spring Web CORS, and `java.util.List` types. `formLogin` merely illustrates form-based login; if using JSON login or OIDC, configure authentication separately **while ensuring CSRF continues to protect login endpoints and cookie-authenticated actions**. `anyRequest().authenticated()` is insufficient for privileged actions: add `hasAuthority`/`@PreAuthorize` and object/tenant checks accordingly.

Spring Security 6 uses **deferred CSRF tokens** and **XOR/BREACH token masking** by default. When a controller returns the token as JSON, the frontend should send back the exact token provided by the server in the header indicated by `CsrfToken`. Across login/logout, Spring Security may clear old tokens; clients should fetch a fresh token. Never disable masking or cache tokens across sessions merely because an initial test fails.

### 7.3. CSRF Token Endpoint and Update Endpoint

~~~java
@RestController
class BrowserApiController {
    private final ProfileService profiles;

    BrowserApiController(ProfileService profiles) {
        this.profiles = profiles;
    }

    @GetMapping("/api/v1/csrf")
    ResponseEntity<Map<String, String>> csrf(CsrfToken csrfToken) {
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(Map.of(
                "headerName", csrfToken.getHeaderName(),
                "token", csrfToken.getToken()));
    }

    @PostMapping("/api/v1/profile/email")
    ResponseEntity<Void> changeEmail(
            Authentication authentication,
            @RequestBody ChangeEmailRequest body) {
        profiles.changeEmail(authentication.getName(), body.email());
        return ResponseEntity.noContent().build();
    }
}

record ChangeEmailRequest(String email) {}
~~~

`ProfileService` is an application service to implement with profile-edit authorization for the principal and email validation. Spring Security injects `CsrfToken` into the request so the controller can return it; `CacheControl.noStore()` instructs compliant caches not to store the response. Issue tokens only for trusted origins without opening cross-origin reads broadly. If the endpoint is callable before login, the authentication flow must still defend against login CSRF and issue a new token when session authentication changes.

### 7.4. Additional Origin Verification

The following filter illustrates a policy to **deny when `Origin` is present yet not in the allowlist**. It does not replace CSRF tokens; requests missing `Origin` must still pass through `CsrfFilter` with a valid token. Depending on business requirements, you may reject unsafe requests missing `Origin` outright if every legitimate client sends `Origin`.

~~~java
public final class UnsafeOriginFilter extends OncePerRequestFilter {
    private static final Set<String> ALLOWED = Set.of(
        "https://app.example.test",
        "https://api.example.test"
    );
    private static final Set<String> SAFE = Set.of("GET", "HEAD", "OPTIONS");

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain) throws ServletException, IOException {
        String origin = request.getHeader("Origin");
        boolean unsafe = !SAFE.contains(request.getMethod());

        if (unsafe && origin != null && !ALLOWED.contains(origin)) {
            response.sendError(HttpServletResponse.SC_FORBIDDEN);
            return;
        }
        chain.doFilter(request, response);
    }
}
~~~

Add imports for `jakarta.servlet.*`, `jakarta.servlet.http.*`, `org.springframework.web.filter.OncePerRequestFilter`, `java.io.IOException`, and `java.util.Set` for Spring Boot 3. Register the filter **once** inside the chain covering browser endpoints; if using multiple `SecurityFilterChain` beans, verify `securityMatcher` and ordering so no fallback chain exposes a looser path. If the app serves non-cookie machine callers, separate Bearer/API-key policies cleanly rather than disabling CSRF broadly.

This filter cannot verify `Origin` on non-browser HTTP clients; authn/authz are still required. In production, source the origin list from managed, validated configuration rather than request parameters. Never let `Origin: null` or unvetted origins slip past.

## 8. Status Codes and Error Handling

| Scenario | Typical HTTP Status | Notes |
| --- | --- | --- |
| No valid session / unauthenticated | `401 Unauthorized` for JSON APIs, or login redirect for intentional form UIs | Default `formLogin` may redirect; SPAs should define clear error contracts |
| Valid session, missing/invalid CSRF token | `403 Forbidden` | Do not execute operation; avoid leaking server tokens |
| `Origin` present and not allowlisted | `403 Forbidden` | Reject before mutating data |
| Valid token, missing business permission | `403 Forbidden` | CSRF token does not grant authorization |
| Has role/permission, resource outside object/tenant scope | `403` or `404` per consistent policy | Check before side effects |
| Valid request, update succeeds with no body | `204 No Content` | Reflects successful business action |
| Session expires between SPA fetching and sending token | `401` or `403` per auth/CSRF flow | Frontend refreshes session/token safely; never retry writes infinitely |

An error response for missing CSRF:

~~~http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/forbidden",
  "title": "Forbidden",
  "status": 403,
  "detail": "Request was rejected."
}
~~~

This illustrates Problem Details; Spring may return a different shape unless a custom `AccessDeniedHandler` or `AuthenticationEntryPoint` is configured. Never return `200 OK` for rejected requests, and never leak tokens, session IDs, or stack traces in error pages. On financial/order-mutation endpoints, pair CSRF with idempotency and business-state checks to prevent duplicate actions on retry.

## 9. Testing HTTP, Spring, and Browsers

Merely asserting that a response contains `SameSite=Lax` is **insufficient**. You must prove that tokenless requests from untrusted origins cause no side effects, valid requests succeed, and CORS never leaks tokens to unauthorized origins.

### 9.1. Test Matrix

| Request Condition | Expected | Invariant to Prove |
| --- | --- | --- |
| Logged in, `POST` missing CSRF token | `403` | Email/DB unchanged |
| Logged in, wrong or cross-session token | `403` | No events, jobs, or messages emitted |
| Logged in, valid token, allowed `Origin` | `204` on sample endpoint | Modifies only the right account |
| Valid token, yet present and invalid `Origin` | `403` from `UnsafeOriginFilter` | Zero updates |
| No valid session, arbitrary token | `401` or login redirect per API | Zero updates |
| `OPTIONS` preflight from allowed origin | Permitted per CORS, no CSRF required | Business logic not executed |
| Preflight and actual request from untrusted origin | Denied CORS or rejected by backend | Zero side effects |
| `SameSite=Lax` cookie, cross-site `GET` navigation | Cookie may attach per browser rules | `GET` changes zero state |
| Cross-subdomain yet same-site SPA | Cookie sent when eligible; CORS matches origin | CSRF token remains mandatory |
| Session changes after login/logout | Client gets new token; stale token handled properly | Cross-session actions rejected |

### 9.2. Spring Security Test Example

For an application with the `POST /api/v1/profile/email` controller and `UnsafeOriginFilter` above:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class BrowserCsrfIT {
    @Autowired MockMvc mvc;

    @Test
    void missingCsrfTokenIsForbidden() throws Exception {
        mvc.perform(post("/api/v1/profile/email")
                .with(user("alice"))
                .header("Origin", "https://app.example.test")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"email\":\"new@example.test\"}"))
            .andExpect(status().isForbidden());
    }

    @Test
    void validTokenAndTrustedOriginAreAccepted() throws Exception {
        mvc.perform(post("/api/v1/profile/email")
                .with(user("alice"))
                .with(csrf())
                .header("Origin", "https://app.example.test")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"email\":\"new@example.test\"}"))
            .andExpect(status().isNoContent());
    }

    @Test
    void invalidTokenIsForbidden() throws Exception {
        mvc.perform(post("/api/v1/profile/email")
                .with(user("alice"))
                .with(csrf().useInvalidToken())
                .header("Origin", "https://app.example.test")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"email\":\"new@example.test\"}"))
            .andExpect(status().isForbidden());
    }

    @Test
    void untrustedOriginIsForbiddenEvenWithToken() throws Exception {
        mvc.perform(post("/api/v1/profile/email")
                .with(user("alice"))
                .with(csrf())
                .header("Origin", "https://attacker.test")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"email\":\"new@example.test\"}"))
            .andExpect(status().isForbidden());
    }
}
~~~

This example requires `spring-security-test` and the corresponding static imports for `MockMvc`, `SecurityMockMvcRequestPostProcessors`, JUnit, and HTTP types. The success test assumes `ProfileService` is wired in the test context with valid data. Assert DB state or verify the service was never invoked on rejected tests; **checking the HTTP status code alone does not prove zero side effects**. Do not mock away all filters or disable Spring Security in tests.

`with(csrf())` supplies a token for `MockMvc` without simulating real browser cookie/`Origin` behavior. Supplement it with Playwright/Cypress or real browser tests to verify `SameSite`, `Secure`, `HttpOnly`, `credentials: "include"`, and cross-site scenarios. Use production-like hostnames and HTTPS; `localhost` assumptions can give misleading results for schemeful site or cookie behavior. Dedicated tests should also cover login/logout token rotation, same-site sibling subdomains, tokens from another session, and ensuring tokens never leak via CORS/caching.

### 9.3. Verifying with cURL

Example checking that the backend rejects requests missing a CSRF token (never leave real tokens in shell history or public logs):

~~~bash
curl -i -X POST https://api.example.test/api/v1/profile/email \
  -H "Origin: https://app.example.test" \
  -H "Content-Type: application/json" \
  -H "Cookie: __Host-session=<test-session-id>" \
  --data '{"email":"new@example.test"}'
~~~

With a valid test session yet **missing token**, expect `403` and zero data changes. Another test sending a valid token with `Origin: https://attacker.test` must also be rejected under the sample policy. Note that cURL can set any `Origin` header and does not enforce `SameSite` like a browser: cURL verifies **server-side controls**, whereas `SameSite`/CORS require real browser tests.

## 10. Common Implementation Mistakes

1. **Relying on `SameSite` without tokens:** misses same-site cross-origin attacks, state-changing `GET` navigations, inconsistent cookie configs, and varying browser policies.
2. **Trusting CORS as the sole CSRF defense:** HTML form requests can trigger side effects even when the attacker's JavaScript cannot read responses.
3. **Using `SameSite=None` to fix cookie issues without browser evaluation:** cookies may still be restricted; token/`Origin` policies weaken and behavior becomes unreliable.
4. **Comparing cookie token to header only:** naive double-submit without session binding or exposed to subdomain cookie injection can be bypassed.
5. **Opening CORS to all subdomains:** a subdomain controlled by another team or external party can read CSRF tokens/session data under misconfigured credentials.
6. **Disabling CSRF globally because REST uses JSON:** some endpoints still use cookies, form login, `multipart/form-data`, legacy paths, or logout.
7. **Putting tokens in query strings:** tokens leak into logs, `Referer`, and history, and may be cached.
8. **Equating CSRF tokens with authorization:** a valid token is only one prerequisite to accept a request, not proof of permission to update an object.
9. **Checking `Origin` by string prefix or trusting forwarded headers:** easily admits lookalike domains or spoofed proxy headers.
10. **Failing to test across login/logout:** stale tokens/sessions cause failures or unexpected behavior; SPAs need clear token-refresh flows.

## 11. Hands-On Exercises

**Exercise 1 — Site/origin classification.** Given three URLs `https://app.shop.example.test`, `https://api.shop.example.test`, and `https://help.example.test:8443`, determine which pairs are same-origin/same-site under schemeful site rules, and explain why CORS is still needed for JS calls from `app` to `api`. Suppose a third-party-managed subdomain is taken over: does `SameSite=Strict` protect the API from that source on its own?

**Exercise 2 — Architecture-driven design.** A team supports four clients: (a) session-based server-rendered HTML; (b) SPA and API on different subdomains of the same site; (c) SPA hosted on a third-party domain; (d) Java CLI sending Bearer tokens. Build a table of cookies, CORS, tokens, `Origin` policies, and test scenarios for each client. Identify where a BFF should be used and why.

**Exercise 3 — Fixing a vulnerability.** The following code relies solely on a session:

~~~java
@PostMapping("/api/v1/orders/{id}/approve")
ResponseEntity<Void> approve(@PathVariable UUID id) {
    orderService.approve(id);
    return ResponseEntity.noContent().build();
}
~~~

Add authentication, `orders.approve` permission checks, object-level authorization, and CSRF protection for session cookies. Write tests proving requests missing tokens or carrying untrusted `Origin`s cannot approve orders, and valid tests approve only orders within the caller's scope. Never use `GET` for approval.

**Exercise 4 — Building an end-to-end test suite.** In Spring Boot 3, implement `GET /api/v1/csrf` and `POST /api/v1/profile/email`. Configure a host-only session cookie with `SameSite=Lax`, a CORS allowlist for `https://app.example.test`, and an `Origin` filter. Use `MockMvc` to test missing/invalid tokens, wrong `Origin`, and valid requests. Use browser automation to prove `HttpOnly` prevents JS from reading the cookie, the cookie attaches automatically to the right host, and cookie/CSRF defenses cannot be bypassed from `https://attacker.test`.

### Completion Criteria

Solutions meet expectations when they (1) distinguish site and origin accurately; (2) explain automatic credential attachment in each model; (3) bind CSRF tokens properly to sessions or use sound signing/binding; (4) enforce exact `Origin`/CORS allowlists without replacing authn/authz; (5) prove rejected requests cause zero side effects; and (6) handle login/logout/token refresh consistently.

## 12. Code Review Checklist

- [ ] All endpoints using cookie authentication are inventoried; state-changing operations use proper HTTP methods.
- [ ] Session cookies explicitly set `Secure`, `HttpOnly`, `SameSite`, reasonable lifetimes, and no unintended wide `Domain`.
- [ ] CSRF tokens are unpredictable, session-bound/properly signed, absent from URLs/logs/caches, and refreshed when needed.
- [ ] Unsafe requests missing/failing tokens are rejected **before** updating DBs, publishing messages, or calling external services.
- [ ] `Origin` policies compare exact scheme, host, and port, with explicit rules for absent/`null` `Origin` and trusted proxies.
- [ ] CORS never reflects arbitrary origins; credentials apply only to approved origins; preflights run before business authentication.
- [ ] Cross-subdomain SPAs test `SameSite` and CORS independently; cross-site cookies use browser-compatible solutions or a BFF.
- [ ] Tests cover login/logout, token rotation, wrong-session CSRF, untrusted same-site subdomains, spoofed `Origin`s, and zero side effects.

**Remember:** **`SameSite`** governs when browsers send cookies by *site*; **CSRF tokens** prove a mutating request came from a legitimate app flow; **`Origin` checks** verify the expected browser source; **CORS** limits cross-origin reading. Combining them to match session, SPA, BFF, or Bearer API models creates consistent protection for browser-facing REST APIs.
