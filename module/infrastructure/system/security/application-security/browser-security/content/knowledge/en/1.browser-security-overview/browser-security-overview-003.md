# How Do Browsers and Servers Differ?

In a web application, the **browser** and the **server** both participate in handling user requests, yet they have **different execution locations, privileges, data access, and security responsibilities**. The browser runs on the user's device, renders the interface, and executes client-side code. The server receives requests, runs business logic, accesses data, and decides whether an action is permitted.

This is foundational material in **The Big Picture** chapter of the **Browser Security** module (`SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY`). Distinguishing the two environments helps explain why browsers need **Same-Origin Policy (SOP)** and **CORS**, which rules govern cookie transmission, and why defenses for **XSS, CSRF, clickjacking, CSP, Trusted Types, and security headers** require coordination between client and server.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Describe the roles of the browser and server during a page load and an API call.
2. Explain why JavaScript code in the browser does not have the same privileges as code running on the server.
3. Distinguish **origin**, **site**, cookies, and login sessions on both sides.
4. Explain which side **configures** and which side **enforces** SOP, CORS, CSP, and key security headers.
5. Place XSS, CSRF, and clickjacking defenses appropriately in the browser, on the server, or both.
6. Use DevTools to demonstrate that a request can reach the server even when the browser blocks reading the response due to CORS.

## 2. Looking From an Actual Request

When a user opens `https://shop.example.com/orders`, the browser typically performs the following steps:

1. Resolves the domain name, establishes a secure connection, and sends an **HTTP request** to the host serving the application.
2. The server, reverse proxy, or CDN returns an **HTTP response** containing status, headers, and HTML/resource content.
3. The browser parses HTML/CSS, loads required resources, renders the interface, and executes permitted JavaScript.
4. When the user interacts, JavaScript may call an API to fetch or update data. The server authenticates, checks authorization, performs business logic, and returns a response.
5. The browser continues applying safety rules before allowing JavaScript code to read the response or interact with the DOM, cookies, and resources.

```mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant S as Web server
    participant A as API / business logic
    participant D as Database
    U->>B: Open /orders
    B->>S: GET /orders
    S-->>B: HTML + security headers
    B->>B: Render HTML; apply CSP and browser policies
    U->>B: Choose to view orders
    B->>A: GET /api/orders + valid cookie (if present)
    A->>A: Authenticate + check authorization
    A->>D: Read permitted orders
    D-->>A: Data
    A-->>B: JSON + HTTP headers
    B->>B: Check permission to read response per origin/CORS
    B-->>U: Display result
```

The diagram shows logical responsibilities. In real deployments, **the web server and API may be the same program**, multiple separate services, or run behind a CDN/reverse proxy. The browser remains the user-side environment, while business decisions must be protected on the server.

### Quick Comparison

| Aspect | Browser (client) | Server (backend) |
| --- | --- | --- |
| Where it runs | User's device, inside the browser environment | Server, container, cloud service, or backend runtime |
| Primary goal | Render UI, handle interactions, call APIs | Run business logic, store/retrieve data, enforce access control |
| Typical code | Built JavaScript/TypeScript, HTML, CSS, Web APIs | Java, Node.js, Go, Python, C#, SQL, and related services |
| Accessible data | DOM, public data or data granted to the session, certain storage/cookies per policy | Authorized data from databases, service memory, secrets, and internal infrastructure |
| User tampering capability | Can inspect and modify client code, alter the DOM, forge arbitrary requests | Remote users cannot by default modify server code; servers can still be attacked |
| Cross-origin data reading rules | Constrained by browser SOP/CORS and related policies | Server-side HTTP clients are not bound by browser SOP/CORS; still subject to DNS, network, firewalls, and internal policies |
| Authentication/authorization | Can display login state and hide/show buttons by role | **Must** verify identity and permissions for every sensitive operation |
| Cookie handling | Stores and automatically attaches cookies when attributes/policies match; restricts JavaScript via `HttpOnly` | Issues `Set-Cookie`, validates sent session/tokens, revokes/rotates sessions when needed |
| Safety controls | Enforces SOP, CSP, framing policy, cookie policies, HTTPS warnings | Designs authorization, validation, CSRF defense, emits security headers, protects data |

Most importantly: **browser-side code is not a trusted boundary for protecting data or business privileges**. Users or HTTP tools can send requests without using the UI you built.

## 3. Why Do Browser and Server Have Different Trust Levels?

A UI might hide a "Delete account" button from unauthenticated users:

```js
// Client: controls UI experience only.
if (currentUser?.canDeleteAccount) {
  deleteButton.hidden = false;
}
```

That condition helps usability, yet **does not stop** someone from manually crafting a `DELETE /api/account` request from DevTools or an HTTP client. The server must check permissions based on **trusted identity and data on the server**, for example:

```js
// Server-side pseudocode: re-check permissions where the action executes.
const user = await authenticate(request);
if (!user || !user.permissions.includes('account:delete')) {
  return respond(403, { error: 'Forbidden' });
}
await deleteAccountOwnedBy(user.id, request.params.accountId);
```

This example illustrates the principle only. A real application must also handle resource ownership, request validity, CSRF (if cookie-authenticated), logging, and error cases.

### What Data Should Not Be Placed in the Browser?

Do not send down to the client secrets that are unnecessary for functionality, such as database passwords, JWT signing keys, private API keys, or other users' information that the current session is not authorized to view. JavaScript code, source maps, data embedded in HTML, API responses, and many client-side storage values can all be inspected or modified by the user.

Even when a value cannot be read by JavaScript due to `HttpOnly`, the user who owns the browser still controls their device and session. `HttpOnly` is a barrier against one class of script access, **not a way to keep server secrets hidden from the user themselves**.

### The Browser Is Responsible for Protecting Users Across Different Web Sources

A browser can simultaneously open a bank, social media, and an unfamiliar website. It must prevent scripts from the unfamiliar website from reading the bank's DOM, storage, or private responses. That is the goal of the **Same-Origin Policy** and isolation mechanisms. The server does not operate inside a browser safety box; if the server proactively sends HTTP requests to other addresses, the server application itself must control those destinations and access rights.

## 4. Origin, Site, and Cookies: Where Do the Boundaries Lie?

### 4.1. What Is an Origin?

An **origin** consists of **scheme + host + port**. For example:

```text
https://app.example.com:443/profile
  │      │               │
  │      │               └── Port 443 (HTTPS default)
  │      └────────────────── Host app.example.com
  └───────────────────────── Scheme https

Origin = https://app.example.com
```

The path `/profile` does not change the origin. A **site** under *schemeful same-site* rules typically combines the scheme with the *registrable domain* (determined via the Public Suffix List). Therefore **same-site addresses can still be cross-origin**.

Suppose the main page is at `https://app.example.com`:

| Address | Same origin? | Same site? | Explanation |
| --- | :---: | :---: | --- |
| `https://app.example.com/profile` | Yes | Yes | Differs only in path |
| `https://api.example.com/data` | No | Yes | Different subdomain, same scheme and registrable domain |
| `https://app.example.com:8443` | No | Yes | Different port |
| `http://app.example.com` | No | No | Different scheme; modern site definitions consider scheme |
| `https://another.example.net` | No | No | Different registrable domain |

These are ordinary HTTPS/HTTP URLs; `file:`, sandboxed iframes, and documents with an *opaque origin* follow special rules. In the browser, you can check the current origin via `location.origin`.

### 4.2. What Does the Browser Do With Same-Origin Policy?

**SOP** restricts JavaScript from one origin from reading or modifying private content of another origin. For instance, `https://evil.example.net` cannot freely read the DOM inside an iframe of `https://bank.example.com` or read the bank's API responses without an appropriate allowance mechanism.

SOP **does not unconditionally block all cross-origin requests**. A page can navigate, load certain types of resources, embed images, and send many kinds of requests. The distinction between **sending a request** and **reading a response** explains why SOP/CORS alone is not enough to prevent CSRF.

### 4.3. Who Is Responsible for Cookies?

The server may return:

```http
HTTP/1.1 200 OK
Set-Cookie: __Host-session=opaque-session-id; Path=/; Secure; HttpOnly; SameSite=Lax
Content-Type: application/json
```

The browser receives the cookie and decides when to store and resend it according to `Domain`/host, `Path`, `Secure`, `SameSite`, and its own policies. The server receives the cookie value in requests, looks up the session, and decides whether the session is valid, unexpired, and authorized to act.

| Attribute | Enforced by browser | Server must care about |
| --- | --- | --- |
| `Secure` | Restricts sending to secure connections | Deploy HTTPS, configure cookies for production environments |
| `HttpOnly` | Prevents JavaScript from accessing the cookie via `document.cookie` | Must still prevent XSS because malicious scripts can trigger actions with the active session |
| `SameSite=Lax/Strict/None` | Adjusts cookie sending by same-site/cross-site context | Choose per product flow; do not treat as a complete replacement for CSRF defense |
| `Path` and `Domain` | Limits cookie sending scope | Do not treat `Path` as an authorization boundary between applications |
| `__Host-` | On supporting browsers, requires `Secure`, `Path=/`, and no `Domain` | Creates a host-only cookie with settings that reduce accidental sharing risks |

In the example above, `opaque-session-id` must be a sufficiently unpredictable session value; never use sequential user IDs directly. The server manages sessions securely, revokes them on logout, and considers rotating them after critical authentication events.

**Two misconceptions to avoid:**

- Cookies do not strictly follow origin boundaries the way the DOM or `localStorage` does. Two different origins can receive the same cookie depending on domain, path, and browser policy configuration.
- `SameSite` compares **sites**, whereas CORS and SOP primarily compare **origins**. `https://app.example.com` and `https://api.example.com` may be same-site yet still require CORS when JavaScript in the app wants to read API responses.

## 5. How Does Browser `fetch()` Differ From Server `fetch()`?

Take a frontend at `https://app.example.com` and an API at `https://api.example.com`.

### 5.1. Calling an API From JavaScript in the Browser

```js
const response = await fetch('https://api.example.com/orders');
const orders = await response.json();
```

Two different hosts produce two different origins. The browser applies **CORS** to the script's attempt to read the response. The API needs to return headers allowing that origin, such as:

```http
Access-Control-Allow-Origin: https://app.example.com
Vary: Origin
```

For simple CORS requests, the actual request may have already reached the API before the browser notices the response lacks an allowing header and refuses to pass the body to JavaScript. Requests using methods/headers outside the directly allowed group generally require an **`OPTIONS` preflight** request first.

If the API requires cookie authentication on cross-origin requests, client code may need:

```js
const response = await fetch('https://api.example.com/me', {
  credentials: 'include',
});
```

When using credentials, the API must configure `Access-Control-Allow-Credentials: true` and `Access-Control-Allow-Origin` with a **specific origin**; do not use `*` to let JavaScript read credentialed responses. Cookies are still sent only when cookie rules and browser policies are met. Depending on the browser and context, third-party cookie blocking policies may also affect delivery.

### 5.2. Calling an API From the Server

A Node.js backend might call:

```js
// Example running on Node.js 18+ (has fetch).
const response = await fetch('https://api.example.com/orders', {
  headers: { Authorization: `Bearer ${serviceToken}` },
});
const orders = await response.json();
```

Typical server-side HTTP clients are **not constrained by browser SOP/CORS**. They can read the response even when the API does not send `Access-Control-Allow-Origin`, provided the network and destination server allow the connection and valid authorization is present.

However, the server must manage **service authentication**, timeouts, rate limits, TLS verification, and protection against **SSRF** (*Server-Side Request Forgery*). Never build a proxy that accepts an arbitrary URL from a client and fetches it, as that can open access to metadata services or the server's internal network.

### 5.3. Distinguishing Common Cases

| Case | Does browser apply SOP/CORS? | Does the API server still need permission checks? |
| --- | --- | --- |
| Same-origin `fetch('/api/orders')` | No CORS needed | **Yes** |
| Browser `fetch('https://api.example.com/orders')` | Yes, when reading cross-origin responses | **Yes** |
| Browser submitting an HTML form to another origin | Browser policies have various limits; CORS cannot be treated as a barrier blocking all request submission | **Yes**, with CSRF defense where appropriate |
| Backend calling API from backend | HTTP client is not subject to browser SOP/CORS | **Yes** |
| `curl` or HTTP tool calling API | Not subject to browser SOP/CORS | **Yes** |

**CORS is not an authentication/authorization mechanism.** Allowing an origin to read a response does not mean users of that origin may view every account's data. Conversely, blocking CORS does not mean an endpoint is protected from `curl` or other clients.

## 6. Defense Mechanisms: Who Does Which Part?

The browser is where many web-origin protection rules are **enforced**; the server is where **policies are emitted and business logic is controlled**. Some mechanisms require both sides to cooperate.

| Threat or mechanism | Browser's role | Server and application's role |
| --- | --- | --- |
| **XSS** — malicious code injected into a page | Executes or blocks scripts depending on DOM sinks, CSP, Trusted Types, and context | Context-aware output escaping, HTML sanitization if needed, avoiding generating scripts from user data, configuring CSP |
| **CSRF** — unintended state-changing requests | Sends cookies per cookie policy; can restrict via `SameSite` | Validates CSRF tokens or equivalent, `Origin`/Fetch Metadata when appropriate; forbids state changes via GET |
| **Clickjacking** — real UI embedded inside a deceptive page | Blocks embedding when framing policy forbids it | Returns appropriate CSP `frame-ancestors` or `X-Frame-Options` |
| **CORS** | Checks request/response before letting JavaScript read | Specifies allowed origins, methods, headers, and credentials mode |
| **Trusted Types** | On supporting browsers, restricts certain DOM sinks from receiving dangerous strings | Uses properly designed and audited Trusted Types policies; does not replace sanitizing/escaping |
| **HTTPS/HSTS** | Checks TLS, warns on connections, and enforces received HSTS | Serves properly configured HTTPS, sends HSTS when appropriate |
| **Resource authorization** | May hide/show UI based on permissions advertised by API | **Mandatorily** verifies actual permissions on every request and every resource |

### 6.1. XSS — Both Browser and Server Have Work to Do

Suppose the frontend puts untrusted query data directly into HTML:

```js
const keyword = new URLSearchParams(location.search).get('q') ?? '';

// Unsafe: input string is parsed as HTML.
document.querySelector('#keyword').innerHTML = keyword;

// Appropriate if you only want to display plain text:
document.querySelector('#keyword').textContent = keyword;
```

The browser can execute content as HTML/JavaScript if the application places data into a dangerous sink. The server may have returned HTML containing unescaped values, or the bug may happen entirely in the client-side DOM. The fix depends on the exact **output context**. When user-provided HTML must be displayed, a proper, securely maintained sanitizer must be used.

Servers typically emit the **Content Security Policy (CSP)** header, while the browser enforces the policy:

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'
```

This is a **policy example**, not a copy-paste config for every app: inline scripts on the page will be blocked by `script-src 'self'` unless an appropriate mechanism such as nonces/hashes is used. In production code, you can use a random per-response CSP nonce, check impacts on scripts/frameworks, and roll out gradually with `Content-Security-Policy-Report-Only`.

**Trusted Types** adds a control layer for certain DOM sinks like `innerHTML`, when the browser supports it and the application enables enforcement via CSP (e.g., `require-trusted-types-for 'script'`). Trusted Types does not automatically clean malicious HTML; the application must still write policies that transform input safely.

### 6.2. CSRF — The Browser May Send Cookies; the Server Must Confirm Intent

If a user is logged in with a session cookie, another site can try to make the browser send a request to the application. The browser preventing that site from reading the response **does not guarantee** the data-modifying request was not processed.

The server must protect sensitive actions: use CSRF tokens or an architecture-appropriate equivalent; verify `Origin` and/or Fetch Metadata where appropriate; configure `SameSite` on cookies; and do not perform state changes with `GET`. `Origin` is useful in browser contexts but is not trustworthy identity proof across all HTTP clients.

**CORS does not replace CSRF defense.** This also matters in multi-subdomain systems: two subdomains can be *same-site* yet *cross-origin*, so `SameSite` alone does not prove an action came from the authorized application.

### 6.3. Clickjacking — Server States Who May Embed; Browser Enforces

If a checkout page must not be embedded inside an iframe, the server can return:

```http
Content-Security-Policy: frame-ancestors 'none'
X-Frame-Options: DENY
```

The browser obeys the policy and refuses to embed the document in prohibited contexts. `frame-ancestors` is sent as an **HTTP response header**; it does not work when placed only in a `<meta>` tag. If the real product needs an iframe from a partner, configure an allowlist for that specific partner instead of blocking all embedding.

### 6.4. Other Security Headers

| HTTP response header | Meaning on the browser side | What to consider when configuring on server |
| --- | --- | --- |
| `X-Content-Type-Options: nosniff` | Restricts risky MIME sniffing in certain contexts | Must still return accurate `Content-Type` |
| `Strict-Transport-Security` | Remembers requirement to use HTTPS for the host during policy max-age | Configure only over HTTPS; evaluate `includeSubDomains` carefully |
| `Referrer-Policy` | Limits URL/referrer sent during navigation or resource loads | Choose privacy level compatible with analytics/links |
| `Permissions-Policy` | Restricts document/iframe features such as camera or microphone | Audit which features the application actually uses |
| `Cross-Origin-Opener-Policy` (COOP) | Regulates relationships between browsing contexts | Test popups, federated logins, and integrations |
| `Cross-Origin-Embedder-Policy` (COEP) | Requires embedded resources to satisfy matching policies | Test CDNs and third-party assets |
| `Cross-Origin-Resource-Policy` (CORP) | Resource owner restricts resource embedding under certain request modes | Do not use instead of CORS when JavaScript needs to read data |

COOP and COEP can work together to establish **cross-origin isolation** for web features requiring high isolation. The server must understand impacts on embedded resources; the browser is where that control is enforced.

## 7. Does Server-Side Rendering Erase the Boundary?

No. How a UI is rendered changes where HTML is generated, not the client/server boundary:

| Architecture | What does the browser receive? | What does the server handle? | Core security point |
| --- | --- | --- | --- |
| **SSR** (*Server-Side Rendering*) | Server-built HTML, optionally with JavaScript for interactivity | Generates HTML, can read server data before returning response | Context-aware HTML escaping; do not accidentally embed secrets into HTML/initial state |
| **CSR/SPA** (*Client-Side Rendering*) | Initial HTML and JavaScript bundle; client calls APIs and builds UI | APIs, authentication, business logic, storage | Authorization at the API; preventing DOM XSS |
| **Hybrid** | Mix of pre-rendered HTML and dynamic interactive parts | Renders certain parts and serves APIs | Keep data/privilege boundaries accurate on each side |

A component may be rendered on the server and then *hydrated* in the browser. Do not infer that "code runs on the server in one step" means every value emitted by the component is secret: HTML or serialized data sent down to the browser can be inspected.

## 8. Hands-On: Same API, Blocked for Browser by CORS Yet Readable by Server

This lab uses **Node.js 18 or later**, with no external libraries required. Two programs operate on two origins:

- `http://localhost:3000`: web application, serving HTML and a server endpoint `/proxy`.
- `http://localhost:3001`: API returning JSON, initially **without** CORS headers.

Because **port is part of an origin**, `localhost:3000` and `localhost:3001` are cross-origin despite being on the same machine.

### Step 1 — Create the API

Create `api.mjs` in a separate test directory:

```js
import { createServer } from 'node:http';

const allowCors = false; // Change to true for the next test.

createServer((req, res) => {
  console.log('[API]', req.method, req.url, 'Origin:', req.headers.origin);
  if (req.url !== '/data') {
    res.writeHead(404).end('Not found');
    return;
  }

  if (allowCors) {
    res.setHeader('Access-Control-Allow-Origin', 'http://localhost:3000');
  }
  res.setHeader('Content-Type', 'application/json; charset=utf-8');
  res.end(JSON.stringify({ source: 'API port 3001', message: 'Data returned' }));
}).listen(3001, () => console.log('API: http://localhost:3001'));
```

### Step 2 — Create the Web Application and Server-Side Call Path

Create `app.mjs` in the same directory:

```js
import { createServer } from 'node:http';

createServer(async (req, res) => {
  if (req.url === '/proxy') {
    // Fixed target URL solely to demonstrate the difference between server and browser.
    try {
      const apiResponse = await fetch('http://localhost:3001/data');
      const payload = await apiResponse.text();
      res.writeHead(apiResponse.status, {
        'Content-Type': 'application/json; charset=utf-8',
      });
      res.end(payload);
    } catch {
      res.writeHead(502, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify({ error: 'API unavailable' }));
    }
    return;
  }

  res.setHeader('Content-Type', 'text/html; charset=utf-8');
  res.end(`<!doctype html>
    <html lang="vi">
      <head><meta charset="utf-8"><title>Browser vs Server</title></head>
      <body>
        <h1>Browser và server gọi cùng một API</h1>
        <pre id="results">Đang kiểm tra...</pre>
        <script>
          async function check(label, url) {
            try {
              const response = await fetch(url);
              const data = await response.json();
              return label + ': ' + JSON.stringify(data);
            } catch (error) {
              return label + ': lỗi ' + error.message;
            }
          }
          Promise.all([
            check('Browser → API 3001', 'http://localhost:3001/data'),
            check('Browser → app 3000 → API 3001', '/proxy'),
          ]).then(lines => {
            document.getElementById('results').textContent = lines.join('\\n');
          });
        </script>
      </body>
    </html>`);
}).listen(3000, () => console.log('App: http://localhost:3000'));
```

The `app.mjs` code uses a template string in Node.js to generate HTML. The `<script>` block inside the HTML **will run in the browser after receiving the response**, whereas `fetch()` in the `/proxy` branch **runs on the Node.js server**. That is the exact difference to observe.

### Step 3 — Run and Observe Results

Open two terminals in the newly created directory:

```bash
node api.mjs
```

```bash
node app.mjs
```

Open `http://localhost:3000`, then press **F12 → Console and Network**:

| Call flow | Result when `allowCors = false` | Cause |
| --- | --- | --- |
| Browser calls `http://localhost:3001/data` directly | JavaScript receives CORS/Failed to fetch error | Browser cannot read cross-origin response because the API does not allow it |
| Browser calls `/proxy` on `localhost:3000`; Node server calls API `3001` | JavaScript displays JSON | Browser reads **same-origin** response from `3000`; Node server reads API `3001` without browser CORS restrictions |

In the API terminal, you will see requests arriving at `/data` for both flows. Requests sent directly by the browser typically carry `Origin: http://localhost:3000`; requests sent by Node's `fetch()` do not necessarily include that header. **Do not use the absence of `Origin` as proof that a request is safe or authenticated.**

### Step 4 — Enable CORS and Retry

Change `allowCors` in `api.mjs` to `true`, restart the API, and reload the page. Now both flows can read JSON. In Network, select the request to `localhost:3001/data` to see:

```http
Origin: http://localhost:3000
```

in **Request Headers** and:

```http
Access-Control-Allow-Origin: http://localhost:3000
```

in **Response Headers**. This is evidence that the API declared read permission for a specific origin, and the browser enforced that permission.

### Step 5 — Verify With an HTTP Client Outside the Browser

Keep `allowCors = false` and test directly from the terminal:

```powershell
Invoke-RestMethod http://localhost:3001/data
```

If using another operating system, you can run `curl http://localhost:3001/data`. The HTTP tool reads the JSON even though the API sends no CORS header. This demonstrates that **CORS is a protection mechanism for browser contexts**, not a mandatory barrier across HTTP in general.

> **Practice limit:** the `/proxy` endpoint here calls only a **fixed** API URL for demonstration. In a real product, a proxy must have authentication, authorization, destination URL controls, timeouts, rate limits, and error handling. Do not turn the example into an open proxy accepting arbitrary URLs from users.

## 9. Checking Understanding Through Scenarios

### Scenario A — “The client hid the button, so the endpoint is safe”

An application only shows the "Lock account" button to administrators. A regular user manually sends a request to the account-locking endpoint.

**Analysis:** Hiding a button is browser UX. The server must check the caller's administrative permissions on the endpoint and target resource. If the endpoint still processes it, that is an authorization flaw regardless of whether the UI hid the button.

### Scenario B — “The API reported a CORS error, yet the order was recorded”

The browser shows a CORS error after a `POST` request. The server still recorded a new order.

**Analysis:** Depending on the request type and preflight, the main request may have already been sent and processed. The browser refusing to expose the response does not mean the server rolled back the action. API design requires server-side CSRF checks, idempotency, and authentication/authorization; do not use a CORS error as confirmation that a transaction did not occur.

### Scenario C — “Same website means CORS is not needed”

The frontend is at `https://app.example.com`, and the API is at `https://api.example.com`.

**Analysis:** Two addresses can be *same-site* yet *cross-origin*. Browser `fetch()` needs CORS to read responses, whereas `SameSite` cookies rely on *site* rules and other cookie conditions.

### Scenario D — “`HttpOnly` cookies solve XSS”

A website sets an `HttpOnly` session cookie yet still uses `innerHTML` with raw user data.

**Analysis:** `HttpOnly` prevents scripts from reading the cookie directly, but malicious scripts running in the page can still read DOM data and send browser-permitted requests. You must fix the XSS root cause, use safe DOM APIs, apply context-aware escaping/sanitization, and add appropriate CSP/Trusted Types.

### Scenario E — “Enabling CSP on the server is enough”

The server emits CSP, yet developers still construct HTML from untrusted data, omit API permission checks, and allow every origin via CORS.

**Analysis:** CSP is a browser-enforced policy that helps mitigate certain code and resource risks; it does not replace validation, authorization, or proper CORS design. Effective security places controls at the **right boundaries**.

## 10. Checklist Before Taking a Web Feature to Production

1. **Classify data:** which data truly needs to go to the browser, and which must stay exclusively on the server?
2. **Protect APIs:** authentication, per-request/per-resource authorization, input validation, error handling, and appropriate rate limiting.
3. **Analyze origin/site:** are frontend, API, iframes, and CDNs same-origin or same-site? Are CORS, credentialed requests, or cross-site cookies needed?
4. **Protect sessions:** HTTPS, cookie attributes, CSRF defense, logout/expiration flows, and never relying on UI visibility.
5. **Prevent injection:** use `textContent`/safe template encoding; sanitize HTML intentionally; test CSP and Trusted Types against target browsers.
6. **Prevent UI redress:** `frame-ancestors`/framing policy aligned with requirements; test whether sensitive pages can be embedded unauthorizedly.
7. **Verify behavior:** in DevTools observe `Origin`, cookies, CORS response headers, CSP violations, and real requests/responses; on the backend inspect logs and authorization decisions.

## 11. Self-Assessment Questions

**1.** Both browsers and servers can run JavaScript. Why can `fetch()` in the two environments produce different outcomes when calling the same API without CORS headers?

**Suggested answer:** JavaScript in the browser is constrained by SOP/CORS when reading cross-origin responses. Node.js or typical server HTTP clients are not subject to browser security policies, though they must still be permitted by the network and destination server.

**2.** Why might `https://app.example.com` and `https://api.example.com` require CORS even though `SameSite` cookies treat them as same-site?

**Suggested answer:** SOP/CORS evaluates origin (scheme, host, port); `SameSite` evaluates schemeful site (scheme and registrable domain). The two concepts solve different problems.

**3.** If a user edits client code to enable an admin button, what control must actually stop them from exercising admin privileges?

**Suggested answer:** The server must authenticate the caller and verify permissions for the operation/resource, regardless of what the client renders.

**4.** The server sends `Content-Security-Policy: frame-ancestors 'none'`. Which side decides the policy value, and which side blocks the page from being embedded?

**Suggested answer:** The server chooses and emits the policy via an HTTP response header; the browser checks and refuses prohibited embedding.

**5.** Why can an API without `Access-Control-Allow-Origin` still be vulnerable to CSRF?

**Suggested answer:** Some requests can still reach and be processed by the server. CORS mainly governs whether JavaScript on another origin may read the response; CSRF requires server-side defenses and appropriate cookie policies.

## References

- MDN — [Client-side web APIs](https://developer.mozilla.org/en-US/docs/Learn_web_development/Extensions/Client-side_APIs/Introduction), [Overview of HTTP](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Overview).
- MDN — [Same-origin policy](https://developer.mozilla.org/en-US/docs/Web/Security/Same-origin_policy), [Cross-Origin Resource Sharing (CORS)](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS).
- MDN — [Using HTTP cookies](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Cookies), [Content Security Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/CSP), [Trusted Types API](https://developer.mozilla.org/en-US/docs/Web/API/Trusted_Types_API).
- OWASP Cheat Sheet Series — [Cross Site Scripting Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html), [Cross-Site Request Forgery Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Request_Forgery_Prevention_Cheat_Sheet.html), [Clickjacking Defense](https://cheatsheetseries.owasp.org/cheatsheets/Clickjacking_Defense_Cheat_Sheet.html).
