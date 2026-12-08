# SOP test

> **Chapter:** Testing  
> **Topic:** SOP test  
> **Module:** SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY — analyze security boundaries between the browser, origins, cookies, and web applications to understand Same-Origin Policy, CORS, and isolation mechanisms. Practice defending against XSS, CSRF, and clickjacking using CSP, Trusted Types, and security headers, and verify actual behavior.

## Learning objectives

After this lesson, you can:

1. Determine accurately whether two URLs share the same origin or are cross-origin.
2. Design test cases for the Same-Origin Policy (SOP) covering scheme, host, and port.
3. Test restrictions on reading DOM, storage, window references, and data from cross-origin frames.
4. Distinguish operations allowed to send/embed from operations blocked from reading by SOP.
5. Separate SOP errors from CORS, CSP, CORP/COEP, cookie, or mixed content errors.
6. Test secure `postMessage()` communication between two cross-origin windows.
7. Use DevTools and a two-origin lab to verify actual browser behavior.
8. Write test conclusions backed by evidence rather than inferring from a single Console message.

## 1. What does the Same-Origin Policy protect?

The Same-Origin Policy (SOP) is a set of browser rules that isolate data between origins. Its primary goal is to prevent one web page from arbitrarily reading private data belonging to another page open in the same browser, such as DOM, storage, or responses that the other page has access to.

Imagine a user signs in to `https://bank.example` and opens an untrusted page in another tab. Without SOP, scripts on the untrusted page could try to read account content, forms, or data inside the banking page. SOP restricts cross-origin access in the browser.

SOP is not a firewall blocking all cross-origin requests. Browsers still allow many kinds of requests or resource embedding from other origins. The key distinction is between:

- **Sending requests or embedding resources:** may be allowed depending on the API, element, and policy.
- **Reading responses or accessing resource contents:** is generally restricted by SOP, unless a sharing mechanism such as CORS permits it.

Therefore, seeing a request appear in the Network panel does not mean the JavaScript that sent it is allowed to read the response.

## 2. Determining origin

An origin is defined by the tuple:

```text
scheme + host + port
```

Examples:

| URL | Origin | Compared to `https://app.example.test` |
|---|---|---|
| `https://app.example.test/home` | `https://app.example.test:443` | Same origin |
| `https://app.example.test:443/profile` | `https://app.example.test:443` | Same origin |
| `http://app.example.test` | `http://app.example.test:80` | Different scheme |
| `https://api.example.test` | `https://api.example.test:443` | Different host |
| `https://app.example.test:8443` | `https://app.example.test:8443` | Different port |
| `https://app.example.test:443` | `https://app.example.test:443` | Same origin despite different path |

Default ports are normalized by scheme: HTTP is typically 80, HTTPS is typically 443. Thus `https://app.example.test` and `https://app.example.test:443` share the same origin.

Path, query, and fragment do not participate in the origin. Two URLs with different paths still share the same origin if scheme, host, and port match.

### 2.1. Same-origin and same-site are not the same

Two URLs can be cross-origin yet still be same-site. For example:

- `https://app.example.test`
- `https://api.example.test`

They have different hosts, so they are cross-origin. However, they are usually the same schemeful site because they share the registrable domain `example.test`.

Similarly, `http://localhost:8080` and `http://localhost:8081` are cross-origin because the ports differ, even though host and scheme match. This distinction is very useful for testing SOP locally.

Cookies are not partitioned by port. Cookies are scoped by domain/host, path, `Secure`, `SameSite`, and related attributes; therefore, two ports on the same host can both receive matching cookies. This is why you should never use cookie scope to infer that two URLs share the same origin.

### 2.2. Opaque origins and special URLs

Not all URLs have a regular tuple origin:

- `data:` typically has a unique opaque origin.
- An iframe with `sandbox` and without `allow-same-origin` is assigned an opaque origin.
- `about:blank` and some dynamically created documents may inherit an origin from their creator/opener depending on how they are created.
- `blob:` is typically tied to the origin of the context that created the blob URL.
- `file:` behaves differently across browsers and environments; do not use `file:` URLs as the basis for repeatable SOP tests.

When testing these cases, record the browser/version and how the document was created. Do not infer origins solely by looking at the URL string.

### 2.3. document.domain is a legacy mechanism

Some older applications set `document.domain` to a common parent domain to relax access between subdomains on the same site. This mechanism is deprecated, has limitations, and does not fit modern architectures; it also alters origin assumptions and can conflict with modern isolation features. When testing legacy applications, note whether both documents set `document.domain`. For new applications, use `postMessage` or clearly designed server APIs instead of relying on `document.domain`.

## 3. What SOP restricts

SOP applies differently depending on the resource type and API. The table below is a general practical model:

| Operation from origin A to origin B | Typical behavior |
|---|---|
| Reading `iframe.contentDocument` of B | Blocked, or returns `null`/throws `SecurityError` when accessing cross-origin properties |
| Reading DOM of window B | Restricted |
| Reading `localStorage`/IndexedDB of B | Blocked along the origin boundary |
| Calling `fetch()` to B without CORS | Request may be sent, but JavaScript cannot read the response |
| Embedding an image with `<img>` | Typically allowed; reading canvas pixels may be blocked because the canvas becomes tainted |
| Embedding a classic script with `<script src>` | May load and execute; code runs in the embedding document's origin |
| Embedding a stylesheet with `<link rel="stylesheet">` | Typically allowed, but reading cross-origin CSSOM is restricted unless CORS conditions are met |
| Navigating a tab/window to B | Typically allowed |
| Submitting a form to B | May be allowed; SOP does not automatically prevent side effects on the server |
| Sending `window.postMessage()` between two windows | Designed for controlled cross-origin communication |

Exact behavior also depends on the API, request mode, CORS headers, CSP, CORP/COEP, and browser. Test each access type individually rather than concluding "SOP blocks cross-origin" for every case.

### 3.1. SOP and DOM access

Page A can hold a reference to iframe B's window, but cannot arbitrarily read B's DOM or JavaScript state:

```js
const frame = document.querySelector('#remote-frame');

try {
  const title = frame.contentWindow.document.title;
  console.log('Title:', title);
} catch (error) {
  console.log('Cross-origin DOM access blocked:', error.name);
}
```

Holding a reference to `contentWindow` does not mean permission to read the document inside. Browsers allow only a limited set of Window properties; accessing `document` of a cross-origin frame is restricted.

### 3.2. SOP and storage

Web Storage, IndexedDB, and many storage APIs are partitioned by origin. Page A cannot directly read B's `localStorage` or IndexedDB merely by knowing B's URL.

Storage partitioning and third-party contexts can add another partitioning layer by top-level site. Therefore, actual results also depend on browser privacy features, iframe context, and storage permissions.

### 3.3. SOP does not block all cross-origin requests

A malicious page can still attempt to send requests to another website's endpoints via forms, images, navigation, or certain Fetch requests. If the browser attaches matching cookies, the server may receive the request and perform side effects.

SOP primarily protects reading data. Preventing forged state-changing requests requires CSRF tokens, `SameSite` cookies, `Origin`/`Referer` checks, Fetch Metadata, and proper HTTP method/authorization design. Do not treat SOP as a CSRF defense.

## 4. Distinguishing SOP and CORS

SOP is the default rule restricting cross-origin read access. CORS (Cross-Origin Resource Sharing) is the mechanism servers use via response headers to allow specific origins to read responses through APIs such as Fetch/XHR.

For example, server B returns:

```http
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
```

If the request comes from an allowed origin and other conditions match, the browser lets JavaScript read the response. CORS is not a header the client adds to grant itself permission; read access is decided by the server's response and browser enforcement.

### 4.1. Simple requests and preflight

Certain cross-origin requests fall under simple requests and can be sent without a preflight. The browser still checks the CORS response before allowing JavaScript to read it.

Requests with methods/headers/content types outside the simple criteria may require an `OPTIONS` preflight. The browser asks the server whether the origin, method, and headers are permitted before sending the main request.

Example preflight response:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: POST
Access-Control-Allow-Headers: Content-Type, X-Lab-Token
Access-Control-Max-Age: 600
Vary: Origin
```

A successful preflight only allows the browser to proceed with sending the main request. The main request's response still needs appropriate CORS headers for JavaScript to read it.

### 4.2. Credentialed CORS

If Fetch uses `credentials: 'include'`, the server must return a specific origin and:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
```

Do not use `Access-Control-Allow-Origin: *` with credentialed requests. The browser will not allow JavaScript to read a credentialed response with such a wildcard configuration.

Cookies remain subject to `SameSite`, `Secure`, domain/path, third-party cookie policies, and browser privacy settings. `credentials: 'include'` does not guarantee cookies will always be sent.

### 4.3. CORS is not authorization or CSRF defense

CORS controls which browser JavaScript can read cross-origin responses. It does not replace server-side authentication and authorization. A simple request can reach the server even if the browser prevents JavaScript from reading the response.

Therefore, servers must not rely on CORS to prevent unauthorized requests or side effects. Use authorization for resources and CSRF protection for state-changing actions.

### 4.4. no-cors does not bypass SOP

`fetch(url, { mode: 'no-cors' })` does not grant permission to read the response. The response is typically opaque: JavaScript cannot read the status, headers, or body normally. `no-cors` fits certain restricted resource-loading scenarios and is not a workaround to read APIs.

## 5. Distinguishing SOP from CSP, CORP, and COEP

These mechanisms protect different boundaries:

| Mechanism | Role |
|---|---|
| SOP | Restricts script access to data across origins |
| CORS | Server allows specific origins to read cross-origin responses |
| CSP | Page restricts allowed resource sources and behaviors |
| CORP | Resource declares which cross-origin contexts may embed it |
| COEP | Document requires cross-origin resources to meet conditions for cross-origin isolation |
| COOP | Separates browsing context groups where appropriate, reducing cross-site window links |
| Permissions Policy | Controls specific browser features within documents and iframes |

A request may be blocked by CSP before hitting the network; it may load yet be blocked from reading by CORS; or it may be prevented from embedding by CORP/COEP. When a test fails, identify which policy layer actually caused the error.

## 6. Testing SOP systematically

### 6.1. Prepare two origins

Use two different-port origins on the same host:

- Origin A: `http://localhost:8080`
- Origin B: `http://localhost:8081`

They are different origins because their ports differ. This setup avoids public DNS dependencies and lets you observe SOP locally.

Do not use two different paths on the same port to simulate cross-origin; paths do not participate in the origin.

### 6.2. Test matrix

| ID | Condition | Action | Expected result |
|---|---|---|---|
| SOP-01 | Same origin A | Fetch `/api/same` | JavaScript reads the JSON |
| SOP-02 | A calls B without ACAO | Fetch `/api/no-cors` | Request appears, but Fetch rejects due to CORS; JS cannot read body |
| SOP-03 | A calls B with matching ACAO | Fetch `/api/allow-a` | JavaScript reads the JSON |
| SOP-04 | A calls B with POST + custom header | `OPTIONS` preflight then POST | `OPTIONS` is accepted; main request succeeds |
| SOP-05 | A embeds iframe B | Read `contentWindow.document` | Blocked by SOP |
| SOP-06 | A and iframe B use `postMessage` | Send PING/PONG with exact `targetOrigin` | Both sides exchange messages; each verifies origin/source |
| SOP-07 | A embeds image from B | Load image into `<img>` | Image may display |
| SOP-08 | A draws B image onto canvas without CORS | Call `getImageData()` | Canvas is tainted and pixel read throws `SecurityError` |
| SOP-09 | Same host different port | Compare `location.origin` | Origins differ |
| SOP-10 | Host-only cookie on localhost | Call B from A with appropriate credentials | Cookies do not distinguish ports; sending still depends on `SameSite`/credentials/browser policy |

To test SOP-10, set a host-only cookie on host `localhost` when visiting B, then from A call an endpoint on B using Fetch with `credentials: 'include'` and proper credentialed CORS headers. Server B can confirm the cookie arrived on the request; JavaScript cannot read the value if the cookie is `HttpOnly`. Although the two ports are cross-origin, host-only cookies have no port attribute, so the same host can receive the cookie. Results still depend on `SameSite`, `Secure`, scheme, and browser privacy policy.

### 6.3. Collecting evidence

For each test, record:

- URLs of the source and destination documents.
- `location.origin` in each context.
- API or element used.
- Request method, mode, credentials, and headers.
- Status, response headers, and redirect chain in Network.
- Full Console error.
- Observed JavaScript outcome.
- Browser/version and relevant privacy settings state.

Do not just write "CORS error". A CORS error may indicate the browser prevented JavaScript from reading the response while the request actually reached the server. Cross-reference the Network panel and server-side logs to confirm whether the request was sent.

## 7. Testing postMessage between two origins

SOP restricts reading the DOM of a cross-origin window, whereas `window.postMessage()` is designed for controlled data exchange between two windows.

### 7.1. Sending with a specific targetOrigin

From page A, send a message to iframe B:

```js
const frame = document.querySelector('#remote-frame');

frame.contentWindow.postMessage(
  { type: 'SOP_LAB_PING', requestId: 'ping-1' },
  'http://localhost:8081'
);
```

Do not use the `*` wildcard when the destination origin is known accurately and the message contains sensitive data. If the target window navigates to another origin before receiving the message, a specific `targetOrigin` prevents the browser from delivering the message to the unintended new document.

### 7.2. Checking both origin and source on receipt

Page A:

```js
const frame = document.querySelector('#remote-frame');

window.addEventListener('message', (event) => {
  if (event.origin !== 'http://localhost:8081') return;
  if (event.source !== frame.contentWindow) return;
  if (event.data?.type !== 'SOP_LAB_PONG') return;

  console.log('Validated reply from frame B');
});
```

Page B:

```js
window.addEventListener('message', (event) => {
  if (event.origin !== 'http://localhost:8080') return;
  if (event.source !== window.parent) return;
  if (event.data?.type !== 'SOP_LAB_PING') return;

  window.parent.postMessage(
    { type: 'SOP_LAB_PONG' },
    'http://localhost:8080'
  );
});
```

`event.origin` identifies the sender's origin at send time; `event.source` binds to the specific window/frame. Afterward, still validate `event.data` by schema and payload length limits. A valid origin does not prove every message from that origin is trustworthy: any script running within that origin can call `postMessage`.

Do not send session tokens, cookies, passwords, or account data via messages without a clear authentication design and justification. If a message carries commands, accept only a narrow command allowlist.

## 8. Running SOP tests in DevTools

### 8.1. Inspecting origins directly

On tabs A and B, run in the Console:

```js
({
  href: location.href,
  origin: location.origin,
  protocol: location.protocol,
  host: location.host,
});
```

Record the output. `location.host` includes hostname and port; `location.hostname` excludes port. Compare `location.origin` to check the origin tuple.

### 8.2. Attempting iframe access

1. Open page A containing an iframe pointing to B.
2. In A's Console, get a reference to the iframe.
3. Try reading `frame.contentWindow.document.title`.
4. Confirm the browser reports a `SecurityError` or blocks cross-origin property access.
5. In frame B's DevTools, confirm document B still loads and runs independently.

If the iframe fails to load, first check `X-Frame-Options`, CSP `frame-ancestors`, CSP `frame-src`, mixed content, and network errors. That would be a framing error rather than proof SOP blocked DOM access.

### 8.3. Testing Fetch without and with CORS

1. From A, fetch an endpoint on B that does not return `Access-Control-Allow-Origin`.
2. Check Network: the request may have been sent and logged by the server.
3. Check Console: Fetch rejects due to CORS; JavaScript cannot read the body.
4. Fetch an endpoint on B with ACAO matching origin A.
5. Confirm JavaScript can read the JSON.
6. Try a POST with a custom header and observe the `OPTIONS` preflight appearing before the main request.

If preflight fails, the main request is typically not sent. If a simple request fails CORS, the request may have reached the server while the response is withheld from JavaScript.

### 8.4. Testing canvas taint

1. Embed an image from B using `<img>` without setting `crossOrigin`.
2. Wait for the image to load successfully.
3. Draw the image onto a canvas.
4. Call `getImageData()` or `toDataURL()`.
5. Confirm the browser throws `SecurityError` because the canvas is tainted.

If resource B returns appropriate CORS headers and the image is loaded in CORS mode with matching `crossOrigin`, the canvas can remain origin-clean. An image displaying visually does not mean its pixels are readable.

## 9. Practice: SOP lab with two Node.js origins

The lab creates two HTTP servers:

- A: `http://localhost:8080` — testing page.
- B: `http://localhost:8081` — cross-origin API and iframe.

The lab lets you observe same-origin fetch, cross-origin fetch without CORS, CORS allowlisting, preflight, iframe DOM restrictions, `postMessage`, and canvas taint. Do not use real accounts, cookies, or data.

### Step 1 — Create `sop-lab.cjs`

```js
const http = require('node:http');

const ORIGIN_A = 'http://localhost:8080';
const ORIGIN_B = 'http://localhost:8081';

function send(res, status, headers, body = '') {
  res.writeHead(status, headers);
  res.end(body);
}

const appPage = [
  '<!doctype html>',
  '<html lang="vi"><head><meta charset="utf-8">',
  '<meta name="viewport" content="width=device-width, initial-scale=1">',
  '<title>SOP test lab - Origin A</title></head><body>',
  '<h1>SOP test lab — Origin A</h1>',
  '<p id="origins"></p>',
  '<button id="same" type="button">Same-origin fetch</button>',
  '<button id="blocked" type="button">Cross-origin fetch without CORS</button>',
  '<button id="allowed" type="button">Cross-origin fetch with CORS</button>',
  '<button id="preflight" type="button">Cross-origin POST with preflight</button>',
  '<button id="dom" type="button">Try reading iframe DOM</button>',
  '<button id="message" type="button">Send postMessage PING</button>',
  '<button id="canvas" type="button">Try reading remote image pixels</button>',
  '<iframe id="remote-frame" title="Origin B frame" src="' + ORIGIN_B + '/frame"></iframe>',
  '<p><img id="remote-image" alt="Remote test image" src="' + ORIGIN_B + '/pixel.svg"></p>',
  '<pre id="output"></pre>',
  '<script src="/app.js" defer></script>',
  '</body></html>',
].join('\n');

const appJs = [
  'const ORIGIN_B = "http://localhost:8081";',
  "const frame = document.querySelector('#remote-frame');",
  "const output = document.querySelector('#output');",
  "document.querySelector('#origins').textContent = 'A origin: ' + location.origin + ' | B origin: ' + ORIGIN_B;",
  'function show(label, value) {',
  '  output.textContent = label + "\\n" + (typeof value === "string" ? value : JSON.stringify(value, null, 2));',
  '}',
  "document.querySelector('#same').addEventListener('click', async () => {",
  '  try {',
  '    const response = await fetch("/api/same");',
  '    show("Same-origin response", await response.json());',
  '  } catch (error) { show("Same-origin error", error.message); }',
  '});',
  "document.querySelector('#blocked').addEventListener('click', async () => {",
  '  try {',
  '    const response = await fetch(ORIGIN_B + "/api/no-cors");',
  '    show("Unexpected readable response", await response.text());',
  '  } catch (error) { show("Expected CORS rejection", error.message); }',
  '});',
  "document.querySelector('#allowed').addEventListener('click', async () => {",
  '  try {',
  '    const response = await fetch(ORIGIN_B + "/api/allow-a");',
  '    show("CORS-allowed response", await response.json());',
  '  } catch (error) { show("CORS error", error.message); }',
  '});',
  "document.querySelector('#preflight').addEventListener('click', async () => {",
  '  try {',
  '    const response = await fetch(ORIGIN_B + "/api/preflight", {',
  '      method: "POST",',
  '      headers: {',
  '        "Content-Type": "application/json",',
  '        "X-Lab-Token": "synthetic-only",',
  '      },',
  '      body: JSON.stringify({ action: "PING" }),',
  '    });',
  '    show("Preflight + POST response", await response.json());',
  '  } catch (error) { show("Preflight/CORS error", error.message); }',
  '});',
  "document.querySelector('#dom').addEventListener('click', () => {",
  '  try {',
  '    show("Unexpected DOM access", frame.contentWindow.document.title);',
  '  } catch (error) { show("Expected SOP block", error.name + ": " + error.message); }',
  '});',
  "window.addEventListener('message', (event) => {",
  '  if (event.origin !== ORIGIN_B) return;',
  '  if (event.source !== frame.contentWindow) return;',
  '  if (event.data?.type !== "SOP_LAB_PONG") return;',
  '  show("Validated postMessage reply", event.data);',
  '});',
  "document.querySelector('#message').addEventListener('click', () => {",
  '  frame.contentWindow.postMessage({ type: "SOP_LAB_PING" }, ORIGIN_B);',
  '  show("postMessage", "PING sent to " + ORIGIN_B);',
  '});',
  "document.querySelector('#canvas').addEventListener('click', async () => {",
  "  const image = document.querySelector('#remote-image');",
  '  try {',
  '    if (!image.complete) await new Promise((resolve, reject) => {',
  '      image.addEventListener("load", resolve, { once: true });',
  '      image.addEventListener("error", reject, { once: true });',
  '    });',
  '    const canvas = document.createElement("canvas");',
  '    canvas.width = image.naturalWidth;',
  '    canvas.height = image.naturalHeight;',
  '    const context = canvas.getContext("2d");',
  '    context.drawImage(image, 0, 0);',
  '    context.getImageData(0, 0, 1, 1);',
  '    show("Canvas", "Pixels are readable (check whether CORS was enabled).");',
  '  } catch (error) { show("Expected canvas restriction", error.name + ": " + error.message); }',
  '});',
].join('\n');

const framePage = [
  '<!doctype html><html lang="vi"><meta charset="utf-8">',
  '<title>Origin B frame</title><body><h2>Origin B iframe</h2>',
  '<p>This document is served from port 8081.</p>',
  '<script>',
  'window.addEventListener("message", (event) => {',
  '  if (event.origin !== "http://localhost:8080") return;',
  '  if (event.source !== window.parent) return;',
  '  if (event.data?.type !== "SOP_LAB_PING") return;',
  '  window.parent.postMessage({ type: "SOP_LAB_PONG" }, "http://localhost:8080");',
  '});',
  '</script></body></html>',
].join('\n');

const pixelSvg = [
  '<svg xmlns="http://www.w3.org/2000/svg" width="2" height="2" viewBox="0 0 2 2">',
  '<rect width="2" height="2" fill="#d33"/>',
  '</svg>',
].join('');

const serverA = http.createServer((req, res) => {
  const url = new URL(req.url, ORIGIN_A);

  if (req.method === 'GET' && url.pathname === '/') {
    return send(res, 200, {
      'Content-Type': 'text/html; charset=utf-8',
      'Cache-Control': 'no-store',
      'X-Content-Type-Options': 'nosniff',
    }, appPage);
  }

  if (req.method === 'GET' && url.pathname === '/app.js') {
    return send(res, 200, {
      'Content-Type': 'text/javascript; charset=utf-8',
      'Cache-Control': 'no-store',
      'X-Content-Type-Options': 'nosniff',
    }, appJs);
  }

  if (req.method === 'GET' && url.pathname === '/api/same') {
    return send(res, 200, {
      'Content-Type': 'application/json; charset=utf-8',
      'Cache-Control': 'no-store',
    }, JSON.stringify({ ok: true, origin: 'A', message: 'same-origin read allowed' }));
  }

  return send(res, 404, {
    'Content-Type': 'text/plain; charset=utf-8',
    'Cache-Control': 'no-store',
  }, 'Not found on Origin A');
});

const serverB = http.createServer((req, res) => {
  const url = new URL(req.url, ORIGIN_B);
  const origin = req.headers.origin;
  const corsHeaders = {
    'Access-Control-Allow-Origin': ORIGIN_A,
    'Vary': 'Origin',
  };

  if (req.method === 'GET' && url.pathname === '/frame') {
    return send(res, 200, {
      'Content-Type': 'text/html; charset=utf-8',
      'Cache-Control': 'no-store',
      'X-Content-Type-Options': 'nosniff',
    }, framePage);
  }

  if (req.method === 'GET' && url.pathname === '/pixel.svg') {
    return send(res, 200, {
      'Content-Type': 'image/svg+xml',
      'Cache-Control': 'no-store',
    }, pixelSvg);
  }

  if (req.method === 'GET' && url.pathname === '/api/no-cors') {
    console.log('[B] no-CORS endpoint received request from:', origin || '(no Origin)');
    return send(res, 200, {
      'Content-Type': 'application/json; charset=utf-8',
      'Cache-Control': 'no-store',
    }, JSON.stringify({ ok: true, origin: 'B', cors: false }));
  }

  if (req.method === 'GET' && url.pathname === '/api/allow-a') {
    return send(res, 200, {
      ...corsHeaders,
      'Content-Type': 'application/json; charset=utf-8',
      'Cache-Control': 'no-store',
    }, JSON.stringify({ ok: true, origin: 'B', cors: 'allowed for A' }));
  }

  if (url.pathname === '/api/preflight' && req.method === 'OPTIONS') {
    const requestedMethod = req.headers['access-control-request-method'];
    const requestedHeaders = (req.headers['access-control-request-headers'] || '')
      .toLowerCase()
      .split(',')
      .map((value) => value.trim())
      .filter(Boolean);
    const allowedHeaders = ['content-type', 'x-lab-token'];
    const headersAllowed = requestedHeaders.every((value) => allowedHeaders.includes(value));

    if (origin !== ORIGIN_A || requestedMethod !== 'POST' || !headersAllowed) {
      return send(res, 403, { 'Cache-Control': 'no-store' }, '');
    }

    return send(res, 204, {
      ...corsHeaders,
      'Access-Control-Allow-Methods': 'POST, OPTIONS',
      'Access-Control-Allow-Headers': 'Content-Type, X-Lab-Token',
      'Access-Control-Max-Age': '300',
    });
  }

  if (url.pathname === '/api/preflight' && req.method === 'POST') {
    if (origin !== ORIGIN_A) {
      return send(res, 403, { 'Cache-Control': 'no-store' }, 'Origin not allowed');
    }

    return send(res, 200, {
      ...corsHeaders,
      'Content-Type': 'application/json; charset=utf-8',
      'Cache-Control': 'no-store',
    }, JSON.stringify({ ok: true, origin: 'B', preflight: 'passed' }));
  }

  return send(res, 404, {
    'Content-Type': 'text/plain; charset=utf-8',
    'Cache-Control': 'no-store',
  }, 'Not found on Origin B');
});

serverA.listen(8080, 'localhost', () => {
  console.log('Origin A listening at ' + ORIGIN_A);
});

serverB.listen(8081, 'localhost', () => {
  console.log('Origin B listening at ' + ORIGIN_B);
});
```

### Step 2 — Run the lab

```sh
node sop-lab.cjs
```

Open `http://localhost:8080`. If either port is in use, change the port in `ORIGIN_A`/`ORIGIN_B` and the corresponding URL literals in `appJs`/`framePage`; keep the two origins distinct.

### Step 3 — Run the tests

1. Click **Same-origin fetch**: receives JSON successfully from A.
2. Click **Cross-origin fetch without CORS**: B logs the request, but A cannot read the response.
3. Click **Cross-origin fetch with CORS**: A reads the JSON because B allows origin A.
4. Click **Cross-origin POST with preflight**: Network shows `OPTIONS` before `POST`; the server allows only origin A, method `POST`, and the two allowlisted headers.
5. Click **Try reading iframe DOM**: the browser blocks accessing document B.
6. Click **Send postMessage PING**: B checks A's origin/source and replies PONG; A checks B's origin/source.
7. Click **Try reading remote image pixels**: the image can display, yet canvas pixel access is blocked because the cross-origin image lacks CORS.

### Step 4 — Cross-reference Network and Console

- `/api/no-cors` typically shows a 200 request/response in Network even though Fetch on A rejects.
- `/api/allow-a` has `Access-Control-Allow-Origin: http://localhost:8080`.
- `/api/preflight` has an `OPTIONS` 204 before `POST` and appropriate `Access-Control-Allow-*` headers.
- `/frame` loads, yet its DOM cannot be read from A.
- `postMessage` works because both sides verify origin and source.
- `/pixel.svg` loads and displays; reading canvas pixels fails.

The browser may surface a CORS failure to JavaScript as a network error. Check server B's logs to confirm whether the request reached the server.

### 9.1. Checking HTTP routes before opening the browser

You can verify the servers are serving the expected routes and headers with `curl`:

```sh
curl -i http://localhost:8080/
curl -i http://localhost:8080/api/same
curl -i http://localhost:8081/api/no-cors
curl -i http://localhost:8081/api/allow-a -H "Origin: http://localhost:8080"
```

Check preflight:

```sh
curl -i -X OPTIONS http://localhost:8081/api/preflight \
  -H "Origin: http://localhost:8080" \
  -H "Access-Control-Request-Method: POST" \
  -H "Access-Control-Request-Headers: content-type,x-lab-token"
```

`curl` only verifies the server response. `curl` does not enforce browser SOP/CORS policies; you must open page A in a browser to test whether JavaScript is permitted to read the response.

### 9.2. Stopping the lab

Press Ctrl+C in the terminal running Node.js. Both servers A and B stop together with the process.

## 10. Diagnosing SOP test results

| Symptom | Possible cause | How to distinguish |
|---|---|---|
| Fetch rejects, but server log has the request | CORS does not expose the response | Check ACAO and the request in Network |
| Fetch rejects and there is no main request | Preflight was denied or the request was blocked before network | Look for `OPTIONS` and Console errors |
| Iframe does not display | `X-Frame-Options`, CSP `frame-ancestors`/`frame-src`, mixed content, or network error | Check response headers and Console before testing DOM |
| Iframe displays, but DOM access fails | SOP restricts cross-origin document reading | Confirm A/B origins and `SecurityError` |
| Image displays, but canvas read fails | Canvas tainted by non-CORS cross-origin resource | Check `crossOrigin`, ACAO, and request mode |
| `postMessage` receives no reply | Wrong `targetOrigin`, frame not yet loaded, or overly strict/wrong validation | Check `event.origin`, `event.source`, and listener lifecycle |
| CORS fails only when sending credentials | Wildcard ACAO, missing ACAC, cookie blocked by `SameSite`/privacy policy | Check response headers and cookie policy |
| Results differ between localhost and real domain | Scheme/port/site/cookie or HTTPS differences | Record `location.origin`, site, port, and cookie attributes |
| `file://` tests differ across browsers | `file` origins have special behavior | Switch to HTTP `localhost` for repeatable tests |

### 10.1. Do not confuse browser errors with application errors

When the browser blocks reading a response, JavaScript typically receives only a generic error. The response body and CORS details may not be exposed to scripts. Use DevTools and server logs to determine:

- Was the request actually issued?
- Was there an `OPTIONS` preflight?
- What status and headers did the server return?
- Did a redirect change the origin?
- Did the final response have the right ACAO/ACAC headers?
- Did CSP/CORP/COEP block the request or embedding earlier?

Do not disable browser security flags just to make tests "pass". Doing so changes the threat model and hides the behavior being tested.

## 11. Test result reporting template

Each test case should record full details:

| Field | Example |
|---|---|
| Test ID | SOP-02 |
| Browser/version | Chrome stable, specific version |
| Source origin | `http://localhost:8080` |
| Target origin | `http://localhost:8081` |
| Action | `fetch('/api/no-cors')` from page A |
| Expected | Request may reach B; JavaScript cannot read the response |
| Actual | Promise rejected; Network shows B returned 200 without ACAO |
| Evidence | Network/Console screenshots, server log, response headers |
| Verdict | PASS if actual matches expected |
| Notes | Do not use Node fetch to conclude browser CORS enforcement |

### 11.1. PASS/FAIL criteria

- **PASS:** observed behavior matches the expected result with evidence from browser/network/server.
- **FAIL:** the browser allows cross-origin data reads contrary to expected policy, or an allowlist/CORS/`postMessage` mechanism operates more broadly than designed.
- **BLOCKED/INCONCLUSIVE:** the request did not run due to environment, extension, CSP, DNS, TLS, or test config issues; insufficient evidence to conclude on SOP.

Separating FAIL from INCONCLUSIVE prevents misreporting environment configuration errors as SOP bugs.

## 12. SOP testing checklist

- [ ] Record exact scheme, host, and port of every origin.
- [ ] Confirm path/query/fragment do not alter the origin.
- [ ] Separate same-origin from same-site.
- [ ] Test at least one cross-port origin pair.
- [ ] Test reading a cross-origin iframe's DOM.
- [ ] Test storage boundaries when separate test pages exist.
- [ ] Distinguish a sent request from a response readable by JavaScript.
- [ ] Test Fetch without CORS and Fetch with an ACAO allowlist.
- [ ] Test `OPTIONS` preflight and the main request.
- [ ] Test credentialed CORS if the app uses cookies/credentials.
- [ ] Test `postMessage` with a specific `targetOrigin`, `event.origin`, `event.source`, and schema.
- [ ] Test cross-origin images and canvas taint when the app processes media.
- [ ] Check CSP, CORP, COEP, `X-Frame-Options`, and mixed content if resources are blocked.
- [ ] Never use CORS as authorization or CSRF defense.
- [ ] Never use `no-cors` mode as a way to bypass SOP.
- [ ] Collect Network, Console, and server logs.
- [ ] Record browser/version and relevant privacy settings.
- [ ] Never disable browser security to make tests pass.
- [ ] Use HTTP `localhost` instead of `file://` for repeatable results.
- [ ] Classify PASS, FAIL, or INCONCLUSIVE based on evidence.

## 13. Self-check questions

**1.** Which components determine an origin?  
**Answer:** Scheme, host, and port; path, query, and fragment do not participate in the origin.

**2.** Do `http://localhost:8080` and `http://localhost:8081` share the same origin?  
**Answer:** No. Their ports differ, so their origins differ, even though they may be same-site.

**3.** Does SOP block all cross-origin requests?  
**Answer:** No. Many requests/embeddings are still permitted; SOP primarily restricts reading cross-origin data.

**4.** Why can a request to B appear in Network while Fetch on A still rejects?  
**Answer:** The request may have reached the server, yet the response lacks CORS headers permitting A to read it.

**5.** Which part of SOP does CORS address?  
**Answer:** CORS lets servers opt in so browsers expose cross-origin responses to specified origins.

**6.** When does the browser send an `OPTIONS` preflight?  
**Answer:** When a request does not qualify as a simple request, such as using non-safelisted methods or headers.

**7.** Why can iframe B display while A cannot read document B?  
**Answer:** Browsers may allow cross-origin embedding/navigation, while SOP still restricts reading the DOM.

**8.** Why does a cross-origin image display while canvas pixel reads fail?  
**Answer:** Images can load for display, but the canvas becomes tainted unless the resource is shared via appropriate CORS headers.

**9.** Why must both `event.origin` and `event.source` be checked when receiving `postMessage`?  
**Answer:** Origin verifies the sender by origin; source binds to the exact window/frame. Payloads must still be schema-validated.

**10.** Does SOP replace CSRF protection?  
**Answer:** No. Cross-origin requests can reach the server and cause side effects even if the response cannot be read; the server still needs CSRF defense and authorization.

## Summary

SOP tests must begin by accurately identifying origins by scheme, host, and port. Then test DOM/storage reading, Fetch, iframes, embedding, canvas, and `postMessage` separately. A cross-origin request can reach the server while JavaScript cannot read the response; CORS is the server opt-in mechanism for read access, while CSP/CORP/COEP and frame policies control other layers. Use two different-port `localhost` origins to reproduce behavior, collect evidence from Network, Console, and server logs, and classify PASS/FAIL/INCONCLUSIVE. SOP does not replace authorization or CSRF protection and should not be disabled during testing.
