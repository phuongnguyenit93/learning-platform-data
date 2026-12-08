# Backend for frontend

Backend for frontend (BFF) is a backend layer designed specifically for a given UI or group of UIs. For web applications, the BFF sits between the browser and business services, receives requests along with a session cookie from the browser, authenticates the session server-side, retrieves the necessary tokens from secure storage, and calls internal APIs. The browser receives filtered business data without needing to hold access tokens for downstream APIs.

A BFF creates a useful trust boundary for web applications that span multiple services or integrate with an identity system. It helps centralize session management, token handling, permission checks, CSRF protection, and response data filtering. A BFF does not automatically make an application secure: malicious JavaScript can still send requests under the user's session, the backend can still suffer from SSRF or authorization flaws, and sensitive data can still leak through logs or caches if designed carelessly.

This lesson focuses on BFF in browser security architecture: origin boundaries, cookies and sessions, OAuth/OIDC, server-side tokens, CSRF, XSS, CORS, API controls, and operations.

## 1. What problem does BFF solve?

An SPA often calls multiple APIs directly from the browser. If the frontend obtains and stores access tokens itself, those tokens can be read by JavaScript running in the same origin. Storing them in localStorage or sessionStorage allows XSS code to grab the tokens and exfiltrate them. Storing tokens in memory variables reduces persistence after a page reload, yet still does not stop malicious scripts from using the tokens while the app is running.

A BFF changes where credentials live. The browser only holds a session cookie with protective attributes; access tokens and refresh tokens are stored server-side and used only by the BFF when calling resource APIs. Resource APIs do not need to open CORS to users' browsers if all requests go through a same-origin BFF.

| Model | Credentials in browser | API call path | Risks and characteristics |
|---|---|---|---|
| SPA calling APIs directly | Usually access token in memory or storage | Browser → resource API | Tokens can be stolen by same-origin scripts; requires CORS configuration and client-side token handling |
| BFF | Opaque session cookie, usually HttpOnly | Browser → BFF → resource API | Tokens kept on server; requires cookie, CSRF, and BFF session protection |
| Traditional server-rendered | Session cookie | Browser → application server | Similar session boundary to BFF; backend typically renders HTML |
| Shared API gateway | Varies by client, usually bearer token | Client → gateway → service | Gateway centralizes routing and policy; may not understand specific UI needs |

A BFF is useful when a web UI needs to access multiple APIs, keep tokens out of JavaScript, or aggregate data from several services. For a simple application that already has server-side sessions, adding a separate BFF service may increase complexity without significant benefit. A BFF also does not replace an API gateway: a gateway typically serves many client types and handles edge concerns, whereas a BFF optimizes the API contract for a single frontend.

## 2. Trust boundaries and request flow

A typical architecture comprises the browser, BFF, identity provider, and resource APIs. The browser communicates only with the BFF over the application's origin. The BFF verifies the session cookie, checks permissions, and calls internal services using server-side credentials.

```mermaid
flowchart LR
    B[Browser] -->|HTTPS + session cookie| F[BFF]
    F -->|Validate session| S[(Session store)]
    F -->|Server-side token| I[Identity provider]
    F -->|Bearer token / service identity| A[Resource API]
    A --> F
    F -->|Filtered JSON / HTML| B
```

Trust zones must be clearly delineated:

- **Browser:** untrusted environment. Users can modify requests, run arbitrary JavaScript, install extensions, or send requests outside the UI.
- **BFF:** enforcement point for session authentication, permission checks, CSRF defense, data filtering, and upstream target control.
- **Session store:** stores session state and links sessions to server-side tokens. Requires read access restrictions, encryption, and expiration.
- **Identity provider (IdP):** issues tokens or verifies identities according to the configured protocol.
- **Resource API:** must still verify tokens, audience, scopes, and business permissions per its contract. Never assume every request from the BFF is automatically valid.

Each boundary requires channel authentication, service identity verification, and least privilege. Just because a request comes from the BFF does not mean it is permitted to access every resource. If the BFF uses a service credential to call an API, the resource API still needs to know which principal the operation is acting on behalf of and whether it is authorized.

## 3. Login flow with OAuth 2.0 and OpenID Connect

A common implementation is for the BFF to act as an OAuth confidential client. The BFF initiates the Authorization Code Flow, keeps state, nonce, and the PKCE verifier server-side, receives the authorization code at the callback, and exchanges the code at the token endpoint. The browser never receives access tokens or refresh tokens.

High-level flow:

1. The browser visits /login on the BFF.
2. The BFF creates a random login transaction, storing state, nonce, PKCE verifier, and expiration in a server-side transaction store.
3. The BFF redirects the browser to the IdP's authorization endpoint with response_type=code, client_id, redirect_uri, state, nonce, and code_challenge.
4. The user authenticates at the IdP. The IdP redirects the browser back to the BFF callback with an authorization code and state.
5. The BFF validates state, expiration, and single-use status of the transaction; then exchanges the code at the token endpoint using the PKCE verifier and appropriate client authentication mechanism.
6. The BFF verifies the OIDC result, issuer, audience, signature, expiration, and required claims. Nonce must match the stored transaction.
7. The BFF generates a new session ID, stores the session along with tokens or token references server-side, and sets the session cookie for the browser.
8. The browser calls the BFF using the session cookie; the BFF uses the appropriate access token to call resource APIs.

```mermaid
sequenceDiagram
    participant Browser
    participant BFF
    participant IdP
    participant API as Resource API
    Browser->>BFF: GET /login
    BFF->>BFF: Store state, nonce, PKCE verifier
    BFF-->>Browser: Redirect to IdP
    Browser->>IdP: Authorization request
    IdP-->>Browser: Redirect to callback with code + state
    Browser->>BFF: GET /oauth/callback?code=...&state=...
    BFF->>BFF: Validate state and transaction
    BFF->>IdP: Token request + code verifier
    IdP-->>BFF: ID token + access/refresh token
    BFF->>BFF: Verify token, create new session
    BFF-->>Browser: Set-Cookie: session
    Browser->>BFF: Same-origin request + cookie
    BFF->>API: API request + access token
    API-->>BFF: Resource response
    BFF-->>Browser: Filtered data
```

State prevents a callback from being bound to a different login transaction; PKCE binds the authorization code to the client that created the verifier; nonce links the ID token to the OIDC authentication request. These are separate checks that do not replace one another. Transactions must be short-lived, single-use, and deleted upon completion or failure.

The BFF must verify the ID token signature using trusted keys from the configured issuer, checking iss, aud, exp, iat, and nonce; if azp is present, validate per protocol requirements. Do not accept arbitrary issuer or JWKS URLs from requests. Trust only registered issuer configurations. If the BFF uses opaque access tokens, use introspection or a verification mechanism per the IdP's contract.

Authorization codes, tokens, and callback errors can appear in URLs or proxy logs. After the callback completes, redirect the browser to a clean URL without code or state. Configure access logs to strip sensitive query parameters; avoid loading third-party resources on the callback page before the URL is cleaned.

## 4. BFF session and cookie management

The browser needs a random, opaque session identifier that carries no privilege semantics. The BFF maps that cookie to a server-side session record. The session record can store principal reference, login timestamp, assurance level, idle/absolute lifetimes, token references, and revocation status.

A session cookie for an HTTPS application typically looks like:

```http
Set-Cookie: __Host-app_session=<opaque-random-value>; Path=/; Secure; HttpOnly; SameSite=Lax
```

The attributes mean:

- **Secure:** the browser sends the cookie only over HTTPS.
- **HttpOnly:** JavaScript cannot read the cookie via document.cookie; this reduces direct cookie theft via XSS.
- **SameSite=Lax:** restricts sending cookies in many cross-site contexts; OAuth callbacks and navigation flows must be tested.
- **Path=/:** scopes the cookie to the entire application.
- **__Host- prefix:** requires the cookie to have Secure, Path=/, and no Domain, reducing the risk of subdomains overwriting a cookie of the same name.

The cookie must contain a sufficiently strong random value, never a JWT or privilege JSON that can be read and modified client-side. Session IDs must not appear in URLs. If using a cookie without the __Host- prefix, clearly understand Domain and Path scoping; a broad domain cookie can be affected by less-trusted subdomains.

Generate a new session ID after login, after completing MFA, or upon privilege elevation to prevent session fixation. On logout, revoke the session server-side before or simultaneously with sending an expired cookie. Deleting the cookie in the browser does not automatically revoke the session record or tokens on the server.

Some OAuth/OIDC flows using form POST response mode or requiring cross-site navigation may not be compatible with SameSite=Lax as the application expects. Switch to SameSite=None; Secure only when truly necessary, while adding CSRF protection and testing on supported browsers. Do not choose SameSite=None as a convenient default.

Sessions need both an idle timeout and an absolute lifetime. Idle timeout limits inactivity duration; absolute lifetime limits total lifespan even with continuous requests. For sensitive actions, require re-authentication or an appropriate assurance level rather than relying solely on the cookie still being valid.

## 5. CSRF defense for cookie-based requests

Cookies are automatically sent by the browser on matching requests. Therefore, if an attacker tricks a logged-in user into sending a state-changing request to the BFF, the browser may attach the session cookie without the user's intent. This is the basis of Cross-Site Request Forgery.

A BFF should apply multiple layers:

1. Use an appropriate SameSite cookie as the first mitigation layer.
2. Require a CSRF token for state-changing operations. The token must be bound to the session or transaction, unpredictable, and validated server-side.
3. Verify Origin against an exact origin allowlist for state-changing requests; Referer can be used as a supplemental check when appropriate.
4. Use Fetch Metadata such as Sec-Fetch-Site to reject unnecessary cross-site requests.
5. Never use GET for data-modifying operations, logout, or actions with business impact.
6. Validate Content-Type and body schema; do not treat content-type restrictions as a standalone CSRF defense.

An example request with a CSRF token:

```http
POST /bff/api/profile/email HTTP/1.1
Host: app.example.test
Cookie: __Host-app_session=<opaque-session>
Origin: https://app.example.test
Content-Type: application/json
X-CSRF-Token: <session-bound-token>

{"email":"new-address@example.test"}
```

The token can be issued via a same-origin endpoint and held in frontend memory. If JavaScript can read the CSRF token, that does not make the token a login credential; it is merely supplemental proof for the server to distinguish legitimate requests by design. The BFF must still verify the session and origin. Do not place CSRF tokens in URLs or logs.

Double-submit cookies can be used in some architectures, yet they require tokens cryptographically bound to the session or securely signed; an arbitrary CSRF cookie that an attacker could write from a subdomain is not a solid solution. For a BFF with server-side sessions, synchronizer tokens are usually easier to reason about and control.

CORS is not a general CSRF mechanism. CORS primarily determines whether JavaScript on another origin can read the response; certain cross-site requests can still be sent. Do not rely on the browser blocking response reads to protect state-changing operations.

## 6. XSS remains a risk for BFF

A BFF keeps access tokens out of JavaScript, yet it does not make XSS disappear. If an attacker executes script in the application's origin, that script can usually call BFF endpoints using the session cookie automatically sent by the browser. HttpOnly prevents scripts from reading the cookie, yet does not stop scripts from sending requests under the current session and reading responses the application has permission to read.

Therefore, a BFF must be paired with XSS defenses:

- Escape output according to HTML, attribute, URL, and JavaScript contexts; never concatenate user data into executable code.
- Sanitize HTML when the product genuinely needs to display rich text.
- Use CSP with nonces or hashes for scripts; avoid broad unsafe-inline and unsafe-eval allowances.
- Use Trusted Types in compatible applications to control dangerous DOM sinks.
- Restrict third-party scripts and review the sources and permissions of tag managers, analytics, or widgets.
- Never place tokens, session IDs, CSRF secrets, or sensitive data into the DOM, URLs, or client-side telemetry.
- Minimize privileges of BFF endpoints and require re-authentication for high-risk actions.

CSP and Trusted Types reduce the likelihood of unwanted script execution, yet they do not replace fixing the root cause of XSS. Once malicious script runs in the origin, it can perform many actions as the user. For sensitive actions, check permissions and consider requiring confirmation or server-side step-up authentication.

## 7. Permission checks at BFF and resource APIs

The BFF typically knows the user session and can forward requests to multiple services. This creates a confused deputy risk: the client asks the BFF to use service privileges to read or modify data that the user is not authorized to access.

Every BFF endpoint must verify:

- The session is valid and the principal is authenticated.
- The user has permission to perform the specific action.
- The target resource falls within the scope the principal is permitted to access.
- Request body and path parameters conform to schema, size limits, and business rules.
- Upstream tokens have the right audience, scope, and expiration for the resource API.
- The resource API continues to check permissions on the resource if it owns the data or business decisions.

Do not rely on buttons being hidden in the UI. Do not trust userId, tenantId, role, or isAdmin sent by the browser. The BFF must derive the principal from the verified session and check data permissions server-side. In multi-tenant systems, tenant context must be bound to the principal and checked on every request; never let clients arbitrarily switch tenant IDs.

If the BFF uses a broad service-to-service credential, restrict the endpoints and parameters that clients can control. Prefer token delegation or token exchange with specific audience/scopes when the IdP architecture supports it. If using a service identity, the BFF must enforce user authorization before exercising service privileges.

## 8. Secure upstream proxying and SSRF prevention

A BFF typically calls multiple upstream APIs. Never create a generic proxy endpoint like /bff/proxy?url=... taking URLs from the browser. Attackers can steer the BFF to access internal addresses, metadata services, localhost, or disallowed external hosts. This is a form of Server-Side Request Forgery (SSRF).

A secure design requires:

- Mapping BFF routes to fixed upstreams in server-side configuration.
- Allowlisting hostname, scheme, and port; use HTTPS only for production upstreams.
- Disallowing clients from passing arbitrary absolute URLs, host headers, or redirect destinations.
- Inspecting upstream redirects; do not automatically follow redirects to hosts outside the allowlist.
- Blocking loopback, link-local, private, and metadata network addresses unless clearly needed; validating DNS resolution and defending against DNS rebinding per platform.
- Setting timeouts, response size limits, redirect counts, and concurrency limits.
- Not forwarding all browser headers. Forward only selected headers; generate Authorization, Host, trace context, and identity context server-side.
- Not forwarding BFF session cookies to upstreams unless a dedicated design has been reviewed.
- Filtering response headers to avoid leaking tokens, internal cookies, or infrastructure details.

Example route mapping:

```text
GET  /bff/api/orders       -> https://orders.internal/v1/orders
GET  /bff/api/orders/{id}  -> https://orders.internal/v1/orders/{id}
POST /bff/api/payments     -> https://payments.internal/v1/payments
GET  /bff/api/profile      -> https://identity.internal/v1/profile
```

These routes are static mappings defined by the backend. Clients only provide IDs and required business data; the BFF validates format and permissions before calling upstream. Do not allow clients to alter hostnames or path prefixes to turn the BFF into an open proxy.

## 9. Server-side token storage and usage

Access tokens and refresh tokens must be stored in a session store or token vault with access control. Never write tokens to logs, traces, exceptions, metric labels, or URLs. Restrict token read access by service identity; encrypt in transit and at rest per platform capabilities. When using encryption at rest, manage keys via KMS or a secret manager with rotation and access auditing.

The BFF needs to know which issuer, audience, scope, expiration, and service each token belongs to. Do not use a single overly broad access token for all upstreams merely because the BFF accesses multiple APIs. When calling multiple resource servers, obtain appropriate tokens per audience or use token exchange per IdP policy.

Refresh token rotation must be handled server-side. When a refresh succeeds, atomically replace the old token with the new token in the session/token store. If two concurrent requests refresh simultaneously, one request can cause the other to be treated as reuse. Use a per-session lock or single-flight mechanism to coalesce concurrent refreshes. If actual reuse is detected, handle according to token family revocation policy and emit a security event; do not log suspected tokens.

When an access token expires, the BFF can refresh and safely retry the request once. Do not retry infinitely and do not automatically replay non-idempotent operations such as payments or order creation without an idempotency key. If refresh fails due to token revocation, mark the session as requiring re-authentication, delete server-side tokens, and return an appropriate authentication error.

## 10. CORS, origins, and security headers

When the browser calls only a same-origin BFF, internal resource APIs typically do not need to allow browser origins via CORS. The BFF calls resource APIs from the server; CORS does not apply to server-to-server requests the way it applies to browsers. This reduces browser cross-origin configuration, yet does not exempt the BFF from access controls or resource APIs from authentication.

If the frontend and BFF genuinely reside on different origins, configure CORS precisely. For credentialed requests, allow only specific origins, enable credentials intentionally, and return Vary: Origin when responses depend on origin. Never combine Access-Control-Allow-Origin: * with Access-Control-Allow-Credentials: true. Keep CSRF tokens and Origin checks because CORS does not replace CSRF defense.

HTML responses from the BFF should include application-appropriate security headers: CSP, X-Content-Type-Options: nosniff, Referrer-Policy, Permissions-Policy, HSTS over HTTPS, and anti-framing policy via frame-ancestors. Set headers at the final response-generating layer and verify error pages, redirects, callbacks, and routes served by reverse proxies.

With CSP, connect-src must allow the BFF endpoints the frontend needs to call. Internal resource APIs do not need to be in connect-src if the browser does not call them directly. This narrows the frontend's connection surface. Scripts, fonts, images, and iframes still need to be allowlisted per actual resources.

## 11. Response filtering, caching, and returned data

The BFF should return only the data the UI needs. Do not forward raw upstream responses if they contain tokens, internal IDs, debug fields, stack traces, or another tenant's data. Use allowlisted response DTOs, standardize errors, and strip internal headers.

Responses containing account info, session details, or sensitive data typically require:

```http
Cache-Control: no-store
Pragma: no-cache
```

Do not cache sensitive responses in a CDN or shared proxy if the cache key does not fully bind identity and permissions. Even the browser's private cache needs clear policies for account pages and sensitive data. When caching non-sensitive data, verify tenant, authorization context, Vary, and TTL to avoid serving one user's data to another.

Do not let a service worker cache BFF responses carrying cookies or personal data without a clear strategy. Cache API can retain data after logout or account switching on the same browser profile. On logout, clear relevant application caches and ensure the server no longer accepts the old session. However, clearing client caches is only UI cleanup and does not replace server-side session revocation.

Normalize errors to avoid disclosing whether an account exists, which upstream is running, internal hostnames, or token validation details. Log technical details to protected logs with a correlation ID; return appropriate messages to the browser.

## 12. Logout, revocation, and session state changes

Logout must terminate the session server-side. The flow typically includes verifying CSRF for the logout action, marking the session revoked, deleting or revoking associated tokens per IdP capabilities, clearing the browser cookie, and emitting an audit event. If the application supports IdP logout or front-channel/back-channel logout, verify issuer, audience, and logout message validity per the protocol.

A logout endpoint should not use GET because browsers or embedded content can trigger unintended navigations. Use POST with CSRF protection. When a user changes their password, removes MFA, changes recovery email, or an administrator revokes access, determine which sessions/tokens must be invalidated and emit monitoring events.

If an access token has already been issued for a resource API and does not support immediate revocation, revoking the BFF session does not necessarily invalidate copied tokens immediately. Shorten token lifetimes, restrict audience/scope, and use introspection or denylists based on risk needs. Do not claim logout revokes all tokens if the architecture cannot guarantee it.

## 13. Scalability and reliability

BFFs typically run multiple instances. Session state and tokens should not live solely in one instance's memory if subsequent requests might hit another instance. Use a shared session store or intentional routing with TTLs and revocation mechanisms. Sticky sessions can reduce instance switching yet do not replace a durable state storage strategy.

Areas to handle:

- **Session consistency:** token updates, session rotation, and logout must be consistent across instances.
- **Concurrent refresh:** prevent two requests from rotating a refresh token simultaneously; use per-session locking or single-flight.
- **Timeouts:** set an overall deadline for the BFF and upstream chain; a timeout on one service must not hold requests indefinitely.
- **Circuit breaker:** throttle requests to failing upstreams, yet never turn an upstream error into login success.
- **Retry:** retry only transient errors and safely repeatable operations; use idempotency keys for write operations.
- **Backpressure:** limit concurrent requests and payload sizes so the BFF does not exhaust resources.
- **Graceful degradation:** return clear errors when a secondary feature is unavailable; never return cached data belonging to another user.
- **Key rotation:** update secrets and encryption keys cleanly without breaking readability of valid in-flight sessions/tokens.

The BFF is a traffic aggregation point and can become a bottleneck. Monitor BFF latency separately from session store, IdP, and individual upstream latencies. Parallelize aggregations only when requests are independent; bound concurrency and cancel child requests when the client disconnects.

## 14. BFF observability and auditing

BFF logs should help answer who performed what action, on which route, with what outcome, and which upstream was called. Log only pseudonymized principal/session references, route templates, outcomes, reason codes, latency, and correlation IDs. Never log cookies, bearer tokens, authorization codes, CSRF tokens, or sensitive bodies.

Operational and security events may include:

| Event | Meaning |
|---|---|
| bff.session.created | New BFF session created after authentication |
| bff.session.revoked | Session revoked |
| bff.csrf.rejected | Request rejected by CSRF check |
| bff.authorization.denied | Principal lacks permission to perform action |
| bff.upstream.request_failed | Request to resource API failed |
| bff.token.refresh_succeeded | Token refreshed successfully |
| bff.token.refresh_failed | Refresh did not complete |
| bff.token.reuse_detected | Signs of refresh token reuse detected |
| bff.proxy.destination_rejected | Upstream destination not in allowlist |
| bff.response.filtered | Data fields stripped per response contract |

Track metrics such as 401/403/429/5xx rates, CSRF reject rate, refresh failures, revoked sessions, upstream latency, rejected destinations, and session store latency. Break down by route template and service; do not use user IDs, session IDs, or full IPs as high-cardinality metric labels.

## 15. BFF security testing

BFF testing must cover the browser, session store, IdP, and resource APIs. Key scenarios:

| Scenario | Expected result |
|---|---|
| Unauthenticated user calls private endpoint | BFF returns 401 or redirects to login per contract |
| Expired or revoked session | BFF rejects request and does not call upstream with old tokens |
| JavaScript attempts to read session cookie | Cannot read due to HttpOnly |
| Old session ID used after login or privilege elevation | Rejected after session rotation |
| State-changing request missing CSRF token | Rejected |
| Cross-site request with invalid Origin | Rejected per policy |
| Browser sends forged login success event | Does not alter backend session state or audit |
| User modifies userId or tenantId | BFF verifies principal and permissions; no out-of-scope data access |
| Client passes internal URL in proxy parameter | Request rejected; no connection made to that host |
| Upstream redirects to hostname outside allowlist | BFF does not automatically follow redirect |
| Upstream returns tokens or internal headers outside contract | BFF strips them before returning to browser |
| Two concurrent requests refresh token | Handled synchronously; does not cause false reuse outside policy |
| Logout followed by replaying old cookie | Session rejected on server |
| Cache used after switching accounts | Does not return data from previous session |
| BFF or session store timeout | Error logged; authentication or authorization is never bypassed |

Inspect cookie configuration in DevTools Application and Network panels. Use the Network panel to observe Set-Cookie, callback redirects, BFF requests, and response cache headers; never copy real cookies or tokens into tickets or reports. Use automated tests to verify CSRF, authorization, session rotation, and route allowlists. Integration tests must confirm resource APIs reject tokens with wrong audience or scope, even when requests come through the BFF.

Test error scenarios and race conditions: slow IdP, token endpoint returning errors, unavailable session store, upstream timeouts, retried requests, and logout concurrent with refresh. Check logs to ensure no credentials, sensitive query strings, or login bodies appear.

## 16. When should you use a BFF?

A BFF fits when the frontend needs to access multiple backends, tokens should be kept server-side, APIs need tailoring for the UI, or the application needs a centralized point for sessions and security policies. A BFF is especially useful when the browser should not know credentials for resource APIs.

A BFF may be unnecessary if the application already has server-side sessions and a monolithic backend providing full functionality, or if a public SPA needs to access public APIs using a properly designed OAuth public-client flow. Adding a BFF increases infrastructure, latency, session operations, and security responsibilities. Choose based on threat model, number of upstreams, token requirements, and operational capacity.

When there are multiple distinct frontends, separate BFFs can be used per frontend or experience group. Avoid turning one BFF into a generic API layer with access to every service and tenant. Route contracts, permissions, and responses should stay tied to the specific needs of the frontend.

## 17. Implementation checklist

- [ ] Browser holds only an opaque session cookie; access/refresh tokens are managed server-side.
- [ ] BFF uses Authorization Code Flow with state, nonce, and PKCE; callback enforces single-use transactions.
- [ ] ID token is verified for issuer, audience, signature, expiration, and nonce per OIDC.
- [ ] Cookie has Secure, HttpOnly, and appropriate SameSite; evaluate __Host-, Path=/, and omitting Domain.
- [ ] Session ID is rotated after login, MFA, or privilege elevation; idle timeout and absolute lifetime are configured.
- [ ] State-changing requests have CSRF protection; Origin and Fetch Metadata are checked appropriately.
- [ ] CSP, output encoding, and Trusted Types are applied to mitigate XSS; sensitive operations have server-side checks.
- [ ] Each BFF route verifies principal, tenant, scope, and business permissions.
- [ ] Upstreams are mapped via allowlist; no open proxy or arbitrary redirects.
- [ ] Tokens have minimal audience/scope, are protected in session/token store, and never appear in logs.
- [ ] Response DTOs filter data; caches and service workers do not leak data across sessions.
- [ ] Logout revokes the session server-side and handles tokens within the IdP's actual capabilities.
- [ ] Log pipeline includes correlation IDs, auditing, retention, and error/latency monitoring.
- [ ] Tested for CSRF, XSS impact, authorization, SSRF, refresh races, logout, caching, and upstream errors.

A BFF establishes a clear control point between the browser and business services. When cookies represent only opaque sessions, tokens remain server-side, every request is permission-checked, and upstream targets are restricted, applications significantly reduce browser credential exposure. Protective effectiveness is only achieved when the BFF operates alongside CSRF defense, XSS prevention, session management, data controls, and testing across trust boundaries.
