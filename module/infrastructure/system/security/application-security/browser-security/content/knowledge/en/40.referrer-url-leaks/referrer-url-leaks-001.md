# Referrer Policy

## Lesson Objectives

After this lesson, you will be able to:

- Explain how the `Referer` header and `document.referrer` disclose navigation information.
- Distinguish between a full URL, an origin, and cases where the browser does not send a referrer.
- Read and choose `Referrer-Policy` directives according to a page's sensitivity level.
- Configure the policy in HTTP response headers, meta tags, HTML elements, and the Fetch API.
- Identify risks when paths or query strings contain tokens, identifiers, search queries, or personal data.
- Test referrers in the Network panel and evaluate URL leakage channels that this policy does not control.

## 1. What is a Referrer?

When a user opens a page from a link, or a page loads a resource from another origin, the browser can send information about the URL of the page that initiated the request. This information is typically placed in an HTTP request header named `Referer` (the header name preserves a historical misspelling missing an "r"). The policy that determines how much information is sent is called `Referrer-Policy`.

For example, suppose a user is on the page:

```text
https://shop.example/account/orders?filter=recent
```

That page has a link to:

```text
https://partner.example/offer
```

When the user clicks the link, the browser may send the header:

```http
Referer: https://shop.example/
```

or a fuller value, depending on the referrer policy. If only the origin is sent, the receiving website knows the user came from `https://shop.example` but does not know the specific path or query. If the full URL is sent, the path and query can reveal the page the user viewed, search keywords, record IDs, or information contained in the query string.

`Referer` is not a credential and is not proof of authentication. The server must not use it as the sole basis to determine identity, access permissions, or the validity of a request. It is navigation metadata that can be missing, restricted by the browser, or forged by non-browser clients.

## 2. Distinguishing the Referer Header and Referrer-Policy

The two names look similar, but they serve different roles:

| Component | Role |
| --- | --- |
| `Referer` request header | The referrer value that the browser sends in a specific request, if the policy allows it. |
| `Referrer-Policy` response header | The policy applied by a document or response to decide how much referrer information is sent in subsequent requests. |
| `<meta name="referrer">` | A way to declare the policy in HTML when it is not configured via a response header. |
| `referrerpolicy` attribute | Overrides or refines the policy for a specific request-initiating element, such as a link or image, if the element supports this attribute. |
| `RequestInit.referrerPolicy` | Selects the policy for a request created with the Fetch API. |

For example, the server returns a response for a page:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Referrer-Policy: strict-origin-when-cross-origin
```

The browser applies the document's policy to requests originating from that document, including navigations and resource loads. A separate policy can be set on an element or request when stricter limits are needed. It is best to configure this via an HTTP response header because the header is applied early, before the browser parses the HTML content and starts loading resources.

## 3. Which Parts of a URL Can Be Sent?

A URL can contain multiple components:

```text
https://user:password@app.example.com:8443/account/123?email=a%40example.com#settings
\___/   \____________/ \_______________/ \_________/ \________/ \____________/ \_______/
scheme      userinfo          host:port       path       query      fragment
```

In `Referer`, browsers do not send the username/password in userinfo and do not send the fragment (`#...`). However, the path and query can be sent depending on the directive. This is why secrets should not be placed in the path or query, nor should you assume that fragments are handled the same way as queries.

Examples of sensitive URLs:

```text
https://app.example/reset-password?token=secret-reset-token
https://app.example/patient/record/12345
https://app.example/search?q=internal+acquisition+plan
```

If the page above loads images, scripts, fonts, or analytics from a third party under a policy that sends the full URL, the resource provider can receive the path/query via `Referer`. If the user clicks an external link, the destination website can also receive that information.

A fragment should not be treated as an absolutely safe place to store secrets. Fragments are generally not sent in HTTP requests or `Referer`, but they can still be read by JavaScript on the page, appear in browser history, be recorded in telemetry, or leak when users copy/share the URL.

## 4. Referrer-Policy Directives

`Referrer-Policy` supports the following values. The table assumes the source document is HTTPS and compares same-origin requests, cross-origin requests still over HTTPS, or downgrades from HTTPS to HTTP.

| Directive | Same origin | Cross-origin at same security level | Downgrade HTTPS → HTTP |
| --- | --- | --- | --- |
| `no-referrer` | Do not send | Do not send | Do not send |
| `no-referrer-when-downgrade` | Full URL | Full URL | Do not send |
| `origin` | Origin only | Origin only | Origin only |
| `origin-when-cross-origin` | Full URL | Origin only | Origin only |
| `same-origin` | Full URL | Do not send | Do not send |
| `strict-origin` | Origin only | Origin only | Do not send |
| `strict-origin-when-cross-origin` | Full URL | Origin only | Do not send |
| `unsafe-url` | Full URL | Full URL | Full URL |

"Full URL" in the table excludes userinfo and fragment. With `origin`, the browser sends only the scheme, host, and applicable port, for example `https://app.example.com/`.

### 4.1. `no-referrer`

Does not send `Referer` in requests originating from a document with this policy. This is a strong choice when a page handles sensitive information and has no need to share the navigation source.

```http
Referrer-Policy: no-referrer
```

The advantage is a significant reduction in URL information disclosed via headers. The limitation is that analytics systems, partner links, or flows that need to know the traffic source will not receive a referrer. Do not use referrer for measurement if that data is not genuinely needed.

### 4.2. `same-origin`

Sends the referrer URL only when the request is same-origin. When the request goes to another origin, no header is sent.

```http
Referrer-Policy: same-origin
```

This policy is suitable when an application wants to keep internal navigation information but does not want to disclose even the origin externally. Note that different subdomains are cross-origin, even though they may belong to the same site.

### 4.3. `origin`

Sends only the origin, without the path or query. For example:

```http
Referrer-Policy: origin
```

This policy still sends the origin when navigating from HTTPS to HTTP. If you need to block disclosing even the origin on downgrade, use `strict-origin` or `strict-origin-when-cross-origin`.

### 4.4. `strict-origin`

Sends the origin when the request has an equal or higher security level than the source document; does not send a referrer when downgrading from HTTPS to HTTP.

```http
Referrer-Policy: strict-origin
```

This policy does not disclose the path/query even for same-origin requests. It is suitable when the source needs to be shared at the site/origin level without revealing the specific page.

### 4.5. `strict-origin-when-cross-origin`

This is the common default in modern browsers when a website does not set another policy:

- Same-origin requests: send full URL.
- Cross-origin requests without downgrade: send origin only.
- HTTPS-to-HTTP downgrade requests: do not send referrer.

```http
Referrer-Policy: strict-origin-when-cross-origin
```

This policy balances internal navigation diagnostics with limiting URL exposure to external websites. However, the path/query can still appear in same-origin requests. If internal URLs contain tokens or sensitive data, the default policy is not enough to protect them from same-origin logs and scripts.

### 4.6. `origin-when-cross-origin`

Sends the full URL for same-origin requests and only the origin for cross-origin requests. Unlike `strict-origin-when-cross-origin`, this policy does not block the referrer just because the request is a downgrade.

```http
Referrer-Policy: origin-when-cross-origin
```

Because it can still send the origin on downgrade, consider carefully when an HTTPS page makes requests to HTTP endpoints. In production applications, avoid mixed content and prefer a policy that controls downgrades.

### 4.7. `no-referrer-when-downgrade`

Sends the full URL unless the request goes from a higher security level to a lower one, such as HTTPS to HTTP. This used to be the default in many older browsers, but it can disclose the path/query to external origins when both are HTTPS.

```http
Referrer-Policy: no-referrer-when-downgrade
```

Do not choose this policy for new applications unless there is a specific compatibility requirement. `strict-origin-when-cross-origin` generally restricts information better.

### 4.8. `unsafe-url`

Sends the full URL for same-origin, cross-origin, and even downgrade requests. This is the policy most likely to leak paths and queries.

```http
Referrer-Policy: unsafe-url
```

Do not use it on pages with sensitive information. Consider it only in tightly controlled systems with a clear business reason and after verifying that URLs contain no sensitive data. Even when using `unsafe-url`, browsers still do not send userinfo or fragments in `Referer`.

## 5. Choosing a Policy for Each Application Type

There is no single optimal policy for every page. Consider the data in the URL, navigation needs, and third parties loaded on the page.

| Page type | Recommended starting policy | Reason |
| --- | --- | --- |
| Public pages, general content | `strict-origin-when-cross-origin` | Preserves the full URL for internal navigation, sends only the origin externally, and blocks downgrades. |
| Account pages, internal dashboards | `strict-origin` or `same-origin` | Avoids sending path/query externally; choose `same-origin` if you do not want to disclose even the origin externally. |
| Pages handling health, financial, or sensitive records | `no-referrer` | Does not share the source URL via requests originating from the page. |
| OAuth/OIDC callback or password reset pages | `no-referrer` combined with clean URLs and no unnecessary third-party resources | Reduces the chance of codes/tokens in the URL being sent to other resources. |
| Pages with partner links requiring traffic-source measurement | `strict-origin-when-cross-origin` or a per-link policy | Shares only the necessary level of information; avoids sending path/query when not needed. |

This is a starting point, not a replacement for a threat model. If a page contains tokens in the query string, remove the tokens from the URL as soon as possible; changing the policy does not fix the fact that the token has already appeared in browser history, server logs, or analytics.

## 6. Configuring the Policy via HTTP Response Headers

Configure `Referrer-Policy` on HTML document responses from the web server, reverse proxy, or CDN:

```http
Referrer-Policy: strict-origin-when-cross-origin
```

For sensitive areas, a stricter policy can be applied on the corresponding routes:

```http
Referrer-Policy: no-referrer
Cache-Control: no-store
```

Example Nginx configuration for a standard website:

```nginx
location / {
    add_header Referrer-Policy "strict-origin-when-cross-origin" always;
}

location /account/ {
    add_header Referrer-Policy "no-referrer" always;
    add_header Cache-Control "no-store" always;
}
```

This is an example configuration; check how your server inherits `add_header`, error responses, redirects, and nested locations. If a CDN or reverse proxy also adds headers, avoid emitting multiple conflicting policies. Inspect the final response that the browser actually receives.

Response headers have the advantage of being sent before the browser parses HTML. For pages rendered through multiple proxy layers, verify the header in production/staging using the Network panel or an appropriate HTTP command.

## 7. Configuring via Meta Elements

You can declare the policy inside `<head>`:

```html
<head>
  <meta name="referrer" content="strict-origin-when-cross-origin">
</head>
```

For sensitive pages:

```html
<head>
  <meta name="referrer" content="no-referrer">
</head>
```

A meta policy takes effect only after the browser reads the tag. If the document has already loaded resources or initiated navigations before that point, those earlier requests cannot be retroactively protected. Therefore, a response header is the more reliable choice; meta is useful when you cannot configure the server or as a declarative layer inside the document.

Do not place multiple different referrer meta tags expecting them to combine into a safe policy. Choose one clear policy and inspect both the response headers and the final HTML.

## 8. Per-Link and Per-Resource Configuration

### 8.1. HTML Links

The `referrerpolicy` attribute allows reducing referrer information for a specific link:

```html
<a
  href="https://partner.example/offer"
  referrerpolicy="no-referrer"
>
  Open partner
</a>
```

If you want to send no referrer and also prevent the destination page from accessing `window.opener`, you can use:

```html
<a href="https://partner.example/offer" rel="noreferrer">
  Open external site
</a>
```

`rel="noreferrer"` prevents sending a referrer; in modern browsers, it also implies `noopener` behavior, preventing the new page from controlling the opening window via `window.opener`. If you only need to control the referrer, use `referrerpolicy` to express the intent clearly.

### 8.2. Images, Scripts, Iframes, and Other Resources

Many HTML elements support the `referrerpolicy` attribute:

```html
<img
  src="https://images.cdn.example/banner.webp"
  alt="Banner"
  referrerpolicy="no-referrer"
>

<iframe
  src="https://embed.vendor.example/widget"
  title="Widget"
  referrerpolicy="strict-origin"
></iframe>

<script
  src="https://cdn.example/library.js"
  referrerpolicy="no-referrer"
></script>
```

Verify attribute support for the element type and target browsers. If a third-party resource does not need to know which page loaded it, `no-referrer` can reduce the information sent to the provider. Hiding the referrer does not replace script-source controls, Subresource Integrity, or CSP.

### 8.3. Fetch API

The Fetch API allows setting `referrerPolicy` per request:

```js
const response = await fetch("https://metrics.example/collect", {
  method: "POST",
  headers: {
    "Content-Type": "application/json"
  },
  body: JSON.stringify({ event: "page-view" }),
  referrerPolicy: "no-referrer"
});
```

`referrerPolicy` controls only the request's referrer information; it does not strip URLs from the body, query, custom headers, or analytics data that the application explicitly sends. Do not put sensitive information into the payload just because the request uses `no-referrer`.

## 9. `document.referrer` on the Destination Page

The receiving page can read `document.referrer` to see the referrer the browser sent for that navigation:

```js
if (document.referrer) {
  console.log("Source page:", document.referrer);
} else {
  console.log("No referrer provided.");
}
```

The value can be empty if the user opened the URL directly, navigated from a bookmark, the browser suppressed the referrer, or the source page's policy blocked it. If the policy sends only the origin, `document.referrer` on the destination page also contains only the origin. Do not use `document.referrer` as login proof, a CSRF token, or an authorization basis.

`document.referrer` describes the navigation source of the current document, not a list of every page the user has visited. Nor does it guarantee the user clicked a link; the navigation could have been triggered by a script, form, redirect, or the browser.

## 10. Referrers and Sensitive URL Flows

### 10.1. Password Reset and Magic Links

A password reset link typically has a single-use token in the URL. If the reset page loads third-party scripts, images, or analytics before handling the token, the URL can be disclosed via the referrer if the policy allows sending the path/query.

Measures to apply:

- Use `Referrer-Policy: no-referrer` for reset/magic-link routes.
- Do not load analytics, ads, widgets, or unnecessary third-party resources on the token-handling page.
- Use random, short-lived, single-use tokens bound to the right user.
- After verifying the token, establish a server-side session or transaction state and switch to a clean URL via an appropriate redirect or `history.replaceState()`.
- Do not write URLs containing tokens into access logs, APM, error tracking, or analytics.
- Do not treat a referrer policy as a substitute for one-time tokens and server-side validation.

### 10.2. OAuth/OIDC Callbacks

An authorization code can appear in the query string at the callback. The code must be protected with PKCE, `state`, short expiration, and single-use rules. The callback page should avoid loading third-party resources before processing the code, use a restrictive referrer policy, and avoid sending the intact callback URL to analytics.

After successfully processing the callback, the application should transition to a clean internal URL. Do not log raw codes, states, or tokens. `Referrer-Policy` helps reduce one leakage path when the callback navigates or loads resources, but it does not remove the code from the callback request that already reached the server or from browser history.

### 10.3. Search and Personal Data in Query Strings

Query strings may contain emails, record numbers, search keywords, or internal filters. If these values are sensitive, consider POST or server-side state instead of putting them in the URL. If a shareable URL is needed, include only non-sensitive data that is permitted to be public.

## 11. Referrer-Policy Does Not Prevent All URL Leaks

A referrer policy controls only the referrer information the browser sends in requests. It does not address other leakage channels:

| Channel | Example | Additional mitigation |
| --- | --- | --- |
| Browser history | A token in the query can still remain in navigation history. | Do not put secrets in URLs; use short-lived tokens and clean the URL after handling. |
| Server/proxy logs | A request to an endpoint with a token in the path/query is written to access logs. | Redact sensitive queries/paths, restrict log access, and set retention. |
| Analytics/error tracking | A script logs `location.href`, query, or route into events. | Allowlist fields to collect, strip sensitive queries, and govern SDKs. |
| Redirect chains | A sensitive URL passes through multiple endpoints or tracking systems. | Avoid unnecessary redirects, validate destinations, and do not pass secrets in URLs. |
| Same-origin JavaScript | A script reads `location.href`, query string, or fragment. | Prevent XSS, minimize third-party scripts, and do not put secrets in URLs. |
| Manual user sharing | The URL is copied, screenshotted, or sent via chat. | Design URLs without secrets and provide safe sharing mechanisms. |
| Browser extensions or device software | Extensions with permission to read pages/history. | Minimize sensitive data on the client; apply device governance per the threat model. |

A sensitive URL can be logged on the receiving server even when `Referrer-Policy: no-referrer` is properly set, because that URL itself is the request target. The policy does not strip data already sent in the request URL.

## 12. Redirects and Referrers

Redirects can send a URL through multiple systems. For example, page A redirects to tracker B before reaching page C. Each hop is a separate request/response, and the browser computes the referrer according to the active policy, previous URL, and redirect rules. Do not rely on redirects to automatically strip all sensitive queries.

If a URL containing a token is redirected to another URL, the token can appear in intermediate endpoint logs or be forwarded via `Location`. Design redirects so they do not carry credentials, validate the token at the required endpoint, and then construct a clean destination URL. Check both server-side redirects and JavaScript-driven navigations.

For external links, use `rel="noreferrer"` or an appropriate `referrerpolicy` if you do not want the destination page to receive the navigation source. For pages receiving sensitive data, set the policy on that page's own response to restrict subsequent requests.

## 13. Testing Procedure with DevTools

Create two test origins, such as `https://app.test` and `https://partner.test`. On the app page, create a URL with a synthetic marker in the path/query; do not use real tokens or personal data.

1. Configure `Referrer-Policy: strict-origin-when-cross-origin` on the app response.
2. Load the document and inspect the response header in Network.
3. Click the link to partner; select the navigation request and inspect the `Referer` request header.
4. Try loading cross-origin images/scripts to observe the referrer on subresource requests.
5. Change the policy successively to `no-referrer`, `origin`, `same-origin`, `strict-origin`, and `unsafe-url`; compare the actual headers.
6. Add `referrerpolicy="no-referrer"` to a link and confirm that only that request is restricted by the attribute.
7. Execute `fetch()` with `referrerPolicy: "no-referrer"` and inspect the request.
8. On the partner page, read `document.referrer` and compare it with the header shown in DevTools.
9. Test navigating from HTTPS to HTTP in the lab if the environment allows; confirm that strict policies do not send a referrer on downgrade.
10. Inspect redirect chains, final URLs, server logs, and analytics to identify leakage paths beyond `Referer`.

In the Network panel, the `Referer` header is direct evidence of the data the browser sent in that request. `document.referrer` is the receiving document's view. Both places may show the same navigation information, but neither is an API for determining identity or permissions.

When testing, remember to clear cache or use a fresh test profile if needed to avoid stale cached responses. Inspect the actual HTML response behind CDN/proxy layers; having the header configured in source code does not guarantee it reaches the browser.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `unsafe-url` site-wide | Path and query can be sent to external origins, even on downgrade. | Use `strict-origin-when-cross-origin` or a stricter policy. |
| Thinking `strict-origin-when-cross-origin` hides path/query everywhere | Same-origin requests can still receive the full URL. | Use `same-origin`, `strict-origin`, or `no-referrer` for sensitive routes. |
| Placing meta referrer only after scripts/images | Requests initiated before the browser reads the meta tag may already have sent a referrer under the previous policy. | Set an HTTP response header; if using meta, place it early in head. |
| Putting reset tokens in the query and relying solely on no-referrer | Tokens can still enter history, server logs, analytics, or shared URLs. | Design one-time tokens, redact logs, avoid third-party loads, and clean the URL. |
| Using `document.referrer` to authenticate requests | Referrer can be empty, truncated, or forged by non-browser clients. | Use sessions, CSRF tokens, and server-side authentication and authorization. |
| Assuming CORS controls referrers | CORS controls response reading permissions; Referrer-Policy controls referrer metadata. | Configure each mechanism separately according to its purpose. |
| Forgetting third-party links or iframes | Providers can receive more source URL information than necessary. | Set `referrerpolicy` on elements or a strict policy on the page. |
| Not checking production responses | CDNs/proxies can overwrite or strip headers. | Check the actual headers in Network in the deployed environment. |

## 15. Practice Exercise

Build a test page with a dashboard, a simulated password reset page, and a link to an external origin. Use only non-sensitive markers.

1. Set the response header `Referrer-Policy: strict-origin-when-cross-origin` for public pages.
2. Create the route `/account/demo-record?marker=private-demo` and observe the referrer when loading same-origin and cross-origin resources.
3. Apply `no-referrer` to the simulated reset route; verify that images, scripts, and external navigations do not receive `Referer`.
4. Add one link with `referrerpolicy="origin"` and one link with `rel="noreferrer"`; compare the header and `window.opener` on the destination page.
5. Call the Fetch API with different `referrerPolicy` values and inspect Network.
6. Create a simulated OAuth callback with a query marker, process the marker, then use `history.replaceState()` to clean the URL; inspect server logs and test analytics.
7. Try `strict-origin`, `same-origin`, `origin-when-cross-origin`, and `unsafe-url` in the lab to observe differences.
8. Write recommended policies for public pages, dashboards, login callbacks, and sensitive-data-handling pages; explain your reasoning.

You have completed the practice exercise when you can accurately predict which part of the URL will appear in `Referer`, know how to set policies at the response/element/request levels, and identify URL leakage channels that still exist even when the browser does not send a referrer.
