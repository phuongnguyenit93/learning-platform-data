# SameSite Behavior

**`SameSite`** is an **HTTP cookie** attribute instructing the browser **when to attach a cookie to an HTTP request based on same-site or cross-site context**. The three common modes are **`Strict`**, **`Lax`**, and **`None`**. This attribute is especially important for **session cookies**, applications using cookie-based authentication, and redirect login flows over **OAuth 2.0/OpenID Connect (OIDC)**.

The lesson **"SameSite behavior"** belongs to the **Browser security** chapter of module **SECURITY_TOKEN_SECURITY_FUNDAMENTALS**. Its scope covers trust models and token lifecycles, differences between **JWT/opaque tokens**, **access/refresh/ID tokens**, OAuth 2.0/OIDC authentication and authorization, claims/scope/audience, token storage, and controls against exposed or replayed credentials. This lesson focuses on **cookies auto-sent by the browser**, without equating `SameSite` to JWT signatures, scopes, or token revocation at the Authorization Server.

> **Principle:** `SameSite` is a **site-context CSRF risk-reduction** layer, not a universal firewall for all requests, not an XSS defense, and never a replacement for **CSRF tokens, `Origin` checks, proper HTTP methods, session verification, and audience/scope validation**. A cookie with `SameSite=Strict` can still be sent from a **same-site sibling subdomain** with a different origin.

## 1. Why Does `SameSite` Exist?

Browsers normally attach matching cookies automatically to requests, even when the request is **initiated from another page**. This is convenient for staying logged in, yet enables **Cross-Site Request Forgery (CSRF)** if the server mistakes "the browser sent a session cookie" for "the user intentionally performed the action."

Hypothetical example:

- The user is logged in to `https://wallet.example.test` using a `__Host-session` cookie.
- The user visits `https://malicious.example` controlled by an attacker.
- That page causes the browser to submit a POST form to `https://wallet.example.test/transfers`.
- If the session cookie is auto-sent and the API **does not verify CSRF/Origin**, the server may execute a transaction not intentionally authorized by the user.

`SameSite=Lax` or `Strict` generally **prevents the cookie from being sent on a cross-site POST** like this example. However, it **does not** replace server-side controls: the attacker may reside on a **sibling subdomain** of the same site, exploit a **state-changing GET**, or encounter differing browser policies/limits.

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User Browser
    participant E as malicious.example
    participant W as wallet.example.test

    U->>W: Valid login
    W-->>U: Set-Cookie: session=...; SameSite=Lax; Secure; HttpOnly
    U->>E: Visits attacker-controlled page
    E-->>U: HTML form auto-submits to wallet
    U->>W: Cross-site POST /transfers
    Note over U,W: Lax cookie is typically omitted from cross-site POST
    W->>W: Validate session, Origin, and CSRF token
    W-->>U: Reject request lacking session/CSRF
~~~

The goal of `SameSite` is to reduce **ambient authority**: browsers should not automatically send credential cookies across every cross-site scenario.

## 2. Vocabulary to Distinguish: Site, Origin, and Domain

Understanding `SameSite` accurately depends on distinguishing **same-site** from **same-origin**.

### Origin

An **origin** is defined by the tuple **scheme + host + port**:

~~~text
https://app.example.test
    scheme = https
    host   = app.example.test
    port   = 443 (default)
~~~

Two URLs are **same-origin** only when scheme, host, and port all match. Differing ports are **cross-origin** even with the same hostname.

### Site (Schemeful Same-Site)

In modern cookie behavior, **site** is typically derived from **scheme + registrable domain (eTLD+1)**, accounting for the **Public Suffix List (PSL)**. For example:

~~~text
https://app.example.test      -> site: https://example.test
https://api.example.test      -> site: https://example.test
https://blog.example.test     -> site: https://example.test

http://app.example.test       -> site: http://example.test
https://app.other.test        -> site: https://other.test
~~~

`https://app.example.test` and `https://api.example.test` are **same-site yet cross-origin**. `http://app.example.test` and `https://app.example.test` differ in scheme, so under **schemeful same-site** evaluation they are **cross-site** despite identical hostnames.

**The PSL matters**: for `shop.example.co.uk` and `api.example.co.uk`, the registrable domain is `example.co.uk`, not `co.uk`. Cookies cannot arbitrarily set `Domain=co.uk` merely because both hostnames end with that suffix.

### Comparison Table

| Initiating Page | Request Target | Same-Origin? | Same-Site? |
|---|---|---|---|
| `https://app.example.test` | `https://app.example.test/api` | **Yes** | **Yes** |
| `https://app.example.test` | `https://api.example.test` | **No**, different host | **Yes** |
| `https://app.example.test` | `https://app.example.test:8443` | **No**, different port | **Yes** |
| `https://app.example.test` | `http://app.example.test` | **No**, different scheme | **No** in schemeful model |
| `https://app.example.test` | `https://blog.example.test` | **No** | **Yes** |
| `https://app.example.test` | `https://attacker.other.test` | **No** | **No** |

This is an **explanatory model for typical origins/sites**. For `localhost`, IP addresses, opaque origins, sandboxed iframes, and nested browsing context chains, browsers apply specific rules. Never compute "site" in JavaScript by splitting hostnames on dots.

## 3. Cookies Are Sent Only When Multiple Conditions Hold Simultaneously

`SameSite` is only **one** cookie filter. Browsers evaluate multiple conditions before attaching a cookie:

1. The cookie is stored and **not expired** per `Max-Age`/`Expires`.
2. The request target matches the cookie's **host-only/`Domain`** scope.
3. The request path matches `Path` (yet **Path is not a security boundary**).
4. `Secure` cookies are sent only over secure channels per browser rules.
5. **`SameSite`** rules allow the request in its current site context.
6. **Browser privacy policies**, cookie partitioning/third-party blocking, and storage restrictions may further constrain sending.
7. For `fetch`/XHR, the browser API's **credentials mode** also applies.

~~~mermaid
flowchart TD
    A["Browser prepares HTTP request"] --> B{"Cookie exists and is unexpired?"}
    B -->|"No"| NO["Do not attach cookie"]
    B -->|"Yes"| C{"Domain/host + Path match?"}
    C -->|"No"| NO
    C -->|"Yes"| D{"Secure/scheme compliant?"}
    D -->|"No"| NO
    D -->|"Yes"| E{"SameSite permits request context?"}
    E -->|"No"| NO
    E -->|"Yes"| F{"Credentials mode/privacy policy permits?"}
    F -->|"No"| NO
    F -->|"Yes"| YES["Cookie eligible to be sent"]
~~~

Hence, **`SameSite=None` does not guarantee every request carries the cookie**; **`SameSite=Lax` does not mean cross-origin fetch gets cookies automatically**, and **`HttpOnly` does not control SameSite**.

## 4. `SameSite=Strict`: Send Only in Same-Site Contexts

Example cookie:

~~~http
Set-Cookie: __Host-session=<OPAQUE_SESSION_ID>; Path=/; Secure; HttpOnly; SameSite=Strict; Max-Age=3600
~~~

**`Strict`** requires the request to have a **same-site context**. This generally prevents session cookies from automatically accompanying:

- A user clicking a link from `https://news.other.test` to `https://app.example.test`.
- A POST form on a cross-site page targeting `https://app.example.test`.
- An image/iframe/fetch from a cross-site page hitting an app endpoint.

**UX trade-off:** even a **top-level GET navigation** from another site to the app may **omit a Strict cookie on that first request**. A logged-in user clicking a link from email/news can land on an apparently unauthenticated page; subsequent same-site requests may carry the cookie depending on context.

### Strict Does Not Mean Same-Origin

If a user is on `https://blog.example.test` and the page requests `https://app.example.test`, both addresses are **same-site** despite being **cross-origin**. When the app cookie matches host/path and other checks, `Strict` **does not withhold the cookie solely because of a different subdomain**.

**Therefore Strict is insufficient to block CSRF from an untrusted sibling subdomain.** Stopping that requires checking **exact Origin** on state-changing endpoints, CSRF tokens, and strict trust boundaries between subdomains.

## 5. `SameSite=Lax`: Same-Site Plus Certain Top-Level Navigations

Example:

~~~http
Set-Cookie: __Host-session=<OPAQUE_SESSION_ID>; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=3600
~~~

`Lax` allows cookies on:

1. **Same-site requests** satisfying all other cookie rules.
2. Selected **cross-site top-level navigations** using **safe HTTP methods**, most commonly **GET** via link clicks or main-frame redirects.

`Lax` typically **omits** cookies on:

- **Cross-site form POSTs** (top-level POST is an unsafe method).
- Cross-site `fetch()` or XHR calls that are not top-level navigations.
- Cross-site subresources such as `<img>` and `<script>`.
- Cross-site **iframe navigations**, because they are not top-level browsing contexts.

### Two Common Misconceptions

- "Lax allows cross-site GET" — **only in safe top-level navigation contexts**, not every GET fetch, GET image, or GET iframe.
- "Lax stops all CSRF" — **false**; if an API has a **state-changing GET**, a cross-site top-level GET can still carry the cookie.

**GET/HEAD must adhere to safe HTTP semantics—never use them to transfer funds, delete accounts, or change email addresses.** All state-changing actions need proper methods, CSRF protection, and authorization.

## 6. `SameSite=None`: Allows Cross-Site Contexts but Requires `Secure`

Example:

~~~http
Set-Cookie: __Host-oidc-tx=<RANDOM_CORRELATION_ID>; Path=/; Secure; HttpOnly; SameSite=None; Max-Age=300
~~~

`None` **imposes no restriction based on same-site context**, so the cookie can accompany cross-site POSTs, iframes, subresources, or fetches whenever **cookie, fetch credentials, and browser privacy conditions** allow.

**`SameSite=None` requires `Secure` in modern browsers.** Do not use the following, as browsers may reject the cookie:

~~~http
Set-Cookie: session=demo; SameSite=None; HttpOnly
~~~

`Secure` does not automatically provide HTTPS for a site and **does not encrypt cookie values in databases or local storage**. Local `localhost` exceptions vary across browsers/dev setups; production must use **real HTTPS with valid TLS verification**.

### Never Default All Session Cookies to None

`None` enables sending session cookies **on requests initiated by other sites**, widening the CSRF surface whenever backend defenses are incomplete. Choose it only for an **explicit cross-site requirement**, such as an OIDC `response_mode=form_post` transaction correlation cookie or an approved cross-site widget.

Even with `None; Secure`, browsers may **block third-party cookies** or partition storage. It **does not guarantee** iframe SSO or cross-site cookies work on every browser.

## 7. Omitting SameSite Is Not Equivalent to Explicit `Lax`

If the server sets:

~~~http
Set-Cookie: __Host-session=<OPAQUE_SESSION_ID>; Path=/; Secure; HttpOnly; Max-Age=3600
~~~

**without `SameSite`**, many browsers default to **`Lax`**, yet **the default is not a uniform invariant contract across all browsers**.

Some browsers, notably in Chromium's compatibility behavior, implement **Lax-by-default / Lax-allowing-unsafe**: for cookies **omitting SameSite**, a **cross-site top-level POST** may still carry the cookie if it was set within roughly the **past two minutes**.

| Setting | Cross-Site Top-Level POST | Conclusion |
|---|---|---|
| Explicit `SameSite=Lax` | Typically **omitted** | Use as the intended policy |
| **Omitted SameSite** in Lax-by-default browsers | May be sent during the "recently set cookie" compatibility window | **Never rely on this behavior** |
| `SameSite=None; Secure` | May be sent if browser/policy permits | Must pair with CSRF/Origin checks |
| `SameSite=Strict` | Not sent in cross-site contexts | May impact sign-in/cross-site navigations |

**Never build business logic assuming "they logged in under 120 seconds ago so `form_post` will work."** That is a compatibility mitigation to reduce breakage, not a security design or reliable OIDC behavior.

**Recommendation:** declare **`SameSite` explicitly**, then test real cross-site interactions on target browsers/versions.

## 8. Cookie Behavior Matrix by Request Context

Assume the cookie belongs to `https://app.example.test` and **host/path, HTTPS, cookie lifetime, and browser privacy** conditions are met. For **explicit Lax**, the table summarizes expected behavior.

| Initiating Page / Context | Request to App | `Strict` | `Lax` | `None; Secure` |
|---|---|---|---|---|
| Same-origin app | `fetch("/api/me")` GET | **Sent** | **Sent** | **Sent** |
| Same-site sibling `https://blog.example.test` | Top-level GET to app | **Sent** | **Sent** | **Sent** |
| Same-site sibling over HTTPS | Form POST to app | **Sent** | **Sent** | **Sent** |
| Cross-site `https://other.test` | Top-level GET to app | **No** | **Sent** | **Sent** |
| Cross-site `https://other.test` | Top-level form POST to app | **No** | **No** | **May be sent** |
| Cross-site `https://other.test` | `<img src="...">` GET to app | **No** | **No** | **May be sent** |
| Cross-site `https://other.test` | `<iframe src="...">` to app | **No** | **No** | **May be sent** |
| Cross-site `https://other.test` | `fetch()` GET/POST with `credentials: "include"` | **No** | **No** | **May be sent** |
| `http://blog.example.test` | Request to HTTPS app (schemeful mismatch) | **No** | Depends on safe top-level navigation | **May be sent** |

**"May be sent"** means SameSite does not block it, **not a guarantee** the browser will send it; third-party blocking, partitioning, Fetch credentials, and cookie Domain/Path still apply. In practice, redirect chains, iframe ancestors, and browser differences affect site-context calculation; test in real browsers.

## 9. Top-Level Navigations vs. `fetch`, Subresources, and Iframes

This distinction determines `Lax` behavior.

~~~mermaid
flowchart TD
    A["Request initiated from a DIFFERENT site"] --> B{"Top-level navigation?"}
    B -->|"Yes"| C{"Safe HTTP method, typically GET?"}
    C -->|"Yes"| D["SameSite=Lax may be sent"]
    C -->|"No, e.g., POST"| E["SameSite=Lax is omitted"]
    B -->|"No: fetch, img, iframe..."| E
    A --> F["SameSite=Strict omitted if cross-site"]
    A --> G["SameSite=None has no site restriction; still needs Secure/privacy/credentials"]
~~~

### Concrete Examples

- Clicking a link from `https://search.other.test` → `https://app.example.test/account`: this is a **cross-site top-level GET**. Lax may accompany it; Strict generally does not.
- An attacker page embeds `<img src="https://app.example.test/delete?id=1">`: **subresource GET**; Lax/Strict are withheld in cross-site contexts. However, **a GET endpoint with side effects is still a bug** even though the cookie is blocked here.
- An attacker page executes `location.href = "https://app.example.test/delete?id=1"`: **top-level GET**; Lax may be sent. This shows **Lax does not protect unsafe GETs**.
- An attacker page auto-submits `<form method="POST" ...>` to the app: **cross-site top-level POST**; explicit Lax is typically withheld.
- An `iframe` inside a cross-site page loads the app: **iframe navigation**, not top-level; Lax is typically withheld.

**Redirect nuance:** a redirect chain can affect the HTTP method and cross-site context evaluation. HTTP **303** typically switches to GET, whereas **307/308** preserve the method; **302** has historical variations. **Never try to manipulate redirects to "trick SameSite"**; design authentication flows per protocol and test the entire redirect chain.

## 10. Same-Site Does Not Mean Trusted-Origin

A major risk is **sibling subdomain takeover or XSS on a subdomain**.

~~~text
https://app.example.test       // payment system
https://blog.example.test      // blog/CMS under the same registrable domain
https://legacy.example.test    // older, loosely controlled app

All three share site:
    https://example.test

If blog suffers XSS or subdomain takeover:
    Requests from blog to app are same-site yet cross-origin.
    SameSite=Strict or Lax DOES NOT automatically block app cookies.
~~~

An attacker can cause the browser to submit a POST form **from the sibling subdomain**. The `app.example.test` `__Host-session` cookie can still attach to the request **to app** if other checks pass, even though **blog cannot read the host-only cookie**.

### Proper Mitigations

1. Validate **exact `Origin`** on state-changing browser requests—for example, accept only `https://app.example.test`, never wildcard `*.example.test`.
2. Use a session-bound **CSRF token** or a properly cryptographically bound double-submit pattern.
3. Isolate untrusted applications onto a **separate registrable domain** whenever feasible.
4. Use **host-only** cookies (no `Domain`), `Secure`, `HttpOnly`, and the `__Host-` prefix.
5. Never configure broad wildcard subdomain CORS.
6. Control XSS/CSP, subdomain takeovers, and third-party JavaScript.

**`SameSite=Strict` does not define an origin-level trust boundary.** This is a critical point when designing micro-frontends and multiple applications under one domain.

## 11. SameSite, CSRF, and XSS Are Separate Problems

| Risk | Behavior | How Does SameSite Help? | What Else Is Needed? |
|---|---|---|---|
| **Cross-site form CSRF** | Unknown site makes browser send POST with session cookie | Lax/Strict typically withholds cookie | CSRF token, Origin check, HTTP methods |
| **Same-site sibling CSRF** | Compromised blog sends POST to app | **Insufficient**, because same-site | Exact Origin + CSRF, host isolation |
| **XSS in the app itself** | Malicious script runs **same-origin** | **Does not block authenticated requests** | Output encoding, CSP, template safety, minimize JS |
| **Cookie theft via JS** | Script reads `document.cookie` | SameSite **does not prevent** | `HttpOnly` for session cookies, XSS defenses |
| **CSRF via unsafe GET** | Attacker opens side-effecting top-level GET | Lax **may attach cookie** | Safe GETs, CSRF/method policy |
| **Token replay at RS** | Attacker steals Bearer access token and calls API | SameSite **does not protect Authorization header tokens** | Token validation/PoP, audience, revocation |
| **OIDC login CSRF** | Authorization callback is unbound | SameSite only assists cookie routing | `state`, PKCE, nonce/issuer/redirect binding |

**`HttpOnly` stops JavaScript from reading cookies via `document.cookie`, yet same-origin XSS can still issue `fetch`/form requests to which the browser attaches cookies**. Never claim "`HttpOnly + Strict` blocks all XSS."

## 12. `SameSite` Differs from `Same-Origin Policy` and CORS

A practical example:

~~~text
Frontend: https://app.example.test
Backend:  https://api.example.test

=> SAME-SITE (https://example.test)
=> CROSS-ORIGIN (different host)
~~~

For a cookie set by the API server on `api.example.test`, `SameSite=Lax` **does not block** requests from frontend to API because both are same-site. However, `fetch` defaults to **`same-origin` credentials mode**, so cross-origin fetches **do not send cookies automatically**.

Must be opted in explicitly:

~~~javascript
const response = await fetch(
  "https://api.example.test/account",
  {
    method: "GET",
    credentials: "include" // Cross-origin cookie, if policy permits.
  }
);

if (!response.ok) {
  throw new Error("Request failed");
}
~~~

The API server may need valid CORS headers for the approved frontend:

~~~http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

**Never use** `Access-Control-Allow-Origin: *` when returning credentialed CORS responses.

### What CORS Does Not Do

- CORS primarily governs **whether cross-origin scripts may read responses and issue certain browser requests**. It **does not replace CSRF defenses**.
- A **simple form POST** can be dispatched by the browser without JavaScript reading responses or triggering `fetch` preflights. The server can still **execute side effects before scripts are blocked from reading the response**.
- `credentials: "include"` **does not override `SameSite=Lax/Strict`** in cross-site contexts, does not override cookie expiry/Domain/Path, and does not bypass third-party cookie blocking.
- CORS may allow **cross-origin same-site** fetches, yet the **CSRF Origin policy** must allow origins intentionally rather than trusting every sibling subdomain automatically.

## 13. Cookie `Domain`, `Path`, `Secure`, and `HttpOnly`

Example secure host-only cookie for the app:

~~~http
Set-Cookie: __Host-session=<OPAQUE_RANDOM_SESSION_ID>; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=3600
~~~

Omitting `Domain` makes the cookie **host-only**: `app.example.test` receives the cookie, while `blog.example.test` does not receive it directly. **However**, the browser can still send that cookie **to app** on requests initiated from blog because they are same-site.

If configured as:

~~~http
Set-Cookie: session=<OPAQUE_ID>; Domain=example.test; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

the cookie can be sent to matching subdomains like `app.example.test` and `blog.example.test`. That **broadens credential scope**; never do it merely for "easy integration" when apps have differing trust levels. A leading dot `Domain=.example.test` is legacy syntax normally ignored by browsers; it **creates no extra boundary**.

| Attribute | What It Restricts | What It Cannot Do |
|---|---|---|
| `Domain` / host-only | Which hosts receive the cookie | Does not verify which site initiated the request |
| `Path` | Which paths trigger attaching the cookie | **Not** access control between apps on the same host |
| `Secure` | Sends only over HTTPS/secure transport per browser rules | Does not stop XSS/CSRF or encrypt cookie values |
| `HttpOnly` | JavaScript cannot read cookie directly | Does not stop XSS from sending cookie-bearing requests |
| `SameSite` | Permitted cross-site request contexts | Does not replace Origin checks, CSRF tokens, or authz |
| `Max-Age` / `Expires` | Client-side cookie lifetime | Does not invalidate server-side sessions or refresh tokens |

**Never store raw refresh tokens or JWT access tokens directly in cookies solely because Secure/HttpOnly/SameSite are set** without analyzing threat model, session binding, rotation, domain, CSRF, and lifetime. A **BFF session cookie + server-held tokens** model is usually cleaner to govern for web apps calling OAuth APIs.

## 14. The `__Host-` Cookie Prefix Constrains Domain Scoping

In browsers supporting cookie prefixes, `__Host-` requires:

1. The cookie is set from an **HTTPS/secure origin**.
2. `Secure` is present.
3. `Path=/` is set.
4. **No `Domain` attribute** is present.

~~~http
Set-Cookie: __Host-session=<OPAQUE_ID>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

**Invalid** example:

~~~http
Set-Cookie: __Host-session=<OPAQUE_ID>; Domain=example.test; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Prefix-supporting browsers **reject** a `__Host-` cookie containing `Domain`. This mitigates certain subdomain cookie-injection/overwriting bugs. It **does not** stop same-site requests from sibling subdomains and older browsers may not enforce prefixes uniformly.

Other prefixes:

- **`__Secure-`**: requires `Secure` and a secure origin, but allows `Domain`.
- **`__Host-Http-`** (on supporting browsers): combines `__Host-` constraints with `HttpOnly` to assert the cookie came from `Set-Cookie`, not JavaScript.

**Prefixes are defense-in-depth**. The server must still validate session IDs, rotate sessions after login/privilege changes, enforce expiration/revocation, and apply Origin/CSRF policies.

## 15. OAuth 2.0/OIDC Authorization Code + PKCE: GET Callbacks

A web app using OIDC Authorization Code + PKCE:

~~~mermaid
sequenceDiagram
    autonumber
    actor U as Browser
    participant RP as app.example.test
    participant OP as login.idp.other.test

    U->>RP: Start login
    RP-->>U: Set-Cookie session=...; SameSite=Lax
    RP-->>U: 302 /authorize?client_id=...&state=...&code_challenge=...
    U->>OP: Top-level navigation to OP
    OP->>U: Login + consent
    OP-->>U: 302 Location: https://app.example.test/callback?code=...&state=...
    U->>RP: Top-level cross-site GET /callback
    Note over U,RP: Lax cookie can travel on GET callback
    RP->>RP: Check state, issuer, redirect URI, PKCE transaction
    RP->>OP: POST /token + code_verifier (server-to-server)
    OP-->>RP: ID token + access token
    RP->>RP: Verify ID token; rotate/create app session
~~~

With **`response_mode=query`** callbacks (top-level GET), `SameSite=Lax` session/correlation cookies usually work properly provided:

- The cookie has exact host/path scoping and has not expired.
- The transaction has a **random `state`** bound to the browser session, **PKCE S256**, and exact issuer/redirect URI checks.
- The OP callback **does not** rely on `SameSite` as the sole login-CSRF defense.
- The RP validates ID token `iss`/`aud`/`exp`/`nonce` (when nonce is used) and other OIDC checks.
- Authorization codes, `code_verifier`, and ID/access/refresh tokens are never logged.
- The session ID is **rotated** or newly created post-login as appropriate.

**`SameSite=Strict` can drop correlation/session cookies on the cross-site GET callback**; if the RP relies on that cookie to look up `state`, the flow may fail. Never disable `state`/PKCE to "fix" cookie loss.

## 16. OIDC `response_mode=form_post`: POST Callbacks Are Different

An OP can return the authorization response via a **form POST** from the OP's page to the RP's callback.

~~~http
POST /oidc/callback HTTP/1.1
Host: app.example.test
Content-Type: application/x-www-form-urlencoded

code=<AUTHORIZATION_CODE>&state=<RANDOM_STATE>
~~~

Because this is a **cross-site top-level POST** from OP to RP:

- `SameSite=Strict`: does not send session/correlation cookies on cross-site requests.
- Explicit `SameSite=Lax`: typically **does not send** cookies because POST is not a safe method.
- `SameSite=None; Secure`: cookie **may** be sent per browser privacy/transport/host rules.

### Designing Without Setting Every Session Cookie to None

One approach uses a **dedicated OIDC transaction cookie** with a very short TTL:

~~~http
Set-Cookie: __Host-oidc-tx=<STRONG_RANDOM_TRANSACTION_ID>; Path=/; Secure; HttpOnly; SameSite=None; Max-Age=300
~~~

This cookie must **only correlate the authorization transaction**, never grant API access. The RP matches the callback's `state` against the server-side state bound to the transaction, validates issuer, PKCE, and OIDC claims, then **deletes the transaction cookie** and creates/rotates the **app session (`SameSite=Lax`/`Strict` per policy)**.

**For concurrent login tabs**, a single fixed transaction cookie name can be overwritten; use a transaction ledger, per-state cookies, or concurrency-safe design instead of one mutable global `state`.

**Do not guarantee `None` alone makes `form_post` work on every browser.** Third-party/privacy policies, proxies, and browser redirect/form handling require testing. Choose `response_mode=query` when compatible with the OIDC provider and threat model, without switching response modes outside registration/profile rules.

## 17. `state`, `nonce`, PKCE, and SameSite Solve Distinct Problems

| Control | What It Prevents / Checks | What It Does Not Replace |
|---|---|---|
| **`SameSite`** | Certain cross-site requests auto-carrying cookies | Does not validate authorization responses or stop XSS |
| **`state`** | Binds OAuth callback to client's authorization transaction | Does not encrypt or keep access tokens secret |
| **PKCE S256** | Binds authorization code to verifier at token endpoint | Does not replace `state`, issuer, or redirect URI policies |
| **OIDC `nonce`** | Binds ID token/authorization response per profile | Does not replace signature, `iss`/`aud` checks |
| **Issuer / AS mix-up defense** | Prevents sending code to wrong token endpoint or accepting wrong AS callback | Does not replace cookie security |
| **CSRF token / Origin** | Protects cookie-authenticated state-changing endpoints | Does not replace OAuth token validation at the RS |
| **`Secure` / `HttpOnly`** | Protects transport / JS cookie-read path | Does not enforce audience/scope |

**Common mistake:** because an OIDC callback needs a `SameSite=None` cookie, teams **set `None` on every session cookie and remove CSRF middleware**. That widens the attack surface without fixing the real issue: **separate transaction cookies from session cookies**, keep state/PKCE, and enforce Origin/CSRF on app endpoints.

Do not blindly apply a rigid "allow only app origin" check to an **OIDC `form_post` callback**, since the request genuinely arrives from a **trusted OP origin**. The callback endpoint needs its **own policy**, validating `state`, issuer, PKCE, and bindings rather than rejecting all cross-origin POSTs or allowing all POSTs blindly.

## 18. Token Storage: Session Cookies, BFF, and SPA Bearer

Three patterns appear frequently:

| Model | What Does the Browser Hold? | Can CSRF Happen? | Risks to Manage |
|---|---|---|---|
| **BFF / server session** | Opaque **`HttpOnly` session cookie**; OAuth tokens stay server-side | **Yes**, because cookies auto-send | SameSite + CSRF/Origin, session fixation, BFF token vault |
| **SPA with in-memory access token** | JS-managed access token sent explicitly in `Authorization: Bearer` | Not via the same **ambient cookie** path if API avoids cookie auth | XSS/token exfiltration, CSP, audience/scope, RT storage |
| **SPA storing raw JWT/RT in Web Storage** | Tokens readable by origin JavaScript | Cookie SameSite **does not protect those tokens** | XSS can extract tokens; hard to revoke/limit lifetime |
| **SPA + backend session cookie** | Similar to BFF in the browser | **Yes** | Cookie policies, CSRF, and backend authz |

`SameSite` applies **only to cookies**. It **does not restrict** a Bearer token stolen by an attacker and sent in an `Authorization` header from another machine. Tokens still need **signature/issuer/audience/scope/expiry** validation, safe storage, rotation/revocation, and sender-constraining when needed.

A BFF keeping refresh tokens server-side and issuing a browser **short-lived, Secure + HttpOnly + Lax session cookie** significantly lowers direct JavaScript token extraction. Still, the BFF **must defend against CSRF**, control CORS, enforce session lifetimes, and perform object-level authorization.

## 19. Embedded Widgets, Third-Party Cookies, and `Partitioned` (CHIPS)

An application embeds a widget:

~~~text
Top-level: https://merchant-a.other.test
Iframe:    https://widget.example.test

Top-level: https://merchant-b.third.test
Iframe:    https://widget.example.test
~~~

These are **cross-site embedded contexts**. `SameSite=Lax` will not work if the widget needs cookies inside cross-site iframes. `SameSite=None; Secure` satisfies SameSite checks, yet **third-party cookie restrictions** may still block it.

**CHIPS / `Partitioned` cookies** (in supporting browsers) key third-party cookies by **top-level site partition key**, preventing a third-party cookie from being shared across top-level sites.

~~~http
Set-Cookie: __Host-widget_session=<OPAQUE_ID>; Path=/; Secure; HttpOnly; SameSite=None; Partitioned; Max-Age=900
~~~

- `Partitioned` requires `Secure`.
- A cookie partitioned under Merchant A is not shared by default under Merchant B.
- `Partitioned` **does not** bypass CORS, disable CSRF, or override every browser privacy control.
- Do not assume all browsers support identical CHIPS/Storage Access API rules or follow a single third-party-cookie phase-out schedule.
- For embedded authentication, prefer **top-level OAuth redirects/BFF** architectures when feasible rather than relying on silent third-party iframe cookies.

**Never use CHIPS as a "way to enable global SSO."** Cookie partitioning intentionally isolates login state **per top-level site**.

## 20. Explicit Spring Boot Session Cookie Configuration

In a Spring Boot servlet application supporting these session cookie properties (verify your exact version and session store), configure:

~~~yaml
server:
  servlet:
    session:
      cookie:
        name: __Host-session
        secure: true
        http-only: true
        path: /
        same-site: lax
~~~

**Production assumptions:** the app is served over **HTTPS**, the cookie has **no `Domain`**, a trusted session store is used, and reverse proxies/forwarded headers are securely configured.

### Four Post-Deploy Checks

1. Browser DevTools/Network shows the **actual `Set-Cookie`** carries `SameSite=Lax; Secure; HttpOnly; Path=/` and exact name/prefix.
2. Spring Boot/Spring Security/Spring Session or API gateways **do not overwrite** `Set-Cookie` with different attributes.
3. The `__Host-session` cookie omits `Domain`, sets `Path=/`, and uses HTTPS.
4. Authenticated state-changing APIs remain protected by **Spring Security CSRF protection**, not Lax alone.

**TLS-terminating reverse proxies** can make the backend think requests arrived over HTTP if forwarded headers are misconfigured. Never "fix" this by turning off `Secure` on production cookies; configure trusted proxies and HTTPS metadata per framework/network topology.

### Illustrative Spring Security Servlet Config

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

import static org.springframework.security.config.Customizer.withDefaults;

public class BrowserSecurityConfig {
    @Bean
    SecurityFilterChain browserFilterChain(HttpSecurity http)
            throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/public/**").permitAll()
                .anyRequest().authenticated()
            )
            // Do not disable CSRF for browser cookie sessions:
            .csrf(withDefaults())
            // Works only when OAuth2 Client registration is configured:
            .oauth2Login(withDefaults());

        return http.build();
    }
}
~~~

**This configuration is illustrative**, not a complete login system: you must configure OAuth client/redirect URIs, OIDC state/PKCE, authorization, cookie handling, and exception policies. Purely **Bearer-only** APIs with no cookie auth may use a different CSRF policy; never copy `csrf().disable()` across an entire mixed browser/API application.

## 21. Java/Spring: Issuing and Clearing a Custom Host-Only Session Cookie

If an application **manages a custom session ID** directly (without a framework Session Repository managing its own cookie), `ResponseCookie` provides explicit configuration:

~~~java
import java.time.Duration;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseCookie;

public final class SessionCookieExample {
    private static final String NAME = "__Host-session";

    // sessionId must be an opaque random ID securely generated by backend,
    // with server-side state already created. Never accept from client input.
    public static void setSessionCookie(
            HttpServletResponse response,
            String serverGeneratedSessionId
    ) {
        ResponseCookie cookie = ResponseCookie.from(
                    NAME, serverGeneratedSessionId)
                .secure(true)
                .httpOnly(true)
                .path("/")
                .sameSite("Lax")
                .maxAge(Duration.ofHours(1))
                // Omit .domain(...) to enforce host-only.
                .build();

        response.addHeader(HttpHeaders.SET_COOKIE, cookie.toString());
        response.setHeader("Cache-Control", "no-store");
    }

    public static void clearSessionCookie(
            HttpServletResponse response
    ) {
        ResponseCookie expired = ResponseCookie.from(NAME, "")
                .secure(true)
                .httpOnly(true)
                .path("/")
                .sameSite("Lax")
                .maxAge(Duration.ZERO)
                .build();

        response.addHeader(
                HttpHeaders.SET_COOKIE,
                expired.toString()
        );
        // Must also invalidate server-side session.
    }

    private SessionCookieExample() {}
}
~~~

**Do not run both this code and Spring Session issuing cookies with the same name.** Pick **one** authoritative session manager. `clearSessionCookie` deletes only the matching cookie in the current browser; it **does not automatically revoke backend sessions, AS refresh-token families, or Resource Server JWT access tokens**.

### Token Lifecycle Emphasis

On logout, login, or password change, the system must define:

- Which server-side sessions are revoked, and whether session IDs are rotated.
- Whether refresh tokens/grants are revoked per RFC 7009 or AS policy.
- Whether already-issued JWT access tokens are checked for revocation at the RS or remain valid until `exp`.
- Cookie `SameSite` affects only **browser cookie transmission**, **not** token `active`/`exp`/`aud` state.

## 22. Frontend `fetch`: Credentials, CORS, and CSRF Tokens

When `https://app.example.test` calls an API at `https://api.example.test` using the **API's host session cookie**, the two origins differ yet are same-site. The client must explicitly pass `credentials:"include"` for the browser to attach eligible cookies:

~~~javascript
async function updateProfile(profile, csrfTokenFromServer) {
  const response = await fetch(
    "https://api.example.test/account/profile",
    {
      method: "POST",
      mode: "cors",
      credentials: "include",
      headers: {
        "Content-Type": "application/json",
        // CSRF token must be supplied by backend via a trusted channel.
        "X-CSRF-Token": csrfTokenFromServer
      },
      body: JSON.stringify(profile)
    }
  );

  if (!response.ok) {
    throw new Error("Profile update rejected");
  }
  return await response.json();
}
~~~

On the API/gateway, configure CORS with an **exact-origin allowlist**, only required methods/headers, credentials enabled only when needed, and **CSRF/Origin validation** in middleware:

~~~http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Access-Control-Allow-Headers: Content-Type, X-CSRF-Token
Access-Control-Allow-Methods: GET, POST
Vary: Origin
~~~

**Notes:**

- JSON requests with custom headers trigger preflight; the server must handle `OPTIONS` per CORS policy.
- **A passing preflight does not replace CSRF tokens** for cookie-auth apps. Simple requests like HTML forms need no preflight yet still trigger side effects if the backend is weak.
- `HttpOnly` session cookies **need not** and **cannot** be read via `document.cookie`. The CSRF token is a **separate** anti-CSRF value delivered safely by the backend via HTML/meta tag/JSON endpoint per framework.
- Never pull `csrfTokenFromServer` from a query string or untrusted origin.
- If the API call is truly **cross-site**, `SameSite=Lax` will not be sent on `fetch`, even with `credentials: include` and CORS enabled. Redesign the topology/session or verify an explicit need for `None; Secure`.

## 23. CSRF Defense-in-Depth: Origin, Tokens, and Fetch Metadata

For a cookie-authenticated endpoint like `POST /account/change-email`, a robust defense stack typically includes:

1. Validate **HTTP method** and semantics: `GET` never mutates state.
2. Verify an active, unrevoked **session** and user/tenant/object permissions.
3. Validate the framework **CSRF token** (synchronizer token or session-bound signed double-submit).
4. Enforce an **exact `Origin` match** against approved frontend origins for state-changing browser requests; define an explicit policy when `Origin` is absent.
5. Use **`Sec-Fetch-Site`** and Fetch Metadata headers as a secondary layer, rejecting unsafe cross-site requests outside explicitly approved callbacks/flows.
6. Keep **`SameSite=Lax`/`Strict`** aligned with UX without loosening to `None` indiscriminately.
7. Never let untrusted sibling subdomains pass Origin checks automatically.

High-level logic example:

~~~text
if request.method in {POST, PUT, PATCH, DELETE}:
    require authenticated server-side session
    require valid CSRF token bound to this session
    require Origin == one of explicitly allowed origins
        (or apply documented legacy/non-browser fallback)
    if Sec-Fetch-Site == "cross-site":
        reject unless request is an explicitly modeled
        protocol callback with its own state/binding checks
    enforce user/tenant/object authorization

perform change only after all checks pass
~~~

**`Sec-Fetch-Site` is not identical to Origin**: its typical values are `same-origin`, `same-site`, `cross-site`, or `none`. A malicious sibling subdomain sends **`same-site`**, so never "allow all `same-site` requests" for state-changing browser APIs.

**Headers may be absent** (legacy clients, some non-browser integrations). Never auto-allow requests just because a header is missing; define fallbacks per endpoint type, auth model, and CSRF contract. Browser headers are also unsigned and spoofable by non-browser clients, so they **never** replace authentication/authorization.

## 24. Threat Modeling: What Does SameSite Block vs. Miss?

| Scenario | What the Attacker Controls | Does SameSite Help? | Decisive Control |
|---|---|---|---|
| **A. Cross-site form POST** | Page `https://evil.other.test`, user logged in to app | Lax/Strict typically withholds cookie | CSRF token, Origin |
| **B. Cross-site top-level GET** | Link/redirect to mutating GET | Lax may still send cookie | No mutations via GET |
| **C. Same-site sibling CSRF** | XSS/takeover on `blog.example.test` | Strict/Lax **insufficient** | Exact Origin + CSRF |
| **D. Same-origin XSS** | Script executes in `app.example.test` | SameSite does not prevent | XSS/CSP, encoding, least privilege |
| **E. Cross-site iframe** | External site embeds widget | Lax/Strict typically blocks cookie | None+Secure when needed, CHIPS, origin checks |
| **F. OAuth GET callback** | Redirect OP→RP | Lax usually accompanies top-level GET | State, PKCE, issuer, session binding |
| **G. OIDC form_post** | Form POST OP→RP | Lax may be omitted | Dedicated None+Secure transaction cookie, flow checks |
| **H. Stolen Bearer token** | Attacker holds raw AT | SameSite does not apply to headers | Audience, expiry, PoP, revocation |
| **I. JWT ID-as-access confusion** | Wrong-purpose token from same issuer | SameSite does not solve | `typ`, `iss`, `aud`, token use |
| **J. Third-party cookie blocking** | Browser privacy settings | None does not guarantee delivery | Top-level flow, CHIPS if suitable, browser tests |
| **K. Session fixation** | Attacker tries to plant session cookie | Prefix helps; SameSite insufficient | Server session rotation + host-only cookie |
| **L. Logout CSRF** | Other site triggers logout URL | Lax GET may carry cookie | Logout POST + CSRF or proper protocol flow |
| **M. Cross-origin fetch** | Frontend on sibling subdomain | SameSite may permit | Fetch credentials + CORS + Origin |
| **N. HTTP→HTTPS scheme mismatch** | Same registrable domain, different scheme | Schemeful same-site treats as cross-site | End-to-end HTTPS + expected origins |

**For OIDC login CSRF**, an attacker may try forcing the victim into **the attacker's account** if the RP fails to bind authorization responses to a transaction initiated by the victim's browser. `SameSite` does not prove `state` validity; always defend against login CSRF at the OAuth/OIDC layer.

## 25. Case Study: Same-Site CMS Makes `Strict` Insufficient

Suppose a company operates:

~~~text
https://pay.example.test
    /settings/payout
    Session cookie: __Host-session; SameSite=Strict

https://blog.example.test
    CMS managed by marketing team,
    allowing third-party plugins.
~~~

A CMS plugin XSS gives an attacker control over `blog.example.test`. Sharing scheme and registrable domain makes both apps **same-site**.

### Attack Path When Backend Relies Only on SameSite

1. User logs in to `pay.example.test`; browser stores host-only Strict session cookie.
2. User visits `blog.example.test`, and the malicious page builds an HTML POST form targeting `https://pay.example.test/settings/payout`.
3. The request hits **pay.example.test** in a **same-site** context; pay's host-only cookie **can be attached** even though **blog cannot read the cookie**.
4. Pay backend checks only the cookie and `SameSite=Strict`, **with no Origin/CSRF checks**.
5. Without object/step-up authorization, payout settings can be altered against the user's intent.

### Defense Path

1. Pay cookie is **host-only `__Host-session`, `Secure; HttpOnly; SameSite=Strict`**.
2. `POST /settings/payout` requires **`Origin: https://pay.example.test`**, rejecting `https://blog.example.test`.
3. Endpoint requires a **session-valid CSRF token** plus recent re-authentication for payout settings.
4. Any legitimate cross-origin frontend is allowlisted **specifically per origin**, never by wildcard registrable domain.
5. Browser Fetch Metadata plus app telemetry flag suspicious `Sec-Fetch-Site: same-site` requests, **without replacing Origin**.
6. API verifies tenant/user permissions, logs audits, and alerts on changes.
7. Move untrusted CMSs to a **separate site** if architecture permits.

**Case takeaway:** "Strict cookie" is a solid layer, yet **site boundaries are wider than origin boundaries**. Subdomain layout is a **security decision**, not just DNS configuration.

## 26. Troubleshooting SameSite in Real Browsers

| Symptom | Likely Cause | Diagnostic Step |
|---|---|---|
| Cookie missing after OP login | `Strict` dropped on cross-site GET callback | Inspect DevTools Cookies/SameSite; consider Lax + state/PKCE |
| OIDC `form_post` loses session/state | Cross-site POST callback with Lax | Dedicated `None;Secure` transaction cookie, callback binding |
| `SameSite=None` cookie rejected by browser | Missing `Secure` or HTTP in production | HTTPS + Secure; check cookie rejection reason |
| SPA calling sibling API lacks cookie | Cross-origin fetch defaults to `credentials:"same-origin"` | `credentials:"include"` + CORS policy |
| CORS blocked despite API 200 | Credentials with `Access-Control-Allow-Origin:*` or missing ACAC | Exact origin, `Access-Control-Allow-Credentials:true` |
| `None` cookie still missing in iframe | Browser third-party blocking/storage partitioning | Test browser privacy; CHIPS/top-level flow when needed |
| Strict cookie still sent from sibling blog | Same-site is not same-origin | Exact Origin/CSRF, not Strict alone |
| Lax cookie sent on cross-site GET | Top-level safe navigation allowed by Lax | Non-mutating GETs, CSRF policy |
| Cross-site POST carries cookie right after login | Cookie **omitted SameSite**, triggering Lax-allowing-unsafe in some browsers | Set explicit Lax, never rely on 2-minute exception |
| Session cookie leaked to subdomains | `Domain=example.test` | Host-only + `__Host-`, drop Domain |
| Browser reports `__Host-` cookie invalid | Includes Domain, lacks Secure, or lacks Path=/ | Fix prefix constraints |
| `Secure` cookie not set behind TLS proxy | Wrong backend/proxy HTTPS metadata, response seen as HTTP | Configure TLS and trusted forwarded headers |
| Cookie still works after logout | Server did not revoke session, browser retains credential | Server-side revocation; cookie deletion matching Name/Path/Domain |
| CSRF fails on legitimate request | Session mismatch on CSRF token, misconfigured Origin | Trace transaction; never disable CSRF site-wide |
| Works in Chrome, fails in Safari/Firefox | Browser cookie/privacy differences | Test compatibility and avoid 3PC assumptions |
| GET/POST redirects yield differing outcomes | 303/307/308, initiator context, nested frames | Inspect network waterfall, target method/Origin/initiator |

### DevTools/Network Checklist

- **Request URL, initiator/origin, and HTTP method**, top-level vs. iframe/fetch.
- Actual **`Cookie`** header sent to server; DevTools rejection reasons for excluded cookies.
- Actual **`Set-Cookie`** header (not just application YAML): `SameSite`, `Secure`, `HttpOnly`, `Domain`, `Path`, lifetime.
- Browser **third-party cookie settings**, partition key, iframe context, and storage restrictions.
- `Origin`, `Sec-Fetch-Site`, `Sec-Fetch-Mode`, `Sec-Fetch-Dest`, and CORS response headers.
- OAuth/OIDC callback `state`/issuer/redirect binding and response mode, **never logging raw codes/tokens**.
- Session existence, unrevoked state, and server-side CSRF/authorization checks.

**Never export production HAR files containing raw session cookies, ID/access/refresh tokens, authorization codes, or OAuth client secrets into public tickets or chats.** Use staging canary credentials and redact before sharing.

## 27. SameSite Behavior Test Matrix

| Test | Scenario | Expected Result |
|---|---|---|
| **T1 — Strict same-origin** | App sends POST within its own origin | Strict cookie eligible; CSRF check still runs |
| **T2 — Lax same-origin** | Internal app GET/POST | Lax cookie eligible |
| **T3 — None same-origin** | `None;Secure` cookie in app | Cookie eligible if other policies pass |
| **T4 — Strict cross-site GET** | External link→app top-level GET | Strict omitted |
| **T5 — Lax cross-site GET** | External link→app top-level GET | Lax may be sent |
| **T6 — Lax cross-site POST** | External HTML form POST→app | Explicit Lax omitted |
| **T7 — Strict cross-site POST** | External form POST→app | Strict omitted |
| **T8 — None cross-site POST** | `None;Secure` session cookie | May be sent, yet server rejects on CSRF/Origin failure |
| **T9 — Lax cross-site image** | External `<img>` GET→app | Lax omitted |
| **T10 — Lax cross-site iframe** | External iframe→app | Lax omitted |
| **T11 — None third-party iframe** | `None;Secure` cookie | May be sent or blocked by 3PC/privacy policy |
| **T12 — Schemeful site** | HTTP sibling→HTTPS app | Cross-site under schemeful model |
| **T13 — Same-site sibling POST** | HTTPS blog sibling→HTTPS app | Strict/Lax may be sent; CSRF/Origin rejects |
| **T14 — Same-site cross-origin fetch** | app→api sibling, default credentials | Cross-origin cookie not auto-sent |
| **T15 — Fetch credentials include** | app→api sibling, `include` | Cookie eligible per SameSite; CORS still applies |
| **T16 — Cross-site fetch with Lax** | other.test→app `include` | Lax omitted |
| **T17 — Cross-site fetch with None** | other.test→app `include` | May be sent; CORS/CSRF/privacy apply |
| **T18 — CORS wildcard with credentials** | ACAO `*` and ACAC true | JS blocked from reading credentialed response |
| **T19 — Exact CORS origin** | Exact trusted frontend ACAO | JS reads response if other checks pass |
| **T20 — Omitted SameSite** | Cookie omits attribute | Verify browser Lax default; never assume uniformity |
| **T21 — Lax POST 2-minute nuance** | Newly set omitted-SameSite cookie, cross-site POST | Observe browser exception if any; explicit Lax avoids relying on it |
| **T22 — None without Secure** | Set-Cookie None missing Secure | Modern browsers reject/suppress cookie |
| **T23 — Secure only over HTTPS** | Secure cookie on production HTTP | Disallowed; HTTPS required |
| **T24 — HttpOnly JS access** | Script reads `document.cookie` | Cannot read HttpOnly session cookie |
| **T25 — HttpOnly XSS request** | Same-origin script sends POST | Cookie may still attach; CSRF/XSS mitigations needed |
| **T26 — Host-only cookie** | `Domain` omitted | Cookie sent only to issuing host, not directly to siblings |
| **T27 — Domain-scoped cookie** | `Domain=example.test` | Reaches subdomains; risk audit needed |
| **T28 — __Host valid** | Secure; Path=/; no Domain | Prefix-supporting browsers accept |
| **T29 — __Host invalid** | Has Domain or lacks Path=/ | Prefix-supporting browsers reject |
| **T30 — Path not authz** | Cookie `Path=/admin` | Never treat Path as server-side protection |
| **T31 — GET mutation CSRF** | Cross-site top-level GET calls data-changing endpoint | Test catches design flaw; move mutation to POST + CSRF |
| **T32 — Logout via GET** | External link triggers logout | Never use unsafe GET for logout; use POST/CSRF |
| **T33 — OAuth query callback** | AS redirects top-level GET to RP | Lax cookie may attach; `state`/PKCE/issuer PASS |
| **T34 — OAuth Strict callback** | Strict session cookie on cross-site GET | May lose correlation; never disable `state` as workaround |
| **T35 — OIDC form_post Lax** | Cross-site top-level POST callback | Lax missing; flow needs proper transaction policy |
| **T36 — OIDC form_post None** | Dedicated `None;Secure` correlation cookie | State/nonce/PKCE verified; tx cookie deleted after use |
| **T37 — OIDC forged state** | Attacker-created callback `state` | RP rejects even if cookie is present |
| **T38 — Concurrent OIDC tabs** | Two login transactions in browser | Must not overwrite global state/cookie causing mix-up |
| **T39 — PKCE verifier theft** | Has code but wrong verifier | AS token endpoint rejects |
| **T40 — Bearer token theft** | Attacker holds access token in header | SameSite does not protect; RS needs token/PoP policy |
| **T41 — JWT audience** | ID token or wrong-`aud` AT sent to API | RS rejects; never confuse with cookie/session |
| **T42 — Refresh token in BFF** | Browser holds only opaque session ID | Raw RT/AT absent from cookies/browser JS |
| **T43 — Server session revocation** | Logout/password change, cookie unexpired | Backend rejects old session |
| **T44 — Cross-subdomain Origin** | POST with `Origin: https://blog.example.test` | Reject when only app origin allowed |
| **T45 — Fetch Metadata sibling** | `Sec-Fetch-Site: same-site` from blog | Never auto-treat as trusted origin |
| **T46 — Fetch Metadata missing** | Legacy/non-browser request | Apply documented fallback/CSRF policy, never auto-allow |
| **T47 — Third-party cookie blocked** | Browser privacy blocks None cookie | Graceful flow; never turn off CSRF/TLS to "fix" |
| **T48 — Partitioned CHIPS** | Widget runs under two top-level sites | Session cookies partitioned, not auto-shared |
| **T49 — Browser compatibility** | Chromium/Firefox/WebKit and mobile browsers | Test across supported versions; never assume identical behavior |
| **T50 — Proxy config** | TLS offload rewrites Set-Cookie | Browser still receives accurate Secure;HttpOnly;SameSite |
| **T51 — Redirect chain** | 302/303/307/308 in auth flow | Check actual method/site context; never rely on tricks |
| **T52 — Audit redaction** | Canary cookie/AT in staging HAR/APM | No raw credentials leaked in logs/traces |
| **T53 — Unsafe cross-site origin** | Missing CSRF token despite SameSite=None | Server rejects |
| **T54 — Expired cookie** | Max-Age exceeded | Browser omits even if SameSite permits |
| **T55 — Client-only cookie delete** | Cookie deleted while server session/RT persists | Test proves server-side revocation is required |
| **T56 — Subdomain takeover** | Untrusted sibling sends same-site request | Exact Origin + CSRF still blocks |

**Important:** when writing automated tests, **use real browsers** (Playwright/WebDriver or equivalent) for cookie inclusion. Header-mocking unit tests do not verify real cookie-jar, top-level navigation, iframe, schemeful-site, or browser privacy behaviors.

## 28. Production Checklist and Standards References

### Decision Checklist

1. **Define login/session topology**: same-origin app, cross-origin same-site sibling API, BFF, or third-party embedded widget.
2. **Classify cookies by purpose**: app session, OIDC correlation, CSRF token, widget/analytics; never force all cookies to share one SameSite mode.
3. **Declare SameSite explicitly**, preferring `Lax` for website sessions when UX/flows allow; use `Strict` where external top-level navigation is unnecessary.
4. **Use `None; Secure` only for clear cross-site needs**; enforce strict CSRF/Origin defenses and test privacy blocking.
5. **Enable HTTPS/TLS**, `Secure`, and `HttpOnly` for session credentials; never run production on HTTP.
6. **Prefer `__Host-` host-only cookies**, `Path=/`, and no `Domain` for sensitive app sessions.
7. **Never treat Path or Domain as ACLs**, and never trust sibling subdomains automatically.
8. **Enforce CSRF token/Origin checks** on cookie-authenticated state-changing requests, even with SameSite Strict.
9. **No mutations via GET**, including logout, password changes, transfers, and MFA resets.
10. **Specify exact trusted origins** for CORS, avoid wildcards with credentials, and check `Sec-Fetch-Site` as a secondary layer.
11. **For cross-origin same-site fetches**, combine `credentials:"include"`, CORS allowlists, and CSRF; never confuse SameSite with origin.
12. **Keep OAuth/OIDC `state` + PKCE S256 + issuer/redirect binding**; never weaken flows to bypass blocked cookies.
13. **Test `response_mode=query` vs. `form_post`** and use short-TTL, single-use transaction cookies when needed.
14. **Never treat `SameSite` as token revocation**; still enforce server session invalidation, AS revocation, and RS audience/scope checks.
15. **Defend against XSS** via output encoding, framework auto-escaping, CSP, minimal third-party scripts, and secret minimization.
16. **Never store raw RTs in localStorage thinking "we have SameSite cookies"**; SameSite does not protect Web Storage.
17. **Design CHIPS/Partitioned** only when embedded third-party cookies are truly needed and supported; provide safe fallbacks when blocked.
18. **Inspect `Set-Cookie` behind CDNs/reverse proxies**, verifying cookie prefixes, HTTPS, and header rewriting.
19. **Test across browsers, iframes, redirects, and sibling subdomains**, including negative CSRF tests both cross-site and same-site.
20. **Collect non-secret telemetry**: cookie rejection reasons, CORS/CSRF denials, OIDC callback failures, never logging raw sessions/AT/RT/codes.
21. **Manage lifetimes and logout**: clearing browser cookies is only partial; revoke server sessions and RT families per policy.
22. **Document user-facing guarantees accurately**: "logged out" does not instantly expire offline JWT access tokens at every RS.

### Standards and Implementation Guides

- [MDN — Set-Cookie: SameSite, Secure, HttpOnly, Domain, cookie prefixes](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie): cookie mechanics and `Lax-by-default` notes.
- [MDN — Using HTTP cookies](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Cookies): cookie scoping, session security, and SameSite.
- [MDN — Third-party cookies](https://developer.mozilla.org/en-US/docs/Web/Privacy/Guides/Third-party_cookies): browser privacy and third-party cookie restrictions.
- [MDN — Fetch credentials](https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API/Using_Fetch): `credentials:"include"`, SameSite, and CORS.
- [MDN — CORS](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS): credentialed CORS, preflight, origins, and CORS limits.
- [MDN — Cookies Having Independent Partitioned State (CHIPS)](https://developer.mozilla.org/en-US/docs/Web/Privacy/Guides/Privacy_sandbox/Partitioned_cookies): `Partitioned` and cookie partitioning.
- [HTTPWG — Cookies draft (RFC 6265bis)](https://httpwg.org/http-extensions/draft-ietf-httpbis-rfc6265bis.html): updated cookie and SameSite rules.
- [web.dev — Schemeful Same-Site](https://web.dev/articles/schemeful-samesite): site schemes, registrable domains, and origin differences.
- [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): synchronizer tokens, signed double-submit, Origin, Fetch Metadata, and SameSite.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): cookie flags, session fixation, revocation, and rotation.
- [OWASP — HTML5 Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTML5_Security_Cheat_Sheet.html): Web Storage/JS risks and browser security.
- [OAuth 2.0 Security Best Current Practice — RFC 9700](https://www.rfc-editor.org/rfc/rfc9700): OAuth CSRF/redirect/token security.
- [PKCE — RFC 7636](https://www.rfc-editor.org/rfc/rfc7636): binding codes to verifiers in the Authorization Code Flow.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): `state`/`nonce`, ID tokens, and code flow.
- [OpenID Connect Form Post Response Mode 1.0](https://openid.net/specs/oauth-v2-form-post-response-mode-1_0.html): authorization responses over cross-site POST.
- [Spring Security — CSRF Protection](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html): CSRF in browser session apps.
- [Spring Boot Reference](https://docs.spring.io/spring-boot/reference/): version-specific server session cookie configuration.
- [RFC 6750 — Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): presenting Bearer access tokens to Resource Servers.

**Conclusion:** `SameSite` governs **whether the browser sends cookies in same-site/cross-site request contexts**; it does not authenticate users, validate JWTs, or enforce API permissions. **`Strict`** imposes stronger cross-site restrictions yet can break external navigations and login callbacks; **`Lax`** balances website sessions by permitting **safe top-level navigations**; **`None; Secure`** supports specific cross-site flows while increasing CSRF exposure and remaining subject to browser privacy rules. To stay secure, **distinguish site from origin, enforce CSRF/Origin checks, restrict cookie Domain, prevent XSS, bind OAuth/OIDC state/PKCE, and enforce revocation and authorization on the backend**.
