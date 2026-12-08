# DOM Isolation in the Same-Origin Policy

> **Chapter:** Same-origin policy  
> **Topic:** DOM isolation (Document Object Model isolation)  
> **Module:** `SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY` — analyzing security boundaries between browsers, origins, cookies, and web applications; understanding SOP, CORS, and isolation mechanisms; defending against XSS, CSRF, and clickjacking with CSP, Trusted Types, security headers, and verifying real-world behavior.

## Learning Objectives

After this lesson, you will be able to:

1. Explain why **DOM isolation** is a central boundary of the Same-Origin Policy (SOP).
2. Compute an origin from scheme, hostname, and port; distinguish **same-origin**, **same-site**, and **cross-origin** when working with iframes.
3. Predict which JavaScript operations are permitted or blocked on `window`, `document`, iframes, and cross-origin windows.
4. Use `window.postMessage` to exchange messages across origins while verifying the sender and payload.
5. Distinguish DOM isolation from CORS, `SameSite` cookies, iframe `sandbox`, CSP `frame-ancestors`, and cross-origin isolation (COOP/COEP).
6. Observe real behavior through a lab consisting of two origins on different localhost ports.

## 1. What is DOM isolation?

The **DOM (Document Object Model)** is the object model that JavaScript uses to inspect and modify the content, structure, attributes, and events of an HTML page. For example:

```js
const heading = document.querySelector('h1');
heading.textContent = 'Welcome';
```

This code reads or modifies the DOM of the **document containing that code**. The issue arises when a page embeds another document using `<iframe>` or opens a window/tab using `window.open()`: should page A's script be allowed to arbitrarily read page B's content, input fields, or cookies?

Under the **Same-Origin Policy**, a script belonging to one origin generally **cannot freely read or manipulate the DOM of a document belonging to another origin**. Browsers enforce this boundary through APIs such as `Window`, `Document`, and `WindowProxy`. This is a crucial part of the web security model, because different websites can run inside the same user agent (browser) without sharing data by default.

For example:

- Page `https://news.example.test` embeds `https://bank.example.test`. The news page's script cannot read account balances, input fields, or the DOM structure of the bank page.
- Page `https://app.example.test` embeds `https://app.example.test/help`. Without additional restrictions, the two **same-origin** documents can access each other's DOM through window/iframe references.
- Page `https://app.example.test` embeds `https://chat.example.test`. Even though they belong to the same registrable domain, the two documents have different **hostnames** and are therefore cross-origin; direct DOM reading is restricted.

> **Key takeaway:** DOM isolation protects **direct access to another document's objects**. It does not mean the browser blocks every network request, every embedded resource, or every form of communication between two pages.

## 2. You must determine origins before predicting DOM permissions

For standard HTTP(S) URLs, an **origin** is defined by the tuple:

`origin = (scheme, host, port)`

The origin of `https://shop.example.test/account` is `(https, shop.example.test, 443)`. The path, query string, and fragment do not change the origin.

| URL compared to `https://shop.example.test` | Same origin? | Explanation |
|---|---:|---|
| `https://shop.example.test/cart` | Yes | Same scheme, hostname, and port |
| `https://shop.example.test:443/orders` | Yes | `443` is the default port for HTTPS |
| `http://shop.example.test` | No | Different scheme |
| `https://api.example.test` | No | Different hostname |
| `https://shop.example.test:8443` | No | Different port |
| `https://shop.example.test.evil.test` | No | Completely different host; string similarity does not establish trust |

**Same-site is not same-origin.** With HTTP(S), a *schemeful site* is typically based on the scheme and registrable domain (eTLD+1); ports do not create a new site. Therefore, `https://shop.example.test` and `https://chat.example.test` can be **same-site** yet **cross-origin**. `SameSite` cookies primarily use the site boundary; DOM access primarily uses the origin boundary.

Some contexts use an **opaque origin**, which cannot be represented as a normal tuple. For example, `data:` documents and iframes with `sandbox` lacking `allow-same-origin` are usually not considered same-origin with the parent page, even if their content looks identical. `about:blank`/`srcdoc` in certain contexts inherit the origin of the creating/embedding document unless a sandbox changes that. Therefore, **you cannot conclude an iframe is safe solely from how it was created or its URL name**.

## 3. DOM isolation mechanism across browsing contexts

A **browsing context** is an environment that displays a document, such as a tab, window, or iframe. Each document has an origin; scripts access another document through references such as `iframe.contentWindow`, `window.parent`, `window.top`, or the window returned by `window.open`.

```mermaid
flowchart TD
    A["Script in page A"] --> B{"Do A and document B have the same origin?"}
    B -->|Yes| C["Usually can read/modify DOM via reference to B"]
    B -->|No| D["Direct DOM reading/modification is restricted by SOP"]
    D --> E["Can exchange messages via postMessage"]
    D --> F["Can perform certain limited Window operations"]
    C --> G["Still subject to CSP, sandbox, API permissions, and application checks"]
```

### 3.1. Same-origin: DOM can be accessed via reference

For example, the parent page and iframe are both served from `https://app.example.test`:

```html
<iframe id="details" src="/details.html" title="Details"></iframe>
```

Once the iframe has loaded, the parent page's script can usually do:

```js
const frame = document.querySelector('#details');
const innerDocument = frame.contentWindow.document;
const title = innerDocument.querySelector('h1')?.textContent;
console.log(title);
```

Not every iframe on the same host is accessible. **Origin includes both scheme and port**; additionally, an iframe `sandbox` can create a separate origin. And even when same-origin, JavaScript must still respect other restrictions such as CSP, API permission policies, and sandbox.

### 3.2. Cross-origin: a Window reference does not equal DOM read permission

When an iframe is at `https://partner.example.test`:

```html
<iframe id="partner" src="https://partner.example.test/" title="Partner"></iframe>
```

The parent page can obtain a `contentWindow` **reference**, but that does not grant access to all of its content:

```js
const frame = document.querySelector('#partner');
const otherWindow = frame.contentWindow; // Reference can be obtained

try {
  console.log(otherWindow.document.body.innerText);
} catch (error) {
  console.error(error.name); // Usually "SecurityError"
}
```

In many browsers, `iframe.contentDocument` returns `null` if the document is cross-origin; accessing `iframe.contentWindow.document` typically throws a `SecurityError`. Exact symptoms may vary, but **there is no cross-origin DOM read access**—that is the key rule to remember.

| Operation from page A on iframe B | Same origin | Cross-origin |
|---|---|---|
| Get `iframe.contentWindow` reference | Yes | Yes |
| Read `contentWindow.document` and query elements | Usually allowed | Blocked by SOP |
| Read/modify `input` values in document B | Usually allowed | Blocked by SOP |
| Attach event listeners to elements in document B | Usually allowed | Blocked by SOP |
| Call `contentWindow.postMessage(...)` | Yes | Yes |
| Arbitrarily read `contentWindow.location.href` | Yes | Restricted |
| Navigate a window/iframe with a reference | Usually possible | Possible under certain conditions; subject to anti-abuse restrictions |
| Read/modify `localStorage` of origin B via document A | Not a general permission | No |

For a cross-origin window, the browser exposes only **a small set** of safe or specially defined methods/properties (for instance `postMessage`). Do not infer that "obtaining `Window` means reading `document`", and do not design security around the ability to navigate a cross-origin window.

### 3.3. Two-way isolation

SOP applies in both directions: a cross-origin iframe cannot arbitrarily read the parent page's DOM, and the parent page cannot arbitrarily read the iframe's DOM.

Inside the iframe's script:

```js
try {
  console.log(window.parent.document.title);
} catch (error) {
  console.log('Cannot read cross-origin parent DOM:', error.name);
}
```

The browser may allow the iframe to know limited information about related windows and send messages to them. **Being embedded** does not mean the iframe is trusted; **succeeding in embedding** also does not grant permission to read the parent page's DOM.

## 4. CORS does not unlock an iframe's DOM

SOP and CORS are related, but they govern different behaviors:

| Mechanism | Primary question |
|---|---|
| **DOM isolation in SOP** | Is a script from origin A allowed to directly read or modify a `document` from origin B? |
| **CORS** | Is JavaScript from origin A allowed to read an **HTTP response** from origin B via `fetch`/`XMLHttpRequest`? |
| **`SameSite` cookie** | Does the browser send cookies in a same-site/cross-site context? |
| **CSP `frame-ancestors`** | Does page B allow page A to **embed B in an iframe**? |
| **Iframe `sandbox`** | Which permissions are granted or stripped from the iframe? |

An API at origin B may return:

```http
Access-Control-Allow-Origin: https://app.example.test
```

This can allow a script from `https://app.example.test` to read **the response of a valid CORS request**. It does **not** make the following valid when the iframe belongs to origin B:

```js
// Still blocked by SOP if the iframe contains a cross-origin document:
document.querySelector('iframe').contentWindow.document.body;
```

You must also distinguish **a request being sent** from **a response being read**: some cross-origin requests can reach the server even when JavaScript is later blocked by CORS from reading the response. If an endpoint changes state, the server still needs authentication, authorization, and CSRF protection. CORS does not replace these checks.

## 5. postMessage: an intentional communication channel across origins

DOM isolation does not require frames to remain silent toward each other. Browsers support `window.postMessage` so windows holding a reference can pass **structured copies of data** across origin boundaries without granting DOM access.

A parent page at `https://app.example.test` sends a request to an iframe at `https://pay.example.test`:

```js
const iframe = document.querySelector('#payment-frame');
const paymentOrigin = 'https://pay.example.test';

iframe.contentWindow.postMessage(
  { type: 'REQUEST_STATUS', requestId: 'req-123' },
  paymentOrigin
);
```

The iframe receives and responds after verifying the sender:

```js
const appOrigin = 'https://app.example.test';

window.addEventListener('message', (event) => {
  if (event.origin !== appOrigin) return;
  if (event.source !== window.parent) return;
  if (!event.data || event.data.type !== 'REQUEST_STATUS') return;
  if (typeof event.data.requestId !== 'string') return;

  const reply = {
    type: 'STATUS_RESULT',
    requestId: event.data.requestId,
    status: 'pending',
  };
  event.source.postMessage(reply, event.origin);
});
```

The parent page handles the response:

```js
window.addEventListener('message', (event) => {
  if (event.origin !== paymentOrigin) return;
  if (event.source !== iframe.contentWindow) return;
  if (!event.data || event.data.type !== 'STATUS_RESULT') return;
  if (typeof event.data.requestId !== 'string') return;

  // Match the generated requestId; do not treat the message as
  // final proof of payment without server-side verification.
  console.log(event.data);
});
```

**Security rules:**

1. Use a specific `targetOrigin` instead of `'*'` whenever the destination origin is known. This ensures the browser only delivers the message to a window matching that origin at delivery time.
2. On the receiving side, check **`event.origin`** (the sender's origin when the message was sent) and **`event.source`** (the sending window reference). Checking only a `type` field is insufficient.
3. Validate the shape, types, and value bounds of `event.data`. Do not pass data from a message directly into `innerHTML`, navigation URLs, or business operations.
4. If the message has a `requestId`/nonce, match it against pending requests to avoid confusion with stale results, results from other windows, or unexpected events.
5. Do not treat `postMessage` as verification of user identity or transaction success; the backend must verify true permissions and state.

**Note:** `event.origin` identifies the origin at the time the message was sent; a window could navigate to another origin afterward. For iframes whose origin is not established (e.g., a sandbox creating an opaque origin), blindly accepting all messages from origin `"null"` is dangerous because many unrelated contexts share this same string. Design a protocol that restricts privileges and verifies the source with another appropriate mechanism.

## 6. Iframe sandbox: stronger isolation even with the same URL

The `sandbox` attribute places additional restrictions on an iframe, potentially blocking script execution, blocking form submissions, restricting navigation, and causing the document to be treated as having an **opaque origin**:

```html
<!-- No permissions declared: sandbox applies default restrictions -->
<iframe src="/untrusted.html" sandbox title="Restricted content"></iframe>

<!-- Allow scripts to run, while still withholding allow-same-origin -->
<iframe
  src="/widget.html"
  sandbox="allow-scripts"
  title="Untrusted widget">
</iframe>
```

In the second example, the URL may be on the **same host** as the parent page, yet the sandboxed document's origin is isolated. Scripts in the iframe can run, but cannot naturally read the parent page's DOM, and the parent page cannot naturally read the iframe's DOM.

**Caution with the `allow-scripts` + `allow-same-origin` pair:** if embedding a document that shares the same origin as the parent page, this combination can allow the iframe's content to remove the sandbox attribute and reload itself, significantly weakening isolation. For untrusted HTML that needs to execute scripts, consider **hosting it on a separate origin** and granting permissions as needed.

Other cases to remember:

| Embedding/creation method | Origin boundary to consider |
|---|---|
| `<iframe src="/page.html">` | Usually same-origin with the parent page if scheme/host/port match and no special sandbox applies |
| `<iframe src="https://other.example.test">` | Cross-origin |
| `<iframe srcdoc="...">` | Usually inherits the embedding page's origin, unless sandbox or another mechanism changes it |
| `<iframe src="/page.html" sandbox="allow-scripts">` | Allowed to run scripts, but usually has an opaque origin due to lacking `allow-same-origin` |
| `data:text/html,...` | Usually has an opaque origin, not treated as same-origin with the creating page |

`document.domain` is a legacy mechanism that once allowed certain related pages to relax origin restrictions under specific conditions. It is **deprecated**, does not behave consistently across APIs, and should not be used to build new architectures. Instead, organize data through controlled APIs or `postMessage` communication.

## 7. How does DOM isolation relate to other web defenses?

### 7.1. XSS can operate inside the allowed boundary

SOP protects an origin from scripts originating from **other origins**; however, if application A has an XSS vulnerability, malicious script can run **inside origin A itself** and hold the privileges of page A. The script can then read the DOM, extract data from the UI, or send requests using the active session.

For example, when you only need to display a string:

```js
titleElement.textContent = externalTitle; // Display as text
// titleElement.innerHTML = externalTitle; // XSS risk if unsanitized
```

Defenses must reside in the application: context-appropriate output encoding, a sanitizer when HTML is genuinely needed, avoiding dangerous DOM sinks, server-side data validation, and restricting scripts with CSP. Where browsers support it, **Trusted Types** also helps control strings passed to certain XSS-prone DOM sinks:

```http
Content-Security-Policy: require-trusted-types-for 'script'
```

Trusted Types is not supported identically across all browsers and does not replace secure data handling design. `HttpOnly` prevents JavaScript from directly reading cookies, but does not neutralize XSS's ability to send requests in the user's session.

### 7.2. Clickjacking is an issue of embedding rights and user interaction

Cross-origin DOM isolation does not by default forbid an attacker's page from **embedding** another page inside an iframe. An attacker can place the iframe inside an interface that tricks the user into clicking, even though their script cannot read the DOM inside. A page must restrict who is allowed to embed it:

```http
Content-Security-Policy: frame-ancestors 'none'
X-Frame-Options: DENY
```

If there are legitimate embedding partners, configure `frame-ancestors` with specific allowed origins instead of `'none'`. The `frame-ancestors` directive must be sent via an **HTTP response header**; it does not work when declared only via a `<meta http-equiv>` tag. `X-Frame-Options` is a more limited compatibility layer. Browsers check these policies **before or during the embedding process**; SOP remains a separate mechanism governing DOM access after embedding.

### 7.3. CSRF still exists even when the DOM cannot be read

A malicious page can send certain requests to another origin using a form or other means, even without reading the DOM/response. If the browser attaches valid cookies and the endpoint has state-changing side effects, the server needs CSRF defenses using tokens, appropriate `Origin`/Fetch Metadata checks, `SameSite`, and authentication/authorization. CORS and DOM isolation do not replace these checks.

### 7.4. Cross-origin isolation does not mean "opening the DOM"

The following policies often appear together in browser security but have different goals:

| Mechanism | Primary goal |
|---|---|
| **SOP / DOM isolation** | Restrict scripts from origin A from directly accessing the DOM of origin B |
| **CORS** | Grant cross-origin HTTP response read access for compliant API requests |
| **CSP `frame-ancestors` / `X-Frame-Options`** | Restrict which websites may embed a page |
| **Iframe `sandbox`** | Restrict privileges of embedded content and potentially assign an opaque origin |
| **COOP** (`Cross-Origin-Opener-Policy`) | Control relationships between windows and browsing context groups, reducing certain cross-origin interactions |
| **COEP** (`Cross-Origin-Embedder-Policy`) | Enforce conditions on embedding/loading cross-origin resources, supporting cross-origin isolated contexts |
| **Site isolation** | Browser mechanism that can separate processes to reduce the impact of implementation bugs |

A document with `crossOriginIsolated === true` after meeting COOP/COEP requirements **still cannot automatically read the DOM of a cross-origin document**. Cross-origin isolation enables certain features and provides additional protection; it does not remove SOP.

## 8. Hands-on: observing DOM isolation with two iframe origins

**Goal:** Use the same iframe content loaded from two different ports, observing when `contentWindow.document` can be read and when messages must be exchanged via `postMessage`. Requires Node.js, with no external libraries.

### Step 1 — Create `demo.cjs`

```js
const http = require('node:http');

const childHtml = `<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>Child frame</title></head>
<body>
  <h2 id="secret">Demo data inside iframe DOM</h2>
  <script>
    window.addEventListener('message', (event) => {
      if (event.origin !== 'http://localhost:3000') return;
      if (event.source !== window.parent) return;
      if (!event.data || event.data.type !== 'ASK_SUMMARY') return;

      event.source.postMessage(
        {
          type: 'SUMMARY',
          text: document.getElementById('secret').textContent,
        },
        event.origin
      );
    });
  </script>
</body>
</html>`;

const parentHtml = `<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>DOM isolation demo</title></head>
<body>
  <h1>Same-Origin Policy: DOM isolation</h1>
  <button id="same">Same-origin iframe (:3000)</button>
  <button id="cross">Cross-origin iframe (:4000)</button>
  <button id="read" disabled>Read DOM directly</button>
  <button id="send" disabled>Ask via postMessage</button>
  <p>Wait for the iframe to finish loading before trying.</p>
  <iframe
    id="child"
    src="http://localhost:4000/child"
    title="Test iframe"
    width="500"
    height="120"></iframe>
  <pre id="result" aria-live="polite"></pre>
  <script>
    const frame = document.getElementById('child');
    const result = document.getElementById('result');
    const readBtn = document.getElementById('read');
    const sendBtn = document.getElementById('send');
    const show = (message) => { result.textContent = message; };

    function switchFrame(url) {
      readBtn.disabled = true;
      sendBtn.disabled = true;
      frame.src = url;
      show('Loading ' + url);
    }

    frame.addEventListener('load', () => {
      readBtn.disabled = false;
      sendBtn.disabled = false;
      show('Iframe loaded from ' + new URL(frame.src).origin);
    });

    document.getElementById('same').addEventListener('click', () => {
      switchFrame('http://localhost:3000/child');
    });
    document.getElementById('cross').addEventListener('click', () => {
      switchFrame('http://localhost:4000/child');
    });

    readBtn.addEventListener('click', () => {
      try {
        const childDocument = frame.contentWindow.document;
        const value = childDocument.getElementById('secret').textContent;
        show('Direct read succeeded: ' + value);
      } catch (error) {
        show('DOM isolation blocked: ' + error.name);
      }
    });

    sendBtn.addEventListener('click', () => {
      const targetOrigin = new URL(frame.src).origin;
      frame.contentWindow.postMessage({ type: 'ASK_SUMMARY' }, targetOrigin);
      show('Sent ASK_SUMMARY; waiting for response.');
    });

    window.addEventListener('message', (event) => {
      const expectedOrigin = new URL(frame.src).origin;
      if (event.source !== frame.contentWindow) return;
      if (event.origin !== expectedOrigin) return;
      if (!event.data || event.data.type !== 'SUMMARY') return;
      if (typeof event.data.text !== 'string') return;
      show('Received via postMessage: ' + event.data.text);
    });
  </script>
</body>
</html>`;

function sendHtml(res, html) {
  res.writeHead(200, {
    'Content-Type': 'text/html; charset=utf-8',
    'Cache-Control': 'no-store',
  });
  res.end(html);
}

http.createServer((req, res) => {
  if (req.url === '/') return sendHtml(res, parentHtml);
  if (req.url === '/child') return sendHtml(res, childHtml);
  res.writeHead(404);
  res.end('Not found');
}).listen(3000, () => console.log('Parent: http://localhost:3000'));

http.createServer((req, res) => {
  if (req.url === '/child') return sendHtml(res, childHtml);
  res.writeHead(404);
  res.end('Not found');
}).listen(4000, () => console.log('Child: http://localhost:4000/child'));
```

Run it:

```sh
node demo.cjs
```

Open `http://localhost:3000` and enable **Developer Tools → Console**. Using the buttons, you can see that the iframe renders the same content whether accessed from port `3000` or `4000`.

### Step 2 — Compare DOM access

1. Select **Same-origin iframe (:3000)**, wait for it to finish loading, then select **Read DOM directly**. The parent reads the `h2` content inside the iframe.
2. Select **Cross-origin iframe (:4000)**, wait for it to finish loading, then select **Read DOM directly**. The parent is denied by the browser; the message usually includes `SecurityError`. Both pages still display normally.
3. In **Cross-origin (:4000)** mode, select **Ask via postMessage**. The iframe checks the sender and actively returns the content to the parent; the parent verifies `event.origin` and `event.source` before using it.
4. Switch back to **Same-origin (:3000)** mode: both direct reading and `postMessage` work. `postMessage` is not limited to cross-origin cases.

| Case | Can parent read DOM directly? | Can `postMessage` exchange data? |
|---|---|---|
| Parent `http://localhost:3000`, iframe `http://localhost:3000/child` | Yes | Yes |
| Parent `http://localhost:3000`, iframe `http://localhost:4000/child` | No | Yes, when both sides handle the message |

**Why?** The two origins differ in **port**, which is enough for SOP to isolate the DOM. The browser still allows sending messages through an intentional API; in the lab, the iframe chooses to share a mock string via `postMessage`.

### Step 3 — Try sandbox and predict the result

Add the `sandbox="allow-scripts"` attribute to the iframe tag in `parentHtml`, save, and re-run the demo. Even when selecting `http://localhost:3000/child`, direct DOM reading is expected to be blocked because the iframe is assigned an opaque origin. Observe the Console/Network and explain why **a same-origin URL does not always guarantee a same-origin document**.

In this sandboxed variant, the origin of messages sent **from** the iframe may be `"null"`; because the lab's parent code requires the origin to match port 3000 or 4000, it will ignore the response. This is intentional behavior of the origin verification mechanism. **Do not modify the lab to blindly accept any `event.origin === "null"`**; to communicate with a sandbox that has an opaque origin, you must design an appropriate protocol and verify the source/context more strictly.

### Step 4 — Distinguish Console from page script privileges

In DevTools, a user can switch the **JavaScript execution context** to the iframe to run `document.querySelector('#secret')` directly inside the iframe. The fact that a debugging tool lets the device owner inspect each frame's content **does not mean** the parent page's script can bypass SOP to read a cross-origin frame's DOM. When diagnosing, record which context a statement is running in.

## 9. Troubleshooting DOM isolation issues

When encountering messages like “Blocked a frame with origin ... from accessing a cross-origin frame”, follow these steps:

1. **Record both origins accurately**: scheme, hostname, and port of the running script and the target document. Do not infer from registrable domain or path.
2. **Check the script's execution context**: parent, iframe, popup, or tab; identify which frame is selected in DevTools.
3. **Check sandbox and special URLs**: `srcdoc`, `about:blank`, `data:`, and `sandbox` can produce counterintuitive results.
4. **Clarify the actual requirement**: reading the DOM itself, reading data from an API, or receiving a notification from an iframe? Choose an API/server or `postMessage` when cross-origin.
5. **Do not try to fix it with CORS** if what is blocked is `contentWindow.document`. CORS is for `fetch` responses and does not grant cross-origin DOM permissions.
6. **Check embedding policies separately**: if the iframe does not load, inspect CSP `frame-ancestors` and `X-Frame-Options`; it may be an embedding failure before even reaching the DOM step.
7. **Secure the message receiver**: verify `event.origin`, `event.source`, and payload; on the server, still enforce authentication, authorization, and CSRF protection.

### Common misconceptions

| Claim | Correction |
|---|---|
| “Two subdomains belong to the same company, so they can read each other's DOM.” | Same organization or same site does not mean same origin |
| “Adding `Access-Control-Allow-Origin: *` will let me read the iframe DOM.” | CORS does not unlock reading `contentWindow.document` |
| “`iframe.contentWindow` exists, meaning all properties can be read.” | A cross-origin `Window` only exposes a restricted set of operations |
| “An iframe with a relative path can always be read.” | Sandbox can create an opaque origin, separating it from the parent |
| “If the DOM cannot be read, clickjacking is impossible.” | Content can still be embedded and users can still be tricked into interacting |
| “If `event.data.type` matches, the message is safe.” | You must verify origin, source, structure, and business meaning |
| “Enabling COOP/COEP grants cross-origin DOM access.” | Cross-origin isolation does not remove SOP |

## 10. Self-check questions

**1.** A parent at `https://app.example.test` embeds iframe `https://support.example.test`. The two pages are same-site but cross-origin. Can the parent read `iframe.contentWindow.document`?  
**Answer:** No. Their hostnames differ, so SOP isolates the DOM.

**2.** Can a parent at `http://localhost:3000` and a child at `http://localhost:4000` directly read each other's DOM?  
**Answer:** No, because port is part of the origin. The two pages can exchange messages using `postMessage`.

**3.** Why might an iframe with `src="/child"` still disallow DOM reading if `sandbox="allow-scripts"` is enabled?  
**Answer:** A sandbox without `allow-same-origin` causes the document to be treated as an opaque origin, different from the parent's origin despite sharing the URL host/port.

**4.** Does a CORS header allowing origin A make an iframe at origin B same-origin with A?  
**Answer:** No. CORS grants permission to read HTTP responses for matching API requests; it does not change the origin or DOM access permissions of the iframe.

**5.** Why must you check both `event.origin` and `event.source` when receiving `postMessage`?  
**Answer:** To restrict both the trusted origin and the expected window; additionally, data must be validated and messages must not be treated as proof of business authentication.

**6.** Is SOP blocking cross-origin DOM reading sufficient to prevent XSS, CSRF, and clickjacking?  
**Answer:** No. XSS can run inside the affected origin; CSRF can abuse requests carrying cookies; clickjacking exploits page embedding. You need CSP/Trusted Types, CSRF protection, `frame-ancestors`/`X-Frame-Options`, and corresponding server-side controls.

## Summary

**DOM isolation** is a boundary of the Same-Origin Policy: JavaScript is permitted to manipulate the DOM of same-origin documents under appropriate conditions, while direct access to the DOM of cross-origin documents is restricted by the browser. For both sides to cooperate, use CORS-enabled APIs when HTTP data is needed or `postMessage` with source verification when communication between frames is needed. Origins, sandboxes, embedding policies, and security headers must be evaluated separately; alongside this, the application must still prevent XSS, CSRF, clickjacking, and enforce authentication and authorization on the server.
