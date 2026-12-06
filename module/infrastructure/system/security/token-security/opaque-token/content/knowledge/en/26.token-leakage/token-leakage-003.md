# Leakage in Referrers

> **Chapter:** Token leakage  
> **Lesson:** Leakage in Referrers  
> **Context:** OAuth 2.0 using opaque access tokens. The Authorization Server (AS) issues tokens; the Resource Server (RS) verifies tokens via introspection (RFC 7662) and checks scope, audience, expiry, revocation, and business permissions.  
> **Goal:** Explain HTTP `Referer` and `Referrer-Policy`, identify how credential-bearing URLs are sent to unintended destinations, distinguish query/fragment, build secure OAuth callbacks, choose browser policies, and handle token/code/state exposure incidents.

## 1. What is leakage in referrers?

**Referrer leakage** occurs when the URL of an open page is included by the browser in the HTTP `Referer` header of another request, thereby disclosing sensitive data present in the URL to the request recipient.

For example, an OAuth application redirects the browser back to a callback:

```text
https://app.example.com/oauth/callback?code=AUTH_CODE_X&state=STATE_Y
```

If the callback renders a page containing images, scripts, iframes, or navigation links, the browser may issue subsequent requests and include part or all of the callback URL in `Referer` **depending on referrer policy and request type**:

```http
GET /pixel HTTP/1.1
Host: metrics.example.net
Referer: https://app.example.com/oauth/callback?code=AUTH_CODE_X&state=STATE_Y
```

This **illustrates a case where policy permits sending the full URL**, not the default behavior of all modern browsers when going cross-origin. If the recipient is a service controlled by another party, `code` and `state` can be exposed.

The problem is even more severe if the URL contains an **opaque access token** or **refresh token** instead of an authorization code. A leaked bearer token can be replayed to the RS while it remains valid, regardless of whether the token is opaque.

**Foundational principle:** do not put bearer credentials into URLs that can appear in history, logs, referrers, or request observability systems.

## 2. `Referer` and `Referrer-Policy`: intentionally different spellings

HTTP has two easily confused names:

- **`Referer`** (missing an "r" compared to *referrer*): the request header sending the source page address according to rules.
- **`Referrer-Policy`** (spelled correctly): the response header for a website to control how much referrer information the browser sends on requests originating from the document.

Example:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Referrer-Policy: no-referrer
Cache-Control: no-store
```

If the browser honors this policy, requests originating from the page will **not include the `Referer` header**.

Do not write `Referrer` as the HTTP request header in documentation or proxy configurations and assume it is handled; the historical standard field is named `Referer`.

**`Referer` is not `Origin`.** `Origin` is a different header used in certain request/CORS/CSRF models. `Referrer-Policy` is not an API authorization mechanism and does not replace proper `Origin`/CSRF checks.

## 3. Which parts of a URL can HTTP `Referer` contain?

A typical URL:

```text
https://app.example.com/callback?code=AUTH_CODE_X&state=STATE_Y#section
|----- origin --------|-- path --|------------ query ----------|fragment
```

Per HTTP semantics, the `Referer` value can contain **origin, path, and query**, depending on policy. **Fragment** (`#section`) and **userinfo** (`username:password@host`) **are not included in Referer per standard**.

Case examples:

| URL part | Can appear in compliant `Referer`? | Risk |
| --- | --- | --- |
| Scheme, host, port (origin) | Yes | Can expose hostname or tenant if embedded in hostname |
| Path `/oauth/callback` | Yes when policy allows full URL | Can expose routing/session identifiers in path |
| Query `?code=...&state=...` | Yes when policy allows full URL | Leaks authorization code/state or credentials |
| Fragment `#access_token=...` | **No** per HTTP semantics | Can still leak via JavaScript/extensions/history; browser bugs have occurred historically |
| Userinfo in URL | **No** per standard | Still never place secrets here |

This leads to two conclusions:

1. **Query and path are direct referrer risk sources.**
2. **Fragments are not safe token storage areas.** They do not travel via compliant `Referer`, yet same-origin scripts can read `location.hash` and transmit its contents elsewhere; RFC 9700 also notes historical browser bugs involving fragments.

You must pinpoint whether data is in query, fragment, body, cookie, or header before assessing leakage paths.

## 4. Three leakage paths to distinguish

| Leakage path | Example | Primary defense layer |
| --- | --- | --- |
| **Document referrer** | Callback with `?code=...` makes requests to assets/links | `Referrer-Policy`, callback page free of third-party resources, URL cleanup |
| **URL sent as request target** | API `GET /orders?access_token=T` | Do not put tokens in URLs; use `Authorization` header or appropriate protected mechanism |
| **JavaScript/extension reading URL** | Script reads `window.location.search/hash` | Do not put secrets in URLs; restrict scripts, CSP, minimal callback |

`Referrer-Policy: no-referrer` addresses **the first path**; it does not automatically fix the other two.

If an access token is directly in the query of a request to the RS, the RS/proxy/CDN itself has already received the token in the URL even when `Referer` is empty. This is still token leakage because URLs frequently appear in logs and monitoring.

If a third-party script runs in the application's document, the referrer policy **does not stop the script from accessing `window.location`** within the same page context. Avoid loading external scripts on callback pages and keep tokens out of URLs from the start.

## 5. Do opaque tokens prevent referrer leakage?

**No.** An opaque token merely means the client/RS cannot read claims directly from the token. The string can still be a **bearer secret**.

Suppose:

```text
Opaque access token T = chuỗi ngẫu nhiên dài
AS store: HMAC(T) -> active=true, aud=Orders, scope=orders:read
RS: introspect T và quyết định cho phép
```

If a `Referer` request or URL log exposes `T`:

- An attacker does not need to decode T's contents to try using T.
- They only need to present T to an RS with the matching audience while it remains active.
- The RS cannot tell whether the token source is the legitimate client or an attacker if the token is bearer-only.
- `active:true` from introspection indicates token status, not who holds it.

Scope/audience/TTL reduce abuse scope and window, while revocation allows reacting on exposure. Sender-constrained tokens such as **DPoP/mTLS** reduce usability of a copied token elsewhere if the attacker **lacks** the key/certificate, yet **do not** turn secret leakage into a safe event that can be ignored.

## 6. Risk when an OAuth callback renders external resources

Authorization code flow:

```mermaid
sequenceDiagram
    autonumber
    participant U as Browser
    participant AS as Authorization Server
    participant App as OAuth Client callback
    participant Ext as Third-party resource

    U->>AS: Authorization request
    AS-->>U: Redirect về callback?code=C&state=S
    U->>App: GET /oauth/callback?code=C&state=S
    App-->>U: HTML có ảnh/script/link bên ngoài
    U->>Ext: Tải tài nguyên hoặc điều hướng
    Note over U,Ext: Referer phụ thuộc policy; có thể tiết lộ URL callback
    Ext-->>U: Response tài nguyên
```

If the callback document is rendered at a URL carrying `code` and `state`, it becomes a **referrer source** for subsequent requests. Per [RFC 9700 §4.2](https://www.rfc-editor.org/rfc/rfc9700.html#section-4.2), leakage can occur from either the client page or the AS page when containing external links/resources.

Examples to examine:

- Ad images, analytics pixels, or iframes loaded from another domain.
- A "Support" button pointing to a third-party ticketing system.
- CDN scripts for a library or support widget.
- Automatic navigation or `meta refresh`.
- User-generated links rendered on the page.
- **Same-origin** resources served through a different CDN/proxy/logging pipeline.

Not every cross-origin request sends the query in modern browsers. However, **security design must not depend on a single browser's defaults or policy** when the document contains an authorization code/state.

## 7. Leakage can also occur from the Authorization Server

Not only the client callback carries risk.

An authorization request sometimes looks like:

```text
https://auth.example.com/authorize?
  response_type=code
  &client_id=storefront-web
  &redirect_uri=https%3A%2F%2Fapp.example.com%2Foauth%2Fcallback
  &state=STATE_Y
  &code_challenge=PKCE_CHALLENGE
  &code_challenge_method=S256
```

If the AS renders a login/consent page at this query URL and embeds third-party assets/links, the referrer can disclose the **authorization request**, including `state`.

Some items in an authorization request may be protocol-public (e.g., `client_id` or PKCE `code_challenge`), but **`state` is the client's anti-CSRF correlation value** and should not leak. There may also be resources, login hints, or user privacy information in the request.

**Leak timing matters:** `state` leaked on the AS login/consent page happens **before the client processes the callback**; the client cannot mark it consumed yet. Hence relying solely on one-time `state` after callback is insufficient against leaks from the AS.

The AS should also avoid third-party resources on the authorization endpoint, set strict policies, and limit sensitive data in the authorization request URI.

## 8. Consequences if an authorization code leaks

An authorization code is a short-lived credential used to exchange for access tokens at the AS.

If an attacker obtains the code via referrer:

1. The attacker can attempt to submit the code to the token endpoint before the legitimate client.
2. If code exchange succeeds, the attacker can receive tokens within the grant's scope.
3. If the legitimate client exchanges the code first, the code must be marked used by the AS; the attacker must not be allowed to exchange it again.
4. If the code is reused, the AS must handle it per reuse-prevention, auditing, and OAuth recommendation policies.

**PKCE** mitigates risk: the authorization code is bound to `code_challenge`, so the exchanger needs the matching `code_verifier`. Confidential client authentication and redirect URI binding are also protective layers in the OAuth model.

Yet PKCE **does not make referrer leaks acceptable**. If a client/attacker obtains the other needed values via other paths, risk remains. Nor does PKCE protect a raw access token that already leaked while active; that mechanism has no further code exchange step to reject the attacker.

Per RFC 6749, an authorization code must be **invalidated after first use**. Clients must not "reuse the code" to recover from callback errors, and the AS must not issue two sets of tokens from the same code.

## 9. Consequences if `state` leaks

`state` is commonly used to bind the authorization response to the client-initiated authorization request and defend against forms of CSRF/login CSRF.

If an attacker learns a valid `state` **before the callback is processed**, defenses relying on `state` unpredictability can be weakened. The risk depends on the full OAuth flow, browser session binding mechanisms, and other protections.

A good design:

- Generate `state` via a CSPRNG with sufficient entropy.
- Bind `state` to the initiated browser session/authorization request.
- Verify `state` with constant-time/safe comparison in the right context.
- Mark `state` consumed/invalid after a valid callback.
- Keep lifetime short and do not reuse across multiple authorization attempts.
- Do not embed PII or other plaintext secrets inside `state`.
- Do not derive `state` from predictable values like plain usernames/timestamps.
- Use PKCE appropriately alongside modern OAuth requirements; do not treat state as replacing everything.

Do not conclude "state leak guarantees account takeover" or "PKCE makes state unnecessary": outcomes depend on architecture and how defenses work together.

## 10. Query, fragment, and `response_mode`: understanding properly

Comparing three ways of returning data through the browser:

| Return method | Example | Typical risk |
| --- | --- | --- |
| Authorization code query | `/callback?code=C&state=S` | Code/state can appear in referrer if full URL is sent, and in history/logs |
| Access token via legacy implicit flow fragment | `/callback#access_token=T&state=S` | Fragment is excluded from standard `Referer`, but readable by scripts/URL history/browser bugs |
| `response_mode=form_post` | AS returns HTML form POST with code/state to callback | Avoids putting code in callback query in normal flow, but must protect POST/body/session/CSRF |

**Do not misunderstand:** Fragment `#access_token=...` is not in the HTTP request target sent to the server on normal navigation and is not placed in standard `Referer`. Still, **do not use fragments as a token vault**; page JS, browser extensions, browser history, malicious scripts, or implementation bugs can still expose them.

[RFC 9700](https://www.rfc-editor.org/rfc/rfc9700.html#section-4.2) recommends using the **authorization code flow**, discouraging response types that issue access tokens directly at the authorization endpoint; it also mentions `form_post` as a measure to reduce referrer leakage in authorization responses.

**`form_post` does not solve everything automatically:** you must handle cookies, CSRF, state, cross-site POST, session fixation, and avoid logging request bodies containing code/state. With POST callbacks, `SameSite` details and browser behavior must be tested.

## 11. Modern default referrer policies are not enough

Modern browsers typically default to **`strict-origin-when-cross-origin`** when no explicit policy is set. Under this policy:

- **Same-origin:** may send origin + path + query.
- **Cross-origin HTTPS → HTTPS:** typically sends origin only, omitting path/query.
- **HTTPS → HTTP:** sends no `Referer` on security downgrade.

Callback example:

```text
https://app.example.com/oauth/callback?code=C&state=S
```

May result in:

```http
GET /assets/app.js HTTP/1.1
Host: app.example.com
Referer: https://app.example.com/oauth/callback?code=C&state=S
```

This is a **same-origin request**, so even modern defaults can leak the full query to an asset server or a different logging layer under the same origin.

For normal cross-origin HTTPS, modern defaults typically send only:

```http
Referer: https://app.example.com/
```

However, systems may encounter older browsers, WebViews, weakly configured policies (`unsafe-url`, `no-referrer-when-downgrade`), or unusual handling paths. **Do not rely on browser defaults to protect callbacks carrying code/state.**

## 12. `Referrer-Policy` comparison table

Suppose the document is at:

```text
https://app.example.com/oauth/callback?code=C&state=S
```

| Policy | Same-origin HTTPS asset | Cross-origin HTTPS | HTTPS → HTTP |
| --- | --- | --- | --- |
| `no-referrer` | Sends no `Referer` | Sends none | Sends none |
| `same-origin` | May send full origin/path/query | Sends none | Sends none |
| `origin` | Origin only | Origin only | May send origin even on downgrade; weigh carefully |
| `strict-origin` | Origin only | Origin only if no downgrade | Sends none |
| `strict-origin-when-cross-origin` | May send full origin/path/query | Origin only | Sends none |
| `no-referrer-when-downgrade` | Full origin/path/query | Full origin/path/query | Sends none |
| `unsafe-url` | Full origin/path/query | Full origin/path/query | Full origin/path/query |

The table summarizes standard behavior; browsers/legacy user agents may vary. See [MDN Referrer-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Referrer-Policy) for detailed reference.

**Recommendation for OAuth callbacks and authorization pages with sensitive parameters: `Referrer-Policy: no-referrer`.** General parts of a website may choose another policy balancing analytics and privacy, but do not weaken the policy on callbacks.

### Why is `same-origin` not enough?

It blocks cross-origin referrer transmission, yet same-origin assets, APIs, reverse proxies, and logs can still receive the callback URL containing code/state. `no-referrer` removes the source field even on same-origin requests originating from the document.

## 13. Root measure: do not put access/refresh tokens in URLs

Per [RFC 6750 §5](https://www.rfc-editor.org/rfc/rfc6750.html#section-5), bearer tokens should not be passed in page URLs. Typical leak-prone URL locations:

```text
BAD:
  https://api.example.com/orders?access_token=T
  https://app.example.com/dashboard?refresh_token=R
  https://app.example.com/t/T
  https://app.example.com/callback?token=T
```

On API requests, prefer using the **`Authorization` header** according to the access token type:

```http
GET /orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <opaque-access-token>
```

If it is a DPoP-bound access token, use `Authorization: DPoP <token>` **along with a DPoP proof** per RFC 9449; do not change it to Bearer.

In browser apps/BFFs, use a **secure session cookie** referencing the server-side session instead of embedding raw access/refresh tokens in links. Cookies are not magic charms: they still need `Secure`, `HttpOnly`, appropriate `SameSite`, CSRF defense, and permission checks.

An API server may be designed to support `access_token` in query under certain legacy standard contexts, yet that does not mean **it should be used in new designs**. Query strings routinely leak via history, logs, analytics, proxies, and Referer.

## 14. Preferred defense path for OAuth authorization code flow

A securely designed browser/client flow should:

1. Client creates the authorization request per trusted AS config, using **authorization code** and PKCE where applicable.
2. Client generates an unguessable `state` bound to the browser session/authorization attempt.
3. AS redirects to the registered/accepted callback URI per rules.
4. Callback processes code/state **before rendering content that can generate further requests**.
5. Client exchanges the code at the token endpoint with the PKCE verifier and client authentication if required.
6. Callback **renders no third-party resources** or external links while the URL still has code/state.
7. Server sets `Referrer-Policy: no-referrer` and `Cache-Control: no-store` on the callback.
8. After processing, redirect to a **clean URL** without `code`/`state`.
9. Landing page uses secure session/application state; tokens do not appear in the URL.
10. Do not log queries containing code/state and do not send this data to telemetry.

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant AS as Authorization Server
    participant C as Client callback
    participant T as Token endpoint
    B->>AS: Authorize với state + PKCE challenge
    AS-->>B: 302 /oauth/callback?code=C&state=S
    B->>C: GET /oauth/callback?code=C&state=S
    Note over C: Không render HTML/third-party asset
    C->>C: Verify state, dùng-once, lấy PKCE verifier
    C->>T: Exchange code bằng verifier + auth khi cần
    T-->>C: Token response
    C->>C: Tạo session server-side/hoàn tất đăng nhập
    C-->>B: 303 /app + no-referrer + no-store
    B->>C: GET /app (URL sạch)
```

**Order matters greatly:** proper OAuth checks must be performed before considering the user logged in; cleaning the URL does not replace `state`/PKCE verification.

## 15. Server-side callback: process then 303 to a clean URL

A solid pattern for web backends/BFFs is for the callback **not to serve an HTML page at the URL still carrying `code`/`state`**. Instead, the backend verifies, exchanges the code, establishes the session, and redirects to a clean path.

Node.js/Express **pseudocode** example:

```javascript
app.get("/oauth/callback", async (req, res) => {
  // Đặt header trước khi bất kỳ response body/navigation nào được tạo.
  res.set("Referrer-Policy", "no-referrer");
  res.set("Cache-Control", "no-store");
  res.set("Pragma", "no-cache");

  try {
    const code = req.query.code;
    const state = req.query.state;

    // Phải kiểm state thuộc browser session đã khởi tạo và chỉ dùng 1 lần.
    const attempt = await authAttempts.consumeOnce(
      req.cookies.oauth_attempt,
      state
    );

    if (!attempt || typeof code !== "string") {
      return res.redirect(303, "/signin?error=authorization_failed");
    }

    // Kiểm redirect URI, token endpoint và PKCE verifier từ state server-side.
    const tokens = await oauth.exchangeCode({
      code,
      codeVerifier: attempt.codeVerifier,
      redirectUri: attempt.redirectUri
    });

    // Bảo vệ token phía backend, dùng cookie phiên opaque không lộ token.
    const session = await sessions.createForAuthorizedUser(tokens);

    res.cookie("app_session", session.id, {
      secure: true,
      httpOnly: true,
      sameSite: "lax",
      path: "/"
    });

    return res.redirect(303, "/app");
  } catch (err) {
    // Không log req.originalUrl/query chứa code/state.
    audit.record("oauth_callback_failed", { type: "internal_error" });
    return res.redirect(303, "/signin?error=authorization_failed");
  }
});
```

**Note:** `authAttempts`, `oauth`, `sessions`, and `audit` are hypothetical abstractions; this example is not production code. Protections for session fixation, CSRF, cookie path/domain, PKCE verifier, exact redirect URI, code reuse, error state, and other OAuth rules must be present.

In the example, `sameSite:"lax"` may suit a **top-level GET callback**. For `form_post`, cookies/CSRF must be evaluated separately because cross-site POST has different cookie semantics; do not copy configs without testing.

**Do not put codes or tokens into the query of the destination redirect URL.** `/signin?error=authorization_failed` contains only a non-secret error code.

## 16. BFF shields the browser from raw tokens

With **Backend for Frontend**, the browser receives a session cookie while access/refresh tokens are managed server-side.

```text
Browser:
  Cookie: app_session=<opaque-session-id>

BFF:
  session_id -> encrypted token material / grant mapping

BFF -> Orders RS:
  Authorization: Bearer <opaque-access-token>
```

Benefits:

- Browser does not need to read raw access/refresh tokens.
- Callback does not need to return tokens in query/fragment.
- Sessions can be revoked server-side.
- BFF can handle refresh-token rotation, sender constraints, and introspection.
- Reduces the browser URL/history/referrer surface.

Yet risks still remain in:

- BFF access logs or trace bodies containing tokens.
- Exposed session cookies or session fixation.
- CSRF when browsers automatically send cookies.
- XSS performing actions through an open session.
- Backends logging `Authorization` headers during debugging.
- Third-party scripts on application pages abusing sessions.

Do not trade "access token leakage in URL" for "session token in URL". Session identifiers are also credentials to keep out of links.

## 17. SPA callback: process URL before loading external content

For an SPA using authorization code + PKCE, the browser may receive a callback URL containing `code` and `state`. A minimal bootstrap is required:

- Callback HTML loads no third-party scripts, pixels, iframes, widgets, or external stylesheets before callback processing.
- Response sets `Referrer-Policy: no-referrer` directly in the HTTP header.
- Client verifies `state` and uses the safely stored PKCE verifier per flow.
- After receiving/completing callback handling per design, **clean the URL** with `history.replaceState` or navigate to a clean URL.
- Do not use callback query parameters as telemetry data sources.
- Do not let the router record the full URL in error reporting.

Example of **cleaning the address bar**, which should only run inside a controlled callback flow:

```javascript
function clearOAuthCallbackUrl() {
  const url = new URL(window.location.href);

  url.searchParams.delete("code");
  url.searchParams.delete("state");
  url.searchParams.delete("error");
  url.searchParams.delete("error_description");

  // Chỉ làm sạch fragment nếu flow đang dùng nó; đừng xóa hash
  // ngẫu nhiên của một SPA router mà chưa phân tích ngữ nghĩa.
  history.replaceState(history.state, "", url.pathname + url.search);
}
```

**Do not call cleanup before callback logic retrieves the needed `code`/`state`.** You can parse into temporary variables, verify the flow, strip sensitive URL pieces early, and then exchange the code per policy. Exact ordering depends on the SDK/router.

`history.replaceState` does not erase URL copies already written to logs, analytics, browser extensions, or history sync. It **reduces the exposure window**, and does not replace no-referrer policies or avoiding external resource loads.

## 18. `response_mode=form_post`: reduces query exposure, not exempt from protection

In OAuth/OIDC, `form_post` can be used if supported by the AS and client so the authorization response reaches the callback via **HTTP POST** instead of URL query.

Callback example:

```http
POST /oauth/callback HTTP/1.1
Host: app.example.com
Content-Type: application/x-www-form-urlencoded

code=AUTH_CODE_X&state=STATE_Y
```

The document URL then does not need to contain `code` and `state` in the query. This **reduces one specific referrer leak path**.

However:

- The AS may generate an auto-submitting form; that form page must also avoid embedding external resources.
- Backends/proxies/APMs must not log bodies containing code/state.
- The callback must verify state/PKCE and validate browser context.
- Cookie configuration, especially `SameSite`, must suit cross-site POST behavior.
- Do not turn the POST callback into an API accepting arbitrary code/state without CSRF/correlation checks.
- After handling, still return `303 See Other` to a clean URL.
- Do not assume every AS/SDK supports this response mode; check discovery/config.

**`form_post` is a supplement**, not a replacement for authorization code + PKCE, referrer policies, and preventing third-party content at AS/callback.

## 19. Configuring `Referrer-Policy: no-referrer` on the web server

For callbacks, the policy must arrive **before the browser requests subresources**.

### Nginx illustration

```nginx
location = /oauth/callback {
    add_header Referrer-Policy "no-referrer" always;
    add_header Cache-Control "no-store" always;

    proxy_pass http://oauth_callback_backend;
}
```

This snippet is illustrative; check Nginx location inheritance, proxy routing, response header precedence, and the real environment. An `add_header` directive in another block can prevent the expected default policy from applying on the callback.

### Express/Node middleware illustration

```javascript
function sensitiveOAuthPageHeaders(req, res, next) {
  res.setHeader("Referrer-Policy", "no-referrer");
  res.setHeader("Cache-Control", "no-store");
  res.setHeader("Pragma", "no-cache");
  next();
}

app.use("/oauth/callback", sensitiveOAuthPageHeaders);
app.use("/signin", sensitiveOAuthPageHeaders);
```

If the AS or app has a **consent/login page** displaying the authorization request query, apply a strict policy on those routes as well. Do not configure only the callback and forget the AS `/authorize` page.

**An HTTP response header is usually more reliable than waiting for an HTML meta tag to be parsed by the browser**, because headers apply early to the document.

## 20. HTML `meta` and link `rel=noreferrer`

On an HTML page, one can use:

```html
<head>
  <meta name="referrer" content="no-referrer">
</head>
```

To limit referrer when clicking an outbound link:

```html
<a href="https://docs.example.net/help"
   rel="noreferrer noopener">
  Trợ giúp
</a>
```

Or apply a policy specifically to a browser-supported resource:

```html
<img src="https://assets.example.net/logo.svg"
     referrerpolicy="no-referrer"
     alt="Logo">
```

However:

- `meta` may be processed **after** certain resource loads have already initiated; prefer response headers.
- `rel=noreferrer` helps for that link but does not fix the entire document.
- `referrerpolicy` on one element affects only that element's request, not all other requests.
- No attribute prevents running JavaScript from reading `location.href` and sending data to a third party.
- Avoid placing external links/scripts on the OAuth callback while the URL still contains code/state.

In compliant browsers, `rel=noreferrer` also stops referrer transmission when following the link; `noopener` protects the opener relationship where applicable.

## 21. CSP, third-party resources, and analytics

[RFC 9700 §4.2.4](https://www.rfc-editor.org/rfc/rfc9700.html#section-4.2.4) recommends that authorization response landing pages and the authorization endpoint **do not contain third-party resources or external links**.

A practical callback should be a **minimal processing route**, not a promotional landing page.

If HTML must be rendered, consider a strict Content Security Policy (CSP):

```http
Content-Security-Policy: default-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'
Referrer-Policy: no-referrer
Cache-Control: no-store
```

The CSP above is only a **very strict policy example**, not applicable verbatim to every callback type (especially form_post, SPA scripts, or pages needing their own assets). Tailor to the use case and test in real browsers.

### What does CSP solve and what doesn't it solve?

- Can reduce the ability to load scripts/resources from unauthorized domains.
- Can reduce certain exfiltration paths if properly configured.
- **Does not make a URL currently containing a bearer token safe.**
- Does not replace removing third-party content or `Referrer-Policy`.
- Does not replace checking state/PKCE/client authentication.

Analytics SDKs can send the full page URL as an event field independently of the `Referer` mechanism. Even with `Referrer-Policy: no-referrer`, analytics code running in the page can still transmit `location.href` unless configured to strip sensitive information.

## 22. Same-origin does not mean equal operational trust

A misconception: "Only cross-origin causes leaks." Yet `strict-origin-when-cross-origin` can still send full URLs **in same-origin requests**.

Example:

```text
Document: https://app.example.com/oauth/callback?code=C&state=S
Asset:    https://app.example.com/static/app.js
```

The asset request may include:

```http
Referer: https://app.example.com/oauth/callback?code=C&state=S
```

Even with the same origin, those processing routes may traverse:

- A CDN or WAF operated by a different team.
- Proxy logs retaining raw headers.
- A static asset service with long log retention.
- APM and debugging middleware.
- Operations support staff not permitted to see code/state.

**Same-origin is a browser boundary, not a guarantee that every backend system shares the same data access level.**

Therefore callbacks need `no-referrer` even without external links, and ideally **should not render a page** at the URL carrying code/state.

## 23. Redirect chains and error pages: do not protect only the happy path

An OAuth callback may hop through multiple steps:

```text
AS -> /oauth/callback?code=C&state=S
   -> /auth/processing
   -> /welcome
   -> /dashboard
```

If an intermediate step renders HTML, an error page, a debug screen, or analytics with the original query, data can spread.

Frequently missed risks:

- Callback fails and returns an error page with external images/scripts.
- Framework automatically embeds the request URL in the error page.
- `Location` redirect appends the original callback query to another page.
- `next`/`returnUrl` lets the browser be sent to an external host.
- An alternate callback route lacks `Referrer-Policy`.
- AS error response `error_description` is rendered/logged to telemetry without sanitization.

Better:

1. **Set no-referrer/no-store headers even when the callback errors.**
2. Do not render raw code/state in error pages or logs.
3. Only redirect to **allowlisted internal URLs**; never take open redirects from queries.
4. 302/303 to a clean path per flow; ensure `?code=...` is never attached to `Location`.
5. Never reuse the redirect URI as a proxy/open-redirect endpoint.
6. Check 4xx/5xx and maintenance pages generated by the CDN/gateway as well.

## 24. Browser history, logs, and URLs: `no-referrer` cannot erase them

`Referrer-Policy: no-referrer` controls only one channel. URLs can still be stored in:

- Browser history, bookmarks, tab/session restore.
- Synced history or browser extensions.
- Server access logs, reverse proxies, CDNs, and WAFs.
- Monitoring/APM trace spans or exception reports.
- Analytics events containing `page_location`/`page_url`.
- Email/IM if users copy-paste links.
- Screenshots, support tickets, or screen recordings.
- Link preview bots, scanners, or indexing pipelines.

Hence defense strategy must have multiple layers:

| Layer | Control |
| --- | --- |
| OAuth protocol | Code flow + PKCE, never issue bearer tokens in URLs |
| Callback | No third-party content rendered; process and redirect to clean URL |
| Browser | `Referrer-Policy: no-referrer`, appropriate CSP |
| Logging | Do not record full URLs/queries for sensitive routes |
| Storage | Token masking/redaction and bounded retention |
| AS token | TTL, scope, audience, revocation, and replay controls |
| Incident response | Detect/revoke exposed credentials, audit downstream |

You cannot "wipe all history across every machine" once a referrer leak occurs. Exposed credentials must be treated as potentially copied.

## 25. How should server access logs be protected?

Some web servers default to logging request URLs with queries:

```text
GET /oauth/callback?code=AUTH_CODE_X&state=STATE_Y HTTP/1.1
GET /resource?access_token=OPAQUE_T HTTP/1.1
```

Even with `Referer` disabled, the **request target** can still be logged. You should:

- Not log full queries on OAuth authorization/callback, token endpoints, and sensitive routes.
- Mask `code`, `state`, `access_token`, `refresh_token`, and cookie/session IDs.
- Avoid logging HTTP `Authorization` and token request bodies.
- Use structured logs with route templates, status, duration, and correlation IDs.
- Apply redaction rules **before** logs travel to external sinks.
- Treat backups/log retention as data potentially containing credentials.
- Check WAF/CDN/APM configs because logs may be written before the application.

An example log should look like:

```json
{
  "event": "oauth_callback",
  "route": "/oauth/callback",
  "status": 303,
  "duration_ms": 128,
  "correlation_id": "req-2b43",
  "has_code_parameter": true,
  "has_state_parameter": true
}
```

**Do not log real code/state values** to assist debugging. If correlation is needed, use an internal ID or controlled fingerprint/HMAC with short retention and restricted read access.

## 26. When does `Referrer-Policy` not break `Origin`/CSRF?

Some worry that setting `Referrer-Policy: no-referrer` will break CSRF defenses relying on `Referer`. Distinguish:

- Referrer policies can cause browsers to omit `Referer`.
- Browsers can still send `Origin` on many request types.
- In some cases policy also affects the `Origin` value (e.g., it may be `null`), depending on mode and security downgrades.
- `Referer` should not be used as the **sole** CSRF check.
- CSRF defense should rely on session/anti-CSRF tokens/`Origin` validation/SameSite and appropriate policies.

Specifically, **OAuth `state` verifies the authorization response**, not replacing all CSRF defenses for cookie-using business endpoints.

Test referrer policy changes against form POSTs, SPA fetches, and `form_post` callbacks. Do not remove the no-referrer header just because a legacy CSRF middleware insists on `Referer`; redesign the middleware around proper trust boundaries.

## 27. Reverse proxies, CDNs, and redirect URI validation

Across multiple network tiers:

```mermaid
flowchart TB
    B[Browser OAuth callback URL] --> CDN[CDN / WAF]
    CDN --> PROXY[Reverse Proxy]
    PROXY --> APP[OAuth Client Backend]
    APP --> AS[Authorization Server]
    CDN -.-> LOG1[Edge logs]
    PROXY -.-> LOG2[Proxy access logs]
    APP -.-> LOG3[APM application logs]
```

Three logging locations can receive the URL query **before the backend deletes or redirects**.

At each tier, verify:

- Is the `Referrer-Policy: no-referrer` response header preserved through the proxy?
- Does this header appear on 302/303/4xx/5xx responses?
- Does the CDN render custom error pages containing external assets?
- Do logs record `$request_uri` or equivalent variables carrying queries?
- Is there an open redirect or wildcard redirect URI sending codes to external domains?
- Are client-forwarded host/scheme headers blindly trusted?
- Who is responsible for sanitizing queries in traces and support logs?

**Redirect URI validation is a different barrier from referrer policy.** If the AS redirects an authorization code directly to an attacker-controlled domain due to weak redirect URI validation, `no-referrer` cannot fix that the code was already sent to the wrong destination.

## 28. Do DPoP/mTLS and introspection solve leaks?

If an access token leaks:

- **Bearer opaque token:** can be replayed while still active and permitted by audience/scope.
- **DPoP-bound opaque token:** an attacker with only the token string normally lacks the private key to sign valid proofs; the RS must check `cnf.jkt`, `ath`, and the proof.
- **mTLS-bound opaque token:** the RS must check the certificate thumbprint `cnf.x5t#S256` against the actual peer cert/trusted source.
- **Introspection:** the AS can return `active:false` after revocation, though an RS `active:true` cache can introduce lag.
- **Refresh token:** if leaked, grants the ability to obtain new access tokens; protect rotation/sender constraints and revoke the family per policy.

**Do not use DPoP/mTLS as an excuse to justify putting tokens in URLs.** URLs still expose metadata and can be abused in certain models if an attacker obtains the key/runtime as well.

Similarly, **AS introspection is not a leak-channel detection mechanism**. It verifies credential state; by itself it does not know a token once sat in the `Referer` of an analytics request.

## 29. Playbook when token/code/state leakage is discovered

A response procedure should be based on **data type, timing, and likelihood of use**:

### Phase 1 — Isolate the leak source

1. Identify route and policy: which URL contains code/state/token, and which requests send `Referer`.
2. Remove unnecessary external resources, links, or scripts on AS/callback pages.
3. Apply `Referrer-Policy: no-referrer` and `Cache-Control: no-store` on the right routes.
4. Switch callbacks to process first and then redirect to a clean URL.
5. Patch logging/CDN/APM to stop recording/querying credentials.
6. Do not download and share log copies containing raw tokens into unprotected chat/tickets.

### Phase 2 — Assess credentials

7. **Access token** leak: identify issuer, client, audience, scope, expiry, sender constraint, and revoke related tokens/grants per policy.
8. **Refresh token** leak: revoke the appropriate refresh family/grant, investigate rotation/reuse, and re-issue authorization.
9. **Authorization code** leak: check whether the code was consumed, code exchange possibility, PKCE/client auth; consider revoking resulting tokens if signs of unauthorized use exist.
10. **`state`** leak: identify incomplete authorization attempts; invalidate potentially impacted state/session attempts.
11. Review AS/RS logs for anomalous exchange/replay activity.

### Phase 3 — Recovery and notification

12. Check RS cache invalidation and revocation lag.
13. Rotate credentials/keys if there is evidence of key or client secret exposure; do not assume revoking one access token suffices.
14. Restrict access/retention on logs that received sensitive data.
15. Execute notifications, investigation, evidence preservation, and legal procedures if applicable.
16. Add regression tests, review middleware defaults, and assign ownership of header/log configs.

**Do not use "hiding the code in the UI" in place of revoking exposed credentials.** The leak may have already happened on prior requests before the UI was fixed.

## 30. Practical example: Orders BFF and analytics pixel

System:

```text
AS issuer:     https://auth.example.com
OAuth client:  storefront-bff
Callback:      https://shop.example.com/oauth/callback
Resource:      https://api.example.com/orders
Access token:  opaque bearer, aud=Orders, scope=orders:read
Browser:       dùng cookie session, không giữ access token
```

### Flawed design

After authorization, the browser lands on:

```text
https://shop.example.com/oauth/callback?code=C1&state=S1
```

The callback renders an HTML template containing:

```html
<img src="https://analytics.example.net/pixel" alt="">
<a href="https://help.example.net/support">Trợ giúp</a>
```

If `Referrer-Policy: unsafe-url` or a policy sending full cross-origin URLs is configured, analytics/help may receive:

```http
Referer: https://shop.example.com/oauth/callback?code=C1&state=S1
```

Even when modern browsers send only origin cross-origin by default, **same-origin assets** can still receive the full URL with query, and JavaScript analytics can read `window.location.href` directly if loaded onto the page.

### Corrected design

- AS login/consent and client callback load no third-party content.
- Callback receives code/state, verifies state/PKCE, exchanges code server-side.
- Backend stores tokens securely and establishes server-side session.
- Returns `303 Location: /app`, `Referrer-Policy: no-referrer`, `Cache-Control: no-store`.
- Browser enters `/app` on a clean URL; only from here is normal content loaded.
- Edge/proxy logs do not retain raw callback queries.
- BFF sends the opaque access token via the `Authorization` header when calling Orders API.
- RS introspects the token and checks `active`, `aud`, `scope`, expiry, and owner/tenant.

### What if C1 already leaked?

PKCE and single-use codes can prevent or reduce an attacker's ability to exchange the code; however, timelines and audits must be checked rather than assuming safety by default. If there is evidence an attacker exchanged the code or resulting tokens leaked, follow revocation/incident processes.

**Right goal:** not just "analytics did not see the code", but **preventing a credential-bearing URL from becoming an active page capable of making external requests or being logged indiscriminately**.

## 31. Testing referrer leakage with a real browser

Tests should use browser automation or DevTools and a receiving server in a test environment. **Use only fake tokens/codes; never put production credentials into observability systems.**

Test matrix example:

| Test case | What to observe | Expected |
| --- | --- | --- |
| Callback returns `Referrer-Policy: no-referrer` | Network response headers | Header present on relevant 200/302/303/4xx/5xx |
| Callback loads same-origin asset | Asset request `Referer` | No header when document is no-referrer |
| Callback has third-party image | Request to image host | No `Referer`; better yet, load no asset |
| Callback clicks external link | Navigation `Referer` | Not sent |
| Callback HTTP 500 | Error page and headers | Does not render URL query/token, still no-referrer |
| Callback finished processing | Address bar | No remaining `code`/`state` |
| Server 303 clean redirect | `Location` | No code/state |
| Error path 303 | Final URL | Does not carry original OAuth query |
| AS authorization page | Referrer policy | no-referrer or sufficiently strict policy per threat model |
| AS consent/login resources | Third-party scripts/images | No external content on sensitive pages |
| Browser default `strict-origin-when-cross-origin` | Same-origin request | Demonstrates full path/query can still appear |
| Policy `unsafe-url` | Cross-origin request | Test demonstrates full URL can leak, then eliminate it |
| URL fragment fake token | `Referer` | Fragment does not appear per HTTP standard |
| Fragment in JS | `location.hash` | Script can read it; do not treat fragment as safe secret vault |
| Access token in query (negative) | Proxy/CDN log | Test detects and forbids usage in production |
| `Referrer-Policy` on success only | 4xx/5xx | Test catches missing coverage and fixes |
| Analytics event `page_location` | Event payload | Callback URL/code/state not transmitted |
| Server access logs | Query string | Code/state redacted/not logged |
| Proxy request logs | `Referer`/full URL | Does not retain code/state |
| WebView/mobile | Header behavior | Do not rely on desktop browser defaults |
| `form_post` callback | Request body/log/cookie | Checks state/PKCE, no logging, handles cross-site POST |
| Code reuse | AS token endpoint | Used code cannot be exchanged again |
| Wrong PKCE verifier | AS | Does not exchange code for token |
| Wrong or reused state | Client callback | Rejected |
| Manipulated redirect URI | AS | Does not send code to external domain |
| Token revoked | RS introspection | `active:false` once AS state updates |
| RS cache currently active | Revocation lag | Measure window per policy |
| Browser history after cleanup | History/location | Current URL clean; do not claim all prior records erased |
| `Origin`/CSRF after no-referrer | App forms/API | CSRF middleware still works properly |
| CDN custom error page | External requests | Does not leak sensitive callback URL |

Test **actual requests** in the Network tab, not just checking HTML source for a meta tag. Policy config at CDN/proxy can be overridden on error or redirect paths.

## 32. Pseudocode for automatically testing a callback for no referrer leak

An illustrative browser automation test, using **fake** data, can verify headers and redirects:

```javascript
// Pseudocode theo phong cách Playwright. Test environment phải
// có cơ chế fake AS / fake code exchange đáng tin để tránh dùng
// authorization code thật.

test("OAuth callback never exposes code in referrer", async ({ page }) => {
  const observedReferers = [];

  page.on("request", request => {
    const value = request.headers()["referer"];
    if (value) observedReferers.push(value);
  });

  // Fake callback phải dùng một session/state được tạo bởi test fixture.
  await page.goto(
    "https://shop.test.example/oauth/callback?code=FAKE_CODE&state=FAKE_STATE"
  );

  await page.waitForURL("https://shop.test.example/app");

  expect(page.url()).not.toContain("FAKE_CODE");
  expect(page.url()).not.toContain("FAKE_STATE");

  for (const value of observedReferers) {
    expect(value).not.toContain("FAKE_CODE");
    expect(value).not.toContain("FAKE_STATE");
  }
});
```

**Limitation:** this test only sees requests inside the instrumented browser automation. Stronger evidence requires checking **actual request headers received by the server**, CDN/proxy logs, various navigation types, error paths, and browser versions. The test must set up valid fake state/PKCE so the callback executes its full flow.

If the test only checks `Referrer-Policy` on the final `/app` response and skips `/oauth/callback`, it can miss the primary leak path.

## 33. Common mistakes

| Mistake | Why dangerous | Remediation |
| --- | --- | --- |
| Putting opaque access tokens in queries | Bearer secret can be logged or leaked via referrer | Use `Authorization` header/proper token exchange |
| Thinking opaque tokens cannot be used if leaked | Attackers need not decode to present a bearer token | Protect tokens, TTL, audience, revoke |
| Relying solely on browser defaults | Same-origin referrers still carry queries; legacy/policies vary | Explicit `no-referrer` on callbacks |
| Setting `same-origin` and thinking all requests are safe | Same-origin assets/logs can receive full URLs | `no-referrer` for sensitive pages |
| Using `Referrer-Policy` alone while still loading third-party scripts | Scripts can read `location.href` | Callbacks load no third-party content |
| Deleting queries only after analytics initializes | URL may have already been sent | Minimal callback bootstrap, process first |
| Protecting only the success path | Error pages/redirects can leak | Protect 4xx/5xx and all redirects |
| Sending access tokens in fragments because "no Referer" | JS/history/extensions and browser bugs | Authorization code + PKCE; no tokens in URLs |
| Treating PKCE as a solution against referrer leaks | PKCE reduces code exchange risk, does not prevent URL exposure | Combine with no-referrer/clean URLs |
| Treating `form_post` as needing no state/CSRF | POST still needs correlation and session protection | Verify state, PKCE, cookie policy |
| Logging `req.originalUrl` on callbacks | URL containing code/state appears in logs | Structured route logs without queries |
| Proxy logging `Referer` verbatim | Stores credentials emitted by browsers | Redaction/retention |
| Redirecting `Location` with code/state to `/app` | URL still carries secrets | Redirect to clean URLs |
| Trusting user-controlled `next` redirect URIs | Code can be sent to attacker sites | Allowlist/exact redirect validation |
| Using `Referer` as sole CSRF defense | no-referrer can omit the header | `Origin`, CSRF token, SameSite per threat model |
| Assuming `Referrer-Policy` erases history/logs | Headers do not delete previously written copies | Minimize credentials in URLs and run IR on exposure |
| Revoking access tokens while forgetting refresh families | Attackers with refresh tokens keep minting new tokens | Revoke proper grant/family scope |
| Allowing infinite RS active cache after revocation | Tokens continue to be accepted | Bounded TTL and invalidation |
| Believing JS analytics won't send URLs just because of no-referrer | Scripts can read location directly | Do not load scripts on callbacks, configure redaction |

## 34. Production implementation checklist

### OAuth flow

- [ ] Use authorization code + PKCE where applicable; do not issue access tokens directly in redirect URLs.
- [ ] Do not put opaque access tokens, refresh tokens, or session IDs in query/path/fragment.
- [ ] `state` is generated with a CSPRNG, bound to the session, and consumed after callback.
- [ ] AS issues short-lived, single-use authorization codes bound to client/PKCE.
- [ ] Callback verifies exact client, state, code, redirect URI, and PKCE.
- [ ] After callback, redirect to a clean URL; do not render pages with third-party resources while queries remain sensitive.
- [ ] If `form_post` is used, verify cookie/session/CSRF and do not log POST bodies.

### Browser, web, and network

- [ ] Callback and AS authorization endpoint carry `Referrer-Policy: no-referrer` per threat model.
- [ ] Policy applies on success/error/redirect responses as appropriate.
- [ ] Do not embed third-party scripts, images, iframes, or external links on sensitive pages.
- [ ] CSP is strictly designed and not treated as a replacement for referrer policy.
- [ ] Same-origin resources are also evaluated because `Referer` can carry full queries.
- [ ] CDN/WAF/proxies do not log raw callback queries or sensitive `Referer`s.
- [ ] Supported browsers/WebViews and versions are tested.
- [ ] External links outside sensitive areas use `noreferrer` if appropriate.
- [ ] No open redirects or wildcard redirect URIs sending codes to other hosts.

### Tokens, operations, and response

- [ ] Client/BFF sends access tokens via headers matching token type; RS checks introspection.
- [ ] Tokens have minimal scope/audience/TTL and clear revocation policies.
- [ ] If DPoP/mTLS is used, RS genuinely verifies sender binding, not just `active:true`.
- [ ] RS cache TTL does not extend the revocation window indefinitely.
- [ ] Logs/APM/analytics redact code, state, tokens, cookies, and Authorization.
- [ ] Tests cover callbacks, same-origin/cross-origin, error pages, and logs.
- [ ] Playbook exists for leaked access/refresh tokens or authorization codes.
- [ ] Do not claim zero risk merely because current browsers omit queries cross-origin.

## 35. Self-check questions

**1. What is the HTTP header that sends the source page address?**  
`Referer`. The header controlling how much info is sent is `Referrer-Policy`.

**2. Can `Referer` carry an authorization code?**  
Yes, if the code is in the URL query/path and policy permits sending the full URL.

**3. Do modern browsers always send the full callback URL to other websites by default?**  
No. `strict-origin-when-cross-origin` typically sends only the origin on cross-origin HTTPS, yet same-origin can still send full path/query, and configured/legacy clients may differ.

**4. Why is `same-origin` insufficient for callbacks?**  
It still allows same-origin assets/proxies to receive the full callback URL carrying code/state.

**5. What is the appropriate policy for sensitive callback pages?**  
`Referrer-Policy: no-referrer`, combined with loading no third-party content and redirecting quickly to a clean URL.

**6. Does fragment `#access_token=T` appear in standard `Referer`?**  
No. Yet tokens can still leak via JavaScript/extensions/history; never use fragments to store secrets.

**7. Why are leaked opaque tokens still dangerous?**  
Because if bearer, an attacker only needs to present the still-valid string without decoding the token.

**8. Does `Referrer-Policy: no-referrer` prevent third-party scripts from reading `window.location.href`?**  
No. The policy only controls browser referrer info; scripts in the page can read the URL.

**9. Why is PKCE important when a code leaks?**  
An attacker holding the code without the matching `code_verifier` cannot easily exchange it for tokens at the AS.

**10. Does PKCE help block raw access tokens leaked via URLs?**  
Not directly. Access tokens can be presented to the RS without going through a code exchange step.

**11. Should `req.originalUrl` be logged at the callback?**  
Not if it contains `code`/`state`. Log the route template and correlation ID, not the raw query.

**12. Does `form_post` eliminate the requirement to check `state`?**  
No. The client still must verify the authorization response belongs to the right request/browser session.

**13. Why does HTTP 303 to `/app` reduce risk?**  
It takes the browser to a clean URL before rendering the application page and loading other resources.

**14. If the BFF keeps tokens server-side, does the browser hold no credentials at all?**  
No. The browser usually still holds a session cookie, which also needs leak/CSRF/session fixation protection.

**15. If the AS uses no-referrer, does the client callback still need no-referrer?**  
Yes. The two documents belong to separate boundaries, risking `state` leaks from the AS and `code`/`state` leaks from the client.

**16. When a refresh token leak is detected, is revoking one access token enough?**  
Usually not; the refresh family or related grant must be evaluated/revoked per policy.

**17. What is a same-origin referrer leak through logging systems?**  
The browser sends the full callback URL in `Referer` of a same-origin asset request; proxies/CDNs/static services may log the query.

**18. Why shouldn't `Referer` be used as the sole CSRF signal?**  
The header may be absent due to policies/privacy; CSRF defense needs proper session/token/`Origin` models.

**19. How do DPoP/mTLS help if an access token is copied?**  
If the RS enforces binding properly, the copied token string alone is usually insufficient without the right private key/certificate.

**20. Is testing `Referrer-Policy` by inspecting HTML source alone enough?**  
No. You must inspect browser request headers, redirect/error paths, CDN/proxy logs, and same-origin/cross-origin resources.

## 36. References

- [RFC 9700 — Best Current Practice for OAuth 2.0 Security, §4.2 Credential Leakage via Referer Headers](https://www.rfc-editor.org/rfc/rfc9700.html#section-4.2): attacks and mitigations when code/state/tokens leak from AS/client websites.
- [RFC 9110 — HTTP Semantics, §10.1.3 Referer](https://www.rfc-editor.org/rfc/rfc9110.html#section-10.1.3): semantics of the `Referer` header and fragment/userinfo exclusions.
- [MDN — Referrer-Policy HTTP header](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Referrer-Policy): directives and default `strict-origin-when-cross-origin` in modern browsers.
- [MDN — Referer HTTP header](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Referer): URL components browsers are allowed to send.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage, §5 Security Considerations](https://www.rfc-editor.org/rfc/rfc6750.html#section-5): bearer tokens should not appear in page URLs.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): authorization code, redirect URI, token endpoint, and `state`.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636.html): code verifier/challenge and protecting code exchange.
- [OAuth 2.0 Form Post Response Mode](https://openid.net/specs/oauth-v2-form-post-response-mode-1_0.html): authorization responses via form POST.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): RS checking opaque access token state.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): reacting when tokens leak/are no longer needed.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449.html): sender-constrained access tokens at the HTTP layer.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705.html): certificate-bound tokens.
- [OWASP OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): securing OAuth flows, redirects, PKCE, and tokens.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): avoiding secrets/credentials in logs.

> **Takeaway:** **Leakage in referrers** happens when a page URL containing an authorization code, state, or token is placed into the `Referer` of another request. **Opaque does not mean safe when exposed**: bearer tokens can still be used verbatim. Compliant `Referer` headers omit fragments, and modern browsers usually send only the origin cross-origin by default; however, **same-origin requests can still send full paths/queries**, and third-party scripts can read URLs directly. Proper protection means **never placing bearer secrets in URLs**, using **authorization code + PKCE**, setting **`Referrer-Policy: no-referrer`** on sensitive AS authorization/callback pages, **rendering no third-party content** before processing, **exchanging the code and redirecting to a clean URL**, preventing leaks via logs/CDN/analytics, and maintaining **revocation/incident response** when credentials leak.
