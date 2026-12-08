# Referrer Header: Controlling URL Information Sent to Other Pages

When a user opens a link or the browser loads a resource from a page, the browser can send the source page's URL in an HTTP request header named **Referer**. This header tells the destination server where the request came from, but if the source URL contains a sensitive path or query, that information can be disclosed to websites, analytics services, CDNs, or logging systems on the receiving side.

The HTTP header name is **Referer** — a historical misspelling preserved in the protocol standard. The name of the mechanism and response header that controls it is **Referrer-Policy**. This policy determines whether the browser sends the full URL, only the origin, or no referrer information at all. Applications need to set an explicit policy and avoid putting secrets in URLs, because Referrer-Policy does not remove URLs from browser history, server access logs, or other recording channels.

This lesson belongs to the **Referrer and URL Leaks** chapter, on the topic **Referrer header**, within **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY**: analyzing security boundaries between the browser, origins, cookies, and web applications to understand the Same-Origin Policy, CORS, and isolation mechanisms; practicing defenses against XSS, CSRF, and clickjacking using CSP, Trusted Types, and security headers; and verifying actual behavior.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain the role of the HTTP Referer header and why the header name has only one "r" in Referer.
2. Distinguish between Referer, Referrer-Policy, document.referrer, and the Origin header.
3. Describe which URL is sent under each Referrer-Policy.
4. Set policies on HTTP responses, HTML meta tags, elements, and Fetch requests.
5. Identify leaks of paths, query parameters, identifiers, and tokens via referrers.
6. Understand the effects of same-origin, cross-origin, and HTTPS-to-HTTP downgrades.
7. Design login, password reset, and OAuth callback pages to reduce URL leaks.
8. Inspect redirect chains, subresources, and third-party requests using DevTools.
9. Understand the limitations of the Referer header in CSRF defense and logging.
10. Build a checklist to control referrers in production.

## 2. What Is the Referer Header?

Referer is an HTTP request header that the user agent can send to indicate the source URL that led to the current request. For example:

```http
GET /collect HTTP/1.1
Host: analytics.example.test
Referer: https://shop.example.test/products/item-42?campaign=spring
```

The server at analytics.example.test can record that the request to /collect originated from a product page on shop.example.test. If the source URL contains an email, order ID, search query, or token, that information can be sent along with the header.

### Header Names and Terminology

| Name | Role |
| --- | --- |
| Referer | HTTP request header containing the referrer URL according to the browser's policy. |
| Referrer | Term referring to the source URL/page in the web platform and standards documentation. |
| Referrer-Policy | HTTP response header controlling what referrer information is sent in requests originating from the document. |
| document.referrer | JavaScript property indicating the referrer of the current document, already restricted by the browser's policy. |
| Origin | HTTP request header containing the scheme, host, and port of the origin, without path/query. |

The Referer header name is spelled exactly like that in HTTP. When configuring servers, do not change it to Referrer; HTTP header names are case-insensitive, but the standard spelling remains Referer.

### The Browser Determines the Header Value

Referer is a browser-controlled request header. Normal JavaScript cannot manually set or override Referer via Fetch/XHR because it is a forbidden request-header name. Applications should control it using Referrer-Policy or the supported referrerpolicy attribute.

Do not assume every request has a Referer. Browsers may omit the header due to policy, privacy settings, extensions, navigation type, or execution environment. Non-browser clients can also forge arbitrary values.

### Which Parts of a URL Can Appear?

A referrer URL can include:

- Scheme, such as https.
- Host and port.
- Path.
- Query string.

Browsers strip the fragment and userinfo from the Referer value. For example, the fragment after `#` is not sent in Referer; embedded username/password values in the URL are also not sent. Even so, fragments should not be used to store secrets because JavaScript on the same page, browser history, extensions, or telemetry tools can still access them.

## 3. What Does Referrer-Policy Control?

Referrer Policy determines how much information the browser includes in Referer for a request. Policies can apply to navigations, subresources, and Fetch requests, configured either at the document level or per request/element.

In modern browsers, **strict-origin-when-cross-origin** is the common default if a page does not declare another policy. Do not rely on defaults as a controlled security configuration; set an explicit policy on the application's responses.

### Policy Table

| Policy | Same origin | Cross-origin | HTTPS down to HTTP |
| --- | --- | --- | --- |
| no-referrer | Do not send | Do not send | Do not send |
| no-referrer-when-downgrade | Send full URL | Send full URL | Do not send |
| origin | Send origin only | Send origin only | Still send origin |
| origin-when-cross-origin | Send full URL | Send origin only | Send origin only |
| same-origin | Send full URL | Do not send | Do not send if cross-origin |
| strict-origin | Send origin only | Send origin only | Do not send |
| strict-origin-when-cross-origin | Send full URL | Send origin only | Do not send |
| unsafe-url | Send full URL | Send full URL | Send full URL |

Full URL in the table still excludes fragments and userinfo. The strict-origin-when-cross-origin policy keeps the path/query for same-origin requests, sends only the origin when requests go to a different origin, and drops the referrer when downgrading from HTTPS to HTTP.

### no-referrer

Does not send Referer:

```http
Referrer-Policy: no-referrer
```

This is an appropriate choice for callbacks or pages handling sensitive data where there is no need to share the referrer. Requests made by the page will not send the source URL under this policy.

### strict-origin-when-cross-origin

Example:

```http
Referrer-Policy: strict-origin-when-cross-origin
```

Behavior:

- Same-origin requests can send the full URL, including path and query.
- Cross-origin requests send only the scheme, host, and port.
- Requests from HTTPS to HTTP do not send Referer.

This is a practical baseline for many websites, but it does not protect secrets in the URL from the source server's own logs or from same-origin scripts. If a sensitive page's path/query must not be sent even in same-origin requests, choose a stricter policy for that page.

### origin

Sends only the origin, without path/query:

```http
Referrer-Policy: origin
```

For example, from https://shop.example.test/account/reset?token=demo to another resource, the browser sends only https://shop.example.test/ under this policy. The origin still reveals the source website, but does not reveal the route or query.

### same-origin

Sends the full URL only when the target request is same-origin; cross-origin requests have no Referer:

```http
Referrer-Policy: same-origin
```

This policy is useful when an application wants to retain referrers internally within the origin while not sharing source information with other hosts. Note that different subdomains or different ports are different origins.

### unsafe-url

Sends the full URL for both same-origin and cross-origin requests, including downgrade scenarios:

```http
Referrer-Policy: unsafe-url
```

The policy name reflects the risk: paths and queries can be disclosed to other origins. Do not use it on pages with personal data, tokens, reset codes, sensitive search queries, or internal routes.

### Legacy Policies

no-referrer-when-downgrade used to be a common default. This policy still sends the full URL when transitioning from HTTPS to another HTTPS origin; it only drops the referrer on downgrade. origin-when-cross-origin limits cross-origin information to the origin, but lacks the strict rule to drop the referrer on downgrade. For new applications, prefer modern, explicitly configured policies.

## 4. Origin and Referer Are Not the Same

Origin is the tuple of scheme, host, and port. Referer is the source URL, which may also include path/query depending on the policy.

Example:

```text
Source page:
https://shop.example.test/orders/ORDER-123?email=user@example.test

Origin:
https://shop.example.test

Referer may be:
https://shop.example.test/orders/ORDER-123?email=user@example.test
or only:
https://shop.example.test/
or no header.
```

### Comparison

| Attribute | Origin | Referer |
| --- | --- | --- |
| Contains scheme/host/port | Yes | Yes, if sent |
| Contains path/query | No | May be present |
| Controlled by Referrer-Policy | No | Yes |
| Common purpose | CORS and request-origin/CSRF checks | Source page info and analytics |
| May be absent | Yes, depending on request/context type | Yes |
| Can be forged by non-browser clients | Yes | Yes |

The Origin header is not removed by Referrer-Policy. When a server needs to check Origin for CORS or CSRF, do not assume a no-referrer policy will make Origin disappear.

### Do Not Use Referer as Identity or Authorization

Referer is only a signal of the request's origin/source. It does not prove that the user is logged in, has permission to access the resource, or that the request was not forged. Non-browser clients can craft the header manually; browsers may also omit the header depending on policy.

If using Origin/Referer as a CSRF check layer, design it according to the threat model and combine it with cookie policies, CSRF tokens, or appropriate controls. Do not use Referer instead of server-side session authentication or authorization.

## 5. Situations That Expose URLs via Referer

### Links to External Websites

Suppose the user is on the page:

```text
https://shop.example.test/search?q=medical+condition&customer=123
```

Then clicks a link to a partner:

```html
<a href="https://partner.example.net/">Open partner</a>
```

If the policy allows sending the full URL cross-origin, the partner website can receive the path/query in Referer. With strict-origin-when-cross-origin, the browser sends only the origin, but if the policy is set to unsafe-url, the query can leak.

### Loading Third-Party Resources

A page might load:

- Tracking images/pixels.
- Analytics scripts.
- Fonts or stylesheets from a CDN.
- Embedded videos.
- Chat widgets or ads.

Requests to third parties may carry Referer depending on the policy. If the policy is permissive, the current URL can reveal route names, object IDs, or queries. Third-party scripts running in the page can also access a wide range of DOM data that Referrer-Policy does not control.

### Redirecting Across Multiple Hosts

A request or navigation may go through a redirect chain:

```mermaid
flowchart LR
    A["Source page"] -->|"Request"| B["Redirect host"]
    B -->|"3xx Location"| C["Destination host"]
    C --> D["Subsequent resource loads"]
```

A redirect does not automatically ensure source information has been stripped. The request's referrer policy and policies applied to subsequent steps in the chain affect the sent value. A redirect response can supply a Referrer-Policy for the next request under Fetch rules. Test each hop in target browsers and avoid putting secrets in URLs in the first place.

### Internal URLs Containing Sensitive Data

Risky examples:

- /reset-password?token=...
- /oauth/callback?code=...
- /invoice/12345?email=...
- /search?q=diagnosis...
- /account/user-identifier/settings
- /download?temporarySignature=...

Even when a policy blocks cross-origin Referer, the URL can still appear in the source server's own request logs, browser history, monitoring, screenshots, or telemetry. Avoid placing sensitive data in URLs unless necessary.

## 6. Ways to Set Referrer-Policy

### HTTP Response Header

This is the recommended approach as the server-side default configuration:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Referrer-Policy: strict-origin-when-cross-origin
```

Nginx example:

```nginx
add_header Referrer-Policy "strict-origin-when-cross-origin" always;
```

Express example:

```js
app.use((req, res, next) => {
  res.setHeader(
    'Referrer-Policy',
    'strict-origin-when-cross-origin'
  );
  next();
});
```

Set the header at the reverse proxy or application according to the deployment architecture. Check HTML pages, error pages, redirect responses, and sensitive routes; do not configure only one response path and assume all responses carry the header.

### HTML Meta Element

The policy can be set in head:

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="referrer" content="strict-origin-when-cross-origin">
  <title>Store Page</title>
</head>
<body>
  ...
</body>
</html>
```

The meta element is useful when server configuration cannot be changed, but response headers configure the policy clearly from the start of the response and apply more consistently. Place the meta tag early in head, before content that triggers requests.

### The referrerpolicy Attribute on Elements

An element can set a specific policy for the request it generates:

```html
<img
  src="https://images.example.net/banner.png"
  referrerpolicy="no-referrer"
  alt="Banner">

<iframe
  src="https://video.example.net/embed/demo"
  referrerpolicy="strict-origin"
  title="Demo video">
</iframe>

<a
  href="https://partner.example.net/"
  referrerpolicy="origin">
  Open partner
</a>
```

Per-element policies help reduce the information sent to a specific destination. If there is no need to supply a referrer, no-referrer is usually the clearer choice.

### rel=noreferrer for Links

```html
<a href="https://external.example.net/" rel="noreferrer">
  Open external website
</a>
```

rel=noreferrer instructs the browser not to send Referer for that navigation. In HTML, noreferrer also has an effect equivalent to noopener on links, preventing the destination page from accessing window.opener.

### Fetch API

Fetch allows setting a per-request referrer policy:

```js
await fetch('https://metrics.example.net/collect', {
  method: 'POST',
  body: JSON.stringify({ event: 'page_view' }),
  headers: {
    'Content-Type': 'application/json'
  },
  referrerPolicy: 'no-referrer'
});
```

This is the policy for that Fetch request. You cannot use this property to manually set an arbitrary Referer header. The browser still controls the header value according to Fetch and Referrer Policy.

### document.referrer

A page can read:

```js
console.log(document.referrer);
```

The value may be the full URL, origin only, or an empty string depending on the policy and navigation method. Direct navigation, bookmarks, browser privacy behavior, or a no-referrer policy can cause the value to be empty.

Do not use document.referrer as reliable proof of traffic source, user identity, or permissions. Also do not send this value verbatim to analytics if not needed; strip queries/paths or store only a normalized origin.

## 7. Choosing a Policy by Page Type

Not every page needs the same level of information. A site-wide policy serves as a baseline; sensitive pages may require stricter policies.

| Page type | Suggested policy | Reason |
| --- | --- | --- |
| Public content pages | strict-origin-when-cross-origin | Gives same-origin requests full context; cross-origin sees only origin. |
| Profile/account pages | same-origin or no-referrer | Avoids sharing routes/identifiers with other hosts. |
| Password reset pages | no-referrer | Avoids sending URLs containing tokens to subresources/other destinations. |
| OAuth/OIDC callbacks | no-referrer | Authorization codes should not travel via Referer to other resources. |
| Checkout/payment pages | no-referrer or strict policy per requirements | Reduces leakage of route/order context. |
| Pages with third-party embeds | no-referrer or origin | Limits source page information sent to embeds. |
| Individual external links | rel=noreferrer | Disables referrer only for that specific navigation. |

Choose policies based on real requirements and testing. same-origin still sends the full URL for internal requests; if the path/query contains secrets and internal scripts/services do not need to know them, use no-referrer or remove secrets from the URL.

## 8. Protecting Sensitive URLs

### Do Not Put Long-Lived Credentials in URLs

Do not put access tokens, refresh tokens, session IDs, passwords, API keys, or long-lived secrets into paths, queries, or fragments. URLs can be stored across many systems outside the application's control.

If a flow requires a URL containing a one-time code, such as password reset or an OAuth authorization code, you must:

- Ensure tokens/codes have high entropy and short lifetimes.
- Make them single-use and bind them to the right transaction/client.
- Never use a code in place of an access token.
- Set Referrer-Policy no-referrer on callback/reset responses.
- Avoid loading unnecessary third-party scripts, pixels, or assets on that page.
- Redact sensitive queries from access logs, proxies, APM, and analytics.
- Remove sensitive parameters from the address bar once the server has safely processed them.

### Password Reset Page

Reset emails often have to contain a link with a one-time token. When the browser opens the link:

1. The server verifies the token, expiration, and unused status.
2. The server creates an appropriate reset transaction/session and consumes the token according to the workflow.
3. The response sets Referrer-Policy no-referrer and Cache-Control no-store.
4. The page does not load analytics, ads, or third-party scripts.
5. Once the token is handled, the application can use history.replaceState to replace the displayed URL with a clean route.
6. The server does not write raw tokens to logs.

Example response headers:

```http
Referrer-Policy: no-referrer
Cache-Control: no-store
Pragma: no-cache
```

history.replaceState only changes the displayed URL in the current history entry; it does not erase URL copies already written to access logs or collected earlier. Therefore, server-side redaction remains essential.

### OAuth/OIDC Callback

The Authorization Code Flow typically returns code and state via the callback URL. The code is a short-lived credential used to exchange for tokens, not an access token.

The callback needs to:

- Verify state and the PKCE verifier against the transaction.
- Verify the issuer/response per the OIDC flow if applicable.
- Exchange the code at the token endpoint with the matching client/redirect URI.
- Set Referrer-Policy no-referrer.
- Avoid loading third-party resources before processing the code.
- Not log queries containing code/state.
- Clean the URL after processing.

Do not forward codes or tokens to analytics events, error reports, or navigation links.

### Minimize Sensitive Data in Paths/Queries

Instead of:

```text
/orders/ORDER-93821?email=person@example.test&access_token=...
```

Prefer URLs without PII/credentials:

```text
/orders/current
```

The server identifies the resource from the authenticated session and checks authorization. If a resource identifier is needed in the URL, use an identifier that carries no secret meaning and still enforce access control checks.

## 9. Third-Party Resources and Analytics

A page may send referrers to many services without the user clearly noticing. Inventory off-origin resources:

- Analytics and tag managers.
- Tracking pixels/advertising.
- Video/audio embeds.
- CDNs and image hosts.
- Chat/support widgets.
- A/B testing scripts.

### Reduce Shared Information

- Use Referrer-Policy no-referrer or origin on sensitive pages.
- Set per-element referrerpolicy on iframe/img/script/link elements when needed.
- Load only genuinely necessary third-party resources.
- Do not send full URLs to analytics if only page category is needed.
- Strip sensitive query parameters before creating telemetry.
- Use CSP to restrict connect-src, img-src, script-src, and frame-src as needed.
- Audit vendors receiving Referer and their log retention periods.

Referrer-Policy controls only referrer information in requests. It does not prevent third-party scripts already running in the page from reading the DOM, localStorage, or data the script is allowed to access. Evaluate third-party scripts as privileged dependencies in the page.

### Analytics Should Normalize URLs

Instead of sending document.location.href or document.referrer verbatim, construct a page identifier with sensitive queries/paths removed:

```js
function safePageContext() {
  const url = new URL(window.location.href);

  return {
    origin: url.origin,
    pageCategory: classifyPath(url.pathname)
  };
}

function safeReferrerOrigin() {
  if (!document.referrer) return null;

  try {
    return new URL(document.referrer).origin;
  } catch {
    return null;
  }
}
```

classifyPath should map routes to predefined group names without sending user IDs or order codes. Do not assume stripping queries alone is enough if the path still contains PII or secrets.

## 10. Redirect Chains and Referrer-Policy

Redirects can occur in login middleware, canonical URLs, CDNs, short links, and OAuth flows. When investigating, examine the entire chain rather than looking only at the final request.

### What to Observe

- Which Referer does the first request send?
- Does the 3xx response include Referrer-Policy?
- Which Referer does the next request send?
- Is there a transition from HTTPS to HTTP?
- Does the origin or host change at each hop?
- Does the URL path/query contain sensitive data?

A redirect response can influence the policy applied to the subsequent request under Fetch rules. Exact behavior also depends on the initiator, response, and browser; test across supported browsers. Do not use redirects as a way to clean URLs or hide secrets.

### Do Not Confuse Location and Referer

| Header | Direction | Meaning |
| --- | --- | --- |
| Location | Response | Server specifies the destination URL for a redirect or certain other responses. |
| Referer | Request | Browser may send the source URL of the request. |
| Referrer-Policy | Response | Server specifies the referrer policy for related requests. |

Location may contain the destination URL; Referer indicates the source. Both should avoid carrying credentials or unnecessary sensitive data.

## 11. Server Logging and Privacy

Even when the browser does not send Referer, the origin server still receives the full request URL and can write it to access logs. Reverse proxies, CDNs, WAFs, APMs, and analytics can also log paths/queries.

### Redact URLs in Log Pipelines

Do not log raw query strings on routes containing:

- Password reset tokens.
- OAuth authorization codes or state.
- Temporary download signatures.
- Emails, phone numbers, or PII.
- Sensitive search queries.

You can log route templates, status, duration, request ID, and normalized origin/referrer. If investigation requires more detail, use field allowlists and controlled masking.

### Referer Can Also Contain Sensitive Data

When logging Referer:

- Store only the origin if analytics/security use cases do not need the path.
- Strip the query string before storing.
- Do not put raw Referer into broadly accessible logs.
- Set retention and access controls on logs.
- Avoid putting referrers into exception messages or support tickets.

### Do Not Use Referrer-Policy in Place of Logging Hygiene

The policy reduces data sent to request recipients. It does not remove URLs from the origin server's logs, browser history, or telemetry generated before the policy applied. URL protection requires coordinating route design, token handling, response headers, and logging.

## 12. Relationship with CSP, CORS, and CSRF

### CSP

Content Security Policy controls which content/script sources are permitted to load and execute. A CSP referrer directive once existed but is deprecated; use HTTP Referrer-Policy to control Referer. CSP remains useful for restricting third-party scripts, images, frames, and network destinations.

### CORS

CORS decides whether the browser allows JavaScript to read a cross-origin response. CORS does not control Referer and does not make sensitive URLs disappear. Referrer-Policy does not replace CORS either; the two mechanisms solve different problems.

### CSRF

Referer/Origin can be used as a signal to verify request origin in some CSRF defenses. However:

- Referer can be omitted due to policy or privacy settings.
- Non-browser clients can forge the header.
- Same-origin requests do not always carry the exact same headers across all contexts.
- Do not use Referer as a credential or access permission.

Combine SameSite cookies, CSRF tokens, or appropriate custom request headers, Origin checks per policy, and server-side authorization. Do not broaden allowlists by accepting every request missing a Referer without an explicit design.

## 13. Common Mistakes

| Symptom | Possible Cause | Fix |
| --- | --- | --- |
| Third-party website sees sensitive queries | unsafe-url or legacy policy sending full URL cross-origin | Set strict-origin-when-cross-origin or no-referrer; remove secrets from URLs. |
| Same-origin still sends full URL | Default strict-origin-when-cross-origin preserves full URL on same-origin | Use same-origin/no-referrer for sensitive pages. |
| Referer disappears | no-referrer, downgrade, privacy setting, or browser behavior | Do not rely on Referer for authentication/authorization. |
| document.referrer is empty | Direct navigation or policy suppressed sending | Handle null/empty cases normally. |
| Origin still appears despite no-referrer | Origin is an independent header | Evaluate Origin separately under CORS/CSRF. |
| Reset token appears in logs | Server/proxy logs raw request URL | Redact sensitive queries/paths and use short-lived, single-use tokens. |
| OAuth code reaches analytics | Callback loads third-party scripts/assets before processing | Use no-referrer, avoid third-party resources, and clean the URL after handling. |
| rel=noreferrer drops analytics source | Link intentionally suppresses referrer | Use only where privacy requires; if attribution is needed, pass non-sensitive campaign IDs via a dedicated mechanism. |
| Meta configured only, yet some responses leak | Inconsistent header/server policy or requests triggered before meta takes effect | Set response headers on the server and inspect all routes. |
| Trusting Referer to prevent CSRF | Treating source header as trustworthy proof | Use CSRF tokens/SameSite/Origin validation and server-side authorization. |

## 14. Practice: Inspecting Referer with DevTools

Practice on localhost or HTTPS staging controlled by the learner. Use only synthetic queries like demo=123; never place real tokens, emails, or personal data in test URLs.

### 14.1. Prepare Two Origins

Set up two lab servers:

| Origin | Role |
| --- | --- |
| https://app.example.test | Source page generating navigations and subresource requests. |
| https://collector.example.test | Endpoint recording request headers in the lab. |

Two different hosts are cross-origin. Use HTTPS on both to observe cross-origin policies without downgrade effects.

The source page has a synthetic URL:

```text
https://app.example.test/lab/profile?demo=123&category=books
```

Create a link:

```html
<a href="https://collector.example.test/capture">
  Open collector
</a>
```

The collector endpoint displays only the received Referer and does not store real data.

### 14.2. Test the Current Default

Do not declare a custom policy on the lab page. Open DevTools → **Network**, click the link to the collector, and inspect Request Headers.

With strict-origin-when-cross-origin, a cross-origin request from HTTPS to HTTPS normally sends only the origin:

```http
Referer: https://app.example.test/
```

Compare the result with your target browsers. If a browser has privacy settings or extensions enabled, note any differences.

### 14.3. Test unsafe-url

Set the response header on the lab page:

```http
Referrer-Policy: unsafe-url
```

Reload the page, click the link, and observe Referer on the collector. With the synthetic URL, the browser can send the full path/query. After testing, change the policy back to a safe value.

Do not test unsafe-url on URLs containing tokens, emails, or real data.

### 14.4. Test no-referrer

Change the header:

```http
Referrer-Policy: no-referrer
```

Reload and click the link. Confirm the request has no Referer. The Origin header, if present in another request, remains an independent header.

### 14.5. Compare Same-Origin and Cross-Origin

Create one capture endpoint on the same origin and one endpoint on the cross-origin collector. With strict-origin-when-cross-origin:

- Same-origin requests can carry the full URL.
- Cross-origin requests carry only the origin.

Change the policy to same-origin and verify that cross-origin requests have no Referer.

### 14.6. Test Per-Element Policies

```html
<img
  src="https://collector.example.test/pixel"
  referrerpolicy="no-referrer"
  alt="">

<a
  href="https://collector.example.test/capture"
  rel="noreferrer">
  Open collector without sending referrer
</a>
```

Observe each request and confirm that the specific policy applies to the corresponding element.

### 14.7. Test Fetch

```js
await fetch('https://collector.example.test/capture', {
  mode: 'no-cors',
  referrerPolicy: 'no-referrer'
});
```

The collector inspects the incoming request, though JavaScript cannot read the opaque response. If you need to read the response in the lab, configure CORS separately; do not confuse CORS with referrer policy.

### 14.8. Check document.referrer

On the destination page:

```js
console.log('document.referrer:', document.referrer);
```

Compare the value with the Referer received at the server. The value may be truncated or empty depending on policy/context.

### 14.9. Test a Redirect Chain

Create `/start` returning 302 to `/capture`, then try adding Referrer-Policy to the redirect response. Observe each request in Network and record the Referer header on the next hop. Repeat across target browsers to understand how policies apply across the chain.

### 14.10. Evidence to Retain

| Evidence | What to Verify |
| --- | --- |
| Default policy | Record strict-origin-when-cross-origin behavior in the lab browser. |
| unsafe-url | Synthetic URL path/query can be sent cross-origin. |
| no-referrer | Requests do not send Referer. |
| same-origin | Only same-origin requests carry a referrer. |
| Element policy | img/link elements apply individual referrerpolicy or noreferrer attributes. |
| Fetch policy | Requests follow the per-request policy in RequestInit. |
| document.referrer | Value reflects policy/context restrictions. |
| Redirect chain | Policy and Referer observed at each hop. |

## 15. Production Checklist

| Item | Review Question | Expected Outcome |
| --- | --- | --- |
| Default policy | Does every HTML response have an explicit Referrer-Policy? | Baseline set at server/reverse proxy. |
| Sensitive pages | Do reset, callback, payment, and account pages have stricter policies? | no-referrer or evaluated policy applied. |
| URL design | Do paths/queries contain tokens, emails, PII, or secrets? | Secrets removed from URLs or short-lived one-time codes used. |
| Third-party | Does the page load off-origin analytics/pixels/widgets? | Inventoried and restricted via policy/CSP. |
| Element policy | Are links/embeds needing referrer control configured individually? | Only necessary information is shared. |
| Redirects | Do redirect chains leak URLs or drop to HTTP? | Inspected per hop and kept on HTTPS. |
| OAuth callback | Are no-referrer, state/PKCE, and no third-party resources enforced? | Codes are not sent to third parties. |
| Password reset | Are tokens one-time, expiring, and redacted from logs? | Tokens consumed safely; URLs cleaned after handling. |
| Analytics | Is document.referrer or href sent verbatim? | Normalized to origin/page category with sensitive queries stripped. |
| Logging | Do proxy/APM/access logs record sensitive queries? | Redaction across all logging layers. |
| CSRF | Is Referer confused with authentication/authorization? | CSRF controls and server-side authorization in place. |
| CORS | Is CORS confused with Referrer-Policy? | Both policies configured and tested separately. |
| Browser coverage | Have target browsers and privacy settings been tested? | DevTools evidence and test matrix recorded. |

## 16. Self-Check Questions

1. Why is the HTTP header spelled Referer while the policy is spelled Referrer-Policy?
2. Which parts of a URL can Referer contain and which parts are always stripped?
3. What does strict-origin-when-cross-origin send for same-origin, cross-origin, and downgrade requests?
4. How does the same-origin policy differ from no-referrer?
5. Why can unsafe-url expose query strings to external websites?
6. How does the Origin header differ from Referer in content and purpose?
7. Why can document.referrer not be used as proof of authorization?
8. Does Referrer-Policy remove URLs from server access logs or browser history?
9. Why do password reset and OAuth callbacks need no-referrer along with third-party resource controls?
10. What additional protection does rel=noreferrer provide besides suppressing Referer?
11. Why does CORS not replace Referrer-Policy and vice versa?
12. How do you inspect redirect chains and Referer headers using DevTools?

**Completion criteria:** Learners can explain the Referer header and Referrer-Policy, predict which URL information is sent under each policy, distinguish Referer from Origin, configure policies at server/document/element/Fetch levels, reduce leaks from sensitive URLs, and verify behavior across navigations, subresources, and redirect chains using DevTools.
