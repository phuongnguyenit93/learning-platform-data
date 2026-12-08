# Redirect Chain

> **Chapter:** Navigation  
> **Lesson:** Redirect chain  
> **Scope:** **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY** — analyzing security boundaries between the browser, origin, cookies, and web applications to understand the Same-Origin Policy (SOP), CORS, and isolation mechanisms; applying them to XSS, CSRF, and clickjacking defenses using CSP, Trusted Types, security headers, and verifying observed behavior.

## 1. What Is a Redirect Chain and Why Does It Matter?

A **redirect chain** is a sequence of redirects in which a resource or server responds that the browser should visit another URL, that new URL may redirect again, and so on until a final response is received or an error occurs.

When a user opens a login link, they may pass through multiple steps:

1. The application's initial URL.
2. A page checking whether the user is signed in.
3. The identity provider.
4. The application's callback URL.
5. The final page the user expects to view.

Each step can **change origin, change site, change the HTTP method, send different cookies, apply different browser policies, or expose information in URLs**. Therefore, the security of the entire flow cannot be evaluated using only the first URL and the final page.

### Learning Objectives

After this lesson, learners will be able to:

- Read a `3xx` sequence and explain the meaning of `Location`, destination URL, HTTP method, and request body at each step.
- Distinguish **server-side HTTP redirects**, **client-side navigation**, and browser-performed redirects (such as HSTS upgrades).
- Analyze changes in **origin, site, cookies, credentials, referrer, and security policies** across the entire chain.
- Explain why a redirect **does not make two origins become same-origin** and does not automatically grant read access via CORS.
- Identify open redirects, redirect loops, HTTPS downgrades, token leaks, and CSRF/OAuth risks in multi-step flows.
- Verify behavior in DevTools/HTTP clients and propose concrete configurations and defensive code.

## 2. How Does a Redirect Chain Unfold?

Suppose an application has the following redirect flow (URLs are illustrative examples):

```mermaid
flowchart LR
    A["1. GET<br/>https://app.example.com/account"] -->|"302 Location: /login"| B["2. GET<br/>https://app.example.com/login"]
    B -->|"302 Location: https://id.example.net/authorize"| C["3. GET<br/>https://id.example.net/authorize"]
    C -->|"302 Location: https://app.example.com/callback"| D["4. GET<br/>https://app.example.com/callback"]
    D -->|"303 Location: /account"| E["5. GET<br/>https://app.example.com/account<br/>200 OK"]
```

This is a simplified flow that omits tokens, `state`, PKCE, and login handling required in production systems.

At each step, the browser receives a **separate HTTP response**, evaluates `Location`, and makes the next request if rules permit.

Abbreviated HTTP exchange example:

```http
GET /account HTTP/1.1
Host: app.example.com

HTTP/1.1 302 Found
Location: /login
Cache-Control: no-store
```

The browser resolves `/login` relative to the current URL and sends the next request:

```http
GET /login HTTP/1.1
Host: app.example.com

HTTP/1.1 302 Found
Location: https://id.example.net/authorize
```

At the next hop, the host changes from `app.example.com` to `id.example.net`, meaning it is now **cross-origin** and **cross-site**. Cookies, referrer policies, and resource access permissions are re-evaluated in the new context.

### Terms to Distinguish

| Term | Meaning |
|---|---|
| **Redirect response** | Response instructing the client to navigate or request another URL per applicable rules |
| **Redirect target** | URL the browser proceeds to, typically specified via `Location` |
| **Hop** | A single transition from one URL to the next URL |
| **Final URL** | URL accessed after the last redirect step, if the chain completes |
| **Redirect loop** | Cycle returning to previously visited URLs endlessly |
| **Cross-origin redirect** | A hop leading to a different origin |
| **Cross-site redirect** | A hop leading to a different site; this concept does not fully coincide with cross-origin |
| **Open redirect** | Application accepts untrusted input to send users to an arbitrary URL |

Note: **not all HTTP 3xx status codes trigger an automatic redirect**; they serve distinct purposes. Notably, `304 Not Modified` is a cache validation result, **not** an instruction to move to another URL.

## 3. Key HTTP Redirect Status Codes

Understanding the exact differences among `301`, `302`, `303`, `307`, and `308` is essential when designing login flows, state-changing operations, and APIs.

| Code | Name | When Used | Impact on Method/Body |
|---|---|---|---|
| **301** | Moved Permanently | Resource moved permanently | For `POST`, browsers may switch the next request to `GET`, dropping the body; other methods follow Fetch/client rules |
| **302** | Found | Temporary redirect | For `POST`, browsers may switch to `GET`, dropping the body |
| **303** | See Other | After an operation, points to a result page/resource | If method is not `GET`/`HEAD`, the next request uses `GET`; the prior request body is not re-sent |
| **307** | Temporary Redirect | Temporary move while preserving method | Preserves method and body as replay rules allow |
| **308** | Permanent Redirect | Permanent move while preserving method | Preserves method and body as replay rules allow |

**Mnemonic:** `301/302` have historical compatibility behavior with `POST`; `303` explicitly transitions to reading a result; `307/308` are used when **preserving** method and request body.

### 3.1. Why Can't 302 and 307 Be Swapped Arbitrarily?

Suppose a client sends:

```http
POST /payments HTTP/1.1
Host: pay.example.com
Content-Type: application/json

{"amount":100}
```

If the server responds:

```http
HTTP/1.1 302 Found
Location: /payments/result/123
```

The browser may follow with:

```http
GET /payments/result/123 HTTP/1.1
Host: pay.example.com
```

This may be the desired outcome after successful processing, yet **`303 See Other` expresses the intent much more clearly**, especially in the *Post/Redirect/Get* pattern.

If the server responds:

```http
HTTP/1.1 307 Temporary Redirect
Location: https://new-pay.example.net/payments
```

The client may **re-send the POST along with its body** to the new origin. This can cause data leakage or duplicate actions if the target is not carefully controlled. With non-replayable streaming bodies, the client may reject or fail to complete the redirect.

**Design rule:** never use `307/308` to push a sensitive POST to a third-party origin merely to “keep the original request intact.” Verify the target address, API contract, authorization, and consequences of re-sending the body.

### 3.2. When to Use 303?

The **Post/Redirect/Get (PRG)** pattern for web apps:

```mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant S as Web server
    U->>B: Submit form POST /profile
    B->>S: POST /profile + CSRF token
    S->>S: Authenticate, authorize, process, and save
    S-->>B: 303 See Other; Location: /profile/saved
    B->>S: GET /profile/saved
    S-->>B: 200 OK + HTML
```

PRG helps prevent users from accidentally **re-submitting a POST when refreshing the result page** in many scenarios. PRG **does not by itself prevent duplicate transactions** from client retries, network failures, or re-executed callbacks; critical workflows still require server-side idempotency and transactional controls.

### 3.3. Permanent Redirects and Caching

`301` and `308` signal a permanent move, so clients and caches may remember the redirect per caching rules. `302` and `307` are temporary yet **can still be cached if explicitly configured** and permitted by standard headers.

Do not issue `301/308` for personalized targets or login endpoints that you may need to change frequently. When flows involve sensitive data or temporary routing, choose the appropriate status code and caching headers such as `Cache-Control: no-store` by design.

## 4. `Location`: Relative URLs, Absolute URLs, and Resolution

The `Location` header specifies the redirect target for many 3xx statuses. It may contain a relative URL, an absolute URL, or a URL reference that the client resolves against the current response's URL.

From `https://app.example.com/account/current`:

| `Location` Value | Resolved Target |
|---|---|
| `/login` | `https://app.example.com/login` |
| `../login` | `https://app.example.com/login` |
| `login` | `https://app.example.com/account/login` |
| `https://id.example.net/start` | `https://id.example.net/start` |
| `//id.example.net/start` | `https://id.example.net/start` |
| `http://app.example.com/login` | `http://app.example.com/login` (scheme change; subject to HTTPS/HSTS policies) |

Notably, `//id.example.net/start` is a **network-path reference**: it preserves the scheme while switching the host. Checking only `startsWith('/')` can accidentally accept URLs pointing to another host.

As the browser traverses subsequent redirects, each new `Location` is resolved relative to the **current URL of that hop**, not always the initial URL.

### JavaScript Resolution Example

```js
const current = 'https://app.example.com/account/current';

for (const location of [
  '/login',
  '../login',
  'login',
  '//id.example.net/start',
  'https://id.example.net/start',
]) {
  console.log(location, '=>', new URL(location, current).href);
}
```

Use the platform's standard URL API to parse URLs; avoid manual host concatenation, dot-splitting, or relying on `startsWith('https://trusted.example')`. For instance, `https://trusted.example.evil.test` does **not** share the host `trusted.example`.

## 5. Distinguishing HTTP Redirects from Other Navigation Types

A page transition **does not necessarily** originate from an HTTP `3xx`.

| Mechanism | Example | When It Occurs |
|---|---|---|
| **HTTP redirect** | `302` with `Location` | Server returns a response specifying the next URL |
| **JavaScript navigation** | `window.location.assign('/dashboard')` | Page script initiates navigation |
| **JavaScript replace** | `window.location.replace('/dashboard')` | Navigates via JS while replacing the current history entry where applicable |
| **Meta refresh** | `<meta http-equiv="refresh" content="0;url=/home">` | HTML document requests refresh/navigation after a delay |
| **HTML link** | `<a href="/home">` | User or script activates navigation |
| **Form** | `<form action="/save">` | Submitting a form may receive a redirect after its response |
| **HSTS/internal upgrade** | Browser replaces HTTP with HTTPS per policy | May appear as an internal redirect in DevTools without an HTTP 3xx on the wire |

Example:

```js
// Client-side navigation: does not produce an HTTP 3xx at the decision step.
window.location.assign('/dashboard');

// Replaces current history entry; can affect Back button behavior.
window.location.replace('/dashboard');
```

If a page has an XSS bug, malicious code running in the same origin can navigate users via JavaScript. Preventing server-side open redirects **does not automatically fix** an unsafe client-side URL sink.

### 5.1. In-Page Transitions vs. Server Redirects

In the Network tab:

- An HTTP redirect typically shows a **redirect response** followed by the next request; you can inspect `Location` and the `3xx` status.
- JavaScript navigation may appear as a fresh Document request **without** any HTTP `3xx` for the navigation decision.
- HSTS may appear in DevTools as **307 Internal Redirect** due to the browser's internal HTTPS upgrade. This is not an HTTP `307` sent by the server. Exact display varies by browser.

When investigating, identify **who made the redirect decision**: the server, JavaScript, HTML, or the browser.

## 6. Origin and Site Are Re-Evaluated at Every Hop

Example:

```text
A. https://app.example.com/start
   └─ 302 → https://login.example.com/verify

B. https://login.example.com/verify
   └─ 302 → https://id.partner.example.net/authorize

C. https://id.partner.example.net/authorize
   └─ 302 → https://app.example.com/callback

D. https://app.example.com/callback
   └─ 303 → /dashboard

E. https://app.example.com/dashboard
   └─ 200 OK
```

Here:

- **A → B:** cross-origin because hosts differ, but same-site under schemeful site since both share the scheme and registrable domain `example.com`.
- **B → C:** cross-origin and cross-site.
- **C → D:** returning from a third-party site to the app, still a **cross-site** transition.
- **D → E:** same-origin, assuming scheme/host/port remain unchanged.

Browsers do not “merge” all URLs in a redirect chain into one origin. JavaScript executing in the final document is bound to **that document's** origin and policies, while cookies sent across hops depend on navigation context and cookie rules.

### 6.1. SOP Does Not Lose Effect Due to Redirects

Suppose `https://app.example.com` calls an API:

```text
GET https://api.example.com/data
302 Location: https://third.example.net/data
200 JSON
```

Receiving data from the final URL does not mean the frontend can automatically read the response. The browser still enforces **Fetch/CORS**, credential policies, and related checks across the request sequence.

Likewise, if an iframe from origin A is redirected to origin B, the parent page still **cannot** read document B's DOM when SOP forbids it.

### 6.2. Cross-Origin Does Not Always Mean Cross-Site

Two URLs can be cross-origin yet same-site:

```text
https://app.example.com
https://api.example.com
```

Thus, do not assume every cross-origin redirect produces a cross-site `SameSite` cookie context. Conversely, transitioning from `https://app.example.com` to `http://app.example.com` is both cross-origin **and** cross-site (schemeful).

For cookies and certain Fetch requests, redirect history can affect how the browser determines cross-site status or headers like `Sec-Fetch-Site`. Never write logic assuming “same-site target URL means safe” without checking how the browser evaluates the whole chain.

## 7. Cookies, Login Sessions, and Credentials Across the Chain

A redirect chain spanning multiple hosts **does not mean every host receives the same cookies**. The browser evaluates cookies for each request matching **each URL/hop**.

Attributes to inspect:

| Attribute/Policy | Relevance in a Redirect Chain |
|---|---|
| `Domain` | Host-only cookies go only to the host that set them; `Domain` cookies can apply to eligible subdomains |
| `Path` | Limits paths receiving the cookie; **not a security boundary like origin** |
| `Secure` | Sends cookies only over secure connections per browser rules |
| `HttpOnly` | Reduces risk of JavaScript reading cookies directly; does not stop scripts from making API calls using the ambient session |
| `SameSite` | Restricts certain cross-site cookie transmissions; outcome depends on navigation type, method, context, and redirect chain |
| `Set-Cookie` on 3xx responses | Can set or clear cookies if accepted by the browser; subsequent hops may receive matching cookies |
| Third-party/partitioning policies | May block or partition cookies, especially in iframes and third-party contexts |

Example redirect response:

```http
HTTP/1.1 302 Found
Location: /dashboard
Set-Cookie: __Host-session=opaque-session-id; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
```

In supporting browsers, the `__Host-` prefix requires `Secure`, `Path=/`, and **no** `Domain`. This narrows cookie scope in multi-subdomain architectures. Never place real session values in documentation, logs, or URLs.

### 7.1. `SameSite=Lax`, `Strict`, and `None` During Redirects

- **`SameSite=Strict`:** strictly suppresses cookies in cross-site contexts; a login callback returning from another site may not receive Strict cookies on the immediate return request.
- **`SameSite=Lax`:** usually permits cookies on **top-level navigation with safe methods** like GET, though not on all cross-site requests and never replacing CSRF tokens.
- **`SameSite=None; Secure`:** allows cookies in certain cross-site contexts if browser and privacy settings accept them; assess risk and browser support.

Note that cookies omitting `SameSite` may be subject to browser-specific defaults and compatibility exceptions. Do not assume an omitted `SameSite` always behaves like `None` or identically across browsers.

### 7.2. `Authorization` Header and Cross-Origin Redirects

Never assume `Authorization` headers or cookies from the initial request are forwarded intact to a different host. Browsers/Fetch apply credential-stripping protections on cross-origin redirects, removing sensitive authentication headers when the origin changes.

Nevertheless, a `307/308` request **can still carry its body** to a new target if conditions permit. Therefore, validate both the **redirect destination** and **replayed request contents** rather than relying solely on “auth headers get stripped.”

## 8. Redirect Chains in CORS, `fetch`, and APIs

**Page navigation** redirects and **Fetch/XHR** redirects operate under different security models.

### 8.1. `fetch` Redirect Handling Modes

By default, `fetch()` automatically follows redirects within Fetch rules. You can declare this explicitly:

```js
const response = await fetch('/api/profile', {
  redirect: 'follow', // standard behavior
});

console.log(response.url);        // Observable final response URL
console.log(response.redirected); // true if a redirect occurred
```

To reject redirects upfront on sensitive requests:

```js
try {
  const response = await fetch('/api/profile', {
    redirect: 'error',
  });
  console.log(response.status);
} catch (error) {
  console.error('Request or redirect rejected:', error);
}
```

`redirect: 'manual'` is **not** a general-purpose way for JavaScript to inspect cross-origin `Location` headers. In browser Fetch, it can yield an `opaqueredirect` response that hides status and headers from JavaScript.

Nor should you inspect `response.redirected` to decide **whether sensitive data should be sent**: by the time you get a response, the redirect has already happened. Control the URL/destination **before the request** or ensure the server never redirects sensitive payloads to untrusted hosts.

### 8.2. CORS Can Be Affected Across Hops

Frontend example at `https://app.example.com`:

```js
const response = await fetch('https://api.example.com/data', {
  credentials: 'include',
});

const data = await response.json();
```

The API responds:

```http
HTTP/1.1 302 Found
Location: https://data.partner.example.net/data
```

The browser handles redirects per the Fetch algorithm; **permission to read the final response** remains subject to CORS and credential checks. If the final server does not allow the frontend's origin under CORS rules, JavaScript cannot read the JSON normally, even though requests reached the servers.

Redirects involving preflight requests introduce extra restrictions and cross-browser compatibility differences. **Do not design APIs relying on `OPTIONS` preflights redirecting across multiple hosts**; handle preflight responses directly at the receiving endpoint and only redirect explicitly designed and tested flows.

### 8.3. Redirecting APIs to an HTML Login Page Causes Confusing Errors

A common anti-pattern:

```text
fetch('/api/orders')
  → 302 Location: /login
  → 200 text/html
  → frontend calls response.json()
  → JSON parse error
```

If the frontend expects JSON and the server redirects to an HTML login page, the failure may be misdiagnosed as a parser bug or CORS error.

For APIs, it is much clearer to return:

```http
HTTP/1.1 401 Unauthorized
Content-Type: application/json
Cache-Control: no-store

{"error":"authentication_required"}
```

Then the **frontend decides to navigate** the user to the login screen if appropriate. For unauthorized actions, return `403 Forbidden` rather than an ambiguous redirect. Exact design depends on authentication architecture and API contracts.

### 8.4. CORS Does Not Replace CSRF or Authorization

A cross-site form can trigger a request without JavaScript needing to read the response. Redirects do not make an unauthorized request valid. The server must check:

- Is the user/session or token valid?
- Does the user have permission for the target resource?
- Are state-changing requests protected against CSRF by design?
- Is the redirect target trusted for this scenario?

`Access-Control-Allow-Origin` is not user authentication; requests can hit the server even when the browser stops JavaScript from reading the response.

## 9. Referrer, URLs, and Data Leakage Across Chains

Redirect URLs often carry parameters like `next`, `return_to`, or `redirect_uri`. Distinguish **navigation parameters** from **sensitive data**.

Suppose an app redirects to a partner:

```text
https://app.example.com/continue?token=SECRET
  → 302 https://partner.example.net/complete
```

Even when browsers trim `Referer` per current policies, data in the initial URL can appear in browser history, access logs, analytics, proxy records, or screenshots. **Never place access tokens, session IDs, passwords, or long-lived secrets in redirect URLs.**

Items to audit:

1. **Query strings:** parameters may be logged or forwarded via `Location`.
2. **Referer:** this header can reveal the source URL per `Referrer-Policy`, especially across cross-origin redirects; do not assume all browsers or configurations send origin-only.
3. **Fragments:** not sent in standard HTTP request-targets, yet fragment inheritance rules apply during redirects and client-side JavaScript can read the current page's fragment.
4. **Set-Cookie:** each redirect response can modify session state; inspect cookie scope, caching, and persistence.
5. **Logs:** log only scrubbed URLs/`Location` values when needed; avoid recording sensitive query parameters.

Example policy minimizing referrer exposure:

```http
Referrer-Policy: strict-origin-when-cross-origin
```

That policy still requires testing alongside real navigation flows and does not replace the rule **never put secrets in URLs**.

## 10. Open Redirect: A Prominent Risk in Navigation

An **open redirect** occurs when externally controlled data dictates a navigation target without adequate constraints. Example:

```text
https://trusted.example/redirect?next=https://attacker.example/phishing
```

Users see the trusted initial domain, yet the browser is sent elsewhere. Attackers can leverage this in phishing, OAuth attack chains, or bypassing redirect validation in other systems.

### 10.1. Insecure Code Examples

```js
// Express example: INSECURE.
app.get('/redirect', (req, res) => {
  res.redirect(req.query.next);
});
```

`req.query.next` is untrusted input; clients can supply absolute URLs, `//`-prefixed URLs, or encoded strings to bypass superficial checks.

A similar mistake:

```js
// INSECURE: prefix check does not verify the real host.
if (target.startsWith('https://trusted.example')) {
  res.redirect(target);
}
```

`https://trusted.example.evil.test` or a URL with `userinfo` like `https://trusted.example@evil.test/` can fool prefix-based logic.

### 10.2. Safer Design: Allow Predefined Routes

If the intent is returning to **internal** pages, the simplest approach is accepting a **route ID** instead of free-form URLs:

```js
// Express example illustrating an internal route allowlist.
const allowedDestinations = new Map([
  ['home', '/'],
  ['account', '/account'],
  ['orders', '/orders'],
]);

app.get('/go', (req, res) => {
  const key = req.query.to;
  const destination = typeof key === 'string'
    ? allowedDestinations.get(key)
    : undefined;

  if (!destination) {
    return res.status(400).send('Unknown destination');
  }

  return res.redirect(302, destination);
});
```

After a successful POST operation:

```js
// Pseudocode: after authentication, authorization, and CSRF checks.
res.redirect(303, '/orders/confirmation');
```

Do not accept arbitrary values merely because they start with `/`; `//evil.example/path` can switch hosts. For approved external URLs, use a **business-defined URL/host allowlist** parsed with a standard parser; restrict scheme (typically `https:`), check port, hostname, path, and disallow URLs with embedded credentials.

### 10.3. Redirect Validation Must Match the Business Flow

An OAuth callback or partner link may legitimately require cross-origin redirects. In such cases:

- Register **exact redirect URIs** for OAuth clients; providers must enforce standard exact matching per design rather than accepting arbitrary subdomains or queries.
- Use `state` to bind session/authorization requests and **PKCE** per modern OAuth flows.
- Check downstream targets behind intermediate URLs: an allowlisted hostname containing an **open redirect** becomes a stepping stone to malicious hosts.
- Avoid embedding authorization codes, access tokens, or session secrets in user-controlled URLs.
- Separate **registered return URLs** from a `next` parameter used strictly to pick an internal page after login.

**Related XSS defense:** if input drives `window.location` or `href` on the client, validate scheme and destination to block `javascript:` and unwanted URL schemes. CSP and Trusted Types serve as supplementary controls on eligible surfaces, not substitutes for redirect target validation.

## 11. Redirect Loops, Excessive Chains, and Mid-Chain Failures

Redirect chains can fail due to logic bugs or incompatible policies. Examples:

```text
http://app.example.com/
  → https://app.example.com/
  → http://app.example.com/
  → ...
```

Or:

```text
/account
  → /login
  → /account
  → /login
  → ...
```

Browsers enforce redirect-count limits and throw errors when chains are too long or loop. Never depend on a fixed hop limit across all browsers and HTTP clients.

Common causes:

- A reverse proxy fails to forward the original scheme, making the app mistake HTTPS requests for HTTP.
- Conflicting canonical host rules (www vs. non-www) between proxy and application.
- An auth check page and login page bounce back and forth because cookies are not sent or stored.
- `SameSite` or `Secure` cookie attributes misaligned with the callback flow.
- Query strings or fragments repeatedly appended inside `Location`.
- Two services each expecting the other to handle a precondition and redirecting back and forth.
- HSTS/HTTPS upgrades not accounted for when designing cross-layer redirects.

### How to Resolve

1. Identify the starting URL, every `3xx` status, and each `Location`.
2. Tabulate scheme/host/port/method and the exact cookies sent at each hop.
3. Inspect how proxies determine the original scheme and configure trusted proxies.
4. Ensure security checks (session, CSRF, OIDC state, permissions) are validated properly before redirecting.
5. Eliminate redundant hops; redirect directly to the safe canonical URL.
6. Test unauthenticated, post-login, expired-session, failed-callback, and third-party-cookie-blocked browser states.

Short chains reduce latency and simplify data-access analysis, yet **one bad hop remains dangerous**. Prioritize policy correctness over merely minimizing hop count.

## 12. HTTPS, HSTS, Mixed Content, and Transport Boundary Protection

An example HTTP-to-HTTPS redirect:

```http
HTTP/1.1 301 Moved Permanently
Location: https://app.example.com/
```

While standard, the initial HTTP request still crosses the network before receiving the redirect if the browser does not yet know an upgrade rule. **HSTS (HTTP Strict Transport Security)** lets a site instruct browsers that have seen the policy to upgrade future matching HTTP visits to HTTPS:

```http
Strict-Transport-Security: max-age=31536000
```

Browsers accept HSTS only over valid HTTPS responses (with preloaded hosts as an exception). Evaluate carefully before enabling `includeSubDomains` or preload registration because they impact subdomains broadly.

### 12.1. Redirecting from HTTPS Down to HTTP

A redirect from an HTTPS page to HTTP weakens transport security, and in *subresource* contexts may be blocked or upgraded by mixed-content policies. For top-level navigation, browser behavior and warnings vary by scenario; **never treat HTTPS on the first hop as sufficient protection for the whole chain**.

Check:

- Do all hops use `https:`/`wss:` as required?
- Do intermediate hosts hold valid TLS certificates?
- Does any hop move to a new, less-trusted domain?
- Is sensitive data exposed in query parameters or logs?
- Which hosts have HSTS active, and which hops are purely browser-internal?

### 12.2. Distinguishing HSTS Internal Redirects from HTTP 307

Chrome/DevTools may display a `307 Internal Redirect` step during an HSTS upgrade. This indicates **browser-internal** processing, not necessarily a server returning HTTP `307` over the network.

To verify whether the server actually sent `Location`, compare DevTools against server logs and HTTP client output in a test environment.

## 13. CSP, Iframes, Clickjacking, and Redirects Across Navigation Contexts

Redirects in **top-level pages**, **iframes**, **popups**, and **`fetch`** can be governed by different policies.

### 13.1. Redirects Inside an Iframe

Suppose page A embeds an iframe pointing to B, and B returns `302` to C.

The browser evaluates:

- Does the parent allow loading the frame under CSP `frame-src` (or appropriate fallback)?
- Does the final page/chain enforce anti-framing policies such as CSP `frame-ancestors` or `X-Frame-Options`?
- Does the iframe have `sandbox` restricting scripts, forms, popups, or top-level navigation?
- Is C same-origin with A? If cross-origin, SOP restricts reading the iframe's DOM.

Example header for a page prohibiting embedding:

```http
Content-Security-Policy: frame-ancestors 'none'
X-Frame-Options: DENY
```

A redirect is not a reliable way to bypass `frame-ancestors`. The loaded document's framing protections and browser rules still apply.

### 13.2. Sandbox and Top-Level Navigation

Sandboxed iframes are restricted across many capabilities; for example, top-level navigation is generally blocked unless granted appropriate tokens like `allow-top-navigation` or `allow-top-navigation-by-user-activation` as needed.

```html
<iframe
  src="https://widget.partner.example"
  sandbox="allow-scripts allow-forms"
  title="Partner widget">
</iframe>
```

This example does not grant the widget permission to arbitrarily navigate the top-level page. If the feature needs to open an external page, design a user-activated flow and grant minimal sandbox permissions; never enable every permission just to “fix a redirect error.”

### 13.3. Popups, Opener, and COOP

Redirects across multiple origins in a login popup can be affected by:

- `rel="noopener"`, `window.open`, and `window.opener` relationships.
- **Cross-Origin-Opener-Policy (COOP)**, which can isolate browsing context groups and affect how the popup communicates with its opener.
- Returning results via a backend callback or origin-verified `postMessage`.

If using `postMessage`, the receiver must verify `event.origin`, `event.source` (as needed), and payload schema. Redirecting to another origin **never grants** arbitrary access to the popup's DOM.

### 13.4. Headers Do Not Automatically Carry Across Responses

A `302` returned by server A and a `200` HTML page from server B are **separate responses**. Never assume CSP, `X-Frame-Options`, `Referrer-Policy`, `Cache-Control`, or cookie scope from response A automatically apply as the full policy of document B.

Certain headers take effect specifically during the redirect stage (e.g., cookie updates, caching, referrer handling per rules); others govern the final document/resource. Inspect **each response and its applicable context**.

## 14. Lab 1: Reading a Redirect Chain in DevTools

Practice on an application or test server you own. You can configure the following chain:

```text
/start          → 302 Location: /step-a
/step-a         → 307 Location: /step-b
/step-b         → 303 Location: /finished
/finished       → 200 OK
```

### Steps

1. Open Chrome/Edge/Firefox DevTools → **Network**.
2. Enable **Preserve log** so entries are not lost when navigating to a new document.
3. Clear old logs, open `/start`, and observe the requests in sequence.
4. Select each row and inspect **Headers**: Request URL, Status Code, `Location`, `Set-Cookie`, `Cookie`, `Referer`, `Origin`, and `Sec-Fetch-Site` if present.
5. In the **Timing** tab, check per-step duration to identify slow hops.
6. Retry using `POST` against a dedicated demo endpoint to contrast `303` and `307`. Never test against real payment or data-mutating endpoints.
7. Record origin/site/method at each request; do not infer from a single Console message.

Sample recording table:

| Hop | Request URL | Status | Next Method | `Location` | Origin/Site Changed? |
|---|---|---|---|---|---|
| 1 | `/start` | `302` | Depends on original method; GET stays GET | `/step-a` | No |
| 2 | `/step-a` | `307` | Preserves method/body where replayable | `/step-b` | No |
| 3 | `/step-b` | `303` | Usually GET if prior request was not GET/HEAD | `/finished` | No |
| 4 | `/finished` | `200` | Chain terminates | — | No |

For real login flows, substitute controlled URLs and **redact cookies, tokens, and authorization codes** before saving screenshots or sharing HAR files.

## 15. Lab 2: Inspecting with an HTTP Client

HTTP clients clearly expose HTTP codes and headers, yet **do not fully simulate** SOP, CORS, cookie policies, and browser-specific restrictions.

### Observing the First Response

On Windows PowerShell, invoke `curl.exe` explicitly to avoid the legacy `curl` alias:

```powershell
curl.exe -sS -D - -o NUL https://example.com/start
```

`-D -` prints response headers to stdout; `-o NUL` discards the body on Windows. On a redirecting demo endpoint, you will see `Location` in the initial `3xx` response.

### Following a Redirect Chain with a Hop Limit

```powershell
curl.exe -sS -L -D - -o NUL --max-redirs 8 https://example.com/start
```

- `-L`: follow redirects.
- `-D -`: print headers from all responses.
- `--max-redirs 8`: cap redirect hops in the test environment.
- `-o NUL`: suppress printing the body to the console on Windows.

Do not use `-I` (HEAD) to reliably infer GET or POST redirect behavior: servers may handle HEAD differently. For POST demos, note that curl and browsers do not always share identical default flag behavior; avoid forcing POST across every hop if your goal is simulating a browser.

**Testing safety:** never put real cookies or tokens on command lines or in public logs; never follow a `Location` pointing outside your authorized test environment.

## 16. Lab 3: Testing and Fixing an Open Redirect

Suppose the initial demo endpoint is:

```js
// INSECURE: creates an open redirect.
app.get('/continue', (req, res) => {
  res.redirect(req.query.next);
});
```

### Testing in the Demo Environment

Values to test per design:

| Client-Sent `next` | Expected When Allowing Internal Redirects Only |
|---|---|
| `/orders` | Allowed if it is a valid route |
| `https://external.example/` | Rejected |
| `//external.example/` | Rejected |
| `https://trusted.example.evil.test/` | Rejected |
| `javascript:alert(1)` | Rejected |
| `\\external.example\\path` | Rejected / not interpreted as an external host |
| `/unknown-route` | Rejected or redirected to safe default |

Apply the **route ID allowlist** pattern from Section 10.2, such as `?to=orders`. If the system must accept URLs, normalize with `new URL(input, base)` and explicitly verify scheme, origin, pathname, and allowed status; never rely on prefix string matching.

**Takeaway:** open redirects remain dangerous even when the server returns no secrets directly, because they build a trusted initial path leading to an untrusted destination.

## 17. Lab 4: Testing Cookies and CORS During Redirects

Use two demo origins:

```text
Page: http://localhost:3000
API:  http://localhost:4000
```

Different ports mean **cross-origin**; cookies are not isolated by port the way origins are. This is a useful example for observing how the two mechanisms differ.

### Experiment A — `fetch` Following a Redirect

1. From `http://localhost:3000`, call `fetch('http://localhost:4000/start')`.
2. API `/start` returns `302 Location: /final`.
3. `/final` returns JSON; test both **without** and **with** proper CORS headers.
4. In Network, inspect both requests and the final response. Whether JavaScript can read the JSON depends on CORS/Fetch rules.
5. Try `redirect: 'error'` to see the frontend proactively reject redirects in controlled flows.

```js
fetch('http://localhost:4000/start', {
  redirect: 'follow',
})
  .then(async (response) => {
    console.log('Final URL:', response.url);
    console.log('Redirected:', response.redirected);
    console.log('JSON:', await response.json());
  })
  .catch((error) => console.error(error));
```

### Experiment B — Cookies at Each Hop

1. Have the demo server set an appropriate cookie and inspect `Set-Cookie` on the `302` response.
2. Check whether the next request sends `Cookie`.
3. Vary host/path, `SameSite`, and credentials mode in the test environment and observe the differences.
4. Do not generalize third-party cookie behavior solely from localhost: cookie policies and trust treatment for localhost differ from real HTTPS deployments.

### Experiment C — HTTP 303 and 307 with POST

1. Configure `POST /submit-303` to return `303 Location: /result`.
2. Configure `POST /submit-307` to return `307 Location: /receiver`.
3. Submit a non-sensitive body like `value=demo`.
4. Observe server logs: after `303`, the follow-up request is normally GET; after `307`, it stays POST when the client can replay the request.
5. Never use `307` to forward bodies containing sessions or financial data to an external origin.

## 18. Redirect Chain Design Review Table

| Check Item | Verification Question | Typical Safeguard |
|---|---|---|
| **Redirect target** | Can users supply arbitrary URLs? | Route/URL allowlist, standard URL parsing, scheme restrictions |
| **Method/body** | Is `POST` re-sent to another hop? | Choose `303`/`307`/`308` properly; never forward sensitive bodies unchecked |
| **Origin/site** | Does any hop cross into a less-trusted host/site? | Audit every hop; avoid allowlisting a gateway that has an open redirect |
| **Cookies** | Which cookies go on each hop, and how does `SameSite` apply? | Host-only cookies, `Secure`, `HttpOnly`, appropriate `SameSite` |
| **CSRF** | Can forms or redirects trigger state changes? | CSRF tokens, Origin/Fetch Metadata checks, server authorization |
| **CORS** | Is the frontend reading an API across a cross-origin redirect? | Proper CORS allowlist, avoid preflight redirects, clear API contracts |
| **OAuth** | Are `redirect_uri`, `state`, and PKCE verified? | Exact redirect URI, state binding, PKCE, no secrets in URLs |
| **TLS** | Are there unexpected HTTP hops or hostnames? | End-to-end HTTPS, scoped HSTS |
| **Referrer & logs** | Do sensitive tokens/queries pass through URLs or logs? | Keep secrets out of URLs, scrub logs, `Referrer-Policy` |
| **Frames/popups** | Do redirects run inside restricted iframes or popups? | CSP `frame-ancestors`, sandbox, COOP, `postMessage` verification |
| **Caching** | Could permanent redirects be cached improperly? | Appropriate 3xx codes and `Cache-Control` |
| **Loops/latency** | Are there looping hops, long chains, or proxy/app conflicts? | Minimize chains, monitor and test all auth states |

## 19. Real-World Scenario: Secure Login Callback

Suppose an application needs to send users to an external login provider and bring them back:

```mermaid
sequenceDiagram
    actor User as User
    participant App as app.example.com
    participant IdP as id.example.net
    User->>App: GET /account
    App-->>User: 302 /login
    User->>App: GET /login
    App->>App: Generate state, PKCE challenge, bind to session
    App-->>User: 302 https://id.example.net/authorize?...
    User->>IdP: GET /authorize
    IdP-->>User: 302 https://app.example.com/callback?code=...&state=...
    User->>App: GET /callback?code=...&state=...
    App->>App: Verify state, exchange code, authenticate session
    App-->>User: 303 /account
    User->>App: GET /account
    App-->>User: 200 account page
```

Security decisions here:

1. **The application's Redirect URI is registered exactly** with the IdP, using HTTPS and the dedicated callback endpoint.
2. **`state` is bound to the request/session**, verified and consumed properly; PKCE protects the authorization code exchange per the applicable flow.
3. Cookies are configured so the callback can complete properly, without relying solely on cookies to verify state and permissions.
4. **Never blindly forward** external `next` values; after callback, pick only an allowed internal route.
5. Sensitive data is never placed in arbitrary `Location` parameters. The callback processes the code per protocol, limits logging, and avoids leaving sensitive values lingering in the browser.
6. The final response carries **CSP, anti-framing headers, and caching policies** suited to the target document; do not assume headers on an earlier login step suffice.
7. If an API is called via `fetch` instead of top-level navigation, enforce a separate **API/CORS contract** rather than redirecting to an ambiguous HTML login page.

By auditing **every step** and trust boundary, a redirect chain becomes a verifiable navigation flow rather than an opaque string of `Location` headers.

## 20. Self-Check Questions

**1.** If a server returns `302 Location: /login` for a GET request, must the browser keep the original URL?  
**Answer:** No. The browser typically follows the redirect to the new URL; history and displayed URL depend on the navigation context.

**2.** Why is `https://app.example.com` → `https://login.example.com` cross-origin even when owned by the same company?  
**Answer:** The host component differs. Origin is defined by scheme, host, and port, not organizational ownership.

**3.** Which status code should follow a successful order-creation POST when displaying a confirmation page via GET?  
**Answer:** `303 See Other` clearly indicates transitioning to another resource via GET under the PRG pattern.

**4.** How does `307` differ in risk from `302` when redirecting a POST?  
**Answer:** `307` preserves method/body per replay rules; this risks sending the request body to another host if the target is not validated.

**5.** Should `Location: //evil.example/path` be treated as an internal relative path just because it starts with `/`?  
**Answer:** No. It is a network-path reference; the host can change.

**6.** A Fetch request follows a redirect to a cross-origin API. Can JavaScript read the JSON just because the final request returns `200 OK`?  
**Answer:** No. The browser must also permit reading the response under CORS and related policies.

**7.** Will a host-only cookie for `app.example.com` automatically be sent to `login.example.com` within a chain?  
**Answer:** No, unless another cookie matches that host/domain scope and sending rules. Host-only cookies apply strictly to the host that set them.

**8.** Can `SameSite=Lax` replace CSRF tokens?  
**Answer:** No. Top-level navigations or same-site requests can still carry the cookie; server-side CSRF verification is a separate defensive layer.

**9.** Why must redirects from HTTPS to HTTP be scrutinized?  
**Answer:** They can weaken transport protection, be blocked or upgraded by the browser in certain contexts, or leak information when URLs carry sensitive data.

**10.** Why does `https://trusted.example.evil.test` fail an exact hostname allowlist for `trusted.example`?  
**Answer:** The actual host is `trusted.example.evil.test`, not `trusted.example`; string prefix checks are incorrect.

**11.** A `302` response includes a secure CSP. Does the final `200` response on another host automatically inherit that CSP?  
**Answer:** Not automatically. Evaluate policies on each response and the context in which they actually apply.

**12.** DevTools shows `307 Internal Redirect`. Can you conclude the server returned HTTP 307?  
**Answer:** No. It can be a browser-internal HTTPS upgrade, such as HSTS.

**13.** Why is `fetch(..., { redirect: 'manual' })` not an API to read arbitrary cross-origin `Location` headers?  
**Answer:** Fetch can return an `opaqueredirect` response to limit exposed metadata; manual mode does not bypass SOP/CORS.

**14.** Can a redirect chain aid phishing even if the intermediate endpoint returns no secrets?  
**Answer:** Yes. An open redirect on a trusted domain can send victims to a spoofed page and complicate destination URL inspection.

**15.** When the browser reports too many redirects, is clearing cookies alone enough to diagnose the root cause?  
**Answer:** No. Inspect every hop, login conditions, proxy behavior, scheme, host, cookie policies, and conflicting redirect rules.

## Conclusion

**A redirect chain is a sequence of navigation decisions that can cross multiple security boundaries.** Each hop has its own URL, status, method, headers, and cookie policies. `301/302/303/307/308` are not equivalent when handling POSTs; `Location` can switch hosts even when starting with `//`; and hopping across origins does not disable SOP or CORS.

A secure design requires **validating redirect targets, choosing accurate status codes, protecting credentials, enforcing server-side auth/authorization/CSRF checks, maintaining HTTPS, keeping sensitive data out of URLs, verifying context-appropriate CSP and framing headers, and observing the full chain in DevTools**. This forms the foundation for trustworthy browser login, payment, API, and partner integration flows.
