# Host-Only Cookies and Domain-Scoped Cookies for Eligible Domains

An application at `https://app.example.com` may want to keep login sessions strictly on that host, or share a value such as `locale=vi` with `api.example.com` and `docs.example.com`. HTTP cookies distinguish two models:

- **Host-only cookie:** the `Set-Cookie` response **has no `Domain` attribute**. The browser restricts the cookie to the exact host that produced the response.
- **Domain-scoped cookie:** the `Set-Cookie` response **has a valid `Domain` attribute**. The browser can send the cookie to that domain and its true subdomains, provided other conditions match.

Both approaches have clear trade-offs: host-only **reduces where the cookie is sent**; Domain cookies are useful when **sharing state across hosts in an eligible domain**, yet increase data exposure surface and security interdependence across subdomains. **Sending a cookie to a host does not mean that server is authorized to perform every operation**: authentication, authorization, and business rules still require verification.

This lesson belongs to the **Cookies and State** chapter in the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module. Following the module scope, we trace the full HTTP request–response journey across URLs, methods, status codes, headers, bodies, HTTP versions, and connections; and analyze caching, redirects, content negotiation, and transport errors in state-keeping contexts. This lesson focuses on **when to keep cookies host-only versus when to declare Domain for sharing**.

After this lesson, you will be able to:

1. Distinguish host-only from Domain cookies directly from `Set-Cookie`, without guessing from cookie names.
2. Compute domain-match accurately; understand parent domains, subdomains, public suffixes, and leading dots.
3. Explain why `Domain=app.example.com` is still **not host-only**.
4. Combine host scope with `Path`, `Secure`, `SameSite`, ports, site/origin, CORS, and cookie partitioning.
5. Evaluate risks of credentials sent to unnecessary subdomains, cookie tossing, and session fixation.
6. Design logins for SPA/BFF/API/SSO using appropriate cookie scopes.
7. Diagnose unsent cookies using HTTP messages, browser DevTools, cURL, and Java.

## 1. Observing both Set-Cookie styles directly on the wire

### 1.1. Omitting Domain: cookie belongs strictly to the issuing host

The server at `https://app.example.com/login` returns:

```http
HTTP/1.1 200 OK
Set-Cookie: sid=opaque-a; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store

```

The browser stores `sid` with the **host-only flag** for `app.example.com`. It can send:

```http
GET /account HTTP/1.1
Host: app.example.com
Cookie: sid=opaque-a

```

However, it does not automatically send this cookie when requests have `Host: api.example.com`, `Host: docs.example.com`, or `Host: example.com`.

### 1.2. Declaring Domain: cookie can be shared across a domain

If a response from `app.example.com` returns:

```http
HTTP/1.1 200 OK
Set-Cookie: locale=vi; Domain=example.com; Path=/; Secure; SameSite=Lax

```

the browser can send `Cookie: locale=vi` to `example.com`, `app.example.com`, `api.example.com`, `docs.example.com`, and other matching subdomains.

**Both cookies can be used simultaneously**: SID restricted to app, locale shared across the domain. Sharing preferences does not require sharing credentials.

## 2. Set-Cookie in responses, Cookie in requests

| Header | Direction | Content |
|---|---|---|
| **`Set-Cookie`** | Server → client | `name=value` and attributes like Domain, Path, Secure, HttpOnly |
| **`Cookie`** | Client → server | `name=value` pairs selected by the user agent |
| **`Authorization`** | Client → server | Credentials/tokens under a mechanism other than cookies |
| **`Origin`** | Certain browser requests | Origin context, not user identity |
| **`Location`** | Redirect/created response | Forwarding or resource URI, not cookie scope |

A response can set two cookies:

```http
Set-Cookie: __Host-sid=opaque-session; Path=/; Secure; HttpOnly; SameSite=Lax
Set-Cookie: locale=vi; Domain=example.com; Path=/; Secure; SameSite=Lax
```

A request to `app.example.com` may contain:

```http
Cookie: __Host-sid=opaque-session; locale=vi
```

A request to `docs.example.com` may contain:

```http
Cookie: locale=vi
```

**Request Cookie does not contain `Domain` or `Path`**. The user agent already used metadata to select cookies; the server receives name/value and cannot reconstruct each pair's exact original scope on its own.

### 2.1. Do not fold multiple Set-Cookie headers with commas

Correct:

```http
Set-Cookie: sid=abc; Path=/; Secure
Set-Cookie: lang=vi; Domain=example.com; Path=/
```

Do not use:

```http
Set-Cookie: sid=abc; Path=/, lang=vi; Domain=example.com; Path=/
```

`Set-Cookie` is not a list header that can be arbitrarily folded; `Expires=Wed, 09 Jun 2027 10:18:14 GMT` also contains a comma.

## 3. Host-only is not synonymous with same-origin

A host-only cookie `sid=...; Path=/; Secure` from `app.example.com`:

| Request | Host Matches? | Can Cookie Be Sent? |
|---|---|---|
| `https://app.example.com/account` | Yes | Yes, if other conditions match |
| `https://app.example.com:8443/account` | Yes | Possibly: cookies do not split by port |
| `https://api.example.com/account` | No | No |
| `https://x.app.example.com/account` | No | No |
| `https://example.com/account` | No | No |
| `http://app.example.com/account` | Yes | No for this `Secure` example |

**Origin** comprises scheme, host, and port; **host-only cookies** match hostname and do not treat port as a separate boundary. `Secure` restricts sending over insecure connections per user agent rules.

Therefore:

- Never use ports `443` and `8443` on the same hostname to isolate SIDs.
- Never confuse a host-only cookie not going to subdomains with an app being protected against XSS.
- Use `Secure`, `HttpOnly`, HTTPS, and authorization alongside host-only scope.

### 3.1. Host-only is beneficial, not "automatically secure"

Host-only narrows which servers receive the cookie. However, custom clients can set `Cookie` arbitrarily; the server must still verify SID values, expiration, permissions, and revocation status. It is a credential-exposure reduction measure, not a replacement for authentication.

## 4. Domain cookies and domain-match rules

`Set-Cookie: locale=vi; Domain=example.com; Path=/` can be stored when the response comes from a host within that domain without violating other constraints. For requests to:

| Request Host | Matches `Domain=example.com`? | Reason |
|---|---|---|
| `example.com` | Yes | Equals domain |
| `app.example.com` | Yes | True subdomain |
| `a.b.example.com` | Yes | Multi-level subdomain |
| `notexample.com` | **No** | No dot label separator |
| `otherexample.com` | **No** | String suffix alone is insufficient |
| `example.com.attacker.net` | **No** | Real domain is attacker.net |
| `example.net` | No | Different domain |

Domain-match is not a simple Java `host.endsWith("example.com")` check. `notexample.com` also ends with that string yet does not sit under `example.com`.

### 4.1. Domain cookies apply to the root domain too

`Domain=example.com` can apply to `example.com` itself as well as subdomains, not "subdomains only." If the root domain page is less trusted than the main application, a shared cookie can be sent somewhere unintended.

### 4.2. A leading dot does not create a distinct scope type

`Domain=.example.com` and `Domain=example.com` are handled equivalently under RFC 6265's leading-dot stripping rule. Never treat a leading dot as what determines host-only versus domain-scoped.

## 5. Pitfall: Domain equal to host is still not host-only

Responses from `app.example.com`:

```http
Set-Cookie: sid=A; Path=/; Secure
Set-Cookie: sid=B; Domain=app.example.com; Path=/; Secure
Set-Cookie: locale=vi; Domain=example.com; Path=/; Secure
```

| Cookie | Host-only? | `app.example.com` | `x.app.example.com` | `api.example.com` |
|---|---|---|---|---|
| `sid=A`, no Domain | **Yes** | Yes | No | No |
| `sid=B; Domain=app.example.com` | **No** | Yes | Yes | No |
| `locale=vi; Domain=example.com` | **No** | Yes | Yes | Yes |

**Declaring Domain—even equal to the current hostname—creates a domain-scoped cookie.** If you want only `app.example.com`, **omit the Domain attribute altogether** rather than setting `Domain=app.example.com`.

The three `Set-Cookie` lines above are **three options to compare scopes**, not a recommendation to set two `sid` cookies with the same name and Path simultaneously. Overwrite/coexistence rules depend on cookie keys and user agent versions; never design assuming both `sid` cookies always coexist.

### 5.1. Two cookies with the same name cause ambiguity

The example above intentionally uses two `sid` names to illustrate an implementation pitfall. Cookies with the same name across different scopes can cause shadowing or inconsistent server selection behavior. In real systems, avoid setting multiple identically named SIDs like that.

## 6. Which Domains can a subdomain set?

A server at `shop.example.com` may request:

```http
Set-Cookie: locale=vi; Domain=example.com; Path=/
```

but cannot request an unrelated domain:

```http
Set-Cookie: sid=x; Domain=unrelated.net; Path=/
```

Nor can it set:

```http
Set-Cookie: sid=x; Domain=api.example.com; Path=/
```

from `shop.example.com`: sibling host `api.example.com` is not a parent domain of `shop.example.com`.

To have an **API-scoped** host-only cookie, the API at `api.example.com` must issue the cookie itself (or participate in an auth flow causing the API to issue it). When sharing between sibling hosts is needed, `Domain=example.com` may be valid, yet **expands to other hosts** matching that domain.

### 6.1. Do not try assigning Domain to localhost/IPs like production

For internal hostnames, `localhost`, IP literals, and different browsers/clients, Domain handling has limitations. In labs, host-only is usually simpler. When designing real deployments, test on actual hostnames over HTTPS.

## 7. Public suffixes block sharing cookies with the whole Internet

A website cannot use `Domain=com` to leak cookies across every `.com` domain. Modern browsers rely on public suffix restrictions, where suffixes may contain multiple labels.

| Response Host | Desired Domain | Typical Outcome |
|---|---|---|
| `shop.example.com` | `example.com` | May be valid |
| `shop.example.com` | `com` | Blocked due to public suffix |
| `shop.example.co.uk` | `example.co.uk` | May be valid |
| `shop.example.co.uk` | `co.uk` | Blocked due to public suffix |
| `shop.example.com` | `other.net` | Does not match issuing host |

Never compute an "allowed parent domain" by taking **the last two labels**, because `shop.example.co.uk` would yield `co.uk`. Whenever computing registrable domains/sites is truly necessary, use a mechanism/library aligned with the Public Suffix List instead of custom string rules.

## 8. Risks of sharing SIDs across all subdomains

An organization might run:

```text
app.example.com       main application
api.example.com       API
docs.example.com      documentation/CMS site
status.example.com    status page
preview.example.com   staging/preview environment
```

Cookie:

```http
Set-Cookie: sid=opaque-id; Domain=example.com; Path=/; Secure; HttpOnly
```

can be sent to **all of these servers**, if remaining conditions hold. Consequences:

1. Docs/status/preview servers can **receive the SID value via the Cookie request header**, even though they do not need it.
2. Proxies, CDNs, access logs, or observability on one subdomain can accidentally capture credentials.
3. Third-party, staging, or compromised subdomains widen exposure.
4. A lower-trust subdomain can try setting a `sid` cookie with the parent Domain, leading to cookie tossing/shadowing.
5. Applications with different trust levels sharing one secret make isolation, revocation, and auditing harder.

`HttpOnly` does not hide the SID from **the server receiving the request**; it only restricts JavaScript from reading the cookie via document.cookie. `Secure` does not stop an HTTPS server receiving the cookie from seeing it.

### 8.1. When can a shared cookie make sense?

A low-sensitivity preference like `locale=vi` for `app` and `docs` can be intentionally shared if:

- The operator controls the intended hosts.
- Values are validated and grant no privileges.
- Parties agree on scope, expiry, and privacy policy.
- Setting, deleting, and migration are documented.
- It is accounted for that **`Domain=example.com`** also exposes it to other subdomains.

Conversely, sensitive SIDs or tokens should favor the smallest sufficient scope.

## 9. The __Host- prefix protects host-only scope for session cookies

Example:

```http
Set-Cookie: __Host-sid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

Browsers supporting the `__Host-` prefix require:

1. The cookie is set from an appropriate secure context.
2. **`Secure`** is present.
3. **`Path=/`** is present.
4. **No `Domain`** is present.

Thus, another subdomain cannot use `Domain=example.com` to set a valid `__Host-sid` cookie with parent scope.

Wrong:

```http
Set-Cookie: __Host-sid=x; Domain=example.com; Path=/; Secure
Set-Cookie: __Host-sid=x; Path=/admin; Secure
```

### 9.1. __Secure- does not require host-only

```http
Set-Cookie: __Secure-auth=opaque-id; Domain=example.com; Path=/; Secure
```

`__Secure-` requires Secure and a secure context, yet **does not forbid Domain**. Therefore `__Secure-` does not confine a cookie to a single host.

### 9.2. Prefixes do not automatically authenticate users

Clients can craft Cookie headers; non-browser libraries may not enforce all prefix rules. The server must verify SIDs/tokens, check TTL, revocation, tenant, and resource permissions. The name `__Host-sid` cannot replace a session store or signature validation.

## 10. Path and other conditions must still match

Domain/host-only is **one** cookie-selection step. Afterward, request path, expiry, Secure, SameSite, partitioning, and browser policies can still withhold the cookie.

Example response at `app.example.com`:

```http
Set-Cookie: a=1; Path=/billing; Secure
Set-Cookie: b=2; Domain=example.com; Path=/billing; Secure
```

When requesting `https://api.example.com/billing/invoices`:

- `a` is not sent due to **different host**.
- `b` can be sent because host matches Domain and path matches `/billing`.

When requesting `https://app.example.com/cart`, neither **is selected** because `Path=/billing` does not match.

### 10.1. Path-match has slash boundaries

`Path=/billing` matches `/billing` and `/billing/invoices`, yet **does not** match `/billings`. It is not a simple `startsWith`.

### 10.2. Default Path is not always /

When a response from `/auth/login` sets a cookie **without Path**, default-path is typically `/auth`. This cookie is not sent to `/account` even though the hostname matches.

Therefore, for sessions spanning an entire app, explicitly set `Path=/`; this is also required by `__Host-`.

### 10.3. Cookie selection is an intersection of conditions

```mermaid
flowchart TD
    A["Prepare request to URL"] --> B{"Cookie unexpired, unblocked?"}
    B -->|No| X["Omit cookie"]
    B -->|Yes| C{"Host-only: exact host match, or Domain cookie domain-match?"}
    C -->|No| X
    C -->|Yes| D{"Path-match?"}
    D -->|No| X
    D -->|Yes| E{"Secure, SameSite, partition, credentials, privacy match?"}
    E -->|No| X
    E -->|Yes| F["Send name=value in Cookie"]
    F --> G["Server verifies credential and permissions"]
```

Even when Domain/Path match, a browser may **omit** the cookie due to SameSite/third-party blocking or `fetch` using an incompatible credentials mode.


## 11. Same-site differs from same-origin and from Domain cookies

Two URLs `https://app.example.com` and `https://api.example.com`:

- **Different origins**: hostnames differ (origin is scheme + host + port).
- **Can be same-site**: site in modern browsers is tied to scheme and registrable domain.
- **Does not mean sharing host-only cookies**: a host-only cookie set by app does not go to API.

A host-only cookie **issued by api.example.com itself** can be sent when a frontend at app makes a cross-origin request to the API, if cookie/credentials and CORS policies align. A host-only cookie **issued by app.example.com** still does not belong to the API.

| Check | Question | Example |
|---|---|---|
| **Host-only cookie** | Does request host equal original host? | app cookie does not go to api |
| **Domain cookie** | Does request host domain-match Domain? | `Domain=example.com` can go to api |
| **Same-site** | Is the request context same-site? | app HTTPS and api HTTPS can be same-site |
| **Same-origin** | Do scheme + host + port all match? | app and api have different origins |
| **CORS** | Can browser script send/read cross-origin response per policy? | API must allow origin when credentials are used |

### 11.1. Schemeful same-site

`https://app.example.com` and `http://api.example.com` have different schemes; under modern schemeful same-site rules, they are not automatically considered same-site. Changing schemes also affects `Secure`.

**Whether same-site or cross-site, Domain/host-only is still checked independently against the request host.**

### 11.2. Cookies are not partitioned by port like origins

Cookies on `https://app.example.com:443` can be eligible for `https://app.example.com:8443` if host/path and other attributes match. If two apps with different trust levels run on the same hostname across different ports, do not assume different origins give them isolated cookies.

## 12. Frontend and API on different subdomains: keeping host-only cookies on the API

Consider:

```text
Frontend: https://app.example.com
API:      https://api.example.com
```

The frontend sends a login request to `api.example.com`. The API creates a session and returns:

```http
HTTP/1.1 200 OK
Set-Cookie: __Host-api_sid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
Content-Type: application/json
Cache-Control: no-store

{"authenticated":true}
```

Because the response comes from **api.example.com**, the cookie without Domain is **host-only for the API**. Subsequent requests to the API from the frontend can carry the cookie **without needing** `Domain=example.com`.

Frontend fetch:

```javascript
const result = await fetch("https://api.example.com/account", {
  method: "GET",
  credentials: "include",
  headers: { "Accept": "application/json" }
});

if (result.status === 401) {
  // Redirect to appropriate login flow.
}
```

CORS on the API must be configured properly so the frontend can read credentialed responses:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
```

Notes:

1. `credentials: "include"` asks the browser to consider sending cookies on cross-origin fetches.
2. **The host cookie must belong to the API** because the request URL goes to the API; app cookies do not follow along.
3. For two HTTPS subdomains on the same site, `SameSite=Lax` can work if the context is same-site; do not assume `SameSite=None` is required for every cross-origin fetch.
4. Never use `Access-Control-Allow-Origin: *` to let frontend scripts read **credentialed responses** under standard CORS.
5. `credentials: "include"` does not disable Domain/Path/Secure/SameSite/browser privacy policies.
6. CORS only governs part of browser cross-origin policy; **the server still must enforce authentication, authorization, and CSRF protection** for cookie-authenticated requests.

### 12.1. Login response has Set-Cookie yet browser does not store it?

Inspect browser Network/Storage: which URL returned the response, was credentials mode compatible, were Domain/Path valid, were `Secure`/`SameSite` correct, and did the browser report a blocked-cookie reason? Server logs printing `Set-Cookie` do not prove the browser stored it.

### 12.2. Login from app host does not set a host-only cookie for API

If `https://app.example.com/login` returns:

```http
Set-Cookie: __Host-api_sid=opaque-id; Path=/; Secure; HttpOnly
```

that cookie is actually host-only for **app.example.com**, regardless of the string `api` in its name. Cookie names **do not determine host scope**. For an API host-only cookie, the API must be the host issuing the cookie via an appropriate response.

## 13. Backend for Frontend: keeping sessions on the app host

Another option is **Backend for Frontend (BFF)**:

```mermaid
sequenceDiagram
    participant B as Browser
    participant F as BFF app.example.com
    participant A as Backend API
    B->>F: POST /login or auth callback
    F->>F: Create app session
    F-->>B: Set-Cookie __Host-sid host-only
    B->>F: GET /account + Cookie __Host-sid
    F->>F: Verify session/CSRF/authorization
    F->>A: Call API server-to-server per trust policy
    A-->>F: Account data
    F-->>B: 200 OK + representation
```

The browser sends session cookies only to `app.example.com`. The BFF uses a separate protected channel to call the backend. Pros:

- Avoids sharing SIDs across every `api/docs/status` subdomain.
- Browser can use same-origin requests, reducing credentialed cross-origin fetch configuration for that flow.
- BFF can centralize CSRF, auth, and token storage policies.

Trade-off: the BFF owns session management, availability, proxying, caching, latency, and authorization. **No HTTP rule forces every web app to use a BFF.**

## 14. Multi-subdomain SSO does not mean Domain=example.com

An organization has three apps:

```text
app.example.com        app A
billing.example.com    app B
auth.example.com       identity provider
```

The shortcut "just set `sid` with `Domain=example.com`" can cause app, billing, and auth to all **receive the same credential**, even though they have different session stores, policies, privileges, and tenant models.

A structured SSO model looks like:

1. User visits app A; app A requires authentication.
2. App A redirects to identity provider `auth.example.com`.
3. The identity provider uses **auth.example.com's own host-only cookie** to recognize an existing IdP session, if any.
4. After the authentication flow (e.g., Authorization Code + PKCE in OIDC), app A verifies the result and creates its **own host-only session**.
5. When visiting billing, billing initiates a similar flow; the IdP recognizes the session on **the auth host**, and billing creates **billing host's own session**.
6. Each application still checks authorization independently, even for the same identity.

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as app.example.com
    participant I as auth.example.com
    participant D as billing.example.com
    B->>A: GET /account
    A-->>B: Redirect to IdP
    B->>I: GET /authorize + IdP cookie if present
    I-->>B: Valid auth flow/callback
    B->>A: Callback
    A-->>B: Set-Cookie app SID host-only
    B->>D: GET /invoices
    D-->>B: Redirect to IdP
    B->>I: GET /authorize + valid IdP cookie
    I-->>B: Auth flow/callback for billing
    B->>D: Callback
    D-->>B: Set-Cookie billing SID host-only
```

Simplified diagram—it omits full details of tokens, `state`, `nonce`, PKCE, session binding, or redirect URI validation. **A broad Domain cookie does not replace SSO verification steps.**

## 15. Cookie tossing, shadowing, and session fixation

### 15.1. Cookie tossing via shared Domain

A less trusted subdomain like `preview.example.com` might try to set:

```http
Set-Cookie: sid=unexpected-value; Domain=example.com; Path=/; Secure
```

If accepted by the browser, this cookie can be sent to `app.example.com` alongside the valid session cookie. The server might see:

```http
Cookie: sid=unexpected-value; sid=real-session
```

`Cookie` does not send the original Domain/Path. If the framework picks the first/last pair unpredictably, the app may read the wrong session. Actual impact depends on parser, cookie store, session rules, and other controls; **not every case leads to session takeover**, yet the risk is real.

### 15.2. Path-based cookie shadowing

Two cookies with the same name can have different Paths:

```http
Set-Cookie: sid=root-token; Path=/; Secure
Set-Cookie: sid=settings-token; Path=/settings; Secure
```

On `GET /settings`, the browser may send both pairs. Never rely on Cookie order for authentication. Some user agents sort by path length or creation time, yet servers must never build security logic on that expectation.

### 15.3. Session fixation

If an attacker makes a user adopt a session ID known to the attacker and the server **keeps that ID after login**, the attacker can try reusing the elevated session.

Mitigations:

- Generate SIDs with a CSPRNG, sufficient entropy, and unpredictability.
- **Rotate/regenerate the SID** on login or privilege escalation.
- Revoke old SIDs per policy.
- Use host-only/`__Host-` when architecture permits.
- Never trust client-supplied cookies if the session record/signature is invalid.
- Avoid duplicate SID names and broad Domain sharing with untrusted subdomains.

## 16. Deleting and migrating cookies: name, Domain, and Path must match

Cookie scope affects **updating or deleting**. An old Domain cookie:

```http
Set-Cookie: locale=vi; Domain=example.com; Path=/; Max-Age=86400; Secure
```

To request deletion:

```http
Set-Cookie: locale=; Domain=example.com; Path=/; Max-Age=0; Secure
```

If changed to `Path=/docs`, the browser may keep the old cookie at `Path=/`. If Domain is omitted when switching to host-only, do not assume every browser removes the old Domain-scoped cookie; test in target environments and plan migration.

For `__Host-sid`:

```http
Set-Cookie: __Host-sid=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Lax
```

must satisfy prefix constraints even when deleting: `Secure`, `Path=/`, and no `Domain`.

### 16.1. Logout requires server-side session revocation

Deleting only the browser cookie does not invalidate an exposed old SID. The server must invalidate/revoke the session/token per design, verify expiry on every request, and update sessions on other devices if policy requires.

### 16.2. Migration is more than changing one config line

When replacing `Domain=example.com` with host-only:

1. Inventory cookie names/Domains/Paths from the old version.
2. Pick a new cookie name or version if shadowing is a risk.
3. Delete old cookies via Set-Cookie with the exact old scope from an authorized host.
4. Issue new cookies with tight scope and appropriate security attributes.
5. Test browser profiles that have held cookies for months, not just clean profiles.
6. Verify the server rejects legacy credentials that violate the new policy.
7. Test representative URLs across app, API, docs, and redirects.
8. If using partitioned cookies, also check partition keys/privacy behavior per user agent.

## 17. Host-only and Domain in caching and logging

A broadly scoped cookie is sent to more servers, even endpoints serving only public content. That increases data appearing in reverse proxy logs, CDNs, APM traces, and debugging tools.

**Never log real session `Cookie` or `Set-Cookie` values** without strict controlled need and protection. Prefer request IDs, non-sensitive correlation IDs, or values sanitized per policy.

### 17.1. Cookies do not automatically make responses uncacheable

Requests with `Cookie` or responses with `Set-Cookie` are not automatically blocked from storage by every HTTP cache. Consider method, status, `Cache-Control`, `Vary`, cache keys, and CDN settings.

Example account data:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{"userId":"u42","plan":"standard"}
```

Use `private` to restrict shared caches and `no-store` to forbid storage per HTTP. They do not erase sensitive data logged outside the HTTP cache, so logs/telemetry still need protection.

### 17.2. Vary: Cookie is not a universal solution

If a response depends on a locale cookie:

```http
GET /help HTTP/1.1
Host: docs.example.com
Accept-Language: vi, en;q=0.8
Cookie: locale=vi

```

the server may return:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Vary: Accept-Language, Cookie
Cache-Control: private, max-age=60

<html><body>Help</body></html>
```

`Vary: Cookie` can create many unnecessary cache variants because requests carry many unrelated cookies. For public docs, consider language-specific URIs (like `/vi/help`) or dedicated cache policies/keys. A locale cookie is a preference, **not proof of permissions**.

## 18. Redirects after login: host-only cookies do not "follow" to the new host

If `https://auth.example.com/login` returns:

```http
HTTP/1.1 303 See Other
Location: https://app.example.com/account
Set-Cookie: sid=idp-session; Path=/; Secure; HttpOnly; SameSite=Lax

```

the cookie without Domain belongs to **auth.example.com**, not the app host. When following the redirect to app, the browser **re-evaluates cookies for the destination URL** and does not automatically send auth's host-only cookie.

This is not a redirect bug; it is proper cookie scope behavior. The system needs an auth flow creating a valid app session, or an intentional sharing architecture with a threat model.

### 18.1. Redirect statuses affecting methods

| Status | Main Meaning |
|---|---|
| `301`/`302` | Legacy compatibility rules regarding POST in some clients |
| **`303 See Other`** | Directs client to read result using GET |
| **`307 Temporary Redirect`** | Preserves method when following |
| **`308 Permanent Redirect`** | Preserves method when following; permanent move |

A `Set-Cookie` on a 303 response can be processed by the user agent per cookie policy. Yet on the new request to `Location`, scope is **re-evaluated**. Never forward sensitive tokens to unintended hosts via unchecked 307/308 auto-follows.

### 18.2. Never put an SID in query strings to "fix" host-only

Wrong:

```http
Location: https://app.example.com/account?sid=idp-session
```

Putting an SID in a URL increases exposure in history, logs, analytics, and shared links. Use a proper authentication flow (code/state/PKCE and server session) instead of working around scope with query secrets.

## 19. Partitioned Cookies: host/domain is no longer the entire context key

Some browsers support cookie partitioning, e.g., CHIPS:

```http
Set-Cookie: widgetSession=opaque-id; Secure; SameSite=None; Path=/; Partitioned
```

A partitioned cookie can be additionally keyed by the **top-level site** or associated partition key. The same cookie host/domain/path/name across two different top-level sites can become separate cookie stores.

That **does not mean `Domain=example.com` bypasses partitioning**. Domain matching still must pass, while partition/privacy rules also apply. Cookie extension support varies by browser/client/version; test in practice rather than inferring from cURL or Java CookieManager.

### 19.1. Third-party cookie blocking

Even a `SameSite=None; Secure` cookie can be blocked by browsers in third-party contexts. When designing embedded widgets, federation, or payment pages, never promise that sharing cookie Domain ensures the cookie is always sent in every iframe.

## 20. Security: Domain cookies do not replace authentication, CORS, or CSRF

### 20.1. CSRF

Browsers can automatically attach cookies on eligible requests; a malicious site can try triggering credentialed requests without reading the response. **Domain/Path is not a CSRF token.** Defend with:

- Keeping `GET`/`HEAD` safe; never cancel orders or transfer funds via GET.
- Using CSRF tokens or equivalent protections suited to cookie-based authentication and the threat model.
- Checking Origin/Referer where appropriate, and using SameSite accurately.
- Checking server-side authorization for every resource/operation.

### 20.2. XSS

`HttpOnly` prevents JavaScript from reading SIDs via `document.cookie` yet does not stop XSS scripts from issuing HTTP requests from a legitimate origin. Enforce output encoding, proper CSP, DOM-injection prevention, permission checks, and protection of sensitive content.

### 20.3. Client cookies are untrusted data

`Cookie: role=admin` does not prove a user has the admin role; `Cookie: sid=...` does not prove a session is unrevoked. Use server-side verification or token signature verification plus actual resource/tenant permission checks.

### 20.4. CORS does not expand host scope

`Access-Control-Allow-Origin` and `Access-Control-Allow-Credentials` control whether browsers let scripts read credentialed cross-origin responses conditionally; they **do not move a host-only app cookie to an API host**. Successful CORS also does not prove a user is authorized to act.

## 21. HTTP/1.1, HTTP/2, and HTTP/3: cookie scope stays the same

| Version | Transport Method | Cookie Scope |
|---|---|---|
| HTTP/1.1 | Request line/headers/body, persistent TCP when possible | Host-only/Domain rules stay unchanged |
| HTTP/2 | Pseudo-headers, frames, and multiple streams over TCP | Domain/Path still selected by cookie jar |
| HTTP/3 | HTTP messages over QUIC | Does not turn connection into user session |

HTTP/2 request representation:

```text
:method = GET
:scheme = https
:authority = api.example.com
:path = /account
cookie = __Host-api_sid=opaque-id
```

HTTP/2 can split Cookie into multiple fields on the wire to improve compression, with joining rules when translating to HTTP/1.1. **Never fold response Set-Cookie headers with commas.**

### 21.1. Connection reuse is not a user session

Never store "the logged-in user of this socket" and assume every request over that socket belongs to the same user. HTTP/2 multiplexed streams and proxy/connection pools reuse connections. Requests must carry valid credentials via application mechanisms; a user switching Wi-Fi/TCP connections can retain a session via an appropriately scoped cookie.

### 21.2. Transport errors have no automatic HTTP status

DNS/TLS/TCP/QUIC failures before a response mean **there is no HTTP status to read**. A gateway might return `502`/`504`, yet that does not prove whether the origin processed the request. A properly scoped cookie does not guarantee a transaction committed.


## 22. Practicing with cURL: inspecting cookie jars and comparing subdomain requests

The hosts `app.example.com` and `api.example.com` here are **illustrative only**. Examples do not claim the endpoints exist. Run logins only against authorized lab systems, and never place real SIDs/passwords in logs, source code, or tickets.

### 22.1. Observing the Set-Cookie response

```bash
curl -i 'https://app.example.com/login'
```

`-i` prints response headers along with any body. Read each `Set-Cookie` line and determine:

- Which cookies omit Domain (host-only).
- Which cookies have `Domain=example.com`.
- Which cookies have `Path=/` or another Path.
- Whether `Secure`, `HttpOnly`, `SameSite`, and lifetime are present.
- Whether `Location` redirects to another host.

If GETting a login page sets no cookies, that is normal: **no rule requires every GET to set a cookie**.

### 22.2. POST login and writing the cookie jar

```bash
# Demo credentials only; never use in real environments.
curl -i \
  --cookie-jar cookies-lab.txt \
  -H 'Content-Type: application/json' \
  --data-binary '{"user":"linh","password":"demo-only"}' \
  'https://app.example.com/login'
```

`--data-binary` usually makes cURL send POST; `--cookie-jar` writes client-accepted cookies to the file after the request. **Never print real cookie jars to chat/Git.** Passwords on the command line can be saved in shell history or appear in process lists; real environments require proper secret management.

### 22.3. Same cookie jar, three requests to different hosts

```bash
curl -i --cookie cookies-lab.txt \
  'https://app.example.com/account'

curl -i --cookie cookies-lab.txt \
  'https://api.example.com/account'

curl -i --cookie cookies-lab.txt \
  'https://docs.example.com/help'
```

If the SID cookie was set **host-only by app**, the jar will not select it for API/docs. If a locale cookie has `Domain=example.com; Path=/`, it can be selected for all three requests, subject to other conditions.

Never conclude from a `401` response that the cookie "definitely was not sent"; the browser/client **may have sent it** while the server rejected the SID or the caller lacked permissions.

### 22.4. Reading and updating the jar together

```bash
curl -i \
  --cookie cookies-lab.txt \
  --cookie-jar cookies-lab.txt \
  'https://app.example.com/account'
```

`--cookie` uses cookies from the file; `--cookie-jar` writes cookie state after the response. The file can contain session IDs, so restrict permissions and delete it when the lab ends.

### 22.5. cURL is not a browser

cURL has a cookie jar yet does not enforce CORS like a browser and does not necessarily simulate SameSite, Partitioned/CHIPS, or browser-specific third-party cookie blocking policies. **cURL sending a cookie does not prove frontend cross-origin fetch will send it.**

In Windows PowerShell 5.1, invoke `curl.exe` if you need real cURL instead of the alias; `\` line continuations in examples are Unix shell syntax.

## 23. Browser DevTools: identifying host-only and Domain cookies

In Chrome/Firefox/Safari or equivalent browsers, tab names vary; typically use **Network** and **Application/Storage → Cookies**.

### 23.1. Observation workflow

1. Open the login page in a test environment.
2. In Network, select the **cookie-setting response** and check `Request URL` first, especially hostname.
3. Read each `Set-Cookie` response header, checking whether `Domain` is present or absent.
4. Inspect cookie storage: **Name, Domain, Path, Secure, HttpOnly, SameSite, expiry**, and blocked warnings. UIs display domain formats differently; **always cross-check the original Set-Cookie** to verify host-only if the UI lacks an explicit flag.
5. Select the `https://app.example.com/account` request and inspect Request Headers → `Cookie`.
6. Select the `https://api.example.com/account` request and compare.
7. If a cookie is missing, check **host-only/domain-match** first; then Path/Secure/SameSite/credentials/privacy.
8. If the cookie is sent yet the response is `401`/`403`, move on to check server-side session validation/authorization.
9. If multiple cookies share a name, inspect their scopes and issuance order to spot shadowing.
10. Include only sanitized metadata in bug reports; **never copy real SIDs**.

### 23.2. JavaScript cannot view all cookies

`document.cookie` cannot read HttpOnly cookies. Browser Fetch also filters `Set-Cookie` out of response headers exposed to frontend scripts:

```javascript
const response = await fetch("/account", {
  credentials: "same-origin"
});
console.log(response.status);
console.log(response.headers.get("Set-Cookie")); // null in browser Fetch
```

`null` does not prove the browser failed to store the cookie. Conversely, an SID missing from `document.cookie` may simply mean `HttpOnly` is working properly.

### 23.3. Never attach Cookie headers manually from browser JavaScript

`Cookie` is a browser-managed request header; ordinary frontend Fetch cannot set arbitrary values. To send cookies to a cross-origin API, design **cookies issued by the right host**, credentials mode, CORS, SameSite, and user agent policies rather than trying `headers: {Cookie: ...}`.

## 24. Java 11+ HttpClient with CookieManager

In Java, `HttpClient` can use `CookieManager` to store cookies from responses and select them by URI. Example with hypothetical host and credentials:

```java
import java.io.IOException;
import java.net.CookieManager;
import java.net.CookiePolicy;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public class CookieHostScopeExample {

    public static void main(String[] args)
            throws IOException, InterruptedException {

        CookieManager cookies = new CookieManager(
                null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);

        HttpClient client = HttpClient.newBuilder()
                .cookieHandler(cookies)
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        // Assumes endpoint at app.example.com sets a host-only session cookie.
        HttpRequest login = HttpRequest.newBuilder()
                .uri(URI.create("https://app.example.com/login"))
                .header("Content-Type", "application/json")
                .timeout(Duration.ofSeconds(10))
                .POST(HttpRequest.BodyPublishers.ofString(
                        "{\"user\":\"linh\",\"password\":\"demo-only\"}",
                        StandardCharsets.UTF_8))
                .build();

        HttpResponse<String> loginResponse = client.send(
                login,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

        int status = loginResponse.statusCode();
        System.out.println("Login status: " + status);
        // NEVER log response Set-Cookie or session ID values.

        if (status != 200 && status != 204 && status != 303) {
            return;
        }

        // Same host app.example.com: cookie jar can send valid SID.
        HttpRequest appRequest = HttpRequest.newBuilder()
                .uri(URI.create("https://app.example.com/account"))
                .header("Accept", "application/json")
                .timeout(Duration.ofSeconds(10))
                .GET()
                .build();

        HttpResponse<String> appResponse = client.send(
                appRequest,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
        System.out.println("App status: " + appResponse.statusCode());

        // Different host: does not automatically receive app's host-only cookie.
        HttpRequest apiRequest = HttpRequest.newBuilder()
                .uri(URI.create("https://api.example.com/account"))
                .header("Accept", "application/json")
                .timeout(Duration.ofSeconds(10))
                .GET()
                .build();

        HttpResponse<String> apiResponse = client.send(
                apiRequest,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
        System.out.println("API status: " + apiResponse.statusCode());

        // These two statuses are NOT enough to prove cookie scope:
        // inspect raw Set-Cookie, cookie jar, and auth middleware.
    }
}
```

**Meaning:**

- `CookieManager` is the Java client's cookie storage/selection mechanism; no manual `Cookie` header construction is needed.
- Two requests to two hostnames test the actual Domain/host-only scenario.
- `Redirect.NEVER` ensures analysis sees the `303` response separately without auto-following to another host.
- `200`/`401`/`403` must be read against the API contract rather than blaming every failure on Domain.
- **Java CookieManager is not a browser**: do not assume it implements full SameSite, third-party blocking, cookie prefixes, and partitioned cookies like Chrome/Firefox/Safari.
- The snippet **is not an executable program against example.com**, only illustrating the library without production security/CSRF/secret management.

### 24.1. Never infer host-only from a single Java field alone

HTTP cookie libraries represent Domain metadata differently; checking `HttpCookie.getDomain()` **is not always enough to recover the browser-style host-only flag**. To verify host-only accurately, check the original response `Set-Cookie` **for presence or absence of the Domain attribute**, along with cookie selection behavior in the target environment.

## 25. Java Servlet: setting shared preferences vs host-only sessions

For Jakarta Servlet, example setting a shared **locale preference** within an eligible domain:

```java
import jakarta.servlet.http.Cookie;
import jakarta.servlet.http.HttpServletResponse;

public class LanguageCookie {

    public static void setLocale(HttpServletResponse response) {
        Cookie cookie = new Cookie("locale", "vi");
        cookie.setDomain("example.com"); // Only if sharing is needed.
        cookie.setPath("/");
        cookie.setSecure(true);
        cookie.setMaxAge(2592000);
        // Jakarta Servlet 6.0+ provides setAttribute for extended attributes.
        cookie.setAttribute("SameSite", "Lax");
        response.addCookie(cookie);
    }
}
```

If you only need the preference on the issuing host, **omit `cookie.setDomain(...)`** so browsers can create a host-only cookie when the response comes from that host.

### 25.1. Session cookies and __Host-

For login sessions, usually let the servlet container/framework manage the session ID, `JSESSIONID`, or a custom-configured cookie. Control Secure, HttpOnly, SameSite, Path, and **leave Domain blank when host-only is needed**, along with rotation on login and timeout/revocation.

If `__Host-sid` can be used, configure **`Secure`, `Path=/`, and no Domain**, issued over a secure origin. Never arbitrarily rename the container's default session cookie without testing the entire auth flow.

### 25.2. Distinguishing the app at app from the API at api

If a Servlet at `app.example.com` calls:

```java
Cookie cookie = new Cookie("sid", "opaque-demo");
cookie.setDomain("api.example.com");
response.addCookie(cookie);
```

browsers will reject a Domain that does not match the issuing host. **Never use Java APIs to bypass browser restrictions.** Instead, have the API issue its own host-only cookie in a valid flow, or design SSO/BFF.

### 25.3. Servlet requests do not include each cookie's Domain

`request.getCookies()` only provides the cookie-pairs sent by the client, not telling you which Domain/Path each cookie originally had. The application cannot rely on sent pairs to reconstruct browser-store metadata reliably. For duplicate names, avoid ambiguous pair selection when deciding sessions.

## 26. Host-only vs Domain cookie troubleshooting table

| Symptom | Possible Cause | Resolution |
|---|---|---|
| App login succeeds, API still returns `401` | App's host-only SID cookie does not go to API | Have API issue its own host-only cookie, use BFF, or proper auth flow |
| `Domain=app.example.com` still sends to `dev.app.example.com` | That is a Domain cookie, not host-only | Omit Domain attribute when host-only is intended |
| `Domain=example.com` sends to docs/status | Shared cookie overly broad | Narrow scope, separate preference and SID cookies |
| `Domain=unrelated.net` ignored by browser | Domain does not match issuing host | Use valid Domain only |
| `Domain=com` blocked | Public suffix | Use eligible registrable domain or host-only |
| `Domain=.example.com` behaves same as `Domain=example.com` | Leading dot is ignored | Do not infer scope from leading dot |
| Cookie from `/auth/login` omitted on `/account` | Default `Path=/auth` | Set `Path=/` if needed across whole app |
| Host matches yet HTTP request omits SID | Cookie has `Secure` | Use HTTPS, never disable Secure in production |
| Cookie appears on another port of same host | Cookies do not isolate by port | Never use port as a security boundary |
| `__Host-sid` rejected | Has Domain, lacks Secure, or Path not `/` | Fix prefix constraints |
| Two `sid` pairs in Cookie header | Overlapping cookie names/scopes | Migrate, rename, go host-only, handle duplicates |
| Old cookie remains after logout | Wrong Domain/Path on delete cookie | Delete with matching name/scope and revoke session |
| Domain/Path match yet frontend fetch lacks cookie | Credentials mode, SameSite, privacy | DevTools Network/Storage/CORS |
| CORS succeeds yet API returns `403` | Lacks resource permission | Check authorization, do not open Domain as a "fix" |
| CDN sends user A's data to B | Wrong shared cache policy/key | `private`/`no-store`, authz, CDN config |
| `431 Request Header Fields Too Large` | Too many or oversized cookies | Reduce cookies, tighten scope and size |
| `502/504` after POST and client retry duplicates | Uncontrolled retry of unsafe request | Reconcile operation, API idempotency key |
| cURL sends cookie yet browser iframe does not | Browser third-party/partition policy | Test in browser and site context |
| HTTP/2 to HTTP/1.1 loses cookies | Proxy translates headers wrongly | Check Cookie/Set-Cookie forwarding, never fold Set-Cookie |

### 26.1. Layer-by-layer inspection workflow

1. **Which URL created the cookie?** Identify scheme, hostname, port, and path.
2. **Does Set-Cookie have Domain or not?** Absent means host-only; valid means domain-scoped.
3. **How does domain-match evaluate?** Compare request hostname; do not use buggy `endsWith`.
4. **Does a public suffix block Domain?** Check allowed domain and registrable domain.
5. **Does Path match?** Compute default-path if the response omitted Path.
6. **Secure, SameSite, expiry, and privacy policy?** Cookie alive, HTTPS URL, eligible site context?
7. **If cross-origin:** fetch credentials mode, CORS/Origin, preflight, and browser restrictions?
8. **If redirected:** which host does the new request hit, and is the cookie re-selected?
9. **If duplicate names exist:** how many pairs does the server parser see, are legacy cookies present at another scope?
10. **If Cookie sent yet `401`:** check session validation, TTL, and revocation.
11. **If `403`:** check resource/tenant permissions; Domain does not grant access.
12. **If stale/leaked data:** cache key, Cache-Control, Vary, and shared CDN.
13. **If transport error:** was an HTTP status returned, or only DNS/TLS/timeout?
14. **Keep credentials secret:** bug reports contain only sanitized scope metadata and request IDs.

## 27. Self-check questions

**Q1.** A response from `app.example.com` sets `Set-Cookie: sid=A; Path=/`. What kind of cookie is this?

*Answer:* Host-only. No Domain is declared, so it matches only `app.example.com`.

**Q2.** Is a host-only cookie of `app.example.com` automatically sent to `api.example.com` because both are same-site?

*Answer:* No. Same-site does not replace host-only host matching.

**Q3.** A response from `app.example.com` has `Domain=example.com`. Can the cookie go to `docs.example.com`?

*Answer:* Yes, provided Path, Secure, SameSite, expiry, privacy policies, etc. permit.

**Q4.** Is `Domain=example.com` sent to `example.com` itself?

*Answer:* Yes. A Domain cookie applies to both the declared domain and matching subdomains.

**Q5.** Does `Domain=example.com` match `notexample.com`?

*Answer:* No, because it lacks a dot boundary before the domain.

**Q6.** Is `Domain=app.example.com` from app host-only?

*Answer:* No. Having a Domain attribute makes it domain-scoped; it can also match `x.app.example.com`.

**Q7.** Do `Domain=.example.com` and `Domain=example.com` differ because of the leading dot?

*Answer:* No under RFC 6265 processing rules; the leading dot is ignored.

**Q8.** Can a server at `shop.example.com` set `Domain=api.example.com`?

*Answer:* No. That sibling host does not domain-match the issuing host.

**Q9.** Why do browsers normally reject `Domain=co.uk` when a site is at `example.co.uk`?

*Answer:* `co.uk` is a public suffix, not a domain allowed to share cookies across unrelated sites.

**Q10.** Does a host-only cookie isolate two ports on the same host?

*Answer:* No. Cookie selection does not use port like origin does; another trust boundary must be established.

**Q11.** Does host-only itself ensure the cookie is never sent over unencrypted HTTP?

*Answer:* No. `Secure` and HTTPS are needed; host-only only restricts the hostname.

**Q12.** Does cookie `__Secure-auth` guarantee no Domain is present?

*Answer:* No. The `__Secure-` prefix requires Secure/secure origin, yet still allows a valid Domain.

**Q13.** Can cookie `__Host-sid` be set with `Domain=example.com`?

*Answer:* No, in prefix-aware user agents; `__Host-` requires no Domain, Secure, and Path=/.

**Q14.** Does cookie `Domain=example.com; Path=/billing` get sent to `api.example.com/cart`?

*Answer:* No. Domain may match, yet Path does not match.

**Q15.** A response from `/auth/login` without Path typically produces what default-path?

*Answer:* `/auth`, because default-path derives from the request path that created the cookie.

**Q16.** Can a server tell from `Cookie: sid=A` alone which Domain the cookie originally had?

*Answer:* No, not from the Cookie header alone; Domain/Path were processed by the user agent when selecting cookies.

**Q17.** With `Cookie: role=admin`, can the server immediately grant admin rights?

*Answer:* No. Cookie values are client-controlled; verified identity and authorization are required.

**Q18.** Frontend calls a cross-origin API, and the API has its own host-only cookie. Is a shared Domain mandatory?

*Answer:* No. A host-only cookie issued by the API can be sent to that API if credentials mode and cookie policies allow.

**Q19.** Does `credentials: "include"` force browsers to send a cookie despite a wrong Domain?

*Answer:* No. Credentials mode never overrides Domain/Path/SameSite/Secure/expiry/privacy rules.

**Q20.** Does successful CORS prove the user has permission to read invoices?

*Answer:* No. CORS governs browser cross-origin behavior, while authorization is the server verifying resource permissions.

**Q21.** Can a single `Domain=example.com` SID replace an entire multi-app SSO flow?

*Answer:* Not by default. SSO requires authentication and per-app session/permission management under its own protocol/contract.

**Q22.** Can a shared Domain cookie cause a docs server to receive an SID even when unnecessary?

*Answer:* Yes. That is why least exposure of credentials must be weighed.

**Q23.** Can one subdomain attempt to set a cookie with the same name as the app session using the parent Domain?

*Answer:* Yes, if Domain is valid; cookie tossing/shadowing risks must be mitigated with tight scope, prefixes, and session verification.

**Q24.** Is deleting a cookie with `Max-Age=0` guaranteed to work if Path/Domain differ from the old cookie?

*Answer:* No. It must match the name/scope of the cookie being deleted and browser policy.

**Q25.** When logout deletes the browser cookie, is the old session automatically invalidated on all devices?

*Answer:* No. Server-side session invalidation/revocation or an equivalent revocation policy is required.

**Q26.** Does cURL sending a cookie prove a browser third-party iframe will also send it?

*Answer:* No. Browsers have SameSite/third-party cookie restrictions/partitioning different from cURL.

**Q27.** Do two requests to app and API over the same HTTP/2 connection automatically share the same cookie/session?

*Answer:* No. Cookies are selected per request URL/scope; a connection is not a user session.

**Q28.** A POST times out after the server creates an order. Does retrying with the same cookie guarantee no duplicate?

*Answer:* No. Cookies provide caller context; idempotency keys or reconciliation per API contract are required.

## 28. Key takeaways

**Host-only cookie = no Domain attribute** in `Set-Cookie`, selected only for the exact issuing hostname. **Domain-scoped cookie = valid Domain attribute**, eligible to be sent to the declared domain and truly matching subdomains. `Domain=app.example.com` **is still not host-only**, and a leading dot in `Domain=.example.com` does not create a separate scope type. Never set cookies for unrelated sibling domains or public suffixes.

**Sharing cookies widens who receives the data.** Use Domain cookies deliberately for shared preferences when reasonable, yet weigh carefully for SIDs or tokens: docs/status/preview servers and unneeded subdomains may receive credentials. For sensitive sessions, prefer minimal scope, `Secure`, `HttpOnly`, `SameSite`, `__Host-` where suitable, lifecycle/rotation/revocation, and authorization.

**Host-only does not mean same-origin**, nor does it block HTTP or split by port. CORS, SameSite, cookie Domain/Path, and credentials mode are distinct checks. Frontends and APIs on two subdomains can use an **API host-only session cookie** issued by the API; a BFF can hold an app host-only cookie; SSO can grant separate per-app sessions via an auth flow. **Sharing `Domain=example.com` is not forced** merely because a frontend calls an API.

For diagnosis, trace **Set-Cookie response → cookie jar → Cookie request** for the exact request URL, combined with method/status, redirects, caching, content negotiation, and DNS/TLS/transport errors. HTTP/1.1–HTTP/3 change transport yet do not alter cookie host-only/domain-match rules.

### Standards and reference materials

- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265.html): cookie storage mechanism and domain-match algorithm.
- [RFC 6265 — Section 5.1.3 Domain Matching](https://www.rfc-editor.org/rfc/rfc6265.html#section-5.1.3): domain and subdomain matching.
- [RFC 6265 — Section 5.2.3 Domain Attribute](https://www.rfc-editor.org/rfc/rfc6265.html#section-5.2.3): processing Domain.
- [RFC 6265 — Section 5.1.4 Paths and Path-Match](https://www.rfc-editor.org/rfc/rfc6265.html#section-5.1.4): Path/default-path.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): requests, methods, headers, and redirects.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): private/no-store and cache validation.
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie): Domain, Path, prefixes, Secure, SameSite.
- [MDN — Using HTTP cookies](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Cookies): cookie jar, expiry, and privacy restrictions.
- [Fetch Standard](https://fetch.spec.whatwg.org/): credentials mode, CORS, and cross-origin requests.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session fixation, host-only cookies, and SID lifecycle.
- [OWASP — CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): CSRF protection with cookie-based authentication.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html) and [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): transport versions sharing common HTTP cookie semantics.
