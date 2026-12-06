# What Is an Origin: Scheme, Host, and Port

In web development, we frequently hear terms such as **same-origin**, **cross-origin**, **Same-Origin Policy (SOP)**, and **CORS**. To understand why a page at `http://localhost:5173` calling an API at `http://localhost:8080` encounters a CORS error, or why two subdomains of the same company are still considered different origins, you first need to understand how browsers determine an **origin from a URL**.

The **origin** of an HTTP(S) URL is defined by the tuple:

> **Origin = (scheme, host, port)**.

For example, the URL `https://shop.example.test:8443/products?id=42` has the origin **`https://shop.example.test:8443`**. The path `/products`, the query `?id=42`, and the fragment (if any) **do not belong to the origin**. Changing **any single component** among scheme, host, or port to a different value after normalization can make two URLs **cross-origin**.

This lesson belongs to the **Origins and CORS** chapter of the **HTTP request–response fundamentals** module. The concept of origin is foundational for reading **URLs, request headers, response headers, client–server communication, cookies, caching, CORS, and transport errors** with accurate semantics. The goal is to identify origins accurately before analyzing a browser-blocked request.

## 1. Separating the three components of an origin in a URL

Consider the URL:

```text
https://api.example.test:8443/v1/orders/42?expand=items#details
|---|  |--------------| |--| |-----------| |----------| |------|
scheme          host    port    path         query      fragment

Origin = https://api.example.test:8443
```

The three main components:

| Component | Example | Meaning |
|---|---|---|
| **Scheme** | `https` | The URL scheme; on the web this is usually `http` or `https` |
| **Host** | `api.example.test` | The hostname or IP address after normalization by the URL parser |
| **Port** | `8443` | The logical service port; if omitted, the URL uses the appropriate default port for the scheme |

Parts that **do not belong to the origin**:

- **Path:** `/v1/orders/42` — identifies only the resource/path requested on the host.
- **Query:** `?expand=items` — the query parameters of the URL.
- **Fragment:** `#details` — an internal document reference; the fragment **is not sent in the HTTP request-target**.
- **User info:** If a URL contains `username:password@`, this part **is not included in the origin**; sensitive credentials should not be embedded in URLs.

A URL with a different path, query, or fragment that keeps the same scheme, host, and port is still **same-origin**.

### Visual model

```mermaid
flowchart LR
    U["https://api.example.test:8443/v1/orders?limit=10"] --> S["scheme: https"]
    U --> H["host: api.example.test"]
    U --> P["port: 8443"]
    S --> O["Origin: https://api.example.test:8443"]
    H --> O
    P --> O
    U --> X["path/query: not part of origin"]
```

Do not confuse `api.example.test` with the full origin: without the scheme or port, two origins cannot be compared accurately.

## 2. Scheme: `http` and `https` are two different origins

The scheme is the part preceding `://`. For common web URLs:

```text
http://app.example.test
https://app.example.test
```

The two URLs have the same host but **different schemes**, so they are **cross-origin**.

| URL A | URL B | Same origin? | Reason |
|---|---|---|---|
| `https://app.example.test/a` | `https://app.example.test/b` | **Yes** | Same scheme, host, and effective port |
| `http://app.example.test/a` | `https://app.example.test/a` | **No** | Scheme `http` differs from `https` |
| `https://app.example.test/a` | `https://app.example.test:443/b` | **Yes** | `443` is the default port for HTTPS |
| `http://app.example.test/a` | `http://app.example.test:80/b` | **Yes** | `80` is the default port for HTTP |
| `http://app.example.test:443/a` | `https://app.example.test/a` | **No** | Different schemes, even though both effective ports are 443 |

**Note:** `https` adds TLS protection compared to `http`, but **same-origin is not a "same security level" check**. Two URLs with different schemes still have different origins, even when they point to the same physical server.

### What about a URL written as `//host`?

```js
const base = 'https://app.example.test/dashboard';
const target = new URL('//api.example.test/v1/items', base);
console.log(target.href);   // https://api.example.test/v1/items
console.log(target.origin); // https://api.example.test
```

This is a **network-path reference**: it inherits the scheme from the base URL while changing the host to `api.example.test`. Even though the resulting URL also uses HTTPS, it is still **cross-origin** with `app.example.test` because the host differs.

## 3. Host: different subdomains are still cross-origin

The host is compared as a normalized component of the URL, not merely based on whether names belong to the same company or parent domain.

```text
https://app.example.test
https://api.example.test
```

The two URLs share the same scheme and effective port `443`, but have **different hosts** (`app` and `api`), so they are **cross-origin**.

| URL A | URL B | Same origin? | Explanation |
|---|---|---|---|
| `https://example.test` | `https://www.example.test` | **No** | `example.test` differs from `www.example.test` |
| `https://app.example.test` | `https://api.example.test` | **No** | Two different subdomains |
| `https://APP.example.test/path` | `https://app.example.test/other` | **Yes** | Hosts in HTTP(S) URLs are normalized case-insensitively |
| `http://localhost:3000` | `http://127.0.0.1:3000` | **No** | `localhost` and `127.0.0.1` are two different hosts |
| `https://shop.example.test` | `https://shop.example.test/orders` | **Yes** | Only the path differs |

Having two DNS names **resolve to the same IP address**, reside on the same server, use the same TLS certificate, or belong to the same organization **does not automatically make them same-origin**. Browsers distinguish origins based on the **URL's origin**, not by comparing the owning organization or the post-DNS IP address.

### IP hosts also follow origin rules

```text
http://192.0.2.10:8080
http://192.0.2.10:8081  -> cross-origin because the port differs
http://192.0.2.11:8080  -> cross-origin because the host differs
```

IPv6 addresses are placed in square brackets in URLs:

```text
http://[::1]:3000
http://[::1]:8080  -> cross-origin because the port differs
```

This is why a frontend at `http://localhost:5173` is not automatically same-origin with a backend at `http://127.0.0.1:8080`, even when both run on the developer's machine.

## 4. Port: why are `localhost:5173` and `localhost:8080` different origins?

Port is the third component and is a very common cause of errors during local development.

```text
Frontend: http://localhost:5173
Backend:  http://localhost:8080

scheme: http = http     (same)
host:   localhost       (same)
port:   5173 != 8080    (different)

Conclusion: cross-origin
```

Example request from a frontend:

```js
// Code running on http://localhost:5173
const response = await fetch('http://localhost:8080/api/products');
```

This is a **cross-origin fetch**. When the browser enforces CORS, the backend must return appropriate CORS headers so JavaScript can read the response. Running both processes on the same laptop **does not bypass origin rules**.

### Default port and effective port

For HTTP(S) URLs, when no port is declared, the parser uses the default port:

| Scheme | Default port | Do the two URLs share the same origin? |
|---|---|---|
| HTTP | **80** | `http://example.test` and `http://example.test:80` → **Yes** |
| HTTPS | **443** | `https://example.test` and `https://example.test:443` → **Yes** |
| HTTPS | **443** | `https://example.test` and `https://example.test:8443` → **No** |
| HTTP | **80** | `http://example.test` and `http://example.test:8080` → **No** |

Do not interpret "a URL without an explicit port" as "port 0" or "no port in the origin". For HTTP(S) URLs, the origin uses the **effective port**; the default port is normalized during comparison.

### Same port with different scheme/host is still not the same origin

```text
http://app.example.test:443
https://app.example.test:443
-> DIFFERENT origins: different scheme

https://app.example.test:8443
https://api.example.test:8443
-> DIFFERENT origins: different host
```

Port alone does not grant access. A web server may listen on multiple ports, yet each scheme–host–port combination creates a separate origin.

## 5. Table of 16 origin comparison scenarios

Take the base URL **`https://app.example.test/dashboard?tab=home#top`**. The origin of this page is **`https://app.example.test`**.

| URL to compare | Same-origin? | Deciding component |
|---|---|---|
| `https://app.example.test/profile` | **Yes** | Only the path differs |
| `https://app.example.test/dashboard?tab=other` | **Yes** | Only the query differs |
| `https://app.example.test/dashboard#bottom` | **Yes** | Only the fragment differs |
| `https://app.example.test:443/api` | **Yes** | Port `443` is the default for HTTPS |
| `https://APP.example.test/api` | **Yes** | Host is normalized case-insensitively |
| `https://app.example.test:8443/api` | **No** | Different port |
| `http://app.example.test/api` | **No** | Different scheme |
| `http://app.example.test:443/api` | **No** | Different scheme even though both effective ports are 443 |
| `https://api.example.test/api` | **No** | Different subdomain/host |
| `https://example.test/api` | **No** | Parent host differs from full host |
| `https://www.app.example.test/api` | **No** | Different host |
| `https://127.0.0.1/api` | **No** | Different IP host |
| `https://localhost/api` | **No** | Different host |
| `/api/products` | **Yes**, when resolved against the base page | Relative URL inherits the base origin |
| `../settings` | **Yes**, when resolved against the base page | Relative URL changes the path |
| `//api.example.test/v1` | **No**, when resolved against the base page | Inherits `https` but changes the host |

**You cannot directly compare a relative reference like `/api/products` without knowing the base URL.** The browser resolves it against `document.baseURI`/the usage context before determining the actual origin.

## 6. Inspecting origins with standard JavaScript

Browsers support `URL` and `location.origin` for parsing normalized URLs. Avoid splitting strings manually with `split(':')` because you can misparse the scheme, IPv6, default ports, or user info.

```js
const urls = [
  'https://app.example.test/dashboard',
  'https://app.example.test:443/orders',
  'https://app.example.test:8443/orders',
  'http://app.example.test/orders',
  'https://api.example.test/orders'
];

for (const input of urls) {
  const url = new URL(input);
  console.log({
    href: url.href,
    protocol: url.protocol, // 'https:'
    hostname: url.hostname, // 'app.example.test'
    port: url.port,         // '' if using default port
    origin: url.origin
  });
}
```

Notable results:

```text
new URL('https://app.example.test:443/orders').origin
  -> 'https://app.example.test'

new URL('https://app.example.test:8443/orders').origin
  -> 'https://app.example.test:8443'

new URL('http://app.example.test/orders').origin
  -> 'http://app.example.test'
```

**`URL.port === ''` does not mean the origin ignores the port.** An empty string here indicates that the URL has no **non-default port** in its serialized normalized form.

### Function to compare two URLs

```js
function isSameOrigin(urlA, urlB, baseUrl) {
  const a = new URL(urlA, baseUrl);
  const b = new URL(urlB, baseUrl);
  return a.origin === b.origin;
}

const base = 'https://app.example.test/dashboard';

console.log(isSameOrigin('/api/products', '/api/orders', base)); // true
console.log(isSameOrigin('/api', 'https://api.example.test/v1', base)); // false
console.log(isSameOrigin('https://app.example.test:443/a',
                         'https://app.example.test/b', base)); // true
```

This function is suitable for **illustrating/comparing ordinary HTTP(S) URLs**. For opaque origins or special schemes, simply comparing `URL.origin` strings is **not sufficient** to prove that two opaque origins share the same internal identity; they may both serialize to `"null"` yet still be distinct origins.

### Checking the current page's origin

```js
console.log(window.location.origin);
// Example: 'http://localhost:5173'

const endpoint = new URL('/api/products', document.baseURI);
console.log(endpoint.origin);
// Origin depends on the resolved base URL.
```

For pages with an HTML `<base href="...">`, `document.baseURI` may differ from the document's origin if the base points to another URL. Therefore, when comparing **against the executing page's origin**, use `window.location.origin` or `document.location.origin`; when determining the real target of a relative URL, resolve against the appropriate base.

## 7. How is same-origin different from same-site?

The concepts of **origin** and **site** are distinct, even though both relate to browsers and web security.

- **Origin** examines **scheme + host + port**.
- **Site**, under the modern model, is typically based on **scheme + registrable domain** (*schemeful site*), with special rules for IP addresses, localhost, and special origins. The registrable domain is determined using the **Public Suffix List**, not simply by splitting at the last dot.

Example:

```text
https://app.example.test:443
https://api.example.test:8443

Different origins (host and port differ)
Same site: same schemeful site https://example.test
```

| URL A | URL B | Same-origin? | Same-site under schemeful site? |
|---|---|---|---|
| `https://app.example.test` | `https://app.example.test/path` | **Yes** | **Yes** |
| `https://app.example.test` | `https://api.example.test` | **No** | **Yes**, same registrable domain and scheme |
| `https://app.example.test` | `https://api.example.test:8443` | **No** | **Yes**, port does not change the site |
| `http://app.example.test` | `https://app.example.test` | **No** | **No** under schemeful site |
| `https://app.example.test` | `https://other.example.org` | **No** | **No** |

**Same-site does not automatically make a request same-origin.** This is a common reasoning error in multi-subdomain systems: cookies may be handled by site criteria, yet JavaScript is still subject to **Same-Origin Policy/CORS** when calling another host.

### Why know "site" when learning origin?

Cookie attributes such as **`SameSite=Lax`, `SameSite=Strict`, and `SameSite=None`** govern cookie behavior in **cross-site** contexts, rather than just comparing `location.origin`. Meanwhile, `fetch` defaults to sending credentials under **`same-origin`**, even though two different hosts may belong to the same site.

**Do not confuse:**

```text
Same site is not enough => CORS automatically allows it.
Cross-origin does not always => cross-site.
Same-site cookie does not always => fetch sends cookies by default.
```

## 8. What does the Same-Origin Policy protect?

The **Same-Origin Policy (SOP)** is a set of browser security rules that uses origin to restrict a document or script from reading or manipulating data from another origin in sensitive ways.

For example, a page at `https://app.example.test` embeds an iframe:

```html
<iframe src="https://accounts.example.test/profile"></iframe>
```

The parent page and the iframe are **cross-origin** because their hosts differ. Scripts on the parent page cannot freely access the iframe's private DOM:

```js
const frame = document.querySelector('iframe');

// When an iframe is cross-origin, reading the inner DOM is restricted by SOP.
try {
  console.log(frame.contentWindow.document.body.innerText);
} catch (error) {
  console.log('Cross-origin DOM read not allowed:', error.name);
}
```

Importantly, **SOP does not forbid every cross-origin interaction**:

- The browser can load cross-origin images, stylesheets, scripts, or embedded resources depending on the resource type and relevant policies.
- The browser can send certain cross-origin requests, such as form submissions or `fetch` requests under applicable rules.
- **Reading the response with JavaScript** or accessing a cross-origin DOM has specific security restrictions.
- Standard mechanisms such as **CORS** or **`postMessage`** enable certain controlled interactions; they do not disable SOP wholesale.

### Example: being able to load an image does not mean being able to read all data

```html
<img src="https://cdn.example.test/logo.png" alt="Logo">
```

The browser can display a cross-origin image. However, you cannot infer that scripts have permission to arbitrarily read any response from `cdn.example.test`. For instance, drawing a cross-origin image onto a canvas and trying to read pixels can make the canvas **tainted**, unless CORS and appropriate conditions allow it.

**Conclusion:** *Being able to load/display* and *being able to read via JavaScript* are two distinct permissions.

## 9. How does CORS relate to origin?

**CORS (Cross-Origin Resource Sharing)** is an HTTP-header-based mechanism allowing a server to inform the browser which origins are permitted to **access a cross-origin response under the CORS model**.

Suppose:

```text
Frontend: https://app.example.test
API:      https://api.example.test

Two different origins because the hosts differ.
```

The frontend calls:

```js
const response = await fetch('https://api.example.test/v1/products');
const products = await response.json();
```

The browser may send a request with headers:

```http
GET /v1/products HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Accept: */*

```

The API permits JavaScript from the frontend's origin to read the response:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
Content-Type: application/json
Cache-Control: no-store

[{"id":42,"name":"Fountain pen"}]
```

Here:

- `Origin: https://app.example.test` is the **origin of the request-initiating context**, not the API's host.
- `Host: api.example.test` is the **target host** of the HTTP/1.1 request.
- `Access-Control-Allow-Origin` is a **response header** returned by the server for the browser to check response access under CORS.
- `Vary: Origin` helps caches behave correctly when the CORS response header **varies with the request `Origin`**.

**CORS does not grant business-level permission to call an API.** A response with a valid `Access-Control-Allow-Origin` can still return `401 Unauthorized` or `403 Forbidden` if the user lacks credentials or permissions.

### CORS does not mean "the request was never sent"

For certain cross-origin requests **that do not require preflight**, the browser may **already send the request to the server** before checking whether the response has CORS headers allowing it to be read. If the response is not permitted, JavaScript may see a **network-like error** even though the server received and processed the request.

For requests **that require preflight**, the browser sends `OPTIONS` first. If the preflight is rejected, the main request may **not be sent**. Therefore, you cannot conclude whether a side effect occurred from a console CORS error line alone.

## 10. When does preflight happen?

A cross-origin request with a method or headers **outside the CORS-safelisted set** may trigger a **preflight**. For example, a `PUT` carrying `Content-Type: application/json` and `Authorization`:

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

The browser may send:

```http
OPTIONS /v1/products/42 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: PUT
Access-Control-Request-Headers: authorization, content-type

```

The server responds appropriately to the preflight:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, PUT, OPTIONS
Access-Control-Allow-Headers: authorization, content-type
Access-Control-Max-Age: 600
Vary: Origin

```

If the browser accepts the CORS conditions, it proceeds with the actual `PUT` request, which **still must be authenticated and authorized by the server**. `Access-Control-Max-Age` is a hint for how long to cache the preflight result within browser limits—**not a quota or token lifetime**.

### Not every cross-origin request triggers a preflight

For instance, a plain `GET` or a `POST` using safelisted headers and content type may **not require preflight**, even though it is still cross-origin and still requires valid CORS headers for JavaScript to read the response.

Conversely, simply adding a non-safelisted request header such as `Authorization` can cause a request to require preflight even if the method is `GET`. The Fetch/CORS safelisted rules specify detailed criteria for **methods, headers, header values, and content types**; do not oversimplify this into "`GET` never preflights" or "`POST` always preflights".

## 11. `Host`, `Origin`, and `Access-Control-Allow-Origin` are three different things

When reading HTTP traffic, distinguish:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Origin: https://shop.example.test
Content-Type: application/json

{"productId":42,"quantity":1}
```

| Field | Role | In the example |
|---|---|---|
| **Request target/URL** | The destination requested by the client | `https://api.example.test/v1/orders` |
| **`Host`** | Target authority/host in HTTP/1.1 | `api.example.test` |
| **`Origin`** | Origin of the context creating the request per browser rules | `https://shop.example.test` |
| **`Access-Control-Allow-Origin`** | Response header for the browser to evaluate CORS | e.g. `https://shop.example.test` |
| **`Referer`** | May indicate the referring page URL, subject to referrer policy | Does not replace `Origin` or authentication |

`Host`/`:authority` is not synonymous with `Origin`. An HTTP request to an API can carry a **target host different from the initiating page's origin**, and that is precisely a cross-origin scenario.

### In HTTP/2 and HTTP/3

HTTP/2 and HTTP/3 do not transmit a text request line like `GET /v1/orders HTTP/1.1`. URL information is represented via pseudo-headers:

```text
:method: GET
:scheme: https
:authority: api.example.test
:path: /v1/orders
origin: https://shop.example.test
```

This is an **illustration of logical header fields**, not a wire-level frame dump. The **target's** origin is still determined by the URL's scheme, host, and port. When present, the `Origin` header still indicates the request-initiating context; **HTTP/2/3 representation does not change the definition of same-origin**.

### The `Origin` header does not appear on every request

Browsers emit `Origin` according to Fetch rules and the request context; **not all `GET` requests include `Origin`**. The header can also take the value **`null`** for an opaque origin. Do not conclude that "missing `Origin` means same-origin" in all situations, or that "an `Origin` value proves the client is logged in".

With non-browser HTTP clients such as `curl`, code can attach an arbitrary `Origin` header. Thus **`Origin` is not a credential or anti-spoofing signature**; the server must still enforce authentication, authorization, and CSRF protection if the application uses cookies/sessions.

## 12. Cookies, `SameSite`, and `fetch(credentials)`: different origin does not necessarily mean different site

Example:

```text
Page: https://app.example.test
API:  https://api.example.test

=> Different origin (different host)
=> Same schemeful site (https + example.test)
```

If the application uses session cookies, you must evaluate simultaneously:

1. Does the cookie match the host/domain/path and appropriate attributes to be sent to the API?
2. Does `SameSite` allow sending it in the current **site context**?
3. Which **credentials mode** is `fetch` using?
4. Does the CORS response allow that origin **with credentials**?
5. Does the browser or privacy policy block cookies in that context?

### `fetch` does not send cookies to a different origin by default

```js
// Running on https://app.example.test
await fetch('https://api.example.test/me');
// The default credentials mode of fetch is "same-origin":
// it does not automatically send cookies to api.example.test because it is cross-origin.
```

If the API contract allows cross-origin cookies/sessions, the client can use:

```js
const response = await fetch('https://api.example.test/me', {
  credentials: 'include',
  headers: { Accept: 'application/json' }
});
```

For a credentialed CORS response, the server must configure CORS appropriately:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
Content-Type: application/json
Cache-Control: private, no-store

{"id":7,"displayName":"An"}
```

When sending credentials, **you must not use `Access-Control-Allow-Origin: *` to allow JavaScript to read a credentialed response**. The `Access-Control-Allow-Credentials` value must be `true` per the specification syntax; the server should allow only specific origins within its trust policy.

**`credentials: 'include'` does not guarantee cookies are sent**: host/domain, `Secure`, `SameSite`, third-party-cookie policies, and browser conditions still apply. Likewise, valid CORS **does not prove the user is authorized to read `/me`** — the backend still requires a valid session.

### CORS does not replace CSRF protection

A malicious page can attempt to trigger a cross-site request, for example via an HTML form, **without needing to read the response in JavaScript**. Therefore, checking `Access-Control-Allow-Origin` alone **is not complete protection against Cross-Site Request Forgery (CSRF)**.

For session cookies and state-changing operations, applications should consider **CSRF tokens, SameSite, policy-based Origin/Referer checks, request content checks, and appropriate server-side controls**. Never treat `Origin` as authentication proof because non-browser clients can forge this header.

## 13. `Access-Control-Allow-Origin: *`: when to use it and when not to

For **public resources that do not use credentials**, a server can allow multiple origins to read the response:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: *
Content-Type: application/json

{"service":"public-catalog","version":"1"}
```

For personal data or requests using credentials, the server typically must return a **specific allowed origin**, paired with `Access-Control-Allow-Credentials: true` if the browser should read the credentialed response.

| CORS response | Fetch has `credentials: 'include'` | Does the browser allow reading under CORS? |
|---|---|---|
| `Access-Control-Allow-Origin: *` | **Yes** | **No**, wildcard is invalid for credentialed responses |
| `Access-Control-Allow-Origin: https://app.example.test` and `Access-Control-Allow-Credentials: true` | **Yes**, from the allowed origin | **Possibly**, if other CORS conditions are also satisfied |
| `Access-Control-Allow-Origin: https://app.example.test` without `Access-Control-Allow-Credentials` | **Yes** | **No** for a credentialed response |
| `Access-Control-Allow-Origin: *` | **No** | **Possibly**, with an eligible request/response |

If the server reflects the `Origin` value into `Access-Control-Allow-Origin`, it must **check an allowlist first**. Reflecting arbitrary origins while enabling credentials can leak user data to untrusted websites. For responses that vary by request `Origin`, check `Vary: Origin` so shared caches do not reuse the wrong variant.

## 14. Opaque origins: why does an origin sometimes show `null`?

Not every URL has a scheme–host–port tuple origin. Under the modern web security model, certain contexts use an **opaque origin** — an origin with its own internal identity that **is not compared as a standard HTTP(S) tuple**.

Examples to watch out for:

- **`data:` URLs** typically create documents with a **new opaque origin**.
- **Sandboxed iframes** without `allow-same-origin` generally receive an **opaque origin**.
- **`file:` URLs** have implementation/browser-dependent origin handling and special security rules; you should not assume all files in the same directory are same-origin.
- **`about:blank`** and `srcdoc` in many contexts can **inherit the origin from their creator document**; do not assume every blank page is opaque.
- **`blob:` URLs** in typical cases are tied to the origin of the environment that created the Blob URL, but must follow the corresponding URL/browser rules rather than being guessed from display text.

When serialized, an opaque origin can become the string **`"null"`**:

```http
Origin: null
```

**`Origin: null` does not mean the request came from localhost, has no origin, or can be trusted.** Two distinct opaque origins can both serialize to `"null"` while **not being same-origin** with each other.

### Risk of granting CORS to `null`

A server returning:

```http
Access-Control-Allow-Origin: null
Access-Control-Allow-Credentials: true
```

... may inadvertently allow untrusted opaque contexts to access data if other CORS/credentials conditions match. **Do not treat `null` as a trusted origin by default.** Only allow it under a security policy whose risks have been explicitly analyzed.

## 15. Cross-origin iframes and proper communication via `postMessage`

If a parent page and an iframe have different origins, SOP prevents the parent page from arbitrarily reading the iframe's DOM. When both sides genuinely need to exchange data, **`window.postMessage`** can be used with explicit origin checks.

Parent page `https://app.example.test`:

```html
<iframe id="payment-frame" src="https://pay.example.test/widget"></iframe>
```

```js
const iframe = document.getElementById('payment-frame');

iframe.addEventListener('load', () => {
  iframe.contentWindow.postMessage(
    { type: 'START_CHECKOUT', orderId: 481 },
    'https://pay.example.test'
  );
});
```

Iframe side `https://pay.example.test`:

```js
window.addEventListener('message', event => {
  if (event.origin !== 'https://app.example.test') return;

  if (event.data && event.data.type === 'START_CHECKOUT') {
    // Continue validating data and permissions at the application layer.
    console.log('Checkout request:', event.data.orderId);
  }
});
```

**Two critical requirements:**

1. When sending sensitive data, specify a **concrete `targetOrigin`** instead of `'*'`.
2. When receiving, verify **`event.origin`**, and if needed **`event.source`**, message format, and application permissions. `postMessage` is a controlled messaging channel, not a way to bypass authentication requirements.

## 16. Diagnosing CORS errors: an origin-based workflow

Suppose the browser console displays:

```text
Access to fetch at 'http://localhost:8080/api/products'
from origin 'http://localhost:5173'
has been blocked by CORS policy ...
```

Go step by step:

1. **Identify the page's origin:** `window.location.origin`, e.g., `http://localhost:5173`.
2. **Identify the resolved target URL:** `http://localhost:8080/api/products`.
3. **Compare the tuple:** Scheme and host match, **port differs**, so it is cross-origin.
4. **Check the method and request headers:** Plain `GET` or JSON `POST`/`PUT`/`Authorization`?
5. **Inspect Network:** Is there a preflight `OPTIONS`, and was the main request sent?
6. **Inspect response CORS headers:** Does `Access-Control-Allow-Origin` match the page origin? If using credentials, is `Access-Control-Allow-Credentials: true` present?
7. **If extra headers must be read:** Does `Access-Control-Expose-Headers` list the required fields?
8. **Identify which layer returned the response:** API, reverse proxy, CDN, or authentication middleware? `401`/`500` responses also need proper CORS configuration if JS must read them.
9. **Check other mechanisms:** Mixed content (HTTPS calling HTTP), CSP `connect-src`, cookie policies, DNS/TLS, redirects to another origin.
10. **Do not assume the request went unprocessed:** For non-preflight requests, the server may have received the request even though JS cannot read the response.

### Quick diagnostic matrix

| Symptom | What to check | What not to conclude |
|---|---|---|
| Frontend `localhost:5173` calling `localhost:8080` is blocked | Different port → cross-origin; backend ACAO | "Same machine so SOP doesn't apply" |
| Frontend `https://app.example.test` calls `https://api.example.test` | Different host despite same parent domain | "Same parent domain means same-origin" |
| `GET` cannot read the response | Response ACAO, CORS mode, redirect, credentials | "GET definitely doesn't need CORS" |
| `PUT` reports CORS before sending | Preflight `OPTIONS`, ACAM/ACAH, ACAO | "Server already processed PUT and returned 403" |
| JavaScript `fetch` rejects | Network, CORS, CSP, TLS, mixed content | "Server definitely returned HTTP 500" |
| Cookies not sent with cross-origin fetch | `credentials`, Domain/Path/SameSite/Secure, browser policy | "Missing ACAO is the only cause" |
| `no-cors` fetch has `status === 0` | Opaque response, body unreadable | "Status 0 is an HTTP code returned by the server" |
| `curl` calls the API fine but browser fails | Browser enforces CORS, `curl` does not | "API works in curl so CORS is already right" |

## 17. Why `mode: 'no-cors'` is not a fix

In the browser:

```js
const response = await fetch('https://api.example.test/private', {
  mode: 'no-cors'
});

console.log(response.type);   // Usually 'opaque'
console.log(response.status); // 0 for an opaque response
```

`no-cors` **does not let JavaScript freely read cross-origin responses**. The restricted response has type **opaque**, so code cannot access the body, headers, or actual HTTP status as with an allowed CORS response. `no-cors` fetch also restricts allowed methods and request headers.

**`status === 0` on an opaque response is not an HTTP status 0 on the wire.** It is the Fetch interface status for a filtered response. Do not use `mode: 'no-cors'` to work around CORS errors on JSON APIs.

If both frontend and backend are operated by the same team, the right approach is:

- Configure the backend to return accurate CORS headers, including on error responses and preflight.
- Or serve the frontend and API behind the **same origin** via a properly configured reverse proxy.
- Maintain appropriate authentication, authorization, and CSRF checks rather than disabling security "just to make it work".

## 18. Sharing the same origin via a reverse proxy in development

Suppose the frontend runs on `http://localhost:5173` and the actual backend runs on `http://localhost:8080`. A dev proxy can allow the browser to call:

```js
// Page running on http://localhost:5173
const response = await fetch('/api/products');
// Browser sends request to http://localhost:5173/api/products
```

The dev server proxies `/api/products` to the backend `http://localhost:8080` **on the server side**:

```mermaid
sequenceDiagram
    participant B as Browser
    participant F as Frontend Server :5173
    participant A as Backend API :8080
    B->>F: GET /api/products
    Note over B,F: Same-origin from the URL the browser sees
    F->>A: Proxy GET /api/products
    A-->>F: 200 JSON
    F-->>B: 200 JSON
```

From the browser's perspective, the target URL is `http://localhost:5173/api/products`, so CORS is not needed for a normal same-origin fetch call. The hop from the frontend server to the backend is **server-to-server communication** and is not subject to browser CORS policies in the same way.

**This does not mean the backend itself becomes same-origin.** A reverse proxy changes the **URL the browser directly requests**, and requires proper routing, cookies, headers, TLS, and security controls. Do not run an open proxy for arbitrary targets or blindly trust client-supplied forwarding headers.

### Distinguishing a reverse proxy from a redirect

- **Reverse proxy:** The browser calls `http://localhost:5173/api/products`; the frontend server forwards it internally to `:8080`. The browser still sees origin `:5173`.
- **HTTP redirect:** The server returns `3xx` + `Location: http://localhost:8080/api/products`; the browser sends a request to origin `:8080`, which is now **cross-origin**.

Do not treat redirecting to the backend as equivalent to a same-origin reverse proxy.

## 19. Testing with `curl` and Developer Tools

`curl` can simulate the `Origin` header and inspect responses, but **curl does not enforce CORS like a browser**. Use curl to verify HTTP headers, then use the browser to verify the actual policy.

### Non-preflight cross-origin request in an illustrative scenario

```bash
curl -i \
  -H 'Origin: https://app.example.test' \
  -H 'Accept: application/json' \
  https://api.example.test/v1/products
```

Observe fields such as:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
Content-Type: application/json

[{"id":42,"name":"Fountain pen"}]
```

### Simulating a preflight

```bash
curl -i -X OPTIONS \
  -H 'Origin: https://app.example.test' \
  -H 'Access-Control-Request-Method: PUT' \
  -H 'Access-Control-Request-Headers: authorization, content-type' \
  https://api.example.test/v1/products/42
```

In the response, inspect:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, PUT, OPTIONS
Access-Control-Allow-Headers: authorization, content-type
Access-Control-Max-Age: 600
Vary: Origin

```

**Illustrative outputs are not a promise that `example.test` URLs are live.** For real applications, verify the allowlist, methods, headers, and credential policy.

### Reading the Network tab

| Item | Value to observe |
|---|---|
| **Page URL** | Scheme, host, and port of the initiating page |
| **Request URL** | Scheme, host, and port of the endpoint after resolution/redirects |
| **Request Method** | `GET`, `POST`, `PUT`, `OPTIONS`? |
| **Request Headers** | Are `Origin`, `Content-Type`, `Authorization`, `Access-Control-Request-Method` present? |
| **Response Headers** | Are `Access-Control-Allow-Origin`, `Access-Control-Allow-Credentials`, `Vary` appropriate? |
| **Preflight** | Was there an `OPTIONS` request before the main request? Did it succeed and get accepted? |
| **Status/Console** | Is there a real HTTP status or only a network/CORS error? |
| **Redirect chain** | Did the final request move to another origin? |
| **Cookies** | Were cookies sent per Domain/Path/SameSite/Secure/credentials mode? |

**Note:** `Origin` is a browser-controlled header in applicable contexts; JavaScript `fetch` cannot arbitrarily set it as an ordinary application request header. Curl or non-browser clients can emit requests manually, differently from a browser.

## 20. Common misconceptions

| Incorrect claim | Accurate understanding |
|---|---|
| "Origin is the domain." | An HTTP(S) origin consists of **scheme + host + port**. |
| "Two URLs with the same host are always same-origin." | A different scheme or port still makes them cross-origin. |
| "Different path/query means different origin." | Path/query/fragment **do not belong to the origin**. |
| "`https://host` differs from `https://host:443`." | Same origin because `443` is the default HTTPS port. |
| "`localhost:3000` and `localhost:8080` are same-origin because they are on the same machine." | Different ports make them cross-origin. |
| "`localhost` and `127.0.0.1` are same-origin." | Different hosts, even though both may resolve to loopback. |
| "Subdomains of the same company are same-origin." | `app.example.test` and `api.example.test` have different hosts. |
| "Same-site and same-origin are identical." | Same-site generally considers registrable domain and scheme, not host/port like origin. |
| "CORS is an authentication mechanism." | CORS governs browser response reading/sharing; **it does not authenticate users**. |
| "A CORS-blocked request definitely never reached the server." | Some requests are sent first and then blocked from being read by the browser. |
| "Every cross-origin request requires preflight." | Only requests meeting Fetch/CORS preflight conditions require it. |
| "`Access-Control-Allow-Origin: *` works with cookie credentials." | Invalid for JS to read a credentialed CORS response. |
| "`credentials: 'include'` guarantees cookies are always sent." | Cookie policy, SameSite/Secure/Domain, and browser controls still apply. |
| "`mode: 'no-cors'` fixes CORS errors." | It produces an opaque response and JavaScript **cannot read the data**. |
| "`response.status === 0` is an HTTP status returned by the server." | It can be a Fetch opaque filtered response, not a wire HTTP status. |
| "`Origin: null` is a trusted origin." | It can represent distinct opaque origins; do not allow by default. |
| "With CORS, CSRF protection isn't needed." | CORS does not prevent all side effects of cross-site requests. |
| "Using the same IP/TLS certificate means same origin." | Origin compares URL components, not DNS/backend/certificate properties. |
| "Reverse proxies and redirects both keep the same browser origin." | A proxy can keep a same-origin URL; redirecting to another host/port is cross-origin. |

## 21. Practice scenarios and answers

**Scenario 1 — Different path.** Page `https://app.example.test/home` calls `https://app.example.test/api/orders`. Is this cross-origin?

**Answer:** **No.** Scheme, host, and effective port are all identical; a different path is not part of the origin.

**Scenario 2 — Different scheme.** Page `http://app.example.test` calls `https://app.example.test/api`. Is this same-origin?

**Answer:** **No.** `http` and `https` are two different schemes.

**Scenario 3 — Default port.** Page `https://app.example.test` calls `https://app.example.test:443/api`. Is this a different origin?

**Answer:** **No.** `443` is the default port for HTTPS, so after normalization the two origins are equal.

**Scenario 4 — Local port.** Frontend `http://localhost:5173` calls backend `http://localhost:8080`. Why does CORS trigger?

**Answer:** The two different ports create a **cross-origin** request. The browser needs an appropriate CORS policy to read the response, or a same-origin reverse proxy can be used.

**Scenario 5 — Subdomains.** `https://app.example.test` calls `https://api.example.test`. The two URLs are same-site, but are they same-origin?

**Answer:** **No** — they are not same-origin because the hosts differ. They can be same-site under the schemeful site `https://example.test`.

**Scenario 6 — Same IP.** Both `app.example.test` and `api.example.test` resolve to the same IP. Does this make the two origins identical?

**Answer:** **No.** Origin depends on the URL's scheme, host, and port, not DNS resolution results.

**Scenario 7 — GET blocked from reading.** A cross-origin `fetch` sends `GET`; the server returns `200` without ACAO. Can JavaScript read the JSON?

**Answer:** Usually **no** under CORS. The browser may have sent the request, but it will not allow JavaScript to access the response.

**Scenario 8 — PUT with Authorization.** A cross-origin `PUT` has `Content-Type: application/json` and `Authorization`. What might the browser do before `PUT`?

**Answer:** Send a **CORS preflight `OPTIONS`** with `Origin`, `Access-Control-Request-Method`, and `Access-Control-Request-Headers`. If not permitted, `PUT` may not be sent.

**Scenario 9 — Wildcard with credentials.** An API returns `Access-Control-Allow-Origin: *`, and the frontend fetch uses `credentials: 'include'`. Will the browser let JS read the credentialed response?

**Answer:** **No.** A specific allowed origin and `Access-Control-Allow-Credentials: true` (along with other CORS conditions) are required.

**Scenario 10 — Same-site cookies.** Page and API are on two subdomains of the same site, but `fetch` omits `credentials: 'include'`. Are cookies sent automatically just because they are same-site?

**Answer:** **Not by default** for cross-origin Fetch; the default credentials mode is `same-origin`. Cookie policies must also be considered.

**Scenario 11 — `no-cors`.** A developer adds `mode: 'no-cors'` and receives `response.type === 'opaque'` and `status === 0`. Did the API return HTTP 0?

**Answer:** **No.** An opaque response hides the real status and body; 0 is not an HTTP status sent by the server.

**Scenario 12 — Opaque origin.** Two different sandboxed iframes both send `Origin: null`. Does that prove they are same-origin?

**Answer:** **No.** Distinct opaque origins can both serialize to `"null"`.

**Scenario 13 — Host vs Origin.** A request has `Host: api.example.test` and `Origin: https://app.example.test`. Which host is the target API?

**Answer:** `api.example.test` is the target host in the HTTP/1.1 request; `Origin` is the origin of the request-sending context.

**Scenario 14 — HTML form and CSRF.** A site not permitted by CORS can still attempt to submit a form that modifies data if the backend is unprotected. Why?

**Answer:** CORS primarily controls browser response access in CORS mode; **it does not replace authorization checks and CSRF protection**.

**Scenario 15 — Reverse proxy.** Frontend at `http://localhost:5173` calls `/api/products`, and the dev proxy forwards to `http://localhost:8080`. Does the browser see the request as same-origin or cross-origin?

**Answer:** **Same-origin** with `http://localhost:5173`, because the URL sent by the browser is `/api/products` on the frontend host/port; the proxy server communicates internally with the backend.

**Scenario 16 — Redirect to another API port.** Request `/api/products` returns `302 Location: http://localhost:8080/api/products`. The browser follows the redirect. Is it still same-origin like the initial request?

**Answer:** **No.** The redirect target uses port `8080`, which differs from the initial page's `:5173` origin; CORS and redirect policies must be evaluated.

## 22. Checklist when analyzing an origin

When encountering a request or CORS error:

1. **Write out the full URLs of the page and API:** Scheme? Host? Port?
2. **Normalize default ports:** `http:80`, `https:443`; do not compare raw strings mechanically.
3. **Exclude path/query/fragment from origin comparison.**
4. **Determine whether they are same-origin:** Compare the `(scheme, host, port)` tuple.
5. **If cookies are involved, also determine same-site:** Do not substitute same-site for same-origin.
6. **If cross-origin in the browser, check CORS:** Request `Origin` and response `Access-Control-Allow-Origin`.
7. **Check preflight:** Do the method, headers, or content type cause the browser to send `OPTIONS`?
8. **If using credentials, review the full policy:** `credentials`, `Access-Control-Allow-Credentials`, specific ACAO, cookie `SameSite/Secure`.
9. **Do not use `no-cors` to try reading cross-origin JSON.**
10. **Check error responses:** `401`, `403`, `429`, `500` may also need CORS headers for JavaScript to read status/body.
11. **Do not confuse CORS with auth/CSRF:** The backend must always check permissions and protect state-changing operations.
12. **Distinguish browsers from plain HTTP clients:** Curl/server-side Java can send cross-origin requests in the URL sense without being subject to browser CORS in the same way.
13. **If you see `Origin: null`, consider opaque origins:** Do not automatically allow it as a trusted source.
14. **If the URL is redirected or proxied, identify the actual destination URL the browser accesses.**

**Conclusion:** The origin of an HTTP(S) URL is **scheme + host + port**. It is the core security identifier used by browsers to enforce the Same-Origin Policy and related rules. Understanding this tuple explains why different subdomains or local ports are cross-origin, why same-site/cookies do not mean same-origin, and why **CORS is a policy governing response access in the browser rather than an API authentication mechanism**.

### References

- [WHATWG URL Standard — Origin](https://url.spec.whatwg.org/#origin): how URLs are normalized and origins are determined.
- [WHATWG HTML Standard — Origin](https://html.spec.whatwg.org/multipage/browsers.html#origin): the origin model, opaque origins, and browsing contexts.
- [WHATWG Fetch Standard — CORS protocol](https://fetch.spec.whatwg.org/#http-cors-protocol): CORS checks, preflight, credentials, and related headers.
- [RFC 6454 — The Web Origin Concept](https://www.rfc-editor.org/rfc/rfc6454.html): the web origin concept and the `Origin` header.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): URL targets, HTTP methods, statuses, and header semantics.
- [MDN — Same-origin policy](https://developer.mozilla.org/en-US/docs/Web/Security/Same-origin_policy): document access restrictions and cross-origin sharing capabilities.
- [MDN — Cross-Origin Resource Sharing (CORS)](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS): preflight, headers, credentials, and browser debugging examples.
