# Cross-Origin

> **Chapter:** Origin  
> **Module:** SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY — Application Security / Browser Security

A modern web application rarely calls just a single server. A page at `https://app.example.com` might need data from `https://api.example.com`, log in via an identity provider, display images from a CDN, and receive messages from a payment iframe. Those components may be related at the business level, but they **do not automatically belong to the same origin**. The browser uses origin boundaries to decide whether a document or script may read or interact with another resource.

This lesson explains **cross-origin** from the origin model to real HTTP behavior: **Same-Origin Policy (SOP)**, **Cross-Origin Resource Sharing (CORS)**, cookies/credentials, iframes, `postMessage`, resource isolation mechanisms, and their limitations. The ultimate goal is knowing how to design cross-origin communication while still defending against **XSS, CSRF, and clickjacking**, instead of merely tweaking headers until browser errors disappear.

## 1. What Is Cross-Origin?

The **origin** of an HTTP(S) URL is the tuple:

\[
\text{origin} = (\text{scheme},\ \text{host},\ \text{port})
\]

Two addresses are **same-origin** when all three components are equivalent. If at least one component differs, they are **cross-origin**. The path, query, and fragment do not belong to the tuple defining an origin.

Taking the current page's origin as `https://app.example.com` (HTTPS uses default port 443):

| Target Resource | Origin Relationship | Reason |
| --- | --- | --- |
| `https://app.example.com/account` | Same-origin | Differs only in path |
| `https://app.example.com:443/api` | Same-origin | Port 443 is the default for HTTPS |
| `https://app.example.com:8443/api` | Cross-origin | Different port |
| `http://app.example.com` | Cross-origin | Different scheme (`http` vs. `https`) |
| `https://api.example.com` | Cross-origin | Different host/subdomain |
| `https://example.com` | Cross-origin | Different host despite sharing the registrable domain |
| `https://other.example.net` | Cross-origin | Different host |

In JavaScript, you can check the page's origin:

```js
console.log(window.location.origin);
// Example: "https://app.example.com"
```

Some URLs do not have a standard origin: `data:` documents typically have an **opaque origin**; an iframe using `sandbox` without `allow-same-origin` can also be placed in an opaque origin. Origin-inheritance cases such as `about:blank` or `blob:` follow specific rules depending on how the document/resource was created. Therefore, never deduce the origin of every URL merely by slicing the string at `/`.

**Key takeaway:** `app.example.com` and `api.example.com` are **cross-origin** even when both are operated by the same company.

## 2. Cross-Origin Differs from Cross-Site

In many modern web policies, a **site** is typically based on **scheme** and **registrable domain** (determined according to the *Public Suffix List*). For `https://app.example.com` and `https://api.example.com`, the two pages are typically **same-site** yet **cross-origin**.

| Two Addresses | Same-origin? | Same-site under schemeful site rules? |
| --- | --- | --- |
| `https://app.example.com` and `https://app.example.com/profile` | Yes | Yes |
| `https://app.example.com` and `https://api.example.com` | No | Yes |
| `https://app.example.com` and `http://api.example.com` | No | No, due to different scheme |
| `https://app.example.com` and `https://evil.example.net` | No | No |

This difference directly affects security:

- **SOP and CORS** use the **origin** boundary.
- **`SameSite`** cookies focus more on the **site** boundary and request context.
- A cookie's **`Domain`** policy determines which hosts receive the cookie; it does not make those hosts same-origin.
- A subdomain controlled by a third party can still be **same-site** with the main site. Therefore, `SameSite` is **not** a reliable isolation mechanism between subdomains of the same site.

Do not simply take the "last two labels" of a hostname to guess the registrable domain: `co.uk` and entries in the Public Suffix List break that approach.

## 3. Why Does the Browser Need an Origin Boundary?

Suppose a user is logged into a bank at `https://bank.example` while also opening an untrusted website at `https://news.example.net`. If the second website's JavaScript could freely read the banking session's DOM or responses, any open page could become a tool for exfiltrating confidential data.

The **Same-Origin Policy (SOP)** places restrictions primarily on the ability to **read and manipulate documents/data** across origins inside the browser. SOP does not promise to block every request or every way of embedding cross-origin content.

```mermaid
flowchart LR
    P["Page https://news.example.net"] -->|"Cross-origin fetch"| B["Browser enforces SOP / CORS"]
    B -->|"HTTP request may be sent"| A["API https://bank.example"]
    A -->|"HTTP response"| B
    B -->|"Response exposed only if policy allows"| P
    N["Non-browser HTTP client"] -->|"Direct request: not subject to SOP / CORS"| A
```

Cross-origin behaviors to distinguish:

| Behavior | Default or Common Condition |
| --- | --- |
| Submitting an HTML form to another origin | Usually allowed; whether cookies are sent depends on cookie policies |
| Loading an image via `<img src>` from another origin | Usually allowed; reading pixels via canvas is restricted without CORS |
| Embedding another page via `<iframe>` | Usually loadable unless the target page blocks framing; parent cannot freely read cross-origin DOM |
| Loading a classic script via `<script src>` | Can load cross-origin; script runs with the embedding page's privileges, creating supply-chain risk |
| Loading a cross-origin module script | Typically requires appropriate CORS |
| Reading a cross-origin response via `fetch` | Requires browser permission via CORS |
| Reading cross-origin `iframe.contentDocument` | Restricted by SOP; can communicate via validated `postMessage` |
| Reading another origin's `localStorage` | Not directly accessible via current page's JavaScript |

Because **sending a request** and **reading a response** are different, seeing "blocked by CORS policy" is not enough to conclude the request never reached the server or the operation never ran.

## 4. CORS: A Controlled Exception to SOP

**Cross-Origin Resource Sharing (CORS)** is an HTTP header exchange protocol enabling the browser to decide whether to expose a cross-origin response to JavaScript. The target server can accept specific origins to read responses; the browser enforces the policy.

For example, a frontend at `https://app.example.com` calls an API at `https://api.example.com`:

```js
const response = await fetch("https://api.example.com/profile");
const profile = await response.json();
```

The browser may send:

```http
GET /profile HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
```

If the API allows this frontend to read the response, the response may contain:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.com
Vary: Origin
Content-Type: application/json

{"displayName":"Minh"}
```

`Access-Control-Allow-Origin` (ACAO) allows **the browser to expose the response to JavaScript at the declared origin**. When the server chooses ACAO dynamically based on `Origin`, `Vary: Origin` helps caches distinguish response variants by request source.

If the server does not return a valid ACAO, a cross-origin `fetch` can fail at the JavaScript layer even though the Network tab records an HTTP response. The server returning `200 OK` only indicates the request was processed; whether the browser permits **reading** the response is a separate matter.

### 4.1 "Simple" CORS Requests and Preflight

Not every cross-origin request requires a preflight. Certain requests meeting *CORS-safelisted* conditions (commonly called **simple requests**) can be sent directly; CORS is checked when the response comes back.

By contrast, a request like a JSON POST typically requires the browser to ask beforehand via a **preflight** because `Content-Type: application/json` is not on the safelisted content types list for requests.

```js
await fetch("https://api.example.com/orders", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ productId: "p-123", quantity: 2 })
});
```

Before the POST request, the browser may send:

```http
OPTIONS /orders HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type
```

A valid preflight response may look like:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Methods: POST
Access-Control-Allow-Headers: Content-Type
Access-Control-Max-Age: 600
Vary: Origin
```

Once preflight succeeds, the browser sends the actual POST; **the POST's response must still satisfy CORS** for the script to read it. `Access-Control-Max-Age` suggests how long the browser may cache the preflight result, though practical caps vary by browser.

A non-safelisted header such as `Authorization` can also trigger a preflight. Do not treat preflight as an access-control layer: non-browser clients do not need preflight, and requests that do not require preflight still exist.

### 4.2 CORS Headers Have Distinct Roles

| Header | Meaning |
| --- | --- |
| `Access-Control-Allow-Origin` | Indicates which origin may read the response under CORS |
| `Access-Control-Allow-Credentials` | Permits exposing a credentialed response to JavaScript if other conditions also pass; supported value is `true` |
| `Access-Control-Allow-Methods` | Methods permitted in the preflight check |
| `Access-Control-Allow-Headers` | Request headers permitted in the preflight check |
| `Access-Control-Max-Age` | Suggested duration to cache preflight results |
| `Access-Control-Expose-Headers` | Additional response headers that JavaScript is allowed to read |
| `Vary: Origin` | Helps caches handle responses that differ by `Origin` when needed |

For example, if an API returns `X-Request-Id`, for cross-origin JavaScript to read `response.headers.get("X-Request-Id")`, the server usually needs `Access-Control-Expose-Headers: X-Request-Id`. Specifically, `Set-Cookie` is a forbidden response header for JavaScript access; `Expose-Headers` cannot be used to read it via `fetch`.

## 5. Credentials, Cookies, and the Difference Between Read Access and Login Authority

`fetch` has a `credentials` option to control credential usage in the fetch protocol. For cross-origin requests, the default value `same-origin` **does not automatically attach cross-origin cookies**. If the app needs to use session cookies, it can use:

```js
const response = await fetch("https://api.example.com/me", {
  credentials: "include"
});
```

When the browser uses credentials for CORS, a response permitting JavaScript reads needs, for example:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
```

**You cannot combine `Access-Control-Allow-Origin: *` with a credentialed CORS response** to grant read access to scripts. When using credentials, the server must specify the exact allowed origin. Yet even valid headers do not force the browser to send cookies: cookies remain governed by `Domain`, `Path`, `Secure`, `SameSite`, third-party cookie policies, and partitioning mechanisms.

Session cookie example:

```http
Set-Cookie: session=opaque-session-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

- `Secure` requires transmitting the cookie over an appropriate secure channel.
- `HttpOnly` prevents JavaScript from reading the cookie via `document.cookie`, **not** requests from using the cookie.
- `SameSite` checks the **site** context, not same-origin; `app.example.com` and `api.example.com` can be cross-origin yet same-site.
- Host-only cookies are not automatically sent to other subdomains; `Domain=example.com` can expand which hosts receive the cookie, without making those subdomains same-origin.
- Cookies are not separated by port: two services on different ports of one host must account for shared cookie scope.

Cross-origin **is not synonymous with third-party**. Two subdomains of the same site can be cross-origin while remaining in a first-party/same-site context for many cookie policies.

Do not store service passwords, private keys, or API secrets in frontend JavaScript just because an API requires CORS: users can read the source code and make requests outside the browser.

## 6. `fetch` Modes: `cors`, `same-origin`, and `no-cors`

The request mode dictates how the browser handles cross-origin requests:

| `mode` | Key Behavior |
| --- | --- |
| `cors` | Allows sending cross-origin requests and exposes the response to script only if CORS is satisfied |
| `same-origin` | Requests to other origins are rejected; does not open cross-origin access |
| `no-cors` | Allows certain cross-origin requests restricted in method/headers, but typically returns an **opaque response** whose contents cannot be read |

Example:

```js
const response = await fetch("https://other.example/data", {
  mode: "no-cors"
});
console.log(response.type);   // "opaque" in typical cross-origin cases
console.log(response.status); // 0: actual HTTP status is masked
```

**`no-cors` is not a fix for CORS errors**. It does not allow JavaScript to read JSON from an API lacking CORS permission. Opaque responses are useful in certain resource-loading/caching scenarios, not for data meant to be processed like a normal response.

Similarly, a browser extension with special permissions, a proxy server, or `curl` may have different capabilities than web page JavaScript. Do not take `curl` output as evidence that the browser will let the frontend read the response.

## 7. Common CORS Mistakes and Security Consequences

| Misconfiguration / Flawed Reasoning | Problem | Remediation |
| --- | --- | --- |
| "CORS only permits the frontend, so the API is secure" | CORS does not authenticate users and does not stop other HTTP clients from calling the API | Server-side authentication and authorization per endpoint/resource |
| Reflecting any `Origin` into ACAO alongside `Allow-Credentials: true` | Allows arbitrary websites to read authenticated responses when credentials are sent | Use an exact origin allowlist, restrict credentials |
| Using `ACAO: *` for cookie-authenticated APIs | Credentialed responses are not exposed to JavaScript by CORS | Specify the exact origin if credential sharing is genuinely needed |
| Adding `mode: "no-cors"` | Returns only an opaque response; script still cannot read JSON | Configure CORS on the target server or design a controlled server proxy |
| Relying on `Access-Control-Allow-Methods` to "lock" DELETE | Other browser clients or non-browser HTTP clients can still call DELETE | Server-side authorization, method policies, and authentication |
| Allowing `Origin: null` indiscriminately | Opaque origins can arise from sandboxes, `data:`, and many untrusted situations | Do not whitelist `null` without a specifically analyzed requirement |
| Checking origin with `includes("example.com")` | Can match `example.com.attacker.test` | Match exact scheme, host, and port of trusted origins |
| Enabling CORS across all internal endpoints | May expose sensitive responses to unnecessary websites | Grant access per specific need and data classification |

A sound mental model: **a CORS-permitted origin is a party authorized to read the response from JavaScript in the browser**, while **whether the user/token is authorized to access the data must be checked independently**.

The `Origin` header sent by the browser helps the server make CORS decisions and supports anti-CSRF measures, but it is not foolproof client identity evidence: a custom HTTP client can set this header itself.

## 8. Cross-Origin and CSRF: Blocking Response Reads May Not Block Actions

Suppose a victim is logged into `https://pay.example` with a session cookie. Another website can construct a form:

```html
<form action="https://pay.example/settings" method="POST">
  <input type="hidden" name="newsletter" value="off">
</form>
```

The browser can submit cross-origin forms; cookie inclusion depends on context and cookie attributes. If the server trusts every request carrying a cookie as user intent, the endpoint is at risk of **Cross-Site Request Forgery (CSRF)**. Not being able to read the response due to SOP/CORS does not mean the request had no effect.

Appropriate defenses:

1. Apply a session-bound **CSRF token** or appropriate anti-CSRF mechanism for state-changing operations when using cookie authentication.
2. Configure `SameSite` appropriately for the feature and consider `Origin` / `Referer` or Fetch Metadata (`Sec-Fetch-Site`, etc.) as supplemental checks.
3. Keep **GET business-safe**: do not perform sensitive actions merely because a user opens a GET link.
4. Authenticate users and **authorize resources** on the server; restrict content types/methods where suitable.
5. Evaluate **cross-origin yet same-site** scenarios as well (such as a compromised subdomain), as `SameSite` does not block all same-site requests.

Preflight may stop certain script-initiated requests if CORS forbids them; that does not replace anti-CSRF mechanisms for all request types, especially HTML forms and non-preflighted requests.

## 9. Cross-Origin and XSS: What Privileges Does Running Script Have?

SOP does not distinguish "good" script from "bad" script when both run inside a document belonging to the application's origin. If an attacker injects JavaScript into a page via **XSS**, the malicious code executes in the affected origin's context and can call APIs that the normal page can access.

Example generating HTML from user data:

```js
// Unsafe: untrusted data becomes HTML
result.innerHTML = new URLSearchParams(location.search).get("q") ?? "";

// Safer when only text display is needed
result.textContent = new URLSearchParams(location.search).get("q") ?? "";
```

**CSP** can restrict script and connection sources (`script-src`, `connect-src`), and **Trusted Types** can constrain DOM sinks accepting unsafe HTML/scripts in supported browsers, yet neither mechanism makes backend input validation/authorization unnecessary.

In particular, a classic script fetched from a cross-origin CDN via `<script src>` can **run in the embedding page's origin**. Thus, the cross-origin boundary does **not** automatically sandbox third-party script code. You must manage dependencies, restrict load sources, consider Subresource Integrity (SRI) where appropriate, or use a separate-origin iframe with sandboxing instead of executing third-party scripts directly in the page.

## 10. Intentional Cross-Origin Communication with `postMessage`

A page cannot simply read the DOM of a cross-origin iframe, but two windows can exchange messages via `window.postMessage`.

For example, a parent page at `https://app.example.com` embeds a child page at `https://pay.example.net`:

```html
<iframe id="payment" src="https://pay.example.net/checkout"></iframe>
```

The parent sends a message to a **specific target origin**:

```js
const frame = document.querySelector("#payment");
frame.contentWindow.postMessage(
  { type: "CHECKOUT_CONTEXT", cartId: "cart-123" },
  "https://pay.example.net"
);
```

The child page only handles messages from the trusted source:

```js
window.addEventListener("message", (event) => {
  if (event.origin !== "https://app.example.com") return;
  if (!event.data || event.data.type !== "CHECKOUT_CONTEXT") return;
  if (typeof event.data.cartId !== "string") return;

  // Use cartId only as a reference; order access permissions
  // must still be checked by the server on subsequent requests.
});
```

Defenses when using `postMessage`:

- **Sender:** specify an exact `targetOrigin` rather than `"*"` when the receiving origin is known; do not include secrets in messages without guarantees about the receiver.
- **Receiver:** check `event.origin`; if you need to enforce the exact sending window, also check `event.source`.
- **Payload:** validate type, structure, and values before using them; do not pass received data into `innerHTML` or execute commands from arbitrary strings.
- **Authorization:** a message does not prove the sender has permission to perform business operations on the server.

For documents with an opaque origin (such as certain sandbox cases), `event.origin` may be `"null"`. Do not treat all messages with `origin === "null"` as coming from a single trusted source; design a dedicated protocol and limit shared data.

## 11. Cross-Origin Isolation Beyond CORS

CORS primarily governs how responses are shared with JavaScript. Browsers also provide policies controlling **embedding**, **resource loading**, and **cross-window relationships**:

| Mechanism | Problem Solved | Limitation |
| --- | --- | --- |
| `Content-Security-Policy: connect-src` | Restricts where scripts may connect, such as `fetch` and WebSocket, under CSP | Does not replace CORS or server authentication |
| `Content-Security-Policy: frame-src` | Restricts which iframes this page may load | Does not decide who may embed this page itself |
| `Content-Security-Policy: frame-ancestors` | Restricts which pages may embed the current document; defends against clickjacking | Does not protect APIs from direct calls |
| `X-Frame-Options` | Supports anti-framing policy for compatible browsers | Less flexible than `frame-ancestors` |
| `Cross-Origin-Resource-Policy` (CORP) | Lets a resource specify who may load it for certain `no-cors` requests | Does not grant JavaScript permission to read JSON in place of CORS |
| `Cross-Origin-Embedder-Policy` (COEP) | Enforces appropriate embedding/loading conditions, helping establish a cross-origin isolated environment | May break integrations with resources lacking appropriate headers |
| `Cross-Origin-Opener-Policy` (COOP) | Increases separation between browsing contexts and window groups | Can affect login/partner popup flows |
| `iframe sandbox` | Restricts capabilities of embedded content | Tokens that relax restrictions must be weighed carefully |

Example of a page that should not be embedded:

```http
Content-Security-Policy: frame-ancestors 'none'
X-Frame-Options: DENY
```

To embed untrusted content, use an iframe with `sandbox` and a separate origin. For a **same-origin** iframe, combining `allow-scripts` and `allow-same-origin` can severely undermine sandboxing, because scripts may be able to remove the sandbox and reload the page.

### 11.1 COOP/COEP, CORP, and Cross-Origin Isolated State

Some sensitive features such as `SharedArrayBuffer` in modern web environments may require a document to be **cross-origin isolated** per browser conditions. COOP and COEP are typically components of this setup; subresources' CORP or CORS headers may need to satisfy corresponding loading requirements. Because this impacts popups, iframes, and third-party assets, test product flows before deploying.

Do not assume "cross-origin isolated" automatically makes a page safe from XSS or removes the need for server-side authorization checks.

### 11.2 Storage and Cookies Do Not Share One Model

- `localStorage` and `IndexedDB` are separated by origin, alongside partitioning mechanisms that may apply depending on browser context.
- Cookies use host/domain/path rules, `Secure`, `SameSite`, and browser policies; they are **not** partitioned by port like origins are.
- A document inside a cross-origin iframe does not have permission to directly read the parent page's `localStorage`; exchanging data requires a dedicated channel.
- Third-party cookie blocking and storage partitioning mechanisms vary across browsers, versions, and private modes. Test across your product's target browsers.

The `document.domain` property was once used to relax some restrictions between subdomains, but it is deprecated and is not the way to build new cross-origin communication. Use explicit communication APIs such as `postMessage` or authenticated server APIs.

## 12. WebSocket and Non-`fetch` Channels

Cross-origin interactions do not happen only over HTTP `fetch`. JavaScript on a page can open a WebSocket connection to an endpoint on another origin under separate rules; this is **not** a standard CORS fetch. During the browser's WebSocket handshake, an `Origin` header may be present, and **the WebSocket server must validate permitted origins** when relying on cookie-based sessions, while also authenticating and authorizing connections/messages.

Example:

```js
const socket = new WebSocket("wss://realtime.example.com/events");
```

Do not assume that a REST API's `Access-Control-Allow-Origin` configuration automatically protects WebSockets. On the server side, every WebSocket connection and command must still go through identity verification, action authorization, and appropriate resource limits.

Similarly, policies for embedding images, fonts, iframes, module scripts, and Service Worker loading follow different rules. When encountering a cross-origin error, identify **which resource type and API are being used** before choosing a header.

## 13. Practice: Observing Cross-Origin Requests and CORS Firsthand

The following lab runs **locally on your machine only** using Node.js (built-in modules, no packages to install). It creates a frontend page at `http://localhost:4000` and an API at `http://localhost:3000`. Different ports make them cross-origin, despite sharing a host and typically being same-site.

Create the lab file `cors-lab.js`:

```js
const http = require("node:http");

const FRONTEND_ORIGIN = "http://localhost:4000";
const API_PORT = 3000;

const frontendHtml = `<!doctype html>
<html lang="en">
<meta charset="utf-8">
<title>Cross-origin lab</title>
<button id="blocked">GET without CORS</button>
<button id="allowed">GET with CORS</button>
<button id="opaque">GET no-cors</button>
<button id="posted">POST JSON with preflight</button>
<pre id="output"></pre>
<script>
  const output = document.querySelector("#output");
  async function run(url, options) {
    try {
      const response = await fetch(url, options);
      output.textContent = JSON.stringify({
        type: response.type,
        status: response.status,
        text: response.type === "opaque" ? "(opaque)" : await response.text()
      }, null, 2);
    } catch (error) {
      output.textContent = error.toString();
    }
  }
  document.querySelector("#blocked").onclick = () =>
    run("http://localhost:3000/hello");
  document.querySelector("#allowed").onclick = () =>
    run("http://localhost:3000/hello?allow=1");
  document.querySelector("#opaque").onclick = () =>
    run("http://localhost:3000/hello", { mode: "no-cors" });
  document.querySelector("#posted").onclick = () =>
    run("http://localhost:3000/hello?allow=1", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message: "demo" })
    });
</script>
</html>`;

http.createServer((req, res) => {
  res.writeHead(200, { "Content-Type": "text/html; charset=utf-8" });
  res.end(frontendHtml);
}).listen(4000, () => console.log("Frontend: http://localhost:4000"));

http.createServer((req, res) => {
  const url = new URL(req.url, "http://localhost:3000");
  const allow = url.searchParams.get("allow") === "1";
  const origin = req.headers.origin;
  console.log(req.method, req.url, "Origin =", origin || "(none)");

  // The lab intentionally leaves /hello without ACAO and gives /hello?allow=1 ACAO.
  if (allow && origin === FRONTEND_ORIGIN) {
    res.setHeader("Access-Control-Allow-Origin", FRONTEND_ORIGIN);
    res.setHeader("Vary", "Origin");
    res.setHeader("Access-Control-Allow-Methods", "GET, POST, OPTIONS");
    res.setHeader("Access-Control-Allow-Headers", "Content-Type");
  }

  if (req.method === "OPTIONS") {
    res.writeHead(204);
    return res.end();
  }
  res.writeHead(200, { "Content-Type": "application/json; charset=utf-8" });
  res.end(JSON.stringify({ ok: true, method: req.method }));
}).listen(API_PORT, () => console.log("API: http://localhost:3000"));
```

Run:

```bash
node cors-lab.js
```

Open `http://localhost:4000`, enable **DevTools → Network/Console**, then try each button in turn:

| Action | Expected Result | What to Observe |
| --- | --- | --- |
| **GET without CORS** | JavaScript reports CORS error / `TypeError` | API still logs the GET; server may have processed the request |
| **GET with CORS** | JavaScript reads JSON | Response includes ACAO matching `http://localhost:4000` |
| **GET no-cors** | `type: "opaque"`, `status: 0` | Request was sent, but body/real status cannot be read |
| **POST JSON with preflight** | JavaScript receives JSON after being allowed | Network shows OPTIONS before POST; both requests belong to the same flow |

Run an additional command:

```bash
curl -i http://localhost:3000/hello
```

`curl` still reads the JSON from the endpoint lacking ACAO, proving that **CORS is a browser-side response-reading policy**. This experiment has no authentication; **do not** interpret this as meaning real APIs only need CORS without server-side user and permission checks.

**Extension exercises:**

1. Change the frontend to port `4001` while keeping the `http://localhost:4000` allowlist. Observe the browser refusing response reads despite matching hostnames.
2. Remove the `Access-Control-Allow-Headers` header in the allowed branch and retry POST JSON; observe the preflight failure and confirm POST is not sent if preflight fails.
3. Change `Access-Control-Allow-Origin` to `*` and test a request with `credentials: "include"` against an endpoint that genuinely uses credentials in a separate lab; observe the requirement for a specific ACAO origin and ACAC.
4. Add an endpoint with specific user authorization and call it directly from `curl` to verify the server returns `401`/`403` when unauthorized, **independent of CORS**.

## 14. Workflow for Diagnosing Cross-Origin Issues in Production

When the frontend reports a CORS error, handle it in the following order:

1. **Identify both origins** by scheme, host, and port. Do not rely on domains belonging to the same company or differing only by subdomain.
2. **Inspect the Network tab**: is there an `OPTIONS` preflight? Was the actual request sent? What are the HTTP status, redirects, and response headers?
3. **Verify `Origin` and the CORS response**: does ACAO match the requesting origin, are the method/headers allowed, and does `credentials` require ACAC?
4. **Check the request type**: `fetch`, forms, iframes, images, classic scripts, module scripts, WebSockets, and `postMessage` are governed by different policies.
5. **Check cookies** in Network and Storage if authentication is involved: does the cookie match domain/path, have proper `SameSite`/`Secure`, or get blocked/partitioned as third-party?
6. **Check the backend**: does the endpoint enforce authentication, per-object authorization, CSRF protection, and proper logging? A "working" CORS configuration does not prove the system is secure.
7. **Test in target browsers** and production-like environments (HTTPS, hostnames, CDN/cache, redirects, and proxies); avoid extrapolating from a `localhost` experiment alone.

### Checklist for Pull Requests with Cross-Origin Integration

- [ ] Explicitly list allowed origins; do not reflect arbitrary `Origin` values when using credentials.
- [ ] CORS is not used in place of authentication/authorization.
- [ ] Cookie-based endpoints have appropriate anti-CSRF defenses.
- [ ] `postMessage` validates `targetOrigin`, `event.origin`, sender source, and received data.
- [ ] Third-party content has restricted load sources/privileges and is not assumed safe merely because it is cross-origin.
- [ ] CSP, iframe policies, and COOP/COEP/CORP are tested with real embedding/window flows.
- [ ] Both **the request reaching the server** and **JavaScript's permission to read the response** are verified.

## 15. Self-Check Questions

1. Why are `https://app.example.com` and `https://api.example.com` cross-origin yet potentially same-site? How does this affect `SameSite` cookies?
2. Could a `GET` request that triggered a browser CORS error have already modified data on the server? What determines whether the request is sent?
3. Why does `fetch(..., { mode: "no-cors" })` fail to help read JSON from an API lacking ACAO?
4. For a POST JSON request, what does the browser ask in preflight, and what must the server permit? Does every POST require a preflight?
5. Why is `Access-Control-Allow-Origin: *` unsuitable for sharing credentialed responses?
6. Why can `<script src="https://cdn.example.net/lib.js">` be risky even though the script is fetched from another origin?
7. When receiving a cross-origin message, does checking `event.origin` replace server-side authorization checks for actions?
8. Distinguish `frame-src`, `frame-ancestors`, CORS, and CORP by what each controls.

**Conclusion:** Cross-origin is a data-handling and interaction boundary within the **browser**, not a form of identity verification or API authorization. Secure design requires combining SOP/CORS with authentication, permission checks, CSRF defense, XSS prevention, embedding restrictions, and real request/response verification on both browser and server.
