# Trust Boundaries Between the Browser, BFF, and API

In web applications using OAuth 2.0/OpenID Connect (OIDC), the browser, Backend for Frontend (BFF), and resource server/API sit across distinct trust boundaries. The browser renders the UI and sends requests driven by user actions, the BFF manages sessions and may hold OAuth tokens server-side, and the API protects data and enforces permissions on resources. Each component must validate inputs coming from the preceding component according to a clear contract.

**Never treat the browser as a trusted environment simply because the application was loaded from the official domain.** Users control their devices and can modify requests, execute JavaScript in DevTools, install extensions, use proxies, or call APIs directly. Cookies, headers, hidden fields, URL parameters, and JavaScript state can all be observed or altered. A BFF can shield OAuth tokens from JavaScript by keeping tokens server-side, yet the BFF must still inspect every browser request; the API must still verify its own tokens and authorization.

Within the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module, this lesson clarifies the trust boundaries across browser, BFF, and API in SPA/BFF architectures. The module covers OAuth 2.0 for authorization and OIDC for authentication, including tokens, sessions, scopes, consent, and defenses for web, mobile, and services. The principles below are general security principles and do not depend on Java, Spring, or Spring Security.

## 1. Three Trust Zones in a Browser Application

A BFF architecture typically spans three primary zones:

1. **Browser:** the user-side environment running HTML/CSS/JavaScript and storing session cookies. The browser can initiate valid requests, but cannot be trusted to assert roles, tenants, or access rights.
2. **BFF:** the backend dedicated to the frontend UI. The BFF receives session cookies, verifies sessions, checks CSRF, enforces feature-level authorization, and holds access tokens/refresh tokens server-side.
3. **API/resource server:** the service owning business data or actions. The API verifies access tokens meant specifically for it, checking scopes and resource-specific policies before returning data or mutating state.

```mermaid
flowchart LR
    subgraph BrowserZone[Browser - untrusted zone]
        UI[SPA / HTML / JavaScript]
        SC[Opaque session cookie]
    end
    subgraph AppZone[BFF - protected application zone]
        BFF[Session validation\nCSRF / authorization\nToken store]
        TOK[(Access / refresh tokens\nserver-side only)]
    end
    subgraph DataZone[API - resource zone]
        API[Token validation\nAudience / scope\nObject authorization]
        DB[(Business data)]
    end
    UI -->|HTTPS + cookie| BFF
    BFF --> TOK
    BFF -->|HTTPS + audience-matched access token| API
    API --> DB
    API -->|Permitted response| BFF
    BFF -->|Session-scoped response| UI
```

The diagram depicts logical boundaries. In real deployments, the BFF and API might reside in the same cloud/VPC or traverse multiple network segments. Sharing a private network does not make them automatically trust each other; every hop still requires peer authentication, transport protection, and permission checks.

## 2. The Browser Is a Public Environment

The browser is a user-controlled execution environment. Even though HTML/JavaScript is published by the organization, once downloaded, the code runs on hardware outside full organizational control.

Data the user or malicious code can tamper with in the browser includes:

- Query parameters, paths, fragments, and form fields.
- JSON bodies, HTTP methods, and request headers.
- Hidden inputs, DOM attributes, and UI state.
- Values in `localStorage`, `sessionStorage`, IndexedDB, and runtime memory.
- SPA-computed fields such as `userId`, `tenantId`, `role`, `isAdmin`, or `canEdit`.
- Information influenced by extensions, service workers, or third-party scripts.

Therefore, the UI merely aids user convenience. Hiding a “Delete” button, disabling an “Admin” button, or omitting a menu item is not an authorization control. Attackers can invoke endpoints directly without using the UI.

### Do Not Trust Data Merely Because It Came from the App's Origin

The same-origin policy restricts how one origin's JavaScript reads another origin's data. It does not prove a same-origin request is legitimate or triggered by an authorized user. XSS, extensions, malware, or the user themselves can craft same-origin requests carrying valid session cookies.

APIs and BFFs must verify sessions/tokens, permissions, and inputs server-side. Never rely on `Origin`, `Referer`, `User-Agent`, or IP alone as proof of identity.

## 3. The BFF Is a Session Control Boundary, Not Unlimited Authority

A BFF is typically a confidential OAuth client capable of holding access tokens/refresh tokens server-side. The browser receives only an opaque session cookie. When requests arrive, the BFF resolves the session, retrieves the matching token, and calls downstream APIs.

The BFF must verify:

- Is the session cookie valid, unexpired, and unrevoked?
- Is the session bound to the expected user, issuer, tenant, and client context?
- Does the request pass CSRF/origin checks when using cookies?
- Is the user permitted to invoke this function?
- Do the resource, tenant, and object ID fall within the user's scope?
- Is the BFF permitted to call the target API with the required scopes/resources?
- Does the request conform to schemas, size limits, and business rules?

The BFF must never use broad credentials of its own to execute arbitrary actions requested by the browser. If the BFF holds `documents.admin`, that describes workload capability—not proof that the current user holds document administrator rights.

## 4. The API Is the Final Resource Protection Boundary

APIs must not assume the BFF already checked everything. APIs can be reached from multiple callers: other BFFs, mobile apps, service-to-service clients, API gateways, background jobs, or compromised clients. Therefore, APIs must verify credentials themselves and enforce authorization against policies of the data they own.

For JWT access tokens, APIs typically check:

- Signature using keys from a trusted issuer and an allowlisted algorithm.
- `iss` matching the configured authorization server.
- `aud` containing the current API's identifier.
- `exp`, `nbf`, and time claims per profile.
- Appropriate token type/profile, rejecting ID tokens sent as access tokens.
- Sufficient scopes/permissions for the endpoint and action.
- Client/actor identity and sender constraints if used.
- Subject, tenant, object ownership, and resource state per policy.

If the access token is opaque, the API can use introspection or an AS-published verification mechanism. APIs must never accept tokens solely because a request arrived from an internal IP or carried a header claiming the BFF already authenticated it.

### Token Validation Does Not Equal Object-Level Authorization

A token carrying `documents.read` may permit calling the document-reading API group, yet not every document. The API must verify whether Alice has permission to read `doc-77`, whether the document belongs to the right tenant, and whether locks/restricted sharing apply.

Authorization usually requires at least two layers:

- **API-level:** the token carries the right audience and scopes for the endpoint.
- **Object-level:** the subject/actor holds permission on the specific object, tenant, and action.

## 5. The Browser Should Hold Only a Session Cookie in the BFF Pattern

A BFF session cookie should contain a random, unpredictable session identifier without privilege claims that the browser could interpret on its own. The BFF looks up session data in a server-side store.

Example:

```http
Set-Cookie: __Host-app_session=OPAQUE_RANDOM_SESSION_ID; Path=/; Secure; HttpOnly; SameSite=Lax
```

Key attributes:

| Attribute | Role |
|---|---|
| `Secure` | Transmit cookie only over HTTPS |
| `HttpOnly` | Prevent JavaScript from reading the cookie directly |
| `SameSite` | Limit certain cross-site requests from carrying cookies automatically |
| `Path=/` | Application-wide path scope matching the `__Host-` prefix |
| No `Domain` | Keep the cookie host-only; `__Host-` forbids setting Domain |
| `Max-Age`/`Expires` | Bound browser-side cookie lifetime |

Cookies must not hold access tokens or refresh tokens merely because `HttpOnly` is set. `HttpOnly` stops JavaScript from reading the cookie, yet the browser still sends it automatically; without CSRF protection, attackers can abuse the browser to perform actions.

### Session Lifecycle

- Generate a fresh session ID after successful authentication; do not keep browser-chosen pre-login session IDs.
- Rotate the session ID after login, step-up, or significant privilege changes per policy.
- Enforce idle timeouts and absolute timeouts.
- Revoke the server-side session on logout, account disablement, or detected compromise.
- Clear browser cookies with matching name/path/domain attributes on logout.
- Never treat deleting the browser cookie as proof that the server-side session has been revoked.

## 6. Automatically Sent Cookies Require CSRF Protection

In the BFF model, browsers automatically attach session cookies to matching requests. A malicious site can trigger browser requests to the BFF while the user is logged in. This is the foundation of Cross-Site Request Forgery (CSRF).

Defense layers to combine:

- Session-bound synchronizer CSRF tokens sent in a validated custom header or field.
- Exact allowlist `Origin` validation for state-changing requests.
- Auxiliary `Referer` checks where appropriate.
- `SameSite=Lax` or `Strict` as needed; `SameSite=None` requires careful review and `Secure`.
- Never use GET for data-modifying actions.
- Validate content types and custom headers per endpoint contract.
- Disallow credentialed CORS requests from arbitrary origins.

`SameSite` does not completely replace CSRF tokens. Valid cross-site flows, browser differences, and subdomain setups can alter assumptions. State-changing endpoints require CSRF checks fitted to the architecture.

## 7. XSS Can Still Drive a BFF Session

`HttpOnly` prevents scripts from reading the session cookie directly, yet same-origin XSS can still send requests to the BFF using the cookie automatically attached by the browser. If responses are readable by that script, attackers can extract returned data or execute actions with the session's permissions.

Therefore, a BFF reduces raw OAuth token theft from the browser without eliminating XSS. Measures required:

- Context-aware output encoding and avoiding dangerous DOM sinks.
- Restricting `innerHTML` with untrusted data.
- Enforcing strict Content Security Policy, preferring nonces/hashes.
- Considering Trusted Types where supported by browsers.
- Minimizing third-party scripts, tag managers, and unnecessary dependencies.
- Updating dependencies and controlling script sources.
- Restricting scopes, audiences, and token lifetimes to limit impact.
- Requiring step-up/re-authentication for especially sensitive actions.

Never claim an application is safe from XSS solely because cookies are `HttpOnly`.

## 8. CORS Is Neither a Trust Boundary Nor Authorization

Cross-Origin Resource Sharing (CORS) is a browser mechanism deciding which origin's JavaScript may read cross-origin responses. CORS does not prevent non-browser clients from calling APIs, does not authenticate users, and does not check resource permissions.

When a direct SPA calls APIs, the API can configure:

- Exact origin allowlist without arbitrary `Origin` reflection.
- Minimal HTTP methods and request headers allowlist.
- Credentials enabled only when cookies are truly needed.
- Never combining `Access-Control-Allow-Credentials: true` with wildcard origin `*`.
- Proper handling of `OPTIONS` preflights.
- Never replacing access token validation or authorization with CORS.

With a same-origin BFF, browser-to-BFF calls usually need no CORS. However, BFF-to-API is server-to-server; CORS does not act as authentication for that hop. The BFF and API still need TLS, service authentication, and audience-matched tokens.

## 9. Never Trust Browser-Sent Identity Headers

Browsers can set or forge headers such as:

```http
X-User-Id: alice-123
X-Role: administrator
X-Tenant-Id: tenant-42
X-Authenticated: true
```

These headers are merely untrusted request data. If the BFF or API trusts them without verifying origin, users can spoof subjects, roles, or tenants.

Rules at trust boundaries:

1. Strip sensitive identity/authorization headers sent by the browser to the BFF.
2. Construct subject and tenant context strictly from verified server-side sessions or valid access tokens.
3. When the BFF calls APIs, pass access tokens with the exact API audience; the API validates tokens independently.
4. If internal BFF-generated headers are used, the API must trust them only from authenticated peers with integrity protection; signed tokens/claims per contract remain preferable.
5. Never trust a lone internal IP or `X-Forwarded-*` headers unless sanitized by trusted proxies.

If passing actor context is necessary, use token exchange/delegation or an internal assertion with clearly defined issuer, audience, expiration, signature, and replay resistance. Never invent custom privilege headers for downstream services to trust blindly.

## 10. The BFF Must Not Become an Open Proxy

A BFF endpoint like `/proxy?url=https://...` can turn the BFF into a **confused deputy** or SSRF proxy. The browser could force the backend to call unintended hosts or APIs using backend credentials.

The BFF should expose specific business endpoints, such as `/api/orders` or `/api/profile`, rather than letting the browser choose arbitrary target URLs. Requirements:

- Allowlist downstream hosts/resources and routes.
- Allowlist HTTP methods; never forward arbitrary methods.
- Validate path parameters, queries, bodies, and schemas.
- Never forward browser-supplied `Authorization`, `Cookie`, or internal headers.
- Never automatically follow downstream redirects to untrusted hosts.
- Block access to loopback, link-local, cloud metadata endpoints, and management networks unless legitimately required.
- Enforce timeouts, request/response size caps, concurrency limits, and rate limits.
- Select access tokens with the exact API audience/scope; never send API A's token to API B.
- Verify subject permissions on the object before calling downstream services.

When calling another API on the user's behalf, use token exchange/delegation per policy or a scoped service identity. Never rewrite `aud` inside a JWT or forward bearer tokens not intended for the downstream service.

## 11. Token Flow Between the BFF and API

In the BFF pattern, the browser never needs OAuth access tokens. The BFF retains tokens server-side, calls APIs over TLS, and passes access tokens in the Authorization header.

```mermaid
sequenceDiagram
    participant Br as Browser
    participant B as BFF
    participant AS as Authorization Server
    participant API as Resource Server
    Br->>B: Request + session cookie
    B->>B: Validate session, CSRF, user policy
    B->>AS: Refresh/exchange if appropriate token needed
    AS-->>B: Access token for API audience
    B->>API: HTTPS request + Bearer access token
    API->>API: Verify signature/issuer/audience/expiry/scope
    API->>API: Check subject, tenant and object policy
    API-->>B: Permitted response
    B-->>Br: Function-filtered response
```

The BFF must choose tokens based on the target API. Tokens whose `aud` is the BFF or another API must never be sent to the current API. The API must reject audience mismatches even when signed by the same authorization server.

### Access Tokens and ID Tokens Have Distinct Roles

- ID tokens are for the OIDC client to verify authentication events and subjects.
- Access tokens are for resource servers to authorize API access.
- Session cookies are for the browser to identify sessions at the BFF.

Never use ID tokens as bearer tokens for APIs. Never use session cookies as access tokens. Never send refresh tokens down to the browser in a BFF architecture.

## 12. Subject, Actor, and Workload Privileges

When a BFF calls an API on behalf of a user, distinguish:

- **Subject:** the user on whose behalf the action is taken, e.g., Alice.
- **Actor:** the BFF or service actually sending the request to the API.
- **Client:** the OAuth client that requested the token.
- **Audience/resource:** the API authorized to receive the token.

The BFF's service credential proves who the BFF is; it does not prove Alice has rights to a specific document. If downstream needs both subject and actor, use delegated tokens/token exchange or an agreed token profile. APIs must verify issuer, audience, actor/subject claims, and policies before trusting them.

Effective permissions must be bounded by the subject's rights, the actor's delegation rights, granted scopes, audience, and resource policy. Never let a BFF's broad administrative privileges elevate a browser user's permissions.

## 13. APIs Must Enforce Per-Resource Permissions

Suppose the BFF receives a request:

```http
GET /api/documents/doc-77 HTTP/1.1
Cookie: __Host-app_session=OPAQUE_SESSION_ID
```

The BFF looks up the session and sees the subject is Alice. Still, the BFF must check whether Alice may read `doc-77`, then call the API with a token scoped for the documents API.

The documents API should not check only `documents.read`. It must also verify:

- Is the subject/actor authorized to access this document ID?
- Which tenant owns the document, and does the subject belong to that tenant?
- Is the document in a readable state?
- Do sharing rules, data classifications, or time policies apply?
- Is the request attempting to access an object ID outside the user's scope?

This defends against IDOR/BOLA (Insecure Direct Object Reference/Broken Object Level Authorization). Never rely on the browser showing only valid IDs or the BFF hiding links to objects.

## 14. Reverse Proxies and API Gateways

In production deployments, browsers often traverse CDNs/WAFs/load balancers/reverse proxies before reaching the BFF; the BFF may traverse an API gateway before reaching resource servers. These proxies introduce extra trust boundaries.

Rules:

- Trust `X-Forwarded-For`, `X-Forwarded-Host`, `Forwarded`, or scheme headers only from configured, authenticated proxies.
- Edge proxies must strip client-sent forwarding headers and re-inject trustworthy values.
- The BFF must derive external origins from trusted configuration/proxies, never using arbitrary Host headers to build redirect URIs or absolute URLs.
- Protect proxy-to-BFF and BFF-to-API links with TLS; consider mTLS for service-to-service traffic.
- Gateways must not mutate JWTs or rewrite `aud`; use token exchange if downstream tokens are needed.
- If a gateway injects identity headers, downstream services must verify the gateway is an authorized peer and headers cannot be spoofed by clients.
- Never expose internal endpoints or health/debug routes to the public Internet unintentionally.

Network segmentation shrinks exposure surface but never replaces authentication and authorization at each service.

## 15. Browser Caches, Responses, and Sensitive Data

Even when tokens stay out of the browser, returned API data can be captured in browser caches, service worker caches, memory state, IndexedDB, browser history, or debugging tools. Classify data and set appropriate cache policies.

- For responses containing session-sensitive data, consider `Cache-Control: no-store` or business-appropriate cache controls.
- Never cache personal responses across shared users or tenants.
- Service workers should cache only public routes/data or data covered by explicit offline policies.
- On logout, purge sensitive client state/caches per design rather than merely switching views to a login screen.
- Never put access tokens, refresh tokens, session IDs, or sensitive claims into URLs.
- Avoid recording personal responses in analytics, client error reports, or browser logs.
- The BFF should filter responses to return only fields needed by the UI.

`no-store` does not erase data explicitly saved by the app in IndexedDB or state; clients need explicit cleanup logic. If offline mode is supported, specify what data is stored, device encryption/keying, and how access is revoked if a device is lost.

## 16. Logout and Revocation Across Boundaries

Logout must handle sessions and tokens cleanly across each zone:

| Component | Action on Logout |
|---|---|
| Browser | Clear UI state, local sensitive data, and session cookie |
| BFF | Revoke server-side session, delete tokens from session store, and revoke refresh tokens per policy |
| Authorization Server/OP | Optionally end OP session or process token revocation per supported endpoints/profiles |
| Resource Server | May detect revoked access tokens via introspection, denylists, or state checks; self-contained JWTs may remain valid until `exp` |

Deleting the browser cookie without revoking the BFF session leaves stolen sessions active. Revoking a refresh token does not always immediately invalidate issued JWT access tokens. Align access token lifetimes, introspection/caches, and logout flows with risk levels.

## 17. Trust Boundaries in Direct SPA Architectures

When an SPA calls APIs directly, the browser holds access tokens in runtime and sends `Authorization: Bearer` to APIs. Without a BFF holding tokens, tokens exist inside JavaScript and can be stolen or used via XSS.

Key requirements:

- SPA is a public client; use Authorization Code + PKCE without a client secret.
- Keep access tokens in memory where suitable; limit long-lived persistence in storage.
- Avoid storing long-lived refresh tokens in `localStorage` when safer architectural choices exist.
- APIs verify tokens, audience, scopes, and object-level authorization.
- Exact CORS allowlists control only browser response reading, never replacing API authorization.
- Defend against XSS via output encoding, CSP, dependency hygiene, and minimizing third-party scripts.
- Tokens must target the exact API; never use ID tokens or tokens meant for other APIs.

Direct SPAs reduce backend infrastructure yet make the browser a bearer-token handler. Choose the pattern based on threat model, data classification, and browser hardening capability.

## 18. Common Design Pitfalls

| Mistake | Consequence | Prevention |
|---|---|---|
| Trusting JS-sent `role` or `tenantId` | Users tamper with requests to spoof permissions | Derive context from verified sessions/tokens and enforce server-side policy |
| Only hiding UI buttons | Endpoints can still be invoked directly | Enforce authorization at BFF and API |
| Assuming `HttpOnly` cookies prevent CSRF | Browsers still attach cookies to requests automatically | Enforce CSRF tokens, Origin validation, and SameSite |
| Assuming `HttpOnly` prevents XSS | XSS can still drive sessions and read responses | CSP, output encoding, dependency controls |
| Treating CORS as authentication | Non-browser clients still invoke APIs | Validate tokens and enforce authorization at the API |
| API trusting BFF blindly | BFF bugs or alternate paths leak data | API verifies tokens and object policies itself |
| Forwarding tokens with wrong audience | API accepts tokens not intended for it | Use token exchange or resource-specific tokens |
| Forwarding browser `X-User`/`X-Role` | Subject/role spoofing | Strip headers at trust boundaries; use verified context |
| BFF proxying arbitrary URLs | SSRF, confused deputy, and token leakage | Downstream allowlists and fixed business endpoints |
| Trusting internal IPs alone | Co-located workloads or attackers on network can spoof | TLS/mTLS, token validation, and service authorization |
| Using broad service token instead of user rights | Users gain excessive privileges | Delegation/token exchange and downscoping |
| Skipping object-level permission checks | BOLA/IDOR | Check ownership, tenant, ACLs, and object state |
| Deleting cookie while keeping server session | Stolen sessions remain usable | Revoke server-side sessions on logout |
| Sharing cached personal data | Cross-user/tenant data leaks | Key caches by principal or disable caching for sensitive data |

## 19. Checklist for Browser, BFF, and API

### Browser

- In BFF architecture, does the browser hold only an opaque session cookie and no unnecessary OAuth tokens?
- Are client secrets, private keys, and server-side credentials completely absent from bundles?
- Are all UI data, hidden fields, queries, and headers treated as untrusted input?
- Is XSS mitigated via encoding, CSP, dependency hygiene, and script controls?
- Is CSRF addressed whenever the browser relies on automatically sent cookies?
- Is sensitive data kept out of unauthorized storage/caches?

### BFF

- Are sessions verified server-side with idle/absolute timeouts and rotation?
- Do cookies carry `Secure`, `HttpOnly`, `SameSite`, and proper host/path scoping?
- Are browser-supplied identity headers stripped or overwritten?
- Does the BFF validate CSRF, Origin, and authorization before calling downstream services?
- Are OAuth tokens kept server-side without leaking to JavaScript?
- Are routes/downstream hosts/methods allowlisted with no arbitrary URL proxy?
- Are tokens chosen with the exact audience/scope for the target API?
- Are sessions and tokens revoked per policy on logout or compromise?

### API / Resource Server

- Does the API validate issuer, signature/status, audience, token type, and expiration?
- Does the API reject ID tokens or access tokens issued for other resources?
- Are scopes sufficient for the endpoint and action?
- Are object-level authorization, tenant, and ownership verified?
- Are subject/actor interpreted per trusted token profile?
- Does the API refuse to trust lone identity headers or network locations?
- Are subject, actor, client, resource, and outcome audited without logging raw tokens?

### System and Proxies

- Is TLS enforced on browser-to-BFF and BFF-to-API paths?
- Are forwarded headers trusted only from configured proxies and properly normalized?
- Do API gateways avoid modifying tokens/audiences and use token exchange when needed?
- Are CORS allowlists exact without wildcards paired with credentials?
- Are caches/session stores isolated per user/tenant and access-controlled?
- Are tests covering XSS, CSRF, header spoofing, audience mismatch, BOLA, SSRF, and logout/revocation?

## 20. Reference Standards

- **OAuth 2.0 – RFC 6749:** authorization framework, clients, access tokens, and scopes.
- **Proof Key for Code Exchange (PKCE) – RFC 7636:** binding authorization codes to the initiating client.
- **OAuth 2.0 Security Best Current Practice – RFC 9700:** protecting clients, redirects, tokens, and refresh tokens.
- **Bearer Token Usage – RFC 6750:** sending bearer tokens and handling resource access errors.
- **Resource Indicators for OAuth 2.0 – RFC 8707:** binding access tokens to specific resource servers.
- **OAuth 2.0 Token Exchange – RFC 8693:** delegation, subject tokens, actor tokens, and downstream tokens.
- **OWASP Cross-Site Scripting Prevention Cheat Sheet:** XSS prevention.
- **OWASP Cross-Site Request Forgery Prevention Cheat Sheet:** CSRF defenses.
- **OWASP API Security Top 10:** authorization risks at object, function, and resource levels.

Trust boundaries across the browser, BFF, and API must be enforced through independent checks at every hop. The browser is an untrusted environment; the BFF verifies sessions, CSRF, and user permissions before calling downstream services; the API verifies access tokens meant specifically for it and enforces scopes and resource permissions. Cookies, CORS, internal networks, or prior authentication at the BFF never substitute for authorization at the resource server.
