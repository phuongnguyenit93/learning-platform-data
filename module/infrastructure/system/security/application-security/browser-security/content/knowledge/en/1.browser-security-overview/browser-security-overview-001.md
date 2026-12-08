# What is Browser Security?

**Browser security** is the set of trust boundaries, control mechanisms, and defensive measures that help a browser process web content from multiple sources without allowing an arbitrary source to read, modify, or take over data belonging to another source. For web application developers, browser security is also how servers, JavaScript code, and HTTP responses are designed so that those protection mechanisms work properly.

This lesson belongs to the **The Big Picture** chapter, laying the foundation for analyzing the boundaries between the **browser, origin, cookie, and web application**. After this lesson, learners will recognize the roles of **Same-Origin Policy (SOP), CORS**, isolation mechanisms, as well as defensive approaches against **XSS, CSRF, and clickjacking** using **CSP, Trusted Types, security headers**, and verification in DevTools.

## 1. Why Does the Browser Need Its Own Security Model?

A browser can simultaneously open a banking site, an internal system, a news site, and an untrusted website. Each page can contain HTML, CSS, JavaScript, images, forms, and network calls. If every piece of JavaScript had permission to read data from every tab, an unfamiliar website could steal information from applications where the user is already logged in.

The browser must therefore solve three problems at the same time:

1. **Isolation:** content from one source must not freely access the DOM, storage, or network responses of another source.
2. **Controlled authorization:** certain cross-origin interactions still need to work, for example a frontend application calling an API or displaying images from a CDN.
3. **Limiting damage when content is abused:** malicious code injected into a page, unintentionally triggered requests, or UI embedded inside a spoofed page need to be blocked or have their scope of impact reduced.

Browser security is one part of web application security; it does not replace authentication, authorization, input validation, and server-side protections. The browser enforces certain safety rules on behalf of the user; the server must still decide **who is allowed to do what**.

### Parties and Trust Boundaries

```mermaid
flowchart LR
    U[User] --> B[Browser]
    B --> A[Web Application<br/>app.example.com]
    B --> P[API<br/>api.example.com]
    B --> T[Other Site<br/>other.example.net]
    A -. JavaScript calls API .-> P
    T -. Attempts to read data .-> A
    B --- G[Enforces SOP, cookie policy,<br/>CORS, CSP, frame policy]
```

In the diagram, the browser loads resources and sends requests to multiple servers, but the permission to **read returned data** is not by default the same as the permission to **send a request**. Distinguishing these two permissions is the key to understanding SOP, CORS, and CSRF.

## 2. Origin and Site: Two Concepts Not to Be Conflated

An **origin** is the triple **scheme + host + port**. For example, the origin of `https://app.example.com/account` is `https://app.example.com` (the default HTTPS port is 443). The `/account` path, query string, and fragment do not create a new origin.

A **site** is typically determined by the scheme together with the *registrable domain* (evaluated according to the Public Suffix List). Two different subdomains can be **same-site but cross-origin**. This distinction is especially important when understanding cookie `SameSite`.

Suppose the currently open page is `https://app.example.com/dashboard`:

| Address to compare | Same origin? | Same site? | Reason |
| --- | :---: | :---: | --- |
| `https://app.example.com/profile` | Yes | Yes | Only differs in path |
| `https://api.example.com/v1` | No | Yes | Different host; same scheme and `example.com` |
| `https://app.example.com:8443` | No | Yes | Different port |
| `http://app.example.com` | No | No | Different scheme; modern browsers use *schemeful same-site* |
| `https://other.example.net` | No | No | Different registrable domain |

Certain special cases such as `file:` URLs, sandboxed iframes, and documents with an *opaque origin* require separate rules; you should not infer them solely from the host string. In DevTools, you can inspect the origin of a regular document using `location.origin`.

### Which Boundary Is Data Bound To?

| Component | Rule to remember |
| --- | --- |
| Page / iframe DOM | SOP generally prohibits JavaScript from another origin from directly reading or manipulating the DOM; certain properties and navigation operations are allowed with restrictions |
| `localStorage`, `IndexedDB` | Fundamentally separated by origin; browsers may additionally apply storage partitioning by third-party context |
| Cookie | Sending scope is based on `Domain`, `Path`, `Secure`, `SameSite`, and browser policies; **not** identical to origin |
| HTTP response from `fetch()` / XHR | SOP prevents scripts from reading cross-origin responses unless permitted by a policy such as CORS |
| `postMessage()` | Enables intentional message exchange between windows/iframes; the receiver must verify `event.origin` and the data structure |

A cookie's `Path` is a rule for sending the cookie, **not a strong enough security boundary** between two applications on the same host. If clear isolation is needed, consider separating applications onto appropriate origins and configuring cookies carefully.

## 3. Same-Origin Policy: Blocking Cross-Boundary Read Access

**Same-Origin Policy (SOP)** is the foundational policy that prevents code from one origin from arbitrarily reading or modifying sensitive resources belonging to another origin. For example, a script from `https://evil.example.net` cannot simply retrieve the contents of an account page open at `https://bank.example.com` by accessing an iframe's DOM or reading a `fetch()` result without proper permission.

SOP does **not** mean the browser blocks all cross-origin activity:

- **Links, redirects, and many form requests** can be sent to another origin; whether the server accepts the action is a separate matter.
- **Images, stylesheets, scripts, and iframes** have cross-origin resource embedding mechanisms with different restrictions. Being able to embed a resource does not mean JavaScript can read all the data inside it; loading external scripts also introduces the risk of code execution within the embedding page.
- **Cross-origin `fetch()` / XHR** can issue requests, but JavaScript can only read the response if CORS checks and related policies succeed.

The following example runs inside the page `https://app.example.com`:

```js
// Same origin: normally does not require CORS.
const profile = await fetch('/api/profile');

// Cross origin: CORS must be evaluated if the script needs to read the response.
const reports = await fetch('https://api.example.com/reports');
```

When the second request fails due to CORS, that does not necessarily prove the API server never received the request. For simple requests, the server may have already received and processed it before the browser blocked JavaScript from reading the response.

## 4. CORS: A Controlled Exception for Reading Responses

**Cross-Origin Resource Sharing (CORS)** is an HTTP-header-based mechanism for a server to declare which origins are allowed to access a response from browser JavaScript. **The server states the policy; the browser enforces the policy.** CORS does not replace login, authorization, or CSRF checks.

For example, a frontend at `https://app.example.com` needs to read data from `https://api.example.com`. The API can return:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.com
Vary: Origin
Content-Type: application/json

{"orders": []}
```

`Access-Control-Allow-Origin` allows the specified origin to read the response; `Vary: Origin` helps caches distinguish response variants when the server dynamically selects an origin from an allowlist. Servers should not arbitrarily reflect the `Origin` value of every request and turn CORS into allowing everything.

### Simple Requests, Preflight, and Credentials

- Some requests belong to the **CORS-safelisted** group (often called *simple requests*) and can be sent directly. The browser still performs a CORS check before exposing the response to JavaScript.
- Requests that do not meet those conditions, such as a `POST` with `Content-Type: application/json` or a custom header, typically go through an **`OPTIONS` preflight** step to ask the server which methods and headers are allowed before sending the main request.
- When JavaScript needs to send cookies/HTTP credentials to a cross-origin API, `fetch()` usually must set `credentials: 'include'` and the server must return `Access-Control-Allow-Credentials: true` along with a **specific origin** in `Access-Control-Allow-Origin`. `*` must not be used for CORS responses with credentials.
- Cookies must still satisfy their own cookie policies (`Domain`, `SameSite`, `Secure`, browser tracking protections...). Allowing CORS to read a response **does not automatically grant permission to send cookies**.

```js
// Use only when the API intentionally supports cross-origin cookie authentication.
const response = await fetch('https://api.example.com/me', {
  credentials: 'include',
});
if (!response.ok) throw new Error(`HTTP ${response.status}`);
const user = await response.json();
```

A successful preflight does not authorize performing a sensitive operation: the API still needs authentication, authorization, and CSRF protection. Conversely, the absence of CORS does not protect an API against `curl`, server-side applications, or clients not bound by browser SOP.

### Flow Observed in Network

```mermaid
sequenceDiagram
    participant JS as JavaScript at app.example.com
    participant B as Browser
    participant API as api.example.com
    JS->>B: fetch(cross-origin URL)
    B->>API: GET /data + Origin: https://app.example.com
    API-->>B: 200 OK, body + CORS headers (if present)
    alt Origin is allowed
        B-->>JS: Allows reading response
    else Not allowed
        B-->>JS: Reports CORS error, does not expose body
    end
```

## 5. Common Vulnerabilities at Browser Boundaries

| Threat | What does the attacker exploit? | Example impact | Primary defenses |
| --- | --- | --- | --- |
| **XSS** (*Cross-Site Scripting*) | Untrusted data becomes executable code in the application's origin | Reading page content, acting on behalf of the user, stealing data accessible to scripts | Context-aware output encoding, safe DOM APIs, proper sanitization, CSP, Trusted Types |
| **CSRF** (*Cross-Site Request Forgery*) | The browser can automatically attach session cookies when sending requests | Forcing a logged-in user to perform unintended actions | CSRF tokens, `SameSite`, `Origin`/`Referer` checks, avoiding side effects via GET |
| **Clickjacking** | The real page is placed inside an iframe and overlaid with a deceptive UI | The user clicks a sensitive button without realizing it | CSP `frame-ancestors`, `X-Frame-Options` for compatibility |
| **Cross-origin leaks / boundary confusion** | Overly permissive CORS, cookie, or resource embedding configurations | Scripts on an untrusted website read information through the API | Origin allowlist, credential controls, origin separation, authorization checks |
| **Mixed content / insecure connections** | An HTTPS page loads HTTP content or transmits unprotected data | Content tampering, reduced connection trustworthiness | HTTPS, avoiding mixed content, HSTS where appropriate |

### 5.1. XSS: Input Data Becomes Executable Code

XSS can appear as *reflected* (immediately reflected in the response), *stored* (saved and replayed), or *DOM-based* (client-side data-handling flaws). The common factor is that **externally controlled data is placed into an execution context**.

```js
const query = new URLSearchParams(location.search).get('q') ?? '';

// Unsafe: string from URL is parsed as HTML.
document.querySelector('#search-term').innerHTML = query;

// Safe when the goal is only to display plain text.
document.querySelector('#search-term').textContent = query;
```

When it is necessary to display user-provided rich text/HTML, a **trusted HTML sanitizer** aligned with application policy must be used; manual character replacement or filtering a few tags is not enough. For templates, URLs, CSS, and HTML attributes, handling must match the **exact output context**. Do not pass untrusted data into `eval()`, `new Function()`, or similar sinks.

**Content Security Policy (CSP)** reduces the ability to execute unauthorized scripts and restricts where resources can be loaded from. Example of a strict starting policy:

```http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-<random-value-per-response>'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'
```

In a real system, the nonce value must be generated with sufficient randomness **for each response** and attached correspondingly to permitted inline script tags. Do not use the placeholder string above literally. CSP is a supplementary defense layer; the application must still fix the root cause of XSS. In practical rollouts, you can start with `Content-Security-Policy-Report-Only` and inspect reports before enabling enforcement.

**Trusted Types** is an additional mechanism that helps restrict passing arbitrary strings into certain dangerous DOM sinks, such as `innerHTML`. It can be configured using the CSP directives `require-trusted-types-for 'script'` and `trusted-types`; target browser support must be checked. Trusted Types does not sanitize data on its own and does not replace safe DOM APIs.

### 5.2. CSRF: Unwanted Requests Sent With a Logged-In Session

Suppose a user is logged into `https://bank.example.com`. A malicious page can try to make the browser send a request to the bank. If the session cookie is eligible to be sent by the browser and the server relies solely on the cookie to accept the action, the unintended request can succeed.

Defenses should be layered:

1. Use a session-bound **CSRF token** or an equivalently designed token mechanism for state-changing operations.
2. Set session cookies with `Secure`, `HttpOnly`, and `SameSite=Lax` or `SameSite=Strict` depending on product flows. Only use `SameSite=None; Secure` when there is a legitimate need for cross-site cookies.
3. Verify `Origin` (and `Referer` when appropriate), validate the HTTP method, and avoid using `GET` for data-modifying actions.
4. Always authenticate and authorize on the server. `SameSite` does not replace CSRF tokens in all cases, especially for interactions that are **same-site but cross-origin**.

Do not assume that **“CORS is enabled” means “CSRF is impossible”**. An HTML form or a simple request can still send a request; whether the browser prevents a script from reading the response is a separate issue from the server executing the action.

### 5.3. Clickjacking: Manipulating Actions via Iframes

An attacker can embed an application's page inside an iframe on a spoofed website and align a real button with deceptive content. The user thinks they are clicking the outer interface, while the actual action affects the logged-in application.

For sensitive pages that must not be embedded, the server should send:

```http
Content-Security-Policy: frame-ancestors 'none'
X-Frame-Options: DENY
```

`frame-ancestors` is the modern mechanism for specifying **which parent pages are allowed to embed** the document. If there is a legitimate embedding need, define an explicit allowlist; do not blindly block all iframes. `X-Frame-Options` supports older environments and has a more limited expressive scope. The `frame-ancestors` directive must be sent via an **HTTP response header**; it has no effect when placed inside a `<meta>` tag.

## 6. Cookies and Login Sessions: Data Accompanying Requests

Cookies are typically attached by the browser to HTTP requests when their attributes and applicable policies are satisfied. That is why cookies relate to **authentication**, **CSRF**, and site boundaries alike.

Example of a session cookie set for a specific host:

```http
Set-Cookie: __Host-session=opaque-session-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

- `Secure`: sent only over secure connections according to browser rules.
- `HttpOnly`: JavaScript cannot read the cookie via `document.cookie`; does **not** prevent an XSS script from submitting actions within the user's session.
- `SameSite`: controls certain cases of sending cookies in cross-site requests; **not** equivalent to origin checking.
- `__Host-` prefix: requires `Secure`, `Path=/`, and no `Domain` attribute, helping bind the cookie to the host that created it according to supporting browser rules.

Cookies are a medium for storing and transmitting a session identifier; deciding whether a request is valid must still be checked on the server side. With a token in `localStorage`, XSS can read that value directly; with an `HttpOnly` cookie, XSS can still act on the session within the page's context. Choosing a session mechanism requires evaluating the application's threat model.

## 7. Security Headers and Key Isolation Mechanisms

Servers send response headers to add safety barriers; the browser applies them per document or resource. The table below is a capability map, **not a single configuration to apply verbatim to every website**.

| Header / mechanism | Primary effect | Design notes |
| --- | --- | --- |
| `Content-Security-Policy` | Restricts script sources, resources, where the page may be embedded, and certain DOM behaviors | Tailor the policy to the application; avoid unnecessary `unsafe-inline`; view CSP as multiple distinct directive layers |
| `X-Content-Type-Options: nosniff` | Reduces the risk of the browser guessing the wrong MIME type in certain contexts | The server must still set the correct `Content-Type` |
| `Strict-Transport-Security` (HSTS) | Instructs the browser to return over HTTPS after receiving a valid policy | Configure only over HTTPS; verify every subdomain before enabling `includeSubDomains` |
| `Referrer-Policy` | Limits URL information sent in `Referer` | For example, `strict-origin-when-cross-origin` can suit many applications |
| `Permissions-Policy` | Controls access to features such as camera, microphone, and geolocation | Disable unused features; some policies still require coordinating with user permissions |
| `Cross-Origin-Opener-Policy` (COOP) | Manages relationships between top-level browsing contexts | Strict configurations can affect popup/login flows |
| `Cross-Origin-Embedder-Policy` (COEP) | Enforces requirements on cross-origin embedded resources | May require resources to be loaded with CORS or an appropriate CORP policy |
| `Cross-Origin-Resource-Policy` (CORP) | Allows a resource owner to restrict which cross-origin/cross-site contexts may embed the resource under certain load modes | Does not replace CORS when scripts need to read responses |

**Cross-origin isolation** is an enhanced protection state that typically requires coordinating COOP and COEP alongside related resource configurations. Certain sensitive web capabilities such as `SharedArrayBuffer` depend on this state. Do not turn on isolation headers just as a checklist exercise: determine product requirements and test popups, iframes, CDNs, and third parties before deploying.

**HTTPS** protects confidentiality and data integrity in transit to the appropriate endpoint; it does not fix XSS, CSRF, or authorization flaws. Browsers may block or upgrade certain HTTP content when the main page uses HTTPS (*mixed content*), but applications should proactively load all resources over HTTPS only.

## 8. Hands-On: Observing SOP and CORS Across Two Origins Yourself

This lab uses **Node.js** and two localhost ports, with no external libraries required. The goal is to prove: **a network request can reach the API while JavaScript is blocked from reading the response due to CORS**.

Create two files in a separate test directory (not the lesson directory):

**`app.mjs`** — page running at `http://localhost:3000`:

```js
import { createServer } from 'node:http';

createServer((req, res) => {
  res.setHeader('Content-Type', 'text/html; charset=utf-8');
  res.end(`<!doctype html>
    <html lang="vi"><meta charset="utf-8">
    <h1>Quan sát CORS</h1>
    <pre id="result">Đang gửi request...</pre>
    <script>
      fetch('http://localhost:3001/data')
        .then(r => r.json())
        .then(data => document.querySelector('#result').textContent = JSON.stringify(data))
        .catch(err => document.querySelector('#result').textContent = String(err));
    </script>
    </html>`);
}).listen(3000, () => console.log('App: http://localhost:3000'));
```

**`api.mjs`** — API at `http://localhost:3001`:

```js
import { createServer } from 'node:http';

const allowCors = false; // Try changing to true in round 2.

createServer((req, res) => {
  console.log('API received:', req.method, req.url, 'Origin:', req.headers.origin);
  if (req.url !== '/data') {
    res.writeHead(404).end('Not found');
    return;
  }

  if (allowCors) {
    res.setHeader('Access-Control-Allow-Origin', 'http://localhost:3000');
  }
  res.setHeader('Content-Type', 'application/json; charset=utf-8');
  res.end(JSON.stringify({ message: 'Response from origin 3001' }));
}).listen(3001, () => console.log('API: http://localhost:3001'));
```

**How to run and observe:**

1. In two separate terminals, run `node api.mjs` and `node app.mjs`.
2. Open `http://localhost:3000`; press **F12 → Network** and **Console**. The page will typically show `TypeError: Failed to fetch` (exact wording may vary by browser), and Console has a CORS message. The API terminal still logs `GET /data` and `Origin: http://localhost:3000`.
3. Stop the API, change `allowCors = true`, restart `node api.mjs`, and reload the page. Now JavaScript reads the JSON and displays the message.
4. In Network, compare **Request Headers → Origin** and **Response Headers → Access-Control-Allow-Origin** across the two runs. In Console, verify that `location.origin` of the page is `http://localhost:3000`.

The two addresses differ only by port, so they are **cross-origin**; this example has no session/cookies and does not require credentials. The `GET` request used here is a case that does not require a preflight. If you try a `POST` request with `Content-Type: application/json`, you will need to add handling for `OPTIONS`/`Access-Control-Allow-Methods`/`Access-Control-Allow-Headers` on the API to observe the preflight flow.

### What Should You Take Away?

- The API **received the request** even though JavaScript was blocked by CORS from reading the result.
- Changing only the **response header on the API** changes JavaScript's ability to read the response. Adding CORS on the frontend does not solve the issue on its own.
- The application being able to read JSON **does not prove** the user is authenticated or authorized to read that data; the API must check permissions independently.

When inspecting a real website, use **DevTools → Network, Application/Storage, Security, and Console** to inspect the request `Origin`, CORS headers, cookie attributes, CSP violations, and HTTPS connection. Record the URL, source origin, request method, response status, and relevant headers, because on-screen error messages alone are usually not enough to determine the root cause.

## 9. Misconceptions to Avoid

| Misconception | Correct understanding |
| --- | --- |
| “CORS protects an API from all unauthorized access.” | CORS primarily controls whether browser JavaScript can read responses. APIs always need authentication and authorization. |
| “A different subdomain is a different site.” | Different subdomains are usually different **origins**, but can still be **same-site**. |
| “SOP prevents sending requests to other websites.” | Many types of requests can still be sent; SOP restricts certain read accesses and interactions. |
| “`HttpOnly` cookies render XSS harmless.” | `HttpOnly` prevents scripts from reading the cookie directly; an XSS script can still perform actions within the session. |
| “`SameSite` completely replaces CSRF tokens.” | You must consider authentication flows, same-site cross-origin cases, and sensitive operations; layered defense is safer. |
| “CSP will automatically fix putting untrusted data into `innerHTML`.” | CSP helps reduce damage and makes exploitation harder; application code still needs safe APIs and context-aware output handling. |
| “Just enable every security header with the strictest values.” | Policies must fit embedding, popup, API, and external resource requirements, and be verified against actual behavior. |

## 10. Self-Check

**Question 1.** `https://store.example.com` calls `https://api.example.com`. Are the two addresses same-origin or same-site? Does CORS need to be considered?

**Answer:** Cross-origin (different host), same-site (same scheme and registrable domain `example.com`). When JavaScript needs to read responses from a cross-origin API, CORS must be considered.

**Question 2.** A form on an unfamiliar website successfully sent a request to an email-change endpoint, but the unfamiliar page could not read the response because of CORS. Is the endpoint safe?

**Answer:** You cannot conclude it is safe. The server may have already processed the request; you must verify authentication, authorization, CSRF tokens, cookies, and `Origin`.

**Question 3.** An application displays a search query string using `innerHTML`. What is the first measure to take?

**Answer:** If only plain text needs to be displayed, use `textContent` (or the template's context-aware escaping mechanism). CSP/Trusted Types can be added as supplements, but never use them as a substitute for fixing an unsafe DOM sink.

**Question 4.** A payment page must not be allowed to appear inside an iframe on external websites. Which configuration directly addresses this requirement?

**Answer:** Send the CSP response header `frame-ancestors 'none'` (optionally alongside `X-Frame-Options: DENY` to support older environments).

## References

- MDN — [Same-origin policy](https://developer.mozilla.org/en-US/docs/Web/Security/Same-origin_policy) and [Cross-Origin Resource Sharing (CORS)](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS).
- MDN — [Content Security Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/CSP), [Secure cookie configuration](https://developer.mozilla.org/en-US/docs/Web/Security/Practical_implementation_guides/Cookies), and [Cross-origin isolation](https://developer.mozilla.org/en-US/docs/Web/API/Window/crossOriginIsolated).
- OWASP Cheat Sheet Series — [Cross Site Scripting Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html), [Cross-Site Request Forgery Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Request_Forgery_Prevention_Cheat_Sheet.html), and [Clickjacking Defense](https://cheatsheetseries.owasp.org/cheatsheets/Clickjacking_Defense_Cheat_Sheet.html).
