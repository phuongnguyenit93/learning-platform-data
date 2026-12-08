# What Is an Origin?

> **Chapter:** Origin  
> **Module scope:** SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY — analyzing the security boundary between the browser, origin, cookies, and web applications to understand the Same-Origin Policy (SOP), CORS, and isolation mechanisms; and from there defending against XSS, CSRF, and clickjacking using CSP, Trusted Types, security headers, and empirical behavior verification.

## 1. Why Do We Need to Understand Origin?

Imagine you have two tabs open at the same time:

- One tab is a banking application at `https://bank.example`.
- The other tab is a news site at `https://news.example`.

Both pages can run JavaScript in your browser. If code on the news site were allowed by default to read your account balance, transaction history, or the bank's DOM content, a single malicious web page would be enough to break user privacy.

An **origin** is one of the fundamental security context identifiers of the web platform. The browser uses origins to decide which documents, scripts, and resources are considered **same-origin** for many sensitive operations.

Origin helps answer questions such as:

- Is Page A allowed to read the DOM of Page B's iframe?
- Can JavaScript read data returned by another origin via `fetch()`?
- Do two pages share the same `localStorage` storage area?
- What must Window A verify when receiving a message from Window B?

Origin does **not** by itself determine which user is authorized to view an order or make a payment. Those decisions must still be authenticated and authorized by the server.

### Learning Objectives

After this lesson, you will be able to:

1. Define the origin of an HTTP(S) URL as the tuple **scheme, host, and port**.
2. Classify a pair of URLs as same-origin or cross-origin, even when they differ only in protocol, subdomain, or port.
3. Distinguish between **origin**, **site**, **domain**, **cookie scope**, URL path, and the concept of an *opaque origin*.
4. Explain how origin affects SOP, CORS, the DOM, Web Storage, iframes, and `postMessage`.
5. Recognize the limits of the origin boundary in XSS, CSRF, clickjacking, and multi-subdomain design scenarios.
6. Verify origins and cross-origin behavior yourself using JavaScript and DevTools.

## 2. Definition: The Origin of an HTTP(S) URL

For a standard HTTP or HTTPS URL, an origin is defined by the tuple:

**`Origin = (scheme, host, port)`**

| Component | Meaning | Example |
|---|---|---|
| **Scheme** | URL protocol; for web applications, typically `http` or `https` | `https` |
| **Host** | Normalized hostname, domain name, or IP address | `app.example.com` |
| **Port** | Service port; if omitted from the URL, the scheme's default port is used | `443` for HTTPS |

Example:

```text
URL:    https://app.example.com:8443/orders?id=42#details
         │       │               │
         │       │               └── port: 8443
         │       └────────────────── host: app.example.com
         └────────────────────────── scheme: https

Origin: (https, app.example.com, 8443)
Serialized origin: https://app.example.com:8443
```

The `/orders` (path), `?id=42` (query), and `#details` (fragment) components **do not participate in defining the origin**. Two URLs with different paths or queries can still be same-origin.

For HTTP(S), two URLs are **same-origin** when all three components are equal after normalization. If even one component differs, they are **cross-origin**.

> **Notation note:** `https://app.example.com` implicitly uses port `443`. Therefore, this URL is same-origin with `https://app.example.com:443`. Similarly, `http://app.example.com` defaults to port `80`.

### 2.1. Origin Comparison Table

Taking `https://app.example.com/dashboard` as the base URL:

| URL to Compare | Same-origin? | Reason |
|---|:---:|---|
| `https://app.example.com/profile` | Yes | Differs only in path |
| `https://app.example.com/dashboard?tab=2` | Yes | Query is not part of the origin |
| `https://app.example.com/dashboard#settings` | Yes | Fragment is not part of the origin |
| `https://app.example.com:443/api` | Yes | Same default HTTPS port |
| `http://app.example.com/dashboard` | No | Different scheme `http`/`https` |
| `https://api.example.com/dashboard` | No | Different host |
| `https://admin.app.example.com` | No | Different host, even though it is a subdomain |
| `https://app.example.com:8443` | No | Different port |
| `https://example.com` | No | Missing `app` subdomain |
| `https://app.example.com.evil.test` | No | Completely different host |

The browser normalizes certain URL characteristics before comparison, such as case in hostnames, internationalized host representations, and default ports. Therefore, when writing code, you should use the platform's URL parser instead of manually splitting strings at dots, colons, or slashes.

### 2.2. Illustration of How Pages Are Grouped

```mermaid
flowchart LR
    A["https://app.example.com<br/>/dashboard"] --> O1["Origin A<br/>https://app.example.com"]
    B["https://app.example.com<br/>/settings"] --> O1
    C["https://api.example.com<br/>/users"] --> O2["Origin B<br/>https://api.example.com"]
    D["http://app.example.com<br/>/dashboard"] --> O3["Origin C<br/>http://app.example.com"]
    E["https://app.example.com:8443<br/>/dashboard"] --> O4["Origin D<br/>https://app.example.com:8443"]
```

Even if URLs share the same business owner or the same physical server, the browser still classifies them by **scheme + host + port**. "Same company", "same IP", "same server", or "same top-level domain" is not equivalent to same-origin.

## 3. How to Determine Origin with JavaScript

For HTTP(S) URLs, the `origin` property of a `URL` object lets you inspect the normalized origin value provided by the platform:

```js
const urls = [
  'https://app.example.com/orders',
  'https://app.example.com:443/settings',
  'https://api.example.com/users',
  'http://app.example.com/orders',
  'https://app.example.com:8443/orders',
];

for (const address of urls) {
  const url = new URL(address);
  console.log(address, '=>', url.origin);
}
```

Corresponding output:

```text
https://app.example.com/orders        => https://app.example.com
https://app.example.com:443/settings  => https://app.example.com
https://api.example.com/users         => https://api.example.com
http://app.example.com/orders         => http://app.example.com
https://app.example.com:8443/orders   => https://app.example.com:8443
```

To check whether two HTTP(S) URLs share the same origin:

```js
function isSameOrigin(left, right) {
  const a = new URL(left);
  const b = new URL(right);
  return a.origin === b.origin;
}

console.log(
  isSameOrigin(
    'https://app.example.com/orders',
    'https://app.example.com:443/profile'
  )
); // true

console.log(
  isSameOrigin(
    'https://app.example.com',
    'https://api.example.com'
  )
); // false
```

In an open document, `window.location.origin` typically gives the serialized origin of the current HTTP(S) URL:

```js
console.log(window.location.origin);
```

**Important limitation:** the string comparison example above is suitable for ordinary HTTP(S) URLs. For `about:blank`, `data:`, `blob:`, `file:` URLs, or sandboxed documents, **the actual security origin of the execution environment** follows special rules; you cannot deduce everything by slicing URL strings or looking only at `location.origin`.

## 4. Concepts Easily Confused with Origin

### 4.1. Origin Is Different from Domain

A **domain** is a name in the DNS system or part of a host such as `example.com`. An origin also includes the scheme and port.

`https://example.com` and `http://example.com` have the same host but **different origins**. `https://example.com` and `https://example.com:8443` also have different origins even though they point to the same domain name.

A parent domain does not automatically grant DOM or `localStorage` access to all subdomains.

### 4.2. Origin Is Different from Site

A **site** is a grouping used in other mechanisms, most notably the `SameSite` cookie policy. Under the modern **schemeful site** definition, two URLs belong to the same site when they have the same scheme and the same *registrable domain* (determined using the Public Suffix List).

Examples:

| URL A | URL B | Same-origin? | Same-site? |
|---|---|:---:|:---:|
| `https://shop.example.com/cart` | `https://shop.example.com/pay` | Yes | Yes |
| `https://shop.example.com` | `https://api.example.com` | No | Yes |
| `https://shop.example.com` | `http://shop.example.com` | No | No |
| `https://shop.example.com` | `https://other.example.org` | No | No |

For `https://app.example.co.uk`, the site uses the registrable domain `example.co.uk`, rather than simply taking the last two labels `co.uk`.

**Takeaway:** a request can be **cross-origin yet same-site**. Therefore, seeing `SameSite=Strict` or `SameSite=Lax` cookies does not mean two pages are allowed to read each other's DOM.

### 4.3. Origin Is Different from Cookie Scope

Cookies have their own rules regarding `Domain`, `Path`, `Secure`, `HttpOnly`, `SameSite`, and browser third-party/partitioned storage policies.

For example, the server `app.example.com` returns:

```http
Set-Cookie: session=opaque_value; Path=/; Secure; HttpOnly; SameSite=Lax
```

When `Domain` is omitted, the cookie is **host-only** and bound to the host that set it. If the server uses `Domain=example.com`, matching subdomains may receive this cookie according to browser rules. By contrast, `https://app.example.com` and `https://api.example.com` **remain different origins** under SOP.

A few differences to remember:

- Cookies **are not separated by port** like origins are. Applications sharing a host on different ports must account for cookie-sharing risks.
- `Path=/admin` **is not a security boundary equivalent to an origin**; do not use paths to isolate a less-trusted application.
- `HttpOnly` reduces the ability of JavaScript to read the cookie directly; it does **not** prevent an XSS script from manipulating the document or calling APIs using the existing session.
- `SameSite` governs cookie transmission in same-site/cross-site contexts; it is **not** an origin comparison.
- Third-party cookies may be blocked or partitioned depending on browser policy.

| Question | Primary Mechanism Involved |
|---|---|
| "Do two URLs share the same security origin?" | **Origin** |
| "Is this a same-site or cross-site access?" | **Schemeful site** |
| "Which cookies will be sent?" | **Cookie attributes** and browser policy |
| "Is the user authorized to modify this order?" | **Server-side authentication and authorization** |

## 5. An Origin Is Not Always a Standard Tuple

The tuple definition is very useful for HTTP(S), but the browser model also includes **opaque origins** and several origin inheritance cases.

### 5.1. What Is an Opaque Origin?

An **opaque origin** is an origin with its own internal identity that cannot be represented as a standard `scheme–host–port` tuple. When serialized into a string, an opaque origin is typically represented as `null`.

This does not mean every document with a serialized value of `"null"` belongs to the same origin or can access the others. Two independent opaque origins **do not become same-origin** merely because both are represented by the string `"null"`.

Common examples:

- A `data:text/html,...` document typically has a fresh **opaque origin**.
- An iframe with a `sandbox` attribute **without** `allow-same-origin` is placed in a special origin context, regardless of whether the displayed content has the same URL as the parent page.
- Several other special contexts have origins that cannot be reduced to an HTTP(S) tuple.

Example:

```html
<iframe
  sandbox="allow-scripts"
  src="https://widgets.example.com/preview">
</iframe>
```

Because the iframe is allowed to run scripts but lacks `allow-same-origin`, it is not treated as the URL's real origin in standard same-origin checks. You also need to verify additional sandbox restrictions and whether the target page allows embedding.

> Do not by default combine `allow-scripts` with `allow-same-origin` for a **same-origin iframe containing untrusted content**; this combination can significantly undermine the purpose of sandboxing.

### 5.2. Special URLs and Inherited Origins

| Case | Correct Understanding |
|---|---|
| `about:blank` | A document created under normal context rules typically inherits the origin of the environment that created/navigated it; sandboxing can change the outcome |
| `iframe srcdoc` | Content is typically same-origin with the embedding document unless sandboxed into its own origin |
| `blob:` | A blob URL typically carries an origin associated with the environment that created it; additional partitioning and access rules apply |
| `data:` | The document typically receives a fresh opaque origin |
| `file:` | Origin handling is inconsistent across browsers and scenarios; do not build application security on the assumption that all files are same-origin |

The key takeaway is that **origin is tied to the execution environment and platform rules**, not always just reading the text in the address bar.

### 5.3. Why Must You Be Cautious with `Origin: null`?

In an HTTP request, the `Origin` header can contain a serialized origin:

```http
Origin: https://app.example.com
```

In some cases, the value can be:

```http
Origin: null
```

`null` does not mean "safe internal request" or "request without an origin." A server should not arbitrarily allow `Access-Control-Allow-Origin: null` for sensitive data, because many contexts produce an opaque origin unexpectedly from the application's perspective. The `Origin` header is also **not proof of user authentication** and may not be present on every type of request.

## 6. Origin Is the Foundation of the Same-Origin Policy

The **Same-Origin Policy (SOP)** is a set of browser rules that restrict the ability of one origin to read or manipulate data from another origin.

A helpful way to remember this:

- **Same-origin**: many APIs allow direct interaction, subject to other conditions.
- **Cross-origin**: sensitive operations such as accessing the DOM or reading responses are typically restricted; some actions like navigation, sending requests, or embedding resources can still occur.

This is the critical distinction between **sending a request** and **reading the returned data**.

### 6.1. SOP with the DOM and Iframes

Suppose the main page runs at `https://app.example.com`:

```html
<iframe id="report" src="https://reports.example.com/dashboard"></iframe>
```

In the main page's JavaScript:

```js
const iframe = document.getElementById('report');

try {
  console.log(iframe.contentWindow.document.body.textContent);
} catch (error) {
  console.error('Cannot read cross-origin DOM:', error.name);
}
```

Even though the same organization owns both subdomains, their origins differ because their hosts differ. The browser typically blocks direct access to a cross-origin iframe's `document.body`, potentially throwing a `SecurityError`.

However, **SOP does not forbid iframe embedding by default**. To prevent others from embedding an important page, the server of the **embedded** page needs to return a policy such as:

```http
Content-Security-Policy: frame-ancestors 'none'
X-Frame-Options: DENY
```

CSP's `frame-ancestors` controls **who is allowed to embed the page**, whereas `frame-src` controls **where the page is allowed to load iframes from**. The two policy directions are not the same.

### 6.2. SOP with Web Storage

For standard Web Storage interfaces, `localStorage` is bound to the document's origin. For example:

```js
// Running at https://app.example.com
localStorage.setItem('theme', 'dark');
```

A script running at `https://api.example.com` cannot directly access `https://app.example.com`'s `localStorage` merely because they share a registrable domain. Other storage APIs also have their own keying and partitioning models that must be checked.

Do not store access tokens or sensitive information in Web Storage assuming SOP will stop every attack: **XSS inside the legitimate origin itself** can access whatever data the application's own scripts can access.

### 6.3. SOP with Network Requests

From `https://app.example.com`, JavaScript calls:

```js
const res = await fetch('https://api.example.com/me');
const data = await res.json();
```

This request is **cross-origin**. The browser applies Fetch/CORS mechanisms to determine whether the code may read the response. The network request may already have reached the server even though the application receives a CORS error in the Console.

Example of an API allowing the exact frontend:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.com
Vary: Origin
Content-Type: application/json

{"name":"An"}
```

This header does not mean the frontend may skip authentication or authorization; the API must still verify the user and resource on the server.

## 7. CORS: Allowing Response Reads Across Origins

**Cross-Origin Resource Sharing (CORS)** is a mechanism for a server to express its resource-sharing policy to other origins and for the browser to check permission to read responses on requests in CORS mode.

Key concepts:

| Component | Meaning |
|---|---|
| `Origin` | Request header indicating the sender's origin in applicable cases |
| `Access-Control-Allow-Origin` | Origin allowed to read the response; may be `*` when conditions allow |
| `Access-Control-Allow-Credentials` | Allows the browser to expose the response to credentialed requests when conditions are met |
| `Access-Control-Allow-Methods` | Methods permitted during preflight |
| `Access-Control-Allow-Headers` | Request headers permitted during preflight |
| **Preflight** | `OPTIONS` request to check certain cross-origin requests beforehand |

### 7.1. An Example with Preflight

From the page `https://app.example.com`:

```js
await fetch('https://api.example.com/orders', {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({ productId: 10 }),
});
```

Because `Content-Type: application/json` is not among the *CORS-safelisted content types*, the browser typically sends a **preflight**:

```http
OPTIONS /orders HTTP/1.1
Origin: https://app.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type
```

The API responds to permit it:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Methods: POST
Access-Control-Allow-Headers: Content-Type
Vary: Origin
```

Only when the preflight satisfies the conditions does the browser send the intended actual POST request. **Not every cross-origin request triggers a preflight**: for example, a standard GET or a form submission meeting the corresponding conditions can be sent directly. Preflight results can also be cached.

### 7.2. Credentials Are Not Equivalent to Origin

If cookies need to be sent to a cross-origin API:

```js
const res = await fetch('https://api.example.com/me', {
  credentials: 'include',
});
```

The server needs corresponding CORS configuration, typically:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
```

Do not combine `Access-Control-Allow-Origin: *` with a credentialed response and expect the browser to let JavaScript read the result. Whether cookies are actually sent also depends on `Domain`, `Path`, `Secure`, `SameSite`, and browser policies.

### 7.3. CORS Is Not a Firewall or Authorization System

- Programs outside the browser can send HTTP requests to the API without being subject to the browser's JavaScript CORS read rules.
- Sending a cross-origin request does not mean JavaScript is allowed to read the response body.
- The `Origin` header does not prove the caller is logged in.
- When a server is configured to allow CORS, it **does not** thereby get to skip CSRF protection, authentication, and authorization.
- Using `fetch(..., { mode: 'no-cors' })` does not unlock the data: the response is typically an **opaque response** and its body cannot be read.

All these rules relate to origin, but each mechanism has a different goal.

## 8. Controlled Communication Between Two Origins

Sometimes two pages on different origins genuinely need to send information to each other, such as an application embedding a partner widget.

`window.postMessage()` allows sending **messages** between windows without granting permission to read each other's entire DOM.

Main page:

```js
const partnerFrame = document.getElementById('partner-frame');
const partnerOrigin = 'https://widget.partner.example';

partnerFrame.contentWindow.postMessage(
  { type: 'REQUEST_HEIGHT' },
  partnerOrigin
);

window.addEventListener('message', (event) => {
  if (event.origin !== partnerOrigin) return;
  if (event.source !== partnerFrame.contentWindow) return;

  if (
    !event.data ||
    event.data.type !== 'HEIGHT' ||
    !Number.isInteger(event.data.value) ||
    event.data.value < 0 ||
    event.data.value > 2000
  ) {
    return;
  }

  partnerFrame.style.height = event.data.value + 'px';
});
```

The receiver must:

1. Check `event.origin` against an allowlist of **full origins**, not comparisons like `endsWith('example.com')` which can easily be fooled by spoofed hosts.
2. When the protocol requires it, match `event.source` against the expected window.
3. Validate the type, structure, and values of `event.data` before inserting into the DOM or executing business logic.
4. Restrict the information sent and use a specific `targetOrigin` instead of `'*'` when sensitive data is included.

For opaque origins or sandboxed iframes, trust protocols must be designed more carefully because an origin can serialize to `"null"`. Do not treat this string as the identity of a specific partner.

## 9. How Origin Relates to XSS, CSRF, and Clickjacking

Understanding origin helps clarify **which mechanisms can protect** and **which ones do not solve the right problem**.

### 9.1. XSS: Malicious Script Runs with the Legitimate Origin's Privileges

For example, application code accidentally injects untrusted data into HTML:

```js
// Unsafe if comment comes from user input:
document.getElementById('comment').innerHTML = comment;
```

When data is interpreted as dangerous HTML, an XSS script can execute **within the application's own origin**. SOP cannot distinguish a malicious script from an application script based on the document's origin because both run in the same context.

Prefer text sinks:

```js
document.getElementById('comment').textContent = comment;
```

If HTML support is genuinely required, use proper sanitization and context-aware output encoding. **CSP** helps restrict script sources and execution, and **Trusted Types** help govern sensitive DOM sinks on supported browsers. These are supplemental defenses and do not replace output encoding and input validation.

### 9.2. CSRF: A Request Can Be Sent Even If the Response Cannot Be Read

A page on another origin can trigger requests via forms, navigation, or mechanisms permitted by the browser. When session cookies are attached and the server trusts cookies alone, CSRF risk arises.

Defend with **CSRF tokens**, `Origin`/`Referer` checks per a defined policy, appropriate `SameSite` cookie configuration, Fetch Metadata such as `Sec-Fetch-Site` where suitable, and server-side business logic checks. Avoid state-changing actions via GET.

Note that **cross-origin can be same-site**. For example, a less-trusted subdomain can send a same-site request to another application. Therefore, `SameSite` alone is not enough to replace anti-CSRF mechanisms.

### 9.3. Clickjacking: SOP Does Not Prevent Framing by Itself

SOP restricts other origins from **reading an iframe's DOM**; it does not prevent the iframe from being **displayed** by default. A malicious website can use an iframe to trick user clicks.

A page needing protection can configure:

```http
Content-Security-Policy: frame-ancestors 'none'
X-Frame-Options: DENY
```

If legitimate embedding is needed, configure a corresponding framing allowlist. The browser checks these headers on the **response of the embedded page**, not on the page attempting to embed it.

### 9.4. Designing Origins for Untrusted Components

An application might consist of:

| Component | Example Origin | Notes |
|---|---|---|
| Customer application | `https://app.shop.example` | Origin running the main UI code |
| API | `https://api.shop.example` | Cross-origin with the frontend; requires CORS if the frontend reads via Fetch |
| Administration | `https://admin.shop.example` | Separate origin, still requires server-side authorization checks |
| Uploaded content that may contain HTML | `https://uploads.exampleusercontent.test` | Consider a separate site to reduce cookie sharing and same-site attack surface |
| External payment service | `https://pay.partner.example` | Cross-site, integrated via redirect/iframe/message by design |

Separating origins helps **limit DOM and storage access**, but does not by itself enforce every business boundary. Avoid unnecessarily broad cookie sharing and do not load third-party scripts directly without assessing the risk.

In particular, when a page inserts:

```html
<script src="https://cdn.partner.example/widget.js"></script>
```

The external script typically **runs with the privileges of the embedding document**, rather than being confined to the `cdn.partner.example` origin. To isolate untrusted code or HTML, consider an iframe on an appropriate origin, `sandbox`, CSP, and validated messaging.

## 10. Origin and Advanced Isolation Mechanisms

Origin is a key logical boundary of the web, but browsers have additional isolation layers:

- **Iframe sandbox:** imposes extra restrictions on an embedded document; omitting `allow-same-origin` can assign an opaque origin to the iframe's content.
- **Site Isolation:** some browsers separate processes by site or internal rules to reduce exploitation risk; the process model does not change the platform's same-origin definition.
- **Cross-Origin-Opener-Policy (COOP):** affects the relationship between browsing contexts and `window.opener`.
- **Cross-Origin-Embedder-Policy (COEP)** and **Cross-Origin-Resource-Policy (CORP):** govern the ability to embed or load certain resources across origins, playing a role in strong isolation configurations.
- **Origin-Agent-Cluster:** header related to grouping execution environments by origin when supported by the browser; does not change the URL's scheme, host, or port.
- **Storage partitioning:** browsers may apply additional partitioning keys by top-level site in third-party contexts.

When configuring headers like `COOP`/`COEP` or sandboxing, test the impact on login popups, iframes, CDNs, and partner integrations. Do not treat them as "turn it on and every origin bug is fixed."

## 11. Hands-On: Observing Origins Yourself in the Browser

The following exercises should be performed with demo pages under your control, such as two servers running at `http://localhost:3000` and `http://localhost:4000`. You do not need a specific server framework to understand the observation workflow.

### Exercise A — Classifying Origins in the Console

**Goal:** prove for yourself that port, scheme, and host all participate in defining an origin.

1. Open DevTools → **Console** on any HTTP(S) page.
2. Run the following snippet:

```js
const base = new URL('https://app.example.com:443/orders');

const cases = [
  'https://app.example.com/profile',
  'https://app.example.com:443/profile',
  'https://app.example.com:8443/profile',
  'http://app.example.com/profile',
  'https://api.example.com/profile',
];

console.table(
  cases.map((address) => ({
    address,
    normalizedOrigin: new URL(address).origin,
    sameOrigin: new URL(address).origin === base.origin,
  }))
);
```

3. Predict the results beforehand, then compare with the table. Pay special attention to `https://app.example.com:443` because it is a default port case.

**Expected result:** only the first two URLs share the same origin as `base`.

### Exercise B — Cross-Origin Does Not Mean No Request Is Sent

**Goal:** distinguish between the browser sending a request and JavaScript being allowed to read the response.

1. From a page at `http://localhost:3000`, execute `fetch('http://localhost:4000/data')` to a demo API you control that does not yet return CORS headers.
2. Observe **Console** and **Network**. A standard GET request can still reach the server, but JavaScript cannot read the response without CORS permission.
3. Set `Access-Control-Allow-Origin: http://localhost:3000` in the API response and run it again.
4. Also inspect the `OPTIONS` request when using `POST` with `Content-Type: application/json`. If the preflight is rejected, the actual POST request is not sent.

```js
fetch('http://localhost:4000/data')
  .then((response) => response.json())
  .then((data) => console.log('Read data successfully:', data))
  .catch((error) => console.error('Failed to read data:', error));
```

**What to record:** page origin, target origin, HTTP method, request headers, response headers, which requests reached the server, status codes, and Console errors. Base your conclusions on both Network and server logs.

### Exercise C — Comparing Origin with Cookies and Iframes

- Open two demo pages on `localhost` with **different ports**. Compare `location.origin`, then inspect host cookies and verify that port is not a cookie-separating attribute.
- Embed a cross-origin page in an iframe and try reading `contentWindow.document`. Observe the security error when the operation is denied by SOP.
- On a page you control, add `Content-Security-Policy: frame-ancestors 'none'` to the embedded page's response and retry. Confirm the difference between **being unable to read the DOM** and **not being allowed to embed**.
- You may experiment with an iframe using `sandbox` (only on demo content) to observe changes in permissions, but do not generalize to all APIs from a single observation.

**Note:** some cookie inspection and secure-context features treat `localhost` as a special development case. Results on localhost do not replace HTTPS testing on deployment domains.

## 12. Common Reasoning Errors

| Misconception | More Accurate Truth |
|---|---|
| "Same domain means same-origin." | You must compare **scheme, host, and port**; different subdomains are different hosts. |
| "Different path means different origin." | Path, query, and fragment do not belong to the origin. |
| "Same IP or same server allows DOM access." | Origin boundaries are based on URL/context, not merely physical infrastructure. |
| "Cookies follow origin, so different ports isolate sessions." | Cookies are not separated by port like origins are. |
| "SameSite is the same as same-origin." | Site and origin are two distinct concepts. |
| "SOP blocks all requests to other origins." | SOP primarily restricts reading/manipulation; many types of cross-origin requests can still be sent. |
| "Enabling CORS means the API has authorization." | CORS controls response reading in the browser; the server must still authenticate and authorize. |
| "`Origin: null` means a trusted source." | Opaque origins can serialize to `null`; do not allow unconditionally. |
| "Loading a script from a CDN isolates the script in the CDN's origin." | Direct scripts typically run in the origin of the embedding document. |
| "SOP automatically prevents clickjacking." | You need a framing policy such as CSP `frame-ancestors`. |

## 13. Self-Check Questions and Answers

**Question 1.** Are `https://store.example.com/cart` and `https://store.example.com/checkout?step=2` same-origin?  
**Answer:** Yes. Only the path and query differ.

**Question 2.** Why are `https://app.example.com` and `https://api.example.com` different origins even though they belong to the same organization?  
**Answer:** Their host components differ. Business rights or ownership do not determine origin comparison.

**Question 3.** Are `https://app.example.com` and `http://app.example.com` same-site under schemeful site?  
**Answer:** No, because their schemes differ; they are also cross-origin.

**Question 4.** Are two servers on `http://localhost:3000` and `http://localhost:4000` same-origin? Are cookies separated by port by default?  
**Answer:** They are cross-origin due to port; cookies are not separated by port.

**Question 5.** A cross-origin GET request appears in server logs, yet `fetch()` reports a CORS error. Is there a contradiction?  
**Answer:** No. The request can already have been sent, while the browser prevents JavaScript from reading the response.

**Question 6.** Are two iframes whose serialized origin is `"null"` automatically same-origin?  
**Answer:** No. Two opaque origins can be distinct even though they serialize to the same string.

**Question 7.** How do CSP `frame-ancestors` and CORS differ?  
**Answer:** `frame-ancestors` controls which pages may embed a document in a frame; CORS determines permission to read responses via the browser's CORS protocol. Neither replaces server-side authentication and authorization.

**Question 8.** If an application has XSS, is origin still useful?  
**Answer:** Origin still isolates the page from other origins, but a malicious script already running **inside the application's origin** can use many of the application's privileges. XSS must be prevented through safe output handling, CSP, and Trusted Types where appropriate.

## Conclusion

**Origin is the core boundary unit of web platform security.** For HTTP(S), it is defined by **scheme + host + port**, independent of path, query, or fragment. From that definition, we can explain why different subdomains are cross-origin, why a network request can be sent while its response is blocked from being read, and why iframes, storage, or APIs have different access rules.

At the same time, origin is only **one layer in the security model**. Cookies use their own scope; `SameSite` is based on site; CORS grants controlled read access; SOP does not prevent XSS within the same origin, does not replace CSRF defenses, and does not automatically stop clickjacking. Protecting an application requires combining sensible origin design, browser policies, and server-side authentication/authorization checks.
