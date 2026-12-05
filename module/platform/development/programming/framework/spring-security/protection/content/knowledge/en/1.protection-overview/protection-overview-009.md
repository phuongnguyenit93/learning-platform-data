# Learning Path From a Single HTTP Request to a Complete User Journey

> **Chapter:** Protection Map  
> **Module Scope:** `SPRING_SECURITY_HTTP_PROTECTION` — applying HTTP and browser defense layers in Spring Security: CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session protection. The path progresses from a standalone request to real-world interaction sequences, with examples for **Servlet (Spring MVC)** and **Reactive (WebFlux)**, web-attack scenario testing, and diagnosing deployment conflicts.

## 1. Why Learn by User Journey Instead of Isolated Filters?

A test where `GET /api/orders/42` returns `200` proves only a tiny slice. Real users typically start from an unauthenticated browser, get redirected to a login page, receive a session cookie, fetch data, submit a form with a CSRF token, open another tab, wait for the session to expire, and eventually log out.

Along that sequence, a request can pass **in isolation** yet fail inside the full journey:

- Login succeeds, yet the frontend fails to retrieve a fresh CSRF token after session rotation.
- GET works via `curl`, yet the SPA is blocked by CORS from reading the response.
- POST without a token returns `403`; a developer disables CSRF as a "quick fix," stripping away the protection layer.
- The browser hits HTTPS via a gateway, while the backend sees HTTP—omitting HSTS or creating redirect loops.
- The HTML page carries the right CSP, yet error paths served from a CDN drop the header.
- After logout, the UI returns to login, yet the old session cookie still works on another node.

Therefore, the unit of study should evolve in order:

**One HTTP request → one set of security conditions → a stateful request sequence → a user journey → a system behind a real proxy and browser.**

### Target Outcomes

After this lesson, learners will be able to:

1. Trace a request from the browser through proxy, firewall, security chain, controller/handler, and service.
2. Explain how authentication, authorization, CSRF, CORS, security headers, HTTPS/HSTS, and sessions affect **the exact same request**.
3. Build a login → view resource → modify resource → logout flow; pinpoint when cookies and CSRF tokens are created, sent, rotated, or invalidated.
4. Distinguish a same-origin API from an SPA calling a cross-origin API; understand the difference between **origin** and **site**.
5. Configure corresponding protections for Servlet and WebFlux without copying incompatible APIs.
6. Write tests for each stage plus an end-to-end scenario verifying **the entire journey**, not just HTTP status codes.
7. Use symptom tables to diagnose broken journeys without randomly disabling security layers.

## 2. Roadmap Map: Milestones to Pass

| Stage | Unit of Observation | Core Concepts | Evidence to Clear Stage |
| --- | --- | --- | --- |
| 0. Baseline | One resource and auth model | Actor, asset, endpoint, trust boundary | Expectations written for valid and unauthorized requests |
| 1. Read a URL | One `GET` | HTTP parser/firewall, chain, authentication, authorization | Anonymous rejected, authorized user can read |
| 2. Mutate data | One `POST` | Safe/unsafe methods, CSRF, action permissions | Missing token blocked and database unchanged |
| 3. Receive response | One HTML/JSON response | Headers, CSP, cache, frame policy | Browser enforces CSP/frame policy, valid content still runs |
| 4. Two origins | One preflighted request | CORS, cookies, credential mode, CSRF | Valid origin reads, external origin cannot read |
| 5. Stateful session | Multiple chained requests | Login, session rotation, token lifecycle, logout | Active session works; old post-logout session fails |
| 6. With infrastructure | Browser → edge → app | TLS, HSTS, forwarded headers, URL rewrites | HTTPS/redirects/HSTS work; anomalous paths don't bypass |
| 7. Real user | One complete journey | All layers coordinated, multi-tab state and errors | E2E test covers both success and rejection branches |

You do not need to build every layer in Stage 1. Each stage introduces **one new class of security question** while preserving invariants already verified in earlier stages.

## 3. One Unified Example for the Whole Path

We will use the **Order Review** application:

- Website: `https://shop.example.com`.
- Illustrative API: `https://api.example.com`.
- Users log in with a **session cookie**.
- Employees read orders belonging to their own tenant.
- Reviewers can approve `PENDING` orders when assigned.
- The HTML page displays user-entered notes.
- A reverse proxy terminates HTTPS in front of Spring Boot.

Sample test data:

| Subject / Entity | Tenant | Permissions | State |
| --- | --- | --- | --- |
| Alice | A | `ORDER_READ`, `ORDER_APPROVE` | Reviewer assigned to order 42 |
| Bob | B | `ORDER_READ` | Not allowed to view order 42 |
| Carol | A | `ORDER_READ` | Can view shared orders, cannot approve |
| Order 42 | A | Assigned to Alice | `PENDING` |
| Order 43 | A | Assigned to Alice | `CANCELLED`, cannot be approved |

Example route definitions:

| Route | Method | Purpose | Policy |
| --- | --- | --- | --- |
| `/` | GET | HTML page | Public level per design, CSP, and caching |
| `/login` | GET/POST | Sign in | Authentication; POST needs CSRF if using form/session |
| `/api/orders/42` | GET | Read order | Authn + `ORDER_READ` + object-level permission |
| `/api/orders/42/approve` | POST | Approve order | Authn + `ORDER_APPROVE` + CSRF + business rules |
| `/api/orders/42/download` | GET | Download PDF | Order 42 read permission and file/cache protection |
| `/logout` | POST | Sign out | Session invalidation; CSRF if cookie-based |
| `/health` | GET | Health check | Public only if intentional |

**Important assumption:** this lesson uses cookies/sessions for the browser journey. When switching to a bearer-only API, re-evaluate CSRF policies and session lifecycles rather than blindly enabling or disabling them based on framework names.

## 4. Stage 0 — Before Sending Any Request: State Security Invariants

Without defining pass/fail conditions upfront, tests easily degrade into "the request returned the status code I hoped for." Write invariants first:

- **S-01:** Unauthenticated users cannot read private orders.
- **S-02:** A user holding `ORDER_READ` in another tenant cannot read/download order 42.
- **S-03:** An approval POST using a session cookie with a missing/invalid CSRF token never alters data.
- **S-04:** A valid CSRF token alone never grants `ORDER_APPROVE` or permission on order 42.
- **S-05:** A cancelled order cannot be approved even by an authorized caller.
- **S-06:** JavaScript from an origin outside the allowlist cannot read API responses in the browser.
- **S-07:** Untrusted note content never executes as script; the page carries an appropriate CSP.
- **S-08:** Browsers receive HTTPS/HSTS per policy and cannot be tricked by spoofed proxy headers.
- **S-09:** After logout, an invalidated session can no longer read or modify orders.
- **S-10:** Download/export/cache paths never leak another user's orders.

Every invariant needs both a **valid test** and a **rejected test**; mutating actions must verify **before/after state**.

## 5. Stage 1 — Tracing a Single `GET`

Start with the request:

```http
GET /api/orders/42 HTTP/1.1
Host: api.example.com
Accept: application/json
Cookie: JSESSIONID=<opaque-session-id>
```

Distinguish **the request sent by the browser** from **the request seen by the backend** after traversing a reverse proxy. In a real HTTP application, checks may include:

```mermaid
flowchart LR
    B["Browser / HTTP client"] --> E["Proxy / TLS"]
    E --> F["HTTP parser / firewall"]
    F --> M["Security chain matcher"]
    M --> A["Authentication"]
    A --> Z["Route authorization"]
    Z --> D["Controller / handler"]
    D --> P["Object policy"]
    P --> R["Response + headers"]
    R --> B
```

The sequence in the diagram shows **logical checks**, not the absolute filter order across every Spring Security release.

### 5.1. HTTP Firewall Resolves URL Representations

The proxy, Servlet container/Reactive runtime, and request matcher must agree on URL meaning. Paths containing `%2F`, `;`, double slashes, or unusual encodings may be rejected.

- **Servlet:** `StrictHttpFirewall`, integrated with `FilterChainProxy`.
- **WebFlux:** `StrictServerWebExchangeFirewall`, integrated with the corresponding Reactive mechanism.

This stage verifies: normal URLs are processed; suspicious URLs do not bypass authorization. The firewall does not check whether Bob has permissions on order 42.

### 5.2. Authentication Identifies the Principal, Not Ownership

If the cookie carries no valid session, the app may return `401` or redirect to login depending on the entry point. With a valid session, principal Alice/Bob is resolved.

**Never equate `authenticated()` with `authorized for this object`.** Validly logged-in Bob still cannot view tenant A's orders.

### 5.3. Route Authorization and Object Authorization Differ

The route may require `ORDER_READ`. Next, the service must verify tenant, owner, ACL, state, or other constraints on order 42.

Illustrative service concept (assuming domain classes exist):

```java
public OrderView readOrder(String id, Authentication actor) {
    Order order = repository.findById(id)
        .orElseThrow(OrderNotFoundException::new);

    if (!orderPolicy.canRead(actor, order)) {
        throw new AccessDeniedException("Not allowed to read order");
    }

    return orderMapper.toView(order);
}
```

This is a synchronous Servlet-style Java example; with a Reactive repository, use `Mono` and `flatMap` appropriately. Permissions must be checked **after loading the target object**, never relying on hard-to-guess IDs.

### 5.4. Stage 1 Completion Evidence

| Test | Subject | Request | Expectation |
| --- | --- | --- | --- |
| GET-01 | Anonymous | GET order 42 | No content returned |
| GET-02 | Alice | GET order 42 | Reads permitted fields |
| GET-03 | Bob | GET order 42 | Denied/`404` per policy; no content leaked |
| GET-04 | Alice | GET non-existent order | No internal system info exposed |
| GET-05 | Bob | GET order 42/download | Cannot bypass permissions via secondary URL |

Stage 1 passes when **GET-02 succeeds** and **GET-01/03/05 protect properly**—not merely when an endpoint returns `200` for one user.

## 6. Stage 2 — Adding a `POST` and Observing CSRF

Next request:

```http
POST /api/orders/42/approve HTTP/1.1
Host: api.example.com
Content-Type: application/json
Cookie: JSESSIONID=<opaque-session-id>
X-CSRF-TOKEN: <csrf-token>

{"decision":"APPROVE"}
```

With cookie-using browsers, an external website can try to make the browser fire a state-changing request carrying credentials under active cookie rules. Therefore:

- **CSRF:** state-changing requests require a valid token per policy.
- **Authentication:** session authenticates Alice.
- **Route authorization:** Alice holds `ORDER_APPROVE`.
- **Object/state authorization:** Alice is assigned order 42 and the order is `PENDING`.
- **Transaction/integrity:** safe handling under concurrent calls without duplicate approvals.
- **Audit:** records actor and outcome without logging secrets.

```mermaid
flowchart TD
    R["POST /orders/42/approve"] --> C{"Valid CSRF if required?"}
    C -- No --> C403["Rejected; order unchanged"]
    C -- Yes --> U{"Principal present?"}
    U -- No --> U401["401 / login redirect"]
    U -- Yes --> A{"ORDER_APPROVE?"}
    A -- No --> A403["403"]
    A -- Yes --> P{"Assigned order 42 and PENDING?"}
    P -- No --> P403["Rejected per policy"]
    P -- Yes --> S["Approve in transaction + audit"]
```

This diagram illustrates **conditions that must hold**; actual CSRF/authentication filter placement in the chain depends on stack and configuration.

### 6.1. Prerequisite: HTTP Safe Methods

GET/HEAD/OPTIONS/TRACE are considered safe under HTTP semantics and are typically skipped by default CSRF verification. Never build `GET /api/orders/42/approve` just to "avoid CSRF"—using GET to mutate state is the bug itself.

POST/PUT/PATCH/DELETE are the methods that normally require protection in cookie/session apps. `DELETE` may be idempotent yet is **not** safe.

### 6.2. Where Do CSRF Tokens Come From?

In server-rendered HTML apps, templates can embed the token in forms. In SPAs, the app must design a flow to **issue tokens** via an appropriate endpoint/response, send the token in a header or parameter, and **refresh tokens** after login/logout/session rotation as needed.

Modern Spring Security uses deferred token loading and request handlers supporting masked tokens/BREACH protection; do not assume reading a token cookie and echoing it into a header works automatically without configuring a compatible handler/repository.

- Servlet uses `CsrfFilter` and `CsrfTokenRepository`, commonly `HttpSessionCsrfTokenRepository`.
- Reactive uses `CsrfWebFilter` and `ServerCsrfTokenRepository`, commonly `WebSessionServerCsrfTokenRepository`.

A valid CSRF token **is not** proof that Alice is allowed to approve every order.

### 6.3. Stage 2 Completion Evidence

| Test | Condition | Expectation |
| --- | --- | --- |
| POST-01 | Alice authorized, missing token | Rejected by CSRF; order 42 stays `PENDING` |
| POST-02 | Alice authorized, wrong token | Rejected; no approval audit created |
| POST-03 | Carol holds only `ORDER_READ`, valid token | Rejected by authorization |
| POST-04 | Alice, valid token, order 43 `CANCELLED` | Rejected by business rules |
| POST-05 | Alice, valid token, order 42 `PENDING` | Approved successfully exactly once |
| POST-06 | Alice retries approval after order is already `APPROVED` | Per business rules, no duplicate approval |

Keep fixtures intact to isolate the layer under test. If Alice lacks permission, a token-less POST returning `403` **is not enough** to prove CSRF blocked it.

## 7. Stage 3 — The Response Is Part of Security Too

Protection duties do not end once the server returns `200`. The browser processes HTML, scripts, iframes, redirects, file downloads, and caching according to the policies it receives.

### 7.1. Common Security Headers

| Policy | Sender | Enforcer | Learner Note |
| --- | --- | --- | --- |
| `Content-Security-Policy` | Server/edge on HTML | Browser | Pick appropriate `script-src`, `frame-ancestors`, etc. |
| `X-Frame-Options` | Server/edge | Browser | Mitigates clickjacking |
| `X-Content-Type-Options: nosniff` | Server/edge | Browser | Return accurate content types |
| `Cache-Control` | Server/edge | Browser/proxy/CDN | Never shared-cache personal data |
| `Referrer-Policy` | Server/edge | Browser | Reduce URL leakage via referrer |
| `Strict-Transport-Security` | Server/edge over HTTPS | Browser | HSTS applies on subsequent visits |
| `Set-Cookie` attributes `Secure`/`HttpOnly`/`SameSite` | Cookie issuer | Browser | Verify separately after login/logout |

Several headers like cache control, `nosniff`, frame options, and HSTS may be added by Spring Security by default under specific conditions. **CSP cannot be inferred from the project automatically**; the application must design it.

### 7.2. CSP: The Policy Must Sit on the Right HTML

Example starter CSP policy:

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'
```

It may block inline scripts or legitimate CDN scripts until tuned. You need to:

- Output-encode/sanitize untrusted data to stop XSS at the source.
- Inventory required scripts, styles, images, fonts, API connections, and iframes.
- Use nonces/hashes when inline scripts are justified; avoid opening `'unsafe-inline'` broadly.
- Optionally pilot with `Content-Security-Policy-Report-Only`, remembering report-only **does not block execution**.

**Critical test point:** if SPA HTML is served from `shop.example.com` while JSON APIs come from `api.example.com`, CSP **must sit on `shop.example.com`'s HTML**. CSP on a JSON API never protects the SPA document automatically.

### 7.3. File Downloads and Caching

`GET /api/orders/42/download` must also check permissions on order 42, not just the metadata API. PDFs need proper `Content-Type`, `Content-Disposition`, and cache policies.

Private data must never sit in a shared cache where Bob could receive Alice's response. For highly sensitive responses, `Cache-Control: no-store` is often appropriate; for fingerprinted static assets, long caching makes sense.

### 7.4. Stage 3 Completion Evidence

- HTML page receives CSP and anti-framing headers per policy.
- Untrusted external scripts fail to run; legitimate app scripts still run.
- Notes containing untrusted HTML render safely as text.
- JSON API is not mistaken for the SPA HTML's CSP source.
- Bob's PDF download is blocked even if Bob knows the exact ID.
- CDN never replays Alice's private order response to Bob.

## 8. Stage 4 — Adding a Cross-Origin Frontend: CORS and Cookies

`https://shop.example.com` and `https://api.example.com` are **cross-origin** because their hosts differ. They may be **same-site** when scheme and registrable domain align. These two concepts govern different mechanisms:

- **CORS** governs a script's origin and cross-origin response-reading permission.
- **SameSite** governs whether the browser sends cookies in same-site vs. cross-site contexts.
- **CSRF** governs side-effecting requests relying on ambient credentials that could be triggered unintentionally.

### 8.1. A Cross-Origin `GET` May Need Credentials

```javascript
const response = await fetch(
  "https://api.example.com/api/orders/42",
  {
    method: "GET",
    credentials: "include"
  }
);
```

`credentials: "include"` does not override `SameSite`, `Secure`, domain/path, or browser third-party cookie policies. The server must return matching CORS headers if JavaScript is allowed to read the response.

### 8.2. A `POST` with Custom Headers Usually Triggers a Preflight

```http
OPTIONS /api/orders/42/approve HTTP/1.1
Host: api.example.com
Origin: https://shop.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token
```

Illustrative response:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://shop.example.com
Access-Control-Allow-Methods: GET,POST,PUT
Access-Control-Allow-Headers: content-type,x-csrf-token
Access-Control-Allow-Credentials: true
Vary: Origin
```

**Preflights normally omit session cookies.** If authentication blocks `OPTIONS` before CORS runs, the browser reports a CORS error. CORS must be integrated properly in the security chain or managed by a designated edge layer.

### 8.3. CORS Does Not Decide User Permissions

The browser merely allows declared origins to **read responses**; the server must still authenticate the session, validate CSRF on cookie-backed POSTs, and check permissions on order 42. A cross-origin form can send a request under browser rules even if scripts cannot read the response.

For credentialed responses, never use `Access-Control-Allow-Origin: *`. Never reflect arbitrary `Origin` headers; maintain an explicit allowlist.

### 8.4. Stage 4 Completion Evidence

| Test | How to Verify | Expectation |
| --- | --- | --- |
| CORS-01 | Real browser at `shop.example.com` | Reads API when logged in and authorized |
| CORS-02 | Real browser at untrusted origin | Denied permission to read response |
| CORS-03 | Valid `OPTIONS` preflight | Not blocked by auth for missing cookies |
| CORS-04 | Valid POST with cookie but missing CSRF | Data remains unchanged |
| CORS-05 | Cookie not attached | Browser diagnostics pinpoint SameSite/Secure/credentials |
| CORS-06 | Calling with `curl` | Never treat curl output as proof that browser CORS works |

## 9. Stage 5 — Connecting Requests Into a Real Login Session

A browser journey using session cookies spans **multiple states**. You cannot verify it all with a single `get()` call.

```mermaid
sequenceDiagram
    participant B as Browser
    participant P as Edge / TLS Proxy
    participant S as Spring Security
    participant D as Domain Service
    B->>P: GET / (unauthenticated)
    P->>S: Request
    S-->>B: HTML + CSP + headers
    B->>P: GET form/token per app mechanism
    P->>S: Token request
    S-->>B: Session-bound CSRF token
    B->>P: POST /login + credentials + CSRF
    P->>S: Authenticate login
    S-->>B: Session cookie + redirect/response
    Note over B,S: Session ID may rotate on successful authentication
    B->>P: GET /api/orders/42 + cookie
    P->>S: Authentication and route authorization
    S->>D: Check permissions on order 42
    D-->>B: Authorized data
    B->>P: POST /api/orders/42/approve + cookie + fresh/valid CSRF
    P->>S: CSRF + authentication + authorization
    S->>D: Verify reviewer and state
    D-->>B: Approve and record audit
    B->>P: POST /logout + CSRF
    P->>S: Logout / invalidate session
    S-->>B: Redirect/response and cookie clearing if configured
    B->>P: GET /api/orders/42 with old cookie
    P->>S: No valid session remains
    S-->>B: 401 / login redirect
```

This diagram is a **functional flow**, not an exhaustive listing of every auxiliary HTTP response, exact Spring Security filter order, or a guarantee that cross-origin SPA login works before cookies/CORS/tokens are wired.

### 9.1. Pre-Login State

When the browser fetches HTML and the login page:

- HTML pages may be public yet still require CSP, frame policy, and HTTPS.
- If HTML uses form login, cookie-backed login POSTs usually require a CSRF token.
- An unauthenticated session may already exist to bind tokens or other state, depending on design.

### 9.2. Login and Session Fixation Protection

Upon successful login, Spring Security Servlet normally provides session fixation protection, commonly rotating the session ID on modern Servlet containers. This reduces the risk of attackers fixing a session ID pre-login.

Never assume custom logins, SSO, gateway logins, or WebFlux share **identical Servlet session classes and settings**; verify against your actual stack and persistence mechanism.

### 9.3. Browser Carries the Session Across Requests

Example cookie:

```http
Set-Cookie: JSESSIONID=<opaque-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax
```

These values are **illustrative**, not a promise every environment emits all attributes automatically. Cookies may be managed by the Servlet container, Spring Session, `WebSession`, or a proxy.

- `Secure`: sends the cookie only over appropriate HTTPS connections.
- `HttpOnly`: blocks direct JS reads of the cookie, **not** XSS requests sent within a trusted origin.
- `SameSite`: controls cookie sending by site context; not synonymous with same-origin.
- `Domain/Path`: scopes cookie transmission.
- Session timeout: server-side expiry and cookie lifetime must align.

### 9.4. CSRF Tokens Across Login/Logout State Transitions

When authentication or session state changes, old CSRF tokens may become invalid. The SPA must know **when to fetch a fresh token**; never cache tokens indefinitely and never treat the session cookie itself as the CSRF token.

On POST logout:

- CSRF may be required because logout mutates state.
- Server must invalidate session state and clear security context per mechanism.
- Cookie clearing must match `Domain`/`Path` attributes so browsers remove the cookie properly.
- Tests must do more than check "redirected to login"—they must attempt to **reuse the old session**.

### 9.5. Real User Edge Cases That Must Not Be Skipped

- User opens a second tab before logging in.
- Session expires while filling out a form.
- User logs in again while an old tab still holds an expired CSRF token.
- Double-clicking the approve button fires two nearly simultaneous POSTs.
- Browser back/refresh after logout.
- Network drop after the server approves but before the client receives the response.
- Another session on a separate device remains active per session policy.
- Cached review page displays stale private data after logout.

**CSRF tokens do not solve idempotency.** Financial or critical mutations need transactions, state guards, and business-level duplicate-execution protection.

## 10. Stage 6 — Placing the Entire Journey Behind an HTTPS Proxy

Applications commonly sit behind intermediate infrastructure:

```mermaid
flowchart LR
    B["Browser\nHTTPS"] -->|"TLS"| E["Reverse proxy / Ingress\nTLS termination"]
    E -->|"Internal HTTP(S)"| APP["Spring Boot\nServlet or WebFlux"]
    APP --> E
    E -->|"HTTPS response"| B
```

Browsers speaking HTTPS to the edge does not prove the backend speaks HTTPS on the internal hop. Evaluate the edge → backend link based on real security requirements.

### 10.1. Which Layer Owns HSTS and Redirects?

`Strict-Transport-Security` is a header **sent by the server/edge over valid HTTPS**, while the browser remembers it and upgrades subsequent requests:

```http
Strict-Transport-Security: max-age=31536000
```

HSTS does not establish TLS/certificates itself, nor is it an HTTP → HTTPS redirect. `includeSubDomains` and `preload` carry long-term impact across hostnames, so enable them only after auditing subdomains.

If the backend sees HTTP behind TLS termination, Spring Security may omit HSTS in some configurations. Either let the edge own HSTS or configure trusted forwarding so the app detects external HTTPS.

### 10.2. Forwarded Headers Are Not Automatically Trustworthy

A proxy may emit:

```http
Forwarded: for=198.51.100.10;proto=https;host=api.example.com
X-Forwarded-Proto: https
X-Forwarded-Host: api.example.com
```

**Never trust these headers if Internet clients can inject them directly.** The proxy must strip/overwrite client-sent headers and the backend must trust metadata only from trusted hops. When setting Spring Boot `server.forward-headers-strategy: framework` or container equivalents, enforce this trust boundary.

### 10.3. URL Rewriting and HTTP Firewall

A path received by the gateway may be decoded or rewritten before Spring Security evaluates matchers. Representations like `%2F`, `;`, `//`, or backslashes risk inconsistent parsing across layers.

- Servlet uses `StrictHttpFirewall`.
- WebFlux uses `StrictServerWebExchangeFirewall`.

Never loosen the firewall to silence `400` errors without confirming the URL is valid, identifying which parser rejected it, and verifying no authorization bypass is introduced. Test both **local backend** and **public gateway routes**.

### 10.4. CDN Caching and Edge-Generated Responses

The backend might enforce permissions accurately when returning `200` to Alice, yet a misconfigured CDN caches by URL and serves that content to Bob before ever calling the backend. Meanwhile, `403/502` responses generated directly by a WAF/proxy may bypass Spring Security's response headers.

Stage 6 evidence:

- Final HTTPS response carries proper HSTS, CSP (for HTML), and cookie attributes.
- HTTP redirects never loop and target the right host/scheme.
- Anomalous URL paths do not bypass matchers.
- Two distinct users never receive each other's data via cache.
- Edge-generated error responses retain policy-mandated headers.

## 11. Stage 7 — A Complete Journey with Verification Checkpoints

Treat Alice's journey as a **state machine**, not merely a list of APIs:

```mermaid
stateDiagram-v2
    [*] --> Anonymous
    Anonymous --> Authenticated: Valid login
    Anonymous --> Anonymous: Bad login / missing CSRF
    Authenticated --> Viewing: Authorized GET order 42
    Viewing --> PendingSubmit: Open approval form with token
    PendingSubmit --> Approved: Valid POST, order PENDING
    PendingSubmit --> PendingSubmit: POST missing token / missing permission
    Authenticated --> Expired: Session timeout
    Viewing --> Expired: Session timeout
    Approved --> LoggedOut: POST logout
    Viewing --> LoggedOut: POST logout
    Expired --> Anonymous: Re-authenticate
    LoggedOut --> Anonymous: New request requires login
```

Branches to test explicitly:

| Step | Action | Condition to Proceed | Negative Test |
| --- | --- | --- | --- |
| 1 | Load HTML | Valid TLS/CSP/frame policy | Unauthorized framing, missing CSP |
| 2 | Login | Valid credentials; CSRF if form/cookie | Wrong password or missing token |
| 3 | Query list | Valid session, right tenant | Anonymous / cross-tenant |
| 4 | View order 42 | `ORDER_READ` and object permission | Bob guessing ID |
| 5 | Open approval form | Active CSRF token | Old tab holding stale token |
| 6 | Submit approve | Token, `ORDER_APPROVE`, assignment, state | Carol lacking permission, cancelled order, double submit |
| 7 | Receive response | Valid CSP/cache/headers | Browser blocks real scripts, CDN mis-caches |
| 8 | Logout | Invalidate server session | Reuse old cookie |
| 9 | Re-access | Must re-authenticate | Browser back/refresh shows stale private content |

The **final outcome** is not just "Alice approved order 42." You must simultaneously prove Bob cannot view it, Carol cannot approve it, forged CSRF requests cause no side effects, and old post-logout sessions no longer work.

## 12. Servlet Baseline Config: Starting From One Clear Chain

Spring MVC example using form login/session cookies and same-origin HTML. If the frontend moves to another origin, add CORS and token flows as shown in Section 14.

```java
@Configuration
@EnableWebSecurity
@EnableMethodSecurity
class OrderServletSecurity {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
            .csrf(Customizer.withDefaults())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp.policyDirectives(
                    "default-src 'self'; script-src 'self'; " +
                    "object-src 'none'; base-uri 'self'; " +
                    "frame-ancestors 'none'"
                ))
            )
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/", "/health").permitAll()
                .requestMatchers("/assets/**", "/error").permitAll()
                .requestMatchers(HttpMethod.POST,
                    "/api/orders/*/approve")
                    .hasAuthority("ORDER_APPROVE")
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("ORDER_READ")
                .anyRequest().denyAll()
            )
            .formLogin(login -> login.permitAll())
            .logout(logout -> logout.permitAll())
            .build();
    }
}
```

This is an educational skeleton; add imports, authentication provider/user store, controllers, HTML templates, CSRF token delivery, object policies, and remaining product routes.

**Stage-by-stage explanation:**

- Stage 1: `authorizeHttpRequests` checks functional permissions on GET; the service checks the specific order.
- Stage 2: `csrf(withDefaults())` preserves token checks on cookie POSTs; `POST /approve` requires authority.
- Stage 3: `headers(...CSP...)` adds policy for HTML **returned by this application**.
- Stage 5: `formLogin` and `logout` create session transitions; verify cookies and session lifecycle.
- Stage 6: HSTS, proxies, and firewall must be tested along the real deployment path.

`anyRequest().denyAll()` highlights uncategorized routes; in production, explicitly declare all required pages, static assets, and APIs.

### 12.1. Why Omit CORS at First?

On a shared origin, CORS is unnecessary for the browser to read API responses. Adding a permissive default CORS policy before knowing your frontend origins increases misconfiguration risk. Add a targeted policy per Section 14 once an SPA sits on another origin.

## 13. WebFlux Baseline Config: Same Invariants, Different APIs

WebFlux uses `ServerHttpSecurity` and `SecurityWebFilterChain`, paired with `CsrfWebFilter` and `WebSession`.

```java
@Configuration
@EnableWebFluxSecurity
@EnableReactiveMethodSecurity
class OrderReactiveSecurity {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
            .csrf(Customizer.withDefaults())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp.policyDirectives(
                    "default-src 'self'; script-src 'self'; " +
                    "object-src 'none'; base-uri 'self'; " +
                    "frame-ancestors 'none'"
                ))
            )
            .authorizeExchange(auth -> auth
                .pathMatchers(HttpMethod.GET, "/", "/health").permitAll()
                .pathMatchers("/assets/**", "/error", "/login").permitAll()
                .pathMatchers(HttpMethod.POST,
                    "/api/orders/*/approve")
                    .hasAuthority("ORDER_APPROVE")
                .pathMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("ORDER_READ")
                .anyExchange().denyAll()
            )
            .formLogin(Customizer.withDefaults())
            .build();
    }
}
```

Like Servlet, this is an educational skeleton for **form login/session cookies**. Verify the login endpoint against your Spring Security version's filter chain and defaults; `permitAll` does not skip CSRF on unsafe requests. When adding logout, declare and test logout routes using Reactive mechanisms.

### 13.1. Where Do the Two Stacks Differ?

| Implementation Item | Servlet | WebFlux |
| --- | --- | --- |
| Configuration | `HttpSecurity` | `ServerHttpSecurity` |
| Chain | `SecurityFilterChain` | `SecurityWebFilterChain` |
| Route authorization | `authorizeHttpRequests` | `authorizeExchange` |
| CSRF filter | `CsrfFilter` | `CsrfWebFilter` |
| CSRF repository | `CsrfTokenRepository` / `HttpSessionCsrfTokenRepository` | `ServerCsrfTokenRepository` / `WebSessionServerCsrfTokenRepository` |
| Session | `HttpSession` | `WebSession` |
| Context | `SecurityContextHolder` and request/thread integration | `ReactiveSecurityContextHolder` in Reactor context |
| Firewall | `StrictHttpFirewall` | `StrictServerWebExchangeFirewall` |
| CORS source | `org.springframework.web.cors.*` | `org.springframework.web.cors.reactive.*` |
| Testing | `MockMvc` | `WebTestClient` |

**Common pitfall:** calling `SecurityContextHolder.getContext()` inside a `Mono` pipeline and assuming the principal stays on the same thread. Reactive security context rides on the Reactor context; use handler parameters or `ReactiveSecurityContextHolder`. Never call `block()` on the event loop to extract context or data.

## 14. Upgrading to a Cross-Origin SPA: Configuring CORS for the Right Stack

When `shop.example.com` calls `api.example.com` with session cookies, combine **CORS + CSRF + cookie policies** rather than substituting one for the others.

### 14.1. Servlet CORS Source

```java
@Bean
UrlBasedCorsConfigurationSource corsConfigurationSource() {
    CorsConfiguration c = new CorsConfiguration();
    c.setAllowedOrigins(List.of("https://shop.example.com"));
    c.setAllowedMethods(List.of("GET", "POST"));
    c.setAllowedHeaders(List.of(
        "Content-Type", "X-CSRF-TOKEN", "X-XSRF-TOKEN"
    ));
    c.setAllowCredentials(true);

    UrlBasedCorsConfigurationSource source =
        new UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/api/**", c);
    return source;
}
```

Add `.cors(Customizer.withDefaults())` to `HttpSecurity` when using this integration. Servlet's `UrlBasedCorsConfigurationSource` lives in `org.springframework.web.cors`.

### 14.2. Reactive CORS Source

```java
@Bean
org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource
        reactiveCorsSource() {
    CorsConfiguration c = new CorsConfiguration();
    c.setAllowedOrigins(List.of("https://shop.example.com"));
    c.setAllowedMethods(List.of("GET", "POST"));
    c.setAllowedHeaders(List.of(
        "Content-Type", "X-CSRF-TOKEN", "X-XSRF-TOKEN"
    ));
    c.setAllowCredentials(true);

    var source = new
        org.springframework.web.cors.reactive
            .UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/api/**", c);
    return source;
}
```

Wire the source using `ServerHttpSecurity.cors(...)`; never mistakenly import the identically named Servlet class.

### 14.3. CORS Is Only Part of a Cross-Origin Journey

An SPA using cookies also needs to handle:

- Issuing CSRF tokens after login and refreshing when needed.
- Login/logout/token endpoints if called cross-origin by the SPA—not just `/api/**`; CORS mappings must cover **all real routes**.
- `fetch` with `credentials: "include"` when cookies are needed.
- Cookie `Secure`, `SameSite`, Domain/Path, and browser third-party cookie rules.
- CSP on HTML responses from `shop.example.com`, rather than expecting the JSON API to supply CSP for the SPA.
- Logout and token retry after session timeout.

The snippets above configure CORS only for `/api/**`. **They are not complete cross-origin login examples**, since `/login`, `/logout`, and token endpoints require dedicated design if the SPA calls them from another origin.

## 15. Extending the Service: Per-Order Permissions on Both Stacks

### 15.1. Servlet-Style Service

```java
@Transactional
public void approveOrder(String orderId, Authentication actor) {
    Order order = repository.findById(orderId)
        .orElseThrow(OrderNotFoundException::new);

    if (!orderPolicy.canApprove(actor, order)) {
        throw new AccessDeniedException(
            "Not assigned to approve this order");
    }
    if (order.getState() != OrderState.PENDING) {
        throw new IllegalStateException("Order is not pending");
    }

    order.approve(actor.getName());
    auditService.recordApproval(actor.getName(), orderId);
}
```

Types and services here are assumed business components. Production code also needs transaction/concurrency control, audit handling, and field-level checks where mass assignment is possible.

### 15.2. Reactive-Style Service

```java
Mono<OrderView> readOrder(
        String orderId,
        Authentication actor) {
    return repository.findById(orderId)
        .switchIfEmpty(Mono.error(new OrderNotFoundException()))
        .flatMap(order -> {
            if (!orderPolicy.canRead(actor, order)) {
                return Mono.error(new AccessDeniedException(
                    "No access to this order"));
            }
            return Mono.just(orderMapper.toView(order));
        });
}
```

If `canRead` performs reactive queries, return `Mono<Boolean>` and compose asynchronously. Never move blocking I/O permission checks onto the event loop without an explicit blocking-execution strategy.

**Same invariant:** functional permissions at the filter never grant access to specific IDs, tenants, file downloads, or exports.

## 16. Step-by-Step Practice with `MockMvc` in Servlet

### 16.1. Step A — Anonymous `GET` Is Blocked

With `MockMvc` applying Spring Security filters, unauthenticated requests to private data must be denied or redirected to login per entry point.

```java
mvc.perform(get("/api/orders/42"))
   .andExpect(status().is3xxRedirection());
```

This expectation applies to a **specific form-login setup**; HTTP Basic/bearer APIs normally return `401`, not a redirect. Match assertions to your real contract.

### 16.2. Step B — Right Role, Wrong Tenant

```java
mvc.perform(get("/api/orders/42")
        .with(user("bob").authorities(
            new SimpleGrantedAuthority("ORDER_READ"))))
   .andExpect(status().isForbidden());
```

If your system returns `404` to avoid disclosing order existence, adjust the assertion accordingly. Always verify no sensitive payload leaks.

### 16.3. Step C — Approval Permission Present, Missing CSRF Token

```java
mvc.perform(post("/api/orders/42/approve")
        .with(user("alice").authorities(
            new SimpleGrantedAuthority("ORDER_APPROVE"))))
   .andExpect(status().isForbidden());

assertThat(orderRepository.findById("42").orElseThrow()
        .getState())
    .isEqualTo(OrderState.PENDING);
```

This test only proves CSRF if Alice **meets all business permissions**; if Alice was unassigned, `403` might come from authorization. Asserting the database remains unchanged verifies no side effects occurred.

### 16.4. Step D — Valid CSRF, Missing Authority

```java
mvc.perform(post("/api/orders/42/approve")
        .with(user("carol").authorities(
            new SimpleGrantedAuthority("ORDER_READ")))
        .with(csrf()))
   .andExpect(status().isForbidden());
```

`with(csrf())` adds a valid token to the test request; it grants neither `ORDER_APPROVE` nor order permissions.

### 16.5. Step E — Happy-Path Test

With Alice, valid token, and order 42 in `PENDING`:

```java
mvc.perform(post("/api/orders/42/approve")
        .with(user("alice").authorities(
            new SimpleGrantedAuthority("ORDER_APPROVE")))
        .with(csrf()))
   .andExpect(status().is2xxSuccessful());

assertThat(orderRepository.findById("42").orElseThrow()
        .getState())
    .isEqualTo(OrderState.APPROVED);
```

Success status assertions must match your actual controller contract; if the handler redirects after POST, assert the matching 3xx status.

**Test helpers do not verify real login/sessions.** `with(user(...))` and `with(csrf())` mock principals and tokens to test policies. Add integration tests for real login/logout, session fixation, and browser cookie behavior.

## 17. Corresponding Practice with `WebTestClient` in WebFlux

For WebFlux sessions/form login, `spring-security-test` supplies `mockUser()`, `csrf()`, and `WebTestClient` integration.

### 17.1. POST Missing CSRF

```java
webTestClient.mutateWith(mockUser("alice")
        .authorities(new SimpleGrantedAuthority("ORDER_APPROVE")))
    .post()
    .uri("/api/orders/42/approve")
    .exchange()
    .expectStatus().isForbidden();
```

### 17.2. POST with CSRF, Missing Authority

```java
webTestClient.mutateWith(mockUser("carol")
        .authorities(new SimpleGrantedAuthority("ORDER_READ")))
    .mutateWith(csrf())
    .post()
    .uri("/api/orders/42/approve")
    .exchange()
    .expectStatus().isForbidden();
```

### 17.3. Reactive Tests Must Observe Side Effects

Example with a repository returning `Mono<Order>`:

```java
StepVerifier.create(orderRepository.findById("42"))
    .assertNext(order -> assertThat(order.getState())
        .isEqualTo(OrderState.PENDING))
    .verifyComplete();
```

For valid-request integration tests, assert both the response and transition to `APPROVED`. Calling `exchange()` without assertions is not proof of success.

### 17.4. Avoid Token Assumptions in Reactive

WebFlux uses `WebSessionServerCsrfTokenRepository` and the Reactor context. Using Servlet repositories/helpers in Reactive targets the wrong stack. If an API uses bearer-only JWTs, `mockJwt()` helps test authorities, yet **you must test the real decoder** for signature, issuer, audience, and expiry.

## 18. When Can an API Go Without CSRF?

An API that **genuinely accepts only** bearer tokens explicitly set by clients in `Authorization` has a different CSRF profile than cookie-based web apps. You may exempt CSRF on a **narrowly scoped** chain after proving:

1. No cookie auth, HTTP Basic, or browser auto-sent credentials are accepted on that chain.
2. Browser login/logout/refresh flows—if cookie-backed—live in a properly protected chain.
3. Cookie-only requests are never authenticated on the bearer-only API.
4. Multi-chain matchers/ordering never route browser requests into the bearer-only chain by mistake.
5. JWT validation, route/object authorization, TLS, and firewall remain active.

`csrf.disable()` is not "a REST requirement" and does not become valid automatically merely because a project uses JWTs.

### 18.1. Tests Worth Keeping

| Architecture | Test |
| --- | --- |
| Browser cookie chain | POST missing token must be rejected |
| Bearer-only chain | Cookie-only requests are not treated as authenticated |
| Bearer-only chain | Forged/invalid/expired JWTs are rejected |
| Bearer-only chain | Right-scope JWT from wrong tenant still cannot read data |
| Multi-chain app | Requests hit the intended chain and fallback denies undefined routes |

## 19. End-to-End Testing of a Journey, Not Just One Endpoint

A complete test suite spans multiple **evidence levels**:

| Level | Right Tool | What It Proves | What It Does Not Prove Alone |
| --- | --- | --- | --- |
| Service policy | Unit test | Ownership, tenant, state transitions | Cookies, CSRF filters, TLS |
| HTTP security chain | `MockMvc` / `WebTestClient` | CSRF, authn/authz, app-emitted headers | Browser CORS/CSP/HSTS enforcement, CDN |
| DB integration | HTTP tests + persistence | Side effects, audits, transactions | Edge and real browsers |
| Browser automation | Real browser | CORS, CSP, cookie policies, iframes, navigation | Internal token validation if mocked |
| E2E through gateway | Browser + prod-like proxy/CDN | TLS, forwarded headers, caching, redirects | All business branches without fixtures |
| Operational telemetry | Audits, metrics, safe traces | Post-deploy anomalies/risks | Proof of zero bugs or zero attacks |

### 19.1. An E2E Scenario Runnable on Staging

1. Open `https://shop.example.com` in a fresh browser profile; confirm HTML carries valid CSP and HTTPS.
2. Navigate to login, complete the CSRF flow, and sign in as Alice using a test account.
3. Confirm the session cookie has expected attributes and active session state.
4. GET order 42; confirm response matches Alice's data.
5. POST approve with CSRF token; confirm order moves to `APPROVED` exactly once.
6. Send a matching POST missing the token in the test environment; confirm state stays unchanged.
7. Log in as Bob in a separate profile; confirm GET/download of order 42 is denied.
8. From a disallowed origin, try reading the API in a browser; confirm CORS blocks response reads.
9. Log Alice out; retry a request with the old session cookie; confirm access fails.
10. Inspect headers, redirects, caching, and HSTS on final post-proxy responses.

For mutating requests, run strictly against test accounts/orders and reset state before/after. Never use real production transactions.

### 19.2. A Journey Can Involve Many `302`, `OPTIONS`, `401`, and `403` Responses

For example, when `POST /login` returns `302`, the browser follows `Location` to load the target page; a `fetch` with custom headers may trigger `OPTIONS` before POST; on session expiry, the server may redirect to login or return `401`.

Verify the **state progression**, rather than expecting every HTTP call to return `200`. A `403` from CSRF can be the **right** security outcome when a request lacks a token, yet an integration bug if a valid form has no way to obtain one.

## 20. How to Record Evidence Stage by Stage

A credible test report records more than "PASS."

```text
Scenario: Order approval journey
Environment: staging via HTTPS proxy (browser + Servlet/WebFlux API)
Build/Version: [record actual executed build]
User: alice (tenant A), test order: 42 (PENDING)
Precondition: Alice assigned to approve order 42
Step: POST /api/orders/42/approve without CSRF token
Expected: Reject request; order 42 remains PENDING;
          no successful approval audit event
Observed: [fill from actual execution]
Result: PASS / FAIL / BLOCKED
Coverage limit: Browser policy and CDN cache tested separately
```

This is a **recording template**, not a report of an executed test. Never mark `PASS` without actually executing it. Never include real session IDs, bearer tokens, passwords, or CSRF tokens in reports.

Best practice is assigning stable IDs linking each invariant to tests—such as `S-03 → POST-01 → Evidence-03`—so route changes clearly show which tests need updating.

## 21. Where Journeys Commonly Break in Deployment

| Symptom | Request / State Transition | Possible Causes | How to Gather Evidence |
| --- | --- | --- | --- |
| Login succeeds, first POST gets `403` | Post-login → mutation | Stale CSRF token, session/token lifecycle | Compare token presence without logging values; fix token refresh |
| SPA gets CORS error | OPTIONS / actual request | Allowlist, auth blocking preflight, edge headers | DevTools Network; inspect final response |
| Cookie not sent to API | Cross-origin GET/POST | `credentials`, SameSite, Secure, Domain/Path | Browser cookie diagnostics |
| GET works, download leaks | Metadata → file | Download route lacks object authorization | Test Bob with secondary file URL |
| Alice cannot view order | Post-login GET | Chain/matcher, authority, session | Separate authentication from data permissions |
| Carol can approve order | POST approve | Missing route/object/state authorization | Test valid token with missing authority |
| HTML breaks after adding CSP | Loading document/scripts | CSP blocks valid scripts/CDNs | Violation reports; refine sources deliberately |
| CSP added to API, SPA still suffers XSS | HTML vs. JSON | Header placed on wrong origin/response | Inspect CSP on the HTML document |
| HSTS missing in production | Browser → TLS proxy | Backend sees HTTP or edge strips header | Inspect final HTTPS response |
| Redirect loop | Proxy → app | Untrusted/wrong external scheme | Trace `Location`, trusted forwarding |
| Encoded URL returns `400` | Proxy/parser/firewall | Ambiguous URL blocked by strict firewall | Compare request at each hop; avoid blind relaxation |
| Data still visible after logout | Logout → back/GET | Uninvalidated session or cached replay | Replay cookie and test cache/browser |
| Double-click approves twice | Duplicate POST | Missing transaction/idempotency/state guard | Test concurrency and audit counts |
| Some responses lack headers | WAF/edge-generated error | Response bypassed Spring Security | Inspect 4xx/5xx at edge |
| Bearer-only API accepts cookies | Wrong chain selection | API chain accepts ambient credentials | Cookie-only test and matcher/order audit |

### Four-Question Diagnostic Workflow

1. **Which request?** Method, URL, origin, cookie/token presence, post-proxy path.
2. **Which step of the journey?** Pre-login, post-login, unsafe POST, session timeout, or logout?
3. **Which layer decided the outcome?** Parser/firewall, CSRF, authentication, route/object authorization, browser policy, or CDN cache?
4. **Which evidence separates the hypotheses?** One negative test isolating the cause, one matching positive test, and before/after data checks.

Never resort to "disable CSRF," "CORS allow all," or "disable firewall rules" simply because of an unexpected HTTP status.

## 22. Practice Plan by Study Day or Session

This roadmap can be structured into **7 study sessions**; actual duration varies with experience and tooling, rather than enforcing a fixed time per session.

### Session 1 — One `GET` and Resource Permissions

Implement `GET` order 42 restricted to `ORDER_READ` and the matching tenant. Create Alice/Bob fixtures. Output: anonymous, authorized, and cross-tenant tests. Do not configure CSRF before understanding resource permissions.

### Session 2 — One State-Changing `POST`

Add `approve`, keeping CSRF for cookies/sessions. Write tests for missing token, valid token without permission, and valid token on non-`PENDING` orders. Output: verify **database unchanged** across every rejected request.

### Session 3 — Responses and Secondary Resources

Add CSP/frame policy on HTML, and MIME/cache policies on downloads. Verify untrusted notes do not execute scripts. Output: browser test showing scripts blocked and downloads respecting authorization.

### Session 4 — Two Origins and One Preflight

Move the frontend to a separate origin. Configure CORS allowlists and credentials; write browser tests for allowed/disallowed origins. Output: explain why preflight omits cookies and CORS never replaces CSRF.

### Session 5 — Stateful Login Session Lifecycle

Execute login → GET → POST → logout; inspect cookies and CSRF tokens at each step. Output: tests covering real login, session rotation where applicable, POST logout, and old-cookie replay.

### Session 6 — Reverse Proxy and HTTPS

Place the app behind a test-environment TLS proxy. Verify trusted forwarding headers, redirects, HSTS, path rewriting, and post-edge headers. Output: HTTP traces and tests proving unusual URLs do not bypass rules.

### Session 7 — Full User Journey and Failure Branches

Run an E2E scenario covering Alice, Bob, an untrusted origin, a stale tab, session timeout, duplicate requests, and CDN caching. Output: invariant-linked evidence report and regression tests.

### Course Completion Criteria

- Authorized users complete the order-approval journey.
- Unauthorized actors are rejected at the **right layer** without leaking or altering data.
- SPA and browser enforce CORS/CSP/cookie policies properly.
- HTTPS/HSTS/redirects/proxies never weaken security invariants.
- Logout genuinely invalidates sessions rather than merely switching UI screens.
- Servlet and WebFlux configurations use the right stack-specific classes, filters, and test tools.

## 23. Extension Exercise: Change One Assumption to See How Policies Shift

### Variant A: API Switches to Bearer-Only

A mobile app calls the API with `Authorization: Bearer ...`, using no cookies and no ambient auth mechanisms for the API. Questions:

- In what scope can CSRF be exempted after verifying the threat model?
- Where does the JWT validator check signature/issuer/audience/expiry?
- Is browser CORS still needed if clients are non-browser?
- Must object authorization and the HTTP firewall remain active?
- How do logout/token revocation replace session invalidation?

### Variant B: SPA and API Share One Origin via BFF

A same-origin reverse proxy routes `/api/**` to the backend so the browser sees only one origin. Questions:

- Is CORS still required?
- Does the nature of session cookies/CSRF change?
- Which layer serves the HTML carrying CSP?
- Does proxy path rewriting affect the firewall/matchers?

### Variant C: User Opens Multiple Tabs and Session Expires Mid-Flow

Alice opens the approval form, pauses, and logs in again on another tab. Questions:

- Is the CSRF token in the old tab still valid?
- Should the form refresh the token or display a prompt?
- Could submitting after reconnect execute twice?
- Which test proves invalid tokens cause no side effects?

### Variant D: CDN Caches Private HTML

The `/review` page is cached by the CDN yet renders Alice's name and data. Questions:

- Why is correct backend auth on the first request insufficient?
- How must cache policies and cache keys change?
- At which hop should A/B user evidence be collected?

## 24. Self-Assessment Checklist Before Completing the Journey

- [ ] I can describe a request by method, origin, credentials, URL, resource, and concrete action.
- [ ] I know where a `GET` can be rejected across firewall, authentication, and authorization.
- [ ] I distinguish `authenticated()`, authorities, and owner/tenant/object permissions.
- [ ] I know why browser cookies/sessions require CSRF on state-changing requests.
- [ ] I have tests for POST missing a token **and** valid token without permission.
- [ ] I have tests proving rejected requests **leave database/audits unchanged**.
- [ ] I recognize CORS as a browser policy and never substitute it for authn/authz/CSRF.
- [ ] I distinguish same-origin from same-site and can explain `credentials: "include"`.
- [ ] I can inspect CSP on the right host's HTML document without confusing it with JSON APIs.
- [ ] I check caching, file downloads, and iframes as distinct data paths.
- [ ] I distinguish HTTPS, redirects, and HSTS and test them behind a TLS proxy.
- [ ] I know to trust forwarded headers only from trusted proxies.
- [ ] I know HTTP firewalls never replace object authorization and must not be loosened carelessly.
- [ ] I verify session ID/cookie lifecycles, logout, and session expiration.
- [ ] I use the right `HttpSecurity`/`SecurityFilterChain` for Servlet.
- [ ] I use the right `ServerHttpSecurity`/`SecurityWebFilterChain` for WebFlux.
- [ ] I test with `MockMvc` or `WebTestClient` appropriately and add browser/E2E tests when needed.
- [ ] I have at least one E2E scenario covering login, read, mutate, denials, logout, and old-session replay.
- [ ] I never record real passwords, session IDs, bearer tokens, or CSRF tokens in logs/evidence.
- [ ] I distinguish **declared configuration** from **verified runtime behavior**.

## 25. Self-Check Questions

**1. Why isn't a passing `GET` test enough to prove user security?**  
Because login/session lifecycles, unsafe requests, CSRF, object permissions, browser policies, downloads, proxies, and caching remain untested. One `GET` checks only a single slice.

**2. Why doesn't a `403` on POST prove CSRF is working?**  
Because missing authorization can also produce `403`. Use an authorized-user fixture, omit only the token, and assert the database stays unchanged.

**3. When does an `OPTIONS` preflight occur?**  
When a browser performs certain cross-origin requests that fail simple-request criteria, such as custom headers or preflighted methods. Preflights usually omit session cookies.

**4. Should CSP sit on HTML or on the JSON API?**  
CSP governs the HTML document rendered by the browser. If SPA HTML sits on a frontend host separate from the JSON API, CSP must be on the HTML from the right host.

**5. Can HSTS replace redirects or TLS?**  
No. HSTS is a browser policy remembered from valid HTTPS; TLS/certificates and redirects must still be deployed independently.

**6. Does Spring Security automatically know order 42 belongs to Alice?**  
No. Route auth checks functional permissions; object/tenant ownership is enforced by business policy.

**7. Why must logout tests replay the old session cookie?**  
To prove the session was genuinely invalidated on the server rather than merely verifying a UI redirect.

**8. Can a WebFlux API use Servlet's `StrictHttpFirewall`?**  
No. WebFlux uses `ServerWebExchangeFirewall`/`StrictServerWebExchangeFirewall`.

**9. When cookies fail to attach on a cross-origin fetch, is fixing CORS enough?**  
No. Check `credentials`, `SameSite`, `Secure`, `Domain`/`Path`, browser third-party cookie policies, and TLS.

**10. What is the single most important end-to-end test?**  
A full journey where valid users complete their goal while multiple negative branches fail **without side effects**—backed by browser/edge evidence wherever framework unit tests stop short.

## 26. Official Reference Documentation

Consult these docs to verify APIs for **your active Spring Security/Spring Boot version**. Snippets are educational examples requiring imports, user stores, frontend wiring, services, and real test fixtures.

- [Spring Security — Servlet architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html)
- [Spring Security — Reactive architecture](https://docs.spring.io/spring-security/reference/reactive/architecture.html)
- [Spring Security — Servlet authorize HTTP requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html)
- [Spring Security — Reactive authorize exchanges](https://docs.spring.io/spring-security/reference/reactive/authorization/authorize-http-requests.html)
- [Spring Security — Servlet CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html)
- [Spring Security — Reactive CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html)
- [Spring Security — Servlet CORS](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html)
- [Spring Security — Reactive CORS](https://docs.spring.io/spring-security/reference/reactive/integrations/cors.html)
- [Spring Security — Servlet HTTP headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html)
- [Spring Security — Reactive HTTP headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html)
- [Spring Security — Servlet HTTP firewall](https://docs.spring.io/spring-security/reference/servlet/exploits/firewall.html)
- [Spring Security — Reactive HTTP firewall](https://docs.spring.io/spring-security/reference/reactive/exploits/firewall.html)
- [Spring Security — Servlet session management](https://docs.spring.io/spring-security/reference/servlet/authentication/session-management.html)
- [Spring Security — MockMvc testing](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/index.html)
- [Spring Security — Reactive WebTestClient testing](https://docs.spring.io/spring-security/reference/reactive/test/web/index.html)
- [Spring Framework — Forwarded headers](https://docs.spring.io/spring-framework/reference/web/webmvc/filters.html#filters-forwarded-headers)
- [MDN — CORS](https://developer.mozilla.org/en-US/docs/Web/HTTP/CORS)
- [MDN — Content Security Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Content-Security-Policy)
- [MDN — Strict-Transport-Security](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Strict-Transport-Security)
- [OWASP — Application Security Verification Standard](https://owasp.org/www-project-application-security-verification-standard/)

**Closing message:** Spring Security Protection is not a pile of isolated settings. Only when you understand one request, connect it into a cookie/session sequence, run that sequence in a real browser, and route it through a proxy can you verify that **legitimate users achieve their goal while every unauthorized, forged, or unprotected path is stopped at the proper boundary**. That is the journey from a single HTTP request to a secure, evidence-backed user experience.
