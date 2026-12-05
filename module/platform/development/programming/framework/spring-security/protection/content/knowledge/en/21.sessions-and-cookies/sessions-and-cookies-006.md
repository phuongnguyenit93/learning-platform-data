# Secure, HttpOnly, and the responsibility of each cookie attribute

> **Chapter:** Sessions and cookies  
> **Scope:** Session cookies and CSRF cookies in Spring Security **Servlet** and **Reactive WebFlux** applications, deployed over HTTPS/reverse proxies.  
> **Objective:** Understand precisely what `Secure` and `HttpOnly` protect against; choose appropriate `SameSite`, `Domain`, `Path`, lifetime, and prefixes; configure them in Spring Boot/Spring Session/WebFlux; test cookies via HTTP responses; and diagnose login, CSRF, and cross-origin errors.

In the `SPRING_SECURITY_HTTP_PROTECTION` module, learners apply HTTP and browser defense layers from CSRF, CORS, security headers, CSP, and HSTS to HTTP firewall and session protection. The module addresses both Servlet and Reactive, requiring realistic configuration, web attack scenario testing, and diagnosing deployment conflicts. This lesson asks a foundational question: **is a session cookie with `Secure; HttpOnly` already secure enough?** The answer is **no** — those two attributes solve *two specific problems*, while how the browser chooses which requests receive the cookie, host/path scoping, expiration timing, session revocation, and forged-request protection all require separate policies.

## 1. What is a cookie? How do browsers receive and send them?

A cookie is a `name=value` pair stored by the browser according to rules delivered by the server in the **`Set-Cookie` response header**. On matching requests, the browser sends back the **`Cookie` request header**, usually **without attributes** such as `Secure`, `HttpOnly`, or `SameSite`.

```http
# Server sets the session cookie after creating/rotating a session.
HTTP/1.1 200 OK
Set-Cookie: __Host-SESSION=opaque-demo-id; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store

# Browser sends the matching cookie to a valid host/scheme/path:
GET /account HTTP/1.1
Host: app.example.test
Cookie: __Host-SESSION=opaque-demo-id
```

`opaque-demo-id` is a dummy value. A real session ID is a **bearer credential** — never print it in logs, URLs, analytics, or live examples. The server uses the ID to look up `HttpSession` (Servlet) or `WebSession` (Reactive), then determines identity and session data per the authentication mechanism.

Key distinctions:

| Header/object | Who creates it, who uses it? | Meaning |
| --- | --- | --- |
| `Set-Cookie` response | Server creates; browser parses and stores. | Defines value + scope + lifetime + flags. |
| `Cookie` request | Browser selects matching cookies and sends them. | Normally sends only `name=value`; **does not send flags back**. |
| `HttpSession`/`WebSession` | Managed by server/container/session store. | Holds session state; can exist/expire independently of browser cookie lifetime. |
| `document.cookie` | JavaScript on the page, restricted by cookie policy. | Cannot see `HttpOnly` cookies; **not** the browser's entire cookie jar. |
| Cookie storing CSRF token | May need JavaScript to read it to add a header. | **Not** an authenticated session cookie; has a different `HttpOnly` policy if SPA design requires it. |

**What is an "HTTP-only cookie"?** It is a cookie emitted by the server with the **`HttpOnly`** attribute; it does not mean the cookie is sent only over unencrypted HTTP. `HttpOnly` and `Secure` can, and for session cookies **should**, be used together.

## 2. `Secure`: restricting the cookie's transport channel

`Secure` instructs the browser to send the cookie only over a **secure connection**, typically **HTTPS**. As a result, the session cookie is not unintentionally attached to plain HTTP requests. Some browsers grant an exception for `localhost` in development; **never rely on that exception for real domains**.

```http
Set-Cookie: SESSION=opaque-demo-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

### 2.1. With and without `Secure`

```mermaid
flowchart TD
    A["Browser holds SESSION with Secure"] --> B{"Which URL is requested?"}
    B -- "https://app.example.test/account" --> C["May send cookie if Domain/Path/SameSite match"]
    B -- "http://app.example.test/account" --> D["Does not send Secure cookie over public HTTP"]
    C --> E["Server uses session ID to look up session"]
    D --> F["Does not receive this session credential"]
```

**Limits of `Secure`:**

- `Secure` **does not separately encrypt the cookie payload**; transport security is provided by TLS/HTTPS.
- It **does not prevent JavaScript from reading the cookie** without `HttpOnly`.
- It **does not stop XSS** from acting on the UI or sending valid requests while the victim is logged in.
- It **does not stop CSRF**: the browser can still automatically send the cookie to the application in policy-allowed situations.
- It **does not rotate the session ID after login**; session fixation protection requires its own mechanism.
- It does not guarantee the application/proxy always emits the cookie properly: inspect `Set-Cookie` on responses **after TLS termination**.

### 2.2. Why are HTTPS and HSTS still needed?

A `Secure` cookie helps avoid carrying session credentials over HTTP, yet the web pages themselves also need to be served securely. **HTTPS** protects requests/responses; **HSTS** instructs supporting browsers not to attempt downgrades to HTTP once the policy is known (and may qualify for preloading). Deploy HTTPS/HSTS properly across hosts, proxies, and certificates.

Do not replace `Secure` with HSTS, or vice versa. A browser visiting a host for the first time before knowing an HSTS policy may still start with HTTP; a `Secure` session cookie prevents sending the credential over that channel. Conversely, HTML or JavaScript loaded over HTTP already poses security issues even if the session cookie was withheld.

### 2.3. TLS termination at a reverse proxy

Common topology:

```mermaid
flowchart LR
    B["Browser"] -- "HTTPS" --> P["Load balancer / reverse proxy"]
    P -- "Internal HTTP (trusted network)" --> A["Spring Boot"]
    A -- "Set-Cookie session" --> P
    P -- "HTTPS + Set-Cookie" --> B
```

If the application guesses `request.isSecure()` from the plain HTTP proxy → app hop, the cookie may **lack `Secure`** even though the browser uses HTTPS. Conversely, forcing `Secure` in an environment where browsers connect only over HTTP prevents the session cookie from being sent back, causing "logged in, then session lost."

For production, prefer **explicitly configuring `Secure=true` on session cookies** and processing forwarded headers from **trusted proxies**. Never blindly accept client-supplied `X-Forwarded-Proto` from the Internet to trick the application. Inspect the actual browser response; correct YAML is not enough if a proxy rewrites `Set-Cookie`.

## 3. `HttpOnly`: restricting JavaScript from reading or modifying the cookie

`HttpOnly` blocks ordinary JavaScript APIs such as `document.cookie` and the Cookie Store API from accessing that cookie. Its goal is reducing **direct session ID theft via XSS**.

```http
Set-Cookie: __Host-SESSION=opaque-demo-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

### 3.1. Common point of confusion

**`HttpOnly` does not stop the browser from sending the cookie on requests initiated by JavaScript.** If page script executes:

```javascript
// Same-origin request: the browser can send the HttpOnly session cookie.
const response = await fetch("/account", {
  credentials: "same-origin"
});
```

the matching cookie is still attached to the request by the browser. JavaScript **cannot read the cookie value**, yet it can still issue requests **with the browser's privileges**. That is why `HttpOnly` does not render XSS harmless: malicious code running on a valid origin can still read page/response data allowed by CORS and authorization, submit state changes, or fire requests carrying session credentials automatically.

| Scenario | How does `HttpOnly` help? | Additional defenses needed |
| --- | --- | --- |
| XSS script calls `document.cookie` to steal session ID | An `HttpOnly` cookie does not appear in that API. | XSS prevention: output encoding, CSP, template escaping, limiting third-party scripts. |
| XSS script calls `fetch("/transfer", ... )` | **Does not** block the browser from sending the cookie per policy. | Validation, authorization, CSRF tokens, CSP; reduce script-injection vectors. |
| User sends request over HTTPS | `HttpOnly` does not govern scheme. | `Secure` and HTTPS/HSTS. |
| User clicks a link to another website | `HttpOnly` does not govern cross-site cookies. | `SameSite`, CSRF protection, Origin/Referer checks where appropriate. |
| Another subdomain can set a parent-domain cookie | `HttpOnly` does not restrict Domain itself. | Host-only cookies, `__Host-`, reduce subdomain trust. |
| Server logs the `Cookie` header | `HttpOnly` does not hide cookies from backend/proxies/logs. | Log redaction, access controls, secret retention limits. |

### 3.2. Why should session cookies always be `HttpOnly`?

The frontend does not need to read the session ID; the browser sends it automatically on requests. Letting JavaScript read the session ID **does not make authentication work any better** — it only opens an extra theft vector when XSS or a malicious third-party script occurs.

For both Servlet `JSESSIONID` and WebFlux `SESSION`, configure **`Secure; HttpOnly`** on the cookie carrying the session ID. If an SPA needs a CSRF token to send in a header, the frontend can obtain it via a JSON endpoint/meta tag or a **separate CSRF cookie**, without disabling `HttpOnly` on the session cookie.

### 3.3. Inspecting in DevTools

An `HttpOnly` cookie still appears in the browser's **Application/Storage → Cookies** or Network DevTools for anyone with browser access. That does not mean ordinary JavaScript can read it. `document.cookie` omits `HttpOnly` cookies, while Developer Tools still offer diagnostic visibility.

Furthermore, `Set-Cookie` is a **forbidden response header** for normal frontend APIs; `fetch(...).headers.get("Set-Cookie")` will not let an SPA read the session ID. Use browser DevTools or server-side HTTP integration tests to verify attributes; **never echo the session ID in JSON just for debugging**.

## 4. `Secure` and `HttpOnly` solve two different problems

| Cookie has | HTTPS request | Plain HTTP request | JavaScript `document.cookie` |
| --- | --- | --- | --- |
| Neither `Secure` nor `HttpOnly` | Sent when scope matches | Sent when scope matches | Readable if scope matches |
| `Secure` only | Sent | **Not sent** | **Readable** on matching origin/scope |
| `HttpOnly` only | Sent | **Still sent** | **Not readable** |
| **`Secure; HttpOnly`** | Sent | **Not sent** | **Not readable** |

Other conditions such as `SameSite`, `Domain`, `Path`, expiry, and browser privacy settings still apply. The table isolates the roles of these two flags to prevent overgeneralization.

**A bad example:** A developer notices the frontend cannot read `SESSION` and sets `HttpOnly=false` to "fix login." In reality the browser **never needs JavaScript to read the cookie** to maintain a session; the real cause may be `Secure` over HTTP, `SameSite`, CORS credentials, `Path`/`Domain`, an expired cookie, or the backend/session store failing to persist state.

## 5. `SameSite`: when does the browser send cookies in site context?

`SameSite` helps restrict certain **cross-site** requests from carrying cookies. It does not control whether JavaScript can read the cookie, nor does it replace `Secure`. Modern browsers evaluate **site** using scheme and registrable domain (*schemeful same-site*); **same-site differs from same-origin**.

Examples:

- `https://app.example.test` → `https://api.example.test`: different **origin** due to different hostname, yet normally **same-site**.
- `https://app.example.test` → `http://app.example.test`: different scheme, likely treated as **cross-site** under schemeful policy.
- `https://shop.example.test` → `https://payments.other.test`: **cross-site**.

| Value | When does the browser send the cookie? | Trade-offs |
| --- | --- | --- |
| `Strict` | Only when the request is considered **same-site**. | Strict; users clicking links from external sites may have to log in again or lose session context on initial navigation. |
| `Lax` | Same-site, plus certain **cross-site top-level navigations using safe methods** like GET. | Balances UX and CSRF reduction; suitable for many applications. |
| `None` | Allows cookies in **cross-site** contexts if other conditions hold; **must include `Secure`**. | Needed for certain embedded/SSO/cross-site cases, but subject to third-party cookie policies and widens CSRF surface. |
| `SameSite` omitted | Browser-dependent; many browsers default near `Lax`. | **Do not rely on defaults** because browsers and versions vary. |

```http
# Samples (do not put all three on the same cookie):
Set-Cookie: SESSION=a; Path=/; Secure; HttpOnly; SameSite=Strict
Set-Cookie: SESSION=b; Path=/; Secure; HttpOnly; SameSite=Lax
Set-Cookie: SESSION=c; Path=/; Secure; HttpOnly; SameSite=None
```

**Note on `Lax`:** `Lax` normally **does not** send cookies on cross-site POSTs. However, when a cookie omits `SameSite` and the browser applies **Lax-by-default**, some browsers grant a temporary grace period for POSTs right after a new cookie is set (for instance, roughly two minutes). Never rely on that as a security contract or assume all browsers behave alike. **Declare `SameSite` explicitly**, while keeping CSRF tokens on unsafe requests backed by session cookies.

### 5.1. Why doesn't SameSite replace CSRF?

SameSite is a **browser** policy with limitations:

- **Same-site but cross-origin** requests can still carry cookies (e.g., an untrusted subdomain).
- Some cross-site **top-level GETs** still send cookies with `Lax`, making **side-effecting GET endpoints** a design flaw.
- Different browsers, embedded webviews, SSO flows, and cookie inheritance edge cases can behave differently.
- If an app needs `SameSite=None`, cookies are still sent in many cross-site situations.
- XSS running on a valid origin is not blocked by SameSite as a cross-site request.

For Spring Security applications using cookie authentication, **keep CSRF protection on POST/PUT/PATCH/DELETE** unless there is a concrete architectural basis, and ensure the frontend sends valid tokens via headers/forms. Never disable CSRF just because `SameSite=Lax` is enabled.

### 5.2. Cross-origin SPAs and CORS

An SPA at `https://app.example.test` calling `https://api.example.test` is **cross-origin** yet normally **same-site**. CORS governs whether JavaScript is allowed to read responses; `SameSite` and cookie scope decide whether the browser sends cookies. The two mechanisms answer different questions.

```javascript
// Fetch to another origin; the browser also checks CORS, cookie scope,
// SameSite, Secure, and active third-party cookie policies.
const response = await fetch("https://api.example.test/account", {
  credentials: "include"
});
```

If an API returns cookies and permits cross-origin credentials, CORS typically requires `Access-Control-Allow-Credentials: true` and an explicit allowed origin for `Access-Control-Allow-Origin` rather than `*`; preflight/headers must also be handled properly. **CORS does not automatically set `SameSite=None`**, and `SameSite=None` does not make CORS pass on its own. Even with valid CORS, browser privacy settings can block third-party cookies.

## 6. `Domain`: which hosts receive the cookie?

When **`Domain` is omitted**, the cookie is a **host-only cookie**: the browser sends it only to the exact hostname that set it (not automatically to subdomains). If `Domain=example.test` is specified, the cookie can be sent to `example.test` **and its subdomains** such as `app.example.test` and `api.example.test`, depending on browser policy.

```http
# Host-only: only the host that set the cookie, e.g., app.example.test.
Set-Cookie: SESSION=a; Path=/; Secure; HttpOnly; SameSite=Lax

# Shared across the parent domain and subdomains:
Set-Cookie: SESSION=b; Domain=example.test; Path=/; Secure; HttpOnly; SameSite=Lax
```

**Do not arbitrarily set a broad Domain "for convenient SSO."** If a weak/compromised subdomain can set cookies for the parent domain, risks of **cookie tossing/shadowing/session fixation** increase. Shared login across multiple apps should use proper SSO/OIDC rather than widening session cookie scope across an entire organization.

Browser rules:

- Servers may set `Domain` only to the host itself or an allowed parent domain, not an unrelated domain.
- `Domain` cannot be set on a **public suffix** such as `com` or `co.uk`.
- A leading dot like `.example.test` from older syntax is no longer a special scoping mechanism; do not rely on it.
- `Domain=example.test` **does not** mean send only to `example.test`: subdomains are also in scope.
- `Secure` and `HttpOnly` **do not narrow `Domain`**. Host-only cookies or the `__Host-` prefix are tighter choices when session sharing is unnecessary.

## 7. `Path`: which URL paths receive the cookie?

`Path=/` lets the browser send the cookie to paths on the matching host. `Path=/admin` normally sends only to `/admin` and subpaths like `/admin/users`, not `/profile`.

```http
Set-Cookie: SESSION=opaque-demo-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

**`Path` is not an authorization or security boundary between apps sharing an origin.** An app at another path can use scripts/endpoints under the same-origin policy to interact with other resources; the server must still enforce authentication and authorization. Never set a session cookie to `Path=/admin` and assume `/admin` is therefore more secure.

Common mistakes:

1. Cookie has `Path=/app` while the API lives at `/api` → browser omits the cookie and the request becomes anonymous.
2. Logout expires the cookie with `Path=/`, whereas the original cookie had `Path=/app` → the old cookie **is not deleted**.
3. Multiple cookies **with the same name** but different `Path`/`Domain` coexist → requests carry multiple name/value pairs and the server/proxy may pick the wrong one.
4. Using a broad Path in a multi-app single-host setup → widens credential transmission scope.

**Rule:** pick `Path` to fit the architecture, keep it consistent across login/API/logout, and avoid identically named cookies with differing scopes. For `__Host-`, `Path=/` is mandatory per prefix rules.

## 8. `Max-Age` and `Expires`: how long does the cookie live?

`Max-Age` (seconds) and `Expires` (absolute timestamp) control cookie lifetime in the browser. This is **not** the sole configuration deciding whether the server-side session remains valid.

```http
# Cookie persists for one hour in the browser:
Set-Cookie: REMEMBER_CHOICE=vi; Max-Age=3600; Path=/; Secure; SameSite=Lax

# Cookie expires immediately for the exact matching name + Domain/Path:
Set-Cookie: SESSION=; Max-Age=0; Path=/; Secure; HttpOnly; SameSite=Lax

# Session cookie (neither Max-Age nor Expires set):
Set-Cookie: SESSION=opaque-demo-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

| Attribute/scenario | What does the browser do? | Limitations to understand |
| --- | --- | --- |
| `Max-Age=3600` | Expects expiry 3,600 seconds after storage. | Does not guarantee the server session remains alive that long. |
| `Expires=<HTTP-date>` | Expects expiry at the given timestamp. | Clock skew can affect it; `Max-Age` is usually easier to control. |
| Both `Max-Age` and `Expires` present | **`Max-Age` takes precedence**. | Do not set conflicting values. |
| Neither present | Typically a **session cookie**. | Browsers with session-restore features may keep session cookies across restarts in some cases. |
| Raw header `Max-Age=0` or negative | Browser treats the cookie as expired. | To delete an old cookie, emit an expiry cookie with **matching name and scope**; does not destroy the server session store. |
| Session expires in Redis/Servlet container | Server no longer recognizes old session state. | Browser might still send an unexpired cookie, yet the server must treat that ID as invalid. |

**Distinguish Spring APIs from raw headers:** Spring Framework's `ResponseCookie.ResponseCookieBuilder.maxAge(Duration)` interprets a **negative value** as **omitting the `Max-Age` attribute**, whereas `Max-Age=-1` written *directly in a raw `Set-Cookie` header* is typically treated by browsers as already expired. Thus when deleting a cookie with Spring's builder, use `maxAge(Duration.ZERO)` instead of assuming any negative value creates a deletion cookie.

### 8.1. Two different clocks

```mermaid
flowchart LR
    A["Browser cookie lifetime: Max-Age / Expires"] --> C["Whether request sends Cookie"]
    B["Server session lifetime: idle timeout / TTL / invalidation"] --> D["Whether Session ID still maps to state"]
    C --> E["Authentication succeeds only when both cookie and state are valid"]
    D --> E
```

For example: a cookie has `Max-Age=7d`, while `HttpSession` on the server times out after 30 minutes of inactivity. After 30 minutes, the browser can still send the old ID, yet the server **must not restore authentication**. Conversely, the browser deleting a cookie **does not automatically destroy the server-side session record**; logout handlers/session invalidation are required per policy.

Never give session cookies huge lifetimes simply to avoid asking users to log in again. If the system offers a "remember me" feature, implement a dedicated mechanism with token rotation/revocation, expiry, and abuse detection; do not extend `JSESSIONID` indefinitely.

### 8.2. Logout must clear both cookies and state properly

When logging out with cookies/sessions:

1. Security layer **clears/revokes `SecurityContext`**, invalidates the session, or runs the architecture's logout handler.
2. Response instructs the browser to expire the cookie matching the **original name, Path, and Domain**.
3. Another client replaying the old cookie **must not access** authenticated resources.
4. If multiple same-named cookies with different scopes or multiple app cookies exist, verify you neither delete unrelated cookies nor leave stale cookies behind.

`Clear-Site-Data: "cookies"` can help clear cookies site-wide in supporting browsers, yet it has a **broad blast radius** across related apps. Do not blindly add it to every logout if the domain is shared with other services.

## 9. Cookie name prefixes: `__Secure-`, `__Host-`, and `Http` variants

Some browsers enforce **cookie name prefixes** as a contract on flags and scope. The prefix is **part of the actual cookie name** and is not stripped by the browser before sending `Cookie` to the server.

| Name starts with | Required attributes in supporting browsers | When to use? |
| --- | --- | --- |
| `__Secure-` | Cookie set from HTTPS with `Secure`. | Cookie needs transport restriction, may still use `Domain`. |
| **`__Host-`** | HTTPS + `Secure` + **`Path=/`** + **no `Domain`**. | Session cookie for a **specific host**; preferred when no subdomain sharing is needed. |
| `__Http-` | HTTPS + `Secure` + **`HttpOnly`**. | When requiring the cookie be set only via `Set-Cookie` rather than JavaScript in supporting browsers. |
| `__Host-Http-` | Combines **`__Host-`** and **`__Http-`**. | Enforces host scope and HTTP-response-only cookie creation in supporting browsers. |

Examples:

```http
# VALID in browsers supporting __Host-:
Set-Cookie: __Host-SESSION=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax

# REJECTED: __Host- with Domain present.
Set-Cookie: __Host-SESSION=opaque-id; Domain=example.test; Path=/; Secure; HttpOnly

# REJECTED: __Host- with Path other than /.
Set-Cookie: __Host-SESSION=opaque-id; Path=/app; Secure; HttpOnly

# VALID when browser supports __Host-Http-:
Set-Cookie: __Host-Http-SESSION=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

**Prefixes alone do not protect the server:** applications must still configure standard flags/scope and **verify target browser support**; browsers unaware of a prefix may store the cookie without enforcing special rules. The `__Host-` prefix does not replace session fixation protection, does not block JavaScript from sending requests, and does not eliminate CSRF.

### 9.1. Should you rename the session cookie to `__Host-SESSION`?

When an application only needs a session cookie on **a single host** and runs over HTTPS, `__Host-SESSION` is often a strong choice to reduce the risk of weaker subdomains setting cookies. Ensure:

- `Secure=true` and real HTTPS in the browser.
- `Path=/`, **no `Domain` added**.
- Backend/session resolver **reads the exact full name** `__Host-SESSION`.
- Old `SESSION`/`JSESSIONID` cookies under older scopes are cleaned up during migration; avoid competing session cookies.
- Test target browser support along with logout/session fixation, proxies, and SPA/API paths.

If you must share cookies across subdomains, `__Host-` **does not fit** due to its host-only requirement. Consider adjusting SSO architecture rather than weakening cookie scope protection just for shared login.

## 10. `Partitioned` (CHIPS): partitioning cookies by top-level site

A `Partitioned` cookie is stored using **partitioned storage**, keyed to the top-level site context. It primarily serves certain **embedded/third-party scenarios** (widgets, apps in iframes) needing per-embedding-site session isolation. The `Partitioned` attribute **requires `Secure`**.

```http
# Example widget embedded across multiple websites; not the recommended
# default session cookie for a typical first-party web app.
Set-Cookie: __Host-widget=opaque-demo; Path=/; Secure; HttpOnly; SameSite=None; Partitioned
```

| Question | How to understand it |
| --- | --- |
| Does `Partitioned` automatically enable HTTPS? | No; **the cookie must have `Secure`** and be set in a browser-accepted context. |
| Does `Partitioned` replace CSRF? | No. Requests still require authentication, authorization, and proper CSRF protection. |
| Does the same widget embedded on two top-level sites share the cookie? | In browsers supporting partitioning, **not shared like traditional third-party cookies**. |
| Should it be enabled for default first-party sessions? | Usually **unnecessary**; misusing it can complicate login/cookie flows. |
| Can it be combined with `__Host-`? | Usually recommended to keep host scoping explicit. |

Per Spring Framework, `ResponseCookie.ResponseCookieBuilder.partitioned(boolean)` was introduced in **Spring Framework 6.2**; in older projects, do not copy code calling this method without checking API availability. Support and third-party cookie policies still depend on browser/deployment, so test end-to-end if your app actually uses iframe/cross-site embedding.

## 11. Choosing flags by cookie type, not applying one template blindly

| Cookie type | `Secure` | `HttpOnly` | `SameSite` / scope | Notes |
| --- | --- | --- | --- | --- |
| **Session cookie** `JSESSIONID`/`SESSION` | **On in production HTTPS** | **On** | `Lax` or `Strict` per flow; host-only/`__Host-` if appropriate | ID is a credential; requires rotation on login, timeout, and invalidation on logout. |
| **Remember-me cookie** | **On** | **On** | Usually `Lax`/`Strict`; deliberate lifetime | Long-lived token needs server-side rotation/revocation, not an immortal session ID. |
| **JS-readable CSRF cookie** `XSRF-TOKEN` | **On** | **May be off for this cookie only** | Narrow scope; choose SameSite per app | JS reads token to place in header; **never disable HttpOnly on the session cookie**. |
| CSRF token delivered via HTML/meta/JSON, no JS cookie read needed | **On** if cookie-backed | Can **keep on** | Per request handler/repository | Prefer minimizing cookie exposure; never leak tokens in logs or caches. |
| Non-sensitive UI preference cookie | Recommended on | Optional if JS must read | Restricted scope and `Max-Age` | Never use to store credentials or sensitive private data. |
| Cross-site widget cookie | **On** | Depends on whether JS reads it | `SameSite=None`; optionally `Partitioned` | Evaluate third-party cookie policy and CORS/CSRF. |

### 11.1. Why might a CSRF cookie need `HttpOnly=false`?

An SPA might use the **double-submit cookie** pattern or Spring Security's `CookieCsrfTokenRepository`: the backend issues an `XSRF-TOKEN` cookie, JavaScript reads it, and attaches it to the `X-XSRF-TOKEN` header on POST/PUT/PATCH/DELETE. In this setup, **only the cookie holding the CSRF token** needs to be readable by JavaScript.

```http
# Session credential NOT readable by JavaScript:
Set-Cookie: __Host-SESSION=opaque-session; Path=/; Secure; HttpOnly; SameSite=Lax

# CSRF token readable by JavaScript when required by SPA design:
Set-Cookie: XSRF-TOKEN=opaque-csrf; Path=/; Secure; SameSite=Lax
```

This **does not mean every CSRF cookie must lack `HttpOnly`**. If the client gets the token via a JSON response/meta tag rather than reading a cookie, the CSRF cookie can stay `HttpOnly` if supported by the repository/handler. Spring Security 6+ also features **deferred CSRF tokens** and **XOR masking/BREACH protection**; raw tokens read from cookies are not always directly compatible with the default request handler. Follow the SPA guide for your specific Spring Security version.

### 11.2. An HTTP-only session cookie does not block an SPA from working

```javascript
// The browser still attaches the HttpOnly session cookie to requests
// when HTTPS, Domain, Path, SameSite, CORS, and credentials permit.
await fetch("/api/profile", {
  method: "POST",
  credentials: "same-origin",
  headers: {
    "Content-Type": "application/json",
    "X-CSRF-TOKEN": csrfTokenFromSupportedEndpoint
  },
  body: JSON.stringify({ displayName: "An" })
});
```

`csrfTokenFromSupportedEndpoint` represents a token obtained from a backend-provided mechanism, **not the session ID**. If the frontend feels forced to set `HttpOnly=false` on `SESSION` just to make requests work, someone has usually confused automatic browser cookie attachment with JavaScript-managed tokens.

## 12. Spring Boot Servlet configuration: session cookies

For the Spring Boot **Servlet stack** (Spring MVC/Tomcat/Jetty with matching compatibility), example configuration in `application.yml`:

```yaml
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

Line-by-line explanation:

- `name: __Host-SESSION`: selects the host-only prefix; requires HTTPS deployment, `Path=/`, and **no `Domain`**. Ensure your container/version accepts this session cookie name and configuration.
- `secure: true`: browser will not send this cookie over plain HTTP.
- `http-only: true`: blocks JavaScript from reading the session cookie.
- `same-site: lax`: reduces many cross-site cookie-bearing requests, yet **does not replace CSRF**.
- `timeout: 30m`: server-side session policy, **does not mean `Max-Age=1800`** on the cookie; check `server.servlet.session.cookie.max-age` separately if persistent cookies are desired.

**Do not add `domain: example.test`** if you intend to keep the `__Host-` standard. If sharing cookies across multiple subdomains is required, pick a different name/scope and evaluate SSO plus cookie-shadowing risks rather than breaking the prefix rule.

`server.servlet.session.cookie.same-site` is supported by Spring Boot in matching configurations and can apply via Spring Session Servlet. **Do not treat a single YAML snippet as universal across all containers/versions**: check Spring Boot dependencies, how the container emits cookies, and whether any `CookieSerializer` bean overrides it.

### 12.1. Spring Security Servlet configuration does not replace cookie configuration

`HttpSecurity` manages authentication, CSRF, authorization, and session fixation; it **does not automatically mean** `Secure; HttpOnly` cookies are emitted. Example:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ServletSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login", "/assets/**").permitAll()
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .sessionManagement(session -> session
                .sessionFixation(fixation -> fixation.changeSessionId()))
            .csrf(Customizer.withDefaults())
            .build();
    }
}
```

With Servlet **3.1+**, `changeSessionId()` is Spring Security's default strategy when logging in via standard mechanisms with a valid pre-login session. It provides **session fixation** protection, independent of cookie flags. `csrf(Customizer.withDefaults())` makes explicit that CSRF is enabled (as by default), so `POST /login` needs a valid token.

**Choose the right configuration layer:** `server.servlet.session.cookie.*` belongs to Spring Boot/container; `HttpSecurity` is the security filter chain; Spring Session's `DefaultCookieSerializer` can take over session cookie emission if Spring Session replaces container session management. Never try to "fix" `HttpOnly` by tweaking `CsrfConfigurer`, or vice versa.

### 12.2. Logout and custom cookie names

If renaming `JSESSIONID` to `__Host-SESSION`, inspect all logout/cookie-deletion logic. Configuration calling `deleteCookies("JSESSIONID")` may **fail to delete the new cookie**. Still, deleting the browser cookie **does not replace server-side invalidation**; the old cookie remains a valid bearer credential if the session store does not revoke it.

Include a test: log in, receive cookie B → log out via a valid CSRF request → try old cookie B from an isolated client → no longer authorized. After logout, the browser has no session cookie per policy and no competing **old-named cookies** left over from migration.

## 13. Spring Session Servlet: when `DefaultCookieSerializer` controls cookies

If the application uses **Spring Session** (e.g., Redis/JDBC) instead of the Servlet container's session store, Spring Session provides `DefaultCookieSerializer` for session cookies. When explicit customization is needed, define the bean:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.web.http.CookieSerializer;
import org.springframework.session.web.http.DefaultCookieSerializer;

@Configuration
class SessionCookieSerializerConfig {

    @Bean
    CookieSerializer cookieSerializer() {
        var serializer = new DefaultCookieSerializer();
        serializer.setCookieName("__Host-SESSION");
        serializer.setCookiePath("/");
        serializer.setUseSecureCookie(true);
        serializer.setUseHttpOnlyCookie(true);
        serializer.setSameSite("Lax");

        // Do not call setDomainName(...): __Host- requires host-only.
        // Browser session cookies do not need a long-lived Max-Age by default.
        return serializer;
    }
}
```

When this bean exists, do not simultaneously use another custom/proxy layer trying to write a session cookie **with the same name but different flags**. Some Spring Boot auto-configurations also map `server.servlet.session.cookie.*` into Spring Session: check **which bean actually takes effect** rather than assuming all config sources merge in your expected order.

**Note:** `DefaultCookieSerializer` only controls **how cookies are written/read**, not session timeout, authorization, CSRF, or session fixation. Redis/JDBC/the session store must revoke sessions on logout/expiry; clients may hold cookies after server state expires and vice versa.

If an application uses `CookieSerializer.setDomainName(...)` or `setDomainNamePattern(...)` to share cookies across subdomains, **do not use the `__Host-` prefix** because it forbids `Domain`. Domain patterns must validate inputs and avoid reflecting anomalous hosts into headers (HTTP response splitting/cookie injection). Prefer host-only cookies and proper SSO.

## 14. Spring Boot Reactive: `WebSession` cookies

Spring WebFlux uses `WebSession` instead of `HttpSession`. Per Spring Framework, `CookieWebSessionIdResolver` defaults to the cookie name **`SESSION`**; to customize name/flags, define a `WebSessionIdResolver` bean.

### 14.1. Configuring via `application.yml` in Spring Boot versions supporting the properties

On Spring Boot lines supporting `server.reactive.session.cookie.*` (check property metadata for your version):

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

This is a production HTTPS configuration. Do not put `server.servlet.session.cookie.*` into an application using **only** WebFlux expecting Servlet session settings to apply automatically. If both WebFlux and MVC exist on the classpath, verify the **actual web application type** and which bean/resolver Spring Boot instantiates.

### 14.2. Configuring via `CookieWebSessionIdResolver`

When direct control is needed, especially with Spring Session WebFlux:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.server.session.CookieWebSessionIdResolver;
import org.springframework.web.server.session.WebSessionIdResolver;

@Configuration
class ReactiveSessionCookieConfig {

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

**Pick one primary configuration mechanism**: auto-configured properties or a custom resolver bean per framework/version. Ensure the emitted cookie name and flags stay consistent, especially when Spring Session replaces `WebSessionManager`. Never add `.domain("example.test")` inside the initializer when the name carries `__Host-`.

`ResponseCookie.ResponseCookieBuilder` also supports `maxAge(Duration)`, `domain(...)`, and in Spring Framework **6.2+** `partitioned(boolean)`. Enable `partitioned(true)` only when your design specifically needs partitioned cookies and browser policy has been tested; never enable it on default first-party sessions just because the API exists.

### 14.3. Reactive SecurityWebFilterChain still requires CSRF and session protection

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(ex -> ex
                .pathMatchers("/login", "/assets/**").permitAll()
                .anyExchange().authenticated())
            .formLogin(Customizer.withDefaults())
            .csrf(Customizer.withDefaults())
            .build();
    }
}
```

WebFlux does not use Servlet's `HttpSecurity.sessionManagement().sessionFixation()`. With default form login and `WebSessionServerSecurityContextRepository`, Spring Security protects against fixation by rotating the `WebSession` ID when saving `SecurityContext`. `Secure; HttpOnly` cookies protect how the ID is **sent/stored in the browser**, yet you must still ensure **the post-login old ID has none of the new session's privileges**.

If customizing `ServerSecurityContextRepository`, do not assume session fixation protection remains intact. Test real POST login, old/new cookies, and authenticated requests through the store.

## 15. CSRF cookies: drawing the right boundary with session cookies

A frequent cause of misconfiguration is teams applying the same attributes to all cookies and then dropping `HttpOnly` from the **session cookie** because an SPA needs to read the CSRF token.

### 15.1. Session cookies and CSRF cookies must separate roles

```mermaid
flowchart TD
    A["Browser stores cookies"] --> B["__Host-SESSION: Secure + HttpOnly"]
    A --> C["XSRF-TOKEN: Secure; JS-readable if design requires"]
    B --> D["Browser automatically sends session credential on matching requests"]
    C --> E["JavaScript reads CSRF token, places in X-XSRF-TOKEN"]
    D --> F["Spring Security authenticates session + validates CSRF"]
    E --> F
    F --> G["Only processes POST/PUT/PATCH/DELETE if valid"]
```

Spring Security **Servlet `CookieCsrfTokenRepository`** defaults to `XSRF-TOKEN` and reads the actual token from `X-XSRF-TOKEN` or `_csrf`. Calling `withHttpOnlyFalse()` supports SPAs needing JavaScript to read the token; that is a **decision solely for the CSRF cookie**, not a requirement to make the session cookie non-HttpOnly.

```java
import org.springframework.security.web.csrf.CookieCsrfTokenRepository;

// Snippet inside Servlet HttpSecurity:
.csrf(csrf -> csrf
    .csrfTokenRepository(CookieCsrfTokenRepository.withHttpOnlyFalse()))
```

**Do not apply this snippet reflexively to every application.** If JavaScript does not need to read the cookie, keeping `HttpOnly` on the CSRF cookie shrinks the token-reading surface. Spring Security 6+ features deferred tokens/XOR protection; if an SPA reads raw cookies to send headers, use the version-appropriate request handler (such as `csrf.spa()` when supported, or equivalent config). Avoid disabling BREACH/CSRF protection without understanding trade-offs.

### 15.2. SPAs fetching tokens from an endpoint without reading session cookies

Another option is a server-exposed `GET /csrf` returning token/`headerName` with `Cache-Control: no-store` bound to the active session. JavaScript sends the token via a header; **the session cookie stays `HttpOnly`**. When login/logout revokes the token or changes the session, the frontend fetches a fresh token before the next unsafe request.

```javascript
async function updateProfile(data) {
  const r = await fetch("/csrf", {
    credentials: "same-origin",
    cache: "no-store"
  });
  if (!r.ok) throw new Error("Failed to fetch CSRF token");

  const csrf = await r.json(); // { headerName, token }
  const response = await fetch("/profile", {
    method: "POST",
    credentials: "same-origin",
    headers: {
      "Content-Type": "application/json",
      [csrf.headerName]: csrf.token
    },
    body: JSON.stringify(data)
  });
  if (!response.ok) throw new Error("Request failed");
}
```

The `/csrf` endpoint is an **application contract you implement**; it does not appear automatically just by having Spring Security. Permit GET access per policy, consume the publisher in WebFlux, prevent caching, and never expose the session ID in JSON.

### 15.3. When `SameSite=None` is genuinely needed

Suppose an SPA and backend live on two **different sites**, use cookie authentication, and the frontend sends `fetch(..., { credentials: "include" })`. Then `SameSite=Lax` can block the session cookie on cross-site XHR; you must evaluate `SameSite=None; Secure`, CORS credentials with a strict origin allowlist, CSRF tokens/Origin checks, third-party cookie restrictions, and architectural alternatives if browsers block cookies.

**Never flip all session cookies to `SameSite=None`** just to "fix CORS." CORS and SameSite are independent mechanisms; changing SameSite causes cross-site requests to attach sessions more broadly and increases the importance of CSRF defenses.

## 16. Unit-testing flags: `ResponseCookie`

Spring Framework provides `ResponseCookie` and builders for `Secure`, `HttpOnly`, `SameSite`, `Domain`, `Path`, and `Max-Age`. Quickly test cookie configs built by application code:

```java
import org.junit.jupiter.api.Test;
import org.springframework.http.ResponseCookie;

import static org.junit.jupiter.api.Assertions.*;

class SessionCookiePolicyTest {

    @Test
    void hostSessionCookieHasSecureAndHttpOnly() {
        ResponseCookie cookie = ResponseCookie
            .from("__Host-SESSION", "opaque-test-value")
            .path("/")
            .secure(true)
            .httpOnly(true)
            .sameSite("Lax")
            .build();

        assertEquals("__Host-SESSION", cookie.getName());
        assertTrue(cookie.isSecure());
        assertTrue(cookie.isHttpOnly());
        assertEquals("/", cookie.getPath());
        assertNull(cookie.getDomain());
        assertEquals("Lax", cookie.getSameSite());

        String wire = cookie.toString();
        assertTrue(wire.contains("Secure"));
        assertTrue(wire.contains("HttpOnly"));
        assertTrue(wire.contains("SameSite=Lax"));
        assertFalse(wire.contains("Domain="));
    }
}
```

This test checks **the builder directly used by application code**. It **does not prove** that the Servlet container/Spring Session/WebSession resolver in your app emits that exact cookie. End-to-end verification requires inspecting `Set-Cookie` on responses that actually create or rotate sessions.

### 16.1. Direct unit testing of the WebFlux resolver

`CookieWebSessionIdResolver` can be tested with `MockServerWebExchange`:

```java
import org.junit.jupiter.api.Test;
import org.springframework.http.ResponseCookie;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.web.server.session.CookieWebSessionIdResolver;

import static org.junit.jupiter.api.Assertions.*;

class CookieWebSessionIdResolverTest {

    @Test
    void resolverWritesHostOnlySecureHttpOnlyCookie() {
        var resolver = new CookieWebSessionIdResolver();
        resolver.setCookieName("__Host-SESSION");
        resolver.addCookieInitializer(builder -> builder
            .secure(true)
            .httpOnly(true)
            .path("/")
            .sameSite("Lax"));

        var exchange = MockServerWebExchange.from(
            MockServerHttpRequest.get("https://app.example.test/account"));

        resolver.setSessionId(exchange, "opaque-test-id");

        ResponseCookie cookie = exchange.getResponse()
            .getCookies().getFirst("__Host-SESSION");

        assertNotNull(cookie);
        assertTrue(cookie.isSecure());
        assertTrue(cookie.isHttpOnly());
        assertEquals("/", cookie.getPath());
        assertNull(cookie.getDomain());
        assertEquals("Lax", cookie.getSameSite());
    }
}
```

This test confirms the resolver **sets the intended attributes**, yet still does not prove browsers accept the cookie or that a real Redis session remains valid. Real testing must run over HTTPS and verify cookies in a browser/HTTP client.

### 16.2. Testing `Partitioned` only when supported by the version

If using Spring Framework **6.2+**, you can verify with:

```java
ResponseCookie widgetCookie = ResponseCookie
    .from("__Host-widget", "opaque-test-id")
    .path("/")
    .secure(true)
    .httpOnly(true)
    .sameSite("None")
    .partitioned(true)
    .build();

assertTrue(widgetCookie.toString().contains("Partitioned"));
```

This is a **snippet added inside a test method** with matching imports/assertions, not a standalone class. Do not call `partitioned(true)` on projects using Spring Framework prior to 6.2. Verify partitioning behavior in real browsers; having `Partitioned` in the header does not guarantee clients behave according to desired UX.

## 17. Real HTTP testing: `Set-Cookie` is the final truth

Passing unit/config tests does not guarantee the browser receives the right cookie. Multiple layers can write or rewrite cookies: Spring Boot, Servlet container, Spring Session, WebFlux resolver, gateway, CDN, and reverse proxy. **Every cookie policy change should have HTTP integration tests on the exact deployment topology.**

### 17.1. Endpoint triggering a session in WebFlux tests

A stateless `GET` may **not emit a session cookie**, because `WebSession` has not started. To create a test response that explicitly emits a session cookie, add an endpoint used **strictly in test environments**:

```java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;
import org.springframework.web.server.WebSession;
import reactor.core.publisher.Mono;

@RestController
class SessionCookieProbeController {

    @GetMapping("/session/bootstrap")
    Mono<ResponseEntity<Void>> bootstrap(ServerWebExchange exchange) {
        return exchange.getSession()
            .doOnNext(WebSession::start)
            .thenReturn(ResponseEntity.noContent().build());
    }
}
```

In a security chain **only for integration tests**, permit anonymous access to `GET /session/bootstrap`. **Never deploy an endpoint that unconditionally creates sessions to production** without a genuine need and rate limiting; such endpoints can induce unnecessary session/store load.

### 17.2. Using `WebTestClient` to inspect response cookies

With `WebTestClient client` configured **over real HTTP** to the app carrying the resolver bean from section 14, or bound to the application context when testing only the security chain:

```java
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.junit.jupiter.api.Assertions.*;

// Excerpt inside a test class that has WebTestClient client.
@Test
void bootstrapEmitsSecureHttpOnlyHostCookie() {
    var result = client.get().uri("/session/bootstrap")
        .exchange()
        .expectStatus().isNoContent()
        .expectBody()
        .returnResult();

    List<String> headers =
        result.getResponseHeaders().getOrEmpty(HttpHeaders.SET_COOKIE);

    String sessionHeader = headers.stream()
        .filter(v -> v.startsWith("__Host-SESSION="))
        .findFirst()
        .orElseThrow();

    assertTrue(sessionHeader.contains("Secure"));
    assertTrue(sessionHeader.contains("HttpOnly"));
    assertTrue(sessionHeader.contains("SameSite=Lax"));
    assertTrue(sessionHeader.contains("Path=/"));
    assertFalse(sessionHeader.contains("Domain="));
}
```

This snippet imports `WebTestClient` to clarify the client type; it cannot run standalone without a configured test context, endpoint, and HTTPS. For real network/session tests, use **`@SpringBootTest(webEnvironment = RANDOM_PORT)`** or an equivalent live test server with appropriate URI/SSL setup. Binding only to the application context **does not prove browsers accept the cookie** or that a proxy handles it properly.

**Never log `sessionHeader` or print the entire header on assertion failure**: the `Set-Cookie` string contains the session ID. The test uses boolean checks; in real CI environments, supply static failure messages to prevent assertion libraries from echoing sensitive strings.

### 17.3. Servlet: testing on a real embedded container

On Servlet, `MockMvc` is very useful for testing authentication and session fixation, yet it **does not fully replace a real container emitting `JSESSIONID`/`SESSION` with cookie flags**. An HTTP test can:

1. Call `GET /login` or a session-creating endpoint to receive `Set-Cookie`.
2. Parse the cookie by **name** and check `Secure`, `HttpOnly`, `SameSite`, `Path`, and absence of `Domain` when using `__Host-`.
3. POST login with anonymous cookie A, test credentials, and a valid CSRF token.
4. Check that the post-login cookie has new ID B if valid session A existed beforehand.
5. Hit a protected endpoint with **B** (succeeds) and with **old A** (unauthorized).
6. Log out with B, verify cookie expiry matches the right scope, and confirm old B has no privileges left in the server store.

This verifies both **cookie transport policy and session fixation protection**. A new session ID without `Secure/HttpOnly` is still a flaw; valid cookie flags where the server still lets old ID A inherit B's privileges is a separate flaw.

### 17.4. DevTools and browser E2E

Inspect in a real browser:

- Network tab: login response carries the expected `Set-Cookie` and is not flagged blocked/rejected by the browser.
- Storage/Application: session cookie shows correct `Secure`, `HttpOnly`, `SameSite`, host/path, and expiry.
- JavaScript console: `document.cookie` **does not expose** the `HttpOnly` session cookie.
- Network requests: `GET /account` over HTTPS carries the cookie when scope matches; same-origin `fetch` still works despite `HttpOnly`.
- Plain HTTP: browser withholds `Secure` cookies (never extrapolate from `localhost` exceptions to production).
- Cross-site/same-site scenarios: verify which requests carry or omit cookies under `SameSite`/CORS/third-party-cookie policies.
- Logout/session timeout: client loses authenticated state even if the browser still holds an old cookie due to async cache/expiry.

With Playwright/Selenium or other E2E tools, **never capture screenshots exposing real cookie values** or save raw `Set-Cookie` headers into CI artifacts. Assert flags/scope/status without keeping secrets in logs.

## 18. Scenario matrix: "which flag stops which problem?"

| ID | Scenario | Cookie policy / defense layer needed | Expected test result |
| --- | --- | --- | --- |
| K01 | Browser visits plain HTTP | `Secure` + HTTPS/HSTS | Session cookie is not sent over HTTP. |
| K02 | XSS script probes `document.cookie` | `HttpOnly` | Cannot read session ID via that API. |
| K03 | XSS script fires same-origin `fetch` | XSS defense + CSRF + authorization | `HttpOnly` **does not** stop the browser from attaching the cookie. |
| K04 | Link from external site opens page via GET | `SameSite=Lax`/`Strict` | Lax may send on top-level GET; Strict usually does not. |
| K05 | Cross-site form POST | `SameSite` + CSRF token | Rejected if CSRF token is invalid; never rely solely on SameSite. |
| K06 | Cross-origin same-site SPA calls API | CORS + credentials + cookie Path/Domain/SameSite | Browser sends cookie when policy matches; response must pass CORS. |
| K07 | Cross-site SPA calls API with cookie | `SameSite=None; Secure` if truly needed, CORS/CSRF | Works in supporting browsers; may be blocked by third-party policies. |
| K08 | App runs local HTTP with `Secure` cookie | Test HTTPS or explicit dev profile | Never infer production behavior from localhost exceptions. |
| K09 | Weak subdomain attempts to set parent-domain cookie | Host-only, `__Host-`, DNS/subdomain controls | Host-only cookie is not shared via broad `Domain`. |
| K10 | `__Host-` cookie includes `Domain` | Prefix rules | Supporting browsers must **reject the cookie**. |
| K11 | `__Host-` cookie has `Path=/api` | Prefix rules | Supporting browsers must reject the cookie. |
| K12 | Session cookie has `Path=/app` while API is `/api` | Consistent Path design | Cookie is not sent outside scope; fix scope/architecture. |
| K13 | Two `SESSION` cookies with different Domain/Path | Avoid duplicate names; clean up on migration | Server never picks the wrong session ID. |
| K14 | Cookie `Max-Age` outlives Redis TTL | Independent server + browser expiry | Cookie remains, yet old session is unauthenticated. |
| K15 | Browser closed/reopened with session cookie | Browser/session-restore policies | Never rely solely on "closing the browser" to revoke privileges. |
| K16 | Logout only deletes browser cookie | Invalidate server session/tokens | Old ID loses privileges even if replayed. |
| K17 | Successful login with prior session ID A | Session fixation protection | ID B differs from A, and A no longer holds B's privileges. |
| K18 | CSRF cookie needs JS reading | Non-HttpOnly **strictly for CSRF cookie** when required | Session cookie stays `HttpOnly`. |
| K19 | Raw token from cookie mismatches XOR handler | Compatible CSRF request handler/version | Client sends token in the right format; never disable CSRF. |
| K20 | Cross-site embedded widget | `Partitioned; Secure` if supported and truly needed | Partitions cookies per top-level site without unintended sharing. |
| K21 | Proxy modifies `Set-Cookie` | Trusted forwarded headers + edge verification | Final cookie reaching browser retains proper flags. |
| K22 | Spring Session replaces container serializer | Active `DefaultCookieSerializer`/Boot config | Only one consistent cookie name/scope is emitted. |
| K23 | WebFlux GET emits no cookie despite calling `getSession()` | `WebSession.start()` or add valid state | Create sessions only when warranted; do not expect cookies on every GET. |
| K24 | CORS preflight fails despite proper SameSite | CORS before authentication and header allowlists | Fix CORS; never use `SameSite=None` as a bogus workaround. |

## 19. Diagnosing cookie errors in Spring Security

| Symptom | Likely cause | Resolution |
| --- | --- | --- |
| Login succeeds, then every request is anonymous | `Secure` cookie withheld over HTTP; wrong Path/Domain; browser blocked cookie; session store failed to save | Inspect actual `Set-Cookie` and request `Cookie`; verify HTTPS and session state. |
| `SESSION` missing from `document.cookie` | `HttpOnly` is working as intended | Do not drop `HttpOnly`; debug via DevTools or authorized response tests. |
| SPA gets `401` even though CORS headers look fine | `credentials`, cookie SameSite/scope, third-party policy, or `Authentication` not saved | Check whether the request carried the cookie and whether the security context was restored. |
| SPA gets `403` only on POST | Missing/invalid CSRF token or insufficient authority | Identify CSRF denied handler, token repository, session/cookie, and authorization. |
| Added `SameSite=None` yet browser rejects cookie | Missing `Secure`, non-HTTPS origin, or browser blocks third-party cookies | Use HTTPS/`Secure` and check browser privacy restrictions. |
| `__Host-SESSION` does not appear | `Domain` present, wrong `Path`, missing `Secure`, or HTTP | Obey prefix rules: Secure + Path=/ + no Domain + HTTPS. |
| Cookie persists after logout | Deleted with wrong Path/Domain, or duplicate same-named cookies exist | Expire matching the exact scope, watch for multiple `Set-Cookie`s, verify server invalidation. |
| Cookie vanishes moving from `/app` to `/api` | `Path` restricts the request | Align Path with architecture or separate auth/cookies cleanly. |
| Same-origin fetch still sends cookie despite `HttpOnly` | This is **correct** browser behavior | Remember `HttpOnly` blocks JS reading, not browser credential transmission. |
| Session cookie persists after session expiration | Browser Max-Age differs from server idle timeout | Sending the old cookie must be treated as unauthenticated without restoring the session. |
| Session cookie sent to unintended subdomains | `Domain=example.test` is set | Use host-only cookies, and `__Host-` when suitable. |
| Spring Boot YAML is right, yet response flags are wrong | Custom `CookieSerializer`/`WebSessionIdResolver` bean or proxy override | Locate the actual writer of `Set-Cookie`; remove overlapping configs. |
| Localhost test passes, production HTTPS fails | Localhost exception, TLS termination, cookie domain/prefix | Test on a production-like HTTPS domain and inspect the edge. |
| `fetch.headers.get("Set-Cookie")` returns null | Browsers block frontend JS from reading forbidden response headers | Use DevTools/server-side tests; never return the ID in JSON. |
| Cookie rotates on every Reactive request | Custom code repeatedly calls `SecurityContextRepository.save`/`changeSessionId`, or CSRF repo saves fresh tokens | Trace save/rotation sites; never keep old ID aliases as a "fix." |
| Old session ID still works after login | Session fixation protection disabled or store retained old mapping | Check strategy/repository and replay ID A from an independent client. |

**Systematic investigation workflow:** HTTP/HTTPS outside the browser → `Set-Cookie` response → did the browser accept the cookie → Domain/Path/SameSite/Max-Age → request `Cookie` → did the backend find the session → SecurityContext/authentication → CSRF/authorization → session rotation/logout/TTL → proxy/Spring Session. Never just read YAML and guess.

### Logging, tracing, and secrets

Session cookies are credentials. Never log `Cookie`, `Set-Cookie`, session IDs, raw CSRF tokens, access tokens, or OTPs into default logs/traces/APM; **`HttpOnly` does not hide cookies from server logs or reverse proxies**. Use an independent request ID, error category, route template, HTTP method, and security status for diagnostics.

If test assertions or HTTP clients dump headers on failure, apply redaction. A test failure stating "cookie missing Secure" **never needs** to print the cookie value: report only the cookie name, missing attribute, and route.

## 20. Hands-on exercises

Design two learning apps: one Spring MVC/Servlet and one Spring WebFlux/Reactive, both with form login and default CSRF enabled. Apply the session cookie policy **`Secure; HttpOnly; SameSite=Lax`**, host-only with `Path=/` if architecture permits.

1. **Observe the protocol:** Call a session-creating endpoint and read `Set-Cookie`; verify subsequent `Cookie` request headers carry only name/value without flags.
2. **Toggle `Secure`:** Test on an HTTPS test domain and an HTTP dev domain. Explain why the browser rejects or omits the cookie in each case; never use localhost's special behavior as the baseline.
3. **Toggle `HttpOnly`:** Check `document.cookie` before and after enabling. Verify `fetch("/account")` still attaches the session cookie on valid requests.
4. **Vary `SameSite`:** Compare `Strict`, `Lax`, and `None` across top-level navigation, cross-site form POST, and cross-origin fetch; check third-party cookie policies.
5. **Vary `Domain`/`Path`:** Use two different subdomains/paths to observe cookie scope; try `__Host-SESSION` with and without `Domain` to watch browsers reject invalid prefixes.
6. **CSRF with SPA:** Keep the session cookie `HttpOnly`; issue the CSRF token via an endpoint or a separate `XSRF-TOKEN` cookie when the framework needs JS access, sending the token in a header. Test POST with missing/invalid token and verify `403`.
7. **Time-to-live:** Set cookie `Max-Age` differently from server idle timeout; confirm that once the server expires the session, holding the cookie still leaves the client unauthenticated.
8. **Login/logout:** Use cookie A before login and B after login; verify old A has no B privileges, and logout revokes server state while expiring the cookie with matching scope.
9. **WebFlux:** Write a `CookieWebSessionIdResolver` unit test with `MockServerWebExchange`; inspect the real resolver output in the response after `WebSession.start()`.
10. **Reverse proxy:** Terminate HTTPS at the edge, compare actual `Set-Cookie` headers and trusted forwarded headers without printing tokens/session IDs.

**Self-assessment questions:**

- Why is an `HttpOnly` cookie still sent on `fetch`?
- Why does a cookie with `HttpOnly` but without `Secure` still risk transmission over HTTP?
- How does SameSite differ from CORS? Why can a same-site yet cross-origin request still carry cookies?
- Why is `Path=/admin` not an authorization mechanism?
- When is `SameSite=None; Secure` needed? Does it guarantee browsers will accept third-party cookies?
- Why is `__Host-SESSION` forbidden from having `Domain`? If sharing cookies across subdomains is mandatory, how must the design change?
- Why doesn't deleting the browser cookie replace invalidating the server session?
- Why does an SPA needing to read `XSRF-TOKEN` not imply disabling `HttpOnly` on `SESSION`?

## 21. Summary: defense layers must cooperate

- **`Secure` protects cookie transport**: browsers withhold that cookie over plain HTTP; requires HTTPS/TLS and usually HSTS.
- **`HttpOnly` blocks JavaScript from reading/modifying cookies** via standard APIs; browsers still send cookies automatically on matching requests, so XSS remains dangerous.
- **`SameSite` constrains cross-site contexts**, yet differs from CORS and is not the sole CSRF control; `None` requires `Secure`.
- **`Domain` selects hosts/subdomains**; omit `Domain` for host-only cookies whenever possible. **`Path` selects request paths**, not an authorization boundary.
- **`Max-Age`/`Expires` govern browser cookie lifetime**, whereas session store timeout/invalidation is an independent concern.
- **`__Host-` and other prefixes** enforce flags/scope in supporting browsers; `Partitioned` serves specific embedded scenarios and is unnecessary for ordinary sessions.
- **Keep session cookies `Secure; HttpOnly`**. If an SPA must read a CSRF token, use a **separate CSRF token mechanism** rather than weakening session ID protection.
- **Spring Security protects authentication, CSRF, and session fixation; Spring Boot/container/Spring Session/WebFlux resolvers decide how cookies are written.** Testing must inspect the **actual `Set-Cookie`** through proxies/browsers and confirm the old ID holds no privileges.
- Cookie policy is only **one layer** of `SPRING_SECURITY_HTTP_PROTECTION`; CSP, XSS defense, HSTS, CORS, HTTP firewall, rate limiting, authorization, and session lifecycle must all operate properly.

## Official references

- [MDN — Set-Cookie header: Secure, HttpOnly, Domain, Path, SameSite, Partitioned and prefixes](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie)
- [MDN — Using HTTP cookies](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Cookies)
- [MDN — Secure cookie configuration](https://developer.mozilla.org/en-US/docs/Web/Security/Practical_implementation_guides/Cookies)
- [Spring Boot — Common Application Properties: Servlet/Reactive Session Cookies](https://docs.spring.io/spring-boot/appendix/application-properties/index.html)
- [Spring Boot — Servlet Web Applications, SameSite Cookies](https://docs.spring.io/spring-boot/reference/web/servlet.html)
- [Spring Framework — CookieWebSessionIdResolver API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/server/session/CookieWebSessionIdResolver.html)
- [Spring Framework — ResponseCookie.ResponseCookieBuilder API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/ResponseCookie.ResponseCookieBuilder.html)
- [Spring Framework — WebSession API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/server/WebSession.html)
- [Spring Session — Common Configurations / Servlet and WebFlux cookies](https://docs.spring.io/spring-session/reference/configuration/common.html)
- [Spring Session — DefaultCookieSerializer API](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/web/http/DefaultCookieSerializer.html)
- [Spring Security — Servlet CSRF Protection / SPA integration](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html)
- [Spring Security — Reactive CSRF Protection](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html)
- [Spring Security — Servlet Session Management and Session Fixation](https://docs.spring.io/spring-security/reference/servlet/authentication/session-management.html)
- [Spring Security — WebFlux Configuration](https://docs.spring.io/spring-security/reference/reactive/configuration/webflux.html)
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
- [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html)
