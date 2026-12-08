# Security Response Headers — Establishing Browser-Enforced Protection Layers

> **Chapter:** Security headers  
> **Objective:** Understand what security response headers are, how browsers enforce them, and how to select, deploy, and verify key headers such as HSTS, nosniff, Referrer-Policy, Permissions-Policy, CSP, frame protection, COOP, COEP, CORP, and Cache-Control. Know how to avoid conflicting configurations across the application, reverse proxy, and CDN.

## 1. What is a security response header?

An HTTP response header is metadata sent by the server alongside a response to describe the content or instruct the browser on how to handle the response. Some headers serve a security role: they instruct the browser to restrict how resources are loaded, how data is shared, how windows are opened, how pages are embedded, or how content is stored.

Example:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
X-Content-Type-Options: nosniff
Referrer-Policy: strict-origin-when-cross-origin
X-Frame-Options: DENY
```

Browsers read these headers and apply the corresponding behavior. They form a client-side protection layer that complements server-side controls such as authentication, authorization, validation, CSRF protection, and data handling.

Security headers do not automatically fix vulnerabilities in the application. For example:

- HSTS instructs the browser to use HTTPS after receiving the policy over HTTPS.
- CSP restricts the sources and execution rules for content.
- Frame protection restricts which pages are allowed to embed the application.
- `nosniff` restricts the browser from guessing the MIME type in specified contexts.
- `Referrer-Policy` reduces the amount of URL information sent in the `Referer` header.

If the server still has DOM XSS, broken access control checks, or state-changing GET endpoints, security headers alone do not eliminate those bugs.

## 2. Differences between response headers and request headers

Security headers are typically configured on responses because the server wants to instruct the browser on how to handle the content returned by the server.

| Type | Transmission direction | Example |
| --- | --- | --- |
| Request header | Browser/client → server | Origin, Referer, Sec-Fetch-Site |
| Response header | Server → browser/client | Content-Security-Policy, Strict-Transport-Security |
| Bidirectional or context-dependent header | Can appear in requests/responses with different meanings | Cache-Control |

Do not confuse request headers sent by the browser with response policies configured by the server. For example, the server can inspect the request `Origin` header to defend against CSRF; whereas the response `Access-Control-Allow-Origin` header is part of the CORS policy.

A header can be added at multiple layers:

1. Application/framework.
2. Web server such as Nginx or IIS.
3. Reverse proxy or API gateway.
4. CDN/edge.

The browser only enforces the final response it receives. Therefore, you must verify headers across the actual production request path, including redirects, error responses, and caches.

## 3. Common security header groups

| Header | Primary purpose |
| --- | --- |
| `Strict-Transport-Security` | Remembers that the host should only be accessed over HTTPS |
| `X-Content-Type-Options` | Prevents MIME sniffing in browser-supported contexts |
| `Referrer-Policy` | Controls URL information sent in `Referer` |
| `Permissions-Policy` | Restricts the use of certain browser features |
| `Content-Security-Policy` | Restricts resource sources, scripts, and how the page can be embedded |
| `X-Frame-Options` | Legacy compatibility layer to restrict framing |
| `Cross-Origin-Opener-Policy` | Controls browsing context relationships with cross-origin windows |
| `Cross-Origin-Embedder-Policy` | Sets conditions when a document loads cross-origin resources |
| `Cross-Origin-Resource-Policy` | Allows or restricts other sites/origins from loading a resource |
| `Cache-Control` | Controls caching, especially for sensitive responses |
| `Set-Cookie` | Sets cookies and attributes protecting session cookies |

Not every header needs the same value across all routes. HTML pages, JSON APIs, file downloads, and static assets have different requirements.

## 4. Strict-Transport-Security (HSTS)

HSTS instructs the browser to use HTTPS when revisiting the declared host. The server sends:

```http
Strict-Transport-Security: max-age=31536000
```

`max-age` is the number of seconds the browser remembers the policy. In this example, the duration is one year.

Once the browser has remembered HSTS for a host, it automatically upgrades subsequent HTTP visits to HTTPS before sending a network request. This helps reduce downgrade risks and certain SSL stripping scenarios.

### Only send HSTS over HTTPS

Browsers only accept HSTS from secure HTTPS responses (with special exceptions for localhost in some implementations). A header received over HTTP does not establish a trustworthy HSTS policy.

HSTS does not replace a valid TLS certificate. The server must still configure HTTPS properly, renew certificates, and redirect HTTP to HTTPS for clients that do not yet have the policy cached.

### includeSubDomains

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

`includeSubDomains` applies the policy to subdomains of the host. Enable it only when **all accessible subdomains support HTTPS**. An older HTTP-only subdomain may become inaccessible once the browser remembers the policy.

### preload

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains; preload
```

`preload` is a signal associated with browser HSTS preload programs; adding this token to the header does not automatically add the domain to the preload list. Enrollment has its own eligibility criteria, and removal from the list can take browser release cycles. Treat this as a long-term operational commitment.

### HSTS rollout path

1. Ensure all required routes and subdomains work over HTTPS.
2. Redirect HTTP to HTTPS and check for mixed content resources.
3. Start with a short `max-age` in staging or early production.
4. Monitor access errors and certificate issues.
5. Gradually increase `max-age` once stability is confirmed.
6. Only add `includeSubDomains`/`preload` after auditing the entire domain inventory.

## 5. X-Content-Type-Options: nosniff

The server should declare the correct MIME type using `Content-Type`. The header:

```http
X-Content-Type-Options: nosniff
```

instructs the browser not to guess the MIME type in contexts defined by the specification, particularly for scripts and stylesheets. This reduces the risk of a data response being interpreted by the browser as executable content due to MIME sniffing.

Example:

```http
Content-Type: application/json; charset=utf-8
X-Content-Type-Options: nosniff
```

For JavaScript:

```http
Content-Type: text/javascript; charset=utf-8
X-Content-Type-Options: nosniff
```

Do not serve JavaScript files with an arbitrary image or text MIME type and rely on the browser guessing correctly. Ensure the server, storage, and CDN preserve the correct `Content-Type` for each resource.

`nosniff` does not replace upload validation, does not make malicious files safe, and does not replace CSP. If the application allows users to upload files, store and serve content with a secure architecture, considering a separate origin and appropriate `Content-Disposition`.

## 6. Referrer-Policy: limiting Referer information

When the browser navigates or loads resources, it can send a `Referer` request header indicating the source page. A full URL sometimes contains sensitive query parameters or paths such as invite codes, emails, search terms, or transaction identifiers.

Response header:

```http
Referrer-Policy: strict-origin-when-cross-origin
```

Common values:

| Value | General behavior |
| --- | --- |
| `no-referrer` | Do not send `Referer` |
| `same-origin` | Send `Referer` only for same-origin requests |
| `origin` | Send only the origin, without path/query |
| `strict-origin` | Send origin; omit when navigating from HTTPS down to HTTP |
| `origin-when-cross-origin` | Send full URL for same-origin, origin only for cross-origin |
| `strict-origin-when-cross-origin` | Full URL for same-origin; origin only for cross-origin; omit on HTTPS → HTTP downgrade |
| `no-referrer-when-downgrade` | Legacy value; can send full URL cross-origin if not a downgrade |
| `unsafe-url` | Can send full URL even cross-origin; avoid unless there is a clear reason |

Modern browsers typically default to `strict-origin-when-cross-origin`, but applications should set an explicit policy to avoid relying on defaults or environment variations.

`Referrer-Policy` is not CSRF protection. Do not use `Referer` as authentication proof; if you need to validate the source of state-changing requests, the server must enforce `Origin`/`Referer` rules together with CSRF tokens and authorization.

### Meta tags and per-link attributes

A policy can be declared at the document level via a response header, a `meta` element, or certain attributes on links/resources. Response headers are the clearest and easiest option to manage:

```html
<meta name="referrer" content="strict-origin-when-cross-origin">
<a href="https://external.example" rel="noreferrer">Open external page</a>
```

`rel="noreferrer"` can prevent sending the referrer for that link and usually also implies `noopener`. Choose based on privacy and functional requirements.

## 7. Permissions-Policy: restricting browser features

`Permissions-Policy` allows the server to restrict the document and embedded content from using specific browser features, such as camera, microphone, geolocation, or fullscreen.

Example locking down several features:

```http
Permissions-Policy: camera=(), microphone=(), geolocation=()
```

Example allowing only the document's own origin:

```http
Permissions-Policy: camera=(self), microphone=(self), geolocation=(self)
```

An application that only needs fullscreen can configure just that feature instead of granting broad permissions.

| Example directive | Intended effect |
| --- | --- |
| `camera=()` | Do not allow any document under the policy to use the camera |
| `microphone=()` | Disallow microphone use |
| `geolocation=()` | Disallow geolocation use |
| `fullscreen=(self)` | Restrict fullscreen to the same origin |
| `payment=()` | Disable the Payment Request API where supported by the policy |

`Permissions-Policy` does not grant permission to access the camera or microphone. The browser still enforces permission prompts, secure context requirements, and other conditions. The policy only further restricts feature usage.

### iframes and delegated permissions

The parent page can restrict features via the header, while an iframe may also require the `allow` attribute:

```html
<iframe
  src="https://video.partner.example/"
  allow="fullscreen"
  title="Video"
></iframe>
```

The final permission depends on the parent page's policy, the child document's policy, the `allow` attribute, and browser permissions. Do not add features to the allowlist if the widget does not need them.

Directive names and support levels can vary across browsers. Check the list of features the product actually uses and test on target browsers; do not copy a broad permission list across every route.

## 8. Content-Security-Policy: controlling resources and page behavior

CSP is one of the most important security response headers. It tells the browser which sources are allowed to load and execute scripts, styles, images, fonts, frames, network connections, and many other resource types.

Starting example:

```http
Content-Security-Policy: default-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'
```

Several important directives:

| Directive | Scope |
| --- | --- |
| `default-src` | Fallback for multiple resource types |
| `script-src` | Scripts and JavaScript execution sources |
| `style-src` | Stylesheets and certain inline style contexts |
| `img-src` | Images |
| `connect-src` | Fetch, XHR, WebSocket, and related connections |
| `font-src` | Fonts |
| `frame-src` | Frames that the current page is allowed to load |
| `frame-ancestors` | Origins allowed to embed the current page |
| `object-src` | Plugins/objects; typically set to `'none'` |
| `base-uri` | Allowed `<base>` element URLs |
| `form-action` | Form submission targets |

A real-world policy must be tailored to the application's actual resources. Avoid adding `'unsafe-inline'`, `'unsafe-eval'`, or wildcards just to silence console errors. For scripts, prefer nonces/hashes and consider `strict-dynamic` when the script loader is controlled.

### frame-ancestors and clickjacking

If the page does not need to be embedded:

```http
Content-Security-Policy: frame-ancestors 'none'
```

If only the same origin is allowed:

```http
Content-Security-Policy: frame-ancestors 'self'
```

`frame-ancestors` checks the entire ancestor chain and must be delivered via an HTTP response header; it does not fall back from `default-src` and has no effect via a `<meta>` CSP tag. This is a critical directive for clickjacking defense.

## 9. X-Frame-Options: legacy framing compatibility

`X-Frame-Options` (XFO) is a legacy header used to restrict whether a page can be embedded:

```http
X-Frame-Options: DENY
```

Common values:

- `DENY`: disallows displaying the page in any frame.
- `SAMEORIGIN`: allows framing only by the same origin.

`ALLOW-FROM` is obsolete and not consistently supported across modern browsers. If you need to allowlist cross-origin partners, use CSP `frame-ancestors`.

In modern browsers that support `frame-ancestors`, that CSP directive takes precedence over XFO. XFO can be kept for legacy browser support; choose a value compatible with your actual embedding requirements.

Do not confuse `frame-ancestors` with `frame-src`: one controls who can embed your page, while the other controls where your page can load frames from.

## 10. COOP: Cross-Origin-Opener-Policy

COOP controls whether a document shares a browsing context group with the window that opened it or windows it opens. It helps isolate opener relationships across sites and reduces certain risks related to cross-origin window references.

Example:

```http
Cross-Origin-Opener-Policy: same-origin
```

Common values:

| Value | General meaning |
| --- | --- |
| `unsafe-none` | Default broadly compatible behavior |
| `same-origin` | Share a browsing context group only with same-origin documents matching COOP rules |
| `same-origin-allow-popups` | Allows certain popups with default COOP to share the group while isolating other relationships |
| `noopener-allow-popups` | Isolates the opener while still allowing certain popups to retain relationships under its rules |

COOP can cause `window.opener` on one side to become `null` or place windows in different browsing context groups. This can affect popup login flows, payments, OAuth/OIDC, and legacy opener-based integrations.

Do not enable `same-origin` across the entire application without testing popup flows. Choose the policy according to your architecture and verify browser support.

## 11. COEP: Cross-Origin-Embedder-Policy

COEP controls the conditions under which a document loads cross-origin resources. A common value is:

```http
Cross-Origin-Embedder-Policy: require-corp
```

With `require-corp`, cross-origin resources loaded under relevant modes must have compatible CORS or CORP headers. This helps the application achieve cross-origin isolated state when properly combined with COOP and other conditions.

Another value:

```http
Cross-Origin-Embedder-Policy: credentialless
```

`credentialless` allows certain cross-origin `no-cors` requests to be loaded without sending credentials, according to browser support rules. It is not a way to bypass origin controls; resources and browser compatibility still need to be tested.

COEP can break third-party resources if a CDN/image/font/script does not return appropriate CORS or CORP headers. Before enabling enforcement, inventory all cross-origin resources.

## 12. CORP: Cross-Origin-Resource-Policy

CORP is used by the **resource** server to restrict which sites/origins can load the resource in certain cross-origin `no-cors` contexts:

```http
Cross-Origin-Resource-Policy: same-origin
```

Values:

| Value | Meaning |
| --- | --- |
| `same-origin` | Only allows same-origin loading within CORP scope |
| `same-site` | Allows same-site |
| `cross-origin` | Allows cross-origin |

For example, an endpoint returning private data or internal assets can use CORP `same-origin` if it does not need to be embedded or loaded from other sites.

CORP is not CORS:

- CORS allows cross-origin JavaScript to read the response when the server permits it.
- CORP primarily controls whether a resource can be embedded/loaded in `no-cors` contexts.
- CORP does not grant cross-origin JavaScript permission to read the response.

Setting CORP too strictly can block legitimate images, fonts, or resources. Choose the policy based on each resource's purpose.

## 13. COOP, COEP, and cross-origin isolation

Certain performance- or timing-sensitive APIs, such as `SharedArrayBuffer` in modern browsers, require the document to be cross-origin isolated. Typically, this requires combining:

```http
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Embedder-Policy: require-corp
```

When properly configured and supported by the browser, the document can satisfy the cross-origin isolation requirements. Check the status in the browser:

```js
console.log(window.crossOriginIsolated);
```

A value of `true` indicates the document is cross-origin isolated according to the browser; `false` means the requirements are not met or the browser does not support it in that context.

Enabling COEP usually requires auditing every script, worker, font, image, iframe, and third-party resource. Do not just add the two headers and assume the application is isolated; inspect the response of each resource and Console errors.

## 14. Cache-Control: preventing unintended caching of sensitive content

`Cache-Control` governs how browsers and shared caches store responses. For account content, personal data, or responses containing sensitive information, an explicit policy is usually needed:

```http
Cache-Control: no-store
```

Distinguish between directives:

| Directive | Meaning |
| --- | --- |
| `no-store` | Caches must not store the response |
| `no-cache` | May be stored, but must revalidate before reuse |
| `private` | Only the user agent's private cache may store it; shared caches must not store it |
| `public` | Allows shared caches to store it if other conditions are met |
| `max-age=N` | Freshness lifetime in seconds |
| `s-maxage=N` | Freshness lifetime for shared caches |

Example for a response containing account data:

```http
Cache-Control: private, no-store
```

`no-store` is generally appropriate when neither the browser nor shared caches should store the response. `no-cache` does not mean "do not store"; it requires revalidation before using a cached copy. Do not use these directives as a substitute for authorization or clearing data already stored elsewhere by the application.

For static assets with a version/hash in the filename, long-term caching can be appropriate:

```http
Cache-Control: public, max-age=31536000, immutable
```

Use this only when the URL changes whenever the content changes. Never long-cache dynamic HTML or private data as immutable public assets.

## 15. Set-Cookie and session protection attributes

`Set-Cookie` is a critical response header for applications using session cookies:

```http
Set-Cookie: __Host-session=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

| Attribute | Role |
| --- | --- |
| `Secure` | Browser sends the cookie only over a secure connection |
| `HttpOnly` | JavaScript cannot read the cookie via `document.cookie` |
| `SameSite` | Restricts sending the cookie in certain cross-site contexts |
| `Path` | Limits the path to which the browser sends the cookie |
| `Domain` | Expands the cookie to the specified domain/subdomains; avoid if unnecessary |
| `Max-Age` / `Expires` | Controls cookie lifetime |
| `__Host-` prefix | Requires `Secure`, `Path=/`, and no `Domain` in supporting browsers |

Do not put multiple cookies into a single header by arbitrarily joining them with commas. Each cookie should be issued in its own `Set-Cookie` header; commas also have special meaning inside the `Expires` attribute.

Cookie flags do not replace session rotation, server-side revocation, CSRF tokens, or authorization.

## 16. CORS is not a single security response header

CORS is configured via a group of response headers, for example:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
```

These headers control whether the browser allows JavaScript from another origin to read the response. CORS does not replace CSP, SOP, CSRF protection, or `postMessage` origin validation.

Avoid this configuration:

```http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
```

Browsers do not allow a wildcard origin combined with credentials in a CORS response in this way. For credentialed requests, the server must return a specific verified origin and usually needs `Vary: Origin` if the response varies by `Origin`.

Do not arbitrarily reflect any request `Origin` into `Access-Control-Allow-Origin`. Use an exact allowlist and also check preflight requests.

## 17. Legacy headers and headers no longer to rely on

Some headers were used historically but are now deprecated, superseded, or should not be treated as primary defenses:

| Header | Status and recommended handling |
| --- | --- |
| `X-XSS-Protection` | Legacy browser XSS auditor; unreliable and removed/no longer recommended. Do not use in place of CSP and output encoding. |
| `Public-Key-Pins` (HPKP) | Removed due to the risk of accidentally locking out a domain; do not deploy newly. |
| `Expect-CT` | No longer needed in modern browsers; do not use as a primary Certificate Transparency control. |
| `X-Frame-Options: ALLOW-FROM` | Obsolete and inconsistently supported; use CSP `frame-ancestors`. |
| `X-Permitted-Cross-Domain-Policies` | Legacy header for Flash/PDF plugins; evaluate only if the system genuinely still depends on legacy clients. |
| `X-Download-Options` | Legacy header primarily for Internet Explorer; does not replace `Content-Disposition` and modern download handling. |

`Server` or `X-Powered-By` can disclose technology stack details. Hiding them reduces some fingerprinting but does not replace patching, secure configuration, and dependency management.

## 18. Designing headers by response type

Do not apply an identical set of headers to every type of response. Classify them:

| Response | Controls typically worth considering |
| --- | --- |
| Login/account pages | HSTS, CSP, `frame-ancestors`, `Referrer-Policy`, `nosniff`, `Cache-Control`, cookie flags |
| Public HTML pages | HSTS, CSP, frame policy as needed, `Referrer-Policy`, `nosniff` |
| JSON APIs | Correct `Content-Type`, `nosniff`, CORS if needed, `Cache-Control` by sensitivity, CORP if appropriate |
| Static JavaScript/CSS | Correct MIME type, `nosniff`, versioned caching, CORS/SRI if cross-origin |
| Images/fonts/video | Correct `Content-Type`, cache policy, CORP/CORS based on how they are embedded |
| File downloads | Appropriate `Content-Disposition`, correct MIME type, `nosniff`, and cache policy |
| Embeddable widget pages | Specific `frame-ancestors` allowlist, CSP, and clear `postMessage` protocol |

For example, `frame-ancestors` is only meaningful for documents that can be embedded; applying it to a JSON API does not create a clickjacking policy for another HTML page. Conversely, CORS on an API does not replace framing protection for the login page.

## 19. Deploying across the application, reverse proxy, and CDN

A response may pass through multiple layers. If the application sends a CSP header but the CDN adds another CSP header, the browser enforces both policies simultaneously. If the reverse proxy overwrites headers, the final policy may differ from what is configured in source code.

Principles:

- Choose a single authoritative source of configuration for each header group.
- If responsibilities must be split, clearly define which layer is allowed to add, modify, or remove headers.
- Do not emit two conflicting values for HSTS, `Referrer-Policy`, `Permissions-Policy`, or single-valued headers without understanding browser behavior.
- With multiple enforced CSP policies, understand that all are enforced concurrently; a broader policy does not reopen permissions blocked by another policy.
- Test 200 responses, redirects, 401/403, 404/500, and responses served from CDN/cache.
- Ensure headers are present on all sensitive routes, not just the homepage.
- Test headers on both HTTP and HTTPS; HSTS is only accepted from secure responses.

### Express example

Illustrative example of adding headers in middleware:

```js
app.use((req, res, next) => {
  res.setHeader("X-Content-Type-Options", "nosniff");
  res.setHeader("Referrer-Policy", "strict-origin-when-cross-origin");
  res.setHeader("X-Frame-Options", "DENY");
  res.setHeader(
    "Content-Security-Policy",
    "default-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'"
  );

  // Only enable HSTS when the request is genuinely served over HTTPS
  // or a properly configured trusted HTTPS proxy.
  if (req.secure) {
    res.setHeader(
      "Strict-Transport-Security",
      "max-age=31536000"
    );
  }
  next();
});
```

This is a minimal example and does not replace per-route and framework-specific configuration. When running behind a reverse proxy, `req.secure` is only trustworthy if `trust proxy` is configured properly; otherwise, HSTS might not be added or might be added incorrectly. Real applications should use maintained middleware libraries and centralized CSP configuration.

### Nginx example

```nginx
add_header X-Content-Type-Options "nosniff" always;
add_header Referrer-Policy "strict-origin-when-cross-origin" always;
add_header X-Frame-Options "DENY" always;
add_header Strict-Transport-Security "max-age=31536000" always;
```

Only place HSTS inside the HTTPS `server` block. In Nginx, `add_header` inheritance rules depend on context and can change when a nested `location` block declares its own `add_header`; verify the live configuration to avoid losing headers on certain routes. If CSP is managed upstream, do not accidentally add another policy.

## 20. Safe rollout: observe, test, enforce

Do not enable every header with the strictest values in production without understanding application flows. Some headers can break popup logins, CDN assets, partner widgets, or legacy subdomains.

Rollout path:

1. **Inventory:** identify response types, resource sources, subdomains, popups, iframes, and sensitive data.
2. **Define policy:** choose the minimum required values for each route/response.
3. **Staging:** enable headers in a production-like environment and test core flows.
4. **Report-Only:** use CSP Report-Only when evaluating CSP; log violations and triage them.
5. **Canary:** roll out to a small group or lower-risk routes first.
6. **Monitor:** watch for browser errors, login, payment, analytics, widget, and cache issues.
7. **Enforcement:** switch the policy to enforcing mode after addressing legitimate dependencies.
8. **Maintain:** review whenever adding new subdomains, CDNs, scripts, iframes, browser features, or vendors.

For HSTS, increase `max-age` in stages and enable `includeSubDomains`/`preload` only after a complete inventory. For COEP/COOP, test popups and all cross-origin resources. For `Permissions-Policy`, verify which features iframes actually need.

## 21. Verifying security headers with DevTools

Perform these checks on a lab or staging application you are authorized to test.

### Step 1 — Inspect the final response

1. Open DevTools → Network.
2. Reload the page with controlled caching.
3. Select the main document response.
4. Inspect the Response Headers section.
5. Note the headers, values, number of occurrences, and response source if displayed by the browser.

Check both redirects and the final response; headers on a redirect do not automatically carry over as the policy on the final document.

### Step 2 — Functional verification

- **HSTS:** visit via HTTPS, verify the header, and test HTTP navigation in a lab profile after the browser has recorded the policy.
- **nosniff:** inspect the `Content-Type` of scripts, stylesheets, and API responses.
- **Referrer-Policy:** navigate from a lab page to another lab origin and observe the `Referer` request header.
- **Permissions-Policy:** attempt to invoke a disabled feature and inspect Console/permission behavior.
- **CSP/frame-ancestors:** attempt to embed the page from a disallowed origin.
- **COOP/COEP/CORP:** check the Console and cross-origin resource loading errors; check `window.crossOriginIsolated` when needed.
- **Cache-Control:** inspect responses containing sensitive data and caching/revalidation behavior.
- **Set-Cookie:** inspect `Secure`, `HttpOnly`, `SameSite`, `Domain`, and `Path` under Application/Storage.

### Step 3 — Check across multiple routes and network layers

Repeat for:

- Login and account pages.
- Settings pages and sensitive actions.
- JSON APIs.
- Static files and uploads/downloads.
- 401/403/404/500 error pages.
- Responses via CDN/reverse proxy and cache hits.

A correct header on the homepage does not prove every application response is protected.

## 22. Troubleshooting common issues

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Browser still loads HTTP after enabling HSTS | Header was only sent over HTTP, no HTTPS policy yet, or `max-age` is 0 | Verify HTTPS response and HSTS `max-age` |
| Subdomain becomes inaccessible after HSTS | `includeSubDomains` enabled while a subdomain lacks HTTPS | Restore HTTPS on the subdomain; audit before enabling `includeSubDomains` |
| Script/stylesheet blocked due to `nosniff` | Wrong `Content-Type` or server returns inappropriate MIME type | Fix MIME type at the app/storage/CDN |
| `Referer` not as expected | `Referrer-Policy` at document, link, or different browser context | Inspect response headers and element-level policies |
| Camera/microphone fails inside iframe | `Permissions-Policy` or iframe `allow` does not grant the feature | Identify required features and delegate with proper scope |
| Page blocked inside iframe | `frame-ancestors` or XFO disallows the embedding origin | Check the full ancestor chain and allowlist |
| OAuth popup loses `opener` | COOP/`noopener` splits the browsing context | Redesign callback using standard protocols rather than arbitrarily relaxing policy |
| Cross-origin images/fonts/scripts blocked | Incompatible COEP/CORP/CORS | Inspect each resource's response and choose appropriate policies |
| API cached for wrong user | Inappropriate `Cache-Control` or CDN ignores variation | Set `private`/`no-store` appropriately and verify cache keys |
| Header disappears on certain routes | Middleware skipped or proxy/location block overwrites it | Inspect actual responses per route |
| Two CSP headers cause unexpected blocks | Multiple enforced policies applied concurrently | Consolidate configuration and inspect all CSP headers |

## 23. Common misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "Having security headers means the app has no XSS." | Headers reduce some impact; source-to-sink hygiene, output encoding, and safe DOM practices remain essential. |
| "HSTS replaces TLS certificates." | HSTS only directs the browser to use HTTPS; server TLS and certificates must still be valid. |
| "`nosniff` makes all uploaded files safe." | It restricts MIME sniffing; uploads still require validation, isolation, and proper `Content-Disposition`. |
| "`Referrer-Policy` is CSRF protection." | It controls `Referer`; CSRF requires tokens, origin checks, and authorization. |
| "`Permissions-Policy` grants camera permission." | It restricts features; browser permissions and secure context rules still apply. |
| "`frame-src` stops other websites from embedding my page." | `frame-src` controls frames my page loads; `frame-ancestors` controls who can embed my page. |
| "CORS allows servers to access browser data." | CORS controls whether cross-origin scripts can read responses; it does not replace SOP/CSRF or server authorization. |
| "COEP just requires enabling one header." | Cross-origin resources must satisfy CORS/CORP and browser support requirements. |
| "`no-cache` means do not store." | `no-cache` allows storing but requires revalidation; `no-store` forbids storing the response. |
| "Adding a header at one layer guarantees the browser receives it." | CDNs/proxies/frameworks can overwrite, strip, or duplicate headers. |

## 24. Security response header checklist

- Identify which responses are HTML, APIs, static assets, uploads/downloads, and private data.
- Send HSTS over HTTPS; enable `includeSubDomains`/`preload` only after auditing all subdomains.
- Set accurate `Content-Type` headers and `X-Content-Type-Options: nosniff`.
- Choose an appropriate `Referrer-Policy`; avoid `unsafe-url` without justification.
- Restrict `Permissions-Policy` to actually needed features.
- Build CSP around real application resources; prefer nonces/hashes for scripts and use `frame-ancestors` against clickjacking.
- Keep `X-Frame-Options` as a legacy compatibility layer where appropriate.
- Evaluate COOP/COEP/CORP alongside popups, iframes, and cross-origin resources.
- Set appropriate `Cache-Control` for sensitive responses and versioned assets.
- Protect session cookies with `Secure`, `HttpOnly`, `SameSite`, and proper scope.
- Configure CORS using an origin allowlist; do not arbitrarily reflect `Origin`.
- Remove reliance on deprecated headers such as `X-XSS-Protection`, HPKP, and XFO `ALLOW-FROM`.
- Establish a single authoritative configuration source for headers; avoid duplicate or conflicting headers.
- Verify final responses across all routes, status codes, redirects, CDNs, and caches.
- Roll out via staging/Report-Only/canary, monitor errors, and maintain as architecture evolves.

## 25. Self-check questions

1. How do security response headers differ from request headers?
2. Why is HSTS only accepted by browsers from HTTPS responses?
3. What issue can `includeSubDomains` cause if an HTTP-only subdomain still exists?
4. Which risks does `X-Content-Type-Options: nosniff` mitigate, and which risks does it not solve?
5. How does `strict-origin-when-cross-origin` send `Referer` information?
6. How does `Permissions-Policy` differ from browser permission prompts?
7. In what control direction does `frame-ancestors` differ from `frame-src`?
8. How do COOP, COEP, and CORP address different cross-origin boundaries?
9. How does `no-store` differ from `no-cache`?
10. Why must headers be inspected on the final response behind CDNs and reverse proxies?
11. Does a CORS response header replace CSRF protection?
12. Why is rollout and testing needed per response type?

**Key takeaway:** Security response headers are server-sent directives enforced by browsers to protect documents, resources, cookies, and caches. Choose headers by response type and threat model: HSTS for HTTPS, `nosniff` for MIME handling, `Referrer-Policy` for privacy, `Permissions-Policy` for browser features, CSP/frame protection for content and framing, COOP/COEP/CORP for cross-origin boundaries, and `Cache-Control` for sensitive data. Verify the final response across every network layer and combine headers with server-side security controls.
