# User Agent in the Web Security Model

> **Chapter:** Web Security Model  
> **Module scope:** `SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY` — analyzing boundaries between the browser, origin, cookies, and web applications, from Same-Origin Policy/CORS to XSS, CSRF, and clickjacking defenses with CSP, Trusted Types, and security headers.

## Learning Objectives

After this lesson, you can:

1. Explain what a *user agent* is and distinguish user agent software from the `User-Agent` header.
2. Identify when the browser applies the Same-Origin Policy (SOP), CORS, cookie policies, and isolation mechanisms.
3. Distinguish **origin** from **site**, and the permission to **send a request** from the permission to **read a response**.
4. Analyze the role of the user agent in XSS, CSRF, and clickjacking mitigations.
5. Verify cross-origin behavior using a runnable example and Developer Tools.

## 1. What is a User Agent?

A **user agent (UA)** is software that acts on behalf of a user to access resources or communicate with services. On the web, the typical case is a browser (Chrome, Firefox, Safari, Edge). In-app WebViews, command-line tools like `curl`, and bots can also be user agents, but **not every user agent enforces the browser security model**.

A modern browser is both an HTTP client and a web application execution environment:

- Sends HTTP(S) requests, navigates, handles redirects, and loads HTML, CSS, JavaScript, images, and fonts.
- Builds the DOM, runs JavaScript in the document's context, and manages iframes, tabs, workers, and storage.
- Manages cookies, permissions for device features, and page capability restrictions.
- Enforces TLS, SOP, CORS, CSP, iframe sandbox, and policies from response headers.
- Isolates content by origin and, depending on the implementation, separates processes to increase protection.

For example, when opening `https://app.example.test`, the browser receives HTML/JavaScript from the server and determines which data the page's scripts are allowed to read. **A page cannot grant itself permission to read the DOM of another origin.** Conversely, a server cannot assume a request comes from a trusted browser: a custom client can bypass most browser-only checks.

### Do Not Confuse the User Agent with Its Identification String

| Concept | Meaning | Does it authenticate the user? |
|---|---|---|
| *User agent* | The software making the request | No |
| `User-Agent` header | A string describing the client sent in an HTTP request | No; can be arbitrarily set or spoofed |
| `navigator.userAgent` | UA information exposed by the browser to JavaScript | No; can be reduced in detail, modified, or spoofed |
| `Sec-CH-UA` and Client Hints | Browser-supported metadata for content adaptation | No; not an authorization mechanism |

Do not protect an API with a condition like "allow only if `User-Agent` contains Chrome". Authentication must rely on sessions, tokens, or an appropriate identity mechanism; the server must always check permissions on the resource.

## 2. Where the UA Fits in a Page Load

```mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant W as Web app
    participant A as Cross-origin API
    U->>B: Open https://app.example.test
    B->>W: GET / over HTTPS
    W-->>B: HTML, JS, CSP, Set-Cookie...
    B->>B: Build DOM and origin context
    B->>A: fetch(...) from JavaScript
    A-->>B: Response + CORS headers
    B->>B: Check permission to read response
    B-->>U: Display result or error message
```

In this flow, each party has its own responsibility:

| Party | Security responsibility |
|---|---|
| Browser/UA | Enforces boundaries defined by the web platform; decides which responses, DOM, and APIs JavaScript may access |
| Frontend | Uses browser APIs properly; handles untrusted data; avoids dangerous DOM sinks |
| Backend/API | Authentication, authorization, data validation, CSRF protection, configuring security headers/CORS |
| User | Navigates, enters data, makes contextual permission decisions |

**Critical trust boundary:** CORS and SOP restrict **web code running inside a browser**. An HTTP client such as `curl` is not required to follow them. Server rules such as authentication, authorization, and data validation must be applied even when no browser is involved.

## 3. Origin and Site Are Not the Same

### 3.1. An Origin Is a Scheme–Host–Port Tuple

For a typical HTTP(S) URL:

`origin = (scheme, host, port)`

The origin of `https://app.example.test/dashboard` is `(https, app.example.test, 443)`. Path, query, and fragment do not determine the origin.

| URL compared to `https://app.example.test` | Same origin? | Reason |
|---|---|---|
| `https://app.example.test/profile` | Yes | Only path differs |
| `https://app.example.test:443/api` | Yes | 443 is the default port for HTTPS |
| `http://app.example.test` | No | Different scheme |
| `https://api.example.test` | No | Different host |
| `https://app.example.test:8443` | No | Different port |

Some documents such as `data:` or sandboxed iframes without `allow-same-origin` may use an **opaque origin**, so the tuple formula should not be applied mechanically to every URL type.

### 3.2. Site Is the Boundary Used for SameSite Cookies

For HTTP(S) web, a **schemeful site** is typically determined by the scheme and the registrable domain (eTLD+1). Subdomains or ports may differ while still being the same site.

- `https://app.example.test` and `https://api.example.test`: **cross-origin**, yet typically **same-site**.
- `https://app.example.test` and `http://app.example.test`: cross-origin **and** cross-site due to different schemes.
- `http://localhost:3000` and `http://localhost:4000`: cross-origin because of different ports; in localhost testing they are still generally treated as same-site.

Therefore:

- SOP/CORS answers: **May a script from origin A read data from origin B?**
- SameSite answers: **Should this cookie be sent in this request context?**

A cookie being sent does not mean scripts can read the response; "cross-origin" also does not automatically mean "cross-site".

## 4. SOP, CORS, and How the Browser Handles Requests

### 4.1. SOP Restricts Data Access, Not Every Request

SOP prevents JavaScript from arbitrarily reading the DOM or data belonging to another origin. For example, a script in an iframe `https://widget.example.test` cannot freely read `document.body` of the parent page `https://bank.example.test`.

However, a page can still send/load certain cross-origin resources via images, stylesheets, forms, navigations, or network requests. Whether a request can be sent and whether its response can be read are **two different decisions**. Precisely because forms can send cross-origin requests, a backend using session cookies must protect against CSRF.

### 4.2. CORS Allows Conditionally Reading Cross-Origin Responses

A page at `https://app.example.test` runs:

```js
const response = await fetch('https://api.example.test/profile', {
  credentials: 'include',
});
const profile = await response.json();
```

This request is cross-origin. For the browser to allow JavaScript to read the response with credentials, the API must return an appropriate policy, for example:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
```

`Access-Control-Allow-Origin: *` cannot be used for a response that a script wants to read with credentials. `Vary: Origin` prevents caches from incorrectly reusing responses when CORS headers vary by origin. Only reflect an origin after checking an exact allowlist.

`credentials: 'include'` allows the browser to consider sending cross-origin credentials, but whether cookies are actually sent also depends on `SameSite`, `Secure`, cookie scope, and browser cookie-blocking/partitioning policies.

If a request uses a method or header outside the CORS-safelisted set, the browser usually sends a **preflight** first:

```http
OPTIONS /profile HTTP/1.1
Origin: https://app.example.test
Access-Control-Request-Method: PUT
Access-Control-Request-Headers: content-type
```

The server must allow the corresponding method/headers for the browser to send the main request. Meanwhile, a simple request that does not require a preflight **may have already reached the server and been processed** before the browser blocks JavaScript from reading the response. When the Console reports "blocked by CORS", you cannot conclude that the API never received the request.

**CORS is not authentication or authorization.** A non-browser client can send requests even if the API has not configured CORS; the server must independently check identity and permissions. CORS also does not replace CSRF tokens because it does not prevent every cross-origin request from being sent.

### 4.3. Handling Iframes and Communicating with postMessage

A cross-origin iframe is restricted from accessing the parent frame's DOM. The `sandbox` attribute can further narrow script execution, form submission, and the frame's origin identity. Only grant the `allow-*` tokens that are needed.

When two origins need to exchange messages, use `postMessage` and verify the source:

```js
const iframe = document.querySelector('#checkout');
const trustedOrigin = 'https://checkout.example.test';

iframe.contentWindow.postMessage({ type: 'START_CHECKOUT' }, trustedOrigin);

window.addEventListener('message', (event) => {
  if (event.origin !== trustedOrigin) return;
  if (event.source !== iframe.contentWindow) return;
  if (!event.data || event.data.type !== 'CHECKOUT_RESULT') return;

  // Further validate data structure and values before use.
  console.log('Message from verified frame');
});
```

Do not send to `'*'` when the exact target origin is known. Do not trust a payment message just because it contains the string `CHECKOUT_RESULT`: the server must still verify the transaction status.

## 5. Cookies and the UA's Permission Boundaries

Example response creating a session cookie:

```http
Set-Cookie: __Host-session=<random-value>; Path=/; Secure; HttpOnly; SameSite=Lax
```

The `__Host-` prefix requires `Secure`, `Path=/`, and no `Domain` attribute, helping scope the cookie to the issuing host.

| Attribute | Enforced by UA | Important to remember |
|---|---|---|
| `Secure` | Only sends cookie over connections considered secure | Implementation exceptions exist for localhost; does not replace HTTPS |
| `HttpOnly` | Prevents JavaScript from directly reading via `document.cookie` | XSS can still send requests using the session |
| `SameSite=Strict` | Strictly restricts sending cookies in cross-site contexts | May affect navigation/login flows |
| `SameSite=Lax` | Allows certain safe cross-site top-level navigations | Does not block all CSRF, especially risks from a different origin that is same-site |
| `SameSite=None; Secure` | Allows cross-site sending if accepted by the browser | Subject to third-party cookie blocking/partitioning policies |
| `Domain` and `Path` | Defines cookie sending scope | Does not replace origin isolation or authorization |

The UA can automatically attach session cookies to requests without the user actively entering credentials each time. Therefore, requests carrying cookies must still be authenticated, authorized, and protected against CSRF by the backend for state-changing operations.

## 6. How Does the UA Enforce Defenses Against XSS, CSRF, and Clickjacking?

### XSS: Scripts Can Run with the Privileges of the Injected Origin

When an application inserts untrusted data into HTML/JavaScript improperly, an attacker's script can run in the application's origin. SOP does not prevent malicious code from reading data that **that origin itself** is allowed to read. `HttpOnly` prevents direct reading of cookies, but XSS can still call APIs using the existing session.

When displaying plain text only:

```js
element.textContent = userProvidedName; // Safe text rendering
// element.innerHTML = userProvidedName; // Dangerous if data is untrusted
```

Combine context-aware encoding, an allowlist sanitizer if HTML is truly required, limiting DOM sinks, and deploying CSP. A guiding CSP example:

```http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-<per-response-nonce>'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'
```

The nonce must be randomly generated **per response** and match the `nonce` attribute on allowed scripts. Do not reuse a fixed nonce or arbitrarily add `'unsafe-inline'`.

For browsers supporting **Trusted Types**, you can add to the policy:

```http
Content-Security-Policy: require-trusted-types-for 'script'
```

Trusted Types restricts passing unprocessed strings into certain XSS-prone DOM sinks; policies that create trusted HTML must be tightly controlled. Browser support varies, so proper input handling and output encoding are still necessary.

### CSRF: A Request Sent with Cookies Does Not Mean User Intent

A malicious site can cause a logged-in user's browser to send a request to another application. If cookies are sent and the backend relies solely on a valid session, an unintended action may be executed. CORS generally does not block **sending** simple requests, so it is not a CSRF defense.

Defenses should combine:

1. A session-bound **CSRF token**, or a properly bound double-submit pattern, for cookie-authenticated state-changing operations.
2. Server-side validation of `Origin` (considering `Referer` where appropriate) and Fetch Metadata such as `Sec-Fetch-Site`; do not trust `same-site` alone if untrusted subdomains exist.
3. Choosing `SameSite=Lax` or `Strict` appropriately; never mutating state via `GET`; always authenticating and authorizing independently.

Headers like `Sec-Fetch-Site` can assist browser-context defenses, but do not replace CSRF tokens and business-logic checks when needed.

### Clickjacking: The Application Is Embedded in a Deceptive UI

An attacker can embed a legitimate page in an iframe and overlay, align, or obscure it so the user clicks an unintended button. The backend sends the policy; **the UA enforces** the embedding restriction:

```http
Content-Security-Policy: frame-ancestors 'none'
X-Frame-Options: DENY
```

If partners must be allowed to embed the page, replace `'none'` with a specific allowlist in `frame-ancestors`. `X-Frame-Options` is a compatibility layer for older browsers, less flexible than CSP; "frame-busting" scripts are not a reliable substitute.

## 7. Other Security Headers Enforced by the UA

| Header/Policy | Role | Limitations and notes |
|---|---|---|
| `Content-Security-Policy` | Restricts resource sources, scripts, and behaviors such as framing | Requires testing before enabling strict policies in production |
| `X-Content-Type-Options: nosniff` | Restricts MIME sniffing, especially for scripts/stylesheets | The server must still set the accurate `Content-Type` |
| `Referrer-Policy` | Limits URL information sent in `Referer` | Do not put secrets in URLs |
| `Strict-Transport-Security` | Instructs the browser to continue using HTTPS for the host after receiving a valid header over HTTPS | Consider subdomain scope and max-age duration |
| `Cross-Origin-Opener-Policy` (COOP) | Controls relationships between windows/browsing context groups | May affect popups or login flows |
| `Cross-Origin-Embedder-Policy` (COEP) | Imposes requirements on embedded/loaded cross-origin content | Requires auditing third-party resources |
| `Cross-Origin-Resource-Policy` (CORP) | Lets the server restrict certain `no-cors` cross-origin embeds/loads | **Not** a mechanism to grant `fetch` read access like CORS |
| `Permissions-Policy` | Restricts certain browser features of a document/iframe | Permissions still depend on browser, context, and user |

**Site isolation** is an implementation mechanism that separates processes to mitigate browser bugs; **SOP** is a web platform rule for data access. The two layers are related but not identical, and neither replaces server-side security checks.

## 8. Hands-on Lab: Observing CORS in the Browser

This experiment uses two local HTTP servers with Node.js, requiring no external libraries. The goal is to observe that **the request reached the API, yet the browser prevents JavaScript from reading the response**, then enable a CORS header to compare.

### Step 1 — Create `demo.cjs`

```js
const http = require('node:http');

http.createServer((_req, res) => {
  res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' });
  res.end(`<!doctype html>
<html lang="en"><body>
  <button id="run">Read cross-origin API</button>
  <pre id="result"></pre>
  <script>
    document.querySelector('#run').addEventListener('click', async () => {
      const out = document.querySelector('#result');
      try {
        const response = await fetch('http://localhost:4000/data');
        out.textContent = await response.text();
      } catch (error) {
        out.textContent = error.name + ': ' + error.message;
      }
    });
  </script>
</body></html>`);
}).listen(3000, () => console.log('App: http://localhost:3000'));

http.createServer((req, res) => {
  if (req.url !== '/data') {
    res.writeHead(404);
    return res.end('Not found');
  }
  const headers = {
    'Content-Type': 'application/json; charset=utf-8',
    'Cache-Control': 'no-store',
  };
  if (process.env.ALLOW_CORS === '1') {
    headers['Access-Control-Allow-Origin'] = 'http://localhost:3000';
    headers['Vary'] = 'Origin';
  }
  console.log('API received request from Origin:', req.headers.origin);
  res.writeHead(200, headers);
  res.end(JSON.stringify({ message: 'Hello from :4000' }));
}).listen(4000, () => console.log('API: http://localhost:4000'));
```

Run `node demo.cjs`, open `http://localhost:3000` in your browser, open **Developer Tools → Network/Console**, and click the button. Network may show a GET to `http://localhost:4000/data` with HTTP 200 and the terminal prints a log; however, JavaScript reports a CORS error because the response lacks `Access-Control-Allow-Origin`.

### Step 2 — Grant CORS Access to a Specific Origin

Stop the server, then restart it with the `ALLOW_CORS=1` environment variable:

```sh
# macOS / Linux
ALLOW_CORS=1 node demo.cjs
```

```powershell
# Windows PowerShell
$env:ALLOW_CORS = '1'
node demo.cjs
```

Reload the page and click the button. Now JavaScript can read the JSON. In the Network tab, compare the request's `Origin` and `Access-Control-Allow-Origin` in the response.

| Scenario | Does the API receive GET? | Does JavaScript read JSON? |
|---|---|---|
| Does not return `Access-Control-Allow-Origin` | Yes | No |
| Allows `http://localhost:3000` | Yes | Yes |
| Only allows a different origin | Yes | No |

The example intentionally uses a public API with no sessions or authentication to isolate CORS behavior. **Do not assume every type of request reaches the API:** if preflight fails, the browser may not send the main request. On real systems, the backend must perform authentication and authorization independently even when CORS is configured.

### Step 3 — Predict, Then Verify

Try changing the API port, changing the allowed origin, or using `PUT` with `Content-Type: application/json`. Observe when Network shows an `OPTIONS` preflight. With `PUT`, the test server does not yet return preflight allow headers, so the main request will not be sent; explain the difference compared to GET in the first step.

## 9. Diagnosing Issues Based on UA Boundaries

When encountering "blocked by CORS", cookies not being sent, or iframes failing to render, analyze in order:

1. **What initiated the request?** Navigation, image, form, iframe, `fetch`, or worker? Rules for each type may differ.
2. **Source and destination origin and site?** Note scheme, host, port, and evaluate SameSite separately.
3. **Was the request actually sent?** Check Network, preflight, redirects, response status, and server logs.
4. **Which permission did the browser deny?** Inspect CORS headers, CSP, sandbox, CORP/COEP, cookie policies, or the relevant API permissions.
5. **What did the server reject?** Distinguish browser response-read blocking from HTTP 401/403, invalid CSRF tokens, or authorization denials.
6. **Does the environment differ?** Browsers, WebViews, extensions, and privacy settings can change results; verify on the target environment.

| Misconception | Accurate understanding |
|---|---|
| "If CORS isn't enabled, nobody can call the API." | CORS primarily restricts browsers from letting JavaScript read cross-origin responses |
| "SOP blocks all requests to other domains." | Many cross-origin requests are still sent; read permission is controlled separately |
| "Same-site means same-origin." | Different subdomains or ports can still be same-site yet cross-origin |
| "`HttpOnly` completely prevents XSS." | XSS can still manipulate the app and call APIs using the session |
| "CORS replaces CSRF tokens." | Requests can be sent with cookies even when JavaScript cannot read the response |
| "The `User-Agent` string proves a valid client." | This string is self-reported and easy to spoof |

## 10. Self-Check Questions

**1.** `https://shop.example.test` calls `https://api.example.test`. Is CORS required if scripts want to read the response?  
**Answer:** Yes, because different hostnames mean different origins even though they are usually same-site.

**2.** Why do server logs show a successful GET request while the Console reports a CORS error?  
**Answer:** For a GET request that does not need a preflight, the browser can send the request and then block JavaScript from reading the response if CORS headers do not permit it.

**3.** Does `HttpOnly; SameSite=Lax` guarantee no CSRF?  
**Answer:** No. `HttpOnly` prevents direct cookie reading; `SameSite=Lax` reduces some cross-site requests but does not replace server-side CSRF checks.

**4.** Can a `postMessage` notification be processed based solely on `type: 'PAYMENT_SUCCESS'`?  
**Answer:** No. Check `event.origin`, `event.source`, data contents, and verify the transaction on the backend.

**5.** Why does an API still need authorization even when CORS is configured accurately?  
**Answer:** CORS is enforced by browsers to limit response reading; other clients can call the API directly. The server must verify permissions on every resource.

## Summary

In the web security model, the user agent — especially the browser — is **the enforcer of multiple security boundaries**: SOP isolates access by origin, CORS conditionally allows JavaScript to read cross-origin responses, cookies follow scope and browser policies, and CSP/Trusted Types/security headers place additional limits on scripts, iframes, and resources. These layers help reduce attacks, but do not replace **authentication, authorization, safe data handling, and CSRF protection on the server**.
