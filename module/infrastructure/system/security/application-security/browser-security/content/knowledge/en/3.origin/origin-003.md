# Same Origin: When Do Two Web Resources Belong to the Same Origin?

A web application typically consists of HTML pages, JavaScript, APIs, cookies, and resources loaded from multiple addresses. The browser must answer a critical question: **is code running on page A allowed to read data or manipulate the UI of page B?** The concept of **origin** provides the boundary used to make most of these decisions.

In web application security, understanding **same origin** accurately is the foundation for analyzing the Same-Origin Policy (SOP), CORS, cookie behavior, iframe isolation, and defensive layers against XSS, CSRF, and clickjacking. This lesson uses examples and browser verification exercises to distinguish actual access rights from assumptions that easily lead to vulnerabilities.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Determine the origin of a URL and conclude whether two URLs are **same origin** or **cross origin**.
2. Explain which operations SOP restricts and which operations can still occur across origin boundaries.
3. Distinguish between `origin`, `site`, `host`, cookie scope, and browser storage scope.
4. Describe the roles of CORS, `postMessage`, CSP, Trusted Types, and security headers when an application needs cross-origin interactions.
5. Verify outcomes using DevTools and experiments in a controlled environment.

## 2. Definition: Origin = Scheme + Hostname + Port

For standard HTTP(S) URLs, the origin is defined by a **tuple**:

```text
origin = (scheme, hostname, effective port)

https://app.example.com:8443/orders?id=42
└─┬──┘ └──────┬───────┘ └┬─┘
 scheme      hostname      port

Path: /orders
Query: ?id=42
```

- **Scheme** indicates the protocol such as `http` or `https`; changing just the scheme can change the origin.
- **Hostname** is the server name such as `app.example.com`; `app.example.com` differs from `api.example.com` even within the same organization or parent domain.
- **Effective port** is the port actually used. If the URL omits a port, the browser uses the default port for the scheme: `80` for HTTP and `443` for HTTPS.

Two URLs are considered **same origin** when all three corresponding components are equal. **Paths, queries, and fragments do not participate in origin comparison**. Hostnames are normalized for comparison; for example, case differences in a hostname do not create a new origin.

### Practical Comparison Table

Taking `https://app.example.com/dashboard` as the base URL:

| Other URL | Same origin? | Reason |
| --- | --- | --- |
| `https://app.example.com/profile` | Yes | Same scheme, hostname, and default port `443`. |
| `https://app.example.com:443/api` | Yes | Explicit port `443` equals the default HTTPS port. |
| `https://APP.example.com/settings?tab=security#top` | Yes | Hostname is case-insensitive; path, query, and fragment do not change the origin. |
| `http://app.example.com/dashboard` | No | `http` differs from `https`. |
| `https://api.example.com/dashboard` | No | Different hostname even though both share `example.com`. |
| `https://app.example.com:8443/dashboard` | No | Different port. |
| `https://example.com/dashboard` | No | Base hostname differs from `app.example.com`. |
| `https://other.example.net/dashboard` | No | Different hostname. |

You can verify this yourself in the Console using the `URL` API:

```js
const base = new URL('https://app.example.com/dashboard');

console.log(base.origin);
// https://app.example.com

console.log(new URL('https://app.example.com:443/profile').origin === base.origin);
// true

console.log(new URL('https://api.example.com/orders').origin === base.origin);
// false

console.log(new URL('https://app.example.com:8443/orders').origin === base.origin);
// false
```

**Note:** the `URL.origin` string is a useful way to inspect standard HTTP(S) URLs; you should not rebuild origin-comparison algorithms yourself by slicing URL strings, as it is easy to miss default ports, hostname normalization, and special URLs.

## 3. Why Does the Browser Need a Same-Origin Boundary?

Suppose a user logs into `https://bank.example` in one tab and opens `https://news.example` in another tab. If scripts on the news site were free to read the bank's DOM, API responses, or storage, a single malicious ad could steal sensitive data. SOP prevents many of those reads and manipulations by binding access privileges to the origin of the **executing JavaScript environment**.

```mermaid
flowchart LR
    A[Page app.example.com] -->|Same origin: read DOM or fetch response per normal permissions| B[API / UI app.example.com]
    A -.->|Cross origin: access restricted| C[api.example.com]
    A -.->|Cross origin: DOM reading restricted| D[iframe other.example.net]
    C -->|CORS permits certain responses| A
    D -->|postMessage with origin check| A
```

In the diagram, SOP is the **default boundary between browser environments**. The server must still authenticate and authorize every request: a script being same-origin with an API does not mean the user is allowed to view all data on that API.

### Operations Typically Governed by Origin

| JavaScript Capability | Same origin | Cross origin |
| --- | --- | --- |
| Read/modify the DOM of another iframe or window | Normally allowed if no additional isolation policy applies | Strictly limited by SOP; only a few restricted window operations are allowed. |
| Read response contents via `fetch` or `XMLHttpRequest` | Normally allowed; server can still reject | Must satisfy the target server's CORS policy and related conditions. |
| Use `localStorage` or IndexedDB | The same origin environment can access the corresponding storage area, subject to context and browser policies | Cannot directly read another origin's storage. |
| Send messages between windows/iframes | Can use `postMessage` | Can also use `postMessage`, but must verify the sender and payload. |
| Load images, stylesheets, navigate, or submit forms | Allowed | Many types of loading/navigation/request submission remain allowed with specific restrictions; SOP does not block all connections. |

Never infer that **cross origin = unable to send HTTP requests**. SOP primarily protects against **reading or interfering with another origin's resources and environment**. Some cross-origin requests still reach the server; this is why CSRF must be handled separately.

## 4. Same Origin Does Not Mean Same Site, Same Host, or Same Cookies

Many design bugs come from conflating four different concepts:

- **Hostname:** the server name in a URL, such as `app.example.com`; matching hostnames alone is not enough for same origin if the scheme or port differs.
- **Origin:** the tuple of scheme, hostname, and port; used by SOP and many browser APIs.
- **Site:** in modern `SameSite` cookie contexts, typically based on scheme and *registrable domain* (according to the public suffix list). Subdomains like `app.example.com` and `api.example.com` are usually **same site but cross origin** when sharing a scheme.
- **Cookie scope:** depends on hostname/domain, path, cookie attributes, and browser policy; **port is not a cookie isolation boundary**. A host-only cookie on `app.example.com` may be sent to other ports on the same host if other conditions match.

| Address Pair | Same origin | Same site (schemeful) | Key Point to Remember |
| --- | --- | --- | --- |
| `https://app.example.com` and `https://app.example.com:8443` | No | Yes | Different ports mean different origins, but cookies are not split by port. |
| `https://app.example.com` and `https://api.example.com` | No | Yes | CORS may be needed for the frontend to read the API; `SameSite` does not separate these two origins. |
| `https://app.example.com` and `http://app.example.com` | No | No | Different schemes mean both cross-origin and cross-site in the schemeful SameSite model. |
| `https://app.example.com/a` and `https://app.example.com/b` | Yes | Yes | Different paths do not create a new origin; paths should also not be treated as security boundaries between apps sharing an origin. |

Important example: if you place two applications with different trust levels at `https://example.com/app-a` and `https://example.com/app-b`, they are **same origin**. A compromised script in App A can affect same-origin resources as permitted by the browser. For a real origin boundary, consider separating them onto distinct hostnames while designing cookies, sessions, and APIs accordingly.

### Special Origin Cases

Some documents do not have a standard HTTP(S) origin:

- `data:` URLs are usually assigned their own **opaque origin**, not automatically sharing the origin of the containing page. When represented as a string, an opaque origin typically appears as `"null"`; **do not put `Origin: null` on a trusted list just because it looks like a specific origin**.
- An iframe using `sandbox` **without** `allow-same-origin` can receive an opaque origin even if the loaded URL shares the parent's host.
- An `about:blank` page created by another page typically inherits the creating page's origin under appropriate conditions; the string `about:blank` alone is not enough to conclude.
- Blob URLs typically carry the origin of the environment that created them; behavior with opaque-origin sources has specific rules.
- `file:` origin handling depends on the browser and environment; do not rely on the assumption that all files in the same directory are same-origin.

Because of these exceptions, test in the target browser before relying on the origin behavior of non-HTTP(S) documents.

## 5. Reading and Sending HTTP Requests: How Does SOP Differ from CORS?

Consider an app at `https://app.example.com` calling an API at `https://api.example.com`:

```js
const response = await fetch('https://api.example.com/orders');
const orders = await response.json();
```

This is a **cross-origin fetch**. The browser can send the network request, but only lets the script read the response if the response satisfies CORS rules. For instance, when the API server permits the exact frontend origin:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Access-Control-Allow-Origin: https://app.example.com
Vary: Origin
```

`Access-Control-Allow-Origin` grants permission for **reading the response from the browser** to a specific origin; it does not verify which user is accessing it. The API must still check the session/token, permission to view orders, and data belonging to the corresponding user.

If the request needs cross-origin cookies/credentials, the frontend may need `credentials: 'include'`, while the server returns `Access-Control-Allow-Credentials: true` along with a specific allowed origin. `Access-Control-Allow-Origin: *` is invalid when sharing a credentialed response. Whether cookies are actually sent also depends on `SameSite`, `Secure`, cookie scope, and the browser's cookie policy.

### Preflight and Properly Understanding CORS Errors

Certain requests, such as a `POST` with `Content-Type: application/json` or custom headers, require the browser to send an `OPTIONS` **preflight** before sending the main request:

```http
OPTIONS /orders HTTP/1.1
Origin: https://app.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token
```

The server must respond allowing the origin, method, and headers if they are valid. When preflight fails, the browser does not send the main request in that CORS flow. However, **many simple requests do not need a preflight** and may already have been sent even if JavaScript is blocked from reading the result.

In particular, `fetch(url, { mode: 'no-cors' })` **is not a way to bypass SOP/CORS**: the script typically receives only an *opaque response* and cannot read the body, status, or headers normally. Configure CORS according to actual requirements rather than disabling controls arbitrarily.

## 6. Same Origin and DOM Access Between Iframes/Windows

Suppose the main page at `https://app.example.com` creates an iframe:

```html
<iframe id="details" src="https://app.example.com/order-details"></iframe>
```

The two pages are same-origin, so the parent's JavaScript can normally access the iframe's DOM:

```js
const iframe = document.querySelector('#details');

iframe.addEventListener('load', () => {
  const heading = iframe.contentDocument.querySelector('h1');
  console.log(heading?.textContent);
});
```

If you change `src` to `https://other.example.net/page`, accessing `contentDocument` or reading the DOM is normally blocked by SOP. The browser may still allow certain restricted operations on a cross-origin window, such as navigation under specific conditions; do not treat that as full DOM read access.

### Valid Cross-Origin Communication with `postMessage`

When two pages need to exchange data, use controlled messaging instead of trying to access a cross-origin DOM:

```js
// Parent page: https://app.example.com
const child = document.querySelector('#partner-frame').contentWindow;
child.postMessage({ type: 'PING' }, 'https://partner.example.net');

window.addEventListener('message', (event) => {
  if (event.origin !== 'https://partner.example.net') return;
  if (event.source !== child) return;
  if (typeof event.data !== 'object' || event.data === null) return;
  if (event.data.type !== 'PONG') return;

  console.log('Received reply from authorized partner');
});
```

The receiver must validate **`event.origin`, `event.source`, and payload structure** before processing data or performing sensitive actions. The sender should use an **exact `targetOrigin`**, avoiding `'*'` when the destination origin is known in advance. `postMessage` enables cross-origin communication; the application itself must decide which messages to trust.

### Iframe Sandbox as an Additional Isolation Layer

```html
<iframe
  src="https://widgets.example.net/preview"
  sandbox="allow-scripts"
  title="External content preview"></iframe>
```

Without `allow-same-origin`, content inside the iframe is assigned an opaque origin and restricted more tightly, even if the URL happens to match the parent page's origin. Evaluate sandbox permissions carefully. In particular, combining `allow-scripts` and `allow-same-origin` for content that is **truly same-origin** can severely weaken isolation, as the script can interfere with the sandbox state in some situations.

## 7. How Does Same Origin Relate to XSS, CSRF, and Clickjacking?

SOP is a foundational protection layer, but it **does not automatically stop all web application attacks**.

### XSS: Malicious Code Running Right Inside the Trusted Origin

When an application passes untrusted data into `innerHTML` or a dangerous script/HTML sink, malicious code can execute **within the application's own origin**. SOP cannot distinguish that malicious script from legitimate script based on origin alone, so an attacker can read accessible DOM data and make same-origin requests under current privileges.

```js
const userComment = new URLSearchParams(location.search).get('comment') ?? '';

// Safe when displaying plain text:
document.querySelector('#comment').textContent = userComment;

// Dangerous if userComment has not been processed as safe HTML:
// document.querySelector('#comment').innerHTML = userComment;
```

Reduce risk through context-aware escaping, safe DOM APIs, sanitization when HTML is genuinely needed, properly configured CSP, and **Trusted Types** in supporting browsers. Third-party scripts embedded directly into a page can also run with the privileges of the embedding document; loading a script file from a different-origin CDN **does not automatically sandbox it**.

### CSRF: Sending a Request Does Not Mean Reading the Response

A malicious page can cause the browser to send certain requests to an application where the user is logged in, accompanied by cookies under browser-permitted conditions. SOP may stop the malicious page from reading the response, which **does not prove that state-changing requests were prevented**.

Therefore, state-changing endpoints must check the session, per-resource authorization, an appropriate CSRF token, and potentially validate `Origin`/Fetch Metadata. `SameSite` cookies provide an additional mitigation layer, especially when distinguishing **cross site** from **cross origin**.

### Clickjacking: SOP Does Not Prevent All UI Embedding

SOP restricts scripts from other origins from reading an iframe's DOM, but a malicious page can embed a legitimate UI inside an iframe and overlay elements to trick user clicks. Sensitive pages that do not need to be embedded should apply anti-framing policies:

```http
Content-Security-Policy: frame-ancestors 'none'
X-Frame-Options: DENY
```

If the application needs to be embedded inside a partner portal, use an explicit origin list for `frame-ancestors` and test each allowed flow. `frame-src` controls **which iframes the current page may load**, unlike `frame-ancestors` which controls **who may embed the current page**.

## 8. Do Not Confuse Same-Origin with Cross-Origin Isolation

Beyond SOP, there are mechanisms addressing other goals:

| Mechanism | Question It Addresses | Notes |
| --- | --- | --- |
| **SOP** | May a script in this origin read/manipulate another origin's environment? | Default boundary; does not replace server-side authorization. |
| **CORS** | Does the server let another origin's script read the HTTP response? | Not authentication, authorization, or a complete anti-CSRF mechanism. |
| **CSP** | Which resources or behaviors may the page load/execute? | Reduces XSS surface, controls framing; requires realistic policy configuration. |
| **Trusted Types** | Are dangerous DOM sinks receiving data of an appropriate trusted type? | Supplemental layer for output handling; depends on browser support. |
| **COOP / COEP / CORP** | Are windows and resources safely isolated/shared across contexts? | Used for specific isolation requirements; can affect popups, logins, and third-party resources. |

`document.domain` was once used to relax certain DOM access restrictions between subdomains, but this mechanism is **deprecated** and is not a modern security design solution. For modern applications, use explicit origin boundaries along with CORS or `postMessage` when sharing is genuinely needed.

## 9. Practice: Verifying Same Origin Using Two Local Ports

You can spin up two independent test servers on your local machine serving two minimal pages at:

```text
Page A: http://localhost:3000
Page B: http://localhost:3001
```

Both URLs share the same scheme and hostname but have **different ports**, so they are cross-origin. The following tests should be run in an environment you control, and you may substitute any working pair of test ports.

### Step 1: Compare Origins

Open the DevTools Console on Page A and run:

```js
console.log(location.origin);
// http://localhost:3000

console.log(new URL('http://localhost:3001').origin === location.origin);
// false

console.log(new URL('/another-path', location.href).origin === location.origin);
// true
```

**Expected:** changing the path does not change the origin, whereas changing the port creates a new origin.

### Step 2: Observe DOM Restrictions

Create an iframe pointing to Page B inside Page A:

```html
<iframe id="other" src="http://localhost:3001" title="Test Page B"></iframe>
```

After the iframe finishes loading, attempt to read its DOM:

```js
const frame = document.querySelector('#other');

try {
  console.log(frame.contentWindow.document.body.textContent);
} catch (error) {
  console.log(error.name, error.message);
}
```

**Expected:** the browser denies cross-origin DOM access (typically `SecurityError`). If you change the iframe to a same-origin URL on port `3000`, reading the DOM is normally allowed unless additional sandboxing or restrictive policies apply.

### Step 3: Observe CORS and Network

From Page A's Console, try:

```js
fetch('http://localhost:3001/data')
  .then((response) => response.text())
  .then(console.log)
  .catch((error) => console.error('Failed to read response:', error));
```

If Server B has a `/data` endpoint that does **not** return CORS for Origin A, JavaScript will not be able to read the response. Open **Network** to see whether the request was sent, and **Console** to see the CORS error. Then configure Server B to allow Origin A specifically via `Access-Control-Allow-Origin: http://localhost:3000`, and retry. Now the response can be read if the request meets all CORS conditions.

**Do not misinterpret the result:** JavaScript failing to read the response does not mean Server B never received the request. And enabling CORS does not prove the API properly authenticates/authorizes requests.

### Step 4: Observe Storage Scope

On Page A, run:

```js
localStorage.setItem('origin-demo', 'value-from-3000');
console.log(localStorage.getItem('origin-demo'));
// value-from-3000
```

Open Page B and read the same key. In a normal test environment, Page B **cannot** read the value stored at origin `3000`, because `localStorage` has an origin boundary. Cookies behave differently: **port is not a cookie isolation component**, so check cookie attributes specifically and avoid extrapolating from `localStorage` results.

### Step 5: Record Evidence

Record the actual URLs and ports, Console output, CORS headers on the response, requests in Network, and server-side data state (if a mutating operation occurred). At minimum, you should be able to prove three things: **different port means different origin; SOP blocks unauthorized DOM/response reads; CORS allows conditional reading but does not grant business authorization**.

## 10. Checklist When Designing Multi-Origin Applications

1. **Inventory origins** for frontend, API, login provider, iframes, and third-party resources; determine which component may read which data.
2. **Separate components with different trust levels** onto distinct origins when appropriate; do not expect paths or ports to isolate cookies like origin isolation does.
3. **Restrict CORS** to only the origins, methods, and headers genuinely needed; return `Vary: Origin` when responses depend on `Origin`; do not reflect origins arbitrarily.
4. **Verify authentication and authorization on the server** for every endpoint; add anti-CSRF mechanisms for state-changing actions.
5. **Protect JavaScript running in trusted origins:** use safe DOM APIs, manage third-party scripts, and apply appropriate CSP and Trusted Types.
6. **Control messaging and embedding:** validate `postMessage` and use `frame-ancestors`/sandbox purposefully.
7. **Verify with actual behavior:** inspect Network, Console, cookie policies, data read ability, and server-side state changes.

## 11. Knowledge Self-Check

1. Why is `https://shop.example.com:443/cart` same-origin with `https://shop.example.com/checkout`, whereas `https://shop.example.com:8443` is cross-origin?
2. How can `https://app.example.com` and `https://api.example.com` be same-site yet cross-origin? How does that affect CORS and `SameSite`?
3. If a cross-origin `fetch` reports a CORS error, can we conclude the server has not received the request? Why?
4. Why is a malicious script running via an XSS bug inside `app.example.com` still dangerous even with SOP enabled?
5. When passing data between a partner iframe and the main page, which API should be used, and which properties must be verified?
6. Is an iframe pointing to a same-origin URL as its parent, but with `sandbox` and no `allow-same-origin`, still considered same-origin for normal DOM privileges?

**Completion criteria:** the learner can classify pairs of URLs as same origin/cross origin; accurately explain DOM, storage, and `fetch` boundaries; distinguish origin from site and cookies; and confirm outcomes in the browser rather than guessing from domain names or HTTP status alone.
