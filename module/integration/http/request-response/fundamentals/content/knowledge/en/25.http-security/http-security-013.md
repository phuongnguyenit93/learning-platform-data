# Referrer-Policy and Limiting Disclosed Source Page Information

## 1. Why Can the Previous Page's URL Appear in an HTTP Request?

When a user views a web page and clicks a link, loads an image, runs a script, fetches a stylesheet, or calls an API, the browser may issue additional HTTP requests. Inside the new request, the browser **may disclose the address of the document or context that initiated the request**, via a historically spelled header named `Referer`.

Suppose a user opens:

```text
https://portal.example.test/orders/42?view=detail
```

This page loads an image from:

```text
https://images.cdn.test/banners/sale.png
```

The request to the CDN may contain:

```http
GET /banners/sale.png HTTP/1.1
Host: images.cdn.test
Referer: https://portal.example.test/
Accept: image/avif,image/webp,image/*,*/*;q=0.8
```

The CDN sees the request originated from **portal's origin**, without seeing the `/orders/42` path or `?view=detail` query. This is a typical outcome when the source page enforces `strict-origin-when-cross-origin` and both addresses use HTTPS.

With a looser policy, source information in `Referer` can include **the path and query string**. Those sometimes carry resource IDs, search terms, user details, or one-time tokens. When requests go to third parties, that information can enter the third party's logs, analytics, or monitoring tools.

**Referrer-Policy** lets an application control **how much source information** browsers transmit in subsequent requests.

In `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`, this lesson links URLs, methods, headers, status codes, redirects, bodies, HTTP versions, and connections to a very practical security question: *what do outgoing client requests reveal about where they came from?*

After this lesson, you should be able to:

- Read `Referer` accurately and explain why its spelling differs from `Referrer-Policy`.
- Distinguish **full URL**, **origin**, and **no referrer**.
- Compare the eight common `Referrer-Policy` values across same-origin, cross-origin, and HTTPS → HTTP.
- Explain the impact of external links, images/scripts/stylesheets, `fetch()`, redirects, and HTTP clients.
- Choose policies matching URL sensitivity, balancing privacy with analytics needs.
- Test browsers and evaluate limitations: this policy does not replace authentication, authorization, or CSRF defenses.

## 2. Distinguishing Referer, Referrer-Policy, and document.referrer

Three things are easily confused:

| Component | Where It Lives | Role |
| --- | --- | --- |
| `Referer` | **Request header** | Source URL the user agent decides to disclose for the current request. Intentionally preserves the historical single-`r` spelling for compatibility. |
| `Referrer-Policy` | **Response header** and HTML declarations | Policy the browser applies when deciding whether to send `Referer` and at what granularity. |
| `document.referrer` | DOM/JavaScript API in document | Exposes information about the page that led to the current document per navigation context and policies; not a guaranteed verbatim copy of the request header in all cases. |

Spelling matters:

```http
Referer: https://portal.example.test/
Referrer-Policy: strict-origin-when-cross-origin
```

- `Referer` has **one** `r` at the end of "Refer".
- `Referrer-Policy` uses standard English spelling **Referrer**.
- HTML attributes use `referrerpolicy` (no hyphen); JavaScript Fetch uses the `referrerPolicy` option.

In the snippet above, both lines appear to contrast syntax; **in reality `Referer` is a request header while `Referrer-Policy` is usually returned by servers in responses**. They do not belong in the same message direction.

### Who Decides What Goes Into Referer?

The browser or HTTP client **making the request** decides whether and how to send `Referer`. The destination server merely receives what was sent. A policy declared by the source page governs requests initiated **from that source page**, while element- or request-level declarations can override per browser rules.

Hence if an external site already navigated to `portal.example.test`, portal returning `Referrer-Policy: no-referrer` in **the target response** cannot retroactively erase `Referer` from **the incoming request**. That response primarily governs subsequent requests/navigations initiated within portal's document context.

## 3. Full URL, Origin, and What Is Omitted

Consider the source URL:

```text
https://portal.example.test:443/orders/42?tab=details#shipping
```

Distinguish three granularity levels:

1. **Full URL as referrer:** includes scheme, host, path, and query as applicable, **excluding fragment** and excluding userinfo.
2. **Origin:** scheme, hostname, and port as applicable; path and query are stripped.
3. **No referrer:** omits the `Referer` header.

For the example above, you might observe:

```http
Referer: https://portal.example.test/orders/42?tab=details
```

or:

```http
Referer: https://portal.example.test/
```

or **no `Referer` header at all**.

Default port `:443` may be normalized in URL serialization. Do not compare raw URL strings as absolute proof of policy; parse and compare the respective components.

### Fragments Are Excluded from Referer

`#shipping` is the **fragment identifier**. It is never sent in HTTP request-targets and is omitted from `Referer` under standard rules. Userinfo in source URLs is likewise stripped from `Referer`.

Nevertheless, **do not conclude fragments are safe places for secrets**: page JavaScript can read fragments and accidentally leak them via APIs or other URLs. Referrer-Policy addresses one specific disclosure channel.

### Query Strings Deserve Special Attention

`?tab=details` looks benign, yet real apps often use:

- `?search=...` holding private search terms.
- `?invoiceId=...`, `?customerId=...` hinting at account details.
- `?code=...`, `?ticket=...` or one-time auth flow codes.
- `?email=...` or personally identifying data.

If a policy permits sending full URLs externally, recipients can capture these in access logs. **The foundational fix** remains keeping long-lived secrets and unnecessary personal data out of URLs; Referrer-Policy is an additional disclosure-reduction layer.

## 4. Same-Origin, Cross-Origin, and Security-Level Changes

Understanding policies requires distinguishing **origin** from **target security level**.

A URL's origin is typically:

```text
scheme + hostname + port
```

Examples:

| Source Page | Target Request | Relationship |
| --- | --- | --- |
| `https://portal.example.test/a` | `https://portal.example.test/b` | Same-origin |
| `https://portal.example.test/a` | `https://api.example.test/b` | Cross-origin (different hostname) |
| `https://portal.example.test/a` | `https://portal.example.test:8443/b` | Cross-origin (different port) |
| `https://portal.example.test/a` | `http://portal.example.test/b` | Cross-origin and transitions HTTPS → HTTP |
| `https://portal.example.test/a` | `https://images.cdn.test/b` | Cross-origin yet stays HTTPS |

**Same-site** (typically scheme plus registrable domain) is not the main classification for Referrer-Policy's same-origin checks. For example, two subdomains may be same-site yet **cross-origin**; under `strict-origin-when-cross-origin`, requests between them generally send only the source origin.

### HTTPS → HTTP Is a Special Case

Policies containing **`strict`** suppress sending referrer information when transitioning from HTTPS to HTTP because that downgrades security. In this lesson we call that transition a **downgrade**.

Do not confuse "cross-origin" with "downgrade": moving from one HTTPS origin to another HTTPS origin is cross-origin yet **not** a downgrade. Conversely, keeping the hostname while switching `https` to `http` changes the origin and creates a downgrade.

## 5. Eight Common Referrer-Policy Values

Servers declare the response header:

```http
Referrer-Policy: strict-origin-when-cross-origin
```

Core values:

| Value | General Behavior |
| --- | --- |
| `no-referrer` | Never send `Referer` to any target. |
| `no-referrer-when-downgrade` | Send full URL when not downgrading; omit on HTTPS → HTTP. |
| `origin` | Send origin only, even on cross-origin or downgrade requests. |
| `origin-when-cross-origin` | Send full URL same-origin; origin only cross-origin, including downgrades. |
| `same-origin` | Send full URL same-origin; omit cross-origin. |
| `strict-origin` | Send origin only when not downgrading; omit on HTTPS → HTTP. |
| `strict-origin-when-cross-origin` | Full URL same-origin; origin only cross-origin without downgrade; omit on downgrade. |
| `unsafe-url` | Send full URL regardless of same/cross-origin or downgrade; risks exposing URL data. |

**Names can be misleading:** `origin-when-cross-origin` lacks `strict`, so it **can still leak the origin on HTTPS → HTTP**. `unsafe-url` does not mean browsers send fragments/userinfo; standard referrer-stripping rules for disallowed components still apply.

### Complete Comparison Table

Suppose the source URL is:

```text
https://portal.example.test/account?view=private
```

Consider three cases:

- **A — Same-origin HTTPS:** to `https://portal.example.test/static/site.css`.
- **B — Cross-origin HTTPS → HTTPS:** to `https://cdn.example-cdn.test/lib.js`.
- **C — Cross-origin HTTPS → HTTP (downgrade):** to `http://legacy.example-cdn.test/pixel`.

Legend:

- **Full** = `https://portal.example.test/account?view=private`.
- **Origin** = `https://portal.example.test/`.
- **None** = `Referer` header omitted.

| Referrer-Policy | A: same-origin | B: cross-origin HTTPS → HTTPS | C: HTTPS → HTTP |
| --- | --- | --- | --- |
| `no-referrer` | None | None | None |
| `no-referrer-when-downgrade` | Full | Full | None |
| `origin` | Origin | Origin | Origin |
| `origin-when-cross-origin` | Full | Origin | Origin |
| `same-origin` | Full | None | None |
| `strict-origin` | Origin | Origin | None |
| `strict-origin-when-cross-origin` | Full | Origin | None |
| `unsafe-url` | Full | Full | Full |

This table is a baseline for reading and reasoning. Browsers and clients may impose extra privacy rules, referrer capping, or suppression for other reasons. The table shows **what each policy permits** in standard cases, not a guarantee every observed request matches verbatim.

### Default Policy

Many modern browsers default close to **`strict-origin-when-cross-origin`** when no policy is declared. Still, never rely solely on defaults across all browsers, WebViews, or HTTP clients. Applications should **explicitly declare `Referrer-Policy`** so behavior is predictable and testable.

## 6. Comparing Three Practical Policies

### 6.1. strict-origin-when-cross-origin: Balanced Choice

HTML response:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Referrer-Policy: strict-origin-when-cross-origin
```

From a page:

```text
https://portal.example.test/orders/42?tab=details
```

Resulting requests can look like:

**Same-origin resource:**

```http
GET /assets/app.css HTTP/1.1
Host: portal.example.test
Referer: https://portal.example.test/orders/42?tab=details
```

**Cross-origin resource, still HTTPS:**

```http
GET /logo.png HTTP/1.1
Host: images.cdn.test
Referer: https://portal.example.test/
```

**HTTP target from HTTPS page:** no `Referer`, if the browser allows the request at all and other policies don't block it.

Pros: retains path/query for same-origin requests, curbs cross-site leaks, and protects downgrades. A solid default when apps have no stricter requirements.

### 6.2. no-referrer: Minimizing This Disclosure Channel

```http
Referrer-Policy: no-referrer
```

Browsers omit `Referer` for requests governed by this policy, even same-origin resources. Suits especially sensitive pages handling personal documents or workflows with private URL data.

Trade-off: internal apps or analytics lose referrer-based source tracking. For internal navigation telemetry, use **intentional trace IDs and controlled telemetry** instead of relying on users' full URLs.

### 6.3. origin: Origin Only, Even on Downgrade

```http
Referrer-Policy: origin
```

Reduces path/query leaks yet still sends origin on HTTPS → HTTP. If security policy prioritizes **sending zero source info on downgrades**, pick `strict-origin` or `strict-origin-when-cross-origin` instead of `origin`.

## 7. Which Requests Does the Policy Apply To?

Referrers can appear on many browser-initiated requests:

- **Navigations:** user clicks a link or submits a form leading to another document.
- **Embedded subresources:** images, stylesheets, scripts, iframes, fonts, or other subresources.
- **JavaScript networking:** `fetch()` or other API requests when policy/referrerMode permits.
- **Redirects:** HTTP client follows `Location` to the next URL.
- **Certain browser tasks:** depending on loader, service workers, and client policy.

Not every request has a Referer. Typing a URL directly into the address bar, opening a bookmark, or private browsing contexts may have **no source page** to send. Headers can also be stripped by user-agent policies, extensions, or privacy tools.

### External Links

```html
<a href="https://docs.partner.test/guide">Read the guide</a>
```

On click, the browser may send `Referer` to `docs.partner.test` per the source document's policy.

### Images and Third-Party Assets

```html
<img src="https://images.cdn.test/banner.png" alt="Banner">
<script src="https://static.cdn.test/app.js"></script>
<link rel="stylesheet" href="https://styles.cdn.test/site.css">
```

Each request can carry info about the source page. That makes Referrer-Policy a **privacy and data-sharing decision**: embedding third-party assets creates channels transmitting metadata about the current page.

### JavaScript fetch

```js
await fetch('/api/catalog', {
  method: 'GET',
  referrerPolicy: 'strict-origin-when-cross-origin'
});
```

`referrerPolicy` is an option on **script-initiated requests**, not an HTTP request header named `Referrer-Policy`. On same-origin calls, browsers may send the full source URL per policy.

To avoid disclosing source info on a specific call:

```js
await fetch('https://metrics.partner.test/collect', {
  method: 'POST',
  mode: 'cors',
  referrerPolicy: 'no-referrer',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({ event: 'page-view' })
});
```

This illustrates the referrer option, **not a guarantee the request succeeds**: CORS, network policies, auth, or server checks may reject it; use only with authorized endpoints and approved telemetry data. `referrerPolicy: 'no-referrer'` does not prevent the body itself from holding sensitive data.

## 8. Where Should the Policy Be Declared?

### 8.1. HTTP Response Header: Primary Choice for the Whole Document

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Referrer-Policy: strict-origin-when-cross-origin
```

Configure in app, middleware, reverse proxy, or CDN, and verify **the final response browsers receive**. For sensitive documents, override with a stricter policy:

```http
Referrer-Policy: no-referrer
```

Advantage of response headers: delivered upfront and centrally managed before the HTML parser fetches subresources.

### 8.2. HTML Meta Tag

```html
<head>
  <meta name="referrer" content="no-referrer">
</head>
```

Meta tags can set document policies per browser rules. However, resources fetched **before the parser encounters the meta tag** may miss the new policy. For consistent enforcement, HTTP response headers are easier to control.

### 8.3. Per-Link Policy

```html
<a href="https://partner.example.test/portal"
   referrerpolicy="no-referrer">
  Open partner portal
</a>
```

Or:

```html
<a href="https://partner.example.test/portal" rel="noreferrer">
  Open partner portal
</a>
```

`rel="noreferrer"` requests omitting the referrer for **that specific link**. Distinguish it from `rel="noopener"`: `noopener` restricts the newly opened tab/window from accessing `window.opener`; they address different issues despite both appearing on links.

### 8.4. Per-Element Policy for Embedded Resources

```html
<img src="https://images.cdn.test/banner.png"
     referrerpolicy="no-referrer"
     alt="Banner">
```

HTML elements supporting the `referrerpolicy` attribute can adjust referrers for requests they initiate. Not every element supports the same attributes/behaviors; check browser docs for specific elements.

### 8.5. Per-Request Policy in Fetch API

```js
const response = await fetch('https://api.partner.test/summary', {
  referrerPolicy: 'origin'
});
```

Scripts can specify policies per request. Still, do not rely on every developer remembering `referrerPolicy` on every `fetch()`; a document-wide default response policy reduces accidental omissions.

**Deployment rule:** set a baseline policy at the document-serving layer; override per route or element only when explicitly warranted and tested.

## 9. Which Response Sets the Policy: Source Page or Target Page?

This is a frequent debugging misconception.

Suppose the browser is on page A:

```text
A = https://portal.example.test/account
B = https://docs.partner.test/guide
```

A returns:

```http
HTTP/1.1 200 OK
Content-Type: text/html
Referrer-Policy: no-referrer
```

A links to B. When the browser navigates from A to B, the request to B may **omit Referer** because A asked not to send it. Even if **B** returns `Referrer-Policy: unsafe-url` in B's response, that header **cannot travel back in time** to alter the request already sent to B; it mainly governs subsequent requests initiated inside B's context per applicable rules.

Diagram:

```text
Browser loads A
    |
    | GET /account
    v
Server A returns HTML + Referrer-Policy: no-referrer
    |
    | User clicks link to B
    v
Browser creates GET https://docs.partner.test/guide
    |  determines Referer using A's context
    v
Server B receives request
    |
    | B returns response and its own policy
    v
Subsequent requests inside B use B's context
```

Thus when someone reports "server B isn't getting Referer," do not inspect only **B**'s `Referrer-Policy`. Inspect the **initiating** page or client.

## 10. HTTP Redirects and Multi-Hop Chains

Redirects can change hostname, scheme, and security level mid-navigation:

```text
Source page:
https://portal.example.test/account?tab=history
       |
       | click link
       v
https://go.partner.test/start
       |
       | HTTP 302 Location: https://docs.partner.test/final
       v
https://docs.partner.test/final
```

`Referer` on each hop depends on active policies and user-agent redirect algorithms. Redirect responses themselves can also carry policy headers affecting subsequent steps per standards. Therefore:

- **Never assume** the final hop gets the same Referer as the first hop.
- **Never assume** a safe initial URL guarantees post-redirect requests leak nothing.
- Inspect **every actual request** in the browser Network panel, including `3xx` responses, `Location`, and the final request.
- If the source URL is sensitive, enforce a strict policy **at the source document**, rather than expecting post-redirect targets to clean it up.
- If a backend HTTP client auto-follows redirects, verify **that library's behavior**; browser security headers do not guarantee custom HTTP clients apply browser rules.

**Referrer-Policy is not an open-redirect defense.** It limits source URL info in `Referer`. To block uncontrolled redirects, validate `Location`/targets per business rules.

### Watch Out for Intermediary Links

URL shorteners, redirectors, click trackers, and federated login gateways add hops. A strict source policy reduces `Referer` leakage; yet parameters placed into the target URL itself, tracking queries, or request bodies can still expose private data. Referrer-Policy **never strips parameters your application deliberately places into the destination URL**.

## 11. Combining with Transport Security and Other Headers

| Mechanism | Goal | Limitation Relative to Referrer-Policy |
| --- | --- | --- |
| `Referrer-Policy` | Limits source URL in `Referer`. | Does not encrypt requests or protect all metadata. |
| HTTPS/TLS | Protects wire traffic and authenticates servers when configured properly. | Target server still sees whatever request is sent to it; TLS doesn't stop recipients storing Referer. |
| `Content-Security-Policy` | Restricts script/style/image/frame/connection sources and behaviors. | Does not replace Referer granularity policies for every request. |
| `Permissions-Policy` | Controls access to browser features. | Does not directly replace referrer policy. |
| `Cache-Control` | Governs cache storage and reuse. | Does not strip paths/queries from Referer. |
| `SameSite` cookies | Scopes cookies across same-site/cross-site contexts. | Does not decide whether Referer is sent. |
| `Origin` request header | Indicates initiator origin in browser-defined contexts. | Not a copy of Referer; follows separate emission rules. |
| `Content-Disposition` | Suggests inline display vs. download for representations. | Does not control disclosed source page info on requests. |

HTTP/1.1 transmits headers as text lines; HTTP/2 and HTTP/3 use different header/frame encodings. **`Referer`/`Referrer-Policy` semantics belong to the web layer**, not byte ordering over TCP or QUIC. Upgrading HTTP versions does not automatically solve source URL disclosure.

## 12. Referrer-Policy Is Not Authentication or Standalone CSRF Protection

### Never Use Referer as Authorization Proof

`Referer` can be missing, truncated, or forged by non-browser clients. Therefore servers must never trust:

```http
Referer: https://portal.example.test/
```

to conclude the caller is logged in, authorized to view data, or genuinely came from the portal page.

Mandatory controls remain:

- Valid credential/session authentication.
- Authorization by **user, action, and resource**.
- Input, method, and body validation.
- CSRF defenses for protected endpoints using auto-sent browser cookies.

### Relationship with CSRF

For CSRF defense, backends may inspect `Origin` and fall back to `Referer` as a secondary signal when `Origin` is absent. Because `Referrer-Policy` can suppress `Referer` or trim it to origin, design **explicit fallback rules**: never allow missing headers blindly, and never wrongly break legitimate users whose privacy settings trim referrers without a clear token-based path.

Server-issued, session-bound CSRF tokens remain a core layer for cookie-authenticated apps. Referrer-Policy addresses **source-page privacy**, not action legitimacy.

### Same-Origin Does Not Imply Same-User

A same-origin `Referer` says nothing about who the user is. One browser can have multiple tabs; scripts inside the origin can issue calls; non-browser clients can craft arbitrary headers. **Matching origin is never an authorization decision.**

## 13. Designing Policies by Page Sensitivity and Analytics Needs

Not every page needs identical disclosure settings. Group them:

| Page Type | Suggested Policy | Rationale |
| --- | --- | --- |
| Public content without sensitive URLs | `strict-origin-when-cross-origin` | Lets analytics see source origin without leaking paths/queries cross-site. |
| Admin pages or pages with sensitive customer data | `no-referrer` or `same-origin` per need | Minimizes URL leaks off-origin; weigh internal needs. |
| Search results with private queries | `no-referrer` or `strict-origin-when-cross-origin` per threat model | Avoids leaking search keywords via Referer to third parties. |
| Private docs needing same-origin source metadata | `same-origin` | Sends full URL same-origin; sends nothing cross-origin. |
| Apps wanting origin-only and zero downgrade leaks | `strict-origin` | Hides paths/queries even same-origin; suppresses on downgrade. |
| Multi-partner sites needing origin-level traffic attribution | `strict-origin-when-cross-origin` or `strict-origin` | Reduces third-party visibility while preserving origin attribution. |
| Any URL carrying one-time secrets | **Redesign URL to remove secrets**, then pick strict policy | Headers don't replace secure auth flow design. |

These choices are **goal-based suggestions**, not rigid rules for every app. For example, admin pages might use `no-referrer`, while replacing any internal Referer-based error diagnostics with controlled telemetry.

### Data Minimization

A helpful rule: disclose only **the minimum information** needed for legitimate purposes. If a third party only needs to see traffic came from `portal.example.test`, never expose `/users/42/private` or `?access_code=...`.

Once data leaks externally, changing the policy later **does not recall** information already written to their logs. If real disclosure occurs, follow incident response, revoke/rotate exposed credentials if warranted, and strip sensitive data from URLs.

## 14. Configuration in Java Applications and Reverse Proxies

### Java Servlet Filter

Setting policy at the Java Servlet layer with `jakarta.servlet`:

```java
import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
import jakarta.servlet.annotation.WebFilter;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;

@WebFilter("/*")
public class ReferrerPolicyFilter implements Filter {

    @Override
    public void doFilter(
            ServletRequest request,
            ServletResponse response,
            FilterChain chain
    ) throws IOException, ServletException {

        HttpServletResponse httpResponse = (HttpServletResponse) response;
        httpResponse.setHeader(
            "Referrer-Policy",
            "strict-origin-when-cross-origin"
        );

        chain.doFilter(request, response);
    }
}
```

Assumes a `jakarta.servlet`-compatible container with filter scanning/registration configured. Legacy `javax.servlet` or other frameworks differ in imports and setup. Framework security layers also frequently expose dedicated configuration for this header.

**Deployment note:** this filter applies only to responses passing through it; if a proxy/CDN serves static files, emits error pages, or overwrites headers, browsers may see something else. Verify responses at **the final edge** across all route groups.

### Per-Route Overrides for Sensitive Pages

For endpoints handling especially sensitive data, set:

```java
response.setHeader("Referrer-Policy", "no-referrer");
```

Watch out for downstream filters/proxies overwriting it back to `strict-origin-when-cross-origin`. Design middleware ordering and precedence consistently, and test final responses.

### Reverse Proxy/CDN

Conceptual configuration:

```text
Default policy:
    Referrer-Policy: strict-origin-when-cross-origin

Sensitive routes:
    /account/recovery/*
    /private/*
    Referrer-Policy: no-referrer
```

This is a **policy description**, not syntax for Nginx, Apache, or a specific CDN. In real setups, account for location/route precedence, error pages, redirects, caching, and pre-existing origin headers. Avoid emitting conflicting values or relaxing policy at the outer layer.

### Checking with HTTP Clients and Browsers

Tools like `curl` show the response header:

```http
HTTP/1.1 200 OK
Referrer-Policy: strict-origin-when-cross-origin
```

Yet seeing the header **is insufficient to verify behavior**. Run browsers loading requests from the source document and inspect `Referer` on destination requests; `curl` does not emulate browser policy evaluation across resources.

## 15. Testing Each Policy in the Browser

Set up a lab with three controlled origins:

```text
Source:
  https://portal.example.test/page?view=lab#fragment

Target A - same-origin:
  https://portal.example.test/collector

Target B - cross-origin HTTPS:
  https://receiver.example-cdn.test/collector

Target C - HTTP downgrade:
  http://legacy.example-cdn.test/collector
```

Run only in authorized environments with controlled DNS/TLS and receiver logs. In many browsers, **mixed content policies** block HTTP subresources embedded in HTTPS pages. If Request C is blocked before sending, you cannot conclude Referer behavior directly from that block; use appropriate navigation tests and distinguish causes.

### Core Test Matrix

| Case | Policy | Request Type | Expected Observation |
| --- | --- | --- | --- |
| 1 | `no-referrer` | Same-origin link | No `Referer`. |
| 2 | `no-referrer` | Cross-origin HTTPS link | No `Referer`. |
| 3 | `same-origin` | Same-origin | Referer has source URL minus fragment/userinfo. |
| 4 | `same-origin` | Cross-origin HTTPS | No `Referer`. |
| 5 | `origin` | Cross-origin HTTPS | Source origin only. |
| 6 | `origin` | HTTPS → HTTP if request permitted | Source origin only. |
| 7 | `strict-origin` | Cross-origin HTTPS → HTTPS | Source origin only. |
| 8 | `strict-origin` | HTTPS → HTTP | No `Referer`. |
| 9 | `strict-origin-when-cross-origin` | Same-origin | Full source URL per rules. |
| 10 | `strict-origin-when-cross-origin` | Cross-origin HTTPS | Source origin only. |
| 11 | `strict-origin-when-cross-origin` | HTTPS → HTTP | No `Referer`. |
| 12 | `no-referrer-when-downgrade` | Cross-origin HTTPS → HTTPS | Full source URL. |
| 13 | `origin-when-cross-origin` | HTTPS → HTTP | Source origin only. |
| 14 | `unsafe-url` | HTTPS → HTTP | May leak full source URL; never use on sensitive pages. |
| 15 | Default doc policy | `img` with `referrerpolicy="no-referrer"` | Image request omits `Referer` per override. |
| 16 | `no-referrer` on link | `rel="noreferrer"` | Navigation request omits `Referer`. |
| 17 | `strict-origin-when-cross-origin` | `fetch()` with `referrerPolicy: 'no-referrer'` | Fetch request omits `Referer`. |
| 18 | Strict source policy | Redirect across two origins | Inspect every hop: do not judge solely by final hop header. |
| 19 | Target response sets policy | Request already arrived | Target policy does not alter already-sent request. |
| 20 | Page with query and fragment | Same-origin full URL | May include query; omits fragment. |

For each case, record **the policy source** (response header, meta tag, element attribute, or Fetch option) and inspect actual requests. When observations diverge, check browser extensions/privacy settings, redirect chains, mixed content, service workers, or server header overrides first.

### Execution Steps

1. Open DevTools → **Network** before loading the source page.
2. Confirm the source page response carries the expected `Referrer-Policy`.
3. Trigger the link or subresource request under test.
4. Open the request to the collector and inspect **Request Headers → Referer**.
5. Record source URL, target origin, method, scheme, and redirect chain.
6. Repeat for `no-referrer`, `same-origin`, `strict-origin`, `strict-origin-when-cross-origin`, and other policies.
7. Cross-check with collector server logs if capturing request headers (never log real sensitive URLs).
8. Verify across all product-supported browsers/WebViews.

DevTools displays browser-generated headers and network properties in its own UI; test server logs provide complementary verification. Never place real secrets into URLs just to test Referer.

## 16. Monitoring and Troubleshooting

When teams report an analytics service "lost traffic attribution" after a policy change, or security discovers URLs leaking externally, ask in order:

1. Which **source** document initiated the request?
2. What policy did the source response declare? Were there meta tags or element overrides?
3. Was the request same-origin or cross-origin? Did scheme/port change?
4. Were there `301`/`302`/`303`/`307`/`308` redirects or intermediaries?
5. On **which request** in the chain did the recipient observe `Referer`?
6. Did browser privacy rules, mixed content, or extensions intervene?
7. Did leaked info come from `Referer`, **the target URL**, body, cookies, or another log system?
8. Was the policy header set by the origin app or overwritten by a CDN/reverse proxy?

**Simulated and redacted** log examples:

```text
trace=nav-101 source_origin=https://portal.example.test
policy=strict-origin-when-cross-origin
target_origin=https://docs.partner.test
observed_referer=https://portal.example.test/
result=EXPECTED

trace=nav-102 source_origin=https://portal.example.test
policy=no-referrer
target_origin=https://docs.partner.test
observed_referer=ABSENT
result=EXPECTED

trace=asset-103 page=/private/view
policy=unsafe-url
target_origin=https://third-party.test
observed_referer_scope=FULL_URL
result=REVIEW_REQUIRED
```

In practice, avoid logging raw `Referer` headers where URLs may contain sensitive queries, as **logs themselves can become secret stores**. Log referrer granularity (`ABSENT`/`ORIGIN`/`FULL`), normalized origins, route codes, or aggregate counters when sufficient for operations.

### Distinguishing "Missing Referer" from Request Failures

A request lacking `Referer` can still return `200 OK` normally. Conversely, `403 Forbidden` may come from auth/CSRF policies or business rules, not `Referrer-Policy`. If a browser blocks a request due to mixed content, CSP, or TLS errors, there may be **no HTTP response from the destination server**. Inspect Network panels and server logs to pinpoint the failing layer.

## 17. Common Misconceptions

| Statement | Why Wrong or Incomplete |
| --- | --- |
| "Referrer-Policy hides the source URL from everyone." | Only controls `Referer` per context; target URLs/bodies/scripts/telemetry can still expose data. |
| "Referer and Referrer-Policy are the same header." | `Referer` is a request header; `Referrer-Policy` is normally a response policy. |
| "Referer is misspelled so it's invalid." | It is the standardized name retained for historical compatibility. |
| "no-referrer stops browsers from opening external links." | It only suppresses `Referer`; requests proceed normally if other policies allow. |
| "strict-origin-when-cross-origin never sends paths/queries." | Same-origin can still send full URLs; trims only cross-origin without downgrade. |
| "origin blocks Referer on HTTPS → HTTP." | `origin` can still send origin; use a `strict` policy to block on downgrade. |
| "same-site equals same-origin." | Two subdomains can be same-site yet cross-origin. |
| "URL fragments always leak in Referer." | Fragments are stripped from Referer per rules; yet scripts can leak them via other channels. |
| "Target server setting no-referrer strips Referer from the incoming request." | Target responses cannot alter requests already sent over the wire. |
| "Missing Referer proves a request is suspicious." | Direct navigation, bookmarks, privacy policies, or non-browser clients omit it. |
| "Same-origin Referer proves the user is authenticated." | Headers grant no authority; non-browser clients can spoof them freely. |
| "Referrer-Policy stops open redirects and SSRF." | It limits source disclosure; destination and connection controls remain separate. |
| "Every HTTP client enforces policy like browsers." | HTTP libraries follow different rules, notably on redirects and custom requests. |
| "Using unsafe-url for better analytics is always safe." | Can leak full URLs with private queries to third parties and across downgrades. |

## 18. Case Study Exercises

### Scenario A — Private Document Loads External Image

A user opens:

```text
https://portal.example.test/patients/42?tab=history
```

The page loads an image from `https://images.cdn.test/banner.png` and declares `Referrer-Policy: strict-origin-when-cross-origin`.

**Question:** Does the CDN receive `/patients/42` and `?tab=history` in the `Referer` header?

**Analysis:** For a cross-origin HTTPS → HTTPS request under this policy, the CDN typically receives only `https://portal.example.test/`. Still, the portal's domain is disclosed, and the CDN request URL/body could leak private info if the app explicitly includes it. Very sensitive pages can choose `no-referrer`.

### Scenario B — Same-Origin Still Receives Full URL

Source page is `https://portal.example.test/settings?section=security`, calling same-origin `GET /api/ping`. Policy is `strict-origin-when-cross-origin`.

**Question:** Does the policy send only origin because its name includes "origin"?

**Analysis:** No. **Same-origin** can still send the full source URL (excluding fragment/userinfo). To suppress path/query even same-origin, use `strict-origin` or `no-referrer`.

### Scenario C — Transitioning from HTTPS to HTTP

Source page `https://portal.example.test/home` links to `http://legacy.partner.test/welcome` under `origin-when-cross-origin`.

**Question:** Does the policy guarantee omitting Referer due to the downgrade?

**Analysis:** No. `origin-when-cross-origin` can still send the origin over HTTPS → HTTP. `strict-origin-when-cross-origin` or `strict-origin` suppresses referrers on downgrades.

### Scenario D — Setting Policy on the Target Page

`docs.partner.test` returns `Referrer-Policy: no-referrer` in its document response. Earlier, the browser navigated from `portal.example.test` to docs.

**Question:** Does docs's header erase the Referer it just received?

**Analysis:** No. The request was already sent before docs's response arrived. Configure policy on portal's source document or the initiating link/Fetch call.

### Scenario E — Source Page Uses no-referrer, Yet Analytics Loses Traffic Sources

Marketing notices incoming link events lack Referer and wants to switch the entire site to `unsafe-url`.

**Question:** Should you make that change?

**Analysis:** Clarify exact analytics requirements first. Use `strict-origin-when-cross-origin` to share origin while protecting paths/queries, or design approved non-sensitive UTM/tracking tags. `unsafe-url` risks leaking full URLs; never deploy it site-wide just for analytics convenience.

### Scenario F — Fragment in URL

Source URL has `#access_token=...`; policy is `unsafe-url`.

**Question:** Does `Referer` send that fragment?

**Analysis:** Fragments are excluded from `Referer` per rules. Still, storing access tokens in fragments poses risks because same-origin JavaScript can read and intentionally or accidentally forward them in other requests.

### Scenario G — Using Referer to Block CSRF

An API accepts state-changing requests only if `Referer` starts with `https://portal.example.test/`. Some browsers omit `Referer` due to `no-referrer`.

**Question:** Is this check reliable and secure enough?

**Analysis:** No. Referer may be missing/trimmed, prefix matching can be flawed, and non-browser clients can forge headers. Use CSRF tokens for cookie sessions, `Origin` checks with clear fallback policies, and proper authn/authz.

### Scenario H — Redirect Chain

Portal links to a click-tracking URL, which returns `302` to the final website. A tester inspects only the final request and concludes portal's policy failed.

**Question:** What else should be checked?

**Analysis:** Inspect the `302` response, `Location`, `Referer` headers at **every hop**, active policies, the source document, and browser policies. One measurement at the final hop cannot represent the whole chain.

## 19. Design and Review Checklist

Before deploying navigation or asset-embedding features to production, verify:

1. Every HTML document sets an **explicit `Referrer-Policy`** on final app/CDN responses.
2. Disclosure level matches sensitivity: full URL internally, origin externally, or none.
3. Sensitive routes enforce stricter policies where warranted.
4. URLs avoid carrying credentials, session IDs, or unnecessary personal data in paths/queries.
5. External links and third-party resources have clear referrer expectations; apply `referrerpolicy`/`rel="noreferrer"` where needed.
6. Tested across same-origin, cross-origin HTTPS, and HTTPS → HTTP; mixed-content blocks separated from policy behavior.
7. Redirect chains and post-`Location` final URLs audited.
8. `Referer` never used as authentication/authorization; CSRF has dedicated defenses.
9. Logs/CDNs/analytics avoid storing raw Referers containing secrets unnecessarily.
10. Precedence verified across HTTP response headers, meta tags, element overrides, and Fetch API calls.
11. Target browsers/WebViews produce expected behavior; backend HTTP clients evaluated separately.
12. Policy changes tested alongside caching, static assets, error pages, and proxied routes.

## 20. Summary and Reference Materials

`Referer` conveys source information about an HTTP request that the user agent chooses to disclose; `Referrer-Policy` governs **how much source URL information may be disclosed** in applicable contexts.

Three takeaways to remember:

- **`strict-origin-when-cross-origin`**: same-origin can send full URL; cross-origin HTTPS sends origin; HTTPS → HTTP suppresses referrer. Suitable default for most normal pages.
- **`no-referrer`**: sends no Referer, ideal for minimizing this disclosure channel; **`same-origin`** keeps full URLs strictly same-origin.
- **Referrer-Policy does not replace safe URL design, authn/authz, CSRF tokens, CSP, or redirect validation.** Data your application actively embeds in destination URLs, other headers, or bodies can still leak.

Foundational references:

- **W3C Referrer Policy:** policy definitions, referrer computation algorithm, and HTTP/HTML declarations.
- **MDN — Referrer-Policy:** header syntax, eight directives, and examples.
- **MDN — Referer request header:** request field and what user agents may send.
- **WHATWG Fetch Standard:** referrer behavior in Fetch and redirects.
- **WHATWG HTML Living Standard:** links, embedded elements, meta referrer, and navigation.
- **RFC 9110 — HTTP Semantics:** meaning of `Referer` and HTTP URL/redirect rules.
- **OWASP CSRF Prevention Cheat Sheet:** supplementary role of `Origin`/`Referer` in request-source checking and limits of header-based checks.

**Closing Question:** If an app wants a CDN to know images came from `https://portal.example.test` without revealing `/orders/42?tab=details`, which policy fits? **`strict-origin-when-cross-origin`** fits cross-origin HTTPS CDN requests; to withhold all Referer info, choose **`no-referrer`**.
