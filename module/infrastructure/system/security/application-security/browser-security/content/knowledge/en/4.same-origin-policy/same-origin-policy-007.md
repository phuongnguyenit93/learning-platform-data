# Same-Origin Policy Exception

> **Chapter:** Same-origin policy  
> **Topic:** Same-origin policy exception — permitted cross-origin interactions, controlled data-sharing mechanisms, and limitations of the Same-Origin Policy (SOP).  
> **Scope:** SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY. This lesson places SOP within the security model across browsers, origins, cookies, and web applications; connecting to CORS, iframes, cookies, browser isolation, and defenses against XSS, CSRF, and clickjacking.

## Learning Objectives

After completing this lesson, you will be able to:

1. Explain why **SOP does not mean forbidding every cross-origin request**.
2. Classify cross-origin activities into **writes/sending requests**, **embedding resources**, and **reading data**.
3. Identify legitimate interactions such as navigation, HTML forms, `<img>`, classic `<script>`, iframes, and a subset of `Window` APIs.
4. Explain the roles of **CORS**, **postMessage**, `crossorigin`, and canvas tainting, while distinguishing response read access from DOM read access.
5. Understand **origin inheritance**, **opaque origins**, and the deprecated `document.domain` mechanism.
6. Identify risks of JSONP, third-party scripts, CSRF, XS-Leaks, clickjacking, and overly permissive CORS configurations.
7. Verify behaviors independently in DevTools and select corresponding defenses.

## 1. SOP is an access-control rule, not a ban on all connections

For HTTP(S) URLs, an **origin** is identified by three components:

```text
origin = (scheme, host, port)

https://app.example.com:443/profile
        |        |         |
      scheme     host      port

https://app.example.com    ≡ https://app.example.com:443
https://app.example.com    ≠ https://api.example.com
https://app.example.com    ≠ http://app.example.com
https://app.example.com    ≠ https://app.example.com:8443
```

The **Same-Origin Policy (SOP)** is a set of rules enforced by browsers to prevent one origin from arbitrarily **reading or manipulating** another origin's data. The rules depend on resource type and API; there is no simple rule stating "cross-origin means no connection."

For example, a page at `https://news.example` can link a user to `https://bank.example`. That is essential for the web. Browsers can also load images, CSS, or scripts from other servers. However, JavaScript on the news page is not permitted by default to read the DOM, account data, or private API responses of the bank.

Therefore, when discussing **SOP exceptions**, distinguish three categories:

- **Inherently permitted interactions:** navigation, certain request types, resource embedding, and restricted operations on cross-origin windows.
- **Controlled sharing:** a server granting response read permission via CORS, or two windows intentionally exchanging messages via `postMessage`.
- **Special origin cases / legacy mechanisms:** `about:blank`, `srcdoc`, `blob:`, `data:`, sandboxed iframes, and `document.domain`.

Not all of these are "SOP bypass exceptions" in the same sense. Each has its own principles and limits.

### Three core questions

For any cross-origin interaction, ask in order:

1. **Can the request be sent or the resource loaded?**
2. **Can JavaScript read the response, DOM, or detailed data?**
3. **Does the server allow that action under authentication and authorization?**

A "Yes" to question 1 **does not imply** a "Yes" to question 2 or 3.

## 2. Big picture: what cross-origin interactions can still do

| Activity | Can happen cross-origin? | Does calling JS read full target data? | Related controls |
|---|---|---|---|
| Clicking `<a href>` to another website | Usually yes | Does not automatically gain read access to the opened page | Navigation policy, `noopener`, COOP |
| Submitting an HTML `<form>` to another origin | Usually yes | Does not thereby read cross-origin DOM/response | CSRF token, SameSite, Origin check |
| Loading an image with `<img>` | Usually yes | Cannot read pixels via canvas by default | CORS with `crossorigin`, CORP, CSP |
| Loading a classic script with `<script src>` | Usually yes | **Loaded script runs in the embedding page's context** | CSP, source control, SRI |
| Loading a stylesheet with `<link rel=stylesheet>` | Usually yes | Cannot read CSS rules via CSSOM by default | CORS/CSSOM, CSP |
| Embedding a document with `<iframe>` | Possible | Cannot directly read cross-origin DOM | SOP, `frame-ancestors`, sandbox |
| `fetch()` to a cross-origin API | Can send requests per Fetch/CORS | Only when satisfying the corresponding read mechanism | CORS, credentials, server auth |
| `postMessage` to an iframe or popup | Yes | Receives only content explicitly placed in the message by the sender | `targetOrigin`, `event.origin`, schema validation |
| Reading `localStorage` of another origin | Not via standard APIs | No | Origin-bound storage; may be further partitioned |
| Directly reading DOM of a cross-origin iframe | No, except under valid origin/relaxation cases | No | SOP |
| Opening a WebSocket to a cross-origin server | Possible if other policies permit | Reads data the server actively sends on an accepted connection | `Origin` check, auth/authorization, CSP `connect-src` |

**General caveat:** CSP, COOP, COEP, CORP, iframe sandboxes, browser policies, request types, and server configurations can impose further restrictions. The table above describes common default behavior, not a guarantee that every URL or browser will allow it.

## 3. Cross-origin writes: sending a request differs from reading data

Certain "write" operations or actions affecting a server can be triggered from a page belonging to another origin. In traditional SOP terminology, this group is often called **cross-origin writes**.

### 3.1. Navigation and HTML forms

For instance, a cross-origin page can provide a link:

```html
<a href="https://account.example/settings">
  Open account page
</a>
```

Or submit a form:

```html
<form action="https://shop.example/account/preferences" method="POST">
  <input name="newsletter" value="off">
  <button type="submit">Save</button>
</form>
```

The browser can send the POST to `shop.example`, subject to navigation, cookie, and form policies. If the server relies solely on automatically attached session cookies without CSRF protection, the request can execute an unintended user action.

**Key point:** The browser allowing form submission **does not give the sending site's JavaScript permission to read the target page's DOM**. Nevertheless, the server may still have processed a state change.

Primary server-side defenses:

- Verify unpredictable **CSRF tokens** bound properly to the session/context.
- Validate `Origin`, with a `Referer` strategy if appropriate; do not treat these headers as the sole authentication method.
- Configure `SameSite=Lax` or `Strict` where compatible with business flows; understand that *same-site* does not mean *same-origin*.
- Use **Fetch Metadata** (`Sec-Fetch-Site`, `Sec-Fetch-Mode`, `Sec-Fetch-Dest`) as an additional signal to reject unwanted cross-site requests.
- Do not design state-changing actions via `GET`; continue enforcing authentication and authorization.

**Example:** `https://blog.example.com` and `https://account.example.com` are cross-origin yet same-site under schemeful site. If the blog could be controlled by a less-trusted party, `SameSite` alone is insufficient to defend against attacks originating from that subdomain.

### 3.2. Cross-origin writes can face additional restrictions

Do not equate "forms are usually allowed" with "every request reaches the server":

- Cookies may not be sent due to `SameSite`, `Secure`, or third-party policies.
- The target page may reject the request via authentication, authorization, or CSRF tokens.
- CSP `form-action` on the sending page, sandboxes, and certain navigation policies can block the action.
- Certain cross-origin Fetch/XHR requests must pass a **CORS preflight** before the actual request is sent.

When diagnosing, distinguish **browser blocks sending**, **browser blocks reading**, and **server rejects**.

## 4. Cross-origin embeds: being able to load does not mean being able to read

The web works because pages can embed resources from multiple origins. Permitted embedding cases are a frequent source of confusion about SOP.

### 4.1. Images and canvas: image loads, pixel reading may be blocked

Page `https://app.example.com` can embed an image:

```html
<img src="https://cdn.example.net/banner.png" alt="Banner">
```

The image can render on the page; however, if JavaScript draws a cross-origin image **not granted appropriate read permissions** onto a canvas, the canvas is typically marked **tainted** and pixel-reading APIs are blocked.

```js
const img = new Image();
img.src = 'https://cdn.example.net/banner.png';

img.onload = () => {
  const canvas = document.createElement('canvas');
  canvas.width = img.naturalWidth;
  canvas.height = img.naturalHeight;

  const ctx = canvas.getContext('2d');
  ctx.drawImage(img, 0, 0);

  try {
    const pixels = ctx.getImageData(0, 0, 1, 1);
    console.log(pixels.data);
  } catch (error) {
    console.log(error.name); // Usually SecurityError
  }
};
```

If the image owner wants to permit pixel processing from another origin, CORS can be used:

```html
<img
  src="https://cdn.example.net/banner.png"
  crossorigin="anonymous"
  alt="Banner">
```

The image server must return appropriate CORS headers, for example:

```http
Access-Control-Allow-Origin: https://app.example.com
Vary: Origin
```

Once the image **actually loads successfully in CORS mode**, the canvas can remain origin-clean. Adding the `crossorigin` attribute on the client alone is insufficient if the server does not allow it. Set `crossOrigin` in JavaScript **before** assigning `src`.

The same principle applies to certain video, SVG, and other sources when used in canvas; exact rules depend on resource type and API.

### 4.2. Classic scripts: a critically important special case

A page can load a **classic script** from another origin:

```html
<script src="https://cdn.partner.example/widget.js"></script>
```

If the script is loaded and executed, it **executes inside the environment of the embedding page**. It can read the DOM, manipulate the UI, and call APIs that the page's legitimate scripts are permitted to use.

Therefore, loading a cross-origin classic script **does not isolate the script's privileges to the CDN's origin**. This is a decision to trust third-party code. Risk-mitigation measures include:

- Load scripts only from vetted providers and under an appropriate CSP policy.
- Use **Subresource Integrity (SRI)** for static assets with stable hashes when appropriate; review corresponding CORS/crossorigin policies.
- Restrict tag manager tools and scripts capable of dynamically injecting arbitrary scripts.
- When an execution boundary is truly needed for lower-trust code/HTML, use an **iframe on a separate origin**, sandboxing, and a constrained `postMessage` protocol.

**Distinguish from module scripts:** ES modules loaded cross-origin via the standard module mechanism normally require **CORS**. Do not blindly apply non-CORS classic script rules to `<script type="module">` or `import()`.

### 4.3. CSS, fonts, and stylesheet rules

Cross-origin stylesheets can usually be applied via:

```html
<link rel="stylesheet" href="https://cdn.example.net/ui.css">
```

Yet JavaScript is not automatically permitted to read all CSSOM details such as `sheet.cssRules` of a cross-origin stylesheet. Access can raise a `SecurityError` if the resource lacks appropriate CORS permission. **Applying CSS visual styling** and **reading CSS rule contents** are two distinct capabilities.

Fonts loaded cross-origin via CSS have their own CORS requirements; some resource types behave differently from classic `<img>` or classic `<script>`. When a resource fails to load, check DevTools to identify whether it is a CORS, CSP, MIME, CORP, or ordinary network error.

### 4.4. Iframes: embedding does not grant full DOM rights

```html
<iframe
  id="help"
  src="https://help.partner.example/faq"
  title="Help"></iframe>
```

If the target server permits framing, the iframe can appear. However, `https://app.example.com` cannot read by default:

```js
const help = document.getElementById('help');

try {
  console.log(help.contentWindow.document.body.innerText);
} catch (error) {
  console.error('SOP blocked DOM read:', error.name);
}
```

The embedded page can protect itself against clickjacking using response headers:

```http
Content-Security-Policy: frame-ancestors 'none'
X-Frame-Options: DENY
```

Important distinctions:

| Policy | Set by | Controls |
|---|---|---|
| CSP `frame-src` | Parent page | Which sources the parent page may load iframes from |
| CSP `frame-ancestors` | Child/target page | Which pages are allowed to embed the child page |
| `X-Frame-Options` | Child/target page | Embedding permission on supporting browsers, with fewer options |
| `sandbox` on iframe | Parent page | Which capabilities are restricted for the document inside the iframe |

SOP restricts DOM read access; **it is not a complete anti-framing mechanism**.

## 5. Cross-origin reads: CORS enables conditional sharing

By default, a script at `https://app.example.com` cannot freely read responses from the API `https://api.example.com` using `fetch()`. **CORS (Cross-Origin Resource Sharing)** provides a mechanism for the API to inform the browser that certain origins are allowed to read the resource.

### 5.1. Cross-origin GET request example

```js
const response = await fetch('https://api.example.com/catalog');
const items = await response.json();
console.log(items);
```

If the API permits the application to read:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.com
Vary: Origin
Content-Type: application/json

[{"id":1,"name":"Notebook"}]
```

When CORS conditions and other policies are satisfied, JavaScript reads the JSON.

**CORS unlocks reading responses for CORS-controlled requests. It does not grant permission to read the DOM of a `https://api.example.com` iframe, does not grant access to that origin's `localStorage`, and does not change business authorization on the server.**

### 5.2. Preflight: some requests are sent first, others are blocked

Certain cross-origin requests outside the CORS-safelisted group must be checked beforehand using `OPTIONS`. For example:

```js
await fetch('https://api.example.com/orders', {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({ productId: 17 }),
});
```

Typical preflight:

```http
OPTIONS /orders HTTP/1.1
Origin: https://app.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type
```

If the API responds:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Methods: POST
Access-Control-Allow-Headers: Content-Type
Vary: Origin
```

The browser can proceed to send the actual POST. If the preflight fails, **the intended POST request following the preflight** is not sent in this flow.

Conversely, a simple GET request may have already reached the server before the browser determines the response cannot be read due to CORS. Thus, **CORS is neither an anti-CSRF barrier nor a server authorization system**.

### 5.3. Credentials and CORS configuration

Example of an API requiring cross-origin session cookies:

```js
const response = await fetch('https://api.example.com/me', {
  credentials: 'include',
});
```

The API usually needs to respond with:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
```

Do not use `Access-Control-Allow-Origin: *` alongside `Access-Control-Allow-Credentials: true` expecting the browser to let JavaScript read credentialed responses. Whether cookies are actually sent also depends on `Domain`, `Path`, `Secure`, `SameSite`, and third-party cookie policies.

For servers with multiple valid origins, use an exact allowlist:

```js
// Server-side pseudocode, applied to CORS requests from browsers:
const allowedOrigins = new Set([
  'https://app.example.com',
  'https://admin.example.com',
]);

const requestingOrigin = request.headers.origin;

if (allowedOrigins.has(requestingOrigin)) {
  response.setHeader('Access-Control-Allow-Origin', requestingOrigin);
  response.setHeader('Vary', 'Origin');
}

// Still must enforce authentication, authorization, and CSRF protection independently.
```

Do not unconditionally reflect every received `Origin`. Do not assume requests lacking an `Origin` header are safe. Non-browser HTTP clients can call APIs directly, so **CORS cannot replace server-side permission checks**.

### 5.4. `mode: 'no-cors'` is not a workaround

```js
const response = await fetch('https://api.example.com/private', {
  mode: 'no-cors',
});

console.log(response.type); // Usually "opaque"
```

In normal cases, JavaScript cannot read the body/headers of an **opaque response**. `no-cors` restricts how requests can be sent and what response type can be observed; it is not a feature to disable SOP.

## 6. Cross-origin Window: certain restricted operations still exist

Two cross-origin windows or frames can hold references to each other, yet the cross-origin `Window` API is heavily restricted.

Certain operations are commonly allowed within specific bounds:

- Calling `postMessage()` to send intentional messages.
- Observing restricted properties such as `closed` in appropriate situations.
- Using `focus()` or `blur()` when permitted by the browser.
- Navigating certain windows by **writing** `location` subject to navigation and sandbox rules; this **does not** grant permission to **read** a cross-origin `location.href`.
- Referencing certain window relationships such as `parent` or `top` without thereby gaining access to the content inside.

For example:

```js
const popup = window.open(
  'https://login.partner.example/authorize',
  'partner-login'
);

if (popup) {
  // Can send a message once the partner is ready to receive.
  popup.postMessage(
    { type: 'HELLO' },
    'https://login.partner.example'
  );

  // Cannot freely read popup.document when the popup is cross-origin.
}
```

Do not assume `window.open()` always succeeds: popup blockers may prevent it. **Cross-Origin-Opener-Policy (COOP)** and link attributes like `rel="noopener"` can sever the `opener` relationship or affect references.

When opening a link that does not need to interact with the original tab, use:

```html
<a href="https://partner.example" target="_blank" rel="noopener noreferrer">
  Open partner page
</a>
```

Supported API details can vary by browser version; **do not build systems assuming arbitrary manipulation of cross-origin windows**.

## 7. postMessage: communicating across origins without breaking SOP

`window.postMessage()` is the platform-designed mechanism for parent–iframe or cross-origin popup communication.

### 7.1. Sending data with a specific `targetOrigin`

Suppose frontend `https://app.example.com` embeds widget `https://widget.partner.example`.

**Parent page:**

```html
<iframe
  id="partner-widget"
  src="https://widget.partner.example/panel"
  title="Partner">
</iframe>
```

```js
const frame = document.querySelector('#partner-widget');
const expectedOrigin = 'https://widget.partner.example';

function askForHeight() {
  frame.contentWindow.postMessage(
    { type: 'GET_HEIGHT', requestId: 'height-1' },
    expectedOrigin
  );
}

window.addEventListener('message', (event) => {
  if (event.origin !== expectedOrigin) return;
  if (event.source !== frame.contentWindow) return;

  const message = event.data;
  if (
    !message ||
    message.type !== 'HEIGHT' ||
    message.requestId !== 'height-1' ||
    !Number.isInteger(message.value) ||
    message.value < 100 ||
    message.value > 1200
  ) {
    return;
  }

  frame.style.height = String(message.value) + 'px';
});
```

**Widget page:** upon receiving `GET_HEIGHT`, it must verify `event.origin === 'https://app.example.com'` and the message structure; if satisfied, it replies using `event.source.postMessage(payload, 'https://app.example.com')`.

### 7.2. Security principles

1. **Sender** uses an exact `targetOrigin` when sending sensitive data; avoid `'*'` unless a special scenario genuinely requires it and risks have been assessed.
2. **Receiver** checks `event.origin`, and `event.source` when binding communication to a specific window.
3. Validate data types, schema, size bounds, and values of `event.data`. Do not pass messages directly into `innerHTML` or use them as unchecked commands.
4. If the widget can navigate, remember that `event.origin` describes the origin at **the time the message was sent**, while the window object may have navigated afterward; maintain session/protocol checks where needed.
5. Do not accept `event.origin === 'null'` as an identity credential for all sandboxed iframes: multiple opaque origins can serialize to the string `"null"`.

`postMessage` **does not share DOM or storage on its own**. It gives each party control over what information is published through messages.

## 8. Legacy exception: `document.domain` and origin relaxation

Historically, applications on two subdomains could attempt to relax DOM constraints by setting `document.domain` to a common parent domain. For example, documents at:

```text
https://app.example.com
https://reports.example.com
```

might once have used, **on both sides**:

```js
// Historical example for recognizing legacy code.
// DO NOT apply to new architectures or features.
document.domain = 'example.com';
```

On older browsers/contexts supporting this technique, both documents actively setting a valid parent domain could allow **certain DOM-related same-origin checks** between the two pages to be relaxed. This historical mechanism has quirks, including affecting port comparisons when the setter is invoked.

However, there are major limitations:

- `document.domain` is **deprecated**; support and behavior depend on the browser and isolation settings, and some environments disallow it or render the setter a no-op.
- **Both sides** must satisfy the condition; one page changing alone is insufficient.
- Cannot arbitrarily be set to a public suffix like `com` or an invalid domain.
- Should not be expected to unlock `localStorage`, `IndexedDB`, `BroadcastChannel`, `SharedWorker`, or other storage/messaging APIs.
- CSP, sandboxes, origin-keyed agent clusters, and other security mechanisms can block or restrict this approach.
- When a shared parent domain contains less-trusted subdomains, relaxing DOM access increases blast radius across applications.

**Modern alternative:** keep origins separated, use explicit CORS APIs for data that needs sharing, or use iframes + `postMessage` with source and schema validation. Do not build new features relying on `document.domain`.

## 9. Origin inheritance and opaque origins: cases that look like exceptions

Some documents do not derive a standard HTTP(S) origin from a visible URL. These are **origin-determination rules**, not mechanisms for arbitrarily granting privileges.

| Context | Typical origin behavior | Notes |
|---|---|---|
| Newly created `about:blank` | Usually inherits the origin of the creating/navigating document | Sandbox and creation context can alter the outcome |
| `srcdoc` iframe | Usually same-origin with the embedding page unless sandbox applies a separate origin | Not a safe place to render untrusted HTML without isolation |
| `blob:` URL | Tied to the origin of the environment that created the blob in normal cases | Subject to additional storage partitioning rules |
| `data:` page | Usually receives a fresh **opaque origin** | Do not treat serialized `"null"` as the same identity |
| `sandbox` iframe lacking `allow-same-origin` | Placed in a special/opaque origin context | Other permissions depend on sandbox tokens |
| `file:` | May vary by browser and context | Do not use local files to infer HTTP(S) website behavior |

### 9.1. Sandboxed iframes and origins

Example:

```html
<iframe
  sandbox="allow-scripts"
  src="https://untrusted.example/widget">
</iframe>
```

This iframe is allowed to execute scripts, yet because it **lacks** `allow-same-origin`, the document is given a special sandboxed origin. The fact that the URL in `src` looks like a familiar origin does not mean it retains that origin's full privileges.

Avoid combining `allow-scripts` and `allow-same-origin` when embedding **untrusted content on the same origin as the parent page**, as the document may find ways to bypass the sandbox effect in such configurations.

### 9.2. Opaque origins serialize to `null`

When an opaque origin is serialized as a string, the value is typically `"null"`. Two independent opaque origins can both serialize to `"null"` yet **do not become same-origin**.

In CORS communication, a request may carry:

```http
Origin: null
```

Servers should not blindly enable `Access-Control-Allow-Origin: null` for sensitive data. This value can come from many environments such as sandboxed documents and `data:` URLs, so it cannot identify a single trusted partner through the string `null` alone.

## 10. JSONP: a legacy approach exploiting cross-origin script loading

Before CORS became widespread, some systems used **JSONP (JSON with Padding)** to receive data from another origin.

The idea was that instead of returning raw JSON, the server returned a JavaScript function call:

```js
// Illustrating legacy JSONP response format from an old server:
receiveCatalog({ items: ['book', 'pen'] });
```

A page could load that endpoint as a classic script. Because loading cross-origin classic scripts is generally permitted, the data was passed into the callback.

However, JSONP has major security drawbacks:

- The endpoint is loaded **as JavaScript code**, carrying code execution risk inside the embedding page's origin.
- If the callback name or response is not strictly controlled, it can cause script injection.
- JSONP lacks an authorization mechanism equivalent to CORS; sensitive data is easily exposed if poorly designed.
- Unsuitable for modern applications requiring explicit contracts, authorization, and full HTTP methods.

**Recommendation:** for modern systems, use JSON APIs + CORS allowlists + authentication/authorization; treat JSONP solely as a legacy compatibility constraint slated for planned deprecation.

## 11. WebSocket: an exception easily overlooked in authentication design

WebSocket allows browsers to establish a bidirectional communication channel to a cross-origin server over its own protocol. WebSocket access control **differs from Fetch/CORS**: browsers do not automatically enforce `Access-Control-Allow-Origin` policies to protect WebSocket connections.

Client example:

```js
const ws = new WebSocket('wss://realtime.example.com/stream');

ws.addEventListener('message', (event) => {
  console.log('Message from server:', event.data);
});
```

During the handshake, browsers typically send an `Origin` header indicating the source page initiating the connection. **The WebSocket server must decide on its own whether to accept that origin**, while also validating cookies/tokens, authenticating the session, authorizing channels, and protecting sensitive operations.

If a server accepts any origin while relying on automatic session cookies for authorization, it can lead to **Cross-Site WebSocket Hijacking**. Validate `Origin` against an allowlist alongside genuine authentication/authorization; do not treat `Origin` as user proof. CSP `connect-src` on the client can restrict connection endpoints, yet does not replace server-side policy.

## 12. No "SOP exception" replaces application-level defenses

Allowing cross-origin resources or communication may be necessary, yet it also creates attack surface. Typical risks:

| Risk | Why is SOP insufficient? | Appropriate countermeasure |
|---|---|---|
| **XSS** | Malicious script runs right inside the legitimate origin, using the page's privileges | Contextual encoding, safe DOM APIs, sanitizer, CSP, Trusted Types |
| **CSRF** | Cross-origin requests can be sent; cookies may accompany them | CSRF tokens, SameSite, Origin/Fetch Metadata checks, authorization |
| **Clickjacking** | Cross-origin frames can render even when DOM cannot be read | CSP `frame-ancestors`, `X-Frame-Options`, action confirmation |
| **CORS leaks** | API grants overly broad read access or reflects origins | Exact allowlist, proper credentials handling, never drop server checks |
| **Compromised third-party scripts** | Cross-origin classic scripts run with the embedding page's privileges | Minimize script sources, CSP, SRI where appropriate, iframe isolation |
| **postMessage injection** | Message receiver trusts incoming data too readily | `event.origin`/`source`, schema validation, output encoding |
| **XS-Leaks** | Signals about resource state can leak via timing, load/error, size, or navigation behavior without reading body | SameSite, Fetch Metadata, isolation policies, consistent response design |
| **WebSocket hijacking** | WebSocket does not follow CORS automatically like Fetch | Origin check at handshake, server authentication and authorization |

### 12.1. What roles do CSP and Trusted Types play?

CSP is a complementary policy layer controlling resource loading sources and execution capabilities on a page:

```http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-RANDOM_PER_RESPONSE'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'
```

The nonce must be generated randomly for **each response** and applied to corresponding legitimate inline scripts; do not copy a static nonce into the application. This policy is an illustrative template and must be tuned to specific application resources and flows.

Trusted Types can require sensitive DOM sinks to accept only values produced by a valid policy, on supporting browsers:

```http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-html
```

This is a defense layer for **DOM XSS**. Trusted Types does not open or close cross-origin CORS read permissions, and does not replace using `textContent`, encoding, and context-aware sanitization.

### 12.2. How do COOP, COEP, CORP, and sandbox differ from CORS?

- **CORS:** server informs the browser which origins may **read responses** in CORS-governed requests.
- **CORP (Cross-Origin-Resource-Policy):** server restricts who may load/embed a resource in certain `no-cors` contexts.
- **COEP (Cross-Origin-Embedder-Policy):** page requires embedded cross-origin resources to satisfy corresponding CORS/CORP rules; may be required for *cross-origin isolated* environments.
- **COOP (Cross-Origin-Opener-Policy):** affects browsing context groups, opener relationships, and window isolation.
- **Iframe sandbox:** parent page lowers privileges of an embedded document and can impose an opaque origin.
- **CSP:** specifies load sources, execution behaviors, connections, framing, and other restrictions for a document.

These policies complement the origin model; enabling a header without testing can break CDNs, login popups, or partner iframes. Identify the objective and verify impact before deploying.

## 13. Hands-on verification in a controlled environment

Use two test origins:

```text
Frontend: http://localhost:3000
API:      http://localhost:4000
```

The two URLs are **cross-origin due to port**, despite sharing the same host. You can use two demo servers of your own and DevTools (Network, Console, Application). Do not send requests to systems outside your control.

### Experiment A — Cross-origin GET: can send, might not read

From the frontend page, run:

```js
fetch('http://localhost:4000/public')
  .then((response) => response.json())
  .then((data) => console.log('Readable:', data))
  .catch((error) => console.error('Unreadable:', error));
```

Run two rounds:

1. API returns JSON **without** `Access-Control-Allow-Origin`.
2. API returns `Access-Control-Allow-Origin: http://localhost:3000`.

Record **whether the request appears in Network**, **whether server logs received the GET**, and **whether JavaScript read the JSON**. In case 1, the browser may have sent the GET yet withheld the body from the script; in case 2, it is readable if no other policy blocks it.

### Experiment B — Preflight vs. HTML form

From the frontend, send JSON:

```js
fetch('http://localhost:4000/echo', {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({ test: true }),
}).catch(console.error);
```

Observe the `OPTIONS` preflight. Try having the API reject and then return proper CORS headers to observe when the actual POST is sent.

Next, test an HTML form targeting a separate demo endpoint:

```html
<form action="http://localhost:4000/echo-form" method="POST">
  <input name="value" value="demo">
  <button type="submit">Send</button>
</form>
```

The form can be submitted even when the API grants no read permission via CORS. This demonstrates why servers need independent CSRF protection.

### Experiment C — Embedding an iframe and DOM permissions

From the frontend:

```html
<iframe id="other" src="http://localhost:4000/page"></iframe>
```

In the frontend's Console:

```js
const other = document.getElementById('other');
try {
  console.log(other.contentWindow.document.title);
} catch (error) {
  console.log('Cannot read DOM:', error.name);
}
```

Next, on the response of `/page`, add `Content-Security-Policy: frame-ancestors 'none'`. Compare the two cases: iframe **embedded yet DOM-restricted** vs. iframe **denied embedding**.

### Experiment D — Valid postMessage

On `http://localhost:4000/page` (child page):

```js
window.parent.postMessage(
  { type: 'READY', version: 1 },
  'http://localhost:3000'
);
```

On the frontend page:

```js
const frame = document.getElementById('other');

window.addEventListener('message', (event) => {
  if (event.origin !== 'http://localhost:4000') return;
  if (event.source !== frame.contentWindow) return;

  if (event.data?.type === 'READY' && event.data.version === 1) {
    console.log('Received valid message');
  }
});
```

Ensure the parent page's listener is registered **before the iframe sends the message**, or have the parent send a request and await a reply, to avoid missing the event. Communication succeeds while iframe DOM access remains restricted by SOP.

### Experiment E — Canvas tainting

Load an image from the cross-origin test API/CDN, draw it onto a `canvas`, and call `getImageData`. Observe `SecurityError` when CORS permission is absent. Configure `crossorigin="anonymous"` and an appropriate `Access-Control-Allow-Origin`, reload the image, and compare. Use demo images, never private data.

### Observation sheet

| Experiment | Can request/resource load? | Can script read content? | Evidence to collect |
|---|---|---|---|
| GET without CORS | Possible | Not via Fetch/CORS | Network, server logs, Console |
| GET with valid CORS | Possible | Yes when conditions met | ACAO, parsed JSON |
| JSON POST rejected at preflight | `OPTIONS` may reach server | No; POST after preflight blocked | OPTIONS response, absence of POST |
| Cross-origin Form POST | Possible | Does not open target DOM | Request on server |
| Cross-origin iframe | Possible | Cannot directly read DOM | `SecurityError` error |
| Source-verified postMessage | Yes | Reads content intentionally sent | `event.origin`, payload |
| Cross-origin image drawn to canvas without CORS | Possible | Cannot read pixels | `SecurityError` |

**Do not draw conclusions from the Console alone.** Always cross-check request/response headers, preflight status, network logs, server logs, and the browser under test.

## 14. Process for analyzing an "SOP exception" in practice

When encountering a situation where "page A can do something with origin B", apply this process:

1. **Identify real origins:** scheme, host, port of source and target pages; are there sandboxes, `about:blank`, or opaque origins?
2. **Identify the action:** navigation, form submission, resource embedding, DOM reading, canvas reading, `fetch`, postMessage, or WebSocket?
3. **Ask whether it is write, embed, or read:** a request succeeding can be completely different from a script being allowed to read data.
4. **Check browser policies:** SOP, CORS/preflight, CSP, CORP, COOP, COEP, iframe sandbox, mixed content, and cookie/storage policies where relevant.
5. **Check server side:** are there authentication, authorization, CSRF tokens, origin allowlists, handshake checks, and proper data handling?
6. **Gather evidence:** URL, headers, method, response status, server logs, and behavior in Console/Network.
7. **Assess attack surface:** potential XSS, CSRF, clickjacking, XS-Leaks, third-party scripts/CDNs, or overly broad sharing of sensitive data.

## 15. Self-check questions

**Q1.** If SOP exists, why can your page still display images from a cross-origin CDN?  
**Answer:** Browsers allow many forms of cross-origin embedding. However, JavaScript cannot read the image's pixels via canvas by default.

**Q2.** Can `https://blog.example.com` submit a POST form to `https://account.example.com`? Does that prove SOP is disabled?  
**Answer:** Cross-origin forms can usually be submitted. That is an interaction supported by the web; it does not grant DOM read access and the server must still defend against CSRF.

**Q3.** If an API enables CORS for `https://app.example.com`, can the frontend directly access `localStorage` of `https://api.example.com`?  
**Answer:** No. CORS applies to reading responses of corresponding requests; it does not merge two origins into one.

**Q4.** Why can `<script src="https://cdn.partner.example/plugin.js">` be riskier than a partner iframe?  
**Answer:** A directly loaded classic script executes inside the environment and with many of the privileges of the embedding page; a cross-origin iframe is constrained by SOP and can be sandboxed.

**Q5.** Does using `fetch(..., { mode: 'no-cors' })` let you read private JSON blocked by CORS?  
**Answer:** No. The response is usually opaque and its body cannot be read in JavaScript.

**Q6.** If `postMessage` receives an event with `event.origin === 'null'`, can you conclude it came from your trusted sandboxed iframe?  
**Answer:** No. Multiple opaque origins can serialize to `"null"`; you must design a secure source/data verification protocol and not treat `null` as a unique identity.

**Q7.** Should new features be built using `document.domain = 'example.com'` so two subdomains can read each other's DOM?  
**Answer:** No. This is a deprecated legacy mechanism, heavily restricted and potentially risk-increasing; prefer CORS for APIs or `postMessage` for cross-window communication.

**Q8.** Why can a WebSocket server not rely on `Access-Control-Allow-Origin` to protect connections?  
**Answer:** WebSocket handshakes do not enforce CORS like Fetch; the server must check `Origin` against policy on its own, alongside authentication and authorization.

**Q9.** When a cross-origin GET appears in server logs yet JavaScript reports a CORS error, is there a contradiction?  
**Answer:** No. The request can reach the server, yet the browser prevents JavaScript from reading the response.

**Q10.** Does SOP prevent all clickjacking attacks?  
**Answer:** No. SOP restricts cross-origin DOM reading; use CSP `frame-ancestors` and/or `X-Frame-Options` to restrict unauthorized embedding.

## Key Takeaways

**SOP protects data boundaries between origins, yet the web intentionally supports many cross-origin interactions.** Navigation, forms, images, classic scripts, and iframes can all operate; that does not mean JavaScript is allowed to read all data of the target origin. CORS is a controlled response-sharing mechanism; `postMessage` is an intentional message-exchange mechanism; `document.domain` is a historical exception that should not be used in new designs; WebSockets, canvas, and sandboxes each have their own rules.

When evaluating an "SOP exception", distinguish **send permission**, **embed permission**, **read permission**, and **business execution permission**. Only by seeing each permission clearly can you choose the exact CORS, CSP, Trusted Types, cookie attributes, CSRF tokens, sandboxing, security headers, and server-side checks needed to protect a web application.
