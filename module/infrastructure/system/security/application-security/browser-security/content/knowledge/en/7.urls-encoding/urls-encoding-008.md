# URL leakage: how can sensitive data leak through web addresses?

URLs are often thought of merely as strings for locating resources. In practice, a URL passes through many components: the address bar, browser history, HTTP headers, reverse proxies, application servers, logging systems, analytics tools, and sometimes third-party websites. If you place passwords, session IDs, access tokens, or personal information in a URL, that data can end up in places developers never intended.

**URL leakage** is the situation where sensitive information is exposed because it was placed in a URL or disclosed during navigation, resource loading, logging, and link sharing. HTTPS protects data in transit, yet it does not erase URLs from browser history, endpoint logs, or the application's own observability systems.

This lesson belongs to the **URLs and Encoding** chapter within `SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY`: analyzing security boundaries between browsers, origins, cookies, and web applications; understanding SOP, CORS, and isolation mechanisms; and practicing XSS, CSRF, and clickjacking defense using CSP, Trusted Types, security headers, and verifying real-world behavior. The focus here is identifying where URLs can leak, understanding exactly which parts are sent over HTTP, and designing safe data handling.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish URL components: scheme, authority, hostname, port, path, query, and fragment.
2. Explain which parts are sent to the server in requests and which are processed only in the browser.
3. Identify common leakage channels: `Referer`, browser history, access logs, analytics, redirects, third-party resources, and copy/paste.
4. Understand why percent-encoding or Base64 does not encrypt secrets.
5. Choose appropriate `Referrer-Policy`, `Cache-Control`, cookies, and logging practices.
6. Safely handle password reset flows, OAuth/OIDC logins, and URLs with sensitive parameters.
7. Verify URL leakage using DevTools, HTTP headers, and test-environment logs.

## 2. URL structure and data boundaries

An HTTP(S) URL can take the form:

```text
https://user:password@app.example.com:8443/orders/42?view=full&token=demo#details
└─┬─┘   └──────┬──────┘ └──────┬──────┘ └┬─┘ └───────┬───────┘ └──┬──┘ └───┬──┘
scheme       userinfo        hostname   port        path          query  fragment
```

In modern applications, `userinfo` should not be used to pass credentials. The example above intentionally includes `token=demo` to illustrate where sensitive data can be recorded.

| Component | Example | Role and exposure potential |
| --- | --- | --- |
| Scheme | `https` | Specifies protocol. HTTPS encrypts HTTP content in transit up to the TLS termination point. |
| Userinfo | `user:password@` | Legacy URL syntax; do not use to pass usernames/passwords. Can be logged or handled inconsistently. |
| Hostname | `app.example.com` | Identifies target server; hostname can normally be observed by network infrastructure, DNS, and connection endpoints. |
| Port | `8443` | Identifies connection port. |
| Path | `/orders/42` | Sent in the request target to the server; often appears in access logs, tracing, and analytics. |
| Query | `?view=full&token=demo` | Sent in the request target; frequently logged along with the URL. High-risk location if holding secrets. |
| Fragment | `#details` | Not sent in HTTP requests; processed by the browser and page-side JavaScript. Can still appear in history, clipboard, and client code. |

### Which part actually travels over HTTP?

When the browser loads:

```text
https://app.example.com/orders/42?view=full&token=demo#details
```

the corresponding HTTP request essentially contains the path and query:

```http
GET /orders/42?view=full&token=demo HTTP/1.1
Host: app.example.com
```

The fragment `#details` **is not sent to the server in a normal request target**. The server does not receive the fragment via the HTTP request. The browser may use the fragment to scroll to an element or provide state to a client-side application.

However, "not sent in an HTTP request" does not mean "secret is safe." The fragment can still be read via `location.hash`, stored in browser history, copied to the clipboard, or read by third-party JavaScript running on the page. Never place access tokens, session IDs, or sensitive authentication data in the fragment.

### What does HTTPS protect?

HTTPS encrypts the HTTP path, query, headers, and body in transit between the browser and the TLS termination endpoint. Passive observers on the network generally cannot read the path/query as with plain HTTP. However, URL data remains visible or processed at:

- The user's browser: address bar, history, bookmarks, history sync, and extensions with appropriate permissions.
- The destination server and TLS termination points: reverse proxies, CDNs, WAFs, load balancers, service meshes, or gateways.
- The application and operational systems: access logs, error logs, APM, tracing, analytics, and error reporting.
- Places where users or applications actively share URLs: email, chat, tickets, screenshots, and the clipboard.

Therefore, **HTTPS is mandatory to protect data in transit, but it is not a complete defense against URL leakage**. You cannot conclude a URL is safe simply because it begins with `https://`.

## 3. Common URL leakage channels

### 3.1. The `Referer` header

When a browser navigates or loads a resource, it may send the `Referer` header to inform the target server of the source page. For example, a user is on:

```text
https://app.example.com/reset/confirm?email=user%40example.com&token=RESET-DEMO
```

and that page loads an image from:

```html
<img src="https://images.partner.example/banner.png" alt="Banner">
```

If the referrer policy permits sending the full URL in that context, the external image server can receive the source page URL via the `Referer` header. Thus, the email and reset token in the query can be disclosed even though the image request URL itself does not contain those values.

`Referer` has a historical misspelling missing the second "r"; the standard header name is `Referer`. The `Referrer-Policy` header governs how much information is sent:

| Policy | Same-origin | Cross-origin | HTTPS to HTTP |
| --- | --- | --- | --- |
| `no-referrer` | Not sent | Not sent | Not sent |
| `same-origin` | Sends source URL | Not sent | Not sent |
| `origin` | Sends origin only | Sends origin only | Sends origin only; note this does not stop all downgrades |
| `strict-origin` | Sends origin only | Sends origin only | Not sent on HTTPS-to-HTTP downgrade |
| `origin-when-cross-origin` | Sends full URL | Sends origin only | Follows origin rules; not the strictest choice for downgrades |
| `strict-origin-when-cross-origin` | Sends full URL | Sends origin only | Not sent |
| `unsafe-url` | Sends full URL | Sends full URL | May send full URL; never use on sensitive pages |

`strict-origin-when-cross-origin` is a common modern browser default, but applications should declare an explicit policy. For pages handling sensitive data, you can use `no-referrer` to avoid sending source page details to any destination:

```http
Referrer-Policy: no-referrer
```

If a page needs limited referrer info for measurement, a common choice is:

```http
Referrer-Policy: strict-origin-when-cross-origin
```

The policy can be set via an HTTP response header. The `referrerpolicy` attribute on links or resources can also refine behavior at the element level:

```html
<a href="https://partner.example.net/help"
   referrerpolicy="no-referrer"
   rel="noopener noreferrer">
  Open partner support page
</a>
```

`rel="noreferrer"` on a link also instructs the browser not to send a referrer and implies `noopener` behavior in modern browsers. Do not rely on `Referer` as proof of user authentication: headers can be stripped and do not replace authorization mechanisms.

### 3.2. Access logs and infrastructure systems

Many access log configurations record the request line or full URL:

```text
GET /reset/confirm?email=user%40example.com&token=RESET-DEMO HTTP/1.1
```

Even when a page does not send a referrer externally, the URL can still end up in:

- CDN, reverse proxy, WAF, and load balancer logs.
- Web server and framework logs.
- APM, distributed tracing, error reporting, and monitoring systems.
- API gateway logs, traffic analysis systems, and request replay tools.

Risk increases when logs are replicated across multiple workspaces, retained too long, accessible to many people, or shipped to third-party vendors.

**Measures:** do not put secrets in URLs; configure redaction at each logging layer; strip or mask sensitive query parameters; restrict log access and retention; do not capture full request bodies/URLs without a clear need. Masking only in application logs while letting the CDN/WAF log the raw URL still leaves a leak.

### 3.3. Browser history, bookmarks, and browser sync

Top-level navigation URLs are normally recorded in history. Users can:

- Reopen URLs from history or autocomplete.
- Bookmark URLs whose queries contain sensitive data.
- Sync history to other devices or browser profiles.
- Share URLs via clipboard, email, or chat.
- Take screenshots showing the address bar or URL contents.

Even a short-lived token can still be abused during its validity window if exposed through history or sharing. Design tokens to be single-use, short-lived, and bound to the specific user/transaction; ideally, avoid placing session tokens or long-lived access tokens in URLs altogether.

### 3.4. Analytics, pixels, and third-party scripts

Sensitive pages may load analytics scripts, ads, chat widgets, images, fonts, or third-party pixels. These components can often receive:

- The page URL via `document.location` if a script runs directly in the page.
- The referrer via resource-load requests, depending on policy.
- Event data that the application actively passes to analytics.
- User or transaction details if client code sends them accidentally.

A third-party script embedded directly via `<script src="...">` normally executes in the embedding document's environment and can read the page URL, DOM, and data accessible to same-origin JavaScript. Loading a script file from a different hostname **does not automatically sandbox it**.

Measures include minimizing third-party scripts on authentication/payment pages, auditing data sent to analytics, keeping tokens out of event payloads, using CSP to restrict script/connect/image sources, and considering isolating untrusted widgets in sandboxed iframes. CSP reduces exfiltration surfaces, but cannot fix secrets already placed in the URL or prevent legitimate scripts that already have permission to read the page.

### 3.5. Redirects and navigation chains

A redirect endpoint may forward parameters:

```text
/continue?next=https%3A%2F%2Fpartner.example.net%2Fcallback%3Fcode%3DDEMO
```

The initial URL can be logged before the redirect. The destination URL in the `Location` header can also contain sensitive information and appear in logs or history. After the redirect, subsequent requests may generate additional `Referer` headers per browser policy.

Do not place secrets inside `next`, `returnUrl`, `redirect`, `continue` parameters, or callback URLs. Validate redirect targets on the server using an exact allowlist; never reflect arbitrary URLs. For data passed between two services, use a random, single-use transaction code and exchange it over an authenticated backend channel when the architecture permits.

## 4. Query, path, and fragment: no URL location is a secret vault

| Location | Sent to server on page load? | Where can it appear? | Recommendation |
| --- | --- | --- | --- |
| Path | Yes | Requests, access logs, tracing, history, referrer | Do not embed PII or tokens; use non-identifying resource IDs where appropriate. |
| Query | Yes | Requests, logs, analytics, history, referrer, redirects | Must not contain passwords, session IDs, access tokens, or long-lived reset tokens. |
| Fragment | Not sent in normal HTTP requests | Browser history, clipboard, JavaScript, client analytics | Do not use to store secrets; avoid tokens in fragments. |
| Userinfo | Should not be used | Displayed URLs, parsers, logs, and URL tooling | Never embed username/password in URLs. |

Paths can also leak data. For example, `/users/lan.nguyen/private-records` can disclose a username or record type right in the logs. Even if response content is protected by authorization, path metadata can still reveal information.

### Fragments do not travel over HTTP, yet still carry risk

Example:

```text
https://app.example.com/callback#access_token=DEMO-TOKEN
```

The browser does not send `#access_token=...` in the request loading the callback, and fragments are typically excluded from `Referer`. However, JavaScript on the page can read it:

```js
const fragment = new URLSearchParams(location.hash.slice(1));
const token = fragment.get('access_token');
```

If the callback page has XSS or loads untrusted third-party scripts, the token can be stolen. Tokens in fragments can also persist in browser history and be copied. This is a major reason to avoid OAuth Implicit Flow in new applications and prefer Authorization Code Flow with PKCE per current protocol guidance.

## 5. URL encoding is not secret encryption

Percent-encoding represents a value's bytes in `%HH` form so data can appear safely inside a URL component. Example:

```text
email=user+demo%40example.com
search=red%20shoes
```

`%40` represents `@`, and `%20` represents a space in percent-encoded form. This representation **has no secret key**, does not make data hard to recover, and provides no confidentiality.

Base64 is also not encryption:

```js
const original = 'reset-token-demo';
const encoded = btoa(original);

console.log(encoded);        // Can be decoded immediately.
console.log(atob(encoded));  // reset-token-demo
```

Never use percent-encoding, Base64, URL-safe Base64, or character substitution to "hide" tokens or passwords. Anyone who can read the URL can decode or convert the data.

### Use the URL API instead of string concatenation

When constructing URLs from input data, use standard parsers and APIs:

```js
const url = new URL('https://app.example.com/search');
url.searchParams.set('q', 'áo sơ mi xanh');
url.searchParams.set('page', '2');

console.log(url.href);
// https://app.example.com/search?q=%C3%A1o+s%C6%A1+mi+xanh&page=2
```

`URLSearchParams` handles encoding query values according to the appropriate rules. This prevents delimiter bugs, yet **does not make queries secret** and does not replace validating target URLs. When receiving user-controlled URLs, parse with `new URL()`, checking protocol, hostname, port, and permitted components.

Do not decode a value multiple times. Double decoding can change the meaning of delimiters or strings already filtered by an earlier layer. A proper pipeline must standardize the number of parse/decode steps across proxy, framework, and application; validation must run on the value normalized for that context.

### Context-aware encoding is still necessary

URL encoding does not replace HTML escaping or JavaScript escaping. For example, when placing a URL into an HTML attribute:

```js
const link = document.createElement('a');
link.textContent = 'Open document';
link.href = validatedUrl.href;
document.querySelector('#links').append(link);
```

Validate protocol and origin if the URL can come from users. Never inject arbitrary URLs with `innerHTML`, and disallow executable schemes such as `javascript:`. Trusted Types/CSP can add protection for DOM sinks, but do not turn a dangerous URL into a valid one.

## 6. GET, POST, and where data is stored

Forms using GET typically place fields into the query string:

```html
<form action="/search" method="get">
  <input name="q" value="browser security">
  <button type="submit">Search</button>
</form>
```

This is a suitable choice for queries meant to be bookmarked or shared, provided the data is not sensitive. Never use GET to submit passwords, reset tokens, or perform state changes.

POST forms send fields in the request body:

```html
<form action="/account/email" method="post">
  <input type="email" name="email">
  <input type="hidden" name="csrf_token" value="DEMO-CSRF-TOKEN">
  <button type="submit">Update email</button>
</form>
```

POST keeps data out of the URL, browser address bar, query-based history, and `Referer` in the way GET exposes it. However, **POST does not encrypt data on its own and does not guarantee the body will not be logged**. HTTPS remains mandatory; proxies/APMs may be configured to capture bodies; applications must protect logs and prevent CSRF. Do not use POST as an excuse to log passwords or tokens.

For APIs, sensitive data is normally transmitted in the body over HTTPS and authenticated via secure session cookies or header tokens according to the appropriate architecture. Never embed bearer tokens in queries for convenience when calling APIs or creating links.

## 7. Special flows: password reset and OAuth/OIDC

### 7.1. Password reset

A reset link typically looks like:

```text
https://app.example.com/reset?token=ONE-TIME-RESET-TOKEN
```

This is a bearer secret: anyone holding a valid token may be able to perform the reset action. If the token appears in history, referrer, analytics, or logs, the account can be compromised.

Safer design:

1. Use a sufficiently strong random, single-use, short-lived token bound to the exact account and purpose.
2. Store a hash of the token on the server if the architecture permits; never store plaintext tokens in logs.
3. Set `Referrer-Policy: no-referrer` and `Cache-Control: no-store` on reset page responses, and avoid loading third-party analytics/scripts.
4. After verifying the token on the server, establish a continuation flow using a short-lived session/nonce; use `history.replaceState()` to strip the parameter from the displayed URL once processed where appropriate.
5. Upon completion or expiration, invalidate the token; log the event using a non-sensitive correlation ID.

`history.replaceState()` only updates the displayed URL in the current history entry. It **cannot erase** the request already sent to the server, proxy/CDN logs, previously synced history, or data already collected by analytics. Therefore, leakage must be prevented from the outset in token and logging design.

### 7.2. OAuth 2.0 and OpenID Connect

Modern login flows typically use Authorization Code Flow with PKCE. The browser navigates to the authorization endpoint, then returns to `redirect_uri` with a short-lived authorization code and `state`. The code must be exchanged on the backend per the protocol and is not a long-lived access token.

Key principles:

- Register and match `redirect_uri` strictly; prevent open redirects on callbacks.
- Use `state` bound to the transaction and verify it when the callback returns.
- Use PKCE to bind the authorization code to the client that initiated the transaction.
- With OpenID Connect, validate `nonce` and ID token signature/issuer/audience/expiry per the flow.
- The authorization code is sensitive data: do not log the raw callback URL into logs/analytics; exchange the code immediately on the backend and avoid loading third-party resources before processing the callback.
- After processing, direct the user to a clean URL; clear code/state from the address bar via a server redirect or `history.replaceState()` when appropriate.

Do not use long-lived access tokens in queries or fragments. Having a code in the callback URL is a property of the Authorization Code Flow, so you must minimize its lifetime and every surface that records the code rather than assuming HTTPS automatically prevents endpoint leakage.

## 8. Layered defense measures

### 8.1. Minimize sensitive data in URLs

This is the highest-priority control:

- Never put passwords, session IDs, API keys, access tokens, long-lived reset tokens, or unnecessary personal data in queries/paths/fragments.
- Use random, short-lived, narrowly scoped reference IDs instead of embedding real information.
- Prefer session cookies with `Secure`, `HttpOnly`, and appropriate `SameSite` flags, or authentication headers for APIs.
- For non-sensitive search forms and filters, GET/query remains appropriate so URLs can be bookmarked and shared.
- Never treat URL encoding as a way to protect secrets.

### 8.2. Restrict the referrer

Site-wide policy:

```http
Referrer-Policy: strict-origin-when-cross-origin
```

Pages processing sensitive data:

```http
Referrer-Policy: no-referrer
```

Per-link policy:

```html
<a href="https://external.example.net/"
   rel="noopener noreferrer">
  Open external page
</a>
```

Choose the policy based on the source page's data and integration needs. `no-referrer` reduces source URL leakage, but does not prevent users from copying the URL, browser history, server logs, or same-origin scripts reading `location.href`.

### 8.3. Control caching

Responses containing personal data or sensitive authentication results should generally use:

```http
Cache-Control: no-store
```

`no-store` instructs compliant caches not to store the response; it does not delete browser history, logs, or copies created by the application itself. `no-cache` means something different: the response may be stored, but must be revalidated before reuse. Do not confuse the two directives.

Set cache policies on the appropriate endpoints and test both browser caches and CDNs/reverse proxies. For URLs with sensitive queries, configure cache keys and log redaction to avoid storing/copying queries into shared systems.

### 8.4. Protect logs and telemetry

- Redact parameters such as `token`, `code`, `secret`, `password`, and `email` at gateways, web servers, app logs, APM, and analytics.
- Better yet, avoid logging full query strings unnecessarily; log route templates and correlation IDs instead.
- Do not capture request bodies containing passwords, tokens, or credentials in replay/tracing systems.
- Restrict log access, retention, exports, and sharing with vendors.
- Add automated tests verifying that dummy tokens in URLs never appear in logs at any layer.

Do not filter only by known parameter names. Secrets can reside in paths, nested URLs, redirect targets, or encoded parameters. Establish data policies and redaction mechanisms at centralized ingestion points.

### 8.5. Restrict third-party scripts and connections

CSP can restrict script, image, form, and network connection sources:

```http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-{RANDOM_PER_RESPONSE}'; img-src 'self'; connect-src 'self'; form-action 'self'; object-src 'none'; base-uri 'none'
Referrer-Policy: no-referrer
Cache-Control: no-store
```

This is an illustrative configuration for a sensitive page. Nonces must be random, unpredictable, and fresh for every response; required sources must be added selectively. `img-src` and `connect-src` restrict certain outbound channels, yet cannot prevent a legitimate same-origin script from reading the URL and sending it to a permitted endpoint. CSP is a mitigation layer, not a replacement for keeping secrets out of URLs.

Trusted Types can reduce risk when URL data enters DOM sinks like `innerHTML`. However, it does not hide query strings from history or logs. XSS defense and URL leakage are related, yet are two separate problems requiring distinct controls.

### 8.6. Strip parameters from the URL after processing

If an application must receive a single-use code in a URL, after the server/client has handled it properly, you can update the displayed URL:

```js
const cleanUrl = new URL(location.href);
cleanUrl.searchParams.delete('code');
cleanUrl.searchParams.delete('state');
history.replaceState(null, '', cleanUrl.pathname + cleanUrl.search + cleanUrl.hash);
```

Only do this **after** validating and completing the step that needs the parameter. Never strip `state` before verifying the callback. This reduces the chance of users copying the URL and reduces exposure in subsequent page operations, though the server already received the first request and earlier logs may still retain the old URL.

## 9. Hands-on: observing URLs and referrers in DevTools

The experiment below uses dummy data—never real accounts or tokens. It can be conducted across two origins you control, for example:

```text
Source page: https://app.example.test/
Target page: https://partner.example.test/observe
```

Both hostnames must point to your test environment with valid certificates. If you do not have such an environment, use two private test sites you are authorized to control; never send sensitive data to public websites.

### 9.1. Inspect request target and fragment

Open Console on the source page and run:

```js
const sample = new URL(
  'https://app.example.test/report?id=42&token=DEMO#section-2'
);

console.log(sample.pathname);
console.log(sample.search);
console.log(sample.hash);
console.log(sample.origin);
```

Open the Network tab, load a similar URL, and select the document request. Inspect **Request URL** and request headers. Path/query appear in the request URL; the fragment is not sent in the HTTP request. In the source page's Console, `location.hash` can still read the fragment.

### 9.2. Compare referrer policies

On the source page, create three test links:

```html
<a href="https://partner.example.test/observe">Default policy</a>
<a href="https://partner.example.test/observe"
   referrerpolicy="strict-origin-when-cross-origin">
  Strict origin when cross-origin
</a>
<a href="https://partner.example.test/observe"
   referrerpolicy="no-referrer">
  No referrer
</a>
```

Open each link and inspect the `Referer` header on the target document request in Network (or test server logs). Expectations for an HTTPS source page:

- `strict-origin-when-cross-origin` policy: cross-origin requests send only the source origin.
- `no-referrer` policy: no `Referer` header is sent.
- The default policy may vary by browser or configuration; do not treat one observation as universal across all browsers.

Repeat using an image resource or cross-origin `fetch` to observe referrer policies across different request types. Use dummy data in the path/query so it is easy to verify whether a leak occurred.

### 9.3. Inspect logs and redirects

If you have access to a test server, send a URL with `token=DEMO-ONLY` and check:

1. Do CDN/proxy/web server access logs record the query?
2. Does APM/tracing capture the full URL?
3. Does a `Location` redirect carry the token to the new target?
4. Do analytics or third-party scripts receive the full URL?
5. After `history.replaceState()`, is the displayed URL clean, and do initial request logs still hold the dummy value?

**A passing result** is not merely the token disappearing from the address bar. The test value must not appear in any log/telemetry lacking a legitimate need, and must not be sent to third-party origins via `Referer` or analytics payloads.

### 9.4. Test POST and GET

Try two forms with dummy data:

```html
<form action="/search" method="get">
  <input name="q" value="demo-search">
  <button type="submit">GET search</button>
</form>

<form action="/submit-demo" method="post">
  <input name="value" value="demo-only">
  <button type="submit">POST demo</button>
</form>
```

Observe the URL after GET and the request body after POST in Network. GET puts the value into the query; POST puts it into the body. Then inspect server logs: bodies can also be logged if request capture is enabled. Never submit real passwords or real data to unauthorized endpoints.

## 10. Pre-release URL leakage review checklist

| Surface | Review question | Expected control |
| --- | --- | --- |
| Generated URLs | Are tokens, passwords, session IDs, emails, or PII in path/query/fragment? | Remove secrets; use scoped reference IDs if needed. |
| Navigation | Are redirect targets allowlisted and verified for scheme/origin? | Block open redirects and dangerous schemes. |
| Referrer | Do sensitive pages send full URLs to other origins? | `no-referrer` or appropriate policy; test actual headers. |
| Third-party | Do reset/login/payment pages load external scripts, pixels, images, or widgets? | Reduce third parties, enforce CSP, isolate widgets, audit analytics. |
| History/clipboard | Can tokens remain in history or shared URLs? | Single-use, short-lived tokens; clean URLs after processing. |
| Access logs | Do CDN, proxy, app, or APM record sensitive queries/bodies? | Centralized redaction, restricted log access and retention. |
| Cache | Are sensitive responses stored in browsers/CDNs? | `Cache-Control: no-store` where appropriate; verify cache keys. |
| Encoding | Are percent-encoding/Base64 confused with encryption? | Treat encoding as data representation; never use to hide secrets. |
| Authentication | Are callback tokens exchanged/verified on the server and invalidated promptly? | Use standard protocol flows, single-use short-lived tokens, PKCE/state. |
| Testing | Are there traces of dummy data in history, Referer, logs, and analytics? | Verify every layer using Network, Console, and test logs. |

## 11. Self-check questions

1. Why are query strings sent to the server and often recorded in access logs, whereas fragments are not sent in normal HTTP requests?
2. To what extent does HTTPS protect URLs from on-path observers? Why does it not stop URLs from appearing in server logs or browser history?
3. When a password reset page loads an image from a third-party origin, what data can be sent via `Referer`? What does `Referrer-Policy: no-referrer` change?
4. How do percent-encoding and Base64 differ from encryption? Why can they not protect access tokens?
5. What types of leakage does POST reduce compared to GET? Which systems can still record request bodies?
6. Which traces can `history.replaceState()` remove, and which can it not remove?
7. Why can a directly embedded third-party analytics script read `location.href`, even though the script is loaded from a different hostname?
8. In OAuth Authorization Code Flow with PKCE, why must the authorization code still be protected from logs and analytics?
9. Which two distinct surfaces do `Cache-Control: no-store` and `Referrer-Policy: no-referrer` protect?
10. Propose a testing procedure to prove a dummy token does not leak via Network, Referer, access logs, or analytics.

**Completion criteria:** learners can trace the path of each URL component, accurately identify leakage channels, select browser and server mitigations, and prove via headers, Network, and logs that test data is not disclosed unintentionally.
