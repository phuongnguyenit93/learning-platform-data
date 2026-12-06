# Browser Same-Origin Policy (SOP)

A web page running JavaScript at `https://app.example.test` can open a link to `https://bank.example.test`, load images from another CDN, or send certain types of requests to another server. So why is a script on that page **not allowed to freely read bank account details, iframe contents, or data returned from an API on another origin**?

The reason lies in the **Same-Origin Policy (SOP) — the browser's same-origin policy**. This is a set of browser security rules that isolates data and access permissions across different **origins**. SOP is not simply "forbid sending every HTTP request to a different domain"; it primarily **restricts sensitive reading and interaction capabilities** of documents/scripts belonging to one origin toward resources belonging to another origin.

This lesson belongs to the **Origins and CORS** chapter of the **HTTP request–response fundamentals** module. Through URLs, methods, request headers, response headers, bodies, HTTP versions, and connections, we will clearly distinguish:

- **Same-origin** is determined by the **scheme, host, port** tuple.
- Which operations **SOP** protects, and which operations it does not protect.
- **CORS** allows browsers to read certain cross-origin HTTP responses according to server policy.
- **`postMessage`**, cookies, `SameSite`, CSRF, iframes, storage, canvas, and security headers are related but **not synonymous** with SOP.
- How to read DevTools when a request reaches the server yet JavaScript cannot read the response.

> **Key takeaway:** **Same origin** does not mean "same company", "same server", or "same parent domain". And **different origin** does not mean every request is blocked before being sent. You must distinguish **sending a request**, **embedding a resource**, and **reading data with JavaScript**.

## 1. Why does the browser need the Same-Origin Policy?

Suppose you open two tabs:

1. Tab A: a bank account at `https://bank.example.test`; the browser may be holding a valid session cookie.
2. Tab B: an untrusted page at `https://news.example.org` running JavaScript controlled by the site owner.

If Tab B's JavaScript could arbitrarily read HTTP responses and the DOM of Tab A, an attacker could extract sensitive data in the context of the user's logged-in banking session. The browser needs a **security boundary** to prevent an arbitrary origin from accessing all data of another origin.

SOP establishes that boundary: a script running under origin `https://news.example.org` is not by default allowed to **read the DOM contents** of the `https://bank.example.test` document or **read the response of a cross-origin Fetch request**. However, this policy has many exceptions and dedicated mechanisms: the browser still needs to let the web link, navigate, load images and stylesheets, and communicate when explicitly permitted.

### Boundary diagram

```mermaid
flowchart LR
    A["Page A: https://app.example.test"] -->|Access same-origin DOM and data| B["Same-origin resources"]
    A -->|Cross-origin Fetch| C["API: https://api.example.test"]
    C -->|Valid CORS response| D["JavaScript can read response"]
    C -->|No CORS permission| E["JavaScript cannot read response"]
    A -->|Cross-origin embed per rules| F["Image / iframe / stylesheet"]
```

**SOP is a policy of the browser and web platform APIs**, not an HTTP status code like `403` or `404`. When SOP/CORS blocks a script from reading data, the server may have returned `200 OK` while JavaScript still cannot access the body.

## 2. What does "same origin" mean?

For ordinary HTTP(S) URLs, **origin = (scheme, host, port)**.

Consider the URL:

```text
https://app.example.test:8443/account/profile?view=compact#settings
  |           |          |
scheme       host       port

Origin: https://app.example.test:8443
```

**Path**, **query**, and **fragment** do not participate in origin comparison. Two URLs differing only in path can still be same-origin.

| URL A | URL B | Same-origin? | Cause |
|---|---|---|---|
| `https://app.example.test/a` | `https://app.example.test/b?x=1` | **Yes** | Only path/query differ |
| `https://app.example.test` | `https://app.example.test:443/a` | **Yes** | `443` is the HTTPS default port |
| `http://app.example.test` | `http://app.example.test:80/a` | **Yes** | `80` is the HTTP default port |
| `https://app.example.test` | `http://app.example.test` | **No** | Different scheme |
| `https://app.example.test` | `https://app.example.test:8443` | **No** | Different port |
| `https://app.example.test` | `https://api.example.test` | **No** | Different host |
| `http://localhost:5173` | `http://localhost:8080` | **No** | Different port |
| `http://localhost:8080` | `http://127.0.0.1:8080` | **No** | Different host even though both are loopback |

One machine having multiple ports, multiple DNS hostnames pointing to one IP, or sharing the same TLS certificate **does not automatically give URLs the same origin**. The browser compares normalized URL components.

### Do not compare URLs as raw strings

```js
const a = new URL('https://APP.example.test:443/a');
const b = new URL('https://app.example.test/b?x=1');

console.log(a.origin); // 'https://app.example.test'
console.log(b.origin); // 'https://app.example.test'
console.log(a.origin === b.origin); // true
```

The browser normalizes hosts and default ports. Avoid splitting manually with `split(':')` or stripping paths with regular expressions: URLs also involve IPv6, percent-encoding, relative references, and special cases.

### Opaque origins are an important exception

Not every web context has an HTTP(S) tuple origin. For instance, a `data:` document or a sandboxed iframe without `allow-same-origin` may receive an **opaque origin**. Distinct opaque origins can all serialize to the string `"null"`, yet **are not same-origin because of that**. Examples and `new URL(...).origin` comparisons in this lesson use ordinary HTTP(S) URLs unless noted otherwise.

## 3. SOP does not block all cross-origin actions: three categories

An easy way to remember this is to separate cross-origin activity into **writes/sends**, **embeds**, and **reads**. This is a guiding taxonomy rather than an exhaustive permission list; each Web API also has its own security mechanisms.

| Category | Common behavior | What does SOP/the browser usually do? |
|---|---|---|
| **Cross-origin writes** | Submitting HTML forms, navigating to another URL | Many actions **are allowed to be sent**, so the server must check CSRF/permissions |
| **Cross-origin embeds** | `<img>`, classic `<script>`, stylesheets, `<iframe>` | Many types **can be loaded/displayed**, subject to CORS/CSP/CORP/embedding policies |
| **Cross-origin reads** | `fetch(...).json()`, reading iframe DOM, reading certain state/documents | **Generally restricted** unless an appropriate permission mechanism applies |

### Cross-origin write: the request may have reached the server

Example HTML form:

```html
<form action="https://api.example.test/subscribe" method="post">
  <input name="email" value="reader@example.test">
  <button type="submit">Subscribe</button>
</form>
```

The browser can submit a form to another origin and **navigate** to the response. That **does not give the form-submitting page permission to arbitrarily read sensitive data from the target origin**.

If the form submits to an endpoint that mutates data based on a session cookie, this is also why **CSRF** must be considered. You must not assume SOP automatically blocks all cross-site writes.

### Cross-origin embed: seeing does not mean reading

```html
<img src="https://cdn.example.test/images/logo.png" alt="Logo">
<iframe src="https://accounts.example.test/profile"></iframe>
```

The browser can load images or iframes under applicable policies; however, scripts on the parent page **are not free to read the DOM** of a cross-origin iframe. Mechanisms such as **`Content-Security-Policy`, `frame-ancestors`, `X-Frame-Options`, and `Cross-Origin-Resource-Policy`** can also block embedding altogether.

### Cross-origin read: the defining restriction of SOP

```js
// Running at https://app.example.test
const response = await fetch('https://api.example.test/private');
const data = await response.json();
```

The snippet above **can only read the body** if Fetch/CORS requirements and related policies allow it. The fact that an HTTP request was sent **does not guarantee** the browser hands the response over to JavaScript.

## 4. How does SOP protect the DOM across windows and iframes?

Scenario:

```text
Parent page: https://shop.example.test
Iframe:      https://pay.example.test
```

The two URLs have different hosts and are therefore **cross-origin**, despite sharing the same scheme and parent domain.

```html
<iframe id="payment" src="https://pay.example.test/widget"></iframe>
```

```js
const iframe = document.getElementById('payment');

iframe.addEventListener('load', () => {
  try {
    const text = iframe.contentWindow.document.body.innerText;
    console.log(text);
  } catch (error) {
    console.log('Cross-origin DOM access restricted:', error.name);
  }
});
```

Reading `contentWindow.document` of a cross-origin iframe is generally **blocked by SOP**. Even so, the parent page still holds a `WindowProxy` reference to the iframe and can access **a limited set** of browser-permitted properties/methods, such as `postMessage`. Certain window navigation operations also obey separate restrictions.

**Do not misunderstand SOP as "cannot hold any reference to another window".** SOP clearly distinguishes **references/navigation** from **permission to read DOM contents or private state**.

### Does same-origin grant absolute full access?

Not necessarily. If two documents are same-origin, they can normally interact via the DOM under standard Web API permissions, **but they may still be constrained by sandboxing, permissions policies, context isolation, or other security mechanisms**. Same-origin is an important requirement, not a license to bypass all policies.

## 5. SOP and Fetch: a successful `GET` request can still fail with a "CORS error"

Suppose:

```text
Document origin: https://app.example.test
Request URL:     https://api.example.test/v1/products
```

JavaScript:

```js
try {
  const response = await fetch('https://api.example.test/v1/products');
  console.log(response.status);
  console.log(await response.json());
} catch (error) {
  console.error('Unable to read response in Fetch context:', error);
}
```

The browser may send:

```http
GET /v1/products HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Accept: */*

```

Suppose the API returns a valid HTTP response **without an appropriate `Access-Control-Allow-Origin`**:

```http
HTTP/1.1 200 OK
Content-Type: application/json

[{"id":42,"name":"Fountain pen"}]
```

At the HTTP layer, the origin server returned **`200 OK`**. However, Fetch enforces CORS for cross-origin requests and **does not let JavaScript read the response** if the CORS check fails; the Promise may reject as an API-level network error. **Do not report "the API returned `403`" solely because the console displays a CORS error.**

### When the server explicitly allows the browser to read

The server can send:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
Content-Type: application/json

[{"id":42,"name":"Fountain pen"}]
```

When other CORS conditions are also satisfied, JavaScript on `https://app.example.test` is allowed to read the response body. The `Vary: Origin` header is useful if the server **selects the `Access-Control-Allow-Origin` value based on the request `Origin`**, so HTTP caches do not serve the wrong variant.

**CORS adds a controlled sharing mechanism for browsers; it does not erase all SOP boundaries.** CORS permits reading an HTTP response under specific conditions; it **does not** automatically allow scripts to read a cross-origin iframe's DOM, read another origin's storage, or hijack a user's session.

## 6. How do SOP and CORS differ?

| Criterion | Same-Origin Policy | CORS |
|---|---|---|
| Nature | Access boundary between origins in the browser | Protocol/policy based on HTTP headers to allow certain cross-origin requests/responses |
| Who enforces it? | Browser/Web APIs | Browser performs checks based on server responses |
| Goal | Prevent documents/scripts of one origin from freely reading/interacting with another origin's data | Allow **controlled access to cross-origin responses** |
| Basic unit | Scheme + host + port (for tuple origins) | Request `Origin` and CORS response headers |
| Does it authenticate users? | **No** | **No** |
| Does it replace CSRF protection? | **No** | **No** |
| Does it apply to a Java server-side HTTP client like a browser? | Not via browser SOP mechanics | Java `HttpClient` does not enforce browser CORS policy |

### Headers to recognize

| Header | Direction | Meaning |
|---|---|---|
| `Origin` | Request | Origin of the context creating the request per Fetch/browser rules |
| `Access-Control-Allow-Origin` | Response | Origin allowed to read the response under CORS, or wildcard where appropriate |
| `Access-Control-Allow-Credentials` | Response | Permits credentialed CORS responses when the value matches |
| `Access-Control-Allow-Methods` | Preflight response | Methods permitted in the CORS context |
| `Access-Control-Allow-Headers` | Preflight response | Request headers permitted |
| `Access-Control-Max-Age` | Preflight response | Duration the browser may cache the preflight result within applicable limits |
| `Access-Control-Expose-Headers` | Response | Additional response headers allowed to be read by JavaScript |
| `Vary` | Response | Indicates request headers that affect response/variant selection |

**`Access-Control-Allow-Methods` does not grant permission to modify data.** If the browser allows a cross-origin `DELETE`, the backend must still authenticate and authorize the actual request.

## 7. "Simple requests" and CORS preflight

Not every cross-origin request goes through preflight. For requests whose method, headers, and content type fall within the **CORS-safelisted** set and meet other conditions, the browser can send the main request directly and then check the response.

Example of a plain `GET`:

```js
await fetch('https://api.example.test/public/products');
```

This case usually **does not require preflight**, yet the response **must still pass the CORS check** for JavaScript to read it if the request is in CORS mode.

### Request requiring preflight

```js
await fetch('https://api.example.test/v1/products/42', {
  method: 'PUT',
  headers: {
    'Content-Type': 'application/json',
    'Authorization': 'Bearer <access-token>'
  },
  body: JSON.stringify({ name: 'Blue fountain pen' })
});
```

The browser may first send:

```http
OPTIONS /v1/products/42 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: PUT
Access-Control-Request-Headers: authorization, content-type

```

The server returns the preflight response:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, PUT, OPTIONS
Access-Control-Allow-Headers: authorization, content-type
Access-Control-Max-Age: 600
Vary: Origin

```

If the browser accepts the preflight, it then proceeds with the **actual `PUT`**. If the preflight fails, the main request may **never reach the API**. Clearly distinguish `OPTIONS` in the Network tab from the `PUT` request the user intended to send.

### Two common misconceptions

- **"`GET` definitely never preflights."** False: if a `GET` request has a non-safelisted header such as `Authorization`, the browser may preflight.
- **"`POST` definitely preflights."** False: some `POST` requests with safelisted headers/content types can be sent directly. `application/json` is not among the three commonly safelisted content types and generally causes a preflight in CORS scenarios.

Preflight caching via `Access-Control-Max-Age` **is different from HTTP response caching** of the target resource; never treat this duration as a session lifetime or a guarantee that the main request will be authorized.

## 8. Credentials, cookies, and `SameSite`: distinguishing origin and site

**Origin** inspects scheme–host–port. **Site** under the *schemeful site* model generally inspects scheme and registrable domain, with special rules for hosts/IPs. Two different subdomains can be **cross-origin yet same-site**:

```text
Page: https://app.example.test
API:  https://api.example.test

Cross-origin: different hosts
Same-site:    same schemeful site https://example.test
```

Even when same-site, browser Fetch defaults to `credentials: 'same-origin'`:

```js
// Running on https://app.example.test
await fetch('https://api.example.test/account');
// Does not send cookies/session credentials to another origin by default.
```

If the API uses cookies and permits cross-origin credentials:

```js
const response = await fetch('https://api.example.test/account', {
  credentials: 'include',
  headers: { Accept: 'application/json' }
});
```

The server needs a corresponding CORS response:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
Content-Type: application/json
Cache-Control: private, no-store

{"id":7,"displayName":"An"}
```

**Do not use `Access-Control-Allow-Origin: *` for a credentialed CORS response.** The browser will not let JavaScript read the response when wildcard is combined with credentials mode `include`. A specific origin must be allowed and other CORS conditions must also match.

**`credentials: 'include'` does not guarantee cookies will actually be sent.** Cookies must still satisfy `Domain`, `Path`, `Secure`, `SameSite`, expiry, browser cookie-blocking policies, and request context.

### Cookies are not isolated the same way `localStorage` is

- Cookies can be set for a matching host or domain and apply across multiple paths/subdomains according to cookie rules.
- **`localStorage`/`IndexedDB` are generally partitioned by origin** and are also subject to additional partitioning/privacy mechanisms.
- Two subdomains **do not automatically share `localStorage`** merely because a cookie can share a domain.
- `SameSite` is a cookie attribute tied to site, **not** a way to change origin or grant cross-origin DOM read permissions.

## 9. SOP does not replace CSRF protection

**CSRF (Cross-Site Request Forgery)** exploits the browser's ability to send requests in a context where the user has an active session. If a server accepts a state-changing operation solely because a valid cookie is present without appropriate defenses, another website can attempt to trigger a request with side effects.

### Thought experiment

```html
<!-- Illustrative example for risk analysis, not for sending real data. -->
<form action="https://bank.example.test/profile/change-setting"
      method="post">
  <input name="setting" value="changed">
  <button type="submit">Submit</button>
</form>
```

SOP can stop the form-submitting page from **reading the bank's response content**. However, **submitting the form / navigating** can still occur under permitted web conditions. The server must check permissions and apply CSRF defenses suited to the authentication model.

### Controls that must be kept distinct

| Control | Primary protection |
|---|---|
| **Authentication** | Verifies valid identity/session/token |
| **Authorization** | Determines whether the caller is allowed to perform the action on the resource |
| **CSRF token / Origin checking / SameSite cookie** | Reduces the risk of side-effecting requests being triggered from unwanted contexts |
| **SOP** | Restricts cross-origin reads and certain script interactions |
| **CORS** | Permits certain cross-origin HTTP reads per server policy |

**CORS is not a complete anti-CSRF filter.** A request whose response cannot be read can still cause side effects once sent. Conversely, **`Origin` is a useful signal but not a credential**: non-browser clients can forge this header, and browsers do not always send `Origin` on every type of request.

## 10. SOP and `localStorage`, `sessionStorage`, `IndexedDB`

The Web Storage APIs and IndexedDB use origin as a core part of their access boundary. Example:

```js
// Code running at https://app.example.test
localStorage.setItem('theme', 'dark');

// A script at https://api.example.test
// does not have access to the same localStorage just because it is a subdomain.
```

On a page at another origin, accessing the original page's `window.localStorage` via a cross-origin iframe is not freely permitted:

```js
const iframe = document.querySelector('iframe');

try {
  // If the iframe is cross-origin, reading DOM properties on the iframe is restricted.
  console.log(iframe.contentWindow.localStorage);
} catch (error) {
  console.log('Cannot read storage of cross-origin iframe:', error.name);
}
```

**Do not store sensitive tokens in `localStorage` assuming SOP stops all threats.** If the page itself has XSS, malicious script executing **under the same origin** can access whatever data the application itself can access. XSS defenses, CSP, minimizing browser-stored data, and proper session management remain critical.

### `sessionStorage` has an additional tab-context constraint

`sessionStorage` is not a "per-origin cookie": it is also bound to a top-level browsing context and specific cloning/context rules. `IndexedDB` has its own partitioning/storage rules. Do not assume all storage APIs share data identically simply because the origin matches.

## 11. Canvas and cross-origin image resources

The browser can **display** a cross-origin image:

```html
<img id="logo" src="https://cdn.example.test/logo.png" alt="Logo">
```

However, if a script draws an image not permitted by CORS onto a canvas, the canvas can become **tainted**. Operations that read pixels or export canvas data are then blocked to protect cross-origin data:

```js
const img = document.getElementById('logo');
img.addEventListener('load', () => {
  const canvas = document.createElement('canvas');
  canvas.width = img.naturalWidth;
  canvas.height = img.naturalHeight;
  const ctx = canvas.getContext('2d');

  ctx.drawImage(img, 0, 0);
  try {
    console.log(ctx.getImageData(0, 0, 1, 1));
  } catch (error) {
    console.log('Not allowed to read canvas pixels:', error.name);
  }
});
```

If you need to use a cross-origin image in a canvas and still read pixels, you need **valid CORS configuration** from the image server and must load the image in the appropriate CORS mode, e.g. setting `img.crossOrigin = 'anonymous'` **before assigning `src`**. Do not use `mode: 'no-cors'` expecting pixel-read permission.

### Embedding an image does not grant HTTP API permissions

A public image resource may be embedded from another origin, but that does not mean that origin allows scripts to read private JSON responses or access the DOM of other pages.

## 12. Classic scripts, ES modules, stylesheets, and fonts

**The difference between loading a resource and reading data** also appears across many types of subresources:

| Resource | Key point to remember |
|---|---|
| **Classic `<script src>`** | Can load cross-origin scripts in many cases; code executes in the embedding page's context, so the source must be trusted |
| **JavaScript module scripts** | Cross-origin module fetching must comply with CORS and appropriate MIME-type rules |
| **Stylesheet `<link rel="stylesheet">`** | Can be loaded/applied cross-origin under relevant rules, but reading `cssRules` via CSSOM may be restricted |
| **Web fonts** | Cross-origin font loading generally requires CORS per Fetch/CSS rules |
| **Image/audio/video** | Many types can be embedded; data access for canvas/Web APIs has separate controls |
| **Iframe** | Can be embedded if not blocked by policy; cross-origin DOM remains restricted by SOP |

### Classic script example

```html
<script src="https://cdn.example.test/widget.js"></script>
```

Once loaded and executed, the script runs with the **privileges of the embedding document**; it is not automatically "safely sandboxed" simply because the source came from a CDN. Therefore, you must control script sources, use subresource integrity where appropriate, configure CSP, and manage supply-chain risk.

**Do not reason that "SOP allows loading a cross-origin script, so that script cannot read the page's data".** A malicious classic script running in a document can have the same access as the document's own application code.

### CSSOM and stylesheets

```js
for (const sheet of document.styleSheets) {
  try {
    console.log(sheet.cssRules.length);
  } catch (error) {
    console.log('Cannot read CSS rules of this stylesheet:', error.name);
  }
}
```

Reading `cssRules` can be restricted for cross-origin stylesheets, even when the browser has successfully applied the CSS. This is another illustration that **the ability to use/render** does not mean **permission to read the underlying data structure**.

## 13. `postMessage`: intentional communication across origins

SOP prevents scripts from arbitrarily reading a cross-origin DOM, yet pages sometimes **need intentional data exchange**, such as a checkout page and a payment iframe. The web provides **`window.postMessage`** to send messages to another window.

Parent page `https://shop.example.test`:

```html
<iframe id="payment" src="https://pay.example.test/widget"></iframe>
```

```js
const frame = document.getElementById('payment');

frame.addEventListener('load', () => {
  frame.contentWindow.postMessage(
    { type: 'CHECKOUT_START', orderId: 481 },
    'https://pay.example.test'
  );
});
```

Iframe side `https://pay.example.test`:

```js
window.addEventListener('message', event => {
  if (event.origin !== 'https://shop.example.test') return;
  if (!event.data || event.data.type !== 'CHECKOUT_START') return;

  // Use the data only after validating both schema and business permissions.
  console.log('Received checkout request', event.data.orderId);
});
```

### Rules for using `postMessage` safely

1. **Set a specific `targetOrigin`** when sending sensitive data; do not carelessly use `'*'`.
2. On the receiving side, **check `event.origin`**, and `event.source` if the protocol requires binding to the exact frame/window.
3. **Validate the schema and message type**; do not trust all payloads just because the origin is allowed.
4. **Enforce authentication/authorization on the server** before executing business actions.
5. Account for the fact that an iframe can navigate to another document; bind origin and message lifecycle clearly.

**`postMessage` is not a way to "turn off SOP".** It is an explicit communication channel for data intentionally shared by the sender.

## 14. Origin exceptions and variants: `data:`, `blob:`, `about:blank`, and sandbox

Not every document has an origin derived directly from an `https://host:port` URL.

### Opaque origin

Some `data:` documents and sandboxed iframes without `allow-same-origin` have an **opaque origin**. When serializing the `Origin` header, those origins may appear as:

```http
Origin: null
```

**`null` is not an indicator of "trusted", "no security", or "same as localhost".** Multiple distinct opaque origins can all display as `null`.

A CORS response like:

```http
Access-Control-Allow-Origin: null
Access-Control-Allow-Credentials: true
```

... can pose a risk if the application assumes every `null` context is trusted. Do not enable such a policy merely to silence a browser error without assessing access permissions.

### `about:blank` and `blob:` have distinct semantics

- `about:blank` created in certain contexts can **inherit the origin** from its creator document.
- `blob:` URLs generally carry the origin of the environment that created the Blob URL, subject to URL/browsing context rules.
- `file:` URLs have implementation/browser-dependent origin policies; do not build security logic assuming all local files are same-origin.
- A sandboxed iframe may be assigned an **opaque origin** even when the URL inside looks like an ordinary HTTPS URL.

Therefore, when investigating special origins, do not simply take `URL.origin` of an arbitrary URL and declare two documents same-origin.

## 15. `document.domain` is not a recommended way to relax SOP

Historically, documents on subdomains sharing a parent domain could use `document.domain` to relax certain same-origin DOM checks under legacy rules. This mechanism **has been deprecated** and restricted in many environments/systems due to security and compatibility issues.

**Do not design new features by setting `document.domain = 'example.test'` so two subdomains can share access.** It does not alter Fetch, storage, or modern Web API origin checks, and may be blocked by isolation policies.

Generally better alternatives:

- Use **`postMessage`** if two windows/iframes need to communicate.
- Use **CORS** if the browser needs to read a cross-origin HTTP API.
- Use a **same-origin reverse proxy** if the product wants a unified origin for frontend and API.
- Design authentication/authorization per service rather than treating a shared parent domain as sufficient trust.

## 16. SOP differs from embedding-blocking headers and cross-origin isolation mechanisms

An iframe **request may be sent to load**, yet subsequently be denied embedding by policy, or be rendered while still preventing the parent page from reading its DOM. Distinguishing these mechanisms aids accurate diagnosis:

| Mechanism | Primary role | Does it replace SOP? |
|---|---|---|
| **SOP** | Restricts data/interaction access across origins | It is the baseline boundary |
| **CORS** | Permits certain cross-origin HTTP reads per policy | Does not replace all of SOP |
| **`Content-Security-Policy: frame-ancestors`** | Specifies which pages are allowed to embed the document in a frame | Does not grant cross-origin DOM access |
| **`X-Frame-Options`** | Legacy mechanism restricting framing | Does not grant DOM read access |
| **CSP `connect-src`** | Restricts connection destinations a document may use, such as Fetch | Complementary control, not CORS |
| **`Cross-Origin-Resource-Policy` (CORP)** | Lets resource servers restrict certain no-CORS cross-origin loads | Does not grant CORS |
| **`Cross-Origin-Opener-Policy` (COOP)** | Controls isolation of browsing context groups / top-level windows | Not synonymous with ACAO |
| **`Cross-Origin-Embedder-Policy` (COEP)** | Enforces requirements on embedded cross-origin resources | Does not bypass CORS permissions |

### Example: preventing other websites from embedding a sensitive page

```http
HTTP/1.1 200 OK
Content-Security-Policy: frame-ancestors 'self'
Content-Type: text/html; charset=utf-8

<!doctype html><title>Account</title>
```

`frame-ancestors 'self'` restricts who can **embed this document in a frame** under CSP. It is **different** from `Access-Control-Allow-Origin`: ACAO primarily tells the browser whether scripts may read an HTTP response in CORS mode, **not whether iframe embedding is allowed**.

### Cross-origin isolation is not "same origin"

COOP and COEP can work together to create a **cross-origin isolated** context when requirements are met. This state enables certain features and provides additional protections. It **does not turn `https://app.example.test` and `https://api.example.test` into the same origin**, nor does it replace CORS/cookie rules.

## 17. `Host`, `Origin`, `Referer`, and `:authority` are different

Reading a request:

```http
GET /v1/products HTTP/1.1
Host: api.example.test
Origin: https://shop.example.test
Referer: https://shop.example.test/catalog
Accept: application/json

```

| Field | What does it describe? |
|---|---|
| **`Host`** | Target host/authority of the HTTP/1.1 request |
| **`Origin`** | Origin of the context initiating the request per Fetch/browser rules |
| **`Referer`** | Referring source URL if sent, subject to Referrer-Policy |
| **`Access-Control-Allow-Origin`** | Response header for the browser to evaluate CORS |

**`Host` is not `Origin`**: an API at `api.example.test` can receive a request initiated from `shop.example.test`. **`Referer` does not replace authentication**, as it can be stripped or truncated by policy.

### HTTP/2 and HTTP/3

HTTP/2 and HTTP/3 use pseudo-headers to represent the request target and status, for example:

```text
:method: GET
:scheme: https
:authority: api.example.test
:path: /v1/products
origin: https://shop.example.test
```

This is a display of **logical header field values**, not an HTTP/1.1 status/request line on the wire. Using HTTP/2 or HTTP/3 **does not change origin comparison or SOP in the browser**.

### `Origin` is not authentication information

Browsers follow rules for emitting the `Origin` header, but non-browser HTTP clients such as `curl` or `java.net.http.HttpClient` can construct requests directly without a browser-like SOP mechanism. Therefore, the server **must not use `Origin` alone in place of credentials/authorization**, though it may use it as a signal in CSRF defense when appropriate.

## 18. `mode: 'no-cors'` does not disable SOP

A common wrong suggestion when encountering a CORS error is adding `mode: 'no-cors'`:

```js
const response = await fetch('https://api.example.test/private', {
  mode: 'no-cors'
});

console.log(response.type);   // Usually 'opaque'
console.log(response.status); // 0 for an opaque response
```

With an opaque response, JavaScript **cannot read the body, many headers, or the real HTTP status**. `status === 0` in the Fetch API **is not an HTTP 0 status code sent by the server**. `no-cors` also restricts the methods/headers a request can use.

**Do not use `no-cors` to "fix" a JSON API.** If the browser needs to read the data:

1. Configure CORS properly on the backend for the allowed origin.
2. Or use the same origin via a properly configured reverse proxy/gateway.
3. Still maintain appropriate authentication, authorization, and CSRF checks.

## 19. Local environment: SOP does not exempt `localhost`

A development setup often has:

```text
Frontend Vite/React: http://localhost:5173
Backend Java API:    http://localhost:8080
```

What the browser sees:

```js
console.log(window.location.origin);
// http://localhost:5173

const api = new URL('http://localhost:8080/api/products');
console.log(api.origin);
// http://localhost:8080
```

The two origins **have different ports**, so the Fetch request is cross-origin. The backend needs valid CORS if the browser calls the API on `:8080` directly.

### Option 1 — Configure CORS on the Java backend

If using Spring Web MVC, you can configure the exact frontend origin on the endpoint, as an illustrative example:

```java
import org.springframework.web.bind.annotation.CrossOrigin;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import java.util.List;

@RestController
public class ProductController {
    @CrossOrigin(origins = "http://localhost:5173")
    @GetMapping("/api/products")
    public List<String> products() {
        return List.of("Pen", "Notebook");
    }
}
```

This snippet assumes the project already has appropriate **Spring Web MVC** setup. This is only an example of **allowing CORS reads on a public endpoint**, without configuring credentialed requests or Spring Security; a security filter or gateway may need separate CORS/preflight handling. **Do not combine wildcard with credentials** to avoid dangerous configurations.

### Option 2 — Same-origin development proxy

The browser calls a relative path:

```js
// Page is on http://localhost:5173
const response = await fetch('/api/products');
// Browser sends to http://localhost:5173/api/products
```

The frontend dev server proxies to the backend:

```mermaid
sequenceDiagram
    participant B as Browser
    participant F as Frontend :5173
    participant A as Java API :8080
    B->>F: GET /api/products
    Note over B,F: Same-origin with the frontend page
    F->>A: Forward GET /api/products
    A-->>F: 200 + JSON
    F-->>B: 200 + JSON
```

SOP applies to the **URL the browser calls directly**; the hop between the two servers is not subject to browser-style Fetch CORS. The proxy approach still requires proper routing, header forwarding, cookies, TLS, and security. Do not leave an arbitrary open proxy for any URL.

### Redirects are not proxies

If `http://localhost:5173/api/products` returns `302 Location: http://localhost:8080/api/products`, the browser may follow it to `:8080` and become **cross-origin** again. Reverse proxies and HTTP redirects do not have the same origin effect.

## 20. Java `HttpClient` and `curl`: reaching the API does not prove CORS is right

Browsers enforce SOP/CORS; non-browser HTTP clients can send requests directly:

```bash
# Inspect response via curl.
curl -i https://api.example.test/v1/products

# Simulate the Origin header to observe CORS configuration.
curl -i \
  -H 'Origin: https://app.example.test' \
  https://api.example.test/v1/products

# Simulate preflight; curl does not decide whether to run a main request like a browser.
curl -i -X OPTIONS \
  -H 'Origin: https://app.example.test' \
  -H 'Access-Control-Request-Method: PUT' \
  -H 'Access-Control-Request-Headers: authorization, content-type' \
  https://api.example.test/v1/products/42
```

**Curl returning `200` does not mean CORS is valid.** Curl does not enforce response-read blocking like JavaScript in a browser. It only helps inspect the status and headers returned by the server.

Java:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class HttpOriginExample {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newHttpClient();
        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://api.example.test/v1/products"))
            .header("Accept", "application/json")
            .GET()
            .build();

        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString());

        System.out.println("Status: " + response.statusCode());
        System.out.println("Body: " + response.body());
    }
}
```

`HttpClient` does not check browser SOP/CORS the way `fetch` does. However, it is **still subject to TLS, networking, HTTP semantics, authentication, and server authorization**. SOP is never a reason for a server to omit API protections when the client is Java or curl.

## 21. Workflow for debugging SOP/CORS in DevTools

When a `fetch` or iframe fails, identify **which type of permission was blocked** rather than just saying "CORS error".

### Step 1 — Record both origins

```js
console.log('Page origin:', window.location.origin);
console.log('API origin:', new URL('http://localhost:8080/api/products').origin);
```

If the two origins differ, also identify the **communication goal**: reading a Fetch response, reading an iframe DOM, using a canvas, or submitting a form? Each goal has its own policy.

### Step 2 — Inspect Network and Console

| Observation | What to check |
|---|---|
| **Request URL** | Final URL after redirects, scheme, host, port |
| **Request method** | `GET`, `POST`, `PUT`, `OPTIONS`? |
| **Request `Origin`** | What is the request-initiating origin? Is it `null`? |
| **Preflight `OPTIONS`** | Are `Access-Control-Request-Method`/`Headers` present? Was the response accepted? |
| **Response ACAO/ACAC** | Does it allow the exact origin and credentials mode? |
| **Response status** | Did the server actually return `200`/`401`/`500`, or did the browser withhold it from reading? |
| **Redirect chain** | Did the redirect target change the origin? |
| **CSP/iframe** | Does Console report `frame-ancestors`, CSP `connect-src`, or SOP DOM? |
| **Cookies** | Are Domain/Path/Secure/SameSite and `credentials` valid? |
| **Response type** | Is it `cors`, `basic`, `opaque`, or `opaqueredirect` per Fetch? |

### Step 3 — Distinguish types of failures

**Failure 1: Actual HTTP `401`**

The server may return:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="api"
Access-Control-Allow-Origin: https://app.example.test
Content-Length: 0

```

If the CORS response is valid and the browser permits reading, the app sees `response.status === 401`. **Succeeding at CORS does not turn a `401` into a `200`.**

**Failure 2: HTTP `500` whose response lacks CORS**

The server may return `500`, yet JavaScript sees only a CORS error. Middleware/gateways should apply appropriate CORS configuration **to error responses as well** if the product requires the frontend to read error codes/bodies.

**Failure 3: Preflight failed**

The browser sends `OPTIONS`, but the server rejects the requested method/header. The main request **may not have been sent**. Do not log that `PUT` failed inside the controller if it never reached the controller.

**Failure 4: Cross-origin iframe DOM**

No `ACAO` response header automatically allows the parent page to read the entire `iframe.contentWindow.document`. If both sides need to share state, use `postMessage` with origin checks or design a valid same-origin architecture.

**Failure 5: Network/TLS/CSP**

Fetch rejection can also result from DNS, TLS, mixed content, CSP `connect-src`, timeouts, or user cancellation. **Do not conclude every `TypeError: Failed to fetch` is caused by CORS** before inspecting the details.

## 22. Common confusions

| Incorrect claim | Accurate understanding |
|---|---|
| "SOP means forbidding all HTTP requests to another host." | SOP restricts reading/interaction; certain cross-origin writes and embeds are still permitted. |
| "Same parent domain means same origin." | HTTP(S) origin compares scheme + host + port; different subdomains are still cross-origin. |
| "`localhost:5173` and `localhost:8080` are same-origin because they are on the same machine." | Different port → cross-origin. |
| "HTTPS and HTTP on the same host are same-origin." | Different scheme → cross-origin. |
| "If a cross-origin request was sent, JavaScript can definitely read the body." | The browser can block reading the response due to CORS/SOP. |
| "CORS is SOP." | CORS is a controlled sharing mechanism, whereas SOP is the fundamental access boundary. |
| "CORS is authentication/authorization." | No; the server must still verify credentials, permissions, and resources. |
| "`GET` never preflights." | A `GET` with a non-safelisted header can require preflight. |
| "Every cross-origin request triggers a preflight." | No; it depends on method, headers, content type, and Fetch rules. |
| "With ACAO, any iframe DOM can be read." | ACAO does not grant cross-origin DOM read permission. |
| "`Access-Control-Allow-Origin: *` works with cookie credentials." | Invalid for reading credentialed CORS responses. |
| "A `SameSite` cookie makes two subdomains same-origin." | Same-site and same-origin are two different criteria. |
| "SOP automatically stops all CSRF." | Browsers can submit cross-site forms/requests; proper CSRF protection is required. |
| "`mode: 'no-cors'` lets you read cross-origin JSON." | The response is opaque; JS cannot read body/status like a valid CORS API. |
| "Response `status === 0` is a status sent by the server." | It can be a Fetch filtered opaque response, not a wire HTTP code. |
| "If a cross-origin image displays, canvas can read pixels." | The canvas can become tainted unless permitted via CORS. |
| "A cross-origin classic script cannot read the embedding page's data." | The script executes in the embedding page's context; the script source must be trusted. |
| "`postMessage('*')` is safe for private data." | Specify a concrete target origin and verify `event.origin`/source/schema. |
| "Two opaque origins with `Origin: null` are same-origin." | Distinct opaque origins can both serialize to `null`. |
| "`document.domain` is the modern standard way to bypass SOP." | Legacy mechanism that is deprecated and should not be used in new designs. |
| "CSP `frame-ancestors` and CORS serve the same purpose." | `frame-ancestors` restricts framing; CORS permits reading certain HTTP responses. |
| "Java `HttpClient` calling an API means the browser can definitely call it." | Java does not enforce browser SOP/CORS, though server auth still applies. |
| "A rejected `fetch()` error is definitely HTTP `403`." | It could be CORS, network, TLS, CSP, or no readable HTTP response. |

## 23. Practice scenarios with answers

**Scenario 1 — Same host, different port.** Page `http://localhost:3000` fetches API `http://localhost:8080/data`. Same-origin or cross-origin?

**Answer:** **Cross-origin** because the ports differ. Valid CORS is needed if the browser wants JavaScript to read the response, or use a same-origin reverse proxy.

**Scenario 2 — Same HTTPS, different subdomain.** `https://app.example.test` calls `https://api.example.test`. Can the body be read freely because they share a parent domain?

**Answer:** **No.** The hosts differ, so it is cross-origin; the API must permit reading via CORS where applicable.

**Scenario 3 — Server returns `200` but JavaScript errors.** Network shows `200 OK` from a cross-origin API, and the response has no ACAO. Conclusion?

**Answer:** The HTTP request may have succeeded on the server, but the browser will not let JavaScript read the response. It is not that the server returned `403`.

**Scenario 4 — Browser sends `OPTIONS`.** A `PUT` with `Authorization` is sent cross-origin. Why is `OPTIONS` seen first?

**Answer:** That is a **CORS preflight**, asking the server whether the corresponding method and request headers are permitted. If preflight fails, `PUT` may not be sent.

**Scenario 5 — Using cookies.** Frontend and API have different subdomains but are same-site; `fetch` does not set `credentials`. Are cookies guaranteed to go along?

**Answer:** **No.** Fetch defaults to `same-origin`; cross-origin cookies require checking `credentials: 'include'`, cookie attributes, and CORS credentials policy.

**Scenario 6 — Wildcard.** The server returns `Access-Control-Allow-Origin: *` for a Fetch request using `credentials: 'include'`. Will JavaScript be allowed to read the credentialed response?

**Answer:** **No** under CORS. You must configure a specific origin, `Access-Control-Allow-Credentials: true`, and other matching conditions.

**Scenario 7 — Iframe containing bank.** An untrusted page embeds a bank iframe. Can it read `iframe.contentWindow.document.body`?

**Answer:** **No** when the iframe is cross-origin; SOP blocks sensitive DOM access.

**Scenario 8 — Sending messages between two pages.** A payment iframe needs to send results back to the main page. Which mechanism should be chosen?

**Answer:** `postMessage` with a specific `targetOrigin`, where the receiver checks `event.origin`/`event.source` and validates data/permissions.

**Scenario 9 — Cross-origin image.** An image from a CDN displays normally, but `canvas.getImageData` throws an error. Why?

**Answer:** The canvas may be **tainted** because the cross-origin image has not been permitted for pixel reading via appropriate CORS.

**Scenario 10 — `no-cors`.** A developer enables `mode: 'no-cors'` and gets `response.type === 'opaque'`. Can JSON be read?

**Answer:** **No.** An opaque response hides the body, headers, and actual HTTP status.

**Scenario 11 — Cross-site form submit.** A user is logged in, and another site submits a form to a settings-changing endpoint. Does SOP automatically block the request before it reaches the server?

**Answer:** **Not necessarily.** SOP does not replace CSRF protection; form submission can still occur depending on current web policies, cookies, and server policy.

**Scenario 12 — `Origin: null`.** Two different sandboxed iframes both produce `Origin: null`. Are they same-origin?

**Answer:** **That cannot be concluded.** Distinct opaque origins can both serialize to `null`.

**Scenario 13 — API reports `401`.** The server returns `401` with `WWW-Authenticate` and a valid ACAO. The frontend reads status `401`. Is this a CORS error?

**Answer:** **No.** CORS already permitted reading the response; the issue here is authentication.

**Scenario 14 — `curl` succeeds.** Curl reads the JSON API while the browser fails with CORS. Is the server's HTTP broken?

**Answer:** **Not necessarily.** Curl does not enforce browser CORS; inspect `Origin`/ACAO/preflight in DevTools.

**Scenario 15 — Using local proxy.** Frontend `:5173` fetches `/api/data`, and the dev proxy forwards the request to backend `:8080`. Does the browser see same-origin or cross-origin?

**Answer:** **Same-origin** based on the URL the browser sends to `:5173`. The proxy–backend hop is server-to-server communication.

**Scenario 16 — Redirect instead of proxy.** Frontend `:5173` returns `302 Location: http://localhost:8080/api/data`. The browser follows it. Does it remain same-origin?

**Answer:** **No.** The redirect target URL has a different port, so the request to the target is cross-origin.

**Scenario 17 — Reading storage.** `https://api.example.test` wants to read `localStorage` of `https://app.example.test` because they belong to the same company. Is this allowed?

**Answer:** **Not by default.** Storage is separated by origin along with other partitioning/privacy rules. An explicit and secure data-sharing protocol is required.

**Scenario 18 — Embedding denied by CSP.** An iframe reports `frame-ancestors 'self'` in the console. Will enabling ACAO allow embedding?

**Answer:** **No.** `frame-ancestors` is a framing policy; CORS does not replace it.

**Scenario 19 — HTTP/2.** Request headers contain `:authority: api.example.test` and `origin: https://app.example.test`. Are these two origins for the same URL?

**Answer:** **No.** `:authority` identifies the target authority, whereas `Origin` indicates the request-initiating origin under browser rules.

**Scenario 20 — CDN script.** A page loads a classic script from a cross-origin CDN. Once executed, is it "locked out" by SOP from reading the embedding page's data solely because it was loaded from a different origin?

**Answer:** **No.** A classic script executes within the embedding page's context. This is why script sources must be trusted and controlled.

## 24. Final checklist: checking SOP before concluding "CORS error"

1. **Determine the document's origin.** For HTTP(S) URLs, extract the exact scheme, host, and effective port.
2. **Determine the actual target URL.** Resolve relative URLs, check redirects, and verify the final origin.
3. **Classify the operation.** Sending a request, embedding a resource, reading a Fetch body, reading an iframe DOM, or accessing canvas/storage?
4. **Compare same-origin.** Different scheme, host, or port is cross-origin despite sharing an IP/parent domain.
5. **Do not substitute same-site for same-origin.** `SameSite` cookies and Fetch credentials follow different rules.
6. **If Fetch is cross-origin, inspect CORS.** `Origin`, `Access-Control-Allow-Origin`, and request conditions.
7. **If preflight occurs, inspect `OPTIONS` first.** Do not assume the main request was sent when preflight failed.
8. **If cookies/credentials are present, inspect ACAC and cookie attributes.** Wildcard ACAO is invalid for credentialed responses.
9. **For iframe errors, distinguish DOM SOP from CSP/frame policy.** Do not use ACAO to open DOM reading.
10. **If windows need to exchange data, use `postMessage` with origin/source/schema validation.**
11. **If an operation has side effects, apply auth, authorization, and CSRF separately.** SOP/CORS do not replace them.
12. **If Fetch rejects, check Network/Console.** Is there a real HTTP response, CORS block, CSP, TLS, redirect, or timeout?
13. **When testing with curl/Java, remember they are not browsers.** Success in curl does not confirm CORS configuration.
14. **Do not use `no-cors` to read data.** An opaque response does not provide a JSON body to JavaScript.
15. **If there is an opaque origin/`Origin: null`, avoid treating it as a trusted origin.**
16. **Keep error information safe.** Error responses also need an appropriate CORS policy when JS must read them, without leaking unauthorized data.

**Conclusion:** **The Same-Origin Policy is a critical browser security boundary** that prevents a script belonging to one origin from reading the DOM, storage, and HTTP responses of another origin by default. SOP **does not forbid every cross-origin request**, because the web still requires forms, navigation, images, scripts, and legitimate sharing mechanisms. Clearly understanding the distinction between **sending**, **embedding**, and **reading** helps design CORS properly, avoid confusing it with auth/CSRF, and debug client–server communication effectively.

### References

- [WHATWG HTML — Origin](https://html.spec.whatwg.org/multipage/browsers.html#origin): origin, opaque origins, and browsing contexts.
- [WHATWG URL — Origin](https://url.spec.whatwg.org/#origin): URL parsing, serialization, and origin definition.
- [WHATWG Fetch — CORS protocol](https://fetch.spec.whatwg.org/#http-cors-protocol): CORS checks, preflight, credential mode, and filtered responses.
- [RFC 6454 — The Web Origin Concept](https://www.rfc-editor.org/rfc/rfc6454.html): the web origin concept and `Origin` request header.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): URL targets, methods, response statuses, headers, and connections.
- [MDN — Same-origin policy](https://developer.mozilla.org/en-US/docs/Web/Security/Same-origin_policy): distinguishing cross-origin writes, embeds, reads, and Window/DOM access.
- [MDN — Cross-Origin Resource Sharing (CORS)](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS): CORS response headers, preflight, and credentials.
- [MDN — Window.postMessage](https://developer.mozilla.org/en-US/docs/Web/API/Window/postMessage): cross-window communication with origin checks.
- [MDN — Content Security Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/CSP): `connect-src`, `frame-ancestors`, and additional protections.
