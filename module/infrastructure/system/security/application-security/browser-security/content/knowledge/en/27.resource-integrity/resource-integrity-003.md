# Cross-origin resource — loading resources from another origin safely

> **Chapter:** Resource integrity  
> **Objective:** Understand how browsers load scripts, stylesheets, images, fonts, media, and data from other origins; distinguish no-CORS/CORS request modes, credentials, and opaque responses; configure the `crossorigin` attribute; combine CORS, Subresource Integrity (SRI), CORP, COEP, and CSP; and inspect actual resources with DevTools.

## 1. What is a cross-origin resource?

A web page rarely loads resources solely from its own origin. The UI might fetch JavaScript from a CDN, fonts from a provider, images from an image service, data from an API, or embed video from another platform.

A resource is considered **cross-origin** when the origin of the resource URL differs from the origin of the document or context initiating the request. For HTTP(S) URLs, an origin consists of scheme, host, and port.

Examples:

| Document | Resource | Relationship |
| --- | --- | --- |
| `https://app.example.com` | `https://app.example.com/assets/app.js` | Same-origin |
| `https://app.example.com` | `https://cdn.example.com/app.js` | Cross-origin |
| `https://app.example.com` | `http://app.example.com/logo.png` | Cross-origin and mixed content |
| `https://app.example.com` | `https://app.example.com:8443/api` | Cross-origin due to different port |
| `https://app.example.com` | `https://api.example.net/data` | Cross-origin |

Cross-origin does not mean cross-site. Two HTTPS subdomains can have different origins while sharing the same schemeful site. The browser uses origin, site, request mode, credentials mode, and resource type to decide how to handle requests.

## 2. Why don't browsers treat all cross-origin resources the same?

Different resource types serve different purposes:

- Scripts are loaded to execute in the document.
- Stylesheets are applied to format the UI.
- Images, audio, and video are displayed or played.
- Fonts are used to render text.
- Fetch/XHR retrieves data that JavaScript wants to read.
- Workers run code in a separate execution context.

If browsers forbade all cross-origin loads, CDNs, fonts, APIs, and web integrations would struggle to work. If browsers allowed every script to read every response, data across origins would lose its security boundaries.

Therefore, browsers have multiple mechanisms:

| Mechanism | Role |
| --- | --- |
| Same-Origin Policy (SOP) | Restricts how documents/scripts read cross-origin data |
| CORS | Allows servers to opt in so JavaScript can read cross-origin responses |
| CORP | Allows resource servers to restrict response usage in no-CORS requests |
| COEP | Requires cross-origin resources to opt in when a document chooses a strict embedder policy |
| CSP | Restricts which resource sources a document is permitted to load |
| SRI | Verifies external script/stylesheet content matches a declared hash |

These mechanisms complement one another. None of them replaces server-side authentication and authorization.

## 3. Request modes: no-CORS and CORS

The browser does not only check the URL; it also attaches a **mode** to the request.

### no-CORS mode

Some HTML elements default to loading cross-origin resources using no-CORS. The browser may allow the resource to be used for the element's purpose while restricting JavaScript from reading the response.

Image example:

```html
<img src="https://images.example.net/photo.jpg" alt="Photo">
```

The image can be displayed even if the server does not return CORS headers. However, if you draw this cross-origin image onto a canvas without proper CORS, the canvas becomes tainted and JavaScript cannot read pixels using canvas data-reading APIs.

### CORS mode

A CORS request requires the resource server to return headers permitting the requesting origin. Example:

```js
const response = await fetch("https://api.example.net/products");
const products = await response.json();
```

Fetch defaults to CORS mode. JavaScript can only read the response if the CORS check succeeds.

### no-cors is not a way to bypass CORS

```js
const response = await fetch("https://api.example.net/private", {
  mode: "no-cors",
});

console.log(response.type); // "opaque" if the request completes under no-CORS
```

An opaque response does not allow JavaScript to read the status, headers, or body as in a normal response. Choosing no-CORS does not turn a private API into a readable one.

## 4. Opaque responses and data-reading restrictions

When Fetch receives a cross-origin no-CORS response, the browser may return an **opaque response**. JavaScript sees a restricted Response object:

- `response.type` is `"opaque"`.
- Status is represented as 0.
- Headers cannot be read normally.
- Body cannot be read via `text()`, `json()`, or `blob()`.

Opaque responses are useful for certain resource loads where code does not need to read the content, but they are unsuitable for data APIs.

If the application needs to read the response:

1. Use CORS request mode (usually the default for Fetch).
2. Configure the resource server to return an appropriate `Access-Control-Allow-Origin`.
3. If sending credentials, configure a specific allow-origin and `Access-Control-Allow-Credentials: true`.
4. Only allow necessary methods/headers.

Do not use a service worker or client-side proxy to pretend to turn an opaque response into a readable one. If a proxy is needed, design a server-side proxy with authentication, authorization, destination URL validation, and SSRF protection.

## 5. How HTML elements load cross-origin resources

Each element type has a different request mode and set of requirements:

| Element/API | Common cross-origin behavior | Key notes |
| --- | --- | --- |
| Classic `<script src>` | Can load no-CORS if `crossorigin` is absent | Script can execute; detailed cross-origin errors are restricted |
| Module `<script type="module">` | Uses CORS | Server must allow the origin to load the module |
| `<link rel="stylesheet">` | Stylesheet can be applied cross-origin | Reading CSSOM is restricted without proper CORS |
| `<img>` | Typically no-CORS by default | Can display; canvas is tainted without CORS |
| `<audio>`, `<video>` | Can load cross-origin media | CORS required for certain operations reading/drawing frames onto canvas |
| `<link rel="preload">` | Mode depends on resource type and `crossorigin` attribute | Preload mode must match the subsequent consuming request |
| Fonts via `@font-face` | Typically requires cross-origin CORS | Font server must return CORS headers |
| Fetch/XHR | CORS mode by default | Requires server opt-in for JavaScript to read response |
| Worker | Worker script must satisfy same-origin/CORS rules per worker type and creation method | Do not assume cross-origin workers behave like images or classic scripts |

Do not infer request mode solely from the hostname. Inspect the element, attributes, initiator, and request in Network.

## 6. Classic scripts and module scripts

Classic script:

```html
<script src="https://cdn.example.net/library.js"></script>
```

A cross-origin classic script can be loaded and executed without CORS headers when CORS mode is not enabled. However, browsers usually restrict detailed error reporting passed to the calling page; many errors only appear generically as `Script error.`.

CORS mode can be enabled via the attribute:

```html
<script
  src="https://cdn.example.net/library.js"
  crossorigin="anonymous"
></script>
```

Then the CDN must return appropriate CORS headers. Benefits include receiving detailed error information and meeting CORS requirements for mechanisms such as cross-origin SRI.

Module scripts always use CORS:

```html
<script type="module" src="https://cdn.example.net/app.mjs"></script>
```

If the CDN does not return `Access-Control-Allow-Origin` for the module, the browser blocks the module even if the URL can be accessed directly in a browser tab. Subsequent imports in the module graph must also satisfy module loading rules.

## 7. Stylesheets, fonts, and CSSOM

Cross-origin stylesheets can be loaded and applied to a page without JavaScript reading the CSS content. However, accessing CSS rules via CSSOM may be restricted:

```js
const sheet = document.querySelector("link[rel=stylesheet]").sheet;

try {
  console.log(sheet.cssRules);
} catch (error) {
  console.error("Cannot read cross-origin CSSOM", error);
}
```

If reading cross-origin CSSOM is needed, the stylesheet must be loaded in CORS mode and the server must return appropriate CORS headers.

Cross-origin fonts typically require CORS. Example:

```css
@font-face {
  font-family: "BrandFont";
  src: url("https://fonts.example.net/brand.woff2") format("woff2");
  font-display: swap;
}
```

The font host must configure an appropriate ACAO for the page's origin. If the font fails to load, the browser may use a fallback font and log an error in the Console.

## 8. Images, canvas, and the crossorigin attribute

Cross-origin images can display without CORS:

```html
<img id="photo" src="https://images.example.net/photo.jpg" alt="Photo">
```

However, when drawn onto a canvas, the canvas becomes tainted if the image was not loaded successfully with CORS. Pixel-reading operations such as `getImageData()` or exporting canvas data may be blocked.

To use an image in a readable canvas:

```html
<img
  id="photo"
  src="https://images.example.net/photo.jpg"
  crossorigin="anonymous"
  alt="Photo"
>
```

The image server must return CORS headers, for example:

```http
Access-Control-Allow-Origin: https://app.example.com
Vary: Origin
```

Or use a wildcard if the resource is genuinely public and does not need credentials:

```http
Access-Control-Allow-Origin: *
```

Do not add `crossorigin="anonymous"` and assume the browser grants permission automatically. This attribute requests CORS; the server must still opt in.

## 9. What values does the crossorigin attribute have?

The `crossorigin` attribute controls the CORS settings attribute on certain HTML elements.

| Value | Request mode | Credentials mode |
| --- | --- | --- |
| Absent | Depends on element type; many resources use no-CORS | Depends on element type |
| `anonymous` or empty value | CORS | `same-origin` |
| `use-credentials` | CORS | `include` |

Example:

```html
<script
  src="https://cdn.example.net/app.js"
  crossorigin="anonymous"
></script>

<img
  src="https://images.example.net/avatar.png"
  crossorigin="use-credentials"
  alt="Avatar"
>
```

With `anonymous`, cross-origin requests do not send credentials under include mode; same-origin requests can still use credentials per same-origin rules. With `use-credentials`, the CORS request can send cross-origin credentials and the server must return a specific origin along with `Access-Control-Allow-Credentials: true`.

Only use `use-credentials` when cross-origin cookies or HTTP authentication are genuinely required. Credentials increase CSRF protection and privacy requirements.

## 10. CORS response headers

The resource server uses CORS response headers to opt in:

```http
Access-Control-Allow-Origin: https://app.example.com
Vary: Origin
```

Common headers:

| Header | Meaning |
| --- | --- |
| `Access-Control-Allow-Origin` | Origin permitted to read the response |
| `Access-Control-Allow-Credentials` | Allows the response to be shared with credentialed requests when set to `true` |
| `Access-Control-Allow-Methods` | Allowed methods during preflight |
| `Access-Control-Allow-Headers` | Allowed request headers during preflight |
| `Access-Control-Expose-Headers` | Additional response headers that JavaScript is allowed to read |
| `Access-Control-Max-Age` | Duration the browser can cache preflight results |
| `Vary: Origin` | Tells caches that the response can differ by request Origin |

ACAO usually contains a single specific origin or the wildcard `*`; it is not a comma-separated list of origins. If the server supports multiple origins, it must validate the request Origin against an allowlist and return the single matching permitted origin.

Example:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
```

When a request carries credentials, the browser rejects `Access-Control-Allow-Origin: *`. The server must return a specific origin and `Access-Control-Allow-Credentials: true`.

## 11. Simple requests and preflight

Certain CORS requests can be sent directly if they meet simple request conditions. Requests with methods, headers, or Content-Types outside the safelisted set typically require a preflight.

Example JSON request with a custom header:

```js
fetch("https://api.example.net/orders", {
  method: "PUT",
  headers: {
    "Content-Type": "application/json",
    "X-Request-Id": "req-123",
  },
  body: JSON.stringify({ status: "confirmed" }),
});
```

The browser may send a preflight:

```http
OPTIONS /orders HTTP/1.1
Origin: https://app.example.com
Access-Control-Request-Method: PUT
Access-Control-Request-Headers: content-type,x-request-id
```

The server responds:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Methods: PUT
Access-Control-Allow-Headers: Content-Type, X-Request-Id
Access-Control-Max-Age: 600
Vary: Origin
```

Only after the preflight succeeds does the browser send the actual request. If the preflight fails, the actual request is not sent in that CORS flow.

Do not confuse preflight with authentication. The OPTIONS endpoint must return the appropriate CORS policy; the actual request must still be authenticated and authorized independently.

## 12. CORS is not a mechanism to stop servers from receiving requests

For certain simple requests, the browser may send the actual request before knowing whether the response is allowed to be shared with JavaScript. If the CORS check fails, JavaScript cannot read the response, but the request may already have reached the server and the action may have occurred.

Therefore:

- CORS does not replace CSRF tokens.
- CORS does not replace SameSite cookies.
- CORS does not replace authorization.
- CORS is not a firewall against requests from command-line clients or other servers.
- CORS does not prevent users from accessing a URL directly.

If an endpoint modifies state, use appropriate HTTP methods, CSRF protection for cookie-based sessions, Origin/Fetch Metadata verification when appropriate, and server-side authorization checks.

## 13. Credentials and CORS

Fetch can send credentials depending on configuration:

```js
const response = await fetch("https://api.example.net/profile", {
  credentials: "include",
});
```

When credentials are sent cross-origin, the server needs:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
```

A credentialed CORS response cannot be combined with wildcard ACAO. Additionally, cookies remain subject to Secure, HttpOnly, SameSite, Domain, Path attributes, and browser third-party cookie policies.

Credentials mode `include` does not guarantee cookies will definitely be sent; cookie policies and browser privacy controls still apply. Never use CORS as a substitute for secure session design.

## 14. Subresource Integrity (SRI) for cross-origin resources

SRI allows the browser to verify that the content of a script or stylesheet matches a hash declared in the HTML. This is useful when loading static libraries from a CDN:

```html
<script
  src="https://cdn.example.net/library-4.2.0.min.js"
  integrity="sha384-BASE64_DIGEST"
  crossorigin="anonymous"
></script>
```

`BASE64_DIGEST` is a placeholder; it must be replaced with the real digest generated from the exact released file.

For cross-origin resources, SRI requires a CORS-enabled request and the server must return permitting CORS headers. The `crossorigin="anonymous"` attribute is commonly used to enable a CORS request without sending cross-origin credentials.

If the CDN does not return an appropriate ACAO, the browser cannot complete cross-origin SRI validation and the script/stylesheet is blocked. Simply adding the `integrity` attribute without configuring CORS on the CDN is insufficient.

SRI supports SHA-256, SHA-384, and SHA-512 algorithms. Use hashes generated from verified artifacts; never type digests manually and never take hashes from unverified sources.

## 15. Generating and maintaining SRI hashes

The hash must correspond exactly to the released resource content. Example generating a SHA-384 hash with OpenSSL:

```bash
openssl dgst -sha384 -binary library.min.js | openssl base64 -A
```

Then prepend the algorithm prefix:

```text
sha384-<base64-digest>
```

The build/deploy process should:

1. Obtain the package from a trusted source and lock dependency versions.
2. Verify the artifact or package per the project's supply-chain process.
3. Generate the hash from the exact file to be served by the CDN.
4. Write the hash into the HTML/template/manifest alongside the version.
5. Test browser resource loading and verify SRI succeeds.
6. When upgrading libraries, update the URL and hash in a single reviewed change.

If file content changes by even a single byte, the hash may no longer match and the browser blocks the resource. This is the desired behavior when a CDN or delivery path returns content differing from the approved artifact.

## 16. SRI does not replace CORS or CSP

The three mechanisms answer three different questions:

| Mechanism | Question |
| --- | --- |
| CSP | From which sources is the document permitted to load scripts? |
| CORS | Does the server permit this origin to read the response? |
| SRI | Does the downloaded script/stylesheet content match the expected hash? |

Example policy:

```http
Content-Security-Policy: script-src 'self' https://cdn.example.net
```

The policy permits the CDN source, but does not verify CDN content. SRI adds content verification:

```html
<script
  src="https://cdn.example.net/library.min.js"
  integrity="sha384-BASE64_DIGEST"
  crossorigin="anonymous"
></script>
```

CORS allows the browser to perform the cross-origin load in the mode required for SRI. If any one of these conditions is missing, the script may be blocked.

SRI also does not protect against scenarios where an attacker controls both the HTML and the integrity metadata, such as compromising the application publishing server. Therefore, protecting the build pipeline, deployment credentials, and HTML origin remains critical.

## 17. CORP and COEP in resource loading

CORP is a resource response header:

```http
Cross-Origin-Resource-Policy: same-origin
```

Main values:

- `same-origin`: only allows the same origin to use the resource in contexts where CORP applies.
- `same-site`: allows the same site.
- `cross-origin`: allows cross-origin.

CORP is primarily checked for no-CORS requests. It does not let JavaScript read the response; that still requires CORS.

COEP on a document:

```http
Cross-Origin-Embedder-Policy: require-corp
```

requires cross-origin resources to opt in appropriately:

- Resources loaded in CORS mode must pass the CORS check.
- Resources loaded in no-CORS mode require CORP permitting that context.

When enabling COEP, inventory images, scripts, fonts, media, workers, and third-party resources. A resource that previously rendered may be blocked if its server has not opted in.

COEP `credentialless` behaves differently from `require-corp` for certain cross-origin no-CORS requests and credentials; only choose it after verifying browser support and impact on cookies/authentication.

## 18. CSP source policies and resource origins

CSP limits the sources a document is permitted to load:

```http
Content-Security-Policy: default-src 'self'; script-src 'self' https://cdn.example.net; img-src 'self' https://images.example.net; font-src 'self' https://fonts.example.net; connect-src 'self' https://api.example.net
```

Common directives:

| Directive | Resource |
| --- | --- |
| `script-src` | Scripts |
| `style-src` | Stylesheets |
| `img-src` | Images |
| `font-src` | Fonts |
| `media-src` | Audio/video |
| `connect-src` | Fetch, XHR, WebSocket, and related connections |
| `worker-src` | Workers/service workers per CSP scope |
| `frame-src` | Frames loaded by the document |

A CSP allowlist does not replace CORS. Allowing an origin in `connect-src` does not make the server return ACAO; JavaScript still needs CORS to read the response. Similarly, `img-src` allows the browser to load images but does not keep a canvas untainted.

Do not add every CDN to `default-src` just to fix errors. Use narrow directives for each resource type.

## 19. Preload and crossorigin consistency

Resource hints can load resources before the parser reaches the consuming element. If preload and the actual request use different modes/credentials, the browser may fail to reuse the preloaded response or trigger duplicate requests.

Example module/script preload:

```html
<link
  rel="preload"
  href="https://cdn.example.net/app.js"
  as="script"
  crossorigin="anonymous"
>

<script
  src="https://cdn.example.net/app.js"
  crossorigin="anonymous"
></script>
```

Keep `crossorigin` and credentials mode consistent between preload and the consuming element. For cross-origin fonts:

```html
<link
  rel="preload"
  href="https://fonts.example.net/brand.woff2"
  as="font"
  type="font/woff2"
  crossorigin
>
```

Font preloads typically require the crossorigin attribute so the request mode matches how fonts are loaded.

## 20. Caching, CDNs, and Vary: Origin

If a server responds to CORS based on the request Origin, the response can differ by origin. Intermediate caches need to know this:

```http
Access-Control-Allow-Origin: https://app.example.com
Vary: Origin
Cache-Control: public, max-age=3600
```

If a CDN ignores `Vary: Origin` or the cache key excludes Origin in custom configurations, a response containing one origin's ACAO can be served to another origin. This causes CORS failures or unintended sharing expansion.

Points to check:

- Does the CDN preserve ACAO, ACAC, and Vary?
- Do 200 and 304 responses have consistent headers?
- If multiple origins are in the allowlist, does the server reflect strictly one matching origin?
- Is the cache key configured appropriately for Origin?
- Do preflight responses have an appropriate cache lifetime?
- When updating the allowlist, have old caches been purged or reached TTL expiry?

Do not use `Vary: Origin` as a substitute for cache key configuration if the CDN uses custom caching rules.

## 21. Choosing a strategy by resource type

| Scenario | Suitable loading approach | Required controls |
| --- | --- | --- |
| Public JS library from CDN | Classic script or module per app needs | CSP; SRI; CORS if using modules/cross-origin SRI |
| Font from font CDN | CSS `@font-face` | CORS on font response; CSP `font-src` |
| Public image | `img` no-CORS if display-only | CSP `img-src`; CORP if restricting no-CORS embedding |
| Image needing canvas pixel read | `img crossorigin="anonymous"` | CORS ACAO from image host |
| Data API | Fetch CORS | ACAO allowlist; credentials policy; authorization; CSRF if cookie session |
| Stylesheet needing CSSOM read | CORS-enabled stylesheet | `crossorigin` and ACAO |
| Video used in canvas | CORS-enabled media when reading frames | `crossorigin` and CORS at media host |
| Resource under COEP require-corp | CORS mode or no-CORS with CORP opt-in | CORS or CORP matching request mode |

Do not enable credentials for public resources when unnecessary. Do not set `cross-origin` CORP on private responses just to make an integration work.

## 22. Implementation example: CDN for scripts and fonts

Suppose the application at `https://app.example.com` uses a library and font from CDNs.

HTML:

```html
<script
  src="https://cdn.example.net/vendor-4.2.0.min.js"
  integrity="sha384-BASE64_DIGEST"
  crossorigin="anonymous"
></script>

<link
  rel="stylesheet"
  href="https://cdn.example.net/theme.css"
  crossorigin="anonymous"
>
```

Script/style responses from the CDN can return:

```http
Access-Control-Allow-Origin: https://app.example.com
Vary: Origin
Cross-Origin-Resource-Policy: cross-origin
```

CORP is meaningful for no-CORS requests; in this CORS-enabled example, the CORS check is the mechanism permitting loading/reading per the corresponding mode. If the CDN serves publicly to any website without credentials, wildcard ACAO can be considered.

Document CSP:

```http
Content-Security-Policy: default-src 'self'; script-src 'self' https://cdn.example.net; style-src 'self' https://cdn.example.net; font-src 'self' https://fonts.example.net; object-src 'none'; base-uri 'self'
```

Ensure:

- The SRI digest matches the exact script artifact.
- The CDN returns CORS headers for CORS-enabled requests.
- The font host returns an appropriate ACAO.
- CSP allows only necessary hosts.
- File versions and hashes are updated in sync during deployment.

## 23. Testing cross-origin resources with DevTools

Perform in a lab/staging environment with two origins you control, for example `https://app.example.test` and `https://cdn.example.test`. Do not use real tokens or private data.

### Step 1 — Create cross-origin resources

Serve an image, a script, and a JSON response from the test CDN origin. Record Content-Type and response headers.

### Step 2 — Test no-CORS

Load the image with `<img>` without the crossorigin attribute. Verify the image displays, yet the canvas is tainted if you draw the image onto a canvas and read pixels.

### Step 3 — Test CORS mode

Add `crossorigin="anonymous"` to the image and configure appropriate ACAO on the server. Draw onto the canvas again and test `getImageData()`. Then remove ACAO to observe the browser blocking the CORS-enabled request.

### Step 4 — Test Fetch

Use default Fetch to read JSON. Check for preflight if the request uses non-safelisted methods/headers. Test a wrong origin and verify JavaScript cannot read the response.

### Step 5 — Test SRI

Add `integrity` and `crossorigin="anonymous"` to the CDN script. Use the right digest to confirm the script loads successfully; then use a wrong digest in the lab to observe the browser blocking execution.

### Step 6 — Test CORP/COEP

Add CORP `same-origin` to a resource and try loading it via no-CORS from another app origin. Enable COEP `require-corp` on the lab document and check which resources are blocked due to missing CORS/CORP opt-in.

### Step 7 — Inspect Network

For each request, inspect:

- Initiator and initiating element/API.
- Request mode/credentials if displayed by DevTools.
- Request Origin and OPTIONS preflight.
- Response ACAO, ACAC, Vary, CORP.
- Document CSP/COEP.
- Console messages and SRI status.

Do not only test by opening the URL directly in a tab; inspect the request initiated from a real document because modes and policies can differ.

## 24. Common troubleshooting

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Cross-origin module script blocked | Missing ACAO or origin not permitted | Configure CORS on the module host |
| Classic script runs but errors only show `Script error.` | Script loaded via no-CORS | Use crossorigin and CORS headers if error details are needed |
| Image displays but canvas cannot be read | Image loaded via no-CORS tainting canvas | Use crossorigin anonymous and ACAO |
| Font fails to load | Cross-origin font lacks CORS | Add proper ACAO on font server |
| Fetch returns CORS error | Missing/wrong ACAO, wildcard credentials, or failed preflight | Inspect request/response and OPTIONS |
| Fetch no-CORS returns status 0 | Opaque response | Use CORS mode and server opt-in if reading is needed |
| CDN SRI script blocked | Wrong hash or cross-origin request lacks CORS | Verify artifact/hash and crossorigin/ACAO |
| Preload downloads twice | Preload mode/credentials differ from actual request | Sync crossorigin and resource attributes |
| Resource blocked after enabling COEP | Missing CORS or CORP opt-in | Inspect request mode and response policy |
| CDN returns ACAO of another origin | Cache does not vary by Origin | Configure Vary/cache key and purge cache |
| CSP blocks despite valid CORS | Origin not in matching CSP directive | Update CSP per resource type; keep CORS separate |

## 25. Common misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "Cross-origin resources are always blocked." | Many resource types can be loaded; response reading permissions depend on mode and policy. |
| "no-CORS lets you read APIs without CORS." | Fetch no-CORS returns an opaque response, forbidding reading body/status/headers. |
| "CORS is an authorization mechanism." | CORS controls browser sharing of responses with JavaScript; the server must still authenticate and authorize. |
| "If an image displays, the canvas can read it." | No-CORS images can display while tainting the canvas. |
| "Classic scripts and module scripts load identically." | Modules use CORS; classic scripts can load no-CORS if crossorigin is not enabled. |
| "SRI automatically allows loading from a CDN." | SRI checks content; cross-origin SRI also requires a CORS-enabled request and valid ACAO. |
| "CORP allows JavaScript to read responses." | CORS is what allows JavaScript to read cross-origin responses. |
| "CSP allowlist replaces CORS." | CSP restricts sources a document can load; CORS decides whether responses can be shared with scripts. |
| "crossorigin anonymous sends cross-origin cookies." | Anonymous uses same-origin credentials mode; use-credentials requests include. |
| "If a CDN URL opens directly in a tab, the script will definitely load." | Request mode, CSP, CORS, SRI, COEP, and MIME type can alter the outcome. |

## 26. Cross-origin resource implementation checklist

- List origins supplying scripts, styles, fonts, images, media, APIs, and workers.
- Distinguish same-origin, same-site, and cross-origin; do not use site as a substitute for origin allowlists.
- Identify the request mode for each element/API; do not use no-CORS to bypass CORS.
- Use strict CORS allowlists for APIs and resources JavaScript needs to read.
- Never combine credentialed CORS with wildcard ACAO; use ACAC and a specific origin.
- Add `Vary: Origin` and configure CDN/caches accordingly when responses depend on Origin.
- Use `crossorigin` matching actual needs; avoid use-credentials unless required.
- Use SRI for static scripts/stylesheets from CDNs; verify hashes from verified artifacts.
- For cross-origin SRI, enable CORS requests and configure ACAO on the CDN.
- Use CORP for no-CORS resources requiring restrictions; choose same-origin/same-site/cross-origin based on trust boundaries.
- When enabling COEP, inventory and opt in all cross-origin resources via CORS or CORP appropriately.
- Use specific CSP directives such as script-src, style-src, img-src, font-src, and connect-src.
- Check MIME types, redirects, caching, preload modes, and browser support.
- Protect APIs independently with authentication, authorization, and CSRF controls.
- Test using Network/Console on target browsers against real responses behind the CDN.

## 27. Self-check questions

1. Which URL components determine whether a request is cross-origin?
2. Why is cross-origin not synonymous with cross-site?
3. What does no-CORS mode allow, and what does it restrict?
4. Can an opaque response's status, headers, and body be read?
5. How do classic scripts and module scripts differ regarding CORS?
6. Why can an image display while still tainting a canvas?
7. How do crossorigin anonymous and use-credentials differ in credentials mode?
8. When does a browser send an OPTIONS preflight?
9. Why does CORS not replace CSRF protection or authorization?
10. Why does SRI for cross-origin scripts require a CORS-enabled request?
11. How do CORP and COEP work together?
12. Why must preload and the actual request align on crossorigin?
13. What is the role of Vary: Origin in caching?
14. Which different security questions do CSP, CORS, CORP, and SRI answer?

**Key takeaway:** Cross-origin resource loading depends on resource type, request mode, credentials, and browser policies. Use CORS when JavaScript needs to read responses; use CORP/COEP to control embedding of no-CORS resources; use SRI to verify script/stylesheet content; and use CSP to restrict loading sources. The crossorigin attribute must match the mode and server response. CORS, CORP, and SRI all supplement server-side authentication, authorization, and CSRF protection.
