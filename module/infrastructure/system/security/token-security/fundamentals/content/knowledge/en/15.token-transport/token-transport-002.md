# Cookie transport

## Learning Objectives

In the **Token transport** chapter of the token security module, **cookie transport** is the mechanism by which a browser receives a credential from a server via `Set-Cookie`, stores it according to cookie policies, and automatically sends it back via `Cookie` on matching requests. This is a **transport mechanism**; it is distinct from JWT/opaque format, access/refresh token purpose, and API authorization decisions.

After this lesson, you will be able to:

1. Describe the full lifecycle of a cookie from a `Set-Cookie` response to a `Cookie` request, and distinguish it from `Authorization: Bearer`.
2. Accurately explain cookie transmission scope via **host, Domain, Path, scheme, SameSite, Secure**, as well as browser policies.
3. Distinguish **same-origin**, **same-site**, and **cross-site** when a frontend calls an API; know when `fetch(..., { credentials: "include" })` and CORS are required.
4. Demonstrate why cookie transport is vulnerable to **CSRF**, even with `HttpOnly` and `Secure`; apply appropriate CSRF defenses.
5. Choose between a **Backend for Frontend (BFF) session cookie** or an API model that accepts tokens directly via cookies; keep access tokens, refresh tokens, and ID tokens bound to their proper purposes.
6. Handle cookie issuance, refresh, logout, rotation, proxies/CDNs, logging, and testing across real browser flows.

## 1. What is cookie transport?

Cookie transport operates across **two HTTP directions**:

- **Server → browser:** the response includes a `Set-Cookie` header specifying the cookie's name, value, scope, and attributes.
- **Browser → server:** subsequent requests automatically have a `Cookie` header attached by the browser when host, path, expiration, scheme, `SameSite`, and browser-specific rules are satisfied.

~~~mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant App as Web App / BFF
    participant RS as Resource Server
    U->>B: Sign in
    B->>App: POST /login (per auth mechanism)
    App->>App: Create or rotate session ID
    App-->>B: Set-Cookie: __Host-session=...; Secure; HttpOnly
    B->>B: Store cookie per browser policy
    B->>App: GET /orders + Cookie: __Host-session=...
    App->>App: Validate session and access policy
    App->>RS: Authorization: Bearer access token (if using BFF)
    RS-->>App: Authorized data
    App-->>B: Appropriate response
~~~

In the diagram, **the browser does not need to know the OAuth access token** when the BFF keeps tokens on the backend. The cookie value can simply be an **opaque session ID** pointing to a server-side session. This is a common architectural pattern, **not a mandatory requirement of OAuth 2.0**.

### A concise HTTP exchange

~~~http
HTTP/1.1 200 OK
Set-Cookie: __Host-session=<RANDOM_OPAQUE_ID>; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=900
Cache-Control: no-store
Content-Type: application/json

{"authenticated":true}
~~~

After the browser receives and stores it:

~~~http
GET /account HTTP/1.1
Host: app.example.test
Cookie: __Host-session=<RANDOM_OPAQUE_ID>
~~~

`<RANDOM_OPAQUE_ID>` is only a placeholder; **never use sample strings in production**. Session IDs must be generated using a cryptographic random source, be unpredictable, and have an expiration and server-side revocation state.

**Key point:** the client **does not send back the attributes** `Secure`, `HttpOnly`, `SameSite`, or `Path` in the `Cookie` request header. Those attributes are enforced by the browser when managing and selecting cookies; the server receives a `Cookie` header containing only name–value pairs (potentially multiple cookies).

## 2. How does cookie transport differ from the Authorization header?

OAuth 2.0 Bearer Token Usage (RFC 6750) standardizes sending bearer access tokens, with the `Authorization` header as the recommended approach:

~~~http
GET /orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN>
~~~

By contrast, cookie transport uses:

~~~http
GET /orders HTTP/1.1
Host: api.example.test
Cookie: __Host-session=<SESSION_ID>
~~~

The two approaches **differ in who decides to attach the credential**:

| Criterion | `Authorization` header | Cookie transport |
|---|---|---|
| Who attaches the credential to the request? | Client code or HTTP client explicitly adds the header. | Browser automatically attaches matching cookies per cookie policy. |
| Common credentials | Bearer/DPoP-bound access token. | Session ID, occasionally access/refresh tokens depending on design. |
| CSRF risk from ambient credentials | Does not appear automatically like cookies when an attacker only induces a browser form submission; still depends on actual architecture. | **Yes**, if the browser automatically attaches cookies and the server lacks CSRF protection. |
| XSS risk | Scripts with access to the token can read/abuse it; same-origin scripts can also issue requests. | `HttpOnly` prevents scripts from reading the cookie, **but scripts can still send requests**. |
| OAuth Resource Server compatibility | Standard bearer token approach when the API supports RFC 6750. | Requires the API/BFF to explicitly interpret cookies; not all resource servers read cookies by default. |
| Cross-origin browsers | CORS when using JavaScript fetch; the `Authorization` header typically triggers preflight. | CORS/credentials **and** cookie policy, `SameSite`, and CSRF. |
| Non-browser clients | Easy to explicitly attach bearer tokens. | HTTP client must maintain a cookie jar/cookie management to use them. |

### Do not treat "cookie" as another name for JWT

A JWT can:

- Reside inside `Authorization: Bearer <JWT>`.
- Be kept on the backend and mapped via a session cookie.
- Be placed directly as a cookie value **if the architecture explicitly defines that ingestion and verification contract**.

Conversely, a `__Host-session` cookie may contain only a random ID; it **is not a JWT** and does not need decoding. **Transport ≠ token format ≠ token purpose.**

### What if a request carries both Cookie and Authorization?

This case requires an **explicit policy**. If the backend sometimes trusts the session cookie and sometimes trusts the bearer header based on arbitrary precedence, **credential confusion** can arise, selecting the wrong principal or applying permissions in the wrong context.

For example:

~~~http
GET /orders/42 HTTP/1.1
Host: api.example.test
Cookie: __Host-session=<SESSION_A>
Authorization: Bearer <TOKEN_FOR_USER_B>
~~~

The design must specify which endpoints accept cookies and which accept bearer tokens; if both mechanisms are allowed, define how duplicate or conflicting principals are handled—typically **rejecting conflicting requests** rather than silently choosing the broader privilege.

## 3. When does a browser decide to send a cookie?

A browser does not send every cookie on every request. The following attributes jointly govern **transmission scope and timing**:

| Attribute | Meaning during transport | Notes |
|---|---|---|
| **Host and `Domain`** | The cookie is sent to matching hosts/domains. | Omitting `Domain` creates a **host-only cookie**, limiting spread to subdomains. |
| **`Path`** | The browser attaches the cookie only to requests with a matching path. | Narrows transmission scope; **not a hard security boundary** between apps sharing an origin. |
| **`Secure`** | Sent only over secure channels, typically HTTPS. | Does not encrypt the cookie value in local storage. |
| **`HttpOnly`** | Restricts script APIs from reading/modifying the cookie. | Does not prevent the browser from automatically sending the cookie when scripts issue matching requests. |
| **`SameSite`** | Controls cookie sending in same-site/cross-site contexts. | Does not replace CSRF protection and is not synonymous with CORS. |
| **`Max-Age` / `Expires`** | Defines cookie lifetime in the browser. | Server sessions or tokens may expire **earlier** than the cookie. |
| **Browser policy** | Third-party cookie restrictions, privacy, partitioning, and size/count limits. | `SameSite=None; Secure` does not guarantee the browser will always send the cookie. |

### Host-only cookies vs. Domain cookies

Given hosts:

~~~text
https://app.example.test
https://api.example.test
https://blog.example.test
~~~

If `app.example.test` sets a cookie **without `Domain`**, the cookie belongs to the **app host** and is not automatically sent to `api.example.test` or `blog.example.test`.

If the cookie is set as:

~~~http
Set-Cookie: shared_session=<ID>; Domain=example.test; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Then the cookie can be sent to matching subdomains. This **widens the credential acceptance boundary**; do not set a broad `Domain` merely to "fix CORS" or "help the app call the API" unless truly necessary.

A frontend at `app.example.test` can perfectly well call an API at `api.example.test` when a **host-only cookie is issued by `api.example.test` itself**: that cookie is sent to the API while **not** being sent to the frontend host. This provides better scope isolation when the API genuinely uses cookies.

### Path does not replace access control

~~~http
Set-Cookie: refresh=<TOKEN>; Path=/auth/refresh; Secure; HttpOnly; SameSite=Strict
~~~

The cookie may only be automatically sent to `/auth/refresh` or matching paths. However, `Path` does not provide absolute security isolation between scripts, apps, or endpoints sharing the same origin. If a refresh token requires strong protection, you must still enforce token endpoint controls, CSRF defense, session checks, revocation, rotation, and authorization.

### The `__Host-` prefix helps prevent cross-host cookie confusion

~~~http
Set-Cookie: __Host-session=<OPAQUE_ID>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Browsers supporting the `__Host-` prefix require the cookie to be set from an appropriate secure context, **with `Secure`, with `Path=/`, and without `Domain`**. `__Secure-` requires `Secure` and a secure context, but **does not** enforce full host-only restrictions like `__Host-`.

Prefixes do not automatically enforce `HttpOnly` and do not replace CSRF defense, XSS protection, authorization, or revocation. In production, inspect the **actual `Set-Cookie` header** after gateways/proxies to verify all attributes.

## 4. Same-origin, same-site, and cross-site are three critical contexts

### What is an Origin?

An **Origin** is typically defined by **scheme + host + port**. For example:

~~~text
A = https://app.example.test
B = https://api.example.test
C = https://app.example.test:8443
~~~

- A → B: **cross-origin** (different host).
- A → C: **cross-origin** (different port).

JavaScript `fetch` across two origins is governed by the **Same-Origin Policy/CORS** regarding response readability and certain request rules.

### What is a Site?

Under modern cookie models, same-site generally evaluates **scheme** and **registrable domain** (schemeful same-site). With the illustrative hosts:

~~~text
https://app.example.test
https://api.example.test
~~~

The two URLs are generally considered **same-site**, even though they are **cross-origin**. Meanwhile:

~~~text
https://app.example.test
https://another.example.org
~~~

is **cross-site**. Switching from `https` to `http` can also make a request cross-site under **schemeful SameSite** rules, even on the same host/domain.

### Why does this distinction matter?

`SameSite` is a cookie attribute based on the concept of **site**, whereas **CORS is based on origin**. A `SameSite=Lax` cookie may be sent on a same-site request between `app.example.test` and `api.example.test` if Domain/host, Path, Secure, and other conditions align; however, the frontend still needs **CORS** to read a cross-origin API response.

**Do not assume same-site implies equal trust.** A compromised weak subdomain can issue **same-site** requests to an API subdomain. Therefore, `SameSite` **is not a standalone CSRF defense** for multi-subdomain applications.

## 5. What does SameSite govern during cookie transport?

| Value | General Behavior | Design Impact |
|---|---|---|
| **`Strict`** | Does not send the cookie on cross-site initiated requests per SameSite rules. | Blocks many cross-site requests, but can break certain login/OAuth callback flows. |
| **`Lax`** | May send the cookie on cross-site **top-level navigations** using safe methods, typically GET; restricts many cross-site POST cases. | Often suitable for web apps with GET callbacks, but not a complete CSRF defense. |
| **`None; Secure`** | Allows the cookie in cross-site contexts when browser policy permits. | `Secure` is mandatory in modern browsers; requires CSRF defense and accounting for third-party cookie blocking. |

Always **set `SameSite` explicitly** rather than relying on per-browser defaults. Some practical defaults include a short-lived POST exception for newly set cookies, so do not assume a cookie **without an explicit SameSite** behaves identically to explicit `SameSite=Lax`.

### OAuth/OIDC callbacks are a real-world test

Suppose the browser is at `https://auth.example.test` (Authorization Server) and is redirected back to `https://app.example.test/oauth/callback`.

~~~text
1. Browser -> app.example.test/login       : initiate OAuth, store state/PKCE
2. Browser -> auth.example.test/authorize  : user logs in / consents
3. AS -> Browser redirect                  : top-level GET to app callback
4. Browser -> app.example.test/callback    : login correlation cookie may need to be sent
5. Backend verifies state, PKCE, issuer, and completes flow
~~~

If the cookie holding login transaction correlation data is `SameSite=Strict`, it **might not be sent** when the browser returns to the app from another site, causing the flow to fail. `SameSite=Lax` generally works smoothly with **top-level GET redirects**.

If the system uses **OIDC `response_mode=form_post`** or a cross-site POST callback, you must design cookie/correlation and CSRF handling for that request; **do not** assume `Lax` will send the cookie. If `SameSite=None; Secure` is genuinely needed, you must also account for third-party cookie policies and additional protections.

`SameSite` **does not replace** `state`, `nonce` (when required by the profile), **PKCE**, or authorization response validation. These protect against different threats.

## 6. Why does cookie transport require CSRF protection?

**CSRF (Cross-Site Request Forgery)** occurs when an attacker induces a user's browser to send a request to a server that accepts authentication cookies, and the server fails to adequately verify request intent or origin.

~~~mermaid
sequenceDiagram
    actor U as Logged-in user
    participant Evil as Attacker website
    participant B as Browser
    participant App as App using session cookie
    U->>Evil: Opens untrusted page
    Evil->>B: Causes browser to send state-changing request
    B->>App: Request may attach session cookie per browser policy
    Note over App: Without CSRF/origin checks, the request may execute
    App-->>B: Response
~~~

An attacker **does not need to read the cookie** to attempt CSRF. `HttpOnly` prevents scripts from easily extracting the cookie value and `Secure` requires a secure channel, yet **neither proves that the user intended to perform the transaction**.

### Layered CSRF defenses to combine

1. **Do not use GET/HEAD for state-changing actions.** A cross-site top-level GET can carry `SameSite=Lax` cookies.
2. **CSRF tokens** on forms and state-changing requests, bound to the session or following an appropriate signed double-submit design.
3. **`Origin`/`Referer` validation** against trusted sources, with explicit rules when headers are absent.
4. **Fetch Metadata** headers such as `Sec-Fetch-Site` and `Sec-Fetch-Mode` as signals to block dangerous cross-site requests; do not treat them as a universal mandatory replacement for tokens across every app.
5. **Appropriate `SameSite`**, restricting untrusted subdomains and endpoint privileges.
6. **Authorization/step-up checks** for fund transfers, refunds, MFA changes, or high-risk actions.

Illustrative request using a CSRF token:

~~~http
POST /account/change-email HTTP/1.1
Host: app.example.test
Cookie: __Host-session=<OPAQUE_SESSION_ID>
Content-Type: application/json
X-CSRF-Token: <TOKEN_BOUND_TO_SESSION>

{"email":"new-address@example.test"}
~~~

The CSRF token may need to be readable by **legitimate JavaScript** via HTML, a protected endpoint, or a purposefully designed channel. **Do not remove `HttpOnly` from session/refresh tokens just so JS can read a CSRF token.**

### CORS is not a complete CSRF solution

A browser can **send** certain cross-origin requests even when attacker JavaScript cannot read the response due to CORS. Thus, "the API does not enable CORS" or "CORS only allows the app origin" **is not sufficient** as a replacement for CSRF defense when the server relies on cookies as credentials.

## 7. Cross-origin fetch with cookies: both browser policy and CORS

Suppose:

~~~text
Frontend: https://app.example.test
API:      https://api.example.test
~~~

The frontend calls the API:

~~~javascript
const response = await fetch("https://api.example.test/orders", {
  method: "GET",
  credentials: "include"
});

if (!response.ok) {
  throw new Error("Request failed");
}
const orders = await response.json();
~~~

`credentials: "include"` permits the browser to use credentials in cross-origin requests according to applicable rules. However, **it does not force the browser to send cookies that mismatch domain/path, are blocked by `SameSite`, or are blocked by cookie policies**.

### Proper CORS response for credentialed requests

If the API authorizes the frontend origin to make credentialed calls, the response can include:

~~~http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

- `Access-Control-Allow-Origin` must be an **explicitly allowed origin**; do not use `*` with credentialed CORS responses and expect the browser to allow scripts to read the response.
- `Access-Control-Allow-Credentials: true` is required for credentialed CORS responses; it **does not solve** CSRF or cookie restrictions on its own.
- If reflecting `Origin` dynamically, the server **must validate it against a trusted allowlist** rather than echoing arbitrary origins.
- For methods/headers requiring preflight, configure `OPTIONS` and allowed headers per protocol, and do not rely on login cookies during preflight as a security mechanism.

### Issuing cookies from cross-origin responses

If the frontend calls an API using `fetch` and the API responds with `Set-Cookie`, the browser stores the cookie only when credentials, CORS, and cookie policies permit. For example:

~~~javascript
await fetch("https://api.example.test/session", {
  method: "POST",
  credentials: "include",
  headers: {
    "Content-Type": "application/json",
    "X-CSRF-Token": csrfToken
  },
  body: JSON.stringify({ action: "establish" })
});
~~~

The application cannot read `Set-Cookie` via `response.headers.get("Set-Cookie")` in the browser: that header is filtered from JavaScript for security reasons. Being unable to read the header from JavaScript **does not prove** the cookie was not stored; inspect browser cookie storage or network diagnostics.

A cookie issued by `api.example.test` **without `Domain`** can be host-only and **sent only to the API host**, even though the frontend is on `app.example.test`. Do not force `Domain=example.test` unless business requirements genuinely demand sharing.

### Cross-site and third-party cookie blocking

If frontend `https://shop.example.test` calls an API at `https://api.other.test`, this is **cross-site**. Even if the cookie has `SameSite=None; Secure` and JS uses `credentials: "include"`, the browser may still **block third-party cookies** under privacy policies or user settings.

Do not automatically blame this on a missing `HttpOnly` flag on the backend. Inspect browser diagnostics and consider a **same-site BFF**, proper login navigation, or an architecture that does not depend on third-party cookies.

## 8. Recommended pattern to consider: BFF and session cookies

In web applications with a trusted backend, a **Backend for Frontend** typically avoids exposing OAuth access/refresh tokens directly to JavaScript.

### Division of responsibilities

| Component | Which credential does it hold or send? | Critical controls |
|---|---|---|
| **Browser** | Opaque session ID in an `HttpOnly; Secure; SameSite` cookie. | XSS/CSRF defense, cookie policy, avoid session exposure. |
| **BFF** | Session store, access token, and refresh token if present. | Session fixation protection, token lifecycle, refresh rotation/revocation, token store access control. |
| **Authorization Server** | Grants and tokens issued per client/user/resource/scope. | Issuance policy, client auth, PKCE/consent, audience, TTL. |
| **Resource Server** | Receives access token presented by BFF via `Authorization` or an agreed mechanism. | Verify issuer/audience/scope/status and object-level authorization. |

~~~mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant F as BFF
    participant AS as Authorization Server
    participant API as Orders API
    B->>F: GET /login
    F->>AS: Authorization request (redirect via browser)
    AS-->>F: Authorization code (via browser callback)
    F->>AS: Token request (PKCE, client auth if applicable)
    AS-->>F: Access token, possibly refresh token
    F->>F: Securely store tokens; issue session ID
    F-->>B: Set-Cookie: __Host-session=...; Secure; HttpOnly
    B->>F: GET /orders + session Cookie
    F->>F: Validate session, CSRF/Origin as needed
    F->>API: Authorization: Bearer <ACCESS_TOKEN>
    API->>API: Check iss/aud/scope/ownership/tenant
    API-->>F: Authorized data
    F-->>B: Response
~~~

This is an architectural overview; **browser-mediated redirects** are simplified in the diagram rather than implying direct backend-to-user-agent connections at every step. The BFF must manage `state`, PKCE, authorization response validation, refresh tokens, and sessions according to the actual protocol.

### What risks does a BFF reduce?

Because the BFF keeps OAuth tokens on the backend, it reduces the ability of frontend JavaScript to **read and exfiltrate access/refresh tokens**. The browser holds only a host-only session cookie. When the OAuth token expires, the BFF handles refresh according to policy; the browser never has to send a refresh token to the token endpoint itself.

**Limitations:** XSS on the page can still send requests to the BFF while the session is valid; CSRF remains a risk if the browser automatically attaches cookies; and session IDs can still be stolen from devices or logs. A BFF **does not replace** authorization checks at the API.

## 9. If an API accepts access tokens directly via cookies

Some systems intentionally place a JWT or opaque access token inside a cookie and have the API read it from `Cookie`. This model must be explicitly documented as an **application convention**, not an assumption that every OAuth Resource Server understands tokens inside cookies by default.

Illustrative example:

~~~http
GET /orders HTTP/1.1
Host: api.example.test
Cookie: __Host-access=<ACCESS_TOKEN_PLACEHOLDER>
~~~

The API must:

1. **Extract the exact cookie** by its designated name, handling missing, duplicate, or malformed cookies.
2. Validate the token normally: JWT signature/`iss`/`aud`/`exp`/`nbf`/token type, or opaque token introspection.
3. Verify `scope`, revocation status, and permissions per order, tenant, and user.
4. Defend against CSRF on endpoints that rely on **cookies as ambient credentials**.
5. Restrict host/path/TTL and prevent logging cookie values; never let a cookie carrying a token meant for one API leak to another host.

**Do not confuse** an `HttpOnly` cookie with automatic proof of issuer or audience. A token with `aud=billing-api` must still be rejected by the Orders API even if the cookie arrived at the right host.

### Why are cookies not always suited for long JWTs?

Cookies are sent on **many requests to matching hosts/paths**, even when an endpoint does not need the token. A JWT with many claims can grow large and increase:

- Header size and per-request bandwidth overhead.
- Risk of exceeding browser, reverse proxy, or server header size limits, triggering errors such as HTTP `431 Request Header Fields Too Large`.
- Exposure surface if logging/monitoring accidentally captures `Cookie`.

Cookie limits vary across browsers and infrastructure; do not assume "a cookie is always allowed up to N bytes" without testing. A **short opaque session ID** backed by server-side state may be a better fit for long-lived web sessions.

### Refresh tokens in cookies?

If a system decides to store a refresh token in a cookie, it must be restricted with extreme care:

- Sent only to the endpoint designed for **refresh**, never broadcast to business APIs.
- Use `HttpOnly; Secure`, `SameSite`, and narrow host/path scope per threat model.
- Validate **CSRF/Origin** on the refresh flow when the browser attaches the cookie automatically.
- The AS/BFF must enforce rotation, reuse detection, or sender-constraining per client type and policy.
- Never expose refresh tokens to JavaScript, URLs, or logs.

**A refresh token is not an access token**: it must never be accepted at a Resource Server merely because both credentials happen to arrive in cookies.

## 10. Sessions, refresh, logout, and revocation over cookie transport

### On successful login

The server must create or rotate the session ID to prevent **session fixation**. The session ID is sent via `Set-Cookie` in a trusted response; the backend binds that ID to session state and the verified principal.

### On privilege elevation or re-authentication

If a user transitions from an anonymous/guest session to a logged-in user, or steps up to a higher-privilege session, the framework should **rotate the session ID** per policy. Never upgrade the privileges of an old session ID that an attacker might already know.

### When the BFF's access token expires

The BFF can use its securely stored refresh token to obtain a new access token within the grant scope. Refresh token rotation and revocation state must be managed independently of the browser cookie's lifetime. An unexpired browser cookie **does not prove the refresh grant is still valid**.

### On logout

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant F as BFF
    participant AS as Authorization Server
    B->>F: POST /logout + session Cookie + CSRF
    F->>F: Invalidate session on server
    F->>AS: Revoke token/grant if required by policy
    F-->>B: Set-Cookie empty session, Max-Age=0
    B->>F: Retry with copy of old session ID
    F-->>B: Reject because ID is invalidated
~~~

Clearing the cookie in the browser **is not enough** if the server still accepts the old session ID. The backend must invalidate the session and handle associated access/refresh tokens according to policy.

~~~http
HTTP/1.1 204 No Content
Set-Cookie: __Host-session=; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=0
Cache-Control: no-store
~~~

To delete a cookie, match the name/`Path`/`Domain` used when it was created. For `__Host-session` with no `Domain`, deletion also omits `Domain`.

**JWT revocation note:** if a JWT access token has been issued externally and the Resource Server only checks its signature and `exp`, logging out at the BFF or deleting browser cookies **does not guarantee an exposed JWT copy is immediately invalidated**. Short TTLs, introspection/denylists/revocation, or stateful checks are required according to risk.

## 11. HTTP configuration and illustrative Java/Spring examples

### ResponseCookie issuing a session cookie

Spring example sending an **opaque session ID**, without exposing sensitive JWTs to JavaScript:

~~~java
import java.time.Duration;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseCookie;

final class CookieTransport {
    static void issueSession(
            HttpServletResponse response,
            String serverGeneratedOpaqueSessionId) {
        // ID must be generated by the session service using a CSPRNG.
        ResponseCookie cookie = ResponseCookie
                .from("__Host-session", serverGeneratedOpaqueSessionId)
                .secure(true)
                .httpOnly(true)
                .sameSite("Lax")
                .path("/")
                .maxAge(Duration.ofMinutes(15))
                .build();
        response.addHeader(HttpHeaders.SET_COOKIE, cookie.toString());
        response.setHeader(HttpHeaders.CACHE_CONTROL, "no-store");
    }
}
~~~

No `Domain` is set, conforming to the `__Host-` prefix. This snippet only **issues the cookie**: it does not implement authentication, session storage, rotation, CSRF, login flow, or authorization. Never derive session IDs from timestamps, user IDs, or `java.util.Random`.

### Spring Boot session cookie

If using Servlet container sessions, reference configuration (verify exact property names for your project's Spring Boot version):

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

Backend session timeouts and invalidation are managed **separately**. After deploying behind a CDN/proxy, inspect actual `Set-Cookie` responses to ensure `Domain` was not injected, `Secure` was not stripped, and `SameSite` was not altered.

### Protecting web endpoints that use session cookies

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Bean
SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/health").permitAll()
            .anyRequest().authenticated())
        .csrf(Customizer.withDefaults());

    // Session authentication and login mechanism must be configured separately.
    // Keep CSRF protection enabled for endpoints using cookie authentication.
    return http.build();
}
~~~

Do not disable CSRF application-wide simply because `SameSite=Lax` or `HttpOnly` is set. If an SPA frontend needs to send a CSRF token, design an appropriate token delivery mechanism (HTML/meta tag, CSRF endpoint, or repository) and matching header; the authentication cookie **should still remain `HttpOnly`**.

### Controllers/APIs must only read credentials from trusted sources

Code **illustrating an anti-pattern**:

~~~java
// DO NOT DO THIS: reading a client-supplied "userId" from a cookie
// and treating it as an authenticated principal.
String userId = request.getCookies()[0].getValue();
return orderRepository.findAllByOwnerId(userId);
~~~

Instead:

1. Middleware verifies the **session ID** against the session store or validates the access token per profile.
2. The framework builds a verified **principal/security context**.
3. Controllers/services accept only the authenticated principal and enforce **scope, audience, tenant, owner, and action** for the request.

Cookies can be modified on the client; **every incoming cookie value must be treated as untrusted until verified**.

## 12. Proxies, CDNs, HTTPS, and infrastructure transport risks

### Is enabling `Secure` in the browser enough?

No. `Secure` controls **browser** behavior. If a reverse proxy terminates HTTPS and connects over unencrypted HTTP to the backend across an exposed network, credentials can still be intercepted on that infrastructure leg. Protect the proxy-to-backend link, restrict proxy/service mesh access, and avoid credential logging.

### Forwarded headers can be spoofed

A backend may rely on `X-Forwarded-Proto`/`Forwarded` to determine whether the original request used HTTPS. Trust metadata only from **controlled proxies**, and strip/overwrite forwarded headers supplied by external internet clients. Otherwise, the app might issue cookies without `Secure`, generate insecure redirects, or process callbacks under the wrong scheme.

### Caching responses containing credentials

Authentication responses, token responses, and private content require appropriate caching policies such as `Cache-Control: no-store` when sensitive data is present. CDNs and shared caches must never accidentally store and serve `Set-Cookie` or User A's data to User B; audit `Vary`, cookie forwarding, and infrastructure route caching rules.

### Never log `Cookie` or `Set-Cookie`

Verify:

- Do access logs at the CDN/proxy/API record `Cookie` or `Set-Cookie`?
- Do traces/APM store full `Authorization` headers or login callback query strings?
- Do exception handlers dump all request headers?
- Do support tools ingest raw session/access/refresh tokens?

Redact credentials at every layer. Tokens/cookies leaked via logs **can be replayed** while valid; `HttpOnly` and `Secure` offer no protection once the server has written the value to a log.

## 13. Troubleshooting missing cookies

When the frontend reports "logged in, yet the API returns 401," distinguish **cookie was not transported** from **cookie was sent, yet session/token is invalid**:

~~~mermaid
flowchart TD
    A["API request returns 401"] --> B{"Does request have the expected Cookie header?"}
    B -- No --> C{"Was the cookie stored by the browser?"}
    C -- No --> D["Check Set-Cookie, Secure, prefix, third-party policy"]
    C -- Yes --> E["Check Domain/Path/SameSite, scheme, credentials"]
    E --> F["Check CORS if cross-origin and browser diagnostics"]
    B -- Yes --> G{"Did backend validate session/token successfully?"}
    G -- No --> H["Session expired/revoked; invalid JWT iss/aud/exp; session store failure"]
    G -- Yes --> I{"Does action have sufficient scope/ownership/tenant?"}
    I -- No --> J["403 or 404 per policy"]
    I -- Yes --> K["Check routing, middleware, and response logic"]
~~~

| Symptom | Possible Cause | Check |
|---|---|---|
| Cookie is never stored | `Set-Cookie` invalid `Secure`/`SameSite`/prefix, invalid Domain, blocked by browser policy. | Network panel and cookie rejection reasons. |
| Cookie stored but not sent to API | Host-only cookie belongs to app while API uses another host; Path mismatch; SameSite blocked; missing `credentials: "include"`. | Cookie attributes, request URL, fetch credentials. |
| Cookie sent, yet JS cannot read response | Missing or misconfigured credentialed CORS (`ACAO`/`ACC`); preflight failure. | CORS response headers and browser console; do not confuse with missing cookie. |
| Cookie sent, yet 401 returned | Session deleted/expired, invalid token, wrong issuer/audience, key rotation, revocation status. | Redacted server-side authentication audit logs. |
| Cookie sent, auth succeeds, yet 403 returned | Missing scope/role/permission or wrong tenant/owner. | Authorization policy; do not endlessly auto-refresh tokens. |
| OAuth callback loses correlation session | `SameSite=Strict` or cross-site POST callback omits cookie. | Redirect mode, state/PKCE, SameSite, and browser policy. |
| Only happens behind proxy/CDN | `Set-Cookie` altered/dropped; wrong forwarded scheme; cross-user caching. | Pre/post-proxy headers, trust boundaries, cache config. |
| Request returns 431 or 400 | Oversized cookie/headers, duplicate cookies, overly large JWT. | `Cookie` header size and infrastructure limits. |

**Do not "fix" every 401 by setting `SameSite=None`, disabling CSRF, or moving session tokens into `localStorage`.** Diagnose the exact root cause first.

## 14. Misconceptions about cookie transport

| Misconception | Why is it wrong? | Correct Understanding |
|---|---|---|
| "A cookie is a JWT." | A cookie is a name–value transport mechanism; it can hold an opaque ID. | Distinguish transport, format, and purpose. |
| "`HttpOnly` stops JavaScript from sending requests with cookies." | The browser still attaches cookies to matching requests automatically. | `HttpOnly` mainly restricts JS from reading/modifying cookies. |
| "`Secure` encrypts the cookie on disk." | `Secure` requires an encrypted transport channel. | Protect local storage and endpoints separately. |
| "`SameSite=Lax` stops all CSRF." | Cross-site top-level GETs can carry cookies; same-site subdomains and other scenarios still need defenses. | Use CSRF tokens/Origin/Fetch Metadata and keep GET safe. |
| "Different origin means different site." | Subdomains can be cross-origin yet same-site. | Distinguish CORS from SameSite. |
| "`credentials: include` forces the browser to send cookies regardless of policy." | Domain, SameSite, Secure, and third-party policies still govern transmission. | Verify full cookie scope. |
| "CORS blocks all cross-site requests." | CORS primarily controls JS response reading, not complete CSRF prevention. | Implement dedicated CSRF defenses. |
| "To share authentication between frontend and API, you must set a wide Domain." | The API can issue and consume its own host-only cookie. | Prefer cookies scoped strictly to the host that needs them. |
| "Using an HttpOnly cookie makes a BFF completely immune to XSS." | XSS can still issue same-origin requests within the active session. | Prevent XSS and enforce business authorization. |
| "Deleting the cookie on logout revokes the session." | A copied old ID may still be accepted by the server. | Invalidate server-side sessions and revoke grants/tokens. |
| "If a JWT arrives on the right cookie path, the API can skip audience checks." | Cookie scope does not prove the token was issued for that API. | The RS must still validate issuer/audience/scope. |
| "With HttpOnly/Secure set, internal TLS is unnecessary." | Browser flags do not protect the proxy-to-backend hop. | Secure transport across every trust boundary. |

## 15. Cookie transport test matrix

Assume `https://app.example.test` stores a session ID in cookie `__Host-session` with `Path=/; Secure; HttpOnly; SameSite=Lax` and no `Domain`. The backend validates sessions server-side and enforces CSRF protection:

| Test Case | Expected Result | What It Verifies |
|---|---|---|
| Browser receives valid `Set-Cookie` from HTTPS app | Cookie is stored if browser policy permits. | Transport setup. |
| Server sends `__Host-session` with `Domain=example.test` | Compliant browsers must reject the cookie. | `__Host-` constraint. |
| JS reads `document.cookie` | Cannot read the `HttpOnly` session cookie. | Script restriction. |
| Browser calls same-origin `GET /account` | Cookie can be sent appropriately. | `HttpOnly` does not block requests. |
| Browser calls `http://app.example.test` | `Secure` cookie is not sent in normal production behavior. | Scheme protection. |
| Browser calls `https://api.example.test` | App's host-only cookie is not sent automatically. | Host scoping. |
| Cookie with `Domain=example.test` toward blog subdomain | Can be sent, demonstrating wide-scope risk. | Domain scoping. |
| `SameSite=Lax` on top-level GET from another site | Cookie may be sent; GET endpoint must not mutate state. | SameSite and safe methods. |
| Cross-site POST performing sensitive action | Rejected if valid CSRF/Origin is missing, even if cookie is sent. | CSRF defense. |
| Cross-origin frontend fetch without `credentials: "include"` | Cookies are normally omitted on cross-origin fetch. | Fetch credentials mode. |
| Credentialed CORS using `Access-Control-Allow-Origin: *` | Browser blocks JS from reading response per policy. | Correct CORS config. |
| Cross-origin response includes `Set-Cookie`; JS calls `headers.get("Set-Cookie")` | JS cannot read that header directly. | Forbidden response header. |
| Browser blocks third-party cookies despite `SameSite=None` | Cookie is not sent/stored per browser policy. | Third-party restrictions. |
| OAuth GET callback with `Strict` cookie and cross-site AS | Correlation cookie may be omitted; login must handle safely. | Callback behavior. |
| Session cookie still exists after server-side session expiration | 401/rejection. | Server-side expiry. |
| Logout followed by replaying a copy of the old session ID | Rejected because backend invalidated it. | Logout/replay. |
| Cookie sent, yet backend access token has wrong `aud` | Resource Server rejects. | Token validation. |
| Cookie sent, valid token, yet order belongs to another tenant | 403/404 per policy. | Object-level authorization. |
| CDN/proxy logs `Cookie` header | Testing/auditing must detect and eliminate this. | Prevent credential leakage. |

Tests should run in **real browsers**, combining network request inspection with backend assertions. Java unit tests merely checking a `Set-Cookie` string **are not enough** to prove the browser sends or blocks cookies properly across callbacks, cross-origin requests, `SameSite`, and third-party contexts.

## 16. Reasoning scenarios

**Scenario A — Automatic cookie attachment.** A browser is logged in via an `HttpOnly` cookie. An XSS script on the same origin calls `POST /orders/42/cancel`. The script cannot read the session ID; can the request still be sent with the cookie?

**Explanation:** Yes. The browser still automatically attaches cookies on matching requests. `HttpOnly` reduces direct extraction of the cookie string, not XSS actions within the active session. Prevent XSS and verify action, scope, and object permissions.

**Scenario B — Cross-origin yet same-site.** Frontend `app.example.test` calls API `api.example.test` via `fetch`; the API issues a host-only cookie belonging to the API itself. Must `Domain=example.test` be set so the browser sends the cookie to the API?

**Explanation:** No. A host-only cookie from the API can be sent back to the API host itself, provided credentials mode and other attributes allow it. The frontend still needs proper CORS to read the response because it is cross-origin.

**Scenario C — CORS replacing CSRF?** An API sets `Access-Control-Allow-Origin: https://app.example.test` only, accepts cookies on `POST /transfer`, and has no CSRF defense. Is this safe?

**Explanation:** Not yet. A browser can still issue certain cross-origin requests even if external scripts cannot read the response. CORS does not replace CSRF tokens/Origin checks and action policies.

**Scenario D — OAuth callback via POST.** An app uses `SameSite=Lax` for a login correlation cookie, while the AS returns the result via cross-site form POST. Is the cookie guaranteed to be sent?

**Explanation:** No. Explicit `Lax` generally omits cookies on cross-site POSTs. The design must choose an appropriate response mode, cookie/correlation mechanism, and CSRF defense without skipping `state` or PKCE checks.

**Scenario E — `SameSite=None` still sends no cookie.** The browser blocks third-party cookies; a frontend calls a cross-site API with `credentials: include`. Can adding `HttpOnly` fix this?

**Explanation:** No. `HttpOnly` does not govern third-party cookie policies. Check browser diagnostics and consider a same-site/BFF setup or an alternative architecture.

**Scenario F — BFF logout.** A BFF sends `Set-Cookie: __Host-session=; Max-Age=0` without invalidating the session in its store. An attacker holds a copy of the old ID. What is the risk?

**Explanation:** The attacker can reuse that ID until the server session expires. Server-side invalidation and handling of associated refresh/access tokens per policy are mandatory.

**Scenario G — Cookie carries an access token for the wrong API.** The cookie reaches the Orders API, yet the JWT has `aud=billing-api` with a valid signature. Can Orders accept it because the cookie arrived at the right host?

**Explanation:** No. The cookie only transports the string; the RS must still validate issuer, audience, token purpose, lifetime, scope, and object permissions.

**Scenario H — Proxy and `Secure`.** Browsers reach the proxy over HTTPS, the backend sees internal HTTP, and someone tries removing `Secure` to "make cookies work." Is this the right fix?

**Explanation:** No. Configure TLS termination and forwarded headers across a **controlled trust boundary**, keep `Secure` on auth cookies, and secure the proxy-to-backend link. Never allow clients to spoof schemes arbitrarily.

## Cookie transport implementation checklist

1. **Identify the real credential:** session ID, access token, or refresh token? Separate their purposes and permitted endpoints.
2. **Define the transport:** browser sends `Cookie` to BFF or API; downstream APIs use `Authorization` or a dedicated agreed mechanism.
3. **Restrict cookie scope:** host-only whenever possible; exact `Path`; consider `__Host-` and avoid wide `Domain` attributes.
4. **Protect on the browser:** appropriate `Secure; HttpOnly; SameSite`, HTTPS/TLS, and HSTS when ready.
5. **Design CSRF protection:** tokens, Origin/Fetch Metadata, proper HTTP methods, and dedicated policies for sensitive endpoints.
6. **Design OAuth callbacks:** Authorization Code + PKCE, `state`/`nonce` as needed; test `SameSite` against GET redirects or form POSTs.
7. **Design cross-origin handling:** fetch credentials, CORS allowlist, `ACC`/`ACAO`, third-party cookie policies; never reflect arbitrary `Origin` headers.
8. **Architectural choice:** consider BFF + opaque session cookie keeping OAuth tokens on the backend rather than exposing refresh tokens to JavaScript.
9. **Lifecycle management:** session rotation on login/privilege change, TTLs, refresh token rotation, logout, and server-side invalidation.
10. **Protect infrastructure:** caching, proxies, forwarded headers, TLS hops, and redaction of `Cookie`/`Set-Cookie`/`Authorization` in logs.
11. **Never skip token validation:** issuer, audience, token type, `exp`/`nbf`, scope, and owner/tenant/resource permissions at the RS.
12. **Negative testing:** missing cookies, wrong-host cookies, CSRF, XSS-driven actions, cross-origin, callbacks, old ID replay, oversized cookies, and proxy spoofing.

## Key Takeaways

**Cookie transport** is the process where a browser **receives a credential via `Set-Cookie` and automatically sends it back via `Cookie` according to cookie policy**. It is convenient for web sessions, yet introduces **ambient credential** behavior, requiring CSRF protection in addition to `HttpOnly`, `Secure`, and `SameSite`. **`SameSite` is scoped by site; CORS is scoped by origin**, and they do not substitute for one another. For OAuth/OIDC web applications, the **BFF pattern keeping access/refresh tokens server-side while the browser holds an opaque session cookie** helps reduce exposure of OAuth tokens to JavaScript, though session management and XSS/CSRF defenses remain essential. Whether a token travels in a cookie or an `Authorization` header, **the Resource Server must always verify the token and per-resource permissions**; a stolen value can still be replayed without proper lifecycle controls.

### References

- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Set-Cookie)
- [MDN — Request.credentials / Fetch API](https://developer.mozilla.org/en-US/docs/Web/API/Request/credentials)
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
- [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html)
