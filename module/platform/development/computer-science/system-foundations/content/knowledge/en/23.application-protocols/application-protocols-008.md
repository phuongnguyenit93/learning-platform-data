# Cookies, Login Sessions, and State over a Stateless Protocol

## Why can a stateless protocol still support logging in?

HTTP is designed around a request/response model. Each request carries the information needed for the server to understand the current request; HTTP itself does not require the server to remember earlier requests from the same client. One GET request today and a subsequent GET request can be processed independently at the protocol level.

However, web applications often need to remember who is logged in, what is in a shopping cart, the chosen language, or the current step of a workflow. To achieve this over HTTP, applications add state management mechanisms. Cookies are one of the most common mechanisms: the server sends a value for the browser to store, the browser automatically attaches matching values on future requests, and the server uses them to associate requests with a session or context.

This lesson distinguishes three concepts that are frequently conflated:

- **Stateless at the protocol layer:** HTTP does not automatically preserve conversational state between two independent requests.
- **Stateful at the application layer:** the server can store sessions, carts, or business progress in a database, cache, or memory.
- **Cookies on the client side:** the browser stores name/value pairs according to scope and policies, then automatically sends them on matching requests.

Cookies do not turn HTTP into a session-oriented connection at the transport layer. They are application data carried inside HTTP headers, helping applications maintain continuity across multiple requests.

## 1. Stateless HTTP and application state

### Each request self-describes the current request

An HTTP request typically carries a method, target, headers, and optionally a body. The server receives the request, identifies the resource, validates credentials, and processes the call. The response returns the outcome for that request.

For example, these two requests can be handled independently:

~~~http
GET /products HTTP/1.1
Host: shop.example
Accept: text/html
~~~

~~~http
GET /products/42 HTTP/1.1
Host: shop.example
Accept: text/html
~~~

HTTP does not inherently know whether both requests came from the same person browsing the website. If the application wants to personalize results or preserve a cart, it needs a linking signal, such as a session ID cookie, access token, or explicit identifier sent in the request.

### Stateless does not mean the server stores no data

An application can use stateless HTTP while still storing business state in a database. For example:

- An add-to-cart request sends a session identifier.
- The server uses the identifier to look up the corresponding cart in Redis or a database.
- The next request sends that identifier again.
- The server loads the cart state and continues processing.

HTTP still processes each request individually. State lives at the application layer and is retrieved using data carried by the request.

Keeping a TCP or QUIC connection open does not create a login session either. One connection can serve many requests, yet connection reuse and authentication state are separate concepts. HTTP/2 multiplexes many streams on one connection; HTTP/3 has multiple QUIC streams; both still need application mechanisms to identify the user and authorize each request.

### Three ways to maintain context

| Approach | Where does state live? | What does the client send? | Characteristics |
|---|---|---|---|
| Server-side session | Server-side store | Session ID, typically in a cookie | Sessions can be revoked by deleting or invalidating the record |
| Claims-bearing token | Inside server-issued token | Token, typically in Authorization or a cookie | Server can verify signature without querying a session store per request; harder to revoke early without extra mechanisms |
| Explicit state per call | Client or business payload | Needed data on every request | Suits independent operations, though server must still verify permissions and validity |

An application can combine these approaches. For example, a cookie may hold a refresh token or session ID while short-lived access tokens travel in the `Authorization` header. What matters is clarifying the authoritative source of truth and how credentials are revoked if compromised.

## 2. What is a cookie and how does the exchange work?

A cookie is an HTTP mechanism allowing a server to instruct a user agent to store a name/value pair along with attributes controlling scope, lifetime, and transmission rules. The browser manages a cookie jar and selects eligible cookies for outgoing requests.

### Server creates a cookie with Set-Cookie

Example response:

~~~http
HTTP/1.1 200 OK
Set-Cookie: session_id=RANDOM_OPAQUE_VALUE; Path=/; Secure; HttpOnly; SameSite=Lax
Content-Type: text/html
~~~

The browser reads the `Set-Cookie` header, checks cookie rules, and stores the cookie if valid. Here:

- The cookie name is `session_id`.
- The value is a random, unpredictable session identifier.
- `Path=/` permits sending the cookie to matching paths under the host root.
- `Secure` requires sending the cookie over a secure connection.
- `HttpOnly` prevents JavaScript from accessing the cookie via browser cookie APIs.
- `SameSite=Lax` restricts certain cross-site requests from carrying the cookie.

A server can send multiple `Set-Cookie` headers in one response to create multiple cookies. Give each cookie its own `Set-Cookie` header. Never fold multiple cookies into one header with commas, because `Expires` attributes contain commas and parsing becomes ambiguous.

### Browser sends a cookie with Cookie

When a subsequent request matches domain/host, path, expiration, and security policies, the browser automatically attaches the cookie:

~~~http
GET /account HTTP/1.1
Host: shop.example
Cookie: session_id=RANDOM_OPAQUE_VALUE
Accept: text/html
~~~

The `Cookie` header carries only the submitted name/value pairs. Attributes like `Path`, `Secure`, `HttpOnly`, `SameSite`, `Domain`, and `Expires` are not repeated in the request header. The browser uses those attributes internally to decide which cookies to send.

Applications must never trust a cookie's value merely because a browser sent it. Clients can modify requests using programming tools, proxies, or scripts. The server must validate the session identifier, session state, expiration, permissions, and validity on the server side.

### Cookies are not always sessions

Cookies can hold several kinds of data:

- Random session identifiers.
- Low-sensitivity UI preferences like theme or language.
- Analytics or measurement IDs subject to privacy policies.
- Authentication tokens or feature-specific tokens.

Never store plaintext passwords, long-lived secrets, admin privileges, or sensitive personal data directly inside readable cookies. Because cookies are attached automatically to matching requests, a value stored in a cookie may ride along on many requests within that host/path scope.

Even a cookie containing a signed or encrypted token still requires checking signature, audience, issuer, expiration, and intended purpose. Encryption alone does not solve replay, revocation, or token theft.

### Cookies vs. localStorage and sessionStorage

Cookies, `localStorage`, and `sessionStorage` all store data in the browser, but access and transmission differ:

| Mechanism | Primary scope | Sent automatically on HTTP requests? | Readable by JavaScript? | Lifecycle |
|---|---|---|---|---|
| Cookie | Host/domain, path, and cookie policies | Yes, if request matches scope and policy | Yes, unless `HttpOnly` | Session cookie or persistent cookie |
| `localStorage` | Origin | No | Yes | Usually persists across browser restarts until cleared |
| `sessionStorage` | Origin and browsing context/tab | No | Yes | Usually bound to the tab's page session |

A session cookie is a cookie without `Expires`/`Max-Age`; it is not `sessionStorage`. `localStorage` and `sessionStorage` have no `HttpOnly` attribute. Storing a bearer token in Web Storage lets same-origin JavaScript read it, exposing it to theft via XSS. Using an `HttpOnly` cookie keeps JavaScript from reading the cookie directly, yet the browser attaches it automatically, making CSRF a risk to mitigate. The choice depends on the threat model and how the app defends against XSS/CSRF; no single storage mechanism fits every application.

## 3. Cookie scope: host, domain, path, and scheme

Browsers do not send every cookie on every request. They enforce scoping rules before constructing the `Cookie` header.

### Host-only cookies and the Domain attribute

If the server omits the `Domain` attribute, the cookie is a host-only cookie: it is sent strictly to the exact host that set it.

~~~http
Set-Cookie: session_id=abc123; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

If the server specifies `Domain`:

~~~http
Set-Cookie: preference=compact; Domain=example.com; Path=/
~~~

the cookie can be sent to `example.com` and matching subdomains per domain-matching rules. `Domain` widens cookie scope, so omit it unless sharing across subdomains is truly required.

A server cannot set cookies for arbitrary domains outside the domain it is authorized to manage. Browsers also enforce a public suffix list to block setting cookies on public suffixes like a TLD or a shared suffix not owned by a single site. A leading dot in `Domain` such as `.example.com` makes no semantic difference in modern handling.

Host-only and `Domain` cookies can coexist with identical names but different scopes. Requests can end up carrying duplicate names; server frameworks should not guess which is authoritative by order. Use distinct cookie names, consistent scoping, and delete old cookies with matching `Domain`/`Path` when changing designs.

### Path controls cookie transmission

`Path` restricts which URL paths receive the cookie. For instance, `Path=/admin` limits the cookie to requests whose paths match `/admin`; path-matching respects slash boundaries, so `/administrator` does not automatically match `/admin`.

`Path` helps cut unnecessary cookie transmission, but it is **not a security boundary**. Applications on the same host can interact in many ways; never rely on `Path` to isolate secrets between untrusted apps. For security isolation, use separate hosts and proper authentication policies.

### Cookies are not isolated by port

Cookies have no `Port` attribute. HTTP services running on different ports of the same host can share cookie scope if other attributes match. Therefore, hosting two untrusted apps on different ports of the same hostname does not isolate cookies.

Scheme is not part of host-only/domain matching either. The `Secure` attribute governs transmission over secure channels; it does not confine a cookie strictly to a single HTTPS origin under the browser origin model.

### Cookies across hosts and subdomains

Suppose we have:

- `shop.example.com`
- `admin.example.com`
- `blog.example.com`

A host-only cookie set by `shop.example.com` goes only to that host. A cookie with `Domain=example.com` can be sent to all three hosts if paths and other rules match. Thus, a compromised or weak subdomain poses a risk to cookies shared at the parent domain.

For login sessions, prefer host-only cookies whenever sharing sessions across subdomains is unnecessary. If sharing is required, audit the trustworthiness and cookie handling of every subdomain.

## 4. Cookie attributes and storage lifecycle

Cookie attributes help browsers and servers coordinate scope, lifetime, and protections. They do not replace server-side permission checks.

### Expires and Max-Age

Cookies lacking `Expires` or `Max-Age` are usually called session cookies. Browsers retain them for the browsing session per browser implementation. Some browsers restore sessions after restarts, so never rely on "session cookie" semantics to guarantee immediate deletion when a window closes.

Cookies with `Max-Age` or `Expires` are persistent cookies:

~~~http
Set-Cookie: language=vi; Max-Age=2592000; Path=/; Secure; SameSite=Lax
~~~

`Max-Age=2592000` sets a lifetime of roughly 30 days from receipt. `Expires` uses an absolute timestamp:

~~~http
Set-Cookie: notice_seen=1; Expires=Wed, 21 Oct 2026 07:28:00 GMT; Path=/
~~~

If both `Max-Age` and `Expires` appear, `Max-Age` takes precedence under modern cookie rules. Browser-side expiration never replaces server-side session TTL: a session may be revoked or expire earlier on the server, and the server must reject invalid identifiers.

To delete a cookie, the server typically resends the cookie with the same name and exact `Domain`/`Path` scope using a past expiration or `Max-Age=0`:

~~~http
Set-Cookie: session_id=; Max-Age=0; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

If the original cookie had a different `Domain` or `Path`, sending a deletion with a mismatched scope will fail to clear it. Deleting the browser cookie does not invalidate the server-side session record either; applications must revoke the session server-side on logout or upon detecting compromise.

### Secure

`Secure` instructs browsers to send the cookie only over channels deemed secure, typically HTTPS. It prevents sending cookies in plaintext HTTP requests. However, `Secure` does not encrypt the cookie's stored value in the browser, nor does it protect against compromised HTTPS endpoints or client devices.

Login applications should set `Secure` on session cookies and run the entire authentication flow over HTTPS. HSTS helps prevent browsers from downgrading to HTTP, but does not replace the cookie's `Secure` flag.

### HttpOnly

`HttpOnly` prevents client-side scripts from reading the cookie via APIs such as `document.cookie`. This reduces the risk of JavaScript directly stealing session cookies during an XSS attack.

`HttpOnly` does not stop the browser from automatically sending the cookie on matching requests. Hence, injected JavaScript can still perform actions on the user's behalf within the logged-in page without reading the cookie value. `HttpOnly` mitigates one form of credential theft, not the full impact of XSS.

### SameSite

`SameSite` governs whether browsers send cookies in certain cross-site contexts. It helps mitigate Cross-Site Request Forgery (CSRF), since browsers will not always attach authentication cookies when requests originate from external sites.

If `SameSite` is omitted, many modern browsers default to behavior close to `Lax`; compatibility details vary across user agents. Authentication cookies should declare an explicit value so the contract does not depend on browser defaults.

Three common values:

| Value | General behavior | Use case |
|---|---|---|
| `Strict` | Restricts sending cookies in cross-site contexts | Sessions needing tight policy; can make users appear logged out when arriving via external links |
| `Lax` | Allows certain safe top-level navigations from other sites while restricting other cross-site requests | Practical default for many web sessions |
| `None` | Allows sending in cross-site contexts when browser conditions are met | Certain cross-site login flows or embedded content needing third-party cookies; requires `Secure` in modern browsers |

Example:

~~~http
Set-Cookie: session_id=abc123; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

`SameSite` relies on the concept of a site, which is not identical to an origin. A site is typically defined by scheme and registrable domain (per public suffix rules); thus, two subdomains can be same-site despite differing origins, whereas two hostnames with different registrable domains are cross-site. Modern site checks also consider scheme, so do not treat `SameSite` as a naive hostname comparison.

`SameSite` is one CSRF defense layer, not a complete solution. Applications still need CSRF tokens or equivalent protections on state-changing actions, `Origin`/`Referer` checks where appropriate, avoiding GET for state changes, and solid authentication design.

### Cookie prefixes

Modern browsers enforce extra rules for certain cookie name prefixes:

- Cookies starting with `__Secure-` must be set from a secure context and include the `Secure` attribute.
- Cookies starting with `__Host-` must be set from a secure origin, have `Secure`, `Path=/`, and omit `Domain`; this binds the cookie strictly to the host that created it.

Example:

~~~http
Set-Cookie: __Host-session=opaque-value; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

The `__Host-` prefix fits session cookies needing host-only scope and resistance against subdomains setting broad-`Domain` cookies with the same name. This is a browser-enforced safeguard where supported; servers must still validate sessions and never treat the prefix name as proof of authenticity.

### Additional attributes and practical limits

Cookies have other attributes depending on standards and support, such as `Partitioned` for storing cookies per top-level partition in certain cross-site embeds. Browsers supporting partitioned cookies require `Secure`. Cookie partitioning helps curb cross-site tracking, though it does not replace application authentication design.

Browsers impose limits on individual cookie size, cookie count, and total storage per host/domain. Exact limits vary across browsers and versions. Oversized cookies bloat request headers on every matching request, wasting bandwidth and risking rejection by servers or proxies with header size limits. Store only minimal identifiers; avoid stuffing entire profiles or shopping carts into cookies.

## 5. Login sessions: an identifier is not the whole state

### Opaque session IDs

A common pattern stores state on the server and sends only a random identifier in a cookie:

~~~text
Browser cookie:
__Host-session=Q9p...random...x2

Server-side session store:
session_id_hash -> {
    user_id,
    authenticated_at,
    created_at,
    last_seen_at,
    idle_expires_at,
    absolute_expires_at,
    privilege_level,
    csrf_secret
}
~~~

Cookie values should be random strings with high entropy generated by a cryptographic pseudorandom number generator (CSPRNG); common designs use at least 128 bits of randomness. Session IDs must be unpredictable and must not embed user details or privileges in readable form.

In practice, servers often store a hash of the session ID rather than the raw value to limit damage if the session store is exposed. Upon receiving the cookie, the server hashes the incoming value and looks up the matching record. This requires sufficient token randomness and an efficient lookup design.

### Session creation flow after login

A secure login flow typically includes these steps:

1. Browser submits credentials over HTTPS.
2. Server verifies credentials and enforces policies such as MFA, rate limiting, lockouts, or anomaly detection.
3. On successful authentication, the server generates a new session ID from a cryptographic random source.
4. Server persists the session record bound to the user ID and required metadata.
5. Server returns `Set-Cookie` with appropriate `Secure`, `HttpOnly`, `SameSite`, and `Path`.
6. Browser stores the cookie and attaches it to subsequent in-scope requests.
7. Server verifies the session exists, has not expired or been revoked, and authorizes the current action.

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant A as Application
    participant S as Session Store
    B->>A: POST /login (credentials)
    A->>A: Verify credentials
    A->>S: Create session record
    S-->>A: Stored
    A-->>B: 302 + Set-Cookie
    B->>A: GET /account + Cookie
    A->>S: Lookup session ID
    S-->>A: User context
    A->>A: Check authorization
    A-->>B: 200 response
    B->>A: POST /logout + CSRF token
    A->>S: Revoke session
    A-->>B: Response + Set-Cookie Max-Age=0
~~~

Never derive predictable session IDs from user IDs, emails, timestamps, or counters. A session ID is a bearer credential: anyone possessing a valid value can act within that session's privileges.

### Session fixation and rotating identifiers

Session fixation occurs when an attacker tricks a victim into using a session ID known or controlled by the attacker, then waits for the victim to log in so the attacker takes over the authenticated session.

A critical defense is generating a fresh session ID upon successful login and after major privilege changes. Never reuse an anonymous session identifier as an authenticated session identifier if it could have been leaked or pre-set. Old sessions should be invalidated or rejected per policy.

Rotate sessions upon privilege elevation, password changes, MFA changes, or sensitive operations. Rotation must handle concurrent requests carefully so users are not logged out unexpectedly and old requests do not continue using revoked sessions.

### Per-request authorization checks

A valid session proves only that a request belongs to an authenticated session. It does not prove the user is authorized to access every resource.

The server must verify authorization for every operation: can this user read this order, edit that account, belong to the requested tenant, and hold an active role? Never merely hide UI buttons and treat that as protection.

Session records can cache user IDs and metadata; business permissions should be evaluated against current policies and data. If a role is revoked, the system needs a way for that change to take effect without waiting for the session cookie to expire naturally.

## 6. Session lifecycle: creation, renewal, expiration, and revocation

A session needs an explicit lifecycle. Setting a cookie to expire months later without server-side session management allows stolen sessions to remain valid far too long.

### Idle timeout and absolute timeout

- **Idle timeout:** the session expires after a period with no valid activity.
- **Absolute timeout:** the session expires at a hard maximum duration from creation, even if the user remains active.
- **Reauthentication window:** sensitive actions require recent re-authentication even if the session is still active.

For example, an app might configure a 30-minute idle timeout and a 12-hour absolute timeout. These values are illustrative; actual policies depend on sensitivity, risk, and user experience. Never rely solely on browser cookie expiration, as clients can edit or retain old cookies; the server decides session validity.

### Sliding expiration

Some apps update `last_seen_at` or `idle_expires_at` on each valid request. This is sliding expiration. Enforce an absolute timeout cap so background requests or polling cannot extend a session indefinitely.

Writing to the session store on every request under high traffic can cause write amplification. Updates can be throttled to intervals, cached with TTLs, or separated from core authentication state. Ensure renewal never bypasses policy limits.

### Logout and session revocation

Logout should do more than clear browser cookies:

1. Server receives a CSRF-protected logout request.
2. Server marks the session ID revoked or deletes the record from the session store.
3. Server returns `Set-Cookie` clearing the cookie with matching name, `Domain`, and `Path`.
4. Browser deletes the cookie per the response.
5. Subsequent requests presenting the old session ID are rejected.

If an app clears only the client cookie without revoking the server session, any stolen copy of the cookie remains usable. Conversely, if the server revokes without clearing the browser cookie, future requests fail and prompt re-login.

Applications can support single-session logout, logging out all user sessions, or revoking all sessions upon password resets or compromise detection. A `user_sessions` index or per-user session version helps implement bulk revocation.

### Concurrent sessions and devices

A user may log in on a laptop, phone, and multiple browsers. Each device should receive its own session ID so individual sessions can be revoked, active devices listed, and anomalies spotted.

Avoid sharing one session ID across all devices. If one device is lost, the server should be able to revoke that device's session without forcing logouts everywhere unless risk policy dictates otherwise.

## 7. Cookies, CSRF, and XSS: risks from automatic credential attachment

### CSRF: valid requests sent from unwanted contexts

Cross-Site Request Forgery occurs when an authenticated user's browser sends a request carrying authentication cookies to a website even though the action was triggered from another site. Because browsers automatically attach cookies matching scope rules, the target site receives credentials the user did not intend to authorize for that external action.

For instance, a user is logged into `bank.example`. A malicious page tricks the browser into submitting a POST form to a transfer endpoint. If the browser attaches the session cookie and the app fails to check origin or a CSRF token, the request executes as the user.

CSRF does not require the attacker to read the response. Causing the browser to send a side-effecting request is enough to inflict harm.

~~~mermaid
sequenceDiagram
    participant X as Attacker Site
    participant B as Victim Browser
    participant A as Authenticated App
    Note over B,A: Browser holds a valid session cookie
    X->>B: Trigger cross-site form or navigation
    B->>A: Request (cookie attached if policy allows)
    A->>A: Verify SameSite, Origin, and CSRF token
    alt Verification fails
        A-->>B: Reject request
    else Verification succeeds
        A-->>B: Process request
    end
~~~

### Layers of CSRF defense

1. **CSRF tokens:** the server issues a token bound to the session or a trusted context; forms or JavaScript submit the token in body/headers. The server validates it before processing state changes.
2. **SameSite cookies:** choose `Strict` or `Lax` where suitable to curb cookies on cross-site requests.
3. **Origin/Referer validation:** verify request origin on sensitive endpoints per clearly defined policy.
4. **Custom request headers:** for APIs invoked only by same-origin scripts, requiring a custom header paired with strict CORS adds defense in depth without replacing other checks.
5. **Never use GET for state changes:** GET must remain safe under HTTP semantics; state-changing operations require appropriate methods and protections.

A CSRF token can be a server-stored synchronizer token or a carefully designed signed double-submit cookie. Never use static, predictable, or globally shared tokens. Tokens must be verified against the session and kept out of URLs, logs, and referrers.

### SameSite does not replace CSRF tokens

`SameSite` blocks some attack paths without solving every case:

- Different-origin subdomains can still be same-site; a weak subdomain can issue same-site requests.
- Legacy browsers or embedded user agents may behave differently.
- Some valid cross-site flows require `SameSite=None`.
- XSS on the same origin can still issue requests inside the trusted context.

Therefore, critical actions like transfers, email changes, password resets, or privilege updates should use CSRF tokens and reauthentication according to risk alongside `SameSite`.

### How CORS differs from CSRF

CORS controls whether scripts from another origin can read a response. CSRF involves browsers sending credentialed requests that cause side effects. A cross-site request can hit a server and mutate data even when the originating site's JavaScript cannot read the response.

CORS preflights block certain non-simple requests upfront, yet simple requests such as HTML form submissions skip preflight. Never rely on CORS alone as CSRF protection.

### XSS and session theft

Cross-Site Scripting occurs when an attacker injects untrusted scripts into a page executing under the app's origin. Without `HttpOnly`, scripts can read cookies via browser APIs and exfiltrate them. With `HttpOnly`, scripts cannot directly read the session cookie, yet they can still perform authenticated actions inside the logged-in page.

XSS defense requires context-aware output encoding, sanitizing HTML only when strictly required, deploying Content Security Policy, avoiding dangerous DOM APIs, and vetting frontend dependencies. `HttpOnly` is a mitigation, not a substitute for eliminating XSS.

### Session hijacking and replay

Session hijacking happens when an attacker obtains a valid session identifier or token and impersonates the user. Credentials can leak through malware, compromised devices, logs, malicious extensions, untrusted proxies, XSS, or unencrypted transport.

Risk reductions:

- Use HTTPS everywhere and mark cookies `Secure`.
- Set `HttpOnly` to block script access to session cookies.
- Configure `SameSite` and enforce CSRF protection.
- Generate high-entropy session IDs; rotate on login and privilege changes.
- Enforce sensible idle/absolute timeouts and revocation.
- Keep cookies/tokens out of URLs, logs, analytics, and error messages.
- Consider anomaly detection and step-up authentication for sensitive actions.

Binding sessions strictly to IP or User-Agent can add anomaly signals without serving as definitive identity proof. IPs change across mobile networks, NATs, and VPNs; User-Agents are trivial to spoof. Rigid binding risks logging out or locking out legitimate users switching networks.

### Cookie tossing and cookie shadowing

When multiple subdomains can set broad-`Domain` cookies, a compromised subdomain can set a cookie sharing the name of the main app's cookie. Incoming requests then carry duplicate cookie names that server frameworks may parse differently. This is another reason to use host-only cookies, `__Host-` prefixes where suitable, tight scoping, and careful server parser checks.

## 8. Server-side sessions and system scalability

When an application runs across multiple instances, consecutive requests from the same browser may hit different backends. Session design must account for this.

### In-memory sessions on a single instance

The simplest option keeps sessions in process RAM. It is easy to build and fast to access, with notable limits:

- Process restarts wipe sessions.
- Load balancers routing subsequent requests to another instance miss the session.
- Scaling out yields unsynchronized session stores.
- Cluster-wide revocation is hard without a sync channel.

This can suffice for small apps or local development, provided restart and scaling implications are understood.

### Sticky sessions

A load balancer can pin a client to one backend via an affinity cookie or routing key. This cuts cross-instance misses without eliminating local state issues:

- Instance crashes still drop sessions or demand failover.
- Traffic distribution skews if certain clients send heavy traffic.
- Multi-region deployments and rolling updates grow harder.
- A load balancer's sticky cookie differs from the app's login cookie; separate their scope and purpose.

### Shared session store

A common pattern stores sessions in a shared Redis cluster or database:

~~~text
Browser
  |
  | Cookie: __Host-session=<opaque-id>
  v
Load balancer
  |------------------|
  v                  v
App instance A       App instance B
  |                  |
  |---- Shared session store ----|
             Redis / Database
~~~

Every instance queries the same session store, so any instance can serve any request. Design appropriate TTLs, replication, eviction policies, persistence, consistency, and fault tolerance. If the session store becomes unreachable, the application must decide whether to fail closed or degrade safely; never silently accept unverified sessions.

### Storing sessions in a database vs. cache?

| Criterion | Database | In-memory cache such as Redis |
|---|---|---|
| Durability | Configurable persistent storage and recovery | Depends on persistence and config |
| TTL | May require cleanup jobs or indexes | Typically native per-key TTL |
| Latency | Depends on database and workload | Usually low over local network |
| Queryability | Rich queries and auditing | Optimized for key lookups and simple ops |
| Operational risks | Session load competes with core business queries | Eviction, failover, and memory pressure management |

Session stores should hold only the minimum data needed to verify sessions and identify users. Avoid using a cache with uncontrolled eviction as the sole source of critical state if losing records causes unacceptable business impact.

### Stateless tokens: JWT and opaque tokens

Another option is signed access tokens such as JWTs. Servers verify signature, issuer, audience, expiration, and claims without necessarily hitting a session store on every request. This cuts central state lookups, though tokens are harder to revoke immediately before expiry without denylists, introspection, or versioning.

Standard JWS-format JWTs encode headers and payloads in Base64URL; signatures protect integrity without encrypting confidentiality. Anyone holding the token can decode header and payload to read claims; never place passwords, secrets, or sensitive data in the payload assuming signatures hide them. Servers must validate allowed algorithms, signatures, issuer, audience, expiration, and required claims per contract—never merely decode and trust data.

Opaque tokens are purely random strings; resource servers query an authorization server or token store to inspect state. They are simpler to revoke centrally at the cost of network lookups.

| Criterion | Server-side session | Signed self-contained token |
|---|---|---|
| Primary state | Server store | Claims inside token |
| Verification | Look up session and check state | Verify signature and claims |
| Immediate revocation | Easier if every request checks store | Needs denylist, introspection, versioning, or short lifetimes |
| Request overhead | Cookies are usually small | Tokens can be larger |
| Permission updates | Store/session updates immediately | Issued claims may stay stale until expiry |
| Fit | Web apps needing clear logout/revocation | Distributed APIs with matching token policies |

Neither option is automatically more secure. Choose based on revocation needs, scale, latency, service count, key operations, and exposure tolerance.

## 9. Cookies in fetch, APIs, and cross-site login

Browsers attach cookies automatically for matching navigations and requests, while `fetch`/XHR APIs are additionally governed by credentials modes and CORS.

Cookies are credentials automatically attached by the browser when scope and policies align. Conversely, `Authorization: Bearer` is explicitly added by client application code. This alters the CSRF surface: external sites generally cannot read the app's token to forge an `Authorization` header, yet XSS or insecure storage can still leak bearer tokens. No storage choice replaces XSS defense and authorization checks.

With `fetch`, the default credentials mode is `same-origin` in modern browsers. To send credentials to another origin, clients may need `credentials: "include"`; servers must respond with matching CORS headers, including `Access-Control-Allow-Credentials: true` and an explicit `Access-Control-Allow-Origin`—never a wildcard `*` on credentialed responses. If a server selects an origin from an allowlist per request, return `Vary: Origin` so intermediate caches do not reuse CORS responses across origins.

`SameSite` still applies concurrently. `credentials: "include"` does not force browsers to send cookies blocked by `SameSite`, third-party cookie restrictions, or `Domain`/`Path` scope. Nor does CORS bypass `Secure`, `HttpOnly`, or other cookie policies.

Conceptual example:

~~~javascript
fetch("https://api.example.net/profile", {
  method: "GET",
  credentials: "include"
});
~~~

For credentialed cross-origin requests, servers must explicitly allow the origin and credentials under CORS. State-changing requests still require CSRF protection. Never blindly reflect an arbitrary request `Origin` without validating against an allowlist.

Cross-site login flows may redirect through an identity provider. The identity provider's cookies and the application's cookies live in separate scopes, each maintaining its own session. Browser privacy policies and third-party cookie restrictions can affect iframes or silent logins. Modern designs favor top-level redirects or browser-supported mechanisms over brittle third-party cookies.

## 10. Observation and hands-on practice

### Viewing cookies in Developer Tools

In the browser, open Developer Tools and navigate to Application/Storage -> Cookies (menu names vary by browser). Inspect:

- Name and Value.
- Domain and Path.
- Expires/Max-Age.
- Secure and HttpOnly.
- SameSite.
- Partition Key if the browser displays partitioned cookies.
- Which requests sent cookies and which responses set/deleted cookies.

In the Network panel, select a request and inspect Request Headers and Response Headers. Browsers may block or strip cookies per policy; check the Issues tab or blocked-cookie indicators if provided.

Never screenshot or share real session cookies. A cookie value can be equivalent to an active logged-in credential.

### Inspecting with curl

`curl` does not maintain a default persistent cookie jar like a browser, though it can save and send cookies via files:

~~~bash
curl -i -c cookies.txt https://shop.example/login
curl -i -b cookies.txt https://shop.example/account
~~~

- `-c` writes cookies sent by the server into a cookie jar file.
- `-b` reads the cookie jar to send matching cookies with the request.
- `-i` displays response headers so `Set-Cookie` can be observed.

This verifies basic protocol exchange. `curl` does not emulate full browser security models, `SameSite` navigation contexts, third-party cookie policies, Service Workers, or CORS enforcement. Never keep cookie jars containing real credentials in shared folders or commit them to source control.

### Example login response and subsequent request

Post-login response:

~~~http
HTTP/1.1 302 Found
Location: /account
Set-Cookie: __Host-session=opaque-random-id; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
~~~

Subsequent request:

~~~http
GET /account HTTP/1.1
Host: shop.example
Cookie: __Host-session=opaque-random-id
~~~

The server uses the cookie value to look up the session record. If valid, it loads the user context and enforces access permissions. If expired or revoked, the server rejects the session and requires logging in again.

`Cache-Control: no-store` prevents caches from storing this login response. For responses containing account details or personalized content, select cache policies ensuring shared caches never serve one user's data to another. Response caching rules do not replace cookie/session lifecycle management.

### Observation exercises

1. Create a test page with an endpoint setting a cookie using `Path=/`, `Secure`, `HttpOnly`, and `SameSite=Lax`. Inspect it in DevTools and record its attributes.
2. Add `Max-Age` to a cookie and check how the browser shows expiry. Send `Max-Age=0` with matching `Path`/`Domain` to delete it.
3. Set up two subdomains in a lab environment. Compare a host-only cookie with a broad `Domain` cookie and watch which requests carry each.
4. Generate a random server-side session ID, persist a TTL-backed record, and use the cookie to access a profile endpoint.
5. After login, rotate the session ID and replay the old ID. Confirm the old ID is rejected.
6. Log out by revoking the server record and deleting the cookie. Replay the old cookie to verify rejection.
7. Test `SameSite=Lax` and `SameSite=Strict` in a cross-site navigation flow; note differences per browser.
8. Build a state-changing form in a lab and verify CSRF tokens, `Origin` validation, and `SameSite`. Perform this strictly in an environment you control.

## 11. Checklist for secure cookie and session design

Before shipping a login feature, verify:

- Session IDs are generated via CSPRNG with ample entropy, containing no user data and remaining unpredictable.
- Session cookies use HTTPS with appropriate `Secure`, `HttpOnly`, and `SameSite`.
- Host-only cookies are preferred; consider `__Host-` prefix when deployment constraints allow.
- `Domain` and `Path` are minimal; never treat `Path` as a security boundary.
- Server-enforced idle timeouts and absolute timeouts exist.
- Sessions rotate on login, privilege elevation, and major credential changes.
- Logout revokes sessions server-side and deletes cookies with matching scope.
- Authorization is checked on every request; a valid session does not authorize every action.
- State-changing actions carry CSRF protection; do not rely solely on `SameSite` or CORS.
- XSS is mitigated via output encoding/sanitization, CSP, and script controls.
- Session cookies/tokens are never logged in URLs, logs, analytics, or source control.
- Session stores enforce TTLs, access controls, data protection, and fail-safe handling when unavailable.
- Self-contained tokens enforce clear issuer, audience, expiry, key rotation, and revocation policies.
- Users or admins can revoke individual sessions or all sessions upon device loss, password change, or anomaly detection.

## Conclusion

HTTP is stateless at the protocol layer: each request is processed from its own contents and application rules. Cookies let browsers store and automatically transmit data scoped by host/domain, path, lifetime, and security policies. A session ID inside a cookie is normally a key to retrieve server-side state; it should not carry sensitive data or directly trusted privileges.

A solid authentication system manages the full session lifecycle: generating unpredictable IDs, rotating upon authentication, enforcing per-request authorization, bounding idle/absolute timeouts, revoking server-side on logout, and scaling session stores cleanly. `Secure`, `HttpOnly`, `SameSite`, and `__Host-` are valuable defense layers, though they never replace HTTPS, CSRF tokens, XSS defense, authorization, and operational discipline.

When debugging, trace both sides: `Set-Cookie` responses show what the server asked the browser to store; `Cookie` requests show what the browser sent; and the session store shows whether the server still honors the session. These three perspectives distinguish cookie scope bugs, browser policies, session expiration, revocation, and application authorization flaws.
