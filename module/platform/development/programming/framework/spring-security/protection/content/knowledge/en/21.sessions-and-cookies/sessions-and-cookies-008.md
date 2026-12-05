# Domain, Path, and the scope of cookies sent by the browser

> **Chapter:** Sessions and cookies  
> **Scope:** Session and CSRF cookies in Spring Security **Servlet** and **Reactive WebFlux**, applications across different subdomains/context paths, Spring Boot, Spring Session, browsers, and reverse proxies.  
> **Objective:** Determine which hosts/paths receive cookies from the browser; distinguish host-only cookies from `Domain=...`; understand exact path matching, duplicate-named cookies, cookie deletion, and the `__Host-` prefix; configure and test session cookies without confusing cookie scope with access control.

In the `SPRING_SECURITY_HTTP_PROTECTION` module, learners protect HTTP and browser traffic using CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session/cookie management. This lesson connects Servlet and Reactive knowledge to a deployment question that frequently causes bugs: **why does logging in at `app.example.test` succeed, yet calling `api.example.test` treats the user as unauthenticated, or why does the browser still send an old `SESSION` cookie after logout?**

The cause may lie in **`Domain`/`Path`**, rather than passwords, `AuthenticationManager`, or CSRF tokens. However, widening cookie scope improperly exposes session credentials to more applications and increases risks of *cookie tossing*, *cookie shadowing*, and *session fixation*. Understand browser rules before altering configuration.

## 1. How do cookies travel in both HTTP directions?

The server sets a cookie via the `Set-Cookie` response header:

```http
HTTP/1.1 200 OK
Set-Cookie: __Host-SESSION=opaque-demo-id; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
```

On subsequent requests meeting the criteria, the browser sends:

```http
GET /account HTTP/1.1
Host: app.example.test
Cookie: __Host-SESSION=opaque-demo-id
```

**The `Cookie` request header does not echo back `Domain`/`Path`/`Secure`/`HttpOnly`/`SameSite`.** The browser already used those attributes to filter cookies **before sending**. Therefore, when the server receives `Cookie: SESSION=A; SESSION=B`, inspecting the request alone cannot tell which Path or Domain set A.

A session ID is a **bearer credential**. ID values in examples are fake; never write real session IDs into logs, URLs, analytics, screenshots, or assertion failures. `Domain`/`Path` dictate *delivery scope*, not *identity*; Spring Security must still authenticate the session and enforce authorization on every request.

### 1.1. Order of conditions evaluated by the browser

```mermaid
flowchart TD
    A["Request to target URL"] --> B{"Cookie unexpired and unblocked?"}
    B -- "No" --> Z["Do not send"]
    B -- "Yes" --> C{"Host-only or Domain-match?"}
    C -- "No" --> Z
    C -- "Yes" --> D{"Path-match?"}
    D -- "No" --> Z
    D -- "Yes" --> E{"Secure, SameSite, partition key, and browser policy match?"}
    E -- "No" --> Z
    E -- "Yes" --> F["Browser sends name=value in Cookie"]
    F --> G["Server checks session store + Authentication + CSRF + authorization"]
```

This is a conceptual model and does not simulate every browser's internal storage and sorting algorithm. **All conditions must hold simultaneously.** For example, if `Path=/api` matches but the host does not, the cookie is omitted; if `Domain` matches but `Secure` forbids plain HTTP, it is also omitted.

## 2. `Domain`: host-only cookies vs. subdomain-shared cookies

A cookie **that omits `Domain`** is a **host-only cookie**. The browser sends it only to the exact hostname that created it. If `app.example.test` emits:

```http
Set-Cookie: SESSION=A; Path=/; Secure; HttpOnly; SameSite=Lax
```

then requests to `https://app.example.test/cart` can carry the cookie, while requests to `https://api.example.test/cart` will not, even if both hostnames belong to the same company, registrable domain, or Kubernetes cluster.

By contrast, a cookie with **`Domain=example.test`** applies to `example.test` itself and its **subdomains**, provided the host emitting `Set-Cookie` is permitted to set that parent domain:

```http
Set-Cookie: SESSION=B; Domain=example.test; Path=/; Secure; HttpOnly; SameSite=Lax
```

The browser can send B to `example.test`, `app.example.test`, `api.example.test`, or `x.y.example.test` when all other conditions hold.

### 2.1. Domain-matching by example

Assume the cookie is set by a response from `https://app.example.test/login`:

| `Set-Cookie` | Does browser accept? | Hosts that can receive the cookie |
| --- | --- | --- |
| No `Domain` | Yes, host-only | **Only `app.example.test`** |
| `Domain=app.example.test` | Yes | `app.example.test` **and its subdomains** like `a.app.example.test` |
| `Domain=example.test` | Yes | `example.test` and its subdomains, including `app`, `api` |
| `Domain=.example.test` | For scoping, leading dot is ignored in modern browsers | Equivalent to `Domain=example.test`; **not** host-only |
| `Domain=api.example.test` | **No**, host `app.example.test` cannot set cookies for sibling `api` | No valid cookie |
| `Domain=other.test` | **No**, different domain | No valid cookie |
| `Domain=com` or public suffix like `co.uk` | **No** in browsers enforcing the Public Suffix List | No valid cookie |

**An easily overlooked detail:** writing `Domain=app.example.test` is **not identical** to omitting `Domain`, because setting `Domain` also includes `sub.app.example.test`. If the goal is a cookie strictly for the current app host, **omit `Domain`**.

### 2.2. The Public Suffix List is not just `com`

Browsers use the **Public Suffix List (PSL)** to prevent websites from claiming cookies over a public namespace shared by multiple organizations. `com` and `co.uk` are classic examples; some hosting providers also have public suffixes/custom rules such as `github.io`. A site at `team.github.io` cannot arbitrarily set `Domain=github.io` to share sessions with other tenants.

**Never construct a "parent domain" by slicing the last two hostname labels.** That fails on `example.co.uk` and many special suffixes. If a Domain cookie is genuinely required, place the allowed domain in **static per-deployment configuration** and test against real hostnames; never derive it from untrusted `Host` input.

### 2.3. Domain does not include port

Cookie scope **is not isolated by port**. For instance, `https://app.example.test:8443` and `https://app.example.test:9443` are **two different origins**, yet a valid host-only cookie can be sent to **both** if other conditions match. Do not deploy a weaker service on another port of the same hostname assuming it cannot receive the main app's session cookie.

| URL pair | Same origin? | Can share a host-only cookie? |
| --- | --- | --- |
| `https://app.example.test` / `https://app.example.test:8443` | No (different port) | **Yes** if same host and Path/Secure/SameSite match |
| `https://app.example.test` / `https://api.example.test` | No (different host) | **No**, if cookie was set by `app` without Domain |
| `https://app.example.test` / `http://app.example.test` | No (different scheme) | Cookie **without Secure** may be sent over HTTP; `Secure` cookies should not be sent over plain HTTP |

Do not substitute changing ports or `Path` for host isolation. If you need a trust boundary between two independent services, use **separate hostnames, host-only cookies, and separate authorization**.

## 3. `Path`: URL path scope when the browser sends cookies

`Path` filters by request path, **not** by Spring controller name, HTTP method, or user privileges.

```http
Set-Cookie: CART_SESSION=opaque-demo; Path=/shop; Secure; HttpOnly; SameSite=Lax
```

For a cookie with `Path=/shop`:

| Request path | Can the browser send the cookie? | Reason |
| --- | --- | --- |
| `/shop` | **Yes** | Exact match |
| `/shop/` | **Yes** | Subpath starting with `/` |
| `/shop/cart` | **Yes** | Within `/shop/` scope |
| `/shop/cart/checkout` | **Yes** | Deeper subpath |
| `/shopping` | **No** | `/shop` is not a prefix at a `/` segment boundary |
| `/shopper` | **No** | Different segment |
| `/api/cart` | **No** | Out of scope |
| `/` | **No** | Out of scope |

### 3.1. Exact path-matching rules

Per the RFC 6265 model, a request-path matches a cookie-path when:

1. The two strings are **identical**, or
2. cookie-path is a prefix of request-path **and ends with `/`**, or
3. cookie-path is a prefix of request-path and **the first remaining character of request-path is `/`**.

Thus `Path=/docs` matches `/docs` and `/docs/guide` but **not** `/docset`. `Path=/docs/` matches `/docs/guide` but **not** `/docs` itself, due to the missing trailing `/`.

```text
Cookie: Path=/docs
  /docs          MATCH
  /docs/         MATCH
  /docs/guide    MATCH
  /docset        NO MATCH
  /guide         NO MATCH

Cookie: Path=/docs/
  /docs          NO MATCH
  /docs/         MATCH
  /docs/guide    MATCH
```

**Do not use `String.startsWith("/docs")` to emulate cookie-path matching:** that check fails on `/docset`. Nor should you use path matching for access control: the server must maintain proper `SecurityFilterChain`/authorization across all routes.

### 3.2. If `Path` is omitted, what does the browser choose?

Under the default-path algorithm, the browser derives **the directory path of the URL that set the cookie**. For example, a response to `https://app.example.test/shop/login` omitting `Path` usually scopes the cookie to `/shop`, **not the whole site `/`**.

```http
# Browser receives at /shop/login:
HTTP/1.1 200 OK
Set-Cookie: SESSION=A; Secure; HttpOnly; SameSite=Lax

# Request /shop/cart may carry SESSION.
# Request /api/me may NOT carry SESSION.
```

Exact behavior depends on the response URL that set the cookie and the browser; in Servlet containers/Spring Session, the framework may **explicitly set Path to the context root**, so do not mechanically deduce it from controller URLs. For an app with login at `/login` and APIs at `/api` **sharing one session**, `Path=/` is normally chosen if both share the same host and security boundary.

### 3.3. Query strings, fragments, and HTTP methods do not widen Path

`/shop/cart?coupon=A` still has request-path `/shop/cart`; query strings do not affect cookie-path matching. Fragments (`#section`) **are never sent to the server** in standard HTTP requests. Both `GET /shop` and `POST /shop` can receive cookies matching `Path`; CSRF and authorization determine whether the POST is allowed.

Never "hide credentials" in query strings or URL fragments assuming `Path` protects them. Session IDs belong in cookies with proper flags, rotated and invalidated per policy.

## 4. `Domain` and `Path` filter independently

A cookie with `Domain=example.test; Path=/app` is eligible only for **hosts under `example.test`** and **request paths matching `/app`**. **Both** conditions must hold.

```mermaid
flowchart LR
    A["Cookie: Domain=example.test, Path=/app"] --> B{"Host-match?"}
    B -- "No" --> X["Do not send"]
    B -- "Yes" --> C{"Path-match?"}
    C -- "No" --> X
    C -- "Yes" --> D["Check Secure, SameSite, expiry, browser policy"]
    D --> E["May send cookie"]
```

| Target URL | Host match? | Path match? | Outcome if remaining conditions hold |
| --- | --- | --- | --- |
| `https://app.example.test/app` | Yes | Yes | May send |
| `https://api.example.test/app/users` | Yes | Yes | May send |
| `https://example.test/app` | Yes | Yes | May send |
| `https://api.example.test/api` | Yes | **No** | Not sent |
| `https://evil.other.test/app` | **No** | Yes | Not sent |
| `https://api.example.test/application` | Yes | **No** | Not sent |

Therefore, **fixing `Domain` does not automatically fix a `Path` bug**, and vice versa. When Spring Security sees an anonymous user after redirecting to a callback, inspect **the actual host + path of the callback** before altering authentication strategies.

## 5. `Domain` and `Path` are not strong security boundaries

### 5.1. Path does not separate privileges between two same-origin apps

Suppose two apps are hosted at `https://portal.example.test/app-a` and `https://portal.example.test/app-b`. App A's cookie sets `Path=/app-a`; on ordinary requests to B, the browser may withhold A's cookie. However, **`Path` does not create a new origin**: JavaScript running on the same origin can interact with same-origin resources and sometimes exploit DOM/API paths to read non-`HttpOnly` cookies on another path.

If app B is untrusted, `Path=/app-a` alone **is not enough to protect A**. Separate onto **different hostnames**, using host-only cookies on each host, `HttpOnly`, CSP, server-side authorization, and proper isolation.

### 5.2. Broad Domain widens the session-credential exposure surface

If a session cookie has `Domain=example.test`, the browser can send the credential to **every matching subdomain** when path/scheme match. A service at `static.example.test`, `legacy.example.test`, or a third-party vendor mapped to a subdomain can **receive** this cookie in requests. Even though `HttpOnly` prevents scripts from reading `document.cookie`, the server on that subdomain can still observe the `Cookie` header.

This creates risks of ID exposure via reverse proxies/logs, subdomain takeover, and cookie ambiguity. **Never share a single session cookie across all subdomains solely for "single sign-on."** SSO/OIDC is usually the better choice: each app keeps **its own host-only cookie**, while the IdP manages shared login through an authentication flow.

### 5.3. Same-site does not mean same trust

`https://blog.example.test` and `https://bank.example.test` are typically **same-site** in SameSite terms, yet are **different origins** and do not inherently trust each other. `SameSite=Strict` does not block requests originating from an untrusted same-site subdomain. You still need CSRF tokens, origin checks where appropriate, authorization, and server-side ownership validation.

**Never choose `Domain=example.test` thinking SameSite keeps all subdomains inside one "safe zone."** `Domain` only decides which hosts can receive credentials from the browser; `SameSite` is just an additional condition.

## 6. Duplicate-named cookies: cookie tossing and cookie shadowing

Browsers can store **multiple cookies with the same name** if they belong to different scopes, such as different `Path` or `Domain` values:

```http
# Response 1, host app.example.test:
Set-Cookie: SESSION=wide; Domain=example.test; Path=/; Secure; HttpOnly

# Response 2, host app.example.test:
Set-Cookie: SESSION=narrow; Path=/admin; Secure; HttpOnly

# Request matching both scopes:
GET /admin/overview HTTP/1.1
Host: app.example.test
Cookie: SESSION=narrow; SESSION=wide
```

**The `Cookie` request header does not tell you which value had which `Domain`/`Path`.** The header may contain two `SESSION` pairs; backends or cookie libraries parse them differently, sometimes picking **the first** or **the last**. Never rely on cookie ordering as a security contract, especially when proxies or frameworks can reorder headers.

### 6.1. Attack mechanisms

- **Cookie tossing:** a weak subdomain like `legacy.example.test` sets a cookie with `Domain=example.test` so the browser also sends it to `app.example.test`. If the app picks the wrong same-named cookie, the attacker can cause session confusion, forced logouts, or interfere with fixation controls.
- **Cookie shadowing:** a cookie with the same name but different `Path`/`Domain` "shadows" the primary cookie value during backend parsing. The browser sends both, while the server uses only one.
- **Session fixation:** an attacker forces the browser to use a pre-known session ID before login. Even when prefixes/paths reduce cookie injection, Spring Security must still **rotate the ID upon new authentication success** and invalidate privileges of the old ID.
- **Subdomain takeover:** if a DNS record/subdomain points to uncontrolled infrastructure, an outside party can serve HTTP responses from that host and set parent-domain cookies within browser limits.

**Do not dismiss this as merely "JavaScript stealing cookies."** `HttpOnly` restricts JS reading, yet a server on any subdomain within `Domain` scope can **receive the `Cookie` header** directly, and any such subdomain can write a parent-domain cookie via `Set-Cookie`.

### 6.2. How to prevent it

1. Use **one distinct session cookie name** per application and host; avoid multiple systems sharing `SESSION`/`JSESSIONID` on a parent domain.
2. Prefer **host-only cookies** (omit `Domain`).
3. Use the **`__Host-`** prefix when the app runs on HTTPS, uses `Path=/`, and does not need to share cookies across subdomains.
4. If you must set a broad-Domain cookie, **control every subdomain** capable of setting cookies, never granting subdomains to low-trust systems or third parties.
5. Do not rely on multi-cookie ordering in the backend; design to **avoid dangerous name collisions**, test the real parser, and standardize migrations.
6. Enable appropriate `Secure`, `HttpOnly`, `SameSite`, CSRF, and session fixation protections.

## 7. The `__Host-` prefix and browser-level scope enforcement

Browsers supporting cookie prefixes reject cookies that violate prefix constraints. A cookie whose name starts with **`__Host-`** must:

- Be set from **HTTPS**.
- Include the **`Secure`** attribute.
- Have **`Path=/`**.
- **Have no `Domain`**.

```http
# Valid over HTTPS:
Set-Cookie: __Host-SESSION=opaque; Path=/; Secure; HttpOnly; SameSite=Lax

# Invalid due to Domain:
Set-Cookie: __Host-SESSION=opaque; Domain=example.test; Path=/; Secure; HttpOnly

# Invalid because Path is not /:
Set-Cookie: __Host-SESSION=opaque; Path=/app; Secure; HttpOnly

# Invalid due to missing Secure:
Set-Cookie: __Host-SESSION=opaque; Path=/; HttpOnly
```

**The prefix is part of the cookie name.** The server must read `__Host-SESSION`, not `SESSION`. Supporting browsers reject the three invalid examples; older browsers or non-browser HTTP clients that do not enforce prefix checks may behave differently, so the server must still protect session IDs itself.

### 7.1. Comparing common prefixes

| Prefix | Conditions in supporting browsers | Notes |
| --- | --- | --- |
| `__Secure-` | Set from HTTPS and has `Secure` | **May still include `Domain`**; does not enforce host-only. |
| **`__Host-`** | HTTPS, `Secure`, `Path=/`, no `Domain` | Ideal for a specific host's session cookie. |
| `__Http-` | HTTPS, `Secure`, `HttpOnly` | Requires the cookie be set via `Set-Cookie` in supporting browsers; does not mandate host-only. |
| `__Host-Http-` | Combines `__Host-` and `__Http-` constraints | Useful where browsers support it; verify compatibility. |

No prefix eliminates CSRF, XSS, or session hijacking. `__Host-SESSION` remains a credential that can be abused if an attacker obtains a valid ID or backend code skips session/authorization checks.

### 7.2. Why does `__Host-` require `Path=/` when `Path=/` is broad?

`Path=/` makes the cookie usable on **all routes of the same host**. With `__Host-`, the goal is **anchoring the cookie firmly to one host**, reducing the ability of other apps/paths/subdomains to create same-named cookies with overlapping scopes. This is a sound choice when **the entire host belongs to one trust boundary**.

If `/app-a` and `/app-b` are operated by mutually untrusted teams on the same hostname, `__Host-` does not isolate them: the cookie is sent to both paths. Separate hostnames, gateway policies, and security infrastructure rather than trying to substitute a prefix for an origin boundary.

## 8. How browsers identify a cookie and how to delete the right one

To **replace or delete** a cookie, you generally must match **the exact name, `Domain`/host-only scope, and `Path`**; a cookie with the same name but a different scope is a separate cookie. In systems with **`Partitioned`** cookies, the partition key/top-level site also affects storage and deletion.

Example host-only session cookie on `app.example.test` with `Path=/app`:

```http
# Initially:
Set-Cookie: SESSION=opaque-id; Path=/app; Secure; HttpOnly; SameSite=Lax

# Delete with MATCHING Path (on the same host app.example.test):
Set-Cookie: SESSION=; Path=/app; Max-Age=0; Secure; HttpOnly; SameSite=Lax

# Delete with WRONG Path: / will not delete the /app cookie.
Set-Cookie: SESSION=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Lax
```

For a cookie with `Domain=example.test; Path=/`, the deletion response must emit **`Domain=example.test; Path=/`**. For a host-only cookie, **omit `Domain`** in the deletion header. Never assume `Max-Age=0` on one cookie named `SESSION` deletes **all** existing `SESSION` cookies.

### 8.1. Deleting browser cookies differs from destroying server sessions

Once the browser deletes a cookie, it normally stops sending that ID, yet **the server-side session store may retain state** until invalidated or expired. When a user logs out:

1. Spring Security must clear `SecurityContext`/session per configuration; for stateful cookie sessions, invalidate the server session when policy requires.
2. Response expires the cookie matching the exact name/scope.
3. Try hitting a private resource using **the old ID from a separate test client**; the server must never restore privileges.
4. When migrating cookie name/`Domain`/`Path`, proactively expire **each legacy cookie** during the transition period to prevent cookie shadowing.

`Secure`/`HttpOnly`/`SameSite` should remain consistent, yet **name/`Domain`/`Path`** are decisive when targeting the exact cookie to delete. Never call `deleteCookies("JSESSIONID")` assuming it deletes `__Host-SESSION` used by the new app.

### 8.2. Pitfalls when changing Path or Domain without migration

A deployment originally used host-only `SESSION` with `Path=/app`. The new release switches to `SESSION` with `Domain=example.test; Path=/` without cleaning up old cookies. Browsers may send **two `SESSION` cookies** on some routes. The backend picks the wrong ID, causing:

- User logs in and immediately appears anonymous.
- Logout "fails" because only one scope was deleted.
- API A and API B observe two different sessions.
- OAuth2/OIDC auth requests or CSRF tokens are stored in a different session than the one the client presents at callback.

**Migration plan:** snapshot old config → update serializer/resolver → emit new cookie → **expire exact old cookie** → test login, CSRF, logout, deep links, and subdomains. Avoid printing real IDs to logs.

## 9. Two login architectures: Host-only or broad Domain?

### 9.1. Architecture A — each app manages sessions on its own host (preferred)

```mermaid
flowchart LR
    B["Browser"] --> APP["app.example.test"]
    B --> API["api.example.test"]
    B --> IDP["login.identity.test (IdP)"]
    APP --> A["Host-only cookie of app"]
    API --> C["Host-only cookie of api"]
    APP -. "OAuth2/OIDC redirect" .-> IDP
    API -. "OAuth2/OIDC or BFF" .-> IDP
```

Each application emits **its own host-only session cookie** and maintains its own session store/CSRF/authorization. The IdP shares **the login experience** without forcing two backends to accept the same session ID. This shrinks credential scope and cross-subdomain blast radius.

If an SPA at `app.example.test` calls an API at `api.example.test`, the API can **issue a host-only cookie for `api.example.test` itself**; the browser sends that cookie to the API on subsequent requests if CORS, credentials, SameSite, and cookie policies match. **You do not need `Domain=example.test` by default merely because the SPA and API use different hostnames.**

### 9.2. Architecture B — two apps share one Domain cookie

```http
# Only when both systems share the same trust boundary and have a common
# session store / context serialization format:
Set-Cookie: SESSION=opaque; Domain=example.test; Path=/; Secure; HttpOnly; SameSite=Lax
```

The browser can send the cookie to multiple subdomains. However, this **does not yet provide Single Sign-On**: backends must understand the same ID, share a compatible session store and security context serialization, and align logout/CSRF/account policies. An app that receives an ID without finding a corresponding session record still treats the client as anonymous.

**Major risk:** every subdomain in scope can **receive** the cookie, and any subdomain with permission can **set** a parent-domain cookie, causing collisions. Choose this only when all cookie receivers and setters lie within the same trust boundary and have undergone security review. For independent apps, **SSO/OIDC + host-only sessions** are usually superior.

### 9.3. A shared cookie does not mean a shared CSRF token

Suppose frontend `app.example.test` sends a POST to `api.example.test`:

- The session cookie is attached by the browser per Domain/Path scope, `Secure`, SameSite, and privacy policy.
- **Cross-origin** JavaScript still requires CORS and `credentials:"include"` for the API to share its response with the frontend.
- `CsrfFilter` (Servlet) or `CsrfWebFilter` (Reactive) checks the CSRF token against **its own session/repository**.
- The `X-CSRF-TOKEN`/`X-XSRF-TOKEN` header must carry the valid token; a shared session cookie does not automatically give two apps the same CSRF repository.
- Authorization must check identity/permissions on the target resource's server, never relying on cookie names.

Broad Domain cookies make credentials travel farther; they **do not** prove a request is safe or authorized.

## 10. Form login journeys, OAuth2 callbacks, and context paths

Cookie `Path` must cover **the actual request paths before and after login**. An application running at context root `/app` may have:

```text
GET  /app/login
POST /app/login
GET  /app/account
GET  /app/oauth2/authorization/demo
GET  /app/login/oauth2/code/demo
POST /app/logout
```

If the cookie has `Path=/app`, all those requests match. However, if a proxy routes the OAuth2 callback to `/login/oauth2/code/demo` **at root** while the cookie only has `Path=/app`, the browser withholds the pre-login session on that callback. Spring Security may lose the corresponding authorization request/`state` and fail.

### 10.1. Distinguish the URL the browser sees from the URL the backend sees

```mermaid
sequenceDiagram
    participant B as Browser
    participant P as Reverse proxy
    participant S as Spring app
    B->>P: GET https://public.example.test/portal/login
    P->>S: GET http://internal:8080/login
    S-->>P: Set-Cookie SESSION=A; Path=/ (for example)
    P-->>B: Response with Set-Cookie
    Note over B: Browser evaluates Path against the PUBLIC URL
    B->>P: GET /portal/account + cookie if Path matches
    P->>S: GET /account after rewrite
```

If a gateway **strips the `/portal` prefix** before forwarding, the backend may think its context path is `/`. That can yield `Path=/` even when public policy wanted `/portal`, or conversely cause the backend to emit `Path=/portal` mismatched with the real API path. **Scope cookies by the external URL used by the browser**, coordinating reverse proxy, context path, forwarded prefix, and session infrastructure.

**Never blindly trust `X-Forwarded-Prefix`/`X-Forwarded-Host` from Internet clients.** Process forwarded headers only from trusted proxies to prevent host/header injection and emitting cookies/redirect URIs using attacker-controlled values.

### 10.2. Deep links and saved requests

A user opens `GET /portal/orders/42`, is redirected to `/portal/login`, and needs to return to that order afterward. If the cookie ended up with `Path=/login` due to omitting `Path` on the login response, the browser **will not** send it upon returning to `/portal/orders/42`. The app treats the user as anonymous even though login succeeded.

Verify:

1. Do the login form and CSRF token use **the same session cookie**?
2. Does Spring Security's `Location` redirect use the right public host/path?
3. Is the cookie sent to the saved-request target after login?
4. Does `POST` logout share the same path scope?
5. Does the cookie carry appropriate `Secure; HttpOnly; SameSite`, and does session ID A rotate to B upon successful authentication?

### 10.3. OAuth2/OIDC: Domain/Path must cover the callback

When `oauth2Login` stores the authorization request in `HttpSession` or `WebSession`, the callback needs the exact session containing `state`. `SameSite=Lax` permits cookies on standard cross-site top-level GETs, **yet `Domain`/`Path` can still keep the browser from sending the cookie**.

For example, frontend `https://auth.example.test` initiates OAuth2, yet the callback lands on `https://app.example.test/login/oauth2/code/demo`: if the auth host sets a **host-only** cookie, that cookie **will not** arrive at the app host. Do not rush to set `Domain=example.test`; first check whether the OAuth2 registration design can **initiate and receive the callback on the same host**.

With `response_mode=form_post` (cross-site POST), even with valid `Domain`/`Path`, explicit `SameSite=Lax` still blocks the cookie; the solution must evaluate the full POST callback matcher, `SameSite=None; Secure` cookies if required, CSRF integration, and `state`/PKCE/nonce. **`Domain`/`Path` is one precondition in the journey, not a cure-all for every SSO failure.**

## 11. Spring Boot Servlet: configuring host-only session cookies

For the Spring Boot **Servlet stack** (Spring MVC and a compatible Servlet container), use `server.servlet.session.cookie.*`.

```yaml
# application.yml — production HTTPS, app owns the entire host.
server:
  servlet:
    session:
      cookie:
        name: __Host-SESSION
        path: /
        secure: true
        http-only: true
        same-site: lax
      timeout: 30m
```

**Note the absence of `domain`.** `__Host-SESSION` is valid in prefix-supporting browsers only with `Secure`, `Path=/`, no `Domain`, and an HTTPS response. Its name is `__Host-SESSION` in both `Set-Cookie` and request `Cookie`; Spring Security does not strip the prefix.

### 11.1. If the application only needs cookies on a context path

An app at `https://portal.example.test/app` independent of other services on the same host can configure:

```yaml
server:
  servlet:
    context-path: /app
    session:
      cookie:
        name: APP_SESSION
        path: /app
        secure: true
        http-only: true
        same-site: lax
```

**Do not use a `__Host-...` name with `Path=/app`**, because the prefix requires `Path=/`. Also understand: a narrow `Path` cookie **does not isolate privileges between same-origin applications**. If `/app` holds sensitive data while other paths on the same hostname are untrusted, separate onto distinct hostnames.

`server.servlet.context-path` affects Servlet routing, while `cookie.path` decides where the browser sends the cookie. Values must match the **public URL behind the proxy**, not merely internal container paths.

### 11.2. When a Domain cookie across multiple subdomains is genuinely required

```yaml
# EXCEPTION OPTION: all subdomains inside the same trust boundary.
server:
  servlet:
    session:
      cookie:
        name: SHARED_SESSION
        domain: example.test
        path: /
        secure: true
        http-only: true
        same-site: lax
```

Never combine `__Host-SESSION` with `domain: example.test`. Evaluate subdomain takeover, CSRF, whether both apps truly share **the same session store/serializer**, and a plan for expiring legacy cookies. A broad `Domain` cookie does not automatically make separate `SecurityFilterChain`s accept the same `Authentication`.

### 11.3. SecurityFilterChain still requires authorization/CSRF

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ServletCookieScopeSecurity {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login", "/public/**").permitAll()
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .csrf(Customizer.withDefaults())
            .sessionManagement(session -> session
                .sessionFixation(fixation -> fixation.changeSessionId()))
            .build();
    }
}
```

On compatible Servlet 3.1+, `changeSessionId()` is already the default on fresh authentication with a valid session; the example states it explicitly to remind that **`Domain`/`Path` do not replace session fixation protection**. `POST /login` still needs a CSRF token under default configuration. If the app uses context path `/app`, application matchers are typically evaluated after the Servlet container strips the context path; verify actual routes instead of blindly prepending `/app` to every matcher.

**Three layers must cooperate:**

- `HttpSecurity`: who may access what, CSRF, and session fixation.
- Spring Boot/Servlet container: cookie name, `Domain`, `Path`, `Secure`, `HttpOnly`, `SameSite`.
- Spring Session (if present): serializer, ID → state mapping, TTL, and cookie lifecycle.

Changing `cookie.domain` is not a way to configure authorization or CORS.

## 12. Spring Session Servlet: `DefaultCookieSerializer`

With Spring Session Redis/JDBC, session cookies may be emitted by `DefaultCookieSerializer` instead of the Servlet container. Spring Session documentation lets you configure `cookieName`, `cookiePath`, `domainName`/`domainNamePattern`, and flags:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.web.http.CookieSerializer;
import org.springframework.session.web.http.DefaultCookieSerializer;

@Configuration
class SpringSessionCookieScopeConfig {

    @Bean
    CookieSerializer cookieSerializer() {
        var cookie = new DefaultCookieSerializer();
        cookie.setCookieName("__Host-SESSION");
        cookie.setCookiePath("/");
        cookie.setUseSecureCookie(true);
        cookie.setUseHttpOnlyCookie(true);
        cookie.setSameSite("Lax");
        // Do not call setDomainName/setDomainNamePattern with __Host-.
        return cookie;
    }
}
```

**Do not simultaneously configure Spring Boot/container and a custom serializer with conflicting policies.** A custom `CookieSerializer` bean can become the actual cookie writer. Inspect `Set-Cookie` at the edge instead of guessing override order among components.

### 12.1. Why does `setDomainNamePattern(...)` require caution?

`DefaultCookieSerializer.setDomainNamePattern(...)` takes a regex and uses a capture group from the server name to determine `Domain`. Spring Session documentation warns to restrict **valid domain characters**, because `Domain` can be reflected into response headers; an overly broad pattern risks **HTTP response splitting/header injection** if `Host`/forwarded host is attacker-controlled.

Do not use:

```java
// AVOID: capturing an arbitrary group from the Host header to set Domain,
// without a deployment allowlist.
cookie.setDomainNamePattern("(.+)");
```

Instead, if sharing a parent domain has passed security review, use static per-environment configuration:

```java
// Only in a design INTENTIONALLY sharing cookies across subdomains
// and renamed away from __Host-:
cookie.setCookieName("SHARED_SESSION");
cookie.setDomainName("example.test");
cookie.setCookiePath("/");
```

This is a **replacement snippet**, not to be placed alongside the host-only `__Host-SESSION` bean from the previous example. If an app serves multiple tenants/domains, never derive `Domain` from an untrusted `Host` header; use a **tenant domain allowlist** and perform a threat review.

### 12.2. Spring Session does not automatically create "SSO across every host"

Even when two applications share Redis, you must align the session repository, namespace, `SecurityContext` serialization/version, session policy, and authorization. Apps sharing a cookie without sharing compatible context formats can exhibit "lost sessions" or serialization failures. A shared session store also creates **coupling** and widens blast radius; evaluate dedicated SSO architectures first.

## 13. WebFlux Reactive: `CookieWebSessionIdResolver`

Spring WebFlux uses `WebSession` and `ServerHttpSecurity`. `CookieWebSessionIdResolver` controls **the emitted cookie name and attributes**; the default is typically `SESSION`.

### 13.1. Spring Boot Reactive properties

```yaml
server:
  reactive:
    session:
      cookie:
        name: __Host-SESSION
        path: /
        secure: true
        http-only: true
        same-site: lax
      timeout: 30m
```

Do not put `server.servlet.session.cookie.*` into an app running **only** WebFlux expecting properties to apply. Check Boot version (property metadata) and the actual `WebSessionIdResolver` bean; if both MVC and WebFlux are on the classpath, confirm which web application type is running.

### 13.2. Configuring via a resolver bean

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.server.session.CookieWebSessionIdResolver;
import org.springframework.web.server.session.WebSessionIdResolver;

@Configuration
class ReactiveWebSessionCookieScopeConfig {

    @Bean
    WebSessionIdResolver webSessionIdResolver() {
        var resolver = new CookieWebSessionIdResolver();
        resolver.setCookieName("__Host-SESSION");
        resolver.addCookieInitializer(builder -> builder
            .path("/")
            .secure(true)
            .httpOnly(true)
            .sameSite("Lax"));
        return resolver;
    }
}
```

When `Path=/app` is needed, rename the cookie **without `__Host-`**:

```java
// Replace once inside the same bean; DO NOT combine with the __Host- prefix.
resolver.setCookieName("APP_SESSION");
resolver.addCookieInitializer(builder -> builder
    .path("/app")
    .secure(true)
    .httpOnly(true)
    .sameSite("Lax"));
```

If a broad `Domain` is needed, the builder offers `domain("example.test")`, but use it only after reviewing subdomain sharing. `__Host-` cookies **must never be combined** with `domain(...)`.

**Choose a single policy configuration source**: Spring Boot reactive cookie properties or a custom resolver bean compatible with Spring Session Reactive. If both exist, check which bean is actually selected rather than expecting values to auto-merge.

### 13.3. Reactive security chain

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
class ReactiveCookieScopeSecurity {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/login", "/public/**").permitAll()
                .anyExchange().authenticated())
            .formLogin(Customizer.withDefaults())
            .csrf(Customizer.withDefaults())
            .build();
    }
}
```

This is **Reactive**, without `HttpSession` or `HttpSecurity.sessionManagement()`. With default form login and `WebSessionServerSecurityContextRepository`, saving `SecurityContext` rotates the ID for fixation protection. With a custom repository, separately test that the old ID loses privileges.

### 13.4. When does WebSession emit a cookie?

Simply calling `exchange.getSession()` can produce an unstarted `WebSession` object. Without attributes and without `start()`, the browser may **not receive a cookie** on GET. Never inspect a read-only public endpoint lacking `Set-Cookie` and conclude `Path`/`Domain` is broken.

Deliberately create a session in tests:

```java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;
import org.springframework.web.server.WebSession;
import reactor.core.publisher.Mono;

@RestController
class SessionBootstrapForTest {

    @GetMapping("/test/bootstrap-session")
    Mono<ResponseEntity<Void>> bootstrap(ServerWebExchange exchange) {
        return exchange.getSession()
            .doOnNext(WebSession::start)
            .thenReturn(ResponseEntity.noContent().build());
    }
}
```

**Include this endpoint only in test profiles** and permit anonymous access in the test security chain. Do not deploy an unconditional session-creating endpoint in production unless needed, as it adds store load. The backend decides the ID and cookie; the browser later filters `Domain`/`Path` on real requests.

## 14. CORS, SameSite, Secure, and CSRF remain independent conditions

An SPA at `https://app.example.test` calling `https://api.example.test/account` may need:

```javascript
// Cross-origin, yet same-site in schemeful same-site terms.
const response = await fetch("https://api.example.test/account", {
  method: "GET",
  credentials: "include"
});
if (!response.ok) throw new Error("API did not return a successful response");
```

**CORS** decides whether the browser lets JavaScript on the SPA's origin read the API response. Cookie `Domain`/`Path` decide whether the browser sends credentials to the **API host/path**. `SameSite=Lax` or `Strict` normally does not block this **same-site** request merely for being cross-origin. If the API cookie is set by `api.example.test` itself as host-only, the browser can still send it **to the API** without widening `Domain`.

| Question | Governing component |
| --- | --- |
| Is a cookie from `app.example.test` sent to `api.example.test`? | Cookie **`Domain`/host-only**; `Path` and remaining flags. |
| Is a cookie on `api.example.test` sent to `/api/me`? | **`Path`** and other cookie conditions. |
| Can JavaScript at `app.example.test` read `api.example.test`'s response? | **CORS**, `Access-Control-Allow-Origin`, and `Access-Control-Allow-Credentials`. |
| Does the browser send cookies on cross-site requests? | **`SameSite`**, `Secure`, browser privacy policy, partitioning. |
| Is a POST valid when the browser automatically attaches cookies? | **CSRF protection**, alongside session/authentication/authorization. |
| Does the user have permission to access another account's data? | Server-side **authorization**, not `Domain`/`Path`. |

If the API accepts cross-origin credentials, CORS needs an explicit trusted-origin allowlist, `Access-Control-Allow-Credentials: true`, and preflight handling for allowed methods/headers; never use `Access-Control-Allow-Origin: *` with credentials. Spring Security must apply CORS before preflights are rejected for missing authentication.

### 14.1. CSRF cookies do not necessarily share the session cookie's Domain/Path

An SPA may need to read a CSRF token to send `X-CSRF-TOKEN` or `X-XSRF-TOKEN`. This **does not mean** JavaScript must read the session cookie:

- **Session cookie:** should be `Secure; HttpOnly`, host-only if possible; browser attaches it automatically when scope matches.
- **CSRF token:** can come from a view/JSON endpoint or a separate `XSRF-TOKEN` cookie if the request handler/repository supports SPAs. The CSRF cookie may need `HttpOnly=false` **only if JS truly must read it**.
- If the token is issued on `api.example.test` as a host-only cookie, JavaScript at `app.example.test` **cannot read that cookie directly via `document.cookie`**; consider a CORS-enabled API CSRF endpoint or a BFF design.
- Setting `Domain=example.test` on a CSRF cookie merely so app JS can read it widens scope and requires XSS/subdomain-trust review. Never substitute a broad `Domain` for secure token exchange.

After login/logout, CSRF tokens may be revoked and require re-issuance; a `403` on POST can be a **CSRF** failure, distinct from a `401` caused by an unsent cookie. Classify the error before changing `Domain`/`Path`.

### 14.2. Never use domain cookies as a "CSRF barrier"

`Domain` is primarily a **sending rule**, not an anti-forgery mechanism. Even if a cookie is host-only to `api.example.test`, a cross-site request to the API can still carry the cookie when SameSite/browser policies permit and the request targets that host. You need CSRF tokens and Origin/Fetch Metadata policies for unsafe requests, not merely host-only scoping.

## 15. Unit-testing cookie attributes with `ResponseCookie`

Spring Framework provides `ResponseCookie` to build and inspect `Set-Cookie` headers. The unit test below checks **the cookie configuration built by code**, not browser path/domain matching.

```java
import org.junit.jupiter.api.Test;
import org.springframework.http.ResponseCookie;

import static org.junit.jupiter.api.Assertions.*;

class CookieScopePolicyTest {

    @Test
    void hostOnlySessionCookieHasNoDomainAndRootPath() {
        var cookie = ResponseCookie
            .from("__Host-SESSION", "opaque-test-id")
            .path("/")
            .secure(true)
            .httpOnly(true)
            .sameSite("Lax")
            .build();

        assertEquals("__Host-SESSION", cookie.getName());
        assertNull(cookie.getDomain());
        assertEquals("/", cookie.getPath());
        assertTrue(cookie.isSecure());
        assertTrue(cookie.isHttpOnly());
        assertEquals("Lax", cookie.getSameSite());
        assertFalse(cookie.toString().contains("Domain="));
    }

    @Test
    void explicitlySharedCookieHasExpectedDomainAndPath() {
        var cookie = ResponseCookie
            .from("SHARED_SESSION", "opaque-test-id")
            .domain("example.test")
            .path("/app")
            .secure(true)
            .httpOnly(true)
            .sameSite("Lax")
            .build();

        assertEquals("example.test", cookie.getDomain());
        assertEquals("/app", cookie.getPath());
        assertTrue(cookie.toString().contains("Domain=example.test"));
        assertTrue(cookie.toString().contains("Path=/app"));
    }
}
```

**Do not use this unit test to conclude browsers accept the cookie.** `ResponseCookie` can represent headers invalid for `__Host-` (like adding `Domain`) even though supporting browsers reject them. Java builders and servers do not replace browser enforcement.

### 15.1. Testing deletion headers with matching scope

```java
import java.time.Duration;
import org.junit.jupiter.api.Test;
import org.springframework.http.ResponseCookie;

import static org.junit.jupiter.api.Assertions.*;

class CookieScopeDeletionTest {

    @Test
    void deletingSharedCookieRepeatsDomainAndPath() {
        var deletion = ResponseCookie.from("SHARED_SESSION", "")
            .domain("example.test")
            .path("/app")
            .maxAge(Duration.ZERO)
            .secure(true)
            .httpOnly(true)
            .sameSite("Lax")
            .build();

        String header = deletion.toString();
        assertTrue(header.contains("Max-Age=0"));
        assertTrue(header.contains("Domain=example.test"));
        assertTrue(header.contains("Path=/app"));
    }
}
```

`Duration.ZERO` produces `Max-Age=0` per the builder. Some builders/frameworks interpret a **negative maxAge** as "omit the attribute," so **never use negative numbers as a default deletion method**. Real browser tests are still needed to confirm the cookie vanished from the right scope; builders do not perform deletion inside the browser.

## 16. Unit-testing WebFlux's `CookieWebSessionIdResolver`

Verify the resolver bean emits the intended name/domain/path. With Spring Test:

```java
import org.junit.jupiter.api.Test;
import org.springframework.http.ResponseCookie;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.web.server.session.CookieWebSessionIdResolver;

import static org.junit.jupiter.api.Assertions.*;

class ReactiveCookieScopeResolverTest {

    @Test
    void hostOnlyResolverEmitsExpectedScope() {
        var resolver = new CookieWebSessionIdResolver();
        resolver.setCookieName("__Host-SESSION");
        resolver.addCookieInitializer(cookie -> cookie
            .path("/")
            .secure(true)
            .httpOnly(true)
            .sameSite("Lax"));

        var exchange = MockServerWebExchange.from(
            MockServerHttpRequest.get("https://api.example.test/me"));

        resolver.setSessionId(exchange, "opaque-test-id");

        ResponseCookie emitted = exchange.getResponse()
            .getCookies().getFirst("__Host-SESSION");

        assertNotNull(emitted);
        assertNull(emitted.getDomain());
        assertEquals("/", emitted.getPath());
        assertTrue(emitted.isSecure());
        assertTrue(emitted.isHttpOnly());
        assertEquals("Lax", emitted.getSameSite());
    }

    @Test
    void sharedResolverExplicitlySetsDomainAndPath() {
        var resolver = new CookieWebSessionIdResolver();
        resolver.setCookieName("SHARED_SESSION");
        resolver.addCookieInitializer(cookie -> cookie
            .domain("example.test")
            .path("/api")
            .secure(true)
            .httpOnly(true)
            .sameSite("Lax"));

        var exchange = MockServerWebExchange.from(
            MockServerHttpRequest.get("https://api.example.test/api/me"));

        resolver.setSessionId(exchange, "opaque-test-id");

        ResponseCookie emitted = exchange.getResponse()
            .getCookies().getFirst("SHARED_SESSION");

        assertNotNull(emitted);
        assertEquals("example.test", emitted.getDomain());
        assertEquals("/api", emitted.getPath());
    }
}
```

This tests the **resolver**, not the browser. `MockServerWebExchange` does not simulate a browser dropping cookies with mismatched Domain/Path across other requests. If you manually inject `Cookie` into a mock request, the test exercises Spring code yet **does not prove a real browser sends that cookie**.

### 16.1. Spring Session/Boot customizations can replace the active bean

When using Spring Session Reactive with a custom `WebSessionIdResolver`, retrieve **the bean from the real application context** in integration tests rather than calling `new CookieWebSessionIdResolver()` and assuming production config matches. Likewise, a custom `DefaultCookieSerializer` can override Boot Servlet policies.

Tests must target **the actual active `SecurityFilterChain`/`WebSessionManager`/`SessionRepository`**, not merely an isolated helper.

## 17. HTTP integration tests verifying real `Set-Cookie`

`MockMvc` often does not reproduce how the Servlet container emits `JSESSIONID` and cookie attributes; `MockWebSession` does not perform browser cookie-jar selection. To verify configuration:

1. Start the app with an **embedded container** or HTTP server and the appropriate session store.
2. Hit an endpoint that actually **creates or starts a session**; stateless public GETs may emit no cookie.
3. Inspect **all** `Set-Cookie` response headers; select the session cookie by name.
4. Assert no `Domain` in host-only policy; matching `Path=/`, `Secure`, `HttpOnly`, `SameSite`.
5. Test the same session across protected GET endpoints, login rotation/logout/CSRF.
6. Route traffic through the **proxy/gateway** if production rewrites hosts/paths.

### 17.1. WebTestClient: example verifying actually emitted cookies

Suppose the WebFlux app exposes `GET /test/bootstrap-session` **strictly in the test profile** from section 13:

```java
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.junit.jupiter.api.Assertions.*;

// Test body inside a class with WebTestClient client bound to the app.
@Test
void bootstrapEmitsHostOnlyCookie() {
    var result = client.get().uri("/test/bootstrap-session")
        .exchange()
        .expectStatus().isNoContent()
        .expectBody()
        .returnResult();

    List<String> headers = result.getResponseHeaders()
        .getOrEmpty(HttpHeaders.SET_COOKIE);

    String sessionHeader = headers.stream()
        .filter(v -> v.startsWith("__Host-SESSION="))
        .findFirst()
        .orElseThrow();

    assertTrue(sessionHeader.contains("Path=/"));
    assertTrue(sessionHeader.contains("Secure"));
    assertTrue(sessionHeader.contains("HttpOnly"));
    assertTrue(sessionHeader.contains("SameSite=Lax"));
    assertFalse(sessionHeader.contains("Domain="));
}
```

This is a **test body excerpt**: configure `WebTestClient` with the application context or a real server, with a security rule permitting `/test/bootstrap-session` in tests. `WebTestClient.bindToApplicationContext` tests the response chain yet **does not replace** browser/edge testing. To verify `Set-Cookie` behind a proxy, point the client at **the public HTTPS URL**.

**Never print `sessionHeader`** while debugging; it contains the session ID. Assertions should report only missing flags/scope without leaking credentials into CI logs.

### 17.2. Servlet: verifying cookies emitted by the container or Spring Session

An HTTP integration test can run:

```text
GET  /login                    -> creates session A (if login uses sessions)
POST /login  + cookie A + CSRF -> receives session B after authentication
GET  /account + cookie B       -> authenticated
GET  /account + old cookie A   -> NOT authenticated
POST /logout + cookie B + CSRF -> session B invalidated per policy
GET  /account + old cookie B   -> NOT authenticated
```

If **no session A existed** before login, do not require "A must differ from B" when A never existed. Create a real anonymous session (e.g., via the CSRF token form) before testing session fixation.

Along this path, verify `Domain`/`Path` of session B match policy, and logout emits a deletion cookie with matching scope. If two `Set-Cookie` headers share the same name with different scopes, flag a cookie shadowing risk and audit migration.

## 18. Browser E2E: testing whether cookies are actually sent

`curl`, `WebTestClient`, and `MockMvc` can **send `Cookie` headers manually**. They do not enforce full browser policy when selecting cookies by `Domain`/`Path`/`Secure`/`SameSite`. To prove a host-only cookie **is not** sent to a sibling subdomain, you need a real browser or automation (Playwright/Selenium) with hostnames that genuinely resolve.

### 18.1. Test environment model

```text
https://app.example.test
    /test/issue-session      -> Set-Cookie test session
    /test/cookie-present     -> returns "present" if request has matching cookie name
    /shop/cart

https://api.example.test
    /test/cookie-present     -> returns "present" or "absent"
    /api/me

https://legacy.example.test
    /test/cookie-present     -> returns "present" or "absent"

All test hosts must use HTTPS, DNS/dev mapping, and certificates
accepted by browser automation.
```

These endpoints are **fixtures strictly for test environments**. Never make a public production endpoint echo raw cookie values or `Authentication`. When writing `cookie-present`, return only a boolean/status string allowed for tests; the backend must never expose session IDs in JSON responses.

### 18.2. Playwright test for host-only cookies

Suppose the fixture `/test/issue-session` on `app.example.test` sets host-only `APP_SESSION` with `Path=/`, and every `cookie-present` returns `present`/`absent` depending on whether the request carries `APP_SESSION`:

```typescript
import { test, expect } from "@playwright/test";

test("host-only cookie is not sent to sibling subdomain", async ({ browser }) => {
  const context = await browser.newContext();
  const page = await context.newPage();

  await page.goto("https://app.example.test/test/issue-session");
  await page.goto("https://app.example.test/test/cookie-present");
  await expect(page.locator("body")).toContainText("present");

  await page.goto("https://api.example.test/test/cookie-present");
  await expect(page.locator("body")).toContainText("absent");

  await context.close();
});
```

The test compares behavior **within the same browser context** across two hosts; do not assume two independent `context`s share cookies. If the API server sets its own **same-named** cookie beforehand, start from a clean browser context and control fixtures so no competing cookie exists.

### 18.3. Browser E2E for `Path=/shop`

Suppose the fixture sets cookie `CART_SESSION` with `Path=/shop`:

```typescript
test("path scope includes shop but excludes shopping and api", async ({ browser }) => {
  const context = await browser.newContext();
  const page = await context.newPage();

  await page.goto("https://app.example.test/shop/issue-session");
  await page.goto("https://app.example.test/shop/cookie-present");
  await expect(page.locator("body")).toContainText("present");

  await page.goto("https://app.example.test/shopping/cookie-present");
  await expect(page.locator("body")).toContainText("absent");

  await page.goto("https://app.example.test/api/cookie-present");
  await expect(page.locator("body")).toContainText("absent");

  await context.close();
});
```

Endpoints must check **the exact `CART_SESSION` cookie name**, not return `present` merely because the browser sent *any* cookie. This is an **illustrative test layout** requiring concrete learner fixtures. Never write session IDs into the page just to run tests.

### 18.4. Domain cookies and negative tests

In another test profile, set `SHARED_SESSION` with `Domain=example.test; Path=/`. The browser can send it to both `app.example.test` and `api.example.test`. Also test:

- A response from `app.example.test` setting `Domain=other.test` → browser rejects it.
- A response setting `Domain=com` or a public suffix → browser rejects it.
- A cookie named `__Host-SESSION` with `Domain=example.test` → prefix-supporting browsers reject it.
- A `Path=/shop` cookie is not sent to `/shopping`.
- A `Secure` cookie is not sent over plain HTTP (do not rely on localhost exceptions).

**Never treat a test on a single browser as a guarantee across all browsers.** Run Chromium, Firefox, and WebKit against TLS test hosts. Inspect DevTools cookie-blocked reasons and request headers **without printing credential values**.

## 19. Domain/Path regression test matrix

| ID | Scenario | Expected result |
| --- | --- | --- |
| D01 | App sets cookie **without Domain** | Browser sends it only to the setting hostname when other scope rules match. |
| D02 | `app.example.test` sets `Domain=example.test` | Browser may send it to the root domain and subdomains. |
| D03 | App sets `Domain=app.example.test` | Cookie can also reach **sub.app.example.test**; not host-only. |
| D04 | App tries setting `Domain=api.example.test` from sibling host | Browser rejects the cookie. |
| D05 | App tries setting `Domain=other.test` | Browser rejects the cookie. |
| D06 | App tries setting `Domain=com`/public suffix | PSL-enforcing browser rejects it. |
| D07 | Using `Domain=.example.test` | Leading dot does not behave differently from normal parent Domain. |
| D08 | Two services on same hostname, different ports | Host-only cookie can apply to both ports if flags/path match. |
| D09 | `Path=/shop`, request `/shop` | Cookie is sent if other conditions hold. |
| D10 | `Path=/shop`, request `/shop/cart` | Cookie is sent. |
| D11 | `Path=/shop`, request `/shopping` | Cookie is **not** sent. |
| D12 | `Path=/shop/`, request `/shop` | Cookie is not sent because path does not match. |
| D13 | Omitting Path when setting cookie at `/shop/login` | Check that browser default-path does not automatically cover all routes. |
| D14 | `Domain=example.test; Path=/app` to `api.example.test/api` | Not sent due to wrong path, even though domain matches. |
| D15 | App's host-only cookie to sibling api | Not sent, even when both hosts are same-site. |
| D16 | API sets its own host-only cookie, SPA calls API | Browser sends it to API if CORS/credentials/SameSite match. |
| D17 | `__Host-SESSION`, `Secure; Path=/`, no Domain | Supporting browser accepts it. |
| D18 | `__Host-SESSION` includes Domain | Supporting browser rejects it. |
| D19 | `__Host-SESSION` has Path other than `/` | Supporting browser rejects it. |
| D20 | Two same-named `SESSION` cookies on different paths | Requests matching both may send two values; server must not pick the wrong one. |
| D21 | Untrusted subdomain sets parent-domain cookie | Test cookie tossing risk; does not affect host-only `__Host-` cookies. |
| D22 | Deleting `Path=/app` `SESSION` using `Path=/` | Old `/app` cookie may survive; test catches wrong deletion scope. |
| D23 | Deleting `Domain=example.test` using host-only deletion | Old Domain cookie may survive; must delete with matching scope. |
| D24 | Renaming from `JSESSIONID` to `__Host-SESSION` | Old cookie cleaned up or handled in migration; no session ambiguity. |
| D25 | Servlet `context-path=/app`, cookie `Path=/app` | Login, CSRF POST, OAuth callback, and saved requests all receive right-path cookie. |
| D26 | Proxy rewrites `/portal` → `/` | Public cookie Path and callback/redirect URIs still match browser URLs. |
| D27 | Spring Session custom serializer | Real `Set-Cookie` uses expected Domain/Path after bean override. |
| D28 | WebFlux custom resolver | `ResponseCookie` unit test and HTTP test verify flags/scope. |
| D29 | Public GET creates no WebSession | Do not expect a cookie before a session starts. |
| D30 | Servlet login with valid pre-login session A | New ID B; old A has none of B's privileges. |
| D31 | Logout with B then retry old cookie B | Server never restores `Authentication` from old ID. |
| D32 | Cookie Domain/Path match yet API returns 403 | Check CSRF/authorization separately; never change cookie scope blindly. |
| D33 | Same-site cross-origin SPA calls API | Proper CORS/credentials; no need to default to broad Domain sharing. |
| D34 | Multi-node Spring Session Redis | ID B maps to right state; old A loses privileges on every node. |
| D35 | `Secure` cookie, request over HTTP | Cookie withheld on plain HTTP; HTTPS/proxy accurate. |
| D36 | Browser deletes old cookie while store hasn't invalidated | Test proves old ID from separate client is still rejected by server after logout. |

**Three non-interchangeable assertion groups:** (1) cookie header has right Domain/Path, (2) **browser actually sends the right cookie** to the target URL, (3) **server authenticates/authorizes properly with that ID**. A test checking only `Set-Cookie` cannot prove all three.

## 20. Troubleshooting via decision table

| Symptom | Causes to check | Resolution |
| --- | --- | --- |
| Logged in on `app`, API `api` returns 401 | `app`'s host-only cookie doesn't reach `api`; API hasn't set its own cookie; CORS/credentials wrong | Check scope at API host and session architecture; never blindly set broad Domain. |
| `/shop` works but `/api` is anonymous | Cookie has `Path=/shop` | Align Path with real boundary or separate sessions; test in browser. |
| `/shopping` omits `Path=/shop` cookie | Browser path-matching is working properly | Do not replace with sloppy prefix checks; review Path vs. routes. |
| App on another port of same hostname also receives cookie | Cookies are not isolated by port | Separate hostnames across trust boundaries; never treat ports as isolation. |
| Minor subdomain receives main app's session cookie | Cookie has `Domain=example.test` | Use host-only/`__Host-`; review trusted subdomains. |
| Browser rejects `__Host-SESSION` | Domain present, missing Secure, Path not `/`, or not HTTPS | Follow prefix rules; inspect blocked reason in DevTools. |
| `SESSION` remains after logout | Deleted with wrong Path/Domain; duplicate same-named cookies | Delete each scope properly; verify server session invalidation too. |
| Two `SESSION` cookies appear on request | Cookie shadowing from different paths/domains | Use distinct names, clean up during migration, never rely on parser order. |
| Request carries right cookie name yet server sees anonymous | Session store missing ID, timed out, wrong security context repository | Separate cookie transmission from authentication persistence. |
| OAuth2 callback reports missing `state` | Callback Path/host didn't receive session cookie, or wrong request repo/TTL | Check callback public URL, cookie presence, and session store; keep state check. |
| CORS rejected despite cookie being sent | Disallowed origin, blocked credentials/preflight | Fix CORS security config; never treat Domain as a fix. |
| POST returns `403` while GET succeeds | Missing/invalid CSRF token or insufficient authority | Inspect CSRF repository/request handler and authorization. |
| Localhost works yet production fails | Different Domain/host name, `Secure`, prefix, proxy, or TLS | Use production-like HTTPS test hosts and inspect the edge. |
| Boot YAML right yet `Set-Cookie` differs | Spring Session `DefaultCookieSerializer` or WebFlux resolver/proxy override | Identify the active writer; eliminate overlapping configs. |
| Unexpected cookie Path after deploy | Context path, `X-Forwarded-Prefix`, proxy path rewriting, or default-path | Test real public URLs/browsers; verify trusted forwarded headers. |
| Chrome works while other browsers fail | Cookie policy, prefix/PSL/third-party behavior differences | Test Chromium/Firefox/WebKit; stop relying on localhost exceptions. |
| SSO shares Domain cookie yet app B is unauthenticated | No shared compatible `SecurityContext`/session store | Use proper SSO/OIDC or design shared sessions with threat review. |

### 20.1. Systematic debugging order

1. **Identify target public URL:** scheme, host, port, path; did the request arrive via navigation, redirect, fetch, or iframe?
2. **Inspect cookie-setting response:** from which host, and what are `Set-Cookie` name/Domain/Path/Secure/SameSite/Max-Age?
3. **Inspect browser storage:** was the cookie accepted or blocked? Are there duplicate names with different scopes?
4. **Inspect real request:** does the browser send the **cookie name** to the endpoint? If not, check Domain/Path/Secure/SameSite/expiry one by one.
5. **If cookie was sent:** does the session store have the ID, is TTL valid, and did `SecurityContext` load?
6. **If authenticated:** did CSRF/authorization/HTTP firewall reject it?
7. **Inspect lifecycle:** session fixation rotation on login, cookie migration on name/scope changes, invalidation on logout, proxy/callback paths.

Never log raw cookie values, session IDs, OAuth codes/states, or CSRF tokens. Log an independent request ID, route template, boolean `cookiePresent`, `domainMatched`/`pathMatched` where diagnostic tooling supports it, and status code. `HttpOnly` **does not hide session cookies from backend/proxy logs**; redaction is a separate responsibility.

## 21. Hands-on exercises

Build a small Spring Security Servlet app and a WebFlux app alongside a set of HTTPS test hosts. Create test endpoints **strictly in the test profile**, keeping CSRF and authorization active.

1. **Host-only:** from `app.example.test` set a cookie without `Domain`. Navigate the browser to `app` and `api.example.test`; confirm the cookie is sent only to `app`.
2. **Parent Domain:** set `Domain=example.test` and test `app`, `api`, and `legacy`; note why this exposes credentials to more hosts.
3. **Public suffix:** try `Domain=com` or an unrelated domain; observe the browser rejecting it rather than writing regex to guess parent domains.
4. **Ports:** run two apps on different ports of the same hostname, verify the cookie is shared when policy matches, and explain the difference from same-origin.
5. **Path:** set `Path=/shop`, test `/shop`, `/shop/cart`, `/shopping`, `/api`; compare with `Path=/shop/`.
6. **Default Path:** emit a cookie at `/shop/login` without specifying `Path`; observe which scope the browser chooses.
7. **Cookie tossing:** in a controlled environment, create two same-named cookies with different Path/Domain; observe requests can send both without printing secret values.
8. **`__Host-`:** test one valid header and three invalid headers (Domain, Path, missing Secure); verify browsers reject the invalid ones.
9. **Servlet Boot:** configure host-only `__Host-SESSION` and an `APP_SESSION; Path=/app` profile; test login, logout, CSRF, and saved requests.
10. **Spring Session:** test host-only and shared-Domain `DefaultCookieSerializer` separately in tests; do not run conflicting beans simultaneously.
11. **WebFlux:** test `CookieWebSessionIdResolver`, then `WebTestClient`/browser E2E with a `WebSession`-starting endpoint.
12. **Reverse proxy:** rewrite `/portal` to backend root; verify browser cookie Path and callback redirects against **the public URL**.
13. **Logout/migration:** rename/rescope the cookie, expire the old cookie accurately, then verify the old session ID holds no privileges.
14. **CSRF/Authorization:** test POST missing a token and accessing unauthorized resources; having the cookie sent must never turn them into valid actions.

**Self-check questions:**

- Why does omitting `Domain` differ from `Domain=app.example.test`?
- Why is `Domain=.example.test` not a way to create a host-only cookie?
- Why do browsers reject `Domain=co.uk`, and why must you never derive the parent by slicing the last two host labels?
- Why doesn't `Path=/shop` match `/shopping`?
- Why can two services on different ports of the same hostname receive one host-only cookie?
- Why doesn't `Cookie: SESSION=A; SESSION=B` tell the backend the Domain/Path of A and B?
- Why must `__Host-SESSION` use `Path=/`, yet still does not replace authentication/authorization?
- Why doesn't `Domain=example.test` automatically provide SSO for Spring Security?
- Why can a POST with a properly scoped cookie still get `403`?
- Why doesn't deleting a cookie with `Path=/` necessarily delete a `Path=/app` cookie?
- What three distinct things do `ResponseCookie` tests, HTTP `Set-Cookie` tests, and browser E2E tests prove?

## 22. Summary

- **Omit `Domain` → host-only**: browsers send the cookie to **the exact hostname that set it**, without sharing to sibling subdomains.
- **Set `Domain=example.test` → cookie sent to parent domain and subdomains**, widening credential exposure; use only after reviewing trust boundaries.
- **`Path` selects request paths** on `/` segment boundaries; `/shop` does not match `/shopping`. If `Path` is omitted, browsers may derive the directory of the cookie-setting URL.
- **Domain and Path are independent sending filters**, not authorization boundaries. Cookies are not isolated by port, and `Path` does not protect other apps sharing an origin.
- **Same-named cookies with different scopes can be sent together**, and the server receives no scope metadata. Use distinct names/host-only/`__Host-` to mitigate cookie tossing/shadowing.
- **`__Host-` requires HTTPS, `Secure`, `Path=/`, and no `Domain`**; it reduces parent/subdomain/path cookie overwrites, yet does not replace session fixation protection.
- **Deleting cookies requires matching name + scope**, while logout must revoke server-side session/authentication per policy.
- **Servlet, Spring Session, and WebFlux have different cookie configuration points**: Boot Servlet properties, `DefaultCookieSerializer`, or `CookieWebSessionIdResolver`; inspect the real writer, especially behind proxies.
- **CORS/CSRF/SameSite/Secure/HttpOnly/session fixation/authorization are complementary layers** in `SPRING_SECURITY_HTTP_PROTECTION`. A cookie being sent only means the browser transmitted a credential; the server must still validate and authorize the request.
- **Test across all three layers:** Java builder/resolver tests → HTTP `Set-Cookie`/session store → browser E2E across multiple hosts and paths. Never substitute `curl` manually attaching cookies for browser policy.

## Official references

- [MDN — Set-Cookie: Domain, Path, Secure, HttpOnly, SameSite and cookie prefixes](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie)
- [MDN — Using HTTP Cookies: Scope of cookies](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Cookies)
- [MDN — Cookie request header: Multiple cookies with same name](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cookie)
- [MDN — Document.cookie: Path is not a security boundary](https://developer.mozilla.org/en-US/docs/Web/API/Document/cookie)
- [MDN — Secure Cookie Configuration](https://developer.mozilla.org/en-US/docs/Web/Security/Practical_implementation_guides/Cookies)
- [RFC 6265 — HTTP State Management Mechanism: Domain/Path Matching and Security](https://www.rfc-editor.org/rfc/rfc6265.html)
- [Public Suffix List](https://publicsuffix.org/)
- [Spring Boot — Common Application Properties: Servlet/Reactive Session Cookies](https://docs.spring.io/spring-boot/appendix/application-properties/index.html)
- [Spring Boot — Servlet Web Application Configuration](https://docs.spring.io/spring-boot/reference/web/servlet.html)
- [Spring Session — Common Configurations: DefaultCookieSerializer, CookieWebSessionIdResolver](https://docs.spring.io/spring-session/reference/configuration/common.html)
- [Spring Framework — CookieWebSessionIdResolver API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/server/session/CookieWebSessionIdResolver.html)
- [Spring Framework — ResponseCookie.ResponseCookieBuilder API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/ResponseCookie.ResponseCookieBuilder.html)
- [Spring Framework — WebSession API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/server/WebSession.html)
- [Spring Security — Servlet Session Management / Fixation Protection](https://docs.spring.io/spring-security/reference/servlet/authentication/session-management.html)
- [Spring Security — Servlet CSRF Protection](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html)
- [Spring Security — Reactive CSRF Protection](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html)
- [Spring Security — WebFlux Security Configuration](https://docs.spring.io/spring-security/reference/reactive/configuration/webflux.html)
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
- [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html)
