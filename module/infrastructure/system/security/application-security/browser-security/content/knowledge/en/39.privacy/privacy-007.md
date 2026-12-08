# Referrer leakage

> **Chapter:** Privacy  
> **Lesson:** Referrer leakage — identifying and reducing URL leakage via the Referer header  
> **Module scope:** **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY** — analyze security boundaries between the browser, origin, cookie, and web application to understand the Same-Origin Policy (SOP), CORS, and isolation mechanisms; practice defending against XSS, CSRF, and clickjacking using CSP, Trusted Types, security headers, and verifying real-world behavior.

## Learning Objectives

After this lesson, you will be able to:

1. Explain the HTTP `Referer` header, the `document.referrer` property, and how browsers send source-page information.
2. Identify URL paths, query strings, and data that can leak during navigation or resource loading.
3. Distinguish `Referrer-Policy` values and predict what information is sent in each scenario.
4. Configure policies via HTTP response headers, HTML meta tags, element attributes, and the Fetch API.
5. Reduce leakage across external links, subresources, iframes, redirects, and analytics services.
6. Design URLs free of credentials, reset tokens, or personal data.
7. Understand the limits of Referrer Policy regarding XSS, third-party JavaScript, browser history, and server logs.
8. Inspect actual requests with DevTools and build a privacy checklist for web applications.

## 1. What is referrer leakage?

When a user opens a web page and navigates to another page or the browser loads a resource, the browser may send the source page's address in an HTTP request header named **`Referer`**. The receiving page can use this information to see where the user came from, supporting analytics, hotlink protection, or navigation.

The header uses the spelling `Referer` due to a historical misspelling in the standard name. The policy controlling this transmission is spelled correctly as **`Referrer-Policy`**.

**Referrer leakage** occurs when the source URL or information about the source page is sent to an origin or service that does not need it. If the source URL has a path or query string containing sensitive data, the browser can inadvertently pass that data to destination websites, CDNs, analytics providers, or third-party resource hosts.

For example, a user is on:

```text
https://app.example/account/reset?token=reset-secret-123
```

The page then loads an image from:

```text
https://images.cdn.example/banner.png
```

If the policy permits sending the full URL when loading cross-origin resources, the image request may include the header:

```http
Referer: https://app.example/account/reset?token=reset-secret-123
```

The CDN receives the reset token from the source URL even though it only needs to serve an image. The token can subsequently appear in access logs, monitoring systems, or the recipient's analytics data.

### 1.1. Which parts of a URL does the browser send?

URLs typically contain these components:

```text
scheme://username:password@host:port/path?query#fragment
```

When constructing `Referer`, the browser omits username/password in the URL and omits the fragment after `#`. Depending on the Referrer Policy, the remaining information may include:

- **Origin:** scheme, host, and port.
- **Path:** resource path.
- **Query string:** parameters after `?`.

Query strings frequently inadvertently hold tokens, email addresses, transaction IDs, search keywords, or internal IDs. Paths can also reveal sensitive details, such as `/users/alice/private-report`.

Do not rely on the browser stripping fragments to store secrets in the fragment. JavaScript on the same page can read `location.hash`, browser history can retain the full URL, and third-party scripts can access URL data according to their execution privileges.

### 1.2. The Referer header and document.referrer

There are two common locations:

| Mechanism | Role |
|---|---|
| HTTP request header `Referer` | Browser sends the source URL to the receiving server if policy permits |
| `document.referrer` | JavaScript in the current document reads the referrer of the navigation that reached that document, if any |

`document.referrer` can be an empty string when a user opens a URL directly, uses a bookmark, when policy suppresses the referrer, or when browser/privacy settings strip it. This value does not prove user identity and is not proof that a request is authorized.

Do not use `document.referrer` for authentication, authorization, or CSRF defense. Use sessions, CSRF tokens, and `Origin` checks matched to your threat model.

### 1.3. Referrer leakage impacts confidentiality

Referrer leakage generally does not directly allow an attacker to read the source page's response. Instead, it exposes metadata about user activity and visited URLs.

Leaked information can help attackers:

- Learn which internal pages or sections a user visited.
- Harvest identifiers, case numbers, or search queries.
- Capture tokens misplaced in query strings.
- Correlate user activity across multiple websites or services.
- Improve targeting for phishing or social engineering.

If a URL contains a reusable bearer token, referrer leakage can escalate into an actual account compromise. Treat any URL that can be sent by a browser or logged as potentially observable data.

## 2. Flows that can expose Referer

`Referer` is not sent only when a user clicks a link. The browser can also send it when loading subresources or issuing requests from a document.

### 2.1. Link navigation

A link from page A to page B can cause the browser to send A's URL in the `Referer` header to B. Under a policy permitting the full URL, page A's path and query can be disclosed.

```html
<a href="https://partner.example/article">Open partner page</a>
```

If the source page is private or carries sensitive parameters, the partner website may receive that information on the request.

### 2.2. Loading third-party subresources

Requests for images, scripts, stylesheets, iframes, fonts, or media can carry a referrer per the document's policy or an element-level policy.

```html
<img src="https://analytics.example/pixel.gif" alt="">
<script src="https://cdn.example/widget.js"></script>
<iframe src="https://embed.example/content"></iframe>
```

Third-party providers may receive the origin or full source URL. With third-party scripts, the risk extends beyond the `Referer` header: scripts executing in the page context can read the DOM and URLs accessible to page JavaScript. Referrer Policy does not isolate a script once loaded and executed.

### 2.3. Form submissions and JavaScript requests

When submitting a form to another origin, the browser may send a referrer per the applicable request policy. Fetch/XHR and requests initiated from JavaScript can also include a referrer.

```js
await fetch('https://api.partner.example/collect', {
  method: 'POST',
  body: JSON.stringify({ event: 'opened' }),
});
```

If a request does not need the current page URL, you can set `referrerPolicy` specifically on the request:

```js
await fetch('https://api.partner.example/collect', {
  method: 'POST',
  referrerPolicy: 'no-referrer',
  body: JSON.stringify({ event: 'opened' }),
});
```

Do not confuse Referrer Policy with CORS. `referrerPolicy` controls referrer metadata; CORS controls whether JavaScript is permitted to read cross-origin responses. The two mechanisms solve different problems.

### 2.4. Redirects and tracking endpoints

Link tracking often passes through an intermediary endpoint:

```text
https://app.example/out?destination=https%3A%2F%2Fpartner.example
```

The source page may be sent to the tracking endpoint before the server redirects the browser to the destination website. The tracking service can record the source URL, timestamp, IP, and other request details.

Redirects do not automatically strip the referrer. Policies on the source document, element, and responses in the navigation chain affect what is sent on each request. Inspect the entire redirect chain in DevTools rather than looking only at the final URL.

## 3. Referrer-Policy controls what is sent

`Referrer-Policy` is the standard mechanism telling the browser whether to send a referrer and how much information to include. Policies can be configured for the document, individual requests, or specific request-initiating elements.

### 3.1. Policy values

| Policy | Same-origin | Cross-origin | HTTPS to HTTP |
|---|---|---|---|
| `no-referrer` | Not sent | Not sent | Not sent |
| `no-referrer-when-downgrade` | Full URL | Full URL | Not sent |
| `same-origin` | Full URL | Not sent | Not sent |
| `origin` | Origin only | Origin only | Origin still sent |
| `strict-origin` | Origin only | Origin only | Not sent |
| `origin-when-cross-origin` | Full URL | Origin only | Origin still sent |
| `strict-origin-when-cross-origin` | Full URL | Origin only if not downgraded | Not sent |
| `unsafe-url` | Full URL | Full URL | Full URL still sent |

**Full URL** in the table excludes username/password and fragment. Cross-origin means differing scheme, host, or port. Downgrade in the table refers to a navigation/request from HTTPS to HTTP.

### 3.2. Common policy: strict-origin-when-cross-origin

Modern browsers generally default to `strict-origin-when-cross-origin`, yet behavior can be altered by browser, privacy settings, extensions, enterprise policies, or website configuration. Therefore, applications should explicitly send the header rather than relying on defaults.

With this policy:

- Same-origin requests can send the full URL so the application can still use internal referrer details.
- Cross-origin requests send only the origin, omitting path and query.
- Requests from HTTPS to HTTP send no referrer.

Example:

```http
Referrer-Policy: strict-origin-when-cross-origin
```

This is a balanced option suitable for typical websites. For sensitive pages such as password reset, account recovery, admin pages, or content carrying personal data in the URL, consider `no-referrer` or removing sensitive data from the URL first.

### 3.3. Choosing a policy for privacy needs

- Use `no-referrer` when a page should never share the referral source.
- Use `same-origin` when referrers are needed only internally within the website.
- Use `strict-origin` when only the origin is needed and downgrade leakage must be prevented.
- Use `strict-origin-when-cross-origin` to balance internal analytics with reduced cross-origin leakage.
- Avoid `unsafe-url` because it can send paths and queries to external websites, even when downgrading from HTTPS to HTTP.
- Avoid `no-referrer-when-downgrade` for new deployments because it can still send full URLs to cross-origin websites at the same security level.

Do not pick a permissive policy solely to preserve marketing attribution if URLs may contain sensitive data. Attribution can use non-sensitive campaign identifiers or purpose-built analytics events.

## 4. Configuring Referrer Policy

Set the policy on the server using an HTTP response header. This takes effect early as the browser processes the document and does not depend on HTML ordering.

### 4.1. HTTP response header

Configuration example:

```http
Referrer-Policy: strict-origin-when-cross-origin
```

Servers can choose a stricter policy for sensitive pages:

```http
Referrer-Policy: no-referrer
Cache-Control: no-store
```

Apply headers per route or response as appropriate. Public pages may need internal analytics, while reset-token or account-recovery pages may need to send no referrer to any destination.

### 4.2. HTML meta element

If headers cannot be configured, the policy can be placed inside `<head>`:

```html
<head>
  <meta name="referrer" content="strict-origin-when-cross-origin">
</head>
```

The meta policy must appear early in the document, before elements that initiate requests. HTTP response headers remain preferable because the browser receives the policy immediately from the response.

Do not place multiple `meta` referrer policies in different locations expecting the browser to merge them a certain way. Use one clear policy for the document and override individually only when genuinely needed.

### 4.3. Element `referrerpolicy` attribute

Certain request-initiating elements support the `referrerpolicy` attribute, letting you set a policy specific to that request.

Example external link needing no referrer:

```html
<a
  href="https://partner.example/article"
  referrerpolicy="no-referrer"
>
  Open partner page
</a>
```

Example image resource:

```html
<img
  src="https://images.cdn.example/banner.png"
  alt="Banner"
  referrerpolicy="no-referrer"
>
```

The same attribute is supported on several other elements such as `iframe`, `script`, and `link`. Check browser support and the specific HTML element; do not assume every element supports it.

### 4.4. rel=noreferrer and rel=noopener

For links opening a new tab, you can use:

```html
<a
  href="https://partner.example/"
  target="_blank"
  rel="noopener noreferrer"
>
  Open partner
</a>
```

`noreferrer` instructs the browser not to send a referrer for that navigation and also provides the effect of `noopener` on the link. `noopener` stops the destination page from accessing `window.opener`, yet `noopener` alone does not disable `Referer`.

Do not use `rel="nofollow"` as a referrer protection control. `nofollow` is a hint for search crawlers, not a browser privacy policy.

### 4.5. Fetch API referrerPolicy

A dedicated policy can be set in Fetch options:

```js
const response = await fetch('/api/profile', {
  credentials: 'same-origin',
  referrerPolicy: 'same-origin',
});

const profile = await response.json();
```

Example sending a request to an external service without disclosing the source page:

```js
await fetch('https://metrics.example/collect', {
  method: 'POST',
  referrerPolicy: 'no-referrer',
  body: JSON.stringify({ event: 'page_view' }),
});
```

The policy in Fetch options controls the referrer for that specific request. It does not change the document-wide policy and does not stop third-party scripts from reading the URL if already executing in the page context.

## 5. Determining which policy takes effect

A page can have a document-wide policy and per-request overrides. When debugging, verify the actual policy source for each request.

### 5.1. Practical precedence order

- The HTTP response header sets the policy for the document.
- Meta `name="referrer"` can set the policy inside an HTML document; prefer one explicit response header configuration and avoid conflicting policies.
- The `referrerpolicy` attribute on an element can adjust requests created by that element.
- The Fetch `referrerPolicy` option adjusts requests created with the Fetch API.
- `rel="noreferrer"` on a link requests omitting the referrer for that navigation.

When multiple configuration layers exist, inspect the final request in the Network panel. Do not infer behavior from a single config line because element or request code can override the document policy.

### 5.2. Inspecting referrers in DevTools

In DevTools → Network:

1. Open a source page with a test URL containing a synthetic path and query.
2. Trigger a navigation or load a subresource from a second test origin.
3. Select the destination request and inspect Request Headers.
4. Look for the `Referer` header.
5. Compare the observed value with the configured policy.
6. Repeat for same-origin, cross-origin, and HTTPS-to-HTTP in a test environment.

If `Referer` is absent, policy may have suppressed it, browser/privacy controls may have stripped it, or the request originated in a referrer-less context. Inspect both response headers and the request initiator.

## 6. Designing URLs without secrets to protect

Referrer Policy is a metadata-leakage mitigation layer. A stronger defense is keeping secrets and personal data out of URLs whenever unnecessary.

### 6.1. Do not put credentials in paths or queries

Avoid patterns such as:

```text
/account?email=alice@example.com
/reset?token=long-lived-bearer-token
/invoice/12345?access_token=secret
/search?q=diagnosis-or-private-query
```

URLs can end up in:

- `Referer` headers of subsequent requests.
- Browser history, bookmarks, and recent tabs lists.
- Web server, reverse proxy, CDN, and WAF logs.
- Analytics, APM, error reporting, and session replay.
- Screenshots, clipboards, and links shared via chat/email.
- Caching systems or debugging tools.

HTTPS encrypts requests in transit, but does not conceal URLs from endpoint components with logging access or from the user's browser.

### 6.2. Handling reset links and magic links

Some email verification, password reset, or magic-link flows require a token in the URL for the user to open. When unavoidable, the token must be engineered as a sensitive credential:

1. Generate a cryptographically random, high-entropy, single-use token.
2. Bind the token to the exact account and purpose.
3. Enforce a short lifetime and revoke immediately upon use.
4. Upon receiving the token, verify server-side and exchange it for an appropriate short-lived state.
5. Respond with `Referrer-Policy: no-referrer` and `Cache-Control: no-store`.
6. Avoid loading analytics, pixels, scripts, or third-party content before the token is processed.
7. Redirect to a clean URL without the token once the exchange completes.
8. Redact tokens from access logs, proxies, CDNs, APM, and error reporting.

If a token must reside in a query string, protect even the initial request to the server. Policy only prevents forwarding the token in subsequent `Referer` headers; it does not erase the token from the initial URL or the receiving endpoint's logs.

### 6.3. Cleaning the URL after exchange

Once the server has verified and exchanged the token for safe state, the application can strip the sensitive query string from the address bar:

```js
const cleanUrl = window.location.pathname;
window.history.replaceState({}, document.title, cleanUrl);
```

This reduces exposure for subsequent requests and browser history. It does not replace server-side token handling: the initial URL was already requested from the server and may already appear in logs or monitoring systems.

Do not call `replaceState` before the token is processed if doing so drops data needed for verification. Do not allow third-party scripts to run before the sensitive URL is cleaned.

### 6.4. Use non-credential identifiers

When referencing a resource in a URL, prefer identifiers that do not grant access privileges. The server must still check session and authorization when a user opens the resource.

An unguessable ID is not automatically an authorization mechanism. If anyone possessing the URL can read the resource, that URL effectively acts as a bearer credential and must be protected like a secret.

## 7. Third-party scripts, iframes, and analytics

Referrer leakage frequently occurs at the boundary between a website and external services. Inventory third-party resources and verify what data each provider truly needs.

### 7.1. Third-party scripts hold privileges in the page context

When a page loads a third-party script directly via `<script>`, the script runs in the document's JavaScript realm and typically can access the DOM, URLs, and data readable by page JavaScript.

Example:

```html
<script src="https://analytics.example/sdk.js"></script>
```

Even if `Referrer-Policy: no-referrer` suppresses the `Referer` header, that script can still read `location.href` or inspect the DOM and transmit data via another request unless properly constrained.

Controls:

- Load scripts only from vetted providers.
- Remove scripts that are no longer needed.
- Use CSP `script-src` to allowlist script sources.
- Use Subresource Integrity (SRI) where suitable for versioned static files.
- Never load third-party scripts on pages whose URLs contain tokens or sensitive details.
- Consider placing untrusted content in a separate-origin iframe with appropriate sandboxing.

CSP and SRI mitigate script source and integrity risks; they do not isolate an authorized script from the page.

### 7.2. Third-party iframes

A cross-origin iframe has a separate DOM boundary from the parent page under the Same-Origin Policy, yet the request loading the iframe can still send a referrer per the active policy.

Example:

```html
<iframe
  src="https://embed.example/widget"
  title="Partner widget"
  referrerpolicy="no-referrer"
  sandbox="allow-scripts"
></iframe>
```

Choose the minimal `sandbox` tokens needed for the feature. Do not add permissions just to make a widget work without understanding the impact. If the iframe needs login or storage, also evaluate cookie policies, partitioning, and the Storage Access API.

`referrerpolicy="no-referrer"` on an iframe restricts the referrer sent when the browser fetches the iframe. It does not control subsequent requests initiated by code inside the iframe; the document inside the iframe uses its own policy for subsequent requests.

### 7.3. Analytics without full URLs

Many analytics platforms collect page URLs, referrers, or both by default. Before sending events:

- Send only route templates or page categories if sufficient for reporting.
- Allowlist genuinely necessary query parameters.
- Strip emails, tokens, private search terms, and sensitive identifiers.
- Never send full URLs from password reset, account, or admin pages.
- Configure redaction in both the SDK and dashboard.
- Inspect actual network payloads rather than relying solely on UI settings.

If campaign attribution is needed, use non-sensitive campaign codes or data-minimized events. Do not send raw `document.referrer` to analytics by default.

### 7.4. CDNs, image hosts, and font providers

Images, fonts, stylesheets, and media from external domains also generate requests. Do not consider them harmless simply because they do not execute JavaScript.

Use `no-referrer` for resources needing no referrer, self-host assets where appropriate, and verify whether CDNs/providers log request URLs, `Referer`, or IPs. Vendor agreements should specify purpose, retention, and log access controls.

## 8. Redirects, referrers, and security boundaries

Redirects are commonly used to move users between login pages, landing pages, tracking endpoints, and identity providers. Each request in the chain can carry different referrer information.

### 8.1. Do not assume redirects erase referrers

A redirect response does not automatically ensure the browser drops source information. The request to the intermediary endpoint and the post-redirect request can be created in different contexts; policies of the source, request, and responses influence the outcome.

When testing:

- Inspect the initial request and each redirect hop in Network.
- Check Request Headers on each hop if shown by DevTools.
- Verify the policy on the page initiating the navigation.
- Check element- or script-specific policies creating the request.
- Never put tokens or PII in redirect endpoint URLs.

### 8.2. Source pages need appropriate policies

`Referrer-Policy` is set on the source document's response to control requests initiated by that document. If `/reset?token=...` navigates to another domain, the policy must apply to the reset page before it initiates navigations or loads resources.

Setting a policy only on the destination website cannot retract the `Referer` header already sent in the request to that destination. Configuration must sit where requests originate.

### 8.3. Identity providers and callbacks

In OAuth/OIDC flows, authorization codes and callback parameters may appear in URLs per protocol. Use exact registered redirect URIs, `state`, PKCE, and appropriate server/client exchange flows.

Do not let callback pages load analytics or third-party scripts before processing `code`/`state`. Transition to a clean URL after exchange and avoid logging callback queries. Referrer Policy helps reduce spreading callback URLs to subsequent requests, but does not replace protocol checks.

## 9. Referrer Policy does not replace other security boundaries

Referrer Policy is a privacy mechanism for request metadata. It does not replace access controls, origin isolation, or credential protections.

### 9.1. Relationship to Same-Origin Policy and CORS

- The Same-Origin Policy restricts documents or scripts from reading data from another origin.
- CORS lets servers declare which origins' JavaScript may read cross-origin responses.
- Referrer Policy controls the source URL sent by the browser in the `Referer` header.

A request can have response reading blocked by CORS yet still be sent to the target server carrying a `Referer` header. Conversely, `no-referrer` removes `Referer` yet grants no cross-origin response read permission.

Do not use CORS to prevent referrer leakage and do not use Referrer Policy as a substitute for CORS.

### 9.2. Relationship to CSRF

Some systems inspect `Referer` or `Origin` to detect cross-site requests. That is a server-side defense layer and must be engineered explicitly.

Do not rely on client-side `document.referrer` to defend against CSRF. Do not check `Referer` alone while skipping CSRF tokens if the application needs tokens. For cookie-authenticated state-changing requests, use CSRF tokens, appropriate `Origin` checks, and `SameSite` cookies aligned with your threat model.

Referrer Policy can cause `Referer` to be absent or truncated. Servers must handle missing headers according to a defined policy rather than treating an absent `Referer` as valid.

### 9.3. Relationship to CSP

CSP limits which resource origins and connections a document may use. For instance, `script-src` governs script sources, `connect-src` governs fetch/XHR/WebSocket, and `frame-src` governs iframe sources.

CSP can reduce the destinations to which a page sends data, but does not automatically strip `Referer`. Referrer Policy can trim request metadata, but cannot stop an authorized script from reading the URL and exfiltrating it via another request.

Use both according to their respective purposes. For third-party scripts, evaluate execution privileges and accessible data rather than inspecting only the `Referer` header.

### 9.4. Relationship to cookies and sessions

Referrer Policy does not govern whether cookies are sent. Cookie flags such as `Secure`, `HttpOnly`, `SameSite`, `Path`, and `Domain` follow separate rules.

Do not place session IDs, access tokens, or refresh tokens in URLs expecting `no-referrer` to protect them. Nor does `HttpOnly` prevent a token-bearing URL from being recorded in browser history or server logs.

### 9.5. Relationship to TLS and HSTS

HTTPS protects requests from being read or modified in transit between TLS endpoints. It does not prevent authorized destination servers or proxies from reading the `Referer` header.

HSTS instructs browsers to prefer HTTPS for hosts enforcing the policy. `Referrer-Policy` values `strict-origin-when-cross-origin` or `strict-origin` prevent sending referrers on downgrades from HTTPS to HTTP. These mechanisms complement one another.

## 10. Protecting logs and observability systems

Even when the browser omits the full URL in `Referer`, the initial URL can still be logged by the server receiving the request. Privacy reviews must cover both browsers and infrastructure.

### 10.1. Redact across multiple layers

Check places where URLs and `Referer` may be logged:

- Web servers and reverse proxies.
- CDNs, WAFs, and load balancers.
- APM, distributed tracing, and error reporting.
- Analytics SDKs and session replay.
- Logs of redirect/tracking services.
- Customer support and debugging tools.

Redact before data is stored or sent to third parties. Merely masking fields in a dashboard after storage does not eliminate the risk.

### 10.2. Log only necessary information

Instead of storing the full `Referer`, consider logging:

- Scheme/host or site category if attribution is needed.
- Route templates instead of paths containing identifiers.
- Non-sensitive campaign codes.
- Event name and timestamp.
- Correlation IDs carrying no access privileges.

Do not log verbatim query strings by default. When certain parameters must be retained, use an explicit allowlist and strip tokens, emails, private search terms, session IDs, and sensitive identifiers.

### 10.3. Manage retention and access controls

Referrer logs can reveal browsing history or relationships between pages. Limit retention durations, role-based access, and export capabilities. Maintain audit logs when personnel access sensitive data.

Include referrers and URLs in the application's data classification process. Never assume a technical header cannot contain personal information.

## 11. Common implementation mistakes

### 11.1. Configuring policy only on the destination page

The destination page cannot retract a `Referer` already sent in the incoming request. Configure the policy on the source document before it generates requests.

### 11.2. Choosing `unsafe-url` to preserve analytics

This policy can send full URLs, including paths and queries, to cross-origin destinations and even across downgrades. If attribution is needed, design non-sensitive campaign identifiers.

### 11.3. Using only `rel=noopener`

`noopener` stops the new page from controlling the source tab via `window.opener`; it does not automatically suppress `Referer`. If you want to omit the referrer, use `noreferrer` or an appropriate policy.

### 11.4. Assuming `no-referrer` stops scripts from reading URLs

The policy only governs request referrer metadata. Scripts running in the page context can still read URLs and DOM contents permitted by the page. Restrict third-party scripts, use CSP, and isolate untrusted content into separate origins.

### 11.5. Assuming fragments are safe storage for secrets

Fragments are omitted from HTTP `Referer`, yet page JavaScript can read them, browser history stores the URL, and same-context third-party scripts can access them. Never use fragments to store credentials.

### 11.6. Redacting analytics while forgetting proxies

URLs may already be logged by CDNs, reverse proxies, or APM before analytics SDKs run. Trace the request path and enforce redaction at every layer.

## 12. Exercise A — Observing Referer across two origins

Use two test websites you control, such as `https://source.dev.example` and `https://destination.dev.example`. Never use URLs containing real tokens or user data.

1. Create a source page with a synthetic path and query, such as `/private/demo?case=sample`.
2. Set `Referrer-Policy: unsafe-url` on the source page response.
3. Add a link to the destination origin and click it.
4. Open DevTools → Network on the destination origin and inspect Request Headers.
5. Verify `Referer` can include the source page's path and query.
6. Change the policy to `strict-origin-when-cross-origin` and repeat.
7. Verify cross-origin requests send only the origin when there is no downgrade.
8. Change the policy to `no-referrer` and verify the header is omitted.

Expected outcome: observe the difference between full URL, origin-only, and suppressed referrer.

## 13. Exercise B — Comparing navigation, subresources, and Fetch

1. On the source page, add a link to the destination, a cross-origin image, and a test iframe.
2. Load the page with document policy `strict-origin-when-cross-origin`.
3. Inspect `Referer` on each request in Network.
4. Set `referrerpolicy="no-referrer"` specifically on the image and iframe.
5. Issue a Fetch request with `referrerPolicy: "no-referrer"`.
6. Compare the overridden requests with requests using the document policy.
7. Test `rel="noopener"` and `rel="noreferrer"` links to observe differences in referrer and opener.

Expected outcome: document-wide policy can be overridden per request/element; `noopener` and `noreferrer` address two distinct goals.

## 14. Exercise C — Protecting reset token URLs

Use a staging application and synthetic, short-lived, single-use tokens.

1. Create a reset route with a test token in the query string.
2. Configure this page's response with `Referrer-Policy: no-referrer` and `Cache-Control: no-store`.
3. Do not load analytics, pixels, or third-party scripts on this route.
4. Verify the token server-side and exchange it for short-lived reset state.
5. Redirect or use `history.replaceState` to clean the URL after exchange.
6. Verify subsequent requests do not send the token URL in `Referer`.
7. Verify server/proxy/APM logs redact the token.
8. Attempt to reuse the token and confirm the server rejects it.

Expected outcome: the token does not leak to subsequent requests, is protected on the first request, and cannot be replayed after use.

## 15. Exercise D — Auditing third-party scripts and analytics

1. Use a test page with a non-sensitive synthetic query.
2. Add a test analytics script or iframe from a second origin you control.
3. Set `Referrer-Policy: no-referrer` and check the `Referer` header in Network.
4. With the test script, verify locally that code in the same page context can still read `location.href`.
5. Block that script via CSP `script-src` and confirm the browser blocks loading/execution.
6. Verify analytics payloads contain no URLs/queries outside the allowlist.
7. Verify CDN/proxy logs do not retain sensitive queries.

Expected outcome: distinguish suppressing the `Referer` header from isolating third-party script privileges.

## 16. Troubleshooting referrer leakage

### 16.1. Referer header is missing

Check:

- Does the source page have `no-referrer` or `same-origin` policy?
- Was the request a direct navigation, bookmark, or referrer-less context?
- Does the element specify its own `referrerpolicy`?
- Does the Fetch request specify its own `referrerPolicy`?
- Do the browser, an extension, or privacy settings strip referrers?
- Did the request pass through a redirect or service worker altering the flow?

Do not assume browsers always send `Referer` merely because a page was opened from another page.

### 16.2. Header is set yet full URL still appears

Verify the header is returned on the response of the actual source document. Then check:

- Did a proxy/CDN overwrite or strip the header?
- Is a meta policy present altering the document policy?
- Did an element or Fetch request override the policy?
- Are you inspecting a same-origin or cross-origin request?
- Was the source page served from cache with stale headers?

Use hard reload and inspect actual response headers rather than checking source config alone.

### 16.3. Analytics still receives URLs after setting no-referrer

Inspect the analytics payload. The SDK may read `location.href` or `document.referrer` and place them into the request body. Referrer Policy controls only the `Referer` header; it does not filter JavaScript-constructed payloads.

Configure redaction in the SDK, remove unnecessary fields, and inspect request bodies. If a script is untrusted or unnecessary, remove it or isolate it inside a dedicated iframe.

### 16.4. Address bar is clean yet logs still contain the token

`history.replaceState` updates only the displayed URL and history of the current document. The initial request already reached the server with the token. Inspect CDN, reverse proxy, application, WAF, and APM logs; enforce redaction where requests first arrive.

## 17. Referrer leakage review checklist

| Item | Question to answer |
|---|---|
| Policy | Does the website send an explicit `Referrer-Policy` instead of relying on defaults? |
| Default | Does the policy balance privacy and analytics requirements? |
| Sensitive routes | Do reset, recovery, account, and admin pages enforce a stricter policy? |
| URL design | Do paths/queries contain tokens, emails, PII, or secrets? |
| Reset links | Are tokens short-lived, one-time, safely exchanged, and followed by clean URLs? |
| Third-party | Have scripts, iframes, images, fonts, and analytics providers been inventoried? |
| Script access | Do third-party scripts truly need execution privileges in the page context? |
| Element | Do sensitive links/subresources use appropriate `referrerpolicy` or `noreferrer`? |
| Fetch | Do outbound requests set `referrerPolicy` to the minimum required? |
| Redirects | Is each hop checked and do redirect endpoints avoid logging tokens? |
| Analytics | Are only needed route/campaign data sent, with queries allowlisted/redacted? |
| Logging | Do CDN, proxy, WAF, server, APM, and session replay apply redaction? |
| Retention | Do referrer logs have bounded retention and access control? |
| CSRF | Does the server avoid relying on `document.referrer` as CSRF defense? |
| CORS/SOP | Does the team understand Referrer Policy does not replace CORS or SOP? |
| CSP | Do `script-src`/`connect-src`/`frame-src` constrain sources as needed? |
| Iframes | Do untrusted iframes use appropriate `sandbox` and policies? |
| Testing | Have same-origin, cross-origin, downgrades, and request overrides been tested? |
| Monitoring | Is there a process to detect tokens/PII in URLs and logs? |

## 18. Self-check questions

**1.** Which header carries the source page URL in an HTTP request?  
**Answer:** `Referer`. The policy controlling it is named `Referrer-Policy`.

**2.** Does `Referer` send the fragment after `#`?  
**Answer:** No. Browsers omit fragments from `Referer`, though JavaScript and browser history can still access that URL.

**3.** Can `document.referrer` be used for authentication?  
**Answer:** No. The value can be empty or altered by policies/browsers and does not identify a user.

**4.** What does `strict-origin-when-cross-origin` send on same-origin requests?  
**Answer:** It sends the full URL, excluding userinfo and fragment.

**5.** Which policy sends only the origin cross-origin and omits the referrer on HTTPS-to-HTTP transitions?  
**Answer:** `strict-origin-when-cross-origin`.

**6.** Does `no-referrer` prevent third-party scripts from reading `location.href`?  
**Answer:** No. It only prevents sending the `Referer` header; scripts running in the page context can still read the URL.

**7.** Does `noopener` automatically disable `Referer`?  
**Answer:** No. Use `noreferrer` when you need both to suppress the referrer and to stop the destination page from accessing `opener`.

**8.** Why should reset tokens not be placed in URLs?  
**Answer:** URLs can appear in `Referer`, browser history, server/proxy logs, and analytics.

**9.** Why is setting Referrer Policy only on the destination page too late?  
**Answer:** The request to the destination page has already been sent; the policy must be set on the source document before requests originate.

**10.** Does CORS stop requests from sending `Referer`?  
**Answer:** No. CORS controls whether JavaScript reads cross-origin responses; Referrer Policy controls source metadata.

**11.** Does `history.replaceState` erase tokens from server logs of the first request?  
**Answer:** No. It only cleans the URL in the current document and history after the initial request has already occurred.

**12.** Where else besides analytics should you check when investigating URL leakage?  
**Answer:** Web servers, reverse proxies, CDNs, WAFs, APM, error reporting, session replay, and redirect/tracking services.

## Key Takeaways

**Referrer leakage occurs when the browser sends a source page URL to a destination that does not need it.** The `Referer` header can contain origin, path, and query depending on `Referrer-Policy`; fragments and userinfo are omitted from this header. `strict-origin-when-cross-origin` is generally a balanced choice, while `no-referrer` suits sensitive pages that should not disclose referral sources.

Set the policy on source documents, apply overrides on links/subresources/Fetch when needed, and verify actual requests in DevTools. More importantly, keep secrets out of URLs; protect reset links with one-time tokens, safe exchange, and clean URLs; restrict third-party scripts; and redact URLs across CDNs/proxies/servers/APM/analytics. Referrer Policy does not replace SOP, CORS, CSRF tokens, CSP, or authorization.
