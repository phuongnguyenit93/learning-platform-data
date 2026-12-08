# The Referrer Header

**Referrer-Policy** is an HTTP response header that allows a website to control how much information about the source page the browser sends in the **Referer** request header. This policy helps limit exposing the current page's URL to other websites, especially when the URL contains internal paths, identifiers, or sensitive parameters.

The policy header name is spelled **Referrer-Policy** with two `r`s in `Referrer`. The request header carrying the source URL has the historical spelling **Referer** with a single `r` after `Ref`. This is standard protocol spelling, not a typo in the application.

In modern browsers, the common default policy is **strict-origin-when-cross-origin**: same-origin requests can send the full source URL; cross-origin requests send only the origin; when navigating from HTTPS down to HTTP, no referrer is sent. However, applications should set an explicit policy to avoid relying on defaults, older browsers, or configuration changes.

This lesson belongs to the **Security headers** chapter in the **Browser Security** module (`SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY`). The content analyzes boundaries between the browser, origin, cookies, and web applications; it focuses on controlling referrers, reducing URL leaks, and understanding the exact limitations of this header when combined with CORS, CSRF, and other security headers.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain how the `Referer` header and `Referrer-Policy` header differ.
2. Distinguish an origin from a full URL and identify which parts can be sent to another website.
3. Compare `no-referrer`, `same-origin`, `origin`, `strict-origin`, and `strict-origin-when-cross-origin`.
4. Explain behavior for same-origin requests, cross-origin requests, and HTTPS-to-HTTP downgrades.
5. Configure `Referrer-Policy` via HTTP response headers, `<meta>` elements, `referrerpolicy` attributes, and the Fetch API.
6. Understand that `document.referrer` can be truncated or empty and is not authentication proof.
7. Identify risks of leaking tokens, emails, identifiers, or search queries through paths/queries.
8. Distinguish `Referrer-Policy` from CORS, SOP, CSRF tokens, the `Origin` header, and Fetch Metadata.
9. Verify live headers using DevTools, `curl`, and a two-origin Node.js lab.

## 2. What is Referer and what information can it leak?

When a user opens a link or the browser loads a resource, the browser may send information about the URL of the document that initiated the request in the `Referer` header.

For example, the user is on:

~~~text
https://shop.example.com/account/orders?filter=recent&email=alice%40example.com
~~~

Then they click a link to:

~~~text
https://partner.example.net/offer
~~~

If the policy permits sending the full referrer, the partner website can receive the path and query string of the source page. That can expose:

- Internal route names such as `/account`, `/admin`, `/reset-password`.
- Search terms, filters, or record IDs in the query string.
- Email addresses, order IDs, invite codes, or identifiers linkable to a specific user.
- Tokens placed in the URL due to insecure application design.
- Path structures that help an attacker infer application functionality or state.

**Fragments (`#...`) and userinfo are not sent in `Referer` per URL rules.** Nevertheless, secrets should never be placed in URLs: paths and queries can still appear in server logs, browser history, analytics, screenshots, or other channels.

### 2.1. Differences between origin and full URL

An origin consists of three components:

~~~text
scheme + host + port
https://shop.example.com:443
~~~

A full URL may also contain:

~~~text
https://shop.example.com:443/account/orders?filter=recent#summary
|------------------------------|---------------------------|
             origin                  path/query/fragment
~~~

When a policy sends only the origin, the server receives the scheme, host, and port, but not the path or query. Fragments are never sent in HTTP requests.

### 2.2. Same-origin is not the same as same-site

Referrer Policy uses same-origin/cross-origin concepts to decide how much information to send. Two URLs on different ports are cross-origin even if they are same-site. Two subdomains like `app.example.com` and `cdn.example.com` are also cross-origin even though they may share a site.

Do not use `SameSite` cookie reasoning to predict `Referrer-Policy`. The two mechanisms have different goals and criteria.

## 3. What does Referrer-Policy control?

Referrer Policy determines how much referrer information the browser includes in requests. It does not decide whether a request is sent and does not authenticate users.

A site-wide header is typically configured as:

~~~http
Referrer-Policy: strict-origin-when-cross-origin
~~~

The source document's policy applies to requests initiated by that document, including navigations and resource loads. You can override the policy for specific requests via an element's `referrerpolicy` attribute or the Fetch API `referrerPolicy` option.

### Referrer decision flow

~~~mermaid
flowchart TD
    A["Source document initiates request"] --> B["Get document policy"]
    B --> C{"Does request have its own policy?"}
    C -->|Yes| D["Use element referrerpolicy<br/>or Fetch referrerPolicy"]
    C -->|No| E["Use document policy"]
    D --> F["Compare origin and scheme security level"]
    E --> F
    F --> G{"Policy result"}
    G -->|No referrer| H["Do not send Referer"]
    G -->|Origin only| I["Send scheme + host + port"]
    G -->|Full URL| J["Send source URL, stripping fragment and userinfo"]
~~~

### 3.1. Components that can appear in a referrer

| URL component | Can be sent in Referer? | Notes |
| --- | :---: | --- |
| Scheme | Yes | E.g., `https:` |
| Host | Yes | E.g., `shop.example.com` |
| Port | Yes | Default ports are typically normalized and not shown explicitly |
| Path | Depends on policy | Stripped when sending origin only |
| Query string | Depends on policy | May hold sensitive data; never place secrets here |
| Fragment | No | Anything after `#` is never sent in HTTP `Referer` |
| Username/password in URL | No | Userinfo is stripped from referrers |

### 3.2. Referrer is not an authentication source

Servers should never use `Referer` to prove a user came from a trusted page, to grant privileges, or to validate that a request is legitimate. The header can be truncated, omitted, or altered by privacy settings, extensions, or non-browser clients.

If state-changing requests need protection, use authentication, authorization, CSRF tokens, and appropriate request signals like `Origin` or Fetch Metadata according to your threat model.

## 4. Referrer-Policy values

There are eight commonly encountered primary values. The table below assumes the request originates from a document with a full URL and the browser enforces the policy properly.

| Policy | Same-origin | Cross-origin | HTTPS → HTTP |
| --- | --- | --- | --- |
| `no-referrer` | Not sent | Not sent | Not sent |
| `no-referrer-when-downgrade` | Full URL | Full URL | Not sent |
| `same-origin` | Full URL | Not sent | Not sent if cross-origin |
| `origin` | Origin only | Origin only | Still sends origin |
| `strict-origin` | Origin only | Origin only | Not sent |
| `origin-when-cross-origin` | Full URL | Origin only | Still sends origin |
| `strict-origin-when-cross-origin` | Full URL | Origin only | Not sent |
| `unsafe-url` | Full URL | Full URL | Full URL |

`no-referrer-when-downgrade` used to be the common default in older browsers. The modern common default is `strict-origin-when-cross-origin`; declare the policy explicitly so behavior is predictable.

### 4.1. no-referrer

~~~http
Referrer-Policy: no-referrer
~~~

The browser sends no `Referer` on requests governed by this policy.

Appropriate when:

- The page does not need to share source traffic info with other websites.
- Content may have sensitive URLs and you want to minimize outgoing metadata.
- The application prioritizes privacy over referrer-based attribution/analytics.

In return, the receiving website cannot tell which page directed the user there.

### 4.2. same-origin

~~~http
Referrer-Policy: same-origin
~~~

The browser sends the full URL on same-origin requests; cross-origin requests carry no `Referer`.

This policy is useful when an app wants to preserve referrers for internal navigation without exposing origins or paths to other websites. Remember that different ports or different subdomains are cross-origin.

### 4.3. origin

~~~http
Referrer-Policy: origin
~~~

The browser sends only the origin for all requests, including cross-origin and downgrade requests. Path and query are stripped.

Because this policy still sends the origin on HTTPS-to-HTTP downgrades, it can expose the hostname over an insecure connection. If you need to avoid sending a referrer on downgrades, consider `strict-origin`.

### 4.4. strict-origin

~~~http
Referrer-Policy: strict-origin
~~~

The browser sends only the origin, unless the request is an HTTPS-to-HTTP downgrade; in that case no referrer is sent.

This policy reduces path/query leaks and avoids sending the origin over less secure connections.

### 4.5. strict-origin-when-cross-origin

~~~http
Referrer-Policy: strict-origin-when-cross-origin
~~~

Behavior:

- Same-origin: sends full source URL.
- Cross-origin: sends origin only.
- HTTPS to HTTP: sends no referrer.

This is the balanced choice commonly used by modern websites: it keeps full detail for internal navigation, reduces details sent externally, and avoids sending referrers on downgrades.

### 4.6. no-referrer-when-downgrade

~~~http
Referrer-Policy: no-referrer-when-downgrade
~~~

The browser sends the full URL on non-downgrade requests and drops the referrer when downgrading from HTTPS to HTTP. This policy can still expose paths/queries to cross-origin HTTPS websites, so do not pick it simply because its name sounds safe.

### 4.7. origin-when-cross-origin

~~~http
Referrer-Policy: origin-when-cross-origin
~~~

The browser sends the full URL for same-origin requests and only the origin for cross-origin requests. Unlike `strict-origin-when-cross-origin`, this policy still sends the origin during an HTTPS → HTTP downgrade.

### 4.8. unsafe-url

~~~http
Referrer-Policy: unsafe-url
~~~

The browser sends the full source URL on both cross-origin and downgrade requests. This can expose paths/queries to external websites and over unencrypted HTTP connections. Avoid using this policy in normal applications.

## 5. How the strict-origin-when-cross-origin default works

Suppose the source page is:

~~~text
https://app.example.com/account/orders?tab=recent&customer=42
~~~

With `strict-origin-when-cross-origin`:

| Target request | Type | Expected Referer |
| --- | --- | --- |
| `https://app.example.com/settings` | Same-origin | Full source URL, including path and query |
| `https://api.example.com/profile` | Cross-origin | `https://app.example.com/` |
| `https://partner.example.net/offer` | Cross-origin | `https://app.example.com/` |
| `http://legacy.example.net/offer` | Downgrade | Not sent |

This illustrates that the policy limits leaks to external sites, but does not hide paths/queries from same-origin requests. If a same-origin URL contains tokens or personal data, internal requests can still carry the full referrer. **Never put secrets in URLs in the first place.**

## 6. How to configure Referrer-Policy

### 6.1. HTTP response header

This is the preferred method for consistent enforcement:

~~~http
Referrer-Policy: strict-origin-when-cross-origin
~~~

Response example:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Referrer-Policy: strict-origin-when-cross-origin
~~~

Configure it centrally in your web server, reverse proxy, CDN, or framework middleware. Verify main HTML responses, error pages, and sensitive routes.

### 6.2. HTML meta element

Can be declared in `<head>`:

~~~html
<meta name="referrer" content="strict-origin-when-cross-origin">
~~~

`<meta>` elements are useful when you cannot modify response headers immediately, though HTTP headers make policies clearer and easier to manage centrally. The `<meta>` tag must appear early in the document to apply to subsequent requests; do not use it in place of server configuration when server control is available.

### 6.3. The referrerpolicy attribute on elements

A link can tighten the referrer specifically for that request:

~~~html
<a
  href="https://partner.example.net/offer"
  referrerpolicy="no-referrer"
  rel="noopener">
  Open partner
</a>
~~~

Images can also specify their own policy:

~~~html
<img
  src="https://images.example.net/banner.png"
  referrerpolicy="no-referrer"
  alt="Banner">
~~~

Element attributes enable targeted exceptions. Do not scatter inconsistent policies across individual links; establish a site-wide baseline and override only when there is a clear reason.

### 6.4. rel="noreferrer"

On links:

~~~html
<a href="https://partner.example.net/" target="_blank" rel="noreferrer">
  Open partner website
</a>
~~~

`rel="noreferrer"` instructs the browser not to send `Referer` for that navigation. In modern browsers, `noreferrer` also implies `noopener`, preventing the new page from accessing `window.opener`. If you only want to block `opener` while still sending referrers per your policy, use `rel="noopener"` alone.

### 6.5. Fetch API

A policy can be set per request:

~~~js
fetch('https://api.example.net/public-data', {
  method: 'GET',
  mode: 'cors',
  referrerPolicy: 'no-referrer',
});
~~~

`referrerPolicy` only controls referrer metadata. It does not alter `mode`, CORS, `credentials` mode, or API authentication. If a request needs to read a cross-origin response, the server must still configure CORS appropriately.

### 6.6. Policy selection order

Think in this order:

1. Set a default policy in the response header for documents.
2. Use `<meta>` only when needed and headers cannot be controlled.
3. Use `referrerpolicy` or `rel="noreferrer"` for links/resources needing stricter rules.
4. Use `referrerPolicy` in Fetch API when a request has special requirements.

Per-element attributes or Fetch options set the policy for that specific request and can alter the document's default policy. Therefore, review these overrides to ensure they do not accidentally send more information than the chosen baseline.

## 7. What is document.referrer?

JavaScript can read:

~~~js
console.log(document.referrer);
~~~

This value is the referrer of the navigation that brought the user to the current document, if the browser sent one. It may be:

- A full URL.
- Only an origin.
- An empty string.

An empty string can occur when the user opens a URL directly, navigates from a bookmark, the policy is `no-referrer`, the source sent no referrer, or browser privacy controls stripped it.

### 7.1. Never use document.referrer for authorization

Insecure example:

~~~js
if (document.referrer.includes('trusted.example')) {
  showAdminAction();
}
~~~

An attacker can control navigation flows, and the header can be stripped or spoofed in some clients. Admin privileges must be checked by the server based on session and authorization.

### 7.2. document.referrer is not the Referer of all requests

`document.referrer` describes the navigation source of the current document. It is not a full record of every request made by the page, nor does it reflect referrers sent for subsequently loaded images, scripts, or fetches.

To inspect a specific request, check the Network panel or the receiving endpoint's server logs.

## 8. Risks and limitations of Referrer-Policy

### 8.1. URLs can still leak through other channels

`Referrer-Policy` does not hide URLs from:

- Logs at the reverse proxy, CDN, web server, or the application's own analytics.
- Browser history, bookmarks, or screenshots.
- URLs explicitly passed in links, queries, forms, or `postMessage`.
- Other JavaScript-initiated requests that place data in bodies/headers.
- Destination website logs when a user visits a tokenized URL directly.

Therefore, never use URLs to store session IDs, long-lived reset tokens, access tokens, email addresses, or sensitive personal data.

### 8.2. Not all requests include a Referer

Browsers may omit `Referer` due to policy, privacy modes, extensions, native apps, or requests lacking a referrer source. Servers must tolerate a missing header per protocol and never rely on it as the sole prerequisite for legitimate functionality.

### 8.3. Redirects and multi-step navigations

A request may pass through one or more redirects. Referrer Policy and how browsers handle referrers across redirect chains follow specific standard rules; headers on a redirect response can affect the policy for subsequent hops. When redirect flows are critical, inspect the entire chain in DevTools/Network and logs at each hop rather than assuming from the final URL.

### 8.4. HTTPS downgrades

A downgrade is a request from an HTTPS document to an HTTP target. Policies with `strict` in their name omit the referrer on downgrades. Avoid loading sensitive content or sending users from an HTTPS application to an HTTP endpoint; referrer policy only limits metadata and does not protect request contents from eavesdropping.

## 9. How does Referrer-Policy differ from CORS, SOP, and CSRF?

| Mechanism | Goal | What does it control? |
| --- | --- | --- |
| `Referrer-Policy` | Reduce source URL leaks | How much referrer info the browser sends |
| Same-Origin Policy | Isolate data between origins | DOM/response read rights and cross-origin resource access |
| CORS | Permit controlled cross-origin response access | Whether the browser allows JavaScript to read a response |
| CSRF token | Verify state-changing requests | Whether the request holds a valid token tied to session/app intent |
| `Origin` header | Provide request source origin on certain requests | Scheme/host/port of the initiating origin |
| Fetch Metadata | Describe request context | Headers such as `Sec-Fetch-Site`, `Sec-Fetch-Mode`, `Sec-Fetch-Dest` |

### 9.1. Referrer-Policy does not replace CORS

A request might omit `Referer` and still be cross-origin. CORS decides whether JavaScript can read the response per server policy. `Referrer-Policy` only controls whether and how much referrer metadata is sent.

### 9.2. Referrer-Policy does not replace CSRF defense

Omitting `Referer` can remove a secondary signal the server might inspect for request origin. That alone does not make CSRF safer. For state-changing requests, prioritize:

- Server-validated CSRF tokens.
- `SameSite` cookies tailored to application flows.
- `Origin` checks where feasible and aligned with the threat model.
- Fetch Metadata as a complementary defensive signal.
- Never using GET for state-changing operations.

Do not enable `no-referrer` and treat the absence of `Referer` as proof that a request is safe.

## 10. Choosing a policy for your application

No single value fits every product. Choose based on how much information the website is willing to share and attribution requirements.

| Requirement | Suggested policy | Rationale |
| --- | --- | --- |
| Standard website wanting internal navigation tracking while reducing external path leaks | `strict-origin-when-cross-origin` | Full URL same-origin, origin-only cross-origin, omitted on downgrade |
| Internal app that must not disclose referrers to any external origin | `same-origin` | Sends full URL only within the same origin |
| Sensitive page that should share no referrer | `no-referrer` | Sends no referrer |
| Wants to share origin without paths/queries | `strict-origin` | Origin-only and dropped on downgrade |
| Specific resource that must not send referrer | `no-referrer` on element/request or `rel=noreferrer` | Scoped to that request |

### 10.1. Recommendations for login and account pages

For login, password reset, account, or admin pages:

- Do not put tokens, emails, or sensitive identifiers in URLs.
- Consider `no-referrer` or `same-origin` if sending referrers externally is unnecessary.
- Use `strict-origin-when-cross-origin` if internal tracking is needed while sending only the origin on external navigations.
- Set the policy in response headers for consistent enforcement.
- Audit analytics scripts, images, external links, and redirects since they can initiate requests carrying referrers.

### 10.2. Do not choose unsafe-url just for analytics attribution

If attribution is required, prefer controlled analytics mechanisms, non-sensitive random event IDs, or purpose-built campaign parameters. Never send full URLs containing user data in query strings to every external website merely to track traffic sources.

## 11. Hands-on: observing Referer with Node.js

This lab uses **Node.js 18 or higher**, requiring no external packages. Two servers run on the same hostname but different ports:

- `http://localhost:3000`: source page, where `Referrer-Policy` is configured.
- `http://localhost:3001`: destination page, recording the `Referer` received by the server and displaying `document.referrer`.

Different ports mean different origins. The lab lets you switch policies on the source page and compare full URL, origin-only, or no referrer.

### 11.1. Create referrer-policy-lab.mjs

~~~js
import { createServer } from 'node:http';

const policies = new Set([
  'no-referrer',
  'no-referrer-when-downgrade',
  'same-origin',
  'origin',
  'strict-origin',
  'origin-when-cross-origin',
  'strict-origin-when-cross-origin',
  'unsafe-url',
]);

function sourcePage(policy) {
  const safePolicy = policies.has(policy)
    ? policy
    : 'strict-origin-when-cross-origin';

  return '<!doctype html><html lang="en"><head><meta charset="utf-8">' +
    '<title>Referrer source lab</title></head><body>' +
    '<h1>Source page</h1>' +
    '<p>Active policy: <strong>' + safePolicy + '</strong></p>' +
    '<p>Source URL includes path and query to observe what the browser sends.</p>' +
    '<ul>' +
    '<li><a href="http://localhost:3000/destination?from=same-origin">' +
    'Same-origin navigation</a></li>' +
    '<li><a href="http://localhost:3001/destination?from=cross-origin">' +
    'Cross-origin navigation</a></li>' +
    '<li><a href="http://localhost:3001/destination?from=element-no-referrer" ' +
    'referrerpolicy="no-referrer">Cross-origin with referrerpolicy=no-referrer</a></li>' +
    '<li><a href="http://localhost:3001/destination?from=rel-noreferrer" ' +
    'rel="noreferrer">Cross-origin with rel=noreferrer</a></li>' +
    '</ul>' +
    '<p><a href="/?policy=no-referrer">no-referrer</a> | ' +
    '<a href="/?policy=same-origin">same-origin</a> | ' +
    '<a href="/?policy=origin">origin</a> | ' +
    '<a href="/?policy=strict-origin">strict-origin</a> | ' +
    '<a href="/?policy=strict-origin-when-cross-origin">' +
    'strict-origin-when-cross-origin</a> | ' +
    '<a href="/?policy=unsafe-url">unsafe-url</a></p>' +
    '</body></html>';
}

function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, (char) => ({
    '&': '&amp;',
    '<': '&lt;',
    '>': '&gt;',
    '"': '&quot;',
    "'": '&#39;',
  })[char]);
}

function destinationPage(serverReferer) {
  const shown = serverReferer || '(Referer not sent)';
  return '<!doctype html><html lang="en"><head><meta charset="utf-8">' +
    '<title>Referrer destination lab</title></head><body>' +
    '<h1>Destination page</h1>' +
    '<p>Server-received Referer: <code>' + escapeHtml(shown) + '</code></p>' +
    '<p>document.referrer: <code id="document-referrer"></code></p>' +
    '<script>' +
    "document.querySelector('#document-referrer').textContent = " +
    'document.referrer || "(empty string)";' +
    '</script></body></html>';
}

createServer((req, res) => {
  const url = new URL(req.url, 'http://localhost:3000');

  if (url.pathname === '/destination') {
    const referer = req.headers.referer || '';
    console.log('[source origin destination] Referer:', referer || '(none)');
    res.writeHead(200, {
      'Content-Type': 'text/html; charset=utf-8',
      'Cache-Control': 'no-store',
    });
    res.end(destinationPage(referer));
    return;
  }

  const policy = url.searchParams.get('policy') ||
    'strict-origin-when-cross-origin';

  if (!policies.has(policy)) {
    res.writeHead(400, { 'Content-Type': 'text/plain; charset=utf-8' });
    res.end('Unsupported policy');
    return;
  }

  res.writeHead(200, {
    'Content-Type': 'text/html; charset=utf-8',
    'Referrer-Policy': policy,
    'Cache-Control': 'no-store',
  });
  res.end(sourcePage(policy));
}).listen(3000, () => {
  console.log('Source: http://localhost:3000');
});

createServer((req, res) => {
  const url = new URL(req.url, 'http://localhost:3001');
  if (url.pathname !== '/destination') {
    res.writeHead(404);
    res.end('Not found');
    return;
  }

  const referer = req.headers.referer || '';
  console.log('[cross origin destination] Referer:', referer || '(none)');
  res.writeHead(200, {
    'Content-Type': 'text/html; charset=utf-8',
    'Cache-Control': 'no-store',
  });
  res.end(destinationPage(referer));
}).listen(3001, () => {
  console.log('Destination: http://localhost:3001');
});
~~~

The `escapeHtml` helper is only for rendering the `Referer` value in the lab; do not treat its output as a URL policy or general-purpose sanitizer.

### 11.2. Run the lab

~~~bash
node referrer-policy-lab.mjs
~~~

Open `http://localhost:3000/?policy=strict-origin-when-cross-origin`.

1. Click **Same-origin navigation**. The port 3000 server usually receives the full source URL.
2. Go back to the source page and click **Cross-origin navigation**. The port 3001 server usually receives only the origin `http://localhost:3000/`.
3. Click the link with `referrerpolicy="no-referrer"`. The port 3001 server receives no `Referer`.
4. Click the link with `rel="noreferrer"`. The port 3001 server receives no `Referer`, and the new page lacks a normal opener relationship.
5. Try switching policies using the links at the bottom of the page and repeat to compare.

### 11.3. Expected results

With source URL `http://localhost:3000/?policy=strict-origin-when-cross-origin`:

| Test | Expected Referer |
| --- | --- |
| Same-origin to port 3000 | Full source URL |
| Cross-origin to port 3001 | `http://localhost:3000/` |
| Element `referrerpolicy="no-referrer"` | No header |
| Element `rel="noreferrer"` | No header |

Browsers may adjust referrers based on privacy settings, extensions, or versions. Use server logs and DevTools Network to verify actual requests.

### 11.4. Verify with curl

Check the response header:

~~~bash
curl -I "http://localhost:3000/?policy=strict-origin-when-cross-origin"
~~~

Observe the line:

~~~http
Referrer-Policy: strict-origin-when-cross-origin
~~~

`curl` does not simulate browser referrer policies when navigating between pages. Use it to check response headers; use a browser to verify `Referer` behavior.

### 11.5. Lab limitations

- The lab uses HTTP on localhost and does not simulate HTTPS downgrades. Downgrade behavior is documented in the policy table.
- Two different ports create two origins; they do not simulate two distinct registrable domains.
- Never place real tokens, real emails, or sensitive data into query strings.
- Browser privacy settings and extensions may cause headers to differ from expected results.

## 12. Verifying deployment on a real website

When auditing a website:

1. Open DevTools → Network.
2. Select a navigation or cross-origin resource request.
3. Inspect Request Headers and look for `Referer`.
4. Select the source HTML response and check `Referrer-Policy`.
5. Inspect links with `referrerpolicy` or `rel=noreferrer`.
6. Check whether Fetch API requests specify a custom `referrerPolicy`.
7. Check redirect chains and error routes as well.
8. Cross-check logs on the receiving server to see what data actually reaches the backend.

You can check the header from a terminal:

~~~bash
curl -I https://app.example.com/
~~~

If a response omits `Referrer-Policy`, the browser falls back to its default or another policy already applied in the document. Do not treat an absent header as a specific secure configuration.

## 13. Deployment checklist

1. **Set a baseline:** configure `Referrer-Policy` in HTTP response headers.
2. **Select a policy:** typically consider `strict-origin-when-cross-origin`; use `same-origin` or `no-referrer` if further restriction is needed.
3. **Keep secrets out of URLs:** never put session IDs, access tokens, reset tokens, emails, or PII in paths/queries.
4. **Check same-origin/cross-origin:** remember that differing scheme, host, or port means cross-origin.
5. **Check downgrades:** do not send referrers from HTTPS to HTTP; prefer eliminating HTTP endpoints.
6. **Handle external links:** use `referrerpolicy` or `rel=noreferrer` when specific constraints apply.
7. **Handle fetch calls:** override `referrerPolicy` only when a request has special needs; keep CORS/auth configured properly.
8. **Never trust `document.referrer`:** do not use it for authentication, authorization, or CSRF defense.
9. **Check all routes:** main HTML, error pages, redirects, login pages, and account pages.
10. **Check infrastructure:** reverse proxies, CDNs, or frameworks can strip/overwrite response headers.
11. **Browser testing:** test Network panel behavior across real browsers/versions supported by the product.
12. **Monitor leaks:** audit logs, analytics, and third-party URLs to ensure sensitive data is not leaked.

## 14. Pitfalls to avoid

| Misconception | Accurate understanding |
| --- | --- |
| "`Referer` and `Referrer-Policy` are the same header." | `Referer` is the request header; `Referrer-Policy` is the response header setting referrer rules. |
| "Origin-only means the source website isn't revealed." | Origin still reveals scheme, host, and port; only path/query are stripped. |
| "`strict-origin-when-cross-origin` always hides the full URL." | Same-origin requests can still send the full source URL. |
| "`no-referrer` drops the request." | The request is still sent; only referrer metadata is omitted. |
| "An empty `document.referrer` proves the user visited directly." | Policies, privacy controls, or the browser may have stripped the referrer. |
| "`Referer` proves a request is legitimate." | The header may be missing or altered; never use it to grant privileges. |
| "If CORS is enabled, referrers are automatically safe." | CORS and `Referrer-Policy` solve two different problems. |
| "`no-referrer` replaces CSRF tokens." | CSRF tokens verify request intent; `Referrer-Policy` only controls source metadata. |
| "Fragments are sent if the policy is `unsafe-url`." | Fragments are never sent in HTTP `Referer` per URL rules. |
| "No header means browsers always apply one fixed policy." | Defaults can vary by browser/version; configure an explicit policy. |
| "`unsafe-url` only sends the origin." | It sends the full URL even cross-origin and on downgrades; avoid it. |

## 15. Self-assessment questions

**Question 1.** What is the difference between `Referer` and `Referrer-Policy`?

**Suggested answer:** `Referer` is a request header containing source URL information; `Referrer-Policy` is a response header specifying how much of that information the browser sends.

**Question 2.** Which components make up an origin?

**Suggested answer:** Scheme, host, and port. Path, query, and fragment are not part of the origin.

**Question 3.** What does `strict-origin-when-cross-origin` send on cross-origin requests?

**Suggested answer:** Only the origin; if downgrading from HTTPS to HTTP, no referrer is sent.

**Question 4.** Why can same-origin requests still leak paths/queries?

**Suggested answer:** `strict-origin-when-cross-origin` sends the full URL on same-origin requests. Therefore, never put secrets in URLs.

**Question 5.** Can `document.referrer` be used to authenticate users?

**Suggested answer:** No. The value may be empty or truncated due to policy/privacy controls; privileges must be verified on the server.

**Question 6.** What effect does `rel=noreferrer` have on links opening a new tab?

**Suggested answer:** It omits `Referer` for the navigation and in modern browsers also implies `noopener`, preventing the new page from accessing `window.opener`.

**Question 7.** Does `Referrer-Policy` replace CORS or CSRF tokens?

**Suggested answer:** No. It only controls referrer metadata; CORS manages cross-origin response read permissions, while CSRF tokens verify state-changing requests.

## References

- W3C — [Referrer Policy](https://www.w3.org/TR/referrer-policy/).
- MDN — [Referrer-Policy HTTP header](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Referrer-Policy).
- MDN — [Referer HTTP header](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Referer).
- MDN — [Document.referrer](https://developer.mozilla.org/en-US/docs/Web/API/Document/referrer), [HTML referrerpolicy attribute](https://developer.mozilla.org/en-US/docs/Web/HTML/Attributes/rel/noreferrer).
- OWASP — [HTTP Headers Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTTP_Headers_Cheat_Sheet.html).
