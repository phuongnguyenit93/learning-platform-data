# Same-Site: Site Boundaries in Browser Security

> **Chapter:** Sites and Origins  
> **Topic:** Same-site  
> **Module:** `SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY` — analyzing security boundaries between the browser, origins, cookies, and web applications to understand the Same-Origin Policy, CORS, and isolation mechanisms; practicing XSS, CSRF, and clickjacking defense using CSP, Trusted Types, security headers, and verifying real-world behavior.

## Learning Objectives

After completing this lesson, you will be able to:

1. Define **site**, **schemeful site**, **same-site**, and **cross-site**, and distinguish them from **same-origin** and **cross-origin**.
2. Determine the site relationship between two URLs from their scheme, hostname, and **registrable domain** based on the Public Suffix List (PSL).
3. Analyze when a browser may send `SameSite=Strict`, `Lax`, or `None` cookies, including requests from iframes, `fetch`, and top-level navigations.
4. Explain why being same-site yet cross-origin still subjects requests to the **Same-Origin Policy** and **CORS**, and why `SameSite` does not replace **CSRF** protection.
5. Use Developer Tools and a localhost experiment to observe the difference between **same-origin**, **same-site/cross-origin**, and **cross-site** requests.

## 1. What Does Same-Site Mean?

In web security, a **site** is a relational scope between pages used by the browser across several mechanisms, especially `SameSite` cookies and `Sec-Fetch-Site` metadata. For HTTP(S) URLs, the standard modern concept is a **schemeful site**: the combination of **scheme** (`http` or `https`) and **registrable domain** (commonly called eTLD+1).

Two URLs are **same-site** when they share the same schemeful site; otherwise they are **cross-site**. This is a different boundary from origin:

- **Origin** consists of **scheme + hostname + port**: `https://shop.example.test:443`.
- **Site** for standard hostnames consists of **scheme + registrable domain**: `https://example.test`.
- Ports and subdomains do not alter the site if the scheme and registrable domain stay the same.
- Changing the scheme from `http` to `https` changes the **schemeful site**, even when the hostname is identical.

For example, a page at `https://shop.example.test` calling the API `https://api.example.test` is **same-site yet cross-origin**. The browser may treat that request as same-site for `SameSite` cookies, but JavaScript must still comply with **SOP/CORS** when reading the API response.

> **Core Definition:** *Same-site* describes a relationship between **sites**; *same-origin* describes a relationship between **origins**. Being same-site does **not** grant permission to read DOM or HTTP responses across origins.

## 2. How Browsers Determine a Site

### 2.1. Schemeful Site

For an HTTPS URL with a standard hostname, it can be visualized as:

```text
https://login.accounts.example.co.uk:8443/profile
│       │                           │
│       └─ Hostname                 └─ Port and path are not part of the site
└─ Scheme

Origin         = (https, login.accounts.example.co.uk, 8443)
Schemeful site = (https, example.co.uk)
```

A **registrable domain** is the label immediately preceding the public suffix plus the public suffix itself. Browsers identify public suffixes using the **Public Suffix List**, not simply by taking the last two hostname labels:

- For `www.example.com`: the public suffix is typically `com`, and the registrable domain is `example.com`.
- For `login.example.co.uk`: the public suffix is `co.uk`, and the registrable domain is `example.co.uk`.
- For platforms that lease subdomains under a public suffix recognized by the PSL—such as `a.github.io` and `b.github.io`—the two subdomains are treated as **two distinct registrable domains**, because `github.io` is a public suffix in the PSL.

Do **not** write security logic using `hostname.split('.').slice(-2)`. This breaks for `co.uk` and many PSL suffixes, and fails to handle IPs, localhost, or special public suffixes properly.

### 2.2. Localhost, IPs, and Opaque Origins

For addresses without a PSL registrable domain, such as `localhost` or IP addresses, the site algorithm applies the appropriate rules for that hostname. In a lab environment:

- `http://localhost:3000` and `http://localhost:4000`: **same-site**, **cross-origin** (different ports).
- `http://localhost:3000` and `http://127.0.0.1:4000`: **cross-site** (different hostnames/sites), even though both point to the local machine.
- `http://localhost:3000` and `https://localhost:3000`: **cross-site** due to different schemes, and also cross-origin.

Certain contexts such as `data:` documents, iframes sandboxed into opaque origins, or special schemes do not fit the standard HTTP(S) hostname model. In real-world analysis, you must consider how the browser computes **site for cookies** for the initiating context, rather than merely comparing two URL strings.

### 2.3. Origin vs. Site Comparison Table

Using `https://app.example.test` as the reference URL:

| Target URL | Same-origin? | Same-site? | Reason |
|---|---:|---:|---|
| `https://app.example.test/profile` | Yes | Yes | Same scheme, host, and port |
| `https://app.example.test:443` | Yes | Yes | Port 443 is the HTTPS default |
| `https://app.example.test:8443` | No | Yes | Different port; site does not depend on port |
| `https://api.example.test` | No | Yes | Different subdomain, but same registrable domain and scheme |
| `http://app.example.test` | No | No | Different scheme under schemeful site rules |
| `https://app.other.test` | No | No | Different registrable domain |
| `https://app.example.test.evil.test` | No | No | Host belongs to `evil.test`, not `example.test` |

What matters is not whether URLs appear to belong to the same brand or server, but the **origin/site computed by the browser**.

## 3. Three Scopes Frequently Conflated

```mermaid
flowchart TD
    R["Two URLs to compare"] --> O{"Are scheme, hostname, and port all equal?"}
    O -->|Yes| SO["Same-origin → also same-site for standard HTTP(S) URLs"]
    O -->|No| S{"Is the schemeful site identical?"}
    S -->|Yes| SS["Same-site, cross-origin"]
    S -->|No| CS["Cross-site, cross-origin"]
    SS --> A["SOP/CORS still apply; SameSite cookies evaluated by site"]
    CS --> B["SOP/CORS apply; SameSite cookies may face further restrictions"]
```

| Boundary | Core components | Typical mechanisms | What must not be inferred |
|---|---|---|---|
| **Origin** | Scheme + host + port | Same-Origin Policy, DOM isolation, CORS | A cross-origin request is not always cross-site |
| **Site** | Scheme + registrable domain (with exceptions by host type) | `SameSite` cookies, `Sec-Fetch-Site` | Same-site does not grant cross-origin DOM/API read access |
| **Cookie scope** | Domain/host-only, Path, Secure, and other attributes | Whether a cookie is sent to a URL | A cookie being same-site does not mean it is shared across all subdomains |

For example, a **host-only** cookie set by `shop.example.test` will not automatically be sent to `api.example.test` merely because the two URLs are same-site. Sending a cookie requires simultaneously satisfying **host/domain, path, scheme/`Secure`, expiration, SameSite, and browser policy** rules.

A cookie set with `Domain=example.test` can be sent to qualifying subdomains, but the Domain scope **does not** allow scripts on one subdomain to read the DOM of another subdomain. Nor should you use a broad Domain scope for sessions unnecessarily; `__Host-` cookies enforce binding to the host, requiring `Secure`, `Path=/`, and no `Domain`.

## 4. How Does Same-Site Affect Cookies?

### 4.1. Cookies Are Sent When Multiple Conditions Are Met

A server may return:

```http
Set-Cookie: __Host-session=<random-token>; Path=/; Secure; HttpOnly; SameSite=Lax
```

The browser only considers sending that cookie if the request meets scope and policy conditions. Specifically:

- `Secure` requires a channel the browser considers secure; `HttpOnly` prevents JavaScript from reading the cookie via `document.cookie`.
- `Path=/` applies the cookie across all paths on the host. Omitting `Domain` makes it **host-only**, so it is not automatically sent to sibling subdomains.
- `SameSite` restricts the **same-site/cross-site context condition** under which the cookie is attached to a request.

Thus, `SameSite` does **not** define which hosts own the cookie; likewise, `Domain`/host-only does **not** determine whether a request is in a same-site or cross-site context.

### 4.2. Strict, Lax, None

| Attribute | Same-site request matching cookie scope | Cross-site request from iframe/fetch | Cross-site top-level GET navigation |
|---|---|---|---|
| `SameSite=Strict` | May be sent | Not sent | Not sent |
| `SameSite=Lax` | May be sent | Usually not sent | Usually sent if it is a top-level navigation with a safe method |
| `SameSite=None; Secure` | May be sent | May be sent if the browser accepts third-party cookies | May be sent |

**Accurate interpretation:**

- **Strict**: the strongest restriction on cross-site requests. May cause users following a link from another website into your application not to carry their session cookie on the initial request.
- **Lax**: keeps the cookie on many same-site requests and **certain** cross-site top-level navigations using safe methods like GET. It does not mean every cross-site GET carries the cookie: `fetch`, images, and iframes are not top-level navigations.
- **None**: removes the SameSite restriction, but requires `Secure` and remains subject to browser third-party cookie blocking/partitioning. You cannot assume a `None` cookie will always be included.

When `SameSite` is **omitted**, many browsers apply a default close to `Lax`. Some browsers have a time-limited exception for newly created cookies when SameSite is left unspecified; do not design CSRF protection around this default. Explicitly declare the value suited to your product flows.

### 4.3. Request Context Determines Same-Site Status

It is not enough to say “URL A and B are on the same site” when analyzing a request. The browser also checks the **site for cookies** of the initiating context:

1. **Top-level document** (the main page in the tab) provides a site to compare against the request target.
2. **Nested iframes** may be treated as having a cross-site context if an ancestor belongs to a different site. An iframe on the same site as the resource it calls might not be treated like a same-site top-level page when nested beneath a cross-site page.
3. **Redirects**, navigations, request types, and HTTP methods can affect cookie eligibility. Do not look solely at the final URL or the `SameSite` attribute.
4. Browser-specific privacy policies may block or partition third-party cookies even when `SameSite=None`.

For instance, when `https://portal.other.test` embeds an iframe to `https://pay.example.test`, the iframe lives inside a document tree with a cross-site ancestor. Inspect the actual Network panel rather than assuming every request from the iframe to `https://api.example.test` is treated as same-site.

## 5. Practical Examples of Request Flows

Suppose a user is logged in at `https://account.example.test` and the server sets a host-only session cookie with `SameSite=Lax`.

| Scenario | Context site relationship | What to check |
|---|---|---|
| Code on `account.example.test` itself calls `/api/me` | Same-origin and same-site | Cookie may be sent if scope matches; no CORS needed |
| Code on `shop.example.test` submits a POST form to `account.example.test` | Same-site yet cross-origin | `SameSite=Lax` **does not automatically block it**; CSRF protection is needed |
| Code on `shop.example.test` calls `fetch('https://account.example.test/api')` | Same-site yet cross-origin | Cookie may qualify, but CORS and `credentials` still govern sending/reading data |
| Code on `evil.test` submits a POST form to `account.example.test` | Cross-site | Lax/Strict cookies are usually omitted; the server still needs CSRF protection |
| User clicks a GET link from `evil.test` to `account.example.test` | Cross-site top-level navigation | Lax cookies may typically accompany it, Strict will not; GET must not change state |
| `evil.test` embeds `account.example.test` in an iframe | Cross-site in an iframe | Lax/Strict cookies are usually omitted; the target page can forbid framing via CSP |

With `fetch`, the page must also set `credentials: 'include'` to send cookies to a **different origin**, even when same-site:

```js
// Script running at https://shop.example.test
const response = await fetch('https://account.example.test/api/profile', {
  credentials: 'include',
});
```

Then, for JavaScript to **read the response**, the API must permit the calling origin via credentialed CORS:

```http
Access-Control-Allow-Origin: https://shop.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
```

`Access-Control-Allow-Origin: *` does not allow the browser to read responses when credentials are included. CORS **does not alter** `SameSite` and does not widen cookie scope; conversely, `SameSite` does not grant CORS access.

## 6. Same-Site Does Not Mean Equal Trust

### 6.1. CSRF Risk from Sibling Subdomains

Suppose the core application runs at `https://bank.example.test`, while `https://marketing.example.test` lets partners upload unvetted content. Both share the schemeful site `https://example.test` yet are **cross-origin**.

If an attacker controls content on `marketing.example.test`, they can craft a form submitting a POST to `bank.example.test/transfer`:

```html
<!-- Example illustrating the CSRF mechanism in a learning environment. -->
<form action="https://bank.example.test/change-preference" method="POST">
  <input type="hidden" name="value" value="attacker-chosen">
  <button type="submit">Continue</button>
</form>
```

If the user is logged in to `bank.example.test`, the **bank's** cookie can still be attached by the browser, **even if the cookie has `SameSite=Strict`**, because the request originates from a same-site context. `HttpOnly` also does not prevent the browser from attaching cookies automatically.

That does not grant marketing scripts permission to read the bank's DOM, but it poses a risk to state-changing endpoints if the server lacks controls. Defenses:

1. Require a **CSRF token** bound to the session or a properly designed equivalent mechanism; apply it to every state-changing action using cookies.
2. Validate the request's `Origin` against allowed origins; consider `Referer` as a secondary signal and Fetch Metadata (`Sec-Fetch-Site`, `Sec-Fetch-Mode`, `Sec-Fetch-Dest`) as an additional layer.
3. Enforce authentication and authorization per operation; do not use GET for state changes; consider re-authentication for sensitive actions.
4. Separate untrusted content onto a distinct **site** when a stronger boundary is needed; avoid overly broad `Domain` cookies and guard against subdomain takeovers.

### 6.2. Why Checking Only `Sec-Fetch-Site: same-site` Is Insufficient

Modern browsers can send Fetch Metadata headers describing the request relationship:

```http
Sec-Fetch-Site: same-origin
```

Common values:

| `Sec-Fetch-Site` value | General meaning |
|---|---|
| `same-origin` | Request from a same-origin context |
| `same-site` | Request from a same-site but cross-origin context |
| `cross-site` | Request from a cross-site context |
| `none` | Certain user-initiated requests without a standard initiating site |

A policy blocking `cross-site` can mitigate many attacks, but it will **not block** same-site sources such as an untrusted sibling subdomain. For sensitive endpoints, evaluate whether to require `same-origin` or CSRF tokens and specific `Origin` validation.

Not all clients send Fetch Metadata; an HTTP client outside a browser can forge arbitrary headers. This header is a **browser-provided defense signal**, not proof of user authentication or authorization.

### 6.3. Same-Site vs. XSS and Clickjacking

- **XSS** occurs when untrusted script executes within the affected application's origin. SOP and SameSite do not prevent XSS code already running in that origin from accessing the DOM or sending requests with the active session. Use context-aware output encoding, a sanitizer when HTML is required, CSP, and Trusted Types at supported DOM sinks.
- **Clickjacking** involves framing a page to trick users into unintended actions. Even when the iframe is cross-origin and attacking scripts cannot read the inner DOM, the UI can still be abused. Use `Content-Security-Policy: frame-ancestors 'none'` or an explicit allowlist; `X-Frame-Options` serves as a compatibility layer.
- **CORS** controls whether scripts can read cross-origin responses. It does not grant sibling subdomains access to the main app's DOM, nor does it replace CSRF tokens.

## 7. How Same-Site Relates to Other Defense Layers

```mermaid
flowchart LR
    R["Request to application"] --> D["Cookie domain / path / Secure"]
    D --> S["SameSite + site for cookies"]
    S --> P["Browser cookie policy"]
    P --> B["Backend: authentication + authorization + CSRF"]
    R --> C["SOP / CORS if JavaScript needs to read response"]
    R --> F["CSP / sandbox / frame-ancestors when embedding documents"]
```

These layers answer **different** questions. The fact that a cookie was sent does not imply the server should accept the action; the fact that CORS denied JavaScript from reading a response does not ensure the server never received the request.

| Mechanism | Primary protection | Does not replace |
|---|---|---|
| Same-Origin Policy | DOM/JS isolation and origin-based resource access limits | SameSite cookies, CSRF tokens |
| CORS | JavaScript permission to read cross-origin HTTP responses | Authentication/authorization, CSRF |
| `SameSite` cookie | Restricts cookie sending based on same-site/cross-site context | Full CSRF protection, `Origin` validation |
| `HttpOnly` cookie | Prevents JavaScript from reading cookies directly | XSS prevention or session-backed requests |
| CSP / Trusted Types | Reduces XSS surface and dangerous DOM operations | Data sanitization and business-logic checks |
| CSP `frame-ancestors` | Restricts which pages can embed the application | SOP, authentication |
| COOP/COEP and site isolation | Adds window, resource, and process isolation boundaries | Cross-origin DOM access controls or CSRF protection |

## 8. Hands-On: Observing Same-Site vs. Cross-Origin

This experiment uses Node.js and two local HTTP servers. The two endpoints on port 4000 are:

- `http://localhost:4000`: **same-site**, **cross-origin** relative to the main page at `http://localhost:3000`.
- `http://127.0.0.1:4000`: **cross-site**, **cross-origin** relative to the main page, even though it is on the same machine.

We use a `SameSite=Strict` cookie and `Sec-Fetch-Site` for observation. For local HTTP testing, the cookie intentionally **omits `Secure`** so it works in the lab environment; **in real applications, always use HTTPS and session cookies with `Secure`**.

### 8.1. Create `same-site-lab.cjs`

```js
const http = require('node:http');

function html(res, body) {
  res.writeHead(200, {
    'Content-Type': 'text/html; charset=utf-8',
    'Cache-Control': 'no-store',
  });
  res.end(body);
}

const app = `<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>Same-site lab</title></head>
<body>
  <h1>Same-site is not same-origin</h1>
  <p>First set the cookie on both hosts using the links below.</p>
  <p>
    <a href="http://localhost:4000/set-cookie" target="_blank" rel="noopener">
      1. Set Strict cookie for localhost
    </a>
  </p>
  <p>
    <a href="http://127.0.0.1:4000/set-cookie" target="_blank" rel="noopener">
      2. Set Strict cookie for 127.0.0.1
    </a>
  </p>
  <button id="same">Call localhost:4000 (same-site)</button>
  <button id="cross">Call 127.0.0.1:4000 (cross-site)</button>
  <pre id="result"></pre>
  <p>Check the server logs and Network tab to see which cookie was sent.</p>
  <script>
    async function probe(url) {
      const result = document.querySelector('#result');
      result.textContent = 'Sending request to ' + url;
      try {
        // no-cors allows sending the test request, but the response is opaque:
        // scripts cannot read cross-origin API content.
        const response = await fetch(url, {
          mode: 'no-cors',
          credentials: 'include',
          cache: 'no-store',
        });
        result.textContent =
          'Probe request completed; response.type=' + response.type +
          '. Check the server logs.';
      } catch (error) {
        result.textContent = 'Request error: ' + error.message;
      }
    }
    document.querySelector('#same').onclick = () => {
      probe('http://localhost:4000/probe');
    };
    document.querySelector('#cross').onclick = () => {
      probe('http://127.0.0.1:4000/probe');
    };
  </script>
</body>
</html>`;

http.createServer((req, res) => {
  if (req.url === '/') return html(res, app);
  res.writeHead(404);
  res.end('Not found');
}).listen(3000, () => {
  console.log('App: http://localhost:3000');
});

http.createServer((req, res) => {
  if (req.url === '/set-cookie') {
    res.writeHead(200, {
      'Content-Type': 'text/plain; charset=utf-8',
      // Demo cookie for local HTTP; do not use this configuration in production.
      'Set-Cookie': 'lab_strict=1; Path=/; HttpOnly; SameSite=Strict',
    });
    return res.end('Strict cookie set for this host. Return to the app tab.');
  }
  if (req.url === '/probe') {
    const site = req.headers['sec-fetch-site'] || '(no header)';
    const hasCookie = /(?:^|;\s*)lab_strict=1(?:;|$)/.test(
      req.headers.cookie || ''
    );
    console.log(
      'Host:', req.headers.host,
      '| Sec-Fetch-Site:', site,
      '| Has Strict cookie:', hasCookie
    );
    res.writeHead(200, {
      'Content-Type': 'text/plain; charset=utf-8',
      'Cache-Control': 'no-store',
    });
    return res.end('Check server logs');
  }
  res.writeHead(404);
  res.end('Not found');
}).listen(4000, () => {
  console.log('API: http://localhost:4000 and http://127.0.0.1:4000');
});
```

Run:

```sh
node same-site-lab.cjs
```

### 8.2. Browser Steps

1. Open `http://localhost:3000`. Click both **Set Strict cookie** links in turn; each link opens a top-level tab at the corresponding target host. Once you see the success message, return to the app tab. Make sure there are no leftover cookies of the same name; you can use a dedicated test profile or clear lab cookies in DevTools.
2. Open **Developer Tools → Network**, keep the Console tab visible, and watch the Node.js terminal.
3. Click **Call localhost:4000 (same-site)**. Observe the request from localhost port 3000 to port 4000; it is cross-origin yet same-site.
4. Click **Call 127.0.0.1:4000 (cross-site)**. The target uses a different hostname; the request is cross-site relative to the application.
5. Compare the `Sec-Fetch-Site` header on the requests and the `Has Strict cookie` result printed by the API. The key evidence to record is in the **server logs**, because `fetch(..., { mode: 'no-cors' })` does not allow JavaScript to read the response body.

| Call from `http://localhost:3000` | Relationship | Typical `Sec-Fetch-Site` | Strict cookie under normal conditions |
|---|---|---|---|
| `http://localhost:4000/probe` | Same-site, cross-origin | `same-site` | Yes, if the cookie for localhost was set |
| `http://127.0.0.1:4000/probe` | Cross-site, cross-origin | `cross-site` | No, even if the cookie for 127.0.0.1 was set |

Browsers may apply additional privacy restrictions or network policies. If results differ from expectations, verify that the cookie was stored under the **correct host**, whether the request reached the server, the Cookies/Blocked Reason details in DevTools, and whether `Sec-Fetch-Site` is supported by the browser. Do not rely solely on the message shown in the app UI.

**Key takeaway:** Being same-site does not turn two ports into one origin. With `no-cors`, the response seen by JavaScript remains **opaque**. Even so, the same-site request can carry the `Strict` cookie while the cross-site request normally does not. These are **two independent policy layers**.

### 8.3. Extension Exercises

1. Predict what happens if the demo cookie is changed from `SameSite=Strict` to `SameSite=Lax`. In the cross-site `fetch` experiment, the Lax cookie is typically still **not** sent; then try a cross-site top-level GET navigation to compare.
2. Add a `/probe` route on port 3000 and call it via `fetch('/probe')`. Predict `Sec-Fetch-Site` for this **same-origin** request.
3. Try submitting a `POST` via an HTML form from `http://localhost:3000` to `http://localhost:4000/probe` (after adding the corresponding route handler) and observe whether localhost's Strict cookie is attached. Explain why **SameSite does not protect against same-site CSRF**.
4. Move the main page URL to another host and re-evaluate the site for cookies; verify via Network rather than looking only at the API's hostname.

## 9. Practical SameSite Troubleshooting Methodology

When an application completes login but requests lack cookies, or when an iframe/OAuth flow hits session errors:

1. **Identify the top-level site and request context.** Are there any cross-site iframes or cross-site ancestors? Is the request a `fetch`, form, image, or top-level navigation?
2. **Compute origin and schemeful site separately.** Record scheme, hostname, port, and registrable domain; check the PSL when `co.uk` or hosting-platform public suffixes are involved.
3. **Check cookie scope first.** Host-only or `Domain`? Does `Path` match? Has the cookie expired? Are there `Secure`, `HttpOnly`, prefix names, or special partition keys?
4. **Check `SameSite` and third-party cookie policies.** `Strict`/`Lax` are generally not sent on cross-site subresources/fetches; `None; Secure` can still be blocked.
5. **Check `fetch credentials` and CORS.** Same-site yet cross-origin still requires `credentials: 'include'` if a script intentionally wants to send cookies via `fetch`; reading credentialed responses requires appropriate CORS configuration.
6. **Inspect DevTools and server logs.** Compare request `Origin`, `Sec-Fetch-Site`, `Cookie`, cookie block reasons, any preflight, and actual responses.
7. **Evaluate server security.** A request carrying a valid cookie may still be CSRF; the server must enforce token/`Origin` checks, authentication, and authorization properly.

### Misconceptions to Avoid

| Misconception | Correct understanding |
|---|---|
| “Same-site means sharing a hostname.” | Subdomains and ports may differ and still be same-site |
| “Just take the last two domain labels.” | Must use PSL/registrable domain; `example.co.uk` is a classic example |
| “Same-site means same-origin, no CORS needed.” | Same-site cross-origin requests are still subject to SOP/CORS |
| “`SameSite=Strict` makes the app immune to CSRF.” | Requests from same-site sibling subdomains can still carry cookies |
| “Cookies from `app.example.test` are automatically sent to `api.example.test`.” | Must match host-only/Domain and other attributes |
| “`SameSite=None` guarantees third-party cookies are sent.” | Browsers may block or partition third-party cookies |
| “`Lax` is sent with every cross-site GET.” | Mainly for certain safe **top-level navigations**; not sent by default in `fetch`/iframes |
| “CORS blocks all CSRF.” | CORS controls script response reading, not whether requests can be sent |
| “`Sec-Fetch-Site` is trustworthy client proof.” | It is browser defense metadata, not authentication |

## 10. Self-Check Questions

**Question 1.** Are `https://login.example.co.uk` and `https://shop.example.co.uk:8443` same-origin or same-site?  
**Answer:** Same-site because they share the scheme and registrable domain `example.co.uk`, but cross-origin because their hostnames and ports differ.

**Question 2.** Why should `https://a.github.io` and `https://b.github.io` not be assumed to be the same site?  
**Answer:** `github.io` can act as a public suffix under the PSL; the registrable domains of the two hostnames are different.

**Question 3.** Does a `fetch` from `https://app.example.test` to `https://api.example.test` require CORS for JavaScript to read the response?  
**Answer:** Yes, because they are cross-origin even though same-site. Sending cookies cross-origin also requires considering `credentials`, cookie scope, and browser policies.

**Question 4.** Is a `SameSite=Lax` cookie sent when a user clicks a GET link from `https://news.other.test` to `https://account.example.test`?  
**Answer:** Usually yes, provided it is a safe top-level navigation and the cookie satisfies scope, Secure, and browser policy conditions.

**Question 5.** Can `https://marketing.example.test` trigger CSRF against `https://account.example.test` even with a `SameSite=Strict` session cookie?  
**Answer:** Possibly yes, because they are same-site despite being cross-origin. The server needs CSRF tokens/Origin checks along with authentication and authorization.

**Question 6.** Why might an iframe hosted at `https://pay.example.test` encounter cross-site cookie behavior even when its request goes to `https://api.example.test`?  
**Answer:** If the iframe is embedded inside a document tree with a cross-site ancestor, the iframe's site for cookies may carry a cross-site context; you must not compare only the final two hostnames.

**Question 7.** Should cookie issues be fixed by setting `Access-Control-Allow-Origin: *` and `SameSite=None` on all endpoints?  
**Answer:** No. You must accurately determine context, cookie scope, and access needs. Wildcard CORS is invalid for credentialed responses; `SameSite=None` expands the cross-site surface and remains subject to browser policies.

## Summary

**Same-site** is a relationship between URLs based on **schemeful site** (typically scheme + registrable domain determined via the PSL), distinct from **same-origin**, which is based on scheme + hostname + port. Browsers use the site boundary to evaluate `SameSite` cookies and Fetch Metadata, while SOP/CORS continue to apply independently whenever JavaScript accesses cross-origin data. In security design, site, origin, cookie scope, and request context must be treated as distinct conditions, alongside server-side **CSRF protection, authentication, and authorization**, plus CSP, Trusted Types, and security headers in the browser.
