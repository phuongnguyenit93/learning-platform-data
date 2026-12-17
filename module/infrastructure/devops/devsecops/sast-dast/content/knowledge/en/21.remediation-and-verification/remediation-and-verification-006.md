# Fixing Session Management, Cookies, and Security Configuration

## 1. From a DAST Alert to a Verified Fix

An order-management web application provides account login. OWASP ZAP flags that the login response sets the `SESSION` cookie without `HttpOnly`. Another check finds that after clicking **Logout** and pressing **Back**, the user still sees private information in the UI. Operations replies that HTTPS is enabled on the API gateway and the frontend calls `localStorage.clear()` on logout, arguing both alerts can be closed.

That assessment is incomplete. **Missing HttpOnly** must be evaluated on **the specific cookie carrying authentication secrets**, while post-logout content visibility can stem from **an uninvalidated server session, browser caching, Service Workers, or Back/Forward history**. HTTPS protects transport yet neither makes cookies `HttpOnly` nor destroys server-side session state.

A proper fix must identify **which layer stores authentication authority, which layer issues cookies, which requests carry cookies, how session policies apply, and which side effects need cleanup**. Then verify both **permitted** and **denied** behaviors on the patched build.

This lesson belongs to the **Remediation and Verification** chapter in the **DEVSECOPS_SAST_DAST** module. Aligned with module goals, learners combine **SAST (Semgrep, CodeQL)** with **DAST (OWASP ZAP)** to fix source code/configuration, reduce false positives, identify untested areas, and integrate regression tests into CI/CD.

### Learning Outcomes

Upon completing this lesson, learners can:

1. Locate where sessions are created, transitioned, renewed, ID-rotated, invalidated, and expired.
2. Distinguish **session cookies**, **preference cookies**, **access/refresh tokens**, and **browser-side state/caches**.
3. Fix `Secure`, `HttpOnly`, `SameSite`, `Path`, `Domain`, lifetimes, and `__Host-`/`__Secure-` prefixes per functionality.
4. Prevent **session fixation** and manage **idle/absolute timeouts**, logout, password resets, and privilege changes.
5. Separate CSRF, XSS, CORS, TLS/reverse proxy, HSTS, CSP, Referrer-Policy, and cache policy concerns.
6. Implement testable Spring Boot/Spring Security patterns while recognizing example limitations.
7. Verify via HTTP traffic, browser storage, test accounts, and automated tests; never close findings solely because alerts vanished.
8. Plan safe rollouts, monitor regressions, and handle users holding active sessions across deployments.

## 2. Diagnosing Before Fixing: Right Cookie, Right Layer, Right Environment

An alert title such as **Cookie Without HttpOnly Flag**, **Cookie Without Secure Flag**, **Session ID in URL**, or **Content Security Policy (CSP) Header Not Set** is only a starting point. For each instance, gather at minimum:

| Element | Example or question |
|---|---|
| Finding name, rule, and evidence | Which cookie was flagged? Which header did the rule observe? |
| Host, scheme, port, and environment | Does `https://staging.example.test` match the assigned target? |
| Method/URL and response type | `POST /login`, `302` with `Set-Cookie`, or `200` from CDN? |
| Exact `Set-Cookie` | Name, `Domain`, `Path`, `Secure`, `HttpOnly`, `SameSite`, `Max-Age`; **redact value**. |
| Cookie purpose | Auth session ID, CSRF token, UI preference, or third-party cookie? |
| Issuing layer | Spring app, BFF, gateway, IdP, edge proxy, or JavaScript? |
| Session and identity | Test accounts A/B, role, tenant, login/logout timestamps. |
| Build and config | Commit, image digest, Spring version, matching proxy config. |
| Expectations | What data must the cookie protect? What actions must fail after logout? |
| Runtime evidence | HTTP History, DevTools, service/gateway traces, test fixtures. |

**Do not fix based on guessing cookie purpose from the UI.** A `preferred-theme=dark` cookie intentionally updated by JavaScript has different requirements from `__Host-session`, which holds an authentication secret. Also, **`HttpOnly` cookies do not stop the frontend from calling authenticated APIs**; browsers still attach cookies automatically per policy.

### 2.1. Sample Tracking Record

```yaml
# Educational triage schema; not ZAP/Spring configuration.
finding:
  id: SESSION-REMEDIATION-006
  environment: staging
  build: web-demo-17
  alert: "Session cookie missing HttpOnly"
  affected_response: "POST /login -> 302"
  cookie_name: "__Host-session"
  cookie_value: "<redacted>"
  expected_policy: "Secure; HttpOnly; Path=/; SameSite=Lax"
  observed: "Secure; Path=/; SameSite=Lax"
  source_layer: "web-backend"
  classification: "VALID_FINDING"
  remediation_owner: "team-web"
  verification: "pending"
```

All values are **hypothetical**. If the real cookie issuer is an IdP or reverse proxy outside the team's control, route to the proper owner and verify scope before altering configs.

## 3. Distinguishing Server Sessions, Tokens, and Browser-Held Data

### 3.1. Traditional Session Architecture

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant W as Web backend / BFF
    participant S as Session store
    participant A as API
    B->>W: POST /login + credentials + CSRF per flow
    W->>S: Create or rotate session ID
    S-->>W: New session for principal A
    W-->>B: Set-Cookie: session ID (Secure, HttpOnly)
    B->>W: GET /api/me + cookie
    W->>S: Read session and current permissions
    W->>A: Query authorized data
    A-->>W: Scoped DTO
    W-->>B: Minimal JSON, cache policy
    B->>W: POST /logout + CSRF
    W->>S: Invalidate session
    W-->>B: Expire session cookie
```

In this model, the browser holds only a **random reference identifier**; identity and permissions are managed on the server or session store. Session IDs must be unpredictable, generated by a cryptographically secure RNG, and protected from exposure in URLs/logs.

### 3.2. Cookies Are Not Server-Side Session Data

| Component | Where is it stored? | What must happen on logout? |
|---|---|---|
| Session ID cookie | Browser, per cookie attributes. | Cookie expired/cleared with matching scope. |
| Session record | App server, Redis, database, or session repository. | Record invalidated/revoked per policy. |
| CSRF token | Session, request, separate cookie, or other architectural mechanism. | Old-session token cannot forge requests on a new session. |
| Access token | Backend/BFF or client per architecture. | Revoked if supported or kept short-lived; never assume deleting a cookie revokes a JWT. |
| Refresh token | Client/BFF/IdP per security policy. | Revoked/rotated by design, handling reuse appropriately. |
| Browser UI state | JavaScript heap, DOM, app store. | Purge private data, avoid showing stale user state. |
| Cache/IndexedDB/Service Worker | Browser or dedicated storage. | Clear/isolate data per user/tenant when required. |

**Deleting a `localStorage` key does not destroy a server session.** Conversely, deleting a server session does not automatically purge content cached offline by the browser; both layers require independent verification.

## 4. Developing a Testable Session Policy

Before changing code, teams should agree on conditions:

- **Session issuance:** only after successful authentication; anonymous sessions may exist for CSRF without holding logged-in privileges.
- **Principal binding:** the server derives user/tenant/roles from verified identity, never trusting client-supplied `userId` or `role`.
- **Rotation:** change session IDs on significant privilege transitions, especially upon login (preventing fixation).
- **Idle timeout:** acceptable duration of inactivity.
- **Absolute lifetime:** maximum lifespan from login, even with ongoing activity.
- **Logout:** invalidate old session use on the backend, clear cookies, and purge client state.
- **Password/MFA/permission reset:** decide whether remaining sessions are revoked; publish policy.
- **Concurrent sessions:** enforce per-user/device caps and define behavior when exceeded.
- **Renewal:** which actions refresh sessions? Should fetching images/assets extend a session?
- **Audit:** log login, rotation, logout, revocation, and timeout events without logging session secrets.
- **Multi-node apps:** session stores and invalidations must stay consistent across every instance.

### 4.1. Example Policy Matrix

| Event | Expectation under lab practice policy |
|---|---|
| Successful login | Create/rotate session ID; Secure + HttpOnly cookie; user A sees A's data. |
| Failed login | Never elevate anonymous session to authenticated; avoid disclosing account existence outside policy. |
| Session idle > 20 minutes | Protected requests rejected or require re-authentication; old session unusable. |
| Session alive > 8 hours since login | Absolute expiration despite activity (if policy requires). |
| Logout | Old session ID loses API access, cookie cleared; UI shows no private data. |
| Password change | Revoke sessions per security policy, notify user if needed. |
| Privilege elevation | Appropriate rotation/re-authentication; object policies remain enforced. |
| User A logs out, user B logs in on same browser | Zero leakage of A's data via UI, caches, service workers, or APIs. |

**20 minutes and 8 hours are purely lab placeholders**, not mandatory defaults for all products. Services differ in security and UX needs; teams must lock threat models, compliance rules, and renewal behavior.

## 5. Fixing Session Fixation: Identity Transitions Must Rotate Session Secrets

**Session fixation** occurs when a session identifier persists across authentication/privilege elevation, increasing the risk that an actor who knew or set the prior ID continues using it under elevated rights.

### 5.1. Flow to Fix

```mermaid
flowchart LR
    A["Anonymous / pre-login session"] --> B["Authentication succeeds"]
    B --> C["Rotate session ID, bind principal"]
    C --> D["Issue new ID cookie"]
    D --> E["Authenticated session"]
    E --> F["Logout / revoke"]
    F --> G["Old ID no longer accepted"]
```

What to verify:

1. Whether a pre-login anonymous session exists; if so, capture a **test identifier** inside a secure test harness without printing it to logs.
2. After login, the session ID was **replaced or a new session created** by design.
3. Authenticated privileges **are not bound to the old ID**.
4. Upon role switches/elevation, rotation/re-authentication policies apply.
5. The new cookie carries proper `Secure`, `HttpOnly`, `Path`, and `SameSite`.
6. Related tabs, WebSockets, or API clients handle session transitions consistently.

Modern Servlet containers and Spring Security include session fixation protection; **never assume custom login implementations invoke it properly**. Test against the actual stack and version.

### 5.2. Common Broken Fixes

- Calling `request.getSession()` after login without ensuring the ID changes.
- Generating new cookies using predictable strings or hardcoded tokens.
- Resetting browser UI without replacing the backend session record.
- Rotating while leaving old principals/tokens usable via an unchecked route.
- Relying on IP/User-Agent as the sole lock against fixation; network/device switches break UX without replacing rotation.

## 6. Idle Timeouts, Absolute Lifetimes, and Concurrent Sessions

### 6.1. Distinguishing Three Lifetimes

| Type | Meaning | Notes |
|---|---|---|
| **Cookie lifetime** | How long the browser keeps the cookie per `Max-Age`/`Expires` or session cookie rules. | Does not decide whether the server session record remains valid. |
| **Idle timeout** | Session expires after server-recognized inactivity. | Sliding expiration must define which activities renew the timer. |
| **Absolute lifetime** | Hard cap from login/issuance, not extendable indefinitely by requests. | Not every framework enforces this out of the box without custom config/design. |

If a cookie remains in the browser after its server record expires, APIs must **deny access**. If the cookie is deleted while the server session lives on, a copied old ID remains valid without server invalidation. Both directions must be tested.

### 6.2. Sliding Expiration Is Not Refresh Token Rotation

Server sessions may extend expiry on user activity; OAuth access/refresh tokens follow distinct lifetimes and rotation/revocation rules. Do not conflate logic by assuming "a valid refresh token makes the cookie automatically safe." In distributed session stores, clocks, TTLs, and record evictions must remain consistent.

### 6.3. Concurrency and Race Conditions

- Two tabs logging out/in concurrently may send overlapping requests; requests initiated pre-logout arriving post-logout must obey policy.
- Backend permission changes may require invalidating live sessions so old roles do not persist.
- Rotation must avoid re-issuing old IDs or leaving two concurrently privileged sessions unintentionally.
- When caching permissions, bound stale authorization windows rather than updating only the DB and assuming all nodes immediately see it.

These scenarios require integration tests against a real session store in a test environment, not just controller unit tests.

## 7. Fixing Logout at the Right Layer and Verifying Old Tokens Are Invalidated

### 7.1. Proper Logout Model

Web session logout typically involves:

1. Receiving an authenticated logout request or following a contract with appropriate CSRF protection.
2. Server deleting/invalidating the session record or marking it revoked.
3. Clearing server-side authentication context/credentials per framework.
4. Returning `Set-Cookie` expiring matching cookies with the exact issued scope.
5. Frontend purging private state and user-owned offline data when policy requires.
6. New requests carrying the old session ID can no longer access protected resources.
7. No stale content leaks via Back/Forward, shared browser profiles, Service Workers, or API caches.

### 7.2. Why Deleting Cookies Alone Is Not Enough

```javascript
// INTENTIONALLY INSUFFICIENT: clears only client-side state.
localStorage.removeItem("session");
window.location.assign("/login");
```

This snippet never instructs the backend to invalidate the session. Any previously copied session ID (if present) remains accepted by the server until expiry. Nor does it ensure private profile caches were purged.

### 7.3. Why Invalidating Server State Alone Is Not Enough

Destroying the server session strips API access from new requests, yet the UI may still render A's data from state or caches. For apps on shared devices, test **A → logout → B** across UI, caches, downloads/Service Workers, and APIs per policy.

### 7.4. Logout in Federated Systems

When logging in via SSO/IdP, distinguish:

- **Local application logout:** terminates the app/BFF session.
- **IdP session logout:** terminates the session at the identity provider, if required by product rules.
- **Refresh/access token revocation:** depends on token format/store/IdP workflows.
- **Front-channel/back-channel logout:** verify signatures, audience, correlation, and delivery per standard/SDK.

Do not claim web app `/logout` automatically terminates all external SSO sessions. Notably, **self-contained JWT access tokens** remain valid until expiry unless the architecture uses denylists/introspection/revocation mechanisms.

## 8. Secure Cookies: Choosing Attributes by Purpose

Cookies are an HTTP protocol and browser-policy mechanism, **not an unreadable secret vault**. Example session cookie header:

```http
HTTP/1.1 302 Found
Location: /app
Set-Cookie: __Host-session=<opaque-test-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
```

### 8.1. Decision Table

| Attribute | Role | Considerations when fixing |
|---|---|---|
| `Secure` | Restricts browsers to sending cookies over secure transport per cookie rules. | Needs end-to-end HTTPS at public entry points; gateway TLS alone does not auto-add `Secure`. |
| `HttpOnly` | Prevents page JavaScript from reading raw value via `document.cookie`. | Use for session/refresh cookies JS doesn't need; **does not stop XSS from calling APIs**. |
| `SameSite=Lax` | Restricts many cross-site contexts with select top-level navigation exceptions. | Test login redirects and CSRF; never treat as full CSRF protection. |
| `SameSite=Strict` | Stronger restriction on cross-site cookie transmission. | Can break navigation flows from external sites/IdPs; test UX. |
| `SameSite=None` | Permits cookies in cross-site contexts per browser policy. | Must pair with `Secure` in modern browsers; use only when strictly required. |
| `Path` | Scopes paths receiving the cookie. | Not a strong security boundary between apps on the same origin. |
| `Domain` | Controls host/subdomain scope. | Avoid wide domains unnecessarily; risks cookie sharing across subdomains. |
| `Max-Age/Expires` | Browser retention lifetime for cookie. | Does not replace server-side TTL/revocation and may face browser caps. |
| `Partitioned` | Supports top-level-site partitioned cookies (CHIPS). | Does not replace `SameSite`/CSRF; compatibility varies by browser/architecture. |

### 8.2. Preference Cookies vs. Session Cookies Differ

```http
Set-Cookie: preferred-theme=dark; Path=/; Secure; SameSite=Lax
Set-Cookie: __Host-session=<redacted>; Path=/; Secure; HttpOnly; SameSite=Lax
```

`preferred-theme` may intentionally need JS read/write access and holds no secrets. A scanner flagging missing HttpOnly on it **is not automatically a session-hijacking flaw**. Conversely, an authentication ID cookie readable by JS demands serious review. Do not blindly slap HttpOnly onto every cookie, breaking features while missing the actual session cookie.

### 8.3. Attributes Must Be Verified in **Real Responses**

Framework configuration in source may look right while a reverse proxy, custom response handler, or another route emits `Set-Cookie` incorrectly. Inspect **exact host, scheme, login/refresh/logout responses, and paths** via ZAP/DevTools rather than reading config files alone.

## 9. Cookie Scope, Prefixes, and Same-Name Collisions

### 9.1. Host-Only Cookies vs. Domain Cookies

Omitting `Domain` restricts the cookie to the issuing host. Specifying `Domain=example.test` shares the cookie across matching subdomains. For app login sessions, **host-only** reduces the surface where cookies get sent to unneeded subdomains.

A site running `app.example.test`, `static.example.test`, and `admin.example.test` should not share session cookies across all of `example.test` by default. If SSO is genuinely needed, use proper IdP/BFF architectures and standard token exchanges instead of broad raw cookie sharing.

### 9.2. `__Host-` and `__Secure-` Prefixes

In modern browsers, a cookie starting with `__Host-` must satisfy **`Secure`, `Path=/`, and no `Domain`**, and be set from a secure context. This mitigates risks of overly broad scoping or subdomain shadowing. `__Secure-` requires `Secure` yet **does not restrict Domain/Path**.

**Renaming a cookie to `__Host-session` is not enough.** If the server still attaches Domain, omits Path=/, or omits Secure, browsers reject the cookie. After deployment, verify the cookie is actually stored and transmitted across login flows.

### 9.3. Duplicate Cookie Names Cause Confusion

Browsers can store same-named cookies with distinct `Path`/`Domain` scopes. During logout, `deleteCookies("SESSION")` or expiring `Set-Cookie` **may leave copies with other scopes intact** unless scopes match. Actions required:

- Inventory every place issuing cookies of the same name.
- Document Name/Domain/Path across old and new releases.
- Clean up legacy sessions/cookies via a migration plan.
- Avoid parsers ambiguously picking "the first cookie" on name collisions.
- Inspect browser Application/Storage directly, not just one request header.

### 9.4. Cookie Expiration and Legacy Cleanup

Example clearing a host-only cookie originally set with `Path=/`:

```http
Set-Cookie: __Host-session=; Max-Age=0; Path=/; Secure; HttpOnly; SameSite=Lax
```

This header instructs browsers to remove the matching cookie. It **does not invalidate the server session record**. For cookies with other Domains/Paths, deletion headers must match their scopes and prefix rules. Never put real secrets into cookie values in examples or tickets.

## 10. SameSite Does Not Replace CSRF Protection

### 10.1. Why Can Cookies Still Trigger CSRF?

Cookie-based authentication is automatically attached by browsers whenever requests match cookie policies. Another origin's page may still **trigger state-changing requests** to the app; the fact that CORS blocks that page's script from reading responses **does not mean the request wasn't sent and processed**.

For cookie-authenticated state-changing endpoints, enforce an appropriate CSRF defense:

- Server-validated CSRF tokens bound to the session/trusted context.
- Reliable `Origin`/`Referer` validation where appropriate, with clear policy for missing headers.
- `SameSite` mitigates some cross-site vectors yet has browser/flow limits.
- Never use `GET` for significant state changes like deletions or fund transfers.
- Restrict CORS to needed origins without treating CORS as complete CSRF protection.
- If using double-submit cookies, enforce cryptographic binding/signing per design; never treat arbitrary cookies as sufficient.

### 10.2. Why HttpOnly and CSRF Tokens Have Different Needs

Session cookies carry authentication secrets and **should be HttpOnly** when JS doesn't read them. An SPA may need to read a **non-secret CSRF token value** to attach as a header for backend verification, depending on framework patterns. In Spring Security, `CookieCsrfTokenRepository.withHttpOnlyFalse()` suits that integration style—**never apply it to session cookies**.

If CSRF tokens must be JS-readable, analyze the XSS threat model, SameSite, Origin checks, token signing/binding, and lifecycle. Turning every cookie HttpOnly can break SPA CSRF flows unless client and server are updated together.

### 10.3. Minimal Matrix

| Case | Auth | CSRF token | Expected for cookie-authenticated write operation |
|---|---|---|---|
| Valid user A | Yes | Valid token | Allowed if A holds object permission and valid input. |
| Valid user A | Yes | Missing | Denied per CSRF policy. |
| Valid user A | Yes | Wrong or different session | Denied. |
| Anonymous | No | Yes/no | Never execute user-restricted operations. |
| Valid user B | Yes | B's valid token | Must still enforce object/tenant authorization. |

CSRF protection and authorization are **independent layers**. Holding a valid CSRF token does not authorize user B to modify A's object.

## 11. Credentialed CORS: Allow Only Trusted Origins

### 11.1. Unsafe Wildcard Combination

```http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
```

Under modern standards, this combination is invalid for credentialed browser requests; browsers refuse script access to responses. However, browser refusal **does not prove the backend protects data** or prevents CSRF.

When using cookies/sessions with a cross-origin frontend:

1. Enumerate **exact allowed origins** including scheme, host, and port.
2. Enable credentials only for origins that genuinely need them.
3. Never reflect arbitrary `Origin` headers into `Access-Control-Allow-Origin`.
4. If CORS responses vary by Origin, configure `Vary: Origin` properly for caches.
5. Constrain methods/headers per contract; never use CORS as authorization.
6. Test `OPTIONS` preflight and actual requests in browsers, accounting for SameSite/third-party cookie rules.
7. Do not flag public uncredentialed APIs merely for lacking `Access-Control-Allow-Credentials`.

### 11.2. Test Before and After Fixing

- Allowed origin: can call APIs with session and read authorized responses.
- Disallowed origin: browser denies script read access via CORS.
- Cookie-authenticated writes: still require independent CSRF/authorization checks.
- BFF/server-to-server clients: browser CORS **does not** block direct server calls; backend must verify credentials and permissions.

## 12. TLS, Reverse Proxies, and Why Cookies Lose `Secure` Behind HTTPS

An architecture may look like:

```text
Browser --HTTPS--> Load Balancer / Reverse Proxy --Internal HTTP--> Spring app
```

Browsers see HTTPS, while the Spring app sees internal HTTP. If the app sets cookie flags from the observed request scheme without **trusted forwarded headers**, it can issue cookies lacking `Secure` or generate `http://...` redirects.

### 12.1. Remediation Workflow

1. Identify **public TLS entry points** and TLS termination hops.
2. Ensure external clients cannot spoof `X-Forwarded-Proto`/`Forwarded` headers trusted by the backend.
3. Configure proxies to **strip/overwrite untrusted client forwarded headers**, forwarding only proxy-verified metadata.
4. Configure Spring Boot to honor forwarded headers strictly from **trusted proxies** per architecture.
5. Force `Secure` on **production session cookies** via public HTTPS policy, not hoping framework auto-detection works.
6. Verify redirect URLs, cookie flags, and absolute links in responses from the **actual public origin**.
7. Protect internal hops with private networks, mTLS, or TLS per threat model.

### 12.2. Conditional Configuration Example

```yaml
# Spring Boot example, use ONLY when trusted upstream proxies
# strip external client-injected forwarded headers.
server:
  forward-headers-strategy: framework
```

This is not safe in isolation: if an app trusts client-supplied `Forwarded` headers directly, attackers can manipulate derived schemes/hosts. Lock the proxy trust boundary and test through the public entry point.

### 12.3. Do Not "Fix" by Disabling HTTPS Validation

If ZAP/browsers fail to connect due to staging certificates, configure a **team-controlled test CA** or proper TLS chain rather than disabling certificate verification in production clients. Proxy/TLS failures during DAST are **SCAN_ERROR**, not proof the application is secure.

## 13. HSTS: Enforcing HTTPS with Clear Deployment Boundaries

`Strict-Transport-Security` (HSTS) instructs browsers to connect strictly via HTTPS per policy. Example:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

**This is an example, not a mandatory default.** Before enabling `includeSubDomains`, verify **every subdomain in scope** supports valid HTTPS. `preload` is a broader commitment requiring preload-list eligibility and difficult/slow rollback. HSTS applies only over valid HTTPS connections; proper HTTP→HTTPS redirects remain necessary.

### 13.1. Rollout Process

- Test on staging with a short planned `max-age`, checking all relevant subdomains.
- Ensure CDN/LB and backend do not emit conflicting headers.
- Monitor TLS/certificate errors and legacy clients before extending `max-age`.
- Never add `includeSubDomains` or `preload` just to silence an alert if any subdomain serves valid HTTP-only services.
- Consider browser preload lists and impacts on internal DNS/hostnames.

HSTS neither replaces `Secure` on cookies nor fixes authorization or session fixation.

## 14. CSP, Clickjacking Defense, Referrer, and MIME Sniffing

Security configuration extends beyond cookies. Headers mitigate XSS, clickjacking, and URL leakage:

| Header/mechanism | Purpose | Considerations when fixing |
|---|---|---|
| **Content-Security-Policy** | Restricts script/style/frame sources and browser capabilities via directives. | Inventory scripts/nonces/hashes, eliminate unsafe inline code; CSP never replaces output encoding. |
| **frame-ancestors** (CSP) | Controls which sites may embed the page in frames. | Set on responses susceptible to framing; ineffective inside `<meta>`. |
| **X-Frame-Options** | Compatibility control restricting framing in supporting browsers. | `DENY` or `SAMEORIGIN` per feature; never apply blindly to legitimately embedded widgets. |
| **Referrer-Policy** | Controls source URL info sent in `Referer`. | `no-referrer` or appropriate policy; does not scrub URLs from server logs/history. |
| **X-Content-Type-Options: nosniff** | Reduces browser MIME-type sniffing in specific contexts. | Server still must send accurate `Content-Type`. |
| **Permissions-Policy** | Restricts access to browser features/APIs. | Choose based on real needs, browser support, and UX. |
| **Cache-Control** | Controls HTTP caching per response type. | `no-store` for sensitive responses where suitable; separate from Service Worker caches. |

### 14.1. Response-Specific Header Example

```http
# For an authenticated account HTML page (illustrative).
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-RANDOM_PER_RESPONSE'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'
X-Content-Type-Options: nosniff
Referrer-Policy: no-referrer
Cache-Control: no-store
```

**The nonce here is not for literal production reuse.** Real nonces must be cryptographically random **per response** and applied consistently to authorized HTML/scripts. If the stack cannot yet support safe nonces/hashes, migrate gradually using `Content-Security-Policy-Report-Only` before enforcing; never add `'unsafe-inline'` casually just to make pages load.

### 14.2. XSS Remains a Root-Cause Code Fix

CSP and HttpOnly cookies reduce certain XSS impacts yet never make unsafe HTML rendering right. Apply context-appropriate escaping/output encoding, safe DOM APIs, template/framework hygiene, and dependency reviews. When XSS is confirmed, fix **the sink**, rather than slapping on CSP and closing the finding.

## 15. Sensitive Responses and Caching: Preventing Post-Logout Data Exposure

### 15.1. HTTP Cache vs. Cache Storage and BFCache

- **HTTP cache** obeys HTTP caching directives in browser/proxy contexts.
- **Cache Storage** is actively managed by browser/Service Worker code.
- **IndexedDB** can persist profile/offline data across sessions.
- **BFCache** can preserve/restore page state in navigation history depending on browser/version.
- **JavaScript state** holds data whenever an SPA does not tear down components/stores.

`Cache-Control: no-store` on an API response instructs compliant HTTP caches not to store it, yet **does not clear caches explicitly created by JavaScript** nor guarantee every private page/state vanishes on pressing Back.

### 15.2. Fix Across Three Layers

1. **Backend:** return only authorized DTOs, verify permissions on every request, and set appropriate cache headers on private data.
2. **Frontend:** clear A's data from state/caches on logout or before B logs in unless policy permits.
3. **Offline/PWA:** avoid caching private endpoints unless needed; if needed, isolate by user/tenant and purge on account switch.

Do not force `no-store` onto public versioned static assets unnecessarily, as that harms performance. Classify responses **private vs. public** first.

### 15.3. Shared-Device Test Case

```text
Fresh test browser profile
  1. Login A -> load A's profile/orders
  2. Verify A sees A's data
  3. Logout A -> old session invalidated
  4. Login B in the SAME browser profile
  5. Test Back/Forward, reload, and offline per feature
  6. B must never view/read A's private data
```

If tests always spin up a fresh browser context for B, cross-account cache/state leaks go undetected.

## 16. OAuth/OIDC Tokens and BFF Architecture: Fixing the Right Session Type

### 16.1. Do Not Mix Token Roles

| Type | Purpose | What to protect |
|---|---|---|
| **Authorization code** | Exchanged for tokens in OIDC/OAuth flows. | `state`, PKCE per client type, callback URI, never log codes. |
| **Access token** | Authorizes API access at resource servers. | Audience, scope, expiry, signature/issuer per format; never use as ID token. |
| **Refresh token** | Obtains new access tokens per policy. | Storage, rotation/reuse detection/revocation per IdP/client. |
| **ID token** | Confirms identity to OIDC client per flow. | Signature/issuer/audience/nonce per flow; never use as API bearer instead of access token. |
| **App session ID** | References a backend/BFF session. | Opaque, rotated/invalidated, cookie flags, and CSRF. |

A BFF can store OAuth tokens server-side and hand browsers only an `HttpOnly` session cookie. This avoids keeping raw tokens in JS yet **does not exempt the app from CSRF, XSS, authorization, or backend token-store security**.

### 16.2. Stateless JWTs

If a resource server checks only JWT signature/expiry without revocation lists or introspection, an issued JWT stays usable **after browser logout** until expiration. Architectural mitigations:

- Appropriately short access-token lifetimes.
- Refresh token rotation and storage revocation.
- Session/revocation stores, token versioning, or introspection when immediate revocation is required.
- Re-authentication for sensitive operations.
- Handle reuse/races and clock skew; never rely on clients deleting tokens to protect backends.

**Do not claim every JWT requires a denylist**; design depends on revocation requirements, traffic, and architecture. However, if a product promises "logout immediately invalidates old tokens," the backend must enforce and test it.

## 17. Spring Boot Cookie Configuration Examples by Environment

This example assumes a web app using **server-side session cookies** on an HTTPS public origin:

```yaml
# application-prod.yml — illustrative, DO NOT apply blindly to every project.
server:
  servlet:
    session:
      timeout: 20m
      cookie:
        name: __Host-session
        path: /
        secure: true
        http-only: true
        same-site: lax
# Do not set cookie.domain: __Host- requires a host-only cookie.
```

**Version note:** property names and session/cookie behavior vary by Spring Boot, Spring Session, Servlet container, and proxy versions. Verify settings **supported by your project version** and inspect real `Set-Cookie` headers. `timeout: 20m` targets servlet idle timeout; **it does not implement the 8-hour absolute lifetime** in the policy example.

### 17.1. Deployment Pitfalls

- Production uses HTTPS while `secure: false` stayed set from HTTP dev defaults.
- Setting `cookie.domain: example.test` alongside `__Host-session`, causing browsers to reject the cookie.
- Custom code calling `response.addCookie(...)` overrides flags despite right default config.
- Spring Session or a gateway uses a different cookie name, so edited config misses the real cookie.
- Proxy lacks trusted forwarded headers, issuing wrong-scheme redirects.
- Session cookies set inconsistently across multiple paths/domains.
- Failing to clean up old sessions after renaming cookies/rotating.

### 17.2. Development Is Not Production

In dev over `http://localhost`, browsers apply environment-specific cookie exceptions/behaviors. Never lower production `Secure` just to "make dev work." Use **separate configuration profiles**, and test with local HTTPS when verifying production cookie behavior.

## 18. Spring Security Example: Session Fixation, CSRF, and Logout

Illustrative configuration for Spring Security 6 with form login and server-managed sessions:

```java
// Imports/bean wiring depend on the real project; illustrative skeleton.
@Bean
SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/login", "/assets/**", "/error").permitAll()
            .anyRequest().authenticated())
        .formLogin(Customizer.withDefaults())
        .csrf(Customizer.withDefaults())
        .sessionManagement(session -> session
            .sessionFixation(fixation -> fixation.changeSessionId()))
        .logout(logout -> logout
            .logoutUrl("/logout")
            .invalidateHttpSession(true)
            .clearAuthentication(true)
            .deleteCookies("__Host-session"))
        .build();
}
```

### 18.1. What Does This Config Address?

- `authorizeHttpRequests` requires authentication on non-`permitAll` routes.
- `formLogin` demonstrates session-based login flow.
- `csrf` keeps CSRF protection enabled for form/session auth.
- `changeSessionId` triggers Servlet session fixation rotation where container/framework supports it.
- `logout` invalidates the session, clears security context, and expires the named cookie.

**This is not a complete production configuration.** Configure user providers/password encoders, session stores, error handling, cookie issuance, timeouts, absolute lifetimes (if required), object/tenant authorization, CSRF token integration, and proxy infrastructure. With Spring Session, custom cookie serializers, or different cookie names, verify `deleteCookies` removes the right cookie/scope and invalidates the backend session.

### 18.2. Even With `authenticated()`, Object Authorization Is Still Required

For `GET /api/orders/{id}`: any logged-in user passes `authenticated()`, yet should view objects only per policy. Enforce owner/tenant/membership checks in services/repositories:

```java
// Pseudocode: owner-only permission under lab policy.
public OrderPublicDto getOrder(String orderId, String subject) {
    Order order = orderRepository
        .findByIdAndOwnerSubject(orderId, subject)
        .orElseThrow(() -> new ResponseStatusException(
            HttpStatus.NOT_FOUND));
    return orderMapper.toPublicDto(order);
}
```

`subject` must come from a verified security context, never from client-sent body/query parameters. This read-only policy is illustrative; systems with sharing require broader business permission models.

### 18.3. A Too-Easy Mistake: Disabling CSRF to Fix 403

```java
// DO NOT COPY: disables CSRF globally for cookie authentication.
http.csrf(csrf -> csrf.disable());
```

If tests for `POST /logout` or form submits fail with 403 due to a missing CSRF token, **do not turn off CSRF system-wide**. Fix browsers/test harnesses to send tokens per flow, separate genuine cookie/session endpoints from stateless bearer APIs per threat model, and justify narrow exceptions if needed.

## 19. Spring/MockMvc Tests: From Policy to Assertions

### 19.1. Testing CSRF with an Authenticated Test Principal

```java
// JUnit 5 + Spring Security Test / MockMvc skeleton.
// Assumes POST /api/profile endpoint and test fixtures.
@Test
void stateChangingRequestWithoutCsrfIsRejected() throws Exception {
    mockMvc.perform(post("/api/profile")
            .with(user("user-A-test"))
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"displayName\":\"Updated\"}"))
        .andExpect(status().isForbidden());
}

@Test
void stateChangingRequestWithCsrfCanReachBusinessValidation()
        throws Exception {
    mockMvc.perform(post("/api/profile")
            .with(user("user-A-test"))
            .with(csrf())
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"displayName\":\"Updated\"}"))
        .andExpect(status().is2xxSuccessful());
}
```

The second assertion **illustrates direction only**: real status codes may be 200, 204, or another contract code. Real tests require fixtures/services/configs allowing the request and mutating only synthetic data. If object authorization blocks the request, that tests authorization—not CSRF.

### 19.2. Testing Session Fixation and Logout

Scenarios needing integration tests rather than config inspection alone:

| Case | Input/condition | Assertion |
|---|---|---|
| S01 | Pre-login session → login A | Session ID rotates after login; old ID cannot retain privileges. |
| S02 | Valid session A calls private API | Right response/role, cookie flags match policy. |
| S03 | Logout via valid CSRF request | Session A invalidated; cookie expired. |
| S04 | Reuse old cookie ID post-logout | Cannot read private APIs with old session. |
| S05 | Session idle timeout | Request after timeout rejected/re-prompts login. |
| S06 | Absolute timeout (if applicable) | Session does not extend past hard cap despite activity. |
| S07 | Role/permission revoked | Subsequent requests obey updated policy. |
| S08 | A logs out → B logs in same browser | Zero leak of A's data/cache/UI. |
| S09 | Missing/invalid CSRF token on POST | Denied per policy; zero DB side effects. |
| S10 | Same cookie name across Path/Domain | No unintended legacy cookies persist post-migration. |

**Note:** Unit tests passing `with(user(...))` or `with(jwt())` into security filters **mock authentication**, verifying neither real JWT signing, real login flows, nor session-store TTLs. Verifying session lifecycles requires end-to-end/integration tests across real login/logout in a stateful test environment.

## 20. Browser Tests with Playwright: Observing Cookies and Logout

The TypeScript snippets below are **illustrative test skeletons** for Playwright-configured projects. `loginAsTestUser` is a team-provided fixture/helper and must never print tokens/passwords to logs.

### 20.1. Verifying Real Cookies Received by the Browser

```typescript
import { test, expect } from "@playwright/test";

test("session cookie has flags per policy", async ({ page, context }) => {
  await page.goto("https://staging.example.test/login");
  await loginAsTestUser(page, "user-A-test");

  const cookies = await context.cookies("https://staging.example.test");
  const session = cookies.find(c => c.name === "__Host-session");

  expect(session).toBeDefined();
  expect(session?.httpOnly).toBe(true);
  expect(session?.secure).toBe(true);
  expect(session?.path).toBe("/");
  expect(session?.sameSite).toBe("Lax");
  expect(session?.domain).toBe("staging.example.test");
  // Never log session.value or the entire cookie object.
});
```

Expected `sameSite`, domain, and cookie names must match **real policy/flows**. Playwright `context.cookies()` inspects cookie metadata yet **does not prove** backend sessions were destroyed or CSRF protects operations. `cookies().domain` values may need normalization per browser output; exact assertions apply cleanly to sample host-only cookies.

### 20.2. Testing Real Logout, Not Just UI Redirects

An E2E flow should cover:

1. Log in as A and verify `/api/me` returns principal A.
2. Log out via **legitimate UI interaction** following CSRF/auth flow.
3. Have a separate test client replay the **old test session ID** (held securely in test harness memory, unlogged) against a private endpoint and confirm rejection.
4. Confirm the browser retains no privileged session cookie and the UI retains no private A content.
5. Log in as B in **the same browser context**; confirm A's data cannot be viewed via Back/Forward/caches.
6. Verify other devices' sessions are not unexpectedly invalidated if the contract specifies per-session logout.

If a test only asserts `page.url().endsWith("/login")` after logout, it has **missing coverage** for server-side invalidation.

### 20.3. Avoiding Credential Leaks in Test Artifacts

Browser HARs, videos, screenshots, ZAP sessions, and CI traces can store cookies/tokens or PII. Use synthetic accounts/fixtures, disable or mask sensitive captures, restrict access/retention, and never dump raw values into tickets. When verifying old-token invalidation, hold values strictly in controlled harness memory and discard afterward rather than printing them into reports.

## 21. Verifying with OWASP ZAP: Inspecting Individual HTTP Messages

### 21.1. What Can ZAP Observe?

OWASP ZAP proxies traffic, exposes `Set-Cookie`, `Cookie`, status codes, headers, redirects, and configuration alerts depending on rules/add-ons. Still, **an alert does not mean session/server state was tested**. ZAP does not automatically know browser caches, token stores, object permissions, or whether old session IDs survive logout without explicit test workflows.

### 21.2. Post-Fix Inspection Workflow

1. Lock **build/commit**, ZAP version, target origin, and staging scope.
2. Clear old test state as planned, while keeping a separate migration case using a legacy-cookie profile.
3. Log in with test account A via browser/API client proxied through ZAP.
4. Open messages carrying `Set-Cookie`; check **cookie names, flags, scopes, and expiries** against policy, redacting values.
5. Call protected APIs; confirm responses are **principal-accurate JSON**, not `200 HTML` login/SPA fallbacks.
6. Log out via valid flow; inspect cookie-clearing responses and confirm subsequent requests fail.
7. With authorization, verify old session IDs from the harness are rejected by the backend.
8. Check sensitive responses carry proper cache policies and frontends leak no data on user switch.
9. Cross-check gateway/service/session-store logs to confirm response origins and session invalidation.
10. Record remaining alerts/FPs/NOT_COVERED with evidence and owners, not merely total risk counts.

### 21.3. ZAP Passive and Active: Safety Boundaries

A passive scanning **rule** injects no attack payloads, yet spiders/crawlers **still send HTTP requests** that can cause side effects on non-idempotent endpoints. Never run active scans blindly against login/logout/password-reset/IdP or mutating endpoints; configure explicit test cases, rate caps, scope, and cleanup.

### 21.4. Do Not Misattribute Cookie Origins

Cookies can be set by:

- Web app/BFF.
- Identity provider on another host.
- Gateway/reverse proxy.
- Browser scripts rather than backend responses.
- Third-party components within their own cookie scope.

When ZAP reports a missing flag, open the **exact response and hostname** and identify the owner. Do not edit the Spring app if an external IdP issues that cookie; coordinate with the IdP team and retest the flow.

## 22. SAST: Locating Cookie Issuance and Config Flaws in Source

Semgrep/CodeQL locate **code and config creating cookies, redirects, session state, or response headers** in source. Places to review:

| Code/config pattern | Question |
|---|---|
| `Cookie cookie = new Cookie(...)` | Are `setHttpOnly`, `setSecure`, Path, and policy set appropriately? |
| `ResponseCookie.from(...)` | Does the final builder chain enforce exact flags? |
| `document.cookie = ...` | Is JS writing session secrets? |
| `localStorage.setItem(...)` | Are sensitive refresh/access tokens stored here? |
| `HttpSecurity.csrf(... disable ...)` | Does the app use cookie auth and mutating endpoints? |
| Custom login/session creation | Does it rotate IDs after elevation and invalidate cleanly on logout? |
| Redirect URL builder | Does it trust unvalidated forwarded schemes/hosts? |
| CORS `allowedOriginPatterns` | Are origin patterns too broad alongside credentials? |
| Response header filters | Do CSP/HSTS/no-store apply to the right route/response types? |

### 22.1. Illustrative Semgrep Rule Finding Disabled HttpOnly Cookies

```yaml
# Narrow illustrative rule; not complete vulnerability proof.
rules:
  - id: demo.java-cookie-httponly-false-review
    languages: [java]
    severity: WARNING
    message: "Review cookie purpose before disabling HttpOnly."
    pattern: $COOKIE.setHttpOnly(false);
```

This rule can **raise FPs** on preference or CSRF cookies intentionally JS-readable by design. It can also **miss** YAML config, `ResponseCookie` builders, wrappers, or proxy/IdP-issued cookies. Run against real source roots, audit call sites, and verify runtime headers.

### 22.2. CodeQL vs. Runtime Data

CodeQL traces cookie-creation APIs or sensitive data flowing into storage/URLs where modeled. Yet **CodeQL cannot observe headers attached by proxies**, and DAST cannot see every source path or deployment config. Therefore:

- **SAST:** pinpoint locations and root causes to fix.
- **Configuration review:** confirm policies and config versions per environment.
- **DAST/browser:** inspect `Set-Cookie`/sessions/headers at public origins.
- **Integration tests:** assert logout, rotation, timeouts, authz, and side effects.
- **Logs:** cross-check session stores and response origins.

Never close a finding just because SAST is quiet if DAST/browsers still observe weak cookies.

## 23. Distinguishing False Positives, Partial Fixes, and Missing Coverage

| Observation | Reasonable classification | Action |
|---|---|---|
| ZAP flags `HttpOnly` on non-sensitive `preferred-theme` cookie JS must read per policy. | Potential **FALSE_POSITIVE** or accepted config. | Document cookie purpose and evidence; scope rule/filter narrowly. |
| Real session cookie lacks `HttpOnly` on `/login`. | **VALID_FINDING** per policy. | Fix at cookie issuer and verify browser behavior. |
| After fix, cookie has `HttpOnly` while `Secure` remains missing. | **PARTIAL_REMEDIATION**. | Fix TLS/proxy/config; do not close ticket. |
| UI redirects to `/login` yet old session ID still gets 200 from APIs. | **VERIFIED_ISSUE** per logout policy. | Invalidate server session, fix token lifecycle. |
| ZAP alerts vanish because login failed and APIs return 401. | **NOT_COVERED / AUTH_NOT_READY**. | Fix auth context/tests; never mark remediation PASS. |
| `POST /logout` gets 403 due to missing CSRF in test runner. | **TEST_SETUP_ERROR or EXPECTED_CSRF_DENIAL** per case. | Separate negative tests from valid flow errors. |
| App session cookie is right, yet same-named gateway cookie stays flawed. | **PARTIAL_REMEDIATION**. | Inventory all Set-Cookie origins. |
| `no-store` header right, yet Service Worker caches A's profile. | **VALID_CACHE_LEAK_RISK** if against policy. | Fix Service Worker/cache isolation and browser tests. |
| Login stalls in redirect loop or drops cookie due to `__Host-` + Domain. | **REGRESSION_FAILURE**. | Fix cookie scope and retest positive login. |
| CodeQL flags session fixation while framework rotates ID and tests prove it. | Possible model **FALSE_POSITIVE**. | Record implementation/version and rotation evidence. |

### 23.1. Do Not Blend Three Distinct States

- **False positive:** a tool claim disproven by evidence/policy within checked scope.
- **Not covered:** failed to reach target flow/role/browser/route or lacked assertions.
- **Risk accepted:** flaw remains yet accepted with owner, conditions, and expiration.

A test **not reproducible due to WAF, 401, or proxy/TLS failure** is not a false positive. Having a WAF also does not substitute for fixing backend session/cookie root causes.

## 24. Rollback-Safe Remediation Plans Without Breaking Login

### 24.1. Cookie Changes Can Break Legitimate Flows

Examples:

- Adding `Secure` while staging/tests run over plain HTTP prevents browsers from sending cookies in expected flows.
- Switching `SameSite=None` to `Strict` drops cookies on IdP callbacks or cross-site navigations.
- Renaming to `__Host-session` while keeping Domain causes browsers to reject the cookie.
- Changing `Path=/app` to `Path=/` without migrating old cookies creates two conflicting cookies.
- Tightening CSP abruptly breaks scripts needed for login, MFA, or consent.
- Enabling HSTS `includeSubDomains` when one subdomain lacks HTTPS.
- Enabling global CSRF breaks mobile/API test clients that don't use cookies unless scoped properly.

**A security fix that breaks login, logout, or auth APIs is still a failed deployment.** Maintain positive controls and rollback plans.

### 24.2. Recommended Rollout Workflow

1. Inventory all cookie issuers, clients (web/mobile/SSO), environments, and proxies.
2. Document **expected policies** as a test matrix before editing code.
3. Update configs/code at the proper owner; add integration/browser tests.
4. Deploy to staging via the **same public entry point** and HTTPS as production.
5. Exercise login, MFA/SSO, password reset, logout, reconnect, Back/Forward, and cookie migration.
6. Test protected APIs, CSRF, object authorization, and old session IDs.
7. Monitor login success rates, 401/403 spikes, redirect loops, and support tickets.
8. Use canary/phased rollouts for large systems; watch errors before expanding.
9. Ensure rollbacks do not silently reopen known cookie/session flaws; keep mitigations owned if needed.
10. Close remediation once deployed build and redacted regression evidence are stored securely.

### 24.3. If a Session Token Exposure Occurs

If real raw session cookies/access tokens were logged or shared, follow security incident response: secure logs, assess scope, revoke/rotate affected credentials/keys, and notify stakeholders per policy. **Changing a cookie to HttpOnly does not revoke previously leaked credentials.**

## 25. Integrating Remediation and Verification into CI/CD

```mermaid
flowchart TD
    A["PR: session/cookie/header code + config"] --> B["Semgrep / CodeQL + config review"]
    B --> C["Unit tests: CSRF/authz/session policy"]
    C --> D["Build + deployment metadata"]
    D --> E["Deploy HTTPS staging behind trusted proxy"]
    E --> F["Browser login, cookie, rotation, logout"]
    F --> G["ZAP/HTTP header passive checks"]
    G --> H["Account switch + cache + protected API"]
    H --> I{"Security assertions & coverage pass?"}
    I -- "Yes" --> J["Release evidence + canary monitoring"]
    I -- "No / Unclear" --> K["Fix / triage / NOT_COVERED / SCAN_ERROR"]
    K --> A
```

### 25.1. Independent Gates

| Gate | Pass criteria | On failure |
|---|---|---|
| **SAST** | Rules/queries run on exact source roots; config/cookie alerts reviewed. | Never count parser errors as "0 findings." |
| **Build/config** | Cookie/session policies match environment; no secrets in frontend. | Stop/triage misconfigurations. |
| **Authentication smoke** | A logs in cleanly; API returns JSON with exact principal. | `AUTH_NOT_READY`; do not evaluate protected DAST conclusions. |
| **Cookie/header** | Flags/scope/HSTS/CSP/cache match response/role policies. | `CONFIG_VALIDATION_FAIL` or owned exception. |
| **Session lifecycle** | Rotation, logout, expiration, and old-cookie denial verified. | `SESSION_REGRESSION_FAIL`. |
| **CSRF/authorization** | State-changing requests and object policies hold. | `SECURITY_POLICY_FAIL`. |
| **Browser data isolation** | A→logout→B leaks no private UI/caches. | `CROSS_USER_DATA_FAIL`. |
| **DAST coverage** | Scans do not lose scope due to 401/403 gateway blocks or parser errors. | `NOT_COVERED`/`SCAN_ERROR`, never PASS. |
| **Release** | Verified issues, blockers, owners, and evidence complete. | Decide per risk policy, not severity alone. |

### 25.2. Machine-Readable Statuses (Illustrative)

```text
COOKIE_POLICY_PASS
COOKIE_POLICY_FAIL
SESSION_ROTATION_PASS
SESSION_ROTATION_FAIL
LOGOUT_REVOCATION_PASS
LOGOUT_REVOCATION_FAIL
CSRF_POLICY_PASS
CSRF_POLICY_FAIL
AUTH_NOT_READY
BROWSER_NOT_COVERED
DAST_SCAN_ERROR
FINDING_NEEDS_REVIEW
VERIFIED_SECURITY_ISSUE
REGRESSION_PASS
```

These labels are **illustrative pipeline conventions**, not default statuses from ZAP/Semgrep/CodeQL. A run can pass cookie flags while failing logout; dashboards must keep dimensions separate instead of collapsing them into a single green badge.

### 25.3. Evidence to Finalize PR/Release

- Commit/image digest and environment.
- Cookie inventory **by name/flags, omitting values**.
- Redacted HTTP status codes and response headers.
- Case IDs: login rotation, post-logout old-session denial, CSRF positive/negative.
- A/B account tests and browser cache isolation.
- Post-fix ZAP rules/instances, including evidenced FPs/exceptions.
- Auth coverage health, scanner errors, proxy/TLS consistency.
- Owner, expiration, and finding reopen triggers.

## 26. Hands-on Exercise: Fixing Three Flaws in a Spring Application

### 26.1. Problem Statement

A staging invoicing application exhibits:

- Form login issues cookie `APPSESSID` currently with `HttpOnly=false` and `Secure=false`.
- Public site runs behind an HTTPS reverse proxy while Spring sees internal HTTP.
- `POST /logout` controller only redirects frontend to `/login` without invalidating the session.
- Backend uses cookie auth and has state-changing `POST /api/invoices/{id}/approve`.
- `GET /api/me` returns private data, and a PWA caches responses in Cache Storage.
- After A logs out, B on the same browser still sees A's profile offline.
- ZAP flags missing cookie flags, CSP, and cache warnings.

**All scenario data is synthetic and strictly for an authorized lab.**

### 26.2. Student Tasks

1. Classify which issues belong to **session backend**, **cookie issuance**, **reverse proxy**, **CSRF**, **browser cache**, and **response headers**.
2. Explain why HTTPS on the proxy alone does not automatically give cookies `Secure`.
3. Propose a new cookie policy, explaining whether to use `__Host-`, `SameSite=Lax`, and omit `Domain`.
4. Fix the login flow to prevent fixation and generate a fresh session ID post-authentication.
5. Fix logout to invalidate the backend session and clear the right cookie/path; explain limits with JWT/SSO if present.
6. Write a test reusing the old cookie ID post-logout to call `/api/me` and verifying denial.
7. For `POST /api/invoices/{id}/approve`, describe CSRF tests with/without tokens and object-level principal authorization for invoices.
8. Design an A→logout→B same-browser, offline, and Back/Forward test case to detect cache leaks.
9. Decide which responses should carry CSP/HSTS/no-store and risks of blanket application.
10. Distinguish **preference cookie alerts** from **session cookie alerts** during post-fix verification.
11. Draft a rollout plan testing login/MFA/SSO and legacy cookie cleanup.
12. Select mandatory CI gates ensuring findings are not closed merely because ZAP went quiet.

### 26.3. Solution Hints

| Issue | Fix direction | Verification evidence |
|---|---|---|
| `APPSESSID` missing `HttpOnly` | Set flag on cookies carrying session secrets. | Actual `Set-Cookie` and browser confirming page JS cannot read raw cookie. |
| `APPSESSID` missing `Secure` | Production cookie Secure=true; honor forwarded headers from trusted proxy. | Browser receives Secure cookie on public HTTPS; login continues working. |
| Session fixation | Rotate ID on login/elevation. | Pre/post-login session IDs differ; old ID holds no privileges. |
| UI-only logout | Invalidate session store + clear cookie with matching scope. | Reusing old ID denied; UI redirects to login with zero private data. |
| Cookie-auth `POST approve` | CSRF protection + object-level authorization. | Missing/bad CSRF denied; valid token + authz allowed; unauthorized mutation leaves DB untouched. |
| Cached profile A | Network-only or per-user isolated/cleared cache. | B cannot see A's data via UI/offline/cache. |
| CSP/HSTS | Define policy for HTML/public HTTPS and roll out safely. | Headers appear on target responses without breaking JS/subdomains. |
| ZAP alerts gone | Treated only as one signal. | Adequate integration/browser tests, zero scan errors or 401 coverage gaps. |

### 26.4. Remediation Submission Record

```yaml
# Educational reporting schema, not framework configuration.
remediation:
  finding_id: SESSION-REMEDIATION-006
  environment: staging
  build: web-demo-18
  root_causes:
    - "session cookie issued without required flags"
    - "logout did not invalidate server session"
    - "private profile cached across account switch"
  changes:
    - "secure HttpOnly host-only session cookie"
    - "session rotation and invalidation"
    - "per-user cache cleanup"
  verification:
    allowed_login: PASS
    session_cookie_flags: PASS
    session_id_rotation: PASS
    old_session_after_logout: DENIED
    csrf_negative_case: DENIED
    account_A_to_B_cache_isolation: PASS
    zap_scan_error: false
    untested: ["other identity providers not enabled in this lab"]
  owner: team-web
  next_action: "rollout review and monitoring"
```

This record illustrates **hypothetical results**, not proof tools executed. When used in real projects, replace labels with actual test data and retain links to secret-redacted evidence.

## 27. Common Misconceptions When Fixing Sessions and Security Headers

**"Enabling HTTPS automatically makes cookies Secure and HttpOnly."** False. Cookie flags must be emitted explicitly, especially when TLS terminates at a proxy.

**"HttpOnly completely prevents XSS."** False. It stops page JS from reading raw cookies; XSS can still call APIs and read authorized content.

**"SameSite=Lax suffices against all CSRF."** False. Session-based state-changing operations still need proper CSRF protection.

**"CORS blocks all cross-site requests, so CSRF isn't needed."** False. CORS restricts script read access and some requests, not replacing CSRF/authorization.

**"Logout only needs deleting localStorage or redirecting to /login."** False. Server-side sessions must be invalidated and remaining credentials/tokens handled.

**"Deleting a cookie means the session is dead."** False. Server session records and JWTs can remain valid unless revoked.

**"Using `__Host-` cookie prefix is enough without Path/Secure."** False. The prefix enforces strict conditions; browsers reject misconfigured cookies.

**"Any cookie missing HttpOnly is a session-hijacking flaw."** False. Confirm whether the cookie carries credentials versus preference/CSRF tokens.

**"`no-store` guarantees browsers never show data after pressing Back."** False. UI state, BFCache, IndexedDB, and Service Worker Cache Storage have independent lifecycles.

**"HSTS includeSubDomains is always good and risk-free."** False. Verify every subdomain and client impact first.

**"Having a CSP header eliminates XSS."** False. Directives can be too permissive; CSP is defense-in-depth alongside fixing sinks.

**"If SAST stops alerting, runtime cookies are safe."** False. Verify real headers/behavior at the public origin.

**"ZAP stopped alerting because it got 401, so remediation passed."** False. That is an auth coverage gap, not positive verification.

**"Login still working proves the fix is sufficient."** False. Test logout, old sessions, CSRF, roles, expiry, SSO, and cache isolation.

## 28. Acceptance Checklist Before Closing Findings

| Group | Verification question |
|---|---|
| **Scope/build** | Do build, environment, and public origin match the release needing fixes? |
| **Cookie owner** | Is the cookie issued by backend, BFF, proxy, IdP, or JS? |
| **Cookie purpose** | Are session cookies, CSRF tokens, and preference cookies distinguished? |
| **Secure** | Are session cookies transmitted strictly under expected HTTPS policy? |
| **HttpOnly** | Are session secrets protected from direct page JS reads via cookie APIs? |
| **SameSite** | Aligned with auth/CSRF and SSO/third-party navigation flows? |
| **Domain/Path** | Host-only where appropriate, no overly broad scope, no legacy duplicates? |
| **Prefix** | If using `__Host-`, confirmed Secure, Path=/, and no Domain? |
| **Lifetime** | Are cookie lifetime, idle timeout, and absolute lifetime (if any) consistent? |
| **Rotation** | After login/elevation, does session ID rotate per policy and old ID lose rights? |
| **Logout** | Server session invalidated, cookie cleared with matching scope, other tokens handled per architecture? |
| **Concurrent state** | Privilege changes, multi-tabs, multi-node/Redis, and races tested? |
| **CSRF** | Cookie-auth writes protected without globally disabling CSRF? |
| **Authorization** | User B cannot read/edit A's objects despite holding a valid session? |
| **CORS** | Exact origins/credentials/preflight/cache behavior match policy? |
| **Proxy/TLS** | Only trusted managed proxies' forwarded headers honored; public HTTPS stable? |
| **HSTS** | Max-age, subdomains, and rollout impact verified? |
| **CSP** | Per-response headers, script nonces/hashes/allowed sources preserve functionality? |
| **Other headers** | Cache-Control, Referrer-Policy, nosniff, and frame restrictions appropriate? |
| **Browser cache** | A→logout→B leaks no data via UI, Back, offline/Service Workers? |
| **SAST** | Semgrep/CodeQL and config reviews ran across full scope with healthy rules? |
| **DAST** | ZAP/HTTP header scans and auth contexts reached protected flows? |
| **Evidence** | Tokens, PII, cookie values, HARs, and sensitive logs redacted? |
| **Regression** | Positive and negative controls pass on the actually deployed fix? |
| **Owner** | Every exception/untested flow has an owner and review deadline? |

## 29. Summary

**Fixing session management, cookies, and security configurations requires addressing the entire authentication lifecycle**, not tweaking one header line to quiet a DAST report. Start by classifying cookies and issuers accurately, verifying server-side sessions, defining auth/CSRF/authorization policies, fixing rotation–timeout–logout, and applying cookie attributes and security headers suited to browsers, reverse proxies, and application architecture.

**`Secure`, `HttpOnly`, `SameSite`, `__Host-`, CSP, HSTS, Referrer-Policy, and `no-store` are distinct defensive layers with different purposes.** None replace backend authorization, XSS/CSRF prevention, or session/token lifecycle management. A clean post-login response does not prove old session IDs were revoked, and an empty post-logout UI does not prove the previous account's cache was purged.

In **DEVSECOPS_SAST_DAST**, use **Semgrep/CodeQL** to locate cookie issuance and session logic in source, **OWASP ZAP** to inspect HTTP exchanges and runtime alerts, and **MockMvc/Playwright plus integration tests** to verify rotation, CSRF, logout, cookie scopes, and account-switch cache isolation. Close findings only with **evidence from the deployed build, passing positive/negative controls, zero critical coverage gaps, and ongoing regression monitoring in CI/CD**.
