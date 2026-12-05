# Coordinating HSTS, Secure Cookies, and Redirect Targets

> **Chapter:** HTTPS and HSTS  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — applying HTTP and browser defenses in Spring Security: CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session protection on both Servlet and Reactive WebFlux.  
> **Direct topic:** how three mechanisms — **HSTS**, the **cookie `Secure` attribute**, and **redirect `Location` targets** — must work together so that login, sessions, and callbacks work properly without leaking secrets, creating redirect loops, or introducing open redirects when HTTPS terminates at the application or a proxy.

## 1. Scenario: HTTPS and HSTS are both "green," yet login still fails

A Spring MVC shop deployed behind an HTTPS ingress:

```text
Browser -> https://shop.example.com/login
Ingress --internal HTTP--> Spring Boot :8080
```

A scanner sees the 200 response includes:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

Yet users still hit three symptoms:

1. `Set-Cookie: JSESSIONID=...; Path=/; HttpOnly` **is missing `Secure`**. If a client has not learned HSTS yet and opens an HTTP URL, the cookie can be sent over HTTP according to domain/path matching.
2. After login succeeds, the server returns `Location: http://shop.example.com/account` or `Location: http://internal-shop:8080/account`. The browser may downgrade, leak metadata, lose the session, or hit a redirect loop.
3. A URL `?continue=https://attacker.example.net/` is reflected verbatim into `Location` after login: the user is sent to an untrusted site. Even though the first request used TLS, the redirect can lead to phishing or leak information if the app places secrets in the URL.

All of these can coexist with a **valid HSTS header**. HSTS does not add `Secure` to cookies, does not fix untrusted redirect URLs, and does not turn another website into the same origin.

> **Core question:** When a browser receives STS, cookies, and a 302/303/307/308 response, which mechanism determines the scheme, which cookies get sent, which hostnames are permitted as targets, and who is responsible when traffic passes through a TLS proxy?

### 1.1. Goals after this lesson

You will be able to:

1. Accurately distinguish **HSTS host policy**, **cookie sending rules**, and **redirect target resolution** across browser, hostname, scheme, path, and port.
2. Explain the limits of dynamic HSTS on first visit, of `Secure` cookies, and of HTTP redirects.
3. Design login success, logout, payment, and SSO/OIDC redirects without accidental HTTP downgrades or open redirects.
4. Know when `SameSite=Lax/Strict/None`, `HttpOnly`, host-only cookies, and the `__Host-` prefix help; never treat them as a CSRF replacement.
5. Use Servlet Spring Security `HttpSecurity`, Spring Boot cookie configuration, and safe form-login success behavior.
6. Use Reactive `ServerHttpSecurity`, `WebSession`/`CookieWebSessionIdResolver`, or appropriate Spring Boot Reactive cookie settings.
7. Choose either the **edge** or the **application** as the owner of HTTPS redirects/HSTS, avoiding duplicate headers, wrong external schemes, host spoofing, and redirect loops.
8. Test fresh vs. HSTS-primed browsers, cookies per network request, `Location` at every 3xx hop, TLS/forwarded metadata, and CSRF/CORS scenarios.
9. Build a test matrix covering HTTP first visit, host/domain/path/port, OAuth callbacks, CDN, and logout.
10. Diagnose using observed evidence instead of disabling one security layer to mask a bug in another.

## 2. Three mechanisms answering three different questions

| Mechanism | What does the browser/server ask? | Inputs | Primary effect | What it cannot do |
| --- | --- | --- | --- | --- |
| **HSTS** | "Must HTTP URLs to this hostname use HTTPS?" | Browser HSTS store, HTTPS `Strict-Transport-Security` | Upgrades HTTP URLs to HTTPS **before network** once policy is known | Does not issue TLS certificates; does not alter cookie attributes; does not validate redirect targets |
| **Cookie `Secure`** | "May this cookie be sent over the current request transport?" | Cookie attributes, request URL, domain/path rules | Restricts cookie transmission to secure transport per user-agent rules | Does not force documents to use HTTPS; does not protect HTTP HTML; does not restrict redirect domains |
| **Redirect `Location`** | "Which URL is the 3xx response telling the client to navigate to?" | Status 301/302/303/307/308, `Location`, client policies | Initiates a new request to the target URL if the client follows | Original HTTP response lacks integrity; does not verify the destination is trusted |
| **TLS certificate** | "Does the connected endpoint have the right identity?" | TLS handshake, chain, SAN/hostname | Verifies the server and protects the TLS hop | Does not determine user permissions, cookie scope, or CSRF tokens |

These three policies protect **different stages within the same navigation**. They do not automatically configure one another.

### 2.1. Lifecycle diagram of a login flow

```mermaid
sequenceDiagram
    participant B as Browser
    participant E as HTTPS edge
    participant A as Spring Security
    B->>B: Check HSTS store for shop.example.com
    B->>E: TLS GET https://shop.example.com/login
    E->>A: Internal HTTP/TLS per topology
    A-->>E: Login page, security headers
    E-->>B: HTTPS response + STS
    B->>B: Update dynamic HSTS if valid
    B->>E: HTTPS POST /login + session/CSRF data
    E->>A: Authenticate request
    A-->>E: 303/302 Location: /account<br/>Set-Cookie: SESSION=...; Secure; HttpOnly; SameSite=Lax
    E-->>B: HTTPS 3xx + Set-Cookie + Location
    B->>B: Store cookie per attributes
    B->>B: Resolve Location against HTTPS public origin
    B->>E: HTTPS GET /account + cookie if matching
```

**Note on the diagram:** the text inside a single Mermaid arrow merely summarizes the response; in practice the status may be 302 rather than 303, and `Set-Cookie` may be issued before or after login depending on the session strategy. A single response can carry `Location`, `Set-Cookie`, and `Strict-Transport-Security` simultaneously, yet the three have independent semantics.

### 2.2. Three important browser states

```text
HSTS store:  hostname -> max-age/includeSubDomains, optional preload
Cookie jar:  name/value + Domain/Path/Secure/HttpOnly/SameSite/expiry
Navigation:  current URL + 3xx status/Location + redirect policy
```

- Deleting a session cookie **does not automatically delete** HSTS.
- An expired HSTS entry in the browser **does not automatically delete** cookies.
- `Set-Cookie` does not enroll a domain into the HSTS preload list.
- A `Location` switching hosts can prevent a host-only cookie from being **sent**, even when HSTS is active on both hosts.
- Seeing "HTTPS" in `Location` does not prove that the target domain belongs to your application.

## 3. HSTS: a per-hostname browser policy, not a cookie policy

A valid HTTPS response can include:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

HSTS-capable browsers remember the hostname that issued the policy for its dynamic lifetime. `includeSubDomains` extends HTTPS upgrading to descendants of that host as well.

### 3.1. Only learned from valid HTTPS

`Strict-Transport-Security` on an **HTTP response** is ignored by user agents for adding or removing HSTS. Why: an on-path HTTP attacker could forge the policy.

For example, an HTTP 308:

```http
HTTP/1.1 308 Permanent Redirect
Location: https://shop.example.com/
Strict-Transport-Security: max-age=31536000
```

If this response arrives over **HTTP**, the STS header is ignored for HSTS processing. The browser follows the 308 to HTTPS and only then learns STS from the **HTTPS response**.

### 3.2. First visit remains a weak spot

A fresh browser that has never visited `shop.example.com` and has no parent HSTS, preload, or HTTPS-first setting can send an initial HTTP request:

```mermaid
sequenceDiagram
    participant B as Fresh browser
    participant N as Untrusted network
    participant E as Server
    B->>N: GET http://shop.example.com/login
    Note over N: Initial HTTP request/redirect lacks TLS protection
    N->>E: HTTP GET if unmolested
    E-->>B: 301/308 Location https://shop.example.com/login
    B->>E: TLS HTTPS GET
    E-->>B: Valid HTTPS STS response
    Note over B: Next time HSTS can upgrade automatically
```

HTTP redirects help compatibility with legacy links **if the client actually receives the authentic response**. They do not eliminate first-visit downgrade/SSL stripping risks. The proactive solution is to distribute **HTTPS links, forms, and API URLs from the start**; preload or browser HTTPS-first modes are conditional supplementary defenses.

### 3.3. Host matching differs from cookie Domain matching

`https://shop.example.com` emitting HSTS `includeSubDomains` protects `cart.shop.example.com`, **not** `api.example.com`, because `api` is a sibling of `shop`. Conversely, `example.com` emitting `includeSubDomains` covers both `shop` and `api` **once the browser has learned the parent policy**.

HSTS is an HTTPS selection policy **per hostname**, not the cookie `Domain` attribute. A host-only cookie on `shop` is not sent to `api` merely because both use HSTS.

### 3.4. `max-age=0` is not logout

HTTPS `Strict-Transport-Security: max-age=0` can clear the **dynamic HSTS entry for that exact hostname** in the browser. It does not clear session cookies, log the user out, invalidate the server session, or disable a static preload entry shipped with the browser. If a parent has HSTS `includeSubDomains`, a child cannot escape the parent merely by emitting its own `0` entry.

### 3.5. HSTS can mask redirect bugs

If the server returns `Location: http://shop.example.com/account` while a browser **already has HSTS**, the HTTP URL can be upgraded to HTTPS before hitting the network, hiding the misconfiguration on a QA machine. A browser **without HSTS** or an API client lacking HSTS support can still send HTTP. Never treat "it works on my machine" as proof that redirects are safe.

## 4. Cookie `Secure`: scoped to request transport, not past visits

An illustrative session cookie:

```http
Set-Cookie: SESSION=<opaque-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax
```

`Secure` requires the cookie to be transmitted only over a **secure connection** per browser rules, subject to implementation exceptions/details for `localhost`. `HttpOnly` restricts JavaScript access via `document.cookie`. `SameSite` constrains cross-site contexts, and `Path`/`Domain` govern where the cookie is sent.

**There is no rule** stating "once HSTS is enabled, `Secure` is unnecessary." Fresh browsers or non-HSTS HTTP clients may lack HSTS; cookie `Secure` remains an independent constraint. <https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie>

### 4.1. `Secure` does not upgrade HTTP requests

A browser can open `http://shop.example.com/` on first visit and send an HTTP request **without the `Secure` cookie**. However, the returned HTTP HTML response can still be replaced by an attacker. Safer cookie transport does not make an **HTTP HTML page** trustworthy.

### 4.2. A `Secure` cookie can still be sent after a valid redirect

Suppose the browser holds a `SESSION; Secure` cookie for `shop`:

1. The user opens `http://shop.example.com/account`.
2. When the actual HTTP request is issued, the browser **does not send `SESSION` `Secure`** under standard rules.
3. The edge returns 308 to `https://shop.example.com/account`.
4. The browser issues a **new HTTPS request** and sends `SESSION` because scheme, domain, and path match.

Yet step (2) still exposes an initial HTTP request revealing the path/query and non-secret headers, and remains vulnerable to AitM tampering. `Secure` cookies only reduce the exposure of the session value—they do not protect the whole navigation.

### 4.3. When an HTTP redirect drops the cookie

If an HTTPS login response on page A redirects to **HTTP** page B on the same or another host, the `Secure` cookie **will not be sent** to the HTTP URL. The user hits a login loop, returns to sign-in, or gets 401. Fix the **`Location` target to HTTPS**—do not remove `Secure` to "fix sessions."

### 4.4. Cookie `Secure` does not imply end-to-end HTTPS

When the browser sends a `Secure` cookie over HTTPS to a CDN, the CDN decrypts the request. The CDN might then forward the cookie in plaintext over HTTP to the backend. `Secure` governs browser transmission on **browser→edge**, not encryption on the proxy→app hop. If your threat model requires it, use TLS/mTLS or network isolation on the upstream hop.

### 4.5. HSTS does not grant or repair cookie attributes

Even in a browser with a static HSTS preload entry, the response:

```http
Set-Cookie: SESSION=abc; Path=/; HttpOnly
```

still sets a **non-`Secure`** cookie. HSTS may steer browser navigations to HTTPS, yet the cookie itself still lacks the attribute; QA must inspect cookies independently and enforce `Secure`.

## 5. `HttpOnly`, `SameSite`, `Domain`, `Path`: "`Secure`" alone is not enough

`Secure` only addresses transport constraints. The remaining attributes mitigate different risks.

| Attribute | Meaning | Commonly confused with |
| --- | --- | --- |
| `Secure` | Restricts sending cookie over insecure transport | HSTS |
| `HttpOnly` | Reduces ability of JavaScript to read value via `document.cookie` | Full CSP/XSS defense |
| `SameSite=Strict` | Strongly restricts cookies in cross-site contexts | "Safe for every OAuth callback" |
| `SameSite=Lax` | Allows many same-site requests and certain safe cross-site top-level navigations | CSRF token replacement |
| `SameSite=None; Secure` | Allows cookie in valid cross-site contexts; `Secure` required by modern browsers | Wildcard CORS or bypassing browser anti-tracking |
| `Domain` | Domain-match scope: cookie is host-only if omitted | HSTS `includeSubDomains` |
| `Path` | Limits paths where cookie is sent; not a strong security isolation boundary | Spring Security path matcher |
| `Max-Age`/`Expires` | Cookie lifetime | HSTS `max-age` |
| `Partitioned` (when used) | Partitions cookies by top-level site per browser support | CORS or tenant authorization |

### 5.1. Same-site is not same-origin

`https://shop.example.com` and `https://api.example.com` are **cross-origin** (different hostnames), yet generally **same-site** if they share a registrable domain and scheme under schemeful SameSite rules.

Consequences:

- `SameSite` does not allow JavaScript to read cross-origin API responses. Proper CORS is still needed.
- A `SameSite=Lax` cookie may be sent on same-site cross-origin requests if domain/path/transport matching and browser fetch/credentials conditions permit.
- An untrusted subdomain can be **same-site** with the main application, so `SameSite` **cannot replace CSRF tokens** and host-only cookies in all scenarios.
- Moving from HTTP to HTTPS can change schemeful same-site classification; test real browser flows.

### 5.2. Host-only cookies are safer than a broad `Domain` when session sharing is unneeded

Setting a cookie without `Domain`:

```http
Set-Cookie: SESSION=<opaque>; Path=/; Secure; HttpOnly; SameSite=Lax
```

When issued by `shop.example.com`, the cookie is scoped to that exact hostname under browser host-only rules; it is not sent to `api.example.com` or `tenant-a.example.com`.

By contrast:

```http
Set-Cookie: SESSION=<opaque>; Domain=example.com; Path=/; Secure; HttpOnly; SameSite=Lax
```

matches all hosts under `example.com`. That widens exposure to cookie collisions/tossing and unintended sharing across vendor, tenant, or delegated subdomains. **Do not** set `Domain=example.com` just because `example.com` has HSTS `includeSubDomains`.

### 5.3. The `__Host-` prefix for host-only sessions

In browsers supporting cookie prefixes, a cookie like:

```http
Set-Cookie: __Host-SESSION=<opaque>; Path=/; Secure; HttpOnly; SameSite=Lax
```

must satisfy: `Secure`, `Path=/`, **no `Domain`**, and must be set in a valid HTTPS context per browser rules. The prefix helps block certain cookie-scoping misconfigurations.

`__Secure-` requires `Secure` but does not enforce host-only/`Path=/` like `__Host-`. Prefixes do not replace session rotation/invalidation and do not stop an XSS payload from acting as the user within the origin.

### 5.4. `SameSite=None` in SSO/iframes

When an embedded app or cross-site flow legitimately needs cookies, `SameSite=None; Secure` may be necessary but not sufficient. Browsers enforce varying third-party cookie, partitioning, and anti-tracking policies; design and test the flow rather than defaulting every cookie to `SameSite=None`.

### 5.5. Cookies are not an authorization boundary

Sending a valid cookie to a route does not prove the user is authorized for that resource. Spring Security authentication identifies the principal; authorization at the route, service, and tenant layers must stop IDOR. HTTPS plus `Secure` cookies cannot replace ACLs.

## 6. Redirect `Location`: the target URL is security-sensitive data

A common redirect response:

```http
HTTP/1.1 302 Found
Location: /account
Set-Cookie: SESSION=<opaque>; Path=/; Secure; HttpOnly; SameSite=Lax
```

`Location` tells the client where to navigate. It can be a relative URI reference or an absolute URI per HTTP semantics. The client decides how to follow it based on context, method, and redirect policy.

### 6.1. Relative redirects reduce scheme/host mistakes

`Location: /account` is resolved by the browser relative to the current origin. If the response came from `https://shop.example.com/login`, the target is `https://shop.example.com/account`.

Advantage: the app does not need to know the external host/port for simple internal navigation, reducing the chance of returning `http://internal:8080` behind TLS offload.

**Limitations:** relative targets do not automatically validate paths, replace authorization, or prevent abuse if user input controls the path or encoding is mishandled. If deriving a relative target from input, still validate it.

### 6.2. Absolute redirects require a canonical public HTTPS URL

```http
HTTP/1.1 303 See Other
Location: https://shop.example.com/account
```

Use an absolute URL when a specific host/port is required (OIDC callbacks/links/cross-origin flows), sourced from **trusted configuration or an allowlist**—never assembled from arbitrary client-supplied `Host` or `X-Forwarded-Host` headers.

### 6.3. Wrong HTTP scheme in redirects causes downgrades or loops

```http
HTTP/1.1 302 Found
Location: http://shop.example.com/account
```

If the browser has learned HSTS for `shop`, it may upgrade the target to HTTPS and hide the bug. A fresh client or non-HSTS library may issue an HTTP request instead. If the `Secure` cookie is withheld over HTTP, the user loses the session or bounces back to login. **Never weaken cookies or HSTS to work around a broken `Location`.**

### 6.4. Wrong hostname prevents host-only cookies from being sent

`https://shop.example.com/login` sets a host-only cookie, then returns:

```http
HTTP/1.1 302 Found
Location: https://www.example.com/account
```

Even though both use HTTPS with valid certificates, **shop**'s cookie is not sent to **www**. If SSO needs to cross hosts, use an authorization code/state exchange flow with per-origin sessions instead of broadening the cookie `Domain` across the apex.

### 6.5. Open redirects: HTTPS does not imply a trusted destination

```text
https://shop.example.com/login?next=https://attacker.example.net/phishing
```

If the server copies `next` straight into `Location`, users can be sent off the trusted site to a phishing origin. That external target may have its own valid HTTPS certificate: `shop`'s HSTS/TLS **does not block** navigation there.

Proper design:

- Prefer **relative same-origin paths** from a fixed set of allowed routes.
- If external redirects are unavoidable (payment providers/OIDC), enforce an **exact allowlist** of scheme, host, and registered port/path—never simple string suffix checks.
- Reject `javascript:`, `data:`, protocol-relative `//evil.example`, URL userinfo/encoding tricks, backslashes, and control characters depending on parser behavior.
- Normalize/canonicalize **consistently** and inspect the parsed URI components—never `startsWith("https://shop.example.com")`.
- Never embed tokens, session IDs, or OAuth codes in query parameters sent to untrusted URLs.
- Never redirect all authentication errors blindly to a client-supplied `next` parameter.

## 7. Distinguishing HTTP status 301, 302, 303, 307, and 308 in login/payment flows

| Code | Typical meaning | Method/body when followed | Notes |
| --- | --- | --- | --- |
| `301 Moved Permanently` | Permanent redirect | Historical clients may change POST to GET | Cache/SEO and permanent semantics; do not use casually for login |
| `302 Found` | Temporary redirect | Some clients rewrite POST to GET | Common after form login depending on framework |
| `303 See Other` | Retrieve result via GET (especially POST→GET) | POST→GET by specification | Ideal for Post/Redirect/Get after successful form submission |
| `307 Temporary Redirect` | Temporary redirect preserving method | Preserves method/body | Cannot "rescue" secret-bearing POSTs already sent over HTTP |
| `308 Permanent Redirect` | Permanent redirect preserving method | Preserves method/body | Watch out for caches, client compatibility, and unsafe methods |

### 7.1. POSTing credentials over HTTP

If a client already sent:

```http
POST /login HTTP/1.1
Host: shop.example.com
Content-Type: application/x-www-form-urlencoded

username=alice&password=<redacted>
```

over **HTTP**, that request may already have been observed before the server responded with 307/308. Redirecting to HTTPS afterward does not erase the exposure. Design rule: forms, actions, and API clients **must always POST directly to HTTPS**; HTTP ingress must not accept secret-bearing unsafe requests.

### 7.2. Post/Redirect/Get does not replace authorization

After handling `POST /checkout`, the server may return `303 Location: /orders/42`, and the browser GETs the result page. Yet `GET /orders/42` must still check **which principal/tenant owns that order**. Redirects govern navigation/method semantics only—they confer no permissions.

### 7.3. Browser redirect policies and API clients can differ

`fetch`, Java HTTP clients, OAuth libraries, and proxies differ in how they follow redirects, preserve headers or cookies, and rewrite methods. Do not rely on implicit behavior for credential-bearing APIs; test every supported client.

### 7.4. Permanent redirect caches can prolong bugs

An erroneous `301` or `308` pointing to HTTP or an internal host can be cached by clients and intermediaries. Even after fixing the server, some clients follow the cached redirect depending on cache semantics. During login/payment rollouts, pick redirect status codes deliberately and inspect caching/freshness headers—changing server config alone may not immediately fix every client.

## 8. Hostname tree: HSTS scope, cookie scope, and `Location` targets

```mermaid
flowchart TD
    ROOT["example.com\nHSTS includeSubDomains if browser learned it"] --> SHOP["shop.example.com\nhost-only SESSION"]
    ROOT --> API["api.example.com\nJWT/bearer or API session"]
    ROOT --> AUTH["auth.example.com\nOIDC/SSO"]
    ROOT --> TENANT["tenant-a.example.com\nmust not share SESSION casually"]
    SHOP --> CART["cart.shop.example.com\ncovered by shop's HSTS"]
    OUT["pay.partner.example.net\noutside example.com tree"] -. "Not covered by example.com HSTS" .- ROOT
```

### 8.1. Comparing four scenarios

| Action | HSTS impact | Cookie sent? | Redirect requirement |
| --- | --- | --- | --- |
| `http://shop.example.com/cart` after learning `shop` HSTS | Upgraded to HTTPS | `Secure` host-only `shop` cookie can be sent over HTTPS | No server HTTP 3xx needed once browser upgrades |
| `http://api.example.com` when only `shop` has HSTS | Not upgraded by `shop` policy | `shop` host-only cookie not sent | API links must be HTTPS; never rely on HTTP redirects |
| `shop` login `302 /account` | Keeps existing HTTPS hostname/scheme | `shop` cookie sent if Domain/Path/Secure/SameSite match | Internal relative `Location` is safer |
| `shop` `302 https://auth.example.com` | Per-host HSTS may apply | `shop` host-only cookie not sent to `auth` | Requires SSO/OIDC flow and separate session/cookie |
| `shop` `302 https://pay.partner.example.net` | `example.com` HSTS does not cover partner | `shop` host-only cookie not sent | External allowlist, signed state, and valid callback |
| Apex `example.com` HSTS `includeSubDomains` | Once browser learns parent, descendants upgrade | Does not broaden cookie scope | Still must protect every redirect target and host |

### 8.2. Do not infer cookie or HSTS scope from a wildcard certificate

A `*.example.com` certificate handles TLS hostname verification for matching single-level hosts; it **does not** widen cookie `Domain` or establish HSTS state. Deep children like `a.b.example.com` still need matching certificates even when the browser enforces parent HSTS `includeSubDomains`.

### 8.3. Tenant subdomains make broad cookie Domains more dangerous

Many multi-tenant platforms issue `tenant-X.example.com`. If `admin.example.com` sets session cookies with `Domain=example.com`, tenant-controlled subdomains can enter the cookie attack surface depending on browser/provider controls. Prefer host-only cookies, separate trust domains, and enforce backend tenant isolation.

## 9. HSTS, `Secure` cookies, and first visit: behavior matrix

| Browser state | Initial URL | `Secure` cookie for host | Behavior / limitation |
| --- | --- | --- | --- |
| No HSTS/preload/HTTPS-first | `http://shop.example.com` | Withheld on plaintext HTTP per rules | Initial HTTP request still vulnerable to AitM |
| No HSTS | `https://shop.example.com` | Sent if matching | TLS protects directly; browser learns HSTS if valid HTTPS STS is present |
| Learned `shop` HSTS | `http://shop.example.com` | Sent after browser upgrades to HTTPS | No initial HTTP request emitted due to HSTS host match |
| Learned only `api` HSTS | `http://shop.example.com` | Not upgraded by `api` policy | Must use direct HTTPS links or `shop`'s own HSTS |
| Parent `example.com` `include` learned | `http://shop.example.com` | Cookie sent after browser upgrades to HTTPS | Child TLS/certificate must be valid |
| Browser has static parent preload | First-visit child HTTP URL | Sent over HTTPS after client upgrade | Requires no prior visit to child or parent |
| Client without HSTS support | HTTP URL | `Secure` cookie still withheld over HTTP | Direct HTTPS URLs and strict TLS clients required |
| Redirect from HTTPS back to HTTP | `Location: http://shop...` | `Secure` cookie withheld on HTTP if client does not upgrade | Session loss / downgrade |
| Redirect to unrelated HTTPS host | `Location: https://other...` | `shop` host-only cookie not sent | Open redirect / phishing still possible |

### 9.1. Browser HSTS state is independent of the cookie jar

In testing, a profile that has received STS differs from one that has never visited the host. A logged-out browser may retain HSTS; a cookie set by the app does not prove HSTS was learned. Measure **three separate layers**: the HSTS store, cookie acceptance/transmission behavior, and the redirect chain.

### 9.2. HSTS upgrades HTTP URLs without fixing the source code's scheme

If the app puts `http://shop.example.com/account` in an email, an HSTS-primed browser can upgrade it. However, email clients, link previewers, bots, and HTTP libraries may not enforce HSTS like a browser; as a rule, **emit HTTPS URLs at the source** rather than relying on HSTS to mask bad URL generation.

## 10. HSTS preload: strengthens first visits, does not replace `Secure`/`Location`

An HTTPS response:

```http
Strict-Transport-Security: max-age=63072000; includeSubDomains; preload
```

does not automatically place a domain into static browser preload lists. Eligibility criteria must be met, the domain owner must submit it, and it must be accepted and shipped in browser releases. [hstspreload.org](https://hstspreload.org/) advises careful evaluation because preloading and removal are very slow and every descendant must serve HTTPS.

Even when a browser ships a static preload entry:

- A cookie lacking `Secure` **still lacks that attribute**.
- `Location: https://attacker.example.net` still redirects to the attacker's domain.
- `Location: /account` still requires authorization.
- `Domain=example.com` still gives the cookie broad scope if the server sets it.
- The app must still set `SameSite`, CSRF, CORS, and CSP per its threat model.
- TLS/PKI security and certificate renewal remain mandatory for every HTTPS hostname.
- `max-age=0` over HTTPS does not immediately remove a static preload entry, nor does it clear cookies.

## 11. Terminating HTTPS at a reverse proxy: where coordination breaks most often

Production topology:

```mermaid
flowchart LR
    B["Browser\nhttps://shop.example.com"] -->|"TLS #1"| EDGE["CDN/WAF/Nginx\nTerminate TLS"]
    EDGE -->|"private HTTP :8080\nor verified TLS #2"| APP["Spring MVC / WebFlux"]
    APP --> SEC["Spring Security\nHSTS, redirect, session"]
    APP --> DATA["DB / Redis session store"]
```

If the edge forwards internal HTTP, a Servlet backend may observe:

```text
request.isSecure()      = false
request.getScheme()     = "http"
request.getServerName() = "shop-internal"
request.getServerPort() = 8080
```

even though the **browser** is at `https://shop.example.com`. Consequences follow:

1. `HstsHeaderWriter` skips STS by default because the request is not seen as secure.
2. Scheme-dependent session cookie logic may omit `Secure`.
3. Redirect builders emit `Location: http://shop-internal:8080/...`.
4. `redirectToHttps` treats public HTTPS as HTTP and can loop redirects.
5. OAuth callback URLs use the wrong scheme/host/port; the IdP rejects them.
6. CORS origin checks may compare against the wrong scheme/host if derived from internal URLs.

### 11.1. Choose an explicit owner for HSTS and HTTPS redirects

**A — Edge owns it:** the edge terminates public TLS, returns HTTP→HTTPS redirects on port 80, and emits STS on public HTTPS responses; the app may not need its own HSTS writer. The app still needs the right public base URL, `Secure` cookies, and callback handling.

**B — App owns it:** requires trusted forwarded metadata processed before Spring Security, or the app directly terminating HTTPS. The edge must not emit duplicate or conflicting STS headers. If the edge generates 502s without reaching the app, the edge must decide its own STS/error header policy.

**C — TLS bridging:** the edge terminates TLS #1 and establishes TLS #2 to the backend. The app sees secure transport for hop #2, yet external host/port/prefix may still differ from internal; canonical public URLs or trusted forwarding are still needed when building `Location`.

### 11.2. Never trust raw `Forwarded`/`X-Forwarded-*` from clients

```http
Forwarded: for=198.51.100.5;proto=https;host=shop.example.com
X-Forwarded-Proto: https
X-Forwarded-Host: shop.example.com
X-Forwarded-Port: 443
X-Forwarded-Prefix: /store
```

These are merely HTTP metadata. Trust them only when:

- The public proxy **strips/overwrites** forwarded headers sent by Internet clients.
- The app backend **is unreachable directly** from the Internet or clients outside trusted proxies.
- The proxy derives the external HTTPS scheme from real TLS termination, not from raw headers.
- Hostnames are validated/allowlisted and attackers cannot control `X-Forwarded-Host`.
- Only one strategy matching your version parses forwarding between the native web server and framework.
- Logs and tests prove spoofed headers cannot trigger open redirects or bypasses.

Spring Boot 3.x commonly uses `server.forward-headers-strategy: framework`; newer Boot versions may use a different property name. Check the exact configuration metadata of your dependency version rather than copying properties blindly.

### 11.3. Relative `Location` reduces scheme dependency but does not solve everything

When the app returns `Location: /account`, a browser receiving the redirect from an HTTPS edge resolves it against the public HTTPS host, even if the app saw internal HTTP. This is usually good for internal redirects, yet external OAuth callbacks and signed links still require a configured public canonical URL, and cookies still need `Secure`.

### 11.4. Public TLS does not prove the backend hop uses TLS

A `Secure` cookie travels from the browser over TLS #1 and is decrypted by the edge; if edge→app uses HTTP, that hop requires network isolation or TLS/mTLS per your threat model. Never call the path end-to-end encrypted if a plaintext hop exists.

## 12. Spring Security Servlet: HTTPS redirects, HSTS, authentication, and sessions

A `SecurityFilterChain` illustrating an app-owned policy. Use this only if the app terminates TLS directly or already receives a **trusted external scheme**. If the edge owns redirects/HSTS, adjust those two features to prevent conflicts.

```java
package example.security;

import static org.springframework.security.config.Customizer.withDefaults;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ServletTransportAndSessionSecurity {

    @Bean
    SecurityFilterChain appSecurity(HttpSecurity http) throws Exception {
        return http
            .redirectToHttps(withDefaults())
            .headers(headers -> headers
                .httpStrictTransportSecurity(hsts -> hsts
                    .maxAgeInSeconds(86400)
                    .includeSubDomains(false)
                    .preload(false)
                )
            )
            .csrf(withDefaults())
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login", "/health").permitAll()
                .anyRequest().authenticated()
            )
            .formLogin(withDefaults())
            .logout(withDefaults())
            .build();
    }
}
```

### 12.1. What protections does this configuration provide?

- `redirectToHttps(...)`: server-side redirect for requests the app sees as HTTP, **provided listeners, port mappings, or proxy topology support it**.
- HSTS writer: adds `Strict-Transport-Security` to requests seen as secure that pass through the chain.
- `csrf(...)`: retains CSRF defense for cookie-session form requests by default/design.
- `formLogin(...)`: enables authentication flow; exact `302 Location` and session strategy depend on framework configuration.
- `authorizeHttpRequests(...)`: still enforces authentication on remaining routes, while object-level ACLs belong at the service layer.

**Warning:** `redirectToHttps` does not create a TLS listener, and **cannot** protect the initial HTTP request already sent over the wire. Older Spring Security versions used `requiresChannel(...requiresSecure())`; verify the DSL against your active dependency version.

### 12.2. When the edge owns redirects/HSTS

In the app's `SecurityFilterChain`, prevent duplicate HSTS:

```java
.headers(headers -> headers
    .httpStrictTransportSecurity(hsts -> hsts.disable())
)
```

and **do not enable app HTTPS redirects** in an environment that always receives internal HTTP from a trusted edge unless external scheme restoration is active. Disable only the HSTS writer when the edge reliably emits STS on public HTTPS responses; **never disable all security headers or CSRF**.

### 12.3. By default the writer does not emit HSTS on HTTP requests

`HstsHeaderWriter` checks `HttpServletRequest.isSecure()` by default. Never force `requestMatcher(req -> true)` just to see an STS header over HTTP: browsers ignore HSTS over HTTP and security does not improve.

### 12.4. `permitAll` vs. `ignoring`

`permitAll()` still runs the `SecurityFilterChain` and header writers, whereas `web.ignoring()` or unmatched routes can skip security headers. If the app owns STS for a hostname, verify static and error paths include the expected header; if the edge owns it, test the final public responses.

## 13. Spring Boot Servlet: configuring `Secure` cookies explicitly

When using servlet session cookies, Spring Boot supports version-appropriate properties:

```yaml
server:
  servlet:
    session:
      cookie:
        secure: true
        http-only: true
        same-site: lax
        path: /
```

The default cookie name in a servlet container is typically `JSESSIONID`, though Spring Session can change it. **Inspect the actual `Set-Cookie` header**, since other session libraries or custom cookie writers may produce different cookies.

### 13.1. `Secure` should not rely solely on backend `isSecure()`

Behind TLS offload, the container may view requests as internal HTTP. Setting `secure: true` ensures container-managed session cookies consistently include `Secure` when the public app is HTTPS-only.

Ensure at the same time:

- The public TLS endpoint genuinely serves HTTPS.
- No public HTTP login route establishes an insecure session.
- Canonical URLs and callbacks use HTTPS.
- HSTS ownership is consistent.
- The proxy sanitizes forwarded headers.
- The backend port cannot be bypassed publicly.

### 13.2. Application-created cookies must set their own attributes

`server.servlet.session.cookie.secure` applies to the **session cookie** managed by the container or auto-configured session manager; it does not automatically update every `ResponseCookie` or `Set-Cookie` written by application code.

Example of a temporary non-session cookie in Servlet:

```java
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseCookie;

void addShortLivedPreferenceCookie(HttpServletResponse response) {
    ResponseCookie cookie = ResponseCookie.from("PREF", "compact")
        .secure(true)
        .httpOnly(true)
        .sameSite("Lax")
        .path("/")
        .maxAge(java.time.Duration.ofMinutes(15))
        .build();

    response.addHeader(HttpHeaders.SET_COOKIE, cookie.toString());
}
```

This is **not** an example of issuing a session ID. Login sessions should be managed by Spring Security/the session store with random IDs and proper rotation/invalidation. Never put secrets into example cookie values.

### 13.3. Should you set `Domain=example.com` to fix login across subdomains?

Not by default. If login on `shop` redirects to `auth`, keeping `shop`'s host-only cookie from going to `auth` is **proper isolation**. For SSO, use an OIDC/code flow to establish separate per-host sessions rather than exposing all session cookies to the parent domain. Broaden cookie `Domain` only after evaluating subdomain ownership, CSRF, and cookie tossing risks.

### 13.4. Cookie prefixes with Spring Session

If you want `__Host-SESSION`, guarantee **no `Domain`**, `Path=/`, and `Secure`; cookie name, path, and `CookieSerializer`/session resolver settings must align. Servlet and Spring Session provide `DefaultCookieSerializer` or version-specific settings; do not assume container cookie properties automatically cover every Spring Session cookie.

## 14. Reactive WebFlux: HSTS, HTTPS redirects, and `WebSession` cookies

In WebFlux, use `ServerHttpSecurity` and `SecurityWebFilterChain`—never copy `HttpSecurity` or Servlet `HstsHeaderWriter`.

```java
package example.security;

import java.time.Duration;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
class ReactiveTransportAndSessionSecurity {

    @Bean
    SecurityWebFilterChain apiSecurity(ServerHttpSecurity http) {
        return http
            .redirectToHttps(spec -> { })
            .headers(headers -> headers
                .hsts(hsts -> hsts
                    .maxAge(Duration.ofDays(1))
                    .includeSubdomains(false)
                    .preload(false)
                )
            )
            .authorizeExchange(auth -> auth
                .pathMatchers("/login", "/health").permitAll()
                .anyExchange().authenticated()
            )
            .build();
    }
}
```

`redirectToHttps(spec -> { })` applies the default redirect settings of the Reactive API in supporting versions; `redirectToHttps(Customizer.withDefaults())` may be used depending on version. WebFlux enables CSRF by default in standard setups, though specific flows should be tested; if an API uses bearer tokens without browser cookies, the threat model differs.

### 14.1. WebFlux cookie configuration

Current Spring Boot documentation provides `server.reactive.session.cookie.*` properties, including `secure`, `http-only`, `same-site`, `path`, and `name`. Example for supporting versions:

```yaml
server:
  reactive:
    session:
      cookie:
        secure: true
        http-only: true
        same-site: lax
        path: /
```

For projects using Reactive Spring Session, `CookieWebSessionIdResolver` can be customized to configure cookies:

```java
package example.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.server.session.CookieWebSessionIdResolver;
import org.springframework.web.server.session.WebSessionIdResolver;

@Configuration
class ReactiveSessionCookieConfig {

    @Bean
    WebSessionIdResolver webSessionIdResolver() {
        CookieWebSessionIdResolver resolver =
            new CookieWebSessionIdResolver();

        resolver.setCookieName("SESSION");
        resolver.addCookieInitializer(builder -> builder
            .path("/")
            .secure(true)
            .httpOnly(true)
            .sameSite("Lax"));

        return resolver;
    }
}
```

**Do not blindly combine both approaches**: depending on your stack and Boot/Spring Session version, a custom bean can alter or replace auto-configuration behavior. Pick the right resolver/session manager for your app and inspect `Set-Cookie` on real HTTPS responses.

### 14.2. Host-only cookies are usually the right default

In Reactive session configuration, omit cookie `Domain` unless cross-host session sharing is genuinely required. When naming the session `SESSION` without the `__Host-` prefix, still verify `Secure`/`HttpOnly`/`SameSite`. If using the prefix, enforce `Secure`, `Path=/`, and no `Domain`.

### 14.3. Reactive redirects can also get the external scheme wrong

When public HTTPS terminates at a proxy while `ServerWebExchange` sees internal HTTP, `ServerHttpSecurity.redirectToHttps` can loop or emit wrong URLs. Use a trusted `ForwardedHeaderTransformer`/version-appropriate container integration or delegate redirects to the edge—never disable `Secure` cookies because of this error.

### 14.4. Differences between Servlet and Reactive APIs

| Intent | Servlet | Reactive |
| --- | --- | --- |
| HTTPS/HSTS builder | `HttpSecurity` | `ServerHttpSecurity` |
| Chain | `SecurityFilterChain` | `SecurityWebFilterChain` |
| HSTS writer | `HstsHeaderWriter` | `StrictTransportSecurityServerHttpHeadersWriter` |
| Max age DSL | `maxAgeInSeconds(long)` | `maxAge(Duration)` |
| Include domains | `includeSubDomains(boolean)` | `includeSubdomains(boolean)` |
| HTTPS redirect | `redirectToHttps(...)` or older `requiresChannel(...)` | `redirectToHttps(...)` |
| Session | Servlet `HttpSession`/Spring Session | `WebSession`/Reactive Spring Session |
| Session cookie config | `server.servlet.session.cookie.*` | `server.reactive.session.cookie.*` (supported versions) |
| Test | `MockMvc` | `WebTestClient` |
| Trust metadata | Servlet `ForwardedHeaderFilter`/container | `ForwardedHeaderTransformer`/web server |
| Browser HSTS/cookie semantics | Handled by browser | Handled by browser, regardless of backend stack |

## 15. Form login redirects: never accept arbitrary user-supplied absolute `next` URLs

When a user visits a protected route, Spring Security can save the original request in `RequestCache` and return the user to the desired page after authentication via a success handler.

### 15.1. `SavedRequest` needs the right external host

When a reverse proxy makes the app see `http://internal:8080`, the saved request may capture an internal URL/port, leading to broken post-login redirects or loops. Trusted forwarding/canonical public URL setup and URL validation must occur before or within the success flow.

In Servlet apps, `DefaultSavedRequest` captures details from `HttpServletRequest` and exposes `getRedirectUrl()` to return to the original request. That URL reflects whatever request metadata the app received; if scheme/host/port was distorted by a proxy or spoofed, never assume the saved URL is automatically verified. See [DefaultSavedRequest Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/savedrequest/DefaultSavedRequest.html).

### 15.2. Never reflect unvalidated query parameters

Do not do this:

```java
// ANTI-PATTERN: next is taken straight from a client query parameter.
// response.sendRedirect(request.getParameter("next"));
```

`next` could be `https://attacker.example.net/`, `//attacker.example.net`, or tricky encoded/parsed URI forms. Use an allowlist of internal routes, or explicit config for a trusted external partner checking exact scheme, host, and port.

### 15.3. Example fixed-target success handler

A simple option when the application only sends users to one route after login:

```java
import org.springframework.security.web.authentication.SimpleUrlAuthenticationSuccessHandler;

@Bean
SimpleUrlAuthenticationSuccessHandler successHandler() {
    SimpleUrlAuthenticationSuccessHandler handler =
        new SimpleUrlAuthenticationSuccessHandler();

    handler.setDefaultTargetUrl("/account");
    handler.setAlwaysUseDefaultTargetUrl(true);
    return handler;
}
```

When attached via `formLogin(form -> form.successHandler(successHandler()))`, successful logins go to a fixed route instead of honoring arbitrary `next` parameters. This is a **UX trade-off**: it discards returning to the prior `SavedRequest`. Use it when the product has a fixed landing page.

### 15.4. When returning to the pre-login page is needed

Combine Spring Security's request cache/success handler with **validation** of the URL, host, and scheme built from trusted request metadata. Never mix unvalidated user-supplied return URLs into `SavedRequest`. If supporting multiple targets, maintain an internal allowlist, enforce authorization on the target path, parse/normalize consistently, and block redirect chains out to untrusted external hosts.

## 16. OIDC, OAuth, and SSO: valid redirects often cross hosts

A valid login flow often involves:

```mermaid
sequenceDiagram
    participant B as Browser
    participant APP as shop.example.com
    participant IDP as idp.partner.example.net
    B->>APP: HTTPS GET /login
    APP-->>B: 302 Location https://idp.partner.example.net/authorize?...
    B->>IDP: HTTPS GET /authorize + state
    IDP-->>B: 302 Location https://shop.example.com/login/oauth2/code/idp?...
    B->>APP: HTTPS callback
    APP->>APP: Verify state, authorization code, nonce, etc.
    APP-->>B: 302 Location /account, Secure session cookie
    B->>APP: HTTPS GET /account
```

### 16.1. Why isn't an external redirect automatically an open redirect?

An external redirect to a **configured and allowlisted IdP or payment provider** is a legitimate part of the protocol. What separates it from an open redirect is that **the destination is trusted and bound by protocol checks (state, nonce, redirect URI, code binding)** rather than building `Location` from arbitrary user input.

### 16.2. Redirect URIs must match exact IdP registrations

If the app receives internal HTTP and builds:

```text
redirect_uri=http://shop-internal:8080/login/oauth2/code/idp
```

the IdP will fail to match `https://shop.example.com/login/oauth2/code/idp`. You need an external URL with the correct scheme/host/port/prefix via trusted forwarding or canonical public URI settings. Never disable OAuth state or redirect URI validation to hide a proxy issue.

### 16.3. `SameSite` can affect cookie correlation

OAuth/OIDC callbacks typically involve cross-site top-level navigations. `SameSite=Strict` can prevent the browser from sending the session/correlation cookie, causing state validation to fail even when TLS and redirect URLs are valid. `SameSite=Lax` generally fits top-level GET callbacks, while other flows (`form_post`/iframes) may need a different strategy; do not default every cookie to `None`, and account for browser third-party cookie restrictions.

### 16.4. Never leak codes or state via external redirects

OAuth authorization codes and `state` values are protocol-sensitive data. Before generating `Location`, verify exact registered URIs, `state`, PKCE, and `nonce` per the protocol; never forward codes or tokens to untrusted hostnames via an open redirect.

### 16.5. Cross-origin logout needs its own policy

After logging out of `shop`, the IdP session may remain active; redirecting to the IdP end-session endpoint is protocol-specific. HSTS does not delete cookies, and `Secure` does not invalidate server sessions; logout must invalidate the local server session, clear appropriate cookies (matching `Domain`/`Path`), and execute the end-session protocol when required.

## 17. Sample Nginx: canonical HTTPS redirect, STS, and owned forwarding

Assume a single public hostname `shop.example.com`; Nginx terminates TLS and Spring Boot receives internal HTTP. The edge owns HTTP→HTTPS redirects and HSTS, while the app retains `Secure` session cookies, CSRF, and authorization.

```nginx
# Illustrative sample, not complete production TLS hardening.
server {
    listen 80;
    server_name shop.example.com;
    return 308 https://shop.example.com$request_uri;
}

server {
    listen 443 ssl;
    server_name shop.example.com;

    ssl_certificate     /run/secrets/tls/shop-fullchain.pem;
    ssl_certificate_key /run/secrets/tls/shop-privatekey.pem;

    add_header Strict-Transport-Security "max-age=86400" always;

    location / {
        proxy_pass http://127.0.0.1:8080;
        proxy_hide_header Strict-Transport-Security;

        proxy_set_header Host shop.example.com;
        proxy_set_header X-Forwarded-Host shop.example.com;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Port 443;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header Forwarded "";
    }
}
```

### 17.1. What this sample does not guarantee by itself

- Lacks complete TLS protocol/cipher hardening, HTTP/2, rate limiting, WAF, and certificate monitoring.
- `add_header ... always` obeys Nginx context/version inheritance rules; inspect final HTTPS responses.
- If a CDN sits in front, the CDN can emit 502s or serve cached responses bypassing Nginx.
- Backend `127.0.0.1` only fits co-located setups; across a network, ACL/NetworkPolicy/TLS is needed per threat model.
- If the upstream generates `Location: http://internal...`, Nginx might be tempted to rewrite it, yet **fixing the redirect source** and trusted scheme is far better than fragile header replacements.
- `X-Forwarded-For $remote_addr` captures Nginx's peer IP; behind a CDN that can be the CDN IP, requiring a separate trusted client-IP chain.
- A single-host config does not handle multi-tenant wildcard hostnames.
- `Set-Cookie` emitted by the app must include `Secure`/`HttpOnly`/`SameSite`; Nginx HSTS does not add them.
- A `return 308` line does not stop open redirect targets; login return URLs must be validated in the app.

### 17.2. Why avoid writing `return 308 https://$host$request_uri` blindly?

`$host` can originate from a client-supplied `Host` header in misconfigured vhost setups. If `Host` is unvalidated, the redirect can reflect an attacker domain. For a single public host, a fixed canonical hostname is safer and easier to verify. For multi-host apps, enforce a hostname allowlist or tenant registry.

### 17.3. HTTP 80 is not where STS is learned

The edge can send `Location` over HTTP 80, but browsers ignore HSTS headers received over HTTP. When the edge owns HSTS, verify that relevant **HTTPS 200/3xx/4xx/5xx** responses emit `Strict-Transport-Security` (per policy) so browsers learn and refresh it.

## 18. Preventing open redirects: an allowlist pattern safer than arbitrary URLs

An app redirects users after login using a `next` parameter. If the product only needs a few valid destinations, use **logical route keys** instead of accepting freeform URLs or paths.

### 18.1. Using a server-side route mapping table

```java
package example.security;

import java.util.Map;

final class SafeNavigationTargets {

    private static final Map<String, String> TARGETS = Map.of(
        "account", "/account",
        "orders",  "/orders",
        "cart",    "/cart"
    );

    private SafeNavigationTargets() {}

    static String resolve(String routeKey) {
        return TARGETS.getOrDefault(routeKey, "/account");
    }
}
```

For `next=orders`, the server returns `Location: /orders`. For `next=https://attacker.example.net`, the key misses and falls back to `/account`.

**Why does this work well?**

- Rejects arbitrarily encoded URLs and protocol-relative `//evil` paths.
- Never constructs destinations from untrusted `Host`/`X-Forwarded-Host` headers.
- Does not rely on fragile string-prefix checks vulnerable to hostname lookalikes.
- Destinations are always product-approved relative paths.
- Each target route still enforces its own authorization.

### 18.2. When external destinations are mandatory

A payment system may have to redirect to a payment provider or IdP. In that case:

1. Define providers in server-side configuration; never let clients supply arbitrary absolute base URLs.
2. Enforce **HTTPS** scheme and exact hostname/port matching an allowlist.
3. For dynamic paths or query strings, construct URIs with a proper encoding API rather than raw string concatenation.
4. For signed callbacks, verify `state`, `nonce`, signatures, and PKCE per protocol.
5. Never transmit the shop's session cookie to the provider (host-only cookies stay scoped away).
6. Confirm the full redirect chain never passes through HTTP or another open redirect step.
7. Never trust "domain ends with `example.com`" suffix checks lacking DNS label boundaries.
8. Never emit `Location: //provider...` when policy mandates explicit HTTPS and exact authority.

### 18.3. Never consider a redirect "safe" just because it is same-site

`https://tenant-a.example.com` and `https://admin.example.com` may be same-site under registrable domain rules while occupying separate trust boundaries. Redirecting from `admin` to a tenant-controlled host is not inherently trusted. Enforce origin/hostname allowlists based on ownership, not same-site status.

## 19. Inspect entire redirect chains, not only the final response

A login or checkout flow can span multiple 3xx responses:

```mermaid
flowchart LR
    A["HTTPS /login"] -->|"302 Location /account"| B["HTTPS /account"]
    B -->|"302 Location /checkout"| C["HTTPS /checkout"]
    C -->|"302 Location https://pay.partner.example.net/start"| D["HTTPS partner"]
    D -->|"303 Location https://shop.example.com/orders/42"| E["HTTPS /orders/42"]
```

At **every hop**, verify:

- The status code matches method/body semantics.
- `Location` is properly encoded, contains no CR/LF, and introduces no open redirect.
- The scheme is HTTPS or an internal relative reference resolving to HTTPS.
- Target hostname, port, and path are permitted and the TLS certificate is valid.
- Which cookies the browser sends on the **post-redirect request** per `Domain`/`Path`/`Secure`/`SameSite`.
- Whether the response creates or rotates session cookies and with which `Set-Cookie` attributes.
- That HSTS belongs to the HTTPS hostname returning **that response**; HSTS on `shop` does not protect a partner host outside its tree.
- That an erroneous permanent redirect is not cached and extending the bug.
- That OAuth `state`/PKCE/`nonce` remain intact and query secrets are not leaked across external hops.

### 19.1. Do not rely solely on `curl -L` to inspect the final response

`curl -L` follows redirects automatically, yet investigating `Set-Cookie` and `Location` hop-by-hop requires inspecting **the very first 3xx response**. Otherwise, "which hop set the cookie?" gets conflated with "why wasn't the cookie sent on the next hop?".

### 19.2. `Set-Cookie` can appear on redirect responses

A 302/303 response can emit `Set-Cookie` alongside `Location`. The browser processes the cookie per policy before following the redirect. Whether that cookie is sent to the destination depends on the target hostname, scheme, path, `SameSite`, and expiry—not merely because it was set prior to redirecting.

### 19.3. Never use redirects to transfer sessions across hosts

A host-only cookie on `auth.example.com` cannot be authoritatively copied to `shop.example.com` via a 302. Proper SSO uses protocol authentication, state/code exchange, and distinct local sessions. Broad domain-wide cookies turn tenant-controlled subdomains into an attack surface.

## 20. Servlet logout: HSTS does not clear sessions or cookies

Logout involves at minimum:

1. Invalidating the authenticated server-side session.
2. Clearing/expiring browser cookies (matching cookie name, `Domain`, and `Path`).
3. Clearing or revoking other authentication-related tokens/cookies if used.
4. Redirecting to an allowed public HTTPS endpoint.
5. Executing IdP end-session if OIDC SSO is in use.

HSTS plays no role in deleting cookies or sessions; it only upgrades an `http://` logout redirect to HTTPS once the policy has been learned.

### 20.1. Example Servlet logout configuration

```java
.logout(logout -> logout
    .logoutUrl("/logout")
    .logoutSuccessUrl("/login?logout")
    .invalidateHttpSession(true)
    .deleteCookies("JSESSIONID")
)
```

This example targets a Servlet app whose session cookie is `JSESSIONID`. If using Spring Session with `SESSION` or `__Host-SESSION`, update the name and verify cookie `Domain`/`Path`. Check Spring Security logout handling and CSRF rules (POST is typically required for logout when CSRF is enabled) in your project.

### 20.2. Why might `deleteCookies(...)` fail to clear a cookie?

Deleting a cookie requires matching name, `Domain`, and `Path` under browser rules. If created with `Path=/shop` and deleted with `Path=/`, the browser retains the old cookie; the same holds for host-only vs. `Domain` cookies. Do not try to fix this with HSTS `max-age=0`.

### 20.3. Logout redirects can become open redirects

If `logoutSuccessUrl` accepts `?post_logout_redirect_uri=...` without validating against a registry, attackers can turn logout into a phishing link. For OIDC end-session, `post_logout_redirect_uri` must obey exact allowlists and provider rules—never reflect raw query values.

### 20.4. Session fixation and cookie rotation

Upon authentication, ensure session fixation protection is enabled/verified so untrusted session IDs are never reused. Security evidence consists of session/token rotation, `Secure` attributes on new cookies, and server rejection of logged-out sessions—not whether the browser still keeps an HSTS entry.

## 21. CSRF: sending cookies over HTTPS does not prove user intent

A cookie-session app using `Secure`/`SameSite=Lax` can still receive unsafe requests from various contexts, including same-site cross-origin scenarios. CSRF protection verifies that a state-changing request was intentionally submitted by the user via the legitimate application.

### 21.1. Tests must verify state transitions

For instance:

- POST `/api/payments` from an authenticated user with a valid CSRF token and proper permissions → succeeds.
- POST with the same user/cookie but a missing or invalid token → rejected.
- POST with a valid token but an unauthorized user → rejected by authorization.
- After every negative test, database/payment state **remains unchanged**.

HSTS does not generate CSRF tokens, `Secure` does not prove user intent, and `Location: /success` does not guarantee the prior operation was authorized.

### 21.2. `SameSite` does not stop all same-site cross-origin requests

`https://evil-tenant.example.com` and `https://shop.example.com` can be same-site under schemeful rules despite having separate origins and trust boundaries. If a tenant-controlled host can serve HTML, some `SameSite` cookie restrictions will not block all cross-origin same-site requests. Keep CSRF tokens and origin checks per your threat model, and avoid broad `Domain` attributes.

### 21.3. Requests after post-login redirects need clear token lifecycles

When a user logs in, the session ID/token can rotate, and the CSRF token may also refresh depending on strategy. An SPA redirected to `/account` that immediately POSTs may get 403 if holding a stale token. Fix CSRF token refresh and cookie/session coordination—**never turn off CSRF or drop `Secure`** just to get a 200 on POST.

## 22. CORS: redirecting across two origins does not make them same-origin

An SPA at `https://portal.example.com` calling `https://api.example.com` is cross-origin because hostnames differ, even if:

- Both have HSTS.
- Both sit under parent `example.com`.
- Both share the same CDN or backend.
- A `Domain=example.com` cookie can reach both under browser rules.

### 22.1. Credentialed fetches need explicit allowlists

Frontend code may execute:

```javascript
fetch("https://api.example.com/account", {
  credentials: "include"
});
```

The API must configure CORS for exact allowed origins, methods, headers, and credentials. Never use `Access-Control-Allow-Origin: *` with credentialed CORS. A `SameSite=Lax` cookie may be sent on certain same-site cross-origin fetches if allowed by browser rules, while CORS governs **whether JS can read the response**.

### 22.2. CORS preflight and redirects

An `OPTIONS` preflight can be handled differently from real GET/POST requests by security chains, gateway redirects, or origin routing. Never fix preflight failures by disabling CSRF/CORS globally. Call direct HTTPS API URLs, allow preflight through the right chain, verify CDN rules, and avoid redirects on preflight/cross-origin API endpoints when unnecessary.

### 22.3. Redirecting API calls to login HTML causes confusing errors

When an SPA fetches `/api/account` unauthenticated and the backend responds with `302 /login`, browser `fetch` may follow to login HTML and fail in JS with CORS or content-type errors rather than receiving JSON 401. Separate the **browser navigation login contract** from the **API authentication failure contract**: return 401/403 as appropriate for APIs and let the SPA navigate users to a trusted login route.

`Secure` cookies and HSTS do not decide whether an API returns JSON 401 or HTML 302.

## 23. CSP and browser navigation policies remain a separate layer

CSP restricts scripts, frames, form submissions, and network endpoints per document origin. However:

- Document CSP does not replace HSTS before the browser loads the initial HTML document.
- HSTS does not block redirects to a phishing HTTPS domain.
- `form-action` in CSP (when used) restricts where forms submit; it is not a replacement for server-side redirect allowlists.
- The `navigate-to` CSP directive has evolving browser support/specification status and should not be relied on as the sole defense against open redirects.
- Output encoding, URL validation, and XSS defenses remain mandatory.

For SPAs with login forms and payment redirects, test CSP `form-action`, `connect-src`, and framing policies **on the public HTML response**, not only backend JSON APIs.

## 24. HTTP firewall and redirect URL parsing

A URL resembling an internal path can actually contain:

```text
//attacker.example.net
/%2f%2fattacker.example.net
/login/../admin
/callback;token=...
https://shop.example.com.attacker.invalid
https://shop.example.com@attacker.invalid
https:\attacker.invalid\path
```

Different URI parsers, browsers, proxies, servlet containers, and frameworks canonicalize these edge cases differently. Never accept arbitrary targets and check them with:

```java
// UNSAFE: an attacker hostname shares the legitimate host as a prefix.
if (next.startsWith("https://shop.example.com")) {
    response.sendRedirect(next);
}
```

### 24.1. Two URL parsers must stay aligned

Ingress may normalize percent-encoding or slashes differently from the backend. Spring Security Servlet provides `StrictHttpFirewall` (WebFlux has its own firewall/routing checks), yet a request URL firewall **does not automatically validate** user-supplied redirect parameters.

Safe design uses server-side allowlists of route keys or registered external providers, centralizing URI construction and encoding in one tested abstraction.

### 24.2. Host spoofing via forwarded metadata

If client-supplied `X-Forwarded-Host` is trusted, the app can emit redirects or password-reset links pointing to an attacker's host—even when `Location` is built using Spring helpers. Enforce trust at the edge: strip/overwrite headers, validate hostnames, and block direct backend access.

## 25. Testing strategy: separate three layers of evidence

To claim **HSTS + `Secure` cookies + redirect `Location`** are properly coordinated, collect evidence across all three layers:

### Layer A — Application / Java code

- Servlet `MockMvc` or reactive `WebTestClient` testing the HSTS writer and redirect behavior.
- Cookie builder/config tests verifying expected attributes.
- Redirect target validation tests for user input and saved requests.
- Positive and negative CSRF and authorization tests.

**Does not prove** public TLS, certificates, or edge forwarding.

### Layer B — Public HTTPS and proxy

- TLS certificate and hostname validation.
- Public `Set-Cookie`, `Location`, and `Strict-Transport-Security` across HTTPS 200/3xx/401/403/500/edge error responses.
- HTTP `:80` policy, HTTPS redirects, and absence of downgrades.
- Proxy header sanitization, canonical host enforcement, and trusted external scheme.
- No duplicate STS headers or cookies stripped of `Secure` by edge rewrites.

**Does not prove** browsers stored HSTS or transmitted cookies under browser policies.

### Layer C — Browser state and E2E

- Fresh browser profile vs. HSTS-learned/preloaded profile.
- Actual cookies stored, sent, or blocked by the browser (check DevTools rejection reasons where available).
- Whether redirect chains actually leave the origin or loop.
- OIDC cross-site state/callback and `SameSite` behavior.
- Zero HTTP requests carrying secrets.
- Login, logout, session rotation, CSRF, authorization, and cache regressions.

A test checking `Set-Cookie` in a raw response **does not** prove a browser will accept or send that cookie; checking `Location` **does not** prove the browser follows it and attaches the cookie.

## 26. Servlet HSTS unit test: verifying headers on secure requests

Use `HstsHeaderWriter` to isolate header writer behavior:

```java
package example.security;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.web.header.writers.HstsHeaderWriter;

class HstsSecureCookieCoordinationTest {

    @Test
    void secureRequestPublishesHstsPolicy() {
        HstsHeaderWriter writer = new HstsHeaderWriter();
        writer.setMaxAgeInSeconds(86400);
        writer.setIncludeSubDomains(false);
        writer.setPreload(false);

        var request = new MockHttpServletRequest("GET", "/health");
        request.setSecure(true);
        var response = new MockHttpServletResponse();

        writer.writeHeaders(request, response);

        assertThat(response.getHeader("Strict-Transport-Security"))
            .isEqualTo("max-age=86400");
    }

    @Test
    void httpRequestDoesNotPublishHstsByDefault() {
        HstsHeaderWriter writer = new HstsHeaderWriter();

        var request = new MockHttpServletRequest("GET", "/health");
        request.setSecure(false);
        var response = new MockHttpServletResponse();

        writer.writeHeaders(request, response);

        assertThat(response.getHeader("Strict-Transport-Security"))
            .isNull();
    }
}
```

**A PASS here proves** the Java writer emits or omits the header given mocked `isSecure()`. There is no TLS handshake, browser HSTS store, session cookie, or redirect target tested here.

### 26.1. Unit testing `Secure` cookie builders separately

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.http.ResponseCookie;

class CookieAttributeTest {

    @Test
    void secureCookieHasExpectedAttributes() {
        ResponseCookie cookie = ResponseCookie
            .from("__Host-PREF", "opaque")
            .secure(true)
            .httpOnly(true)
            .sameSite("Lax")
            .path("/")
            .build();

        assertThat(cookie.toString())
            .contains("Secure")
            .contains("HttpOnly")
            .contains("SameSite=Lax")
            .contains("Path=/")
            .doesNotContain("Domain=");
    }
}
```

This tests **builder output**, not browser cookie acceptance. Real session cookies are emitted by the session manager and must be verified on public HTTPS endpoints.

### 26.2. Why not assert `Set-Cookie` solely from MockMvc `getSession()`?

`MockMvc` does not run a full production Servlet container. Depending on how mocks/session managers work, `request.getSession()` may not produce a real `Set-Cookie: JSESSIONID` header following production lifecycles. To verify end-to-end cookies, run an embedded server with an HTTP client/browser possessing a cookie jar over real ports/TLS, or run integration tests wired with your full session stack.

## 27. MockMvc: testing HTTPS redirects and post-login target safety

Assume the app uses the `SecurityFilterChain` from Section 12 and has a `GET /health` endpoint returning 200:

```java
package example.security;

import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class TransportRedirectServletTest {

    @Autowired MockMvc mvc;

    @Test
    void httpsHealthContainsHsts() throws Exception {
        mvc.perform(get("/health").secure(true))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "Strict-Transport-Security",
                containsString("max-age=86400")));
    }

    @Test
    void httpHealthGetsRedirectIfApplicationOwnsIt()
            throws Exception {
        mvc.perform(get("/health").secure(false))
            .andExpect(status().is3xxRedirection())
            .andExpect(header().exists("Location"));
    }
}
```

### 27.1. Pitfalls of mocking 3xx status

Spring Security's `redirectToHttps` only returns 3xx when the app owns redirects and the request scheme, port mapper, and test fixture align. If Nginx owns HTTP redirects, MockMvc should not necessarily assert app-side HTTP redirects. Test the contract **matching your real architecture** rather than forcing two layers to own it simultaneously.

### 27.2. Negative tests for target allowlists

```java
import static org.assertj.core.api.Assertions.assertThat;
import org.junit.jupiter.api.Test;

class SafeNavigationTargetsTest {

    @Test
    void mapsTrustedRouteKeys() {
        assertThat(SafeNavigationTargets.resolve("orders"))
            .isEqualTo("/orders");
    }

    @Test
    void rejectsExternalAndAmbiguousTargetsByFallback() {
        assertThat(SafeNavigationTargets.resolve(
            "https://attacker.example.net"))
            .isEqualTo("/account");
        assertThat(SafeNavigationTargets.resolve("//attacker.example.net"))
            .isEqualTo("/account");
        assertThat(SafeNavigationTargets.resolve(
            "https://shop.example.com.attacker.net"))
            .isEqualTo("/account");
        assertThat(SafeNavigationTargets.resolve(null))
            .isEqualTo("/account");
    }
}
```

Follow this with an integration test verifying the login success handler actually uses `SafeNavigationTargets` inside application wiring and asserting the resulting `Location` header. Unit-testing the mapping class alone does not prove it is wired into Spring Security.

## 28. Reactive WebTestClient: headers, redirects, and cookies

A `WebTestClient` bound to a WebFlux app with `SecurityWebFilterChain` and route `GET /health`:

```java
@Test
void reactiveHttpsHasHsts() {
    webTestClient.get()
        .uri("https://api.example.com/health")
        .exchange()
        .expectStatus().isOk()
        .expectHeader()
        .valueEquals("Strict-Transport-Security", "max-age=86400");
}
```

An HTTP redirect test (only when the app owns redirects):

```java
@Test
void reactiveHttpRedirectsToHttps() {
    webTestClient.get()
        .uri("http://api.example.com/health")
        .exchange()
        .expectStatus().is3xxRedirection()
        .expectHeader().exists("Location");
}
```

With `WebTestClient` bound directly to the application, the URI scheme is only test metadata with no TLS handshake. To verify browser `Secure` cookies, use public HTTPS E2E tests or a real embedded server with a browser/cookie-capable HTTP client.

### 28.1. Testing Reactive `CookieWebSessionIdResolver` separately

Unit/slice tests should inspect the initializer configuration (or a `WebSession` exchange emitting `Set-Cookie`), without assuming browser acceptance. If the app uses a custom `WebSessionIdResolver`, confirm two beans/session strategies are not emitting conflicting cookies.

### 28.2. Cookie attributes on `302` responses must also be verified

A Reactive login flow can emit `302 Location` and `Set-Cookie` on the same response. The browser evaluates the cookie against `Domain`/`Path`/`Secure`/`SameSite` before following the redirect. Do not inspect only STS on the final 200 page.

## 29. HTTP/TLS tools: inspecting each response without leaking credentials

The sample commands target authorized hostnames you own or have permission to test. Use harmless GET routes; **never send passwords, session cookies, or bearer tokens over HTTP**.

### 29.1. Public HTTPS response and headers

```bash
curl -v -D - -o /dev/null \
  https://shop.example.com/health
```

Inspect TLS verification, hostname/cert, STS, `Cache-Control`, and `Location` on 3xx. Never use `-k` when declaring TLS valid.

### 29.2. Public HTTP redirect

```bash
curl -sS -D - -o /dev/null \
  http://shop.example.com/health
```

If HTTP `:80` redirects, verify `Location` points to the canonical HTTPS host. Never treat this as proof browsers already learned HSTS; a fresh client still sends the initial HTTP request unless HTTPS-first/preload applies.

### 29.3. Inspecting the first 3xx hop of a redirect

```bash
curl -sS -D - -o /dev/null \
  https://shop.example.com/safe-redirect-test
```

Omit `-L` in this step so you inspect `Location` and `Set-Cookie` on **the first redirect response**. Use a safe test endpoint rather than a live login flow.

### 29.4. Following a redirect chain with a harmless GET

```bash
curl -sS -L --max-redirs 8 -D - -o /dev/null \
  https://shop.example.com/safe-redirect-test
```

Do not run `curl -L` with credential-bearing requests without explicit rules on forwarding auth headers across hosts and method changes. `curl` does not simulate browser HSTS stores, full cookie jars, or `SameSite` policies out of the box.

### 29.5. TLS certificate and hostname

```bash
openssl s_client \
  -connect shop.example.com:443 \
  -servername shop.example.com \
  -verify_return_error \
  -verify_hostname shop.example.com
```

Verify the certificate chain and hostname; merely seeing TCP `CONNECTED` is insufficient. A valid certificate for `attacker.example.net` does not make the attacker's site a trusted redirect destination.

### 29.6. Seeing `Set-Cookie` in headers does not prove the browser saved it

`curl -D -` can print `Set-Cookie: ...`, yet `curl` does not enforce all browser `SameSite`, third-party cookie, or partitioning policies. Use browser DevTools Storage/Network and E2E cookie-jar tests to verify storage, transmission, and blocking.

## 30. Browser E2E: isolating faults across HSTS, `Secure` cookies, or `Location`

Use a team-managed lab hostname such as `shop-lab.example.net`—never change HSTS state on a production apex.

### 30.1. Prepare three profiles

- **P0 — Fresh:** a clean browser profile with no learned dynamic HSTS for the host or ancestors and no preload entry; record HTTPS-first settings.
- **P1 — Primed:** a profile that already received HSTS from an HTTPS response with `max-age=300` on the lab host.
- **P2 — Browser with distinct policies:** preload/HTTPS-first/enterprise policies; use only once the source of behavior is verified.

Never use an employee profile holding real cookies, and never log real session IDs or tokens into HTTP lab logs.

### 30.2. Scenario A: HTTPS link + `Secure` cookie

1. P0 opens `https://shop-lab.example.net/login` directly.
2. TLS cert validates cleanly.
3. App/edge returns a short STS header and session `Set-Cookie` per design.
4. DevTools confirms the cookie has `Secure`, `HttpOnly`, `SameSite`, `Path`, and host-only scope.
5. Browser submits the form over HTTPS and receives `Location: /account`.
6. The follow-up request goes over HTTPS and attaches the matching cookie.
7. Zero HTTP requests and zero external open redirects occur.

### 30.3. Scenario B: P0 opens an HTTP URL before learning HSTS

1. Test only a harmless GET URL `http://shop-lab.example.net/ping`.
2. Observe whether an HTTP request reaches the edge or whether browser HTTPS-first upgrades before the network.
3. If an HTTP request occurs, verify the 308/`Location` response; **send no credentials**.
4. After the valid HTTPS response, confirm the browser learns STS.
5. Do not treat an HTTP STS header as an HSTS source.
6. Repeat with P1 to confirm HSTS client-side upgrade.

### 30.4. Scenario C: HSTS masking a broken HTTP `Location`

1. In the lab, configure a test endpoint returning `302 Location: http://shop-lab.example.net/account` (test endpoint only).
2. Primed P1 upgrades the HTTP URL and makes no real HTTP request.
3. Fresh P0 or a non-HSTS client library behaves differently.
4. Fix the server so `Location` is generated directly as HTTPS or relative.
5. Never keep an HTTP `Location` simply because P1 succeeded.

### 30.5. Scenario D: Host-only cookie across host hops

1. Set a host-only cookie on `https://shop-lab.example.net`.
2. Redirect to `https://auth-lab.example.net` in an authorized test flow.
3. Verify `shop`'s cookie is **not** sent to `auth` just for sharing `example.net`.
4. `auth` creates its own session via proper protocol steps.
5. The HTTPS callback to `shop` validates `state`/`nonce` and establishes/resumes the right session.

### 30.6. Scenario E: `SameSite` and POST callbacks

1. Test an OIDC top-level GET callback with `SameSite=Lax` in an authorized environment.
2. If using `response_mode=form_post` or embedded iframes, check whether the browser sends cookies under current policy.
3. Never assume switching to `SameSite=None` is always safe; assess third-party cookie restrictions and your CSRF threat model.
4. Test `state`/`nonce` validation both with and without cookies present.

### 30.7. Scenario F: Logout then redirect

1. Browser is logged in with dynamic HSTS and a session cookie.
2. Submit logout using a valid method and CSRF token; server invalidates the session.
3. `Set-Cookie` clears matching name/`Domain`/`Path` if required by policy.
4. `Location` targets an HTTPS same-origin route or allowlisted IdP end-session URL.
5. Verify the browser can no longer use the old session.
6. The HSTS entry **may remain**—that is not a logout bug.

### 30.8. Scenario G: Forwarded/Host spoofing

1. Client sends `X-Forwarded-Proto: https` on a public HTTP lab request.
2. The edge processes real HTTP transport and prevents forged headers from bypassing redirects.
3. Client sends `X-Forwarded-Host: attacker.invalid` to an HTTPS lab endpoint.
4. Response `Location` and `Set-Cookie` domains do not contain the attacker host.
5. Direct backend port connections from outside the proxy trust boundary are rejected.
6. If any check fails, fix edge trust and canonical hostname validation—do not rely on HSTS.

## 31. Comprehensive test matrix

These cases are **proposed tests**, not executed results. To mark PASS, record browser/client/version, hostname, expected vs. observed headers/requests, and state changes.

| ID | Category | Condition | Expected evidence |
| --- | --- | --- | --- |
| HCR-01 | HSTS | HTTPS request with valid STS | Browser learns dynamic policy for exact host |
| HCR-02 | HSTS | HTTP response carrying STS | Browser ignores STS |
| HCR-03 | HSTS | Browser P0 HTTP URL | Possible HTTP first hop; record HTTPS-first settings |
| HCR-04 | HSTS | Browser P1 HTTP URL | HSTS upgrades to HTTPS before network |
| HCR-05 | HSTS | Learned parent with `includeSubDomains` | Child is HTTPS-only |
| HCR-06 | HSTS | Parent not yet learned | Child not automatically covered dynamically by parent |
| HCR-07 | HSTS | Child `max-age=0`, parent remains | Parent still forces child HTTPS |
| HCR-08 | HSTS | `preload` token present, unsubmitted | Do not assume static browser preload entry exists |
| HCR-09 | Cookie | `Secure` session over HTTPS | Browser accepts/sends over HTTPS |
| HCR-10 | Cookie | `Secure` cookie with non-HSTS HTTP URL | Not sent over plaintext HTTP |
| HCR-11 | Cookie | `Secure` cookie after HTTP→HTTPS redirect | Sent on destination HTTPS request if matching |
| HCR-12 | Cookie | Session missing `Secure` | Test flags attribute deficiency |
| HCR-13 | Cookie | Host-only cookie shop→auth | `shop` cookie withheld from `auth` |
| HCR-14 | Cookie | Cookie `Domain=example.com` | Broad scope reviewed and proven necessary |
| HCR-15 | Cookie | Cookie `__Host-SESSION` | `Secure`, `Path=/`, no `Domain` |
| HCR-16 | Cookie | Cookie `HttpOnly` | JS cannot read cookie via `document.cookie` |
| HCR-17 | Cookie | `SameSite=Lax` cross-site GET | Top-level callback behavior verified |
| HCR-18 | Cookie | `SameSite=Strict` cross-site callback | May drop session; behavior documented |
| HCR-19 | Cookie | `SameSite=None; Secure` | Browser policy behavior observed; third-party access not assumed |
| HCR-20 | Cookie | Non-matching cookie Path | Browser withholds cookie outside path |
| HCR-21 | Cookie | Cookie expiry vs. HSTS expiry | Two independent lifecycles |
| HCR-22 | Redirect | `Location: /account` from HTTPS | Resolves HTTPS same-origin |
| HCR-23 | Redirect | Canonical HTTPS absolute `Location` | Host/port/path accurate |
| HCR-24 | Redirect | `Location: http://shop.example.com` | Fails check; fix `Location` source |
| HCR-25 | Redirect | `Location` pointing to internal:8080 | Fails check; fix trusted scheme/canonical URL |
| HCR-26 | Redirect | User-supplied external `next` | Fallback/reject; no open redirect |
| HCR-27 | Redirect | Protocol-relative `//attacker` | Fallback/reject |
| HCR-28 | Redirect | Lookalike hostname | Rejected by allowlist |
| HCR-29 | Redirect | `https://trusted@attacker` | Rejected by URI parsing |
| HCR-30 | Redirect | 302 POST login | Method/Location per framework contract |
| HCR-31 | Redirect | 303 after successful POST | Result page GET still enforces authorization |
| HCR-32 | Redirect | 307/308 unsafe POST over HTTP | No secrets transmitted prior to TLS |
| HCR-33 | Redirect | 301/308 caching | Verified against stale wrong-target caching |
| HCR-34 | Redirect | Multi-hop redirect chain | Every hop's scheme/host/`Set-Cookie`/`Location` measured |
| HCR-35 | Servlet | Mock `secure(true)` | HSTS writer emits STS |
| HCR-36 | Servlet | Mock `secure(false)` | Default HSTS writer omits STS |
| HCR-37 | Servlet | App-owned `redirectToHttps` | 3xx on HTTP request |
| HCR-38 | Servlet | Edge-owned redirect | App avoids redirect loops |
| HCR-39 | Servlet | Boot servlet session cookie | `Secure`/`HttpOnly`/`SameSite` on public response |
| HCR-40 | Servlet | Custom `ResponseCookie` | Explicit attributes; does not rely on session properties |
| HCR-41 | Reactive | Secure WebFlux exchange | Reactive HSTS writer matches policy |
| HCR-42 | Reactive | Reactive HTTP redirect | 3xx matches owner policy |
| HCR-43 | Reactive | `CookieWebSessionIdResolver` | Accurate cookie attributes, no conflicts |
| HCR-44 | Proxy | Browser HTTPS→backend HTTP | External scheme/host accurate or edge-owned |
| HCR-45 | Proxy | Spoofed forwarded headers from client | Proxy overwrites/strips; no bypass |
| HCR-46 | Proxy | `X-Forwarded-Host` spoof | Attacker host never appears in `Location` |
| HCR-47 | Proxy | Exposed backend port | Network control rejects direct bypass |
| HCR-48 | Proxy | TLS-bridged upstream | Certificate/hostname verified |
| HCR-49 | CDN | Edge-generated 502 | HSTS and cookie/error handling match owner |
| HCR-50 | CSRF | POST without CSRF token | 403/denied; DB unchanged |
| HCR-51 | Authz | User B reads A's data | Denied even with valid HTTPS/cookie |
| HCR-52 | CORS | Portal cross-origin from API | Exact allowlist and credentials accurate |
| HCR-53 | CORS | Unauth API redirect to login HTML | Clean 401/403 API contract |
| HCR-54 | CSP | Public HTML route carries CSP | Script/form/connect rules enforced |
| HCR-55 | Firewall | Encoded/path anomaly | Cannot bypass handler/security chain |
| HCR-56 | Session | Login session rotation | Old ID rejected / new `Secure` cookie issued |
| HCR-57 | Session | Logout | Server invalidated + cookies deleted with matching path |
| HCR-58 | SSO | OIDC redirect URI | Exact HTTPS allowlist, state/PKCE verified |
| HCR-59 | SSO | POST callback with `Strict` cookie | Failure mode / strategy verified |
| HCR-60 | Cross-tenant | Domain-wide cookie scope | No cross-tenant trust or authorization leakage |
| HCR-61 | Cache | Private data CDN response | No cross-user/tenant cache sharing |
| HCR-62 | Logging | Redirects/queries/cookies | No PII/secrets/session tokens logged |
| HCR-63 | Multi-client | Browser vs. Java SDK redirects | HTTPS-only, no unexpected HTTP fallback |
| HCR-64 | State | Logout leaves HSTS active | Expected: independent browser stores |
| HCR-65 | First visit | Direct HTTPS link | TLS verifies immediately without prior learned HSTS |
| HCR-66 | Rollback | Adjust STS `max-age`/cookie/`Location` | Impact verified independently per layer |

### 31.1. Which "PASS" results are still insufficient?

- **HSTS unit test PASS** does not prove public certs, browser state, or STS on CDN errors.
- **`Set-Cookie` header test PASS** does not prove the browser stores or transmits cookies across redirects.
- **`Location` string test PASS** does not prove subsequent redirect hops won't send users to an attacker.
- **HTTPS 200 PASS** does not prove session fixation protection, CSRF, or authorization.
- **E2E login PASS in an HSTS-primed profile** does not prove fresh clients won't suffer an HTTP downgrade.
- **CORS preflight PASS** does not prove session cookies obey `SameSite` rules across all browsers.
- **Logout 302 PASS** does not prove the server invalidated the session or cleared cookies with the right `Domain`/`Path`.

## 32. Quick symptom-based diagnosis

| Symptom | Root cause to investigate | Fix at the right layer |
| --- | --- | --- |
| Fresh browser hits HTTP hop despite HSTS scanner PASS | Dynamic HSTS not yet learned; HTTP source link | Emit HTTPS links; evaluate preload/client mode |
| Session cookie sent over HTTP | Missing `Secure` or client-specific behavior | Set `Secure`; fix public HTTPS |
| Login succeeds, then session is lost | Redirect to HTTP or different host/path | Fix `Location`, cookie scope, `SameSite` |
| QA profile works, fresh users fail | Different HSTS state or HTTPS-first mode | Test fresh + primed profiles |
| Redirects to `http://internal:8080` | Proxy scheme/host not properly trusted | Canonical URL / trusted forwarding |
| HTTPS redirect loop | Backend thinks public HTTPS is HTTP | Clarify redirect owner / restore external scheme |
| HSTS absent while login cookie has `Secure` | Independent policies; HSTS writer/edge misconfigured | Fix HSTS owner |
| HSTS present while cookie lacks `Secure` | Cookie manager differs from header writer | Fix session cookie properties |
| OAuth state mismatch | `SameSite`/cookie `Domain`/`Path` or wrong callback | Test protocol + browser cookies |
| Cookie remains after logout | Wrong deletion `Path`/`Domain`/name | Clear matching cookie scope; invalidate server |
| `next=evil` is followed | Open redirect target unvalidated | Route key / external allowlist |
| `Location` has attacker host via forwarded spoof | Edge trusts untrusted `X-Forwarded-Host` | Sanitize/allowlist/block direct backend |
| SPA fetch receives login HTML instead of JSON | Wrong API 302 entry point contract | Return 401/403 from API; SPA navigates UX |
| HTTPS POST returns 403 CSRF | Broken token/session lifecycle | Fix token/side effects; never disable CSRF |
| `SameSite=None` cookie still withheld | Third-party cookie/partitioning policies | Design cross-site flow / browser-specific handling |
| `__Host-` cookie rejected by browser | Includes `Domain`, or lacks `Secure`/`Path=/` | Enforce prefix invariants |
| Parent HSTS breaks child subdomain | Child lacks valid TLS/certificate | Restore TLS; review parent policy |
| Redirect chain hits stale cached 301 | Permanent caching | Inspect cache/client state; remediate URL |
| Cookie `Domain` too broad | Session shared across tenant subdomains | Host-only sessions / SSO token exchange |
| User A's API data shown to B | Broken authz or CDN cache leak | ACL / `Cache-Control` regression tests |

### 32.1. Four-question troubleshooting workflow

1. **What state is the client in?** Browser version/profile/HSTS/preload/HTTPS-first, cookie jar, and `SameSite` settings?
2. **What is in the public HTTPS response?** Certificate, `Strict-Transport-Security`, `Set-Cookie`, `Location`, CSP/CORS, and status?
3. **Where does the redirect chain go?** Scheme/hostname/port at each hop, actual cookies sent/received, method/body, and external allowlists?
4. **What has the application verified?** CSRF, principal/tenant authorization, session rotation/invalidation, and trusted forwarding?

Only after answering these should you fix the proper layer: never disable `Secure`, HSTS, or CSRF to mask a bug in `Location`.

## 33. Case study: checkout, partner redirects, and lost sessions after TLS offload

### 33.1. Hypothetical architecture

- `https://shop.example.com`: cookie-session Spring MVC web app.
- `https://api.example.com`: Spring WebFlux API serving an SPA.
- `https://idp.partner.example.net`: IdP for SSO.
- `https://pay.partner.example.net`: hosted checkout.
- Nginx terminates public HTTPS; Spring Boot runs on internal HTTP 8080.
- `shop` has one-year dynamic HSTS but is not in browser preload lists.
- Session cookies currently have `HttpOnly` without `Secure`; the login success handler reads query parameter `next`.

### 33.2. Post-deployment symptoms

1. HTTPS scanner sees HSTS ⇒ reports green.
2. Some users click HTTP links in emails ⇒ initial HTTP requests are vulnerable to interception.
3. Backend emits `Location: http://shop-internal:8080/account`.
4. Primed HSTS browsers auto-upgrade external HTTP URLs, whereas fresh browsers hit the broken `Location`.
5. Session cookies lack `Secure`; some HTTP requests send cookies in plaintext.
6. `next` can point to an unauthorized external domain.
7. Users redirect out to the payment provider and return to the shop with 403 CSRF/state mismatch.
8. Cross-origin API fetches receive 302 login HTML instead of JSON 401.

### 33.3. Boundary analysis

| Layer | What is wrong | Wrong "fix" to avoid |
| --- | --- | --- |
| Source links | Emails contain HTTP URLs | Simply increasing HSTS `max-age` |
| Redirects | Uses internal scheme/host; trusts raw `next` | Disabling `Secure` cookies |
| Cookies | Missing `Secure`; `SameSite` unevaluated | Turning off HSTS |
| Proxy | Wrong external scheme/host trust | Trusting every `X-Forwarded-Proto` |
| SSO | Broken state/callback/cookie flow | Disabling CSRF/state checks |
| API | Returning HTML redirects to AJAX callers | Opening wildcard CORS |
| Authorization | No negative tenant tests | Assuming HTTPS is enough |

### 33.4. Remediation plan

1. Update email/SMS/QR templates and SPA API base URLs to use **direct HTTPS**.
2. Have Nginx own HTTP→HTTPS redirects and STS on public HTTPS responses; avoid duplicate backend HSTS.
3. Restrict the backend to accept only trusted Nginx traffic, and safely rewrite `Forwarded`/`X-Forwarded-*` at the proxy.
4. Restore the external URL or configure a canonical public base URL for absolute URLs/callbacks; use relative `Location` for internal redirects where sensible.
5. Enforce `Secure; HttpOnly; SameSite` on session cookies per flow; avoid broadening `Domain` to sibling hosts unnecessarily.
6. Replace user-supplied `next` with a server-side route key map, and use exact allowlists for external IdP/payment targets.
7. Verify OIDC `state`/`nonce`/PKCE and payment state; test cross-site callbacks under real `SameSite` cookie behavior.
8. Return 401/403 JSON for API auth failures per contract; let the SPA manage UI login navigation.
9. Run CSRF, service authorization, tenant isolation, and cache regression tests.
10. Verify public TLS, HSTS browser state, cookies, and redirect chains across both fresh and primed profiles.

### 33.5. Acceptance evidence

| Invariant | Evidence |
| --- | --- |
| HTTPS entry links | Email/template/API config tests |
| No secrets on HTTP first hop | Clean public HTTP edge logs |
| Valid public TLS cert matching hostname | TLS client verification |
| HSTS on HTTPS with clear owner | Public response inspection |
| Session cookie `Secure` and host-only | Browser Network/Storage |
| Redirect `Location` never HTTP/internal/evil | 3xx chain + negative tests |
| No redirect loops | Browser/curl safe GET trace |
| CSRF and session rotation | Integration tests + DB assertions |
| Correct SSO callback state | Browser OIDC E2E |
| Tenant B cannot read A's objects | Service ACL negative tests |
| No cross-user CDN caching | Two-user tests |
| Spoofed headers cannot bypass edge | Network/trust boundary negative tests |

## 34. Hands-on exercises

### Exercise 1 — HSTS present, cookie lacks `Secure`

An HTTPS response carries one-year `Strict-Transport-Security` and `Set-Cookie: SESSION=...; HttpOnly`.

**Question:** Can you ignore the missing `Secure` flag because HSTS is enabled?

**Hint:** No. Add `Secure` and verify public session cookies; fresh browsers or non-HSTS clients may lack HSTS.

### Exercise 2 — Cookie lost after redirect

`shop` sets a host-only `SESSION; Secure` cookie, then returns `Location: https://auth.example.com`.

**Question:** Why doesn't `auth` receive `SESSION`? Should you add `Domain=example.com`?

**Hint:** Host-only cookies are never sent to siblings. Use an SSO/protocol flow with separate sessions instead of widening `Domain` to mask the symptom.

### Exercise 3 — Broken HTTP redirect

An app behind TLS ingress returns `302 Location: http://shop.example.com/account`.

**Question:** Why does QA's HSTS-primed browser still work? What risk do new users face?

**Hint:** QA's browser upgrades the HTTP URL before touching the network. Fresh browsers or non-HSTS SDKs can issue HTTP requests. Fix external scheme/`Location` generation.

### Exercise 4 — `SameSite` and CORS

`https://portal.example.com` calls `https://api.example.com`. Both inherit parent HSTS and use `SameSite=Lax` cookies.

**Question:** Can you drop CORS since they are same-site?

**Hint:** No. They are cross-origin; configure exact CORS allowlists and credentials policies.

### Exercise 5 — POST/Redirect/Get

After a successful payment POST, the app returns `303 Location: /orders/42`.

**Question:** Which HTTP method follows the redirect, and can another user GET that order?

**Hint:** `GET` follows 303; the route must still check owner/tenant authorization rather than relying on redirect status codes.

### Exercise 6 — XSS/phishing via `next`

`next=https://shop.example.com.attacker.invalid/login` passes `startsWith("https://shop.example.com")`.

**Question:** What design should replace this?

**Hint:** Server-side route keys, proper URI parsing, and exact external allowlists; never echo arbitrary user-entered absolute URLs.

### Exercise 7 — OAuth callback loses state

The session cookie uses `SameSite=Strict`; a top-level redirect from the IdP returns to the callback, yet the session cookie is missing.

**Question:** Should you disable state validation?

**Hint:** No. Reassess callback method, `SameSite` strategy, and session correlation while keeping OAuth `state`/`nonce`/PKCE enabled.

### Exercise 8 — Parent HSTS and cookie `Domain`

`example.com` emits `includeSubDomains`. The `shop` app needs its own isolated session.

**Question:** Should the cookie be host-only or `Domain=example.com`?

**Hint:** Host-only unless sharing is required, with `Secure; HttpOnly; SameSite` as appropriate. HSTS scope does not dictate cookie scope.

### Exercise 9 — Boot session config does not cover custom cookies

`server.servlet.session.cookie.secure=true` is set, yet a controller manually emits `Set-Cookie: PREF=abc` without `Secure`.

**Question:** Where is the bug?

**Hint:** Session cookie configuration does not apply automatically to every business cookie; add the attributes explicitly when building `ResponseCookie`.

### Exercise 10 — Open redirect after logout

The server accepts arbitrary `post_logout_redirect_uri` values. A phishing link redirects logged-out users to `https://attacker...`.

**Question:** Does HSTS prevent this?

**Hint:** No. Enforce an exact allowlist of registered logout redirect URIs alongside invalidating sessions and clearing scoped cookies.

### Exercise 11 — Testing three browser profiles

Set up a fresh profile, a primed HSTS profile, and a browser in HTTPS-first mode. Compare behavior when the server returns `Location: http://...` alongside a `Secure` cookie.

**Hint:** Measure network/edge HTTP logs, cookie-sent flags, and redirect chains; never infer behavior from a single screenshot.

### Exercise 12 — Proxy spoofing

A client sends `X-Forwarded-Host: attacker.invalid` to ingress, and the backend uses it to build a post-login `Location`.

**Question:** Which layer needs fixing?

**Hint:** Sanitize and validate hosts at the proxy, block direct backend access, and enforce canonical public origins—merely adding `Secure` is insufficient.

### Exercise 13 — Reactive `WebSession`

A WebFlux app uses `CookieWebSessionIdResolver`, and users lose their session after a cross-host login redirect.

**Question:** What should you verify?

**Hint:** `Set-Cookie` attributes, host-only scope, `Location` scheme/host, callback flow, and resolver registration—never default to sharing cookies across the parent domain.

### Exercise 14 — HSTS `max-age` vs. cookie `Max-Age`

HSTS `max-age=31536000`, while the session cookie expires after 30 minutes.

**Question:** At minute 31, does the browser still enforce HTTPS? Is the user still logged in?

**Hint:** Yes, HSTS remains within its lifetime; the session cookie expires. The two lifecycles are independent.

### Exercise 15 — HTTP 308 on password POST

An HTTP client sends a login POST over HTTP, and the edge returns 308 to HTTPS.

**Question:** Can the password be considered protected?

**Hint:** No. The password was transmitted in plaintext before the 308 response; clients must POST directly over HTTPS.

### Exercise 16 — `__Host-SESSION` cookie rejected by browser

`Set-Cookie` specifies `__Host-SESSION=...; Domain=example.com; Path=/; Secure`.

**Question:** Why does the browser reject it, and how do you fix it?

**Hint:** The `__Host-` prefix forbids `Domain`; keep `Path=/` and `Secure`, and remove `Domain`.

## 35. Implementation checklist for coordinating all three mechanisms

- [ ] Public HTTP endpoints only redirect or reject—never serve login, credentials, or plaintext sessions.
- [ ] Emails/SMS/QR codes, OAuth callbacks, API base URLs, and form actions use HTTPS directly.
- [ ] TLS certificates, hostnames, SNI, and trust chains validate cleanly on public ingress and related hosts.
- [ ] HSTS is emitted **over valid HTTPS responses**, not solely on HTTP 301/308.
- [ ] The dynamic HSTS first-visit gap is understood; HTTP 3xx is never treated as absolute AitM protection.
- [ ] `includeSubDomains` expands scope only when child hosts are HTTPS-ready.
- [ ] The `preload` token is never confused with inclusion in static browser preload lists.
- [ ] HSTS and redirects have one clear owner (edge or app) with no duplicates or conflicts.
- [ ] Fresh, primed, and HTTPS-first browser profiles are tested and upgrade sources distinguished.
- [ ] Session cookies include `Secure` even when the backend receives internal HTTP behind a TLS proxy.
- [ ] Session cookies include `HttpOnly` and flow-appropriate `SameSite`.
- [ ] HSTS is never used as an excuse to omit `Secure`.
- [ ] Custom cookies specify their own attributes rather than relying on session properties.
- [ ] Broad `Domain` attributes are avoided unless cross-subdomain session sharing is strictly needed.
- [ ] Cookie deletion `Path`/`Domain`/expiry aligns with creation attributes.
- [ ] `__Host-` cookies specify `Secure`, `Path=/`, no `Domain`, and a valid HTTPS context.
- [ ] XSS, CSRF, session fixation, and authorization remain independently enforced.
- [ ] Post-login redirects use relative paths or canonical public HTTPS URLs.
- [ ] `Location` is never constructed from raw `Host`, `X-Forwarded-Host`, or arbitrary user input.
- [ ] Unallowlisted `next` absolute URLs, protocol-relative URLs, and lookalike hosts are blocked.
- [ ] External IdP/payment providers use registered/allowlisted HTTPS targets only.
- [ ] Redirect codes 301/302/303/307/308 match method/body and cache semantics.
- [ ] Unsafe secret-bearing requests are never sent over HTTP expecting redirects to save them.
- [ ] Complete redirect chains are inspected hop-by-hop for `Location`, `Set-Cookie`, and status.
- [ ] Zero `Location: http://internal:8080` leaks and zero HTTPS redirect loops occur.
- [ ] Proxies overwrite/strip `Forwarded` and `X-Forwarded-*` from the Internet.
- [ ] Backend ports cannot be reached directly bypassing untrusted-network boundaries.
- [ ] Forwarded header parsing strategy matches the exact Spring Boot/Spring Framework version.
- [ ] Upstream HTTP uses network isolation, or TLS/mTLS if required by the threat model.
- [ ] Logout invalidates server sessions, rotates/clears cookies properly, and uses trusted redirects.
- [ ] OIDC `state`/nonce/PKCE/callbacks are tested under real browser cookie policies.
- [ ] CORS exact origins and credential policies match cross-origin SPA/API architectures.
- [ ] CSRF unsafe cookie-session requests have negative tests verifying DB state remains unchanged.
- [ ] `SameSite` is not treated as replacing CSRF when same-site untrusted subdomains exist.
- [ ] CSP is delivered on public HTML documents, not solely on API responses.
- [ ] HTTP firewalls cannot be bypassed via encoded paths or path rewrites.
- [ ] Object-level authorization and tenant isolation have positive and negative tests.
- [ ] CDN caching never shares responses containing private user data.
- [ ] Edge errors (401/403/502/503) are verified for owner-compliant headers and cookie handling.
- [ ] Servlet `MockMvc` and Reactive `WebTestClient` tests are not mistaken for public TLS/browser PASS evidence.
- [ ] Verified TLS clients (no `curl -k`) and browser cookie/redirect traces provide E2E proof.
- [ ] Session IDs, passwords, bearer tokens, OAuth codes, and state are never logged by proxies or tests.
- [ ] Failures are classified accurately: HSTS state, cookie acceptance/sending, `Location`, TLS, or authz.
- [ ] PASS reports record browser/client version, hostname, state, and observed evidence.

## 36. Self-assessment questions

**1. Does enabling HSTS automatically add `Secure` to `JSESSIONID`?**  
No. HSTS and cookie attributes are independent mechanisms; the session manager/container must emit `Secure`.

**2. Does a `Secure` cookie force the browser to load the first HTML document over HTTPS?**  
No. It restricts cookie transport, whereas HTTP HTML documents can still be tampered with.

**3. What happens when a fresh browser lacking HSTS opens an HTTP URL?**  
It can send the initial HTTP request unless preload or HTTPS-first applies; HTTP redirects lack TLS integrity.

**4. Does HSTS make `Location: https://attacker.example.net` safe?**  
No. HTTPS authenticates the attacker's hostname—it does not authorize the destination for your application.

**5. Why is `Location: /account` often preferable for internal redirects?**  
The browser resolves it against the existing HTTPS scheme and host, avoiding reliance on internal proxy hostnames. Path validation and authorization are still required.

**6. Can HSTS mask a broken `Location: http://shop.example.com`?**  
Yes. HSTS-primed browsers upgrade to HTTPS, yet fresh clients or SDKs can still transmit HTTP.

**7. Are host-only cookies on `shop` sent to a sibling `auth` subdomain?**  
No. Host-only cookies bind to the issuing hostname, unlike HSTS `includeSubDomains`.

**8. Does `SameSite=Lax` replace CORS?**  
No. `SameSite` governs cookie inclusion by site context; CORS governs whether JS can read cross-origin responses.

**9. Does `SameSite=Lax` replace CSRF tokens?**  
Not across all threat models—especially with same-site untrusted subdomains or requests not blocked by `SameSite`.

**10. What does `__Host-SESSION` require?**  
`Secure`, `Path=/`, no `Domain`, and an appropriate HTTPS context per browser rules.

**11. Does `server.servlet.session.cookie.secure=true` cover custom `ResponseCookie` instances?**  
No. Session cookie configuration does not automatically configure application-built cookies.

**12. Does WebFlux use `HttpServletRequest` and `HstsHeaderWriter`?**  
No. WebFlux uses `ServerWebExchange`, `ServerHttpSecurity`, and the Reactive HSTS writer.

**13. Why can an internal HTTPS→HTTP proxy break login `Location` headers?**  
The app sees internal scheme/host/port unless canonical public URLs or trusted forwarded processing are configured.

**14. Should client-supplied `X-Forwarded-Proto=https` be trusted?**  
No. Headers can be forged; the edge must sanitize them and the backend must trust only known proxies.

**15. Which HTTP method does 303 after POST typically instruct browsers to follow with?**  
`GET` to `Location` per Post/Redirect/Get semantics.

**16. Do 307/308 protect passwords already POSTed over HTTP initially?**  
No. The payload was already exposed in the initial plaintext request before the redirect.

**17. Does logout clear HSTS?**  
No. Logout clears sessions, cookies, and SSO state; the browser HSTS store follows its own lifecycle.

**18. Why aren't cookies sent after redirecting to a different host like `www`?**  
Host-only cookies from `shop` do not match `www`, even under the same parent domain and HTTPS.

**19. Does seeing `Set-Cookie` in browser Network headers guarantee the browser stored it?**  
No. Browsers can reject cookies due to prefix, `SameSite`, `Secure`, `Domain`, or third-party policies; verify actual storage and sending.

**20. What constitutes a complete acceptance bar?**  
HTTPS entry URLs and valid certs, per-host HSTS, accurate `Secure`/`HttpOnly`/`SameSite`/`Domain`/`Path` cookies, HTTPS/allowlisted redirect chains, trusted forwarding, passing CSRF/CORS/CSP/session/authz tests, and fresh-vs-primed browser evidence.

## 37. Learning resources and scope of examples

Snippets illustrate behavior and APIs for modern Spring Security, Spring Framework, and Spring Boot; **they have not been built or run against a live codebase**. Method and property names vary by version. Before deploying, verify exact dependencies, public TLS topology, session managers, and supported browser versions.

### 37.1. Browser semantics and HTTP standards

- [RFC 6797 — HTTP Strict Transport Security](https://www.rfc-editor.org/rfc/rfc6797): HSTS host policy, HTTPS-only header acceptance, `includeSubDomains`, and URL upgrades.
- [MDN — Strict-Transport-Security](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Strict-Transport-Security): first-visit gap, browser dynamic policy, and preload.
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie): `Secure`, `HttpOnly`, `SameSite`, cookie `Domain`/`Path`, prefixes, `Partitioned`.
- [RFC 6265bis draft — Cookies](https://datatracker.ietf.org/doc/draft-ietf-httpbis-rfc6265bis/): modern cookie matching/storage semantics; draft revisions evolve over time.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): `Location` and 301/302/303/307/308.
- [MDN — HTTP Redirections](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Redirections): redirect patterns, methods, and caching.
- [MDN — Same-origin policy](https://developer.mozilla.org/en-US/docs/Web/Security/Same-origin_policy): scheme/host/port vs. site concept.
- [MDN — CORS](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS): preflight, credentials, and cross-origin rules.
- [MDN — Content-Security-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy).
- [HSTS Preload List Submission](https://hstspreload.org/): enrollment/preload risks and browser list propagation.

### 37.2. Spring Security Servlet and Reactive

- [Spring Security — Servlet Response Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html): HSTS security headers.
- [Spring Security — Reactive Response Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html): WebFlux HSTS.
- [Spring Security — Servlet HTTPS Redirect](https://docs.spring.io/spring-security/reference/servlet/exploits/http.html).
- [Spring Security — Reactive HTTPS Redirect](https://docs.spring.io/spring-security/reference/reactive/exploits/http.html).
- [Spring Security — Servlet CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html).
- [Spring Security — Reactive CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html).
- [Spring Security — Servlet HTTP Firewall](https://docs.spring.io/spring-security/reference/servlet/exploits/firewall.html).
- [Spring Security — Reactive HTTP Firewall](https://docs.spring.io/spring-security/reference/reactive/exploits/firewall.html).
- [Spring Security — HstsHeaderWriter](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/header/writers/HstsHeaderWriter.html).
- [Spring Security — Reactive StrictTransportSecurityServerHttpHeadersWriter](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/header/StrictTransportSecurityServerHttpHeadersWriter.html).
- [Spring Security — DefaultRedirectStrategy](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/DefaultRedirectStrategy.html).
- [Spring Security — SavedRequestAwareAuthenticationSuccessHandler](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/authentication/SavedRequestAwareAuthenticationSuccessHandler.html).
- [Spring Security — Logout](https://docs.spring.io/spring-security/reference/servlet/authentication/logout.html).

### 37.3. Spring Boot, Spring Session, and reverse proxies

- [Spring Boot — Servlet Web Applications](https://docs.spring.io/spring-boot/reference/web/servlet.html): session cookie `SameSite`.
- [Spring Boot — Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/): `server.servlet.session.cookie.*` and `server.reactive.session.cookie.*` by version.
- [Spring Session — Common Configurations](https://docs.spring.io/spring-session/reference/configuration/common.html): `CookieWebSessionIdResolver` and cookie initializers.
- [Spring Framework — Forwarded Headers Servlet](https://docs.spring.io/spring-framework/reference/web/webmvc/filters.html#filters-forwarded-headers).
- [Spring Framework — Forwarded Headers WebFlux](https://docs.spring.io/spring-framework/reference/web/webflux/filters.html#webflux-filters-forwarded-headers).
- [RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239).
- [Nginx — Proxy Module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html).
- [Nginx — Headers Module](https://nginx.org/en/docs/http/ngx_http_headers_module.html).
- [OWASP — Unvalidated Redirects and Forwards Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Unvalidated_Redirects_and_Forwards_Cheat_Sheet.html).
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html).
- [OWASP — CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html).

**Conclusion:** **HSTS**, **`Secure` cookies**, and **redirect `Location` targets** protect distinct aspects and must be verified **together along the real browser journey**. HSTS upgrades HTTP URLs to HTTPS for browsers that have already learned the hostname, yet it never adds `Secure` to cookies or fixes redirect targets. `Secure` restricts session cookies over HTTP, yet it does not make an initial HTTP HTML document trustworthy or carry sessions across hosts. `Location` can steer browsers cleanly along internal HTTPS flows, yet it can also leak wrong schemes/hosts or become an open redirect if client input is trusted. For Spring Security Servlet/WebFlux behind a TLS proxy, a sound architecture relies on **valid public HTTPS/certificates, a single HSTS/redirect owner, trusted external scheme/host resolution, `Secure`/`HttpOnly`/`SameSite` host-only session cookies, allowlisted redirect targets, and intact CSRF, CORS, CSP, HTTP firewall, and object authorization**. Declare success only after observing HSTS state, cookie acceptance/transmission, and every redirect hop through the public browser/edge—not merely from a scanner reporting a header.


