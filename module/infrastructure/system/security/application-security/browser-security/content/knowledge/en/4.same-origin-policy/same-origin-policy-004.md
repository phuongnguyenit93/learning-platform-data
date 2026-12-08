# Request and Read Are Different

> **Core message:** In browser security, **being able to send an HTTP request** and **being able to read an HTTP response with JavaScript** are two distinct permissions. A request may have reached the server—and even modified data—even though the calling script only receives a CORS error and cannot read the response. Conversely, some requests are blocked **before the main request is sent**, such as when a CORS preflight fails.

This lesson belongs to the **Same-origin policy** chapter in the **Browser Security** module (`SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY`). It provides the foundation for analyzing security boundaries between browsers, origins, cookies, and web applications, as well as understanding the exact role of CORS, resource isolation, and defenses against XSS, CSRF, and clickjacking using CSP, Trusted Types, and security headers.

## 1. Learning Objectives

After studying this lesson, you will be able to:

1. Distinguish **request initiation/sending capability**, **resource embedding capability**, and **response reading capability**.
2. Explain why SOP may deny read permission while the server still receives or processes the request.
3. Distinguish directly sent CORS requests from **`OPTIONS` preflight**, `fetch(..., {mode: 'no-cors'})`, and **opaque** responses.
4. Identify the boundaries of cookies, `credentials`, `SameSite`, CORS, and CSRF protection mechanisms.
5. Accurately inspect requests, statuses, response headers, and CORS errors using Developer Tools.
6. Select appropriate defenses for the server and browser, avoiding treating CORS as an authentication/authorization mechanism.

## 2. A small example to frame the question properly

Suppose you have the following page open:

```text
https://shop.example.com
```

JavaScript on this page calls:

```js
await fetch('https://api.example.net/cart');
```

The two URLs have **different origins**. If the API does not permit the shop's origin to read the response via CORS, that `fetch()` call can report an error. However, from that error you **cannot infer** that the server did not receive the request.

```mermaid
sequenceDiagram
    participant JS as JavaScript at shop.example.com
    participant B as Browser
    participant API as API at api.example.net
    JS->>B: fetch("https://api.example.net/cart")
    B->>API: GET /cart + Origin: https://shop.example.com
    API->>API: Process request
    API-->>B: 200 OK + JSON (lacking matching CORS header)
    B--xJS: Block response read permission; fetch rejects
    Note over B,API: The API received the request even though the script cannot read the body
```

To state this accurately, you must separate **three events**:

| Event | Question to verify | Where evidence resides |
| --- | --- | --- |
| **Request is sent** | Did the browser establish a connection and transmit the request to the API? | DevTools Network, request headers, server logs |
| **Server processes request** | Did the API receive, authenticate, and execute the action? | Application logs, database, server state data |
| **Script reads response** | Did JavaScript obtain the status, headers, and body via Web APIs? | Console, `fetch()`/`XMLHttpRequest` result, CORS response headers |

SOP/CORS focuses on the permissions of **code running in the browser**. The server still bears the obligation to authenticate, authorize, and control the operations it receives.

## 3. How does the Same-Origin Policy protect read access?

An **origin** is typically defined by the tuple **scheme + host + port**. Path, query string, and fragment are not part of this tuple.

If the source page is `https://app.example.com:443/dashboard`:

| Resource | Same origin? | Reason |
| --- | :---: | --- |
| `https://app.example.com/settings` | Yes | Same scheme, host, and default HTTPS port |
| `https://api.example.com/orders` | No | Different host |
| `https://app.example.com:8443/data` | No | Different port |
| `http://app.example.com/login` | No | Different scheme |
| `https://evil.example.net/` | No | Different host |

The **Same-Origin Policy (SOP)** restricts one origin from directly accessing protected content of another origin: for example, reading the DOM inside an iframe, accessing certain storage areas, and reading responses from `fetch()`/XHR. SOP is not a firewall blocking all HTTP connections to other origins.

### Three commonly confused capabilities

- **Send (request/write):** initiating a request via links, forms, resource loads, or certain JavaScript calls. Depending on the request type and browser policies, the request can be sent to another origin.
- **Embed:** loading and displaying resources such as images, iframes, or stylesheets within a page. The resource can appear in the UI while scripts still cannot read its internal data.
- **Read:** allowing JavaScript to access response contents, DOM, image pixels, or private data through supported APIs. This is the capability typically restricted by SOP when cross-origin.

Policies for different resource types are **not identical**. A page allowed to display a cross-origin image does not automatically have permission to read the image's pixels via canvas. A page can navigate to another website, yet scripts from the old page cannot read the private DOM of the new website.

## 4. Permission table by sending or embedding mechanism

| Mechanism | Can a request to another origin occur? | Can the source page's JavaScript read the response? | Notes |
| --- | --- | --- | --- |
| `<a href="...">` / navigation | Yes, subject to navigation policies | Cannot freely read the target document's DOM | The user can still see the opened page |
| `<form action="..." method="POST">` | Yes, under relevant browser/cookie conditions | Cannot read cross-origin responses by default | This is why CSRF can occur even without CORS enabled |
| `<img src="...">` | Usually can load the image | Cannot read pixels via canvas by default; canvas can be **tainted** | `crossorigin` + valid CORS can change canvas processing permissions |
| `<iframe src="...">` | Can load/display if framing policy permits | Cannot read DOM cross-origin per SOP | `frame-ancestors`, `X-Frame-Options` can block embedding |
| Classic `<script src="...">` | Can load external scripts subject to policies | Loaded script **runs in the embedding page's origin**, holding that page's privileges | Particularly sensitive; choose trusted sources, CSP/SRI when appropriate |
| `fetch(url)` with default CORS | Request may be sent; sometimes requires preflight | **Only** readable if CORS check succeeds | Missing CORS headers can cause Promise rejection after the API has already processed the request |
| `fetch(url, {mode: 'no-cors'})` | Can send a restricted set of requests | Typically receives an **opaque response**, unable to read real body/headers/status | `no-cors` is not a way to disable CORS to fetch JSON |
| Backend HTTP client / `curl` | Can send if network and target server allow | Not bound by browser SOP/CORS | Still subject to authentication, authorization, network, and server controls |

The word "can" in the table is intentional: CSP, mixed content, cookie policies, CORS preflight, CORP/COEP, tracking prevention, TLS, DNS, and many other conditions can block a specific request. Verify in practice rather than inferring from API names.

### Example: loading a cross-origin image while canvas is restricted

```html
<img id="photo" src="https://images.example.net/photo.png" alt="Sample photo">
```

The image can be displayed. However, if you draw a cross-origin image without CORS permission onto a canvas and try to read pixels, the browser may throw a `SecurityError`:

```js
const img = document.querySelector('#photo');
const canvas = document.createElement('canvas');
const ctx = canvas.getContext('2d');

img.addEventListener('load', () => {
  canvas.width = img.naturalWidth;
  canvas.height = img.naturalHeight;
  ctx.drawImage(img, 0, 0);

  try {
    console.log(ctx.getImageData(0, 0, 1, 1).data);
  } catch (error) {
    console.log(error.name); // Usually SecurityError.
  }
});
```

This example is about **pixel read access**, not the ability to load the image. Browsers also have specific exceptions and restrictions for tainted canvases; an image displaying on screen should not be taken as proof that the image data is readable via JavaScript.

## 5. `fetch()`: sending a request does not mean reading the response

By default, `fetch()` in a browser uses `mode: 'cors'` for normal network requests. For cross-origin URLs, the browser follows the CORS workflow.

### 5.1. Request sent directly, then read blocked

Suppose a script at `https://app.example.com` runs:

```js
try {
  const response = await fetch('https://api.example.net/public-data');
  console.log(await response.json());
} catch (error) {
  console.error('Cannot read response:', error);
}
```

For a `GET` that satisfies **CORS-safelisted request** conditions (commonly called a *simple request*), the browser does not need a preflight. The API can still receive the `GET`, run business logic, and return `200 OK`. If the response lacks headers permitting the origin or has misconfigured CORS, the browser does not pass that response to the script.

This explains an apparently contradictory situation:

```text
Network / server log: GET /public-data → 200 OK
Console / JavaScript: TypeError: Failed to fetch (due to CORS)
```

Exact error wording varies by browser. The fact that DevTools displays a response **does not mean** the script has permission to read that response. DevTools is a diagnostic tool with different privileges from ordinary web code.

### 5.2. CORS headers conditionally grant read access

If the API intentionally permits the application's origin to read data, the server can return:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.com
Vary: Origin
Content-Type: application/json
Cache-Control: no-store

{"items":[1,2,3]}
```

At this point, the browser can let the script at `https://app.example.com` read the response, provided no other CORS errors or policies block it. `Vary: Origin` is important when the server responds differently based on `Origin` and the response passes through shared caches.

**Do not** take every `Origin` value from incoming requests and reflect it directly into `Access-Control-Allow-Origin` if the API holds private data. Define an explicit origin allowlist and apply authentication/authorization independently.

### 5.3. Preflight can block the main request **before sending**

When a script attempts to send `POST` with `Content-Type: application/json` via CORS:

```js
await fetch('https://api.example.net/account/update', {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({ displayName: 'An' }),
});
```

The browser normally sends an **`OPTIONS` preflight** request to ask the API whether the intended method and headers are allowed:

```http
OPTIONS /account/update HTTP/1.1
Origin: https://app.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type
```

To allow the main request, the server must respond with a valid preflight response, for example:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Methods: POST
Access-Control-Allow-Headers: Content-Type
Vary: Origin
```

Only after the preflight succeeds does the browser send the main `POST`. In the simple **no-credentials** case, the main request's response must still permit the origin to read it. If preflight fails, the browser **does not send the main request**; the server may only see `OPTIONS`.

```mermaid
sequenceDiagram
    participant JS as JavaScript
    participant B as Browser
    participant API as API
    JS->>B: Cross-origin POST JSON
    B->>API: OPTIONS + Access-Control-Request-Method: POST
    alt Valid preflight
        API-->>B: 204 + Access-Control-Allow-*
        B->>API: POST /account/update
        API-->>B: POST response
        B-->>JS: Readable only if response satisfies CORS
    else Invalid preflight
        API-->>B: 405 or missing required CORS headers
        B--xJS: CORS error; POST is not sent
    end
```

Preflight must not be treated as an authorization system. An HTTP client outside the browser can still send `POST` directly. Another application could also construct a request in a different form; the API still needs to check identity, permissions, and CSRF defenses where appropriate.

### 5.4. `no-cors` is not a way to bypass CORS

Example:

```js
const response = await fetch('https://api.example.net/data', {
  mode: 'no-cors',
});

console.log(response.type);   // "opaque" in typical cross-origin cases.
console.log(response.status); // 0, not the real HTTP status.
console.log(response.ok);     // false.
```

An **opaque response** hides the real status, headers, and body from JavaScript. The request may reach the server, yet this API mode **does not let the script read JSON**. `no-cors` also restricts the methods and headers the script is allowed to set. Depending on the environment, there are also opaque-redirect and other response types; the example above describes a standard cross-origin response in `no-cors` mode.

If the application needs API data, the solution is to **configure CORS properly on the API** or design a legitimate backend so the application server calls the API and returns authorized data to the client. Do not use an open proxy that accepts arbitrary URLs, as it can introduce an SSRF vulnerability.

### 5.5. A request can be blocked at multiple stages

| Stage | Example | Did the main request reach the server? |
| --- | --- | --- |
| Before network | CSP `connect-src` rejects URL; mixed content blocked | Usually **no** |
| At preflight | `OPTIONS` not allowed or missing required CORS headers | `OPTIONS` may have arrived; main request **no** |
| After main request response | Simple `GET` succeeds on server but lacks `Access-Control-Allow-Origin` | **May have** arrived and been processed |
| When reading API data | CORS headers valid, but API returns `401`/`403` | Request arrived; server rejected permission or authentication |
| Network-related | DNS/TLS/connection failure | Must check logs/Network; cannot conclude from a single JavaScript error |

Distinguishing **browser security errors**, **business HTTP errors**, and **connection errors** helps diagnose issues accurately and avoid mistakenly relaxing CORS.

## 6. Cookies, credentials, and the `site` concept

SOP/CORS evaluates **origin**, whereas the `SameSite` cookie attribute evaluates **site**. Two subdomains can be same-site yet cross-origin:

```text
Page:   https://app.example.com
API:    https://api.example.com
Origin: DIFFERENT because hosts differ
Site:   USUALLY SAME because same https scheme and registrable domain example.com
```

For cookies, the browser also evaluates `Domain`/host, `Path`, `Secure`, `SameSite`, third-party cookie policies, and storage partitioning mechanisms when applicable. **CORS succeeding does not mean cookies are automatically sent**.

### 6.1. `fetch()` and credentials

By default, `fetch()` uses `credentials: 'same-origin'`, so for a typical cross-origin `fetch`, the browser does not automatically attach cookies managed by this Web API the way it does for same-origin requests.

```js
// Browser script at https://app.example.com
await fetch('https://api.example.com/profile', {
  credentials: 'include',
});
```

When using `credentials: 'include'`, the browser still only sends cookies **if the cookies satisfy policy**. If JavaScript needs to read a credentialed response via CORS, the server must send:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
```

Do not use `Access-Control-Allow-Origin: *` for credentialed CORS responses. Allowing response reading still **does not grant account permissions**: the server must verify session/token and authorize data access.

### 6.2. Why CORS errors do not protect against CSRF

An **HTML form** on another website can send a request to an application with an active login session. If cookies are attached according to policy and the server does not verify request intent, a sensitive action can still execute **even though the page causing the request cannot read the response**.

```html
<!-- Illustrates a CSRF risk scenario; do not deploy with real data. -->
<form action="https://bank.example.com/settings/email" method="POST">
  <input type="hidden" name="email" value="attacker@example.net">
  <button type="submit">Submit request</button>
</form>
```

Actual exploitability depends on `SameSite` cookies, method, specific operation, and endpoint defenses. The example illustrates **how a request is generated**, not claiming that any real bank or website has that vulnerability.

**Server-side** defenses that must work together:

1. **CSRF tokens** properly validated against the session and state-changing operations; or an equivalent mechanism properly designed for the architecture.
2. Session cookies with `Secure`, `HttpOnly`, and `SameSite=Lax` or `Strict` where appropriate. Only use `SameSite=None; Secure` for legitimate cross-site requirements.
3. Validate `Origin`/`Referer` and/or **Fetch Metadata** (`Sec-Fetch-Site`, `Sec-Fetch-Mode`, etc.) according to a clear policy, handling cases where headers are absent.
4. Do not mutate state via `GET`; enforce authentication, authorization, and re-authentication for high-risk actions.

Note: `SameSite` is a **site** boundary, so a same-site but untrusted subdomain can still pose a CSRF risk if the server relies solely on this attribute. Furthermore, `HttpOnly` prevents JavaScript from reading cookies directly, but does not prevent all actions performed by malicious scripts inside an authenticated session.

## 7. Related boundaries: XSS, iframes, and indirect leaks

Distinguishing request from read prevents misconfiguring defense mechanisms. However, SOP cannot protect an application from every browser-side flaw.

### 7.1. XSS turns attack code into same-origin code

If an attacker injects executable script into a page through a **Cross-Site Scripting (XSS)** vulnerability, that script can execute **right inside the vulnerable page's origin**. SOP then cannot separate the malicious script from the data and APIs that the origin is already permitted to access.

```js
const message = new URLSearchParams(location.search).get('message') ?? '';

// Risk: input data is parsed as HTML.
document.querySelector('#message').innerHTML = message;

// Safe when only text display is needed:
document.querySelector('#message').textContent = message;
```

Avoid dangerous DOM sinks, encode output contextually, and sanitize HTML if rich text is truly required. **CSP** restricts script/resource sources and certain behaviors; **Trusted Types** can tighten dangerous DOM sinks in supporting browsers. These two mechanisms are complementary defense layers and do not replace proper data handling.

### 7.2. Iframe: display may be allowed, but the DOM cannot be read

A page can try to embed another website:

```html
<iframe src="https://account.example.net" title="Account page"></iframe>
```

If embedding is permitted, the iframe can appear on screen. However, JavaScript on the parent page cannot read the cross-origin iframe's DOM by default. If legitimate communication between two frames is needed, use `postMessage()` and **verify `event.origin`** and message structure; the sender must choose a specific `targetOrigin` rather than `*` for sensitive data.

To prevent **clickjacking** on sensitive pages that should not be embedded, the server can return:

```http
Content-Security-Policy: frame-ancestors 'none'
X-Frame-Options: DENY
```

Browsers enforce framing policies. `frame-ancestors` must reside in an **HTTP response header**, not replaced by a `<meta>` tag.

### 7.3. Even without reading the body, other signals may be observable

An external page can sometimes observe load events, response timing, navigation changes, or rendering characteristics without directly reading the response. This class of risks is commonly called **cross-site leaks (XS-Leaks)**. SOP aims to restrict many direct reads, but does not provide an absolute guarantee against every indirect inference.

Servers should avoid endpoints returning easily observable differing signals for sensitive data, restrict unnecessary embedding, apply `Cross-Origin-Resource-Policy` (CORP), `Cross-Origin-Opener-Policy` (COOP), and `Cross-Origin-Embedder-Policy` (COEP) when appropriate for the threat model, and enforce authentication/authorization checks. These headers serve different purposes; **CORP/COEP do not replace CORS** if JavaScript needs to read responses via `fetch()`.

## 8. Hands-on: three different outcomes for the same API

This lab runs **strictly on localhost**, with **Node.js 18 or newer**, requiring no package installations. The goal is to compare three scenarios:

1. **Simple GET or POST:** request reaches the API; response read is blocked by the browser when the API lacks CORS.
2. **JSON POST requiring preflight:** browser sends `OPTIONS` and does not send `POST` when preflight fails.
3. **`no-cors` GET:** request reaches the API, yet JavaScript receives an **opaque response**.

Two origins for the experiment:

```text
http://localhost:3000  -> demo page (opened in browser)
http://localhost:3001  -> API (cross-origin due to different port)
```

### 8.1. Create `api.mjs`

Create the following file in a **separate lab directory**, outside the lesson content:

```js
import { createServer } from 'node:http';

let counter = 0;
const allowRead = false; // Round 2: change to true and restart the API.
const allowedOrigin = 'http://localhost:3000';

createServer((req, res) => {
  console.log('[API]', req.method, req.url, 'Origin:', req.headers.origin ?? '(none)');
  res.setHeader('Cache-Control', 'no-store');
  res.setHeader('Content-Type', 'application/json; charset=utf-8');

  // Intentionally disable preflight support to observe OPTIONS failing.
  if (req.method === 'OPTIONS') {
    res.writeHead(405).end(JSON.stringify({ error: 'Preflight is disabled' }));
    return;
  }

  // When enabled, only allow the demo page to read responses; do not enable global CORS.
  if (allowRead && req.headers.origin === allowedOrigin) {
    res.setHeader('Access-Control-Allow-Origin', allowedOrigin);
    res.setHeader('Vary', 'Origin');
  }

  if (req.method === 'GET' && req.url === '/state') {
    res.writeHead(200).end(JSON.stringify({ counter }));
    return;
  }

  if (req.method === 'POST' && req.url === '/increment') {
    // In-memory counter for demo only; DO NOT deploy this pattern to production.
    counter += 1;
    console.log('Counter incremented to:', counter);
    res.writeHead(200).end(JSON.stringify({ counter }));
    return;
  }

  res.writeHead(404).end(JSON.stringify({ error: 'Not found' }));
}).listen(3001, () => console.log('API: http://localhost:3001'));
```

The API provides `GET /state` to view the counter and `POST /increment` to increment the counter. The endpoint uses no session and contains no sensitive data: it is a minimal model proving that a request can cause side effects even when the response cannot be read, **not an example of a complete CSRF**.

### 8.2. Create `app.mjs`

```js
import { createServer } from 'node:http';

const page = `<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>Request vs Read</title></head>
<body>
  <h1>Request vs Read: localhost:3000 → localhost:3001</h1>
  <p>Open DevTools (F12) → Console and Network before clicking.</p>
  <button id="get">1. GET /state (default CORS)</button>
  <button id="post">2. POST form-urlencoded (simple request)</button>
  <button id="json">3. POST JSON (preflight)</button>
  <button id="opaque">4. GET no-cors (opaque)</button>
  <pre id="log"></pre>
  <script>
    const api = 'http://localhost:3001';
    const log = (text) => {
      document.querySelector('#log').textContent += text + '\\n';
    };

    async function probe(name, path, options) {
      try {
        const response = await fetch(api + path, options);
        if (response.type === 'opaque') {
          log(name + ': opaque, status=' + response.status + ', body is hidden');
          return;
        }
        log(name + ': HTTP ' + response.status + ', ' + await response.text());
      } catch (error) {
        log(name + ': ' + error.name + ' - ' + error.message);
      }
    }

    document.querySelector('#get').onclick = () =>
      probe('GET', '/state');
    document.querySelector('#post').onclick = () =>
      probe('POST form', '/increment', {
        method: 'POST',
        body: new URLSearchParams({ value: '1' }),
      });
    document.querySelector('#json').onclick = () =>
      probe('POST JSON', '/increment', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ value: 1 }),
      });
    document.querySelector('#opaque').onclick = () =>
      probe('GET no-cors', '/state', { mode: 'no-cors' });
  </script>
</body>
</html>`;

createServer((_req, res) => {
  res.writeHead(200, {
    'Content-Type': 'text/html; charset=utf-8',
    'Cache-Control': 'no-store',
  });
  res.end(page);
}).listen(3000, () => console.log('App: http://localhost:3000'));
```

Open **two terminals** in the demo directory:

```bash
node api.mjs
```

```bash
node app.mjs
```

Open `http://localhost:3000`. Leave `allowRead = false` first. Open DevTools, select **Network** (you can enable *Preserve log*) and **Console**, then click each button.

### 8.3. Predict and compare results

| Action on page | API terminal | Page JavaScript | Counter |
| --- | --- | --- | --- |
| **1. GET** | Receives `GET /state` | `fetch` rejects because response lacks CORS | Unchanged |
| **2. POST form-urlencoded** | Receives `POST /increment` | `fetch` rejects because response cannot be read | **Increases by 1** |
| **3. POST JSON** | Receives `OPTIONS /increment`, returns 405 | `fetch` rejects before sending `POST` | **Does not increase** |
| **4. GET no-cors** | Receives `GET /state` | Promise usually resolves with `response.type === 'opaque'`, `status === 0` | Unchanged |

To verify the actual server state, open a **new tab** to `http://localhost:3001/state`. The browser navigates directly and **displays the JSON to the user**, yet scripts running in the `3000` tab still do not have permission to read that JSON via CORS. These are two different contexts: displaying via navigation and reading via JavaScript.

If you do not see a separate `OPTIONS` in Network, try enabling DevTools' option to show preflight requests. Different browsers display or group preflight requests differently. The API terminal provides an additional source of observation.

### 8.4. Enable read access with CORS

Stop the API, change `allowRead` to `true`, restart `node api.mjs`, and reload `http://localhost:3000`.

- The **GET** button can now read JSON thanks to `Access-Control-Allow-Origin: http://localhost:3000`.
- The **POST form-urlencoded** button can read the JSON response after the server increments the counter.
- The **POST JSON** button still fails, because the example **intentionally** returns 405 for preflight. Only adding `Access-Control-Allow-Origin` on the POST response is not enough to pass preflight.
- The **no-cors** button still returns an opaque response: the script explicitly opted into a mode that does not read the response.

Check in **Network → request → Headers**:

```http
Origin: http://localhost:3000
```

and when `allowRead = true`:

```http
Access-Control-Allow-Origin: http://localhost:3000
```

Compare the Console messages with the terminal logs and `/state` values. This lab clearly demonstrates **where state changes occur**, **where the browser blocks reading**, and **where the browser blocks sending the main request**.

### 8.5. Lab limitations and interpretation

- The demo runs only on localhost, without real users, cookies, or access controls. Do not use the `/increment` endpoint as a production design.
- The `fetch` requests here do not send cross-origin cookies by default. If testing real sessions/cookies, evaluate `credentials`, `SameSite`, domain, credentialed CORS, and CSRF separately.
- Browser-displayed CORS errors and wording may vary; keep the configuration intact and rely on **Network + server logs + server state** to draw conclusions.
- An API can be called by non-browser HTTP tools even when CORS is blocked. Therefore, do not use CORS as a measure to protect an API from arbitrary clients.

## 9. Analysis model for real-world errors

When a frontend reports a `CORS error`, follow this sequence:

1. **Identify both origins**: compare scheme, host, and port of the document and the API. Do not confuse "same-site" with "same-origin".
2. **Trace how far the request got**: Does Network show `OPTIONS`? Is there a main request? Did server logs receive it? Is a reverse proxy/CDN intervening?
3. **Read the relevant headers**: request `Origin`, `Access-Control-Request-Method`, `Access-Control-Request-Headers`; response `Access-Control-Allow-Origin`, `Access-Control-Allow-Methods`, `Access-Control-Allow-Headers`, and `Access-Control-Allow-Credentials` when needed.
4. **Check credentials**: does the frontend use cookies? What `credentials` mode does `fetch` use? Is the cookie within scope and permitted to be sent?
5. **Evaluate server actions**: did the endpoint already write data, and does it require authentication/authorization and a CSRF token? Do not blindly retry non-idempotent operations thinking the request failed.
6. **Fix only the root cause**: configure CORS with an origin allowlist when legitimate read access is needed; handle `OPTIONS` if necessary; preserve business checks and appropriate security policies.

### Quick diagnostic scenarios

| Symptom | Possible cause | What to verify |
| --- | --- | --- |
| Network shows `GET 200`, Console reports CORS | API lacks valid CORS response headers | `Origin` and `Access-Control-Allow-Origin` |
| Network only shows `OPTIONS`, no `POST` | Preflight failed | `OPTIONS` response, allowed methods/headers |
| `fetch(..., {mode:'no-cors'})` has `status=0` | Opaque response | `response.type`, do not use `status=0` to infer HTTP status |
| Valid CORS, yet API returns `403` | Server rejected permissions | Auth and authorization logs; do not arbitrarily relax CORS |
| POST reports CORS error, yet data changed | Main request was processed before read access was blocked | Logs, database, idempotency/CSRF |
| Server-to-server call succeeds, yet browser call fails | Only browsers enforce SOP/CORS | Request source, preflight, and CORS headers |

## 10. Self-assessment questions

**Q1.** A browser script sends a `GET` to a cross-origin API. The API returned `200 OK`, yet the Console reports a CORS error. Can we be sure the API did not receive the request?

**Answer:** No. For requests that do not require preflight, the API may receive and return a response before the browser blocks the script from reading it. Check Network and server logs.

**Q2.** The browser sends `OPTIONS`, the API returns 405, and no `POST` appears. Can we conclude that `POST` modified data?

**Answer:** In this specific preflight flow, the browser has not sent the **main POST request**. However, check logs and other flows before concluding on the overall state.

**Q3.** Why does `mode: 'no-cors'` not help a frontend retrieve JSON?

**Answer:** Cross-origin responses in this case are filtered into **opaque** responses, providing neither the real status, headers, nor body to JavaScript.

**Q4.** An unfamiliar website cannot read the response of an email-change endpoint. Is that enough to prevent CSRF?

**Answer:** No. The request can still be sent and processed if cookies/sessions meet the conditions. The server must verify intent (e.g., CSRF tokens), authentication, authorization, and appropriate cookie policies.

**Q5.** Why can an image load yet `getImageData()` throws a `SecurityError`?

**Answer:** Permission to load/display an image differs from permission to read pixels from a canvas. A cross-origin image that does not satisfy appropriate CORS mechanisms can taint the canvas.

**Q6.** Can `https://app.example.com` and `https://api.example.com` be same-site yet cross-origin? What does this affect?

**Answer:** Yes. Browsers apply CORS by **origin** when scripts need to read an API; the `SameSite` cookie attribute is based on **site**, combined with other cookie conditions.

**Q7.** CORS allows the origin `https://app.example.com` to read data from an API. Can the API skip checking user permissions?

**Answer:** No. CORS neither identifies users nor authorizes resources; those checks remain the server's responsibility.

## References

- MDN — [Same-origin policy](https://developer.mozilla.org/en-US/docs/Web/Security/Same-origin_policy).
- MDN — [Cross-Origin Resource Sharing (CORS)](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS) and [Using the Fetch API](https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API/Using_Fetch).
- MDN — [Request: mode](https://developer.mozilla.org/en-US/docs/Web/API/Request/mode) and [Response: type](https://developer.mozilla.org/en-US/docs/Web/API/Response/type).
- MDN — [Using HTTP cookies](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Cookies), [Content Security Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/CSP).
- OWASP Cheat Sheet Series — [Cross-Site Request Forgery Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html), [Cross Site Scripting Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html), [Clickjacking Defense](https://cheatsheetseries.owasp.org/cheatsheets/Clickjacking_Defense_Cheat_Sheet.html).
