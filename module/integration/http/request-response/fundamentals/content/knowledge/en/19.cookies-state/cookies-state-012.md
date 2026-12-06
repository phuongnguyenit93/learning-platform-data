# Impact of Cookies on Privacy, Caching, and Cross-Origin Requests

In the HTTP request–response journey, cookies help the server recognize requests tied to the same login session or user preference. Yet every time a browser stores and sends a cookie, three new questions emerge:

1. **Privacy:** What identifier does the cookie hold, who receives it, and how far can it track the user?
2. **Caching:** Does the response depend on cookies, and is there a risk of serving user A's data to user B?
3. **Cross-origin requests:** When a web page calls an API on another origin, will the browser send cookies, accept `Set-Cookie`, and let JavaScript read the response?

These three questions are related, yet governed by distinct mechanisms: cookie attributes and browser policies; `Cache-Control`/`Vary` and cache configuration; and finally Fetch, CORS, and anti-CSRF rules.

## 1. Where do cookies fit in the request–response lifecycle?

HTTP itself does not require the server to remember earlier requests. Applications create session state by sending an identifying value in the `Set-Cookie` response header, then receiving that value back in the `Cookie` header of eligible requests.

For example, upon successful login:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Set-Cookie: __Host-session=s_7fK9opaque; Path=/; Secure; HttpOnly; SameSite=Lax

{"message":"Login successful"}
```

After storing the cookie, the browser can send:

```http
GET /account HTTP/1.1
Host: app.example.com
Cookie: __Host-session=s_7fK9opaque
Accept: application/json
```

The server looks up session code `s_7fK9opaque` in the session store to identify the user. The illustrative value here is an **unguessable session code**, not a plaintext password or personal information. A response can contain multiple separate `Set-Cookie` headers; requests typically group `name=value` pairs into a single `Cookie` header.

Browsers send cookies only when the request satisfies **host/domain scope, path, HTTPS when `Secure` is set, lifetime, `SameSite`, cookie policies, and (where applicable) cookie partitioning**. The server cannot assume every issued cookie will come back.

| Attribute | Effect on Cookie Handling | Key Reminder |
|---|---|---|
| No `Domain` | Cookie belongs only to issuing host (host-only). | Cookies from `api.example.com` do not automatically go to `app.example.com`. |
| `Domain=example.com` | Can be sent to `example.com` and matching subdomains. | Broadens scope; weigh carefully when subdomains have differing trust levels. |
| `Path=/account` | Restricts which URL paths receive the cookie. | `Path` is not a security boundary between apps on the same origin. |
| `Max-Age`, `Expires` | Sets lifetime; `Max-Age` takes precedence when both exist. | Session cookies without fixed expiry can be restored via browser session restore. |
| `Secure` | Sent only over eligible secure connections, normally HTTPS. | Does not replace serving the entire app over HTTPS. |
| `HttpOnly` | Stops JavaScript from reading the cookie via `document.cookie`. | Cookies can still accompany requests triggered by JavaScript. |
| `SameSite=Strict/Lax/None` | Controls when cookies are sent in cross-site contexts. | Differs from CORS: `SameSite` governs sending cookies, CORS governs JS reading responses. |
| `Partitioned` | Requests storing the cookie in a partition keyed by top-level site in supporting browsers. | Suits some cross-site embeds; still subject to browser privacy policies. |

**Note:** `HttpOnly`, `Secure`, `SameSite`, and `Partitioned` are declared in **response `Set-Cookie`**, not flags the client sends back in `Cookie`. The server must remember which attributes it set on its cookies.

## 2. Privacy: cookies can become tracking identifiers

Cookies can serve essential purposes like maintaining logins, saving language choices, or tracking shopping carts. However, a stable identifier sent across many requests also lets recipients link visits into a behavioral history. Risk rises when values live long, are shared across multiple services, or are combined with other datasets.

### First-party vs third-party depends on access context

Suppose a user is viewing `https://news.example.com`:

- Cookies used by `news.example.com` within this page's context are normally considered **first-party**.
- An iframe or resource from `https://metrics.other.test` on that page operates in a **third-party context**; whether its cookies are sent/stored depends on `SameSite` and the browser's cookie blocking/partitioning policies.
- If the user opens `https://metrics.other.test` directly in a main tab, that same host is in a first-party context.

Thus, "third-party cookie" describes **the relationship between the cookie issuer and the top-level site being viewed**, not a separate cookie syntax. Browser policies vary and evolve; never design critical features assuming third-party cookies always work.

### Minimizing data and limiting access

For authentication cookies, a sensible default configuration is:

```http
Set-Cookie: __Host-session=<opaque-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=1800
```

Here, the `__Host-` prefix requires `Secure`, `Path=/`, and **no `Domain`** in prefix-aware browsers. This avoids accidentally expanding session cookie scope to other subdomains.

A privacy-respecting design should:

- Store only genuinely necessary data; for login sessions, prefer a **random session ID** instead of stuffing emails, roles, addresses, or sensitive info into cookies.
- Use HTTPS and `Secure` to reduce wire exposure; add `HttpOnly` for cookies JavaScript does not need to read.
- Set lifetimes proportionate to purpose, rotate/revoke session IDs when needed (e.g., post-login or logout), and restrict log retention containing `Cookie` and `Set-Cookie` headers.
- Separate essential cookies from analytics/advertising cookies; honor consent choices and clearly disclose purpose, duration, and deletion per privacy requirements and regulations.
- Avoid broadening `Domain` or setting `SameSite=None` just to "fix" an integration bug before confirming cross-site access is truly needed.

`HttpOnly` stops scripts from reading **cookie values**, yet malicious scripts running on the page can still call APIs using the active session. Hence XSS controls, server-side authorization, and anti-CSRF protections remain necessary; no single cookie attribute solves every risk.

## 3. Cookies change how you think about HTTP caching

A cache may sit in the browser (private cache) or at a proxy, gateway, or CDN (shared cache). Requests often look identical in URL and method, yet cookies can change the response:

```text
GET /dashboard + Cookie: session=alice  -> Alice's content
GET /dashboard + Cookie: session=bob    -> Bob's content
```

If a shared cache stores Alice's response and serves it to Bob simply because both requested `GET /dashboard`, private data leaks.

**Two common false assumptions:**

1. A request containing a `Cookie` header **does not automatically** make a response "uncacheable" under HTTP semantics. Caches still follow caching rules, response headers, and actual configurations.
2. A response containing `Set-Cookie` **does not automatically** forbid caches from storing the response. You must attach accurate cache directives for stateful or personalized data.

### Common cache directives

| Response Header | Main Meaning | When to Use |
|---|---|---|
| `Cache-Control: no-store` | Tells compliant caches not to store the request/response for reuse. | Account data, sensitive info, login responses. |
| `Cache-Control: private` | Shared caches must not store the response; private caches may store if not barred by other directives. | Personalized content permitted in browser cache. |
| `Cache-Control: no-cache` | May be stored, yet must revalidate with origin before reuse. | When freshness verification is needed; **not synonymous with `no-store`**. |
| `Cache-Control: public, max-age=3600` | Permits eligible caching for the declared duration, including shared caches. | Truly shared resources with no cookie-specific data. |
| `Vary: Cookie` | Instructs caches to differentiate responses by the request's `Cookie` header value. | Only with an explicit cookie-caching strategy; easily fragments into many variants. |

Example response for an account endpoint:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Vary: Origin

{"displayName":"Current user"}
```

For public assets like versioned CSS, you can use:

```http
HTTP/1.1 200 OK
Content-Type: text/css
Cache-Control: public, max-age=3600

/* Public CSS, independent of cookies */
```

`Vary: Cookie` can preserve protocol-correct variants, yet is not a substitute for `private` or `no-store` on sensitive data. Cookies often carry constantly changing values, fragmenting cache keys and lowering cache hit rates. Some CDNs also apply custom rules to ignore cookies, pick specific cookies for the cache key, or ignore `Vary`; always verify actual deployment settings.

Pay special attention to endpoints returning personalized HTML after login, session-switching endpoints, redirects carrying `Set-Cookie`, and error responses leaking personal info. Caching concerns apply beyond `200 OK` responses. When public and private data share a URL, separate routes/resources or define strict cache conditions to guarantee no user cross-contamination.

### Caching and CORS can interact

When a server picks `Access-Control-Allow-Origin` from an allowed origin list, that header value depends on the request's `Origin` header. If the response is cached, variants must stay isolated; `Vary: Origin` is typically required when responses vary by `Origin`.

`Vary: Origin` handles CORS policy variants, **not** personalized cookie content. Both concerns must be evaluated independently.

## 4. "Same-origin" and "same-site" are two distinct concepts

**Origin** comprises the triple **scheme + host + port**. Differing in just one component makes it cross-origin. **Site** in modern `SameSite` evaluation is typically **scheme + registrable domain** (accounting for public suffixes); ports do not change the site.

| Open Page | Request Target | Comparison |
|---|---|---|
| `https://app.example.com` | `https://api.example.com` | **Cross-origin, same-site**: different host, same scheme and site. |
| `https://app.example.com` | `https://login.other.test` | **Cross-origin, cross-site**: different site. |
| `https://app.example.com` | `http://app.example.com` | **Cross-origin, cross-site** under schemeful site checks. |
| `https://app.example.com` | `https://app.example.com:8443` | **Cross-origin, same-site**: different port yet same site. |

This matters greatly when a frontend at `app.example.com` calls API `api.example.com`: it is still **cross-origin and therefore subject to CORS**, yet a `SameSite=Lax` cookie can be sent because the request is **same-site**, provided other cookie conditions match.

### `SameSite` controls when cookies are sent across contexts

| Value | Practical Meaning |
|---|---|
| `Strict` | Withholds cookie on cross-site requests; suits actions requiring tight site binding. |
| `Lax` | Sends on same-site requests and certain cross-site top-level navigations with safe methods (typically `GET`). Omitted on most cross-site `fetch`/iframes or cross-site `POST`. |
| `None` | Allows sending in cross-site contexts if other conditions hold; must include `Secure` on modern browsers. |

When `SameSite` is omitted, many browsers apply a default close to `Lax`, though details and exceptions vary; declare the desired value explicitly. Never use `GET` to mutate state merely because `Lax` lets cookies accompany certain cross-site `GET` navigations.

**`SameSite` reduces CSRF yet does not replace CSRF tokens, `Origin`/`Referer` checks where appropriate, and proper endpoint HTTP methods.** CORS is also not a complete anti-CSRF mechanism.

## 5. Cookies in cross-origin `fetch`: passing multiple "gates"

Consider a page on `https://app.example.com` calling `https://api.example.com/profile`. The two hosts are cross-origin yet same-site.

### Gate 1: Fetch credentials configuration

```javascript
const response = await fetch("https://api.example.com/profile", {
  method: "GET",
  credentials: "include"
});

if (!response.ok) {
  throw new Error("Could not load profile");
}
const profile = await response.json();
```

Common `credentials` values:

- `same-origin`: default value of `fetch`; cookies are sent/accepted only for same-origin requests—**insufficient** when `app.example.com` calls `api.example.com`.
- `include`: allows sending eligible cookies and processing `Set-Cookie` in cross-origin interactions, still subject to `SameSite`, `Secure`, cookie policies, and browser rules.
- `omit`: omits credentials; sends no cookies on the request and ignores cookies from the response per Fetch.

`credentials: "include"` **does not turn a blocked cookie into a valid one**. Host-only cookies issued by `api.example.com` go only to the matching host; `SameSite=Strict/Lax` cookies are withheld from cross-site requests disallowed by those values.

### Gate 2: Server allows JavaScript to read the response via CORS

For credentialed cross-origin requests, the API must return matching headers, e.g.:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
Cache-Control: no-store
Content-Type: application/json

{"id":"u123","displayName":"An"}
```

- `Access-Control-Allow-Origin` must be an explicit permitted origin; **`*` cannot be used for credentialed responses for JavaScript to read them**.
- `Access-Control-Allow-Credentials` must be `true` when credential access is allowed.
- If the origin is chosen dynamically, validate against an exact allowlist and cache per `Origin` (usually with `Vary: Origin`).
- JavaScript cannot read the `Set-Cookie` header directly via `response.headers.get("set-cookie")`; it is a response header blocked from the JavaScript interface. Adding `Access-Control-Expose-Headers` still does not expose it.

CORS governs **JavaScript's right to read results**, not the list of all requests allowed to leave the browser. Certain simple cross-origin requests can reach the server even when CORS blocks JavaScript from reading the response. Thus state-changing endpoints must still verify authentication, authorization, and CSRF independently.

### Gate 3: Cross-site calls need an appropriate cookie policy

If frontend `https://portal.other.test` calls API `https://api.example.com` and genuinely needs cookies on cross-site requests, the cookie normally must declare:

```http
Set-Cookie: session=opaque; Path=/; Secure; HttpOnly; SameSite=None
```

Even when `credentials: "include"`, `SameSite=None; Secure`, and CORS are all right, browsers **may still block or partition third-party cookies** due to privacy protections. That is a cookie storage/sending decision, separate from the server allowing CORS. For critical features, consider first-party authentication flows or architectures less reliant on third-party cookies.

For a widget needing isolated state when embedded on multiple top-level sites, in browsers supporting partitioned cookies you can use:

```http
Set-Cookie: __Host-widget=opaque; Path=/; Secure; HttpOnly; SameSite=None; Partitioned
```

A `Partitioned` cookie does not carry a shared identity across all top-level sites: storage is keyed per top-level site. Actual support and limits vary across browsers; test in the real production environment.

### Gate 4: CORS preflight for non-simple requests

A `POST` sending JSON commonly triggers a preflight:

```javascript
await fetch("https://api.example.com/preferences", {
  method: "POST",
  credentials: "include",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ language: "vi" })
});
```

The browser sends an exploratory request (normally **without cookies**) first:

```http
OPTIONS /preferences HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type
```

The server may return:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: POST
Access-Control-Allow-Headers: Content-Type
Access-Control-Max-Age: 600
Vary: Origin
```

Once the preflight is accepted, the browser sends the actual `POST` request. If the server demands authentication cookies **on the preflight itself**, errors happen easily because standard CORS preflights carry no credentials. Meanwhile, the actual request's response still needs valid CORS headers; allowing OPTIONS does not automatically let JavaScript read the POST response.

## 6. Redirects: each hop applies cookie scope independently

Consider the flow:

```text
GET https://app.example.com/account
  -> 302 Location: https://login.other.test/start
GET https://login.other.test/start
  -> 200 login page
```

Cookies of `app.example.com` are not "carried over" to `login.other.test`. The browser evaluates cookies separately for **each target URL** based on domain, path, scheme, `SameSite`, and navigation context. Cookies set by servers during redirect hops must also satisfy acceptance rules.

When debugging, distinguish a **top-level navigation** to a login page from a **cross-origin `fetch`** following redirects: they have different credentials and CORS semantics. If a `POST` receives a redirect, the status code (e.g., `302` vs `307/308`) also affects whether method/body are preserved on the next hop; never guess why a cookie "disappeared" without inspecting the entire request chain.

## 7. Reading traces and diagnosing errors in the browser

Open Developer Tools → **Network**, select the specific request/response; to inspect cookie storage, open **Application/Storage → Cookies**. Trace by exact URL, host, scheme, redirect chain, and each request in sequence.

| Symptom | Hypothesis to Check | Helpful Clues |
|---|---|---|
| Cross-origin API returns `401` despite logged-in user | `fetch` uses `credentials: "same-origin"`; cookie has wrong domain/path, expired, or blocked by `SameSite`/third-party policy. | Check Request Headers → `Cookie` and cookie rejection reasons in DevTools. |
| `Set-Cookie` appears in Network yet cookie is not stored | `SameSite=None` missing `Secure`, invalid `Domain`, improper HTTPS, wrong prefix, or blocked by browser policy. | Inspect Cookies/Issues tab on the response and rejected cookie status. |
| Server logs show HTTP `200` yet frontend reports CORS error | Missing `Access-Control-Allow-Origin`, origin mismatch, `*` with credentials, missing `Access-Control-Allow-Credentials`, or failed preflight. | Inspect Console and `OPTIONS` request if present; compare actual response too. |
| User sees stale data or another user's data | Cache reused a cookie-dependent response, cache key lacked state dimension, or wrong `Cache-Control`. | Inspect `Age`, `Cache-Control`, `Vary`, CDN headers, and shared cache config. |
| Cookie appears on unexpected subdomains | Cookie was set with an overly broad `Domain`. | Compare host-only vs `Domain` cookies; check `__Host-` prefix. |
| Login works when opened directly yet fails in third-party iframe | First-party vs third-party context; `SameSite` or cookie blocking/partitioning policy. | Compare top-level site, dropped cookies, and auth architecture choices. |

You can use `curl` to inspect HTTP headers:

```bash
curl -i https://api.example.com/profile
curl -i -H "Origin: https://app.example.com" https://api.example.com/profile
```

However, `curl` **does not replicate browser CORS, `SameSite`, third-party cookie blocking, or Fetch credentials policies**. A `curl` command receiving `200` does not prove JavaScript on a web page can read the response or that cookies will be sent.

In particular, `document.cookie` hides `HttpOnly` cookies. Not seeing a cookie in JavaScript **is not enough** to conclude the browser has not stored it.

## 8. Three scenarios combining mechanisms

### Scenario A — Frontend and API on different subdomains

Frontend `https://app.example.com` sends `GET` to `https://api.example.com/me`. The session cookie is issued by the API host with `Secure; HttpOnly; SameSite=Lax`, and no `Domain`.

- The two origins differ, so the frontend needs `credentials: "include"` and the API needs valid credentialed CORS.
- The two addresses share a site, so `SameSite=Lax` does not block the request as cross-site.
- The host-only cookie belonging to `api.example.com` can still reach the API without sharing cookies with `app.example.com`.
- The `/me` response carries user info: use `Cache-Control: no-store` (or a tightly controlled private cache strategy) to avoid leaking data via shared caches.

### Scenario B — Embedded widget on a partner website

An iframe from `https://widget.example.com` is embedded in `https://merchant.other.test` and needs its own session for the widget.

- Requests from the iframe to the widget host occur in a cross-site context relative to the top-level page. `SameSite=Lax` cookies normally do not suit cross-site subresource/iframe requests.
- `SameSite=None; Secure` lets the cookie be considered in this context, yet third-party cookie policies may still block it.
- Where appropriate, `Partitioned` cookies can isolate widget state per top-level site. Never assume the widget will share one tracking/identity cookie across partners.
- If the iframe calls an API on a different origin from itself, `credentials` and CORS must also be handled for that call.

### Scenario C — CDN mistakenly caching a personalized page

`GET /home` returns an account greeting based on `Cookie: session=...`, yet the CDN is configured to cache HTML by URL without accounting for users.

- User A visits first; the personalized response gets stored in the shared cache.
- User B visits the same URL later and receives A's data: the flaw lies in **cache policy/cache key**, unfixable by `HttpOnly` or `SameSite`.
- The proper fix is separating cacheable public content from private content while returning `Cache-Control: private` or `no-store` for session-dependent output. Audit CDN rules and invalidate any already-cached entries.

## 9. Design rules for each endpoint type

| Endpoint Type | Cookies / Credentials | Caching | Cross-Origin |
|---|---|---|---|
| `POST /login`, `POST /logout` | Secure session cookies; revoke or delete with matching scope on logout. | `no-store` for sensitive responses. | Open CORS only when truly needed; enforce CSRF and origin checks. |
| `GET /me`, `GET /account` | Session on the right host; appropriate `HttpOnly; Secure; SameSite`. | Usually `no-store`; avoid shared caches. | For cross-origin frontends: `credentials: "include"` and exact credentialed CORS. |
| `GET /assets/app.hash.js` | Should not depend on cookies. | Long-lived public caching when filenames are versioned. | If cross-origin sharing is needed, usually no credentials required. |
| Public API with CORS | Should not require cookies if resource is truly public. | Publicly cacheable for appropriate duration. | `Access-Control-Allow-Origin: *` allowed when no credentials used and data is public. |
| Cross-site widget/iframe | Clarify first-party, third-party, `SameSite=None`, and `Partitioned` viability. | Never share-cache session content. | Handle iframe embedding, API read permissions, and cookie policies separately. |

When analyzing an HTTP cookie issue, ask in order: **Was the cookie stored?** → **May the current request send that cookie?** → **Could the response be cached and reused for someone else?** → **If cross-origin, may JavaScript read the response?** → **Are state-changing requests protected against CSRF?** This sequence pinpoints the exact failing layer instead of guessing blindly with `SameSite`, opening CORS, or disabling caching.
