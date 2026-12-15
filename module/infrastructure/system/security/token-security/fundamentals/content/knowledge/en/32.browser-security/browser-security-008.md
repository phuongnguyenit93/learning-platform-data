# Referrer-Policy: Controlling Navigation Source Information in the Browser

## 1. Why Does Referrer-Policy Matter to Token Security?

In an authenticated and authorized system, the browser typically traverses many addresses: login pages, OAuth 2.0/OpenID Connect (OIDC) callback pages, internal APIs, CDNs, analytics tools, and external links. When the browser sends a subsequent HTTP request, it **may attach the source page address** in the `Referer` request header. That address sometimes contains sensitive parameters such as `code`, `state`, administrative paths, invitation codes, or a token misplaced in the URL.

`Referrer-Policy` is a **browser** mechanism allowing an application to specify how much of the source URL may be revealed when subsequent requests are generated. It defends against a specific leakage channel: **source URLs being placed into the `Referer` request header**.

Within **SECURITY_TOKEN_SECURITY_FUNDAMENTALS**, distinguish three layers of concern:

- **Token issuance and validation:** the server validates JWT signatures or looks up opaque tokens, `iss`, `aud`, `exp`, scopes, permissions, and revocation status.
- **Token lifecycle and storage:** access tokens have short lifetimes; refresh tokens are strictly protected; systems handle stolen or replayed tokens.
- **Browser surface:** avoid putting tokens in URLs, control data the browser automatically sends to other origins, mitigate XSS, and protect OAuth/OIDC callbacks. `Referrer-Policy` belongs to this layer.

> **Key takeaway:** This policy does not authenticate users, validate JWTs, revoke tokens, or prevent malicious JavaScript from reading data JavaScript already has access to. It reduces the risk of **leaking source URLs** during navigation and resource loading.

### What Should You Be Able to Do After This Lesson?

1. Distinguish `Referer`, `Referrer-Policy`, `Origin`, and `document.referrer`.
2. Choose appropriate policy values for regular pages and sensitive pages such as OAuth callbacks.
3. Configure and inspect policies in HTTP responses, HTML, and Java applications.
4. Recognize policy limitations and pair them with Authorization Code + PKCE, CSRF defenses, cookies, and token controls.

## 2. How Does the Browser Send `Referer`?

Suppose a user is at:

```text
https://app.example.com/oauth/callback?code=AUTH_CODE_123&state=XYZ#result
```

This page loads an image from:

```text
https://telemetry.example.net/pixel.gif
```

Under a policy allowing full URL disclosure, the request to the telemetry server may contain:

```http
GET /pixel.gif HTTP/1.1
Host: telemetry.example.net
Referer: https://app.example.com/oauth/callback?code=AUTH_CODE_123&state=XYZ
```

The destination server may record `Referer` in access logs, analytics pipelines, application logs, or tracking storage. If the query contains credentials, unintended recipients gain visibility into them. In modern browsers with the default `strict-origin-when-cross-origin` policy, cross-origin HTTPS requests in this example normally send only `https://app.example.com/`; the full-URL example above illustrates an **overly permissive configuration** such as `unsafe-url` or legacy behavior without cross-origin restrictions.

### Frequently Confused Terms

| Component | Role | Who Controls / Uses It? |
| --- | --- | --- |
| `Referer` | **Request header** indicating the source URL of an HTTP request. Historically misspelled without an "r" and preserved as such. | Generated and trimmed by the browser per policy; readable by destination servers. |
| `Referrer-Policy` | **Response header** instructing the browser how much information to include in `Referer` for subsequent requests from the document context. | Configured by the source page's server. |
| `document.referrer` | JavaScript property representing the referrer of the currently open document, if available. | Readable by page JavaScript; value depends on navigation and policy. |
| `Origin` | Request header identifying the request's origin, widely used in CORS and CSRF defenses. | Sent by the browser on specific request types; not synonymous with `Referer`. |
| `referrerpolicy` | HTML attribute or Fetch API option overriding the policy for a specific request. | Page HTML/JavaScript code. |

### Full URL vs. Origin

For the source URL `https://app.example.com/account?tab=security#devices`:

- **Origin** is `https://app.example.com/` (scheme + host + port if applicable).
- **Full URL** in a `Referer` context includes the origin, path `/account`, and query `?tab=security`.
- **Fragments** after `#` are omitted from `Referer`; username/password credentials in the URL's userinfo section are also stripped from referrers.
- Two addresses are same-origin only when **scheme, host, and port** all match. `https://app.example.com` and `https://api.example.com` are cross-origin; `https://app.example.com` and `http://app.example.com` are also cross-origin.

Depending on browsers, extensions, user privacy settings, or navigation method, the `Referer` header may be stripped or further truncated. Servers **must never treat this header as a trusted identity**.

## 3. The Eight Values of Referrer-Policy

Consider an HTTPS source page with URL `https://app.example.com/private?ticket=123`. In the table below, "URL" means sending the source URL including path and query (without fragment); "origin" means sending only `https://app.example.com/`; "—" means sending no `Referer`.

| Value | To **same-origin** HTTPS URL | To **cross-origin** HTTPS | From HTTPS to HTTP (**downgrade**) |
| --- | :---: | :---: | :---: |
| `no-referrer` | — | — | — |
| `no-referrer-when-downgrade` | URL | URL | — |
| `origin` | origin | origin | origin |
| `origin-when-cross-origin` | URL | origin | origin |
| `same-origin` | URL | — | — |
| `strict-origin` | origin | origin | — |
| `strict-origin-when-cross-origin` | URL | origin | — |
| `unsafe-url` | URL | URL | URL |

Interpreting each value by use case:

- **`no-referrer`:** sends no `Referer`. Suitable for sensitive pages such as callbacks processing authorization codes or pages with paths needing disclosure limits.
- **`strict-origin-when-cross-origin`:** sends the full URL for same-origin requests; sends only the origin to different HTTPS origins; sends nothing on HTTPS → HTTP. This is the **common modern browser default** and a sensible baseline for most applications.
- **`same-origin`:** retains the referrer internally within the same origin, sending nothing to other origins. Useful when an app needs internal navigation metrics without external attribution.
- **`strict-origin`:** reveals only the origin on secure-level destinations; never exposes path/query, even for same-origin requests.
- **`origin`:** sends only the origin, even on HTTPS → HTTP downgrades. When downgrade blocking is desired, prefer `strict-origin`.
- **`origin-when-cross-origin`:** keeps full URL same-origin and sends origin cross-origin, including downgrades; less strict than `strict-*` variants.
- **`no-referrer-when-downgrade`:** omits on downgrade, but can send **both path and query to cross-origin HTTPS websites**. This was a historical default; do not assume it remains the current default.
- **`unsafe-url`:** sends the full source URL even cross-origin or on downgrades. Its name reflects path/query leakage risks; rarely justified on authenticated applications.

For HTTP source pages, rules likewise depend on whether a connection moves from a higher security level to a lower one. The table focuses on **HTTPS sources** since HTTPS is mandatory for token-handling applications in practice.

### Decision Flow for `strict-origin-when-cross-origin`

```mermaid
flowchart TD
    A["Source page needs to send request"] --> B{"Same origin?"}
    B -->|Yes| C["Referer: source URL without fragment"]
    B -->|No| D{"HTTPS → HTTP?"}
    D -->|Yes| E["Send no Referer"]
    D -->|No| F["Referer: origin only"]
```

Example:

```text
Source: https://app.example.com/profile?tab=security

Target 1: https://app.example.com/api/me
Referer: https://app.example.com/profile?tab=security

Target 2: https://cdn.example.net/asset.css
Referer: https://app.example.com/

Target 3: http://metrics.example.net/pixel
Referer: [not sent]
```

Note that `strict-origin-when-cross-origin` **still sends the query on same-origin requests**. Thus, if an authorization code, access token, or sensitive parameter is in the URL, the default policy alone will not prevent it from appearing in logs of same-origin resources.

## 4. Where Should the Policy Be Configured?

### 4.1. HTTP Response Header: Preferred Option

The server returns the policy alongside the HTML page:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=UTF-8
Referrer-Policy: strict-origin-when-cross-origin
```

The advantage of response headers is that the browser applies them immediately upon receiving the response, even before parsing the HTML and loading resources. For sensitive pages:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=UTF-8
Referrer-Policy: no-referrer
Cache-Control: no-store
```

`Cache-Control: no-store` is a separate caching control. It **does not replace** `Referrer-Policy`; here the two headers address two distinct leak paths.

Example Nginx baseline configuration:

```nginx
server {
    listen 443 ssl;
    server_name app.example.com;

    add_header Referrer-Policy "strict-origin-when-cross-origin" always;

    # Other TLS, proxy, and location configurations...
}
```

The `always` parameter ensures Nginx adds the header on non-2xx responses as well. When nested `location` blocks also use `add_header`, inspect Nginx header inheritance rules to avoid dropping headers on specific paths. A dedicated policy for callbacks can be placed at the application or route level, checking the final header observed by the browser so layers do not overwrite each other.

### 4.2. Java Example with Spring Boot

In Java apps using Spring Boot 3 / Jakarta Servlet, response headers can be set before processing the request. The example below illustrates a baseline policy and a sensitive callback route:

```java
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

import java.io.IOException;

@Component
public class ReferrerPolicyFilter extends OncePerRequestFilter {

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain filterChain
    ) throws ServletException, IOException {

        String path = request.getServletPath();
        boolean sensitiveCallback =
                path.equals("/oauth/callback")
                || path.startsWith("/login/oauth2/code/");

        String policy = sensitiveCallback
                ? "no-referrer"
                : "strict-origin-when-cross-origin";

        response.setHeader("Referrer-Policy", policy);
        filterChain.doFilter(request, response);
    }
}
```

Adjust the callback paths to match your real application. If Spring Security, a reverse proxy, or another filter also sets `Referrer-Policy`, pick one consistent owner and verify the final response header. Legacy `javax.servlet` apps use different package imports. This example demonstrates header emission rather than a complete Spring Security configuration.

**An important timing point:** `Referrer-Policy` on the callback page's response governs requests **initiated after the callback page is received**. It cannot alter the `Referer` of the incoming request that already arrived at the callback before the response was sent.

### 4.3. HTML `meta` and Per-Element Attributes

Inside HTML you can declare:

```html
<head>
  <meta name="referrer" content="strict-origin-when-cross-origin">
</head>
```

This helps when response headers cannot be controlled, but applies **later than HTTP headers**: resources fetched before the browser parses the `meta` tag may use another policy. When you control the server, prefer HTTP headers.

For an individual request:

```html
<!-- External link does not pass the source URL. -->
<a href="https://partner.example.net/help"
   target="_blank"
   rel="noreferrer noopener">
  View partner guide
</a>

<!-- This image sends no Referer even if the page sets a different policy. -->
<img
  src="https://images.example.net/banner.png"
  referrerpolicy="no-referrer"
  alt="Illustrative banner">
```

`rel="noreferrer"` applies to links and suppresses the referrer when navigating via that link; `noopener` prevents the destination page from accessing the opening window via `window.opener`. These are **two distinct mechanisms**. Many resource-loading elements support `referrerpolicy`; verify support for the specific element and target browsers when using it.

With the Fetch API:

```javascript
fetch("https://telemetry.example.net/event", {
  method: "POST",
  referrerPolicy: "no-referrer",
  credentials: "omit"
});
```

`referrerPolicy` controls this request's referrer. `credentials: "omit"` is a **separate** decision about sending browser credentials such as cookies; it does not strip tokens from the body, query string, or app-added headers.

### 4.4. Scope and Precedence

- Response headers establish the policy for the returned document context; requests originating from the document generally inherit its policy.
- Element `referrerpolicy` attributes or Fetch `referrerPolicy` options can set a per-request policy.
- `rel="noreferrer"` on links suppresses the referrer for that navigation.
- Headers and `meta` values must be **valid directives**; invalid values may be ignored by the browser, falling back to default behavior.
- Pages inside an `iframe`, redirect responses, and cross-origin resources have their own contexts/policies. Do not assume from one URL's header that an entire redirect chain or all frames behave identically; inspect actual requests.

## 5. Risk Model: OAuth 2.0 / OIDC Callbacks

A common example is the **Authorization Code Flow with PKCE**:

```mermaid
sequenceDiagram
    participant U as Browser
    participant AS as Authorization Server
    participant APP as Application
    participant X as Third-party origin
    U->>AS: Login / consent
    AS-->>U: Redirect with code and state
    U->>APP: GET /oauth/callback?code=...&state=...
    Note over APP: Validate state, exchange code with PKCE
    APP-->>U: Post-login page / redirect
    U-->>X: Outbound resource request (if any)
    Note over U,X: Referer depends on Referrer-Policy
```

An authorization code is a short-lived, typically single-use credential exchanged for tokens. `state` correlates request/callback and defends against OAuth CSRF; it must not be treated as a secret replacing PKCE. In OIDC, apply corresponding checks such as `nonce` when used, verifying the ID token, issuer, audience, and protocol constraints.

### Leakage Scenario

1. The authorization server navigates to `https://app.example.com/oauth/callback?code=abc&state=xyz`.
2. The callback page loads scripts, images, ad pixels, or navigates the user to another website.
3. If the policy permits sending **full URLs to other origins** (such as `unsafe-url`), third-party origins may receive `code=abc` in `Referer` and record it in logs.
4. Under `strict-origin-when-cross-origin`, other HTTPS origins typically receive only `https://app.example.com/`; **same-origin requests can still carry the full query**.
5. Using `no-referrer` on the callback page curbs both cases for requests originating from that page.

A leaked code does not automatically mean an attacker can exchange it for tokens: PKCE, redirect URI binding, short TTL, and single-use enforcement reduce exploitability. Still, **never rely on PKCE to excuse code leakage**.

### Safe Callback Design

- Use **Authorization Code Flow + PKCE**; avoid flows putting access tokens directly in browser URLs.
- Validate `state` and OAuth/OIDC checks before establishing a session. During exchange, supply the exact `redirect_uri` and `code_verifier` per protocol.
- Process and strip `code`/`state` from the URL as early as possible: the server can exchange the code and **redirect to a clean URL**; an SPA can use `history.replaceState` after reading and validating the parameters.
- Avoid loading unnecessary resources or scripts, especially third-party ones, on the callback page before finishing URL processing.
- Serve callbacks with `Referrer-Policy: no-referrer`; for sensitive HTML pages, add `Cache-Control: no-store` and a fitting Content Security Policy (CSP).
- Limit logging and telemetry: **do not log raw URLs containing code/tokens**, Authorization headers, or credential cookies. A strict referrer policy cannot clean up logs already recorded from the incoming callback request itself.
- After login, maintain the session via secure storage, e.g., a session cookie with `Secure`, `HttpOnly`, and `SameSite` matched to the login flow; keep refresh tokens in a trusted component appropriate to the architecture.

Example SPA cleanup after extracting callback parameters and running required checks:

```javascript
const current = new URL(window.location.href);
const code = current.searchParams.get("code");
const state = current.searchParams.get("state");

// Pass code/state to callback logic that verifies state and PKCE.
// Never send code, state, or tokens to logs / analytics tools.

current.searchParams.delete("code");
current.searchParams.delete("state");
window.history.replaceState(null, "", current.pathname + current.search + current.hash);
```

This snippet illustrates **cleaning the displayed address** only—it does not exchange codes, verify `state`, or validate OIDC. In production flows, finish consuming the parameters and preserve non-sensitive query params when appropriate. `replaceState` does not erase data already recorded in network logs, prior browser history, or observability tools, so preventing leaks up front remains critical.

### Do JWT, Opaque, Access, and Refresh Tokens Differ Here?

| Type | If Placed in a URL and Leaked via `Referer` | Proper Handling |
| --- | --- | --- |
| JWT access token | Can be used as a bearer token while valid; payload exposes claims even if signature is intact. | Avoid URLs; bound `exp`, `aud`, scope; control storage and transmission. |
| Opaque access token | Claims are not directly readable, yet the token string remains usable if accepted by servers. | Avoid URLs; enforce validity, permissions, revocation, and abuse monitoring. |
| Refresh token | Can mint new access tokens or extend sessions, so leakage impact is severe. | Never place in URLs; secure storage, implement rotation/reuse detection or sender constraints. |
| Authorization code | Others may attempt to exchange it for tokens within its lifetime if other layers are weak. | Authorization Code + PKCE, single-use, short-lived, clean callbacks, and strict policy. |

`Referrer-Policy` makes no distinction between JWT and opaque tokens in URLs: it evaluates only the **source URL** and disclosure rules. Distinguishing formats and credential types belongs to token lifecycle design and server validation.

## 6. Combining with Other Defense Layers

| Mechanism | Primary Protection | What It Does **Not** Solve Alone |
| --- | --- | --- |
| `Referrer-Policy` | Limits source URLs in browser-generated `Referer` headers. | Does not stop XSS, destination URL logging, request bodies, or app-sent headers. |
| CSP | Restricts script sources, frames, connections, and allowed resources per policy. | Does not alter referrer rules or remove credentials from URLs. |
| CORS | Governs whether scripts from another origin can read cross-origin responses. | Does not stop requests from firing or guarantee blocking `Referer`. |
| `SameSite`, `Secure`, `HttpOnly` cookies | Mitigates certain CSRF paths, enforces HTTPS transport, blocks JS cookie reads. | Does not stop source URL disclosure; does not replace session/CSRF checks. |
| CSRF tokens / `Origin` checks | Binds state-changing operations to a valid context. | Does not control path/query disclosure in `Referer`. |
| PKCE, `state`, and OIDC checks | Reduces code theft, forged callbacks, and login context confusion. | Does not guarantee callback URLs avoid logs or third-party leaks. |
| JWT/opaque validation, scope, audience, expiry, revocation | Rejects invalid, expired, wrong-audience, or revoked tokens. | Does not stop valid bearer tokens leaked from the browser from being used. |

**Do not confuse `Origin` with `Referer`.** `Origin` normally contains only scheme/host/port and is sent on scenarios like CORS or certain state-changing requests. `Referer` may carry path/query details yet can be stripped due to policy/privacy. Neither is standalone proof of authentication: non-browser HTTP clients can forge headers. Anti-CSRF designs need proper verification (`Origin` when present, CSRF tokens, `state` for OAuth, `SameSite` cookies...) rather than permitting sensitive actions simply because `Referer` "looks right."

Enabling `no-referrer` site-wide may break traffic attribution analytics or legacy CSRF filters relying solely on `Referer`. Inspect valid flows and update dependent checks rather than relaxing policy on sensitive callbacks.

## 7. Practicing Policy Verification

### Step 1: Read Actual Response Headers

```bash
curl -I https://app.example.com/
curl -I https://app.example.com/oauth/callback
```

Expected output in an environment matching the example:

```text
/                 Referrer-Policy: strict-origin-when-cross-origin
/oauth/callback   Referrer-Policy: no-referrer
```

`curl -I` shows **which header the server returns**, but does not prove how browsers populate `Referer`. Real callbacks may redirect or require parameters; inspect actual responses in the browser Network tab. Never use real authorization codes or tokens in tests or reports.

### Step 2: Observe Requests in the Browser

1. Open DevTools → **Network**, and enable **Preserve log** to trace navigations.
2. Load a test page containing links/resources targeting both the same origin and another HTTPS origin you control.
3. Open each request → **Request Headers** → inspect `Referer`; inspect the source page's **Response Headers** to confirm `Referrer-Policy`.
4. Repeat on a page with `no-referrer`. Requests initiated from that page should omit `Referer`, unless altered by test context or element-level attributes.
5. Verify the final response after proxies, CDNs, Java filters, and redirects; never check configuration at only one layer.

### Expected Test Cases

| Case | Source Policy | Expected Result |
| --- | --- | --- |
| `/account?tab=2` → `/api/profile` same origin | `strict-origin-when-cross-origin` | `Referer` includes source URL and query. |
| HTTPS page → cross-origin HTTPS CDN | `strict-origin-when-cross-origin` | `Referer` contains source origin only. |
| HTTPS page → HTTP endpoint | `strict-origin-when-cross-origin` | No `Referer` sent. |
| Callback → any resource | `no-referrer` | No `Referer` sent. |
| Link with `rel="noreferrer"` → external site | Any page-level policy | Navigation via the link sends no `Referer`. |
| Page with `unsafe-url` → cross-origin HTTPS | `unsafe-url` | May send full URL including query; configuration to avoid. |

For HTTPS → HTTP, browsers may also block the request due to **mixed content**. If a request is never sent, that alone does not prove referrer policy suppressed it; separate both mechanisms during analysis.

### Step 3: Regression Testing with Dummy Data

Use a dummy URL such as `/oauth/callback?code=TEST_ONLY&state=TEST_ONLY`. Verify that outbound requests from the callback page never carry `TEST_ONLY` in `Referer` and never send it to logs/analytics. Check same-origin requests too, since the default policy can still send full paths/queries there. Never copy real secrets into DevTools screenshots or tickets.

## 8. Choosing a Policy by Page Type

| Area | Recommendation | Rationale / Considerations |
| --- | --- | --- |
| Most application pages | `strict-origin-when-cross-origin` | Balances compatibility with limiting cross-origin path/query leaks; solid baseline. |
| OAuth/OIDC callbacks handling `code`/`state` | `no-referrer` | Prevents callback URLs from leaking via referrers on subsequent requests; still process and clean URLs. |
| Pages with especially sensitive paths or queries | `no-referrer` or `strict-origin` | Restricts internal path/query disclosure too if business logic allows. |
| Pages needing internal funnel tracking without external leaks | `same-origin` | Keeps source URLs for internal requests; audit query parameters for sensitivity. |
| Specific external links | `rel="noreferrer noopener"` or `referrerpolicy="no-referrer"` | Tightens a single outbound navigation without altering the whole page's policy. |

These are **design patterns to evaluate**, not rigid rules for every system. Final choices depend on internal tracking, CSRF design, callback architecture, and what data appears in URLs.

## 9. Common Implementation Mistakes

**Mistake 1: "The site uses HTTPS, so URLs cannot leak."** HTTPS protects data in transit, yet destination websites still read the `Referer` header the browser legitimately sends to them. HTTPS does not govern how much path/query is disclosed.

**Mistake 2: "The default policy is enough to protect callbacks."** `strict-origin-when-cross-origin` strips queries toward cross-origin HTTPS, **but does not strip them for same-origin requests**. Callbacks carrying codes should prefer `no-referrer` and clean URLs.

**Mistake 3: "Using `no-referrer` makes putting tokens in queries safe."** Tokens still appear in the incoming server request, browser history, reverse proxy logs, app-triggered analytics, copied links, and JavaScript. Keep tokens out of URLs from the start.

**Mistake 4: "`Referrer-Policy` is a CSRF defense."** It primarily controls referrer disclosure. CSRF needs dedicated mechanisms; if an app requires `Referer` for CSRF and turns the header off, fix the verification logic.

**Mistake 5: "CORS blocks third parties from receiving `Referer`."** CORS restricts JavaScript from reading cross-origin responses; it does not necessarily stop requests from hitting destination servers. An image pixel can still fire a request and the target server still sees the sent headers.

**Mistake 6: "`<meta name="referrer">` is always equivalent to an HTTP header."** Meta applies only once parsed by the browser; earlier requests may use another policy. Response headers are the primary choice when you control the server.

**Mistake 7: "`document.referrer` reliably tells us who called an endpoint."** It is a browser document property that can be empty or truncated; HTTP endpoints can also be called by non-browser clients. Never use it as access-control proof.

**Mistake 8: "Turn on `unsafe-url` for more accurate analytics."** It can leak paths and queries to external origins and even across downgrades. If attribution is needed, emit purposeful telemetry rather than forwarding entire source URLs.

## 10. Applied Scenarios

**Scenario A.** Page `https://app.example.com/order?id=987` loads a script from `https://cdn.example.net/script.js` with `Referrer-Policy: strict-origin-when-cross-origin`. What does the CDN see?

**Answer:** For a standard cross-origin HTTPS request, `Referer` contains only `https://app.example.com/`, without `/order?id=987`.

**Scenario B.** Page `/oauth/callback?code=abc` returns the default policy and loads same-origin `/static/app.js`. Can `code` appear in the JS request's `Referer`?

**Answer:** Yes. Because it is same-origin, `strict-origin-when-cross-origin` sends the full source URL. Apply `no-referrer` to callbacks and strip codes from URLs promptly.

**Scenario C.** An application enforces full JWT `aud`/`scope` checks, yet reads an access token from `?access_token=...` and renders a third-party widget. What is wrong?

**Answer:** Strong JWT validation does not prevent tokens from entering logs, history, or referrers under permissive policies. Change how tokens are passed, eliminate URL tokens, and apply a strict referrer policy.

**Scenario D.** Security enables `no-referrer` site-wide, breaking money transfers because a legacy CSRF filter rejects requests missing `Referer`. Should they switch to `unsafe-url`?

**Answer:** No. Redesign CSRF checks around reliable signals such as `Origin`, CSRF tokens, and `SameSite` cookies as appropriate. Never weaken policy to accommodate reliance on an optional header.

## 11. Takeaways

1. `Referrer-Policy` controls **how much of the source URL** is placed into the `Referer` request header.
2. `strict-origin-when-cross-origin` is a common baseline: full URL same-origin, origin-only cross-origin, nothing on HTTPS → HTTP.
3. `no-referrer` belongs on OAuth/OIDC callbacks and pages with sensitive URLs; response policies govern **subsequent** requests initiated after receipt.
4. Tokens do not belong in URLs; if leaked, JWTs, opaque tokens, and refresh tokens all carry risks tied to the credential's privileges regardless of payload readability.
5. Always verify live requests in DevTools and pair with PKCE, CSRF defenses, CSP, cookie security, log redaction, token validation, and revocation.

### References

- [MDN — Referrer-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Referrer-Policy): syntax, directive values, and browser examples.
- [W3C — Referrer Policy](https://w3c.github.io/webappsec-referrer-policy/): normative rules for referrers and referrer policy.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): security requirements and threats in OAuth 2.0.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636): how PKCE mitigates intercepted authorization codes.
