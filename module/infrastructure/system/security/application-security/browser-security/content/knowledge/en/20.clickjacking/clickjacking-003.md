# `X-Frame-Options`: Preventing Unauthorized Web Page Framing

## 1. What Is Clickjacking and Why Is `X-Frame-Options` Needed?

Clickjacking is a technique that makes users believe they are clicking a normal UI element, while the actual interaction is routed to a different page or button that is hidden. A common implementation is for an attacker to embed the target page in an `iframe`, make the iframe transparent or position it off-screen from the visible area, and overlay it with content that lures the user to click.

For example, a user thinks they are clicking a "Watch video" button, but that position aligns with a "Confirm changes" button on an account page embedded underneath. If the user is logged in, the action can be executed using the current session.

**`X-Frame-Options` (XFO)** is an HTTP response header that allows a page to specify whether a browser is permitted to render the page inside a frame. This header helps reduce clickjacking risk by restricting other websites from embedding sensitive pages.

In the browser security module, XFO must be understood alongside iframes, origins, CSP `frame-ancestors`, SameSite cookies, CSRF, authentication, and security headers. XFO controls whether a page is allowed to be embedded; it does not verify whether the user is authorized to perform an action and does not replace anti-CSRF defenses.

After this lesson, you can:

- Explain how clickjacking exploits iframes and obscured UI.
- Configure `X-Frame-Options: DENY` or `SAMEORIGIN`.
- Recognize the limitations of the legacy `ALLOW-FROM` value.
- Distinguish XFO from CSP `frame-ancestors` and `frame-src`.
- Inspect headers on actual responses using DevTools and `curl`.
- Implement consistent framing policies across the application and reverse proxy.

## 2. Clickjacking Mechanism via Iframe

Suppose a user is logged in to `https://account.example.com`. The attacker creates another page and embeds the account page:

```html
<iframe
  src="https://account.example.com/security/confirm"
  class="hidden-target">
</iframe>
```

The attacker can overlay fake content on the iframe or make the iframe transparent. The user clicks a visible button, but the click is forwarded to the position of a control in the target page.

General flow:

```text
User logs in to account.example.com
                 │
                 ▼
Browser stores session cookie
                 │
                 ▼
User opens attacker page
                 │
                 ▼
Attacker page embeds account.example.com via iframe
                 │
                 ▼
Fake UI obscures the real button's position
                 │
                 ▼
User clicks the fake UI
                 │
                 ▼
Click lands on control in target page
                 │
                 ▼
Unintended action may be executed
```

The attacker does not necessarily need to read the iframe's content. The Same-Origin Policy (SOP) typically prevents the attacker page from accessing the DOM of a cross-origin iframe, but it does not by itself prevent rendering the iframe or forwarding click events to content inside.

### 2.1 Why Does Cookie Authentication Make the Impact More Severe?

If the target page uses session cookies, the browser may automatically send cookies when the user interacts with the logged-in page. When clickjacking causes the user to trigger a real control, the server can receive a request carrying a valid session.

This differs from CSRF in how it is triggered:

- CSRF typically causes the browser to send an unintended request without the user needing to click the exact control inside the target page.
- Clickjacking exploits UI layout so the user performs an action themselves without accurately realizing it.

The two attack types can be combined. Therefore, applications need anti-framing policies, CSRF tokens, verification for sensitive actions, and server-side authorization checks.

## 3. `X-Frame-Options` Syntax

XFO is a response header. Two values are commonly used:

```http
X-Frame-Options: DENY
```

and:

```http
X-Frame-Options: SAMEORIGIN
```

| Value | Behavior |
| --- | --- |
| `DENY` | The browser disallows rendering the page inside a frame, iframe, embed, or object per XFO-supporting mechanisms. |
| `SAMEORIGIN` | Allows framing only when the embedding context meets the same-origin condition per browser implementation. |
| `ALLOW-FROM uri` | Legacy syntax once intended to allow a specific origin; deprecated and not consistently supported by modern browsers. |

### 3.1 `DENY`

`DENY` is the strictest option:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
X-Frame-Options: DENY
```

The page cannot be embedded in an iframe, even by a same-origin page. This is typically the right choice for:

- Login pages.
- Admin pages.
- Security settings pages.
- Transaction confirmation pages.
- Account areas with no legitimate embedding need.

If a product has a feature that embeds a page into a portal or dashboard, `DENY` can break that feature. Identify embedding needs before applying it site-wide.

### 3.2 `SAMEORIGIN`

`SAMEORIGIN` allows the page to be embedded by a page of the same origin:

```http
X-Frame-Options: SAMEORIGIN
```

An origin consists of scheme, host, and port. Therefore:

| Target Page | Embedding Page | Same-origin? |
| --- | --- | --- |
| `https://app.example.com` | `https://app.example.com` | Yes, if the effective port is the same. |
| `https://app.example.com` | `http://app.example.com` | No, different scheme. |
| `https://app.example.com` | `https://portal.example.com` | No, different host. |
| `https://app.example.com` | `https://app.example.com:8443` | No, different port. |

`SAMEORIGIN` is suitable when the application needs to embed content between same-origin pages. It does not allow all subdomains under the same site. For example, `portal.example.com` and `app.example.com` are different origins even though they may be same-site.

When multiple nested iframe layers exist, framing rules can depend on how the browser evaluates the ancestor chain. For complex embedding policies, use CSP `frame-ancestors`, which is designed to explicitly express the list of allowed ancestors.

### 3.3 `ALLOW-FROM` Is Deprecated

Example of the legacy syntax:

```http
X-Frame-Options: ALLOW-FROM https://portal.example.com
```

Do not use `ALLOW-FROM` for new systems. This value is deprecated, dropped from modern standards, and not uniformly supported across browsers. Some browsers may ignore the header or handle it differently.

If you need to allow one or more partners to embed a page, use CSP `frame-ancestors`:

```http
Content-Security-Policy: frame-ancestors 'self' https://portal.example.com https://dashboard.partner.example
```

This policy allows same-origin ancestors and the two listed partner origins. Every ancestor in the framing chain must satisfy the policy.

## 4. XFO Must Be Sent in an HTTP Response Header

XFO is an HTTP response header. Putting it in an HTML `<meta>` element has no effect:

```html
<!-- Has no effect as an X-Frame-Options response header -->
<meta http-equiv="X-Frame-Options" content="DENY">
```

Configure it at the server, framework, or reverse proxy so the header appears in the actual HTML response:

```http
HTTP/1.1 200 OK
Content-Type: text/html
X-Frame-Options: DENY
```

The header must be applied to all responses containing embeddable content, not just the homepage. Check:

- Login and logout pages.
- Account and admin pages.
- Endpoints returning HTML through secondary routes.
- Application-generated error pages.
- Redirects and responses generated at the proxy layer.
- All HTTP/HTTPS variants and hostnames supported by the product.

Not every response needs the same policy. For example, a widget that needs embedding can have its own policy, while strictly scoping the endpoint and partner origins.

## 5. CSP `frame-ancestors` Is the Modern Choice

XFO is a legacy mechanism with two useful primary options and cannot flexibly express a multi-origin allowlist. CSP provides the `frame-ancestors` directive to control which origins are allowed to embed the document.

Examples:

```http
Content-Security-Policy: frame-ancestors 'none'
```

Does not allow any ancestor to embed the page.

```http
Content-Security-Policy: frame-ancestors 'self'
```

Allows only same-origin ancestors.

```http
Content-Security-Policy: frame-ancestors 'self' https://portal.example.com
```

Allows same-origin pages and a specific partner portal to embed the page.

### 5.1 `frame-ancestors` Has No Fallback from `default-src`

Unlike many fetch directives, `frame-ancestors` does not use `default-src` as a fallback. If you want to control who can embed a page, declare it directly:

```http
Content-Security-Policy: default-src 'self'; frame-ancestors 'none'
```

Declaring `default-src 'self'` alone does not substitute for `frame-ancestors 'self'`.

### 5.2 `frame-ancestors` Must Be Placed in a Response Header

Do not deploy `frame-ancestors` using a `<meta>` element:

```html
<!-- Not enforced by browsers as a frame-ancestors policy -->
<meta http-equiv="Content-Security-Policy" content="frame-ancestors 'none'">
```

This directive must be sent via an HTTP response header. Meta-delivered CSP does not support `frame-ancestors`.

### 5.3 `frame-ancestors` and XFO Coexisting

In modern browsers supporting CSP, if a policy includes `frame-ancestors`, that directive takes precedence for framing decisions and XFO is ignored. However, XFO can be kept as a compatibility layer for older browsers:

```http
Content-Security-Policy: frame-ancestors 'self' https://portal.example.com
X-Frame-Options: SAMEORIGIN
```

The example above can cause differences between modern and older browsers: modern browsers apply the allowlist from `frame-ancestors`, while older browsers that only understand `SAMEORIGIN` may prevent the cross-origin portal from embedding. If cross-origin embedding support is required, evaluate your target browser matrix and do not assume XFO can express the same allowlist.

For applications that only allow same-origin or forbid framing entirely, XFO and `frame-ancestors` can be configured consistently:

```http
Content-Security-Policy: frame-ancestors 'none'
X-Frame-Options: DENY
```

## 6. Distinguishing `frame-ancestors` from `frame-src`

The two directives have similar names but control opposite directions:

| Directive | Who Controls It? | Meaning |
| --- | --- | --- |
| `frame-ancestors` | Page being loaded | Who is allowed to embed this page? |
| `frame-src` | Page currently running | Where is this page allowed to load iframes from? |

Example:

```http
Content-Security-Policy: frame-src https://video.example.com; frame-ancestors 'none'
```

The page is allowed to embed video from `video.example.com`, but the page itself cannot be embedded into a frame by another website.

Conversely:

```http
Content-Security-Policy: frame-src 'none'; frame-ancestors 'self'
```

The page cannot load child iframes, but it can be embedded by a same-origin page.

Do not use `frame-src` as a replacement for XFO or `frame-ancestors`; it does not answer who is allowed to embed the current page.

## 7. Choosing a Framing Policy by Page Type

Policies should reflect the product needs and risks of each route group.

| Page Type | Typically Appropriate Policy | Reason |
| --- | --- | --- |
| Login | `DENY` or `frame-ancestors 'none'` | Prevent login page from being embedded and spoofed. |
| Admin | `DENY` or `frame-ancestors 'none'` | Prevent clickjacking on high-privilege actions. |
| Account page | `DENY` or `SAMEORIGIN` | Allow internal embedding only if there is a clear requirement. |
| Partner widget | `frame-ancestors` allowlist | Allow only the identified portal/partner. |
| Public documentation page | Based on need; possibly `SAMEORIGIN` or allowlist | Public content may still contain buttons or user state. |

Do not decide solely based on whether a page contains confidential data. A public page can still contain sign-up, purchase, confirmation, or account interaction buttons susceptible to clickjacking.

### 7.1 Separate Routes When Embedding Needs Differ

If only one widget needs cross-origin embedding, avoid loosening the policy for the entire application. You can separate the widget into its own route or subdomain with minimal data and privileges:

```text
app.example.com
  /login       -> DENY
  /account     -> DENY
  /admin       -> DENY

embed.example.com
  /status-card -> frame-ancestors 'self' https://portal.partner.example
```

Separating hosts helps reduce cookie scope and access permissions. The widget should receive minimal data, should not share admin session cookies unless required, and must still validate every action on the backend.

## 8. Configuring XFO at the Server and Reverse Proxy

XFO must be emitted consistently. It can be configured at the application or reverse proxy; avoid having both layers emit conflicting values.

### 8.1 Nginx

Example disallowing framing:

```nginx
add_header X-Frame-Options "DENY" always;
```

The `always` keyword instructs Nginx to add the header even for appropriate error status responses, not just certain success responses. Check the `http`, `server`, and `location` scopes to understand how directives are inherited; configuration inside a `location` block can affect header inheritance from parent levels.

If using CSP:

```nginx
add_header Content-Security-Policy "frame-ancestors 'none'" always;
add_header X-Frame-Options "DENY" always;
```

Do not add a full CSP string if the application already emits another CSP without understanding how policies combine. Multiple enforcing policies coexisting can make the policy stricter than intended.

### 8.2 Apache HTTP Server

Example:

```apache
Header always set X-Frame-Options "DENY"
```

With CSP:

```apache
Header always set Content-Security-Policy "frame-ancestors 'none'"
```

Ensure `mod_headers` is enabled and the directive is placed in the appropriate virtual host or directory block. Inspect actual responses because an upstream application or proxy in front may alter headers.

### 8.3 Java Servlet

A Java application can set response headers before sending content:

```java
protected void doGet(HttpServletRequest request,
                     HttpServletResponse response) throws IOException {
    response.setHeader("X-Frame-Options", "DENY");
    response.setContentType("text/html;charset=UTF-8");
    response.getWriter().write("<!doctype html><title>Account</title>");
}
```

In a real application, set the header in a security filter or shared security configuration mechanism so no route is missed. If a route requires different embedding rules, create an intentional exception and verify access controls.

### 8.4 Avoid Duplicate or Conflicting Headers

Verify whether the application, framework, CDN, and reverse proxy are all emitting XFO. Do not rely on the browser picking the "right" value when receiving multiple conflicting values. Pick one place as the primary configuration source or ensure all layers emit the same policy.

## 9. XFO Does Not Replace Other Protections

XFO reduces the risk of unauthorized framing, but it has a limited protection scope.

| Measure | Primary Protection | Can XFO Replace It? |
| --- | --- | --- |
| CSP `frame-ancestors` | Controls which ancestors are allowed to embed the page. | No; this is the modern and more flexible mechanism. |
| CSRF token | Verifies state-changing requests originate from a valid application flow. | No. |
| SameSite cookie | Restricts cookie sending in certain cross-site contexts. | No. |
| Authentication | Identifies the session/user. | No. |
| Authorization | Checks permissions on resources/actions. | No. |
| XSS prevention | Prevents malicious scripts from running in the origin. | No. |
| `frame-src` | Controls which iframes a page is allowed to load. | No; different control direction. |

XFO also does not protect against a malicious page already running scripts in the same origin, a privileged browser extension, or a user tricked into performing an action through a legitimate UI without framing. Use re-confirmation for sensitive transactions, CSRF protection, and server-side authorization checks.

### 9.1 JavaScript Frame-Busting Is Not a Primary Solution

Some legacy applications use scripts checking `window.top !== window.self` and then navigating out of the frame. This frame-busting technique can be neutralized by `sandbox`, race conditions, browser behavior, or how the attacker lays out the page.

HTTP response headers enforced by the browser before page content activates are a far more reliable way to control framing. Do not rely on JavaScript frame-busting to replace XFO or `frame-ancestors`.

## 10. Testing `X-Frame-Options` with DevTools

Perform this on a test application under your control.

### 10.1 Inspect Response Headers

1. Open the target page in the browser.
2. Open DevTools → Network.
3. Select the main document request.
4. In Response Headers, look for `X-Frame-Options`.
5. Verify `DENY` or `SAMEORIGIN` matches the design.
6. Also check error responses, redirects, and secondary routes.

The header must appear in the actual HTML response. Seeing a configuration in an Nginx file or Java code does not prove production requests receive the header.

### 10.2 Create a Same-Origin Iframe Test Page

In a same-origin lab, create a page:

```html
<!doctype html>
<html lang="vi">
  <body>
    <h1>Same-origin test page</h1>
    <iframe src="/account" title="Account page"></iframe>
  </body>
</html>
```

Expected results:

- With `DENY`, `/account` is not displayed inside the iframe.
- With `SAMEORIGIN`, the same-origin page can be displayed inside the iframe.

### 10.3 Create a Cross-Origin Test Page

Run the embedding page on a different origin, such as `https://attacker-lab.example.net`, and embed:

```html
<!doctype html>
<html lang="vi">
  <body>
    <h1>Cross-origin test page</h1>
    <iframe
      src="https://app.example.com/account"
      title="Cross-origin framing test">
    </iframe>
  </body>
</html>
```

Expected results:

- `DENY`: the browser blocks the target page from being embedded.
- `SAMEORIGIN`: the browser blocks it because the embedding page's origin differs from the target's origin.
- `ALLOW-FROM`: do not rely on this value; modern browsers may ignore it.

Browsers typically display a message in the Console stating that framing was refused. The outer page might see only an empty iframe or an error notice; that does not mean the iframe successfully loaded content.

### 10.4 Inspect with `curl`

You can inspect response headers:

```bash
curl -I https://app.example.com/account
```

Expected output looks like:

```http
HTTP/2 200
content-type: text/html; charset=utf-8
x-frame-options: DENY
```

`curl` only reads response headers; it does not simulate browser framing behavior. Combine `curl` with iframe testing and the browser Console.

## 11. Troubleshooting Deployment Issues

| Symptom | Possible Cause | How to Verify |
| --- | --- | --- |
| Internal portal cannot embed the page | Target page sends `DENY` or `SAMEORIGIN`. | Check XFO and CSP `frame-ancestors` on the response. |
| `ALLOW-FROM` has no effect | Browser does not support the legacy syntax. | Replace with CSP `frame-ancestors`. |
| Header exists on homepage but is missing on subpages | Config applies to only one route or response is generated at another layer. | Check each document response, errors, and redirects. |
| Browser still blocks even after adding portal to `frame-ancestors` | XFO `SAMEORIGIN` or another enforcing CSP still applies on that browser. | Inspect all actual CSP headers and XFO. |
| Meta CSP does not prevent framing | `frame-ancestors` is not supported via meta delivery. | Emit the directive via HTTP response header. |
| Same-origin still cannot embed | `DENY`, CSP `frame-ancestors 'none'`, or a cross-origin ancestor exists in the chain. | Check the full ancestor chain and response policy. |
| `curl` shows the header but browser behaves differently | Caching, redirects, different responses, or additional policies exist. | Inspect the actual document request in Network and Console. |
| Duplicate headers | App, proxy, and CDN all add the header. | Choose one configuration source or align all layers. |

### 11.1 Multiple CSP Headers

If a response has multiple enforcing CSP headers, the browser enforces all policies simultaneously. A second policy cannot relax the first policy. For example, if one header allows a partner portal while another header has `frame-ancestors 'self'`, the partner portal may still be blocked.

Inspect all response headers at the final endpoint received by the browser, not only the application's configuration file.

### 11.2 Cache and CDN

If the framing policy varies by route or tenant, verify whether CDN caching serves the wrong response/headers. Security headers should be bound consistently to their corresponding response content. Never let a cache serve widget content with the account page's policy or vice versa.

## 12. Rollout Process

1. **Inventory routes:** classify login, account, admin, widget, and public content pages.
2. **Determine embedding needs:** ask which routes genuinely need an iframe, by which origins, and for what purpose.
3. **Select policy:** use `DENY` for pages not needing embedding; `SAMEORIGIN` if only internal embedding is needed; use a `frame-ancestors` allowlist if partners are needed.
4. **Configure on responses:** set headers at the framework or reverse proxy, ensuring coverage across all routes needing protection.
5. **Check for duplicate headers:** inspect actual responses from CDN/proxy and remove conflicting values.
6. **Test iframes:** verify same-origin, cross-origin, and nested frame chains on target browsers.
7. **Verify business flows:** confirm legitimate widgets still work and sensitive pages cannot be embedded.
8. **Monitor post-deployment:** check Console errors, CSP reports, and feedback from integrated portals.

## 13. Anti-Clickjacking Protection Checklist

- [ ] Login and sensitive pages have XFO or CSP `frame-ancestors`.
- [ ] `DENY` is used on routes with no embedding needs.
- [ ] `SAMEORIGIN` is used only when same-origin embedding is genuinely required.
- [ ] `ALLOW-FROM` is not used for new deployments.
- [ ] `frame-ancestors` is sent via HTTP response header, not via `<meta>`.
- [ ] `frame-ancestors` is not confused with `frame-src`.
- [ ] Every allowed partner origin has a business justification and has been verified.
- [ ] Headers are present on routes, error responses, and required hosts.
- [ ] No conflicting XFO/CSP headers come from the app, proxy, or CDN.
- [ ] Same-origin and cross-origin framing have been tested on target browsers.
- [ ] CSRF tokens, authorization, and transaction confirmation remain enforced.
- [ ] Embedded widgets carry minimal data and privileges.

## 14. Self-Check Questions

1. How does clickjacking exploit iframes and user interactions?
2. How does `X-Frame-Options: DENY` differ from `SAMEORIGIN`?
3. Why does a different subdomain origin still fail `SAMEORIGIN`?
4. Why should `ALLOW-FROM` not be used?
5. Where is XFO sent and why does a `<meta>` element have no effect?
6. How does `frame-ancestors` differ from `frame-src`?
7. When both XFO and CSP `frame-ancestors` are present, how do modern browsers decide framing?
8. Why does a successful `curl` check not prove the browser allows or blocks an iframe?
9. Does XFO replace CSRF tokens or authorization?
10. How can you allow a partner portal to embed a widget while forbidding framing of admin pages?

## 15. Summary

`X-Frame-Options` is a response header that helps control whether a page can be displayed inside a frame. `DENY` forbids framing; `SAMEORIGIN` allows only same-origin framing; `ALLOW-FROM` is deprecated and inconsistently supported by modern browsers. The header must be sent in the HTTP response and cannot be replaced by a `<meta>` element.

For modern applications, CSP `frame-ancestors` is the more flexible choice: it can forbid all ancestors, allow only same-origin, or specify particular partner portals. This directive does not fall back from `default-src`, must be sent via a response header, and checks the entire ancestor chain. XFO/`frame-ancestors` reduce clickjacking risk, but they do not replace CSRF protection, XSS prevention, authentication, or authorization. Choose policies per route, inspect actual responses, and test iframes on target browsers before broad rollout.
